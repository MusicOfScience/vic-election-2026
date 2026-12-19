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

- **ABS district profiles** (Census by state electoral district): the ABS site is not reachable from the build environment's shell. Planned with the PR 4 covariates.
- **NSWEC 2027 nominations:** not yet published.
