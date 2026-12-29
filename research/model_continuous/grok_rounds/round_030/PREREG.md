# Round 030 PREREG — spread the stack: 3- and 4-game vs 2-game NHL all-NO HY stacks at real 250x/500x/1000x; classify 2-game misses (blowup vs star leg); leg-level check of the top-2 players per game by PTS 2+ price (paper)
Written Dec 16 2026 ~1:10 AM PT, before any round-030 ticket is built or any outcome split by the top-2 flag. Only a no-outcome coverage check ran first (counts below). Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched. Blaine's 250x/500x/1000x targets are ideas being tested, not rules. A miss is a selection problem. All exposed data (Oct 21 – Dec 14). Dec 15 and the frozen round-028 held-out rule are NOT scored.

## Data (read-only)
Same eligible NHL games (354) and HY leg pool (10,528 legs) as rounds 026–029 via round_028/sig028.py; round_017/rows_exposed.csv for PTS 2+ asks (age_h <= 3); game_lines.db results for game goals. No other DBs opened.

## H1 — tickets: game spread (primary)
Arms on the same date and draw (round 026 build: tier-1-first random order, round-021 post-markup bands 250x [200,320], 500x [400,640], 1000x [800,1280], payout cap 1000, 30 attempts, 200 draws/date, main seed 30):
- G2: 2 random eligible games (= NR). G3: 3 random games. G4: 4 random games. Each arm draws its games independently.
- Dates: >= 4 eligible games (37 dates).
Primary: G3 − G2 paired $1 P&L at 250x (both built); SUPPORTED if CI lower > 0, REFUTED if CI upper < 0, else INCONCLUSIVE. Secondary: G4 − G2 at 250x; both at 500x and 1000x; built share per arm and difference; R_adj = hits / Σ(1/payout) with date-clustered CI; concentration-markup sensitivity (round 025 fit: log M = 0.099 + 0.0063 legs + 0.0156 max-legs-in-one-game + 0.098); legs per ticket and max legs in one game. Seeds 3001–3005: SIGN-STABLE if diff > 0 in >= 4 of 5 and pooled R_adj higher; SIGN-STABLE-NEG if <= 1 of 5 and pooled lower; else UNSTABLE.
Expectation either way: more games means fewer legs per game (less exposure to one blowup) but more games that each must stay quiet.

## H2 — classify G2 misses (descriptive, main seed, 250x and 500x)
- BLOWUP: some game on the ticket has >= 5 busted legs.
- STAR-QUIET: total busts <= 2, and every busting leg is in a game with <= 5 actual goals.
- OTHER: everything else.
Counts and shares, plus the top-2 flag share among STAR-QUIET busting legs vs its share of legs.

## H3 — leg level: top-2 players per game by PTS 2+ YES price (checked before any stack test)
top2 = player is one of the 2 lowest PTS 2+ NO asks in his game (last pre-tip ask). Flag applies to all his HY legs (mostly PTS 3+ and AST 2+). Coverage: 1,372 legs (13%); 91% are round-026 TOP (first-line/PP1 forwards); 22% of TOP legs are top2.
R = NO wins / Σ NO ask, date-clustered bootstrap 2,000, seed 3030. Primary ratio top2 / rest. Overlap control (because round 026 found TOP vs refill flat and dropping TOP hurt): top2 / other-TOP legs.
SEPARATES only if top2/rest CI upper < 1 AND top2/other-TOP CI upper < 1 (top2 is worse than both). Otherwise no stack test.
If it separates: G2D = G2 pool minus top2 legs, paired vs G2 on same draw at 250x/500x/1000x, same calls and seeds.

## Autopsy (preregistered)
G2/G3/G4 misses at 250x/500x: median busts, near-miss share, single-leg killers named with role, top2 flag and game goals; most-busting games; which spread or flag would have avoided them.

## Not a promotion
Exposed only. No live ticket change regardless of result. Frozen held-out arms unchanged.
