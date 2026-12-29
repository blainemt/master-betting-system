# CLA-655 scripts: pricing, devig and execution x live/sharp

All numbers in the report came from inline `jq` passes run on 2026-12-28 between about 06:33 and 06:40 PT. `python3` needed approval in this runner, so `cla655_pricing_exec_live_gate.py` was **never executed**. Inputs are sibling extracts only. No SQLite database or Odds API parquet file was opened, and no Dec 27+ outcomes were read: `e645` ends Dec 26, `pl_join` ends Dec 25, and `g628` is filtered with `sl < "2026-12-27"`.

| File | What it holds |
|---|---|
| `p1_exec_decomp.json` | Placed non-NCAAB legs (mid >= 0.80, unique leg at the earliest placement): hit, mid, ask, taker tax, hit−mid with game-clustered SE, by phase, width, 60-min move, quote age, phase×width, in-play×age and side |
| `p2_move_weight_wf.json` | Walk-forward weight `w` in `p = m0 + w·(m1 − m0)` (expanding window, refit per test date); Brier for the last mid, the first mid and the WF arm by sport × move; a stale-last-quote split |
| `p2b_move_cells_se.json` | Residual against the last mid by sport × move, with game-clustered SE |
| `p3_halftime_median_mean.json` | Halftime remaining-total OLS (`u = h2 − tc/2` on `x = h1 − tc/2`); residual SD, median and skew; test hit rates for normal-mean, normal-median-shift and empirical-quantile arms at the 90 and 95 rungs, both tails |
| `p4_live_anchor.json` | Fill-time ask vs the tracker's last mid by phase (pre 60+, pre 0–59, live 0–20, live 20+) |
| `multiple_testing_ledger.jsonl` | 82 looks in 5 families; none promoted |
| `cla655_pricing_exec_live_gate.py` | Shadow gate G0–G8, schema `cla655.pricing_exec_live.v1`, unexecuted |

## Programs (paste inline; `jq -f` is refused in this runner)

Paths: `R=/workspace/master-betting/research/claude_architect/reports`.

**P1** `jq -s -c '<prog>' R/CLA-641_scripts/pl_join.jsonl`. The body defines:
- `cell(f)`: group_by f, then per group n, games, hit, mid=mean(mnow), ask=mean(anow), tax=ask−mid, r=hit−mid and SE = sqrt(Σ_g (S_g − k_g·r)²)/n.
- `ph`: lead ≥ 180 / ≥ 60 / ≥ 0 / < 0.
- `wd`: wnow ≤ 0.025 / ≤ 0.055 / else.
- `mv`: mnow − m60 ≤ −0.02 / ≥ 0.02 / flat / no_m60.
- `ag`: age ≤ 15 / ≤ 60 / ≤ 180 / else.

Then: `map(select(.hit != null and .mnow != null and .anow != null and .mnow >= 0.80 and .lead != null and .sp != "cbb")) | group_by(.m + ":" + .s) | map(max_by(.lead))` and the cells. Note: NCAAB is `sp == "cbb"` in this file.

**P2** `jq -s -c` over `R/CLA-645_scripts/e645.jsonl`:
- Keep rows where `b0, b1 >= 0.30`, `a1 − b1 <= 0.055`, and `m1` is 0.80–0.985.
- Set `dm = m1 − m0` and `stale = (tip − t1)/60 > 120`.
- For each test date `D[6:]`, fit `w = Σ (y − m0)·dm / Σ dm²` on the earlier dates, using only rows with |dm| ≥ 0.02.
- Set `pw = clamp(m0 + w·dm)`. Score Brier for `m1`, `m0` and `pw`.

**P2b** uses the same filter on all dates. The residual is `y − m1` by `[s, fell/flat/rose]`, with a game-clustered SE.

**P3** `cat g628_nba.jsonl g628_ncaab.jsonl | jq -s -c`. The first 344 rows are NBA and the rest are NCAAB.
- `x = h1 − tc/2`, `u = h2 − tc/2`, `T = h1 + h2`.
- OLS on `sl < cut` (NBA 2026-12-01, NCAAB 2026-12-05). Residual SD uses `n − 2`. The median and the 5/10/90/95 quantiles come from the sorted training residuals.
- Test centre `c = h1 + tc/2 + a + b·x`. NO rung k: hit = `T < c + z·sd` (z 1.2816 / 1.6449). YES rung: `T > c − z·sd`. The median arm adds the median residual to `c`; the empirical arm uses the quantiles.

**P4** uses `pl_join` with `a >= 0.80`, unique legs at the earliest placement, grouped by phase (lead ≥ 60, ≥ 0, ≥ −20, else). It reports hit − a with a game-clustered SE, a − mnow, and the Brier score for each anchor.

## Golden values
- P1: N = 1,807 unique legs (125 games); all-cell hit 89.2, mid 88.0, ask 88.8.
- P2: 18,684 legs, 22 dates, 13,763 test rows; `w` on 2026-12-26 = 1.011.
- P3: NBA a −0.20, b −0.056, sd 14.27, skew 0.41. NCAAB a 5.56, b 0.337, sd 13.19, skew 0.266.
- P4: live 20+: n 84, hit 79.8, fill ask 90.2.
