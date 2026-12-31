# Chief of Staff sweep, Wednesday Dec 30 2026, 0700 PT slot

**Job:** `LLMR-chief_of_staff_sweep-20261230-0700` (Claude lane, queued by the dispatcher at 07:00:19 PT; observed 07:04 to 07:20 PT).
**Role:** The Sergeant. Coordination notes only. Nothing was messaged, restarted, edited or placed. This file is the only write.
**Previous reports in this series:** `research/claude_architect/reports/llmr-chief_of_staff_sweep-20261228-0700.md`, `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-chief_of_staff_sweep-20261229-0700.md`.

## Executive summary

1. **Claude has recovered.** It shows 7 completions in 30 minutes, 0 rate-limit hits, and backoff ended 03:08 PT. All 7 parallel workers and the drain loop are alive. **But all 18 queued and 7 in-progress items are junk-topic "Walk-Forward Validation … (pass 4)" briefs.** Their topics are document headings such as *"Not found"*, *"Verdict"* and *"What we ALREADY do (so these are NOT gaps)"*. The cause is the heading parser at `research/claude_architect/auto_replenish.py:123`. This is the top bottleneck, because the best lane is producing nothing useful.
2. **The Dec 30 4:41 AM ladder filled far below its rungs.** Rungs labelled 50X to 1000X filled at **4.76x, 4.22x, 4.25x, 1.46x and 1.63x**. Total stake was $12.49 for a $40.76 maximum payout. The 500X and 1000X tickets had only 4 and 5 legs. By contrast, Dec 29's 7:28 AM rungs had 35 to 58 legs and filled at 31x to 275x. The overnight live-gate changes probably starved the leg pool (unverified attribution, see B10).
3. **Grok Bot changed the live gate twice overnight, with no Blaine "yes" or forward t ≥ 3.0 that I could find.** GB-209 R2 went in at 02:22 (`6961a257d`) and GB-210 R3 at 03:25 (`fa7b269e5`). Both edited `research/live_snipe/*` before the 4:41 AM live ladder. This is decision item D1.
4. **Pre-bet audit coverage is zero.** None of the 151 fill records for Dec 29 to 30 (**$576.30 staked**) has a PASS verdict. The breakdown: 112 have none (`null`), 11 have no receipt, 13 were skipped as one-offs, and 15 are UNVERIFIED.
5. **Runpod's pod has been unreachable since about 01:28 PT.** The Runpod-first router (CoS-111) still probes it on every Agent37 batch. **11 straight Agent37 `gb175_inverse_nearmiss` waves (wave 1, wave 2, waves 9 to 17) ended rc=1**, each after about 4 hours. The last Runpod balance seen was $11.91.
6. **The same work runs on several lanes at once.** The GB-200 matrix (6 sports × 8 themes, deadline 4:00 AM, now past) runs on Freebuff (base, `-R1` and re-launch copies), Claude (sent on to Freebuff, DAEX and DeepSeek), DAEX and Agent37. DAEX re-spawned the same 5 themes 41 times each overnight, and 107 of its 213 jobs finished in under 6 minutes. DeepSeek's 12-per-day budget is used up, with 33 briefs waiting (CLA-843 *"Findings (pass 3)"* first in line).
7. **Box (internal only, not for Blaine):** RAM was below the 3 GiB floor on 237 of 318 watchdog ticks today, with a low of 810 MiB at 07:03. Disk has 1.4 GiB free (93.7% used).
8. **Progress toward 75%+ main lines:** this is backtest only, from Grok's GB-209 notes, and I have not reproduced it. NFL ML scored 75.6% at 50% coverage (n=2,191, 2019 to 2026) and MLB ML 71.6% at 5% coverage. NFL spread `ens_agree` fell to 52.3% on 8 seasons. None of these has a market-baseline comparison yet (Maya flag, section 6).

---

## 0. Method and limits

- I used only file mtimes, markdown, JSON, JSONL and logs, plus read-only `git log`/`git show`. No SQLite database, `-wal`/`-shm` file or box-store snapshot was opened. I made no port 8787 call, touched no secrets or environment variables, ran no daex commands, and placed no bets or trading-API calls.
- **Blocked in this run:** `ps`/`free` (process table) and some compound shell commands were denied by the session's permission layer. **Process liveness below is therefore taken from heartbeat and log mtimes only, not from PIDs.** Where two health sources disagree, I say so and do not pick one.
- Dec 27+ results are sealed. I did not look at any settlement or hit/miss data for Dec 27 to 30. The ticket facts in this report come from fill records only: legs, stakes, multiples and audit verdicts.
- Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB.

