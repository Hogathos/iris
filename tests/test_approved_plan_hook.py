"""Tests for the approved-plan pre-commit hook (hooks/iris-check-plan.py).

The hook blocks a commit when any staged file is missing from
approved-plan.txt, unless approved-plan.txt itself is staged in the same
commit (the escape hatch), or no approved-plan.txt exists (no plan gate).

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
    """A staged file missing from approved-plan.txt blocks the commit."""
    (repo / "approved-plan.txt").write_text("listed.txt\n", encoding="utf-8")
    (repo / "unlisted.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "unlisted.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "unlisted.txt" in result.stderr
    assert "approved-plan.txt" in result.stderr


def test_listed_file_passes(repo):
    """A staged file listed in approved-plan.txt commits cleanly."""
    (repo / "approved-plan.txt").write_text("listed.txt\n", encoding="utf-8")
    (repo / "listed.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "listed.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_plan_staged_escape_hatch(repo):
    """Staging approved-plan.txt alongside a new file passes the check."""
    (repo / "approved-plan.txt").write_text("listed.txt\n", encoding="utf-8")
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
    """With no approved-plan.txt, no plan gate applies and the check passes."""
    (repo / "anything.txt").write_text("x\n", encoding="utf-8")
    _run(["git", "add", "anything.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode == 0, result.stderr


def test_plan_staged_for_deletion_blocked(repo):
    """Staging approved-plan.txt for deletion blocks the commit."""
    (repo / "approved-plan.txt").write_text("listed.txt\n", encoding="utf-8")
    _run(["git", "add", "approved-plan.txt"], cwd=repo, check=True)
    _run(["git", "commit", "-m", "add plan"], cwd=repo, check=True)
    _run(["git", "rm", "--cached", "approved-plan.txt"], cwd=repo, check=True)
    hook_path = _install_hook(repo)
    result = _run_hook(repo, hook_path)
    assert result.returncode != 0
    assert "approved-plan.txt" in result.stderr
