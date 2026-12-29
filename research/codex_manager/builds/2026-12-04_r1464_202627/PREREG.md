# Preregistration — frozen R1464 candidate on 2026-27 DK closes

2026-12-04, registered before scoring. Paper only. No bets, no live DB writes, no promotion.

## Sample and candidate (frozen)

Score the **frozen R1464 candidate** exactly as specified in `research/codex_buckwild_2026-11-17/round_1464/PREREG.md` and implemented in that round's `score.py`: date-batched 1500-initial Elo, 65-point home edge, K=20, 25% off-season mean reversion, walk-forward standardized L2 logistic regression (C=1, 500-game warmup), features = Elo diff, trailing 10-game unadjusted form (R1462), rest, back-to-back, travel miles and missing flags, neutral flag, plus R1464's opponent-adjusted trailing-20 margin (divisor 28, five zero pseudo-games, opponent pregame Elo, signed home-court 65/28). Coefficients are refit only on dates strictly earlier than each game. **No new features.**

The 2024-26 historical sample used in R1462-R1464 is closed. This look uses the unexposed 2026-27 regular-season games in `data/game_lines.db` (read-only) that have a DraftKings moneyline and a decided result. De-vig and close-row selection follow `research/blindspots/2026-12-04_nba-dk-close-benchmark.py` (prefer `notes.espn_field=="close"`, then latest `fetched_at`; American-odds implied, normalize the two sides). Blindspots' market benchmark on this sample: n=310, de-vigged DK LL 0.59929, Brier 0.20728. Ties are dropped.

Historical team-games through 2026-10-20 come from `data/nba_factors/team_games.pkl` (read-only). 2026-27 games from Oct 21 onward are built from `game_events` + `game_results` (read-only), with rest/travel/cities from the same rules as `models/nba_situ` (`geo.miles`, season-opening rest/travel NaN, `rest_days = gap_days - 1`, venue city from the ESPN scoreboard cache falling back to the team's home city). Elo and form walk through the historical archive, revert 25% toward 1500 at the 2025→2026 season change, then continue through 2026-27 in date order, including the Oct 20 openers already in the pickle.

## Comparisons (declared before scoring)

Primary tests, Holm over **two** comparisons, game-clustered bootstrap, 10,000 replicates, seed 202627:

1. Candidate minus Elo log loss.
2. Candidate minus de-vigged DK-close log loss.

Report Brier for candidate, Elo, and DK close as descriptive. Also report the slice where |candidate − DK close| ≥ 0.05 and the candidate's hit rate there. Pass / promotion bar (paper only, no live change): candidate minus DK log loss < 0 with the game-clustered 95% CI excluding 0, after Holm. Even if it passes, this is not a production promotion.

After this look the NBA game-winner family (`nba|game_winner|elo_form_rest_travel_oppadj`) is **CLOSED**. No further historical windows or feature variants.

Sample id: `NBA-R1464-2026-27-DK-CLOSE-HOME-WIN`.
