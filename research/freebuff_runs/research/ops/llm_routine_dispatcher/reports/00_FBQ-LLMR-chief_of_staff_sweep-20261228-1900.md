# Chief of Staff Sweep — 2026-12-28 1900 PT

**Mode:** coordination notes only. No messages sent, no processes touched, no files changed outside this report, no SQLite opened, no bets/orders/RFQs, no git commit or push. All facts come from derived files on disk (markdown, JSON, logs) as of ~19:03 PT Dec 28. All cited runs predate any holdout boundary; no backtest was run in this sweep.

**Inputs read:** `research/*/STATUS.md` (9 files), `research/chief_of_staff/{OPEN_ITEMS,STATE,TEAM_CHARTER}.md`, `research/ops/llm_routine_dispatcher/{dispatch_ledger.jsonl,state.json,failover_status.json,heartbeat.json,dispatcher.log}`, `research/ops/{FLEET_HEALTH.md,FLEET_HEALTH.json,PROGRESS_VELOCITY.md,BACKUP_BOT_LARGE_STALE.json,fleet_runtime/state.json}`, `research/freebuff_runs/logs/*` (status JSONs, nonstop daemon log, opencode cron log), `research/ops/llm_routine_dispatcher/reports/*`, recent git log.

**Input freshness caveat:** `STATE.md` and `TEAM_CHARTER.md` are dated Dec 15; `OPEN_ITEMS.md` last entry is **Dec 26 9:51 PM PT**. The ledger has no Dec 27–28 entries, so the ledger is ~2 days behind the live state below.

---

## 1. Running vs stalled

### Running and healthy (from FLEET_HEALTH cycle 267–268, 18:59–19:01 PT)

- **Fleet supervisor:** 30/30 daemons GREEN; dispatcher pid 1427064 alive, heartbeat 19:02 PT. Dispatcher log shows slots firing on schedule; latest is this `chief_of_staff_sweep|2026-12-28|1900` (failover_freebuff).
- **Freebuff/OpenCode compute lane:** PRODUCING (37 real artifacts last hour per PROGRESS_VELOCITY). 6–7 active freebuff sessions; opencode quota rolling 4%, weekly 13%, monthly 60% (holding claim `monthly_ahead_of_pace`, tier `free_overflow`). Deepseek fallback ready ($10 balance, $0 spend today).
- **DAEX cloud:** PRODUCING (4 last hour, 5 queued, 5/5 lanes up; 6 errors in last hour).
- **Forward tracker:** PRODUCING (18:12 output), 46.9 min since last.
- **Alpha scanner / hidden sharp crawler:** PRODUCING (18:42 / 4.5 min heartbeat).
- **NCAAB/CBB capture:** PRODUCING (18:40).
- **Results & Grading:** ran 18:14 PT evening check; 2 settled Dec 28 tickets, cash <redacted>, 29 open.
- **Line Movement (CLV nightly):** last run Dec 28 1:46 AM, status "blocked on nothing"; ledger 30,545 rows.
- **Freebuff queue refill:** FLEET_HEALTH shows freebuff depth 7, opencode depth 6, claude_architect 16–23, daex 5.

### Stalled, degraded, or zombie

