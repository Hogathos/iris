"""Iris consumer dashboard: Runs, one Run, and the human controls.

One server renders the consumer face: the Runs list and the Run
detail at ?tier=simple (or ?tier=advanced with More detail on),
plus the control routes the page forms post to. No Developer page
or route lives here: dev routes are never registered, not merely
hidden behind a flag. Loopback only, and every post carries the
per-launch token the server checks alongside the Host header.

Plain words only on screen: no trace_id without "Run", no stat
without its meaning. Verdicts read Correct, Incorrect, Unverified,
never failed, never unknown. Costs show only when a real source gave
them: Iris never guesses.
"""

from __future__ import annotations

import datetime
import hashlib
import html
import os
import secrets
import sqlite3
import sys
import threading
from urllib.parse import urlsplit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import api as api_module
import db as db_module
import run_states as states_module
from fastapi import APIRouter, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from human_seams import devpanel_verify
from human_seams import pause_run as seam_pause_run

#: The consumer routes below, shared with the dev app. The dev panel
#: adds its Developer routes on top of these in dev mode only.
consumer_router = APIRouter()


#: The loopback spot number: the address the human gives an agent.
#: It is the proxy port. 8888.
SPOT = 8888


#: Per-launch token, in memory only. Made fresh at every startup,
#: never written to disk, never logged, never shown on screen. Every
#: post the panel makes carries it; a post without it is refused.
_server_token: str | None = None
#: The panel's own port, recorded at startup for the Host check.
_server_port: int | None = None


def new_panel_token() -> str:
    """A fresh per-launch token. Secrets only, never stored anywhere."""
    return secrets.token_hex(32)


def install_identity(port: int) -> str:
    """Record this launch: fresh token plus the panel's own port."""
    global _server_token, _server_port
    _server_token = new_panel_token()
    _server_port = int(port)
    return _server_token


def clear_identity() -> None:
    """Forget this launch. Tests and shutdown use this, nothing else."""
    global _server_token, _server_port
    _server_token = None
    _server_port = None


def server_token() -> str | None:
    """The current per-launch token, or None before startup."""
    return _server_token


def check_host(host_header: str | None) -> bool:
    """True when the Host header names this computer and panel port.

    Only 127.0.0.1 and localhost with the panel's own port pass. When
    no server identity is installed (tests calling routes directly),
    the check stays out of the way.
    """
    if _server_port is None:
        return True
    if not host_header:
        return False
    host = host_header.strip().lower()
    if host.startswith("["):
        return False
    name, sep, port = host.rpartition(":")
    if not sep or not port.isdigit():
        return False
    return name in ("127.0.0.1", "localhost") and int(port) == _server_port


def check_token(token: str | None) -> bool:
    """True when the post carries this launch's token.

    When no server identity is installed (tests calling routes
    directly), the check stays out of the way.
    """
    if _server_token is None:
        return True
    return bool(token) and secrets.compare_digest(token, _server_token)


def _host_of(request) -> str | None:
    """The Host header of a request, or None when it has none."""
    headers = getattr(request, "headers", None) or {}
    if hasattr(headers, "get"):
        return headers.get("host")
    return None


def _refused_request(request, token: str | None = None):
    """Refuse a request that fails the Host or token check, or None.

    The Host check runs on every request. The token check runs on
    every post, never on a plain read: a GET carries no token, and
    refusing it for that would lock the human out of their own
    dashboard. A refused post changes nothing and says so in plain
    words. A refused Host is a 403 in plain words. A token that is
    not a real string (a direct call that leaves the default in
    place) carries no token, so the check stays out of its way.
    """
    if not check_host(_host_of(request)):
        return HTMLResponse(
            "<html><body><p>Iris refused this request because it did not come from this computer.</p></body></html>",
            status_code=403,
        )
    if isinstance(token, str) and not check_token(token):
        return HTMLResponse("<html><body><p>This page is out of date. Reload it.</p></body></html>", status_code=403)
    return None


def _gone() -> HTMLResponse:
    """A Developer route in the consumer build: nothing here."""
    return HTMLResponse("<html><body><p>Not found in this build.</p></body></html>", status_code=404)


