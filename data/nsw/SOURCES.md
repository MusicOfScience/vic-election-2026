# NSW data sources

Collected 19 December 2026 for the NSW 2027 build (PR 3). Every dataset here is a transcription of public pages, checked as described below. Nothing is fitted.

## NSW Electoral Commission results, 2015, 2019 and 2023

© State of New South Wales through the NSW Electoral Commission. Licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) (NSWEC copyright page). These files are transcriptions, not NSWEC's own downloads, and NSWEC does not endorse this project.

| File | Source pages |
|---|---|
| `history/<year>/la_distribution_of_preferences.csv` | Each district's "LA Distribution of Preferences" page in the NSWEC Virtual Tally Room: `pastvtr.elections.nsw.gov.au/SG2301/LA/<district>/dop/dop` (2023), `/SG1901/LA/<district>/dop/dop` (2019), `/SGE2015/la/<district>/dop/dop/index.htm` (2015) |
| `history/<year>/la_turnout.csv` | "Total Votes and Informality by District" (`.../LA/state/turnout`) |
| `history/<year>/la_party_formal.csv` | "Party Formal Vote" (`.../LA/state/formal`) |

**Layout of the preference file:** one row per candidate per count.
- At count 1, `distributed` and `progressive` are first preferences.
- At later counts, rows cover the candidates still in the count, plus an `EXHAUSTED` row: `distributed` is the votes exhausted at that count and `progressive` the cumulative total.
- `status` is `ELECTED` on the winner's final-count row.
- Party codes are as printed. They change between years (Labor is LAB or CLP in 2015 and 2019 and ALP in 2023; One Nation is PHON in 2019 and ON in 2023). `model/src/elections_engine/jurisdictions/nsw/parties.py` maps them to engine groups.

**Checks** (all pass):
- **Count arithmetic:** every district's count balances (`validate_dop.py` logic, repeated in `model/tests/test_nsw_results.py`). Count 1 equals the district's formal votes. Each later count's progressive total equals the previous one plus votes distributed. The votes moved equal the excluded candidate's previous total. The final two plus exhausted equal formal votes.
- **Party totals:** the sum of first preferences by party code equals NSWEC's statewide party table exactly, for all three years and every code.
- **Formal totals:** the district formal votes sum to NSWEC's statewide total: 4,404,334 (2015), 4,551,886 (2019) and 4,701,930 (2023).
- **Winners:** 2023's winners match NSWEC's "Candidates Declared Elected" list in all 93 districts. In every year, the candidate flagged ELECTED is the leader in the final count.

**Seats by group, from these files:**
- 2015: LIB 37, ALP 34, NAT 17, GRN 3, IND 2.
- 2019: ALP 36, LIB 35, NAT 13, GRN 3, SFF 3, IND 3.
- 2023: ALP 45, LIB 25, NAT 11, IND 9, GRN 3.

Some pages were served from the fetch tool's stored copies, dated September to December 2026. They reconcile to the same totals.

## AEC preference flows (NSW), federal elections 2013, 2016, 2022 and 2025

`../shared/aec_flows/nsw/<year>_{tpp,tcp}_nsw.csv` are transcribed from the AEC tally room pages `results.aec.gov.au/<event>/Website/HouseStateTppFlow-<event>-NSW.htm` and `HouseStateTcpFlow-...`. The events are 17496 (2013), 20499 (2016), 27966 (2022) and 31496 (2025). © Commonwealth of Australia (Australian Electoral Commission), CC BY 4.0. The layout matches the Victorian files, without the "First Preferences" and "Total" rows.

**Checks:**
- Every row's percentages match its votes.
- TPP and TCP grand totals agree in each year.
- The 2025 TPP page's own printed Total row is one vote off in each column. The rows themselves reconcile.

The NSW rules file pairs each state election with the federal election before it: 2015 with 2013, 2019 with 2016, 2023 with 2022 and 2027 with 2025.

## Voting-intention polls

