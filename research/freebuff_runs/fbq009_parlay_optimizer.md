# FBQ-009 — Correlation-aware parlay construction optimizer

Read-only research. No database was opened, no live process/recorder/port/model was touched, no bets or Kalshi APIs were called, and all new files are in `/workspace/master-betting/research/freebuff_runs/`.

## 1. Verdict (lead with counterarguments)

**Verdict: MIXED / LOW-CONFIDENCE EDGE only for `HYBRID_2G` at short targets; `CORR_OPT` fails to beat `IND` and fails to clear break-even.**

- **`CORR_OPT` does NOT beat `IND`** at any of 25x/100x/250x/500x/1000x. Paired date-clustered ROI differences are negative at every target (all 95% CIs include 0). It does beat `SPREAD` on ROI at 100x/250x/500x only because `SPREAD` never produced a winning ticket above 25x (`SPREAD` hit rate 0/32 at 100x, 0/31 at 250x, 0/30 at 500x, 0/28 at 1000x).
- **`CORR_OPT` does NOT clear break-even with a lower 95% CI > 0** at any target or markup stress (60-test grid). Its point ROI is positive at base but CIs cross 0; under +50% harsher markup its 25x ticket has mean cost `a=0.153` (some heavily concentrated tickets hit the markup floor) and ROI CI is negative.
- **`HYBRID_2G` clears break-even with lower date-clustered 95% CI > 0** at 25x under base (`ROI 4.85 [1.88, 7.89]`, hit 29.4% [14.7%, 44.1%]) and under +20% (`3.87 [1.39, 6.40]`) and +50% (`2.88 [0.90, 4.91]`) harsher markup; also at 100x/250x base and +20%, and 250x +50%. `IND` clears break-even with lower CI > 0 only at 25x base (`2.37 [0.08, 5.15]`).
- **Counterarguments (important):**
  1. **Structural redundancy, not correlation alpha.** 88–100% of `HYBRID_2G` tickets contain multiple legs from the same game with the **same market and side** (nested NCAAB spread/total/game ladders). On 25x tickets the mean max same-game same-market-side count is 2.59 (91% of tickets). Their joint hit is close to the hardest rung, while Kalshi `posted_mult = 1/prod(ask)` multiplies the cheap asks (0.4–0.6). The fitted linear RFQ haircut `M` (0.11 log-unit per extra max-game leg) does not offset this exponential redundancy. Break-even for 25x `HYBRID_2G` needs `M` below ~0.14 vs fitted base `M≈0.81` (negative haircut 86%).
  2. **Markup model is extrapolated and weak OOS.** OLS `R²=0.55` on 165 fills; temporal split (fit ≤ Dec 8, test Dec 9+) gives `R²=-0.007`, MAE 0.568 in log units. Only 24/165 fills have `n_legs≤15` and 22 have both `n≤15` and `max_game≤3`; tickets here use 5.8–14 legs. No fill covers the exact nested-ladder structure. `n_sports` coefficient is fixed at 0 because fills lack sport labels.
  3. **Multiplicity.** Across 60 builder×target×stress ROI tests, 25x `HYBRID_2G` has BH `q=0.008` but Holm `p=0.120` (>0.05). 100x base has BH `q=0.042`, Holm `p=0.539`. No test survives Holm.
  4. **Small sample and data caveats.** 34 test dates / 34 tickets per builder-target; 25x `HYBRID_2G` has 10 winning tickets (7 in Nov, 3 in Dec; both subperiods positive: Nov ROI 7.12, Dec ROI 2.53). NCAAB backfill legs include model p≥0.80 quotes with ask 0.4–0.7 whose realized single-leg hit tracks ask (~0.6), not model p (~0.85); the optimizer selects these cheap quotes, and correlation stacking is what converts them into the apparent edge. Makers could charge a much steeper haircut on this exact pattern than the linear model estimates.
  5. **`SPREAD` is constrained out of high targets.** It needs one distinct game per leg, so at 500x/1000x it needs 13–15 games with low-ask legs and still fails to win; at 25x it only hits 6.3%. It is not a fair test of maker-tax minimization on high targets.

