# FBQ-729 / AP-2026-12-26-0020 (P1) — Inverting Maker Adverse Selection into a 35-70c Taker Hidden-Lock Signal

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Generated 2026-12-26T10:24:18. Seed 7292026, B=2000.

Research only. No bets, no trading APIs, no database writes, no live wiring, no credential reads. All new artifacts are under `research/freebuff_runs/`.

## 1. Bottom line

- **F3 coverage:** 25 ET dates (2026-12-03 00:00:00..2026-12-27 00:00:00), 68,645 quote legs, 1122 games; filtered panel 959,672 side-quote rows, 29,519 tickers, 20 ET slate dates; coverage gate=True; Nov 28-29 and DNP excluded; translated_main_fair used=0.
- **F1/F2:** 145,747 real-vig consensus_main rows, DNP excluded=0, 744 sharp-steam events >=4c mapped; folds=['F1', 'F2'].
- **Arm A (opposite-side taker follow after sharp-aligned 4-8c yes sweep):** 45 F3 cells + 12 F1/F2 cells; F3 pass=[], F1/F2 pass=[].
- **Arm B (same-game sibling contagion lag 1-2 snapshots after >=5c liquid anchor sweep):** 54 F3 cells + 24 F1/F2 cells; F3 cells with both clustered CI lower bounds >0 (not gate pass; n small): ['B|T-180|35-70|alt_game_market|thr0.08|fade|lag1-2'].
- **Calibrated CatBoost/LightGBM (isotonic + Venn-Abers):** score pass cells=0 of 12; model-selection ROI pass=0 (F1/F2+F3 combined count).
- **Global multiplicity:** tests=435, BH q<=0.05=115, Holm q<=0.05=0.
- **Full dual-fold + F3 confirmation:** 0 signals passed all three folds (required F1 + F2 + F3).

## 2. Guardrails & methodology

- **G1_no_synthetic_ask:** F3 real Kalshi bids/asks; F1/F2 real-vig consensus_main only; translated_main_fair never loaded/used
- **G2_ET_slate_date_full_F3:** slate_date = America/New_York date of game_start_utc; 15+ ET dates and 23k+ legs required; Nov 28-29 excluded; DNP excluded via ET box joins
- **G3_maker_adverse_selection_sim:** maker_fill_simulator.py against fbq404_work/shadow_sim.parquet (strict min ask <= L); shadow_sim has 10 ET dates (<15), so maker numbers are diagnostic only and no maker ROI claim is made
- **fees:** exact Kalshi ceil fee: taker 0.07; maker 0.0175
- **readonly_sqlite:** data/odds_hist.db opened URI mode=ro only; no DB writes; master.db/pm.db/snapshots.db untouched
- **sgp_rfq_ban:** no nth-root RFQ smearing and no naive pA*pB same-player baselines used
- **Sharp alignment:** data/odds_hist.db NBA rows end 2026-04-12 and NHL end 2026-10-21, so no Dec-2026 sportsbook rows exist for F3. F1/F2 sharp alignment uses odds_hist sharp books (betonlineag, fanduel) >=4c steam; F3 sharp alignment uses causal cross-market liquid-anchor sweep agreement (>=2c) or model_p change agreement (>=2c), disclosed as a proxy.

## 3. F3 microstructure panel and causal features

- Panel built with DuckDB from `quote_time_log` snapshots (`union_by_name=True`), joined to `results.jsonl` finalized yes/no results; ET `slate_date` = `America/New_York` date of `game_start_utc` (no raw UTC `[:10]` slicing).
- Causal features strictly use prior snapshots: own yes-price sweep `sweep_yes` (vs previous observed snapshot), 2-snapshot momentum, side-aligned sweep, event-level liquid-anchor sweep (game ML/spread/total and top-volume star-PTS anchors, top-2 by volume within event), model_p change, quote staleness ratio, game favorite probability (blowout proxy), and team rest days from observable prior game dates.
- Sibling classification: teammate prop (star-PTS anchor -> same-game/team prop, different player), adjacent rung (same ladder, adjacent line), alt game market (game-series sibling / opposing alt-spread). Lag = 1-2 global snapshots after the anchor sweep; target must be lagging (own side move < 0.5*anchor move).
- F3 horizon entries: nearest snapshot to T-180/T-90/T-60 minutes pre-tip per ticker, requiring a prior observed snapshot for causal sweep measurement.

