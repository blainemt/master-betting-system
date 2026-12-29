# CLA-016 — End-to-End 4-Engine Orchestration Audit

**Scope:** local Python/DuckDB daemons · Claude Max (Fable 5.2 xhigh / Sonnet 5.6 high) · Freebuff Pro 7/7 · OpenCode Go Plus
**Author:** Claude Architect, worker 4 (Fable 5.2, xhigh) · **Evidence snapshot:** Sat Dec 26 2026, 14:15–14:50 PT
**Deliverable type:** audit + target operating architecture. Nothing in production was edited, no daemon was touched, no database was opened, nothing was committed or pushed.

---

## 0. Executive summary

1. **The output end of the pipeline is closed, so upstream compute is not the constraint.** Research volume is high (1,449 finding sections; 539 Freebuff launches in the last 3.6 days), but the funnel ends at zero: 95 `DEPLOYABLE_FIX=True` / 72 `EDGE=True` verdicts → 46 "verified, UNWIRED" ledger rows → **0 in shadow → 0 live**. The certified daily lists have been **empty for every slate since Nov 6 (51 days)**.
2. **The calibration registry is not just expired; it cannot issue.** `valid_until` was Nov 7 (a 24-hour window), but `registry.annotate()` appends the no-certificate reason unconditionally and never sets `real_ticket_eligible=True`. Renewing the date changes nothing. Live waves therefore run on an uncertified `cal_p` whose claims between 0.80 and 0.95 all hit at about 0.89. On a 50-leg ticket that 3.3pp overstatement inflates the believed hit chance about 6.2×.
3. **The Claude tier was run at about 8× its sustainable burn.** Five concurrent workers exhausted the 5-hour allowance in 49 minutes on Dec 26 (estimated allowance ≈ $105 API-equivalent on Max 5x), killing 3 in-flight runs and burning 11 briefs. The original serial pacing (20-minute cooldown) was within 1% of the correct duty cycle.
4. **The parallel Claude runner has four defects.** It drops the reports-only write guard, drops the tool allow-list (Python/DuckDB are denied, including in this session), records no cost telemetry, and classifies outcomes by a prose regex that will re-run any brief whose closing summary mentions rate limits or quota.
5. **Claude is doing the wrong job.** It wrote 28 reports today; 2 of about 1,325 Freebuff prompts cite any of them, and 8 of the 28 had a same-day Freebuff twin on the same topic. The frontier-only work is starved: adversarial audit of positive findings (Blindspots killed at least 6 "deployable" findings in 48 hours) and the certificate-issuer design (CLA-034, queued at priority 3, not yet run).
6. **Freebuff wastes about a quarter of its launches.** 28% end as dead sessions (77–88% of those with zero output), the queue is empty at 23–26% of heartbeats (a 2 h 40 m gap on Dec 26 dropped slot use to 57%), and 123 queue items are stuck in `launched`.
7. **OpenCode Go Plus is over-subscribed 1.69× against its monthly pace**, has a ratcheted $0.008 fallback cap that would hard-stop its workers on any usage-endpoint outage, and runs one free-model worker although 8 healthy $0 models succeed 97.7% of the time.
8. **The glue runs on LLM triggers, not a scheduler.** The closed-loop harness last ran 38 hours ago (6 runs ever); calibration reports cover 57% of days; the Firecrawl pregame collectors have logged nothing since Dec 17 while 17,058 credits sit idle; the ops watchdog covers 3 of about 17 loops.
9. **Recommendation:** build a zero-token local conveyor with nine file-contract handoffs, one budget governor per paid tier, a registry v4 with an issuer and lower-edge pooled certificates, automatic promotion to shadow, and Claude re-chartered as gatekeeper. Section 6 lists 24 tickets; the 7 P0 tickets are each under about 100 lines.

---

## 1. Method, evidence grades and limits

**Evidence grades used throughout**

| Tag | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file in this session |
| **[C]** | Computed by hand from [V] counts (arithmetic shown in Appendix B) |
| **[E]** | Estimate or imputation; the assumption is stated |
| **[H]** | Hypothesis; plausible from evidence but not tested |
| **[U]** | Could not be verified in this session |

**Limits that bound every number here**

- **No code was executed.** `python3`, `awk`, `pgrep`, `ps` and `crontab -l` were all denied by the worker's permission mode (this is itself finding B4-b). Everything was done with `cat`, `grep`, `jq`, `sed -n`, `wc`, `ls` and hand arithmetic. No DuckDB query was possible.
- **No process inspection.** Daemon liveness is inferred from log tails and file mtimes, plus the machinery list in `research/blindspots/QUALITY_AUDIT.md` (QA-2026-12-26-1357, 1:59 PM PT). Where I say a loop is "dark" I mean its log stopped.
- **No database was opened**, so nothing about `master.db`, `pm.db`, `snapshots.db`, `fc_credits.db` or `opencode.db` contents is asserted beyond what derived JSON/markdown files state.
- **File mtimes before Dec 15 20:27 PT are unreliable** (box restore reset them), so artifact ages are stated as lower bounds.
- **Claude plan identity is ambiguous.** The brief and `README.md` say Max 5x; `zero_idle_watchdog.py` was edited during this session to say "Claude Ultra ($200/mo) + 2x holiday usage" with a target of 8 concurrent workers. Section 4.3 therefore parametrises the allowance instead of assuming one.
- `research/claude_architect/reports/CLA-016_scripts/q_summary.py` is a reproduction script written for this report. **It has never been run.**

---

## 2. The system as it actually runs today

### 2.1 Tier scorecard (measured)

| Tier | Intended role (README) | What it actually did (Dec 23–26) | Utilisation | Binding constraint today |
|---|---|---|---|---|
| **Local Python/DuckDB** | Free heavy compute, capture, grading | Capture loops, hourly forward logger, daily grader ≈10:15 AM, odds-history harvest (381,548 credits spent), study scripts spawned by Freebuff/OpenCode | Not measurable here [U] | Deterministic glue is missing or unscheduled (harness, issuer, reconciler); `database is locked` errors, 819 MB WAL (QA-1357) |
| **Claude Max** | Hardest 5–10%: architecture, pre-live audits, synthesis | 27 briefs completed today (13 Fable, 13 Sonnet, 1 Opus) plus 1 ended with an error after writing its report; idle 4 h 21 m with an empty queue, then a 5-worker burst that hit the 5-hour cap in 49 min | ≈ 45% of allowance in the morning window, 100% + lockout in the afternoon [E] | No budget governor; feeder is bursty; outputs have no consumer |
| **Freebuff Pro (7 slots)** | Volume backtests, crawling, distillation | 109–162 launches/day; 848 of 1,111 runs reached a completed state (76.3%) | Slots: 70.2% (Dec 25), 84.5% (Dec 26), 56.5% at dawn | Queue starvation; session-end deaths; no downstream valve |
| **OpenCode Go Plus** | Parallel dev, implementation of specs | 250 of 792 completed studies (31.6%) with ≤ 2 workers; cron jobs on free models | Go Plus weekly 45% at 84.7% of week; monthly 49% at 29.1% of cycle | Monthly pace gate (0.1pp from hold); 1 free worker |

Sources: `research/freebuff_runs/logs/nonstop_daemon.log`, `logs/*.status.json`, `queue/queue.json`, `logs/opencode_usage.json`, `research/claude_architect/runs.jsonl`, `worker{2..5}.log` [V]; ratios [C].

### 2.2 The funnel (one picture of the whole problem)

```
Ideas / briefs queued        954 Freebuff queue items   + 37 Claude briefs               [V]
Runs launched                1,111 Freebuff status files, 762 daemon launches since Dec 16 [V]
Findings written             1,449 sections in MASTER_FINDINGS.md (2.34 MB)              [V]
Positive verdict tokens      EDGE=True 72 (8.3%) · DEPLOYABLE_FIX=True 95 (11.9%)        [V][C]
"Verified" ledger rows       53  (46 UNWIRED, 7 RETIRED)                                 [V]
In shadow / paper            0                                                           [V]
Live                         0                                                           [V]
Certified legs served        0 rows in alt50_all for every slate dated after Nov 5       [V]
```

Every ledger row shows `Script refs = 0` (`research/closed_loop/PROMOTION_LEDGER.md`). The last populated `data/lists/alt50_all_*.md` is dated 2026-11-05; 57 of 67 such files are empty, including all 51 slates since [V].

### 2.3 Where the day's hours went (Dec 26, 00:00–14:15 PT)

