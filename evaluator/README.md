# Evaluator

```bash
python evaluator/evaluate.py --case cases/<case_id> --candidate <file.idf> --out <folder>
python evaluator/evaluate.py --all --candidates-dir <folder with <case_id>.idf> --out <folder>
python evaluator/evaluate.py --self-check --out <folder>
```

Options: `--base reference|documented_only` (the file that a user-generated IDF is compared with; default since 2026-12-02: `documented_only` when the case has an `output/documented_only.idf`, else `reference`; with `documented_only` the documented values are those of `documented_only.idf` and the structure the engine pairs by is added from `reference.idf`, see `engine/idf_overlay.py`; the geometry totals come from `reference.idf`), `--geom-tol 0.05` (tolerance of the check of the geometry totals), `--energyplus <folder>` (an EnergyPlus installation; otherwise `ENERGYPLUS_DIR`, `ENERGYPLUS`, `energyplus` on the PATH or the usual install folders), `--cases a,b` (a subset), `--top N` (differences listed per case), `--no-run` (do not run each user-generated IDF once in EnergyPlus: the run, Yes / No, not part of the score, is the default since 2026-11-22; `--run` is kept for old command lines), `--weather-dir <folder>` (the EPW files of the cases for `--run`; default `data/weather`), `--run-timeout <seconds>` (default 1800 per case), `--adjusted-score` (the main score includes the keys given back by equivalent constructions and by the verdicts of a judge, `--judgements`; the strict score is `score_strict`), `--judgements <file or folder>` (verdicts on the construction pairs the evaluator could not decide), `--no-schedules-8760` (do not run the schedules that differ by day type in EnergyPlus as 8,760-hour series: by default that comparison is the FINAL one for such a pair, the same series = the same schedule; since 2026-12-02 the series are made in Python for the run year of `case.yaml` (`engine/schedule_year.py`): no program and no weather file are needed).

With `--no-run` the evaluator does not run the user-generated IDF in EnergyPlus and prints `runs in EnergyPlus: not checked`; it is the default to run it (and not with `--self-check`).

Python 3.9 or later; no package to install.

## Layout

- `evaluate.py`: the command line; reads `case.yaml`, removes the comments of the user-generated IDF, calls the engine (the geometry classes are left out of it), checks the three geometry totals (reported under `geometry`, not in the score), adds the groups, the optional simulation and the summary.
- `engine/`: the comparison.
  - `idf_basis.py`: which fields have a documentary basis (the comment rules);
  - `idf_flatten.py`, `idf_schema.py`, `idf_values.py`: IDF reader, schema of the EnergyPlus installation, value rules;
  - `idf_pair.py`, `idf_sched.py`, `idf_intensity.py`, `idf_hvac.py`: pairing of objects, schedules, loads per m2, HVAC types;
  - `kvor_doc.py`, `idf_doc_compare.py`: the score (and the Object KVOR) and the command line of the engine;
  - `key_info.py`: the fields that count as key information and the check of which of them the documents lack (`lack_key_info`; the list is in this file);
  - `calendar_check.py`: do the two files simulate the same calendar (`calendar_check`);
  - `schedule_kvor.py`: the schedules counted as schedules, and the key score without the schedule keys (`schedule_score`);
  - `idf_judge.py`: the requests for a judge of the construction pairs that `idf_equiv.py` cannot decide, and the reading of its verdicts (`--judgements`; the judge runs outside the evaluator; see `calibration/README.md`);
  - `idf_equiv.py`: the same quantity written another way (constructions by thermal resistance, windows by the U-factor and SHGC of EnergyPlus, outdoor air and ventilation per zone; `equivalences`; the keys it gives back: `docs/equivalence_rules.md`);
  - `schedule_8760.py` (the older run in EnergyPlus, now only used when no run year is given), `schedule_rescue.py`: the hourly series of the schedules that differ by day type (and, when the calendar of the two files differs, of those that are the same by day type, with the tolerance `--schedule-hour-tolerance`, default 1 % of the hours), and the second run of the engine in which a schedule with the same series is the same (`rescue`) or a schedule with more than the tolerance of different hours is a different one (`demote`) (the 8,760-hour comparison is the final one);
  - `idf_run.py`: the run of the user-generated IDF in EnergyPlus (on by default, `--no-run`);
  - `idf_update.py`, `idf_expand.py`: version transition and ExpandObjects with the programs of an installed EnergyPlus (only when needed);
  - `kvor_aligned.py`: the same comparison without the documentary filter (a supplementary number of the engine report);
