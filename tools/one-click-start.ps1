#Requires -Version 5.1
<#
.SYNOPSIS
    Bring the Iris bridge to a known-good state in one run.

.DESCRIPTION
    First it tidies stale Python temp folders, then four steps, in order:
      1. Stop the stuck watcher pythonw (only a pythonw whose command
         line contains bridge_watcher.py; never stop pythonw by name).
      2. Start the IrisBridgeWatcher scheduled task.
      3. Start the status server (status_server.py) if nothing listens
         on port 8000.
      4. Open the bridge panel (bridge_app/main.py) if not already open.

    The script is idempotent: a second run changes nothing and reports
    each step as already-done or skipped. It reports what it did.

    PowerShell 5.1 compatible. No PowerShell 7-only syntax.

.PARAMETER BridgeDir
    Live bridge copy on the Dell. Defaults to the known location.

.PARAMETER TaskName
    Scheduled-task name that runs the watcher.

.PARAMETER Port
    Status-server port to probe before starting a server.

.PARAMETER WatcherFreshMinutes
    A watcher pythonw younger than this is treated as healthy and is
    never stopped, so a second run right after the first is a no-op.

.PARAMETER WatcherLogFreshMinutes
    A watcher whose log was written within this is treated as
    demonstrably active and is never stopped, even when the process
    itself is old. A matching pythonw is stopped only when it is BOTH
    older than WatcherFreshMinutes AND its log is staler than this.
    Rationale: a quiet healthy watcher writes nothing per poll (only
    runs, pushes, and errors append to the log), so neither signal
    alone proves it is wedged. A restart is harmless either way: the
    seen-list on disk means the watcher never runs a prompt twice,
    even across a restart.
#>
[CmdletBinding()]
param(
    [string]$BridgeDir = 'C:\Users\Quant\Desktop\iris-bridge',
    [string]$TaskName = 'IrisBridgeWatcher',
    [int]$Port = 8000,
    [int]$WatcherFreshMinutes = 10,
    [int]$WatcherLogFreshMinutes = 60
)

$ErrorActionPreference = 'Stop'

# Repo root is the parent of this script's folder (this script lives in
# <repo>\tools). Nothing below hard-codes the repo checkout path.
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPythonW = Join-Path $RepoRoot '.venv314\Scripts\pythonw.exe'
$StatusServerScript = Join-Path $BridgeDir 'status_server.py'
$PanelScript = Join-Path $RepoRoot 'bridge_app\main.py'
$WatcherScriptName = 'bridge_watcher.py'

# status_server.py binds this address (see its HTTPServer line), so a
# loopback probe alone can miss a running server. Probe both.
$ProbeAddresses = @('127.0.0.1', '100.81.3.18')

$script:Failed = $false

function Write-Step {
    param([string]$Message)
    Write-Output $Message
}

function Fail-Step {
    param([string]$Message)
    $script:Failed = $true
    Write-Step "FAILED: $Message"
}

# Find processes by executable name plus a command-line fragment, using
# WMI/CIM. Never match on the process name alone: several unrelated
# programs can share one executable name.
#
# This function writes matching processes to the output stream and
# nothing else, so callers can count on the result. A failed query is
# reported through $script:ProcQueryNote instead, because any
# Write-Output note here would mix into the returned process list.
function Find-ProcessesByCommandLine {
    param(
        [string]$ProcessName,
        [string]$CommandLineFragment
    )
    $script:ProcQueryNote = $null
    $found = @()
    try {
        $procs = Get-CimInstance Win32_Process -Filter "Name='$ProcessName'" -ErrorAction Stop
    }
    catch {
        try {
            $procs = Get-WmiObject Win32_Process -Filter "Name='$ProcessName'" -ErrorAction Stop
        }
        catch {
            $script:ProcQueryNote = "process query for $ProcessName ($CommandLineFragment) failed, the process list is not readable: $($_.Exception.Message)"
            return
        }
    }
    foreach ($p in $procs) {
        if ($null -ne $p.CommandLine -and $p.CommandLine -like "*$CommandLineFragment*") {
            $found += $p
        }
    }
    if ($found.Count -gt 0) {
        return $found
    }
    return
}

function Get-ProcessStartTime {
    param($Process)
    try {
        if ($Process.CreationDate -is [datetime]) {
            return $Process.CreationDate
        }
        return [System.Management.ManagementDateTimeConverter]::ToDateTime($Process.CreationDate)
    }
    catch {
        return $null
    }
}