| Tier | Productive | Idle or wasted | Cause |
|---|---|---|---|
| Claude | 02:46–08:20 (7 runs, $51.5 API-equiv.), 12:41–13:59 burst | 08:20–12:41 idle (4 h 21 m, queue empty, 8× "no queued briefs" in `logs/cron.log`); 13:59–14:07 lockout; 3 runs killed mid-flight (1,489 s of work) | Bursty feeder, no governor |
| Freebuff | 5.92 of 7 slots on average | 15.4 slot-hours idle; 28 dead sessions | Empty queue 05:26–08:06 and 13:34–14:09; session-end deaths |
| OpenCode | 1 Go Plus + 1 free worker | 6+ free-model worker slots unused | `free_workers_target()` returns at most 1 (`opencode_daemon.py:61-69`) |
| model_continuous | 5 rounds (mean 20.1 min each) | 30 min sleep + 11.6 min mean slot wait per round; round 537 retried (1,310 s lost) | Competes with research for the 7th Freebuff slot |

---

## 3. Bottleneck ledger (ranked by value unlocked)

### B1 — Calibration registry cannot issue a certificate *(highest value; blocks every certified builder)*

**Facts [V]**

- `research/calibration_registry/current.json` → `versions/honest-selected-20261105-v3/snapshot.json`: `published_at` 2026-11-05T20:32Z, `evaluation_start` 2026-11-06T00:00Z, **`valid_until` 2026-11-07T00:00Z**, `operational_certificates: []`, `training_calibration_cells: []`, `promotion: "Not implemented or authorized…"`.
- Expired **49.9 days** at snapshot time. Over the 51.1 days since publication the gate was inside its validity window for 24 hours (2.0%) [C].
- `registry.py:165` appends `registry_expired_or_evaluation_not_started` when outside the window. `registry.py:171` *rejects* any non-empty certificate list. **`registry.py:173` appends `no_operational_certificate_for_exact_selected_policy_scope` on every call**, and `real_ticket_eligible` is initialised `False` at line 151 and never set `True` anywhere.
- 14 builder routes are bound to it (`adapters.py` `CONTRACTS`), referenced by 12 builder and app files: `alt50.py`, `top_lists.py`, `daily_top50.py`, `unders_list.py`, `app_picks.py`, `ui_product.py`, `picks.py`, `scripts/best20.py`, `scripts/daily_plan.py`, `engine/dabble_less_slips.py`, `research/megaparlay/build.py`, `diagnostic_lists.py`.
- Today's `data/lists/alt50_nba_2026-12-26.md`: 1,228 candidates → 150 verified → 50 eligible → **50 rejected** ("registry_expired…: 50; no_operational_certificate…: 50").
- MR-58 (`research/model_continuous/mr58_registry_recert_2026-12-11/NO_CERTIFICATES.md`) already proved this with a three-case dry run: live v3, fresh window, and fresh window + certificate were all rejected. Its conclusion: "extending valid_until would change nothing".

**Consequences [V]**

- The certified path produces nothing, so real waves bypass it. QA-1357 finding 1: 7 afternoon tickets placed with `quote_ev_override=true`, `require_positive_cal_ev=false`, 245 of 249 leg slots with calibrated edge under 1pp, on an `alt_ladder` `cal_p` that Pass 180 measured at +12.4pp overconfident.
- A second, unaudited gate has grown beside it (`research/calibration/oos_tier_thresholds.json`, CoS-085B, Dec 25), which the registry README explicitly set out to prevent ("avoids introducing a competing certificate scheme"). Blindspots reports of Dec 25–26 show that gate inert below 0.85 and defeated on a live wave.
- **CLA-034**, the brief that designs the fix, sits at priority 3 behind 22 priority-1/2 sport-research briefs and has not run (`queue.json`: `rate_limited`, attempts 0).

**Root cause.** The Nov 5 release was a deliberate zero-certificate fail-closed stub. No issuer, no certificate schema and no renewal job were ever built on top of it. "Expired" is only the first-listed symptom.

**What the pooled evidence already says** (`oos_tier_thresholds.json`, 509 tickets / 15,900 legs, pooled across sport and market) [V]:

| Claimed bin | n decided | Hit rate | Wilson 95% LCB | Blueprint rule: LCB ≥ lower edge − 2pp | Result |
|---|---:|---:|---:|---:|---|
| 0.70–0.75 | 232 | 0.491 | 0.428 | 0.68 | **Fail by 25pp** |
| 0.75–0.80 | 404 | 0.834 | 0.795 | 0.73 | Pass |
| 0.80–0.85 | 382 | 0.885 | 0.849 | 0.78 | Pass |
| 0.85–0.90 | 418 | 0.890 | 0.856 | 0.83 | Pass |
| 0.90–0.95 | 259 | 0.892 | 0.848 | 0.88 | **Fail** |
| 0.95–1.00 | 10 | 1.000 | 0.723 | 0.93 | Fail (n) |

Two readings. First, the model has **no resolution above about 0.89**: claims of 0.80, 0.87 and 0.93 all hit at 0.885–0.892. Second, three bins are certifiable today at their lower edge under the blueprint's own Layer-3 rule. Caveats: the legs come from placed tickets (selected), are pooled across sports, and are clustered by game, so these Wilson bounds are too tight. This is direction, not a certificate.

### B2 — Promotion is manual and has never fired

- `scripts/closed_loop_harness.py` moves stages only through an explicit `--set-stage` (lines 17, 758). `LOOP_CONTRACT.md`: "Stages 5-6 need a human/agent decision and are never auto-applied."
- 46 UNWIRED rows have waited 1–4 days; none has a shadow log. `promotion_ready: []` [V].
- The harness is not scheduled: `loop_runs.jsonl` has 6 entries (five within three minutes on Dec 23, one on Dec 25 00:24). The contract's "suggested cron" was never installed [V for the log; cron table U].
- Its own health block (Dec 25) raised two alerts on every run, with no consumer: `unwired_verified_upgrades` (46) and `stalled_studies` (**94** studies `launched` more than 48 hours with no finding, out of 98 then in `launched`).
- The inputs to the ledger are unreliable: verdicts are scraped from markdown by regex (`EDGE=` / `DEPLOYABLE_FIX=` tokens). Blindspots audits of Dec 24–25 killed at least six "deployable" findings after they entered the ledger (FBQ-462 "beats Gaussian strawman, loses to market", FBQ-463/464 "tautology", FBQ-561/569 "mirage", SLQ-061 "loses to Kalshi mid 3 of 3", SLQ-049 "Freebuff overwrote a committed killed audit with EDGE=True", and "ledger keeps retracted and smoke studies").

**Root cause.** There is no automatic gate between "a study said True" and "shadow", and no automatic shadow scorer, so every transition waits for an agent that never comes. The ledger also admits unaudited positives, which makes any human reluctant to trust it.

### B3 — Feedback loop is slow and LLM-triggered

Measured cadences [V]:

| Step | Cadence | Evidence |
|---|---|---|
| Forward leg logger | hourly | `forward_tracker/runs.jsonl`: 11:12, 12:12, 13:13, 14:07 |
| Forward grader report | once daily ≈ 10:14–10:22 AM | `report_2026-12-2{3..6}.md` mtimes |
| Calibration daily report | once daily ≈ 07:41–07:57 AM | `research/calibration/2026-12-*.md` mtimes |
| Closed-loop attribution | manual; last Dec 25 00:24 | `closed_loop/loop_runs.jsonl`; `attribution_latest_slate: 2026-12-23` |
| Calibrator artifact refit | none since at least Dec 15 | `data/engine/*.json`, `data/parlay_*calib*_v1.json`, `data/correlations.json`, `research/gamelines_certified_buckets.json` all mtime Dec 15 20:27 |
| model_continuous round | ≈ 62 min cycle | `supervisor.log` rounds 537–541 |

Derived latencies [C]:

- A leg in a 7:00 PM tip (final ≈ 9:30 PM) is first graded 10.3 hours later; a leg in a 10:00 AM tip is first graded **19.3 hours** later, after all of that day's evening waves. QA-1357 finding 5 confirms it: 63 placed leg slots had finals by 2 PM and no grading commit since 7:50 AM.
- Daily calibration reports exist for 16 of the last 28 days (57%); `daily_grading_*` folders for 10 of 26 December days (38%); forward-tracker reports for 21 of 25 days (84%). Dec 19–21 has no grading artefact of any kind, and Dec 18–22 has no calibration report or grading folder.
- The calibration "report" is a markdown document. Nothing reads it back into `alt_ladder_v1.json` or `tail_calibrator.json`, so a measured +12.4pp overconfidence (Pass 180, 09:50 AM) did not change the `cal_p` served to the 4:00 PM wave.
- model_continuous logged "scored 0 new real-Kalshi comparisons" on all five rounds today; its 2,285-row look ledger has produced 0 promotions.

