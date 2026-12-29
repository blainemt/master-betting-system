# Addendum to research/line_movement/shadow_logger/PREREG.md — book-lead linkage fixes (sweep 21)
Written Dec 9 2026 ~8:00 AM PT by Kalshi Market Scout (new owner of the shadow logger), BEFORE any OOS night (OOS = Dec 15-21) exists. Only IS night 1 (Dec 8, partial) has been looked at.

Thresholds, trade rule, fee, split and pass bar are UNCHANGED (1.5 pt move, entry book move + 60 s at the ask, exit at bid at anchor + 15 min or tip if earlier, skip spread > 6c, OOS mean net > 0 with game-block CI excluding 0 and n_OOS >= 30).

Code fixes adopted (implementation errors in the v1 stub, not tuning):
1. One Kalshi ticker per game per window. v1 counted both team tickers of a game, so every event was counted twice as mirror trades.
2. Team linkage by Kalshi ticker code -> team nickname table (NBA 30, NHL 32), not by Kalshi title city. v1 missed DraftKings abbreviations ("COL Avalanche", "SA Spurs") and Kalshi titles like "New York R".
3. Exclude book rows whose team name has a parenthetical tag (FanDuel's "(HORROR)"-style NBA rows, which are not real NBA games) and Pinnacle specials such as "Home Goals (10 Games)".
4. Duplicate windows for the same game at the same anchor second count once.
5. PRIMARY = team-linked windows only. Windows with no team token are reported separately as exploratory (v1 let them link to every game on the slate).
6. Exit at min(anchor + 15 min, tip), as the PREREG text says (v1 ignored the tip cap).

Script: research/market_scout/shadow_book_lead/analyze_book_lead_v2.py (read-only, mode=ro).
