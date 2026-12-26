# Verify read-back, local file + SQLite — requirements

Date: 2026-11-16. Status: built and tested, Charles reviews the diff in
Main before any push. Part of the Steer + Verify approval (Steer built first, Verify now). One test only,
test-first: the test failed before Verify existed, Charles approved it,
then Verify read-back was implemented. Local file + SQLite only.

## What it does

A human-approved done clause exists once per task type. The agent acts.
Verify reads the effect back independently, after close/fsync and
COMMIT, and says Correct, Incorrect, or Unverified. The call row is
journaled before anything is read. The verdict row follows. An
Incorrect verdict stops the Run. Verdict and retry permission stay
separate: only a fresh Verify through the gate allows a retry. No
scores, no LLM-as-judge, no percentages, no "probably correct".

Plain words, for evaluators: Verify means check what the agent said it
did, against what actually happened, by reading it back, and say
Correct, Incorrect, or Unverified.

## Acceptance criteria

1. A human-approved done clause exists before the Run, once per task
   type, as a named read-back. No approved done means Unverified, never
   Correct.
2. Verify reads back by independent read, after settle, after
   close/fsync and COMMIT: compare local file text, run a local SQLite SELECT in a fresh transaction. Not from the agent's claim, log, score, or
   model.
3. Read matches claim, every part checked against the real effect, all
   passed: verdict Correct, journaled, with a plain-words card (claim,
   what was read, from where, as of when, verdict Correct, one-line
   why, next step).
4. Read contradicts claim, miss in a fresh transaction, row or file
   does not exist: verdict Incorrect, the Run is stopped, journaled,
   with a plain-words card.
5. Read cannot be done: no approved done, no read profile, remote with
   no local proof. Verdict Unverified, journaled, with a plain-words
   card. The evaluator is notified through the card and the dashboard,
   which both say Unverified explicitly.
6. Journal before call: the call row carries the idempotency key and comes before the verdict row. Verdict and Retry-allowed are separate:
   a Correct verdict alone never allows a retry; without a fresh Verify
   the retry is blocked and journaled.
7. Retry after a fresh Verify, with the human-approved done clause, is
   allowed and journaled. The old Run stays stopped or paused until
   Verify. Nothing restarts on its own.
8. Full suite stays green: 83 old tests plus this 1 new test, with no failing or skipped test left undisclosed. Outcome accounting reconciles:
   allowed + blocked + rate_limited + paused + redirected + stopped +
   verified + other = total attempts.

## Unknown vs Unverified mapping

Same mapping as Pause, Redirect, and Red button (the Emergency stop), unchanged: status
success means Correct, status failure means Incorrect, status unknown
means Unverified, explicitly. Verify verdict rows use the status enum
as the verdict directly: a Correct verdict is journaled with status success, an Incorrect verdict with status failure, an Unverified verdict with status unknown. Everywhere
a human or evaluator sees it, unknown reads as Unverified: the
dashboard summary column says "unverified" for unknown rows and
"verified Correct", "verified Incorrect", or "unverified" for verified
rows; the status column says "unverified"; the trace diagram keeps its
tested words UNKNOWN and UNKNOWN OUTCOME, which mean the same
Unverified verdict. No internal enum value was renamed: the old tests
pin the enum and the diagram words, so they stand.

## Read profiles (v1: local only)

- Local file: check file existence and read the bytes on disk in binary
  mode after the writer closed and synced. Existence comes before
  checking the form of `expected_text`. A missing file contradicts the
  claim and returns Incorrect even when `expected_text` is `None` or a
  non-text scalar (`bool`, `int`, `float`). An unreadable file is
  Unverified, not a contradiction. When the file exists and can be
  read, check `expected_text`: if it is `None` or a non-text scalar
  (`bool`, `int`, `float`), return Unverified rather than Incorrect,
  because the claim carries no comparable text or bytes expectation.
  Compare a `bytes` `expected_text` byte for byte against the on-disk
  bytes. For a `str` `expected_text`, decode the bytes as UTF-8 with no
  newline translation and compare strings. If the bytes do not decode
  as UTF-8 under a `str` expectation, return Unverified.
- Local SQLite: open a new connection on the same host, SELECT in a
  fresh transaction, after the writer committed. Normalize accepted
  list and tuple row containers to lists on both sides before comparing
  query results against `expected_rows`. Compare cells with the same
  strict equality used at capture. Cell types must match across `bool`,
  `int`, and `float`: a `bool` never equals an `int` or a `float`, and
  an `int` never equals a `float`. Compare non-NaN `float` cells by
  numeric value and by IEEE-754 sign bit, so `-0.0` and `+0.0` are
  different values. Treat any two `NaN` values as equal. Build row
  keys for mismatch diagnostics with the same strict cell signature, so
  `-0.0` and `+0.0` never collapse into one key. Missing row
  contradicts the claim. Missing database file contradicts the claim. A
  failed query is Unverified, not a contradiction: addressing and
  credential errors are excluded, never Incorrect.
