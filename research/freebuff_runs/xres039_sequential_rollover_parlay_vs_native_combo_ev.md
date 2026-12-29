# XRES-039 — Sequential Rollover Parlays vs. Native Kalshi Combos

**Verdict: NO EDGE | Promotion: NO | `EDGE=False`, `DEPLOYABLE_FIX=False`**

Research only. Read-only derived parquet/JSON/CSV inputs; no SQLite opened, no bets/Trading APIs, no live wiring, no git commit/push. All new files are inside `research/freebuff_runs/`.

## 1. Objective and answer

Evaluate whether sequential rollover parlays (leg-by-leg execution at best single-leg price / Kalshi maker quote, rolling bankroll across k in {2,3,4,6,10}, optional early profit-lock at k-1 with h in {0.25, 0.50}) outperform native Kalshi RFQ combos and single-book parlays out-of-sample after fees, slippage, and line-movement risk.

NO EDGE - DO NOT PROMOTE SEQUENTIAL ROLLOVER. No sequential rollover architecture (taker, maker, or early profit-lock) beats native Kalshi RFQ combos in both net ROI and geometric log-wealth across all 3 chronological OOS folds after 1c-2c slippage stress with t >= 2.0, and no architecture has significantly positive absolute OOS ROI in all folds. Sequential taker ROI is significantly worse than native combos in F1/F2 (k=2..4, plus F2 k=6) and F3 (k=2..4) because per-leg Kalshi taker fees compound once per leg while the observed native RFQ combo haircut is ~1.0x for k<=4 and ~1.22x for k=10. Maker sequential fills rarely all legs, and sanctioned fill-conditional adverse selection erodes maker fill ROI. Early profit-lock lowers ROI further and fails the gate.

Headline evidence:
- Native Kalshi RFQ combo haircut fit from pre-F3-OOS observed fills (n=146, Oct 21–Dec 10 2026): `log(H)=-0.496+0.302*log(k)`, H={2:1.00, 3:1.00, 4:1.00, 6:1.05, 10:1.22} (clipped >=1.0).
- Paired OOS delta `B_taker_base - A_native_base` (model pool; ticket-weighted): F1_hist_2024-25: k2 -0.019 (t=-10.4), k3 -0.063 (t=-6.5), k4 -0.077 (t=-3.3), k6 -0.061 (t=-1.5), k10 +0.000 (t=n/a); F2_hist_2025-26: k2 -0.020 (t=-11.1), k3 -0.044 (t=-7.6), k4 -0.080 (t=-5.3), k6 -0.074 (t=-2.3), k10 +0.000 (t=n/a); F3_kalshi_Dec2026_OOS: k2 -0.026 (t=-3.5), k3 -0.066 (t=-4.1), k4 -0.131 (t=-3.5), k6 -0.148 (t=-1.9), k10 +0.041 (t=1.0)
- Paired OOS delta `B_taker_slip2 - A_native_base` (model pool; ticket-weighted): F1_hist_2024-25: k2 -0.092 (t=-10.6), k3 -0.208 (t=-6.5), k4 -0.212 (t=-3.4), k6 -0.174 (t=-1.5), k10 +0.000 (t=n/a); F2_hist_2025-26: k2 -0.098 (t=-11.2), k3 -0.146 (t=-7.5), k4 -0.222 (t=-5.3), k6 -0.211 (t=-2.3), k10 +0.000 (t=n/a); F3_kalshi_Dec2026_OOS: k2 -0.148 (t=-4.1), k3 -0.253 (t=-4.5), k4 -0.418 (t=-3.7), k6 -0.575 (t=-2.1), k10 -0.269 (t=-1.0)
- Paired OOS delta `B_taker_slip2 - A_native_slip2` (model pool; ticket-weighted): F1_hist_2024-25: k2 -0.016 (t=-10.5), k3 -0.050 (t=-6.6), k4 -0.058 (t=-3.4), k6 -0.042 (t=-1.5), k10 +0.000 (t=n/a); F2_hist_2025-26: k2 -0.017 (t=-11.2), k3 -0.036 (t=-7.7), k4 -0.063 (t=-5.4), k6 -0.052 (t=-2.3), k10 +0.000 (t=n/a); F3_kalshi_Dec2026_OOS: k2 -0.022 (t=-3.6), k3 -0.053 (t=-4.1), k4 -0.102 (t=-3.6), k6 -0.104 (t=-1.9), k10 +0.043 (t=1.0)
- Paired OOS delta `B_taker_base - A_book_base` (model pool; ticket-weighted): F1_hist_2024-25: k2 -0.065 (t=-11.2), k3 -0.131 (t=-6.8), k4 -0.130 (t=-3.5), k6 -0.121 (t=-1.6), k10 +0.000 (t=n/a); F2_hist_2025-26: k2 -0.072 (t=-11.6), k3 -0.097 (t=-7.8), k4 -0.144 (t=-5.4), k6 -0.151 (t=-2.4), k10 +0.000 (t=n/a); F3_kalshi_Dec2026_OOS: k2 -0.101 (t=-4.4), k3 -0.167 (t=-4.5), k4 -0.264 (t=-3.8), k6 -0.439 (t=-2.2), k10 -0.323 (t=-1.0)
- Early profit-lock h=0.25/0.50 reduces ROI versus riding to leg k in every fold/k (e.g. F3 OOS model k=2: B base 0.402 vs lock25 0.191 vs lock50 -0.021) and does not fix negative excess return.
- Maker sequential rollover: all-leg fill is rare (F3 OOS model NBA all-fill rate at bid: 12.5% at k=2, 1.6% at k=3, 1.7% at k=4, 0% at k>=6; historical band-fill product at k=2 is 0.37%–3.87% for bid). F3 exact strict pre-tip fill adverse selection is negative and larger than the shadow cache: ALL bid y_fill−y_all = -5.60 pp (40-70c bid: -7.03 pp); fill-conditional maker ROI is -7.8% (ALL bid) and -12.7% (40-70c bid).