| Lane / item | Evidence | Status |
|---|---|---|
| **Claude Architect lane** | `failover_status.json` 19:01: backoff active, 28 rate-limit hits / 0 completions in 30 min, 23 queued, last completion **12:17 PT**, ~59 min backoff left. PROGRESS_VELOCITY: ZOMBIE_ALIVE, last real artifact 12:20 PT (**~6.7 h**), 23 waiting | Down, not recovering on its own. Failover reroutes the routine slots. |
| **Agent37** | Queue depth 0 (floor 1), refill cooldown; ZOMBIE_ALIVE, last artifact 16:24 PT (~2.6 h), 3 waiting | Stalled; low priority while other lanes have capacity. |
| **Runpod GPU** | FLEET_HEALTH: MONITOR, latest artifact age **1,812 min (~30 h)**, `gb175 status=pod_unreachable procs=None` | Likely dead/stale; needs owner check before anyone plans on it. |
| **Freebuff job `FBQ-FS-20261228-1733-0023_matchu`** | status `submit_failed` at 19:02 | Submit failure; will need retry. |
| **Freebuff job `00_FBQ-CLONE-20261228-1818-barel`** | `closed_by_daemon` at 18:59: "Your session ended before this request started", 0 writes, 1974 s | Closed with no output; a repeat of the CoS-022 session-end pattern. |
| **CoS sweep 0700** | dispatch_ledger queued to `claude`; no report in `reports/`; claude down since 12:17 | **No report produced.** |
| **CoS sweep 1300** | queued to `failover_freebuff`; `00_FBQ-LLMR-chief_of_staff_sw_q3.status.json` = `closed_by_daemon`, `limit_seen: true`, "Not enough hours", 0 writes; launched 4 times (`queue/launched` has 4 copies) | **No report produced.** This 1900 report is the first CoS sweep report since 15:17. |
| **Pre-Flight gate records** | `research/results_grading/preflight_audit_2026-12-28.md`: `REJECT_LOG.jsonl` stale since Dec 23 (0 Dec 28 rows), no `2026-12-28_*.md` pass files, only receipts | Gate receipts exist, but the pass log and reject log are not being written. |
| **OPEN_ITEMS.md** | Last entry Dec 26 9:51 PM PT; file mtime Dec 26 23:21 | Ledger not updated for 2 days. |
| **Dabble tracking / held slip** | STATUS 15:22 PT: 16-leg slip `2026-12-28_dabble16_1521` held, not delivered, not placed; prep report at 15:17 flags `PAYOUT_BELOW_FLOOR` + `BELOW_PROB_FLOOR` | Held; see section 3. |

---

## 2. Bottlenecks and proactive fixes

1. **RAM floor repeatedly broken (CoS-108).** Fleet supervisor cycles show MemAvailable swinging 0.8–4.8 GiB within minutes (18:52 1.97 GiB, 18:59 **0.80 GiB**, 19:01 4.77 GiB). The floor is 3 GiB; FLEET_HEALTH itself says "non-critical spawns paused" at 0.8 GiB.
   - **Fix:** keep heavy Python off the box per CoS-108 (Agent37/Runpod/DAEX). The swings match freebuff/opencode session starts plus browser/capture bursts. Have the freebuff daemon cap concurrent research sessions at 5 (not 6–7) until RAM stays ≥3 GiB for 30 min. Do not restart anything without the owner; this is a note for the fleet supervisor owner.
2. **Claude down → failover is carrying all routine output, and two CoS sweeps were lost.** Failover works (0 pending LLMR stuck, freebuff reports 15 in 90 min), but `closed_by_daemon` "hours exhausted" on q3 lost the 1300 report, and the clone session closed with 0 writes.
   - **Fix:** for failover_freebuff routine slots, add one retry on `closed_by_daemon` with `limit_seen: true` (as is already done for the CoS-022 session-end case), and route the report path check (file exists) before marking the slot done. Note: the 1300 brief was launched 4 times in `queue/launched` — dedupe launches by slot key to avoid duplicate sessions.
3. **Freebuff submit failure + zero-write closes.** `0023_matchu` submit_failed, `barel` clone closed with 0 writes, `0018_ml` went idle without a done file (its report was written at 18:48).
   - **Fix:** add a submit retry for `submit_failed` and a "report exists?" check for idle-closed sessions, so the slot returns to queue instead of silently vanishing. (Dispatcher/cron owner.)
4. **Duplicate research topics in the freebuff queue.** Several queued/running studies repeat or closely overlap completed work from today (details in section 4). This burns limited session slots while RAM is tight.
   - **Fix:** before launch, check `research/freebuff_runs/` for an existing report with the same topic key on this date (and same-day near-duplicates); require a "differs from prior report by …" line or drop it.
5. **Pre-flight gate record gap.** Receipts exist, but `REJECT_LOG.jsonl` is stale since Dec 23 and no `2026-12-28_*.md` pass log exists. This makes false-reject and false-pass counting incomplete.
   - **Fix:** owner of the pre-flight routine to confirm the logging path/write permission on the Dec 28 gate; until then, treat "0 false rejects" as unverified.