- Remote, default Do Not: a remote claim with no local proof is
  Unverified, even with an approved done clause. Remote effects stay
  Unverified unless something local proves them. V1 allows a public read plus a human confirmation, and nothing else. An opt-in read-only credential, in the OS
  store, used only by an explicit Check, never logged, is later work,
  not v1.

## Settle

Local strong reads settle at once: the test writes, syncs, commits,
then Verify reads. No sleep is needed and none is taken. Settle times
for other destinations belong to the settle table, which is later work,
not this test. A read attempted before settle would be Unverified, not
a verdict against the agent.

## Non-goals

All other read profiles: S3, Postgres primary, Stripe direct GET,
GitHub, Slack, Gmail, Notion, public web. Settle table. Pack library.
Collections. Cage. App mode. Second live workflow. Competitor tests.
Windows checklist. MCP 2026-07-28 retest. Bypass detection. Whole
bench. Per-network overrides. Spend caps. Block. Throttle. Auto-Steer.
Quarantine. Detain a swarm. Steer a model. Those are later, one read
profile at a time, separate tests, separate prompts. The two
semantic-correctness reports live in Main workspace files, not in the
repo, and were not copied in: nothing was invented from them.

## Accepted input boundary and capture refusals

Verify captures the claim and done clause before it writes the call row or reads any effect. Capture classifies each value by field and role. A buffer in a parameter-collection role stays a sequence. A buffer in a single-value role copies to bytes.

### Accepted forms by field and role

- **Top-level claim and done clause:** exact `dict` (or `None` for done clause). Callers may also pass an immutable `ClaimSubmission` produced by `freeze_verify_submission`, or pass a keyword-only `handoff_lock` for synchronized capture.
- **Metadata and named-parameter dict keys:** `None`, exact `bool`, `int`, `float`, `str`, `bytes`, exact `tuple` of accepted keys, or read-only 1-dimensional C-contiguous unsigned-byte `memoryview` copied to `bytes`. Capture tracks the strict key signature of each captured key in a dict. Any two distinct input keys that map to the same captured key or the same strict key signature are refused as a collision, including two distinct `NaN` float keys or tuple keys containing distinct `NaN` values.
- **Text and path fields (`kind`, `idempotency_key`, `sql`, `root`, `db`, `path`):** `None` or exact `str`. Exact `bytes` is also accepted for `db` and `path`. Mutable buffers and subclasses are refused.
- **`local-file` `expected_text`:** `None` or exact `bool`, `int`, `float`, `str`, `bytes`.
- **SQLite `params` (parameter-collection role):** `None`, exact `list` or `tuple` of single-value entries, exact `dict` with strict keys and single-value entries, or a 1-dimensional sequence (`bytes`, `bytearray`, `str`, 1-dimensional `memoryview`, exact `array.array`, or standard `ctypes.Array` without Python overrides). Sequences keep their elements, order, and arity. They are never flattened to `bytes`.
- **SQLite single parameter value (BLOB/scalar role):** `None`, exact `bool`, `int`, `float`, `str`, `bytes`, exact `bytearray` copied to `bytes`, C-contiguous `memoryview` copied to `bytes` without releasing the caller view, or standard C-level `array.array` / `ctypes` buffer without a Python `__buffer__` hook copied to `bytes` with a temporary released view.
- **SQLite `expected_rows`:** `None` or exact `list` / `tuple` of rows. Each cell must be `None`, exact `bool`, `int`, `float`, `str`, `bytes`, exact `bytearray` copied to `bytes`, or 1-dimensional C-contiguous unsigned-byte `memoryview` copied to `bytes`.
- **Unsynchronized raw mutable submissions and `freeze_verify_submission`:** checked with a double-snapshot stability pass using strict type-aware equality. Strict capture equality compares `float` values by numeric value and by IEEE-754 sign bit, including `float` dict keys. For non-NaN floats, `-0.0` and `+0.0` are different values. NaN keeps its existing rule: any two NaN values compare equal. When comparing dicts, strict capture equality checks that the strict key signature map on each side keeps the same entry count as the input dict. If keys on either side collapse to fewer signatures, the dicts compare unequal. Any change during capture refuses the submission.
- **Nesting depth bound:** capture enforces an explicit nesting depth bound (500 levels) and converts any `RecursionError` into a journaled refusal (`verify call -` plus `verify Unverified`).
- **Read-time boundary errors:** SQLite integer overflows (`OverflowError`) and invalid null/type arguments (`TypeError`, `ValueError`) in local SQLite or local file read-back return a journaled `Unverified` verdict rather than raising an uncaught exception.