## 2. Inputs, coverage, and guardrails

| Input | Coverage |
|---|---|
| `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig only) | 250,252 legs, 574 dates, seasons 2023-24, 2024-25, 2025-26, sports NBA, NFL, NHL; `translated_main_fair` excluded (banned rows not used) |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` | 30,974 entry legs, 15,488 unique tickers, 18 ET slate dates (2026-12-03..2026-12-25), sports {'NBA': 26734, 'NHL': 4240}; OOS start 2026-12-11 (10 OOS dates); spread bands {'<=2c': 27054, '3c': 2451, '4-5c': 1096, '6-15c': 373}; full 15+ date/23k+ leg coverage met (F3 OOS has NBA+NHL only; NFL has no settled rows in results.jsonl) |
| `research/freebuff_runs/fbq404_work/shadow_sim.parquet` + `maker_fill_simulator.py` | 9,989 rows, 10 ET dates (2026-12-08..2026-12-21); sanctioned strict `min ask <= L` simulation at bid and bid+1c |
| Observed RFQ fills (`rfq_fills.csv`, `fbq005_fills.csv`, `slq012_fill_level.csv`) | 146 pre-F3-OOS fills used for native combo H(k) fit; slq012 realized RFQ tickets settle at 0-11% win rates by leg count (longshot markup anchor) |
| `data/real_kalshi_combos.jsonl` | Read-only observed native combo fills; dominated by K>=16 longshot tickets; not used as small-k EDGE evidence |

- Fees: primary continuous Kalshi rate per $1-payout contract, taker `0.07*p*(1-p)`, maker `0.0175*p*(1-p)` (matches the observed order-level fee in `rfq_fills.csv`, where a $0.012 combo contract pays $0.00083 per contract at realistic order size; per-contract ceil would create a spurious 1c floor on tiny combo prices). The sanctioned shadow-cache audit uses the simulator's documented ceil maker fee.
- ET slate dates: F3 `slate_date` = America/New_York date of `game_start_utc`; Nov 28-29 excluded. Never sliced raw UTC timestamps.
- Guardrail G1: zero `translated_main_fair` rows used for any ROI/EDGE claim. Guardrail G2: full multi-date F3 quote_time_log + results.jsonl coverage. Guardrail G3: maker claims use `maker_fill_simulator.py` on `shadow_sim.parquet` and the same strict pre-tip min-ask rule on the F3 panel; fill-conditional adverse selection is reported and priced in.

