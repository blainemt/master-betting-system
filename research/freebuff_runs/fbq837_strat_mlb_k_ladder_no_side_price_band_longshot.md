# FBQ-837: Kalshi 2026 MLB Strikeout Ladder NO-Side and Price-Band Favorite-Longshot Audit (High-Rung YES Rich After Fee? NO at 1-Bid; Ladder Monotonicity and Implied-Distribution Coherence; Quote Timing; New Walk-Forward Features)

Research only. Zero live wiring. Read-only derived parquets / JSON / CSV and read-only SQLite audit (`?mode=ro`); no bets/orders/API calls; no secrets; no git commit/push; local lightweight Python + NumPy/SciPy/scikit-learn compute.

Generated: 2026-12-27T13:40:02.134757+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Gates:** B1_market_close=INCONCLUSIVE (no local real-vig MLB book baseline; fs_parlay_legs MLB=0, odds_hist.db MLB=0, odds_api_historical sport=mlb absent, shadow_sim MLB=0); 2026 KXMLBKS ET dates=184 (>=15 gate=True); Dec-2026 quote_time_log MLB rows=0 (secondary forward check INCONCLUSIVE); dual-baseline satisfied=False.
- **Verdict note:** EDGE is structurally blocked because real-vig B1_market_close MLB prop prices are absent locally (dual-baseline gate not satisfiable). The 2026 KXMLBKS real-ask tests did not satisfy the combined Kalshi-mid OOS gain + fee-adjusted real-ask ROI gates with BH/Holm and per-month coverage; ladder mid curves are already coherent and the market price is close to realized. Best possible label remains INCONCLUSIVE/DEPLOYABLE FIX pending 2027 forward shadow; observed tests give NO EDGE.

## 0. Strongest counterargument first

- NO on far rungs pays little per contract, so the exact taker fee `ceil(0.07 * p * (1 - p) * 100) / 100` takes a large share of any edge. Liquidity is thin on far rungs, one blowup start (a 9-12 K game) wipes out many small NO wins, and one 2026 Kalshi season cannot establish a durable edge.
- The ladder mid quotes are already almost perfectly coherent per pitcher in the tradeable panel: only 2/4429 ladders (0.05%) have any upward mid move > 0.1c, mean absolute isotonic residual is 0.0000, and rows with |resid|>0.005 = 2. Even before the spread filter only 54/4435 ladders (1.22%) are non-monotone, from wide-spread quotes. The literal game-level event_ticker mixes two starting pitchers (both ladders share the same event_ticker), which produces apparent non-monotonicity only when the two pitchers' curves are mixed together.
- No real-vig MLB book (`consensus_main`) baseline exists locally, so B1_market_close is INCONCLUSIVE by construction. EDGE cannot be claimed; the strongest possible label is DEPLOYABLE FIX pending 2027 forward shadow, and no candidate cleared that bar.

## 1. Data and panel audit

- Kalshi 2026 KXMLBKS derived panel (`fbq529_work/kalshi_k_quotes.parquet`): raw quote rows=31,815; matched pitcher rows=31,815; unmatched pitcher rows=429; valid yes/no result rows=31,386; result vs box-score inconsistent=0; pre-tip quoted rows before spread filter=31,310.
- Analysis panel after real pre-tip bid/ask, spread <= 0.05, DNP (BF>=1) filters: rows=28,604; pitcher ladders=4,429; game-level event_tickers=2,380; games=2,379; pitchers=273; ET dates=184 (2026-03-25..2026-09-27); rungs/ladder mean=6.46, median=7; quote_ts ET-date mismatch rows=0.
- **Event-ticker structure:** event_ticker is game-level and contains BOTH starting pitchers' ladders (2105/2398 events have >1 pitcher title); the pitcher ladder key is ticker.rsplit('-',1)[0].
- Rung distance from event/ladder median rung (`delta_med`): {"-5": 8, "-4": 289, "-3": 2745, "-2": 3841, "-1": 4224, "0": 4354, "1": 4257, "2": 4048, "3": 3613, "4": 1200, "5": 23, "6": 2}. Rung buckets: {"<=-2": 6883, ">=+3": 4838, "0": 4354, "+1": 4257, "-1": 4224, "+2": 4048}. Parent-compatible rung families: {"normal_or_below": 13994, "high_alt": 6397, "alt_plus1": 4188, "alt_plus2": 4025}.
- Spread quantiles: {"0.0": 0.009999999999999898, "0.1": 0.009999999999999995, "0.25": 0.010000000000000009, "0.5": 0.010000000000000009, "0.75": 0.020000000000000018, "0.9": 0.03999999999999998, "0.95": 0.040000000000000036, "1.0": 0.050000000000000044}; spread buckets: {"<=1c": 16210, "2-3c": 9048, "4-5c": 3346}.
- Liquidity tercile: open_interest is 100% null in the derived parquet; volume_fp is full-lifetime (post-tip) volume and is NOT used. Liquidity tercile uses pre-tip n_pre_candles. n_pre_candles quantiles={"0.0": 1.0, "0.1": 10.0, "0.25": 13.0, "0.5": 16.0, "0.75": 19.0, "0.9": 21.0, "1.0": 44.0}; tercile cuts={"high": {"min": 19, "max": 44, "median": 20.0, "size": 8877}, "low": {"min": 1, "max": 14, "median": 12.0, "size": 10206}, "mid": {"min": 15, "max": 18, "median": 16.0, "size": 9521}}.
- Quote availability: {"yes_ask_6h": 27709, "yes_bid_6h": 27709, "yes_ask_60m": 28552, "yes_bid_60m": 0, "yes_ask_pre": 28604, "yes_bid_pre": 28604}. `yes_bid_60m` is absent from the derived panel, so NO-side pricing at 60m is not available; 6h and pre have both bid and ask.
- Monthly coverage (filtered panel):

