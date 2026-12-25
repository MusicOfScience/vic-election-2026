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

## Polls (`polls/`)

`federal_<cycle>_polls.csv`, `_state_polls.csv` and `_seat_polls.csv` are parsed from Wikipedia's opinion-polling pages (CC BY-SA 4.0) by `model/scripts/parse_federal_polls.py`; the weekly run re-parses the 2028 files. Two hand-kept files, each row checked at the pollster's own release, are applied on every parse so the re-parse doesn't undo them (`parse_federal_polls.py --amend-only --cycles 2028` applies them without fetching):

- `federal_2028_polls_fixes.csv`: one field of one parsed poll. It applies only while Wikipedia still prints `parsed_value`, so it stops on its own once Wikipedia is corrected. Current: Roy Morgan 30 Nov to 13 Dec 2026 (Wikipedia prints 1 Nov).
- `federal_2028_polls_added.csv`: polls missing from Wikipedia, skipped once Wikipedia carries the same poll. Current: the RedBridge/Accent December MRP (16 Nov to 3 Dec 2026, n=4,461).

`federal_2028_mrp_seats.csv` holds the national seat projections the MRPs publish (one row per pollster, release and party, with the published range): DemosAU's Q3 and Q4 MRPs and RedBridge/Accent's May and December MRPs. `seats` is blank where a release prints only a range, and the range is blank where it prints only the central figure; each row's note says which. The model doesn't read it; it's there to set beside the forecast's own seat counts.

## Not yet loaded

- Senate distributions of preferences (`SenateDopDownload`, up to 32 MB zipped): step 3 reads them for above-the-line exhaustion.
- ABS 2021 Census by Commonwealth electoral division (2024 divisions): step 2.
- Federal polls 2019-2025: step 2.
