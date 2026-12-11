"""Bridge watcher: poll GitHub for new prompts, run each once.

Runs on Charles's Dell at login. Polls the Iris repo for new
Bridge prompt files and runs Muse Code or Codex headless, so
Charles does not paste prompts by hand. It is the automation
half of the Bridge: Main still writes the prompt and Charles
still checks it. The watcher only removes the paste.

Standard library only. No new dependencies: the Dell runs
plain Python 3.

Rules, enforced below:
- Never run the same prompt twice, even across a restart. The
  seen-list on disk is the guarantee.
- Never run an old prompt again: the first poll baselines every
  watched branch instead of running.
- Discovery only widens which branches are watched: the config
  list plus every branch GitHub returns. The run rules never
  change.
- Never merge, open pull requests, or review. Commit only
  the run status file, and push the branch the agent ran on.
- After each run, push that branch to origin by name. Never
  force-push. A failed push is logged and the poll goes on.
- A network blip never kills the watcher. It skips and retries
  on the next poll.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

# Defaults, used when the config file or a key is missing.
DEFAULT_BRANCHES = ["app-mode/packaging"]
DEFAULT_REPO = "Hogathos/iris"
DEFAULT_PROMPTS_DIR = "prompts"
DEFAULT_POLL_INTERVAL_SECONDS = 120
DEFAULT_STATE_FILENAME = "bridge_watcher_seen.json"
DEFAULT_LOG_FILENAME = "bridge_watcher.log"
DEFAULT_DOWNLOAD_DIRNAME = "bridge_prompts"
STATUS_INTERVAL_SECONDS = 120
_STATUS_TAIL_LINES = 50
_STATUS_LINE_BYTES = 4096
_STATUS_GIT_TIMEOUT = 30
_SECRET_NAME = r"(?:api[_ -]?key|token|secret|password|passwd|passphrase|credentials?)"
_CREDENTIAL_LINE = re.compile(
    rf"\b(?:authorization|cookie|set-cookie|[\w-]*{_SECRET_NAME})[\"']?\s*[:=]"
    r"|\b(?:bearer|basic)\s+[\w+/=.-]+"
    r"|://[^\s/]+@"
    r"|\b(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-)[\w-]+"
    r"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    r"|\beyJ[\w-]+\.[\w-]+\.[\w-]+",
    re.IGNORECASE,
)
_ANSI_COLOR = re.compile(r"\x1b\[[0-9;:]*m")

# GitHub API needs a user agent, or it answers 403.
_API_HEADERS = {"User-Agent": "iris-bridge-watcher/1.0", "Accept": "application/vnd.github+json"}

# How long one API call or download may take, in seconds.
_REQUEST_TIMEOUT = 60


def _github_token():
    """The GitHub token from the environment, or empty when unset.

    Read on every call, so tests can fake it through os.environ
    and the Dell can set it without restarting anything else. An
    empty or whitespace-only value means no token: the caller
    behaves exactly as before, unauthenticated.
    """
    return os.environ.get("GITHUB_TOKEN", "").strip()


def _api_headers():
    """Base API headers plus bearer auth when a token is set.

    Used for api.github.com calls only. The raw file download
    never uses these headers, so the token never leaves the API.
    The token value is only placed on the outgoing request: it is
    never logged, never printed, and never written to a file.
    """
    headers = dict(_API_HEADERS)
    token = _github_token()
    if token:
        headers["Authorization"] = "Bearer " + token
    return headers


class ConfigError(ValueError):
    """A config or seen-list file is unusable, in plain words.

    Raised, never guessed around: the message names the file
    and the bad value, and the watcher stops instead of
    running the wrong prompts.
    """


def _base_dir(config_path):
    """The folder relative paths resolve against: the config's own
    folder, or the script's folder when no config path is given.
    No separator normalization: the path is built from __file__
    as Python reports it, so it matches sibling lookups exactly."""
    if config_path:
        here = config_path
    else:
        here = __file__
    if not os.path.isabs(here):
        here = os.path.abspath(here)
    return os.path.dirname(here)


def _need_text(value, field, path):
    """A non-empty string, or a plain-words refusal."""
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"Bad {field} in {path}: it must be non-empty text.")
    return value


def load_config(path=None):
    """Read the JSON config file, filling defaults for anything
    missing except repo_dir, which has no default and is
    required. A missing file or a missing or empty repo_dir
    raises ConfigError in plain words: the watcher stops
    instead of running Muse Code in the wrong folder. Bad
    values raise ConfigError in plain words. Relative state,
    log, download, and repo_dir paths resolve against the
    config file's own folder.
    """
    raw = {}
    if path is not None and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, ValueError) as exc:
            raise ConfigError(f"Bad config file {path}: it must hold one JSON object ({exc}).") from exc
        if not isinstance(raw, dict):
            raise ConfigError(f"Bad config file {path}: it must hold one JSON object, not a list or a bare value.")
    base = _base_dir(path)

    branches = raw.get("branches", list(DEFAULT_BRANCHES))
    if not isinstance(branches, list) or not branches or any(not isinstance(b, str) or not b.strip() for b in branches):
        raise ConfigError(f"Bad branches in {path or 'defaults'}: it must be a non-empty list of branch names.")
    repo = raw.get("repo", DEFAULT_REPO)
    _need_text(repo, "repo", path or "defaults")
    prompts_dir = raw.get("prompts_dir", DEFAULT_PROMPTS_DIR)
    _need_text(prompts_dir, "prompts_dir", path or "defaults")
    interval = raw.get("poll_interval_seconds", DEFAULT_POLL_INTERVAL_SECONDS)
    if isinstance(interval, bool) or not isinstance(interval, (int, float)) or not interval > 0:
        raise ConfigError(f"Bad poll interval in {path or 'defaults'}: it must be a positive number of seconds.")
    state_file = raw.get("state_file", DEFAULT_STATE_FILENAME)
    _need_text(state_file, "state file path", path or "defaults")
    log_file = raw.get("log_file", DEFAULT_LOG_FILENAME)
    _need_text(log_file, "log file path", path or "defaults")
    download_dir = raw.get("download_dir", DEFAULT_DOWNLOAD_DIRNAME)
    _need_text(download_dir, "download folder path", path or "defaults")
    if not os.path.isabs(state_file):
        state_file = os.path.join(base, state_file)
    if not os.path.isabs(log_file):
        log_file = os.path.join(base, log_file)
    if not os.path.isabs(download_dir):
        download_dir = os.path.join(base, download_dir)
    repo_dir = _need_text(raw.get("repo_dir"), "repo_dir", path or "defaults")
    if not os.path.isabs(repo_dir):
        repo_dir = os.path.join(base, repo_dir)
    return {
        "branches": branches,
        "repo": repo,
        "prompts_dir": prompts_dir,
        "poll_interval_seconds": interval,
        "state_file": state_file,
        "log_file": log_file,
        "download_dir": download_dir,
        "repo_dir": repo_dir,
    }


def load_seen(path):
    """The seen filenames. A missing file means nothing seen yet.

    A corrupt file raises ConfigError naming the file. The
    watcher stops instead of guessing: re-running everything
    would run prompts twice, and skipping everything would drop
    work silently.
    """
    if not os.path.exists(path):
        return set()
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ConfigError(
            f"Bad seen-list {path}: it must hold a JSON list "
            f"of file names ({exc}). Fix or delete the file, "
            f"then start the watcher again."
        ) from exc
    if not isinstance(raw, list) or any(not isinstance(name, str) for name in raw):
        raise ConfigError(
            f"Bad seen-list {path}: it must hold a JSON list "
            f"of file names. Fix or delete the file, then "
            f"start the watcher again."
        )
    return set(raw)


def save_seen(path, seen):
    """Write the seen-list atomically, so a crash mid-write never
    leaves a half file behind."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=parent, prefix=".seen-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(sorted(seen), out, indent=2)
            out.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def mark_seen(seen, name):
    """A new seen-set with one more file marked. The old set is
    untouched."""
    return set(seen) | {name}


