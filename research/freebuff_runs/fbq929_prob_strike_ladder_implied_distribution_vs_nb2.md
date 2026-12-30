# FBQ-929: Kalshi player-prop strike-ladder implied distribution vs fitted NB2/ZINB

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE FIX=False)

**Confidence:** high against EDGE on the available Dec-2026 fixed-split sample; medium overall because the fixed split has only 12 settled ET test dates (<15 gate) and multi-season Kalshi strike ladders are unavailable

## Strongest counterargument first (and what the data say)

Kalshi strike ladders are set from sportsbooks that already model player-count dispersion; any upper-tail probability gap is small (+1.0 to +2.0pp at market p<=0.20), the tail rungs carry wider spreads, and the exact ceil taker fee at ~0.12-0.40 asks consumes more than the gap. Data confirm this: the pre-registered top-strike tail-gap rule has fee-adjusted ROI -2.06% with CI including 0 (game [-8.87%, +4.51%], date [-8.23%, +4.34%]) and the pure NB2/ZINB model loses to both Kalshi mid and B1 close on Brier and log-loss.

## Why it missed and next branches

Three reasons: (1) fee + half-spread exceed the measured tail-shape gap: upper-tail gap p_model-p_mid is +1.02pp (p_mkt<=0.05), +1.95pp (0.05-0.10), +1.31pp (0.10-0.20), but asks sit ~1-2c above mid and exact taker fees add ~1-2c, so pre-fee edge is not tradeable at taker asks; (2) the pure per-player NB2/ZINB mean error is large (Brier delta vs Kalshi mid +0.0105 NB2, +0.0195 ZINB; log-loss +0.0299 / +0.0526) and even the market-anchored shape models do not beat Kalshi mid on Brier/log-loss (anchored ZINB vs B1 close is only marginal, CI includes 0); (3) the fixed Dec-2026 Kalshi test split has only 12 settled ET dates (<15 gate), and the train-selected gap threshold (0.15, train ROI +9.9%) reverses OOS (test ROI -6.77%).

- (A) Maker-side tail entry: test a limit bid at the high-strike bid (not taker ask) using the empirical fill-conditional adverse-selection simulator on fbq404_work/shadow_sim.parquet (FBQ-400 maker_fill_simulator) and a >=15 ET-date forward ladder panel; no maker-ROI claim is made in this study.
- (B) Cross-book tail-shape divergence: extend the sharp_event_odds alternate-line book ladder (NBA points/rebounds/assists/threes, 11 ET dates Dec 15-26) to a longer forward panel and test Kalshi-minus-book tail curvature after de-vigging, plus a dispersion-shrunk NB2 fit with minutes/usage regime adjustment; target >=15 dates and lower execution cost.

## 1. Data, fixed split, and guardrails

- Fixed split: historical seasons walk-forward (expanding train seasons < test season; NBA 2023-24..2025-26; NHL 2023-24..2026-27 where data exists). Dec-2026 Kalshi: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date in `kalshi_pregame_snapshots.parquet` (2026-12-26; **12 test ET dates < 15-date EDGE gate**). No game overlap between train and test; no Nov 28-29 rows fitted (excluded globally).
- F3 coverage audit (`quote_time_log` + `results.jsonl`, Dec-2026): ET dates=22, tickers=33724, ticker-sides/legs=1428421, games=850, date range=2026-12-03 00:00:00..2026-12-27 00:00:00, gate(15+ dates, 23k+ legs)=True.
- Input row counts verified read-only: kalshi_pregame_snapshots=3028906, sharp_event_odds=5442994, quote_time_log files=600, results.jsonl rows=34399, nba_box_player_games=6579, nhl_box_player_games=17712, hist_nba_panel=73146, box_compact=90951, nhl_box_history=161297, fs_nhl_contracts=14298, odds_hist events=7275, prop_lines=689912, multiline player-event-book groups=10410.
- Guardrail 1 (no zero-vig synthetic asks): `translated_main_fair` not used anywhere (0 rows). Dec-2026 ROI uses real Kalshi yes/no asks from paired snapshots; historical diagnostic uses real-vig consensus_main-derived `yes_ask`/`no_ask` from the verified FBQ-795 `hist_panel.parquet`; exact taker fee `ceil(7*p*(1-p)-1e-12)/100`; spread <= 0.05; DNP excluded.
- Guardrail 2 (ET slate dates + full F3): all quote/game timestamps converted to America/New_York ET `slate_date` before joining box dates; NBA box-vs-Kalshi slate date agreement=1.0; F3 gate passes (22 ET dates, 33,724 tickers, 1,428,421 legs).
- Guardrail 3 (maker claims): none made; no maker ROI/EDGE claim; FBQ-400 fill simulator not invoked (taker-only study).
- Read-only constraints: SQLite touched only `data/odds_hist.db` with `?mode=ro` (counts only); `shadow_quotes.db`/master.db/pm.db/snapshots.db untouched; no recorders/live processes touched; no recursive grep over data/; no git commit/push.

