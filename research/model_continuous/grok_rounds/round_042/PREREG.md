# Round 042 PREREG — one-leg-per-player (CAP, no same-player pairs) vs tier-1-first at 2-game 50x/100x/250x and 3-game 500x/1000x under four pairs-markup assumptions (paper)
Written Dec 16 2026 ~2:46 AM PT, before any round-042 build or score. Paper only: no live quote requested or taken; no previews, orders, sells or messages; no paid fetches; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored. Exposed data only (Oct 21 – Dec 14). Weak results are selection problems to solve, not evidence that big parlays don't work.

## Why
Round 041 showed every NHL all-NO stack carries many same-player PTS+AST pairs (tier-1-first: ~14 per 3-game 500x ticket, ~27 per 1000x), so its price depends on an untested markup term. A CAP ticket has no same-player pairs, so its price does not depend on that term at all.

## Markups (as round 041; used for banding AND payout; builds redone per markup)
SMOOTH+KINK refit on round_033/fills_sides.csv; pairs coefficient e: FIT (as fitted, ≈ −0.0137), ZERO (0), CORRH (+0.031), CORR (+ln 1.070 = +0.0677).

## Builds
- BASE: tier-1-first random order (as rounds 026–041).
- **CAP:** the same tier-1-first random order, but a leg is skipped if the ticket already has a leg on that player (one leg per player).
- 200 draws/date, 30 attempts, same games per draw for both arms. 2-game shapes on slates with >= 3 eligible games; 3-game shapes on slates with >= 4 (round 041 filters). Main seed 42; stability seeds 4201–4205 for every markup.
- Bands: 2-game 50x [40, 64], 100x [80, 128], 250x [200, 320]; 3-game 500x [400, 640], 1000x [800, 1280].

## Primary (5 shapes)
CAP − BASE paired $1 P&L, both built, date-equal weight (mean over dates of date-mean diff), date bootstrap 2,000 (seed 4239).
- **SUPPORTED** if the CI is above 0 under both FIT and ZERO (round 041 rule). **REFUTED** if below 0 under both. Otherwise NOT SUPPORTED, naming the failing markup. EMPTY if < 500 matched tickets or < 3 hit dates across both arms under a markup.
- **ROBUST** (added label) if, in addition, under CORRH and CORR either the CI is above 0, or BASE builds on < 10% of draws while CAP R_adj CI lower > 1.
- Seeds 4201–4205: SIGN-STABLE if >= 4/5 share the main sign. Leave-one-date-out min/max and top-date share.
## Reported per arm and markup
Build rate (share of draws built), tickets, legs, same-player pairs, hit rate (hits, dates), median payout, R_adj [CI] (date bootstrap), ticket-weighted diff.

## Not a promotion
Exposed only. No live ticket change regardless of result.