**Root cause.** Grading, attribution and refit are fired by LLM bot routines (Results & Grading "idle 6h", QA-1357) and by hand, not by a scheduler; and no step writes a machine-readable artefact that the next step consumes.

### B4 — Claude tier: pacing, runner defects, role

**(a) No budget governor.** Measured API-equivalent cost from `runs.jsonl` (serial runner only) [V][C]:

| Route | n | Mean duration | Mean cost | Burn rate |
|---|---:|---:|---:|---:|
| Fable 5.2 / xhigh | 6 | 1,778 s (29.6 min) | $13.74 | $27.8 per runtime-hour |
| Sonnet 5.6 / high | 2 | 450 s (7.5 min) | $2.63 | $21.0 per runtime-hour |
| Opus 5.5 / high | 1 | 655 s | $3.64 | $20.0 per runtime-hour |

The cap message read "resets 6:10pm", so the window opened at 1:10 PM. Between 1:10 and 1:59 PM five workers ran 178.7 Fable-minutes and 62.9 Sonnet-minutes, about **$105** API-equivalent, and tripped the cap [E, Appendix B.3]. Sustainable burn at an 80% target is therefore about $16.8/hour, which is **0.60 of one continuous Fable-xhigh worker**. Five concurrent workers burned about $128/hour, 7.6× that. Predicted time to lockout 105 / 128 = 0.82 h = 49 min, matching the observed 49 min. The serial runner's duty cycle (29.6 min run + 20 min cooldown = 59.7%) was almost exactly right.

Cost of the lockout: CLA-030 (229 s), CLA-037 (331 s) and CLA-029 (929 s, ended `error_with_report`) were killed mid-run; 11 briefs each failed within 2–4 seconds and were marked `failed` until commit `2082e5988` re-queued them [V `worker*.log`].

**(b) `run_claude_parallel.py` regressions against `run_claude_architect.py`** [V, current file on disk]:

| # | Defect | Where | Effect |
|---|---|---|---|
| 1 | No `--allowedTools` / `--permission-prompts none` | `run_claude_parallel.py:98-106` vs `run_claude_architect.py:201-221` | Python, DuckDB, awk are denied. The prompt (line 92) promises them. CLA-010 and this report were both computed by hand because of it |
| 2 | No `--settings claude_settings.json` | same | The reports-only write guard (`write_guard_hook.py`) is not loaded; with `acceptEdits` a worker can edit any file in the repo |
| 3 | No `--output-format json`, no `runs.jsonl` record | lines 98-125 | No cost, turns or model telemetry for the 19 completed parallel runs; the serial runner's rolling-5h start cap (`pacing_hold`, line 240) cannot see them |
| 4 | Outcome decided by `RATE_RE` over the last 4,000 characters of Claude's prose | lines 112-118 | Any closing summary that contains "quota", "rate limit", "limit reached", "overloaded", "429" or "529" is classified as rate-limited: attempt refunded, 5-minute cooldown imposed on **all** workers, brief re-run from scratch, indefinitely. A report about orchestration naturally uses these words |
| 5 | No auth-error class | — | When the CLI credential lapses (`credential_expires_at` 2027-01-24 in `logs/CLA-037_20261226T140629.json`) every queued brief will be marked `failed` within minutes, exactly as on Dec 26 13:59 |
| 6 | Two locks for one file | `/tmp/claude_architect_claim.lock` (parallel) vs `/tmp/claude_architect.lock` (serial); `set_status()` at `run_claude_architect.py:141-149` takes neither claim lock | Lost-update race on `queue.json` between the drain loop and the workers |
| 7 | No stale-claim reaper | `claim_next()` only picks `queued` / `rate_limited` | A worker that dies leaves its brief `in_progress` forever |
| 8 | Hard-coded `opus,sonnet` fallback and `max_turns` default 75 | lines 86, 101 | Diverges from per-brief routing in the serial runner |

**(c) Wrong role.** `README.md` says Claude "writes specs and audit reports; Freebuff and OpenCode implement and backtest them". Measured [V]: 2 of about 1,325 Freebuff prompt files (`queue/*.txt` + `queue/launched/*.txt`) mention any `CLA-0xx` id. No script outside `research/claude_architect/` reads the reports directory. Same-day topic twins launched independently:

| Claude brief (Dec 26) | Freebuff / other twin (Dec 26) |
|---|---|
| CLA-007 Lock-first survival, 95th-pct veto ($19.45) | `00_FBQ-746_blaine_lock_first_parlay_survival_engine_95pct_blowup_veto…` (queued 12:34; died "session ended, last study write never") |
| CLA-009 Contrarian ceiling YES | `00_FBQ-747_blaine_contrarian_ceiling_yes…` |
| CLA-002 Copula spec ($18.73) | FBQ-772 copula tail dependence; model_continuous r541 bivariate copula |
| CLA-020 Kalshi RFQ maker pricing | FBQ-738, GH-025, FBQ-757 |
| CLA-021 Foul trouble / blowout | FBQ-771 live scoring hazard, foul bonus |
| CLA-022 Referee crew graph | FBQ-761 referee crew physicality |
| CLA-023 B2B / altitude / travel | FBQ-762 b2b altitude travel blowout load |
| CLA-036 Kelly / portfolio (queued) | SLQ-082, GH-027, FBQ-756, XRES-041 (four Kelly studies in one day) |
| CLA-004 / CLA-035 podcast + Scribd synthesis | FBQ-740…745 podcast alpha, SCRIBD-B01…B08, `firecrawl_sources/collect_video.py`, `discovery/podcast_alpha/` |

### B5 — Freebuff: starvation, dead sessions, unreconciled work

All from `logs/nonstop_daemon.log` and `logs/*.status.json` [V][C]:

- **Launches per day:** 45, 26, 152, 116, 162, 109 (Dec 21 → Dec 26 14:15).
- **Dead sessions:** 153 closures for 539 launches on Dec 23–26 = **28.4%**. Reasons since Dec 20: "Your free session ended" 62, "Your session ended before this request started" 53, "Not enough hours" 31. 134 closures carry "last study write never" (77–88% of closures, depending on the Dec 16–19 share).
- **Recovery is partial:** 28 auto-requeues (CoS-022, max 2 retries, `nonstop_daemon.py:341`), only for the two session-end messages and only when no report exists.
- **Hours paywall is fixed:** 56 fifteen-minute backoffs on Dec 21–25 (14 hours of launch hold), 0 on Dec 26 after wallet auto-confirm.
- **Queue starvation:** `queue_pending=0` at 60 of 264 heartbeats on Dec 25 (22.7%) and 41 of 159 on Dec 26 (25.8%). Dec 26 windows: 05:26–08:06 and 13:34–14:09. In the 05:00–09:00 band mean occupancy fell to 3.96 of 7 slots (56.5%).
- **Slot occupancy:** Dec 25 mean 4.91 of 7 (70.2%, 50.1 idle slot-hours); Dec 26 mean 5.92 of 7 (84.5%, 15.4 idle slot-hours so far).
- **Terminal states (n = 1,111):** idle-done 521, done 272, done_file 55 (together 76.3%); closed_by_daemon 174 (15.7%); timeout 47 (4.2%); `running` 22 although only 7 slots exist (at least 15 stale status files).
- **Unreconciled queue:** 123 of 954 items (12.9%) are `launched`; at most 7 can be live.
- **Cap drift:** heartbeats show `research=7/6` from 13:59, above `RESEARCH_LIMIT = 6` (`nonstop_daemon.py:35`), which is what makes model_continuous wait 3–32 minutes per round.
- Every recent launch logs `done_file= (none; idle-done 180)` (`nonstop_daemon.py:557`): completion is inferred from 180 s of idle prompt, not from an artefact. **[H]** This is a likely source of the 94 "launched, no finding after 48 h" studies; untested.

**Root cause.** The feeder is an LLM bot (Ideas) that refills in batches when it happens to run (`ideas: queue feeder refill FBQ-748..772` at 14:11, 37 minutes after the queue hit zero), and jobs have no required completion contract.

### B6 — OpenCode: pace, a latent hard stop, unused free capacity

From `logs/opencode_usage.json`, `opencode_budget.json`, `opencode_usage.py`, `opencode_daemon.py` [V][C]:

