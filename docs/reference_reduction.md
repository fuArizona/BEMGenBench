# Reducing a prototype IDF to a reference

How the reference IDF of a DOE case was made from the prototype building model, step by step, and how a residential reference was made. Each step says what it does, why, and what it does to the data. The checks that follow the steps are at the end. A new case follows `docs/adding_a_case.md`; this page is the background of its section 2 for a reference that comes from an existing full IDF.

The scripts that did the steps for the 16 DOE cases and the six residential cases are working scripts of the authors and are not part of this repository. The steps are described here so that they can be repeated with any tool, and each step leaves a trace that can be checked in `cases/<id>/traceability/`.

## DOE cases (16): from the prototype IDF to `output/reference.idf`

| # | Step | What it does | Why | Effect on the data |
|---|---|---|---|---|
| 1 | Take the prototype | The DOE/PNNL prototype IDF of the building type (ASHRAE 90.1-2004, Buffalo, NY), converted to EnergyPlus 23.1 | A tested, running model is the starting point | A full IDF with thousands of values; for nine cases it is kept as `traceability/full/reference_full.idf` |
| 2 | Read the two documents | For each value of the building (zones, areas, constructions, loads, schedules, HVAC), write down whether the PNNL scorecards (xlsx) or the NREL report (PDF) give it, and where | The score rests on what the documents give | A map from document value to IDF field (`traceability/doc_to_idf_map.xlsx`) with the verdicts MATCH, CHANGED and NOT IN IDF |
| 3 | Set the document values | Where the prototype differs from a document, set the value of the document (window U-factor and solar heat gain from the NREL tables, wall and roof U-values, slab F-factor) | Values from the documents replace the prototype values | The values marked CHANGED in the map |
| 4 | Remove what no document shows | Remove objects that nothing uses and that no document gives (for example skylights that the xlsx pictures do not show, unused constructions and materials) | A reference must not ask the AI for what is not in its input | Fewer objects; the removals are listed in the traceability notes |
| 5 | Leave blank what the documents do not give | Blank the fields that no document gives and that EnergyPlus does not require (for example the visible transmittance of a glazing) | Same | Blank fields equal the EnergyPlus default |
| 6 | Write the HVAC with templates | Express the HVAC with `HVACTemplate` objects (run with `energyplus -x`) and keep the values that the documents give | Short and readable; the HVAC is compared by system type anyway | A short HVAC block; the few fields that EnergyPlus needs are written and marked as not from the documents |
| 7 | Set the schedules from the xlsx | Set each schedule clause to the hourly values of the xlsx row named in its comment; merge the clauses of the design days into the weekday clause | The documents give the hourly values, and the comparison reads them back | Schedules equal to the xlsx; differences larger than 0.06 are reported, not changed |
| 8 | Comment every field | Give each field `Source: <document and place>`, or `Derived from <document and place>: <how>`, or a note that it is not from the documents (`ASSUMED`, `Kept`, `Required by EnergyPlus`, `Not in <document>`) | The comments decide which fields are scored (`docs/design.md`, "Which values have a documentary basis") | Every field has a verdict; the vertex lines carry the formula that gives the coordinate from the dimensions |
| 9 | Check by hand | The authors read the comments against the documents and correct them | The comments are the most important manual part of the benchmark | Dozens of comments changed in all 22 cases; hundreds of undecided fields decided |
| 10 | Make the base | `python tools/make_documented_only_idf.py --case <id>` writes `documented_only.idf` | The base shows what a system is judged on | See `docs/documented_only_summary.json` |

## Residential cases (6): from the documents to `output/reference.idf`

There is no prototype to reduce. For each case a generator script turns the values of its documents (the spreadsheet, the text, the tables of the report, the plans) into the IDF: zones and geometry from the dimensions, constructions and window values from the tables, loads and schedules from the stated densities and hours, the HVAC from the system described. The output is edited by hand where the documents need a modelling decision. Steps 8 to 10 (comments, check by hand, base) are the same as above.

## Checks after the steps

1. **The reference runs.** `energyplus -w <weather.epw> reference.idf` ends with `EnergyPlus Completed Successfully` and no Severe message (`results/reference_runs/`).
2. **Self-check.** `python evaluator/evaluate.py --self-check` scores every reference 100 % against its base (`results/_self_check/`).
3. **Same key count against the reference alone.** `python evaluator/tests/test_overlay.py --all`.
4. **Mutation tests.** A copy of the reference, damaged in known ways, must score lower (`evaluator/tests/`).
5. **Not done:** a second person who reads the comments against the documents. The check is the authors' own (see `DATA_CARD.md`).