---

## 1. What is running vs stalled (as of ~07:08 PT)

### Running (heartbeat ≤ 10 min old)

| Loop | Heartbeat source | Last write | State |
|---|---|---|---|
| Claude zero-idle watchdog | `research/claude_architect/zero_idle_watchdog.log` | 07:04:38 | `health ok`, workers [2..8], drain up, `restarted=none` all morning |
| Claude parallel workers 2–8 | `worker{2..8}.log` | 06:38 to 07:05 | 7 in progress, 18 queued (but see B1: the queue is junk) |
| Claude drain loop | `drain_loop.log`, `state.json` | 07:02:25 | last completions CLA-915/920/928/935/943/951 rc=0 with report; backoff ended 03:08 PT |
| LLM routine dispatcher | `research/ops/llm_routine_dispatcher/heartbeat.json` | 07:03:37 | pid 1211650, slots firing on time (0130, 0300, 0615, 0700) |
| Failover controller | `failover_status.json` | 07:04:14 | Claude, Freebuff, DAEX and DeepSeek all "available"; DeepSeek is actually capped (B2) |
| Freebuff nonstop daemon | `research/freebuff_runs/logs/nonstop_daemon.log` | 07:05:19 | heartbeat `active=4/7`; launching GB-200 NCAAF briefs. **Health sources disagree** (B8) |
| OpenCode daemon | `logs/opencode_daemon.log` | 07:05:12 | `running=2/1`; pacing hold (weekly 73%, monthly 90%; resets 2026-12-30T19:05Z = 11:05 AM PT) |
| DAEX 24/7 daemon | `research/daex_cloud/daex_247_daemon.log` | 07:04 | 5 lanes; 213 finishes and 49 errors since midnight (B4) |
| Agent37 24/7 daemon | `fbq_agent37_247_work/daemon_state/daemon_state.json` | 15:07Z (07:07 PT) | `running`, 15 active, balance <redacted>, cycle spend $11.11 of $75 cap; active batch `gb200_wave17_24` |
| Fleet supervisor | `research/ops/FLEET_HEALTH.json` | 07:08:13 | cycle 1016; 32 GREEN, 1 DEAD_BACKOFF (Freebuff, disputed) |
| GB-200 supervisor | `research/gb200_zero_miss/supervisor.log` | 04:37 | launched Runpod waves 201–216 at 04:32 and queued waves 17–24 (264 jobs) to Agent37 at 04:37 |
| Sharp-wallet pyloop | `research/ops/paused_routines_pyloops/sharp_wallet.log` | 07:04:31 | alive |
| Live tracker | `research/live_tracker/latest.json` | 07:04:20 | alive |
| Line Movement (CLV fill-closes) | `research/line_movement/STATUS.md` | 01:52 | nightly run ok, ledger 30,545 rows |

### Stalled, stale or degraded

| Item | Evidence | Age | Note |
|---|---|---|---|
| **Runpod pod** | `research/runpod_gpu/runpod_budget_state.json` 07:06: `"error": "Runpod pod is unreachable"`, `provider: agent37`, switched 12:39Z; repeated SSH `TimeoutExpired` to the pod in `gb200_zero_miss/supervisor.log` from 01:28 PT | ~5.5 h | Last observed balance <redacted>, spent $38.09. Whether the pod is still billing can't be seen without the Runpod connector, which needs authentication |
| **Agent37 gb175 inverse near-miss** | `daemon_state.json` history: waves 1, 2, 9–17 all `returncode: 1`; wave 17 log ends `runpod_lost: true`, `KeyboardInterrupt: Received signal 15`, `FleetError: Batch cancelled` after 8 Runpod SSH timeouts | since Dec 28 20:08Z | 11 straight failures, about 4 h each (B3) |
| **DeepSeek tier** | `deepseek_usage_gb177.json` `{"2026-12-30": 12}`; runner returns `daily_cap_reached` every cycle; 734 `daily_cap_reached` lines in `dispatcher.log` | all day | 33 briefs pending, about 3 days of backlog at 12 per day (B2) |
| Data Guardian freshness | `research/data_guardian/FRESHNESS.md` mtime Dec 26 21:10 | ~82 h | Three-hour cadence missed again (it was CoS-103 on Dec 26) |
| Open-exploration log | `research/alpha_scanner/EXPLORATION_LOG.md` 0 bytes, mtime Dec 27 21:54 | ~57 h | Third sweep in a row flagging this. The 15% exploration rule has no logged output. `research/dreamer/CONTRARIAN_BACKLOG.md` *is* fresh (02:49) |
| Dabble | `research/dabble_tracking/slips/`: newest file is `2026-12-28_dabble16_1521`. The Dec 29 1445 prep exists only as a DRAFT in `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-dabble16_prep-20261229-1445.md` ("zero certified model probabilities") | ~40 h since the last slip file | Dec 30 prep slot (1445) has not fired yet |
| Team STATUS.md files | 6 of 9 more than 2 weeks old: correlation, daily_grading_2026-11-06, leg_provenance, preflight (Dec 15), edge_scout (Dec 17), blindspots (Dec 26) | — | Only line_movement (today), dabble_tracking (Dec 28) and matchup_features (Dec 28) are current |
| `research/chief_of_staff/STATE.md` | Content still the Dec 8 seed (objectives "$1 parlays only, 5x4 grid", CoS-001..025) | 22 days | Every bot is told to read this first. It contradicts current standing orders (ladders 50X–1000X, $2.50 stakes) |
| `research/chief_of_staff/OPEN_ITEMS.md` | Header table rows CoS-001..010 still say "in-progress" as of Dec 8; newest log entry is Dec 29 11:53 PM (CoS-111) | — | The table at the top is fiction. The live record is the appended log |
| Prewarm pool | `data/prewarm_pool/latest_pool.json` mtime Dec 29 23:59 | ~7 h | Not a stall by itself (the placer re-quotes), but the 4:41 AM ladder ran on a pool about 4h40m old |
| Daily grading pyloop | last `grader --tag 2026-12-29 rc=0` at Dec 29 10:25; skips on RAM < 3.2 GiB | — | Due around 10 AM. **At risk** if RAM stays under 3.2 GiB (see B6) |

