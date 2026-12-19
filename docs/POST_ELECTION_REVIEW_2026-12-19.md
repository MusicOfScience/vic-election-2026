# 2026 Victorian election: forecast versus outcome

19 December 2026. Phase 2 of the post-election review: error measurement and diagnosis only. No model input, parameter or published output is changed on this branch.

## Sources

- **Forecast scored:** the 27 November experimental release (`metadata/election-eve-release-2026-11-27.json`, release commit `0ddd428`), rebuilt from its preserved inputs with `model/scripts/postelection_2026/stage_eve_inputs.sh`. The rebuild reproduces the published seat and hung-parliament probabilities exactly. Only floating-point digits in the poll mean differ.
- **Outcome:** public VEC result pages, read 19 December 2026. The 88 elected members come from the VEC district results index, updated 18 December 16:49 with 88/88 declared. Statewide formal votes reconcile to the VEC's district recheck total within 159 of 4,060,110.
  - **Primaries:** 58 districts come from their district pages and 30 from the voting-centre totals page. For those 30, the district page was served from an election-night cache.
  - **Final pair (2CP):** official preference-distribution pairs are available for 76 seats. A second pass on 19 December recovered 18 more, each matching the voting-centre formal total exactly. The other 12 pages are still served from the election-night cache: Berwick, Clarinda, Cranbourne, Croydon, Frankston, Gippsland East, Hastings, Hawthorn, Lara, Oakleigh, Ripon and Tarneit.
  - **Winners:** known for all 88. Every one of the 76 final pairs agrees with the declared member.
  - **Labor's 3 seats:** three independent sources agree. The VEC seat table gives Liberal 63, Nationals 11, Greens 9, Labor 3 and One Nation 2. The ABC calls give Coalition 74, Greens 9, Labor 3 and One Nation 2. The 76 official final pairs agree with both.
- **Data:** `model/data/validation/postelection-2026/vec_2026_assembly_results.csv` holds the results split into nine party groups: ALP, LIB, NAT, ONP, GRN, VS, FF, IND, OTH.
- **Not used:** the private VEC media feed, because of the terms restriction.

## 1. Headline errors

| | ALP | Coalition | ONP | GRN | OTH |
|---|---:|---:|---:|---:|---:|
| Poll aggregate, 27 Nov | 22.36 | 31.15 | 20.97 | 14.35 | 11.17 |
| Actual primary | 17.93 | 35.28 | 20.47 | 15.03 | 11.29 |
| Error (forecast − actual) | **+4.43** | **−4.13** | +0.50 | −0.68 | −0.12 |
| Forecast seats (mean) | 28.1 | 44.9 | 11.9 | 3.1 | 0.0 |
| Actual seats | 3 | 74 | 2 | 9 | 0 |

- **Seat winners:** the favoured party won 50/88 seats (56.8%). Multiclass Brier 0.592. Log loss 1.149. The certifying historical mean was 0.840 winner accuracy, Brier 0.219 and log loss 1.049.
- **District primaries:** mean absolute error 4.16pp across the five groups. ALP was too high by 4.5 and Coalition too low by 4.1 on average.
- **Calibration:** the ALP poll draw had sd 0.93pp, and no draw out of 5,000 reached 17.93. The forecast gave Labor ≤10 seats a probability of 0.5% and ≤3 seats a probability of 0. The model left the actual result outside its stated uncertainty, not merely in a tail.

## 2. Where the seat error came from

Each step swaps one forecast input for the observed value. Step A keeps the model's own spread of poll draws, centred on the actual statewide vote. Step B feeds the actual district primaries into the model's preference count. The steps are sequential and diagnostic, not additive effects.

| Step | Winner accuracy | Brier | ALP | Coalition | ONP | GRN |
|---|---:|---:|---:|---:|---:|---:|
| Published forecast | 56.8% | 0.592 | 28.1 | 44.9 | 11.9 | 3.1 |
| A: actual statewide vote | 77.3% | 0.295 | 11.2 | 64.8 | 8.4 | 3.6 |
| B: actual district primaries | 87.5% | 0.200 | 13.2 | 67.5 | 3.5 | 3.1 |
| Actual | 100% | 0 | 3 | 74 | 2 | 9 |

