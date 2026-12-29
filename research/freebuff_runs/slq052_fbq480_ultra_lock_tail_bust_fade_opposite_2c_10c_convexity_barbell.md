# SLQ-052 — Fading FBQ-480 Mispriced >90c Ultra-Locks via Opposite-Side 2c-10c Longshots: Real Opposite-Ask Spread + 1c Fee-Floor Audit, Fragile-Favorite 2-Leg Tail-Bust Combos & Barbell Bankroll Sleeve

**Research only.** No database was opened. No bet, order, RFQ, endpoint, process, or environment variable was touched.

## Strongest counterargument: the opposite ask is the other side’s executable ask

The opposite ticket was priced from `no_ask` for YES favorites and `yes_ask` for NO favorites in the latest eligible pregame quote, then joined to the settled binary result. The executable ask is never substituted with `1 - favorite_ask`. Fees use the exact cent-ceiling taker formula.

- F3 rebuild: **55,351** settled binary quote sides, **19 ET dates**, 2026-12-03 to 2026-12-23; coverage gate **True**. Nov 28/29 exclusions: 0.
- Direct opposite ask minus `1 - fav_bid` average consistency residual: 0.000000.
- The difference between the naive complement and executable opposite ask is quantified band by band below; observed opposite-side fee drag is separate.

### Reproduced FBQ-480 favorite bust table with real quotes

| Favorite ask band | n | ET dates | Bust rate | Implied bust after fee | Excess bust | Game CI | Date CI | Mean fav ask |
|---|---:|---:|---:|---:|---:|---|---|---:|
| (0.90,0.93] | 3455 | 18 | 9.29% | 6.98% | 2.31% | [0.0123, 0.0346] | [0.0148, 0.0305] | 0.9202 |
| (0.93,0.96] | 2978 | 19 | 6.95% | 4.09% | 2.87% | [0.0189, 0.0379] | [0.0225, 0.0359] | 0.9491 |
| (0.96,0.98] | 1920 | 19 | 2.92% | 1.48% | 1.44% | [0.0070, 0.0227] | [0.0072, 0.0228] | 0.9752 |

### Paired opposite ask, spread, fee-floor, and break-even spread

| Favorite band | Historical training bust q | F3 favorite n | Mean opposite ask | Mean `1 - fav ask` | Price spread drag | Opposite fee | Total spread+fee drag | Mean fee / ask | `s*` median | F3 opposite ROI | Train-q EV/contract |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| (0.90,0.93] | 9.15% | 3455 | 0.1000 | 0.0798 | 2.02% | 0.0100 | 3.02% | 10.15% | 0.0100 | -15.50% | -0.0185 |
| (0.93,0.96] | 7.33% | 2978 | 0.0739 | 0.0509 | 2.31% | 0.0100 | 3.31% | 13.98% | 0.0100 | -17.18% | -0.0106 |
| (0.96,0.98] | 4.58% | 1920 | 0.0496 | 0.0248 | 2.48% | 0.0100 | 3.48% | 21.57% | 0.0100 | -51.05% | -0.0138 |

Spread and fee drags in the table are percentage points of contract price; the fee itself is one cent in these low-ask bands. `s*` is an exact cent-tick frontier using prior-season real-vig favorite bust probability and the cent-rounded fee schedule; it is a training-based expected-value boundary, not a realized guarantee. F3 ROI uses real opposite asks and F3 outcomes.

## Walk-forward taker singles (2¢–10¢; real-vig historical / real Kalshi F3)

Historical F1 is 2023-24 train → 2024-25 test; F2 is 2023-24..2024-25 train → 2025-26 test. Candidate contracts satisfy `fair <= 0.10`; zero-vig `translated_main_fair` contributes zero used rows. F3 uses the complete multi-date quote/result join.

