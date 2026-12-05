# Data sources

## Retrieval

Files were downloaded by the `data-drop` GitHub Actions workflow on 2026-12-05 (dataset
`53698f4ca3a729239d2036df`) and checked against the SHA-256 recorded at download time.
The build workspace itself cannot reach data.gouv.fr. Licence reported by the API: `fr-lo` / `lov2`
(Licence Ouverte).

## Observed in the files (2005-2025, 84 core files)

Command: a profiling pass with Python's `csv` module over every landed file, 2026-12-05.

| Property | Observation |
|---|---|
| Delimiter | `,` for 2005-2018 except `caracteristiques` 2009 (tab); `;` from 2019 |
| Encoding | `caracteristiques` 2005-2008 and 2010-2018 are Latin-1; the other core files decode as UTF-8 |
| File names | `caract`, `caracteristiques` and the misspelling `carcteristiques` (2021, 2022) |
| Accident key | `Num_Acc`, renamed `Accident_Id` in `caracteristiques` 2022 |
| `caracteristiques` | Column order differs before and after 2019; `gps` exists only in the older layout |
| `lieux` | One row per accident up to 2022; several rows per accident in 2023-2025, although the field description read earlier says one |
| `lieux` columns | `env1` in the older layout, `vma` from 2019 |
| `usagers` columns | `secu` up to 2018, `secu1`-`secu3` from 2019; `id_vehicule` from 2019; `id_usager` from 2021 |
| `vehicules` columns | `id_vehicule` and `motor` from 2019 |
| Exact duplicate rows | `usagers` only, in years up to 2020. Without `id_usager` these may be distinct people with identical attributes, so they must not be removed blindly |

## Reference data

| Source | State |
|---|---|
| COG 2025 and 2026 vintages | Downloaded |
| Population municipale des communes, sheet columns `p13_pop`-`p23_pop` | Downloaded: covers 2013-2023 only. One duplicate link on that dataset returns 404 |
| INSEE reference populations 2023 | Downloaded: long format (`GEO`, `GEO_OBJECT`, `POPREF_MEASURE`, `TIME_PERIOD`, `OBS_VALUE`), year 2023 |
| Population for 2005-2012 and 2024-2025 | No source held, so rates cannot be computed for those years yet |

## Known broken links

The aggregated 2006-2011 accident file and one copy of the population history workbook return 404; the second copy of the reference population file points to a host that does not resolve. All three are recorded in the manifest. The final download run on 2026-12-05 reported 140 files, 0 failures, 3 known broken.

The published checksum of `vehicules-immatricules-baac-2022.csv` does not match the downloaded
bytes. That file is not a core table and is not loaded.
