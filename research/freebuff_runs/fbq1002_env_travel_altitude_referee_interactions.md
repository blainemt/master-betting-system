# FBQ-1002: Cumulative travel, altitude and referee workload across NBA and NFL

**Verdict: NO EDGE** | Confidence: **Moderate** | Generated: 2026-12-31T05:18:32.170504+00:00  
Preregistration: `fbq1002_preregistration.json` (written before any outcome scoring).

## Bottom line (strongest counterargument first)

**Strongest counterargument: public schedule information is typically priced, and interaction searches generate false positives.** The results are consistent with that counterargument. The preregistered compound NBA signal (`east_short_ot`: cumulative eastward timezone shift >=2 over the last 3 games, rest <=1 day, and prior OT in last 3) produced fee-adjusted under-side OOS ROI of -4.05% (n=1191, 35 ET dates), game-clustered 95% CI [-0.1073, 0.0153], ET-date-clustered 95% CI [-0.1082, 0.0192], p=0.9191, BH q=1.0000, Holm=1.0000. The NFL compound primary signal had n=0 OOS under rows and is INCONCLUSIVE. The NBA offset-logit model produced only a tiny raw positive Brier/log-loss improvement vs B1_market_close (Brier 0.00017, logloss 0.00035; raw p~0.04) that did not survive BH/Holm, and it did not beat the F3 Kalshi mid (Brier -0.00012, logloss -0.00044). The NFL model was worse than B1_market_close on both metrics. No candidate survived multiple-testing with a monotone, gate-ready edge.

## Preregistered primary test (under side, NO = under)

Walk-forward folds: NBA train 2023-24 -> test 2024-25; train through 2024-25 -> test 2025-26; train through 2025-26 -> test 2026-27 (F3 Dec-2026 Kalshi asks, ET dates < 2026-12-28). NFL: same first two folds only (no NFL Kalshi props in results.jsonl).

| Sport | Cell | n | ET dates | Games | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Fold ROIs | Direction consistent |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|
| NBA | east_short_ot_under | 1191 | 35 | 37 | -4.05% | [-0.1073, 0.0153] | [-0.1082, 0.0192] | 0.9191 | 1.0000 | 1.0000 | 2024-25: n=457, ROI=-13.80%; 2025-26: n=542, ROI=-0.74%; 2026-27: n=192, ROI=7.90% | False |
| NFL | east_short_ot_under | 0 | 0 | 0 | NA | [NA, NA] | [NA, NA] | 1.0000 | 1.0000 | 1.0000 | NA | False |

### Primary model vs markets (offset logit with market log-odds offset)

| Comparison | Metric | n | Improvement (market loss - model loss) | CI game 95% | CI date 95% | p | BH q | Holm | Fold improvements |
|---|---|---:|---:|---|---|---:|---:|---:|---|
| P1_NBA_model_vs_B1_brier | brier | 48877 | 0.0002 | [-0.0000, 0.0004] | [-0.0000, 0.0004] | 0.0410 | 0.4982 | 1.0000 | 2024-25: 0.0001; 2025-26: 0.0002 |
| P1_NBA_model_vs_B1_logloss | logloss | 48877 | 0.0003 | [-0.0000, 0.0007] | [-0.0000, 0.0007] | 0.0430 | 0.4982 | 1.0000 | 2024-25: 0.0002; 2025-26: 0.0005 |
| P1_NBA_model_vs_kalshi_mid_brier | brier | 15584 | -0.0001 | [-0.0003, 0.0001] | [-0.0003, 0.0000] | 0.9381 | 1.0000 | 1.0000 |  |
| P1_NBA_model_vs_kalshi_mid_logloss | logloss | 15584 | -0.0004 | [-0.0011, 0.0002] | [-0.0010, 0.0001] | 0.9550 | 1.0000 | 1.0000 |  |
| P1_NFL_model_vs_B1_brier | brier | 27061 | -0.0003 | [-0.0005, -0.0000] | [-0.0005, 0.0000] | 0.9810 | 1.0000 | 1.0000 | 2024-25: -0.0003; 2025-26: -0.0002 |
| P1_NFL_model_vs_B1_logloss | logloss | 27061 | -0.0005 | [-0.0010, -0.0000] | [-0.0011, 0.0000] | 0.9820 | 1.0000 | 1.0000 | 2024-25: -0.0006; 2025-26: -0.0005 |

