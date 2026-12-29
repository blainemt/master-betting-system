FOLLOW-UP — do not start over. Continue from the work already done (board fetch, builder edits, 1114 slip, ALT_LINES.md, commits 517be861 and 849dd33c).

Your first pass did not apply the mid-run amendment. Fix that now.

What is still wrong:
- BLAINE_STANDING_ORDERS.md still says to exclude double-doubles because the app doesn't offer them. That is incorrect.
- ALT_LINES.md did not compare Bam Adebayo, Davion Mitchell, Jabari Walker, and Jaylen Brown on MIA@PHI double-doubles.
- The 1114 slip is 16 NHL assist unders with multipliers unknown, and double-doubles were banned instead of filtered by whether that side is offered.
- You noted selection fields isDisplayed and isScratched, but you did not check those (and any related status/price-missing fields) on the four MIA@PHI players above.

Blaine's 2nd screenshot (MIA@PHI double-doubles in the app):
- Bam Adebayo: Less 0.6x shield / More 1.4x (Less IS offered)
- Davion Mitchell: Less 0.4x / More 1.6x (Less IS offered)
- Jabari Walker: Less HIDDEN ('—') / More 2.5x (Less NOT placeable)
- Jaylen Brown: Less HIDDEN / More 2.2x (Less NOT placeable)
The app hides the Less side when it is too lopsided. The earlier Walker/Brown ~86–91% Less legs were unplaceable for that reason.

Required work:
1) In the already-fetched board JSON (refresh the board if needed), find those four players' double-double markets. Dump the market, both selections, and prices. Identify which field marks a side as hidden/suspended/not offered, and which field (if any) is the app multiplier (0.6x/1.4x/2.5x etc.). If the public API still shows Walker's/Brown's Less as offered, or has no multiplier field, say that clearly — do not invent a mapping.
2) Update the builder and daily/Best20 template: keep double-doubles (and other stats) allowed, but a leg qualifies ONLY if that side is actually offered in the app/API. Apply this offered-side filter to ALL markets. Include alt rungs when exposed and that side is offered. Sacks: still exclude unless the API shows Less offered. NHL goals Less remains excluded. Keep Model cross-check, injuries, caps, pregame only.
3) Rebuild today's 16 from a fresh board for games not yet started (Heat@76ers 2:00 PM PT is still pregame if not started). Rank by honest hit probability. Report each leg's real app multiplier (flag shields <1x) and the slip's true payout if multipliers are available; if not, say so and do not invent them. Save as research/dabble_tracking/slips/2026-11-25_allsport16_mainlines_<HHMM>.{json,md} (new HHMM). Leave the 1114 slip in place; you may mark it superseded if you replace it. The 1100 slip stays superseded for grading.
4) Rewrite the relevant standing-orders bullets: do NOT ban double-doubles as a market type. A leg is allowed only when that side is actually offered (not hidden). Alt rungs of allowed stats are in-pool when exposed and that side is offered.
5) Update research/dabble_tracking/ALT_LINES.md with the four-player comparison, the hidden/offered field, the multiplier field or evidence it is absent, and how the filter works.
6) Update research/dabble_tracking/ops/mainlines_fix_2026-11-25/REPORT.md with the new 16 legs (player, team, stat, line, More/Less, %, game, PT time, multiplier), joint hit estimate, injury notes, 3-4 backups, alt/hidden/multiplier findings, and the new commit hash. Keep it short and in plain words.

GIT CAUTION: other lanes are committing in parallel. Commits 517be861 / 849dd33c may have been displaced from current HEAD by a shared-index race. Do not reset, rebase, or force anything. Use a private index:
  export GIT_INDEX_FILE=/tmp/dabble_mainlines_fix_20261125_followup.index
  git read-tree HEAD
Then stage only your files (never git add -A), commit locally on current HEAD, never push. If standing orders or other files have mixed later-lane edits, stage only your intended section changes.

Do this now.
