#!/usr/bin/env python3
"""validation_agreement.py - agreement of the evaluator with two human judges (docs/validation_protocol.md).

  python tools/validation_agreement.py --key validation/key --judge1 judge1_step1.xlsx --judge2 judge2_step1.xlsx [--disputed disputed.xlsx]
  python tools/validation_agreement.py --key validation/key --judge1 judge1_step1.xlsx --judge2 judge2_step1.xlsx --settled disputed.xlsx --out validation/agreement_step1.md

--key        the folder with sample_key.csv and strata.csv of make_validation_sample.py
--judge1/2   the filled workbooks of the two judges, of the same step (run the tool once for each step)
--disputed   write a workbook with the pairs on which the judges differ or one of them cannot tell, without their answers, for a third person
--settled    that workbook, filled by the third person

The answers are `same`, `different` or `cannot tell` (also in Chinese). A pair without an answer is an error. `cannot tell` is counted and left out of the agreement.

Reports: the answers of each judge; the agreement and Cohen's kappa of the two judges; the agreement of the evaluator with each judge and with the settled verdict
(the answer on which the judges agree, else the one of the third person), with the 95 % Wilson interval and kappa. The sample takes some kinds of pairs more often than they
occur, so the agreement is also given weighted by the scored keys of each stratum (interval: the Wilson intervals of the strata combined by the MOVER method);
the pairs that are written the same in both files are left out there: they are the same by definition and only show whether a judge was attentive. Then the strata,
the confusion table and the pairs on which the evaluator and the settled verdict differ, with the reasons of the judges. Needs openpyxl.
"""
import argparse
import csv
import math
import os
import sys

from openpyxl import load_workbook

ANSWERS = {"same": "same", "different": "different", "cannot tell": "cannot tell", "相同": "same", "不同": "different", "无法判断": "cannot tell"}
LABELS = ("same", "different")
COL_ANSWER, COL_REASON, COL_ID = 12, 13, 14


def read_answers(path):
    """The answers of the workbook `path` (its last sheet) as {id: (answer, reason)}; stops with the row numbers when an answer is missing or unknown."""
    ws = load_workbook(path, data_only=True).worksheets[-1]
    out, bad = {}, []
    for row in ws.iter_rows(min_row=2):
        pid = row[COL_ID - 1].value
        if not pid:
            continue
        v = ANSWERS.get(str(row[COL_ANSWER - 1].value or "").strip().lower())
        if v is None:
            bad.append(str(row[0].value))
        out[pid] = (v, str(row[COL_REASON - 1].value or "").strip())
    if bad:
        sys.exit("%s: %d pairs without a valid answer (No. %s)" % (path, len(bad), ", ".join(bad[:20]) + (" ..." if len(bad) > 20 else "")))
    return out


def kappa(a, b):
    """Cohen's kappa of two lists of verdicts of the same pairs (None when it is not defined)."""
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in LABELS)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def wilson(k, n, z=1.96):
    """The 95 % Wilson score interval of a share of `k` in `n` (a pair of fractions)."""
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def weighted(per, weights):
    """The agreement weighted by the scored keys: `per` = {stratum: (agreeing, decided)}. The strata of values that are written the same are left out.
    Returns (share, low, high, strata without a decided pair)."""
    weights = {s: w for s, w in weights.items() if not s.endswith("_identical")}
    use = {s: per[s] for s in weights if weights[s] and per.get(s, (0, 0))[1]}
    empty = [s for s in weights if weights[s] and s not in use]
    total = sum(weights[s] for s in use)
    if not total:
        return None, None, None, empty
    est = lo = hi = 0.0
    for s, (k, n) in use.items():
        w, p, (l, u) = weights[s] / total, k / n, wilson(k, n)
        est, lo, hi = est + w * p, lo + (w * (p - l)) ** 2, hi + (w * (u - p)) ** 2
    return est, max(0.0, est - math.sqrt(lo)), min(1.0, est + math.sqrt(hi)), empty


def pct(x):
    """A fraction as a percentage with one decimal, `-` for None."""
    return "-" if x is None else "%.1f %%" % (100 * x)


def num(x):
    """A kappa with two decimals, `-` for None."""
    return "-" if x is None else "%.2f" % x


def write_disputed(source, ids, out):
    """Copy the workbook `source` of a judge to `out` with the pairs `ids` only and without answers and reasons."""
    if os.path.exists(out):
        sys.exit("%s exists already (it may hold judgements)" % out)
    wb = load_workbook(source)
    ws = wb.worksheets[-1]
    keep = []
    for r in range(2, ws.max_row + 1):
        if ws.cell(row=r, column=COL_ID).value in ids:
            keep.append(([ws.cell(row=r, column=c).value for c in range(1, COL_ID + 1)], ws.row_dimensions[r].height))
    last = ws.max_row
    for n, (vals, h) in enumerate(keep, 1):
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=n + 1, column=c)
            cell.value = n if c == 1 else (None if c in (COL_ANSWER, COL_REASON) else v)
            if isinstance(v, str) and cell.value is not None:
                cell.data_type = "s"
        ws.row_dimensions[n + 1].height = h
    if last > len(keep) + 1:
        ws.delete_rows(len(keep) + 2, last - len(keep) - 1)
    ws["Q1"] = '=COUNTA(L2:L%d)&" / %d"' % (len(keep) + 1, len(keep))
    for name in [w.title for w in wb.worksheets[1:-1]]:
        del wb[name]
    wb.save(out)