---

## 2. Bottlenecks and the proactive fix for each

Each fix is a proposal for the owner. I changed nothing.

### B1. The Claude queue is full of heading-as-topic junk and follow-through recursion (P0, owner: Grok Bot / Claude Architect)
- **Evidence:** `research/claude_architect/queue.json` holds 18 queued plus 7 in progress, all titled "Walk-Forward Validation: … (pass 4)". Their topics are *Not done*, *Not found*, *Verdict*, *What we ALREADY do (so these are NOT gaps)*, *Top gaps we are NOT doing yet*, *Harvest coverage*, *Top 120 scored threads*, *Queued for Freebuff Pro*, and *Follow-through on report: CLA-940…944* (themselves pass-4 follow-throughs). The CLA-952 brief literally says "Topic: Not found."
- **Root cause (verified in code):**
  - `auto_replenish.py:122-129` accepts any `##`/`###` heading from five discovery docs as a topic. The only filters are length < 6 and the off-scope regex.
  - `auto_replenish.py:130-143` adds "Follow-through on report" for the 24 newest reports, including reports that are themselves follow-throughs. That is the recursion the Dec 28 sweep already flagged.
  - `auto_replenish.py:221-230` lets passes grow without a limit (pass 4+).
  - Per memory index CLA-904–925, every pass-4 family so far has been null against the mid.
- **Fix:**
  - Keep a stoplist of structural headings (`not found|not done|verdict|findings|what we already do|top gaps|coverage|queued for|top \d+|linked …`). Require the heading to name a mechanism (≥ 3 content words).
  - Skip reports whose title starts with "Follow-through" or carries "(pass N)".
  - Cap passes at 2 for any family whose last verdict is REJECT or null.
  - Mark CLA-952 to CLA-975 `skipped` while holding `/tmp/claude_architect_claim.lock`.
  - Refill from the GB-200 / main-line-75 priority list (side-first 80–95¢ legs, ladder feasibility), not from catalogs.
  - **Coordination note:** `auto_replenish.py` already has an uncommitted working-tree change (+2/-2, from git status). The owner should reconcile that before patching.

### B2. The DeepSeek runner fires every cycle after its daily cap, and the cap is spent on junk (P1, owner: dispatcher / GB-177)
- **Evidence:** `claude_failover.py:405-411` calls `deepseek_fallback_runner.py --max 2` whenever `deepseek_pending/` is non-empty and the key is present. It never checks the 12-per-day cap in `deepseek_usage_gb177.json`. The result is 373 `FAILOVER deepseek_runner` entries and 734 `daily_cap_reached` lines in `dispatcher.log`. The head of the pending queue is CLA-843 *"Cross-Sport Transfer: Findings (pass 3)"*, another heading-as-topic. CLA-844 to 867 come from the same generator, and CLA-GB200-01 to 06 and 16 duplicate GB-200 briefs that already ran on Freebuff (B5).
- **Fix:**
  - Read today's count from `deepseek_usage_gb177.json` before calling the subprocess, and mark DeepSeek unavailable once the cap is reached. That makes `health.deepseek.available` truthful and stops the log spam.
  - Order `deepseek_pending/` by priority, real briefs first.
  - Drop the CLA-843 to 867 heading-topic items.
  - Drop CLA-GB200-* where a matching GB200 lane report exists in `research/gb200_zero_miss/lane_reports/` (65 reports there now).

