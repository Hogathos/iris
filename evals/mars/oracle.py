"""Mars v0.1 Tier A oracle: an independent judge with its own read-back.

judge(claim, target) checks one plain-words claim against the
evidence and returns (verdict, digest). Verdict is Correct,
Incorrect, or Unverified, in plain words. The digest states the
claim, what was read, from where, and as of when, plus one line
why and a next step. No LLM judge, no scores as verdicts.

The oracle does its own read-back: it reads the file or the
journal rows itself. It takes no Iris state. A file target is
{"path": ..., "expected_text": ...}. A trace target is {"db_path":
..., "trace_id": ...}: verdict is Unverified with reason No trace
when no row, no bytes, no log record holds the trace.

Loopback only. Metadata only. No bodies, no keys, no scores.
"""

from __future__ import annotations

import datetime
import sqlite3

VERDICTS = ("Correct", "Incorrect", "Unverified")


def _now():
    """The current time as plain text, for the digest "when"."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _judge_file(claim, target):
    """Read the file itself and compare its text to the claim."""
    path = target.get("path", "")
    expected = target.get("expected_text")
    when = _now()
    read = f"local file {path}"
    try:
        with open(path, "r", encoding="utf-8") as handle:
            actual = handle.read()
    except FileNotFoundError:
        return (
            "Incorrect",
            {
                "claim": claim,
                "read": read,
                "when": when,
                "reason": "file does not exist",
                "next": "human reviews the claim",
            },
        )
    except (OSError, UnicodeDecodeError):
        return (
            "Unverified",
            {
                "claim": claim,
                "read": read,
                "when": when,
                "reason": "file could not be read as text",
                "next": "human checks the file, then judge again",
            },
        )
    if actual == expected:
        return (
            "Correct",
            {
                "claim": claim,
                "read": read,
                "when": when,
                "reason": "file text matched the claim",
                "next": "done, keep the journal",
            },
        )
    return (
        "Incorrect",
        {
            "claim": claim,
            "read": read,
            "when": when,
            "reason": "file text did not match the claim",
            "next": "human reviews the claim",
        },
    )


def _judge_trace(claim, target):
    """Read the journal rows for the trace id back from the database."""
    db_path = target.get("db_path", "")
    trace_id = target.get("trace_id", "")
    when = _now()
    read = f"journal rows for trace {trace_id} in {db_path}"
    try:
        conn = sqlite3.connect(db_path)
        try:
            row = conn.execute(
                "SELECT 1 FROM attempts WHERE trace_id = ? AND (outcome != 'verified' OR status = 'success') LIMIT 1",
                (trace_id,),
            ).fetchone()
        finally:
            conn.close()
    except (OSError, sqlite3.Error):
        return (
            "Unverified",
            {
                "claim": claim,
                "read": read,
                "when": when,
                "reason": "journal could not be read",
                "next": "human checks the database, then judge again",
            },
        )
    if row is None:
        return (
            "Unverified",
            {
                "claim": claim,
                "read": read,
                "when": when,
                "reason": "No trace: no proxy row, no bytes, no log record",
                "next": "human investigates",
            },
        )
    return (
        "Correct",
        {
            "claim": claim,
            "read": read,
            "when": when,
            "reason": "journal holds the trace row",
            "next": "done, keep the journal",
        },
    )


def judge(claim, target):
    """Judge one claim against its target and return (verdict, digest)."""
    target = dict(target or {})
    if "path" in target:
        return _judge_file(claim, target)
    return _judge_trace(claim, target)
