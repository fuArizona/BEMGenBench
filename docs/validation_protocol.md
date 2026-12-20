# Validating the evaluator against human judgement

The evaluator decides by rules whether a value of a user-generated IDF is "the same" as the value of the reference (1 % tolerance, case-insensitive text, a field that names another object names its partner, and so on; see `design.md`). It is tested (self-check 100 %, mutation tests, control sets), but a test with files made by us does not show that the rules agree with what a modeller calls the same. This page is the protocol of that comparison, and the tools for it. **The comparison has not been made yet: nobody has judged a sample.** What exists is the protocol, the sampling tool and the analysis tool (tested on synthetic judgements only).

## What is compared

The unit is one comparison of an ordinary field: an object of the reference (class, name, field), its value, and the value of the paired object of a real candidate IDF. The evaluator's verdict is `same` or `different`; a human gives the same two verdicts. Not in the sample, because the evaluator does not decide them field by field: schedules (compared by their hourly values), loads per m2 of zone, the geometry totals, the HVAC compared by system type, objects that are missing as a whole, and the equivalences of constructions. They need their own checks; the construction pairs that the evaluator cannot decide (judgement requests) need a person or a judge model by design (`evaluator/calibration/`).

## 1. Sample (about 200 comparisons)

```bash
python tools/make_validation_sample.py --run <folder of IDFs of system 1> --run <folder of system 2> ... --n 200 --seed 1 --out validation/
```

The candidates are real outputs of the systems that were run (the run folders `<case_id>.idf`). The sample is stratified by the verdict of the evaluator and the kind of the field: same / different with a number, same / different with a text, a blank candidate field that the evaluator calls missing, and a blank candidate field that it calls the same (the schema default). Each stratum gets an equal share; what a small stratum cannot fill goes to the others; the cases and the systems are taken in turn; the draw is seeded. Use at least four cases, residential and DOE, and at least two systems. Report the numbers per stratum that the tool prints (`pool:` line).

It writes `sample_for_judges.csv` (no verdict of the evaluator) and `sample_key.csv` (the verdicts; keep it away from the judges).

## 2. Judgement

Two modellers judge independently, each in their own copy of `sample_for_judges.csv`, filling `judge_verdict` (`same` or `different`) and, for every pair that is not obvious, `reason`. They do not see the evaluator's verdict or each other's file. The rules they apply:

1. The documents of the case (`cases/<id>/input/`) give the value. The reference value is given to the judge; the question is whether the candidate value is the same value for the purpose of describing this building.
2. Numbers are the same within 1 % relative (a field in metres within 1 mm); the same quantity in another unit counts as the same once converted.
3. Text is the same if it is the same after case and surrounding blanks are ignored; a name of another object is the same if it names the same partner object (the partner may have another name).
4. A blank candidate field is the same only if the schema default equals the reference value.
5. A value that is physically equivalent but written another way (another unit, a rounded number) is `same` if it is within the tolerance of rule 2; an answer that needs a different rule is `different` and the reason says so.

A third person (or a discussion of the two judges, noted in a `settled.csv` with the columns `id`, `verdict`) settles the pairs on which the judges differ. If the judges are the authors, say so and put the bias in the limits; external modellers are more robust.

## 3. Report

```bash
python tools/validation_agreement.py --key validation/sample_key.csv --judge1 j1.csv --judge2 j2.csv [--settled settled.csv] --out validation/agreement.md
```

It gives the agreement and Cohen's kappa of the two judges, the agreement and kappa of the evaluator with the settled human verdict (with a 95 % Wilson interval), by stratum and for all, the confusion table, and the list of the pairs on which the evaluator and the human verdict differ. For each of those pairs write the reason and say whether the evaluator has to change. With 200 pairs, an agreement of about 95 % has an interval of about plus or minus 3 points; the strata have wide intervals (about 40 pairs each).

Publish the sample, the two judgement files, the settled file, the report and the names of the roles of the judges (not of the persons, if they do not agree) next to the version of the evaluator that was validated. A change of the evaluator after the validation needs a new check of the pairs that it touches.