| Arm / fold / cell | n | days | dates | mean ask | hit | net ROI/contract | game 95% CI | date 95% CI | status |
|---|---:|---:|---|---:|---:|---:|---|---|---|
| A_unconditional / F1 / F1\|[0.02,0.04)\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.02,0.04)\|NBA\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.02,0.04)\|NCAAB\|game | 33 | 21 | 2024-11-04..2025-03-20 | 0.0377 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | OK |
| A_unconditional / F1 / F1\|[0.02,0.04)\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.02,0.04)\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.02,0.04)\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.02,0.04)\|ALL | 33 | 21 | 2024-11-04..2025-03-20 | 0.0377 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | OK |
| A_unconditional / F1 / F1\|[0.04,0.07)\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.04,0.07)\|NBA\|prop | 3 | 3 | 2024-10-22..2025-01-10 | 0.0568 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | TOO SHORT |
| A_unconditional / F1 / F1\|[0.04,0.07)\|NCAAB\|game | 122 | 51 | 2024-11-04..2025-03-21 | 0.0572 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | OK |
| A_unconditional / F1 / F1\|[0.04,0.07)\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.04,0.07)\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.04,0.07)\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.04,0.07)\|ALL | 125 | 54 | 2024-10-22..2025-03-21 | 0.0572 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | OK |
| A_unconditional / F1 / F1\|[0.07,0.10]\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.07,0.10]\|NBA\|prop | 3 | 3 | 2024-11-01..2025-03-30 | 0.0803 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | TOO SHORT |
| A_unconditional / F1 / F1\|[0.07,0.10]\|NCAAB\|game | 124 | 55 | 2024-11-04..2025-03-21 | 0.0831 | 0.81% | -91.34% | [-1.0000, -0.7387] | [-1.0000, -0.7266] | OK |
| A_unconditional / F1 / F1\|[0.07,0.10]\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.07,0.10]\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.07,0.10]\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F1 / F1\|[0.07,0.10]\|ALL | 127 | 57 | 2024-11-01..2025-03-30 | 0.0830 | 0.79% | -91.53% | [-1.0000, -0.7438] | [-1.0000, -0.7107] | OK |
| A_unconditional / F2 / F2\|[0.02,0.04)\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.02,0.04)\|NBA\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.02,0.04)\|NCAAB\|game | 54 | 24 | 2025-11-03..2026-03-20 | 0.0361 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | OK |
| A_unconditional / F2 / F2\|[0.02,0.04)\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.02,0.04)\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.02,0.04)\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.02,0.04)\|ALL | 54 | 24 | 2025-11-03..2026-03-20 | 0.0361 | 0.00% | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | OK |
| A_unconditional / F2 / F2\|[0.04,0.07)\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.04,0.07)\|NBA\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.04,0.07)\|NCAAB\|game | 104 | 39 | 2025-11-03..2026-03-19 | 0.0568 | 0.96% | -85.60% | [-1.0000, -0.5639] | [-1.0000, -0.6425] | OK |
| A_unconditional / F2 / F2\|[0.04,0.07)\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.04,0.07)\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.04,0.07)\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.04,0.07)\|ALL | 104 | 39 | 2025-11-03..2026-03-19 | 0.0568 | 0.96% | -85.60% | [-1.0000, -0.5642] | [-1.0000, -0.6267] | OK |
| A_unconditional / F2 / F2\|[0.07,0.10]\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.07,0.10]\|NBA\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.07,0.10]\|NCAAB\|game | 206 | 83 | 2025-11-03..2026-03-20 | 0.0837 | 3.40% | -63.74% | [-0.8959, -0.3707] | [-0.8635, -0.3690] | OK |
| A_unconditional / F2 / F2\|[0.07,0.10]\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.07,0.10]\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.07,0.10]\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F2 / F2\|[0.07,0.10]\|ALL | 206 | 83 | 2025-11-03..2026-03-20 | 0.0837 | 3.40% | -63.74% | [-0.8957, -0.3350] | [-0.8597, -0.3615] | OK |
| A_unconditional / F3 / F3\|[0.02,0.04)\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.02,0.04)\|NBA\|prop | 26 | 10 | 2026-12-05..2026-12-23 | 0.0300 | 3.85% | -3.85% | [-1.0000, 2.4091] | [-1.0000, 1.4405] | TOO SHORT |
| A_unconditional / F3 / F3\|[0.02,0.04)\|NCAAB\|game | 195 | 17 | 2026-12-04..2026-12-23 | 0.0300 | 3.08% | -23.08% | [-0.7487, 0.4031] | [-0.8016, 0.3423] | OK |
| A_unconditional / F3 / F3\|[0.02,0.04)\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.02,0.04)\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.02,0.04)\|NHL\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.02,0.04)\|ALL | 221 | 18 | 2026-12-04..2026-12-23 | 0.0300 | 3.17% | -20.81% | [-0.7630, 0.3953] | [-0.8278, 0.4706] | OK |
| A_unconditional / F3 / F3\|[0.04,0.07)\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.04,0.07)\|NBA\|prop | 756 | 16 | 2026-12-03..2026-12-23 | 0.0526 | 4.37% | -30.25% | [-0.5295, -0.0501] | [-0.5559, -0.0456] | OK |
| A_unconditional / F3 / F3\|[0.04,0.07)\|NCAAB\|game | 1431 | 19 | 2026-12-03..2026-12-23 | 0.0509 | 2.94% | -51.84% | [-0.6662, -0.3612] | [-0.6656, -0.3632] | OK |
| A_unconditional / F3 / F3\|[0.04,0.07)\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.04,0.07)\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.04,0.07)\|NHL\|prop | 27 | 11 | 2026-12-03..2026-12-21 | 0.0567 | 3.70% | -44.44% | [-1.0000, 0.8519] | [-1.0000, 1.0693] | TOO SHORT |
| A_unconditional / F3 / F3\|[0.04,0.07)\|ALL | 2214 | 19 | 2026-12-03..2026-12-23 | 0.0516 | 3.43% | -44.25% | [-0.5608, -0.3148] | [-0.5525, -0.2935] | OK |
| A_unconditional / F3 / F3\|[0.07,0.10]\|NBA\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.07,0.10]\|NBA\|prop | 1944 | 16 | 2026-12-03..2026-12-23 | 0.0859 | 8.23% | -14.19% | [-0.2669, 0.0005] | [-0.2731, -0.0106] | OK |
| A_unconditional / F3 / F3\|[0.07,0.10]\|NCAAB\|game | 2395 | 19 | 2026-12-03..2026-12-23 | 0.0851 | 7.72% | -18.82% | [-0.3130, -0.0589] | [-0.3131, -0.0505] | OK |
| A_unconditional / F3 / F3\|[0.07,0.10]\|NCAAB\|prop | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.07,0.10]\|NHL\|game | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| A_unconditional / F3 / F3\|[0.07,0.10]\|NHL\|prop | 399 | 14 | 2026-12-03..2026-12-21 | 0.0866 | 8.52% | -11.83% | [-0.4197, 0.2023] | [-0.4046, 0.1549] | OK |
| A_unconditional / F3 / F3\|[0.07,0.10]\|ALL | 4738 | 19 | 2026-12-03..2026-12-23 | 0.0856 | 8.00% | -16.32% | [-0.2555, -0.0714] | [-0.2193, -0.1013] | OK |
| B_training_feature_fragility / F1 / F1\|training_q75_feature_OR\|[0.02,0.04) | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F1 / F1\|training_q75_feature_OR\|[0.04,0.07) | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F1 / F1\|training_q75_feature_OR\|[0.07,0.10] | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F1 / F1\|training_q75_feature_OR\|ALL | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F2 / F2\|training_q75_feature_OR\|[0.02,0.04) | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F2 / F2\|training_q75_feature_OR\|[0.04,0.07) | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F2 / F2\|training_q75_feature_OR\|[0.07,0.10] | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_feature_fragility / F2 / F2\|training_q75_feature_OR\|ALL | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_score / F3 / F3\|training_q75_bust_score\|[0.02,0.04) | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_score / F3 / F3\|training_q75_bust_score\|[0.04,0.07) | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_score / F3 / F3\|training_q75_bust_score\|[0.07,0.10] | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_score / F3 / F3\|training_q75_bust_score\|NBA | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_score / F3 / F3\|training_q75_bust_score\|NCAAB | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |
| B_training_score / F3 / F3\|training_q75_bust_score\|NHL | 0 | 0 | –..– | – | – | – | – | – | NON-EVIDENCE |