`polls/nsw_<year>_polls.csv` and `polls/nsw_election_results.csv` are transcribed from Wikipedia, CC BY-SA 4.0 (attribution: Wikipedia contributors). The 2023 cycle comes from "2023 New South Wales state election" and the 2027 cycle from "Opinion polling for the 2027 New South Wales state election". The individual pollsters' releases are the primary sources: Resolve Strategic, Redbridge/Accent, DemosAU, Roy Morgan, YouGov, Newspoll, Essential and others, as named in each row.

| Cycle | Polls | Gap |
|---|---|---|
| 2015 | 0 | The Wikipedia page could not be read |
| 2019 | 1 | Only the final Newspoll |
| 2023 | 28 | — |
| 2027 | 34 | Up to 11 Nov 2026 |

**Still needed:**
- 2015 and 2019 polls for the backtests, from another source.
- Sample sizes for the 2023 cycle (Wikipedia doesn't give them).
- Survey mode throughout.

Rows that don't sum to 100 are listed in each row's `notes`, or in the PR. None was altered.

## ABS 2021 Census, district profiles on the 2023 boundaries

Built 19 December 2026 by `model/scripts/build_census_profiles.py --state nsw`; loaded by `elections_engine.jurisdictions.nsw.census`.

Source: Australian Bureau of Statistics, licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). These files re-aggregate ABS data; ABS does not endorse this project. The 2021 Census is the latest available (2026 Census results are not yet released).

| Input (www.abs.gov.au) | Use |
|---|---|
| 2021 Census GCP DataPack, SA1 for NSW (`2021_GCP_SA1_for_NSW_short-header.zip`) | All Census counts |
| 2021 Census GCP DataPack, NSW state (`2021_GCP_STE_for_NSW_short-header.zip`) | Reconciliation and median check |
| Mesh Block Counts, 2021 (released 28 June 2022) | Persons and dwellings per mesh block, for splitting SA1s |
| ASGS Edition 3 allocation files `MB_2021_AUST`, `SED_2025_AUST` (checked against `SED_2022_AUST` and `SED_2024_AUST`) | Mesh block to SA1, and mesh block to district |

URLs and SHA-256 of every download are in `census/2021/manifest.json`.

**Why not ABS's own district tables:** ABS's 2021 Census tables by state electoral division use the 2021 ASGS districts, which in NSW predate the 2021 redistribution. ABS's later SED editions (2022, 2024, 2025) carry the 2023 districts; for NSW the three are identical, and their 93 names match NSWEC's 2023 list exactly.

**Method:**
- Each 2021 mesh block is assigned to its 2023 district.
- Each SA1 is split in proportion to its mesh blocks' Census counts: persons usually resident for person tables, dwellings for the household and dwelling tables (G33, G35, G36, G37). Only 115 of 19,750 SA1s cross a district boundary.
- SA1 cells are multiplied by those weights and summed. Medians are interpolated within the published bins.

**Files** in `census/2021/`:
- `district_profiles.csv`: 93 rows, 74 model variables. Shares are of stated responses (not-stated excluded); `unemployment_rate` and `participation_rate` follow ABS definitions; adult age bands are shares of persons 18+.
- `district_counts.csv`: the allocated counts behind every share (fractional where an SA1 is split), so other denominators can be used.
- `sa1_to_district_2023.csv`: SA1 to district weights, for any other SA1 data.
- `manifest.json`: sources, hashes, method and the reconciliation for every count.

**Checks** (in `model/tests/test_nsw_census.py`):
- 93 districts; names, slugs and enrolment line up with the NSWEC 2023 files.
- SA1 weights sum to 1; districts plus the two non-district ABS areas (migratory and no usual address, 11,371 persons) equal the sum of every SA1 cell.
- Main totals match ABS's published NSW figures within 0.01%: persons 8,061,089 (ABS 8,072,163), citizens, born overseas, labour force, religion, degrees, dwellings and tenure.
- Interpolated NSW medians equal ABS's published ones: age 39, personal income $813 a week, household income $1,829.

**Known limit:** ABS perturbs every SA1 cell, and summing small cells loses a little. Small groups therefore come out 1–6% below the state total: for example Filipino/Tagalog speakers −5.0%, Judaism −5.7%, Italian speakers −4.6%, social housing −4.3%, born in Lebanon −3.4%. The shortfall is larger where a group is sparse, so the districts where a group is concentrated are least affected. The profiles are not rescaled; `manifest.json` gives the gap for every count.

