# FBQ-637 — NBA Bench-Unit Pace & ORtg Dropoff → High-Spread Alt-Total Skew (t2735u-a)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Generated 2026-12-26T06:48:28Z. Seed=6372026, B=2000.

Research only. Read-only inputs. No bets, no RFQs, no live APIs, no database writes, no credential reads. All artifacts under `research/freebuff_runs/`.

## 1. Bottom line (verified numbers)

- **F1 (2023-24 -> 2024-25):** n_test=196368, dBrier=-0.0011819134410915033, dLL=-0.0024243058647831495, Brier-gain 95% CI [+0.11pp, +0.12pp], p=0.0009995002498750624, full-model fee-ROI=n/a (n_bet=0).
- **F2 (2023-24+2024-25 -> 2025-26):** n_test=183790, dBrier=-0.001161049388300861, dLL=-0.0023692954004103095, Brier-gain 95% CI [+0.11pp, +0.12pp], p=0.0009995002498750624, full-model fee-ROI=n/a.
- **F3 (Dec-2026, 13 ET slate_dates after filters, real Kalshi asks):** n=7230, Brier f_p_model=0.13884945062072088 vs ask=0.1399326008576974 (dBrier=-0.0010831502369765267 -- baseline reference, NOT bench-dropoff), fee-ROI vs ask=+1.55% (n_bet=154, clustered CI>0=False).
- **Maker sim (shadow_sim NBA):** 5,536 rows, 9 dates (2026-12-08..2026-12-21); 8 cells computed.

- **EDGE gate:** NOT certified. B1_market_close unavailable locally (consensus proxy only); bench-dropoff not computable on F3; F3=13 ET dates (<15); F3 fee-ROI CI not >0; maker sim no edge. **Verdict: NO EDGE.**

## 2. Guardrails and methodology

- **Real-vig only:** F1/F2 use `price_source=consensus_main` from `fs_parlay_legs.parquet`. Zero `translated_main_fair` (fair==ask) rows used. F3 uses real `kalshi_ask` from `fs_parlay_forward_legs.parquet`.
- **ET slate dates:** forward_legs `date` is already ET; fs_nba_base `date_et` is ET. No raw UTC `[:10]` slicing. Nov 28-29 excluded (none in these panels).
- **Causal bench features (t2735u):** from box-score minutes only, expanding window over prior dates per team (strictly pre-tip). Bench = min < 20 min. Features: `bench_share_prior`, `bench_dropoff_prior` (starter pts/min − bench pts/min, an ORtg-ish dropoff proxy), `starter_min_share_prior`, plus creative interactions `bd_x_hs`, `bs_x_hs`, `slow_bench`, `fast_bench`. No PBP available locally (DATA LIMITATION below).
- **Model:** market logit (`logit(f_p_market)`) + t2735u bench features (L2 logistic), fit train-only, evaluated OOS. Baseline = `f_p_market` directly. ΔBrier/ΔLL negative = full better.
- **Inference:** game-clustered (`gid`) bootstrap B={B_BOOT} for loss-gain CI; BH/Holm multiplicity across maker cells. Fees: exact Kalshi ceil `ceil(rate*p*(1-p)*100)/100` (taker 0.07 for ROI vs ask).

## 3. Walk-forward F1/F2 (vs consensus market close, real-vig)

| Fold | Train | Test | n_test | dBrier | dLogLoss | Brier-gain CI (gid) | p_gain | full fee-ROI | n_bet |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | 2023-24 | 2024-25 | 196368 | -0.0011819134410915033 | -0.0024243058647831495 | [+0.11pp, +0.12pp] | 0.0010 | n/a | 0 |
| F2 | 2023-24+2024-25 | 2025-26 | 183790 | -0.001161049388300861 | -0.0023692954004103095 | [+0.11pp, +0.12pp] | 0.0010 | n/a | 0 |

## 4. F3 — real Kalshi asks, Dec-2026 (13 ET slate_dates after filters)

Baseline reference only (bench-dropoff t2735u features NOT computable on F3: forward_legs has no team/spread columns). f_p_model vs Kalshi ask below is NOT a bench-dropoff test.

| Metric | f_p_model (ref) | Kalshi ask | Delta (ref − ask) |
| --- | --- | --- | --- |
| Brier | 0.13884945062072088 | 0.1399326008576974 | -0.0010831502369765267 |
| LogLoss | 0.442043257819901 | 0.44857676406634994 | -0.006533506246448939 |

