# Nov 14 Dabble 16 replacement (2:00 PM PT) — BUILD ONLY, Blaine places

Blaine reported that many of the original 16 NHL "Less 0.5 goals" legs do not have a Less option in the US Dabble app. This rebuild re-pulled the public board at 2:00 PM PT and built a replacement slip.

Pipeline: dabble_board fetch (board.json) + fetch_kalshi.py + ESPN injuries + build_replace.py (availability, assists pool, NHL participation) + corrected role-player selection written to sel16.json / final.json.

Output: `research/dabble_tracking/slips/2026-11-14_delivered16_rebuild_1400.{json,md}`. Does not overwrite the 11:12 AM `2026-11-14_delivered16` snapshot.

Key findings:
- Sam Rinzel (WPG@CHI, 12:30 PM PT) is gone — game already in progress.
- Brent Burns no longer has a goals market on the public board (shots 1.5 only).
- The other 14 original legs still show two-sided Less 0.5 goals on the public API, with the same isDisplayed / isDfsAllowed flags as points and shots. The feed can show Less when the app does not, so those rows were treated as unavailable for the replacement.
- The only 4 PM PT-and-later market that clears 75%+ two-sided no-vig without goals is NHL assists Less 0.5 (51 rows). Points Less tops out at 71–73%; Shots Less at 71%; NBA role-player legs at ~67%.
- Replacement is 16 assists Less 0.5 legs, role players preferred, injury and participation gates applied. Inferred 0.5x shields. Joint ~2.1% at Dabble no-vig (~1.7% after the 1pt Dabble-only haircut). No Kalshi NHL assists series today.
