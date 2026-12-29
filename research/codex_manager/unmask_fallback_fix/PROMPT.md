# URGENT job: saturated model_p must STOP the day-fallback loop (no fallback to yesterday) — paper-only, local commit

Read BLAINE_STANDING_ORDERS.md, then research/blindspots/2026-12-02_unmask-none-falls-back-to-yesterday.md (commit aef834466), research/codex_manager/modelp_unmask/REPORT.md (80c0080bc). Tonight's NBA slate tips this evening, so finish within about 60-90 minutes.

Rules: no bets, no live DB writes, no recursive grep/find over data/ or *.db*. Do NOT edit scripts/place_combo.py or the live scanner/placers (if one is truly a placement path list it in REPORT.md). Do not edit supervisor.sh/forever2.sh. Do not restart the :8787 app. The NBA injury scheduler daemon runs predict_daily.py as a subprocess; keep carry-forward tests (642140814) and prior serve-cap/unmask tests passing. `git add` new files; commit only your files with `git commit --only`; no push.

Problem: 80c0080bc made models/v2/runtime.probabilities() return None when a side is saturated (<=0.05 or >=0.95). Callers loop over days and treat None as 'no forecast today, try yesterday': top_lists.model_prob (~lines 266-267: for day in (date, date-1)), models/capture_probabilities.py:39 and models/capture_alias.py:80 (for day in _dates(event)[1:]). A player listed Out today (pmf [1.0], saturated) therefore gets yesterday's probability and passes the Out guard. Jordan Clarkson player_points 0.5 is served at 0.934 off Dec 1; Josh Hart and Yanic Konan Niederhauser leak too; 50/50 grid lines for them, plus 40 other saturated grid lines.

Fix:
1. runtime.probabilities returns a distinct result for saturated (a dict with saturated=True and the raw values, or a clearly-named sentinel object); do NOT return plain None for saturated. Keep None only for 'no forecast exists'. Update every caller of runtime.probabilities (find them with scoped rg over models/ scripts/ research/ top-level py files, not data/).
2. top_lists.model_prob, capture_probabilities, capture_alias: on a saturated result for the first day that has a forecast, STOP the day loop and serve prob=None with an explicit skip reason ('player listed Out' when pmf[0]>=.999 or injury gate blocks, else 'saturated model_p'). No fallback to an earlier day after a today forecast exists. Run the Out check on today's file first. Fallback to an earlier day is allowed only when today's file has no forecast for that player/event at all.
3. Bring app_picks.model_over (own inline pmf path, 'if k<=0 then 1.0', no unmask) onto the same rule, so the app and pick lists agree on the same line.
4. Tests (tests/test_unmask_no_fallback.py), using the real data/predictions/nba_2026-12-02.json (read-only) if present: top_lists.model_prob for Jordan Clarkson player_points 0.5 returns prob=None with the Out skip, not 0.934; same test for capture_probabilities and capture_alias; Josh Hart too; a non-saturated player still gets a normal prob; a player with no today forecast still falls back. app_picks.model_over matches the list on a sample of lines.
5. Re-run the 50-line grid from the blindspots reproduction and report before/after counts (leaks should be 0). Also run the wider related tests and report pass/fail counts.
6. REPORT.md with files touched, before/after, and any placement-side callers for Bet Placer.

End with one line: FALLBACK_DONE <commit> <tests passed> and exit.
