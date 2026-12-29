# FBQ-703: Scalar-Void DNP Fair-Price Tax & Pre-Tip Scratch-Risk Pricing Wedge (NBA & NHL)

**Generated:** 2026-12-26T06:57:28.945488-08:00  
**Verdict:** `NO EDGE / DIAGNOSTIC ONLY`  
**Scope:** Point-in-time pre-tip forward-tracker snapshots, real Kalshi asks, taker only. No live orders, no database writes, no maker claims.

## Executive summary

- Settled player-prop legs: **16,866** across **208** games and **18** ET slates. Scalar-void legs: **389** (2.31%), in **52** games. Void PnL: **-4.11pp/void** with exact ceil fee (total **-15.9900**), which reconciles with the forward report's logged-fee total **-13.9493**.
- Scalar settlement is close to the model's fair probability: across all 389 void legs, `sv_side - cal_p` = **-2.23pp**, and on targeted high-ask YES voids it is **+0.24pp**. The gross void loss is mostly fee and ask-vs-fair spread, not an asymmetric YES scalar tax.
- Walk-forward DNP-risk model (14-slate warm-up, expanding OOS): OOS AUC **0.632**, Brier **0.0136**. No scalar-tax veto or haircut rule improves OOS targeted-YES EV by >= +0.50pp with a game-clustered 95% CI > 0.
- GTD/B2B NO-leg wedge: no OOS strategy has a game-clustered 95% CI above 0 after exact ceil fee. Best raw GTD/B2B NO OOS EV is **-0.77pp** (95% CI [-5.260257014882925, 3.6988877265011295]).
- **Gate result:** scalar-tax clause = `False`; NO-leg wedge clause = `False`. Final: **NO EDGE / DIAGNOSTIC ONLY**.

## Data, split and validation guardrails

- **Sources (read-only):** `research/forward_tracker/log.jsonl`, `results.jsonl`, `results_scalar_sv.jsonl`, `seed_2026-12-02.jsonl`, `report_2026-12-26.json`; NBA box scores from `research/freebuff_runs/fbq491_work/box_all.pkl`; NHL box scores under `data/raw/nhl_box/`; NBA scoreboard JSONs under `data/raw/nba_v2/scoreboard/`; spread fallback `research/freebuff_runs/fbq024_dec_legs.parquet`. No SQLite database was opened.
- **Excluded seed:** `seed_2026-12-02.jsonl` legs excluded (146 seed legs; 0 seed rows in panel). Log rows with settled props: 17953; pending results excluded: 1087.
- **ET slate-date joins (CoS-064 Guardrail 2):** every `tip` timestamp is converted to `America/New_York` ET before deriving `slate_date`; no raw UTC `[:10]` slicing is used. Box-score `date_et` and NHL `startTimeUTC` are converted to ET; prior-minute features only use dates strictly before the ET slate date. Full multi-date coverage: **18 ET slates** (2026-12-03 to 2026-12-25), **16,866 settled prop legs**; voids occur on 17 slates and 52 games.
- **Walk-forward split:** warm-up slates = 14 (2026-12-03 to 2026-12-18); strictly OOS slates = 4 (2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25).
- **CoS-064 Guardrail 1 (no synthetic asks):** all ROI/EV uses the real logged Kalshi `ask` / `bid` from `log.jsonl` and model `cal_p`; `translated_main_fair` (fair == ask, zero-vig synthetic rows) is never read or used. No claim is made from synthetic-ask rows.
- **CoS-064 Guardrail 3 (maker claims):** no maker-ROI or maker-fill claim is made. Every PnL uses taker execution at the logged ask, so the FBQ-400 `maker_fill_simulator.py` adverse-selection simulation is not applicable here.
- **Spread coverage:** NBA spread_abs non-null = 0.972; missing NBA rows = 405 (all on 2026-12-17); NHL has no spread source, so `blowout10` is false for NHL.

## Scalar-void anatomy

### Overall, by sport and side

