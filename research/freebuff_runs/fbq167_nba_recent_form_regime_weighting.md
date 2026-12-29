# FBQ-167: NBA recent-form weighting: L3/L5/L10 and EWMA vs season priors

**Study:** FBQ-167 | **Pillar:** models_features | **Verdict: NO EDGE** (no challenger passes the proper-score gate on F1, F2 and pooled; F3 2026-27 not scorable; no executable prices)

## Hypothesis
A train-fitted blend of recent-form rates (last 3/5/10 games, EWMA) and season priors, conditioned on minutes stability (role-change flags), improves out-of-sample (OOS) prop probabilities over a market-offset baseline on identical rows.

## Data
- `fs_nba_base.parquet`: 73,943 NBA main-line props (2023-24: 24,712; 2024-25: 25,256; 2025-26: 23,975). After sanity filters (over in {0,1}, nv_over, best_po, best_pu in [0.001, 0.999]): 73,943 used, 0 duplicate (gid, pid, stat), 0 rows dated 2026-11-28/29 (none present).
- Prior-only player history: `data/nba_factors/player_features.pkl` (read-only; per-player-game box score: min, pts, reb, ast, tpm, starter, date, season). All 73,943 props matched to history. Eligibility requires at least 5 prior player games: 71,915 eligible; 2,028 dropped (identical rows for every variant).
- Market: `nv_over` (no-vig fair) is the offset. Side prices are sportsbook asks `best_po`/`best_pu` (proxies, not executable Kalshi prices).
- Exact Kalshi taker fee `ceil(7*a*(1-a))/100`; ROI = sum(y-a-fee)/sum(a+fee), computed by `frozen_evaluator.py`.
- Scale constants for d-features: per-stat standard deviation of game values in 2023-24 (train-only): pts, reb, ast, tpm (see JSON).
- Not used: `fs_parlay_forward_legs.parquet` as a challenger input (no recent-form features exist there; its `f_p_model` column belongs to another model).

### Prior-only features (shift(1) before every roll, expanding or EWM; per player)
- `L3`, `L5`, `L10`: rolling means of prior games; `EWMA`: alpha=0.3 EWM of prior games.
- `S` (season prior): expanding mean of prior games in the same season; falls back to all prior games when fewer than 5 same-season priors.
- Minutes: `min_L3`, `min_L5`, `min_S`; role flags `up` (min_L3 - min_S >= +5), `down` (<= -5), `stab` = clip(min_L5/min_S - 1, +/-0.5).
- Starter (report only): prior 5-game starter rate >= 0.5.
- No current-game box score, `starter_pf`, `min_actual`, `pf_actual`, or settlement field is used as a feature.

## Model (preregistered in the script before scoring)
Offset logistic on prop rows, fit on train props only:
`logit P(over) = logit(nv_over) + a_stat + sum_j beta_j * F_j`, with `d_X = (X - line)/scale_stat`.

| Variant | Features F | Notes |
|---|---|---|
| V0_baseline_market_offset (frozen baseline) | none | market offset + per-stat intercept |
| V1_fixed_L3 | d_L3 | fixed window |
| V2_fixed_L5 | d_L5 | fixed window |
| V3_fixed_L10 | d_L10 | fixed window |
| V4_fixed_EWMA | d_EWMA | fixed decay |
| **V5_learned_blend (headline)** | d_Bw, B_w = w*EWMA + (1-w)*S | w in {0, .25, .5, .75, 1} chosen by TRAIN log-loss |
| V6_learned_blend_role_flags | d_Bw, d_Bw*up, d_Bw*down, d_Bw*stab | same w as V5 |

Learned weights: w = 0.25 (F1 fit) and w = 0.0 (F2 fit, i.e. pure season prior). The choice flips between folds.