def _version() -> str:
    """The Iris version for the footer, from the VERSION file."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "VERSION"), encoding="utf-8") as handle:
            return handle.read().strip() or "0.1.0"
    except OSError:
        return "0.1.0"


# Shared strings: the app shell uses these same objects, so the two
# faces can never drift apart where the same thing appears.
VERIFY_TOOLTIP = "Check the selected Run. You type what was checked, in plain words, and stamp approval."


PAUSE_TOOLTIP = "Hold the selected Run. Its next call waits until you click Resume."


RESUME_TOOLTIP = "Let the selected Run go on."


EMERGENCY_TOOLTIP = "Block every call from every agent that uses Iris. Nothing gets through until you turn it back on."


MORE_TOOLTIP = "Shows how Iris reached each verdict, and a few extra controls."


WATCHING_ON_TOOLTIP = "Iris is watching your agents. Click to turn watching off."


WATCHING_OFF_TOOLTIP = "Watching is off. Click to turn it on."


RUN_TOOLTIP = "One job your agent does, from start to end."


STARTED_TOOLTIP = "When the Run's first call reached Iris."


STATUS_TOOLTIP = "Where the Run is now."


VERDICT_TOOLTIP = (
    "Whether the agent's claims check out. Correct, "
    "Incorrect, or Unverified. Unverified means Iris "
    "could not tell. Iris never guesses."
)


COST_TOOLTIP = "What this Run cost, when Iris can work it out. Otherwise it says Unverified."


CALLS_TOOLTIP = "How many times the agent reached out during this Run."


WENT_TO_TOOLTIP = "The places the calls went."


PICK_FIRST_TOOLTIP = "Pick a Run in the list first."


PICK_FIRST_APP_TOOLTIP = "Pick a Run in the table first."


SUMMARY_NOTHING = "The agent is working. Iris has not checked any claims yet."


SUMMARY_SO_FAR = "The agent is working. Every claim so far is Correct."


SUMMARY_WORKING = "The agent is working."


SUMMARY_COULD_NOT = "The agent is working. Iris could not check every claim."


SUMMARY_PAUSED = "You paused this Run. Its next call is waiting."


SUMMARY_STOPPED = "Iris stopped this Run. A claim was Incorrect."


SUMMARY_ESTOP = "Emergency stop ended this Run."


SUMMARY_FINISHED = "The agent finished. Every claim is Correct."


SUMMARY_FINISHED_UNVERIFIED = "The agent finished. Iris could not check every claim."


STRIP_ESTOP = (
    "Emergency stop is on. Iris is blocking every call. Your "
    "agent may still be running. Close it yourself if you want "
    "it fully off."
)


STRIP_WAITING = "Run {prefix} is waiting for you. The agent says it finished, and Iris could not confirm it."


STRIP_BLOCKED = "Iris blocked a call to {place}. It could not work out what the call costs, and you have a daily limit set."


STRIP_ALLOWED = "{place} is allowed. Calls to it will not count toward your limit."


STRIP_PORT = "Iris couldn't start watching. Another program on this computer is using the spot Iris needs."


FIRST_RUN_ONE = "Iris watches what your agent does on this computer."


FIRST_RUN_TWO = "Everything stays on this computer. Iris needs no account."


FIRST_RUN_THREE = "It sees where each tool call goes, how big it is, and how long it takes."


FIRST_RUN_FOUR = (
    "When your agent says it did something, Iris looks for "
    "itself and tells you: Correct, Incorrect, or Unverified. "
    "Unverified means Iris could not tell. Iris will tell "
    "you if an action is unverifiable, and ask you what "
    "to do."
)


FIRST_RUN_DEMO_LINE = "The demo runs on this computer only. It costs $0.00."


FIRST_RUN_DEMO = "Run the demo"


FIRST_RUN_SKIP = "Skip the demo and open the dashboard"


LOADING_STARTING = "Starting Iris…"


LOADING_SLOW = "Iris is taking longer than usual."


LOADING_RETRY = "Try again"


LOADING_FAILED = "The dashboard didn't load. Verify, Pause, and Emergency stop still work."


SAVED_WORD = "Saved."


SAVE_NOTE = "The file lists what each Run did and what Iris found. It holds no message text and no keys."


SETTINGS_UPDATES = "Iris never updates itself. Use Help, then Check for updates, to see if there is a newer version."


SETTINGS_JOURNAL_LINE = "Everything Iris saves is in this folder. Nothing is sent anywhere."


SETTINGS_SPOT_LINE = "Your agent needs the new address after you change this."


LIMITS_WARN_LINE = "Iris warns you at 80% of your daily limit and blocks calls at 100%."


LIMITS_COUNT_LINE = (
    "Iris counts a cost only when it can work it out. A "
    "call with an Unverified cost is not counted, unless "
    "you allow that place below. When a limit is set, Iris "
    "blocks calls it cannot price, unless you have allowed "
    "that place."
)


DEVELOPER_LINE = "Developer tools. This page does extra things the Iris app does not. It only works on this computer."


FOOTER_LINE = "Iris Developer {version}. This page is only on this computer."


def _short(trace_id: str) -> str:
    """Human name for a Run: short, plain, no jargon."""
    return "Run " + (trace_id or "?")[:8]


def _esc(text: object) -> str:
    return html.escape("" if text is None else str(text), quote=True)


def _money(value) -> str:
    return "Unverified" if value is None else f"${value:.2f}"


def _tier_query(tier: str) -> str:
    """Query string that keeps the tier, or empty when no tier.

    The tier rides in page links and in redirect targets, so it is
    escaped here, once: the same value shows in HTML, and a hostile
    tier cannot break out of an attribute or a header.
    """
    return f"?tier={_esc(tier)}" if tier else ""


def _local_target(target: str) -> str:
    """Allow only a local redirect target. Anything else goes home.

    A redirect built from a human-provided value stays on this
    computer: a path on this panel, no scheme, no host, no backslash
    trick, no line break. Anything else falls back to "/".
    """
    if not isinstance(target, str):
        return "/"
    text = target.replace("\\", "")
    try:
        parsed = urlsplit(text)
    except ValueError:
        return "/"
    if parsed.scheme or parsed.netloc:
        return "/"
    if not text.startswith("/"):
        return "/"
    if "\r" in text or "\n" in text:
        return "/"
    return text


def _is_simple(tier: str) -> bool:
    """True only for Simple: hide the diagnostic columns and tabs.

    No tier means show everything, so the dev panel works exactly as
    before. An unknown tier also shows everything, never a blank.
    """
    return tier == "simple"


def _row_words(row: dict) -> str:
    """One plain-words line for a journal row."""
    if row["outcome"] == "paused":
        return "paused: run stopped, retry needs a fresh Verify."
    if row["outcome"] == "blocked":
        return f"blocked: {row['reason'] or 'not allowed'}."
    if row["outcome"] == "rate_limited":
        return "slowed down by the rate limit."
    if row["outcome"] == "redirected":
        return "redirected: run now goes to its safe destination."
    if row["outcome"] == "stopped":
        return "stopped: all runs stopped, approval needed for a new Run."
    if row["outcome"] == "verified":
        if row["status"] == "success":
            return "verified Correct: read back matched the claim."
        if row["status"] == "failure":
            return "verified Incorrect: read back contradicted the claim."
        return "unverified: read back could not be done."
    if row.get("method") == "VERIFY" and row.get("reason", "").startswith("verify ok:"):
        return row["reason"]
    if row["outcome"] == "warned":
        return "warned, money spent at 80% of cap."
    if row["status"] == "success":
        return "allowed: run flowed."
    if row["status"] == "unknown":
        return "unverified: nothing checked this yet."
    return "failed: run did not go through."


def _rows_for(trace_id: str) -> list:
    """Every journal row for one Run, oldest first. Read only."""
    conn = db_module.open_read_connection(api_module.DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM attempts WHERE trace_id = ? ORDER BY id", (trace_id,))]
    finally:
        conn.close()


def _claims_for(trace_id: str) -> list:
    """Every checked claim for one Run, oldest first. Read only."""
    conn = db_module.open_read_connection(api_module.DB_PATH)
    try:
        return db_module.load_claims(conn, trace_id)
    finally:
        conn.close()


def _rows_and_claims_for(trace_id: str) -> tuple[list, list]:
    """Every journal row and checked claim for one Run, from one snapshot. Read only."""
    rows, claims, _lease = _rows_claims_and_lease_for(trace_id)
    return rows, claims


def _rows_claims_and_lease_for(trace_id: str) -> tuple[list, list, str | None]:
    """Every journal row, checked claim, and demo lease lock path from one snapshot."""
    conn = db_module.open_read_connection(api_module.DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        rows = [dict(r) for r in conn.execute("SELECT * FROM attempts WHERE trace_id = ? ORDER BY id", (trace_id,))]
        try:
            claims = db_module.load_claims(conn, trace_id)
        except Exception:
            claims = []
        lease: str | None = None
        try:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (f"demo_lease:{trace_id}",)).fetchone()
            if row is not None and row[0]:
                lease = str(row[0])
        except sqlite3.Error:
            lease = None
        conn.commit()
        return rows, claims, lease
    except Exception:
        try:
            if conn.in_transaction:
                conn.rollback()
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def _verify_verdicts_from_rows(rows) -> list[str]:
    """Return ordered Verify verdicts recorded in attempts for this Run."""
    out: list[str] = []
    for row in rows:
        if row.get("outcome") != "verified":
            continue
        reason = row.get("reason") or ""
        if reason in ("verify Correct", "verify Incorrect", "verify Unverified"):
            out.append(reason[len("verify ") :])
    return out


def _journal_demo_failed_reason(rows) -> str | None:
    """Plain error text when the journal itself records a demo failure stop."""
    for row in reversed(list(rows)):
        reason = row.get("reason") or ""
        if row.get("outcome") == "stopped" and reason.startswith("demo failed:"):
            return reason[len("demo failed:") :].strip() or "unexpected failure"
    return None


def _journal_demo_interrupted(rows) -> bool:
    """True when the journal itself records an interrupted demo stop."""
    for row in reversed(list(rows)):
        reason = row.get("reason") or ""
        if row.get("outcome") == "stopped" and reason.startswith("demo interrupted:"):
            return True
    return False


def _resolve_demo_run(trace_id: str, rows: list, claims: list, lease_lock_path: str | None = None, state=None) -> dict:
    """Single source of truth for Run state, verdict, counts, and completion."""
    if not _is_demo(rows):
        run_state = states_module.run_state(rows)
        pending_keys: list[str] = []
        committed_checks: list[dict] = []
        for row in rows:
            if row.get("outcome") != "verified":
                continue
            reason = row.get("reason") or ""
            if reason.startswith("verify call "):
                pending_keys.append(reason[len("verify call ") :].strip())
                continue
            status = row.get("status")
            v: str | None = None
            if status == "failure" or reason == "verify Incorrect":
                v = "Incorrect"
            elif reason == "verify Unverified" or status == "unknown":
                v = "Unverified"
            elif status == "success" or reason == "verify Correct":
                v = "Correct"
            if v is None:
                continue
            key = pending_keys.pop(0) if pending_keys else ""
            idx = len(committed_checks) + 1
            read_attempted = v in ("Correct", "Incorrect")
            if v == "Correct":
                found = "Verify read-back matched the claim."
            elif v == "Incorrect":
                found = "Verify read-back contradicted the claim."
            else:
                found = "Verify could not confirm the claim."
            committed_checks.append(
                {
                    "claim": f"Verify check ({key})" if key and key != "-" else f"Verify check {idx}",
                    "verdict": v,
                    "looked_at": "local read-back" if read_attempted else "no read attempted",
                    "found": found,
                    "took_ms": None,
                    "created_at": row.get("created_at") or "",
                    "read_attempted": read_attempted,
                }
            )
        display_claims = list(claims) + committed_checks[len(claims) :]
        verdict = _run_verdict(trace_id, rows, claims=display_claims)
        state_word = states_module.status_word(run_state, finished=False)
        return {
            "rows": rows,
            "claims": claims,
            "display_claims": display_claims,
            "state": run_state,
            "state_word": state_word,
            "verdict": verdict,
            "checked_count": len(display_claims),
            "saved_count": len(display_claims),
            "failed_reason": None,
            "stop_persisted": True,
            "stop_error": None,
            "interrupted": False,
            "completed": False,
        }

    from appmode import demo as demo_module

    if state is None:
        app_state = getattr(app, "state", None)
        state = getattr(app_state, "proxy_state", None) if app_state is not None else None

    info = demo_module.demo_failure_for(trace_id)
    if info is not None and not info.get("reconciled", True) and state is not None:
        if demo_module.reconcile_demo_failures(state, expected_db_path=api_module.DB_PATH) > 0:
            rows, claims, lease_lock_path = _rows_claims_and_lease_for(trace_id)
            info = demo_module.demo_failure_for(trace_id)

    def _derive_demo_snapshot(cur_rows: list, cur_claims: list, cur_info: dict | None, cur_lease: str | None) -> dict:
        base_state = states_module.run_state(cur_rows)
        saved_count = len(cur_claims)
        row_verdicts = _verify_verdicts_from_rows(cur_rows)
        checked_from_info = int(cur_info["checked"]) if cur_info is not None and "checked" in cur_info else 0
        checked_count = max(saved_count, len(row_verdicts), checked_from_info)

        display_claims = list(cur_claims)
        if cur_info is not None:
            for unsaved in cur_info.get("unsaved_claims") or []:
                if len(display_claims) >= checked_count:
                    break
                entry = dict(unsaved)
                entry["unsaved"] = True
                display_claims.append(entry)

        journal_failed = _journal_demo_failed_reason(cur_rows) is not None
        journal_interrupted = _journal_demo_interrupted(cur_rows)
        owner_lost = bool(cur_lease and demo_module.check_demo_ownership(trace_id, cur_lease) == "lost")
        write_failed = bool(
            journal_failed or journal_interrupted or cur_info is not None or base_state in ("STOPPED", "BLOCKED") or owner_lost
        )

        demo_said = (demo_module.CLAIM_ONE_SAID, demo_module.CLAIM_TWO_SAID, demo_module.CLAIM_THREE_SAID)
        demo_looked = (demo_module.LOOKED_AT, "that service", demo_module.LOOKED_AT)
        while len(display_claims) < len(row_verdicts):
            idx = len(display_claims)
            v = row_verdicts[idx]
            said = demo_said[idx] if idx < len(demo_said) else f"Claim {idx + 1}"
            looked_at = demo_looked[idx] if idx < len(demo_looked) else demo_module.LOOKED_AT
            if write_failed:
                display_claims.append(
                    {
                        "claim": said,
                        "verdict": v,
                        "looked_at": looked_at,
                        "found": f"Verify returned {v}, but this claim row could not be saved to the journal.",
                        "took_ms": None,
                        "created_at": "",
                        "unsaved": True,
                    }
                )
            else:
                display_claims.append(
                    {
                        "claim": said,
                        "verdict": v,
                        "looked_at": looked_at,
                        "found": f"Verify returned {v}; saving this claim row to the journal is pending.",
                        "took_ms": None,
                        "created_at": "",
                        "pending": True,
                        "unsaved": False,
                    }
                )

        failed_reason = _journal_demo_failed_reason(cur_rows)
        if not failed_reason and cur_info is not None:
            failed_reason = str(cur_info.get("error") or "").strip() or "unexpected failure"

        stop_persisted = True
        stop_error: str | None = None
        if cur_info is not None and not cur_info.get("stop_persisted", True) and base_state != "STOPPED":
            stop_persisted = False
            stop_error = str(cur_info.get("stop_error") or "journal is not writable")

        return {
            "base_state": base_state,
            "saved_count": saved_count,
            "row_verdicts": row_verdicts,
            "checked_count": checked_count,
            "display_claims": display_claims,
            "failed_reason": failed_reason,
            "stop_persisted": stop_persisted,
            "stop_error": stop_error,
            "interrupted": journal_interrupted,
        }

    snap = _derive_demo_snapshot(rows, claims, info, lease_lock_path)
    base_state = snap["base_state"]
    saved_count = snap["saved_count"]
    row_verdicts = snap["row_verdicts"]
    checked_count = snap["checked_count"]
    display_claims = snap["display_claims"]
    failed_reason = snap["failed_reason"]
    stop_persisted = snap["stop_persisted"]
    stop_error = snap["stop_error"]
    interrupted = snap["interrupted"]

    if (
        not interrupted
        and failed_reason is None
        and base_state not in ("STOPPED", "BLOCKED", "PAUSED")
        and not _demo_finished(rows, display_claims, base_state)
        and lease_lock_path
        and demo_module.check_demo_ownership(trace_id, lease_lock_path) == "lost"
    ):
        rows, claims, lease_lock_path = _rows_claims_and_lease_for(trace_id)
        info = demo_module.demo_failure_for(trace_id)
        snap = _derive_demo_snapshot(rows, claims, info, lease_lock_path)
        base_state = snap["base_state"]
        saved_count = snap["saved_count"]
        row_verdicts = snap["row_verdicts"]
        checked_count = snap["checked_count"]
        display_claims = snap["display_claims"]
        failed_reason = snap["failed_reason"]
        stop_persisted = snap["stop_persisted"]
        stop_error = snap["stop_error"]
        interrupted = snap["interrupted"]

        still_lost = bool(
            not interrupted
            and failed_reason is None
            and base_state not in ("STOPPED", "BLOCKED", "PAUSED")
            and not _demo_finished(rows, display_claims, base_state)
            and saved_count < 3
            and lease_lock_path
            and demo_module.check_demo_ownership(trace_id, lease_lock_path) == "lost"
        )
        if still_lost:
            if state is not None:
                reconciled = demo_module.reconcile_interrupted_demo(state, trace_id, expected_db_path=api_module.DB_PATH)
                rows, claims, lease_lock_path = _rows_claims_and_lease_for(trace_id)
                info = demo_module.demo_failure_for(trace_id)
                snap = _derive_demo_snapshot(rows, claims, info, lease_lock_path)
                base_state = snap["base_state"]
                saved_count = snap["saved_count"]
                row_verdicts = snap["row_verdicts"]
                checked_count = snap["checked_count"]
                display_claims = snap["display_claims"]
                failed_reason = snap["failed_reason"]
                stop_persisted = snap["stop_persisted"]
                stop_error = snap["stop_error"]
                interrupted = snap["interrupted"]
                if (
                    not reconciled
                    and not interrupted
                    and failed_reason is None
                    and base_state not in ("STOPPED", "BLOCKED", "PAUSED")
                    and not _demo_finished(rows, display_claims, base_state)
                    and saved_count < 3
                    and lease_lock_path
                    and demo_module.check_demo_ownership(trace_id, lease_lock_path) == "lost"
                ):
                    interrupted = True
            else:
                interrupted = True

    if interrupted:
        eff_state = "STOPPED"
        state_word = "Stopped (interrupted)"
    elif failed_reason is not None:
        eff_state = "STOPPED"
        state_word = "Stopped"
    else:
        eff_state = base_state
        finished = _demo_finished(rows, display_claims, eff_state)
        state_word = states_module.status_word(eff_state, finished=finished)

    verdict = states_module.claims_rollup(display_claims) if display_claims else states_module.verdict_for(rows)
    if "Incorrect" in row_verdicts:
        verdict = "Incorrect"
    if (failed_reason is not None or interrupted) and verdict == "Correct" and checked_count < 3:
        verdict = "Unverified"

    completed = bool(
        failed_reason is None
        and not interrupted
        and not _stopped_by_button(rows)
        and (state_word == "Finished" or (state_word == "Stopped" and verdict == "Incorrect"))
    )

    return {
        "rows": rows,
        "claims": claims,
        "display_claims": display_claims,
        "state": eff_state,
        "state_word": state_word,
        "verdict": verdict,
        "checked_count": checked_count,
        "saved_count": saved_count,
        "failed_reason": failed_reason,
        "stop_persisted": stop_persisted,
        "stop_error": stop_error,
        "interrupted": interrupted,
        "completed": completed,
    }


def _is_demo(rows) -> bool:
    """True when a journal row marks this Run as the demo."""
    return any((row.get("reason") or "").startswith("verify call demo") for row in rows)


def _is_sample(rows) -> bool:
    """True when a journal row marks this Run as made-up sample data."""
    return any((row.get("reason") or "").startswith("verify call sample") for row in rows)


def _demo_failed_reason(trace_id: str, rows) -> str | None:
    """Plain error text when a demo Run stopped because of a failure."""
    for row in reversed(list(rows)):
        reason = row.get("reason") or ""
        if row.get("outcome") == "stopped" and reason.startswith("demo failed:"):
            return reason[len("demo failed:") :].strip() or "unexpected failure"
    from appmode import demo as demo_module

    info = demo_module.demo_failure_for(trace_id)
    if info is not None:
        return str(info.get("error") or "").strip() or "unexpected failure"
    return None


def _demo_finished(rows, claims, run_state: str) -> bool:
    """True when a demo Run saved all 3 claims without stopping, pausing, or finding an Incorrect claim."""
    saved_claims = [claim for claim in claims if not claim.get("pending") and not claim.get("unsaved")]
    return bool(
        _is_demo(rows)
        and len(saved_claims) >= 3
        and run_state not in ("STOPPED", "BLOCKED", "PAUSED")
        and not any(claim.get("verdict") == "Incorrect" for claim in claims)
    )


def _run_label(trace_id: str, rows) -> str:
    """Run plus prefix, with Demo or Sample where marked."""
    label = _short(trace_id)
    if _is_demo(rows):
        return label + " · Demo"
    if _is_sample(rows):
        return label + " · Sample"
    return label


def _run_verdict(trace_id: str, rows, claims=None) -> str:
    """The roll-up: preserve every outcome across claims and journal Verify rows."""
    if claims is None:
        try:
            claims = _claims_for(trace_id)
        except Exception:
            claims = []
    row_verdicts = _verify_verdicts_from_rows(rows)
    combined = list(claims) + [{"verdict": v} for v in row_verdicts]
    if combined:
        return states_module.claims_rollup(combined)
    return states_module.verdict_for(rows, empty="Not checked yet")


_STYLE = (
    "<style>"
    "body { font-family: system-ui, sans-serif; font-size: 14px; "
    "margin: 1em auto; max-width: 1100px; line-height: 1.5; "
    "padding: 0 1em; }"
    "table { border-collapse: collapse; margin: 0.5em 0; width: 100%; }"
    "th, td { border-bottom: 1px solid #999; padding: 0.45em 0.6em; "
    "text-align: left; height: 32px; }"
    "thead th { position: sticky; top: 0; background: #fff; }"
    "td.num { text-align: right; font-variant-numeric: tabular-nums; }"
    "button { padding: 0.3em 0.9em; font-size: 14px; }"
    "input, select { padding: 0.2em 0.4em; font-size: 14px; }"
    "section { margin: 1.5em 0; }"
    ".topbar { display: flex; gap: 1em; align-items: center; }"
    ".topbar .status { flex: 1; }"
    ".tabs a { margin-right: 1em; }"
    ".gray { color: #555; }"
    ".alert-amber { border: 1px solid #999; border-left: 6px solid "
    "#b8860b; padding: 0.6em 1em; margin: 1em 0; }"
    ".alert-red { border: 1px solid #999; border-left: 6px solid "
    "#8b0000; padding: 0.6em 1em; margin: 1em 0; }"
    ".danger { border: 2px solid #8b0000; padding: 1em; }"
    "button.estop { background: #8b0000; color: #fff; "
    "border: 2px solid #8b0000; }"
    ".correct { color: #0a6b0a; } .incorrect { color: #8b0000; } "
    ".unverified { color: #8a6d00; }"
    "@media (prefers-color-scheme: dark) { "
    "body { background: #111; color: #eee; } "
    "thead th { background: #111; } "
    ".gray { color: #aaa; } "
    "a { color: #7ab8ff; } }"
    "</style>"
)


def _token_field() -> str:
    """The hidden per-launch token every post carries."""
    return f'<input type="hidden" name="token" value="{_esc(_server_token)}">' if _server_token else ""


def _started_word(created_at: str) -> str:
    """When the Run started: the time today, else the date and time."""
    text = str(created_at or "")
    try:
        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    except Exception:
        today = ""
    if text[:10] == today and len(text) >= 16:
        return text[11:16]
    return text[:16].replace("T", " ")


def _is_loopback(dest: str) -> bool:
    """True for destinations on this computer."""
    host = (dest or "").strip().lower()
    if host.startswith("["):
        return False
    name = host.rpartition(":")[0] or host
    return name in ("127.0.0.1", "localhost", "::1")


def _verdict_cell(verdict: str) -> str:
    """The verdict mark and word. Never color alone."""
    if verdict == "Correct":
        return '<span class="correct">✓ Correct</span>'
    if verdict == "Incorrect":
        return '<span class="incorrect">✕ Incorrect</span>'
    if verdict == "Unverified":
        return '<span class="unverified">? Unverified</span>'
    return '<span class="gray">Not checked yet</span>'


def _outcome_cell(row: dict) -> str:
    """The Outcome word and its tooltip for one call row."""
    outcome = row.get("outcome", "")
    reason = row.get("reason") or ""
    status = row.get("status", "")
    if outcome in ("blocked", "rate_limited"):
        return '<span title="Iris stopped the call before it went out.">Blocked</span>'
    if reason.startswith("tunnel cut by"):
        return '<span title="You or Iris cut the call while it was in progress.">Cut off</span>'
    if status == "success" and outcome in ("allowed", ""):
        return '<span title="The place answered.">Answered</span>'
    if status == "failure":
        return '<span title="The place answered with an error, or could not be reached.">Failed</span>'
    return '<span title="The call went out, but no answer came back. Iris can\'t say if it worked.">Unverified</span>'


def _is_call_row(row: dict) -> bool:
    """True for traffic rows: the metadata Iris keeps per call.

    Control rows (pauses, Verify checks, caps) are notes about the
    Run, not calls. The Calls tab shows calls only, never the notes.
    """
    if row.get("method") in ("CAP", "APPROVE", "VERIFY", "RETRY", "TIMEOUT", "OVERRIDE"):
        return False
    return row.get("outcome") in ("allowed", "blocked", "rate_limited", "")


CALLS_WORD_TIP = "Each time the agent reached out to something."


def _went_to(call_rows) -> str:
    """Where the calls went, in plain words, with the calls tooltip."""
    dests = []
    for row in call_rows:
        dest = row.get("dest_host") or ""
        if dest and dest not in dests:
            dests.append(dest)
    calls_word = '<span title="' + _esc(CALLS_WORD_TIP) + '">calls</span>'
    if not dests:
        return "No calls yet. Iris wrote each claim down before doing anything else."
    if all(_is_loopback(dest) for dest in dests):
        n = len(call_rows)
        return f"{n} {calls_word}. All of them stayed on this computer."
    n = len(call_rows)
    m = len(dests)
    return f"{n} {calls_word} to {m} place{'s' if m != 1 else ''}."


def _went_to_cell(call_rows) -> str:
    """The Went to cell: this computer, or the first place plus more."""
    dests = []
    for row in call_rows:
        dest = row.get("dest_host") or ""
        if dest and dest not in dests:
            dests.append(dest)
    if not dests or all(_is_loopback(dest) for dest in dests):
        return "this computer"
    if len(dests) == 1:
        return _esc(dests[0])
    return _esc(dests[0]) + f" +{len(dests) - 1} more"


def _summary_for(state_word: str, verdict: str, claims, stopped_by_button: bool, pause_reason: str = "") -> str:
    """The Run detail summary sentence, one of the pinned set."""
    if state_word == "Paused":
        if pause_reason == "human pause":
            return SUMMARY_PAUSED
        if verdict == "Incorrect" or any(c.get("verdict") == "Incorrect" for c in (claims or [])):
            return "Iris paused this Run because a claim was Incorrect. Its next call is waiting."
        if pause_reason == "Steer pause":
            return "Iris paused this Run automatically. Its next call is waiting."
        if pause_reason:
            return f"Iris paused this Run ({pause_reason}). Its next call is waiting."
        return SUMMARY_PAUSED
    if state_word == "Stopped":
        if stopped_by_button:
            return SUMMARY_ESTOP
        return SUMMARY_STOPPED
    if state_word == "Finished":
        if verdict == "Correct":
            return SUMMARY_FINISHED
        return SUMMARY_FINISHED_UNVERIFIED
    if not claims:
        if verdict == "Correct":
            return SUMMARY_SO_FAR
        if verdict == "Incorrect":
            return SUMMARY_COULD_NOT
        return SUMMARY_NOTHING
    if verdict == "Correct":
        return SUMMARY_SO_FAR
    if verdict in ("Incorrect", "Unverified"):
        return SUMMARY_COULD_NOT
    return SUMMARY_WORKING


def _cost_meaning(amount) -> str:
    """The cost meaning line for one Run."""
    if amount is None:
        return "Iris could not work out a cost. It does not guess."
    if amount == 0:
        return "This Run stayed on this computer, so it cost nothing."
    return "Iris worked this out from what it saw."


def _how_got_it(row: dict, cost) -> str:
    """How Iris got one call's cost, in plain words."""
    if cost is None:
        return "Unverified. Iris could not work it out and does not guess."
    if _is_loopback(row.get("dest_host") or ""):
        return "Stayed on this computer, so nothing to pay."
    return "Worked out from the known price for this place."


