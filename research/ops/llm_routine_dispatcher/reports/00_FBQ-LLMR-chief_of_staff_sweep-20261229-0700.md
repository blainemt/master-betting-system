# Chief of Staff sweep — Tuesday, December 29, 2026, 0700 PT slot (failover)

**Original job:** `LLMR-chief_of_staff_sweep-20261229-0700` (Claude Architect queue) → dispatcher failover `00_FBQ-LLMR-chief_of_staff_sweep-20261229-0700.txt` (queued 07:08:55 PT) → this Opencode/Freebuff research worker. **Observed** 09:12–09:18 PT (~2h12m after the nominal slot); **refreshed 10:20 PT** by the dispatcher's retry of the same slot (`q7`, launched 10:19:47). The 09:23 version of this file was written by an earlier attempt of the same slot; the path is not git-tracked. This refresh updates the time-sensitive control-plane numbers (RAM/disk, queue depths, retry count) and leaves the substantive sections intact. **Previous report in this series:** `research/claude_architect/reports/llmr-chief_of_staff_sweep-20261228-0700.md`.

**Method and limits:** file mtimes, status/markdown/JSON/JSONL ledgers only. No SQLite database was opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `-wal`/`-shm`), no port 8787 call, no process table or tmux inspection, no secrets or env vars, no messages, no restarts, no file edits outside this report, no bets or trading APIs, no git commit/push. Evaluation evidence cited for backtests is dated `<= 2026-12-26`; Dec 27–29 settlement figures are post-cutoff context quoted from already-written grading reports. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB. All fixes below are **proposals for owner-side action**, not changes made.

---

## 0. Executive summary

1. **Control-plane RAM recovered during the hour, but only just.** At 09:11 PT `FLEET_HEALTH.json` reported `mem_available_gib = 0.78` (`ram_low`) against the **3.0 GiB CoS-108 floor**, with disk 81.8% used. By **10:20:59 PT** it is `mem_available_gib = 3.41`, `ram_low = false`, disk 82.8% used (15.1 GiB free; at 10:18 a hygiene pass had briefly shown 4.3 GiB free / 91.5%), and Freebuff is back to 4/7 active from 6/7. The low-RAM condition was real at 09:12 and is the upstream cause of the failures recorded below; it has eased, not vanished (3.41 GiB is just above the floor).
2. **Claude is dark; the failover chain is frayed.** At 10:19 PT Claude has **0 completions in 30 min**, **42 rate-limit hits**, 23 queued items, and no completion since Dec 28 12:17 PM (~22h). Six consecutive Freebuff CoS-sweep attempts (`q2`–`q6` plus Dec 28 1300/1900) died with "Your free session ended" / "Not enough hours". The 09:23 report for this slot was the first completed sweep since Dec 28 0700; this retry (`q7`) is the second.
3. **Daemons are alive, output is uneven.** 31/31 daemons are flagged GREEN, and Freebuff/OpenCode/DAEX are producing (90 artifacts today), but every one of the **23 open Claude-queue items** is a 3rd-pass "Follow-through" of the same Live/Sharp lineage, Agent37 is queue-empty with $102.68 unused (`ZOMBIE_ALIVE`), Runpod's newest local artifact is 43h old with 2 procs reported running, and the Odds API harvester has relaunched every minute at `stopped: phase phase2 cap 1000000 reached`.
4. **Coordination state is stale and self-contradictory.** `STATE.md` still carries Dec 8 content (13 days old), `OPEN_ITEMS.md` is ~58h stale, **7 of 9** `research/*/STATUS.md` files are stale, `EXPLORATION_LOG.md` is still 0 bytes, and `FRESHNESS.md` is 59h stale — the same `CoS-103` pattern that took four chases on Dec 26.
5. **Blaine-facing decisions** (§3): the biggest new one is **D9 — the Dec 27 12:36 PM research-only HARD OVERRIDE vs live Kalshi tickets placed Dec 28 and Dec 29 7:28 AM**, plus the still-unexplained +$25.00 on `ex0`, the always-BLOCK Pre-Flight audit, Runpod billing, and the Odds API phase-3 spend.

### Refresh delta at 10:20 PT (this retry, `q7`)

