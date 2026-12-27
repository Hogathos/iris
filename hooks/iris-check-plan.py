#!/usr/bin/env python3
"""Pre-commit hook 3: block staged files missing from approved-plan.txt.

Reads the governing ``approved-plan.txt`` from git (one relative file path per
line), never from the working tree. If any staged file change is not listed in
the governing plan, the commit is blocked and the unplanned files are printed
to stderr.

A plan line ending in ``/`` or ``/*`` is a directory line: it allows any file
under that directory, at any depth (e.g. ``graphify-out/`` covers
``graphify-out/graph.json`` and ``graphify-out/sub/x.json``). Matching is on a
real directory boundary, so ``graph/`` does not match ``graphify-out/x.json``.

Escape hatch: if ``approved-plan.txt`` itself is staged (non-deletion) in the
same commit, the staged ``:approved-plan.txt`` blob governs every other staged
file and ``approved-plan.txt`` itself is allowed without listing itself. When
``approved-plan.txt`` is not staged, ``HEAD:approved-plan.txt`` governs. If no
``approved-plan.txt`` is staged or present in ``HEAD``, no active plan gate
applies. Staging ``approved-plan.txt`` for deletion blocks the commit.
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


def _head_has_plan(repo_root: str) -> bool:
    """Return True if HEAD exists and contains approved-plan.txt as a blob."""
    result = subprocess.run(
        ["git", "cat-file", "-t", f"HEAD:{PLAN_FILENAME}"],
        cwd=repo_root,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == b"blob"


def _read_git_blob(repo_root: str, rev_spec: str) -> str:
    """Read a UTF-8 blob from git via ``git show <rev_spec>``."""
    result = subprocess.run(
        ["git", "show", rev_spec],
        cwd=repo_root,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        err_text = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git show {rev_spec} failed: {err_text}")
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"git show {rev_spec} is not valid UTF-8: {exc}") from exc


def _parse_plan(plan_text: str) -> tuple[set[str], tuple[str, ...]]:
    """Parse approved-plan.txt text, splitting exact paths and directory lines.

    Returns ``(approved_files, approved_dirs)``. A line ending in ``/`` or
    ``/*`` is a directory line; its prefix is the normalized directory with a
    trailing ``/`` appended, so matching stays on a directory boundary.
    """
    approved: set[str] = set()
    directories: list[str] = []
    for raw_line in plan_text.splitlines():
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
    """Verify every staged file belongs to the governing approved-plan.txt blob."""
    repo_root = _resolve_repo_root()
    try:
        staged_files = _get_staged_files(repo_root)
    except RuntimeError as exc:
        sys.stderr.write(f"iris-check-plan: {exc}\n")
        return 1

    if not staged_files:
        return 0

    plan_staged_path: str | None = None
    plan_entry = next(
        ((path, status) for path, status in staged_files.items() if os.path.normcase(path) == PLAN_FILENAME),
        None,
    )
    if plan_entry is not None:
        plan_staged_path, plan_status = plan_entry
        if plan_status == "D":
            sys.stderr.write(f"Commit blocked by iris-check-plan: {PLAN_FILENAME} is staged for deletion.\n")
            return 1
        rev_spec = f":{plan_staged_path}"
    elif _head_has_plan(repo_root):
        rev_spec = f"HEAD:{PLAN_FILENAME}"
    else:
        # No approved-plan.txt staged or in HEAD means no plan list to enforce yet.
        return 0

    try:
        plan_text = _read_git_blob(repo_root, rev_spec)
    except RuntimeError as exc:
        sys.stderr.write(f"iris-check-plan: {exc}\n")
        return 1

    approved_files, approved_dirs = _parse_plan(plan_text)
    unplanned = [
        path for path in staged_files if path != plan_staged_path and not _is_approved(path, approved_files, approved_dirs)
    ]

    if unplanned:
        sys.stderr.write(f"Commit blocked by iris-check-plan (staged files missing from {PLAN_FILENAME}):\n")
        for path in unplanned:
            sys.stderr.write(f"  - {path}\n")
        sys.stderr.write(f"Update and stage {PLAN_FILENAME} alongside the commit if these files are approved.\n")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
