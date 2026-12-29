# FBQ-667: FBQ-623 RFQ Cut Frontier, Adverse-Selection Stress & Maker Check (`same_pts_tpm_oo`)

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`)

- `EDGE=False`: the positive ROI is computed from real Kalshi leg asks times a proxy RFQ multiplier (`askA*askB*cut`). No `same_pts_tpm_oo` RFQ quote or fill is observed in the study data (`data/odds_hist.db` has no RFQ table; read-only check) and the historical RFQ fill logs that do exist are different ticket structures (Section 4). Under CoS-064 guardrail (a), the proxy cannot be claimed as executable EDGE. On the proxy basis, the canonical-cut CI stays above zero at 0 and -0.81pp haircut, but with the -2.19pp stress it is [-2.9%, +20.6%] (includes zero).
- `DEPLOYABLE_FIX=False`: no walk-forward line-gap / 3PA-share / starter-minutes / pace rule improves on the unconditional OOS baseline by a paired game-cluster 95% CI that excludes zero.
- The break-even points lie **above** the requested 1.05–1.18 window for every arm/haircut; the -2.19pp-stressed lower CIs reach down to the window edge (1.05–1.18).

## Data integrity and coverage

- Row-level panel: FBQ-623's `_preds.parquet` was absent from disk and git. I re-ran a patched copy of the FBQ-623 pipeline in `fbq667_work/` (sandbox; paths pinned to the workspace, outputs redirected, no tracked file touched). It reproduces the FBQ-623 verdict exactly (442 formal tests, BH<=0.05 = 129, Holm = 0, same seed) and the canonical numbers (`RFQ_ALL_YY` n=938, ROI 0.178675; `RFQ_MODEL_EDGE_YY` n=835, ROI 0.239910).
- Dates: `game_start_utc` -> `America/New_York` `slate_date` (upstream FBQ-623 join). OOS window **2026-12-03 to 2026-12-23: 16 ET dates, 104 games, 938 same_pts_tpm_oo legs**. Multi-date gate (15+) passes. FBQ-623 settled-coverage record: 57,450 valid Dec ticker-sides (>=23k), quote_time_log 510 files / 2,994,396 rows.
- Guardrail (b) re-verified independently this session (`fbq667_coverage_check.py` -> `fbq667_coverage_check.json`, read-only DuckDB over `quote_time_log/*.parquet` joined to `results.jsonl`, no `data/` recursion): quote_time_log currently 520 files / 3,012,304 rows; Dec-2026 settled ET dates = 20 (2026-12-03..2026-12-25); valid ticker-sides = 57,450; unique valid Dec tickers = **28,841 ≥ 23,000**; gate (15+ dates AND 23k+ tickers) = **PASS**; settled results.jsonl totals 30,437 (11,905 YES / 18,532 NO).
- No `translated_main_fair` or zero-vig rows used (`uses_translated_main_fair=false`). Ask authenticity audit on the 938 legs: mean `askA` 0.4655, mean `askB` 0.4304; mean `askA - midA` +0.71c, mean `askB - midB` +0.77c; 100% of asks sit strictly above their own mid; 100% of `A_pid == B_pid` (same player on both lines). The legs are therefore real spread-bearing Kalshi asks, not synthetic/zero-vig prices. The RFQ combo multiplier (`cut`) remains a proxy.
- 3PA share: recomputed causally from `load_combined_box()` (545 files, 456 games, 2026-10-20..2026-12-25; ET `date_et`, prior 40 games strictly earlier than the leg's slate date). Coverage 100% vs 94.1% using the stale `player_features.pkl` (which ends 2026-10-20). Stale-pkl values are kept only as fallback.
- Fees: exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100` on combo price; maker fee `0.0175` for the maker check.

## 1. Exact break-even cut (RFQ_ALL_YY and RFQ_MODEL_EDGE_YY)

ROI = sum(profit)/sum(cost). Break-even = cut where summed profit crosses zero. Grid: 1e-4 on [1.05, 1.50], 0.005 on [1.50, 2.50], 0.01 on [2.50, 4.00] (extended beyond the requested 1.05–1.18 window to locate the exact crossing), bisection-refined to 1e-6. Bootstrap: B=2000 game-cluster (104 gids) and date-cluster (16 dates) block resamples.

| Arm | Haircut (hit-rate) | Point break-even | Game-cluster 95% CI | Date-cluster 95% CI |
|---|---|---|---|---|
| RFQ_ALL_YY | 0 | **1.2900** (outside 1.05–1.18) | [1.156, 1.422] | [1.139, 1.448] |
| RFQ_ALL_YY | -0.81pp | 1.2498 | [1.124, 1.383] | [1.105, 1.412] |
| RFQ_ALL_YY | -2.19pp | **1.1823** | [1.052, 1.319] | [<1.05, 1.332] |
| RFQ_MODEL_EDGE_YY | 0 | **1.8707** | [1.226, 2.680] | [1.258, 2.350] |
| RFQ_MODEL_EDGE_YY | -0.81pp | 1.8585 | [1.173, 2.445] | [1.104, 2.075] |
| RFQ_MODEL_EDGE_YY | -2.19pp | **1.4117** | [1.050, 2.065] | [<1.05, 1.940] |

Haircut = per-contract reduction in expected payoff, using the -0.81pp / -2.19pp historical fill-conditional values from the task (stress, not measured on RFQ). Fraction of game-cluster bootstrap draws with break-even > 1.18: ALL 94.6% / 84.7% / 52.2% (0 / -0.81pp / -2.19pp); EDGE 99.1% / 96.6% / 77.6%. `RFQ_MODEL_EDGE_YY` selection (`p_sel > cost(c)`) is cut-dependent (N=835 at 1.0854, 689 at 1.1522, 608 at 1.18; the arm shrinks as c rises, and break-even is where the surviving selected rows turn unprofitable).

### ROI at canonical and harsh cut (RFQ_ALL_YY, game-cluster 95% CI)

| Cut | Haircut 0 | Haircut -0.81pp | Haircut -2.19pp |
|---|---|---|---|
| 1.0854 (canonical) | +17.87% [+6.39%, +29.66%] | +14.38% [+3.03%, +25.74%] | +8.45% [-2.95%, +20.61%] |
| 1.1522 (FBQ-624 harsh) | +11.39% [+0.32%, +22.40%] | +8.10% [-2.09%, +19.53%] | +2.49% [-7.99%, +13.35%] |
| 1.1800 | +8.90% [-1.90%, +19.21%] | +5.68% [-4.30%, +16.73%] | +0.19% [-10.46%, +11.17%] |
| 1.2500 | +3.03% [-7.08%, +13.15%] | -0.02% [-9.83%, +10.65%] | -5.21% [-15.17%, +5.21%] |

Note: all rows are from `stress_grid_rfq_all` (same B=2000 seed); the `roi_ci` block agrees within Monte Carlo error (canonical 0-haircut game CI [+6.05%, +29.23%]). RFQ_MODEL_EDGE_YY ROI at 1.0854: +23.99% [+11.12%, +37.15%] game-cluster (date-cluster [+7.55%, +37.51%]), N=835; at 1.1522 +26.12% [+9.81%, +41.72%]. It stays above zero across the whole requested window with no haircut, peaking near 1.1400, but relies on the same proxy price.

Fee-adjusted net EV, canonical cut, RFQ_ALL_YY: mean all-in cost $0.2325, realized hit rate 27.40%, net EV +$0.0415 per contract (ROI +17.87%).

## 2. Walk-forward ablation (RFQ_ALL_YY at canonical cut, expanding window)

Protocol: 6 warm-up dates (2026-12-03..08) for training only. Each later ET date is a one-date test block. The side (high/low of a feature split at the training median) is chosen on prior dates by training ROI. The side is abstained when its training ROI is <=0 (never triggered). Features are causal pregame quantities.

- Line gap = `PTS line - 3*3PM line` (`A_line - 3*B_line`).
- 3PA share = player's `sum(tpa)/sum(fga)` over the last 40 prior games on strictly earlier ET dates (`load_combined_box()`, fresh causal; 100% coverage).
- Starter minutes = pregame expected minutes (`A_p_min`).
- Pace = own-team rolling-10 pace (`A_own_pace10`).

| Rule | OOS N | Games | ROI | Game-cluster 95% CI | ROI diff vs baseline 95% CI |
|---|---:|---:|---:|---|---|
| Baseline, all rows (10 test dates, 2026-12-10..23) | 755 | - | +18.87% | [+6.45%, +32.73%] | - |
| Line-gap walk-forward | 326 | 84 | +17.16% | [-4.09%, +38.66%] | [-18.16%, +15.87%] |
| 3PA-share walk-forward | 386 | 84 | +22.23% | [+4.47%, +40.62%] | [-10.25%, +16.76%] |
| Starter-minutes walk-forward | 388 | 84 | +17.19% | [-2.33%, +36.87%] | [-14.64%, +10.74%] |
| Team-pace walk-forward | 353 | 61 | +5.22% | [-15.29%, +25.09%] | [-29.27%, +1.98%] |

The 3PA-share rule has the highest point estimate (+22.2% vs +18.9% baseline) on 51% of OOS rows (side choices: 3 high / 7 low dates), but the paired game-cluster ROI difference CI includes zero. None beats the baseline reliably; pace-based selection is worse. Result is exploratory (4 features, 10 OOS dates, one season).

### Explicit OOS per-bucket decomposition (10 test dates, 2026-12-10..23)

Buckets use causal expanding thresholds from prior dates only (tertiles for line gap; median split for the others); threshold columns show the range across the 10 test dates. These are fixed-bucket OOS splits, not selection rules (no in-sample choice of which bucket to bet).

| Feature | Bucket | N | Games | ROI @1.0854 | Game CI | Break-even | Break-even game CI |
|---|---|---:|---:|---:|---|---:|---|
| Line gap | low (<=7.0) | 276 | 84 | +12.17% | [-6.22%, +30.80%] | 1.224 | [<1.05, 1.440] |
| Line gap | mid (7.0–13.0] | 259 | 83 | +32.60% | [+11.01%, +55.99%] | 1.465 | [1.203, 1.765] |
| Line gap | high (>13.0) | 220 | 80 | +12.12% | [-13.92%, +38.02%] | 1.225 | [<1.05, 1.515] |
| 3PA share (thr 0.447–0.460) | low | 394 | 84 | +10.07% | [-9.50%, +30.13%] | 1.201 | [<1.05, 1.430] |
| 3PA share (thr 0.447–0.460) | high | 361 | 84 | +26.94% | [+9.36%, +44.66%] | 1.396 | [1.190, 1.605] |
| Starter minutes (thr 30.0–30.5) | low | 373 | 84 | +18.66% | [-1.28%, +37.21%] | 1.299 | [1.090, 1.510] |
| Starter minutes (thr 30.0–30.5) | high | 382 | 84 | +19.09% | [+1.31%, +35.85%] | 1.304 | [1.100, 1.515] |
| Team pace (thr 98.96–99.30) | low | 376 | 63 | +15.72% | [-3.39%, +35.26%] | 1.265 | [<1.05, 1.489] |
| Team pace (thr 98.96–99.30) | high | 379 | 64 | +21.96% | [+3.13%, +41.14%] | 1.337 | [1.128, 1.570] |

High-3PA-share legs carry the highest OOS break-even among the binary splits (1.396 vs 1.201 for low-3PA; OOS ROI +26.9% vs +10.1%). Mid line-gap legs also break even higher (1.465). Starter minutes is flat; high pace is modestly better. Bucket CIs overlap broadly (e.g. 3PA high vs low ROI CIs overlap below 30%, break-even CIs overlap 1.19–1.43), so this is descriptive, not a deployable filter.

### Archetype descriptive break-even (in-sample, full 938 rows; not OOS)

| Bucket | N | Games | ROI @1.0854 | Break-even point | Game CI |
|---|---:|---:|---:|---|---|
| Line gap low (<=7.0) | 345 | 104 | +11.2% | 1.214 | [<1.05, 1.412] |
| Line gap mid (7.0–13.0] | 323 | 103 | +31.1% | 1.447 | [1.213, 1.710] |
| Line gap high (>13.0) | 270 | 100 | +11.7% | 1.220 | [<1.05, 1.488] |
| 3PA share high (>=0.448) | 469 | 104 | +23.6% | 1.356 | [1.178, 1.540] |
| 3PA share low (<0.448) | 469 | 104 | +11.2% | 1.213 | [<1.05, 1.423] |
| Starter minutes high (>=30.4) | 471 | 104 | +18.7% | 1.299 | [1.119, 1.499] |
| Starter minutes low (<30.4) | 467 | 104 | +17.1% | 1.281 | [1.101, 1.462] |
| Pace high (>=99.06) | 469 | 79 | +19.2% | 1.306 | [1.125, 1.500] |
| Pace low (<99.06) | 469 | 79 | +16.5% | 1.274 | [1.086, 1.468] |

Fresh-box 3PA split (threshold 0.448) gives high-3PA break-even 1.356 vs low-3PA 1.213. High-3PA-share legs tolerate a higher proxy cut; CIs overlap, and this is descriptive only.

## 3. Fill-conditional maker / adverse-selection check

Ran the reusable simulator `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (`standardize_shadow_cache` + `cell_stats`, B=2000). Strict fill rule: a later pre-tip minimum side ask <= limit. Limits: current bid (`L_bid`) and bid+1c (`L_1c`). Maker fee 1.75% ceil; 7% taker stress shown.

- ET dates: slate dates recomputed from `tip_ts` in `America/New_York`: 99.91% match with the cache's `slate_date`; 10 dates, 2026-12-08..21; mixed market (NBA 5,536; NCAAB 3,889; NHL 564). The 15-date gate FAILS, so the maker claim is not allowed.

| Limit | Filled / N | Fill rate | y_fill - y_all (adverse diff) | Game CI | Maker ROI (fill basis) | Game CI | ROI @7% taker stress |
|---|---|---|---|---|---|---|---|
| Bid | 1,260 / 9,989 | 12.6% | +2.13pp | [-1.39, +5.36]pp | -0.97% | [-5.97%, +4.11%] | -2.28% |
| Bid+1c | 2,508 / 9,989 | 25.1% | +0.47pp | [-1.83, +2.74]pp | -1.78% | [-4.92%, +1.46%] | -2.89% |

- The measured fill differential is **not adverse** in this cache (positive, CIs include 0). The -0.81pp to -2.19pp adverse-selection values were therefore applied only as stress haircuts (Section 1), not as measured effects.
- NBA-only subset (5,536 rows, 9 dates): adverse diff +3.58pp (Bid) and +1.52pp (Bid+1c), CIs include 0.
- Maker-fee ROI at both limits is negative even before any haircut. No maker-priced claim is made for `same_pts_tpm_oo` (no maker quotes exist for the F3 combo).

## 4. Historical RFQ fill data (context only)

`data/odds_hist.db` tables = `events, prop_lines, ledger, runs` -> no RFQ quote/fill table (`odds_hist_has_rfq_table=false`). Two historical RFQ fill logs exist in `research/freebuff_runs/`:

- `fbq005_fills.csv`: 210 rows, 23 dates (2026-10-21..2026-12-16), median 32 legs; only 8 rows with <=6 legs and 1 with 2 legs. Short-ticket `fill_fair_prefee` median 1.001; `fill_cut_vs_posted_prefee` median 0.999, p10–p90 [0.855, 1.135].
- `rfq_fills.csv`: 165 rows, 16 dates (2026-11-25..2026-12-16), median 34 legs; 5 rows with <=6 legs; `fill_fair_a_prefee` median 0.630.

These are quote-multiple style fills on long-combo-dominated tickets, not the F3 `same_pts_tpm_oo` two-leg `askA*askB*cut` structure; they neither validate nor contradict the proxy cutoff frontier. The single two-leg fill is too small a sample to estimate a cut distribution.

## Conclusion

The break-even cut for `RFQ_ALL_YY` is 1.290 with no stress, 1.250 at -0.81pp, and 1.182 at -2.19pp. `RFQ_MODEL_EDGE_YY` breaks even at 1.871 (no stress), 1.858 (-0.81pp), and 1.412 (-2.19pp). All point estimates lie above the 1.05–1.18 window; the stressed lower CIs touch the window. Under the 2.19pp haircut, the canonical 1.0854 CI includes zero. No walk-forward rule improves the baseline by a paired CI that excludes zero. High-3PA-share and mid-line-gap legs have higher descriptive/OOS break-evens, but bucket CIs overlap. The conclusion depends on the RFQ combo price being `askA*askB*cut`, which is a proxy built on authenticated real leg asks; no observed `same_pts_tpm_oo` RFQ quote/fill exists. Verdict: **NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). This does not rewrite FBQ-623's baseline result (which used the same proxy); its `EDGE=True` remains conditional on the proxy price.

Limitations: 16 ET dates; one family; one season; the cut is a proxy; historical RFQ fill logs are structurally different tickets; shadow maker cache covers 10 dates (<15 gate) and is mixed-sport; fill stress haircuts are borrowed from the shadow maker study, not measured on RFQ.

## Reproducibility

- `fbq667_work/fbq623_discrete_decomposition_pmf_copula.py` (sandbox copy with `ROOT` pinned to the workspace, helper paths pinned to `fbq667_work/`, and an `f3_eval_dump.parquet` write). Run from `fbq667_work/`: ~706s under heavy system load; reproduces the FBQ-623 verdict (442 formal, BH=129, Holm=0). Logs: `run623_verify.log` (first pass) and `run623_verify2.log` (independent re-verification pass).
- `fbq667_rfq_frontier.py`: reads the dump, `load_combined_box()` (fresh 3PA share; helper in `fbq667_work/`), and `fbq404_work/shadow_sim.parquet`; `fbq005_fills.csv`/`rfq_fills.csv` for context; `data/odds_hist.db` opened read-only via `file:...?mode=ro` for table-name presence only. Writes `fbq667_frontier_summary.json` (compact) and `fbq667_frontier_verify.log`.
- `fbq667_coverage_check.py` -> `fbq667_coverage_check.json`: independent read-only guardrail-(b) coverage recount (above).
- **Independent re-verification:** the sandbox FBQ-623 pipeline was re-run end-to-end this session (`run623_verify2.log`, ~661s, same seed) and reproduced verdict EDGE / formal=442 / BH=129 / Holm=0 / frozen `roi_post_fee`=0.17867504909884216 / `blind_result=PROMOTE_OK`, with F3 coverage line identical (`legs=5,066 over 17 ET dates`, `global Dec dates=20`, `valid ticker-sides=57,450`, `full_gate=True`). Re-running `fbq667_rfq_frontier.py` against the regenerated dump then produced a **byte-identical** `fbq667_frontier_summary.json` (diff vs the first pass empty; `fbq667_frontier_verify2.log` differs only in timing lines), confirming every break-even, bootstrap CI, walk-forward, archetype, and maker number in this report.
- No tracked file touched; no other DB (`master.db`, `pm.db`, `snapshots.db`, WAL), port 8787, live model, recorder, bets, APIs, git commits, or pushes.
- Row-level dump (`f3_eval_dump.parquet`) and sandbox `*_preds.parquet` deleted after each run (rule 4); sandbox `MASTER_FINDINGS.md`, FBQ-623 json/md copies, `__pycache__`, and superseded prior-attempt files (`fbq667_analysis.py`, `fbq667_analysis_summary.json`, `fbq667_execution_audit.py`) removed. `fbq667_work/` now holds only helper scripts, symlinks, and run logs (440 KB).
