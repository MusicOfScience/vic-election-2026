# Federal forecast: plan and step 1 (data)

20 December 2026. Hudson asked for the federal forecast after NSW. Four steps, one PR each; nothing changes a published forecast until its test passes.

## Plan

| Step | What | Test before it can change the forecast |
|---|---|---|
| 1. Data and settings (this PR) | AEC House and Senate results for 2019, 2022 and 2025; flow tables for every state; prior results on each election's boundaries; `model/jurisdictions/federal.yml` | Loaders agree with AEC totals; the count on actual first preferences gets the final pair and winner right in nearly every division |
| 2. House forecast | National polls, then a swing per state (sized from past state-vs-national misses), then divisions. Liberal and Nationals separate; LNP and CLP count as Liberal. Independents use the NSW personal-vote term, refitted federally. Census profiles by division (ABS 2021 on 2024 divisions) for One Nation's geography. | As-was backtests on 2022 and 2025 must call more winners than "every seat stays with its holder" and keep each party's actual seats inside its 80% range |
| 3. Senate count | The NSW Council group count, run per state (6 seats, quota formal/7) and territory (2 seats, quota formal/3), with above-the-line exhaustion fitted from AEC distributions. Senate votes from the House draw by state Senate/House ratios; Lambie and Pocock as candidate terms; continuing senators added for chamber totals. | Run on actual group votes it must elect the real senators for 2022 and 2025 in nearly every case; then the full backtest from polls |
| 4. Weekly runs and page | Monday runs and a frozen final run as for NSW; the freeze waits for the writs | Reproducible run from hashed inputs, as for NSW |

Census profiles moved from step 1 to step 2, where they are first used.

## Step 1: what is in this PR

| Path | Contents |
|---|---|
| `data/federal/aec/<year>/` | Raw AEC downloads for 2019 (event 24310), 2022 (27966) and 2025 (31496), with `manifest.json` (URL, size, SHA-256, AEC generation stamp). Rebuild with `python3 model/scripts/fetch_aec_federal.py`. |
| `data/federal/aec_flows/<state>/` | TPP and TCP flow tables for all 8 states and 3 years, in the layout the flow fitter reads, written by `elections_engine.jurisdictions.federal.flows` |
| `model/src/elections_engine/jurisdictions/federal/` | `results.py` (loaders, priors), `flows.py`, `count_check.py` |
| `model/jurisdictions/federal.yml` | Seats, majority, Senate seats and quota, flow source |
| `data/federal/backtests/count_check.json` | Count check results |

One engine change: `groups.group_of` now maps "Liberal National" (the Queensland LNP) to LIB. It used to fall through to NAT. No VIC or NSW label contains that phrase, so their results are unchanged (NSW and engine tests pass).

### Prior results on new boundaries

The AEC gives every candidate a swing against its notional result on the current boundaries, so `share - swing` is the party's notional previous share. Parties that stood before but not this time are missing; their total is kept as `departed`.

Checked where boundaries did not change:

| Election | Party rows checked | Within 0.02 points | Exceptions |
|---|---|---|---|
| 2022 vs 2019 (NSW, QLD, SA, TAS, ACT, NT) | 636 | 635 | Whitlam: a Liberal replaced the 2019 Nationals candidate and the AEC swing is against the Nationals |
| 2025 vs 2022 (QLD, SA, TAS, ACT, NT) | 333 | all outside NT | NT: the AEC base differs from the 2022 result by up to 0.75 points |

The TPP swing in the AEC file is towards whichever side's columns come first (Coalition in 2019 and 2022, Labor in 2025); `results.tpp` turns it into a swing to Labor. With that, prior ALP TPP equals the actual previous TPP in all 97 unchanged 2022 divisions.

`prior_shares` uses the actual previous result where a state had no redistribution and the AEC notional where it did (2022: VIC, WA; 2025: NSW, VIC, WA). In a redistributed seat where one Coalition party stood last time and both or the other stand now, part of the Coalition's notional share sits in `departed`; step 2 handles that when it reads the priors.

### Flow tables

The NSW tables written from the AEC CSVs give exactly the same flow observations as the NSW tables transcribed for the NSW forecast (2022 and 2025). The transcriptions left out commas in party names and one row, nothing that the fitter reads. The NSW forecast keeps reading its own copies in `data/shared/aec_flows/nsw`.

### Count check