Full tested multiplicity grid: **80** cells; BH and Holm adjusted the conservative max of game/date one-sided cluster p-values, with empty cells retained in the family size.

## Arm B: strictly training-fold fragile-favorite bust score

Logistic bust score is fit only on prior-fold real-vig favorite rows in `(0.90,0.98]`, using logit ask, logit real-vig fair, logit favorite model probability, model–fair gap, and ask–fair gap. The cutoff is the training-score 75th percentile. A separate historical underdog ROI filter ORs training-fold q75 `f_sd`, `f_abs_spread`, `|f_alt_line|`, and `|alt_dist|`; it does not invent an opposite-side historical quote. The favorite-label score is tested OOS on later-season favorite bust rates, but historical opposite ROI is not estimable. F3 scores the favorite from prior real-vig seasons, then prices only real opposite asks. Road-favorite status and matched spread/total volatility/alt-line covariates are not reliably mapped into the settled F3 quote universe and are not imputed.

- F3 prior-fold model: OK; training rows 1794; q75 score 0.0846; eligible opposite candidates 7173; fragile candidates 0.
- XRES-033 noise-floor gate is applied as `EV_variant - EV_control > 2*Delta_control` using the stored per-sport thresholds; pass/fail and paired date/game CIs are in JSON.

## Arm C: fill-conditional maker simulation

