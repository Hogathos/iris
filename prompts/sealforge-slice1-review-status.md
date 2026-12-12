# Sealforge Slice 1 review pass

Date: 2026-12-12. Reviewer: Muse Ember 1.1 (muse-ember-1.1).
Scope: Sealforge commits `bc4c1d3` and `0473cb3`. Review only. No Sealforge file changed.

## Verdict: fix-first

The tamper guard works. A prompt changed after approval does not execute.
The slice must not ship as landed for these reasons:

1. Seven of the eleven passing tests sit outside Git. A tracked files only run passes 4 tests.
2. The canary spec and plan in Sealforge do not name `inbox.py`. The spec text still describes the old watcher path.
3. Sealforge has no `.gitignore`. Cache files sit beside tracked files and invite a bad commit.
4. A crash after the claim write leaves a permanent "sent, no report" row. The watcher writes no failure record in that case.
5. No live Muse Code canary ran. The spec keeps the slice open until one real run completes.

Small fixes close each point. No redesign is needed. Exact commands and outputs sit at the end.

## 1. Test count discrepancy

Result: PASS on the count. FAIL on status text coverage.

The inbox prompt names five behaviors (`prompts/sealforge-slice1-inbox-codex-prompt.md:52`).
Four inbox test items ran. Behaviors 2, 3, and 5 share one test function through parametrization. No behavior lacks a run.

| Behavior | Test | Evidence |
|---|---|---|
| 1. Empty inbox writes no status | `test_empty_inbox_writes_no_status` | `tests/test_bridge_inbox.py:27` asserts the status file does not exist |
| 2. Fake command runs once, exit 0, marker shown | `test_poll_records_one_result_and_never_runs_it_again[0]` | Lines 51 to 54 assert exit code 0 and the output tail |
| 3. Second poll re-runs nothing | Both `[0]` and `[7]` cases | Lines 56 to 58 assert the counter stays `1` and the status lines stay equal |
| 4. Orphan file is not executed | `test_orphan_has_status_without_a_launch` | Lines 61 to 69 poll twice, then assert one line with status `orphaned` |
| 5. Failing command records nonzero exit, no retry | `test_poll_records_one_result_and_never_runs_it_again[7]` | Line 53 asserts exit code 7. Lines 56 to 58 assert no re-run |

Defect: no test asserts the status string for cases 2 and 5. The code writes `report pulled` or `failed` at `bridge_app/inbox.py:73`.
The tests assert the exit code only. The panel displays the status string, so the visible text has no test.
Fix: add one assertion per case. Keep the shared test function.

Full suite count: this disk collects 11 tests and passes 11. A copy with tracked files only collects 4 tests and passes 4.
Section 4 gives the file list. The commands section gives both runs.

## 2. Falsification test

Result: PASS. The test passes against current code. The watcher stays correct on this axis.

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

Result: `1 passed in 0.81s`. The counter file stayed absent. The status row recorded `failed` with exit `-1`.
The guard is the byte comparison at `bridge_app/inbox.py:56`. The subprocess call at line 60 runs after that check.
The executed input is the approved bytes from the journal, not a fresh unchecked file read.
The test file lives outside Sealforge in the sandbox temp folder. No Sealforge test was edited or committed by this review.

Other axes, by code reading and tracked tests: an orphan file gets no subprocess run (`inbox.py:50`), and a second poll hits the claim file (`inbox.py:44`).
Approval reuse in the panel has no tracked test. The code clears approval on text change (`main.py:74`) and consumes it on Send (`main.py:88`).
The untracked prototype tests cover the network status view only. They never click Approve or Send.

## 3. Locality: a new prompt type

Result: PASS within the current file shape. FAIL for a new payload shape.

`send.py` has one function and no type branch (`bridge_app/send.py:22`).
The caller passes prompt text and a command tuple. The function never names an agent, a prompt type, or a `.exe` rule.
A new prompt type needs a new caller in `main.py` only. The caller passes a different text and a different command tuple.
`poll_once` then handles the new type with no change. The watcher runs the journal command verbatim (`inbox.py:60`).

Example seam, not code in the tree: a Review button calls `send_prompt` under `inbox_lock` with `command=("review.exe", "--headless")`.
`send.py` stays untouched. `inbox.py` stays untouched.

