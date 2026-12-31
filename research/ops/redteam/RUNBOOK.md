# Red-team runbook (Pessimist)

Cycle 1 written Wednesday Dec 30, 2026, about 9:46 PM PT.
The recurring routine runs every 4 hours and should only dispatch and collect.
Do the heavy analysis on a free lane. Do not rerun a heavy local scan unless every usable lane refused the job.

Hard limits for every cycle: never write or lock live DBs; never recursive grep over data/ or *.db; never touch the recorder, port :8787, forever2.sh, or any git-tracked source file; no bets; no pushes; no messages outside the team; local commit only with git commit --only. Do not run the daex CLI: DAEX notes say any daex command can restart the local brain on :8787.

## 1. Collect first

Read research/ops/redteam/lane_dispatch_log.jsonl. For each row whose status is queued or running, check the result path below. If the result exists, set status to collected and use it. If the prompt is still in the queue, leave it. If it was launched and no result exists after two cycles, mark the lane failed for that job and do a lean local check.

### Freebuff / OpenCode queue (verified intake)

Verified Dec 30, 2026, 21:41-21:43 PT.

- Drop a brief as a .txt file in research/freebuff_runs/queue/.
- Filename must start with FBQ- if OpenCode should be allowed to claim it. OpenCode claims only names whose prefix, after an optional leading digits_, is FBQ-, SLQ-, DISC-, GH-, XRES-, EXT-, or NFL-, and only .txt. A name starting with RT- is invisible to OpenCode. Freebuff's nonstop_daemon.py accepts any .txt, .md, or .prompt.
- Do not prefix 00_FBQ- or 01_FBQ-. Those jump the priority tier ahead of other bots' work.
- Within the default tier, files are taken in sorted filename order. Cycle 1's brief was last of the queued files, so expect it to wait behind the existing FBQ backlog.
- done_file: must be a bare filename, in the first 40 lines. nonstop_daemon.detect_done_file returns None if the value contains "/". A relative done-file is resolved under research/freebuff_runs/.
- The brief must pass: python3 research/freebuff_runs/validate_queue_brief.py <file>
  Required sections: Objective / Hypothesis, Data & Fixed Split, Output Artifacts, Pass/Fail Gate, Hard Limits.

Dispatch:

    cp research/ops/redteam/lane_briefs/<brief>.txt research/freebuff_runs/queue/

