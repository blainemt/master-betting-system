# FBQ-854: MLB K-Ladder Price Drift from 6h to 60m Pre-Start Around Lineup Release — Early Listing vs Late Entry

Research only. Zero live wiring. Read-only derived parquets/JSON and read-only SQLite (`?mode=ro`); no bets/RFQs/APIs/secrets. Exact taker fee `ceil(7*p*(1-p))/100`, spread<=0.05, DNP excluded, America/New_York ET slate_date joins, translated_main_fair=0, no maker-ROI claims.

Generated: 2026-12-28T01:12:46.829060+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Confidence:** HIGH for NO EDGE (early drift signal too small vs exact taker fee; no real-vig MLB book baseline; single 2026 season)
- **Gates:** B1_market_close=INCONCLUSIVE (0 local real-vig MLB book rows), F3 Dec-2026 MLB=INCONCLUSIVE by construction (3,254,726 quote_time_log rows / 26 ET dates / 72,962 legs and 31,540 results.jsonl rows, MLB rows=0 in both), dual-baseline satisfied=False; KXMLBKS 2026 panel=24,835 rows / 184 ET dates / 2293 games (>=15 gate=True).

## 0. Strongest counterargument first

- The early 6h-to-60m drift is mostly *lineup-release news*, not a 6h-tradeable signal: the causal pre-lineup features explain only R2=0.0390 of `yes_ask_pre - yes_ask_6h`, while the actual lineup K surprise (public only ~60m pre-start) accounts for most of the R2=0.0932 regression. A predicted drift of ~0.2-0.4c cannot pay the exact taker fee (~1.4-2.0c on 45c contracts) plus the 1-2c early-vs-late ask gap.
- Spread<=0.05 excludes 15.4% of early quotes (4,641 rows), and the excluded wide-spread early quotes carry much larger absolute drift (95th pct 0.090 vs 0.040 on the tradeable panel): the largest apparent 6h mispricing is exactly where the early spread is too wide to trade.
- No local real-vig MLB book baseline (`B1_market_close`) exists in any local table, so the dual-baseline EDGE gate is structurally unsatisfiable; MLB is in offseason during Dec-2026 so the forward F3 check is INCONCLUSIVE by construction. One 2026 Kalshi season plus heavy multiplicity caps any positive flicker at NO EDGE.

## 1. Verified data and split

- `fbq529_work/kalshi_k_quotes.parquet` rows=31,815, unmatched/DNP=429, valid results=31,386, result-vs-box inconsistent=0; after all-three-quote, spread6<=0.05, spread_pre<=0.05, BF>=1, Nov28-29 exclusion: rows=24,835, games=2293, pitchers=263, ET dates=184 (2026-03-25..2026-09-27), ET date mismatches=0, lineup-surprise coverage=1.000.
- Monthly rows: {'2026-03': 206, '2026-04': 2589, '2026-05': 3880, '2026-06': 4584, '2026-07': 4387, '2026-08': 5305, '2026-09': 3884}; ET dates: {'2026-03': 7, '2026-04': 30, '2026-05': 31, '2026-06': 30, '2026-07': 28, '2026-08': 31, '2026-09': 27}.
- Fixed walk-forward: train Mar..(m-1), score month m for m in Jun..Sep 2026 (Apr-May burn-in), zero game_pk overlap per fold, Nov 28-29 never fitted.
- Inventory audit: `kalshi_pregame_snapshots` MLB=0, `book_game_snapshots_dec` MLB=0, `sharp_event_odds` MLB=0, `odds_hist.db` (?mode=ro) MLB=0, `quote_time_log` MLB=0 (full F3 coverage=True), `results.jsonl` MLB=0, `shadow_sim` MLB=absent; translated_main_fair_used=0, maker-ROI claims=0.

## 2. Calibration of 6h vs 60m vs pre asks (common tradeable panel, YES side)

| quote time | n | hit | mean ask | mean fee | hit-ask | Brier | logloss | ECE10 | fee ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 6h | 24,835 | 0.4267 | 0.4326 | 0.0158 | -0.0059 | 0.16329 | 0.49676 | 0.0061 | -0.0485 |
| 60m | 24,835 | 0.4267 | 0.4312 | 0.0158 | -0.0046 | 0.16259 | 0.49487 | 0.0058 | -0.0456 |
| pre | 24,835 | 0.4267 | 0.4318 | 0.0158 | -0.0051 | 0.16249 | 0.49452 | 0.0055 | -0.0468 |

- 6h worse than 60m on brier: gain=+0.000693, game-cluster 95% CI=[+0.000361,+0.001019], date-cluster 95% CI=[+0.000368,+0.001020].
- 6h worse than 60m on logloss: gain=+0.001893, game-cluster 95% CI=[+0.000971,+0.002829], date-cluster 95% CI=[+0.000969,+0.002779].
- 6h worse than pre on brier: gain=+0.000794, game-cluster 95% CI=[+0.000431,+0.001168], date-cluster 95% CI=[+0.000450,+0.001138].
- 6h worse than pre on logloss: gain=+0.002245, game-cluster 95% CI=[+0.001268,+0.003300], date-cluster 95% CI=[+0.001247,+0.003199].

