"""Run states: the core machine, re-exported, never copied.

The state machine lives in run_states at the repo root, beside
proxy and db. This module keeps the old path working: every name
here is the core object itself, so the library and the panel read
the real machine, not a copy.
"""

from run_states import (
    STATES,
    TRANSITIONS,
    VERDICTS,
    _event_for,
    claims_rollup,
    next_step,
    pause_button_live,
    run_state,
    status_word,
    verdict_for,
)