How each component moved the Coalition seat count, which the forecast put 29 seats too low:

- **Statewide polling:** +20 seats.
- **District vote distribution:** +3.
- **Counting and preferences:** +6.5. This component also accounts for the entire Greens miss of 6 seats and 10 of Labor's 25.

## 3. Diagnosis by component

### 3.1 Statewide polling: industry bias plus aggregation choices

- **Industry bias:** every final-week poll overstated Labor. DemosAU had 19, Newspoll 20, Resolve 20, RedBridge 22 and Morgan 22.5, against 17.9. Even a simple mean of the five final-week polls misses ALP by +2.8 and Coalition by −2.9. That part is shared by all pollsters, so no aggregation choice removes it.
- **Aggregation choices** added about 1.6pp on ALP:

| Aggregate | ALP | Coalition | MAE, 4 majors |
|---|---:|---:|---:|
| Published: 45-day half-life, 3 of 5 final polls | 22.43 | 31.14 | 2.47 |
| 45-day, all 5 final polls | 21.77 | 31.42 | 2.17 |
| 21-day, all 5 final polls | 21.17 | 32.07 | 1.70 |
| Simple final-week mean | 20.70 | 32.40 | 1.49 |

  - Labor fell steadily all year (25.4 in March, 22.4 by late November), so a 45-day half-life lags the trend.
  - Holding Newspoll and Resolve to sensitivity-only removed the two lowest Labor readings.
  - Partially pooled house effects sum to zero, so they cannot absorb a bias shared by every pollster.
- **Uncertainty:** the `systematic_floor` of 0.035 in additive-log-ratio space gives about ±0.9pp sd on a 22% party. Australian final-poll averages routinely miss major-party primaries by 2–4pp. The floor is the main reason the outcome fell outside the forecast's range.

### 3.2 District vote distribution, given the right statewide vote

District primary MAE with the actual statewide vote is 3.52pp. The model's logit swing beats the alternatives:

| Swing model | MAE |
|---|---:|
| Model's logit swing | 3.52 |
| Proportional | 4.87 |
| Uniform additive | 6.05 |

The swing form is sound. Residual district error remains, by party:

| Party | Residual sd (pp) | Share explained by region | Pattern |
|---|---:|---:|---|
| ONP | 5.1 | 43% | +4 to +6 in Eastern and Western Victoria; −2.5 to −5 in Northern and Western Metro, e.g. Kororoit −13.5, Greenvale −11.7. The 2025 federal surface misplaced One Nation's geography. |
| OTH | 5.9 | 32% | Victorian Socialists in Northern and Western Metro, e.g. Footscray +16.3 and Williamstown +15.1; strong independents in Benambra and Ovens Valley. |
| Coalition | 5.4 | 24% | Southern Metro +5.6, e.g. Caulfield +13.4. |
| GRN | 3.5 | 20% | Greens overstated in the inner city: Brunswick −14.5, Richmond −9.1. Victorian Socialists took share. |
| ALP | 3.0 | 18% | |

- **District shock too small:** `district_shock_sd` 0.145 implies about 3pp sd for a 30% party. Observed sd is 5pp or more for ONP, Coalition and OTH. Local noise is underestimated for parties with no state track record and for candidate-driven contests.

### 3.3 Counting and preferences

With perfect district primaries, the five-group IRV count still misses 11 seats:

- **Labor given seats the Greens won (6):** Broadmeadows, Footscray, Northcote, Pascoe Vale, Preston and Williamstown.
- **Labor given seats the Coalition won (3):** Ivanhoe, Narre Warren South and Oakleigh.
- **Coalition seats given to One Nation or an independent (2):** Melton went to ONP and Benambra to OTH.