The seam ends at three hard coded shapes:

- The filename suffix `-prompt.md` appears in `send.py:34`, `inbox.py:35`, and `main.py:112`.
- The journal entry holds the full prompt text as one string (`send.py:38`).
- The watcher rejects a command without a `.exe` suffix (`inbox.py:54`).

A binary payload, a second file, or a non `.exe` agent must touch these shapes. State that cost now.

## 4. Unplanned files

Result: FAIL on repo hygiene. PASS on the tracked list.

Tracked files match the amended inbox route exactly. `git ls-files` shows four files:

- `bridge_app/inbox.py`
- `bridge_app/main.py`
- `bridge_app/send.py`
- `tests/test_bridge_inbox.py`

The canary plan names three files and states "No other files" (`specs/bridge-send-approve-canary/plan.md:19`).
Charles approved the local inbox route on Dec 11, 2026 (`prompts/sealforge-slice1-inbox-codex-prompt.md:3`).
That approval adds `inbox.py` and its test. The plan file was never amended. The spec still describes the old watcher path (`specs/bridge-send-approve-canary/requirements.md:14`).

Untracked files on disk:

| Path | Lines | Finding |
|---|---:|---|
| `tests/test_bridge_send.py` | 99 | Three tests prove the committed `send.py`. Not committed. |
| `tests/test_bridge_app_slice1.py` | 152 | Four prototype tests prove part of the committed `main.py`. Not committed. |
| `bridge_app/__init__.py` | 5 | Imports `BridgeWindow` from `main.py`. Any `bridge_app` import then pulls PySide6. Not committed. |
| `specs/bridge-send-approve-canary/requirements.md` | 57 | The slice spec itself. Not committed. Text predates the inbox route. |
| `specs/bridge-send-approve-canary/plan.md` | 52 | The slice plan. Not committed. Still says no other files. |
| `specs/bridge-app-slice1/requirements.md` | 20 | Prototype spec from the setup copy. Not committed. |
| `tools/one-click-start.ps1` | 372 | Setup copy from Iris. The plan open item lists it for the move (`plan.md:49`). Not committed. |
| `approved-plan.txt` | 11 | Setup artifact. Lines 5 to 8 list `.pyc` cache paths as plan files. |
| `bridge_app/__pycache__/`, `tests/__pycache__/` | binary | Cache files. Not committed. No `.gitignore` blocks them. |
| `.pytest_cache/`, `.sealforge-test-full/`, `.sealforge-test-red/`, `.sealforge-test-verify/` | dirs | Test temp folders. Git status cannot open them under the sandbox user. |

Consequence: the 11 of 11 result holds on this disk only. A tracked files only copy runs 4 tests and passes 4.
Fix: commit the send tests and the prototype tests, or drop the 11 of 11 claim. Amend the spec and plan to name the inbox route. Add a `.gitignore`.
Decide `__init__.py` in words: commit it with the PySide6 import cost, or delete it and keep the namespace package.

## 5. Ousterhout deep module check

Result: FAIL on information leakage. PASS on depth.

### `send.py` (62 lines, one function)

Depth is good on the write side. The module hides the UUID assignment (`send.py:33`), the atomic publish by hard link (`send.py:51`), and the journal rollback on error (`send.py:58`).
A caller learns five arguments and one rule: `approved_at=None` writes nothing and returns `None` (`send.py:30`).

The caller must learn three facts the module does not state:

- The caller must hold `inbox_lock` across the call. Only `main.py:92` does this. The `send.py` comment at lines 1 to 12 never mentions the lock. A direct caller without the lock can race the watcher list, and the watcher can claim the file as an orphan before the journal append lands.
- The filename scheme and the journal keys are the caller's problem when the caller reads later records. `main.py` encodes both again.
- The return value is the prompt ID (`send.py:62`). The only caller discards it (`main.py:93`). The run table re-reads the journal instead.

### `inbox.py` (88 lines, `poll_once` plus `watch`)

Depth is good. `poll_once` hides the lock file (`inbox.py:18`), the partial line journal read (`read_records` at line 25), the permanent claim (line 44), the no shell subprocess (line 60), and the 10 line output tail (line 67).
A test caller learns three paths and a clock. The comment at line 1 states only that much.

