# ML filing cabinet app — build prompt for Codex

Model: GPT-6.2-Sol. This is a one-shot build, be thorough: read the
whole prompt, build the complete app, run the smoke pass, report the
results. Own-use tool, not a product — prefer working code over
process. If a simpler or sturdier way to do something in here
exists, say so once in your report, then do what this prompt says.
Do not nag it again.

## Outcome, in one sentence

Build a small app on the Dell that files Charles's ML experiment
artifacts and lets him browse, search, and file everything from one
place — because right now 119 items sit in Downloads and the run
JSONs are mixed in with everything else.

## Where the app is built (read this — the sandbox decides it)

You run inside the Iris repo working directory, sandboxed to writes
inside the repo. Build the app in `ml-cabinet-app/` at the repo root.
Touch NO other repo file. Create no file outside `ml-cabinet-app/`.
Do not commit anything yourself; do not touch git. Do not create
`.exe`, `dist/`, `build/`, `*.db`, `.pytest_cache/`, `*.spec` files,
and never write a secret anywhere. The watcher pushes this branch
after you finish; Charles moves the folder to Documents himself.

The app, when RUN (by Charles, outside the sandbox), works on:
- `C:\Users\Quant\Downloads` — where run artifacts land
- `C:\Users\Quant\Documents\ml-cabinet\` — the archive it builds

The build location (repo) and the runtime locations (Downloads,
Documents) are different on purpose. Do not confuse them.

## Runtime

Dell, Windows. Python 3.14, venv `.venv314` (the Iris venv). UI:
native window with PySide6 (already in the venv for Iris work). If
PySide6 import fails, fall back to tkinter (ships with Python). No
new installs, no network calls.

## What it files (v1 scope)

SNC run artifacts, the ones that pile up in Downloads:
- `diagnose-edit-real-v*.json` — run results, 3 per version
  (selectivity / old / random)
- `diagnose-edit-real-v*.manifest.json` — hashes, MLflow run IDs,
  carrier
- `mlflow-v*.db` — MLflow SQLite database per version
- `neuronic-cultivation-test-spec.md` — the spec (indexed, not moved)
- `*.md` research reports under the ML folders (indexed, not moved)

Out of scope v1: any sync to another machine, editing JSONs, running
an MLflow server, touching files outside the patterns above.

## The index (the cabinet, not a new database)

One JSON file next to the archive: `ml-cabinet/index.json`. Source of
truth stays the artifacts themselves (JSONs + manifests). The index
is derived: per run version — date, carriers present, test count,
model/dataset hashes, MLflow run IDs, diagnostic keys present
(`message_swap`, `single_layer_24`, `downstream_decode`,
`slot_decode`, …), per-fact generations (old/new answer, flipped?).
One free-text note field per run, stored in the index, editable in
the app. Do NOT parse the spec for verdicts — verdicts go in the
note field, written by Charles. Rebuild the index from the archive
on launch (scan + parse); filing updates it.

## Features

1. Browse: run list (newest first); per-run detail — carriers,
   hashes, MLflow IDs, diagnostic keys, per-fact rows with
   generations and flip status.
2. Search: one box — by version, fact id (edit-01/02/05), answer
   (Paris, Osaka, Toronto…), carrier, date. Matches across runs.
3. File: a "File new downloads" button. Scans
   `C:\Users\Quant\Downloads` for the patterns above, MOVES each
   match into the archive (into `runs/v<nn>/`), updates the index,
   reports what moved. Never deletes. Never touches anything
   outside the patterns. Filing is reversible by moving a file back.

## Safety

- Never delete a file. Filing = move into the archive only.
- Never modify a JSON, manifest, or database — read-only except the
  index and the note field.
- If a file doesn't parse, index it by filename + date and flag it
  in the UI — don't crash, don't skip silently.

## Smoke pass (run it and report the results in your report file)

The sandbox blocks writes outside the repo, so the live filing test
is Charles's job when he runs the app. Your smoke pass:

1. Launch the app from the repo folder. It must index the existing
   Downloads pile READ-ONLY — the v6, v12, v13, v14, v15 JSONs that
   are there now, plus whatever else matches. Report how many runs
   it found.
2. Filing logic test, in a scratch dir INSIDE the repo (create
   `ml-cabinet-app/_smoke/`, delete it afterwards): put a copy of a
   real run JSON in a fake Downloads folder, run the filer against
   it, confirm it lands in the fake archive and the index shows it.
   Report the result. Delete the scratch dir when done.
3. Search `edit-05`: returns rows from every run that has it.
   Report the count.
4. Open the v15 run detail: shows 3 carriers, model hash starting
   `1b999c10`, dataset hash starting `e8ec6e3b`, the 3 MLflow run
   IDs, and the `downstream_decode` + `slot_decode` keys. Report
   what you saw.
5. Report: the exact command to launch the app, what the smoke
   pass showed step by step, and anything that doesn't work yet.
   Write it all in your report file
   (`prompts/ml-filing-cabinet-codex-report.md`).

## Files

- All app code under `ml-cabinet-app/` at the repo root.
- A short README in `ml-cabinet-app/` — what it is, how to launch
  it, where the archive lives.
- No other repo files touched. No unplanned files outside
  `ml-cabinet-app/`.
