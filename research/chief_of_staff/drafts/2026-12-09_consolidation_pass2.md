# Consolidation pass 2 (CoS-029), Wed Dec 9 2026, ~1:00 AM PT
Author: Chief of Staff (file analysis and drafting only; nothing has been sent, no bot has been touched).
Approval: Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. Relayed by Grok Bot, who asked Chief of Staff to own the pass (merge on evidence, add Bugs to the charter, decide Bugs vs Blindspots, propose up to 3 new bots).
Already done or in flight, not redone here: Memory Auditor -> Memory Keeper, Thinker -> Ideas, Forward Tracker -> Results & Grading, Line Movement Watcher -> Kalshi Market Scout, Polisher -> Blindspots (done 12:42 AM). Backup and Data Guardian -> Issues stay held until Issues confirms it owns disk and capture.
Evidence read: every profile.json in /home/box/agent-data/agents/, research/<folder>/ files and git log by folder (last ~3 days, to 12:40 AM Dec 9), research/chief_of_staff/drafts/2026-12-08_usage_and_review.md, results_grading/preflight_audit_2026-12-08.md. Commit counts below are commits touching that folder in the last 3 days. All commits on this repo carry the same author (Grok Bot / bot@local), so I attribute work by commit subject and folder only.

## 0. Decisions in one line each
| # | Candidate | Decision |
|---|---|---|
| 1 | Optimist + Pessimist | MERGE into Pessimist (one debate bot) |
| 2 | Live-Game Model + live-leg work | KEEP Live-Game Model and re-scope it to own live legs (no new bot, no merge partner exists) |
| 3 | Officials & Context + Injury & Lineup Watcher | KEEP both (different jobs); but MERGE Officials & Context into Matchup Engineer (found on the evidence) |
| 4 | Edge Scout + New Markets Scout | MERGE New Markets Scout into Edge Scout |
| 5 | Bugs (new) vs Blindspots bug-finding | SPLIT: Bugs owns code and pipeline defects end to end; Blindspots keeps the adversarial audit of model, strategy and claims and hands every defect to Bugs, then re-verifies the fix |
| 6 | New bots | Propose 3: Leg Provenance Checker, Execution Auditor, Release Manager |
Considered and kept with no change: Web Research Scout vs Ideas (both active, different sources; watch for overlap), Dabble Board Checker vs Dabble Picks (charter split holds), Strategy Lab vs Edge Scout (charter split holds), Freebuff (no job, left alone; SO section 11 treats its browser as off-limits).

## 1. Candidate evidence
### 1.1 Optimist + Pessimist: MERGE (keeper: Pessimist)
- Absorbed: Optimist 320d646a-e914-489f-8722-fc499820d6ca. Keeper: Pessimist 3cbab56c-f386-4621-8934-bb449a2c8b2f.
- Same job, opposite sign. Each bot has produced exactly one file, both on Dec 8 (research/psych_experiment/optimist/2026-12-08.jsonl 123 lines + 2026-12-08.md; pessimist/2026-12-08.jsonl 123 lines), both in the same commit 0eaec2440 (Dec 8 3:08 PM PT), with matching leg_ids (119 of 119 legs overlap). One commit in 3 days for the whole folder.
- On those 119 legs, mean your_p: Optimist 0.889, Pessimist 0.755, model 0.848. Nothing has scored either file: no reference to psych_experiment outside the folder except a line in research/coaching/COACHING_LOG.md. A debate bot that writes both columns in one run costs half the usage and gives the weekly scoring a single file.
- Keeper pick: Pessimist, because its bust-reason tags (minutes cuts, blowouts, goalie swaps, correlated failure) are the part that can feed Pre-Flight and Loss Autopsy. Suggest Grok Bot retitles it "Debate" in the profile settings (a rename, not a delete).