Actual first preferences, the engine's full-preference count, and each state's flows from the previous federal election (blind):

| Election | Final pair right | Winner right | 2CP mean error | Misses |
|---|---|---|---|---|
| 2022 (2019 flows) | 148 / 151 | 141 / 151 | 1.5 pts | Seven independents (Fowler, Mackellar, North Sydney, Wentworth, Goldstein, Kooyong, Curtin), Brisbane and Ryan (Greens), Gilmore |
| 2025 (2022 flows) | 146 / 150 | 146 / 150 | 1.7 pts | Cowper, Kooyong, Longman, Monash |
| 2022, own flows (not blind) | 149 / 151 | 148 / 151 | 1.0 pts | Casey, Deakin, Curtin |
| 2025, own flows (not blind) | 143 / 150 | 146 / 150 | 1.3 pts | Petrie, Ryan, Melbourne, Forrest |

The 2022 blind misses are the 2022 independent wave: in 2019 few independents reached the final two, so the 2019 flows give independents little pull. With 2022's own flows only Curtin stays wrong. For step 2, independents need candidate-specific terms rather than one shared group appeal, and the 2028 forecast fits on 2025 flows, which already contain the wave.

## Open checks

- Whether a federal redistribution applies for the next election (the entitlement determination falls about a year into the parliament). The rules file assumes 150 divisions on the 2025 boundaries.
- The election date. It has not been called; the freeze in step 4 waits for the writs.

## Step 2: House forecast (draft)

20 December 2026. The pipeline runs end to end; the step 2 test does not pass yet, so no federal forecast is published.

### What was built

| Piece | How |
|---|---|
| Polls | `model/scripts/parse_federal_polls.py` reads the national tables of the three Wikipedia polling pages into `data/federal/polls/federal_{2022,2025,2028}_polls.csv` (158, 292 and 194 polls). Separate Liberal and National figures are summed; a cell merged across "Ind" and "Others" is counted once; rows whose printed total is more than 3 from 100 are dropped when loading. Fixes and additions checked at the pollsters' releases (`federal_2028_polls_fixes.csv`, `federal_2028_polls_added.csv`) are applied on every parse; see `data/federal/SOURCES.md`. |
| Seats | `federal/cycles.py`: previous result on the election's boundaries by family, states as regions, sitting member's party as holder, One Nation pattern from its previous Senate vote by division (it stood for the Senate everywhere, for the House in only 59 seats in 2019). Backtest ballots are the actual nominations; the next-election ballot is the 2025 field plus One Nation everywhere. |
| Flows | Fitted to every exclusion in the previous election's AEC distributions of preferences (`results.transfers`, about 900 exclusions per election). This is the only source that sees what Coalition voters do when Labor and One Nation are left: in Hunter 2025, 80% of Nationals preferences went to One Nation. The flow tables alone implied Liberal voters favour Labor 60:40 over One Nation; the full counts give 23:77. Count check with full-count flows: 145/151 winners (2022), 146/150 (2025). |
| State and seat spread | Fitted on the training elections only, with One Nation folded into Other (its House coverage changed too much between elections). One Nation takes the widest major-party value. State swing sd about 0.12-0.15 in log-ratio units for Labor and the Coalition, division sd 0.14-0.19 (VIC: 0.11-0.16 and 0.24-0.29). |
| Greens pattern | The VIC engine multiplies the Greens' local pattern by 1.28. On the federal training elections 0.80-0.85 fits better, so the federal model fits this coefficient on its training elections (`grn_local_coef`); VIC and NSW keep 1.28. |
| Personal vote | Sitting Ind/Other members who won as Ind/Other last time (members elected as Liberal or National who later sat as independents are left out), pooled with the VIC and NSW state cases from earlier years. Retention 0.23 (2022 fold), 0.42 (2025 fold). |

### Backtests (as-was: polls to the day before polling day, settings from earlier elections only)

| | 2022 | 2025 |
|---|---|---|
| Training elections | 2019 | 2019, 2022 |
| Winners right, model | 86.1% | 84.0% |
| Winners right, "every seat stays put" | 86.1% | 87.3% |
| Winners right, national vote set to actual | 86.1% | 85.3% |
| Poll error, Labor / Coalition (points) | +3.3 / -0.5 | -1.5 / +3.7 |
| Seat totals inside 80% range | all but Ind/Other (4 forecast, 12 won) | all but Labor (78 forecast, 94 won) and Greens (4.8 forecast, 1 won) |
| Final pair right | 88% | 89% |

