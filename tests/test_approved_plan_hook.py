"""Tests for the approved-plan pre-commit hook (hooks/iris-check-plan.py).

The hook compares every staged file against the governing approved plan:
the staged ``approved-plan.txt`` blob when the plan is staged (non-deletion),
or ``HEAD:approved-plan.txt`` otherwise. The working tree is never read.
Staging ``approved-plan.txt`` for deletion blocks the commit, and a repo with
no ``approved-plan.txt`` staged or in ``HEAD`` has no active plan gate.

Each test builds a fresh temporary git repo, stages files, installs the
hook as .git/hooks/pre-commit (a shell wrapper invoking
hooks/iris-check-plan.py with the test's Python interpreter, mirroring
hooks/install.py), and invokes the hook script directly, asserting on its
exit code and stderr. The hook is installed after the last `git add`
because some sandboxes move .git/hooks aside whenever a git command runs;
invoking the hook directly (not through `git commit`) keeps the installed
hook in place for the invocation. The hook's exit code is the block
mechanism (git blocks the commit when the hook exits non-zero), so
asserting on it is equivalent to asserting on the block. A separate test
asserts the pre-commit entrypoint is installed and executable.
"""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_SRC = REPO_ROOT / "hooks" / "iris-check-plan.py"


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


def test_unlisted_file_blocked(repo):
    """P2: a staged file missing from HEAD:approved-plan.txt blocks the commit."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "unlisted.txt" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_listed_file_passes(repo):
    """P1: a staged file listed in HEAD:approved-plan.txt commits cleanly."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "listed.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "listed.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_plan_staged_escape_hatch(repo):
    """P5: staging an updated approved-plan.txt that lists the new file passes."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "newfile.txt").write_text("x\n", encoding="utf-8")
    # Update the plan to include the new file, and stage both.
    (repo / "approved-plan.txt").write_text("listed.txt\nnewfile.txt\n", encoding="utf-8")
    _run(
        ["git", "add", "approved-plan.txt", "newfile.txt"],
        cwd=repo,
        check=True,
    )
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_no_plan_file_passes(repo):
    """P10: with no approved-plan.txt staged or in HEAD, no plan gate applies."""
    (repo / "anything.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "anything.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_plan_staged_for_deletion_blocked(repo):
    """P8: staging approved-plan.txt for deletion blocks the commit."""
    _commit_plan(repo, "listed.txt\n")
    _run(["git", "rm", "--cached", "approved-plan.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "approved-plan.txt" in result.stderr


def test_directory_boundary_blocks_sibling_prefix(repo):
    """P9: directory entry graph/ must not match graphify-out/sub/a.json."""
    _commit_plan(repo, "graph/\n")
    target = repo / "graphify-out" / "sub" / "a.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("{}\n", encoding="utf-8")
    _run(["git", "add", "graphify-out/sub/a.json"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "graphify-out/sub/a.json" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_unstaged_plan_edit_cannot_approve_file(repo):
    """P3: unstaged worktree edit adding unlisted.txt must not govern the commit."""
    _commit_plan(repo, "listed.txt\n")
    # Edit approved-plan.txt in the worktree only; do not stage it.
    (repo / "approved-plan.txt").write_text("listed.txt\nunlisted.txt\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "unlisted.txt" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_unstaged_plan_deletion_cannot_disable_gate(repo):
    """P4: unstaged worktree deletion of approved-plan.txt must not disable HEAD plan."""
    _commit_plan(repo, "listed.txt\n")
    # Delete approved-plan.txt in the worktree only; HEAD still holds it.
    (repo / "approved-plan.txt").unlink()
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "unlisted.txt" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_staged_comment_only_plan_blocks_unlisted_file(repo):
    """P6: staging a comment-only edit to approved-plan.txt must not allow unlisted files."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("listed.txt\n# comment only\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "unlisted.txt" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_staged_empty_plan_blocks_unlisted_file(repo):
    """P7: staging an empty (0-byte) approved-plan.txt must not allow unlisted files."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "unlisted.txt" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_unstaged_plan_removal_does_not_block_head_listed_file(repo):
    """P11: unstaged removal of listed.txt from worktree plan does not un-approve HEAD entry."""
    _commit_plan(repo, "listed.txt\n")
    # Remove listed.txt in worktree only; HEAD:approved-plan.txt still lists it.
    (repo / "approved-plan.txt").write_text("", encoding="utf-8")
    (repo / "listed.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "listed.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_staged_empty_plan_alone_passes(repo):
    """Emptying and staging approved-plan.txt alone is a valid single-purpose commit."""
    _commit_plan(repo, "listed.txt\n")
    (repo / "approved-plan.txt").write_text("", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_untracked_worktree_plan_does_not_gate(repo):
    """With no plan in HEAD or index, an untracked worktree plan does not gate commits."""
    (repo / "approved-plan.txt").write_text("listed.txt\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr
