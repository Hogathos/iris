# Sealforge Slice 1 review pass

Date: 2026-12-11. Reviewer: Muse Ember 1.1 (muse-ember-1.1).
Scope: Sealforge commits `bc4c1d3` and `0473cb3`. Review only. No Sealforge file changed.

## Verdict: fix-first

The inbox code passes the tamper falsification test. The watcher refuses a changed prompt and does not execute it.
The slice must not ship as landed for four reasons:

1. Seven of the eleven passing tests are not committed. A clean checkout runs four tests only.
2. The canary spec and plan in Sealforge do not name `inbox.py`. The spec text still describes the old watcher path.
3. Sealforge has no `.gitignore`. Cache folders and `.pyc` files sit beside the tracked files and invite a bad commit.
4. A crash after the claim write leaves a permanent "sent, no report" row. The watcher writes no failure record in that case.

Small fixes close each point. No redesign is needed. The exact commands and outputs are at the end.

## 1. Test count discrepancy

Result: PASS on the count. FAIL on status text coverage.

The inbox prompt names five behaviors (`prompts/sealforge-slice1-inbox-codex-prompt.md:52`).
Four test items ran. Two behaviors share one test function through parametrization. No behavior lacks a run.

| Behavior | Test | Evidence |
|---|---|---|
| 1. Empty inbox writes no status | `test_empty_inbox_writes_no_status` | `tests/test_bridge_inbox.py:27` asserts the status file does not exist |
| 2. Fake command runs once, exit 0, marker shown | `test_poll_records_one_result_and_never_runs_it_again[0]` | Lines 51-54 assert `exit_code == 0` and the output tail |
| 3. Second poll re-runs nothing | Both `[0]` and `[7]` cases | Lines 56-58 assert the counter stays `1` and the status lines stay equal |
| 4. Orphan file is not executed | `test_orphan_has_status_without_a_launch` | Lines 61-69 poll twice, then assert one line with status `orphaned` |
| 5. Failing command records nonzero exit, no retry | `test_poll_records_one_result_and_never_runs_it_again[7]` | Line 53 asserts `exit_code == 7`. Lines 56-58 assert no re-run |

Defect: no test asserts the status string for cases 2 and 5. The code writes `report pulled` or `failed` at `bridge_app/inbox.py:73`.
The tests assert the exit code only. The panel displays the status string, so the visible text has no test.
Fix: add one assertion per case. Keep the shared test function.

## 2. Falsification test

Result: PASS. The test passes against the current code. The watcher is not proved wrong on this axis.

Chosen axis: the prompt changes after approval. The test sends one approved prompt through `send_prompt`.
The test then replaces the prompt file text. The test polls once. The test asserts the agent never ran.
The agent in the test writes a counter file on each run. The counter file must stay absent.

```python
import json
import sys
from datetime import UTC, datetime

from bridge_app.inbox import poll_once
from bridge_app.send import send_prompt

NOW = datetime(2026, 12, 11, 15, tzinfo=UTC)


def test_tampered_prompt_never_executes(tmp_path):
    prompts = tmp_path / "inbox"
    prompts.mkdir()
    journal = tmp_path / "journal.jsonl"
    status = tmp_path / "status.jsonl"
    counter = tmp_path / "counter.txt"
    agent_code = (
        "import sys; "
        "from pathlib import Path; "
        "Path(sys.argv[1]).open('a').write('1'); "
        "print(sys.stdin.read())"
    )
    prompt_id = send_prompt(
        "approved text",
        approved_at=NOW,
        prompt_dir=prompts,
        journal_path=journal,
        command=(sys.executable, "-c", agent_code, str(counter)),
    )
    (prompts / f"{prompt_id}-prompt.md").write_text("tampered text", encoding="utf-8")

    poll_once(prompts, journal, status, clock=lambda: NOW)

    assert not counter.exists()
    (line,) = status.read_text(encoding="utf-8").splitlines()
    result = json.loads(line)
    assert result["prompt_id"] == prompt_id
    assert result["exit_code"] == -1
    assert result["status"] == "failed"
    assert result["output_tail"] == ["The inbox file differs from the approved prompt."]
```

Result: `1 passed in 1.00s`. The counter file stayed absent. The status row recorded `failed` with exit `-1`.
The guard is the byte comparison at `bridge_app/inbox.py:56`. The executed input is the approved bytes from the journal, not a fresh file read.
The test file lives outside Sealforge in the sandbox temp folder. The test is not committed and no Sealforge test was edited.

Not falsified here: approval reuse in `bridge_app/main.py`. The code clears approval on text change (`main.py:74`) and consumes it on Send (`main.py:88`).
No tracked test covers the panel path. The prototype tests cover the status view only.

## 3. Locality: a new prompt type

Result: PASS within the current file shape. FAIL for a new payload shape.

