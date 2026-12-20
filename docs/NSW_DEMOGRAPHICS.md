# Demographics in the NSW 2027 forecast: One Nation's district pattern

20 December 2026. Code: `model/src/elections_engine/jurisdictions/nsw/demographics.py`. Test output: `data/nsw/backtests/onp_demographics_vic2026.json`.

## Why One Nation, and why Victoria

The ABS profiles are used where the forecast has the biggest gap. One Nation polls about 24% in NSW, but its only statewide NSW map is its 6% 2023 Legislative Council vote. Victoria 2026 is the closest test: One Nation went from a few per cent in the 2022 federal House vote to 20.5% of the Assembly vote, and every district had a candidate.

## The test (fixed before any fit was looked at)

- **Target:** each VIC district's 2026 One Nation share, as a log ratio to the mean district.
- **Old map:** the 2022 federal House One Nation vote allocated to state districts. This plays the part of the NSW 2023 Council map.
- **Demographics** (2021 Census on the same boundaries, built with `model/scripts/build_census_profiles.py --state vic`): bachelor's degree or higher, born overseas, log population density, blue-collar occupations (trades, machinery operators and drivers, labourers), median age.
- **Held out:** each of the eight VIC regions (11 districts) is predicted by a fit on the other 77.
- **Rule:** adopt only if demographics cut the held-out error by at least 10% and every demographic coefficient keeps its sign in all eight folds.

| Model | Held-out RMSE (pts) | Mean abs. error (pts) |
|---|---|---|
| M0: old map × 0.92 (the NSW rule until now) | 5.16 | 3.92 |
| M1: old map, fitted | 4.98 | 3.92 |
| **M2: old map + demographics** | **2.78** | **2.16** |
| M3: demographics alone | 3.12 | 2.37 |

M2 cuts the error by 44%, and every coefficient keeps its sign in all eight folds, so the rule adopts it. Education does most of the work: a district with more degree holders gave One Nation less. The old map still adds something on top of the demographics. The other four coefficients are small and negative once education is in the model; blue-collar share is negative only because it overlaps so much with education, and no conclusion should be drawn from it alone.

## What changes for NSW

`nsw_onp_pattern` fits M2 on all 88 VIC districts and applies it to NSW, with the 2023 Council map in place of the VIC federal map. Run of 20 December, same polls as 19 December:

| | 19 Dec | 20 Dec |
|---|---|---|
| One Nation seats, mean | 12.1 | 13.6 |
| Coalition seats | 22.6 | 21.4 |
| Labor seats | 45.0 | 45.0 |
| Labor majority | 43% | 43% |

Favourites that change: Barwon, Murray and Tamworth move to One Nation; Camden moves to Labor. The new pattern is more spread out (SD 0.51 against 0.37) and correlates 0.89 with the old one. It is lower in educated Sydney seats (Hornsby, North Shore, Wahroonga) and higher in the west and north (Barwon, Dubbo, Northern Tablelands).

## Limits

- **One state, one election.** The fit transfers from VIC to NSW; nothing yet tests that transfer.
- **Different old maps.** The VIC old map is a federal House vote and the NSW one is a state Council vote. Both are small One Nation votes, but they are not the same measure.
- **Spread unchanged.** One Nation's district noise is still the widest major-party value, though the VIC test suggests the pattern is now better known.
- **Other parties.** Demographics are not used for Labor, the Coalition or the Greens. Their district patterns come from 2023 results, which already reflect demographics, and no test here shows that adding them helps.
