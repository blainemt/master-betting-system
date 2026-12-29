# Grok round 012 HELDOUT_FREEZE — Dec 12–18 PT tips

Written 2026-12-11 ~10:05 PM PT, before any Dec 12 tip. Script: run_r012.py at commit 4a2757a49 (unchanged).
Run after Dec 18 finalizes: `python3 research/model_continuous/grok_rounds/round_012/run_r012.py --from 2026-12-12 --to 2026-12-18 --out research/model_continuous/grok_rounds/round_012/heldout_2026-12-12_18.json`
Rule (same as PREREG): FALSIFIED if D CI excludes 0 with |D| ≥ 1pp, or WIDE y − mid CI excludes 0 with |pt| ≥ 1pp; SURVIVES if both CIs include 0; else INCONCLUSIVE. Need ≥5 held-out dates, else NOT SCOREABLE. Print and check the lead-by-bucket table first. No partial-window runs.
Descriptive companion: top band (.95–.995) y − mid and y − ask; only a held-out top-band ask shortfall with mid ≈ fair supports "judge legs at mid / rest at mid" (together with r009/r010 held-out).
