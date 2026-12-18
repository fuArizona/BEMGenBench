# Cases

The 22 cases of the benchmark: 16 DOE prototype buildings and 6 residential buildings. Every case is one folder, `cases/<id>/`, with the same layout. `key` and `object` counts are those of the base that the evaluator scores against (`output/documented_only.idf`): **12,563 keys and 2,615 objects** in all (version of 2026-12-06).

## The 16 DOE cases

All 16 are DOE/PNNL prototype buildings (ASHRAE 90.1-2004, Buffalo NY, climate zone 5A, run year 2017). They share the same two documents (one xlsx with all the buildings, one pdf report); `case.yaml` names the rows of the building in the xlsx (`prototype_key`).

| case | building | location of the weather file | keys | objects | `traceability/full/` |
|---|---|---|---:|---:|---|
| `doe_full_service_restaurant` | Full Service Restaurant | Buffalo, NY | 551 | 27 |  |
| `doe_high_rise_apartment` | High-rise Apartment | Buffalo, NY | 648 | 157 | yes |
| `doe_hospital` | Hospital | Buffalo, NY | 966 | 290 |  |
| `doe_large_hotel` | Large Hotel | Buffalo, NY | 1,377 | 137 |  |
| `doe_large_office` | Large Office | Buffalo, NY | 556 | 116 | yes |
| `doe_medium_office` | Medium Office | Buffalo, NY | 528 | 93 | yes |
| `doe_mid_rise_apartment` | Mid-rise Apartment | Buffalo, NY | 650 | 157 | yes |
| `doe_outpatient_healthcare` | Outpatient Healthcare | Buffalo, NY | 1,202 | 545 |  |
| `doe_primary_school` | Primary School | Buffalo, NY | 599 | 146 |  |
| `doe_quick_service_restaurant` | Quick Service Restaurant | Buffalo, NY | 550 | 26 |  |
| `doe_secondary_school` | Secondary School | Buffalo, NY | 824 | 250 |  |
| `doe_small_hotel` | Small Hotel | Buffalo, NY | 1,535 | 350 | yes |
| `doe_small_office` | Small Office | Buffalo, NY | 264 | 40 | yes |
| `doe_stand_alone_retail` | Stand-alone Retail | Buffalo, NY | 598 | 40 | yes |
| `doe_strip_mall` | Strip Mall | Buffalo, NY | 1,164 | 81 | yes |
| `doe_warehouse` | Warehouse (non-refrigerated) | Buffalo, NY | 254 | 32 | yes |
| | **16 DOE cases** | | **12,266** | **2,487** | 9 cases |

## The 6 residential cases

Each has its own documents (text, spreadsheet, report text, floor-plan images) and its own weather file.

| case | documents | location | keys | objects |
|---|---|---|---:|---:|
| `res_iunit` | iUnit (spreadsheet of inputs) | Denver, CO | 35 | 18 |
| `res_l100ac` | L100A, Colorado Springs (report text and figure descriptions) | Colorado Springs, CO | 88 | 30 |
| `res_l100al` | L100A, Las Vegas (report text and figure descriptions) | Las Vegas, NV | 88 | 30 |
| `res_lupton_house` | Lupton house (text description) | Lupton, AZ | 32 | 15 |
| `res_nzertf` | NZERTF (spreadsheet of inputs) | Gaithersburg, MD | 26 | 15 |
| `res_simply_family_house` | Simply family house (text, floor-plan images and an HVAC drawing) | Tucson, AZ | 28 | 20 |
| | **6 residential cases** | | **297** | **128** |

## What is in a case folder

```
cases/<id>/
  case.yaml                  the record of the case: family, location, weather file, run year, the files below
  input/                     what a system is given: the documents and run_conditions.txt (weather file and run year)
  output/
    reference.idf            the reference IDF: the expected result, every field commented with where its value comes from
    documented_only.idf      the reference with only the values that the documents give: the base of the scoring (not a model)
  traceability/              how the reference was made (below)
```

**Give a system only `input/`.** `output/` and `traceability/` hold the answer. A user-generated IDF is kept in a folder of your own, not in `output/` (see the [main README](../README.md#case-folder-layout)).

`traceability/` holds, for the reader who wants to check a value:

| file | what it is |
|---|---|
| `doc_to_idf_map.xlsx` (residential: `<document>_to_idf_map.xlsx`) | the map from the documents to the IDF: where each value of the IDF comes from |
| `not_in_documents.md` (DOE) | everything in the IDF that the documents do not give (needed by EnergyPlus, assumed, default) |
| `Appendix_IDF.txt`, `Appendix_en.md` | what the IDF holds beyond the documents: the IDF text that the documents do not give (values of the documents replaced by markers), and the same in words |
| `<document>.annotated.txt` (residential text cases) | the input text with the values marked |
| `class_keys.json` | the categories that the documents give without a value; each is one extra key of the adjusted score |
| `full/` (9 DOE cases) | the full DOE/PNNL prototype IDF (`reference_full.idf`), converted to EnergyPlus 23.1 and annotated, with its appendices and map workbook; the reference of the case is the short version of it |

## Adding a case

See [`docs/adding_a_case.md`](../docs/adding_a_case.md). The documentary basis of every field (`doc`, `nodoc`, `undet`) comes from the comments of `reference.idf`; the rules are in [`docs/design.md`](../docs/design.md).