## 4. F3 Arm A — opposite-side taker follow (35-70c, real Kalshi ask, exact ceil fee)

| Cell | n | dates | mean ask | hit | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs mid | BH abs | Holm abs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F3_base|T-180|35-70 | 5057 | 18 | 0.5491 | 0.5446 | -4.30% | -5.46% | -5.25% | n/a | n/a | n/a | n/a |
| F3_base|T-90|35-70 | 5372 | 18 | 0.5468 | 0.5411 | -4.52% | -5.61% | -5.61% | n/a | n/a | n/a | n/a |
| F3_base|T-60|35-70 | 5429 | 18 | 0.5477 | 0.5439 | -4.19% | -5.25% | -5.40% | n/a | n/a | n/a | n/a |
| A|T-180|35-70|thr0.08|any|same|sharp1 | 4 | 3 | 0.5050 | 1.0000 | +90.48% | n/a | n/a | n/a | n/a | n/a | n/a |
| A|T-180|35-70|thr0.06|any|same|sharp1 | 6 | 3 | 0.5067 | 1.0000 | +89.87% | +85.19% | +85.19% | +94.17% | +93.00% | 0.0056 | 1.0000 |
| A|T-180|35-70|thr0.06|yes_up|same|sharp1 | 4 | 2 | 0.5150 | 1.0000 | +86.92% | n/a | n/a | n/a | n/a | n/a | n/a |
| A|T-180|35-70|thr0.08|yes_up|same|sharp1 | 3 | 2 | 0.5267 | 1.0000 | +82.93% | n/a | n/a | n/a | n/a | n/a | n/a |
| A|T-180|35-70|thr0.04|any|same|sharp1 | 15 | 6 | 0.4620 | 0.8667 | +79.81% | +29.03% | +40.85% | +84.10% | +82.94% | 0.0056 | 0.4348 |
| A|T-180|35-70|thr0.04|yes_up|same|sharp1 | 11 | 5 | 0.4482 | 0.8182 | +74.76% | -17.74% | -0.33% | +79.06% | +77.89% | 0.1854 | 0.4348 |
| A|T-90|35-70|thr0.08|any|same|sharp1 | 7 | 4 | 0.4943 | 0.7143 | +38.89% | -20.00% | -20.00% | +43.41% | +42.26% | 0.4675 | 1.0000 |
| A|T-90|35-70|thr0.08|yes_up|same|sharp1 | 6 | 3 | 0.5117 | 0.6667 | +25.39% | -34.64% | -34.64% | +29.92% | +28.76% | 0.6979 | 1.0000 |
| A|T-60|35-70|thr0.08|any|opposite|sharp1 | 9 | 4 | 0.6233 | 0.7778 | +20.90% | -22.78% | -35.48% | +25.09% | +23.97% | 0.4693 | 1.0000 |
| A|T-60|35-70|thr0.08|yes_up|opposite|sharp1 | 9 | 4 | 0.6233 | 0.7778 | +20.90% | -22.48% | -35.48% | +25.09% | +23.97% | 0.4985 | 1.0000 |
| A|T-90|35-70|thr0.04|yes_up|opposite|sharp1 | 26 | 5 | 0.5912 | 0.6923 | +13.28% | -13.61% | -11.40% | +17.80% | +16.65% | 0.5152 | 1.0000 |
| A|T-60|35-70|thr0.06|yes_up|opposite|sharp1 | 13 | 5 | 0.6115 | 0.6923 | +9.62% | -29.00% | -32.43% | +13.82% | +12.69% | 0.7094 | 1.0000 |
| A|T-60|35-70|thr0.06|any|opposite|sharp1 | 16 | 6 | 0.6113 | 0.6875 | +8.91% | -23.08% | -24.44% | +13.10% | +11.98% | 0.7215 | 1.0000 |
| A|T-90|35-70|thr0.06|any|same|sharp1 | 16 | 6 | 0.4506 | 0.5000 | +6.24% | -25.47% | -33.85% | +10.77% | +9.61% | 0.8199 | 0.4348 |
| A|T-60|35-70|thr0.08|any|opposite|sharp0 | 13 | 5 | 0.5854 | 0.6154 | +1.65% | -51.55% | -72.76% | +5.85% | +4.72% | 0.9193 | 1.0000 |
| A|T-60|35-70|thr0.04|any|same|sharp1 | 32 | 11 | 0.4788 | 0.5000 | +0.25% | -40.39% | -32.10% | +4.44% | +3.32% | 0.9662 | 0.4348 |
| A|T-90|35-70|thr0.06|yes_up|opposite|sharp1 | 13 | 4 | 0.5992 | 0.6154 | -0.62% | -30.17% | -34.21% | +3.90% | +2.75% | 0.9468 | 1.0000 |
| A|T-90|35-70|thr0.04|any|opposite|sharp0 | 49 | 10 | 0.5992 | 0.6122 | -1.12% | -25.13% | -39.41% | +3.40% | +2.25% | 0.9408 | 0.4348 |

