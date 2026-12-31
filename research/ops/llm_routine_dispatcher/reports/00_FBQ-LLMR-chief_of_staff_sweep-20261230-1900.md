# Chief of Staff sweep — Wednesday, December 30, 2026, 1900 PT slot (failover)

**Original job:** `LLMR-chief_of_staff_sweep-20261230-1900` (Claude Architect queue) → dispatcher failover `00_FBQ-LLMR-chief_of_staff_sweep-20261230-1900.txt` (queued 19:00:36 PT) → this Freebuff research worker (`q11`; `q9` died earlier on `hours_exhausted`). **Observed** 19:20–19:26 PT. The target path did not exist and is not git-tracked (`git ls-files --error-unmatch` failed). **Previous report in this series:** `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-chief_of_staff_sweep-20261230-1300.md` (16:55 PT today) and `research/claude_architect/reports/llmr-chief_of_staff_sweep-20261230-0700.md` (07:11 PT today).

**Reference inputs read:** `research/chief_of_staff/OPEN_ITEMS.md` (header, CoS-099..114 entries and the 08:27–17:14 cut-off sweep entries), `research/chief_of_staff/STATE.md`, `research/chief_of_staff/SERGEANT_DECISIONS.md`, `research/ops/llm_routine_dispatcher/dispatch_ledger.jsonl`, `failover_status.json`, `heartbeat.json`, `state.json`, `failover_ledger.jsonl` tail, `failover_hold/`, all 9 `research/*/STATUS.md` files, `research/ops/FLEET_HEALTH.{json,md}`, `research/ops/PROGRESS_VELOCITY.{json,md}`, `research/daex_cloud/daex_247_state.json`, `research/gb200_zero_miss/supervisor_state.json`, `research/freebuff_runs/logs/nonstop_daemon.{log,state.json}`, `research/freebuff_runs/logs/opencode_usage.json`, `research/execution_audit/2026-12-30_afternoon_note.md` and morning note, `research/results_grading/preflight_audit_2026-12-30.md` and `leg_grades_summary.json`, `research/availability/2026-12-30.md` (Durant lines), `research/bugs/BUG_LOG.md` tail, `research/preflight/receipts/2026-12-30/D30_RERUN_*`, git log/status, `/proc/meminfo`, `df`, `uptime`. `TEAM_CHARTER.md` was not re-read in this run; carry-over items come from the two prior sweep reports named above.