Confidence: **moderate/high** that `CORR_OPT` as specified does not beat `IND` or produce a verified edge; **low** that `HYBRID_2G`'s positive backtest ROI would survive true maker pricing / live fills.

## 2. Data and method

- **Universe:** `corr_legs.parquet`, `p_leg >= 0.80`, valid `0 < ask < 1`, `hit ∈ {0,1}`. Counts 22,383 legs over 34 test dates (Nov 10–27, Dec 1–16 2026; Nov 28–29 excluded from fitting and scoring). Sports: NBA 4,567; NHL 489; NCAAB 17,327.
- **Walk-forward pair correlation:** per test date, pairwise phi fit strictly on earlier dates, grouped by `(sport, relationship_type, side_pair)` (where relationship type mirrors `corr_pairs.py` base categories). Shrinkage `phi_shrunk = phi * n/(n+100)`. 1,160 date-group rows; missing/insufficient groups default to independent (`phi=0`).
- **Joint probability model:** `P_joint_est(S) = min(exp(Σ log p_i + Σ_{same-game pairs} log lift_ij), 0.999·min p_i)`, with pair log-lift capped ±1.5 and cross-game pairs independent. Pair lift = `(p_i p_j + phi sqrt(p_i(1-p_i)p_j(1-p_j))) / (p_i p_j)`.
- **RFQ markup function:** OLS on 165 fills from `corr_rfq_concentration.csv` (valid `fill_fair_a>0`, `n_legs>=2`):
  - `log M = 0.7613 − 0.1130·max_game + 0.1332·log(n_legs) − 0.2737·log(posted_mult) + 0.3026·I(rule=post)`
  - clustered SE by slate date: const 0.571, max_game 0.0185, log_n_legs 0.108, log_posted 0.099, post_rule 0.184.
  - `M` = `fill_fair_a`, clipped [0.02, 1.0]. Base scoring uses `rule=pre (0)` (conservative). `n_sports` fixed coefficient 0 (not identifiable in fills).
  - Stress: effective price `a = prod(ask)/M` multiplied by `1.0 / 1.2 / 1.5` (`M_stress = M/factor`, clipped ≥0.005).
- **Ticket target:** posted multiple `1/prod(ask)` targeted to 25x/100x/250x/500x/1000x; builder stops at ≥0.75T, avoiding >1.30T when possible; feasible final band [0.75T, 2.5T].
- **Builders:**
  - `IND`: greedy highest `log(p/ask)`, no game constraint.
  - `SPREAD`: greedy highest `log(p/ask)` with max 1 leg per game.
  - `CORR_OPT`: greedy maximizes incremental `log P_joint_est − log M_est`.
  - `HYBRID_2G`: max 3 legs per game (2–3 leg stacks), score `log(p/ask) + 0.5·corr_sum + 0.12·stack_bonus + 0.05·NHL-NO bonus`.
- **Scoring:** per $1 payout contract, `r = y − a − 0.07·a·(1−a)`; ROI = `Σr/Σa`; hit rate = mean `y`. CIs: 1,000-resample percentile bootstrap clustered by slate date (tickets are one per date, so dates are the valid cluster for ticket metrics; leg-level calibration also reports game-clustered and date-clustered CIs). Multiplicity: BH q-values and Holm adjusted p-values across all 60 tests.

### Leg-level calibration (test dates, p≥0.80 universe)

| Sport | Legs | Hit | p | Ask | Edge/payout (hit−ask) | Game-clustered 95% CI | Date-clustered 95% CI |
|---|---:|---:|---:|---:|---:|---|---|
| ALL | 22,383 | 0.8843 | 0.8940 | 0.8970 | −0.01264 | [−0.01975, −0.00636] | [−0.01779, −0.00690] |
| NBA | 4,567 | 0.8756 | 0.8843 | 0.8901 | −0.01447 | [−0.02524, −0.00352] | [−0.03097, +0.00444] |
| NHL | 489 | 0.8609 | 0.8684 | 0.8651 | −0.00411 | [−0.03861, +0.03157] | [−0.04454, +0.02080] |
| NCAAB | 17,327 | 0.8873 | 0.8973 | 0.8997 | −0.01240 | [−0.01996, −0.00442] | [−0.01808, −0.00627] |

