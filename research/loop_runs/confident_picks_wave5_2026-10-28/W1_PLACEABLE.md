# Worker 1 — Placeable candidate pool (89%/90¢/15pt/starter) without weakening rules

Work ONLY in /workspace/master-betting. Local commits OK (commit your own changes with a clear message). NEVER push. NEVER place Kalshi orders. No Odds API spend. No secrets. Keep DraftKings alone (403). Do not kill :8787.

## Diagnosis (already known — verify, don't dismiss)
Today's freezes have **zero** legs with Model≥0.89 AND Kalshi ask≤0.90 together (ALL:p89+ask=0). Alt50/top lists sort by model% so they surface 96¢+ asks. Ladder in data/snapshots.db has 16k+ PROP rows today with ask≤0.90. HC admits 0 mostly due to that intersection + missing confirmed-starter flags on many props.

## Exclusive edit scope
- top_lists.py, daily_top50.py, alt50.py (candidate selection / ranking / placeable filter helpers ONLY — do not relax engine/parlay_rules thresholds)
- unders_list.py if needed for placeable unders
- NEW: engine/placeable.py or similar helper that scores ladder strikes and returns legs that pass admit()
- scripts/rebuild_freezes.py only if needed to persist a new list tag e.g. list:placeable or enrich freezes with p_model+ask+starter fields consistently
- tests/test_placeable*.py or extend existing list tests
- research/loop_runs/confident_picks_wave5_2026-10-28/W1_SUMMARY.md

DO NOT edit: engine/parlay_rules.py thresholds (89/90/15), research/live_snipe (W3), hc_scanner (W2), calibration (W4), streamlit twin (W5).

## Goals
1. Build a **placeable** candidate generator over kalshi_ladder_snapshot + model that returns legs where `engine.parlay_rules.admit` would pass (model 0.89–1, ask in (0,0.90], gap≤15pts, starter/lineup rules for props, no blowout/b2b exclusions when detectable from frozen evidence).
2. Prefer attaching `p_model`/`hit_prob`, `ask`/`venue_price`, `pregame_starter`/`in_lineup` consistently onto freeze rows so downstream scanners don't miss fields.
3. Optionally publish a frozen `list:placeable` (or enrich Alt50 offline rebuild to include a placeable subsection / parallel board) for today's date when offline rebuild is possible WITHOUT live network if ladder+model caches exist. If live refresh is required, document and use cached ladder only.
4. Honest empty states when zero pass — show failure counters like HC.
5. Tests with synthetic ladder+model fixtures proving: (a) a leg with p=0.92 ask=0.88 starter admits; (b) p=0.92 ask=0.96 rejected; (c) p=0.95 ask=0.70 gap>0.15 rejected; (d) rules constants unchanged.

## Done when
- Tests pass; summary written with before/after counts for 2026-10-28 if rebuild run; git commit created locally.
- Report how many placeable legs found (or why still zero — e.g. model never ≥89 when ask≤90).
