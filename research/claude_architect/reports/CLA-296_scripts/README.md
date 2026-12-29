# CLA-296 scripts: follow-through on the CLA-270 evidence-status prototype

Shadow and research only. Nothing here opens a database, places a bet, sends an RFQ or edits production code. No result for a game on or after 2026-12-27 was opened: the Dec 27 ticket files hold pre-bet fields only (ticker, side, bid, ask, start time, leg type), and every graded number is from slates through Dec 26.

**What ran and what did not.** Every output in this folder was produced by the jq programs (`*.jq`), pasted inline into `jq` on 2026-12-27 between about 14:05 and 14:35 PT. `evidence_status_v2.py` and `test_evidence_status_v2.py` were written against those programs and **have never been executed**: every `python3` form was refused in this runner. The first run of the unittest file is the parity check of the port.

## Files

| File | Rows | What it is |
|---|---|---|
| `stage_a_events_v2.jq` | 1 line | `jq -R -c`: worker log lines and `runs.jsonl` lines to start/end events. New against CLA-270: `rw` (report written) and `bytes` |
| `stage_a_jobs_v2.jq` | 2 lines | Line 1 (`jq -s -c`): pair events into attempts (carrying `rw`) and join to queue items. Line 2 (`jq -s -c`): attach `report_mt`, `report_size` |
| `stage_b_status_asof_v2.jq` | 1 line | `jq -s -c`: one row per job per checkpoint (five checkpoints). A report-bearing attempt is `completed`, `error_with_report` or any attempt with `rw` true. Adds `report_src` (`log`, `queue_file`, `file_mtime`) |
| `registry_merge_v2.jq` | 1 line | `jq -s -c` over the CLA-270 registry and the two audit files: audited verdict replaces the registry verdict, new (rule, job) entries are appended |
| `stage_c_rule_status_v2.jq` | 1 line | `jq -s -c` over `rule_registry_v2.json` + `jobs_v2.jsonl`: evidence status is the more cautious of the last two verdicts by first report time; a condition is live once any SUPPORTED, CONDITIONAL or REJECTED verdict is reported |
| `stage_d_leg_status_v2.jq` | 1 line | `jq -s -c` over rule rows + cell table + candidate legs. Gate order: no quote, unprotected YES prop (label names G06), definition, pregame, NCAAB, G06 secure ask, G03 NO ceiling, empty book |
| `ticket_leg_gate_v2.jq` | 1 line | `jq -c` over `data/real_kalshi_combos.jsonl`: Dec 27 placement rows to one gated row per ticket-leg. Reads pre-bet fields only; start time parsed from the first 16 characters of `start_utc` |
| `ticket_status_v2.jq` | 2 lines | Line 1 (`jq -c` over the ledger): ticket meta (tag, time, stake, posted multiple, target). Line 2 (`jq -s -c` over meta + ticket-leg rows): one row per ticket |
| `ticket_prebet_aggregate.jq` | 1 line | `jq -s -c` over meta + ticket-leg rows: totals, unique legs, registered sums |
| `g06_walkforward.jq`, `g06_walkforward_pool.jq` | 1 line each | Walk-forward of the protected-floor secure-ask cut on placed legs through Dec 26, and the date-clustered pooling |
| `stage_a_events_v2.jsonl` | 1,412 | Events (snapshot of the logs at about 14:08 PT) |
| `stage_a_queue_items_v2.jsonl` | 320 | Queue items |
| `stage_a_report_files_v2.jsonl` | 295 | Report files with modification time |
| `jobs_v2.jsonl` | 321 | Job table: 320 queue items + the Freebuff multiplier job, 710 attempts |
| `shadow_job_status_v2.jsonl` | 1,605 | 321 jobs at five checkpoints, schema `cla296.evidence_status.job.v2` |
| `registry_audit_k3.jsonl` | 13 | Audit of the 13 verdicts CLA-270 took from one-line summaries (written by a fork from the report texts) |
| `registry_audit_k4_wave4.jsonl` | 46 | Audit of first-wave reports, CLA-124 and the prototype wave (written by a fork from the report summaries) |
| `rule_registry_v2.json` | 16 rules | 88 evidence entries, 76 verdicts |
| `shadow_rule_status_v2.jsonl` | 80 | 16 rules at five checkpoints, schema `cla296.evidence_status.rule.v2` |
| `shadow_leg_status_v2_2026-12-27.jsonl` | 1,295 | Dec 27 candidate legs under the corrected gate, schema `cla296.evidence_status.leg.v2` |
| `ticket_meta_2026-12-27.jsonl` | 23 | Tag, time, stake, posted multiple, target multiple |
| `shadow_ticket_leg_status_2026-12-27.jsonl` | 1,689 | Ticket-legs of the 23 Dec 27 tickets, schema `cla296.evidence_status.ticket_leg.v2` |
| `shadow_ticket_status_2026-12-27.jsonl` | 23 | One row per ticket, schema `cla296.evidence_status.ticket.v2` |
| `res_ticket_prebet_2026-12-27.json` | 1 | Aggregates and registered sums (ungraded) |
| `res_g06_walkforward.json` | 5 test dates | Walk-forward detail (sums, not means, for `res`, `b_ask`, `b_adj`, `b_adj3`) |
| `evidence_status_v2.py` | | Python port (stdlib only). Never executed |
| `test_evidence_status_v2.py` | | unittest against the jq-produced files. Never executed |
| `tests/` | | Fixtures and expected outputs, listed below |

