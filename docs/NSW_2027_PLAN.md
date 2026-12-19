# NSW 2027 state election: adaptation plan

19 December 2026. Draft for owner review. Nothing in this plan has been built yet.

## 1. Fixed facts and open checks

- **Polling day:** Saturday 13 March 2027, brought forward two weeks to avoid Easter (NSW Government release, 18 February 2025).
- **Legislative Assembly:** 93 single-member districts with optional preferential voting (OPV). Majority is 47.
- **Legislative Council:** 21 of 42 seats are elected statewide as one electorate. Quota = formal/22 + 1. Above-the-line voting is optional preferential, with no group voting tickets.
- **Starting point:** Labor governs in minority. Coalition leader Kellie Sloane, since 21 November 2025.
- **Checks before any build** (owner or NSWEC to confirm):
  1. Whether a redistribution applies for 2027, or whether the 2021 boundaries used in 2023 stand. I found no 2027 redistribution in public sources.
  2. The by-elections held since March 2023, and their results.
  3. The nominations close date and the date the ballot draw is published.
  4. NSWEC result file formats and media-feed terms for 2027.

## 2. What changes from Victoria

| Area | Victoria (v2 engine) | NSW requirement | Change |
|---|---|---|---|
| Assembly count | Compulsory preferences | **OPV**: ballots exhaust. About half the preference volume of a federal count; One Nation voters exhaust more. | Exhaustion probability per voter group in the origin-tracked count, fitted on NSW 2015, 2019 and 2023 distributions of preferences. 2CP is scored on continuing ballots. |
| Coalition | Liberal and Nationals collapsed into one group, except in Ripon | Liberal and Nationals run separately, and three-cornered contests are routine | Separate LIB and NAT groups everywhere. Coalition seat totals summed after the count. |
| Crossbench | Few incumbents | Shooters, Fishers and Farmers seats; long-standing and community independents; Greens seats | SFF as its own group. Independent incumbents get an incumbency term and a candidate-specific prior from their last result. |
| Upper house | Eight 5-member regions, at least 5 numbered above the line | One statewide 21-seat count. Above-the-line "1" is formal, and most minor-party ballots exhaust. | Statewide group STV, quota formal/22. Above-the-line exhaustion calibrated on the NSW 2019 and 2023 Council distributions of preferences. |
| Polls | Vic pollsters, 3–20 polls a cycle | NSW pollsters; plan for a live registry | Same v2 poll layer and admission rule (admit by default, quality weights). Error width from NSW 2011–2023 final-poll misses, set by the owner before the freeze. |
| Flow priors | AEC Vic federal tables | AEC NSW federal tables (2019, 2022, 2025) plus the NSW 2023 state 2PP flows and exhaustion by party | The spatial-choice flow model gains an exhaustion term. Flows fitted by final-pair type, which also addresses the One Nation weakness found in Victoria. |

## 3. Data to assemble

All of it must be dated before the forecast is frozen.

1. **NSWEC 2015, 2019 and 2023 Assembly data:** candidate first preferences, final 2CP and full distributions of preferences by district. 2015 and 2019 share boundaries; 2023 is on the 2021 boundaries.
2. **NSWEC 2019 and 2023 Council data:** group first preferences, above/below-the-line splits and the distribution of preferences.
3. **Boundaries:** a 2019-to-2021 crosswalk for the 2023 notional baseline. If a 2027 redistribution exists, a 2023 notional result on the new boundaries.
4. **AEC NSW federal House flow tables** (TPP and TCP, 2016–2025), captured the same way as the Victorian set.
5. **NSW poll registry:** 2011–2023 history for error calibration, and live polls for 2026–27.
6. **Enrolment, by-election results and incumbents.** After nominations close: the candidate list and the Council group list.

## 4. Engine changes

- **Jurisdiction configuration:** seat count, majority, counting rule (compulsory or optional preferences), upper-house design (regions or statewide, seats, quota, above-the-line rule), and party-to-group mapping.
- **OPV exhaustion:** each transfer of a ballot from voter group o exhausts with probability e_o, varied per simulation. 2CP and winner logic use the continuing ballots.
- **Statewide Council STV:** generalise `engine/council.py` from per-region counts to a single 21-seat count.
- **Flows:** fit by final-pair type, with exhaustion, rather than on one axis.

## 5. Validation before any NSW forecast is published

Walk-forward folds:

| Fold | Flow priors from |
|---|---|
| NSW 2015 | Federal 2013 |
| NSW 2019 | Federal 2016 |
| NSW 2023 | Federal 2022 |

- **Metrics:** the same as Victoria, plus exhaustion-rate error and 2CP error on continuing ballots.
- **Settings:** both "as was" and "statewide vote set to actual".
- **Freeze rule:** the forecast configuration and inputs are committed and hashed before the final pre-election run, by 12 March 2027 at 23:59 AEDT. The Victorian final seal was missed, so the freeze is part of the build checklist.

## 6. Order of work (12 weeks to polling day)

| Weeks to 13 Mar | Work |
|---|---|
| 12–10 | Confirm the checks in §1. Ingest NSWEC 2015–2023 and AEC NSW flows. |
| 10–8 | Jurisdiction configuration, OPV exhaustion, statewide Council STV, LIB/NAT/SFF groups. |
| 8–6 | Backtests on 2015, 2019 and 2023. Owner sets the polling-error width. |
| 6–3 | Live poll registry, by-elections and incumbents. Dashboard views for NSW. |
| 3–0 | Candidate and group lists after nominations close. Weekly runs, then the frozen final run. |

## 7. Later: federal and overseas

- **Federal (150 House seats, Senate by state):** the same engine with a jurisdiction configuration. It needs a uniform-plus-state swing structure, AEC booth and division data, and Senate counts for six states and two territories.
- **Overseas:** only Westminster-style single-member systems (UK, Canada, New Zealand electorate seats) reuse the count. First-past-the-post needs no preference model. New Zealand's MMP and other list systems need a separate seat allocator.