- **RAM/disk:** `FLEET_HEALTH.json` 10:20:59 PT (cycle 512): `mem_available_gib = 3.41`, `ram_low = false`, floor 3.0; disk 82.8% used, 15.1 GiB free (a hygiene pass at 10:18 briefly showed 4.3 GiB free / 91.5%). Dispatcher heartbeat 10:19:45: `mem_avail_mib = 3791`. This is an **improvement** from the 0.78 GiB low at 09:11, but it is only 0.41 GiB above the CoS-108 floor.
- **Queue depths (10:20:59):** Freebuff depth 18, 13 busy, 4/7 daemon sessions active, 21 pending in `nonstop_daemon.log` 10:16; OpenCode depth 18, 2 busy; Claude 23 queued, 0 busy, backoff active (42 rate limits, last done Dec 28 12:17); DAEX 5 lanes, 2 busy, 8 errors last hour, sequence now ~705/719 (was 685/699 at 09:12); Agent37 `LOW_NO_FEEDER`, depth 0, balance <redacted>, **2 busy** (no longer fully idle); Runpod `MONITOR`, latest artifact age 838 m (14h), GB-175 reports 2 procs running.
- **This sweep slot:** `q7` launched 10:19:47 from `00_FBQ-LLMR-chief_of_staff_sweep-20261229-0700.txt`; the earlier 09:23 report for the same path is non-tracked and is refreshed here. No new failures between 09:23 and 10:20; `top_bets_prep` 0900 wrote its report at 09:32 (may need a separate look at the $28 already exposed today it reports).
- **Unchanged since 09:12:** Claude lane dark, Agent37 no registered feeder, Odds API harvester restart loop, 7 of 9 `STATUS.md` stale, `OPEN_ITEMS.md` 58h stale, `STATE.md` Dec 8 content, `FRESHNESS.md` 59h stale, `EXPLORATION_LOG.md` 0 bytes, Pre-Flight all-BLOCK audit, 5 new Dec 29 fills ($24.8451 per ledger 07:45). All §2–§5 items still stand.

---

## 1. Running vs stalled (heartbeats / file mtimes, ages at 09:12 PT)

### 1a. Dispatcher, compute lanes and watchdogs

| Loop | Heartbeat / evidence (mtime) | Age | Verdict |
|---|---|---:|---|
| LLM-routine dispatcher (`GB-174`) | `ops/llm_routine_dispatcher/heartbeat.json` 09:05:38; `dispatcher.log` 09:00; `failover_status.json` 09:12:15 | 6 m / 0 m | **RUNNING**; `state.json` shows 19 slots dispatched Dec 28 07:50 → Dec 29 09:00, all `queued`, none recorded completed |
| Fleet health supervisor | `ops/FLEET_HEALTH.json` 09:11:35 (cycle 479, 120 s) | 0 m | **RUNNING**; GREEN=31; RAM 0.78 GiB (`ram_low`), disk 81.8% |
| GB-175 paid-lane refill watchdog | `compute_lanes_gb175/watchdog_state.json` 09:12:04; `watchdog.log` 09:07:10 | 0 m / 5 m | **RUNNING**; enqueued Agent37 wave 13 at 09:07 |
| Claude zero-idle watchdog + workers 2–8 + drain loop | `claude_architect/zero_idle_watchdog.log` 09:11; `worker{2..8}.log`, `drain_loop.log`, `runs.jsonl` 09:12 | 0–1 m | **LOOP ALIVE / LANE DARK**; `queue.json`: 816 completed, 15 `queued`, 8 `rate_limited`, 2 `failed`; `failover_status.json`: 0 completions 30 m, 27 rate limits, `backoff_active`, last done Dec 28 12:17 PM (~21h) |
| Freebuff `nonstop_daemon.py` | `freebuff_runs/logs/nonstop_daemon.log` 09:12:49 | 0 m | **RUNNING, 6/7 active, 27 pending**; but 09:12:20 and 09:12:23 closed `FBQ-942` and `FBQ-946` on "Your free session ended" with 0 writes and auto-requeued (retry 1/2) |
| OpenCode daemon | `freebuff_runs/logs/opencode_00.log` 09:12; `opencode_daemon` GREEN (1.8 m) | 0 m | **RUNNING**; 27 queued |
| DAEX 24/7 daemon | `daex_cloud/daex_247_daemon.log` 09:11; `daex_247_state.json` 08:59 | 1 m / 13 m | **RUNNING**; 5 lanes, 2 busy, sequence 685 / generated 676, 6 errors last hour |
| Agent37 24/7 daemon | `agent37_fleet/` newest file 12-27 23:24; `FLEET_HEALTH.json` 09:11 | 33h48m / 0 m | **DAEMON ALIVE, QUEUE EMPTY**; `queue=0`, `balance=<redacted>`, `busy=0`, `idle 6.5 m`, `refill cooldown`; `PROGRESS_VELOCITY.md` flags `ZOMBIE_ALIVE` (last real artifact 05:43, 204 m); GB-175 reports `gb175_inverse_nearmiss_wave13` running 1 |
| Runpod GPU | newest local artifact `runpod_gpu/batch20_highprob_out/` 12-27 13:49; `FLEET_HEALTH` latest artifact 769 m; `watchdog_state.json` 09:12 | 43h23m / 12h49m | **PARTIAL / UNVERIFIED**; GB-175 says pod `tnxn88y9pb1y45` `running`, 2 procs; `PROGRESS_VELOCITY` does not list runpod as a separate producing lane |
| Odds API historical backfill | `odds_api_backfill/harvest.log` 09:12:40 (14.7 MB) | 0 m | **RESTART LOOP**; `stopped: phase phase2 cap 1000000 reached`; `spent_total=1076240 remaining=3921364`, 0 new calls per pass |
| Alpha scanner + hidden-sharp crawler | `alpha_scanner/alpha_scanner.log` 08:38, `hidden_sharp_crawler.log` 08:39 | 33–34 m | **RUNNING** (was stall-restarted 05:03); hidden-sharp still 11 unchanged candidates |
| Sharp-wallet pyloop | `ops/paused_routines_pyloops/sharp_wallet.log` 09:12:25 | 0 m | **RUNNING** |
| Model Continuous (`fb_mc_r594`) | `model_continuous/round_594/PREREG.md` 09:00; `supervisor.log` 08:39 | 12 m | **RUNNING** |
| Blaine-clone / Dreamer | `dreamer/CONTRARIAN_BACKLOG.md` 07:44; `blaine_clone_247` GREEN (206 m) | 1h28m | **RAN**; `CONTRARIAN_BACKLOG` fresh, `EXPLORATION_LOG.md` 0 bytes |

