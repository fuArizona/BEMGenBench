# Annotation guideline

How the reference IDF of a case is annotated: what an annotator writes in the comment of each field, how the verdict "the documents give this value" is decided, what to do in the hard cases, and how a second annotator checks the work. The guideline was written after the 22 references of version 0.1.0 were made, from the rules that were applied; the annotation of 0.1.0 was done by the authors only, and a second annotator has not yet applied this guideline (see section 6).

Related pages: the score rests on these comments (`design.md`, "Which values have a documentary basis"); how a reference was made (`reference_reduction.md`); how to add a case (`adding_a_case.md`).

## 1. What the annotator does

For every field of `cases/<id>/output/reference.idf` the annotator writes a comment that says where the value comes from. The comment is the **only** thing that decides whether the field is scored: the evaluator reads the note of each field, and `documented_only.idf` (the base) keeps the fields whose note says that the documents give the value and leaves the others blank. The annotator does not decide scores; they decide verdicts, one per field, and give the reason.

## 2. The note of a field

Format: the value, then `!- <field label>`, then two or more blanks, then the **note**. The note starts with one of these forms.

| Verdict | Form of the note | Example |
|---|---|---|
| The documents give the value | `Source: <document and place>.` | `!- Design Flow Rate {m3/s}  Source: xlsx raw_data!T401 Infiltration Through Entrances = 0.902835 m3/s.` |
| The value is calculated from a value that the documents give | `Derived from <document and place>: <the calculation>.` | `!- X,Y,Z ==> Vertex 4 {m}  Derived from: X = W = 15.2428 m; Y = W / 2 = 7.6214 m; Z = 10 ft x 0.3048 = 3.0488 m.` |
| The documents do not give the value, EnergyPlus needs one | `ASSUMED: <what and why>`, or `Required by EnergyPlus: <why>`, or `Kept: prototype value` | `23.1;  !- Version Identifier  Required by EnergyPlus`; `6;  !- Number of Timesteps per Hour  Kept: modelling choice (not in the documents).` |
| The documents do not give the value, the field is left blank | `Not in <document>: left blank = EnergyPlus default (<value>)` | `,  !- Loads Convergence Tolerance Value {W}  Not in input1.txt: left blank = EnergyPlus default (0.04)` |

Rules for writing the note:

1. **One verdict per note.** Do not mix "Source" and "ASSUMED" in one note. If a value comes partly from a document and partly from an assumption, split the object so that each field has one source, or write the note for the part that decides the value.
2. **Name the place.** A file name, a sheet and cell, a page, a table number or a line (`xlsx Schedule Summary row 612`, `Table 24`, `input1.txt`). A reader must be able to find the value in the input documents from the note alone.
3. **The negation wins.** A note that names a document and also says "not in" or "assumed" is not scored (the evaluator applies the same rule). Write "Not in the xlsx: ..." and not "xlsx does not give ...".
4. **Write the unit conversion.** If the document says 9 ft and the IDF says 2.7432 m, the note is `Derived from <place>: 9 ft x 0.3048 = 2.7432 m`, so that a reader can check it.
5. **No file names, version numbers or folder paths of the benchmark itself** in the comments of the IDF (the comments describe the building and its documents, not the benchmark).
6. **No personal data** in the comments or in the traceability files.

## 3. Deciding the verdict: which values the documents give

Go through these questions in order for each field. The first yes decides.

1. **Is the value written in an input document** (a cell, a table, a sentence, a drawing label), possibly in another unit? -> `Source:` (or `Derived from:` if a unit conversion or a stated formula is applied).
2. **Is it calculated from values that the documents give, with a rule that the documents or the physics state** (an area from a length and a width, a conductivity from a U-value and a thickness, a total from a density and an area)? -> `Derived from:` with the calculation. A calculation that needs an input that the documents do not give is not a derivation: -> ASSUMED.
3. **Does EnergyPlus need a value that no document gives?** -> `ASSUMED:` or `Required by EnergyPlus:` with the reason. Choose a value that makes the model run and is plausible; do not tune it.
4. **Does the field have to exist, but the documents say nothing and EnergyPlus has a default?** -> leave it blank with `Not in <document>: left blank = EnergyPlus default (...)`. A blank field equal to the default is not scored.
5. **Does nothing in the building use the object** (a construction, a material, a schedule that nothing refers to) and no document gives it? -> remove the object. A reference does not ask the system for what is not in its input.

If none of these decides, leave the field without a verdict and put the question in the traceability notes: the evaluator counts such a field as **undetermined** (not scored) until the annotator decides it (`reference_reduction.md`, step 9).

## 4. Hard cases