## 5. F3 Arm B — sibling contagion lag (35-70c, real Kalshi ask, exact ceil fee)

| Cell | n | dates | mean ask | hit | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs mid | BH abs | Holm abs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B|T-180|35-70|teammate_prop|thr0.05|same|lag1-2 | 2 | 1 | 0.3700 | 1.0000 | +156.41% | n/a | n/a | n/a | n/a | n/a | n/a |
| B|T-180|35-70|teammate_prop|thr0.08|same|lag1-2 | 2 | 1 | 0.3700 | 1.0000 | +156.41% | n/a | n/a | n/a | n/a | n/a | n/a |
| B|T-180|35-70|adjacent_rung|thr0.08|same|lag1-2 | 1 | 1 | 0.5600 | 1.0000 | +72.41% | n/a | n/a | n/a | n/a | n/a | n/a |
| B|T-60|35-70|adjacent_rung|thr0.05|same|lag1-2 | 5 | 4 | 0.4640 | 0.8000 | +65.29% | -19.35% | -44.75% | +69.48% | +68.36% | 0.2801 | 1.0000 |
| B|T-180|35-70|alt_game_market|thr0.08|fade|lag1-2 | 6 | 2 | 0.5983 | 1.0000 | +61.73% | +54.64% | +54.64% | +66.02% | +64.86% | 0.0056 | 1.0000 |
| B|T-60|35-70|adjacent_rung|thr0.08|same|lag1-2 | 3 | 3 | 0.4267 | 0.6667 | +49.25% | n/a | n/a | n/a | n/a | n/a | n/a |
| B|T-60|35-70|teammate_prop|thr0.08|same|lag1-2 | 22 | 4 | 0.5677 | 0.8182 | +39.21% | -59.43% | -59.43% | +43.41% | +42.28% | 0.6064 | 1.0000 |
| B|T-60|35-70|teammate_prop|thr0.05|same|lag1-2 | 39 | 4 | 0.5167 | 0.7436 | +38.56% | -11.46% | +1.19% | +42.75% | +41.63% | 0.1304 | 1.0000 |
| B|T-180|35-70|alt_game_market|thr0.05|fade|lag1-2 | 31 | 5 | 0.5290 | 0.7419 | +35.14% | -11.39% | -9.69% | +39.43% | +38.27% | 0.2559 | 1.0000 |
| B|T-180|35-70|adjacent_rung|thr0.05|same|lag1-2 | 6 | 4 | 0.4783 | 0.6667 | +33.78% | -50.00% | -70.24% | +38.08% | +36.91% | 0.6988 | 1.0000 |
| B|T-60|35-70|pooled|thr0.08|same|lag1-2 | 39 | 8 | 0.5477 | 0.7436 | +30.98% | -34.09% | -33.34% | +35.18% | +34.05% | 0.5184 | 1.0000 |
| B|T-90|35-70|alt_game_market|thr0.08|same|lag1-2 | 14 | 3 | 0.5300 | 0.7143 | +29.87% | -100.00% | -100.00% | +34.39% | +33.24% | 0.7328 | 1.0000 |
| B|T-90|35-70|alt_game_market|thr0.05|same|lag1-2 | 34 | 6 | 0.5344 | 0.7059 | +27.32% | -21.09% | -47.86% | +31.85% | +30.69% | 0.4550 | 1.0000 |
| B|T-60|35-70|pooled|thr0.05|same|lag1-2 | 73 | 9 | 0.5149 | 0.6712 | +25.48% | -7.75% | -12.99% | +29.67% | +28.55% | 0.3065 | 1.0000 |
| B|T-90|35-70|pooled|thr0.08|same|lag1-2 | 15 | 3 | 0.5193 | 0.6667 | +23.61% | -100.00% | -100.00% | +28.13% | +26.98% | 0.6988 | 1.0000 |
| B|T-90|35-70|adjacent_rung|thr0.05|same|lag1-2 | 3 | 2 | 0.5200 | 0.6667 | +23.46% | n/a | n/a | n/a | n/a | n/a | n/a |
| B|T-90|35-70|teammate_prop|thr0.05|fade|lag1-2 | 11 | 1 | 0.5873 | 0.7273 | +19.76% | n/a | n/a | +24.29% | +23.13% | 1.0000 | 0.4348 |
| B|T-60|35-70|alt_game_market|thr0.08|same|lag1-2 | 15 | 4 | 0.5433 | 0.6667 | +18.34% | -100.00% | -100.00% | +22.54% | +21.41% | 0.7396 | 1.0000 |
| B|T-90|35-70|pooled|thr0.05|same|lag1 | 30 | 6 | 0.5237 | 0.6333 | +16.49% | -30.72% | -50.50% | +21.02% | +19.86% | 0.6565 | 1.0000 |
| B|T-180|35-70|pooled|thr0.08|fade|lag1-2 | 11 | 3 | 0.6100 | 0.7273 | +15.44% | -59.13% | -15.97% | +19.74% | +18.57% | 0.7021 | 1.0000 |
| B|T-180|35-70|pooled|thr0.05|fade|lag1-2 | 39 | 6 | 0.5444 | 0.6410 | +13.58% | -32.36% | -16.84% | +17.88% | +16.72% | 0.6054 | 1.0000 |
| B|T-90|35-70|pooled|thr0.05|same|lag1-2 | 44 | 7 | 0.5250 | 0.6136 | +12.59% | -23.12% | -42.86% | +17.12% | +15.96% | 0.6692 | 1.0000 |

