# Changelog

All notable changes to Iris will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- The Athanor website: eight pages (Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods, Plan Chest), live at charlesbrugh.com and the-athanor.pages.dev.
- Verify check library: implementation landed (verify_library.py, provenance columns, decode-error handling); 55 tests green.
- App mode Connect backend: live oracle checks pass, with the journal recording blocked CONNECT rows and settings restored byte for byte on disconnect.
- Verify pytest re-run read profile (`pytest-rerun`): one fixed command, pytest only, no argv from the claim. A doctored test log saying "2 passed" no longer verifies Correct when the suite fails now (Experiment 1(b), ledger D3).

### Changed
- Website navigation unified: every page now carries the full eight-page index, top and footer.
- Website-linked docs use human wording: the changelog, the verify-read-back spec, and the read-back test no longer use "fail closed" or "priced cost" in human-visible text.

### Fixed
- Notebook and Methods pages no longer link to themselves with `#` anchors; both now link to the real pages.

## [0.1.0] - 2026-11-15

### Added
- Local proxy through Milestone 4 (M4) with allowlisting and rate limiting.
- Emergency stop (kill switch that fails closed).
- 79 tests green across core suite.
- Run cost shown on the dashboard.
