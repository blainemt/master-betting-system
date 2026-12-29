# CLA-270 scripts: evidence-status prototype ("5. Status at 5:23 PM PT")

Shadow and research only. Nothing here opens a database, places a bet, sends an RFQ or edits production code.

**What ran and what did not.** Every output in this folder was produced by the jq programs (`*.jq`), pasted inline into `jq` on 2026-12-27 between about 09:00 and 09:25 PT. `evidence_status.py` and `test_evidence_status.py` were written against those programs and **have never been executed**: every `python3` form was refused in this runner. The first run of the unittest file is the parity check of the port.

## Files

| File | Rows | What it is |
|---|---|---|
| `stage_a_events.jq` | 1 line | `jq -R -c`: worker log lines and `runs.jsonl` lines to start/end events |
| `stage_a_queue_items.jq` | 1 line | `jq -c`: `queue.json` items to flat rows tagged `q:1` |
| `stage_a_fb_events.jq` | 3 lines | Three separate programs, one per line: (1) `ls -l --time-style=full-iso` line of the Freebuff queue file to an `added` event, (2) daemon log `launched` line to a `start` event, (3) the job's `status.json` to an `end` event |
| `stage_a_report_files.jq` | 1 line | `jq -R -c`: `ls -l --time-style=full-iso` of the reports folder to `{id, file, size, mt}` |
| `stage_a_jobs.jq` | 2 lines | Line 1 (`jq -s -c`): pair events into attempts and join to queue items. Line 2 (`jq -s -c`): attach `report_mt`, `report_size` |
| `stage_b_status_asof.jq` | 1 line | `jq -s -c`: one row per job per checkpoint. Same `status_asof` as Stage C plus `runner`, `worker`, `since` |
| `stage_c_rule_status.jq` | 1 line | `jq -s -c` over `rule_registry.json` + `jobs.jsonl`: rule evidence status and action per checkpoint |
| `stage_d_leg_status.jq` | 1 line | `jq -s -c` over rule rows + cell table + legs: leg shadow rows |
| `cell_status.jq` | 1 line | `jq -s -c`: class-cell table (sport, class, ask band) |
| `wf_status_label.jq` | 1 line | `jq -s -c`: walk-forward cell label for each graded leg from earlier slates only |
| `wf_status_score.jq` | 1 line | `jq -s -c`: hit rate, gap to mid, date-clustered SE, Brier and contrasts by label |
| `gate_panel.jq` | 1 line | `jq -s -c`: descriptive scoring of the candidate pool by gate bucket |
| `rule_registry.json` | 16 rules | Hand-written registry: GB-145 claims, linked jobs, verdicts and the grade of each source |
| `stage_a_events.jsonl` | 917 | Events (snapshot of the logs at about 09:10 PT) |
| `stage_a_fb_events.jsonl` | 3 | Freebuff multiplier job: added, start, end |
| `stage_a_queue_items.jsonl` | 290 | Queue items |
| `stage_a_report_files.jsonl` | 267 | Report files with modification time |
| `jobs.jsonl` | 291 | Job table with attempts and report file time |
| `shadow_job_status.jsonl` | 1,164 | Stage B, 291 jobs at four checkpoints, schema `cla270.evidence_status.job.v1` |
| `shadow_rule_status.jsonl` | 64 | Stage C, 16 rules at four checkpoints, schema `cla270.evidence_status.rule.v1` |
| `cell_status_2026-12-27.jsonl` | 42 | Cell table built through the Dec 26 slate |
| `shadow_leg_status_2026-12-27.jsonl` | 1,295 | Stage D, Dec 27 tracked legs, schema `cla270.evidence_status.leg.v1` |
| `wf_status_legs.jsonl` | 16,267 | Walk-forward labelled legs |
| `res_wf_status.json`, `res_gate_panel.json` | 1 each | Score outputs |
| `evidence_status.py` | | Python port (stdlib only, 3.9+). Never executed |
| `test_evidence_status.py` | | unittest against the jq-produced fixtures. Never executed |
| `tests/` | | Fixtures and expected outputs, listed below |

