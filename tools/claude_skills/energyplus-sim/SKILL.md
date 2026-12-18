---
name: energyplus-sim
description: Run an EnergyPlus building energy simulation given an IDF file, an EPW weather file, and an output directory. Use when the user wants to simulate a single EnergyPlus model, run a specific IDF, or execute a building energy simulation. Trigger for any request to run, execute, or simulate a single EnergyPlus IDF.
argument-hint: <idf_path> <epw_path> <output_dir>
allowed-tools: [Read, Glob, Bash]
---

# EnergyPlus Single Simulation Runner

Run one EnergyPlus simulation via the bundled Python script `scripts/run_sim.py`, which handles input validation, execution, and structured `eplusout.err` parsing deterministically (rather than via ad-hoc bash/grep).

## Usage

```
/energyplus-sim model.idf weather.epw ./output
```

Arguments (from `$ARGUMENTS`):
1. **IDF path** — path to the EnergyPlus input file (`.idf`)
2. **EPW path** — path to the weather file (`.epw`)
3. **Output directory** — directory where simulation results are written

If any argument is missing, ask the user to provide it before proceeding.

## Which EnergyPlus runs the IDF

`run_sim.py` reads the `Version` object of the IDF and starts the matching local installation (`C:\EnergyPlusV*`, `ENERGYPLUS_DIR`, the folder of `energyplus` on the PATH; the version of an installation is read from its `Energy+.idd`). The `energyplus` on the PATH is no longer used when an installation of the IDF's version exists.
- **An installation of the IDF's version exists:** it runs the IDF as it is.
- **None exists** (for example a 23.2 IDF when 22.2, 23.1 and 26.2 are installed): the IDF is upgraded with the local `Transition-Vx-to-Vy.exe` programs (`PreProcess/IDFVersionUpdater`) to the NEAREST HIGHER installed version that the programs reach (23.2 -> 24.1 -> 24.2 -> 25.1 -> 25.2 -> 26.1 -> 26.2), and the upgraded copy `<idf name>.updated_to_<version>.idf` (written into the output folder, never overwritten) is simulated. The input IDF is not changed; the programs run on copies in a temporary folder (the installation is only read). A file is never downgraded: an IDF newer than every installation stops with `error: no_runnable_energyplus`.
- **No usable `Version`** (a placeholder such as `VERSION,.;`): the `energyplus` on the PATH, as before.
- Options: `--update off` (do not upgrade: stop with `error: no_energyplus_of_the_idf_version`), `--energyplus-dir <installation folder>` (force that installation, the IDF version is not checked).
- The JSON report has `energyplus` (`idf_version`, `energyplus_version`, `energyplus_root`, `selected_by`, `version_update` with every step and the upgraded file) and `idf_run_path` (the file that was really run). Errors of the selection exit with code 2 (like a missing input) and a JSON `error` / `detail`. Helper: `scripts/ep_versions.py`.

---

## Instructions

1. Parse `idf_path`, `epw_path`, `output_dir` from `$ARGUMENTS`.

2. Run the bundled script with the Bash tool:

```bash
python "<skill_dir>/scripts/run_sim.py" "<idf_path>" "<epw_path>" "<output_dir>"
```

Replace `<skill_dir>` with this skill's own directory (the directory containing this `SKILL.md`).

3. The script prints a single JSON object to stdout and exits non-zero on failure. Parse the JSON. Key fields:
   - `error` — present only if input files were missing or the `energyplus` executable was not found; report this directly to the user and stop.
   - `process_exit_code` — 0 means the EnergyPlus process ran to completion.
   - `key_files` — booleans for whether `eplusout.err`, `eplusout.eso`, `eplusout.sql`, `eplusout.end`, `eplustbl.csv`, `eplusout.csv`, `eplusmtr.csv` were produced **by this run**: before running, the script deletes any of these seven files left in `output_dir` by an earlier run (so a run that dies early cannot be mistaken for the previous one), and lists what it deleted in `cleared_stale_files`.
   - `crash` — `{detected, reason}`. `detected: true` means EnergyPlus exited non-zero **without a usable `eplusout.err`** (missing, empty, or without an `EnergyPlus Completed/Terminated` line): a crash or start-up failure, not an ordinary Fatal. Report it as a crash with `reason` and the `process_stderr_tail`; do not describe it as a clean run with 0 Fatal. It also makes `success` false.
   - `errors.warning_count` / `errors.severe_count` / `errors.fatal_count` — counts from `eplusout.err`. `warning_count`/`severe_count` are taken from EnergyPlus's own final "N Warning; M Severe Errors" line when present (the script's line-by-line tally can over-count by 1 per recurring message); if the two disagreed, `errors.count_discrepancies` records `{tally, used}` for each affected count.
   - `errors.severe_lines` / `errors.fatal_lines` — up to 20 literal lines of each, for diagnosis.

4. Report to the user:
   - Whether the run succeeded (`process_exit_code == 0` and `fatal_count == 0`).
   - Which key output files were produced (flag any missing ones).
   - Warning / severe / fatal counts.
   - If `fatal_count > 0` or the run failed: quote the fatal line(s) and summarize the likely cause to help the user diagnose the issue.

5. If the script reported `error: energyplus_executable_not_found`, ask the user for the installation folder and retry with `--energyplus-dir <folder>`.

## One run per folder

`run_sim.py` stops with `error: output_dir_in_use` (exit 2, nothing run) when `<output_dir>` already holds a result file of an earlier run. Give a new folder (for example `<name>.v2`), or pass `--allow-reuse` (the old files are deleted). Folders under a temp or scratch path may be reused.
