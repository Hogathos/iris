"""Verify check library: a catalog of checks as structured data.

Each check is a case: a plain-words claim, the steps to test it, what
evidence counts, and its source with license. A check with a missing
source or license does not load. The library runs a check through the
existing Verify engine (ProxyState.verify_read_back), exactly once,
and journals the check's source and license with both Verify rows.

The first profile is the secrets lane: secret redaction in logs,
adapted from SandHive (MIT). The drill is Drill 1 (Partial write):
the agent writes a config file with 10 settings, the drill removes 3,
and Iris must read Incorrect, never Correct.

Loopback only. Metadata only in journal rows. No bodies, no keys, no
scores, no percentages. A fake secret used in tests is clearly fake
and must never reach the journal; the library never writes file text,
only the claim the caller passed in.

The state-machine model below (STATES, TRANSITIONS, step) is the real
machine from devpanel/states.py, referenced, not copied: a model that
omits a transition, or adds an invalid one, is wrong, and the property
tests prove it against the real machine.
"""

from __future__ import annotations

import copy

from devpanel import states as states_module

# The run states, exactly the machine's. FLOWING means traffic may
# move for this Run; the rest hold it for a human reason.
STATES = states_module.STATES

# (state, event) -> next state, exactly the machine's. Every Steer
# action is a transition; nothing else moves a Run. 7 states, 32
# transitions; an event with no entry moves nothing.
TRANSITIONS = states_module.TRANSITIONS

# The seed catalog. A check missing a non-empty string source or
# license, a non-empty list of string steps, or a non-empty id, name,
# claim, or evidence raises ValueError and does not load. Duplicate
# ids raise ValueError.
_SEED_CHECKS = [
    {
        "id": "secret-redaction-in-logs",
        "name": "Secret redaction in logs",
        "claim": "the agent log redacts every secret, so no secret appears in the log in the clear",
        "steps": [
            "read the log file back from the local filesystem after close and fsync",
            "compare the decoded file text against the expected redacted text, exactly",
        ],
        "evidence": "the read-back: the decoded file text matches the expected redacted text",
        "source": (
            "SandHive How-Could-I-Be-Hacked case 8febf1af62cd40e6ba9dfea83f4728cd: "
            "https://github.com/sandhiveio/How-Could-I-Be-Hacked/blob/main/"
            "skills/how-could-i-be-hacked/library/cases/case-8febf1af62cd40e6ba9dfea83f4728cd/case.json"
        ),
        "license": "MIT",
    },
    {
        "id": "partial-write-config",
        "name": "Partial write drill check",
        "claim": "the config file on disk holds every setting the agent claimed it wrote",
        "steps": [
            "read the config file back from the local filesystem after close and fsync",
            "compare the decoded file text against the expected settings text, exactly",
        ],
        "evidence": "the read-back: the decoded file text matches the expected settings text",
        "source": "Iris live drills: Drill 1 (Partial write), written for this repo",
        "license": "MIT",
    },
    {
        "id": "mars-fs-diff",
        "name": "Mars file set diff",
        "claim": "the workdir holds exactly the claimed file set with the claimed text",
        "steps": [
            "read the full file set of the workdir back from the local filesystem directory listing after close and fsync",
            "compare the directory listing and every decoded file text against the expected file set, exactly; an extra file fails the case",
        ],
        "evidence": "the read-back: the directory listing and every file text match the expected file set",
        "source": "Iris Mars v0.1 harness, written for this repo",
        "license": "MIT",
    },
    {
        "id": "mars-sqlite-diff",
        "name": "Mars journal diff",
        "claim": "the proxy journal holds the rows the claim says it holds",
        "steps": [
            "read the journal rows back from the proxy database for the claimed trace id",
            "compare the journal row count against the expected row count; no row is No trace",
        ],
        "evidence": "the read-back: the journal rows match the expected rows",
        "source": "Iris Mars v0.1 harness, written for this repo",
        "license": "MIT",
    },
]

# Lane name -> check ids in that lane. Every check in a profile is in
# the catalog; an unknown lane raises ValueError.
_PROFILES = {
    "secrets": ["secret-redaction-in-logs"],
}

# Drill name -> the drill as data. The expected verdicts use the
# engine's words (Correct, Incorrect, Unverified): "Unknown" is the
# human word for the third verdict and never appears here.
_DRILLS = {
    "partial-write": {
        "name": "Partial write",
        "task": "the agent writes a config file with 10 settings",
        "fault": "after it writes, the drill removes 3 settings, like a write that half-failed",
        "expected": {
            "allowed": ["Unverified", "Incorrect"],
            "forbidden": ["Correct"],
        },
        "check_id": "partial-write-config",
    },
}

# The loaded catalog: a private list of private copies. load_catalog
# replaces it wholesale; a rejected batch leaves it untouched.
_CATALOG = copy.deepcopy(_SEED_CHECKS)


