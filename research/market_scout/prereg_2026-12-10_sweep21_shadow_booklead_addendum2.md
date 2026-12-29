# Prereg addendum 2: shadow book-lead OOS (Dec 15-21). Written 2026-12-10 ~04:00 PT, before any OOS night

Parent: research/line_movement/shadow_logger/PREREG.md and prereg_2026-12-09_sweep21_shadow_booklead_addendum.md. Thresholds, trade rule and fee formula are unchanged: THR 1.5pt devigged ML move, entry at book move +60s at Kalshi ask, exit at anchor +15m at bid, spread <= 6c, Kalshi fee ceil(0.07 p(1-p)) per side.

Why: IS yield is 1 team-linked event over 2 full nights (about 0.5 per night) against about 4.3 per night needed for n >= 30 OOS. See shadow_book_lead/IS_night2_2026-12-10.md.

Changes fixed now, for OOS only:
1. Kalshi capture start. Request to the logger owner (Line Movement Watcher): once a news window opens for a game, start Kalshi 60s quotes for that game's tickers at window start, not only from T-3h. Owner's call on how; the running logger is not touched by Market Scout.
2. Linked markets. Primary stays the moneyline (game) ticker. Added secondary family, scored separately and never pooled into the primary: the main Kalshi spread strike and main total strike closest to 50c at window open, with the matching book spread/total devigged at the same points. Same 1.5pt prob move threshold.
3. Gating. If change 1 is not live by Dec 15 00:00 PT, OOS still runs. If primary n < 30 on Dec 21 the result is reported as "no verdict, underpowered" with the point estimate and CI. It is not a pass or fail, and no tuning follows from it.
4. Decision rule (unchanged in spirit): edge counts only if the mean net per contract after both-side fees is > 0 and the 95% game-block bootstrap lower bound is > 0 on the primary family.

Analyzer v3 (secondary family) must be committed before Dec 15 00:00 PT. Any later change to it voids the secondary result.