def _state_of(request):
    """The live proxy state beside the panel, or None watching only."""
    return getattr(getattr(request, "app", None), "state", None) and getattr(request.app.state, "proxy_state", None)


def _selected_trace(request, selected: str = "") -> str:
    return selected or ""


def _collect_runs(show: str = "all", run: str = "", dest: str = "", verdict: str = "", blocked: str = ""):
    """Run summaries, newest first, with state, verdict, and cost."""
    try:
        summaries = api_module.list_traces(limit=None)["traces"]
    except Exception:
        return []
    runs = []
    for summary in summaries:
        trace_id = summary["trace_id"]
        try:
            rows, claims, lease = _rows_claims_and_lease_for(trace_id)
        except Exception:
            continue
        if not rows:
            continue
        if run and run not in trace_id:
            continue
        if dest and not any(dest in (row.get("dest_host") or "") for row in rows):
            continue
        if blocked and not any(row["outcome"] == "blocked" for row in rows):
            continue
        resolved = _resolve_demo_run(trace_id, rows, claims, lease_lock_path=lease)
        rows = resolved["rows"]
        state = resolved["state"]
        state_word = resolved["state_word"]
        run_verdict = resolved["verdict"]
        if verdict and verdict != run_verdict:
            continue
        call_rows = [row for row in rows if _is_call_row(row)]
        cost = summary.get("cost")
        started = rows[0].get("created_at", "")
        runs.append(
            {
                "trace_id": trace_id,
                "label": _run_label(trace_id, rows),
                "rows": rows,
                "claims": resolved["display_claims"],
                "call_rows": call_rows,
                "state": state,
                "state_word": state_word,
                "verdict": run_verdict,
                "cost": cost,
                "started": _started_word(started),
                "calls": len(call_rows),
                "stop_persisted": resolved["stop_persisted"],
                "stop_error": resolved["stop_error"],
                "interrupted": resolved["interrupted"],
            }
        )
    if show == "running":
        runs = [run for run in runs if run["state_word"] == "Running"]
    elif show == "problems":
        runs = [run for run in runs if run["verdict"] in ("Incorrect", "Unverified")]
    return runs


