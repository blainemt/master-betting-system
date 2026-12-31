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
- CORRECTION NOTE (Dec 21 2026 ~5:30 PM PT, Edge Scout catch-up): the line above is damaged. The Dec 21 5:02 AM PT entry is cut off at "(char", and the Dec 21 5:02 PM PT entry was written onto the same line. The Dec 21 5:02 AM entry most likely ended " 71); unreadable lines legs=0 settled=1.", the same as the Dec 20 and Dec 21 5:02 PM entries, but that ending is not recoverable byte-for-byte. The working tree matched HEAD (both committed in d912c6ba4). Earlier lines were left unchanged; the complete Dec 21 5:02 PM entry is repeated below.
- Dec 21 2026 5:02 PM PT, routine run (repeated from the concatenated line above): captured 1, total qualifying 219, scored 214, errors: grade failed after 4 tries: json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 72 (char 71); unreadable lines legs=0 settled=1.
- Dec 21 2026 ~5:28 PM PT, catch-up by hand: tennis_heavyfav_settled.jsonl line 216 was a truncated 100-byte fragment. It was moved unchanged to research/edge_scout/work/tennis_trunc_20261221/tennis_heavyfav_settled.jsonl.truncated_tail_line216.bin, and the 215 complete lines were kept byte-identical. Grade then appended 3 legs. Total qualifying 219, scored 217, 1 scalar excluded, 1 unsettled (KXITFWMATCH-26DEC21BARNUL, starts Dec 21 11:00 PM PT). 0 duplicate events, 0 pre-freeze snapshots, 0 unreadable lines. Report: n=217, hit 0.9677, mean cost 0.9453, mean(hit-cost) +0.0225, one-sided 95% lower +0.0024, upper +0.0413. No final look (final is at 300 scored); the interim look was already recorded Dec 16. Descriptive by tier: ITF men n=79 mean +0.0289; ITF women n=115 mean +0.0370; ATP Challenger n=23 mean -0.0719.
- Dec 22 2026 5:02 AM PT, routine run: captured 8, total qualifying 226, scored 224, errors: none.
- Dec 22 2026 5:06 PM PT, routine run: captured 2, total qualifying 228, scored 225, errors: none.
- Dec 23 2026 5:03 AM PT, routine run: captured 25, total qualifying 252, scored 242, errors: none.
- Dec 23 2026 4:59 PM PT, routine run: captured 0, total qualifying 252, scored 243, errors: none.
- Dec 24 2026 4:58 AM PT, routine run: captured 3, total qualifying 255, scored 249, errors: none.
- Dec 24 2026 5:01 PM PT, routine run: captured 0, total qualifying 255, scored 254, errors: none.
- Dec 25 2026 5:00 AM PT, routine run: captured 1, total qualifying 256, scored 255, errors: none.
- Dec 25 2026 5:05 PM PT, routine run: captured 0, total qualifying 256, scored 255, errors: none.
- Dec 26 2026 4:59 AM PT, routine run: captured 0, total qualifying 256, scored 255, errors: none.
- Dec 26 2026 5:04 PM PT, routine run: captured 0, total qualifying 256, scored 255, errors: none.
- Dec 27 2026 5:02 AM PT, routine run: captured 1, total qualifying 257, scored 256, errors: none.
- Dec 27 2026 5:03 PM PT, routine run: captured 1, total qualifying 258, scored 256, errors: none.
- Dec 28 2026 5:07 AM PT, routine run: captured 2, total qualifying 260, scored 259, errors: none.
- Dec 28 2026 4:59 PM PT, routine run: captured 0, total qualifying 260, scored 259, errors: none.
- Dec 29 2026 5:01 AM PT, routine run: captured 6, total qualifying 266, scored 262, errors: none.
- Dec 29 2026 5:04 PM PT, routine run: captured 4, total qualifying 270, scored 265, errors: none.
- Dec 30 2026 5:01 AM PT, routine run: captured 17, total qualifying 287, scored 278, errors: none.
- Dec 30 2026 5:06 PM PT, routine run: captured 1, total qualifying 288, scored 284, errors: none.