### Refused forms (always Unverified, separate from false verdicts)

A capture refusal is not a verdict against the agent's claim. Every refusal returns `Unverified` with `what_read = "no read attempted"`, `card["claim"] = None`, no Pause, and a stable call-row identifier `"verify call -"`. Verify never reads `idempotency_key` from the original dict after a failed capture.

The round-3 refused forms stay refused:

1. `OrderedDict` (and other `dict` subclasses) as claim or container.
2. `list` subclasses.
3. `tuple` subclasses (including `collections.namedtuple`).
4. `str` subclasses.
5. `int` subclasses (including `enum.IntEnum`).
6. `float` subclasses.
7. `MappingProxyType`.
8. `collections.deque`.
9. `range`.
10. `set`.
11. `pathlib.Path` (in local-file and SQLite path fields).
12. `decimal.Decimal`.
13. `sqlite3.Row`.
14. `datetime.date`.
15. `collections.UserList`.

Additional round-4 refusals:

- Non-contiguous `memoryview` or buffer in a single-value role.
- Zero-dimensional or multi-dimensional `memoryview`, or non-sequence buffers (`ctypes.c_int`), in the whole `params` collection role.
- Non-`bytes`-equal buffers (`array.array`, `ctypes`, signed/char `memoryview`) in `expected_rows`.
- Mutable buffers in text or path fields (`db`, `path`, `sql`, `root`, `kind`, `idempotency_key`, `expected_text`).
- Metadata key collisions where two distinct input keys collapse to one captured key.
- Ambiguous dict keys (signed, char, multi-dimensional, non-contiguous, writable, or released `memoryview`, or non-immutable keys).
- Custom Python classes that define `__buffer__`, cyclic containers, excessive nesting, released views, or inputs mutated during capture.

## Decisions

- 2026-11-16, Verify is a plain method on the proxy state, NOT an HTTP
  route. Choice: human-only by construction, same as Pause, Redirect,
  and Red button. Rejected: a POST control or verify endpoint, because
  the API is GET-only by design. Why: the agent must never verify
  itself.
- 2026-11-16, verdict rows reuse the status enum as the verdict.
  Choice: Correct is status success, Incorrect is status failure,
  Unverified is status unknown. Rejected: a separate verdict column,
  because the mapping doc already defines exactly this meaning and the
  old tests pin the enum. Why: one truth, shown everywhere the same way.
- 2026-11-16, Incorrect stops the Run through the existing Pause.
  Choice: reuse pause_run with reason Steer pause, so the stopped Run
  gets the whole Pause machinery (cut tunnel, 503, Verify before
  retry). Rejected: a separate stop path for Verify, because two stop
  paths would drift apart. Why: one stop, one gate, one story.
- 2026-11-16, verify verdicts are a new outcome, verified, in counts,
  stats, report, demo, and dashboard, at $0.00. Choice: verified rows
  reconcile like every other outcome. Rejected: leaving them in other,
  because other means legacy or unknown shape, and verify rows are
  first-class. Why: the accounting must add up with no hidden rows.
- 2026-11-16, file and database misses are Incorrect, query failures
  are Unverified. Choice: a miss contradicts the claim; a failure to
  read contradicts nothing. Rejected: treating all misses as
  Unverified, because an agent that claims a row it never wrote must be
  stopped, not shrugged at. Why: contradiction stops, inability to read
  asks a human.
- 2026-11-16, the Verify engine never stamps retry permission. Choice:
  only the Verify gate (verify_run) allows a retry. Rejected: letting
  a Correct verdict unblock retries by itself, because the verdict is
  about the past and the gate is about the next action. Why: verdict
  and permission stay separate by design.

- 2026-12-24, capture Verify inputs by field and role and refuse ambiguous
  inputs as Unverified. Choice: preserve SQLite parameter collections
  (elements, order, arity) without flattening buffer sequences to bytes,
  copy BLOB values inside collections to bytes, reject metadata key
  collisions and ambiguous conversions before any read, close the
  failed-capture key leak with the stable fallback `"-"`, and support
  both immutable `ClaimSubmission` and synchronized `handoff_lock`
  capture. Rejected: uniform copy-by-type conversion, because flattening
  a signed `memoryview` parameter sequence changed what SQLite bound
  (`-1` became `255`) and marked a contradicting claim Correct. Why: a
  captured claim must match the original SQLite execution, and an
  uncapturable input must stay Unverified rather than become a false
  verdict.