| Group | Legs | Games | Voids | Void rate | EV/contract (ceil) | Void PnL/void | Void PnL total | Void sv-ask | Void sv-cal_p |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 16866 | 208 | 389 | 2.31% | -2.48pp | -4.11pp | -15.9900 | -2.71pp | -2.23pp |
| nba | 14704 | 109 | 363 | 2.47% | -2.53pp | -4.01pp | -14.5500 | -2.61pp | -2.06pp |
| nhl | 2162 | 99 | 26 | 1.20% | -2.13pp | -5.54pp | -1.4400 | -4.12pp | -4.57pp |
| no | 11585 | 208 | 249 | 2.15% | -2.50pp | -5.21pp | -12.9800 | -3.81pp | -3.60pp |
| yes | 5281 | 144 | 140 | 2.65% | -2.43pp | -2.15pp | -3.0100 | -0.76pp | +0.20pp |

### Void count by price band and side

| Side | Ask band | Legs | Games | Voids | Void rate | EV/contract | Void PnL/void | Void PnL total | Void sv-ask | Void sv-cal_p |
|---|---|---|---|---|---|---|---|---|---|---|
| no | (0.0, 0.5] | 28 | 23 | 0 | 0.00% | +10.71pp | n/a | n/a | n/a | n/a |
| no | (0.5, 0.6] | 155 | 87 | 2 | 1.29% | +0.88pp | -5.50pp | -0.1100 | -3.50pp | -5.89pp |
| no | (0.6, 0.7] | 767 | 189 | 11 | 1.43% | -4.54pp | -4.82pp | -0.5300 | -2.82pp | -3.90pp |
| no | (0.7, 0.75] | 1486 | 201 | 30 | 2.02% | -2.24pp | -5.67pp | -1.7000 | -3.67pp | -3.43pp |
| no | (0.75, 0.8] | 1443 | 197 | 39 | 2.70% | -2.57pp | -8.00pp | -3.1200 | -6.00pp | -5.70pp |
| no | (0.8, 0.85] | 1913 | 208 | 42 | 2.20% | -2.77pp | -4.86pp | -2.0400 | -3.43pp | -3.30pp |
| no | (0.85, 0.9] | 2415 | 208 | 56 | 2.32% | -1.44pp | -4.43pp | -2.4800 | -3.43pp | -3.07pp |
| no | (0.9, 0.95] | 2332 | 207 | 47 | 2.02% | -2.05pp | -4.28pp | -2.0100 | -3.28pp | -3.03pp |
| no | (0.95, 1.0] | 1046 | 148 | 22 | 2.10% | -5.13pp | -4.50pp | -0.9900 | -3.50pp | -2.84pp |
| yes | (0.0, 0.5] | 2 | 2 | 0 | 0.00% | -1.00pp | n/a | n/a | n/a | n/a |
| yes | (0.5, 0.6] | 23 | 20 | 0 | 0.00% | -3.17pp | n/a | n/a | n/a | n/a |
| yes | (0.6, 0.7] | 222 | 91 | 3 | 1.35% | -0.05pp | -2.00pp | -0.0600 | -0.00pp | -0.97pp |
| yes | (0.7, 0.75] | 1032 | 129 | 19 | 1.84% | -3.60pp | -2.53pp | -0.4800 | -0.53pp | +0.37pp |
| yes | (0.75, 0.8] | 949 | 123 | 21 | 2.21% | -1.91pp | +0.57pp | 0.1200 | +2.57pp | +2.89pp |
| yes | (0.8, 0.85] | 1003 | 111 | 28 | 2.79% | -3.17pp | -1.43pp | -0.4000 | -0.04pp | +0.67pp |
| yes | (0.85, 0.9] | 1076 | 110 | 26 | 2.42% | -0.40pp | -0.46pp | -0.1200 | +0.54pp | +1.57pp |
| yes | (0.9, 0.95] | 810 | 109 | 30 | 3.70% | -2.13pp | -5.93pp | -1.7800 | -4.93pp | -3.18pp |
| yes | (0.95, 1.0] | 164 | 84 | 13 | 7.93% | -11.35pp | -2.23pp | -0.2900 | -1.23pp | -0.03pp |

