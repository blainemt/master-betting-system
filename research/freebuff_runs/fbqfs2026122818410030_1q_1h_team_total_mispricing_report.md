# FBQ-FS-20261228-1841-0030 — 1Q/1H team total mispricing vs full-game lines (NBA)

**Verdict: NO DEPLOYABLE EDGE (WATCH / forward-shadow only).** EDGE=False, DEPLOYABLE_FIX=False. Research only; no orders, bets, APIs, or live-model edits.

## 1. Hypothesis and test design
- Test NBA 1Q and 1H **team totals at 85-90c** for systematic mispricing versus full-game lines. Kalshi period data has `KXNBA1HTEAMTOTAL` (1H team totals) but **no `1Q TEAMTOTAL` series** (0 rows locally); `1Q TOTAL` (game total) is tested as the available 1Q total market, and `1H TOTAL` is a secondary control. A 1Q team-level model is fit from 3 seasons for completeness.
- Full-game anchor: consensus closing spread/total from `matchup_rating_work/consensus_games.parquet` (median 35 books). Team full-game total = (close_total -/+ close_home_spread)/2; game total = close_total. Opening-line (`open_*`) model is a leakage-safe sensitivity.
- Historical period models fit only on data <= 2025-26 (dates <= 2026-04-12): 1H team model n=2462 (2025-26 summary_slim linescores), 1Q game model n=3579 (3 seasons player_q1 x ESPN/DK close), 1Q team model n=7158. Models: Y = a + b*F_line + residual; normal, empirical residual CDF, and fixed-share sensitivities are reported.
- Real Kalshi asks/bids only; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; no `translated_main_fair`/zero-vig asks; no maker ROI/EDGE claim. ET `slate_date` from UTC `tip_ts` -> America/New_York (never raw UTC `[:10]`); max date 2026-12-26; Nov 28-29 excluded; every row has `quote_ts < tip_ts`.
- OOS: three expanding ET-date folds F1 train<=11-30 test 12-01..12-10; F2 train<=12-10 test 12-11..12-18; F3 train<=12-18 test 12-19..12-26. All train-only selectors use only dates <= fold train end.

## 2. Full-game-line models (fit on <=2025-26, all before the window)
| market | fit seasons | n team/game obs | a | b | resid sigma | fixed-share bias | fixed sigma | ratio mean(Y)/mean(F) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1H_TEAMTOTAL | 2025-26 | 2462 | -2.965 | 0.530 | 8.227 | +0.484 | 8.229 | 0.504 |
| 1Q_TOTAL | 2023-24,2024-25,2025-26 | 3579 | -4.886 | 0.273 | 8.083 | +0.425 | 8.085 | 0.252 |
| 1H_TOTAL | 2025-26 | 1231 | 13.706 | 0.445 | 12.112 | +0.969 | 12.120 | 0.504 |
| 1Q_TEAMTOTAL (no quotes) | 2023-24,2024-25,2025-26 | 7158 | -4.619 | 0.292 | 5.783 | +0.212 | 5.789 | 0.252 |

## 3. Systematic mispricing vs full-game lines
- **Kalshi-implied 1H team-total median line vs full-game-implied model line** (n=465 game-team ladders with a genuine 0.5 mid crossing; 148 quote ladders had no 0.5 crossing and are excluded from this line-level summary): Kalshi median - model mu mean **-0.180 pts** (median +0.532, date-free se 0.073, t=-2.48); vs naive half full-game team total **+0.211 pts** (t=+2.94). Regression slope 0.476, intercept 2.94 (model slope 0.530, intercept -2.96); share of ladders with Kalshi line above model 58.1%.
  - Interpretation: Kalshi 1H team-total lines track the full-game-implied model line within ~0.2-0.5 pts on average (vs residual sigma ~8.2 pts); they sit slightly above naive half full-game team total, consistent with the historical positive 1H share bias. No large systematic level mispricing is evident.
  - FG team-total tercile low: n=157, Kalshi median 53.68, model mu 53.60, Kalshi - model +0.08 pts.
  - FG team-total tercile mid: n=156, Kalshi median 56.40, model mu 56.46, Kalshi - model -0.06 pts.
  - FG team-total tercile high: n=152, Kalshi median 58.99, model mu 59.56, Kalshi - model -0.57 pts.
