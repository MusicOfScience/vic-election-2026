# 2026 Victorian election: forecast versus outcome

19 December 2026. Phase 2 of the post-election review: error measurement and diagnosis only. No model input, parameter or published output is changed on this branch.

## Sources

- **Forecast scored:** the 27 November experimental release (`metadata/election-eve-release-2026-11-27.json`, release commit `0ddd428`), rebuilt from its preserved inputs with `model/scripts/postelection_2026/stage_eve_inputs.sh`. The rebuild reproduces the published seat and hung-parliament probabilities exactly. Only floating-point digits in the poll mean differ.
- **Outcome:** public VEC result pages, read 19 December 2026. The 88 elected members come from the VEC district results index, updated 18 December 16:49 with 88/88 declared. Statewide formal votes reconcile to the VEC's district recheck total within 159 of 4,060,110.
  - **Primaries:** 58 districts come from their district pages and 30 from the voting-centre totals page. For those 30, the district page was served from an election-night cache.
  - **Final pair (2CP):** final preference-distribution pairs are available for the 58 district-page seats only. Winners are known for all 88.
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

Final-pair flows were fitted on the 58 seats with official distributions: bounded least squares, in-sample, with a 2CP RMSE of about 0.9pp.

| Flow | 2026 observed | Model prior, conditional on the final pair |
|---|---:|---:|
| ALP → GRN, Greens v Liberal | 0.78 | 0.47 |
| ONP → LIB, Labor v Liberal | 0.89 | 0.69 |
| GRN → LIB, Liberal v One Nation | 0.91 | 0.69 |
| ALP → LIB, Liberal v One Nation | 0.82 | 0.74 |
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

## 4. Proposed adjustments for the Phase 3 blind run

Every fit uses data dated on or before 27 November 2026. Hyperparameters are chosen by walk-forward replay on the existing 2010, 2014 and 2022 certifying cycles. 2018 stays diagnostic. The 2026 result is held out entirely and scored once.

| # | Change | Pre-election evidence used | Expected effect |
|---|---|---|---|
| P1 | Calibrate `systematic_floor` to historical final-poll-average errors, with a correlated major-party bias term (ALP and Coalition errors negatively correlated) | VEC 2010–2022 outcomes against the repository's historical poll reconstructions | Calibration: the 2026 result moves inside the 90% range. Little change to the centre. |
| P2 | Recency: drift or local-linear trend term, or half-life chosen by replay; final-week polls weighted by quality instead of held out | Poll registry only | ALP about −0.7 to −1.3pp. Removes the aggregation share of the error, not the industry bias. |
| P3 | Candidate-resolved IRV (R1), with Victorian Socialists as their own group | VEC 2022 nomination and primaries structure; R1 protocol | Fixes the counting path behind the Greens misses |
| P4 | Preference flows conditional on the final pair, anchored to VEC 2022 distributions and AEC 2025 House distributions | VEC 2022 transfers in the repo; AEC 2025 flows, to be fetched | ALP→GRN and ONP→LIB move toward observed levels |
| P5 | District noise by party, with ONP and OTH wider; ONP regional adjustment from Senate 2025 regional results and August Upper House regional polls | AEC 2025 Senate; existing regional poll | Better ONP geography and honest local uncertainty |
| P6 | Council: candidate-group STV with voter-directed exhaustion; no pooled OTH group | Rules and 2026 group registrations | Greens and OTH seat error in the Council |

**Guards against overfitting:**

- No parameter is fitted to 2026 flows or residuals. The in-sample 2026 flow fit above is an upper bound only.
- Each change is scored alone and then combined.
- Results are reported both as "statewide vote fixed at the poll aggregate" and as "statewide vote fixed at actual", so polling-error luck is separated from structural improvement.
- Only P1 and P2 can change the published statewide centre, and neither can reach the industry-wide polling bias without a post-hoc adjustment. We are not proposing one.

**Reproduce:** set `VIC_EVE_STAGE`, run `model/scripts/postelection_2026/stage_eve_inputs.sh`, then `diagnose.py`, `polls.py`, `flows.py` and `regions.py` in the same folder.
