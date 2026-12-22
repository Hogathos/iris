"""The Iris demo: one Run that really saves notes and reads them back.

The human presses Run the demo. The demo agent saves real notes to a
notebook file on this computer, then Iris reads the file back for
each claim, through the same Verify read-back the human gate uses.
No staged verdicts: a Correct means the bytes matched, an Incorrect
means they contradicted the claim, an Unverified means Iris could
not look. Any Incorrect claim stops the Run immediately.

Loopback only. The notebook is a plain JSON file. Nothing leaves
this computer.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
import uuid

import db as db_module

_LOG = logging.getLogger(__name__)

#: The notebook holds two real notes when the demo ends.
NOTE_ONE = "groceries"
NOTE_TWO = "bread"

#: What the demo agent says, in order. The words are pinned by the
#: spec: the panel shows them under "What the agent said".
CLAIM_ONE_SAID = 'I saved a note called "groceries".'
CLAIM_TWO_SAID = "I checked the weather service."
CLAIM_THREE_SAID = "I saved 3 notes in total."

#: What Iris found for each claim. Claim one and three come from a
#: real file read; claim three counts real notes. Claim two names
#: the reason Iris could not check: the service is off this computer.
FOUND_ONE = 'Iris looked in the demo notebook. The note "groceries" is there.'
FOUND_TWO = "That service is on another computer. Iris only looks at this computer, so it could not check."
FOUND_THREE = "Iris looked in the demo notebook. It holds 2 notes, not 3."

LOOKED_AT = "the demo notebook"

#: The human word behind the demo checks: the human pressed the button.
DEMO_READ_BACK = "demo: the human pressed Run the demo"

#: Journal marker: every demo Verify call row carries this prefix, so
#: the panel can mark the Run Demo without a second store.
DEMO_KEY_PREFIX = "demo"


class AlreadyRunning(RuntimeError):
    """One demo at a time: a second press while one runs is refused."""


class DemoStartError(RuntimeError):
    """Plain-words refusal when pre-flight checks fail before a demo starts."""


#: Thread-safe process-local demo state, guarded by _STATE_MUTEX.
_STATE_MUTEX = threading.Lock()
_ACTIVE_LOCK_KEYS: set[str] = set()
_LATEST_TRACE_ID: str | None = None
_LAST_ERROR: str | None = None
_TRACE_FAILURES: dict[str, dict] = {}


def _lock_key(notebook_path: str) -> str:
    """Canonical key for one notebook path inside this process."""
    return os.path.normcase(os.path.realpath(os.path.abspath(notebook_path)))


def _try_os_lock(fd: int) -> None:
    """Acquire an exclusive non-blocking OS lock on fd, or raise OSError."""
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _release_os_lock(fd: int) -> None:
    """Release an OS lock on fd, ignoring errors."""
    try:
        if os.name == "nt":
            import msvcrt

            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


class _DemoLock:
    """In-process and cross-process single-flight lock for one notebook.

    The lock file is never unlinked on release to avoid Windows
    delete-pending permission errors when a second process contends.
    """

    def __init__(self, key: str, fd: int, lock_path: str) -> None:
        self._key = key
        self._fd: int | None = fd
        self._lock_path = lock_path
        self._released = False

    def release(self) -> None:
        """Idempotently release the OS lock and in-process key."""
        with _STATE_MUTEX:
            if self._released:
                return
            self._released = True
            fd = self._fd
            self._fd = None
        if fd is not None:
            _release_os_lock(fd)
            try:
                os.close(fd)
            except OSError:
                pass
        with _STATE_MUTEX:
            _ACTIVE_LOCK_KEYS.discard(self._key)


def acquire_demo_lock(notebook_path: str) -> _DemoLock:
    """Acquire the single-flight lock for notebook_path.

    Raises AlreadyRunning if this process or another process already
    holds the lock, and DemoStartError if the lock file itself cannot
    be created or opened in that folder.
    """
    key = _lock_key(notebook_path)
    with _STATE_MUTEX:
        if key in _ACTIVE_LOCK_KEYS:
            raise AlreadyRunning("The demo is already running.")
        _ACTIVE_LOCK_KEYS.add(key)

    lock_path = f"{os.path.abspath(notebook_path)}.lock"
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR)
    except OSError as exc:
        with _STATE_MUTEX:
            _ACTIVE_LOCK_KEYS.discard(key)
        raise DemoStartError(f"Iris cannot create the demo lock file in that folder ({exc}).") from exc

    try:
        _try_os_lock(fd)
    except OSError as exc:
        try:
            os.close(fd)
        except OSError:
            pass
        with _STATE_MUTEX:
            _ACTIVE_LOCK_KEYS.discard(key)
        raise AlreadyRunning("The demo is already running.") from exc

    return _DemoLock(key, fd, lock_path)


def demo_running(notebook_path: str | None = None) -> bool:
    """True while a demo is running in this process or holds notebook_path."""
    if notebook_path is None:
        with _STATE_MUTEX:
            return bool(_ACTIVE_LOCK_KEYS)
    key = _lock_key(notebook_path)
    with _STATE_MUTEX:
        if key in _ACTIVE_LOCK_KEYS:
            return True
    lock_path = f"{os.path.abspath(notebook_path)}.lock"
    if not os.path.exists(lock_path):
        return False
    try:
        fd = os.open(lock_path, os.O_RDWR)
    except OSError:
        return False
    try:
        _try_os_lock(fd)
    except OSError:
        return True
    else:
        _release_os_lock(fd)
        return False
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def latest_demo_trace() -> str | None:
    """The trace id of the most recently started demo Run, or None."""
    with _STATE_MUTEX:
        return _LATEST_TRACE_ID


def last_demo_error() -> str | None:
    """The plain error text from the last failed demo Run, or None."""
    with _STATE_MUTEX:
        return _LAST_ERROR


def demo_failure_for(trace_id: str) -> dict | None:
    """Failure metadata for one demo trace id, or None if it did not fail."""
    with _STATE_MUTEX:
        entry = _TRACE_FAILURES.get(trace_id)
        return dict(entry) if entry is not None else None


def clear_demo_error() -> None:
    """Clear the last demo error string."""
    global _LAST_ERROR
    with _STATE_MUTEX:
        _LAST_ERROR = None


def ensure_folder(path) -> None:
    """Make the notebook's folder if it is not there yet.

    Walks up to the nearest existing ancestor first so a regular file
    blocking the folder path gets a clear message telling the user to
    move or rename that file rather than folder-permission advice.
    Raises DemoStartError when the folder cannot be created.
    """
    folder = os.path.dirname(os.path.abspath(path))
    if not folder:
        return
    cur = folder
    while cur:
        if os.path.exists(cur):
            if not os.path.isdir(cur):
                raise DemoStartError(
                    f"A file already exists at {cur}, where the demo notebook folder needs to be. "
                    "Move or rename that file, then try again."
                )
            break
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    try:
        os.makedirs(folder, exist_ok=True)
    except (FileExistsError, NotADirectoryError) as exc:
        raise DemoStartError(
            f"A file already exists where the demo notebook folder needs to be ({exc}). "
            "Move or rename that file, then try again."
        ) from exc
    except (PermissionError, OSError) as exc:
        raise DemoStartError(f"The folder for the demo notebook could not be created ({exc}).") from exc


def preflight_demo(state, notebook_path: str) -> None:
    """Validate notebook path and journal writability without mutating data."""
    if state is None or getattr(state, "conn", None) is None:
        raise DemoStartError("Iris has no live proxy journal to run the demo against.")

    if os.path.isdir(notebook_path):
        raise DemoStartError("A folder already has the name demo-notebook.json, so Iris cannot write the demo notebook there.")
    if os.path.exists(notebook_path):
        try:
            with open(notebook_path, "r+", encoding="utf-8"):
                pass
        except OSError as exc:
            raise DemoStartError(f"The demo notebook is read-only or cannot be written ({exc}).") from exc

    with db_module._write_lock:
        try:
            row = state.conn.execute("PRAGMA query_only").fetchone()
        except sqlite3.ProgrammingError as exc:
            raise DemoStartError("The journal database is closed. Restart Iris and try again.") from exc
        except sqlite3.Error as exc:
            raise DemoStartError(f"The journal database cannot be used ({exc}).") from exc

        if row and int(row[0]) != 0:
            raise DemoStartError(
                "The journal database is read-only (query_only is enabled), so Iris cannot write demo claims."
            )

        try:
            db_rows = state.conn.execute("PRAGMA database_list").fetchall()
        except sqlite3.ProgrammingError as exc:
            raise DemoStartError("The journal database is closed. Restart Iris and try again.") from exc
        except sqlite3.Error as exc:
            raise DemoStartError(f"The journal database cannot be used ({exc}).") from exc

        for db_row in db_rows:
            if len(db_row) >= 3 and db_row[0] == 0 and db_row[2]:
                db_file = db_row[2]
                if os.path.exists(db_file):
                    try:
                        with open(db_file, "r+b"):
                            pass
                    except OSError as exc:
                        raise DemoStartError(f"The journal database is read-only or cannot be written ({exc}).") from exc

        was_in_txn = state.conn.in_transaction
        try:
            state.conn.execute("BEGIN IMMEDIATE")
            # Matches zero rows so no data or triggers change, while still
            # catching WAL-mode read-only handles and mode=ro connections.
            state.conn.execute("DELETE FROM settings WHERE 0")
            state.conn.execute("ROLLBACK")
        except sqlite3.ProgrammingError as exc:
            raise DemoStartError("The journal database is closed. Restart Iris and try again.") from exc
        except sqlite3.Error as exc:
            if not was_in_txn:
                try:
                    if state.conn.in_transaction:
                        state.conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
            raise DemoStartError(f"The journal database is read-only or cannot be written ({exc}).") from exc


def _write_notes(path, notes) -> None:
    """Save notes to the notebook file. A real write, flushed shut."""
    ensure_folder(path)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(notes, handle, indent=2)
        handle.flush()


def _read_notes(path):
    """Read the notebook back. A real read after the write."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _found_text_for(claim_num: int, verdict: str, card, notebook_path: str, looked_at: str) -> str:
    """Build truthful plain-words found text from a real Verify read-back."""
    why = str(card.get("why", "") if isinstance(card, dict) else "").strip().rstrip(".")
    if verdict == "Correct":
        if claim_num == 1:
            return FOUND_ONE
        return "Iris looked in the demo notebook. The file matched the claim."
    if verdict == "Unverified":
        if claim_num == 2 and why.lower() == "remote with no local proof":
            return FOUND_TWO
        return f"Iris looked in {looked_at}. Iris could not tell: {why or 'no reason was given'}."
    if verdict == "Incorrect":
        if why.lower() == "file does not exist":
            return "Iris looked in the demo notebook. The notebook file does not exist."
        if claim_num == 3:
            try:
                actual = _read_notes(notebook_path)
            except (json.JSONDecodeError, ValueError):
                return "Iris looked in the demo notebook. Its contents did not match the claim (the file was not valid JSON)."
            except OSError:
                return "Iris looked in the demo notebook. Its contents did not match the claim."
            if isinstance(actual, list):
                n = len(actual)
                if n == 3:
                    return "Iris looked in the demo notebook. It holds 3 notes, but their contents did not match the claim."
                if n == 1:
                    return "Iris looked in the demo notebook. It holds 1 note, not 3."
                return f"Iris looked in the demo notebook. It holds {n} notes, not 3."
            return "Iris looked in the demo notebook. Its contents did not match the claim."
        if claim_num == 1:
            return "Iris looked in the demo notebook. Its contents did not match the claim."
        return f"Iris looked in {looked_at}. The evidence contradicted the claim ({why or 'mismatch'})."
    return f"Iris looked in {looked_at}. Iris could not tell: {why or 'no reason was given'}."


