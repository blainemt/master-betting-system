# Grok round 011 HELDOUT_FREEZE — Dec 12–18 PT tips

Written 2026-12-11 ~1:50 PM PT, before any Dec 12 tip. Script: run_r011.py at commit 913221673 (unchanged).
Run after Dec 18 finalizes: `python3 research/model_continuous/grok_rounds/round_011/run_r011.py --from 2026-12-12 --to 2026-12-18 --out research/model_continuous/grok_rounds/round_011/heldout_2026-12-12_18.json`
Rule (same as PREREG): FALSIFIED if D CI excludes 0 with |D| ≥ 1pp, or WIDE y − mid CI excludes 0 with |pt| ≥ 1pp; SURVIVES if both CIs include 0; else INCONCLUSIVE. Need ≥5 held-out dates, else NOT SCOREABLE.
Print and check the lead-by-bucket table first. A held-out FALSIFIED with WIDE y − mid > 0 is the only result that would support a ticket change (price wide-spread legs nearer the ask, i.e. treat wide-spread asks as fair). No partial-window runs.
