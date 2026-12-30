# GH-036: Reuse DanielTomaro13/sportsdata-mcp in master-betting

## Verdict

**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence: high against an executable post-fee ROI or Dec-2026 calibration gain from the ported cross-book consensus). Strongest counterargument: `sportsdata-mcp` is price/aggregation infrastructure, not an alpha model; its de-vigged multi-book consensus is materially *less* calibrated than Kalshi mid on Dec-2026 player props, and exact Kalshi taker fees absorb every book-consensus gap. The only calibration gain (2025-26 power de-vig gamma=1.15) is tiny, fails BH, and does not transfer to Dec 2026.

- Promotion cells (n>=50, >=15 ET dates, both date/game CIs >0, t_date>=3.0, BH<=0.05, Holm<=0.05, executable asks): **0**.
- Primary family: 16 tests, BH<=0.05: 0, Holm<=0.05: 0, min BH q=0.08, min Holm=0.08.
- F3 Dec-2026 coverage gate: **True** (18 ET dates / 26,678 tickers / 53,206 legs, 2026-12-03..2026-12-22).

## What was ported (DanielTomaro13/sportsdata-mcp, MIT)

| Source (MIT, reviewed) | Ported implementation |
|---|---|
| `src/sportsdata_mcp/specs/_capabilities.yaml (sport.prices, stats.closing_odds)` | Capability-tagged canonical (ET date, series, player key, line, side) price table unifying 9 US books from `sharp_event_odds.parquet` |
| `documentation/PuntersEdge.md (best_price, price_spread_pct, market_percentage, closing_only)` | Best cross-book price per side (`p_best_book`), two-sided overround (`market_percentage`), cross-book dispersion, `n_books` |
| `README.md + documentation/Squiggle.md + documentation/Matchbook.md (de-vigged sharp line, model consensus vs book)` | Proportional and power de-vig (`p^gamma` normalization, gamma fit on 2024-25) + inverse-overround sharp-weighted consensus, measured against Kalshi mid/ask |
| `documentation/FootballDataUK.md + documentation/ActionNetwork.md (closing odds / open-vs-close CLV)` | Causal timestamp gate (`snapshot_ts <= ts_entry` for `open`) and paired `open` vs `close` look-ahead CLV audit |

Reusable modules: `research/freebuff_runs/gh036_work/gh036_port.py` (port) and `gh036_worker.py` (Agent37 evaluation); vendored MIT source at `gh036_work/sportsdata-mcp`.

## Data, folds and guardrails

- **Season fit/test (strict chronological):** `fs_parlay_oos_NBA.parquet` real-vig `consensus_main` asks/fair; fit 2024-25 (36,843 rows / 162 dates), test 2025-26 (43,754 rows / 160 dates). Verified `fair_yes == ask_yes/(ask_yes+ask_no)` exactly (max abs diff 0.0); median overround 1.0684 train / 1.0673 test; `gamma=1.15` chosen on 2024-25 by both Brier and log-loss.
- **Dec-2026 causal multi-book join:** `sharp_event_odds.parquet` `open` snapshots (9 books) joined deterministically to `panel_entries.parquet` on ET date + series + normalized player key + line (ticker line - 0.5): 3,348 quote rows / 554 contracts / 6 ET dates (2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23); `open_snapshot_le_quote_rate=1.0` (100% causal); median books per contract=1.0, mean=2.151; median overround=1.06716.
- **Executable real-ask folds:** `panel_entries.parquet` 159,398 rows / 18 ET dates (2026-12-03..2026-12-25); `corr_legs.parquet` Dec-01..26 24,050 rows / 16 ET dates; `dabble_hedge_legs.csv` 18 slips / 10 ET dates.
- **F3 coverage audit:** derived `quote_time_log` + `results.jsonl` panel (`f3_audit.parquet`), ET `slate_date` conversion (zero raw UTC `[:10]` slices), 53,206 legs / 26,678 tickers / 18 ET dates, max date <= 2026-12-26, Nov 28-29 excluded.
- **CoS-064 / compute guards:** zero `translated_main_fair` or synthetic-ask ROI rows, real-vig `consensus_main` and real Kalshi asks only; exact Kalshi taker fee `ceil(0.07*p*(1-p))`; no SQLite opened, no bets/APIs/secrets/live processes; no maker ROI claim (`maker_fill_simulator.standardize_shadow_cache` loaded as diagnostic on 9,989 `shadow_sim.parquet` rows); heavy compute offloaded to Agent37 Tier 2 (8 GB sandbox), local Python lightweight.

