# Factory Telemetry & Typed Assembly-Line Spec

**Version:** factory-telemetry/1.0  
**Generated:** 2026-12-28 01:29:38 PST (read-only aggregation via `factory/factory_telemetry.py`)
**Feeds:** Blaine's 8:00 AM PT Morning Brief, Daily Micro-Review, Every-3-Day Team KPI Review

> Path note: the study brief names `research/factory/FACTORY_TELEMETRY.md`; the session hard rule
> requires all new files inside `research/freebuff_runs/`, so this lives at
> `research/freebuff_runs/factory/FACTORY_TELEMETRY.md`.

## 1. Why this exists

A factory is measured by **flow**, not by how busy it looks. This file defines the
stage-by-stage telemetry for the master-betting research assembly line and records the
current baseline from real project artifacts. It pairs with:

- `factory/factory_spec_schema.json` - typed assembly-line spec (one JSON unit of work per study).
- `factory/preflight_gates.py` - millisecond deterministic Poka-Yoke gates before every launch.
- `factory/blind_harness/` - Maya's sealed holdout scenarios and the blind audit runner.
- `factory/SOFTWARE_FACTORY_BLUEPRINT.md` - full deep-dive and 6-team rollout plan.

## 2. Typed assembly-line spec (`factory-spec/1.0`)

Every study gets one JSON spec validated against `factory_spec_schema.json` before launch.
Schema: JSON Schema draft 2020-12. Example: `factory/example_spec.json`.

| Field | Type | Required | Purpose / gate |
|---|---|---|---|
| `study_id`, `title`, `owner` | string | yes | Identity + single-writer ownership |
| `team` | enum | yes | alpha_simulation, red_team_audit, execution_rfq, intel_tool_scout, sandbox_evolution, platform_ops |
| `stage` | enum | yes | intake -> spec -> preflight -> build -> blind_audit -> evaluation -> red_team -> verdict -> morning_brief |
| `hypothesis.text`, `hypothesis.hash` | string, sha256 | yes | Preflight checks canonical hash + registry dedup |
| `data.inputs`, `data.max_date` | array, date | yes | Exported files only; max_date <= 2026-12-26 enforced |
| `split` | object | yes | walk_forward / fixed_holdout / blind_scenario + sealed_holdout flag |
| `fee_model` | consts | yes | Exact formula + taker 0.07 + maker 0 / 0.0175 / 0.035 |
| `metrics`, `gates` | object | yes | Primary metric, pass criteria, min_dates/min_legs, edge rule |
| `outputs` | object | yes | Report, JSON, artifacts that the verifier checks |
| `compute` | object | yes | Lane (freebuff/opencode/claude/agent37/daex/runpod/local), script, inputs, max_cost_usd |
| `safety` | consts | yes | protected_dbs_untouched, no_live_bets, no_grok, sealed_holdout_respected |
| `cost`, `timestamps`, `holdout_lock` | object | optional | Budget, stage stamps, sealed-window metadata |

## 3. Stage definitions and telemetry signals

| # | Stage | Signal (source) | Throughput definition | Cycle time definition | Pass/kill definition | Owner |
|---|---|---|---|---|---|---|
| 1 | Intake | `queue/queue.json` | Items created / day | created_pt -> launched_pt | queued -> launched vs retired/held | Sora |
| 2 | Spec + Preflight | spec JSON + `preflight_gates.py` | Specs passing gates / launch | gate check elapsed_ms | all 4 gates PASS vs FAIL | Maya + Sam |
| 3 | Build / Run | `logs/*.status.json` | Runs per lane / day | elapsed_s median / p90 | done / timeout / closed_by_daemon | Devon + Sam |
| 4 | Blind Audit | sealed scenarios + audit JSON | Cases scored / audit | audit elapsed_ms | weighted satisfaction >= 0.95 | Maya |
| 5 | Evaluation | `experiment_log.jsonl` | Variants evaluated / day | ts_pt first->last per study | keep/paper_candidate vs discard/not_promoted/invalid_fee | Devon |
| 6 | Red-Team Verdict | `hypothesis_families.jsonl` | Studies verdicted / week | study date -> promotion | promoted_to_paper_test vs dead_end | Maya |
| 7 | Morning Brief | this snapshot JSON | Briefs emitted / day | last run -> brief | delivered by 8:00 AM PT | Blaine proxy |

**Cost-per-verified-winner** = tracked program spend / count of certified forward real-ask winners.
It is reported as N/A until the denominator is non-zero; never divide by self-reported or synthetic-ask claims.

## 4. Current baseline snapshot

### 4.1 Evaluation flow (experiment log)

- Rows evaluated: **23395** across **229** study ids and **297** families (2026-12-16T23:01:42-08:00 -> 2026-12-28T00:24:38-08:00).
- Verdict mix: keep/paper_candidate **1124** (4.80%), kill **22256** (95.13%), crash **13** (0.06%), other **2**.
- Status counts: `{"discard": 11801, "not_promoted": 8654, "invalid_fee": 1798, "keep": 1117, "crash": 13, "paper_candidate": 5, "killed": 2, "forward_paper_candidate_only": 2, "parked": 1, "frozen_not_started": 1, "inconclusive": 1}`.
- Last 7 active days (variants evaluated): `{"2026-12-21": 1047, "2026-12-22": 87, "2026-12-23": 393, "2026-12-24": 10, "2026-12-26": 29, "2026-12-27": 13305, "2026-12-28": 475}`.

