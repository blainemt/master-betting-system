# FBQ-542: NFL T-90 Game-Day Inactive Shock — Opponent Run-Stuffer (NT/DT/MLB) & Shadow-CB1 Scratches -> RB1 Rush-Yds, Goal-Line ATTD & WR1 Rec-Yds YES (35-70c)

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_PLATT': False, 'M_CLEAN': False, 'M_SHOCK': False, 'M_FULL': False, 'M_LGBM': False, 'M_HURDLE': False}; hist significant cells=0/96 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; 0 NFL prop series in quote_time_log; 1 settled 2026 game |
| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched tickers=0 |
| **Final verdict** | **NO EDGE** | formal cells=144, BH q<=0.05=0, Holm q<=0.05=0 |

## Coverage & Guardrails

- Panel rows: 8530 (RB1 rush=4194, WR1 rec=4336); historical real-vig rows=8294, 35-70c band rows=7944 across 560 games and 145 ET dates.
- Band by season|target: {'2023|rb1_rush': 1107, '2023|wr1_rec': 1176, '2024|rb1_rush': 1264, '2024|wr1_rec': 1308, '2025|rb1_rush': 1534, '2025|wr1_rec': 1555}.
- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: []).
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap in all folds/targets. Band mean ask=0.5338, mean market_p=0.5009, mean vig=0.0329.
- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B=2000 cluster bootstrap by gid and ET date; BH+Holm over all formal cells; Nov 28-29 2026 excluded (model-panel rows=0). Historical 2023-2025 calendar Nov 28/29 games retained.
- SQLite opened: none (derived parquet/csv only). Shock proxy validated against 2026 roster INA: {'roster_ina_rows_2026_wk1_15': 2798, 'roster_ina_rows_with_defense_snaps': 0, 'note': '2026 roster_weekly INA players essentially absent from snap counts; snap absence is a consistent proxy.'}.
- Feature coverage by season: {"2023": {"opp_rs_scratch_share": 1.0, "opp_cb1_scratch": 1.0, "opp_rs_expected_cnt": 1.0, "opp_rush_epa_pa_prior": 0.8571428571428571, "opp_pass_epa_pd_prior": 0.8571428571428571, "opp_box_mean_prior": 0.8571428571428571, "shock_known_rate": 1.0}, "2024": {"opp_rs_scratch_share": 1.0, "opp_cb1_scratch": 1.0, "opp_rs_expected_cnt": 1.0, "opp_rush_epa_pa_prior": 1.0, "opp_pass_epa_pd_prior": 1.0, "opp_box_mean_prior": 1.0, "shock_known_rate": 1.0}, "2025": {"opp_rs_scratch_share": 1.0, "opp_cb1_scratch": 1.0, "opp_rs_expected_cnt": 1.0, "opp_rush_epa_pa_prior": 1.0, "opp_pass_epa_pd_prior": 1.0, "opp_box_mean_prior": 1.0, "shock_known_rate": 1.0}, "2026": {"opp_rs_scratch_share": 1.0, "opp_cb1_scratch": 1.0, "opp_rs_expected_cnt": 1.0, "opp_rush_epa_pa_prior": 0.0, "opp_pass_epa_pd_prior": 0.0, "opp_box_mean_prior": 0.0, "shock_known_rate": 0.0}}.

## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c Hidden Locks)

- `delta = B1 - model`; positive is better. Models: M_PLATT (market logit only), M_CLEAN (clean lags), M_SHOCK (+ T-90 defensive scratch features + prior defensive matchup), M_FULL (+ creative t2735u interactions), M_LGBM (anchored LightGBM over logit market), M_HURDLE (Hurdle-Gamma residual over logit market).
- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.