- **Go Plus is ahead of monthly pace.** Monthly 49% used at 29.1% of the cycle; the gate holds when `mp > pace + 20` (`opencode_usage.py:194`), i.e. above 49.1%. Burn so far 5.61% per day against a pace of 3.33% per day: over-subscribed **1.69×**. Unthrottled, the allowance is gone about Jan 4 with 12 days left in the cycle. Weekly use (45% at 84.7% of the week) looks slack only because the monthly cap binds first.
- **Latent hard stop.** `cap_5h_usd` was auto-tightened on Dec 23 14:39 to **$0.008** from a single log hit (`tighten_events`), and the tighten rule only ratchets down (`opencode_usage.py:161`). The cap is used only when the usage endpoint fails (line 156). With today's `cost_5h` of $0.521 the fallback would compute `rolling_pct` = 6,512%, and `hard_stop()` (line 203) would stop and requeue every running worker. One endpoint outage halts the tier.
- **Free capacity is unused.** Eight $0 models are in rotation with cumulative 126 successes and 3 failures (97.7%). `free_workers_target()` returns 1 at most. The DeepSeek fallback ($10 balance, $5/day cap) has spent $0.00 today.
- **Stale rotation.** The two delisted `subq-savant` models (10 successes, 18 failures) were removed from `opencode_tiers.py` at 03:13 but still appear in `free_models_available_now` at 14:15: the daemon has not reloaded. Each failed attempt counts toward `MAX_ATTEMPTS = 2`, so a prompt can be marked FAILED by two dead-model draws.
- **Throughput per worker is good:** 250 `done_opencode` items with at most 2 workers, 31.6% of all completed studies.

### B7 — Feature stores are disconnected from each other and from production

- **Paid feeds never reach a model.** `data/_guardian_paid_feeds/{bball_index,cleaning_the_glass,evolving_hockey,kenpom,pff}` is read by five research scripts (`matchup_features/cos100_paid_feeds/*`, `cos095b_impact/scratch_report.py`, `web_scout/scout400_kenpom_experience.py`) and two CLA scratch scripts. No file under `engine/`, `models/` or the app reads it [V grep]. CLA-010 found a single snapshot date (Dec 26), so nothing can be backtested yet.
- **The de facto feature store lives in a scratch directory.** `research/freebuff_runs/` holds 50 top-level parquet files, 11 of them base feature or panel tables. **631 Python files** reference the four `fs_*` base tables, including `engine/shadow_fixes.py` and `scripts/score_shadow_fixes_real_ask.py`. There is no manifest, schema version, as-of column contract or content hash, and the directory is swept by `hygiene_sweep()` (protected only by a filename-prefix regex, `nonstop_daemon.py` `HYGIENE_SHARED`).
- **Calibrator artefacts are orphaned** from the daily calibration reports (B3).
- **Odds history is landing but unwired.** `data/odds_api_historical/` has 381,548 credits of harvest (for example NBA 2025-26 closing alts: 1,327 events, 1,335,998 rows) with 4.62 M credits remaining against a 2.4 M spend ceiling. No walk-forward replay consumes it yet [V manifest, harvest.log]. Note `BLAINE_STANDING_ORDERS.md` rule 25 still says "NO ODDS API" (Dec 8); the document is stale relative to what is running.
- **Six availability stores** with no documented shared key: `data/_guardian_injury_archive/`, `research/availability/<date>.md`, `firecrawl_sources` news, `data/x_news.db`, `data/lineups.db`, `data/nhl_goalie_pretip.sqlite3` [V existence; overlap extent U].

### B8 — Redundant crawls and research; one feed silently dark

- **Firecrawl pregame collectors stopped on Dec 17.** Last line of `research/firecrawl_sources/logs/runner.log`: `2026-12-17 10:08 PT SKIP ALL: live remaining=2258 <= CREDIT_FLOOR 4700`. `run_loop.pid` is dated Dec 15. `live_balance.json` now shows **17,058** credits. `CREDIT_FLOOR` (4,700) and `DAILY_BUDGET` (5,000) still carry comments about "the Dec 9 reset". When alive the loop spent 5,129–5,151 credits/day, so the current balance is 2.5 days of runway at the old budget [V; process state U].
- **Same corpus, four pipelines** (podcasts and Scribd): see the last row of the B4-c table.
- **Same topic, several studies, one day:** four Kelly studies, four RFQ-microstructure studies, three copula studies on Dec 26 (B4-c).
- **No shared "seen" ledger.** `discovery/x_research/seen_posts.json` is local to one scout; `web_scout/` (514 files), `scout/` (87), `literature/`, `discovery/github_scout/`, `ideas/` (139 outboxes) each keep their own state [V listing; duplicate rate U].

### B9 — Supervision covers a fraction of the loops

- `research/ops/watchdog.py`: `COMPONENTS = ('scheduler', 'direct-feeds', 'recorder')` plus a 15 GB disk check; "Alert only … Never signal/restart".
- `zero_idle_watchdog.py`: Claude workers and the odds harvester only.
- Not covered by either: `nonstop_daemon`, `opencode_daemon`, `opencode_cron`, the model_continuous supervisor, the Firecrawl loop, the forward logger/grader, the closed-loop harness, `edge_watch`, the capture loops. `opencode_cron_alerts.jsonl` reported `live_game_capture` stale 8.93 h (Dec 25) and 9.91 h (Dec 26) with no consumer.
- Result: a feed can be dark for nine days (B8) and nobody is told.

### B10 — Documents disagree with the running system

| Document | Says | Running system |
|---|---|---|
| `BLAINE_STANDING_ORDERS.md` rule 25 | No Odds API since Dec 8 | 4.62 M credits, harvester running |
| `claude_architect/README.md` | 3-tier split, Max 5x, one runner | 4 engines, parallel runner, watchdog now says "Ultra + 2x holiday", target 8 workers |
| `nonstop_daemon.py` docstring | "at most 5 fb_* sessions", spacing 80 s | `TOTAL_LIMIT = 7`, `SPACING = 25` |
| `LOOP_CONTRACT.md` gate 7 | "Blaine approves any change to live placement scripts" | Standing order 1: "never ask Blaine to approve"; see Section 8 |
| Registry README | "avoids introducing a competing certificate scheme" | CoS-085B thresholds file is one |

---

## 4. Quantitative models behind the recommendations

### 4.1 Why the certificate gate is worth more than any new signal

Blueprint equation: ticket EV multiple = Π(p_true / ask). If served `p` overstates truth by δ per leg, the believed hit chance is inflated by ((p − δ)/p)^(−n). At p = 0.925 [C]:

| Per-leg overstatement δ | n = 20 | n = 50 | n = 100 |
|---|---:|---:|---:|
| 1pp | true/believed = 0.805 | 0.581 | 0.337 |
| 2pp | 0.646 | 0.335 | 0.112 |
| **3.3pp (observed: 0.892 vs 0.925)** | 0.484 | **0.163** | 0.026 |
| 5pp | 0.329 | 0.062 | 0.004 |

A 50-leg ticket built from "0.90–0.95" legs has about one-sixth the hit chance the model reports. No leg-selection research can overcome a 6× error in the joint; removing it is the single highest-value act available.

### 4.2 How many graded legs a certificate needs, and how long that takes

Normal approximation to the Wilson bound, two-sided 95%, with design effect 1.21 for game clustering (3.14 selected legs per game in MR-58, assumed intra-game ρ = 0.1 [E]):

| Certificate style | Margin to prove | n needed (p ≈ 0.925) | × 1.21 |
|---|---:|---:|---:|
| Midpoint: LCB ≥ claimed − 2pp | 2.0pp | 667 | 807 |
| **Lower edge of a 5pp bin: LCB ≥ edge − 2pp** | 4.5pp | 132 | 160 |

Arrival rates from MR-58 (Dec 1–10): 113 selected legs/day pooled; 9.4/day in a typical cell ("NCAAB spread NO 0.90–0.95").

| Scope | Lower-edge certificate | Midpoint certificate |
|---|---:|---:|
| Pooled across sports | 1.4 days | 7.1 days |
| One sport × market × side × band cell | 17 days | 86 days |

**Design consequence.** Exact-scope, midpoint certificates cannot be earned inside a season at current volume. A workable registry certifies **5pp bins at their lower edge**, on a **rolling 30-day window**, with **hierarchical pooling** (cell estimate shrunk toward sport-level, then global). It must also separate two questions that v3 fused:

