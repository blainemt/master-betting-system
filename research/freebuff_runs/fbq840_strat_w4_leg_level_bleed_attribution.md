# FBQ-840 — Leg-level bleed attribution: which series x price-band x side cells make 1-20 leg tickets lose even at 0% RFQ haircut

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git commit/push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-26`. Generated: 2026-12-27T22:41:58.586989+00:00

## Verdict — NO EDGE (counterargument first: losses are mostly uniform vig + fee, not a few removable cells)

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: **high** for the Dec-2026 OOS test window, **moderate-low** for longer horizons (only 10 test ET dates).
- **Strongest counterargument first (uniform vig + fee):** the loss is *not* concentrated in a few fixable cells. In the test window the 85-99c ticket universe has mean ask 0.9247, hit rate 0.9181, mean overpricing (ask-hit) 0.0066 and mean fee 0.0100 per contract -> fee-adjusted ROI -1.77%; the all-price universe has ask 0.5248, hit 0.5148, overpricing 0.0101, fee 0.0143, ROI -10.34%. Across series x 5c-band x side cells the dispersion test cannot reject the ask-implied binomial null (see heterogeneity test below): the negative edge is broad, not a removable cluster.
- **Train-only cell selection did not survive OOS.** 10 train-positive 85-99c cells (n>=25) left 1405 test legs; surviving-pool fee-adjusted ROI -0.35% (date-cluster t -0.40, date CI [-1.88%,+1.27%]) vs price-matched placebo ROI -1.50% (placebo two-sided p 0.180). The surviving pool is **not significantly better** than a price-matched random pool and is still negative fee-adjusted.
- **1/2/3-leg tickets on the surviving pool at 0% RFQ haircut:** 3/3 negative; k=1 ROI -2.14% (hit 0.897, prod ask 0.907, t -1.23, date CI [-5.40%,+0.99%]); k=2 ROI -3.11% (hit 0.812, prod ask 0.821, t -0.99, date CI [-9.34%,+2.46%]); k=3 ROI -3.81% (hit 0.737, prod ask 0.745, t -0.91, date CI [-11.40%,+4.04%]) — no k passes the positive date-cluster 95% CI-lower-bound gate; with the DISC-002 haircut every k>=2 is deeply negative.
- **Required per-leg edge to break even after fee (at 92c leg ask):** k=1 1.00pp, k=2 0.54pp, k=3 0.78pp, k=5 0.55pp, k=8 0.44pp, k=12 0.41pp (fee-only share 0.85% / 0.44% of leg ask). Observed test per-leg edge is -0.66pp (negative); tickets multiply that negative leg edge.
- **Feature discovery (4 new candidate variables, WF OOS):** 2 of 8 calibration variants beat both ask and mid on Brier and log-loss, all in the 85-99c band with tiny margins (best Brier delta vs ask -0.00014, min p vs mid among those 0.113); 1 of 8 feature-selected 85-99c subsets are nominally positive (best: player_min_trend high ROI +0.23% t 0.29 p 0.780 q 0.907); none is BH/Holm significant or clears the ROI gate. Details in section 5.
- **EDGE gate cannot be met on this split:** the OOS test window has 10 ET dates (<15 required), so EDGE=False by construction; no test-split variant is positive with BH q<=0.05 + Holm (4 train/all-split single-leg cells are positive with q+Holm, all overfit single-leg cells, 0 on the held-out test split; see section 6). No deployable fix exists.

## 1. Data audit and guardrails

- **Verified read-only inputs:** `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` = 3,028,906 rows (columns: snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, side, bid, ask, ...); `book_game_snapshots_dec.parquet` = 1,515,041 rows; `sharp_event_odds.parquet` = 5,442,994 rows; `research/forward_tracker/results.jsonl` = 31,540 lines; NBA/NHL games + `*_box_player_games.parquet` verified (NBA box 6,579 rows 2026-11-18..2026-12-26; NHL box 17,712 rows 2026-10-16..2026-12-26).
- **Primary real-Kalshi F3 panel (same construction as W4-D27):** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (min `minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to America/New_York ET `slate_date`; settled by `results.jsonl`; `slate_date <= 2026-12-26`; core sports. **61,911 settled side-legs / 30,964 tickers / 20 ET dates (2026-12-03..2026-12-25)**; sports NBA 28,499, NCAAB 29,166, NHL 4,246. This clears the F3 guardrail (20 dates >= 15; 61,911 legs >= 23k).
- **Analysis universe (spread <= 0.05, ask 0.05..0.99):** 56,330 side-legs; **85-99c ticket universe:** 15,104 side-legs (train 7,924 / test 7,180).
- **Chronological split:** train 2026-12-03..2026-12-12 (10 ET dates); test 2026-12-13..2026-12-25 (10 ET dates; no Dec 26 games settled). No game overlap between train and test is needed because selection is cell-level, and ticket construction draws same-date tickets inside the test window only. No Nov 28-29 rows exist in F3.
- **Guardrail compliance:** `translated_main_fair` rows used = 0; every claim uses real Kalshi asks with exact taker fee `ceil(7*p*(1-p)*100)/100`; spread <= 0.05; DNP/invalid not included; no naive independent product SGP baseline and no nth-root smear; **no maker-ROI claim**, so `maker_fill_simulator.py` was not needed (and `shadow_quotes.db` / all SQLite files were not opened).

