# Expert inputs for NSW 2027: MRP, seat ratings and betting markets

20 December 2026. Code: `model/src/elections_engine/expert.py`.

## MRP: tested on Victoria 2026, ready for NSW

YouGov's Victorian "Megapoll" MRP (published 26 November 2026, two days before polling day) gave a projected winner and a chance of winning for all 88 districts (`data/shared/expert/vic2026_yougov_mrp.csv`, transcribed from The Count's page). Scored against the result, alongside the engine's S3 eve run (`model/data/engine_v2/staged_run/2026_S3_district_win.csv`, re-run from the staged eve inputs and matching the committed S3 scores exactly):

| | Winners right | Brier | Log loss |
|---|---|---|---|
| Engine S3 alone | 60.2% | 0.488 | 0.832 |
| MRP alone | 72.7% | 0.357 | 0.632 |
| Blend, weight 0.7 (used) | 73.9% | 0.358 | 0.646 |
| Blend, weight chosen leave-one-region-out (0.9–1.0) | 72.7% | 0.359 | 0.637 |

The MRP was better than the engine on every measure, though it still had Labor on 13 seats (3 won) and One Nation on 12 (2 won). The best weight on this one election is 0.9–1.0. The forecast uses 0.7: it keeps most of the gain without staking everything on one MRP at one election.

**For NSW:** no seat-level MRP has been published for 2027 (checked 20 December). When one is, add it as `data/nsw/expert/mrp.csv` (columns `district_id, projected_party, chance_pct, source, published`). The next run then adds blended win probabilities to each district and blended expected seats beside the model's own seat distribution, which stays unchanged.

## Seat ratings and betting markets: not blended

There is no history of psephologists' seat ratings or seat betting markets in this repo to score, so no weight for them can be set from evidence. The two public NSW 2027 seat models found (a uniform-swing model at electiontracker.au and a research note with no published seat data) are not expert inputs in this sense. Seat betting odds would also have to be collected from bookmakers' sites, and none are archived for past NSW elections.
