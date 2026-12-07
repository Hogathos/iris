#!/usr/bin/env python3
"""Pre-commit hook 3: block staged files missing from approved-plan.txt.

Reads ``approved-plan.txt`` at the repository root (one relative file path per
line). If any staged file change is not listed in the plan, the commit is
blocked and the unplanned files are printed to stderr.

A plan line ending in ``/`` or ``/*`` is a directory line: it allows any file
under that directory, at any depth (e.g. ``graphify-out/`` covers
``graphify-out/graph.json`` and ``graphify-out/sub/x.json``). Matching is on a
real directory boundary, so ``graph/`` does not match ``graphify-out/x.json``.

Escape hatch: if ``approved-plan.txt`` itself is staged in the same commit, the
updated plan covers the newly staged files and the check passes. If no
``approved-plan.txt`` exists in the repository, no active plan gate applies.
"""

import os
import posixpath
import subprocess
import sys

PLAN_FILENAME = "approved-plan.txt"


def _normalize_rel_path(path: str) -> str:
    """Normalize path separators to POSIX form without leading ./."""
    normalized = path.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return posixpath.normpath(normalized) if normalized else ""


def _resolve_repo_root() -> str:
    """Return the git working-tree root, falling back to current directory."""
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    return os.getcwd()


def _get_staged_files(repo_root: str) -> dict[str, str]:
    """Return staged file paths and their change status, including deletions."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-status", "--no-renames", "-z"],
        cwd=repo_root,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        err_text = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git diff --cached failed: {err_text}")
    raw = result.stdout.decode("utf-8", errors="replace")
    fields = raw.split("\0")
    return {_normalize_rel_path(path): status for status, path in zip(fields[::2], fields[1::2])}


def _load_plan(plan_path: str) -> tuple[set[str], tuple[str, ...]]:
    """Read approved-plan.txt, splitting exact paths and directory lines.

    Returns ``(approved_files, approved_dirs)``. A line ending in ``/`` or
    ``/*`` is a directory line; its prefix is the normalized directory with a
    trailing ``/`` appended, so matching stays on a directory boundary.
    """
    approved: set[str] = set()
    directories: list[str] = []
    with open(plan_path, encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip().replace("\\", "/")
            if not line or line.startswith("#"):
                continue
            if line.endswith("/*") or line.endswith("/"):
                directory = line[:-2] if line.endswith("/*") else line[:-1]
                directory = _normalize_rel_path(directory)
                if directory and directory != ".":
                    directories.append(directory + "/")
                continue
            approved.add(_normalize_rel_path(line))
    return approved, tuple(directories)


def _is_approved(path: str, approved_files: set[str], approved_dirs: tuple[str, ...]) -> bool:
    """True if path is an exact plan line or sits under an approved directory."""
    if path in approved_files:
        return True
    return any(path.startswith(prefix) for prefix in approved_dirs)


def main() -> int:
    """Verify every staged file belongs to approved-plan.txt unless plan is staged."""
    repo_root = _resolve_repo_root()
    try:
        staged_files = _get_staged_files(repo_root)
    except RuntimeError as exc:
        sys.stderr.write(f"iris-check-plan: {exc}\n")
        return 1

    if not staged_files:
        return 0

    plan_status = next((status for path, status in staged_files.items() if os.path.normcase(path) == PLAN_FILENAME), None)
    if plan_status == "D":
        sys.stderr.write(f"Commit blocked by iris-check-plan: {PLAN_FILENAME} is staged for deletion.\n")
        return 1

    # Escape hatch: staging approved-plan.txt updates the plan alongside new files.
    if plan_status is not None:
        return 0

    plan_path = os.path.join(repo_root, PLAN_FILENAME)
    if not os.path.isfile(plan_path):
        # No active approved-plan.txt in the repo means no plan list to enforce yet.
        return 0

    approved_files, approved_dirs = _load_plan(plan_path)
    unplanned = [path for path in staged_files if not _is_approved(path, approved_files, approved_dirs)]

    if unplanned:
        sys.stderr.write(f"Commit blocked by iris-check-plan (staged files missing from {PLAN_FILENAME}):\n")
        for path in unplanned:
            sys.stderr.write(f"  - {path}\n")
        sys.stderr.write(f"Update and stage {PLAN_FILENAME} alongside the commit if these files are approved.\n")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
