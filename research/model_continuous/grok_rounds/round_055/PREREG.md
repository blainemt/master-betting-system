# Round 055 preregistration (paper only)
Written Dec 16 2026 ~4:50 AM PT, after read-only data checks and before any round 055 scoring or build. Ledger read first (as of 4375945eb). NHL in-sample branches stay parked. No messages, no live quote/preview/order, no process or capture started or restarted. Nothing on Dec 15 or later scored; no frozen rule scored. Blaine's Dec 15 tickets are described only as recorded outcomes, not scored as a test.

## T1 — L28 NBA points 21+ NO legs alone
Pool: round_017/rows_exposed.csv, KXNBAPTS, NO ask .80–.97, line (k) ≥ 21, Oct 20 – Dec 14, one leg per player per ticket.
Shapes: G1 = single game (each NBA game with ≥ 6 eligible legs); GS = slate-wide (dates with ≥ 4 games having eligible legs).
Bands 10x [8,13], 20x [16,26], 50x [40,64], 100x [80,125], 250x [200,320], 500x [400,640], 1000x [800,1000]. 200 draws per game/date. Add legs in random order until payout after markup is in the band.
Markup: round 053 non-NHL fill fit ln M = 0.2165 + 0.00515·legs; adverse +1 se; no-markup reference.
Seeds 55 + 5501–5505.
Score R_adj, game-clustered CI for G1 and date-clustered CI for GS. Battery: pricing, leave-one-cluster-out, top-cluster share, pass 158 (without top 2 clusters, top share), seeds, halves (split Nov 17), build rate, looks count for the NBA family.
Comparison: round 053 slate-wide NBA points + threes high-alt (all rungs) as the reference.

## T2 — L30 cash-out paths
Read-only inventory of non-protected files for combo bid histories or leg bid paths before Dec 15. If none usable, record cash-out as untestable and stop the branch.

## T3 — real combo fills, winners vs losers (descriptive)
data/real_kalshi_combos.jsonl, grouped by combo ticker; outcome from settlement/close rows. Winner = settled yes, or sold with pnl > 0. Loser = settled no, or sold with pnl ≤ 0.
Pregame features: leg count, games, leagues, stat types, rungs, NO share, mean leg ask, share of legs with ask ≥ .90, payout multiple (1/fill price), markup.
Report medians/means by group, and which features are knowable before the games.
Exclude combos whose legs are on Dec 15 or later from any outcome comparison; list them separately as recorded.

## T4 — child tests
Propose 2–3 from T3; do not run unless quick and preregistered in an addendum before running.
