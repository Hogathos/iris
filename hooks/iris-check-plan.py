#!/usr/bin/env python3
"""Pre-commit hook 3: report staged-file plan coverage without blocking.

Under the keeper's Dec 27, 2026 04:17 EST ruling ("Report-after stands -
loosen the gate", applying Charles's Dec 11, 2026 unlock decision for lock 2),
this hook never blocks a commit (it exits 0 on every path, including staged
plan deletion and unlisted files).

On every invocation it determines the governing ``approved-plan.txt`` from git
(one relative file path per line), never from the working tree:
- If ``approved-plan.txt`` is staged for deletion, no governing plan applies
  and the ``staged_plan_deletion`` path is reported.
- Else if ``approved-plan.txt`` is staged (non-deletion), the staged
  ``:approved-plan.txt`` blob governs every other staged file and
  ``approved-plan.txt`` itself counts as listed without listing itself.
- Else if ``HEAD`` contains ``approved-plan.txt``, ``HEAD:approved-plan.txt``
  governs.
- Else no plan applies and the ``no_plan`` path is reported.

A plan line ending in ``/`` or ``/*`` is a directory line: it covers any file
under that directory, at any depth (e.g. ``graphify-out/`` covers
``graphify-out/graph.json`` and ``graphify-out/sub/x.json``). Matching is on a
real directory boundary, so ``graph/`` does not match ``graphify-out/x.json``.

The working tree is inspected only to report divergence from the governing
plan (``unstaged_edit``, ``unstaged_deletion``, ``untracked_worktree_plan``,
``worktree_file_present``, or ``none``), never to govern coverage.

Each invocation prints a plain-words report to stderr and appends a structured
JSON line to ``$(git rev-parse --git-dir)/iris-plan-reports.log`` so the
record persists for after-the-fact review without entering commits.
"""

from datetime import datetime, timezone
import json
import os
import posixpath
import subprocess
import sys

PLAN_FILENAME = "approved-plan.txt"
REPORT_LOG_FILENAME = "iris-plan-reports.log"


def _normalize_rel_path(path: str) -> str:
    """Normalize path separators to POSIX form without leading ./."""
    normalized = path.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return posixpath.normpath(normalized) if normalized else ""