## 2. Strike-ladder construction and monotonicity

- Paired pregame YES/NO snapshot tickers: 31081; distinct ladders (series|game|player): 8732; dates: 20 (2026-12-03..2026-12-26); line == strike-0.5 max abs diff = 0.0.
- Player pid match: NBA 100.00%, NHL 85.90% (NHL unmatched excluded; treated as DNP/unmatched). Box-match rate: NBA 97.26%, NHL 82.36%.
- Box-matched non-DNP panel rows: 29350; excluded DNP rows: 287; excluded unmatched box rows: 1731. Box `y=actual>=strike` vs `results.jsonl` finalized yes/no on overlap n=17528: agreement=0.99966.

| Strikes per ladder | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| Ladders | 60 | 1541 | 2597 | 2617 | 1822 | 95 |

| Monotonicity (>=2 strikes) | Ladders | Monotone fraction | Violating | Mean max violation |
|---|---:|---:|---:|---:|
| mid | 8672 | 0.9970 | 26 | 0.0850 |
| yes ask | 8672 | 0.9935 | 56 | 0.0979 |
| yes bid | 8672 | 0.9980 | 17 | 0.0441 |

Panel rows by series: KXNBA3PT=6759, KXNBAAST=5164, KXNBAPTS=6001, KXNBAREB=6564, KXNHLPTS=4862. Panel ET dates by series: KXNBA3PT=19, KXNBAAST=19, KXNBAPTS=19, KXNBAREB=19, KXNHLPTS=15.
Fixed split dates: train ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']; test ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'] (**test_date_count=12**).

## 3. Walk-forward NB2/ZINB fits and tail shape

- Dec-2026 pure per-player MLE fits (window=most recent 80 played games strictly before test start 2026-12-11, min 5 games, pooled fallback): NBA players/series {'KXNBAPTS': 866, 'KXNBAREB': 866, 'KXNBAAST': 866, 'KXNBA3PT': 866}; NHL players 1251; panel prediction coverage=1.0000, pooled-fallback share=0.00041; train rows=9672, test rows=19678.
- Anchored-shape models solve μ so the ladder rung closest to market 0.5 matches Kalshi mid, retaining player α (NB2) or α/π (ZINB), isolating tail shape from level.

### Dec-2026 test tail-shape by market-implied probability bucket

| Bucket (p_mkt) | n | Dates | Mean p_mkt | Mean p_nb2 | Hit rate | Gap nb2 (p_mod-p_mkt) | Date-cluster 95% CI | p (date) | Anchored nb2 gap |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| (-0.002, 0.05] | 1896 | 12 | 0.031 | 0.041 | 0.025 | 0.0102 | [0.0078, 0.0117] | 0.0020 | 0.0100 |
| (0.05, 0.1] | 2176 | 12 | 0.072 | 0.092 | 0.063 | 0.0195 | [0.0142, 0.0228] | 0.0020 | 0.0186 |
| (0.1, 0.2] | 3309 | 12 | 0.145 | 0.159 | 0.146 | 0.0131 | [0.0072, 0.0174] | 0.0020 | 0.0184 |
| (0.2, 0.4] | 3729 | 12 | 0.296 | 0.294 | 0.282 | -0.0015 | [-0.0109, 0.0051] | 0.7253 | 0.0092 |
| (0.4, 1.001] | 8568 | 12 | 0.677 | 0.651 | 0.679 | -0.0264 | [-0.0373, -0.0182] | 0.0020 | -0.0014 |

- Top-strike rungs (rank_top=1, ladder>=2): n=5484, dates=12, games=135, mean p_mkt=0.385, mean p_nb2=0.378, hit=0.381, gap nb2=-0.0068 date CI [-0.0135, -0.0019], p=0.0060; anchored nb2 gap=0.0073 CI [0.0059, 0.0084].
- Spread<=0.05 test subset top-strike: n=5213, gap nb2=-0.0065 CI [-0.0136, -0.0017].
- Train (2026-12-03..10) confirmation: top-strike gap nb2=-0.0016 CI [-0.0062, 0.0012]; upper buckets (<=0.05 / 0.05-0.1 / 0.1-0.2) gaps: 0.0092, 0.0141, 0.0102.

### Ladder-implied NB2 dispersion vs player fitted dispersion (Dec-2026 test, ladders>=2 with shape fit)

n ladders=4659; mean α_ladder=0.1142 vs mean α_player=0.1688; mean diff (ladder-player)=-0.0546, game-cluster CI [-0.0654, -0.0428], date-cluster CI [-0.0707, -0.0437], p_date=0.0020; share α_ladder<α_player=0.557. Lower implied α = thinner ladder upper tail than player box-score NB2.