def _top_cost(runs) -> str:
    """The top bar cost: what priced Runs cost, samples left out."""
    total = 0.0
    for run in runs:
        if _is_sample(run["rows"]):
            continue
        if run["cost"] is not None:
            total += run["cost"]
    return f"${total:.2f}"


def _running_sentence(runs, state) -> str:
    """The top bar status sentence, kept current."""
    if state is not None and getattr(state, "_stopped", None):
        return "Emergency stop is on"
    if state is not None and not getattr(state, "watching", True):
        return "Watching is off"
    count = sum(1 for run in runs if run["state_word"] == "Running")
    if count == 1:
        return f"Watching · 1 Run running · Cost {_top_cost(runs)}"
    if count > 1:
        return f"Watching · {count} Runs running · Cost {_top_cost(runs)}"
    return f"Watching · No Runs running · Cost {_top_cost(runs)}"


def _alert_strip(runs, state, tier: str, selected: str, dismiss: str = "", estop_control: bool = True) -> str:
    """The alert strip: one strip at a time, hidden unless needed.

    estop_control False hides the "Turn off Emergency stop" form:
    the consumer app never registers /controls/emergency-stop, so the
    button would 404 there. The dev panel keeps it (its route exists)
    and the shell is the consumer way to lift the stop."""
    tierq = _tier_query(tier)
    if state is not None and getattr(state, "_stopped", None):
        if not estop_control:
            return '<div class="alert-red"><p>' + _esc(STRIP_ESTOP) + "</p></div>"
        return (
            '<div class="alert-red"><p>' + _esc(STRIP_ESTOP) + "</p>"
            '<form method="get" action="/controls/emergency-stop">'
            + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
            + '<button type="submit">Turn off Emergency stop…</button>'
            "</form></div>"
        )
    waiting = [run for run in runs if run["state"] in ("PAUSED", "REDIRECTED")]
    if waiting:
        prefix = waiting[0]["trace_id"][:8]
        return (
            '<div class="alert-amber"><p>' + _esc(STRIP_WAITING.format(prefix=prefix)) + "</p>"
            f'<p><a href="/runs/{_esc(waiting[0]["trace_id"])}{tierq}">'
            "Let it go on</a> "
            f'<a href="/{tierq}">Keep it stopped</a></p></div>'
        )
    if state is not None:
        try:
            blocked = state.recently_blocked(limit=20)
        except Exception:
            blocked = []
        blocked = [place for place in blocked if place != dismiss]
        try:
            limited = state.daily_limit is not None
        except Exception:
            limited = False
        if blocked and limited:
            place = blocked[0]
            return (
                '<div class="alert-amber"><p>' + _esc(STRIP_BLOCKED.format(place=place)) + "</p>"
                f'<form method="post" action="/settings/allow-place">'
                + _token_field()
                + f'<input type="hidden" name="dest" value="{_esc(place)}">'
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + f'<button type="submit">Allow {_esc(place)}</button>'
                "</form> "
                f'<form method="get" action="/"><input type="hidden" '
                f'name="dismiss" value="{_esc(place)}">'
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + '<button type="submit">Dismiss</button></form></div>'
            )
    return ""


