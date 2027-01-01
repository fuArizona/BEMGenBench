# Validating the evaluator against human judgement

The evaluator decides by rules whether a value of a user-generated IDF is "the same" as the value of the reference (1 % tolerance, case-insensitive text, a field that names another object names its partner, and so on; see `design.md`). It is tested (self-check 100 %, mutation tests, control sets), but a test with files made by us does not show that the rules agree with what people call the same. This page is the protocol of that comparison, and the tools for it. **The comparison has not been made yet: nobody has judged a sample.** What exists is the protocol, the sampling tool and the analysis tool (tested with made-up answers only).

## What is compared

One pair is a value of the reference and the value at the same place in a real generated IDF. There are three kinds:

| Kind | One pair is | Example |
|---|---|---|
| field | one field of an object | the thickness of a layer |
| schedule | the 24 hourly values of one day type of a `Schedule:Compact` | the lights on a Saturday |
| load | the total of a load of one zone: people, lights, equipment per m2 of floor, or the infiltration flow | the lights of an office |

Schedules and loads are included because they hold most of the scored keys; a sample of fields alone would test a small part of the evaluator.

**Not covered:** objects and loads that are missing in the generated file, the schedule that a load names, the zone multipliers, the HVAC by system type, the geometry totals and vertices, the constructions that are compared as a whole, and the schedules whose verdict the comparison of the 8,760 hours changed. The pairing of the objects is not tested on its own either: the judges see the two objects that the evaluator paired. The construction pairs that the evaluator cannot decide need a person or a judge model by design (`evaluator/calibration/`).

## 1. Sample (200 pairs)

```bash
python tools/make_validation_sample.py --run <folder of IDFs of system 1> --run <folder of system 2> ... --n 200 --seed <number> --lang en --out validation/
```

The generated IDFs are real outputs of the systems that were run (`<case_id>.idf`). Use at least two systems, and residential and DOE cases. A question that comes back (the same field with the same two values) is asked once, and the key says how many scored keys it stands for. The sample is stratified by the kind, the verdict of the evaluator and how the two values differ: pairs near the limit (a small numerical difference, another name, a blank field) are taken more often than they occur, and pairs that are written the same in both files are few, because everybody gets them right. They only show whether a judge was attentive.

The tool writes the workbooks of the judges (`for_judges/`) and the key (`key/`). **Nobody who judges may open the key.** Note the seed, the systems and the table of strata that the tool prints.

## 2. Judges

Two people judge independently. Best are two people who know building energy modelling and did not take part in this benchmark. Say in the report who they are by role: whether a judge is an author, and what experience each has with EnergyPlus.

- A judge who is an author knows the rules and may lean towards the evaluator.
- A judge without experience can compare numbers and profiles with the explanations in the workbook, but may not know how much a difference matters. With such a judge the result is a preliminary check and not a validation by experts.

## 3. Judgement in two steps

The workbook shows for every pair the building, the field and its meaning, the unit, both values, the arithmetic difference, the default that the program uses for a blank field, and what a name stands for. It does not show the verdict of the evaluator or the system. The answers are `same`, `different` and `cannot tell`.

1. **Step 1, own judgement.** First the 10 pairs to practise, which are not counted, then the 200 pairs. The judge decides without any tolerance given: would you accept this value as the reference value? This is the main result, because the rules of the evaluator are not told to the judges.
2. **Step 2, by the rules.** The same pairs in another order with the written rules (1 %, and so on). Give these workbooks out only after both judges have finished step 1. It shows whether the evaluator applies its own rules as people read them. It is not evidence that the rules are right, and it can be left out when time is short.

The judges do not use an AI system and do not talk about the pairs until both have finished. Nobody changes an answer after seeing the key.

A third person settles the pairs on which the judges differ or one of them cannot tell. It should not be a judge, and not an author if one of the judges is an author. The third person gets these pairs without the answers of the judges:

```bash
python tools/validation_agreement.py --key validation/key --judge1 <file> --judge2 <file> --disputed validation/disputed_step1.xlsx
```

## 4. Report

```bash
python tools/validation_agreement.py --key validation/key --judge1 <file> --judge2 <file> --settled validation/disputed_step1.xlsx --out validation/agreement_step1.md
```

Run it once for each step. It gives:

- the number of `same`, `different` and `cannot tell` of each judge;
- the agreement and Cohen's kappa of the two judges;
- the agreement and kappa of the evaluator with **each** judge and with the settled verdict, with 95 % intervals;
- the same agreement weighted by the scored keys of each stratum, because the sample does not have the proportions of the score. Pairs that are written the same are left out there. This figure is approximate: it takes the pairs of a stratum as equal;
- the strata, the confusion table, and every pair on which the evaluator and the settled verdict differ.

For each of those pairs write the reason and say whether the evaluator has to change. With 200 pairs, an agreement of about 95 % has an interval of about plus or minus 3 points; the strata have wide intervals.

Publish the sample, the files of the judges (without their names, if they do not agree), the settled file and the report next to the version of the evaluator that was validated. Report the result whatever it is. A change of the evaluator after the validation needs a new check of the pairs that it touches.
