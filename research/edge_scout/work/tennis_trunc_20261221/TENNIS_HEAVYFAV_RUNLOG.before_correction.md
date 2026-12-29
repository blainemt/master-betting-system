# Tennis heavy-favourite forward test: run log (paper only)

**Owner:** Edge Scout. **Prereg:** research/edge_scout/new_markets/TENNIS_HEAVYFAV_PREREG.md (frozen Dec 9 2026 5:15 AM PT, commit ea1c17de6).
**Logger:** research/edge_scout/new_markets/tennis_heavyfav_logger.py (`capture`, `grade`, `report`). Routine `tennis-heavy-favourite-forward-test-logger` runs 5 AM and 5 PM PT daily to Jan 15 2027.
**Looks:** interim at 150 scored legs (futility only), final at 300 scored legs. Append one dated line per run; never edit earlier lines.

## Runs
- Dec 9 2026 ~5:20 AM PT, manual capture verify run, 0 legs appended (snapshots must be after the 5:15 AM freeze).
- Dec 9 2026 5:03 PM PT, routine run: captured 11, total qualifying 11, scored 7, errors: none.
- Dec 10 2026 5:05 AM PT, routine run: captured 25, total qualifying 29, scored 14, errors: none.
- Dec 10 2026 5:05 PM PT, routine run: captured 2, total qualifying 31, scored 28, errors: none.
- Dec 11 2026 4:58 AM PT, routine run: captured 3, total qualifying 34, scored 31, errors: none.
- Dec 11 2026 5:07 PM PT, routine run: captured 0, total qualifying 34, scored 34, errors: none.
- Dec 12 2026 5:01 AM PT, routine run: captured 0, total qualifying 34, scored 34, errors: none.
- Dec 12 2026 5:06 PM PT, routine run: captured 11, total qualifying 45, scored 34, errors: none.
- Dec 13 2026 5:05 AM PT, routine run: captured 14, total qualifying 59, scored 56, errors: none.
- Dec 13 2026 5:07 PM PT, routine run: captured 16, total qualifying 75, scored 66, errors: none.
- Dec 14 2026 5:07 AM PT, routine run: captured 3 (uncommitted until the Dec 15 catch-up).
- Dec 15 2026 ~9:45 PM PT, catch-up by hand after missed runs (Dec 14 5 PM, Dec 15 5 AM, Dec 15 5 PM; helpers stopped for lack of usage): captured 72, total logged 157, qualifying 149, scored 131, errors: none. 0 duplicate events, 0 pre-freeze snapshots, 0 unreadable lines; legs and settled files only appended. Report: n=131, hit 0.9618, mean cost 0.9447, mean(hit-cost) +0.0171, one-sided 95% [-0.0126, +0.0415]. NO LOOK (n<150). BUG-046 had isolated truncated line 86 earlier (85 kept).
- Dec 16 2026 5:05 AM PT, routine run (done by hand; saved script had been turned off): captured 17, total qualifying 166, scored 144, errors: none. 0 duplicate events, 0 pre-freeze snapshots.
- Dec 16 2026 5:05 AM PT, routine run: captured 0, total qualifying 166, scored 144, errors: none.
- Dec 16 2026 5:02 PM PT, routine run: captured 13, total qualifying 179, scored 163, errors: none.
- INTERIM LOOK at Dec 16 2026 5:02 PM PT: n=163, hit 0.9693, mean cost 0.9455, mean(hit-cost) +0.0238, one-sided 95% lower -0.0008, upper +0.0436 -> CONTINUE (futility rule not met). By tier: ATP Challenger: n=20 mean=-0.0930; ITF men: n=55 mean=+0.0182; ITF women: n=88 mean=+0.0539
- Dec 17 2026 5:05 AM PT, routine run: captured 21, total qualifying 196, scored 178, errors: none.
- Dec 17 2026 5:06 PM PT, routine run: captured 4, total qualifying 200, scored 198, errors: none.
- Dec 18 2026 4:58 AM PT, routine run: captured 11, total qualifying 211, scored 203, errors: none.
- Dec 18 2026 4:58 PM PT, routine run: captured 0, total qualifying 211, scored 210, errors: none.
- Dec 19 2026 5:00 AM PT, routine run: captured 0, total qualifying 211, scored 210, errors: none.
- Dec 19 2026 5:00 PM PT, routine run: captured 5, total qualifying 216, scored 210, errors: none.
- Dec 20 2026 5:09 AM PT, routine run: captured 2, total qualifying 218, scored 214, errors: grade failed after 4 tries: json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 72 (char 71); unreadable lines legs=0 settled=1.
- Dec 20 2026 4:59 PM PT, routine run: captured 0, total qualifying 218, scored 214, errors: grade failed after 4 tries: json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 72 (char 71); unreadable lines legs=0 settled=1.
- Dec 21 2026 5:02 AM PT, routine run: captured 0, total qualifying 218, scored 214, errors: grade failed after 4 tries: json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 72 (char - Dec 21 2026 5:02 PM PT, routine run: captured 1, total qualifying 219, scored 214, errors: grade failed after 4 tries: json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 72 (char 71); unreadable lines legs=0 settled=1.