## 3. Walk-forward architecture definitions

- Folds: F1 = OOS 2024-25 (model trained on 2023-24), F2 = OOS 2025-26 (trained on 2023-24+2024-25), F3 = Dec-2026 Kalshi quote panel OOS dates 2026-12-11..2026-12-25 (train anchor dates Dec 3-10; model_p is the pregame live model output). Strict chronological split, zero lookahead.
- Historical sequential windows: multi-day ladders requiring strictly increasing slate dates (non-overlapping by date). F3 sequential windows: per-sport non-overlapping tip-time windows with >=150 min start separation within date, plus chronological continuation across dates.
- Pools: **model-selected** = top 20% by model probability minus de-vigged consensus fair per sport/date (walk-forward logistic on prior seasons for historical; live pregame model_p for F3). **Baseline** = top 20% by shrunk de-vigged consensus favorite probability `0.9*fair+0.05` per sport/date. Top-3 legs per date/window, 8 seeded combinations per start window, all architectures evaluated on identical tickets; date/window cluster-robust t-stats and 200x cluster bootstrap CIs.
- Architectures: (A_native) Kalshi RFQ combo cost = product of leg asks × H(k) + single combo taker fee; (A_book) single-book parlay all-in cost = product of leg asks; (B) sequential rollover taker with exact per-leg fee; (C) sequential maker at bid or bid+1c with maker fee, strict pre-tip fill rule / simulator band fill probabilities, adverse-selection haircut clipped to [0.81,2.19]pp for historical, and +1c/+2c drift stress; (D) early profit-lock at k-1 with h=0.25/0.50 using opposite-side taker hedge cost. Bankroll log-wealth uses f=1% of bankroll per attempted ticket; max drawdown is peak-to-trough of that chronological bankroll path.

## 4. Native combo haircut and sanctioned maker adverse-selection audit

### Native RFQ combo H(k) (pre-F3-OOS observed fills)

| k | 2 | 3 | 4 | 6 | 10 | 16 | 20 | 30 | 50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H(k) | 1.000 | 1.000 | 1.000 | 1.047 | 1.222 | 1.409 | 1.508 | 1.704 | 1.989 |

Observed bands: k=2-5 n=2 median H_pre=1.0006; k=6-10 n=9 median H_pre=0.9990; k=11-15 n=13 median H_pre=1.3210; k=16-30 n=42 median H_pre=1.6059; k=31-100 n=80 median H_pre=1.7892.

### Sanctioned FBQ-400 simulator audit (`shadow_sim.parquet`, all-spread cells)

| Ask band | Policy | n | Fills | Fill rate | y_all | y_fill | AS vs all (pp) | ROI fill (ceil) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| <15 | bid | 1,695 | 103 | 0.061 | 0.086 | 0.107 | 2.13 | 0.0358 |
| <15 | bid1c | 1,695 | 333 | 0.196 | 0.086 | 0.096 | 1.06 | -0.0585 |
| 15-40 | bid | 2,657 | 347 | 0.131 | 0.242 | 0.254 | 1.20 | -0.0685 |
| 15-40 | bid1c | 2,657 | 707 | 0.266 | 0.242 | 0.245 | 0.31 | -0.0738 |
| 40-70 | bid | 1,763 | 347 | 0.197 | 0.553 | 0.545 | -0.84 | 0.0017 |
| 40-70 | bid1c | 1,763 | 497 | 0.282 | 0.553 | 0.535 | -1.78 | -0.0259 |
| >70 | bid | 3,874 | 463 | 0.120 | 0.849 | 0.812 | -3.69 | -0.0020 |
| >70 | bid1c | 3,874 | 971 | 0.251 | 0.849 | 0.833 | -1.58 | -0.0005 |
| ALL | bid | 9,989 | 1,260 | 0.126 | 0.506 | 0.527 | 2.13 | -0.0097 |
| ALL | bid1c | 9,989 | 2,508 | 0.251 | 0.506 | 0.510 | 0.47 | -0.0178 |