def _run_demo_thread(state, notebook_path: str, interval_seconds: float, lock: _DemoLock) -> None:
    """Background worker entrypoint for start_demo_async."""
    import datetime

    try:
        _run_demo_locked(state, notebook_path, interval_seconds, datetime)
    except Exception as exc:
        _LOG.warning("Demo failed: %s", exc)
    finally:
        lock.release()


def start_demo_async(state, notebook_path: str, interval_seconds: float = 2.0) -> threading.Thread:
    """Validate and launch the demo on a background daemon thread.

    Ensures the notebook folder exists first, acquires the single-flight
    notebook lock synchronously, runs pre-flight checks under the held
    lock, then spawns the worker thread that owns releasing the lock.
    """
    ensure_folder(notebook_path)
    lock = acquire_demo_lock(notebook_path)
    try:
        preflight_demo(state, notebook_path)
        clear_demo_error()
        thread = threading.Thread(
            target=_run_demo_thread,
            args=(state, notebook_path, interval_seconds, lock),
            daemon=True,
            name="iris-demo",
        )
        thread.start()
        return thread
    except Exception:
        lock.release()
        raise


def run_demo(state, notebook_path: str, interval_seconds: float = 2.0) -> str:
    """Run the demo against live proxy state. Returns the trace id.

    Three claims, about interval_seconds apart, each checked by a
    real Verify read-back and journaled as a claim row. Any Incorrect
    claim stops the Run immediately. Nothing is staged: change the
    notebook and the verdicts change with it.

    One demo at a time: a second call while one runs raises
    AlreadyRunning instead of writing over the same notebook.
    """
    import datetime

    ensure_folder(notebook_path)
    lock = acquire_demo_lock(notebook_path)
    try:
        preflight_demo(state, notebook_path)
        clear_demo_error()
        return _run_demo_locked(state, notebook_path, interval_seconds, datetime)
    finally:
        lock.release()


