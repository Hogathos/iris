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

from typing import Any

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
_ACTIVE_TRACE_BY_KEY: dict[str, str] = {}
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
        self._trace_id: str | None = None
        self._released = False

    def record_owner(self, trace_id: str) -> None:
        """Record the active demo trace id starting at byte 1 of the lock file.

        Byte 0 stays exclusively locked on Windows so other processes can read
        the holder metadata from byte 1 onward without a lock violation.
        """
        with _STATE_MUTEX:
            if self._released:
                return
            self._trace_id = trace_id
            _ACTIVE_TRACE_BY_KEY[self._key] = trace_id
            fd = self._fd
        if fd is not None:
            payload = json.dumps({"trace_id": trace_id, "pid": os.getpid()}).encode("utf-8")
            try:
                os.lseek(fd, 1, os.SEEK_SET)
                os.write(fd, payload)
                os.ftruncate(fd, 1 + len(payload))
            except OSError:
                pass

    def release(self) -> None:
        """Idempotently release the OS lock and in-process key."""
        with _STATE_MUTEX:
            if self._released:
                return
            self._released = True
            fd = self._fd
            self._fd = None
            trace_id = self._trace_id
        if fd is not None:
            try:
                os.lseek(fd, 1, os.SEEK_SET)
                os.ftruncate(fd, 1)
            except OSError:
                pass
            _release_os_lock(fd)
            try:
                os.close(fd)
            except OSError:
                pass
        with _STATE_MUTEX:
            _ACTIVE_LOCK_KEYS.discard(self._key)
            if trace_id is not None and _ACTIVE_TRACE_BY_KEY.get(self._key) == trace_id:
                _ACTIVE_TRACE_BY_KEY.pop(self._key, None)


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


def check_demo_ownership(trace_id: str, lock_path: str) -> str:
    """Return 'held', 'lost', or 'unknown' for a demo Run's lock lease.

    Never infers death from an absent local worker alone: if another process
    holds the OS lock with this trace_id, returns 'held'.
    """
    notebook_path = lock_path[:-5] if lock_path.endswith(".lock") else lock_path
    key = _lock_key(notebook_path)
    with _STATE_MUTEX:
        if key in _ACTIVE_LOCK_KEYS:
            return "held" if _ACTIVE_TRACE_BY_KEY.get(key) == trace_id else "lost"
    if not os.path.exists(lock_path):
        return "lost"
    try:
        fd = os.open(lock_path, os.O_RDWR)
    except OSError:
        return "unknown"
    try:
        try:
            _try_os_lock(fd)
        except OSError:
            try:
                os.lseek(fd, 1, os.SEEK_SET)
                raw = os.read(fd, 4096)
                holder = json.loads(raw.decode("utf-8"))
            except (OSError, ValueError, UnicodeDecodeError):
                return "unknown"
            if not isinstance(holder, dict):
                return "unknown"
            holder_tid = holder.get("trace_id")
            if holder_tid == trace_id:
                return "held"
            if isinstance(holder_tid, str) and holder_tid:
                return "lost"
            return "unknown"
        else:
            _release_os_lock(fd)
            return "lost"
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _db_path_for(state) -> str | None:
    """Return normalized absolute path to state's main SQLite file, or None."""
    if state is None or getattr(state, "conn", None) is None:
        return None
    try:
        with db_module._write_lock:
            rows = state.conn.execute("PRAGMA database_list").fetchall()
        for row in rows:
            if len(row) >= 3 and row[0] == 0 and row[2]:
                return os.path.normcase(os.path.realpath(os.path.abspath(row[2])))
    except Exception:
        return None
    return None