Fed the actual five-group primaries, the model's count picks the correct final pair in only 54 of 76 seats. Where the pair is right, 2CP MAE is still 5.1pp.

Final-pair flows were fitted on the 76 seats with official distributions: bounded least squares, in-sample, with a 2CP RMSE of about 0.8pp.

| Flow | 2026 observed | Model prior, conditional on the final pair |
|---|---:|---:|
| ALP → GRN, Greens v Liberal | 0.77 | 0.47 |
| ONP → LIB, Labor v Liberal | 0.91 | 0.69 |
| GRN → LIB, Liberal v One Nation | ≈1.0 | 0.69 |
| ALP → LIB, Liberal v One Nation | 0.67 | 0.74 |
| VS → GRN, Greens v Liberal | ≈1.0 | VS is pooled in OTH, which sends 0.13 to GRN |

Two structural defects explain the Greens and Labor misses:

1. **Pooling minor candidates into OTH_IND.** Victorian Socialists (4.0% statewide, 13.9% in Preston) sit inside a single synthetic OTH candidate whose preferences mostly go to Labor, Coalition and One Nation. In reality VS preferences lift the Greens past Labor, Labor is excluded, and Labor preferences elect the Greens. This is the defect the repository's own R1 challenger found on 2014–2022 data on 29 October (`docs/CANDIDATE_RESOLUTION_IRV_RESULTS_2026-10-29.md`). R1 was held back on calibration grounds.
2. **Labor-to-Greens flow too weak.** The hand prior was not anchored to observed contests where Labor is excluded. VEC 2022 has no such exclusions, but federal contests with Labor excluded were available before the election.

### 3.4 Council

Seats out of 40:

| | Coalition | ONP | GRN | ALP | OTH |
|---|---:|---:|---:|---:|---:|
| Forecast mean | 13.6 | 8.8 | 3.5 | 10.3 | 3.8 |
| Actual (ABC count, 17 Dec) | 16 | 9 | 9 | 6 | 0 |

The same pooling defect applies. A single OTH group wins seats that fragmented micro-parties cannot win under the 2026 voter-directed rules without group voting tickets, and the Greens lose the quotas they reach on transfers.


**Council with the actual vote:** fed the actual statewide Council vote (ALP 16.9, Coalition 34.2, ONP 21.1, GRN 15.0, Other 12.8) in every region, the model's STV count with 10% exhaustion returns Greens 0.9 and Other 7.1 of 40 seats. The actual result was 9 and 0. With 35% exhaustion it still gives Greens only 3.2. The Council miss is structural, not a polling problem.

## 4. Model build audit

Codes in the second column mark how each 2026 impact was established:

- **M:** measured on 2026 in this review.
- **H:** measured from the repository's own history.
- **S:** shown by the repository's pre-election research, which was not promoted.
- **Q:** qualitative.

### 4.1 Poll aggregation (`polling/latent.py`)

| # | Shortcoming | Evidence | 2026 impact | Fix |
|---|---|---|---|---|
| B1 | Static exponential-decay average, with no trend or time dynamics. A 45-day half-life lags a moving race. | ALP aggregate fell from 25.4 in March to 22.4 in late November and kept falling. A 21-day half-life gives 21.7. | M: ALP +0.8pp | Local-linear-trend state-space model, or a half-life chosen by replay; add drift variance from the last poll to election day |
| B2 | House effects are shrunk toward the weighted centre, so they sum to about zero. The shrink constant of 2400 is hard-coded. | By construction an error shared by all pollsters is invisible. All five final polls overstated ALP. | M: ALP +2.8pp (industry bias) | Explicit industry-bias term with a prior from historical misses; house effects anchored to past election outcomes, not to each other |
| B3 | The uncertainty build is ad hoc: residual covariance divided by `weights.sum()/1000`, plus `systematic_floor` 0.035 in ALR space. There is no horizon term. | Posterior ALP sd 0.93pp, Coalition 1.09pp. The repo's own final-aggregate misses for 2010–2022 have RMS 2.3pp for ALP and 2.7pp for Coalition. | M: P(result) = 0 for ALP; Labor ≤10 seats given 0.5% | Calibrate total error to the historical miss distribution; score 80/90% coverage |
| B4 | ALR coordinates reference OTH_IND, and the floor is added independently per coordinate. There is no structured ALP↔Coalition trade-off. | The 2026 miss was a near-pure ALP→Coalition swap (+4.4/−4.1). | Q | Covariance over party pairs estimated from historical misses |
| B5 | Admission governance holds credible polls out of the centre. | Newspoll (ALP 20) and Resolve (ALP 20) were sensitivity-only. Admitting them moves ALP from 22.4 to 21.8. | M: ALP +0.7pp | Admit by default with quality weights; use holds only for provenance failure, not for missing method detail |

