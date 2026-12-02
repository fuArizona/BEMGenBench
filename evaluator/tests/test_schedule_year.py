#!/usr/bin/env python3
"""Tests of schedule_year.py: a schedule as the hourly values of one calendar year, made in Python.

python evaluator/tests/test_schedule_year.py [--cases a,b,c] [--no-energyplus]

1. unit tests (no EnergyPlus): the length of the year (8760 / 8784), the weekday of 1 January, the day types, the periods (29 February falls in the period after one that ends on 2/28), a day type that no
   `For:` assigns.
2. the cross-check (needs an EnergyPlus install; skipped without one): the Schedule:Compact objects of the reference IDFs of the cases are expanded in Python and by EnergyPlus (RunPeriod of the year,
   no weather file holidays, no daylight saving: the documents give only the year) and the two series must be the same hour by hour. Non-leap year 2017 for every case, and the leap year 2020 for one
   (the EPW files of the cases have no 29 February: EnergyPlus gives 8,760 hours for 2020 and its weekdays after 28 February are one day behind the real calendar, so only 1 January to 28 February
   are compared for the leap year; the Python series has the 8,784 hours of the real calendar)."""
import glob
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
import idf_flatten  # noqa: E402
import idf_run  # noqa: E402
import idf_schema  # noqa: E402
import idf_sched  # noqa: E402
import schedule_8760  # noqa: E402
import schedule_year as sy  # noqa: E402

FAILS = []


def check(name, cond, info=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)
        print("     ", info)


def obj(text):
    c, v = idf_flatten.parse_idf(text)[0]
    return dict(cls=c, values=v, name=v[0] if v else "")


# ---- 1. unit tests
check("8760 hours in 2017, 8784 in 2020", sy.hours_in_year(2017) == 8760 and sy.hours_in_year(2020) == 8784)
check("1900 is not a leap year, 2000 is", not sy.is_leap(1900) and sy.is_leap(2000) and sy.hours_in_year(2100) == 8760)

WK = "Schedule:Compact, S, , Through: 12/31, For: Weekdays, Until: 24:00, 1, For: AllOtherDays, Until: 24:00, 0;"
s = sy.expand_object(obj(WK), 2017)
check("2017: 8760 hours", s is not None and len(s) == 8760)
check("2017-01-01 is a Sunday: hour 0 is the 'other day' value 0", s[0] == 0.0)
check("2017-01-02 is a Monday: hours 24-47 are 1", all(v == 1.0 for v in s[24:48]))
check("2017-01-07 is a Saturday: 0", all(v == 0.0 for v in s[6 * 24:7 * 24]))
check("weekday count of 2017: 260 days of 1", sum(s) / 24 == 260)
s20 = sy.expand_object(obj(WK), 2020)
check("2020: 8784 hours", len(s20) == 8784)
check("2020: 262 weekdays", sum(s20) / 24 == 262)
check("2020-02-29 is a Saturday: its 24 hours are 0", all(v == 0.0 for v in s20[(31 + 28) * 24:(31 + 29) * 24]))

SPLIT = "Schedule:Compact, S, , Through: 2/28, For: AllDays, Until: 24:00, 1, Through: 12/31, For: AllDays, Until: 24:00, 2;"
a = sy.expand_object(obj(SPLIT), 2020)
check("Through 2/28 then 12/31: 29 February is in the second period (value 2)", all(v == 2.0 for v in a[(31 + 28) * 24:(31 + 29) * 24]) and a[(31 + 27) * 24] == 1.0)
HALF = "Schedule:Compact, S, , Through: 12/31, For: AllDays, Until: 7:30, 0, Until: 24:00, 1;"
h = sy.expand_object(obj(HALF), 2017)
check("Until 7:30: the hour 7 is the mean 0.5", h[7] == 0.5 and h[6] == 0.0 and h[8] == 1.0)
NOFOR = "Schedule:Compact, S, , Through: 12/31, For: Weekdays, Until: 24:00, 1;"
n = sy.expand_object(obj(NOFOR), 2017)
check("a day type that no For: assigns gives NaN hours, and uncovered_hours counts them", sy.uncovered_hours(n) == 105 * 24, sy.uncovered_hours(n))
check("compare: equal series", sy.compare(s, list(s))[0] == 1.0)
shift = s[1:] + s[:1]
sh, nn, first = sy.compare(s, shift)
check("compare: a series shifted by one hour differs and reports the first hour", sh < 1.0 and first is not None, (sh, first))
check("compare: a different length is not the same", sy.compare(s, s20)[0] == 0.0)

