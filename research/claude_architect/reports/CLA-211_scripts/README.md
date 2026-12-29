# CLA-211 scripts and outputs

Written 2026-12-27 for the follow-through on CLA-178. Everything here is read-only against the repository: inputs are JSONL extracts from earlier briefs, no database or network source is touched, and outputs are written only into this folder.

Run from `research/claude_architect/reports`:

```
python3 -I -B CLA-211_scripts/cla211_placed.py  > CLA-211_scripts/placed_out.txt
python3 -I -B CLA-211_scripts/cla211_tracked.py > CLA-211_scripts/tracked_out.txt
python3 -I -B CLA-211_scripts/cla211_counts.py  > CLA-211_scripts/counts_out.txt
python3 -I -B CLA-211_scripts/cla211_extra.py
python3 -I -B CLA-211_scripts/cla211_rule_audit_v2.py --selftest
python3 -I -B CLA-211_scripts/cla211_run_v2_backfill.py
```

Use `-B`. Without it, importing `../CLA-178_scripts/cla178_rule_audit.py` writes a `__pycache__` into that folder. One such cache was left there by the first run of this brief (removal was refused in the session); it is safe to delete.

## Files

| File | Content |
|---|---|
| `cla211_placed.py` | Replication of CLA-178, first run of the v1 prototype over 413 tickets, R178 status tables, walk-forward offsets, ticket replay variants, placed same-player pairs, protected YES against the standard-series twin quote at the placement second |
| `cla211_tracked.py` | Cost-ratio flags by date block on `CLA-182_scripts/panel.jsonl`, walk-forward Brier against the mid, ask bands, same-player pair structure, Dec 26 NHL holdout, mid-based ticket replay, Dabble same-player pairs |
| `cla211_counts.py` | On-ticket pair-type counts, protected YES by band and date, fills by zone |
| `cla211_extra.py` | Return per $1 at the product-of-asks price for each replay variant |
| `cla211_rule_audit_v2.py` | Shadow audit v2 (`combo_rule_audit.v2`): de-duplication, pair types, exact joint for ladder and corridor pairs, `p_leg`, revised protected-floor flag. `--selftest` prints `PASS` and the example values used in the report |
| `cla211_run_v2_backfill.py` | Runs v2 over every fully priced graded ticket and joins outcomes |
| `combo_rule_audit_backfill.jsonl` | 413 v1 audit records with `y` per leg, `n_miss`, `ticket_hit`, `slate` |
| `combo_rule_audit_v2_backfill.jsonl` | 413 v2 audit records, same join |
| `prot_twin_asof.jsonl` | 575 protected YES legs with twin mid as of placement (`tm_asof`), last pre-game twin mid (`tm_last`), quote age and an after-tip flag |
| `placed_out.txt`, `tracked_out.txt`, `counts_out.txt` | Printed tables behind every number in the report |

## Check values

| Quantity | Value |
|---|---|
| Core tickets / fully priced / slates | 560 / 413 / 44 |
| Duplicate ticket-leg rows removed from `CLA-175_scripts/tl.jsonl` | 73 (4 tickets) |
| Rule replay, highest ask per game, ties to last listed / first listed | 159 of 158.6 expected (298 tickets) / 166 of 159.1 (300 tickets) |
| Full R178 replay | 71 survived, 71.6 expected, 305 tickets; return per $1 0.611 |
| `ADMIT` legs, test dates | 4,013 legs, ask 90.3, hit 90.8 |
| `R8_PROT_SOFT` legs, test dates | 481 legs, ask 89.9, hit 84.6 |
| Tracked OK / `KAPPA_HIGH` / 98c+ return per $1 | 0.992 / 0.971 / 0.971 |
| Corridor pairs (tracked) | 1,811 pairs, correlation −0.146, both-hit 75.5, exact 75.1, product of asks 81.5 |
| Protected YES 95c+ / 85–94c | 114 of 117 / 399 of 473 |
| v2 self-test | `p_survive_ask` 0.7110, `p_survive_struct_ask` 0.7460, `p_survive_leg` 0.6460, `p_survive_struct_leg` 0.6791 |

## Traps

- Survivor count ÷ expected can read 1.00 while return per $1 is 0.6: long tickets under-survive and carry the payouts. Report both.
- Unique-leg keys differ between briefs (market, side, R178 status here; market, side, independence flag in CLA-178), so group counts differ by 1–6%.
- The ledger stores no bid for placed legs, so `kappa`, `WIDE_QUOTE` and the mid-based survival are null on every historical ticket; cost-ratio tests need the tracker panel.
- `k` in `CLA-175_scripts/tl.jsonl` counts void legs; a recount over graded legs differs on 708 ticket-legs.