- **L1, outcome calibration** ("does 0.90 happen 90% of the time?") is venue-independent when the settlement rule matches. Its N can come from walk-forward replay on the odds-history harvest (millions of rows), as the blueprint's "backtest on every historical game" already demands.
- **L2, executable edge** ("is `p − ask − fee` positive on Kalshi?") is venue-specific and must use forward Kalshi quotes; N is small. It belongs to Layer 4 (edge), not to the Layer 3 gate.

Whether the independent calibration board accepts L1 evidence from replay is a policy decision [H]; CLA-034 should settle it.

### 4.3 Claude budget governor

Let `C` = API-equivalent allowance per 5-hour window, `u` = target utilisation (0.8), `b_F` = $27.8/h and `b_S` = $21.0/h per running Fable-xhigh / Sonnet-high worker. Sustainable concurrency: `k_F·b_F + k_S·b_S ≤ u·C/5`.

| Plan assumption | C per 5 h | Sustainable burn | Continuous Fable workers | Fable briefs/day | or Sonnet briefs/day |
|---|---:|---:|---:|---:|---:|
| Max 5x (measured, [E]) | $105 | $16.8/h | 0.60 | 29 | 153 |
| 20× tier (4× the above) [U] | $420 | $67/h | 2.4 | 117 | 613 |
| 20× tier with 2× holiday promo [U] | $840 | $134/h | 4.8 | 235 | 1,227 |

The watchdog's new target of 8 concurrent workers at a 50/50 mix burns about $195/h and would exhaust even the $840 case in 4.3 hours. Weekly caps are unknown [U] and bind separately. **Do not pick a worker count by hand; measure `C` and let a token bucket decide** (ticket T02).

Governor design, about 80 lines in the runner:

1. Every run uses `--output-format json`; append `total_cost_usd`, `duration_s`, `model`, `api_error_status` to `runs.jsonl`.
2. `spent_5h = Σ cost over runs overlapping the current window` (pro-rate running jobs by `burn × elapsed`).
3. Launch a brief only if `spent_5h + E[cost | model, effort] ≤ u·C`; otherwise sleep until the window resets.
4. On a real HTTP 429 in the JSON (`api_error_status == 429`), set `C ← spent_5h` (measured), back off to the reset time parsed from the message, and never mark the brief failed.
5. Keep a weekly bucket the same way.
6. Route by value: Fable xhigh only for `audit` and for specs with a registered consumer ticket; Sonnet high for synthesis and ticket decomposition (5.2× cheaper per brief).

### 4.4 Freebuff slot-hour accounting

Capacity 7 × 24 = 168 slot-hours/day. Dec 25: 117.9 used (70.2%). If 28.4% of launches die with nothing written and each dead session holds a slot for the daemon's 3-minute stuck timer plus startup, the direct loss is small (about 153 × 0.1 h = 15 slot-hours over 3.6 days); the larger loss is the **re-run** of a full study (up to the 5,400 s timeout) and the queue starvation windows (50.1 idle slot-hours on Dec 25). Fixing the feeder is worth roughly 3× fixing the dead sessions [C][E].

### 4.5 OpenCode pace

Remaining monthly allowance 51% over 21.3 days = 2.39%/day, against a recent 5.61%/day. Go Plus can carry about **43% of its recent workload** for the rest of the cycle. The other 57% must move to free models, which need about 2 more concurrent workers (ticket T09).

---

## 5. Target zero-bottleneck operating architecture

### 5.1 One charter per tier

| Tier | Highest-leverage role | Works nonstop on | Must never |
|---|---|---|---|
| **Local Python/DuckDB** ($0, deterministic) | **The conveyor and the judge.** Grading, evidence tables, certificate issuance, frozen evaluation, ledger, shadow scoring, feature-store builds, governors, heartbeats | Every deterministic step, on a schedule or on a file event | Wait for an LLM to trigger it |
| **Claude Fable xhigh** (scarcest) | **Gatekeeper.** Adversarial audit of every positive verdict before it enters the ledger; pre-live code and leakage audits; registry and gate design | The audit queue first; specs only when a consumer ticket is registered | Write a spec that has no implementing ticket; duplicate a topic already open in another tier |
| **Claude Sonnet high** (5.2× cheaper per brief) | **Translator.** Report → tickets, synthesis, daily loss-autopsy narrative, prereg drafting | Ticket decomposition and synthesis backlog | Run architecture or audit briefs |
| **Freebuff Pro, 7 slots** (volume, model not pinnable) | **Experimenter.** Preregistered walk-forward studies and bulk distillation on the shared feature store | A queue that is never below 20 | Declare its own verdict; overwrite committed reports; build private feature tables |
| **OpenCode Go Plus** (best coder, monthly-capped) | **Implementer.** Turns audited specs into tested patches; runs the zero-LLM cron host | Implementation tickets (Go Plus); extraction, classification and cron jobs (free models, 3 workers) | Spend Go Plus on work a free model completes |

### 5.2 The conveyor: nine handoffs with file contracts

| # | From → To | Trigger | Artefact (contract) | Owner | SLA | Today |
|---|---|---|---|---|---|---|
| **H1** | Final score → leg grades | Game final, polled every 15 min in slate hours | `research/results_grading/leg_grades/<slate>.jsonl`, append-only, one row per leg with `graded_at` | Local | ≤ 30 min after final | Once daily, bot-triggered |
| **H2** | Grades → attribution + calibration evidence | New rows in H1 | `closed_loop/attribution_latest.json`; `calibration_registry/evidence/<date>.parquet` (claimed p, bin, scope fields, outcome, game id) | Local | ≤ 15 min | Manual; last Dec 25 |
| **H3** | Evidence → certificates | 07:30 PT daily (issue); any time (revoke) | New immutable `versions/<ver>/snapshot.json` with `operational_certificates[]`, 36 h validity; `current.json` pointer swap | Local issuer (separate from every builder) | Daily, fail-closed if missed | Does not exist |
| **H4** | Certificates → builders | Builder run | Reader v4 admits a row only if a certificate matches its scope and window | Local | Per build | Always rejects |
| **H5** | Bust causes → study specs | Queue depth < 20, or a top bust cause with no open spec | `freebuff_runs/queue/LOOP-*.txt` from templates, with `done_file` and `parent` | Local harness (`--mode run`, no `--dry-run`) | Depth never 0 | Bot refill in batches |
| **H6** | Claude spec → implementation tickets | Report written | `ticket_extractor.py` parses the report's `## Tickets` table → queue items with `parent: CLA-nnn`, `inputs`, `done_file`, `acceptance` | Local (Sonnet only for non-standard reports) | ≤ 10 min | 2 of ~1,325 prompts cite a report |
| **H7** | Study → verdict | Study end | `frozen_evaluator.py` writes `<id>.verdict.json`: `edge`, `deployable_fix`, `n`, `folds`, `ci`, `holm_p`, `baseline ∈ {kalshi_ask, kalshi_mid}`, `feature_manifest_sha` | Freebuff / OpenCode run it; Local owns it | At study end | Regex over markdown |
| **H8** | Positive verdict → audit | `verdict.json` with any `true` | Auto-queued `AUD-<id>` brief (kind `audit`, Fable xhigh, priority 1, 40 turns) → `audits/<id>.json` with `PASS / KILL / NEEDS_RERUN` and reasons | Claude | ≤ 24 h | Ad hoc (Blindspots) |
| **H9** | Audit PASS → shadow → promotion | `audits/<id>.json == PASS`; then nightly | Auto `--set-stage <id>=SHADOW_PAPER`; nightly `shadow_scorer.py` appends `shadow/<id>.jsonl`; when contract gates 4–6 pass, write `promotion_packets/<id>.md` and enable its feature flag after the no-veto window | Local | Shadow starts same day | Never fired |

Two properties make this "zero-bottleneck": every arrow is a file another process polls for, and no arrow requires an LLM to notice that it is its turn.

### 5.3 One job record for all four engines

Append-only `research/orchestrator/events.jsonl`:

```json
{"ts_pt": "...", "tier": "claude|freebuff|opencode|local", "job_id": "AUD-FBQ-505",
 "parent_id": "FBQ-505", "kind": "audit|spec|study|impl|cron", "topic": "nba-rebounds-no-floor",
 "state": "queued|claimed|running|done|failed|held|killed",
 "model": "fable", "effort": "xhigh", "cost_usd_equiv": 8.4, "duration_s": 1100,
 "artefact": "research/.../audits/FBQ-505.json", "verdict": "PASS",
 "error_class": "budget_hold|auth|timeout|session_end|no_artefact|tool_denied|null"}
```