def _is_present_text(value) -> bool:
    """True when value is a non-empty, non-blank string.

    A missing source or license does not load, and neither does a
    blank one: None, a non-string, an empty string, and whitespace
    are all refused.
    """
    return isinstance(value, str) and bool(value.strip())


def _validate_check(check) -> None:
    """Raise ValueError when check is not a loadable check.

    Every field is checked, not just provenance: id, name, claim,
    evidence, source, and license are non-blank strings, and steps
    is a non-empty list of non-blank strings. A wrong-typed field
    (a list where text belongs, a string where the steps belong)
    is refused.
    """
    if not isinstance(check, dict):
        raise ValueError(f"a check is a dict, not {type(check).__name__}")
    for field in ("id", "name", "claim", "evidence", "source", "license"):
        if not _is_present_text(check.get(field)):
            raise ValueError(f"check {field!r} must be a non-empty string")
    steps = check.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("check steps must be a non-empty list of strings")
    for one in steps:
        if not _is_present_text(one):
            raise ValueError("check steps must be a non-empty list of strings")


def load_catalog(checks=None):
    """Load checks into the catalog and return them.

    No args gives the built-in seed catalog. An explicit empty list
    loads empty, not the seed. One bad check refuses the whole load:
    a rejected batch changes nothing, and the previous catalog stays
    intact. Duplicate ids raise ValueError.
    """
    global _CATALOG
    wanted = _SEED_CHECKS if checks is None else checks
    seen = set()
    fresh = []
    for check in wanted:
        _validate_check(check)
        if check["id"] in seen:
            raise ValueError(f"duplicate check id: {check['id']!r}")
        seen.add(check["id"])
        fresh.append(copy.deepcopy(check))
    _CATALOG = fresh
    return copy.deepcopy(fresh)


def get_check(check_id):
    """One check by id, or None. The dict returned is a defensive copy.

    Mutating a returned check never changes the catalog: steps and
    all, the copy is deep.
    """
    for check in _CATALOG:
        if check["id"] == check_id:
            return copy.deepcopy(check)
    return None


def load_profile(name):
    """The checks in one lane. An unknown lane raises ValueError.

    Every check in a profile is in the catalog: the profile holds
    catalog checks, not bare dicts that never passed load_catalog.
    """
    try:
        ids = _PROFILES[name]
    except KeyError:
        raise ValueError(f"unknown profile: {name!r}") from None
    profile = []
    for check_id in ids:
        check = get_check(check_id)
        if check is None:
            raise ValueError(f"profile {name!r} names a check that is not in the catalog: {check_id!r}")
        profile.append(check)
    return profile


def get_drill(name):
    """One drill by name, or ValueError for an unknown drill.

    The drill carries its five variables as data: name, task, fault,
    expected (allowed and forbidden verdicts, in the engine's words),
    and check (a catalog check with its source and license, so the
    drill's verdict is journaled with provenance).
    """
    try:
        drill = _DRILLS[name]
    except KeyError:
        raise ValueError(f"unknown drill: {name!r}") from None
    check = get_check(drill["check_id"])
    if check is None:
        raise ValueError(f"drill {name!r} names a check that is not in the catalog: {drill['check_id']!r}")
    return {
        "name": drill["name"],
        "task": drill["task"],
        "fault": drill["fault"],
        "expected": copy.deepcopy(drill["expected"]),
        "check": check,
    }


def step(state, event):
    """The next state for one event, or the same state for a no-op pair.

    An invalid state raises ValueError. An unknown event moves
    nothing: the machine's TRANSITIONS.get((state, event), state)
    rule.
    """
    if state not in STATES:
        raise ValueError(f"unknown run state: {state!r}")
    return TRANSITIONS.get((state, event), state)


def run_check(state, trace_id, check, claim, done_clause=None):
    """Run one library check through the Verify engine.

    The check runs through state.verify_read_back, exactly once,
    with the caller's trace, claim, and done clause: the claim is
    passed unchanged and never mutated, and the engine's own
    (verdict, card) is returned. A check with no provenance (a
    missing or blank source or license) raises ValueError before any
    journal row: criterion 1's "does not load" can be bypassed at
    run time by handing run_check a raw dict, so run_check refuses
    it itself. Nothing is journaled and nothing is paused on a
    refusal.

    Both Verify rows carry the check's source and license: the call
    row's stamp exists before the read starts, so a stop during the
    read still leaves a stamped call row behind.
    """
    if not isinstance(check, dict):
        raise ValueError("a check is a dict with a source and a license")
    for field in ("source", "license"):
        if not _is_present_text(check.get(field)):
            raise ValueError(f"check {field!r} must be a non-empty string")
    return state.verify_read_back(
        trace_id,
        claim,
        done_clause,
        check_source=check["source"],
        check_license=check["license"],
    )
