# Round 028 PREREG — game-level selection by non-usual goalie and back-to-back for 2-game NHL all-NO HY stacks vs random 2-game NHL stacks at real 250x/500x/1000x (paper)
Written Dec 16 2026 ~1:10 AM PT, before any round-028 outcome is computed. Only a no-outcome coverage check ran first (sig028.py, counts below). Paper only: no fetches, quotes, previews, orders, sells or messages. Blaine's 250x/500x/1000x targets and "who has an off game" are ideas being tested, not rules. A miss is a selection problem.
**This is a re-test on the same exposed data where round 027 found the lead post hoc (backup-goalie games 5.95 vs 6.75 goals). A positive result here is NOT independent confirmation.**

## Data (read-only)
Same NHL HY leg pool and eligible games as round 026/027 (354 games, Oct 21 - Dec 14; legs via round_027/sig027.py). data/lineups.db dfo_lines and data/game_lines.db game_events/game_results, mode=ro. Dec 15 not scored. snapshots.db, master.db, odds_hist.db, pm.db not opened.

## Game flags (sig028.py)
- Team goalie flag: team's latest DFO capture before tip (<=3 days); g1 vs that team's modal g1 over its PRIOR captures (>=3). BK = non-usual, US = usual, UNK otherwise. Capture source: PROJ (beat reporter / projected) or LAST ("Last Game" lineup = previous game's starter). Same-day = capture on the game's ET date.
- Game BK = 1 if either team BK, 0 if both US, else missing. BK_PROJ / BK_LAST = same using only that source's team flags. BK_SD = same-day captures only (closest to round 025's capture rule).
- Game B2B = 1 if either team played the previous day (game_events).
- SEL = 1 if BK=1 or B2B=1; 0 if BK=0 and B2B=0.
- Coverage (no outcomes): BK Oct-Nov 152 flagged / 102 not, Dec 42 / 58. B2B Oct-Nov 53 / 199, Dec 21 / 79. SEL Oct-Nov 172 / 82, Dec 49 / 51. 43 of 50 dates have >= 2 SEL games.

## Definition reconciliation with round 025
Round 025's goalie signal G was a goals-against quality proxy for the projected g1 (lower = quieter), using only the earliest same-day capture (102 games); the backup flag was secondary and not reported. Round 027's flag was leg-derived (opponent's g1 per leg, latest capture within 3 days). This round reports goals by BK (any source), BK_PROJ, BK_LAST, BK_SD, and round 025's G tercile-free Spearman is not rerun (its result stands).

## H1 — actual goals first
Mean actual goals, flagged minus not, date-clustered bootstrap (2,000, seed 2828), for BK, BK_PROJ, BK_LAST, BK_SD, B2B, SEL; each overall and split Oct-Nov vs Dec (Dec 1-14). Also leg-level R (NO wins / sum NO ask) for legs in SEL vs non-SEL games.
Call (SEL, primary): REPLICATES if the overall diff CI < 0 AND the point diff is negative in both periods; FAILS if the overall CI > 0 or the period points disagree in sign; else INCONCLUSIVE.

## H2 — tickets (primary arm SS)
Dates with >= 2 SEL games. Each draw on a date: SS = 2 games drawn from that date's SEL games; NR = 2 games drawn from all eligible games on the same date (same date, same draw index). Secondary arms: BKS = 2 games with BK=1 (dates with >= 2); S1 = 1 SEL game + 1 random other game. Build = round 026 (tier-1-first random order, round-021 post-markup bands 250x [200,320], 500x [400,640], 1000x [800,1280], payout cap 1000, 30 attempts, 200 draws/date), main seed 28.
Primary: SS - NR paired $1 P&L at 250x on draws where both built; SUPPORTED if CI lower > 0, REFUTED if CI upper < 0, else INCONCLUSIVE. Secondary: 500x, 1000x, built-share diff, R_adj (hits / sum 1/payout) per arm, by period, concentration-markup sensitivity (round 025 fit). Seeds 2801-2805: SIGN-STABLE if diff > 0 in >= 4 of 5 and pooled SS R_adj > NR; SIGN-STABLE-NEG if <= 1 of 5 and pooled lower; else UNSTABLE.

## Autopsy (preregistered)
SS and NR misses at 250x/500x: median busts, near-miss share, single-leg killers named with role and game; busting games with actual goals and flags; which flag (if any) would have avoided them.

## Not a promotion
Exposed only, no live ticket change regardless of result. Frozen held-out arms unchanged.
