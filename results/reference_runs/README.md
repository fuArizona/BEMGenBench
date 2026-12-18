# Reference runs

EnergyPlus run of the reference IDF of each of the 22 cases (`cases/<id>/output/reference.idf`), made when the reference was generated: all files of the run (`reference.err`, `.eio`, `.rdd`, `.mdd`, `.audit`, `.bnd`, `.shd`, `.svg`, sizing and, for the residential cases, time-series files) except the IDFs, which stay in `cases/<id>/output/`.

- `summary.csv`: one line per case: completed successfully (from the last line of `reference.err`), number of Severe errors, number of warnings, elapsed time, EnergyPlus version, weather file of the case.
- Result: 22 of 22 runs completed successfully with 0 Severe and 0 Fatal errors, EnergyPlus 23.1.0.
- The weather file is the one named in `case.yaml`.
