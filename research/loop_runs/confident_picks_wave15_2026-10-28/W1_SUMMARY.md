# Wave15 W1 — near-tip rebuild hardening

DONE: implementation and offline verification. Live tickets remain EMPTY / waiting for confirmed skaters; no READY claim.

At 2026-10-28T20:43:09Z the read-only recorder inspection found confirmed_in=0 across the four upcoming NHL games. Historical projected row counts are observations, not unique skaters. Confirmed_in counts lineup_snapshot rows with status=confirmed and starter=1 for the selected events; goalie_snapshot and confirmed scratches do not count. The canonical rules still validate latest player evidence before quote/puck-drop cutoffs, so the trigger is not itself an admission decision.

Changes:
- scripts/nhl_neartip_capture.py: default Wave15 receipts; 900s above 60 minutes, 180s at/below 60, 60s at/below 30, 30s at/below 15 (a smaller --interval is honored). Retains robots/host spacing between polls without caching lineup bodies; persisted HTTP backoff remains enforced by recorder Client.
- Global nonblocking flock across output directories, plus detection of the existing legacy Python poller. Contention exits before HTTP. Handoff rebuilds remain serialized.
- Every poll with confirmed_in>0 invokes canonical confident_picks_rebuild with write_placeable=True and output_dir=Wave15, even with unchanged evidence or a prior READY. Append-only placeable snapshots remain deduplicated by canonical code; actual HC paper tickets and snapshot receipt are appended to neartip_rebuilds_DATE.jsonl. Latest full report is confident_board_DATE.json; latest handoff is neartip_handoff_DATE.json. Continue polling subsequent games after READY. No order calls.
- tests/test_nhl_neartip_capture.py: fixture projected/scratch/confirmed transitions, repeated confirmation rebuild, failed rebuild retry, append history, flock contention, legacy process detection, cadence, stable daily capture slot, evidence identity, canonical append wiring.

Verification: `python3 -m pytest -q tests/test_nhl_neartip_capture.py tests/test_confident_picks_rebuild.py tests/test_nhl_confirmed_lineup.py tests/test_recorder_confirmed_lineup.py` — 38 passed. All offline. No paid API requests, no orders, no admission-rule changes. No additional source added: recorder already includes official scratches, which cannot prove IN. No shared status documents changed.

## Activation / restart command

PID 108370 was alive and left untouched. It has the old code loaded: new cadence/receipts require a new invocation after the existing process exits. Do not run a second poller alongside it; the patched script detects it and exits safely. No automatic hot reload is claimed.

After the existing process exits, from /workspace/master-betting:

```bash
nohup python3 scripts/nhl_neartip_capture.py --date 2026-10-28 --interval 180 --output-dir research/loop_runs/confident_picks_wave15_2026-10-28 > research/loop_runs/confident_picks_wave15_2026-10-28/neartip_stdout.log 2>&1 &
```

The JSON receipt W1_receipt.json records the cached observation and deployment limitation. Confirmed lineup evidence remains necessary but is not sufficient: stale quotes, cutoff ordering, correlation and unchanged Model>=89 / ask<=90 cents / gap<=15pp rules can still prevent admission or paper tickets. READY here denotes cached paper availability and still requires live quote revalidation.