The caller must read the code to learn four behaviors:

- The command must end in `.exe`, or the row fails with exit `-1` (line 54).
- The claim file is permanent. A crash before the status write loses the run with no retry. Lines 2 to 3 state the intent. Line 44 enforces it.
- The seen folder derives from the journal suffix. `journal.jsonl` becomes a folder named `journal.seen` (line 39). `journal.log` becomes the same folder. The suffix check in the commands section proves both names.
- The status schema and the three status strings live only in lines 70 to 75.

### Leakage: prompt ID and journal format in three modules

Yes. The format is encoded in `send.py`, `inbox.py`, and `main.py` with no shared constant:

- `-prompt.md` suffix: `send.py:34`, `inbox.py:35`, `main.py:112`.
- Journal keys `prompt` and `command`: written at `send.py:38` and `send.py:40`, read at `inbox.py:52` and `inbox.py:57`.
- Journal key `approved_at`: written at `send.py:39`, read at `main.py:115`.
- Status keys `status` and `report_path`: written at `inbox.py:73` and `inbox.py:74`, read at `main.py:117`.
- Status literals `orphaned`, `failed`, and `report pulled`: produced at `inbox.py:73`. The panel default literal sits at `main.py:117`.

One part is shared well. `main.py:19` imports `read_records`, `inbox_lock`, and `DATA_DIR` from `inbox.py`.
The keys and literals remain loose strings in every module. A rename in one module breaks the others with no error until runtime.
Fix when the panel grows: one small schema home for the suffix and the keys. Slice 1 can ship the literals if Charles accepts the coupling in words.

## 6. Failure observability and rollback

Result: FAIL. Two cases show a clear panel state. One case leaves a silent stuck row. One case kills the watcher.

The panel builds each row from the journal (`main.py:108`). The status text comes from the status file, or the default `sent, no report` (`main.py:117`).

| Case | Panel shows | Evidence |
|---|---|---|
| Watcher down | Row `sent, no report`, blank report. Sent time comes from the prompt file time (`main.py:112`). No alert text. | No status row exists. The claim file does not exist, so a later watcher start still executes the prompt. Matches the spec teach-back at `requirements.md:35`. |
| Journal write fails at Send | No row at all. Message label shows `Send failed. ...` (`main.py:96`). | Approval is consumed before the call (`main.py:88`), so the human must press Approve again. The prompt text stays in the box. The probe below confirms the prompt file rollback leaves the folder empty. |
| Result never arrives: command still running | Row `sent, no report`. Blank report. | The watcher writes status only after the subprocess ends (`inbox.py:76`). The spec lists a `running` state (`requirements.md:22`). The code has no running state. The panel cannot tell running from down. |
| Result never arrives: crash after claim, before status | Row `sent, no report` forever. Restart does not help. | The claim is permanent (`inbox.py:44`). Only `OSError` and `ValueError` become a failed row (`inbox.py:68`). Other faults propagate with no status write. A new Send with a new prompt ID is the only path. The comment at `inbox.py:3` states this intent. The panel cannot state it. |
| Result never arrives: status append fails | Same stuck row. The watcher process also exits. | The status write sits outside the try block (`inbox.py:76`). The exception reaches `watch()` with no handler (`inbox.py:81`). Later prompts in the same poll do not run. |
| Command invalid: no `.exe`, or prompt changed | Row `failed`. Blank report unless a report file exists. | Exit `-1` and the error text become the output tail (`inbox.py:68`). The tamper test in section 2 proves this case by execution. |

One more blind spot: an orphan prompt file with no journal row never appears in the panel.
Rows come from journal entries only (`main.py:108`). An orphan writes a status row (`inbox.py:73`) that no panel row reads.

Journal failure probe (run in the sandbox temp folder, not committed):

```text
RESULT: OSError FileNotFoundError: [Errno 2] No such file or directory: '.../missing-dir/journal.jsonl'
RESULT: prompt_dir_files=[]
RESULT: journal_exists=False
```