### 1b. Coordination, grading and data loops

| Loop / file | mtime | Age | Verdict |
|---|---|---:|---|
| `chief_of_staff/OPEN_ITEMS.md` | Dec 26 23:21 | **57h51m** | **STALLED** — no CoS ledger entry since Dec 26 11:21 PM PT; last entries cover `CoS-102`–`109` |
| `chief_of_staff/STATE.md` | Dec 15 20:37 | **13d 12h** | **STALLED** — still Dec 8 objectives ("$1 parlays only", 5x4 grid, CoS-001..025 in flight), contradicts current orders |
| `chief_of_staff/TEAM_CHARTER.md` | Dec 15 20:37 | 13d 12h | Static charter; no newer sections |
| `chief_of_staff/CHECKLIST.md` | Dec 16 12:23 | 12d 20h | Stale coaching checklist |
| `data_guardian/FRESHNESS.md` | Dec 26 21:10 | **59h02m** | **STALLED** (recurring `CoS-103`); `freshness_local.jsonl` 08:03 (1h09m) is green, so the report file is the gap |
| `line_movement/STATUS.md` | Dec 29 01:48 | 7h24m | **RAN**, but "2026-12-28 day: no closed legs", 0 newly closed; 30,545 rows; "Blocked on: nothing" (suspect, §2.7) |
| `loss_autopsy/legs_all.jsonl` | Dec 29 08:22 | 50 m | **STALL CLEARED** (was 47h stale on Dec 28); `LESSONS.md`, `MISS_PATTERNS.md`, `autopsy_2026-12-29.md` all 08:22 |
| `coaching/COACHING_LOG.md` | Dec 29 08:22 | 50 m | **RUNNING** (4h Blaine-proxy audit at 08:25) |
| `results_grading` / `bankroll_scaling/LEDGER.md` | Dec 29 07:45 | 1h27m | **RUNNING** (Dec 29 morning settlement check 07:43; 5 new Dec 29 fills at 07:28–07:29, all-in $24.8451) |
| `dabble_tracking/STATUS.md` | Dec 28 15:22 | 17h50m | **STALE** (held 16-leg slip `2026-12-28_dabble16_1521`, 0/16 allowed, payout below floor) |
| `matchup_features/STATUS.md` | Dec 28 07:23 | 25h49m | **MARGINAL** (CoS-100 paid feeds 26/26 CSVs pass (9,631 rows), 100% team match; CoS-095B NBA impact priors 0/48 groups pass, no promotion) |
| `alpha_scanner/EXPLORATION_LOG.md` | Dec 27 21:54 | 35h18m | **NEVER WRITTEN** — 0 bytes; 15% open-exploration rule unlogged |

### 1c. Every `research/*/STATUS.md` (first 3 lines, mtime)

