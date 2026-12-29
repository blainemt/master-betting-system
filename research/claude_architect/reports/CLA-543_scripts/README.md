# CLA-543 scripts

Run from this directory. Stdlib Python only. They read JSONL extracts from sibling `CLA-*_scripts/` folders and never open a database. Games dated 2026-12-27 or later are dropped.

1. `python3 -I cla543_cross_sport_counts.py`: writes `legs_<sport>.jsonl` and `results.json` (about 1 minute).
2. `python3 -I cla543_extra_cuts.py`: writes `results_extra.json` (needs step 1).
3. `python3 -I cla543_xsport_booster_budget.py --selftest --wf-check`: 8 test groups, then writes `results_wf_coupling.json` (needs step 1).

Inputs:
- `CLA-085_scripts/nba_feat.jsonl`
- `CLA-061_scripts/feat.jsonl`
- `CLA-086_scripts/nfl_raw.jsonl`
- `CLA-086_scripts/mlb_wx_clean.jsonl`
- `CLA-062_scripts/gx.jsonl`
- `CLA-084_scripts/feat.jsonl`
- `CLA-305_scripts/ticket_legs_rung.jsonl`
- `CLA-111_scripts/wf_slips.jsonl`

Fixed seeds: 543, 5431, and L for ticket sizes.