| Fold | Target | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | rb1_rush | M_PLATT | 1264 | 0.24899 | 0.24889 | +0.00010 | [-0.00025, 0.00046] | 1.000 | [-0.00029, 0.00046] | 1.000 | +0.00020 | 1.000 | +0.00020 | 1.000 |
| F1 | rb1_rush | M_CLEAN | 1264 | 0.24899 | 0.26383 | -0.01484 | [-0.02543, -0.00425] | 1.000 | [-0.02715, -0.00234] | 1.000 | -0.03230 | 1.000 | -0.03230 | 1.000 |
| F1 | rb1_rush | M_SHOCK | 1264 | 0.24899 | 0.27815 | -0.02916 | [-0.04471, -0.01397] | 1.000 | [-0.04498, -0.01281] | 1.000 | -0.06500 | 1.000 | -0.06500 | 1.000 |
| F1 | rb1_rush | M_FULL | 1264 | 0.24899 | 0.28668 | -0.03769 | [-0.05638, -0.02022] | 1.000 | [-0.05599, -0.01711] | 1.000 | -0.09219 | 1.000 | -0.09219 | 1.000 |
| F1 | rb1_rush | M_LGBM | 1264 | 0.24899 | 0.26309 | -0.01410 | [-0.02789, -0.00091] | 1.000 | [-0.02880, 0.00128] | 1.000 | -0.03001 | 1.000 | -0.03001 | 1.000 |
| F1 | rb1_rush | M_HURDLE | 1264 | 0.24899 | 0.40330 | -0.15431 | [-0.19467, -0.11323] | 1.000 | [-0.19897, -0.11011] | 1.000 | -1.15954 | 1.000 | -1.15954 | 1.000 |
| F1 | wr1_rec | M_PLATT | 1308 | 0.24901 | 0.24935 | -0.00035 | [-0.00143, 0.00076] | 1.000 | [-0.00142, 0.00078] | 1.000 | -0.00074 | 1.000 | -0.00074 | 1.000 |
| F1 | wr1_rec | M_CLEAN | 1308 | 0.24901 | 0.26257 | -0.01357 | [-0.02445, -0.00270] | 1.000 | [-0.02423, -0.00281] | 1.000 | -0.02857 | 1.000 | -0.02857 | 1.000 |
| F1 | wr1_rec | M_SHOCK | 1308 | 0.24901 | 0.27173 | -0.02272 | [-0.03743, -0.00849] | 1.000 | [-0.03764, -0.00746] | 1.000 | -0.05044 | 1.000 | -0.05044 | 1.000 |
| F1 | wr1_rec | M_FULL | 1308 | 0.24901 | 0.27901 | -0.03000 | [-0.04588, -0.01377] | 1.000 | [-0.04516, -0.01510] | 1.000 | -0.07183 | 1.000 | -0.07183 | 1.000 |
| F1 | wr1_rec | M_LGBM | 1308 | 0.24901 | 0.26885 | -0.01985 | [-0.03642, -0.00462] | 1.000 | [-0.03809, -0.00375] | 1.000 | -0.04234 | 1.000 | -0.04234 | 1.000 |
| F1 | wr1_rec | M_HURDLE | 1308 | 0.24901 | 0.40812 | -0.15911 | [-0.19693, -0.12133] | 1.000 | [-0.19779, -0.11776] | 1.000 | -0.91609 | 1.000 | -0.91609 | 1.000 |
| F2 | rb1_rush | M_PLATT | 1534 | 0.25037 | 0.25051 | -0.00014 | [-0.00057, 0.00031] | 1.000 | [-0.00057, 0.00031] | 1.000 | -0.00028 | 1.000 | -0.00028 | 1.000 |
| F2 | rb1_rush | M_CLEAN | 1534 | 0.25037 | 0.25526 | -0.00489 | [-0.01557, 0.00544] | 1.000 | [-0.01447, 0.00440] | 1.000 | -0.01080 | 1.000 | -0.01080 | 1.000 |
| F2 | rb1_rush | M_SHOCK | 1534 | 0.25037 | 0.26673 | -0.01636 | [-0.03062, -0.00267] | 1.000 | [-0.02821, -0.00511] | 1.000 | -0.03744 | 1.000 | -0.03744 | 1.000 |
| F2 | rb1_rush | M_FULL | 1534 | 0.25037 | 0.26911 | -0.01875 | [-0.03318, -0.00486] | 1.000 | [-0.02964, -0.00894] | 1.000 | -0.04294 | 1.000 | -0.04294 | 1.000 |
| F2 | rb1_rush | M_LGBM | 1534 | 0.25037 | 0.27337 | -0.02301 | [-0.03528, -0.01136] | 1.000 | [-0.03489, -0.01127] | 1.000 | -0.04841 | 1.000 | -0.04841 | 1.000 |
| F2 | rb1_rush | M_HURDLE | 1534 | 0.25037 | 0.36106 | -0.11069 | [-0.14717, -0.07428] | 1.000 | [-0.15117, -0.07703] | 1.000 | -0.69415 | 1.000 | -0.69415 | 1.000 |
| F2 | wr1_rec | M_PLATT | 1555 | 0.24951 | 0.25062 | -0.00111 | [-0.00175, -0.00043] | 1.000 | [-0.00172, -0.00047] | 1.000 | -0.00223 | 1.000 | -0.00223 | 1.000 |
| F2 | wr1_rec | M_CLEAN | 1555 | 0.24951 | 0.26021 | -0.01070 | [-0.02092, -0.00056] | 1.000 | [-0.02021, -0.00067] | 1.000 | -0.02237 | 1.000 | -0.02237 | 1.000 |
| F2 | wr1_rec | M_SHOCK | 1555 | 0.24951 | 0.26122 | -0.01171 | [-0.02439, 0.00070] | 1.000 | [-0.02651, 0.00187] | 1.000 | -0.02672 | 1.000 | -0.02672 | 1.000 |
| F2 | wr1_rec | M_FULL | 1555 | 0.24951 | 0.26327 | -0.01377 | [-0.02733, -0.00029] | 1.000 | [-0.02927, 0.00140] | 1.000 | -0.03101 | 1.000 | -0.03101 | 1.000 |
| F2 | wr1_rec | M_LGBM | 1555 | 0.24951 | 0.27892 | -0.02942 | [-0.04109, -0.01778] | 1.000 | [-0.03935, -0.01991] | 1.000 | -0.06093 | 1.000 | -0.06093 | 1.000 |
| F2 | wr1_rec | M_HURDLE | 1555 | 0.24951 | 0.41070 | -0.16119 | [-0.19992, -0.12292] | 1.000 | [-0.19650, -0.12543] | 1.000 | -0.98312 | 1.000 | -0.98312 | 1.000 |