The p≥0.80 leg universe is negative against the ask before parlay construction: realized hit trails ask by 1.26 cents per $1 payout (game and date CIs both below 0).

## 3. Results by builder, target, and markup stress

Table columns: number of feasible tickets (dates), realized hit [date 95% CI], fee-adjusted ROI on cost [date 95% CI], mean profit per $1 payout, mean effective cost `a`, mean base markup `M`, mean legs, bootstrap two-sided p, BH q, Holm p. Full rows for all 60 tests are in `fbq009_builder_target_summary.csv` and JSON.

### Base markup

| Target | Builder | N | Hit [95% CI] | ROI [95% CI] | Profit/$1 | mean a | mean M | Legs | p | BH q | Holm p |
|---:|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 25 | CORR_OPT | 34 | 0.176 [0.059, 0.324] | 0.670 [−0.465, 2.146] | 0.0684 | 0.1021 | 0.520 | 30.6 | 0.302 | 0.385 | 1.000 |
| 25 | HYBRID_2G | 34 | 0.294 [0.147, 0.441] | 4.852 [1.875, 7.890] | 0.2411 | 0.0497 | 0.814 | 5.8 | 0.002 | 0.008 | 0.120 |
| 25 | IND | 34 | 0.176 [0.059, 0.324] | 2.375 [0.077, 5.148] | 0.1218 | 0.0513 | 0.820 | 5.2 | 0.028 | 0.093 | 1.000 |
| 25 | SPREAD | 32 | 0.062 [0.000, 0.156] | 0.369 [−1.067, 2.591] | 0.0161 | 0.0435 | 0.974 | 5.3 | 0.771 | 0.784 | 1.000 |
| 100 | CORR_OPT | 34 | 0.118 [0.029, 0.235] | 1.422 [−0.489, 4.006] | 0.0673 | 0.0473 | 0.302 | 33.1 | 0.194 | 0.370 | 1.000 |
| 100 | HYBRID_2G | 34 | 0.147 [0.029, 0.294] | 6.864 [0.532, 14.618] | 0.1272 | 0.0185 | 0.602 | 9.3 | 0.012 | 0.042 | 0.539 |
| 100 | IND | 34 | 0.088 [0.000, 0.206] | 3.416 [−1.069, 8.886] | 0.0672 | 0.0197 | 0.555 | 8.5 | 0.096 | 0.218 | 1.000 |
| 100 | SPREAD | 32 | 0.000 [0.000, 0.000] | −1.069 [−1.069, −1.069] | −0.0159 | 0.0149 | 0.726 | 8.4 | 0.002 | 0.008 | 0.120 |
| 250 | CORR_OPT | 33 | 0.091 [0.000, 0.182] | 1.943 [−1.066, 5.733] | 0.0587 | 0.0302 | 0.205 | 36.4 | 0.230 | 0.370 | 1.000 |
| 250 | HYBRID_2G | 33 | 0.121 [0.030, 0.242] | 11.861 [2.055, 24.996] | 0.1112 | 0.0094 | 0.481 | 11.1 | 0.042 | 0.120 | 1.000 |
| 250 | IND | 33 | 0.061 [0.000, 0.152] | 4.788 [−1.069, 13.999] | 0.0495 | 0.0103 | 0.435 | 10.1 | 0.282 | 0.370 | 1.000 |
| 250 | SPREAD | 31 | 0.000 [0.000, 0.000] | −1.069 [−1.069, −1.069] | −0.0079 | 0.0074 | 0.587 | 11.0 | 0.002 | 0.008 | 0.120 |
| 500 | CORR_OPT | 33 | 0.091 [0.000, 0.212] | 3.953 [−1.068, 10.658] | 0.0716 | 0.0181 | 0.167 | 38.4 | 0.100 | 0.218 | 1.000 |
| 500 | HYBRID_2G | 33 | 0.061 [0.000, 0.152] | 10.085 [−1.070, 26.996] | 0.0548 | 0.0054 | 0.398 | 13.1 | 0.266 | 0.370 | 1.000 |
| 500 | IND | 33 | 0.061 [0.000, 0.152] | 8.413 [−1.070, 23.000] | 0.0538 | 0.0064 | 0.358 | 11.7 | 0.234 | 0.370 | 1.000 |
| 500 | SPREAD | 30 | 0.000 [0.000, 0.000] | −1.070 [−1.070, −1.070] | −0.0047 | 0.0044 | 0.500 | 13.1 | 0.002 | 0.008 | 0.120 |
| 1000 | CORR_OPT | 33 | 0.030 [0.000, 0.091] | 1.504 [−1.069, 8.082] | 0.0177 | 0.0118 | 0.136 | 40.8 | 0.685 | 0.726 | 1.000 |
| 1000 | HYBRID_2G | 32 | 0.062 [0.000, 0.156] | 17.675 [−1.070, 46.039] | 0.0589 | 0.0033 | 0.336 | 14.2 | 0.278 | 0.370 | 1.000 |
| 1000 | IND | 33 | 0.061 [0.000, 0.152] | 14.616 [−1.070, 39.033] | 0.0565 | 0.0039 | 0.287 | 13.8 | 0.284 | 0.370 | 1.000 |
| 1000 | SPREAD | 28 | 0.000 [0.000, 0.000] | −1.070 [−1.070, −1.070] | −0.0028 | 0.0027 | 0.422 | 14.6 | 0.002 | 0.008 | 0.120 |

