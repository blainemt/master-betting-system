# FBQ-950: Thin versus liquid Kalshi markets: quote age and depth vs calibration error, early vs mid/late season

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high.

**Strongest counterargument first:** Any thin/stale calibration gap may be fully priced by the market and, at real Kalshi asks with exact 7% fees and spreads up to 5c, fee-adjusted ROI is negative; the multi-season quote-depth panel does not exist locally, so any early-vs-mid quote-age effect rests on a single 25-day Dec-2026 window with sparse mid-season cells.

## Scope, data, and guardrails

- Research only; read-only parquet/JSONL inputs; no SQLite opened, no bets/Trading API/RFQ, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no git commit/push.
- Real Kalshi asks only; yes-side entry at T-60 (last snapshot with minutes_to_tip >= 60). Filters: ask in [0.05, 0.97), spread <= 0.05, ET slate_date 2026-12-03..2026-12-27, settled finalized/determined yes/no outcomes (void/scalar excluded). translated_main_fair rows used = 0.
- Design B canonical FBQ-911 rolling-origin folds (fold1 train 12-03..12-06 test 12-07..12-13; fold2 train 12-03..12-13 test 12-14..12-19; fold3 train 12-03..12-19 test 12-21..12-27). No fitting on Nov 28-29.
- Depth score and thin/stale thresholds frozen on each fold's training dates only. No maker-priced ROI/EDGE claim (taker asks only).

## 1. Coverage

| Panel | Rows | ET dates | Games |
|---|---:|---:|---:|
| Entry universe (yes-side, filters) | 29523 | 22 | 826 |
| Design B OOS pooled | 23851 | 18 | 616 |
| Primary NBA+NHL OOS | 15595 | 16 | 198 |

- OOS sport counts: {'NBA': 13768, 'NCAAB': 8256, 'NHL': 1827}
- OOS phase counts: {'early': 16917, 'mid': 6934}
- Primary NBA+NHL phase counts: {'early': 8661, 'mid': 6934}
- Quote-age left-censored fraction (no observed change): 0.030
- Feature coverage: {'b2b': 0.4857907394235003, 'min5': 0.08600074518172272, 'pts5': 0.08600074518172272}
- Multi-season limitation: local Kalshi quote depth/age history exists only for the Dec-2026 quote_time_log; the multi-season quote-age test is unavailable and reported as a limitation.

## 2. Primary test: thin+stale vs liquid+fresh mid calibration DiD (early minus mid)

- Statistic: DiD = [Brier(mid) thin_stale - Brier(mid) liquid_fresh]_early - same_midseason, NBA+NHL OOS.
- DiD = -0.0035 (positive = thin+stale have relatively larger mid calibration error early vs mid).
- ET-date-clustered bootstrap 95% CI [-0.0269, 0.0187], p=0.7240, clusters=16.
- Game-clustered bootstrap 95% CI [-0.0234, 0.0165], p=0.7180, clusters=198.
- Cell parts: {'b_ts_e': 0.1134538495061011, 'b_lf_e': 0.14693348124243646, 'b_ts_m': 0.11631261225567882, 'b_lf_m': 0.14632435474189678, 'n': (1721, 2479, 1893, 1666)}

## 3. Model vs baselines (OOS pooled)

| Metric | Kalshi mid | B1_market_close | Model |
|---|---:|---:|---:|
| Brier | 0.13502 | 0.13465 | 0.13514 |
| Log-loss | 0.43115 | 0.43015 | 0.43150 |

- Model beats Kalshi mid on Brier+log-loss: False; beats B1_market_close: False.

## 4. Fee-adjusted ROI at real asks

- model_base / et_date-clustered: n=1783 bets, 18 ET dates, ROI=-2.05%, 95% CI [-6.11%, 1.71%], p=0.2500.
- model_base / game_id-clustered: n=1783 bets, 18 ET dates, ROI=-2.05%, 95% CI [-5.79%, 2.14%], p=0.3380.
- model_all / et_date-clustered: n=3298 bets, 18 ET dates, ROI=-2.82%, 95% CI [-5.67%, 0.14%], p=0.0600.
- model_all / game_id-clustered: n=3298 bets, 18 ET dates, ROI=-2.82%, 95% CI [-6.08%, 0.58%], p=0.1000.
- Fold ROIs (model_base): [{'fold': 1, 'n': 1329, 'roi': -0.007216394480005855}, {'fold': 2, 'n': 281, 'roi': -0.05125855327468234}, {'fold': 3, 'n': 173, 'roi': -0.07601447894837111}]
- Price-matched placebo: {'placebo_mean_roi': -0.04619217715319854, 'placebo_95': [-0.08340226094803546, -0.010724996978266623], 'p_placebo_ge_treated': 0.064}

