#!/usr/bin/env python3
"""test_croissant.py - data/cases.csv and croissant.json are up to date: `tools/make_croissant.py` gives the same files.

  python evaluator/tests/test_croissant.py

The test runs tools/make_croissant.py from the root of the repository, compares the two files it writes with the files that are there (line endings ignored), and puts the old files back, so it changes nothing. It fails when a case, a case file, the version, the DOI or the date of CITATION.cff changed and make_croissant.py was not run again. The test needs no package.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILES = ["data/cases.csv", "croissant.json"]


def read_bytes(path):
    """The bytes of the file at `path` (relative to the root), or None if it does not exist."""
    full = os.path.join(ROOT, path)
    if not os.path.isfile(full):
        return None
    with open(full, "rb") as f:
        return f.read()


def normal(data):
    """`data` with CRLF line endings turned into LF, so a Windows checkout compares equal."""
    return None if data is None else data.replace(b"\r\n", b"\n")


def main():
    """Regenerate the two files, compare them with the old ones, restore the old ones; exit code 1 if they differ."""
    old = {p: read_bytes(p) for p in FILES}
    try:
        run = subprocess.run([sys.executable, "-B", "tools/make_croissant.py"], cwd=ROOT, capture_output=True, text=True)
        if run.returncode != 0:
            print("tools/make_croissant.py failed:\n" + run.stdout + run.stderr)
            sys.exit(1)
        new = {p: read_bytes(p) for p in FILES}
    finally:
        for p, data in old.items():
            full = os.path.join(ROOT, p)
            if data is None:
                if os.path.isfile(full):
                    os.remove(full)
            else:
                with open(full, "wb") as f:
                    f.write(data)
    stale = [p for p in FILES if normal(old[p]) != normal(new[p])]
    for p in stale:
        print("%s is not up to date" % p)
    if stale:
        print("Run  python tools/make_croissant.py  and commit the two files.")
        sys.exit(1)
    print("all ok: data/cases.csv and croissant.json are what tools/make_croissant.py writes")


if __name__ == "__main__":
    main()