- **High-price rung alignment (1H TEAMTOTAL 85-90c YES, n=305)**: mean strike **47.64** vs full-game-line model 87.5% quantile **46.82** (difference **+0.82 pts**, se 0.09, t=+9.21); mean model p 0.849 vs mean ask 0.871 (mean model edge -3.16pp). The market asks slightly more than the full-game-line model fair value in this band (model says overpriced), while realized hits are reported in section 5.
- **Realized 2026-27 period scores vs full-game lines** (diagnostic from `game_lines.db` read-only, dates <= 2026-12-26):
| slice | n team-obs | resid vs model mean | se | t | fixed-share bias | Q1 fixed-0.25 bias | resid sigma |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-27 pre-window (<11-06) | 240 | -0.963 | 0.537 | -1.79 | -0.489 | -0.501 | 8.33 |
| 2026-27 window (11-06..12-26) | 644 | -0.384 | 0.313 | -1.23 | +0.003 | +0.020 | 7.93 |
| all 2026-27 | 884 | -0.541 | 0.270 | -2.00 | -0.131 | -0.121 | 8.04 |
- 2025-26 fit baseline fixed-half bias +0.484 pts (sigma 8.23). The 2026-27 window does not show a positive 1H scoring bias vs full-game lines (if anything slightly negative); so no systematic over/under-scoring regime explains a period-market edge.

## 4. OOS results — focus 85-90c and price-band near-miss (real asks, exact taker fee)
| market | band | side | n_oos | dates | mean ask/price | OOS hit | hit-price pp | OOS ROI | OOS date t (slate) | OOS date t (legacy close-time ET) | BH q global | exact inverse OOS ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1H_TEAMTOTAL | 80-85 | YES | 211 | 24 | 0.822 | 0.8199 | -0.23 | -2.11% | -0.71 | -0.69 | 0.996 | -19.59% |
| 1H_TEAMTOTAL | 80-85 | NO | 213 | 23 | 0.820 | 0.7793 | -4.04 | -6.77% | +0.06 | +0.06 | 0.996 | -3.47% |
| 1H_TEAMTOTAL | 85-90 | YES | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.32% | -0.55 | +0.24 | 0.996 | -41.04% |
| 1H_TEAMTOTAL | 85-90 | NO | 264 | 24 | 0.871 | 0.8561 | -1.45 | -2.78% | +0.69 | +1.20 | 0.996 | -15.03% |
| 1H_TEAMTOTAL | 90-95 | YES | 210 | 24 | 0.916 | 0.9429 | +2.73 | +1.87% | -0.45 | -0.46 | 0.996 | -52.32% |
| 1H_TEAMTOTAL | 90-95 | NO | 189 | 24 | 0.915 | 0.9206 | +0.59 | -0.44% | +1.27 | +0.64 | 0.996 | -36.41% |
| 1Q_TOTAL | 80-85 | YES | 110 | 24 | 0.821 | 0.8091 | -1.23 | -3.31% | -2.08 | -2.08 | 1 | -11.50% |
| 1Q_TOTAL | 80-85 | NO | 131 | 24 | 0.822 | 0.8321 | +0.97 | -0.65% | +0.16 | +0.16 | 0.996 | -20.63% |
| 1Q_TOTAL | 85-90 | YES | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | -0.69 | 0.996 | -31.73% |
| 1Q_TOTAL | 85-90 | NO | 145 | 24 | 0.871 | 0.8345 | -3.67 | -5.30% | +0.11 | +0.11 | 0.996 | +5.96% |
| 1Q_TOTAL | 90-95 | YES | 193 | 24 | 0.922 | 0.9016 | -1.99 | -3.22% | -1.71 | -1.71 | 1 | -9.18% |
| 1Q_TOTAL | 90-95 | NO | 200 | 24 | 0.921 | 0.9100 | -1.07 | -2.22% | +0.56 | +0.56 | 0.996 | -17.73% |
| 1H_TOTAL | 80-85 | YES | 162 | 24 | 0.821 | 0.8395 | +1.87 | +0.35% | -0.47 | +0.35 | 0.996 | -26.64% |
| 1H_TOTAL | 80-85 | NO | 170 | 24 | 0.820 | 0.8294 | +0.99 | -0.73% | +0.49 | +0.42 | 0.996 | -22.04% |
| 1H_TOTAL | 85-90 | YES | 193 | 24 | 0.871 | 0.8705 | -0.03 | -1.16% | -0.77 | -0.14 | 0.996 | -19.74% |
| 1H_TOTAL | 85-90 | NO | 185 | 24 | 0.870 | 0.8757 | +0.57 | -0.49% | +0.96 | +0.06 | 0.996 | -22.77% |
| 1H_TOTAL | 90-95 | YES | 264 | 24 | 0.922 | 0.9508 | +2.90 | +2.04% | -0.60 | -0.05 | 0.996 | -55.68% |
| 1H_TOTAL | 90-95 | NO | 257 | 24 | 0.921 | 0.9105 | -1.03 | -2.18% | -0.10 | -0.47 | 0.996 | -20.80% |