## Folds (strict season walk-forward, zero gid overlap)
| Fold | Train | Test | Train props | Test props | Test games | Test dates | gid overlap | Train max / test min |
|---|---|---|---:|---:|---:|---:|---:|---|
| F1 | 2023-24 | 2024-25 | 22,863 | 25,176 | 439 | 162 | 0 | 2024-04-14 / 2024-10-22 |
| F2 | 2023-24, 2024-25 | 2025-26 | 48,039 | 23,876 | 435 | 161 | 0 | 2025-04-13 / 2025-10-21 |
| F3 | 2023-24..2025-26 | 2026-27 YTD | n/a | n/a | n/a | n/a | n/a | NOT RUNNABLE (see Limitations) |

Pooled (F1+F2): 49,052 props, 98,104 side rows, 874 games. Scored rows are two side rows per prop (YES: outcome=over, p_market=best_po, p_model=P(over); NO: outcome=1-over, p_market=best_pu, p_model=1-P(over)).

## OOS results (per fold and pooled; paired difference = challenger - baseline; negative = better)
Baseline (V0): F1 Brier 0.244665 / log-loss 0.682228; F2 Brier 0.245148 / log-loss 0.683328; pooled Brier 0.244900 / log-loss 0.682763.

Brier paired difference, game-clustered 95% CI [lo, hi] (B=2000; date-clustered CIs are in the JSON):

| Variant | F1 dBrier [CI] | F2 dBrier [CI] | Pooled dBrier [CI] | Pooled dLogLoss [CI] |
|---|---|---|---|---|
| V1_fixed_L3 | +0.000041 [-0.000062, +0.000142] | -0.000057 [-0.000123, +0.000008] | -0.000006 [-0.000072, +0.000060] | -0.000015 [-0.000148, +0.000120] |
| V2_fixed_L5 | +0.000109 [-0.000004, +0.000229] | -0.000042 [-0.000086, +0.000003] | +0.000036 [-0.000031, +0.000105] | +0.000071 [-0.000066, +0.000214] |
| V3_fixed_L10 | +0.000048 [-0.000043, +0.000143] | -0.000057 [-0.000107, -0.000005] | -0.000003 [-0.000060, +0.000049] | -0.000007 [-0.000125, +0.000100] |
| V4_fixed_EWMA | +0.000075 [-0.000046, +0.000199] | -0.000075 [-0.000149, -0.000001] | +0.000002 [-0.000076, +0.000079] | +0.000002 [-0.000155, +0.000160] |
| **V5_learned_blend** | **-0.000037 [-0.000195, +0.000132]** | **-0.000073 [-0.000223, +0.000090]** | **-0.000054 [-0.000169, +0.000061]** | **-0.000115 [-0.000349, +0.000120]** |
| V6_learned_blend_role_flags | -0.000025 [-0.000192, +0.000149] | -0.000086 [-0.000242, +0.000081] | -0.000055 [-0.000170, +0.000060] | -0.000115 [-0.000355, +0.000122] |

Headline V5 log-loss by fold: F1 dLL -0.000083 [-0.000411, +0.000260]; F2 dLL -0.000149 [-0.000454, +0.000184].
Headline V5 BH q (Brier, game cluster): F1 0.682; F2 0.413; pooled 0.413. Holm-adjusted p = 1.000 for every headline test.

Per-variant, per-fold absolute metrics (evaluator, `frozen_evaluator/1.0.0`):

| Variant | F1 Brier / LL | F2 Brier / LL | Pooled Brier / LL / ECE |
|---|---|---|---|
| V0 baseline | 0.244665 / 0.682228 | 0.245148 / 0.683328 | 0.244900 / 0.682763 / 0.0033 |
| V1 L3 | 0.244706 / 0.682309 | 0.245091 / 0.683212 | 0.244893 / 0.682748 / 0.0010 |
| V2 L5 | 0.244774 / 0.682447 | 0.245106 / 0.683243 | 0.244936 / 0.682835 / 0.0020 |
| V3 L10 | 0.244713 / 0.682324 | 0.245090 / 0.683212 | 0.244897 / 0.682756 / 0.0008 |
| V4 EWMA | 0.244739 / 0.682375 | 0.245073 / 0.683176 | 0.244902 / 0.682765 / 0.0011 |
| V5 learned blend | 0.244628 / 0.682146 | 0.245074 / 0.683178 | 0.244845 / 0.682648 / 0.0043 |
| V6 blend + role flags | 0.244639 / 0.682170 | 0.245062 / 0.683153 | 0.244845 / 0.682649 / 0.0042 |

