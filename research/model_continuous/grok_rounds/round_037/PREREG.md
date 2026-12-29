# Round 037 PREREG — same-player-pairs builds vs tier-1-first at 2-game 50x/100x/250x/500x; 3-game 1000x pairs + trim of repeat-killer roles; freeze of the round-036 3-game 1000x pairs rule (paper)
Written Dec 16 2026 ~1:46 AM PT, before any round-037 build or score. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; the frozen round-028 rule not scored. Exposed data only (Oct 21 – Dec 14). Weak results are selection problems to solve, not evidence that big parlays don't work.

## Data (read-only)
round_033/fills_sides.csv (236 fills) for the markup; the NHL HY leg pool via round_028/sig028.py (same pool as rounds 026–036).

## Markup (banding AND pricing, every arm)
SMOOTH+KINK from round 036, refit identically on the 236 fills: ln M = a + b·legs + c·maxgame + d·hasNHL + e·pairs + g·(−ln q) + h·max(0, −ln(q/0.001)); hasNHL = 1, pairs = same-player count on the ticket. Payout = exp(−ln q − ln M), paid min(payout, 1000).

## Builds
200 draws per date on dates with >= 3 eligible games; each draw picks 2 games (G2) and 3 games (G3), shared across arms; 30 attempts per arm/band. Main seed 37; stability seeds 3701–3705.
Bands (post-markup payout): 50x [40, 64], 100x [80, 128], 250x [200, 320], 500x [400, 640], 1000x [800, 1280].
Arms:
- BASE: tier-1-first random order (current).
- PAIR: round-036 PAIR order (players with both PTS and AST legs first, both legs consecutively, tier-1-first player order; then the rest tier-1-first).
- PAIRTRIM (G3@1000 only): PAIR order on the pool after dropping repeat-killer legs: role TOP with NO ask <= .85, and role D_PP with NO ask <= .87.
Shapes: G2 at 50x/100x/250x/500x with BASE and PAIR; G3 at 1000x with BASE, PAIR, PAIRTRIM.

## Primary (6 comparisons)
Paired $1 P&L by (date, draw), both built, date-clustered bootstrap 2,000 (seed 3739):
1–4. G2 PAIR − BASE at 50x, 100x, 250x, 500x.
5. G3@1000 PAIRTRIM − PAIR.
6. G3@1000 PAIRTRIM − BASE.
Call SUPPORTED if CI > 0, REFUTED if CI < 0, else INCONCLUSIVE. Stability: SIGN-STABLE if >= 4/5 of seeds 3701–3705 share the main sign. Leave-one-date-out: min and max of the diff; flag any sign flip; report the share of the diff carried by the top date.
Secondary: G3@1000 PAIR − BASE under SMOOTH+KINK (replication of round 036, which used SMOOTH); per-arm build rate, legs, hit rate, median payout, R_adj [CI]; autopsy of busted legs.
Rollover (descriptive, 50x/100x only): per arm, a $1 ticket rolled into the same arm on the next slate date. Rollover R = Σ_d h_d·h_(d+1) / Σ_d 1/(pay_d·pay_(d+1)), with h_d and pay_d the date's mean hit rate and median payout.

## Freeze
FREEZE_R036_PAIR.md (this commit) freezes the round-036 3-game 1000x PAIR rule before any round-037 result. Scoring only on slates Dec 16 2026 or later, never Dec 15.

## Not a promotion
Exposed only. No live ticket change regardless of result.