### Void anatomy by injury tag, B2B, rotation-minute risk, blowout and elevated composite

| Factor | Level | Legs | Games | Voids | Void rate | EV/contract | Void PnL/void | Void sv-cal_p |
|---|---|---|---|---|---|---|---|---|
| Injury | Day-To-Day | 444 | 45 | 185 | 41.67% | -1.92pp | -4.72pp | -2.70pp |
| Injury | Not listed | 14163 | 109 | 154 | 1.09% | -2.53pp | -3.04pp | -1.19pp |
| Injury | Questionable | 97 | 11 | 24 | 24.74% | -5.95pp | -4.75pp | -2.68pp |
| Injury | Unlisted/NHL | 2162 | 99 | 26 | 1.20% | -2.13pp | -5.54pp | -4.57pp |
| B2B | False | 15351 | 204 | 358 | 2.33% | -2.57pp | -4.16pp | -2.25pp |
| B2B | True | 1515 | 40 | 31 | 2.05% | -1.59pp | -3.58pp | -1.94pp |
| Rotmin risk | False | 12156 | 208 | 299 | 2.46% | -2.14pp | -4.29pp | -2.39pp |
| Rotmin risk | True | 4710 | 181 | 90 | 1.91% | -3.36pp | -3.50pp | -1.70pp |
| Blowout >=10 | False | 14622 | 191 | 327 | 2.24% | -2.54pp | -4.15pp | -2.28pp |
| Blowout >=10 | True | 2244 | 17 | 62 | 2.76% | -2.07pp | -3.89pp | -1.95pp |
| Elevated composite | False | 9418 | 188 | 119 | 1.26% | -2.32pp | -3.84pp | -2.07pp |
| Elevated composite | True | 7448 | 186 | 270 | 3.63% | -2.68pp | -4.23pp | -2.30pp |

Notes: `injury` is only present for NBA rows (NHL is unlisted). `rotmin_risk` = projected/prior minutes below 24 for NBA or prior mean <24 / CV >=0.35; for NHL prior TOI <14 / CV >=0.35. `blowout10` uses NBA pre-game spread >=10 (missing 2026-12-17; NHL has no spread source). `elevated` = any of injury listed, B2B, rotmin_risk, blowout10.

### Scalar settlement: fair-value diagnostic

| Slice | Voids | Void PnL/void | Void sv_side | Void sv-ask | Void sv-cal_p | Void PnL total (ceil) | Void PnL total (logged fee) |
|---|---|---|---|---|---|---|---|
| All props | 389 | -4.11pp | 0.8179 | -2.71pp | -2.23pp | -15.9900 | -13.9493 |
| YES voids | 140 | -2.15pp | 0.8418 | -0.76pp | +0.20pp | -3.0100 | -2.2674 |
| NO voids | 249 | -5.21pp | 0.8045 | -3.81pp | -3.60pp | -12.9800 | -11.6819 |
| Targeted YES 75-95c | 111 | -2.14pp | 0.8465 | -0.79pp | +0.24pp | -2.3700 | -1.8242 |

Reconciliation: the forward report's `void_pnl_total` = -13.9493 (-0.0359/leg) uses the logged fee column; the exact Kalshi ceil-fee formula gives -15.9900 (-4.11c/void). Both show the same anatomy: NO voids carry the larger scalar drag (NO side settles below its model fair value), while high-ask YES voids settle essentially at fair.

### Targeted YES high-ask (75-95c) anatomy

