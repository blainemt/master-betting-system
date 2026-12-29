# Shadow logger v2 + analyzer v3 (Kalshi Market Scout, Dec 10 2026 ~4:10 AM PT)

Implements prereg_2026-12-10_sweep21_shadow_booklead_addendum2.md changes 1 and 2 before any OOS night (OOS = Dec 15-21 PT).

## Change 1: logger (research/line_movement/shadow_logger/shadow_logger.py), live since Dec 10 4:00 AM PT, PID 4089768
- Once a news window links to a game, all tracked tickers of that game are polled every ~60 s from then to tip+60 s, not only from T-3h. Window start is usually 15 min before detection, so a memory-only 30-min look-back of game/line tickers (sports with games inside T-3h or an open window, tips within 6 h) is dumped from window start when the link is made. Props have no look-back; they start live at link time.
- Linkage = analyzer v2 rule (tip in [anchor-1h, anchor+6h]; nickname/title team in window tokens; no-token windows link every game of the sport in that range).
- Base T-3h capture unchanged: mocked A/B (old vs new, no window) gave identical kalshi rows. Mocked runs: team-linked window -> only that game extended (a game 9 h out was correctly not linked), buffer rows dumped, props live from next tick; no-token window -> all games in range; low-disk (<1 GB) -> extension paused, base capture continued.
- Load: look-back adds at most 5-7 Kalshi GETs/min on the Dec 8-10 slates (base peak 14/min); 0.25 s pacing kept, far under Kalshi's public read limit. Disk worst case about 30-46 MB/night (every game extended from T-6h); 17 GB free at handover.
- Handover: the logger holds an exclusive flock, so two copies cannot run at once. Restart was done while it was idle (last Kalshi poll Dec 9 9:00 PM PT; next capture starts about 7:55 AM PT for the 11 AM NCAAB tip), so no quotes were missed: old PID 3498849 stopped cleanly 4:00:16 AM PT, new PID 4089768 started 4:00:17 AM PT and ran discover at 4:00:32 AM PT. state.json (news baselines) carried over.
- Remaining leak (not changed, out of scope): news sources are only polled for a sport once one of its games is inside T-3h05m or a window is open, so NBA news before about 12:55 PM PT on a 4 PM slate still opens no window.

## Change 2: analyzer v3 (research/market_scout/shadow_book_lead/analyze_book_lead_v3.py)
- PRIMARY section is the v2 code unchanged; on IS data its output matches v2 line for line.
- SECONDARY family (spread + total), reported separately and never pooled: for each linked game and window, the Kalshi main spread strike and main total strike (KX*SPREAD, KX*TOTAL, not TEAMTOTAL) whose YES mid is closest to 50c at window open (first quote in [start, start+5m], else last in [start-5m, start)); book devig at the same points (spread: team at -L vs opponent at +L; total: over/under at L); same 1.5 pt first-move rule, entry book move+60 s at ask, exit at bid at min(anchor+15m, tip), skip spread > 6c, fee both sides; dedupe (game, family, anchor); game-block bootstrap. Spread-only and total-only lines are exploratory breakdowns.
- IS check (Dec 8-9): secondary n=1 (spread, -$0.04/contract). Biggest skip is no_open_quote (20), which is the late-capture problem change 1 fixes.
- Any change to v3 after this commit voids the secondary result (addendum 2).
