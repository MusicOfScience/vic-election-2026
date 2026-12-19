# NSW 2027 forecast (PR 5)

First run: cutoff 19 December 2026, 13 polls that report One Nation separately (latest fieldwork 11 November 2026), 2,000 simulations.
Page: `/nsw/2027/`. Dated output: `data/nsw/forecast/2027/<cutoff>.json`.

```
python3 model/scripts/nsw_forecast.py --cutoff 2026-12-19
```

## First run, in brief

| | Labor | Coalition | One Nation | Greens | Ind/Other |
|---|---|---|---|---|---|
| Vote, % (centre) | 30.0 | 23.7 | 23.6 | 14.4 | 8.4 |
| Assembly seats, mean (10th–90th pct) | 45.2 (35–56) | 23.0 (13–34) | 12.8 (5–21) | 6.3 (3–10) | 5.8 (2–10) |
| Seats held now | 46 | 35 | 0 | 3 | 9 |
| Council seats won of 21, mean | 6.3 | 4.4 | 5.2 | 3.1 | 2.1 |

Labor majority 44%, no majority 56%, Coalition majority under 1%. The figures in the JSON are the record; this table is a summary.

## Assembly

All settings are fixed in `model/src/elections_engine/jurisdictions/nsw/forecast.py` and were set before the first output was read.

- **Polls.** The v2 poll layer from the VIC staged run: recency weighting (half-life 21 days), house effects, damped trend, and total error of 2.3 / 2.7 / 3.0 / 2.0 / 1.5 points (Labor / Coalition / One Nation / Greens / Other), the widths chosen for VIC 2026. Polls that fold One Nation into Others are left out. A poll with no Others figure gets the remainder to 100 (one Insightfully poll).
- **Districts.**
  - The local pattern is each district's 2023 first preferences by family, on unchanged boundaries.
  - Kiama uses its 13 September 2025 by-election instead. The 2023 winner, an independent, cannot stand again, and the by-election field is the likelier 2027 field.
  - Incumbents follow the six 2024–25 by-elections. Pittwater is now independent and Kiama is Labor; the other four did not change party.
- **One Nation geography.** One Nation's share of the 2023 Legislative Council vote in each Assembly district, relative to the state, damped by 0.92. That damping is the mean persistence of established One Nation geography in the VIC calibration (`docs/ONP_SPATIAL_PERSISTENCE_RESULTS_2026-10-28.md`). One Nation stood in only some districts in 2023, so the Council vote is the only statewide map of its support.
- **Spread.** For each family, the regional and district noise is the larger of two calibrations:
  - NSW 2019: 2015 to 2019 on the same boundaries, with four regions in `regions.py`, which are a judgement.
  - VIC 2010–2022: four cycles.
  
  One NSW cycle is too thin to narrow the spread on its own. Incumbency uses the VIC estimate for the same reason. One Nation takes the widest major-party value.
- **Count.** Each candidate's ballots move with flows and per-party exhaustion fitted to all NSW Assembly counts 2015–2023. This is the PR 4 V2 count (`data/nsw/backtests/count_check.json`).
- **Ballot.** Nominations close in 2027, so the ballot is assumed:
  - every 2023 Labor, Liberal, National and Greens candidate's party;
  - One Nation in all 93 districts;
  - every other 2023 candidate with at least 3% of the vote, as their group.
  
  Within a family, a candidate's weight is their 2023 share.

## Legislative Council

- **Count.** A group-level count of 21 seats, with quota = formal/22 + 1.
  - A group with a quota fills a seat and keeps the rest, which follows the above-the-line ballot model.
  - The lowest group is excluded. A share of its ballots exhausts, and the rest moves with the Assembly flow model.
  - Exhaustion is the pooled exhausted/released ratio from the NSWEC Council counts: 74% in 2015, 64% in 2019 and 62% in 2023. The 2027 run pools all three years, giving 66%.
- **Check on actual first preferences** (exhaustion from the other two years):
  - 2015: 20 of 21 seats by group (No Land Tax instead of Animal Justice).
  - 2019: 20 of 21 (Christian Democrats instead of Animal Justice).
  - 2023: 21 of 21.
  - Seats by party family are right in all three years.
- **2027 vote.** The Assembly vote is turned into a Council vote with the 2019/2023 average Council/Assembly ratio: Labor 0.94, Coalition 0.84, Greens 0.98.
  - One Nation keeps its polled share, because it stood in too few Assembly districts for a ratio.
  - The rest goes to the 2023 minor groups in their 2023 proportions, with Dirichlet noise.
- **Chamber of 42.** This adds the 21 members elected in 2023 by the ticket they were elected on. Later changes of party are not tracked.

## Known weaknesses of this first run

1. **Sitting independents.** Their vote moves with the statewide "Others" poll figure, which fell from 16.2% in 2023 to about 8%. The model gives independents 5.8 seats against 9 held now, and the sitting members in Sydney, Wakehurst, Orange, Murray, Lake Macquarie, Barwon, Pittwater and Wagga Wagga each sit near 40–50%. A personal vote that holds regardless of the statewide figure is the obvious change. It is not made here: it needs testing on 2019 first.
2. **One Nation has no NSW Assembly history at this size.** Its flows and exhaustion come from a few small 2015–2023 counts, and its geography comes from a 6% Council vote.
3. **No full-forecast backtest yet.** The 2015 and 2019 polls are still missing. The count rules and the Council count are checked; the poll-to-seat chain is not.
4. **Ballot.** The ballot is assumed until nominations are published.

## Next

- A weekly run as polls arrive, and the frozen final run before 13 March 2027.
- The personal vote for sitting independents, tested on 2019.
- 2015 and 2019 polls for a full backtest.
- Use the ABS district profiles (now in the repo from #207) as district covariates.