| Slice | Legs | Games | Voids | Void rate | EV/contract | Void PnL/void |
|---|---|---|---|---|---|---|
| All targeted YES 75-95c | 4031 | 129 | 111 | 2.75% | -1.85pp | -2.14pp |
| Targeted YES elevated | 1782 | 110 | 81 | 4.55% | -2.47pp | -2.89pp |
| Targeted YES non-elevated | 2249 | 110 | 30 | 1.33% | -1.37pp | -0.10pp |
| Targeted YES injury listed | 169 | 44 | 67 | 39.64% | -0.09pp | -3.84pp |
| Targeted YES B2B | 378 | 20 | 7 | 1.85% | -3.84pp | -0.57pp |
| Targeted YES rotmin | 1019 | 108 | 24 | 2.36% | -4.15pp | -2.58pp |
| Targeted YES blowout>=10 | 604 | 17 | 22 | 3.64% | -2.92pp | -2.23pp |
| Targeted YES NBA | 4007 | 109 | 110 | 2.75% | -1.91pp | -2.16pp |
| Targeted YES NHL | 24 | 20 | 1 | 4.17% | +7.04pp | +1.00pp |
| Targeted YES warm | 2841 | 96 | 89 | 3.13% | -1.19pp | -2.07pp |
| Targeted YES OOS | 1190 | 33 | 22 | 1.85% | -3.42pp | -2.41pp |
| Targeted YES injury=Day-To-Day | 143 | 39 | 59 | 41.26% | +0.71pp | -3.53pp |
| Targeted YES injury=Not listed | 3838 | 109 | 43 | 1.12% | -1.99pp | +0.44pp |
| Targeted YES injury=Questionable | 26 | 9 | 8 | 30.77% | -4.50pp | -6.12pp |
| Targeted YES injury=Unlisted/NHL | 24 | 20 | 1 | 4.17% | +7.04pp | +1.00pp |

## Walk-forward DNP-risk model and scalar-tax veto/haircut

- Model: logistic regression on player-game DNP label (`any void leg for player-game`) with pre-tip features: `inj_dtd, inj_q, inj_not_listed, b2b, rotmin, blowout, nhl, prior_min_cv, prior_min_mean, prior_dnp_rate, prior_starter_rate, prior_min_pct_lt20, spread_abs, proj_min, prior_l10_n`.
- Warm train player-games: 2797 (49 DNP). Warm in-sample AUC 0.746, Brier 0.0153. Expanding OOS player-games: 528 (8 DNP), OOS AUC 0.632, Brier 0.0136.
- Warm scalar-tax calibration on targeted YES voids: incremental `cal_p - sv_side` tax = **-0.36pp** (negative means scalar settled above model fair), gross void loss `ask + fee - sv_side` = **+2.07pp**.
- Warm-best veto threshold selected from warm training target (kept >=90% volume): `0.2` (None = no warm improvement, keep all).

### All targeted YES high-ask legs, OOS

Baseline: n=1190, games=33, voids=22 (1.85%), EV/contract=-3.42pp, 95% CI [-6.185190934631283, -0.9234542620233588].

| Rule | Kept n | Games | Voids | Kept EV | Delta EV | Delta 95% CI | Volume sacrificed | Pos-EV legs kept | Void $ drag removed (capped) |
|---|---|---|---|---|---|---|---|---|---|
| veto_elevated | 521 | 26 | 6 | -4.68pp | -1.26pp | [-4.113795470425659, 1.5196298775782753] | 56.2% | 1/3 | 100.0% |
| veto_p_dnp_ge_0.10 | 1154 | 33 | 15 | -3.50pp | -0.07pp | [-0.37052168859645485, 0.2913359754672133] | 3.0% | 3/3 | 32.1% |
| veto_p_dnp_ge_0.05 | 1147 | 33 | 10 | -3.42pp | +0.00pp | [-0.3306680150148425, 0.37427020451126514] | 3.6% | 3/3 | 100.0% |
| veto_top_decile_p90_train | 894 | 33 | 10 | -3.67pp | -0.25pp | [-1.4847608611047207, 1.1340169099129576] | 24.9% | 2/3 | 100.0% |
| veto_warm_best_threshold | 1154 | 33 | 15 | -3.50pp | -0.07pp | [-0.37052168859645485, 0.2913359754672133] | 3.0% | 3/3 | 32.1% |
| haircut_incremental_tax_edge>0 | 3 | 3 | 0 | -18.33pp | -14.91pp | [-82.58887518274854, 20.274750545948873] | 99.7% | 3/3 | n/a |
| haircut_gross_void_tax_edge>0 | 3 | 3 | 0 | -18.33pp | -14.91pp | [-82.58887518274854, 20.274750545948873] | 99.7% | 3/3 | n/a |