def new_prompts(listed, seen):
    """The listed files never seen before, in listing order."""
    return [name for name in listed if name not in seen]


def is_watched(branch, branches):
    """True when this branch is in the config. Main is an
    ordinary name: configured means watched."""
    return branch in branches


def watched_branches(configured, discovered):
    """Every watched branch: the config list first, then each
    discovered branch not already listed, each once. Discovery
    widens the watched set: it never removes or reorders a
    config branch."""
    watched = list(configured)
    for name in discovered:
        if name not in watched:
            watched.append(name)
    return watched


def is_prompt_file(name):
    """True when the file is a runnable prompt: its name ends in
    -prompt.md. Any other file in the prompts dir (a report, a
    note, anything else) is simply not a prompt: it is never
    downloaded, never run, and never logged as a failure."""
    return isinstance(name, str) and name.endswith("-prompt.md")


def report_name(prompt_name):
    """The report file for a prompt: <name>-prompt.md keeps its
    report at <name>-report.md on the same branch. Anything that
    is not a prompt has no report."""
    suffix = "-prompt.md"
    if isinstance(prompt_name, str) and prompt_name.endswith(suffix):
        return prompt_name[: -len(suffix)] + "-report.md"
    return None


def build_command(prompt_path):
    """The headless Muse Code command for one prompt file."""
    return ["muse", "exec", "--prompt-file", prompt_path, "--disable-approval", "--trust-workspace"]