**Focus 85-90c key cells (full / train / OOS):**
- **1H_TEAMTOTAL|85-90|YES**: full n=305/34d, mean price 0.8706, hit 0.9049 (+3.44pp), ROI +2.77%, date t +0.28 (legacy +1.09), model edge -3.16pp, Brier mkt 0.0877 vs model 0.0887; OOS n=265/24d, hit 0.9019, ROI +2.32%, date t -0.55, q_global 0.996, folds+ 3/3.
- **1H_TEAMTOTAL|85-90|NO**: full n=369/39d, mean price 0.8707, hit 0.8509 (-1.98pp), ROI -3.38%, date t +0.18 (legacy +0.69), model edge -3.36pp, Brier mkt 0.1267 vs model 0.1276; OOS n=264/24d, hit 0.8561, ROI -2.78%, date t +0.69, q_global 0.996, folds+ 0/3.
- **1Q_TOTAL|85-90|YES**: full n=260/45d, mean price 0.8705, hit 0.8692 (-0.12pp), ROI -1.28%, date t -1.48 (legacy -1.48), model edge -3.34pp, Brier mkt 0.1135 vs model 0.1161; OOS n=137/23d, hit 0.8905, ROI +1.20%, date t -0.69, q_global 0.996, folds+ 2/3.
- **1Q_TOTAL|85-90|NO**: full n=272/46d, mean price 0.8710, hit 0.8860 (+1.51pp), ROI +0.58%, date t +1.31 (legacy +1.31), model edge -0.34pp, Brier mkt 0.1014 vs model 0.1008; OOS n=145/24d, hit 0.8345, ROI -5.30%, date t +0.11, q_global 0.996, folds+ 0/3.
- **1H_TOTAL|85-90|YES**: full n=383/46d, mean price 0.8712, hit 0.8590 (-1.22pp), ROI -2.52%, date t -1.47 (legacy -1.19), model edge -2.20pp, Brier mkt 0.1212 vs model 0.1229; OOS n=193/24d, hit 0.8705, ROI -1.16%, date t -0.77, q_global 0.996, folds+ 2/3.
- **1H_TOTAL|85-90|NO**: full n=368/46d, mean price 0.8709, hit 0.8886 (+1.77pp), ROI +0.87%, date t +1.39 (legacy +0.76), model edge -4.86pp, Brier mkt 0.0988 vs model 0.1038; OOS n=185/24d, hit 0.8757, ROI -0.49%, date t +0.96, q_global 0.996, folds+ 1/3.
- The flagship `1H_TEAMTOTAL 85-90 YES` reproduces the published MA-01 raw result (full n=305, 34 dates, mean ask 0.8706, hit 0.9049, ROI +2.77%, legacy date t ~1.09-1.10), but OOS is not statistically significant (slate-date t < 0, legacy date t not >=3), the full-game-line model fair p is slightly below ask (edge ~ -3.2pp), and BH q is far above 0.05. It is a watch item only, not an edge.
- 1Q TOTAL 85-90 YES has no positive raw edge (full ROI -1.28%, OOS +1.20% with negative slate t, OOS date p ~0.75). The 1Q team-total market itself does not exist in the local Kalshi panel.