## 2. Step 1 — OOS loss decomposition: loss = (ask - hit) + fee

Per-contract loss = `ask - hit + fee` (dollars per $1-payout contract); ROI = `(hit - ask - fee)/ask`. Negative ROI of ~-1.8% at 85-99c is about 0.66pp overpricing plus 1.00pp fee.

**Overall test window (all price bands, spread<=0.05):**
- n=26,946 legs, 410 games, 10 ET dates; mean ask 0.5248, hit 0.5148, overpricing 0.0101, fee 0.0143, loss/contract 0.0244, **ROI -10.34%**, date-cluster t -11.56, game-cluster t -8.91, date bootstrap 95% CI [-11.97%, -8.74%].
- Train window for comparison: n=29,384, ask 0.5216, hit 0.5119, overpricing 0.0097, fee 0.0142, ROI -10.17%.

**Test window by 5-cent price band (all sports, spread<=0.05):**
| band | n | ask | hit | ask-hit | fee | loss | ROI | t_date | dates |
|---|---|---|---|---|---|---|---|---|---|
| 05-10 | 2753 | 0.081 | 0.073 | 0.0084 | 0.0100 | 0.0184 | -21.85% | -3.14 | 10 |
| 10-15 | 2685 | 0.129 | 0.113 | 0.0160 | 0.0100 | 0.0260 | -20.32% | -4.46 | 10 |
| 15-20 | 2077 | 0.179 | 0.177 | 0.0023 | 0.0157 | 0.0180 | -9.62% | -2.43 | 10 |
| 20-25 | 1708 | 0.229 | 0.200 | 0.0290 | 0.0200 | 0.0490 | -21.22% | -4.40 | 10 |
| 25-30 | 1501 | 0.279 | 0.247 | 0.0329 | 0.0200 | 0.0529 | -18.68% | -4.56 | 10 |
| 30-35 | 816 | 0.326 | 0.325 | 0.0011 | 0.0200 | 0.0211 | -6.41% | -1.40 | 10 |
| 35-40 | 460 | 0.378 | 0.383 | -0.0042 | 0.0200 | 0.0158 | -4.21% | -0.81 | 10 |
| 40-45 | 323 | 0.428 | 0.368 | 0.0592 | 0.0200 | 0.0792 | -18.78% | -2.70 | 10 |
| 45-50 | 269 | 0.477 | 0.483 | -0.0060 | 0.0200 | 0.0140 | -2.89% | -0.76 | 10 |
| 50-55 | 251 | 0.533 | 0.506 | 0.0265 | 0.0200 | 0.0465 | -8.79% | -1.93 | 10 |
| 55-60 | 288 | 0.582 | 0.635 | -0.0534 | 0.0200 | -0.0334 | +5.68% | 1.14 | 10 |
| 60-65 | 445 | 0.632 | 0.607 | 0.0254 | 0.0200 | 0.0454 | -7.11% | -2.19 | 10 |
| 65-70 | 695 | 0.684 | 0.663 | 0.0206 | 0.0200 | 0.0406 | -5.93% | -2.74 | 10 |
| 70-75 | 1404 | 0.731 | 0.741 | -0.0103 | 0.0200 | 0.0097 | -1.29% | -0.89 | 10 |
| 75-80 | 1633 | 0.781 | 0.796 | -0.0150 | 0.0200 | 0.0050 | -0.63% | -0.70 | 10 |
| 80-85 | 1997 | 0.832 | 0.808 | 0.0240 | 0.0136 | 0.0376 | -4.50% | -5.69 | 10 |
| 85-90 | 2526 | 0.881 | 0.880 | 0.0013 | 0.0100 | 0.0113 | -1.27% | -4.49 | 10 |
| 90-95 | 2777 | 0.929 | 0.919 | 0.0104 | 0.0100 | 0.0204 | -2.18% | -4.42 | 10 |
| 95-99 | 1877 | 0.976 | 0.968 | 0.0080 | 0.0100 | 0.0180 | -1.84% | -3.42 | 10 |

