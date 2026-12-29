# FBQ-593: NFL ATTD Custom Stat: Inside-10 Snap-Share vs Touch-Share Divergence, Pre-Snap Alignment/Motion Proxy & Goal-Line Package Specialists (35-70c)

Research only. Zero live wiring. Read-only inputs only. Local Python/NumPy/DuckDB compute.
Generated: 2026-12-25T22:21:54.278762+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` & Kalshi mid on F1 & F2 OOS Brier/log-loss | **False** | B1/ATTD market unavailable (odds_hist TD rows=0; fs_parlay_legs TD rows=0); zero `translated_main_fair` used |
| Positive net-of-fee real-ask ROI on 15+ ET-date Dec-2026 F3 | **False** | KXNFLTD quote_time_log rows=0, results.jsonl KXNFLTD rows=0; only small in-project real-ask sample (n=11, dates=2) |
| Fill-conditional maker AS / ROI | **Not eligible** | shadow_sim rows=9989, NFL rows=0, KXNFLTD rows=0 |
| **Final verdict** | **NO EDGE** | formal cells=344, BH q<=0.05=119, Holm<=0.05=0 |

## 2. Coverage & CoS-064 Guardrails

- Global Dec-2026 F3 coverage: quote_time_log pregame leg-sides=131144 over 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30802 tickers=30802; global gate(15+ dates, 23k+ legs)=True; Nov 28-29 excluded rows=263; ET date joins via America/New_York from UTC timestamps.
- NFL KXNFLTD recorder coverage: quote_time_log KXNFLTD rows=0; NFL series={'KXNFLGAME': 5208, 'KXNFLTOTAL': 49476, 'KXNFLSPREAD': 66922}; results.jsonl NFL rows=0 / KXNFLTD=0; recorder_present=False; **15+ ET-date NFL ATTD F3 gate=False**.
- Real-vig ATTD market check: odds_hist.db NFL markets={'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}; ATTD/touchdown rows=0; fs_parlay_legs NFL rows=82076 / touchdown rows=0; B1_market_close available=False; translated_main_fair rows used=0.
- Panel rows=46875 by season={'2020': 6568, '2021': 6974, '2022': 6928, '2023': 6940, '2024': 6924, '2025': 6984, '2026': 5557}; ATTD rate by season={'2020': 0.1788976857490865, '2021': 0.16102667049039288, '2022': 0.151270207852194, '2023': 0.15129682997118155, '2024': 0.16074523396880416, '2025': 0.15821878579610538, '2026': 0.1612380780996941}; snap match weekly=0.943.
- PBP seasons=['2023', '2024', '2025', '2026']; participation seasons=['2023', '2024', '2025'] (2026 participation parquet absent, so 2026 uses lagged prior 2023-25 participation history only).
- Explicit play-description motion/shift tags are rare (PBP motion_desc_rate 2023=0.0007); pre-snap features are therefore primarily formation/personnel/box alignment and no-huddle proxies (reported transparently).

## 3. Features (strictly lagged, shift(1) EWM prior games only)

- CORE (36): full-field usage/yardage/target shares, snap %, team/opponent TD priors, pregame spread/total/implied total, position dummies.
- I10_TOUCH (11): inside-10 carry/target shares, inside-5 carry share, end-zone target share, divergence vs full-field yardage/touch share.
- SNAP_ROLE/PKG (17): inside-10 snap share vs full-field snaps, goal-line package rate (heavy personnel / under center), pre-snap shotgun/UC/pistol/no-huddle/motion proxies.
- CREATIVE t2735u (14): ix_motion_x_i10touch, ix_nohuddle_x_glpkg, ix_heavy_x_i10snap, ix_uc_x_i5carry, ix_implied_x_divi10, ix_opptd_x_i10touch, ix_rb_x_divi10, ix_snapdiv_x_glpkg, t2735u_gl_vulture_score, t2735u_pkg_specialist, t2735u_div_rank_product, t2735u_motion_role_int, t2735u_opp_rz_x_glpkg, t2735u_td_vs_role.
- Variants: {'CORE': 36, 'I10_TOUCH': 47, 'SNAP_ROLE': 55, 'MOTION_PKG': 64, 'FULL': 78}.

Feature non-null coverage by season (selected):

| Feature | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| i10_touch_share_ewm5 | 0.91 | 0.97 | 0.98 | 0.98 |
| i10_snap_share_ewm5 | 0.88 | 0.96 | 0.97 | 0.82 |
| div_i10_touch_vs_yardage | 0.91 | 0.97 | 0.98 | 0.98 |
| div_i10_snap_vs_yardage | 0.88 | 0.96 | 0.97 | 0.82 |
| gl_package_rate_ewm5 | 0.88 | 0.96 | 0.97 | 0.82 |
| team_motion_proxy_prior | 0.94 | 1.00 | 1.00 | 1.00 |
| team_shotgun_prior | 0.94 | 1.00 | 1.00 | 1.00 |
| team_i10_heavy_prior | 0.93 | 1.00 | 1.00 | 1.00 |

## 4. F1/F2 Walk-Forward OOS (vs position-shrunk base rate; B=2000 gid/date clustered)

B1_market_close and Kalshi mid are unavailable for NFL ATTD, so market deltas are null (not fabricated). `delta = base - model`; positive is better.

| Fold | Variant | n | games | Hit | Brier model | Brier base | dBrier [gid CI] | p | q_BH | LogLoss model | dLL [gid CI] | p | ECE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | CORE | 6770 | 272 | 0.1632 | 0.1186 | 0.1343 | 0.0157 [0.0128, 0.0185] | 0.00050 | 0.0018 | 0.3818 | 0.0545 [0.0463, 0.0632] | 0.00050 | 0.0251 |
| F1 | I10_TOUCH | 6770 | 272 | 0.1632 | 0.1189 | 0.1343 | 0.0154 [0.0126, 0.0183] | 0.00050 | 0.0018 | 0.3825 | 0.0538 [0.0458, 0.0619] | 0.00050 | 0.0251 |
| F1 | SNAP_ROLE | 6770 | 272 | 0.1632 | 0.1186 | 0.1343 | 0.0157 [0.0127, 0.0186] | 0.00050 | 0.0018 | 0.3818 | 0.0545 [0.0463, 0.0627] | 0.00050 | 0.0237 |
| F1 | MOTION_PKG | 6770 | 272 | 0.1632 | 0.1187 | 0.1343 | 0.0155 [0.0125, 0.0183] | 0.00050 | 0.0018 | 0.3822 | 0.0541 [0.0457, 0.0618] | 0.00050 | 0.0218 |
| F1 | FULL | 6770 | 272 | 0.1632 | 0.1189 | 0.1343 | 0.0154 [0.0125, 0.0183] | 0.00050 | 0.0018 | 0.3827 | 0.0536 [0.0457, 0.0618] | 0.00050 | 0.0187 |
| F2 | CORE | 6835 | 272 | 0.1606 | 0.1193 | 0.1333 | 0.0140 [0.0112, 0.0168] | 0.00050 | 0.0018 | 0.3848 | 0.0506 [0.0430, 0.0584] | 0.00050 | 0.0215 |
| F2 | I10_TOUCH | 6835 | 272 | 0.1606 | 0.1194 | 0.1333 | 0.0140 [0.0113, 0.0167] | 0.00050 | 0.0018 | 0.3848 | 0.0507 [0.0429, 0.0590] | 0.00050 | 0.0232 |
| F2 | SNAP_ROLE | 6835 | 272 | 0.1606 | 0.1193 | 0.1333 | 0.0140 [0.0112, 0.0168] | 0.00050 | 0.0018 | 0.3848 | 0.0507 [0.0431, 0.0581] | 0.00050 | 0.0225 |
| F2 | MOTION_PKG | 6835 | 272 | 0.1606 | 0.1194 | 0.1333 | 0.0140 [0.0113, 0.0167] | 0.00050 | 0.0018 | 0.3847 | 0.0508 [0.0430, 0.0584] | 0.00050 | 0.0217 |
| F2 | FULL | 6835 | 272 | 0.1606 | 0.1192 | 0.1333 | 0.0141 [0.0113, 0.0169] | 0.00050 | 0.0018 | 0.3841 | 0.0514 [0.0434, 0.0591] | 0.00050 | 0.0211 |

## 5. Multi-Season Chronological Expanding WF (CORE, 2020/2021->2025)

| Fold | Train seasons | Test | n | games | dBrier vs base [gid CI] | p | dLL vs base [gid CI] | p |
|---|---|---|---|---|---|---|---|---|
| WF2021 | [2020] | 2021 | 6771 | 272 | 0.0124 [0.0097, 0.0150] | 0.00050 | 0.0433 [0.0366, 0.0501] | 0.00050 |
| WF2022 | [2020, 2021] | 2022 | 6776 | 271 | 0.0124 [0.0101, 0.0146] | 0.00050 | 0.0437 [0.0372, 0.0500] | 0.00050 |
| WF2023 | [2020, 2021, 2022] | 2023 | 6788 | 272 | 0.0149 [0.0127, 0.0171] | 0.00050 | 0.0519 [0.0454, 0.0585] | 0.00050 |
| WF2024 | [2020, 2021, 2022, 2023] | 2024 | 6770 | 272 | 0.0159 [0.0136, 0.0184] | 0.00050 | 0.0551 [0.0480, 0.0621] | 0.00050 |
| WF2025 | [2020, 2021, 2022, 2023, 2024] | 2025 | 6835 | 272 | 0.0144 [0.0119, 0.0170] | 0.00050 | 0.0514 [0.0445, 0.0587] | 0.00050 |
| WF2026 | [2020, 2021, 2022, 2023, 2024, 2025] | 2026 | 5423 | 215 | 0.0164 [0.0134, 0.0194] | 0.00050 | 0.0552 [0.0469, 0.0635] | 0.00050 |

## 6. Creative t2735u Univariate WF Tests

- Formal cells total=344; BH q<=0.05=119; Holm<=0.05=0.
- Best main-variant cell: MAIN|F1|SNAP_ROLE|logloss|gid (point=0.0545, CI=[0.0463, 0.0627], p=0.00050, q_BH=0.0018, n=6770).
- Best creative univariate cell: UNI|F1|t2735u_td_vs_role|logloss|gid (point=0.0280, CI=[0.0214, 0.0346], p=0.00050, q_BH=0.0018, n=6770).
- Top 10 formal cells by point delta:
| Cell | Fold | Variant/Feat | Metric | Cluster | n | point | 95% CI | p | q_BH | p_Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| MAIN/F1/SNAP_ROLE/logloss/gid | F1 | SNAP_ROLE | logloss | gid | 6770 | 0.0545 | [0.0463, 0.0627] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/SNAP_ROLE/logloss/date | F1 | SNAP_ROLE | logloss | date | 6770 | 0.0545 | [0.0467, 0.0617] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/CORE/logloss/gid | F1 | CORE | logloss | gid | 6770 | 0.0545 | [0.0463, 0.0632] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/CORE/logloss/date | F1 | CORE | logloss | date | 6770 | 0.0545 | [0.0467, 0.0622] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/MOTION_PKG/logloss/gid | F1 | MOTION_PKG | logloss | gid | 6770 | 0.0541 | [0.0457, 0.0618] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/MOTION_PKG/logloss/date | F1 | MOTION_PKG | logloss | date | 6770 | 0.0541 | [0.0463, 0.0618] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/I10_TOUCH/logloss/gid | F1 | I10_TOUCH | logloss | gid | 6770 | 0.0538 | [0.0458, 0.0619] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/I10_TOUCH/logloss/date | F1 | I10_TOUCH | logloss | date | 6770 | 0.0538 | [0.0459, 0.0616] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/FULL/logloss/gid | F1 | FULL | logloss | gid | 6770 | 0.0536 | [0.0457, 0.0618] | 0.00050 | 0.0018 | 0.17191 |
| MAIN/F1/FULL/logloss/date | F1 | FULL | logloss | date | 6770 | 0.0536 | [0.0455, 0.0618] | 0.00050 | 0.0018 | 0.17191 |

## 7. F3 Dec-2026 Real Kalshi ATTD Asks & Supplementary Real-Ask Diagnostic

- Full 15+ ET-date Dec-2026 real Kalshi ATTD ask panel: **unavailable** (KXNFLTD not captured in `quote_time_log`/`results.jsonl`; NFL series only {'KXNFLGAME': 5208, 'KXNFLTOTAL': 49476, 'KXNFLSPREAD': 66922}).
- In-project real-ask file: `/workspace/master-betting/data/real_bets/kalshi_nfl_td1_2026-11-01_legs.json` rows=11, matched outcomes=11, dates=2; hit=0.5455, mean ask=0.5864, mean ceil fee=0.0200, mean edge=-0.0609, post-fee ROI=-0.1004; band 35-70c n=11. **Non-certifying (n=11, ET dates=2; not 15+ date panel).**

## 8. Maker Fill-Conditional Simulation

- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: total rows=9989, dates=10, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, KXNFLTD rows=0; available=False. No maker ROI / |Delta_AS| claim is made.

## 9. Verification (frozen_evaluator + blind_recompute)

- p_market column is fold-train position-shrunk base-rate baseline (NOT a tradeable price; B1_market_close/Kalshi mid unavailable for NFL ATTD). ROI fields are NOT claimable; only calibration (n, hit_rate, brier_model, log_loss) is verified.
- frozen_evaluator rows=6835 metrics={'n': 6835, 'n_priced': 6835, 'hit_rate': 0.1606437454279444, 'brier_model': 0.11922477640526902, 'brier_market': 0.1333265019572876, 'log_loss': 0.3840863479548222, 'ece_10bin': 0.021088384677822532}; blind_recompute=PROMOTE_OK; temp prediction dumps deleted.

## 10. Diagnosis / Next Hypothesis

- No historical real-vig ATTD market exists in `odds_hist.db` or `fs_parlay_legs.parquet`, so B1_market_close cannot be computed on F1/F2.
- KXNFLTD is absent from `quote_time_log` and `results.jsonl`; only 11 in-project real Kalshi ATTD asks (2 ET slate dates 2026-11-01..02) exist, so the 15+ ET-date F3 gate fails.
- `shadow_sim.parquet` has 0 NFL rows, so fill-conditional maker adverse-selection simulation is not estimable.
- Next: restore KXNFLTD capture into `quote_time_log`/`results.jsonl` across 15+ ET dates and add historical real-vig ATTD closing prices so the mandatory B1/Kalshi-mid and F3 taker/maker gates can be tested.

## 11. Artifacts
- Script: `fbq593_nfl_attd_rz_snap_vs_touch_divergence_motion_vultures.py`
- Metrics: `fbq593_nfl_attd_rz_snap_vs_touch_divergence_motion_vultures.json`
- Report: `fbq593_nfl_attd_rz_snap_vs_touch_divergence_motion_vultures.md`
- No raw prediction dump kept (not an EDGE winner).