| File | mtime | Age | 3-line gist | Current? |
|---|---|---:|---|---|
| `line_movement/STATUS.md` | Dec 29 01:48 | 7h24m | Nightly CLV close fill (`clv_ledger.py`, `snapshots.db` read-only) for Dec 28; 30,545 rows, 0 newly closed, no closed rows still have blank `slate_date`; blocked on nothing | **Yes** |
| `dabble_tracking/STATUS.md` | Dec 28 15:22 | 17h50m | Dec 28 3:22 PM held 16-leg slip (6 NHL/10 NBA), avg market 73.3%, est payout 0.215x, `PAYOUT_BELOW_FLOOR`; builder v2.1 fix; 0/16 provenance allowed, held/not delivered | Stale |
| `matchup_features/STATUS.md` | Dec 28 07:23 | 25h49m | CoS-100 Dec 28 paid feeds 26/26 CSVs pass (9,631 rows), 100% team match; CoS-095B NBA impact priors 0/48 groups pass, no promotion | Marginal |
| `blindspots/STATUS.md` | Dec 26 07:58 | 2d 13h | Header says "Updated Dec 9 2026 1:35 AM PT" | **No** |
| `edge_scout/STATUS.md` | Dec 17 00:14 | 12d 9h | "structural-edge pivot", Dec 17 | **No** |
| `leg_provenance/STATUS.md` | Dec 15 20:38 | 13d 12h | Labels section, Dec 9 | **No** |
| `preflight/STATUS.md` | Dec 15 20:37 | 13d 12h | Gate protocol, Dec 9 | **No** |
| `correlation/STATUS.md` | Dec 15 20:37 | 13d 12h | Correlation Analyst status, Dec 9 | **No** |
| `daily_grading_2026-11-06/STATUS.md` | Dec 15 20:27 | 13d 12h | Dead Nov 6 folder | **No** |

**Only 2 of 9 are current.** Any bot reading STATUS files for state is reading 1–19-day-old instructions.

### 1d. Dispatch ledger checkpoint

`dispatch_ledger.jsonl` (19 rows) records only `result: queued` — there is **no completion/failure callback** in the ledger, so "queued" is not evidence a report was written. Confirmed completed dispatcher routine reports in `ops/llm_routine_dispatcher/reports/`: `edge_research` 0615 (07:29), `web_research` 0830 (08:35); `dabble16_prep` 1445 (Dec 28 15:17), `edge_research` 1515 (Dec 28 15:42), `web_research` 2030 (Dec 28 21:09), `edge_research` 0615 (Dec 28 07:58). **No CoS-sweep report exists after Dec 28 0700**; `top_bets_prep|2026-12-29|0900` was just launched at 09:12:23.

---

## 2. Bottlenecks and proactive fixes (proposals only)

### 2.1 RAM 0.78 GiB at 09:11 — the root bottleneck (eased to 3.41 GiB by 10:20; CoS-108 floor 3.0)

- **Evidence:** `FLEET_HEALTH.json` 09:11:35 `mem_available_gib: 0.78`, `ram_low: true`, floor 3.0 GiB; dispatcher heartbeat 09:05 `mem_avail_mib: 763`; 16.3 GiB disk free. By 10:20:59 it is 3.41 GiB (`ram_low: false`) and 15.1 GiB free. CoS-108 mandates `>= 3 GiB` at all times; the larger P1 Freebuff specs (942–946) churned on 6/7 active sessions while 21–27 jobs wait, and the headroom is still thin (+0.41 GiB).
- **Proactive fix (owner: fleet supervisor / Freebuff daemon maintainer):** enforce `RAM_BUFFER_MIB=3072` in the watchdog (currently ~2560) so non-critical spawns hold until the 3 GiB floor is genuinely restored; pause *new* P2/P1 launches until `MemAvailable >= 3072`, keep existing 5–6 sessions draining, and route heavy joins/sweeps to Agent37 ($102.68 available) rather than the control plane. Do not kill or restart any loop to recover RAM (standing order 21).

### 2.2 Claude rate-limit blackout + self-feeding follow-through recursion

- **Evidence:** `failover_status.json` 09:12 — `backoff_active`, `rate_limited_27x_no_completions_30m`, `completions_20m/30m: 0`, 22 queued, last done Dec 28 12:17 PM; `queue.json` has 8 `rate_limited` (CLA-814..821) and 15 `queued` (CLA-822..836). **23/23 open items** are "Follow-through on report: CLA-…" 3rd-pass descendants of the Live/Sharp lineage, unchanged from Dec 28 §2.1. The Dec 28 fix (exclude self-generated follow-throughs, drop template headings, gate on `hypothesis_families.jsonl`) was **not applied**.
- **Proactive fix (owner: Claude Architect maintainer):** apply the Dec 28 §2.1 filter now; mark CLA-814..836 `superseded` or `dropped` rather than retrying them on Opus, which is burning the only remaining Claude throughput on a `DEPRIORITIZE_NOTHING_BURGER` family (274 versions, dead-end 0.88). Refill from `dreamer/CONTRARIAN_BACKLOG.md` (top 3: FIN-03, GT-02, SUR-02), which is fresh at 07:44.

