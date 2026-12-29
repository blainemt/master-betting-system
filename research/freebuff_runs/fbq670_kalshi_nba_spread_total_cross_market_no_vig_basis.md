# FBQ-670 — Kalshi NBA Spread vs Total vs Moneyline Internal Arbitrage & Cross-Market No-Vig Basis on Dec-2026 F3

**Verdict: NO EDGE**  
**EDGE=False**  
**DEPLOYABLE_FIX=False**

**Study date:** 2026-12-26 (UTC)  
**Script:** `research/freebuff_runs/fbq670_kalshi_nba_spread_total_cross_market_no_vig_basis.py`  
**Compact results:** `research/freebuff_runs/fbq670_kalshi_nba_spread_total_cross_market_no_vig_basis.json`

## 1. Bottom line

Kalshi's Dec-2026 NBA main markets (Moneyline `KXNBAGAME`, Spread `KXNBASPREAD`, Total `KXNBATOTAL`) did **not** show exploitable internal coherence violations or executable lagged repricing relative to the sharp DraftKings reference in `T-120m..T-5m`.

- Internal Kalshi dominance pairs had **0 pre-fee and 0 post-fee violations** across 26,811 paired snapshots.
- Kalshi-vs-sharp mid basis was small (mean absolute 1.3–1.9c by series) and always below half-spread + taker fee.
- Taker net EV after real Kalshi fees was negative in every arm; pooled taker ROI = -6.51% (game-cluster 95% CI [-9.05%, +0.83%]).
- Maker fill-conditional ROI point estimates were near zero or negative; confidence intervals included zero for the broad arms, while post-sharp-move high-edge maker fills were strongly adverse (fill ROI -47.6% to -56.9%, CIs entirely below 0).
- No arm produced a positive lower 95% CI after fees and fill adverse selection.

## 2. Exact ET slate-date coverage

Kalshi source: `research/model_continuous/quote_time_log/log/*.parquet`, series `KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`, real bids/asks only, `pregame`, `ask_valid`, `0 < bid < ask < 1`, `spread <= 0.05`, and UTC game timestamps converted to `America/New_York` ET `slate_date`.

| Coverage | Games | ET dates | Date range |
|---|---:|---:|---|
| Quoted main-market games (all pregame snapshots) | 132 | 20 | 2026-12-03 .. 2026-12-26 |
| Outcome-settled games | 124 | 19 | 2026-12-03 .. 2026-12-25 |
| Panel in `T-120m..T-5m` with outcomes | 109 | 17 | 2026-12-03 .. 2026-12-25 |

Window panel: **55,366 side-rows**, **6,963 tickers**, **27,623 ticker-snapshot candidates**, **109 games**, **17 ET dates**.  
Dates in window: 12-03, 12-04, 12-05, 12-06, 12-07, 12-08, 12-10, 12-11, 12-12, 12-13, 12-16, 12-17, 12-18, 12-21, 12-22, 12-23, 12-25.

Quoted rows by series: `KXNBAGAME` 18,883; `KXNBASPREAD` 185,255; `KXNBATOTAL` 160,035.  
Sharp merge: 55,238 of 55,366 side-rows matched to a causal DraftKings snapshot; all 55,366 had outcomes.

Global F3 gate (`quote_time_log` + `results.jsonl`): **57,456 legs**, **28,844 tickers**, **20 ET dates** → `gate_15_dates_23k_legs=True`.

Outcome validation against `game_results`: 406 games, max absolute difference 0.0, 0 mismatches.

### Source disclosures

- `results.jsonl` contains **zero settled rows** for `KXNBAGAME` / `KXNBASPREAD` / `KXNBATOTAL`. Outcomes were derived from `data/raw/nba_box/*.json` team points with UTC→ET conversion, plus `game_results` fallback for the 2 missing Dec-25 box files (`401909100`, `401909101`).
- `data/odds_hist.db` contains NBA player props but no NBA main-market lines; the sharp reference was read read-only from `data/game_lines.db?mode=ro` (`is_open=0`, deduped by event/market/fetched_at, `mtt>0`). **DraftKings is the sole NBA 2026-27 book in that table.**
- No other forbidden DB, recorder, port, live process, or credential file was touched.