**Test window, 85-99c ticket universe by series:**
| series | n | ask | hit | ask-hit | fee | loss | ROI | t_date | dates |
|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 966 | 0.915 | 0.928 | -0.0130 | 0.0100 | -0.0030 | +0.41% | 0.44 | 8 |
| KXNBAAST | 845 | 0.921 | 0.912 | 0.0089 | 0.0100 | 0.0189 | -2.04% | -2.03 | 8 |
| KXNBAPTS | 939 | 0.911 | 0.900 | 0.0115 | 0.0100 | 0.0215 | -2.35% | -6.20 | 8 |
| KXNBAREB | 1079 | 0.918 | 0.911 | 0.0067 | 0.0100 | 0.0167 | -1.84% | -2.03 | 8 |
| KXNCAAMBGAME | 90 | 0.951 | 0.956 | -0.0048 | 0.0100 | 0.0052 | -0.48% | -0.29 | 9 |
| KXNCAAMBSPREAD | 1668 | 0.950 | 0.937 | 0.0133 | 0.0100 | 0.0233 | -2.47% | -2.97 | 9 |
| KXNCAAMBTOTAL | 1400 | 0.918 | 0.907 | 0.0108 | 0.0100 | 0.0208 | -2.23% | -1.38 | 9 |
| KXNHLPTS | 193 | 0.909 | 0.922 | -0.0133 | 0.0100 | -0.0033 | +0.37% | 0.11 | 4 |

**Test window, 85-99c ticket universe by 5c band and side:**
| group | n | ask | hit | ask-hit | fee | ROI | t_date | dates |
|---|---|---|---|---|---|---|---|---|
| 85-90 | 2526 | 0.881 | 0.880 | 0.0013 | 0.0100 | -1.27% | -4.49 | 10 |
| 90-95 | 2777 | 0.929 | 0.919 | 0.0104 | 0.0100 | -2.18% | -4.42 | 10 |
| 95-99 | 1877 | 0.976 | 0.968 | 0.0080 | 0.0100 | -1.84% | -3.42 | 10 |
| no | 4978 | 0.928 | 0.919 | 0.0087 | 0.0100 | -2.00% | -3.90 | 10 |
| yes | 2202 | 0.917 | 0.915 | 0.0017 | 0.0100 | -1.25% | -1.41 | 10 |

**Test window by minutes_to_tip bucket (almost all quotes are 0-60 min to tip):**
| minutes bucket | n | ask | hit | ask-hit | fee | ROI | t_date | dates |
|---|---|---|---|---|---|---|---|---|
| 0-60 | 25637 | 0.524 | 0.514 | 0.0097 | 0.0143 | -10.31% | -11.33 | 8 |
| 180-360 | 8 | 0.988 | 1.000 | -0.0125 | 0.0100 | +0.26% | 1.79 | 5 |
| 360-720 | 31 | 0.565 | 0.548 | 0.0165 | 0.0152 | -36.29% | -6.76 | 3 |
| 60-180 | 185 | 0.544 | 0.535 | 0.0093 | 0.0142 | +1.88% | 19.69 | 5 |
| 720-24h | 1085 | 0.533 | 0.515 | 0.0183 | 0.0158 | -12.61% | -7.38 | 8 |