def _status_tip(
    state: str,
    stop_persisted: bool = True,
    interrupted: bool = False,
    rows=None,
    verdict: str = "",
    pause_reason: str = "",
) -> str:
    """The Status cell tooltip in plain words."""
    if not stop_persisted:
        return "This Run stopped with an error, and the stop state could not be saved to the journal yet."
    if interrupted:
        return "This demo Run was interrupted because its owner exited before finishing."
    if state in ("FLOWING", "WARNED", "REDIRECTED"):
        return "The agent is working."
    if state in ("PAUSED", "VERIFY_OK"):
        reason = (pause_reason or "").strip()
        if not reason and rows:
            for row in reversed(list(rows)):
                if row.get("outcome") == "paused" and not (row.get("reason") or "").startswith("tunnel cut by"):
                    reason = (row.get("reason") or "").strip()
                    break
        if reason == "human pause":
            return "You paused this Run. Its next call is waiting."
        if verdict == "Incorrect":
            return "Iris paused this Run because a claim was Incorrect. Its next call is waiting."
        if reason == "Steer pause":
            return "Iris paused this Run automatically. Its next call is waiting."
        if reason:
            return f"Iris paused this Run ({reason}). Its next call is waiting."
        return "This Run is paused. Its next call is waiting."
    if state in ("STOPPED", "BLOCKED"):
        return "This Run can't make more calls."
    return "Where the Run is now."


def _claims_table(claims, expanded: bool) -> str:
    """What the agent said, the verdict, what Iris found."""
    head = "<table><thead><tr><th>The agent said</th><th>Verdict</th><th>What Iris found</th></tr></thead><tbody>"
    if not claims:
        return head + "</tbody></table><p>Iris has not checked any claims yet.</p>"
    rows = []
    for claim in claims:
        found_text = claim.get("found", "") or ""
        if claim.get("unsaved") and "not saved" not in found_text.lower():
            found_text = f"{found_text} (Not saved to the journal.)"
        cell = (
            "<tr>"
            f"<td>{_esc(claim.get('claim', ''))}</td>"
            f"<td>{_verdict_cell(claim.get('verdict', ''))}</td>"
            f"<td>{_esc(found_text)}</td>"
            "</tr>"
        )
        if expanded:
            took = claim.get("took_ms")
            took_word = f"{took:.0f} ms" if took is not None else "—"
            cell += (
                '<tr><td></td><td colspan="2" class="gray">'
                f"Looked at: {_esc(claim.get('looked_at', ''))}<br>"
                f"Found: {_esc(found_text)}<br>"
                f"Took: {took_word}</td></tr>"
            )
        rows.append(cell)
    return head + "".join(rows) + "</tbody></table>"


def _calls_table(call_rows) -> str:
    """One row per call, oldest first. Metadata only, never bodies."""
    head = (
        "<table><thead><tr>"
        '<th title="The order of the call in this Run.">#</th>'
        '<th title="When the call started.">Time</th>'
        '<th title="What sort of request it was, such as GET or POST. '
        'Encrypted calls say Tunnel.">Kind</th>'
        '<th title="Where the call went.">Place</th>'
        '<th title="Which page or action at that place. Empty for '
        'Tunnel calls.">Path</th>'
        '<th title="How much the agent sent.">Sent</th>'
        '<th title="How much came back.">Received</th>'
        '<th title="How long the call took.">Took</th>'
        '<th title="How the call ended.">Outcome</th>'
        "</tr></thead><tbody>"
    )
    rows = []
    for number, row in enumerate(call_rows, start=1):
        method = row.get("method") or ""
        if method == "CONNECT":
            kind, path = "Tunnel", "—"
        else:
            kind, path = (method or "—"), (row.get("endpoint") or "—")
        rows.append(
            "<tr>"
            f'<td class="num">{number}</td>'
            f"<td>{_esc(_started_word(row.get('created_at', '')))}</td>"
            f"<td>{_esc(kind)}</td>"
            f"<td>{_esc(row.get('dest_host') or '')}</td>"
            f"<td>{_esc(path)}</td>"
            f'<td class="num">{row.get("bytes_in") or 0}</td>'
            f'<td class="num">{row.get("bytes_out") or 0}</td>'
            f"<td>{row.get('latency_seconds') or 0}s</td>"
            f"<td>{_outcome_cell(row)}</td>"
            "</tr>"
        )
    table = head + "".join(rows) + "</tbody></table>"
    table += (
        '<p class="gray">Tunnel rows are encrypted calls. Iris '
        "passes them through without opening them. It sees where "
        "they go and how big they are, nothing more.</p>"
    )
    return table


