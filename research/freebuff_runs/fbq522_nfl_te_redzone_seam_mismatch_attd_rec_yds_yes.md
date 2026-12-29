# FBQ-522: NFL Tight-End Red-Zone Target Share & Seam-Route Mismatch vs Linebacker-Weak Defenses (ATTD + Rec-Yds YES)

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_PLATT': False, 'M_CLEAN': False, 'M_TECORE': False, 'M_FULL': False}; hist significant cells=0/32 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; 0 NFL prop series in quote_time_log; 1 settled 2026 game |
| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched tickers=0 |
| **Final verdict** | **NO EDGE** | formal cells=48, BH q<=0.05=0, Holm q<=0.05=0 |

## Coverage & Guardrails

- Clean TE receiving-yards rows: 5030 (2023=1330, 2024=1499, 2025=1785, 2026 derived Kalshi=416); real-vig historical rows=4563, 35-65c band rows=4341 across 559 games and 145 ET dates.
- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: []).
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask=0.5308, mean market_p=0.4982, mean vig=0.0326.
- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B=2000 cluster bootstrap by gid and ET date; BH+Holm over all 48 formal cells; Nov 28-29 2026 excluded rows in model panels=0 (historical 2023-2025 calendar Nov 28/29 games retained: 40).
- SQLite opened: none (derived parquet/csv/jsonl only). PBP/participation causal prior EWM (span=8); 2026 week-16 rows use only strictly prior games (PBP 2026 ends week 15; participation 2026 absent, last-2025 team carry-forward).

## Causal TE Feature Audit (nonnull rate)

| Feature | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| team_te_rz_share_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| team_te_in10_share_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| team_te_tgt_share_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| team_te_seam_rate_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| team_12p_rate_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| opp_te_yds_allowed_above_exp_prior | 1.00 | 1.00 | 1.00 | 1.00 |
| opp_te_td_allowed_above_exp_prior | 1.00 | 1.00 | 1.00 | 1.00 |
| opp_te_seam_yds_above_exp_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| opp_lb_light_rate_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| player_te_rz_share_prior | 0.98 | 0.98 | 0.98 | 1.00 |
| player_te_seam_share_prior | 0.98 | 0.98 | 0.98 | 1.00 |
| player_te_deep_share_prior | 0.98 | 0.98 | 0.98 | 1.00 |
| opp_zone_rate_prior | 0.85 | 1.00 | 1.00 | 1.00 |
| te_rz_x_opp_te_td_weak | 0.85 | 1.00 | 1.00 | 1.00 |
| seam_x_opp_lb_weak | 0.83 | 0.98 | 0.98 | 1.00 |
| twelve_x_opp_te_weak | 0.85 | 1.00 | 1.00 | 1.00 |
| te_rz_x_opp_lb_light | 0.85 | 1.00 | 1.00 | 1.00 |
| player_seam_x_team12 | 0.83 | 0.98 | 0.98 | 1.00 |
| player_rz_x_opp_td | 0.98 | 0.98 | 0.98 | 1.00 |

## F1/F2 Out-of-Sample vs `B1_market_close` (anchored logistic, C=0.1)

- `delta = B1 - model`; positive is better. Models: M_PLATT (market logit only), M_CLEAN (clean lags), M_TECORE (+ TE RZ/12p/opp TE allowed), M_FULL (+ creative seam/LB-weak interactions).
- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.

| Fold | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_PLATT | 1f / 1382 | 0.24882 | 0.25187 | -0.00305 | [-0.00789, 0.00151] | 1.000 | [-0.00750, 0.00167] | 1.000 | -0.00615 | 1.000 | -0.00615 | 1.000 |
| F1 | M_CLEAN | 31f / 1382 | 0.24882 | 0.25331 | -0.00448 | [-0.01530, 0.00559] | 1.000 | [-0.01320, 0.00430] | 1.000 | -0.00972 | 1.000 | -0.00972 | 1.000 |
| F1 | M_TECORE | 44f / 1382 | 0.24882 | 0.26234 | -0.01351 | [-0.02769, -0.00006] | 1.000 | [-0.02467, -0.00152] | 1.000 | -0.03174 | 1.000 | -0.03174 | 1.000 |
| F1 | M_FULL | 50f / 1382 | 0.24882 | 0.26380 | -0.01497 | [-0.02982, -0.00036] | 1.000 | [-0.02904, -0.00139] | 1.000 | -0.03800 | 1.000 | -0.03800 | 1.000 |
| F2 | M_PLATT | 1f / 1785 | 0.24976 | 0.25105 | -0.00129 | [-0.00344, 0.00080] | 1.000 | [-0.00361, 0.00082] | 1.000 | -0.00255 | 1.000 | -0.00255 | 1.000 |
| F2 | M_CLEAN | 31f / 1785 | 0.24976 | 0.24936 | 0.00040 | [-0.01058, 0.01162] | 1.000 | [-0.01022, 0.01196] | 1.000 | -0.00016 | 1.000 | -0.00016 | 1.000 |
| F2 | M_TECORE | 44f / 1785 | 0.24976 | 0.25377 | -0.00401 | [-0.01544, 0.00756] | 1.000 | [-0.01454, 0.00765] | 1.000 | -0.01001 | 1.000 | -0.01001 | 1.000 |
| F2 | M_FULL | 50f / 1785 | 0.24976 | 0.25040 | -0.00064 | [-0.01282, 0.01220] | 1.000 | [-0.01057, 0.01017] | 1.000 | -0.00272 | 1.000 | -0.00272 | 1.000 |

