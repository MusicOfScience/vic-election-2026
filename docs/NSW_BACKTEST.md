# NSW full-forecast backtest

20 December 2026. Fold run: **2019**. The 2023 fold waits on notional 2019 results on the 2021 boundaries (see the end).

```
python3 model/scripts/nsw_backtest.py --years 2019
```

Output: `data/nsw/backtests/forecast_2019.json`. Code: `model/src/elections_engine/jurisdictions/nsw/backtest.py`.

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

## 2023 fold: what it needs

The 2021 redistribution changed the boundaries, so the 2023 fold needs 2019 first preferences on the new districts. Antony Green's NSW Parliamentary Library paper on the 2021 final boundaries publishes exactly this for all 93 districts, but its PDF can't be downloaded from this environment. The web reader I can use cuts it off partway through Lismore.
