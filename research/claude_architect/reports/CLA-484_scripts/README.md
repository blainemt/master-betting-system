# CLA-484 scripts (follow-through on CLA-457)

Python 3.13 standard library only. All inputs are earlier report extracts (no database, no
`data/` scan, no Dec 27+ outcomes). Run from any directory; paths are absolute.

| Order | File | Reads | Writes | What |
|---|---|---|---|---|
| 1 | `a1_panel_and_counterfactuals.py` | `CLA-457_scripts/tk457.jsonl`, `CLA-457_scripts/legs457.jsonl`, `CLA-453_scripts/legs453.jsonl` | `a1_join.json`, `a1_substitution_cf.json`, `legs484.jsonl` | Joins the 277-ticket panel to placement bid/mid (10,953 of 10,953 legs join; 9,156 have a bid); first-pass substitution (drops unfilled legs, superseded by a2) |
| 2 | `a2_substitution_detail.py` | a1 (imported) | `a2_substitution_detail.json`, `a2_tickets_all4.jsonl` | Constant-multiple swap counterfactual per rule, unfilled legs kept, 10 random-swap controls, date-clustered SE |
| 3 | `proto457.py` | — | — | Verbatim CLA-457 §6.3 prototype |
| 4 | `a3_proto_parity_and_dependence.py` | `legs484.jsonl`, tk457 | `a3_parity_dependence.json` | Prototype parity, P5 threshold check, same-player permutation test (2,000 within-date/class/ask-bucket shuffles), P3 by date, live-rule replay |
| 5 | `a4_dabble_team_cap.py` | `CLA-112_scripts/regrade.jsonl` | `a4_dabble.json` | Dabble teammate dependence vs pm, team concentration, P9 swap with 20 controls |
| 6 | `a5_combined_swap_legs_dollars.py [VARIANT] [TAG]` | a1 (imported) | `a5_combined_swap.json` (default four rules), `a6_p1p3_swap.json` (`P1_dup+P3_prot_lt96 a6_p1p3_swap`) | Leg hit/ask/Brier of replaced vs substitute legs, per-date stability, hindsight dollars |
| 7 | `cla484_practical_rule_audit_v2.py` | — | — | Corrected shadow audit (defects D1–D5 in the module docstring) |
| 8 | `test_cla484_v2.py` | `legs484.jsonl`, tk457 | — | 9 tests (7 synthetic, 2 replay on the 277 tickets); all pass |

Swap rule used everywhere: a vetoed leg is replaced by a same-slate-date leg from the placed
pool that is not on the ticket, whose unit (player or team market) is not on the ticket, that
is not itself vetoed (PROT<96, std-YES twin, NCAAB), with ask within 0.02 (then 0.05) of the
old ask, nearest ask first, ties by a seeded hash. No substitute -> the old leg stays. Controls
swap the same number of randomly chosen non-vetoed legs through the same procedure.