## 3. Drift regression on lineup strikeout rate

- `drpre = yes_ask_pre - yes_ask_6h`, n=24,835; R2_all=0.0932, R2_causal_only=0.0390.
- Key coefficients (game-clustered CR1 t): `surp_k` (lineup K minus causal team prior) beta=+0.406, t=+6.9; `opp_lineup_k_vs_hand_prior` beta=+0.060, t=+1.1; `tm_prior_k` (causal at 6h) beta=+0.112, t=+3.3.
- Interpretation: +0.01 lineup-K surprise above team prior predicts +0.41c pre-minus-6h drift; causal pre-lineup features explain 3.9% of drift variance

## 4. Expanding monthly walk-forward OOS (Brier / log-loss vs Kalshi mid)

| model | n | ET dates | Brier mid | Brier model | Brier gain | LL gain | beats mid (CI) |
|---|---:|---:|---:|---:|---:|---:|---|
| DRIFT_CAUSAL_6H | 18,160 | 116 | 0.16246 | 0.16242 | +0.00004 | +0.00007 | False |
| RESID_CAUSAL_6H | 18,160 | 116 | 0.16246 | 0.16265 | -0.00019 | -0.00047 | False |
| RESID_LINEUP_PRE | 18,160 | 116 | 0.16175 | 0.16186 | -0.00011 | -0.00041 | False |
| DRIFT_LINEUP_PRE | 18,160 | 116 | 0.16175 | 0.16173 | +0.00002 | +0.00006 | False |
| NEW6_new_team_rest7 | 18,160 | 116 | 0.16246 | 0.16265 | -0.00019 | -0.00050 | False |
| NEW6_new_pre_spread_6h | 18,160 | 116 | 0.16246 | 0.16265 | -0.00019 | -0.00047 | False |
| NEW6_new_p_csw_x_ump | 18,160 | 116 | 0.16246 | 0.16265 | -0.00019 | -0.00047 | False |
| NEWPRE_new_top3_bot3_k | 18,160 | 116 | 0.16175 | 0.16186 | -0.00011 | -0.00041 | False |
| NEWPRE_new_lineup_whiff_surp | 18,160 | 116 | 0.16175 | 0.16186 | -0.00011 | -0.00042 | False |
| NEWPRE_new_lineup_k_x_p_k | 18,160 | 116 | 0.16175 | 0.16186 | -0.00011 | -0.00041 | False |

## 5. Fee-adjusted taker ROI cells and price-matched placebo

| cell | n | ET dates | hit | mean price | fee | hit-price | ROI | gid 95% CI | date 95% CI | placebo ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| DRIFT_CAUSAL_6H_thr0.0000 | 18,160 | 116 | 0.4224 | 0.4260 | 0.0158 | -0.0036 | -0.0439 | [-0.0640,-0.0246] | [-0.0633,-0.0250] | -0.0208 |
| DRIFT_CAUSAL_6H_thr0.0025 | 11,288 | 116 | 0.3965 | 0.3957 | 0.0158 | +0.0008 | -0.0365 | [-0.0647,-0.0070] | [-0.0640,-0.0105] | -0.0649 |
| DRIFT_CAUSAL_6H_thr0.0050 | 5,828 | 116 | 0.3619 | 0.3720 | 0.0158 | -0.0101 | -0.0667 | [-0.1073,-0.0280] | [-0.1091,-0.0248] | -0.0516 |
| RESID_CAUSAL_6H_thr0.0000 | 4,267 | 115 | 0.4929 | 0.4878 | 0.0175 | +0.0050 | -0.0247 | [-0.0643,+0.0151] | [-0.0629,+0.0107] | -0.0555 |
| RESID_CAUSAL_6H_thr0.0100 | 2,038 | 115 | 0.4588 | 0.4600 | 0.0186 | -0.0012 | -0.0414 | [-0.1027,+0.0203] | [-0.1057,+0.0225] | -0.0544 |
| RESID_CAUSAL_6H_thr0.0200 | 973 | 110 | 0.4460 | 0.4451 | 0.0194 | +0.0009 | -0.0397 | [-0.1273,+0.0521] | [-0.1355,+0.0546] | -0.0550 |
| DRIFT_LINEUP_PRE_thr0.0000 | 18,160 | 116 | 0.4968 | 0.4940 | 0.0157 | +0.0028 | -0.0253 | [-0.0454,-0.0050] | [-0.0489,-0.0013] | -0.0355 |
| DRIFT_LINEUP_PRE_thr0.0025 | 1,971 | 109 | 0.4434 | 0.4478 | 0.0152 | -0.0044 | -0.0422 | [-0.1091,+0.0244] | [-0.1080,+0.0253] | -0.0528 |
| DRIFT_LINEUP_PRE_thr0.0050 | 24 | - | - | - | - | - | skipped (n<50) | - | - | - |
| RESID_LINEUP_PRE_thr0.0000 | 3,951 | 115 | 0.5315 | 0.5308 | 0.0174 | +0.0007 | -0.0304 | [-0.0722,+0.0090] | [-0.0704,+0.0082] | -0.0496 |
| RESID_LINEUP_PRE_thr0.0100 | 1,747 | 112 | 0.5157 | 0.5075 | 0.0186 | +0.0083 | -0.0197 | [-0.0838,+0.0411] | [-0.0774,+0.0416] | -0.0503 |
| RESID_LINEUP_PRE_thr0.0200 | 788 | 100 | 0.5063 | 0.4906 | 0.0193 | +0.0158 | -0.0069 | [-0.1040,+0.0941] | [-0.0931,+0.0868] | -0.0473 |