## 6. F1/F2 walk-forward OOS (real-vig consensus_main, B1_market_close baseline)

| Cell | n | dates | mean ask | hit | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs B1 mid | BH abs | Holm abs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F12_base|F1|35-70 | 49275 | 161 | 0.5332 | 0.4990 | -9.81% | -9.87% | -9.86% | n/a | n/a | n/a | n/a |
| F12_base|F2|35-70 | 46489 | 159 | 0.5327 | 0.4987 | -9.77% | -9.85% | -9.85% | n/a | n/a | n/a | n/a |
| F12|F1|35-70|A_same|thr0.06|sharp1 | 80 | 35 | 0.5580 | 0.5500 | -4.84% | -23.06% | -22.32% | +4.97% | -0.96% | 0.7348 | 1.0000 |
| F12|F2|35-70|B_cross_stat|thr0.05|fade|stale1 | 2245 | 58 | 0.5308 | 0.5234 | -4.98% | -8.41% | -8.33% | +4.79% | -1.12% | 0.0166 | 1.0000 |
| F12|F1|35-70|B_same_market|thr0.05|same|stale1 | 458 | 38 | 0.5347 | 0.5240 | -5.53% | -14.25% | -13.71% | +4.28% | -1.65% | 0.4262 | 1.0000 |
| F12|F1|35-70|B_same_market|thr0.08|same|stale1 | 313 | 26 | 0.5341 | 0.5208 | -6.02% | -15.22% | -14.89% | +3.79% | -2.14% | 0.4218 | 1.0000 |
| F12|F2|35-70|B_pooled|thr0.05|fade|stale1 | 2908 | 58 | 0.5307 | 0.5162 | -6.27% | -9.69% | -9.84% | +3.51% | -2.40% | 0.0056 | 1.0000 |
| F12|F2|35-70|B_cross_stat|thr0.08|fade|stale1 | 1808 | 45 | 0.5318 | 0.5144 | -6.78% | -10.65% | -10.44% | +2.99% | -2.92% | 0.0056 | 0.4348 |
| F12|F2|35-70|A_opposite|thr0.04|sharp1 | 469 | 60 | 0.5180 | 0.5011 | -6.86% | -14.82% | -14.39% | +2.91% | -2.99% | 0.2529 | 1.0000 |
| F12|F1|35-70|B_pooled|thr0.05|same|stale1 | 2036 | 38 | 0.5346 | 0.5128 | -7.54% | -12.08% | -12.09% | +2.27% | -3.66% | 0.0088 | 1.0000 |
| F12|F1|35-70|B_pooled|thr0.08|same|stale1 | 1438 | 26 | 0.5353 | 0.5125 | -7.70% | -13.15% | -13.16% | +2.11% | -3.82% | 0.0166 | 1.0000 |
| F12|F2|35-70|B_pooled|thr0.08|fade|stale1 | 2319 | 45 | 0.5315 | 0.5075 | -7.97% | -11.72% | -11.88% | +1.80% | -4.11% | 0.0056 | 0.4348 |
| F12|F1|35-70|B_cross_stat|thr0.05|same|stale1 | 1578 | 38 | 0.5346 | 0.5095 | -8.12% | -12.38% | -12.33% | +1.69% | -4.24% | 0.0088 | 1.0000 |
| F12|F1|35-70|B_cross_stat|thr0.08|same|stale1 | 1125 | 26 | 0.5356 | 0.5102 | -8.17% | -13.59% | -13.48% | +1.65% | -4.28% | 0.0088 | 1.0000 |
| F12|F1|35-70|A_opposite|thr0.04|sharp1 | 217 | 37 | 0.5221 | 0.4977 | -8.20% | -19.58% | -18.92% | +1.62% | -4.31% | 0.2801 | 0.5356 |
| F12|F2|35-70|B_same_market|thr0.05|same|stale1 | 641 | 58 | 0.5290 | 0.5039 | -8.22% | -14.34% | -14.15% | +1.56% | -4.35% | 0.0313 | 1.0000 |
| F12|F2|35-70|A_opposite|thr0.08|sharp1 | 97 | 45 | 0.4763 | 0.4536 | -8.60% | -28.20% | -27.34% | +1.17% | -4.74% | 0.6304 | 0.6837 |
| F12|F1|35-70|A_opposite|thr0.08|sharp1 | 37 | 25 | 0.4828 | 0.4595 | -8.63% | -42.46% | -40.33% | +1.18% | -4.74% | 0.7085 | 1.0000 |
| F12|F2|35-70|B_same_market|thr0.08|same|stale1 | 490 | 45 | 0.5265 | 0.4980 | -8.88% | -16.52% | -16.29% | +0.90% | -5.01% | 0.0491 | 1.0000 |
| F12|F2|35-70|A_opposite|thr0.06|sharp1 | 200 | 54 | 0.5018 | 0.4750 | -8.97% | -21.91% | -21.29% | +0.81% | -5.10% | 0.3501 | 1.0000 |
| F12|F2|35-70|B_same_market|thr0.05|fade|stale1 | 663 | 58 | 0.5300 | 0.4917 | -10.61% | -16.59% | -16.47% | -0.83% | -6.74% | 0.0056 | 1.0000 |
| F12|F1|35-70|B_cross_stat|thr0.08|fade|stale1 | 1122 | 26 | 0.5318 | 0.4902 | -11.16% | -16.70% | -16.29% | -1.35% | -7.28% | 0.0056 | 1.0000 |
| F12|F1|35-70|B_cross_stat|thr0.05|fade|stale1 | 1569 | 38 | 0.5327 | 0.4895 | -11.44% | -15.49% | -15.62% | -1.62% | -7.55% | 0.0056 | 1.0000 |
| F12|F1|35-70|B_pooled|thr0.05|fade|stale1 | 2028 | 38 | 0.5319 | 0.4882 | -11.56% | -15.72% | -16.27% | -1.74% | -7.67% | 0.0056 | 1.0000 |

