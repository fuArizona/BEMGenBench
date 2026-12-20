#!/usr/bin/env python3
"""validation_agreement.py - agreement of the evaluator with two human judges (docs/validation_protocol.md).

  python tools/validation_agreement.py --key validation/sample_key.csv --judge1 j1.csv --judge2 j2.csv [--settled settled.csv] [--out agreement.md]

The judge files are `sample_for_judges.csv` with the column `judge_verdict` filled (`same` or `different`; a `reason` is welcome). `settled.csv` has the
columns `id`, `verdict` for the pairs on which the judges disagree (a third person or a discussion). Without it a pair with two different verdicts is left out of the
comparison with the evaluator and counted.

Reports: the agreement and Cohen's kappa of judge 1 and judge 2; the agreement and Cohen's kappa of the evaluator with the settled human verdict, with the 95 %
Wilson interval of the agreement, for the whole sample and for every stratum; the confusion table; and the pairs on which the evaluator and the settled verdict
differ (id, stratum, both verdicts), so that each can be explained. Standard library only.
"""
import argparse
import csv
import math
import sys

LABELS = ("same", "different")


def read_verdicts(path, col):
    """The verdicts of the file `path` as {id: verdict} (column `col`, lower case); a value other than `same` or `different` is an error."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            v = (r.get(col) or "").strip().lower()
            if v not in LABELS:
                sys.exit("%s: pair %s has the verdict %r (it must be `same` or `different`)" % (path, r.get("id"), r.get(col)))
            out[r["id"]] = v
    return out


def kappa(a, b):
    """Cohen's kappa of two lists of verdicts of the same pairs (None when the chance agreement is 1)."""
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in LABELS)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def wilson(k, n, z=1.96):
    """The 95 % Wilson score interval of a share of `k` in `n` (a pair of fractions)."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def fmt(x):
    """A fraction as a percentage with one decimal, `-` for None."""
    return "-" if x is None else "%.1f %%" % (100 * x)


def main():
    """Compute the agreement figures from the files and print (and write) the report."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--key", required=True)
    ap.add_argument("--judge1", required=True)
    ap.add_argument("--judge2", required=True)
    ap.add_argument("--settled")
    ap.add_argument("--out")
    a = ap.parse_args()
    key = {}
    with open(a.key, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            key[r["id"]] = r
    j1, j2 = read_verdicts(a.judge1, "judge_verdict"), read_verdicts(a.judge2, "judge_verdict")
    settled = read_verdicts(a.settled, "verdict") if a.settled else {}
    ids = [i for i in key if i in j1 and i in j2]
    if len(ids) != len(key):
        sys.exit("the judges have %d of the %d pairs of the key" % (len(ids), len(key)))
    L = []
    k12 = kappa([j1[i] for i in ids], [j2[i] for i in ids])
    ag12 = sum(j1[i] == j2[i] for i in ids) / len(ids)
    L.append("Pairs: %d. Judge 1 and judge 2: agreement %s, Cohen's kappa %s." % (len(ids), fmt(ag12), "-" if k12 is None else "%.3f" % k12))
    human, undecided = {}, []
    for i in ids:
        if j1[i] == j2[i]:
            human[i] = j1[i]
        elif i in settled:
            human[i] = settled[i]
        else:
            undecided.append(i)
    L.append("Settled human verdicts: %d (agreed %d, settled by a third person %d); disputed and not settled: %d (left out below)." % (
        len(human), sum(j1[i] == j2[i] for i in ids), len(human) - sum(j1[i] == j2[i] for i in ids), len(undecided)))
    L += ["", "| Stratum | Pairs | Agreement evaluator - human | 95 % interval | Cohen's kappa |", "|---|---|---|---|---|"]
    strata = sorted({key[i]["stratum"] for i in human})
    wrong = []
    for name in ["all"] + strata:
        sel = [i for i in human if name == "all" or key[i]["stratum"] == name]
        ev, hu = [key[i]["evaluator_verdict"] for i in sel], [human[i] for i in sel]
        k = sum(x == y for x, y in zip(ev, hu))
        lo, hi = wilson(k, len(sel))
        kp = kappa(ev, hu)
        L.append("| %s | %d | %s | %s to %s | %s |" % (name, len(sel), fmt(k / len(sel) if sel else None), fmt(lo), fmt(hi), "-" if kp is None else "%.3f" % kp))
    conf = {(e, h): 0 for e in LABELS for h in LABELS}
    for i in human:
        conf[(key[i]["evaluator_verdict"], human[i])] += 1
        if key[i]["evaluator_verdict"] != human[i]:
            wrong.append(i)
    L += ["", "Confusion (rows: evaluator, columns: human):", "", "| | human: same | human: different |", "|---|---|---|",
          "| evaluator: same | %d | %d |" % (conf[("same", "same")], conf[("same", "different")]),
          "| evaluator: different | %d | %d |" % (conf[("different", "same")], conf[("different", "different")])]
    L += ["", "Pairs on which the evaluator and the human verdict differ (explain each in the report):", ""]
    L += ["- %s (%s): evaluator %s, human %s" % (i, key[i]["stratum"], key[i]["evaluator_verdict"], human[i]) for i in wrong] or ["- none"]
    text = "\n".join(L)
    print(text)
    if a.out:
        open(a.out, "w", encoding="utf-8", newline="\n").write(text + "\n")


if __name__ == "__main__":
    main()