Placebo (price-matched by ask decile and fold, signal vs non-signal pool):
- NBA: signal ROI -4.05% vs placebo mean -6.36%, placebo 95% CI [-0.1117, -0.0178], p=0.1462, draws=300, n_signal=1191.
- NFL: INCONCLUSIVE_NO_SIGNAL_OOS (n_signal=0).

### Gate checklist

| Check | NBA | NFL |
|---|---|---|
| adequate_sample | True | False |
| roi_positive | False | False |
| ci_game_lower_positive | False | False |
| ci_date_lower_positive | False | False |
| bh_q_le_0_05 | False | False |
| holm_le_0_05 | False | False |
| fold_direction_consistent | False | False |
| beats_B1_market_close_brier_and_logloss | True | False |
| beats_kalshi_mid_brier_and_logloss | False | False |
| price_matched_placebo_beaten | False | False |
| all_gate_pass | False | False |

Sport status: NBA=NO_EDGE, NFL=INCONCLUSIVE.

## Branches

### H1 altitude arrival (Denver/Utah visitor on 2nd+ road game)

Note: H1 NFL has only 33 OOS legs from a single game/date, so its bootstrap CI is degenerate and it fails the n>=50 and >=15 ET dates gates; it is not evidence of edge.

| Cell | Sport | n | ET dates | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Fold ROIs |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|
| H1_NBA_altitude_arrival_under | NBA | 593 | 15 | -5.34% | [-0.1104, 0.0131] | [-0.1176, 0.0111] | 0.9560 | 1.0000 | 1.0000 | 2024-25: n=128, ROI=6.72%; 2025-26: n=170, ROI=-14.35%; 2026-27: n=295, ROI=-5.32% |
| H1_NFL_altitude_arrival_under | NFL | 33 | 1 | 40.88% | [0.4088, 0.4088] | [0.4088, 0.4088] | 0.0010 | 0.0679 | 0.1019 | 2024-25: n=33, ROI=40.88% |

### H2 NFL referee prior tendencies and short-week interactions

Referee tendencies use only prior games/seasons (causal per-season q33/q67 thresholds from prior seasons). Dec-2026 NFL referee fields are null in the lake, so H2 F3 is INCONCLUSIVE / not evaluable.

| Cell | n | ET dates | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Fold ROIs |
|---|---:|---:|---:|---|---|---:|---:|---:|---|
| H2_NFL_ref_pen_high_under | 1497 | 17 | -6.02% | [-0.1434, 0.0259] | [-0.1517, 0.0255] | 0.9221 | 1.0000 | 1.0000 | 2024-25: n=133, ROI=-9.56%; 2025-26: n=1364, ROI=-5.69% |
| H2_NFL_ref_total_high_under | 16932 | 81 | -5.32% | [-0.0772, -0.0300] | [-0.0769, -0.0307] | 1.0000 | 1.0000 | 1.0000 | 2024-25: n=7547, ROI=-6.70%; 2025-26: n=9385, ROI=-4.22% |
| H2_NFL_ref_total_low_under | 503 | 8 | -9.33% | [-0.2074, 0.0048] | [-0.2120, 0.0011] | 0.9710 | 1.0000 | 1.0000 | 2024-25: n=422, ROI=-10.39%; 2025-26: n=81, ROI=-3.79% |
| H2_NFL_game_short_week_under | 1870 | 21 | -6.41% | [-0.1615, 0.0497] | [-0.1606, 0.0426] | 0.8831 | 1.0000 | 1.0000 | 2024-25: n=1009, ROI=-5.50%; 2025-26: n=861, ROI=-7.47% |
| H2_NFL_short_ref_pen_high_under | 0 | 0 | NA | [NA, NA] | [NA, NA] | 1.0000 | 1.0000 | 1.0000 | NA |
| H2_NFL_short_ref_total_high_under | 1246 | 14 | -0.27% | [-0.1203, 0.1216] | [-0.1134, 0.1083] | 0.5375 | 1.0000 | 1.0000 | 2024-25: n=695, ROI=-2.40%; 2025-26: n=551, ROI=2.39% |
| H2_NFL_short_ref_total_low_under | 0 | 0 | NA | [NA, NA] | [NA, NA] | 1.0000 | 1.0000 | 1.0000 | NA |