### Hidden Lock Selection ROI (post-fee, one contract)

| Fold | Target | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | rb1_rush | M_PLATT | 0 | n/a | n/a | [n/a, n/a] | 1.0000 | 1.000 | [n/a, n/a] | 1.0000 | 1.000 |
| F1 | rb1_rush | M_CLEAN | 307 | 0.502 | -8.67% | [-25.67%, +7.92%] | 0.8431 | 1.000 | [-27.17%, +8.69%] | 0.8211 | 1.000 |
| F1 | rb1_rush | M_SHOCK | 618 | 0.490 | -11.02% | [-22.91%, +1.70%] | 0.9485 | 1.000 | [-24.31%, +3.34%] | 0.9400 | 1.000 |
| F1 | rb1_rush | M_FULL | 646 | 0.495 | -10.15% | [-22.95%, +2.76%] | 0.9430 | 1.000 | [-25.53%, +4.96%] | 0.9075 | 1.000 |
| F1 | rb1_rush | M_LGBM | 1199 | 0.523 | -5.30% | [-14.38%, +3.61%] | 0.8701 | 1.000 | [-15.49%, +4.48%] | 0.8461 | 1.000 |
| F1 | rb1_rush | M_HURDLE | 362 | 0.533 | -3.53% | [-18.90%, +12.57%] | 0.6377 | 1.000 | [-20.95%, +12.43%] | 0.6537 | 1.000 |
| F1 | wr1_rec | M_PLATT | 35 | 0.314 | -26.25% | [-60.25%, +10.49%] | 0.9115 | 1.000 | [-57.57%, +9.63%] | 0.9325 | 1.000 |
| F1 | wr1_rec | M_CLEAN | 511 | 0.497 | -9.74% | [-23.61%, +4.33%] | 0.9150 | 1.000 | [-22.38%, +2.77%] | 0.9355 | 1.000 |
| F1 | wr1_rec | M_SHOCK | 619 | 0.502 | -9.41% | [-22.10%, +3.84%] | 0.9095 | 1.000 | [-22.85%, +4.34%] | 0.9165 | 1.000 |
| F1 | wr1_rec | M_FULL | 620 | 0.505 | -8.97% | [-22.36%, +4.54%] | 0.9055 | 1.000 | [-22.91%, +5.12%] | 0.8851 | 1.000 |
| F1 | wr1_rec | M_LGBM | 1277 | 0.504 | -9.37% | [-19.22%, +0.13%] | 0.9735 | 1.000 | [-20.91%, +1.78%] | 0.9515 | 1.000 |
| F1 | wr1_rec | M_HURDLE | 611 | 0.486 | -12.82% | [-25.79%, -0.38%] | 0.9775 | 1.000 | [-26.52%, +2.67%] | 0.9515 | 1.000 |
| F2 | rb1_rush | M_PLATT | 0 | n/a | n/a | [n/a, n/a] | 1.0000 | 1.000 | [n/a, n/a] | 1.0000 | 1.000 |
| F2 | rb1_rush | M_CLEAN | 558 | 0.502 | -9.49% | [-22.81%, +4.61%] | 0.9095 | 1.000 | [-19.29%, +2.53%] | 0.9425 | 1.000 |
| F2 | rb1_rush | M_SHOCK | 496 | 0.494 | -10.90% | [-26.23%, +3.82%] | 0.9190 | 1.000 | [-26.17%, +3.61%] | 0.9435 | 1.000 |
| F2 | rb1_rush | M_FULL | 509 | 0.483 | -12.82% | [-27.08%, +1.94%] | 0.9585 | 1.000 | [-26.58%, +1.95%] | 0.9515 | 1.000 |
| F2 | rb1_rush | M_LGBM | 1500 | 0.490 | -11.63% | [-20.19%, -3.10%] | 0.9975 | 1.000 | [-20.48%, -2.64%] | 0.9960 | 1.000 |
| F2 | rb1_rush | M_HURDLE | 645 | 0.530 | -4.44% | [-17.81%, +10.09%] | 0.7256 | 1.000 | [-17.70%, +9.13%] | 0.7211 | 1.000 |
| F2 | wr1_rec | M_PLATT | 1 | 0.000 | -100.00% | [-100.00%, -100.00%] | 1.0000 | 1.000 | [-100.00%, -100.00%] | 1.0000 | 1.000 |
| F2 | wr1_rec | M_CLEAN | 565 | 0.444 | -20.06% | [-34.61%, -4.59%] | 0.9950 | 1.000 | [-34.16%, -6.28%] | 0.9985 | 1.000 |
| F2 | wr1_rec | M_SHOCK | 421 | 0.470 | -15.35% | [-32.20%, +2.21%] | 0.9615 | 1.000 | [-28.66%, -2.36%] | 0.9860 | 1.000 |
| F2 | wr1_rec | M_FULL | 437 | 0.430 | -22.60% | [-39.15%, -5.63%] | 0.9965 | 1.000 | [-35.06%, -10.71%] | 0.9995 | 1.000 |
| F2 | wr1_rec | M_LGBM | 1506 | 0.443 | -20.33% | [-28.79%, -11.60%] | 1.0000 | 1.000 | [-28.29%, -12.43%] | 1.0000 | 1.000 |
| F2 | wr1_rec | M_HURDLE | 509 | 0.377 | -32.13% | [-48.59%, -15.32%] | 1.0000 | 1.000 | [-46.01%, -19.39%] | 1.0000 | 1.000 |