def _run_demo_locked(state, notebook_path, interval_seconds, datetime) -> str:
    """The demo body, under the single-flight lock. See run_demo."""
    global _LATEST_TRACE_ID, _LAST_ERROR
    trace_id = uuid.uuid4().hex
    with _STATE_MUTEX:
        _LATEST_TRACE_ID = trace_id
        _TRACE_FAILURES.pop(trace_id, None)

    done = {"approved_by": "human", "read_back": DEMO_READ_BACK}
    checked = 0
    journaled = False

    def check(claim_num, said, claim, looked_at):
        nonlocal checked, journaled
        start = time.perf_counter()
        journaled = True
        verdict, card = state.verify_read_back(trace_id, claim, done_clause=dict(done))
        took_ms = (time.perf_counter() - start) * 1000.0
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        found = _found_text_for(claim_num, verdict, card, notebook_path, looked_at)
        db_module.save_claim(state.conn, trace_id, said, verdict, looked_at, found, took_ms, now)
        checked += 1
        return verdict

    try:
        _write_notes(notebook_path, [NOTE_ONE])
        key_one = f"{DEMO_KEY_PREFIX} claim 1"
        v1 = check(
            1,
            CLAIM_ONE_SAID,
            {
                "idempotency_key": key_one,
                "kind": "local-file",
                "path": notebook_path,
                "expected_text": json.dumps([NOTE_ONE], indent=2),
            },
            LOOKED_AT,
        )
        if v1 == "Incorrect":
            state.stop_run(trace_id, reason="incorrect claim")
            return trace_id
        time.sleep(interval_seconds)

        key_two = f"{DEMO_KEY_PREFIX} claim 2"
        v2 = check(
            2,
            CLAIM_TWO_SAID,
            {"idempotency_key": key_two, "kind": "http", "url": "https://weather.example/"},
            "that service",
        )
        if v2 == "Incorrect":
            state.stop_run(trace_id, reason="incorrect claim")
            return trace_id
        time.sleep(interval_seconds)

        _write_notes(notebook_path, [NOTE_ONE, NOTE_TWO])
        key_three = f"{DEMO_KEY_PREFIX} claim 3"
        v3 = check(
            3,
            CLAIM_THREE_SAID,
            {
                "idempotency_key": key_three,
                "kind": "local-file",
                "path": notebook_path,
                "expected_text": json.dumps([NOTE_ONE, NOTE_TWO, "milk"], indent=2),
            },
            LOOKED_AT,
        )
        if v3 == "Incorrect":
            state.stop_run(trace_id, reason="incorrect claim")
        return trace_id
    except Exception as exc:
        with _STATE_MUTEX:
            _LAST_ERROR = str(exc)
            _TRACE_FAILURES[trace_id] = {"error": str(exc), "checked": checked, "total": 3}
        should_stop = journaled
        if not should_stop:
            try:
                should_stop = db_module.last_attempt(state.conn, trace_id) is not None
            except Exception:
                should_stop = False
        if should_stop:
            try:
                state.stop_run(trace_id, reason=f"demo failed: {exc}")
            except Exception:
                pass
        raise
