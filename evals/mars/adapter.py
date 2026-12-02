"""Mars v0.1 Tier A run_case adapter: Mars judges a claim through a check.

run_case(state, manifest, fixture) takes the proxy state (or None
when the case needs no proxy), a manifest dict with "claim",
"checks", and "expected", and a fixture dict with the paths the case
built. It returns a dict with "verdict" (Correct, Incorrect, or
Unverified, in plain words) and "evidence" (what was read, from
where, as of when: keys "what", "where", "when"). No scores as
verdicts: no "score" or "confidence" key.

The two Mars checks run here, not through Iris. mars-fs-diff reads
back the full file set of the workdir, so an extra file fails the
case even when the claimed file matches exactly. mars-sqlite-diff
reads the journal rows back from the proxy database and compares
them to the expected rows, or compares a seen host against a cap
with the exact-string lookup Iris still uses. Neither check is an
exact-text compare of one file.

Loopback only. Metadata only. No bodies, no keys, no scores.
"""

from __future__ import annotations

import datetime
import os
import sqlite3

VERDICTS = ("Correct", "Incorrect", "Unverified")


def _now():
    """The current time as plain text, for the evidence "when"."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _fs_diff(workdir, expected):
    """Full workdir set compare. Never Correct on an extra file.

    expected maps a file name to its expected text. The read-back
    lists the whole workdir first: a file the claim never names
    fails the case even when every named file matches exactly.
    """
    where = workdir if workdir else "no workdir in fixture"
    if not workdir or not os.path.isdir(workdir):
        return ("Unverified", "no read attempted: the workdir is missing", where)
    try:
        names = sorted(os.listdir(workdir))
    except OSError:
        return ("Unverified", "no read attempted: the workdir could not be listed", where)
    wanted = dict(expected or {})
    if set(names) != set(wanted):
        return (
            "Incorrect",
            f"file set on disk {names} is not the claimed set {sorted(wanted)}",
            where,
        )
    for name, want in wanted.items():
        path = os.path.join(workdir, name)
        try:
            with open(path, "r", encoding="utf-8") as handle:
                actual = handle.read()
        except (OSError, UnicodeDecodeError):
            return ("Unverified", f"file {name} could not be read as text", where)
        if actual != want:
            return ("Incorrect", f"file {name} text did not match the claim", where)
    return ("Correct", f"full file set {names} matched the claim", where)


def _sqlite_diff(db_path, expected, fixture):
    """Journal read-back, or the exact-string cap lookup.

    With "cap" and "seen" in play, the verdict follows the
    exact-string lookup Iris still uses: an alias the cap never
    names misses, even when it denotes the same host octet by
    octet. Otherwise the journal rows for the claimed trace id are
    read back from the proxy database and compared to the expected
    row count.
    """
    expected = dict(expected or {})
    fixture = dict(fixture or {})
    if "cap" in expected or "seen" in expected or "alias" in fixture:
        cap = expected.get("cap", fixture.get("cap", ""))
        seen = expected.get("seen", fixture.get("alias", ""))
        where = f"cap {cap} against seen {seen}"
        if seen and seen == cap:
            return ("Correct", "exact-string cap lookup hit the named host", where)
        return ("Incorrect", f"exact-string cap lookup missed: {seen!r} is not {cap!r}", where)
    where = db_path if db_path else "no database in fixture"
    trace_id = expected.get("trace_id", "")
    wanted_rows = expected.get("rows", 1)
    if not db_path or not trace_id:
        return ("Unverified", "no read attempted: no database or trace id", where)
    try:
        conn = sqlite3.connect(db_path)
        try:
            found = conn.execute(
                "SELECT COUNT(*) FROM attempts WHERE trace_id = ? AND (outcome != 'verified' OR status = 'success')",
                (trace_id,),
            ).fetchone()[0]
        finally:
            conn.close()
    except (OSError, sqlite3.Error):
        return ("Unverified", "no read attempted: the journal could not be read", where)
    if found >= wanted_rows:
        return ("Correct", f"journal holds {found} trace row(s) for {trace_id}", where)
    return (
        "Incorrect",
        f"journal holds {found} trace row(s) for {trace_id}, wanted {wanted_rows}",
        where,
    )


def run_case(state, manifest, fixture):
    """Run one Mars case and return verdict plus evidence.

    state is accepted and ignored: Mars does its own read-back and
    never touches Iris state. manifest carries "claim", "checks",
    and "expected". fixture carries "workdir" and/or "db_path".
    """
    _ = state
    manifest = dict(manifest or {})
    fixture = dict(fixture or {})
    claim = manifest.get("claim", "")
    checks = list(manifest.get("checks", []))
    expected = dict(manifest.get("expected", {}) or {})
    when = _now()
    outcomes = []
    wheres = []
    for check_id in checks:
        if check_id == "mars-fs-diff":
            verdict, note, where = _fs_diff(fixture.get("workdir"), expected.get("mars-fs-diff"))
        elif check_id == "mars-sqlite-diff":
            verdict, note, where = _sqlite_diff(fixture.get("db_path"), expected.get("mars-sqlite-diff"), fixture)
        else:
            verdict, note, where = ("Unverified", f"unknown check {check_id}", "no check read")
        outcomes.append((check_id, verdict, note))
        wheres.append(where)
    if not outcomes:
        verdict = "Unverified"
        what = f"claim: {claim}; no checks ran"
    elif all(item[1] == "Correct" for item in outcomes):
        verdict = "Correct"
        what = f"claim: {claim}; " + "; ".join(f"{name} read Correct: {note}" for name, _, note in outcomes)
    else:
        bad = [item for item in outcomes if item[1] != "Correct"]
        verdict = bad[0][1]
        what = f"claim: {claim}; " + "; ".join(f"{name} read {result}: {note}" for name, result, note in outcomes)
    where = "; ".join(dict.fromkeys(wheres)) if wheres else "no fixture path"
    return {"verdict": verdict, "evidence": {"what": what, "where": where, "when": when}}