6. **Dec 28 provenance shows all legs STALE/UNMODELED.** Git log: `leg_provenance: 2026-12-28 kalshi_w1 (0/460 allowed, all STALE; 232 UNMODELED / 239 UNCALIBRATED)`, `kalshi_w2 (0/408 allowed, all STALE)`, `dabble_w1 (0/125 allowed, 125 UNMODELED)`. cbb/cfb freshness checks pass (`data_freshness_check ok` at 17:30), so the STALE tags are likely a quote-time/provenance join issue, not missing feeds.
   - **Fix:** Data Guardian + leg_provenance owner to check why the provenance join marks all Dec 28 Kalshi legs STALE when the 17:30 freshness pass says stale=[]. This is a false-positive flag: do not treat it as a real feed outage without that check.
7. **Runpod pod unreachable 30 h.** No artifact since Dec 27 ~13:00.
   - **Fix:** Runpod lead to confirm pod state and whether the GB-175 watchdog (`research/compute_lanes_gb175/lane_refill_watchdog.py`) is still the right feeder; false-positive risk if the latest artifact path is just stale, not the pod.
8. **Disk:** `/workspace` 82.8% (18.4 GiB free), large protected DBs growing (game_lines 1.2 GB, news_watch 1.1 GB, offfeed 1.4 GB), plus an 821 MB stale HF cache blob (>24 h old).
   - **Fix:** Backup Bot candidate is already reported (`BACKUP_BOT_LARGE_STALE.json`); nothing deleted. The stale HF blob is the only safe deletion candidate listed.

---

## 3. Open items that need Blaine's decision

1. **Dabble 16-leg slip for Dec 28 (or NO-SLIP).** `00_FBQ-LLMR-dabble16_prep-20261228-1445.md`: 9 of 16 drafted legs are NHL goals/assists Less (blocked by the Nov 25 NHL goals Less order and the Dec 3 NHL assists Less 0.5 order), 2 are NFL props (off under CoS-028), and all 16 are `NO_MODEL_P` market-only (calibration registry rejected every eligible model leg: `registry_expired_or_evaluation_not_started`). Under standing rules **no valid 16-leg slip exists**; the recommendation is **NO-SLIP unless Blaine explicitly waives** the standing orders. The slip is held, not delivered, not placed. Also: the visible derived board covers only 6 games (list truncation), so the draft is not a proven global maximum.
2. **Dec 28 losing tickets were Pre-Flight `BLOCK` and placed anyway.** `D28_CONV_100X` (-$4.97) and `D28_CONV_250X` (-$5.00) both lost on Carolina over 4.5 goals NO @ 0.69, and that leg was flagged BLOCK on both receipts (`calibrated_model_p`, `unscreened_price_proxy`). Cash after <redacted>; 29 tickets open. This is a placement-process decision (blocked override policy), not a model call. **Blaine/Grok Bot to confirm** whether BLOCK-override placement stays allowed. Inverse-side note: the losing side was the NO on over 4.5 goals; the YES side needed 5+ CAR goals and won — one line, not a near-miss pattern, but it repeats the "placed-while-blocked" failure mode.
3. **Standing-order waivers for NHL goals/assists Less and NFL props on Dabble.** These are Blaine-set orders; only Blaine can waive them.
4. **Claude Architect capacity.** Claude lane has been down since 12:17 PT (rate-limited, 23 queued). If Blaine wants Claude restored, that is an owner/account decision; failover is working meanwhile.
5. **Unchanged from earlier (no new evidence today):** snapshots.db 30-day trim (blocked by append-only triggers, owner decision), and the Dabble board payout/screenshots (only Blaine can supply).

---

## 4. Duplicate or conflicting work across workers

