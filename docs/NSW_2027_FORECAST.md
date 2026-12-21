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
| Assembly seats, mean (10th–90th pct) | 45.0 (35–55) | 22.6 (12–33) | 12.1 (5–20) | 6.2 (3–10) | 7.0 (3–11) |
| Seats held now | 46 | 35 | 0 | 3 | 9 |
| Council seats won of 21, mean | 6.3 | 4.4 | 5.2 | 3.1 | 2.1 |

Labor majority 43%, no majority 57%, Coalition majority under 1%. The figures in the JSON are the record; this table is a summary.

## Assembly

All settings are fixed in `model/src/elections_engine/jurisdictions/nsw/forecast.py` and were set before the first output was read.

- **Polls.** The v2 poll layer from the VIC staged run: recency weighting (half-life 21 days), house effects, damped trend, and total error of 2.3 / 2.7 / 3.0 / 2.0 / 1.5 points (Labor / Coalition / One Nation / Greens / Other), the widths chosen for VIC 2026. Polls that fold One Nation into Others are left out. A poll with no Others figure gets the remainder to 100 (one Insightfully poll).
- **Districts.**
  - The local pattern is each district's 2023 first preferences by family, on unchanged boundaries.
  - Kiama uses its 13 September 2025 by-election instead. The 2023 winner, an independent, cannot stand again, and the by-election field is the likelier 2027 field.
  - Incumbents follow the six 2024–25 by-elections. Pittwater is now independent and Kiama is Labor; the other four did not change party.
- **One Nation geography.** From 20 December: the 2023 Legislative Council One Nation map combined with five Census measures, weighted as they predicted One Nation's VIC 2026 vote (`docs/NSW_DEMOGRAPHICS.md`). Until then it was the Council map damped by 0.92. One Nation stood in only some districts in 2023, so the Council vote is the only statewide NSW map of its support.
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

## Sitting independents (personal vote)

In a seat held by an independent, the Ind/Other share follows only part of the statewide change in the Ind/Other vote. Otherwise a sitting member's vote would halve whenever the statewide "Others" poll figure halved, as it has since 2023 (16.2% to about 8%).

- **Model.** In held seats the Ind/Other log share moves by ρ times the statewide log change. ρ = 1 is the old full swing.
- **Fit.** ρ is the least-squares slope through the origin over every sitting-independent defence the repo can measure: VIC 2010–2022 (five) and NSW 2019 (two). The cases are in `data/shared/personal_vote/sitting_independents.csv`. This gives ρ = 0.45, and leaving out any one case gives 0.33 to 0.57.
- **2019 test** (ρ fitted on VIC alone, 0.47):

  | Seat | Full swing | Personal vote | Actual |
  |---|---|---|---|
  | Lake Macquarie | 73.6 | 58.5 | 58.1 |
  | Sydney | 66.0 | 52.5 | 45.4 |
  | Mean error, points | 18.1 | 3.7 | |

- **2023 check** (six seats matched by name, 2019 shares on the old boundaries): mean error 6.6 with the full swing and 7.1 with the personal vote. The statewide change was small (+0.11 in logs), so this check can barely tell the two apart. The boundary changes add noise.
- **Effect on the first run.** Independents rise from 5.8 to 7.0 seats on average. Each sitting independent except Wollondilly is now favoured, at 53–67%.
- **Limits.** Seven cases in two states. The term applies only to seats an independent holds now, not to strong challengers.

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

## Weekly runs and the frozen final run

Workflow: `.github/workflows/nsw-weekly-forecast.yml`. Bookkeeping: `model/src/elections_engine/jurisdictions/nsw/runs.py`.

- **When.** Every Monday at about 07:20 AEDT, with that day as the cutoff, and a backup slot at 10:17 AEDT in case GitHub starts the first one late or drops it. The backup does nothing if the day's run was already raised or nothing changed. It can also be started by hand, and a re-run opens the pull request for a branch an earlier run pushed but could not raise.
- **Only when something changed.** Each dated run records `inputs_sha256`, a hash of every file the forecast reads: the NSW and shared data, the engine code, `nsw.yml` and the VIC calibration file. If the hash matches the latest dated run, nothing is written. A new poll, a data fix or a model change triggers a run. Moving the cutoff alone does not, because it shifts the result by at most 0.1 points (tested: 19 and 28 December, same polls).
- **Review.** A changed run goes up as a pull request titled "NSW 2027 weekly run (date)". Its description lists the polls added since the previous run and the change in each party's vote, seats and the majority chances. The NSW tests run in the workflow first, because a pull request opened by the workflow does not trigger the other checks.
- **History.** `app/nsw/2027/history.generated.json` has one row per dated run and is rebuilt from the dated files every time. The page shows it as the run history table.
- **Polls.** The workflow does not collect polls. New polls are added to `data/nsw/polls/nsw_2027_polls.csv` by pull request, and the next Monday run picks them up.
- **Frozen final run.** On 12 March 2027 at about 20:15 AEDT (backup 22:13 AEDT, cutoff pinned to 12 March) the workflow writes `data/nsw/forecast/2027/final/forecast.json` with 10,000 simulations and a `manifest.json` holding the SHA-256 of every input and of the output. It pushes the tag `nsw-2027-final`, whose time on GitHub is the record of the freeze, and opens a pull request. The script refuses a cutoff after 12 March and refuses a second freeze. Weekly runs stop once the freeze exists. The test suite re-hashes the manifest, so any later change to a frozen input fails the tests.
- **Reproducibility.** Under the pinned versions in `model/constraints.txt`, re-running 19 December reproduces the committed file byte for byte, apart from the added hash.

## Known weaknesses of this first run

1. **One Nation has no NSW Assembly history at this size.** Its flows and exhaustion come from a few small 2015–2023 counts, and its geography comes from a 6% Council vote.
2. **Two full-forecast backtest folds.** NSW 2019 and 2023 are in `docs/NSW_BACKTEST.md`: seat ranges honest in both, seat calls underconfident in both, and new independents missed.
3. **Ballot.** The ballot is assumed until nominations are published.

## Next

- Test a narrower district spread on the 2019 and 2023 folds (seat calls are underconfident in both).
