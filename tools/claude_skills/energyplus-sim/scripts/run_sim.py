#!/usr/bin/env python3
"""Run an EnergyPlus simulation and report a structured warning/severe/fatal summary."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

# EnergyPlus right-pads/centers these labels inside the "** ... **" markers so the
# three severity levels line up in a fixed-width column (e.g. "** Warning **" but
# "** Severe  **" and "**  Fatal  **" -- "Severe"/"Fatal" are shorter than "Warning"
# and get extra spaces on one or both sides). An exact "** Severe **" / "** Fatal **"
# substring match silently never fires for real severe/fatal lines, undercounting
# both as 0 even when the run actually terminated on one.
# Match with flexible internal whitespace instead.
_WARNING_RE = re.compile(r"\*\*\s*Warning\s*\*\*")
_SEVERE_RE = re.compile(r"\*\*\s*Severe\s*\*\*")
_FATAL_RE = re.compile(r"\*\*\s*Fatal\s*\*\*")

# EnergyPlus reports the true total for a "recurring" message once, at the
# end, in a "Recurring Error Summary" block:
#   *************  ** Warning ** <message>
#   *************  **   ~~~   **   This error occurred 190980 total times;
# A plain per-line count of "** Warning **" etc. counts that header once and
# never reads the real total on the following line.
# Reported counts of 10 and 11 against real totals of 190,988 and 7,933 were seen.
#
# It's tempting to assume a recurring message never also appears
# individually earlier in the main body (so its recurring-summary total could
# just be added on top of a plain per-line count) -- this is true for
# messages that fire very often, but FALSE for ones that only recur a
# handful of times: EnergyPlus still prints those individually each time in
# the main body AND separately re-lists them in the summary with their exact
# total, which already includes the individually-printed occurrences.
# Assuming no overlap double-counted a `Temperature out of range` message
# that occurred once (printed once in the main body, then re-listed in the
# summary as "occurred 1 total times") -- caught by re-verifying against the
# real files after the first version of this fix. The robust fix matches on
# the message TEXT: any message that appears in the Recurring Error Summary
# is counted using its summary total ONLY (which already covers every
# occurrence, wherever printed); a message that never appears in the summary
# is counted per individual line exactly as before.
#
# Residual imprecision in that text matching: EnergyPlus sometimes prints a
# differently-worded "first occurrence" message (with a specific value inline,
# e.g. "...Outlet temperature = 1.93 C.") followed by a separately-worded
# "...error continues..." message registered as the recurring one -- these
# don't text-match, so the first occurrence gets counted once in addition to
# the recurring total, which already includes it. A sweep of 32 real output
# directories found it in 22 of them (every run with a Recurring Error
# Summary), always by exactly +1 per such message. Rather than fuzzy-match
# message text, the final "N Warning; M Severe Errors" line EnergyPlus itself
# writes is treated as authoritative for those two counts (see
# _SUMMARY_COUNTS_RE below and its use in parse_err_file()).
_RECURRING_SUMMARY_MARKER_RE = re.compile(r"Recurring Error Summary", re.IGNORECASE)
_RECURRING_TOTAL_RE = re.compile(r"This error occurred (\d+) total times")
# e.g. "EnergyPlus Completed Successfully-- 1616 Warning; 0 Severe Errors; Elapsed Time=..."
# or   "EnergyPlus Terminated--Fatal Error Detected. 6 Warning; 1 Severe Errors; Elapsed Time=..."
_SUMMARY_COUNTS_RE = re.compile(r"EnergyPlus (?:Completed|Terminated).*?(\d+) Warning;\s*(\d+) Severe Errors")
# The termination line itself says a Fatal ended the run, even when no "** Fatal **" header exists.
_TERMINATED_FATAL_RE = re.compile(r"EnergyPlus Terminated--Fatal Error Detected")
_FINAL_PROCESSING_FATAL_RE = re.compile(r"Fatal error -- final processing")


def _severity_and_message(line):
    """Return (severity, message_text) if line is a "** <Severity> **" header
    line, else None. message_text is everything after the marker, whitespace-
    collapsed, used to match the same message between the main body and the
    Recurring Error Summary."""
    for severity, pattern in (("warning", _WARNING_RE), ("severe", _SEVERE_RE), ("fatal", _FATAL_RE)):
        m = pattern.search(line)
        if m:
            message = re.sub(r"\s+", " ", line[m.end():].strip())
            return severity, message
    return None


def parse_err_file(err_path):
    warning_count = severe_count = fatal_count = 0
    severe_lines = []
    fatal_lines = []
    if not os.path.isfile(err_path):
        return {
            "file_found": False,
            "warning_count": 0,
            "severe_count": 0,
            "fatal_count": 0,
            "severe_lines": [],
            "fatal_lines": [],
        }
    with open(err_path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    # Split into main body and the Recurring Error Summary (if present).
    marker_idx = None
    for i, line in enumerate(lines):
        if _RECURRING_SUMMARY_MARKER_RE.search(line):
            marker_idx = i
            break
    main_lines = lines[:marker_idx] if marker_idx is not None else lines
    summary_lines = lines[marker_idx:] if marker_idx is not None else []

    # Collect each recurring message's true total from the summary section.
    recurring = {}  # message_text -> (severity, total, header_line_stripped)
    for i, line in enumerate(summary_lines):
        parsed = _severity_and_message(line)
        if not parsed:
            continue
        severity, message = parsed
        total = 1
        if i + 1 < len(summary_lines):
            m = _RECURRING_TOTAL_RE.search(summary_lines[i + 1])
            if m:
                total = int(m.group(1))
        recurring[message] = (severity, total, line.strip())

    # Count the main body, skipping any message that will be counted via its
    # (comprehensive) recurring-summary total instead, to avoid double-counting.
    for line in main_lines:
        parsed = _severity_and_message(line)
        if not parsed:
            continue
        severity, message = parsed
        if message in recurring:
            continue
        stripped = line.strip()
        if severity == "warning":
            warning_count += 1
        elif severity == "severe":
            severe_count += 1
            severe_lines.append(stripped)
        else:
            fatal_count += 1
            fatal_lines.append(stripped)

    for severity, total, header_line in recurring.values():
        if severity == "warning":
            warning_count += total
        elif severity == "severe":
            severe_count += total
            severe_lines.append(header_line)
        else:
            fatal_count += total
            fatal_lines.append(header_line)

    result = {
        "file_found": True,
        "warning_count": warning_count,
        "severe_count": severe_count,
        "fatal_count": fatal_count,
        "severe_lines": severe_lines[:20],
        "fatal_lines": fatal_lines[:20],
    }

    # EnergyPlus's own final tally is authoritative for warning/severe counts;
    # the text-matching above can over-count by 1 per recurring message (see
    # the header comment). Record any disagreement instead of hiding it.
    summary = None
    for line in lines:
        m = _SUMMARY_COUNTS_RE.search(line)
        if m:
            summary = m
    if summary:
        for key, value in (("warning_count", int(summary.group(1))), ("severe_count", int(summary.group(2)))):
            if result[key] != value:
                result.setdefault("count_discrepancies", {})[key] = {"tally": result[key], "used": value}
                result[key] = value

    # A run can terminate on a Fatal that has NO "**  Fatal  **" header line: when
    # EnergyPlus stops before simulations begin (e.g. an input error found during
    # sizing/HVAC setup) the err file ends with only
    #   "************* Fatal error -- final processing.  Program exited before ..."
    #   "************* EnergyPlus Terminated--Fatal Error Detected. N Warning; M Severe Errors; ..."
    # which _FATAL_RE never matches, so fatal_count stayed 0 and a failed run looked
    # clean. The termination line is authoritative, same rule as for the warning/severe tallies.
    terminated_fatal_line = None
    final_fatal_line = None
    for line in lines:
        if _TERMINATED_FATAL_RE.search(line):
            terminated_fatal_line = line.strip()
        elif _FINAL_PROCESSING_FATAL_RE.search(line):
            final_fatal_line = line.strip()
    if terminated_fatal_line and result["fatal_count"] == 0:
        result["fatal_count"] = 1
        result["fatal_lines"] = [final_fatal_line or terminated_fatal_line]
        result.setdefault("count_discrepancies", {})["fatal_count"] = {"tally": 0, "used": 1}
    return result


# The result files this script reports on. They are removed before each run (see _clear_stale_outputs)
# so that a run that dies early cannot be mistaken for the previous run's results.
_KEY_FILES = ["eplusout.err", "eplusout.eso", "eplusout.sql", "eplusout.end", "eplustbl.csv",
              "eplusout.csv", "eplusmtr.csv"]


def _clear_stale_outputs(output_dir):
    """Delete leftover key result files from an earlier run into the same directory and return their
    names. Without this, a stale eplusout.err/.end stayed in place when EnergyPlus crashed before
    writing new ones, and the script parsed the OLD err file as if it belonged to this run. Only the files this script reports on are touched; the new run overwrites them anyway."""
    removed = []
    for name in _KEY_FILES:
        path = os.path.join(output_dir, name)
        if os.path.isfile(path):
            try:
                os.remove(path)
                removed.append(name)
            except OSError:
                pass
    return removed


def _detect_crash(returncode, output_dir):
    """A non-zero exit with no usable err file is a crash or a start-up failure, not a clean Fatal: a
    normal Fatal ends eplusout.err with an 'EnergyPlus Terminated--...' line. Without this check an
    empty or missing err file gave fatal_count 0 for a run that never completed."""
    if returncode == 0:
        return {"detected": False, "reason": None}
    err = os.path.join(output_dir, "eplusout.err")
    if not os.path.isfile(err):
        return {"detected": True, "reason": "non-zero exit and no eplusout.err was written"}
    if os.path.getsize(err) == 0:
        return {"detected": True, "reason": "non-zero exit and eplusout.err is empty"}
    with open(err, encoding="utf-8", errors="replace") as f:
        text = f.read()
    if not re.search(r"EnergyPlus (Completed|Terminated)", text):
        return {"detected": True,
                "reason": "non-zero exit and eplusout.err has no 'EnergyPlus Completed/Terminated' line"}
    return {"detected": False, "reason": None}






# Folders of scratch / temporary runs may be reused.
# Built-in markers, plus the system temp folder of this machine, plus the optional env var
# EPLUS_SCRATCH_MARKERS (comma-separated path fragments, matched on lower-case paths with "/").
_DEFAULT_SCRATCH_MARKERS = ("/scratchpad/", "/appdata/local/temp/", "/tmp/")


def scratch_markers():
    extra = [m.strip().replace("\\", "/").lower() for m in os.environ.get("EPLUS_SCRATCH_MARKERS", "").split(",") if m.strip()]
    tmp = tempfile.gettempdir().replace("\\", "/").lower().rstrip("/") + "/"
    return tuple(dict.fromkeys(_DEFAULT_SCRATCH_MARKERS + (tmp,) + tuple(extra)))


def reuse_conflict(output_dir):
    """The key result files that an earlier run left in output_dir, or [] when the folder is free or a
    scratch folder. A run folder holds ONE run: never overwrite the evidence of an earlier (failed) run."""
    p = os.path.abspath(output_dir).replace("\\", "/").lower() + "/"
    if any(m in p for m in scratch_markers()):
        return []
    return [n for n in _KEY_FILES if os.path.isfile(os.path.join(output_dir, n))]






sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ep_versions  # noqa: E402


def _read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin1")


def select_energyplus(args):
    """Which EnergyPlus runs this IDF: the installation of the IDF's version; none: the IDF is upgraded with the local Transition programs to the nearest HIGHER installed version, and the upgraded copy
    (written into the output folder, the input is not changed) is run. -> dict(exe, idf, info) or dict(error=...)"""
    info = dict(idf_version=None, energyplus_version=None, energyplus_root=None, selected_by=None, version_update=None)
    if args.energyplus_dir:
        root = args.energyplus_dir
        exe = ep_versions.exe_of(root)
        if not os.path.isfile(exe):
            return dict(error="energyplus_dir_has_no_executable", detail=exe)
        v = ep_versions._root_version(root)
        info.update(idf_version=_fmt(ep_versions.idf_version(_read_text(args.idf_path))), energyplus_version=_fmt(v), energyplus_root=root, selected_by="--energyplus-dir (forced: the IDF version is not checked)")
        return dict(exe=exe, idf=args.idf_path, info=info)
    text = _read_text(args.idf_path)
    r = ep_versions.resolve(text)
    info["idf_version"] = _fmt(r["version"])
    if r["mode"] == "exact":
        root = ep_versions.installed()[r["version"]]
        info.update(energyplus_version=_fmt(r["version"]), energyplus_root=root, selected_by="the installation of the IDF's version")
        return dict(exe=ep_versions.exe_of(root), idf=args.idf_path, info=info)
    if r["mode"] == "upgrade":
        if args.update == "off":
            return dict(error="no_energyplus_of_the_idf_version", detail="the IDF is EnergyPlus %s, no local installation has that version and --update off: nearest higher installed version is %s" % (_fmt(r["version"]), _fmt(r["target"])))
        up = ep_versions.upgrade(text, r["version"], r["target"])
        if up["text"] is None:
            return dict(error="idf_upgrade_failed", detail=up["reason"], steps=up["steps"])
        stem = os.path.splitext(os.path.basename(args.idf_path))[0]
        path = os.path.join(args.output_dir, "%s.updated_to_%s.idf" % (stem, _fmt(r["target"])))
        n = 2
        while os.path.exists(path):
            path = os.path.join(args.output_dir, "%s.updated_to_%s.v%d.idf" % (stem, _fmt(r["target"]), n))
            n += 1
        with open(path, "w", encoding="utf8", newline="\n") as f:
            f.write(up["text"])
        root = ep_versions.installed()[r["target"]]
        info.update(energyplus_version=_fmt(r["target"]), energyplus_root=root, selected_by="the IDF was upgraded to the nearest higher installed version",
                    version_update=dict(from_version=_fmt(r["version"]), to_version=_fmt(r["target"]), upgraded_idf=path, steps=up["steps"]))
        return dict(exe=ep_versions.exe_of(root), idf=path, info=info)
    if r["version"] is None and ep_versions.installed():
        info.update(selected_by="the IDF has no usable Version: `energyplus` on the PATH, as before")
        return dict(exe="energyplus", idf=args.idf_path, info=info)
    return dict(error="no_runnable_energyplus", detail=r["reason"])


def _fmt(v):
    return "%d.%d" % v if v else None



def main():
    parser = argparse.ArgumentParser(description="Run an EnergyPlus simulation.")
    parser.add_argument("idf_path")
    parser.add_argument("epw_path")
    parser.add_argument("output_dir")
    parser.add_argument("--energyplus-dir", help="force this EnergyPlus installation (the IDF version is not checked)")
    parser.add_argument("--update", default="auto", choices=["auto", "off"], help="an IDF whose version no local EnergyPlus has: auto = upgrade it to the nearest higher installed version (default), off = stop")
    parser.add_argument("--allow-reuse", action="store_true", help="run into an output_dir that already holds the result files of an earlier run (they are deleted); without it the run is refused")
    args = parser.parse_args()

    missing = [(label, path) for label, path in
               (("idf_path", args.idf_path), ("epw_path", args.epw_path))
               if not os.path.isfile(path)]
    if missing:
        print(json.dumps({
            "error": "missing_input_file",
            "missing": [{"argument": label, "path": path} for label, path in missing],
        }, indent=2))
        sys.exit(2)

    held = [] if args.allow_reuse else reuse_conflict(args.output_dir)
    if held:
        print(json.dumps({
            "error": "output_dir_in_use",
            "output_dir": args.output_dir,
            "files_of_an_earlier_run": held,
            "message": "this folder already holds the result files of an earlier run and a run folder holds ONE run; give a new folder (for example <name>.v2) or --allow-reuse (the files are deleted)",
        }, indent=2))
        sys.exit(2)
    os.makedirs(args.output_dir, exist_ok=True)
    cleared_stale_files = _clear_stale_outputs(args.output_dir)
    sel = select_energyplus(args)
    if "error" in sel:
        print(json.dumps(dict(sel, idf_path=args.idf_path), indent=2))
        sys.exit(2)

    # -r/--readvars runs ReadVarsESO after the simulation, which is what actually
    # produces eplusout.csv/eplusmtr.csv from eplusout.eso/eplusout.mtr -- without
    # it those two files are silently never written, forcing a manual ReadVarsESO
    # postprocessing step every time a time-series chart or meter CSV was needed
    # (without it the time-series and meter CSV are not written).
    cmd = [sel["exe"], "-r", "-w", args.epw_path, "-d", args.output_dir, sel["idf"]]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        print(json.dumps({
            "error": "energyplus_executable_not_found",
            "command": cmd,
        }, indent=2))
        sys.exit(127)

    err_summary = parse_err_file(os.path.join(args.output_dir, "eplusout.err"))

    key_file_status = {
        kf: os.path.isfile(os.path.join(args.output_dir, kf)) for kf in _KEY_FILES
    }

    crash = _detect_crash(proc.returncode, args.output_dir)

    report = {
        "idf_path": args.idf_path,
        "idf_run_path": sel["idf"],
        "energyplus": sel["info"],
        "epw_path": args.epw_path,
        "output_dir": args.output_dir,
        "process_exit_code": proc.returncode,
        "process_stdout_tail": proc.stdout[-2000:] if proc.stdout else "",
        "process_stderr_tail": proc.stderr[-2000:] if proc.stderr else "",
        "key_files": key_file_status,
        "cleared_stale_files": cleared_stale_files,
        "crash": crash,
        "errors": err_summary,
    }
    print(json.dumps(report, indent=2))

    success = proc.returncode == 0 and err_summary["fatal_count"] == 0 and not crash["detected"]
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
