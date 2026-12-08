Agent: muse

Prompt: verify-library-implementation-prompt.md

Started: 2026-11-30T08:18:44.647Z

Last updated: 2026-11-30T08:53:57.582Z

State: done

    muse: workspace root: C:\Users\Quant\Documents\iris (cwd default)
    muse: workspace trust: trusted source=run-flag
    muse: Skills: 54 loaded · 1 warning · 4 details hidden
    muse:   `skills_catalog` was trimmed to fit its size limit (32 KB): 6 descriptions compacted, 0 skill ids omitted
    muse:   Run `muse skills list --source all` for full diagnostics.
    Sticking point before any code: this change touches three modules, so the plan gate fires — and the repo enforces it deterministically. The session hook (`.muse/hooks/iris-pre-tool-use.py`) denies every file write while `approved-plan.txt` is missing from the repo root, and it denies *me* from creating that file ("A human must update the plan"). So I can't write a line until you approve the plan.
    
    Challenge the frame, once, up front: is a three-file change with a new module the simplest shape? Yes — the tests demand the module name `verify_library`, the journal columns must live in `db.py`, and the decode catch plus stamp plumbing must live in `proxy.py`. There is no smaller cut that passes. The one genuine alternative (stamp provenance by writing journal rows from the library instead of threading params through the engine) would duplicate the engine's journal path and fail the "exactly once through `verify_read_back`" test — so the threaded-params shape is sturdier, not just simpler.
    
    **Plan (no code yet):**
    
    - Files, in order:
      1. `verify_library.py` (new, the only new file — planned): seed catalog as structured data, `load_catalog` (whole batch refused on one bad check, prior catalog intact), `get_check` (defensive copy), `load_profile("secrets")`, `run_check` (validates provenance first, then exactly one `state.verify_read_back` call with `check_source`/`check_license`, returns the engine's verdict), `step` plus re-exported `STATES`/`TRANSITIONS`, `get_drill("partial-write")`. Module docstring carries the "Suggested build order" section (AgentDojo, Halluci-Action, tau2/AppWorld, LLMail-Inject, CVE-Bench).
      2. `db.py`: add `check_source` / `check_license` (`TEXT NOT NULL DEFAULT ''`) to `CREATE_TABLE_SQL`, to the `init_db` migration list, and to `log_attempt` (keyword params defaulting to `""`, so all existing callers are untouched).
      3. `proxy.py`: `verify_read_back` and `_control_row` accept optional `check_source`/`check_license` and stamp both Verify rows (call row journaled before the read, so the stamp exists at read entry); `_read_back_file` catches `UnicodeDecodeError` alongside `OSError` → Unverified. No verdict-rule or wording changes.
    - Risks: the `verify_read_back` signature change (additive-only, defaults keep direct engine callers on empty provenance); the migration race on pre-existing journals (same try/ALTER/re-check pattern as the existing M4 migration).
    - Out of scope: other profiles, threat-library conversion, model-based walk, any test edits (tests are approved as-is), any verdict-rule or human-visible wording change.
    
    **To approve:** create `approved-plan.txt` at the repo root with exactamente these lines (one path per line):
    
    ```
    verify_library.py
    db.py
    proxy.py
    ```
    
    I have not touched the tests, staged anything, or edited code. Baseline check: the three new test files fail collection on the expected `ModuleNotFoundError: No module named 'verify_library'`, and I'm running the rest of the suite now (excluding those three) to confirm the green baseline — I'll report that number when it lands, then implement the moment the plan file exists.
    Baseline result: the suite run (excluding the three new test files) crashed instead of completing — exit code `-1073741819` (access violation) after a long run of passing tests, with a `faulthandler` C-stack dump. That's pre-existing breakage on untouched code, not something my change could cause; nothing was modified. Worth knowing before implementation: the "full suite green" criterion may need that crash triaged separately, since even the untouched baseline doesn't finish.
