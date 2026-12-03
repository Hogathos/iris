"""Build a status report from git state in the prompts/*-status.md shape.

Reads the current branch, recent commits, and changed files, then
writes a report with the sections other status files use: what was
built, what was verified, what is still open. The agent still writes
the judgments by hand; this only fills the mechanical git facts.

Usage:
    python tools/gen-status-report.py [output] [--prompt NAME]
        [--agent NAME] [--state STATE]

Without output, the report goes to prompts/<prompt>-status.md when
--prompt names a prompt file, else prompts/gen-scaffolds-status.md.
The written path is printed.
"""

import argparse
import datetime
import os
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_AGENT = "muse"

REPORT = """Agent: {agent}

Prompt: {prompt}

Started: {started}

Last updated: {updated}

State: {state}

Branch: {branch}

Recent commits:
{commits}

Changed files:
{changed}

What was built:
- TODO: say what changed.

What was verified:
- TODO: say what the checks proved.

Still open:
- TODO: say what stays open.
"""


def run_git(*args):
    """Run git and return stdout, or None when git cannot answer.

    A nonzero exit means no answer, even when stdout is empty: an
    empty status from a failed git call must read 'unknown', never
    '(clean)'.
    """
    try:
        out = subprocess.run(
            ["git"] + list(args),
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip()


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", help="where to write the report")
    parser.add_argument("--prompt", default="gen-scaffolds-prompt.md", help="prompt file name recorded in the report")
    parser.add_argument("--agent", default=DEFAULT_AGENT, help="agent name recorded in the report")
    parser.add_argument("--state", default="in_progress", help="state recorded in the report")
    return parser


def default_output(prompt):
    """Pick the caller's status file from the prompt name."""
    base = os.path.basename(prompt)
    if base.endswith("-prompt.md"):
        base = base[: -len("-prompt.md")] + "-status.md"
    elif base.endswith(".md"):
        base = base[: -len(".md")] + "-status.md"
    else:
        base = base + "-status.md"
    return os.path.join(ROOT, "prompts", base)


def main(argv=None):
    args = build_parser().parse_args(argv)
    branch = run_git("branch", "--show-current") or "unknown"
    log = run_git("log", "--oneline", "-10")
    commits = "\n".join("  " + line for line in log.splitlines()) if log else "  unknown"
    status = run_git("status", "--porcelain")
    if status is None:
        changed = "  unknown"
    elif status:
        changed = "\n".join("  " + line for line in status.splitlines())
    else:
        changed = "  (clean)"
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    body = REPORT.format(
        agent=args.agent,
        prompt=os.path.basename(args.prompt),
        started=now,
        updated=now,
        state=args.state,
        branch=branch,
        commits=commits,
        changed=changed,
    )
    path = args.output or default_output(args.prompt)
    if not os.path.isabs(path):
        path = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(body)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
