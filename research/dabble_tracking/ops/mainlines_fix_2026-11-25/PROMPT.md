You are working in /workspace/master-betting (Blaine's betting model repo). This is a one-shot task, not a forever2/lane round.

HARD RULES:
- Commit locally only, never push.
- Place NO real bets, orders, RFQs or tickets. Do not change data/real_bets or data/real_kalshi_combos.jsonl (read them only).
- Never delete data. Never print credentials/keys.
- NEVER TOUCH: the recorder, stall_watchdog, the :8787 app, Codex forever2.sh or its watchdog, the mass_search daemon (research/mass_search/daemon.sh and its pid), any *.box-store-snap-* file, or Firecrawl run_loop.sh.
- Open big DBs read-only. Keep jobs light (nice -n 10 ionice -c3 if scanning). Other Codex lanes are running in parallel.
- git add only your own files (never git add -A). Use a private GIT_INDEX_FILE so you do not clobber other lanes' index:
    export GIT_INDEX_FILE=/tmp/dabble_mainlines_fix_20261125.index
- Stage only files you created or edited for this task. Do not stage unrelated dirty files.

MISSION:
Blaine says the Dabble app doesn't really offer the niche Less legs today's Daily best Dabble 16 used (NBA double-double Less, NFL sacks Less). Fix the builder and rebuild today's slip from main full-game markets only.

ALSO — new info from Blaine's screenshot: Dabble app now shows ALT LINES per market. Example Joe Burrow passing yards:
- 224.5 (Less 2.2x, no More)
- 249.5 (Less 1.8x)
- 274.5 (Less 1.5x / More 0.6x shield)
- 299.5 main (Less/More, normal)
- 324.5 (Less 0.6x shield / More 1.5x)
- 349.5 (More 1.8x)
- 374.5 (More 2.2x)
Multipliers shown per side scale the slip payout (shield = reduced <1x). Check whether the public Dabble API board exposes these alt rungs and per-selection multipliers (look for multiple markets/lines per player-stat, or a multiplier/boost field). If yes, include alt rungs in the pool for the allowed main stats, rank by honest hit probability, and report each leg's app multiplier so the slip's true payout can be computed. Save findings to research/dabble_tracking/ALT_LINES.md. Include what you found in REPORT.md too.

WORK:
1) Fix the builder at research/dabble_tracking/builders/2026-11-25_allsport16/write.py and whatever the daily-best-20-picks routine's builder template is, so the pool is ONLY these main full-game markets:
   - NBA: points, rebounds, assists, assists_points_rebounds, assists_points, assists_rebounds, points_rebounds, three-made
   - NHL: shots, points, assists (NHL goals Less still excluded)
   - NFL/CFB: receiving-yards, rushing-yards, receptions, passing-yards, rushing-yards_receiving-yards, passing-yards_rushing-yards
   EXCLUDE: double-double, triple-double, sacks, tackles, anytime/any TD Less, longest-*, kicking, fouls, attempts, ft, steals, blocks, turnovers, saves, powerplay-points, hits.
   Keep existing rules (Model cross-check, injuries, caps, pregame only).
   If the API exposes alt rungs for the allowed main stats, include those alt rungs in the pool (not just the main line). Rank by honest hit probability. Record each selected leg's app multiplier (and whether it is a shield <1x). If the API does not expose alts or multipliers, say so clearly, build from the main lines only, and still write ALT_LINES.md with the evidence (sample fields, counts of unique lines per player-stat, any multiplier/boost keys found or absent).

2) Rebuild today's slip from a fresh Dabble board for games not yet started (Heat@76ers 2:00 PM PT may still be pregame — include it if still pregame at build time; drop any game that has already started). Save as:
   research/dabble_tracking/slips/2026-11-25_allsport16_mainlines_<HHMM>.{json,md}
   Use Pacific time for HHMM.

3) Mark the earlier 1100 slip superseded in its JSON (keep the file for grading as cohort 'superseded'):
   research/dabble_tracking/slips/2026-11-25_allsport16_best_1100.json
   Do not delete it. Just add a superseded flag/cohort so grading still can use it.

4) Record the allowed-market list in BLAINE_STANDING_ORDERS.md (fold it into the right section; do not rewrite the whole file). Mention that niche markets like double-double, sacks, tackles, anytime TD, longest-*, kicking, etc. are excluded because the Dabble app doesn't really offer them, and that alt rungs of allowed main stats are in-pool when the board exposes them.

5) Write a short REPORT.md at:
   research/dabble_tracking/ops/mainlines_fix_2026-11-25/REPORT.md
   It must include:
   - the new 16 legs (player, team, stat, line, More/Less, honest %, game and PT time, and app multiplier if known)
   - joint hit estimate
   - injury notes
   - 3-4 backups
   - whether alt rungs/multipliers were available on the API board, with a one-paragraph summary
   - the commit hash
   Keep it short and in plain words.

6) Commit locally with the private GIT_INDEX_FILE above. Stage only your own files. Never push. Put the commit hash in REPORT.md.

Do the work now. Start by inspecting the current builder, the daily-best-20-picks template if you can find it, today's 1100 slip, and a fresh Dabble board fetch.


======= AMENDMENT (queued to running session) =======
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