### F3 exact strict fill audit (real later snapshots, all-spread cells)

| Ask band | Policy | n | Fills | Fill rate | y_all | y_fill | AS vs all (pp) | ROI fill | ROI uncond |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| <15 | bid | 6,079 | 749 | 0.123 | 0.086 | 0.083 | -0.29 | -0.1707 | -0.0210 |
| <15 | bid1c | 6,079 | 1,464 | 0.241 | 0.086 | 0.082 | -0.37 | -0.1012 | -0.0244 |
| 15-40 | bid | 9,130 | 2,001 | 0.219 | 0.224 | 0.209 | -1.49 | -0.1006 | -0.0220 |
| 15-40 | bid1c | 9,130 | 2,884 | 0.316 | 0.224 | 0.206 | -1.82 | -0.1047 | -0.0331 |
| 40-70 | bid | 1,556 | 382 | 0.246 | 0.594 | 0.524 | -7.03 | -0.1267 | -0.0311 |
| 40-70 | bid1c | 1,556 | 481 | 0.309 | 0.594 | 0.549 | -4.50 | -0.0855 | -0.0264 |
| >70 | bid | 14,209 | 1,981 | 0.139 | 0.844 | 0.803 | -4.18 | -0.0102 | -0.0014 |
| >70 | bid1c | 14,209 | 3,400 | 0.239 | 0.844 | 0.820 | -2.45 | -0.0069 | -0.0017 |
| ALL | bid | 30,974 | 5,113 | 0.165 | 0.500 | 0.444 | -5.60 | -0.0778 | -0.0128 |
| ALL | bid1c | 30,974 | 8,229 | 0.266 | 0.500 | 0.458 | -4.25 | -0.0625 | -0.0166 |

Historical maker pricing uses the sanctioned simulator all-spread band fill rates and the documented clipped adverse-selection haircut: <15 bid: fill=0.061, AS haircut=2.13pp; 15-40 bid: fill=0.131, AS haircut=1.20pp; 40-70 bid: fill=0.197, AS haircut=0.84pp; >70 bid: fill=0.120, AS haircut=2.19pp

## 5. Leg-pool benchmark: model-selected vs shrunk favorite baseline

| Fold | Sport | Pool | n legs | hit | fair | model p | taker ROI | Brier model | Brier fair |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1_hist_2024-25 | NBA | model | 5,110 | 0.416 | 0.415 | 0.523 | -10.33% | 0.2504 | 0.2376 |
| F1_hist_2024-25 | NBA | baseline | 5,110 | 0.629 | 0.615 | 0.534 | -6.63% | 0.2419 | 0.2312 |
| F1_hist_2024-25 | NFL | model | 2,785 | 0.507 | 0.401 | 0.587 | 10.54% | 0.2304 | 0.2335 |
| F1_hist_2024-25 | NFL | baseline | 2,785 | 0.693 | 0.690 | 0.579 | -7.87% | 0.2268 | 0.2106 |
| F1_hist_2024-25 | NHL | model | 645 | 0.479 | 0.464 | 0.615 | -6.08% | 0.2610 | 0.2436 |
| F1_hist_2024-25 | NHL | baseline | 645 | 0.633 | 0.639 | 0.595 | -9.13% | 0.2398 | 0.2310 |
| F2_hist_2025-26 | NBA | model | 4,852 | 0.420 | 0.415 | 0.516 | -8.97% | 0.2502 | 0.2407 |
| F2_hist_2025-26 | NBA | baseline | 4,852 | 0.623 | 0.611 | 0.533 | -7.02% | 0.2430 | 0.2344 |
| F2_hist_2025-26 | NFL | model | 2,936 | 0.599 | 0.469 | 0.626 | 15.10% | 0.2313 | 0.2497 |
| F2_hist_2025-26 | NFL | baseline | 2,936 | 0.590 | 0.583 | 0.516 | -7.75% | 0.2412 | 0.2402 |
| F2_hist_2025-26 | NHL | model | 658 | 0.454 | 0.441 | 0.569 | -6.50% | 0.2592 | 0.2438 |
| F2_hist_2025-26 | NHL | baseline | 658 | 0.672 | 0.642 | 0.590 | -3.98% | 0.2286 | 0.2205 |
| F3_kalshi_Dec2026_OOS | NBA | model | 1,565 | 0.406 | 0.400 | 0.522 | -5.33% | 0.1828 | 0.1700 |
| F3_kalshi_Dec2026_OOS | NBA | baseline | 1,777 | 0.938 | 0.930 | 0.909 | -1.26% | 0.0627 | 0.0583 |
| F3_kalshi_Dec2026_OOS | NHL | model | 139 | 0.727 | 0.679 | 0.792 | 2.87% | 0.1722 | 0.1730 |
| F3_kalshi_Dec2026_OOS | NHL | baseline | 161 | 0.950 | 0.916 | 0.934 | 1.43% | 0.0432 | 0.0485 |

