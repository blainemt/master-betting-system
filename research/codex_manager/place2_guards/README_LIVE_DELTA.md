# READ THIS FIRST (Dec 2 ~6:40 PM PT)
While the Codex job ran, Bet Placer committed its own guards (`research/live_snipe/dec02_hp/guards.py`, commit 8e6242ffc, wired into the live `place2.py`). So `place2_guards.patch` (snapshot-based) no longer applies to live place2.py (2 hunks fail) and is **superseded - do not apply it**. `place2_guards.py` + 27 tests stay as a reference/alternative.

Live guards vs the 6:30 PM standing order - covered: new-flag injury re-pull right before accept + at pre-RFQ (stricter than asked: any new non-benign flag on player or teammate; fail-closed on stale/failed pull); duplicate leg set. **Gaps** (all in guards.py only, place2.py needs no change):
1. YES>=95c is rejected only for NBA, and `FORCE_HIGH_YES=1` bypasses it. -> hard reject for ALL sports, no override.
2. MINPCT can be LOWERED (to any value) if MINQ>=1 and wait>=30s/2 quotes; default floor 0.40. -> floor is now 0.60 of posted (standing order "MINQ / >=60% of posted"), MINPCT can only raise it; MINQ still enforced.

`live_delta/guards_hardening.patch` (diff vs live guards.py, sha at time of diff = current file) fixes both. Tested on a COPY (`live_delta/guards.py`): `live_delta/test_hardening.py` 16/16 pass. The live `test_guards.py` has 11 tests encoding the old policy (lowered-MINPCT flow, NBA-only, FORCE bypass, 0.40 default) - they fail by design against the hardened copy and must be updated/removed by Bet Placer when it applies the delta. Note: with a hard 0.60 floor, the lowered-MINPCT low-quote mode (used for 500x/1000x tickets) is gone; if Bet Placer needs quotes <60% of posted on long shots, that is a conscious relaxation only Blaine/Grok Bot can authorize.

Apply (Bet Placer, from live dir): 
cd /workspace/master-betting/research/live_snipe/dec02_hp && patch -p1 --dry-run < ../../codex_manager/place2_guards/live_delta/guards_hardening.patch && patch -p1 < ../../codex_manager/place2_guards/live_delta/guards_hardening.patch
Verify delta alone: cd /workspace/master-betting && python3 -m pytest -q research/codex_manager/place2_guards/live_delta/test_hardening.py
Original-module tests: python3 -m pytest -q research/codex_manager/place2_guards/test_place2_guards.py (27 pass)