## 5. Calibration (OOS pooled, exact ask/bid)
| market | band | side | n | mean price | hit | hit-price pp | ROI post-fee | Brier mkt | Brier model (normal) | mean model p | model edge pp |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1H_TEAMTOTAL | 80-85 | YES | 211 | 0.822 | 0.8199 | -0.23 | -2.11% | 0.1479 | 0.1493 | 0.805 | -3.22 |
| 1H_TEAMTOTAL | 80-85 | NO | 213 | 0.820 | 0.7793 | -4.04 | -6.77% | 0.1745 | 0.1757 | 0.792 | -4.42 |
| 1H_TEAMTOTAL | 85-90 | YES | 265 | 0.871 | 0.9019 | +3.05 | +2.32% | 0.0901 | 0.0914 | 0.850 | -3.11 |
| 1H_TEAMTOTAL | 85-90 | NO | 264 | 0.871 | 0.8561 | -1.45 | -2.78% | 0.1232 | 0.1254 | 0.844 | -3.62 |
| 1H_TEAMTOTAL | 90-95 | YES | 210 | 0.916 | 0.9429 | +2.73 | +1.87% | 0.0542 | 0.0569 | 0.903 | -2.22 |
| 1H_TEAMTOTAL | 90-95 | NO | 189 | 0.915 | 0.9206 | +0.59 | -0.44% | 0.0727 | 0.0731 | 0.897 | -2.77 |
| 1Q_TOTAL | 80-85 | YES | 110 | 0.821 | 0.8091 | -1.23 | -3.31% | 0.1532 | 0.1543 | 0.800 | -3.64 |
| 1Q_TOTAL | 80-85 | NO | 131 | 0.822 | 0.8321 | +0.97 | -0.65% | 0.1405 | 0.1411 | 0.816 | -2.10 |
| 1Q_TOTAL | 85-90 | YES | 137 | 0.870 | 0.8905 | +2.06 | +1.20% | 0.0973 | 0.0988 | 0.847 | -3.27 |
| 1Q_TOTAL | 85-90 | NO | 145 | 0.871 | 0.8345 | -3.67 | -5.30% | 0.1398 | 0.1396 | 0.870 | -1.08 |
| 1Q_TOTAL | 90-95 | YES | 193 | 0.922 | 0.9016 | -1.99 | -3.22% | 0.0890 | 0.0880 | 0.900 | -3.14 |
| 1Q_TOTAL | 90-95 | NO | 200 | 0.921 | 0.9100 | -1.07 | -2.22% | 0.0824 | 0.0824 | 0.919 | -1.19 |
| 1H_TOTAL | 80-85 | YES | 162 | 0.821 | 0.8395 | +1.87 | +0.35% | 0.1351 | 0.1298 | 0.818 | -1.82 |
| 1H_TOTAL | 80-85 | NO | 170 | 0.820 | 0.8294 | +0.99 | -0.73% | 0.1404 | 0.1395 | 0.775 | -6.04 |
| 1H_TOTAL | 85-90 | YES | 193 | 0.871 | 0.8705 | -0.03 | -1.16% | 0.1125 | 0.1114 | 0.863 | -1.82 |
| 1H_TOTAL | 85-90 | NO | 185 | 0.870 | 0.8757 | +0.57 | -0.49% | 0.1085 | 0.1088 | 0.824 | -5.59 |
| 1H_TOTAL | 90-95 | YES | 264 | 0.922 | 0.9508 | +2.90 | +2.04% | 0.0479 | 0.0472 | 0.909 | -2.27 |
| 1H_TOTAL | 90-95 | NO | 257 | 0.921 | 0.9105 | -1.03 | -2.18% | 0.0808 | 0.0800 | 0.880 | -5.12 |

**Model-vs-market calibration by model-probability bin, OOS YES (all prices):**
- 1H_TEAMTOTAL: n=3157, model Brier/logloss vs market: logloss model 0.5229 vs market 0.5177; linear calibration slope model 1.045 (intercept -0.021) vs market 1.060 (-0.036).
  - (0.0, 0.5]: n=1547, model p 0.270, ask 0.281, hit 0.258, hit-model -1.18pp, hit-ask -2.32pp.
  - (0.5, 0.7]: n=647, model p 0.601, ask 0.601, hit 0.597, hit-model -0.39pp, hit-ask -0.45pp.
  - (0.7, 0.8]: n=368, model p 0.753, ask 0.759, hit 0.772, hit-model +1.89pp, hit-ask +1.26pp.
  - (0.8, 0.85]: n=219, model p 0.826, ask 0.841, hit 0.877, hit-model +5.04pp, hit-ask +3.62pp.
  - (0.85, 0.9]: n=210, model p 0.872, ask 0.871, hit 0.914, hit-model +4.21pp, hit-ask +4.28pp.
  - (0.9, 0.95]: n=157, model p 0.925, ask 0.910, hit 0.924, hit-model -0.19pp, hit-ask +1.36pp.
  - (0.95, 1.0]: n=9, model p 0.954, ask 0.937, hit 0.889, hit-model -6.49pp, hit-ask -4.78pp.
