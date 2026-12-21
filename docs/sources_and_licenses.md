# Sources and licenses

| Part | Author | License |
|---|---|---|
| Code (`evaluator/`) | BEMGenBench contributors | MIT, `LICENSE` |
| The six Residence cases (`cases/res_*`: input files, reference IDFs, `documented_only.idf`, traceability files), except the HERS BESTEST material of `res_l100ac` and `res_l100al` | BEMGenBench contributors | MIT, `LICENSE` |
| The HERS BESTEST material of `res_l100ac` and `res_l100al`; the files written by the systems under test | other sources, see below | not under the MIT license |
| The DOE cases and their documents, the weather files | other sources, see below | their own terms |

The DOE data, the HERS BESTEST material and the weather files below come from other sources and keep their own terms. This section says what each file is, where it comes from, which public statement of the rights-holder was read (and when), and what is not confirmed. **Status of 2026-12-21: enquiries were sent to PNNL and NREL on 2026-12-21; no answer has been received.** The terms below are the public statements that the maintainers read; they are not a licence grant by the rights-holders and not legal advice. Items marked "not confirmed" are open; if a rights-holder objects to the use of a file, the file is removed from the repository on request (see "Provenance and compliance" below).

## DOE cases (16)

| Files | Source | Terms |
|---|---|---|
| `cases/doe_*/input/PNNL_Prototype_Scorecards.xlsx` (the same file in the 16 DOE cases) | Pacific Northwest National Laboratory (PNNL), prototype building scorecards of the DOE commercial prototype building models (distributed with the prototype models at energycodes.gov) | US Department of Energy / PNNL publication. No license statement found on https://www.energycodes.gov/prototype-building-models (page read in part, 2026-12-04). The web policy linked from that page (https://www.energy.gov/web-policies) says that government information at DOE websites is in the public domain and asks for acknowledgement. Not confirmed by PNNL (enquiry sent 2026-12-21, no answer yet); the repository relies on the DOE statement above, which asks for acknowledgement: the file is credited to PNNL / DOE here and in `DATA_CARD.md`. |
| `cases/doe_*/input/U.S. Department of Energy Commercial Reference Building Models of.pdf` (the same file in the 16 DOE cases) | NREL report "U.S. Department of Energy Commercial Reference Building Models of the National Building Stock" (Deru et al., NREL/TP-5500-46861, 2011) | Report prepared under a DOE contract. Its notice (front pages of https://docs.nlr.gov/docs/fy11osti/46861.pdf, read 2026-12-04) is a government-sponsorship disclaimer; no license grant or public-domain statement was found there. The copy of the report in the repository comes from the Digital Scholarship repository of a university (cover page, read 2026-12-21) with this statement: "This Technical Report is protected by copyright and/or related rights … You are free to use this Technical Report in any way that is permitted by the copyright and related rights legislation that applies to your use. For other uses you need to obtain permission from the rights-holder(s) directly, unless additional rights are indicated by a Creative Commons license in the record and/or on the work itself." Not confirmed by NREL (enquiry sent 2026-12-21, no answer yet). The report is kept unchanged, with its notice and authors; it is used as an input document of the cases, and its redistribution in the repository rests on this statement and on the fact that it was prepared under a DOE contract. |
| `cases/doe_*/output/reference.idf` | Reduced from the DOE/PNNL ASHRAE 90.1-2004 prototype IDF of each building type (Buffalo, NY): only the data of the two documents above and what EnergyPlus needs to run. Edited and annotated by the benchmark authors. | Derived from the DOE/PNNL prototype models. Not confirmed: the license of the prototype models (EnergyPlus example and prototype files) is not stated on the pages read; the DOE statement above is the public statement relied on. Enquiry sent 2026-12-21 to PNNL, no answer yet. |
| `cases/*/output/documented_only.idf` (all 22 cases) | Made from the `reference.idf` of the case by `tools/make_documented_only_idf.py`: it keeps the fields whose note says that the documents give the value and leaves the others blank. Not edited by hand. | Same as the `reference.idf` of the case. |
| `cases/doe_*/input/run_conditions.txt` (the same file in the 16 DOE cases) | Written by the benchmark authors (the location, the weather file and the run year of the 16 DOE cases) | same as this repository (MIT) |
| `cases/doe_*/traceability/doc_to_idf_map.xlsx`, `not_in_documents.md` | Written by the benchmark authors | same as this repository |
| `cases/doe_*/traceability/full/` (nine DOE cases: `reference_full.idf`, appendices, map workbook, `Result_changes_vs_original.md`) | The DOE/PNNL Prototype Building Models (ASHRAE 90.1-2004, Buffalo, NY), converted to EnergyPlus 23.1, annotated and edited by the benchmark authors. A reference only; the benchmark is scored against the reduced `output/reference.idf`. | Derived from the DOE/PNNL prototype models. Not confirmed (same as `reference.idf`). Enquiry sent 2026-12-21 to PNNL, no answer yet. |

## Residence cases (6)

Author of the files of the six Residence cases, except the third-party material below: **BEMGenBench contributors**. License: **MIT** (`LICENSE`; `author` and `license` in each `case.yaml`). This is the declaration of the maintainers of the benchmark. The spreadsheets of `res_iunit` and `res_nzertf` were compiled by the maintainers.

**Third-party material (not under the MIT license), cases `res_l100ac` and `res_l100al`:** `input/L100A.pdf`, `input/L100A_Text*.txt` and their annotated copies `traceability/L100A.annotated.pdf` and `traceability/L100A_Text*.annotated.txt` are pages and text of the NREL report "Home Energy Rating System Building Energy Simulation Test (HERS BESTEST): Volume 1; Tier 1 and Tier 2 Tests; User's Manual" by R. Judkoff and J. Neymark. The report keeps its own terms; no rights statement of this report was read for this release; an enquiry to NREL was sent 2026-12-21, no answer yet (not confirmed). `input/L100A_Figures.txt` and its annotated copy describe figures of the report; the figures keep the terms of the report. The `license: MIT` line of the two `case.yaml` files does not cover this material.

| Case | Files |
|---|---|
| `res_lupton_house` | `input/input1.txt`, `output/reference.idf`, `traceability/` |
| `res_simply_family_house` | `input/info.txt`, the floor-plan images and `HVAC.png` of `input/`, `output/reference.idf`, `traceability/` |
| `res_iunit` | `input/iunit_epc_inputs.xlsx`, `output/reference.idf`, `traceability/` |
| `res_l100ac`, `res_l100al` | `input/L100A.pdf`, `L100A_Text*.txt`, `L100A_Figures.txt`, `output/reference.idf`, `traceability/` |
| `res_nzertf` | `input/nzertf-inputs.xlsx`, `output/reference.idf`, `traceability/` |

Anyone who adds a file to these cases must be able to license it under the MIT License.

## Provenance and compliance

- **How the data were collected.** The input documents are public downloads of the sources named above, copied unchanged (the PDF and spreadsheet of the DOE cases are the same files in the 16 cases). The six residential input sets are documents of published or provided buildings (the two HERS BESTEST cases come from the NREL report; the spreadsheets of the iUnit and the NZERTF house were compiled by the maintainers); see the table of the residential cases. The reference IDFs were written by the maintainers from these documents; each field carries a note that says where its value comes from, and `documented_only.idf` is made from them by a script. The maintainers made the annotation; there was no second annotator (see `DATA_CARD.md`).
- **Informed consent.** No human subjects took part in the collection or the annotation (no survey, no interview, no crowd work), so informed consent does not apply.
- **Conditions of use, modification and redistribution by category.**

| Category | Use | Modification | Redistribution |
|---|---|---|---|
| Code, the six residential cases except the HERS BESTEST material, tools, traceability files written by the maintainers | MIT License | MIT License | MIT License: keep the copyright notice and the licence text |
| DOE and NREL documents, the prototype-derived IDFs (`reference.idf`, `full/`), the HERS BESTEST material | for research on this benchmark, with acknowledgement of the source (DOE / PNNL / NREL) | derived files (`reference.idf`, `documented_only.idf`) are edited; mark a changed copy as changed and keep the credit | not covered by the MIT License; follow the original terms; do not remove the notices of the reports |
| Weather files | as the terms of the source site | not changed | not stored in the repository; download with `data/weather/download_weather.py` |
| Files written by the systems under test | for research on this benchmark | n/a | not in the repository; follow the terms of the provider of the model |

- **If a rights-holder objects.** Open an issue of the repository or write to the maintainers: the file is removed from the repository and, if needed, from the next release; the score of the case can be kept on the reference that does not contain the file.
- **Open items.** The enquiries to PNNL (scorecards, prototype models) and NREL (the two reports) were sent on 2026-12-21; no answer has been received. When an answer arrives, it and its date are written into this file; without an answer this file keeps the statement of the date above.

## Weather files

`data/weather/weather_files.csv` lists the download link, the checksum and the cases of each file, and `data/weather/download_weather.py` downloads them. All seven files are downloaded from climate.onebuilding.org (TMY3 files of US stations and TMYx 2011-2025 files); the TMY3 data originate from the US National Solar Radiation Database / NREL and are distributed for EnergyPlus.

## Files written by the systems under test

Generated IDF files, their run records and their scores are not in this repository; the authors give them on request, for research on this benchmark, labelled with the product or model that wrote them, and they are not placed under the MIT license. The chat products were used with personal accounts. The provider terms and model licenses read on 2026-12-04 contain no clause found to forbid publishing evaluation results (not all pages were read in full). Several providers restrict the use of outputs to train other models; users of the files must follow those terms.

## EnergyPlus

EnergyPlus is not included. The evaluator needs an installation of EnergyPlus 23.1 (its schema; the transition programs if a candidate has another version, and ExpandObjects for HVACTemplate objects; and the `energyplus` program, which by default runs a candidate once with the weather file of its case; with `--no-run` the evaluator does not run a candidate). EnergyPlus is a product of the US Department of Energy and licensed under its own terms.