def _why_block(claims, verdict: str, stopped: bool) -> str:
    """How Iris decided, one numbered list per claim."""
    if not claims:
        lines = ["<p>Iris has not checked any claims yet.</p>"]
        return "".join(lines)
    no_read_phrases = (
        "no read attempted",
        "only looks at this computer",
        "on another computer",
        "could not check",
        "no trace",
        "no approved done",
        "remote with no local proof",
        "no read profile",
        "refused",
    )
    parts = []
    for claim in claims:
        looked_at = (claim.get("looked_at") or "").strip()
        found = claim.get("found") or ""
        found_lower = found.lower()
        no_read = (
            claim.get("read_attempted") is False
            or looked_at.lower() in ("", "no read attempted", "that service")
            or (claim.get("verdict") == "Unverified" and any(phrase in found_lower for phrase in no_read_phrases))
        )
        if no_read:
            read_step = "No read attempted."
        elif looked_at.lower() == "local read-back":
            read_step = "Iris ran a local read-back check."
        else:
            read_step = f"Iris looked in {looked_at}."
        steps = [
            "The agent made a claim.",
            "Iris wrote the claim down before doing anything else.",
            read_step,
            f"{found or 'It could not tell.'}",
            f"Verdict: {claim.get('verdict', 'Unverified')}.",
        ]
        if stopped and claim.get("verdict") == "Incorrect":
            steps.append("Iris stopped the Run.")
        items = "".join(f"<li>{_esc(step)}</li>" for step in steps)
        parts.append(f"<p>How Iris decided: {_esc(claim.get('claim', ''))}</p><ol>{items}</ol>")
    parts.append(
        "<p>Why each call is on record: Iris writes each call "
        "down before it goes out. If Iris stops halfway, the "
        "journal still shows the call.</p>"
    )
    return "".join(parts)


def _cost_block(call_rows, amount) -> str:
    """The Cost tab: the amount, the meaning, one row per call."""
    head = (
        f"<p>Cost {_money(amount)}</p>"
        f"<p>{_esc(_cost_meaning(amount))}</p>"
        "<table><thead><tr><th>Call</th><th>Cost</th>"
        "<th>How Iris got it</th></tr></thead><tbody>"
    )
    rows = []
    for number, row in enumerate(call_rows, start=1):
        cost = api_module.attempt_cost(row)
        rows.append(f'<tr><td class="num">{number}</td><td>{_money(cost)}</td><td>{_esc(_how_got_it(row, cost))}</td></tr>')
    return head + "".join(rows) + "</tbody></table>"


def _length_word(rows) -> str:
    """How long the Run lasted: the journal span in plain words."""
    try:
        first = datetime.datetime.fromisoformat(str(rows[0]["created_at"]))
        last = datetime.datetime.fromisoformat(str(rows[-1]["created_at"]))
        seconds = max(0, int((last - first).total_seconds()))
    except (ValueError, TypeError, IndexError):
        return "—"
    if seconds < 60:
        return f"{seconds} s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60} min"


def _stopped_by_button(rows) -> bool:
    """True when the red button stopped this Run, not a claim."""
    return any(row.get("outcome") == "stopped" and "red button" in (row.get("reason") or "") for row in rows)


def _watch_only(request, tier: str = ""):
    """503 when no live proxy sits beside the panel."""
    tierq = _tier_query(tier)
    return HTMLResponse(
        "<html><body><p>Panel is watching only: start it beside "
        "a live proxy to change it.</p>"
        f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
        status_code=503,
    )


@consumer_router.post("/runs/{trace_id}/pause")
def pause_button(trace_id: str, request: Request, tier: str = "", token: str = Form("")):
    """The Pause button: calls the plain human-only function, nothing else.

    Dev only, loopback only. This is one of the control routes in the
    panel app, and the main API stays GET-only: no agent can reach it
    through the proxy, and nothing here is reachable off this machine.
    The tier rides the redirect back to the same tier.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    state = _state_of(request)
    if state is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to pause.</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=503,
        )
    seam_pause_run(state, trace_id, reason="human pause")
    return RedirectResponse(_local_target("/runs/" + trace_id + tierq), status_code=303)


@consumer_router.post("/runs/{trace_id}/verify")
def verify_button(trace_id: str, request: Request, read_back: str = Form(""), tier: str = "", token: str = Form("")):
    """The Verify button: stamps the gate, nothing else.

    Dev only, loopback only. Same shape as the Pause button: the panel
    app holds the live proxy state, and the route calls the seam on
    it. A refused Verify changes nothing and says so on its own page.
    The tier rides the redirect back to the same tier.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    state = _state_of(request)
    if state is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to verify.</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=503,
        )
    if devpanel_verify(state, trace_id, read_back=read_back):
        return RedirectResponse(_local_target("/runs/" + trace_id + tierq), status_code=303)
    return HTMLResponse(
        "<html><body><p>That Verify was refused. The Run must be "
        "paused or redirected, and the read-back must say what was "
        "checked.</p>"
        f'<p><a href="/runs/{_esc(trace_id)}{tierq}">Back to run</a></p>'
        "</body></html>",
        status_code=400,
    )


@consumer_router.post("/runs/{trace_id}/redirect")
def redirect_button(trace_id: str, request: Request, new_dest: str = Form(""), tier: str = "", token: str = Form("")):
    """Send this Run somewhere else: the plain human-only setter.

    Dev only, loopback only. Same shape as the Pause button: the panel
    app holds the live proxy state, and the route calls the setter on
    it. A refused destination changes nothing and says so on its own
    page. The tier rides the redirect back to the same tier.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    state = _state_of(request)
    if state is None:
        return HTMLResponse(
            "<html><body><p>Panel is watching only: start it beside "
            "a live proxy to send it somewhere else.</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=503,
        )
    if state.redirect_run(trace_id, new_dest):
        return RedirectResponse(_local_target("/runs/" + trace_id + tierq), status_code=303)
    return HTMLResponse(
        "<html><body><p>That destination was refused. Use a destination "
        "Iris already allows.</p>"
        f'<p><a href="/runs/{_esc(trace_id)}{tierq}">Back to run</a></p>'
        "</body></html>",
        status_code=400,
    )


@consumer_router.post("/settings/allow-place")
def allow_place_button(request: Request, dest: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Allow one place in one click. No typing, no confirmation."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    state.allow_place(dest or "")
    # No /limits page in the consumer app: land back on the runs list.
    return RedirectResponse(_local_target("/" + _tier_query(tier)), status_code=303)


@consumer_router.post("/settings/unallow-place")
def unallow_place_button(request: Request, dest: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Stop allowing one place. The Undo behind the strip button."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    state.unallow_place(dest or "")
    # No /limits page in the consumer app: land back on the runs list.
    return RedirectResponse(_local_target("/" + _tier_query(tier)), status_code=303)


@consumer_router.post("/runs/send")
def send_run_button(
    request: Request, trace_id: str = Form(""), new_dest: str = Form(""), tier: str = Form(""), token: str = Form("")
):
    """Send a Run somewhere else: pick, then confirm, then send."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    prefix = (trace_id or "")[:8]
    return HTMLResponse(
        "<html><body>"
        f"<p>From now on, Run {_esc(prefix)}'s calls go to "
        f"{_esc(new_dest)} instead. Do this?</p>"
        f'<form method="post" action="/runs/{_esc(trace_id)}/redirect{tierq}">'
        + _token_field()
        + f'<input type="hidden" name="new_dest" value="{_esc(new_dest)}">'
        + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
        + '<button type="submit">Send them there</button></form>'
        f'<p><a href="/runs/{_esc(trace_id)}{tierq}">Cancel</a></p>'
        "</body></html>"
    )


def _tier_gone(tier: str = ""):
    """404 for the developer tier: the consumer app never serves it."""
    if tier == "developer":
        return _gone()
    return None


