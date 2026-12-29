# CoS-060: Shadow audit of FBQ-342 (continuous hierarchical EB shrinkage of the ask-absorption beta haircut)

Date: Wed Dec 23, 2026 (PT). Source: commit `9515b9cee` (`research/freebuff_runs/fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.{py,json,md}`).
Scope: paper only, 0 live wiring. No SQLite opened. Forward tracker JSONL read only. SEED=20261223, B=2000 game- and date-clustered bootstrap. Taker fee = exact ceil(7*ask*(1-ask))/100, with the continuous 0.07*ask*(1-ask) fee shown alongside.
Reproduce: `nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 python3 audit_fbq342.py`

## Verdict: DEFENSIVE_CAL_ONLY at best, and only on NBA. DO NOT WIRE. Confidence: High that there is no real-ask ROI edge; Moderate that the NBA calibration gain is real.

Counterarguments first:
- On NBA, the EB haircut at lambda=1 (which is also the F3 beta-calibrator lambda and the F2 temperature lambda) lowers Brier and log-loss on real Dec 3-22 asks. The drop is small but its CI excludes 0 and it passes BH. Raw model_p: dBrier -0.000138, game CI [-0.000197, -0.000084]. Live cal_p (fair=mid): dBrier -0.000118, game CI [-0.000197, -0.000049]. Both have BH q 0.0037.
- That gain does not survive Holm (min Holm p 0.180). It is about 4% of the gap between raw model_p and the Kalshi mid on NBA (+0.00337 Brier). ECE on NBA raw model_p gets worse (0.0216 -> 0.0224).
- No ROI improves in any meaningful way. Across every slice, predictor and fee, no EB variant has a positive taker ROI whose game-clustered CI lower bound is above 0, except one cell with n=6 (NBA threes, live cal_p, ceil fee, +43.5%). That cell is noise.

Why "as specified" it does nothing:
- FBQ-342's own Dec-2026 zero-refit (F3) lambda for the temperature calibrator is **0.0** for NBA, NHL and POOLED. For the beta calibrator it is NBA 1.0, NHL 0.0, POOLED 0.0. So the version FBQ-342 would actually deploy on Dec 2026 with temperature is the identity. With the beta calibrator it touches NBA only.

## 1. Forensic code audit of FBQ-342

| Check | Finding | Severity |
|---|---|---|
| Depends on M2? | Yes, for everything that was gated. `eval_combo` takes `p_model = res["p"]["m2_monotonic_lgbm"][calibrator]`, and lambda is tuned on M2 predictions. The beta_EB maps themselves are M2-independent: they are built from the FBQ-220 rolling prior vs fair/ask. So the haircut formula can be applied to raw model_p or live cal_p, which is what this shadow does. But FBQ-342 never tested it that way. | High |
| ask == fair proxies | Historical NBA `translated_main_fair` rows have ask == fair on 100% of rows (631,421 of 779,307 NBA rows, 81.0%). NBA `consensus_main` has a mean ask-fair gap of +3.4c. NFL/NHL `book_contract` rows have ask > fair on 100% of rows (about +3.3c). The forward F3 parquet (`kalshi_ask`) has ask == fair on 99.31% of NBA Dec rows, 90.0% of NHL Dec rows and 100% of NCAAB rows. So the "historical" ask mode is mostly a proxy, and F3 "historical" asks are effectively fair. | High |
| X_fwd / indexing bug | Not present. FBQ-342 passes `Xte_fwd=X_fwd` into `run_group_fold` for F3 and uses `Xte = Xte_fwd[idx_te]`. | None |
| Lookahead in EB / lambda | None found. Maps use train-fold dates only. Lambda is tuned on the chronological cal split (last 15% of train dates), with beta_EB_val fit on fit+val dates. The F3 maps reproduce exactly from all historical rows (max date 2026-04-16): max abs diff 0.0 on 31/10/41 cells. | None |
| Cell banding mismatch in F3 | Historical cells are banded by the rolling prior `p_prior`. Forward F3 cells are banded by `f_p_model`. The band edges therefore differ between training and forward rows. | Moderate |
| Negative beta = "haircut" raises p | All 10 NHL F3 cells have beta_EB < 0 (-0.073 to -0.025), and so do all 8 NFL cells (-0.088 to -0.026). 2 of 31 NBA cells are negative. With negative beta, `p_adj = p - lambda*beta*max(0, p-fair)` **increases** p. On NFL this pushes probabilities up, which adds bets: NFL F1 temperature historical goes from n=1902 to n=1993, and ROI falls from +15.02% to +14.09%. | High |
| "DEPLOYABLE FIX" gate | The gate checks only Brier/LL improvement and ignores ROI. The two deployable cells are NFL/temperature/historical and NFL/temperature/stress, which are the same score test counted twice. The effect is tiny: F1 dBrier -1.94e-05, F2 -8.17e-06. Holm p = 1.0 for all of them. On ROI, NFL F1 haircut is worse than raw (-0.94 pp historical, -0.55 pp stress). There are 0 graded NFL rows in the Dec 3-22 forward tracker, so the deployable cell cannot be checked on real asks. | High |
| Multiplicity | 1056 tests. All 88 historical score_delta tests are identical to their 88 stress counterparts, because the score does not depend on ask_mode. Date and gid clusters are also near-duplicates. BH q<=0.05: 195. Holm<=0.05: **0** (min Holm p 0.875). The gates use BH only. | Moderate |
| bias_EB | Computed and stored but never used in the haircut. Cosmetic only. | Low |
| Lambda instability | NBA temperature lambda is 0.5 (F1), 1.0 (F2) and 0.0 (F3). NBA beta lambda is 1.0, 0.0, 1.0. POOLED beta is 1.0, 0.0, 0.0. The tuned strength is not stable across folds. | Moderate |