**Top 20 bleed cells in test (series x 5c band x side, n>=20, full universe, sorted by ROI):**
| series | band | side | n | ask | hit | ask-hit | loss | ROI | loss share | t_date |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNHLPTS | 05-10 | yes | 81 | 0.083 | 0.025 | 0.0581 | 0.0681 | -83.24% | +0.8% | -4.06 |
| KXNBA3PT | 10-15 | no | 124 | 0.130 | 0.065 | 0.0652 | 0.0752 | -59.90% | +1.4% | -4.67 |
| KXNBA3PT | 05-10 | yes | 302 | 0.082 | 0.046 | 0.0356 | 0.0456 | -54.28% | +2.1% | -3.13 |
| KXNBAAST | 30-35 | no | 38 | 0.324 | 0.184 | 0.1400 | 0.1600 | -49.78% | +0.9% | -3.05 |
| KXNHLPTS | 20-25 | yes | 57 | 0.227 | 0.140 | 0.0863 | 0.1063 | -48.24% | +0.9% | -2.19 |
| KXNBAAST | 20-25 | no | 81 | 0.230 | 0.136 | 0.0942 | 0.1142 | -48.14% | +1.4% | -1.98 |
| KXNHLPTS | 15-20 | yes | 83 | 0.182 | 0.108 | 0.0735 | 0.0902 | -47.36% | +1.1% | -1.78 |
| KXNBAREB | 05-10 | yes | 265 | 0.081 | 0.053 | 0.0278 | 0.0378 | -46.27% | +1.5% | -3.13 |
| KXNCAAMBTOTAL | 20-25 | no | 180 | 0.228 | 0.156 | 0.0726 | 0.0926 | -40.55% | +2.5% | -5.82 |
| KXNBAREB | 40-45 | yes | 25 | 0.429 | 0.280 | 0.1492 | 0.1692 | -39.91% | +0.6% | -1.58 |
| KXNBA3PT | 25-30 | yes | 161 | 0.279 | 0.186 | 0.0925 | 0.1125 | -39.83% | +2.8% | -3.99 |
| KXNBAPTS | 10-15 | no | 139 | 0.130 | 0.094 | 0.0369 | 0.0469 | -34.89% | +1.0% | -3.89 |
| KXNBAAST | 15-20 | no | 82 | 0.179 | 0.134 | 0.0451 | 0.0609 | -34.44% | +0.8% | -1.91 |
| KXNCAAMBTOTAL | 40-45 | no | 65 | 0.430 | 0.308 | 0.1225 | 0.1425 | -33.28% | +1.4% | -3.59 |
| KXNBAREB | 20-25 | yes | 182 | 0.230 | 0.176 | 0.0539 | 0.0739 | -32.48% | +2.0% | -2.52 |
| KXNBAAST | 25-30 | yes | 87 | 0.278 | 0.207 | 0.0713 | 0.0913 | -32.43% | +1.2% | -1.77 |
| KXNHLPTS | 25-30 | yes | 43 | 0.282 | 0.209 | 0.0726 | 0.0926 | -32.20% | +0.6% | -1.32 |
| KXNBAAST | 20-25 | yes | 138 | 0.230 | 0.174 | 0.0558 | 0.0758 | -31.97% | +1.6% | -1.79 |
| KXNBAAST | 05-10 | yes | 224 | 0.080 | 0.071 | 0.0081 | 0.0181 | -31.31% | +0.6% | -2.88 |
| KXNBA3PT | 10-15 | yes | 310 | 0.129 | 0.100 | 0.0290 | 0.0390 | -30.98% | +1.8% | -2.10 |

**Uniform-loss (counterargument) test — is the bleed concentrated beyond ask-implied binomial noise?**
- 85-99c ticket band: 38 test cells (n>=20). Observed dispersion T=2.66228 vs null mean 2.52581 (ratio 1.05, permutation p 0.373). Cells with positive ROI: observed 8 vs null mean 12.2; cell ROI range [-8.67%, +6.05%].
- all price bands: 205 test cells (n>=20). Observed dispersion T=31.01477 vs null mean 32.67764 (ratio 0.95, permutation p 0.691). Cells with positive ROI: observed 47 vs null mean 69.8; cell ROI range [-83.24%, +82.98%].
- **Read:** dispersion is close to the ask-implied null (no strong evidence of a small removable cluster), and the loss is mostly negative across price bands, series and sides (only two small series marginals, KXNBA3PT and KXNHLPTS, are nominally slightly positive with |t|<0.5, and band 55-60 is +5.7% at t=1.14). This supports the counterargument: losses are broad vig + fee, not a few fixable cells.

## 3. Step 2 — Train-only cell selection, surviving pool vs price-matched placebo, ticket re-score (test window)

- **Train-selected 85-99c cells (train n>=25, train fee-adjusted ROI > 0):** 10 cells; test rows in selected cells = 1,405 across 10 ET dates. Strict selection (train date-cluster t>=1.0): 10 -> 5 cells, 438 test rows.
- Selected cells: KXNBA3PT|85-90|no, KXNBA3PT|85-90|yes, KXNBAAST|85-90|yes, KXNBAPTS|90-95|yes, KXNBAREB|85-90|yes, KXNCAAMBGAME|95-99|yes, KXNCAAMBSPREAD|85-90|yes, KXNCAAMBSPREAD|90-95|yes, KXNCAAMBSPREAD|95-99|yes, KXNCAAMBTOTAL|85-90|no.

**Surviving pool vs price-matched placebo (test window, band-matched placebo over 500 draws):**
| pool | n | dates | ask | hit | ask-hit | fee | ROI | t_date | date boot95 | placebo ROI | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| surviving_85_test | 1405 | 10 | 0.9003 | 0.9068 | -0.0065 | 0.0100 | -0.35% | -0.40 | -1.88%..+1.27% | -1.50% | 0.180 |
| surviving_85_strict_test | 438 | 10 | 0.9309 | 0.9452 | -0.0143 | 0.0100 | +0.54% | 0.44 | -1.63%..+2.83% | n/a | n/a |
| surviving_all_test | 5257 | 10 | 0.5500 | 0.5427 | 0.0073 | 0.0156 | -8.85% | -4.24 | -12.72%..-4.82% | -7.40% | 0.484 |
| all_test_85 | 7180 | 10 | 0.9247 | 0.9181 | 0.0066 | 0.0100 | -1.77% | -6.42 | -2.28%..-1.27% | n/a | n/a |
| all_test_dec | 26946 | 10 | 0.5248 | 0.5148 | 0.0101 | 0.0143 | -10.34% | -11.56 | -11.97%..-8.74% | n/a | n/a |

