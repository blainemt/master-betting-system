# Round 036 PREREG — smooth price-level combo markup (no floor) with a kink check at q = 0.001; re-price NHL stacks; test 1000x leg selection (fewer / cheaper-markup legs, same-player overlap) vs tier-1-first builds (paper)
Written Dec 16 2026 ~1:37 AM PT, before any round-036 fit or build. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and the frozen round-028 rule not scored. Exposed data only (Oct 21 – Dec 14). A weak 1000x result is a pricing and leg-selection problem to solve, not evidence that big parlays don't work.

## Data (read-only)
round_033/fills_sides.csv (236 round-021 fills); round_031/tickets.csv (seed-31 paper stacks) for re-pricing; the round-026/027/028 NHL HY leg pool via round_028/sig028.py for new builds.

## Part 1 — smooth markup
- SMOOTH: OLS ln M = a + b·legs + c·maxgame + d·hasNHL + e·pairs + g·(−ln q), all 236 fills, no censoring.
- KINK check: add h·max(0, −ln(q/0.001)). Call KINK if h's 95% CI excludes 0, else NO KINK.
- Date-clustered bootstrap 2,000 (seed 3636).
- Re-price round_031 tickets G2@250/500/1000 and G3@1000 with SMOOTH (primary) and SMOOTH+KINK (sensitivity); payout = min(1/price, 1000), price floored at nothing. R_adj = hits / Σ(1/payout), date-clustered CI. Compare with R032 and round-035 MECH.

## Part 2 — 1000x leg selection
New builds, 200 draws per date on dates with >=3 eligible games, main seed 36; each draw picks 2 games (G2) and 3 games (G3), shared across arms. Every arm is banded AND paid with the SMOOTH markup (hasNHL = 1, pairs = same-player count on the ticket): band 1000x = post-markup payout in [800, 1280], paid min(payout, 1000), 30 attempts, one-rung-per-player/series rule as in the pool.
Arms:
- BASE: current tier-1-first random order.
- LOW (fewer legs): order by NO ask ascending with U(−0.02, +0.02) jitter, so the cheapest legs (largest multipliers) go first.
- T1 (asks away from the .97 extreme): tier-1 legs only (NO ask .80–.88), random order.
- PAIR (same-player overlap): players with both a PTS and an AST leg in the pool come first, both legs consecutively, tier-1-first player order; then the rest tier-1-first.
Metrics per arm and shape: build rate, legs, hit rate, median paid payout, R_adj [CI], $1 P&L.
Primary: paired $1 P&L, arm − BASE, both built, by (date, draw), date-clustered CI, for G2@1000 and G3@1000 (6 comparisons). Call SUPPORTED if the CI is above 0, REFUTED if below, else INCONCLUSIVE. Stability: seeds 3601–3605, SIGN-STABLE if >= 4/5 seeds share the main sign.
Secondary (descriptive): hit rate difference arm − BASE, payout difference.

## Not a promotion
Exposed only. No live ticket change regardless of result. Six primary comparisons; a single SUPPORTED call is a lead, not a rule.