def reconcile_demo_failures(state, expected_db_path: str | None = None) -> int:
    """Persist any pending unpersisted demo failure stops once state is writable."""
    if state is None or getattr(state, "conn", None) is None:
        return 0
    state_db = _db_path_for(state)
    if expected_db_path is not None:
        norm_expected = os.path.normcase(os.path.realpath(os.path.abspath(expected_db_path)))
        if state_db != norm_expected:
            return 0
    with _STATE_MUTEX:
        pending = [
            (tid, dict(info))
            for tid, info in _TRACE_FAILURES.items()
            if not info.get("reconciled", True) and (info.get("db_path") is None or info.get("db_path") == state_db)
        ]
    reconciled_count = 0
    for tid, info in pending:
        was_in_txn = False
        try:
            was_in_txn = bool(state.conn.in_transaction)
            last = db_module.last_attempt(state.conn, tid)
            if last is None:
                continue
            if last.get("outcome") != "stopped":
                reason = info.get("stop_reason") or f"demo failed: {info.get('error', 'unexpected failure')}"
                state.stop_run(tid, reason=reason)
            try:
                db_module.clear_setting(state.conn, f"demo_lease:{tid}")
            except sqlite3.Error:
                pass
        except Exception:
            if not was_in_txn:
                try:
                    with db_module._write_lock:
                        if state.conn.in_transaction:
                            state.conn.execute("ROLLBACK")
                except Exception:
                    # Best-effort rollback: the loop moves on either way.
                    pass
            continue
        with _STATE_MUTEX:
            entry = _TRACE_FAILURES.get(tid)
            if entry is not None:
                entry["reconciled"] = True
                entry["stop_persisted"] = True
                entry["stop_error"] = None
        reconciled_count += 1
    return reconciled_count


def reconcile_interrupted_demo(state, trace_id: str, expected_db_path: str | None = None) -> bool:
    """Persist an interrupted stop row only on positive evidence of owner loss."""
    if state is None or getattr(state, "conn", None) is None:
        return False
    state_db = _db_path_for(state)
    if expected_db_path is not None:
        norm_expected = os.path.normcase(os.path.realpath(os.path.abspath(expected_db_path)))
        if state_db != norm_expected:
            return False

    import run_states as states_module

    def _read_record() -> tuple[list[dict], list[dict], str | None]:
        with db_module._write_lock:
            prev_factory = state.conn.row_factory
            state.conn.row_factory = sqlite3.Row
            try:
                rows = [
                    dict(r)
                    for r in state.conn.execute(
                        "SELECT * FROM attempts WHERE trace_id = ? ORDER BY id",
                        (trace_id,),
                    ).fetchall()
                ]
                try:
                    claims = [
                        dict(r)
                        for r in state.conn.execute(
                            "SELECT * FROM claims WHERE trace_id = ? ORDER BY id",
                            (trace_id,),
                        ).fetchall()
                    ]
                except sqlite3.Error:
                    claims = []
                try:
                    lease_row = state.conn.execute(
                        "SELECT value FROM settings WHERE key = ?",
                        (f"demo_lease:{trace_id}",),
                    ).fetchone()
                    lease = str(lease_row[0]) if lease_row is not None and lease_row[0] else None
                except sqlite3.Error:
                    lease = None
                return rows, claims, lease
            finally:
                state.conn.row_factory = prev_factory

    def _is_open_incomplete(rows: list[dict], claims: list[dict], lease: str | None) -> bool:
        if not rows or not lease:
            return False
        if len(claims) >= 3:
            return False
        if any(r.get("outcome") == "stopped" for r in rows):
            return False
        if states_module.run_state(rows) in ("STOPPED", "BLOCKED", "PAUSED"):
            return False
        if demo_failure_for(trace_id) is not None:
            return False
        return True

    was_in_txn = False
    try:
        was_in_txn = bool(state.conn.in_transaction)
        rows, claims, lease = _read_record()
        if not _is_open_incomplete(rows, claims, lease):
            return False
        assert lease is not None
        if check_demo_ownership(trace_id, lease) != "lost":
            return False
        rows2, claims2, lease2 = _read_record()
        if not _is_open_incomplete(rows2, claims2, lease2):
            return False
        state.stop_run(trace_id, reason="demo interrupted: owner exited before finishing")
        try:
            db_module.clear_setting(state.conn, f"demo_lease:{trace_id}")
        except sqlite3.Error:
            pass
        return True
    except Exception:
        if not was_in_txn:
            try:
                with db_module._write_lock:
                    if state.conn.in_transaction:
                        state.conn.execute("ROLLBACK")
            except Exception:
                # Best-effort rollback: the caller hears False either way.
                pass
        return False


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
            st = os.stat(notebook_path)
        except OSError as exc:
            raise DemoStartError(f"The demo notebook cannot be inspected ({exc}).") from exc
        if st.st_nlink > 1:
            raise DemoStartError(
                "The demo notebook has multiple hard links (another path points to the same file), "
                "so Iris cannot safely lock and write it. Replace it with an unlinked file and try again."
            )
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
    if os.path.exists(path) and os.stat(path).st_nlink > 1:
        raise DemoStartError(
            "The demo notebook has multiple hard links (another path points to the same file), so Iris cannot safely write it."
        )
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(notes, handle, indent=2)
        handle.flush()