### B3. The Runpod-first router waits on a dead pod, so Agent37 waves die (P0 for compute, owner: Runpod GPU Lead / Agent37 Fleet Lead, CoS-111)
- **Evidence:**
  - The budget state reads `reason: check_error`, `ttl_seconds: 120`, `exhausted: false`. Because it isn't "exhausted", each batch re-probes Runpod: 8 SSH timeouts in `run_batch_1798625006.log`.
  - The batch is then SIGTERM'd (`KeyboardInterrupt: Received signal 15`) with `runpod_lost: true`. Some jobs exit 0, but the batch ends rc=1.
  - 11 consecutive `gb175_inverse_nearmiss` waves have failed this way, about 44 hours of Agent37 batch time with only partial output. Agent37 itself is healthy: $98.95 balance, 15 active.
- **Fix:**
  - On `check_error`, negative-cache Runpod for 60 minutes (not 120 s) and send work straight to Agent37.
  - Don't count a lost Runpod sub-step as a batch failure.
  - Separately, the Runpod lead should, through the connector, download the `batch17_out`/`batch18_build` artifacts and any `/root/gb200` outputs, then terminate the pod if it is idle or billing. The standing order is to tear down idle paid resources. The Runpod connector in this Claude session needs authentication, so this run can't do it.

### B4. DAEX follow-up churn and chat-status timeouts (P1, owner: DAEX Cloud Lead)
- **Evidence:**
  - Since midnight, the follow-up generator queued `maker-fills`, `profitable-pregame`, `rfq-sizing` and `sharp-discounts` 41 times each and `winning-side-alts` 40 times, with waves numbered up to 1316.
  - 107 of 213 finishes took under 6 minutes ("finished quickly; backing off").
  - There were 49 ERROR lines, mostly `chat status failed (124): command timed out` and `wake failed rc=124`, spread across all 5 lanes.
  - Each follow-up says "carry forward the cumulative count of tested variants". With about 200 waves a night, that count (and the false-positive risk) inflates fast.
- **Fix:**
  - Dedup follow-ups by (theme, sport, date).
  - Stop a theme after 3 consecutive null or quick finishes.
  - Re-point the freed lanes to the GB-200 ladder-feasibility question (B10).
  - Raise the `chat status` timeout or back off lanes after 2 consecutive rc=124 errors.

### B5. Duplicate Freebuff launches of the same brief (P1, owner: Freebuff daemon / GB-200 supervisor)
- **Evidence:**
  - `queue/launched/` has both `FBQ-GB200-0NN_*` and `FBQ-GB200-0NN-R1_*` for 001 to 034, plus `00_` and epoch-prefixed copies. Example: `00_FBQ-GB200-034-R1` launched at 07:04:23 and `00_FBQ-GB200-034` again at 07:05:19 as `1798643119_…`.
  - The base and R1 briefs for 036 have identical text; R1 was re-queued at 00:53.
  - The Dec 28 1300 CoS sweep was launched 3 times (`1798492829_`, `1798493764_`, `1798494839_`).
  - Six base/R1 pairs (035 to 040, NCAAF) are still queued after the 4:00 AM GB-200 deadline.
- **Fix:**
  - Dedup on the GB200 id (strip `-R\d+` and epoch prefixes) against `lane_reports/` before launch.
  - Retire the R1 duplicates of 035 to 040.
  - Treat GB-200 as post-deadline: finish one copy per id, then synthesize.

### B6. The RAM floor (3 GiB) was breached most of the morning (P1, internal, owner: Issues / CoS-108)
- **Evidence:**
  - 237 of 318 `zero_idle_watchdog` ticks since midnight were below 3,000 MiB, with a low of 810 MiB at 07:03:38.
  - The watchdog still shows `ram_held=none` at 810 MiB, so it isn't shedding load.
  - The daily-grading pyloop skips below 3.2 GiB; this delayed it on Dec 29 from 10:01 to 10:25.
- **Fix:**
  - Have the watchdog hold Claude worker restarts and cap the active workers (for example to 5) while RAM is under 3 GiB.
  - Have Freebuff's existing `eff_limit=0` floor (CoS-108) count Claude workers too.
  - Do this before 10 AM so the Dec 30 grade runs.