`error_class` is the important field: `budget_hold` and `session_end` never consume an attempt; `auth` pauses the whole tier and raises one alert; `no_artefact` consumes an attempt. Today each engine has its own states (`rate_limited`, `closed_by_daemon`, `done_opencode`, `idle`, `launched`), and nothing can compute a cross-tier funnel without the hand count in Section 2.2.

### 5.4 Daily clock (PT)

| Time | Local | Claude | Freebuff | OpenCode |
|---|---|---|---|---|
| 00:00–06:00 | Feature-store nightly build 01:00; odds-history replay; shadow scorer 23:45 → packets 00:15 | Audit queue (overnight windows were 45% used today) | Bulk walk-forward studies | Implementation tickets; free-model extraction |
| 06:30 | Injury/news refresh | — | — | Cron host jobs |
| 07:30 | **Issuer run** (H3) from complete settled slates; calibration report rendered from the same evidence | — | — | — |
| 08:00 | Harness run (H2, H5); scorecard | Sonnet: tickets from yesterday's specs (H6) | Queue topped to ≥ 20 | — |
| 09:00 → first tip | Builders read certificates (H4); pre-flight | Pre-live audit of any gate change | Studies | Patches for audited specs |
| Slate hours | Grade every 15–30 min (H1); **revocation-only** issuer check hourly | Audits | Studies | Free-model jobs |
| 23:45 | Shadow scorer; promotion packets; governor rollover | — | — | — |

Issuance is asymmetric on purpose: certificates are **issued once a day from complete slates and revoked at any time**. That keeps the Nov 5 fail-closed property while removing the dead end.

### 5.5 Registry v4, in outline (CLA-034 should finish the design)

```json
{"cert_id": "L1-nba-rebounds-no-0.85_0.90-20261227", "level": "L1_outcome_calibration",
 "scope": {"sport": "nba", "market_family": "rebounds", "side": "no", "p_bin": [0.85, 0.90],
           "settlement": "kalshi_gt_integer_binary", "probability_source_kind": "pure_model",
           "model_version": "…", "pool_level": "cell|sport|global"},
 "evidence": {"window": ["2026-11-27", "2026-12-26"], "n": 418, "hits": 372, "n_games": 133,
              "n_dates": 24, "design_effect": 1.21, "wilson_lcb_95_deff": 0.851,
              "shrunk_rate": 0.889, "source": "forward|replay", "evidence_sha256": "…"},
 "serve": {"p_certified": 0.85, "p_cap": 0.889},
 "valid_from": "2026-12-27T15:30:00Z", "valid_until": "2026-12-29T03:30:00Z",
 "issuer": "calibration_board_issuer/1", "issuer_run_sha256": "…"}
```

(Numbers in the example are illustrative, shaped like the pooled 0.85–0.90 row in B1.)