- 1Q_TOTAL: n=2096, model Brier/logloss vs market: logloss model 0.5057 vs market 0.4978; linear calibration slope model 0.968 (intercept 0.017) vs market 1.001 (-0.017).
  - (0.0, 0.5]: n=1084, model p 0.229, ask 0.255, hit 0.238, hit-model +0.90pp, hit-ask -1.66pp.
  - (0.5, 0.7]: n=350, model p 0.605, ask 0.616, hit 0.566, hit-model -3.95pp, hit-ask -5.06pp.
  - (0.7, 0.8]: n=203, model p 0.754, ask 0.768, hit 0.778, hit-model +2.39pp, hit-ask +1.07pp.
  - (0.8, 0.85]: n=128, model p 0.828, ask 0.841, hit 0.836, hit-model +0.78pp, hit-ask -0.49pp.
  - (0.85, 0.9]: n=155, model p 0.878, ask 0.890, hit 0.897, hit-model +1.88pp, hit-ask +0.64pp.
  - (0.9, 0.95]: n=119, model p 0.923, ask 0.920, hit 0.916, hit-model -0.75pp, hit-ask -0.40pp.
  - (0.95, 1.0]: n=57, model p 0.959, ask 0.951, hit 0.930, hit-model -2.90pp, hit-ask -2.16pp.
- 1H_TOTAL: n=2984, model Brier/logloss vs market: logloss model 0.4686 vs market 0.4689; linear calibration slope model 1.056 (intercept -0.044) vs market 1.051 (-0.028).
  - (0.0, 0.5]: n=1406, model p 0.245, ask 0.239, hit 0.219, hit-model -2.64pp, hit-ask -1.96pp.
  - (0.5, 0.7]: n=505, model p 0.601, ask 0.575, hit 0.564, hit-model -3.68pp, hit-ask -1.06pp.
  - (0.7, 0.8]: n=314, model p 0.750, ask 0.730, hit 0.748, hit-model -0.21pp, hit-ask +1.85pp.
  - (0.8, 0.85]: n=186, model p 0.825, ask 0.814, hit 0.823, hit-model -0.29pp, hit-ask +0.89pp.
  - (0.85, 0.9]: n=233, model p 0.876, ask 0.874, hit 0.888, hit-model +1.20pp, hit-ask +1.46pp.
  - (0.9, 0.95]: n=207, model p 0.924, ask 0.907, hit 0.947, hit-model +2.29pp, hit-ask +3.94pp.
  - (0.95, 1.0]: n=133, model p 0.965, ask 0.950, hit 1.000, hit-model +3.55pp, hit-ask +5.00pp.
- Market prices are better calibrated than or equal to the simple full-game-line normal model in OOS Brier/logloss for all focus markets; the high-price 85-90c hits exceed both ask and model in the NBA 1H team-total sample, which is consistent with sampling noise/tail shape rather than a repeatable full-game-line mispricing.

## 6. Near-miss lines and exact inverse side
**Price-band near-miss** (80-85c and 90-95c) is in the table above. **Train-only near-miss selection** and **adjacent-strike ladder** results:

| selector | pooled OOS n | OOS dates | OOS ROI | OOS date t | exact inverse OOS ROI | folded ROI detail |
|---|---:|---:|---:|---:|---:|---|
| near_miss_top8_train_roi_pos_t_lt3 | 1279 | 24 | -1.16% | -0.06 | -21.74% | F1: n=335 roi=-1.39%; F2: n=482 roi=-0.29%; F3: n=462 roi=-1.91% |
| train_roi_positive_all | 1318 | 24 | -1.01% | +0.04 | -22.48% | F1: n=374 roi=-0.81%; F2: n=482 roi=-0.29%; F3: n=462 roi=-1.91% |