### 4.2 Baseline and spatial model (`forecast_2026.build_assembly_seed`, local patterns)

| # | Shortcoming | Evidence | 2026 impact | Fix |
|---|---|---|---|---|
| C1 | The 2022 baseline is inconsistent between districts. Official VEC 2022 district primaries get weight 0.78 in only the 39 districts with indicative distributions. The other 49 use the AEC federal surface shrunk 0.62, although official VEC 2022 primaries for all 88 are in the repo. | Baseline vs official 2022 MAE is 1.1pp in the 39 districts and 3.2pp in the 49. Using official 2022 everywhere is worse on 2026 (MAE 3.95 vs 3.52), because 2022 candidate effects don't persist. | M: none, the blend helped | Keep the blend but apply one weight to all 88, chosen by replay |
| C2 | Swing form | Logit swing beats proportional and uniform: MAE 3.52 vs 4.87 and 6.05 with the right statewide vote. | Positive | Keep |
| C3 | Region shock too small | Implied 2026 region effects are 0.09–0.27 logit by party; model sd is 0.052. | M: overconfidence | Party-specific region sd, calibrated by replay |
| C4 | District shock too small and the same for every party | Implied within-region sd: ALP 0.19, LIB 0.17, ONP 0.19, GRN 0.21, OTH 0.40 logit; model sd is 0.145. | M: overconfidence | Party-specific sd; OTH and ONP widest |
| C5 | One Nation geography from the 2022 federal surface | 43% of ONP residual variance is regional: Eastern and Western Victoria +4 to +6pp, Northern and Western Metro −2.5 to −5. | M, and S: the 11 November 2025-geography shadow moved Coalition +3.1 and ONP −2.2 seats, in the right direction | 2025 House and Senate ONP geography; region adjustment from the regional poll |
| C6 | No candidate terms: incumbency, retirement or high-profile independents | With the right statewide vote, ALP runs +0.6 in Labor-held seats and −1.9 in Coalition-held seats. Greens run −7.8 in their 4 held seats, where Victorian Socialists took share. Benambra's independent polled 31.7%. | M: about 2.5pp ALP incumbency gap; IND seats unmodelled | Incumbency and retirement covariates fitted on 2010–2022; independent candidates from nominations, with their own vote prior |
| C7 | Hard-coded constants without a documented fit: `ASSEMBLY_2022_TARGET`, `PREFERENCE_PRIOR`, local logit limits, Greens multiplier 1.28, ONP clip ±1.1/−1.2 | Code inspection | Q | Move to config with provenance; fit by replay |

### 4.3 Count and preferences (`_count_irv`, `PREFERENCE_PRIOR`)