### +20% harsher markup (cost ×1.2)

Tests with lower 95% CI > 0: `HYBRID_2G` at 25x (`ROI 3.866 [1.386, 6.398]`, BH q=0.008, Holm p=0.120), 100x (`5.542 [0.265, 12.003]`, q=0.042), 250x (`9.706 [1.534, 20.652]`, q=0.120). `IND` 25x loses its lower CI (`1.802 [−0.113, 4.113]`). `CORR_OPT` remains CI-negative or spanning 0 at every target.

### +50% harsher markup (cost ×1.5)

Tests with lower 95% CI > 0: `HYBRID_2G` at 25x (`ROI 2.881 [0.896, 4.906]`, q=0.008, Holm p=0.120) and 250x (`7.551 [1.014, 16.308]`, q=0.120). 100x HYBRID CI just touches 0 (`4.220 [−0.001, 9.389]`). All `CORR_OPT`, `IND`, `SPREAD` rows have lower CI ≤ 0 at every target.

### Feasibility (out of 34 test dates)

| Builder | 25x | 100x | 250x | 500x | 1000x |
|---|---:|---:|---:|---:|---:|
| IND | 34 | 34 | 33 | 33 | 33 |
| SPREAD | 32 | 32 | 31 | 30 | 28 |
| CORR_OPT | 34 | 34 | 33 | 33 | 33 |
| HYBRID_2G | 34 | 34 | 33 | 33 | 32 |

## 4. Paired comparisons: CORR_OPT vs other builders (base markup)

Date-clustered bootstrap on common dates; ROI diff is paired per-date `CORR_OPT ROI − other ROI`, hit diff is paired per-date hit difference.

