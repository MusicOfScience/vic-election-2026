# Federal data sources

## AEC results (`aec/<year>/`)

Downloaded from the AEC tally room downloads, results.aec.gov.au, by `model/scripts/fetch_aec_federal.py` on 20 December 2026. Files are kept exactly as served; each folder's `manifest.json` records the URL, size and SHA-256 of every file and the AEC's own generation stamp (the first line of each file).

| Year | Event | Phase |
|---|---|---|
| 2019 | 24310 | Final results |
| 2022 | 27966 | Final results |
| 2025 | 31496 | Final results |

Files per year: House candidates, members elected, first preferences by candidate by vote type, two-candidate preferred by candidate, TPP by division, TCP and TPP flows by state by party, distribution of preferences by division, enrolment by division, Senate candidates, senators elected, Senate first preferences by state by group.

Licence: (c) Commonwealth of Australia (Australian Electoral Commission), CC BY 4.0.

## Flow tables (`aec_flows/<state>/`)

Written from the AEC flow downloads above by `elections_engine.jurisdictions.federal.flows`. Not edited by hand.

## Not yet loaded

- Senate distributions of preferences (`SenateDopDownload`, up to 32 MB zipped): step 3 reads them for above-the-line exhaustion.
- ABS 2021 Census by Commonwealth electoral division (2024 divisions): step 2.
- Federal polls 2019-2025: step 2.
