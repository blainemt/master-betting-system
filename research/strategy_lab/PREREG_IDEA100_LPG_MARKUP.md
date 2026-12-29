# PREREG — IDEA-100: does the combo maker charge more (residual markup) for dense same-game stacks than for sparse ones? (forward, PAPER / RESEARCH ONLY)
Frozen 2026-12-01 ~03:12 PT by Strategy Lab, before any fill placed after the cutoff below exists. Opened under the close-one-to-open-one
policy (PREREG_REGISTRY.md): it is paid for by the CLOSED-NO-DATA closures of EXP21, IDEA-29, IDEA-35, IDEA-37 and IDEA-60.

## Background (descriptive only, Exp 62, exp62_idea100_results.json)
On the Exp 57 rows (fills n=32, 6 nights 2026-10-21..11-29; quotes n=120, 2 nights 11-29..11-30) no n_legs bucket has >= 3 SPARSE and
>= 3 DENSE rows in the same source, so no within-bucket comparison exists yet. This prereg is the only route to a claim.

## Data (only these)
- Fills: data/real_kalshi_combos.jsonl rows with placed_at **> 2026-12-01T03:12:00-08:00**, a legs_file, every leg with an allowed
  fill-time ask (Exp 19b priority entry_ask > live_ask > ask > yes_ask > ask_drafted), price p = yes_price else cost/contracts, 0<p<1.
  Exactly the Exp 57 loader. RFQ quotes are NOT part of this test (never pooled with fills).
- Read-only. No RFQs, no orders; fills exist only if real tickets are placed by their owner — SL places nothing.

## Statistic
- r = log(p / prod leg asks) − log U, U = one-factor Gaussian copula uplift, rho = 0.0325 FROZEN, Gauss-Hermite 60 nodes.
- LPG = n_legs / n_games (game key = ticker segment 2). SPARSE LPG <= 3, DENSE LPG >= 8, middle excluded.
- n_legs buckets 2-9, 10-19, 20-39, 40+. Estimate Δ = weighted mean over buckets (weight = min(n_sparse, n_dense)) of
  [median r DENSE − median r SPARSE], using only buckets with >= 3 of each.
- 95% CI: night-clustered bootstrap (PT placement date), B = 2000, seed 100.

## Trigger and ONE look
- Trigger: >= 40 forward fills over >= 10 distinct nights, AND >= 10 SPARSE and >= 10 DENSE fills in at least one shared bucket.
- `python3 exp63_idea100_forward.py count` prints ONLY counts (fills, nights, SPARSE/DENSE/middle per bucket, date_min/date_max).
  It never prints r, medians, markups or prices. `score` refuses to run until the trigger holds, then runs once and writes
  exp63_idea100_score.json; that first file is the result.
- IDEA-56: print date_min, date_max, n_days, n_games; n_days < 14 -> TOO SHORT, no verdict.

## Decision
- CONFIRMED (dense stacks carry extra markup beyond the copula): Δ > 0 and CI excludes 0. NOT CONFIRMED otherwise.
  Δ < 0 with the CI excluding 0 is reported as the opposite finding. Not about outcomes or edge — pricing only; any construction
  consequence is a recommendation to the builder owner, not an SL change.
- Kill / CLOSED-NO-DATA: if by 2027-01-31 the trigger is not met, close as CLOSED-NO-DATA.

## Counterargument (stated before freezing)
Fills arrive at ~5/night on placement nights only and recent construction styles are dense-heavy (Exp 62: 0 SPARSE 40+ fills), so
the shared-bucket condition may never be met; quotes come from 2 nights in one period and are excluded. Expect CLOSED-NO-DATA or
INCONCLUSIVE.