### H3 open vs close / absorption before tip

| Panel | n total | n signal | signal dates | mean D signal (close-open) | mean D control | mean residual open signal | mean residual close signal | D p (two-sided) | DD p (two-sided) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| f3_nba | 10100 | 157 | 3 | 0.0039 | -0.0003 | 0.0765 | 0.0726 | 0.0020 | 0.0440 |
| h3_nba | 1018 | 33 | 5 | -0.0024 | 0.0001 | 0.0034 | 0.0058 | 0.5455 | 0.5914 |
| h3_nfl | 1036 | 0 | 0 | NA | -0.0012 | NA | NA | 1.0000 | NA |

H3 historical uses multi-book `prop_lines` consensus (nbooks>=2, cross-spread<=0.05) matched to fs outcomes; F3 uses Dec-2026 Kalshi early vs late mid (real asks, spread<=0.05). Residual = y - mid. Signal with n<10 is marked insufficient.

## Mandatory autonomous candidate discovery (walk-forward, all in BH/Holm ledger)

| Candidate cell | Sport | n | ET dates | ROI | CI game 95% | CI date 95% | p | BH q | Holm | Model Brier improvement | Model logloss improvement |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| NBA_C1_prior_ot3_under | NBA | 7626 | 158 | -5.71% | [-0.0790, -0.0356] | [-0.0779, -0.0370] | 1.0000 | 1.0000 | 1.0000 | 0.0001 | 0.0003 |
| NBA_C2_cum_travel3_high_under | NBA | 23632 | 284 | -5.94% | [-0.0712, -0.0471] | [-0.0716, -0.0484] | 1.0000 | 1.0000 | 1.0000 | 0.0001 | 0.0002 |
| NBA_C3_cum_east3_ge2_under | NBA | 10941 | 210 | -5.32% | [-0.0718, -0.0348] | [-0.0707, -0.0367] | 1.0000 | 1.0000 | 1.0000 | 0.0001 | 0.0002 |
| NBA_C4_minutes_prior3_high_under | NBA | 22329 | 331 | -7.16% | [-0.0858, -0.0585] | [-0.0856, -0.0583] | 1.0000 | 1.0000 | 1.0000 | 0.0001 | 0.0001 |
| NBA_C5_team_off_prior5_high_under | NBA | 18305 | 273 | -6.85% | [-0.0827, -0.0548] | [-0.0821, -0.0557] | 1.0000 | 1.0000 | 1.0000 | 0.0001 | 0.0002 |
| NFL_C6_ref_prior_pen_high_under | NFL | 1497 | 17 | -6.02% | [-0.1503, 0.0278] | [-0.1484, 0.0211] | 0.9231 | 1.0000 | 1.0000 | -0.0001 | -0.0002 |
| NFL_C7_ref_prior_total_high_under | NFL | 16932 | 81 | -5.32% | [-0.0775, -0.0296] | [-0.0749, -0.0282] | 1.0000 | 1.0000 | 1.0000 | -0.0004 | -0.0008 |
| NFL_C8_ref_prior_total_low_under | NFL | 503 | 8 | -9.33% | [-0.2083, 0.0049] | [-0.2234, 0.0040] | 0.9690 | 1.0000 | 1.0000 | -0.0001 | -0.0002 |
| NFL_C9_cum_travel3_high_under | NFL | 9856 | 73 | -7.64% | [-0.1081, -0.0412] | [-0.1125, -0.0438] | 1.0000 | 1.0000 | 1.0000 | -0.0001 | -0.0001 |
| NFL_C10_team_pen_prior5_high_under | NFL | 11551 | 63 | -5.61% | [-0.0861, -0.0254] | [-0.0828, -0.0231] | 1.0000 | 1.0000 | 1.0000 | -0.0001 | -0.0003 |
| NFL_C11_team_off_epa_prior5_low_under | NFL | 5601 | 46 | -5.12% | [-0.0913, -0.0089] | [-0.0916, -0.0113] | 0.9940 | 1.0000 | 1.0000 | -0.0001 | -0.0001 |
| NFL_C12_short_week_under | NFL | 1837 | 21 | -5.92% | [-0.1641, 0.0433] | [-0.1567, 0.0547] | 0.8711 | 1.0000 | 1.0000 | -0.0002 | -0.0003 |
| NFL_C13_prior_ot3_under | NFL | 3643 | 45 | -5.59% | [-0.1087, -0.0028] | [-0.1107, 0.0046] | 0.9810 | 1.0000 | 1.0000 | -0.0002 | -0.0004 |