# True when a TCP connect to the address and port succeeds within the
# timeout. PowerShell 5.1 has no Test-Connection -TcpPort, so use
# TcpClient directly.
function Test-PortOpen {
    param([string]$Address, [int]$Port, [int]$TimeoutMs = 800)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($Address, $Port, $null, $null)
        if ($async.AsyncWaitHandle.WaitOne($TimeoutMs)) {
            $client.EndConnect($async)
            return $true
        }
        return $false
    }
    catch {
        return $false
    }
    finally {
        $client.Close()
    }
}

function Test-AnyPortOpen {
    foreach ($address in $ProbeAddresses) {
        if (Test-PortOpen -Address $address -Port $script:Port) {
            return $true
        }
    }
    return $false
}

function Wait-ForPort {
    param([int]$Seconds = 10)
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-AnyPortOpen) {
            return $true
        }
        Start-Sleep -Seconds 1
    }
    return (Test-AnyPortOpen)
}

# Returns the venv pythonw path, or plain pythonw.exe when the venv
# interpreter is missing. Writes nothing, so callers can capture the
# result. Callers report the fallback themselves.
function Resolve-PythonW {
    if (Test-Path $VenvPythonW) {
        return $VenvPythonW
    }
    return 'pythonw.exe'
}

Write-Step 'One-click start: bridge to known-good state.'
Write-Step "Repo root: $RepoRoot"
if (Test-Path $BridgeDir) {
    Write-Step "Bridge copy: $BridgeDir"
}
else {
    Write-Step "NOTE: bridge copy is missing: $BridgeDir. Steps continue from the repo tree."
}

# ---- Tidy: remove stale Python temp folders. ----
# Agent runs (Python, pytest, pip, and friends) create temp folders named
# tmp* in $env:TEMP. They are meant to be short-lived, but when a run is
# killed the folder is orphaned and piles up. Remove ones older than 3
# days; a folder still in use by a live process is left alone (its delete
# fails silently). This is housekeeping only: a failure here never fails
# the whole start.
Write-Step 'Tidy: stale Python temp folders.'
try {
    $tmpCutoff = (Get-Date).AddDays(-3)
    $staleTmp = @(Get-ChildItem $env:TEMP -Directory -Filter 'tmp*' -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -lt $tmpCutoff })
    $removed = 0
    foreach ($d in $staleTmp) {
        try {
            Remove-Item $d.FullName -Recurse -Force -ErrorAction Stop
            $removed++
        }
        catch {
            # Still in use or otherwise locked; leave it for next time.
        }
    }
    if ($removed -gt 0) {
        Write-Step ("Tidy: removed {0} stale temp folder(s)." -f $removed)
    }
    else {
        Write-Step 'Tidy: no stale temp folders to remove.'
    }
}
catch {
    Write-Step ("Tidy: temp cleanup skipped: {0}" -f $_.Exception.Message)
}

# ---- Step 1: stop the stuck watcher pythonw. ----
Write-Step 'Step 1: stuck watcher pythonw.'
$watchers = @(Find-ProcessesByCommandLine -ProcessName 'pythonw.exe' -CommandLineFragment $WatcherScriptName)
if ($null -ne $script:ProcQueryNote) {
    Fail-Step ("step 1 could not check for a wedged watcher: {0}." -f $script:ProcQueryNote)
    $script:WatcherKilled = $false
}
elseif ($watchers.Count -eq 0) {
    Write-Step 'SKIPPED step 1: no pythonw is running bridge_watcher.py, nothing to stop.'
    $script:WatcherKilled = $false
}
else {
    $cutoff = (Get-Date).AddMinutes(-$WatcherFreshMinutes)
    $logCutoff = (Get-Date).AddMinutes(-$WatcherLogFreshMinutes)
    $watcherLog = Join-Path $BridgeDir 'bridge_watcher.log'
    $logFresh = (Test-Path $watcherLog) -and ((Get-Item $watcherLog).LastWriteTime -gt $logCutoff)
    $stale = @()
    $fresh = @()
    foreach ($w in $watchers) {
        $started = Get-ProcessStartTime -Process $w
        if (($null -ne $started -and $started -gt $cutoff) -or $logFresh) {
            $fresh += $w
        }
        else {
            $stale += $w
        }
    }
    foreach ($w in $fresh) {
        Write-Step ("SKIPPED step 1 for PID {0}: watcher looks healthy, leaving it alone." -f $w.ProcessId)
    }
    $script:WatcherKilled = $false
    foreach ($w in $stale) {
        # Stop by Id. Never Stop-Process -Name pythonw: that kills every
        # pythonw on the machine, including processes that are not the watcher.
        try {
            Stop-Process -Id $w.ProcessId -Force -ErrorAction Stop
            Write-Step ("Step 1: stopped wedged watcher pythonw (PID {0})." -f $w.ProcessId)
            $script:WatcherKilled = $true
        }
        catch {
            Fail-Step ("step 1 could not stop PID {0}: {1}" -f $w.ProcessId, $_.Exception.Message)
        }
    }
    if (-not $script:WatcherKilled -and $stale.Count -eq 0) {
        Write-Step 'SKIPPED step 1: every watcher pythonw looks healthy, nothing to stop.'
    }
}