`tests/`: `fixture_jobs.jsonl` (8 wave-1 jobs + `SYN-1..5`), `expected_status_asof.json` (two checkpoints), `fixture_events_raw.txt` (25 real log lines), `expected_events.jsonl` (24), `fixture_queue_items.jsonl` (10), `expected_jobs_from_events.jsonl` (10), `expected_rule_status.json` (4 checkpoints, rule to `[evidence_status, action]`), `fixture_rule_rows.jsonl` (16, checkpoint 09:09), `fixture_cells.jsonl` (42), `fixture_legs.jsonl` (12 real + 4 synthetic), `expected_leg_rows.jsonl` and `expected_leg_gate.jsonl` (16 each).

## Rebuild commands

`S` is this folder, `A` is `research/claude_architect`, `F` is `research/freebuff_runs`. Where `jq -f` is allowed, use the form shown. In the Claude Architect parallel runner `jq -f` is refused: paste the file body between single quotes instead (the programs hold no single quote). For a file with several lines, take line N with `sed -n 'Np'`.

```
# Stage A
cat A/worker2.log A/worker3.log A/worker4.log A/worker5.log A/worker6.log A/worker7.log A/worker8.log A/runs.jsonl \
  | jq -R -c -f S/stage_a_events.jq > S/stage_a_events.jsonl
jq -c -f S/stage_a_queue_items.jq A/queue.json > S/stage_a_queue_items.jsonl
ls -l --time-style=full-iso F/queue/launched/00_FBQ-821_kalshi_combo_multiplier_near_guaranteed_legs.txt \
  | jq -R -c '<line 1 of stage_a_fb_events.jq>' > S/stage_a_fb_events.jsonl
grep -h -E "PST launched P[0-9] 00_FBQ-821" F/logs/nonstop_daemon.log \
  | jq -R -c '<line 2 of stage_a_fb_events.jq>' >> S/stage_a_fb_events.jsonl
jq -c '<line 3 of stage_a_fb_events.jq>' F/logs/00_FBQ-821_kalshi_combo_multipli.status.json >> S/stage_a_fb_events.jsonl
ls -l --time-style=full-iso A/reports/ | grep -i -E " cla-[0-9]+_.*\.md" \
  | jq -R -c -f S/stage_a_report_files.jq > S/stage_a_report_files.jsonl
cat S/stage_a_events.jsonl S/stage_a_fb_events.jsonl S/stage_a_queue_items.jsonl \
  | jq -s -c '<line 1 of stage_a_jobs.jq>' > S/jobs_tmp.jsonl
cat S/stage_a_report_files.jsonl S/jobs_tmp.jsonl | jq -s -c '<line 2 of stage_a_jobs.jq>' > S/jobs.jsonl

# Stage B, C, D
jq -s -c -f S/stage_b_status_asof.jq S/jobs.jsonl > S/shadow_job_status.jsonl
cat S/rule_registry.json S/jobs.jsonl | jq -s -c -f S/stage_c_rule_status.jq > S/shadow_rule_status.jsonl
jq -s -c -f S/cell_status.jq A/reports/CLA-262_scripts/legs_panel.jsonl > S/cell_status_2026-12-27.jsonl
cat S/shadow_rule_status.jsonl S/cell_status_2026-12-27.jsonl A/reports/CLA-262_scripts/legs_d27.jsonl \
  | jq -s -c -f S/stage_d_leg_status.jq > S/shadow_leg_status_2026-12-27.jsonl

# Walk-forward and descriptive scoring
jq -s -c -f S/wf_status_label.jq A/reports/CLA-262_scripts/legs_panel.jsonl > S/wf_status_legs.jsonl
jq -s -c -f S/wf_status_score.jq S/wf_status_legs.jsonl > S/res_wf_status.json
jq -s -c -f S/gate_panel.jq S/wf_status_legs.jsonl > S/res_gate_panel.json

# Python (not run here)
python3 evidence_status.py jobs --logs A/worker*.log A/runs.jsonl --queue-items S/stage_a_queue_items.jsonl \
  --extra-events S/stage_a_fb_events.jsonl --report-files S/stage_a_report_files.jsonl
python3 evidence_status.py status --jobs S/jobs.jsonl --asof 2026-12-26T17:23:30-08:00
python3 evidence_status.py rules --registry S/rule_registry.json --jobs S/jobs.jsonl --asof 2026-12-27T09:09:00-08:00
python3 evidence_status.py legs --rules S/shadow_rule_status.jsonl --cells S/cell_status_2026-12-27.jsonl \
  --legs A/reports/CLA-262_scripts/legs_d27.jsonl --asof 2026-12-27T09:09:00-08:00
python3 -m unittest -v test_evidence_status.py
```

