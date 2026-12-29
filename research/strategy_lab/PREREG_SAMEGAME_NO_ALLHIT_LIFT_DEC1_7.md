# PREREG — same-game legsets give no all-hit lift over the product of fill-time asks (tickets created Dec 1-7, 2026; PAPER / RESEARCH ONLY)
Frozen 2026-12-01 04:27 PT (commit 168f0b24b) by Strategy Lab (Blindspots ask, research/blindspots/2026-12-01_same-game-clustering-real-tickets.md), before any
ticket created on or after 2026-12-01 00:00 PT exists in data/real_kalshi_combos.jsonl (latest placed_at at freeze: 2026-11-30 19:46 PT).
Script: exp72_samegame_allhit_forward.py. Registry: opened against the running closure surplus (PREREG_REGISTRY.md).

## Background (Exp 71, independent re-check on Market Scout's leg file, 264 tickets)
- Game-level D (unique leg+side per game, games with >= 2 legs): **3,613 legs / 454 games, D = 1.51** (null 0.85-1.19, p < 0.001) —
  Blindspots' 1.517 reproduced (all games incl. singletons: 3,903 / 744, D 1.47). Same statistic as Exp 45c/59, different sample
  (real placed legs at 1-min candle asks, all sports; Exp 59 = NBA YES 0.70-0.85 rungs).
- All-hit per (ticket, game) legset with >= 2 legs: 452 vs 443.2 expected from the product of asks (ratio 1.02; copula 1.007) on 852 legsets.
  Blindspots: 441 vs 447.5 on 887 (0.986). Same conclusion: ~1.0; clustering shows up as multi-miss blowups, not extra all-hits.

## Cohort and data
- Tickets: data/real_kalshi_combos.jsonl order rows (no `event` key) with a KXMVE ticker and placed_at in [2026-12-01 00:00, 2026-12-08 00:00) PT;
  first placed_at = fill time. Legs: the combo market's `mve_selected_legs` (public GET).
- Game key = (sport, leg ticker.split('-')[1]). Legset = all legs of one ticket in one game, size >= 2.
- Leg ask a = last valid 1-minute candle within 30 min before the ticket's fill (YES: yes_ask close; NO: 1 − yes_bid close) — Market Scout's
  sweep-2 method (stored leg asks cover only ~27% of legs, so they are not used).
- Outcome: all legs of the legset settle on their side. Legsets with a scalar/void leg or a leg without a candle ask are dropped and counted.

## Metric, look, decision
- O = number of all-hit legsets; E = sum of products of asks; ratio O/E and diff O − E. Secondary: E under the one-factor copula, rho = 0.0325.
- 95% CIs for the ratio: game-clustered bootstrap (seed 72) AND night-clustered bootstrap (placement PT date, seed 73), B = 2000 each.
- ONE look: first `score` run on/after 2026-12-09 PT with every cohort legset settled (the script refuses earlier and refuses a 2nd look).
  `count` prints tickets / legs / legsets / games / nights only — no results, no asks.
- IDEA-56: 7 placement nights < 14 -> the result is labelled **TOO SHORT (provisional)**; it is still computed and reported once.
- **Equivalence margin 1.10 (set now, before any Dec 1-7 data):** claim **NO LIFT** iff the ratio CI upper bound is < 1.10 under BOTH clusterings;
  LIFT iff the lower bound is > 1.10; else INCONCLUSIVE. Why 1.10: a typical small stack has 2-4 same-game groups, so a 10% per-group lift is
  ~20-45% on ticket P(win) — the smallest effect that would justify paying for same-game stacking; below it the effect is inside the
  ask-to-fill markup noise (Exp 57 slopes) and would not change construction. Blindspots' pass rule is the same (CI excludes 1.10).
- Counterargument: legsets overlap across tickets and one week gives maybe 100-300 legsets, so the CI will likely be wider than ±10%
  (INCONCLUSIVE). No builder/placement change from any outcome; report to the owners only.