The rollback in `send.py:59` removes the prompt file. The bare `unlink()` call has no guard. A failed unlink masks the first error and leaves an invisible orphan.
The pending file cleanup at `send.py:53` uses `missing_ok=True`. The rollback at line 59 does not. That difference needs a stated reason or a fix.

### Rollback cost as landed

Revert cost is minutes. The two commits add four files and 362 lines, with no data migration and no remote (Sealforge `git remote -v` prints nothing).
`git show --name-status` confirms `bc4c1d3` adds only `bridge_app/send.py`. Commit `0473cb3` adds `inbox.py`, `main.py`, and `tests/test_bridge_inbox.py`.
Reverting both commits deletes the slice code. The data folder (`DATA_DIR` at `inbox.py:14`) stays on disk and stays inert with no watcher.
The untracked tests and specs also stay on disk. Rollback loses nothing else and needs no data move.

## 7. Scope

Result: PASS on review size. FAIL on the whole slice line cap.

| File | Lines (commit) | Commit |
|---|---:|---|
| `bridge_app/send.py` | 62 | `bc4c1d3` |
| `bridge_app/inbox.py` | 88 | `0473cb3` |
| `bridge_app/main.py` | 143 | `0473cb3` |
| `tests/test_bridge_inbox.py` | 69 | `0473cb3` |
| Tracked total | 362 | both commits |

The second commit hits the 300 line cap for that run exactly (88 + 143 + 69).
The whole slice totals 362 tracked lines. The spec cap reads "Diff ≤~300 lines" for the whole slice (`specs/bridge-send-approve-canary/requirements.md:33`). The slice exceeds that cap by 62 lines.
The working tree holds 768 more untracked text lines (send tests 99, prototype tests 152, one click script 372, specs 129, plan artifact 11, `__init__.py` 5).

Four tracked files review in one pass. The panel behavior in `main.py` has no tracked test, so this review of the panel rests on code reading.
The size passes. The cap claim does not. State the cap per run, or restate the slice cap with Charles in words.

## Required fixes before ship

1. Commit `tests/test_bridge_send.py` and `tests/test_bridge_app_slice1.py`, or restate every test count as 4 tracked plus 7 untracked.
2. Amend `specs/bridge-send-approve-canary/requirements.md` and `plan.md` to name the local inbox route and `inbox.py`. Remove the old watcher path text or mark it superseded.
3. Add a Sealforge `.gitignore` for `__pycache__/`, `.pytest_cache/`, `.sealforge-test-*/`, and `*.pyc`. Decide `bridge_app/__init__.py`: commit it, or delete it and keep the namespace package.
4. Assert the status strings `report pulled` and `failed` in `tests/test_bridge_inbox.py`.
5. Decide the crash after claim rule in words. Either record a failed status on interrupt, or write the new Send rule into the spec teach-back so the stuck row has a stated meaning. Handle the status append failure so one bad write does not kill the watcher loop.

No live Muse Code canary ran in this review. The spec requires one real run with a report file (`requirements.md:30`). The implementer states the canary waits for the Dec 16, 2026 usage reset (`prompts/sealforge-slice1-inbox-status.md:30`).
Slice 1 stays open until that run passes, per the spec failure rule at `requirements.md:47`.

## Commands run and outputs

Interpreter probe (first command):

```text
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest --version
pytest 9.2.0
EXIT:0
```

Sealforge test collection and full run. Every run set `TEMP` and `TMP` to the sandbox temp folder and set `PYTHONDONTWRITEBYTECODE=1`. A run from the Iris root collects the wrong `bridge_app` package and proves nothing. The runs below set the Sealforge root as the working directory:

```text
> Set-Location 'C:\Users\Quant\Documents\Sealforge'
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/test_bridge_inbox.py --collect-only -q -p no:cacheprovider
tests/test_bridge_inbox.py::test_empty_inbox_writes_no_status
tests/test_bridge_inbox.py::test_poll_records_one_result_and_never_runs_it_again[0]
tests/test_bridge_inbox.py::test_poll_records_one_result_and_never_runs_it_again[7]
tests/test_bridge_inbox.py::test_orphan_has_status_without_a_launch

4 tests collected in 0.73s
EXIT=0

> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ --collect-only -q -p no:cacheprovider
11 tests collected in 0.80s

> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider --basetemp=<sandbox temp>/sealforge-review-basetemp
...........                                                              [100%]
11 passed in 1.42s
EXIT=0
```