### Targeted YES high-ask on elevated-DNP-risk legs, OOS

Baseline: n=669, games=33, voids=16 (2.39%), EV/contract=-2.44pp, 95% CI [-5.656369728352908, 0.46353624313969144].

| Rule | Kept n | Games | Voids | Kept EV | Delta EV | Delta 95% CI | Volume sacrificed | Pos-EV legs kept | Void $ drag removed (capped) |
|---|---|---|---|---|---|---|---|---|---|
| veto_b2b | 361 | 30 | 9 | -0.83pp | +1.61pp | [-1.7429110097582696, 5.764002899783253] | 46.0% | 1/2 | 6.0% |
| veto_rotmin | 345 | 22 | 7 | -0.68pp | +1.77pp | [-0.5048964708193926, 3.9051365036489325] | 48.4% | 1/2 | 74.6% |
| veto_blowout10 | 442 | 27 | 11 | -0.85pp | +1.60pp | [-0.5447121862979969, 4.679160447246357] | 33.9% | 2/2 | 79.1% |
| veto_injury_listed | 623 | 33 | 1 | -2.71pp | -0.27pp | [-0.7997375299252042, 0.20774168010384958] | 6.9% | 2/2 | 100.0% |
| veto_p_dnp_ge_0.10 | 634 | 33 | 9 | -2.65pp | -0.21pp | [-0.6785468390350103, 0.22039021753039234] | 5.2% | 2/2 | 25.4% |
| veto_p_dnp_ge_0.05 | 627 | 33 | 4 | -2.51pp | -0.06pp | [-0.6054794451232686, 0.4266783805233652] | 6.3% | 2/2 | 100.0% |
| veto_top_decile_p90_train | 390 | 31 | 4 | -2.39pp | +0.05pp | [-2.161412151373367, 2.359542220377905] | 41.7% | 1/2 | 100.0% |
| veto_warm_best_threshold | 634 | 33 | 9 | -2.65pp | -0.21pp | [-0.6785468390350103, 0.22039021753039234] | 5.2% | 2/2 | 25.4% |
| haircut_incremental_tax_edge>0 | 2 | 2 | 0 | +15.00pp | +17.44pp | [14.48114894213255, 20.727701189848194] | 99.7% | 2/2 | n/a |
| haircut_gross_void_tax_edge>0 | 2 | 2 | 0 | +15.00pp | +17.44pp | [14.48114894213255, 20.727701189848194] | 99.7% | 2/2 | n/a |

### Gate evaluation (strictly OOS, non-seed)

- Scalar-tax clause pass = **False**. Details: no OOS targeted-YES rule achieves delta >= +0.50pp with game-clustered 95% CI > 0 across >=15 games, or >=50% void-dollar-drag elimination with <10% positive-EV volume sacrificed and CI > 0.
  - Near-miss (not a pass): `haircut_incremental_tax_edge>0` in `targeted_yes_elevated_oos` has delta +17.44pp, CI [14.48114894213255, 20.727701189848194], but only 2 kept legs over 2 game(s) (volume sacrificed 99.7%); it does not meet the >=15-game coverage requirement and is not a viable strategy.
  - Near-miss (not a pass): `haircut_gross_void_tax_edge>0` in `targeted_yes_elevated_oos` has delta +17.44pp, CI [14.48114894213255, 20.727701189848194], but only 2 kept legs over 2 game(s) (volume sacrificed 99.7%); it does not meet the >=15-game coverage requirement and is not a viable strategy.