**Method and limits:** file mtimes, git log/status, markdown/JSON/JSONL ledgers, `/proc/meminfo`, `df`, `uptime` only. No SQLite database was opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal`/`-shm`), no port 8787 call, no process table, no secrets or env vars, no messages, no restarts, no file edits outside this report, no bets or trading APIs, no git commit/push. Dec 27–30 results are forward/holdout and are quoted only from already-written grading/audit reports. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB. All fixes below are **proposals for owner-side action**, not changes made. Disk and RAM facts are internal only and are not for Blaine.

---

## 0. Executive summary

1. **Tonight's biggest live loss is known and already priced in: Kevin Durant is OUT (rest) on 5 placed D30_RERUN tickets ($12.49).** The 2:01 PM PT availability pass recorded Durant Out but wrote "New placed-ticket hits: none"; the 2:06 PM availability report and the 19:05 PT BUG-077 fix both confirm that `auto_pass.py` missed those 5 placed tickets (ledger-only `accept_fill` read vs `combo_fill`). The fix is live for the next pass (replay 0 → 5 hits), but the tickets were placed at 08:45–08:48 PT and the HOU@GS game tipped at 19:10 PT. This is a pre-known likely loss of **$12.49** (5 × $2.50), not a near-miss. The inverse side (NO on Durant 2+ rebounds) would have cashed all 5.
2. **CoS-112 is still unfixed, about 4 hours past its 3:25 PM PT ladder deadline.** `research/live_snipe/mandatory_model_gate.py` is clean in git (last touched by GB-216 at 16:57, which only added NBA rare-stat props and teammates props), and has no `min(builder cal_p, gate p)` rule; no BUG_LOG entry for CoS-112. The gate still checks `recal_p = min(model_p, forward curve)` only.
3. **The NCAAB sharp-bias gate (pass 187 / D5) is still not in code.** No commit after 15:32 (`328e94187`) addresses it. Blindspots pass 187 found NCAAB `cal_gb200` above the 35-book no-vig consensus on **18 of 19** Dec 30 NCAAB legs (median **+3.82pp**, ≈1.36x ticket overstatement at 8 NCAAB legs, 1.84x at 16); the 7pp two-sided sharp gate and the sharp trim caught 0 of it.
4. **Bugs shipped four useful fixes at 19:04–19:09.** BUG-077 (injury auto-pass reads `combo_fill`, prewarm pool and rungs; 16/16 tests), BUG-078 (0.85 floor aligned in prewarm, requote, news-latency; 26/26 tests; news-latency shadow needs an Issues restart), BUG-079 (validator allows NCAAB + NCAAF spreads/totals by default; 64/64 tests), and a DAEX lane key-refusal cooldown. These are real progress, but none touch CoS-112 or the NCAAB sharp gate.
5. **Booking state as of the 6:08 PM PT grading check: cash <redacted>, 17 open, 3 settled lost (−$7.4937).** Dec 30 execution: 17 fills / $42.47 staked through the 2:54 PM audit, median fill/fair **0.838** (6/17 ≥ 0.85), **$7.73** EV given up vs posted, grid **0/20 filled**; four PM ladder fills ($10) placed 15:37–15:40 bring the open count to 17 but are not yet in the execution-audit fill/fair note (last run 14:54).
6. **Measured per-leg accuracy is 85.0% decided (20,252 / 23,821) on the pooled `leg_grades_summary.json` (17:30 PT, 24,067 legs).** The 0.80+ calibrated bands are at 88.5–89.2% (75%+ main-line target met on this pooled sample); the weak spot is the 0.70–0.75 band at **49.1%** (114/232). Ticket-level wins still do not follow because of correlated legs, maker fill cuts, and the NCAAB bias above.
7. **Computing is producing, but two lanes are idle and one loop is stuck in a one-minute retry.** Agent37 is busy (17 jobs, $97.02 balance, 5 artifacts/1h, last 18:42) and Runpod is reachable again (`job_running procs=1`, latest artifact 2 min). DAEX has been idle since 16:24 (all 5 lanes in key-refusal cooldown, 8 errors/1h). Claude CLI is paused by Blaine's order through Jan 6 01:00 PT; 23 Duet briefs are unverified. DeepSeek is at its 12/12 daily cap and the dispatcher retries `CLA-843` every ~60 s (`daily_cap_reached`; 1,173 lines in `failover_ledger.jsonl`; 36 briefs pending).
8. **Docs and slots are still behind.** `STATE.md` is Dec 15; the `OPEN_ITEMS.md` table still stops at CoS-010; only 4 of 9 team `STATUS.md` files were updated today; `data_guardian/FRESHNESS.md` is Dec 26. Today's `failover_hold/` still holds 20 stale brief files including 7 slot drafts; 4 of today's morning slot reports (0615, 0830, 0900, 1000) have no file in the dispatcher `reports/` directory. `EXPLORATION_LOG.md` is no longer empty (2,898 bytes, 07:17 PT) — that flag is cleared.

---

## 1. What is running vs stalled (ages at ~19:21–19:25 PT)

### 1a. Control plane and dispatcher

| Loop | Evidence (mtime) | Age | Verdict |
|---|---|---:|---|
| LLM-routine dispatcher | `heartbeat.json` 19:24:03 (pid 1211650, `mem_avail_mib` 2947); `state.json` 19:20:01; `failover_status.json` 19:19:01; `dispatcher.log` 19:20 | 0–1 m | **RUNNING** (note: `FLEET_HEALTH` lists pid 1359377 for the same daemon — see B9) |
| Fleet supervisor | `ops/FLEET_HEALTH.json` 19:21:15 (cycle 1357, 120 s) | 0 m | **RUNNING**; 32 GREEN, 1 DEAD_BACKOFF (`freebuff_nonstop_daemon`) |
| Progress velocity | `ops/PROGRESS_VELOCITY.json` 19:17:26 | 4 m | **RUNNING** (labels wrong, see B9) |
| Freebuff nonstop daemon | `logs/nonstop_daemon.log` 19:19:37: active **5/7** (incl. this sweep `q11`), research 4/6, `queue_pending=13`, `P1_remaining=['fs_nhl(timeout)']`; `state.json` 19:19:01 | 0–1 m | **PRODUCING, CHURNING** — restarted **6 times** since 17:51 (17:51, 18:07, 18:22, 18:39, 18:52, 19:09) off a stale `q9` `hours_exhausted` status file whose `backoff_until` is Dec 29 19:41 PT |
| OpenCode daemon | FLEET_HEALTH GREEN, heartbeat 1.4 m; `opencode_usage.json` 19:20:22; one session running (`FBQ-988`), weekly 79% / monthly 93%, pacing/budget hold | 0–1 m | **RUNNING** (budget-constrained) |
| DAEX 24/7 daemon | `daex_247_state.json` 19:19:59, daemon log 19:19:50; all 5 lanes `current=null` in cooldown; FLEET `errors_last_hour=8`; last artifact 16:24 | 0–1 m (state) / ~3 h (output) | **ALIVE BUT IDLE**; lane cooldown fix `1eda5023d` landed 19:04, not yet producing |
| Agent37 24/7 daemon | FLEET_HEALTH GREEN, state 19:21:11; balance **<redacted>**, busy **17**, `PROGRESS_VELOCITY` PRODUCING (5 artifacts/1h, last 18:42) | 0 m | **RUNNING / PRODUCING** |
| Runpod pod | FLEET `runpod_health`: reachable, `job_running procs=1`, checked 19:21:14 | 0 m | **RUNNING** (CoS-111 routing still sends GB-200 budget to Agent37: state `action="budget_routed_to_agent37"`) |
| GB-200 zero-miss supervisor | `supervisor_state.json` 19:23:52; `supervisor.log` 16:24 (last launch); `outputs/agent37` 18:56; `outputs/runpod` 16:49 | 0 m (state) / 3 h (log) | **RUNNING**; last Runpod launch 16:17 (waves 361–376), last Agent37 enqueue 16:24 (waves 33–40, 264 jobs); `next_runpod_wave=377`, `next_agent37_wave=41`; no new wave launch for ~3 h |
| GB-175 paid-lane watchdog | FLEET GREEN, heartbeat 1.6 m; Agent37 `inverse_nearmiss_wave19` output 18:55; ledger 18:43 | 1–2 m | **RUNNING** |
| Claude drain + workers | paused by order (CB-6; plan-billed CLI paused through Jan 6 01:00 PT per Blaine's 16:32 instruction); `last_done_pt` 08:00:25; `queued=0`, `llm_pending=0`; replenisher no-op every ~10 min | ~11 h since output | **PAUSED BY ORDER**; 23 Duet briefs **UNVERIFIED** (no Duet completion on disk) |
| DeepSeek tier | `deepseek_usage_gb177.json`: 12 on Dec 29, **12/12** on Dec 30; runner returns `daily_cap_reached` every cycle | all day | **CAPPED**; 36 briefs in `deepseek_pending/`; dispatcher retries `CLA-843` every ~60 s (1,173 cap lines) |
| Results & Grading | `preflight_audit_2026-12-30.md` 18:24 (6:08 PM PT check); 3:07/4:07/5:08/6:08 checks present | ~1 h | **ON CADENCE**; 19:08 PM check not yet in the file at 19:25 — **WATCH** (about 15 min late) |
| Blindspots | `BLINDSPOTS.md` / pass 187 file 15:32 | ~3 h 53 m | **BEHIND PACE** (hourly routine; last pass 187) |

### 1b. Betting pipeline and pre-flight (as of 19:25 PT)

| Item | Evidence | Age | Verdict |
|---|---|---:|---|
| Placed/open book | 6:08 PM grading check (`preflight_audit_2026-12-30.md` last update): cash **<redacted>**, **17 open**, 3 settled lost (−$7.4937); Dec 29: 1W/35L, −$148.9960 | ~1 h 17 m | **STABLE, no new settlement** |
| D30_RERUN 5 tickets ($12.49) | Receipts in `preflight/receipts/2026-12-30/D30_RERUN_*`; all 5 orders include Kevin Durant YES 2+ rebounds (`KXNBAREBPROT`), Durant **OUT (rest)**, tip 19:10 PT; `availability/2026-12-30.md` lines 243–245 | Game started 19:10 | **KNOWN LIKELY LOSS** pending settlement; see B3 |
| Pre-Flight coverage | `REJECT_LOG.jsonl`: **0** entries dated Dec 30 (last Dec 23); 3 settled AM tickets **UNVERIFIED** (21 unverified checks); D30_RERUN receipts are 4× BLOCK + 1× UNVERIFIED (plus alternate UNVERIFIED copies) yet the orders were placed 08:45–08:48 | all day | **GAP**; see B5 and D8 |
| Execution audit note | `2026-12-30_afternoon_note.md` 14:54: 17 fills, $42.47, median fill/fair 0.838, 6/17 ≥ 0.85, EV given up $7.73, D30_MAX_1000X duplicate row still open | ~4 h 30 m | **STALE** — 4 PM ladder fills ($10, 15:37–15:40) not yet audited |
| CoS-112 gate fix | `mandatory_model_gate.py` clean in git, last commit `d99f89ae4` (GB-216, 16:57, rare props/teammates only); no `min(builder cal_p, gate p)`; no BUG_LOG entry | deadline 15:25 passed | **OVERDUE ~4 h** |
| NCAAB sharp-bias gate (pass 187 / D5) | No commit touching sharp-bias ticket gate after `328e94187` (15:32) | ~4 h | **NOT IMPLEMENTED** |
| Post-16:57 live-gate change | GB-216 (`d99f89ae4`, 16:57): calibrated NBA 2H/2Q/3Q/4Q and NCAAB 2H periods, NBA rare-stat props, teammates props with totals | ~2 h 25 m | **LIVE CHANGE**; ties to D1 (no Blaine yes on disk) |
| Dec 30 PM ladder fills | 4 receipts `D30_PM_LADDER_*` placed 15:37–15:40 (per availability report); cash dropped $168.00 → $158.01 | ~3 h 45 m | **PLACED, OPEN**; receipts marked FLAG, not in execution note |
| Research spine | New NO EDGE reports 17:57–19:20: FBQ-980/981/973/976/984/979/978; 10 completed Dec 30 studies logged NO EDGE at 16:49 (`fb9c1c8db`); Edge Scout nightly OOS grading committed 17:27; no promotion commit after it | minutes | **PRODUCING**; certified OOS edges remain **0** (10:30 round table: 0/2,546 records) |
| Ruff/quality rule note | `0de317984` 18:59 (memory/rules aligned to 85% floor); `4803b6975` 18:18 leg provenance 2026-12-30.1; `755e3fe00` 18:51 builder-tricks/regression harness | minutes–1 h | **DONE** |

### 1c. Stale coordination docs and hold backlog

| Item | Evidence | Age | Verdict |
|---|---|---:|---|
| `failover_hold/` | 33 entries (20 brief files): 7 today's slot drafts (edge_research 0615, web_research 0830, top_bets_prep 0900, bet_check_10am 1000, daily_round_table 1030, strategy_lab 1130), CLA-969/971–975, CLA-GB200-01–06, nightly 20261229-0300, deepseek_CLA-829 | 8–13 h | **STUCK** (5th consecutive flag) |
| Slot reports in `reports/` | Today only 4 files: daily_round_table 1030 (17:10), CoS 1300 (16:55), dabble16_prep 1445 (17:13), edge_research 1515 (17:27). 0615/0830/0900/1000 have no report anywhere in `reports/`; 0130/0300/0700 are in `claude_architect/reports/` | — | **INDEX GAP** |
| `STATE.md` | mtime Dec 15 20:37 | ~15 days | **STALE** |
| `OPEN_ITEMS.md` structured table | rows stop at CoS-010 (Dec 8); prose added through 17:14 today (`CoS-112..114` prose only) | ~22 days (table) | **STALE LEDGER** |
| Team `STATUS.md` files | current today: leg_provenance 18:17, dabble_tracking 10:59, matchup_features 09:03, line_movement 01:52. Stale: blindspots Dec 26 07:58 (~4 d), edge_scout Dec 17 (~13 d), correlation Dec 15 (~15 d), preflight Dec 15 (~15 d), daily_grading_2026-11-06 Dec 15 (~15 d) | 5 of 9 stale | **STALE** |
| Data Guardian `FRESHNESS.md` | Dec 26 21:10 | ~4 days | **STALE** (CoS-103 repeat) |
| `alpha_scanner/EXPLORATION_LOG.md` | 2,898 bytes, 07:17 today (no longer 0 bytes) | 12 h | **CLEARED** (5th-flag item fixed) |

---

## 2. Bottlenecks and the proactive fix for each

**B1 — NCAAB calibration bias still passes the live gate (highest live risk).**
- *Evidence:* pass 187 (15:32): 18/19 Dec 30 NCAAB legs with `cal_gb200` above 35-book no-vig, median +3.82pp, geo-mean 1.039/leg; 0 sharp blocks in 38 receipts; no ticket-level gate committed since. Next card is Dec 31.
- *Fix:* Gate on ticket-level `mean(cal − sharp) > +1.5pp` (block or price at `min(cal_p, sharp_p)`), replay on Dec 29–30 receipts before the next ladder, and have Results & Grading score the 19 Dec 30 NCAAB legs on outcomes to confirm (pass 187 is not outcome-graded yet). Safe default: shrink NCAAB legs to sharp_p for Dec 31. Owner: Bet Placer + Model Researcher; Strategy Lab proposes. Goes with D5.

**B2 — CoS-112 mandatory model gate is unfixed and overdue.**
- *Evidence:* no commit, no BUG_LOG entry, no `min(builder cal_p, gate p)` in `mandatory_model_gate.py`; deadline 3:25 PM PT; 4 PM ladder and PM fills ran without it.
- *Fix:* commit `min(builder cal_p, gate p) >= side_ask + fee` with fail-closed behavior when no curve exists, add a regression test, and post a one-line status to `OPEN_ITEMS.md`. Owner: Bugs → Bet Placer.

**B3 — D30_RERUN placed with Kevin Durant OUT; auto-pass gap was 5 hours.**
- *Evidence:* Durant recorded Out at 2:01 PM PT; `auto_pass.py` wrote "New placed-ticket hits: none" because it read only `accept_fill` rows, not `combo_fill`; 2:06 PM availability report flagged all 5 D30_RERUN tickets ($12.49, 21–22 legs, 13.7–17.4x posted, near-copies); BUG-077 fixed at 19:05 (replay 0 → 5 hits; 16/16 tests). Receipts: 4 BLOCK + 1 UNVERIFIED (plus alternate copies).
- *Fix:* (a) keep BUG-077 and re-run auto-pass on every new official report, not only on the hourly cycle; (b) add a post-fill guard that immediately logs/notifies when an Out/Doubtful player appears on a live ticket; (c) confirm whether a Pre-Flight `BLOCK` receipt should have stopped the 08:45 fill (see D8). Cannot save these 5 tickets; expected loss $12.49. Owner: Bugs → Bet Placer.

**B4 — Rungs still collapse into near-copies and add legs for little payout.**
- *Evidence:* D30_RERUN 5 rungs = near-copies, all 13.7–17.4x posted; TRUEMAX added 5 legs (26→31) and moved all-in 21.80x→23.43x (fill/fair 0.480); grid 0/20 filled; PM ladder 4 more near-copies (available pool caps near 15x all-in at 85% floor + 0.85 maker cut).
- *Fix:* ship the BP-94/exec-audit rule now: post the shorter ticket when dropping legs costs <10% all-in payout; label every rung by actual posted multiple; never place two rungs on the same combo; log payout per added leg; cap one ticket per combo per wave. Owner: Bet Placer + Strategy Lab. Goes with D2.

**B5 — Pre-Flight coverage is still zero on settled Dec 30 tickets, and BLOCK is not binding.**
- *Evidence:* 0 Dec 30 REJECT_LOG entries; 3 settled AM tickets UNVERIFIED with 21 unverified checks; D30_RERUN receipts show 4 BLOCK verdicts on filled orders; the 6:08 PM audit reports "false passes 0" only because no receipt says PASS.
- *Fix:* resolve sharp-consensus/context checks before fill (CoS-030); make `BLOCK` binding unless an explicit exception is logged; keep UNVERIFIED/BLOCK counts on the daily board so "0 false passes" is not read as clean. Owner: Pre-Flight Checker + Bet Placer.

**B6 — Failover-hold backlog and missing slot reports.**
- *Evidence:* 20 stale brief files in `failover_hold/` from 08:30–11:30 and Dec 29 (still there at 19:21); 4 morning slot reports absent from `reports/`; later slots (1030, 1300, 1445, 1515) did produce reports from other lanes.
- *Fix:* at each dispatcher pass, send hold drafts to the lane with capacity (OpenCode/Freebuff/DAEX) or mark `expired` after 60 min; copy any completed work to its canonical `reports/` path. Owner: Issues (dispatcher).

**B7 — DeepSeek daily-cap retry loop wastes a lane tick every minute and hides the queue.**
- *Evidence:* `failover_ledger.jsonl` has **1,173** `daily_cap_reached` lines; `dispatcher.log` retries `CLA-843` every ~60 s at 19:00–19:20; 36 files in `deepseek_pending/`; usage 12/12 for Dec 30 (and 12 on Dec 29).
- *Fix:* on `daily_cap_reached`, set a lane backoff to the next PT midnight and advance to the next brief/lane; do not retry the same brief every minute. Owner: Issues (dispatcher). Not a Blaine item.

**B8 — Compute chain has an idle lane and a 3-hour launch gap.**
- *Evidence:* DAEX all 5 lanes in cooldown since ~16:24, `lanes_busy=0`, 8 errors/1h, fix `1eda5023d` live at 19:04; GB-200 has launched no new wave since 16:24 (Runpod next 377, Agent37 next 41); Runpod is reachable with 1 proc; Agent37 busy 17, balance <redacted>.
- *Fix:* confirm the GB-200 supervisor resumes wave 377/41 now that Runpod is reachable and Agent37 has capacity; confirm DAEX lanes recover after cooldown with an artifact by the next sweep; keep the CoS-111 routing rule (Runpod first until exhausted, then Agent37). Owner: GB-175/GB-200 loops + Agent37 Lead + DAEX Cloud Lead.

**B9 — Health monitors give false alarms and restart an active daemon (internal only).**
- *Evidence:* `PROGRESS_VELOCITY` (19:17) labels `freebuff_opencode` **DEAD** with 11 artifacts/1h and this run executing on it; calls DAEX ZOMBIE_ALIVE (partly a cooldown); fleet supervisor restarted `freebuff_nonstop_daemon` 6 times since 17:51 from a stale Dec 29 `backoff_until`; `FLEET_HEALTH` RAM 2.64 GiB vs dispatcher heartbeat 2947 MiB (2.88 GiB) vs `/proc/meminfo` 3,231,832 kB (3.08 GiB); `FLEET_HEALTH` disk 2.1 GiB free (93.2%) vs `df /workspace` 16 GiB free (87%); dispatcher pid 1359377 (FLEET) vs 1211650 (heartbeat); load average 34.0/33.4/37.5.
- *Fix:* stop auto-restarting `freebuff_nonstop_daemon` while a valid session/active workers exist and while the q9 status file is stale (delete/age out q9's status); compute liveness from nonstop_daemon heartbeat + artifact mtime; align one metric source for RAM, disk and dispatcher pid across FLEET/velocity/heartbeat. Keep the 3 GiB CoS-108 floor; nothing raised to Blaine. Owner: Issues + fleet supervisor owner.

**B10 — Docs and grading cadence are behind.**
- *Evidence:* `STATE.md` Dec 15; `OPEN_ITEMS.md` table ends at CoS-010; 5 of 9 STATUS.md stale; FRESHNESS.md Dec 26; 7:08 PM grading check not yet written at 19:25; Blindspots last pass 15:32 (hourly routine).
- *Fix:* main CoS chat rewrites `STATE.md` from CURRENT ACTIVE RULES; one owner closes the Dec 8 table rows; each bot writes STATUS on its run; Data Guardian refreshes FRESHNESS.md; Results & Grading and Blindspots keep their hourly cadence. Owner: CoS main chat + owners.

---

## 3. Open items that need Blaine's decision (for Grok Bot to relay; nothing sent)

Standing orders: never ask Blaine directly; each item has a safe default so work does not stall. Plumbing items (B4–B10) are deliberately not listed.

| # | Decision | Why it needs Blaine | Safe default until he speaks |
|---|---|---|---|
| **D1 (open since 0700; new input)** | **Ratify or roll back live-gate promotions:** GB-209 R2 (NCAAB ML ensemble + NBA props), GB-210 R3 (NCAAB total −0.03 / NBA spread +0.0297 ranking, NBA 3PM blend), the Dec 29 "NO-high beats YES-low" tiebreaker, and today's **GB-216** (16:57: calibrated NBA 2H/2Q/3Q/4Q + NCAAB 2H periods, NBA rare-stat props, teammates props with totals). | The runbook requires Blaine's yes and forward t ≥ 3.0; no yes found on disk; GB-216 added live markets at 16:57. | Keep the gate, flag promoted models as provisional, and keep these legs out of the next card until confirmed. |
| **D2 (still open)** | **Ladder target vs 85% floor:** rungs 50x–1000x fill at 1.44x–49x; D30 grid 0/20 filled; D30_RERUN five rungs are near-copies at 13.7–17.4x. | Blaine set the 50x/100x/250x/500x/1000x daily ladder; the 85% floor plus maker cut makes it unreachable today. He has to choose more legs (more risk) or smaller multiples with honest labels. | Keep the 85% floor; label every rung by actual posted multiple and mark "under target". |
| **D3 (still open)** | **Which hold governs:** `CLAUDE.md` "RESEARCH ONLY. Do NOT place live Kalshi bets" vs `BLAINE_STANDING_ORDERS.md` autonomous daily ladders. | Instruction files contradict each other; live tickets were placed Dec 29 and Dec 30. | Newest Blaine message governs (standing orders). |
| **D4 (still open)** | **Are user-directed one-off tickets exempt from the pre-bet audit?** (13 `skipped_user_directed_oneoff` + 112 `null` verdicts on Dec 29.) | Runbook says never `--skip-audit`; audit currently shows those as not false passes. | No exemption; write at least an UNVERIFIED receipt on every fill. |
| **D5 (still open; no fix yet)** | **NCAAB calibration trust:** shrink NCAAB to `min(cal_p, sharp_p)` / ticket bias gate, or keep `cal_gb200`? | Pass 187 shows +3.82pp median above 35-book consensus on 18/19 legs; changing it alters the live gate Blaine set. Not yet outcome-graded. | Shrink NCAAB legs to sharp_p for Dec 31; keep the 85% floor; grade the 19 legs after finals. |
| **D6 (updated)** | **Runpod spend vs Agent37:** Runpod is reachable again (`job_running procs=1`, latest artifact 2 min); Agent37 has $97.02 and 17 busy; GB-200 still routes budget to Agent37. | Spending is Blaine's call; CoS-111 says Runpod first until exhausted. | Keep the CoS-111 rule; do not top up without approval; stay on Agent37 for new GB-200 waves until Runpod credit is confirmed. |
| **D7 (updated)** | **Claude Duet route:** 23 briefs were handed to Duet under Blaine's 4:32 PM order; still no Duet completion recorded. | Blaine set the route; needs confirmation that Duet credit actually runs them. | Leave the plan-billed CLI paused through Jan 6 01:00 PT; verify one Duet brief end to end. |
| **D8 (new)** | **May a Pre-Flight `BLOCK` verdict be overridden at fill?** D30_RERUN was filled 08:45–08:48 with 4 BLOCK receipts (plus UNVERIFIED copies), then hit Durant OUT. | Either the block is advisory (and the audit wording "false passes 0" hides it) or the placer violated CoS-030. Needs a policy ruling. | Treat `BLOCK` as binding (do not fill) until clarified; if an override is allowed, require a logged reason. |

---

## 4. Duplicate or conflicting work across workers

| # | Work | Lanes/owners | Evidence | Proactive fix |
|---|---|---|---|---|
| X1 | Rung/dedup finding | Blindspots pass 186, execution audit (14:54), Bugs, Strategy Lab/CoS-114 | Duplicate row on D30_MAX_1000X still in the 14:54 note; BP-94 (`fefbfcc66`, 15:25) shipped shorter-ticket check; no dedupe commit yet | One owner per defect: Bugs on dedupe, Strategy Lab on ladder policy, Blindspots verifies only. |
| X2 | NCAAB/NBA model lineage | Blindspots pass 187, CoS-113 (`ncaab_ml_ens_v1` leak test), Model Researcher rounds 610–617, GB-200 A/G waves, DAEX NCAAB follow-ups | `OPEN_ITEMS.md` 1957–1959; commits `60df2e19b` r617 and `24b3136b2` r616 (3 looks null, 0 promotions each); 19 NCAAB legs untested on outcomes | Merge CoS-113 into pass 187's exact test (join cal−sharp to outcome; Brier vs sharp) under Model Researcher; one acceptance check. |
| X3 | Slot drafts vs deployed work | `failover_hold/` strategy_lab 1130, daily_round_table 1030, edge_research 0615, web_research 0830, top_bets 0900, bet_check 1000 vs GB-214/8755b9790/BP-94 and reports from other lanes | Hold files 8–13 h old; 4 reports missing; 1030/1445/1515 reports exist from other lanes | Expire hold drafts whose work is already shipped; release the rest to a lane with capacity; copy outputs to `reports/`. |
| X4 | Same residual-feature family across 5 lanes | Freebuff queue (FBQ-973/976/978/979/980/981/984 + running 982/988), GB-200 waves, GB-175 inverse_nearmiss, DAEX auto waves 1465–1469, Agent37/OpenCode | All 7 completed reports since the sweep are NO EDGE; 0/2,546 certified OOS edges; round table RFC-DREAM-20261230-01/02 | One `(sport, theme)` job-key ledger with dedupe; require a new data source (real same-game combo quote panel) or a fresh pre-registered hypothesis before more looks in this family; stop auto-refills after 3 nulls. |
| X5 | Freebuff restart vs live Freebuff work | Fleet supervisor vs nonstop daemon | 6 restarts since 17:51 while this run and 4–5 studies are active | Honor active-session timestamps and stale-status age in the supervisor; stop restarting while `nonstop_daemon` heartbeat is fresh. |
| X6 | Duplicate health reporting | `FLEET_HEALTH`, `PROGRESS_VELOCITY`, dispatcher heartbeat, `df`/`/proc/meminfo` | RAM 2.64 vs 2.88 vs 3.08 GiB; disk 2.1 vs 16 GiB; dispatcher pid mismatch; Freebuff DEAD label; DAEX zombie label | One source per metric; velocity reads artifact mtime and dispatcher heartbeat; DAEX "cooldown" is not "zombie". |
| X7 | Injury miss evidence conflict | Availability 2:01 PM auto-pass ("none") vs availability report 2:06 PM ("PLACED-TICKET HIT") vs BUG-077 replay | `availability/2026-12-30.md` lines 243–245; `BUG_LOG.md` BUG-077 | Single injury-to-ticket matcher (BUG-077) for both the report and the auto-pass; Results & Grading should count BLOCK/UNVERIFIED placed tickets separately so this miss is not reported as "0 false passes". |
| X8 | Dispatcher hold vs slot cadence | `failover_status.json` `freebuff_backoff_reason` still cites `q9 hours_exhausted` while `q10`/`q11` run and reports_90m=15 | `failover_status.json` 19:19; nonstop log 19:19 | Ignore stale `q*.status.json` once a later session exists; clear the backoff reason at session end. |

---

## 5. Measured progress toward the target (from already-written grading reports)

- **Per-leg hit rate (all settled legs in `research/results_grading/leg_grades_summary.json`, 17:30 PT: 24,067 legs; 20,252 hit / 3,569 miss / 165 void / 81 unfinalized — 85.0% decided):** by calibrated band: 0.60–0.70 **72.0%** (67/93), 0.70–0.75 **49.1%** (114/232), 0.75–0.80 **83.4%** (337/404), 0.80–0.85 **88.5%** (338/382), 0.85–0.90 **89.0%** (372/418), 0.90–0.95 **89.2%** (231/259), 0.95–1.00 **100%** (10/10). **75%+ main-line accuracy is met in the 0.80+ bands on this pooled sample**; the clear weak spot is the 0.70–0.75 band. Ticket-level wins do not follow yet: correlated legs, maker fill cuts, and the NCAAB bias above.
- **Dec 30 tickets:** 17 fills / $42.47 staked through the 2:54 PM audit (median fill/fair 0.838; 6/17 ≥ 0.85; $7.73 EV given up vs posted); 4 PM ladder fills ($10) placed 15:37–15:40; 3 settled lost (−$7.4937); **17 open, cash <redacted>** at the 6:08 PM PT check; grid **0/20 filled**. **Dec 29:** 1W/35L, net **−$148.9960** on $154.9338.
- **Certified OOS edges:** **0** (10:30 round table: 0 of 2,546 records; Edge Scout nightly OOS ran 17:27; no promotion commit after it). Dec 30 research: 10 studies logged NO EDGE at 16:49; FBQ-973, 976, 978, 979, 980, 981, 984 all NO EDGE (run 17:57–19:20).
- **Near-miss lines and the inverse side (from written reports):**
  - **Oakland wins by over 14.5 NO** missed on D30_AM_50X/100X/250X: Oakland 72, Green Bay 57 = 15-point win, missed by **0.5 point** (side_ask 0.88). Inverse YES over 14.5 cashed by 0.5. This is a true near-miss. The same 3 tickets also lost Auburn over 45.5/48.5 NO badly (Auburn 61; inverse YES over hit by 12.5–15.5).
  - **Kevin Durant 2+ rebounds YES** (protected) on all 5 D30_RERUN tickets; Durant OUT (rest); inverse NO would have cashed all 5. Expected loss $12.49. Not a near-miss — a pre-known miss.
  - **BOWL20_ML Kentucky YES 0.62** missed (Penn State 27, Kentucky 20); inverse NO would have hit. Not counted as a false pass: the Dec 25 Pre-Flight log recorded no verdict.
  - **Princeton–Saint Mary's total** killed all 10 Dec 29 LIVE tickets ($22.48); the inverse total side would have cashed all 10 (CoS-114: max one strike per game).
  - **TRUEMAX_1000X** added 5 legs (26→31) for 21.80x → 23.43x all-in (fill/fair 0.480); the inverse of the add-legs decision kept 93% of payout (21.80/23.43) with 5 fewer ways to lose.
- **False positives flagged:**
  - `PROGRESS_VELOCITY` labels Freebuff/OpenCode **DEAD** while 11 artifacts were produced in the last hour and this run executes on Freebuff.
  - `FLEET_HEALTH` DEAD_BACKOFF + 6 restarts of `freebuff_nonstop_daemon` are driven by stale `q9` status, not a dead lane.
  - DAEX `ZOMBIE_ALIVE` is partly an intentional key-refusal cooldown after 19:04 fix; do not call it dead without checking the next artifact.
  - Pass 187's "consensus is the better estimate" is **moderate, not proven**: not outcome-graded yet, n=19. Grade the legs before a permanent gate change.
  - "False passes = 0" on the Dec 30 audit is definitional: no PASS receipt exists, but 5 placed D30_RERUN orders had BLOCK/UNVERIFIED receipts and hit a known injury.
  - 17 open includes the 5 D30_RERUN tickets whose Durant leg is already dead; no grading report has reflected that yet (settlement pending).
  - Monitor mismatches: RAM 2.64 GiB (FLEET) vs 2.88 GiB (heartbeat) vs 3.08 GiB (`/proc/meminfo`); disk 2.1 GiB vs 16 GiB free; dispatcher pid 1359377 vs 1211650. Do not act on any single reading until aligned. Internal only.
  - 23 Duet briefs marked handed to Duet remain **unverified** (no completion on disk).

---

## 6. Handoff notes (for the parent / next sweep)

- No messages sent, no processes touched, no SQLite opened, no files changed except this report.
- Watch at the next (2030 PT web_research / midnight / 2026-12-31 0700 CoS) cut-off: whether the 19:08 PM grading check is written and shows the 5 D30_RERUN losses; whether CoS-112 and the NCAAB sharp gate land before the Dec 31 card; whether D30_PM_LADDER fills and D30_RERUN settle; whether the execution audit is refreshed past 14:54; whether GB-200 launches waves 377/41 and DAEX produces its first artifact after cooldown; whether the DeepSeek cap resets at midnight and the 1,173-line retry loop stops; whether `failover_hold` is released or expired.
- Next scheduled CoS sweep: 2026-12-31 0700 PT (Claude lane; paused on CB-6, so expect failover to Freebuff).
