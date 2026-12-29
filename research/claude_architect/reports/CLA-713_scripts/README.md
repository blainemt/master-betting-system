# CLA-713 scripts (follow-through pass 2 on CLA-667)

Report: `../cla-713_implementation_prototype_follow_through_on_report_cla_667_li.md`. Research only: no database, no network, no order/RFQ, no Dec 27+ outcome. Run everything with `python3 -I` from this folder.

| File | What |
|---|---|
| `cla713_live_gate_v2.py` | Prototype module: `leg_gate()`, `ticket_gate()`, `dabble16()`, `standing_flags()`. Schemas `cla713.live_gate_leg.v2`, `cla713.live_gate_ticket.v2`, `cla713.dabble16.v2`. Stdlib only. |
| `test_cla713_gate_v2.py` | 22 unit tests, all pass. |
| `cla713_followthrough_tests.py` | Passes A–F. Reads `CLA-638_scripts/{q_slim,dk_join}.jsonl`, `CLA-667_scripts/legs667.jsonl`, `CLA-453_scripts/legs453.jsonl`. Writes `results713.json`, `shadow_cla713_placed_legs.jsonl` (10,772 placed ticket-legs with v2 market-state rows), `shadow_cla713_tickets.jsonl` (273 tickets). About 10 s. |
| `cla713_pass2.py` | Valid-book steam cells, PROT bands, ticket attribution (strict v2), Dabble pairs → `results713_pass2.json`. Re-runs pass A–F on import. |
| `cla713_pass3.py` | MOVED cell, walk-forward, floor-crossing check, attribution with phase NOT_EVALUATED → `results713_pass3.json`. |
| `cla713_pass4.py` | Unique-wave, game-clustered stats per removal reason → `results713_pass4.json`. |
| `cla713_replay_dabble.py` | Dabble 16 builds with the v2 module on NBA+NHL tracker legs, Dec 3–26 → `shadow_cla713_dabble16_replay.jsonl` (only 0 or 16 legs). |
| `multiple_testing_ledger.jsonl` | 221 cells in 9 families; 0 promotions. |

Clock: tracker `tip`/`t` and placement `ts` are all Pacific local strings (`-08:00`, ` PT` or bare); parsed on one clock. The leg-reuse bucket table was computed with an inline `jq -s` one-liner over `shadow_cla713_placed_legs.jsonl` (in the report, section 4.5).
