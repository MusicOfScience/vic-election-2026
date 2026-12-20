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
