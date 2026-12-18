#!/usr/bin/env python3
"""ep_versions.py - which local EnergyPlus runs an IDF, and the upgrade of an IDF that no local version can run (used by run_sim.py).

  idf_version(text)                  "23.1" from the Version object of an IDF text, or None (no Version object, or a placeholder like `VERSION,.;`)
  installed()                        {(major, minor): root folder} of the local installations (C:\\EnergyPlusV*, ENERGYPLUS_DIR, the folder of `energyplus` on the PATH)
  resolve(text, installs=None)       -> dict(mode, version, target, reason): which installation runs this IDF
        mode "exact"    an installation of the IDF's version exists: it runs the file as it is
        mode "upgrade"  none exists: the file is upgraded to the NEAREST HIGHER installed version that the local transition programs reach, then run
        mode "none"     the IDF has no version, or is newer than every installation, or no chain of transition programs reaches a higher installed version (reason says which)
  upgrade(text, v_from, v_to)        -> dict(text, steps, reason): the IDF text in version v_to, by the Transition-Vx-to-Vy.exe programs of PreProcess/IDFVersionUpdater

Every transition runs in a temporary folder with COPIES of the program, its two IDD files and the report-variable table: the installation is only read, never written, and the input is not changed.
A file is never downgraded. A step succeeds when the program exits 0, prints no `** Fatal **` and the result has the new Version; its Severe messages (a partial file has some) are only reported."""
import glob
import os
import re
import shutil
import subprocess
import tempfile


