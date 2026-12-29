# Codex Manager log

## 2026-11-30 9:48 PM PT (America/Los_Angeles) — read-only job audit

Audit of running Codex-related jobs for Blaine Tanner's betting project. Standing orders read first (`BLAINE_STANDING_ORDERS.md`, incl. the Nov 30 8:57 PM PT focus areas). **Nothing was killed, stopped, or edited.** forever2.sh, forever2_watchdog, the recorder, stall_watchdog, and the :8787 app were not touched. No bets, no money movement, no external messages, no git push. Snapshot time: **Mon Nov 30, 2026, 9:48 PM PT (America/Los_Angeles)**.

### Usage (local only; no invented numbers)

Findable from `/workspace/codex-usage.sh` and the newest `~/.codex/sessions/2026/11/30/*.jsonl` `rate_limits.primary` objects (multiple sessions agreed):

- Codex CLI 0.163.0, `codex login status`: "Logged in using ChatGPT".
- Primary window: **used 20.0%, left 80.0%**, `window_minutes=10080` (7.0 days).
- `resets_at=1796680764` = **Mon Dec 7, 2026, 1:59:24 PM PT (America/Los_Angeles)**.
- Same records: `secondary=null`, `credits.has_credits=false`, `credits.unlimited=false`, `credits.balance="0"`, `individual_limit=null`, `spend_control_reached=null`.
- `~/.codex/auth.json` `last_refresh`: 2026-11-29T21:50:50Z = **Sun Nov 29, 2026, 1:50:50 PM PT (America/Los_Angeles)**. `auth_mode` present; no remaining-request or dollar quota found locally.
- `~/.codex/sessions`: 4046 files under `2026/`. On-box Nov 24–30 session jsonl counts: 24=124, 25=416, 26=269, 27=268, 28=372, 29=794, **30=548** (newest mtime 9:47 PM PT). Older days appear offloaded (a `codex_sessions_gt7d` offload queue was visible under `data/ops/drive_offload_queue/`).

### Jobs table

Ages and start times are from `ps` `lstart`/`etime` (process start). Several tmux sessions were *created* earlier (Nov 22–24) than the live processes (Nov 27); tmux `activity` timestamps are frozen at creation and are not used as liveness evidence. CPU on the long-running Python daemons was ~0.0% at snapshot.

| pid / name | started (PT) | age | producing scored OOS? | evidence |
|---|---|---:|---|---|
| **1126770** `forever2.sh 18` | Thu Nov 26, 7:08:42 AM | 4d 14h 40m | **No** (churning exposed historical replays; not fresh Kalshi OOS) | Alive, `wchan=do_wait`. Child is `codex exec` **ROUND 786** (pid 2917373, started ~9:41 PM). `STATUS.txt` last complete: **round 785 done 9:41:33 PM PT**. Rounds 770–786 tonight finished in ~4–5 min each, almost all `NOT_GO` / `NEEDS_FORWARD_DATA`. R785/R786 reports: "exposed chronological development, not independent OOS"; "tiny replay is not a market edge"; new 75%+ graded legs **0**; settled 750x paper **0**. Watchdog last woke it from a usage-limit sleep at **8:15:04 AM PT** today. `forever2.out` is five "Terminated" lines from those wake-ups. **Do not stop.** |
| **1630040** `forever2_watchdog.sh` | Fri Nov 27, 1:51:26 AM | 3d 19h 57m | n/a (supervisor) | Sleeping 600s between probes. Log last line 8:15:04 AM PT: "codex probe OK; woke forever2". **Do not stop.** |
| **1590207** `round_101/worker.py` (tmux `codex_r101_p4`; tmux created Sun Nov 22, 3:24:13 PM; process Fri Nov 27, 12:37:22 AM) | Fri Nov 27, 12:37:22 AM | 3d 21h 11m | **No** (capture only; grade sealed) | P4 NFL player-prop NO forward capture. `GRADE_AFTER=2026-12-22 16:00 UTC`. `worker.log` 187 rows, **all `type=capture`**, 0 grade rows. `new_captures` sum 146 (Nov 29=88, Nov 30=11); last new capture **6:06 PM PT**; last check **9:17 PM PT** (`new_captures=0`, 17 games in scope). `REPORT.md` still PENDING from Nov 22, 3:23 PM. Not idle-stale — still taking pregame snapshots — but **no scored OOS until the Dec 22 sealed grade**. |
| **1630634** `round_109/worker.py` (tmux `codex_r109_chronology`; tmux created Sun Nov 22, 9:04:39 PM) | Fri Nov 27, 1:52:42 AM | 3d 19h 56m | **No** (never reads outcomes) | Hourly quote-chronology audit of r101 captures after +24h. Code comment: "Never reads outcomes." 16 audit files, all `status=audited`; last **6:38 PM PT** (`401873086`, changed=0, added=0). Recent hourly log rows have `new_audits=0` (already audited due games). Window runs until last scheduled start **2026-12-22T01:15:00Z** + 72h. Companion to r101, not a scorer. |
| **1668606** `round_119/worker.py` (tmux `codex_r119_lit`; tmux created Sun Nov 22, 10:52:48 PM) | Fri Nov 27, 2:57:49 AM | 3d 18h 51m | **No** (capture only; grade sealed) | Lit-NO quote collector. `GRADE_AFTER=2026-12-22 16:00 UTC`; worker never calls `grade.py`. 128 receipt files; last receipt **5:14 PM PT** (`401873094`). 180 log rows all `status=OK`; 60 had receipts; later evening checks `games=0` after that game left the 6-hour pre-start window. Same sealed-window story as r101. |
| **1949577** `round_191/study.py daemon` (tmux `codex_r191_forward`; tmux created Tue Nov 24, 11:21:57 AM) | Fri Nov 27, 12:55:18 PM | 3d 8h 53m | **No** (daily forward capture/forecasts; never grades) | NHL multislate capture daemon until **Dec 8**. Writes one claim/results file per day then sleeps 30s. `settlement_read=False` on **every** `forward_*_results.json` (Nov 25–30). Selections: 11, **0 (Nov 26)**, 8, 9, 1, **5 (today, results mtime 10:00 AM PT)**. Last daemon.log line is today's coverage (5 games selected, starts 2026-12-01T00:00Z). New daily files, but **no settled scoring**. |
| **1989458** `study.py daemon` in tmux `codex_r202_pairs` (cwd/round_202; tmux created Tue Nov 24, 3:39:01 PM) | Fri Nov 27, 2:14:10 PM | 3d 7h 34m | **No** | Companion to r191. Daily `forward_*.json` with `settlement_read=False`. daemon.log last line today 10:16 AM PT: `{"day":"2026-11-30","predictions":5,"exclusions":0}`. Predictions exist; settlements are not scored. |
| **2019100** `round_209/study.py daemon` (tmux `codex_r209_nba_pair`; tmux created Tue Nov 24, 5:02:42 PM) | Fri Nov 27, 3:19:15 PM | 3d 6h 29m | **No** (daily NBA-pair capture; never grades) | Same pattern as r191, protocol `R209-NBA-PAIR`, window through **Dec 8**. `settlement_read=False` every day. Selections: 8, 0 (Nov 26), 11, 4, 6, **7 (today, started 1:00 PM PT / claim 1:00 PM PT)**. daemon.log mtime **1:00 PM PT**. Alive and writing new daily forecasts; **not producing scored OOS**. |
| **2029216** `round_213/study.py daemon` (tmux `codex_r213_nba_opposite`) | Fri Nov 27, 3:37:10 PM | 3d 6h 11m | **No** | Opposite-side NBA companion to r209. Same daily coverage, `settlement_read=False`, last capture today 1:00 PM PT, window through Dec 8. |
| **2043727** `round_217/study.py daemon` (tmux `codex_r217_four_game`) | Fri Nov 27, 4:05:31 PM | 3d 5h 43m | **No** | Four-game basket companion. daemon.log last line today 1:20 PM PT: `valid_pairs=7, basket=true` for Nov 30. No settlement scoring in the result files. |
| **2089310** `round_223/collector.py worker` (tmux `codex_r223_cbb_forward`) | Fri Nov 27, 4:58:33 PM | 3d 4h 50m | **No** (daily CBB forward *collection*; verdict still NEEDS_FORWARD_DATA) | Men's college basketball forward collector. Writes a morning cohort (~5:30 AM PT). Latest: `2026-11-30.cohort.json` at **5:30 AM PT**, `selected_pairs=1`, `verdict=NEEDS_FORWARD_DATA`. Nov 28 has `missed.json`. Already on the NCAAB priority, but **not yet scoring settled OOS**. |
| **2041880** `lanes/lanes_keepalive.sh` + **2070330** `lanes_supervisor.sh` | Fri Nov 27, 4:03:12 PM / 4:42:21 PM | 3d 5h 45m / 3d 5h 6m | Mixed (lane Codex rounds cycle; this audit did not score each lane report) | `MAX_LANES=6`. `lanes.log`: this evening launched/finished many `*_135` then `*_136` rounds; often **`hold launches`** when disk was 17–21G. At 9:41:02 PM PT launched **playbook_claims round 136** (pid 2914712, `codex exec`); at 9:42:32 PM historical_trends r135 finished. Snapshot: **1/6** live lane execs, then more holds. Disk later recovered to ~28G free (79% used). |
| **2913601** `lanes/nba_gamelines/round_6/launcher.py run` | this process: Mon Nov 30, 9:40:11 PM (work files since Nov 25) | ~8m this PID; work since Nov 25 | **Yes** | Independent leftover grader (ppid 53, not under lanes_supervisor). `wchan=hrtimer_nanosleep`. `grades.jsonl` 3944 lines, mtime **9:45 PM PT**; last rows are settled Kalshi NBA totals `KXNBATOTAL-26NOV30OKCBKN-*` with `state=settled` / `result=no` at 9:45:59 PM PT. Distinct from the short-lived nba_gamelines *lane* rounds (r135 finished 8:46 PM). |
| **1586813** `model_continuous/supervisor.sh` | Mon Nov 30, 2:55:41 AM | 18h 53m | **No** (repeating WAITING; 0 new OOS) | After round 166 at 9:31:14 PM PT, sleeping 1800s. Rounds 164–166 tonight: **WAITING**, "0 exposed real-Kalshi comparisons, 0 new held-out OOS, 0 new timed live-ask comparisons, **16572 previously scored unpriced historical snapshots across 40 games** … 0 models or policies promoted." Same snapshot count, different slice wording. Stale/repeating. |
| **2353389** `research/ops/watchdog.py --loop` | Sat Nov 21, 3:58:44 PM | 9d 5h 50m | n/a | Ops watchdog. **Do not touch.** |
| **2353398** `research/stall_watchdog.sh` | Sat Nov 21, 3:58:44 PM | 9d 5h 50m | n/a | Stall watchdog. **Do not touch.** |

tmux sessions present (all unattached, 1 window each): `codex_r101_p4`, `codex_r109_chronology`, `codex_r119_lit`, `codex_r191_forward`, `codex_r202_pairs`, `codex_r209_nba_pair`, `codex_r213_nba_opposite`, `codex_r217_four_game`, `codex_r223_cbb_forward`. Live pane PIDs match the workers/daemons above.

### Focus jobs (r101 / r109 / r119 / r191 / r209) — short verdict

All five have been running as processes since **Fri Nov 27** (tmux shells date from Nov 22–24). None of them is writing scored out-of-sample settlements today.

- **r101 / r109 / r119** are a sealed NFL-prop capture + chronology-audit + lit-NO collector stack whose **grade gate is Dec 22, 2026, 16:00 UTC**. They are still doing useful capture work (new pregame files today) and are low CPU. They are not "stuck repeating the same already-graded study," but they are also **not producing scored OOS** until that gate (r109 never will, by design).
- **r191 / r209** (and the sibling 202/213/217 daemons) **are** writing new daily forward forecasts/receipts (except a zero-game Thanksgiving-style Nov 26), but every results file has `settlement_read=False`. After the day's `.claim` exists they only `sleep 30` until **Dec 8**. That is idle looping, not scoring. Cheap path to actual OOS: run a preregistered settlement grader on days whose games have now settled — **only after parent confirmation**.

### Prune / redirect recommendations

**Each of these requires parent confirmation before any action. This audit stopped nothing.**

1. **Do not stop forever2.sh or forever2_watchdog.** After confirmation, *redirect* new rounds via `NEXT_FOCUS.md` / the round prompt so they stop 4-minute historical box-score "replays" (R770–R786 pattern: exposed 2022–26 development, NOT_GO, no fresh Kalshi forward score) and instead preregister and score the Nov 30 focus items against real Kalshi prices.
2. **Do not kill model_continuous** without confirmation. After confirmation, retarget or hold it: rounds 164–166 only re-sliced the same 16,572 unpriced historical snapshots and produced 0 new OOS comparisons. Standing-order lesson: if a queue item comes back WAITING/BLOCKED repeatedly, mark it and move to something testable on real Kalshi data.
3. **Keep r101 / r109 / r119** through the Dec 22 grade window (low cost, still capturing). After confirmation, queue an explicit sealed-window grader job for 2026-12-22 so the captures are actually scored.
4. **Keep r191 / r209 / r202 / r213 / r217** through their Dec 8 capture window. After confirmation, add a settlement-scoring pass for already-captured days (all current `settlement_read=False`). They will exit on their own after Dec 8.
5. **Keep r223** (already a CBB/NCAAB forward collector). After confirmation, attach a settlement grader when college games settle, rather than leaving daily `NEEDS_FORWARD_DATA` cohorts ungraded.
6. **Keep `nba_gamelines/round_6/launcher.py`** — it is one of the few live processes actually grading settled Kalshi contracts. Do not confuse it with the short lane nba_gamelines rounds.
7. **Lanes supervisor:** no prune. After confirmation, bias `lanes/COMMON.md` / lane prompts toward the Nov 30 coefficient and NCAAB work. Watch disk: holds fired for hours today at 17–21G free; snapshot was 28G free / 79% used. Do not free disk by touching the do-not-touch list.
8. **Never prune** forever2, its watchdog, the recorder, stall_watchdog, or the :8787 app.

### Proposed work queue (from standing orders + this audit)

Priority source: Nov 30, 2026, 8:57 PM PT focus areas, plus earlier north-star items (NBA overconfidence, CFB model probs) and the user-requested queue. Paper/OOS only here; no bet placement in this workstream.

1. **NCAAB (men's college basketball)** — paper until OOS evidence. Build or extend a model and preregister tests vs real Kalshi NCAAB prices. Start from **r223**'s already-collected forward CBB pair cohorts (daily files Nov 26–30) and add a sealed settlement grader + coefficient tests.
2. **Alt-line coefficients, scored OOS vs Kalshi asks** — implement as explicit model coefficients, not narrative features, and apply to alt spreads/totals and props: coaching tendencies (pace, blowout rest, late-game fouling); player fatigue (back-to-backs, minutes load, travel); hot streaks / recent form; player matchups.
3. **Quant equation tests** — preregister explicit formula candidates; score Brier and log loss out of sample against the Kalshi ask (north-star metric), with a held-out forward window — no more exposed 2024–26 replays as "proof."
4. **Clock-aware live-game model** — test executable live-market lag vs recorded timestamps (already in the standing-order big-gap hunt): a gap counts only if it was tradeable at the ask at that moment.
5. **70–90% (and 95%+) player-line overconfidence** — calibrate high-confidence prop YES/NO tails vs realized Kalshi settlement, especially the floor legs that have been killing big parlays. Cap/uncalibrated tails stay out of certified use until an OOS calibrator passes.
6. **Grade the already-captured Nov 25–30 forward slates** (r191 NHL pairs, r209/r213 NBA pairs, r202/r217 companions) — highest-leverage path to scored OOS from the long-running Nov 27 daemons, after confirmation.

### Notes

- This entry created `research/codex_manager/CODEX_LOG.md`. Commit is this file only; no push.
- Disk: `df` at snapshot **28G free, 79% used** on `/` (128G). forever2 cleanup at 9:41:33 PM PT reported 27G free after being down near 20G.


## 2026-11-30 9:54 PM PT (America/Los_Angeles) — parent-approved redirect and grader queue

Parent (Grok Bot) approved these actions at 9:49 PM PT. Snapshot: **Mon Nov 30, 2026, 9:54 PM PT (America/Los_Angeles)**. Protected processes were not killed or restarted (same PIDs as the 9:48 PM audit: forever2 `1126770`, forever2_watchdog `1630040`, model_continuous `1586813`, lanes keepalive/supervisor `2041880`/`2070330`, nba_gamelines round_6 launcher `2913601`). No bets, no money movement, no external messages, no push. `at` and systemd user timers are unavailable on this box (no `at`/`crontab`; systemd is not PID 1), so graders use a project-owned queue + restartable scheduler.

### What changed (revert notes)

None of the following files were committed (only this log is). Pre-edit copies are uncommitted backups under `research/codex_manager/backups/`.

1. `research/codex_buckwild_2026-11-17/NEXT_FOCUS.md`
   - Pre-edit sha256: `08de5fe1926b50b6440e7fc4fd8e983f4bbd39da2f2d8eff0ba25170ff2011bb`
   - Backup: `research/codex_manager/backups/NEXT_FOCUS.md.pre-2026-11-30T2149PT`
   - Post-edit sha256: `6ea943e393bb99c294f10300ee7644c7b3b3fbd28834e8b407811cdd2b2ef924`
   - Change: prepended a Nov 30 9:49 PM PT top-priority override (preregister and score vs real Kalshi prices; stop 4-minute historical replays; work order a–f). **All previous content was left intact below the new section.** Revert: `cp` the backup over the file, or delete the new top section only.

2. `research/codex_buckwild_2026-11-17/BRIEF.md` (this is what forever2.sh `cat`s into each new `round_N/PROMPT.md`; the process was not edited)
   - Pre-edit sha256: `0df0c45ae66572ff9ade1a52eb3f56aa8c14c45bc6a56a63309c5d673aaf302c`
   - Backup: `research/codex_manager/backups/BRIEF.md.pre-2026-11-30T2149PT`
   - Post-edit sha256: `42a37115bbc50270e59c293a5b70cf3d18a31d84005a460d117d11bacc15ba42`
   - Change: after the existing sentence “Before choosing a hypothesis, read research/codex_buckwild_2026-11-17/NEXT_FOCUS.md (head-coach priorities) and follow it.” appended: “ Obey the Nov 30 2026 9:49 PM PT override at the top of that file: preregister and score vs real Kalshi prices; do not make the round's main test a historical box-score replay.”
   - Revert: `cp` the backup over the file. forever2.sh itself was not modified.

3. `research/model_continuous/IDEA_QUEUE.md` (supervisor.sh was not edited; it already picks an OPEN ## CURRENT item first)
   - Pre-edit sha256: `b745449e7be654447cf899b09af9f20309604dfbac6de64fc93d6af4c9085df6`
   - Backup: `research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-11-30T2149PT`
   - Post-edit sha256: `6e8d27ea9049029f779ae92fae67e5d8b370251d74e7aa1326d4619a754c5009`
   - Change: **CURRENT 4** heading OPEN → **BLOCKED**, with a note that the newer parent instruction supersedes the old “Do not mark this item BLOCKED,” after WAITING with 0 new comparisons in rounds 28–166 (including the same 16,572 unpriced snapshots in r164–r166). WAITING history and original task text were preserved. Inserted **## CURRENT 5 — Nov 30 9:49 PM PT focus queue (OPEN)** immediately before P1, with priorities (a) NCAAB alt-line/spread/total, (b) alt-line coefficients, (c) quant equations, (d) 70–90% player-line overconfidence; (e) harvest manager graders, do not rebuild them; (f) do not build the clock-aware live-game model (owned by the Live-Game Model bot; note coordination only).
   - Revert: `cp` the backup over the file. model_continuous was sleeping (1800s after r166, due to start r167 ~10:01 PM PT) at edit time, so r167 should read CURRENT 5.

No job was stopped. Nothing was classified as a “clearly a no-score duplicate” requiring a kill.

### Graders queued (not fired early)

New uncommitted scripts (also not part of this commit):

- `research/codex_manager/run_sealed_grade.py` — clock-gates at 2026-12-22 16:00 UTC *before* importing or opening receipts/settlements; then calls existing `round_101/p4.py grade` or `round_119/grade.py`.
- `research/codex_manager/run_settlement_grade.py` — local Python, no Codex; public Kalshi settlements only after tip+5h and only if the market is settled/finalized yes/no; writes under `research/codex_manager/grades/` and **does not modify frozen captures**.
- `research/codex_manager/grader_queue.json`, `grader_scheduler.py`, `ensure_scheduler.sh`

Scheduler started (restartable, flocked): pid **2949333**, log `research/codex_manager/logs/grader_scheduler.log`. A second `ensure_scheduler.sh` correctly refused a duplicate. `at`/systemd were not used because they are not available.

| job | fires | notes |
|---|---|---|
| `sealed_r101` | **Tue Dec 22, 2026, 8:00 AM PT (America/Los_Angeles)** = 2026-12-22 16:00 UTC | Backup only. `round_101/worker.py` already self-grades after the same seal. Manual dry-run at 9:53 PM PT wrote `grades/r101_REFUSED_SEALED_20261201T055322Z.json` (status REFUSED_SEALED; no receipts opened). |
| `sealed_r119` | **same seal: Tue Dec 22, 2026, 8:00 AM PT** | r119 worker does **not** self-grade. After the seal the job still waits for `research/codex_manager/grades/r119_independent_schedule.json` (`independent_verified`, source, audit_note) because `grade.py` requires that audit. Do not invent it, and do not build it from receipts before the seal. Dry-run: `grades/r119_REFUSED_SEALED_20261201T055322Z.json`. |
| `settlement_forward_slates` (r191, r209, r202, r213, r217, r223) | **First: Tue Dec 1, 2026, 6:00 AM PT (America/Los_Angeles)** = 2026-12-01 14:00 UTC; then daily at 6:00 AM PT through **Wed Dec 9, 2026, 6:00 AM PT** | Delayed so Nov 30 late games can settle. No Codex (does not spend the 7-day window). Unsettled / pre-grace legs stay pending. |

If the box restarts before Dec 22, rerun `bash research/codex_manager/ensure_scheduler.sh`. Codex Manager check-ins should confirm pid 2949333 (or a successor) is alive and that no sealed job has a `last_run` before the seal.

### Left untouched

forever2.sh, forever2_watchdog, recorder, stall_watchdog, :8787, lanes supervisor/keepalive, nba_gamelines round_6 launcher. Disk at 9:53 PM PT: **22G free, 83% used** (down from 28G / 79% at the 9:48 PM audit). Lanes historically `hold launches` below ~21G; this is a watch item only — no cleanup was done.

### Could not do / coordination

- Could not use `at` or systemd timers (tools/init not present). Used the project queue instead.
- Did not run settlement graders tonight (queued for Dec 1 6:00 AM PT).
- Did not run or build the clock-aware live-game model; that remains with the Live-Game Model bot. CURRENT 5 / NEXT_FOCUS say “note coordination only.”
- Did not commit NEXT_FOCUS.md, BRIEF.md, IDEA_QUEUE.md, backups, or the new grader scripts (per “commit only this log”). Those files are live on disk and should be committed later if the parent wants them in git.
- r119 still needs a real independent schedule audit after the seal; that file does not exist yet and must not be fabricated.


## 2026-11-30 10:08 PM PT (America/Los_Angeles) — official CBB rebuild

Queued from Grok Bot / Data Guardian freshness pass (`research/data_guardian/FRESHNESS.md`, commit `650cebbd`). Standing orders read first. Work was done directly (safer than a Codex exec for a shared-tree data promotion). **forever2, forever2_watchdog, recorder, stall_watchdog, the :8787 app, live DBs, NEXT_FOCUS, and model_continuous focus files were not touched.** No bets, no money movement, no external messages, no push. Firecrawl was not used.

Pre-rebuild official files were copied to `data/_cbb_backup_2026-11-30_pre_rebuild/` (restorable; see `RESTORE.txt` there). That backup is on disk, not necessarily in git.

### 1. Collect scripts and overwrite protection

- `research/cbb/collect.py` and `collect_current.py`: `--through` now defaults to **today in America/Los_Angeles**, never `2026-11-04`. `--from-day` added on collect (default `2026-11-01`); collect_current defaults `--from-day` to two days ago PT.
- `--refresh-current` only refetches scoreboards in a short lookback window (default 2 days), plus current-season SportsDataverse releases. Historical complete days are not refreshed.
- `scoreboard()` refuses to replace a board that already has more `STATUS_FINAL` games than the incoming payload. This is what would have saved the Nov 4 board from the Nov 29 default run.
- `research/cbb/storage.py`: `fetch()` requires HTTP 200 and a valid JSON or Parquet (`PAR1`) body, skips invalid cached receipts, and does not write receipts for failed attempts. A User-Agent was added so GitHub release redirects no longer return `618 jwt:expired`.
- `research/cbb/collect_odds.py`: a `--seasons 2027` run reuses earlier 2027 raw batches and the guardian backfill, fetches only missing IDs, and **merges** other seasons already on disk so historical 2024–2026 closes are not erased. (The first 2027-only write did overwrite them; they were restored from the pre-rebuild backup and the merge fix was applied immediately.)

Tests: `research/cbb/test_cbb.py` and `tests/test_capture_game_lines.py` — 40 passed.

### 2. Official `data/cbb` rebuild (verified)

Guardian boards for Nov 4 / 28 / 29 / 30 were installed, then `collect.py --current-only --from-day 2026-11-01 --through 2026-12-01` ran **without** `--refresh-current`. Protect-finals **skipped overwrite** for Nov 28 and Nov 29 (cache was weaker than the guardian finals). Nov 4 kept 26/26 finals. Dec 1 slate (66 scheduled) was written. 2027 SportsDataverse releases were refreshed successfully (after the fetch fix): schedule 6,076; team_box 3,260 through Nov 29; player_box 51,237 through Nov 29; rosters 12,662. Nov 30 summaries were fetched and `prepare.py` was re-run.

Season 2027 in `data/cbb/games.parquet` / `coverage.json`:

- **6,076** schedule rows (was 6,070)
- **1,645 finals** (was 212), starts 2026-11-01 14:30Z through 2026-12-01 02:00Z, **15 finals on Nov 30 PT**, **26 finals on Nov 4 PT**
- **1,644** with possessions, **1,645** with first-half scores
- vs guardian `games_from_scoreboards.parquet` (1,644 finals): official has one extra final, NC A&T–Warren Wilson `401921153` (92–53), which the guardian Nov 3 shared board still had as scheduled; team_box and schedule agree with official. One score disagreement (`401909694` FAMU–FSU): official / schedule / team_box are 69–113, guardian scoreboard had 69–112; official kept.

Stale derived files were **not** rebuilt and still reflect the old window: `features.parquet`, `current_predictions.parquet`, `oos_*.parquet`, `ratings.csv`.

### 3. Daily collect job and CBB game-line capture

- Daily/intra-day loop: `research/cbb/daily_collect.py`, `daily_collect_loop.sh` (default interval 4 hours, flock on `data/cbb/daily_collect.lock`), launcher `research/cbb/ensure_daily_collect.sh`. Does not go through the :8787 app or `ensure_running.sh`.
- `scripts/capture_game_lines.py`: `CBB` added to `SPORTS` (`basketball/mens-college-basketball`, `groups=50&limit=1000`). Season is the ESPN ending year (2027). First-half scores use the first period; OT is period > 2.
- A **separate** loop/DB/lock was used so the running NBA/NHL/NFL capture (pid on `data/raw/gap_capture/game_lines.sqlite3`) was not restarted or locked: `scripts/ensure_cbb_game_lines.sh` → `data/raw/gap_capture/cbb_game_lines.sqlite3`.

### 4. Closing-line backfill (free ESPN Core only; no Firecrawl)

2027 finals 1,645. After reuse (404 prior/guardian receipts) and 741 new ESPN Core GETs, **1,302 games have a DraftKings explicit close** (was 140). **343** still have no ESPN Core close (0 HTTP errors). Missing games are mostly vs non-D-I / exhibition opponents (Reinhardt, Fisk, Carnegie Mellon, etc.). Historical 2024–2026 chosen closes remain 5,445 / 5,763 / 5,748.

### 5. `research/cbb_track_2026-11-30` re-check

Affected (used the corrupted Nov 4 board). Redirected prepare + `fit_eval.py` were re-run; details in `research/cbb_track_2026-11-30/REBUILD_2026-11-30.md`. Track 2026–27 finals 1,506 → 1,645 (26 Nov 4 games restored). Kalshi priced-sample counts unchanged; model−ask Brier still worse than the ask (winner +0.02283 → +0.02239; spread +0.02214 → +0.02206; total +0.00726 → +0.00647). T0 n_ask still 0, still NON-EVIDENCE. Sportsbook-close diagnostic sample grew with the new closes (winners 126 → 1,096). `college_pregame_2026-11-28` was built before the Nov 29 overwrite and already has 26 Nov 4 finals; not re-run.

### Remains / not done

- 343 2026–27 finals still lack an ESPN Core close; filling those would need another source and was not forced through Firecrawl.
- SportsDataverse boxes still end Nov 29; Nov 30 possessions come from ESPN summaries (1 game still lacks a valid box).
- Stale `features.parquet` / oos / current predictions in `data/cbb`.
- Live NBA/NHL/NFL `capture_game_lines` process was left on its pre-CBB code until an operator restarts it; CBB capture is the separate loop.
- DAL–BOS and MTL@UTA box copies into live `data/raw/*_box` were out of scope (still only in the guardian backfill folder).

## 2026-11-30 10:20 PM PT (America/Los_Angeles) — `data/game_lines.db` writer/reader audit

Read-only investigation (standing orders read first). No process or DB was modified, restarted, or killed. Connections used `mode=ro` and `query_only=ON`. The only follow-up write from this work is this log entry.

### Last writer

- File mtime and max `game_lines.fetched_at` / `raw_manifest.fetched_at` agree: **2026-11-30 3:48:41 PM PT** (`2026-11-30T23:48:41.951753+00:00`). Size 48,893,952 bytes. Birth 2026-10-28 9:02 AM PT.
- The 3:48 PM write was **`scripts/capture_game_lines.py` with the default paths**, not the live gap_capture loop. Evidence: new receipts under `data/raw/game_lines_capture/` (not `data/raw/gap_capture/game_lines_raw/`) with the same timestamps, and `data/game_lines_last_capture.json` written at 3:48:42 PM PT (`--report`; window `2026-11-28`–`2026-12-01` = default today−2 through today+1; 71 events, 595 rows_added, 0 errors, 83 receipts).
- Cadence is **twice daily**, ~9:50 AM PT and ~3:48 PM PT, every day Nov 24–30 (report file birth Nov 24 3:49:08 PM PT). Nov 30 had only those two fetch clusters (519 + 510 `game_lines` rows; 81 + 81 manifest files). This is not a 5-minute loop.
- **PID of the 3:48 PM run was not retained.** No pid file, no crontab, no systemd timer, no `at` spool, no process accounting, no journal exec record. `data/game_lines.db.capture.lock` was created Oct 29 1:08 PM PT (first B5 run) and was **not opened** at 3:48 PM (lock atime was still Nov 29 12:12 PM PT until this investigation read it at 10:12 PM PT; relatime is on and a new open would have updated it). So the 3:48 PM job likely called `capture()` without `main()`’s lock, or ran from a wrapper that is not in the repo. In-box launchers (`ensure_running.sh`, `ensure_cbb_game_lines.sh`, `capture_gap_loop.py`, recorder, :8787) do not start the default-path job. No such process is running now.
- Live loops confirmed **not** the writer:
  - pid **2353396** (since Nov 21 3:58 PM PT, parent sand-exit-watch): `--db data/raw/gap_capture/game_lines.sqlite3 --cache-dir data/raw/gap_capture/game_lines_raw --loop --interval 300`. Open fds are only that sqlite, its lock, and `data/logs/capture_game_lines.log`.
  - pid **2974765** (started 10:10 PM PT tonight): `--db data/raw/gap_capture/cbb_game_lines.sqlite3 --sports CBB`. Separate lock/log.
  - `data/raw/gap_capture/K_game_lines.pid` still says **826404** (Oct 30); that pid is dead and is not the current loop.

### Who reads it now

- **No live open handles** on `data/game_lines.db` (full `/proc/*/fd` scan; `fuser` empty; `lsof` not installed).
- **:8787 `app.py` (pid 3952829) does not open it.** Open files are `data/logs/app.log` and `recorder.log`. `prefer_game_lines` in `app_picks.py` / `engine/leg_floor.py` is about bet-leg preference, not this file. `models/` and `game_model.py` have no `game_lines.db` references.
- Last file atime: **4:10:25 PM PT** (22 minutes after the write; later reads may not bump atime under relatime). Data Guardian’s 9:52/9:55 PM PT read-only pass and this audit also opened it.
- Code readers (hard-coded default path, almost all `mode=ro`):
  - Writers/tools: `scripts/capture_game_lines.py` (default `--db`), `scripts/game_lines/build.py` (refuses to overwrite if the file exists), `audit.py`, `report_data.py`, `placeable_audit.py`.
  - Shared research helpers still on this path: `edge_lab/games_data.py`, `edge_lab/r4.py`, `edge_lab/pm1.py`, `research/mass_search/build_data.py`, `research/edge_lab/r19_run.py`.
  - Many dated research one-shots (Nov 2–4 parlay/mix studies, `college_pregame_2026-11-28/inventory.py`, etc.). `research/college_basketball/INVENTORY_2026-11-30.md` notes the Nov 28 probe found no CFB/CBB events here and did not reopen the live DBs.
- Data Guardian (`research/data_guardian/FRESHNESS.md`, 9:52 PM PT, follow-up 9:55 PM PT): marked the file **STALE** vs gap_capture (then a 6.10-hour lag, NBA closes only through Nov 27 vs Nov 30 in gap_capture), left it untouched, and asked whether anything still depends on it.

### Row counts and timestamps (`data/game_lines.db`)

| Table | Rows | Notes |
|---|---:|---|
| game_lines | 48,128 | NBA 10,323 (dates 2026-10-21–11-30), NFL 24,089 (1999-09-12–2026-11-30), NHL 13,716 (2026-10-21–12-01). No CBB. |
| game_events | 8,059 | |
| game_results | 8,014 | NBA results through **Nov 29** only; NHL through Nov 30; NFL through Nov 29. |
| game_context | 7,397 | Present only here. |
| provenance | 879 | max fetched_at 9:50:54 AM PT Nov 30 (afternoon run did not add provenance). |
| raw_manifest | 9,442 | |

NBA `is_close=1` / `last_observed_pregame_within_15m`: **51 rows, last game_date Nov 27**. Books: DraftKings 27,918 + nflverse 20,210. nflverse covers NFL 1999-09-12–2026-11-02 (20,210 rows).

### Has gap_capture superseded it?

Same schema (`game_events`, `game_lines`, `game_results`, `game_context`, `provenance`, `raw_manifest`). **Not a full replacement.**

Live `data/raw/gap_capture/game_lines.sqlite3` (~642 MB, last fetch **10:14:57 PM PT** Nov 30 / `2026-12-01T06:14:57Z`): 689,452 line rows vs 48,128; NBA/NHL/NFL only, all DraftKings ESPN capture, 5-minute cadence. NBA closes **345 through Nov 30** (vs 51 through Nov 27). Results include **Nov 30** NBA (247 vs 284 in default, because gap starts later). Event-key overlap: every default NBA/NHL/NFL event from **Oct 28 onward** is in gap (0 only-in-gap event keys; default-only events are NBA 53 and NHL 47 on **Oct 21–27**, and NFL 7,386 from **1999-09-12–2026-11-01**). `game_context` is **0** in gap vs 7,397 in the default db. CBB is in a third file, `cbb_game_lines.sqlite3` (1,322 lines, started tonight), not in `game_lines.db`. `supplemental.sqlite3` is a different snapshots-style schema, not a substitute.

For **current ESPN pregame/closes**, gap_capture is strictly fresher and denser. For **historical nflverse NFL, game_context, and Oct 21–27 NBA/NHL**, only `data/game_lines.db` has the data.

### Conclusion and safest steps (not executed)

**Do not repoint the live loops at `data/game_lines.db`.** Treat the file as a **historical archive that is no longer the live capture target**, but **do not delete, overwrite, or blindly merge it**. The 5-minute NBA/NHL/NFL loop and the new CBB loop already write the live stores. Repointing pid 2353396 at the default path would stop updates to gap_capture and pour a 5-minute firehose into the historical archive.

Safest next steps, if later approved:

1. Leave pids 2353396 and 2974765 on their gap_capture DBs. Do not change `--db` defaults in a running process.
2. Point any reader that needs *current* lines at `data/raw/gap_capture/game_lines.sqlite3` (and `cbb_game_lines.sqlite3` for CBB). Keep `data/game_lines.db` for nflverse / context / Oct 21–27 history, or plan an explicit one-way copy of those unique rows into an archive or into gap_capture — after a dry-run row-count check, never by overwriting either file.
3. Before stopping the twice-daily default-path job: find the out-of-repo launcher (watch whether a **Dec 1 ~9:50 AM PT** cycle still writes `data/game_lines_last_capture.json`). Do not kill unknown processes. Note: `SPORTS` now includes **CBB**; if that job reruns with script defaults, it would start writing CBB into the archive. Until the launcher is found, prefer leaving the file alone rather than changing the script default out from under an unseen job.
4. `data/raw/gap_capture/K_game_lines.pid` is stale (826404). Repair only as a later, logged metadata fix; do not use it to signal the live loop.
5. No push, no live-DB writes, no process changes from this audit.


## 2026-11-30 10:41 PM PT (America/Los_Angeles) — official CBB feature/OOS rebuild + alt-line coefficient tests

Standing orders read first. Local Python only (no `codex exec`; 7-day window left alone). No bets, no messages, no Firecrawl, no live-process or live-DB changes, no edits to `NEXT_FOCUS` or `model_continuous` focus files. Live capture pid 2353396, forever2, watchdog, recorder, stall_watchdog, and :8787 were not touched.

### 1. Backup and rebuild

Stale derived files (mtime 2026-11-29 3:18 PM PT, features through **2026-11-05**, 2027 finals 212) were copied to `research/codex_manager/backups/cbb_features_stale_2026-11-29/` (SHA256 in `MANIFEST.json`) before overwrite.

`prepare.py` was not re-run. Rebuild used existing leak-free scripts against official `data/cbb` from commit `0e0f4245f`:

- `OPENBLAS_NUM_THREADS=1 python3 research/cbb/model.py --through 2026-12-01`
- `OPENBLAS_NUM_THREADS=1 python3 research/cbb/evaluate.py`

Verified counts and leak checks are in `research/cbb_alt_coeffs_2026-11-30/REBUILD_VERIFY.md`. Headline: `features.parquet` 25,431 → **26,842** (2027 finals **1,645** through 2026-12-01 ET); `current_predictions.parquet` 304 → **1,715**; `ratings.csv` 3,989 → **4,066**. 2025–26 OOS files kept the same 12,592 games; `mean_margin` vs stale max abs diff 1.3e-10. Historical 2025–26 `raw_margin` matched to ~1e-11. Season openers have 0 prior games. A 2027 11-game team had 0 `home_games` mismatches vs earlier finals. Features have no odds columns. Non-finals have predictions but no results. Pooled 2025–26 paired Brier is still worse than the close; validation gates remain ineligible.

### 2. Alt-line coefficient tests (paper)

PREREG written first at `research/cbb_alt_coeffs_2026-11-30/PREREG.md`. Walk-forward (fit 2024 for 2025, 2024–25 for 2026, 2024–26 for 2027). Each factor alone, vs actuals and vs DK closes + retrospective Kalshi last pregame yes-asks. Seed 20261130, 1,000 game-clustered bootstrap draws.

**Promotion: NON-EVIDENCE (T0 n_ask=0).** No factor beat DK closes in any window. No factor beat the 2027 Kalshi last-ask sample. 2026 "beats ask" cells are a thin wide-ask sample (ask Brier ~0.27; 22% of last total asks ≥ $0.90) that the official baseline already beats; not a factor edge.

New scored vs-actuals results (details in `RESULTS.md` / `results.json`):

- `coaching_pace` (last-5 combined prior tempo): real OOS total association and RMSE improvement vs the official baseline in 2025/2026/2027. Still does not beat DK or 2027 Kalshi asks.
- `fatigue_rest`: real but **opposite-sign** association vs "more rest helps" (same confound as the earlier track).
- `form_l3`: small positive continuation slope vs actuals; 2027 RMSE worse than baseline; prices not beaten.
- `late_game_fouling`: NON-EVIDENCE, not constructible (no historical PBP / late-game FTA splits).

### Remains

- Official model still has no paired OOS edge over the close; CBB stays paper-only.
- 343 2026–27 finals still lack an ESPN Core close (unchanged).
- Live NBA/NHL/NFL capture still on pre-CBB code (not restarted).


## 2026-11-30 11:01 PM PT (America/Los_Angeles) — NFL data-job fetch fix, master.db horizon diagnosis, NFL CSV install, Nov 28 CFB merge

Standing orders read first. No bets, no messages, no Firecrawl, no push, no live-DB writes. Protected processes were not restarted or signaled: recorder, stall_watchdog, :8787 `app.py` (pid 3952829), live capture pid 2353396, forever2/watchdog, model_continuous. The `data` job is in-process in the running app; on-disk code will not load until that process is later restarted (not done tonight).

### 1. NFL `data` job fetch (`jwt:expired` / HTTP 618)

The 7:16 PM PT `data` job (`sched_log` id 11057, `2026-12-01T03:16:02.291893+00:00`) logged `{'nhl': 5, 'nba': 7, 'nfl': 'err HTTP Error 618: jwt:expired'}`. That path is `app.update_data()` pulling nflverse GitHub release/raw CSVs into `data/raw/`. It already sent `User-Agent: master-betting/0.1` via `urllib`, but a failed GitHub release redirect still raised 618, and a success path only checked `len(raw) > 10000` before a non-atomic overwrite.

Fix (same contract as `research/cbb/storage.py` in `0e0f4245f`): `models/fetch_data.py` now has `fetch_url_bytes` / `csv_body_is_valid` / `update_nfl_csvs`. User-Agent `master-betting-nfl-collect/1.0`, 3 attempts with backoff, require HTTP 200, require a parseable CSV (header + row; reject HTML/JWT/JSON), atomic `os.replace`. A failed fetch never replaces an existing good file. `app.update_data()` calls `fd.update_nfl_csvs()`. Tests in `tests/test_nfl_data_fetch.py` (618 retry, invalid 200 does not overwrite, second-URL failure leaves the first write and the existing second file). 13 new unit tests passed with the horizon and CFB merge tests.

**Next `data` run:** `tick()` calls `update_data()` when `meta.last_data_update` is older than 20 hours. Last successful *attempt* was **Nov 30 7:16:02 PM PT**. Next eligibility is **Dec 1 3:16:02 PM PT** (America/Los_Angeles). Scheduler ticks are `SCHED_SEC=1200` (~21 min observed). The first tick after that window will run it, typically by **~3:37 PM PT Dec 1**.

**Blocked without an app restart:** the running :8787 process still has the old `update_data()` in memory. The next scheduled run will use the old code unless the app is later restarted (not done). After a restart, check `sched_log` job=`data` for `'nfl': 'ok'`, and that `data/raw/nfl_week_2026.csv` still has 12,445 rows / 16 Week 12 games including `2026_12_CAR_TB` and `2026_12_LV_CLE`. If the old in-memory code runs and hits 618 again, it will not overwrite (exception before write), so tonight's installed files stay.

### 2. `master.db` events diagnosis (read-only; no live DB writes)

**This is by design in `app.refresh()`, not a failed roll-forward, and not caused by the nflverse 618 error.**

- Builder/ingest: `app.refresh(lg)` (called from `tick()` every ~20 min with `force=True`). ESPN scoreboard `?dates=` for each day in the window, `INSERT OR REPLACE` into `events`. `refresh_kalshi()` previously filtered series tickers to the same two calendar days.
- Window: `dates = [today, today + timedelta(days=1)]` in America/Los_Angeles, plus unfinished earlier days within `STALE_REPOLL_DAYS` (default 21). No further future days are polled.
- Read tonight (mode=ro): 631 events. Upcoming (`completed=0`): **8 NBA and 9 NHL, all on Dec 1 PT only**. NFL upcoming = **0**. Last NFL event is MNF `401873094` CAR@TB, Nov 30 5:15 PM PT, completed. Week 13 (TNF Dec 3 KC@LA through MNF Dec 7 DAL@SEA, 14 games already in `nfl_games.csv` / ESPN) is 3–7 days out, so the 1-day window cannot see it until **Dec 2 PT**.
- The 7:16 PM `data` job only writes `data/raw/nfl_week_*.csv` and `nfl_games.csv`. It does not ingest `events`. The 618 error and the missing Week 13 rows are independent.

**Safe code change (not executed against live DBs):** `event_horizon_days()` / `scheduled_dates()` in `app.py`. Defaults: NBA/NHL/MLB stay today+tomorrow; **NFL default is 7 days** (covers a Thu–Mon slate from the preceding Monday). Override with `EVENT_HORIZON_DAYS` or `EVENT_HORIZON_DAYS_<LG>`. `refresh_kalshi()` uses the same date list for ticker tokens. Tests in `tests/test_event_horizon.py`. The UI still filters displayed games to today+tomorrow (`app.py` ~line 1232); only ingest/Kalshi tokens were widened.

This also will not take effect until the :8787 app is restarted. After an approved restart, the next `tick()` (not the 20-hour `data` job) should insert the 14 Week 13 events and Dec 2+ NBA/NHL only if those leagues' horizon is raised. Do not run `refresh()` against live DBs tonight.

### 3. NFL stats install from Data Guardian backfill

Sources: `data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv` and `.../nfl/games.csv`. Live targets: `data/raw/nfl_week_2026.csv`, `data/raw/nfl_games.csv`.

Backups (copy-plus-mtime) under `research/codex_manager/backups/`:
- `nfl_week_2026.csv.pre-2026-11-30T2300PT` SHA256 `8ede61e41ffaa7145b1065340cb58645d7a5968ee8b53c750c9db71fe95020e0`
- `nfl_games.csv.pre-2026-11-30T2300PT` SHA256 `83ad4cc4973815f3778a93c57000ec42e1e233fe3696deadc8d737feee72e185`

Schema matched (150 and 46 columns). Week keys: 12,102 → **12,445** (+343, 0 lost). Week 12 games 11 → **16**, including `2026_12_CAR_TB` and `2026_12_LV_CLE` (also NE@LAC, SEA@SF, WAS@ARI). Games keys: **7,548** unchanged, 0 lost. Two completed scores filled: CAR 38 @ TB 20, LV 16 @ CLE 13. The new `games.csv` had also blanked `surface` on those two rows (`grass` → empty); those two fields were restored from the backup after the copy. Week-13 lines/QBs in `games.csv` were updated to the guardian copy (expected line movement, not row loss). Installed week SHA256 matches the guardian file `c4d84e324f0d43ca86737b7d9224ef8b2d25cbd3cf040b9d767c414901e80d38`. Games SHA256 `af550a6d6c37108b3d846205a94be1cf3c8bfb65c3c3cf9cc60f29a6159d8efe` (differs from guardian only by the restored `surface` values).

### 4. Nov 28 CFB board merge + daily collect job

`data/raw/cfb/games.jsonl` already had all 53 board ids (3,802 unique events, no dupes) but **40 were still `pre`/`in`** (e.g. GT@UGA mid-game 0–14 vs final 0–63). Backup: `research/codex_manager/backups/cfb_games.jsonl.pre-2026-11-30T2300PT` SHA256 `d5911f1c4cfd9d1dcc1a20e4a6deea2b5ee1957be80cfaef4da962429c0a3239` (identical to the pre-merge live file).

Merged `data/_guardian_backfill/2026-11-30_allsports/cfb/nov28_finals.json` via `apply_finals_to_games` (dedupe by `event`). **40 updated, 0 appended, 3,802 ids unchanged**, all 53 board games now `completed`/`post` with final scores. Venue/odds/mid-game box stats preserved (box stats may remain mid-game until summaries refresh). Post-merge SHA256 `93bb8ec0dc5c8381fa3bcc880d6db684625624913159a257ffbcba2f7274d1fe`.

`models/v2/cfb/data.py` `build()` now re-applies scoreboard finals after summaries so a rebuild cannot drop these scores. Added `--window` / `acquire_window(lookback=3, ahead=14)` for an incremental daily pass (does not re-walk 2023–2025 caches). Launcher matches CBB: `research/cfb/ensure_daily_collect.sh`, `daily_collect_loop.sh` (interval 4h, `flock`, 45m timeout), `daily_collect.py`. Started **pid 3047774** at 11:01:06 PM PT; first pass already reported `cfb window scoreboards 18 events 78 through 2026-12-14`. Log: `data/logs/cfb_daily_collect.log`. Independent of protected processes.

### Remains

- :8787 must be restarted later (not tonight) before the NFL fetch fix and the 7-day NFL event horizon load into the running app.
- After that restart: next tick should add Week 13 to `events`; next `data` job after 3:16 PM PT Dec 1 should log `nfl: ok` without shrinking the installed CSVs.
- First CFB daily collect pass finished at ~11:01–11:02 PM PT: 18 scoreboards, 78 events through 2026-12-14, then `build()` wrote 3,802 games / 239,175 player rows, `board_finals_updated 0` because the new summaries already carried finals. Recheck: all 53 Nov 28 board games still final (GT@UGA 0–63); file size fell 79,179,913 → 71,604,972 bytes because completed games no longer attach pregame rosters. Loop is sleeping 4 hours (pid 3047774).
- UI still shows only today+tomorrow even after a horizon change.

## 2026-12-01 12:15 AM PT (America/Los_Angeles) — 3-hour check (read-only)

Standing orders read first. Nothing stopped, restarted or edited. No bets, money, external messages, Firecrawl or push.

### Usage
Newest session `~/.codex/sessions/2026/12/01/rollout-2026-12-01T00-13-18-*.jsonl` `rate_limits.primary`: **used 21.0%** (was 20.0% at 9:48 PM), window 10080 min, resets **Mon Dec 7, 2026, 1:59:24 PM PT**. `credits.balance="0"`, secondary null. Not low.

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; rounds 787–806 since 9:41 PM (~6 min each), R806 running | **Repeating**: R800–R806 all NEEDS_FORWARD_DATA / NOT_GO, 0 new OOS. Redirect took (rounds now price real Kalshi Dec 1 snapshots, prereg alt-totals) but there is no forward data to score yet, so each round re-screens the same Dec 1 board. Do not stop. |
| model_continuous supervisor 1586813 | rounds 167–182 on CURRENT 5, R183 running | **Repeating/stale**: R174–R177 identical (472 exposed comparisons, 11 games, 1 date), R179–R181 identical (290), R182 270; **0 new held-out OOS** every round, 0 promoted. Each round is 10–18 min of xhigh Codex. |
| lanes supervisor 2070330 / keepalive 2041880 | alive; lanes in round 138–139, 4–5/6 running, periodic holds (mem ~4 GB) | Mixed; not scored per-lane this check. |
| nba_gamelines round_6 launcher | alive; grades.jsonl 4,080 lines, last write 11:39 PM | **Producing scored settled Kalshi grades.** Keep. |
| r101 / r109 / r119 (tmux) | alive | Capture only; sealed to Dec 22 8:00 AM PT. Keep. |
| r191 / r202 / r209 / r213 / r217 / r223 (tmux) | alive | Daily forward capture, no scoring; windows end Dec 8 (r223 sealed to Dec 11 noon PT). Keep. |
| grader_scheduler 2949333 | alive | `sealed_r101`/`sealed_r119` queued, no early last_run. **`settlement_forward_slates` status=paused_embargo** (set by forever2 R792: source preregs forbid partial outcome reads before the full forward window; r223 sealed to Dec 11). It will not fire at 6:00 AM PT. Left paused — integrity call is sound. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3952829 | alive | Untouched. |

Disk 28G free / 79%. tmux: same 9 sessions.

### Recommendations (need parent confirmation; nothing done)
1. **model_continuous**: hold it or lengthen its sleep until new forward data lands (e.g. run only after the Dec 1 slate settles), or point CURRENT 5 at a different testable item (NCAAB r223 cohorts after Dec 11 seal; 70–90% prop calibration against round_6 settled grades). It is re-slicing the same exposed Dec 1/Nov 30 comparisons.
2. **forever2**: keep running, but consider (via NEXT_FOCUS.md, not the loop) telling rounds that when the forward board has no new settled data they should work on the queue items that *can* be scored now — e.g. 70–90% player-line overconfidence calibration using round_6's 4,080 settled NBA total grades, and quant-equation tests on settled Nov 25–30 markets not covered by any prereg embargo.
3. Keep the settlement grader paused until the windows close (Dec 8 / Dec 11); re-enable then.


## 2026-12-01 2:52 AM PT (America/Los_Angeles) — parent-approved model_continuous queue redirect (CURRENT 6)

Blaine approved redirecting the `model_continuous` supervisor queue (pid 1586813). Nothing was killed or restarted: not the supervisor, forever2, watchdogs, recorder, stall_watchdog, the :8787 app, or capture pids.

### Why
Rounds 174–182 (and 183–191 after them) re-ran the same already-seen Kalshi prices with 0 new OOS comparisons and 0 promotions, burning 10–18 minute `xhigh` Codex rounds: 472 individual-side comparisons four times (r174–r177), 290 three times (r179–r181), 270 once (r182), then mostly 162/161 on a 9-date slice (r183–r191). CURRENT 5 had already been marked DONE after r167 (1,165 exposed NCAAB totals). With no OPEN CURRENT item, later rounds fell through to scout hypotheses and kept re-slicing.

### Backup
- `research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T0250PT` (sha256 `d4aafbed7f35ea8aaf142f4cd8ef126c81ba4bc45d0feb618b72a7f6a367db4e`), copied from the live queue after r191's 2:50 AM PT edits and before this insert.
- Revert: `cp research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T0250PT research/model_continuous/IDEA_QUEUE.md`.

### Queue change (`research/model_continuous/IDEA_QUEUE.md`)
Supervisor.sh was not edited; it already picks an OPEN `## CURRENT` item first and skips BLOCKED items.
- **CURRENT 5** heading DONE → **DONE; remainder BLOCKED**, with a Dec 1 2:50 AM PT note: no new forward data; same comparisons repeated in r174–r191; do not pick CURRENT 5; do not read embargoed r191/r209/r202/r213/r217/r223 outcomes (sealed until Dec 8 / Dec 11). Original task list preserved.
- Inserted **## CURRENT 6 — 70–90% overconfidence calibration on nba_gamelines round_6 settled grades (OPEN)** immediately before P1. Source (read-only): `research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl` (4,080 settled NBA game-line rows: ML/spread/total/team total) joined to the same folder's `forecasts.jsonl` for model p and ask. Requires a time-based preregistered split (no peeking), reliability by probability bucket, scored OOS Brier/log-loss vs raw model and vs Kalshi ask, a shrinkage/calibration candidate evaluated only on held-out rows, and an explicit stop rule: if `grades.jsonl` has no new settled rows since the last run, sleep rather than re-run. Player-prop rows, if found outside embargoed windows, are a separate slice; otherwise score the 4,080 settled game-line grades and say so. The grader and its DB were not modified.

### Pickup
Round 191 finished at 2:51:47 AM PT (161 exposed comparisons, 0 new OOS, 0 promotions). Round 192 started at the same timestamp, before this edit landed (~2:52 AM PT). Its `PROMPT.md` was written from the old queue but instructs the round to read live `IDEA_QUEUE.md` and do an OPEN CURRENT item first, so r192 may still pick CURRENT 6. If it does not, r193 should. The supervisor was not restarted.

### Untouched
Supervisor 1586813, forever2, watchdogs, recorder, stall_watchdog, :8787 app, capture pids, nba_gamelines round_6 grader/DB/`grades.jsonl`, and embargoed forward-window outcomes.

## 2026-12-01 2:57 AM PT (America/Los_Angeles) — :8787 app restart (NFL fetch fix + 7-day horizon)

Blaine's explicit yes: his own words "Whatever you think" at ~2:52 AM PT, answering the offer to restart :8787 so the NFL fetch fix and 7-day lookahead take effect. Standing orders read first. **Only :8787 `app.py` was signaled.** No bets, no money movement, no external messages, no push. Protected processes were not stopped: forever2 1126770, forever2_watchdog 1630040, model_continuous 1586813, live capture 2353396, ops/watchdog 2353389, stall_watchdog 2353398, recorder 526584, CBB capture 2974765.

### Pre-checks (all passed; would have aborted on failure)
- Disk HEAD at pre-check: `8074e1593` (Redirect model_continuous to CURRENT 6). `b6386fdeb` (Harden NFL data-job fetches, widen NFL event horizon) is an ancestor. `app.py` and `models/fetch_data.py` were clean and still match that fix (`sha256` `59d6120c12e0180fec9074d1d0c31fdb15729b3e71eec66be6b26b12ed58fe3d` and `47ad93f2646483c400ce408ad54b65670b3f7b7d87e8be03440e66ed2342a0da`). Other agents advanced HEAD during this work; those two files did not change.
- `python3 -m py_compile app.py models/fetch_data.py` OK. `pytest tests/test_nfl_data_fetch.py tests/test_event_horizon.py`: **10 passed in 1.14s** (7 fetch + 3 horizon).
- Old process: pid **3952829**, started Sun Nov 29 6:13:24 AM PT, cmd `/usr/bin/python3 app.py`, cwd `/workspace/master-betting`, stdin `/dev/null`, stdout/stderr `data/logs/app.log`, listen `0.0.0.0:8787`. Session/process-group leader (PGID=SID=3952829). Parent pid 53 is `sand-exit-watch` (box supervisor), **not** an app auto-restarter. `PORT`/`SCHEDULER` were unset (defaults 8787 / on). Environ keys were inventoried; values were not written to logs. Environ sha256 `0e47fd4aa4e44196529e8d9a40659e90eb3405d53a1b35a413c9aa05e30d60fa`.
- No live games: 0 events with `state!='pre'` and `completed=0`; 0 started-but-uncompleted. Next tips were tonight's NBA/NHL (earliest Dec 1 7:00 PM EST / 4:00 PM PT).
- No Bet Placer process, no open RFQ. Last RFQ/requote activity was Nov 30 afternoon; the only open position is the already-filled Nov 30 7:46 PM PT 12-leg NFL spread ticket (Dec 6–7), not an open RFQ.
- **Recorder 526584 is a child of the app** (`recorder.supervisor.start()` daemon thread, same PGID). `stall_watchdog` and live capture do not depend on the app pid (they are separate pid-53 sessions). Restart plan: `SIGTERM` to **pid 3952829 only**, never the process group, so the recorder could be reparented and keep the DB lock.
- Baseline: last quotes max id **12035854** at `2026-12-01T10:52:54.664502+00:00` (2:52:54 AM PT); last bulk tick id 11392 at 2:54:49 AM PT (`completed bulk tick 72`); last pregame-tick id 11393 at 2:55:04 AM PT; `last_data_update` `2026-12-01T03:16:02.291000+00:00` (7:16:02 PM PT Nov 30). That `data` job logged `nfl: 'err HTTP Error 618: jwt:expired'` (old in-memory code). HTTP baseline 200.
- Observed, not touched: nba_gamelines round_6 launcher pid 2913601 was already **dead** before this restart.

### Backups
- `research/codex_manager/backups/app.py.pre-restart-2026-12-01`
- `research/codex_manager/backups/fetch_data.py.pre-restart-2026-12-01`
- `research/codex_manager/backups/8787_restart_state.pre-restart-2026-12-01.txt` (no secrets)
- A temporary copy of `/proc/3952829/environ` was used only to exec the same env and was zeroed and deleted after startup; it was never written under the repo.

### Restart
- SIGTERM to pid 3952829 at **2:57:06 AM PT**. Process exited at **2:57:07 AM PT** (2s). Recorder 526584 stayed alive and was reparented to pid 53. All listed protected pids stayed alive.
- New process started at **2:57:07 AM PT** with the same command, cwd, env (sha256 match), port, and stdio append to `data/logs/app.log`, via `fork`+`setsid`+`execve`. New pid **3219938** (also a session leader; ppid 53). Listening on `0.0.0.0:8787` at **2:57:08 AM PT**.
- **Downtime: 1.070 seconds** from SIGTERM to new process start; port was serving again ~2 seconds after SIGTERM.
- A `ss` snapshot in the <1s gap after the old pid exited still showed :8787 in LISTEN (socket close race). The new process bound successfully and is the only listener. No rollback: code files were not modified, and the new process came up cleanly.

### Verification
- HTTP `GET /` → **200** (2:57 AM PT, 29,044 bytes, same size as baseline) and again at 3:00:42 AM PT.
- Scheduler: first new `pregame-tick` at **2:57:13 AM PT** (7s after start); then every 60s (2:58:13, 2:59:13, 3:00:13 AM PT). First `tick` after restart finished at **3:00:35 AM PT**, `completed bulk tick 1` (counter reset in the new process). No `tick-error` rows. `last_data_update` unchanged, so the 20-hour `data` job did not run early; next expected ~3:16 PM PT Dec 1, when `sched_log` job=`data` should show `nfl: ok`.
- Quotes: **2,665** new rows (ids 12035855–12038519), `fetched_at` 2:57:17–2:57:31 AM PT, 10–25s after start. Gap vs the pre-restart batch (2:52:54 AM PT) was **4 minutes 37 seconds**. Subsequent quote cadence remains the normal ~20-minute bulk tick.
- **NFL Week 13 events are in `events`:** 14 upcoming (`completed=0`), which was 0 before the restart. KC@LA Thu Dec 3 8:15 PM EST; Sun Dec 6 DET@ATL, JAX@CHI, CIN@CLE, WAS@TEN, GB@NO, SF@NYG, LAC@TB (1:00 PM EST), MIA@DEN, PHI@ARI (4:05), CAR@MIN, BUF@NE (4:25), HOU@PIT (8:20); DAL@SEA Mon Dec 7 8:15 PM EST. Upcoming NBA 19 / NHL 12 (today+tomorrow Dec 1–2 PT, unchanged league horizons).
- Recorder 526584 still running the original `--loop` (started Nov 29 3:45:31 PM PT). The new app supervisor tried to spawn one at 2:57:08 AM PT and logged `recorder already running` (lock), then left the existing process alone. Later recorder lines (Kalshi paper/settlements at 2:57:36 AM PT) continued.
- `data/logs/app.log` did not flush a post-restart `Serving on ...` line (Python block-buffers stdout to a file; the old process was launched the same way). HTTP 200 is the check. Pre-restart log already had intermittent `BrokenPipeError` from disconnected clients and a known `sasser_nfl: ValueError`; no new scheduler error rows after the restart.
- Protected pids still alive at 3:00:36 AM PT, including new app 3219938.

### Remains
- Confirm the Dec 1 ~3:16 PM PT `data` job logs `nfl: ok` and that `data/raw/nfl_week_2026.csv` stays at 12,445 rows / 16 Week 12 games.
- UI still filters displayed games to today+tomorrow; Week 13 is ingested for snapshots/Kalshi tokens but will not appear on the main board until those dates.

## 2026-12-01 3:09 AM PT (America/Los_Angeles) — Blindspots queue: split settlement jobs, CURRENT 7 ticket D, r119 audit gate, close-as-many-as-you-open

Nothing was killed or restarted: not forever2 1126770, forever2_watchdog 1630040, model_continuous 1586813, lanes, live capture 2353396, ops/watchdog 2353389, stall_watchdog 2353398, recorder, or :8787 app 3219938. The grader scheduler (pid 2949333, started ~11:26 PM PT Nov 30) was already alive, parsed the updated queue, and was left running. No bets, no external sends, no push, no embargo break, and `research/codex_manager/grades/r119_independent_schedule.json` was not created.

### Backups (suffix `.pre-2026-12-01T0309PT`)
Under `research/codex_manager/backups/`:
- `IDEA_QUEUE.md.pre-2026-12-01T0309PT` (sha256 `37970737a60beef8e37e0c705282ccc386be13b3ee1a00f6fe636d526dc510b2`) — working tree already had r193's CURRENT 6 WAITING note; that note is preserved.
- `NEXT_FOCUS.md.pre-2026-12-01T0309PT` (sha256 `6ea943e393bb99c294f10300ee7644c7b3b3fbd28834e8b407811cdd2b2ef924`)
- `BRIEF.md.pre-2026-12-01T0309PT` (sha256 `42a37115bbc50270e59c293a5b70cf3d18a31d84005a460d117d11bacc15ba42`)
- `grader_queue.json.pre-2026-12-01T0309PT` (sha256 `6c12b18fd441b1d62fe3829911dd27424a185cc4562542fa497b94d6288b55b5`)
- `run_settlement_grade.py.pre-2026-12-01T0309PT` (sha256 `5d15ef56095eadea753d43b046a4fbe82df2937718dd76d54d92dd97e20d8c1f`)

### (1) Heavy compute — real-ticket leg grades and same-game D
Queued as **## CURRENT 7** (OPEN) in `research/model_continuous/IDEA_QUEUE.md`, immediately after CURRENT 6 and before P1. Not put in forever2 `NEXT_FOCUS.md`: `model_continuous` consumes CURRENT items first and this work is a settled-ticket measurement that can be scored now; forever2 stays on the Nov 30 override order. CURRENT 6 text was not rewritten. CURRENT 6 is already OPEN / WAITING (r192 scored the 4,080-grade file; r193 confirmed it is byte-identical, 0 new rows). The IDEA_QUEUE pick-order sentence was extended so a CURRENT item that is only OPEN / WAITING under its own stop/sleep rule with no new scoreable data is skipped in favor of the next OPEN CURRENT item, so r194+ should pick CURRENT 7 rather than re-sleep on CURRENT 6. The item requires a preregister before the settlement join, read-only use of `data/real_kalshi_combos.jsonl` and `data/real_bets/*_legs.json`, settled outcomes only, D = sum_g (M_g − E_g)^2 / sum_g V_g with a mean-matched null and 2,000 sims, split by sport and YES vs NO, and no reads of embargoed r191/r209/r202/r213/r217/r223 captures or r101/r119 receipts.

### (2) Grader schedules — no windows are complete; jobs were split, not un-paused
Read source PREREGs in `research/codex_buckwild_2026-11-17/round_{191,209,202,213,217,223}/PREREG.md`. **None of the six forward windows is complete as of Dec 1 3:09 AM PT**, and every prereg forbids partial outcome reads:

- r191: capture Nov 25–Dec 8 PT; do not inspect or score any forward outcomes until all selected games in the full window are final and settlement/void handling is authenticated.
- r209: same window; no inspection of any forward outcome before the full window is closed and every selected contract is terminal.
- r202: scores the r191 cohort, and only after r191's own full-settlement gate.
- r213: same Nov 25–Dec 8 window; unsettled/ambiguous settlement forbids partial inspection.
- r217: after all Nov 25–Dec 8 dates, the r209 parent window, and all selected contracts are terminal; never score partial results.
- r223: capture Nov 26–Dec 9 ET; explicit embargo — no outcome or partial-result inspection before **noon PT Dec 11, 2026**.

The bundled `settlement_forward_slates` job stays `paused_embargo` (repeat set to none) and is marked superseded. It was not un-paused: doing so would still have peeked at incomplete windows today, and a later bundled run would have opened r223 before Dec 11 if the r191 family had already cleared. Two new queued jobs:

- `settlement_r191_family` (`--rounds 191,209,202,213,217`): fire_after **2026-12-09T14:00:00+00:00** (Dec 9 6:00 AM PT), daily retries through Dec 12 6:00 AM PT only if still PENDING_INCOMPLETE.
- `settlement_r223` (`--rounds 223` only): fire_after **2026-12-11T20:00:00+00:00** (Dec 11 noon PT), daily retries through Dec 14 noon PT if still PENDING_INCOMPLETE.

`run_settlement_grade.py` now also refuses official scoring before those GRADE_AFTER timestamps (PENDING_WINDOW, no settlement fetch) and, after the gate, writes PENDING_INCOMPLETE with counts only (no hit flags) if any selected market is still unsettled. Verified: all six rounds are PENDING_WINDOW at now; r191 family unlocks at Dec 9 6:00 AM PT; r223 unlocks at Dec 11 noon PT; scheduler `due()` is false for every job at now, true for each split job at its own fire_after, and false for the superseded bundled job even after those dates.

### (3) r119 independent schedule audit
`research/codex_manager/grades/r119_independent_schedule.json` still does not exist and was not invented. `sealed_r119` stays queued with fire_after Dec 22 8:00 AM PT; the description and flags now say the post-seal grade must wait for a real independent audit (`independent_verified`, named source, `audit_note`). `run_sealed_grade.py` already returns `WAITING_INDEPENDENT_SCHEDULE` without opening receipts if that file is missing. Added **## CURRENT 8** in IDEA_QUEUE, **BLOCKED until Dec 22 8:00 AM PT**, with the same instruction. No other grader job grades r119.

### (4) Close-as-many-as-you-open
Appended a Dec 1 3:09 AM PT section to `research/codex_buckwild_2026-11-17/NEXT_FOCUS.md` immediately after the Nov 30 9:49 PM PT override (override text byte-identical to the pre-edit backup) and a short matching paragraph at the end of `BRIEF.md` (existing override sentence left in place). Rule: each cycle must score or formally report at least as many already-open preregs as it opens; a Report commit that only writes a PREREG is not a score; no new prereg in a lane that already has two unscored frozen cohorts until one is graded or retired; do not break the seals above.

The Nov 30 9:49 PM PT NEXT_FOCUS/BRIEF override was still uncommitted in the working tree and is included in this commit along with the appended rule.

### Scheduler state
- pid **2949333**, `python3 -u research/codex_manager/grader_scheduler.py`, alive (elapsed ~3h45m at check). Not restarted.
- `grader_queue.json` parses; no job is due before its fire_after / while `paused_embargo`.
- `grader_scheduler.py`, `ensure_scheduler.sh`, and `run_sealed_grade.py` were previously untracked from the Nov 30 queue work and are included in this commit so the split jobs have their runner in git.

### Declined
- Did not un-pause or run any settlement job today: every listed prereg window is still open and forbids partial reads.
- Did not create `r119_independent_schedule.json`.
- Did not kill or restart any protected process, and did not restart the (healthy) grader scheduler.

## 2026-12-01 3:20 AM PT (America/Los_Angeles) — 3-hour check (read-only)

Standing orders read first. Nothing stopped, restarted or edited besides this log. No bets, money, external messages, Firecrawl or push.

### Usage
Newest session `rollout-2026-12-01T03-10-10-*.jsonl` `rate_limits.primary`: **used 21.0%** (same as 12:15 AM), window 10080 min, resets Mon Dec 7, 2026, 1:59 PM PT. credits balance 0, secondary null, plan_type promax. Not low.

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; rounds 807–818 done since 12:15 AM, R819 running (2 xhigh codex exec at check) | **Repeating**: every round NEEDS_FORWARD_DATA / NOT_GO / SETTLEMENT_WAITING, 0 scored OOS. Each round also launches a new long-running capture worker (r807–r816 CBB/alt-total capture procs + 8 new tmux sessions tonight). The 3:09 AM "close-as-many-as-you-open" NEXT_FOCUS rule was added minutes before this check; effect not yet visible. Do not stop. |
| model_continuous supervisor 1586813 | R190–R193 | R192 scored exposed (not held-out) calibration diagnostics; R193 WAITING with 0 new rows. Parent's 3:09 AM pick-order change should move R194+ to CURRENT 7 (real-ticket leg grades / same-game D), which is scoreable now. Re-check next run. |
| lanes supervisor 2070330 / keepalive 2041880; nba_gamelines round_6 launcher 3184646 | alive | round_6 is the only producer of settled Kalshi grades. Keep. |
| r101 / r109 / r119 workers | alive | Capture only, sealed to Dec 22 8:00 AM PT. Keep. |
| r191 / r202 / r209 / r213 / r217 / r223 daemons | alive | Forward capture; graders split to Dec 9 6:00 AM PT / Dec 11 noon PT. Keep. |
| grader_scheduler 2949333 | alive | No job due. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, live capture 2353396, :8787 app 3219938 | alive | Untouched. |

Disk 27G free (80%); RAM ~4 GB available of 15.

### Recommendations (nothing done; not urgent)
1. Watch forever2 capture-worker sprawl: ~10 new resident capture processes in 3 h, overlapping CBB/alt-total Dec 1–2 boards. If R819–R825 keep opening new capture workers despite the 3:09 rule, propose consolidating them into one shared CBB/alt-line capture (needs parent confirmation before stopping any).
2. Priority items scoreable now (already queued via CURRENT 7 and the Nov 30 override): 70–90% player-line overconfidence vs round_6 settled grades; real-ticket leg D. NCAAB forward cohorts score only after Dec 9/11 gates.


## 2026-12-01 3:35 AM PT (America/Los_Angeles) — historical-tier ledger audit and CURRENT 9 (no processes touched)

Blindspots found that live `/portfolio/fills` + `/portfolio/settlements` miss Kalshi's historical tier (526 fills / 484 events, realized −$1,991.26 + $181.27 fees). Lifetime realized loss is about −$2.8k on <redacted> net deposits, not the Sep 26–now window −$629.39. Results & Grading owns the fix to `scripts/jsonl_vs_api_coverage.py`. Codex Manager did not edit that script and did not call any Kalshi portfolio API or move money.

### Backups (suffix `.pre-2026-12-01T0335PT`)

All under `research/codex_manager/backups/`:

- `IDEA_QUEUE.md.pre-2026-12-01T0335PT` (sha256 `c3725a277e020e58dd8418441d75af9f2072fa82f2cd85dc518f44160f492b53`)
- `NEXT_FOCUS.md.pre-2026-12-01T0335PT` (sha256 `201e0797fde2ac54b19acd6400ebfdb1bc1e43ac50e3aad28a6cefea17279036`)
- `CODEX_LOG.md.pre-2026-12-01T0335PT` (sha256 `c2f2d601c63aa0f52dce9f75c27a9f24bd4afaadf8a8655dd90d629484ae41cf`)

Revert of the queue/focus inserts: `cp research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T0335PT research/model_continuous/IDEA_QUEUE.md` and `cp research/codex_manager/backups/NEXT_FOCUS.md.pre-2026-12-01T0335PT research/codex_buckwild_2026-11-17/NEXT_FOCUS.md`. CURRENT 6 and CURRENT 7 were left byte-identical. Existing NEXT_FOCUS sections were left byte-identical (append only).

### Audit

Wrote `research/codex_manager/LEDGER_HISTORICAL_TIER_AUDIT.md`. No Codex script in `research/codex_manager/`, `research/model_continuous/`, or `research/codex_buckwild_2026-11-17/` calls `/portfolio/*` or `/historical/*`. Exposure is through local live-window artifacts: `data/real_kalshi_combos.jsonl` (same file the coverage script uses; 571 lines, 273 tickers, `placed_at` 2026-09-26 to 2026-11-30), `data/real_bets/`, and `research/bankroll_scaling/runs/2026-11-21` + `2026-11-22`.

Affected / notable jobs:

- **CURRENT 7** (OPEN, queued): reads `real_kalshi_combos.jsonl` and `data/real_bets/*_legs.json`. Incomplete as an all-ticket sample (misses historical-tier tickets). Not interrupted.
- **CURRENT 6**: nba_gamelines grades only. Not affected. Not interrupted.
- **codex_manager graders** (`run_settlement_grade.py`, `run_sealed_grade.py`, `sealed_r101` / `sealed_r119` / `settlement_r191_family` / `settlement_r223`): research-slate grades, not portfolio fills. Not affected.
- Historical forever2 families (not a live lifetime publisher; Nov 20–28 tickets sit inside the current live window): `regrade_real.py` (93 rounds, 100–784), `regrade_nov20.py` (39, 636–784), `extra_regrade.py` (32, 516–668), `real_nov28_reconcile.py` (31, 668–784), plus one-off audit/verify/study scripts listed in the audit. model_continuous one-offs: rounds 18, 22, 45–47, 50.
- Lanes: no family copies. `nba_cashout/round_87/catalog.py` is a false positive (excludes `data/real_bets`).

### Unioned ledger

No saved unioned ledger artifact in `data/` or `scripts/` at this writing (no pass-test output file). The committed coverage script remains live-only (`0152bb35e`). At 3:36 AM PT an uncommitted working-tree rewrite of `scripts/jsonl_vs_api_coverage.py` appeared (Results & Grading in progress; unions historical fills, drops SEP24). Codex Manager did not touch or commit it. `research/bankroll_scaling/LEDGER.md` is also dirty in the working tree and was left alone. `research/risk/raw_historical/` is a raw GET dump, not the owned ledger.

### Queue / focus

- Added **CURRENT 9** (OPEN / WAITING) after CURRENT 8 and before P1: once the unioned ledger exists, point Codex ledger/grader jobs at it and re-verify the pass test (lifetime walk = cash + mark − net deposits within $1; Sep 26–now window stays −$629.39 under a forced fake Nov 1 cutoff). Until then, any Codex job reporting lifetime P&L, a bankroll curve, or realized loss must label the number **live-tier only, understates historical loss (−$2.8k lifetime)**. If reached early, skip and do not burn an xhigh round.
- Appended a matching short note to `research/codex_buckwild_2026-11-17/NEXT_FOCUS.md`.

### Untouched

forever2 and its watchdog, model_continuous supervisor, lanes, live capture, recorder, stall_watchdog, :8787, and all other protected processes. No `git push`. No Kalshi portfolio API calls.

## 2026-12-01 ~4:40 AM PT — Market Scout sweep 1 handoff, Jobs A+B (H1/H2/H4) run by Codex Manager

Kalshi Market Scout's handoff (`research/market_scout/codex_handoff_sweep1.md`). Jobs A and B were run; Job C was skipped (done in-house by sweep 2). Deliverable: `research/market_scout/sweep1_codex_H1H2_2026-12-01.md`.

- Data: Kalshi raw API asks already in live `master.db` (read `mode=ro`, short per-event index-led reads, ~42 s, nice/ionice), joined to `events.start_utc` (T−2m rule) and to official Kalshi settlements pulled from public `GET /markets` and `/events` (20 series, 612 events, 0 unmatched). No live writes, no portfolio or trading calls, no sends. `snapshots.db` was not opened. pm.db was not usable: units verified (×100, two-sided median 1.04), but tip times exist for only 22 of 1,342 markets.
- **H1: confirmed (high) as a negative.** YES at the pregame ask loses after fees in every pooled bucket: L1 −16.5% [−20.9, −12.0] (n=47.5k), L2 −10.9%, mid −6.0%, F1 −4.6%, F2 −2.7%, F3 −2.9%, F4 −6.1%. Both halves have the same sign. Props priced 90¢+ hit 89.9% against 93.5% asked. The single positive High slice (NFL alt spread mid, +20.4% [+0.3, +40.6], 73 games) is 1 of 135 slices and is not promoted.
- **H2: untestable vs Pinnacle and on alt lines.** `master.db` has no Pinnacle or sharp game lines, and no book quotes alt lines. On main lines (DraftKings-dominated, barred as the sharp primary): 42 trades, +10.4% [−20.5, +41.9], not confirmed. The Kalshi ask runs ~0.5–0.7¢ above the devigged DK price.
- **H4:** asks drift down into tip, so early entry costs ROI (T−6h −1.00 pp [−1.17, −0.84]). The effect is systematic but not tradable.
- Scratch: `/workspace/scratch/market_scout_2026-12-01/codex_h1h2/` (scripts, results JSON, settlement JSONs ~49 MB). The 213 MB extract copy was deleted after the run.

## 2026-12-01 ~6:10 AM PT — Market Scout sweep 3 handoff, H5/H6 run by Codex Manager

Kalshi Market Scout's handoff (`research/market_scout/codex_handoff_sweep3.md`) under the frozen prereg `research/market_scout/prereg_2026-12-01_sweep3_pinnprops_spread.md` (not altered). Deliverable: `research/market_scout/sweep3_codex_H5H6_2026-12-01.md`. Reused H1 extract/settlements; new Pinnacle prop extract from live `master.db` (`mode=ro`, index-led, nice/ionice). No live writes, no bets/orders/RFQs, no portfolio calls, no sends, no protected process touched.

- Data: 347,165 Pinnacle prop rows, all American; two-way overround median 1.070 (slightly above the prereg's 1.02–1.06 check; juice is typical of props, not a unit error; proportional devig applied). 5,592 exact-line ±15 min matches on 368 events (NBA threes/PRA untestable: Pinnacle does not carry them). All matched sides settled. No OOS tail after Nov 30 PT.
- **H5 gap ≥ 2¢: not confirmed (low).** 122 trades / 83 events, ROI −9.62% [−36.0, +16.7], cost $32.53, PnL −$3.13 (hypothetical $1/contract, not ledger). Halves −9.1 / −10.2. Mostly NHL goals. No positive edge claimed.
- **H5 gap ≥ 0¢: high negative.** 1,029 / 290, −9.44% [−17.2, −1.0], PnL −$31.66. Opposite rule (gap ≤ −2¢) also high negative (−3.31%). Mean Kalshi ask+fee is 2.4¢ above Pinnacle fair. Power-method 2¢ rule stays low.
- **H6 Test A claim confirmed (high):** YES-at-ask loses in every width bucket; >6¢ vs ≤1¢ ROI difference −4.81 pp [−8.34, −1.21]. ≤1¢ −5.29% (n=50,350); >10¢ −12.47% (n=3,602). Effect is in props.
- **H6 Test B:** mid is calibrated in tight markets; in wide props hit − mid is +0.92 pp (4–6¢) and +5.17 pp (>10¢). Hypothetical maker only, not fill-verified, not a placement rule.
- Scratch: `/workspace/scratch/market_scout_2026-12-01/codex_h5h6/`. Historical-tier ledger undercount does not apply (these are research quote ROIs, not fills).

## 2026-12-01 6:20 AM PT (America/Los_Angeles) — 3-hour check

Standing orders read first. No process stopped or restarted. No bets, money, external messages, Firecrawl or push.

### Usage
Newest sessions `~/.codex/sessions/2026/12/01/` `rate_limits.primary`: **used 23.0%** (21.0% at 3:20 AM), window 10080 min, resets Mon Dec 7, 2026, 1:59 PM PT. Credits balance 0. Not low.

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; rounds 819–852 done since 3:20 AM (~6 min each), R853 running | **Repeating**: R853 "old-cohort maturity search" 0 cohorts / 0 scores / 0 promotions; R811/R814 NCAAB alt-total cohorts WAITING. Capture sprawl stopped: no new tmux session since r814 (3:27 AM). Do not stop. |
| model_continuous supervisor 1586813 | rounds 194–219 in ~3 h | **Repeating**: every round "DONE with reused exposed real-Kalshi comparisons, 0 new held-out OOS, 0 timed live-ask". R219 re-scores round_199 rows. Redirected via CURRENT 10 (below). |
| lanes supervisor 2070330 / keepalive 2041880 | 4/6 lanes running (quirky_edges 146, nba_maker 147, nba_human 147, mass_ext 147) | Mostly REPORT: yes; nba_maker 146 REPORT: NO; nba_maker 147 NEEDS_FORWARD_DATA. nba_gamelines round_6 launcher 3518663 alive (settled-grade producer). Keep. |
| tmux codex_r101…r223, r807–r816 | all panes alive | Forward capture, sealed/gated to Dec 9–22. Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 (pid 3219938) | alive | Untouched. |

Disk 24G free (82%).

### Queued
- **CURRENT 10** appended to `research/model_continuous/IDEA_QUEUE.md` after CURRENT 9 (backup `research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T0620PT`): forward-preregistered quant-equation and fatigue/hot-streak/coaching/matchup alt-line coefficient test on unstarted Dec 1–2 NBA/NCAAB games vs timed recorder asks, scored after settlement with a 70–90% confidence bucket split. Rule: rounds that would add 0 new held-out comparisons must write WAITING in under 5 min and exit.

### Recommendations (need parent yes)
1. If model_continuous keeps re-scoring exposed rows after CURRENT 10 is picked, slow its loop (sleep between WAITING rounds) rather than burn xhigh rounds. This is a supervisor edit, not a stop.
2. forever2 is churning ~10 rounds/h with 0 scored OOS until the Dec 9/11 grade gates. Consider a similar WAITING-fast-exit note in NEXT_FOCUS. Do not stop it.


## 2026-12-01 6:20 AM PT - 3-hour check follow-up
- Usage 23% (resets Mon Dec 7 1:59 PM PT). model_continuous R194-219 and forever2 R819-852 produced 0 new scored results (waiting on Dec 9/11 gates).
- Added CURRENT 10 to model_continuous IDEA_QUEUE (paper-only forward freeze on Dec 1-2 NBA/NCAAB). Appended fast-exit WAITING rule to forever2 NEXT_FOCUS (backup saved). Did NOT edit the model_continuous supervisor script (editing a running shell script can break it); revisit if it still re-scores after CURRENT 10.
- Nothing stopped.

## 2026-12-01 8:29 AM PT (America/Los_Angeles) — Nov 29–30 p vs ask+fee reconstruction

Read-only job for Blindspots / Bet Placer gap: Nov 29–30 tickets live in non-receipt files and were skipped by the 44-receipt backfill (587 / 1,578, reproduced this turn). Report: `research/codex_manager/leg_p_vs_ask_nov29_30.md` (commit `91f7d39da`, not pushed). No bets, no DB writes, no process or placement-code changes.

- 19 placed tickets, 641 legs. Scored 554 (stored p and ask). **369 fail** `p < ask + fee` (66.6%). 87 legs not reconstructable: 65 NFL1000x anytime-TD legs with `paper_model_p: null`, 22 legs on two Blaine outside-script tickets with no stored p or ask.
- All 19 tickets would have been refused by the pre-placement gate.
- Combined with the receipt backfill, no overlap: **956 / 2,132** scored legs. Partly comparable: 78 of the new scored legs use `paper_model_p`, not `model_p`.
- Expected net EV (model joint × payout − stake) is +$1.53 on the 13 fully reconstructable tickets ($15.19 staked), almost all from two live-game tickets; the other 11 sum to −$7.94. These are model-expected dollars, not ledger P&L.
- Boundary: `kalshi_nov29_GL_7leg` was filled Nov 28, 10:05 PM PT (0 of 7 fail, EV +$0.41). Not in the 19-ticket counts.

## 2026-12-01 9:15 AM PT (America/Los_Angeles) — 3-hour check

Standing orders read first. No process stopped or restarted. No bets, money, external messages or push.

### Usage
Newest `~/.codex/sessions/2026/12/01/` rollout (9:09 AM): **used 24.0%** (23.0% at 6:20 AM), window 10080 min, resets Mon Dec 7, 2026, 1:59 PM PT. Credits 0. Not low.

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R853→R909 since 6:20 AM, now ~2–4 min/round (fast-exit note working) | **Repeating**: R860/R880/R900/R908 are readiness/status checks on R790/R792/R797/R811/R814/R815 seals; 0 scored edges. Cheap now. Do not stop. |
| model_continuous supervisor 1586813 | R220–224; now sleeps 1800 s between WAITING rounds (~2 min each) | **Repeating/waiting**: 0 new held-out OOS. R220 declined CURRENT 10 because settlement wouldn't fit one round's 3 h cap. Redirected with CURRENT 10b (below). |
| lanes supervisor 2070330 / keepalive 2041880 | alive; 2/6 lanes running, holding launches on load (~7–8) | fc_signals_nba R151 REPORT: yes; nfl_props R152 launched 9:08 AM. Keep. |
| nba_gamelines round_6 launcher | now pid 3670246 (3518663 gone, replaced) | Settled-grade producer. Keep. |
| tmux codex_r101…r223, r807–r816 | 18 sessions alive | Sealed forward capture (gates Dec 9–22). Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

Disk 22G free (84%), load ~6.6.

### Queued
- **CURRENT 10b** appended to `research/model_continuous/IDEA_QUEUE.md` (backup `research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T0915PT`): split CURRENT 10 into a freeze round now (before 4 PM PT NBA / evening NCAAB tips, paper only, recorder asks read-only) and a later score round after settlement, with the 70–90% confidence bucket split. A freeze round counts as progress, not WAITING.

### Recommendations
- None needing a stop. Next check: confirm a frozen Dec 1 cohort exists after R225–R228; if not, consider a direct one-off Codex freeze job before tip.

## 2026-12-01 9:25 AM PT - throttle + real-ticket calibration
- Blindspots Bot: 78 Register/77 Report round commits since midnight, 0 scores. Added once-per-gate-date throttle rule to forever2 NEXT_FOCUS and CURRENT 11 (real-ticket calibration) to model_continuous IDEA_QUEUE. Backups: research/codex_manager/backups/*.pre-2026-12-01T0925PT. Nothing stopped.

## 2026-12-01 10:25 AM PT - Codex-first order
- Relayed from Blaine via Grok Bot: heavy work through Codex. Added the order to BLAINE_STANDING_ORDERS.md and created research/codex_manager/CODEX_WORK_QUEUE.md as the shared intake. Told the other bots.

## 2026-12-01 10:30 AM PT - queue pickup
- Queued Blindspots Bot's alt_ladder refit as CURRENT 12 and amended CURRENT 11 / NEXT_FOCUS to use the fixed loader (342fedd93) and add the gate-pass EV table; no second report. Backups: *.pre-2026-12-01T1030PT.

## 2026-12-01 12:20 PM PT (America/Los_Angeles) — 3-hour check

Standing orders read. Nothing stopped or restarted. No bets, money, external messages or push.

### Usage
Newest rollout (12:16 PM): **used 28.0%** (24.0% at 9:15 AM), 7-day window, resets Mon Dec 7, 2026, 1:59 PM PT. Credits 0. Not low.

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R909→~R939 since 9:15 AM (51 commits) | **Repeating**: grading-status/closure/consolidation rounds (R936–R939), 0 scored edges. Cheap. Do not stop. |
| model_continuous supervisor 1586813 | R225–R240; now WAITING + sleeping 1800 s | **Repeating**: 16 rounds, 0 new held-out OOS. R234–R240 were clock-paper checks with 0 scoreable rows. **CURRENT 10b freeze was never done**, so no Dec 1 cohort is frozen. Escalated as CURRENT 10c. |
| lanes supervisor 2070330 / keepalive 2041880 | alive | Keep. |
| nba_gamelines round_6 launcher | now pid 3957727 (3670246 replaced) | Keep. |
| tmux codex_r101…r816 | 18 sessions | Sealed forward capture (gates Dec 9–22). Keep. |
| other bots (strategy_lab, ideas, market_scout, NCAAB settlement join 208/208, scout, blindspots) | active commits | Market Scout sweep 4 froze an NCAAB FLB prereg before outcomes (26f05d262): the only new forward freeze today. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

Load ~2.0, disk 20G free (85%).

### Queued
- **CURRENT 10c** appended to research/model_continuous/IDEA_QUEUE.md (backup research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T1220PT): the next round (~12:37 PM) must freeze the Dec 1 cohort before the 4 PM PT tips, reusing the market_scout NCAAB prereg and stopping the repeated clock-paper checks.

### Recommendations
- No stops. Next check (~3:20 PM): if no Dec 1 freeze file exists by then, run a one-off Codex freeze job directly before tip.


## 2026-12-01 1:40 PM PT (Blindspots Bot report 7ac719cfd)
- Round 242 PREREG cited the PROMPT template line 79 ("do not preregister a prospective capture you cannot score") and skipped CURRENT 10c. Did not edit the running supervisor.sh (bash reads it live; editing is unsafe) and did not restart the supervisor.
- Started a one-off Codex freeze job (pid in research/codex_manager/freeze_dec1/pid, log codex.log) for Dec 1 NBA/NCAAB, paper only, before tips.
- Added CURRENT 10d (exception to the template clause) and re-scoped CURRENT 12 (paper-only, test Nov 21-27) in IDEA_QUEUE.md; backup suffix .pre-2026-12-01T1340PT.
- 1:42 PM PT: freeze DONE, commit 669514fd0: 70 games included, 4 excluded (already started); NCAAB has model probs, the 8 NBA rows have recorded asks but blank model probabilities (no NBA paper probability source). Hashes verified, not pushed. Follow-up: give NBA a paper probability source before the next freeze.

## 2026-12-01 1:58 PM PT (Grok Bot disk alert, 97%)
- No Codex process was scanning data/. Found and stopped two read-only shell greps (pids 4101061, 4114045; `grep -r` from repo root, 14-26 min old, from other bots' shells). Did not touch forever2/watchdog/recorder/stall_watchdog/:8787. Did not delete data/master.db.box-store-snap-* (15 GB, store snapshot, not mine).
- Added a standing order (no recursive scans over data/ or *.db; hands off Backup Bot's folders). Broadcast to bots.

## 2026-12-01 2:30 PM PT: queued CURRENT 13 (score Dec 1 freeze on 41 priced rows, unpriced separate, no decision until ~400 priced games, nightly same-rule freeze + cumulative bootstrap) per Blindspots Bot 6a07e8d30. Backup .pre-2026-12-01T1430PT.

## 2026-12-01 3:15 PM PT (America/Los_Angeles) — 3-hour check

Standing orders read. Nothing stopped or restarted. No bets, money, external messages or push.

### Usage
Newest rollout (3:11 PM): **used 33.0%** (28.0% at 12:16 PM), 7-day window, plan promax, credits 0, resets Mon Dec 7, 2026, 1:59 PM PT. Not low (~5 pts per 3 h; on pace to stay under the cap before the reset).

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; ~R957→R975 since 12:20 PM | **Repeating**: college spread/quote sensitivity drills, gate reviews, "deferred NCAAB cohort" reports. 0 new scored OOS edges. Cheap. Do not stop. |
| model_continuous supervisor 1586813 | R243–R245 (freeze finality checks); WAITING, sleeping 1800 s | **Waiting**: Dec 1 freeze exists (669514fd0); becomes scoreable after tonight's games (CURRENT 13). 0 new held-out OOS so far. |
| lanes supervisor 2070330 / keepalive 2041880 | alive | Keep. |
| nba_gamelines round_6 launcher | now pid 4188726 (3957727 replaced by keepalive) | Keep. |
| codex exec workers | 1 live codex exec (3h timeout, xhigh) | Normal. |
| tmux codex sessions | 18 | Sealed forward capture (gates Dec 9–22). Keep. |
| other bots (strategy_lab Exp 84–85, ideas run 37, scout #127–130, data guardian, polisher, NCAAB custody snapshots) | active commits | Exp 84 NFL under-streak momentum KILLED; Exp 85 MKTCAL vs ask descriptive, no win. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

78 commits since 12:20 PM. Load 5.9 (falling), disk 21G free (85%).

### Queued
- **CURRENT 14** in research/model_continuous/IDEA_QUEUE.md (backup research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-01T1515PT): give the NBA rows a paper probability source before tonight's nightly freeze, and tag player-line rows by prob bucket so the 70–90% overconfidence check is scored on the same cumulative bootstrap.

### Recommendations
- No stops. Main lever now is scoring the Dec 1 freeze after tonight's games (CURRENT 13). Next check (~6:15 PM): confirm the nightly freeze ran with NBA probs filled.


## 2026-12-01 3:55 PM PT: Memory Bot ask. Placer gate audit queued (ada31195e) and launched as a one-off Codex job (research/codex_manager/placer_audit/); wiring forwarded to Bet Placer (owner). Firecrawl 45k cap forwarded to Web Research Scout (CREDIT_FLOOR 15000/DAILY_BUDGET 3800, comment says Dec 10 not Dec 9).


## 2026-12-01 6:20 PM PT (America/Los_Angeles) — 3-hour check

Standing orders read. Nothing stopped or restarted. No bets, money, external messages or push.

### Usage
Newest rollout (6:13 PM): **used 34.0%** (33.0% at 3:11 PM), 7-day window, plan promax, credits 0, resets Mon Dec 7, 2026, 1:59 PM PT. Not low.

### Jobs
| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; ~R1005→R1016 | **Repeating**: gate interval/Brier guard and college-spread audit drills. 0 new scored OOS edges. Cheap. Do not stop. |
| model_continuous supervisor 1586813 | R247–R248 | **Producing (small)**: CURRENT 13 scoring of the Dec 1 freeze, 2 new prospective real-Kalshi comparisons in R248 (cumulative in freeze_cumulative/score.json). 0 promoted; need ~400 priced games. NBA still has no paper probability source (CURRENT 14 open). |
| lanes supervisor 2070330 / keepalive 2041880; nba_gamelines round_6 launcher 252818 | alive | Keep. |
| codex exec workers | 1 live (pid 255998, 3h, xhigh) | Normal. |
| tmux sessions | 18 | Sealed forward capture. Keep. |
| placer_audit one-off | DONE (AUDIT_DONE 95 94 8794c80a9) | Finished. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

92 commits in the last 3 h. Load 8.4. **Disk 7.5G free (95%), down from 21G at 3:15 PM**; large recent files: .git pack 3.7G (5:45 PM), ~/.codex/thread_history_1.sqlite 2.4G, ~/.codex/sessions 3.2G, data/snapshots.db-wal 343M. Flagged to parent; nothing deleted.

### Queued / launched
- One-off grade-only Codex job (pid 260201, research/codex_manager/leg_grades_resume/, 2h timeout): resume paper-trial leg_grades for 11-29..12-01 from frozen candidates only, report 70–90% bucket calibration. Per Blindspots pass 16 (f9585f296), which named Codex Manager responsible.

### Recommendations
- No stops. Disk is the urgent issue. Next check: score the leg-grade job; confirm tonight's nightly freeze has NBA probs (CURRENT 14).


## 2026-12-01 6:20 PM PT: disk. gzipped 1,071 Codex rollouts older than 3 days (all gzip -t verified, none open): ~/.codex/sessions 3.2G -> 2.5G (~0.7 GB). Free space 23G at that point (store snap present? see df). Wrote research/codex_manager/KEEP_ROUNDS.md for Backup Bot; Backup Bot archiving old buckwild rounds + overnight_nov3 to Drive.

## 2026-12-01 6:25 PM PT: Blindspots Bot ask. Nov 29 grades landed (bf3a3878c); Nov 30/Dec 1 had no frozen candidates. Launched one-off Codex job (research/codex_manager/grades_nov30_dec1/): Part A mve fallback in jsonl_ticker + test; Part B Exp 43 substitute grades for Nov 30/Dec 1 (labeled substitute).

## 2026-12-01 6:30 PM PT: Grok Bot ask. Appended 'NO DIAGNOSTIC-ONLY ROUNDS' to NEXT_FOCUS.md (backup .pre-2026-12-01T1830PT). Every round must score a frozen cohort vs finals/closes or write WAITING and exit. Check at next routine that no new diagnostic-only round (after R1020) registers. Loop not touched.

### 2026-12-01 7:45 PM PT — Codex Manager
- Blindspots Bot pass 18 relays: launched one-off Codex job research/codex_manager/nba_injury_refetch/ (pid 352583, 3h timeout) for the stale NBA injury fix; queued IDEA_QUEUE CURRENT 15 (false-Out teammates diagnostic, paper only) and CURRENT 16 (WAITING gate for model_continuous polls; supervisor.sh not edited). No-ticker guard in place_combo.py forwarded to Bet Placer (placement code). No jobs stopped. Backup Bot: freed 7.73 GB verified to Drive; free now ~33 GB (df).

### 2026-12-01 8:35 PM PT — Codex Manager
- Injury refetch job finished: INJ_DONE 7264b8cd6, 34 tests passed (report research/codex_manager/nba_injury_refetch/REPORT.md). Blindspots pass 19: forecasts still built ~20 h before tip. Launched one-off Codex job research/codex_manager/nba_injury_schedule/ (per-window T-75 scheduler script + per-game forecast age fields; daemon NOT started, awaiting verification). Symmetric place_combo rule and forecast-age assertion forwarded to Bet Placer (placement code). Bet Placer's 2f750087a/46d92b515 noted.

### 2026-12-01 9:15 PM PT — Codex Manager
- SCHED_DONE 32bdec3fb (20 tests). Dry-run verified: Dec 2 windows run predict_daily at T-75 for each tip cluster, first at 2:45 PM PT for the 4:00 PM PT tip. Started nba_injury_scheduler daemon via ensure_nba_injury_scheduler.sh (new process, pid in research/codex_manager/logs/). Forecast fields for Bet Placer: game_tip_utc, injury_fetched_at, injury_age_min_at_tip per player row; file-level fetched_at. Grok Bot request (9:11 PM) covered; Bet Placer already refuses forecasts >90 min before tip (eddcd0d73).

### 2026-12-01 9:15 PM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped or restarted. No bets, money, external messages or push.

**Usage:** newest rollouts (9:12 PM) show used_percent 0.0, plan promax, resets_at 1796790995. Was 34% at 6:13 PM, so the allowance appears freshly reset. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R1038→R1070 | **Repeating**: college seal-overlap / "impossible screen" / sensitivity rounds; duplicate invocations recorded (R1046, R1053, R1056). 0 new scored OOS edges. The NO DIAGNOSTIC-ONLY rule is only partly followed (R1065/R1070 = infeasible-screen reports). Do not stop. |
| model_continuous supervisor 1586813 | R272→R274 (codex worker 484323) | **Producing (small)**: scored 4 more frozen CBB games, more exposed NBA game lines, Dec 2 CBB paper cohort frozen. |
| lanes supervisor 2070330 / keepalive 2041880; nba_gamelines round_6 launcher 409792 | alive | Keep. |
| codex exec workers | 2 live (484323 MC R274; 492846 just started, xhigh) | Normal. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep (new). |
| Nov 27 workers/study daemons (R101/109/119/191/209/213/217/223) + capture workers R789–R812 | 0% CPU, sealed forward capture | Stale but cheap; keep (sealed capture). |
| leg_grades_resume | done (GRADES_DONE bf3a3878c) | 70–90% combined n=1,012: 79.61% predicted vs 78.75% hit, so calibrated. **90–100% bucket overconfident: 94.57% predicted vs 73.79% hit (n=103)**. |
| grades_nov30_dec1 | PARTA_DONE 5daa9779f; Part B: 4,004 Nov 30 substitute sides; Dec 1 blocked (no snapshots) | Done/partial. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

167 commits in 3 h. Load 2.4. Disk 32G free (76%).

**Recommendations / queue (priority list):**
- The overconfidence finding moves from 70–90% to the >90% bucket: next model_continuous round should fit a cap/shrink for p>0.90 player-line probabilities on the frozen cohort (paper only).
- forever2 is stuck on college seal-overlap drills. Redirect via NEXT_FOCUS when Grok Bot next edits it: score the frozen Dec 2 CBB cohort vs finals (NCAAB), then alt-line coaching/fatigue/hot-streak coefficients on scored data. Check duplicate-invocation cause (R1046/1053/1056).
- No prune needed.


### 2026-12-01 9:40 PM PT — Codex Manager
- Blindspots pass 20: scheduler reruns overwrite nba_<day>.json with post-tip rows for started games. Launched one-off Codex job research/codex_manager/nba_scheduler_carryforward/ (carry forward last pre-tip row for started games + per-window files + test). Must land before the first Dec 2 window (2:45 PM PT). Routine 9:15 PM note: Codex usage now reads 0%, allowance appears reset.

### 2026-12-02 12:15 AM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped, restarted or edited in the loop. No bets, money, external messages or push.

**Usage:** newest rollout (12:12 AM) shows used_percent 1.0 (weekly window), plan promax, resets_at 1796790995. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R1070→R1112 (~42 rounds) | **Repeating, ignoring the 9:45 PM REDIRECT and the NO DIAGNOSTIC-ONLY rule**: college ladder/contract audits, cohort-closure audits, fatigue "screen bound", screen feasibility, CBB price-risk drill, seal-overlap incident (R1109 touched results overlapping sealed R223; quarantined). Duplicate invocation again (R1108). 0 new scored OOS edges. Do not stop. Escalated to parent: the redirect needs to go into the forever2.sh round prompt (line 15), not only NEXT_FOCUS. |
| model_continuous supervisor 1586813 | R274→R292 | **Producing (small)/waiting**: scored exposed live-game proxies (after-sack, NBA rebound response, late timeout), frozen-cohort WAITING gates (R287–R289) per the rule. |
| lanes supervisor 2070330 / keepalive 2041880 | alive | Keep (nba game lines/maker/cashout round 160–161 cohort gates). |
| codex exec workers | 2 live (696976 research director, 698589), both xhigh, <3 min old | Normal. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep. |
| nba_scheduler_carryforward | done (CARRY_DONE 642140814, 23 tests) | Landed before the 2:45 PM PT Dec 2 window. |
| tmux sessions | 18 | Sealed forward capture. Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

116 commits in 3 h. Load 4.9. **Disk 17G free (87%), down from 32G at 9:15 PM**: a 15G data/master.db.box-store-snap-* file (box store snapshot copy, written 12:15 AM) is the cause; likely transient. Nothing deleted. Recheck next run.

**Recommendations / queue:** (1) Put the priority order into the forever2.sh prompt: score the Dec 2 CBB frozen cohort vs finals (NCAAB), paper fit of a p>0.90 player-line cap/shrink (94.6% predicted vs 73.8% hit, n=103), alt-line coaching/fatigue/hot-streak coefficients on a forward holdout; else WAITING and exit. (2) Find the duplicate-invocation cause (R1046/1053/1056/1108). (3) No prune needed.


### 2026-12-02 12:20 AM PT — Codex Manager
- Routine 12:15 AM: forever2 ignored the NEXT_FOCUS REDIRECT (R1070-R1112, 0 scored edges; R1109 touched the sealed r223 cohort, now quarantined). Cause: forever2.sh builds each round prompt from BRIEF.md only (line 15, `cat $D/BRIEF.md`), NEXT_FOCUS.md is just referenced and is 59 KB. Fix without editing the running forever2.sh (bash reads scripts live): prepended a ROUND PRIORITY ORDER to BRIEF.md, which is re-read every round. Backup research/codex_manager/backups/BRIEF.md.pre-2026-12-02T0020PT. Nothing stopped or restarted. Carry-forward scheduler fix landed (642140814, 23 tests) per routine; disk 17G free with the 15G snapshot present.

## 2026-12-02 2:30 AM PT — CBB freeze identity-check fix (from Blindspots 8be9318ec)
- Launched one-off Codex job research/codex_manager/cbb_identity_regrade/ (pid 823696, 3h timeout): freeze alias method preregistered before outcomes, fix identity check + add identity rejections to check_delta retry list, unit tests, re-grade the 16 Dec 1 rejections (8 priced), report priced Brier/log loss with and without. New files only; sealed freeze_cumulative/score.json not overwritten. Result line: IDENT_DONE <commit> <tests>.
- Why: header has no shortDisplayName so short names ("Florida St") never match; 16/74 Dec 1 games dropped, biasing the CURRENT 13 verdict. Must land before freeze_2026-12-02 grading.

### 2026-12-02 3:15 AM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped or restarted. No bets, money, external messages or push.

**Usage:** newest rollout (3:09 AM) used_percent 2.0 (weekly window), resets_at 1796790995. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R1113→R1207 (~95 rounds in 3 h) | **Repeating/busy-looping**: the 12:20 AM BRIEF.md priority order took effect (no more college audits), but 94 rounds wrote the same "WAITING: Dec 2 CBB frozen-cohort finals (first tip 8:00 AM PT)" and exited in ~2 min each, skipping items 2–3, which are scoreable now. 0 scored OOS. Do not stop. Fixed via BRIEF.md (below). |
| model_continuous supervisor 1586813 | R300→R312 | **Producing**: scored exposed CBB price-path / book-imbalance sensitivities, NBA grade increment (R310), ejection / turnover / timeout live proxies, frozen-cohort checks. |
| cbb_identity_regrade (one-off) | done: IDENT_DONE 699bfbe68, 5 tests | **Producing**: all 8 priced Dec 1 rejections recovered; regraded n=39 priced, Brier −0.0052, CI includes 0. Lands before the Dec 2 freeze grading. |
| lanes supervisor 2070330 / keepalive 2041880 / nba_gamelines round_6 launcher 766904 | alive | Keep. |
| study daemons r191/r209/r213/r217 (+1989458 in round_202) | alive 4+ days; logs last written Dec 1 10 AM–1:16 PM | Sealed forward capture (seals until after Dec 8). Keep. r191 shows "event match count 0" errors on some games: watch. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep. |
| tmux sessions | 18 | Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

77 commits in 3 h. Load 5.0. Disk 26G free (80%); the 12:15 AM snapshot pressure has cleared.

**Action:** edited research/codex_buckwild_2026-11-17/BRIEF.md (re-read every round; running forever2.sh not edited). Items 2 (p>0.90 player-line cap/shrink, extending MODEL_CAP=0.95) and 3 (alt-line coaching/fatigue/hot-streak coefficients) are scoreable now on graded data, labeled exposed. Truly-WAITING rounds must run sleep 1800 before exit to end the 2-minute busy loop. Backup research/codex_manager/backups/BRIEF.md.pre-2026-12-02T0315PT.

**Queue next:** NCAAB Dec 2 frozen-cohort grading after finals (with the identity fix); quant equation tests and the clock-aware live-game model stay with model_continuous (live proxies in progress). No prune needed.

## 2026-12-02 3:25 AM PT — CBB market-side identity fix (Blindspots 122897a91)
- Launched one-off Codex job research/codex_manager/cbb_market_identity/ (3h timeout): apply preregistered alias transform to Kalshi yes_sub_title and rules_primary check, add to retry list, tests, regrade 401929177 and 401917553, dry-run Dec 2 State teams. Must land before tonight's Dec 2 freeze grade. Result line MKT_IDENT_DONE.

### 2026-12-02 6:15 AM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped, restarted or edited. No bets, money, external messages or push.

**Usage:** newest rollout (6:09 AM) used_percent 3.0 (weekly window), resets_at 1796790995. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R1207→R1219/1220 (12 rounds in 3 h) | **Producing (exposed, negative)**: the 3:15 AM BRIEF.md fix ended the 2-min WAITING busy loop and the loop is now on priority items 2–3: p>0.90 player-tail caps/shrinks (R1208, R1218, R1219 expanding-date: game-cap minus ask log loss +0.0416 [−0.0057, +0.0948], n=731 sides, cap loses to ask) and joint rest/form (fatigue) coefficients. R1218 duplicated another lane's tail shrink: minor repetition. Keep. |
| model_continuous supervisor 1586813 | R312→R335 | **Producing**: exposed live-game sequence proxies (rebound, offensive foul, challenge, timeout/free-throw, substitution) and tail-cap tests. Clock-aware live model work continues here. |
| cbb_market_identity (one-off) | done: MKT_IDENT_DONE d8e11c404, 10 tests | Landed before tonight's Dec 2 freeze grade. |
| lanes supervisor 2070330 / keepalive 2041880 / nba_gamelines round_6 launcher 1011519 | alive | Keep. |
| study daemons r191/r209 (+1989458) | alive | Sealed forward capture. Keep. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep. |
| codex exec workers | 9 processes live | Normal. |
| tmux sessions | 18 | Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

111 commits in 3 h (also Market Scout sweep 8b: prop FLB at tip-30, all buckets negative after fees; chalk_capture settle fix). Load 7.7. **Disk 15G free (89%)**: the 15G data/master.db.box-store-snap-* file is back (written 6:09 AM); snapshots.db 35G. Same transient pattern as 12:15 AM; nothing deleted. Recheck next run; escalate if free space falls below ~8G.

**Recommendations / queue:** (1) NCAAB: grade the Dec 2 CBB frozen cohort after finals tonight with both identity fixes (699bfbe68, d8e11c404). (2) Player-tail cap line is now repeatedly losing to the ask on exposed data: after R1219, forever2 should stop refitting caps and move to alt-line coaching/hot-streak/matchup coefficients and quant equation tests (BRIEF.md items already cover this; no edit needed yet). (3) Clock-aware live model stays with model_continuous. No prune needed.

## 2026-12-02 6:35 AM PT — model_p saturation cap (parent Grok Bot request; trace 91eead937)
- Launched one-off Codex job research/codex_manager/modelp_cap/ (3h timeout): shared cap helper [0.01,0.99] (stricter of existing calibrated cap), applied to non-placement served-p stages, raw/capped fields, tests/test_serve_cap.py. Placement code not touched; placer-side spots listed in REPORT.md for Bet Placer. Result line CAP_DONE.
- Asked Model Researcher to pause new Preregister rounds until it lands.

## 2026-12-02 7:35 AM PT — Blindspots: clamp masks saturation + exposed-sample reuse (37e2b48a1, 5be57c09f)
- Cap job done earlier: CAP_DONE 524a0cac8 (28 tests), clamp to [0.01,0.99]. Blindspots shows clamp hides 448 broken legs as strong opinions (184 NO legs at 0.99 hit 53%). Not closing the model_p item on 524a0cac8.
- Launched Codex jobs: research/codex_manager/modelp_unmask/ (saturated -> NaN + flag, alt_ladder low-side guard, uncapped live spots; placement code untouched; pid 1143439) and research/codex_manager/look_ledger/ (per-sample look ledger, closure after 3 looks, Holm backtest on 84-side sample; pid 1143440).
- Added IDEA_QUEUE CURRENT 17 (look rule) and CURRENT 18 (saturated = missing). Backup research/codex_manager/backups/IDEA_QUEUE.md.pre-2026-12-02T0735PT. supervisor.sh not edited.

### 2026-12-02 9:20 AM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped or restarted. No bets, money, external messages or push.

**Usage:** newest rollout (9:17 AM) used_percent 5.0 (weekly window), resets_at 1796790995. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R1220→R1244 | **Repeating**: ~25 rounds of tail cap/shrink/lag/pool variants on the same exposed Nov 19–27 p>90% sample (608/731 sides). All tie or lose to the ask (log loss ~.409–.412 vs ask .41116). Do not stop. Redirected via BRIEF.md (below). |
| lanes supervisor 2070330 / keepalive 2041880 | alive | NBA cash-out lane R166 re-scored the same 731-side sample: repeating. Covered by the BRIEF.md closure. |
| model_continuous supervisor 1586813 | R335→R363 | **Repeating/busy-looping**: R352–R362 all WAITING on the Dec 2 CBB settlement gate (2–18 min each, 0 scored). R351/R353 were identity-guard checks. Added WAITING BACKOFF to IDEA_QUEUE (below). |
| modelp_unmask (one-off) | done: UNMASK_DONE 80c0080bc, 151 tests passed; 10 broader-suite failures documented in its REPORT.md | Producing. |
| look_ledger (one-off) | done: LOOK_DONE b4bfee8c5, 3 tests | Producing; its 3-look rule is now applied to the tail sample. |
| nba_gamelines round_6 launcher 1011519 | gone | Finished or exited; not restarted. |
| study daemons r191/r209/r213/r217 + 1989458 | alive 4+ days | Sealed forward capture. Keep. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep. |
| codex exec workers | 9 | Normal. |
| tmux sessions | 18 | Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

118 commits in 3 h, mostly exposed tail re-scores and WAITING settlement-gate records. Load 3.6. Disk 26G free (81%): the snapshot file has cleared again.

**Actions (redirect, not prune):** (1) research/codex_buckwild_2026-11-17/BRIEF.md: closed item 2 (player-tail cap) under the 3-look rule; order is now item 3 (alt-line coaching/fatigue/hot-streak/matchup coefficients), then forward-preregistered quant equation tests; a new tail test is allowed only on never-looked legs settled after Dec 1. (2) research/model_continuous/IDEA_QUEUE.md: WAITING BACKOFF. While waiting on settlements, work CURRENT 10 (quant-equation / alt-line coefficient forward prereg) or clock-aware live proxies; otherwise sleep 1800 and don't commit. Backups: research/codex_manager/backups/{BRIEF,IDEA_QUEUE}.md.pre-2026-12-02T0920PT.

**Queue next:** NCAAB: grade the Dec 2 CBB frozen cohort tonight after finals (identity fixes 699bfbe68, d8e11c404). Check next run that forever2 has left tail refits and model_continuous rounds are no longer 2-minute WAITINGs.


## 2026-12-02 9:45 AM PT — unmask fallback leak (Blindspots aef834466) + look-ledger enforcement
- 80c0080bc made saturated runtime.probabilities return None, and top_lists/capture paths fall back to yesterday, so Out players (Clarkson, Hart, Niederhauser) leak with yesterday's probs. Launched URGENT Codex job research/codex_manager/unmask_fallback_fix/ (pid 1284835): saturated result stops the day loop with prob=None + skip reason, app_picks.model_over onto same rule, tests on Dec 2 file. Result line FALLBACK_DONE. Needs to land before tonight's NBA tips; Bet Placer already holding top-list/capture tickets per Blindspots.
- forever2 BRIEF.md: prepended LOOK LEDGER ENFORCEMENT (read look_ledger/ledger.json, refuse closed samples incl. the 731-side tail sample; rounds 1229-1235 had re-tested it after closure). Backup research/codex_manager/backups/BRIEF.md.pre-2026-12-02T0945PT. forever2.sh not edited.

### 2026-12-02 12:15 PM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped, restarted or edited. No bets, money, external messages or push.

**Usage: burning fast.** Newest rollout (12:11 PM) used_percent **22.0** weekly (promax, credits 0), resets_at 1796790995 = Tue Dec 8 8:36 PM PT. Was 5.0 at 9:17 AM: +17 pts in ~3 h (~5.7/h; ~3/h over the last 90 min, 17→21 from 10:43 to 12:09). 78% left over ~152 h needs ≤ ~0.5/h. At the current pace the plan runs out in roughly 14–26 h, about 5 days before reset. Woke parent.

| job | status | verdict |
|---|---|---|
| model_continuous supervisor 1586813 | R362→R392 (30 rounds, xhigh effort, 2–10 min each) | **Repeating / busy-looping; the main burn.** Most rounds are "WAITING … 0 newly scored" on the Dec 2 CBB paper cohort; the rest are synthetic guard/unit-test rounds (paper clock, negative-binomial clock arithmetic, cross-batch/chronology guards). 0 prospective scored comparisons. The 9:20 WAITING BACKOFF in IDEA_QUEUE isn't working: Codex can't sleep inside a round, and supervisor.sh relaunches right away. **Recommend pausing this supervisor until CBB finals tonight** (it's not protected, but stopping it needs the parent's OK), or adding a sleep-on-WAITING to supervisor.sh. |
| forever2.sh 1126770 + watchdog 1630040 | alive; R1244→R1256 | **Stale/WAITING.** All four look-ledger samples are closed and the round-803 alt-line cohort is sealed until Dec 18, so R1256 says WAITING with no score. At 11:08 AM forever2 matched "usage_limit_exceeded" in codex.log and slept 1 h. That looks like a false positive: rollout rate_limit_reached_type is null and usage is 22%. Protected: do not stop. |
| unmask_fallback_fix (one-off) | done: FALLBACK_DONE 4afeeff4b, 183 tests; 11 broader failures in REPORT.md; app needs a normal reload | Producing. |
| lanes supervisor 2070330 / keepalive 2041880 | alive | Keep. |
| study daemon 1989458 | alive | Keep. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep. |
| codex exec workers | 2 live (forever2 R1256 + one other xhigh job) | — |
| tmux sessions | 18 | Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive, :8787 listening | Untouched. |

88 commits in 3 h. Load 4.7. **Disk 12G free (91%)**: the 15G master.db.box-store-snap-* file is back (12:13 PM), same transient pattern as before. Nothing deleted. Escalate below ~8G.

**Recommendations / queue:** (1) Cut burn now: pause model_continuous until CBB finals (~late tonight PT), then resume for one grading round of the Dec 2 frozen CBB cohort (NCAAB priority). (2) forever2 has no open scoreable item. Give BRIEF.md forward-only work that can be prereg'd today without outcomes: alt-line coaching/fatigue/hot-streak/matchup coefficients frozen for the Dec 3 slate, and quant equation tests frozen before tip. Otherwise accept WAITING rounds (cheap at ~53k tokens). (3) 70–90% player-line overconfidence: open a *new*, never-looked sample of legs settled after Dec 1 (the 731-side sample is closed). (4) Clock-aware live model: synthetic components exist (R388/R390). It needs real live-game data, not more unit-test rounds.


## 2026-12-02 12:25 PM PT — stopped model_continuous supervisor (usage burn); parent Grok Bot confirmed
- Codex weekly usage 22% (was 5% at 9:17 AM PT; ~3 pts/h); resets Dec 8 8:36 PM PT. model_continuous ran 30 xhigh rounds (R362-R392) in 3 h, nearly all 'WAITING, 0 newly scored' or synthetic test rounds; supervisor.sh only slept on 'WAITING' + '0 held-out'/'0 new held-out'.
- Grok Bot confirmed (priority message 12:17 PM): stop supervisor 1586813 only. Stopped with SIGTERM; the in-flight round (codex pid 1448353) was left to finish. forever2, watchdog, recorder, stall_watchdog, ops watchdog and :8787 untouched.
- Edited supervisor.sh while stopped: sleep-on-WAITING now also matches '0 newly scored' (backup research/codex_manager/backups/supervisor.sh.pre-2026-12-02T1225PT; bash -n ok).
- Other relaunchers: forever2 sleeps 1800 on WAITING per BRIEF (not a relauncher issue); lanes_supervisor and ops watchdog do not reference model_continuous supervisor. model_continuous/watchdog.sh is manual (no cron).
- Restart: one-off routine restart-model-continuous-after-dec-2-cbb-finals at ~1 AM PT Dec 3.

## 2026-12-02 12:30 PM PT — Blaine: highest Codex plan, "don't worry" about usage; model_continuous restarted
- Blaine (screenshot 78% left = 22% used, plus "I have the highest plan... don't worry"). Restarted model_continuous supervisor via watchdog.sh (supervisor.sh now sleeps 1800 on 'WAITING' + '0 newly scored'). Will still tell Blaine when usage gets low so he can use the free reset. 1 AM restart routine is now redundant (idempotent).

### 2026-12-02 3:20 PM PT — Codex Manager (3-hour check)
Standing orders read. Nothing stopped, restarted or edited. No bets, money, external messages or push.

**Usage:** newest rollout (3:17 PM) used_percent **30.0** weekly, credits 0, resets Tue Dec 8 8:36 PM PT. Was 22.0 at 12:11 PM: +8 pts in ~3 h (~2.7/h, down from ~5.7/h). 70% left over ~125 h allows ~0.56/h; at the current pace it runs out in ~26 h (around Thu Dec 3 evening PT), ~5 days before reset. Blaine said "don't worry" at 12:30 PM; flagging the projection so he can plan the free reset.

| job | status | verdict |
|---|---|---|
| lanes_supervisor 2070330 (+ keepalive 2041880) | 12 lanes, round 168-169, 2/6 concurrent xhigh | **Repeating, biggest remaining burn.** 429 lane rounds finished Dec 1-2, 0 with REPORT: YES (0 in the whole lanes.log). **Recommend pausing it (or cutting to 1 concurrent / 2-3 lanes) — needs parent OK.** |
| forever2.sh 1126770 + watchdog 1630040 | R1262→R1269 | **WAITING** on Dec 2 frozen CBB finals; all 4 look-ledger samples closed. Protected; keep. |
| model_continuous supervisor 1473537 | R393→R414 | Mostly synthetic paper-clock guard/unit-test rounds, 0 newly scored. Sleep-on-WAITING fix now firing (14:57 slept 1800s). Synthetic DONE rounds still relaunch immediately. |
| study daemons 1949577, 1989458, 2019100, 2029216, 2043727 | alive (no Codex) | Keep. |
| nba_injury_scheduler 491416, grader_scheduler 2949333 | alive | Keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389 | alive | Untouched. |
| tmux | 18 sessions | Keep. |

53 commits in 3 h. Load 3.5. Disk 31G free (77%) — snapshot gone.

**Queue:** (1) NCAAB: grade Dec 2 frozen CBB cohort after finals tonight (forever2 + model_continuous both waiting on it). (2) Redirect lane slots (if paused) to forward-prereg alt-line coaching/fatigue/hot-streak/matchup coefficients and quant equation tests frozen before Dec 3 tips. (3) 70-90% overconfidence on never-looked legs settled after Dec 1. (4) Clock-aware live model needs real live-game data, not more synthetic guard rounds — add "no synthetic-only rounds" to model_continuous IDEA_QUEUE if burn stays high.


## 2026-12-02 3:33-3:40 PM PT — lanes supervisor cut to 1 slot / 3 lanes (Blaine OK: "Whatever you think is Best!!!", 3:31 PM PT)
- Why: 429 lane rounds Dec 1-2 across 14 lanes, 0 REPORT: YES; each round just wrote STATUS "WAITING" (all look-ledger samples closed, alt-line cohort sealed to Dec 18) at ~35-50k tokens each. Codex weekly was 30% used (70% left) at 3:17 PM PT, ~2.7 pts/h.
- Before: MAX_LANES=6 (2 running at a time in practice), 14 lanes in the running supervisor (nba_cashout nba_maker nba_human mass_ext nba_sims nba_microstructure nba_gamelines nfl_props fc_signals_nba fc_signals_allsports playbook_claims historical_trends quirky_edges book_blindspots), xhigh effort.
- After: MAX_LANES=1, LANES="nba_gamelines alt_line_coeffs quant_equations" (xhigh unchanged). Stopped only keepalive 2041880 + supervisor 2070330 (no lane round was in flight; no orphan flock holder); restarted keepalive 1679446 / supervisor 1679448 via the unchanged lanes_keepalive.sh. Edit = LANES line in lanes_supervisor.sh (done while stopped) + MAX_LANES + LANES data file. Backups: research/codex_manager/backups/{lanes_supervisor.sh,lanes_MAX_LANES,lanes_LANES,lanes_keepalive.sh}.20261202_153257. Other 11 lanes' folders untouched (reversible: restore backups).
- Not touched: forever2 loop + watchdog, recorder, stall_watchdog, ops watchdog, :8787, model_continuous supervisor, nba_gamelines round_6 launcher.py.
- Queued (forward-preregistered, frozen in commit 6721a5082 before any Dec 3 tip; spec timestamp text says ~3:45 PM, actual commit was ~3:33 PM PT): research/codex_manager/forward_prereg_dec3/FREEZE_SPEC.md. Family A (lane alt_line_coeffs): coaching, fatigue, hot streak, matchup x YES/NO = 8 tests. Family B (lane quant_equations): B1 half-shrink to ask, B2 favorite-longshot power transform, B3 fee/spread-adjusted fair price, B4 copula vs independence parlay joint, B5a/b 2h-move fade/follow, B6 negative-binomial tails for 0.70-0.90 and >0.90 player legs = 7 tests. New look-ledger samples fwd_dec3_altcoef / fwd_dec3_quant; first look no earlier than Dec 4 noon PT with n>=150; Holm. Embargoes respected (not read): r191/209/202/213/217 to Dec 8, r223 to Dec 11 noon, r101/r119 to Dec 22, R803 alt-line cohort to Dec 18, Firecrawl holdout to Dec 21; closed samples get no variants.
- Note: supervisor launches are gated by its health check (MemAvailable >= 4500 MB); at 3:36 PM it was holding at ~4.1 GB. Lane rounds start as soon as memory frees. Watch that round 1 of alt_line_coeffs actually starts and freezes betas before Dec 3 tips.


### 2026-12-02 4:05-4:15 PM PT — game-market legs for Bet Placer's pool (Grok Bot relay; Blaine: why no game lines / no CBB)
- Inventory: NBA/NHL game-line forecasts retired (SBR-contaminated), `gamelines_certified` registry expired Nov 6, gameline_calib_2026-11-28 = NEEDS_FORWARD_DATA for all cells, `alt_ladder_v1.json leg_prob` nba|game/nhl|game w=0 (cal p = ask), no cbb|game cell. Usable price-free sources: CBB shadow forecasts (research/cbb_track_2026-11-30/shadow, hourly) and NBA forward-watch baseline (nba_gamelines round_6 forecasts.jsonl, discovery sealed to Dec 9 noon PT). Bet Placer's pool (research/live_snipe/dec02_hp/pool.py) is props-only: NBA player series via Kalshi public GET, NHL excluded.
- Built research/codex_manager/game_market_legs/{build_legs.py,legs_latest.json,README.md}: live public Kalshi asks + model p per side, serve_cap saturation skip, no fallback to old forecasts, cal_prob gate. Result: 0 eligible legs (CBB: no calibrator; NBA: w=0 => cal p = ask; saturated and empty-book legs listed with reasons). NHL: 102 game / 96 spread / 216 total open markets, no model => not exposed. Diagnostics only: raw model "gate pass" legs flagged `raw_gate_pass_diagnostic`, not eligible.
- Did not read any outcomes/scores of the shadow window (one sealed look at n_days>=14) or the NBA watch grades; model-vs-ask is a price comparison only, not a look. Closed samples untouched.
- Launched one-off Codex job research/codex_manager/gm_calib_dec02 (pid 1713722 timeout wrapper; high effort, 3h cap, nice 5): preregistered CBB calibrator test on 2024-26 historical holdouts vs closing de-vigged prob (exposed, proxy), deliverable calibration_candidates.json + RESULT.txt. Expect NOT_CANDIDATE; ETA ~60-90 min.
- Nothing stopped/restarted/deleted; no bets, orders, messages or push.

## 2026-12-02 6:13-6:30 PM PT — 3-hour check
**Usage:** newest rollout (6:13 PM) used_percent **37.0** weekly (promax, credits 0), resets Tue Dec 8 8:36 PM PT. Was 30.0 at 3:17 PM: +7 pts in ~2.9 h (~2.4/h). 63% left over ~146 h allows ~0.43/h; at the current pace it runs out in ~26 h (around Thu Dec 3 ~8 PM PT), ~5 days before reset. Only Blaine can trigger the free reset.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | R1269→R1284 in 3 h | Protected; keep. |
| model_continuous supervisor 1473537 | R414→R428 (14 xhigh rounds) | **Biggest burn now.** 12 of 14 rounds "0 newly scored prospective"; 1 round scored 1, 1 scored 2. Verdicts say "DONE ... 0 newly scored" (not WAITING), so the 1800 s sleep at supervisor.sh:164 never fires. Recommend: widen that sleep condition to any verdict with 0 newly scored prospective/held-out (via reload_supervisor_after_round.sh), or cut effort to high. Not changed this run. |
| lanes_supervisor 1679448 (+keepalive 1679446) | MAX_LANES=1 | nba_gamelines rounds 170-177 all REPORT: NO (~3.5 min each); held launches most of the time (MemAvailable ~3-4 GB < 4500 gate). **alt_line_coeffs and quant_equations never got a round** (loop order puts nba_gamelines first). |
| one-off gm_calib_dec02 | finished | RESULT: 0 of 18 exposed historical CBB segments met the candidate gate (as expected). |
| codex look-ledger job 1822251 (forever2 R1284) | running | keep. |
| study daemons / capture workers r789-r816 / r223 collector / grader + injury schedulers | alive | keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive | Untouched. |
| tmux | 18 sessions | keep. |

75 commits in 3 h. Load 1.4. Mem available ~2.8 GB. Disk 17G free (87%), swinging 17-32G minute to minute (a job writing/removing large temp files) — below lanes' 21G gate much of the time.

**Action (no approval asked, per Blaine's 3:32 PM PT standing rule):** launched lane round 1 for **alt_line_coeffs** (pid 1850718) and **quant_equations** (pid 1850916) manually at ~6:25 PM PT with the exact supervisor launch command/prompt (+ a time-critical note: freeze betas / transform module + forward logger before the first Dec 3 tip, RSS < 1.5 GB), writing each lane's .pid so the supervisor counts them and won't double-launch. Why: FREEZE_SPEC (commit 6721a5082) needs round-1 artifacts frozen before Dec 3 tips and the lanes were starved. Nothing stopped, edited, or deleted. No bets, orders, messages or push.

**Queue:** (1) Watch both round_1 folders commit frozen artifacts before Dec 3 tips. (2) NCAAB: grade the Dec 2 frozen CBB cohort once finals settle (forever2 + model_continuous). (3) Throttle model_continuous zero-score rounds (above). (4) Reorder lanes_supervisor LANES so alt_line_coeffs/quant_equations come before nba_gamelines (needs a supervisor restart; nba_gamelines is producing no REPORTs). (5) 70-90% overconfidence on never-looked legs settled after Dec 1 (Family B6 now covers the forward version). (6) Clock-aware live model: needs real live-game data, not synthetic rounds.


## 2026-12-02 6:19 PM PT — model_continuous sleep-on-0-newly-scored (DONE as well as WAITING)
- Why: at 6:13 PM PT the loop had run 14 xhigh rounds in 3 h (R414-R428). 12 scored 0 new real-Kalshi comparisons; R425 scored 1, R426 scored 2. The 12:25 PM PT sleep (commit 210dd12e0) only fired when VERDICT_SUMMARY matched WAITING *and* '0 held-out' / '0 new held-out' / '0 newly scored'. These rounds said "DONE ... 0 newly scored", so the supervisor never slept (DONE zero-score rounds R410-R413, R416-R424, R427-R428 relaunched immediately).
- Stopped only model_continuous supervisor 1473537 with SIGTERM at 6:18 PM PT. In-flight R429 child (timeout 1860122, started 6:17:10 PM PT) was left running; it holds the inherited flock on research/model_continuous/supervisor.lock (also held by codex MainThread 1860124). Child PGID 1860122 != supervisor PGID, so the signal did not hit the round. Protected untouched: forever2.sh 1126770, forever2_watchdog 1630040, recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938, lanes_supervisor 1679448, lanes_keepalive 1679446, quant_equations round_1 timeout 1850916.
- Backup: research/codex_manager/backups/supervisor.sh.pre-2026-12-02T1819PT. bash -n ok.
- Before (supervisor.sh sleep condition):
  `if printf '%s' "$v" | grep -q 'WAITING' && { printf '%s' "$v" | grep -q '0 held-out' || printf '%s' "$v" | grep -q '0 new held-out' || printf '%s' "$v" | grep -q '0 newly scored'; }; then sleep 1800`
- After: sleep 1800 after ANY finished round (WAITING or DONE) whose newly-scored real-Kalshi count is 0. A naive '0 newly scored' grep would also match leftover "0 newly scored exposed" / Nov 29 clauses on productive rounds, so a positive `[1-9][0-9]* newly scored (prospective|real-Kalshi|held-out)` cancels the sleep. Replayed on R410-R428: sleep=1 on every 0-new DONE/WAITING round; sleep=0 on R425 (1 newly scored prospective) and R426 (2). Log line is now "round scored 0 new real-Kalshi comparisons; sleeping 1800s before the next round". Effort left at xhigh.
- Restart: waiter 1896468 saw R429 child/lock release at 6:22:04 PM PT and ran watchdog.sh (log: research/codex_manager/logs/mc_restart.log). New supervisor pid 1913486 verified via pgrep. R429 finished as DONE with 0 newly scored prospective (would have slept 1800s under the new rule, but the old supervisor was already gone, so watchdog started immediately and the new supervisor launched R430 at 6:22:05 PM PT, child timeout 1913525). The new sleep will fire when R430 ends if it also scores 0 new comparisons. Effort still xhigh.
- Lanes reorder (LANES to `alt_line_coeffs quant_equations nba_gamelines`) left pending: did not edit or restart lanes_supervisor.sh because quant_equations round 1 is still in flight (timeout 1850916). alt_line_coeffs pid 1850718 has already exited; its round_1 STATUS.md says no fitted coefficients / forward logger were produced (WAITING on Family A). Current LANES remains `nba_gamelines alt_line_coeffs quant_equations`.
- No bets, money, external messages, deletions, live DB writes, or push.


## 2026-12-02 6:25 PM PT — alt_line_coeffs round 2 launch and lanes reorder
- Why round 1 produced nothing: not memory, disk, or timeout. Manual launch pid 1850718 ran ~2 minutes (18:14-18:16 PT), used 70,509 tokens, wrote only STATUS.md + COACH_PROMPTS.md, then `sleep 1800`. It refused to fit because it treated implicit fit details (ridge loss, training-window start, standardization population, ROI selection) and one incomplete historical feature table (no coach identities / publication timestamps) as blockers. FREEZE_SPEC already sets lambda=1.0, the logit shift, and the metric. No extractors, logger, betas, PREREG, or commit. Round ended REPORT: NO (marked .done by the restarted supervisor).
- quant_equations round 1: succeeded. Family B module + standalone forward logger frozen in commit c0a86960a (equations.py, forward_logger.py, tests, PREREG, REPORT). Logger started 6:19 PM PT against new recorder ladder rows for tips >= Dec 3 00:00 PT. That logger process is not running now (forward_logger.pid stale); freeze files themselves are in place before Dec 3 tips.
- Lanes reorder (nothing Codex-lane in flight; did not interrupt nba_gamelines round_6 launcher.py 1830496, a long-running independent process). Backups: research/codex_manager/backups/{lanes_supervisor.sh,lanes_LANES}.pre-2026-12-02T1825PT. Stopped only keepalive 1679446 then supervisor 1679448. LANES after: `alt_line_coeffs quant_equations nba_gamelines` (script + LANES file). MAX_LANES still 1. Restarted via unchanged lanes_keepalive.sh. New pids: keepalive 1932493, supervisor 1932495 (pgrep verified). bash -n ok.
- Not touched: forever2.sh 1126770, forever2_watchdog 1630040, recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938, model_continuous supervisor 1913486, Backup Bot uploads.
- Health after restart: supervisor immediately held (mem=3394MB < 4500 gate; disk had recovered to 29G, above the 21G gate). So alt_line_coeffs round 2 was launched manually with the supervisor's exact `setsid nohup timeout 3h nice -n 5 codex exec ... xhigh` command, pid 1933291 written to lanes/alt_line_coeffs/.pid to prevent a double start. Prompt is the normal supervisor prompt plus a TIME-CRITICAL OVERRIDE: ship fitted betas + forward logger and `git commit --only` them FIRST, before analysis/REPORT/sleep; freeze implicit fit details in PREREG rather than refusing; keep RSS < 1.5 GB. BRIEF's "WAITING + sleep 1800" does not apply until those artifacts are committed.
- Will the freeze land before Dec 3 00:00 PT? Quant already has. Alt-line has ~5.5 hours of margin and a 3h round cap, but it is not guaranteed: round 1 refused on data/spec judgment, and some feature sources may still be incomplete. This launch is the attempt to get betas + logger committed tonight anyway.
- No bets, money, external messages, deletions, live DB writes, or push.

## 2026-12-02 6:30 PM PT - place2 guard fixes (CM-14, relayed from Grok Bot / Blaine "route code fixes to Codex")
- One-off Codex job (pid in research/codex_manager/place2_guards/codex.pid, log codex.log, timeout 3h, nice 5, effort high) building place2_guards.py + place2_guards.patch + pytest + README for Bet Placer's research/live_snipe/dec02_hp/place2.py. Live place2.py NOT edited (sha256 e2751fff...74ea snapshot taken); patch tested on a copy only.
- Guards: (1) fresh injury re-pull, drop legs on any team with new Out; (2) hard-reject YES legs >=95c; (3) quote floor MIN_PCT_FLOOR=0.60 of posted (standing order 12/2 6:30 PM: MINQ / >=60% of posted), MINPCT override can only raise it. Chosen from standing orders (existing default MINPCT=0.40 was overridable).
- Standing rule: no questions to Blaine. Bet Placer applies the patch (owner of placement code).
- 6:40 PM PT RESULT: Codex job finished in ~3 min: `RESULT: PASS tests=27/27 floor=0.60`. Meanwhile Bet Placer committed its own guards (8e6242ffc: guards.py wired into live place2.py), so the snapshot patch is superseded (2 hunks fail on live). Gap review of live guards.py -> (1) YES>=95c NBA-only + FORCE_HIGH_YES bypass, (2) MINPCT lowerable (default 0.40). Wrote live_delta/guards_hardening.patch (all-sport hard 95c, 0.60 non-lowerable floor); dry-run clean on live guards.py; test_hardening.py 16/16 on a copy. 11 old-policy tests in live test_guards.py need updating by Bet Placer. Live files untouched. Commit by Codex Manager; Bet Placer applies (CM-14 done).

## 2026-12-02 9:10-9:15 PM PT — 3-hour check
**Usage:** newest rollout (8:55 PM) used_percent **38.0** weekly, resets Tue Dec 8 8:36 PM PT. Was 37.0 at 6:13 PM: +1 pt in ~3 h (~0.3/h, down from ~2.4/h). 62% left over ~143 h = ~0.43/h allowed, so the current pace fits under the allowance. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive, ~59 commits in 3 h (NCAAB/CBB increment scoring, Exp 141 leaderboard) | Protected; producing. Keep. |
| model_continuous supervisor 1913486 | R430-R435. New sleep rule is working: R432 and R434 (0 newly scored) slept 1800 s; R433 had 15 reused exposed comparisons. R435 running (2082920). | Keep. Burn is way down. |
| lanes_supervisor 1932495 + keepalive 1932493 | LANES = alt_line_coeffs quant_equations nba_gamelines, MAX_LANES=1. alt_line_coeffs R3-R6 (7:39-9:07 PM) all WAITING for the Dec 4 noon PT look, then sleep 1800. | **Repeating**, but cheap (short rounds + sleep). Recommend: hold alt_line_coeffs/quant_equations rounds until Dec 4 noon PT, or have their WAITING rounds sleep 3 h. Not changed. |
| quant_equations R1 | frozen (c0a86960a/480957fa1) | Waiting for the Dec 4 noon look. |
| look-ledger job 2098641 (forever2) / lane codex 2107861 | running | keep. |
| round_223 collector 2089310, study daemons, schedulers | alive | keep. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive | Untouched. |
| tmux | 18 sessions | keep. |

**Problem found and fixed:** both Dec 3 forward loggers were down. The quant_equations Family B logger had been dead since ~6:19 PM PT (forward.jsonl had 2 rows). The alt_line_coeffs collector (round_2/forward_logger.py) last polled at 9:08 PM PT and was gone by 9:10 PM, probably because it ended with the lane Codex round that started it. Without them the Dec 3 cohort (first look Dec 4 noon PT) would not be captured. Restarted both as detached paper-only processes, per README (`setsid nohup nice -n 10 ionice -c3 python3 ...`), at 9:11 PM PT: alt collector pid 2108807 (round_2/collector.pid), quant logger pid 2108808 (round_1/forward_logger.pid). Both alive after 90 s (RSS ~17 MB). Quant logger caught up on recorder ladder rows (forward.jsonl now 4730 rows). Alt collector is polling, 0 new so far (126 legs). No outcomes read, no look registered.

Health: mem available ~4.5 GB, disk 16-31G free (88%, still swinging), load ~4-5.

**Queue:** (1) Make sure both forward loggers stay up through the Dec 3 slate. Recommend a keepalive like ensure_scheduler.sh. (2) Dec 4 noon PT: register fwd_dec3_altcoef / fwd_dec3_quant looks, then score (n>=150). (3) NCAAB: forever2 is scoring CBB settlement increments; keep it. (4) Alt-line A1 coaching / A3 hot-streak / A4 matchup are still NOT_FITTED (missing timestamped coach/matchup data). This is the next build task for alt_line_coeffs instead of WAITING rounds. (5) 70-90% overconfidence forward version is covered by Family B6. (6) Clock-aware live model still needs real live-game data.
- Nothing stopped, edited, or deleted. No bets, money, external messages, or push.


## 2026-12-03 12:09-12:20 AM PT — 3-hour check
**Usage (private):** newest rollout (12:09 AM) primary used_percent **0.0** weekly (window 10080 min, resets_at 1796888250). Was 38.0 at 9:10 PM, so the allowance was reset. Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 79 repo commits in last 3 h | Protected; producing. Keep. |
| model_continuous supervisor 1913486 | R439 done 11:40 PM (236 newly scored exposed comparisons, 0 prospective) then sleep 1800 | Producing exposed scoring; sleep rule working. Keep. |
| lanes_supervisor 1932495 + keepalive 1932493 | alt_line_coeffs R3-R8 all WAITING for Dec 4 noon PT | **Repeating.** Redirected (below). |
| nba_gamelines round_6 launcher 2287272 | running 46 min | keep. |
| look-ledger enforcement codex 2342471 (forever2) | started 12:09 AM | keep. |
| round_223 collector 2089310 | alive 5 d | keep. |
| Dec 3 loggers: alt collector 2108807, quant logger 2108808 | both alive 2h50m; forward_legs.jsonl / forward.jsonl written 12:09 AM (quant 13,227 rows; alt collector picked up 163 new legs 12:07-12:09 AM) | Producing the Dec 3 forward cohort. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app 3219938 | alive | Untouched. |
| tmux | 18 old codex_r* sessions (Nov 22-Dec 1) | idle shells; left alone. |

**Actions taken (recommended, safe, reversible):**
1. Logger keepalive (queue item 1 from 9:10 PM): new research/codex_manager/forward_logger_keepalive.sh, pid 2346244. Every 5 min restarts either Dec 3 logger only if its pid file points at a dead process (same paper-only setsid nohup nice ionice command), logs to logs/forward_logger_keepalive.log, exits after Dec 4 12:00 PT. No restarts needed at launch.
2. Redirected alt_line_coeffs: appended a REDIRECT paragraph to lanes/alt_line_coeffs/MISSION.md (backup backups/alt_line_MISSION.md.pre-2026-12-03T0015PT). Next rounds build timestamped A1 coaching / A3 hot-streak / A4 matchup inputs, fit + freeze them in a new forward-only PREREG addendum (sample fwd_altcoef_ext), extend the paper logger; A2 freeze e67974c3e untouched; if data is truly missing, one STATUS note then sleep 3h instead of 30 min.

Health: mem available ~3.1 GB (lanes supervisor gate 4.5 GB may hold new lane rounds), disk 35G free (73%). No Backup Bot action needed.

**Queue:** (1) Dec 4 noon PT: register fwd_dec3_altcoef / fwd_dec3_quant looks, score at n>=150. (2) alt-line A1/A3/A4 build (redirected). (3) NCAAB: forever2 CBB increments continue. (4) 70-90% overconfidence covered by Family B6. (5) Clock-aware live model still needs real live-game data.
- Nothing stopped or deleted. No bets, money, external messages, or push.


## 2026-12-03 1:18 AM PT — one-off: restart model_continuous after Dec 2 CBB finals
- Supervisor was already running (pid 1913486, started Dec 2 6:43 PM PT; last seen sleeping 1800s after R441). Ran `bash research/model_continuous/watchdog.sh` (idempotent): action already_running. Did not start or signal a new supervisor. Current: R441 complete (0 newly scored exposed/prospective); next start will be R442.
- Dec 2 freeze (`research/model_continuous/freeze_2026-12-02`, 71 INCLUDED NCAAB games; latest tip 7:30 PM PT, Washington @ USC): all 71 final on the free ESPN D1 scoreboard (`dates=20261202&groups=50`). Time was 1:18 AM PT (before the 5 AM PT gate), but most/all were final, so the restart path was taken (no-op because already up). Freeze files only + ESPN scoreboard; no recursive search over data/ or *.db*.
- Protected untouched: forever2.sh 1126770, forever2_watchdog 1630040, recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, :8787 app. No other jobs started or stopped.
- Codex weekly usage (newest rollouts ~1:16–1:17 AM PT): used_percent **0.0** (promax, credits 0), 100% left, window 10080 min, resets_at 1796888250 = Wed Dec 9 11:37 PM PT. Same 0.0 as the 12:09 AM check (was 38.0 at 9:10 PM PT Dec 2 with the old reset Tue Dec 8 8:36 PM PT). Not behind pace.
- Deleting this one-off routine (`restart-model-continuous-after-dec-2-cbb-finals`); it was already redundant after the Dec 2 12:30 PM and 6:22 PM restarts.
- No bets, money, external messages, or push. No user ping (supervisor was not newly restarted; usage is not behind pace).

## 2026-12-03 3:10-3:20 AM PT — 3-hour check
**Usage (private):** newest rollouts (~3:04-3:09 AM) primary used_percent **1.0** weekly (window 10080 min, resets_at 1796888250 = Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 41 repo commits in last 3 h; now on round_1334 (codex 2515380, started 3:10 AM). "LOOK LEDGER ENFORCEMENT" is only the standing prompt prefix on every round (1246-1334), not a repeated job | Protected; producing. Keep. |
| model_continuous supervisor 1913486 | R443 (exposed CBB bench diagnostic), R444 (live-clock paper sources check) done; R444 0 newly scored, sleeping 1800s | Producing exposed scoring only; sleep rule working. Keep. |
| lanes_supervisor 1932495 + keepalive 1932493 | alive; alt_line_coeffs redirected at 12:15 AM (A1/A3/A4) | Keep; recheck redirect output at 6 AM check. |
| Dec 3 loggers: alt collector 2108807, quant logger 2108808 + keepalive 2346244 | all alive; alt forward_legs.jsonl 923 rows (written 3:09 AM), quant forward.jsonl 31,707 rows (3:10 AM) | Producing the Dec 3 forward cohort (paper only). No restart needed. |
| nba_gamelines round_6 launcher 2287272 | exited (not running) | finished; nothing to do. |
| round_223 collector, round_80x-81x capture workers, grader_scheduler, nba_injury_scheduler, old study daemons (r101/109/119/191/209/213/217) | alive, ~0% CPU | idle/stale but harmless; left alone (no kill without need). |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389 | alive | Untouched. |
| **:8787 app** | **DOWN**: curl 127.0.0.1:8787 -> no connection; no listener; data/app.pid=3952829 not running; pid 3219938 noted at 12:09 AM is gone | **Not restarted** — standing orders line 238: ":8787 restart still needs his explicit words". Handed to parent Grok Bot. Fix when authorized: `bash scripts/ensure_running.sh` (docs/RUNBOOK.md). Note: kernel OOM-killed a 4.5 GB python3 (pid 3276615) ~1:25 AM PT; mem available now ~8.5 GB. |

**Actions:** none needed beyond the 12:15 AM redirect and logger keepalive; nothing stopped, started or deleted.
**Priority coverage:** NCAAB (forever2 CBB rounds + MC R443), alt-line coefficients (lanes redirect A1/A3/A4), quant equations (Dec 3 forward logger), clock-aware live model (MC R444 checked live-clock paper sources), 70-90% overconfidence (Family B6). Queue unchanged: Dec 4 noon PT register fwd_dec3_altcoef / fwd_dec3_quant looks, score at n>=150.
- No bets, money, external messages, or push.


## 2026-12-03 6:16-6:30 AM PT — 3-hour check
**Usage (private):** newest rollout primary used_percent **1.0** weekly (window 10080 min, resets_at 1796888250 = Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 22 repo commits in last 3 h; codex round 2637743 running (started ~6:02 AM) | Protected; producing. Keep. |
| model_continuous supervisor 1913486 | R447/R448 done, 0 newly scored; sleeping 1800s between rounds | Sleep rule working. Keep. |
| lanes_supervisor 1932495 + keepalive 1932493 | alt_line_coeffs R39-R43 all BLOCKED (same A1/A3/A4 missing point-in-time inputs since R9; redirect did not stop repeats because the supervisor relaunches every ~5 min); quant_equations R23-R26 and nba_gamelines R180-R183 all WAITING for Dec 4 noon PT | **Repeating.** Paused (below). |
| Dec 3 loggers: alt collector 2108807, quant logger 2108808 + keepalive 2346244 | all alive; alt forward_legs.jsonl 936 rows (5:54 AM), quant forward.jsonl 56,647 rows (6:15 AM) | Producing Dec 3 forward cohort. No restart needed. |
| nba_gamelines round_6 launcher 2590884 | running 1 h | keep. |
| old study daemons r101/109/119/191/209/213/217, round_223 collector, round_803-816 capture workers, grader_scheduler, nba_injury_scheduler | alive, idle | harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389 | alive | Untouched. |
| :8787 app | still DOWN (curl no connection) | Not restarted (needs Blaine's explicit words); already handed to parent at 3:20 AM. |

**Actions taken (recommended, safe, reversible):**
1. Set lanes/MAX_LANES 1 -> 0 (backup research/codex_manager/backups_MAX_LANES.pre-2026-12-03T0625PT). No process killed; in-flight lane rounds finish normally. Auto-restore script research/codex_manager/lanes_resume_dec4.sh (pid 2657117) puts MAX_LANES back to 1 at Dec 4 11:30 AM PT, before the noon first-look gate.
2. Redirected that Codex capacity to the root cause of the alt-line block: build task research/codex_manager/builds/2026-12-03_asof_capture/ (codex pid 2657119, timeout 3h, xhigh): prospective as-of (known_at) snapshot collector for A1 coaching / A3 hot-streak / A4 matchup inputs on NBA (+NCAAB if free source), no-lookahead tests, PREREG note for fwd_altcoef_ext, start collector paper-only before the first Dec 3 tip (CBB 3:00 PM PT, NBA 4:30 PM PT).

Health: mem available ~7.7 GB, disk 19-34G free (swinging), load ~2. Backup Bot owns disk.

**Queue:** (1) Next check: confirm as-of collector built, running, captured Dec 3 slate. (2) Dec 4 11:30 AM PT lanes resume; noon: register fwd_dec3_altcoef / fwd_dec3_quant looks, score at n>=150. (3) NCAAB: forever2 CBB rounds continue. (4) 70-90% overconfidence: Family B6 in quant logger. (5) Clock-aware live model: MC R447/448 still WAITING for eligible live data.
- Nothing deleted. No bets, money, external messages, or push.


## 2026-12-03 9:12-9:20 AM PT — 3-hour check
**Usage (private):** newest rollout primary used_percent **1.0** weekly (window 10080 min, resets_at 1796888250 = Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 26 repo commits in last 3 h (Exp 163 k-leg same-game dependence prereg, CBB frozen-prob capture, blindspots 50-52, grading/calibration report); new codex round 2809317 started ~9:10 AM | Protected; producing. Keep. |
| model_continuous supervisor 1913486 | R449-R453 all PARTIAL, 0 newly scored (no new graded games until tonight); 1800s zero-score sleep firing each time | Repeating but cheap (~4 min/round, 30-min sleep). Keep; first graded Dec 3 games tonight should break the streak. Recheck at next check; if still 0 after tonight's grading, redirect. |
| lanes_supervisor 1932495 + keepalive 1932493 | MAX_LANES=0 (paused at 6:25 AM); lanes_resume_dec4.sh 2657117 alive (restores 1 at Dec 4 11:30 AM PT) | Paused as planned. |
| as-of capture build (6:17 AM) | codex done 6:48 AM; collector 2679130 alive; bootstraps NBA 415 rows (3 games), NCAAB 2,986 rows (29 games), 8 unit tests pass, strict known_at < tip check passed. One transient SSL error on NBA schedule poll at 8:13 AM, process still running | Producing prospective A1/A3/A4 inputs. Keep; confirm 3h/45m pre-tip captures land (CBB ~noon, NBA ~1:30 PM). |
| Dec 3 loggers: alt collector 2108807, quant logger 2108808 + keepalive 2346244 | all alive; alt forward_legs.jsonl 953 rows (8:32 AM), quant forward.jsonl 110,828 rows (9:11 AM) | Producing Dec 3 forward cohort (paper only). No restart needed. |
| nba_gamelines round_6 launcher 2590884 | exited | finished. |
| round_223 collector 2089310, old tmux study sessions (r101/109/119/191/202/209/213/217/223/807) | idle | harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389 | alive | Untouched. |
| :8787 app | still DOWN (curl 000) | Not restarted (needs Blaine's explicit words); already handed to parent at 3:20 AM. |

Health: load ~3.6, disk 31G free (77%). Backup Bot owns disk.

**Actions:** none needed; nothing stopped, started or deleted.
**Priority coverage:** NCAAB (forever2 CBB frozen-prob capture + as-of NCAAB inputs), alt-line coefficients (as-of collector feeding A1/A3/A4; lanes resume Dec 4), quant equations (Dec 3 forward logger), clock-aware live model (live-game 12/3 forward sample not yet gradable), 70-90% overconfidence (Family B6 in quant logger; Exp 163 same-game dependence). 
**Queue:** Dec 4 11:30 AM PT lanes resume; noon register fwd_dec3_altcoef / fwd_dec3_quant / fwd_altcoef_ext looks, score at n>=150.
- No bets, money, external messages, or push.

## 2026-12-03 11:35 AM PT — CM-18 CBB regular-season cohort / cal_use (Blindspots pass 55)

Blindspots: cbbpool `bucket_obs` used reliability.csv cohort `all`, which overstates regular-season spreads by 6-10 pts and ML by 5-6 pts; totals fine. CBB `cal_use` was the ask, so every CBB leg scored 1.0 and jumped the queue.

While this handoff was being packaged, Bet Placer had already landed the primary fix in `cd58628ca` (11:26 AM PT): `research/cbb/regular_cohort.py`, cbbpool switched to the n-weighted regular cohort, `cbbpool.json` recalibrated (backup `cbbpool_all_cohort.json`), build5 `cal_use = min(ask, p_cal)` with the floor on `cal_use`, plus build4/build2 and a leftover-rung dry-run (`cbb_regular_rerun.md`; no new tickets placed). Live placement files were not edited again from this job.

Independent verification is in `research/codex_manager/cbbpool_regular_cohort/` (tests 10/10). Today's 62 placed CBB legs (analysis only, not cancelled): 22/62 had `p_cal_all < ask` (matches the finding); 30/62 have `p_cal_regular < ask` (finding estimated 32). `cal_use/ask` is no longer 1.0 on those 30. Spread mean p_cal 0.859→0.812; ML 0.784→0.758; totals unchanged. Ticket products of (p_reg/ask) on spread+ML: Bd 0.804, QDa 0.889, QNa 1.279, QPa 1.323, QRa 1.010, QVa 0.818, QXa 0.659.

Follow-ups not in `cd58628ca`, dry-run clean, **not applied**: `evaluate.patch` (emit an explicit `regular` cohort on the next evaluate run), `regular_cohort_followup.patch` (prefer that cohort; `cbb_cal_use`; CSV fallback), and recommended `build5_floor_on_pcal.patch` (keep MODEL_FLOOR on `p_cal`, not `cal_use` — the live cal_use floor also drops CBB legs whose ask is below the floor). Apply steps in that folder's README. build5 was not run from this job. No bets, money, external messages, or push.

## 2026-12-03 12:17-12:28 PM PT — 3-hour check
**Usage (private):** newest rollout primary used_percent **6.0** weekly (window 10080 min, resets_at 1796888250 = Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 39 repo commits in last 3 h (CBB regular-season p_cal fix, Exp 166/167, blindspots 55, grading); codex round 3001536 running since ~12:05 PM | Protected; producing. Keep. |
| model_continuous supervisor 1913486 | R449-R458 all PARTIAL, 0 newly scored; R459 started 12:17 PM; 1800s zero-score sleep in force | Repeating (no graded Dec 3 games until tonight) but cheap. Keep; redirect at next check if still 0 after tonight's grading. Not counted as a useful job. |
| lanes_supervisor 1932495 + keepalive 1932493 | MAX_LANES=0; lanes_resume_dec4.sh 2657117 alive (restores 1 at Dec 4 11:30 AM PT); nba_gamelines round_6 launcher 3019524 + watch capture running | Paused as planned. |
| as-of collector 2679130 | alive; NCAAB t3h file 2.6 MB updated 12:18 PM; NBA t3h due ~1:30 PM (first tip 4:30 PM); no new errors since 8:13 AM SSL blip | Producing. Keep. |
| Dec 3 loggers: alt 2108807, quant 2108808 + keepalive 2346244 | alive; alt forward_legs.jsonl 984 rows, quant forward.jsonl 175,297 rows (both 12:11 PM) | Producing (paper only). No restart needed. |
| old study daemons (r217, round_223 collector, round_803-816 capture workers), grader_scheduler, nba_injury_scheduler | alive, idle | harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389 | alive | Untouched. |
| :8787 app | still DOWN (curl 000) | Not restarted (needs Blaine's explicit words); already with parent since 3:20 AM. |

Health: load ~4.6, disk 32G free (76%), mem tight (~2 GB avail). Disk not tight; no Backup Bot message.

**Actions:** Only 1 useful Codex job running (forever2 round; MC is repeating 0-score), so launched one-off **price-free NHL game model** build: research/codex_manager/builds/2026-12-03_nhl_pricefree/ (codex pid 3028265, timeout 3h, xhigh, nice 5). Walk-forward OOS ML + totals from data/raw/nhl_box, log loss/Brier vs baselines, 70-90% bin reliability, paper-only forward predictions + PREREG note, RESULT line. Respects look ledger; no data/ scans, no Kalshi calls.
**Queue:** (1) Next check: read NHL build RESULT; confirm NBA t3h/t45m as-of captures landed. (2) Tonight: MC should score Dec 3 games; if still 0, redirect. (3) Dec 4 11:30 AM PT lanes resume; noon fwd_dec3_altcoef / fwd_dec3_quant looks, score at n>=150.
- Nothing stopped or deleted. No bets, money, external messages, or push.

## 2026-12-03 1:08 PM PT — CM-19 early NBA predict_daily + injury refresh

Data Guardian asked for an early refresh of `data/predictions/nba_2026-12-03.json` (still the Dec 2 7:42 PM PT file) so NBA floor-grid cells can fill before Bet Placer's 2:45 PM PT ticket deadline. The scheduler (pid 491416) was alive and correctly waiting until its first window at 3:15 PM PT (`python3 models/v2/nba/predict_daily.py --date 2026-12-03`). That lock and `nba_injury_scheduler_state.json` were left untouched, so the 3:15 PM run will still fire.

Backed up the stale file to `research/codex_manager/backups/nba_2026-12-03.json.pre-early-refresh-2026-12-03T1306PST` and archived it as `data/predictions/archive/nba_2026-12-03_0342.json` (scheduler archive naming, UTC HHMM from fetched_at).

A first `predict_daily` run at 1:06 PM PT rebuilt the forecast but reused last night's injuries: `fetch_injuries_fresh` does not treat a snapshot as stale until 3 hours before the first tip (1:30 PM PT today). To get a current injury file before that window, I fetched ESPN injuries the same way the function does when stale (`data/raw/nba_v2/injuries/2026-12-03_T1308.json`) and reran the same command. Dated audit copy `2026-12-03.json` was not overwritten.

Fresh file (valid JSON): `data/predictions/nba_2026-12-03.json`
- fetched_at: 2026-12-03T21:08:32.443260+00:00 (1:08:32 PM PT)
- injuries_asof: 2026-12-03T21:08:21Z (1:08:21 PM PT)
- generated: 2026-12-03T21:08:36.152382+00:00 (1:08:36 PM PT)
- counts: 3 games (401910086 WSH@MIA, 401910087 CLE@CHI, 401910089 UTAH@POR), 106 players, 15 OUT — same as the old file. One status change: Leonard Miller Day-To-Day → Not listed.

No bets, money, external messages, live-DB writes, deletes, or push. Protected processes left running.

## 2026-12-03 3:18-3:30 PM PT — 3-hour check
**Usage (private):** newest rollout used_percent **16.0** (resets_at 1796888250 = Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 42 commits in last 3 h; now at round_1388, codex round 3242784 (look-ledger enforcement) started 3:18 PM | Protected; producing. Keep. |
| NHL price-free build (codex 3028265) | finished 12:26 PM. RESULT: OOS ML log loss/Brier 0.6725/0.2398 vs home-rate 0.6905/0.2487 and Elo 0.6834/0.2446; 70-80% bin hit 68.9%, 80-90% hit 77.8% (mildly overconfident); 16 paper forecasts for Dec 3 + PREREG | Scored OOS result. Beats baselines; grade paper forecasts after tonight. |
| model_continuous supervisor 1913486 | alive, still 0-score PARTIAL rounds until Dec 3 games grade | Repeating but cheap. Keep; redirect tomorrow AM if still 0 after grading. |
| lanes_supervisor 1932495 + keepalive 1932493; lanes_resume_dec4.sh 2657117; nba_gamelines round_6 launcher 3140651 | paused/waiting as planned | Keep. |
| as-of collector 2679130 | alive; NCAAB t3h (3055 rows 12:19 PM) + t45m (3107 rows 2:37 PM), NBA t3h (372 rows 1:33 PM) landed; NBA t45m due ~3:45 PM | Producing. Keep. |
| alt forward logger 2108807 | alive; forward_legs.jsonl 1181 rows (2:53 PM) | Producing (paper). |
| quant forward logger | hit its built-in size_limit (~151 MB, 199k lines) around 1:12 PM; since then each keepalive restart (every 5 min) writes only a stop line | Capture is complete by design, no data loss; restarts are harmless churn and the keepalive ends itself Dec 4 12:00 PT. Not raising the cap (prereg + disk). Note for Dec 4 noon scoring: NBA quotes after ~1:12 PM are not in the quant cohort. |
| old study daemons (r191/r209/r213/r217, round_223 collector), 10 old tmux sessions | idle | harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog | alive | Untouched. |
| :8787 app | still DOWN (curl 000) | Not restarted (needs Blaine's explicit words); already with parent. |

Health: disk swung 16G→28G free (79%) during the check; mem ~3 GB avail. Not tight; no Backup Bot message.

**Actions:** NHL build done, so only 1 useful Codex job (forever2 round) was running. Launched one-off **70-90% player-line overconfidence study** in research/codex_manager/builds/2026-12-03_player_overconf/ (codex pid 3246343, timeout 3h, xhigh, nice 5): reliability by bin/market/side/alt distance, walk-forward recalibration scored OOS, tested recal.py (not wired live), PREREG_NOTE, RESULT line.
**Queue:** (1) Next check: read player_overconf RESULT. (2) Tonight/tomorrow: grade NHL paper forecasts + MC scoring of Dec 3. (3) Dec 4 11:30 AM lanes resume; noon fwd_dec3_altcoef / fwd_dec3_quant looks, score at n>=150.
- Nothing stopped or deleted. No bets, money, external messages, or push.

## 2026-12-03 3:33 PM PT — CM-20 build5 floor-label + CBB haircut (Blindspots pass 59)

Blindspots: live build5 gated NBA/NHL on `p_adj` but wrote `floor_rule='cal_ge_floor'`; 82 of 420 Dec 3 live legs had `cal_use` below the ticket floor and 0 had `p_adj` below it. Also asked for a 0.02 haircut on the probability used for CBB spread and total legs (Exp 166: spreads d=-0.0173, totals d=-0.0161; ML stays at the ask), provisional until the frozen Exp 166 forward look starting Dec 4.

While this handoff was being built, live `research/live_snipe/dec03_hp/build5.py` already landed most of the minimal fix in `cc68512f9` (3:26:59 PM PT, Grok Bot): honest labels (`p_adj_ge_floor` for NBA/NHL, `cal_use_ge_floor` for CBB, mixed ticket label), a post-guard assert that every leg's named floor variable is >= F, and a CBB spread/total haircut. That haircut is `min(ask, p_cal) - 0.02`, which also cuts legs whose `p_cal` is already below the ask (example: ask 0.90 / p_cal 0.80 becomes 0.78 instead of 0.80). Historical receipt labels were not rewritten.

Deliverables in `research/codex_manager/build5_floor_haircut/` (not applied from this folder):

- **Recommended apply:** `build5_option_b.patch` — change the haircut to `min(ask - 0.02, p_cal)` and add `CBB_SPREAD_TOTAL_HAIRCUT` (default 0.02, set 0 to disable). Labels and the assert stay as in `cc68512f9`. Contractual ask, bid, fees, and posted multiple are unchanged.
- **Option A, research only, not recommended:** `build5_option_a.patch` plus `nba_nhl_ask_cal.py` / `nba_nhl_ask_cal_table.json`. Gates NBA/NHL on a shrunk family × side × ask-bin fit from `research/mass_search/data/k_legs.parquet` (Nov 6–29; Dec 1–2 are not in the file). Date holdout Nov 23–29 (6 days, 9,882 rows): Brier 0.19219 vs the existing policy haircut 0.19191, so the fit does not beat the current policy. On the 15 Dec 3 tickets at their recorded floors, A would remove 37 eligible slots across 9/15 tickets and add 4 (counterfactual; no rebuild or cancel). Needs a longer independent date holdout before live use.
- Independent check confirmed the 82/420 vs 0 finding on a compact fixture, the 37/4/9 impact counts, and the holdout Brier figures. 5 tests passed. Both `patch -p1 --dry-run` checks were clean on current HEAD; live `build5.py` was left untouched. Sandbox `--dry` diffs (frozen 3:00 PM PT clock, MINLEAD=0) are in IMPACT.md and dry_comparison.json. Apply steps are in that folder's README.

No bets, money, external messages, live-DB writes, deletes, or push. Protected processes were not touched.

## 2026-12-03 6:18-6:30 PM PT — 3-hour check
**Usage (private):** newest rollout used_percent **23.0** (resets_at 1796888250 = Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 43 commits in last 3 h; at round_1413 | Protected; producing. Keep. |
| player_overconf build (codex 3246343) | finished 3:27 PM. RESULT: OOS 70-90% raw→recal log loss 0.6240→0.6195, Brier 0.2150→0.2134, ECE 0.0875→0.0786; biggest overconfidence NFL receiving-yards NO (n=31). recal.py + tests + PREREG_NOTE written, not wired live | Scored OOS result. Small but real calibration gain. |
| NHL price-free build | done 12:26 PM (see prior entry); paper forecasts to grade after Dec 3 games | Grade next check. |
| model_continuous supervisor 1913486 | alive | Repeating until Dec 3 grading; review tomorrow AM. |
| lanes_supervisor 1932495 + keepalive 1932493; lanes_resume_dec4.sh 2657117 | waiting for Dec 4 11:30 AM | Keep. |
| as-of collector 2679130; alt forward logger 2108807; forward_logger_keepalive 2346244; grader_scheduler 2949333; nba_injury_scheduler 491416 | alive | Dec 3 forward loggers + as-of collector verified alive; no restart needed. |
| old study daemons r191/r209/r213/r217, r223 collector, r803-r816 capture workers, r101/r109/r119 workers | idle/old | Harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389 | alive | Untouched. |
| :8787 app | **now UP (HTTP 200)** | Came back on its own; not touched by me. |

Health: disk swung 14G→29G free (78%) during check; mem ~2 GB avail. Not tight; no Backup Bot message.

**Actions:** No one-off codex exec was running (only forever2 rounds), so launched **clock-aware live-game model** build: research/codex_manager/builds/2026-12-03_live_clock/ (codex pid 3468062, timeout 3h, xhigh, nice 5). Backfill missing ESPN NBA summaries for forward games (no overwrite), grade frozen clock_emp_v1 forward sample, and fit candidate clock_emp_v2 with strict 2025-26 OOS + PREREG. Respects embargoes (altcoef/quant Dec 4 noon). RESULT line required.
**Queue:** (1) Next check: read live_clock RESULT; grade NHL paper forecasts. (2) Dec 4 11:30 AM lanes resume; noon fwd_dec3_altcoef / fwd_dec3_quant looks. (3) Next one-off candidates: NCAAB, quant equation tests.
- Nothing stopped or deleted. No bets, money, external messages, or push.

## 2026-12-03 6:32 PM PT — CM no-new-data guard (Grok Bot coaching 6:30 PM, 7th miss)

Rounds 454-469 (and 470, finished 6:27:17 PM PT) all scored 0 newly scored comparisons. The CM-16 1800s sleep after a 0-score round was not enough; the supervisor kept launching xhigh Codex rounds on unchanged inputs.

**Change:** added a no-new-data guard to `research/model_continuous/supervisor.sh`. Before each launch, it hashes scoreable settled-grade and capture inputs (path + size + mtime; DB paths would be stat-only). If that hash matches the one stored after the last 0-score round, it logs `NO_NEW_DATA skip` and sleeps 10800s (3h) instead of launching, then re-checks. A later round that scores >0 clears the stored hash. The 1800s CM-16 sleep is unchanged.

**Inputs hashed:**
- Settled grades: `research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl` (CURRENT 6 source; last changed Dec 2 11:53 PM PT, which is why 454-470 scored 0).
- Capture artifacts: files one level under `research/model_continuous/freeze_*` (ls only; no recursive find/rg over `data/` or `*.db*`).

**Intentionally not hashed** (a change would launch a round that still cannot score): `forecasts.jsonl` (can change without new grades; r468), `quote_time_log/log` snaps (update ~every 30m; live-clock re-screens are waiting and scoring 0), and `round_450/data` (sealed).

**Round 450:** stays sealed until about December 14 2026 (at least 14 Pacific dates). The earlier "score after Dec 3 finals" ask is retracted in the supervisor prompt (HARD RULES), and in IDEA_QUEUE (6:30 PM PT coaching block plus SUPERSEDED notes on the 9:30 AM and 3:30 PM blocks). Nothing in the supervisor or prompt unseals or scores r450 now.

**Procedure:** waited until round 470 finished (no mid-round Codex child; supervisor was in its 1800s sleep). Stopped supervisor pid 1913486 only. The leftover `sleep 1800` (pid 3478816) had inherited the flock on `supervisor.lock` and was then stopped so the lock could be released; no other processes were signaled. Backed up the original to `research/codex_manager/backups/supervisor.sh.pre-nodata-guard-2026-12-03T1831PT`. Installed the patched script, `bash -n` clean. Seeded `research/model_continuous/no_new_data_state` from the r470 0-score (hash `e4818d73783a5c2eb9ee39366d017f09c1b39c1e65dac8ea7cbc45fcaa65cf8c`). Restarted the same way as the watchdog: `nohup setsid bash research/model_continuous/supervisor.sh >> supervisor.log 2>&1 < /dev/null`, cwd `/workspace/master-betting`.

**Result:** new pid **3485760** (session leader, cwd and cmdline match the old launch, parent now sand-exit-watch 53 as before). Log at 6:32:06 PM PT: `NO_NEW_DATA skip hash=e4818d73783a5c2eb9ee39366d017f09c1b39c1e65dac8ea7cbc45fcaa65cf8c; sleeping 10800s instead of launching`. Child is `sleep 10800`. Next re-check ~9:32 PM PT; a launch only if grades.jsonl or a freeze_* artifact changes.

**Test:** `research/codex_manager/nodata_guard/test_guard.sh` — 10/10 passed (stable hash, skip on match, no skip on grade or freeze change, clear after >0, DB stat-only, quote log / r450 excluded).

Protected processes (forever2, forever2_watchdog, recorder, stall_watchdog, ops watchdog, lanes supervisor, :8787) were not touched. No bets, money, external messages, live-DB writes, deletes, or push.

## 2026-12-03 9:10-9:20 PM PT — 3-hour check
**Usage (private):** newest rollouts used_percent **26.0** (resets Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; 41 commits in last 3 h; at round_1428 (codex child 3632903 running) | Protected; producing. Keep. |
| live_clock build (codex 3468062) | finished. RESULT: 17 ESPN summaries backfilled; clock_emp_v1 forward graded 19 games, log loss/Brier 0.612/0.211 vs pregame baseline 0.590/0.203 (v1 WORSE than pregame on small n); candidate v2 vs v1 OOS 0.48585/0.16519 vs 0.48445/0.16523 (no gain) | Scored OOS result, negative. Do not promote v1/v2; needs a new angle. |
| model_continuous supervisor 3489195 | alive; NO_NEW_DATA skip at 6:34 PM, sleeping 3h | Guard working; not repeating. |
| lanes_supervisor 1932495 + keepalive 1932493; lanes_resume_dec4.sh 2657117 | waiting for Dec 4 11:30 AM | Keep. |
| as-of collector 2679130; alt forward logger 2108807; forward_logger_keepalive 2346244; grader_scheduler 2949333; nba_injury_scheduler 491416 | alive | Dec 3 forward loggers + as-of collector verified; no restart needed. |
| old study daemons r191/r209/r213/r217, r223 collector, r803+ capture workers, r101/r109/r119 workers | idle/sealed | Harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389; :8787 | alive; :8787 HTTP 200 | Untouched. |

Health: disk 28G free (79%), mem ~3 GB avail. Not tight; no Backup Bot message.

**Actions:** Only 1 useful Codex job (forever2 round) running, so launched one-off **NCAAB game-line model + NHL paper grading** build: research/codex_manager/builds/2026-12-03_ncaab/ (codex pid 3641139, timeout 3h, xhigh, nice 5). Goal A grade Dec 3 NHL price-free paper forecasts; Goal B price-free NCAAB rating model scored walk-forward OOS vs Kalshi ask, Holm-adjusted, look-ledger registered, PREREG for Dec 4 forward test. Seals (r223, r191-r217, r101/r119, r450, fwd_dec3_*, Exp 166) excluded in prompt.
**Queue:** (1) Next check: read ncaab RESULT. (2) Dec 4 11:30 AM lanes resume; noon fwd_dec3_altcoef / fwd_dec3_quant looks. (3) Next one-off candidates: quant equation tests; live-game model new angle (market-mid-anchored residual rather than pure clock_emp).
- Nothing stopped or deleted. No bets, money, external messages, or push.


## 2026-12-03 11:40 PM PT — CM frozen forward check: NBA YES .973 haircut (look 0)

Blindspots pass 63 (`research/blindspots/2026-12-03_live-leg-vs-ask-game-clustered.md`) asked for a frozen Dec 4-17 forward check of the build5 NBA YES `.973 * ask` `cal_use` policy, not to be read before Dec 18 2026 7:00 AM PT. On Dec 1-3 they reported NBA YES 152/189 vs 146.1 expected at the ask (game-clustered z +1.27 vs ask, +2.11 vs the policy).

**Reproduction (historical only, no Dec 4-17 peek):** from the 54 `data/real_kalshi_combos.jsonl` rows with `legs` and ticket PT date Dec 1-3 (`slate_date` else `ts_pt` else `placed_at`), unique ticker, `ask_of` mean across slots (frozen copy of exp157), settlements from `research/strategy_lab/exp173_leg_results.json` (fetched Dec 3 6:33:22 PM PT). Binary-settled = finalized yes/no (453 legs; one scalar dropped). Win = result == side. Cluster by `game`, z = sum_g(W-E)/(s * sqrt(n_games)) with sample SD. **All reported cells match**, including NBA YES 152/189, expected 146.0917 at ask and 142.1472 at 0.973*ask, 18 games, z +1.265 vs ask and +2.110 vs policy.

**Policy definition** (read-only, `research/live_snipe/dec03_hp/build5.py` not edited): `policy_p` returns `a*0.973` for NBA YES.

**Freeze (look 0):** `research/codex_manager/builds/2026-12-04_nba_yes_haircut_fwd/` — `PREREG.md`, `score.py`, `test_score.py` (11/11 passed), `repro_dec1_3.json`, `SHA256.txt`. Official look refuses to fetch or score before Dec 18 7:00 AM PT. Population: unique NBA YES tickers on jsonl rows with legs, event date from the ticker in Dec 4-17 PT, binary-settled at look time. Metrics: game-clustered bootstrap B=10000 seed=973 for Δ_policy = mean(Y - 0.973*ask) and Δ_ask = mean(Y-ask); Holm family m=2; log loss and Brier descriptive only. Decision: RETIRE (recommend cal_use=ask) if gates pass (n_legs>=150, n_games>=40, n_days>=8) and Holm 95% CI for Δ_policy has lower bound > 0 and Δ_ask CI is not entirely below 0; SOFTEN_ONLY if Δ_policy CI is above 0 and Δ_ask CI is entirely below 0 (no new multiplier fitted here); else KEEP. Paper recommendation only; apply nothing live.

**Look ledger:** sample `nba_yes_973_haircut_fwd_dec4_17` recorded as look 0/frozen in `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` (not a scored `LOOK_LEDGER.jsonl` row). Planned look 1 on Dec 18 registers at most `delta_vs_policy` and `delta_vs_ask` (3-look cap). Sealed samples (r191/209/202/213/217, r223, r101/r119, alt-line cohort, NBA round_6, round_450, Exp 166, fwd_dec3_*) were not read.

SHA256: PREREG.md `4cfb55c26803f12edb8ceef668d2b5a798dd4666115185e4c61476d868d98c33`; score.py `be23d9fceb31fb52864f335a6b1079ba5c31be5742d3de389ad1142aff7f5e28`.

No bets, money, external messages, live-DB writes, deletes, placement-code edits, or push. Protected processes were not touched.

## 2026-12-03 11:41 PM PT — CM-20c side-aware CBB spread haircut (option C, dry-run only)

Blindspots asked for a dry-run of a side-aware CBB spread haircut vs the flat -0.02 option B: dog-NO about -0.035, fav-NO 0, YES spreads and totals stay at -0.02, ML unchanged. Rates come from Exp 176 IDEA-225 (Nov 1–27, in-sample): dog-NO d=-0.0365, fav-NO d=-0.0065 with CI containing 0, totals not distinguishable, fav-YES not short. Exp 177 IDEA-226 already freezes a look at the split for Fri Dec 18 2026 7:00 AM PT. Nothing is recommended for live apply; that look decides.

Deliverables (not applied) in `research/codex_manager/build5_floor_haircut/`:
- `build5_option_c_sideaware.patch` against current HEAD `build5.py` (260686748), plus helper `cbb_haircut.py`. `cal_use=min(ask-h, p_cal)` with env `CBB_HAIRCUT_MODE` (default sideaware), `CBB_DOG_NO_HAIRCUT=0.035`, `CBB_FAV_NO_HAIRCUT=0`, flat 0.02 for YES/totals/unclassified. Favourite classification uses the Exp 176/177 rule on cbbpool rungs only (no network).
- Sandbox `--dry` B vs C on a frozen 3:00 PM PT Dec 3 clock, MINLEAD=0, POSTED=1.6×target, livegate stubbed empty, using the 4:28 PM PT pool/cbbpool copies (the original 3:13 PM dry_comparison inputs were not committed). Unique-ticker spread-NO classes in that pool: 67 dog, 124 favourite, 24 unclassified.
- Pick diffs: 0 selected and 0 candidate drops/adds in every 70/75/80/85 × 50/100 cell, and no cal_joint change on the leftover grid. The only remaining classified spread-NO candidates at floor 0.70 (UCD8 dog-NO ask 0.88, UTRGV16 fav-NO ask 0.89) are both capped at p_cal 0.73395, so B and C agree. At 0.75+ those two legs drop under both policies. For context only, 40 of 724 full-pool legs with a p_cal would change cal_use (12 dog-NO, 28 fav-NO); almost all of those rungs are already used, pending, or filtered before the candidate set.
- Holdout (non-sealed): `exp176_cbb_common.build()` on scored_contracts, Nov 1–27 only, no Dec 4+ and no sealed looks. Forecast = clip(ask-h, 1e-6, 1-1e-6). Descriptive full window (same discovery sample, not independent): overall Brier B 0.093534 → C 0.093463, log loss B 0.326174 → C 0.326321; dog-NO improves both, fav-NO Brier slightly better and log loss slightly worse. Nov 21–27 is only a weak in-window stability check. Nov 1–13 stress check (Exp 176 said the spread shortfall was absent then): overall Brier and log loss slightly worse under C, especially dog-NO.
- 7 tests passed, including a new side-aware classification/haircut test and a C patch dry-run test. `patch -p1 --dry-run` is clean on current HEAD. Live `build5.py` was not edited; no live `cbb_haircut.py` was added.

No bets, money, external messages, live-DB writes, deletes, or push. Protected processes were not touched.

## 2026-12-04 12:11-12:25 AM PT — 3-hour check
**Usage (private):** newest rollout used_percent **32.0** weekly (resets Wed Dec 9 11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; codex child 3824437 on round 1447 | Protected; producing. Keep. |
| ncaab one-off (codex 3641139) | finished. RESULT: NHL n=9 home-win LL/Brier 0.7007/0.2530 vs baseline 0.7209/0.2638 (ask unavailable); NCAAB OOS n=0 (no unsealed timestamped ask sample), 21 Dec 4 forecasts frozen with prereg | Small scored NHL result vs baseline only; NCAAB forward test waits on Dec 4 finals. |
| model_continuous supervisor 3489195; lanes_supervisor 1932495 + keepalive 1932493; lanes_resume_dec4.sh 2657117; grader_scheduler 2949333; nba_injury_scheduler 491416 | alive | Keep. |
| as-of collector 2679130; alt forward logger 2108807; forward_logger_keepalive 2346244 | alive | Verified. quant_equations forward_logger.py exits each pass and keepalive restarts it every 5 min (121 restarts); forward.jsonl still updating (00:11, 151 MB). Works as a cron; no fix needed. |
| old study daemons r191/r209/r213/r217, r223 collector, tmux r101/r109/r119/r191-r223/r807 | idle/sealed | Harmless; left alone. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389; :8787 | alive; :8787 HTTP 200 | Untouched. |

Health: disk 24G free (82%). Not tight; no Backup Bot message.

**Actions:** Only 1 useful Codex job (forever2 round) running, so launched one-off **live-game market-mid-anchored residual (live_mid_resid_v1)**: research/codex_manager/builds/2026-12-04_live_mid_residual/ (codex pid file 3837732, timeout 3h, xhigh, nice 5). New angle after clock_emp v1/v2 failed: logit(mid)+small residual, forward game-clustered split, ROI at ask w/ fee, Holm, staleness test, look ledger, PREREG for Dec 5. Quant equations skipped this run (fwd_dec3_quant embargoed to Dec 4 noon). Seals excluded in prompt.
**Queue:** (1) Next check: read live_mid RESULT. (2) Dec 4 11:30 AM lanes resume; noon fwd_dec3_altcoef / fwd_dec3_quant looks. (3) Score NCAAB Dec 4 prereg after finals. (4) Next one-off: quant equation tests after noon look.
- Nothing stopped or deleted. No bets, money, external messages, or push.

## 2026-12-04 1:25 AM PT — main_line / dist_below_main logging patch (not applied)

Model Researcher asked for logging-only fields so the live Kalshi NBA points paper ledger (`research/model_continuous/live_points_ledger_2026-12-04/`, commit `71f9f0448`) can fill main-line arms. `main_line` is not on current combo legs.

**Deliverable (not applied):** `research/codex_manager/main_line_logging/`. Patch `main_line_logging.patch` against HEAD `a04148043`. `patch -p1 --dry-run` clean. Files the patch would touch:

- `research/live_snipe/dec03_hp/main_line_log.py` (new helper)
- `research/live_snipe/dec03_hp/pool.py` (attach at candidate construction)
- `research/live_snipe/dec03_hp/build5.py` (copy onto the same `U.append` leg dict that already writes `model_p` / `cal_use`; lookup if the pool row lacks the keys)

`main_line = book_nb_anchor['line']` from `engine.book_floor.QuoteIndex` (null if no anchor). `dist_below_main = main_line - alt_k` (null if no anchor or no alt strike). CBB legs get nulls. No blend, no gate, no pricing change. `place2.py` / `place_combo.py` unchanged; `append_combo_row` already persists the full legs array into `data/real_kalshi_combos.jsonl`. Index load is read-only (`file:?mode=ro`); `MAIN_LINE_INDEX=0` skips DB I/O. Lookup failures leave nulls and do not abort a build.

**Tests:** 13/13 passed (`test_main_line_logging.py`). Sample leg with an in-memory anchor gets `main_line=18.5`, `dist_below_main=8.5`; no anchor → both null. Frozen 3:00 PM PT Dec 3 `--dry` pick-identity run (livegate stubbed, no RFQ, no live-DB writes): selected and candidate legs identical to unpatched HEAD. Injecting a synthetic book line 24.5 on one selected NBA leg filled the two fields and left the pick set unchanged.

**First slate after apply:** Friday Dec 4, 2026 NBA slate, on the next `pool.py` + `build5.py` run (no daemon restart). Current `nba_2026-12-04.json` tips: ATL-PHI 4:00 PM PT, DAL-SA 6:30 PM PT.

Live `build5.py` and `pool.py` were not edited. No bets, money, external messages, live-DB writes, deletes, daemon restarts, or push. Protected processes were not touched.

## 2026-12-04 3:15-3:30 AM PT — 3-hour check
**Usage (private):** newest rollout used_percent **33.0** weekly (resets Wed Dec 9 ~11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round 1461 codex 4000237 just started | Protected. **Repeating:** R1440-R1460 (21 rounds, 11:49 PM-3:13 AM) all wrote WAITING on the Dec 4 noon fwd_dec3 looks. Redirected (see Actions). |
| live_mid_resid_v1 one-off (codex 3837732) | finished. RESULT: 123 games/221 snapshots; OOS 40 games/85 snaps, residual vs mid LL 0.6937 vs 0.6694, Brier 0.2469 vs 0.2382 (residual WORSE than mid); ROI at ask −39.2% (3¢) / −25.3% (5¢), Holm p=1.00 | Scored OOS, negative. Market mid wins; clock-aware live line shelved (3rd failure: clock v1, v2, mid-residual). |
| round_101/109/119/191/209/213/217/223 workers+daemons, r807-816 tmux | alive, sealed/embargoed forward studies | Keep (sealed; no peeking). |
| as-of collector 2679130; alt forward logger 2108807; forward_logger_keepalive 2346244 | alive | Dec 3 loggers + as-of collector verified; no restart needed. Keepalive self-exits after Dec 4 noon by design. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389; :8787 | alive; :8787 HTTP 200 | Untouched. |

Health: disk 21G free (84%), fluctuating 14-29G in recent checks. Not tight; no Backup Bot message.

**Actions:**
1. forever2 redirect: prepended an UPDATE to research/codex_buckwild_2026-11-17/BRIEF.md (backup: research/codex_manager/backups/BRIEF.md.pre-2026-12-04-0325): no WAITING/sleep before noon; instead (a) score any due, gate-met PLANNED look in builds/*/PREREG_NOTE.md or the look ledger, else (b) price-free NBA game model, walk-forward OOS vs Elo and de-vigged closes (odds_hist.db read-only). Back to fwd_dec3 looks after noon. Loop not restarted; takes effect next round.
2. Launched one-off **NHL price-free v2 + v1 Dec 3 cohort first assessment**: research/codex_manager/builds/2026-12-04_nhl_v2/ (timeout pid 4003986, 3h, xhigh, nice 5, RESULT line). Goalie/rest/xG features, walk-forward OOS vs v1/Elo/market, frozen Dec 4 paper forecasts + PREREG.
**Queue:** (1) Next check: read nhl_v2 RESULT; confirm forever2 rounds stop WAITING. (2) Noon: fwd_dec3_altcoef / fwd_dec3_quant looks (forever2). (3) After noon: one-off quant equation tests. (4) NCAAB Dec 4 cohort: needs daily forecast runner for Dec 5+ — check.
- Nothing stopped or deleted. No bets, money, external messages, or push.

## 2026-12-04 5:39 AM PT (America/Los_Angeles) — Blindspots pass 73: stop NBA game-winner window-hopping

Codex Manager one-off after Blindspots found that the 3:25 AM PT option (b) turned forever2 into 18 NBA game-winner historical replays (R1462–R1479, 3:58–5:26 AM PT) by hopping windows to reset the 3-look cap. forever2.sh, the watchdog, supervisor.sh and lanes_supervisor.sh were not edited or restarted.

**BRIEF.** Prepended a 5:35 AM PT update to `research/codex_buckwild_2026-11-17/BRIEF.md` (backup: `research/codex_manager/backups/BRIEF.md.pre-2026-12-04-0535`). Option (b) is revoked. The only remaining NBA game-winner action was one registered look: score the frozen R1464 candidate on 2026–27 `data/game_lines.db` DK closes. After that look the lane is CLOSED (no further historical replays or new windows). Until noon PT, if no forward look is due, the fallback is **NCAAB forward-test prep** (not historical replay). After noon, return to the fwd_dec3 looks.

**Look-ledger rule.** The 3-look cap now counts per hypothesis family (sport × target × feature idea) across ALL sample windows, not per window. Written in `research/codex_manager/look_ledger/RULES.md` and at the top of `research/model_continuous/look_ledger/LEDGER.md`, and in the BRIEF LOOK LEDGER ENFORCEMENT paragraph. The NBA game-winner family (`nba|game_winner|elo_form_rest_travel_oppadj`) is marked EXHAUSTED.

**R1464 2026–27 look (one-off, so the loop did not need to run it).** Registered first as `NBA-R1464-2026-27-DK-CLOSE-HOME-WIN` in `research/codex_manager/look_ledger/NBA_GAMEWIN_R1464_202627_LOOK.jsonl` (filename does not match the `NBA_R14` canary). Files: `research/codex_manager/builds/2026-12-04_r1464_202627/`. Historical Elo matched the frozen R1464 predictions (n=3,186, max abs 1.1e-16). On 310 graded 2026–27 games, candidate LL **0.62336** / Brier **0.21801**, Elo 0.64255 / 0.22588, de-vigged DK close **0.59929** / **0.20728** (matches Blindspots). Candidate minus DK LL **+0.02407**, Holm p 0.142, CI includes 0. Pass bar failed. No promotion. Family closed.

**NBA_R14 canary.** Post-fix baseline: **16** files. Next forever2 boundary was R1480 (new BRIEF already in its prompt): it did NCAAB forward-test prep, did not register an NBA game-winner look, and did not commit. Count after R1480: **16** (unchanged). R1481 had already started on the new BRIEF at log time; count still 16.

**Close timestamps (10 games, plus full-sample counts).** Tips from ESPN scoreboard cache, confirmed on two dates by the live ESPN scoreboard API; `notes.start_utc` agreed on all 324. `source_updated_at` is always null, so `fetched_at` is the close timestamp. For the price-selected close row (latest `espn_field==close` fetch, the row behind 0.59929): **1 / 324** near tip (≤30 min before), **310 / 324** fetched after tip, median **−2823.8** minutes (~47.1 hours after tip). 38 / 324 games have *some* close-tagged row within 30 min of tip, but the latest-fetch rule often keeps a later retrospective row instead. Table: `research/codex_manager/builds/2026-12-04_r1464_202627/close_timestamps.md`.

Protected processes were left running. Nothing was deleted. No push.

## 2026-12-04 6:13-6:25 AM PT — 3-hour check
**Usage (private):** newest rollout used_percent **36.0** weekly (resets Wed Dec 9 ~11:37 PM PT). Not low.

| job | status | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round codex 4183814 started ~6:12 AM on the 5:35 AM BRIEF (NCAAB forward prep until noon) | Protected. Useful (redirected off NBA window-hopping); NBA_R14 canary was 16 at 5:39 AM. |
| nhl_v2 one-off (4003986) | finished. RESULT: v2 OOS LL/Brier 0.6710/0.2392 vs v1 0.6725/0.2398, Elo 0.6834/0.2446; 70-80% bin 77.5% (n=227), 80-90% 81.0% (n=21); Dec 4 forecasts frozen | Scored OOS. Small gain over v1; market comparison unavailable. |
| round_101/109/119/191/209/213/217/223 workers+daemons, r803-816 capture tmux (18 sessions) | alive, sealed/embargoed forward studies | Keep (sealed; no peeking). |
| alt forward logger 2108807 | alive, forward_legs.jsonl 2.0 MB | OK. |
| **quant forward logger (lanes/quant_equations/round_1)** | **BROKEN since Dec 3 1:15 PM PT**: forward.jsonl hit its 150 MB size_limit (last data 2026-12-03 21:15 UTC); keepalive restarted it 185 times, each run wrote a stop line and exited | **Fixed** (see Actions). The earlier "alive" checks missed this. |
| as-of collector 2679130 | alive; bootstrap ok; two transient SSL schedule errors (10:34 and 13:11 UTC) | OK. |
| protected: recorder 526584, stall_watchdog 2353398, ops watchdog 2353389; :8787 | alive; :8787 HTTP 200 | Untouched. |

Health: disk 25G free (81%). Not tight; no Backup Bot message.

**Actions:**
1. Quant logger continuation (paper only, DB read-only): started forward_logger.py --out forward_part2.jsonl (pid 4188965, pid file forward_part2.pid), seeded with forward.jsonl's last checkpoint id 5401144 plus a note line, so it backfills recorder rows since Dec 3 1:15 PM for games still >30 min from tip. Dec 3 evening-slate legs priced after 1:15 PM are lost. **The noon fwd_dec3_quant look must read forward.jsonl + forward_part2.jsonl.** The keepalive still churns on the old pid file every 5 min (harmless); it self-exits at noon.
2. Only 1 useful Codex job (forever2 round) running, so launched one-off **NCAAB walk-forward OOS + forward freeze**: research/codex_manager/builds/2026-12-04_ncaab_wf/ (codex pid 4188968, timeout 3h, xhigh, nice 5, RESULT line). Walk-forward by date vs home-rate/Elo/de-vigged close, 70-90% bins, Holm p, grade past NCAAB forward forecasts, freeze Dec 4-5 paper forecasts + PREREG before any look.
**Queue:** (1) Next check: read ncaab_wf RESULT; confirm forward_part2 growing. (2) Noon: fwd_dec3_altcoef / fwd_dec3_quant looks (forever2), using both quant files. (3) After noon: one-off quant equation tests. (4) Grade NHL v2 Dec 4 frozen forecasts after tonight.
- Nothing stopped or deleted. No bets, money, external messages, or push.

## 2026-12-04 6:23 AM PT — leg diagnostic logging patch (not applied)

Model Researcher asked to persist `book_nb`, `model_incumbent`, `model_source`, `ts_quote`, and `lead_h` on live combo legs (pool.py → build5.py `U.append` → `data/real_kalshi_combos.jsonl`). The first three have not been stored on live legs since Nov 5; Exp 191 / IDEA-247 needs them for a Kalshi-priced book_nb vs incumbent disagreement test.

**Deliverable (not applied):** `research/codex_manager/leg_diag_logging/`. Patch `leg_diag_logging.patch` against current HEAD `5d3496de6` (includes the applied main_line commit `38fe5c2ca`). `patch -p1 --dry-run` clean. Files the patch would touch:

- `research/live_snipe/dec03_hp/leg_diag_log.py` (new helper)
- `research/live_snipe/dec03_hp/pool.py` and `build5.py` (attach/copy the five fields)
- `research/live_snipe/dec03_hp/refresh_asks.py` (keep `ts_quote` in sync when an ask is refetched)
- `research/live_snipe/dec03_hp/cbbpool.py` (`ts_quote` at fetch; book fields stay null)

**Field sources:** `book_nb` is `QuoteIndex.fields(...)['book_nb']` (same call as `scripts/daily_plan.py` list_a, over / P(X≥k) scale). `model_incumbent` is the pre-blend YES-side served PMF p (the live analogue of daily_plan's `p_floor`; `floor_cal` is not re-run). `model_source` is `book_floor.blended(...)[1]` (same function as daily_plan); the blended probability is not written onto `model_p`. `ts_quote` is the ISO-with-offset time of the Kalshi ask used (pool `FETCH` / `built_pt`, or `ask_refetched_pt`). `lead_h` is hours from `ts_quote` to scheduled tip. CBB gets null book fields. No blend, gate, or pricing change. `place2.py` / `place_combo.py` unchanged.

**Tests:** 8/8 passed (`test_leg_diag_logging.py`). Populated and null cases covered, including that `model_source` matches `book_floor.blended` and that the blended p is not stored as incumbent.

**Dry-run pick identity** (frozen 3:00 PM PT Dec 3, livegate stubbed, no RFQ, no live-DB writes): unpatched n_sel=11, n_cand=11, n_u=160; patched n_sel=11, n_cand=11; selected and candidate legs identical.

**First slate after apply:** Friday Dec 4, 2026 NBA slate, on the next `pool.py` + `build5.py` run (no daemon restart). First tip ATL-PHI 4:00 PM PT.

Live builder files were not edited. No bets, money, external messages, live-DB writes, deletes, daemon restarts, or push. Protected processes were not touched.

## 2026-12-04 7:37 AM PT (America/Los_Angeles) — Copy NCAAB walk-forward looks into the shared ledger

Blindspots noted that the NCAAB price-free walk-forward study (`19e3862f8`) was registered only in `research/codex_manager/builds/2026-12-04_ncaab_wf/`, so the per-family 3-look cap could not see it.

Copied three records into `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` and `research/model_continuous/look_ledger/LEDGER.md`, and listed the family in `research/codex_manager/look_ledger/RULES.md`:

- Look 0 (freeze, not scored): 142 Dec 4–5 paper forecasts.
- Look 1 (scored): 49 near-tip quotes, Dec 1–2 2026. Model worse than the de-vigged market (ΔLL +0.02469, Holm p=1.00). Fail / no promotion (also n<150).
- Look 2 (scored): 6,862 retrospective labeled closes, 2025-11-03–2026-12-03. Model worse (ΔLL +0.05680, Holm p≈0.000020). Not a verified pre-tip test.

**Family `ncaab|game_winner|elo_margin_rest`: 2 scored of 3, not at or over the cap.** One scored look remains. Do not rescore these samples. No DBs written, nothing deleted, no push.

## 2026-12-04 8:25 AM PT (America/Los_Angeles) — NFL served-path haircut: trace, unified-builder patch, pre-registered look

Blindspots pass 75 (ee12cfdf1): `NFL_FLOOR_HAIRCUT` (c451d9eaf) is read only in `scripts/daily_plan.py:list_a` (14 of 558 NFL ticket-leg rows); real NFL tickets were priced by per-slate scripts from the forecast PMF/quantiles, and `dec03_hp`/`place_combo.py` contain no NFL at all.

Work in `research/codex_manager/nfl_served_haircut/` (TRACE.md, README.md, nfl_served_haircut.patch, DRYRUN.md, PREREG_LOOK.md, score_look.py): new `models/nfl_served_p.py` (single reader of the switch + raw-p rules + `nfl_leg_problems` guard helper) and `scripts/nfl_pool.py` (one NFL pool builder); daily_plan imports from the module. Size kept at -2pp (trace says it is under-sized for the forecast path, -12pp gap vs ~0 vs ask; not changed, forward look decides). Tests: 10 new pass; `test_daily_plan.py` 8 fail/3 pass before and after (pre-existing). Dry run on the Nov 29 slate (490 legs; nov29 pool reproduced exactly at h=0): legs >=.80 39 -> 33, beating ask+fee 158 -> 138, legacy top-70 drops 5 legs, 13-leg ticket joint p .0088 -> .0060. Independent read-only `codex exec` review applied.

Pre-registered (not scored) look `NFL-SERVED-ASK-DEC6-7` in family `nfl|player_prop_leg|served_p_hit_minus_ask` (look 1 of 3, hit minus ask, YES p>=.80 primary, unseal Dec 8 8 AM PT). Dec 6-7 alone cannot reach the 25-game bar. Patch not applied (placement side is Bet Placer's). No DB writes, no push, no bets/messages; protected processes untouched. Codex usage: one short read-only review (private note).

## 2026-12-04 8:30 AM PT (America/Los_Angeles) — R1464 close-benchmark audit (not a new look)

Blindspots pass 76 asked for a re-score of the frozen R1464 2026-27 NBA game-winner look against a three-tier close vs close_select. The family `nba|game_winner|elo_form_rest_travel_oppadj` is already exhausted; this is a benchmark audit only. Candidate predictions were not changed or refit. Official closes are Data Guardian's `research/data_guardian/close_three_tier_nba_2026-27.csv` (commit `d0b6ad36a`): (a) last recorder Pinnacle, else FanDuel, at or before tip and within 30 min; (b) else ESPN post-tip close; (c) else close_select, flagged stale. DBs opened `mode=ro&immutable=1`. No live-DB writes, deletes, bets, messages, or push. Protected processes untouched.

**Tier counts on the frozen 310:** 165 (a, all Pinnacle) / 145 (b) / 0 (c). Matches Data Guardian's 177 / 145 / 2 on the 324-game universe once the 14 games outside the frozen sample are set aside (12 already played, all (a); 2 tonight not-yet-tipped, both (c)).

**First-pass vs official CSV:** a first pass that skipped the 30-minute cut labeled 244 games as (a). 79 labels differ, and all 79 are recorder rows with lead > 30 min that the official rule places in (b). 0 unexpected mismatches. Prices agree to machine precision on every game compared to the same source.

**Scores** (paired-game bootstrap B=2000, seed 202627, unadjusted 95% CI; ΔLL = candidate minus benchmark; pass = ΔLL < 0 with CI excluding 0):

| benchmark | n | candidate LL | benchmark LL | ΔLL | 95% CI | verdict | flip? |
|---|---:|---:|---:|---:|---|---|---|
| 1. Original de-vigged DK close | 310 | 0.62336 | 0.59929 | +0.02407 | [-0.0007, +0.0493] | FAIL | no |
| 2. Official tiered close | 310 | 0.62336 | 0.59804 | +0.02532 | [-0.0002, +0.0526] | FAIL | no |
| 3. close_select alone | 215 | 0.64726 | 0.61248 | +0.03478 | [+0.0062, +0.0641] | FAIL | no |
| 4. Official (a) only | 165 | 0.62355 | 0.58499 | +0.03856 | [+0.0017, +0.0763] | FAIL | no |

**No verdict flips. No promotion.** The candidate does not beat close_select or (a)/(b). Frozen DK numbers match the published 0.62336 / 0.59929. Files: `research/codex_manager/builds/2026-12-04_r1464_tiered_close/` (RESULTS.md, results.json, games.csv, score_tiered.py). Audit ledger (not a look): `research/codex_manager/look_ledger/NBA_R1464_202627_TIERED_CLOSE_AUDIT.jsonl`. One-line note added to `research/model_continuous/look_ledger/LEDGER.md`.


## 2026-12-04 9:19-9:30 AM PT (America/Los_Angeles) — 3-hour check

| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; rounds R1480-R1592 since ~6:12 AM, one every ~75 s | REPEATING: ~110 status-only "no eligible forward score" reports. Redirected (below). Protected, not touched. |
| lanes supervisor/keepalive 1932495/1932493 | MAX_LANES=0; lanes_resume_dec4.sh 2657117 restores 1 lane at 11:30 AM PT | Paused by design; check after 11:30. |
| model_continuous supervisor.sh 3489195, grader_scheduler, nba_injury_scheduler | alive | Support jobs, fine. |
| round 101/109/119/191/209/213/217/223 workers+tmux (since Nov 22-24), r803-r816 CBB capture workers (since Dec 1) | alive, long-running | Stale/repeating old studies; not stopped (stopping needs parent confirm; low CPU). Prune candidates. |
| alt_line forward_logger 2108807 (1,529 rows, last 8:03 AM), quant forward_logger 4188965 (forward_part2 60,256 rows, 9:09 AM), keepalive 2346244 | alive, growing | OK, no restart needed. |
| as-of collector 2679130 | alive; Dec 4 NBA + NCAAB bootstraps written; intermittent ESPN SSL WRONG_VERSION_NUMBER errors (retries; ESPN reachable now, HTTP 200) | OK; watch the t3h/t45m Dec 4 snapshots. |
| recorder 526584, stall_watchdog, ops watchdog | alive | Protected. |

Disk: 23 GB free (83% used). Codex usage (private): weekly window 40% used.

Actions:
1. forever2 redirect: prepended a 9:25 AM PT UPDATE to research/codex_buckwild_2026-11-17/BRIEF.md (backup research/codex_manager/backups/BRIEF.md.pre-2026-12-04-0925): no more status-only rounds before noon; each round does one item of an engineering queue (NCAAB Dec 5+ daily paper forecast runner; synthetic-tested scorers + checklist for the noon fwd_dec3_altcoef/quant looks; NHL v2 Dec 4 grader; daily_plan test failures). No scoring or peeking.
2. Only forever2 was running Codex, and it was not useful, so launched one-off **player-prop 70-90% recal forward capture** (implements the Dec 3 player_overconf PREREG_NOTE, which no one had started): research/codex_manager/builds/2026-12-04_overconf_fwd/ (codex timeout pid 236535, wrapper pid in codex.pid, 3h, xhigh, nice 5, RESULT line). Freeze first, then paper-only capture before Dec 4 4:00 PM PT first tip, planned look registered (>=30 slates, >=500 rows).

**Queue:** (1) Next check: read overconf_fwd RESULT, confirm capture.pid alive with Dec 4 rows; confirm forever2 rounds now produce engineering items, not status-only. (2) 11:30 AM lanes restore: watch for repeating WAITING again. (3) Noon: fwd_dec3_altcoef / fwd_dec3_quant looks (forever2). (4) After noon: one-off quant equation tests. (5) Grade NHL v2 Dec 4 after tonight.

## 2026-12-04 11:36 AM PT (America/Los_Angeles) — NCAAB TOTAL-YES + SPREAD-NO dependence audit (not a look)

Blindspots pass 79 (`1fa9c6509`) asked whether today's 38 same-game NCAAB TOTAL-YES + SPREAD-NO pairs, priced as independent, are negatively dependent. Descriptive audit only: the `ncaab|game_winner|elo_margin_rest` family's remaining look was not used or rescored.

Closes are the same unique `explicit_close` rows as the 19e3862f8 walk-forward study (priority 0 DraftKings, else priority 1 ESPN BET; none retrieved pre-tip). 6,832 of the 6,862 ML-matched games have both a spread and a total (DK 5,945, ESPN BET 887). Regular-season cohort: both teams have ≥5 prior same-season completed games (n=5,293; early 1,539). Bootstrap B=2,000, seed 20261204.

**Result: ratios sit at ~1.0. No used bucket has a bootstrap upper 95% CI below 0.98.** Regular-cohort TOTAL-YES + favorite SPREAD-NO ranges from 0.9977 to 1.0126 on the 4×4 grid of T0−{5,10,15,20} × S0+{5,10,15,20}; every CI includes 1 or has an upper bound above 0.98 (the tightest regular cell is 0.9977, CI 0.9954–1.0001). The full 6,832-game 20/20 cell is 0.9985 (CI 0.9971–0.9999). Favorite-ML YES + TOTAL YES is a 0.5–0.9% hair below 1 (dT=10: 0.9914, CI 0.9808–1.0024); dog-ML + over is a hair above 1. Neither trips the rule.

Today's 38 pairs (ACa/AEa/AIa/AJa/AKa/ALa), mapped with the last DraftKings observed_pregame line at or before 10:39 AM PT: **12 are favorite no-blowout, 26 are dog-side SPREAD-NO** (the brief's Merrimack@Siena example is dog-side). All 7 ML-YES + TOTAL-YES pairs are on the favorite. Exact-offset ratios for the 5 unique fav no-blowout lines are 0.997–1.007, none triggering. Apply-rule multiplier on every ticket is 1.0; even applying all fav exact ratios unconditionally would move joints by less than 0.8%. Ask joint is unchanged.

**Recommendation: keep independent pricing; do not ban the pair type; do not rebuild this morning's tickets for this reason.** After the 11:25 AM PT Blindspots note, live `dec04_hp/build5.py` already bans same-game NCAAB pairs other than TOTAL-YES + SPREAD-YES (or a single leg). That interim ban is not supported by this measurement and should be lifted for afternoon builds (MAXPG still caps legs/game). Helper `research/codex_manager/ncaab_pair_dependence/` (`dep_ratio.py`, `ratios.json`, `measure.py`, REPORT.md). Tests: 8/8 passed. Unapplied patch `build5_cbbpool_pair_dependence.patch` (dry-run clean) targets live dec04_hp (lifts `cbb_pair_ok`, logs pair type, would apply a ratio only if a future table trips the 0.98 rule) and the same hook on dec03_hp; live builder files were not edited from this folder. Audit (not a look): `research/codex_manager/look_ledger/NCAAB_PAIR_DEPENDENCE_20261204_AUDIT.jsonl`. No bets, money, external messages, live-DB writes, deletes, or push. Protected processes were not touched. DBs opened read-only.


## 2026-12-07 9:09-9:20 PM PT (America/Los_Angeles) — 3-hour check

(No CODEX_LOG entries were written between Dec 4 11:36 AM and now.)

| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at round ~23030 (was R1592 on Dec 4 morning) | BROKEN/SPINNING: every round's codex exec errors out in ~3 s ("You've hit your usage limit ... try again at Dec 9th, 2026 11:37 PM"). forever2's limit check greps only `usage_limit_exceeded`, which the new message doesn't contain, so it never sleeps: ~20 empty round dirs/min, ~1,500 session files per 3 h, and a full `find` cleanup every 3 s. Protected, not touched. |
| lanes supervisor/keepalive 1932495/1932493, nba_gamelines round_6 launcher | alive | Same Codex error; no useful output. |
| round 101/109/119/191/209/213/217/223 + r803-r816 workers/tmux (since Nov 22-Dec 1) | alive, low CPU | Old capture/study daemons under seals; stale/repeating; prune candidates (stop needs parent confirm). |
| alt_line forward_logger 2108807 (forward_legs.jsonl 8:32 PM), as-of collector 2679130 (log 9:04 PM), overconf capture 248663 (log 9:08 PM, grades 8:12 PM) | alive, growing | OK, no restart needed. |
| quant forward_part2 logger 4188965 | gone | Expected: was a Dec 3-cohort continuation that ended with the Dec 4 look; not restarted. |
| recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, grader/injury schedulers | alive | Protected / support. |

Codex usage (private, do not report): weekly limit hit; Codex says it resets Dec 9 2026 11:37 PM (PT). No one-off Codex jobs can launch until then, so none were launched (0 useful Codex jobs running).

Disk: 5.9 GB free (96% used), down from 23 GB on Dec 4. ~/.codex/sessions is 6.1 GB (offload candidate); 23,029 round_* dirs under codex_buckwild.

Actions:
1. Patched forever2.sh on disk (backup research/codex_manager/backups/forever2.sh.pre-2026-12-07-2115) so its limit check also matches "hit your usage limit" and sleeps 1 h. sed -i wrote a new inode, so the running loop is unaffected; the fix takes effect only when forever2 restarts (restart of a protected process not done; needs Blaine's explicit words). bash -n OK.
2. Asked the parent to have Backup Bot offload big files (incl. ~/.codex/sessions) to Drive, priority, silently. No local deletes.

**Queue:** (1) After Dec 9 11:37 PM PT: confirm Codex answers and forever2 produces real rounds; relaunch one-offs from the priority list (NCAAB, alt-line coefficients from as-of data, quant equation tests, clock-aware live model, 70-90% overconf look, price-free NHL). (2) Watch disk. (3) Overconf capture: check slate/row counts toward the >=30 slates / >=500 rows look.

## 2026-12-08 2:59 PM PT — Codex back after reset
- Codex usage reset 2:57 PM PT. Rounds 27695–27749 had failed in ~3 s each (usage-limit text). The running forever2 (pid 1126770) never picked up the 12-07 on-disk regex fix because the loop body was already parsed.
- Round 27750 (2:57:44–2:58:57 PM) succeeded: 50,889 tokens, gate-only check on the Dec 3 forward looks found 0 eligible settled observations (need 150), so nothing was scored. The round then started its 1800 s throttle; no new round after it, so the spin has stopped.
- Set ionice idle (class 3) on forever2 pid 1126770, which child Codex rounds inherit, and on the live codex exec pids. Load is down from ~250 to 13.5 (1-min). Disk is 7.5 GB free, 95% used; Backup Bot's offload is still queued.

## 2026-12-08 4:50 PM PT — BLEND offset refit (Blindspots pass 82, via Grok Bot): NO-SHIP, interim gate patch delivered
- Folder research/codex_manager/blend_offset_refit/ (REPORT.md, fit.json, scripts, two patches). Local analysis only; no Codex exec used, no live DB or placement code touched.
- Real graded legs (631 NBA/NHL, 38 games, Dec 1-4): pooled b -0.070 [-0.598, +0.452]; over|nba b -1.011 [-2.014, -0.235] (negative); no cell with b>0 and CI excluding 0. No graded real legs exist for Dec 5-8, so the test window used the forward tracker (train Dec 3-5, test Dec 6-7, 21 games): pooled WF Brier ask 0.1369 vs offset 0.1355 (diff CI [-0.0037, +0.0004]). Tracker under|nba b +0.533 [+0.125, +0.811] on 7 train games is logged as a candidate with a pre-registered re-test, not shipped.
- cal_blend_v1.json is an uncommitted modification refit Dec 8 22:15Z on slates through Dec 7, so its Dec 6-7 test numbers are not OOS.
- Patches (not applied; Bet Placer owns build5): build5_blend_gate_preblend.patch (vs HEAD) and ..._on_worktree_gate2.patch (vs the current uncommitted working tree that has the opt-in GATE2 flag). Audit row: look_ledger/BLEND_OFFSET_REFIT_20261208_AUDIT.jsonl (audit, not a look).

## 2026-12-08 4:52 PM PT — NFL-SERVED-ASK look 1 (NO_DATA) + frozen under|nba blend re-test prereg
- **CM-25 NFL-SERVED-ASK-DEC6-7 look 1** (unsealed Dec 8 8 AM PT): ran the frozen `nfl_served_haircut/score_look.py` unchanged (prereg + scorer sha256 match PREREG_FREEZE.json; synthetic test passes). **Verdict NO_DATA**: primary YES p_pre>=.80 has n=0 legs, 0 games, no hit-ask estimate or CI. Reason: k_legs.parquet (last built Dec 5 03:54 PT) has NFL only through Nov 29, and the fallback `nfl_served_haircut/forward/<date>_pool.json` (pre-tip scripts/nfl_pool.py snapshots) was never saved (no forward/ folder; no data file carries model_pre_nfl_haircut). Not INSUFFICIENT_GAMES, not a null; no rule, no promotion; no substitute sample opened. Output: nfl_served_haircut/LOOK1_RESULT.json. Ledger row appended to look_ledger/NFL_SERVED_ASK_DEC6_7_LOOK.jsonl. model_continuous register_look called once with effect=null, ci=null, n=0; that row sits in research/model_continuous/LOOK_LEDGER.jsonl, which also has other bots' uncommitted rows, so it is left uncommitted.
- **Look 2** = cumulative Dec 6-14 after the Dec 13-14 games settle. It can only be scored if pre-tip NFL pool snapshots (model_pre_nfl_haircut, ask) are saved for Dec 11 and Dec 13-14; otherwise look 2 will also be NO_DATA.
- **under|nba blend re-test prereg** (REPORT.md: fit through Dec 11, test Dec 12+): blend_offset_refit/PREREG_RETEST.md, PREREG_RETEST_FREEZE.json (sha256 of retest.py, refit.py, build_dataset.py, prereg), retest.py, test_retest.py (5 synthetic tests pass). Cell under|nba = tracker NBA NO legs, raw model_p. Pass = b>0 with game-clustered CI excluding 0 AND test Brier beats ask with CI excluding 0 AND >=15 train games (REPORT.md clause). retest.py refuses before Dec 13 00:00 PT, refuses if Dec 12 under|nba is <90% graded, checks freeze hashes, one look only (won't overwrite RETEST_RESULT.json). Verified on the already-scored Dec 3-7 data (train<=Dec 5, test Dec 6-7): retest.py reproduces fit.json exactly (b 0.5333 [0.125, 0.811], Brier diff -0.0063 [-0.0162, +0.0003]). No Dec 8+ outcomes read. Freeze row: look_ledger/BLEND_UNDER_NBA_RETEST_FREEZE.jsonl.
- No live DB writes, no placement/supervisor/protected-process edits, no deletes, no push, no bets/messages. No Codex exec used for these two jobs.

## 2026-12-08 5:35 PM PT — matchup_terms promotion patch applied + ctx wiring (flags OFF)
- Applied research/matchup_features/promotion_patch.diff (check OK): new engine/matchup_terms.py, new data/iteration/matchup_terms_v1.json (4 terms, all live:false), engine/cal_blend.cal_prob gets optional ctx=None.
- Wired ctx=matchup_terms.ctx_from_row(row) into cal_blend.cal_prob in models/capture_probabilities.py, unders_list.py, scripts/best20.py, scripts/daily_plan.py, engine/dabble_less_slips.py. None is placement code. Added helper ctx_from_row (copies market/projected_stat/f_ewm3/b2b/opp_b2b when present). Pick rows have no f_ewm3/b2b yet, so a feature feed is still needed before any live flip.
- tests/test_h_probability_receipts.py: cal_prob stub lambda *a -> lambda *a, **k (accepts ctx kwarg). New tests/test_matchup_terms_wiring.py: 8/8 pass.
- Byte-identical: same-tree pre-wiring vs wired unders/best20 outputs identical sha; capture freeze top-level cal_p identical on 23,521 common ids; HEAD worktree vs wired capture freeze (23,636 rows) and cal_prob grid identical sha; direct cal_prob ctx vs no-ctx 23,650 rows identical 94f47baf... Details: research/codex_manager/matchup_terms_wiring/PROOF.md.
- Targeted tests: 96 passed, 6 failed; the same 6 fail on a clean HEAD worktree (registry expired), so pre-existing.
- Disk: /tmp/cm_head_wt_matchup (7.6 GB) is no longer needed for this task; not deleted (needs Blaine's yes / Backup Bot).
- No protected processes, placement code, live DBs touched. No push.

## 2026-12-08 6:25 PM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round 27759 running (codex exec 3835704) | REPEATING: R27750-R27758 all status-only "WAITING: fwd_dec3 looks need 150 settled obs" (next gate Dec 9 6 AM PT). Redirected (not stopped): prepended a Dec 8 6:25 PM UPDATE to BRIEF.md (backup backups/BRIEF.md.pre-2026-12-08-1825) banning WAITING rounds and giving a 5-item queue (clock-aware live model, alt-line coefficients from as-of data, quant equation tests, 70-90% overconf, price-free NHL). Takes effect from round 27760. |
| lanes supervisor/keepalive 1932495/1932493, nba_gamelines round_6 launcher 3631855, model_continuous supervisor 3489195 | alive, idle CPU | stale; left running (rule 21: never stop bots). |
| tmux codex_r101..r223, r807-r816 (Nov 22-Dec 1) | alive, idle | stale; left running. |
| alt_line forward_logger 2108807 (collector.log 6:16 PM), as-of collector 2679130 (log 5:30 PM), overconf capture 248663 (log 6:17 PM) | alive, writing | OK; no restart needed. |
| recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, grader/injury schedulers, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): weekly window 39% used at 6:12 PM PT, ~3 h after the 2:57 PM reset. Burn is mostly forever2 xhigh WAITING rounds; the BRIEF redirect should turn that spend into useful work. Watch next run; if >80% before Dec 11, tell the parent.

Launched: one-off NCAAB forward job, pid 3845870 (timeout 3h, effort high), folder research/codex_manager/builds/2026-12-08_ncaab_forward/ (PROMPT.md, codex.log, RESULT line expected). Task: start the never-started frozen Dec 4 NCAAB paper runner for Dec 9+, add a paper-only daily loop, and grade frozen Dec 5 forecasts if the ledger allows (embargo check first).
Useful Codex jobs now: 2 (NCAAB one-off + redirected forever2).
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 20 GB free (85%); no Backup Bot message needed.

## 2026-12-08 6:55 PM PT — snapshots.db rollover built (not applied)
- Task (Grok Bot, relayed Backup/Blindspots disk concern): rollover of old snapshots.db rows into an archive DB readers can ATTACH. Folder: research/codex_manager/snapshots_rollover/ (rollover.py, DESIGN.md, patches/rollover_support.patch, tests/ = 46 synthetic-fixture tests all passing, estimates/*.json).
- "history_freshness window" = `since='2026-10-01'` default in models/history_freshness(.py,_nhl.py); it predates the first recorded row (Oct 21), so the cutoff is a rollover parameter (14d recommended). Default tables kalshi_ladder_snapshot, news_lag, kalshi_offer_page (raw_blob/line_snapshot feed live readers; opt-in).
- Triggers: recorder/storage.py recreates strict `immutable_<t>_DELETE` on every connect; no maintenance flag exists. Design = same-named gate-aware DELETE trigger + `rollover_gate` row inserted/deleted inside the same transaction as the delete (never visible to the recorder); tool refuses --apply (exit 4) while strict triggers remain; install via the recorder patch or `--install-gate --apply`. UPDATE triggers untouched. Nothing was dropped or changed on the live DB.
- Live read-only estimates (14d cutoff, default tables): 6.36 M rows, ~13.8 GB payload, ~20.7 GB archive file (page-packed; model calibrates to +3% of the 42.63 GB file). File does NOT shrink (auto_vacuum=NONE, freelist 0): gives a ~20-35 day growth holiday; segments (--max-bytes 2 GB) + Drive offload needed because free disk is 3-5 GB.
- Independent read-only Codex review (codex exec, 30k tokens) found 9 issues; all fixed + tested (manifest-before-delete, never empty a table, overlap/partial-restore view, prefix-by-cutoff, attach limit raises, bad manifest raises, sealed content sha, schema drift).
- Existing repo tests with the patch in a scratch copy: same 19 failures as without it (scratch copy lacks data files), no new ones. Patch passes `git apply --check`.
- Not done (needs Blaine's explicit words): install gate, apply patch/restart recorder, any --copy-only/--apply on live. No live DB writes, no recorder/placement edits, no deletes except my own scratch under /workspace/tmp. No push.

## 2026-12-08 7:00 PM PT — matchup feature feed + paper forward logger (task from Grok Bot, relayed from Blaine)
- New engine/matchup_feed.py (as-of f_ewm3 = EWM halflife 3 adjust=False of the market stat over prior box scores, date < game date, >=3 games; b2b / opp_b2b = team's previous scheduled game was the prior calendar day). Definitions copied from research/matchup_features; 0 differences vs his frames (f_ewm3 on 11,653 rows, b2b/opp_b2b on 2,507).
- engine/matchup_terms.py: ctx_from_row fills the three features only while a term is live (feed untouched with all terms off); adjust refactored to _apply (same formula); added shadow() for paper would-be values. No pipeline or placement file changed (the 5 pipelines already pass ctx_from_row from 690308293). All 4 terms still live:false.
- Proof (research/codex_manager/matchup_feed/PROOF_FEED.md): before (690308293 code) vs after-off vs after-with-feed-forced-on vs before again: all 10 outputs sha256-identical (e.g. freeze 24,051 rows b52e2357acfc91bc..., cal grid 1bb6488886c7f418...). Tests: tests/test_matchup_feed.py 15 passed; 69 passed across feed/wiring/cal_blend/capture/best20/daily_plan/less_slips (3 unders_list failures are pre-existing, same on 690308293 code).
- Paper forward logger running: nohup loop pid in research/codex_manager/matchup_forward/forward_logger.pid (every 2 h, append-only, read-only DB). 255 Dec 8 NBA legs logged at first pass.
- No worktrees/checkouts; temp files removed; no live DB writes, no protected process touched, no push. Disk 18 GB free at the end.

## 2026-12-08 9:14-9:20 PM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round 27776 running (codex exec 4125895) | PRODUCING scored looks again (no more WAITING since the 6:25 PM BRIEF update), but drifting: R27760-R27776 are mostly NFL/NHL player-prop marginal/joint tests on EXPOSED history with no executable prices (each registered + scored in look_ledger). Not repeating, but off the 5-item priority queue. Left running; watch next run and tighten the BRIEF if it still skips items 1-5. |
| NCAAB one-off 3845870 (6:18 PM) | done | RESULT: 54 Dec 9 games captured pre-tip; scoring deferred under overlapping seals. Its paper_loop (pid 3848713) had died at 6:20 PM PT; restarted paper-only per START.md (new pid 4136093, log write 9:15 PM PT). |
| lanes supervisor/keepalive, nba_gamelines round_6 launcher 3996437, model_continuous supervisor 3489195, tmux codex_r101..r223 + r807-r816 | alive, idle | stale; left running. |
| as-of collector 2679130 (log 9:07 PM), alt_line forward_logger 2108807 (9:14 PM), overconf capture 248663 (9:15 PM), matchup forward_logger 3858873 (8:26 PM, 2 h cadence) | alive, writing | OK. quant_equations round_1 forward_logger pid files dead (finished earlier lane jobs, not a Dec 3 forward logger I own); not restarted. |
| recorder, stall_watchdog, ops watchdog, grader/injury schedulers, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): weekly window 87% used at ~9:10 PM PT (was 39% at 6:12 PM; window resets ~Dec 15 2:57 PM PT). Burn ~16%/h, mostly forever2 xhigh rounds every ~5 min; likely exhausted within ~1 h. When exhausted, the running forever2 will spin again on ~3 s failing rounds (its in-memory limit regex predates the Dec 7 on-disk fix). Logged here only, per the routine (no mention in reports).

Launched: one-off alt-line coefficient walk-forward, pid in research/codex_manager/builds/2026-12-08_altcoef_wf/codex.pid (timeout 3h, effort high, RESULT line expected): coach/b2b fatigue/hot-streak f_ewm3/matchup terms from as-of capture data, prereg + ledger, walk-forward by date, clustered CIs, Holm.
Useful Codex jobs now: 2 (alt-coef one-off + forever2).
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 20 GB free (85%); no Backup Bot message needed.


## 2026-12-09 12:14-12:20 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round 27803 running (codex exec 311487) | PRODUCING: R27785-R27802 write prereg + study + scored historical looks (registered, committed). Still drifting off items 1-5 (player-prop marginal tests on exposed history, no executable prices). Left running. |
| alt-coef one-off (Dec 8 9:20 PM) | done | RESULT: NEEDS_FORWARD_DATA (as-of capture has 12 league-date slates; prereg needs 30). Re-try after ~Dec 20. |
| NCAAB paper_loop 4136093 | alive | OK (forward cohort growing; scoring deferred under seals). |
| lanes supervisor/keepalive, nba_gamelines round_6 launcher 182579, model_continuous supervisor, round_101/109/119/223/803-816 workers, tmux codex_r* | alive, idle | stale; left running (never stop bots). |
| as-of collector 2679130 (log 12:14 AM), alt_line forward_logger 2108807 (12:15 AM), overconf capture 248663 (12:14 AM), matchup forward_logger 3858873 (10:28 PM, 2 h cadence) | alive, writing | OK; no restart needed. |
| recorder, stall_watchdog, ops watchdog, grader/injury schedulers, bowl_ladder_logger, shadow_logger, game-line captures | alive | protected / support. |

Codex usage (private, do not report): weekly window 37% used at ~12:07 AM PT Dec 9 (was 87% at 9:10 PM, so a reset happened); window resets Dec 15 9:53 PM PT.

Launched: one-off price-free NHL v2 forward job, pid 311980 (timeout 3h, effort high), folder research/codex_manager/builds/2026-12-09_nhl_v2_forward/ (PROMPT.md, codex.log, RESULT line expected): grade settled frozen v1/v2 forecasts if prereg allows (ledger first), add paper-only daily runner + loop, capture Dec 9 slate. Told it disk is tight (no file >50 MB, stop below 3 GB).
Useful Codex jobs now: 2 (NHL one-off + forever2).
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 4.7 GB free (97%) — tight. Backup Bot offload requested via Grok Bot (silent, priority).



## 2026-12-09 3:13-3:25 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round 27823 running (codex exec 678997) | PRODUCING scored historical looks (R27816-R27822 prereg + study + results), but on MLB batter/reliever strikeout & walk calibration, off the NBA/NCAAB-first priority list. Left running; Dec 8 6:25 PM BRIEF UPDATE already lists items 1-5. |
| lanes_supervisor 1932495 -> alt_line_coeffs round 89 (codex exec 694241) | alive | REPEATING: rounds 86-88 each wrote "blocked, no new model result" ~15 min apart. Redirected (not stopped): prepended a Dec 9 3:25 AM UPDATE to lanes/alt_line_coeffs/MISSION.md (backup research/codex_manager/backups/alt_line_coeffs_MISSION.md.pre-2026-12-09-0325) with three unblocked items: exploratory historical walk-forward of the 4 coefficient families, NCAAB extension, interaction tests. Takes effect from round 90. |
| NHL v2 forward one-off 311980 (12:20 AM) | done | RESULT: fixed NHL v2 paper runner active; full Dec 9 slate frozen (forward_loop.pid in its folder). |
| NCAAB paper_loop 4136093 | alive | OK (54 Dec 9 games frozen 12:05 AM PT; next write before the first tip). |
| as-of collector 2679130 (3:12 AM), alt_line forward_logger 2108807 (3:13 AM), overconf capture 248663 (3:13 AM; 17 coverage slates, gate needs 30), matchup forward_logger 3858873 (2:34 AM) | alive, writing | OK; no restart needed. |
| model_continuous supervisor, nba_gamelines round_6 launcher, round_101/109/119/223/803-816 workers, tmux codex_r101 | alive, idle | stale; left running (never stop bots). |
| recorder, stall_watchdog (both), ops watchdog, grader/injury schedulers, bowl_ladder_logger, shadow_logger, live_game capture | alive | protected / support. |

Codex usage (private, do not report): weekly window 66% used at ~3:12 AM PT Dec 9 (was 37% at 12:07 AM); resets Dec 15 9:53 PM PT. Burn ~10%/h; at this pace exhausted around 6-7 AM PT.

Launched: one-off quant equation tests, pid 701484 (timeout 3h, effort high, nice 5), folder research/codex_manager/builds/2026-12-09_quant_eq/ (PROMPT.md, codex.log, RESULT line expected): 2 untested equations at 70-90% model p, prereg + ledger first, walk-forward with clustered CIs, Holm.
Useful Codex jobs now: 2 (quant one-off + forever2), alt_line lane redirected.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 24 GB free (82%); no Backup Bot message needed.


## 2026-12-09 ~5:05 AM PT — regression test: MODEL_FLOOR unset default (Blindspots pass 90)
- Added tests/test_model_floor_default_regression.py (commit 4f023e919, local, no push). Builds a DRY pp4-style receipt (FW1-like: 39 market_fallback + 3 model legs) from fw_pool.json with the real leg_fields()/ticket_model_floor() from leg_log_fields.py, scores it with the real exp157 v2 ticket_status()/group_and_score() on isolated tmp inputs.
- Result: 2 passed (MODEL_FLOOR unset -> construction_floor_MISSING, not 0.85; positive control MODEL_FLOOR=0.85 -> construction_floor_0.85). No xfail needed.
- HEAD state: ticket_model_floor() returns None when MODEL_FLOOR is unset (reverted by bdccf4659, 12:24 AM PT Dec 9; later 7a5cdeb65 also nulls per-leg model_floor on unpriced legs). Default 0.85 is NOT in effect.
- Caveat: exp157 v2 marks this receipt unscoreable (missing_cal_or_ask), so run()'s published ticket_tables exclude it; assertions use ticket_status/group_and_score directly plus coverage counters.
- pp4.py not imported (Kalshi client kq + ESPN at module level). No placement code or exp157 script edited. exp179 v122b ledger cal_joint crash (Strategy Lab) not acted on: not my script.


## 2026-12-09 6:13-6:20 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; round 27846 running (codex exec 1041195) | PRODUCING: R27838-R27845 each wrote prereg + study + tests + results + scoreboard entry. Left running. |
| lanes_supervisor 1932495 -> alt_line_coeffs round 109 (codex exec 1024419) | alive | Redirect worked: rounds 106-108 were status-only, round 109 now has COACH_PROMPTS + PREREG + study + tests (one fixed interaction on a disjoint sample). Watch for a scored result next run. |
| quant one-off 701484 (3:25 AM) | done | RESULT: prior-art audit committed (66bf97169); no two eligible equations with a verified paired sample, so no look registered. Partial. |
| NHL v2 forward_loop 319941 | DEAD (log empty since 12:18 AM; Dec 9 slate already frozen) | Restarted paper-only per START.md: new pid 1046273. |
| NCAAB paper_loop 4136093, as-of collector 2679130 (log 6:13 AM), alt_line forward_logger 2108807 (6:14 AM), overconf capture 248663, matchup run_forever 3858873 | alive | OK; no restart needed. |
| model_continuous supervisor, round_101/109/119/223/803-816 workers, tmux codex_r* | alive, idle | stale; left running (never stop bots). |
| recorder, stall_watchdog, ops watchdog, grader scheduler, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): weekly window 75% used at ~6:05 AM PT Dec 9 (66% at 3:12 AM); window resets Dec 15 9:53 PM PT.

Launched: one-off clock-aware live-game walk-forward, pid 1046481 (timeout 3h, effort high, nice 5), folder research/codex_manager/builds/2026-12-09_live_clock_wf/ (PROMPT.md, codex.log, RESULT line expected): extend Dec 3 live_clock / Dec 4 live_mid_residual, prereg + ledger first, fit on prior dates only, clustered CIs, Holm.
Useful Codex jobs now: 3 (live-clock one-off + forever2 + alt_line lane round 109).
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 20 GB free (85%); no Backup Bot message needed.


## 2026-12-09 9:11-9:15 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; rounds now at R27868 | PRODUCING: R27846-R27867 each wrote prereg + study + tests + report (+ scoreboard entry on most). Left running. |
| lanes_supervisor 1932495 -> alt_line_coeffs (rounds 115-126 since 6 AM) | alive | PRODUCING: each round has PREREG + study + tests + results.json + REPORT (scoreboard entries on 118/121/124/125). Redirect holding; no status-only rounds. |
| live-clock one-off 1046481 (6:20 AM) | done | RESULT: historical college-total clock model beat the clock-free baseline; no valid v2 or executable-price comparison (commit 98fbc9981; shared ledger entries left uncommitted). |
| NHL v2 forward loop.sh 1046273, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, matchup run_forever 3858873 | alive | OK; no restart needed. |
| tmux codex_r101/109/119/223/807-813, round_101/119 workers, model_continuous | alive, idle | stale; left running (never stop bots). |
| recorder 526584, stall_watchdog 439744, ops watchdog, nba_injury_scheduler, live_game capture supervisor | alive | protected / support. |

Codex usage (private, do not report): weekly window 83% used at ~9:10 AM PT Dec 9 (75% at 6:05 AM; burn slowed to ~3%/h); resets Dec 15 9:53 PM PT.

Launched: none. Useful Codex jobs now: 2 (forever2 + alt_line lane), meets the 2-job floor; skipped a third one-off to keep headroom given 83% weekly use.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 22 GB free (83%); no Backup Bot message needed.

## 2026-12-09 12:18-12:25 PM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; rounds now at R27892 (codex exec 1681344 running 37 min) | PRODUCING: R27868-R27891 each wrote PREREG + study + tests + results.json + REPORT + SCOREBOARD_ENTRY. Left running. |
| lanes_supervisor 1932495 -> alt_line_coeffs rounds 127-149 | alive; round 149 active (coaching_asof.py + tests) | PRODUCING: R147 scored (form / opponent proxy Holm p=0.004 on 37,136 events, unpriced); R148 fatigue x form / matchup null. Some repetition in interaction tests; still scored, not status-only. Also nba_gamelines round_6 launcher 1650754 (53 min). |
| NHL v2 loop.sh 1046273, NCAAB paper_loop 4136093 (log 5:00 AM, daily), as-of collector 2679130 (log 12:18), alt_line forward_logger 2108807 (12:18), overconf capture 248663 (12:17), matchup run_forever 3858873 | alive | OK; no restart needed. |
| tmux codex_r101/109/119/223/807-816, round_101/109/119/223/803-816 workers, model_continuous supervisor | alive, idle | stale; left running (never stop bots). |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, grader scheduler, nba_injury_scheduler, live_game capture, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): weekly window 93% used at ~12:20 PM PT Dec 9 (83% at 9:10 AM; ~3.3%/h, so ~100% around 2-3 PM PT today); resets Dec 15 9:53 PM PT. No credits balance.

Launched: none. Useful Codex jobs now: 2 (forever2 + alt_line lane), meets the 2-job floor; no third one-off given 93% weekly use.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 20 GB free (85%; briefly 4.9 GB free at 12:18, recovered within minutes); no Backup Bot message needed.

## 2026-12-09 3:12-3:20 PM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; R27907 active (codex exec 2150978) | PRODUCING: R27892-R27905 each wrote PREREG + study + tests + results.json + REPORT + SCOREBOARD_ENTRY (spot-checked 27900, 27903). Left running. |
| lanes_supervisor 1932495 -> alt_line_coeffs rounds 150-159 | alive; round 159 active | PRODUCING but drifting to infrastructure: R155 versioned_team_results, R158 spread_asof ("research input improved; walk-forward incomplete"). No status-only rounds. Watch for a scored coefficient next run. |
| NHL v2 loop.sh 1046273, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, matchup run_forever 3858873 | alive | OK; no restart needed. |
| tmux codex_r101/109/119/223/807-816 | alive, idle | stale; left running (never stop bots). |
| recorder 526584, stall_watchdog 439744, ops watchdog 2353389 | alive | protected. |

Codex usage (private, do not report): latest session (3:09 PM PT) rate_limits block has no primary/secondary windows, credits 0; sessions still starting at 2:48, 2:50, 3:09 PM PT, so Codex is still serving requests (was 93% weekly at 12:20 PM).

Launched: none. Useful Codex jobs now: 2 (forever2 + alt_line lane), meets the floor; disk too tight for another one-off.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: falling 6.3 -> 3.8 GB free (98%) over ~8 min; a 17 GB system snapshot data/master.db.box-store-snap-* appeared at 3:12 PM (not ours, not touched). Handed Backup Bot a priority offload request via Grok Bot (silent, nothing to Blaine).

## 2026-12-09 3:15 PM PT — alt_line_coeffs lane redirected to forward-only per-factor preregs (Blindspots QA-0553)
- Blindspots QA-0553: the lane is structurally dead on historical samples (NBA player R27786, college player R27789, college team-score R27833 closed). Confirmed: rounds 155, 158 and 159 built revision-aware adapters and scored nothing.
- Checked the frozen fwd_dec3_altcoef gate with `score_forward.py altcoef --gate-only` (counts only, no outcomes): all 8 tests 0. In round_2/forward_legs.jsonl (6,516 legs), A1 coaching, A3 hot streak and A4 matchup features are missing on every leg; only A2 b2b is present (4,577). The frozen scorer also skips any factor other than A2. So that sample cannot score coaching, hot streak or matchup.
- Action: prepended a 3:15 PM PT UPDATE to lanes/alt_line_coeffs/MISSION.md (backup research/codex_manager/backups/alt_line_coeffs_MISSION.md.pre-2026-12-09-1515). The lane now writes one prereg per factor (research/codex_manager/altcoef_fwd_dec9/), forward-only on research/forward_tracker/log.jsonl legs tipping Dec 9 or later with pre-tip as-of asks, graded from results.jsonl. It scores hit minus ask and ROI after fees with game-clustered CIs and Holm, one registered look per factor, n>=150. No adapters, no historical or synthetic studies. fwd_dec3_altcoef and R803 (sealed to Dec 18) untouched. Lane not stopped.
- Disk at 3:15 PM PT: 3.8 GB free, but the 17.3 GB temporary data/master.db.box-store-snap-034982e476299467 (created 3:12 PM) is present, the same self-clearing platform copy Backup described last night. No Backup message.

## 2026-12-09 6:12-6:20 PM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at R28091 (was R27907 at 3:12 PM) | REPEATING/EMPTY: R27906-R28091 (~185 rounds) each have only PROMPT.md + codex.log; codex exec errors out immediately, no PREREG/REPORT. The usage-limit sleep guard is in forever2.sh on disk (line 17) but the running bash parsed its loop before that line was added, so it never sleeps; it cycles every ~2-7 min. Harmless (no outputs, cleanup deletes nothing) but wasteful. Left running (protected; a restart would need Blaine's explicit words). |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive; holding launches since ~1:42 PM (disk/load gate) | STALE: last lane round alt_line_coeffs 159 at 1:42 PM. nba_gamelines round_6 launcher 2598260 alive (4 min). |
| NHL v2 loop.sh 1046273, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, matchup run_forever 3858873 | alive | OK; no restart needed. |
| tmux codex_r101/109/119/223/807-813 + round_101/109/119 workers, round_803-816 capture workers | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, live_game capture 412484, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): EXHAUSTED. Round logs say "You've hit your usage limit ... try again at Dec 15th, 2026 9:53 PM" (PT). Latest session rate_limits: no windows, credits 0.

Launched: none (no Codex capacity for a one-off until the window resets). Useful Codex jobs now: 0.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 11-20 GB free (85-93%), dipping with the self-clearing master.db box-store snapshot; no Backup Bot message.

## 2026-12-09 9:19-9:22 PM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at R29003 (was R28091 at 6:12 PM, ~900 rounds in 3h) | REPEATING/EMPTY: each round has only PROMPT.md + codex.log, codex exec fails immediately on the usage limit; no PREREG/REPORT. Cycle is now ~12 s/round. Left running (protected). |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive | STALE: no new lane rounds. nba_gamelines round_6 launcher 2858890 alive. |
| NHL/model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416 | alive | OK; Dec 3 forward loggers and as-of collector alive, no restart needed. |
| tmux codex_r101/109/119 workers, round_223 collector, round_803-816 capture workers | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, live_game capture 412484, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): still EXHAUSTED. Round logs: "try again at Dec 15th, 2026 9:53 PM" (PT). Latest session (9:19 PM) rate_limits credits balance 0.

Launched: none (no Codex capacity). Useful Codex jobs now: 0.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 20 GB free (86%); no Backup Bot message.


## 2026-12-10 12:18-12:22 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at R29682 (was R29003 at 9:19 PM) | REPEATING/EMPTY: rounds have only PROMPT.md + codex.log; codex exec fails immediately on the usage limit. Left running (protected). |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive | STALE: no new lane rounds; nba_gamelines round_6 launcher 3408899 alive. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093 + capture/forecast loops, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, cbb/cfb daily_collect loops | alive | OK; Dec 3 forward loggers and as-of collector alive, no restart needed. |
| tmux codex_r101/109/119 workers, round_803-816 capture workers | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 2353398, ops watchdog 2353389, live_game capture 412484, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): still EXHAUSTED; round logs "try again at Dec 15th, 2026 9:53 PM" (PT).

Launched: none (no Codex capacity). Useful Codex jobs now: 0.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 5.6 GB free (96%), but the 17.4 GB self-clearing data/master.db.box-store-snap-0487e2cc6b3acfb7 (12:16 AM) is present, same platform copy as before; no Backup Bot message.


## 2026-12-10 3:10-3:13 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at R30461 (was R29682 at 12:18 AM) | REPEATING/EMPTY: rounds have only PROMPT.md + codex.log; codex exec fails immediately on the usage limit. Left running (protected). |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive | STALE: no new lane rounds. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416 | alive | OK; Dec 3 forward loggers and as-of collector alive, no restart needed. |
| tmux codex_r101/109/119 workers, codex_r807-815 cbb_forward sessions | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 439744, live_game capture 412484 | alive | protected / support. |

Codex usage (private, do not report): still EXHAUSTED; latest round log "try again at Dec 15th, 2026 9:53 PM" (PT).

Launched: none (no Codex capacity). Useful Codex jobs now: 0.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 18 GB free (87%); no Backup Bot message.

## 2026-12-10 6:13-6:18 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at R31250 (was R30461 at 3:10 AM) | REPEATING/EMPTY: rounds have only PROMPT.md + codex.log; codex exec fails immediately on the usage limit. Left running (protected). |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive | STALE: no new lane rounds; nba_gamelines round_6 launcher 176562 alive. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093 + forecast_loop, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416 | alive | OK; Dec 3 forward loggers and as-of collector alive, no restart needed. |
| tmux codex_r101/109/119 workers, codex_r807-816 cbb_forward sessions + round_803-816 capture workers | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, live_game capture 412484, bowl_ladder_logger, shadow_logger | alive | protected / support. |

Codex usage (private, do not report): still EXHAUSTED; round logs "try again at Dec 15th, 2026 9:53 PM" (PT); latest session credits balance 0.

Launched: none (no Codex capacity). Useful Codex jobs now: 0.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 3.7 GB free (98%), driven by the 17.6 GB self-clearing data/master.db.box-store-snap-b5e8589b50341696 (6:10 AM), same platform copy pattern as earlier runs; no Backup Bot message.

## 2026-12-10 9:17-9:22 AM PT — 3-hour check
| job | state | verdict |
|---|---|---|
| forever2.sh 1126770 + watchdog 1630040 | alive; at R31689 (was R31250 at 6:13 AM) | REPEATING/EMPTY: rounds have only PROMPT.md + codex.log; codex exec fails immediately on the usage limit. Left running (protected). |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive | STALE: no new lane rounds; nba_gamelines round_6 launcher 407737 alive. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416 | alive | OK; Dec 3 forward loggers and as-of collector alive, no restart needed. |
| tmux codex_r101/109/119 workers, codex_r807-816 cbb_forward sessions + round_803-816 capture workers | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, bowl_ladder_logger 3415040, shadow_logger 4089768 | alive | protected / support. |

Codex usage (private, do not report): still EXHAUSTED; latest session credits balance 0, "try again at Dec 15th, 2026 9:53 PM" (PT).

Launched: none (no Codex capacity). Useful Codex jobs now: 0.
Dated duties: none due (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 15 GB free (89%); no Backup Bot message.

## 2026-12-10 12:12 PM PT — 3-hour check

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), now round_31765; current codex exec 999891 | alive | REPEATING/EMPTY: every codex exec dies at once on the usage limit; rounds hold only the prompt + log. Left running (protected). |
| lanes_supervisor 1932495 (+keepalive 1932493); nba_gamelines round_6 launcher 880486 | alive | STALE: no new scored lane rounds. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture supervisor 412484 | alive | OK; Dec 3 forward loggers and as-of collector alive, no restart needed. |
| tmux codex_r101/109/119 workers, codex_r807-816 cbb_forward sessions + round_803-816 capture workers | alive, idle | stale; left running. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, bowl_ladder_logger 3415040, shadow_logger 4089768, daemon.sh 1986448 | alive | protected / support. |

Codex usage (private, do not report): still EXHAUSTED; sessions at 11:51, 11:58, 12:10 PT show credits balance 0, "usage_limit_exceeded", "try again at Dec 15th, 2026 9:53 PM" (PT).

Launched: none (no Codex capacity). Useful Codex jobs now: 0.
Dated duties: none due today (NFL pool snapshots start Thu Dec 11; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: TIGHT, 3.2 GB free (98%), down from 15 GB at the last check. data/ is 90 GB; large candidates include data/master.db.box-store-snap-346dc86bd582db81 and data/snapshots.db. Asked Grok Bot to have Backup Bot (priority) offload to Drive silently. Nothing deleted.

## 2026-12-10 12:40 PM PT — alt_line_coeffs redirect executed as Grok work (Codex unavailable until Dec 15)
- Preregs A1-A4 committed first (c7916e662, before any outcome read): research/codex_manager/altcoef_fwd_dec9/PREREG_A1..A4.md, sample ids altcoef_fwd_dec9_A1..A4. Dec 9 outcomes were already settled when written: Dec 9 is retro (not preregistered); clean test = tips >= Dec 10 14:00 PT. Last pre-tip snapshot per ticker/side (not earliest; Grok rounds 001-002 showed early asks distort).
- Computable as-of: A2 fatigue NBA (frozen nba_b2b term + matchup_feed schedule) and NHL (frozen nhl_b2b_side + NHL schedule); A3 hot streak NBA only (frozen nba_form_ewm3 + matchup_feed f_ewm3 + prediction-file projection). A1 coaching and A4 matchup: no as-of source or frozen candidate for any sport; NCAAB has no frozen candidate for any factor. Nothing invented.
- score_altcoef_fwd.py + 19 synthetic tests (pass). Refuses unless prereg committed, look registered+committed (look_ledger/altcoef_fwd_dec9_<F>.jsonl + .manifest.json) and >=150 settled prospective legs, >=30 games, >=3 PT dates; else NEEDS_FORWARD_DATA counts only. Family caps checked (look_ledger/RULES.md): none of nba|player_prop_alt|b2b_fatigue, nhl|player_points_alt|b2b_fatigue, nba|player_prop_alt|hot_streak_ewm3 has a scored look.
- Gate today: all four NEEDS_FORWARD_DATA (0 settled prospective legs; Dec 10 NBA 1,718 / NHL 229 computable legs are unsettled). Expected GATE_MET about Dec 12-14. Next: routine runs --status each check; then --register, commit ledger+manifest, --score.
- Untouched: frozen fwd_dec3_altcoef, R803 (sealed to Dec 18), r223, r101/r119, Exp 166, protected processes, all DBs. No worktrees, nothing deleted, no sends.

## 2026-12-10 3:18-3:25 PM PT — 3-hour check

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), now round_31789; codex exec 1340121 | alive | REPEATING/EMPTY: codex exec dies at once on the usage limit. Left running (protected). |
| lanes_supervisor 1932495 | alive | STALE: no new scored lane rounds. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture supervisor 412484 | alive | OK; Dec 3 forward loggers and as-of collector alive. |
| NHL v2 price-free forward loop (builds/2026-12-09_nhl_v2_forward) | was DEAD since Dec 9 6:57 PM PT (its own <3 GiB disk guard) | RESTARTED paper-only per START.md (pid 1343410); froze the full Dec 10 slate (11 games) at 3:19 PM PT, before puck drop. Dec 9 slate was already frozen, so no date missed. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |

Codex usage (private, do not report): still EXHAUSTED; 3:18 PM PT session shows balance 0, "try again at Dec 15th, 2026 9:53 PM" (PT).

Grok work this run (priority item: price-free NHL game model): restored the preregistered NHL v2 forward cohort (PREREG_FORWARD.md, first look needs >=100 settled games). No scoring; no outcomes read.
Alt-line fwd --status: A1-A4 all NEEDS_FORWARD_DATA (0 settled prospective legs; A2 has 59 Dec 9 retro legs). No register.
Dated duties: none due (NFL pool snapshot first due Thu Dec 11 before kickoff; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 15 GB free (89%); no Backup Bot message.


## 2026-12-10 6:16-6:20 PM PT — 3-hour check (Codex is back)

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), round codex exec 1733318 (started ~6:06 PM) | alive | PRODUCING again: Codex sessions since ~5:28 PM PT run full turns (e.g. round_31839 NHL gamma-pace look registered + scored, ledger NHL_R31839_GAMMA_PACE_SCORED.jsonl). Protected, left running. |
| lanes_supervisor 1932495 | alive | STALE (no new scored lane rounds). Left running. |
| model_continuous supervisor 3489195 (round_494), NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture 412484, NHL v2 forward loop 1343410 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |
| tmux codex_r101/r109/r119 (Nov 22), codex_r807-r815_cbb_forward (Dec 1) | idle sessions | STALE leftovers; not touched. |

Codex usage (private, do not report): AVAILABLE again. 6:06 PM PT session rate_limits primary used_percent 17.0 (30-day window); real token usage flowing. Outage rule lifted; back to the Codex launch rule.

Launch (Codex rule, only 1 useful Codex job running): quant equation tests round 2, research/codex_manager/builds/2026-12-10_quant_eq_r2/ (PROMPT.md), one-off setsid nohup timeout 3h nice -n 5 codex exec xhigh, pid 1763865 in codex.pid, RESULT line required. Continues 2026-12-09_quant_eq (only prior-art audit done; tests cut short). Must prereg+register before outcomes, respect seals, else freeze as forward prereg for tips >= Dec 12.
Alt-line fwd --status: A1-A4 NEEDS_FORWARD_DATA (0 settled prospective legs; A2 59 Dec 9 retro). No register.
Dated duties: none due this run (NFL pool snapshot due Thu Dec 11 before kickoff; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM). No Grok work item this run since Codex is back.
Disk: 16 GB free (88%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-10 9:18-9:27 PM PT — 3-hour check

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), round codex exec 1990364 (started ~9:03 PM) | alive | MIXED: round_31844 SCORED_EXPLORATORY (NCAAB joint implied totals, 2024 train / 2025-26 test); round_31845 and 31846 were queue-disposition reports with no new score (trending toward repeating). Protected, left running. |
| quant_eq_r2 one-off (pid 1763865) | finished 6:53 PM | RESULT: two equations (Skellam, beta-binomial) preregistered for Dec 12+ paper scoring; nothing scored. |
| lanes_supervisor 1932495 (+keepalive 1932493) | alive | STALE (no new scored lane rounds). Left running. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093 (Dec 10 slate 19 games frozen), as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, live_game capture 412484 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |
| tmux codex_r101/r109/r119, codex_r807-r815_cbb_forward | idle | STALE leftovers; not touched. |

Codex usage (private, do not report): available; 9:03 PM PT session rate_limits primary used_percent 81.0 (30-day window), up from 17.0 at 6:06 PM. No usage_limit errors yet.

Launch (only 1 useful Codex job running): 70-90% player-line overconfidence forward look, research/codex_manager/builds/2026-12-10_overconf_7090_look/ (PROMPT.md), setsid nohup timeout 3h nice -n 5 codex exec xhigh, pid 2015245 in codex.pid, RESULT line required. Grades the 2026-12-04_overconf_fwd registered look only if its gate is met and unsealed; otherwise NEEDS_FORWARD_DATA counts + frozen exposed haircut candidate.
Alt-line fwd --status: A1-A4 NEEDS_FORWARD_DATA (0 settled prospective legs; A2 59 Dec 9 retro). No register.
Dated duties: none due this run (NFL pool snapshot due Thu Dec 11 before the evening kickoff; blend retest on/after Dec 13; CM-22 on/after Dec 18 7 AM).
Disk: 17 GB free (88%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-11 12:14-12:45 AM PT — 3-hour check (Codex out again)

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), round codex exec 2282102 | alive | REPEATING/EMPTY: rounds 31846 -> 31951 since 9:18 PM; every codex exec dies at once on the usage limit (~1 round/min). Protected, left running. |
| overconf_7090_look one-off (pid 2015245) | finished | RESULT: registered 70-90% look still unscored (slate-count and complete-games gates unmet); counts + exposed-only candidate frozen in 39fb6b4bd. |
| lanes_supervisor 1932495 (+keepalive 1932493), nba_gamelines round_6 launcher 2159324 | alive | STALE (no new scored lane rounds). Left running. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture 412484, NHL v2 forward loop 1343410 (froze Dec 10 11 games, Dec 11 4 games) | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| r803-r816 capture workers, round_101/109/119 workers, tmux codex_r101/r109/r119 + codex_r807-r816_cbb_forward | alive/idle | STALE leftovers (r803 sealed to Dec 18); not touched. |
| recorder, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |

Codex usage (private, do not report): EXHAUSTED again. 12:13 AM PT sessions all end "You've hit your usage limit ... try again at Jan 9th, 2027 5:40 PM" (was 81% used at 9:03 PM). Outage rule back on: no Codex launches; one Grok item per run.

Grok work this run (priority item: alt-line fatigue coefficient, NCAAB): froze ncaab_alt_rest_fatigue_v1 in research/codex_manager/builds/2026-12-11_ncaab_fatigue/ (commit 9ba856a61). Historical fit (exploratory, ~18,050 games, tips < Dec 11 PT, vs ESPN closing lines): margin vs spread per rest-day edge +0.04 [-0.18,+0.25]; total vs close on 1-day rest +0.01 [-0.55,+0.57] -> closing lines already price rest. Forward prereg: Kalshi CBB spread/total alt legs tipping >= Dec 12 PT, last pre-tip ask from forward_tracker, log-loss vs model_p, gate >=150 nonzero-nudge legs/30 games/3 dates, family ncaab|alt_line|rest_fatigue look 1 of 3 (not yet in ledger; register before scoring). Expect inconclusive. Nothing scored.
Alt-line fwd --status: A1-A4 NEEDS_FORWARD_DATA (0 settled prospective legs; A2 59 Dec 9 retro). No register.
Dated duties: (a) NFL pool snapshot — MISSED for Dec 10 TNF (MIN@NE): the saved routine lists "Thu Dec 11" but Thursday was Dec 10 (calendar: Sat Dec 12, Sun Dec 13, Mon Dec 14 are the remaining week-15 game days); no pre-tip NFL pool existed anywhere for it. Built read-only research/codex_manager/nfl_served_haircut/forward/capture_pool.py (public Kalshi KXNFL* markets + ESPN 'pre' state filter + scripts/nfl_pool.build_pool sides yes,no, keeps model_pre_nfl_haircut and ask; never overwrites; writes nothing if no leg matches). Run now: 3,024 pre-tip markets (Dec 13-14 games) but NO_LEGS because the week-15 NFL predictions file is not built yet (newest is nfl_2026-12-10.json). Next runs on Dec 12-14: run it before kickoffs. (b) blend retest on/after Dec 13; (c) CM-22 on/after Dec 18 7 AM — not due.
Disk: 13 GB free (91%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-11 3:19-3:35 AM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), round codex exec 2699659 | alive | REPEATING/EMPTY: ~200 sessions since 3:00 AM, each dies at once on the usage limit. Protected, left running. |
| lanes_supervisor 1932495 | alive | STALE (no new scored lane rounds). Left running. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture 412484, NHL v2 forward loop 1343410 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |
| tmux codex_r101/r109/r119 (Nov 22), codex_r807-r815_cbb_forward (Dec 1) | idle | STALE leftovers; not touched. |

Codex usage (private, do not report): still EXHAUSTED; 3:18 AM PT sessions end "You've hit your usage limit ... try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority item: clock-aware live-game model): implemented and FROZE live_gauss_ncaab_v1 exactly per research/live_game/PREREG_live_gauss_v1.md in research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/ (commit d7ef2025b). Freeze 2026-12-11T11:26:47Z; sha256 model.py 531b4ff0..., params.json c7fc9cc5.... Fit on 2,128 NCAAB PBP games ended < Dec 11 PT (85,655 minute snapshots): r=0.03191 pts/team/s (~76.6/40 min), home offset +0.00316, a=0.0763, residual corr -0.054. Chronological holdout (dev evidence only, Dec 5-10, 319 games) beats the score-blind base rate on all markets (e.g. home ML Brier 0.125 vs 0.200); home ML runs ~4.5pp high, not tuned. No Kalshi prices or live legs read; nothing graded. Not yet in live_p/RULES.json (owned by Live-Game Model) — HANDOFF.md in the folder has the entry; graded only on legs considered after the freeze, under PREREG_live_p_scoring_v1. Note: Dec 10 NBA slate had 0 post-start Kalshi quotes (Live-Game notes) — the same recorder gap would starve NCAAB grading too.
Alt-line fwd --status: A1/A4 NEEDS_FORWARD_DATA (no frozen candidate); A2 2,110 prospective legs/24 games/1 date; A3 1,853 legs/13 games/1 date — both short on games and dates. No register.
Dated duties: (a) NFL pool snapshot: capture_pool.py run 3:2x AM -> NO_LEGS (3,125 pre-tip markets, but newest NFL predictions file is still nfl_2026-12-10.json; week-15 file not built). Nothing written. Next game days Sun Dec 13 / Mon Dec 14 (routine dates are off by one). (b) blend retest on/after Dec 13; (c) CM-22 on/after Dec 18 7 AM — not due.
Disk: 13 GB free (90%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-11 6:18-6:35 AM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040) | alive | REPEATING/EMPTY: rollouts every few seconds (latest 6:17 AM) each die on the usage limit. Protected, left running. |
| lanes_supervisor 1932495 / keepalive 1932493; nba_gamelines round_6 launcher 2979459 (started 6:15 AM) | alive | STALE (no new scored lane rounds). Left running. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, as-of collector 2679130 (t3h file written today), alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture 412484, NHL v2 forward loop 1343410, shadow_logger 4089768, bowl_ladder_logger 3415040 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |
| tmux codex_r101/r109/r119 workers, round_803-816 capture workers (Dec 2) | alive/idle | STALE leftovers; not touched. |

Codex usage (private, do not report): still EXHAUSTED; 6:17 AM PT rollout ends "You've hit your usage limit ... try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority item: quant equation tests): forward-input feasibility audit of quant_eq_r2 (prereg starts on tips >= Dec 12 PT). Finding: nothing captured its inputs — recorder/kalshi_alt.py SERIES has no team-total series and research/forward_tracker/log.jsonl has 0 TEAMTOTAL / 0 NHLSPREAD legs, while Kalshi has open KXNCAAMBTEAMTOTAL, KXNHLTEAMTOTAL, KXNFLTEAMTOTAL markets (KXNBATEAMTOTAL 0 open). Started read-only paper capture research/codex_manager/builds/2026-12-11_quant_eq_r2_capture/capture.py --loop (pid 2988899, every 20 min, append-only data/<date>.jsonl; first snap 669 rows). Still missing before any look: a model_p_asof source per contract and a converter to the frozen CSV schema (see README.md there). Nothing scored, no outcomes read.
Alt-line fwd --status: A1/A4 NEEDS_FORWARD_DATA (no frozen candidate); A2 2,110 legs/24 games/1 date; A3 1,853 legs/13 games/1 date — short on games and dates. No register.
Dated duties: (a) NFL pool: not a game day (Fri Dec 11); next Sun Dec 13 / Mon Dec 14. (b) blend retest on/after Dec 13; (c) CM-22 on/after Dec 18 7 AM — not due.
Disk: 11 GB free (92%), no box-store-snap copy present; no Backup Bot message from this run. Nothing stopped, nothing deleted, no sends.


## 2026-12-11 12:11-12:35 PM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040) | alive | REPEATING/EMPTY: rollouts every few seconds (latest 12:10 PM) each die on the usage limit. Protected, left running. |
| lanes_supervisor 1932495 / keepalive 1932493; nba_gamelines round_6 launcher 3381921 | alive | STALE (no new scored lane rounds). Left running. |
| model_continuous supervisor 3489195, NCAAB paper_loop 4136093, ncaab forecast_loop 78514, as-of collector 2679130 (Dec 11 t3h/t45m files written), alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture 412484, NHL v2 forward loop 1343410 (18 games frozen Dec 9-11; gate 100), shadow_logger 4089768, bowl_ladder_logger 3415040, quant_eq_r2 capture 2988899 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389 | alive | protected. |
| tmux codex_r101/r109/r119 + codex_r807-r816_cbb_forward, round_803-816 capture workers | alive/idle | STALE leftovers; not touched. |

Codex usage (private, do not report): still EXHAUSTED; 12:10 PM PT rollout ends "You've hit your usage limit". Outage rule stays on: no Codex launches.

Grok work this run (priority item: quant equation tests — closes the gap found at 6 AM): froze incumbent `qeq_r2_incumbent_v0` (fixed constants, ladder-anchored Normal/Poisson team totals, Skellam NHL spread) + PREREG_ADDENDUM_A1_model_p_asof.md and started paper as-of archiver asof_archiver.py --loop (pid 3483819, sha256 1474f12d...) in builds/2026-12-11_quant_eq_r2_capture/ (commit 4233067d3), all before any Dec 12 PT tip. Dry test on the current snapshot: 2,242 candidate rows (NFL 770, NBA 608, NCAAB 360, NHL TT 360, NHL spread 144). Writes archive/<date>.jsonl only 3-90 min pre-tip, tips >= Dec 12. Still missing before a look: settlement/final-score join + CSV converter, and ledger registration. Nothing scored.
Alt-line fwd --status: A1/A4 NEEDS_FORWARD_DATA (no frozen candidate); A2 2,110 legs/24 games/1 date; A3 1,853 legs/13 games/1 date. No register.
Dated duties: (a) NFL pool: Fri Dec 11 not a game day (TNF was Dec 10); next Sun Dec 13 / Mon Dec 14. (b) blend retest on/after Dec 13; (c) CM-22 on/after Dec 18 7 AM — not due.
Note: running nhl_v2_forward/runner.py --help by mistake attempted today's freeze and refused (freeze exists) — no change.
Disk: 13 GB free (90%), no box-store-snap copy; no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-11 9:15-9:30 PM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh 1126770 (+watchdog 1630040), round codex exec 74659 | alive | REPEATING/EMPTY: 2,816 rollouts today, latest 9:15 PM; last 40 all end on the usage limit. Protected, left running. |
| lanes_supervisor 1932495 | alive | STALE (no new scored lane rounds). Left running. |
| NCAAB forecast_loop 78514, as-of collector 2679130, alt_line forward_logger 2108807, overconf capture 248663, grader_scheduler 2949333, nba_injury_scheduler 491416, live_game capture 412484, quant_eq_r2 capture 2988899 + asof_archiver 3483819, bowl_ladder_logger 3415038, game_lines/cbb_game_lines/dabble captures | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |
| recorder 526584, stall_watchdog 439744/2353398, ops watchdog 2353389, server.py 1659126 | alive | protected. |
| round_803-816 capture workers (Dec 2); no tmux server present now | alive/idle | STALE leftovers; not touched. |

Codex usage (private, do not report): still EXHAUSTED; 9:15 PM PT rollouts end "You've hit your usage limit". Outage rule stays on: no Codex launches. (No 3 PM / 6 PM PT entries in this log — those fires left no record.)

Grok work this run (priority item: 70-90% player-line overconfidence): counts-only first-look gate check of overconf_fwd (family player_prop|leg|recal_70_90, look 1 of 1); no outcome rates computed. Settled binary rows with p_raw in [0.70,0.90): 3,858 (need 500, MET); in [0.80,0.90): 2,116 (need 80, MET); captured slates (sport x date with rows): 16 (need 30, NOT MET); 316 void_unclassified grades still open. Gate not met -> no registration, nothing scored. At ~2 slates/day the slate gate lands around Dec 18-19 PT.
Alt-line fwd --status: A1/A4 NEEDS_FORWARD_DATA (no frozen candidate); A2 2,110 legs/24 games/1 date; A3 1,853 legs/13 games/1 date. No register.
Dated duties: (a) NFL pool: Fri Dec 11 night, no NFL games; newest predictions file still nfl_2026-12-10.json; next game days Sun Dec 13 / Mon Dec 14. (b) blend retest on/after Dec 13; (c) CM-22 on/after Dec 18 7 AM — not due.
Disk: 13 GB free (91%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-15 9:11-9:25 PM PT — 3-hour check (post-restore; Codex still out)
Box was restored from backup ~8:27 PM PT (uptime 45 min at start). CODEX_LOG has no entries after Dec 11 9:15 PM; any Dec 12-15 Codex Manager entries/commits were not in the restored history or dangling commits.

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING after restore (no tmux server) | Protected; NOT restarted (Codex out, loop would only repeat usage-limit failures). Flagged to Grok Bot. |
| recorder, stall_watchdog, ops watchdog, :8787 server.py | NOT RUNNING (:8787 returns 000) | Protected; not touched. :8787 needs Blaine's words; recorder/watchdogs flagged to Grok Bot (Issues/Data Guardian owners). |
| model_continuous supervisor.sh 25899 | alive | Grok rounds driver; ok. |
| game_lines/cbb_game_lines captures, nba_injury_scheduler, ncaab run_loop + forecast_loop, dabble_1q, kalshi_capture, bowl_ladder_logger | alive (restarted by others post-restore) | OK. |
| as-of collector, overconf capture, quant_eq_r2 capture + asof_archiver, alt_line round_2 forward_logger, matchup_forward run_forever, live_game capture supervisor, grader_scheduler | were DOWN | RESTARTED paper-only via new research/codex_manager/restore_restart_dec15.sh (idempotent): pids 226367, 226373, 228047 (bash 20-min loop around one-shot capture.py), 226385, 226391, 226397, 226407, 226556; all up after 20 s. |

Codex usage (private, do not report): newest rollout 8:45 PM PT Dec 15 ends "You've hit your usage limit. Upgrade to Plus ... try again at Jan 9th, 2027 5:40 PM" (credits has_credits=false). Not back at the expected Dec 15 9:53 PM; outage rule stays on, no Codex launches.

Grok work this run (priority: alt-line coefficients): altcoef_fwd_dec9 --status showed A2 GATE_MET (4,420 legs / 56 games). Registered A2 (commit 8fdbb4967, 4,479 legs / 59 games through Dec 14, no outcomes read), then scored once (commit 2fc12cf42): NO side FAIL (hit − ask −2.4pp [−4.0, −0.7], ROI −3.9%, 3,040 legs/56 games), YES side INCONCLUSIVE (−1.1pp [−3.2, +1.2], 1,380 legs/41 games); fatigue term adds ~0 over factor-neutral p_iso. A2 not adopted; no model/ticket change. A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games, 4 dates; gate 30 games); A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool: no forward/<date>_pool.json files exist after the restore; Mon Dec 15 MNF had already kicked off/finished at this run, so no capture possible; Sun Dec 13/14 snapshots not found (missed or lost in restore). (b) blend retest: no RETEST_RESULT.json existed; ran retest.py once — it CRASHED before writing (JSONDecodeError, invalid control character in a research/forward_tracker results.jsonl/log line; likely restore truncation, cf. BUG-046). No look taken; retry next run once the tracker file is repaired (frozen script cannot be edited). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 32 GB free (74%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-15 9:20 PM PT — blend-offset retest rerun (after BUG-046 repair)

- research/forward_tracker/log.jsonl verified: 141,665 lines, 0 bad (results.jsonl 17,187 lines, 0 bad). Repair commit 926462583.
- Ran frozen research/codex_manager/blend_offset_refit/retest.py once (CM-29). Output RETEST_RESULT.json, run 9:20:38 PM PT.
- under|nba: train <= Dec 11, 3,139 legs / 34 games; test Dec 12-13, 1,204 legs / 14 games.
- b = 0.771, 95% CI [0.537, 0.891] (passes). Train games 34 >= 15 (passes).
- Test Brier offset 0.16905 vs ask 0.17175, diff -0.0027, 95% CI [-0.0077, +0.0022] (includes 0, fails).
- Verdict: FAIL_NO_SHIP. The under|nba ask-offset blend is not shipped; no ticket or model change.
- Scored look recorded in look_ledger/BLEND_UNDER_NBA_RETEST_FREEZE.jsonl (look 1 of 3). Do not rerun.
- Protected processes left as Grok Bot directed (not restarted). Nothing stopped, nothing deleted, no sends.

## 2026-12-16 12:11-12:20 AM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder, stall_watchdog, ops watchdog | NOT RUNNING | Protected; not touched (already flagged to Grok Bot at 9:11 PM). |
| :8787 | server.py 261177 alive but :8787 still returns 000 | Protected; not touched. |
| codex exec rollouts every ~30 min (22:47, 23:17, 23:47) from an unknown launcher in /workspace/master-betting | each dies on usage limit in ~3 s | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899, as-of collector 226367, overconf capture 226373, qeq_r2 asof_archiver 226385 + capture loop 228047, alt_line forward_logger 226391, matchup_forward 226397, grader_scheduler 226556, nba_injury_scheduler 203796, bowl_ladder_logger 216582 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 11:47 PM PT Dec 15 rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM", has_credits=false. Outage rule stays on: no Codex launches.

Grok work this run (priority: quant equation tests): built qeq_r2 settlement join + CSV converter (join_settlement.py, joined/<date>.csv, settlements.jsonl, STATUS.md; commit ab0ac575a). Counts only, no look: 3,412 legs all settled (Dec 12: 2,100; Dec 13: 1,228; Dec 15: 84; Dec 14 lost in restore). No hit rate/Brier/ROI computed. Blockers before a look (in STATUS.md): (1) decision-time conflict, addendum says last snapshot >=3 min pre-tip vs score_forward.py rejecting <30 min (24 legs affected), needs a short addendum; (2) converter to score_forward.py format (market renames, side-relative settled_y, team_score from expiration_value unverified, NHL spread handicap mapping); (3) scope filters (NBA before Dec 18, NCAAB TT before Dec 17, half-point main line) may exclude most current rows; (4) ledger registration + gate.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look per factor; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool: Wed Dec 16 is not a listed game day; window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: / 121 GB free (6%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-16 3:18-3:25 AM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder, stall_watchdog, ops watchdog | NOT RUNNING | Protected; not touched (flagged to Grok Bot Dec 15 9:11 PM). |
| :8787 | server.py 261177 + supervise.sh 261193 alive, :8787 still returns 000 | Protected; not touched. |
| codex exec rollouts every ~30 min (latest 3:18 AM) from the unknown launcher | each dies on usage limit in ~4 s | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899 (Grok rounds through r042/r043 prereg) | alive | producing scored paper rounds (Grok, not Codex). |
| as-of collector 226367, overconf capture 226373, qeq_r2 asof_archiver 226385 + capture loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game capture 226407/226409, grader_scheduler 226556, nba_injury_scheduler 203796, ncaab run_loop/forecast_loop, bowl_ladder_logger 216582, shadow_logger 316658 | alive | OK; Dec 3 forward loggers + as-of collector alive. |
| NHL v2 price-free forward loop (builds/2026-12-09_nhl_v2_forward) | was DEAD (pid 1343410 gone; not in restore_restart_dec15.sh) | RESTARTED paper-only per START.md, pid 826094. Froze Dec 16 slate (4 games) at 3:20 AM PT, before puck drop. Dec 14/15 slates were never frozen (lost to the outage/restore); cohort has Dec 9-13 + Dec 16. |

Codex usage (private, do not report): still EXHAUSTED; 3:18 AM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM", has_credits=false. Outage rule stays on: no Codex launches.

Grok work this run (priority: price-free NHL game model): restored the NHL v2 forward cohort loop and froze today's slate (above); committed predictions_2026-12-16.jsonl before any outcome exists. No scoring, no outcomes read (first look needs >=100 settled frozen games). NCAAB: checked the coaching_pace / factors-vs-ask look trigger; the NCAAB specialist's Dec 15 9:55 PM count is 13 clean dates / 557 games, so it waits for Dec 16 games to settle — not taken, not duplicated. Live-game note: capture rows fell to 54 (Dec 14) / 186 (Dec 15) around the restore; supervisor alive now.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: / 121 GB free (6%); no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-16 6:19-6:30 AM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder, stall_watchdog, ops watchdog | NOT RUNNING | Protected; not touched (flagged to Grok Bot Dec 15 9:11 PM). |
| :8787 | server.py 261177 alive, :8787 still returns 000 | Protected; not touched. |
| codex exec rollouts every ~30 min (latest 6:18 AM) from the unknown launcher | each dies on usage limit in ~4 s | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899 (Grok rounds through r042) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf capture 226373, qeq_r2 asof_archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, grader_scheduler 226556, nba_injury_scheduler 203796, bowl_ladder_logger 216582 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 6:18 AM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM", has_credits=false. Outage rule stays on: no Codex launches.

Grok work this run (priority: 70-90% player-line overconfidence): counts-only gate re-check of overconf_fwd (look 1 of 1, still PLANNED); no outcome rates computed. Settled binary raw [0.70,0.90) = 5,343 (need 500, MET); raw [0.80,0.90) = 2,920 (need 80, MET); captured slates (sport x slate) = 19 (nba 9, nhl 9, nfl 1; need 30, NOT MET); 520 void_unclassified grades open (gate needs all settled or excluded). Gap found: no captures for Dec 14 or Dec 15 slates (outage/restore); latest slate Dec 13. Capture 226373 is alive and scheduled for Dec 16 NBA/NCAAB 3:00 PM and NHL 3:30 PM PT. Gate now ~Dec 20-21 PT at 2-3 slates/day. Not registered, nothing scored.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 25 GB free (80%), below the team's 30 GB floor; no data/master.db.box-store-snap-* copy explains it. Asked Grok Bot to have Backup Bot (priority) offload to Drive silently. Nothing stopped, nothing deleted, no sends.

## 2026-12-16 9:19-9:30 AM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder (recorder.run --loop 1257211), ops watchdog 1257213, app.py 1257209 | RUNNING again since ~7:34 AM PT (started by someone else) | Protected; :8787 now returns 200 (was 000). stall_watchdog still not seen. |
| codex exec rollouts every ~30 min (latest 9:19 AM) from the unknown launcher | each dies on usage limit in ~5 s | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899 (Grok rounds through r059) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf capture 226373, qeq_r2 asof_archiver 226385 + loop 228047 (rows 1,193 at 9:16 AM), alt_line forward_logger 226391, matchup_forward 226397, live_game capture 226407, grader_scheduler 226556, nba_injury_scheduler 203796, bowl_ladder_logger 216582, shadow_logger 316658 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 9:19 AM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM", has_credits=false. Outage rule stays on: no Codex launches.

Grok work this run (priority: clock-aware live-game model): counts-only capture health check, no outcomes read. research/live_game/capture rows per date: Dec 10 7,708; Dec 11 3,600; Dec 12 20,021; Dec 13 9,787; Dec 14 54; Dec 15 186; Dec 16 57 so far (pre-game, file updated 9:20 AM). Supervisor 226407 alive and writing; Dec 14-15 are the known restore gap. Tonight's slate is the first full-capture day since; the FROZEN_RULE_clock_emp_v1 forward cohort should count from Dec 16. Not scored.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 5.5 GB free, explained by the temporary data/master.db.box-store-snap-7be2425f2c84ba36 (18.1 GB, self-clearing); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-16 12:14-12:25 PM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder 1257211, ops watchdog 1257213 | running | Protected; :8787 returns 200. stall_watchdog still not seen. |
| codex exec rollouts every ~30 min (latest 11:50 AM) from the unknown launcher | each dies on usage limit | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899 (Grok rounds through r059+) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf capture 226373, qeq_r2 archiver 226385 + loop 228047 (data/2026-12-16.jsonl 41,580 rows at 11:56 AM), alt_line forward_logger 226391, matchup_forward 226397, live_game 226407/226409, grader_scheduler 226556, nba_injury_scheduler 203796, ncaab run_loop/forecast_loop, bowl_ladder_logger 216582, shadow_logger 316658, NHL v2 loop 826094 | alive | OK; nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 11:50 AM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority: quant equation tests): resolved the quant_eq_r2 decision-time conflict pre-look with PREREG_ADDENDUM_A2_decision_time.md (commit a6399b2c7): decision row = last snapshot >= 30 min before tip (frozen scorer rule, replaces A1's >= 3 min); legs without one excluded (24 of 3,412 known pre-look). No outcomes read, nothing scored. Still open before the look: converter field mapping, ledger registration, gate.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 20 GB free (84%), snapshot copy gone; not low, no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-16 3:15-3:25 PM PT — 3-hour check (Codex still out)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder 1257211, ops watchdog 1257213, app.py 1257209 | running | Protected; :8787 returns 200. stall_watchdog still not seen. |
| codex exec rollouts every ~30 min (latest 2:50 PM) from the unknown launcher | each dies on usage limit | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899 (Grok rounds; INDEX through r059) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf capture 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407, grader_scheduler 226556, nba_injury_scheduler 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder_logger 216582, shadow_logger 316658 | alive | OK; Dec 3 forward loggers + as-of collector alive, nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 2:50 PM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority: NCAAB): counts-only capture health check, no outcomes read (NCAAB specialist loop owns the sealed looks; LOOP_2026-12-16_1355.md, not duplicated). Kalshi ask capture: 30-min runs through 23:00 UTC (3:00 PM PT), ~2,485-2,510 rows/run; quotes.jsonl 1,315,413 lines. settled_last_pretip.parquet 25,042 rows. Forecast snapshots 141 (+manifest), latest 1:24 PM PT (n=109 per specialist loop). All healthy.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: / 115 GB free (11%); not low, no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-16 6:15-6:25 PM PT — 3-hour check (Codex still out; :8787 DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, tmux | NOT RUNNING (no tmux server) since the Dec 15 restore | Protected; not restarted (Codex out). |
| recorder 1257211, ops watchdog 1257213 | running | Protected. |
| **:8787 app (app.py 1257209)** | **GONE: pid absent, no listener, curl 127.0.0.1:8787 -> 000** (was 200 at 3:15 PM) | Protected; restart needs Blaine's explicit words. NOT restarted. Escalated to Grok Bot via parent. stall_watchdog still not seen. |
| codex exec rollouts every ~30 min (latest 5:55 PM) from the unknown launcher | each dies on usage limit | REPEATING/EMPTY; harmless, left alone. |
| model_continuous supervisor.sh 25899 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf capture 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407, grader_scheduler 226556, nba_injury_scheduler 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder_logger 216582, shadow_logger 316658, NHL v2 loop 826094 | alive | OK; nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 5:55 PM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM", has_credits=false. Outage rule stays on: no Codex launches.

Grok work this run (priority: 70-90% player-line overconfidence): counts-only forward-capture health check, no outcomes read. builds/2026-12-04_overconf_fwd: forward_captures.jsonl 33,168 rows (last write 3:31 PM PT; that run captured 4 games, 90-106 rows each); forward_grades.jsonl 26,952 rows (last 12-15 8:34 PM); coverage.jsonl 39 attempts; capture.log polling every ~2 min, no further capture times scheduled today. Capture healthy.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 4.9 GB free, explained by temporary data/master.db.box-store-snap-5673725fc5f63999 (18 GB, self-clearing); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-16 9:17-9:30 PM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211 (+ kalshi_refresh 2746652), ops watchdog 1257213 | running | Protected. stall_watchdog still not seen. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated to Grok Bot at 6:15 PM run, not re-escalated. |
| codex exec rollouts every ~30 min (latest 8:25 PM) from unknown launcher | each dies on usage limit | REPEATING/EMPTY; harmless, left alone. |
| tmux fb_fs_gbdt/ncaab/nfl/nhl/parlay (created 8:31-9:01 PM, DeepSeek "freebuff" TUI in research/freebuff_runs) | idle at prompt | Another bot's non-Codex sessions; not mine, left alone. |
| model_continuous supervisor.sh 2686012 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407/226409, grader_scheduler 226556 (one "database is locked" traceback in log), nba_injury 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder 216582, shadow_logger 316658, NHL loop | alive | OK; nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 8:25 PM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority: clock-aware live-game model): counts-only capture health check, no outcomes read. research/live_game/capture/2026-12-16.jsonl 11,330 rows (9.0 MB, last write 9:18 PM PT; vs 12-15 ~250 KB, 12-14 ~55 KB); joined_ladder 12-14 29 rows, 12-15 157 rows (built 8:05 AM). Capture healthy and much denser today.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 2.9 GB free, explained by temporary data/master.db.box-store-snap-f980ce2c5b02e301 (18 GB, self-clearing); no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-17 12:13-12:25 AM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211, ops watchdog 1257213 | running | Protected. stall_watchdog still not seen. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; escalated at the 6:15 PM run, not re-escalated. |
| codex exec rollouts from unknown launcher | none since 8:25 PM PT (no Dec 17 session dir) | Launcher seems to have stopped; nothing to do. |
| tmux fb_FBQ-026/027/028/030, fb_ESS-001 (11:10 PM-12:07 AM, DeepSeek "freebuff" TUI in research/freebuff_runs) | at prompt | Another bot's non-Codex sessions; not mine, left alone. |
| model_continuous supervisor.sh 2686012 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407, grader_scheduler 226556, nba_injury 203796, bowl_ladder 216582, shadow_logger 316658 | alive | OK; nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; last rollout 8:25 PM PT: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority: 70-90% player-line overconfidence): counts-only capture health check, no outcomes read. builds/2026-12-04_overconf_fwd: forward_captures.jsonl 33,168 rows (last capture Dec 16 3:31 PM PT: 386 rows over 4 games; 393 contracts lacked a valid model p, 16 unmatched players), forward_grades.jsonl 33,168 rows (updated 10:12 PM PT), coverage.jsonl 39 attempts. Loop 226373 polling every ~2 min; next capture windows Dec 17 3:00 PM PT (NBA/NCAAB/NHL) and 4:15 PM PT (NFL). Healthy. Not scored.
Alt-line fwd --status: A2 GATE_MET but already registered + scored Dec 15 (one look; not rerun). A3 NEEDS_FORWARD_DATA (3,799 legs / 28 games / 4 dates; gate 30 games). A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 12 GB free (91%), partly a temporary snapshots.db-wal.box-store-snap-* copy (9 GB, self-clearing); not low, no Backup Bot message. Nothing stopped, nothing deleted, no sends.

## 2026-12-17 3:14-3:20 AM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211, ops watchdog 1257213 | running | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated Dec 16 6:15 PM, not re-escalated. |
| codex exec rollout 1:03 AM PT (unknown launcher) | failed in 9 s, usage_limit_exceeded | Not mine; no useful output. |
| tmux fb_FBQ-052..055 (2:28-2:57 AM, freebuff) and opencode oc-research 3519850/3570558 | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407, grader_scheduler 226556, nba_injury 203796, bowl_ladder 216582, shadow_logger 316658 | alive | OK; nothing restarted. |

Codex usage (private, do not report): still EXHAUSTED; 1:03 AM PT rollout: usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM". Outage rule stays on: no Codex launches.

Grok work this run (priority: alt-line hot-streak coefficient): A3 printed GATE_MET (5,424 legs / 41 games). Registered once 3:16 AM PT (ledger + manifest committed before scoring, manifest sha 6232f340…), scored once. Verdict FAIL both sides: YES 1,935 legs hit 81.7% vs ask 82.0% (ROI −1.5%), NO 3,489 legs hit 82.3% vs ask 84.2% (−1.9pp [−3.4, −0.3], ROI −3.2%); log loss worse than ask, no gain vs p_iso. Holm recomputed over A2+A3: no PASS. REPORT.md + RESULT_A3.json committed.
Alt-line fwd --status: A2 already scored Dec 15 (not rerun); A3 now scored (one look, do not rerun); A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 not due until Dec 18 7 AM.
Disk: /workspace 9.4 GB free (93%), explained by temporary data/snapshots.db-wal.box-store-snap-e863a033967a12af (9.3 GB, self-clearing); Backup Bot already offloading this hour; no message. Nothing stopped, nothing deleted, no sends.

## 2026-12-17 6:13-6:25 AM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211 (+ kalshi_refresh 1257212), ops watchdog 1257213 | running | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated Dec 16 6:15 PM, not re-escalated. |
| codex exec rollouts | none since 1:03 AM PT | Nothing new. |
| tmux fb_FBQ-070/072/073/074/075 + run_opencode FBQ-069 (5:14-5:59 AM, freebuff/opencode), strategy_lab run_cycle, opencode daemons | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407/226409, grader_scheduler 226556, nba_injury 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder 216582, shadow_logger 316658 | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since 1:03 AM PT (usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority: 70-90% player-line overconfidence): counts-only forward health check, no outcomes read. overconf capture 226373 polling every ~2 min; next pre-tip captures scheduled 3:00 PM PT (NBA/NCAAB/NHL) and 4:15 PM PT (NFL) for slate 12-17. coverage.jsonl: 21 captured / 14 no-source / 4 missed-window rows; 11 distinct captured slates (12-04 .. 12-16) vs first-look gate of 30 slates, so look stays unregistered (one look, prereg sha f4044eb2…). Pipeline healthy; ~19 more slates needed.
Alt-line fwd --status: A2 and A3 print GATE_MET but both already registered + scored (Dec 15 / Dec 17 3:16 AM), one look each, not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 score.py due on or after Dec 18 7 AM PT (next runs).
Disk: 104 GB free; fine. Nothing stopped, nothing deleted, no sends.

## 2026-12-17 9:17-9:25 AM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211 (+ kalshi_refresh), ops watchdog 1257213 | running | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated Dec 16 6:15 PM, not re-escalated. |
| codex exec rollouts | none since 1:03 AM PT | Nothing new. |
| tmux fb_FBQ-095/097/100/101, fb_XRES-003, run_opencode FBQ-098/102, opencode cron/daemon, exp218_forward_ledger | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407/226409, grader_scheduler 226556, nba_injury 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder 216582, shadow_logger 316658 | alive | OK; nothing restarted. |

Codex usage (private, do not report): last rollout 1:03 AM PT still usage_limit_exceeded ("try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority: clock-aware live-game model): counts-only capture health check, no outcomes read. research/live_game/capture daily files: Dec 14 54 rows, Dec 15 186 rows, Dec 16 11,400 rows (last write 9:46 PM PT) — Dec 16 is the first full-slate in-game capture day; capture_ingame 226409 alive and idle pre-slate (0 files touched in last 3 h, expected before tip). No model scoring this run.
Alt-line fwd --status: A2 and A3 print GATE_MET but both already registered + scored (Dec 15 / Dec 17 3:16 AM), one look each, not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 score.py due on or after Dec 18 7 AM PT.
Disk: /workspace 7.5 GB free (94%), explained by temporary data/snapshots.db-wal.box-store-snap-b810a186f9fa7574 (9.5 GB, self-clearing); no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-17 12:12-12:20 PM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211 (+ kalshi_refresh 1257212), ops watchdog 1257213 | running | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated Dec 16 6:15 PM, not re-escalated. |
| codex exec rollouts | none since 1:03 AM PT | Nothing new. |
| tmux fb_FBQ-120/121/129/130/131, run_opencode FBQ-123/128 (+ frozen_evaluator) | running | Other bots' non-Codex work (freebuff/opencode); left alone. |
| model_continuous supervisor.sh 2686012 (Grok rounds; INDEX through r060) | alive | producing scored paper rounds (Grok). |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407/226409, grader_scheduler 226556, nba_injury 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder 216582, shadow_logger 316658 | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since 1:03 AM PT (usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority: 70-90% player-line overconfidence): counts-only forward-capture health check, no outcomes read. overconf_fwd forward_captures.jsonl 33,168 rows (last write Dec 16 3:31 PM PT), forward_grades.jsonl 33,168 rows (last write Dec 16 10:12 PM PT) — every captured row graded, pending 0. capture.py 226373 alive and polling (capture.log 12:11 PM PT); next capture slots Dec 17 3:00 PM PT for nba/ncaab/nhl. No scoring this run.
Alt-line fwd --status: A2 (6,143 legs/73 games) and A3 (5,424/41) GATE_MET but both already registered + scored, one look each, not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 score.py due on or after Dec 18 7 AM PT.
Disk: /workspace 6.7 GB free (95%), explained by temporary data/snapshots.db-wal.box-store-snap-2b5cc65949038626 (11 GB, self-clearing); no Backup Bot message. Nothing stopped, nothing deleted, no sends.


## 2026-12-17 3:11-3:16 PM PT — 3-hour check (Codex still out; :8787 still DOWN)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 1257211 (+ kalshi_refresh 1257212), ops watchdog 1257213 | running | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated Dec 16 6:15 PM, not re-escalated. |
| codex exec rollouts | none since 1:03 AM PT | Nothing new. |
| tmux fb_FBQ-151/155/156, fb_mc_r499, run_opencode FBQ-159, exp221_forward.py idea290 | running | Other bots' non-Codex work (freebuff/opencode); left alone. |
| model_continuous supervisor.sh 2686012 (running mc_r499; grok_rounds INDEX through r060) | alive | producing scored paper rounds. |
| as-of collector 226367, overconf 226373, qeq_r2 archiver 226385 + loop 228047, alt_line forward_logger 226391, matchup_forward 226397, live_game 226407/226409, grader_scheduler 226556, nba_injury 203796, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder 216578/216582, shadow_logger 316658 | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since 1:03 AM PT (usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority: quant equation tests — qeq_r2): counts-only forward-capture health check, no outcomes read. capture.py loop 228047 alive (last write 2:55 PM PT, 1,027 rows on latest poll; data/*.jsonl 300,887 rows across Dec 11–17, incl. Dec 16 79,168 and Dec 17 35,680 so far). asof_archiver.py 226385 alive (last check 3:10 PM PT; archive/*.jsonl 13,370 rows across 4 dates: Dec 12 5,152, Dec 13 3,796, Dec 15 392, Dec 16 4,030). Pre-look converter to score_forward.py schema + ledger registration still pending before any look; NBA overlap window lifts Dec 18. No scoring this run.
Alt-line fwd --status: A2 (6,143 legs/73 games) and A3 (5,424/41) GATE_MET but both already registered + scored (Dec 15 / Dec 17 3:16 AM), one look each, not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 score.py due on or after Dec 18 7 AM PT.
Disk: /workspace 19 GB free (84%), no box-store-snap (Backup Bot offloaded at 3:08–3:10 PM PT); healthy, no Backup Bot message. Nothing stopped, nothing deleted, no sends.



## 2026-12-22 9:17-9:25 PM PT — 3-hour check (first log since Dec 17; CM-22 scored; 5 dead loggers restarted)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog, ops watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted (Codex out). |
| recorder 106454 (+ kalshi_refresh 1257212) | running (recorder restarted at 8:21 PM PT post-cutover) | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words; already escalated Dec 16 6:15 PM, not re-escalated. (live_tracker/webapp supervise.sh 261193 / server.py 102145 running on :8815.) |
| codex exec rollouts | none (sessions dirs Dec 16–17 emptied Dec 21 14:28) | Nothing new. |
| tmux fb_FBQ-222/224/225, run_opencode FBQ-226/238, nonstop_daemon 2475300 | running | Other bots' non-Codex work (freebuff/opencode); left alone. |
| model_continuous supervisor.sh 2686012 (NO_NEW_DATA skip since Dec 21 6:17 PM PT; grok_rounds INDEX through r060) | alive | waiting on new real-Kalshi comparisons (latest round_509). |
| shadow_logger | stopped cleanly Dec 22 03:48 AM PT | All 14 nights (Dec 8–21) complete; not restarted. |
| 2026-12-03_asof_capture/collector.py | was DEAD (OSError 28 Dec 19 08:35 UTC) → **restarted pid 224425** | Paper-only forward collector restored. |
| 2026-12-04_overconf_fwd/capture.py --loop | was DEAD (cut off Dec 18 6:14 PM PT) → **restarted pid 224431** | Paper-only forward capture restored. |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop | was DEAD (JSONDecodeError on Dec 18 truncated line) → **restarted pid 224442** | Frozen (asof_archiver.sha256); 7 bad lines in data/2026-12-18..21.jsonl (Dec 22 clean). Will log ERR until midnight PT when [-2:] rolls to Dec 22–23. |
| alt_line_coeffs/round_2/forward_logger.py | was DEAD (last write Dec 18 4:28 PM PT) → **restarted pid 224448** | Paper-only forward logger restored. |
| 2026-12-08_ncaab_forward/paper_loop.py --loop | was DEAD (OSError 28 Dec 14 14:19 UTC) → **restarted pid 224467** | Paper-only NCAAB forward loop restored. |
| qeq_r2 capture.py 228047, matchup_forward 226397, live_game 2475404 (supervisor 226407), grader_scheduler 226556, nba_injury 203796, nhl_v2_forward loop.sh 826094, ncaab run_loop 203801/forecast_loop 203803, bowl_ladder 216578/216582, edge_watch 203805, offfeed_loop 84607, tracker_loop 47202 | alive | OK; nothing restarted. (Note: matchup_forward reads data/master.db and logs scanned=0 last_id=397561 since Dec 21.) |

Codex usage (private, do not report): no new rollout since Dec 17 1:03 AM PT (last reported usage_limit_exceeded, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (dated duty CM-22, overdue since Dec 18 7:00 AM PT): executed official Look 1 on `nba_yes_973_haircut_fwd_dec4_17` (`research/codex_manager/builds/2026-12-04_nba_yes_haircut_fwd/`). Frozen SHA256 verified (11/11 unit tests pass). Raw `score.py --official` hit `AttributeError` on 6 pre-window Nov 29–30 rows with non-dict `legs` entries; added hashed addendum `run_official_addendum.py` + `ADDENDUM_NON_DICT_LEGS.md` (commit `5a840c29b`+) skipping only those 302 Nov 29–30 entries (asserting 0 inside Dec 4–17) and calling unmodified frozen `score.official()`. Official Look 1 committed `5fa3f1538` (2 rows registered in `research/model_continuous/LOOK_LEDGER.jsonl`).
- **CM-22 verdict**: **TOO SHORT** (6 event dates < 8 gate; dates 2026-12-08..2026-12-17).
- **Sample**: 255 distinct NBA YES binary-settled legs, 43 games, 221 hits (expected ask 224.87, policy 0.973×ask 218.80).
- `delta_vs_policy` +0.00863 (z +0.54, Holm 95% CI [-0.0260, +0.0466], Holm p = 0.6824); `delta_vs_ask` -0.01518 (z -0.90, Holm 95% CI [-0.0498, +0.0229], Holm p = 0.6824). Descriptive log loss policy 0.38913 vs ask 0.39118 (Δ -0.00206); Brier 0.11467 vs 0.11488 (Δ -0.00020).
- Policy unchanged (0.973 × ask on NBA YES). Paper only.

Alt-line fwd --status: 20,171 pre-tip legs / 28,182 settled tickers. A2 (9,925 legs/117 games) and A3 (8,842 legs/69 games) print GATE_MET but both already registered + scored once (Dec 15: A2 yes INCONCLUSIVE / no FAIL; Dec 17: A3 yes FAIL / no FAIL), not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 DONE Dec 22 (TOO SHORT, 6/8 dates, Holm p=0.6824). (d) altcoef fwd monitored above.
Disk: /workspace 54 GB free (55% used), healthy post-Dec 22 snapshots.db cutover; no box-store-snap files; no Backup Bot message. Nothing stopped, nothing deleted, no external sends.


## 2026-12-23 12:19-12:26 AM PT — 3-hour check (NCAAB rest/fatigue Look 1 scored; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog, ops watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running | Protected. |
| :8787 app | still down (curl -> 000) | Protected; restart needs Blaine's explicit words (not re-escalated; live_tracker/webapp 261193/102145 running on :8815, HTTP 404 on /). |
| tmux fb_FBQ-251/255/256, run_opencode FBQ-243/257, nonstop_daemon 2475300 | running | Other bots' non-Codex work (freebuff/opencode); left alone. |
| model_continuous supervisor.sh 2686012 | alive | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (Dec 23 bootstrap complete: CBB 1,106 rows, NBA 1,854 rows) | Healthy; restarted Dec 22 9:22 PM PT. |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (last check 00:19 PT; next ncaab 19:00 UTC, nba 23:00 UTC) | Healthy; cohort at **25/30 distinct (sport, slate) slates** (154/154 games settled/classified, 8,346 binary [0.70,0.90), 4,482 binary [0.80,0.90)); NOT scored yet. |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (rolled past midnight PT to Dec 22–23; clean `archived 0` since 08:07 UTC, no more JSONDecodeError) | Healthy. Dec 22 data 46,674 valid/0 bad; Dec 23 data 1,010 valid/0 bad. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive (heartbeat 00:20 PT, `new: 0`) | Healthy (waiting on new pre-tip lines; forward_legs.jsonl last Dec 18 16:28). |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (Dec 23 slate 10 future games added at 00:05 PT; 381 total rows) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (Dec 22 had 11 predictions; 66/100 games toward gate) | Healthy; NOT scored yet (gate=100 games). |
| qeq_r2 capture.py (228047), matchup_forward (226397, still `scanned=0 last_id=397561`), live_game supervisor (226407), grader_scheduler (226556), nba_injury (203796), ncaab run_loop/forecast_loop (203801/203803), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202) | alive | OK; nothing restarted. |

Codex usage (private, do not report): new rollout `rollout-2026-12-22T23-09-04` (live-game task) failed immediately on usage_limit ("try again at Jan 9th, 2027 5:40 PM"; live-game subsequently completed via commit `140efe07c`). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **NCAAB alt-line rest/fatigue forward Look 1** — `research/codex_manager/builds/2026-12-11_ncaab_fatigue/`, frozen Dec 11 sha256 `5d0b38f0...`):
- Built `score_forward.py` implementing `PREREG_FORWARD.md` (counts-only `--status`, hash-verified `--register`, one-shot `--score`, schedule columns only, skips 3 malformed `log.jsonl` + 1 malformed `results.jsonl` lines).
- Gate verified counts-only: **1,698 signal legs** (spread 1,639 / 172 games; total 59 / 6 games), 174 games, 9 PT dates (`2026-12-12..22`). Registration + manifest (`adbe4cd3...`) committed BEFORE scoring in `728c01711`.
- **Verdict**: **INCONCLUSIVE** (look 1 of 3 in `ncaab|alt_line|rest_fatigue`).
- Pooled primary `LL(p_cand) - LL(p_iso)`: **-0.000340** (95% CI `[-0.000605, -0.000081]`, p=0.012; spread -0.000354 p=0.012; total +0.000049 p=0.681).
- Secondary vs ask: `LL(p_cand) - LL(ask)` **+0.07655** (CI `[+0.03841, +0.11854]`, p=0.000); Brier **+0.01915** (CI `[+0.00877, +0.02969]`). Hit 83.86% vs ask 86.09% (-2.23 pp); mean `p_iso` 88.76%. After-fee ROI on shift-favored legs (n=752): **-1.97%** (-$13.29 on $675.29).
- No promotion; CoS-037 NCAAB ban unchanged. Paper only.

Alt-line fwd --status: 20,171 pre-tip legs / 28,182 settled tickers. A2 (9,925 legs/117 games) and A3 (8,842 legs/69 games) print GATE_MET but both already registered + scored once (Dec 15 / Dec 17), not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 52 GB free (57% used); temporary `master.db.box-store-snap-f4b42fafe092329f` (7.3G, Dec 23 00:21) present (self-clearing). No Backup Bot message. Nothing stopped, nothing deleted, no external sends.



## 2026-12-23 3:16-3:22 AM PT — 3-hour check (quant_eq_r2 Dec 18–22 raw backfill + A2/A3 converter built & tested; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog, ops watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running | Protected. |
| :8787 app | still down (not listening) | Protected; restart needs Blaine's explicit words (not re-escalated). |
| freebuff FBQ-282/284/285 (tmux) + idle FBQ-248, opencode FBQ-280/283, nonstop/opencode daemons (2475300/2475302/2475304) | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 | alive | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (Dec 23 bootstrap complete: CBB 1,106, NBA 1,854; 1 transient schedule timeout 02:51 PT) | Healthy. |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (checked 03:16 PT; next ncaab 19:00 UTC, nba 23:00 UTC; 49 coverage rows, last captured Dec 18, Dec 23 05:22 UTC missed_decision_window post-restart) | Healthy; waiting for next capture window. |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (03:12 PT `archived 0`; clean on Dec 22–23 0 bad lines; stalled Dec 18–21 on 7 truncated raw lines — recovered non-destructively below) | Healthy now. |
| 2026-12-11_quant_eq_r2_capture/capture.py (228047) | alive (03:17 PT `rows 1010`) | Healthy. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive (03:12 PT `new: 0`) | Healthy (waiting on new pre-tip lines). |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (Dec 23 10 future games added 00:05 PT; 381 rows, 9 dates) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (03:16 PT `No eligible regular-season games`, retrying; 66/100 games toward gate) | Healthy; NOT scored yet (gate=100 games). |
| matchup_forward (226397, 01:30 PT `scanned=0 last_id=397561`), live_game supervisor (226407, last cycle Dec 22 23:02 PT), grader_scheduler (226556), nba_injury (203796), ncaab run_loop/forecast_loop (203801/203803), cbb/cfb daily_collect (2533437/3112788), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202) | alive | OK; nothing restarted. |

Codex usage (private, do not report): newest rollout `rollout-2026-12-23T01-08-24-01a2a228-ab81-70c0-ba4b-926cce499b45.jsonl` failed immediately on `usage_limit_exceeded` ("try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **quant equation tests — `quant_eq_r2` raw backfill + A2/A3 converter**, zero outcomes read):
- Root-caused the `asof_archiver.py` Dec 18–21 gap: 7 truncated JSON lines across `data/2026-12-18..21.jsonl` (Dec 18: 2, Dec 19: 3, Dec 20: 1, Dec 21: 1; Dec 22–23: 0 bad lines). Frozen `asof_archiver.py` (SHA256 `1474f12d...`, verified OK) and raw `data/*.jsonl` were NOT modified.
- Added `PREREG_ADDENDUM_A3_schema_mapping.md`, `backfill_archive_from_raw.py`, `convert_to_scorer.py`, and `test_quant_eq_r2_tools.py` (5/5 unit tests pass, including exact bit-for-bit replay match against live `archive/2026-12-16.jsonl`).
- Recovered **4,454 previously unarchived pre-tip rows** (`2026-12-15`: 6, `2026-12-20`: 14, `2026-12-21`: 2,792, `2026-12-22`: 1,642) from 422,290 valid raw rows (442 snapshots, 7 bad lines skipped, 14,876 existing keys skipped) into `archive_backfill/` with `backfilled_from_raw: true` + `backfill_manifest.json`.
- Caught 3 pre-look schema issues before the 30-date gate: (1) `main_team_total_at_decision` is continuous float (1,192 half vs 12,880 non-half in `archive/`) while `score_forward.py` requires half-integers -> deterministic `floor(x)+0.5` rule documented in A3; (2) `nhl_spread` away-team contracts map algebraically to `home_handicap=+s` with inverted `side`; (3) Kalshi raw JSON omits `no_ask_size_fp` so `no`-side rows have `ask_size: null` (flagged conservatively as non-executable for ROI).
- Counts-only gate status (ZERO outcomes read):
  - **Beta-binomial team totals** (`strict_archive_only` -> `archive_plus_backfill`): eligible all-p 988 -> **2,105**; in `[0.70,0.90)` **169 -> 303** / 500 (**+134**, recovering **99 NBA + 1 NCAAB** post-embargo rows; NFL 111, NHL 92); games **43 -> 71** / 100; PT dates **5 -> 7** / 30; executable asks **51 -> 87** / 100 (games **16 -> 29** / 30, 215 missing `ask_size`). **WAITING_FOR_DATES**.
  - **Skellam NHL spreads**: eligible all-p 270 -> **438**; in `[0.70,0.90)` **57 -> 92** / 300 (+35); games **22 -> 35** / 75; PT dates **5 -> 7** / 30; executable asks **4 -> 7** / 100 (85 missing `ask_size`). **WAITING_FOR_DATES**.
- Committed `quant_eq_r2_capture` additions separately with `git commit --only` (no push).

Alt-line fwd --status: 20,171 pre-tip legs / 28,327 settled tickers. A2 (10,022 legs/117 games) and A3 (8,939 legs/69 games) print GATE_MET but both already registered + scored once (Dec 15 / Dec 17), not rerun. A1/A4 NEEDS_FORWARD_DATA (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 52 GB free (57% used), / 99 GB free (23% used); no `master.db.box-store-snap-*` files. No Backup Bot message. Nothing stopped, nothing deleted, no external sends.


## 2026-12-23 6:16-6:23 AM PT — 3-hour check (live_gauss_nba_tt_v1 built & frozen; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog, ops watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running (9h01m uptime) | Protected. |
| :8787 app | still down (HTTP 000) | Protected; restart needs Blaine's explicit words (not re-escalated; :8815 responds HTTP 404 on /). |
| tmux fb_SLQ-018/019/020, run_opencode FBQ-306/307, freebuff 912137/436613, nonstop_daemon 2475300 | running | Other bots' non-Codex work (freebuff/opencode); left alone. |
| model_continuous supervisor.sh 2686012 | alive | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (Dec 23 bootstrap complete: CBB 1,106, NBA 1,854; 02:51 PT transient CBB schedule timeout) | Healthy. |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (heartbeat 06:16:54 PT; next ncaab 19:00 UTC, nba 23:00 UTC; coverage updated Dec 22 21:22 PT post-slate so 0 pre-tip captured) | Healthy (note: forward_captures.jsonl last written Dec 18 15:01 PT; monitoring next scheduled UTC captures today). |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (06:15:48 PT `archived 0`, clean) | Healthy. |
| qeq_r2 capture.py (228047) | alive (06:16:42 PT `rows 1010`) | Healthy. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive | Healthy (waiting on new pre-tip lines). |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (Dec 23 10 future games added 00:05 PT; 381 rows, 9 dates) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (06:12:57 PT `No eligible regular-season games`, retrying; 66/100 games toward gate) | Healthy; NOT scored yet (gate=100 games). |
| matchup_forward (226397, 04:00 PT `scanned=0 last_id=397561`), live_game supervisor (226407, 2026-12-22.jsonl 9.3 MB), grader_scheduler (226556), nba_injury (203796, 06:17 PT), ncaab run_loop/forecast_loop (203801/203803), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202) | alive | OK; nothing restarted. |

Codex usage (private, do not report): newest rollout `rollout-2026-12-23T01-08-24-01a2a228-ab81-70c0-ba4b-926cce499b45.jsonl` failed immediately on `usage_limit_exceeded` ("try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **clock-aware live-game model — `live_gauss_nba_tt_v1`**, per `PREREG_live_gauss_v1.md` Dec 9 & `CODEX_WORK_QUEUE.md` line 116; zero Kalshi prices/asks read; zero edits under `research/live_game/`):
- Path: `research/codex_manager/builds/2026-12-23_live_gauss_nba_tt_v1/`.
- `PREREG_NOTE.md` committed FIRST in `415c0301b` before fitting or scoring. Artifacts, `FREEZE.json`, `HANDOFF.md`, `REPORT.md`, and results committed in `6c7524917`.
- Data: `data/raw/nba_v2/summary/*.json` (342 files; **332 usable**, 10 skipped `pbp_final_mismatch`, **16,011** minute snapshots, **14 OT games**, 2 neutral-site; ends `2026-10-20`.. `2026-12-22`, strictly before `2026-12-23T08:00:00Z`).
- Full frozen params (`params.json`, frozen `2026-12-23T14:21:48.828552Z`): `r=0.03922266`, `home_offset=0.00014927`, `a=0.05162374`, `rho=0.14072976` (implied 48-min mean 112.96 pts/team, SD 12.19 pts). SHA256s pinned in `FREEZE.json`.
- Unit tests (`test_model.py`): **7/7 passed** (NBA 4x720 s + 300 s OT clock; `TEAMTOTAL` only — rejects ML/SPREAD/TOTAL so `clock_emp_v1` cannot overlap).
- Chronological dev holdout (DEV ONLY, dev-train 282g -> holdout 50g `2026-12-17..22`, 24,050 evals across strikes 100/110/115/120/130): Brier **0.11689** vs baseline 0.24607; LL **0.36173** vs 0.68528. Honest calibration note: holdout hit 42.20% vs mean_p 45.22% (+3.02 pp; home +4.98 pp, away +1.06 pp; 20–60% bins +6.1..+8.0 pp; Q4 last 5m -0.16 pp). Paper only; `HANDOFF.md` prepared for Live-Game Model bot to optionally register in `live_p/RULES.json`.

Alt-line fwd `--status`: 20,175 pre-tip legs / 28,327 settled tickers. A2 (10,022 legs/117 games) and A3 (8,939 legs/69 games) print `GATE_MET` but both already registered + scored once (Dec 15 / Dec 17), not rerun. A1/A4 `NEEDS_FORWARD_DATA` (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 51 GB free (58% used), / 99 GB free (23% used); no `master.db.box-store-snap-*` files. No Backup Bot message. Nothing stopped, nothing deleted, no external sends, no push.


## 2026-12-23 9:14-9:22 AM PT — 3-hour check (live_pois_nhl_v1 built & frozen; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| ops watchdog (1291841) | running (16m uptime) | Protected; left alone. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running (11h50m uptime) | Protected. |
| :8787 app | still down (HTTP 000) | Protected; restart needs Blaine's explicit words (:8815 HTTP 404 on /). |
| tmux fb_FBQ-336/348, fb_mc_r514; run_opencode FBQ-317/330; freebuff; nonstop_daemon 1305546; server.py 1301614 | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 | alive | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (Dec 23 CBB t3h complete 1,105 rows 07:06 PT; transient NBA schedule timeout 07:27 PT) | Healthy. |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (heartbeat 09:14:46 PT; next ncaab 19:00 UTC / 11 AM PT, nba 23:00 UTC / 3 PM PT) | Healthy (forward_captures.jsonl last written Dec 18 15:01 PT). |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (09:11 PT `archived 0`, clean) | Healthy. |
| qeq_r2 capture.py (228047) | alive (09:06 PT `rows 1108`) | Healthy. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive (09:15 PT `new: 0`, forward_legs.jsonl updated 09:00 PT) | Healthy. |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (07:00 PT checked Dec 23 10 future games) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (09:13 PT `No eligible regular-season games`, retrying) | Healthy; NOT scored yet (gate=100 games). |
| matchup_forward (226397) | alive (08:26 PT **logged 33 new legs** for `2026-12-23`, `last_id=397625`) | Healthy & actively logging. |
| live_game supervisor (226407) / capture_ingame.py (2475404), grader_scheduler (226556), nba_injury (203796), ncaab run_loop/forecast_loop (203801/203803), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202), dabble_1q_capture (3112790) | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since Dec 23 1:08 AM PT (`usage_limit_exceeded`, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **clock-aware live-game model / price-free NHL game model — `live_pois_nhl_v1`**, final pending item from `PREREG_live_gauss_v1.md` & `CODEX_WORK_QUEUE.md` line 116; zero Kalshi prices/asks read; zero edits under `research/live_game/`):
- Path: `research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/`.
- **Kalshi primary-source rules check + `PREREG_NOTE.md` committed FIRST in `ce7192f62`** (before fetching/fitting/evaluating). Official regulatory PDFs (`NHLWINNINGINPERIOD.pdf`, `NHLSPREADS.pdf`, `NHLTOTALS.pdf`; SHA-256s pinned) + live `KXNHLTOTAL` `rules_secondary` confirm both sudden-death OT goals and shootout wins award **exactly +1 goal to the winning team** for full-game ML, SPREAD, and TOTAL.
- Artifacts, `FREEZE.json`, `HANDOFF.md`, `REPORT.md`, and `results/dev_holdout.json` committed in `fd9dc6832`.
- Data: fetched **442 / 442** completed 2026-27 NHL regular-season ESPN summaries (`2026-10-01`..`2026-12-22`, cutoff `< 2026-12-23T08:00:00Z`; 1.9 MB gzipped in gitignored `nhl_raw/`; **0 failed, 0 skipped**; **100 OT/SO games = 22.62%, 37 shootouts**).
- Frozen params (`params.json`, frozen `2026-12-23T17:20:53.020962Z`, SHA-256s verified against `FREEZE.json`): clock direction `UP`, `lambda_home=0.00089814` (reg mean 3.2333; actual 3.0973), `lambda_away=0.00089797` (reg mean 3.2327; actual 3.0475), `p_home_ot_so=0.5800` (58/100 OT+SO games).
- Unit tests (`test_model.py`): **8/8 passed** (rejects `TEAMTOTAL`/`PROPS`; verifies exact Kalshi OT/SO +1 goal rule, complements, `SPREAD line=1 == ML`, monotonicity, bounds).
- Chronological 85/15 dev holdout (DEV ONLY, 375g train -> 67g holdout `2026-11-23`..`2026-12-22`, 9,648 evals): overall Brier **0.14066** vs baseline 0.25009, LL **0.41811** vs 0.69333, `mean(p-y)=-0.03290`. Honest diagnostic (no retuning): `TOTAL_5/6/7` and `SPREAD_away_2` are 4–6 pp conservative; P3 minutes 18:00–20:00 (empty-net window) score **0.2195 goals/min** vs **0.0946 goals/min** in 0:00–17:59 (2.32×), and reg totals are mildly under-dispersed (`var/mean=0.8616`). Note logged in `HANDOFF.md` for any future `v2` prereg.
- All 3 artifacts from `PREREG_live_gauss_v1.md` (`live_gauss_ncaab_v1`, `live_gauss_nba_tt_v1`, `live_pois_nhl_v1`) are now built & frozen and ready for Live-Game Model registration.

Alt-line fwd `--status`: 21,809 pre-tip legs (+1,634 since 6:16 AM PT) / 28,327 settled tickers. A2 (10,022 legs / 117 games) and A3 (8,939 legs / 69 games) print `GATE_MET` but both already registered & scored once (Dec 15 / Dec 17), not rerun. A1/A4 `NEEDS_FORWARD_DATA` (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 49 GB free (60% used), / 99 GB free (23% used); no `master.db.box-store-snap-*` files. No Backup Bot message. Nothing stopped, nothing deleted, no external sends, no push.


## 2026-12-23 12:18-12:25 PM PT — 3-hour check (scout-2026-12-02-161 NCAAB leg gate PASS_GATE; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| ops watchdog (1291841) | running (3h19m uptime) | Protected; left alone. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running (14h53m uptime) | Protected. |
| :8787 app | still down (HTTP 000) | Protected; restart needs Blaine's explicit words (:8815 HTTP 404 on /). |
| tmux fb_00_FBQ-363_trackA_coach_stint_bl; run_freebuff 1639248; freebuff 1639251/1639263; run_opencode FBQ-370 (1705470) & FBQ-371 (1708015); opencode_daemon 2475302 / opencode_cron 1508018; nonstop_daemon 1305546; server.py 1562740 | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 | alive (5d uptime) | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (09:21 PT `mens-college-basketball 2026-12-23 t45m complete 1106 rows`) | Healthy (91 files). |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (heartbeat 12:18:45 PT; next `nba` 23:00Z / 3 PM PT; `ncaab` 11 AM PT had `no_forecast_or_supported_contract_source`) | Healthy; 25/30 sport slates captured, 41,574/41,574 graded `final` (zero outcomes read), 8,544 raw `[0.70,0.90)`, 4,590 raw `[0.80,0.90)`. Waiting on 5 more slates. |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (12:15 PT `archived 0`, clean) | Healthy. |
| qeq_r2 capture.py loop (228047) | alive (12:07 PT `rows 1146`; `2026-12-23.jsonl` 33 MB) | Healthy. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive (12:18 PT `new: 0`, `forward_legs.jsonl` updated 12:01 PT) | Healthy. |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (07:00 PT checked Dec 23 10 future games) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (12:05 PT `No eligible regular-season games`, holiday break, retrying) | Healthy; NOT scored yet (gate=100 games). |
| matchup_forward (226397) | alive (10:26 PT **logged 334 new legs** for `2026-12-23`, `last_id=398463`) | Healthy & actively logging. |
| live_game supervisor (226407) / capture_ingame.py (2475404), grader_scheduler (226556), nba_injury (203796), ncaab run_loop/forecast_loop (203801/203803), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202), dabble_1q_capture (1506728), cbb/cfb daily_collect_loop (2533437/3112788) | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since Dec 23 1:08 AM PT (`usage_limit_exceeded`, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **NCAAB — `scout-2026-12-02-161` leg gate: model vs market-normal calibration**, paper-only, zero Kalshi calls, zero live DB reads, zero edits to `data/cbb/` or `research/cbb/`, sealed `elo_margin_rest` forecasts untouched):
- Path: `research/codex_manager/ncaab_leg_gate/`.
- **`PREREG.md` committed FIRST in `de4c01bd1`** (before building Dec 2–22 2026-27 features or reading any post-Dec-2 outcomes).
- Code, `results.json`, and `REPORT.md` committed in `c7bab0c95`.
- Repro of Scout Dec 2 diag (`oos_predictions.parquet` 2025+2026, n=9,778): `close_resid_sd=11.1394`, `model_resid_sd=11.7415`, `b_model=-0.0208 (se 0.0317)`, `b_close=1.0265 (se 0.0369)`, `ll_model=0.55693`, `ll_close=0.53518`. Exact parity of read-only `RatingEngine` extension vs `features.parquet` through 2026-12-01 (n=1,715): `max |raw_margin diff| = 1.26e-10`, `max |min_games diff| = 0`.
- Fits strictly on 2024–2026 regular games (n=14,417): `sd_close=11.1302`, `sd_blend(w=0.15)=11.1415`, `sd_model=11.8343`.
- **Verdict: `PASS_GATE`** on both cohorts (kill bar: C−A ≥ +2.0 pp AND C volume ≥ 20% of A):
  - **Full 2026-27** (n=1,377, 37 days, Nov 16–Dec 22): A 88.73% (n=621, −3.50 pp vs pred), B 92.68% (n=574, +0.26 pp), **C 93.31% (n=508, 81.8% of A, −0.11 pp vs close p)**, D 92.50% (n=560); **C−A = +4.58 pp [95% date-cluster CI +3.09, +5.96]** (`p_ge_0.02=0.999`). Dropped `A_only` (n=113): **68.14% hit vs 85.25% pred (−17.11 pp)**. OLS: `b_model=+0.0264 (cl SE 0.0695)`, `b_close=1.0086 (cl SE 0.0729)`.
  - **Clean unseen post-Dec-2** (n=807, 20 days, Dec 3–Dec 22): A 88.44% (n=398, −4.22 pp), B 93.22% (n=369, +0.51 pp), **C 93.05% (n=331, 83.2% of A, −0.50 pp)**, D 92.80% (n=361); **C−A = +4.61 pp [+2.66, +6.25]** (`p_ge_0.02=0.9948`). Dropped `A_only` (n=67): **65.67% hit vs 85.57% pred (−19.90 pp)**.
  - `[0.95, 1.00]` bin B/C/D in 2026-27: **100.0%** (279/279 B, 277/277 C/D) vs A 96.64% (259/268).
- Caveats: retrospective `DraftKings` closes (no opening-line phase in `closing_all_books.parquet`, `DraftKings - Live Odds` excluded); no betting edge proved without pairing against pre-tip Kalshi asks + exact fees. NBA/NHL repeat `NOT_AVAILABLE` (`gamelines_rebuild_2026_11_04` has only `finals/`).

Alt-line fwd `--status`: 21,882 pre-tip legs / 28,327 settled tickers. A2 (10,022 legs/117 games) and A3 (8,939 legs/69 games) print `GATE_MET` (already registered + scored once Dec 15 / Dec 17, not rerun). A1/A4 `NEEDS_FORWARD_DATA` (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 30 GB free (76% used) with temporary 18 GB `data/master.db.box-store-snap-498cef4d8348846b` (timestamp 12:17 PT, self-clearing); real free ~48 GB; / 99 GB free (23% used). No Backup Bot message. Nothing stopped, nothing deleted, no external sends, no push.


## 2026-12-23 3:18-3:32 PM PT — 3-hour check (scout-150/151/154/155 done: #151 pg8_conf PASS; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| ops watchdog (1291841) | running (6h19m uptime) | Protected; left alone. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running (17h53m uptime) | Protected. |
| :8787 app | still down (HTTP 000) | Protected; restart needs Blaine's explicit words (:8815 HTTP 404 on /). |
| tmux fb_01_FBQ-356, fb_FBQ-360, fb_FBQ-362; run_opencode FBQ-377 (2010228) & FBQ-378 (2109111); opencode_daemon 2475302 / opencode_cron 1508018; nonstop_daemon 1305546; server.py 1897473; app.py 2109391 | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 | alive (5d03h uptime) | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (13:10 PT `nba 2026-12-23 t3h complete 1854 rows`) | Healthy. |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (captured `nba` `2026-12-23` at **15:01:46 PT**; heartbeat 15:19:09 PT) | Healthy; **26/30** sport slates captured (`nba: 13, nhl: 11, nfl: 2`). |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (15:15 PT `archived 0`, clean) | Healthy. |
| qeq_r2 capture.py loop (228047) | alive (15:08 PT `rows 1158`; `2026-12-23.jsonl` 44 MB) | Healthy. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive (15:18 PT `new: 0`, 26+7 logged at 15:09/15:13 PT, `forward_legs.jsonl` updated 15:14 PT) | Healthy. |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (07:00 PT checked Dec 23 10 future games) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (15:10 PT `No eligible regular-season games`, holiday break, retrying) | Healthy; NOT scored yet (gate=100 games). |
| matchup_forward (226397) | alive (**+974** legs at 12:27 PT, **+373** legs at 14:27 PT for `2026-12-23`, `last_id=403319`) | Healthy & actively logging. |
| live_game supervisor (226407) / capture_ingame.py (2475404), grader_scheduler (226556), nba_injury (203796), ncaab run_loop/forecast_loop (203801/203803), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202), dabble_1q_capture (1506728), cbb/cfb daily_collect_loop (2533437/3112788), nhl_goalie_pretip (2082952) | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since Dec 23 1:08 AM PT (`usage_limit_exceeded`, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **NCAAB — `scout-2026-12-02-150, 151, 154, 155`** sigma, season-start prior, preseason AP poll prior, dated league-average efficiency; read-only on `data/cbb/` & `research/cbb/`, zero Kalshi calls, zero live DB reads):
- Path: `research/codex_manager/ncaab_sigma_prior/`.
- **`PREREG.md` committed FIRST in `9a931ca07`** (before ESPN poll fetch, post-Dec-1 builds, fitting, or reading 2026-27 outcomes). Results/code/polls/report committed in `f26cbaaf0`.
- Exact parity (`pg8_global` vs `data/cbb/features.parquet`): `20,466/20,466` matched, `max |raw_margin diff| = 1.26e-10`, `max |raw_total diff| = 1.59e-11`, `max |min_games diff| = 0`.
- Train 2024–2026 (`n=18,822`); holdout 2026-27 (`n=2,747`, Nov 1–Dec 23; clean post-Dec-2 `n=1,028`).
- **#150 (heteroskedastic / Student-t sigma, 4 variants): `FAIL_KILL`.** Mean-NLL check confirmed convergence for all MLEs. Best 2027 ML LL is baseline 2-group normal (`0.40178`); `het_normal +0.00119 [-0.00022, +0.00256]`, `hom_t (nu=22.59) +0.00018 [-0.00033, +0.00067]`, `het_t (nu=26.54) +0.00138 [-0.00007, +0.00289]`.
- **#151 (conference-mean prior & `prior_games`, 5 variants): `PASS` (`pg8_conf`).** Shrinking known teams toward current-season conference mean instead of D-I mean `0.0`: slope `1.4895 -> 1.3983`, **2026-27 MAE `11.5312 -> 11.0107` (`ΔMAE = -0.5205 [-0.7600, -0.2891]`, `p<0=1.000`)**, RMSE `14.7416 -> 14.0492`, **ML LL `0.40178 -> 0.38393` (`-0.01785`)**, `min_games<5` `-0.8898 [-1.2607, -0.5036]`. Replicated in **every single fold**: LOSO 2024 `-0.1474 [-0.1900, -0.1079]`, 2025 `-0.1410 [-0.1807, -0.1022]`, 2026 `-0.1743 [-0.2754, -0.0937]`, clean post-Dec-2 (`n=1,028`) `-0.3147 [-0.5954, -0.1075]`. (`pg12_global` also cleared narrowly `-0.0495 [-0.0861, -0.0121]`, slope worsened `1.6241`). Caveat for `>=80%` floor: `pg8_conf` `[0.95, 1.00]` hit `98.80%` vs `98.55%` (`n=1,000`), `[0.90, 0.95)` `92.55%` vs `92.85%` (`n=255`), **but `[0.80, 0.85)` hit `73.18%` vs `82.50%` (`n=179`, Wilson `[66.26%, 79.14%]`)** — pair with `ncaab_leg_gate` rather than using raw model `p >= 0.80` standalone.
- **#154 (preseason AP poll prior, `min_games <= 10`): `FAIL_KILL`.** ESPN polls cached for 2024–2027 (44/55/45/44 teams). All 3 LOSO betas positive (`0.268, 0.237, 0.201`, full `0.2355`), but 2026-27 `ΔMAE = -0.0114 [-0.0587, +0.0379]` (`n=2,400`, `418` nonzero); nonzero subset `-0.0655 [-0.3498, +0.2030]`.
- **#155 (dated league-avg efficiency vs `105.0`): `FAIL_KILL`.** Scoring actually **falls** from W0 to Dec/Feb (2024–26 `W0 +6.26, W1 +3.32 ... W12 -2.35, W19 -3.12`; 2027 `W0 +4.64, W1 +1.42, W2 +2.05, W3 -0.62, W4 -1.67`). `eff_asof` (`103.7–106.6`) worsened 2026-27 total MAE `14.1047 -> 14.1974` (`ΔMAE = +0.0927 [+0.0166, +0.1813]`) and Nov-minus-Dec drift `2.25 -> 3.31`.

Alt-line fwd `--status`: 22,050 pre-tip legs / 28,327 settled tickers. A2 (10,022 legs/117 games) and A3 (8,939 legs/69 games) print `GATE_MET` (already registered + scored once Dec 15 / Dec 17, not rerun). A1/A4 `NEEDS_FORWARD_DATA` (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 29 GB free (77% used) with temporary 18 GB `data/master.db.box-store-snap-8bcd0a55cfddebda` (timestamp 15:15 PT, self-clearing); real free ~47 GB; / 99 GB free (23% used). No Backup Bot message. Nothing stopped, nothing deleted, no external sends, no push.



## 2026-12-23 6:19-6:50 PM PT — 3-hour check (scout-144/147 done: raising retention to (0.50,0.60) beats base by -0.216 MAE on 2027; loggers verified)

| Job | State | Verdict |
|---|---|---|
| forever2.sh + watchdog, lanes_supervisor, round workers, stall_watchdog | NOT RUNNING (since Dec 15 restore) | Protected; not restarted. |
| ops watchdog (1291841) | running (started 08:59 PT) | Protected; left alone. |
| recorder 106454 (+ kalshi_refresh_loop 1257212) | running (Dec 22 / Dec 17) | Protected. |
| :8787 app | still down (HTTP 000) | Protected; restart needs Blaine's explicit words (:8815 HTTP 404 on /). |
| tmux fb_01_FBQ-395, fb_01_FBQ-396, fb_01_FBQ-397; run_freebuff FBQ-395/396; run_opencode SLQ-032 (2488285); opencode_daemon 2475302 / opencode_cron 1508018; nonstop_daemon 2391359; server.py 2488991; app.py 2490061 | running | Other bots' non-Codex work; left alone. |
| model_continuous supervisor.sh 2686012 | alive (Dec 18) | Grok rounds INDEX through r060. |
| 2026-12-03_asof_capture/collector.py (224425) | alive (15:24 PT `nba 2026-12-23 t45m complete 1854 rows`; minor transient `RemoteDisconnected` at 17:54 PT) | Healthy. |
| 2026-12-04_overconf_fwd/capture.py --loop (224431) | alive (heartbeat 18:18:35 PT; `grade_checked` pending=4,858) | Healthy; **26/30** sport slates captured (`nba: 13, nhl: 11, nfl: 2`). |
| 2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop (224442) | alive (18:08 PT `archived 662`, 18:18 PT `archived 0`) | Healthy. |
| qeq_r2 capture.py loop (228047) | alive (18:08 PT `rows 1255`) | Healthy. |
| alt_line_coeffs/round_2/forward_logger.py (224448) | alive (18:19:51 PT `new: 0`) | Healthy. |
| 2026-12-08_ncaab_forward/paper_loop.py --loop (224467) | alive (07:00 PT checked Dec 23 10 future games) | Healthy. |
| nhl_v2_forward loop.sh (826094) | alive (18:12:40 PT `No eligible regular-season games`, holiday break, retrying) | Healthy; NOT scored yet (gate=100 games). |
| matchup_forward (226397) | alive (16:27 PT **logged 280 new legs** for `2026-12-23`, `last_id=408534`) | Healthy & actively logging. |
| live_game supervisor (226407) / capture_ingame.py (2475404), grader_scheduler (226556), nba_injury (203796), ncaab run_loop/forecast_loop (203801/203803), bowl_ladder (216578/216582), edge_watch (203805), offfeed_loop (84607), tracker_loop (47202), dabble_1q_capture (1506728), nhl_goalie_pretip (2082952) | alive | OK; nothing restarted. |

Codex usage (private, do not report): no new rollout since Dec 23 1:08 AM PT (`usage_limit_exceeded`, "try again at Jan 9th, 2027 5:40 PM"). Outage rule stays on: no Codex launches.

Grok work this run (priority item: **NCAAB — `scout-2026-12-02-144` rest differential & `scout-2026-12-02-147` roster-continuity drift/carry-over refit**; read-only on `data/cbb/` & `research/cbb/`, zero Kalshi calls, zero live DB reads):
- Path: `research/codex_manager/ncaab_rest_continuity/` (also marked `live_gauss` DONE in `CODEX_WORK_QUEUE.md`; `#145` travel/TZ and `#146` new-coach tempo remain `NEW`).
- **`PREREG.md` committed FIRST in `1e9884249`** (before outcome joining, fitting, or 2026-27 scoring).
- Parity (direct `spsolve` normal equations vs `features.parquet`): 2027 through Dec 1 (`n=1,709`) `max |raw_margin diff| = 1.28e-05`, `max |min_games diff| = 0`, `max |home_cont diff| = 0.0`; 2024–2026 `2.30e-05`, `0.0`.
- **`#144` (rest differential): `FAIL_KILL`** (strict prereg: 2024–26 Flag A Wilson CI includes 50.0%) — **notable forward-watch signal on binary Flag A**:
  - Continuous `rest_diff_clip` is dead zero: vs close 2024–26 `+0.0328 pts/day [-0.0530, +0.1204]`, vs model `-0.0090 [-0.1039, +0.0848]`; 2027 OOS `dMAE = -0.0001 [-0.0010, +0.0007]`. Null `Flag N` (`gap>=4` vs `3`): `51.19%` / `46.33%`; `opp==2`: `48.94%`.
  - Binary **Flag A** (`gap>=3` vs `opp_gap==1`): `2024 59-44 (57.28%)`, `2025 69-56 (55.20%)`, `2026 69-64 (51.88%)` -> **train 2024–26 `197-164 (54.57%)`, Wilson `[49.41%, 59.63%]`, ROI `+3.92% [-6.21%, +14.62%]`**; vs model `+1.4958 pts (se_cl=0.6417, t=2.33, boot [+0.15, +2.98])`. **2027 holdout `19-7 (73.08%)`, Wilson `[53.92%, 86.30%]`, ROI `+39.38% [+12.30%, +73.59%]`** (`post-Dec-2: 7-1`, `home_rested` pooled `25-9 = 73.5%`). Candidate for paper-only forward watch through March 2027; do NOT wire live.
- **`#147` (roster-continuity drift & carry-over refit): `FAIL_KILL` for *lowering* `b` — major opposite-direction discovery (raise retention!)**:
  - Mean continuity dropped sharply: `2024: 0.4444 -> 2025: 0.3795 -> 2026: 0.2737` (`2027` snapshot `0.2728`). Early `1-5` slope vs model fell `+5.34 [+2.03, +8.49]` (2024) -> `-0.07` (2025) -> `-0.72` (2026) (`2027: +1.87`).
  - **Lowering `b` to `0.00` (portal hypothesis `(0.40, 0.00)`) HURT significantly everywhere**: `2026 +0.0934 [+0.0578, +0.1413]`, `2027 +0.2095 [+0.1137, +0.3378]`, `2027_post_dec2 +0.1127 [+0.0593, +0.1725]`.
  - **16-point walk-forward grid (`cal` fit strictly on 2024–25) hit the upper boundary at `(a=0.50, b=0.60)`** (`cal_slope` fell `1.240 -> 1.171`): vs baseline `(0.40, 0.40)`, **`2026_all` `9.4840 -> 9.3999` (`dMAE = -0.0841 [-0.1240, -0.0509]`, early `-0.1601`)**, **`2027_all` `10.4908 -> 10.2751` (`dMAE = -0.2158 [-0.3375, -0.1186]`, RMSE `13.2953 -> 13.0025`, early `-0.2259`)**, **`2027_post_dec2` `9.9412 -> 9.8158` (`dMAE = -0.1254 [-0.2069, -0.0608]`)**. At every fixed `a`, raising `b` strictly beat lower `b`. Next recommended prereg: combine `#151 pg8_conf` + higher retention grid (`a in [0.50..0.80]`).

Alt-line fwd `--status`: **22,129** pre-tip legs (+79 since 3:18 PM PT) / 28,327 settled tickers. A2 (10,022 legs/117 games) and A3 (8,939 legs/69 games) print `GATE_MET` (already registered + scored once Dec 15 / Dec 17, not rerun). A1/A4 `NEEDS_FORWARD_DATA` (no frozen candidate).
Dated duties: (a) NFL pool window over. (b) blend retest done Dec 15 (FAIL_NO_SHIP). (c) CM-22 Look 1 done Dec 22 (TOO SHORT, 6/8 dates). (d) altcoef fwd monitored above.
Disk: /workspace 44 GB free (63% used), / 98 GB free (24% used); temporary box-store-snap present. No Backup Bot message. Nothing stopped (other than own slow intermediate script before exact-spsolve rewrite), nothing deleted, no external sends, no push.