## 3. Method

1. **Kalshi executable prices:** real Kalshi bid/ask per ticker-side-snapshot from `quote_time_log`; no `translated_main_fair` or synthetic ask prices.
2. **Sharp no-vig fair:** DraftKings pregame snapshots devigged with proportional method. At the exact DK line, direct no-vig fair is used. For off-line Kalshi rungs (notably the 2-point Kalshi total ladder vs odd `.5` DK lines), the DK line/price is combined with the empirical residual distribution from 3,692 historical NBA games (`research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv`; residual margin SD 13.691, total SD 17.885). Exact direct-DK subset: 2,998 side-rows (1,732 ML, 858 spread, 408 total).
3. **Fees:** Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker fee `ceil(0.0175*p*(1-p)*100)/100`.
4. **Internal coherence pairs:** dominance pairs at each game/snapshot (settled games):
   - `ML_TWO_TEAM`: both team ML YES, payoff 1.
   - `ML_VS_SPREAD_1P5`: team ML YES + team spread line 1.5 NO.
   - `SPREAD_ADJ`: adjacent spread rungs (low line YES + next high line NO).
   - `TOTAL_ADJ`: adjacent total rungs (over low YES + not-over high NO).
   Violations counted both pre-fee (`cost<1`) and post-fee (`cost_net<1`).
