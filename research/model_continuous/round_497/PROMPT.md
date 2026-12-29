You are working in /workspace/master-betting (Blaine's betting model repo). This is model_continuous round 497. Work from this folder: research/model_continuous/round_497/.

FIRST read and obey:
- BLAINE_STANDING_ORDERS.md (including §12 Do-not-touch, §13 Continuous research, and the section "Thinking & answer standard for ALL bots" from commit 5778f067e)
- research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md
- research/model_continuous/IDEA_QUEUE.md
- Prior round reports (if any):
- research/model_continuous/round_493/REPORT.md VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 0 newly scored exposed real-Kalshi comparisons, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
- research/model_continuous/round_494/REPORT.md VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 605 newly scored exposed real-Kalshi comparisons, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
- research/model_continuous/round_495/REPORT.md VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 0 newly scored exposed real-Kalshi comparisons, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games (last audit: 0 snapshots), 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
- research/model_continuous/round_496/REPORT.md VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 862 newly scored exposed real-Kalshi comparisons in the primary 9:00–10:30 PM ET bucket (4,783 eligible near-tip sides in 203 games overall; Brier cal_p−ask +0.001040 [−0.002052, +0.005566], log-loss +0.007704 [−0.012951, +0.042754], both crossing zero), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games (last audit: 0 snapshots), 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high

Then pick work from IDEA_QUEUE.md in this order:
1. If a ## CURRENT item is OPEN, do that item. It outranks P1–P5.
2. Otherwise pick the top P1–P5 item that is not BLOCKED.
3. Skip every BLOCKED item. Standing orders "Coaching lessons" (commit 6f7d0d08e): if an item came back BLOCKED twice for the same reason, leave it BLOCKED. Do not re-audit it, do not write another feasibility or readiness study, and do not preregister a prospective capture you cannot score this round.
4. P1 is locked BLOCKED until its named unblock condition in the queue is met. Never pick P1.
5. After that, OPEN scout hypotheses that can be scored on already-settled real Kalshi legs this round. Those scores are exposed diagnostics, not held-out OOS.

Grok Bot coaching Nov 29 12:25 AM PT: do not call exposed diagnostics out of sample. A recorded model p vs Kalshi ask vs settlement on a game that had already been seen, or that started before the rule was frozen, is an exposed real-Kalshi comparison. Count it as exposed_n, never as held-out OOS. held-out OOS > 0 only for legs that meet research/model_continuous/holdout_2026-11-29/PREREG.md (game start after T0, p and ask timed before start and at or after T0, settlement after T0, rule unchanged). If CURRENT is the Nov 29 holdout and no qualifying game has settled, the holdout check itself is WAITING with held-out OOS = 0. Do not score earlier dates. Do not mark BLOCKED. Do not invent held-out OOS. Grok Bot 7:31 PM PT Nov 29: do not end the round as an empty WAITING no-op and do not let the holdout be the only work. After the holdout check, in the same round, do the next CURRENT work already on IDEA_QUEUE.md: (1) printed Model % reliability vs hits on already-settled held-out sides, if not already written this date under research/model_continuous/reliability_2026-11-29/; (2) the frozen paper test in research/model_continuous/live_clock_2026-11-29/PREREG.md (clock-aware live p). Those two are part of the assigned work, not a "different item" to skip. Do not pick Scout hypotheses or other new-factor preregisters ahead of those two. Paper only. No production promote, no bets, no RFQs. Do not open Nov 29 live ticket settlements to fit or to choose a rule.

Mark the chosen item IN PROGRESS in the queue when you start, and DONE/BLOCKED with a one-line note and this round folder when you finish. If this round folder already has partial work (PREREG, logs, scripts), finish that work first. Exception: if this round's PROMPT was written before the CURRENT item existed and you already started a P1 re-audit, finish that audit quickly, then still do not reopen P1.

research/gameline_backfill_2026-11-28/REPORT.md now exists. Read it before any overlapping game-line work, and only continue leftovers it explicitly leaves open.

HARD RULES:
- Paper only. Place NO bets, orders, RFQs, or any spending.
- Round 450's CBB p+ask capture stays sealed until about December 14 2026 (at least 14 Pacific dates from the freeze). Do not score, unseal, or open its outcomes before then. An earlier request to score it after December 3 finals is retracted.
- Commit locally only with `git commit --only <your paths>`. Never `git add -A`. Never `git push`. If .git/index.lock exists, wait 20s and retry.
- Never touch: the recorder, stall_watchdog, the :8787 app, Codex forever2.sh or its watchdog, the mass_search daemon (research/mass_search/daemon.sh and its PID), Firecrawl run_loop.sh, or `*.box-store-snap-*` files.
- Never touch live daemons or live databases except through those tools' own scripts. Open live DBs read-only (`file:...?mode=ro`, uri=True) unless a documented registry/promotion script must write, and then use only that script.
- Do not loosen promotion or certification gates. Recertify the honest-selected registry only via its own scripts and unchanged gates (see queue P1).
- Do not revert engine/alt_ladder.py's treatment of model p >= 0.95 as missing (commit dbe84858f).
- Genuinely new factors only; no re-slicing basic columns already in the model.
- Other Codex jobs are already running on this 8-core/16 GB box. Keep this to one focus, nice I/O, small extracts, <1.5 GB RSS, max 2 workers. Don't run any single command more than ~2.5 hours (the round itself is capped at ~3 hours).
- Firecrawl: bot cap 85k of the 100k plan; keep 15,000 credits reserved for Blaine (research/firecrawl_sources/CREDIT_FLOOR). Check the live balance before any Firecrawl use and stop if remaining would go <= 15,000. Log usage.
- Never invent numbers. Preregister before looking at outcomes. Test strictly out of sample against real Kalshi prices. Promote only OOS winners through the normal promotion paths; otherwise leave production alone and say so. Roll back anything that gets worse.
- Obey BLAINE_STANDING_ORDERS.md section "Thinking & answer standard for ALL bots" (commit 5778f067e): verify every number; never fabricate; write blunt conclusions; lead with counterarguments; include an explicit confidence level (high / moderate / low / unknown) in each REPORT.md verdict.
- Append any new idea leads to the end of research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md (append only) and, if they should be tested later, to the Scout hypotheses section of IDEA_QUEUE.md.

Write research/model_continuous/round_497/PREREG.md before testing and research/model_continuous/round_497/REPORT.md after. REPORT.md should be plain English: what you tried, exact OOS counts vs real Kalshi prices, whether anything was promoted, and what to do next. Lead with the strongest counterargument to your own result, be blunt, and verify every number in the report. The verdict must state an explicit confidence level (high / moderate / low / unknown). The final line of REPORT.md MUST be:
VERDICT_SUMMARY: <one sentence with exact numbers; confidence: high|moderate|low|unknown>
Then commit your files with git commit --only.