def _read_notes(path):
    """Read the notebook back. A real read after the write."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _verify_with_snapshot(state, trace_id: str, claim: dict, done_clause: dict) -> tuple[str, dict, str | None]:
    """Call verify_read_back and capture the exact local-file text Verify read."""
    if not isinstance(claim, dict) or claim.get("kind") != "local-file":
        verdict, card = state.verify_read_back(trace_id, claim, done_clause=done_clause)
        return verdict, card, None
    capture = getattr(state, "_capture_local_file_snapshot", None)
    if not callable(capture):
        verdict, card = state.verify_read_back(trace_id, claim, done_clause=done_clause)
        return verdict, card, None
    cm: Any = capture(claim)
    with cm as captured:
        verdict, card = state.verify_read_back(trace_id, claim, done_clause=done_clause)
    return verdict, card, (captured[-1] if captured else None)


def _found_text_for(claim_num: int, verdict: str, card, checked_snapshot: str | None, looked_at: str) -> str:
    """Build truthful plain-words found text from the evidence snapshot Verify checked."""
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
            raw = checked_snapshot
            if raw is None and isinstance(card, dict) and isinstance(card.get("checked_text"), str):
                raw = card["checked_text"]
            if raw is None:
                return (
                    "Iris looked in the demo notebook. Its contents did not match the claim "
                    "(the checked snapshot could not be established)."
                )
            try:
                actual = json.loads(raw)
            except json.JSONDecodeError:
                return "Iris looked in the demo notebook. Its contents did not match the claim (the file was not valid JSON)."
            except (ValueError, RecursionError):
                return (
                    "Iris looked in the demo notebook. Its contents did not match the claim "
                    "(the file exceeded the JSON decoder limit)."
                )
            if isinstance(actual, list):
                n = len(actual)
                if n == 3:
                    expected_notes = None
                    if isinstance(card, dict) and isinstance(card.get("claim"), dict):
                        exp_text = card["claim"].get("expected_text")
                        if isinstance(exp_text, str):
                            try:
                                expected_notes = json.loads(exp_text)
                            except (json.JSONDecodeError, ValueError, RecursionError):
                                expected_notes = None
                    if expected_notes is None:
                        expected_notes = [NOTE_ONE, NOTE_TWO, "milk"]
                    if (
                        isinstance(expected_notes, list)
                        and len(actual) == len(expected_notes)
                        and all(type(a) is type(b) and a == b for a, b in zip(actual, expected_notes))
                    ):
                        return (
                            "Iris looked in the demo notebook. It holds the same 3 notes, "
                            "but the file formatting differed from the claim."
                        )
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
        _run_demo_locked(state, notebook_path, interval_seconds, datetime, lock)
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
        reconcile_demo_failures(state)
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
        reconcile_demo_failures(state)
        clear_demo_error()
        return _run_demo_locked(state, notebook_path, interval_seconds, datetime, lock)
    finally:
        lock.release()


def _run_demo_locked(state, notebook_path, interval_seconds, datetime, lock: _DemoLock) -> str:
    """The demo body, under the single-flight lock. See run_demo."""
    global _LATEST_TRACE_ID, _LAST_ERROR
    trace_id = uuid.uuid4().hex
    with _STATE_MUTEX:
        _LATEST_TRACE_ID = trace_id
        _TRACE_FAILURES.pop(trace_id, None)
    lock.record_owner(trace_id)
    db_path = _db_path_for(state)
    try:
        db_module.set_setting(state.conn, f"demo_lease:{trace_id}", lock._lock_path)
    except sqlite3.Error as exc:
        _LOG.warning("Demo lease not recorded for %s: %s", trace_id, exc)

    done = {"approved_by": "human", "read_back": DEMO_READ_BACK}
    checked = 0
    saved = 0
    unsaved_claims: list[dict] = []
    journaled = False

    def clear_lease() -> None:
        try:
            db_module.clear_setting(state.conn, f"demo_lease:{trace_id}")
        except sqlite3.Error:
            pass

    def rollback_if_started() -> None:
        if conn_was_in_txn:
            return
        try:
            with db_module._write_lock:
                if state.conn.in_transaction:
                    state.conn.execute("ROLLBACK")
        except Exception:
            # Best-effort rollback: nothing here can use a failure.
            pass

    try:
        conn_was_in_txn = bool(state.conn.in_transaction)
    except Exception:
        conn_was_in_txn = False

    def check(claim_num, said, claim, looked_at):
        nonlocal checked, saved, journaled
        start = time.perf_counter()
        journaled = True
        verdict, card, checked_snapshot = _verify_with_snapshot(state, trace_id, claim, dict(done))
        took_ms = (time.perf_counter() - start) * 1000.0
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        checked += 1
        found = _found_text_for(claim_num, verdict, card, checked_snapshot, looked_at)
        try:
            db_module.save_claim(state.conn, trace_id, said, verdict, looked_at, found, took_ms, now)
        except Exception:
            unsaved_claims.append(
                {
                    "claim": said,
                    "verdict": verdict,
                    "looked_at": looked_at,
                    "found": found,
                    "took_ms": took_ms,
                    "created_at": now,
                    "unsaved": True,
                }
            )
            raise
        saved += 1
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
            clear_lease()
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
            clear_lease()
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
        clear_lease()
        return trace_id
    except Exception as exc:
        rollback_if_started()
        should_stop = journaled
        if not should_stop:
            try:
                should_stop = db_module.last_attempt(state.conn, trace_id) is not None
            except Exception:
                should_stop = False
        stop_reason = f"demo failed: {exc}"
        stop_persisted = not should_stop
        stop_error: str | None = None
        if should_stop:
            try:
                state.stop_run(trace_id, reason=stop_reason)
                stop_persisted = True
            except Exception as stop_exc:
                rollback_if_started()
                stop_persisted = False
                stop_error = str(stop_exc)
        if stop_persisted:
            clear_lease()
        err_text = str(exc)
        if not stop_persisted and stop_error:
            err_text = f"{exc} (stop state could not be saved to the journal: {stop_error})"
        with _STATE_MUTEX:
            _LAST_ERROR = err_text
            _TRACE_FAILURES[trace_id] = {
                "error": str(exc),
                "checked": checked,
                "saved": saved,
                "total": 3,
                "stop_persisted": stop_persisted,
                "stop_error": stop_error,
                "stop_reason": stop_reason,
                "db_path": db_path,
                "unsaved_claims": list(unsaved_claims),
                "reconciled": stop_persisted,
            }
        if not stop_persisted and stop_error:
            if isinstance(exc, sqlite3.Error):
                raise type(exc)(err_text) from exc
            raise RuntimeError(err_text) from exc
        raise