Exact ceil taker fee applied per contract; spread <= 0.05; one side per ticker.

## 5. Feature discovery (WF OOS incremental Brier, all in BH/Holm)

| Candidate | Coverage | Mean OOS Brier improvement | 95% CI | p |
|---|---:|---:|---|---:|
| b2b | 12518/23851 (0.525) | -0.00002 | [-0.00003, -0.00001] | 0.0010 |
| min5 | 1822/23851 (0.076) | 0.00000 | [-0.00001, 0.00001] | 0.9680 |
| pts5 | 1822/23851 (0.076) | -0.00004 | [-0.00006, -0.00002] | 0.0000 |

- b2b: game-level back-to-back flag from games tables (NBA/NHL/NFL).
- min5 / pts5: NHL player prior-5-game mean minutes / points as-of strictly earlier date (nhl_box_player_games).

## 6. Historical season panel (limitation)

- No multi-season Kalshi quote depth/age exists locally. Underlying real-vig consensus_main book prices by season phase:
  - NBA 2023-24 early: n=8077, mean_fair=0.4954, mean_hit=0.4790, raw_shift=-1.64pp, Brier=0.24496
  - NBA 2023-24 late: n=8391, mean_fair=0.4965, mean_hit=0.4829, raw_shift=-1.36pp, Brier=0.24437
  - NBA 2023-24 mid: n=8244, mean_fair=0.4960, mean_hit=0.4671, raw_shift=-2.88pp, Brier=0.24540
  - NBA 2024-25 early: n=8250, mean_fair=0.4949, mean_hit=0.4822, raw_shift=-1.27pp, Brier=0.24450
  - NBA 2024-25 late: n=8383, mean_fair=0.4915, mean_hit=0.4747, raw_shift=-1.68pp, Brier=0.24430
  - NBA 2024-25 mid: n=8623, mean_fair=0.4916, mean_hit=0.4754, raw_shift=-1.62pp, Brier=0.24544
  - NBA 2025-26 early: n=8691, mean_fair=0.4943, mean_hit=0.4805, raw_shift=-1.38pp, Brier=0.24493
  - NBA 2025-26 late: n=6910, mean_fair=0.4923, mean_hit=0.4761, raw_shift=-1.62pp, Brier=0.24471
  - NBA 2025-26 mid: n=8374, mean_fair=0.4931, mean_hit=0.4744, raw_shift=-1.87pp, Brier=0.24637
- Historical walk-forward (season prior -> next, phase-bucket EB shift): {"NBA_2023-24->2024-25": {"n": 25256, "brier_raw": 0.24475421011447906, "brier_eb": 0.2445801877266401, "logloss_raw": 0.6824226379394531, "logloss_eb": 0.6820616248406701}, "NBA_2024-25->2025-26": {"n": 23975, "brier_raw": 0.24537058174610138, "brier_eb": 0.24510701165017185, "logloss_raw": 0.6837851405143738, "logloss_eb": 0.6832451440438514}}

## 7. Multiplicity (global ledger)

- Total tests in ledger: 11; min BH q=0.0000; min Holm q=0.0000; BH<=0.05: 3; Holm<=0.05: 2.

## 8. Gate evaluation

- roi_positive: False
- ci_date_lower_gt0: False
- ci_game_lower_gt0: False
- n_ge_50: True
- dates_ge_15: True
- bh_q_le_05: True
- holm_le_05: True
- beats_mid: False
- beats_close: False
- consistent_folds: False

- Verdict: **NO EDGE**.

## 9. Why no edge / next branches

- Gate fails: fee-adjusted ROI at real asks is not positive with both clustered CI lower bounds > 0 and BH/Holm significance, and the model does not beat both Kalshi mid and B1_market_close on Brier and log-loss.
- The Dec-2026 window is short (25 days) with sparse mid-season cells for the primary DiD; multi-season quote-depth data is missing.
- Next branch 1: backfill multi-season Kalshi quote depth/age (volume, open interest, bid/ask sizes, snapshot history) for 2024-25 onward to test thin/stale calibration early vs mid season across full seasons.
- Next branch 2: extend the Dec-2026 quote_time_log across an entire season so early-vs-mid cells are not sparse, and re-run Design B with hierarchical pooling over sport x market x bucket.

## Artifacts

- Script: `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.py`
- Metrics: `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.json`
- Report: `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.md`
- OOS predictions: not kept (verdict is not EDGE or DEPLOYABLE FIX).