### 4.2 Queue flow

- Total queue items: **1058**; done: **846**; status counts: `{"completed": 571, "done_opencode": 273, "launched": 175, "queued": 15, "retired": 9, "failed_opencode": 6, "closed_no_slot": 3, "done": 2, "running_opencode": 2, "held": 1, "folded_into_FBQ-585": 1}`.
- Queue cycle time (created -> completed, n=557): median **2.41 h**, mean **7.24 h**, p90 **12.99 h**.
- Items created last 7 active days: `{"2026-12-22": 33, "2026-12-23": 175, "2026-12-24": 121, "2026-12-25": 170, "2026-12-26": 167, "2026-12-27": 98, "2026-12-28": 4}`.

### 4.3 Run lanes (status files)

| Lane | Runs | Median elapsed | Mean elapsed | State mix |
|---|---|---|---|---|
| Freebuff | 412 | 2466.0 s | 2639.31 s | `{"idle": 229, "closed_by_daemon": 96, "done_file": 56, "timeout": 25, "running": 4, "killed_duplicate": 1, "submit_failed": 1}` |
| OpenCode | 91 | 1977.0 s | 2729.79 s | `{"done": 76, "timeout": 10, "running": 4, "failed_no_report": 1}` |

### 4.4 Compute lanes

- **Agent37 local summaries:** 3 batches, 53 jobs, 53 ok (100.00%), estimated cost $0.1109.
- **Agent37 24/7 daemon:** status `idle`, batches dispatched/completed/failed `2/2/0`, cycle spend $1.42703379 of $75.0 cap, last balance <redacted>.
- **Agent37 full ledger:** not read by default (outside project root); pass `--agent37-ledger` to include it.
- **DAEX:** 5 cloud lanes, 70 tasks dispatched.
- **OpenCode usage:** 5h $0.7889 / 7d $17.678; 5h tokens 67023404 / 7d tokens 2271247582; paid models in 5h: `{"gpt-5.6-luna": {"cost_usd_5h": 0.1489, "steps": 54, "tokens": 5097621}, "gpt-6-luna": {"cost_usd_5h": 0.1155, "steps": 30, "tokens": 3484602}, "claude-haiku-5-5": {"cost_usd_5h": 0.5245, "steps": 69, "tokens": 5780471}}`; free steps in 5h: 617.
- **DeepSeek/Freebuff balance:** today $0.0 of $5.0 cap; balance <redacted>.

### 4.5 Verified winners and cost-per-verified-winner

- `hypothesis_families.jsonl`: 15 records, 12 families, 3 studies, 2546 versions tested, **0 promoted_to_paper_test**, **0 BH-certified winners**.
- Tracked program spend (project artifacts only): **$17.79** = Agent37 summaries $0.11 + OpenCode 7d $17.678 + DeepSeek today $0.0.
- **Cost per verified winner: N/A** (0 verified winners in the ledger; tracked spend above is the numerator so far).

### 4.6 New capability samples (this rollout)

- Blind harness sealed suite: 17 cases, manifest sha256 `e378fa6dd455e9ff`, sample audit **PASS** with satisfaction **1.0** (17/17 cases, 535.243 ms).
- Preflight sample: **PASS** in **2.552 ms**, gates `{"fee_formula": true, "holdout_date": true, "protected_db_seal": true, "hypothesis_dedup": true}`.

## 5. Morning Brief telemetry block (paste into 8:00 AM PT brief)

```text
FACTORY TELEMETRY (2026-12-28 01:29:38 PST)
- Evaluated variants: 23395 total; last7={"2026-12-21": 1047, "2026-12-22": 87, "2026-12-23": 393, "2026-12-24": 10, "2026-12-26": 29, "2026-12-27": 13305, "2026-12-28": 475}
- Pass/kill: 4.80% / 95.13% (keep=1124, kill=22256, crash=13)
- Queue: 1058 items, done=846, cycle median=2.41 h
- Runs: Freebuff=412 (median 2466.0 s) | OpenCode=91 (median 1977.0 s)
- Spend tracked: $17.79 | Verified winners: 0 | Cost/winner: N/A
- Top action: fix the largest nonzero bottleneck in Section 6.
```

## 6. Known data gaps (do not hide these in the brief)

- Per-study token/sandbox cost is not attributed in current logs; cost is tracked at program level only.
- Preflight gate invocations are not yet logged by Agent37/DAEX/Runpod launchers (sample run only).
- DAEX credit usage and Claude Code direct session cost are not in local usage JSONs.
- 0 verified winners in hypothesis_families.jsonl, so cost-per-verified-winner is undefined (N/A).

## 7. Next instrumentation steps

1. Wrap every Agent37/DAEX/Runpod launch with `preflight_gates.py --spec <spec.json> --script <job.py>` and log PASS/FAIL rows to a small `factory/preflight_log.jsonl`.
2. Attach `study_id` to usage/ledger spend so cost-per-variant and cost-per-winner become per-study, not program-level.
3. Run the sealed blind audit whenever Devon changes factory tooling; record verdicts next to the spec.
4. Keep sealed scenarios in a separate repo/directory with different OS permissions before production use (current harness enforces manifest hash + subprocess isolation + tamper scan only).

*Read-only collector. Re-run after new evaluations to refresh the snapshot and this file.*