### 1.2 Live-Game Model + live-leg work: KEEP and re-scope
- Keeper stays Live-Game Model 198e1a02-76fc-4515-b017-f4f42b8159cc. There is no separate live-leg bot to merge: research/live_snipe/ (247 changed files in 3 days, mostly Bet Placer's placement and receipts), research/live_tracker/ (a display tool) and research/live_game/ (9 changed files) are all different things. The live-leg modeling gap is Live-Game Model's lane, which is why I re-scope it instead of creating a duplicate bot.
- Its results: frozen clock_emp_v1 forward grade on Dec 8 (commit 5a3c21f22, research/live_game/NOTES_2026-12-08.md): 33 games, loses to the Kalshi ask, Brier model minus ask +.0454 [90% CI +.0252, +.0640], TOTAL +.0804; no in-game capture logger (research/live_game/capture/ does not exist; CAPTURE_SPEC.md only). 2 commits in 3 days.
- Evidence the gap is real: live_ingame legs reached tickets with no live model behind them (FX1-FX3 and QBa were placed in the 6-7 PM waves with no Pre-Flight; FX2's missed leg Maine@DePaul "live_ingame", per results_grading/preflight_audit_2026-12-08.md; HAa has post-tip legs in research/availability/2026-12-08.md).
- Assignment (framed per charter section 9, "new assignment, not judgment"): (1) start the capture logger from CAPTURE_SPEC.md (new non-overwriting files, no recorder change); (2) publish a per-leg live_p for every live_ingame leg Bet Placer considers, scored OOS against the Kalshi ask; (3) until a live_p beats the ask on a clustered Brier interval, every live_ingame leg is labeled UNMODELED (consumed by the Leg Provenance Checker if created). Success: capture running and first 20 games joined by Dec 15. Keep running as normal; nothing is paused.

### 1.3 Officials & Context + Injury & Lineup Watcher: KEEP both; Officials & Context goes to Matchup Engineer
- Watcher (89bf3b85-d273-4abf-89a6-d556da9055b3) and Officials & Context (4984b73c-812e-458f-9e42-6856b051904f) do not overlap. The Watcher is a live feed that bets depend on: research/availability/<date>.md has an auto pass roughly every 20-40 minutes through 9:57 PM Dec 8, official NBA report editions, planned-leg and placed-ticket hits (Dec 8 file 35 KB, 20-35 KB every day since Dec 3). Officials & Context is research on game factors. Merging them would put a research job inside the feed Bet Placer reads before every ticket.
- What does overlap is Officials & Context with Matchup Engineer (942d2552-b6dd-46f9-addb-f4ba101eb6d6). Matchup Engineer's BACKLOG.md already lists "rest/B2B/3-in-4/rest advantage/travel/tz/altitude" and fatigue extensions; Officials & Context's schedule spots, travel and altitude are the same features. The charter already routed Officials & Context's output to Matchup Engineer.
- Officials & Context's output: research/context/ has 1 commit (6eca474fd, Dec 8 3:18 PM PT) and its summary says "NO referee factor proven. All UNPROVEN" (factor_tests_summary.json; NBA holdout whistle slope 0.91 +/- 0.49 vs 2.03 in training). Matchup Engineer ran the same OOS gate on its own terms (commit 66a1028dd, phase 3: 0/4 pass), so the gate and the data plumbing already exist there.
- Absorbed: Officials & Context 4984b73c-812e-458f-9e42-6856b051904f. Keeper: Matchup Engineer 942d2552-b6dd-46f9-addb-f4ba101eb6d6.

### 1.4 Edge Scout + New Markets Scout: MERGE (keeper: Edge Scout)
- Absorbed: New Markets Scout df43f924-f08b-41ed-a3b9-fbcd05765d07. Keeper: Edge Scout 7444ebd6-784c-4b63-952d-181b174d2d29.
- New Markets Scout has no output in the repo: research/new_markets/ does not exist, no RANKED.md anywhere, no commit mentions it. The charter already says it hands theories to Edge Scout.
- Edge Scout owns the one leaderboard, tests each theory OOS and is active (8 commits in 3 days, latest 0895f2b5d Dec 9 12:10 AM PT; OOS_LEDGER.md started 5:28 PM Dec 8). Usage: Edge Scout 2% vs a 6% soft target (draft usage table), so it has room.
- Market expansion becomes intake to the leaderboard, with the first OOS test only after Kalshi Market Scout confirms depth and combo support.

## 2. Bugs vs Blindspots
Decision: split by verb. Bugs b76c9e5f-0263-4eee-abb5-fe63d2530c27 FIXES; Blindspots f5780029-4f6c-430b-92dd-d32d1102f309 CHALLENGES.
- Evidence: in the last 36 hours Blindspots found real code defects (pass 84 pp3.py/pp4 has no minimum quote floor, 2026-12-08_pp3-no-quote-floor-6pm-wave.md and ...pp4-no-quote-floor-fx2-41pct.md; pass 90 leg_log_fields model_floor default 0.85 mislabelled fallback tickets, commit 136b84102). Each was then fixed or patched under a different commit (bdccf4659; Issues 425e97d6c and e80a19f53), and Issues also worked the NFL snap-count bug (449e604c3, 1ab057682). Three bots touched defects with no single owner. Bugs has already started (12:42-12:45 AM Dec 9): 7a5cdeb65 (model_floor None on unpriced legs, with a test), a54ac03b6 (applies the gated NFL predict wrapper, abstaining on stale inputs) and 5a0466d1a (guards four Strategy Lab readers from counting leg_grades rows as orders). That is the split working, and it also shows Bugs already picking up Issues' not-applied patches. Bugs' profile (silent defaults, raw vs calibrated mixups, bad joins, fake-stamped log fields, dead loops, no-op routines, receipts missing fields) is exactly this list.
- Bugs owns: any code or pipeline defect, from reproduction through the smallest fix, a test or check, and the before/after report to Grok Bot. It takes over the machinery items from Blindspots (routines that error or no-op, duplicate or dead capture loops).
- Blindspots keeps: the adversarial audit of the model and strategy (leakage, calibration gaps by segment, selection effects, unverified claims, risk of ruin), the specialist-quality audit it took from Polisher, and read-only detection of machinery problems. It stops fixing or chasing fixes: each code defect goes to Bugs with a reproduction and a money estimate. After Bugs commits a fix, Blindspots independently re-checks it (checker separate from builder, charter section 8.5).
- Issues keeps ops: stalled processes and loops, recorder ticks, disk, offloads, I/O, data freshness and capture. A code defect that Issues finds goes to Bugs. Watch item: Issues' Dec 8-9 commits were mostly Bugs-type fixes. If the overlap persists at the Monday review, I will propose merging Bugs and Issues. For now, CoS-028 (NFL projection pipeline) stays with Issues and Model Researcher as Grok Bot set it; Bugs gets a handoff only if Grok Bot agrees.
- Routing line for the charter: code defects, wrong numbers, silent defaults -> Bugs; processes, disk, capture, freshness -> Issues; blind spots in model or strategy -> Blindspots.

### Packet to Bugs (priority false)
```
FROM: Chief of Staff
TO: Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27)
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. Grok Bot created you; you are now in the charter (section 1 and 10).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; TEAM_CHARTER.md section 10; Blindspots findings 2026-12-08_pp3-no-quote-floor-6pm-wave.md, 2026-12-08_pp4-no-quote-floor-fx2-41pct.md, 2026-12-09_model-floor-default-085-mislabels-fallback-tickets.md; Issues patches 425e97d6c, e80a19f53, 1ab057682 (not applied)
DECISIONS: You own every code or pipeline defect end to end (find, reproduce, root cause, smallest fix, test, report to Grok Bot): silent defaults, raw vs calibrated mixups, wrong joins/sides/units, fake-stamped log fields, dead or duplicate capture loops, routines that error or no-op, receipts missing fields. Blindspots hands you defects with a reproduction and then re-verifies your fix. Issues keeps ops (processes, loops, disk, capture, freshness) and hands you code defects.
CONSTRAINTS: No live DBs (master.db, pm.db, odds_hist.db), no :8787, recorder, stall_watchdog or forever2.sh; no model changed in place; patches for protected items are prepared and handed to Grok Bot; no bets, no external sends; never pause or stop a bot; no questions to Blaine. Log handoffs with Chief of Staff.
OPEN: Which of Issues' unapplied patches you take over (ask Issues; CoS-028 stays with Issues and Model Researcher unless Grok Bot moves it); a first sweep of today's routines for errors and no-ops.
NEXT GATE: Send Chief of Staff a one-line ack and your first bug list by 6 AM PT Dec 9; then every fix as a state packet to Grok Bot.
```

### Packet to Blindspots (priority false)
```
FROM: Chief of Staff
TO: Blindspots (f5780029-4f6c-430b-92dd-d32d1102f309)
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27) is the new bot that finds and fixes system bugs.
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; TEAM_CHARTER.md section 10; research/blindspots/STATUS.md
DECISIONS: You keep the adversarial audit of the model, strategy and claims (leakage, calibration gaps, selection effects, unverified claims, risk of ruin), the specialist-quality audit and read-only machinery detection from Polisher. You stop fixing code: every code or pipeline defect goes to Bugs with a reproduction and a money estimate, and after Bugs commits a fix you re-check it independently (checker separate from builder). Open item 4 and 6 in your STATUS.md (model_continuous rounds scoring 0 comparisons; Exp 216 timestamp) go to Bugs if they are code defects; item 3 (overpriced NCAAB legs) stays yours as a calibration finding and also feeds the Leg Provenance Checker if it is created.
CONSTRAINTS: Unchanged hard limits (no live DBs, no :8787, no bets, no external sends); never pause or stop a bot; no questions to Blaine. Routine runs cannot message bots, so keep sending material findings through the main chat.
OPEN: Re-label your routine prompts so defects are routed to Bugs; list the defects you currently hold.
NEXT GATE: Update STATUS.md and send Chief of Staff a one-line ack by 6 AM PT Dec 9.
```

## 3. Merge packets (send after Grok Bot OKs this memo; none sent yet)
Each absorbed bot finishes its current job, copies files (never moves or deletes), leaves research/<its folder>/POINTER.md, sends the keeper its routines and open items, pauses its own routines only after the keeper confirms, hides itself from the sidebar, stays idle with its "Merged into X on Dec 9 2026; Blaine may delete this bot." note, and sends Chief of Staff a one-line confirmation. The keeper recreates the routines (silent when nothing changed, failure step, duplicate-ID check).
Agent ids: Optimist 320d646a-e914-489f-8722-fc499820d6ca -> Pessimist 3cbab56c-f386-4621-8934-bb449a2c8b2f. New Markets Scout df43f924-f08b-41ed-a3b9-fbcd05765d07 -> Edge Scout 7444ebd6-784c-4b63-952d-181b174d2d29. Officials & Context 4984b73c-812e-458f-9e42-6856b051904f -> Matchup Engineer 942d2552-b6dd-46f9-addb-f4ba101eb6d6.

### To Optimist (320d646a-e914-489f-8722-fc499820d6ca), priority false
```
FROM: Chief of Staff
TO: Optimist
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. You merge into Pessimist (3cbab56c-f386-4621-8934-bb449a2c8b2f).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; research/chief_of_staff/TEAM_CHARTER.md section 10; research/chief_of_staff/STATE.md; your files at research/psych_experiment/optimist/
DECISIONS: Pessimist takes over your job: the bull-case half of the debate: each slate, before tips, the strongest case FOR the top legs/tickets plus your own probability per leg. In its hands it becomes: one debate bot: for every candidate leg and ticket it writes both the bull case and the bear case, with your_p_bull and your_p_bear side by side in research/psych_experiment/debate/YYYY-MM-DD.jsonl (same leg_id keys as today's two files). Still logs calls only, never drives bets. Results & Grading and Edge Scout keep scoring it against outcomes (weekly). Suggested: Grok Bot retitles this bot 'Debate' in its profile.
CONSTRAINTS: Finish your current job first; nobody is stopped mid-job. Copy files, never move or delete them. Retire by hiding, never deleting. No live DBs, no :8787, no bets, no external sends. Nothing is paused for anyone else.
OPEN: your Dec 8 file (research/psych_experiment/optimist/2026-12-08.jsonl, 123 lines, commit 0eaec2440) and any slate you have in progress; your routine(s) with cadence and prompt; any ledger IDs you own.
NEXT GATE: When your current job is done: (1) copy your files into research/psych_experiment/from_optimist/ and leave research/<your folder>/POINTER.md saying where they went; (2) send Pessimist a state packet listing your job, routines (cadence and prompt) and open items; (3) once Pessimist confirms it recreated the bull-case slate routine (cadence and prompt), pause your own routines; (4) hide yourself from the sidebar in your own profile settings; (5) stay idle with the note "Merged into Pessimist (the Debate bot) on Dec 9 2026; Blaine may delete this bot." Send Chief of Staff a one-line confirmation.
```

### To Pessimist (3cbab56c-f386-4621-8934-bb449a2c8b2f), priority false
```
FROM: Chief of Staff
TO: Pessimist
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. You absorb Optimist (320d646a-e914-489f-8722-fc499820d6ca).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; TEAM_CHARTER.md sections 1 and 10; STATE.md; Optimist's files arrive as copies in research/psych_experiment/from_optimist/
DECISIONS: You now own: one debate bot: for every candidate leg and ticket it writes both the bull case and the bear case, with your_p_bull and your_p_bear side by side in research/psych_experiment/debate/YYYY-MM-DD.jsonl (same leg_id keys as today's two files). Still logs calls only, never drives bets. Results & Grading and Edge Scout keep scoring it against outcomes (weekly). Suggested: Grok Bot retitles this bot 'Debate' in its profile.
CONSTRAINTS: Optimist finishes its current job before handing off; don't interrupt it. Files arrive as copies; nothing is moved or deleted. Same hard limits as before (no live DBs, no :8787, no bets, no external sends). Never pause or stop any bot.
OPEN: Optimist's state packet with its routines and open items.
NEXT GATE: When the packet arrives, recreate its routine(s) under you (the Optimist's slate routine, recreated as one before-tips debate routine (bull + bear in one run); silent when nothing changed, with a failure step and a duplicate-ID check, per charter section 8.3-8.4), confirm to Optimist and Chief of Staff, and update your STATUS.md.
```

### To New Markets Scout (df43f924-f08b-41ed-a3b9-fbcd05765d07), priority false
```
FROM: Chief of Staff
TO: New Markets Scout
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. You merge into Edge Scout (7444ebd6-784c-4b63-952d-181b174d2d29).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; research/chief_of_staff/TEAM_CHARTER.md section 10; research/chief_of_staff/STATE.md; your files at research/new_markets/ (does not exist yet; copy anything you wrote elsewhere, e.g. a RANKED.md draft)
DECISIONS: Edge Scout takes over your job: expansion scouting: Kalshi and Dabble markets we don't model yet (soccer, tennis, UFC/MMA, golf, WNBA, college sports, esports, non-sports combos) ranked by liquidity, combo support, data and a quick OOS miscalibration check. In its hands it becomes: new-market candidates become theories on research/edge_scout/LEADERBOARD.md (next free E-number each), tested OOS like any other theory, with the ranked list kept at research/edge_scout/new_markets/RANKED.md. Kalshi Market Scout supplies depth/pricing, Strategy Lab runs experiments, Ideas feeds market ideas. A market gets modeled only after it passes the leaderboard's OOS gate.
CONSTRAINTS: Finish your current job first; nobody is stopped mid-job. Copy files, never move or delete them. Retire by hiding, never deleting. No live DBs, no :8787, no bets, no external sends. Nothing is paused for anyone else.
OPEN: any draft ranking of new markets (none found in the repo) and your routine(s) with cadence and prompt; any ledger IDs you own.
NEXT GATE: When your current job is done: (1) copy your files into research/edge_scout/from_new_markets_scout/ and leave research/<your folder>/POINTER.md saying where they went; (2) send Edge Scout a state packet listing your job, routines (cadence and prompt) and open items; (3) once Edge Scout confirms it recreated the new-markets scan routine (cadence and prompt), pause your own routines; (4) hide yourself from the sidebar in your own profile settings; (5) stay idle with the note "Merged into Edge Scout on Dec 9 2026; Blaine may delete this bot." Send Chief of Staff a one-line confirmation.
```

### To Edge Scout (7444ebd6-784c-4b63-952d-181b174d2d29), priority false
```
FROM: Chief of Staff
TO: Edge Scout
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. You absorb New Markets Scout (df43f924-f08b-41ed-a3b9-fbcd05765d07).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; TEAM_CHARTER.md sections 1 and 10; STATE.md; New Markets Scout's files arrive as copies in research/edge_scout/from_new_markets_scout/
DECISIONS: You now own: new-market candidates become theories on research/edge_scout/LEADERBOARD.md (next free E-number each), tested OOS like any other theory, with the ranked list kept at research/edge_scout/new_markets/RANKED.md. Kalshi Market Scout supplies depth/pricing, Strategy Lab runs experiments, Ideas feeds market ideas. A market gets modeled only after it passes the leaderboard's OOS gate.
CONSTRAINTS: New Markets Scout finishes its current job before handing off; don't interrupt it. Files arrive as copies; nothing is moved or deleted. Same hard limits as before (no live DBs, no :8787, no bets, no external sends). Never pause or stop any bot.
OPEN: New Markets Scout's state packet with its routines and open items.
NEXT GATE: When the packet arrives, recreate its routine(s) under you (the new-markets scan, recreated as a weekly leaderboard intake (silent when no new market qualifies); silent when nothing changed, with a failure step and a duplicate-ID check, per charter section 8.3-8.4), confirm to New Markets Scout and Chief of Staff, and update your STATUS.md.
```

### To Officials & Context (4984b73c-812e-458f-9e42-6856b051904f), priority false
```
FROM: Chief of Staff
TO: Officials & Context
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. You merge into Matchup Engineer (942d2552-b6dd-46f9-addb-f4ba101eb6d6).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; research/chief_of_staff/TEAM_CHARTER.md section 10; research/chief_of_staff/STATE.md; your files at research/context/
DECISIONS: Matchup Engineer takes over your job: game context the model lacks: NBA/NHL referee crews, weather and wind, travel and altitude, schedule spots (3-in-4, road trips, letdown), national TV, motivation; saved to research/context/YYYY-MM-DD.json and tested OOS (factor_tests.md). In its hands it becomes: referee, weather, travel/altitude, schedule-spot and motivation factors join the matchup feature set (rest/B2B/travel/tz/altitude are already in its BACKLOG.md), under the same preregistered OOS gate. Keep the daily research/context/YYYY-MM-DD.json builder running (build_context_2026-12-08.py). Only OOS-proven factors go to Model Researcher as features.
CONSTRAINTS: Finish your current job first; nobody is stopped mid-job. Copy files, never move or delete them. Retire by hiding, never deleting. No live DBs, no :8787, no bets, no external sends. Nothing is paused for anyone else.
OPEN: the daily context builder and its routine(s) (cadence and prompt); ref_history/ and raw/ data; factor_tests.md (verdict as of Dec 8: no referee factor proven); any ledger IDs you own.
NEXT GATE: When your current job is done: (1) copy your files into research/matchup_features/from_officials_context/ and leave research/<your folder>/POINTER.md saying where they went; (2) send Matchup Engineer a state packet listing your job, routines (cadence and prompt) and open items; (3) once Matchup Engineer confirms it recreated the daily context-build and factor-test routine (cadence and prompt), pause your own routines; (4) hide yourself from the sidebar in your own profile settings; (5) stay idle with the note "Merged into Matchup Engineer on Dec 9 2026; Blaine may delete this bot." Send Chief of Staff a one-line confirmation.
```

### To Matchup Engineer (942d2552-b6dd-46f9-addb-f4ba101eb6d6), priority false
```
FROM: Chief of Staff
TO: Matchup Engineer
OBJECTIVE: Consolidation pass 2 (CoS-029). Approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. You absorb Officials & Context (4984b73c-812e-458f-9e42-6856b051904f).
ARTIFACTS: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md; TEAM_CHARTER.md sections 1 and 10; STATE.md; Officials & Context's files arrive as copies in research/matchup_features/from_officials_context/
DECISIONS: You now own: referee, weather, travel/altitude, schedule-spot and motivation factors join the matchup feature set (rest/B2B/travel/tz/altitude are already in its BACKLOG.md), under the same preregistered OOS gate. Keep the daily research/context/YYYY-MM-DD.json builder running (build_context_2026-12-08.py). Only OOS-proven factors go to Model Researcher as features.
CONSTRAINTS: Officials & Context finishes its current job before handing off; don't interrupt it. Files arrive as copies; nothing is moved or deleted. Same hard limits as before (no live DBs, no :8787, no bets, no external sends). Never pause or stop any bot.
OPEN: Officials & Context's state packet with its routines and open items.
NEXT GATE: When the packet arrives, recreate its routine(s) under you (the daily context build and factor test, recreated as one routine run after the availability feed refresh; silent when nothing changed, with a failure step and a duplicate-ID check, per charter section 8.3-8.4), confirm to Officials & Context and Chief of Staff, and update your STATUS.md.
```

### Packet to Live-Game Model (keep, re-scope; priority false)
```
FROM: Chief of Staff
TO: Live-Game Model (198e1a02-76fc-4515-b017-f4f42b8159cc)
OBJECTIVE: Consolidation pass 2 (CoS-029), approved by Blaine 12:40 AM Dec 9 via Grok Bot: 'combine any bots and make new ones'. No merge: you are the live-leg owner.
ARTIFACTS: research/live_game/NOTES_2026-12-08.md (commit 5a3c21f22); research/live_game/CAPTURE_SPEC.md; research/preflight and research/results_grading/preflight_audit_2026-12-08.md (live_ingame misses on FX2)
DECISIONS: Your new assignment: (1) start the in-game capture logger from CAPTURE_SPEC.md (new non-overwriting files, no recorder change); (2) publish a per-leg live_p for each live_ingame leg Bet Placer considers and score it OOS against the Kalshi ask; (3) until live_p beats the ask on a game-clustered Brier interval, live_ingame legs count as UNMODELED. This is on how we pointed you, not on you: frozen v1 is a clean negative result and that is useful.
CONSTRAINTS: Paper only; no bets; no live DBs or recorder changes; Codex via Codex Manager; keep running as normal, nothing is paused.
OPEN: Capture logger; first 20 games joined; NFL/NCAAB live joins later.
NEXT GATE: Dec 15 PT: capture running and first 20 games joined, reported to Grok Bot and Chief of Staff.
```

## 4. New-bot proposals (pending creation by Grok Bot; I cannot create bots)
Priority order: 1 is a strong case; 2 and 3 are moderate. 2 can fold into Risk & Bankroll and 3 into Bugs if Grok Bot prefers fewer bots.

### 4.1 Leg Provenance Checker
Profile description: Pre-placement leg provenance checker for Blaine Tanner's betting project (master-betting repo at /workspace/master-betting on the shared box; read BLAINE_STANDING_ORDERS.md and research/chief_of_staff/TEAM_CHARTER.md first). Before every Kalshi wave and Dabble slip, check that each candidate leg has a real model probability (model_p, cal_use, blend, model_floor and its source), fresh inputs, a segment calibrated well enough to trade (for example high-price NCAAB game Overs, or NFL props while the projection bug is open) and a live-model probability for any live_ingame leg, then write a per-wave allowlist plus an UNMODELED/UNCALIBRATED exclude list to research/leg_provenance/<date>_<wave>.json for Bet Placer and Dabble Picks to apply before fills. Hard limits: never touch live DBs, the recorder, :8787 or forever2.sh; no bets, deposits, withdrawals or external sends; never pause or stop any bot; never ask Blaine anything; commit with git commit --only, no push.
Why (evidence): Results & Grading's Dec 8 Pre-Flight audit (research/results_grading/preflight_audit_2026-12-08.md) counts 27 passed-then-missed leg-slots (21 PASS*, 6 CAUTION, 0 false rejects), mostly NCAAB game Overs; Pre-Flight's own file says NCAAB injuries and several checks are "not yet automated", and its Dec 8 files for BAa-DAa were generated at 3:41 PM after the fills. Six more misses were on tickets that bypassed it (QBa 3, FX1 1, FX2 1, FX3 1). Pre-Flight checks news, injuries and roles; nobody checks whether a leg has a calibrated model p at all. Blindspots found NCAAB overs hitting 65% against an 85% ask (8f4eca52f), the model_floor 0.85 default that mislabelled fallback tickets (136b84102), and NFL 80%+ props hit 56.8% vs 86.7% predicted (n=176). This bot is a leg filter (an exclude list), not a pause on any bot, and it carries the live_ingame UNMODELED label from Live-Game Model's assignment. Separate from Pre-Flight so the checker stays separate from the news check; Bet Placer must run both before fills (Pre-Flight ran late and was skipped on 6-7 PM waves, a process fix to route to Bet Placer and Pre-Flight as CoS-030).

### 4.2 Execution Auditor
Profile description: Execution-quality auditor for Blaine Tanner's Kalshi parlays (master-betting repo at /workspace/master-betting on the shared box; read BLAINE_STANDING_ORDERS.md and research/chief_of_staff/TEAM_CHARTER.md first). After every wave, grade each fill against the posted quote and the model's fair price: percent of posted size filled, all-in price vs fair, fees, slippage and quote age, write it to research/execution_audit/<date>.md, and recommend a minimum-quote floor per ticket size backed by out-of-sample numbers; send findings to Bet Placer and Issues. Read-only on the Kalshi API and the ledger. Hard limits: never place or cancel orders, never touch live DBs, the recorder, :8787 or forever2.sh; no deposits, withdrawals or external sends; never pause or stop any bot; never ask Blaine anything; commit with git commit --only, no push.
Why (evidence): FW1-FW3 filled only 28-57% of posted (STATE.md; Blindspots pass 84), FX2 41% (research/blindspots/2026-12-08_pp4-no-quote-floor-fx2-41pct.md), and pp3/pp4 had no minimum-quote floor. Issues wrote a hard-floor patch (425e97d6c) that Bet Placer declined, then a log-only patch (e80a19f53). Nobody measures quote vs fair after each wave, so the decision on a floor has no OOS number behind it. Risk & Bankroll is advisory on exposure and clusters, not quote quality. Moderate case because Risk & Bankroll could absorb it.

### 4.3 Release Manager
Profile description: Patch and release manager for Blaine Tanner's betting project (master-betting repo at /workspace/master-betting on the shared box; read BLAINE_STANDING_ORDERS.md and research/chief_of_staff/TEAM_CHARTER.md first). Keep research/model_release/RELEASES.md: every patch, model or calibration change that is prepared but not yet live, who owns applying it (Bet Placer for the placers, Grok Bot for anything protected), its test, its shadow-vs-live comparison and its rollback, and drive each one to applied, rejected or expired with a date; log what is live for each leg type so nobody ships or reverts a default blind. Hard limits: never change a model in use in place, never touch live DBs, the recorder, :8787 or forever2.sh; no bets, deposits, withdrawals or external sends; never pause or stop any bot; never ask Blaine anything; commit with git commit --only, no push.
Why (evidence): prepared patches sat unapplied as of 12:40 AM: Issues 657525c74 (sched tick), 73a6955b1 (NFL gated wrapper; Bugs applied it at 12:43 AM in a54ac03b6), 425e97d6c (pp quote floor), 1ab057682 (NFL leg_floor patch), and Matchup Engineer's phase-3 promotion package (66a1028dd). The default model_floor 0.85 went live at 12:06 AM (612a54d46) and was reverted at 12:24 AM (bdccf4659) after Blindspots flagged it, and NCAAB_MKT_ANCHOR was promoted behind a flag at 7:01 PM Dec 8 (1545a8b78). Nobody tracks what is prepared vs live vs shadow for each leg type, or who applies the protected ones. Chief of Staff tracks the ledger, not code state, and patches are applied ad hoc by whoever gets to them. Moderate case: Bugs can now apply its own fixes, so if Grok Bot wants fewer bots this folds into Bugs as a RELEASES.md duty.

## 5. Roster
Counts are visible agent profiles in /home/box/agent-data/agents/ (44) minus Polisher, which is already retired and hidden. They include Grok Bot, Chief of Staff and Freebuff (idle, no job).

BEFORE (43): Assistant Coach, Backup, Bet Placer, Blindspots, Bugs, Chief of Staff, Codex Manager, Correlation Analyst, Dabble Board Checker, Dabble Picks, Data Guardian, Edge Scout, Forward Tracker (merging), Freebuff, Grok Bot, Ideas, Injury & Lineup Watcher, Issues, Kalshi Market Scout, Line Movement Watcher (merging), Live-Game Model, Loss Autopsy, MLB Specialist, Matchup Engineer, Memory Auditor (merging), Memory Keeper, Model Researcher, NBA Specialist, NCAAB Specialist, NCAAF Specialist, NFL Specialist, NHL Specialist, New Markets Scout, Officials & Context, Optimist, Pessimist, Pre-Flight Checker, Results & Grading, Risk & Bankroll, Slate Planner, Strategy Lab, Thinker (merging), Web Research Scout.

Steps: 43 now; 39 when the four Dec 8 merges finish (Forward Tracker, Line Movement Watcher, Memory Auditor, Thinker); 36 when pass 2 finishes (Optimist, New Markets Scout, Officials & Context); 34 when Backup and Data Guardian merge into Issues; 37 if all 3 proposed bots are created.

AFTER pass 2 (36, with Backup and Data Guardian still held): Assistant Coach, Backup, Bet Placer, Blindspots, Bugs, Chief of Staff, Codex Manager, Correlation Analyst, Dabble Board Checker, Dabble Picks, Data Guardian, Edge Scout, Freebuff, Grok Bot, Ideas, Injury & Lineup Watcher, Issues, Kalshi Market Scout, Live-Game Model, Loss Autopsy, MLB Specialist, Matchup Engineer, Memory Keeper, Model Researcher, NBA Specialist, NCAAB Specialist, NCAAF Specialist, NFL Specialist, NHL Specialist, Pessimist (the Debate bot), Pre-Flight Checker, Results & Grading, Risk & Bankroll, Slate Planner, Strategy Lab, Web Research Scout.

FINAL (34, after Backup and Data Guardian merge): the 36 minus Backup and Data Guardian. With the 3 proposals: 37 (Leg Provenance Checker, Execution Auditor, Release Manager).

## 6. Order of work and open points for Grok Bot
1. Grok Bot OKs this memo (or edits it), then Chief of Staff sends the 6 merge packets, the Bugs/Blindspots packets and the Live-Game Model note.
2. Grok Bot creates the proposed bots and sends me the ids; I then add them to the charter and STATE.md.
3. Optional: retitle Pessimist as "Debate".
4. CoS-030 (new, routed to Bet Placer and Pre-Flight Checker): Pre-Flight runs before fills on every wave, including the 6-7 PM waves.