- 2026-12-26, align `freeze_verify_submission` with raw double-snapshot
  stability, bound capture nesting explicitly, and guard read-time
  overflow and null-argument errors. Choice: run the same double-snapshot
  check inside `freeze_verify_submission` without changing caller
  signatures, cap capture nesting at 500 levels with iterative strict
  equality, and catch `OverflowError`, `TypeError`, and `ValueError` in
  local SQLite and file read-back so both journal rows are written with
  verdict Unverified. Rejected: requiring a mandatory lock argument on
  `freeze_verify_submission`, because that changes what existing callers
  must pass while locked controls already pass unchanged. Why: the freeze
  path must not be weaker than the raw path, and no boundary input may
  leave an uncaught crash or an orphaned `verify call` row.
- 2026-12-26, compare `float` values by value and IEEE-754 sign bit in
  strict capture equality. Choice: require matching IEEE-754 sign bits
  for non-NaN floats in double-snapshot equality and dict-key
  signatures, while keeping NaN equal to NaN. Rejected: plain Python
  `==` on floats, because `-0.0 == +0.0` hides a mid-capture sign flip
  that SQLite `REAL` bindings still observe. Why: strict capture
  stability must refuse any mid-capture change that can alter the
  read-back result.
- 2026-12-26, judge dict-key collisions by strict key signature at
  capture and check signature-map length during strict capture equality.
  Choice: track `_strict_key_signature` per dict during capture to
  refuse two keys that share a strict signature (such as two distinct
  `NaN` floats or tuples containing distinct `NaN` floats), and return
  unequal in `_values_equal_strict` if either side collapses to fewer
  signatures than entries. Rejected: Python `in` membership alone at
  capture and unchecked signature-dict comprehension during comparison,
  because two distinct `NaN` objects compare unequal in Python and let a
  second `NaN` key overwrite the first during comparison, hiding a
  mid-capture edit to the shadowed entry. Why: capture and comparison
  must enforce the same strict key identity rule so no shadowed entry
  can bypass double-snapshot stability.
- 2026-12-26, compare local SQLite read-back rows with strict equality
  over normalized row containers and sign-aware row keys. Choice:
  normalize accepted `list` and `tuple` row containers on both sides,
  compare returned rows against `expected_rows` with strict type-aware
  and sign-aware equality (exact type match across `bool`, `int`, and
  `float`, IEEE-754 sign bit on non-NaN floats, and `NaN` equal to
  `NaN`), and key diagnostic row counts with strict cell signatures.
  Rejected: plain Python `==` on `list[list]` with `(type_name, value)`
  row keys, because plain `==` treats `-0.0` as equal to `+0.0` and
  treats `0.0` as equal to `0` and `False`, rejects valid tuple-container
  `expected_rows`, and makes row-count diagnostics conflate `-0.0` with
  `+0.0` into false order mismatches. Why: read-back comparison must
  enforce the same strict value rules as capture and match the accepted
  `expected_rows` container contract.
- 2026-12-26, align local file read-back comparison with the claimed
  representation on raw on-disk bytes. Choice: open the file in binary
  mode, compare a `bytes` `expected_text` byte for byte, decode bytes as
  UTF-8 with no newline translation for a `str` `expected_text`
  (returning Unverified on decode failure), return Unverified for `None`
  or non-text scalar (`bool`, `int`, `float`) expectations, and record
  the untranslated content in the file snapshot. Rejected: plain `==`
  over a text-mode read, because text mode translates CRLF and CR line
  endings to LF in the locale encoding and `str == bytes` or
  `str == None` produces false Incorrect verdicts; and routing the
  comparison through `_values_equal_strict`, because strict equality
  matches plain `==` on two strings and still fails to compare a `bytes`
  expectation against text. Why: local file read-back must check the
  actual bytes on disk against the claimed representation without silent
  newline or locale translation, and must return Unverified when a claim
  carries no comparable text or bytes expectation.
- 2026-12-26, check local file existence before validating
  `expected_text` in local file read-back. Choice: attempt the binary
  open before rejecting `None` or non-text scalar (`bool`, `int`,
  `float`) expectations, so a missing file returns Incorrect regardless
  of what the claim carried, and the malformed-expectation Unverified
  applies only when the file exists. Rejected: checking
  `expected_text` before opening the file, because that hides a missing
  file behind Unverified when the claim is malformed. Why: a missing
  file is a fact about the world the claim describes, while a malformed
  expectation is a defect of the claim; read-back reports the world
  first, matching the other read profiles.

## What is still open

The next read profile, one at a time. Then the Verify engine beyond
single reads. Then Red button unblock. Everything in Non-goals above.