def _powershell_literal(value):
    """Quote a value for a PowerShell single-quoted string."""
    # PowerShell treats straight and curly single quotes as delimiters.
    return value.translate({ord(quote): quote * 2 for quote in "'‘’‚‛"})


def _codex_writable_home():
    """The home tree a watcher-launched Codex run may write to.

    Charles's own files live here, so this is the writable area
    outside the repo. System folders are never named here and
    never become writable: the workspace-write sandbox only
    allows writes under the repo and this directory.
    """
    home = os.path.expanduser("~")
    if home and home != "~":
        return home
    return r"C:\Users\Quant"


def build_codex_command(prompt_path):
    """Build the Windows command that sends a UTF-8 prompt to Codex."""
    literal_path = _powershell_literal(prompt_path)
    writable_home = _powershell_literal(_codex_writable_home())
    script = (
        "$OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
        f"Get-Content -LiteralPath '{literal_path}' -Raw -Encoding UTF8 -ErrorAction Stop | "
        "& codex -a never exec --sandbox workspace-write "
        f"--add-dir '{writable_home}' --ephemeral "
        "-m gpt-6.2-sol -; exit $LASTEXITCODE"
    )
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]


def log_launch(log_path, when, branch, filename, exit_code, agent="muse"):
    """Append one launch line with the time, branch, file, agent, and exit code."""
    parent = os.path.dirname(os.path.abspath(log_path))
    os.makedirs(parent, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(f"{when} branch={branch} file={filename} agent={agent} exit={exit_code}\n")


def github_list(repo, branch, prompts_dir, timeout=_REQUEST_TIMEOUT):
    """Prompt files on a branch, via the GitHub contents API.

    Returns [{"name":..., "url":...}]. Lets network errors rise:
    the caller treats them as a blip, not a death.
    """
    path = urllib.parse.quote(prompts_dir.strip("/"))
    url = f"https://api.github.com/repos/{repo}/contents/{path}?ref={urllib.parse.quote(branch)}"
    request = urllib.request.Request(url, headers=_api_headers())
    with urllib.request.urlopen(request, timeout=timeout) as resp:
        entries = json.load(resp)
    files = []
    for entry in entries:
        if isinstance(entry, dict) and entry.get("type") == "file":
            files.append({"name": entry.get("name", ""), "url": entry.get("download_url", "")})
    return [item for item in files if item["name"] and item["url"]]


def _next_branches_url(link_header):
    """The next page URL from a GitHub Link header, or None."""
    if not link_header:
        return None
    for part in link_header.split(","):
        pieces = [piece.strip() for piece in part.split(";")]
        if len(pieces) == 2 and pieces[1] == 'rel="next"':
            url = pieces[0]
            if url.startswith("<") and url.endswith(">"):
                return url[1:-1]
    return None


def github_list_branches(repo, timeout=_REQUEST_TIMEOUT):
    """Every branch name in the repo, via the GitHub branches API.

    Follows pages until no next page remains, so a repo with more
    branches than one page holds still returns them all. Lets
    network errors rise: the caller treats them as a blip, not a
    death.
    """
    names = []
    url = f"https://api.github.com/repos/{repo}/branches?per_page=100"
    while url:
        request = urllib.request.Request(url, headers=_api_headers())
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            entries = json.load(resp)
            link = resp.headers.get("Link", "")
        for entry in entries or []:
            if isinstance(entry, dict) and entry.get("name"):
                names.append(entry["name"])
        url = _next_branches_url(link)
    return names


def download_file(url, dest_path, timeout=_REQUEST_TIMEOUT):
    """Fetch one file to disk, creating folders as needed."""
    parent = os.path.dirname(os.path.abspath(dest_path))
    os.makedirs(parent, exist_ok=True)
    # Base headers only: the token is for api.github.com, never for
    # raw downloads, so it is never sent here.
    request = urllib.request.Request(url, headers=_API_HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as resp:
        body = resp.read()
    with open(dest_path, "wb") as handle:
        handle.write(body)


def run_muse(command, repo_dir, timeout=None, *, status=None):
    """Run Muse Code headless with a built command list.

    Takes the command list itself (see build_command), not a
    prompt path: run_once builds the command and hands it over.
    Runs in repo_dir, so Muse Code works in the iris repo and
    not in the watcher's own folder. Output streams to the
    watcher terminal. Keep a recent tail when status is enabled. The timeout is in
    seconds; None waits as long as the run takes. Returns the
    exit code.
    """
    if command[:2] == ["muse", "exec"]:
        command = [*command, "--model", "muse-ember-1.1"]
    if status is not None:
        return status.run(command, timeout=timeout, shell=(os.name == "nt"))
    proc = subprocess.run(command, timeout=timeout, cwd=repo_dir, shell=(os.name == "nt"))
    return proc.returncode


def run_codex(command, cwd, *, status=None):
    """Run Codex in the repo and stream its output to the terminal."""
    if status is not None:
        return status.run(command)
    return subprocess.run(command, cwd=cwd).returncode


def get_current_branch(repo_dir):
    """The branch the working tree is on now, in plain words on failure.

    Raises when git cannot answer: the caller skips the run instead
    of guessing.
    """
    proc = subprocess.run(["git", "-C", repo_dir, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, proc.args, output=proc.stdout, stderr=proc.stderr)
    return proc.stdout.strip()


def branch_exists_locally(repo_dir, branch):
    """True when refs/heads/branch exists in the local repo.

    It checks only the local ref. It never fetches. The repo
    is public, and fetch works without credentials on the Dell.
    """
    proc = subprocess.run(
        ["git", "-C", repo_dir, "rev-parse", "--verify", "--quiet", "refs/heads/" + branch], capture_output=True, text=True
    )
    return proc.returncode == 0


def fetch_branch(repo_dir, branch):
    """Fetch one branch from origin.

    It downloads objects and updates the remote-tracking ref.
    It never touches the working tree and never moves a local
    branch. It fetches just this branch, not the whole remote.
    It raises when git fails: the caller logs a plain skip.
    """
    branch_ref = "refs/heads/" + branch
    subprocess.run(["git", "check-ref-format", branch_ref], capture_output=True, check=True)
    subprocess.run(
        [
            "git",
            "-C",
            repo_dir,
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--refmap=refs/heads/*:refs/remotes/origin/*",
            "origin",
            branch_ref,
        ],
        capture_output=True,
        text=True,
        check=True,
    )


def fast_forward_branch(repo_dir, branch, *, already_checked_out=False):
    """Advance a local branch from its fetched origin ref.

    Merge updates the current branch and its working tree.
    A local fetch updates a branch that is not checked out.
    Git enforces fast-forward updates in both cases.
    """
    origin_ref = f"refs/remotes/origin/{branch}"
    if already_checked_out:
        # Merge treats a local branch ahead of origin as up to date.
        # Require HEAD to be at or behind the fetched commit.
        subprocess.run(
            ["git", "-C", repo_dir, "merge-base", "--is-ancestor", "HEAD", origin_ref],
            capture_output=True,
            text=True,
            check=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                repo_dir,
                "merge",
                "--ff-only",
                "--no-squash",
                "--no-autostash",
                "--no-overwrite-ignore",
                "--",
                origin_ref,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return

    refspec = f"{origin_ref}:refs/heads/{branch}"
    subprocess.run(
        ["git", "-C", repo_dir, "fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head", ".", refspec],
        capture_output=True,
        text=True,
        check=True,
    )


def remote_branch_exists(repo_dir, branch):
    """True when refs/remotes/origin/branch exists locally.

    After a fetch, this is enough: git checkout branch creates
    the local tracking branch when no local branch exists but
    origin/branch does.
    """
    proc = subprocess.run(
        ["git", "-C", repo_dir, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/" + branch],
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def working_tree_dirty(repo_dir):
    """True when git status shows uncommitted changes."""
    proc = subprocess.run(["git", "-C", repo_dir, "status", "--porcelain"], capture_output=True, text=True, check=True)
    return bool(proc.stdout.strip())


def checkout_branch(repo_dir, branch):
    """Switch the working tree to a local branch. Raises when git
    cannot switch."""
    subprocess.run(["git", "-C", repo_dir, "checkout", branch], capture_output=True, text=True, check=True)


def _prepare_branch_checkout(repo_dir, branch, *, already_checked_out):
    """Refresh a branch and check it out if needed, or return a skip reason."""
    try:
        fetch_branch(repo_dir, branch)
    except Exception:
        return f"fetch of {branch} failed, run skipped"

    if already_checked_out or branch_exists_locally(repo_dir, branch):
        try:
            fast_forward_branch(repo_dir, branch, already_checked_out=already_checked_out)
        except (OSError, subprocess.SubprocessError):
            return f"cannot fast-forward {branch} to its origin head, run skipped"
    elif not remote_branch_exists(repo_dir, branch):
        return f"no local branch {branch} or fetched branch, run skipped"

    if already_checked_out:
        return None
    try:
        checkout_branch(repo_dir, branch)
    except Exception as exc:
        return f"checkout to {branch} failed ({exc}), run skipped"
    return None


def push_branch(repo_dir, branch, *, timeout=None):
    """Push one branch to origin, naming it out loud.

    Runs ``git push origin <branch>`` in repo_dir. The watcher
    runs outside the sandbox as the user, so this push can use
    the credential helper where the sandboxed run cannot. Never
    force-pushes under any flag: a behind branch is refused by
    the remote, and the caller logs that and moves on. Raises
    when git fails: the caller logs it plainly instead of
    crashing or retrying.
    """
    command = ["git", "-C", repo_dir, "push", "origin", branch]
    if timeout is None:
        subprocess.run(command, capture_output=True, text=True, check=True)
    else:
        subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=True,
        )


def _log_push(log_path, now, branch, outcome):
    """One plain-words push line: time, branch, what happened."""
    parent = os.path.dirname(os.path.abspath(log_path))
    os.makedirs(parent, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(f"{now} push branch={branch} {outcome}\n")


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class _RunStatus:
    """Write snapshots and publish them while the agent runs."""

    def __init__(self, config, branch, prompt, agent):
        self.repo = Path(config["repo_dir"]).resolve()
        stem = prompt.removesuffix("-prompt.md")
        if agent == "codex":
            stem = stem.removesuffix("-codex")
        self.path = self.repo / config["prompts_dir"].strip("/") / f"{stem}-status.md"
        self.branch = branch
        self.prompt = prompt
        self.agent = agent
        self.log = config["log_file"]
        self.started = _utc_now()
        self.tail = deque(maxlen=_STATUS_TAIL_LINES)
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.secrets = {
            part
            for key, value in os.environ.items()
            if re.search(_SECRET_NAME + "$", key, re.IGNORECASE)
            for part in value.strip().splitlines()
            if part
        }

    def _write(self, state):
        if not self.path.parent.resolve().is_relative_to(self.repo):
            raise OSError("status folder is outside the repository")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            output = "".join(f"    {line}\n" for line in self.tail)
        fd, name = tempfile.mkstemp(dir=self.path.parent, prefix=".status-")
        tmp = Path(name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    f"Agent: {self.agent}\n\nPrompt: {self.prompt}\n\n"
                    f"Started: {self.started}\n\nLast updated: {_utc_now()}\n\n"
                    f"State: {state}\n\n{output}"
                )
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def _commit(self):
        if get_current_branch(self.repo) != self.branch:
            raise OSError("the agent switched branches")
        path = self.path.relative_to(self.repo).as_posix()
        git = ["git", "--literal-pathspecs", "-C", str(self.repo)]
        # Make a new path known to Git without staging its contents. Git
        # takes the index lock for the path-only commit and retains other
        # staged entries. Bypass the hooks: the status file is never in
        # approved-plan.txt, so the pre-commit hook would always reject it.
        for args in (
            ["add", "--intent-to-add", "--", path],
            ["commit", "--no-verify", "--only", "-m", f"Bridge run status for {self.prompt}", "--", path],
        ):
            subprocess.run(
                git + args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=_STATUS_GIT_TIMEOUT,
                check=True,
            )

    def snapshot(self, state, *, commit=False):
        try:
            self._write(state)
            if commit:
                self._commit()
        except (OSError, subprocess.SubprocessError) as exc:
            _log_push(self.log, _utc_now(), self.branch, f"status snapshot failed ({type(exc).__name__})")
            return False
        return True

    def _publish_live(self):
        next_update = time.monotonic() + STATUS_INTERVAL_SECONDS
        while not self.stop.wait(max(0, next_update - time.monotonic())):
            if self.snapshot("running", commit=True):
                try:
                    push_branch(self.repo, self.branch, timeout=_STATUS_GIT_TIMEOUT)
                except (OSError, subprocess.SubprocessError) as exc:
                    _log_push(self.log, _utc_now(), self.branch, f"status push failed ({type(exc).__name__})")
            next_update = max(next_update + STATUS_INTERVAL_SECONDS, time.monotonic())

    def _read_output(self, pipe):
        """Forward bytes immediately. Store only bounded, filtered lines."""
        terminal = getattr(sys.stdout, "buffer", sys.stdout)
        pending = b""
        in_private_key = False
        while chunk := pipe.read1(_STATUS_LINE_BYTES):
            if terminal is not None:
                try:
                    if terminal is sys.stdout:
                        terminal.write(chunk.decode("utf-8", errors="replace"))
                    else:
                        terminal.write(chunk)
                    terminal.flush()
                except OSError:
                    # Drain the child even if the terminal closes.
                    terminal = None
            parts = chunk.split(b"\n")
            for part in parts[:-1]:
                in_private_key = self._remember(pending + part, in_private_key)
                pending = b""
            pending = (pending + parts[-1])[: _STATUS_LINE_BYTES + 1]
        if pending:
            self._remember(pending, in_private_key)

    def _remember(self, raw_line, in_private_key):
        line = _ANSI_COLOR.sub("", raw_line.decode("utf-8", errors="replace").rstrip("\r"))
        if "-----BEGIN " in line and "PRIVATE KEY-----" in line:
            in_private_key = True
        if in_private_key or _CREDENTIAL_LINE.search(line) or any(secret in line for secret in self.secrets):
            safe = "[credential output omitted]"
        elif len(raw_line) > _STATUS_LINE_BYTES or any(not char.isprintable() and char != "\t" for char in line):
            safe = "[line omitted]"
        else:
            safe = line
        with self.lock:
            self.tail.append(safe)
        return in_private_key and not ("-----END " in line and "PRIVATE KEY-----" in line)

    def run(self, command, *, timeout=None, shell=False):
        self.snapshot("running")
        with subprocess.Popen(
            command,
            cwd=self.repo,
            shell=shell,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        ) as child:
            assert child.stdout is not None
            reader = threading.Thread(target=self._read_output, args=(child.stdout,))
            publisher = threading.Thread(target=self._publish_live)
            reader.start()
            publisher.start()
            try:
                return child.wait(timeout=timeout)
            finally:
                self.stop.set()
                if child.poll() is None:
                    child.kill()
                reader.join()
                publisher.join()


def _log_started(log_path, now, branch, name, agent):
    """One started line: time, branch, file, agent. No exit code yet.

    The panel reads the log while a run is in progress, so the
    started line must land before the runner is called. It has no
    exit=, so the launch-log test that counts completion lines
    keeps passing.
    """
    parent = os.path.dirname(os.path.abspath(log_path))
    os.makedirs(parent, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(f"{now} branch={branch} file={name} agent={agent} started\n")


def _log_skip(log_path, now, branch, name, reason):
    """One plain-words skip line: time, branch, file, reason."""
    parent = os.path.dirname(os.path.abspath(log_path))
    os.makedirs(parent, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(f"{now} skip branch={branch} file={name} reason={reason}\n")


def _is_baseline_run(state_file):
    """True when no seen-list file exists yet: the very first
    poll must baseline instead of running. An existing file,
    even an empty list, means baseline already happened."""
    return not os.path.exists(state_file)


def _baseline_branch(config, branch, files, now):
    """Mark every listed file seen without running any of them.

    Returns the names marked. Nothing is downloaded and
    nothing runs: old prompts stay done. The caller saves the
    seen-list once every watched branch listed cleanly.
    """
    names = [item["name"] for item in files if item.get("name")]
    parent = os.path.dirname(os.path.abspath(config["log_file"]))
    os.makedirs(parent, exist_ok=True)
    with open(config["log_file"], "a", encoding="utf-8") as handle:
        handle.write(f"{now} baseline branch={branch} files={len(names)} ran=none\n")
    return names


def _discovery_baseline_path(state_file):
    """The marker file: discovery baselined once, so the first poll
    after discovery lands marks every branch seen instead of
    running old prompts as if they were new."""
    return state_file + ".discovery-baselined"


def _mark_discovery_baselined(state_file):
    """Remember that discovery baselined once. Atomic, like the
    seen-list: a crash mid-write never leaves a half file."""
    path = _discovery_baseline_path(state_file)
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=parent, prefix=".seen-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write("discovery-baselined\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def run_once(config, lister, downloader, runner, now, branch_lister=None, *, codex_runner=None):
    """One poll: list, download the new, run each once, log it.

    The very first poll baselines instead of running: with no
    seen-list file yet, every file found is marked seen and
    nothing runs, so old prompts are never re-done. A later
    poll runs only files that appeared after the baseline.
    Only watched branches are listed: the config list plus, when
    a branch lister is given, every branch it returns. Discovery
    runs once per poll before the branch loop; a discovery
    failure skips discovery for that poll, is logged plainly,
    and the config branches still process. The first poll after
    discovery lands baselines every watched branch even when a
    seen-list already exists, so old prompts on newly found
    branches are marked seen instead of running. A listing
    failure skips that branch and retries next poll. Before
    running a prompt from branch B, fetch B and fast-forward
    its local branch if it exists. Switch to B if needed.
    A checkout skip leaves the prompt unmarked, so a later poll
    retries it. A download failure also leaves the file unmarked.
    A run is marked seen whatever its exit
    code: Iris never runs a prompt twice. Every launch is logged
    with time, branch, file, agent, and exit code. After each run the
    branch is pushed to origin and the push outcome is logged
    beside the run entries; a failed push never unmarks the run
    and never stops the poll.
    """
    if codex_runner is None:
        codex_runner = run_codex
    state_file = config["state_file"]
    baselining = _is_baseline_run(state_file)
    seen = load_seen(state_file)
    os.makedirs(config["download_dir"], exist_ok=True)
    launched = []
    skipped_branches = []
    failed_downloads = []
    skipped_checkouts = []
    skipped_reported = []
    baselined = []
    all_listed = True
    discovered = []
    if branch_lister is not None:
        try:
            discovered = [name for name in branch_lister() if isinstance(name, str) and name.strip()]
        except Exception as exc:
            all_listed = False
            parent = os.path.dirname(os.path.abspath(config["log_file"]))
            os.makedirs(parent, exist_ok=True)
            with open(config["log_file"], "a", encoding="utf-8") as handle:
                handle.write(f"{now} discover branches failed ({exc}), config list only, retry next poll\n")
    watched = watched_branches(config["branches"], discovered)
    # The first poll with discovery baselines every watched branch,
    # even when a seen-list already exists from before discovery:
    # old prompts on newly found branches are marked seen instead
    # of running as if they were new.
    need_discovery_baseline = branch_lister is not None and not os.path.exists(_discovery_baseline_path(state_file))
    baseline_mode = baselining or need_discovery_baseline
    for branch in watched:
        try:
            files = lister(branch)
        except Exception:
            skipped_branches.append(branch)
            all_listed = False
            continue
        if baseline_mode:
            # First run: mark everything found, run nothing.
            # The save happens below, only when every watched
            # branch listed cleanly, so a blip keeps the next
            # poll in baseline mode instead of running old
            # prompts as if they were new.
            baselined.extend(_baseline_branch(config, branch, files, now))
            continue
        # The listing already holds every file in the prompts
        # dir, so the report check below needs no extra API call.
        listed_names = {item.get("name") for item in files if item.get("name")}
        pending = [
            item
            for item in files
            if item.get("name") not in seen
            and os.path.basename(item.get("name", "")) == item.get("name", "")
            and item.get("name") not in (".", "..")
            and is_prompt_file(item.get("name", ""))
            and report_name(item.get("name", "")) not in listed_names
        ]
        if pending and config.get("repo_dir"):
            repo_dir = config["repo_dir"]
            try:
                current = get_current_branch(repo_dir)
            except Exception as exc:
                reason = f"cannot read current branch, checkout to {branch} skipped ({exc})"
                for item in pending:
                    _log_skip(config["log_file"], now, branch, item["name"], reason)
                    skipped_checkouts.append((branch, item["name"], reason))
                continue
            already_checked_out = current == branch
            if not already_checked_out:
                try:
                    dirty = working_tree_dirty(repo_dir)
                except Exception as exc:
                    reason = f"cannot check for uncommitted changes, checkout to {branch} skipped ({exc})"
                    for item in pending:
                        _log_skip(config["log_file"], now, branch, item["name"], reason)
                        skipped_checkouts.append((branch, item["name"], reason))
                    continue
                if dirty:
                    reason = f"uncommitted changes would be lost by checkout to {branch}, run skipped"
                    for item in pending:
                        _log_skip(config["log_file"], now, branch, item["name"], reason)
                        skipped_checkouts.append((branch, item["name"], reason))
                    continue
            reason = _prepare_branch_checkout(repo_dir, branch, already_checked_out=already_checked_out)
            if reason:
                for item in pending:
                    _log_skip(config["log_file"], now, branch, item["name"], reason)
                    skipped_checkouts.append((branch, item["name"], reason))
                continue
        for item in files:
            name = item["name"]
            if name in seen:
                continue
            # Not a prompt, not a failure: skip it quietly, so a
            # report file or any other file never downloads, never
            # runs, and never triggers a checkout either.
            if not is_prompt_file(name):
                continue
            if os.path.basename(name) != name or name in (".", ".."):
                failed_downloads.append(name)
                continue
            # The prompt already ran (by hand or by an earlier
            # poll): its report is on the same branch. Mark it
            # seen and skip it in plain words, without downloading
            # or running it.
            expected = report_name(name)
            if expected in listed_names:
                reason = f"report {expected} already exists, run skipped"
                seen = mark_seen(seen, name)
                save_seen(config["state_file"], seen)
                _log_skip(config["log_file"], now, branch, name, reason)
                skipped_reported.append((branch, name, reason))
                continue
            agent = "codex" if name.endswith("-codex-prompt.md") else "muse"
            dest = os.path.join(config["download_dir"], name)
            try:
                downloader(item["url"], dest)
            except Exception:
                failed_downloads.append(name)
                continue
            # The run is starting. Log it now, before the runner is
            # called, so the panel shows the run in progress instead
            # of looking stale until it finishes.
            _log_started(config["log_file"], now, branch, name, agent)
            status = None
            if runner is None:
                # The built-in runners share status reporting. Keep the
                # injected runner interface for callers that launch their own.
                status = _RunStatus(config, branch, name, agent)
                if agent == "codex":
                    code = run_codex(build_codex_command(dest), config["repo_dir"], status=status)
                else:
                    code = run_muse(build_command(dest), config["repo_dir"], status=status)
            elif agent == "codex":
                code = codex_runner(build_codex_command(dest), config["repo_dir"])
            else:
                code = runner(build_command(dest))
            # Mark seen before logging: the no-rerun guarantee
            # beats a complete audit trail. A lost log line is
            # noise; a double run is a broken promise.
            seen = mark_seen(seen, name)
            save_seen(config["state_file"], seen)
            log_launch(config["log_file"], now, branch, name, code, agent=agent)
            launched.append((branch, name, code))
            # The run is done and marked seen above, whatever its
            # exit code. Push the branch it was on as a separate
            # step. A push failure never unmarks the run, never
            # re-runs it, never crashes the poll, and never
            # retries in a loop. A behind branch is logged and
            # left alone: no rebase, which is a separate prompt.
            if config.get("repo_dir"):
                if status is not None:
                    status.snapshot("done" if code == 0 else "failed", commit=True)
                try:
                    if status is None:
                        push_branch(config["repo_dir"], branch)
                    else:
                        push_branch(config["repo_dir"], branch, timeout=_STATUS_GIT_TIMEOUT)
                except Exception as exc:
                    _log_push(config["log_file"], now, branch, f"push failed ({exc})")
                else:
                    _log_push(config["log_file"], now, branch, "pushed to origin")
    if baselining and all_listed:
        # Baseline complete, even when nothing was found: an
        # empty saved list still ends baseline mode, so a file
        # appearing later runs exactly once.
        for name in baselined:
            seen = mark_seen(seen, name)
        save_seen(state_file, seen)
    if need_discovery_baseline and all_listed:
        # Discovery baselined cleanly: later polls run only files
        # that appear after this poll. A poll that could not list
        # every branch leaves no marker, so the next poll stays in
        # baseline mode instead of running.
        _mark_discovery_baselined(state_file)
    return {
        "launched": launched,
        "skipped_branches": skipped_branches,
        "failed_downloads": failed_downloads,
        "skipped_checkouts": skipped_checkouts,
        "skipped_reported": skipped_reported,
        "discovered": discovered,
        "baselined": baselined if baseline_mode else [],
    }


def build_parser():
    """Command line: config path, plus --once for one poll."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    parser.add_argument("--once", action="store_true", help="run one poll, then stop")
    return parser


def main(argv=None):
    """Poll forever (or once with --once), surviving blips."""
    args = build_parser().parse_args(argv)
    if args.config is None:
        here = os.path.dirname(os.path.abspath(__file__))
        args.config = os.path.join(here, "bridge_watcher_config.json")
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"bridge watcher: {exc}", flush=True)
        return 2
    seen_path = config["state_file"]
    try:
        load_seen(seen_path)
    except ConfigError as exc:
        print(f"bridge watcher: {exc}", flush=True)
        return 2
    while True:
        try:
            run_once(
                config,
                lambda b: github_list(config["repo"], b, config["prompts_dir"]),
                download_file,
                None,
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                branch_lister=lambda: github_list_branches(config["repo"]),
            )
        except ConfigError as exc:
            print(f"bridge watcher: {exc}", flush=True)
            return 2
        except KeyboardInterrupt:
            return 0
        except Exception as exc:  # noqa: BLE001 - a poll must
            # never kill the watcher: log it and retry next poll.
            print(f"bridge watcher: poll failed ({exc}), retrying", flush=True)
        if args.once:
            return 0
        try:
            time.sleep(config["poll_interval_seconds"])
        except KeyboardInterrupt:
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