- **Band-matched expected ROI** for surviving_85 test pool: -1.45%; surviving pool actual ROI -0.35% — no better than price-matched random legs.
- **All-bands secondary selection:** 55 train-positive cells across all bands, 5,257 test legs; test ROI -8.85% vs placebo -7.40%.

**Ticket re-score (same-ET-date tickets, one leg per game, one per entity; exact combo taker fee on product ask; 0% RFQ haircut primary, DISC-002 13.84% haircut sensitivity for 2-19 legs):**
| pool | split | k | tickets | dates | eligible dates | prod ask | ticket hit | ROI 0% hc | ROI DISC-002 | t_date | date boot95 0% hc | $ P&L/tix |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| surviving_85 | test | 1 | 5000 | 10 | 10 | 0.907 | 0.897 | -2.14% | -2.14% | -1.23 | -5.40%..+0.99% | -0.054 |
| surviving_85 | test | 2 | 5000 | 10 | 10 | 0.821 | 0.812 | -3.11% | -16.52% | -0.99 | -9.34%..+2.46% | -0.078 |
| surviving_85 | test | 3 | 5000 | 10 | 10 | 0.745 | 0.737 | -3.81% | -17.12% | -0.91 | -11.40%..+4.04% | -0.095 |
| surviving_85 | test | 5 | 5000 | 10 | 10 | 0.612 | 0.595 | -6.55% | -19.48% | -0.87 | -20.40%..+7.17% | -0.164 |
| surviving_85 | test | 8 | 5000 | 8 | 8 | 0.440 | 0.379 | -17.00% | -28.48% | -1.51 | -37.58%..+4.20% | -0.425 |
| surviving_85 | test | 12 | 5000 | 7 | 7 | 0.284 | 0.241 | -19.74% | -30.85% | -1.13 | -49.96%..+12.22% | -0.494 |
| placebo_85_matched | test | 1 | 5000 | 10 | 10 | 0.903 | 0.906 | -0.80% | -0.80% | -0.54 | -3.38%..+2.22% | -0.020 |
| placebo_85_matched | test | 2 | 5000 | 10 | 10 | 0.817 | 0.829 | -0.55% | -14.31% | -0.20 | -5.64%..+4.72% | -0.014 |
| placebo_85_matched | test | 3 | 5000 | 10 | 10 | 0.737 | 0.742 | -2.12% | -15.66% | -0.50 | -9.93%..+6.36% | -0.053 |
| placebo_85_matched | test | 5 | 5000 | 9 | 9 | 0.591 | 0.581 | -5.19% | -18.31% | -0.89 | -15.27%..+6.42% | -0.130 |
| placebo_85_matched | test | 8 | 5000 | 8 | 8 | 0.438 | 0.446 | -1.97% | -15.53% | -0.17 | -22.23%..+20.23% | -0.049 |
| placebo_85_matched | test | 12 | 5000 | 8 | 8 | 0.289 | 0.285 | -6.38% | -19.34% | -0.36 | -35.96%..+27.45% | -0.160 |
| surviving_all | test | 1 | 2000 | 10 | 10 | 0.602 | 0.596 | -5.74% | -5.74% | -2.39 | -10.02%..-1.17% | -0.143 |
| surviving_all | test | 2 | 2000 | 10 | 10 | 0.355 | 0.335 | -18.42% | -29.71% | -3.34 | -28.10%..-7.65% | -0.461 |
| surviving_all | test | 3 | 2000 | 10 | 10 | 0.213 | 0.203 | -27.36% | -37.41% | -3.07 | -44.03%..-11.00% | -0.684 |
| placebo_all_matched | test | 1 | 2000 | 10 | 10 | 0.550 | 0.546 | -9.85% | -9.85% | -4.26 | -14.01%..-5.74% | -0.246 |
| placebo_all_matched | test | 2 | 2000 | 10 | 10 | 0.303 | 0.299 | -8.83% | -21.45% | -1.16 | -21.81%..+6.43% | -0.221 |
| placebo_all_matched | test | 3 | 2000 | 10 | 10 | 0.161 | 0.157 | -24.84% | -35.24% | -3.43 | -36.47%..-10.21% | -0.621 |