- `tests/test_mutations.py`: mutation tests. A user-generated IDF is made from the reference IDF of a case (`doe_small_office`, `doe_warehouse`, `res_lupton_house` by default, or the case ids on the command line) by a known change and scored: a different writing of the same model (names of schedules, zones, materials, constructions and surfaces, a copy of a schedule under another name, order of the objects, number format, case, comments, `For:` day lists) must score exactly as the reference; a deleted object, a changed value or a changed hourly value must lower the score. About 30 seconds; a FAIL is a finding about the evaluator;
- `tests/test_judgements.py`, `tests/test_calibration.py`: the interface for a judge (verdict files made by hand) and the calibration set (`calibration/`);
- `tests/test_equivalences.py`: constructions, windows and air written another way (the layered-glazing tests need EnergyPlus and any EPW file; they are skipped without);
- `tests/test_schedule_8760.py`: the 8,760-hour comparison (needs EnergyPlus and any EPW file: give it on the command line or in `BEMGEN_TEST_EPW`);
- `tests/test_calendar.py`: tests of the actual year and of the calendar comparison;
- `engine/schedule_year.py`: a schedule as the hourly values of one calendar year made in Python (no EnergyPlus): 8,760 hours, 8,784 in a leap year; the calendar is the year of the documents only (weekday of every date; no holiday, no daylight saving); used by the 8,760-hour comparison of `evaluate.py` since 2026-12-02 (option `--run-year` of the engine); `tests/test_schedule_year.py` checks it against EnergyPlus hour by hour;
- `engine/idf_overlay.py`: the structure of the reference (zones, surfaces, constructions, run period ...) put under `documented_only.idf` for `--base documented_only`: every object of `reference.idf` that `documented_only.idf` does not have is added with its comments (so as `nodoc`), and every blank field of an object that `documented_only.idf` has (the vertices of a surface, a derived value of a schedule) is filled from the reference; the documented values judged are those of `documented_only.idf` and are never changed; The objects keep the order of the reference (the pairing of objects with the same content depends on it).
- `tests/test_overlay.py`: the reference against `documented_only.idf` gives 100 % of the keys and objects (`--all`: all 22 cases), the overlay itself, and the frame words of a schedule in `documented_only.idf`;
- `tests/test_example.py`: the numbers of `examples/lupton_walkthrough`, `examples/quick_service_walkthrough` and of the fixture `tests/fixtures/mini_room` (a room of 25 keys with a reference and three user-generated IDFs; not an example and not a benchmark case);
- `tests/test_croissant.py`: `data/cases.csv` and `croissant.json` are what `tools/make_croissant.py` writes (it runs the script, compares, and restores the old files); fails when a case, `CITATION.cff` or the version changed and the script was not run again.
- `tests/test_docstrings.py`: every module and every public function of `evaluator/` and `tools/` has a docstring (purpose, inputs, outputs); fails and lists what is missing.
- `tests/test_sched_year.py`: `Schedule:Day:Hourly` / `Day:Interval` / `Week:Daily` / `Year` read as hourly values (unit tests and a test on the fixture `evaluator/tests/fixtures/mini_room`) and the format check (`engine/idf_format_check.py`: cut file, missing semicolon, no Zone, line over 500 characters, no Space Name);
- `tests/test_engine.py`: tests of the engine with small synthetic IDFs; `tests/test_evaluate.py`: tests of `evaluate.py` (comments of the user-generated IDF ignored, vertices not compared, check of the geometry totals, which is not in the score).
- `examples/`: an example of a decisions file for the engine (not used by `evaluate.py`).

The files of the engine never change an input file and never write an IDF; they run EnergyPlus programs only in temporary folders.

## Result file

See `docs/design.md`, section "Output of a case".

The evaluator never debugs or edits the user-generated IDF: the quality of the user-generated IDF is the responsibility of whoever submits it. By default it runs the user-generated IDF once in EnergyPlus (`--no-run` switches it off), in a temporary folder (the file is only read) and reports Yes or No. A file that does not run, or is wrong, is only scored, and scores low.
