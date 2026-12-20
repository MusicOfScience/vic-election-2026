# NSW full-forecast backtest

20 December 2026. Folds: **2019** and **2023**.

```
python3 model/scripts/nsw_backtest.py --years 2019 2023
```

Output: `data/nsw/backtests/forecast_<year>.json`. Code: `model/src/elections_engine/jurisdictions/nsw/backtest.py`.

## What the fold may use

The whole chain, from polls to seats, run as it would have been on 22 March 2019, the day before polling day.

| Input | 2019 fold |
|---|---|
| Polls | 30 polls from April 2015 to 22 March 2019 (`data/nsw/polls/nsw_2019_polls.csv`). The election-day exit poll is excluded. One Nation is folded into Other, because it stood in few seats. |
| District prior | 2015 first preferences. The boundaries are unchanged. |
| By-elections | Orange (SFF, 2016) and Wagga Wagga (independent, 2018) changed party. Neither winner stood in 2015, so their by-election first preferences and field replace the 2015 prior and ballot, as the 2027 run does for Kiama. |
| Ballot | Assumed with the 2027 rule: every 2015 major-party candidate's party, and others with at least 3%. |
| Spatial spread, incumbency | VIC 2010, 2014 and 2018 (the staged-run leave-2022-out fit). |
| Personal vote | Defences before March 2019: VIC 2010 and VIC 2018. Two cases give ρ = −0.09, which is noise. |
| Count | Flows and exhaustion from the NSW 2015 count and the 2016 federal flows (the PR 4 blind fold). |
| Poll error widths | The 2027 settings, unchanged. They come from VIC replays that include later cycles, so this is the one setting the fold does not re-derive. |

## Results

| | As it was | Statewide vote set to actual |
|---|---|---|
| Statewide error, pts (ALP / L/NP / GRN / OTH) | +3.1 / −1.4 / +0.1 / −1.8 | 0 |
| Actual inside 80% range | L/NP, GRN; not ALP or OTH | all |
| Seats, mean (ALP / L/NP / GRN / OTH) | 38.4 / 45.6 / 2.7 / 6.3 | 33.2 / 49.2 / 3.0 / 7.6 |
| Actual seats | 36 / 48 / 3 / 6 | 36 / 48 / 3 / 6 |
| Actual seats inside 80% range | all four | all four |
| Coalition majority (it happened) | 46% | 66% |
| District winners right | 90.3% | 92.5% |
| Mean probability given to the favourite | 77.4% | 77.0% |
| Brier / log loss | 0.171 / 0.325 | 0.175 / 0.335 |
| Final pair right / 2CP error | 87.1% / 4.2 pts | 85.0% / 4.4 pts |
| District first-preference error | 5.2 pts | 5.3 pts |

Benchmark: "every seat stays with the party that held it" gets 95.7% of 2019 winners. 2019 changed few seats, so this is a hard benchmark there. It will not be in 2027.

## What it says

1. **Polls overstated Labor by 3.1 points**, outside the 80% range. The final-week polls had Labor at 35–38 against 33.3. VIC 2026 overstated Labor by 2.8 points in the final week. NSW 2023's final week was closer (37–38 against 37.0). The Labor error width (2.3 points) may be too narrow; that is a setting to decide with the 2023 fold in hand.
2. **The seat ranges are honest.** Every party's actual seat total is inside its 80% range, in both settings.
3. **The seat calls are underconfident.** Favourites got 77% on average and won 90–92% of the time. The district and regional spread (VIC 2010–2018 here; the larger of NSW 2019 and VIC in 2027) is probably too wide for NSW. One fold is not enough to narrow it.
4. **Crossbench seats are the weak spot.** Most misses are SFF and independent wins the 2015 base could not see: Barwon, Murray, Orange. The model also loses Lismore (Labor won from third) and Coogee.

## 2023 fold

Same rules, run as of 24 March 2023.

| Input | 2023 fold |
|---|---|
| Polls | 27 polls from 2019 to 24 March 2023 (`nsw_2023_polls.csv`). One Essential poll that printed only two-party preferred is left out. |
| District prior | The 2019 result re-cut onto the 2021 boundaries: Antony Green, *2020/21 NSW Redistribution: Analysis of Final Electoral Boundaries*, NSW Parliamentary Research Service Background Paper 01/2021 (`data/nsw/history/notional_2019_on_2021_boundaries.csv`, parsed by `model/scripts/parse_nsw_notional_2019.py`). Every district's first preferences sum to its formal vote. The holder is the family with the most two-candidate votes. |
| By-elections | Bega (Labor, 2022) changed party. The new member had not stood in 2019, so the by-election replaces the prior and ballot. |
| Spatial spread | The larger of VIC 2010–2022 and NSW 2015→2019, as the 2027 run does. |
| Personal vote, count | All defences and NSW counts before 2023 (ρ = 0.45; 2015 and 2019 counts, 2022 federal flows). |

| | As it was | Statewide vote set to actual |
|---|---|---|
| Statewide error, pts (ALP / L/NP / GRN / OTH) | −0.3 / +0.2 / +0.7 / −0.7 | 0 |
| Actual inside 80% range | all | all |
| Seats, mean (ALP / L/NP / GRN / OTH) | 43.3 / 36.9 / 3.4 / 9.4 | 43.6 / 36.5 / 3.1 / 9.8 |
| Actual seats | 45 / 36 / 3 / 9 | 45 / 36 / 3 / 9 |
| Actual seats inside 80% range | all four | all four |
| District winners right | 87.1% | 87.1% |
| Mean probability given to the favourite | 79.8% | 79.5% |
| Brier / log loss | 0.196 / 0.391 | 0.197 / 0.390 |
| Final pair right / 2CP error | 82.8% / 5.1 pts | 83.9% / 5.0 pts |

Benchmark: "every seat stays with its notional holder" gets 89.2%.

Misses: new independents the 2019 base could not see (Wakehurst, Kiama, Wollondilly), Labor gains from the Coalition in marginal seats (Camden, Monaro, Parramatta, Riverstone, South Coast), and a few the model called wrongly the other way (Dubbo, Goulburn, Upper Hunter, Lismore).

## Both folds together

1. **Seat ranges are honest in both.** All eight party seat totals fell inside their 80% ranges.
2. **Seat calls are underconfident in both.** Favourites were given 77% and 80% and won 90% and 87%. The district and regional spread is wider than NSW needs. Two folds point the same way, so narrowing it is worth considering before the final run. That would be a separate, tested change.
3. **No systematic Labor polling error in NSW.** Labor was overstated by 3.1 points in 2019 but not in 2023 (−0.3). VIC 2026 (+2.8) is the other case. The current width (2.3 points) stays.
4. **New independents are the blind spot.** Every fold misses independents who had not stood before. The model only sees candidates on the previous ballot until nominations are published.