### B7. Disk has 1.4 GiB free, 93.7% used (P0, internal only; never raise with Blaine)
- **Evidence:** `FLEET_HEALTH.json` `resources.disk.free_gib: 1.4`.
- **Risk:** atomic writes of `queue.json` (2.7 MB), logs, and placer receipts under `data/real_bets/` could fail.
- **Fix:** Backup Bot offload, plus a rotation for `dispatcher.log` (110 KB, mostly DeepSeek spam, fixed by B2) and `daex_247_daemon.log` (380 KB plus a 512 KB `.1`). I didn't check which directories are the big growers, because `du` over data/ is out of scope.

### B8. Health sources disagree on the Freebuff daemon (P2, owner: fleet supervisor / dispatcher)
- **Evidence:** `FLEET_HEALTH.json` reports `freebuff_nonstop_daemon: DEAD_BACKOFF, pids: []` and `failover_status.json` reports `freebuff_daemon: false`. Both use process matching (`claude_failover.py:182` `_proc_alive("freebuff_runs/nonstop_daemon.py")`). Yet `nonstop_daemon.log` writes heartbeats every ~5 minutes and launches jobs (07:04:28 `active=4/7`).
- **Couldn't verify:** `ps` was denied in this run.
- **Fix:** have both health checks fall back to heartbeat age (≤ 10 min means alive) when the process match fails. Either the probe pattern is wrong or a supervisor is restarting the daemon in a loop. Either way, the failover logic currently believes Tier 1 is down and reroutes Freebuff briefs (`edge_research-20261230-0615` went to `failover_hold` at 06:38, then on to DAEX).

### B9. Pre-bet audit coverage (P1, owner: Bet Placer / Pre-Flight; compliance with the runbook's "never `--skip-audit` on a live ticket")
- **Evidence:** in `data/real_kalshi_combos.jsonl`, the 151 fill records for Dec 29 to 30 break down as:
  - Dec 29 (146 fills, $563.81): 112 `prebet_audit_verdict: null`, 11 `no_receipt_no_verdict`, 13 `skipped_user_directed_oneoff`, 10 `UNVERIFIED`.
  - Dec 30 (5 fills, $12.49): 5 `UNVERIFIED`.
  - Zero PASS.
- Sergeant decision 1 (Dec 15) allows UNVERIFIED when the verdict is missing. It does not allow `null` (no record at all) or skipped.
- **Fix:** make the placer write a verdict field on every fill: `UNVERIFIED` at minimum, never null. Route one-off placers through the same receipt path. D4 covers whether one-offs are exempt.

### B10. The ladder can't reach its rungs under the current gate (P0 for the betting target, owner: Slate Planner / Bet Placer; research question for Devon and Maya)
- **Evidence (fill records only, no results):**

| Ticket | Legs | Target | Posted | Filled | Stake | Floor |
|---|---|---|---|---|---|---|
| D29_OPEN_50X (07:28) | 53 | 50x | — | 31.2x | $4.99 | 0.90 |
| D29_OPEN_100X | 35 | 100x | — | 52.0x | $4.98 | 0.85 |
| D29_OPEN_250X | 44 | 250x | — | 118.4x | $4.97 | 0.85 |
| D29_OPEN_500X | 57 | 500x | — | 274.9x | $4.92 | 0.85 |
| D29_OPEN_1000X | 58 | 1000x | — | 135.5x | $4.99 | 0.85 |
| **D30_AM_50X (04:41)** | 17 | 50x | 5.63x | **4.76x** | $2.50 | 0.87 |
| **D30_AM_100X** | 17 | 100x | 4.93x | **4.22x** | $2.50 | 0.87 |
| **D30_AM_250X** | 17 | 250x | 4.93x | **4.25x** | $2.50 | 0.87 |
| **D30_AM_500X** | 4 | 500x | 1.44x | **1.46x** | $2.50 | 0.87 |
| **D30_AM_1000X** | 5 | 1000x | 1.60x | **1.63x** | $2.50 | 0.87 |