| Target | Comparison | N dates | ΔROI [95% CI] | p(ROI) | ΔHit [95% CI] | p(hit) |
|---:|---|---:|---|---:|---|---:|
| 25 | vs IND | 34 | −1.62 [−3.88, +0.51] | 0.130 | 0.000 [−0.118, +0.118] | 0.793 |
| 25 | vs SPREAD | 32 | +0.55 [−2.13, +2.91] | 0.657 | +0.125 [0.000, +0.281] | 0.126 |
| 25 | vs HYBRID_2G | 34 | −4.08 [−7.08, −1.18] | 0.004 | −0.118 [−0.294, +0.029] | 0.084 |
| 100 | vs IND | 34 | −1.66 [−6.79, +2.73] | 0.573 | +0.029 [−0.088, +0.118] | 0.807 |
| 100 | vs SPREAD | 32 | +2.84 [+0.52, +5.75] | 0.002 | +0.125 [+0.031, +0.250] | 0.026 |
| 100 | vs HYBRID_2G | 34 | −5.45 [−13.42, +1.22] | 0.124 | −0.029 [−0.176, +0.118] | 0.647 |
| 250 | vs IND | 33 | −4.18 [−15.55, +3.50] | 0.400 | +0.030 [−0.061, +0.152] | 0.789 |
| 250 | vs SPREAD | 31 | +2.40 [+0.001, +6.13] | 0.002 | +0.065 [0.000, +0.161] | 0.256 |
| 250 | vs HYBRID_2G | 33 | −10.27 [−23.40, +0.98] | 0.082 | −0.030 [−0.152, +0.091] | 0.513 |
| 500 | vs IND | 33 | −4.80 [−19.00, +6.05] | 0.462 | +0.030 [−0.061, +0.122] | 0.763 |
| 500 | vs SPREAD | 30 | +1.53 [+0.001, +4.58] | 0.002 | +0.033 [0.000, +0.100] | 0.683 |
| 500 | vs HYBRID_2G | 33 | −6.85 [−21.90, +5.42] | 0.350 | +0.030 [−0.061, +0.152] | 0.811 |
| 1000 | vs IND | 33 | −16.69 [−48.02, +4.29] | 0.274 | −0.030 [−0.122, +0.061] | 0.386 |
| 1000 | vs SPREAD | 28 | +0.001 [0.000, +0.001] | 0.002 | 0.000 [0.000, 0.000] | 0.002 |
| 1000 | vs HYBRID_2G | 32 | −15.76 [−43.10, +4.42] | 0.304 | −0.031 [−0.125, +0.062] | 0.372 |

At 1000x, SPREAD never wins and CORR_OPT's tiny positive difference is degenerate (both hit near 0). `CORR_OPT` beat `SPREAD` on hit rate at 100x only; it did not beat `IND` on hit or ROI at any target.

## 5. What worked, what failed, interpretation

- **Worked:** Walk-forward pair phi estimation and the markup-aware greedy `CORR_OPT` were implementable and produced feasible tickets on 33–34/34 dates. `CORR_OPT` avoided zero-hit failure of `SPREAD` at high targets (ou 3–17% hit vs 0% SPREAD). The 25x `HYBRID_2G` pattern consistently beat break-even in both subperiods and under both markup stress levels.
- **Failed:** `CORR_OPT` did not beat the simpler `IND` builder; its pair-lift sum over-rewards same-game concentration, selecting mean max-game 9.5–13.2 legs and 30–41 legs total. Its point ROI is unstable and collapses under harsh markup because concentrated tickets hit the `M` floor. `SPREAD` (max 1/game) failed to win any ticket above 25x and had a negative or CI-spanning ROI everywhere. No builder survived Holm correction.
- **Why HYBRID_2G looks positive:** It targets 2–3 legs per game, which caps markup (`M≈0.81` at 25x, `0.60` at 100x) while capturing structural ladder redundancy. On 25x tickets, 91% contain a same-game same-market-side duplicate; the mean realized hit is 29.4% while market-implied product probability is ~4%. This is an arbitrage against product-of-asks pricing if Kalshi really fills such tickets at `fill/fair_a≈0.81`, but it is exactly the case the parent correlation study warned about: multiplicative correlation credit on structural pairs is a redundancy effect, not tradable correlation, and makers charge larger haircuts on concentrated tickets. Our linear `M` fit likely understates that haircut for nested no-arbitrage-style ladders.
- **Practical read:** Do not deploy `CORR_OPT` as specified. If testing `HYBRID_2G` forward, cap/ban same-game same-market same-side ladders (treat them as one leg), require at least 4–6 distinct games, use a nonlinear filler-haircut model estimated on real RFQ fills of small concentrated tickets, and re-check whether fills actually clear at the modeled `M`.

## 6. Files

- `fbq009_parlay_optimizer.py` — full study script.
- `fbq009_parlay_optimizer.json` — method, markup coefficients/OOS check, leg calibration, feasibility, verdict, all 60 summary rows.
- `fbq009_builder_target_summary.csv` — flat summary table.
- `fbq009_tickets.csv` — ticket-level records (all stresses) for audit.
- `fbq009_comparisons.json` — paired date-clustered CORR_OPT comparisons.
- `fbq009_run.log` — run log.
