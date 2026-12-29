# Nightly Dreamer + ROI-per-Hypothesis Ledger

Zero-Grok, zero-token nightly learning loop for the non-Grok fleet (Claude, Freebuff, DAEX, Agent37, Runpod).
All scripts are lightweight local Python (stdlib only, <512 MB RAM, no SQLite, read-only on data/).

## Files

| File | Purpose |
|---|---|
| `nightly_dreamer.py` | Nightly dreaming synthesizer: scans last 24-72h outputs + 14-day cross-week horizon, writes `DREAM_JOURNAL.md`, 1-2 `ARCHITECTURAL_RFCS.md` entries, 3 ranked contrarian hypotheses in `CONTRARIAN_BACKLOG.md`, and auto-queues next-day specs into `research/freebuff_runs/queue/`. |
| `hypothesis_roi_ledger.py` | Builds `hypothesis_families.jsonl` (versions tested, compute hours, best forward OOS t-stat/EV, dead-end rate, paper-test promotion, yield flags) + `hypothesis_families_summary.md`. |
| `dreamer_common.py` | Shared read-only scanners (verdicts, failure tags, alpha digest, experiment log, settled tickets, no-overwrite guard). |
| `nightly_dreamer_loop.sh` | Lightweight scheduler (sleeps until 02:00 America/Los_Angeles, runs ledger then dreamer, flock-guarded, logs to `logs/nightly_dreamer.log`). |

Generated state (not committed): `dreamer_state.json`, `last_dream_run.json`, `contrarian_backlog.jsonl`, `logs/`.

## What the nightly pass reads (strictly read-only)

- `research/freebuff_runs/*.md,*.json`, `research/runpod_gpu/*.md,*.json`, `research/agent37_fleet/outputs/*/summary.json`, `research/daex_cloud/outputs/daex247_harvest/*`
- `EXPLORATION_LOG.md` (root, `research/`, `research/alpha_scanner/` if present)
- `research/alpha_scanner/ALPHA_DIGEST.md`
- `data/real_kalshi_combos.jsonl` (settled-ticket post-mortems only; never used as an ROI panel)
- `research/freebuff_runs/experiment_log.jsonl`, `research/freebuff_runs/queue/queue.json`, `research/freebuff_runs/hypothesis_families.jsonl` (master-audit seed)
- `research/loss_autopsy/postmortems/postmortem_latest.md` + `feature_improvement_queue.jsonl`

Evaluation slate dates are capped at **2026-12-26** everywhere (Dec 27+ holdout stays sealed).

## Run by hand

```bash
cd /workspace/master-betting
python3 research/dreamer/hypothesis_roi_ledger.py --dry-run   # prints table, writes nothing
python3 research/dreamer/hypothesis_roi_ledger.py             # writes hypothesis_families.jsonl
python3 research/dreamer/nightly_dreamer.py --dry-run         # prints summary, writes nothing
python3 research/dreamer/nightly_dreamer.py                   # writes journal/rfcs/backlog/queue specs
python3 research/dreamer/nightly_dreamer.py --force --no-queue  # re-run same PT date, skip queueing
```

Idempotency: a second run on the same PT date exits without writing unless `--force` is given.
Queue specs are only written once per day unless `--force --force-queue`.

## Nightly schedule

The loop script sleeps until 02:00 PT and runs both scripts each night:

```bash
nohup bash /workspace/master-betting/research/dreamer/nightly_dreamer_loop.sh \
  >> /workspace/master-betting/research/dreamer/logs/loop.out 2>&1 &
echo $! > /workspace/master-betting/research/dreamer/logs/nightly_dreamer_loop.pid
```

Other options:

- `--once` runs both scripts once and exits (safe for cron/at).
- `--dry-run` passes `--dry-run` to both scripts (writes nothing) - use to smoke-test the loop.
- `DREAMER_RUN_AT=02:00` changes the PT run time.
- If cron is available, use: `CRON_TZ=America/Los_Angeles` + `0 2 * * * /workspace/master-betting/research/dreamer/nightly_dreamer_loop.sh --once`
- Stop the loop with: `kill "$(cat research/dreamer/logs/nightly_dreamer_loop.pid)"`.

## Yield flags in `hypothesis_families.jsonl`

- `HIGH_YIELD_DOUBLE_DOWN` / `DOUBLE_DOWN`: forward t >= 2.5 with EV > 0 (and paper promotion for HIGH_YIELD).
- `WATCH`: some forward signal, needs real-ask replication and Maya red-team.
- `DEPRIORITIZE_NOTHING_BURGER`: dead-end rate >= 0.70, no forward edge, >= 20 tests -> freeze routine variants.
- `RETIRED_DEAD_END`: dead-end rate >= 0.85, >= 50 tests, forward t < 2.0, not promoted -> retired; dreamer lists it and compute moves to the contrarian backlog.

`best_forward_oos_tstat` / `best_forward_oos_ev` come only from explicit forward keys in the master-audit seed or recent report JSONs; diagnostic keys (`t_stat`, `roi_post_fee`) are stored separately as `best_logged_*` and never drive flags.

## Extending

- Add contrarian mechanisms to `MECHANISMS` in `nightly_dreamer.py` (one or more per field: finance/options math, survival/stochastic) and the pass picks the top-scored unused mechanism per field.
- Add architectural patterns to `RFC_TEMPLATES` (evidence triggers + isolated benchmark).
- Auto-queued specs pass `research/freebuff_runs/validate_queue_brief.py` in default and `--strict` modes.

## Guardrails

- No SQLite, no writes to `data/`, no credential reads, no live orders/RFQs/APIs, no touching recorders/port 8787/running processes.
- NO-OVERWRITE GUARD: `safe_target()` / `unique_queue_path()` refuse to modify or collide with git-tracked reports (`git ls-files --error-unmatch`).
- CoS-064: no `translated_main_fair` ROI claims; ET `slate_date` joins + full multi-date Dec-2026 F3 coverage; maker claims require `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded).
- CoS-108: no heavy compute here; heavy prototypes are queued for Agent37 Tier 2.
