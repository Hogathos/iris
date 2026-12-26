"""Run states: a state machine, not effects.

Every Run shown in the panel sits in exactly one run state. Buttons act
only on states, never on raw rows: the Pause button is live in FLOWING,
WARNED, and REDIRECTED, and quiet everywhere else. A redirected Run is
still running, so Pause stays live on it. Verdicts ride alongside, never instead of,
the run state: a run with no read back is Unverified, explicitly.

States are Pause, Redirect, Red button, Verify, spend cap warn, spend
cap block, Unverified, Correct, Incorrect: named states, plain words,
no scores, no percentages.
"""

from __future__ import annotations

# Run states. FLOWING means traffic may move for this Run. VERIFY_OK
# means checked clean and waiting on a human to let it go again.
STATES = ("FLOWING", "PAUSED", "REDIRECTED", "STOPPED", "VERIFY_OK", "WARNED", "BLOCKED")

# Verdicts. Unverified is the honest default: a claim without a
# read back was never checked, so it is never Correct.
VERDICTS = ("Correct", "Incorrect", "Unverified")

# (state, event) -> next state. Every Steer action is a transition;
# nothing else moves a Run. Verify never unpauses by itself: only a
# human resume after a fresh Verify returns a Run to FLOWING, and that
# resume is journaled where it happens.
TRANSITIONS = {
    ("FLOWING", "pause"): "PAUSED",
    ("FLOWING", "redirect"): "REDIRECTED",
    ("FLOWING", "red_button"): "STOPPED",
    ("FLOWING", "cap_block"): "BLOCKED",
    ("FLOWING", "cap_warn"): "WARNED",
    ("PAUSED", "verify_ok"): "VERIFY_OK",
    ("PAUSED", "resume"): "FLOWING",
    ("PAUSED", "red_button"): "STOPPED",
    ("PAUSED", "cap_block"): "BLOCKED",
    ("REDIRECTED", "pause"): "PAUSED",
    ("REDIRECTED", "verify_ok"): "VERIFY_OK",
    ("REDIRECTED", "resume"): "FLOWING",
    ("REDIRECTED", "red_button"): "STOPPED",
    ("REDIRECTED", "cap_block"): "BLOCKED",
    ("STOPPED", "resume"): "FLOWING",
    ("VERIFY_OK", "resume"): "FLOWING",
    ("VERIFY_OK", "pause"): "PAUSED",
    ("VERIFY_OK", "redirect"): "REDIRECTED",
    ("VERIFY_OK", "red_button"): "STOPPED",
    ("VERIFY_OK", "cap_block"): "BLOCKED",
    ("VERIFY_OK", "cap_warn"): "WARNED",
    ("WARNED", "pause"): "PAUSED",
    ("WARNED", "redirect"): "REDIRECTED",
    ("WARNED", "red_button"): "STOPPED",
    ("WARNED", "verify_ok"): "VERIFY_OK",
    ("WARNED", "cap_block"): "BLOCKED",
    ("WARNED", "resume"): "FLOWING",
    ("BLOCKED", "verify_ok"): "BLOCKED",
    ("BLOCKED", "resume"): "FLOWING",
    ("BLOCKED", "red_button"): "STOPPED",
    ("BLOCKED", "cap_block"): "BLOCKED",
    ("BLOCKED", "pause"): "BLOCKED",
}