`send.py` has one function and no type branch (`bridge_app/send.py:22`).
The caller passes prompt text and a command tuple. The function never names an agent, a prompt type, or a `.exe` rule.
A new prompt type needs a new caller in `main.py` only. The caller passes a different text and a different command tuple.
`poll_once` then handles the new type with no change. The watcher runs the journal command verbatim (`inbox.py:60`).

Example seam: a Review button calls `send_prompt` under `inbox_lock` with `command=("review.exe", "--headless")`.
`send.py` stays untouched. `inbox.py` stays untouched.

The seam ends at three hard-coded shapes:

- The filename suffix `-prompt.md` appears in `send.py:34`, `inbox.py:35`, and `main.py:112`.
- The journal entry holds the full prompt text as one string (`send.py:38`).
- The watcher rejects a command without a `.exe` suffix (`inbox.py:54`).

A binary payload, a second file, or a non-`.exe` agent must touch these shapes. That cost is fair to state now.

## 4. Unplanned files

Result: FAIL on repo hygiene. PASS on the tracked list.

Tracked files match the amended plan exactly. `git ls-files` shows four files:

- `bridge_app/inbox.py`
- `bridge_app/main.py`
- `bridge_app/send.py`
- `tests/test_bridge_inbox.py`

The original canary plan names three files and states "No other files" (`specs/bridge-send-approve-canary/plan.md:19`).
Charles approved the local inbox route on Dec 11, 2026 (`prompts/sealforge-slice1-inbox-codex-prompt.md:3`).
That approval adds `inbox.py` and its test. The plan file was never amended. The spec file still describes the old watcher path.

Untracked files on disk:

| Path | Lines | Finding |
|---|---:|---|
| `tests/test_bridge_send.py` | 99 | Three tests prove the committed `send.py`. Not committed. |
| `tests/test_bridge_app_slice1.py` | 152 | Four prototype tests prove part of the committed `main.py`. Not committed. |
| `bridge_app/__init__.py` | 5 | Imports `BridgeWindow` from `main.py` and pulls PySide6 into every `bridge_app` import. Not committed. |
| `specs/bridge-send-approve-canary/requirements.md` | 57 | The slice spec itself. Not committed. Text predates the inbox route. |
| `specs/bridge-send-approve-canary/plan.md` | 52 | The slice plan. Not committed. Still says no other files. |
| `specs/bridge-app-slice1/requirements.md` | 20 | Prototype spec from the setup copy. Not committed. |
| `tools/one-click-start.ps1` | 372 | Setup copy from Iris. Listed in `approved-plan.txt`. Not committed. |
| `approved-plan.txt` | 11 | Setup artifact. Lines 5-8 list `.pyc` cache paths as plan files. |
| `bridge_app/__pycache__/`, `tests/__pycache__/` | binary | Cache files. Not committed. No `.gitignore` blocks them. |
| `.pytest_cache/`, `.sealforge-test-full/`, `.sealforge-test-red/`, `.sealforge-test-verify/` | dirs | Test temp folders. Git status cannot open them under the sandbox user. |

Consequence: the 11/11 result holds on this disk only. A clean clone collects the four inbox tests and no others.
Fix: commit the send tests and the prototype tests, or drop the 11/11 claim. Amend the spec and plan to name the inbox route. Add a `.gitignore`.

## 5. Ousterhout deep module check

Result: FAIL on information leakage. PASS on depth.

### `send.py` (62 lines, one function)

Depth is good on the write side. The module hides the UUID assignment, the atomic publish by hard link (`send.py:46`), and the journal rollback on error (`send.py:55`).
A caller learns five arguments and one rule: `approved_at=None` writes nothing and returns `None` (`send.py:30`).

The caller must learn three facts the module does not state:

- The caller must hold `inbox_lock` across the call. Only `main.py:92` does this. The `send.py` comment (lines 1-12) never mentions the lock.
- The filename scheme and the journal keys are the caller's problem when the caller reads later records. `main.py` encodes both again.
- The return value is the prompt ID (`send.py:62`). The only caller discards it (`main.py:93`). The run table re-reads the journal instead.

### `inbox.py` (88 lines, `poll_once` plus `watch`)

Depth is good. `poll_once` hides the lock file, the partial-line journal read (`read_records`, line 25), the permanent claim (line 44), the no-shell subprocess (line 60), and the 10-line output tail (line 67).
A test caller learns three paths and a clock. The comment at line 1 states only that much.

The caller must read the code to learn four behaviors:

- The command must end in `.exe`, or the row fails with exit `-1` (line 54).
- The claim file is permanent. A crash before the status write loses the run with no retry (lines 2-3 state the intent, line 44 enforces it).
- The seen folder derives from the journal suffix. `journal.jsonl` becomes a folder named `journal.seen` (line 39). `journal.log` becomes the same folder.
- The status schema and the three status strings live only in lines 70-75.