### 2.3 CoS-sweep failover fails repeatedly on tier-1 Freebuff

- **Evidence:** `logs/00_FBQ-LLMR-chief_of_staff_sw_q{2..6}.status.json` and `00_FBQ-LLMR-chief_of_staff_sweep.status.json` — **6 straight closures** (Dec 28 13:11, 13:39, 13:57 "Not enough hours", 19:04 "Not enough hours", Dec 29 07:32, 07:40), all `done_file_exists: false`, "last study write never". A retry `q7` launched 10:19:47 and is running as this refresh. Three duplicate copies of the Dec 29 0700 prompt were launched at 07:08; one is claimed. This is why there was no sweep for ~26h.
- **Proactive fix (owner: GB-174 dispatcher / `claude_failover.py`):** for `chief_of_staff_sweep`, skip `failover_freebuff` tier-1 when `freebuff_backoff_reason` contains `hours_exhausted` or when the previous 2 sweeps closed with 0 writes; route directly to the healthy Opencode/DAEX tier (as this run did) or wait for the Claude lane. Cap CoS-sweep queue launches to 1 canonical file per slot.

### 2.4 Agent37 idle with $102.68; Runpod unverified; DAEX 6 errors/h

- **Evidence:** `FLEET_HEALTH.json`: `agent37` `LOW`, `queue=0`, `refill cooldown`, `balance=<redacted>`, `idle 6.5 m`; `PROGRESS_VELOCITY.md`: `agent37 ZOMBIE_ALIVE` (last real output 05:43, 204 m), tracked spend in `hypothesis_families_summary.md` only $0.0654. Runpod: `watchdog_state.json` 2 procs running, but `research/runpod_gpu/` has no artifact since Dec 27 13:49 (43h) and `FLEET_HEALTH` latest artifact 769 m. DAEX: 5 lanes, 2 busy, 6 errors last hour.
- **Proactive fix (owner: Agent37 / Runpod / DAEX lane leads):** move the CPU-heavy contrarian wave (`SUR-02` blowout-benching survival, `FIN-03` RFQ inventory skew on `fbq404_work/shadow_sim.parquet`) onto Agent37 Tier 2 once cooldown clears — it is the designated CoS-108 compute plane and fully funded. For Runpod, have GB-175 confirm that the 2 procs are producing current-wave output rather than idle billing, and collect/download before any teardown. For DAEX, inspect the 6 hourly errors before dispatching more auto-waves (676 generated with only 1–4 quick finishes per lane).

### 2.5 Odds API backfill restart loop (unchanged since Dec 28)

- **Evidence:** `harvest.log` 09:12:40, now 14.7 MB (up from 9.6 MB Dec 28 07:56): `stopped: phase phase2 cap 1000000 reached`, `spent_total=1076240 remaining=3921364`, 0 new calls per relaunch, one attempt per minute. Phase 3 (~1.15M budgeted credits) never starts.
- **Proactive fix (owner: `zero_idle_watchdog.py` maintainer):** treat any `stopped:` status as terminal in the relaunch guard. Whether to spend the remaining 3.92M credits on phase 3 is a Blaine decision (§3, D7).

### 2.6 Coordination files stale; exploration rule unmet

- **Evidence:** §1b/1c; `EXPLORATION_LOG.md` 0 bytes since Dec 27 21:54 (35h), despite the CLAUDE.md 15% open-exploration schedule; `STATE.md` still tells every bot "$1 parlays only" and lists Dec 8 items in flight; `OPEN_ITEMS.md` has no Dec 27–29 entries.
- **Proactive fix (owner: next interactive Chief of Staff / Grok at 7:37 PM PT reset):** rewrite `STATE.md` from the current orders (research-only hold, protected picks on for Kalshi parlays, 16-leg Dabble, dollar stakes), append this sweep's open items to `OPEN_ITEMS.md`, and refresh the 7 stale `STATUS.md` headers with "STALE — see sweep 2026-12-29 0700" so no bot acts on Dec 9–17 instructions. Add a daily `exploration` slot whose sole output is 3–5 bullets in `EXPLORATION_LOG.md`.

### 2.7 Data freshness / CLV false-negative risk