| # | Shortcoming | Evidence | 2026 impact | Fix |
|---|---|---|---|---|
| D1 | OTH_IND is counted as one synthetic candidate. This was already found by R1 on 29 October and not promoted. | With actual primaries, the final pair is right in only 54 of 76 seats, 2CP MAE is 5.1pp, and there are 11 wrong winners | M: 6.5 Coalition and 6 Greens seats | Candidate-resolved count; Victorian Socialists and Family First as their own groups |
| D2 | Flow prior is hand-set, with one draw per simulation shared by every seat and concentration 72 | ALP→GRN conditional 0.47 vs 0.77 observed; ONP→LIB 0.69 vs 0.91 | M: included in D1 | Flows by final pair, anchored to VEC 2022 and AEC 2025 House distributions; seat-level dispersion |
| D3 | No three-cornered Coalition contests (LIB and NAT collapsed into one group) | Ripon in 2026; more common in NSW | Q: VIC; material for NSW | Split LIB and NAT where both nominate |
| D4 | No ballot mask in the 2026 engine. The historical engine has one. | Every group contested all 88 seats in 2026, but the gap is real | None in 2026 | Use nominations as the ballot universe |

### 4.4 Council

| # | Shortcoming | Evidence | 2026 impact | Fix |
|---|---|---|---|---|
| E1 | A pooled OTH group plus 10% exhaustion under the 2026 voter-directed rules | Fed the actual Council vote: Greens 0.9 and OTH 7.1 seats, against 9 and 0 actual | M: the whole Greens and OTH Council miss | Group-level STV over registered groups; exhaustion from voter-directed evidence |
| E2 | Anchored to 2022's group-voting-ticket-era result (OTH 25%) | `COUNCIL_2022_TARGET` | Q | Re-anchor on the 2026 rules; use regional polls |

### 4.5 Validation, testing and process

| # | Shortcoming | Evidence | Impact | Fix |
|---|---|---|---|---|
| F1 | The backtest engine is not the production engine. `historical_forecast.py` re-implements the count, uses a different poll model (fixed log noise of 0.045, no house effects), has no One Nation group, and hard-codes `2018-11-23` inside its 2018 functions. | Code inspection | The 2026 poll layer, ONP handling and preference prior were never backtested. The certified 0.84 winner accuracy says nothing about them. | One engine, parameterised by election cycle |
| F2 | The backtest elections are unlike 2026: two-party-dominant contests with about 2pp poll misses | 2010–2022 cycles | Certification gave false comfort | Add the 2025 federal House results in Victoria (five groups, ONP, independents) as a count-model validation set |
| F3 | Tests are structural only: sums, shapes and reproducibility. There are no coverage or calibration tests. | `model/tests`: 127 pass; 7 fail or error from a missing `azure` dependency and git state | Q | Add coverage tests on replay folds, and make the test environment complete |
| F4 | Governance outweighs the model. The core model is about 1,900 lines; around it sit 61 docs (about 6,900 lines), 164 metadata files and 146 scripts. Three pre-election improvements, all in the right direction, stayed research-only: R1, the ONP 2025 geography and the preference-uncertainty stress. Two final polls were held out, and the registered final seal was missed. | Repo inventory; documents dated 29 October, 11 November and 27 November | M/S: the unpromoted work bore on about a third of the Coalition seat miss (count 6.5 + ONP geography 3.1 of 29) | Champion/challenger rule: promote automatically when the replay score improves by a pre-set margin; publish the challenger alongside |
| F5 | Reproducibility is good | The 27 November release rebuilds exactly from preserved inputs | Positive | Keep |

## 5. Revised fix plan for the blind run (awaiting go-ahead)

**Order:**

1. Data: the 12 remaining final pairs, via VEC downloads or a later fetch.
2. Single engine (F1).
3. Fixes added one at a time, in this order: count (D1, D2, D3, D4); spatial (C3, C4, C5, C6); polling (B1, B2, B3, B4, B5); Council (E1, E2).
4. Report each fix's marginal gain and the combined gain.

**Validation design:**

- **Fitting:** walk-forward folds for 2010, 2014, 2018 and 2022. 2018 runs on the v2 engine and is flagged, because its v1 replay had a defect.
- **Extra count-model fold:** 2025 federal House results in Victoria, all data dated before 27 November 2026.
- **Hold-out:** 2026 is scored once, at the end.

**Scoring:**

- statewide primary error and 80/90% coverage;
- district primary MAE;
- final-pair accuracy and 2CP MAE, over 76 seats until the other 12 are recovered;
- winner accuracy, Brier and log loss;
- seat-total coverage.