- Fee-adjusted ROI vs Kalshi ask (edge>0.02 selection): +1.55% (n_bet=154, n=7230, mean_edge=0.04083871454387516, hit_rate=0.7272727272727273); clustered bet-every-leg ROI CI=[-4.28%, -2.10%], p=1.0, n_clusters=78. CI is a bet-every-leg reference, not the edge-selected selection CI.
- Dates: 2026-12-01..2026-12-16 (13 dates); gids=78; ask range [0.38999998569488525, 0.9900000095367432].
- Markets: {'rebounds': 2036, 'threes': 1906, 'points': 1827, 'assists': 1391, 'steals': 47, 'blocks': 15, 'steals_blocks': 8}.

## 5. Maker fill simulation (shadow_sim.parquet via maker_fill_simulator.py, NBA cells)

| Variant | Ask band | n | fills | dates | Fill rate [gid CI] | E[y\|fill] | E[y\|all] | Adverse vs all | ROI fill-cond [gid CI] | BH q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bid | ALL35-95 | 2857 | 436 | 9 | 15.26% [+13.01%, +17.57%] | 0.7202 | 0.7798 | -5.97pp | -3.06% [-9.06%, +1.91%] | 0.8906 |
| bid | 35-65 | 379 | 73 | 9 | 19.26% [+15.19%, +24.53%] | 0.4247 | 0.4776 | -5.29pp | -6.96% [-37.15%, +22.11%] | 0.8906 |
| bid | 65-80 | 861 | 176 | 9 | 20.44% [+17.74%, +23.13%] | 0.6989 | 0.7387 | -3.98pp | -4.09% [-11.74%, +2.76%] | 0.8906 |
| bid | 80-95 | 1617 | 187 | 9 | 11.56% [+8.95%, +14.48%] | 0.8556 | 0.8726 | -1.70pp | -1.45% [-7.96%, +3.89%] | 0.8906 |
| bid1c | ALL35-95 | 2857 | 1925 | 9 | 67.38% [+62.86%, +71.56%] | 0.7610 | 0.7798 | -1.88pp | +0.39% [-1.70%, +2.39%] | 0.8906 |
| bid1c | 35-65 | 379 | 309 | 9 | 81.53% [+77.12%, +85.52%] | 0.4693 | 0.4776 | -0.83pp | -0.71% [-7.47%, +7.44%] | 0.8906 |
| bid1c | 65-80 | 861 | 627 | 9 | 72.82% [+68.29%, +77.11%] | 0.7289 | 0.7387 | -0.98pp | +1.01% [-3.53%, +5.76%] | 0.8906 |
| bid1c | 80-95 | 1617 | 989 | 9 | 61.16% [+56.53%, +65.87%] | 0.8726 | 0.8726 | -0.00pp | +0.25% [-1.71%, +2.23%] | 0.8906 |

## 6. Data limitations (explicit)

- `B1_market_close` is **not present** in read-only local data: `data/odds_hist.db` holds player props only (books: betmgm, fanduel, draftkings, …; no B1 book; no game totals). Market-close is therefore proxied by the `consensus_main` ask (real-vig). An EDGE claim requiring a literal B1 win cannot be verified.
- No NBA play-by-play is available locally, so true starter-vs-bench **pace/ORtg from PBP** is not computable. Bench features are box-score minute proxies (expanding, prior-dates only, causal).
- No game-total / alt-total Kalshi odds are available locally (forward_legs is player props: points/rebounds/threes/assists; no spread column). The alt-total skew hypothesis is tested on player props as the closest executable proxy and is **not confirmed** on game totals.
- shadow_sim.parquet covers 10 dates (Dec 8-21, 2026) for the maker sim (< 15), so maker results are an auxiliary benchmark, not an F3-qualifying cell.

## 7. Conclusion

No t2735u bench-dropoff feature survived the EDGE gate. Market-close proxy (consensus) was beaten on F1&F2 OOS Brier, and F3 fee-adjusted ROI vs Kalshi ask was +1.55%. **Verdict: NO EDGE.** The bench-minute microstructure pipeline is a reusable, leak-free candidate feature set; the alt-total skew edge is unverified with available read-only data.

| Gate | Result | Detail |
| --- | --- | --- |
| EDGE (beat BOTH B1_market_close + Kalshi mid on F1&F2 Brier/logloss; +F3 net-of-fee real-ask ROI CI>0, BH q<=0.05) | FAIL | B1 unavailable locally; F1/F2 Brier improved vs consensus proxy only (True/True); F3 bench-dropoff not computable; F3 dates=13 (<15); F3 ROI CI>0=False |
| DEPLOYABLE FIX (beat BOTH B1_market_close + Kalshi mid OOS Brier/logloss, or \|Delta_AS\|, BH q<=0.05) | FAIL | not met: deployable_fix=False; maker \|Delta_AS\| no improvement, q=0.89 |
| F3 coverage (15+ ET dates) | FAIL | 13 dates 2026-12-01..2026-12-16 |

## Artifacts
- `fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.py` (this script, 0 live wiring)
- `fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.json` (metrics)
- `fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.md` (this report)