- **Evidence:** `data_guardian/FRESHNESS.md` 59h stale while `freshness_local.jsonl` is 1h old; `line_movement/STATUS.md` 01:48 again reports "2026-12-28 day: no closed legs", 0 newly closed, 30,545 rows, "Blocked on: nothing", even though 30 Dec 28 tickets settled (Results & Grading 07:45). Dec 26 `CoS-109` flagged blank `event_id`/`slate_date` on Dec 27–28 Kalshi ladders.
- **Proactive fix (owner: Data Guardian / Line Movement):** regenerate `FRESHNESS.md` from the fresh local JSONL (no DB needed); check how many Dec 28 CLV ledger rows have blank `event_id`/`slate_date` and label the status `BLOCKED_ON_EVENT_ID` if nonzero instead of "nothing". This is a plausible false negative, not a confirmed join failure — no DB was opened to verify.

### 2.8 Pre-Flight BLOCK/override drift (false-positive gate)

- **Evidence:** `results_grading/preflight_audit_2026-12-28.md` (8:18 PM): 30 of 31 settled Dec 28 tickets `BLOCK` and placed anyway; 2,893 UNVERIFIED checks; `research/preflight/REJECT_LOG.jsonl` still stale since Dec 23 (0 entries); Dec 29 morning check: all 5 new fills `UNVERIFIED`. `calibration/2026-12-29.md`: 213/239 distinct decided Dec 28 legs hit (89.1%) vs 89.1% average ask, but **every lost ticket had >= 2 missed legs**, so the audit's per-leg BLOCK flags did not translate into a usable pre-bet veto.
- **Proactive fix (owner: Pre-Flight Checker / Results & Grading):** treat an always-BLOCK gate as a **false positive** rather than protection; recalibrate to a small set of hard, passable checks (calibrated_p provenance, fill/fair >= 0.60, duplicate NO-leg guard) and write `REJECT_LOG.jsonl` daily. Keep the ≥0.60 floor hard (per CoS-101). Until recalibrated, stop logging 2,900 UNVERIFIED checks as signal.

---

## 3. Open items that need Blaine's decision

Carry-forward from Dec 28 §3, annotated with current state. **Nothing here is executed or sent.**

| # | Decision | Current facts (derived files only) | Safe default if no answer |
|---|---|---|---|
| **D9 (NEW, highest)** | **Is the Dec 27 12:36 PM research-only HARD OVERRIDE still in force for Grok Bot, and who is authorized to place live Kalshi tickets?** | CLAUDE.md override + handoff say no live bets until Blaine says otherwise; Grok's routines were paused until Dec 29 7:37 PM PT. Yet `bankroll_scaling/LEDGER.md` 07:45 records **5 new Dec 29 fills at 07:28–07:29 AM ($24.8451)** and Dec 28 settled 31 tickets ($150.0890 staked, −$148.1290 net). This worker placed none. | Carry the override strictly for Claude/Opencode research; log Grok Bot's live activity as separately authorized and do not infer a lift of the override. |
| **D1** | **Adopt untracked `36ZKWPHWD` into tracking?** | Dec 27 8:06 PM PT 2-leg Dec 28 combo (BOS ML YES + TOR ML YES, $0.9967), no Pre-Flight receipt; ledger now records it as "skipped Pre-Flight and won" ($1.96 payout, the only Dec 28 win). Still untracked in form. | Treat as Blaine's manual ticket; keep tracked-untracked notation, no action. |
| **D2** | **Keep, recalibrate, or retire the always-BLOCK Pre-Flight audit?** | 30/31 Dec 28 BLOCK overrides, 2,893 UNVERIFIED, 0 false rejects; gate never passes, so it protects nothing (§2.8). | Recalibrate to 3 hard passable checks; preserve fill/fair >= 0.60. |
| **D3** | **Were any `D27_*` tickets placed after the 12:36 PM override?** | No placement timestamps in the `combo_fill` keys previously read; Dec 29 morning ledger does not resolve this. | Results & Grading decodes UUIDv7 order IDs to fill ms and logs placement time; no betting action. |
| **D4** | **Attribute the two 7:23 PM Dec 27 cash-outs** (`<redacted>`, `+$260.82`, left $1,003.95 on the table at settlement) | No new attribution; auto-cash-out remains OFF. | Assume manual by Blaine; hold-vs-cash-out remains research-only. |
| **D5** | **Unexplained +$25.00 on `exchange_index 0`** | Still flagged at Dec 29 07:43 AM (`ex0 $25.0000 + ex1 $314.6225 = $339.6225`). Matches the Dec 26 <redacted> withdrawal amount but is **unverified**. | Leave flagged; only Blaine can view Kalshi transfer history. |
| **D6** | **Runpod pod billing / idle teardown** | GB-175 state 09:12 says pod `tnxn88y9pb1y45` has 2 running procs, but `research/runpod_gpu/` has no artifact since Dec 27 13:49 (43h) and `FLEET_HEALTH` says latest artifact 769 m. | Verify output is current before paying another hour; tear down idle pods only when confirmed. |
| **D7** | **Odds API phase-3 harvest: spend ~1.15M of 3.92M remaining credits, or end backfill?** | Phase 2 capped at 1,000,000; 1,076,240 spent; harvester relaunches every minute with 0 calls (§2.5). | Mark backfill terminal (`stopped:`), hold phase 3 pending explicit spend approval. |
| **D8** | **Out-of-scope tennis routine (Edge Scout heavy-fav)** | Core six sports only; Dec 28 §3 D8 unresolved in derived files. | Stop the tennis variant. |
| **D10 (NEW)** | **Historic Polymarket L2 depth vendor (WR-0830-01) and DAEX Medium+ credits** | `00_LLMR-web_research-20261229-0830.md` flags an offer only: no dataset, price, license or coverage window. `CLAUDE_HANDOFF` notes 6,100 DAEX Pro credits unused pending Medium+ approval; DAEX currently 6 errors/h on 5 Small lanes. | No purchase, no external contact, no Medium+ spend; keep as vendor/tooling lead only. |