## 7. Calibrated CatBoost / LightGBM (isotonic + Venn-Abers)

| Cell | n | brier model | brier mkt | Δ brier | gid CI hi | date CI hi | beats both | q BH | q Holm |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| MODEL|F1|35-70|cat_iso|vs_B1_market_close | 49275 | 0.2462 | 0.2458 | 0.0004 | 0.0007 | 0.0007 | False | 0.0767 | 1.0000 |
| MODEL|F1|35-70|cat_va|vs_B1_market_close | 49275 | 0.2465 | 0.2458 | 0.0007 | 0.0010 | 0.0009 | False | 0.0056 | 1.0000 |
| MODEL|F1|35-70|lgbm_iso|vs_B1_market_close | 49275 | 0.2471 | 0.2458 | 0.0013 | 0.0018 | 0.0018 | False | 0.0056 | 1.0000 |
| MODEL|F1|35-70|lgbm_va|vs_B1_market_close | 49275 | 0.2475 | 0.2458 | 0.0016 | 0.0022 | 0.0022 | False | 0.0056 | 1.0000 |
| MODEL|F2|35-70|cat_iso|vs_B1_market_close | 46489 | 0.2465 | 0.2459 | 0.0006 | 0.0010 | 0.0010 | False | 0.0056 | 1.0000 |
| MODEL|F2|35-70|cat_va|vs_B1_market_close | 46489 | 0.2475 | 0.2459 | 0.0017 | 0.0022 | 0.0022 | False | 0.0056 | 1.0000 |
| MODEL|F2|35-70|lgbm_iso|vs_B1_market_close | 46489 | 0.2473 | 0.2459 | 0.0015 | 0.0021 | 0.0020 | False | 0.0056 | 0.4348 |
| MODEL|F2|35-70|lgbm_va|vs_B1_market_close | 46489 | 0.2484 | 0.2459 | 0.0026 | 0.0034 | 0.0033 | False | 0.0056 | 0.4348 |
| MODEL|F3|T-90|35-70|cat_iso|vs_Kalshi_mid | 5372 | 0.2339 | 0.2314 | 0.0025 | 0.0035 | 0.0035 | False | 0.0056 | 0.4348 |
| MODEL|F3|T-90|35-70|cat_va|vs_Kalshi_mid | 5372 | 0.2351 | 0.2314 | 0.0037 | 0.0052 | 0.0050 | False | 0.0056 | 0.4348 |
| MODEL|F3|T-90|35-70|lgbm_iso|vs_Kalshi_mid | 5372 | 0.2343 | 0.2314 | 0.0029 | 0.0046 | 0.0051 | False | 0.0166 | 1.0000 |
| MODEL|F3|T-90|35-70|lgbm_va|vs_Kalshi_mid | 5372 | 0.2406 | 0.2314 | 0.0092 | 0.0126 | 0.0129 | False | 0.0056 | 0.4348 |