def _normalize_newlines(text: str) -> str:
    """Normalize CRLF/CR line endings to LF for divergence comparison."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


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


def _resolve_git_dir(repo_root: str) -> str:
    """Return the absolute path to git's directory via ``git rev-parse --git-dir``."""
    result = subprocess.run(
        ["git", "rev-parse", "--git-dir"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0 and result.stdout.strip():
        git_dir = result.stdout.strip()
        if not os.path.isabs(git_dir):
            git_dir = os.path.join(repo_root, git_dir)
        return os.path.normpath(git_dir)
    return os.path.join(repo_root, ".git")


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


def _classify_plan_state(
    plan_text: str,
    approved_files: set[str],
    approved_dirs: tuple[str, ...],
    *,
    plan_source: str,
    repo_root: str,
) -> str:
    """Classify governing plan content as empty, comment_only, or active."""
    if plan_text == "":
        return "empty"
    if not approved_files and not approved_dirs:
        has_comment = any(line.strip().startswith("#") for line in plan_text.splitlines())
        return "comment_only" if has_comment else "empty"
    if plan_source == "staged" and _head_has_plan(repo_root):
        try:
            head_text = _read_git_blob(repo_root, f"HEAD:{PLAN_FILENAME}")
            head_files, head_dirs = _parse_plan(head_text)
            if (approved_files, approved_dirs) == (head_files, head_dirs):
                return "comment_only"
        except RuntimeError:
            pass
    return "active"


def _detect_worktree_divergence(
    repo_root: str,
    *,
    plan_source: str,
    plan_state: str,
    governing_text: str | None,
) -> str:
    """Observe working-tree divergence from the governing plan without governing."""
    worktree_path = os.path.join(repo_root, PLAN_FILENAME)
    if plan_state == "staged_deletion":
        return "worktree_file_present" if os.path.exists(worktree_path) else "none"
    if plan_source == "none":
        return "untracked_worktree_plan" if os.path.isfile(worktree_path) else "none"
    if not os.path.isfile(worktree_path):
        return "unstaged_deletion"
    try:
        with open(worktree_path, encoding="utf-8", errors="replace") as fh:
            worktree_text = fh.read()
    except OSError:
        return "unstaged_edit"
    if governing_text is None or _normalize_newlines(worktree_text) != _normalize_newlines(governing_text):
        return "unstaged_edit"
    return "none"


def _emit_report(repo_root: str, entry: dict[str, object]) -> None:
    """Print the report to stderr and append it as JSONL inside the git dir."""
    listed = entry["listed"]
    not_listed = entry["not_listed"]
    listed_str = ", ".join(listed) if isinstance(listed, list) and listed else "(none)"
    not_listed_str = ", ".join(not_listed) if isinstance(not_listed, list) and not_listed else "(none)"
    sys.stderr.write(
        "iris-check-plan report: "
        f"path={entry['path']} "
        f"plan_source={entry['plan_source']} "
        f"plan_state={entry['plan_state']} "
        f"worktree_divergence={entry['worktree_divergence']}\n"
        f"  listed: {listed_str}\n"
        f"  not_listed: {not_listed_str}\n"
    )
    git_dir = _resolve_git_dir(repo_root)
    log_path = os.path.join(git_dir, REPORT_LOG_FILENAME)
    try:
        with open(log_path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
    except OSError as exc:
        sys.stderr.write(f"iris-check-plan: could not append report log {log_path}: {exc}\n")


def main() -> int:
    """Report staged-file coverage against the governing plan and always exit 0."""
    repo_root = _resolve_repo_root()
    timestamp_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        staged_files = _get_staged_files(repo_root)
    except RuntimeError as exc:
        entry: dict[str, object] = {
            "coverage": {},
            "error": str(exc),
            "listed": [],
            "not_listed": [],
            "path": "git_error",
            "plan_source": "none",
            "plan_state": "error",
            "timestamp_utc": timestamp_utc,
            "worktree_divergence": "none",
        }
        _emit_report(repo_root, entry)
        return 0

    plan_staged_path: str | None = None
    plan_entry = next(
        ((path, status) for path, status in staged_files.items() if os.path.normcase(path) == PLAN_FILENAME),
        None,
    )

    governing_text: str | None = None
    approved_files: set[str] = set()
    approved_dirs: tuple[str, ...] = ()
    error_note: str | None = None

    if plan_entry is not None:
        plan_staged_path, plan_status = plan_entry
        if plan_status == "D":
            plan_source = "none"
            plan_state = "staged_deletion"
        else:
            plan_source = "staged"
            try:
                governing_text = _read_git_blob(repo_root, f":{plan_staged_path}")
                approved_files, approved_dirs = _parse_plan(governing_text)
                plan_state = _classify_plan_state(
                    governing_text,
                    approved_files,
                    approved_dirs,
                    plan_source=plan_source,
                    repo_root=repo_root,
                )
            except RuntimeError as exc:
                plan_state = "error"
                error_note = str(exc)
    elif _head_has_plan(repo_root):
        plan_source = "head"
        try:
            governing_text = _read_git_blob(repo_root, f"HEAD:{PLAN_FILENAME}")
            approved_files, approved_dirs = _parse_plan(governing_text)
            plan_state = _classify_plan_state(
                governing_text,
                approved_files,
                approved_dirs,
                plan_source=plan_source,
                repo_root=repo_root,
            )
        except RuntimeError as exc:
            plan_state = "error"
            error_note = str(exc)
    else:
        plan_source = "none"
        plan_state = "absent"

    worktree_divergence = _detect_worktree_divergence(
        repo_root,
        plan_source=plan_source,
        plan_state=plan_state,
        governing_text=governing_text,
    )

    coverage: dict[str, str] = {}
    for staged_path in sorted(staged_files):
        if plan_source == "none" or plan_state == "error":
            coverage[staged_path] = "not_listed"
        elif staged_path == plan_staged_path:
            coverage[staged_path] = "listed"
        elif _is_approved(staged_path, approved_files, approved_dirs):
            coverage[staged_path] = "listed"
        else:
            coverage[staged_path] = "not_listed"

    listed = sorted(p for p, status in coverage.items() if status == "listed")
    not_listed = sorted(p for p, status in coverage.items() if status == "not_listed")

    if not staged_files:
        path_label = "no_staged_files"
    elif plan_state == "staged_deletion":
        path_label = "staged_plan_deletion"
    elif plan_state == "error":
        path_label = "plan_read_error"
    elif plan_source == "none":
        path_label = "no_plan"
    elif plan_source == "staged":
        path_label = "staged_plan_uncovered" if not_listed else "staged_plan_covered"
    else:
        path_label = "head_plan_uncovered" if not_listed else "head_plan_covered"

    entry = {
        "coverage": coverage,
        "listed": listed,
        "not_listed": not_listed,
        "path": path_label,
        "plan_source": plan_source,
        "plan_state": plan_state,
        "timestamp_utc": timestamp_utc,
        "worktree_divergence": worktree_divergence,
    }
    if error_note is not None:
        entry["error"] = error_note

    _emit_report(repo_root, entry)
    return 0


if __name__ == "__main__":
    sys.exit(main())