## 6. Feature discovery sweeps (strict WF OOS + BH/Holm)

| candidate | timing | delta Brier gain | delta LL gain | min q_BH | min q_Holm |
|---|---|---:|---:|---:|---:|
| NEW6_new_team_rest7 (brier) | 6h | -0.000002 | - | 1.0000 | 1.0000 |
| NEW6_new_team_rest7 (logloss) | 6h | - | -0.000028 | 1.0000 | 1.0000 |
| NEW6_new_pre_spread_6h (brier) | 6h | -0.000001 | - | 1.0000 | 1.0000 |
| NEW6_new_pre_spread_6h (logloss) | 6h | - | -0.000002 | 1.0000 | 1.0000 |
| NEW6_new_p_csw_x_ump (brier) | 6h | +0.000000 | - | 1.0000 | 1.0000 |
| NEW6_new_p_csw_x_ump (logloss) | 6h | - | +0.000000 | 1.0000 | 1.0000 |
| NEWPRE_new_top3_bot3_k (brier) | pre | -0.000001 | - | 1.0000 | 1.0000 |
| NEWPRE_new_top3_bot3_k (logloss) | pre | - | -0.000002 | 1.0000 | 1.0000 |
| NEWPRE_new_lineup_whiff_surp (brier) | pre | -0.000002 | - | 1.0000 | 1.0000 |
| NEWPRE_new_lineup_whiff_surp (logloss) | pre | - | -0.000005 | 1.0000 | 1.0000 |
| NEWPRE_new_lineup_k_x_p_k (brier) | pre | +0.000000 | - | 1.0000 | 1.0000 |
| NEWPRE_new_lineup_k_x_p_k (logloss) | pre | - | +0.000000 | 1.0000 | 1.0000 |

Candidates: `new_team_rest7` (schedule/fatigue), `new_pre_spread_6h` (market microstructure), `new_p_csw_x_ump` (pitcher/umpire geometry), `new_top3_bot3_k` (lineup protection microstructure), `new_lineup_whiff_surp` (lineup whiff surprise), `new_lineup_k_x_p_k` (pitcher-lineup interaction). All from local games/box_starters/sc_agg parquets with ET slate_date causal updates.

## 7. Multiplicity and verdict

- Formal tests=70, BH q<=0.05=8, Holm<=0.05=8, min q_BH=0.0044, min q_Holm=0.0350; feature-sweep family own BH/Holm applied separately.
- ROI pass cells (ROI>0, both cluster CI low>0, BH & Holm<=0.05, n>=50, >=15 ET dates): []; model beats mid with both CIs: [].
- The 8 BH/Holm-significant formal tests are all timing-calibration comparisons showing 6h asks are significantly worse calibrated than 60m/pre asks; this is a market-price process fact, not a model or entry rule that yields positive fee-adjusted ROI (every fee-adjusted cell is negative), so it does not clear DEPLOYABLE FIX.
- **Verdict: NO EDGE.** Early 6h K-ladder prices are modestly worse calibrated than 60m/pre (Brier 0.16329 -> 0.16259 -> 0.16249), and the 6h-to-60m drift is strongly driven by lineup strikeout surprise, but the causal pre-lineup predictable part is too small to overcome the exact taker fee; no fee-adjusted early-entry cell survives clustered CI + BH/Holm, no model beats Kalshi mid, and B1_market_close is INCONCLUSIVE (0 MLB real-vig rows), capping the verdict at NO EDGE.

## 8. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq854_env_mlb_k_ladder_6h_to_60m_lineup_drift.py`; metrics: `research/freebuff_runs/fbq854_env_mlb_k_ladder_6h_to_60m_lineup_drift.json`; report: `research/freebuff_runs/fbq854_env_mlb_k_ladder_6h_to_60m_lineup_drift.md`; OOS preds CSV kept=False.
- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`. No existing git-tracked report overwritten; no bets, no git commit/push.
