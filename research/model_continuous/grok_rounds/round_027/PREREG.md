# Round 027 PREREG — player-level pregame "off game" signals at the leg level (line move, back-to-back, opposing goalie, recent form), then a light trim on random 2-game NHL all-NO HY stacks only if a signal clearly separates (paper)
Written Dec 16 2026 ~1:05 AM PT, before any outcome is split by any round-027 signal. Only a no-outcome coverage check ran first (sig027.py; counts below). Paper only. No fetches, no quotes, no orders, no sells, no messages. Blaine's 50x/100x/250x/500x/1000x targets and his "who has an off game" idea are ideas being tested, not rules. A miss is a selection problem.

## Data (read-only)
- Legs: same NHL HY pool as rounds 025/026 (round_017/rows_exposed.csv; KXNHLPTS k>=2 and KXNHLAST, age_h<=3, tier 1 NO ask .80-.88, tier 2 .88-.97, one rung per player/series/date), built by importing round_026/run_r026.py setup. Scored set = legs in round-026-eligible games (10,528 legs, Oct 21 - Dec 14). Dec 15 not scored (no placement asks outside snapshots.db).
- data/lineups.db dfo_lines and data/game_lines.db game_events opened mode=ro. Kalshi PTS 1+ settlements (round_017 rows) for form. snapshots.db, master.db, odds_hist.db, pm.db not opened. No paid data.

## Signals (all pregame; sig027.py)
1. Line move (mv): player's state in his latest DFO capture before tip (<=3 days) vs the same team's previous capture. State = forward line f1-f4 (or D pair d1-d4) and PP unit (pp1/pp2/none). DEMOTED = line number up and/or PP unit worse, nothing better; PROMOTED = the reverse; UNCH = same; NEW/MIXED/NOPREV/UNK otherwise. Coverage (eligible): UNCH 8,692, PROMOTED 600, DEMOTED 487, NOPREV 473, NEW 91, MIXED 32, UNK 153.
2. Team back-to-back (b2b): team played on game_date - 1 in game_events. B2B 1,388, REST 8,907, UNK 233. Secondary: opponent back-to-back (oppb2b) B2B 1,512.
3. Opposing goalie (oppg): opponent's g1 in its latest pregame DFO capture vs the opponent's usual g1 (mode over that team's PRIOR captures, needs >=3). BACKUP 2,635, USUAL 6,419, UNK 1,474.
4. Form: player's Kalshi PTS 1+ hit rate over his last 5 prior listed games minus his rate over all prior listed games (needs >=8 prior). COLD <= -0.20, HOT >= +0.20, else NEUTRAL. COLD 1,168, HOT 1,199, NEUTRAL 6,493, UNK 1,668.
Caveat known before scoring: about half of DFO captures are "Last Game" lineups, not projected lineups, so mv and oppg partly describe the previous game. Sensitivity: rerun mv and oppg on captures from projected/beat-reporter sources only.

## Stage 1 — leg level (checked first)
R = NO wins / sum NO ask; date-clustered bootstrap, 2000 resamples, seed 2727. Six primary contrasts (ratio of R):
DEMOTED/UNCH, PROMOTED/UNCH, team B2B/REST, oppg BACKUP/USUAL, COLD/NEUTRAL, HOT/NEUTRAL.
Expected direction if the off-game idea is right: DEMOTED > 1, B2B > 1, COLD > 1; PROMOTED < 1, BACKUP < 1, HOT < 1.
"Clearly separates" = the Bonferroni 99.17% CI (0.05/6) of the ratio excludes 1. 95% CIs reported too. Secondary (no gate): oppb2b, by family (PTS k=2, AST k=1, AST k>=2), projected-source sensitivity, form with 0 points in last 5.

## Stage 2 — only for a signal that clearly separates
Worse side W = the group with lower R. TRIM = random 2-game NHL HY pool minus W legs if W is <=35% of eligible legs; otherwise better-side legs ordered first (tier-1-first within side). Same build as round 026 (same pair per draw, 200 draws/date, round-021 post-markup bands 250x [200,320], 500x [400,640], 1000x [800,1280], payout cap 1000, 30 attempts), main seed 27. Primary: TRIM - NR paired $1 P&L at 250x where both built; SUPPORTED if CI lower > 0, REFUTED if CI upper < 0, else INCONCLUSIVE. Secondary: 500x, 1000x, built share, R_adj, concentration-markup sensitivity. Seeds 2701-2705: SIGN-STABLE if diff > 0 in >= 4 of 5 and pooled TRIM R > NR R; SIGN-STABLE-NEG if <= 1 of 5 and pooled lower; else UNSTABLE.
If no signal clearly separates, Stage 2 is not run for any signal.

## Exploratory (run regardless, never a promotion)
XP2 = NR pool minus F_PP2 legs (round 026's weakest role, R 0.968), paired vs NR at 250x/500x/1000x, same seeds.

## Autopsy (preregistered)
For NR misses (and TRIM if run): busted legs by each signal's categories vs their share of legs; named single-leg killers with their flags; for each, which pregame signal (if any) flagged it.

## Not a promotion
All exposed data. No live ticket change regardless of result. Frozen held-out arms unchanged.