- **Issue** when `n / deff ≥ 130`, `n_games ≥ 30`, `n_dates ≥ 5` (MR-58's minimums) and `wilson_lcb_95_deff ≥ lower_edge − 0.02` (Blueprint Layer 3).
- **Serve** `min(raw p, p_cap)`. Until a 0.90+ bin certifies, nothing above the certified cap is served, which removes the 6× joint inflation of Section 4.1 at the source.
- **Revoke** when the trailing 7-day hit rate rejects `lower_edge − 0.02` at one-sided 5%, or on any hash mismatch.
- **Reader change is three lines in spirit:** drop the blanket rejection at `registry.py:171`, make line 173 conditional on "no certificate matches scope and window", and set `real_ticket_eligible=True` only when the reason list is empty. All row-level checks (scope fields, receipts, 15-minute freshness, chronology) stay.
- **Acceptance test:** replaying the Dec 26 13:03 `alt50_nba` build must give 0 admitted rows under v3 and at least 1 under v4 with a pooled 0.85–0.90 certificate. The Dec 26 rejection summary lists only the two registry-level reasons for all 50 legs, which suggests the row-level evidence fields are already being emitted [H: the summary may show top reasons only].

### 5.6 Promotion state machine

```
UNWIRED ──audit PASS──▶ SHADOW_PAPER ──gates 4–6 pass──▶ PROMOTION_READY ──no veto in window──▶ LIVE_FLAGGED ──7 clean slates──▶ LIVE
   │ audit KILL / superseded            │ shadow CI upper < 0, or poison-leg count worse
   └──────────────▶ RETIRED ◀───────────┘                     (any stage) ── revocation ──▶ RETIRED
```

- Every transition except the veto window is computed by `closed_loop_harness.py` from files; `--set-stage` remains as an override.
- Contract gates stay as written (≥ 7 slates, ≥ 150 legs, CI lower bound > 0 after fees, no added poison legs). At 113 selected legs/day the leg gate takes about 1.3 days; **the 7-slate gate dominates**, so the fastest possible path from finding to live is about 8 days. Each day shadow does not start adds a day.
- **Backlog clearance:** auditing all 46 UNWIRED rows at an assumed $8 per 40-turn audit is about $370 API-equivalent, roughly one day of sustainable Max 5x budget (Section 4.3) [E]. Expect a high kill rate (at least 6 recent Blindspots audits of "deployable" findings ended in a kill, B2); that is the point.

### 5.7 Feature-store contract

- Location: `data/feature_store/<sport>/<table>/asof=<YYYY-MM-DD>/part.parquet` with a sibling `MANIFEST.json`: `table`, `schema_hash`, `asof_col`, `row_count`, `built_by`, `source_hashes`, `built_at`.
- One nightly local builder per table; studies read only; `verdict.json` records the manifest hash it used (H7), so any finding can be re-run on the same bytes.
- Migration without breaking 631 readers: move `fs_*.parquet` into the store and leave symlinks in `research/freebuff_runs/`; then exclude the store from `hygiene_sweep()` by path, not by filename prefix.
- Paid feeds: daily snapshot into `asof=` partitions so the first backtestable history starts accumulating now (CLA-010: one snapshot exists).

### 5.8 Crawl ledger and topic registry

- `research/orchestrator/crawl_ledger.jsonl`: key `sha1(canonical_url)`, `first_seen`, `fetched_by`, `artefact`, `credits`. Every scout and collector checks it before fetching.
- `research/orchestrator/topic_registry.json`: topic slug → open job ids by tier. A feeder may not queue an item whose slug has an open job in another tier unless it sets `parent` to that job. This single rule would have linked the 8 same-day twins in B4-c into spec → study pairs.

---

## 6. Prioritised tickets

Effort: S ≤ 50 lines, M ≤ 200, L > 200. "Owner" is the tier that should do the work.

### P0 — today (each removes a live failure mode)

| ID | Ticket | Owner | Effort | Acceptance test |
|---|---|---|---|---|
| **T01** | Parallel runner parity: reuse `build_cmd()`, `resolve_route()`, `parse_result()`, `append_run()` from `run_claude_architect.py` (allow-list, `--permission-prompts none`, `--settings`, `--output-format json`, `--no-session-persistence`). Add `Bash(jq *)`, `Bash(grep *)`, `Bash(sed -n *)`, `Bash(cat *)`, `Bash(sort *)`, `Bash(uniq *)`, `Bash(tail *)`, `Bash(duckdb *)` to the allow-list | OpenCode | S | A test brief runs `python3 -c "print(1)"`; a Write outside `reports/` is blocked by the hook; `runs.jsonl` gains a record with `total_cost_usd` |
| **T02** | Classify outcomes from JSON fields, not prose: limited ⇔ `api_error_status == 429` or `api_error == "usage_limit_reached"`; auth ⇔ 401; success ⇔ report exists and `is_error` false. Add the token-bucket governor of Section 4.3 and one shared lock for both runners; add a stale-claim reaper (`in_progress` older than 75 min with no live pid → `queued`) | OpenCode | M | Replay `logs/CLA-037_20261226T140629.json` → classified limited, no attempt consumed; a fake result whose text contains the word "quota" and a valid report → `completed`; simulated 5 workers never exceed `u·C` |
| **T03** | Re-rank the Claude queue: CLA-034 to priority 1; add kind `audit` items `AUD-*` for the 46 UNWIRED rows; hold new sport-research briefs until H6 exists | Grok Bot (queue edit) | S | `--status` shows CLA-034 and `AUD-*` ahead of all `research` items |
| **T04** | Schedule the zero-LLM glue on the existing cron host (`opencode_cron.py` already runs `compliance_audit`, `box_health_check`, `data_freshness_check` with `llm_calls: 0`): harness `--mode run` at 08:00 and 20:00, `daily_grading_run.sh` at 07:00, forward grader every 30 min in slate hours | OpenCode | S | `loop_runs.jsonl` gains 2 rows/day; `daily_grading_<date>/status.txt` ends `ALLDONE` every day |
| **T05** | OpenCode gate hygiene: reset `cap_5h_usd` to the calibrated 11.7; floor the auto-tighten at 25% of calibration and let it decay back over 24 h; set `OPENCODE_FREE_WORKERS=3` (RAM permitting); reload the daemon so the delisted models leave rotation | Operator + OpenCode | S | With the usage endpoint mocked down, `rolling_pct` < 95 at today's spend; `free_models_available_now` lists 8 models; 3 free workers in the heartbeat |
| **T06** | Freebuff feeder and contract: template-based zero-token refill whenever `queue_pending < 20`; require `done_file` in every prompt (`validate_queue_brief.py`); enforce `RESEARCH_LIMIT`; requeue any dead session without the 2-retry cap when the error class is `session_end` and elapsed < 5 min | OpenCode | M | 24 h with `queue_pending=0` at 0 heartbeats; no `research=7/6` line; `done_file= (none…)` absent from new launches |
| **T07** | Firecrawl decision: either restart `run_loop.sh` with `DAILY_BUDGET` 1,000 and a floor of 3,000, injury/news collectors only (12+ days of runway on 17,058 credits), or retire it and delete its claims from the docs | Operator | S | `runner.log` has lines dated today, or README marks the loop retired |

### P1 — next 48 hours (open the two valves)

| ID | Ticket | Owner | Effort | Acceptance test |
|---|---|---|---|---|
| **T08** | Registry v4 issuer + reader per CLA-034 / Section 5.5, in shadow beside v3 | Claude spec → OpenCode impl → Claude audit | L | Dec 26 `alt50_nba` replay: v3 admits 0, v4 admits ≥ 1; deleting or corrupting a snapshot still fails closed; missed issuer run → empty lists within 36 h |
| **T09** | Interim serving rule (report-only first): show each ticket's joint with every leg's `p` clipped to its bin's certified cap next to the raw joint | Local | S | Dec 26 tickets re-rendered with both numbers; no placement logic changed |
| **T10** | `frozen_evaluator.py` writes `verdict.json` (H7); ledger reads JSON; baseline must be Kalshi ask or mid; committed-report overwrite refused | OpenCode | M | Ledger rebuild from JSON reproduces today's 53 rows minus those lacking a market baseline; SLQ-049-style overwrite attempt fails |
| **T11** | Auto-audit queue (H8) and audit report schema | Local + Claude | S | Creating a positive `verdict.json` produces an `AUD-*` brief within 10 min |
| **T12** | `shadow_scorer.py` + automatic `SHADOW_PAPER` on PASS + gate computation (H9) | OpenCode | M | A PASS audit yields a non-empty `shadow/<id>.jsonl` after the next slate; `promotion_ready` populated when gates pass on a synthetic fixture |
| **T13** | Standard `## Tickets` table in every CLA prompt + `ticket_extractor.py` (H6) | Local / Sonnet | S | Running it over today's 28 reports yields ≥ 1 queue item per report with `parent` set |
| **T14** | Intraday grading (H1) | Local | M | A 10:00 AM tip is graded before 2:00 PM the same day |
| **T15** | Reconciler: resolve the 123 `launched` items and ≥ 15 stale `running` status files to `done / failed / requeue` from artefacts | Local | S | `launched` count ≤ live sessions |
| **T16** | Heartbeats for every loop (`<loop>.heartbeat.json`) and extend `ops/watchdog.py` `COMPONENTS`; route `opencode_cron_alerts.jsonl` into the same alert file | OpenCode | M | Killing a test loop raises an alert within 10 min; all ~17 loops listed |

### P2 — this week (remove structural waste)

| ID | Ticket | Owner | Effort |
|---|---|---|---|
| **T17** | Feature-store contract, manifests, symlink migration (5.7) | OpenCode | M |
| **T18** | Odds-history harvest → walk-forward replay → L1 evidence partitions for the issuer | Freebuff study + Local job | L |
| **T19** | Daily paid-feed snapshots and as-of joins (CLA-010 tickets) | OpenCode | M |
| **T20** | Crawl ledger + topic registry (5.8); one podcast/Scribd pipeline instead of four | Local | M |
| **T21** | model_continuous: reserved slot or move to a free OpenCode worker; skip a round when the stored input hash is unchanged; replace the fixed 1,800 s sleep with "new graded rows exist" | OpenCode | S |
| **T22** | `orchestration_scorecard.py`: recompute Section 7 daily from `events.jsonl` (zero tokens) | Local | M |
| **T23** | Document refresh: standing order 25, README tier table and plan name, daemon docstrings, `LOOP_CONTRACT.md` gate 7 | Sonnet | S |
| **T24** | Credential-expiry alarm (CLI credential lapses 2027-01-24) and a one-turn auth preflight before each claim burst | Local | S |

---

## 7. Scorecard: what "zero-bottleneck" means in numbers

| Metric | Today (measured) | Target | Source after T22 |
|---|---:|---:|---|
| Certified rows served per slate | 0 for 51 days | ≥ 50 | `data/lists/alt50_all_*.md` |
| Final → first grade | 10–19 h | ≤ 30 min | H1 file timestamps |
| Positive verdicts audited within 24 h | 0% automatic | 100% | `events.jsonl` |
| Findings in shadow | 0 of 46 | every audit PASS, same day | ledger |
| Oldest unadjudicated ledger row | 3–4 days | ≤ 48 h | ledger |
| Claude allowance use per 5-h window | ≈ 45% then lockout | 75–85%, 0 lockouts | `runs.jsonl` |
| Claude reports with a consumer ticket | 2 of 28 (7%) | 100% | `parent` links |
| Freebuff slot occupancy | 70–85% | ≥ 92% | daemon heartbeat |
| Freebuff dead-session share | 28.4% | < 10% | daemon log |
| Queue-empty heartbeats | 23–26% | 0 | daemon heartbeat |
| Unreconciled `launched` items | 123 | ≤ live sessions | `queue.json` |
| OpenCode free workers | 1 | 3 | daemon heartbeat |
| Go Plus lead over monthly pace | 19.9pp | ≤ 10pp | `opencode_usage.json` |
| Loops with heartbeat coverage | 3 | all (~17) | watchdog |
| Same-topic launches without a parent link | ≥ 8 per day | 0 | topic registry |

---

## 8. Risks, policy conflicts and decisions needed

1. **`LOOP_CONTRACT.md` gate 7 ("Blaine approves any change to live placement scripts") conflicts with standing order 1 ("never ask Blaine to approve").** Recommendation: Grok Bot records the rule that a `PROMOTION_READY` packet auto-enables its feature flag after a 24-hour no-veto window, and reports it afterwards. Promotion to *shadow* needs no approval under either reading, and is where all the lost time is.
2. **Auto-promotion and the optimiser's curse.** Many studies are run, so some pass by chance. Mitigations already in the design: Holm-adjusted folds in the verdict, an independent adversarial audit, a forward shadow period scored on real Kalshi asks, and automatic retirement. Do not relax any of them to speed the funnel.
3. **Fail-closed must survive v4.** The current gate's one virtue is that nothing false gets through. Keep hash pinning, 36-hour validity and revocation-at-any-time; put the issuer in a process no builder can import.
4. **Standing order 21 ("never stop the bots") and the governors.** The governors pace *launches*; they never stop a running job. The existing `HARD_STOP` in `opencode_daemon.py` does stop workers, and T05 makes its false trigger impossible.
5. **Unknown allowances.** `C` in Section 4.3 is an estimate from one lockout; weekly caps and the "Duet $500/wk promo" in the brief appear nowhere in the repository beyond the docs audit [U]. T02 measures `C` instead of assuming it.
6. **Write-guard gap is open now.** Until T01 lands, every parallel Claude worker can edit any repository file; only the prompt restrains it.
7. **Summary-word trap is open now.** Until T02 lands, add one line to the parallel prompt: "End with a five-line summary; do not use the words quota, rate limit, limit reached or overloaded in it." This report's own completion message was worded with that constraint in mind.

---

## 9. What I could not verify

- Whether any loop is alive right now (no process tools). "Dark" means "its log stopped".
- The installed cron table (`crontab -l` denied); "not scheduled" rests on run logs.
- Any number in Section 4.3 that depends on the Claude plan; the cost of the 19 parallel runs (imputed from serial-run rates).
- Duplicate rates across crawlers and the true overlap of the six availability stores (needs code execution or database reads).
- Whether the idle-done rule causes the 94 stalled studies (B5, [H]).
- Whether the calibration board will accept replay-based L1 evidence (policy).
- Content age of calibrator artefacts (mtimes were reset by the Dec 15 restore); the claim is only "not modified since".
- The pooled bins in B1 are from placed tickets and are not independent; they motivate the design and certify nothing.

---

## Appendix A — Evidence index

| Claim area | Files read |
|---|---|
| Registry | `research/calibration_registry/{README.md,registry.py,adapters.py,activation.json,current.json}`, `versions/honest-selected-20261105-v3/snapshot.json`; `research/model_continuous/mr58_registry_recert_2026-12-11/{NO_CERTIFICATES.md,reader_dryrun.json}`; `data/lists/alt50_*` |
| Pooled calibration | `research/calibration/oos_tier_thresholds.json` |
| Promotion | `research/closed_loop/{LOOP_CONTRACT.md,PROMOTION_LEDGER.md,loop_runs.jsonl,state.json}`; `scripts/closed_loop_harness.py` (lines 17, 28, 482, 727, 743, 758) |
| Claude tier | `research/claude_architect/{README.md,queue.json,runs.jsonl,state.json,run_claude_architect.py,run_claude_parallel.py,zero_idle_watchdog.py,write_guard_hook.py,claude_settings.json,worker2-5.log,drain_loop.log,zero_idle_watchdog.log}`, `logs/cron.log`, `logs/CLA-037_20261226T140629.json`, `logs/CLA-010_w5_*.log` |
| Freebuff | `research/freebuff_runs/{nonstop_daemon.py,run_freebuff.py}`, `logs/nonstop_daemon.log`, `logs/*.status.json`, `queue/queue.json`, `queue/` and `queue/launched/` listings, `MASTER_FINDINGS.md` (token counts only) |
| OpenCode | `research/freebuff_runs/{opencode_tiers.py,opencode_usage.py,opencode_budget.json,opencode_daemon.py}`, `logs/{opencode_usage.json,opencode_free_state.json,deepseek_usage.json,opencode_daemon.log,opencode_cron.log,opencode_cron_alerts.jsonl}` |
| Feedback loop | `research/forward_tracker/runs.jsonl` and report mtimes; `research/calibration/` listing; `research/daily_grading_*` listing; `research/model_continuous/{supervisor.log,LOOK_LEDGER.jsonl,LOOK_COUNTS.md}`; `scripts/daily_grading_run.sh` |
| Supervision | `research/ops/watchdog.py`, `scripts/ensure_running.sh`, `research/blindspots/QUALITY_AUDIT.md` (QA-2026-12-26-1357) |
| Feature stores / crawls | `data/` and `data/_guardian_paid_feeds/` listings; grep of `*.py` for store paths; `data/odds_api_historical/manifest.json`; `research/odds_api_backfill/harvest.log`; `research/firecrawl_sources/{README.md,logs/runner.log,CREDIT_LOG.md,live_balance.json,DAILY_BUDGET,CREDIT_FLOOR,runner_state.json}`; `research/discovery/` listing |
| Policy | `BLAINE_STANDING_ORDERS.md` (top 60 lines), `research/MODEL_BLUEPRINT.md`, `research/chief_of_staff/BOT_ROSTER.md`, `research/docs_monitor/2026-12-26_four_platform_docs_audit.md` |

## Appendix B — Arithmetic

**B.1 Freebuff slot occupancy** (heartbeat counts by active slots 0…7).
Dec 25: 19, 12, 8, 11, 21, 20, 159, 14 → Σ = 264 heartbeats, Σ(slots × count) = 1,297 → 4.913 of 7 = 70.2%; idle = (7 − 4.913) × 24 = 50.1 slot-hours.
Dec 26 to 14:15: 1, 11, 4, 8, 4, 9, 17, 105 → 159 heartbeats, 941 → 5.918 of 7 = 84.5%; idle = 1.082 × 14.25 = 15.4 slot-hours.
Dec 26 05:00–08:59: 1, 11, 3, 5, 4, 7, 3, 11 → 45 heartbeats, 178 → 3.956 of 7 = 56.5%.

**B.2 Claude cost rates** (`runs.jsonl`). Fable xhigh: 18.726 + 14.847 + 8.597 + 19.452 + 11.721 + 9.106 = $82.449 over 2,520 + 2,175 + 1,056 + 2,157 + 1,832 + 929 = 10,669 s → $0.007728/s = $27.8/h; mean $13.74, 1,778 s. Sonnet high: 2.584 + 2.667 = $5.251 over 900 s → $0.005834/s = $21.0/h; mean $2.63.

**B.3 Allowance estimate.** Window 13:10–13:59 PT (49 min), from `worker*.log` and `runs.jsonl` start/end times. Fable minutes: w2 29.3, w3 11.75, w4 48.85, w5 42.0, serial 46.8 = 178.7 min = 10,722 s → $82.9. Sonnet minutes: w2 19.6, w3 36.4, w5 6.9 = 62.9 min = 3,774 s → $22.0. Total ≈ $104.9. If the window had instead opened at the 12:41 burst start, the figure would be about $156; the reset time printed by the CLI supports 13:10.

**B.4 Joint inflation.** ln(0.892/0.925) = −0.03633; × 50 = −1.8165; e^ = 0.163. Believed joint 0.925^50 = 2.03%; at the measured rate 0.892^50 = 0.33%. A 50× ticket that looks break-even is worth about 16 cents per dollar.

**B.5 Certificate sample size.** n = z²·p(1−p)/m², z = 1.96, p = 0.925: m = 0.02 → 667; m = 0.045 → 132. Design effect 1 + (3.14 − 1) × 0.1 = 1.21 → 807 and 160. Days = n / arrival rate (113/day pooled; 9.4/day cell).

**B.6 OpenCode pace.** 49% used / (0.291 × 30 d) = 5.61%/day; pace 100/30 = 3.33%/day; ratio 1.69. Remaining 51% / 21.3 days = 2.39%/day = 43% of recent burn. Fallback: 0.521 / 0.008 = 65.1 → 6,512%.

**B.7 Funnel shares.** EDGE=True 72 of 871 tokens = 8.3%; DEPLOYABLE_FIX=True 95 of 796 = 11.9%; dead sessions 153 / 539 = 28.4%; completed states 848 / 1,111 = 76.3%; `launched` 123 / 954 = 12.9%.

## Appendix C — Patch sketches (not applied; for T01 / T02)

```python
# run_claude_parallel.py — reuse the serial runner instead of a second command builder
import run_claude_architect as rca           # same directory

model, effort, fallback = rca.resolve_route(item)
cmd = rca.build_cmd(item, model, effort, fallback)        # allow-list, hook, json, -- prompt
rca.append_run({"event": "start", "id": cid, "worker": worker_id, "model": model,
                "effort": effort, "epoch": time.time()})
rc, timed_out = rca.run_claude(cmd, str(log_file), timeout=3600)
res, _raw = rca.parse_result(str(log_file))

limited = bool(res) and (res.get("api_error_status") == 429
                         or res.get("api_error") == "usage_limit_reached")
auth    = bool(res) and res.get("api_error_status") == 401
ok      = report_path.exists() and report_path.stat().st_size > 500 \
          and bool(res) and not res.get("is_error")
# limited -> requeue, no attempt, sleep until the reset time; auth -> pause tier, one alert;
# ok -> completed; else -> failed (attempt consumed). Never inspect Claude's prose.
```

The JSON fields used above are present in a real limited run (`logs/CLA-037_20261226T140629.json`: `api_error_status: 429`, `api_error: "usage_limit_reached"`, `is_error: true`, `terminal_reason: "api_error"`).

```python
# governor: launch only if the window can afford the expected cost
EXPECTED = {("fable", "xhigh"): 13.74, ("claude-sonnet-5-6", "high"): 2.63, ("opus", "high"): 3.64}
BURN_PER_S = {"fable": 0.007728, "claude-sonnet-5-6": 0.005834, "opus": 0.005561}

def can_launch(model, effort, runs, now, C, u=0.8, window_start=None):
    spent = sum(r["total_cost_usd"] for r in runs
                if r.get("event") == "end" and r["epoch"] >= window_start)
    spent += sum(BURN_PER_S[r["model"]] * (now - r["epoch"]) for r in open_starts(runs))
    return spent + EXPECTED[(model, effort)] <= u * C
```

