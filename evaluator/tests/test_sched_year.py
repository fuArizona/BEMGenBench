#!/usr/bin/env python3
"""Tests of the meaning of Schedule:Day:Hourly, Schedule:Day:Interval, Schedule:Week:Daily and Schedule:Year (idf_sched, 2026-11-30) and of the format check (idf_format_check).

A schedule written as Day / Week / Year with the hourly values of a Schedule:Compact is the same schedule (an equivalent writing); moved by one hour it is not. No EnergyPlus and no weather file
are needed (--no-run --no-schedules-8760).

python evaluator/tests/test_sched_year.py        (from the root of the repository)
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
import idf_format_check  # noqa: E402
import idf_sched  # noqa: E402

FAILS = []


def check(name, cond, info=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)
        print("     ", info)


def obj(cls, *values):
    return dict(cls=cls, name=values[0], values=list(values))


WKDY = ["0"] * 8 + ["1"] * 10 + ["0"] * 6          # weekdays 08:00-18:00 on, as the Lights Schedule of evaluator/tests/fixtures/mini_room
OFF = ["0"] * 24


def day_week_year(wk, shift=0):
    """The objects of one Schedule:Year 'Y' (weekdays = wk, every other day type off), with the weekday profile moved `shift` hours later."""
    v = wk[-shift:] + wk[:-shift] if shift else wk
    objs = [obj("Schedule:Day:Hourly", "WKDY", "Fraction", *v), obj("Schedule:Day:Hourly", "OFF", "Fraction", *OFF)]
    days = ["OFF", "WKDY", "WKDY", "WKDY", "WKDY", "WKDY", "OFF", "OFF", "OFF", "OFF", "OFF", "OFF"]
    objs.append(obj("Schedule:Week:Daily", "WEEK", *days))
    objs.append(obj("Schedule:Year", "Y", "Fraction", "WEEK", "1", "1", "12", "31"))
    return objs


COMPACT = obj("Schedule:Compact", "C", "Fraction", "Through: 12/31", "For: Weekdays", "Until: 08:00", "0", "Until: 18:00", "1", "Until: 24:00", "0", "For: AllOtherDays", "Until: 24:00", "0")


def prof_year(objs):
    return idf_sched.profile(objs[-1], None, idf_sched.make_index(objs))


def unit_tests():
    pc = idf_sched.profile(COMPACT)
    check("Compact has a profile", pc is not None)
    check("Day / Week / Year with the hourly values of a Compact are the same profile", idf_sched.profiles_equal(pc, prof_year(day_week_year(WKDY))))
    check("the weekday profile moved by one hour is another profile", not idf_sched.profiles_equal(pc, prof_year(day_week_year(WKDY, 1))))
    check("a Schedule:Year without the index has no profile", idf_sched.profile(day_week_year(WKDY)[-1]) is None)
    # Schedule:Day:Interval
    iv = obj("Schedule:Day:Interval", "WKDY", "Fraction", "No", "08:00", "0", "18:00", "1", "24:00", "0")
    objs = [iv] + [o for o in day_week_year(WKDY) if o["name"] != "WKDY" or o["cls"] != "Schedule:Day:Hourly"]
    check("Schedule:Day:Interval gives the same profile as the hourly values", idf_sched.profiles_equal(pc, prof_year(objs)))
    bad = obj("Schedule:Day:Interval", "WKDY", "Fraction", "No", "08:00", "0", "18:00", "1")      # does not end at 24:00
    objs = [bad] + [o for o in day_week_year(WKDY) if o["name"] != "WKDY" or o["cls"] != "Schedule:Day:Hourly"]
    check("an interval list that does not end at 24:00 cannot be read", prof_year(objs) is None)
    # periods: two weeks with the same values are merged into one period (as a Compact with one Through)
    objs = day_week_year(WKDY)
    objs[-1] = obj("Schedule:Year", "Y", "Fraction", "WEEK", "1", "1", "6", "30", "WEEK", "7", "1", "12", "31")
    check("two periods with equal values are merged", idf_sched.profiles_equal(pc, prof_year(objs)))
    objs[-1] = obj("Schedule:Year", "Y", "Fraction", "WEEK", "1", "1", "6", "30", "WEEK", "7", "5", "12", "31")      # 1 July - 4 July not covered
    check("a gap between the periods cannot be read", prof_year(objs) is None)
    objs[-1] = obj("Schedule:Year", "Y", "Fraction", "WEEK", "1", "1", "11", "30")      # does not end at 12/31
    check("a Year that does not end at 12/31 cannot be read", prof_year(objs) is None)
    objs[-1] = obj("Schedule:Year", "Y", "Fraction", "NOWEEK", "1", "1", "12", "31")
    check("a week that does not exist cannot be read", prof_year(objs) is None)


def mini_candidate(kind):
    """evaluator/tests/fixtures/mini_room reference without comments, its Lights Schedule written as Day / Week / Year (kind 'same' or 'shifted')."""
    t = open(os.path.join(ROOT, "evaluator", "tests", "fixtures", "mini_room", "reference", "reference.idf"), encoding="utf8").read()
    t = "\n".join(l.split("!")[0].rstrip() for l in t.splitlines())
    m = re.search(r"Schedule:Compact,.*?;", t, re.S)
    assert m and "Lights Schedule" in m.group(0)
    t = t.replace(m.group(0), "")
    t = t.replace("Lights Schedule", "LIGHTS_YEAR")
    wk = WKDY[-1:] + WKDY[:-1] if kind == "shifted" else WKDY
    new = ["Schedule:Day:Hourly,\n WKDY, Fraction, " + ",".join(wk) + ";", "Schedule:Day:Hourly,\n OFF, Fraction, " + ",".join(OFF) + ";",
           "Schedule:Week:Daily,\n WEEK, OFF, WKDY, WKDY, WKDY, WKDY, WKDY, OFF, OFF, OFF, OFF, OFF, OFF;", "Schedule:Year,\n LIGHTS_YEAR, Fraction, WEEK, 1, 1, 12, 31;"]
    return t + "\n\n" + "\n\n".join(new) + "\n"


def score(path):
    out = tempfile.mkdtemp()
    p = subprocess.run([sys.executable, os.path.join(ROOT, "evaluator", "evaluate.py"), "--case", os.path.join(ROOT, "evaluator", "tests", "fixtures", "mini_room"), "--candidate", path, "--out", out, "--no-run", "--no-schedules-8760"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stdout + p.stderr)
    return json.load(open(os.path.join(out, "mini_room.json"), encoding="utf8"))


def end_to_end():
    for kind in ("same", "shifted"):
        f = os.path.join(tempfile.mkdtemp(), kind + ".idf")
        open(f, "w", encoding="utf8").write(mini_candidate(kind))
        r = score(f)
        s = r["score"]
        sch = r["schedule_score"]
        if kind == "same":
            check("mini_room: the Lights Schedule written as Day / Week / Year scores 25 / 25", (s["same"], s["keys"]) == (25, 25), (s, r["differences"]["by_kind"]))
            check("mini_room: the schedule is the same (schedule_score)", sch["same"] == sch["schedules"] and sch["unpaired"] == 0, sch)
        else:
            check("mini_room: the weekday profile moved by one hour loses the key of the load that uses it", s["same"] == 24 and [x["key"] for x in r["differences"]["listed"]] == ["lights/office: schedule"], (s, r["differences"]["listed"]))


def format_tests():
    ok = "Version,\n 23.1;\nZone,\n Z1, 0, 0, 0, 0, 1, 1, 3;\n"
    check("format: a complete file is ok", idf_format_check.check(ok)["status"] == "ok")
    cut = idf_format_check.check(ok + "Construction,\n Wall,\n Brick,")
    check("format: a file cut in the middle of an object is flagged", cut["truncated"] and any(i["kind"] == "last_object_unterminated" for i in cut["issues"]), cut)
    fused = idf_format_check.check(ok + "BuildingSurface:Detailed,\n S1, Wall, C, Z1, Outdoors, , SunExposed, WindExposed, 0.5, 4,\n 0,0,0, 0,0,3, 4,0,3, 4,0,0\nBuildingSurface:Detailed,\n S2, Wall, C, Z1, Outdoors;\n")
    check("format: a missing semicolon between two objects is flagged", any(i["kind"] == "missing_separator" for i in fused["issues"]), fused)
    nz = idf_format_check.check("Version,\n 23.1;\nBuilding,\n B;\n")
    check("format: a file without a Zone is flagged", any(i["kind"] == "no_zone" for i in nz["issues"]) and not nz["truncated"], nz)
    long_obj = "Schedule:Compact,\n S, Fraction, Through: 12/31, For: AllDays, " + ", ".join("Until: %02d:00, 0.5" % h for h in range(1, 25)) + ";\n"
    one_line = "Schedule:Compact, S, Fraction, Through: 12/31, For: AllDays, " + ", ".join("Until: %02d:00, 0.5" % h for h in range(1, 25)) + ";"
    check("format: the one-line schedule used here is longer than 500 characters", len(one_line) > 500, len(one_line))
    ll = idf_format_check.check(ok + one_line + "\n")
    check("format: a line of more than 500 characters is flagged", any(i["kind"] == "line_too_long" and i["count"] == 1 for i in ll["issues"]), ll)
    short = idf_format_check.check(ok + "Schedule:Compact,\n S, Fraction, Through: 12/31, For: AllDays,\n" + ",\n".join(" Until: %02d:00, 0.5" % h for h in range(1, 24)) + ",\n Until: 24:00, 0.5;\n")
    check("format: the same object over several lines is not flagged", not any(i["kind"] == "line_too_long" for i in short["issues"]), short)
    com = idf_format_check.check(ok + "Building,\n B;  ! " + "x" * 600 + "\n")
    check("format: a long comment is not flagged", not any(i["kind"] == "line_too_long" for i in com["issues"]), com)
    old_order = "BuildingSurface:Detailed,\n S1, Wall, C, Z1, Outdoors, , SunExposed, WindExposed, 0.5, 4,\n 0,0,0, 0,0,3, 4,0,3, 4,0,0;\n"
    new_order = "BuildingSurface:Detailed,\n S1, Wall, C, Z1, , Outdoors, , SunExposed, WindExposed, 0.5, 4,\n 0,0,0, 0,0,3, 4,0,3, 4,0,0;\n"
    named_space = "BuildingSurface:Detailed,\n S1, Wall, C, Z1, Space 1, Outdoors, , SunExposed, WindExposed, 0.5, 4,\n 0,0,0, 0,0,3, 4,0,3, 4,0,0;\n"
    r_old = idf_format_check.check(ok + old_order + old_order.replace("S1", "S2"))
    check("format: surfaces in the old field order (no Space Name) are flagged", any(i["kind"] == "surface_missing_space_name" and i["count"] == 2 and i["surfaces"] == 2 for i in r_old["issues"]), r_old)
    check("format: surfaces with a blank Space Name are not flagged", not any(i["kind"] == "surface_missing_space_name" for i in idf_format_check.check(ok + new_order)["issues"]))
    check("format: surfaces with a named Space are not flagged", not any(i["kind"] == "surface_missing_space_name" for i in idf_format_check.check(ok + named_space)["issues"]))
    sub = idf_format_check.check("Version,\n 23.1;\nZone,\n Z1;\nSchedule:Compact,\n S, Fraction, Through: 12/31, For: AllDays, Until: 24:00, 1;\n")
    check("format: a Schedule:Compact with its fields on several lines is not flagged", sub["status"] == "ok", sub)


if __name__ == "__main__":
    unit_tests()
    end_to_end()
    format_tests()
    print("%d failed" % len(FAILS) if FAILS else "all ok")
    sys.exit(1 if FAILS else 0)