**Each score is reported in two settings:**

1. Statewide vote set to the pre-election poll aggregate. This shows what the fixed model would have published.
2. Statewide vote set to actual. This shows conversion quality without polling luck.

**Guards:**

- Nothing is fitted to 2026 flows or residuals. The in-sample 2026 flow fit in §3.3 is an upper bound only.
- No post-hoc correction for the industry polling bias. B2 and B3 widen uncertainty from historical evidence; they don't shift the centre toward 2026.

## 6. Staged blind run: results (19 December 2026)

Hudson chose the historical polling-error width. Stage 3 and stage 4 were frozen in commit `94310ae` before 2026 was scored, and 2026 was then scored once. Engine: `model/src/vicforecast/engine/`. Runner: `model/scripts/staged_run.py`. Outputs: `model/data/engine_v2/staged_run/*.json`.

**Stages** (each one adds to the one before):

- **S0, production replica:** reproduces the 27 November release (Coalition 45.0, Labor 28.1, ONP 11.8, GRN 3.1).
- **S1, candidate-level count:** every nominated candidate is counted, with origin-tracked transfers. Flows come from a one-dimensional spatial-choice model fitted to the AEC Victorian flow tables of the federal election before each state one: 2010, 2013, 2016, 2022 and 2025.
- **S2, spatial noise and incumbency:** region and district noise by family, and an incumbency term, fitted leave-one-cycle-out on 2010–2022. ONP takes the widest major-party value.
- **S3, polling:** total error at the owner-set historical width (ALP 2.3, Coalition 2.7, ONP 3.0, GRN 2.0, OTH 1.5pp; ALP–Coalition correlation −0.5), a 21-day half-life, a damped trend and all five final polls.
- **S4, Council:** STV over the registered 2026 groups, with 15% exhaustion per transfer under the "number at least 5 above the line" rule.

### 6.1 2026, polls as they stood (what each stage would have published)

| Stage | Winners right | Brier | Log loss | Coalition | ALP | ONP | GRN | Statewide actual inside 80% band |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| S0 | 58.0% | 0.593 | 1.151 | 45.0 | 28.1 | 11.8 | 3.1 | ALP no, Coalition no |
| S1 | 46.6% | 0.691 | 1.264 | 38.5 | 34.6 | 8.4 | 6.5 | ALP no, Coalition no |
| S2 | 47.7% | 0.588 | 0.975 | 37.6 | 32.3 | 9.8 | 7.8 | ALP no, Coalition no |
| S3 | **60.2%** | **0.488** | **0.832** | 41.7 | 27.4 | 9.1 | 9.3 | **all five yes** |
| Actual | | | | 74 | 3 | 2 | 9 | |

### 6.2 2026, statewide vote set to actual (vote-to-seat conversion only)

| Stage | Winners right | Brier | Log loss | Final pair right | 2CP MAE | Coalition | ALP | ONP | GRN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 77.3% | 0.296 | 0.650 | 58.6% | 5.94 | 64.9 | 11.2 | 8.3 | 3.5 |
| S1 | 78.4% | 0.335 | 0.612 | 58.6% | 5.53 | 56.7 | 15.3 | 7.6 | 8.5 |
| S2 | 77.3% | 0.341 | 0.616 | 57.5% | 5.66 | 51.0 | 17.7 | 9.3 | 9.6 |
| S3 | 77.3% | 0.345 | 0.623 | 59.8% | 5.72 | 50.4 | 17.8 | 9.6 | 9.8 |

### 6.3 Council (40 seats)

| Stage | Coalition | ONP | GRN | ALP | OTH | Seat MAE |
|---|---:|---:|---:|---:|---:|---:|
| S0 production count | 13.6 | 8.8 | 3.4 | 10.4 | 3.8 | 3.29 |
| S4 | 14.1 | 9.9 | 6.0 | 10.0 | **0.0** | **1.97** |
| Actual | 16 | 9 | 9 | 6 | 0 | |

