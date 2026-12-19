# Shared election engine (PR 2)

19 December 2026. This is the second of five PRs in `docs/MULTI_ELECTION_ARCHITECTURE.md`.

## Layout

| Path | What it holds |
|---|---|
| `model/src/elections_engine/` | Engine pieces that hold for every jurisdiction: the `Cycle` contract (`cycle.py`), groups, the poll and spatial layers, the origin-tracked preference count (`simulate.py`), flow fitting (`flows.py`), calibration and scoring |
| `model/src/elections_engine/rules.py` | Loads `model/jurisdictions/<id>.yml` |
| `model/jurisdictions/vic.yml`, `nsw.yml` | Seats, majority, compulsory or optional preferences, upper-house design and quota, flow source and the federal election paired with each state election |
| `model/src/elections_engine/jurisdictions/vic/` | VEC loaders (`cycles.py`), the 2026 Council count (`council.py`) and the count-model check |
| `model/src/vicforecast/engine/` | Thin aliases to the modules above, so older imports still work |
| `model/src/vicforecast/forecast_2026.py` | The 27 November production model, unchanged and frozen |

## What reads the rules files

- **Flow fitting:** reads the flow directory, the state code for file names, and the federal election paired with each state election. This replaces the hard-coded `FEDERAL_BEFORE` map.
- **Council count:** reads seats per region, the quota rule (Droop) and the per-transfer exhaustion rate.
- **Assembly count:** reads whether preferences are compulsory. The engine refuses a jurisdiction with optional preferences (NSW) until PR 4 adds ballot exhaustion, so an NSW run cannot silently use Victoria's compulsory count.
- **Family-level count:** the hand preference prior now comes with the cycle (`Cycle.preference_prior`). The VIC loader supplies the production prior, and the engine no longer imports anything from `vicforecast`.

## Data

Victoria's inputs stay where they are, because they are frozen by `archives/vic-2026.json`. The VIC rules file points at them (`model/data/engine_v2/aec_flows`). New elections get their own folders: NSW flows go in `data/shared/aec_flows/nsw/`, and NSW inputs in `data/nsw/<year>/` (PR 3).

## Reproduction

| Check | Result |
|---|---|
| Staged run, all five years, old engine (`main`) vs shared engine | Byte-identical JSON for 2010, 2014, 2018, 2022 and 2026 |
| 2026 scored run (S0–S4, 2,000 simulations) vs the frozen `2026.json` | Byte-identical |
| 2010–2022 (S0–S3) vs the frozen files | Byte-identical with `--sims 1500`, the count used when they were produced |

The frozen historical files were made with 1,500 simulations per stage, but the review document's command omits `--sims`, so it defaults to 2,000. To reproduce the archive exactly:

```
bash model/scripts/postelection_2026/stage_eve_inputs.sh   # rebuilds the 27 Nov inputs in /tmp/vic-eve-stage
VIC_EVE_STAGE=/tmp/vic-eve-stage python3 model/scripts/staged_run.py --years 2010 2014 2018 2022 --stages S0 S1 S2 S3 --sims 1500 --poll-sd ALP=2.3,LIB_NAT=2.7,ONP=3.0,GRN=2.0,OTH_IND=1.5 --out /tmp/check
VIC_EVE_STAGE=/tmp/vic-eve-stage python3 model/scripts/staged_run.py --years 2026 --stages S0 S1 S2 S3 S4 --poll-sd ALP=2.3,LIB_NAT=2.7,ONP=3.0,GRN=2.0,OTH_IND=1.5 --out /tmp/check
```

Running at 2,000 simulations changes the historical scores only at Monte Carlo scale: log loss by up to 0.03, Brier by up to 0.004, and mean seats by up to 0.3.
