# CLA-698 scripts

Walk-forward validation of the CLA-645 / CLA-675 placement gate. Python ran in this session; every script below was executed.
Inputs are JSONL extracts only. No database was opened. Results for games on or after 2026-12-27 are filtered out before any outcome is read.

| File | What it does | Run |
|---|---|---|
| `build_placed_panel.py` | Builds `placed698.jsonl`. One row per unique placed (ticker, side) with the placement yes_ask/yes_bid from `data/real_bets/*.json`, joined to outcomes from `CLA-101_scripts/tickets.jsonl` and `CLA-295_scripts/wf_plc.jsonl`. Only legs whose ticker game date is before Dec 27 are kept. | `python3 -I build_placed_panel.py` |
| `wf698.py` | Main walk-forward over `CLA-645_scripts/e645.jsonl` (32,356 legs, Dec 3–26). Writes `r1`–`r8`. | `python3 -I wf698.py` (about 2 minutes) |
| `wf698b.py` | Second pass: NCAAB ask-cap cell, top-per-game bias, random-leg slips, same-set Brier, Dec 26 placed panel. Writes `r9_second_pass.json`. | `python3 wf698b.py` (imports `wf698`, so no `-I`) |
| `gate698.py` | Prototype gate v3 (`cla698.gate_leg.v3`), with unit tests. | `python3 -I gate698.py` → "all 8 test groups passed" |

Outputs:

- `r1_policy_cells.json`: policy × floor × window × sport × class cells.
- `r2_removed_vs_kept.json`: the legs the gate removes from the placer's set.
- `r3_daily_wf.json`: per-day placer against gate.
- `r4_reliability.json`: reliability bins.
- `r5_threshold_wf.json`: train-only threshold selection, scored on test.
- `r6_slips.json`: top-16 and random top-per-game slips.
- `r7_ncaab_qualifier.json`: NCAAB qualifier variants.
- `r8_value_ratio.json`: hit/ask value ratio per leg.
- `r9_second_pass.json`

Random seeds are fixed (698, 6982). The bootstrap uses 1,000 game-cluster resamples.