| Case | What to do |
|---|---|
| **A value is in two documents and they disagree** | Use the document that is the primary one for the case (`case.yaml` and the traceability notes name it; in the residential cases with a spreadsheet, the spreadsheet), write `Source:` for it and mention the other value in the note (`xlsx C20 = 10; the report says 12`). |
| **The documents give a range or a rounded value** | Use the value as stated and say so; do not pick a more exact value from another source. |
| **The documents give a total, the IDF needs parts** (one lighting density for the zone, several `Lights` objects) | Split in a way that keeps the total; write `Derived from <place>: <split rule>`; the evaluator compares the total per zone, not the split. |
| **A schedule** | Set each clause to the hourly values of the document row named in the note; if a document gives only a rule ("open 8 to 18"), write the clauses from the rule and say so. A difference of the schedule from the document larger than 0.06 is reported in the traceability notes and not hidden. |
| **A drawing or a plan gives a dimension** | `Source:` with the name of the file and the label read; if the dimension is measured on the image, write `Derived from <file>: measured ...` and give the scale. |
| **Geometry (vertices)** | Vertex coordinates are not scored (`design.md`, "Geometry"). Write the formula that gives each coordinate from the documented dimensions (`Derived from: X = W = ...`). If the polygons of the reference do not add up to the document total, name the document total in `case.yaml` (`ref_floor_area`, ...). |
| **HVAC** | The system type and the sizes or efficiencies that the documents give are `Source:`; what EnergyPlus requires to run the system is `Required by EnergyPlus:`. The evaluator compares the system by type. |
| **A value that is plausible but written nowhere** (for example a typical occupancy density) | ASSUMED. Do not write `Source:` for a value that you believe the authors of the document would have used. |
| **The document is silent about a whole object that EnergyPlus needs** (`Version`, `SimulationControl`, `Timestep` ...) | Required by EnergyPlus; not scored. |

## 5. After annotating: checks the annotator runs

1. `python evaluator/evaluate.py --self-check`: every reference scores 100 % against its base. If not, a comment or the base script has an error.
2. `energyplus -w <weather.epw> reference.idf` ends with `EnergyPlus Completed Successfully`, 0 Severe.
3. `python tools/make_documented_only_idf.py --case <id>` and read `docs/documented_only_summary.json` for the case: the number of kept and removed fields must be plausible; look at the largest groups of removed fields and at any **undetermined** group.
4. Read the base next to the input documents once: every kept value must be findable in the documents from its note; every document value that matters (areas, U-values, loads, schedules, HVAC type) must be in the base.
5. Fill the traceability workbook (`traceability/doc_to_idf_map.xlsx`): one row per document value, with the verdict MATCH, CHANGED, MISSING or NOT IN IDF.

## 6. Second annotator (agreement check)

Status: **planned, not done**. Version 0.1.0 has no second annotator and no agreement measure (`DATA_CARD.md`). The check is as follows, so that any person with EnergyPlus modelling experience can do it.

1. **Material.** The input documents of the case, this guideline, the reference's IDF **without its comments** (the second annotator must not see the first annotator's verdicts), and the weather file if they want to run it.
2. **Sample.** About 20 % of the fields of every case, drawn at random with a fixed seed, so that every object class of the case is represented (all classes with fewer than 5 fields are read in full). The sample list is made by a script; the annotator does not choose the fields.
3. **Task.** For each sampled field the second annotator writes one verdict: `doc` (the documents give the value), `nodoc` (not given) or `derived` (given after a calculation or unit conversion), and where it is found in the documents. They may mark a field `cannot decide` and say why.
4. **Agreement.** Compare the verdict with the first annotator's verdict (`doc` and `derived` count as the same class: scored). Report, by case and by object class: the share of fields on which they agree and Cohen's kappa. For every disagreement give the reason in one sentence, and say whether the reference was changed (if the first annotator was wrong) or the guideline was made clearer (if the rule was unclear).
5. **Report.** Add the numbers, the number of fields read, the time used and the background of the second annotator (years of EnergyPlus modelling experience, and whether they are an author) to `DATA_CARD.md` and the paper. A change of the reference that changes a score needs a new version number of the benchmark (stated in the release notes).
6. **Independence.** Prefer a person who did not write the references. An author who checks their own annotations later gives a weaker result; say so in the report.

## 7. Known limits of the annotation

- One annotator wrote and checked the references of 0.1.0; the checks of section 5 show consistency (the reference scores 100 % against itself and runs), not that every verdict is correct.
- Where the documents are ambiguous, the verdict is a judgement; sections 3 and 4 say how the judgement was made so that another annotator can repeat it or disagree with a reason.
- Hundreds of fields had no verdict at first and were decided afterwards by the authors (`reference_reduction.md`, step 9); the verdicts are in the comments of `reference.idf` and can be read and challenged.