### Hidden Lock Selection ROI (post-fee, one contract)

| Fold | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_PLATT | 576 | 0.474 | -11.55% | [-0.2099, -0.0252] | 0.9925 | 1.000 | [-0.1937, -0.0316] | 0.9950 | 1.000 |
| F1 | M_CLEAN | 662 | 0.523 | -4.94% | [-0.1534, 0.0575] | 0.8371 | 1.000 | [-0.1394, 0.0494] | 0.8481 | 1.000 |
| F1 | M_TECORE | 867 | 0.518 | -5.85% | [-0.1614, 0.0457] | 0.8631 | 1.000 | [-0.1402, 0.0349] | 0.8986 | 1.000 |
| F1 | M_FULL | 852 | 0.518 | -5.92% | [-0.1675, 0.0359] | 0.8836 | 1.000 | [-0.1432, 0.0364] | 0.8871 | 1.000 |
| F2 | M_PLATT | 0 | n/a | n/a | n/a | 1.0000 | 1.000 | n/a | 1.0000 | 1.000 |
| F2 | M_CLEAN | 665 | 0.579 | +5.25% | [-0.0692, 0.1748] | 0.2124 | 1.000 | [-0.0699, 0.1912] | 0.2094 | 1.000 |
| F2 | M_TECORE | 689 | 0.567 | +3.11% | [-0.0925, 0.1555] | 0.3083 | 1.000 | [-0.0866, 0.1543] | 0.2894 | 1.000 |
| F2 | M_FULL | 658 | 0.562 | +2.11% | [-0.1157, 0.1575] | 0.3778 | 1.000 | [-0.0829, 0.1445] | 0.3388 | 1.000 |

Formal cells: 48 total (32 B1 metric cells + 16 selection ROI cells); BH q<=0.05=0, Holm q<=0.05=0. Strict F1&F2 both-metric/both-cluster BH pass: False.

## ATTD Diagnostic (No Real Market Baseline Available)

- No real ATTD market prices exist in allowed inputs: `odds_hist.db` NFL prop markets are only receptions/receiving yards/rush yards; clean parquet has no ATTD; `quote_time_log` NFL series are only KXNFLGAME/SPREAD/TOTAL; `results.jsonl` has 0 NFL rows. ATTD is calibration diagnostic only vs train base rate, not B1/real-ask gate-eligible.

| Fold | Train->Test | n train | n test | Train TD rate | Test TD rate | Brier base | Brier mod | dBrier | CI gid | q gid | dLL gid | q gid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | [2023]->2024 | 1188 | 1223 | 0.1347 | 0.1365 | 0.11791 | 0.11840 | -0.00049 | [-0.00631, 0.00532] | 0.583 | 0.00765 | 0.259 |
| F2 | [2023, 2024]->2025 | 2411 | 1287 | 0.1356 | 0.1616 | 0.13617 | 0.12745 | 0.00872 | [0.00358, 0.01381] | 0.001 | 0.03097 | 0.001 |

2026 week-16 HOU_PHI TE ATTD diagnostic rows: 6 (no market prices; illustrative only).

## F3 Dec-2026 Real-Ask Audit & 2026 TE Diagnostic

- Global `quote_time_log`: 2,951,200 rows, 65,198 tickers, 23 ET dates (492 files); global 15+ dates/23k+ legs gate=True.
- NFL in `quote_time_log`: only ['KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLGAME'] (116,534 rows), NFL prop series=[]; `results.jsonl`: 30,799 rows, 30,434 yes/no, 0 NFL rows.
- Derived 2026 Kalshi TE receiving-yards real asks: 416 rows, 5 ET dates ['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28'], 16 games, pregame_ok=416, spread<=0.05 rows=231, band 35-65c rows=114, band+spread rows=78 (16 games).
- **F3 certifiable gate=False**: no 15+ ET-date settled NFL TE prop real-ask panel exists. Only HOU_PHI (2026-12-24) is settled: n=8 band+spread rows, DNP dropped=0, hit=0.375, Brier mid=0.22217, Brier model=0.26740, n_selected=0, ROI selected=n/a (diagnostic only, n<10).

## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)

- `shadow_sim.parquet`: 9,989 rows, sport counts {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, matched 2026 TE tickers=0; `slate_dates_total`=10. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.

## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)

- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks: n=1510, hit_rate=0.5371, brier_model=0.26496, log_loss=0.73141, ece_10bin=0.12039, roi_pre_fee=+1.26%, roi_post_fee=-2.42%, cluster95_gid=[-0.10266, 0.05257].
- Note: frozen evaluator `p_market` was set to executable ask for ROI; its ask-price Brier is not B1_market_close. B1 comparisons are the formal walk-forward cells above.
- `blind_recompute.py` claims path `blind_recompute_claims`: result=**PROMOTE_OK**, n_recomputed=1510, blocks=[], comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')].
- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.

## Limitations

- ATTD has zero real market prices in allowed local inputs; cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.
- F3 NFL TE prop real-ask coverage is only 5 ET dates Dec 24-28 with 1 settled game (HOU_PHI, 8 band+spread rows), not 15+ ET dates; F3 gate cannot certify.
- Participation-derived 12-personnel and LB-light rates exist only 2023-2025; 2026 rows carry forward last 2025 team values, and PBP 2026 ends at week 15 (week-16 rows carry last strictly-prior values).
- shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.
- Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market field is ask-price Brier, not B1_market_close. Formal B1 comparisons are in walk_forward cells.

## Artifacts

- `research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.py`
- `research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.json`
- `research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.md`
- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