Headline V5 by stat and starter/bench (pooled, paired dBrier game-cluster CI, B=1000): pts +0.000100 [-0.000090, +0.000271]; reb -0.000167 [-0.000366, +0.000038]; ast -0.000175 [-0.000385, +0.000037]; tpm +0.000023 [-0.000211, +0.000254]; starter (prior 5-game rate >= 0.5) -0.000097 [-0.000228, +0.000034]; bench +0.000013 [-0.000207, +0.000238]. None excludes zero.

## Fee-adjusted ROI (frozen evaluator; sportsbook proxy asks, NOT executable)
Pooled ROI post-fee is -7.31% for every variant (cluster CI [-7.42%, -7.20%]). This value is identical across variants by construction: the evaluator bets every side row at the proxy ask and does not select on `p_model`. It is a vig measure of buying both sides, not evidence about the models. Sportsbook proxies can never earn EDGE.

## 2026-27 YTD / Dec 2026 forward check
NOT RUN. The challenger needs prior box-score history for each forward game. The local player history ends at the 2026-10-20 opening night (41 rows in `data/nba_factors/player_features.pkl`; the newest `summary_slim` game id is 401909089, also 2026-10-20). No Nov-Dec 2026 box scores exist locally, so L3/L5/L10/EWMA cannot be formed for the Dec 1-16 2026 real-ask panel (`fs_parlay_forward_legs.parquet`, 7,280 NBA legs; its only model column `f_p_model` belongs to another model). Nothing was fabricated for this check.

## Multiplicity
- Paired tests: 6 challengers x (F1, F2, pooled) x (Brier, log-loss) x (game, date) = 72 tests. BH and Holm over the full family. Smallest BH q among all 72 = 0.168 (V1-V4 F2 cells); no test has q <= 0.05. Holm p = 1.000 for every F1 and pooled test; the nominal F2 fixed-window date-cluster cells reach Holm 0.432-0.863 and do not survive.
- Evaluator log: 21 `frozen_evaluator.py eval` runs logged to `experiment_log.jsonl` (7 variants x F1/F2/pooled); `multiplicity` report gives q_bh = 1.0 for all rows (all ROI p-values = 1.0).
- Headline only: V5 pooled. `blind_recompute.py --preds fbq167_nba_recent_form_regime_weighting_preds.csv --claimed fbq167_headline_claim.json --claims-path headline_claim`: PROMOTE_OK (n=98,104; Brier, log-loss, ROI all within 0.005; split CLEAN).

## Gate result and verdict
- DEPLOYABLE gate: FAIL for all six challengers. No challenger has a negative point estimate with both cluster CI upper bounds < 0 in F1, F2 and pooled. F3 (2026-27) was not scorable, so the gate cannot be met even on the nominal folds.
- EDGE gate: FAIL. No executable (real Kalshi ask) prices joined to challenger predictions; the only prices are sportsbook proxies. ROI is -7.31%, CI entirely below 0.
- **Verdict: NO EDGE.** INCONCLUSIVE in effect for the 2026-27 out-of-time question (not run). Headline V5 pooled n = 49,052 props / 98,104 side rows / 874 games.

