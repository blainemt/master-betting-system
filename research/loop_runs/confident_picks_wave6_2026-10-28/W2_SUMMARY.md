# Worker 2: live placeability (offline only)

**NOT-READY for live sniping.** Live replay produces more admission candidates than the supplied pregame joint-filter baseline (n=0), but does not establish more actually placeable legs. No archived candidate has complete freshness evidence. No orders, RFQs, accepts, public/private HTTP requests, or commits were made for this work.

## Reproduce

```sh
python3 -m research.live_snipe.live_placeable
python3 -m pytest -q tests/test_live_placeable.py tests/test_live_snipe_dry_run.py tests/test_live_state.py
```

Machine-readable evidence: `research/live_snipe/placeable_audit_2026-10-28.json`.
Input: `data/live_snipe/scans_2026-10-21.jsonl`; grading only: `data/live_snipe/finals_2026-10-21.json`.

## Results

38,763 raw observations become 38,306 after deduplication by timestamp/ticker/side. Count legs once at their earliest qualifying observation, rather than treating repeated scans as independent bets. Every unique qualifying leg was graded.

| Gate | Qualifying observations | Unique legs | Final hits |
| --- | ---: | ---: | ---: |
| Recomputed p >= .89, 0 < ask <= .90, p - ask <= .15 | 647 | 93 | 81/93 (87.1%) |
| Above plus full per-leg admit() | 194 | 51 | 47/51 (92.2%) |
| Admitted props | 23 | 7 | 4/7 (57.1%) |
| Admitted game lines | 171 | 44 | 43/44 (97.7%) |
| Complete archived state/quote freshness evidence | 0 | 0 | N/A |

829 observations could not be recomputed: 716 lacked lineup/foul evidence and 113 lacked rate evidence. Finals never supply estimator inputs or missing starter metadata.

Props use `estimate_live_prop` from current count, minutes played, remaining game minutes, archived starter/fouls and margin/period. No archived possession baseline exists; scoring pace is not substituted for possession pace. No prior is inferred from final stats or retrospectively fitted; this is a newly recomputed heuristic replay, not a recreation of the original logged estimator. Archived expected-remaining-minutes fields are not misread as expected total minutes. Game lines use `game_line_v2` through `to_leg`, recomputing from current total/home lead and remaining time with existing pregame anchors/defaults. The configured v2 totals estimator equals market mid; it is not independent model evidence. The v2 parameters were selected using this same night, so these results are retrospective and cannot establish out-of-sample calibration.

Historical archive adaptation assumes in-progress state for probability research; it does not create explicit live-status or market quote timestamps. Per-leg admission includes mid >= .85, lineup, fouls, blowout and other existing rules. This table is not a joint-ticket success rate or an RFQ feasibility claim. The pregame n=0 baseline is a joint filter from supplied context; a matched live/pregame exposure-rate comparison is unavailable.

## Dry-run integration and evidence

`live_placeable.recompute` accepts explicit live snapshots or archived observations. `dry_run.run` now recomputes every scan/rescan row carrying `live_state`, overwriting stored probabilities and using the source state's fetched_at without renewing it. Legacy already-rebuilt fixtures retain their existing behavior. The result goes through normal selection and `freshness.check`, with only the existing fixed local accept stub reachable. `accepted` remains false.

New network-blocked tests prove fresh recomputed legs reach the stub; old source state, old quote, changed live model, bench status, and missing foul inputs block it. A deliberately low stored probability cannot prevent valid source-state recomputation; a deliberately high stored probability cannot rescue a deteriorated source state. Tests also check side-aware outcome grading and deduplication.

This supports continued offline/shadow work. It does not support live activation: admitted props performed poorly, game lines dominate the pooled result, the sample is one night with parameters selected on that night, joint dependence remains unresolved, and the archive cannot verify contemporary market/state/RFQ freshness. Future evidence needs independently timestamped source snapshots and quote observations, later-night calibration, and exact-ticket freshness/price checks.

Final validation: `python3 -m pytest -q tests/test_live_*.py` — **42 passed**. Includes an actual archived, recomputed, selectable candidate reaching the dry-run freshness gate and being rejected for missing explicit live state. Synthetic source snapshots cover the successful path without inventing historical evidence.
