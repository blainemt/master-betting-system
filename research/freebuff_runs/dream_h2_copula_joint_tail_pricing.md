# DREAM H2: Copula joint-tail pricing for same-game pairs under the real RFQ envelope

**Study ID:** `00_FBQ-DREAM-20261228-T2-copula-joint-tail-pricing`  
**Harness study_id:** `DREAM-H2-COPULA`  
**Owners:** Devon (builder/prototype); Maya (red-team audit checklist below)  
**Status:** research only; no live orders, no API calls, no bet placement.

## Verdict

**NO EDGE**

NO EDGE: no EDGE-eligible pre-registered cell reaches positive net fee-adjusted EV under the empirical RFQ envelope with date-cluster 95% CI lower > 0 and BH q <= 0.05 at n >= 50; the copula beats the product of marginals on proper score (+0.51%/+0.53% Brier skill) but the RFQ haircut dominates EV. Positive-edge subsets have n < 50 (inconclusive).

- Any EDGE-eligible cell with n >= 50 and ROI post-fee > 0: **False**
- Any EDGE-eligible cell with n >= 50 and date-cluster CI95 lower > 0: **False**
- Any EDGE-eligible cell meets ALL gates (ROI>0, CI>0, BH q<=0.05, n>=50): **False**
- Any BH q <= 0.05 over the 12 pre-registered cells: **True** (min q = 0.0060, from n=2 G_ALL_POSEDGE_H0862; U_ALL_POSEDGE n=18 has q=0.5307)
- Any EDGE-eligible cell with n >= 50: **True** (all such cells have negative ROI)
- blind_recompute result on primary `U_ALL_TOPDECILE_H0862`: **PROMOTE_OK** (exit 0)
- Gate pass: **False**

## Objective / hypothesis

A frozen empirical copula dependence model (Gaussian and upper-tail Gumbel fits on
2023-24..2025-26 same-player cross-market pair outcomes) should beat the product of
real-quote marginals for same-game pair legs, and keep positive net EV after exact
Kalshi taker fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.

## Data and fixed split

- **Fit (2023-24..2025-26 outcomes only):** `fs_parlay_legs.parquet` main lines (alt_dist==0),
  NBA, seasons 2023-24..2025-26; only `hit` outcomes used for copula fitting; no price from
  `fs_parlay_legs` was used for ROI or EDGE. 147,886 main-line rows (73,943 YES / 73,943 NO),
  476 dates.
- **Test (ET slate dates):** `_fbq711_work/f3_panel.parquet`: 57566 side-legs, 18 ET dates,
  2026-12-03..2026-12-25 (max_date <= 2026-12-26); 2026-12-27+ sealed and excluded.
- **F3 coverage audit (Guardrail 2):** multi-date `quote_time_log` + `results.jsonl` audit:
  FBQ-795 audit legs=1351021, tickers=30952, games=938, ET dates=20, gate_15_dates_23k=True;
  GC-006 audit quote_log_files=573, quote_log_rows=3273906, settled_tickers_le_dec26=30967,
  settled_et_dates_le_dec26=20, gate_15_dates_23k_legs_pass=True.
- **F3 cross-check panel:** `fbq795_work/f3_panel.parquet` rows=13686, dates=17,
  tickers in F3_711=13682, tickers only in 795=4.
- **ET date basis:** `f3_panel date` is the America/New_York game_start_utc slate date;
  no raw UTC timestamp `[:10]` slicing was used.

## Pair universe and frozen copula model

- **Scope:** NBA same-player cross-market same-game pairs (6 market pairs across
  KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT), both yes and no side-legs. Floor selection: one leg
  per (date, game_key, player, series, side) closest to ask 0.85, ask in [0.65,0.95],
  spread <= 0.05. Pairs join on (date, game_key, player, side).
- **F3 scored pairs:** n=11838 pairs, 17 ET dates (2026-12-03..2026-12-25), 109 games, 266 players;
  YES=4584, NO=7254 pairs; floor legs=9322.
- **Cost / margins:** model marginals = real Kalshi side mid per leg; product-of-marginals
  baseline = mid_a * mid_b; real leg asks give prod_ask. Primary RFQ price =
  min(prod_ask / 0.862, 0.99); stress = min(prod_ask / 0.834, 0.99); diagnostic product-of-asks
  = min(prod_ask, 0.99). Exact taker fee = ceil(0.07*C*P*(1-P)*100)/100, flat $1 stake.

### Historical copula fit (2023-24..2025-26 outcomes only; frozen)

