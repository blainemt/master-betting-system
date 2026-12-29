# Round 031 PREREG — 3-game NHL all-NO at real 1000x vs 2-game at 500x (equal $1 stake, same dates); same-player PTS+AST co-bust at the leg level, cap test only if it separates (paper)
Written Dec 16 2026 ~1:13 AM PT, before any round-031 ticket is built or any pair outcome computed. Only a no-outcome coverage check ran first. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched. Blaine's 500x/1000x targets are ideas being tested, not rules. A miss is a selection problem. Exposed data only (Oct 21 – Dec 14). Dec 15 and the frozen round-028 rule are NOT scored.

## Data (read-only)
Same eligible NHL games (354) and HY leg pool (10,528 legs) as rounds 026–030 via round_028/sig028.py; game_lines.db results for game goals. No other DBs opened.
Coverage: 4,063 player-games have both a PTS NO leg and an AST NO leg in the pool (8,126 legs, 77% of the pool). 43 dates have >= 3 eligible games.

## H1 — tickets (primary)
Build as rounds 026–030: tier-1-first random order, round-021 post-markup bands 500x [400,640], 1000x [800,1280], payout cap 1000, 30 attempts, 200 draws per date, main seed 31. Dates with >= 3 eligible games.
Arms, each drawing its own games on the same date and draw index: G2 (2 random games) at 500x and 1000x; G3 (3 random games) at 1000x.
- **Primary:** G3@1000x − G2@500x paired $1 P&L on draws where both built. SUPPORTED if date-clustered 95% CI lower > 0, REFUTED if upper < 0, else INCONCLUSIVE.
- **Equal-stake per attempt (secondary):** same comparison over all draws, with an unbuilt ticket = $0 (no stake), so build rate counts.
- **Leave-one-slate-out:** recompute the primary paired mean dropping each date in turn; report min, max and the number of dates whose removal flips the sign.
- **G3@1000x − G2@1000x** where both built (secondary).
- R_adj = hits / Σ(1/payout) per arm with CI; concentration-markup sensitivity (round 025 fit) on all of the above; hits by slate.
- Seeds 3101–3105: SIGN-STABLE if diff > 0 in >= 4 of 5 and pooled G3@1000x R_adj > G2@500x; SIGN-STABLE-NEG if <= 1 of 5 and pooled lower; else UNSTABLE.

## H2 — leg level: same-player PTS + AST NO legs (checked before any cap test)
Pairs = player-games with both a PTS (k >= 2) and an AST NO leg in the pool (if several, the PTS leg and the AST leg kept by the pool's one-rung rule).
- Lift = R_pair / (R_PTS × R_AST), where R_pair = Σ(y_P·y_A) / Σ(a_P·a_A) and R_PTS = Σ y_P / Σ a_P, R_AST = Σ y_A / Σ a_A, all over the same pairs. Date-clustered bootstrap 2,000, seed 3131.
- Lift > 1 means the two legs win (and bust) together more than independent prices imply. That **helps** an all-NO stack priced as independent legs (both cash together). Lift < 1 means pairs are worse than independent.
- Also reported: P(both bust | at least one busts), and P(AST busts | PTS busts) vs P(AST busts), by rung (PTS 2+ vs 3+, AST 1+ vs 2+).
- **Cap test gate:** run "one leg per player per ticket" (CAP) on 2-game 250x/500x paired vs G2 only if lift CI upper < 1. Otherwise not run. Known before scoring: a cap would remove about 4,063 legs (39% of the pool), the kind of pool cut that failed to build in rounds 026–027.

## Autopsy (preregistered)
G3@1000x and G2@500x misses: median busts, near-miss share, single-leg killers named with role, game and goals; blowup share (a game with 5+ busts); same-player double busts (PTS and AST of one player both busted) as a share of busted legs; cashed sets with game goals.

## Not a promotion
Exposed only. No live ticket change regardless of result. Frozen held-out arms unchanged.