| Model-selection ROI cell | n | ROI | gid CI lo | date CI lo | q BH abs | q Holm abs |
|---|---:|---:|---:|---:|---:|---:|
| MODEL|F3|T-90|35-70|lgbm_va|select_p>mk | 3358 | -2.99% | -5.48% | -5.68% | 0.0282 | 1.0000 |
| MODEL|F3|T-90|35-70|lgbm_iso|select_p>mk | 2829 | -3.71% | -6.25% | -6.40% | 0.0166 | 1.0000 |
| MODEL|F3|T-90|35-70|cat_va|select_p>mk | 1063 | -5.04% | -9.74% | -9.56% | 0.0970 | 1.0000 |
| MODEL|F3|T-90|35-70|cat_iso|select_p>mk | 492 | -5.50% | -12.71% | -15.11% | 0.3029 | 1.0000 |
| MODEL|F2|35-70|lgbm_iso|select_p>mk | 25550 | -8.81% | -9.70% | -9.77% | 0.0056 | 0.4348 |
| MODEL|F2|35-70|cat_va|select_p>mk | 20018 | -9.12% | -10.06% | -10.04% | 0.0056 | 1.0000 |
| MODEL|F1|35-70|cat_iso|select_p>mk | 20676 | -9.19% | -10.20% | -10.27% | 0.0056 | 1.0000 |
| MODEL|F2|35-70|lgbm_va|select_p>mk | 22710 | -9.23% | -10.17% | -10.17% | 0.0056 | 0.4348 |
| MODEL|F2|35-70|cat_iso|select_p>mk | 23939 | -9.24% | -10.22% | -10.27% | 0.0056 | 1.0000 |
| MODEL|F1|35-70|lgbm_va|select_p>mk | 21811 | -9.44% | -10.35% | -10.37% | 0.0056 | 1.0000 |
| MODEL|F1|35-70|lgbm_iso|select_p>mk | 23830 | -9.51% | -10.39% | -10.44% | 0.0056 | 1.0000 |
| MODEL|F1|35-70|cat_va|select_p>mk | 22588 | -9.59% | -10.37% | -10.41% | 0.0056 | 1.0000 |