| Series | n ladders | Mean α ladder | Mean α player | Mean diff | Share ladder<player |
|---|---:|---:|---:|---:|---:|
| KXNBA3PT | 984 | 0.1670 | 0.2230 | -0.0560 | 0.517 |
| KXNBAAST | 1037 | 0.0771 | 0.1238 | -0.0467 | 0.554 |
| KXNBAPTS | 1166 | 0.1667 | 0.2635 | -0.0968 | 0.724 |
| KXNBAREB | 1139 | 0.0680 | 0.0949 | -0.0269 | 0.511 |
| KXNHLPTS | 333 | 0.0482 | 0.0697 | -0.0215 | 0.261 |

### Historical seasonal tail shape (NBA consensus_main; NHL player_points)

| Fold | League | n | Dates | Mean gap nb2 | Date CI | p (date) | Tail bucket p<=0.35 gap (CI) | Highest bucket gap |
|---|---|---:|---:|---:|---|---:|---|---:|
| F1 | NBA | 25016 | 161 | -0.0641 | [-0.0708, -0.0576] | 0.0020 | 0.0203 ([0.0029, 0.0370]) | -0.0232 |
| F2 | NBA | 23548 | 159 | -0.0650 | [-0.0698, -0.0598] | 0.0020 | -0.0118 ([-0.0281, 0.0052]) | -0.0117 |
| F1 | NHL | 1497 | 95 | -0.0199 | [-0.0260, -0.0142] | 0.0020 | 0.0066 ([-0.0078, 0.0200]) | -0.0036 |
| F2 | NHL | 1552 | 91 | -0.0304 | [-0.0351, -0.0257] | 0.0020 | -0.0114 ([-0.0209, -0.0007]) | -0.0174 |
| F3 | NHL | 2241 | 14 | -0.0149 | [-0.0181, -0.0116] | 0.0020 | -0.0157 ([-0.0239, -0.0096]) | 0.0042 |

## 4. Dec-2026 fixed-split proper scores (Brier / log-loss)

Universe: test rows with Kalshi yes spread<=0.05 and 0.02<p<0.98. Delta = model loss minus base loss (positive = model worse). Date-cluster 95% CI and two-sided p; BH/Holm across all 48 proper-score cells.

| Cell | Model | Metric | n | Dates | Base loss | Model loss | Delta | Date CI | p | q(BH) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| dec_test_vs_kalshi_mid | p_model_nb2 | brier | 18486 | 12 | 0.15224 | 0.16279 | 0.01054 | [0.00876, 0.01296] | 0.0020 | 0.003 |
| dec_test_vs_kalshi_mid | p_model_nb2 | logloss | 18486 | 12 | 0.46672 | 0.49659 | 0.02988 | [0.02502, 0.03679] | 0.0020 | 0.003 |
| dec_test_vs_kalshi_mid | p_model_zinb | brier | 18486 | 12 | 0.15224 | 0.17175 | 0.01950 | [0.01562, 0.02449] | 0.0020 | 0.003 |
| dec_test_vs_kalshi_mid | p_model_zinb | logloss | 18486 | 12 | 0.46672 | 0.51929 | 0.05258 | [0.04237, 0.06505] | 0.0020 | 0.003 |
| dec_test_vs_kalshi_mid | p_anch_nb2 | brier | 18486 | 12 | 0.15224 | 0.15320 | 0.00096 | [0.00049, 0.00138] | 0.0020 | 0.003 |
| dec_test_vs_kalshi_mid | p_anch_nb2 | logloss | 18486 | 12 | 0.46672 | 0.47040 | 0.00369 | [0.00241, 0.00472] | 0.0020 | 0.003 |
| dec_test_vs_kalshi_mid | p_anch_zinb | brier | 18486 | 12 | 0.15224 | 0.15255 | 0.00031 | [-0.00005, 0.00066] | 0.0979 | 0.117 |
| dec_test_vs_kalshi_mid | p_anch_zinb | logloss | 18486 | 12 | 0.46672 | 0.46815 | 0.00143 | [0.00006, 0.00254] | 0.0420 | 0.052 |
| dec_test_vs_b1_close | p_model_nb2 | brier | 12845 | 8 | 0.15788 | 0.16922 | 0.01134 | [0.00902, 0.01541] | 0.0020 | 0.003 |
| dec_test_vs_b1_close | p_model_nb2 | logloss | 12845 | 8 | 0.48203 | 0.51244 | 0.03041 | [0.02372, 0.04204] | 0.0020 | 0.003 |
| dec_test_vs_b1_close | p_model_zinb | brier | 12845 | 8 | 0.15788 | 0.17377 | 0.01589 | [0.01240, 0.02075] | 0.0020 | 0.003 |
| dec_test_vs_b1_close | p_model_zinb | logloss | 12845 | 8 | 0.48203 | 0.52388 | 0.04185 | [0.03315, 0.05373] | 0.0020 | 0.003 |
| dec_test_vs_b1_close | p_anch_nb2 | brier | 12845 | 8 | 0.15788 | 0.15868 | 0.00080 | [0.00035, 0.00132] | 0.0020 | 0.003 |
| dec_test_vs_b1_close | p_anch_nb2 | logloss | 12845 | 8 | 0.48203 | 0.48389 | 0.00186 | [0.00026, 0.00373] | 0.0360 | 0.045 |
| dec_test_vs_b1_close | p_anch_zinb | brier | 12845 | 8 | 0.15788 | 0.15779 | -0.00009 | [-0.00057, 0.00032] | 0.6613 | 0.682 |
| dec_test_vs_b1_close | p_anch_zinb | logloss | 12845 | 8 | 0.48203 | 0.48078 | -0.00125 | [-0.00337, 0.00051] | 0.2038 | 0.233 |

