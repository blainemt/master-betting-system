# Round 039 PREREG — why same-player pairs lose at 250x but win at 50x/100x/500x (split by ask level and role); what made Nov 9 and Dec 12 heavy pair-cashing nights and whether a pregame signal predicts them; freeze 3-game 500x pairs-first (paper)
Written Dec 16 2026 ~2:14 AM PT, before any round-039 build, split or signal-vs-outcome comparison. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored. Exposed data only (Oct 21 – Dec 14). Weak results are selection problems to solve, not evidence that big parlays don't work.

## Data (read-only)
Leg pool and game flags via round_029/sig029.py (which loads round_028/sig028.py; game_lines.db and lineups.db read-only, results strictly before each game date for signals); SMOOTH+KINK markup refit on round_033/fills_sides.csv.

## Part B — pairs by ask level and role
Pair = one player-game with both a PTS NO leg and an AST NO leg in the pool. LO pair: both NO asks <= .90. HI pair: any leg > .90.
B-leg (descriptive with CIs): co-cash lift R_pair / (R_PTS × R_AST) and pair return R_pair = Σ both-cash / Σ (ask_P × ask_A), date-clustered bootstrap 2,000 (seed 3931), for LO vs HI and by role (TOP, D_PP, F_PP2, other).
B-ticket (primary): builds as round 038 (SMOOTH+KINK band and pay, 200 draws/date, dates with >= 3 games, 30 attempts, main seed 39, seeds 3901–3905). Arms:
- BASE: tier-1-first.
- PAIR: all pairs first (round 036–038).
- PAIRLO: pairs first only for LO pairs; everything else tier-1-first.
- PAIRHI: pairs first only for HI pairs; everything else tier-1-first.
- PAIRNT (secondary): pairs first only for players whose role is not TOP.
Shapes: 2-game 250x [200, 320] and 3-game 500x [400, 640].
Primary (6): at each shape, PAIRLO − BASE, PAIRHI − BASE, PAIRLO − PAIRHI; paired $1 P&L, both built, date-clustered 2,000 (seed 3939). EMPTY if < 500 matched tickets or < 3 hit dates across both arms; else SUPPORTED / REFUTED / INCONCLUSIVE by CI. Seeds SIGN-STABLE >= 4/5. Leave-one-date-out min/max, flips, top-date share.
Secondary: PAIR − BASE and PAIRNT − BASE at both shapes.

## Part C — heavy pair-cashing nights
Game-level pair-cash ratio PR_g = Σ both-cash / Σ (ask_P × ask_A) over the game's pairs; date-level PR_d likewise.
- Descriptive: Nov 9 and Dec 12 slates — games, goals, teams, PR, vs other dates; rank of each date by PR_d and by mean goals.
- Primary signal test: Spearman ρ between game-level BX (round-029 recent-5 GF/GA scoring proxy, pregame) and PR_g, over games with BX and >= 3 pairs; date-clustered bootstrap 2,000 (seed 3941). SIGNAL if CI excludes 0 (expect ρ < 0: lower expected scoring → more pairs cash). Also PR in the bottom-BX third vs the rest, ratio with CI.
- Secondary: same for MM (goalie-mismatch), SEL (non-usual goalie or back-to-back), and date-level slate mean BX vs PR_d (43 dates, ρ with CI).
- Outcome check (not pregame): ρ between game goals and PR_g, to confirm heavy-cash nights are low-scoring.

## Freeze
FREEZE_R038_PAIR_500.md (this commit) freezes 3-game 500x pairs-first for held-out slates (Dec 16 or later), before any round-039 result. Not scored here.

## Not a promotion
Exposed only. No live ticket change regardless of result.
