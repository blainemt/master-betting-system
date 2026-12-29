# Closed-Loop Model Improvement Contract

Owner: Grok Bot / Freebuff research loop. Script: `scripts/closed_loop_harness.py` (stdlib only, zero LLM tokens).

## The 6 stages

| # | Stage | Who / what | Artifact | Done when |
|---|---|---|---|---|
| 1 | Grade & attribute | Results & Grading writes settlements + `leg_grades` rows; harness attributes hits and misses | `data/real_kalshi_combos.jsonl`, `research/closed_loop/attribution_latest.json` | Every settled ticket has leg-level grades |
| 2 | Failure -> hypothesis | Harness maps recurring bust causes to queue specs; queues up to 2 new `LOOP-NNN` specs only for causes no existing spec covers | `research/freebuff_runs/queue/LOOP-*.txt`, `queue.json` (via `queue_lock.py`) | Every top bust cause has an open or completed spec |
| 3 | Test | Freebuff / local Python+DuckDB runs full-season walk-forward | `research/freebuff_runs/MASTER_FINDINGS.md` | Verdict line with `EDGE=` / `DEPLOYABLE_FIX=` |
| 4 | Ledger | Harness lists every verified `DEPLOYABLE_FIX=True` / `EDGE=True` finding and its stage | `research/closed_loop/PROMOTION_LEDGER.md`, `state.json` | No verified finding lacks a stage |
| 5 | Shadow / paper | Candidate runs in shadow on live slates (no orders) | shadow logs | Shadow gates below pass |
| 6 | Promote or retire | Explicit `--set-stage`; live wiring is a separate, reviewed change | `state.json` history | LIVE_DEPLOYED or RETIRED with reason |

Stages 1-4 run with zero tokens. Stages 5-6 need a human/agent decision and are never auto-applied.

## Ledger stages

`UNWIRED` -> SHADOW_PAPER -> `LIVE_DEPLOYED`, or `RETIRED` (killed by a later audit, e.g. MR-77 retired FBQ-399 and FBQ-409).
Change with: `python3 scripts/closed_loop_harness.py --mode run --set-stage FBQ-416=SHADOW_PAPER --stage-note "reason"`.

## Hard promotion gates

A finding moves UNWIRED -> SHADOW_PAPER only if:
1. Full-season walk-forward (2023-24, 2024-25, 2025-26, 2026-27 YTD), not a short window.
2. BH/Holm-adjusted significance holds in each fold.
3. No later independent audit kills it.

SHADOW_PAPER -> LIVE_DEPLOYED only if:
4. Shadow/paper run on real Kalshi slates for >= 7 slates and >= 150 legs.
5. Net ROI after Kalshi fees and realistic fills is positive, with the lower CI bound above 0 or clearly non-negative per-leg calibration vs ask.
6. Ticket-level replay shows the change does not add poison legs (per-ticket hit rate and poison-leg count improve or hold).
7. Blaine approves any change to live placement scripts.

## Health checks (stage 4 of the script)

- Queue depth vs `min_queued_target`.
- Stalled studies: `launched`/`running_opencode` with no findings after 48h.
- Attribution freshness: combos file older than 30h.
- Unwired verified upgrades > 0.
Any alert sets `alert: true` in the JSON summary so a cron wrapper can notify.

## Running it (zero tokens)

```
python3 scripts/closed_loop_harness.py --mode status              # read-only summary
python3 scripts/closed_loop_harness.py --mode run --dry-run       # writes ledger/attribution, never queues
python3 scripts/closed_loop_harness.py --mode run                 # also queues up to 2 new LOOP specs
```

Suggested cron (after nightly grading, ~9:30 AM PT):
```
30 9 * * * cd /workspace/master-betting && python3 scripts/closed_loop_harness.py --mode run --dry-run > research/closed_loop/last_summary.json
```
Remove `--dry-run` once auto-queuing LOOP specs is approved.

## Safety

Reads only text/JSONL files. Never opens master.db, pm.db, snapshots.db, WAL/SHM files, recorder, port 8787, fb_* sessions, or live orders. Never edits live placement scripts.