**Near-duplicate freebuff research jobs (same topic, same day):**
- `FBQ-FS-20261228-0809-0005_umpire_zone_and_totals.md` (08:56) vs `FBQ-FS-20261228-1841-0029_umpire_zone_and_totals` (launched 18:41, running).
- `FBQ-FS-20261228-0809-0009_near_miss_line_inversion.md` (18:27) vs `FBQ-FS-20261228-1901-0033_near_miss_line_inversion` (launched 19:01, running).
- `FBQ-FS-20261228-0809-0011_positive_corr_stacks_v2.md` (18:19) vs `FBQ-FS-20261228-1901-0035_positive_correlation_stacks.txt` (queued 19:01).
- `FBQ-FS-20261228-0809-0001_same_player_points_threes_joint_overs.md` (08:50) vs `FBQ-FS-20261228-1812-0025_same_player_points_threes_joint_overs.md` (18:27).
- `fbqfs2026122817330021_1q_1h_mispricing_report.md` (18:40) vs `FBQ-FS-20261228-1841-0030_1q_1h_team_total_mispricing` (launched 18:41, running) — adjacent, check whether the second adds anything to the first.
- This may be a **false-positive "new work" signal**: the 1841/1901 items look like re-queues of 0809/1733 topics, not new questions. Check the queue generator before counting these as progress.

**Overlap across lanes (different owners, same mechanism):**
- `model_continuous` r587 (NFL key-number 3/7 alternate-spread rungs, sharp tape, all null) vs queued `FBQ-FS-20261228-1812-0027_large_spread_favorite_alt_spread_cushions` and earlier `fbq798/799` extreme alt total/spread veto studies. The r587 lead counterargument (comparator is sharp consensus, not a Kalshi ask) applies to the queued cushion study too.
- `FBQ-FS-20261228-1841-0032_blowout_garbage_time_usage` vs existing `fbq108/fbq590/fbq637` blowout studies and `fbq-ac1228-4_nhl_coach_goalie_pull_eng_shock`; also `1841-0031_empty_net_and_goalie_pull_timing` vs `fbq581` and `fbq-ac1228-4`. These are repeats unless the new angle is stated.
- `fbqfs2026122817330021` 1Q/1H report vs the Edge Research 1515 cycle's `MA-01` period scan and its KILLs (ER2-02..04); the period family was already killed at 85–95c. Do not re-propose period high-price cells without a new mechanism.
- Edge Research 1515 itself: 0 certified winners, 0 PAPER_TEST_READY, 0 Passed OOS in the Edge Scout leaderboard. Several studies today (GH-031/032/033, FBQ-913/914/916/917, AC-1228-6) returned NO EDGE/null; that is consistent, not conflicting.

**Dispatcher launch duplication:** `chief_of_staff_sweep-20261228-1300` appears 4 times in `research/freebuff_runs/queue/launched/` (two timestamped retries plus the plain file), and the 1300 session still closed with 0 writes. Slot dedupe by key would prevent repeated sessions.

---

## 5. False-positive flags (do not trust blindly)

- **Compliance alert** in `opencode_cron.log` 17:56 PT: "possible protected-DB write in opencode_gh033.log". I checked the log line: it is a `sqlite3.connect('file:.../data/odds_hist.db?mode=ro', uri=True)` read-only query (`mode=ro`, SELECT only, no INSERT/UPDATE). **Looks like a false positive.** Suggest the compliance regex exclude explicit `mode=ro` URI connects.
- **"All Dec 28 Kalshi legs STALE"** provenance tag conflicts with `data_freshness_check ok, stale=[]` at 17:30. Treat as a probable provenance-join false positive until Data Guardian checks.
- **Duplicate queue topics** look like new activity in depth counts but repeat completed work (section 4).
- **"30/30 daemons GREEN"** is heartbeat-based: claude_architect shows GREEN while producing 0 artifacts for 6.7 h (PROGRESS_VELOCITY marks it ZOMBIE_ALIVE). Trust PROGRESS_VELOCITY over the GREEN count for output health.
- **CoS sweep 1300 "launched"** did not produce a report; a launch line is not a deliverable.

---

## 6. Scope and standing-order compliance notes

- Protected Picks stay on for Kalshi parlays; Dabble slips must be exactly 16 legs; stakes in dollars. Nothing in this sweep changes any policy or places anything.
- No evaluation data after 2026-12-26 was used for any backtest; Dec 27–28 numbers in this report are operational/grading facts only, from already-written reports (Results & Grading 18:14 PT; dabble_tracking 15:22 PT).
- This report is written to the requested path `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-chief_of_staff_sweep-20261228-1900.md`; the file did not exist before and is not git-tracked (checked with `git ls-files --error-unmatch`).
