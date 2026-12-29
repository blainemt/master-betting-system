# Floor-rule label note (2026-12-03, no old rows rewritten)

build5.py used to write `floor_rule='cal_ge_floor'` on every Dec 3 ticket, but the live gate was:

- NBA/NHL legs: `p_adj >= model_floor` (now labeled `p_adj_ge_floor`)
- CBB legs: `cal_use >= model_floor`, with `cal_use = min(ask, p_cal_regular)` (now labeled `cal_use_ge_floor`)

`cal_use` itself is a policy haircut, not a fitted calibration, for NBA/NHL (YES 0.973×ask, NO ask−0.015, NHL NO ask−0.105 at ask≥0.90). This note does not change any historical jsonl, ticket_meta, receipt, or placed_*.json row.

Source: placed_*.json for the 15 Dec 3 live tickets, cross-checked against Blindspots pass 59 (`research/blindspots/2026-12-03_floor-test-gates-on-padj-not-cal.md`). 0 of 420 legs have `p_adj` below that ticket's floor. 82 of 420 have `cal_use` below the floor.

## Clean on cal_use (every leg's cal_use >= floor)

These would also have cleared a true `cal_ge_floor` gate.

- GAa (50x@75, 37 legs, NHL+CBB)
- HCa (50x@80, 33 legs, NBA+NHL+CBB)
- QDa (2-leg 1.35x mistake; counts for no cell; CBB only)

## Not clean on cal_use (gated on p_adj for NBA/NHL; some legs' cal_use < floor)

| Ticket | Cell | cal_use below floor | n legs |
|---|---|---|---|
| Bd | 250x@85 (under-target) | 21 | 53 |
| QNa | 500x@75 | 15 | 22 |
| QPa | 250x@70 | 14 | 15 |
| IBa | 100x@80 | 9 | 36 |
| JAa | 50x@85 | 6 | 33 |
| HAa | 250x@75 | 5 | 27 |
| QVa | 500x@70 | 4 | 26 |
| GFa | 100x@70 | 4 | 17 |
| GCa | 50x@80 (under-target; later filled by HCa) | 1 | 32 |
| GJa | 1000x@70 | 1 | 39 |
| QRa | 100x@75 | 1 | 24 |
| QXa | 50x@70 | 1 | 24 |

New builds (after this note, no tickets placed in the 3:25 PM PT pass) write `floor_rule='p_adj_ge_floor'`, `'cal_use_ge_floor'`, or `'cal_use_ge_floor+p_adj_ge_floor'` when mixed, and assert each accepted leg clears the variable its label names. CBB spread/total cal_use is now `min(ask, p_cal_regular)-0.02` (moneylines stay at `min(ask, p_cal_regular)`); Exp 166 will decide whether that haircut stays after Dec 4.

## Open-cell dry run after the haircut (3:26 PM PT, no placements)

Same env as the 2:47–3:15 PM rebuild (`ONLY=nba,nhl,cbb`, `MINLEAD=12`, `MINTIP_PT=15:15`, `SORT=cheap`, `MAXPG=99`, `MINPOSTED_FRAC=0.8`). 1000x cells used `POSTED=1500` (1.5× target). Asserts on the labeled floor variable all passed.

CBB legs in the time-eligible pool that clear the floor, before vs after the 0.02 spread/total haircut: 84→79 at 70%, 65→60 at 75%, 33→28 at 80%, 26→17 at 85%.

Distinct-leg builds (`REUSE=0`): no open cell is buildable (best posted 132.6x on 1000x@75; 3.0x or 1.2x on the rest).

With reuse (distinct pool already exhausted):

| Cell | Before posted / legs / buildable | After posted / legs / buildable |
|---|---|---|
| 1000x@75 | 1647.1x / 29 / yes | 1563.8x / 29 / yes (2 CBB totals dropped, 2 NHL added) |
| 250x@80 | 335.3x / 29 / yes | 331.3x / 29 / yes (1 CBB total dropped, 1 NHL added) |
| 500x@80 | 698.1x / 33 / yes | 681.5x / 33 / yes (1 CBB total dropped, 1 NHL added) |
| 1000x@80 | 1669.3x / 38 / yes | 1629.5x / 38 / yes (1 CBB total dropped, 1 NHL added) |
| 100x@85 | 149.0x / 39 / yes | 138.5x / 40 / yes (5 CBB spreads dropped; 4 NBA + 2 high-ask totals added) |
| 250x@85 | 335.9x / 49 / yes | 260.0x / 50 / yes (7 CBB spreads dropped; still ≥80% of 250) |
| 500x@85 | 586.2x / 58 / yes | 260.0x / 50 / **no** (same 85% pool as 250x@85; 260x < 400x) |
| 1000x@85 | 586.2x / 58 / no | 260.0x / 50 / no |

Still buildable after the haircut (reuse only): 1000x@75, 250x@80, 500x@80, 1000x@80, 100x@85, 250x@85. Newly unbuildable: 500x@85.