5. **Internal ML-vs-spread basis:** normal ladder fit to Kalshi home spread rungs (≥3 rungs), implied P(home win) vs Kalshi ML normalized mid.
6. **Execution arms:** one candidate side per ticker-snapshot (max edge after taker fee). Taker arms buy at real ask plus fee. Maker arms place passive limit at bid or `bid+1c = min(bid+0.01, ask-0.01)`; fill rule is strict `future_min_ask <= L` over strictly later pregame snapshots.
7. **Maker adverse selection:** ran `research/freebuff_runs/maker_fill_simulator.py` (`standardize_shadow_cache`, `cell_stats`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` and applied band-matched fill AS haircuts. Conservative guardrail floor `-0.81pp` on every band and stress `-2.19pp` across all maker rows.
8. **Inference:** game-cluster bootstrap 95% CIs on net ROI (`pnl.sum / cost.sum`), clustered by `gid`.

## 4. Cross-market no-vig basis (YES ticker mid − sharp fair)

Positive = Kalshi mid rich vs sharp.

| Series | YES rows | Games | Mean basis | Mean abs basis | Mean half-spread | Mean YES ask edge | Mean taker fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| KXNBAGAME | 866 | 109 | -0.58c | 1.77c | 0.53c | +0.05c | 1.95c |
| KXNBASPREAD | 14,219 | 109 | +0.15c | 1.86c | 0.73c | -0.87c | 1.55c |
| KXNBATOTAL | 12,533 | 109 | +0.76c | 1.33c | 0.81c | -1.57c | 1.56c |
| All | 27,618 | 109 | +0.40c | 1.62c | 0.76c | — | — |

Exact direct-DK subset: mean YES basis -0.25c, mean abs 1.72c, mean YES ask edge -0.30c.  
Internal Kalshi ML-vs-spread basis: n=406 snapshots (102 games, 17 dates), mean -0.20c, mean abs 0.72c, p95 abs 1.77c, ladder fit RMS 0.66c.

## 5. Internal coherence / arbitrage pairs

| Pair type | Pairs | Games | Mean cost | Mean cost incl. fee | Mean profit | ROI | Pre-fee violations | Post-fee violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ML_TWO_TEAM | 434 | 109 | 1.0116 | 1.0506 | -0.0506 | -4.82% | 0 | 0 |
| ML_VS_SPREAD_1P5 | 868 | 109 | 1.0340 | 1.0729 | -0.0407 | -3.79% | 0 | 0 |
| SPREAD_ADJ | 13,384 | 109 | 1.0437 | 1.0747 | -0.0448 | -4.17% | 0 | 0 |
| TOTAL_ADJ | 12,125 | 109 | 1.0480 | 1.0795 | -0.0478 | -4.43% | 0 | 0 |

No internal dominance violation existed even before fees. Every dominance basket costs more than its payoff, and fees widen the loss to roughly -3.8% to -4.8% ROI.

## 6. Sharp-move lag diagnostics

A sharp move = DK line change or no-vig probability change ≥2pp; recent = within 60 minutes before the Kalshi snapshot, with sharp snapshot age ≤240 minutes.

- Sharp-move-recent panel: **11,534 side-rows**, 2,950 tickers, **67 games**, **12 ET dates**.
- YES basis on sharp-move rows: mean +0.62c, mean abs 1.58c, mean YES ask edge -1.34c.
- Taker all sharp-move rows: n=5,767, net EV -1.40c/contract, ROI -7.21% (cluster 95% CI [-12.00%, +6.17%]).
- Taker sharp-move selection floor ≥0: n=1,220, net EV -0.79c, ROI -1.48% (CI [-23.77%, +22.78%]).
- Maker sharp-move fills had strongly negative realized AS (actual fill-vs-all hit gap -3.3pp to -21.0pp). High-edge maker fills at threshold +0.02c:
  - bid: 110/1,183 filled, fill ROI **-56.9%** (95% CI [-83.2%, -16.8%])
  - bid+1c: 135/879 filled, fill ROI **-47.6%** (95% CI [-73.0%, -15.9%])

There is no evidence of a profitable lag: Kalshi's post-move prices did not leave enough edge after spread and fees, and passive fills after sharp moves were adversely selected.

## 7. Execution arms — fee-adjusted net EV / ROI

Prices are real Kalshi asks (taker) or passive limits (maker). Bootstrap CIs are game-cluster 95% CIs on ROI ratio (`sum pnl / sum cost`).

### 7.1 Taker arms (all settle in panel)

| Arm | N | Games | Mean price | Hit rate | Fee | Net EV/contract | ROI | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| All rows | 27,623 | 109 | 0.4440 | 0.4408 | 1.56c | -1.89c | -6.51% | [-9.05%, +0.83%] |
| All, edge≥0 | 5,730 | 109 | 0.4191 | 0.4286 | 1.66c | -0.71c | -5.09% | [-13.35%, +10.60%] |
| All, edge≥1c | 2,391 | 98 | 0.4697 | 0.4747 | 1.78c | -1.28c | -2.73% | [-18.90%, +13.79%] |
| All, edge≥2c | 1,146 | 70 | 0.4862 | 0.4983 | 1.84c | -0.64c | -6.16% | [-20.36%, +18.38%] |
| All, edge≥3c | 629 | 49 | 0.4484 | 0.4245 | 1.83c | -4.22c | -18.34% | [-34.18%, +17.92%] |
| Sharp move, all rows | 5,767 | 67 | 0.4370 | 0.4385 | 1.56c | -1.40c | -7.21% | [-12.00%, +6.17%] |
| Sharp move, edge≥0 | 1,220 | 62 | 0.3665 | 0.3746 | 1.60c | -0.79c | -1.48% | [-23.77%, +22.78%] |
| Sharp move, edge≥1c | 426 | 47 | 0.4338 | 0.4108 | 1.72c | -4.01c | -1.88% | [-35.70%, +17.87%] |
| Sharp move, edge≥2c | 166 | 26 | 0.4942 | 0.4277 | 1.80c | -8.45c | -34.67% | [-54.25%, +11.64%] |
| Sharp move, edge≥3c | 94 | 18 | 0.4417 | 0.3617 | 1.74c | -9.74c | -41.90% | [-65.04%, +15.58%] |

Realized hit rate of selected rows fell short of sharp fair: residual hit-minus-sharp was -2.62c at edge≥0 and -7.47c at edge≥2c, showing the selected "edge" was model/selection residual rather than executable alpha.

### 7.2 Maker arms (fill-conditional, `future_min_ask <= L`)

Fill-conditional ROI uses filled rows only; `AS actual` = filled hit rate minus all-candidate hit rate (negative = adverse).

| Arm | N | Filled | Fill rate | AS actual | Fill ROI | 95% CI | Model net EV after guardrail AS | Stress AS (-2.19pp) |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| All, bid | 27,623 | 3,017 | 10.92% | +2.39pp | +0.31% | [-14.22%, +16.50%] | +0.45c | -0.82c |
| All, bid+1c | 27,623 | 4,920 | 17.81% | +1.69pp | -0.35% | [-11.88%, +11.09%] | -0.02c | -1.22c |
| All, bid, edge≥0 | 23,390 | 2,495 | 10.67% | +2.98pp | +0.51% | [-16.19%, +16.64%] | +0.77c | -0.52c |
| All, bid, edge≥1c | 12,985 | 1,507 | 11.61% | +3.07pp | -1.96% | [-22.51%, +19.43%] | +1.80c | +0.45c |
| All, bid, edge≥2c | 6,305 | 852 | 13.51% | -0.39pp | -5.08% | [-31.52%, +22.49%] | +3.10c | +1.75c |
| All, bid+1c, edge≥0 | 18,735 | 3,288 | 17.55% | +2.63pp | +0.73% | [-13.52%, +14.74%] | +0.72c | -0.57c |
| All, bid+1c, edge≥1c | 9,533 | 1,836 | 19.26% | +1.61pp | -1.66% | [-19.76%, +16.79%] | +1.91c | +0.58c |
| All, bid+1c, edge≥2c | 4,540 | 943 | 20.77% | -2.43pp | -4.13% | [-29.25%, +22.55%] | +3.39c | +2.06c |
| Sharp move, bid, all | 5,767 | 601 | 10.42% | -4.42pp | -11.55% | [-38.81%, +24.95%] | +0.38c | -0.88c |
| Sharp move, bid+1c, all | 5,767 | 903 | 15.66% | -4.87pp | -13.33% | [-33.88%, +10.89%] | -0.05c | -1.26c |
| Sharp move, bid, edge≥2c | 1,183 | 110 | 9.30% | -20.96pp | -56.94% | [-83.21%, -16.76%] | +3.14c | +1.78c |
| Sharp move, bid+1c, edge≥2c | 879 | 135 | 15.36% | -18.96pp | -47.64% | [-73.02%, -15.90%] | +3.40c | +2.07c |

Broad maker arms have point estimates close to zero and CIs that include zero; the model-positive selected rows have negative realized fill ROI. Post-move maker fills are decisively negative. No maker arm is a deployable edge.

## 8. Decomposition: raw basis → taker fee → maker adverse selection

All settled side-rows by series (not selection-biased). `mid_edge` is average sharp fair minus Kalshi mid across all side-rows (≈0 by construction); `half_spread` is the cost of crossing; fees and AS are explicit.

| Series | Side-rows | Mid edge | Half-spread | Taker fee | Taker net model | Taker realized net | Maker bid net (measured AS) | Maker bid net (guardrail AS) | Maker bid+1c net (guardrail AS) | Maker bid+1c stress (-2.19pp) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| KXNBAGAME | 1,732 | 0.00c | 0.53c | 1.95c | -2.48c | -2.48c | +0.15c | -1.31c | -1.40c | -2.72c |
| KXNBASPREAD | 28,438 | 0.00c | 0.73c | 1.54c | -2.27c | -2.27c | +0.63c | -1.31c | -1.79c | -2.83c |
| KXNBATOTAL | 25,068 | 0.00c | 0.81c | 1.56c | -2.37c | -2.38c | +0.94c | -1.11c | -1.64c | -2.85c |

Notes:
- Raw cross-market basis is effectively zero on average; the taker loss is half-spread + fee ≈ -2.3c to -2.5c per contract.
- Maker "measured AS" uses the shadow-sim band cells; the `<35` band positively biases it. The guardrail column caps every band at -0.81pp, and the stress column applies -2.19pp everywhere. Under guardrail/stress, maker net EV is negative for bold strategies; only selection-biased model rows remain positive on paper, and their realized fill ROI is negative.

### Shadow-simulator AS benchmark (`shadow_sim.parquet`, strict fill rule)

| Ask band | Variant | n | Filled | Fill rate | y_all | y_fill | AS vs all | Fill ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| <35 | bid | 3,983 | 385 | 9.67% | 0.1634 | 0.2026 | +3.92pp | -4.13% |
| <35 | bid+1c | 3,983 | 925 | 23.22% | 0.1634 | 0.1795 | +1.60pp | -6.94% |
| 35-65 | bid | 1,714 | 350 | 20.42% | 0.4784 | 0.4771 | -0.13pp | -2.34% |
| 35-65 | bid+1c | 1,714 | 518 | 30.22% | 0.4784 | 0.4691 | -0.93pp | -3.78% |
| 65-80 | bid | 1,474 | 265 | 17.98% | 0.7341 | 0.7245 | -0.95pp | +0.44% |
| 65-80 | bid+1c | 1,474 | 416 | 28.22% | 0.7341 | 0.7260 | -0.81pp | +0.33% |
| 80-95 | bid | 2,355 | 245 | 10.40% | 0.8718 | 0.8694 | -0.24pp | +0.19% |
| 80-95 | bid+1c | 2,355 | 597 | 25.35% | 0.8718 | 0.8727 | +0.09pp | -0.06% |
| >=95 | bid | 463 | 15 | 3.24% | 0.9611 | 0.9333 | -2.78pp | -2.85% |
| >=95 | bid+1c | 463 | 52 | 11.23% | 0.9611 | 0.9231 | -3.80pp | -3.96% |

`shadow_sim.parquet` contains no NBA main-market series (only NCAA/NBA props and NCAA main markets), so these band cells are used as a conservative haircut benchmark, supplemented by the study's own Kalshi main-market fill simulation (fill rates 9–23% and realized post-move AS above).

## 9. Limitations

1. **Single sharp reference:** only DraftKings is available for NBA 2026-27 in `game_lines.db`; sharp consensus is not available for NBA main markets. Cross-book sharp consensus may improve fair-value estimates.
2. **Sharp snapshot sparsity:** most games have only 1–2 pregame DK snapshots; dense snapshots occur mainly on Dec 23 and Dec 25. Sharp-move lag tests cover 67 games / 12 dates, not all 109 games.
3. **Line-grid mismatch:** Kalshi totals are on a 2-point grid while DK totals are mostly odd `.5`; only 1.6% of total rows (408) match the DK line exactly. Off-line rungs use the empirical historical residual shape (3,692 games), which can still misprice team-specific or injury-driven tails.
4. **Outcomes:** `results.jsonl` has no NBA main-market settles; outcomes rely on ESPN box scores with UTC→ET conversion and `game_results` fallback for 2 missing Dec-25 boxes. Validation against `game_results` found 0 mismatches on 406 games.
5. **Execution model:** taker fills assume ask execution without queue/slippage beyond the quoted ask; maker fills assume strict `future_min_ask <= limit` from subsequent Kalshi snapshots and maker fee, with no partial-fill or cancel-latency model.
6. **Shadow AS benchmark:** FBQ-400 `shadow_sim.parquet` lacks NBA main-market series; band AS values from related series are applied as haircuts. Own fill simulation provides direct main-market fill rates and realized AS.

## 10. Guardrail compliance

- **No synthetic-ask claims:** all ROI/EV uses real Kalshi bid/ask from `quote_time_log`; no `translated_main_fair` rows.
- **ET slate-date joins:** all `game_start_utc`/box timestamps converted to `America/New_York` ET `slate_date`; no raw UTC date slicing.
- **Full F3 coverage:** multi-date Dec-2026 coverage: 132 quoted games / 20 ET dates; global gate 57,456 legs / 20 dates → PASS (≥15 dates, ≥23k legs).
- **Maker AS simulation:** `maker_fill_simulator.py` was run against `fbq404_work/shadow_sim.parquet`; fill-conditional AS was applied both band-matched and with guardrail/stress haircuts.
- **Disk hygiene:** no intermediate raw prediction CSV/parquet dumps were created; only compact JSON, script, and this report remain.
- **No-overwrite guard:** this report path was untracked in git before writing; no tracked study report was modified.
- **Read-only DBs:** SQLite opened only via URI `?mode=ro`; no writes/checkpoints; no trading APIs or git commits/pushes.
