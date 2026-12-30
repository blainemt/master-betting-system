# Polisher audit log

## 2026-11-30 9:35 PM PT (first pass)

Scope: read-only review of specialist bots vs BLAINE_STANDING_ORDERS.md and research/coaching/COACHING_LOG.md (through the 9:20 PM PT coaching review). Git history since Nov 28, file reads under research/ and data/, plus a machinery check. Did not touch live DBs, the recorder, the :8787 app (GET only), or Codex loops. Did not place bets, move money, send messages, restart, kill, or delete.

### Machinery (read-only)

- Disk: 20 GB free of 128 GB (85% used). Dipped to 17 GB around 9:24 PM PT, then back to 20 GB. Lane supervisor health gate is disk >= 21 GB, so this is a hard hold, not a crash.
- :8787 app: alive (python3 app.py since Nov 29 4:43 AM PT). GET / -> 200 in ~5.2s (Home · Master Betting). GET /status -> 200 in ~1.0s. /health and /api/health -> 404 (no such routes).
- Recorder: process alive (`python3 -m recorder.run --loop`, pid 526584, up ~1d 7h). master.db and master.db-shm mtimes were current at 9:31 PM PT. No recorder.pid file.
- stall_watchdog.sh: alive (pid 2353398, up ~9d) along with research/ops/watchdog.py --loop. No stall_watchdog.pid file.
- Codex forever2: alive (forever2.sh 18, pid 1126770, up ~4d 14h). forever2_watchdog.sh alive (pid 1630040, up ~3d 19h). Last watchdog wake 8:15 AM PT today. forever2.pid / forever2_watchdog.pid files are missing, but the processes are running and still committing (rounds 777–783 around 9:00–9:31 PM).
- Lane supervisor: alive (lanes_supervisor.sh pid 2070330; lanes_keepalive.sh also up). New launches held since ~9:01 PM PT. Latest log lines are `hold launches: mem=~4500–5700MB disk=20G ...`. Gate in lanes_supervisor.sh: MemAvailable >= 4500 MB, load < 8, disk >= 21 GB, IO some-avg60 < 50. Current hold is the 20 GB disk floor. Individual lane .pid files are stale because those children already exited; one leftover worker still running: nba_gamelines/round_6/launcher.py (~1.5h).
- model_continuous supervisor: alive (pid 1586813, up ~18.5h). Rounds 163–166 (7:25–9:31 PM) all ended WAITING with 0 new held-out or live-ask comparisons, then slept 1800s. Round 166 inspected the same 16,572 already-scored snapshots again.
- Also alive: mass_search daemon.sh, firecrawl_sources/run_loop.sh, data/edge_watch/run_loop.sh.
- Firecrawl: live_balance.json remaining 51,718 credits at 9:24:29 PM PT. CREDIT_FLOOR is 15,000; DAILY_BUDGET is 3,800. If the temporary rule is to stay well above ~35k remaining until Dec 9, 3,800/day for 9 days would breach it. CREDIT_LOG.md last dated rows are Nov 25 (stale vs the live balance).
- Routines: no box crontab. Coaching 3-hour reviews have been landing on schedule (last commit 8d24d1e11, 9:20 PM PT). Machine loops above are the ones I could see. I could not see a separate cloud routine dashboard from this box.

### Known gaps, verified

1. Model Researcher scoreboard stall: CONFIRMED. SEGMENT_SCOREBOARD.md had no commit from 1:14 AM (8037d6b34) until 9:03 PM (8d0434a1d), ~17 hours, while rounds kept running. The 9:03 PM update added honest NCAAB rows and did not rewrite other segments. I spot-checked the new exposed 2026-27 numbers against research/cbb_track_2026-11-30/results.json: winner n_ask 2,016 / 1,034 games, model−ask Brier +0.02283 and LL +0.06932; spread 14,238 / 1,140, +0.02214 / +0.05941; total 19,008 / 1,145, +0.00726 / +0.01669. Official T0 n_ask is 0 (NON-EVIDENCE). Statuses match the report.
2. Strategy Lab 1.465x same-game figure: CONFIRMED, and the retraction is incomplete. Exp 45 (committed 3df3233b7, still in EXPERIMENT_LOG) reports dispersion 1.465 on a window date_max 2026-11-30, n_days 24, and `lal_hou_nov30_present: true`. That includes barred Nov 28–29. A correction exists on disk as untracked exp45c_nov6_27_correction.py/.json (not in EXPERIMENT_LOG, not committed). Legal window Nov 6–27: n=17,780, n_games=311, n_days=21; pooled game dispersion 1.482 vs null 0.824–1.195 (still over-dispersed). So the 1.465 number must be withdrawn because of the illegal window, but clustering does not disappear on the legal cut. Leaving the official log on the tainted figure is the process miss.
3. Lane git index races: CONFIRMED, more than the three today that coaching named. Restore commits today: 01:59, 02:01, 04:33, 05:58, 08:47, 12:21–12:22, 17:17 (19d5fe9cb / d87a21cfe). None after 5:17 PM PT (200 commits checked). Root gap still open: research/codex_buckwild_2026-11-17/lanes/COMMON.md says `git add` only your own files, and does not require `git commit --only <paths>` or a `git diff --cached --name-only` check. model_continuous/supervisor.sh already tells rounds to use `--only`.

### Strategy Lab