def main():
    """Compute the agreement figures from the files and print (and write) the report."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--key", required=True)
    ap.add_argument("--judge1", required=True)
    ap.add_argument("--judge2", required=True)
    ap.add_argument("--settled")
    ap.add_argument("--disputed")
    ap.add_argument("--out")
    a = ap.parse_args()
    with open(os.path.join(a.key, "sample_key.csv"), encoding="utf-8", newline="") as f:
        key = {r["id"]: r for r in csv.DictReader(f)}
    with open(os.path.join(a.key, "strata.csv"), encoding="utf-8", newline="") as f:
        weights = {r["stratum"]: int(r["keys"]) for r in csv.DictReader(f)}
    j1, j2 = read_answers(a.judge1), read_answers(a.judge2)
    for name, j in (("judge 1", j1), ("judge 2", j2)):
        if set(j) != set(key):
            sys.exit("the file of %s does not hold the %d pairs of the key" % (name, len(key)))
    settled = read_answers(a.settled) if a.settled else {}
    ids = sorted(key)
    open_ = [i for i in ids if j1[i][0] != j2[i][0] or j1[i][0] == "cannot tell"]
    if a.disputed:
        write_disputed(a.judge1, set(open_), a.disputed)
        print("%d of %d pairs for a third person -> %s" % (len(open_), len(ids), a.disputed))
        return
    human = {i: j1[i][0] for i in ids if i not in open_}
    human.update({i: settled[i][0] for i in open_ if i in settled})
    ev = {i: key[i]["evaluator_verdict"] for i in ids}
    L = ["Pairs: %d." % len(ids), "", "| | same | different | cannot tell |", "|---|---|---|---|"]
    for name, j in (("Judge 1", j1), ("Judge 2", j2)):
        L.append("| %s | %s |" % (name, " | ".join(str(sum(j[i][0] == v for i in ids)) for v in LABELS + ("cannot tell",))))
    both = [i for i in ids if j1[i][0] in LABELS and j2[i][0] in LABELS]
    x, y = [j1[i][0] for i in both], [j2[i][0] for i in both]
    L += ["", "Judge 1 and judge 2, on the %d pairs that both decided: agreement %s, Cohen's kappa %s." % (len(both), pct(sum(p == q for p, q in zip(x, y)) / len(both) if both else None), num(kappa(x, y))),
          "Settled verdicts: %d (the judges agree on %d, a third person settled %d); not settled: %d (left out)." % (
              sum(v in LABELS for v in human.values()), len(ids) - len(open_), sum(i in settled and settled[i][0] in LABELS for i in open_), sum(human.get(i) not in LABELS for i in ids)),
          "", "| Evaluator compared with | Pairs | Agreement in the sample (95 % interval) | Cohen's kappa | Agreement weighted by the scored keys, without the pairs written the same (95 % interval) |", "|---|---|---|---|---|"]
    strata = {}
    for name, h in (("judge 1", {i: j1[i][0] for i in ids}), ("judge 2", {i: j2[i][0] for i in ids}), ("the settled verdict", human)):
        sel = [i for i in ids if h.get(i) in LABELS]
        if not sel:
            continue
        per = {s: (sum(ev[i] == h[i] for i in sel if key[i]["stratum"] == s), sum(key[i]["stratum"] == s for i in sel)) for s in weights}
        k = sum(ev[i] == h[i] for i in sel)
        w = weighted(per, weights)
        L.append("| %s | %d | %s (%s to %s) | %s | %s (%s to %s) |" % ((name, len(sel), pct(k / len(sel))) + tuple(map(pct, wilson(k, len(sel)))) + (num(kappa([ev[i] for i in sel], [h[i] for i in sel])),) + tuple(map(pct, w[:3]))))
        if w[3]:
            L.append("| | | | | (without the strata %s: no decided pair) |" % ", ".join(w[3]))
        strata[name] = per
    L += ["", "| Stratum | Scored keys | " + " | ".join("Agreement with " + n for n in strata) + " |", "|---|---|" + "---|" * len(strata)]
    for s in weights:
        L.append("| %s | %d | %s |" % (s, weights[s], " | ".join("%d of %d" % strata[n][s] for n in strata)))
    sel = [i for i in ids if human.get(i) in LABELS]
    n = lambda e, h: sum(ev[i] == e and human[i] == h for i in sel)
    L += ["", "| | human: same | human: different |", "|---|---|---|", "| evaluator: same | %d | %d |" % (n("same", "same"), n("same", "different")), "| evaluator: different | %d | %d |" % (n("different", "same"), n("different", "different"))]
    L += ["", "Pairs on which the evaluator and the settled verdict differ (explain each one):", ""]
    wrong = [i for i in sel if ev[i] != human[i]]
    for i in wrong:
        r = key[i]
        why = "; ".join("%s: %s" % (q, s[i][1]) for q, s in (("judge 1", j1), ("judge 2", j2), ("third person", settled)) if i in s and s[i][1])
        L.append("- %s, %s, %s, %s %s `%s`: reference `%s`, generated `%s`; evaluator %s, human %s%s" % (i, r["stratum"], r["case"], r["cls"], r["object"], r["field"], r["reference"], r["candidate"], ev[i], human[i], " (%s)" % why if why else ""))
    L += [] if wrong else ["- none"]
    text = "\n".join(L)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
