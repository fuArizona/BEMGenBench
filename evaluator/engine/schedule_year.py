"""schedule_year.py - a schedule as hourly values of one calendar year, made in Python (no EnergyPlus).

  hours_in_year(year)               8760, or 8784 in a leap year
  expand(profile, year)             -> list of the hourly values of the year (24 x the days of the year), from the profile of idf_sched.profile()
  expand_object(obj, year, ...)     -> the same from a schedule object of idf_flatten (None when idf_sched cannot read it)
  compare(a, b, tolerance)          -> (share of the hours that are the same, number of hours, first different hour or None)

The calendar is the one that the DOCUMENTS give: the year (case.yaml `run_year`; the run conditions of a case name it) and so the weekday of every date. Nothing else of a calendar is used: no holiday,
no custom day, no daylight saving, no design day (a file chooses those; the documents do not give them, and what the documents do not give is not scored). A date takes the day type of its weekday.

A date takes the first `Through:` period whose end date is on or after it, so 29 February (after a period that ends on 2/28) falls in the next period, as in EnergyPlus. A day type that no `For:` assigns
gives NaN hours (the schedule does not cover that day); `uncovered_hours(series)` counts them.
"""
import datetime
import math

WEEKDAY = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]      # datetime.weekday()


def is_leap(year):
    """True when `year` is a leap year."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def hours_in_year(year):
    """The number of hours of `year`: 8,784 in a leap year, 8,760 otherwise."""
    return 8784 if is_leap(year) else 8760


def expand(profile, year):
    """The hourly values of the whole year (a list of hours_in_year(year) floats), or None for an empty profile. NaN for an hour that no `For:` covers."""
    if not profile:
        return None
    out = []
    d = datetime.date(year, 1, 1)
    end = datetime.date(year, 12, 31)
    k = 0
    one = datetime.timedelta(days=1)
    while d <= end:
        md = (d.month, d.day)
        while k < len(profile) - 1 and profile[k]["end"] < md:      # the periods are in order of their end dates
            k += 1
        p = profile[k]
        if p["end"] < md:           # the last period ends before this date (a file that stops at 12/30): no value
            vals = None
        else:
            vals = p["days"].get(WEEKDAY[d.weekday()])
        out.extend(vals if vals is not None else (float("nan"),) * 24)
        d += one
    return out


def uncovered_hours(series):
    """The number of hours of an hourly `series` that no clause of the schedule covers (NaN values)."""
    return sum(1 for v in series if isinstance(v, float) and math.isnan(v))


def expand_object(obj, year, base_dir=None, index=None):
    """The hourly series of the year `year` of a schedule object, or None when the object has no readable profile. `base_dir` is the folder of the file (for a Schedule:File), `index` the schedule index."""
    import idf_sched
    pr = idf_sched.profile(obj, base_dir, index)
    return expand(pr, year) if pr else None


def compare(a, b, tolerance=0.01, abs_tol=1e-6):
    """(share of the hours that are the same, hours compared, first different hour as (hour of the year, a, b) or None). Two NaN hours are the same; a number is the same within the relative tolerance."""
    n = min(len(a), len(b))
    if n == 0 or len(a) != len(b):
        return 0.0, max(len(a), len(b)), (0, None, None) if len(a) != len(b) else None
    same, first = 0, None
    for i in range(n):
        x, y = a[i], b[i]
        nx, ny = x != x, y != y
        ok = (nx and ny) or (not nx and not ny and abs(x - y) <= max(abs_tol, tolerance * max(abs(x), abs(y))))
        if ok:
            same += 1
        elif first is None:
            first = (i, x, y)
    return same / n, n, first


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# the 8,760-hour comparison of the evaluator, made in Python with the calendar of the documents (replaces the run of EnergyPlus of schedule_8760.Hourly; the same interface and the same rows)

def _without_feb29(series, year):
    k = (31 + 28) * 24
    return series[:k] + series[k + 24:] if is_leap(year) else series


def candidate_calendar_differs(cal_candidate, run_year):
    """Does the candidate simulate a calendar other than the one of the documented year? (cal_candidate = calendar_check.effective(...) of the candidate, or None.)
    The same calendar = the same weekday on the start date and the same length of year; another year number with that alignment is the same calendar. None / no RunPeriod = no information = not different.
    Only the year of the documents is a calendar rule of the evaluator: holidays, custom days and daylight saving are not (the documents do not give them)."""
    try:
        ry = int(run_year)
    except (TypeError, ValueError):
        return False
    c = cal_candidate
    if not c or not c.get("actual_year"):
        return False
    try:
        wd = datetime.date(ry, c["begin_month"], c["begin_day"]).strftime("%A")
        return not ((wd == c["start_weekday"]) and (is_leap(ry) == c["leap_year"]))
    except (TypeError, ValueError, KeyError):
        return False


class YearHourly:
    """Same interface as schedule_8760.Hourly. The reference schedules are expanded for the documented year (`run_year`), the candidate schedules for the year the candidate simulates when its calendar differs
    from the documented one (`cand_year`), else for the documented year too. Two series of different length (a leap year against another year) are compared without the 29 February of the longer."""

    def __init__(self, run_year, cand_year=None):
        self.run_year = int(run_year)
        self.cand_year = int(cand_year) if cand_year else self.run_year

    def compare(self, P, pairs, cal_pairs=(), tolerance=0.01):
        """Expand the schedule pairs that the day-type comparison found different (`pairs`) and the pairs that a different calendar calls for (`cal_pairs`) to the hourly values of the documented year, and compare them hour by hour within `tolerance`. Returns a dict with the status, the hours compared, one row per pair, and the schedules rescued or demoted by the result."""
        import idf_sched
        res = dict(status="done", reason="", hours=None, rows=[], expanded=len(pairs), expanded_calendar=len(cal_pairs), tolerance=tolerance, method="python (schedule_year.py)",
                   reference_year=self.run_year, candidate_year=self.cand_year, applied=True, rescued=[], demoted=[])
        if not pairs and not cal_pairs:
            res["reason"] = "no schedule differs by the comparison of the meaning, and the calendar does not call for a check: nothing to expand"
            return res
        rs = {o["name"].lower(): o for o in P.ref if o["cls"].lower().startswith("schedule:") and o.get("name")}
        cs = {o["name"].lower(): o for o in P.cand if o["cls"].lower().startswith("schedule:") and o.get("name")}
        ir, ic = P.sched_index("r"), P.sched_index("c")
        for trig, plist in (("day_type", pairs), ("calendar", cal_pairs)):
            for rn, cn in plist:
                a = expand(idf_sched.profile(rs[rn.lower()], None, ir), self.run_year) if rn.lower() in rs else None
                b = expand(idf_sched.profile(cs[cn.lower()], None, ic), self.cand_year) if cn.lower() in cs else None
                if a is None or b is None:
                    if trig == "calendar":
                        continue          # a pair that is the same by day type and has no series: the result by day type stands
                    res["rows"].append(dict(reference=rn, candidate=cn, same=False, share=0.0, first_difference=None, trigger=trig, note="no series of one of the two schedules"))
                    continue
                if len(a) != len(b):
                    a, b = _without_feb29(a, self.run_year), _without_feb29(b, self.cand_year)
                share, n, first = compare(a, b, 0.01)
                diff_h = n - round(share * n)
                same = first is None if trig == "day_type" else (diff_h / n <= tolerance + 1e-12)
                res["rows"].append(dict(reference=rn, candidate=cn, same=same, share=share, diff_hours=diff_h, trigger=trig,
                                        first_difference=None if first is None else dict(hour_of_year=first[0] + 1, reference=first[1], candidate=first[2])))
                res["hours"] = n
        res["rescued"] = [r["reference"] for r in res["rows"] if r["same"] and r.get("trigger") != "calendar"]
        res["demoted"] = [r["reference"] for r in res["rows"] if not r["same"] and r.get("trigger") == "calendar"]
        return res