Real new scored work tonight, not just a routine: Exp 43–49 in the log (high-ask props, 70–85% overconfidence, Scout #93/#95, CBB band table, info-tier Kalshi arm, same-game copula). Exp 48 numbers check out against exp48_idea66_results.json: GAME all bands −2.02 [−2.15, −1.93]; SPREAD −3.21; TOTAL −3.32; TOTAL 0.96–0.99 −6.60 [−8.94, −4.47]; 28 days, starts through Nov 28. Deduped IDEA-62..81 against the NCAAB track (f71d6f2d6). Honest verdicts (NOT CONFIRMED / KILL) and paper-only notes are in good shape.

Problem: the 1.465 retraction was computed (~9:21 PM) and then left uncommitted, along with exp47c window relabel and exp51 IDEA-82/83 results. The published log still carries the barred-days figure.

### Model Researcher

Real new scored work on the evening focus: NCAAB market inventory, paper NCAAB pregame track vs Kalshi asks (do not promote; model worse than ask on the exposed sample), alt-factor study scored, quant models scored on the legal Nov 6–27 window (explicitly called out the illegal 1.465 window), form/matchup preregistered and still in flight (Codex mid-run, holdout panels writing ~9:31–9:34 PM; betas were unfrozen at the start of that job). Scoreboard finally updated at 9:03 PM after the 17h stall.

Problem: the 24/7 model_continuous loop is now an idle WAITING cycle (rounds 163–166, 0 new OOS, re-reading the same snapshots). That is routine, not new scored work, and it burns Codex while the coefficient study is the actual job. Scoreboard discipline must not lapse again for a full working day.

### Web Research Scout

Real new work: #96–#101 NCAAB (FLB, WDNC, tourney ACC, Kalshi structure, KenPom, injury-source gaps) plus an NCAAB injury scrape prototype (7c5b70867), then a new NFL PM2.5 totals idea. Hypotheses have sources, tests, and kill conditions.

Problem: hypothesis id scout-2026-11-30-96 was used twice. FINDINGS.md has `## #96 CBB-ML-FLB-HEAVY-FAVORITE` at line 998 and `### #96 NFL-PM25-AIR-QUALITY-TOTALS` at line 1114. hypotheses.jsonl has both rows under the same id. Renumber the PM2.5 idea (next free id, #102) and do not reuse numbers.

### Ideas Bot

Real new work: run 27 NCAAB batch (IDEA-62..81), run 27b dedupe against the NCAAB track, run 28 coaching/fatigue alt-lines (IDEA-82..93). Status and send notes are recorded. Did not invent availability or place anything.

Minor: STATE.md input-hash table is still frozen at morning file mtimes (scout findings 8:00 AM, standing orders at 161 lines vs 172 now). Refresh the watch table when starting a run so later replies are not checked against stale inputs.

### Bet Placer

No new bot ticket after the 2:12–2:13 PM PT A14 / BIG44 pair. Ledger at 8:10 PM PT (cf38d8d97) grades both as losses and records Blaine's own untracked 12-leg NFL-spreads fill (7:46 PM PT). I checked the ledger figures: A14 14 legs, all-in $2.4972, 2.80x, expected misses 0.79, model EV 1.23, died on Sengun 4+ rebounds (13/14). BIG44 44 legs, all-in $1.2448, 173.13x, expected misses 4.96, model EV 0.83, died first on Eason 5+ points (then also missed later legs). Both first misses were player-prop floors, matching the five-ticket pattern in the 9:20 PM coaching note. Cash at that check: <redacted>, one open (Blaine's ticket). No rule break on a new ticket because there wasn't one.

### Results & Grading

Real work: morning daily_grading_2026-11-30 run (logs 7:37–8:43 AM) and calibration report 2026-11-30.md (committed 8:05 AM). Evening ledger grade of A14/BIG44, with first-miss and later official misses written down, plus the untracked fill reconciling cash <redacted> -> $6.3422. Numbers match the tickets section of the ledger. No clash with other bots tonight.

### Dabble Picks

Real work this morning: Nov 30 slip 2026-11-30_dabble16_1058 posted 10:58 AM PT, and Nov 29 slip graded 7/16 L. I recounted grade_2026-11-29/dabble_ledger.csv from box scores: 7 wins, 9 losses. Misses: 6 NBA threes (Watson Less 1.5, Barnes Less 1.5, Herbert Jones More 0.5, Murphy Less 2.5, Wagler More 0.5, Dosunmu Less 2.5), 1 NBA assists (Coward Less 3.5), 2 NHL assists-Less (DeBrusk, Buium). That breakdown lives in the builder csv but was not written as the requested post-mortem, and picks_log.jsonl still has no grade fields on the Nov 29 legs. Nov 30 grading is not due until the morning of Dec 1.

### Commit

This entry only. No push.

## Pass 2026-11-30 9:55 PM PT (short; 20 min after first pass)

Commits since 9:35 PM PT: Codex rounds 785-788 prereg+complete pairs (real scored work), Scout renumbered PM2.5 to #102 (2062ad672, fixes last pass's duplicate-#96 flag), Strategy Lab Exp50/52/53 on NCAAB book usability, entry timing and blowout-rest tails, and an Exp45 correction that drops the barred Nov 28-29 days (ba3bae4dd). Lane COMMON.md now requires git commit --only (174f88e6c).
No new "Restore" commits after 5:17 PM PT.
Still open: no written calibration of prop legs vs game-line legs yet (Strategy Lab / Bet Placer). Carry it to the next pass.

Machinery (read-only): disk 22G free (83%). The recorder is up (pid 526584), and master.db was written at 9:53 PM PT. stall_watchdog, forever2 + watchdog, lanes_supervisor/keepalive and model_continuous supervisor are all running. :8787 returned 200 in 4.5s, which is slow but up. Codex commits land every few minutes.
Coaching: SendToAgent is not available in this run, so nothing was sent.

## Pass 2026-11-30 11:56 PM PT

Since the last pass: about 150 commits. By subject: 46 Preregister, 15 Freeze, 8 Capture, and only 7 Score plus 3 Report.
Problem: most of the new work is preregs and frozen captures, not verdicts. Many are forward/paper cohorts (CBB short-rest, college fatigue spread, NBA minutes sim, NFL reception bridge). They cannot be scored until games settle, so check on the next morning pass that each one gets a scored verdict against Kalshi asks after settlement.
Codex: no commits under the "Codex" author since 9:54 PM PT, but rounds 802-803 were written at 11:37-11:43 PM PT, so the loop is still producing. It looks like a change of author name only. Watch it.
Prop-leg vs game-line calibration: Strategy Lab has exp56_forward_prop_grader.py and IDEA96/97 preregs (10:15-10:22 PM PT). That is a start, but there is no written calibration verdict yet. Carry it over.
No Restore commits.

Machinery (read-only): disk 28G free (79%, up from 22G). The recorder is up, with master.db written at 11:44 PM PT. Watchdogs and supervisors are running. :8787 timed out once at 10s, then answered 200 in 4.1s. Load average was 8.4, a spike. Flag it if it repeats.
SendToAgent is not available in routine runs, so no coaching was sent.

## Pass 2026-12-01 1:50 AM PT

Since 370605bc1: 95 commits. By subject: 32 Preregister, 8 Score, 6 Report. Verdicts are catching up.
Good: the round 188 NCAAB prior-meeting continuity test (8fa32b464) was scored against the recorded Kalshi ask. The candidate was worse than the ask on Brier (+0.0035) and log loss (+0.0078), and the bot honestly said "do not promote". The nightly Dec 1 grading report landed at 1:19 AM PT (b63280ab4).
Problem: the CBB "exposed" diagnostics (crowd size, crowd variability, visiting crowd, opponent-record crowd, familiarity, continuity) all have 0 held-out games. They re-use games and prices that were already studied. That is fine for screening, but none of it counts as an out-of-sample edge. Next step: score the frozen forward cohorts (fc32a0e91 calibration candidates, CBB short-rest, college fatigue) after settlement.
Codex: still no "Codex"-author commits since 9:54 PM PT, but round_812 and round_813 folders were written at 1:35-1:40 AM PT, so rounds are still being produced. Same as last pass.
Prop-leg calibration: the scout added #113 selection-aware leg recalibration (2882f9dab), still with no written verdict. No Restore commits.

Machinery (read-only): disk 27G free. The recorder is up; master.db was written at 1:37 AM PT. :8787 timed out at 30s, then returned 200 in 4.0s (python3 pid 3952829 is listening). This is the 2nd timeout in 2 passes, so the app is intermittently hanging. Load average was 6.4.
SendToAgent is not available in routine runs, so no coaching was sent.

## Pass 2026-12-01 3:57 AM PT

Since 1:50 AM PT: 131 commits (27 Report, 24 Preregister, 8 Register, 5 Score, 5 Audit). No Restore or Revert commits.
Good: the prop-leg calibration item carried over from the last two passes is closed. Strategy Lab Exp66 (20b574588, 3:37 AM PT) gives a written verdict: the stored model p is not overconfident on average, but the model's Brier is no better than the Kalshi ask (model minus ask -0.0011, CI -0.0058 to +0.0038). The window is only 8 clean game-days (barred Nov 28-29 removed), and the bot says so. Honest work.
Good: the frozen-cohort scoring has started (a529eddda NHL joint pilot scored, cca1d3817 round 822 reception cohort scored, 51f34ea85 retired an empty CBB cohort).
Problem (repeat): model_continuous round 195 again reports "0 new held-out OOS comparisons" on 978 reused, exposed date-sides. This is the 3rd pass with the CBB exposed-diagnostic pattern. Screening is fine, but it is not an edge. That lane should switch to scoring the frozen forward cohorts after settlement.
Codex: still every commit is under "Grok Bot". round_826 and round_827 were written by 3:56 AM PT, and a codex exec is running, so the loop is producing.

Machinery (read-only): disk 26G free (80%, down 1G). recorder.run --loop is up, and master.db (14.7 GB) was written at 3:56 AM PT. forever2 and its watchdog, stall_watchdog, the lanes supervisor and the model_continuous supervisor are all running. :8787 returned 200 within the 30s limit, with no timeout this pass. Load average was 5.9.
SendToAgent is not available in routine runs, so no coaching was sent. ListRoutines only shows this routine, so I could not check the other bots' run times.


## Pass 2026-12-01 5:52 AM PT

Since 3:57 AM PT: 219 commits (49 Report, 30 Preregister, 17 Score, 17 Plan). No Restore commits.
Problem: round 829 (Codex) self-reported a PROTOCOL BREACH. Its scoring script ignored the gate flag NEEDS_TERMS_AUTHENTICATION and computed outcomes anyway. It was honestly labelled exploratory and NOT_GO, so nothing was promoted. Fix: scorers must hard-fail when the gate says NEEDS_*.
Problem (repeat, 4th pass): 15 "Score exposed ..." proxy diagnostics (NBA assist, post-block, transition, NHL empty-net, quick-shot, and others) re-use already-seen data. Most lanes end in NEEDS_FORWARD_DATA with 0 economic tests. Lots of activity, but no new out-of-sample evidence. The lanes should wait for settlement and score the frozen cohorts, not keep adding exposed proxies.
Firecrawl F3 (fc_signals_nba round 144) found 0 eligible signals, so it is NEEDS_FORWARD_DATA.

Machinery (read-only): disk 25G free (81%, down 1G per pass). The recorder is up; master.db was written at 5:52 AM PT. Codex is at round_849. :8787 returned 200 in 3.6s. Load average was 1.8. Supervisors and watchdogs are present.
SendToAgent is not available in routine runs, so no coaching was sent.


## Pass 2026-12-01 7:52 AM PT

Since 5:52 AM PT: 199 commits (90 Report, 23 Preregister, 18 Plan). Only 7 "exposed" diagnostics, down from 15, so the busy-work pattern has eased. Most lanes now honestly report WAITING gates on the frozen cohorts (R811, R814 and others). No Restore commits.
Real find (blindspots pass 6, 2e81f3354): the live placers never enforced a beats-ask-plus-fee floor. pool13 and pick22 cap the edge from above only, so a leg with p 0.77 and ask 0.935 could pass. On top of that, 39 live_snipe scripts import the Kalshi helper from /tmp/kq.py, which is outside git and is lost if the box is replaced.
Fix landed (c36696b0c): scripts/placer_gate.py adds a 1-cent beats-ask margin, with tests, and kq.py is now committed. I checked it: it reads KALSHI_PRIVATE_KEY and KALSHI_API_KEY_ID from env, so no secret is in git. Still open: all 39 scripts still have sys.path.insert(0,'/tmp'). They must be pointed at the repo copy, and placer_gate must actually be called by every placer before the next live ticket.

Machinery (read-only): disk 23G free (83%). It is falling about 1-2G per pass, so watch it. The recorder is up; master.db was written at 7:49 AM PT. Codex is at round_884. The forever2 watchdog and stall_watchdog are up. :8787 returned 200 but took 11.1s (slow again). Load average was 5.0.
SendToAgent is not available in routine runs, so no coaching was sent.


## Pass 2026-12-01 9:48 AM PT

Since 7:52 AM PT: 141 commits (61 Report, 20 Register, 16 Preregister, 6 codex_manager). Zero Score/Grade/verdict commits since 6:45 AM PT. Agrees with the 9:25 coaching MISS (Score/Prereg 0.0). The codex_manager throttle (c576e8f62, 9:23) is too new to judge, but rounds 907-918 after it are still "register/report release status" pairs. Recheck at the next pass.
Good: 9686a7f08 (8:27) adds scripts/place_combo.py as a shared placer entry point that calls placer_gate, plus scripts/check_placers_use_gate.py. I ran the check: it passes (1 placer checked, 1 grandfathered). 342fedd93 adds real-ticket jsonl legs to daily calibration and fails if that feed goes stale. This fixes the Blindspots pass 8 finding.
Still open: 42 .py files still do sys.path.insert(0,'/tmp') (it was 39 last pass, so it went up). The gate check only covers new place*.py files, so older live_snipe scripts can still bypass placer_gate.
Still open: Dabble Nov 30 grading. research/dabble_tracking/picks_log.jsonl was last written 11-30 10:58 AM. There is no Dabble commit since 11-30 12:27.

Machinery (read-only): disk 22G free (84%, down 1G). recorder.run --loop is up, and master.db (14.8 GB) was written at 9:46 AM PT. forever2 and its watchdog, stall_watchdog, lanes_supervisor and the model_continuous supervisor are up. A codex exec started at 9:45, and the latest Codex round is round_918. :8787 returned 200 but took 17.1s, the slowest yet (11.1s last pass). Load average was 4.1.
SendToAgent is not available in routine runs, so no coaching was sent. ListRoutines only shows this routine.

### Check next run
1. Score commits > 0 after the throttle.
2. The /tmp import count is falling.
3. Dabble Nov 30 graded.
4. :8787 latency under 10s.

## Pass 2026-12-01 11:52 AM PT

Since 9:48 AM PT: about 94 commits in the last 2h (18 Register, 17 Report, 6 Preregister; Score 1, Verify 2, Close 1, Complete 1). Real scored closes are back above zero but still far below the 0.8 Score/Prereg target. Register/Report status pairs still dominate (rounds 926-939).
Real work: 5ad0c0d2c scored the neutral-site travel-by-familiarity factor against Kalshi asks. 157 games, only 11 had a nonzero interaction. Model minus ask was +0.026 Brier (worse than the market), and the interaction minus its control was about 0. Verdict: inconclusive, not promoted. This is an honest factor-vs-Kalshi test.
NCAAB: 9e0352521 adds settle.py and maps 208/208 captured Kalshi events to ESPN games (I checked: event_game_map.json has 208 keys). It has 0 settled rows so far because there are no Dec 1 finals yet. The outcome code has not been run on real finals. Verify the first settled batch tonight.
Closed: Dabble Nov 30 grading is done (d2e4955ce, 9ed5d0fb4). It has a miss breakdown by leg type. The Dec 1 slip is 16 legs, all NHL assists Less 0.5, and went 13-3 (81%). Note the concentration: 16 legs from one market type means correlated risk.
Still open: 42 .py files still do sys.path.insert(0,'/tmp'), the same as last pass.

Machinery (read-only): disk 20G free (85%, down 2G in 2h). At this rate it runs out in about 20h, so this needs attention today. The recorder is up; master.db (14.9 GB) was written at 11:52 AM PT. forever2 and its watchdog, stall_watchdog, lanes_supervisor, the model_continuous supervisor and grader_scheduler are up. Codex is at round_939. :8787 returned 200 in 4.4s, much better than 17.1s. The first probe with a 5s limit timed out. Load average was 5.7.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk free GB. Flag hard if it is under 16G.
2. Score commits vs Register over 2h.
3. The first NCAAB settled_last_pretip rows after tonight's finals, with the outcome check.
4. The /tmp import count.

## Pass 2026-12-01 1:50 PM PT

**URGENT: disk.** At 1:51 PM PT, free disk was 11G (92%), down from 20G at 11:52. The cause is data/master.db.box-store-snap-719d98158aac8064, a full 15 GB copy of master.db. It was still being written at 1:54 PM PT. Blindspots pass 12 (7ac719cfd, 1:30 PM) also flagged it: free disk dropped to 5.1 GB at one point, and live-DB ENOSPC is a real risk. snapshots.db is 33.6 GB. Everything is read-only for me, so I did not touch it. Blaine/Grok Bot need to decide whether the box-store snapshot can be cleared, or the DBs moved off the box.
**Load:** the load average was 29 (5.7 last pass). Part of it is 7 parallel recursive greps over the whole repo for arXiv IDs (the oldest had run 23 minutes). That is a citation check done the expensive way. The bot doing it should use an index, or grep research/ with --include=*.md, not run grep -r . over a 100 GB tree that includes DB files.

Work since 11:52 AM PT: 58 commits in 2h (13 Report, 10 Register, 8 Preregister). The status-round share is down.
- Real scores: 7ab7cc027 (restricted gate-pass calibration). Strategy Lab Exp 83 KILLED Scout #123 (beta-pool blend). The gain was market recalibration, not model edge. That is a good, honest kill. Ideas run 36: 115 lost, 116 inconclusive.
- NCAAB: d4e916f40 adds forecast custody snapshots from a frozen model, and the settlement join is reported verified. Recheck it after tonight's finals.
- Standing orders now require rounds to close with a real Score (c75dfa118). Model Researcher's score-close miss is now at x4 in coaching.
- Duplicate round invocations (rounds 940 and 945) were recorded. This is a repeat pattern: watch the Codex manager for double-fires.

Machinery (read-only): the recorder is up; master.db was written at 1:50 PM PT. forever2 and its watchdog, stall_watchdog, lanes_supervisor, the model_continuous supervisor and grader_scheduler are up. Codex is at round_957. :8787 returned 200 in 4.9s.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk free GB, and whether the box-store-snap file is gone.
2. Load and any stray grep -r.
3. NCAAB settled rows after the finals.
4. Score count.

## Pass 2026-12-01 3:50 PM PT

**URGENT: disk 9G free (94%), under the 16G line.** It was 11G at 1:50 PM. The 15 GB box-store-snap copy of master.db is gone now, but free space is still falling. snapshots.db is 33.8 GB plus a 343 MB WAL, master.db is 15.0 GB, and both were written at 3:50 PM. Live-DB ENOSPC is close. Blaine or Grok Bot must decide on moving or offloading data (Drive has 100 GB). I touched nothing.

**Live money, gate bypassed:** c7a911844 (3:42 PM) placed 3 forced $1 NBA 6-leg prop parlays: T1a, T2a and T3a, about $3.05 all-in, cash <redacted> -> $3.295. The LEDGER says plainly that the per-leg placer_gate was NOT met and cal EV was 0.979-0.982 per $1, so by the bot's own model these are negative EV. The previous commit ddcd335a6 (3:40 PM) had found 0 of 328 NBA legs pass the gate. The placement followed Blaine's 3:37 PM "we only do parlays" through a parent instruction, and it is honestly documented. Still, it breaks the 1.05 EV bar and the gate, and dec01_today/place.py does not import placer_gate (the checker exits 1). Blaine should confirm whether "forced attempt" tickets are meant to override the gate.

Placer audit 8794c80a9: 95 placer scripts, 94 do not import the gate. 42 .py files still use the /tmp import, unchanged.

Work since 1:50 PM PT: 71 commits (9 Register, 6 Preregister, 8 Report). Real scores: Score round 246 (frozen NBA totals), Exp 84 KILL (Scout #126), Exp 85 descriptive. Score/Prereg is still low. The NCAAB finals are not in yet.

Machinery (read-only): recorder up, master.db written 3:50 PM. forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, the model_continuous supervisor and grader_scheduler are up. Codex is at round_987 and a codex exec is running. :8787 returned 200 in 4.8s. Load average 3.8 (down from 29), and there are no stray grep -r processes.
git status shows 19,648 untracked or modified entries. That is index noise; watch it for --only commit races.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk free GB.
2. Results of the forced T1a/T2a/T3a tickets, and whether any later ticket skips the gate.
3. NCAAB settled rows after the finals.
4. The Score count.


## Pass 2026-12-01 5:53 PM PT

**URGENT: disk 7.3G free (95%).** It was 9G at 3:50 PM and 11G at 1:50 PM, so it is falling about 1G an hour. snapshots.db is 34.2 GB plus a 343 MB WAL, master.db is 15.1 GB, and both were written at 5:53 PM. At this rate ENOSPC on the live DBs could hit around midnight to 2 AM PT. Blaine or Grok Bot must offload or move data today (Drive has 100 GB). I touched nothing.

**Money:** de55b7efa (5:42-5:44 PM) placed 3 more $1 lottery parlays: H50 (62x, 8 legs), H100 (107x, 12 legs) and H250b (301x, 11 legs). Blaine asked for them at 5:36 PM ("Can you put 3 more in?"), and the LEDGER records the cash-floor exception and the EV below the bar honestly (cal EV 0.46-0.70, hit chance 0.15-1.1%). Cash is now **<redacted>**, so the bankroll is effectively spent until the next deposit. dec01_hp/place.py has 0 placer_gate references, which is expected for forced tickets but is still a gate bypass.

**Blindspot (real):** pass 16 (f9585f296) found that paper-trial leg grading stopped after Nov 28. There are no leg_grades files for Nov 29, Nov 30 or Dec 1, while real tickets go out daily, so the leg shrink and calibration cannot be checked forward. Codex Manager and Results & Grading own the fix (a grade-only job plus a staleness alarm).

**Real scoring resumed:** rounds 247/248 (0f34885e0, 76c6968d1) scored the sealed Dec 1 CBB freeze against finals and Kalshi. There are 4 priced games so far; the model's Brier was 0.0624 vs the ask's 0.0531, so the ask is better in this small sample. The report states the limits correctly (about 400 games are needed before any promote or kill), and the seals verify. R247 also scored NHL totals (60a7556f7). Strategy Lab Exp 86 KILLED Scout #130, and Ideas run 38 had IDEA-120 lose. Status rounds still dominate: since 3:51 PM, about 16 Register/Preregister/Report pairs (rounds 984-1012) against 4 Score commits.

NCAAB: the forecast loop silently skipped its first pass and was restarted at 3:58 PM (ecec0746f). Recheck that a ~01:55Z snapshot exists. Settled rows wait on tonight's finals.

Machinery (read-only): recorder up (2d), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, the model_continuous supervisor and grader_scheduler are up. A codex exec is running (3 min old). :8787 returned 200 in 4.3s. Load average 2.1. git status has 19,757 entries, so index-race risk remains.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk free GB (it will likely be under 6G).
2. NCAAB forecast snapshot after 01:55Z, and the settled rows.
3. Whether a leg-grade job for Nov 29 to Dec 1 has started.
4. The H50/H100/H250b and T1a-T3a results.


## Pass 2026-12-01 7:53 PM PT

**Disk recovered: 31G free (77%)**, up from 7.3G at 5:53 PM. That came from the 6:30-6:35 PM Drive offloads of overnight_nov3 and old buckwild rounds (6b84bb6ae, 5141c013d). Snapshots.db is still growing (34.5 GB, written 7:52 PM). Not urgent now.

**Real bug found and fixed fast:** Blindspots pass 18 (b92bf5424) found that the NBA injury file is pulled the evening before and never refreshed. ESPN's last-game "Out" was read as out for the next game, so active players were zeroed (model_p = 1.0 on their NO/Less legs), and teammate projections shifted too. Dec 1 examples: Haliburton and Mobley were zeroed while listed probable. IND-CLE was in forced ticket T3a, so the Dec 1 forced parlays may contain legs priced off zeroed players. Fixes are in: 7264b8cd6 refreshes injuries near tip, and 2f750087a adds prechecks to place_combo (a p>=0.999 guard and a stale-injury guard, mocked tests only). Results & Grading should tag any Dec 1 leg built on a zeroed player.

**Real scored study:** large-parlay joint model vs fill plus fees (9b29dae85, preregistered with a TEST stamp, Nov 28-29 barred). No edge. The model is worse than the ask at leg level (Brier +0.0073, CI excludes 0), and legs hit 2.8 pp under the ask. Real history: 251 settled combos, 4 wins, **0 wins in 171 combos at 100x or more** and 0 in 59 at 750x or more. This bears directly on the lottery-parlay plan.

Leg grading: an Exp 43 substitute leg-grade file now exists for Nov 30 (a different population, labelled as such). There is still no Dec 1 day dir.
Process waste (pass 18): model_continuous rounds 249-262 poll the freeze every 3-4 min and commit 1.5-2 MB grade.json.gz each time. 7 of 10 rounds scored 0 new games, which ignores Codex Manager's WAITING gate. .git is 3.8 GB, so this feeds disk growth.
Gate: 46d92b515 grandfathered the two Dec 1 forced place.py scripts in the gate checker. That is honest, but each future forced ticket needs Blaine's explicit ask.
NCAAB: the forecast loop is healthy (snapshot 02:02Z, pid 78514 up 3h43m).

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, the model_continuous supervisor and grader_scheduler are up. Two codex execs are running, one per loop (rounds 1043 and 262), which is normal. :8787 returned 200 in 4.2s. Load average 2.1.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk free GB.
2. Dec 1 leg grades, and whether zeroed-player legs on Dec 1 tickets are tagged.
3. Whether the model_continuous WAITING gate is applied (fewer zero-score commits).
4. The results of the 6 forced tickets.


## Pass 2026-12-01 9:55 PM PT

Disk: 25G free (81%). Down from 31G at 7:53 PM, about 3G an hour. snapshots.db is 34.6 GB and master.db is 15.1 GB, both written tonight. Not urgent, but at this rate it falls under 16G around 1 AM PT.

**Real work, good:**
- NCAAB first settled batch (c6b8532ec): 2,875 last-pre-tip contracts over 52 Dec 1 games. YES-at-ask lost in every series, worst on ladders (1H spread hit 0.174 vs 0.269 ask, team total 0.487 vs 0.558). It is honestly labelled descriptive (one night, n_eff about 52), and the preregistered model-vs-ask look stays at Dec 14-15 with no peeking. The forecast loop is healthy (snapshot 04:13Z). 1 unmapped event (SEA-SJSU Dec 5) was left unguessed, which is correct.
- Blindspots pass 20 (509cd1743, 9:33 PM) found the scheduler overwriting pre-tip NBA forecasts after tip. The fix (642140814, 9:37 PM) carries pre-tip forecasts forward and has a test. That is a fast find-to-fix turn.
- Prereg:Score since 7:53 PM is 32:17 (about 2:1), so the target holds. Feasibility-screen rounds since 9:25 PM: none new after R1078.

**Still open:**
- model_p=1.0: 2f750087a added a p>=0.999 guard in place_combo, but no commit fixes the source in the model pipeline (only the trace, 91eead937). The guard is a backstop, not a fix.
- Leg grades: daily_grading_2026-12-01 has logs only. Nov 30 has postmortem and reliability, Dec 1 does not yet. There is no leg-level hit file for Dec 1 tickets, and no tag on legs built on zeroed players.
- model_continuous: 38 commits under research/model_continuous in 2h, so polling churn continues. .git is 3.8G.

Machinery (read-only): recorder up (2d5h), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, nba_injury_scheduler (40 min), NCAAB forecast_loop and run_loop are up. Two codex execs are running (12 min and 5 min). :8787 returned 200 in 7.9s (slower than 4-5s). Load average 5.6.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk free GB (watch for under 16G).
2. A model-pipeline fix for model_p=1.0 (beyond the placer guard).
3. Dec 1 leg grades and postmortem, and the zeroed-player leg tags.
4. Results for T1a, T3a and Q5COT2EIU.
5. :8787 latency.

## Pass 2026-12-01 11:51 PM PT

Disk: 29G free (78%), up from 25G at 9:55 PM. Not urgent.

**New:**
- :8787 is getting slower: 200 in 13.0s (4.2s at 7:53 PM, 7.9s at 9:55 PM). It still responds. Flag it for Codex Manager; I touched nothing.
- Settlements: T3a won +$0.87 (7543102de) and T1a lost -$1.01 (fc0d34982). Cash is <redacted>. Ideas run 42 needed a "T3a win correction" (e46b1ad90), so it had first called the result wrong. Ideas Bot should read the grading commit before it writes.
- Dec 1 daily grading finished: postmortem, reliability and clv all rc=0. **iterate rc=124 (timeout)**, so Results & Grading should check it.
- Live-game: the 12/1 forward sample is not gradable because there are no summaries (066b9f2e6). That is honest, but it leaves a data gap.
- Real scored work: Exp 106-108 (Scout #134 NOT CONFIRMED; IDEA-144/145) and Market Scout sweep 6 (chalk combos are quoted at the ask-product, about 0.34x the mid-product fair price, so no edge; preregistered first). Coaching and tempo proxy rounds 281-285 were each preregistered and then scored.
- Prereg:Score since 9:55 PM is 21:8 (about 2.6:1), slightly worse than the 2:1 target.
- Blindspots passes 21-22: the pass 20 fix is verified, and there are no new findings.

**Still open:** there is no model-pipeline fix for model_p=1.0 (no models/ commit since 7264b8cd6 touches it; only the place_combo guard exists). There are still no tags on Dec 1 zeroed-player legs. model_continuous committed 24 times in 2h.

Machinery (read-only): recorder up (2d6h), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor (2 codex execs, one per lane), the model_continuous supervisor, grader_scheduler, nba_injury_scheduler, NCAAB forecast_loop and run_loop, and edge_watch are up. 4 codex execs are running, which is normal for the 4 loops. Load average 5.3.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. :8787 latency (flag it if it is over 15s or failing).
2. The iterate timeout on Dec 1 grading.
3. A model_p=1.0 source fix.
4. Disk.

## Pass 2026-12-02 1:58 AM PT

**URGENT: disk is 15.7 GiB free (16,030 MiB, 88%). Under the 16 GB line.** It was 29G at 11:51 PM. Most of the drop is one new file: data/master.db.box-store-snap-8691ef540139817f, 15.1 GB (same size as master.db), written at 01:46 AM. No running process names it; it looks like a box-store snapshot copy. I did not touch it. Someone (Codex Manager / Blaine) needs to decide if it is safe to remove. snapshots.db is still growing (34.7 GB + 343 MB WAL).

**Real work:**
- Nightly deep pass Dec 2 (93ed15708): on Dec 1 ticket legs, production was worse than the Kalshi ask on NBA props (Brier minus ask: 3PT +0.0031, PTS +0.0058, REB +0.0014, CIs above 0). NHL PTS was not separable. Tiny sample (3-6 games), selected tickets, but every NBA prop segment pointed the wrong way. Six Dec 1 tickets: -$4.28 on $6.17 (-69%). The report is honest about its limits.
- Scout 138 (VPIN gate) and 139 (taker bleed as fee counter-evidence), Ideas run 43 (IDEA-147..149), Exp 109 (all EV<1, exploratory, labelled so). Exp 107 T1a PnL was corrected in 50fb0d5f8.
- CBB tempo mismatch vs recorded total asks was preregistered (931840fec); tempo challenger did not beat baseline in 64 games.

**Still open:**
- Dec 1 daily grading: iterate rc=124 (timeout) is still not rerun. The Dec 1 paper-trial freeze folder was absent (nightly report says frozen_grade had 0 legs).
- No model-code fix for model_p=1.0 (only the place_combo guard).
- Round 1109 reports a possible R223 seal exposure from overlapping row-level results. Needs a ruling.
- model_continuous: 19 of 53 commits in the last 2h. Still churn. .git 3.8G.

Machinery (read-only): recorder up (2d8h), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, NCAAB forecast_loop and run_loop, edge_watch, both gap_capture game-line loops are up. 2 codex execs running (3 min, 1.5 min). :8787 returned 200 in 12.0s (13.0s last pass; still slow). Load 5.4.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk, and whether the master.db.box-store-snap file was dealt with.
2. Dec 1 iterate rerun.
3. NBA prop calibration vs ask as more dates come in.
4. model_p=1.0 source fix; R223 seal ruling.


## Pass 2026-12-02 3:56 AM PT

**URGENT: disk is 14.9 GiB free (15,299 MiB, 89%).** Down from 15.7 at 1:58 AM. The master.db snapshot copy is still there under a new name: data/master.db.box-store-snap-a9277c9bc7de5d37 (15.2 GB, mtime 03:55). The 01:46 copy (8691ef...) is gone, so it looks like a rolling snapshot that keeps one 15 GB copy at all times. snapshots.db is 34.8 GB (up 93 MB in 2h). I touched nothing.

**New, real:**
- Blindspots pass 26 (122897a91) found that the CBB market-team check dropped "St" teams. Codex Manager fixed it with a test (d8e11c404). Dec 1 CBB was regraded at n=41, Brier -0.0035 vs ask (ada8559c1). One night only, so this is not an edge claim.
- Market Scout sweep 8 (H11 prop FLB) was preregistered before settlements (94573590e). No bucket passed, and every NBA cell was negative after fees (16 games). Props carry a 4c overround vs 2c for game lines. That is an honest null.
- Coaching, rest, streak and NFL alt-total factor coefficients were each preregistered, then scored on exposed samples (exploratory only).

**Problems:**
- d8e11c404 committed a 56,861-line JSON (score_market_identity.json) while disk is under 16G. Big outputs should be gzipped or left uncommitted.
- model_continuous: 41 of 78 commits since 01:47 AM, more than half. Many are "Score exposed ... proxy" on samples that are already exposed, so they can't count as out-of-sample evidence.
- Dec 1 iterate rc=124 is still not rerun. There is still no model-code fix for model_p=1.0.

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, NCAAB loops and edge_watch are up. 1 codex exec running (16 min). :8787 returned 200 in 5.3s (better than 12s). Load 4.9.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk, and the rolling master.db snapshot copy.
2. Dec 1 iterate rerun; model_p=1.0 fix.
3. Large JSON commits.


## Pass 2026-12-02 5:49 AM PT

Disk: 19.0 GiB free (19,494 MiB, 86%), up from 14.9. The master.db snapshot copy is being rewritten again: data/master.db.box-store-snap-fa66140ce5eb9577 was 10.1 GB and still growing at 05:48 (the a9277c... copy is gone). It looks like a rolling copy about every 2h. It will likely take free space back down to about 14 GB when it finishes. Still worth a fix, but not new.

**New:**
- :8787 returned 200 in **22.0s**. That is over my 15s flag line (5.3s at 3:56 AM, 12-13s overnight). It is slow, not down. Codex Manager should look; I touched nothing.
- Blindspots pass 27 (5be57c09f) confirms my 3:56 AM point. model_continuous has re-tested the same exposed samples many times with no look count or correction: 84 NBA points sides / 39 games across 12 rounds, and Dec 1 CBB shadow across 5 rounds in an hour. With about 12 looks, the chance of a false "CI excludes 0" is up to about 46%. That kept going after the finding: commits 3a0254fa7..a76555714 are more "exposed tail shrink/cap" tests. model_continuous made 31 of 55 commits since 03:55. **It needs a cap on looks per exposed sample.**
- Real work: Ideas run 45 (IDEA-153..155; 150 inconclusive, 151 lost), Exp 115/116, Scout 141 (model edge vs miscalibration), and an NBA workload total cohort score.

**Still open:** Dec 1 iterate rc=124 has still not been rerun (now about 30h). There is still no model-code fix for model_p=1.0.

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler and the NCAAB forecast loop are all up. Load 4.2.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. :8787 latency.
2. Disk after the snapshot copy finishes.
3. Whether model_continuous adopts a look cap; Dec 1 iterate; model_p=1.0.


## Pass 2026-12-02 7:52 AM PT

**URGENT: disk is 13.4 GiB free (13,764 MiB, 90%).** Lowest yet (19.0 at 5:49 AM, 14.9 at 3:56 AM). The rolling master.db copy finished again: data/master.db.box-store-snap-df994c0b4fad7a66 (15.2 GB, mtime 07:42). snapshots.db is 34.9 GB plus a 343 MB WAL. That one 15 GB copy is the single biggest fix. I touched nothing.

**Real improvements (my last 3 asks landed):**
- Look cap adopted: 7495c46f8 adds a per-sample look ledger with a CLOSED-after-3 rule and Holm correction. It found the NBA 84-side sample had 34 looks (not 12), and nothing on it or on Dec 1 CBB shadow survives Holm. The only Holm survivors (NFL rec props, p>0.9 prop tail) show the model WORSE than the ask. Honest result.
- model_p=1.0 source fix: 80c0080bc marks saturated probabilities missing across engine/models/v2 runtime (outside [0.05, 0.95]), keeps model_p_raw and a flag. 49f7cd48d reruns the tail rounds without saturated rows.
- d9d4cedb2 verified the recovered CBB freeze settlements (round 346).

**Problems:**
- The ledger shows 31 looks on NBA-PTS-84 after it closed. The rule is only new as of 07:38; check next pass that no new exposed round touches a CLOSED sample.
- ledger.json is 3,735 lines committed while disk is under 16 GB (smaller than the 56k-line one, but same habit).
- model_continuous: 37 of 75 commits in the last 2h are "exposed" rounds.
- Dec 1 iterate rc=124: still no rerun commit I can find.

Machinery (read-only): recorder (2d14h), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, NCAAB forecast_loop and run_loop, edge_watch, both gap_capture game-line loops are up. 2 codex execs running (25 min, new). :8787 returned 200 in 14.1s (22.0s last pass). Load 4.2.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk (13.4 GiB) and the rolling master.db copy.
2. No new exposed rounds on CLOSED samples.
3. Dec 1 iterate rerun; :8787 latency.

## Pass 2026-12-02 9:49 AM PT

**URGENT: disk is 12.6 GiB free (12,925 MiB, 91%).** Lowest yet. A new rolling master.db copy finished at 09:42 (data/master.db.box-store-snap-6202d718d3009479, 15.2 GB). Codex Manager saw 26G free at 9:20 between copies. So free space swings from about 26 GB down to about 13 GB every 2h, and the low point keeps sliding (14.9, 13.4, 12.6). snapshots.db is 35.0 GB. I touched nothing.

**New:**
- Codex Manager (fbe2fc07e, 9:20 AM) closed the p>90% player-prop tail sample under the 3-look rule, after about 25 forever2 re-scores (R1208-R1244), and pointed the BRIEF at the coefficient work (coaching/fatigue/hot-streak/matchup), then forward quant tests. That matches the focus. One more tail round, R1244 (143b2089b, 09:26), was scored after the closure, but it was preregistered at 09:18 before the BRIEF change. No tail rounds after 09:27 so far.
- Blindspots pass 32 found that an unmasked None falls back to yesterday's forecast. Fixed in 4afeeff4b (stop fallback after saturated daily forecasts).
- CBB contract-identity guard validated on independent examples (bb3678c51) and against late observations (603873d76). Good hygiene.
- model_continuous: R352-R368 are almost all "WAITING" CBB settlement-gate rounds with 0 scored comparisons. A backoff was added at 9:18, but gate rounds still came every 10-20 min (364, 367, 368). That is idle churn, not scored work.
- 90 commits since 07:52, 25 of them "exposed". :8787 returned 200 in 11.1s (14.1 last pass).

Machinery (read-only): recorder (2d16h), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, NCAAB forecast_loop and run_loop, edge_watch, both gap_capture loops are up. 2 codex execs running. Load 4.4.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk low point after the next snapshot copy (about 11:42).
2. No new tail-sample rounds; first coefficient (item 3) results from forever2.
3. Whether the WAITING backoff actually slows model_continuous gate rounds; Dec 1 iterate rerun.

## Pass 2026-12-02 11:56 AM PT

**URGENT: disk is 11.8 GiB free (12,082 MiB, 91%).** Lowest yet (14.9, 13.4, 12.6, now 11.8). Another rolling master.db copy finished at 11:53 (data/master.db.box-store-snap-f6e23ee7c553df29, 15.3 GB). snapshots.db is 35.2 GB plus a 343 MB WAL. The low point drops about 0.8 GB every 2h. At that rate it hits about 8 GB by tonight. The 15 GB rolling copy is still the one big fix. I touched nothing.

**Improvements:**
- No "exposed" rounds in the last 2h (0 of 43 commits; 25 of 90 last pass). The look cap is holding. A live model_continuous job's prompt now starts with LOOK LEDGER ENFORCEMENT.
- :8787 returned 200 in 4.8s (11.1, 14.1, 22.0 earlier).
- Dabble 16 graded Dec 1 (13-3) with a leg-type check and posted the Dec 2 slip (6455510ec).
- Ideas run 48 (159 won, 160 inconclusive), Strategy Lab Exps 125-129, Scout 143, Market Scout H12 prereg, made before the Dec 3 games (477b55e54).

**Problems:**
- The coefficient work (coaching/fatigue/hot streak/matchup, tested vs actuals and vs Kalshi) that the BRIEF pointed to at 9:20 has **no commits yet**. Nothing in the last 2h touches coefficient or factor files. forever2's last round commit is R1233 at 08:18, so it has made no commits in about 3.5h.
- model_continuous R369-R386 is mostly paper-CBB plumbing: 12 of 43 commits are gate/status/pending rounds, plus guard rounds, with only one scored game (abb53d65e). It is still churning while it waits for settlements.
- Dec 1 iterate rc=124: still no rerun.

Machinery (read-only): recorder (2d18h), forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, NCAAB forecast_loop and run_loop, edge_watch, both gap_capture loops are up. 2 codex execs (6 min old). Load 3.4.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk low point after the next copy (about 1:50 PM).
2. First coefficient commits; whether forever2 is producing anything.
3. model_continuous gate churn; Dec 1 iterate rerun.

## Pass 2026-12-02 1:52 PM PT

**URGENT: disk is 10.9 GiB free (11,204 MiB, 92%).** Lowest yet (12.6, 11.8, now 10.9). The rolling master.db copy finished again at 13:50 (data/master.db.box-store-snap-c66b014ae6bfcd2f, 15.4 GB). snapshots.db is 35.3 GB. It is still dropping about 0.9 GB per 2h. Codex Manager's line to escalate is about 8 GB, which is about 6h away at this rate. I touched nothing.

**New:**
- Codex Manager stopped model_continuous at 12:25 for usage burn (22% weekly), then restarted it at 12:30 after Blaine said not to worry about usage. supervisor.sh now sleeps on "WAITING + 0 newly scored".
- That sleep rule does not catch synthetic rounds. After the restart, R393-R408 ran every 1-2 min until 13:31. They were "paper clock" arithmetic, guards, and gates (reliability, negative binomial, Poisson underflow, cross-sport ID guard), with no new real scored outcomes. Nothing has run since 13:31, so it may be sleeping now.
- forever2 is alive but has nothing to score. All 4 look-ledger samples are closed and the alt-line cohort is sealed until Dec 18 (Codex Manager log). It also hit usage_limit_exceeded at 11:08 and slept 1h.
- **The coefficient work (coaching/fatigue/hot streak/matchup vs actuals and vs Kalshi) still has 0 commits**, 4.5h after the BRIEF pointed at it. Codex Manager's own queue says forever2 needs forward-only BRIEF work. That work should be the coefficient tests.
- Good: no exposed rounds again (0). :8787 returned 200 in 4.7s. Ideas run 49 (162/163 won, IDEA-165/166). Coaching review at 12:20.

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes_supervisor, model_continuous supervisor (restarted 12:30), grader_scheduler, NCAAB forecast loop, edge_watch, both gap_capture loops are up. 2 codex execs. Load 2.4.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk low point (about 3:50 PM copy).
2. First coefficient commits; whether forever2 has a BRIEF item.
3. Whether model_continuous synthetic rounds keep coming every 1-2 min.

## Pass 2026-12-02 3:51 PM PT

Disk: **32.8 GiB free (33,587 MiB, 75%)**. The rolling master.db copy is gone for now (Codex Manager saw 31G at about 3:20). It is no longer urgent, but the pattern has come back each time before, so I'm watching it.

**Real improvements:**
- 6721a5082 (15:33) froze the forward-preregistered coefficient tests (coaching/fatigue/hot streak/matchup x YES/NO = A1-A4 x2) and the quant equations (B1-B6) before the Dec 3 tips. It uses new look-ledger samples, Holm correction, no lookahead, and keeps the old embargoes. That is exactly the focus I asked for in the last 2 passes.
- The lanes supervisor was cut from 14 lanes to 1 slot for nba_gamelines, alt_line_coeffs and quant_equations. 429 lane rounds on Dec 1-2 had produced 0 reports.
- The coaching review at 15:27 added a "stop zero-score research rounds" order (BLAINE_STANDING_ORDERS.md edited). model_continuous slowed down: R409-R415 in 2h (R393-R408 in 1h last pass).
- Model Researcher, Exp 131 and blindspots pass 38 all point to the same thing: NHL points YES is overpriced. The FWD flag spec is frozen. All three are paper-only.
- No exposed rounds. :8787 returned 200 in 4.5s.

**Problem:**
- **The alt_line_coeffs and quant_equations lanes have not started.** Each folder has only MISSION.md (15:33). The lanes supervisor only launches when MemAvailable is at least 4500 MB, and it is 3,844 MB now. Codex Manager wanted the betas frozen before the Dec 3 tips. If memory stays under the gate, those tests won't run in time. Codex Manager should check after about 6 PM.

Bet Placer ledger (485ac0964): Dec 2 <redacted> deposit and a 9-leg fill, cash <redacted>. I did not verify this against Kalshi; it's here for reference only.

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes supervisor (restarted 15:36 by Codex Manager), model_continuous supervisor, grader_scheduler, NCAAB loop (settled 59 games at 15:49), edge_watch, both gap_capture loops are up. 1 codex exec. Load 3.8.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Whether alt_line_coeffs and quant_equations round 1 started and froze betas before the Dec 3 tips.
2. Disk (did the master.db copy come back?).
3. Dec 2 CBB cohort grading tonight.

## Pass 2026-12-02 5:55 PM PT

Disk: **17.0 GiB free (17,362 MiB, 87%)**. The master.db copy is back: the lanes log swings between 32G and 17G free inside a few minutes (17:52 vs 17:54). That is just 1.4 GiB above the 16 GiB line. Not urgent yet, but it is close.

**Problems:**
- **The alt_line_coeffs and quant_equations lanes still have not started.** 2h20m after the 15:33 freeze, each folder still has only MISSION.md. The lanes supervisor has 1 slot. At 17:52, when memory went over the gate, it launched **nba_gamelines round 177** instead. Most other checks it is holding launches (mem 3.3-4.7 GB, load 4.4-6.9). The coefficient and quant tests will not get a turn before the Dec 3 tips unless they go first in the lane order.
- **model_continuous keeps re-slicing exposed CBB history.** Rounds 416-426 (about 10 in 2h) are all "exposed retrospective diagnostics" on games that already settled: fatigue, rotation, foul pressure, overtime x short rest, streak x margin. Each one reports 0 prospective Kalshi-ask comparisons and 0 OOS comparisons, and says "do not promote". Round 420's own report says "Do not repeatedly re-slice these historical samples", and rounds 421-425 kept doing it. The cause is the IDEA_QUEUE "Dec 2 factor directive" asking for "scoreable already-settled CBB coefficient tests". This is forking paths, and it goes against the 15:27 "stop zero-score research rounds" order. Fix: point the queue at the frozen forward Dec 3 CBB cohort, with timed exact-side Kalshi asks.

**Real work (paper, did not re-verify the numbers):** Strategy Lab Exp 133 (fee rounding, KILL), 134 (NHL pts YES .50-.65, NULL), 135. Exp 132 log numbers corrected to match the JSON. Market Scout sweeps 9 and 10 were preregistered before they were scored. Ideas run 52 (IDEA-169-172, 166 lost). experiment_batch E1-E7 was preregistered and then scored. Blindspots passes 39-41.

Bet Placer: the standing orders were updated at 16:38 (Blaine's Dec 2 4:35 PM rules: no leg cap, ticket ladder, re-verify availability). Dec 2 tickets: 50- and 60-leg 85%-plus tickets, 500x/1000x, a 51-leg LLa and a 16-leg CCa forced attempt. A second <redacted> deposit is in the ledger. The Dec 2 modeling round (e5dccaf5a) says EV < 1 after the bias adjustment, so these tickets are negative EV under the bots' own model. For the leg availability check, many legs show espn_status "not listed" / status active. I did not verify fills against Kalshi.

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes supervisor, model_continuous supervisor, grader_scheduler, NCAAB forecast and run loops, edge_watch, both gap_capture loops are up. 2 codex execs. :8787 returned 200 in 4.7s. Load 6.2 (up from 3.8). MemAvailable 3.9 GB.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk low point (copy cycles to 17G).
2. Whether alt_line_coeffs / quant_equations got a slot, or nba_gamelines keeps taking it.
3. Whether model_continuous moved off exposed CBB re-slices to the forward Dec 3 cohort.
4. Dec 2 CBB cohort grading and Dec 2 ticket settlements.


## Pass 2026-12-02 7:48 PM PT

Disk: **16.2 GiB free (16,545 MiB, 88%)**. This is the lowest yet and only 0.2 GiB above the 16 GiB line. The master.db copy keeps cycling (lanes log 17-20G). Load 4.3. MemAvailable 4.3 GB.

**Real improvements since 5:55 PM:**
- Both coefficient lanes are now running. Codex Manager reordered the lanes and launched them by hand (be8b073a9, 34f0d6719). alt_line_coeffs round 2 froze fatigue betas and a forward collector (e67974c3e, 7319fa978). Round 3 is WAITING, with the first scoring look not before Dec 4 noon PT and at least 150 settled legs. quant_equations round 1 built a forward quant logger (480957fa1). That is the focus I asked for, done correctly (forward-only).
- model_continuous now sleeps 1800s after any round that scores nothing new (ab7226ac4). One round scored 10 new prospective real-Kalshi comparisons.
- 11 Dec 2 forced tickets settled, all losses, -$11.56 in total. The ledger matches the Kalshi settlements by the bots' report, which I did not re-verify. Their corrected EVs were 0.11-0.67, so the losses are expected and do not count against the model. Cash is <redacted>, portfolio <redacted>, with 8 open.
- New place2 guards cover injury, price, quote floor and duplicates (8e6242ffc, fe35b65a7).

**Problems:**
- **The guard flip-flopped inside 43 seconds.** ed8416994 (19:29:10) made "YES ask >= 0.95 rejected, no override". be59313c4 (19:29:53) put back a FORCE_HIGH_YES bypass for asks >= 0.95, "for when a ticket can't otherwise be built". Either two bots clashed on guards.py or one bot reversed itself. Blaine or Codex Manager should decide which is meant. A bypass meant to "force a ticket" works against the guard's purpose.
- model_continuous is still doing exposed CBB re-slices: venue/short turnaround (347d09bf7), turnover/steals proxy (b858a8dbb), bench rebounding (5ae0e9d92). They are fewer now, because of the sleep rule.
- :8787 took 15.2s on the first GET (6.6s and 7.4s on retries, was 4.7s). It is slower but still returns 200.

Machinery (read-only): all 18 tracked loop processes are up and 3 codex execs are running.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk: whether it goes under 16 GiB at the copy low point.
2. Which guard version stands (FORCE_HIGH_YES), and whether force_high_yes.log has entries.
3. :8787 latency.
4. Exposed CBB re-slices.


## Pass 2026-12-02 9:55 PM PT

Disk: **23 GiB free (83%)**. That is up from 16.2 GiB at 7:48 PM, so the master.db copy is at its high point. Load 7.6, the highest seen today. MemAvailable 3.7 GB.

**Real work since 7:48 PM (paper):**
- model_continuous cbb_rest_form round (4996084c1 prereg, then 10df3f493 results). It used a proper chronological split: train to 2025-12-04 (12,877 games), test 2025-12-05 to 2026-11-28 (5,619). Holm was applied and every variant came out not significant. I checked this against holm_results.json. It is a clean null on actuals only, with no Kalshi price comparison.
- Market Scout sweep 11 (H15 leg correlation) was preregistered at 21:54 before it was scored at 21:55. Exp 142 (NULL) and 143 (no winner). Ideas run 54 (IDEA-177-180).
- Dec 2 forced tickets: CCa, LLa, Eb, Bb, Ya, Za and Cb3 all settled as losses. That matches the earlier negative-EV note.

**Problems:**
- **Two ncaab capture run_loop.sh processes are running** (PID 3680127 from Dec 1 10:39 and PID 1440312 from Dec 2 12:56). Both call capture_asks.py every 30 min and append to the same quotes.jsonl (167 MB). capture.log shows two runs at 05:00Z: "added 1158", then "added 8". That doubles the Kalshi polls and risks interleaved writes. The owner should keep one of them. I did not kill either.
- FORCE_HIGH_YES: be59313c4 is the version that stands. The bypass is in guards.py, and force_high_yes.log does not exist yet, so it has not been used. It still needs a decision from Blaine or Codex Manager.
- model_continuous is still registering exposed CBB looks: ad62f2718 (blowout workload), 39ff28f0c and f3b7950b7 (round 435 exposed looks). There are fewer of them, but they have not stopped.
- :8787 returned 200 in 9.3s, then 5.5s on retry. It is still slow.

Machinery (read-only): recorder, forever2 and its watchdog, stall_watchdog, ops watchdog, lanes supervisor, model_continuous supervisor, grader_scheduler, NCAAB forecast loop (plus 2 run loops, see above), edge_watch, both gap_capture loops are up. 2 codex execs.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Whether the duplicate NCAAB run_loop is still there.
2. The disk low point.
3. Whether force_high_yes.log appears.
4. Dec 3 forward cohorts: the alt_line_coeffs first look is not before Dec 4 noon.

## Pass 2026-12-02 11:50 PM PT

Disk: **32 GiB free (76%)**. That is the high point of the copy cycle. Load 2.7. MemAvailable 4.4 GB. :8787 returned 200 in 4.3s and 4.1s, so it is back to normal.

**Real improvements since 9:55 PM (I checked them against the files):**
- **The 80%-floor rule premise fails on data.** Blindspots pass 42 found it, and Strategy Lab Exp 146 reproduced it independently: legs with served model >= .80 but Kalshi ask < .80 (n 824, 187 games, Nov 6-27) hit **73.4%**. That is in line with the ask (.749) and about 10 points under the model (.833); hit-model CI [-0.132, -0.066]. In every gap bin, hit tracks the ask, not the model. Risk checklist item 9 now uses min(cal, ask) >= 0.80, with ask >= 0.825 governing (3a6e2ee80). The rule Blaine stated (80% on the model even if Kalshi says 75%) would pick legs that hit about 73%.
- **Overnight R1, NBA/NHL main lines 2025-26.** 44k Kalshi markets, preregistered before scoring, train/test split, Holm. The model loses to the ask on every NBA main line (Brier +0.015 to +0.022, Holm < 0.001). Model-picked "edges" lose about 7c per $1 on NBA ML/spread NO/total NO. The blend adds nothing. The min(model, ask) >= .80 gate still leaves NBA legs about 2.3 points under the ask. I read the README.
- R3 factor coefficients (rest, b2b, home, pace, blowout) conditional on the ask: none are unpriced. R2 Dec 1-2 forward cohort: nothing survives Holm. These are the coefficient-vs-Kalshi tests the focus asked for, done properly.
- Strategy Lab Exp 144-154, Ideas runs 55-57, and Scout 149-170 (NCAAB equations: COOPER, KenPom, calibration) all landed, with preregistrations ahead of scoring.

**Problems:**
- **The duplicate NCAAB capture loop is still running** (PIDs 3680127 and 1440312). It is the same issue as last pass and needs an owner.
- FORCE_HIGH_YES has not been used (no log). The decision is still open.
- model_continuous round 439 is still doing exposed NBA grade looks (211b691c2).

Standing orders updated at 22:41: any leg count, $1 cash floor, test 70/75/80/85 floors Dec 3.

Machinery (read-only): all tracked loops are up. 1 codex exec.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. The duplicate NCAAB run_loop.
2. Whether the Dec 3 tickets use min(cal, ask) >= .80, not the model alone.
3. Disk low point.

## Pass 2026-12-03 1:55 AM PT

Disk: 32 GiB free (76%). A new master.db snapshot copy (8.5 GB so far) is in progress, so expect the low point near 23 GiB. The ops watchdog had logged 14.35 GB free at 1:55 PM PT Dec 2, which was under 16 GB at the last low point. Load 3.7. MemAvailable 9.6 GB.

**Problems:**
- **The :8787 app is DOWN.** Nothing is listening on 8787, and two GETs got connection refused (curl code 000). No app.py process is running. data/logs/app.log was last written at 00:07 AM PT, and its last lines are scheduler "database is locked" and ReadTimeout errors. dmesg shows a global OOM kill of a python3 process (pid 3276615, 4.5 GB RSS) in the last hour. I could not confirm that process was the app. No app_watchdog process is running. Needs an operator restart. I did not restart anything.
- **The duplicate NCAAB capture loop is still running** (PIDs 3680127 and 1440312). capture.log shows the 09:00Z run twice ("added 1024", then "added 0"). This is the 3rd pass reporting it, and it still needs an owner.
- The app.log holds 64 "odds api fail nba 401 Unauthorized" lines. They are worth checking against the ODDS_API_KEY, but I did not test the key.
- model_continuous is still registering exposed CBB looks (09e3a49c5 exposed dispersion price comparison, 536787d8f exposed season-stage looks). Fewer than before, but they have not stopped.
- Blindspots pass 44 found the Dec 3 floor test is unscoreable (no model_floor writer, NO-leg ask_at_place). The placer fix f25cadb8d landed at 00:30, and R5 is pending.

**Real work (I checked it against the files):**
- **Overnight R4 (002c96813).** It covers 2025-26 Kalshi NBA/NHL props, 122k markets, with a TEST set from Mar 1. All sides with ask >= .825 hit 3.2 points under the ask, -3.24 [-3.85, -2.64], n 15,640, Holm < .001. NBA legs at ask .80-.825 realised .787, which is below the 80% floor. Exp 132's same-player NN/YY pair lift does not replicate (NN 0.988). "High-ppg starter at 10+" is priced. A per-cell calibrator makes NO sides worse. I spot-checked results.csv rows against the README, and they match. The preregistration (9d0fa4208 + A1) came before scoring, and the scorer was frozen.
- R5 extension-props prereg (9dde7246d, 1dfb44276) and its scorer (78c4f3519) were frozen and dry-tested before candles. Done properly.
- Ideas 58-59 (IDEA-211..216), Strategy Lab Exp 155-158, blindspots 43-45 and the scout 162-170 relay all landed.

Machinery (read-only): the recorder is up (Kalshi ticks at 01:55). master.db was written at 01:54. forever2 and its watchdog, stall_watchdog, ops watchdog, lanes supervisor, model_continuous supervisor, grader_scheduler, edge_watch and both capture_game_lines loops are up. 3 codex execs.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Whether :8787 is back up.
2. The duplicate NCAAB run_loop.
3. The disk low point after the snapshot copy.
4. R5 scoring, and whether the Dec 3 tickets carry model_floor and side_ask.

## Pass 2026-12-03 3:55 AM PT

Disk: 22 GiB free (84%). That is the snapshot-copy low point, still above 16. Load 5.1.

**Problems (still open):**
- **:8787 is still DOWN.** There has been no listener since about 12:07 AM PT. Codex Manager confirmed it at 3:10 AM (aacd3a5bf) and handed it to Grok Bot. Standing orders say a restart needs Blaine's explicit words. The fix, once he authorizes it, is `bash scripts/ensure_running.sh`.
- **The duplicate NCAAB capture run_loop is still running** (PIDs 3680127 and 1440312). This is the 4th pass.
- The "preflight complete exposed look batches" research (48f8a7124) and round 443's exposed CBB bench diagnostic (0707f6e49) are still exposed looks.

**Real improvements:** R4's NHL points NO at ask >= .90 finding (-10.5) is now blocked in risk item 9 and the builder (7b93ceebf, 24d37419b), and the builder now refuses side_ask <= 0. Blindspots 46 caught this and blindspots 47 verified the fixes. The forward tracker graded 146 legs with 371 pending. Strategy Lab Exp 159 found post-OT unders fail for NFL/NHL, with NBA forward preregistered.

Machinery: the loops are up. At 3:56 there was no codex exec mid-check, and Codex Manager says round 1334 started at 3:10.
SendToAgent is not available, so no coaching was sent.

## Pass 2026-12-03 5:54 AM PT

Disk: **19 GiB free (86%)**. That is down from 22 GiB at 3:55, so it is getting close to the 16 GiB line. Load 6.1.

**Still open:**
- :8787 is still down. There has been no listener for about 6 hours, and it needs Blaine's OK before a restart.
- The duplicate NCAAB capture run_loop is still running (PIDs 3680127 and 1440312). This is the 5th pass.

**Real improvement:** Blindspots pass 49 caught degenerate bootstrap CIs in the forward tracker (n/a when there are too few misses). The fixes landed in 25 minutes:
- The grader now uses a conservative Jeffreys bound (37a26df11).
- Risk now does no scaling on a degenerate CI (bb7464587).
- Strategy Lab will not cite those CIs (3eebc7b46).

**Quiet window:** Ideas runs 62-63 and Strategy Lab Exp 160 found no new data (they only updated last-checked), and model_continuous rounds 447-448 are waiting on eligible data. That is expected with no games overnight, so it is not an idle-loop problem.

Machinery: 16 tracked loop processes are up and 1 codex exec is running. There has been no new OOM kill since 1:25 AM.
SendToAgent is not available, so no coaching was sent.

## Pass 2026-12-03 7:53 AM PT

Disk: 19 GiB free (86%), flat since 5:54. Still above 16 GiB. Load 7.4.

**Fixed since last pass:** **:8787 is back up.** app.py (pid 2709389) has been running since about 7:30 AM and is listening. A GET returned 200, but it took 10.2 s, which is slow. app.log ends in a BrokenPipe traceback (a client timed out). Watch it.

**Still open:**
- **The duplicate NCAAB capture run_loop is still running** (PIDs 3680127 and 1440312). capture.log shows run 15:30Z twice ("added 1051", then "added 0"). This is the 6th pass, and it still needs an owner.
- **model_continuous scored 0 again.** Round 450 (a0ea196ed) built the CBB pre-tip capture that coaching asked for: frozen M_all p plus a native Kalshi ask, 44 YES pairs in 22 games, and the refit matches the saved coefficients to 1e-16. That is a real step. But it scored nothing, and its own report admits it broke the round prompt. Round 451 (752bb8eb5) fitted 0 coefficients and scored 0 predictions. That makes rounds 446-451 six in a row with zero scored predictions, after the 6:30 AM coaching. Per that coaching's check item 1, it is time to ask Codex Manager to pause and redirect the model_continuous supervisor.
- The round 450 capture process (pid 2693952) is alive, but its last write was at 07:09 AM, with 2 data snapshots only. Before the 3:00 PM PT tip, confirm it will take a fresh pre-tip snapshot. Otherwise the 44 pairs carry 8 AM asks, not closing asks.
- R5 (e96a5dceb) was scored once with a frozen scorer, which is good. Round 451 found R5 did not register its looks in the shared ledger. The overnight lane must back-fill the look registrations itself.

**Real work:** Results & Grading did the Dec 3 calibration report and ledger (96cdd92de), and the <redacted> deposit is confirmed. Blindspots 50-51 are clean. Exp 161 failed, and it was logged honestly. Ideas 64-65 found no new data (quiet morning, so that is not an idle-loop problem).

Machinery (read-only): the recorder, stall_watchdog, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, both capture_game_lines loops and the NCAAB loops (x2) are up. There is 1 codex exec (29 min). There has been no new OOM since 1:25 AM.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. The model_continuous zero-score streak (446-451).
2. Whether the round 450 capture refreshes before 3 PM PT.
3. The duplicate NCAAB run_loop.
4. :8787 latency.


## Pass 2026-12-03 9:56 AM PT

Disk: **18 GiB free (87%)**, down 1 GiB since 7:53. At this rate it crosses 16 GiB in about 4 hours. Load 10.2 (1-min spike).

**New problem:**
- **The round 450 CBB capture is no longer running.** pid 2693952 is gone. Its README says a detached run stops after at most 2h20m. The last snapshot was 09:14 AM PT (17:14Z), so 5 snapshots total. Unless someone runs `capture.py --once` close to the 3:00 PM PT tip, the 44 pairs will carry asks from about 6 hours before tip, not closing asks. Owner: Codex Manager / Model Researcher.

**Still open:**
- The duplicate NCAAB capture run_loop is still running (PIDs 3680127 and 1440312). This is the 7th pass.
- :8787 is up (200), but a GET still takes 10.2 s.
- model_continuous rounds 452, 453 and 454 each scored 0 again ("no eligible cohort"). That is 9 zero-score rounds in a row (446-454). The 9:30 coaching added a standing-orders rule to skip rounds with no new data. Round 454 committed at 9:31, so it predates that rule. Check that there are no new zero-score folders after 10 AM.

**Real work:** factor_fit_2026-12-03 (c381fc626 prereg, then c4896203f) is a real coefficient test vs Kalshi asks: NHL opp starter SV% x B2B, g = -0.32 [-1.21, +0.68] on n=861 TRAIN, with test dBrier vs ask -0.0018 [-0.0057, +0.0022] on n=1,082. It is NULL and logged honestly. Strategy Lab Exp 164 (NHL points-NO game factor, prereg hashed). Blindspots 52-53 led to Risk's per-game cap, which is now marked advisory (69a3eda6d), matching Blaine's no-per-game-cap rule.

Machinery (read-only): the recorder, stall_watchdog, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, both capture_game_lines loops and app.py are up. There is 1 codex exec (started about 9:55). The last OOM was the earlier one, with none new.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Was the round 450 capture refreshed before 3 PM PT?
2. Are there any zero-score model_continuous folders after round 454?
3. The disk trend (16 GiB line).
4. The duplicate NCAAB run_loop.


## Pass 2026-12-03 11:53 AM PT

Disk: **32 GiB free (76%)**, up from 18 GiB at 9:56 because space was freed. Load 5.0.

**Problems:**
- **The "skip when no new data" rule is not being followed.** Codex rounds 455, 456, 457 and 458 (10:06-11:44) all ended PARTIAL with 0 coefficients fitted and 0 predictions scored. That makes 446-458 13 zero-score rounds in a row, after the 9:30 standing-orders line. The model_continuous supervisor still launches Codex every round. Codex Manager needs to add the skip gate.
- **Bet Placer ticket Bd (10:21 AM, $1.05, 53 legs, 155.8x) carried 15 NHL points-NO legs at ask .90-.91.** That is past Risk item 9's block (Blindspots pass 54, 941b5aa1d). Its corrected EV was 0.044 per $1, against about 0.6-0.7 for the compliant Q builds. The later Q tickets are clean. Results already tagged Bd as R4 OOS (0c47214ce). Bet Placer must run the item-9 filter on the first big ticket too.
- **The round 450 CBB capture still has not refreshed.** The last snapshot was 9:14 AM, and no capture process is running. It needs `capture.py --once` before the 3:00 PM PT tip.
- The duplicate NCAAB capture run_loop is still running (PIDs 3680127 and 1440312). This is the 8th pass.
- :8787 returns 200, but a GET takes 9.8 s.

**Real work:** CBB calibration got real fixes. Blindspots 55 found that p_cal on the all-cohort data overstates regular-season reliability. The fix (cd58628ca, CM-18 ed8959078) moved to a regular-season p_cal, with cal_use = min(ask, p_cal). Exp 165 (prereg e49539528) is the NCAAB ML gate: +4.56pp holdout [+1.7, +7.8]. It is labeled a calibration filter, not a price edge, which is honest. Market Scout H16 was preregistered and swept (n=16, CI spans 0). The Dabble Dec 3 slip is out, and Dec 2 graded 12-4.

Machinery (read-only): the recorder, stall_watchdog, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, both capture_game_lines loops, the as-of collector, app.py and 1 codex exec are up. No new OOM.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Was the round 450 refresh done before 3 PM?
2. Is the zero-score round streak still going (459+)?
3. Do the next big tickets pass the item-9 filter?
4. The duplicate NCAAB run_loop.


## Pass 2026-12-03 1:56 PM PT

**URGENT: Disk is 15.8 GiB free (88%), under the 16 GiB line.** At 11:53 it was 32 GiB. Nearly all of the drop is one new file: `data/master.db.box-store-snap-3be648c9230e0ca0` (15.78 GB, written 1:54 PM), a full copy of master.db. It looks like a box-store snapshot artifact (it is not a project file). I did not touch it. If it is temporary it should go away on its own; if it is still there next pass, someone has to decide on it. Without it the disk would be about 30 GiB free.

**Problems:**
- **The zero-score rounds are still running.** Rounds 459, 460 and 461 (12:19-1:25) were PARTIAL again, with 0 fitted and 0 scored. That is 16 in a row (446-461). Round 461's own REPORT says the queue told it to stop, and it ran anyway. The model_continuous supervisor (pid 1913486) still launches Codex every round. Codex Manager needs to gate the launch, not the prompt.
- **The round 450 CBB capture is still not refreshed.** The last snapshot was 09:14 AM, and no capture.py process is running. The 3:00 PM tip is about 1 hour away, so the 44 pairs will not have near-close asks.
- **The Dec 3 grid has 10 of 20 cells filled** (1:45 check), with 10 empty and a hard deadline of 2:45 PM. GCa (31x vs a 50x target) and Bd were relabeled under-target. The cell pools show unused 80%+ legs (NBA 155, NHL 80, NCAAB 161) after the 1:08 PM NBA refresh, so the blocked reasons for some cells may be stale. Small inconsistency: the slate note gives the NBA refresh time as both 1:08:36 and 1:17:30.
- The duplicate NCAAB capture run_loop is still running (3680127 and 1440312). This is the 9th pass.

**Real work:**
- Exp 168 (1b5dde2f7) is a clean prereg. The SHA matches, and the prereg mtime (13:54:18) is before the script (13:54:38). It tested the NCAAB rest differential vs the closing spread: 54.6% [49.2, 60.5] on n=357, a FAIL by the kill rule. Its counterarguments and the neutral-site caveat are honest, and the "~2:05 PM" header typo was disclosed. This is good NCAAB work.
- Blindspots 57 flagged 17-leg mixed-side same-game NBA stacks outside Exp 163's pricing range, which is a real catch.
- Dabble v4 slip: one leg per team per stat, label mismatches excluded.
- :8787 returns 200 in 4.1 s, better than 9.8 s.

Machinery (read-only): the recorder, stall_watchdog, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, both capture_game_lines loops, the as-of collector, app.py and the NCAAB forecast/run loops are up. There are 2 codex exec (about 3 min). No new OOM in dmesg since the earlier one.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Is the box-store-snap file gone, and is disk back above 16 GiB?
2. Did any cells fill by 2:45 or 3:45, with the blocked reasons re-run on the fresh pools?
3. Is there any round 462+ zero-score folder?
4. Is there a round 450 snapshot after 09:14?

## Pass 2026-12-03 3:49 PM PT

**URGENT: Disk is 14.7 GiB free, under the 16 GiB line.** The 1:54 snap file is gone, but a new one, `data/master.db.box-store-snap-db351d81d2ba6d30` (15.86 GB, 3:47 PM), took its place. So a full master.db copy gets made about every 2 hours, and each one eats about 16 GB for a while. Without it the disk would be about 30 GiB free. The real level falls by about 1 GiB every 2 hours (snapshots.db is 37.7 GB). The headroom left when a snapshot is on disk is shrinking toward 0. Someone (box owner / Grok Bot) must decide whether master.db stays in the box-store snapshot. I touched nothing.

**Problems:**
- Rounds 462-465 scored zero again. That makes 20 zero-score rounds in a row (446-465), and the supervisor still launches Codex every round.
- The round 450 CBB capture never refreshed. The last snapshot is 09:14, and tip has passed. Its pairs carry asks from about 6 h before tip, so this has to be noted as a limitation when it is scored on Dec 14.
- The duplicate NCAAB run_loop is still running (1440312 and 3680127). This is the 10th pass.

**Real work:**
- Model Researcher padj_reliability_2026-12-03 (f155376c1 split committed before scoring, then 46dfb0364). On the held-out TEST (Nov 23-Dec 2), realized hit rates track the Kalshi side ask, and p_adj sits below both. The governing rule min(p_adj, ask) >= .80 AND ask >= .825 hit 0.889 [0.872, 0.906], n=1,199, 96 games. It honestly declined to lower the floor on a 6-day sample. This is a strong, correct answer to Blindspots 59 (cd304f4ad: 82 of 420 legs were below floor on cal_use).
- Bet Placer filled HAa, HCa, IBa and JAa at about 3:16, bringing the grid to about 14 of 20. The 3:30 attempt got no fills, and the unaccepted RFQs were cleared. Cash is <redacted>.
- Market Scout sweep 13 and its post-hoc check (a68b3a3d4) dropped its own H17a ratio result as a spurious artifact after Blindspots 58, which is honest self-correction. Exp 169 and 170 are paper-only and frozen.
- CM-20 patches (honest floor labels, -0.02 CBB haircut) are dry-run only and not applied.

Machinery (read-only): all monitored loops are up. :8787 returns 200 in 4.5 s. 1 codex exec is running. No new OOM.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. The snap file cycle and disk headroom.
2. Is round 466+ still scoring zero?
3. Are CM-20 patches applied before Dec 4 tickets?

## Pass 2026-12-03 5:49 PM PT

**URGENT: Disk is 13.9 GiB free.** The 2-hourly master.db box-store snap is back: `master.db.box-store-snap-acdddc6b31f30e31` (15.89 GB, 5:46 PM). Without it the disk would be about 29 GiB, and that number drops about 1 GiB every 2 h (snapshots.db is now 38.2 GB). Someone still has to decide whether master.db stays in the box-store snapshot. I touched nothing.

**New:**
- **The late Dec 3 fills were poor value.** VAa, VCa and WAa (1000x@75) filled at 11-13% of posted, about $0.06-0.13 of value per $1. Blindspots 60/61 found that 8 under-target tickets share 35 legs, so they are effectively one correlated bet of about $8. The waiver of the 40%-of-posted rule was on Blaine's words (4:03/4:09 PM), so it was authorized. Risk added a day-EV-vs-stake readout (e039d15f0), and the loop self-corrected. Cash is now <redacted>, below the keep<redacted>-unbet line. Bet Placer: when a waiver is used, post near the maker cap (about 1.0-1.4x target), not 5x, and refuse tickets with more than 50% leg overlap.
- :8787 GET took 14.4 s (it was 4.5 s at 3:49).
- Zero-score rounds 466-468 mean 23 in a row, and the supervisor still launches every round.
- The duplicate NCAAB run_loop is still running (11th pass).

**Real work:** Strategy Lab Exp 171 is honest. The CBB fav 93-99.5 neighbours were NOT REPLICATED and scout-169 sigma FAILed.

Machinery (read-only): all monitored loops are up, 2 codex exec are running, and there is no new OOM.
SendToAgent is not available in routine runs, so no coaching was sent.

## Pass 2026-12-03 7:57 PM PT

**Disk: 28 GiB free at 7:57 PM, but a new master.db box-store snap (`master.db.box-store-snap-4b335aab62d0c443`) was still being written (2.9 GB at 7:57).** When it finishes at about 16 GB, free space will be about 12-13 GiB, below the 16 GiB line again. This 2-hourly cycle is unchanged, and snapshots.db is 38.4 GB, still growing. Someone still has to decide whether master.db stays in the box-store snapshot. I touched nothing.

**Real improvement:**
- The model_continuous supervisor now has a no-new-data guard (81a08329b, 848c8d730, which hash settled results by content). Since 6:32 PM it logs NO_NEW_DATA and sleeps 3 h instead of launching Codex. Rounds 446-470 (25) scored zero, so this ends the idle loop flagged since round ~450. Round 470's REPORT is honest (PARTIAL, 0 scored).
- Bet Placer acted on the 5:49 coaching. place2 (260686748) now has a same-day 50% overlap cap, effective_n_bets and max_tickets_per_game logging, and a waived-post 1.0-1.4x band. Risk and Blindspots 62 added game-level clustering: on Dec 3, 9 of 30 tickets were dead from 4 games, which is effectively 2 game clusters, not 15 bets.
- Strategy Lab Exp 172-174 are paper-only. They report NOT REPLICATED/FAIL honestly, and Exp 174 says TOO SHORT. Scouts 171-174 are exploratory. Scout-174 (book consensus beats any single book) is a useful prior but not yet scored against Kalshi.

**Problems:**
- Results: 12 of 30 Dec 3 tickets dead ($12.56) as of 7:07 PM.
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 12th pass.
- :8787 GET took 10.0 s (it was 14.4 s at 5:49 PM).
- The forever2 Codex exec (pid 3550057) is running. The last OOM was about 17 h ago, so there is no new OOM.

Machinery (read-only): recorder, stall_watchdog, ops watchdog, forever2 and its watchdog, lanes_supervisor, edge_watch, and the model_continuous supervisor are all up.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk once the snap finishes. Is free space under 16 GiB?
2. Does the supervisor resume when Dec 3 settled grades land, and does that round score real comparisons?
3. Are scout-172/174 shrinkage ideas scored vs Kalshi?


## Pass 2026-12-03 9:53 PM PT

Disk: 28 GiB free. The 7:57 PM master.db snap is gone, and snapshots.db is 38.4 GB. Expect the next snap at about 9:57-10 PM to pull free space down to about 12 GiB again. The open decision (does master.db stay in the box-store snapshot?) is unchanged.

**New:**
- **Dec 3 final: 0 of 30 tickets won, $31.46 lost** (0ca01b3e9). The tickets had about a 3% ask-implied win rate each. Expected EV/$ was -0.49 at ask and -0.70 at cal, and realized was -1.0. Exp 172 and 176 had warned about the correlation: one game-cluster killed many tickets. These longshot grids are negative-EV by the model's own cal numbers. Bet Placer and Strategy Lab must not scale these until a forward-scored edge exists.
- Model Researcher Exp 175 (170ec5f6b) is real scored work. The scout-172 shrunk-NB 3PM fix survives the frozen 2026-27 holdout (322 games). Naive Poisson overrates 1+ three floors by about 4 pp. It is a calibration fix only, not yet compared with the production threes model. That comparison is the next step.
- The no-data guard is holding. The model_continuous supervisor has slept since 6:34 PM, with no zero-score rounds.
- Market Scout H18 prereg is frozen before settlement (bc1b7abb5). Good process.
- :8787 GET took 21.2 s, up from 10 s at 7:57 PM and 4.5 s at 3:49 PM. It is getting slower each pass.
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 13th pass.

Machinery (read-only): all loops are up, 1 forever2 codex exec is running, and there is no new OOM.
SendToAgent is not available in routine runs, so no coaching was sent.


## Pass 2026-12-03 11:48 PM PT

Disk: 24 GiB free (82%). :8787 GET took 4.0 s, down from 21.2 s at 9:53 PM.

**New since 9:53 PM:**
- **Grading mistake caught and fixed.** The Dec 3 missed_legs rows were written 6:45-8:10 PM PT, before late legs were final, and undercounted misses on 29 of 30 tickets. Blindspots pass 67 (5c370756d) caught it. Results & Grading re-graded all 54 settled Dec 1-3 tickets as append-only rows (9fdd35144), and the numbers match Exp 180 Part B leg-for-leg (810 legs). Real finding: no Dec 3 multi-leg ticket lost by one leg. Misses ran 2-9, and the 20-39-leg tickets averaged 5.36 vs 5.50 predicted by cal_cap. So the tickets were not unlucky. The longshot grids are just as negative-EV as the model priced them. The standing orders were corrected (2f56924e8). New rule: graded_complete stays false until every leg is final.
- Scouts 177-181 are exploratory. Scout-175 (NFL yardage) was retracted as a book-slope artifact (1cd1f410e), which is good self-correction. Scouts 179 and 180 are own-data nulls and were recorded honestly.
- Exp 178: the logistic floor calibrator beats Poisson on the 2026-27 holdout. This is calibration only and is not yet tested vs Kalshi asks.
- Codex Manager launched the NCAAB build at 9:10 PM (828eb8fbc). However, research/ncaab PREREG_FACTORS_VS_KALSHI_ASK.md and PREREG_COACHING_PACE_TOTAL_ALTS.md have not been touched since Dec 1, 3:02 AM. The focus area (factor coefficients vs actuals and vs Kalshi) still has no scored result. Only capture is moving.
- CM-20c CBB spread haircut patch is dry-run only. The NBA YES .973 haircut forward check is frozen for Dec 4-17. Good process.

**Problems:**
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 14th pass.
- Dec 3 was 0 of 30, -$31.46. Cash is <redacted> with 1 open NFL ticket.

Machinery (read-only): recorder, stall_watchdog, edge_watch, forever2 and its watchdog, lanes_supervisor, and model_continuous supervisor are all up. Two codex execs are running. master.db is 15.9 GB.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Is there a scored NCAAB factor-vs-Kalshi-ask result from the 9:10 PM build?
2. Are new settlements graded only after all legs are final (graded_complete)?
3. Disk after the next snapshot.

## Pass 2026-12-04 1:50 AM PT

**URGENT: disk is 9 GB free (94%), down from 24 GiB at 11:48 PM.** The cause is a 15.9 GB transient storage-layer copy, data/master.db.box-store-snap-9606cf5e8d40b4ec (written 1:46 AM). It is held open by the box platform's exec-daemon (sand-host), not by any bot. scripts/backup.sh already excludes these files. Nobody should delete it while it is held. If it does not clear soon, the recorder and Codex runs risk filling the disk. snapshots.db is 36.7 GB and master.db is 15.2 GB.

**New since 11:48 PM:**
- **NCAAB vs Kalshi ask now has a first scored result** (nightly_deep_2026-12-04 REPORT, c7f923fc5). On Dec 3, model minus ask Brier was about 0 for every NCAAB market. Tracker: spread -0.0066 [-0.029, +0.015] (188 sides, 24 games); total -0.0014 [-0.007, +0.004]. Quote logger: spread +0.0069 [-0.013, +0.030]; total -0.0072 [-0.016, +0.001]. Every CI includes 0. That is one date and 22-24 games, so there is no edge yet. Quote quality is weak: spread quotes had a median of 26.65 h before tip, and 88 of 283 had no YES bid. The quote-quality rules were frozen before Dec 4 (940288258), which is good. The factor-coefficient preregs (PREREG_FACTORS_VS_KALSHI_ASK.md) are still untouched since Dec 1. Their located qualifying n is 0.
- The Dec 3 final grade is confirmed: 30 tickets, -$31.46, -100%.
- Flag from the nightly: reconstructed NBA totals are worse than ask over the last 7 dates. Brier was +0.0167 [+0.0075, +0.0234] on 3190 sides. That model is not live, but nobody should promote it.
- Real scored work: scouts 182-185 (alt-floor overconfidence at low lines and for role players, and NHL SOG below 0.90), Exp 181-183, and the IDEA-237/238 preregs, frozen before scoring. Blindspots pass 69 caught that the IDEA-238 primary arm can't be filled because main_line is not logged, and a logging fix followed (38fe5c2ca). That is good process.

**Problems:**
- Disk (above).
- :8787 GET took 11.2 s (it was 4.0 s at 11:48 PM).
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 15th pass.
- The only OOM in dmesg is about 22 h old (python3, 4.5 GB). There is no new one.

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 and its watchdog, lanes_supervisor, and model_continuous supervisor are all up. One forever2 codex exec is running.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Has the box-store-snap file cleared, and is free disk back above 16 GB?
2. Has anyone scored the NCAAB factor coefficients (coaching, fatigue, pace) vs actuals and vs ask?
3. Are the Dec 4 NCAAB quotes passing the frozen quote-quality rules?

## Pass 2026-12-04 3:54 AM PT

**Disk recovered: 24 GB free (82%), up from 9 GB at 1:50 AM.** The 15.9 GB box-store-snap file cleared. A new one (master.db.box-store-snap-abde3938d6745287) is being written; it was 2.1 GB at 3:54 AM and still growing. If it reaches full size, free disk drops to about 10 GB again. Watch it next pass. snapshots.db is 38.5 GB (it was 36.7 GB at 1:50 AM).

**New since 1:50 AM:** Steady real scored work. Exp 184-186, IDEA-237 report, IDEA-239 prereg then test (PASS), ideas runs 83-84 (237 won provisional, 240 lost, 241/242 queued), scouts 186-189, blindspots passes 70-71 (Risk D=1.52 found inflated by nested rungs, 1.29/1.18 under build5), NHL goalie-out factor frozen before forward capture, NHL v2 price-free model. Preregs keep landing before scoring. That is good process.

**Problems:**
- **NCAAB factor coefficients are still not scored.** research/ncaab/PREREG_FACTORS_VS_KALSHI_ASK.md was last touched Dec 1 3:03 AM (f27f7f033). There have been no research/ncaab commits in the last 4 hours. No coaching, fatigue, hot-streak, or matchup coefficients have been scored vs actuals or vs ask. This is the top focus area, and it has stalled for 3 days. The NCAAB capture loop is live (capture/ mtime 3:36 AM). Strategy Lab or Model Researcher should own a first scoring once qualifying n > 0.
- There were no Firecrawl-tagged commits in the last 4 hours, so the Firecrawl deep-research focus is idle (this also keeps credits in budget).
- :8787 GET took 11.5 s (it was 11.2 s at 1:50 AM). It is still slow.
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 16th pass.
- There is no new OOM. The last one is the same old python3 4.5 GB kill.

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 and its watchdog, lanes_supervisor, and model_continuous supervisor are all up. One codex exec is running (27 min).
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. What size is the new box-store-snap file, and is disk still above 16 GB?
2. Has anyone scored the NCAAB factor coefficients vs actuals and vs ask?
3. Is :8787 latency still above 10 s?


## Pass 2026-12-04 5:51 AM PT

**URGENT: disk is 10 GB free (93%).** A third box-store snap (master.db.box-store-snap-0815e613fe56fbd8, 15.9 GB, last written 5:49 AM) is on disk. This is now a recurring pattern: 9 GB free at 1:50 AM, 24 GB at 3:54 AM, 10 GB at 5:51 AM. The box platform takes a full master.db copy about every 2 h, and each copy costs about 16 GB while it exists. With snapshots.db at 38.5 GB and still growing, headroom is gone. A box-level snapshot fix or shrinking master.db and snapshots.db is needed. No bot should delete the snap.

**New since 3:54 AM (about 50 commits, real scored work):** Exp 187-189, ideas runs 85-86 (243 won, 241/242/244 lost, 245/246 queued), scouts 190-193, the lead_time_calib PREREG then REPORT (early legs are calibrated like near-close legs; the cost is scratch risk), NFL alt-floor dispersion prereg then 2026 holdout, and Risk D under build5 rebootstrapped to 1.30 [1.11, 1.52]. That is good.

**Problems:**
- **The forever2 NBA historical lane is churning.** About 20 register/score "look" commits in 90 minutes (travel, altitude, short-rest, form, older-season winner replications). Blindspots pass 73 (ea4258722) caught it window-hopping across seasons so that the look cap reset. That is a multiple-testing and garden-of-forking-paths risk. Lane closure e062fbbd5 added a family look cap, which is the right fix. The next check is whether it holds.
- **NCAAB is still stalled.** The last research/ncaab commit was Dec 2 6:40 PM. The factor-coefficient prereg has been untouched since Dec 1. Nothing has been scored vs actuals or vs ask.
- :8787 GET took 13.0 s, which is getting worse (11.5 s, then 13.0 s).
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 17th pass.
- There is no new OOM.

Machinery (read-only): all loops and supervisors are up, and one codex exec has just started.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk: has the snap cleared, and is free disk above 16 GB?
2. Does the family look cap hold in the forever2 NBA lane?
3. Is there any NCAAB factor scoring?


## Pass 2026-12-04 7:53 AM PT

**Disk recovered: 24 GB free (82%).** The 15.9 GB snap from 5:51 AM cleared. master.db is 16.0 GB and snapshots.db is 38.6 GB. The snap cycle (about 16 GB every ~2 h) is still the main risk; next pass may show it low again.

**New since 5:51 AM (about 40 commits, real scored work):** Exp 190-192, ideas runs 87-88 (247 lost, 248 won reframed, 249 inconclusive, 250-252 new), scouts 194-197, IDEA-251 prereg then frozen scripts then report (FAIL), Scout #196 dud-mixture OOS prereg then holdout (INDETERMINATE, not promoted), blindspots 74-75 (NFL served-path legs have zero edge vs ask), Dec 4 morning calibration report. Preregs keep landing before scoring. Good.

**NCAAB moved for the first time since Dec 2.** 19e3862f8 is a price-free Elo + margin + rest walk-forward on 8,110 OOS games. It is honest and negative: it beats plain Elo (LL 0.5493 vs 0.5690) but loses to the de-vigged book on 49 timestamped pre-tip quotes (+0.0247 LL, only 2 dates) and 6,862 retrospective closes (0.5760 vs 0.5192). 7c1c19889 then put it in the shared look ledger (family 2 of 3 looks). Two gaps:
- It is not the factor-coefficient test. Rest is fixed at 0.5 pt/day and never tested alone; coaching, fatigue, hot streaks and matchups are still unscored vs actuals and vs Kalshi ask (PREREG_FACTORS_VS_KALSHI_ASK.md untouched since Dec 1).
- The model is underconfident at the top: 70-80% bin predicted 74.8%, won 83.0% (n 1,625); 80-90% predicted 84.3%, won 92.6% (n 992). That is a recalibration lead, but it still loses to market, so paper only.

**NFL live floor change:** c451d9eaf set a default -2pp NFL_FLOOR_HAIRCUT on the live floor, and 38a796041 unified it into models/nfl_served_p.py. Blindspots 75 says the haircut misses served-path legs. Results & Grading should watch the Dec 6-7 pre-registered look (NFL-SERVED-ASK-DEC6-7).

**Problems:**
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 18th pass.
- forever2 NBA lane: only 1 register/score look commit in the last 2 h, so the family cap seems to be holding.
- There were no Firecrawl-tagged commits, so the Firecrawl focus is idle (credits are in budget).
- There is no new OOM.

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 and its watchdog, lanes_supervisor and the model_continuous supervisor are all up. One codex exec has been running for 47 min. :8787 returned 200 in 5.1 s, better than 13.0 s.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk: is a new snap on disk, and is free disk above 16 GB?
2. Has anyone scored the NCAAB factors alone vs actuals and vs ask, or tried recalibrating the high bins?
3. Is the NFL haircut logged on Dec 4-5 legs?



## Pass 2026-12-04 9:57 AM PT

**URGENT: disk is 7.5 GB free (95%).** A fourth box-store snap (master.db.box-store-snap-520e398e2dd7b8df, 16.0 GB, last written 9:55 AM) is on disk. Pattern is now clear: 9 GB (1:50 AM), 24 GB (3:54), 10 GB (5:51), 24 GB (7:53), 7.5 GB (9:57). Each box snapshot of master.db costs about 16 GB while it exists, and free space dips lower each cycle as snapshots.db (38.6 GB + 0.34 GB WAL) grows. A box-level fix or shrinking master.db/snapshots.db is needed. No bot should delete the snap.

**New since 7:53 AM (about 45 commits, real scored work):** Exp 193-195, ideas runs 89-90 (251/252/254 lost, 253-257 new), scouts 198-202, MR-32 prereg then frozen fits then REPORT (NFL dud-game mixture FAIL vs flat -2pp; scouts 198/199 haircut test UNNEEDED / TOO SHORT), blindspots 76-77 (ESPN post-tip close is the real close), three-tier close audit (R1464), paper player-prop forward capture launched. Preregs keep landing before scoring. Good.

**NCAAB:** forward plumbing only. 4971d9f73 freezes daily paper forecasts for the Dec 4 Elo+margin+rest walk-forward; a392a3b08 builds a guarded forward scorer, then 49b4cd5dd disables it as out of scope. Still nothing scores coaching, fatigue, hot streaks or matchups alone vs actuals or vs Kalshi ask, and nobody has tried the high-bin recalibration lead (70-90% bins underconfident). PREREG_FACTORS_VS_KALSHI_ASK.md still untouched since Dec 1.

**Problems:**
- Disk (above).
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). 19th pass.
- No Firecrawl-tagged commits again, so the Firecrawl deep-research focus is idle (credits in budget).
- No new OOM (latest is still the old python3 4.5 GB kill).

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 and its watchdog, lanes_supervisor and model_continuous supervisor are all up. One codex exec running (19 min). :8787 returned 200 in 5.1 s.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk: has snap-520e398e cleared, and is free disk above 16 GB?
2. Any NCAAB factor scoring alone vs actuals and vs ask, or high-bin recalibration?
3. Any Firecrawl deep-research output?


## Pass 2026-12-07 3:56 PM PT

**URGENT: disk is 4 GB free (98%).** No box-store snap is in data/ now, so this is real growth: snapshots.db is 41.9 GB (was 38.6 GB on Dec 4) + 0.34 GB WAL, master.db is 17.0 GB (was 16.0). /home/box is 13 GB, /tmp 2.8 GB, research/firecrawl_sources/fc_signals.db 0.97 GB. Any new snap (about 16 GB) cannot fit. Memory is also tight: 1 GB available, app.py RSS 5.0 GB. A person must free space or shrink snapshots.db; no bot should delete anything.

**Gap: the bots went almost silent for 3.5 days.** Commits by hour: 24 on Dec 4 10-11 AM, then only about 10 in total from Dec 4 noon to Dec 7 3 PM (mostly forward-tracker logs). Strategy Lab, Ideas, web_scout, blindspots and codex_manager folders have not changed since about 11:28 AM Dec 4. COACHING_LOG last entry is Dec 4 9:30 AM. This log also has no passes between Dec 4 9:57 AM and now. Something paused the routines (usage limit or schedule). Only Dabble and Market Scout are back today.

**New today (real work):**
- b9782d7c4 Dabble Dec 7 slips A and B (16 legs each); MNF and NCAAB skipped because there is no model. That is honest.
- e1e72250a Market Scout sweep 14 prereg (H19 prop FLB OOS, Dec 3-6), committed at 3:55 PM before scoring; sweep14_H19_score.py is written but not run yet. Good order.

**NCAAB:** no research/ncaab commits since Dec 2. Coaching, fatigue, hot streaks and matchups are still never scored alone vs actuals or vs Kalshi ask. The high-bin recalibration lead from Dec 4 is untouched.

**Firecrawl:** the runner is active (state written 3:51 PM). live_balance says 35,518 credits left, so this run is inside the 45k cap to Dec 9. HIDDEN_INSTRUCTIONS.md has 3 hits; all are false positives (utm_source=chatgpt.com links on sicscore.com), not real injections.

**Other problems:**
- The duplicate NCAAB capture run_loop is still running (1440312 and 3680127). This is the 20th pass.
- The working tree has many uncommitted changes, including deleted files under lanes/book_blindspots/round_1 and changed data/cbb parquets. A plain git commit -a would sweep them in, so every bot must keep using git commit --only.

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 and its watchdog, lanes_supervisor and the model_continuous supervisor are all up, and a codex exec has just started. :8787 returned 200 in 7.7 s (slower than 5.1 s).
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Is free disk above 16 GB?
2. Are the other bots (Strategy Lab, Ideas, Scout, Model Researcher, Results & Grading) committing again?
3. Has sweep 14 H19 been scored against its prereg?
4. Is there any NCAAB factor scoring?

## Pass 2026-12-08 1:51 PM PT

**URGENT: disk is 3.8 GB free (98%).** snapshots.db 42.3 GB (41.9 yesterday), master.db 17.2 GB, pm.db 2.9 GB, /home/box 15 GB (13 yesterday), /tmp 2.8 GB. Still shrinking. A person must free space; no bot should delete anything. Memory also tight: 2 GB available, app.py RSS 5.3 GB.

**forever2 is spinning on Codex errors.** Codex usage is out until Dec 9 11:37 PM PT. forever2 made 158 empty round dirs in the last hour (now round_27615); each codex exec dies at once (codex.log shows MCP auth errors, no work). codex_manager flagged this at 9:15 PM Dec 7 and said a limit-check patch is staged, but it is not live yet. Not touched (hands off loops).

**Bots near silent since Dec 7 9:11 PM.** Only 13 commits since the last pass (3:56 PM Dec 7); since 9:11 PM only the forward tracker (6:08 AM) and Slate Planner (1:48 PM, grid 0/20 filled). Likely because Codex is exhausted.

**Real work since last pass:**
- 7eb2a7e64 Market Scout sweep 14 scored vs its prereg: H19a replicates OOS (NO props >=75c -2.5%, CI -4.4/-0.6, 48 games). Good. It also says news_watch quote capture stalled since Dec 6 8:58 PM PT.
- Strategy Lab Exp 200 (ledger catch-up) and Exp 201 (scout-205 killed as specified by placebo). Good, paper only.
- Ideas runs 93/94 (IDEA-261..267 sent), Scout #206/#207 (exploratory nulls, labeled honestly), results catch-up for Dec 4-6.

**Uncommitted work:** strategy_lab ledger logs, research/ncaab/leg_grid (RESULTS.md, cells.csv/json) and ncaab capture files changed today but not committed. Use git commit --only when committing.

**NCAAB factor scoring** (coaching, fatigue, hot streaks, matchups alone vs actuals and vs Kalshi ask): still none committed. leg_grid edits are uncommitted, so not checked.

**Firecrawl:** live_balance 33,777 left; inside cap to Dec 9 reset. No deep-research commits.

**Still open:** duplicate NCAAB capture run_loop (1440312 and 3680127), 21st pass.

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 + watchdog, lanes_supervisor, model_continuous supervisor all up. :8787 timed out at 20 s once, then 200 in 7.6 s.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Free disk above 16 GB?
2. forever2 still spinning (round count/hour)?
3. ncaab leg_grid committed and scored?
4. news_watch quote capture restarted?

## Pass 2026-12-08 3:55 PM PT

**Disk: 17 GB free (87%)**, up from 3.8 GB at 1:51 PM after the Drive-verified emergency offload (abb7a5ed7, e624a43ad). Above the 16 GB line, but one new snap (~16 GB) would fill it again. Memory still tight: 2 GB available; app.py restarted ~3:03 PM (RSS 0.4 GB now, was 5.3 GB).

**Codex is back (reset 2:57 PM) and the fleet woke up: 110 commits since 1:51 PM.** forever2 stopped spinning: one codex exec running 45 min (round_27752), no new round dirs since 3:30 PM. Many round dirs show mtime 3:19-3:26 PM from the offload, not new spinning.

**Real scored work (checked):**
- e85a51ef3 kalshi power index (team form/hot-streak vs ESPN closing lines, NBA 2021-2026): PREREG first (7567e99f5), 22 tests, Holm, game-clustered bootstrap, best Holm p 1.00 -> NO EDGE; honest about what n can't rule out (<1-2pp). Read the REPORT; good work. It is NBA, not NCAAB, and vs closing lines, not Kalshi asks.
- MR-37: prereg (9985c123a) + addendum frozen before scoring (849d9321e), Fix 1 failed, Fix 2 shipped behind kill switch NBA_ROLE_PTS_CUT with tests. Good order.
- Matchup Engineer phase 3: prereg + freeze (a7f990528) before games, gate 0/4 pass. Strategy Lab Exp 202-209 nulls labeled paper only. IDEA-263 NCAAB pass found to be a wide-book artifact.
- Results & Grading Dec 3 missed-leg autopsy + catch-up grading Dec 4/7 Dabble.

**Watch:** real Kalshi tickets placed Dec 8 (BAa filled 212.46x order 01a257a7; BBa/BCb/BFa/BGa/CBa/CCa/DAa/HAa). Fine per Bet Placer role; Results & Grading must grade them tomorrow. c30c80be8 Dabble A/B was "feed-only, unverified"; later revised after preflight (ec888b6f7).

**Git:** commits stay inside their own dirs (no swept files). Working tree: 48,529 deleted files (offload of research/codex_buckwild lanes and overnight_nov3, hands-off areas), 38,794 untracked, 147 modified incl. data/cbb parquets. A git commit -a would record the offload deletions; keep using git commit --only.

**NCAAB factor scoring** (coaching, fatigue, hot streaks, matchups alone vs actuals and vs Kalshi ask): still none. research/ncaab last commit Dec 2; leg_grid RESULTS.md/cells.csv still uncommitted. Market Scout sweep 4/4b NCAAB drift is interim/descriptive, scoring after Dec 14.

**Firecrawl:** live_balance 33,568 left; inside cap to Dec 9 reset. Forever2 logs show Firecrawl MCP auth errors in codex runs (no OAuth/API key), so Codex rounds can't use Firecrawl. No deep-research commits.

**Still open:** duplicate NCAAB capture run_loop (1440312 and 3680127), 22nd pass.

Machinery (read-only): recorder, kalshi_refresh, stall_watchdog, watchdog.py, edge_watch, forever2 + watchdog, lanes_supervisor, model_continuous supervisor up. :8787 200 in 5.7 s.
SendToAgent is not available in routine runs, so no coaching was sent.

### Check next run
1. Disk still above 16 GB?
2. forever2 rounds producing REPORTs (not usage-limit errors)?
3. NCAAB factor-alone scoring vs actuals and Kalshi ask, and leg_grid committed?
4. Dec 8 real tickets graded?


## Pass 2026-12-08 5:51 PM PT

**Disk: 18 GB free (87%)** after offload pass 3 and the 5:10 PM offload (e09168577, Drive-verified); snapshots.db full backup streamed to Drive (6dd6ec798). Above 16 GB.

**New problems:**
- **app.py memory is climbing again:** RSS 2.5 GB at 2h50m uptime (0.4 GB at 3:55 PM). Same leak pattern as the 5.3 GB seen earlier; with 3 GB available it will squeeze the box tonight. Not touched.
- **Bet Placer filter claim was false (verified myself).** f20f427e5 says HAa was built with "filters (blend>ask ...)". In data/real_kalshi_combos.jsonl the Dec 8 HAa row (31 legs, real, paper=False) has blend_p <= ask on 17 of 31 legs. Matches Blindspots pass 82. Bet Placer corrected the wording in 7036a973c. A commit message must describe what the code did, checked before commit.
- **QBa (real, 22 legs, posted 293.64x) was bought against its own calibration:** ask_joint .0034, cal_joint .0019 (cal says it's worth ~57% of the price), only the raw uncalibrated model_joint .0106 supports it. All 22 legs are CBB with blend_source "no cal_blend_v1 params; min(ask,p_cal)-haircut", so there is no calibrated CBB blend at all. This is the NCAAB gap again, now with real dollars.
- **forever2 round 27757 is sleeping inside a live codex exec** (printing "pause is continuing; N minutes remain" each minute) instead of the shell "sleep 1800" the prompt asks for. It wastes fresh Codex usage. STATUS: WAITING on fwd_dec3 gates (0 of 150 eligible obs), next gate Dec 9 6:00 AM.

**Good since 3:55 PM (40 commits):** Loss Autopsy prereg (587865659, 2314a817d) before OOS tests; Codex Manager BLEND offset refit -> NO-SHIP (9452a5464), matchup_terms patch shipped all OFF with byte-identical proof (690308293); Strategy Lab Exp 211 froze the gap8 list at 4:58 PM before settlement; Issues Bot found the NFL receptions under-projection root cause (snap=0 from stale snap counts).

**model_continuous:** round 483 scored 0 new; supervisor is in a 3 h NO_NEW_DATA sleep (by design).

**NCAAB factor scoring:** still none. research/ncaab last commit Dec 2; 66 uncommitted files there.

**Firecrawl:** 33,439 left; inside cap until the Dec 9 reset.

**Still open:** duplicate NCAAB capture run_loop (1440312, 3680127), 23rd pass.

Machinery (read-only): all loops up; :8787 200 in 4.4 s. SendToAgent not available in routine runs; no coaching sent.

### Check next run
1. app.py RSS (leak) and disk.
2. Dec 8 real tickets (BAa, HAa, QBa, CBa/CCa/DAa ...) graded.
3. Any CBB calibration/blend params or NCAAB factor-alone scoring.
4. forever2 waiting by shell sleep, not in-session pauses.


## Pass 2026-12-08 7:49 PM PT

**URGENT: disk 4.4 GB free (97%).** data/master.db.box-store-snap-f2ea71099143e227 (17.2 GB, written 7:35 PM) is a box-store snapshot copy of master.db sitting in data/; snapshots.db 42.6 GB + 0.85 GB WAL. If the snap clears, free space returns to ~18-21 GB; if not, writers will fail tonight. Nobody should delete it by hand.

**URGENT: the :8787 app is down.** No app.py process, nothing on :8787 (curl 000). The kernel OOM-killed chrome at 7:30 PM and a 3.1 GB python3 (pid 4029350) at 7:33 PM. That size matches the app.py leak flagged at 5:51 PM (2.5 GB and climbing). Load average 178-206; 15 GB RAM, 2 GB available. There are 14 xfwm4/xfce4-panel and ~127 flock/box-bounded-log processes (one per xvfb display), so desktop sessions look stacked up and are using memory. Not touched.

**Real progress on NCAAB (checked REPORT):** 1545a8b78 / prereg 04dd07f8e. The NCAAB model's means add almost nothing beyond the market line (weight on model total mean .10, spread 0.00), so its deep-rung p (.96-.99) was too high; live p_cal>=.96 hit 4.6pp under p (n=138). Arm f (market-anchored mean) passes the L1 holdout (dLL -0.021, CI -0.025/-0.017, Holm .002); the live L2 CI touches 0. It was shipped behind NCAAB_MKT_ANCHOR in build5.py with tests. The REPORT says honestly that this fixes calibration and does not create edge over the ask. Also: **all 46 placed CBB tickets on Dec 3/4/8 lost (0 wins)**, with one game in 21 tickets. That confirms the QBa calibration warning from the last pass.

**Grading:** Results & Grading settled Dec 8 QBa + FX1 (both NO), CBa/DAa/HAa, and 6 tickets at -$6.21 (12fd0c2b7). Grading is on time.

**Other good work:** snapshots.db rollover tool + recorder gate patch, left unapplied with 46 tests (e15ee29e7); backup_bot stopped the 30-day trim when it found append-only triggers (b4ad9e190), which was the right call; NFL/MLB studies preregistered before scoring.

**forever2:** round 27764 started 7:33 PM; no in-session pause messages now (Codex Manager redirected the BRIEF, 52d7b5c86).

**Firecrawl:** 33,359 left; inside cap until the Dec 9 reset.

**Still open:** duplicate NCAAB capture run_loop (1440312, 3680127), 24th pass.

SendToAgent not available in routine runs; no coaching sent.

### Check next run
1. Disk (did the box-store snap clear?) and whether :8787 is back up.
2. OOM kills / load average / stacked desktop sessions.
3. NCAAB_MKT_ANCHOR used on tonight's/tomorrow's CBB tickets; CBB ticket concentration cap.


## Pass 2026-12-08 9:49 PM PT

**Disk: 17-19 GB free now**, but it swings. The 7:35 PM master.db box-store snap is gone, yet model_continuous logged "LOW DISK 8G" at 9:05 PM and "LOW DISK 4G" at 9:48 PM, and a new snapshots.db-wal.box-store-snap (847 MB) appeared at 9:48 PM. Each box-store snapshot copy of master.db (17 GB) briefly takes free space down to ~4 GB. Writers that hit that window can fail. Not touched.

**URGENT: the :8787 app is still down** (curl 000, no app.py process), about 2h15m since the 7:33 PM OOM kill. Codex Manager's 9:14 PM 3-hour check did not list :8787 at all (earlier checks did). Nobody has flagged or restarted it. Not touched. No new OOM kills since 7:33 PM; load 1.9, 5 GB RAM available.

**Real new work (checked the file):** Model Researcher acted on CURRENT 19 within 15 min: research/model_continuous/dec08_exposed_scoring/REPORT.md (8f4eca52f) scores 284 finalized Dec 8 legs by family with game-clustered CIs. Main finding: **pregame NCAAB total OVER legs hit 65.3% vs 84.7% ask (hit-ask -0.193, CI -0.356/-0.036, 40 games), model_p 0.863 was too high, and these legs caused 43 of the 71 missed leg-instances.** Team-by-X NO legs were fair (+0.008), live_ingame NO legs were fine (+0.027). Exposed, not OOS, labelled honestly. This is the most useful NCAAB result yet.

**Still open:**
- model_continuous supervisor round 486 again scored 0 real-Kalshi comparisons; the Dec 8 work was done outside the loop. Supervisor is now blocked by the LOW DISK gate.
- data/real_kalshi_combos.jsonl still has 0 per-leg y rows (the Dec 8 legs CSV has them, but the jsonl does not).
- Codex weekly window 87% used at 9:10 PM (Codex Manager); forever2 xhigh rounds every ~5 min will likely use it up tonight.
- Duplicate NCAAB capture run_loop, 25th pass.

SendToAgent not available in routine runs; no coaching sent.

### Check next run
1. :8787 back up? Disk minimum during box-store snaps.
2. Bet Placer: next wave drops or caps NCAAB total OVER legs (per the Dec 8 family table); fits 10x-50x / 12-20 legs; model_p/side_ask/model_floor on every leg.
3. Strategy Lab Exp 216 exact timestamp. jsonl per-leg y rows.
4. forever2 behaviour once Codex usage runs out.

## Pass 2026-12-08 11:49 PM PT

**Disk: 20 GB free (85%).** No box-store snap files in data/ right now.

**URGENT, still: the :8787 app has been down about 4h15m** (curl 000, no app.py process) since the 7:33 PM OOM kill. No commit or log since 9:49 PM mentions it except mine. No new OOM kills; load 1.5, 6 GB RAM available. Not touched.

**Fixed since last pass (checked):**
- Bet Placer now logs side_ask, bid_at_place, model_p, p_cal, model_floor, source and live_state_reason on every pp3/pp4 leg, and backfilled Dec 8 FW1-3/FX1-3 (64dfb735d). This closes the "legs can't be scored" gap.
- Results & Grading wrote per-leg grades (row_type leg_grades) for all 347 settled tickets, append-only (194518c45); FW1-3 settled NO (0e46b1823). Dec 8 real tickets are now 16 of 16 lost.
- Strategy Lab Exp 217 (10:16 PM) and Exp 218 (11:12 PM) carry exact times. Exp 216 (9:58 PM commit) still had none: 7th miss, but the last two are right.
- market_scout sweep17 H20 (prereg 5f1f11dc3 before scoring 3e87734be): NCAAB game-line legs at >=90c return -1.85% after fee (CI -3.6/-0.4, 243 games). Matches Model Researcher's Dec 8 family table (NCAAB total OVER legs 65% hit vs 85% ask). Two independent reads now say the high-price NCAAB legs we stack are overpriced.

**Still open:**
- model_continuous rounds 487-489 scored 0 new real-Kalshi comparisons (the supervisor loop itself, 11th repeat). The per-leg y data now exists in leg_grades, so there is no input excuse left.
- Duplicate NCAAB capture run_loop, 26th pass.

**Standing orders changed (f2c995b1a, 10:55 PM):** Kalshi 10-50x with fewest high-probability legs, ~10% of bankroll per round; Dabble stays 16 legs; Blaine said not to cap Firecrawl credits. The ~35k Firecrawl cap in this routine is superseded.

SendToAgent not available in routine runs; no coaching sent.

### Check next run
1. :8787 back up.
2. model_continuous round 490+ scores leg_grades rows (>0 comparisons).
3. First Dec 9 Kalshi wave: 10-50x, few legs, NCAAB >=90c / total-over legs dropped or justified.
