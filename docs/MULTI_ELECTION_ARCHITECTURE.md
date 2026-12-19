# Multi-election app: architecture outline

19 December 2026. Draft for owner review before any restructure.

**Goal:** one app with an election menu, a shared engine behind it, and Victoria 2026 kept frozen and reproducible for later reviews. NSW 2027 comes next, and federal or overseas elections can be added later without reworking the structure.

## 1. Routes and menu

| Route | Content | Status |
|---|---|---|
| `/` | Election index: cards for each election with date, status and headline | New |
| `/vic/2026/` | Today's Victorian dashboard, moved unchanged, plus a Review tab (forecast v outcome, audit, blind run) | Archived |
| `/nsw/2027/` | NSW forecast dashboard | Live, from February 2027 |
| `/fed/2028/`, ... | Added by registry entry | Later |

- **Top bar on every page:** an election switcher grouped by jurisdiction, with a status badge (Live, Archived, In review).
- **Within an election:** the existing section tabs (Forecast, Seats, Upper house, Polls, Count status, Review).
- **Static export:** each election route is its own static page tree, so the GitHub Pages export keeps working. The base path stays `/vic-election-2026` unless the repo is renamed (§6).

## 2. Election registry

`elections/registry.json` holds one entry per election:

| Field | Example |
|---|---|
| `id` | `vic-2026` |
| `jurisdiction` | `vic` |
| `name` | — |
| `polling_day` | — |
| `status` | `archived`, `live` or `review` |
| `houses` | — |
| `rules` | `model/jurisdictions/vic.yml` |
| `data_root` | `data/vic/2026/` |
| `archive_manifest` | for archived elections |
| `route` | — |

The menu, the build and the engine runner all read this one file. Adding an election means one registry entry, one rules file and one data folder.

## 3. Engine and jurisdiction rules

- **Shared engine** (today's `model/src/vicforecast/engine/`, renamed `elections_engine`):
  - poll layer;
  - spatial swing and noise;
  - origin-tracked preference count with an optional exhaustion term;
  - STV for regional or statewide upper houses;
  - scoring and staged-run tooling.
- **Jurisdiction rules files** (`model/jurisdictions/*.yml`): seats and majority; compulsory or optional preferences; upper-house design (regions or statewide, seats up, quota, above-the-line minimum); party-to-group mapping; and which flow sources to use.
- **Jurisdiction loaders** (`jurisdictions/vic.py`, `nsw.py`): read that jurisdiction's electoral-commission files into the common cycle contract. The engine never sees commission-specific formats.
- **The 2026 production model stays as it is** (`forecast_2026.py`) so the archived release stays reproducible. New forecasts use the shared engine only.

## 4. Data layout

```
data/
  vic/2026/  inputs/ outputs/ results/ review/   (archived; frozen)
  vic/history/  2010 2014 2018 2022              (backtest inputs)
  nsw/2027/  inputs/ outputs/
  nsw/history/  2015 2019 2023
  shared/aec_flows/ ...
```

The generated JSON the app reads lives under each election's `outputs/`. Each route imports only its own election's files.

## 5. How archived elections stay frozen

- **Archive manifest:** `archives/vic-2026.json` lists the SHA-256 of:
  - the 27 November release outputs, with the existing preservation receipt;
  - the official results captured on 18–19 December;
  - the review document;
  - the staged-run outputs;
  - the engine commit.
- **Build check:** CI fails if any archived file changes. The repo already has this check for provenance, and it would be extended to archives.
- **Named versions:** `vic-2026-release` (27 Nov forecast) and `vic-2026-review-v1` (review and blind run) are recorded with their commits in the archive manifest (see §7).
- **No re-runs at build time:** an archived page renders from its frozen files. A re-analysis creates a new review version alongside, and never overwrites.

## 6. Delivery in pull requests

| PR | Content |
|---|---|
| 1 | Restructure with no behaviour change: registry, index page, election switcher, Victorian dashboard moved to `/vic/2026/` with a redirect from the old path, data folders moved, archive manifest and check, tags. |
| 2 | Shared engine package and jurisdiction rules files. Victoria results reproduce exactly. |
| 3 | NSW data loaders and history (2015–2023). |
| 4 | NSW engine features: optional-preference exhaustion, statewide Council, separate LIB/NAT/SFF groups, flows by final-pair type, backtests. |
| 5 | NSW dashboard route, live poll registry and weekly runs. Frozen final run by 12 March 2027. |

**Later decision:** whether to rename the repo (for example `aus-elections`) once a second state is live. Renaming changes the public URL, so the old path would need a redirect.

## 7. What PR 1 actually did (19 December 2026)

- Registry, index page at `/`, election switcher on every page, and the Victorian dashboard at `/vic/2026/`. Root links with a `#section` hash forward to the same section under `/vic/2026/`.
- The dashboard's rendered text, all 524 figures and all 88 seat entries are identical to the old root page (checked by rendering both builds).
- `archives/vic-2026.json` freezes 401 tracked files; `npm run archives:check` runs in the build, the quality gates and the Pages deploy.
- The Pages deploy no longer re-stamps campaign status or refreshes the analyst feed, and its daily schedule is off.
- **Deferred to PR 2:** physically moving files into `data/<jurisdiction>/<year>/`. More than 20 generators, CI workflows and tests write to today's `app/` and `model/data/` paths, so the move goes with the shared engine and its loaders. The manifest freezes the files where they are.
- **Named versions instead of tags:** git tags can't be pushed from the agent's environment, so `archives/vic-2026.json` records the named versions: `vic-2026-release` on `0ddd428` (merge of PR #192) and `vic-2026-review-v1` on `a129299` (merge of PR #199). A later review adds a new entry and never edits an earlier one.