Used exactly `maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet`. Strict fill test is future minimum opposite-side ask `<= L`; bid+1¢ is passivity-capped by the reusable simulator. Shadow coverage: 10 dates, 9989 rows; all maker cells are **TOO SHORT** when below 14 days.

| Policy | n | fills | dates | fill rate | y(fill) | y(all) | fill−all | maker ROI(fill) | game CI | date CI | flag |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| opp_bid | 879 | 47 | 10 | 5.35% | 6.38% | 6.26% | 0.13% | -18.03% | [-1.0000, 0.7859] | [-1.0000, 0.3443] | TOO SHORT |
| opp_bid_plus_1c | 879 | 168 | 10 | 19.11% | 5.95% | 6.26% | -0.30% | -25.48% | [-0.6947, 0.1860] | [-0.6583, 0.1158] | TOO SHORT |

## Arm D: combo / rollover stress

Same-game two- and three-leg joint hit rates are descriptive only. Products of individual asks are not RFQ combo quotes; selected combo asks were not observed. H29 reference cut strata and counts are retained in JSON; their historical cuts are stress inputs, not evidence that these exact combos clear. Two-stage same-night singles are simulated only under the explicit proxy that a >=4-hour scheduled-tip gap permits settlement before stage two; this timing is not verified. Cross-day singles roll actual prior-date settlements into the next available date.

- H29 strata in this audit: {"<25x":{"n":12,"n_waves":8,"cut_median":1.0854387746785377,"cut_ci95":[1.0276006182198216,1.178777369890392]},"25-100x":{"n":16,"n_waves":8,"cut_median":1.4737901669551674,"cut_ci95":[1.2380218079384506,1.5919253446522021]},"100-300x":{"n":18,"n_waves":14,"cut_median":1.4244485643762412,"cut_ci95":[1.2256158448544485,1.7140865560138945]},"300-1000x":{"n":28,"n_waves":19,"cut_median":1.7064380490374953,"cut_ci95":[1.3976507373301212,2.001244483672074]},">=1000x":{"n":36,"n_waves":19,"cut_median":4.04552692978576,"cut_ci95":[2.2421624860574187,5.494775391951855]}}.
- Same-game pair/triple diagnostics: {"2":{"n":841,"n_combos":841,"n_days":19,"date_min":"2026-12-03","date_max":"2026-12-23","train_seasons":["2023-24","2024-25","2025-26"],"test_seasons":["2026-27"],"joint_hit_rate":0.008323424494649227,"median_product_ask":0.0081,"median_nominal_multiple":123.4567901234568,"median_h29_stressed_multiple":86.66988279602633,"h29_cut_bins":{"100-300x":633,"25-100x":205,"300-1000x":3},"n_nominal_multiple_below_25":0,"n_nominal_multiple_25_plus":841,"status":"DESCRIPTIVE ONLY; product of individual asks is not an executable combo quote; realized joint outcomes do not establish quote-time combo fill"},"3":{"n":804,"n_combos":804,"n_days":18,"date_min":"2026-12-03","date_max":"2026-12-23","train_seasons":["2023-24","2024-25","2025-26"],"test_seasons":["2026-27"],"joint_hit_rate":0.0,"median_product_ask":0.0007000000000000002,"median_nominal_multiple":1428.5714285714282,"median_h29_stressed_multiple":392.35966410576987,"h29_cut_bins":{">=1000x":725,"300-1000x":79},"n_nominal_multiple_below_25":0,"n_nominal_multiple_25_plus":804,"status":"DESCRIPTIVE ONLY; product of individual asks is not an executable combo quote; realized joint outcomes do not establish quote-time combo fill"}}.

