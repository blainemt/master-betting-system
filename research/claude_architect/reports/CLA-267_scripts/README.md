# CLA-267 scripts

Support files for `../cla-267_implementation_prototype_findings.md` (implementation prototype of the GB-145 "Findings" rule set left by CLA-177 and CLA-206).

Everything here was executed on 2026-12-27 with `python3` 3.13, standard library only. Inputs are JSONL extracts from earlier briefs. No database, network call, RFQ or order. Paths are relative to `research/claude_architect/reports/`.

## Files

| File | Content |
|---|---|
| `cla267_findings_shadow.py` | Rule engine: walk-forward price curve, trim to rung (with a `margin`), 98.5c gate, same-second surcharge flag, quote sanity, standing-rule flags, shadow-row builder, Dabble 16-leg check, and the `replay` command |
| `test_cla267_findings_shadow.py` | 18 unit tests (all pass) |
| `parity_check.py` | Ticket-by-ticket parity with `CLA-206_scripts/replay_wf.jsonl`, margin sensitivity, nested-pair detail, placed legs at 98.5c+ |
| `shadow_replay.jsonl` | 151 rows, schema `cla267_findings_shadow.v3`, one per real fill with a logged rung target (Dec 3 – Dec 26) |
| `res_replay.json`, `replay_stdout.json` | Replay summary (panel, trim, leg segments at 90c+, nested pairs) |
| `res_parity.json` | Output of `parity_check.py` |
| `_probe.py` | Two-line interpreter check; safe to delete |

## Commands

```
python3 CLA-267_scripts/test_cla267_findings_shadow.py
python3 -I CLA-267_scripts/cla267_findings_shadow.py replay CLA-079_scripts/obs.jsonl CLA-206_scripts/tl2.jsonl CLA-176_scripts/nested_pairs.jsonl CLA-267_scripts
python3 -I CLA-267_scripts/parity_check.py CLA-079_scripts/obs.jsonl CLA-206_scripts/tl2.jsonl CLA-206_scripts/replay_wf.jsonl CLA-176_scripts/nested_pairs.jsonl CLA-267_scripts/shadow_replay.jsonl
```

## Check values

| Quantity | Value |
|---|---|
| Pricing panel | 344 rows, 21 days; 219 test fills on 16 days |
| Full-sample slopes | 0.149, 0.284, 0.407 |
| Walk-forward error, curve / ask product | 0.3064 / 0.6315 |
| Residual above +0.30 / below −0.30 on test fills | 32 / 52 |
| Targeted fills / reachable | 151 / 117 (short 41, within 5% 16, over 60) |
| Trim, margin 0 | 51 tickets, 224 legs, 22 misses, mean ask 0.9151, median gain 1.334, 0 tickets saved, expected wins 1.2743 → 1.4289 |
| Trim, margin 0.08 | 39 tickets, 152 legs, 14 misses, expected wins 1.2743 → 1.3671 |
| Unique legs at 90c+ | 3,183; ask 0.9297; hit 0.9252; 238 misses; Brier 0.06886 |
| Nested pairs, 1–5 legs removed (8) | carry-residual MAE 0.140, full credit 0.161, curve only 0.789 |
| Leg-sides ever placed at 98.5c+ | 87 with 3 misses (all unprotected NBA YES props) |

## Traps

- `CLA-206_scripts/replay_wf.jsonl` stores `posted` rounded to a whole number. Its reachability filter used that rounded value, so five boundary tickets differ from this replay (116 there, 117 here). None is trimmed.
- On four Dec 25–26 fills the logged `target` equals the ticket's own posted multiple. It is not a rung.
- `tl2.jsonl` has no bids, so `kappa_mid` and `p_hit_shadow` are null in `shadow_replay.jsonl`.
- Counting legs at 98.5c+ after taking each leg's first placement gives 64; counting any placement at 98.5c+ gives 87 (81 under 99.5c). Same three misses.
- The ticket's residual carries to a shorter ticket only for small removals. For removals of six legs or more the curve alone predicts better.