Formal cells: 144 total (hist_b1 + selection_roi); BH q<=0.05=0, Holm q<=0.05=0. Strict F1&F2 both-target/both-metric/both-cluster BH pass: False.

## Goal-Line RB ATTD Diagnostic (No Real Market Baseline Available)

- No real ATTD market prices exist in allowed inputs (odds_hist NFL props are only rec yds/receptions/rush yds; clean parquet has no ATTD; quote_time_log NFL series are only KXNFLGAME/SPREAD/TOTAL; results.jsonl has 0 NFL rows). ATTD is diagnostic vs train base rate only; never a B1_market_close claim.
- F1: train n=452 test n=521 train TD rate=0.3982 test TD rate=0.4203 Brier base=0.24414 model=0.23830 dBrier=0.00584 dLL=0.00641.
- F2: train n=973 test n=527 train TD rate=0.4101 test TD rate=0.4137 Brier base=0.24256 model=0.23061 dBrier=0.01195 dLL=0.02580.
- ATTD diagnostic cells with BH q<=0.05 and CI>0: 4 of 8 (not gate-eligible). 2026 week-16 HOU_PHI goal-line RB rows: 2.

## F3 Dec-2026 Real-Ask Audit & 2026 RB1/WR1 Diagnostic

- Global `quote_time_log`: 2,951,200 rows, 65,198 tickers, 23 ET dates (492 files); excl Nov 28-29: 2,951,200 rows/23 ET dates.
- NFL in `quote_time_log`: series ['KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLGAME'] (116,534 rows), NFL prop series=[]; `results.jsonl`: 30,799 rows, 30,434 yes/no, 0 NFL rows (nfl_ticker_rows=0).
- Derived 2026 Kalshi RB1/WR1 real asks: 44 rows, 1 ET dates ['2026-12-24'], 1 games, pregame_ok=44, spread<=0.05 rows=44, band 35-70c rows=13, band+spread rows=13 (1 games).
- **F3 certifiable gate=False**: no 15+ ET-date settled NFL RB1/WR1 prop real-ask panel exists. Settled HOU_PHI (2026-12-24) diagnostic: n=13, hit=0.462, Brier mid=0.21418, Brier model=0.24513, n_selected=0, ROI selected=n/a (diagnostic only, n small).

## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)

- `shadow_sim.parquet`: 9989 rows, sport counts {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, matched 2026 target tickers=0; `slate_dates_total`=10. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.

## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)

- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks: n=2212, hit_rate=0.4824, brier_model=0.28578, log_loss=0.77730, ece_10bin=0.18054, roi_pre_fee=-9.64%, roi_post_fee=-12.90%, cluster95_gid=[-0.19922986714039723, -0.05801822796641865].
- `blind_recompute.py` claims path `blind_recompute_claims`: result=**PROMOTE_OK**, n_recomputed=2212, blocks=[], comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')].
- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.

## Limitations

- ATTD has zero real market prices in allowed local inputs; cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.
- No timestamped T-90 inactive feed exists for 2023-2025 seasons in allowed local inputs; game-day defensive scratches are proxied by expected-starter absence from current-game snap counts (zero defensive snaps). 2026 roster INA weeks 1-15 validate the proxy (INA players have zero defensive snaps).
- Shadow-CB1 is proxied by the defense's top prior CB by defensive snap share; no player-level shadow coverage assignment data exists locally.
- F3 NFL RB1/WR1 prop real-ask coverage is only 5 ET dates Dec 24-28 (16 games) with 1 settled game (HOU_PHI), not 15+ ET dates; quote_time_log has 0 NFL player-prop series and results.jsonl has 0 NFL rows. F3 gate cannot certify.
- 2026 week-16 rows have no current-game snap-count/inactive realization; shock features are 0/unknown for 2026 (shock_known=0).
- shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.
- Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market field is ask-price Brier, not B1_market_close. Formal B1 comparisons are in walk_forward cells.

## Artifacts

- `research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.py`
- `research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.json`
- `research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.md`
- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