# ---- Step 2: start the IrisBridgeWatcher scheduled task. ----
Write-Step 'Step 2: IrisBridgeWatcher scheduled task.'
try {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction Stop
}
catch {
    $task = $null
}
if ($null -eq $task) {
    Fail-Step ("step 2: scheduled task '{0}' was not found, so it was not started." -f $TaskName)
}
elseif (-not $script:WatcherKilled -and $task.State -eq 'Running') {
    Write-Step ("SKIPPED step 2: task '{0}' is already Running and no wedged watcher was stopped." -f $TaskName)
}
else {
    try {
        if ($task.State -eq 'Running') {
            # A wedged watcher was just stopped, but the scheduler still
            # shows the old instance. End it before starting fresh.
            Stop-ScheduledTask -TaskName $TaskName -ErrorAction Stop
            Start-Sleep -Seconds 2
        }
        Start-ScheduledTask -TaskName $TaskName -ErrorAction Stop
        Write-Step ("Step 2: started scheduled task '{0}'." -f $TaskName)
    }
    catch {
        Fail-Step ("step 2 could not start task '{0}': {1}" -f $TaskName, $_.Exception.Message)
    }
}

# ---- Step 3: start the status server if port 8000 is quiet. ----
Write-Step 'Step 3: status server on port 8000.'
if (Test-AnyPortOpen) {
    Write-Step ("SKIPPED step 3: something is already listening on port {0}." -f $Port)
}
elseif (-not (Test-Path $StatusServerScript)) {
    Fail-Step ("step 3: server script is missing: {0}." -f $StatusServerScript)
}
else {
    try {
        $pythonw = Resolve-PythonW
        if ($pythonw -eq 'pythonw.exe') {
            Write-Step 'NOTE: venv pythonw is missing, falling back to pythonw on PATH.'
        }
        Start-Process -FilePath $pythonw -ArgumentList "`"$StatusServerScript`"" -WorkingDirectory $RepoRoot -ErrorAction Stop
        if (Wait-ForPort -Seconds 10) {
            Write-Step ("Step 3: started the status server, port {0} answers." -f $Port)
        }
        else {
            Fail-Step ("step 3: server was started but port {0} still does not answer." -f $Port)
        }
    }
    catch {
        Fail-Step ("step 3 could not start the server: {0}" -f $_.Exception.Message)
    }
}

# ---- Step 4: open the bridge panel unless it is already open. ----
Write-Step 'Step 4: bridge panel.'
$panelProcs = @()
$panelProcs += @(Find-ProcessesByCommandLine -ProcessName 'pythonw.exe' -CommandLineFragment 'bridge_app')
$panelNoteW = $script:ProcQueryNote
$panelProcs += @(Find-ProcessesByCommandLine -ProcessName 'python.exe' -CommandLineFragment 'bridge_app')
$panelNotePy = $script:ProcQueryNote
$panelOpen = $false
foreach ($p in $panelProcs) {
    if ($null -ne $p -and $null -ne $p.CommandLine -and $p.CommandLine -like '*main.py*') {
        $panelOpen = $true
    }
}
if ($null -ne $panelNoteW -or $null -ne $panelNotePy) {
    Fail-Step 'step 4 could not check for an open panel: the process list is not readable, so no new copy was opened.'
}
elseif ($panelOpen) {
    Write-Step 'SKIPPED step 4: the bridge panel is already open, not opening a second copy.'
}
elseif (-not (Test-Path $PanelScript)) {
    Fail-Step ("step 4: panel script is missing: {0}." -f $PanelScript)
}
else {
    try {
        $pythonw = Resolve-PythonW
        if ($pythonw -eq 'pythonw.exe') {
            Write-Step 'NOTE: venv pythonw is missing, falling back to pythonw on PATH.'
        }
        Start-Process -FilePath $pythonw -ArgumentList "`"$PanelScript`"" -WorkingDirectory $RepoRoot -ErrorAction Stop
        Write-Step 'Step 4: opened the bridge panel.'
    }
    catch {
        Fail-Step ("step 4 could not open the panel: {0}" -f $_.Exception.Message)
    }
}

if ($script:Failed) {
    Write-Step 'One-click start finished with failures, see FAILED lines above.'
    exit 1
}
Write-Step 'One-click start finished.'

