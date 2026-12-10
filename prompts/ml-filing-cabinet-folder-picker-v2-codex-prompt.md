# ML filing cabinet v1.1 — configurable source and archive folders (re-file)

Model: GPT-6.2-Sol (Codex). One-shot, small change to the app you
already built. Be thorough: read the whole prompt, make the change,
run the smoke pass, report the results. Own-use tool, not a product
— prefer working code over process. If a simpler or sturdier way to
do something in here exists, say so once in your report, then do
what this prompt says. Do not nag it again.

## Re-file note: the sandbox is done

The v1 prompt for this change ran and correctly waited: the watcher
then confined Codex to the repo, so it could not write to Documents.
That is fixed. The sandbox change (branch
watcher/codex-sandbox-scope) is merged to main and the watcher is
running it: Codex now launches with `--sandbox workspace-write`
plus `--add-dir` for the home folder, so the whole laptop minus
system files is writable, including Documents. Build the change.
If you still cannot write to the app folder, stop and report that
plainly — do not build a divergent copy in the repo.

## The app, as it stands

You built it in the v1 run (branch cabinet/ml-filing-cabinet-app):
a PySide6 window (tkinter fallback) with files README.md, app.py,
cabinet.py, and your report under prompts/. It lives at
`C:\Users\Quant\Documents\ml-cabinet-app\` (confirmed by the v1
prompt run; no repo copy exists). It scans
`C:\Users\Quant\Downloads` for run artifacts
(`diagnose-edit-real-v*.json`, `*.manifest.json`, `mlflow-v*.db`),
builds an index, and a "File new downloads" button moves matches
into the archive at `C:\Users\Quant\Documents\ml-cabinet\`.

## First step: find the app, and confirm you can write there

Check Documents first, then the repo. Confirm writability by
listing the folder and writing a scratch file in it (remove the
scratch file afterwards). Do not guess which case holds.

## The change

Charles wants to point the app at a folder of his choosing — for
example an MLresults folder — instead of always scanning Downloads.

- Add a folder picker for the **source folder** (where new
  artifacts are scanned) and the **archive folder** (where filed
  runs go). Buttons in the UI, next to "File new downloads" or in
  a settings area — your call on placement, keep it simple.
- Persist the choices in a small settings file next to the app
  (for example `settings.json` in the app folder). The settings
  file is not an artifact: never file it, never index it.
- Defaults stay exactly as now: source Downloads, archive
  `Documents\ml-cabinet`. Nothing breaks for the current setup.
- When the source folder changes, rebuild the index from the new
  source (re-scan). "File new downloads" uses the chosen source
  and files into the chosen archive.
- Safety unchanged: never delete a file; filing is a move into the
  archive only; never modify a JSON, manifest, or database; an
  unparseable file is indexed by filename + date and flagged, not
  skipped silently.

## Files

- Change only the app folder's files (app.py, cabinet.py, README).
- Add the settings file. No other files, no other repo files.
  Do not commit anything yourself; do not touch git.

## Smoke pass (run it and report the results)

1. Launch the app. Confirm it starts with the current defaults
   (Downloads source) and still shows the runs it found in v1.
2. Point the source at a scratch folder INSIDE the app folder
   (create it, delete it afterwards) holding a copy of a real run
   JSON. Confirm the index rebuilds from the scratch source.
3. File from the scratch source into a scratch archive (also
   inside the app folder, deleted afterwards). Confirm the file
   lands in the scratch archive and the index shows it.
4. Restore the defaults (Downloads source) and confirm the app
   shows the original runs again.
5. Report: the exact command to launch the app, what the smoke
   pass showed step by step, and anything that doesn't work yet.

Write the report in the app folder (next to the v1 report) AND
print the full report text to stdout at the end, so it is captured
in the run status.