**Why it missed:**
1. The market offset already contains the recent-form signal. Adding L3/L5/L10/EWMA or the blend moves Brier by ~1e-5 (pooled V5 dBrier -0.000054), far below the bootstrap CI width (~2.3e-4). The effect is absent, not just noisy.
2. The learned blend is unstable across folds: w = 0.25 on F1 and w = 0.0 (pure season prior) on F2. The train fit does not identify a stable recent-form weight.
3. Fixed windows trade off: L3 and EWMA help in F2 (nominal, not significant) and hurt in F1 (dBrier +0.000041 to +0.000109). Sign flips across folds are consistent with noise, not regime change.
4. Minutes-stability role flags (V6) add nothing (pooled dBrier -0.000055 vs V5 -0.000054).

**Next hypothesis:** Recent form is most likely to matter where the market is least likely to have repriced: a 2-game minutes shock (role change) combined with a stale line (line not moved since opening, `has_move=0`). Test a single pre-registered interaction, `d_EWMA * shock * stale`, against the market offset on F1/F2 only. This needs a verified local box-score refresh through Nov-Dec 2026 before the forward panel can be used.

## Limitations
- F3 (2026-27) and the Dec 2026 forward check are not runnable; local box scores end 2026-10-20. Results cover 2024-25 and 2025-26 only.
- Prices are sportsbook proxies (`best_po`/`best_pu`). No executable Kalshi prices were joined, so no EDGE claim is possible.
- Every prop produces two side rows (YES and NO). The Brier/log-loss tests are on side rows, which is consistent across variants but doubles row counts. Clustering is by game and date, so the effective sample is ~874 games.
- The evaluator ROI is not selection-based (it bets all rows). It cannot discriminate among models.
- Eligibility drops 2,028 props (2.7%) with fewer than 5 prior games; the 2023-24 season starts with short histories.
- Stat-level coefficients are shared across stats (one beta per feature); no per-stat or per-position models. Starter status is a prior 5-game rate, not the actual lineup.
- Feature scale is fixed on 2023-24 game values; the blend grid is coarse (5 values).
- Bootstrap B=2000; p-values are one-sided bootstrap P(diff >= 0).

## Artifacts
- Code: `research/freebuff_runs/fbq167_nba_recent_form_regime_weighting.py` (sha256 recorded in the JSON).
- Metrics: `research/freebuff_runs/fbq167_nba_recent_form_regime_weighting.json`; run log: `research/freebuff_runs/fbq167_nba_recent_form_regime_weighting_run.log`.
- Canonical predictions (headline V5, pooled F1+F2): `research/freebuff_runs/fbq167_nba_recent_form_regime_weighting_preds.csv` (98,104 rows; columns outcome,date,gid,p_market,p_model).
- Frozen evaluator outputs (21 runs): `research/freebuff_runs/fbq167_work/eval_*.json`; blind recompute: `fbq167_work/blind_headline.txt`; claim: `fbq167_headline_claim.json`.
- Scratch side-row CSVs were deleted after evaluation.

## Five-line summary
1. OOS (pooled F1+F2, 98,104 side rows): headline learned blend V5 dBrier -0.000054, dLogLoss -0.000115 vs market-offset baseline (identical rows).
2. 95% CI (game cluster): Brier [-0.000169, +0.000061], log-loss [-0.000349, +0.000120]; date cluster Brier [-0.000162, +0.000057].
3. Mechanism: recent form adds ~1e-5 Brier beyond the market offset; learned blend weight flips 0.25 (F1) to 0.0 (F2); role flags add nothing.
4. Verdict: NO EDGE (no challenger passes the gate; BH min q 0.168 over 72 tests; F3 not scorable; no executable prices; ROI -7.31% proxy).
5. Artifacts: fbq167_nba_recent_form_regime_weighting.py, fbq167_nba_recent_form_regime_weighting.md, fbq167_nba_recent_form_regime_weighting.json, fbq167_nba_recent_form_regime_weighting_preds.csv, fbq167_work/eval_*.json, fbq167_headline_claim.json.