- Model-selected leg pool beats the shrunk favorite baseline in leg-level taker ROI in **4/8** sport-folds; it does not beat the baseline consistently (NBA/NHL mostly worse; NFL model leg ROI positive in F1/F2). No broad model edge is certified.

## 6. Pooled OOS results by fold and k

### Model pool

| Fold | k | n tickets | A native ROI | A book ROI | B taker ROI (t) | B +1c ROI | B +2c ROI | C maker bid ROI | C maker bid+1c ROI | C maker drift+2c ROI | D lock25 ROI | D lock50 ROI | B maxDD | A native maxDD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1_hist_2024-25 | 2 | 2,448 | -0.220 | -0.175 | -0.239 (-3.8) | -0.277 | -0.312 | -0.007 | -0.014 | -0.009 | -0.355 | -0.470 | 1.000 | 0.999 |
| F1_hist_2024-25 | 3 | 2,424 | 0.029 | 0.096 | -0.035 (-0.3) | -0.111 | -0.179 | -0.001 | -0.011 | -0.001 | -0.200 | -0.366 | 0.998 | 0.997 |
| F1_hist_2024-25 | 4 | 2,400 | -0.210 | -0.157 | -0.287 (-1.6) | -0.360 | -0.423 | 0.008 | 0.044 | 0.007 | -0.404 | -0.522 | 1.000 | 1.000 |
| F1_hist_2024-25 | 6 | 2,352 | -0.499 | -0.439 | -0.560 (-2.2) | -0.621 | -0.673 | 0.000 | -0.000 | 0.000 | -0.602 | -0.644 | 1.000 | 1.000 |
| F1_hist_2024-25 | 10 | 2,256 | -1.000 | -1.000 | -1.000 (n/a) | -1.000 | -1.000 | 0.000 | 0.000 | 0.000 | -1.000 | -1.000 | 1.000 | 1.000 |
| F2_hist_2025-26 | 2 | 2,384 | -0.109 | -0.058 | -0.130 (-1.8) | -0.170 | -0.207 | 0.029 | -0.015 | 0.023 | -0.263 | -0.396 | 0.995 | 0.994 |
| F2_hist_2025-26 | 3 | 2,360 | -0.181 | -0.128 | -0.225 (-2.3) | -0.278 | -0.326 | -0.002 | 0.004 | -0.002 | -0.342 | -0.459 | 0.999 | 0.998 |
| F2_hist_2025-26 | 4 | 2,336 | -0.064 | -0.001 | -0.145 (-1.0) | -0.220 | -0.286 | 0.000 | 0.002 | 0.000 | -0.286 | -0.427 | 1.000 | 1.000 |
| F2_hist_2025-26 | 6 | 2,288 | -0.362 | -0.285 | -0.436 (-1.9) | -0.510 | -0.572 | 0.000 | 0.000 | 0.000 | -0.529 | -0.621 | 1.000 | 1.000 |
| F2_hist_2025-26 | 10 | 2,192 | -1.000 | -1.000 | -1.000 (n/a) | -1.000 | -1.000 | 0.000 | 0.000 | 0.000 | -1.000 | -1.000 | 1.000 | 1.000 |
| F3_kalshi_Dec2026_OOS | 2 | 216 | 0.429 | 0.503 | 0.402 (1.6) | 0.339 | 0.280 | 0.129 | 0.102 | 0.111 | 0.191 | -0.021 | 0.295 | 0.295 |
| F3_kalshi_Dec2026_OOS | 3 | 200 | 0.730 | 0.831 | 0.664 (2.0) | 0.567 | 0.478 | 0.021 | 0.074 | 0.018 | 0.423 | 0.182 | 0.279 | 0.277 |
| F3_kalshi_Dec2026_OOS | 4 | 184 | 1.099 | 1.232 | 0.968 (2.0) | 0.816 | 0.681 | 0.137 | 0.089 | 0.112 | 0.658 | 0.348 | 0.363 | 0.362 |
| F3_kalshi_Dec2026_OOS | 6 | 152 | 1.478 | 1.768 | 1.330 (1.3) | 1.103 | 0.903 | 0.000 | 0.000 | 0.000 | 0.986 | 0.642 | 0.419 | 0.419 |
| F3_kalshi_Dec2026_OOS | 10 | 88 | 0.189 | 0.553 | 0.230 (0.2) | 0.062 | -0.081 | 0.000 | 0.000 | 0.000 | 0.071 | -0.088 | 0.480 | 0.480 |

