# Round 016 PREREG — NBA points NO legs vs ask by the market's expected game total
Written 2026-12-15 ~10:22 PM PT, before any outcome was joined to a game total. Paper only.

## Why
Round 015 found that NBA points NO hit rates fall with the REALIZED game total (.898 → .786 by quartile). The usable question is whether the PREGAME total predicts NO hits beyond what Kalshi's prop asks already price in. If NO legs beat the ask in games expected to be low-scoring, builders should prefer those games.

## Data (frozen)
- Pregame game total: ESPN summary pickcenter overUnder (sportsbook line, the first provider listed) for every 2026-27 regular-season game in round_014/box.jsonl. Fetched by fetch_ou.py into ou.json. Games with no line are dropped (count printed).
- A, Kalshi cohort: round_014/rows_2026-12-03_2026-12-13.csv, NBA points NO, ask .80–.97, lead ≤ 4 h, ≥ 5 prior games (648 legs / 48 games, the round 014 cohort). y − ask and y − mid per leg.
- LOW / HIGH: game O/U below / at-or-above the median O/U of all season games with a line (line-only, no outcomes).
- B, season box synthetic NO (round 015 definition: T = smallest multiple of 5 ≥ ppg + 5, ppg ≥ 8, ≥ 5 prior games): descriptive only.
- EXPOSED: A is the round 014/015 nights. B is historical. No held-out data this round.

## Tests (A; game-clustered bootstrap, 4,000 reps, seed 16)
- H1: D = mean(y − ask | LOW) − mean(y − ask | HIGH). SUPPORTED if D > 0 with 95% CI lower bound > 0 AND LOW y − ask CI lower bound > −1pp (LOW must at least roughly break even).
- H1b: OLS slope of (y − ask) on O/U per 10 points (expected negative if the idea holds). Also the slope adjusted for ask band.
- FALSIFIED if the D CI upper bound < 0. Otherwise INCONCLUSIVE.
- Secondary: the same comparison using the team implied total (O/U/2 − spread/2 for the player's team) if the spread is available. Descriptive.

## Descriptive
- B: synthetic NO hit rate by O/U tercile (does the pregame total move NO hits at all, before prices?).
- B: 12-leg and 8-leg same-game vs cross-game BOOST (round 015 method, 2,000 cross stacks, 500 bootstrap reps) split into LOW and HIGH O/U games. Descriptive only, no verdict.
- No ticket change without a held-out test. Forward held-out frozen: Dec 15–21 games, same code.