Model gate (must beat both Kalshi mid and B1_market_close on Brier AND log-loss with date-cluster CI upper<0): p_model_nb2: beats_mid=False, beats_b1=False, beats_both=False; p_model_zinb: beats_mid=False, beats_b1=False, beats_both=False; p_anch_nb2: beats_mid=False, beats_b1=False, beats_both=False; p_anch_zinb: beats_mid=False, beats_b1=False, beats_both=False.
B1_market_close coverage: source=sharp_event_odds Dec-2026 close: main-line Over/Under proportional de-vig median (>=2 books) + NBA alternate Over proportional de-vig using book main overround median (>=2 books); matched test rows=13640 (69.3% of test rows), test dates=8 (2026-12-16..2026-12-26); corr vs Kalshi mid=0.9975, MAE=0.0223.

## 5. Fee-adjusted ROI: pre-registered tail-gap rule vs price-matched placebo

Frozen primary rule (pre-registered before evaluating test ROI): ladders with >=2 strikes, highest strike (`rank_top==1`), `p_model_nb2 - p_mkt >= 0.05`, buy YES at real Kalshi ask `ya`, yes spread<=0.05, 0.05<=ya<=0.97, exact fee `ceil(7*p*(1-p)-1e-12)/100`, DNP excluded. Every cell uses a price-matched placebo (same series x 0.05 ask bin, B=500, one-sided), and BH/Holm are applied across all 81 ROI cells in one global ledger.

| Cell | n | Dates | Games | Mean ask | Hit | Fee-adj ROI | Game CI | Date CI | Placebo ROI | Placebo p | BH q | Holm q |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| K_nb2_top_d0.05_yes | 1175 | 12 | 117 | 0.396 | 0.404 | -0.0206 | [-0.0887, 0.0451] | [-0.0823, 0.0434] | -0.0743 | 0.0399 | 1.000 | 1.000 |
| K_nb2_top_d0.05_no | 1304 | 12 | 125 | 0.519 | 0.519 | -0.0336 | [-0.0916, 0.0234] | [-0.0711, -0.0004] | -0.0434 | 0.3473 | 1.000 | 1.000 |
| K_nb2_p_le_0.20_d0.05_yes | 1352 | 12 | 113 | 0.123 | 0.132 | -0.0149 | [-0.1600, 0.1324] | [-0.1592, 0.1548] | -0.1706 | 0.0120 | 1.000 | 1.000 |
| K_nb2_p_le_0.20_d0.05_no | 703 | 12 | 121 | 0.867 | 0.824 | -0.0620 | [-0.1019, -0.0264] | [-0.0891, -0.0354] | -0.0253 | 0.9900 | 1.000 | 1.000 |
| K_zinb_p_le_0.20_d0.05_yes | 2985 | 12 | 135 | 0.118 | 0.105 | -0.1889 | [-0.2892, -0.0875] | [-0.2679, -0.1096] | -0.2295 | 0.1756 | 1.000 | 1.000 |
| K_anch_nb2_top_d0.05_yes | 370 | 12 | 89 | 0.208 | 0.200 | -0.0990 | [-0.2530, 0.0577] | [-0.2663, 0.1080] | -0.1314 | 0.3553 | 1.000 | 1.000 |
| K_anch_nb2_p_le_0.20_d0.05_yes | 888 | 12 | 104 | 0.121 | 0.116 | -0.1251 | [-0.2851, 0.0353] | [-0.2316, -0.0058] | -0.1540 | 0.3553 | 1.000 | 1.000 |
| K_anch_zinb_p_le_0.20_d0.05_yes | 203 | 12 | 79 | 0.130 | 0.133 | -0.0628 | [-0.3815, 0.2593] | [-0.4355, 0.3152] | -0.1325 | 0.3154 | 1.000 | 1.000 |
| K_nb2_top_trainselected_d0.15_yes | 250 | 12 | 72 | 0.364 | 0.356 | -0.0677 | [-0.2074, 0.0687] | [-0.1946, 0.0997] | -0.0911 | 0.3852 | 1.000 | 1.000 |

Best-to-worst Dec grid cells with n>=10 by point ROI (all 48 grid cells; BH/Holm 81-cell ledger including subsets and historical diagnostics):

