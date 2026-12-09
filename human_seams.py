"""Human seams: the human-only Pause and Verify hands.

Thin wrappers only. Each seam calls the proxy's own method with the
same reason words, so the journal row comes first and the effect
follows, exactly like a direct call. No new gate, no new outcome,
no new verdict. The two Verifies stay separate: the typed human
stamp here never yields Correct; read-back is the only path there.
"""

from __future__ import annotations


def pause_run(state, trace_id: str, reason: str = "human pause") -> bool:
    """Pause one Run when the human presses the Pause button.

    Human only, local only. Delegates to the proxy's own pause, so the
    journal row comes first and the live tunnel is cut right after,
    exactly like a direct pause. Returns True when the Run is paused
    (or already was), False when the human gave no usable reason.
    """
    return state.pause_run(trace_id, reason=reason)


def verify_run(state, trace_id: str, read_back: str = "") -> bool:
    """Verify one Run when the human stamps the typed words.

    Human only, local only. The typed words become the human-approved
    done clause: approved by human, read back is what the human typed.
    Delegates to the proxy's own Verify gate, so an empty read-back or
    a Run that is neither paused nor redirected is refused with no row.
    Returns True when the gate is stamped, False when it refuses.
    """
    words = (read_back or "").strip()
    if not words:
        return False
    done_clause = {"approved_by": "human", "read_back": words}
    return state.verify_run(trace_id, done_clause)


def devpanel_verify(state, trace_id: str, read_back: str) -> bool:
    """Stamp the Verify gate with typed words. Human only.

    The same seam the Verify button and the app shell call, so both
    faces stamp the same gate with the same words.
    """
    return verify_run(state, trace_id, read_back=read_back)
