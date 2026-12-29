# CLA-297 scripts

Support files for `../cla-297_implementation_prototype_follow_through_on_report_cla_271_im.md` (follow-through on the CLA-271 gap-context prototype).

Executed on 2026-12-27 with `python3` 3.13, standard library only. `cla297_gap_context_v2.py` imports `../CLA-271_scripts/cla271_gap_context.py` by path. Inputs are JSON and JSONL files only. No database, network call, RFQ or order. No result for a game dated Dec 27 or later is read: `graded_panel()` and `prot_haircut_wf.py` drop those slates.

## Files

| File | Content |
|---|---|
| `cla297_gap_context_v2.py` | `pool_leg_row`, `ledger_ticket_row`, `rfq_forward`, `graded_panel`, `cell`, `width_table`, `band_table`; commands `pool`, `ledger`, `graded` |
| `prot_haircut_wf.py` | Walk-forward class haircut for protected YES floors (`CLA-175_scripts/tl.jsonl`) |
| `drift_windows.py` | CLA-271 drift monitor at 7, 14 and 21 days |
| `test_cla297_gap_context_v2.py` | 16 unit tests (all pass) |
| `shadow_pool_legs_latest_1352.jsonl`, `res_pool_latest_1352.json` | 471 leg rows (`cla297_gap_context.leg.v2`) for the pool generated 1:52 PM PT |
| `shadow_tickets_2026-12-27.jsonl`, `shadow_ticket_legs_2026-12-27.jsonl`, `res_ledger_2026-12-27.json` | 23 sealed ticket rows (`.ticket.v2`), 1,689 leg rows, RFQ scores |
| `graded_bidask_legs.jsonl`, `res_graded.json` | 405 placed legs with bid, ask and grade (Dec 25–26) |
| `res_prot_haircut.json`, `res_drift_windows.json` | Tables behind report sections 5.2 and 5.5 |
| `*_stdout.json` | Console output of the three module commands |

## Commands (from the repository root, one per call)

```
python3 research/claude_architect/reports/CLA-297_scripts/test_cla297_gap_context_v2.py
python3 -I research/claude_architect/reports/CLA-297_scripts/cla297_gap_context_v2.py pool data/prewarm_pool/latest_pool.json research/claude_architect/reports/CLA-297_scripts latest_1352
python3 -I research/claude_architect/reports/CLA-297_scripts/cla297_gap_context_v2.py ledger data/real_kalshi_combos.jsonl research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl research/claude_architect/reports/CLA-297_scripts
python3 -I research/claude_architect/reports/CLA-297_scripts/cla297_gap_context_v2.py graded data/real_kalshi_combos.jsonl research/claude_architect/reports/CLA-297_scripts
python3 -I research/claude_architect/reports/CLA-297_scripts/prot_haircut_wf.py research/claude_architect/reports/CLA-175_scripts/tl.jsonl research/claude_architect/reports/CLA-297_scripts/res_prot_haircut.json
python3 -I research/claude_architect/reports/CLA-297_scripts/drift_windows.py research/claude_architect/reports/CLA-185_scripts/panel.jsonl research/claude_architect/reports/CLA-297_scripts/res_drift_windows.json
```

## Check values

| Quantity | Value |
|---|---|
| Pool, pre-game protected YES floors | 333 (NBA 303, NFL 30); ask ≥ 0.90: 179; `audit_est` ≥ 0.90: 142; `p_shadow` ≥ 0.90: 40 |
| Pool, protected floors wider than 2c | 271 of 333; mean width 0.035 |
| Haircut, under 96c, scored dates | 404 legs, 5 dates; hit 0.8242, ask 0.8815; Brier 0.1464 → 0.1435; change −0.0029 (SE 0.0014) |
| Haircut, 90c to under 96c | 183 legs, 4 dates; gap −0.0656 → +0.0105; change −0.0042 (SE 0.0020) |
| Protected floors at 96c+ | 93 of 93 hit |
| Haircut as of Dec 27 (December legs) | 0.0645 from 687 legs |
| Graded bid/ask panel | 79 fills, 72 graded, 405 unique legs; Brier `audit_est` minus ask −0.0001 (SE 0.0005) |
| RFQ, Dec 27, constant frozen at 0.0010362 | 23 fills, $68.73; mean abs. log error 1.167 / 0.466 / 0.311 (product / $0.0006 rule / constant); bias +0.106 |
| RFQ, three sports / one or two | 14 fills: 0.305, bias +0.305; 9 fills: 0.321, bias −0.203 |
| Dec 27 tickets, expected misses | 148.2 (ask), 167.8 (`audit_est`), 215.9 (`p_shadow`) over 23 tickets |
| Drift, NHL 14 d | ready 6 of 13; model alert on 5; realised gap when on +0.005 |
| Pre-bet receipts, Dec 27 | 27 live, 27 BLOCK; leg blocks 2,089 / 597 / 340 / 140 |

## Traps

- The pool's `model_p` is a raw pmf value. Only `p_cal`, `cal_p` or `model_p_cal` feed the CLA-271 cap.
- A NO leg on a `*PROT` series is a player ceiling (`NO_CEIL`), not a protected floor.
- Ledger fill legs before Dec 27 often have no `game_key`; the game comes from the second part of the ticker.
- Older placers stored no bid, so only 72 graded protected floors have one.
- The 23 fills of Dec 27 are five nested ticket families from one afternoon; treat them as one date.
- Three Python commands chained after a directory change are refused by the session's permission layer; run one command per call from the repository root.