| Cell | n | Dates | ROI | Date CI | Placebo p | BH q |
|---|---:|---:|---:|---|---:|---:|
| K_anch_zinb_p_le_0.20_d0.08_yes | 52 | 11 | 0.2113 | [-0.4319, 0.9008] | 0.1158 | 1.000 |
| K_anch_zinb_top_d0.08_no | 25 | 10 | 0.0644 | [-0.1840, 0.3000] | 0.1717 | 1.000 |
| K_anch_nb2_p_le_0.20_d0.05_no | 23 | 9 | 0.0448 | [-0.0586, 0.1463] | 0.2255 | 1.000 |
| K_anch_zinb_top_d0.08_yes | 34 | 10 | 0.0369 | [-0.1154, 0.2645] | 0.2535 | 1.000 |
| K_anch_zinb_p_le_0.20_d0.08_no | 27 | 7 | 0.0323 | [-0.0720, 0.1166] | 0.1796 | 1.000 |
| K_anch_zinb_p_le_0.20_d0.03_yes | 495 | 12 | 0.0314 | [-0.2242, 0.3008] | 0.0719 | 1.000 |
| K_anch_zinb_p_le_0.20_d0.05_no | 112 | 11 | 0.0311 | [-0.0227, 0.0756] | 0.0379 | 1.000 |
| K_anch_nb2_top_d0.05_no | 121 | 11 | 0.0273 | [-0.1799, 0.2229] | 0.2096 | 1.000 |
| K_anch_zinb_top_d0.03_no | 276 | 12 | 0.0048 | [-0.0773, 0.0801] | 0.2096 | 1.000 |
| K_zinb_top_d0.08_no | 534 | 12 | 0.0017 | [-0.0579, 0.0648] | 0.1317 | 1.000 |
| K_anch_nb2_top_d0.03_no | 272 | 12 | -0.0062 | [-0.1368, 0.0991] | 0.1956 | 1.000 |
| K_anch_zinb_top_d0.03_yes | 370 | 12 | -0.0062 | [-0.0845, 0.0778] | 0.1038 | 1.000 |

Train-selected threshold variant: scan on train 2026-12-03..10 selected δ=0.15 (train scan: d=0.02 n=923 roi=0.0104, d=0.03 n=788 roi=0.0261, d=0.05 n=547 roi=0.0251, d=0.08 n=337 roi=0.0314, d=0.1 n=235 roi=0.0439, d=0.15 n=96 roi=0.0986); test cell `K_nb2_top_trainselected_d0.15_yes` n=250 ROI=-0.0677 CI date [-0.1946, 0.0997] (overfit reversal).

Subset cells at δ=0.05, top-strike (frozen rule threshold): K_nb2_top_d0.05_yes_NBA: n=1099, ROI=-0.0118, dateCI=[-0.0711, 0.0599]; K_nb2_top_d0.05_no_NBA: n=1195, ROI=-0.0350, dateCI=[-0.0834, 0.0054]; K_nb2_top_d0.05_yes_NHL: n=76, ROI=-0.1670, dateCI=[-0.4707, 0.0880]; K_nb2_top_d0.05_no_NHL: n=109, ROI=-0.0211, dateCI=[-0.1604, 0.0690]; K_nb2_top_d0.05_yes_KXNBAPTS: n=363, ROI=0.0336, dateCI=[-0.0625, 0.1633]; K_nb2_top_d0.05_no_KXNBAPTS: n=371, ROI=-0.0194, dateCI=[-0.0784, 0.0480]; K_nb2_top_d0.05_yes_KXNBAREB: n=300, ROI=-0.1196, dateCI=[-0.2194, -0.0457]; K_nb2_top_d0.05_no_KXNBAREB: n=304, ROI=-0.0120, dateCI=[-0.1306, 0.0880]; K_nb2_top_d0.05_yes_KXNBAAST: n=222, ROI=0.0035, dateCI=[-0.0907, 0.1045]; K_nb2_top_d0.05_no_KXNBAAST: n=256, ROI=-0.0672, dateCI=[-0.1221, -0.0129]; K_nb2_top_d0.05_yes_KXNBA3PT: n=214, ROI=0.0620, dateCI=[-0.1326, 0.2333]; K_nb2_top_d0.05_no_KXNBA3PT: n=264, ROI=-0.0493, dateCI=[-0.1104, 0.0138]; K_nb2_top_d0.05_yes_KXNHLPTS: n=76, ROI=-0.1670, dateCI=[-0.4767, 0.1069]; K_nb2_top_d0.05_no_KXNHLPTS: n=109, ROI=-0.0211, dateCI=[-0.2024, 0.0665]; K_anch_nb2_top_d0.05_yes_NBA: n=363, ROI=-0.0897, dateCI=[-0.2580, 0.1121]; K_anch_nb2_top_d0.05_no_NBA: n=121, ROI=0.0273, dateCI=[-0.1780, 0.2242]; K_anch_nb2_top_d0.05_yes_NHL: n=7, ROI=-1.0000, dateCI=[-1.0000, -1.0000]; K_anch_nb2_top_d0.05_yes_KXNBAPTS: n=203, ROI=-0.0265, dateCI=[-0.1932, 0.1381]; K_anch_nb2_top_d0.05_no_KXNBAPTS: n=69, ROI=0.0012, dateCI=[-0.1963, 0.1772]; K_anch_nb2_top_d0.05_yes_KXNBAREB: n=66, ROI=-0.3045, dateCI=[-0.6527, 0.1355]; K_anch_nb2_top_d0.05_no_KXNBAREB: n=28, ROI=0.3015, dateCI=[-0.1305, 0.6760]; K_anch_nb2_top_d0.05_yes_KXNBAAST: n=40, ROI=0.0417, dateCI=[-0.3951, 0.4682]; K_anch_nb2_top_d0.05_no_KXNBAAST: n=17, ROI=-0.4667, dateCI=[-1.0000, 0.1528]; K_anch_nb2_top_d0.05_yes_KXNBA3PT: n=54, ROI=-0.2424, dateCI=[-0.7407, 0.4578]; K_anch_nb2_top_d0.05_no_KXNBA3PT: n=7, ROI=0.0152, dateCI=[-1.0000, 1.2222]; K_anch_nb2_top_d0.05_yes_KXNHLPTS: n=7, ROI=-1.0000, dateCI=[-1.0000, -1.0000].