- **Exposure concentration (verified from leg tickers):** three legs sit on **all 5** Dec 30 tickets: `KXNCAAFTEAMTOTAL-26DEC30PSUUK-PSU10`, `KXNBATEAMTOTAL-26DEC30PHIPHX-PHX98` and `KXNBAASTPROT-26DEC30NOPDET-NOPJFEARS0-2`. If any one of them misses, all $12.49 is lost. Standing orders allow reuse across tiers, but with 4- and 5-leg tickets the "ladder" is effectively one bet.
- **Hypothesis (unverified attribution):** between Dec 29 07:28 and Dec 30 04:41 the gate tightened. Changes in that window:
  - GB-209 R2 promoted gate (`MB_PROMOTED_MAINLINE_GATE=1`); its own dry-run passed 118 of 530 legs at the 87% floor.
  - GB-210 R3 ranking tweaks and the 3PM hybrid blend.
  - 87% floor, 0.95 max ask, model_p ≥ ask, and the NO-high tiebreaker (Dec 29 10:27 PM).
- **Arithmetic:**
  - At an average ask around 0.91, 50x needs about ln 50 / ln(1/0.91) ≈ 41 legs, and 1000x about 73 legs.
  - A pool that yields 17 legs caps the ticket near 5x before fees.
  - The 500X and 1000X rungs posting 1.44x and 1.60x means the placer built them from a different, smaller leg set than the 50X to 250X rungs.
- **Inverse view:** a gate tight enough to pass only about 1 in 4.5 board legs is what "the right side of every 80%+ leg" asks for. The cost shows up as multiple, not accuracy. Whether the ~17 surviving legs hit at a higher rate than the asks imply can only be judged forward. Dec 30 is sealed for research.
- **Fix:**
  - Have the placer refuse to label a ticket "NNNX" when posted < 0.5 × target. Write `under_target_note` (the field exists) and log the leg-pool size at placement.
  - Have Slate Planner publish the pool count at the floor before each wave.
  - Ask Devon and Maya for a feasibility table (legs needed vs pool size by floor 0.85/0.87/0.90) on ≤ Dec 26 data. Memory says this was done before (CLA-812: "100x+ infeasible at 0.90 floor"), so re-use CLA-812 instead of re-running it.

### B11. Stale coordination files (P2, owner: Chief of Staff main chat)
- `chief_of_staff/STATE.md` (Dec 8 content) and the CoS-001..010 header table in `OPEN_ITEMS.md` tell every bot a world that no longer exists: $1 parlays, 5x4 grid, Dec 8 owners.
- **Fix:** the main CoS chat rewrites STATE.md from `BLAINE_STANDING_ORDERS.md` → CURRENT ACTIVE RULES and closes the Dec 8 rows. This sweep is not allowed to write those files.

---

## 3. Open items that need Blaine's decision

These are written for Grok Bot to relay; nothing was sent. Each has a default so the team doesn't stall. Plumbing items (B2–B8) are deliberately left out.

| # | Decision | Why it needs Blaine | Safe default until he speaks |
|---|---|---|---|
| **D1** | **Ratify or roll back the overnight live-gate promotions:** GB-209 R2 (`6961a257d`, 02:22: NCAAB ML ensemble + NBA props B22 into `mandatory_model_gate.py`/`promoted_mainline_models.py`), GB-210 R3 (`fa7b269e5`, 03:25: NCAAB total −0.03 / NBA spread +0.0297 ranking, NBA 3PM hybrid blend into `leg_policy_v2.py`/`promoted_mainline_models.py`), and the Dec 29 10:27 PM "NO-high beats YES-low" tiebreaker | The runbook says "No research change goes into live parlays … until Blaine has seen it and said yes. Promotion requires forward t-stat >= 3.0." `BLAINE_STANDING_ORDERS.md:15` and `:74` label these "Grok Bot decision — NOT Blaine's rule". I found no forward t-stat in either commit. GB-210's 3PM hybrid reports election-era accuracy 0.584 (`research/bettor_society/round3/deploy_meta.json`). GB-209 promoted on a dry-run pass count and 52/52 unit tests | Keep them in shadow-compare. Log, on every ladder, both "with gate" and "without gate" leg sets so the forward t-stat starts accruing |
| **D2** | **Ladder target vs gate tightness:** at the 87% floor with a 0.95 max ask, the Dec 30 AM rungs filled at 1.46x to 4.76x against 50x to 1000x targets (B10) | Blaine set "50x/100x/250x/500x/1000x, 2 sets daily". The current gate makes that infeasible. He has to choose between more legs (more risk per ticket) and smaller multiples | Keep the gate, but label rungs by their actual posted multiple and note "under target" on the receipt, so nobody reads a 1.46x ticket as a 500X |
| **D3** | **Which hold governs:** `CLAUDE.md` still opens with "HARD OVERRIDE (Dec 27, 12:36 PM PT): RESEARCH ONLY. Do NOT place live Kalshi bets", while `BLAINE_STANDING_ORDERS.md:55` records "Daily autonomous ladders (Dec 27–28) … placed autonomously". Live tickets were placed Dec 29 (146 fills) and Dec 30 (5). Also `CLAUDE_TWIN_RUNBOOK.md` still says no NCAAB on live tickets, while the ban was lifted Dec 29 9:06 AM PT (memory) and Dec 30 tickets carry NCAAB legs | Two instruction files that every agent loads contradict each other. "Newest direct instruction wins" probably resolves it, but it isn't written down | Grok Bot treats the newest Blaine message as governing. CoS records it in one line. Claude sessions stay research-only until CLAUDE.md is updated |
| **D4** | **Are user-directed one-off tickets exempt from the pre-bet audit?** 13 `skipped_user_directed_oneoff` plus 112 `null` verdicts on Dec 29 (B9) | The runbook says "Never use `--skip-audit` on a live ticket" | Treat them as not exempt: write at least an `UNVERIFIED` receipt on every fill |