def _event_for(row) -> str | None:
    """Map one journal row onto a machine event, or None when the row
    moves nothing. Control rows are the events; traffic rows are not."""
    outcome = row["outcome"]
    reason = row["reason"] or ""
    if reason.startswith("tunnel cut by"):  # a cut tunnel's close row
        return None
    if outcome == "paused" and "cap block" in reason:
        return "cap_block"
    if outcome == "paused":
        return "pause"
    if outcome == "redirected":
        return "redirect"
    if outcome == "stopped":
        return "red_button"
    if outcome == "warned":
        return "cap_warn"
    if outcome == "verified" and row["status"] == "success":
        return "verify_ok"
    # A Verify is not a resume: the Run is checked clean but still held
    # until a human retry lets it go, so the verify-ok row maps to
    # verify_ok (VERIFY_OK), never to resume. Only the retry row
    # resumes the Run. A cap lift does not: old cap-paused Runs stay
    # stopped until a human reinstates them. The "cap lifted" row
    # below maps to resume only for old journals, written when a lift
    # did resume old Runs; new lifts write no per-Run row.
    if outcome == "" and reason.startswith("verify ok"):
        return "verify_ok"
    if outcome == "" and reason in ("retry allowed after verify", "cap lifted"):
        return "resume"
    return None


def run_state(rows) -> str:
    """Fold one Run's journal rows, oldest first, into one run state.

    Pure function of the rows: same journal always gives the same state.
    A Run with no control row in its journal is FLOWING. A retry after
    Verify returns a redirected Run to REDIRECTED, not FLOWING: the
    redirect stands until a human moves the Run again, and nothing in
    the journal ends one. A redirect counts only with its human reason
    attached: redirect_run refuses without one, so an outcome without
    a reason is not a shape the proxy writes.
    """
    rows = list(rows)
    redirected = any(row["outcome"] == "redirected" and row["reason"] for row in rows)
    state = "FLOWING"
    for row in rows:
        event = _event_for(row)
        if event is None:
            continue
        if event == "resume" and redirected and state in ("PAUSED", "VERIFY_OK"):
            state = "REDIRECTED"
        else:
            state = TRANSITIONS.get((state, event), state)
    return state


def verdict_for(rows, *, empty: str = "Unverified") -> str:
    """One verdict per Run: roll-up of all Verify verdicts, else ``empty``.

    Any Incorrect wins over Unverified and Correct. Any Unverified wins
    over Correct. A claim without a read back was never checked, so the
    honest engine default is Unverified, never Correct. Presentation
    callers pass ``empty="Not checked yet"``.
    """
    verdicts: list[str] = []
    for row in rows:
        if row["outcome"] != "verified":
            continue
        reason = row["reason"] or ""
        if reason.startswith("verify call"):
            continue
        status = row["status"]
        if status == "failure" or reason == "verify Incorrect":
            verdicts.append("Incorrect")
        elif reason == "verify Unverified" or status == "unknown":
            verdicts.append("Unverified")
        elif status == "success" or reason == "verify Correct":
            verdicts.append("Correct")
    if not verdicts:
        return empty
    if "Incorrect" in verdicts:
        return "Incorrect"
    if "Unverified" in verdicts:
        return "Unverified"
    return "Correct"


def claims_rollup(claims) -> str:
    """One verdict for a Run from its checked claims, oldest first.

    Any claim Incorrect: Incorrect. None Incorrect, any Unverified:
    Unverified. All claims Correct: Correct. No claim checked yet:
    Not checked yet, in plain gray text, with no mark.
    """
    verdicts = [claim.get("verdict", "") for claim in claims or []]
    if not verdicts:
        return "Not checked yet"
    if "Incorrect" in verdicts:
        return "Incorrect"
    if "Unverified" in verdicts:
        return "Unverified"
    if all(verdict == "Correct" for verdict in verdicts):
        return "Correct"
    return "Unverified"


def _row_field(row, key: str, default: str = "") -> str:
    """Read a string field from a dict or sqlite3.Row safely."""
    try:
        value = row[key]
    except (KeyError, IndexError, TypeError):
        return default
    return default if value is None else str(value)


def _is_completed_verify_row(row) -> bool:
    """True when a journal row records a completed Verify verdict."""
    if _row_field(row, "outcome") != "verified":
        return False
    reason = _row_field(row, "reason")
    return not reason.startswith("verify call")