| Side | Combo | n pairs | p_a | p_b | joint | lift | rho Gauss | theta Gumbel | lambda_U |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| YES | pts+reb | 19005 | 0.485 | 0.477 | 0.271 | 1.172 | 0.248 | 1.198 | 0.217 |
| YES | pts+ast | 17966 | 0.485 | 0.483 | 0.254 | 1.082 | 0.120 | 1.087 | 0.108 |
| YES | pts+tpm | 17113 | 0.483 | 0.461 | 0.347 | 1.557 | 0.706 | 2.018 | 0.590 |
| YES | ast+reb | 17907 | 0.483 | 0.478 | 0.257 | 1.116 | 0.168 | 1.126 | 0.150 |
| YES | ast+tpm | 16290 | 0.481 | 0.462 | 0.234 | 1.053 | 0.074 | 1.053 | 0.068 |
| YES | reb+tpm | 17024 | 0.475 | 0.461 | 0.237 | 1.084 | 0.115 | 1.085 | 0.106 |
| NO | pts+reb | 19005 | 0.515 | 0.523 | 0.309 | 1.148 | 0.248 | 1.191 | 0.210 |
| NO | pts+ast | 17966 | 0.515 | 0.517 | 0.285 | 1.072 | 0.120 | 1.084 | 0.105 |
| NO | pts+tpm | 17113 | 0.517 | 0.539 | 0.403 | 1.445 | 0.706 | 1.965 | 0.577 |
| NO | ast+reb | 17907 | 0.517 | 0.522 | 0.297 | 1.099 | 0.168 | 1.121 | 0.144 |
| NO | ast+tpm | 16290 | 0.519 | 0.538 | 0.291 | 1.042 | 0.074 | 1.049 | 0.064 |
| NO | reb+tpm | 17024 | 0.525 | 0.539 | 0.301 | 1.065 | 0.115 | 1.079 | 0.099 |

### F3 proper-score comparison (all 11838 pairs)

| Predictor | mean p | Brier | Log loss | Brier skill vs product |
|---|---:|---:|---:|---:|
| Product of marginals | 0.7035 | 0.19369 | 0.57431 | 0.00000 |
| Gaussian copula | 0.7210 | 0.19270 | 0.57191 | 0.00509 |
| Gumbel upper-tail copula | 0.7283 | 0.19266 | 0.57178 | 0.00533 |
| RFQ h=0.862 market price | 0.8313 | 0.20375 | n/a | n/a |

The copula improves the proper score versus the product of marginals (Brier skill
+0.51% Gaussian, +0.53% Gumbel), and the realized joint hit rate 0.7292 sits closer to the
copula prediction (0.7210/0.7283) than to the product (0.7035).

## Pre-registered cells and out-of-sample metrics

12 fixed cells were pre-registered in `dream_h2_copula_joint_tail_pricing_prereg.json`
before F3 scoring. Cells marked diagnostic are not EDGE-eligible (no RFQ premium).

| Cell | Rule | Envelope | n | dates | hit rate | ROI pre-fee | ROI post-fee | CI95 date cluster | p(ROI<=0) | BH q |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| G_ALL_ALLBET_H0862 | all_bet | h0862 | 11838 | 17 | 0.7292 | -12.17% | -13.64% | [-15.28%, -12.32%] | 1.0000 | 1.0000 |
| G_ALL_ALLBET_H0834 | all_bet | h0834 | 11838 | 17 | 0.7292 | -14.93% | -16.21% | [-17.80%, -14.94%] | 1.0000 | 1.0000 |
| G_ALL_TOPDECILE_H0862 | top_decile | h0862 | 1178 | 17 | 0.7199 | -5.19% | -7.23% | [-11.71%, -3.39%] | 0.9995 | 1.0000 |
| G_ALL_POSEDGE_H0862 | positive_edge | h0862 | 2 | 2 | 1.0000 | +92.15% | +84.76% | [+82.00%, +87.52%] | 0.0005 | 0.0060 |
| G_HIGHDEP_ALLBET_H0862 | high_dep_all_bet | h0862 | 2016 | 17 | 0.7644 | -6.96% | -8.55% | [-10.47%, -6.76%] | 1.0000 | 1.0000 |
| U_ALL_ALLBET_H0862 | all_bet | h0862 | 11838 | 17 | 0.7292 | -12.17% | -13.64% | [-15.28%, -12.32%] | 1.0000 | 1.0000 |
| U_ALL_ALLBET_H0834 | all_bet | h0834 | 11838 | 17 | 0.7292 | -14.93% | -16.21% | [-17.80%, -14.94%] | 1.0000 | 1.0000 |
| U_ALL_TOPDECILE_H0862 | top_decile | h0862 | 1178 | 17 | 0.7275 | -4.74% | -6.75% | [-11.22%, -3.08%] | 0.9995 | 1.0000 |
| U_ALL_POSEDGE_H0862 | positive_edge | h0862 | 18 | 10 | 0.7222 | +27.25% | +23.01% | [-11.48%, +56.10%] | 0.0885 | 0.5307 |
| U_HIGHDEP_ALLBET_H0862 | high_dep_all_bet | h0862 | 2016 | 17 | 0.7644 | -6.96% | -8.55% | [-10.47%, -6.76%] | 1.0000 | 1.0000 |
| G_ALL_ALLBET_PRODASK (diag) | all_bet | prodask | 11838 | 17 | 0.7292 | +1.87% | -0.62% | [-2.49%, +0.89%] | 0.7791 | 1.0000 |
| U_ALL_ALLBET_PRODASK (diag) | all_bet | prodask | 11838 | 17 | 0.7292 | +1.87% | -0.62% | [-2.49%, +0.89%] | 0.7791 | 1.0000 |