`tests/`: `fixture_events_raw_v2.txt` (7 real log lines: four parallel-runner lines, two serial `timeout` ends with `report_written` true, one serial lockout), `expected_events_v2.jsonl` (7), `fixture_jobs_v2.jsonl` (CLA-001, CLA-042, CLA-072, CLA-213 and the Freebuff job), `expected_status_asof_v2.jsonl` (25 = 5 jobs × 5 checkpoints), `expected_rule_status_v2.json` (checkpoint to rule to `[evidence_status, action, contested_last2]`), `fixture_ticket_legs.jsonl` (12 real ticket-leg rows: seven allowed classes, two G06 shadows, two width blocks, one ask-over-98c block), `expected_ticket_leg_gate.jsonl` (12), `expected_ticket_status.jsonl` (23), `expected_g06_walkforward.json` (copy of `res_g06_walkforward.json`).

## Rebuild commands

`S` is this folder, `A` is `research/claude_architect`, `P` is `A/reports`. Where `jq -f` is allowed, use the form shown. In the Claude Architect parallel runner `jq -f` is refused: paste the file body between single quotes instead (the programs hold no single quote). For a file with two lines, take line N with `sed -n 'Np'`.

```
# Stage A
cat A/worker2.log A/worker3.log A/worker4.log A/worker5.log A/worker6.log A/worker7.log A/worker8.log A/runs.jsonl \
  | jq -R -c -f S/stage_a_events_v2.jq > S/stage_a_events_v2.jsonl
jq -c '<P/CLA-270_scripts/stage_a_queue_items.jq, without the inputs field>' A/queue.json > S/stage_a_queue_items_v2.jsonl
ls -l --time-style=full-iso P/ | grep -i -E " cla-[0-9]+_.*\.md" \
  | jq -R -c -f P/CLA-270_scripts/stage_a_report_files.jq > S/stage_a_report_files_v2.jsonl
cat S/stage_a_events_v2.jsonl P/CLA-270_scripts/stage_a_fb_events.jsonl S/stage_a_queue_items_v2.jsonl \
  | jq -s -c '<line 1 of stage_a_jobs_v2.jq>' > S/jobs_tmp.jsonl
cat S/stage_a_report_files_v2.jsonl S/jobs_tmp.jsonl | jq -s -c '<line 2 of stage_a_jobs_v2.jq>' > S/jobs_v2.jsonl

# Stage B, registry, Stage C, Stage D
jq -s -c -f S/stage_b_status_asof_v2.jq S/jobs_v2.jsonl > S/shadow_job_status_v2.jsonl
jq -s -c -f S/registry_merge_v2.jq P/CLA-270_scripts/rule_registry.json S/registry_audit_k3.jsonl S/registry_audit_k4_wave4.jsonl \
  > S/rule_registry_v2.json
cat S/rule_registry_v2.json S/jobs_v2.jsonl | jq -s -c -f S/stage_c_rule_status_v2.jq > S/shadow_rule_status_v2.jsonl
cat P/CLA-270_scripts/shadow_rule_status.jsonl P/CLA-270_scripts/cell_status_2026-12-27.jsonl P/CLA-262_scripts/legs_d27.jsonl \
  | jq -s -c -f S/stage_d_leg_status_v2.jq > S/shadow_leg_status_v2_2026-12-27.jsonl

# Dec 27 placed tickets, pre-bet fields only
jq -c -f S/ticket_leg_gate_v2.jq data/real_kalshi_combos.jsonl > S/shadow_ticket_leg_status_2026-12-27.jsonl
jq -c '<line 1 of ticket_status_v2.jq>' data/real_kalshi_combos.jsonl > S/ticket_meta_2026-12-27.jsonl
cat S/ticket_meta_2026-12-27.jsonl S/shadow_ticket_leg_status_2026-12-27.jsonl \
  | jq -s -c '<line 2 of ticket_status_v2.jq>' > S/shadow_ticket_status_2026-12-27.jsonl
cat S/ticket_meta_2026-12-27.jsonl S/shadow_ticket_leg_status_2026-12-27.jsonl \
  | jq -s -c -f S/ticket_prebet_aggregate.jq > S/res_ticket_prebet_2026-12-27.json

# Protected-floor walk-forward (placed legs through Dec 26)
jq -s -c -f S/g06_walkforward.jq P/CLA-276_scripts/ledger.jsonl > S/res_g06_walkforward.json
jq -c -f S/g06_walkforward_pool.jq S/res_g06_walkforward.json

# Python (not run here)
python3 -m unittest -v test_evidence_status_v2.py
```