## 2025-26 OOS calibration (season fold, vs proportional de-vig baseline)

| variant | Brier | dBrier | date 95% CI | perm p | t(date) | ECE | BH q | Holm |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| `S2_market_prop_baseline` | 0.23765 | +0.000000 | [+0.000000, +0.000000] | 1.000 | nan | 0.01759 | — | — |
| `S2_devig_power_fit` | 0.23747 | -0.000174 | [-0.000305, -0.000052] | 0.005 | 2.57 | 0.01169 | 0.08 | 0.08 |
| `S2_analyst_pbest` | 0.23748 | -0.000170 | [-0.000484, +0.000142] | 0.162 | 1.11 | 0.00408 | 0.08 | 1.0 |
| `S2_venue_consensus_blend` | 0.23739 | -0.000258 | [-0.000605, +0.000099] | 0.113 | 1.21 | 0.00631 | 0.08 | 1.0 |

Power de-vig gamma=1.15 improves 2025-26 Brier by -0.000174 (date CI [-0.000305, -0.000052], perm p=0.005) and ECE 0.01759 -> 0.01169, but BH q=0.08 > 0.05 and Holm=0.08; the blended venue consensus (logit fair + logit analyst + overround + alt_dist fit on 2024-25, coefs [0.51357, 0.51596, -0.01406, -0.05489]) also has CI spanning 0.

## 2025-26 OOS fee-adjusted ROI (diagnostic real-vig book asks, exact Kalshi fee)

| cell | n | dates | ROI | date 95% CI | game 95% CI | t(date) | BH q |
|---|---:|---:|---:|---|---|---:|---:|
| `S2_baseline_all_yesno` | 87,508 | 160 | -5.40% | [-5.40%, -5.39%] | [-5.40%, -5.39%] | -1991.34 | — |
| `S2_consensus_value` | 0 | 0 | — | [—, —] | [—, —] | — | — |
| `S2_devig_power_value` | 0 | 0 | — | [—, —] | [—, —] | — | — |
| `S2_analyst_value` | 245 | 47 | -6.94% | [-13.48%, +2.67%] | [-12.95%, +0.42%] | -0.8511 | 0.08 |
| `S2_blend_value` | 1,175 | 154 | -1.69% | [-4.29%, +0.84%] | [-4.26%, +0.90%] | -1.3406 | 0.08 |
| `S2_analyst_and_consensus` | 0 | 0 | — | [—, —] | [—, —] | — | — |

Training-window q95 fee'd net edges (`tau_consensus_q95_2024_25=-0.04480`, `tau_model_q95_2024_25=-0.05892`) are negative: book-consensus fair never clears best real-vig ask plus exact Kalshi taker fee, so `S2_consensus_value` and `S2_devig_power_value` fire 0 rows at the cost-aware tau=0 floor. All positive-n ROI cells are negative.

## Dec-2026 causal 9-book open consensus vs real Kalshi (6 ET dates)

| variant | n | Brier | dBrier vs Kalshi mid | date 95% CI | perm p | BH q |
|---|---:|---:|---:|---|---:|---:|
| `D_causal_sharp_open_devig` | 3,348 | 0.22582 | +0.04015 | [+0.02036, +0.05442] | 1.000 | 0.08 |
| `D_causal_best_book_price_open` | 3,348 | 0.22800 | +0.04233 | [+0.02208, +0.05667] | 1.000 | 0.08 |
| `D_causal_analyst_model_p` | 2,962 | 0.18566 | +0.00243 | [-0.00385, +0.01387] | 0.806 | 0.08 |
| `D_causal_kalshi_mid_baseline` | 3,348 | 0.18566 | +0.00000 | [+0.00000, +0.00000] | 1.000 | — |
| `D_causal_sharp_open_devig_nbooks3` | 862 | 0.25704 | +0.10558 | [+0.06264, +0.13506] | 1.000 | 0.08 |
| `D_causal_sharp_close_LOOKAHEAD_DIAGNOSTIC` | 5,699 | 0.23365 | +0.04286 | [+0.01723, +0.07590] | 0.983 | — |

The ported causal book consensus is **much worse** than Kalshi mid (Brier 0.22582 vs 0.18566; dBrier +0.04015, date CI [+0.02036, +0.05442]); restricting to contracts with >=3 books makes it worse still (Brier 0.25704). A paired look-ahead audit on 2,654 rows / 6 dates shows `close` book prices beat `open` by -0.003399 Brier (date CI [-0.006789, +0.000364]), but 99.3% of close snapshots occur **after** the Kalshi T-60/90/180 quote, so using them for ROI would be look-ahead leakage; they are excluded.

