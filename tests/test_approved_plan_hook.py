"""Tests for the approved-plan pre-commit hook (hooks/iris-check-plan.py).

Under the keeper's Dec 27, 2026 04:17 EST ruling ("Report-after stands -
loosen the gate", applying Charles's Dec 11, 2026 unlock decision to loosen
lock 2 approval gates to report-after), the hook never blocks a commit
(exit 0 on every path, including staged plan deletion). On every invocation
it reports what happened to stderr and appends a structured JSON line to
``$(git rev-parse --git-dir)/iris-plan-reports.log``: which path fired, the
governing plan's source (``staged`` / ``head`` / ``none``), the plan's state,
any working-tree divergence (``unstaged_edit``, ``unstaged_deletion``,
``untracked_worktree_plan``, or ``none``), and each staged file's coverage
(``listed`` / ``not_listed``). The governing plan is always read from the
staged blob or ``HEAD``, never from the working tree; the working tree is
read only to report divergence.

Each test builds a fresh temporary git repo, stages files, installs the
hook as .git/hooks/pre-commit (a shell wrapper invoking
hooks/iris-check-plan.py with the test's Python interpreter, mirroring
hooks/install.py), and invokes the hook script directly, asserting on exit
code 0, stderr output, and the appended structured log entry. The hook is
installed after the last `git add` because some sandboxes move .git/hooks
aside whenever a git command runs; invoking the hook directly (not through
`git commit`) keeps the installed hook in place for the invocation. A
separate test asserts the pre-commit entrypoint is installed and executable.
"""

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_SRC = REPO_ROOT / "hooks" / "iris-check-plan.py"
REPORT_LOG_NAME = "iris-plan-reports.log"


def _run(cmd, cwd, check=False):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=check)


def _init_repo(path):
    _run(["git", "init"], cwd=path, check=True)
    _run(["git", "config", "user.email", "test@example.com"], cwd=path, check=True)
    _run(["git", "config", "user.name", "Test"], cwd=path, check=True)
    # An initial commit so HEAD exists (the hook uses git diff --cached).
    (path / "README.md").write_text("test repo\n", encoding="utf-8")
    _run(["git", "add", "README.md"], cwd=path, check=True)
    _run(["git", "commit", "-m", "initial"], cwd=path, check=True)


def _install_hook(repo_path):
    """Install the plan hook as .git/hooks/pre-commit in the temp repo.

    Must be called after the last `git add`: some sandboxes move
    .git/hooks aside on every git invocation. Returns the path to the
    installed hook script.
    """
    hooks_dir = repo_path / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_dst = hooks_dir / "iris-check-plan.py"
    shutil.copyfile(HOOK_SRC, hook_dst)
    python_exe = sys.executable.replace("\\", "/")
    script_path = str(hook_dst).replace("\\", "/")
    wrapper = (
        "#!/bin/sh\n"
        "# Installed by tests/test_approved_plan_hook.py\n"
        "set -e\n"
        f"{shlex.quote(python_exe)} {shlex.quote(script_path)}\n"
    )
    pre_commit = hooks_dir / "pre-commit"
    pre_commit.write_text(wrapper, encoding="utf-8")
    os.chmod(pre_commit, 0o755)
    return hook_dst


def _run_hook(repo_path, hook_path):
    """Invoke the installed hook script directly and return the result."""
    return subprocess.run(
        [sys.executable, str(hook_path)],
        cwd=repo_path,
        capture_output=True,
        text=True,
    )


def _commit_plan(repo_path, content):
    """Write approved-plan.txt and commit it to HEAD."""
    (repo_path / "approved-plan.txt").write_text(content, encoding="utf-8")
    _run(["git", "add", "approved-plan.txt"], cwd=repo_path, check=True)
    _run(["git", "commit", "-m", "commit approved plan"], cwd=repo_path, check=True)


def _read_report_entries(repo_path):
    """Read all JSONL report entries from $(git rev-parse --git-dir)/iris-plan-reports.log."""
    git_dir_raw = _run(["git", "rev-parse", "--git-dir"], cwd=repo_path, check=True).stdout.strip()
    git_dir = Path(git_dir_raw) if Path(git_dir_raw).is_absolute() else (repo_path / git_dir_raw)
    log_path = git_dir / REPORT_LOG_NAME
    assert log_path.is_file(), f"Expected report log at {log_path}"
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert lines, f"Report log at {log_path} is empty"
    return [json.loads(line) for line in lines]


def _assert_report(repo_path, result, *, path, plan_source, plan_state, worktree_divergence, listed, not_listed):
    """Assert exit 0, stderr report fields, and structured log entry accuracy."""
    assert result.returncode == 0, f"Hook must never block; got {result.returncode}, stderr={result.stderr!r}"
    assert f"path={path}" in result.stderr
    assert f"plan_source={plan_source}" in result.stderr
    assert f"plan_state={plan_state}" in result.stderr
    assert f"worktree_divergence={worktree_divergence}" in result.stderr
    for item in listed + not_listed:
        assert item in result.stderr

    entries = _read_report_entries(repo_path)
    entry = entries[-1]
    assert entry["path"] == path
    assert entry["plan_source"] == plan_source
    assert entry["plan_state"] == plan_state
    assert entry["worktree_divergence"] == worktree_divergence
    assert entry["listed"] == sorted(listed)
    assert entry["not_listed"] == sorted(not_listed)
    expected_coverage = {f: "listed" for f in listed}
    expected_coverage.update({f: "not_listed" for f in not_listed})
    assert entry["coverage"] == expected_coverage
    assert entry["timestamp_utc"].endswith("Z")
    return entry


@pytest.fixture
def repo(tmp_path):
    _init_repo(tmp_path)
    return tmp_path