## 2. Clean zero-refit real-Kalshi-ask shadow (Dec 3-22, 2026)

Data: `research/forward_tracker/log.jsonl` (201,634 valid lines, 0 corrupt) and `results.jsonl` (28,643 valid, 0 corrupt). Latest pre-tip snapshot per (ticker, side), graded. **n=28,262** legs: NBA 11,736 (89 games / 15 dates), NHL 2,136 (99 g / 14 d), NCAAB 14,390. There are 0 NFL rows.

Parameters: the F3 POOLED beta_EB map (all historical rows through 2026-04-16, before Dec 3) and FBQ-342's stored lambdas. Nothing was refit on Dec data, except in the rolling-date sensitivity, where lambda for date d is chosen on Dec dates before d only.
Cell coverage: NBA 99.98% of rows mapped, NHL 100% (all negative beta), NCAAB 0% (no map, so unchanged).
Fair reference: Kalshi mid (ask+bid)/2 as primary, ask as sensitivity.
Variants: `F3lambda_temperature` (lambda 0 everywhere, so identity); `F3lambda_beta` (NBA 1, NHL 0); `F2lambda_temperature` (NBA 1, NHL 0; identical to F3lambda_beta on NBA/NHL); `lambda1` (full haircut, which boosts NHL); `rolling_causal_lambda`.

### Scores (fair = mid)
| slice | predictor | Brier | LogLoss | ECE | dBrier vs base [game CI] | dBrier vs mid |
|---|---|---:|---:|---:|---|---:|
| ALL (28,262) | raw model_p | 0.13235 | 0.42884 | 0.0160 | | +0.00651 |
| | live cal_p | 0.13147 | 0.42626 | 0.0106 | | +0.00563 |
| | mid | 0.12584 | 0.40582 | 0.0058 | | |
| | ask | 0.12701 | 0.41217 | 0.0104 | | |
| | EB raw, F3lambda_beta | 0.13229 | 0.42866 | 0.0149 | -0.000057 [-0.000082, -0.000033] | |
| | EB cal, F3lambda_beta | 0.13142 | 0.42610 | 0.0098 | -0.000049 [-0.000086, -0.000020] | |
| NBA (11,736) | raw model_p | 0.13812 | 0.44138 | 0.0216 | | +0.00337 |
| | live cal_p | 0.13632 | 0.43497 | 0.0050 | | +0.00156 |
| | mid | 0.13476 | 0.43123 | 0.0064 | | |
| | EB raw, lambda=1 | 0.13799 | 0.44095 | 0.0224 | -0.000138 [-0.000197, -0.000084] | |
| | EB cal, lambda=1 | 0.13620 | 0.43458 | 0.0058 | -0.000118 [-0.000197, -0.000049] | |
| | EB raw, rolling | 0.13804 | 0.44113 | 0.0221 | -0.000081 [-0.000122, -0.000047] | |
| NHL (2,136) | raw model_p | 0.13769 | 0.44227 | 0.0340 | | +0.00231 |
| | live cal_p | 0.13692 | 0.43880 | 0.0156 | | +0.00154 |
| | mid | 0.13538 | 0.43478 | 0.0120 | | |
| | EB (F3 lambda = 0) | unchanged | | | 0 | |
| | EB raw, lambda=1 (boost) | 0.13801 | 0.44363 | 0.0361 | **+0.000314** [+0.000165, +0.000473] | |
| | EB cal, lambda=1 (boost) | 0.13708 | 0.43940 | 0.0193 | **+0.000158** [+0.000054, +0.000287] | |
| | EB raw, rolling | 0.13784 | 0.44295 | 0.0349 | +0.000149 [+0.000057, +0.000250] | |

With fair = ask, the live-cal haircut barely changes anything on NBA (dBrier -0.000001), because cal_p rarely exceeds the ask by much.

