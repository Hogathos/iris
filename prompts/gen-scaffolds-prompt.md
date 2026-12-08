# Build the two scaffold generators

Build two small code generators. Only generate what repeats. Do NOT build generators for one-off things.

## Generator 1: test-file generator — `tools/gen-test.py`

Scaffolds a new pytest test file. The agent still writes the test logic by hand; the generator only produces the file skeleton (imports, boilerplate, test function stubs) so the mechanical part is consistent.

- Takes a test module name (and optionally a list of test function names) as input.
- Writes a new `.py` file under `tests/` with the standard pytest skeleton used in this repo.
- Refuses to overwrite an existing file unless an explicit overwrite flag is passed.
- Prints the path of the file it created.

## Generator 2: status-report generator — `tools/gen-status-report.py`

Builds the status report from git state. It reads the current branch, recent commits, and changed files, and writes a status report in the same shape as the existing `prompts/*-status.md` files.

- Reads git state (branch, log, status) and produces a status report.
- Writes it to the path given as an argument (default: the caller's status file).
- The report covers: what was built, what was verified, what is still open.

## Rules

- The generators improve the mechanical layer, not the judgment layer. Feature logic is NOT templated. Test-first and review still apply to anything the generators scaffold.
- Keep both scripts small and dependency-free (standard library only).
- Verification is by running them, not by a separate test suite: run `gen-test.py` to scaffold a throwaway test file and confirm the output, run `gen-status-report.py` and confirm it produces a correct status report, then delete the throwaway output.

## Files

- `tools/gen-test.py`
- `tools/gen-status-report.py`

## Status

Write progress and results to `prompts/gen-scaffolds-status.md` as you go, in the same shape as the other status files in `prompts/`.