**Adjacent-strike near-miss lines around 85-90c legs (same game/team ladder, previous/next strike, same side):**
| market | side | direction | n full | mean price | hit | ROI full | date t full | n OOS | OOS ROI | OOS date t | exact inverse OOS ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1H_TEAMTOTAL | YES | lower_strike | 173 | 0.915 | 0.9595 | +3.74% | -0.42 | 166 | +3.55% | -0.60 | -64.75% |
| 1H_TEAMTOTAL | YES | higher_strike | 305 | 0.783 | 0.7803 | -2.47% | -1.01 | 265 | -0.16% | -1.31 | -25.01% |
| 1H_TEAMTOTAL | NO | lower_strike | 368 | 0.784 | 0.7772 | -3.07% | +1.76 | 264 | -4.31% | +0.69 | -12.23% |
| 1H_TEAMTOTAL | NO | higher_strike | 191 | 0.914 | 0.9162 | -0.88% | -0.10 | 148 | -1.26% | +0.45 | -28.69% |
| 1Q_TOTAL | YES | lower_strike | 251 | 0.924 | 0.8964 | -4.01% | -2.24 | 132 | -2.20% | -1.20 | -17.92% |
| 1Q_TOTAL | YES | higher_strike | 260 | 0.804 | 0.7962 | -3.15% | -2.05 | 137 | +1.23% | -0.69 | -27.83% |
| 1Q_TOTAL | NO | lower_strike | 272 | 0.810 | 0.8382 | +1.32% | +0.78 | 145 | -5.24% | -0.29 | -3.43% |
| 1Q_TOTAL | NO | higher_strike | 261 | 0.921 | 0.9234 | -0.79% | +0.90 | 144 | -3.52% | +0.32 | -6.25% |
| 1H_TOTAL | YES | lower_strike | 373 | 0.911 | 0.9062 | -1.66% | -1.35 | 190 | +0.95% | -0.46 | -41.00% |
| 1H_TOTAL | YES | higher_strike | 383 | 0.825 | 0.8146 | -3.03% | -1.27 | 193 | -0.11% | -0.32 | -24.13% |
| 1H_TOTAL | NO | lower_strike | 368 | 0.825 | 0.8424 | +0.34% | +0.64 | 185 | -0.33% | +0.87 | -22.94% |
| 1H_TOTAL | NO | higher_strike | 363 | 0.908 | 0.9063 | -1.32% | -0.03 | 184 | -3.34% | -0.46 | -9.25% |

- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) for every base cell is in the ledger and in the base-cell table. Low-price inverse legs carry exact-fee/spread drag; 22/24 inverse variants have negative OOS ROI (e.g., exact inverse of 1H TEAMTOTAL 85-90 YES OOS ROI about -41%). The high-vs-inverse paired difference is a price-band/fee/overround effect, not a two-way mispricing. Adjacent lower-strike 1H team-total lines (90-95c side) show positive raw ROI (+3.6% OOS, n=166) but do not pass date-cluster significance/BH gates.

## 7. Multiple testing, leakage checks, disposition
- **Ledger:** 110 variants logged in `/workspace/master-betting/research/freebuff_runs/fbqfs2026122818410030_multiple_testing_ledger.csv` (adjacent_strike=12, base_cell=24, exact_inverse=24, model_edge=48, selector=2); formal rows 74; global BH q<=0.05 formal rows: 0; certified gate-pass rows: 0.
- **Leakage checks:** max et_date=2026-12-26, max slate_date=2026-12-26; Nov28-29 excluded rows=0; quote_ts<tip_ts all=True; quote lag median=120m p10=120m p90=150m. Historical fits use only seasons {'1H_TEAMTOTAL': ['2025-26'], '1Q_TOTAL': ['2023-24', '2024-25', '2025-26'], '1H_TOTAL': ['2025-26']} (max date 2026-04-12); 2026-27 outcomes are diagnostic only; opening-line sensitivity logged separately; no synthetic/zero-vig asks; no maker claim.
- **Outcome validation (Kalshi `y` vs `game_lines.db` period scores, read-only):** 1H_TEAMTOTAL: matched 3916/4150 (94.4%), agreement 1.0000; 1H_TOTAL: matched 5570/5953 (93.6%), agreement 1.0000; 1Q_TOTAL: matched 3868/4136 (93.5%), agreement 1.0000. Mismatch counts are zero where matched; unmatched rows are missing period-score rows/date lookup.
- **Best formal OOS date-cluster t (n>=50):** V074 model_edge 1H_TOTAL|85-90|YES|edge_norm>0.02 n=74/18d, ROI +4.44%, date t +2.21, raw p 0.020, BH q 0.58. It fails the BH q<=0.05 / t>=3 gates and is a secondary control/rule cell, not a team-total base cell.
- **Disposition:** No variant promoted. Keep NBA 1H TEAMTOTAL 85-90c and its adjacent 90-95c lower-strike line as WATCH forward-shadow candidates on ET dates after 2026-12-26 with a pre-registered BH gate across the full period grid. Do not trade 1Q TOTAL 85-90c; do not infer maker fills; do not cite full-sample ROI without the OOS folds, exact inverse side, and multiple-testing ledger.

## 8. Files
- `research/freebuff_runs/fbqfs2026122818410030_1q_1h_team_total_mispricing_report.md` (this report)
- `research/freebuff_runs/fbqfs2026122818410030_1q_1h_team_total_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/fbqfs2026122818410030_multiple_testing_ledger.csv` (all variants)
- `research/freebuff_runs/fbqfs2026122818410030_work/` (final study script + historical model cache + build script)