Notes on the commands as actually run:

- Stage D v2 was run against the **CLA-270** rule rows at the 09:09 checkpoint, so that its counts can be compared with CLA-270 row for row. The thresholds it reads (0.96, 0.98, 0.30) are the same in `shadow_rule_status_v2.jsonl`.
- The checkpoint list (five timestamps) is written inside `stage_b_status_asof_v2.jq` and `stage_c_rule_status_v2.jq`; the Stage D timestamp is the string at the start of `stage_d_leg_status_v2.jq`.
- `ticket_leg_gate_v2.jq` hard-codes its thresholds (ask under 0.795, ask over 0.985, width over 0.045, protected YES under 0.955, NO ceiling at 0.975 or more, bid under 0.30) with half-cent tolerances for float prices, and the 0.061 protected-floor haircut from the walk-forward's Dec 26 row. It does not read the rule rows.
- The logs and `queue.json` keep growing, so a later rebuild gives more events and more reported jobs.

## Check values

| Check | Value |
|---|---|
| Events | 1,412 (parallel: 649 start, 248 completed, 12 failed, 382 lockout; serial: 61 start, 38 completed, 11 error with report, 1 failed without report, 8 lockout, 2 timeout with report written) |
| Jobs | 321 (320 queue items + the Freebuff multiplier job); 301 with at least one logged attempt; 710 attempts |
| Job status rows | 1,605. At 17:23:30 Dec 26: 7 running, 1 queued, 71 reported, 242 not yet queued. At 18:14: 79 reported. At 01:37 Dec 27: 180 reported, 7 running, 21 queued. At 09:09: 263 reported, 8 running, 20 queued. At 14:05: 293 reported, 8 running, 20 queued |
| Queue parity | Of 288 queue items marked completed, 287 match the log on finish time within 2 s; all 288 have a report. The one miss is CLA-001 (logged `failed_no_report`, report known from the file time only). CLA-042 and CLA-144 now match through `rw` |
| Failed in the queue, reported in the log | CLA-213, CLA-277, CLA-278, CLA-279 |
| Registry v2 | 16 rules, 88 evidence entries over 34 jobs, 76 verdicts (37 conditional, 29 supported, 6 rejected, 4 null), 12 design. Verdict grades: 56 report read, 16 note read, 4 closing summary read. Six entries changed verdict: G06/CLA-078, G08/CLA-074, G08/CLA-179, G09/CLA-075, G11/CLA-077, G13/CLA-214 |
| Rule rows | 80. Actions at 14:05 Dec 27: 6 enforce (G04, G06, G12, G14, G15, G16), 6 enforce with condition (G01, G03, G05, G07, G09, G13), 3 do not use (G02, G08, G11), 1 shadow only (G10) |
| Candidate-leg gate, Dec 27 | 1,295: 547 allow, 16 shadow, 732 block. Block reasons: 445 `G06_yes_prop_without_prot`, 276 ask outside 80–98c, 3 ask outside and over-wide, 8 over-wide |
| Ticket-legs, Dec 27 | 1,689 on 23 tickets: 675 allow, 858 shadow (protected YES under the secure ask), 147 width over 4c, 9 ask over 98c. No NCAAB leg, no unprotected YES prop, no leg past its start time, no missing quote |
| Unique legs | 450 over 20 games; mids sum to 403.08, haircut-adjusted probabilities to 393.42 |
| Tickets | 23, $68.73 staked; expected misses at the mid 4.49 to 11.38 per ticket (171.92 in total) |
| Protected-floor walk-forward | Shadow legs on five test dates: 411 legs, 343 hits, mean ask 0.8899, gap −0.0553 (date-clustered SE 0.0342); Brier 0.13605 at the ask, 0.13300 with the earlier-dates haircut. Allowed legs on Dec 25–26: 61 of 64 at mean ask 0.9684 |

