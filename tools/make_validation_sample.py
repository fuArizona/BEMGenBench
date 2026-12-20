#!/usr/bin/env python3
"""make_validation_sample.py - draw the sample of field comparisons that two people judge, to validate the evaluator against human judgement (docs/validation_protocol.md).

  python tools/make_validation_sample.py --run <folder of IDFs> [--run <folder> ...] [--cases a,b,c,d] [--n 200] [--seed 1] --out validation/

Every <folder> holds the IDFs of one system, `<case_id>.idf` (a run folder of tools/run_*.py). For every chosen case the candidate is scored by the
evaluator in this process (without EnergyPlus, so nothing is run) and every comparison of an ordinary field of an object that the evaluator makes is
recorded: the class and object, the field, the value of the reference, the value of the candidate and the verdict of the evaluator (same or not). This
is read from the engine, which is not changed (the function that books a comparison is wrapped here and only records). Not recorded: the units that the
evaluator compares as a whole and not field by field (schedules by hourly values, loads per m2, geometry totals, HVAC by system type, equivalences); they
are listed in the protocol and are not part of this sample.

The sample is stratified by the verdict of the evaluator and the kind of the field: same / different with a number, same / different with a text, the
candidate blank and the evaluator says missing, the candidate blank and the evaluator says same (the schema default). Each stratum gets the same share
of N (all of it if it has fewer), spread over the cases and the systems; the draw is seeded.

Writes to --out:
  sample_for_judges.csv   id, case, class, object, field, reference, candidate, judge_verdict, reason: this is what the judges see (NO verdict of the evaluator)
  sample_key.csv          id, system, stratum, evaluator_verdict: for validation_agreement.py only; do not give it to the judges
"""
import argparse
import csv
import io
import os
import random
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for sub in ("evaluator", os.path.join("evaluator", "engine")):
    sys.path.insert(0, os.path.join(ROOT, sub))
import evaluate  # noqa: E402
import idf_doc_compare  # noqa: E402
import idf_values as V  # noqa: E402
import kvor_doc  # noqa: E402

STRATA = ["same_number", "same_text", "different_number", "different_text", "missing", "same_default"]


def stratum_of(ok, ref, cand):
    """The stratum of one comparison: the verdict of the evaluator (`ok`) and the kind of the values (number, text, or a blank candidate)."""
    if V.is_blank(cand):
        return "same_default" if ok else "missing"
    kind = "number" if V.as_number(ref) is not None and V.as_number(cand) is not None else "text"
    return ("same_" if ok else "different_") + kind


class InProcessRun:
    """Stands in for the `subprocess` module of evaluate.py: the call of the engine (idf_doc_compare.py) is made in this process, so that its comparisons can be recorded; any other command is run as usual."""

    def __getattr__(self, name):
        """Everything else of the subprocess module (constants, classes) is passed on."""
        import subprocess
        return getattr(subprocess, name)

    @staticmethod
    def run(cmd, *args, **kw):
        """Run `cmd`: the engine in this process (its output is captured), another command with the real subprocess.run."""
        import subprocess
        if len(cmd) > 2 and os.path.abspath(cmd[1]) == os.path.abspath(evaluate.ENGINE):
            buf = io.StringIO()
            old = sys.stdout
            sys.stdout = buf
            try:
                code = idf_doc_compare.main(cmd[2:])
            finally:
                sys.stdout = old
            return subprocess.CompletedProcess(cmd, code or 0, buf.getvalue(), "")
        return subprocess.run(cmd, *args, **kw)


def record_case(case_dir, idf):
    """Score `idf` against the case in `case_dir` with the evaluator (no EnergyPlus run) and return the comparisons that were booked, as dicts."""
    rows = []
    orig = kvor_doc._book

    def spy(ok, r, k, v, cv, row, losses):
        """Record one comparison of an ordinary field, then book it as the engine does."""
        rows.append(dict(ok=bool(ok), cls=r["cls"], object=r.get("name") or r.get("identity") or r["key_prefix"], field=k, reference=v, candidate=cv))
        return orig(ok, r, k, v, cv, row, losses)

    kvor_doc._book = spy
    evaluate.subprocess = InProcessRun()
    try:
        with tempfile.TemporaryDirectory() as tmp, open(os.devnull, "w") as dn:
            old = sys.stdout
            sys.stdout = dn
            try:
                evaluate.main(["--case", case_dir, "--candidate", idf, "--out", tmp, "--no-run"])
            finally:
                sys.stdout = old
    finally:
        kvor_doc._book = orig
        import subprocess
        evaluate.subprocess = subprocess
    return rows


def main():
    """Draw the stratified sample and write the two files."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", action="append", required=True, help="a folder of IDFs `<case_id>.idf` of one system (repeat the option for more systems)")
    ap.add_argument("--cases", help="comma separated case ids (default: all cases that every folder has)")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cases = a.cases.split(",") if a.cases else sorted(c for c in os.listdir(os.path.join(ROOT, "cases")) if all(os.path.isfile(os.path.join(r, c + ".idf")) for r in a.run))
    if not cases:
        sys.exit("no case that every folder has an IDF for")
    pool = {s: [] for s in STRATA}
    for run in a.run:
        system = os.path.basename(os.path.normpath(run))
        for c in cases:
            idf = os.path.join(run, c + ".idf")
            if not os.path.isfile(idf):
                continue
            for x in record_case(os.path.join(ROOT, "cases", c), idf):
                x.update(case=c, system=system)
                pool[stratum_of(x["ok"], x["reference"], x["candidate"])].append(x)
            print("recorded", system, c, flush=True)
    rng = random.Random(a.seed)
    # the quota of a stratum is N / 6; what a small stratum cannot fill is given to the others, in turn
    groups = {}
    for s in STRATA:
        rng.shuffle(pool[s])
        by_case = {}
        for x in pool[s]:
            by_case.setdefault((x["system"], x["case"]), []).append(x)
        groups[s] = list(by_case.values())         # round robin over the cases and systems
    quota = {s: a.n // len(STRATA) for s in STRATA}
    taken = {s: [] for s in STRATA}
    while True:
        for s in STRATA:
            while len(taken[s]) < quota[s] and any(groups[s]):
                for g in groups[s]:
                    if g and len(taken[s]) < quota[s]:
                        taken[s].append(g.pop())
        short = a.n - sum(len(v) for v in taken.values())
        open_ = [s for s in STRATA if any(groups[s])]
        if short <= 0 or not open_:
            break
        for k, s in enumerate(open_):
            quota[s] += short // len(open_) + (1 if k < short % len(open_) else 0)
    chosen = [(s, x) for s in STRATA for x in taken[s]]
    rng.shuffle(chosen)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "sample_for_judges.csv"), "w", encoding="utf-8", newline="") as f, open(os.path.join(a.out, "sample_key.csv"), "w", encoding="utf-8", newline="") as g:
        w = csv.writer(f, lineterminator="\n")
        k = csv.writer(g, lineterminator="\n")
        w.writerow(["id", "case", "class", "object", "field", "reference", "candidate", "judge_verdict", "reason"])
        k.writerow(["id", "system", "stratum", "evaluator_verdict"])
        for i, (s, x) in enumerate(chosen, 1):
            pid = "p%03d" % i
            w.writerow([pid, x["case"], x["cls"], x["object"], x["field"], x["reference"], "" if x["candidate"] is None else x["candidate"], "", ""])
            k.writerow([pid, x["system"], s, "same" if x["ok"] else "different"])
    print("pool:", {s: len(pool[s]) for s in STRATA})
    print("sample: %d pairs -> %s" % (len(chosen), a.out))


if __name__ == "__main__":
    main()