NBA log-loss: raw -0.000430 [-0.000623, -0.000255]; cal -0.000394 [-0.000685, -0.000143].
By NBA market (lambda=1, raw): assists dBrier -0.000208, points -0.000144, rebounds -0.000112, threes -0.000109. All game CIs are below 0.
By ask band (raw, F3lambda_beta): 0.50-0.60 -0.000791, 0.60-0.70 -0.000338, 0.70-0.80 -0.000037, >=0.80 about 0. The gain sits in the lower-priced rows, not in the high-alt favourites.

### Exact ceil-fee taker ROI (selection: p > ask + ceil fee)
| slice | predictor | n sel | ROI | game CI | date CI | diff vs base [game CI] |
|---|---|---:|---:|---|---|---|
| ALL | raw model_p | 9,478 | -2.48% | [-4.31, -0.79] | [-4.06, -0.90] | |
| ALL | live cal_p | 6,193 | -3.24% | [-5.72, -0.75] | [-5.23, -1.08] | |
| ALL | EB raw, F3lambda_beta | 9,423 | -2.50% | [-4.34, -0.79] | [-4.04, -0.92] | -0.02 [-0.09, +0.05] |
| NBA | raw model_p | 2,481 | -1.66% | [-4.22, +0.87] | [-5.02, +0.89] | |
| NBA | EB raw, lambda=1 | 2,426 | -1.72% | [-4.30, +0.95] | [-5.07, +0.89] | -0.06 [-0.34, +0.23] |
| NBA | live cal_p | 181 | -3.02% | [-17.26, +10.52] | [-10.11, +4.00] | |
| NBA | EB cal, lambda=1 | 141 | -0.26% | [-16.57, +15.16] | [-12.98, +10.42] | +2.76 [-4.66, +8.80] |
| NBA | EB cal, rolling | 156 | -0.31% | [-16.03, +14.30] | | +2.71 [-2.97, +8.09] |
| NHL | raw model_p | 1,293 | -1.54% | [-5.21, +1.87] | [-4.81, +2.05] | |
| NHL | live cal_p | 747 | -2.24% | [-6.96, +2.16] | [-6.66, +1.88] | |
| NHL | EB cal, lambda=1 (boost) | 831 | -1.80% | [-6.00, +2.11] | | +0.45 [-0.56, +1.42] |
| NBA+NHL | raw model_p | 3,774 | -1.62% | [-3.65, +0.33] | [-4.14, +0.43] | |
| NBA+NHL | EB raw, F3lambda_beta | 3,719 | -1.66% | [-3.73, +0.33] | [-4.12, +0.42] | -0.04 [-0.22, +0.15] |
| NBA+NHL | live cal_p | 928 | -2.37% | [-6.72, +1.89] | [-6.04, +0.90] | |
| NBA+NHL | EB cal, F3lambda_beta | 888 | -1.99% | [-6.54, +2.42] | [-5.83, +1.62] | +0.38 [-0.55, +1.43] |

Continuous-fee ROI is also negative everywhere at the ALL and NBA level. For example, ALL raw is -1.82% and ALL live cal is -2.38%. NBA raw lambda=1 moves it from -1.38% to -1.29% (+0.09 pp, CI spans 0).

Multiplicity in this shadow: 664 tests (180 Brier, 180 LL, 160 ROI abs, 144 ROI diff). Score tests reach BH q 0.0037, but min Holm p is 0.180 (0 tests <= 0.05). ROI abs: 0 tests with BH <= 0.05, min p 0.512 for ROI > 0. ROI diff: min BH q 0.072, min Holm 0.144. Across all tests, 0 have Holm <= 0.05.

## 3. Classification
- **Genuine real-ask ROI edge?** No. Every headline ROI is negative or indistinguishable from 0, and no diff vs base is significant. High confidence.
- **Defensive calibration win with negative ROI?** Only on NBA, and only weakly. Brier/LL improve by about 0.0001, which is BH-significant but not Holm-significant. ECE does not improve for raw model_p. The result stays worse than the Kalshi mid. Moderate confidence.
- **As specified (F3 temperature lambda = 0):** identity, so unvalidated by construction.
- **NHL:** the specified lambda is 0. Forcing lambda=1 raises p because beta is negative, and that significantly worsens Brier. The only NHL ROI "improvement" comes from adding bets, and absolute ROI stays negative.

**Blunt verdict: DEFENSIVE_CAL_ONLY (NBA, marginal) / DO NOT WIRE.** The FBQ-342 "DEPLOYABLE FIX" label rests on an NFL-only Brier change of about 1e-5, counted twice, with Holm p = 1.0, worse ROI in NFL F1, and no NFL real-ask rows to check it against.

## Limitations
- The live raw model_p / cal_p are not FBQ-342's M2 outputs. This tests the haircut mechanism as a post-processor, which is the only way to test it on real asks without re-running M2 (M2 collapsed in b43516e32).
- Forward cells are banded by model_p (as FBQ-342's F3 did with f_p_model), not by the rolling prior.
- Only 15 NBA dates and 14 NHL dates, so date-clustered CIs are wide.