def _is_incorrect_verify_row(row) -> bool:
    """True when a journal row records a completed Incorrect Verify verdict."""
    if not _is_completed_verify_row(row):
        return False
    return _row_field(row, "status") == "failure" or _row_field(row, "reason") == "verify Incorrect"


def _is_pause_row(row) -> bool:
    """True for a non-cut, non-cap-block pause row."""
    if _row_field(row, "outcome") != "paused":
        return False
    row_reason = _row_field(row, "reason")
    return not row_reason.startswith("tunnel cut by") and "cap block" not in row_reason


def _is_refused_pause_traffic(row) -> bool:
    """True when a paused row records refused proxy traffic (HTTP 503) rather than hold entry."""
    return bool(_row_field(row, "http_status").strip())


def _active_pause_entry_index(row_list) -> int | None:
    """Return the pause-entry index for the active hold after the last resume, or None.

    A paused Run logs a fresh ``outcome='paused'`` row (HTTP 503) for every
    refused request while the hold remains active. Anchoring on the first
    non-cut, non-cap-block pause-entry row after the last resume strictly
    before the latest pause keeps refused proxy traffic from moving the hold
    boundary past post-pause verdicts or late finish records. When a Run has
    only refused-traffic pause rows after the last resume (such as a network
    override 503 with no prior pause control row), anchors on the first such
    row instead.
    """
    latest_idx = None
    for idx in range(len(row_list) - 1, -1, -1):
        if _is_pause_row(row_list[idx]):
            latest_idx = idx
            break
    if latest_idx is None:
        return None
    resume_idx = _last_resume_before(row_list, latest_idx)
    first_any = None
    for idx in range(resume_idx + 1, latest_idx + 1):
        row = row_list[idx]
        if not _is_pause_row(row):
            continue
        if first_any is None:
            first_any = idx
        if not _is_refused_pause_traffic(row):
            return idx
    return first_any if first_any is not None else latest_idx


def _last_resume_before(row_list, pause_idx: int) -> int:
    """Return the index of the latest resume event strictly before pause_idx, or -1."""
    for idx in range(pause_idx - 1, -1, -1):
        if _event_for(row_list[idx]) == "resume":
            return idx
    return -1


def has_active_finish_record(rows) -> bool:
    """True only when a structured finish record belongs to the active hold.

    Requires an exact ``outcome == "finished"`` row strictly after the
    previous resume and strictly before the active hold's pause entry. Substring
    checks over reason text are never used. A human pause or an
    Incorrect-caused Steer pause does not report an unconfirmed finish.
    """
    row_list = list(rows) if rows is not None else []
    pause_idx = _active_pause_entry_index(row_list)
    if pause_idx is None:
        return False
    reason = _row_field(row_list[pause_idx], "reason").strip()
    if reason == "human pause":
        return False
    segment = row_list[_last_resume_before(row_list, pause_idx) + 1 : pause_idx]
    if reason == "Steer pause" and any(_is_incorrect_verify_row(r) for r in segment):
        return False
    return any(_row_field(r, "outcome") == "finished" for r in segment)


def pause_attribution(rows=None, *, pause_reason: str = "", verdict: str = "") -> dict[str, str]:
    """Derive pause actor, recorded cause, and plain sentence from the active hold entry.

    Attribution is strictly bounded to evidence at or before the hold entry.
    Results and refused 503 traffic recorded after the pause never change the
    stated cause. When no earlier result in the active hold segment explains a
    Steer pause, the literal recorded cause is retained.
    """
    row_list = list(rows) if rows is not None else []
    pause_idx = _active_pause_entry_index(row_list)
    if pause_idx is not None:
        reason = _row_field(row_list[pause_idx], "reason").strip()
    else:
        reason = (pause_reason or "").strip()

    if reason == "human pause":
        return {
            "actor": "human",
            "cause": "human pause",
            "reason": reason,
            "sentence": "You paused this Run.",
        }
    if reason == "Steer pause":
        incorrect_caused = False
        if pause_idx is not None:
            segment = row_list[_last_resume_before(row_list, pause_idx) + 1 : pause_idx]
            incorrect_caused = any(_is_incorrect_verify_row(r) for r in segment)
        if incorrect_caused:
            return {
                "actor": "iris",
                "cause": "incorrect",
                "reason": reason,
                "sentence": "Iris paused this Run because a claim was Incorrect.",
            }
        return {
            "actor": "iris",
            "cause": reason,
            "reason": reason,
            "sentence": f"Iris paused this Run ({reason}).",
        }
    if reason:
        return {
            "actor": "iris",
            "cause": reason,
            "reason": reason,
            "sentence": f"Iris paused this Run ({reason}).",
        }
    return {
        "actor": "unknown",
        "cause": "",
        "reason": "",
        "sentence": "This Run is paused.",
    }