Historical NBA consensus-ask diagnostic cells (frozen tail rule analog: buy YES if p_market<=0.35 and model gap>=0.05; buy NO if p_market>=0.65 and gap<=-0.05; spread_proxy<=0.05; exact fee): H_nba_F1_nb2_tail_yes: n=79, ROI=-0.3184, dateCI=[-0.5980, -0.0336], placebo_p=0.495, BH q=1.000; H_nba_F1_nb2_tail_no: n=54, ROI=-0.1820, dateCI=[-0.4918, 0.1530], placebo_p=0.854, BH q=1.000; H_nba_F2_nb2_tail_yes: n=79, ROI=-0.0513, dateCI=[-0.3356, 0.2594], placebo_p=0.210, BH q=1.000; H_nba_F2_nb2_tail_no: n=36, ROI=-0.2046, dateCI=[-0.5677, 0.1749], placebo_p=0.824, BH q=1.000.

Ledger summary: 81 ROI cells total; 79 estimable; min BH q=0.0789; cells BH q<=0.05=0; cells Holm<=0.05=0; cells with date-cluster CI lower>0=1 (K_anch_nb2_p_le_0.20_d0.08_no n=3 dates=3 ROI=0.1407 CI=[0.0753, 0.2048] BH q=0.079 Holm=1.000); cells with n>=50 and dates>=15=3.

## 6. Historical season walk-forward validation