### Baseline pool

| Fold | k | n tickets | A native ROI | A book ROI | B taker ROI (t) | B +1c ROI | B +2c ROI | C maker bid ROI | C maker bid+1c ROI | C maker drift+2c ROI | D lock25 ROI | D lock50 ROI | B maxDD | A native maxDD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1_hist_2024-25 | 2 | 2,448 | -0.101 | -0.074 | -0.106 (-3.7) | -0.128 | -0.150 | 0.004 | 0.010 | 0.003 | -0.181 | -0.257 | 0.943 | 0.938 |
| F1_hist_2024-25 | 3 | 2,424 | -0.139 | -0.105 | -0.150 (-4.5) | -0.182 | -0.212 | -0.001 | 0.009 | -0.001 | -0.220 | -0.289 | 0.982 | 0.978 |
| F1_hist_2024-25 | 4 | 2,400 | -0.175 | -0.136 | -0.194 (-4.5) | -0.233 | -0.271 | -0.001 | -0.000 | -0.001 | -0.261 | -0.329 | 0.993 | 0.990 |
| F1_hist_2024-25 | 6 | 2,352 | -0.324 | -0.252 | -0.325 (-5.9) | -0.375 | -0.420 | 0.000 | -0.000 | 0.000 | -0.381 | -0.436 | 1.000 | 1.000 |
| F1_hist_2024-25 | 10 | 2,256 | -0.347 | -0.150 | -0.283 (-3.1) | -0.368 | -0.442 | 0.000 | 0.000 | 0.000 | -0.349 | -0.415 | 1.000 | 1.000 |
| F2_hist_2025-26 | 2 | 2,384 | -0.098 | -0.068 | -0.104 (-3.1) | -0.127 | -0.150 | 0.007 | 0.009 | 0.005 | -0.186 | -0.268 | 0.958 | 0.954 |
| F2_hist_2025-26 | 3 | 2,360 | -0.156 | -0.118 | -0.169 (-4.1) | -0.202 | -0.232 | 0.001 | 0.006 | 0.001 | -0.244 | -0.318 | 0.993 | 0.991 |
| F2_hist_2025-26 | 4 | 2,336 | -0.205 | -0.164 | -0.228 (-4.8) | -0.268 | -0.305 | 0.001 | -0.002 | 0.001 | -0.298 | -0.367 | 0.998 | 0.997 |
| F2_hist_2025-26 | 6 | 2,288 | -0.286 | -0.208 | -0.297 (-4.8) | -0.351 | -0.400 | 0.000 | -0.000 | 0.000 | -0.359 | -0.421 | 1.000 | 1.000 |
| F2_hist_2025-26 | 10 | 2,192 | -0.360 | -0.165 | -0.318 (-2.6) | -0.403 | -0.477 | 0.000 | 0.000 | 0.000 | -0.397 | -0.476 | 1.000 | 1.000 |
| F3_kalshi_Dec2026_OOS | 2 | 232 | -0.041 | -0.036 | -0.041 (-0.9) | -0.059 | -0.073 | 0.000 | 0.001 | 0.000 | -0.050 | -0.059 | 0.119 | 0.119 |
| F3_kalshi_Dec2026_OOS | 3 | 216 | -0.032 | -0.025 | -0.032 (-0.7) | -0.059 | -0.079 | 0.000 | 0.000 | 0.000 | -0.043 | -0.053 | 0.103 | 0.103 |
| F3_kalshi_Dec2026_OOS | 4 | 200 | 0.011 | 0.020 | 0.010 (0.3) | -0.027 | -0.055 | 0.000 | 0.000 | 0.000 | -0.009 | -0.028 | 0.062 | 0.062 |
| F3_kalshi_Dec2026_OOS | 6 | 168 | -0.058 | -0.003 | -0.018 (-0.3) | -0.072 | -0.112 | 0.000 | 0.000 | 0.000 | -0.039 | -0.061 | 0.077 | 0.100 |
| F3_kalshi_Dec2026_OOS | 10 | 104 | -0.169 | 0.016 | -0.007 (-0.1) | -0.096 | -0.157 | 0.000 | 0.000 | 0.000 | -0.020 | -0.033 | 0.138 | 0.179 |