def waiting_notice(prefix: str, state: str, rows=None, *, finish_template: str = "") -> str:
    """Format the shared waiting notice for both the native strip and HTML alert banner."""
    if state == "REDIRECTED":
        return f"Run {prefix} is waiting for you. This Run was redirected and needs your review."
    if has_active_finish_record(rows):
        template = (
            finish_template or "Run {prefix} is waiting for you. The agent says it finished, and Iris could not confirm it."
        )
        return template.format(prefix=prefix)
    info = pause_attribution(rows)
    if info["actor"] == "unknown":
        return f"Run {prefix} is waiting for you. This Run is paused and needs your review."
    return f"Run {prefix} is waiting for you. {info['sentence']}"


def status_word(state: str, finished: bool = False) -> str:
    """The Status cell word for a run state: plain words only.

    Running, Paused, Stopped, Finished. A redirected Run still works,
    so it reads Running. A checked-clean Run held for a human reads
    Paused. Cap-blocked and red-button Runs read Stopped.
    """
    if state == "STOPPED" or state == "BLOCKED":
        return "Stopped"
    if state == "PAUSED":
        return "Paused"
    if state == "VERIFY_OK":
        return "Finished" if finished else "Paused"
    if finished:
        return "Finished"
    return "Running"


def next_step(state: str, verdict: str) -> str:
    """One plain-words next step for a Run, from its state and verdict."""
    if state == "FLOWING" and verdict == "Unverified":
        return "Run is flowing, nothing checked yet. Verify it, or pause it to look."
    if state == "VERIFY_OK":
        return "Run checked clean. A human can let it go again."
    if state == "FLOWING":
        return "Run is flowing and its last check passed. Keep watching."
    if state == "PAUSED":
        return "Run is paused. Verify it, then a human can let it go again."
    if state == "REDIRECTED":
        return "Run now goes to its safe destination. Verify it there."
    if state == "STOPPED":
        return "Run is stopped. It stays stopped until a human says otherwise."
    if state == "WARNED":
        return "Money spent at 80% of cap. Run continues. Watch spend and prepare to pause if it reaches the cap."
    if state == "BLOCKED":
        return "Run blocked at 100% of cap. Verify it, then a human must unblock it before it flows again."
    return "Run state unknown. Ask a human before it moves again."


def pause_button_live(state: str) -> tuple:
    """Whether the Pause button is live for a Run in this state, and why
    in plain words when it is not. The button never pauses twice."""
    if state == "FLOWING":
        return True, "Pause this Run now."
    if state == "WARNED":
        return True, "Money spent at 80% of cap, run continues"
    if state == "REDIRECTED":
        return True, "Redirected Run is still running. Pause it now."
    if state == "BLOCKED":
        return (False, "Blocked at 100% of cap, a human must check it again, then unblock after Verify")
    if state == "VERIFY_OK":
        return False, "Run is checked clean, waiting for a human to let it go."
    if state in STATES:
        return False, "Run is stopped or paused, so the Pause button rests."
    return False, "Run state unknown, so the Pause button rests."
