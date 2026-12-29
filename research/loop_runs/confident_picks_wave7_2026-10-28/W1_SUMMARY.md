# W1 — NHL confirmed participation, fail closed

Implemented in engine/parlay_rules.py and engine/blowout.py; tests in tests/test_nhl_confirmed_lineup.py. No commits, pushes, orders, network refresh, or database writes requested/performed by this worker. Existing unrelated workspace edits were left alone.

## Evidence definition

`confirmed_nhl_participation` reads recorder `lineup_snapshot` for the exact NHL event and named player. The recorder contract requires `status='confirmed'` with `starter=1` for explicit IN participation in confirmed forward/defense lines, or `starter=0` for an explicit scratch/OUT. Here starter encodes participation, not opening-shift assignment. Team must match an event team name/abbreviation. Both capture time < quote/freeze cutoff and capture time < puck drop are required. Latest player capture wins; contradictory simultaneous captures, unknown/probable status, malformed times, absent rows or absent fields return None. Scratch-list absence, roster presence and goalie evidence cannot establish IN.

`core_status` now supplies `pregame_starter` and `in_lineup` for NHL props only. `freeze_lineup` stamps the same evidence for NHL props. Confirmed scratches stamp False; missing evidence stamps None. `admit` and its 89% / 90c / 15-point gates are unchanged. NBA validation and starter/core behavior remain unchanged.

Recorder inspection: ESPN summary flags are deliberately marked confirmed only for a valid NBA starting five; NHL rows remain unknown. NHL gamecenter records goalies only. There is no confirmed NHL skater parser in the scoped feeds. These were not promoted to confirmed evidence or repurposed as skater participation. Future confirmed line capture must satisfy the documented recorder contract; this change does not create a new upstream feed.

## Offline results

All SQLite connections for the replay/rebuild used mode=ro. Fixed replay time: 2026-10-28T19:00:00+00:00.

- Archived baseline research/cal89/placeable_2026-10-28.json: considered 4,486; model89 137; ask90 3,799; intersection 32; admitted **0**.
- Replayed all 50 archived near-miss rows with current NHL core_status and unchanged placeable.select: intersection **32**, admitted **0**. This is a saved-candidate admission replay, not a full ladder rebuild.
- Full current `engine.placeable.build` over data/master.db + data/snapshots.db: considered 4,486; model89 137; ask90 3,799; intersection **31**; admitted **0**. Current mutable workspace inputs differ from the archived baseline by one intersecting candidate; the lineup change does not alter model probabilities or asks. This difference was not attributed to a specific input.
- Snapshots DB lineup counts: NBA confirmed 270, NBA projected 2,420; **zero NHL lineup rows across all dates**, including 2026-10-28. Thus none of the archived 32 NHL points unders has confirmed participation evidence. Before/after admitted: **0 → 0**, correctly fail closed.

## Validation

`python3 -m pytest -q tests/test_nhl_confirmed_lineup.py tests/test_recorder_confirmed_lineup.py tests/test_placeable.py tests/test_parlay_rules.py tests/test_blowout.py`: **70 passed**.

Tests cover confirmed NHL IN admitting with valid p/ask; scratch rejection; missing/unknown/probable evidence; equal-cutoff/post-start evidence; latest unknown invalidating older confirmation; conflicting captures; no inference for unlisted players; game/live rows untouched; existing NBA recorder/core/admission regressions.

Additional broader run including tests/test_live_placeable.py: 38 passed, 1 failed in `test_archived_candidate_cannot_manufacture_freshness`, which expects a freshness_check event from the live dry-run path. No live dry-run code was changed by W1; that failure was left outside this worker's scope (the shared workspace also has edits to that test).