def _frame(
    title: str,
    tier: str,
    tab: str,
    top_status: str,
    alert: str,
    body: str,
    selected: str = "",
    live: bool = False,
    sig: str = "",
) -> str:
    """The consumer page frame: the body, no top bar, no tabs."""
    sig = sig or hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    live_flag = "1" if live else "0"
    script = (
        "<script>"
        "function bindCopy(){"
        "document.querySelectorAll('button.copy').forEach(function(btn){"
        "if(btn.getAttribute('data-bound')==='1'){return;}"
        "btn.setAttribute('data-bound','1');"
        "btn.addEventListener('click',function(){"
        "var text=btn.getAttribute('data-copy')||'';"
        "if(navigator.clipboard){navigator.clipboard.writeText(text);}"
        "var old=btn.textContent;btn.textContent='Copied';"
        "setTimeout(function(){btn.textContent=old;},2000);});});}"
        "bindCopy();"
        "(function(){"
        "var isIndex=(window.location.pathname==='/'||window.location.pathname==='');"
        "var timer=null;"
        "var stopped=false;"
        "var seq=0;"
        "function shouldPoll(){return !stopped&&(isIndex||document.body.getAttribute('data-live')==='1');}"
        "function pollDelay(){return document.body.getAttribute('data-live')==='1'?400:800;}"
        "function stopPoll(){stopped=true;if(timer!==null){clearTimeout(timer);timer=null;}}"
        "function schedule(){"
        "if(!shouldPoll()){stopPoll();return;}"
        "if(timer!==null){clearTimeout(timer);}"
        "timer=setTimeout(tick,pollDelay());}"
        "function tick(){"
        "timer=null;"
        "if(!shouldPoll()){stopPoll();return;}"
        "var mySeq=++seq;"
        "fetch(window.location.href,{cache:'no-store'})"
        ".then(function(r){return r.ok?r.text():null;})"
        ".then(function(h){"
        "if(stopped||mySeq!==seq){return;}"
        "if(!h){schedule();return;}"
        "var doc=new DOMParser().parseFromString(h,'text/html');"
        "if(!doc||!doc.body){schedule();return;}"
        "var nextSig=doc.body.getAttribute('data-sig')||'';"
        "var nextLive=doc.body.getAttribute('data-live')||'0';"
        "var curSig=document.body.getAttribute('data-sig')||'';"
        "var curLive=document.body.getAttribute('data-live')||'0';"
        "if(nextSig!==curSig||nextLive!==curLive){"
        "document.body.innerHTML=doc.body.innerHTML;"
        "document.body.setAttribute('data-sig',nextSig);"
        "document.body.setAttribute('data-live',nextLive);"
        "bindCopy();}"
        "if(!isIndex&&nextLive!=='1'){stopPoll();}else{schedule();}"
        "}).catch(function(){"
        "if(!stopped&&mySeq===seq){schedule();}"
        "});}"
        "if(shouldPoll()){schedule();}"
        "})();"
        "</script>"
    )
    return (
        "<html><head><title>Iris</title>"
        + _STYLE
        + f'</head><body data-live="{live_flag}" data-sig="{_esc(sig)}">'
        + body
        + script
        + "</body></html>"
    )


def _runs_list(runs, tier: str, show: str) -> str:
    """The Run list: one row per Run, newest first."""
    simple = _is_simple(tier)
    advanced = tier == "advanced"
    tierq = _tier_query(tier)
    filter_query = f"?tier={_esc(tier)}&" if tier else "?"
    head = "<h2>Runs</h2>"
    head += (
        "<p>Show: "
        f'<a href="{filter_query}show=all">All</a> '
        f'<a href="{filter_query}show=running">Running</a> '
        f'<a href="{filter_query}show=problems" title="Runs where a claim '
        'is Incorrect or Unverified.">Problems</a></p>'
    )
    if not runs:
        empty = "<p>No Runs yet.</p>"
        empty += (
            "<p>To try Iris now: "
            '<form method="post" action="/tools/run-demo">'
            + _token_field()
            + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
            + '<button type="submit">Run the demo</button></form></p>'
            "<p>To watch your own agent, give it this address: "
            f"<code>http://127.0.0.1:{SPOT}</code> "
            '<button type="button" class="copy" '
            f'data-copy="http://127.0.0.1:{SPOT}">Copy</button></p>'
            "<p>Paste it where your agent asks for the address of "
            "its AI service.</p>"
        )
        return head + empty
    unpersisted = [r for r in runs if not r.get("stop_persisted", True)]
    if unpersisted:
        banner_parts = []
        for r in unpersisted:
            err = r.get("stop_error") or "journal is not writable"
            banner_parts.append(
                f"Iris could not save the Stopped state for {_esc(r['label'])} to the journal ({_esc(err)}); "
                "it will be reconciled once the journal is writable."
            )
        head += '<div class="alert-red"><p>' + " ".join(banner_parts) + "</p></div>"
    rows = []
    for run in runs:
        tid = run["trace_id"]
        tip = _status_tip(
            run["state"],
            stop_persisted=run.get("stop_persisted", True),
            interrupted=run.get("interrupted", False),
            rows=run.get("rows"),
            verdict=run.get("verdict", ""),
        )
        if simple:
            rows.append(
                "<tr>"
                f'<td><a href="/runs/{_esc(tid)}{tierq}" '
                f'title="{_esc(RUN_TOOLTIP)}">{_esc(run["label"])}</a></td>'
                f"<td>{_esc(run['started'])}</td>"
                f'<td><span title="{_esc(tip)}">'
                f"{_esc(run['state_word'])}</span></td>"
                f"<td>{_verdict_cell(run['verdict'])}</td>"
                f"<td>{_money(run['cost'])}</td>"
                "</tr>"
            )
        elif advanced:
            rows.append(
                "<tr>"
                f'<td><a href="/runs/{_esc(tid)}{tierq}" '
                f'title="{_esc(RUN_TOOLTIP)}">'
                f"{_esc(run['label'])}</a></td>"
                f"<td>{_esc(run['started'])}</td>"
                f'<td><span title="{_esc(tip)}">'
                f"{_esc(run['state_word'])}</span></td>"
                f"<td>{_verdict_cell(run['verdict'])}</td>"
                f'<td class="num" title="{_esc(CALLS_TOOLTIP)}">'
                f"{run['calls']}</td>"
                f'<td title="{_esc(WENT_TO_TOOLTIP)}">'
                f"{_went_to_cell(run['call_rows'])}</td>"
                f"<td>{_money(run['cost'])}</td>"
                "</tr>"
            )
        else:
            rows.append(
                "<tr>"
                f'<td><a href="/runs/{_esc(tid)}{tierq}" '
                f'title="{_esc(RUN_TOOLTIP)}">'
                f"{_esc(run['label'])}</a></td>"
                f'<td><span title="{_esc(tip)}">'
                f"{_esc(run['state_word'])}</span></td>"
                f"<td>{_verdict_cell(run['verdict'])}</td>"
                f'<td class="num" title="{_esc(CALLS_TOOLTIP)}">'
                f"{run['calls']}</td>"
                f"<td>{_money(run['cost'])}</td>"
                "</tr>"
            )
    if simple:
        head_row = (
            "<tr>"
            f'<th title="{_esc(RUN_TOOLTIP)}">Run</th>'
            f'<th title="{_esc(STARTED_TOOLTIP)}">Started</th>'
            f'<th title="{_esc(STATUS_TOOLTIP)}">Status</th>'
            f'<th title="{_esc(VERDICT_TOOLTIP)}">Verdict</th>'
            f'<th title="{_esc(COST_TOOLTIP)}">Cost</th>'
            "</tr>"
        )
    elif advanced:
        head_row = (
            "<tr>"
            f'<th title="{_esc(RUN_TOOLTIP)}">Run</th>'
            f'<th title="{_esc(STARTED_TOOLTIP)}">Started</th>'
            f'<th title="{_esc(STATUS_TOOLTIP)}">Status</th>'
            f'<th title="{_esc(VERDICT_TOOLTIP)}">Verdict</th>'
            f'<th title="{_esc(CALLS_TOOLTIP)}">Calls</th>'
            f'<th title="{_esc(WENT_TO_TOOLTIP)}">Went to</th>'
            f'<th title="{_esc(COST_TOOLTIP)}">Cost</th>'
            "</tr>"
        )
    else:
        head_row = (
            "<tr>"
            f'<th title="{_esc(RUN_TOOLTIP)}">Run</th>'
            f'<th title="{_esc(STATUS_TOOLTIP)}">Status</th>'
            f'<th title="{_esc(VERDICT_TOOLTIP)}">Verdict</th>'
            f'<th title="{_esc(CALLS_TOOLTIP)}">Calls</th>'
            f'<th title="{_esc(COST_TOOLTIP)}">Cost</th>'
            "</tr>"
        )
    return head + "<table><thead>" + head_row + "</thead><tbody>" + "".join(rows) + "</tbody></table>"


