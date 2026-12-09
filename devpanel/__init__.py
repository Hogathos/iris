"""Human seams: re-exported from the core, never copied.

pause_run and verify_run live in human_seams at the repo root,
beside the proxy they call. This module keeps the old path working:
both names are the core functions themselves.
"""

from human_seams import pause_run, verify_run