Tracked files only copy. The copy holds `inbox.py`, `send.py`, and `main.py` under `bridge_app/`, plus `test_bridge_inbox.py` under `tests/`. No other Sealforge file entered the copy:

```text
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider --basetemp=<sandbox temp>/sealforge-tracked-basetemp
....                                                                     [100%]
4 passed in 1.15s
EXIT=0
```

Falsification test (section 2; file in sandbox temp, working directory at Sealforge, no bytecode writes):

```text
> C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest <sandbox temp>/sealforge-falsify/test_falsify_tamper.py -v -p no:cacheprovider --basetemp=<sandbox temp>/sealforge-falsify-basetemp2
test_tampered_prompt_never_executes PASSED [100%]
1 passed in 0.81s
EXIT=0
```

A first falsification run from the Iris root failed collection with `ModuleNotFoundError: No module named 'bridge_app.inbox'`. The Iris package shadowed the Sealforge package. The run above reran from the Sealforge root and passed. A clone attempt also failed on a `safe.directory` check for the Sealforge `.git` folder. That attempt started a wrong root test collection in Iris. This review terminated that run at once and quotes none of it as Sealforge evidence. The tracked files only copy replaces the clone.

Journal failure probe (section 6): output three `RESULT:` lines quoted in section 6, exit 0.

Git evidence in Sealforge (`git -c safe.directory=C:/Users/Quant/Documents/Sealforge -C C:/Users/Quant/Documents/Sealforge ...`):

```text
0473cb3 Wire the Sealforge local inbox and approval panel
A\tbridge_app/inbox.py
A\tbridge_app/main.py
A\ttests/test_bridge_inbox.py

bc4c1d3 Implement the approved prompt file writer
A\tbridge_app/send.py

git ls-files:
bridge_app/inbox.py
bridge_app/main.py
bridge_app/send.py
tests/test_bridge_inbox.py

git remote -v: (no output)
Test-Path .gitignore: False

git status --porcelain --untracked-files=all (identical before and after this review):
?? approved-plan.txt
?? bridge_app/__init__.py
?? bridge_app/__pycache__/__init__.cpython-313.pyc
?? bridge_app/__pycache__/__init__.cpython-314.pyc
?? bridge_app/__pycache__/inbox.cpython-314.pyc
?? bridge_app/__pycache__/main.cpython-313.pyc
?? bridge_app/__pycache__/main.cpython-314.pyc
?? bridge_app/__pycache__/send.cpython-314.pyc
?? specs/bridge-app-slice1/requirements.md
?? specs/bridge-send-approve-canary/plan.md
?? specs/bridge-send-approve-canary/requirements.md
?? tests/__pycache__/test_bridge_app_slice1.cpython-314-pytest-9.2.0.pyc
?? tests/__pycache__/test_bridge_inbox.cpython-314-pytest-9.2.0.pyc
?? tests/__pycache__/test_bridge_send.cpython-314-pytest-9.2.0.pyc
?? tests/test_bridge_app_slice1.py
?? tests/test_bridge_send.py
?? tools/one-click-start.ps1
(warnings: could not open .pytest_cache/, .sealforge-test-full/, .sealforge-test-red/, .sealforge-test-verify/)
```

Line counts (`(Get-Content <file>).Count` per file): `inbox.py` 88, `send.py` 62, `main.py` 143, `test_bridge_inbox.py` 69, `__init__.py` 5, `test_bridge_send.py` 99, `test_bridge_app_slice1.py` 152, `tools/one-click-start.ps1` 372, slice1 spec 20, canary spec 57, canary plan 52, `approved-plan.txt` 11.

Format search (`Select-String` over `send.py`, `inbox.py`, and `main.py` for suffix, key, and literal patterns): output matches the line list in section 5.

Suffix check: `Path('journal.jsonl').with_suffix('.seen')` prints `journal.seen`. The same call on `journal.log` prints `journal.seen` too.

Sealforge state after the review: `git status --porcelain --untracked-files=all` matches the pre-review output line for line. No Sealforge commit was made. No Sealforge test was edited.