# ---- 2. cross-check against EnergyPlus
only = None
if "--cases" in sys.argv:
    only = sys.argv[sys.argv.index("--cases") + 1].split(",")
root = idf_schema.energyplus_root(None)
epw = os.environ.get("BEMGEN_TEST_EPW") or next(iter(sorted(glob.glob(os.path.join(ROOT, "data", "weather", "*.epw")))), None)
if "--no-energyplus" in sys.argv or not root or idf_run.exe_of(root) is None or not epw or not os.path.isfile(epw):
    print("skipped the cross-check: no EnergyPlus install or no weather file (BEMGEN_TEST_EPW)")
else:
    exe = idf_run.exe_of(root)
    CASES = only or ["doe_small_office", "res_lupton_house", "doe_quick_service_restaurant", "res_iunit"]

    def eplus_series(text_objs, year):
        out = ["Version, 23.1;", "SimulationControl, No, No, No, No, Yes;", "Building, B, 0, Suburbs, 0.04, 0.4, FullExterior, 25, 6;", "GlobalGeometryRules, UpperLeftCorner, Counterclockwise, Relative;", "Timestep, 4;",
               "RunPeriod, rp, 1, 1, %d, 12, 31, %d, , No, No, No, Yes, Yes, No;" % (year, year)]
        for c, v in text_objs:
            if c.lower().startswith("schedule:") or c.lower() == "scheduletypelimits":
                out.append(c + ",\n  " + ",\n  ".join(v) + ";")
        out.append("Output:Variable, *, Schedule Value, Hourly;")
        tmp = tempfile.mkdtemp(prefix="bemgen_sy_")
        open(os.path.join(tmp, "s.idf"), "w", encoding="utf8").write("\n".join(out) + "\n")
        r = subprocess.run([exe, "-w", os.path.abspath(epw), "-r", "-d", tmp, os.path.join(tmp, "s.idf")], cwd=tmp, capture_output=True, text=True, errors="replace")
        cp = os.path.join(tmp, "eplusout.csv")
        if not os.path.isfile(cp):
            err = open(os.path.join(tmp, "eplusout.err"), encoding="utf8", errors="replace").read() if os.path.isfile(os.path.join(tmp, "eplusout.err")) else r.stdout[-300:]
            return None, err[-400:]
        return schedule_8760.read_series(cp), ""

    for case in CASES:
        ref = os.path.join(ROOT, "cases", case, "reference", "reference.idf")
        if not os.path.isfile(ref):
            print("skipped", case, "(no reference)")
            continue
        objs = idf_flatten.parse_idf(open(ref, encoding="utf8", errors="replace").read())
        compact = [o for o in objs if o[0].lower() == "schedule:compact"]
        for year in ([2017, 2020] if case == CASES[0] else [2017]):
            ser, why = eplus_series(objs, year)
            if ser is None:
                check("%s %d: EnergyPlus ran" % (case, year), False, why)
                continue
            bad = []
            n_ok = 0
            for c, v in compact:
                mine = sy.expand_object(dict(cls=c, values=v, name=v[0]), year)
                theirs = ser.get(v[0].strip().lower())
                if mine is None or theirs is None:
                    bad.append((v[0], "no series", mine is None, theirs is None))
                    continue
                if len(theirs) == len(mine) - 24:
                    # the weather file has no 29 February. EnergyPlus then simulates 365 days and its weekdays after 28 February are one day behind the real calendar of the leap year
                    # (checked: 1 March is a Saturday for it, a Sunday in 2020). Only the hours before 29 February can be compared; the real calendar after it is in the unit tests above.
                    k = (31 + 28) * 24
                    mine, theirs = mine[:k], theirs[:k]
                share, nh, first = sy.compare(mine, theirs, 0.0001)
                if share < 1.0:
                    bad.append((v[0], round(share, 4), nh, first))
                else:
                    n_ok += 1
            check("%s %d: %d Schedule:Compact of %d are the same as EnergyPlus hour by hour (%d hours)" % (case, year, n_ok, len(compact), sy.hours_in_year(year)), not bad and n_ok > 0, bad[:3])

print("all ok" if not FAILS else "%d FAILED" % len(FAILS))
sys.exit(1 if FAILS else 0)