- **Placebo comparison (0% haircut ROI):** k=1: surviving -2.14% vs placebo -0.80%; k=2: surviving -3.11% vs placebo -0.55%; k=3: surviving -3.81% vs placebo -2.12%; k=5: surviving -6.55% vs placebo -5.19%; k=8: surviving -17.00% vs placebo -1.97%; k=12: surviving -19.74% vs placebo -6.38%. Both lose; the surviving pool is not better than a price-matched placebo pool.

## 4. Step 3 — Per-leg edge required for 3/5/8/12-leg tickets to break even after fee

Equal-ask analytic table: ticket cost = a^k + ceil(7*A*(1-A)*100)/100 at product ask A=a^k; required leg probability p_req = cost^(1/k), required per-leg edge = p_req - a.
| k | leg ask | product ask | combo fee | required leg prob | required edge (pp) | required edge (%) | fee-only share (%) |
|---|---|---|---|---|---|---|---|
| 1 | 0.85 | 0.8500 | 0.010 | 0.8600 | +1.00pp | +1.18% | +1.18% |
| 1 | 0.90 | 0.9000 | 0.010 | 0.9100 | +1.00pp | +1.11% | +1.11% |
| 1 | 0.92 | 0.9200 | 0.010 | 0.9300 | +1.00pp | +1.09% | +1.09% |
| 1 | 0.95 | 0.9500 | 0.010 | 0.9600 | +1.00pp | +1.05% | +1.05% |
| 1 | 0.96 | 0.9600 | 0.010 | 0.9700 | +1.00pp | +1.04% | +1.04% |
| 2 | 0.85 | 0.7225 | 0.020 | 0.8617 | +1.17pp | +1.37% | +1.37% |
| 2 | 0.90 | 0.8100 | 0.020 | 0.9110 | +1.10pp | +1.23% | +1.23% |
| 2 | 0.92 | 0.8464 | 0.010 | 0.9254 | +0.54pp | +0.59% | +0.59% |
| 2 | 0.95 | 0.9025 | 0.010 | 0.9552 | +0.52pp | +0.55% | +0.55% |
| 2 | 0.96 | 0.9216 | 0.010 | 0.9652 | +0.52pp | +0.54% | +0.54% |
| 3 | 0.85 | 0.6141 | 0.020 | 0.8591 | +0.91pp | +1.07% | +1.07% |
| 3 | 0.90 | 0.7290 | 0.020 | 0.9082 | +0.82pp | +0.91% | +0.91% |
| 3 | 0.92 | 0.7787 | 0.020 | 0.9278 | +0.78pp | +0.85% | +0.85% |
| 3 | 0.95 | 0.8574 | 0.010 | 0.9537 | +0.37pp | +0.39% | +0.39% |
| 3 | 0.96 | 0.8847 | 0.010 | 0.9636 | +0.36pp | +0.38% | +0.38% |
| 5 | 0.85 | 0.4437 | 0.020 | 0.8575 | +0.75pp | +0.89% | +0.89% |
| 5 | 0.90 | 0.5905 | 0.020 | 0.9060 | +0.60pp | +0.67% | +0.67% |
| 5 | 0.92 | 0.6591 | 0.020 | 0.9255 | +0.55pp | +0.60% | +0.60% |
| 5 | 0.95 | 0.7738 | 0.020 | 0.9549 | +0.49pp | +0.51% | +0.51% |
| 5 | 0.96 | 0.8154 | 0.020 | 0.9647 | +0.47pp | +0.49% | +0.49% |
| 8 | 0.85 | 0.2725 | 0.020 | 0.8576 | +0.76pp | +0.89% | +0.89% |
| 8 | 0.90 | 0.4305 | 0.020 | 0.9051 | +0.51pp | +0.57% | +0.57% |
| 8 | 0.92 | 0.5132 | 0.020 | 0.9244 | +0.44pp | +0.48% | +0.48% |
| 8 | 0.95 | 0.6634 | 0.020 | 0.9535 | +0.35pp | +0.37% | +0.37% |
| 8 | 0.96 | 0.7214 | 0.020 | 0.9633 | +0.33pp | +0.34% | +0.34% |
| 12 | 0.85 | 0.1422 | 0.010 | 0.8548 | +0.48pp | +0.57% | +0.57% |
| 12 | 0.90 | 0.2824 | 0.020 | 0.9051 | +0.51pp | +0.57% | +0.57% |
| 12 | 0.92 | 0.3677 | 0.020 | 0.9241 | +0.41pp | +0.44% | +0.44% |
| 12 | 0.95 | 0.5404 | 0.020 | 0.9529 | +0.29pp | +0.30% | +0.30% |
| 12 | 0.96 | 0.6127 | 0.020 | 0.9626 | +0.26pp | +0.27% | +0.27% |