- NO-leg wedge clause pass = **False**. Details: no OOS GTD/B2B NO strategy has a game-clustered 95% CI > 0 after exact ceil fee.
- **Verdict: `NO EDGE / DIAGNOSTIC ONLY`**.

## GTD/B2B NO-leg pricing wedge

Taker NO at logged Kalshi ask, after exact ceil fee `ceil(0.07*p*(1-p)*100)/100`. Model-edge gating uses `cal_p - ask - fee_c > 0` (real Kalshi ask; no synthetic fair).

| OOS strategy | Legs | Games | Voids | Void rate | EV/contract (ceil) | 95% CI | CI low > 0 | Total PnL |
|---|---|---|---|---|---|---|---|---|
| NO_injury_listed_GTD | 102 | 15 | 36 | 35.29% | -0.94pp | [-6.028357065609227, 4.255900086132646] | False | -0.96 |
| NO_b2b | 674 | 16 | 17 | 2.52% | -1.03pp | [-5.986199693264133, 3.6686792955904606] | False | -6.94 |
| NO_injury_or_b2b | 735 | 24 | 37 | 5.03% | -0.77pp | [-5.260257014882925, 3.6988877265011295] | False | -5.69 |
| NO_minutes_capped_rotmin | 1019 | 36 | 21 | 2.06% | -2.83pp | [-6.593175233463537, 0.5333419874879716] | False | -28.87 |
| NO_elevated_risk | 1718 | 37 | 40 | 2.33% | -2.22pp | [-4.983344028970273, 0.36430147785511824] | False | -38.11 |
| NO_injury_or_b2b_model_edge>0 | 41 | 7 | 0 | 0.00% | +7.32pp | [-17.853658536585364, 37.50000000000001] | False | 3.00 |
| NO_elevated_model_edge>0 | 73 | 22 | 0 | 0.00% | +5.95pp | [-11.000882352941177, 24.01342372881356] | False | 4.34 |
| NO_b2b_model_edge>0 | 41 | 7 | 0 | 0.00% | +7.32pp | [-17.853658536585364, 37.50000000000001] | False | 3.00 |
| NO_injury_or_b2b_high_ask | 508 | 23 | 26 | 5.12% | -1.32pp | [-5.856321672651451, 2.797926731078906] | False | -6.72 |

The gate requires a game-clustered 95% CI > 0. No OOS strategy meets it. The model-edge-gated GTD/B2B NO subset is only 41 legs over 7 games (wide CI), and the raw GTD/B2B NO cohort is negative.

## Limitations and interpretation

- Only 389 scalar-void props across 52 games and 17 slates are available; the strictly OOS targeted-YES sample has 22 voids over 33 games. Game-cluster CIs are correspondingly wide.
- Only 4 OOS slates follow the mandatory 14-slate warm-up; this is short for a promotion decision.
- NBA spread is missing for 2026-12-17 (405 rows), so blowout10 is false there; NHL has no spread source and no injury tag source, so its elevated flag relies on B2B and prior-TOI risk only.
- Scalar settlement values track model fair probabilities closely on YES (sv_side - cal_p +0.20pp overall) and sit below model fair on NO (-3.60pp). Thus the reported gross -13.95 logged-fee void loss is mostly fee/spread drag, not an asymmetric YES scalar tax. The diagnostic cannot rule out a scalar-settlement bias beyond this sample.
- All EV is taker at the logged Kalshi ask. No maker fills, queue position, or adverse-selection adjustment is claimed; the FBQ-400 maker simulator is not used because no maker-ROI claim is made.
- No consensus_main column was used; real logged Kalshi asks and model cal_p are the only price inputs. The synthetic translated_main_fair field was never read.
- Player-game DNP model is trained on log-prop player-games only; players without logged props are not in the training set.

## Artifacts

- Script: `research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.py`
- Machine-readable metrics: `research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.json`
- Report: `research/freebuff_runs/fbq703_scalar_void_dnp_fair_price_tax_wedge.md`