### 6.4 Historical folds (polls as they stood; winners right / Brier / log loss)

| Cycle | S0 | S1 | S2 | S3 |
|---|---|---|---|---|
| 2010 | 88.6% / 0.135 / 0.203 | 89.8% / 0.157 / 0.248 | 88.6% / 0.170 / 0.287 | 89.8% / 0.172 / 0.292 |
| 2014 | 80.7% / 0.288 / 0.472 | 81.8% / 0.288 / 0.584 | 84.1% / 0.279 / 0.466 | 83.0% / 0.289 / 0.482 |
| 2018 | 87.5% / 0.171 / 0.362 | 86.4% / 0.187 / 0.371 | 86.4% / 0.184 / 0.339 | 86.4% / 0.184 / 0.345 |
| 2022 | 83.9% / 0.243 / 0.497 | 78.2% / 0.289 / 0.481 | 79.3% / 0.253 / 0.423 | 80.5% / 0.241 / 0.412 |

S3 uses the owner-set width, which was derived from these same four cycles, so its historical rows are not fully out of sample.

### 6.5 What the run shows

1. **Uncertainty is now honest.**
   - S3 is the first version where the actual statewide vote sits inside the forecast's 80% band for every party.
   - 2026 log loss falls from 1.15 to 0.83, about 28%, and Brier from 0.59 to 0.49.
   - The central seat count is still far from the result (Coalition 42 against 74), because the shared polling miss remains. That is by design: no correction was tuned to 2026.
2. **The Greens and "Other" problem is fixed.**
   - Assembly Greens go from 3.1 to 9.3 seats against 9 actual.
   - In the Council, "Other" goes from 3.8 seats to 0.0 against 0, and Greens from 3.4 to 6.0 against 9. Council seat MAE falls from 3.3 to 2.0.
3. **A new error appeared: the flow model is too kind to Labor in Labor-v-Coalition seats.**
   - With the actual statewide vote, S1–S3 give Labor 15–18 seats against 3, where S0 gave 11.
   - The cause is One Nation preferences. The 2025 federal flows the model learned from send ONP voters to the Coalition over Labor at 0.68 (raw AEC figure 0.75). The 2026 state count observed about 0.91.
   - A one-dimensional model also cannot let left-leaning voters favour the Liberals over One Nation more strongly than its geometry allows.
   - S1's two-candidate error still improves, from 5.9 to 5.5pp, because the Greens contests are now right.
4. **History:** on two-party-era cycles the stages leave accuracy roughly unchanged. 2022 loses about 3 points of winner accuracy, while 2022 log loss improves from 0.50 to 0.41.

### 6.6 Recommended next changes (not yet run; each needs its own frozen test)

- **One Nation preference flows:** use evidence from state elections and by-elections where One Nation polled strongly, for example the 2024 Queensland state count, instead of federal Victorian tables alone. Fit the flows by final-pair type, not on one dimension. Validate on the 2025 federal Victorian division-level distributions.
- **Shared polling bias:** keep the width. Separately, test whether a prior on the direction of the error is justified, such as a late swing against a long-serving government. That would have to be tested across Australian state elections, not on 2026.
- **Historical poll records:** they hold three to seven polls per cycle, so half-life and trend cannot be tuned meaningfully. Rebuild them before relying on S3's recency settings.

**Reproduce:**

- **Phase-2 diagnosis:** set `VIC_EVE_STAGE`, run `model/scripts/postelection_2026/stage_eve_inputs.sh`, then `diagnose.py`, `polls.py`, `flows.py` and `regions.py` in that folder.
- **Staged run:** `python3 model/scripts/staged_run.py --years 2010 2014 2018 2022 --stages S0 S1 S2 S3 --poll-sd ALP=2.3,LIB_NAT=2.7,ONP=3.0,GRN=2.0,OTH_IND=1.5`, then the same with `--years 2026 --stages S0 S1 S2 S3 S4`.
