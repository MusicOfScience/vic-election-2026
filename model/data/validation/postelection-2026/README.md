# Post-election 2026 validation data

- `vec_2026_assembly_results.csv`: VEC public district results pages (read 19 Dec 2026): first preferences in nine groups, elected party, official final pair (87 of 88; Hastings page still served from the election-night cache).
- `vec_2026_assembly_elected_members.csv`: VEC district results index, updated 18 Dec 2026 16:49 (88/88 declared).
- `vec_2026_assembly_candidates.csv`: candidate names and parties (the nomination list).
- `vec_2026_council_outcome.csv`: Council seats by family (ABC count, 17 Dec 2026; VEC 8/8 regions declared) and VEC provisional statewide first preferences (16 Dec 2026), as captured by MusicOfScience/vic2026-initial-response `election-snapshots.json`.
These files are scoring-only. The forecasting code never reads vote columns from them; the candidate list is used as the ballot.