## 7. Fold consistency and promotion gate

Promotion rule: sequential rollover must exceed native combos on both OOS net ROI and geometric log-wealth across all OOS folds after 1c-2c line-movement/slippage stress with t >= 2.0 (and pass the absolute OOS positivity/significance gate).

| Comparison | Pool | Fold mean delta ROI pos | k cells delta ROI pos | k cells delta log pos | k cells t>=2 | sport×fold×k cells delta ROI pos | any all-fold gate pass |
|---|---|---:|---:|---:|---:|---:|---|
| B_taker_base_vs_A_native_base | model | 0/3 | 1/15 | 1/15 | 0/15 | 2/50 | False |
| B_taker_base_vs_A_native_base | baseline | 2/3 | 4/15 | 4/15 | 4/15 | 15/50 | False |
| B_taker_slip1_vs_A_native_base | model | 0/3 | 0/15 | 0/15 | 0/15 | 0/50 | False |
| B_taker_slip1_vs_A_native_base | baseline | 0/3 | 1/15 | 1/15 | 1/15 | 5/50 | False |
| B_taker_slip2_vs_A_native_base | model | 0/3 | 0/15 | 0/15 | 0/15 | 0/50 | False |
| B_taker_slip2_vs_A_native_base | baseline | 0/3 | 1/15 | 1/15 | 1/15 | 2/50 | False |
| B_taker_slip1_vs_A_native_slip1 | model | 0/3 | 1/15 | 1/15 | 0/15 | 2/50 | False |
| B_taker_slip1_vs_A_native_slip1 | baseline | 2/3 | 5/15 | 5/15 | 4/15 | 15/50 | False |
| B_taker_slip2_vs_A_native_slip2 | model | 0/3 | 1/15 | 1/15 | 0/15 | 2/50 | False |
| B_taker_slip2_vs_A_native_slip2 | baseline | 3/3 | 5/15 | 5/15 | 5/15 | 16/50 | False |
| C_maker_bid_base_vs_A_native_base | model | 2/3 | 9/15 | 11/15 | 1/15 | 32/50 | False |
| C_maker_bid_base_vs_A_native_base | baseline | 3/3 | 14/15 | 14/15 | 11/15 | 44/50 | False |
| C_maker_bid_drift2_vs_A_native_base | model | 2/3 | 9/15 | 11/15 | 1/15 | 32/50 | False |
| C_maker_bid_drift2_vs_A_native_base | baseline | 3/3 | 14/15 | 14/15 | 11/15 | 44/50 | False |
| C_maker_bid1c_drift2_vs_A_native_base | model | 2/3 | 9/15 | 11/15 | 1/15 | 32/50 | False |
| C_maker_bid1c_drift2_vs_A_native_base | baseline | 3/3 | 14/15 | 14/15 | 11/15 | 44/50 | False |
| B_taker_base_vs_A_book_base | model | 0/3 | 0/15 | 0/15 | 0/15 | 0/50 | False |
| B_taker_base_vs_A_book_base | baseline | 0/3 | 0/15 | 0/15 | 0/15 | 0/50 | False |
| B_taker_slip2_vs_A_book_slip2 | model | 0/3 | 0/15 | 0/15 | 0/15 | 0/50 | False |
| B_taker_slip2_vs_A_book_slip2 | baseline | 0/3 | 0/15 | 0/15 | 0/15 | 0/50 | False |