## 8. Creative candidate variables (PBP/DuckDB-derived)

| Cell | n | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs mid | q BH abs | q Holm abs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CV|F3|T-90|A_opposite|thr0.06|CV1_low_blowout | 1 | -100.00% | n/a | n/a | n/a | n/a | n/a | n/a |
| CV|F3|T-90|A_opposite|thr0.06|CV2_high_fatigue | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| CV|F3|T-90|B_sibling|thr0.05|CV1_low_blowout | 11 | +46.34% | +32.89% | n/a | +50.87% | +49.71% | 0.0056 | 1.0000 |
| CV|F3|T-90|B_sibling|thr0.05|CV2_high_fatigue | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| CV|F3|T-90|B_sibling|thr0.05|CV3_cross_stat_spillover | 31 | +1.52% | -47.96% | -62.89% | +6.05% | +4.89% | 0.9533 | 1.0000 |
| CV|F1|35-70|A_opposite|thr0.06|CV1_low_blowout | 37 | -15.37% | -43.43% | -41.92% | -5.56% | -11.49% | 0.4471 | 1.0000 |
| CV|F1|35-70|A_opposite|thr0.06|CV2_high_fatigue | 66 | -16.46% | -38.50% | -39.02% | -6.65% | -12.58% | 0.3537 | 1.0000 |
| CV|F1|35-70|B_sibling|thr0.05|CV1_low_blowout | 1004 | -9.21% | -16.40% | -16.11% | +0.60% | -5.33% | 0.0313 | 1.0000 |
| CV|F1|35-70|B_sibling|thr0.05|CV2_high_fatigue | 1667 | -7.48% | -12.51% | -12.33% | +2.34% | -3.59% | 0.0166 | 1.0000 |
| CV|F1|35-70|B_sibling|thr0.05|CV3_cross_stat_spillover | 1578 | -8.12% | -12.54% | -12.43% | +1.69% | -4.24% | 0.0088 | 1.0000 |
| CV|F2|35-70|A_opposite|thr0.06|CV1_low_blowout | 93 | -8.59% | -30.34% | -30.19% | +1.18% | -4.73% | 0.6565 | 1.0000 |
| CV|F2|35-70|A_opposite|thr0.06|CV2_high_fatigue | 155 | -7.50% | -23.17% | -23.93% | +2.28% | -3.63% | 0.6064 | 1.0000 |
| CV|F2|35-70|B_sibling|thr0.05|CV1_low_blowout | 1340 | -11.91% | -16.87% | -16.91% | -2.14% | -8.05% | 0.0056 | 1.0000 |
| CV|F2|35-70|B_sibling|thr0.05|CV2_high_fatigue | 2267 | -13.02% | -17.08% | -16.93% | -3.25% | -9.16% | 0.0056 | 1.0000 |
| CV|F2|35-70|B_sibling|thr0.05|CV3_cross_stat_spillover | 2237 | -14.60% | -17.99% | -18.21% | -4.83% | -10.74% | 0.0056 | 1.0000 |