The model ties the baseline in 2022 and trails it in 2025, so it fails the step 2 test. The misses that remain with the national vote set to actual are:

- **State swings:** WA swung hard to Labor in 2022 (Pearce, Swan, Tangney, Hasluck); Tasmania and Queensland outer suburbs in 2025. A random state shock can't know the direction. State poll breakdowns (on the same Wikipedia pages) could.
- **New independents:** the 2022 teals and Bradfield and Calare in 2025 had no prior vote to work from. Seat polls and MRPs (the engine's MRP blend, weight set on VIC 2026) are the as-was source for these.
- **Greens seats in 2025:** Brisbane, Griffith and Melbourne were forecast Greens and went Labor.

Not tuned against the 2022 or 2025 results: every setting above comes from earlier elections, so the folds stay honest tests.

### Round 2: state polls and seat polls (Hudson chose both, 20 December)

| Piece | How |
|---|---|
| State polls | The state voting-intention tables on the same Wikipedia pages (`federal_<cycle>_state_polls.csv`: 79 rows for the 2022 term, 222 for 2025). Each state's deviation from the national polls, less the deviation its previous result already implies, becomes a state shift, weighted by tau^2/(tau^2+se^2) with tau the fitted state spread and se from sample size plus a 2-point floor (half-life 90 days, last 365 days). |
| Seat polls and MRPs | The electorate polling pages (`federal_<cycle>_seat_polls.csv`: 2022 YouGov seat estimates and seat polls, 161 rows used; 2025 YouGov and Accent/RedBridge MRPs and seat polls, 258 rows used; every division has at least one). The latest row per pollster in the last 120 days; deviation from what the model already expects, weighted with the fitted division spread and a 3-point floor; MRP rows count as 400 respondents. Where a seat poll prints independents, the independents' share of Other/Independent moves the same way. |
| Engine | `simulate.local_pattern` adds optional `lp_adj_<family>` columns. VIC and NSW have none, so they are unchanged. |

No weight was chosen by looking at the 2022 or 2025 results.

| | 2022 | 2025 |
|---|---|---|
| Winners right, model (round 1 → round 2) | 86.1% → **88.7%** | 84.0% → **86.0%** |
| Winners right, "stays put" baseline | 86.1% | 87.3% |
| Winners right, national vote set to actual | 88.1% | 90.0% |
| Brier score, model (lower is better) | 0.184 | 0.180 |
| Brier score, "stays put" as a certainty | 0.278 | 0.253 |
| Seat totals in 80% range | all but Ind/Other (5 forecast, 12 won) | all but Greens (4.1 forecast, 1 won) |

2022 now beats the baseline on winners. 2025 is two seats short of it as the polls stood (the polls had the Coalition 3.7 points too high), and three seats ahead of it with the national vote set to actual. On probability scores the model beats the baseline in both years.

### First forecast (20 December 2026, counted as passing by Hudson)

`python3 model/scripts/federal_forecast.py --cutoff 2026-12-20` writes `data/federal/forecast/2026-12-20.json` (188 polls, latest 15 December; 2,000 simulations).

| | Labor | Coalition | One Nation | Greens | Ind/Other |
|---|---|---|---|---|---|
| National primary, centre (80% range) | 24.9 (21.9-28.0) | 25.1 (21.7-28.3) | 25.8 (22.4-28.7) | 13.9 | 10.4 |
| Seats, mean (80% range) | 51.7 (34-69) | 24.0 (9-41) | 54.6 (38-71) | 7.0 | 12.6 |

Hung parliament in 91% of simulations; One Nation has the most seats in 51%, Labor in 43%. The most common final pairs are Labor v One Nation (48 seats), Labor v Coalition (41) and Coalition v One Nation (33).

How far to trust it:
- The backtests had One Nation at 5-7% of the vote. At 26% its seats depend on two things no past federal election tested: where its vote lands (taken from its 2025 Senate vote by division) and how Coalition voters split between Labor and One Nation (23:77 from the 2025 full counts, about 30 counts with that choice).
- No state polls exist yet for this term, and no seat poll falls inside the 120-day window, so every state moves with the national swing apart from its random state shock.
- The ballot is the 2025 field plus One Nation in every seat.

## Step 3: Senate

20 December 2026. `federal/senate.py`.

**Count.** The NSW Legislative Council ticket count, run per state (6 seats, quota formal/7 + 1) and territory (2 seats, formal/3 + 1). When a ticket is excluded, a share of its ballots exhausts and the rest follows the House flow model. The exhaustion share is the pooled share of ballots leaving a ticket that exhausted, per state, from the previous election's AEC Senate distributions of preferences (`data/federal/senate/exhaustion.json`; about 0.2 in the big states, under 0.1 in the territories).

**Check on actual votes** (each election's real ticket votes, flows and exhaustion from the election before):

| Election | Senators right |
|---|---|
| 2019 | 40 / 40 |
| 2022 | 39 / 40 (WA: Labor's third seat went to One Nation) |
| 2025 | 39 / 40 (NSW: One Nation's seat went to Labor's third) |

**From polls.** Each House simulation's national draw becomes a state House vote (the state's previous deviation, its state-poll shift and a random state shock), then a Senate vote using each state's Senate-to-House ratio from the previous election. Within a family, tickets keep their previous share; Ind/Other is split among its tickets with random noise, so a ticket like Pocock's or Lambie's keeps its own vote. Continuing senators (the 36 state senators elected in 2025) are added for the chamber.

| | 2022 | 2025 |
|---|---|---|
| Senators right, most likely split | 35 / 40 | 35 / 40 |
| Senators right, expected | 34.3 | 34.8 |
| Repeat the previous half-Senate split by family | 36 / 40 | 36 / 40 |

The Senate from polls is one seat behind simply repeating the last result. The misses are a new candidate with no earlier vote (Pocock in 2022), One Nation's 2025 seats (the polls had One Nation 2.3 points low) and Labor's third seat in close states.

**First Senate forecast** (same run as the House, 20 December 2026):

| | Labor | Coalition | One Nation | Greens | Ind/Other |
|---|---|---|---|---|---|
| Elected of 40, mean (80% range) | 12.6 (11-14) | 9.2 (7-12) | 10.7 (9-13) | 6.0 (5-7) | 1.5 (1-2) |
| Continuing (elected 2025) | 14 | 12 | 3 | 6 | 1 |
| Chamber of 76, mean | 26.6 | 21.2 | 13.7 | 12.0 | 2.5 |

Continuing senators are counted by the party they were elected for in 2025, not by any later change of party.

## Step 4: weekly runs and the federal page

### Runs
- `model/scripts/federal_forecast.py --cutoff YYYY-MM-DD` writes the dated run `data/federal/forecast/<cutoff>.json` and the page files in
  `app/federal/next/` (`forecast.generated.json`, `history.generated.json` with one row per dated run, `backtests.generated.json`).
- Each run records `inputs_sha256`: a SHA-256 over every tracked file in `data/federal`, the shared engine and `model/jurisdictions/federal.yml`
  (dated runs, backtests and the NSW and VIC code excluded). `--skip-if-unchanged` writes nothing when it matches the latest run.
- `--summary FILE` writes the pull request text: polls added since the previous run and how the vote, House seats and Senate chamber moved.
- Freeze: the election date is not set, so there is no scheduled freeze. `--freeze` writes `data/federal/forecast/final/`
  (the forecast and a manifest of every input's hash) once; a second freeze is refused, and `runs.verify_freeze` reports any input that changed after.
  Bookkeeping is in `elections_engine/jurisdictions/federal/runs.py`, on the NSW pattern.

### Workflow (`.github/workflows/federal-weekly-forecast.yml`)
- Mondays at about 08:20 AEDT, with a backup slot at 11:17 AEDT that does nothing if the day's run was already raised: refresh the current term's polls from Wikipedia (`parse_federal_polls.py --fetch --cycles 2028`; the 2022 and 2025 pages are
  left alone so the backtest inputs stay fixed), run with `--skip-if-unchanged`, run the federal tests, and open a pull request with the polls and the run.
- After the writs are issued: run the workflow by hand with "freeze" ticked (10,000 simulations, tag `federal-final`).

### Page
`/federal/next/`: headline probabilities, House vote and seats with 80% ranges, seat distributions, Senate (elected, continuing, chamber, by state),
run history, all 150 divisions, method and the 2022/2025 backtest scores. The election menu lists it with the polling day "Not yet set".
