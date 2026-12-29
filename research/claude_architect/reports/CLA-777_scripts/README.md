# CLA-777 scripts: live/sharp layer on CLA-728 (leg-selection rules), pass 2

Report: `../cla-777_live_and_sharp_market_integration_follow_through_on_report_c.md`.
Every number came from inline jq on Dec 28, 2026, about 10:35–11:05 AM PT. `cla777_live_rung_layer.py` was **not executed**.
No SQLite database was opened. Graded rows end Dec 26; nothing dated Dec 27+ was opened for outcomes.

## Inputs (read-only, reused)

| File | Rows | Used for |
|---|---:|---|
| `../CLA-705_scripts/rq_join.jsonl` | 14,230 NBA tracker legs, Dec 3–26 (12,205 after the price filter) | T2 dependence on unselected legs with in-force mid at tip − 60 (`mid`) and tip − 5 (`m5`), teammate-news class `cls` |
| `../CLA-695_scripts/pl695.jsonl` | 11,490 placed ticket-legs Dec 1–26 | T3 dependence by phase |
| `../CLA-577_scripts/tickets.jsonl` | 565 tickets | T1/T5/T6 RFQ markup |
| `../CLA-765_scripts/l765.jsonl` | 10,953 placed ticket-legs with lead, bid/ask, steam, teammate news | T5 per-ticket live inputs |

## Programs (R = /workspace/master-betting/research/claude_architect/reports)

- **T1 markup × in-play share:** tickets with every ask, 0 < px < 1, gd ≥ Nov 1, fair 10–1000× (bands) or 10–5000× (regression). `e = ln(fair) + ln(px) − (−0.1088 + 0.0039 n + 0.0757 ln fair)`; share = legs with `ph` live/tipping ÷ legs with known `ph`. OLS e ~ share, date-clustered sandwich SE.
- **T2 dependence on tracker legs:** filter `y != null`, 0.5 < mid < 0.995, 0.005 < m5 < 0.995. Player = ticker segment 3 minus trailing digits. Per game, every pair: class SPsame (same player, same stat), SPdiff (same player, other stat), TEAM, OPP; side pair; news = either leg's `cls != "none"`. Sums c = Π(y − p), s = √Π p(1−p) at both prices → `t2_game_pair_sums.json` (112 games). ρ = Σc/Σs, game-clustered SE. Folds F1 ≤ Dec 9, F2 ≤ Dec 17, F3 after.
- **T3 dependence by phase (placed):** `pl695`, unique by `mt|sd` (first), graded, 0.5 < ask < 0.995, `ph != unknown`; pair class × (both pre / one live / both live).
- **T5 ticket live inputs:** `cat l765 tickets | jq -n 'reduce inputs …'` keyed on ticket id; ≥ 50% of legs covered → `t5_ticket_live_inputs.json` (141 tickets, 13 dates). Bands of min lead, mean width (a − b), steam-against share (mnow − m60 ≤ −2¢), teammate-news share; date-clustered SE. OLS e ~ mean width (cents).
- **T6 markup by tag:** pregame tickets, tag contains `PROT` / other / none.
- **T7 panel calibration:** `rq_join` same filter, hit vs mid at tip − 60 and tip − 5, Brier, by news class.

## Outputs

- `t2_game_pair_sums.json`, `t5_ticket_live_inputs.json` (reusable).
- `multiple_testing_ledger.jsonl` (116 looks).
- `cla777_live_rung_layer.py` (unexecuted shadow port: L0–L4 checks, CLA-728 family caps, realized-target rung builder with the in-play tax, shadow rows).