### Leakage: prompt ID and journal format in three modules

Yes. The format is encoded in `send.py`, `inbox.py`, and `main.py` with no shared constant:

- `-prompt.md` suffix: `send.py:34`, `inbox.py:35`, `main.py:112`.
- Journal keys `prompt` and `command`: written at `send.py:38`, read at `inbox.py:52` and `inbox.py:57`.
- Journal key `approved_at`: written at `send.py:39`, read at `main.py:115`.
- Status keys `status` and `report_path`: written at `inbox.py:73`, read at `main.py:117`.
- Status literals `orphaned`, `failed`, `report pulled`: produced at `inbox.py:73`. The panel default literal sits at `main.py:117`.

One part is shared well. `main.py:19` imports `read_records`, `inbox_lock`, and `DATA_DIR` from `inbox.py`.
The keys and literals remain loose strings in every module. A rename in one module breaks the others with no error until runtime.
Fix when the panel grows: one small schema home for the suffix and the keys. Slice 1 can ship the literals if Charles accepts the coupling in words.

## 6. Failure observability and rollback

Result: FAIL. Two cases show a clear panel state. One case leaves a silent stuck row.

The panel builds each row from the journal (`main.py:108`). The status text comes from the status file, or the default `sent, no report` (`main.py:117`).

| Case | Panel shows | Evidence |
|---|---|---|
| Watcher down | Row `sent, no report`, blank report. Sent time comes from the prompt file time (`main.py:112`). No alert text. | No status row exists. The claim file does not exist, so a later watcher start still executes the prompt. Matches the spec teach-back. |
| Journal write fails at Send | No row at all. Message label shows `Send failed. ...` (`main.py:96`). | Approval is consumed before the call (`main.py:88`), so the human must press Approve again. The prompt text stays in the box. Probe below confirms the prompt file rollback leaves the folder empty. |
| Result never arrives: command still running | Row `sent, no report`. Blank report. | The watcher writes status only after the subprocess ends (`inbox.py:76`). The spec lists a `running` state. The code has no running state. |
| Result never arrives: crash after claim, before status | Row `sent, no report` forever. Restart does not help. | The claim is permanent (`inbox.py:44`). Only `OSError` and `ValueError` become a failed row (`inbox.py:68`). Other faults propagate with no status write. A new Send with a new prompt ID is the only path. The comment at `inbox.py:3` states this intent. The panel cannot state it. |
| Result never arrives: status append fails | Same stuck row. Worse: the watcher process exits. | The status write sits outside the try block (`inbox.py:76`). The exception reaches `watch()` with no handler (`inbox.py:81`). Later prompts in the same poll do not run. |
| Command invalid: no `.exe`, or prompt changed | Row `failed`. Blank report unless a report file exists. | Exit `-1` and the error text become the output tail (`inbox.py:68`). The tamper probe in section 2 confirms this case by execution. |

One more blind spot: an orphan prompt file with no journal row never appears in the panel.
Rows come from journal entries only (`main.py:108`). An orphan writes a status row (`inbox.py:73`) that no panel row reads.

Journal failure probe (run in the sandbox temp folder, not committed):

```text
RESULT: OSError FileNotFoundError: [Errno 2] No such file or directory: '.../missing-dir/journal.jsonl'
RESULT: prompt_dir_files=[]
RESULT: journal_exists=False
```

The rollback in `send.py:59` removes the prompt file. The bare `unlink()` call has no guard. A failed unlink masks the first error and leaves an invisible orphan.

### Rollback cost as landed

Revert cost is minutes. The two commits add four files and 362 lines, with no data migration and no remote (Sealforge has no remote; `git remote -v` prints nothing).
`git show --name-status` confirms `bc4c1d3` adds only `bridge_app/send.py`. Commit `0473cb3` adds `inbox.py`, `main.py`, and `tests/test_bridge_inbox.py`.
Reverting both commits deletes the slice code. The data folder (`DATA_DIR` at `inbox.py:14`) stays on disk and stays inert with no watcher.
The untracked tests and specs also stay on disk. Rollback loses nothing else.

## 7. Scope

Result: PASS on review size. FAIL on the whole-slice line cap.

| File | Lines (commit) | Commit |
|---|---:|---|
| `bridge_app/send.py` | 62 | `bc4c1d3` |
| `bridge_app/inbox.py` | 88 | `0473cb3` |
| `bridge_app/main.py` | 143 | `0473cb3` |
| `tests/test_bridge_inbox.py` | 69 | `0473cb3` |
| Tracked total | 362 | both commits |

The second commit hits the 300-line cap for that run exactly (88 + 143 + 69).
The whole slice totals 362 tracked lines. The spec cap reads "Diff <= ~300 lines" for the whole slice (`specs/bridge-send-approve-canary/requirements.md:33`). The slice exceeds that cap by 62 lines.
The working tree holds 768 more untracked text lines (send tests 99, prototype tests 152, one-click script 372, specs 129, plan artifact 11, `__init__.py` 5).