The checkpoint list (four timestamps) is written inside `stage_b_status_asof.jq` and `stage_c_rule_status.jq`; the Stage D timestamp is the string at the start of `stage_d_leg_status.jq`. Change them there. The logs and `queue.json` keep growing, so a rebuild later than 09:10 PT on Dec 27 gives more events and more reported jobs; statuses at the three earlier checkpoints should not change, with the one exception noted under "Known weak points".

## Check values

| Check | Value |
|---|---|
| Events | 917 (parallel: 415 start, 226 completed, 12 failed, 170 lockout; serial: 47 start, 34 completed, 5 error with report, 1 failed without report, 5 lockout, 2 timeout) |
| Jobs | 291 (290 queue items + the Freebuff multiplier job); 271 with at least one logged attempt |
| Queue parity | Of 262 queue items marked completed, 259 match the log on finish time within 2 s and 257 on start time. The three misses are CLA-001 (logged `failed_no_report`) and CLA-042, CLA-144 (logged `timeout`, report written) |
| Report files | 267 jobs with a file; all 262 completed jobs have one |
| Job status rows | 1,164. At 17:23:30 Dec 26: 7 running, 1 queued, 71 reported, 212 not yet queued. At 18:14:00: 79 reported. At 01:37 Dec 27: 180 reported, 7 running, 21 queued. At 09:09: 263 reported, 8 running, 20 queued |
| Section 5 | At 17:23:30: CLA-072 running on the serial runner since 17:22:47; CLA-073 to CLA-078 running on parallel workers 5, 2, 3, 4, 7, 8 since 17:23:06; the Freebuff job queued (launched 17:55:40, finished 18:13:58) |
| Rule rows | 64. Actions at 17:23:30: 4 enforce, 12 shadow only. At 18:14: 5 enforce, 3 enforce with condition, 8 shadow only (after the registry correction of 09:26 PT, which codes CLA-072's real-fill table as a verdict on G01, G04 and G05; 52 evidence entries, 37 verdicts). At 01:37 and 09:09 Dec 27: 6 enforce, 5 enforce with condition, 2 do not use, 1 no credit, 2 shadow only |
| Cell table | 42 cells: 19 CLEARED, 20 PENDING, 3 WATCH, 0 FAILING |
| Walk-forward legs | 16,267 over 22 slates: CLEARED 9,695, PENDING 4,527, WATCH 2,045, FAILING 0 |
| Leg rows, Dec 27 | 1,295: 547 allow, 16 shadow, 732 block. Allowed at mid 0.90+: 180 legs, 117 player units, 18 games, mids sum to 166.28 |
| Leg fixture | 16 rows: 6 allow, 3 shadow, 7 block |

## Known weak points

- **Report evidence from the file time is not stable.** `report_mt` is the file's current modification time. When a brief is re-run and overwrites its report, the file evidence for earlier checkpoints disappears. A `timeout` run that wrote its report (CLA-042, CLA-144) counts as reported only through this fallback, because `timeout` is not in the list of report-bearing outcomes. Carrying `report_written` from `runs.jsonl` into the attempt would fix both.
- **`cell_status.jq` classifies on z rounded to two decimals; `wf_status_label.jq` classifies on the unrounded z.** A cell with z between −1.005 and −1.000 or between −1.000 and −0.995 can get different labels from the two programs. No cell sits there today (the three WATCH cells are at −1.06, −1.08 and −1.47).
- **Stage D reason labels.** A YES prop without `*PROT` is blocked with the label `G13_definition:yes_prop_without_prot`, although the rule behind it is G06. The pregame block is unconditional, while the empty-book veto waits for G13's condition to be active.
- **jq `null < number` is true.** In Stage D a protected YES with a null ask would be routed to shadow, not block. It cannot happen for rows with `ok` true in today's file. The port reproduces the jq behaviour (`jq_lt`).
- The fixture leg class `PROT_FLOOR_YES` is synthetic: the tracker panel holds no eligible protected YES rows, so that gate branch is exercised only by the two synthetic rows.
