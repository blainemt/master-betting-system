# SLQ-023 — Staggered Multileg Interwave Cashout vs Principal Lock vs Kelly Hedge

## Status and scope

Completed an out-of-sample (OOS) head-to-head benchmark of `HOLD_ALL`, interwave `CASHOUT_MULT`, final-leg `PRINCIPAL_LOCK` (`k=1`, `k=2`), and `FINAL_LEG_KELLY_HEDGE` on staggered `K=3..6`, `W=2/3` multi-leg tickets with empirical Kalshi fees/spreads, clustered inference, multiplicity control, and break-even frontiers.

- Final JSON: `research/freebuff_runs/slq023_multileg_interwave_cashout_vs_principal_lock_vs_kelly_hedge.json` (5.4 MB).
- Report: this file.
- All inputs were read-only. No live APIs, no database writes, no secrets, no git operations. Inputs under `data/odds_hist.db` were opened only as `file:/workspace/master-betting/data/odds_hist.db?mode=ro` for NBA `events.commence_time`.
- These are relative policy comparisons; absolute ROI is negative throughout after combo fees/spread, and no strategy claims are made for excluded/gated panels.

## Inputs, exclusions, and coverage

### Primary and gated panels

| Panel | Data | Rows / scope | Spread or gap calibration | Use in benchmark |
|---|---|---:|---:|---|
| NBA `consensus_main` | real-vig primary | 147,886 rows; 1,297 games | median ask−fair `0.0340` | Primary NBA ROI/logW/P(profit)/P(ruin) comparisons |
| NBA `translated_main_fair` | secondary | 631,421 rows | `ask==fair` in 100% | Excluded from all ROI/EDGE claims |
| NCAAB `book_game_contract` | real-book secondary | 68,286 rows; 11,511 gids; 298 dates; median 30 games/date | median ask−fair `0.0238` | Real-book NCAAB benchmark |
| NHL `book_contract` | too sparse for staggering | 20,302 rows; 1 game/date | — | Excluded |
| NHL synthetic props | `fs_nhl_dataset.parquet` | 94,456 rows; 2024-25/2025-26; median 7 games/date | primary gap `0.0340` | Descriptive/gated only (`SYNTHETIC`); no ROI/EDGE claim |
| `real_kalshi_combos.jsonl` | combo spread calibration | 1,729 lines | median half-spread `0.0725` | Calibration only; not used alone for F3 |

Fee rules: taker rate `0.07`, maker rate `0.0175`, `fee(p,mode)=ceil(rate*p*(1-p)*100)/100`. The 1-cent floor is material for low-priced combos.

Calibration grids:

- Single-market ask-gap grid: `{0.0, 0.0238, 0.0340}`; primary gaps NBA `0.0340`, NCAAB `0.0238`, NHL `0.0340`.
- Combo half-spread grid: `{0.01, 0.036, 0.0725}`.
- `K={3,4,5,6}`, `W={2,3}`, `M_fair target={10,25,50,100,250}`, `M_exit={2,3,5,10}`, stakes `{0.01,0.05,0.10}`.
- Fold `F1`: train 2023-24, test 2024-25. Fold `F2`: train 2023-24 + 2024-25, test 2025-26.
- ET slate date for all joins/slices; ET match verified at ~1.0; excluded `mmdd` `11-28` and `11-29`.

### F3 coverage

`f3_audit` contains 53,206 rows / 26,678 unique tickers over 18 ET dates (`2026-12-03..2026-12-22`). `results.jsonl` contains 30,799 rows, and all 26,678 unique F3 tickers matched results.

| Scope | Rows | Unique tickers | Dates | Matched result tickers | Flag |
|---|---:|---:|---:|---:|---|
| NBA | 23,122 | 11,566 | 15 | 11,566 | OK |
| NCAAB | 25,843 | 12,991 | 18 | 12,991 | OK |
| NHL | 4,241 | 2,121 | 14 | 2,121 | OK |
| ALL | 53,206 | 26,678 | 18 | 26,678 | `MEETS_F3_DISCRIMINATION` |

### Shadow fill / adverse-selection audit