def _render_run_detail(trace_id: str, tier: str, state, request) -> tuple[str, str, list]:
    """Build the Run detail body HTML, its status word, and snapshot claims."""
    try:
        rows, claims, lease = _rows_claims_and_lease_for(trace_id)
    except Exception:
        rows, claims, lease = [], [], None
    if not rows:
        tierq = _tier_query(tier)
        return f'<p>No such Run.</p><p><a href="/{tierq}">Back to runs</a></p>', "", []
    resolved = _resolve_demo_run(trace_id, rows, claims, lease_lock_path=lease, state=state)
    rows = resolved["rows"]
    display_claims = resolved["display_claims"]
    call_rows = [row for row in rows if _is_call_row(row)]
    verdict = resolved["verdict"]
    state_word = resolved["state_word"]
    checked_count = resolved["checked_count"]
    saved_count = resolved["saved_count"]
    failed_reason = resolved["failed_reason"]
    stop_persisted = resolved["stop_persisted"]
    stop_error = resolved["stop_error"]
    interrupted = resolved["interrupted"]
    completed = resolved["completed"]
    label = _run_label(trace_id, rows)
    alert_msg: str | None = None
    if interrupted:
        summary = f"The demo was interrupted before finishing. Only {saved_count} of 3 claims were saved."
        alert_msg = (
            f"This demo Run was interrupted: its owner exited before finishing. Only {saved_count} of 3 claims were saved."
        )
    elif failed_reason:
        if checked_count != saved_count:
            lost = checked_count - saved_count
            row_word = "row" if lost == 1 else "rows"
            summary = (
                f"The demo stopped with an error while saving a claim. "
                f"{checked_count} of 3 claims were checked; {saved_count} of 3 claims were saved "
                f"({lost} claim {row_word} could not be saved to the journal)."
            )
            alert_msg = (
                f"The demo stopped before finishing: {failed_reason}. "
                f"{checked_count} of 3 claims were checked; {saved_count} of 3 claims were saved. "
                "The unsaved claim outcome is shown below from Verify."
            )
        else:
            summary = f"The demo did not finish because of an error. Only {checked_count} of 3 claims were checked."
            alert_msg = f"The demo stopped before finishing: {failed_reason}. Only {checked_count} of 3 claims were checked."
        if not stop_persisted:
            summary += " The Stopped state could not be saved to the journal yet."
            alert_msg += (
                f" Iris could not save the Stopped state to the journal ({stop_error}); "
                "it will be reconciled once the journal is writable."
            )
    else:
        summary = _summary_for(state_word, verdict, display_claims, _stopped_by_button(rows))
    tierq = _tier_query(tier)
    try:
        summary_cost = api_module.summarize_costs(rows)["cost"]
    except Exception:
        summary_cost = None
    parts = [f"<h2>{_esc(label)}</h2>", f"<p>{_esc(state_word)}</p>"]
    parts.append(f"<p>Started {_esc(_started_word(rows[0].get('created_at', '')))}</p>")
    parts.append(f"<p>{_esc(summary)}</p>")
    if alert_msg:
        parts.append('<div class="alert-red"><p>' + _esc(alert_msg) + "</p></div>")
    simple = _is_simple(tier)
    if simple:
        parts.append("<h3>What the agent said</h3>")
        parts.append(_claims_table(display_claims, expanded=False))
    else:
        parts.append("<h3>Claims</h3>")
        parts.append(_claims_table(display_claims, expanded=False))
        parts.append("<h3>Calls</h3>")
        parts.append("<p>Where the calls went. " + _went_to(call_rows) + "</p>")
        parts.append(_calls_table(call_rows))
        parts.append("<h3>Why</h3>")
        parts.append(_why_block(display_claims, verdict, stopped=(resolved["state"] == "STOPPED")))
        if any(row.get("outcome") == "allowed" and row.get("status") == "unknown" for row in call_rows):
            parts.append("<p>This call went out and no answer came back. Check the result before trying it again.</p>")
        parts.append("<h3>Cost</h3>")
        parts.append(_cost_block(call_rows, summary_cost))
    if state is not None and state.daily_limit is not None:
        unpriced = []
        for row in call_rows:
            if row.get("outcome") == "blocked" and (row.get("reason") or "").startswith("unpriceable"):
                dest = row.get("dest_host") or ""
                if dest and dest not in unpriced:
                    unpriced.append(dest)
        for place in unpriced:
            if state.is_allowed_place(place):
                continue
            parts.append(
                "<p>" + _esc(STRIP_BLOCKED.format(place=place)) + "</p>"
                '<form method="post" action="/settings/allow-place">'
                + _token_field()
                + f'<input type="hidden" name="dest" value="{_esc(place)}">'
                + (f'<input type="hidden" name="tier" value="{_esc(tier)}">' if tier else "")
                + f'<button type="submit">Allow {_esc(place)}</button>'
                "</form>"
            )
    if _is_demo(rows) and completed:
        parts.append(
            "<p>That was the demo. It never left this computer. To watch "
            "your own agent, give it this address: "
            f"<code>http://127.0.0.1:{SPOT}</code> "
            '<button type="button" class="copy" '
            f'data-copy="http://127.0.0.1:{SPOT}">Copy</button></p>'
            "<p>Paste it where your agent asks for the address of its "
            "AI service.</p>"
        )
    parts.append("<p>To check or pause this Run, use the buttons at the top.</p>")
    parts.append(f'<p><a href="/{tierq}">Back to runs</a></p>')
    return "".join(parts), state_word, display_claims


def _build_run_detail(trace_id: str, tier: str, state, request) -> tuple[str, str]:
    """Build the Run detail body HTML and its status word."""
    body, state_word, _claims = _render_run_detail(trace_id, tier, state, request)
    return body, state_word


def _run_detail_body(trace_id: str, tier: str, state, request) -> str:
    """The Run detail: header, summary, claim list, and maybe tabs."""
    body, _state_word = _build_run_detail(trace_id, tier, state, request)
    return body


@consumer_router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    run: str = "",
    dest: str = "",
    verdict: str = "",
    blocked: str = "",
    show: str = "all",
    tier: str = "",
    dismiss: str = "",
):
    """The Runs tab. GET only: looking changes nothing."""
    refused = _refused_request(request)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    from appmode import demo as demo_module

    was_running = demo_module.demo_running()
    clean = show if show in ("all", "running", "problems") else "all"
    all_runs = _collect_runs(show=clean, run=run, dest=dest, verdict=verdict, blocked=blocked)
    runs = all_runs[:100]
    state = _state_of(request)
    top = _running_sentence(all_runs, state)
    alert = _alert_strip(all_runs, state, tier, selected="", dismiss=dismiss, estop_control=False)
    body = _runs_list(runs, tier, clean)
    if len(all_runs) > len(runs):
        body += f'<p class="gray">Showing the newest {len(runs)} of {len(all_runs)} Runs.</p>'
    last_err = demo_module.last_demo_error()
    if not all_runs and last_err:
        body = f'<div class="alert-red"><p>Iris could not run the demo: {_esc(last_err)}</p></div>' + body
    live = was_running or demo_module.demo_running() or any(r["state_word"] == "Running" for r in all_runs)
    return _frame("Runs", tier, "runs", top, alert, body, live=live)


@consumer_router.get("/runs/{trace_id}", response_class=HTMLResponse)
def run_detail(trace_id: str, tier: str = "", request=None):
    """One Run: the claim list, the calls, why, and cost.

    Simple shows the claim list only. Anything else shows all four
    sections. No tier means show everything.
    """
    if request is not None:
        refused = _refused_request(request)
        if refused is not None:
            return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    from appmode import demo as demo_module

    was_running = demo_module.demo_running()
    state = _state_of(request) if request is not None else None
    body, state_word, claims = _render_run_detail(trace_id, tier, state, request)
    if body.startswith("<p>No such Run.</p>"):
        return HTMLResponse("<html><body>" + body + "</body></html>", status_code=404)
    has_incorrect = any(claim.get("verdict") == "Incorrect" for claim in claims)
    is_stopped = state_word.startswith("Stopped")
    live = was_running or state_word == "Running" or (has_incorrect and not is_stopped) or demo_module.demo_running()
    return _frame("Run", tier, "runs", "", "", body, selected=trace_id, live=live)


@consumer_router.post("/tools/run-demo")
def run_demo_button(request: Request, tier: str = Form(""), token: str = Form("")):
    """Start the demo agent. It runs on this computer. Costs $0.00.

    The empty state's Run the demo button posts here. It is not a
    safety control, so it is allowed in the consumer web view; the
    Host and per-launch token checks still apply, like every post.
    A demo already running, or a notebook folder Iris cannot make,
    is refused in plain words on its own page, never with silence.
    The demo itself runs on a thread through the same Verify
    read-back a manual Verify uses.
    """
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    tierq = _tier_query(tier)
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    from appmode import demo as demo_module

    folder = os.path.dirname(os.path.abspath(api_module.DB_PATH))
    notebook = os.path.join(folder or ".", "demo-notebook.json")
    try:
        demo_module.start_demo_async(state, notebook, interval_seconds=2.0)
    except demo_module.AlreadyRunning:
        return HTMLResponse(
            "<html><body><p>The demo is already running. Wait for it to finish, then look at its Run.</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=409,
        )
    except (demo_module.DemoStartError, OSError, sqlite3.Error) as exc:
        return HTMLResponse(
            f"<html><body><p>Iris could not start the demo: {_esc(exc)}</p>"
            f'<p><a href="/{tierq}">Back to runs</a></p></body></html>',
            status_code=500,
        )
    return RedirectResponse(_local_target("/" + _tier_query(tier)), status_code=303)


@consumer_router.post("/tools/watching")
def watching_button(request: Request, on: str = Form(""), tier: str = Form(""), token: str = Form("")):
    """Turn watching off or on. One click, no confirmation."""
    refused = _refused_request(request, token)
    if refused is not None:
        return refused
    gone = _tier_gone(tier)
    if gone is not None:
        return gone
    state = _state_of(request)
    if state is None:
        return _watch_only(request, tier)
    state.set_watching(on == "on")
    return RedirectResponse(_local_target("/" + _tier_query(tier)), status_code=303)


app = FastAPI(title="Iris dashboard (consumer)", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(consumer_router)