**Empirical surviving-pool required edge (geometric-mean ask of surviving_85 test pool):**
| k | geom mean ask | required per-leg edge | required per-leg edge (%) |
|---|---|---|---|
| 1 | 0.8996 | +1.00pp | +1.11% |
| 2 | 0.8996 | +1.10pp | +1.23% |
| 3 | 0.8996 | +0.82pp | +0.91% |
| 5 | 0.8996 | +0.60pp | +0.67% |
| 8 | 0.8996 | +0.51pp | +0.57% |
| 12 | 0.8996 | +0.52pp | +0.58% |

- **Observed test-window edge:** 85-99c universe hit-ask = -0.66pp (fee 1.00pp, ROI -1.77%); surviving_85 test hit-ask = 0.65pp (ROI -0.35%); placebo hit-ask = -0.01pp (ROI -1.08%).
- **Read:** every leg must beat its ask by ~0.3-1.2pp just for fee break-even at k=3/5/8/12 (~0.3-1.1% relative, depending on leg ask), and the aggregate 85-99c test universe is already 0.66pp *below* ask before fee. Compounding legs multiplies the negative per-leg edge; no ticket size can break even at 0% RFQ haircut.

## 5. Step 4 — New feature discovery (local box + market microstructure), strict WF OOS

Four candidate variables were defined from local parquet/box tables and tested with expanding walk-forward by ET date (train all dates < test date starting 2026-12-03; OOS on 2026-12-13..2026-12-25). Calibration model: logistic `hit ~ logit(ask) + z(feature)`; selection test: legs in 85-99c band above train q75 / below train q25, fee-adjusted ROI vs price-matched placebo.

| feature | family | definition | coverage |
|---|---|---|---|
| ask_drift | MARKET_MICROSTRUCTURE | latest pregame ask minus earliest pregame ask (Kalshi snapshot open-to-late drift) | ALL |
| player_rest_days | SCHEDULE_FATIGUE | NBA player days of rest since last box-score game with minutes>0 | NBA |
| player_min_trend | ROTATION_MICROSTRUCTURE | model proj_minutes minus trailing-5-game box-score mean minutes (NBA player props) | NBA |
| team_abs_margin_5 | BLOWOUT_RISK | trailing-5-game mean absolute team margin (NBA player props) | NBA |

**Walk-forward calibration (OOS test dates):**
| feature | sample | n OOS | dates | Brier model | Brier ask | Brier mid | d vs ask | d vs mid | p vs ask | p vs mid | beats ask Brier | beats mid Brier | beats ask LL | beats mid LL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ask_drift | all_price | 26946 | 10 | 0.13076 | 0.13085 | 0.13072 | -0.00010 | +0.00004 | 0.001 | 0.149 | True | False | True | False |
| ask_drift | band_85_99 | 7180 | 10 | 0.07399 | 0.07407 | 0.07403 | -0.00007 | -0.00003 | 0.260 | 0.183 | True | True | True | True |
| player_rest_days | all_price | 15855 | 8 | 0.13286 | 0.13293 | 0.13279 | -0.00007 | +0.00007 | 0.003 | 0.006 | True | False | True | False |
| player_rest_days | band_85_99 | 3820 | 8 | 0.07851 | 0.07850 | 0.07856 | +0.00002 | -0.00004 | 0.881 | 0.710 | False | True | True | False |
| player_min_trend | all_price | 15855 | 8 | 0.13286 | 0.13293 | 0.13279 | -0.00007 | +0.00007 | 0.003 | 0.006 | True | False | True | False |
| player_min_trend | band_85_99 | 3820 | 8 | 0.07836 | 0.07850 | 0.07856 | -0.00014 | -0.00020 | 0.358 | 0.113 | True | True | True | True |
| team_abs_margin_5 | all_price | 15974 | 8 | 0.13300 | 0.13308 | 0.13294 | -0.00008 | +0.00006 | 0.001 | 0.008 | True | False | True | False |
| team_abs_margin_5 | band_85_99 | 3845 | 8 | 0.07868 | 0.07864 | 0.07870 | +0.00003 | -0.00002 | 0.773 | 0.859 | False | True | True | False |