Multi-season Kalshi strike ladders are unavailable locally (`odds_hist.db` multi-line player-event-book groups: NBA points 4,183 / rebounds 44 / assists 27 / threes 548 / NHL points 0), so historical seasonal WF tests main-line consensus probabilities with the same NB2/ZINB fitting code and the same proper-score tests. NBA panel rows=73146 seasons={'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}; NHL player_points rows=7518 seasons={'2023-24': 2228, '2024-25': 1497, '2025-26': 1552, '2026-27': 2241}.

| League / Fold | Test season | Train seasons | n | Games | Dates | Fallback share |
|---|---|---|---:|---:|---:|---:|
| NBA F1 | 2024-25 | ['2023-24'] | 25016 | 435 | 161 | 0.0914 |
| NBA F2 | 2025-26 | ['2023-24', '2024-25'] | 23548 | 428 | 159 | 0.0851 |
| NHL F1 | 2024-25 | ['2023-24'] | 1497 | 95 | 95 | 0.0321 |
| NHL F2 | 2025-26 | ['2023-24', '2024-25'] | 1552 | 91 | 91 | 0.0509 |
| NHL F3 | 2026-27 | ['2023-24', '2024-25', '2025-26'] | 2241 | 96 | 14 | 0.0451 |

| Fold | Model | Metric | n | Dates | Delta (model-base) | Date CI | p |
|---|---|---|---:|---:|---:|---|---:|
| hist_nba_F1_vs_consensus | p_model_nb2 | brier | 25016 | 161 | 0.02743 | [0.02414, 0.03044] | 0.0020 |
| hist_nba_F1_vs_consensus | p_model_nb2 | logloss | 25016 | 161 | 0.07950 | [0.06986, 0.08899] | 0.0020 |
| hist_nba_F1_vs_consensus | p_model_zinb | brier | 25016 | 161 | 0.03491 | [0.03210, 0.03793] | 0.0020 |
| hist_nba_F1_vs_consensus | p_model_zinb | logloss | 25016 | 161 | 0.09631 | [0.08797, 0.10499] | 0.0020 |
| hist_nba_F2_vs_consensus | p_model_nb2 | brier | 23548 | 159 | 0.03470 | [0.03152, 0.03786] | 0.0020 |
| hist_nba_F2_vs_consensus | p_model_nb2 | logloss | 23548 | 159 | 0.09724 | [0.08875, 0.10586] | 0.0020 |
| hist_nba_F2_vs_consensus | p_model_zinb | brier | 23548 | 159 | 0.03942 | [0.03633, 0.04270] | 0.0020 |
| hist_nba_F2_vs_consensus | p_model_zinb | logloss | 23548 | 159 | 0.11086 | [0.10272, 0.11966] | 0.0020 |
| hist_nhl_F1_vs_consensus | p_model_nb2 | brier | 1497 | 95 | 0.00904 | [0.00433, 0.01424] | 0.0020 |
| hist_nhl_F1_vs_consensus | p_model_nb2 | logloss | 1497 | 95 | 0.01908 | [0.00890, 0.03003] | 0.0020 |
| hist_nhl_F1_vs_consensus | p_model_zinb | brier | 1497 | 95 | 0.06427 | [0.04825, 0.08089] | 0.0020 |
| hist_nhl_F1_vs_consensus | p_model_zinb | logloss | 1497 | 95 | 0.14495 | [0.11000, 0.18208] | 0.0020 |
| hist_nhl_F2_vs_consensus | p_model_nb2 | brier | 1552 | 91 | -0.00216 | [-0.00710, 0.00316] | 0.4276 |
| hist_nhl_F2_vs_consensus | p_model_nb2 | logloss | 1552 | 91 | -0.00301 | [-0.01433, 0.00863] | 0.6134 |
| hist_nhl_F2_vs_consensus | p_model_zinb | brier | 1552 | 91 | 0.08391 | [0.06816, 0.09905] | 0.0020 |
| hist_nhl_F2_vs_consensus | p_model_zinb | logloss | 1552 | 91 | 0.18541 | [0.15180, 0.21780] | 0.0020 |
| hist_nhl_F3_vs_consensus | p_model_nb2 | brier | 2241 | 14 | 0.00460 | [0.00293, 0.00621] | 0.0020 |
| hist_nhl_F3_vs_consensus | p_model_nb2 | logloss | 2241 | 14 | 0.01062 | [0.00648, 0.01439] | 0.0020 |
| hist_nhl_F3_vs_consensus | p_model_zinb | brier | 2241 | 14 | 0.10311 | [0.09257, 0.11438] | 0.0020 |
| hist_nhl_F3_vs_consensus | p_model_zinb | logloss | 2241 | 14 | 0.22385 | [0.20037, 0.24866] | 0.0020 |

## 7. Feature discovery (walk-forward OOS + BH/Holm)

Candidate variables (all computed from strictly prior dates/games, standardized on train only, tested as an added z-scored feature to a logit baseline `[1, logit(p_base)]`; outcome Brier/log-loss improvement = base loss - candidate loss; date-cluster bootstrap CI and p; BH/Holm across all feature cells globally):

- `minutes_vol20`: player prior-20-game rolling SD of minutes (rotation volatility; strictly prior dates)
- `usage_share`: player prior-10 mean stat / team prior-10 mean same stat (opportunity role concentration)
- `fga_per_min10`: player prior-10 mean FGA per minute (shot-diet/usage intensity)
- `ft_rate10`: player prior-10 mean FTA/(FGA+0.44*FTA) (shot-diet free-throw geometry)
- `opp_pace10`: opponent prior-10 team pace = (FGA+0.44*FTA+TOV)*240/minutes (matchup pace)
- `rest_days`: days since player's previous played game (schedule/fatigue)
- `b2b`: rest_days <= 1 indicator (schedule/fatigue)
- `spread_proxy`: historical real-vig consensus ask overround proxy (market microstructure)
- `market_width`: historical real-vig consensus market width (market microstructure)
- `spread_side`: Dec-2026 Kalshi yes bid-ask width (market microstructure)
- `tail_slope`: Dec-2026 ladder implied tail slope = (mid_2nd_highest - mid_top)/(strike_top - strike_2nd) (market microstructure)

Feature ledger: 52 estimable cells (+constant/insufficient diagnostics: DEC_FIXED/b2b=constant_feature); beneficial (date CI lower>0 and p<=0.05)=0; beneficial after BH<=0.05=0; min BH q=0.2597.

| Fold | Feature | Metric | n_test | Improvement | Date CI | p | BH q | Feature coef |
|---|---|---|---:|---:|---|---:|---:|---:|
| DEC_FIXED | minutes_vol20 | logloss | 16353 | 0.000173 | [-0.000189, 0.000567] | 0.4276 | 0.659 | 0.050 |
| DEC_FIXED | minutes_vol20 | brier | 16353 | 0.000064 | [-0.000084, 0.000199] | 0.4156 | 0.659 | 0.050 |
| NBA_F2 | b2b | logloss | 23548 | 0.000048 | [-0.000080, 0.000178] | 0.4016 | 0.659 | -0.018 |
| NBA_F1 | b2b | logloss | 25016 | 0.000048 | [-0.000069, 0.000158] | 0.4156 | 0.659 | -0.017 |
| NBA_F2 | minutes_vol20 | logloss | 23449 | 0.000033 | [-0.000055, 0.000123] | 0.4655 | 0.659 | -0.012 |
| NBA_F1 | b2b | brier | 25016 | 0.000024 | [-0.000034, 0.000077] | 0.4176 | 0.659 | -0.017 |
| NBA_F2 | b2b | brier | 23548 | 0.000023 | [-0.000039, 0.000087] | 0.4056 | 0.659 | -0.018 |
| NBA_F1 | minutes_vol20 | logloss | 24936 | 0.000019 | [-0.000030, 0.000068] | 0.4316 | 0.659 | -0.007 |
| NBA_F2 | minutes_vol20 | brier | 23449 | 0.000017 | [-0.000026, 0.000060] | 0.4496 | 0.659 | -0.012 |
| NBA_F2 | fga_per_min10 | logloss | 23500 | 0.000015 | [-0.000072, 0.000116] | 0.7453 | 0.825 | 0.013 |

No candidate feature produces a statistically reliable OOS proper-score improvement after BH; all date-cluster CIs include 0 (0 cells with CI lower>0), min BH q=0.2597. Findings are reported as null; no features deploy.

## 8. Gate evaluation and verdict

| Gate | Required | Observed | Pass |
|---|---|---|---|
| Primary cell | pre-registered K_nb2_top_d0.05_yes | n=1175, dates=12, games=117, ROI=-0.0206, game CI=[-0.0887, 0.0451], date CI=[-0.0823, 0.0434] | evaluated |
| Fee-adj ROI > 0 | >0 | -0.0206 | False |
| Game- and ET-date clustered CI lower >0 | both >0 | game [-0.0887, 0.0451], date [-0.0823, 0.0434] | False |
| n >= 50 bets | >=50 | 1175 | True |
| >= 15 ET dates | >=15 | 12 (fixed split total settled snapshot dates) | False |
| BH q <=0.05 and Holm | both | BH q=1.0000, Holm=1.0000 | False |
| Model beats Kalshi mid on Brier/log-loss | both | False | False |
| Model beats B1_market_close on Brier/log-loss | both | False | False |
| F3 full coverage gate | 15+ dates, 23k+ legs | dates=22, legs=1428421 | True |

**Verdict: NO EDGE.** EDGE requires every gate above; it fails on ROI sign, CI lower bounds, BH/Holm, 15-date count, and model-vs-market proper scores. DEPLOYABLE FIX also fails because no calibration/model win over Kalshi mid and B1 close is established (anchored ZINB is only marginal vs B1 close with CI including 0).

Exact reasons it missed: Three reasons: (1) fee + half-spread exceed the measured tail-shape gap: upper-tail gap p_model-p_mid is +1.02pp (p_mkt<=0.05), +1.95pp (0.05-0.10), +1.31pp (0.10-0.20), but asks sit ~1-2c above mid and exact taker fees add ~1-2c, so pre-fee edge is not tradeable at taker asks; (2) the pure per-player NB2/ZINB mean error is large (Brier delta vs Kalshi mid +0.0105 NB2, +0.0195 ZINB; log-loss +0.0299 / +0.0526) and even the market-anchored shape models do not beat Kalshi mid on Brier/log-loss (anchored ZINB vs B1 close is only marginal, CI includes 0); (3) the fixed Dec-2026 Kalshi test split has only 12 settled ET dates (<15 gate), and the train-selected gap threshold (0.15, train ROI +9.9%) reverses OOS (test ROI -6.77%).

Next branches:
- (A) Maker-side tail entry: test a limit bid at the high-strike bid (not taker ask) using the empirical fill-conditional adverse-selection simulator on fbq404_work/shadow_sim.parquet (FBQ-400 maker_fill_simulator) and a >=15 ET-date forward ladder panel; no maker-ROI claim is made in this study.
- (B) Cross-book tail-shape divergence: extend the sharp_event_odds alternate-line book ladder (NBA points/rebounds/assists/threes, 11 ET dates Dec 15-26) to a longer forward panel and test Kalshi-minus-book tail curvature after de-vigging, plus a dispersion-shrunk NB2 fit with minutes/usage regime adjustment; target >=15 dates and lower execution cost.

## 9. Artifacts and disk hygiene

- Script: `fbq929_prob_strike_ladder_implied_distribution_vs_nb2.py` (self-contained; local lightweight compute, DuckDB memory_limit 450MB, threads=1).
- Metrics JSON: `fbq929_prob_strike_ladder_implied_distribution_vs_nb2.json` (full ledgers: tail shape, proper scores, 81 ROI cells, 53 feature cells).
- Report: this Markdown file.
- OOS predictions CSV: **not written** because verdict is NO EDGE (kept only for EDGE or DEPLOYABLE FIX). No intermediate/non-winner prediction dumps created or left behind.
- No data/recorder/live process modified; no git commit/push; 5-line verified summary appended to `MASTER_FINDINGS.md`.
