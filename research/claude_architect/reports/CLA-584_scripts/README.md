# CLA-584 scripts (follow-through on CLA-543)

Stdlib Python only. Read-only over JSONL extracts in sibling `CLA-*_scripts/` folders. No database, network, RFQ, order or production import. Games and ticket legs dated 2026-12-27 or later are dropped.

1. `python3 -I cla584_follow_through.py` writes `results_584.json` (T1–T7, about 1–2 minutes). It imports the CLA-543 loaders from `../CLA-543_scripts/cla543_cross_sport_counts.py` read-only.
2. `python3 -I cla584_coupling_v2.py --selftest --validate` runs 10 test groups and writes `results_584_v2.json`. That file holds the variant A and B ρ tables, first-half diagnostics, second-half validation and the real-ticket check. It needs step 1 for the split dates and reads `../CLA-543_scripts/legs_*.jsonl`.
3. `python3 -I show.py T1` (or T2–T7) pretty-prints a section.

Inputs:
- CLA-543 loaders and `legs_*.jsonl`, which come from `CLA-085`, `CLA-061`, `CLA-086` (NFL, MLB), `CLA-062` and `CLA-084` extracts.
- `CLA-084_scripts/feat.jsonl`, used for the NHL rating and the empty-net goals field `eng_x`.
- `CLA-305_scripts/ticket_legs_rung.jsonl`.
- `CLA-111_scripts/wf_slips.jsonl`.

Ledger: `ledger_entry_cla584.json` (11 tested versions, 0 promotions).