## 9. Maker adverse-selection diagnostic (G3; auxiliary)

- available=True, rows=9989, band rows=2246, ET dates=10, maker_roi_claim=False.
- note: Diagnostic only: shadow_sim.parquet has 10 ET dates (<15-date gate); no maker ROI/EDGE claim. Raw shadow_quotes.db absent.

## 10. Strongest counterargument tested head-on

- Same-side follow (buy the side that swept, not the opposite side) is tested as a formal contrast at every threshold/horizon; if the opposite-side fade is not better than same-side follow, the mechanism is not supported.
- Every F3 cell is also compared with (a) an all-band Kalshi ask baseline and (b) a Kalshi mid baseline (the theoretical hidden-lock price before spread); beating the ask baseline alone is not sufficient.
- Sharp alignment is separated from any-sweep (sharp=0) cells; F3 cannot use Dec-2026 odds_hist rows because the feed ends before Dec-2026, so cross-market/model agreement is disclosed as a proxy.
- Global BH/Holm multiplicity across all tested cells/slices/creative variables/models is required; all gates fail closed if any clustered CI crosses 0 or F3 coverage is below 15 ET dates.

## 11. Verdict & gates

- EDGE=False; DEPLOYABLE_FIX=False; verdict=NO EDGE.
- F3 coverage gate=True; F3 ROI pass cells=0; F1/F2 ROI pass cells=0; score pass cells=0.
- Promotion bar: >=+2.0% post-fee taker ROI in 35-70c band AND beats BOTH B1_market_close (F1/F2) AND Kalshi mid/ask (F3) with game/ET-date clustered 95% CI >0 AND global BH/Holm q<=0.05.
- Full dual-fold+F3 confirmations: [].

## 12. Artifacts & limits

- Artifacts: `research/freebuff_runs/fbq729_ap_2026_12_26_0020_invert_maker_adverse_selection_35_70c_taker_hidden_lock.py`, `.json`, `.md`, `_preds.csv`.
- Read-only inputs: `quote_time_log` parquet, `results.jsonl`, `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `fbq404_work/shadow_sim.parquet`, box JSON, `data/odds_hist.db` via URI `mode=ro`. No `master.db/pm.db/snapshots.db` touched; raw `shadow_quotes.db` absent/never opened; no raw intermediate prediction dumps retained (only required OOS `_preds.csv`).
- Limits: ~30-min quote cadence collapses 1m/5m/15m windows; F3 has no Dec-2026 sportsbook sharp feed in odds_hist; shadow_sim has only 10 ET dates so maker results are diagnostic only; F1/F2 consensus_main has no microsecond quote path (steam-only trigger); Venn-Abers uses inductive calibration with quantized scores.
