#!/usr/bin/env python3
"""test_docstrings.py - every module and every public function of evaluator/ (without tests/) and tools/ (without claude_skills/) has a docstring.

  python evaluator/tests/test_docstrings.py

A function is public when its name does not start with an underscore. Functions inside a function count (their name is the one that is tested). The test needs no package.
"""
import ast
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCOPE = ["evaluator/*.py", "evaluator/engine/*.py", "evaluator/calibration/*.py", "tools/*.py", "tools/t1/*.py"]


def missing_docstrings(path):
    """The module and the public functions of the file at `path` that have no docstring, as a list of names."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = [] if ast.get_docstring(tree) else ["<module>"]
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_") and not ast.get_docstring(node):
            out.append("%s (line %d)" % (node.name, node.lineno))
    return out


def main():
    """Check every file of the scope and print what is missing; exit code 1 if anything is."""
    bad = {}
    n_files = 0
    for pattern in SCOPE:
        for path in sorted(glob.glob(os.path.join(ROOT, pattern))):
            if ".pre_" in os.path.basename(path):      # a dated backup of an author's working copy, not part of the code
                continue
            n_files += 1
            m = missing_docstrings(path)
            if m:
                bad[os.path.relpath(path, ROOT)] = m
    for f, m in bad.items():
        print("%s: %s" % (f, ", ".join(m)))
    if bad:
        sys.exit(1)
    print("all ok: %d files, every module and public function has a docstring" % n_files)


if __name__ == "__main__":
    main()