Four tracked files review in one pass. The panel behavior in `main.py` has no tracked test, so this review of the panel rests on code reading.
The size passes. The cap claim does not. State the cap per run, or restate the slice cap with Charles.

## Required fixes before ship

1. Commit `tests/test_bridge_send.py` and `tests/test_bridge_app_slice1.py`, or restate every test count as 4/4 tracked plus 7 untracked.
2. Amend `specs/bridge-send-approve-canary/requirements.md` and `plan.md` to name the local inbox route and `inbox.py`. Remove the old watcher-path text or mark it superseded.
3. Add a Sealforge `.gitignore` for `__pycache__/`, `.pytest_cache/`, `.sealforge-test-*/`, and `*.pyc`. Decide `bridge_app/__init__.py`: commit it, or delete it and keep the namespace package.
4. Assert the status strings `report pulled` and `failed` in `tests/test_bridge_inbox.py`.
5. Decide the crash-after-claim rule in words. Either record a failed status on interrupt, or write the new-Send rule into the spec teach-back so the stuck row has a stated meaning.

No live Muse Code canary ran in this review. The spec requires one real run with a report file. The implementer states the canary waits for the Dec 16, 2026 usage reset (`prompts/sealforge-slice1-inbox-status.md`). Slice 1 stays open until that run passes, per the spec failure rule.

## Commands run and outputs

Interpreter probe (first command):

```text
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest --version
pytest 9.2.0
0
```

Sealforge test collection and full run. The sandbox temp folder needed an explicit `TEMP` value. A first run with the wrong root collected the Iris suite and proves nothing; the runs below set the Sealforge root and won the 11/11 result on this disk:

```text
> $env:TEMP='<sandbox temp>'; Set-Location 'C:\Users\Quant\Documents\Sealforge'
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/test_bridge_inbox.py --collect-only -q -p no:cacheprovider
tests/test_bridge_inbox.py::test_empty_inbox_writes_no_status
tests/test_bridge_inbox.py::test_poll_records_one_result_and_never_runs_it_again[0]
tests/test_bridge_inbox.py::test_poll_records_one_result_and_never_runs_it_again[7]
tests/test_bridge_inbox.py::test_orphan_has_status_without_a_launch
4 tests collected in 0.73s

> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ --collect-only -q -p no:cacheprovider
11 tests collected in 0.78s

> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider --basetemp=<sandbox temp>/sealforge-review-temp3
...........                                                              [100%]
11 passed in 1.59s
EXIT=0
```

Falsification test (section 2; file in sandbox temp, `PYTHONPATH` at Sealforge, no bytecode writes):

```text
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest <sandbox temp>/sealforge-falsify/test_falsify_tamper.py -v -p no:cacheprovider
test_tampered_prompt_never_executes PASSED [100%]
1 passed in 1.00s
EXIT=0
```

Journal failure probe (section 6): output three `RESULT:` lines quoted in section 6, exit 0.

Git evidence in Sealforge (`git -c safe.directory=C:/Users/Quant/Documents/Sealforge -C C:/Users/Quant/Documents/Sealforge ...`):

```text
0473cb3 Wire the Sealforge local inbox and approval panel
A	bridge_app/inbox.py
A	bridge_app/main.py
A	tests/test_bridge_inbox.py

bc4c1d3 Implement the approved prompt file writer
A	bridge_app/send.py

git ls-files:
bridge_app/inbox.py
bridge_app/main.py
bridge_app/send.py
tests/test_bridge_inbox.py

git status --porcelain (identical before and after this review):
?? approved-plan.txt
?? bridge_app/__init__.py
?? bridge_app/__pycache__/
?? specs/
?? tests/__pycache__/
?? tests/test_bridge_app_slice1.py
?? tests/test_bridge_send.py
?? tools/
(warnings: could not open .pytest_cache/, .sealforge-test-full/, .sealforge-test-red/, .sealforge-test-verify/)
```

Line counts (`(Get-Content <file>).Count` per file): `inbox.py` 88, `send.py` 62, `main.py` 143, `test_bridge_inbox.py` 69, `__init__.py` 5, `test_bridge_send.py` 99, `test_bridge_app_slice1.py` 152, `tools/one-click-start.ps1` 372, slice1 spec 20, canary spec 57, canary plan 52, `approved-plan.txt` 11.

Suffix check: `Path('journal.jsonl').with_suffix('.seen')` prints `journal.seen`. The same call on `journal.log` prints `journal.seen` too.

Sealforge state after the review: `git status --porcelain` matches the pre-review output line for line. No Sealforge commit was made. No Sealforge test was edited.
