# Chief of Staff sweep — Wednesday, December 30, 2026, 1300 PT slot (failover)

**Original job:** `LLMR-chief_of_staff_sweep-20261230-1300` (Claude Architect queue) → dispatcher failover `00_FBQ-LLMR-chief_of_staff_sweep-20261230-1300.txt` (queued 13:00:02 PT) → this Freebuff research worker (`q10`; `q9` died `hours_exhausted`). **Observed** 16:49–16:53 PT (~3h49m after the nominal slot). The path is not git-tracked. **Previous report in this series:** `research/claude_architect/reports/llmr-chief_of_staff_sweep-20261230-0700.md` (07:11 PT today) and `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-chief_of_staff_sweep-20261229-0700.md`.

**Method and limits:** file mtimes, git log, markdown/JSON/JSONL ledgers and `/proc/meminfo`, `df`, `uptime` only. No SQLite database was opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal`/`-shm`), no port 8787 call, no process table, no secrets or env vars, no messages, no restarts, no file edits outside this report, no bets or trading APIs, no git commit/push. Dec 27–30 results are forward/holdout and are quoted only from already-written grading reports (`research/results_grading/preflight_audit_2026-12-30.md`, `research/execution_audit/2026-12-30_afternoon_note.md`, `research/blindspots/2026-12-30_ncaab-cal-above-sharp-one-sided-bias-gate-blind.md`). Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB. All fixes below are **proposals for owner-side action**, not changes made. Disk and RAM facts are internal only and are not for Blaine.

---

## 0. Executive summary

1. **The day's risk is in the model, not just the plumbing.** Blindspots pass 187 (15:32 PT) found that NCAAB calibrated probabilities sat above the 35-book no-vig consensus on **18 of 19** Dec 30 NCAAB legs (median **+3.82pp**, geo-mean 1.039 per leg, sign test p ≈ 4e-5). That compounds to a **1.36x** overstatement at 8 NCAAB legs and **1.84x** at 16. The 7pp sharp-disagreement gate and the new sharp trim (`c9122b8ac`) catch none of it (0 sharp blocks across 38 receipts). This is the top bottleneck to the 75%+ target today.
2. **CoS-112 missed its 3:25 PM PT ladder deadline.** No commit touches `mandatory_model_gate.py` after 09:48; the file has an **uncommitted +30/−3 edit at 16:51 PT**, so a fix is in progress but was not in the 3:25 PM ladder. The 4 PM ladder legs are live with the old gate.
3. **Tickets are getting smaller multiples, not bigger ones.** Dec 30 slate: 17 fills, **$42.47 staked**, median fill/fair **0.838** (6/17 at or above the 0.85 target), **$7.73** of expected value given up vs posted (`2026-12-30_afternoon_note.md`). The grid is **0/20 filled**. Settled Dec 30 so far: 3 AM tickets lost (**−$7.49**); cash **<redacted>**, 17 open at the 16:07 PT check. Dec 29 went 1W/35L (**−$148.9960**).
4. **Runpod hit its $2 floor at 16:24 PT and the router moved heavy compute to Agent37.** Runpod balance reads **$1.66** (estimated, connector-based); the pod is reachable again (2 procs, `job_running`) and GB-200 launched waves 361–376 at 16:17. Agent37 now takes the load (GB-200 enqueued waves 33–40, 264 jobs, 16:24). DeepSeek is at its **12/day cap** with 4 briefs pending.
5. **Claude is paused by order, not broken.** CB-6 (`CLAUDE_CLI_PAUSE.json`, 16:37 PT) throttles the plan-billed CLI until **Jan 6 01:00 PT** per Blaine's 16:32 instruction; 23 briefs were `handed_to_duet`. Queue is now 0 pending (926 completed, 81 rerouted, 23 duet, 2 failed). Claude's last real report was 08:08 PT.
6. **Coordination docs are stale.** `STATE.md` is still Dec 15 content; the `OPEN_ITEMS.md` table still stops at CoS-010 (Dec 8), so CoS-100..114 exist only as appended prose. **7 of 9** team `STATUS.md` files are more than a day old (6 are weeks old). `EXPLORATION_LOG.md` is still 0 bytes (4th sweep flagging it). `Data Guardian FRESHNESS.md` is 3 days old.
7. **Two health monitors give false alarms.** `PROGRESS_VELOCITY.md` labels Freebuff/OpenCode **DEAD** while it has 68 artifacts in the last hour and 450 today; the fleet supervisor has restarted `freebuff_nonstop_daemon` **15 times since 13:19 PT** over an hourly quota backoff, while this very run is executing on Freebuff. Internal RAM monitors disagree too (see B7).

---

## 1. What is running vs stalled (ages at ~16:49 PT)

### 1a. Control plane and dispatcher

| Loop | Evidence (mtime) | Age | Verdict |
|---|---|---:|---|
| LLM-routine dispatcher | `ops/llm_routine_dispatcher/heartbeat.json` 16:47:31; `failover_status.json` 16:49:07; `dispatcher.log` 16:51 | 0–2 m | **RUNNING** (pid 1211650) |
| Fleet supervisor | `ops/FLEET_HEALTH.json` 16:48:31 (cycle 1287, 120 s) | 0 m | **RUNNING**; 32 GREEN, 1 DEAD_BACKOFF |
| Progress velocity | `ops/PROGRESS_VELOCITY.json` 16:40:27 | 9 m | **RUNNING** (labels wrong, see B6) |
| GB-175 paid-lane watchdog | `compute_lanes_gb175/watchdog_state.json` 16:49 | 0 m | **RUNNING** (next waves: Agent37 #20, Runpod #9) |
| GB-200 zero-miss supervisor | `gb200_zero_miss/supervisor_state.json`, `multiple_testing_ledger_gb200.jsonl` 16:49; `supervisor.log` 16:24 | 0 m / 25 m | **RUNNING**; Runpod waves 361–376 launched 16:17, Agent37 waves 33–40 enqueued 16:24 |
| Claude drain + workers 2–8 | `drain_loop.log`, `worker{2..8}.log`, `zero_idle_watchdog.log` 16:50 | 0 m | **RUNNING but paused** by CB-6; `backoff_until` 20:37 PT; last completion 08:00 PT |
| Freebuff nonstop daemon | `logs/nonstop_daemon.state.json` 16:48 (`backoff_until` ~16:51); FLEET_HEALTH `DEAD_BACKOFF` ("backoff 187s") | 0 m | **CHURNING** — 15 restarts since 13:19; hourly-quota backoff, not dead |
| OpenCode daemon | FLEET_HEALTH `opencode_daemon` GREEN, heartbeat 0.0 m; `opencode_free_state.json` 16:48 | 0 m | **RUNNING** |
| DAEX 24/7 daemon | `daex_cloud/daex_247_state.json`, `daex_247_daemon.log` 16:48 | 1 m | **RUNNING**; 5 lanes, 1 busy, **14 errors in last hour** |
| Agent37 24/7 daemon | FLEET_HEALTH GREEN, 0.2 m; `PROGRESS_VELOCITY` says ZOMBIE_ALIVE | — | **RUNNING**; now the primary compute lane after the Runpod floor |
| kalshi_refresh_loop / recorders | FLEET_HEALTH GREEN; `:8787` last known HTTP 200 at 14:10 sweep (not re-tested here, per rules) | — | **GREEN** |
| `backup_ensure_running_loop`, grader, injury scheduler, goalie pretip | FLEET_HEALTH GREEN | — | **GREEN** |

### 1b. Output lanes (`PROGRESS_VELOCITY.json`, 16:40)

| Lane | Status reported | Last 1h | Today | Last output | Note |
|---|---|---:|---:|---|---|
| Claude Architect | IDLE_NO_RECENT_OUTPUT | 0 | 227 | 08:08 | Expected: CB-6 pause; 110 jobs completed today |
| Freebuff/OpenCode | **DEAD (false)** | 68 | 450 | 16:39 | **Contradicted** by 68 artifacts/1h; dispatcher and this run are alive |
| DAEX Cloud | PRODUCING | 3 | 114 | 16:16 | 14 errors/1h; lanes 4–5 still uncertain |
| Agent37 | **ZOMBIE_ALIVE** | 0 | 42 | 15:04 (95.9 m) | Work waiting 13; contradiction with FLEET_HEALTH "2 busy" |
| Routine reports dir | IDLE_NO_RECENT_OUTPUT | 0 | 7 | 00:37 | No new report file in `reports/` since 00:37 (failover outputs landed in `failover_hold/` and other dirs) |
| NCAAB/CBB capture, alpha scanner, forward tracker | PRODUCING | 4 / 5 / 2 | 14 / 6 / 6 | 16:39 / 16:37 / 16:16 | Active |

### 1c. Stalled or stale

| Item | Evidence | Age | Verdict |
|---|---|---|---|
| `CoS-112` mandatory model gate (owner Bugs → Bet Placer) | `mandatory_model_gate.py` **uncommitted edit** 16:51; no commit since 09:48; deadline was 3:25 PM PT | missed deadline, fix in progress | **OVERDUE**; 4 PM ladder ran with old gate |
| Dispatcher slots holding drafts | `failover_hold/`: top_bets_prep 0900, bet_check_10am 1000, daily_round_table 1030, strategy_lab 1130, web_research 0830, edge_research 0615, CLA-971..975 | 6–10 h, never dispatched | **STUCK IN HOLD** |
| `STATE.md` | mtime Dec 15 20:37 | ~15 days | **STALE** |
| `OPEN_ITEMS.md` structured table | rows stop at CoS-010 (Dec 8); later items only in prose | ~22 days | **STALE LEDGER** |
| Team `STATUS.md` files | only dabble_tracking (10:59), line_movement (01:52), matchup_features (09:03) are current | 6 of 9 are > 1 day old; 5 are weeks old | **STALE** |
| Data Guardian `FRESHNESS.md` | mtime Dec 26 21:10 (per 0700 report, not re-checked) | ~3 days | **STALE** (CoS-103 repeat) |
| `alpha_scanner/EXPLORATION_LOG.md` | 0 bytes, Dec 27 21:54 | ~3 days | **STALE** (4th flag) |
| DeepSeek tier | `deepseek_usage` 12/day; runner returns `daily_cap_reached` every cycle | all day | **CAPPED**; 4 briefs pending (CLA-982/983/984/893) |
| Claude Duet handoff | 23 items `handed_to_duet`, no Duet completion recorded in `queue.json` | since ~16:37 | **UNVERIFIED** |

---

## 2. Bottlenecks and the proactive fix for each

**B1 — NCAAB calibration bias passes the live gate (highest, live risk).**
- *Evidence:* 18/19 Dec 30 NCAAB legs had `cal_gb200` above 35-book no-vig, median +3.82pp; the sharp check is two-sided at 7pp and fires on single-leg outliers only; the new `sharp_blocked_indices` trim fired on 0 of 38 receipts. The forecast file was written 12:30 AM PT and used hours later.
- *Fix:* Gate on ticket-level mean(cal − sharp) > +1.5pp (block or use `min(cal_p, sharp_p)` as EV probability), and test in replay on Dec 29–30 receipts before tonight's late X and next slate. Owner: Bet Placer + Strategy Lab; model side: Model Researcher. Safe default until tested: keep the 85% floor but shrink to `sharp_p` for NCAAB legs.
- *Decision tie:* goes with D5 below.

**B2 — CoS-112 gate fix is late and uncommitted.**
- *Evidence:* no commit; +30/−3 working-tree diff at 16:51; 4 PM ladder filled under the old gate; duplicate `D30_MAX_1000X` fill row still open (execution audit, 2:54 PM).
- *Fix:* Bugs and Bet Placer commit the min(builder cal_p, gate p) ≥ ask+fee rule and fail closed with no curve; add a regression test; dedupe fill rows by `fill_id` in `fill_attribution`. Owner: Bugs then Bet Placer.

**B3 — Rung targets collapse under the 85% floor.**
- *Evidence:* 500X/1000X tags posted 13–49x; TRUEMAX added 5 legs (26→31) and moved all-in only 21.8x→23.4x (fill/fair 0.48); grid 0/20 filled; the 50x–1000x ladder cannot be built from today's 81-leg NHL-only calibrated pool.
- *Fix:* ship the exec-audit rule now — when fill/fair stays under 0.85, compare all-in payout with the last few legs dropped and post the shorter ticket; log payout per added leg; keep rung labels as actual posted multiples. Owner: Bet Placer + Strategy Lab. This is also D2.

**B4 — Pre-Flight audit coverage is still zero on settled Dec 30 tickets.**
- *Evidence:* all 3 settled Dec 30 tickets and all 4 open PM ladder tickets have **UNVERIFIED** or **FLAG** receipts; `REJECT_LOG.jsonl` has 0 entries dated Dec 30; 7 unverified checks per receipt include sharp consensus and context checks.
- *Fix:* Pre-Flight receipts must resolve sharp-consensus and context checks before the fill (CoS-030), and Results & Grading should keep the UNVERIFIED count on the daily board so it stops reading as "clean". Owner: Pre-Flight Checker + Bet Placer.

**B5 — Failover-hold backlog keeps slots from running.**
- *Evidence:* 7 slot briefs sit in `failover_hold/` (0900–1130 and 0615/0830 today), never sent to a lane; Freebuff `q9` died on `hours_exhausted` before `q10` ran this slot.
- *Fix:* on each pass, release hold drafts to Freebuff/OpenCode (the lane with capacity) or mark them `expired` once their PT time has passed; cap hold age at 60 min. Owner: dispatcher owner (Issues). No edit made here.

**B6 — Health monitors produce false alarms and restart churn.**
- *Evidence:* `PROGRESS_VELOCITY` calls Freebuff DEAD with 68 artifacts/1h; fleet supervisor restarts `freebuff_nonstop_daemon` every ~15 min (15 times 13:19–16:35) because each restart re-reads the stale `hours_exhausted` backoff from `q9`, not the live hourly quota; Agent37 is called ZOMBIE_ALIVE and "2 busy" at once.
- *Fix:* make the velocity lane check liveness from dispatcher heartbeat/artifact mtime (Freebuff is up); stop auto-restarting `freebuff_nonstop_daemon` while `backoff_until` is in the future; count cloud-enqueued Agent37 waves as "busy" until they return. Owner: fleet supervisor owner (Issues) + Agent37 Lead.

**B7 — Internal RAM/disk monitors disagree (internal only, not for Blaine).**
- *Evidence at 16:47–16:49 PT:* dispatcher heartbeat `mem_avail_mib = 768` (below the 3.0 GiB CoS-108 floor) while `/proc/meminfo` shows **MemAvailable 4.13 GiB** and `FLEET_HEALTH.json` shows **3.9 GiB** (`ram_low=false`); `df /workspace` shows **96% used, 6.0 GiB free** while `FLEET_HEALTH` reports **82.6%, 15.3 GiB free**; `uptime` load average 19.1/20.0/18.1; `box_health_local.jsonl` last write 14:07 (2690 MB avail, 19.61 GB free then). Earlier sweeps saw real dips to ~790 MiB with OOM kills (11:17 AM) and 3077 MiB (14:10).
- *Fix:* have fleet supervisor report the same metric the dispatcher reads (MemAvailable in MiB vs GiB mix-up is the likely cause), and both read the same filesystem path for disk. No one should act on the 768 MiB reading until the source is aligned. Owner: Issues. Keep the 3 GiB floor; nothing raised to Blaine.

**B8 — Compute chain is one top-up away from a single lane.**
- *Evidence:* Runpod balance <redacted> (estimated) below its $2 floor, routed to Agent37 at 16:24; Agent37 shows `ZOMBIE_ALIVE`; DAEX 14 errors/1h; DeepSeek capped; Claude paused. GB-200 is still launching Runpod waves every ~33 min (16:17 latest) — if the floor blocks the run, those waves should go to Agent37 by rule.
- *Fix:* confirm the GB-200 supervisor checks the Runpod budget floor before launching waves (CoS-111); route new waves to Agent37 if the floor is hit; reconcile the Agent37 artifact count with real wave completions. Owner: GB-175/GB-200 refill loops + Agent37 Lead.

**B9 — Claude queue quality (fixed in volume, not in content).**
- *Evidence:* 23 items handed to Duet; 81 rerouted; earlier sweeps showed the heading-parser bug at `auto_replenish.py:123` producing junk topics ("Not found", "Verdict", "Findings (pass 3)"); `auto_replenish.py` mtime 16:37 but no commit today.
- *Fix:* commit the parser fix and the CB-6 edits, and drop the 4 pending DeepSeek briefs whose titles are headings. Owner: Claude Bridge.

---

## 3. Open items that need Blaine's decision (for Grok Bot to relay; nothing sent)

| # | Decision | Why it needs Blaine | Safe default until he speaks |
|---|---|---|---|
| **D5 (new)** | **NCAAB calibration trust:** use `min(cal_p, sharp_p)` / ticket bias gate, or keep `cal_gb200` as is? | The model alone sits 3.8pp above 35-book consensus on 18/19 legs, which flips a scored-EV ticket to −20 to −40% EV (pass 187). This changes the live gate that Blaine set. | Shrink NCAAB legs to the no-vig sharp_p for the next ladder; keep the 85% floor. |
| **D6 (new)** | **Runpod top-up or stay on Agent37:** balance <redacted> (estimated) is at the $2 floor; routing switched to Agent37 at 16:24. | Spending is Blaine's call. CoS-111 says Runpod first. | Stay on Agent37 until balance is refreshed or topped up; no blocker to research. |
| **D7 (new)** | **Claude Duet route:** 23 briefs were handed to Duet under Blaine's 4:32 PM order; no Duet completion seen yet. | Blaine set the routing; needs confirmation that Duet credit actually runs them. | Leave the CLI paused through Jan 6; check one Duet brief end to end. |
| **D2 (still open, 0700)** | **Ladder target vs 85% floor:** rungs 50x–1000x fill at 1.46x–49x; grid 0/20 filled. | Blaine set the 50x–1000x ladder. | Label rungs by posted multiple; do not fake the target. |
| **D1 (still open, 0700)** | **Ratify or roll back overnight live-gate promotions** (GB-209 R2, GB-210 R3) with no forward t ≥ 3.0. | Runbook requires Blaine's yes and t ≥ 3.0. | Keep gate; flag promoted models as provisional. |
| **D3 (still open, 0700)** | **Which hold governs:** `CLAUDE.md` "RESEARCH ONLY" vs `BLAINE_STANDING_ORDERS.md` autonomous daily ladders. | Instruction files still contradict each other. | Newest Blaine message governs. |
| **D4 (still open, 0700)** | **One-off tickets exempt from pre-bet audit?** 13 skipped + 112 null verdicts on Dec 29. | Runbook says never `--skip-audit`. | No exemption; write UNVERIFIED receipt on every fill. |

Not for Blaine (internal plumbing only): disk free 6.0 GiB per `df`, RAM monitor conflict, Restart churn, dispatcher hold backlog.

---

## 4. Duplicate or conflicting work across workers

1. **The same rung/dedup finding is chased by four owners.** Blindspots pass 186 (09:31, duplicate rungs), execution audit (09:50 and 14:54, duplicate `D30_MAX_1000X` fill row), GB-214 commits (10:43 "keep one strongest rung", 10:14 "audit treats allowed NO-leg reuse as a flag"), and CoS-114. Owners overlap: Blindspots audits, Bugs fixes placer, Strategy Lab proposes, Bet Placer ships. Proactive fix: one owner per defect (Bugs on dedupe; Strategy Lab on ladder policy); Blindspots verifies only.
2. **Blindspots pass 187 vs CoS-113 vs Model Researcher.** Pass 187 tests NCAAB cal bias; CoS-113 asks Model Researcher to test `ncaab_ml_ens_v1` for leak; Model Researcher rounds 610–615 test walk-forward game snapshots (all null). These are three checks on the same NCAAB/NBA model lineage. Proactive fix: one task owner (Model Researcher) with pass 187's exact test (join cal−sharp to outcome; Brier vs sharp) as the acceptance check, and CoS-113 merged into it.
3. **Slot work duplicated by live placer commits.** `strategy_lab-20261230-1130` sits in `failover_hold/` as a draft while Bet Placer's GB-214 commits and `8755b9790` (15:54) already implement ladder ordering and rung rules. Proactive fix: expire the 1130 hold draft or send it for review after the fact; avoid re-running a slot whose output the placer already deployed.
4. **GB-200 matrix running on two computing lanes at once.** Runpod waves 361–376 (16:17) and Agent37 waves 33–40 (16:24), while GB-175 runs `inverse_nearmiss` waves on Agent37/Runpod and DAEX/DeepSeek/Freebuff carry the same "Follow-through / pass N" briefs. Proactive fix: one job-key ledger with dedupe by `(sport, theme)`, and route all new waves by the CoS-111 budget rule (Runpod floor hit → Agent37).
5. **Freebuff restart loop vs live Freebuff work.** The supervisor restarts the daemon every ~15 min while `q10` (this run) and `dabble16_prep` `q2` are actively running on Freebuff. Proactive fix: honor `backoff_until` in the supervisor; stop restarts from killing in-flight sessions.
6. **Duplicate health reporting.** `PROGRESS_VELOCITY` vs `FLEET_HEALTH` disagree on Freebuff and Agent37; `FLEET_HEALTH` vs `df` disagree on disk; heartbeat vs `/proc/meminfo` disagree on RAM. Proactive fix: one source of truth per metric (see B6/B7).
7. **Reports directory gap.** Today only the 0700 CoS sweep wrote to its lane report path; the 1300 slot (this file) is the first `00_FBQ` CoS report in `reports/` since Dec 29 0700. Late failover outputs went to `failover_hold/` instead. Proactive fix: on release, copy a slot draft to its canonical report path so the index does not show idle.

---

## 5. Measured progress toward the target (from already-written grading reports)

- **Per-leg hit rate (all settled legs in `leg_grades_summary.json`, 16:20 PT: 24,067 legs, 20,250 hit / 3,569 miss, 165 void, 83 unfinalized): 85.0% decided.** By calibrated band: 0.70–0.75 **49.1%** (114/232), 0.75–0.80 **83.4%** (337/404), 0.80–0.85 **88.5%** (338/382), 0.85–0.90 **89.0%** (372/418), 0.90–0.95 **89.2%** (231/259). The 0.70–0.75 band is a clear weak spot; 75%+ main-line accuracy is met in the 0.80+ bands on this sample, but ticket-level wins do not follow because of corralled legs, maker fill cuts and the NCAAB bias above.
- **Dec 30 tickets:** 17 fills, $42.47 staked, 3 settled lost (−$7.49), 4 open PM ladder tickets plus earlier opens, cash <redacted>, 17 open at 16:07 PT. **Dec 29:** 1W/35L, −$148.9960.
- **Near-miss lines and inverse side (from written grading reports):**
  - D30_AM_50X/100X/250X died on **Auburn over 45.5/48.5 NO** (side_ask 0.89/0.92). Final Auburn 61, Louisville 17. The miss was not close: the inverse YES side (over) hit by 12.5–15.5 points. The model was on the wrong side of a blowout, not near the line.
  - **Princeton–Saint Mary's total** killed all 10 Dec 29 LIVE tickets ($22.48) — one correlated strike ladder sank the whole LIVE rung set; the inverse total side would have cashed all 10. Fix is CoS-114 (max one strike per game).
  - **BOWL20_ML Kentucky YES 0.62** missed (Penn State 27, Kentucky 20). Dec 25 ticket was already lost; inverse NO at 0.38 would have hit. Not counted as a false pass: the Dec 25 Pre-Flight log recorded no verdict.
  - **TRUEMAX_1000X:** 31 legs, posted 48.76x, all-in 23.43x, fill/fair 0.480. The 26-leg version paid 21.80x. The added 5 legs bought 7.5% more payout for 5 more ways to lose — dropping them (inverse of the leg-add decision) would have kept 93% of payout.
- **False positives flagged:** Freebuff/OpenCode lane labeled DEAD (see B6); Agent37 zombie label; fleet "DEAD_BACKOFF" on Freebuff; `DATA_GUARDIAN` freshness is old but its `freshness_local.jsonl` is reported green in earlier sweeps — reconcile. Also treat pass 187's "consensus is the better estimate" as **moderate**, not proven: it is not graded on outcomes yet (Blindspots confidence in its own report: high on the bias, moderate on the consensus being right). Grade the 19 Dec 30 NCAAB legs after finals before changing the gate permanently.
- **External-override check:** the `CoS-099`/`104`/`108` items with no update since Dec 26 are still stale; re-confirm or close them on the next transcript-capable pass.

---

## 6. Handoff notes (for the parent / next sweep)

- No messages sent, no processes touched, no files changed except this report.
- Watch at the next (1700 PT) cut-off sweep: whether the CoS-112 gate edit was committed; whether the NCAAB sharp-bias gate (D5) went in; whether Runpod waves still launch under the $2 floor; whether the 4 open PM ladder tickets get graded; whether the 7 `failover_hold` drafts are released or expired.
- Next scheduled CoS sweep: 2026-12-31 0700 PT (Claude lane; currently paused on CB-6, so expect failover to Freebuff).