Collect next cycle:

    ls -l research/freebuff_runs/queue/<brief>.txt research/freebuff_runs/queue/launched/*<brief>*
    ls -l research/freebuff_runs/<done_file>
    ls -l research/freebuff_runs/logs/<launched-name>.status.json
    grep <brief-id> research/freebuff_runs/logs/nonstop_daemon.log research/freebuff_runs/logs/opencode_daemon.log

Still in queue/ means not started. In queue/launched/ means claimed. The done file under research/freebuff_runs/ is the result. Also look for the Output Artifacts paths named in the brief.

Cycle 1 job, queued 21:43 PT and still waiting at 21:43 PT:

- prompt: research/freebuff_runs/queue/FBQ-RT-20261230-C1_gate_model_vs_logged_model_calibration.txt
- done_file: research/freebuff_runs/rt_20261230_c1_gate_model_vs_logged_model_calibration.md
- requested copy: research/ops/redteam/lane_results/RT-20261230-C1_gate_model_vs_logged_model_calibration.md
- log: research/ops/redteam/lane_dispatch_log.jsonl
- topic: whether the mandatory gate's game_line_model probability is overconfident on sharp-sourced spread and team-total legs whose logged model_p is below the ask.

An earlier drop named RT-20261230-C1_... was renamed to the FBQ-RT- name before it was claimed, and its done_file path contained slashes, which the daemon ignores. Do not repeat that.

### DAEX lanes 1-3 (intake exists, collect path not verified)

- Intake: write a .md file into research/daex_cloud/queue/. The daemon daex_247_daemon.py takes every *.md there. If fewer than 3 files are queued it writes its own auto-NNNNNN filler briefs.
- Observed Dec 30 evening: lanes 1-3 (tisa1c3qka, 00rgvozd9z, 6z9sbpegsu) finished dispatched tasks in 2-3 minutes and logged "finished quickly; backing off 1800s". They then logged "is asleep; waking" through 21:42 PT.
- Results are written on the cloud computer under outputs/daex247_<seq>_<name>. No local copy of daex247_01609 was found. Newest local outputs dir was research/daex_cloud/outputs/wave9 at 20:58 PT.
- Do not queue red-team work here until a finished task shows up as a local file under research/daex_cloud/outputs/. Do not call the daex CLI.
- Check:

    ls -lt research/daex_cloud/queue research/daex_cloud/dispatched | head
    tail -20 research/daex_cloud/daex_247_daemon.log
    ls -lt research/daex_cloud/outputs | head

### Claude Duet via Claude Bridge (not dispatchable from this bot)

- Claude CLI workers are paused by research/claude_architect/CLAUDE_CLI_PAUSE.json until 2027-01-06 01:00 PT.
- The Duet handoff is /workspace/claude_bridge_duet_cb6/DUET_RESEARCH_QUEUE_20261230.md. It tells Duet to save reports to a Drive folder and note them on a Jetpost note. That is an external send. This bot must not upload or post it.
- A cycle may write a brief under research/ops/redteam/lane_briefs/ and ask the parent to route it through Claude Bridge. Collect only if a report later appears locally, for example under research/claude_architect/reports/ or research/ops/redteam/lane_results/.

### Agent37 (verified dry-run only; spends prepaid balance)

- Status, read-only: python3 research/agent37_fleet/agent37_runner.py status
- Plan without creating sandboxes, verified Dec 30 21:43 PT:

    bash research/model_researcher/cos108_offload.sh plan --script research/ops/redteam/calibration_bands.py --memory 4 --timeout 300

  Result: dry_run true, provider agent37, worst_case_cost_usd 0.001185. It also printed local MemAvailable 3062 MiB, below the 3 GiB floor, so do not run heavy Python locally.
- Submit spends the prepaid Agent37 balance:

    bash research/model_researcher/cos108_offload.sh submit --script <script> --memory 4 --timeout 300 --output-dir research/ops/redteam/lane_results/<job>

- Queue form used by the 247 daemon: drop a JSON spec in research/freebuff_runs/fbq_agent37_247_work/queue/. Sample fields: batch_id, manifest, output_dir, parallel, memory, timeout, total_budget, pip. Collect summary.json in that output_dir. This cycle did not submit a paid batch, because the cycle's analysis was already finished locally before the steering note and the remaining follow-up is a research brief, not a shardable sweep.
- Cycle 1 did not queue an Agent37 job.

## 2. Pick the next area

Rotate this list. Skip an area whose queue entry was filed in the last 24 hours, unless its verification failed.

1. side-first errors
2. calibration drift in the 85-95% band
3. unmodeled or stale markets
4. correlation blind spots
5. injury/lineup misses
6. line-move and fill-discount leaks
7. placer/builder bugs
8. rule drift vs CURRENT_RULES_SHORT.md
9. idle lanes/bots

Cycle 1 attacked 7 (RT-20261230-01), 4 (RT-20261230-02), 6 (RT-20261230-03), and 9 (RT-20261230-04). Next cycle should start at 1, 2, 3, 5, or 8, and collect FBQ-RT-20261230-C1, which is the calibration follow-up for area 2.

## 3. Queue format

research/ops/nightly_fix_queue.md. One block per hole:

- ID: RT-YYYYMMDD-NN
- found_at
- area
- hole
- evidence (paths, counts, dates, example ids)
- impact
- owner (Bet Placer, Slate Planner, Right-Tail & Calibration Lead, Correlation Analyst, Injury & Lineup Watcher, Kalshi Market Scout, Issues, Bugs, Backup)
- proposed fix
- fix status: open / patch-proposed / routed / fixed-verified
- verification (a command the 11:30 PM nightly recap can run)

Code fixes stay as proposed diffs under research/ops/redteam/patches/. Do not apply them to tracked source.

## 4. Local helpers

- research/ops/redteam/extract_leg_grades.py regenerates research/ops/redteam/leg_grades_latest.jsonl (about 15 MB, not committed).
- research/ops/redteam/calibration_bands.py
- research/ops/redteam/ladder_audit.py
- research/ops/redteam/shared_miss_audit.py
- research/ops/redteam/gate_replay_sharp.py (calls check_leg, not gate_legs, so it does not append gate rejection logs)
- research/ops/redteam/patches/RT-20261230-01_repro.py
- research/ops/redteam/patches/RT-20261230-02_repro.py
- research/ops/redteam/patches/RT-20261230-03_repro.py

## Cycle 2 (Dec 31, 2026, ~12:20 AM PT)

- Collected: FBQ-RT-20261230-C1 still queued, not launched (12th of 24 queued .txt). Leave it.
- Attacked area 1 (side-first errors): RT-20261231-01. Dispatched FBQ-RT-20261231-C2 to the Freebuff/OpenCode queue (collect: research/freebuff_runs/rt_20261231_c2_side_first_conviction_outcomes.md).
- Re-checked RT-20261230-04: DAEX lanes failing cloud auth (REPORT MISSING x3 at 00:17 PT). Still do not queue on DAEX.
- Next cycle: collect C1 and C2; attack area 8 (rule drift) or 3; skip 1, 2, 4, 5, 6, 7, 9 (filed within 24 h).
- Helper: research/ops/redteam/patches/RT-20261231-01_repro.py [slate_date]