**Not Blaine decisions (owner-side, carried open):** `CoS-104` (Bet Placer: same-side game-outcome stacking guard, unanswered since Dec 26 4:20 PM PT — no new BP commit seen in the ledger checked); `CoS-108` local gap (`scripts.rebuild_freezes` spawned by `scripts/kalshi_refresh_loop.sh`); `CoS-109` blank `event_id` join (§2.7). All are paused/owner-owned and need no Blaine input.

---

## 4. Duplicate or conflicting work across workers

| # | Conflict / duplication | Workers | Evidence & recommended resolution |
|---|---|---|---|
| **X1** | **Follow-through recursion on a retired/de-prioritized family** | Claude `auto_replenish.py` vs Dreamer ROI ledger | All 23 open CLA items (CLA-814..836) are 3rd-pass follow-throughs; `hypothesis_families_summary.md` (07:44) marks 4 families `RETIRED_DEAD_END` (`calibration_probability_models` 1,141 versions/0.91 dead-end, `microstructure_rfq_timing` 910/0.86, `matchup_dominant_side` 336/0.91, `1q_1h_mispricing` 264/0.98) and 3 `DEPRIORITIZE`. Gate generation on family flags and depth 1 (§2.2). |
| **X2** | **1Q/1H still running after retirement** | Blaine-clone / Freebuff `00_FBQ-FS-...-1q_1h*`, `edge_research` ER3-13 (KILL) vs ROI ledger | `1q_1h_mispricing` = RETIRED_DEAD_END (264 versions, best fwd t 1.10); the Dec 27 EE directive explicitly requested 1Q/1H, so Blaine's directive wins, but require new data (Dec 28 paid feeds) and cite the 264 prior versions rather than re-running the same scan. |
| **X3** | **Mirrored backlog across Freebuff and OpenCode** | Freebuff daemon & OpenCode daemon | `FLEET_HEALTH.recent_actions` always queues the same `.md` to freebuff and `.txt` to opencode in pairs (07:29, 07:39); both queues now sit at 27 pending. Two lanes are solving identical specs while RAM is 0.78 GiB. Partition by family or route half to Agent37. |
| **X4** | **Same contrarian topic in three places** | Dreamer `CONTRARIAN_BACKLOG` (SUR-02 blowout-benching survival), Coach `AP-2026-12-29-0014` → `FBQ-AC1229-1` (blowout-regime mixture, file modified 07:07), `edge_research` ER3-26 (marked "in progress, no peek") | Overlapping blowout-regime dependence work. Designate one owner (Devon/Maya on Freebuff) and make ER3-26 a read-only consumer of its output, to avoid double multiplicity exposure. |
| **X5** | **Maker-fill / adverse-selection re-derived on multiple lanes** | DAEX auto-waves `auto-000669/674/676-maker-fills`, Freebuff `FBQ-939` (no maker-fill edge, ROI −1.75%, CI crosses 0), CoS-064 | CoS-064 mandates `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection for any maker ROI/EDGE claim; `edge_research` 0615 §5.10 notes `shadow_sim.parquet` lacks NFL/NCAAF/MLB/NHL-total rows. Require the shared simulator and series coverage check on every lane before any maker claim. |
| **X6** | **Sharp-consensus / hidden-sharp monitoring on 5 loops** | `alpha_scanner`, `hidden_sharp_crawler`, `sharp_wallet_monitor`, web research WR-0830-06, DAEX `sharp-discounts` waves | Hidden-sharp count unchanged at 11 candidates; 6,812 Reddit threads yielded no new alpha (`WR-0830`); `sharp_line_signals.md` was negative. Consolidate to one deduplicated watch list; do not feed ungraded live consensus into leg selection. |
| **X7** | **Coordination state contradicts live orders** | `chief_of_staff/STATE.md`, `CHECKLIST.md`, `dabble_tracking/STATUS.md` vs `BLAINE_STANDING_ORDERS.md` / `CLAUDE_HANDOFF` | STATE says "$1 parlays only" and Dec 8 in-flight items; handoff says $5.00 default ladder, Protected Picks ON, research-only override. Replace stale headers (§2.6). |
| **X8** | **CLA-353 duplicate risk** | Claude queue (`failed`) vs DAEX Lane 44 (MLB TTO quick-hook) | Carry-forward from Dec 28 X4: if DAEX Lane 44 harvested CLA-353, mark it `superseded_by: daex_lane44` and never requeue. |
| **X9** | **Duplicate CoS-sweep queue entries** | Dispatcher + Freebuff daemon | Three Dec 29 0700 prompt copies launched (`00_FBQ-…`, `1798558637_…`, `1798559603_…` claimed) on top of q2–q6 retries; earlier Dec 28 1300 had 4 copies. One canonical job per slot (§2.3). |

---

## 5. Near-miss lines, inverse sides, and false-positive flags

Quoted only from already-written grading/research reports; **no new backtest, no synthetic-ask ROI claim, no maker claim**.

- **Dec 28 settlement context** (`research/calibration/2026-12-29.md`): 213/239 decided legs hit (89.1%) vs 89.1% average ask, yet 30 of 31 tickets lost ($−148.1290). Recurring kill legs across many tickets: **Detroit wins by over 1.5 goals NO @ 0.93** and **Detroit over 5.5 goals NO @ 0.99**; near-miss/unstable side in `D28_CONV` was **Carolina over 4.5 goals NO @ 0.69** and **Winnipeg over 2.5 goals YES**, with player misses **Cameron Johnson 1+ threes YES @ 0.86**, **Cameron Johnson 10+ PTS+REB+AST YES @ 0.91**, **Michael Porter Jr. 4+ rebounds YES** and **LaMelo Ball 3+ threes YES @ 0.66** (raw `model_p` 0.6515–0.8253, below the 80% floor, no calibrated probability). **Inverse side of each line:** the opposite YES/NO counterpart would have cleared comfortably on the Detroit and Carolina games (the NO side that failed implies the YES side hit), so these are same-game outcome-stack failures rather than isolated prop near-misses; the mirror ask still pays the same exact fee and is not a free hedge.
- **Near-miss / inverse registry** (`00_LLMR-web_research-20261229-0830.md` §6): only quantitative-looking items are 63.6% win rate on n=85 (no ROI/fees → KILL) and a 2-vs-1 sharp consensus on Heat/Mavs O232.5 (live, ungraded, survivorship-biased → live observation only); every listed mirror is fee-heavy, none is a free win.
- **False-positive flags (do not trust):** (1) **"always BLOCK" Pre-Flight** and **"Blocked on: nothing" CLV ledger** (§2.7, §2.8); (2) **30-ticket winner's-curse / max-model-gap leg** (−5.89 pp vs ask, n=301, only ticket-clustered CI excludes zero — construction warning, not an edge); (3) **Q12/Q18 same-player all-UNDER +83%/+157% F3 ROI** is a product-of-asks benchmark, not executable — real RFQ haircut median 0.64 and only 17 ET dates; (4) **1Q/1H near-miss cells** from 91 variants with 0 BH hits; (5) **NCAAB alt-spread cushion** sign-flips Dec 3–12 (+5.37%) vs Dec 16–23 (−3.48%); (6) **"health ok" / 31 GREEN daemons** while RAM is 0.78 GiB and the odds harvester restarts every minute; (7) **"launched" counts** on Freebuff (q2–q6 all 0 writes); (8) **Dec 27 +$432.48 / +476% ROI** was two cash-outs against 27 losses, n=2 wins — no edge signal.

---

## 6. Compliance statement

Research and coordination only. No Kalshi/RFQ/Dabble order was placed, modified, accepted or declined; no live model or production code edited; no external message sent; no process started, restarted or killed; no SQLite database or protected file opened; no port 8787 call; no credentials or environment variables read; no git commit or push. No files were changed except this report (`git ls-files --error-unmatch` confirmed the target path is not git-tracked).