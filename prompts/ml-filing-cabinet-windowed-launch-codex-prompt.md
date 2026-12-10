# ML Filing Cabinet — windowed launch, no console (Codex, standard effort)

You are Codex (GPT-6.2-Sol), working on Charles's own-use ML Filing Cabinet app on his Dell. One shot, standard effort. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you change anything)

Are you sure this needs a code change? The simpler alternative is that the launch is already windowed somewhere (a shortcut, a .pyw file, a launcher) and Charles is just starting it the console way. Check how the app is actually launched first. If the fix is changing one launch command, do that — do not rebuild the app.

## Where things are

- App: `C:\Users\Quant\Documents\ml-cabinet-app\` — find it first. If it is not there, stop and report that the app was not found; do not build a second copy anywhere else.
- Archive: `C:\Users\Quant\Documents\ml-cabinet\`
- Source folder: `C:\Users\Quant\Downloads`
- Watcher sandbox is widened and live (merged to main): your command runs `--sandbox workspace-write --add-dir '<home>'`, so Documents is writable. If a write is still blocked, report the exact block instead of working around it.

## Background

Charles's rule, set 2026-12-10: finished apps must run windowed, with no console/terminal window popping up. Reason: terminal pop-ups are annoying to deal with when using the bridge/watcher prototype. The same rule already applies to the Iris app mode (packaged exe, windowed, no console) and to the Sealforge IDE. The cabinet app currently launches through `python.exe`, which shows a console window.

## Task

1. Find how the app is launched today (entry point, any .bat / shortcut / launcher script, and how Charles starts it — check the app folder for launch files).
2. Make that launch windowed, with no console window — e.g. `pythonw.exe` instead of `python.exe`, or the equivalent for whatever launcher is in use. Pick the mechanism that fits the existing launch; say which you picked in the status file.
3. Verify by launching the app the way Charles does: confirm no console/terminal window appears, the app opens, the Runs tab still lists the runs, and the Spec and reports tab still lists the spec and the five full-data reports. Use a read-only launch where the app supports it.
4. Report what was wrong, what changed (files + lines), how the app is launched now, and the verification result to stdout and to `prompts/ml-filing-cabinet-windowed-launch-status.md` in this branch.

## Do not

- Delete, move, or modify any artifact (JSON, manifest, database, Markdown). Read-only except the app's own code/launcher and the status file.
- Touch `runs/` or `index.json` except through the app's own code paths.
- Change the Runs tab, the Spec and reports tab, the filing flow, or the tab design. Launch only.
- Commit or push anything. Do not restart the watcher.
