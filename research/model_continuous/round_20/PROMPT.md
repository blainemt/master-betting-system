You are working in /workspace/master-betting (Blaine's betting model repo). This is model_continuous round 20. Work from this folder: research/model_continuous/round_20/.

FIRST read and obey:
- BLAINE_STANDING_ORDERS.md (including §12 Do-not-touch, §13 Continuous research, and the section "Thinking & answer standard for ALL bots" from commit 5778f067e)
- research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md
- research/model_continuous/IDEA_QUEUE.md
- Prior round reports (if any):
- research/model_continuous/round_16/REPORT.md VERDICT_SUMMARY: BLOCKED; 0 real-Kalshi OOS comparisons across 0 games and 0 dates, 0 operational certificates in the checked release, and 0 models or policies promoted; confidence: high.
- research/model_continuous/round_17/REPORT.md VERDICT_SUMMARY: BLOCKED; 0 real-Kalshi OOS comparisons across 0 games and 0 dates, 0 operational certificates in the checked release, and 0 models or policies promoted; confidence: high.
- research/model_continuous/round_18/REPORT.md VERDICT_SUMMARY: DONE; 381 exposed real-Kalshi comparisons across 51 games and 4 dates, 0 independently verified held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
- research/model_continuous/round_19/REPORT.md VERDICT_SUMMARY: BLOCKED; 30,364 exposed paper comparisons across 25,330 NBA and 5,034 NHL legs, 381 exposed NHL ticket-associated comparisons, 0 independently verified held-out OOS comparisons, and 0 models or policies promoted; confidence: high.

Then pick the top unfinished item in IDEA_QUEUE.md (P1 before P2 before P3 before P4 before P5, then scout hypotheses only after those). Mark it IN PROGRESS in the queue when you start, and DONE/BLOCKED with a one-line note and this round folder when you finish. If this round folder already has partial work (PREREG, logs, scripts), finish that work first.

research/gameline_backfill_2026-11-28/REPORT.md now exists. Read it before any overlapping game-line work, and only continue leftovers it explicitly leaves open.

HARD RULES:
- Paper only. Place NO bets, orders, RFQs, or any spending.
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

Write research/model_continuous/round_20/PREREG.md before testing and research/model_continuous/round_20/REPORT.md after. REPORT.md should be plain English: what you tried, exact OOS counts vs real Kalshi prices, whether anything was promoted, and what to do next. Lead with the strongest counterargument to your own result, be blunt, and verify every number in the report. The verdict must state an explicit confidence level (high / moderate / low / unknown). The final line of REPORT.md MUST be:
VERDICT_SUMMARY: <one sentence with exact numbers; confidence: high|moderate|low|unknown>
Then commit your files with git commit --only.