## Multiplicity ledger

Total tests in one global ledger: **102** (ROI cells=52, calibration tests=42, H3 shift tests=7, placebo=1). BH q<=0.05: 0; Holm<=0.05: 0. All tests (including zero-row cells with p=1 and insufficient H3 cells) are included in BH/Holm.

| Test | Kind | n | Metric/value | p | BH q | Holm |
|---|---|---:|---|---:|---:|---:|
| H1_NFL_altitude_arrival_under | roi | 33 | 0.4088 | 0.0010 | 0.0679 | 0.1019 |
| f3_nba_signal_D_mean | h3_shift | 157 | 0.0039 | 0.0020 | 0.0679 | 0.2018 |
| f3_nba_signal_residual_open_mean | h3_shift | 157 | 0.0765 | 0.0020 | 0.0679 | 0.2018 |
| NBA_C5_team_off_prior5_high_model [brier] | calibration | 64461 | 0.0001 | 0.0260 | 0.4925 | 1.0000 |
| NBA_C1_prior_ot3_model [brier] | calibration | 64461 | 0.0001 | 0.0280 | 0.4925 | 1.0000 |
| NBA_C2_cum_travel3_high_model [brier] | calibration | 64461 | 0.0001 | 0.0290 | 0.4925 | 1.0000 |
| P1_NBA_model_vs_B1 [brier] | calibration | 48877 | 0.0002 | 0.0410 | 0.4982 | 1.0000 |
| P1_NBA_model_vs_B1 [logloss] | calibration | 48877 | 0.0003 | 0.0430 | 0.4982 | 1.0000 |
| f3_nba_DD | h3_shift | 10100 | 0.0041 | 0.0440 | 0.4982 | 1.0000 |
| H1_NBA_altitude_arrival_under_model [brier] | calibration | 64461 | 0.0001 | 0.0509 | 0.5197 | 1.0000 |
| NBA_C1_prior_ot3_model [logloss] | calibration | 64461 | 0.0003 | 0.0609 | 0.5265 | 1.0000 |
| NBA_C3_cum_east3_ge2_model [brier] | calibration | 64461 | 0.0001 | 0.0619 | 0.5265 | 1.0000 |
| NBA_C2_cum_travel3_high_model [logloss] | calibration | 64461 | 0.0002 | 0.0789 | 0.5910 | 1.0000 |
| NBA_C5_team_off_prior5_high_model [logloss] | calibration | 64461 | 0.0002 | 0.0829 | 0.5910 | 1.0000 |
| H1_NBA_altitude_arrival_under_model [logloss] | calibration | 64461 | 0.0002 | 0.0869 | 0.5910 | 1.0000 |

## Data coverage and verification