def tuple_of(v):
    m = re.match(r"\s*(\d+)\.(\d+)", str(v or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def idf_version(text):
    body = re.sub(r"!.*", "", text)
    m = re.search(r"^\s*Version\s*,\s*(\d+\.\d+)", body, re.M | re.I)
    return tuple_of(m.group(1)) if m else None


def _root_version(root):
    """(major, minor) of an installation, from the first lines of its Energy+.idd (`!IDD_Version 23.1.0`)"""
    try:
        with open(os.path.join(root, "Energy+.idd"), encoding="utf8", errors="replace") as f:
            for _ in range(5):
                m = re.match(r"!IDD_Version\s+(\d+)\.(\d+)", f.readline())
                if m:
                    return (int(m.group(1)), int(m.group(2)))
    except OSError:
        pass
    return None


def _candidate_roots():
    out = []
    for r in [os.environ.get("ENERGYPLUS_DIR"), os.path.dirname(shutil.which("energyplus") or "")] + sorted(glob.glob(r"C:\EnergyPlusV*")) + sorted(glob.glob("/usr/local/EnergyPlus-*")):
        if r and r not in out and os.path.isdir(r):
            out.append(r)
    return out


def installed():
    res = {}
    for r in _candidate_roots():
        exe = os.path.join(r, "energyplus.exe") if os.name == "nt" else os.path.join(r, "energyplus")
        v = _root_version(r)
        if v and os.path.isfile(exe) and v not in res:
            res[v] = r
    return res


def exe_of(root):
    return os.path.join(root, "energyplus.exe") if os.name == "nt" else os.path.join(root, "energyplus")


def _updater_dirs():
    return [os.path.join(r, "PreProcess", "IDFVersionUpdater") for r in sorted(_candidate_roots(), reverse=True) if os.path.isdir(os.path.join(r, "PreProcess", "IDFVersionUpdater"))]


def available_steps():
    """{(from): dict(to, exe, idd_from, idd_to, csv)}: one step per version, from the first updater folder (newest installation first) that has the program and both IDD files"""
    steps = {}
    for d in _updater_dirs():
        for exe in glob.glob(os.path.join(d, "Transition-V*-to-V*.exe")):
            m = re.match(r"Transition-V(\d+)-(\d+)-\d+-to-V(\d+)-(\d+)-\d+\.exe$", os.path.basename(exe))
            if not m:
                continue
            a, b = (int(m.group(1)), int(m.group(2))), (int(m.group(3)), int(m.group(4)))
            ia, ib = os.path.join(d, "V%d-%d-0-Energy+.idd" % a), os.path.join(d, "V%d-%d-0-Energy+.idd" % b)
            if a in steps or not (os.path.isfile(ia) and os.path.isfile(ib)):
                continue
            csv = os.path.join(d, "Report Variables %d-%d-0 to %d-%d-0.csv" % (a + b))
            steps[a] = dict(to=b, exe=exe, idd_from=ia, idd_to=ib, csv=csv if os.path.isfile(csv) else None)
    return steps


def plan(v_from, v_to, steps=None):
    st = steps if steps is not None else available_steps()
    chain, cur = [], v_from
    while cur != v_to:
        s = st.get(cur)
        if s is None or s["to"] > v_to or len(chain) > 80:
            return None
        chain.append((cur, s))
        cur = s["to"]
    return chain


def resolve(text, installs=None):
    inst = installs if installs is not None else installed()
    v = idf_version(text)
    if not inst:
        return dict(mode="none", version=v, target=None, reason="no local EnergyPlus installation found")
    if v is None:
        return dict(mode="none", version=None, target=None, reason="the IDF has no usable Version object (a placeholder such as `VERSION,.;` or none)")
    if v in inst:
        return dict(mode="exact", version=v, target=v, reason=None)
    higher = sorted(k for k in inst if k > v)
    if not higher:
        return dict(mode="none", version=v, target=None, reason="the IDF is EnergyPlus %d.%d, newer than every local installation (%s): a file is never downgraded" % (v + (", ".join("%d.%d" % k for k in sorted(inst)),)))
    steps = available_steps()
    for t in higher:      # the nearest higher installed version that the transition programs reach
        if plan(v, t, steps) is not None:
            return dict(mode="upgrade", version=v, target=t, reason=None)
    return dict(mode="none", version=v, target=None, reason="no chain of Transition programs leads from %d.%d to a higher installed version (%s)" % (v + (", ".join("%d.%d" % k for k in higher),)))


def upgrade(text, v_from, v_to):
    res = dict(text=None, steps=[], reason=None)
    ch = plan(v_from, v_to)
    if ch is None:
        res["reason"] = "no chain of transition programs from %d.%d to %d.%d" % (v_from + v_to)
        return res
    tmp = tempfile.mkdtemp(prefix="epupd_")
    try:
        cur = text
        for a, s in ch:
            for f in os.listdir(tmp):
                os.remove(os.path.join(tmp, f))
            for src in (s["exe"], s["idd_from"], s["idd_to"], s["csv"]):
                if src:
                    shutil.copy(src, tmp)
            with open(os.path.join(tmp, "in.idf"), "wb") as f:
                f.write(cur.encode("utf-8"))
            p = subprocess.run([os.path.join(tmp, os.path.basename(s["exe"])), "in.idf"], cwd=tmp, capture_output=True, text=True, errors="replace", timeout=900)
            out = p.stdout + p.stderr
            m = re.search(r"Conversion Completed Successfully--\s*(\d+) Warning;\s*(\d+) Severe", out)
            step = dict(from_version="%d.%d" % a, to_version="%d.%d" % s["to"], exit_code=p.returncode, warnings=int(m.group(1)) if m else None, severe=int(m.group(2)) if m else None,
                        program=os.path.basename(s["exe"]))
            step["severe_lines"] = sorted({l.split("** Severe  **", 1)[1].strip() for l in out.splitlines() if "** Severe  **" in l})[:4]
            res["steps"].append(step)
            raw = open(os.path.join(tmp, "in.idf"), "rb").read()
            nxt = None
            for enc in ("utf-8-sig", "cp1252"):
                try:
                    nxt = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if p.returncode != 0 or "** Fatal **" in out or idf_version(nxt or "") != s["to"]:
                res["reason"] = "the transition %s -> %s failed (exit %s): %s" % (step["from_version"], step["to_version"], p.returncode, out.strip()[-300:].replace("\n", " | "))
                return res
            cur = nxt
        res["text"] = cur
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
