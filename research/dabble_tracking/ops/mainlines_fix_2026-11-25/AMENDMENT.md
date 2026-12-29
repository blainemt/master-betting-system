CORRECTION — apply immediately, do not start the task over. Keep any board fetch and code inspection already done.

Blaine's 2nd screenshot shows Dabble DOES offer double-double Less in the app, but only for some players. MIA@PHI examples:
- Bam Adebayo: Less 0.6x shield / More 1.4x (Less IS offered)
- Davion Mitchell: Less 0.4x / More 1.6x (Less IS offered)
- Jabari Walker: Less HIDDEN ('—') / More 2.5x (Less NOT placeable)
- Jaylen Brown: Less HIDDEN / More 2.2x (Less NOT placeable)

The app hides the Less side when it's too lopsided. Today's earlier ~86–91% Walker/Brown double-double Less legs were unplaceable for that reason, not because the market type is missing.

UPDATED RULES (this overrides the earlier "EXCLUDE double-double" instruction):
- Keep double-doubles (and other stats) allowed. A leg qualifies ONLY if that side is actually offered in the app (not hidden, not shown as '—', not suspended).
- Compare these four players' double-double selections in the board JSON. Find which API field marks a side as hidden/suspended/not offered, and which field gives the app multiplier (1.4x / 0.6x / 2.5x etc.).
- Apply that offered-side filter to ALL markets, not just double-doubles.
- Include alt rungs when the board exposes them, still only if that side is offered.
- Rank by honest hit probability. Report each leg's real app multiplier (note shields <1x) and the slip's true payout (product of the 16 multipliers, or however Dabble combines them — say which).
- Sacks: still exclude unless the API shows Less offered on that player.
- Keep existing rules: Model cross-check, injuries, caps, pregame only. NHL goals Less remains excluded.
- Core main markets stay in the pool: NBA points, rebounds, assists, assists_points_rebounds, assists_points, assists_rebounds, points_rebounds, three-made, plus double-doubles when that side is offered; NHL shots, points, assists; NFL/CFB receiving-yards, rushing-yards, receptions, passing-yards, rushing-yards_receiving-yards, passing-yards_rushing-yards. Other previously excluded niches (triple-double, tackles, anytime/any TD, longest-*, kicking, fouls, attempts, ft, steals, blocks, turnovers, saves, powerplay-points, hits) may be used only if that exact side is offered in the API; otherwise skip them.
- Record this in BLAINE_STANDING_ORDERS.md: do NOT say double-doubles are banned because the app doesn't offer them. Say a leg is allowed only when that side is actually offered (not hidden), and note the Walker/Brown-style hidden Less case.
- Save field findings, the four-player comparison, and multiplier mapping in research/dabble_tracking/ALT_LINES.md, and summarize in REPORT.md.
- Still rebuild today's 16 from a fresh board for games not yet started, save slips/2026-11-25_allsport16_mainlines_<HHMM>.{json,md}, mark the 1100 slip superseded (keep it, cohort 'superseded'), commit locally with GIT_INDEX_FILE=/tmp/dabble_mainlines_fix_20261125.index, stage only your files, never push.