`shadow_quotes.db` raw file was absent; the forbidden `-shm/-wal` files were not touched. Reused `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9,989 rows, 435 gids, 10 dates (`2026-12-08..2026-12-21`), flagged `TOO_SHORT` (10 < 14), maker status `NOT_CERTIFIED` / no maker edge claim.

| Mode | Fill rate | `y_given_fill` | `y_all` | Adverse selection | Maker ROI (filled) | Taker ROI (all) |
|---|---:|---:|---:|---:|---:|---:|
| `L` | 0.1261 (CI 0.1141–0.1467) | 0.5270 | 0.5057 | 0.0213 (CI −0.0040–0.0531) | −0.0099 (CI −0.0486–0.0365) | −0.0462 |
| `L+1c` | 0.6693 (CI 0.6261–0.7184) | 0.5024 | 0.5057 | −0.0033 (CI −0.0092–0.0021) | −0.0111 (CI −0.0168–−0.0049) | −0.0462 |

Maker results in JSON are hypothetical immediate-fee sensitivity only and remain uncertified.

## Ticket construction, sampling, and policy mechanics

- Tickets pool legs by exact game start timestamp into **start-time groups**. Ordered W-tuples of groups require consecutive starts separated by at least 2.5 hours, allowing intermediate games to be skipped. The final wave contains leg K only; earlier K−1 legs are split across W−1 waves.
- Unique key per ticket: `market_key=(gid, player_key, market, line)`. Acceptance requires `M_fair=1/prod(p_fair)` within `[0.65,1.5]` of target `M`.
- Sampling uses date-uniform plan weights with up to 60 tickets per feasible cell (batch sampling, attempt cap 1.2M, extended to 4.8M only if `n<20`).
- Entry: `C0=prod(ask_i)+fee(prod(ask_i))`; contracts `N=stake/C0`; bankroll normalized to `B0=1`, `A0=1-stake`.
- Cashout at between-wave checkpoints `w=0..W-2`: active only if alive and `q_rem/C0 >= M_exit`; `bid=max(0,q_rem-half_spread)`, `per=max(0,bid-fee(bid))`; executes only if `bid>0` and `per>0`, otherwise holds; proceeds `N*per`.
- Principal lock at final-leg checkpoint: active if `alive_final` and `N*p_K >= 2*stake`; `price=clip((1-p_K)+gap,0.01,0.99)`, `c=price+fee(price)`, floor `G=k*stake`, `h_req=G/(1-c)`; feasible only if `c<1`, `N >= h_req-1e-12`, and `h_req*c <= A0+1e-12`; otherwise hold.
- Final-leg Kelly hedge: uses `p_K` and `c=clip((1-p_K)+gap,0.001,0.999)+fee(...)`; hedge clipped to `[0, min(1, A0/(N*c))]`; no hedge if not `alive_final`.
- Metrics: `ROI=(W-1)/stake`, `logW=ln(W)`, `Pprofit=mean(W>1+1e-12)`, `Pruin=mean(W<=1-stake+1e-12)`. `dROI` and `dLogW` are paired policy-minus-comparator differences.
- Break-even frontier: for cashout, scan half-spread `0..0.5` in steps of `0.01`, then bisect, finding the threshold where mean `dLogW` vs Kelly crosses from `>=0` to `<0`; for locks, scan the single-market gap `g`, comparing `lock(g)` with `Kelly(g)`. Status `NO_BEATS_AT_ZERO` means mean log-wealth is already below Kelly at zero; `ABOVE_CAP_0.5` means it never crosses below Kelly through the cap.

### Feasible coverage

| Panel/fold | Grid cells | Feasible cells | `TOO_SHORT` cells (`<14` days) | Tickets |
|---|---:|---:|---:|---:|
| NBA F1 | 40 | 37 | 24 | 2,009 |
| NBA F2 | 40 | 31 | 18 | 1,669 |
| NCAAB F1 | 40 | 40 | 0 | 2,400 |
| NCAAB F2 | 40 | 40 | 0 | 2,400 |
| NHL F1 | 40 | 38 | 4 | 2,039 |
| NHL F2 | 40 | 38 | 3 | 2,084 |
| **Total** | **240** | **224** | **49** | **12,601** |

There were 16 infeasible cells (NBA F1/F2: 12; NHL F1/F2: 4), concentrated in high target `M`, sparse `W=3`, and some `K=6`/`M=10` cells. `TOO_SHORT` cells in the primary table are cell-level (`cond=all`); 159 cell-conditions also have fewer than 14 dates in the `wave1_survived` condition.

| Panel/fold | Days | Gids | Median `M_fair` | Median product ask | Median taker fee | Median entry `C0` | All-hit rate | Wave1 survival | Alive at final |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA F1 | 32 | 46 | 37.36 | 0.0354 | 0.0100 | 0.0454 | 0.0368 | 0.2195 | 0.0553 |
| NBA F2 | 40 | 60 | 34.40 | 0.0403 | 0.0100 | 0.0503 | 0.0407 | 0.2708 | 0.0599 |
| NCAAB F1 | 141 | 908 | 46.95 | 0.0312 | 0.0100 | 0.0412 | 0.0300 | 0.2658 | 0.0454 |
| NCAAB F2 | 136 | 936 | 44.72 | 0.0318 | 0.0100 | 0.0418 | 0.0271 | 0.2621 | 0.0462 |
| NHL F1 | 145 | 446 | 69.90 | 0.0216 | 0.0100 | 0.0316 | 0.0235 | 0.2040 | 0.0451 |
| NHL F2 | 143 | 442 | 68.57 | 0.0220 | 0.0100 | 0.0320 | 0.0254 | 0.1761 | 0.0393 |

## Out-of-sample policy results at stake `0.05`, conditioning `all`

Formal policies use each sport's primary gap and median combo half-spread (`0.0725`). Absolute wealth metrics are pooled within each panel/fold. All ROI values are negative after costs; comparisons below are relative.

### Mean ROI

| Panel/fold | Hold | Kelly | Lock1 | Lock2 | Cash2 | Cash3 | Cash5 | Cash10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA F1 | −0.5333 | −0.6216 | −0.5623 | −0.5914 | −0.6401 | −0.6382 | −0.6104 | −0.5887 |
| NBA F2 | −0.4643 | −0.5823 | −0.4968 | −0.5292 | −0.5693 | −0.5696 | −0.5433 | −0.4921 |
| NCAAB F1 | −0.6302 | −0.6956 | −0.6590 | −0.6728 | −0.7072 | −0.6960 | −0.6563 | −0.6274 |
| NCAAB F2 | −0.6565 | −0.7384 | −0.6881 | −0.7051 | −0.7510 | −0.7476 | −0.7044 | −0.6642 |
| NHL F1 | −0.5694 | −0.6351 | −0.5991 | −0.6141 | −0.6908 | −0.6603 | −0.6119 | −0.5872 |
| NHL F2 | −0.5238 | −0.6337 | −0.5575 | −0.5776 | −0.7220 | −0.6962 | −0.6661 | −0.6097 |

`HOLD_ALL` has the highest mean ROI in every panel/fold. All exit/hedge interventions reduce mean ROI, with Kelly and low-`M_exit` cashout generally the most costly.

### Probability of profit

| Panel/fold | Hold | Kelly | Lock1 | Lock2 | Cash2 | Cash3 | Cash5 | Cash10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA F1 | 0.037 | 0.050 | 0.037 | 0.055 | 0.074 | 0.069 | 0.053 | 0.041 |
| NBA F2 | 0.041 | 0.055 | 0.041 | 0.060 | 0.092 | 0.080 | 0.064 | 0.046 |
| NCAAB F1 | 0.030 | 0.041 | 0.030 | 0.040 | 0.058 | 0.055 | 0.042 | 0.035 |
| NCAAB F2 | 0.027 | 0.039 | 0.027 | 0.039 | 0.055 | 0.052 | 0.038 | 0.030 |
| NHL F1 | 0.024 | 0.042 | 0.024 | 0.042 | 0.067 | 0.062 | 0.051 | 0.034 |
| NHL F2 | 0.025 | 0.037 | 0.025 | 0.037 | 0.051 | 0.050 | 0.040 | 0.029 |

### Probability of ruin

| Panel/fold | Hold | Kelly | Lock1 | Lock2 | Cash2 | Cash3 | Cash5 | Cash10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA F1 | 0.963 | 0.945 | 0.945 | 0.945 | 0.925 | 0.931 | 0.947 | 0.959 |
| NBA F2 | 0.959 | 0.940 | 0.940 | 0.940 | 0.905 | 0.920 | 0.936 | 0.954 |
| NCAAB F1 | 0.970 | 0.958 | 0.958 | 0.960 | 0.935 | 0.943 | 0.957 | 0.965 |
| NCAAB F2 | 0.973 | 0.957 | 0.957 | 0.961 | 0.941 | 0.948 | 0.962 | 0.970 |
| NHL F1 | 0.976 | 0.955 | 0.956 | 0.958 | 0.922 | 0.935 | 0.949 | 0.966 |
| NHL F2 | 0.975 | 0.962 | 0.962 | 0.963 | 0.940 | 0.947 | 0.960 | 0.971 |

`Cash2` achieves the highest profit probability and lowest ruin probability in every panel/fold. `Lock1` has the same profit probability as `HOLD_ALL` (its loss branch lands at approximately breakeven) while reducing ruin; `Lock2` improves both profit and ruin relative to `HOLD_ALL` with substantially less mean-ROI cost than `Cash2`.

### Pooled paired log-wealth difference vs `HOLD_ALL`

| Panel/fold | Cash2 | Cash3 | Cash5 | Cash10 | Kelly | Lock1 | Lock2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA F1 | −0.0016 | −0.0016 | −0.0010 | −0.0010 | −0.0017 | −0.0006 | −0.0013 |
| NBA F2 | −0.0011 | −0.0012 | −0.0007 | −0.0000 | −0.0027 | −0.0007 | −0.0015 |
| NCAAB F1 | −0.0012 | −0.0008 | 0.0002 | 0.0009 | −0.0014 | −0.0006 | −0.0012 |
| NCAAB F2 | −0.0018 | −0.0018 | −0.0006 | 0.0003 | −0.0018 | −0.0007 | −0.0012 |
| NHL F1 | −0.0007 | 0.0005 | 0.0021 | 0.0014 | 0.0000 | −0.0003 | −0.0005 |
| NHL F2 | −0.0043 | −0.0032 | −0.0023 | −0.0013 | −0.0020 | −0.0007 | −0.0011 |

Mean `dLogW` vs hold is negative for most interventions in most panels; the exceptions are high-`M_exit` cashout in NCAAB and NHL. Pooled `dROI` vs hold follows the same pattern (e.g., NBA F1 Kelly −0.0882, Lock1 −0.0290, Lock2 −0.0580, Cash2 −0.1068, Cash10 −0.0554). Against the Kelly hedge, pooled mean `dLogW` is slightly higher for Lock1/Lock2/Cash5/Cash10 on average across panels (about `+0.0005` to `+0.0017`), near zero for Cash2/Cash3, and lower for several cells; the absolute-cost baseline remains negative.

## Break-even frontiers at stake `0.05`, conditioning `all`

Each of the 224 feasible cells contributes a scenario per policy (`Cash2/3/5/10`, `Lock1`, `Lock2`). `n_found` is a finite crossing, `n_no_beats_zero` is `NO_BEATS_AT_ZERO`, and `n_above_cap` is `ABOVE_CAP_0.5` at the 0.5 scan cap. `median_of_group_medians` summarizes roots after taking group-level medians; units are half-spread for cashout and gap for locks.

| Policy | Found | No beats at zero | Above cap 0.5 | Median of group medians | Overall root min–median–max (group rows) |
|---|---:|---:|---:|---:|---:|
| Cash2 | 94 | 60 | 70 | 0.1348 | 0.0573–0.1266–0.2101 |
| Cash3 | 94 | 59 | 71 | 0.1341 | 0.0542–0.1443–0.2178 |
| Cash5 | 98 | 49 | 77 | 0.1581 | 0.0312–0.1675–0.2766 |
| Cash10 | 57 | 54 | 113 | 0.2250 | 0.0000–0.2207–0.3143 |
| Lock1 | 99 | 55 | 70 | 0.0897 | 0.0141–0.0897–0.1835 |
| Lock2 | 96 | 57 | 71 | 0.0725 | 0.0122–0.0725–0.1430 |

Frontier roots are heterogeneous across construction cells and panel/folds. Thresholds are not economic edges; they identify where a policy's mean log wealth falls below the Kelly-hedge benchmark as execution cost rises. Full per-cell `cash_roots`, `cash_status`, `lock_roots`, and `lock_status` arrays are in JSON under each group's `frontier`.

## Formal clustered inference and multiplicity

Formal grid: 13 policy contrasts × 4 metrics × 3 stakes × 2 conditioning states × 8 policies-plus-comparators per group/cell; 67,236 valid tests. Inference uses `B=1000` bootstrap draws clustered by date and by `final_gid`; the primary p-value is `max(p_date_cluster, p_game_cluster)`. BH and Holm are applied globally to the entire valid test family.

| Quantity | Value |
|---|---:|
| Valid formal tests `m` | 67,236 |
| Monte Carlo two-sided p floor at `B=1000` | 0.001998 |
| Tests at MC p floor | 4,327 |
| BH `q < 0.05` | 4,327 |
| Holm `q < 0.05` | 0 |
| Both BH and Holm `q < 0.05` | 0 |
| BH hits in cells with `>=14` dates | 630 |
| BH hits in `TOO_SHORT` cells | 3,697 |
| BH hits in `LOW_N` cells (`n<30`, days `>=14`) | 206 |
| BH hits in `OK` cells (`n>=30`, days `>=14`) | 424 |

All 4,327 BH hits occur at the Monte Carlo p-value floor. With `m=67,236`, Holm's first threshold is `0.05/m ≈ 7.4e-7`, which is below the attainable floor `0.001998`; Holm therefore rejects zero tests by construction. Furthermore, 3,697 of the 4,327 BH hits are in `TOO_SHORT` cells and 159 cell-conditions with the `wave1_survived` conditioning have fewer than 14 dates. These significance counts should not be treated as reliable economic evidence; no Holm-significant result and no positive absolute-ROI conclusion survive. This limitation is recorded in JSON `multiplicity.holm_note`.

Selected BH-significant log-wealth patterns among `>=14`-date cells (descriptive; not a substitute for Holm):

- Kelly vs hold: 20 cells, mean `est=-0.0203`, median `-0.0258`.
- Lock1 vs hold: 33 cells, mean `-0.0081`, median `-0.0063`.
- Lock2 vs hold: 31 cells, mean `-0.0218`, median `-0.0132`.
- Cash2 vs hold: 12 cells, mean `-0.0034`, median `-0.0018`.
- Cash5 vs hold: 18 cells, mean `+0.0123`, median `-0.0039`.
- Lock1 vs Kelly: 27 cells, mean `+0.0052`, median `+0.0016`.
- Cash10 vs Kelly: 16 cells, mean `+0.0411`, median `+0.0275`.

The positive/negative signs are cell-selected and heterogeneous; pooled estimates in the results tables remain the appropriate summary.

## Deliverables and reproducibility

- JSON: `research/freebuff_runs/slq023_multileg_interwave_cashout_vs_principal_lock_vs_kelly_hedge.json`; key arrays are flattened with explicit `shape` fields.
- Analysis scripts:
  - `research/freebuff_runs/slq023_work/core.py` — loaders, start-time-group plan builder, vectorized ticket sampler, fee/policy engine.
  - `research/freebuff_runs/slq023_work/analysis.py` — grouped inference, clustered bootstrap, point grid/formal tests, break-even frontiers.
  - `research/freebuff_runs/slq023_work/phase1_sample.py` — deterministic sampling driver.
  - `research/freebuff_runs/slq023_work/run_slq023.py` — final JSON build.
- Scratch support files under `research/freebuff_runs/slq023_work/`: `phase1_summary.csv` (240-row coverage summary), `tickets.pkl` (2.2 MB sampled tickets), `pooled_contrast.csv` (107 KB aggregate pooled contrasts), `formal_tests.csv.gz` (437 KB compressed formal-test extract; uncompressed extract was >5 MB and was compressed).
- Input references: `research/freebuff_runs/fbq404_work/f3_audit.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/fs_ncaab_features.parquet`, `research/freebuff_runs/fs_nba_base.parquet`, `data/real_kalshi_combos.jsonl`, `research/freebuff_runs/fbq263_cross_sport_thin_liquidity_hedge_stress_test.json` (and its `.md`/`.py` companions).