### Absolute OOS positivity/significance across pooled fold×k cells

| Architecture | Pool | cells | mean ROI>0 | mean ROI>0 and cluster t>=2 |
|---|---|---:|---:|---:|
| A_native_base | model | 20 | 7 | 2 |
| A_book_base | model | 20 | 7 | 2 |
| B_taker_base | model | 20 | 6 | 0 |
| B_taker_slip2 | model | 20 | 4 | 0 |
| C_maker_bid_base | model | 20 | 5 | 1 |
| C_maker_bid_drift2 | model | 20 | 5 | 1 |
| D_lock_25 | model | 20 | 5 | 0 |
| A_native_base | baseline | 20 | 1 | 0 |
| A_book_base | baseline | 20 | 2 | 0 |
| B_taker_base | baseline | 20 | 1 | 0 |
| B_taker_slip2 | baseline | 20 | 0 | 0 |
| C_maker_bid_base | baseline | 20 | 4 | 0 |
| C_maker_bid_drift2 | baseline | 20 | 4 | 0 |
| D_lock_25 | baseline | 20 | 0 | 0 |

### Early-kill and profit-lock

- Early-kill (stop rolling after the first losing leg) reduces expected executed legs well below k (e.g. F3 OOS model NBA: 1.59 executed legs at k=10), but it does not change terminal ROI because the rolled stake is lost at the first failure; it only reduces capital exposure/fees on later legs.
- Profit-lock h=0.25/0.50 lowers mean ROI versus riding in every fold/k (see table above); it can cap upside and reduce drawdown, but it cannot create positive net ROI where leg prices carry vig.
- Example F3 OOS model k=2: B maxDD 0.295 vs lock25 maxDD 0.296, lock50 maxDD 0.320; ROI B 0.402 vs lock25 0.191 vs lock50 -0.021.

## 8. Limitations

- Historical real-vig leg panels contain slate dates and outcomes, not intraday timestamps or bids; historical sequential windows are therefore multi-day ladders and historical maker bids are approximated symmetrically around de-vigged fair (`2*fair-ask`). F3 provides exact timestamped tip times, real bids/asks and later pre-tip snapshots.
- F3 OOS has 10 ET dates (Dec 11-25, 18 total F3 dates) and only NBA/NHL (NFL has no settled rows in results.jsonl); F3 tickets have 19-27 start-window clusters per sport/k, so F3 CIs are wide and maker all-fill counts are small.
- Native Kalshi RFQ fills for k=2-10 are sparse (n=2 for k<=5, n=9 for k=6-10); H(k) for small k is extrapolated/clipped at >=1.0 and is a conservative (favorable-to-native) haircut. Observed RFQ fills are mostly K>=16 longshot tickets.
- Historical maker simulation uses sanctioned shadow-cache band fill rates and clipped AS haircut (draws are seeded); F3 maker uses exact realized strict fills/outcomes. Neither includes queue position or partial-fill leg-risk; maker tickets are all-or-none activated.
- No same-game correlation lift is needed for multi-day ladders; F3 cross-sport tickets avoid same-market double picks but may mix independent games. No live orders, API calls, SQLite writes, or commits.

## 9. Artifacts

- `research/freebuff_runs/xres039_sequential_rollover_parlay_vs_native_combo_ev.json`
- `research/freebuff_runs/xres039_sequential_rollover_parlay_vs_native_combo_ev.md`
- Scripts: `research/freebuff_runs/xres039_work/build_panels.py`, `run_audit.py`, `make_report.py`
