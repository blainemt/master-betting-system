# FBQ-919: Creative variable (t2735u-d, child of FBQ-916) -- NHL fatigue dose-response: road B2B vs rested opponent, timezone shift and 3-in-4 density on SOG/points unders

Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate-high against EDGE on available data). **Dec-2026 Kalshi SOG F3: INCONCLUSIVE** (no Kalshi NHL SOG series exists; KXNHLPTS exists but test window has 7 settled ET dates < 15).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** schedule fatigue is already in the closing line. In strict 3-season walk-forward on real-vig consensus main lines, the pre-registered primary M1 (offset = logit B1 close + z(fatigue index)) has pooled OOS Brier improvement vs B1 close of -0.000086 for SOG (n=4388, game CI [-0.000940, +0.000767], p=0.561/0.604) and 0.000095 for points (n=5142, game CI [-0.000814, +0.000923], p=0.416/0.392); log-loss improvements are -0.000164 and 0.000293. No model or feature beats the close after global BH/Holm: 468 tests, BH q<=0.05=0, Holm<=0.05=0, beneficial BH=0.
2. **Dose-response/ROI (sog):** top fatigue tier (F_idx>=2) under cell has under residual +2.23% (game CI [-2.35%, +7.17%], p=0.182/0.159), post-fee ROI -2.55% (n=433, 70 dates, 87 games; game CI [-10.98%, +6.46%], date CI [-10.81%, +5.33%], placebo p=0.529); tier>=2 vs tier0 residual diff +2.83% (game CI [-1.23%, +6.96%], p=0.098), tier-slope 0.00942 (p=0.141).
2. **Dose-response/ROI (points):** top fatigue tier (F_idx>=2) under cell has under residual -4.28% (game CI [-11.79%, +3.63%], p=0.843/0.907), post-fee ROI -14.71% (n=259, 59 dates, 74 games; game CI [-27.31%, -1.30%], date CI [-28.53%, -2.04%], placebo p=0.966); tier>=2 vs tier0 residual diff -1.39% (game CI [-6.76%, +4.30%], p=0.675), tier-slope -0.00441 (p=0.689).
3. **Dec-2026 Kalshi F3:** full quote_time_log+results coverage gate=True (22 ET dates, 33,724 legs). No Kalshi NHL SOG series exists (SOG F3 INCONCLUSIVE). KXNHLPTS primary cell `F3_ASK35_70_UNDER` test has n=138 rows / 7 ET dates (<15 gate), post-fee under ROI -1.06% (game CI [-12.88%, +11.36%], date CI [-6.69%, +2.82%], placebo p=0.419); PRIMARY beats Kalshi mid: Brier -0.010577, logloss -0.023415; vs B1 close (matched subset n=84): Brier -0.014612, logloss -0.031579. Gates: ROI>0=False, CI game LB>0=False, CI date LB>0=False, n>=50=True, dates>=15=False, BH=False, Holm=False.
4. **Feature discovery (>=2 new schedule variables):** five new candidates WF-tested over M3 controls (stacked_3in4_b2b, games_6d, road_trip_x_b2b, road_b2b_rested, travel_x_b2b); all pooled improvements are in the tables below; none reaches BH/Holm significance (global ledger min BH q=0.0584, min Holm q=0.4675).
5. **Why it missed / next branches:** the market close absorbs road B2B, opponent rest advantage, timezone shift and 3-in-4 density; residual under-bias in extreme fatigue cells is small and eaten by fee+spread with cluster CI spanning 0. Next branches: (i) obtain a real Kalshi/executable NHL SOG market and >=15 settled ET dates on KXNHLPTS to re-test the top fatigue tier with a pre-registered single cell; (ii) test fatigue x goalie-confirmation/line-deployment and in-game pace/shot-quality covariates on a larger forward panel.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `nhl_games.parquet` | 4547 games, 9094 team-games, 612 ET dates (2023-10-10..2026-12-26); start_utc ET-date match=1.0000 |
| schedule validation vs ext007 | overlap team-games=9070; agree b2b=1.0000, 3in4=1.0000, trip_idx=1.0000, rest(cap4)=1.0000, tz=1.0000, east=1.0000, travel corr=1.000000 (MAE 0.2 km) |
| `odds_hist.db?mode=ro` sog consensus | 41796 raw / 41796 valid / 32430 latest-per-book rows; 389 events, 542 players, 12 books, 7021 player-line rows; matched 5915/5996 (98.65%); nbooks>=2=5648, spread<=0.05=3578, ROI pool=3578; corr vs fs market_p=0.99987, MAE=0.00011 |
| `fs_nhl_contracts_features` sog modal | raw=5996, Nov28-29 excluded=0, seasons={'2023-24': 1527, '2024-25': 1377, '2025-26': 1366, '2026-27': 1645}, games=389, dates=305, team/schedule matched=1.0000/1.0000 |
| `odds_hist.db?mode=ro` points consensus | 170219 raw / 170219 valid / 161602 latest-per-book rows; 1687 events, 1446 players, 13 books, 53007 player-line rows; matched 6757/6870 (98.36%); nbooks>=2=6311, spread<=0.05=2153, ROI pool=2147; corr vs fs market_p=0.99998, MAE=0.00006 |
| `fs_nhl_contracts_features` points modal | raw=6870, Nov28-29 excluded=0, seasons={'2023-24': 1615, '2024-25': 1484, '2025-26': 1518, '2026-27': 2140}, games=389, dates=305, team/schedule matched=1.0000/1.0000 |
| box tables | box_history=161,297, batch19 box=17,712, raw box_players=17,712, combined team map=163,637 |
| Dec-2026 F3 coverage | quote files=598, quote rows=3,421,186; results finalized binary=33,913; Dec joined legs=33,724 over 22 ET dates; full 15+ date / 23k+ leg gate=True; KXNHLPTS settled=2,579 tickers/16 dates |
| Kalshi NHL series audit | quote_time_log=['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL'], pregame=['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL'], combo=['KXNHLAST', 'KXNHLGAME', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL'], SOG/SHOT series found=[], results KXNH+SOG/SHOT lines=0 |
| Dec-2026 KXNHLPTS panel | entry=5,153, paired valid main-line matched box=2,026 (unmatched/DNP excluded=169), dates=15 (2026-12-03..2026-12-26), schedule match=1.0000; test rows=911 / dates=7; B1 close matched test rows=154 over 5 dates |

**Guardrails:** `translated_main_fair` used = 0. No synthetic zero-vig asks; only real-vig consensus/book asks rebuilt from `odds_hist.db` (read-only `?mode=ro`) and deadline-respecting Kalshi quotes from `quote_time_log` (real ask, side spread<=0.05, exact taker fee `ceil(7*p*(1-p)*100)/100`, DNP/void excluded). ET slate dates from UTC conversion; no raw UTC slicing on box dates. Strict chronological season walk-forward, zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.

**Fatigue index definition (from nhl_games ET schedule):** `F_idx = road_b2b + opp_rest_adv + tz2 + three_in_four`, where `road_b2b = away & rest_days==1`, `opp_rest_adv = (opp_rest - rest) >= 1 day`, `tz2 = |timezone shift| >= 2`, `three_in_four = >=3 team games in last 4 days`; `road_b2b_rested = road_b2b * opp_rest_adv` is the headline cell. New candidates: `stacked_3in4_b2b` (3-in-4 and B2B), `games_6d`, `road_trip_x_b2b`, `road_b2b_rested`, `travel_x_b2b`.

## 2. Fixed walk-forward folds, models and features

**sog folds:** F1: train 2023-24 -> test 2024-25 (n_train=1527, n_test=1377, games=96, dates=96, gid_overlap=0); F2: train 2023-24,2024-25 -> test 2025-26 (n_train=2904, n_test=1366, games=92, dates=92, gid_overlap=0); F3_WF: train 2023-24,2024-25,2025-26 -> test 2026-27 (n_train=4270, n_test=1645, games=96, dates=14, gid_overlap=0)
**points folds:** F1: train 2023-24 -> test 2024-25 (n_train=1615, n_test=1484, games=96, dates=96, gid_overlap=0); F2: train 2023-24,2024-25 -> test 2025-26 (n_train=3099, n_test=1518, games=92, dates=92, gid_overlap=0); F3_WF: train 2023-24,2024-25,2025-26 -> test 2026-27 (n_train=4617, n_test=2140, games=96, dates=14, gid_overlap=0)

Models (offset logistic, offset=logit(real-vig B1 close), fit on training seasons only; features strictly prior/known pregame): **M0** intercept only; **M1_primary_dose** M0 + z(F_idx); **M2_components** M0 + 4 fatigue flags; **M3_controls** M2 + home/pos_D/z(player rate, TOI, PP share); **M4_full** M3 + 5 new schedule candidates. Feature discovery adds each new candidate to M3_controls.

## 3. Historical OOS proper scores (improvement = market loss - model loss; positive = model better; game/ET-date clustered 95% bootstrap CI)

**sog pooled OOS models:**

| Model | n | Brier model | Brier B1 | dBrier | CI game | CI date | p g/d | dLL | CI game LL | p g/d |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 4388 | 0.24616 | 0.24658 | +0.000426 | [-0.000318, +0.001186] | [-0.000168, +0.001073] | 0.128 / 0.086 | +0.000868 | [-0.000612, +0.002301] | 0.121 / 0.075 |
| M1_primary_dose | 4388 | 0.24667 | 0.24658 | -0.000086 | [-0.000940, +0.000767] | [-0.000931, +0.000706] | 0.561 / 0.604 | -0.000164 | [-0.001785, +0.001588] | 0.561 / 0.593 |
| M2_components | 4388 | 0.24702 | 0.24658 | -0.000440 | [-0.001479, +0.000506] | [-0.001356, +0.000419] | 0.796 / 0.840 | -0.000890 | [-0.002699, +0.000999] | 0.803 / 0.831 |
| M3_controls | 4388 | 0.24813 | 0.24658 | -0.001547 | [-0.002611, -0.000502] | [-0.002638, -0.000631] | 0.997 / 0.999 | -0.003203 | [-0.005294, -0.001073] | 0.997 / 1.000 |
| M4_full | 4388 | 0.24879 | 0.24658 | -0.002209 | [-0.003728, -0.000858] | [-0.003832, -0.000879] | 0.999 / 0.999 | -0.004627 | [-0.007652, -0.001940] | 0.999 / 1.000 |

**sog feature discovery (added to M3_controls; pooled):**

| New candidate | n | dBrier vs M3 | CI game | CI date | p g/d | dLL vs M3 | p g/d |
|---|---|---|---|---|---|---|---|
| N1_stacked_3in4_b2b | 4388 | -0.000258 | [-0.000807, +0.000252] | [-0.000819, +0.000313] | 0.818 / 0.828 | -0.000538 | 0.815 / 0.830 |
| N2_games_6d | 4388 | -0.000030 | [-0.000144, +0.000088] | [-0.000153, +0.000095] | 0.661 / 0.668 | -0.000057 | 0.679 / 0.670 |
| N3_road_trip_x_b2b | 4388 | -0.000287 | [-0.000742, +0.000073] | [-0.000738, +0.000050] | 0.923 / 0.939 | -0.000623 | 0.925 / 0.953 |
| N4_road_b2b_rested | 4388 | -0.000013 | [-0.000223, +0.000192] | [-0.000228, +0.000215] | 0.552 / 0.574 | -0.000028 | 0.549 / 0.532 |
| N5_travel_x_b2b | 4388 | -0.000027 | [-0.000242, +0.000245] | [-0.000227, +0.000181] | 0.561 / 0.620 | -0.000063 | 0.610 / 0.630 |

**points pooled OOS models:**

| Model | n | Brier model | Brier B1 | dBrier | CI game | CI date | p g/d | dLL | CI game LL | p g/d |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 5142 | 0.23371 | 0.23391 | +0.000199 | [-0.000599, +0.001072] | [-0.000590, +0.000992] | 0.345 / 0.311 | +0.000507 | [-0.001233, +0.002093] | 0.322 / 0.285 |
| M1_primary_dose | 5142 | 0.23382 | 0.23391 | +0.000095 | [-0.000814, +0.000923] | [-0.000689, +0.000884] | 0.416 / 0.392 | +0.000293 | [-0.001474, +0.002120] | 0.370 / 0.361 |
| M2_components | 5142 | 0.23431 | 0.23391 | -0.000393 | [-0.002109, +0.001194] | [-0.002004, +0.001179] | 0.667 / 0.693 | -0.000732 | [-0.003912, +0.002706] | 0.673 / 0.664 |
| M3_controls | 5142 | 0.23617 | 0.23391 | -0.002257 | [-0.004207, -0.000526] | [-0.004315, -0.000481] | 0.992 / 0.989 | -0.004790 | [-0.008521, -0.001027] | 0.991 / 0.992 |
| M4_full | 5142 | 0.23802 | 0.23391 | -0.004103 | [-0.006949, -0.001556] | [-0.007033, -0.001606] | 0.999 / 1.000 | -0.009070 | [-0.014366, -0.003710] | 1.000 / 1.000 |

**points feature discovery (added to M3_controls; pooled):**

| New candidate | n | dBrier vs M3 | CI game | CI date | p g/d | dLL vs M3 | p g/d |
|---|---|---|---|---|---|---|---|
| N1_stacked_3in4_b2b | 5142 | -0.000117 | [-0.001128, +0.000903] | [-0.001211, +0.000922] | 0.592 / 0.587 | -0.000351 | 0.624 / 0.612 |
| N2_games_6d | 5142 | -0.000604 | [-0.001080, -0.000126] | [-0.001156, -0.000127] | 0.996 / 0.994 | -0.001298 | 0.991 / 0.995 |
| N3_road_trip_x_b2b | 5142 | -0.000091 | [-0.000425, +0.000245] | [-0.000422, +0.000265] | 0.734 / 0.685 | -0.000180 | 0.698 / 0.711 |
| N4_road_b2b_rested | 5142 | +0.000092 | [-0.000288, +0.000520] | [-0.000293, +0.000485] | 0.329 / 0.345 | +0.000172 | 0.354 / 0.333 |
| N5_travel_x_b2b | 5142 | -0.000983 | [-0.001754, -0.000221] | [-0.001868, -0.000272] | 0.995 / 0.997 | -0.002132 | 0.999 / 0.996 |

## 4. Calibration (primary M1, pooled OOS)

**sog:**

| Predicted band | n | mean p_model | mean market_p | hit rate |
|---|---|---|---|---|
| <0.35 | 52 | 0.344 | 0.375 | 0.250 |
| 0.35-0.45 | 1640 | 0.406 | 0.431 | 0.424 |
| 0.45-0.55 | 1951 | 0.499 | 0.525 | 0.500 |
| 0.55-0.65 | 742 | 0.575 | 0.594 | 0.559 |
| >=0.65 | 3 | 0.654 | 0.624 | 0.667 |

**points:**

| Predicted band | n | mean p_model | mean market_p | hit rate |
|---|---|---|---|---|
| <0.35 | 1303 | 0.299 | 0.321 | 0.284 |
| 0.35-0.45 | 1731 | 0.397 | 0.420 | 0.424 |
| 0.45-0.55 | 1276 | 0.500 | 0.525 | 0.494 |
| 0.55-0.65 | 817 | 0.592 | 0.614 | 0.579 |
| >=0.65 | 15 | 0.655 | 0.667 | 0.600 |

## 5. Fatigue dose-response (pooled OOS; under residual = market over p - over hit)

**sog tiers:**

| F_idx tier | n | games | dates | over hit | market p | p_M1 | under resid | CI game | CI date | p g/d |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 2615 | 251 | 177 | 0.480 | 0.499 | 0.470 | +1.92% | [-0.08%, +3.90%] | [+0.01%, +3.75%] | 0.029 / 0.026 |
| 1 | 1080 | 121 | 90 | 0.492 | 0.500 | 0.479 | +0.85% | [-1.70%, +3.70%] | [-1.96%, +3.41%] | 0.254 / 0.276 |
| 2 | 430 | 56 | 48 | 0.463 | 0.504 | 0.491 | +4.15% | [-0.27%, +8.39%] | [-0.03%, +8.07%] | 0.037 / 0.029 |
| 3+ | 263 | 33 | 28 | 0.445 | 0.502 | 0.495 | +5.72% | [-0.79%, +12.48%] | [-0.68%, +12.24%] | 0.051 / 0.032 |

- sog top (tier>=2) minus tier0 residual: +2.83% (game CI [-1.23%, +6.96%], p=0.098; date p=0.084); tier slope: 0.00942 (game p=0.141, date p=0.148).

**points tiers:**

| F_idx tier | n | games | dates | over hit | market p | p_M1 | under resid | CI game | CI date | p g/d |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 3048 | 251 | 177 | 0.436 | 0.455 | 0.428 | +1.91% | [-0.26%, +4.01%] | [+0.04%, +3.97%] | 0.042 / 0.026 |
| 1 | 1301 | 121 | 90 | 0.409 | 0.447 | 0.426 | +3.78% | [+0.25%, +7.43%] | [+0.33%, +7.24%] | 0.018 / 0.019 |
| 2 | 500 | 56 | 48 | 0.436 | 0.456 | 0.441 | +2.00% | [-4.79%, +9.55%] | [-4.97%, +8.86%] | 0.302 / 0.300 |
| 3+ | 293 | 33 | 28 | 0.471 | 0.451 | 0.441 | -2.03% | [-8.25%, +5.11%] | [-7.97%, +5.29%] | 0.718 / 0.728 |

- points top (tier>=2) minus tier0 residual: -1.39% (game CI [-6.76%, +4.30%], p=0.675; date p=0.674); tier slope: -0.00441 (game p=0.689, date p=0.657).

## 6. Historical ROI at real-vig best asks (spread<=0.05, nbooks>=2, exact taker fee)

**sog ROI pool:** n=2718, games=284, dates=202, mean ask over=0.5160, under=0.5169, mean cross-spread=0.0330.

| Fixed under cell | n | dates | games | hit | ask | ROI | CI game | CI date | p g/d | under resid | resid CI | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G1_under_all | 2718 | 202 | 284 | 0.522 | 0.517 | -2.77% | [-5.96%, +0.48%] | [-5.60%, +0.14%] | 0.951 / 0.972 | +2.21% | [+0.39%, +3.92%] | 0.483 |
| G2_under_fidx_ge2 | 433 | 70 | 87 | 0.517 | 0.511 | -2.55% | [-10.98%, +6.46%] | [-10.81%, +5.33%] | 0.722 / 0.722 | +2.23% | [-2.35%, +7.17%] | 0.529 |
| G3_under_fidx_ge3 | 151 | 27 | 32 | 0.543 | 0.508 | +2.89% | [-12.82%, +19.90%] | [-13.47%, +19.78%] | 0.367 / 0.349 | +5.04% | [-3.06%, +13.96%] | 0.240 |
| G4_under_road_b2b | 295 | 49 | 62 | 0.512 | 0.505 | -2.45% | [-13.76%, +10.50%] | [-12.75%, +7.49%] | 0.627 / 0.684 | +2.15% | [-4.47%, +8.16%] | 0.553 |
| G5_under_opp_rest_adv | 660 | 97 | 132 | 0.518 | 0.512 | -2.64% | [-9.95%, +3.86%] | [-9.19%, +3.45%] | 0.769 / 0.796 | +2.23% | [-1.16%, +5.43%] | 0.497 |
| G6_under_tz2 | 230 | 34 | 42 | 0.500 | 0.516 | -6.66% | [-16.27%, +3.42%] | [-17.18%, +2.08%] | 0.907 / 0.934 | +0.17% | [-4.90%, +5.13%] | 0.741 |
| G7_under_three_in_four | 514 | 77 | 94 | 0.521 | 0.514 | -2.27% | [-9.25%, +4.69%] | [-8.79%, +4.94%] | 0.714 / 0.748 | +2.42% | [-1.33%, +5.93%] | 0.473 |
| G8_under_road_b2b_rested | 241 | 39 | 50 | 0.535 | 0.505 | +2.01% | [-11.04%, +15.55%] | [-9.64%, +13.51%] | 0.374 / 0.358 | +4.49% | [-2.54%, +11.49%] | 0.265 |
| G9_under_3in4_b2b | 254 | 41 | 49 | 0.547 | 0.514 | +2.50% | [-7.69%, +13.74%] | [-8.62%, +12.74%] | 0.297 / 0.293 | +4.90% | [-1.32%, +10.95%] | 0.222 |

| Model | Cell | n | dates | games | hit | ask | edge | ROI | CI game | CI date | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_primary_dose | R1_all_edge0 | 557 | 163 | 222 | 0.481 | 0.478 | 0.009 | -3.36% | [-10.94%, +5.43%] | [-11.71%, +5.38%] | 0.703 |
| M1_primary_dose | R2_all_edge02 | 50 | 39 | 46 | 0.440 | 0.454 | 0.030 | -7.14% | [-38.86%, +22.55%] | [-36.01%, +22.62%] | 0.615 |
| M1_primary_dose | R3_under_edge02 | 47 | 36 | 43 | 0.468 | 0.451 | 0.030 | -0.53% | [-30.06%, +30.21%] | [-30.88%, +30.71%] | 0.455 |
| M1_primary_dose | R4_topTier_edge02 | 10 | 9 | 10 | 0.300 | 0.467 | 0.033 | -38.38% | [-100.00%, +25.23%] | [-80.35%, +20.53%] | 0.860 |
| M2_components | R1_all_edge0 | 677 | 162 | 225 | 0.480 | 0.483 | 0.012 | -4.56% | [-11.63%, +2.25%] | [-11.52%, +2.11%] | 0.812 |
| M2_components | R2_all_edge02 | 100 | 49 | 60 | 0.410 | 0.465 | 0.030 | -15.54% | [-36.57%, +4.47%] | [-33.15%, +6.97%] | 0.920 |
| M2_components | R3_under_edge02 | 86 | 42 | 52 | 0.442 | 0.460 | 0.029 | -7.89% | [-29.14%, +13.80%] | [-27.16%, +13.25%] | 0.721 |
| M2_components | R4_topTier_edge02 | 50 | 25 | 26 | 0.360 | 0.476 | 0.030 | -27.43% | [-52.31%, +5.45%] | [-50.74%, +0.15%] | 0.940 |
| M3_controls | R1_all_edge0 | 950 | 189 | 253 | 0.473 | 0.499 | 0.018 | -9.00% | [-15.17%, -3.18%] | [-14.49%, -3.92%] | 0.988 |
| M3_controls | R2_all_edge02 | 325 | 132 | 153 | 0.428 | 0.495 | 0.035 | -17.03% | [-28.09%, -5.82%] | [-28.20%, -5.57%] | 0.998 |
| M3_controls | R3_under_edge02 | 283 | 120 | 140 | 0.463 | 0.493 | 0.035 | -9.81% | [-21.31%, +1.78%] | [-21.47%, +2.36%] | 0.918 |
| M3_controls | R4_topTier_edge02 | 81 | 41 | 43 | 0.346 | 0.489 | 0.035 | -32.12% | [-54.49%, -7.17%] | [-54.06%, -8.54%] | 0.992 |
| M4_full | R1_all_edge0 | 1012 | 187 | 251 | 0.479 | 0.502 | 0.025 | -8.13% | [-14.19%, -2.52%] | [-14.00%, -2.57%] | 0.968 |
| M4_full | R2_all_edge02 | 441 | 129 | 152 | 0.442 | 0.497 | 0.047 | -14.46% | [-23.22%, -4.84%] | [-24.63%, -4.97%] | 0.990 |
| M4_full | R3_under_edge02 | 388 | 121 | 143 | 0.459 | 0.493 | 0.042 | -10.60% | [-21.10%, -1.67%] | [-19.56%, -1.33%] | 0.978 |
| M4_full | R4_topTier_edge02 | 160 | 42 | 50 | 0.444 | 0.500 | 0.059 | -14.60% | [-30.61%, +2.16%] | [-31.44%, +2.38%] | 0.920 |

**points ROI pool:** n=1721, games=262, dates=180, mean ask over=0.4868, under=0.5499, mean cross-spread=0.0367.

| Fixed under cell | n | dates | games | hit | ask | ROI | CI game | CI date | p g/d | under resid | resid CI | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G1_under_all | 1721 | 180 | 262 | 0.543 | 0.550 | -4.66% | [-9.00%, -0.11%] | [-9.41%, -0.29%] | 0.975 / 0.979 | +1.27% | [-1.29%, +3.82%] | 0.529 |
| G2_under_fidx_ge2 | 259 | 59 | 74 | 0.483 | 0.546 | -14.71% | [-27.31%, -1.30%] | [-28.53%, -2.04%] | 0.984 / 0.992 | -4.28% | [-11.79%, +3.63%] | 0.966 |
| G3_under_fidx_ge3 | 91 | 23 | 28 | 0.505 | 0.550 | -11.34% | [-30.58%, +9.67%] | [-30.91%, +8.25%] | 0.836 / 0.884 | -2.40% | [-14.90%, +9.22%] | 0.810 |
| G4_under_road_b2b | 193 | 42 | 54 | 0.513 | 0.554 | -10.65% | [-25.61%, +3.22%] | [-24.03%, +1.90%] | 0.934 / 0.942 | -2.00% | [-10.34%, +5.64%] | 0.880 |
| G5_under_opp_rest_adv | 410 | 78 | 110 | 0.551 | 0.556 | -4.37% | [-15.00%, +6.10%] | [-16.04%, +5.21%] | 0.784 / 0.825 | +1.53% | [-4.67%, +7.27%] | 0.565 |
| G6_under_tz2 | 130 | 26 | 34 | 0.469 | 0.543 | -16.68% | [-30.24%, -1.79%] | [-30.66%, -1.22%] | 0.983 / 0.982 | -5.45% | [-13.19%, +2.73%] | 0.938 |
| G7_under_three_in_four | 312 | 62 | 78 | 0.519 | 0.539 | -7.08% | [-19.25%, +5.59%] | [-20.66%, +5.65%] | 0.857 / 0.872 | -0.11% | [-7.05%, +7.39%] | 0.623 |
| G8_under_road_b2b_rested | 170 | 35 | 45 | 0.494 | 0.556 | -14.15% | [-28.56%, +1.24%] | [-29.00%, -1.10%] | 0.967 / 0.983 | -4.02% | [-12.75%, +4.64%] | 0.934 |
| G9_under_3in4_b2b | 140 | 35 | 43 | 0.579 | 0.552 | +1.15% | [-17.51%, +18.95%] | [-16.42%, +18.48%] | 0.469 / 0.437 | +4.73% | [-5.82%, +13.97%] | 0.196 |

| Model | Cell | n | dates | games | hit | ask | edge | ROI | CI game | CI date | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_primary_dose | R1_all_edge0 | 317 | 71 | 136 | 0.479 | 0.485 | 0.008 | -4.99% | [-15.49%, +6.04%] | [-15.18%, +7.32%] | 0.313 |
| M1_primary_dose | R2_all_edge02 | 15 | 10 | 12 | 0.267 | 0.438 | 0.024 | -41.80% | [-83.11%, -2.41%] | [-81.12%, +3.39%] | 0.832 |
| M1_primary_dose | R3_under_edge02 | 15 | 10 | 12 | 0.267 | 0.438 | 0.024 | -41.80% | [-82.75%, -3.00%] | [-80.54%, -5.81%] | 0.836 |
| M1_primary_dose | R4_topTier_edge02 | 1 | 1 | 1 | 1.000 | 0.507 | 0.024 | +89.61% | [+89.61%, +89.61%] | [+89.61%, +89.61%] | - |
| M2_components | R1_all_edge0 | 778 | 113 | 188 | 0.514 | 0.512 | 0.023 | -3.44% | [-10.22%, +3.58%] | [-9.62%, +3.00%] | 0.202 |
| M2_components | R2_all_edge02 | 324 | 64 | 100 | 0.515 | 0.509 | 0.042 | -2.62% | [-14.27%, +8.39%] | [-13.40%, +7.28%] | 0.248 |
| M2_components | R3_under_edge02 | 241 | 48 | 78 | 0.535 | 0.525 | 0.042 | -1.74% | [-14.60%, +10.83%] | [-12.75%, +8.13%] | 0.301 |
| M2_components | R4_topTier_edge02 | 91 | 20 | 24 | 0.549 | 0.535 | 0.065 | -1.02% | [-24.15%, +23.26%] | [-23.06%, +19.57%] | 0.255 |
| M3_controls | R1_all_edge0 | 870 | 136 | 216 | 0.495 | 0.496 | 0.034 | -3.97% | [-11.04%, +3.20%] | [-10.94%, +2.93%] | 0.202 |
| M3_controls | R2_all_edge02 | 513 | 112 | 175 | 0.456 | 0.484 | 0.050 | -9.54% | [-18.69%, -0.20%] | [-18.03%, -0.27%] | 0.683 |
| M3_controls | R3_under_edge02 | 403 | 103 | 158 | 0.447 | 0.491 | 0.049 | -12.54% | [-23.05%, -2.45%] | [-22.26%, -3.72%] | 0.902 |
| M3_controls | R4_topTier_edge02 | 110 | 32 | 40 | 0.500 | 0.510 | 0.068 | -5.60% | [-29.08%, +16.77%] | [-26.13%, +14.47%] | 0.501 |
| M4_full | R1_all_edge0 | 894 | 142 | 223 | 0.492 | 0.496 | 0.043 | -4.57% | [-12.42%, +3.00%] | [-12.65%, +2.27%] | 0.246 |
| M4_full | R2_all_edge02 | 555 | 120 | 177 | 0.468 | 0.494 | 0.064 | -8.79% | [-18.43%, +0.13%] | [-18.28%, +0.17%] | 0.659 |
| M4_full | R3_under_edge02 | 400 | 104 | 151 | 0.460 | 0.500 | 0.057 | -11.62% | [-22.86%, -1.58%] | [-22.00%, -2.35%] | 0.888 |
| M4_full | R4_topTier_edge02 | 106 | 34 | 34 | 0.575 | 0.520 | 0.102 | +6.61% | [-16.35%, +27.53%] | [-17.61%, +25.95%] | 0.084 |

## 7. Dec-2026 Kalshi fixed split

- **SOG F3: INCONCLUSIVE.** Kalshi NHL series present: pregame=['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; quote_time_log=['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; combo=['KXNHLAST', 'KXNHLGAME', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; no SOG/SHOT series and 0 KXNH+SOG/SHOT result lines.
- **KXNHLPTS panel:** 5,153 paired entry rows -> 2,026 main-line box-matched rows over 15 ET dates (train 2026-12-03..12-10; test 2026-12-11..latest settled; test rows=911, test dates=7, test games=48). Zero-overlap checks per cell are reported in JSON; test window is 7 ET dates (<15 gate).

| F3 cell (under) | n cell | n test | test dates | ROI fixed under | CI game | CI date | d Brier vs mid (PRIMARY) | d Brier vs B1 |
|---|---|---|---|---|---|---|---|---|
| F3_ALL_UNDER | 2019 | 910 | 7 | +0.05% | [-3.87%, +3.83%] | [-3.61%, +3.55%] | -0.000343 | 0.001255 |
| F3_ASK35_70_UNDER | 298 | 138 | 7 | -1.06% | [-12.88%, +11.36%] | [-6.69%, +2.82%] | -0.010577 | -0.014612 |
| F3_TOP_FATIGUE_UNDER | 223 | 77 | 5 | +2.93% | [-4.66%, +9.80%] | [-5.02%, +10.25%] | -0.002302 | - |
| F3_ROAD_B2B_RESTED_UNDER | 112 | 38 | 3 | +7.69% | [+4.43%, +11.26%] | [+1.60%, +12.17%] | -0.016783 | - |

**Primary cell `F3_ASK35_70_UNDER` model comparison (test):**

| Model | n | d Brier vs mid | p g/d | dLL vs mid | p g/d | d Brier vs B1 | p g |
|---|---|---|---|---|---|---|---|
| BASE | 138 | -0.007802 | 0.937 / 0.990 | -0.016483 | 0.935 / 0.992 | -0.013559 | 1.000 |
| PRIMARY | 138 | -0.010577 | 0.915 / 0.990 | -0.023415 | 0.932 / 0.987 | -0.014612 | 0.970 |
| FULL | 138 | -0.020212 | 0.954 / 0.894 | -0.289983 | 0.944 / 0.898 | -0.006988 | 0.780 |

| Model|cell | n | dates | games | hit | ask | edge | ROI | CI game | CI date | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|
| BASE|EDGE0 | 6 | 4 | 5 | 0.167 | 0.665 | 0.006 | -75.67% | [-100.00%, -10.98%] | [-100.00%, -37.50%] | 0.992 |
| BASE|EDGE02 | 0 | 0 | 0 | - | - | - | - | - | - | - |
| PRIMARY|EDGE0 | 16 | 5 | 11 | 0.500 | 0.656 | 0.047 | -26.06% | [-66.56%, +9.46%] | [-68.20%, +6.95%] | 0.902 |
| PRIMARY|EDGE02 | 10 | 4 | 6 | 0.600 | 0.655 | 0.069 | -11.11% | [-51.93%, +23.16%] | [-71.59%, +27.39%] | 0.665 |
| FULL|EDGE0 | 21 | 5 | 9 | 0.762 | 0.660 | 0.092 | +12.12% | [-8.62%, +32.60%] | [-13.17%, +33.78%] | 0.234 |
| FULL|EDGE02 | 21 | 5 | 9 | 0.762 | 0.660 | 0.092 | +12.12% | [-9.67%, +32.69%] | [-13.17%, +33.21%] | 0.234 |

## 8. Frozen evaluator and ledger

- frozen_evaluator: variant=FBQ919_NHL_PTS_UNDER_35_70_DOSE_F3_OOS, preds_rows=138, metrics={'n': 138, 'hit_rate': 0.6666666666666666, 'brier': 0.2310153905485327, 'log_loss': 0.656110315852849, 'brier_model': 0.2310153905485327, 'brier_market': 0.22023550724637683, 'brier_skill_vs_market': -0.048947072326972485, 'ece_10bin': 0.11944863443783202, 'roi_pre_fee': 0.019616535520336913, 'roi_post_fee': -0.010646306054414483, 'p_value_roi_post_fee_le0': 0.5792103948025987}, error=None; blind_recompute result=REPRO_OK_NO_EDGE, n_recomputed=138.
- Global multiplicity ledger: **468 tests**, families={'hist_model_vs_market': 80, 'hist_feature_vs_M3': 80, 'hist_model_vs_M0': 64, 'hist_roi_placebo': 50, 'hist_roi_model': 32, 'f3_roi_placebo': 28, 'f3_score_vs_mid': 24, 'f3_roi_model': 24, 'hist_regime_residual': 18, 'hist_roi_fixed_under': 18, 'f3_increment_vs_base': 16, 'f3_score_vs_b1': 12, 'hist_dose_tier_residual': 8, 'f3_roi_cell': 4, 'f3_residual_under': 4, 'hist_dose_tier_contrast': 2, 'hist_dose_trend': 2, 'f3_residual_contrast': 2}; BH q<=0.05=0, Holm<=0.05=0, beneficial BH=0, beneficial Holm=0; min BH q=0.0584, min Holm q=0.4675. Conservative per-test p = max(game-clustered p, date-clustered p); permutation placebo p as its own test.

## 9. Why it missed, limitations, next branches

- **Why it missed:** the real-vig close already incorporates road B2B, opponent rest advantage, timezone shift and 3-in-4 density. The primary linear fatigue-index model does not improve OOS Brier/log-loss over the market offset; historical fixed under cells show only small positive under residuals in extreme fatigue tiers with cluster CIs spanning 0 and post-fee ROI not distinguishable from a price-matched placebo; global BH/Holm finds no beneficial test. Dec-2026 Kalshi KXNHLPTS exists but the settled test window is <15 ET dates, and Kalshi SOG does not exist.
- **Limitations:** historical panel samples ~1 game per date (389 games/305 dates), modal main line only; odds_hist consensus best asks across books may not be simultaneously executable; KXNHLPTS main-line test window has few dates and small n; B1 close for Dec-2026 covers only a subset (9 ET dates in sharp close, matched test dates fewer); bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.
- **Two next branches:** (i) re-test a pre-registered single top-fatigue-tier under cell on >=15 settled ET dates with real Kalshi SOG/points asks; (ii) add goalie confirmation, line-combination/PP-TOI and shot-quality/pace covariates to separate generic B2B under bias from schedule-fatigue-specific effects.

## 10. Five-line summary
1. Data/guardrails: schedule fatigue built from nhl_games ET dates (validated vs ext007: trip_idx 100%, tz/east 100%, rest(cap4) 100%, travel corr 0.9999999); real-vig consensus main lines rebuilt from odds_hist.db read-only (SOG matched 98.65%, points 98.35%); translated_main_fair=0; ET dates; exact ceil taker fee; no maker-ROI claim; no DB writes; no Nov 28-29 fitting.
2. Historical WF OOS (SOG n=4388, points n=5142): primary M1 Brier improvement vs B1 close -0.000086 (SOG) / 0.000095 (points), log-loss -0.000164 / 0.000293; all pooled improvements <=0 or non-significant after BH/Holm (468 tests, beneficial BH=0).
3. Dose-response/ROI: top fatigue tier under residuals are small/CI-spanning-0 and post-fee ROI cells are not significant (see tables); no BH/Holm pass; placebo p not significant.
4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); Dec-2026 Kalshi SOG F3 INCONCLUSIVE (no series); KXNHLPTS primary cell test dates=7 (<15 gate), beats-mid/B1 flags Brier=False/False, logloss=False/False.
5. Artifacts/hygiene: `fbq919_feat_nhl_double_fatigue_rested_opponent_dose_response.py`, `.json`, `.md`; no `_preds.csv` kept unless EDGE/DEPLOYABLE FIX (verdict NO EDGE); no intermediate dumps; no tracked study report overwritten.