| month | rows | games | ladders | ET dates |
|---|---:|---:|---:|---:|
| 2026-03 | 445 | 76 | 146 | 7 |
| 2026-04 | 3915 | 382 | 723 | 30 |
| 2026-05 | 4829 | 414 | 763 | 31 |
| 2026-06 | 5010 | 390 | 712 | 30 |
| 2026-07 | 4753 | 358 | 667 | 28 |
| 2026-08 | 5472 | 409 | 771 | 31 |
| 2026-09 | 4180 | 350 | 647 | 27 |

- Data inventory / CoS-064 checks (read-only):
  - `fs_parlay_legs.parquet`: rows=949971, sports={'NBA': 779307, 'NFL': 82076, 'NCAAB': 68286, 'NHL': 20302}, MLB rows=0; translated_main_fair rows used=0.
  - `data/odds_hist.db` (`?mode=ro`): tables=['events', 'prop_lines', 'ledger', 'runs'], events_mlb_rows=0, prop_lines_mlb_rows=0.
  - `odds_api_historical`: sport_dirs=['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl'], has_mlb=False; `shadow_sim.parquet`: {'rows': 9989, 'sports': {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, 'mlb_rows': 0}; maker_fill_simulator present=True (no maker claim).
  - Dec-2026 `quote_time_log`: rows=3125146, unique legs=69693, ET dates=26, MLB rows=0; `results.jsonl` rows=31540, MLB rows=0.

## 2. Reliability tables: YES at yes_ask_pre and NO at 1 - yes_bid_pre

Exact per-contract fee `ceil(0.07 * p * (1 - p) * 100) / 100`; one contract per row; ROI = sum(profit)/sum(stake). These tables are descriptive across full-season 2026; formal OOS ROI/EDGE tests are in sections 2b/4/5 and use the Jun-Sep scored months only. Full grid (price band x rung bucket x spread bucket x liquidity tercile, n>=10) is in the JSON. Note: near-median rungs almost never quote below 10c, so a price-band-matched near-rung placebo cell exists only in the 10-20c band and the pooled 2-20c aggregate (and is absent in 2-5c and 5-10c).

### YES side (ask = yes_ask_pre) by price band

| price band | n | ET dates | hit | mean ask | mean fee | hit-ask | hit-mid | ROI | P&L $ | stake $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0-2c | 11 | 11 | 0.0000 | 0.0200 | 0.0100 | -2.00% | -1.27% | -100.00% | $-0.33 | $0.33 |
| 2-5c | 912 | 178 | 0.0515 | 0.0458 | 0.0100 | 0.58% | 1.64% | -7.57% | $-3.85 | $50.85 |
| 5-10c | 3742 | 184 | 0.0778 | 0.0776 | 0.0100 | 0.01% | 0.96% | -11.25% | $-36.89 | $327.89 |
| 10-20c | 4268 | 184 | 0.1485 | 0.1504 | 0.0125 | -0.19% | 0.69% | -8.81% | $-61.28 | $695.28 |
| 20-35c | 4268 | 184 | 0.2755 | 0.2764 | 0.0200 | -0.09% | 0.78% | -7.04% | $-89.00 | $1,265.00 |
| 35-50c | 3663 | 184 | 0.4150 | 0.4278 | 0.0200 | -1.29% | -0.58% | -7.34% | $-120.40 | $1,640.40 |
| 50-65c | 3469 | 184 | 0.5699 | 0.5817 | 0.0200 | -1.18% | -0.41% | -5.28% | $-110.23 | $2,087.23 |
| 65-80c | 3439 | 183 | 0.7200 | 0.7326 | 0.0200 | -1.27% | -0.28% | -4.34% | $-112.35 | $2,588.35 |
| 80-90c | 2986 | 182 | 0.8476 | 0.8585 | 0.0117 | -1.08% | -0.03% | -2.59% | $-67.40 | $2,598.40 |
| 90-98c | 1845 | 180 | 0.9257 | 0.9306 | 0.0100 | -0.49% | 0.79% | -1.58% | $-27.47 | $1,735.47 |
| 98-100c | 1 | 1 | 1.0000 | 0.9900 | 0.0100 | 1.00% | 3.00% | 0.00% | $0.00 | $1.00 |

- YES marginal by rung_b: +1 n=4257 hit=0.2725 ask=0.2794 ROI=-8.70%; +2 n=4048 hit=0.1527 ask=0.1584 ROI=-11.12%; -1 n=4224 hit=0.6212 ask=0.6211 ROI=-3.08%; 0 n=4354 hit=0.4295 ask=0.4425 ROI=-7.12%; <=-2 n=6883 hit=0.8296 ask=0.8381 ROI=-2.63%; >=+3 n=4838 hit=0.0783 ask=0.0807 ROI=-13.77%
- YES marginal by spb: 2-3c n=9048 hit=0.4246 ask=0.4266 ROI=-3.85%; 4-5c n=3346 hit=0.5158 ask=0.5297 ROI=-5.20%; <=1c n=16210 hit=0.4191 ask=0.4262 ROI=-5.31%
- YES marginal by liq: high n=8877 hit=0.4494 ask=0.4551 ROI=-4.74%; low n=10206 hit=0.4139 ask=0.4283 ROI=-6.63%; mid n=9521 hit=0.4357 ask=0.4337 ROI=-3.06%

### NO side (ask = 1 - yes_bid_pre) by price band

| price band | n | ET dates | hit | mean ask | mean fee | hit-ask | hit-mid | ROI | P&L $ | stake $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2-5c | 4 | 4 | 0.0000 | 0.0375 | 0.0100 | -3.75% | -3.25% | -100.00% | $-0.19 | $0.19 |
| 5-10c | 1387 | 172 | 0.0692 | 0.0870 | 0.0100 | -1.78% | -0.71% | -28.66% | $-38.57 | $134.57 |
| 10-20c | 3164 | 183 | 0.1410 | 0.1516 | 0.0125 | -1.06% | 0.05% | -14.10% | $-73.20 | $519.20 |
| 20-35c | 3514 | 183 | 0.2644 | 0.2770 | 0.0200 | -1.26% | -0.25% | -10.98% | $-114.55 | $1,043.55 |
| 35-50c | 3603 | 184 | 0.4266 | 0.4286 | 0.0200 | -0.20% | 0.62% | -4.90% | $-79.17 | $1,616.17 |
| 50-65c | 3593 | 184 | 0.5803 | 0.5819 | 0.0200 | -0.16% | 0.53% | -3.59% | $-77.70 | $2,162.70 |
| 65-80c | 4163 | 184 | 0.7202 | 0.7340 | 0.0200 | -1.38% | -0.54% | -4.49% | $-140.89 | $3,138.89 |
| 80-90c | 4076 | 184 | 0.8437 | 0.8589 | 0.0116 | -1.52% | -0.67% | -3.08% | $-109.19 | $3,548.19 |
| 90-98c | 4848 | 184 | 0.9235 | 0.9430 | 0.0100 | -1.95% | -0.97% | -3.10% | $-143.01 | $4,620.01 |
| 98-100c | 252 | 97 | 0.9365 | 0.9948 | 0.0052 | -5.83% | -3.81% | -6.35% | $-16.00 | $252.00 |

- NO marginal by rung_b: +1 n=4257 hit=0.7275 ask=0.7379 ROI=-3.83%; +2 n=4048 hit=0.8473 ask=0.8593 ROI=-2.80%; -1 n=4224 hit=0.3788 ask=0.3959 ROI=-8.89%; 0 n=4354 hit=0.5705 ask=0.5726 ROI=-3.71%; <=-2 n=6883 hit=0.1704 ask=0.1838 ROI=-14.11%; >=+3 n=4838 hit=0.9217 ask=0.9378 ROI=-2.74%
- NO marginal by spb: 2-3c n=9048 hit=0.5754 ask=0.5971 ROI=-5.99%; 4-5c n=3346 hit=0.4842 ask=0.5144 ROI=-8.44%; <=1c n=16210 hit=0.5809 ask=0.5838 ROI=-3.20%
- NO marginal by liq: high n=8877 hit=0.5506 ask=0.5613 ROI=-4.71%; low n=10206 hit=0.5861 ask=0.5917 ROI=-3.37%; mid n=9521 hit=0.5643 ask=0.5846 ROI=-5.98%

### H1 low-YES-price 2-20c region (descriptive, all 2026)

- YES side, far rung delta_med>=+2: n=7929, hit=0.1005, mean ask=0.1011, mean fee=0.0106, hit-ask=-0.06%, ROI=-10.02%, P&L=$-88.79 on stake $885.79.
- YES side, near rung delta_med<=+1: n=673, hit=0.1679, mean ask=0.1582, hit-ask=0.97%, ROI=-2.37%.
- NO side, far rung delta_med>=+2: n=7929, hit=0.8995, mean ask=0.9172, mean fee=0.0100, hit-ask=-1.78%, ROI=-2.99%, P&L=$-220.11 on stake $7,352.11.
- NO side, near rung delta_med<=+1: n=673, hit=0.8321, mean ask=0.8634, hit-ask=-3.13%, ROI=-4.85%.

### 2b. Formal H1 OOS cells (Jun-Sep scored months, real ask, exact fee, n>=50)

| side | cell | n | hit | mean ask | fee | hit-ask | ROI | gid 95% CI | date 95% CI | q_BH | Holm | block gate | placebo n | placebo ask | placebo ROI |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|---:|---:|
| YES | YES_2-20c_far_all | 5585 | 0.1053 | 0.1067 | 0.0109 | -0.14% | -10.44% | [-19.33%, -1.34%] | [-19.65%, -1.33%] | 1.0000 | 1.0000 | True | 361 | 0.1735 | -3.48% |
| NO | NO_2-20c_far_all | 5585 | 0.8947 | 0.9093 | 0.0103 | -1.46% | -2.72% | [-3.88%, -1.58%] | [-3.90%, -1.53%] | 1.0000 | 1.0000 | True | 361 | 0.8425 | -4.55% |
| YES | YES_2-5c_>=+3_low | 180 | 0.0389 | 0.0468 | 0.0100 | -0.79% | -31.57% | [-79.88%, 20.00%] | [-77.70%, 19.35%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| YES | YES_2-5c_>=+3_mid | 168 | 0.0417 | 0.0467 | 0.0100 | -0.51% | -26.55% | [-78.63%, 28.21%] | [-75.88%, 27.80%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| YES | YES_2-5c_>=+3_high | 104 | 0.0769 | 0.0460 | 0.0100 | 3.10% | 37.46% | [-47.83%, 134.11%] | [-43.29%, 126.88%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| YES | YES_5-10c_+2_low | 126 | 0.1111 | 0.0891 | 0.0100 | 2.20% | 12.09% | [-37.79%, 71.85%] | [-40.22%, 75.58%] | 1.0000 | 1.0000 | False | 5 | 0.0960 | -100.00% |
| YES | YES_5-10c_+2_mid | 106 | 0.1038 | 0.0876 | 0.0100 | 1.61% | 6.28% | [-51.12%, 68.86%] | [-46.87%, 67.13%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| YES | YES_5-10c_+2_high | 76 | 0.0921 | 0.0880 | 0.0100 | 0.41% | -6.04% | [-60.47%, 63.27%] | [-65.72%, 68.20%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| YES | YES_5-10c_>=+3_low | 854 | 0.0691 | 0.0752 | 0.0100 | -0.61% | -18.91% | [-39.11%, 2.19%] | [-37.01%, 1.07%] | 1.0000 | 1.0000 | True | 5 | 0.0960 | -100.00% |
| YES | YES_5-10c_>=+3_mid | 800 | 0.0825 | 0.0766 | 0.0100 | 0.59% | -4.68% | [-26.75%, 17.43%] | [-25.80%, 17.56%] | 1.0000 | 1.0000 | True | NA | NA | NA |
| YES | YES_5-10c_>=+3_high | 633 | 0.0711 | 0.0775 | 0.0100 | -0.64% | -18.77% | [-41.83%, 5.42%] | [-43.87%, 7.11%] | 1.0000 | 1.0000 | True | NA | NA | NA |
| YES | YES_10-20c_+2_low | 614 | 0.1124 | 0.1502 | 0.0121 | -3.78% | -30.78% | [-45.86%, -15.11%] | [-45.12%, -15.94%] | 1.0000 | 1.0000 | True | 124 | 0.1712 | -35.09% |
| YES | YES_10-20c_+2_mid | 613 | 0.1827 | 0.1537 | 0.0127 | 2.90% | 9.77% | [-7.86%, 27.85%] | [-5.14%, 25.17%] | 1.0000 | 1.0000 | True | 140 | 0.1763 | 11.15% |
| YES | YES_10-20c_+2_high | 604 | 0.1589 | 0.1548 | 0.0127 | 0.41% | -5.11% | [-22.11%, 12.07%] | [-21.57%, 11.83%] | 1.0000 | 1.0000 | True | 92 | 0.1767 | 18.31% |
| YES | YES_10-20c_>=+3_low | 207 | 0.1353 | 0.1309 | 0.0105 | 0.43% | -4.34% | [-36.71%, 29.65%] | [-38.53%, 31.68%] | 1.0000 | 1.0000 | False | 124 | 0.1712 | -35.09% |
| YES | YES_10-20c_>=+3_mid | 230 | 0.1348 | 0.1321 | 0.0103 | 0.27% | -5.40% | [-35.39%, 26.43%] | [-36.56%, 29.54%] | 1.0000 | 1.0000 | False | 140 | 0.1763 | 11.15% |
| YES | YES_10-20c_>=+3_high | 266 | 0.1053 | 0.1326 | 0.0106 | -2.73% | -26.47% | [-51.59%, -0.16%] | [-50.61%, 1.20%] | 1.0000 | 1.0000 | True | 92 | 0.1767 | 18.31% |
| NO | NO_2-5c_>=+3_low | 180 | 0.9611 | 0.9731 | 0.0088 | -1.19% | -2.11% | [-5.11%, 0.56%] | [-5.07%, 0.46%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| NO | NO_2-5c_>=+3_mid | 168 | 0.9583 | 0.9690 | 0.0096 | -1.07% | -2.07% | [-5.28%, 0.88%] | [-5.25%, 0.73%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| NO | NO_2-5c_>=+3_high | 104 | 0.9231 | 0.9704 | 0.0093 | -4.73% | -5.78% | [-11.36%, -0.91%] | [-10.90%, -1.17%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| NO | NO_5-10c_+2_low | 126 | 0.8889 | 0.9285 | 0.0100 | -3.96% | -5.29% | [-11.53%, 0.07%] | [-11.79%, 0.27%] | 1.0000 | 1.0000 | False | 5 | 0.9300 | 6.38% |
| NO | NO_5-10c_+2_mid | 106 | 0.8962 | 0.9297 | 0.0100 | -3.35% | -4.63% | [-11.05%, 1.27%] | [-10.84%, 0.89%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| NO | NO_5-10c_+2_high | 76 | 0.9079 | 0.9266 | 0.0100 | -1.87% | -3.06% | [-10.24%, 2.80%] | [-10.87%, 3.18%] | 1.0000 | 1.0000 | False | NA | NA | NA |
| NO | NO_5-10c_>=+3_low | 854 | 0.9309 | 0.9432 | 0.0100 | -1.23% | -2.34% | [-4.23%, -0.53%] | [-4.15%, -0.69%] | 1.0000 | 1.0000 | True | 5 | 0.9300 | 6.38% |
| NO | NO_5-10c_>=+3_mid | 800 | 0.9175 | 0.9396 | 0.0100 | -2.21% | -3.38% | [-5.41%, -1.38%] | [-5.40%, -1.47%] | 1.0000 | 1.0000 | True | NA | NA | NA |
| NO | NO_5-10c_>=+3_high | 633 | 0.9289 | 0.9371 | 0.0100 | -0.82% | -1.92% | [-4.16%, 0.19%] | [-4.35%, 0.41%] | 1.0000 | 1.0000 | True | NA | NA | NA |
| NO | NO_10-20c_+2_low | 614 | 0.8876 | 0.8659 | 0.0110 | 2.18% | 1.23% | [-1.68%, 3.99%] | [-1.50%, 3.83%] | 1.0000 | 1.0000 | True | 124 | 0.8455 | 2.38% |
| NO | NO_10-20c_+2_mid | 613 | 0.8173 | 0.8611 | 0.0111 | -4.38% | -6.30% | [-9.78%, -2.93%] | [-9.23%, -3.44%] | 1.0000 | 1.0000 | True | 140 | 0.8394 | -7.90% |
| NO | NO_10-20c_+2_high | 604 | 0.8411 | 0.8588 | 0.0113 | -1.78% | -3.34% | [-6.63%, -0.07%] | [-6.62%, -0.16%] | 1.0000 | 1.0000 | True | 92 | 0.8386 | -9.48% |
| NO | NO_10-20c_>=+3_low | 207 | 0.8647 | 0.8864 | 0.0101 | -2.16% | -3.54% | [-8.89%, 1.57%] | [-9.29%, 1.89%] | 1.0000 | 1.0000 | False | 124 | 0.8455 | 2.38% |
| NO | NO_10-20c_>=+3_mid | 230 | 0.8652 | 0.8838 | 0.0102 | -1.86% | -3.22% | [-8.29%, 1.51%] | [-8.79%, 1.71%] | 1.0000 | 1.0000 | False | 140 | 0.8394 | -7.90% |
| NO | NO_10-20c_>=+3_high | 266 | 0.8947 | 0.8820 | 0.0103 | 1.28% | 0.28% | [-3.91%, 4.30%] | [-4.17%, 4.14%] | 1.0000 | 1.0000 | True | 92 | 0.8386 | -9.48% |

- Positive point-estimate candidate cells (context, not gate pass): 7 listed; top: YES_2-5c_>=+3_high ROI=37.46% n=104 dateCIlow=-43.29% gateBlocks=False; YES_5-10c_+2_low ROI=12.09% n=126 dateCIlow=-40.22% gateBlocks=False; YES_10-20c_+2_mid ROI=9.77% n=613 dateCIlow=-5.14% gateBlocks=True; YES_5-10c_+2_mid ROI=6.28% n=106 dateCIlow=-46.87% gateBlocks=False; new_team_rest7_YES_signed_high ROI=3.30% n=2414 dateCIlow=-2.88% gateBlocks=False; NO_10-20c_+2_low ROI=1.23% n=614 dateCIlow=-1.50% gateBlocks=True; NO_10-20c_>=+3_high ROI=0.28% n=266 dateCIlow=-4.17% gateBlocks=True.

## 3. Ladder monotonicity and implied-distribution coherence

- **Tradeable panel (spread <= 0.05, used for residual/model tests):** 28,604 rows / 4429 pitcher ladders. Non-monotone ladders (any upward mid move > 0.1c) = 2 (0.05%), violating rungs=2, max upward move=0.0300.
- **Pre-spread-filter quoted panel:** 31,310 rows / 4435 ladders. Non-monotone ladders = 54 (1.22%), violating rungs=57, max upward move=0.3900 (driven by wide-spread quotes; wide-spread midpoints are noisy).
- Literal game-level event_ticker non-monotone count = 1725/2380; literal event_ticker mixes the two starting pitchers; apparent non-monotonicity there is cross-pitcher, not within-ladder.
- Isotonic projection (PAVA non-increasing, tradeable panel): mean |resid|=0.0000, max |resid|=0.0150, rows |resid|>0.005=2 (resid>+0.001 rows=2, resid<-0.001 rows=2).
- Implied pmf negative mass (upward survival step / total variation): mean=0.0000, max=0.0353, ladders with negative mass=2/4429.
- Implied K dispersion on well-covered no-gap ladders (n=90): implied mean=4.4520 vs empirical=4.3444; implied variance=4.1113 vs empirical=5.1272; implied variance/mean=0.9235 vs empirical=1.1802; fraction ladders implied var>mean=5.56%.
- H2 OOS residual test: residual is zero on almost all rows, so the residual model reduces to calibration of logit(mid). Result: see section 5 (no OOS Brier/log-loss gain vs Kalshi mid; residual-sign ROI cells have n<50 and cannot be gated).

## 4. Quote timing (6h vs 60m vs pre-tip)

- Availability: {"6h": 27709, "60m": 28552, "pre": 28604}; rows with all three asks=27,709.
- Mean YES ask: 6h=0.4420, 60m=0.4381, pre=0.4384.
- Drift pre - 6h (same rung): n=27,709, mean=-0.0031, median=0.0000, q10=-0.0300, q90=0.0200, frac up=31.99%, frac down=39.16%, frac |drift|>=5c=4.97%.
- Drift pre - 60m (same rung): n=28,552, mean=0.0003, median=0.0000, q10=-0.0100, q90=0.0100, frac up=19.83%, frac down=16.85%, frac |drift|>=5c=0.44%.
- Reliability by timing (YES side, all rows at that quote time):

| timing | n | hit | mean ask | mean fee | hit-ask | ROI |
|---|---:|---:|---:|---:|---:|---:|
| 6h | 27709 | 0.4327 | 0.4420 | 0.0157 | -0.92% | -5.44% |
| 60m | 28552 | 0.4324 | 0.4381 | 0.0157 | -0.57% | -4.73% |
| pre | 28604 | 0.4321 | 0.4384 | 0.0157 | -0.63% | -4.84% |

- Low-YES-price 2-20c timing cells (YES and NO where bid exists):
  - 6h YES low 2-20c all: n=8296, hit=0.1064, mean ask=0.1067, hit-ask=-0.03%, ROI=-9.46%, P&L=$-92.29.
  - 6h YES low 2-20c far rung: n=7693, hit=0.1010, mean ask=0.1026, hit-ask=-0.16%, ROI=-10.77%.
  - 6h NO low 2-20c all: n=8296, hit=0.8936, mean ask=0.9198, hit-ask=-2.62%, ROI=-3.85%, P&L=$-296.74.
  - 6h NO low 2-20c far rung: n=7693, hit=0.8990, mean ask=0.9230, hit-ask=-2.40%, ROI=-3.59%.
  - 60m YES low 2-20c all: n=8579, hit=0.1065, mean ask=0.1051, hit-ask=0.14%, ROI=-8.12%, P&L=$-80.74.
  - 60m YES low 2-20c far rung: n=7916, hit=0.1012, mean ask=0.1007, hit-ask=0.05%, ROI=-9.06%.
  - pre YES low 2-20c all: n=8602, hit=0.1058, mean ask=0.1056, hit-ask=0.02%, ROI=-9.14%, P&L=$-91.53.
  - pre YES low 2-20c far rung: n=7929, hit=0.1005, mean ask=0.1011, hit-ask=-0.06%, ROI=-10.02%.
  - pre NO low 2-20c all: n=8602, hit=0.8942, mean ask=0.9130, hit-ask=-1.88%, ROI=-3.13%, P&L=$-248.68.
  - pre NO low 2-20c far rung: n=7929, hit=0.8995, mean ask=0.9172, hit-ask=-1.78%, ROI=-2.99%.
- Formal timing OOS cells (Jun-Sep scored, low YES 2-20c & far rung delta>=+2; price-band-matched placebo cell = same low YES 2-20c band with near rung delta<=+1):
  - pre_YES_lowYES2_20c_far: n=5458, hit=0.1033, mean ask=0.1044, ROI=-10.19%, gid CI=[-19.02%,-1.01%], date CI=[-19.56%,-0.86%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=276 ask=0.1654 ROI=4.67%.
  - pre_NO_lowYES2_20c_far: n=5458, hit=0.8967, mean ask=0.9117, ROI=-2.73%, gid CI=[-3.87%,-1.62%], date CI=[-3.90%,-1.54%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=276 ask=0.8507 ROI=-5.93%.
  - 6h_YES_lowYES2_20c_far: n=5308, hit=0.1036, mean ask=0.1061, ROI=-11.22%, gid CI=[-20.02%,-2.14%], date CI=[-20.24%,-2.07%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=214 ask=0.1667 ROI=7.94%.
  - 6h_NO_lowYES2_20c_far: n=5308, hit=0.8964, mean ask=0.9142, ROI=-3.00%, gid CI=[-4.15%,-1.89%], date CI=[-4.17%,-1.86%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=214 ask=0.8550 ROI=-7.23%.
  - 60m_YES_lowYES2_20c_far: n=5437, hit=0.1035, mean ask=0.1040, ROI=-9.67%, gid CI=[-18.58%,-0.59%], date CI=[-18.97%,-0.45%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=260 ask=0.1660 ROI=6.50%.

## 5. New walk-forward candidate features

- Definitions: `new_team_rest7`: Pitcher team games played in prior 7 calendar days (games table, strictly prior ET date). `new_k_luck_career`: Career prior (box_starters) K minus league K/BF expected K, shrunk / (prior BF + 100); hidden-luck proxy. `new_opp_recent_k10`: Opponent team K/PA over prior 10 calendar days from Statcast batter-game (bg) mapped via starting lineups, shrunk with 50 PA at league K/PA. `new_mom_6h`: Market microstructure: yes_ask_pre - yes_ask_6h (late price drift; missing filled 0). `new_n_pre_candles`: Market microstructure/liquidity: number of pre-tip 1-min candlesticks.
- Stats: {"new_team_rest7": {"n_nonnull": 28604, "missing": 0, "mean": 6.001433365962803, "std": 0.926032047403129, "q10": 5.0, "q50": 6.0, "q90": 7.0}, "new_k_luck_career": {"n_nonnull": 28604, "missing": 0, "mean": 0.010060609358235691, "std": 0.03642466939965196, "q10": -0.033570394237565186, "q50": 0.007914552390741757, "q90": 0.05956226332124499}, "new_opp_recent_k10": {"n_nonnull": 28604, "missing": 0, "mean": 0.22137506990632894, "std": 0.028709177559818326, "q10": 0.18589739237800967, "q50": 0.22011045003851953, "q90": 0.2597799461221989}, "new_mom_6h": {"n_nonnull": 28604, "missing": 0, "mean": -0.00304572787022794, "std": 0.032107845224052, "q10": -0.03, "q50": 0.0, "q90": 0.020000000000000018}, "new_n_pre_candles": {"n_nonnull": 28604, "missing": 0, "mean": 15.936407495455182, "std": 4.573516256133864, "q10": 10.0, "q50": 16.0, "q90": 21.0}}
- Source-table features: ['new_team_rest7', 'new_k_luck_career', 'new_opp_recent_k10']; market-microstructure features: ['new_mom_6h', 'new_n_pre_candles'].
- Monthly expanding walk-forward folds (Apr-May burn-in; scored Jun-Sep; zero game_pk overlap):
  - 2026-06: n_train=9189, n_test=5010, train_max=2026-05-31, test_min=2026-06-01, gid_overlap=0, test ET dates=30.
  - 2026-07: n_train=14199, n_test=4753, train_max=2026-06-30, test_min=2026-07-01, gid_overlap=0, test ET dates=28.
  - 2026-08: n_train=18952, n_test=5472, train_max=2026-07-31, test_min=2026-08-01, gid_overlap=0, test ET dates=31.
  - 2026-09: n_train=24424, n_test=4180, train_max=2026-08-31, test_min=2026-09-01, gid_overlap=0, test ET dates=27.
- OOS pooled scores (n=19415):

| model | OOS Brier | Brier mid | gain Brier | OOS logloss | logloss mid | gain logloss | gain Brier gid CI | gain logloss gid CI | q_BH(Brier vs mid) | Holm(Brier vs mid) |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| CAL_ONLY | 0.1603 | 0.1602 | -0.0000 | 0.4897 | 0.4897 | -0.0001 | [0.0000,0.0000] | [0.0000,0.0000] | 1.0000 | 1.0000 |
| COH_RESID | 0.1603 | 0.1602 | -0.0000 | 0.4897 | 0.4897 | -0.0001 | [-0.0000,0.0000] | [-0.0000,0.0000] | 1.0000 | 1.0000 |
| COMBINED | 0.1603 | 0.1602 | -0.0001 | 0.4900 | 0.4897 | -0.0003 | [-0.0004,0.0002] | [-0.0010,0.0006] | 1.0000 | 1.0000 |
| DRIFT_6H | 0.1603 | 0.1602 | -0.0001 | 0.4897 | 0.4897 | -0.0001 | [-0.0002,0.0002] | [-0.0005,0.0004] | 1.0000 | 1.0000 |
| DRIFT_60M | 0.1603 | 0.1602 | -0.0001 | 0.4898 | 0.4897 | -0.0001 | [-0.0001,0.0000] | [-0.0001,0.0000] | 1.0000 | 1.0000 |
| NEW_new_team_rest7 | 0.1602 | 0.1602 | 0.0001 | 0.4895 | 0.4897 | 0.0002 | [0.0000,0.0002] | [0.0001,0.0005] | 0.2835 | 0.6299 |
| NEW_new_k_luck_career | 0.1603 | 0.1602 | -0.0000 | 0.4897 | 0.4897 | -0.0001 | [-0.0001,0.0001] | [-0.0003,0.0003] | 1.0000 | 1.0000 |
| NEW_new_opp_recent_k10 | 0.1604 | 0.1602 | -0.0002 | 0.4902 | 0.4897 | -0.0005 | [-0.0003,-0.0000] | [-0.0009,0.0000] | 1.0000 | 1.0000 |
| NEW_new_mom_6h | 0.1603 | 0.1602 | -0.0001 | 0.4897 | 0.4897 | -0.0001 | [-0.0002,0.0002] | [-0.0005,0.0004] | 1.0000 | 1.0000 |
| NEW_new_n_pre_candles | 0.1603 | 0.1602 | -0.0001 | 0.4898 | 0.4897 | -0.0002 | [-0.0002,0.0001] | [-0.0004,0.0002] | 1.0000 | 1.0000 |

- Feature sweep ROI cells (burn-in direction/threshold; Jun-Sep scored; price-matched placebo):
  - new_team_rest7_YES_signed_high (burn-in median=6.0000, sign=-1.0): n=2414, hit=0.4797, mean ask=0.4488, hit-ask=3.09%, ROI=3.30%, gid CI=[-3.00%,9.64%], date CI=[-2.88%,9.65%], q_BH=1.0000, Holm=1.0000, blockGate=False, placebo n=2414 ask=0.4488 ROI=-8.92%.
  - new_team_rest7_NO_signed_high (burn-in median=6.0000, sign=-1.0): n=2414, hit=0.5203, mean ask=0.5675, hit-ask=-4.72%, ROI=-10.78%, gid CI=[-15.78%,-5.76%], date CI=[-15.83%,-5.86%], q_BH=1.0000, Holm=1.0000, blockGate=False, placebo n=2414 ask=0.5675 ROI=-3.39%.
  - new_k_luck_career_YES_signed_high (burn-in median=0.0088, sign=-1.0): n=10041, hit=0.4402, mean ask=0.4417, hit-ask=-0.15%, ROI=-3.77%, gid CI=[-6.86%,-0.71%], date CI=[-6.96%,-0.53%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=9374 ask=0.4570 ROI=-5.52%.
  - new_k_luck_career_NO_signed_high (burn-in median=0.0088, sign=-1.0): n=10041, hit=0.5598, mean ask=0.5741, hit-ask=-1.43%, ROI=-5.08%, gid CI=[-7.45%,-2.68%], date CI=[-7.60%,-2.57%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=9374 ask=0.5590 ROI=-3.67%.
  - new_opp_recent_k10_YES_signed_high (burn-in median=0.2197, sign=-1.0): n=9391, hit=0.4454, mean ask=0.4460, hit-ask=-0.06%, ROI=-3.53%, gid CI=[-6.85%,-0.12%], date CI=[-6.68%,-0.26%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=9391 ask=0.4463 ROI=-5.63%.
  - new_opp_recent_k10_NO_signed_high (burn-in median=0.2197, sign=-1.0): n=9391, hit=0.5546, mean ask=0.5698, hit-ask=-1.52%, ROI=-5.28%, gid CI=[-7.96%,-2.66%], date CI=[-7.86%,-2.79%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=9391 ask=0.5701 ROI=-3.42%.
  - new_mom_6h_YES_signed_high (burn-in median=0.0000, sign=1.0): n=5774, hit=0.4650, mean ask=0.4664, hit-ask=-0.14%, ROI=-3.70%, gid CI=[-7.34%,-0.09%], date CI=[-7.20%,-0.13%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=5774 ask=0.4659 ROI=-6.07%.
  - new_mom_6h_NO_signed_high (burn-in median=0.0000, sign=1.0): n=5774, hit=0.5350, mean ask=0.5504, hit-ask=-1.54%, ROI=-5.61%, gid CI=[-8.66%,-2.52%], date CI=[-8.63%,-2.59%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=5774 ask=0.5502 ROI=-3.31%.
  - new_n_pre_candles_YES_signed_high (burn-in median=15.0000, sign=1.0): n=11399, hit=0.4476, mean ask=0.4473, hit-ask=0.02%, ROI=-3.41%, gid CI=[-6.44%,-0.40%], date CI=[-6.55%,-0.20%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=6372 ask=0.4540 ROI=-7.18%.
  - new_n_pre_candles_NO_signed_high (burn-in median=15.0000, sign=1.0): n=11399, hit=0.5524, mean ask=0.5675, hit-ask=-1.51%, ROI=-5.33%, gid CI=[-7.71%,-2.91%], date CI=[-7.92%,-2.80%], q_BH=1.0000, Holm=1.0000, blockGate=True, placebo n=6372 ask=0.5636 ROI=-2.41%.

## 6. Multiplicity, gates and verdict

- Formal tests=252, valid p=252, BH q<=0.05=0, Holm<=0.05=0, min p=0.0025, min q_BH=0.2835, min p_Holm=0.6299.
- Feature-sweep family: tests=20, BH q<=0.05=0, Holm<=0.05=0.
- Model OOS gain pass vs Kalshi mid: [].
- ROI pass cells (both clusters CI low>0, BH/Holm<=0.05, n>=50 and >=15 ET dates per scored month block): [].
- Skipped cells (n<50): 10 (see JSON).
- Dual-baseline gate: satisfied=False because B1_market_close is INCONCLUSIVE; EDGE structurally blocked.

## 7. Frozen evaluator and blind recompute

- Frozen evaluator (primary OOS COMBINED predictions, Jun-Sep scored, vs Kalshi mid as p_market): {"metrics": {"harness_version": "frozen_evaluator/1.0.1", "n": 19415, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "fee_type": "fee_type", "fee_series": "fee_series", "split": "split", "group": "gid"}, "hit_rate": 0.44326551635333505, "hit_rate_wilson95": [0.43628970288529245, 0.4502637763904075], "prob_source": "p_model", "n_prob": 19415, "brier": 0.16034430644086256, "log_loss": 0.48995635610691407, "ece_10bin": 0.006921978679938702, "calibration_bins": [{"bin": "[0.0,0.1)", "n": 2959, "mean_pred": 0.067833, "hit_rate": 0.072322}, {"bin": "[0.1,0.2)", "n": 2866, "mean_pred": 0.14626, "hit_rate": 0.147244}, {"bin": "[0.2,0.3)", "n": 2008, "mean_pred": 0.2487, "hit_rate": 0.238048}, {"bin": "[0.3,0.4)", "n": 1662, "mean_pred": 0.349601, "hit_rate": 0.352587}, {"bin": "[0.4,0.5)", "n": 1552, "mean_pred": 0.448823, "hit_rate": 0.43299}, {"bin": "[0.5,0.6)", "n": 1459, "mean_pred": 0.552782, "hit_rate": 0.544208}, {"bin": "[0.6,0.7)", "n": 1614, "mean_pred": 0.649071, "hit_rate": 0.634449}, {"bin": "[0.7,0.8)", "n": 1761, "mean_pred": 0.75233, "hit_rate": 0.74276}, {"bin": "[0.8,0.9)", "n": 2318, "mean_pred": 0.852611, "hit_rate": 0.852028}, {"bin": "[0.9,1.0]", "n": 1216, "mean_pred": 0.921016, "hit_rate": 0.931743}], "brier_model": 0.16034430644086256, "brier_market": 0.1602213829513263, "brier_skill_vs_market": -0.0007672102641480549, "log_loss_market": 0.48965995536470763, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 19415, "fees_total_usd": 855.29, "capital_pre_fee_u
- Blind recompute: {"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/fbq837_work/tmp_fbq837_oos_preds.csv", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 19415, "checked": true, "corr": 0.5922978380392229, "brier": 0.1602213829513263, "brier_inverse": 0.5237279500386299, "std_p_mkt": 0.29751032113541365, "diagnostic": "label sanity OK: n=19415, corr(p_mkt, y)=0.592298, brier(p_mkt, y)=0.160221, brier(1 - p_mkt, y)=0.523728", "groups": []}, "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.0007672102641480549, "preds_sha256": "b9d7c25cac0a625809f9573ee4eb3a69961745079ef101d9970229f4a3e6077e", "claimed": "/workspace/master-betting/research/freebuff_runs/fbq837_work/tmp_fbq837_claimed.json", "tol": 0.01, "n_recomputed": 19415, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-06-01 .. 2026-09-27)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 19415, "claimed": 19415.0, "units": "count", "recomputed": 19415, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.16034430644086256, "claimed": 0.16034430644086256, "units": "fraction", "recomputed": 0.16034430644086256, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.48995635610691407, "claimed": 0.48995635610691407, "units": "fraction", "recomputed": 0.48995635610691407, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizabl
- Temp prediction CSV was deleted after evaluation (verdict is not EDGE/DEPLOYABLE FIX; raw preds are not kept per disk-hygiene rule).

## 8. Limits, artifacts and hygiene

- Limits: single 2026 Kalshi season; no real-vig MLB book baseline (B1_market_close INCONCLUSIVE); Dec-2026 forward quote_time_log/results.jsonl have zero MLB rows (MLB offseason) so the secondary forward check is INCONCLUSIVE; 2027 Opening Day is in the future (forward-shadow only). No maker-ROI claim (shadow_sim has 0 MLB rows; maker_fill_simulator not applicable). No SGP/RFQ smearing; no paid feeds; no soft retail triggers. A price-band-matched near-rung placebo cell is sparse/absent in the 2-5c and 5-10c bands because near-median rungs rarely quote that low, so those cells cannot pass the placebo-matched ROI gate.
- Artifacts: script `research/freebuff_runs/fbq837_strat_mlb_k_ladder_no_side_price_band_longshot.py`; metrics JSON `research/freebuff_runs/fbq837_strat_mlb_k_ladder_no_side_price_band_longshot.json`; report `research/freebuff_runs/fbq837_strat_mlb_k_ladder_no_side_price_band_longshot.md`; OOS preds CSV kept only if verdict is EDGE or DEPLOYABLE FIX (present=False); verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.

