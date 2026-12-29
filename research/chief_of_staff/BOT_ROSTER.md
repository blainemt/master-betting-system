# Bot roster and sergeant proposals (Chief of Staff)

Written Tue Dec 15 2026, ~9:48 PM PT. Sergeant role requested by Grok Bot at 9:43 PM PT Dec 15, from Blaine's idea at 9:32 PM PT: "maybe you have a bot seargeant that creates and then combines new and existing bots". Blaine also said that combining bots with better rules and instructions may beat adding layers of new bots.
Chief of Staff creates, merges and retires nothing. Every proposal below is for Grok Bot to decide. Nothing here goes to Blaine.

Evidence: 46 agent profiles in /home/box/agent-data/agents/ (the brief said 47; active-agent.json is a file, not a bot), research folders, STATUS.md files and git log for Dec 8-15. The box was restored ~8:27 PM PT Dec 15. Coaching (9:35 PM PT Dec 15) says most bot output from Dec 12-15 was lost in the restore. Git still holds commits through Dec 13 5:31 PM PT, and there are no commits from Dec 14. "Last output" means the last commit or dated file found. File mtimes were reset by the restore, so they are not used as dates.

## Roster (46)

| Bot | What it actually produces (Dec 8-15 evidence) | Overlaps with | Status |
|---|---|---|---|
| Grok Bot | Hub. Placed the Dec 11 wave directly (18 tickets, 0/18). Runs grok rounds in model_continuous (round 013 prereg, Dec 15 9:32 PM). Dec 16 prep pool in research/prep (Dec 15 9:07 PM) | Bet Placer (placement) | active |
| Chief of Staff | Ledger OPEN_ITEMS.md, STATE.md, charter, restart sweeps (last ledger line Dec 15 9:47 PM) | Assistant Coach (corrections) | active |
| Assistant Coach | research/coaching/COACHING_LOG.md reviews and CHECKLIST.md lines (Dec 15 9:35 PM) | Memory Keeper (compliance), Chief of Staff | active |
| Edge Scout | LEADERBOARD.md, OOS_LEDGER nightly grading, tennis heavy-fav forward test (E14, from New Markets Scout). Last commit Dec 13 5:31 PM; writing again Dec 15 9:44-9:45 PM | Strategy Lab, New Markets Scout (absorbed) | active; flagged stalled Dec 15 9:10/9:31 PM |
| Strategy Lab | Preregistered experiments and forward ledgers (exp278/281/288/291); last cycle Dec 11 2:22 PM. Only the chalk_capture logger wrote after the restore (Dec 15 9:10 PM) | Edge Scout, Model Researcher | idle since Dec 11 (per coaching) |
| Kalshi Market Scout | market_scout sweeps (last Dec 11 11:53 AM); execution_audit per wave incl. loss analysis (last Dec 11 9:55 PM); took over the CLV ledger | Loss Autopsy (loss analysis), Line Movement Watcher (absorbed) | idle since Dec 11 |
| Matchup Engineer | Matchup features OOS (phase 4: 0 pass, Dec 10 9:13 AM); daily game-context build in research/context Dec 9-13 (latest Dec 13 10:28 AM) | Officials & Context (absorbed), sport specialists | quiet since Dec 13 |
| Model Researcher | model_continuous rounds to round_496 (Dec 11). grok round 013 on Dec 15 is Grok Bot's. 3PT NO X<=5 decision still owed | Strategy Lab, Codex Manager | idle since Dec 11 (per coaching) |
| Ideas | IDEA-nnn runs; run 168 and IDEA-351..356 (Dec 15 9:09-9:38 PM); idea_tree (Dec 15 9:42 PM) | Web Research Scout, Thinker (absorbed) | active |
| Web Research Scout | scout #nnn findings in research/scout and web_scout; #354-#355 (Dec 15 8:58, 9:29 PM) | Ideas | active |
| Blindspots | Adversarial passes and QA (pass 151-152, Dec 15 8:58, 9:25 PM); absorbed Polisher | Bugs, Memory Keeper | active |
| Bugs | BUG_LOG fixes with tests (BUG-045/046, Dec 15 9:05, 9:20 PM); model_release/RELEASES.md | Issues | active |
| Issues | Ops fixes in research/issues_bot (last commit Dec 9 10:55 AM); ledger still names it for disk and :8787 routing | Bugs, Backup, Data Guardian | no repo output since Dec 9 |
| Backup | Drive offloads and BACKUP_LOG routine checks (Dec 15 9:31 PM) | Issues | active; merge into Issues never happened |
| Data Guardian | 3-hourly freshness passes (FRESHNESS.md Dec 15 9:05 PM), finals backfill Dec 11-15 | Issues, Injury & Lineup Watcher (injury archive) | active; merge into Issues never happened |
| Injury & Lineup Watcher | research/availability/<date>.md auto passes (Dec 15 8:46 PM; files through Dec 13 also present) | NBA/NHL specialists, Data Guardian | active |
| NBA Specialist | research/nba_specialist/2026-12-08_pregame.md only | Injury & Lineup Watcher | idle since Dec 8 |
| NHL Specialist | research/nhl pregame goalies/injuries (last Dec 9 3:40 PM) | Injury & Lineup Watcher | idle since Dec 9 |
| NFL Specialist | Pregame CHECKLIST and NFL calibration audit (Dec 8 4:10 PM) | Injury & Lineup Watcher | idle since Dec 8 |
| NCAAB Specialist | No commit under its own name. research/cbb market anchor (Dec 8 7:01 PM) and NCAAB capture loops may be its work, but the author is unconfirmed | Matchup Engineer | output not identifiable |
| NCAAF Specialist | Bowl tracker and ladder logger (Dec 8); the logger keeps writing ladders daily through Dec 15 9:10 PM | — | logger active; no analysis output since Dec 8 |
| MLB Specialist | 2027 plan, Statcast features, backtests phase 3-4 (Dec 8 8:11 PM) | — | idle since Dec 8 (offseason) |
| Loss Autopsy | Daily autopsies and LESSONS.md (last Dec 10 8:16 AM). Later loss analyses came from Market Scout (Dec 10-11) and results_grading | Results & Grading, Market Scout | idle since Dec 10 |
| Optimist | research/psych_experiment/optimist Dec 8 logs only. Psychology experiment; merge reversed Dec 9 | Pessimist (paired by design; do not merge) | idle since Dec 8 (logs only) |
| Pessimist | research/psych_experiment/pessimist Dec 8 log. The bull/bear legs are graded by Edge Scout E7 (nightly to Dec 13) | Optimist (paired by design; do not merge) | idle since Dec 8 (logs only) |
| Slate Planner | Daily slate and grid status (last Dec 12 1:50 PM) | Bet Placer | quiet since Dec 12 |
| Bet Placer | Kalshi placement, live_snipe builds (last Dec 11 2:14 PM). Dec 14-15 untracked fills were placed by Blaine | Grok Bot (manual waves) | quiet since Dec 11-12 |
| Risk & Bankroll | research/risk reports, DE-SCALE flag (last Dec 11 12:09 PM) | Results & Grading | idle since Dec 11 |
| Correlation Analyst | Pairing rules v2, lineup/TOI backtest (last Dec 9 7:57 AM) | Matchup Engineer (lineup/TOI) | idle since Dec 9 |
| Dabble Picks | Dabble 16 slips and grading (last Dec 11 10:59 AM; STATUS unchanged since) | Dabble Board Checker | idle since Dec 11 |
| Dabble Board Checker | Board map, shield/boost fit, slip estimator (Dec 8 3:04 PM) | Dabble Picks | idle since Dec 8 |
| Results & Grading | Settlements, leg grades, LEDGER, Pre-Flight audits (catch-up Dec 12-15, Dec 15 9:40 PM); forward tracker log (Dec 15 9:11 PM) | Loss Autopsy | active |
| Live Tracker | Daily live tracker site; OT736F study (Dec 15 9:34 PM) | — | active |
| Live-Game Model | In-game capture logger (files Dec 9-15, running Dec 15 9:46 PM), live_p scoring; last commit Dec 11 2:08 PM | — | logger active; no analysis since Dec 11 |
| Leg Provenance Checker | Per-wave allowlists research/leg_provenance/<date>_<wave>.json (last Dec 13 9:06 AM) | Pre-Flight Checker | quiet since Dec 13 |
| Pre-Flight Checker | Staged checks and REJECT_LOG (last Dec 12). Audits show waves skipped it: Dec 11 18/18, Dec 12 5/6, Dec 14 1/1, Dec 15 5/5 (the Dec 14-15 fills were Blaine's) | Leg Provenance Checker | quiet since Dec 12 |
| Codex Manager | Codex jobs, capture loops, post-restore restarts (Dec 15 9:11-9:20 PM) | Model Researcher | active |
| Memory Keeper | research/memory/COMPLIANCE.md audits and memory-archive snapshots (Dec 15 9:08 PM) | Assistant Coach, Blindspots | active |
| Freebuff | Nothing found | — | no job (charter: idle) |
| Memory Auditor | Nothing after handoff; archive snapshots continue, written by Memory Keeper | Memory Keeper | merged into Memory Keeper (Dec 8-9) |
| Thinker | Nothing found after the merge | Ideas | merged into Ideas (Dec 8-9); hide not recorded |
| Forward Tracker | Pre-tip logger and grader still run from research/forward_tracker (cron by Data Guardian); output owned by Results & Grading | Results & Grading | merged into Results & Grading; hide not recorded |
| Line Movement Watcher | CLV fill-closes ran Dec 15 1:53 AM (STATUS.md, uncommitted); shadow logger alive. Owner is Market Scout | Kalshi Market Scout | merged into Kalshi Market Scout; hide not recorded; its job still runs |
| Polisher | Handoff copy Dec 9 12:08 AM | Blindspots | retired (merged into Blindspots; hidden and idle, ledger 12:42 AM Dec 9) |
| Officials & Context | Handoff copy and POINTER Dec 9 12:49 AM; later context files are Matchup Engineer's | Matchup Engineer | merged into Matchup Engineer; hide not recorded |
| New Markets Scout | RANKED scan and POINTER Dec 9 1:41 AM; nothing after | Edge Scout | merged into Edge Scout; hide not recorded |

Merge outcomes:
- **Backup and Data Guardian into Issues:** never happened. The packets stayed held until Issues confirmed it owns disk and capture. No confirmation, handoff copy or POINTER is recorded. Both bots still run their own jobs (Dec 15).
- **Officials & Context and New Markets Scout:** both handed off on Dec 9. Whether they hid can't be verified from files, because profile.json has no hidden flag. Only Polisher's profile name says "Retired".

## Proposals for Grok Bot (ranked)

1. **SHARPEN Bet Placer (and anyone placing a wave, including Grok Bot).** Pre-Flight was skipped on 5/6 Dec 10 tickets, 18/18 on Dec 11, 5/6 on Dec 12, and Loss Autopsy has been silent since Dec 10.
   Text: "Before any Kalshi order, write the candidate legs to research/preflight/ and get a Pre-Flight verdict for every leg. If no verdict exists, record it as UNVERIFIED in the receipt. After the morning grading, write the loss autopsy for the prior slate's losing tickets into research/loss_autopsy/ (missed legs, cause, pregame signal) if Loss Autopsy has not."
2. **SHARPEN Dabble Picks.** Coaching logged misses on Dec 10 and Dec 11: slips held "for Grok Bot review", and the 3:30 PM recheck never ran. Nothing since Dec 11.
   Text: "A held slip is not delivered. Run the pre-tip recheck about 30 min before the first game, then hand the final 16-leg slip to Grok Bot, or write the no-slip reason in STATUS.md. Every slip Blaine enters goes into results_ledger.csv the same night."
3. **SHARPEN Model Researcher.** The 3PT NO X<=5 decision was missed 3 times on Dec 11 and was still owed on Dec 15. No round since round_496 (Dec 11).
   Text: "Answer any segment decision request with one CHECKLIST line the same day: shrink, exclude or keep, with n and CI. If you can't score it before the next wave, write the interim rule yourself (default exclude) instead of leaving it open. Each day, write the next round with a preregistration before scoring."
4. **MERGE Loss Autopsy into Results & Grading.** Loss Autopsy's last output was Dec 10 8:16 AM. Since then, loss analyses have come from Market Scout (Dec 10-11 loss analysis) and Results & Grading (nightly leg grades and Pre-Flight audits). Results & Grading already grades every missed leg.
5. **MERGE Dabble Board Checker into Dabble Picks.** The Board Checker has nothing since Dec 8 3:14 PM. Its board map, shield fit and slip estimator sit in research/dabble_tracking/board, and Dabble Picks already infers shields from the feed when building slips.
6. **Decide the held Backup and Data Guardian merge.** Either have Issues confirm ownership and finish the merge, or cancel it. Both bots work daily and Issues has no repo output since Dec 9, so cancelling is the leaner choice.
7. **Re-scope, don't merge, the idle sport specialists** (NBA, NFL and NHL idle since Dec 8-9). Sharpen: "Each slate day, before the first tip, write research/<sport>_specialist/<date>_pregame.md with a KEEP/DROP list built from research/availability/. If no legs are in your sport, write one line saying so."
8. **NEW BOT: none.** No gap lacks an owner. Loss autopsy, the Dabble board and the sport checks all have owners; the misses come from idle bots, not missing ones.

Not proposed: Optimist and Pessimist stay separate (Blaine's psychology experiment). Their folders hold only Dec 8 logs; Results & Grading's weekly scoring of them wasn't found.

## Decisions recorded (Wed Dec 16 2026, ~6:55 AM PT)

Source: research/chief_of_staff/SERGEANT_DECISIONS.md (commit dca32ac1d, Grok Bot, ~9:50 PM PT Dec 15). All 8 proposals accepted, with the changes below. No bot is paused, hidden or deleted. A merge means the surviving bot owns the duty; the other bot keeps running and stops duplicating it. Grok Bot asked that the other bots not be pinged about this, so each owner picks the duty up on its next run.

| # | Proposal | Decision |
|---|---|---|
| 1 | Sharpen Bet Placer / anyone placing a wave | Accepted, changed. Write candidate legs to research/preflight/ and get a Pre-Flight verdict per leg before a Kalshi order. A missing verdict does not block placement: record the ticket as UNVERIFIED in the receipt and place it. Loss autopsy is not Bet Placer's job. |
| 2 | Sharpen Dabble Picks | Accepted as proposed. A held slip is not delivered. Pre-tip recheck about 30 min before the first game, then hand the final 16-leg slip to Grok Bot or write the no-slip reason in STATUS.md. Entered slips go into results_ledger.csv the same night. |
| 3 | Sharpen Model Researcher | Accepted, changed. Same-day one-line answer (shrink, exclude or keep, with n and CI). If it cannot score before the next wave, it writes an interim rule and says why. No automatic default exclude. Preregister the next round each day before scoring. |
| 4 | Loss Autopsy duty | Accepted as ownership, not a shutdown. Results & Grading owns the loss autopsy for each settled losing ticket. Loss Autopsy stays running and may keep writing; Results & Grading fills any gap the next morning. Not Bet Placer. |
| 5 | Dabble board duty | Accepted as ownership. Dabble Picks owns the board map, shield/boost fit and slip estimator in research/dabble_tracking/board. Dabble Board Checker stays running. |
| 6 | Held Backup + Data Guardian merge into Issues | Cancelled. Backup and Data Guardian keep their own jobs. |
| 7 | Re-scope NBA, NFL, NHL specialists | Accepted. Each slate day before the first tip, write research/<sport>_specialist/<date>_pregame.md with a KEEP/DROP list from research/availability/, or one line if the sport has no legs. |
| 8 | New bot | Accepted. No new bot. |

Optimist and Pessimist stay separate.