---

## 4. Duplicate or conflicting work across workers

| # | Work | Lanes doing it | Evidence | Recommendation |
|---|---|---|---|---|
| X1 | GB-200 zero-miss matrix (6 sports × 8 themes A–H) | Freebuff (base, `-R1`, epoch re-launches), Claude CLA-GB200-01..16 (failed over to Freebuff, DAEX `00_LLMR-CLA-GB200-07..10`, DeepSeek pending 01–06/16), DeepSeek done (`GB200-007/009/017/025/033`), Agent37 `gb200_wave17_24`, Runpod waves 137–216 | `queue/launched/`, `failover_hold/`, `deepseek_pending/`, `deepseek_done/`, `gb200_zero_miss/supervisor.log` | One copy per GB200 id; synthesize the 65 lane reports now that the 4:00 AM deadline has passed. One combined multiple-testing count: the GB-200 ledger has **6,911 rows** and GB-209 has **1,848**, separate from the main ledger |
| X2 | DAEX auto follow-ups (5 themes) | DAEX lanes 1–5 | 41 waves per theme overnight; 107 of 213 quick finishes | Dedup by theme, sport and day; stop after 3 nulls (B4) |
| X3 | Claude "Walk-Forward Validation pass 4" on heading topics, plus follow-through-of-follow-through | Claude workers 2–8; DeepSeek (CLA-843..867 "pass 3") | `queue.json`; `deepseek_pending/` | Purge and patch the generator (B1, B2). Memory index CLA-904–925 already records every pass-4 family as null vs mid |
| X4 | Same CoS sweep slot run several times | Freebuff (Dec 28 1300 ×3, Dec 29 0700 ×3 incl. `.claim.json`) | `queue/launched/*chief_of_staff_sweep*` | Dispatcher dedup on slot id before re-queueing to Freebuff |
| X5 | Live-gate logic edited by two Grok Bot tracks on the same night | GB-209 R2 and GB-210 R3 both rewrote `research/live_snipe/promoted_mainline_models.py` within 63 minutes | `git show --stat 6961a257d`, `fa7b269e5` | One owner for `promoted_mainline_models.py`; D1 covers the governance question |
| X6 | Runpod-first vs Agent37 for the same GB-175 batch | CoS-111 router plus the Agent37 daemon | B3 | Negative-cache Runpod (B3) |
| X7 | Conflicting instruction files | `CLAUDE.md` / `CLAUDE_TWIN_RUNBOOK.md` vs `BLAINE_STANDING_ORDERS.md` vs `chief_of_staff/STATE.md` | D3, B11 | One source of truth: standing orders → CURRENT ACTIVE RULES |

---

## 5. Carry-overs from the Dec 28 and Dec 29 sweeps (follow-through check)

| Item flagged earlier | Status now |
|---|---|
| Claude dark (42 rate-limit hits, no completion for 22 h; Dec 29 0700) | **Cleared.** 7 completions in 30 min, 0 rate limits |
| `auto_replenish` follow-through recursion (Dec 28) | **Worse.** Now also heading-as-topic, pass 4 (B1) |
| `EXPLORATION_LOG.md` 0 bytes (Dec 28) | **Unchanged.** Still 0 bytes; third consecutive flag |
| `chief_of_staff/STATE.md` still Dec 8 (Dec 28) | **Unchanged** (B11) |
| Odds harvester relaunching every minute (Dec 28/29) | Watchdog shows `odds_status=running`, `restarted=none` all morning. **Looks cleared**, not verified from a PID |
| Agent37 idle with unused balance (Dec 29) | **Changed:** now busy (15 active), but 11 straight rc=1 waves (B3) |
| Runpod newest artifact 43 h old (Dec 29) | `batch17_out`/`batch18_build` exist; **pod now unreachable** (B3) |
| Freebuff "free session ended / not enough hours" failures | No limit sessions in the last 60 min (`freebuff_limit_sessions_60m: 0`); OpenCode on pacing hold until 11:05 AM PT |

