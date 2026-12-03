"""Scaffold a new pytest test file with the repo's standard skeleton.

Only the mechanical part is generated: module docstring, imports,
one TestCase class, and one stub method per requested test name.
The agent still writes the test logic by hand. Each stub fails
until it is written, so a fresh scaffold never looks green.

Usage:
    python tools/gen-test.py <module> [test_name ...] [--force]

<module> is the short name, with or without the test_ prefix and
with or without the .py suffix. The file lands at
tests/test_<module>.py. Without test names, one test_placeholder
stub is written. --force (or --overwrite) allows overwriting an
existing file. The created path is printed.
"""

import argparse
import os
import re
import sys


TESTS_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))

SKELETON = '''"""{title} tests (scaffold).

TODO: say what this pins before writing logic. Test-first:
Charles reviews the test before implementation.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class {class_name}(unittest.TestCase):
{methods}

if __name__ == "__main__":
    unittest.main()
'''

METHOD = """    def {name}(self):
        self.fail("TODO: write the test")
"""


def normalize_module(raw):
    """Turn user input into the short module stem for tests/test_<stem>.py."""
    name = raw.strip()
    if name.endswith(".py"):
        name = name[:-3]
    if "/" in name or "\\\\" in name:
        name = os.path.splitext(os.path.basename(name))[0]
    if name.startswith("test_"):
        name = name[len("test_") :]
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ValueError("module name must be a Python identifier: %r" % raw)
    return name


def normalize_test(raw):
    """Turn user input into a valid test_ method name."""
    name = raw.strip()
    if not name.startswith("test_"):
        name = "test_" + name
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ValueError("test name must be a Python identifier: %r" % raw)
    return name


def class_name_for(stem):
    """Convert a stem like bridge_app_slice1 to BridgeAppSlice1Test."""
    return "".join(part[:1].upper() + part[1:] for part in stem.split("_")) + "Test"


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", help="test module name, e.g. bridge_app_slice1")
    parser.add_argument("tests", nargs="*", help="optional test function names")
    parser.add_argument(
        "--force", "--overwrite", dest="force", action="store_true", help="overwrite the file if it already exists"
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        stem = normalize_module(args.module)
        names = [normalize_test(t) for t in args.tests] or ["test_placeholder"]
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    seen = set()
    unique = []
    for name in names:
        if name not in seen:
            seen.add(name)
            unique.append(name)
    title = stem.replace("_", " ")
    title = title[:1].upper() + title[1:]
    body = SKELETON.format(
        title=title,
        class_name=class_name_for(stem),
        methods="\n\n".join(METHOD.format(name=n).rstrip("\n") for n in unique),
    )
    path = os.path.join(TESTS_DIR, "test_%s.py" % stem)
    if os.path.exists(path) and not args.force:
        print("error: %s exists (pass --force to overwrite)" % path, file=sys.stderr)
        return 1
    os.makedirs(TESTS_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(body)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