## How the saved programs were checked

A saved `.jq` file cannot be executed in this runner (`jq -f` and module loading are refused). Each program was therefore checked in two steps, at about 14:17–14:20 PT:

1. The program text was pasted inline again and run on the stored inputs; `cmp` found the output byte-identical to the stored output for `g06_walkforward`, Stage A jobs (both lines, against `jobs_v2.jsonl`), Stage B, the registry merge, Stage C, Stage D, the ticket-leg gate, the ticket status (line 2) and the ticket aggregate.
2. The same pasted text and the saved file line were fingerprinted with `jq -R '[length, (explode|add)]'` (character count and sum of code points). All 13 program lines match:

| Program line | Characters | Code-point sum |
|---|---|---|
| `stage_a_events_v2.jq` | 837 | 68,677 |
| `stage_a_jobs_v2.jq` line 1 / line 2 | 1,220 / 201 | 104,912 / 16,819 |
| `stage_b_status_asof_v2.jq` | 1,620 | 135,382 |
| `registry_merge_v2.jq` | 882 | 74,486 |
| `stage_c_rule_status_v2.jq` | 2,866 | 238,840 |
| `stage_d_leg_status_v2.jq` | 2,533 | 210,046 |
| `ticket_leg_gate_v2.jq` | 2,194 | 181,222 |
| `ticket_status_v2.jq` line 1 / line 2 | 181 / 1,790 | 15,057 / 151,325 |
| `ticket_prebet_aggregate.jq` | 1,456 | 121,836 |
| `g06_walkforward.jq` | 1,283 | 93,585 |
| `g06_walkforward_pool.jq` | 803 | 58,989 |

The event parser and the ticket-meta line were not re-run against their full inputs (the logs have grown since the snapshot); the parser ran on the seven-line fixture, and both match on the fingerprint. A fingerprint is not a proof of equality, but a transposition or a changed character would have to leave both numbers unchanged.

## Known weak points

- **The Python port has not run.** Its rounding helper copies jq's `round` (half away from zero) and its sums are plain left-to-right loops, but float parity with jq is untested; the unit tests compare numbers to five or six places, not bit for bit.
- **Serial `rw` is null, not false, when no report was written.** In jq `false // null` is `null`. The port copies this.
- **The ticket gate and the candidate gate are two programs.** They apply the same order of checks to two input shapes (ledger legs and tracker legs) and should be folded into one once a shared leg schema exists.
- **`report_mt` is still the file's last write.** CLA-001 and three briefs in progress at 14:05 (CLA-289, CLA-292, CLA-293) are reported on file time alone.
- **Audit files were written by forks from report summaries.** Each row carries the report line it rests on; the full reports were not re-read end to end.

## Added after the fork finished (main thread, 14:21 PT)

- ticket_replay.jq (1 line, jq -s -c over CLA-269_scripts/audit_legs_replay.jsonl) writes res_ticket_replay.json: the ticket status row replayed on the 232 fully priced real tickets of Dec 3-26, with the walk-forward protected-floor haircut and cut per ticket date hard-coded from res_g06_walkforward.json. Ran once at about 14:11 PT. The Python port has no function for this replay.
- tests/expected_ticket_replay.json is a copy of res_ticket_replay.json. Check values: 232 tickets, 9,481 ticket-legs, 1,374 missed against 1,155.0 expected at the ask; 1 clean; 14 with at most one miss; 169 tickets with 4 or more expected misses, 2 of them with at most one miss.
- evidence_status_v2.py was desk-checked line by line against the saved jq programs by the main thread at 14:22 PT; no difference found. It has still never been executed.
- pool_budget.jq (1 line, jq -s -c over shadow_ticket_leg_status_2026-12-27.jsonl) writes res_pool_budget_2026-12-27.json: allowed unique legs, one per player unit and at most two per game, ranked by mid; legs that fit under expected-miss budgets of 0.69, 1.0 and 2.0. Check values: 216 allowed, 35 after caps; 15 / 20 / 31 legs; P(clean) 0.504 / 0.368 / 0.125. Ran once at about 14:23 PT; the result file was written by hand from that output.