## Legislative Council and by-elections (PR 5)

All from the NSWEC Virtual Tally Room (`pastvtr.elections.nsw.gov.au`), CC BY 4.0, "© State of New South Wales through the NSW Electoral Commission". Read 19 December 2026.

| File | Source |
|---|---|
| `history/<year>/lc_group_votes.csv`, `lc_summary.csv`, `lc_elected.csv` | `/SG2301/LC/state/` (2023), `/SG1901/LC/state/` (2019), `/SGE2015/lc/state/` (2015): first preferences by group and candidate, general statistics, quota, candidates elected. Below-the-line votes are the sum of the candidates' first preferences (not printed separately); they reconcile exactly with the printed group totals. |
| `history/<year>/lc_count_progress.csv` | Every count page of the Council distribution of preferences (2015: 391 counts; 2019: 343; 2023: 287), summed to group level, with cumulative exhausted ballots. Every count sums to formal. |
| `history/<year>/lc_votes_by_district.csv` (2019, 2023) | "First Preferences Group and Candidate by Vote Type by District" for each Assembly district. Districts sum exactly to the statewide totals. |
| `history/by_elections_since_2023.csv` | The six Assembly by-elections of 2024–25 (Northern Tablelands, Epping, Hornsby, Pittwater, Port Macquarie, Kiama). First preferences are counted from NSWEC's ballot-level preference files; the recount to the final pair matches NSWEC's published two-candidate figures exactly in all six. |

Checks: group totals equal formal votes; quota equals formal/22 + 1 and the printed quota; 21 elected each year. The 2023 21st seat went to the Shooters, Fishers and Farmers (Borsak), with Animal Justice the last group excluded.

## Not yet collected

- **NSWEC 2027 nominations:** not yet published.

## 2015–2019 polls and by-elections (backtest, 20 December 2026)

- `polls/nsw_2019_polls.csv`: the voting-intention table on Wikipedia's "2019 New South Wales state election" page, read from an October 2023 Kiwix copy, because the live page's table could not be fetched. Thirty polls from April 2015 to 22 March 2019. The final-week polls sum to 99–101 and the 22 March Newspoll matches the row on the 2023 election page. Some 2016–2018 ReachTEL and Galaxy rows print primaries that sum to 92–108; their notes say so, and the loader rescales every row to 100.
- `history/by_elections_2015_2019.csv`: first preferences of the two by-elections that changed party (Orange 2016, Wagga Wagga 2018), from The Tally Room's 2019 seat guides. Both add up to the printed percentages.

## VIC 2021 Census district profiles (One Nation test, 20 December 2026)

`data/vic/census/2021/`: the same build as the NSW profiles (`model/scripts/build_census_profiles.py --state vic`), for the 88 VIC districts on the 2021 boundaries used in 2022 and 2026. ABS, CC BY 4.0; ABS does not endorse this project. SED 2022, 2024 and 2025 are identical for VIC. Persons match the ABS VIC total within 0.003%; interpolated medians match ABS for incomes and are 0.4 years high for age.

## 2019 notional results on the 2021 boundaries (2023 backtest, 20 December 2026)

- `history/notional_2019_on_2021_boundaries.csv`: the "Redistributed Totals" table of every district in Antony Green, *2020/21 NSW Redistribution: Analysis of Final Electoral Boundaries* (NSW Parliamentary Research Service, Background Paper 01/2021). Parsed from the PDF's text by `model/scripts/parse_nsw_notional_2019.py`; the PDF (SHA-256 `1c51528c801cea718e7aee76841629c58bf6f14a094498ecd9e344188adc06db`) is not stored here. Each district's first preferences sum to its formal vote, and the 93 names match NSWEC 2023.
- `history/by_elections_2019_2023.csv`: the 2022 Bega by-election first preferences (the one party change of the term), from The Tally Room's 2023 Bega guide. They add up to the printed percentages.
