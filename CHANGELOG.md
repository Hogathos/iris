# Changelog

All notable changes to Iris will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Verify pytest re-run read profile (`pytest-rerun`): one fixed command,
  pytest only, no argv from the claim. A doctored test log saying "2
  passed" no longer verifies Correct when the suite fails now
  (Experiment 1(b), ledger D3).

## [0.1.0] - 2026-11-15

### Added
- Local proxy through Milestone 4 (M4) with allowlisting and rate limiting.
- Fail-closed kill switch.
- 79 tests green across core suite.
- Priced cost live on dashboard.