## Primary cell and blind recompute

- **Primary variant:** `U_ALL_TOPDECILE_H0862` — Gumbel upper-tail copula, top-decile model edge per date, primary RFQ h=0.862 (PRIMARY).
- n=1178, dates=17, hit rate=0.7275, ROI pre-fee=-4.74%, ROI post-fee=-6.75%, date-cluster CI95=[-11.22%, -3.08%],
  p(ROI<=0)=0.9995, BH q=1.0000.
- **blind_recompute.py:** result=`PROMOTE_OK`, exit=0, reproduction_ok=True, promotion_edge=PASS,
  brier_skill_vs_market=0.01105, label_sanity=OK.

## Fail reasons, limitations and strongest counterargument

- The empirical RFQ envelope (price above product of real asks by ~16%) is larger than the
  copula's dependence lift: mean price at h=0.862 is 0.8313 vs realized joint hit 0.7292.
- All EDGE-eligible n>=50 cells have negative fee-adjusted ROI; the only positive-edge cells
  have n=2 (Gaussian) and n=18 (Gumbel), below the n>=50 gate, so they are inconclusive noise.
- Copula dependence was fitted on main-line (~50% margin) historical outcomes and applied to
  F3 high-probability floor legs (~0.83 mid); tail extrapolation is the main model risk.
- F3 NBA pair panel covers 17 ET dates and 11,838 pairs; F3 full panel covers 18 ET dates and
  57,566 side-legs. Same-player cross-market is the tested archetype; NCAAB historical
  spread+total main-line lift is ~0.995 and F3 NHL has only one points series, so they are not
  primary test cells.
- FBQ-853 M1 regression sensitivity: M1 regression converts to fill below product of leg asks when mean leg ask > ~0.868; not used for EDGE gate; fraction M1 below prod_ask = 0.341. It is not used for
  the EDGE gate because it extrapolates to negative haircuts at high ask.
- Maker check (CoS-064 Guardrail 3): **no maker-priced ROI/EDGE claim** is made. Reusable
  `maker_fill_simulator.py` on `shadow_sim.parquet` (diagnostic only; `adverse_vs_all = y_fill - y_all`):
  fill_at_bid adverse +2.13 pp (fill rate 0.1261, n=1260), fill_at_bid_plus_1c adverse +0.47 pp (fill rate 0.2511, n=2508).

## Red-team checklist (Maya)

- [x] Split strictly chronological; fit seasons 2023-24..2025-26 outcomes only; test ET slate
  dates 2026-12-03..2026-12-25 <= 2026-12-26; no post-tip data or holdout leakage.
- [x] Exact Kalshi taker fee recomputed by `frozen_evaluator.py` (ceil 0.07*C*P*(1-P)*100/100);
  RFQ envelope uses empirical h=0.862/0.834 constant haircut anchors; no translated_main_fair.
- [x] Multiplicity controlled: 12 pre-registered cells, BH q across all 12.
- [x] `frozen_evaluator.py` and `blind_recompute.py` rerun; primary blind result above.
- [x] Real Kalshi asks only; F3 coverage gate multi-date quote_time_log + results.jsonl PASS.

## Guardrails

- No SQLite database was opened; all inputs were derived parquet/JSON.
- No bets, RFQs, trading APIs, live model edits, or changes to running processes.
- All new files are inside `research/freebuff_runs/`.
- Disk hygiene: all temporary per-row prediction CSVs (including the primary preds CSV),
  the Agent37 scored-pairs dump, and temp claim/eval files are deleted after evaluation.

## Artifacts

- Report: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing.md`
- Metrics JSON: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing.json`
- Scripts: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing.py`,
  `research/freebuff_runs/dream_h2_copula_joint_tail_pricing_compute.py`
- Pre-registration: `research/freebuff_runs/dream_h2_copula_joint_tail_pricing_prereg.json`