def test_hook_installed_and_executable(repo):
    """The pre-commit entrypoint is installed and executable."""
    hook_path = _install_hook(repo)
    pre_commit = repo / ".git" / "hooks" / "pre-commit"
    assert pre_commit.is_file()
    assert os.access(pre_commit, os.X_OK)
    assert hook_path.is_file()


def test_listed_file_reports_head_covered(repo):
    """P1: staged listed file with unchanged HEAD plan exits 0 and reports covered."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "listed.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "listed.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_covered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="none",
        listed=["listed.txt"],
        not_listed=[],
    )


def test_unlisted_file_reports_head_uncovered(repo):
    """P2: staged unlisted file with unchanged HEAD plan exits 0 and reports uncovered."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_uncovered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="none",
        listed=[],
        not_listed=["unlisted.txt"],
    )


def test_unstaged_plan_edit_reports_uncovered_and_divergence(repo):
    """P3: unstaged worktree edit adding unlisted.txt exits 0; reports uncovered + unstaged_edit."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("listed.txt\nunlisted.txt\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_uncovered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="unstaged_edit",
        listed=[],
        not_listed=["unlisted.txt"],
    )


def test_unstaged_plan_deletion_reports_uncovered_and_divergence(repo):
    """P4: unstaged worktree deletion of approved-plan.txt exits 0; reports uncovered + unstaged_deletion."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").unlink()
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_uncovered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="unstaged_deletion",
        listed=[],
        not_listed=["unlisted.txt"],
    )


def test_staged_plan_with_new_file_reports_staged_covered(repo):
    """P5: staging an updated plan listing newfile.txt exits 0 and reports staged plan covered."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "newfile.txt").write_text("x\n", encoding="utf-8")
    (repo / "approved-plan.txt").write_text("listed.txt\nnewfile.txt\n", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt", "newfile.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="staged_plan_covered",
        plan_source="staged",
        plan_state="active",
        worktree_divergence="none",
        listed=["approved-plan.txt", "newfile.txt"],
        not_listed=[],
    )


def test_staged_comment_only_plan_reports_state_and_uncovered(repo):
    """P6: staging a comment-only plan edit exits 0; staged blob governs, names comment_only, marks unlisted."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("listed.txt\n# comment only\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="staged_plan_uncovered",
        plan_source="staged",
        plan_state="comment_only",
        worktree_divergence="none",
        listed=["approved-plan.txt"],
        not_listed=["unlisted.txt"],
    )


def test_staged_empty_plan_reports_state_and_uncovered(repo):
    """P7: staging a 0-byte plan exits 0; staged blob governs, names empty, marks unlisted."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="staged_plan_uncovered",
        plan_source="staged",
        plan_state="empty",
        worktree_divergence="none",
        listed=["approved-plan.txt"],
        not_listed=["unlisted.txt"],
    )


def test_plan_staged_for_deletion_reports_without_blocking(repo):
    """P8: staging approved-plan.txt for deletion exits 0 and names staged_plan_deletion."""
    _commit_plan(repo, "listed.txt\n")
    _run(["git", "rm", "approved-plan.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="staged_plan_deletion",
        plan_source="none",
        plan_state="staged_deletion",
        worktree_divergence="none",
        listed=[],
        not_listed=["approved-plan.txt"],
    )


def test_directory_boundary_reports_sibling_prefix_uncovered(repo):
    """P9: directory entry graph/ does not match graphify-out/sub/a.json; exits 0 and reports uncovered."""
    _commit_plan(repo, "graph/\n")
    target = repo / "graphify-out" / "sub" / "a.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("{}\n", encoding="utf-8")
    _run(["git", "add", "graphify-out/sub/a.json"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_uncovered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="none",
        listed=[],
        not_listed=["graphify-out/sub/a.json"],
    )


def test_no_plan_file_reports_no_plan(repo):
    """P10: with no approved-plan.txt staged or in HEAD, exits 0 and reports no_plan."""
    (repo / "anything.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "anything.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="no_plan",
        plan_source="none",
        plan_state="absent",
        worktree_divergence="none",
        listed=[],
        not_listed=["anything.txt"],
    )


def test_unstaged_plan_deletion_with_listed_file_reports_head_covered_and_divergence(repo):
    """P11: unstaged plan deletion with HEAD-listed file exits 0; reports covered by HEAD + unstaged_deletion."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").unlink()
    (repo / "listed.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "listed.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_covered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="unstaged_deletion",
        listed=["listed.txt"],
        not_listed=[],
    )


def test_unstaged_plan_entry_removal_with_listed_file_reports_head_covered_and_edit_divergence(repo):
    """P11 companion: unstaged removal of listed.txt from worktree plan exits 0; covered by HEAD + unstaged_edit."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("", encoding="utf-8")
    (repo / "listed.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "listed.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="head_plan_covered",
        plan_source="head",
        plan_state="active",
        worktree_divergence="unstaged_edit",
        listed=["listed.txt"],
        not_listed=[],
    )


def test_staged_empty_plan_alone_reports_empty_and_covered(repo):
    """Staging a 0-byte approved-plan.txt alone exits 0 and reports empty + covered."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="staged_plan_covered",
        plan_source="staged",
        plan_state="empty",
        worktree_divergence="none",
        listed=["approved-plan.txt"],
        not_listed=[],
    )


def test_untracked_worktree_plan_reports_no_plan_and_divergence(repo):
    """With no plan in HEAD or index, an untracked worktree plan does not govern and is flagged as divergence."""
    (repo / "approved-plan.txt").write_text("listed.txt\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    _assert_report(
        repo,
        result,
        path="no_plan",
        plan_source="none",
        plan_state="absent",
        worktree_divergence="untracked_worktree_plan",
        listed=[],
        not_listed=["unlisted.txt"],
    )