---

## 6. Progress toward the target (measured, with Maya's flags)

The target is 75%+ main-line accuracy, then near-perfect alt lines. Everything below is **backtest, as reported by Grok Bot** in `research/main_line_75/FINDINGS.md` (commit `6961a257d`). I did not reproduce any of it.

| Market | Reported | Coverage | n / span | Maya flag |
|---|---|---|---|---|
| NFL ML | 75.6% | top 50% confidence | 2,191 games, 2019–2026 | **Proxy-accuracy trap:** ML accuracy on the more-confident half needs the market favourite's win rate on the same games as a baseline. A 75% favourite hit rate can equal the closing price and carry no edge |
| NFL ML | 92.7% | top 5% | same | n ≈ 110 at 5% coverage, so the 95% CI is roughly ±5 pp. Heavy favourites; compare with the implied price |
| MLB ML | 71.6% | top 5% | 2022–2025, 98.3% SP match | BH q < 0.0001 is within-family; the GB-209 ledger alone has 1,848 rows |
| NFL spread `ens_agree` | 52.3% (down from 63.3%) | — | 1,179 (8 yr) vs 109 (4 yr) | Good catch by Grok: the 4-year figure was a small-sample artifact |
| NBA spreads | leak found and stripped (post-game `minutes > 0` box filter, −0.0216 LL) | — | — | Good catch. Re-check every other model that joins `nba_player_box` with a minutes filter |

**Near-miss and inverse lens:** no leg-level outcomes were evaluated (Dec 27+ sealed), so there is no near-miss table this sweep. The structural inverse is in B10. Tightening the gate raises per-leg selectivity and lowers the reachable multiple. The forward question is whether the ~17 surviving legs per wave beat their asks by more than the multiple given up. D1's shadow log is the cheapest way to answer it.

---

## 7. Action list by owner (for the main CoS chat to dispatch)

1. **Grok Bot / Claude Architect:** patch `auto_replenish.py:122-143,221-230` and purge CLA-952 to 975 (B1). Reconcile the existing uncommitted diff first.
2. **Dispatcher (GB-177):** add a cap check before `deepseek_fallback_runner`; reorder and prune `deepseek_pending/`; dedup slot re-queues (B2, X4).
3. **Runpod GPU Lead:** download the pod artifacts, terminate the pod if idle, and negative-cache Runpod in CoS-111 for 60 min on `check_error` (B3).
4. **Agent37 Fleet Lead:** re-run `gb175_inverse_nearmiss` once, Agent37-only, after item 3 (B3).
5. **DAEX Cloud Lead:** follow-up dedup and stop-after-3-nulls rule; handling for the rc=124 timeouts (B4).
6. **Freebuff daemon owner:** dedup on GB200 id; retire 035 to 040 `-R1` (B5).
7. **Issues:** hold Claude workers under 3 GiB before the 10 AM grade; disk offload (B6, B7). Internal only.
8. **Fleet supervisor / dispatcher:** heartbeat-age fallback in the Freebuff liveness probe (B8).
9. **Bet Placer / Pre-Flight:** never-null audit verdict; label under-target rungs (B9, B10).
10. **Slate Planner:** publish the leg-pool count at the floor before each wave (B10).
11. **Devon / Maya:** ladder-feasibility table on ≤ Dec 26 data, re-using CLA-812 (B10); market-baseline check on the NFL ML 75.6% claim (section 6).
12. **Sora:** write the first entries in `research/alpha_scanner/EXPLORATION_LOG.md`.
13. **Main CoS chat:** rewrite `STATE.md`, close the Dec 8 table rows, and relay D1 to D4 via Grok Bot (B11, section 3).
14. **Data Guardian:** refresh `FRESHNESS.md` before today's first tip.

## 8. Could not verify

- Process liveness for every loop (`ps`/`free` were denied); heartbeats were used instead.
- Whether the Runpod pod is still billing (connector needs authentication).
- Attribution of the Dec 30 ladder's small leg pool to GB-209/210 (only timing and the 118/530 dry-run figure support it).
- Whether Blaine gave a "yes" to GB-209/210 in a channel not on disk (none found in `BLAINE_STANDING_ORDERS.md` or the commit messages).
- The disk growers (no `du` over data/).