## Discrete $1 barbell portfolio

Each date takes at most one top-score q75-fragile fade (control: lowest-ask unfiltered 2¢–10¢ opposite candidate). It buys integer contracts with spend `<= min($1, 10% of current wealth)`; unused cash remains in the portfolio. Results use paired circular date blocks (length 3, B=2,000) and compare cash and the unconditioned core.

| Sleeve | B0 | mean log wealth vs cash | 95% CI log wealth | Δ log wealth vs unconditioned core (95% CI) | P(ruin) | P(2x) | P(10x) | mean maxDD | maxDD 95% CI |
|---|---:|---:|---|---|---:|---:|---:|---:|---|
| fragile | $10 | 0.0000 | [0.0000, 0.0000] | 0.4771 [-1.8135, 1.9105] | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| fragile | $25 | 0.0000 | [0.0000, 0.0000] | 0.1501 [-1.1756, 1.3318] | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| fragile | $50 | 0.0000 | [0.0000, 0.0000] | -0.0233 [-0.7514, 0.4780] | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| fragile | $100 | 0.0000 | [0.0000, 0.0000] | -0.0324 [-0.4447, 0.2107] | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| unconditioned | $10 | -0.4771 | [-1.9105, 1.8135] | –  | 0.00% | 24.75% | 0.20% | 67.20% | [0.2158, 0.8520] |
| unconditioned | $25 | -0.1501 | [-1.3318, 1.1756] | –  | 0.00% | 25.95% | 0.00% | 49.48% | [0.1385, 0.7360] |
| unconditioned | $50 | 0.0233 | [-0.4780, 0.7514] | –  | 0.00% | 5.95% | 0.00% | 26.42% | [0.0899, 0.3800] |
| unconditioned | $100 | 0.0324 | [-0.2107, 0.4447] | –  | 0.00% | 0.20% | 0.00% | 13.74% | [0.0545, 0.1900] |
| cash | <redacted> | 0.0000 | [0.0000, 0.0000] | –  | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| cash | <redacted> | 0.0000 | [0.0000, 0.0000] | –  | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| cash | <redacted> | 0.0000 | [0.0000, 0.0000] | –  | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |
| cash | <redacted> | 0.0000 | [0.0000, 0.0000] | –  | 0.00% | 0.00% | 0.00% | 0.00% | [0.0000, 0.0000] |

## Frozen evaluator / verdict

Frozen evaluator status: **OK** (no log append). JSON includes the canonical one-contract metrics.

**Verdict: NO DEPLOYABLE EDGE; opposite-side ask/fee drag and sparse maker evidence do not justify a longshot sleeve. Confidence: high that the executable spread plus 1c taker floor must be paid; moderate on observed F3 net-negativity where sample/season is limited; low/unknown on maker and combos.** The opposite ask is materially above the synthetic complement and the exact 1c fee is a 10%-50% tax on 2c-10c asks. F3 direct outcome tables and training-only break-even frontiers are reported; maker fill sample is short, H29 cuts are not target-specific executable quotes, and the strict XRES-033 gate is applied rather than inferred from the favorite bust excess.

### Validation record

- Real asks only for F3; real-vig `consensus_main` / `book_contract` / `book_game_contract` only for historical ROI; synthetic `translated_main_fair` used rows = 0.
- F3 ET dates derive from `game_start_utc` converted to `America/New_York` before joins. Full quote-time-log and results coverage are recorded in JSON.
- Exact taker fees: `ceil(0.07*p*(1-p)*100)/100`; exact maker simulation rate: 0.0175 with cent ceiling.
- All tested arms include n, ET date range, n_days, and train/test seasons; `<14` dates are labeled `TOO SHORT`.
- Confidence intervals cluster by game and date. BH and Holm use the complete tested grid; XRES-033 noise floor is reported explicitly.
- No SQLite, box-score JSON, live API, orders, recorders, daemon or secret was accessed. Temporary evaluator CSV/JSON were removed.