- Historical NBA under panel: {'fs_rows': 147886, 'fs_under_rows': 73943, 'pb_matched_rows': 147880, 'pb_matched_frac': 0.9999594282082145, 'team_feat_matched_rows': 147880, 'team_feat_matched_frac': 0.9999594282082145, 'valid_rows_both_sides': 147172, 'valid_under_rows': 73441, 'valid_seasons': {'2023-24': 49212, '2024-25': 50292, '2025-26': 47668}, 'valid_games': 1297, 'valid_dates': 476}
- Historical NFL under panel: {'fs_rows': 82076, 'fs_under_rows': 41038, 'pb_matched_rows': 81390, 'pb_matched_frac': 0.99164189287977, 'team_matched_after_rest_fallback_rows': 81554, 'team_matched_after_rest_fallback_frac': 0.9936400409376676, 'team_feat_matched_rows': 81554, 'team_feat_matched_frac': 0.9936400409376676, 'valid_rows_both_sides': 78213, 'valid_under_rows': 38247, 'valid_seasons': {'2023-24': 23317, '2024-25': 26066, '2025-26': 28830}, 'valid_games': 561, 'valid_dates': 145}
- F3 full-coverage gate: True; coverage={'f3_raw_tickers': 15584, 'f3_rows': 15584, 'f3_games': 129, 'f3_dates': 19, 'f3_team_feat_matched_frac': 1.0, 'f3_player_feat_matched_frac': 0.9997433264887063, 'f3_valid_rows': 15584, 'f3_valid_dates': 19, 'f3_valid_games': 129, 'f3_valid_tickers': 15584, 'coverage': {'quote_rows': 3837618, 'snapshot_count': 654, 'distinct_tickers': 85266, 'et_dates_snapshot': 26, 'joined_finalized_tickers': 37534, 'joined_finalized_et_dates': 24, 'full_coverage_gate': True}}
- H3 coverage: {'NBA': {'prop_lines_consensus_cells': 61877, 'open_close_keys': 1153, 'matched_with_outcome': 1018, 'events': 96, 'dates': 96, 'seasons': {'2024-25': 439, '2025-26': 579}}, 'NFL': {'prop_lines_consensus_cells': 17993, 'open_close_keys': 1080, 'matched_with_outcome': 1036, 'events': 96, 'dates': 40, 'seasons': {'2024-25': 11, '2025-26': 1025}}}
- No SQLite database opened. Historical panels use `fs_parlay_legs.parquet` under side with NBA `price_source=consensus_main` and NFL `price_source=book_contract` (real vig; asks and fair gap filtered <=0.05); `translated_main_fair` excluded. F3 uses Dec-2026 Kalshi real asks (side=no) and results.jsonl; ET dates restricted to <2026-12-28; holdout dates excluded. DNP/void rows excluded; no pushes present. Fees use `ceil(0.07*p*(1-p)*100)/100`.
- No maker-ROI claim; no live deployment; no git commit/push.

## Limitations

- Public rest/travel signals may already be in market prices; the compound NBA signal is sparse (few dates/games), limiting power.
- NFL compound primary has zero OOS signal rows after 2023-24; referee fields are null for Dec-2026 lake games, so H2 F3 is unavailable.
- NBA historical prices are consensus main asks with real vig, not Kalshi asks; Kalshi comparison exists only in F3.
- Under-side only (NO contracts); over-side and same-game parlay products are out of scope for this study.

## Next branches

1. Extend the NBA compound signal into a pre-tip price-path test using order-book snapshots (early vs late Kalshi mid) to check whether the sparse signal is absorbed before tip.
2. Build a broader high-power fatigue panel across all teams/players with a prespecified single continuous fatigue index and cross-sport validation of calibration only.

## Artifacts

- Script: `research/freebuff_runs/fbq1002_env_travel_altitude_referee_interactions.py`
- Preregistration: `research/freebuff_runs/fbq1002_preregistration.json`
- Metrics JSON: `research/freebuff_runs/fbq1002_env_travel_altitude_referee_interactions.json`
- Report: `research/freebuff_runs/fbq1002_env_travel_altitude_referee_interactions.md`
- OOS predictions CSV: retained only for EDGE or DEPLOYABLE FIX; removed under NO EDGE/INCONCLUSIVE per disk hygiene.
- Intermediate work directory: removed.

## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)
1. OOS metric: NBA primary east_short_ot under ROI -4.05% (n=1191, 35 ET dates); NFL primary n=0 (INCONCLUSIVE).
2. 95% CI: game-clustered [-0.1073, 0.0153], ET-date-clustered [-0.1082, 0.0192]; BH q=1.0000, Holm=1.0000.
3. n: NBA primary 1191 legs/35 dates/37 games; total global ledger tests=102.
4. Verdict: NO EDGE (confidence Moderate); strongest counterargument (public info priced / interaction false positives) not overcome.
5. Artifacts: research/freebuff_runs/fbq1002_env_travel_altitude_referee_interactions.md, research/freebuff_runs/fbq1002_env_travel_altitude_referee_interactions.json, research/freebuff_runs/fbq1002_env_travel_altitude_referee_interactions.py.