| executable ROI cell (exact Kalshi fee) | n | dates | ROI | date 95% CI | game 95% CI | BH q |
|---|---:|---:|---:|---|---|---:|
| `D_causal_p_sharp_value` | 970 | 6 | -4.10% | [-11.81%, +1.47%] | [-9.10%, +0.87%] | 0.08 |
| `D_causal_p_best_book_value` | 976 | 6 | -3.63% | [-10.30%, +1.67%] | [-8.45%, +1.94%] | 0.08 |
| `D_causal_model_p_value` | 1,164 | 6 | +0.36% | [-4.68%, +3.44%] | [-4.17%, +4.91%] | 0.08 |
| `D_causal_mid_value` | 0 | 0 | — | [—, —] | [—, —] | — |
| `D_causal_baseline_all` | 3,348 | 6 | -2.56% | [-2.67%, -2.47%] | [-2.63%, -2.49%] | — |

## Broader Dec-2026 executable real-ask ROI (15+ ET date gates)

| fold / cell | n | dates | ROI | date 95% CI | game 95% CI | t(date) | BH q |
|---|---:|---:|---:|---|---|---:|---:|
| `D_full_baseline_all` | 159,398 | 18 | -2.35% | [-2.40%, -2.30%] | [-2.38%, -2.33%] | -56.4665 | — |
| `D_full_model_value` | 47,325 | 18 | -1.73% | [-2.53%, -0.80%] | [-2.62%, -0.78%] | -2.6456 | 0.08 |
| `C_corr_baseline_all` | 24,050 | 16 | -2.32% | [-2.89%, -1.75%] | [-2.91%, -1.76%] | -4.1616 | — |
| `C_corr_model_value` | 6,473 | 16 | -2.68% | [-5.45%, -0.14%] | [-5.51%, -0.08%] | -0.6984 | 0.08 |

Even the strongest executable value selector (`D_full_model_value`, analyst fee'd edge >= 0 on real Kalshi asks) returns -1.73% on n=47,325 / 18 ET dates (date CI [-2.53%, -0.80%], t_date=-2.6456, BH q=0.08); `mid - (ask+fee) >= 0` fires 0 rows by construction. `corr_legs` model value also fails (-2.68%, date CI [-5.45%, -0.14%]).

## Joint calibration

- Dabble slips (`p_final` product): n=18 slips / 10 dates, mean joint p=0.001784 vs realized 0.000000, gap=+0.001784 date CI [+0.000643, +0.004369] (overconfident).
- Kalshi top-3 bundles (analyst `model_p` product): n=852 bundles / 18 dates, mean joint p=0.8835 vs realized 0.7770, gap=+0.007803 date CI [-0.007884, +0.024639] (CI spans 0).

## Limits and next steps

- `sharp_event_odds.parquet` raw multi-book main player props cover only Dec 15-26 2026 (12 ET dates); the causal earliest-`open` join covers 6 ET dates / 554 contracts, below the 15-ET-date promotion gate. The 2025-26 season fold uses the precomputed real-vig `consensus_main` two-sided asks rather than raw per-book quotes, so sharp-book weighting/dispersion cannot be recomputed there.
- The port targets *price aggregation, line shopping and de-vigging*, not outcome prediction; Kalshi mid already incorporates sharper venue information than the 9 tracked sportsbooks on these props.
- Next: (i) obtain multi-season raw per-book open snapshots to run the full 9-book de-vig/sharp-weighting pipeline across >=15 ET dates, (ii) test timestamp-gated `open`-to-Kalshi lead-lag on a larger slate, (iii) keep `sportsdata-mcp` strictly as a read-only price-normalization/CLV utility rather than an alpha signal.

## Reproducibility

- Seed 20261236; Agent37 Tier 2 batch `4e2ba494e0a940bb85c4cdf61b2e613d` (8 GB sandbox, 39.53s cloud runtime; ~$0.0013). Local assembler `research/freebuff_runs/gh036_sportsdata_mcp_reuse.py` reads `gh036_work/a37_out9/000/output/gh036_result.json` and writes `gh036_sportsdata_mcp_reuse.json` / `.md`.
- Guardrails: no SQLite, no bets/APIs/secrets/live processes, no git push, no overwrite of git-tracked reports.