**Walk-forward feature selection (85-99c band test, high/low train quartile) vs price-matched placebo:**
| feature | direction | train threshold | n | dates | ask | hit | ROI | t_date | placebo ROI | placebo p |
|---|---|---|---|---|---|---|---|---|---|---|
| ask_drift | high | 0.000 | 3587 | 10 | 0.930 | 0.928 | -1.38% | -2.31 | -1.78% | 0.400 |
| ask_drift | low | -0.050 | 694 | 10 | 0.893 | 0.866 | -4.14% | -3.02 | -1.59% | 0.068 |
| player_rest_days | high | 4.000 | 131 | 7 | 0.923 | 0.901 | -3.45% | -1.73 | -1.92% | 0.556 |
| player_rest_days | low | 2.000 | 2933 | 8 | 0.916 | 0.914 | -1.34% | -1.92 | -1.72% | 0.520 |
| player_min_trend | high | 0.458 | 1108 | 8 | 0.917 | 0.929 | +0.23% | 0.29 | -1.67% | 0.032 |
| player_min_trend | low | -1.592 | 1015 | 8 | 0.915 | 0.889 | -3.99% | -3.26 | -1.75% | 0.020 |
| team_abs_margin_5 | high | 13.400 | 1240 | 8 | 0.916 | 0.915 | -1.15% | -3.43 | -1.73% | 0.508 |
| team_abs_margin_5 | low | 9.000 | 1129 | 7 | 0.919 | 0.924 | -0.54% | -0.58 | -1.80% | 0.172 |

- **Read:** 2 calibration variants beat both Kalshi ask and mid on Brier and log-loss (ask_drift band_85_99, player_min_trend band_85_99), but the margins are tiny (Brier delta vs mid -0.00003, -0.00020, p vs mid 0.183, 0.113) and none beats the ask/mid by a statistically significant margin. Feature-selected subsets that are nominally positive (player_min_trend high ROI +0.23% t 0.29) have date-cluster t well below 2 and are not BH/Holm significant. The four variables do not rescue the leg pool.

## 6. Multiple-testing ledger and artifacts

- **Study `FBQ-840` ledger:** 683 variants across families: {'SINGLE_LEG_CELL_TRAIN': 210, 'SINGLE_LEG_CELL_TEST': 205, 'SINGLE_LEG_CELL_ALL': 234, 'TICKET_SIM': 18, 'FEATURE_CALIBRATION': 8, 'FEATURE_SELECTION': 8} (cells series x 5c band x side with n>=20 on train/test/all; ticket configs; feature calibration; feature selection). p<=0.05: 113; BH q<=0.05 (global): 11; Holm<=0.05 (global): 7; positive with both q<=0.05 and Holm and n>=25: 4 (test: 0). `research/freebuff_runs/experiment_log.jsonl` has 683 rows for study `FBQ-840` via `frozen_evaluator.append_log`.
- **Local ledger copy:** `research/freebuff_runs/fbq840_strat_w4_leg_level_bleed_attribution_multiple_testing_ledger.csv`.
- **Artifacts:** `fbq840_strat_w4_leg_level_bleed_attribution.py` (this analysis), `fbq840_build_panel.py` (F3 panel rebuild), `fbq840_build_features.py` (box/market feature build), `fbq840_strat_w4_leg_level_bleed_attribution.json`, `fbq840_strat_w4_leg_level_bleed_attribution.md`, ledger CSV. No `_preds.csv` is kept because verdict is NO EDGE (not EDGE or DEPLOYABLE FIX).
- **Disk hygiene:** `fbq840_work/` intermediate parquet dumps (f3_panel.parquet, panel_features.parquet, snap_open_late.parquet) are removed after this run; only compact JSON/MD/scripts/ledger remain. No shared input parquet or other study's files were touched.
- **MASTER_FINDINGS.md:** a 5-line verified summary is appended to `research/freebuff_runs/MASTER_FINDINGS.md`.

## 7. Strongest counterargument and why the verdict is NO EDGE

- **Counterargument first:** the hypothesis was that removal of a few bad cells leaves a positive pool. The data reject this: (i) train-positive cells regress OOS to a pool that is not significantly better than a price-matched random pool (placebo p 0.180) and whose fee-adjusted ROI does not clear zero (-0.35%, date CI [-1.88%,+1.27%]); all-bands selection is worse than placebo; (ii) dispersion across cells is statistically consistent with uniform ask-implied binomial noise plus fee; (iii) the negative overpricing + fee is seen across price bands, series and sides; (iv) 1/2/3/5/8/12-leg tickets on the surviving pool are negative or insignificant and do not beat the price-matched placebo; (v) 4 new box/market features do not produce a BH/Holm-significant positive ROI, and the tiny Brier improvements vs mid are not significant.
- **Alternative explanations considered:** small 10-date test window could be unlucky; however losses are present in train too (train 85-99c test/train tables), and are already negative before any RFQ haircut. Features from box scores cover only NBA/NHL (NCAAB has no box file in batch19), so NCAAB-specific feature rescue is untested; that is a coverage limit, not evidence of a fixable cell.
- **Confidence:** high that no leg-selection/ticket rule based on these cells makes money on the Dec-2026 OOS test window; moderate-low about future regimes because the OOS window is only 10 ET dates and the F3 universe is only 20 ET dates. Next step if revisited (research only): wait for new forward dates after 2026-12-26 and test a predeclared cell set without re-selection.
