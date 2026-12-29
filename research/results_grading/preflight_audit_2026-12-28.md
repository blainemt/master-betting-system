# Pre-Flight Audit — 2026-12-28

Updated: Dec 28, 2026 ~7:40 PM PT (Results & Grading evening settlement check).

Scope this pass: the **19** Dec 28 tickets settled so far (2 at 5:27 PM PT, 8 at 6:48 PM PT, 8 at 7:10 PM PT, 1 at 7:30 PM PT). The rest of the Dec 28 slate is still open, so this audit will be updated as more tickets settle and legs finalize.

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-28` (file still stale since `2026-12-23`, 625 lines).
- `research/preflight/2026-12-28_*.md`: **0** files.
- `research/preflight/receipts/2026-12-28/*.json`: receipts exist for the placed Dec 28 tickets. All 19 settled tickets have a receipt, verdict `BLOCK`.

## Settled so far (`slate_date=2026-12-28`)
| Ticket | Suffix | PF verdict | Placed? | Result | Missed leg(s) | Missed leg flagged BLOCK? |
|---|---|---|---|---|---|---|
| D28_CONV_100X | LJL4ICLYE | BLOCK | yes, blocked override | LOST -$4.9688 | Carolina over 4.5 goals NO @ 0.69 | yes: `unscreened_price_proxy`, `calibrated_model_p` |
| D28_CONV_250X | OYKMWI3VO | BLOCK | yes, blocked override | LOST -$4.9974 | Carolina over 4.5 goals NO @ 0.69 | yes: `unscreened_price_proxy`, `calibrated_model_p` |
| D28_EVE_85_50X | 4GZGNDXZL | BLOCK | yes, blocked override | LOST -$4.9966 | Detroit wins by over 1.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_EVE_85_100X | CCCJVU7ZT | BLOCK | yes, blocked override | LOST -$4.9984 | Detroit wins by over 1.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_EVE_90A_50X | V7JDALQCL | BLOCK | yes, blocked override | LOST -$4.9992 | Detroit wins by over 1.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_EVE_90A_100X | U6XPTNGTF | BLOCK | yes, blocked override | LOST -$4.9945 | Detroit wins by over 1.5 goals NO @ 0.93; Detroit over 5.5 goals NO @ 0.99 | yes, both legs blocked |
| D28_EVE_90A_250X | NIGDDE7RS | BLOCK | yes, blocked override | LOST -$4.9715 | Detroit wins by over 1.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_EVE_90A_500X | S6N3DAZUK | BLOCK | yes, blocked override | LOST -$4.9916 | Detroit over 5.5 goals NO @ 0.99 | yes, including `no_duplicate_no_legs_across_tickets` |
| D28_EVE_90A_1000X | 4KINKTPFN | BLOCK | yes, blocked override | LOST -$4.9934 | Detroit wins by over 1.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_EVE_90B_50X | K2DYUF2BJ | BLOCK | yes, blocked override | LOST -$4.9943 | Detroit wins by over 1.5 goals NO @ 0.93; Detroit over 5.5 goals NO @ 0.99 | yes, both legs blocked |
| D28_EVE_90B_250X | G6G5HE4ZI | BLOCK | yes, blocked override | LOST -$4.9765 | Detroit wins by over 1.5 goals NO @ 0.93; Detroit over 5.5 goals NO @ 0.99 | yes, both legs blocked |
| D28_EVE_90B_1000X | 53EHFEHQY | BLOCK | yes, blocked override | LOST -$4.9761 | Detroit over 5.5 goals NO @ 0.99 | yes, including `no_duplicate_no_legs_across_tickets` |
| D28_OPEN_50X | DAD62OYTA | BLOCK | yes, blocked override | LOST -$4.9934 | Detroit over 5.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p` |
| D28_OPEN_100X | D3ZOS3ZG6 | BLOCK | yes, blocked override | LOST -$4.9974 | Detroit over 5.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p` |
| D28_OPEN_250X | UPBEBK3RN | BLOCK | yes, blocked override | LOST -$4.9529 | Detroit over 5.5 goals NO @ 0.93 | yes: `unscreened_price_proxy`, `calibrated_model_p` |
| D28_OPEN_500X | A4YFKCISY | BLOCK | yes, blocked override | LOST -$4.9546 | Detroit over 5.5 goals NO @ 0.93; later also Michael Porter Jr. 4+ rebounds YES @ 0.89 | Detroit leg blocked; Porter leg blocked on `calibrated_model_p` |
| D28_OPEN_1000X | P2IL7FZAZ | BLOCK | yes, blocked override | LOST -$4.8634 | Detroit over 5.5 goals NO @ 0.93; later also Michael Porter Jr. 4+ rebounds YES @ 0.89 | Detroit leg blocked; Porter leg blocked on `calibrated_model_p` |
| D28_CONV_50X | 7VVQDFLQX | BLOCK | yes, blocked override | LOST -$4.9715 | Winnipeg over 2.5 goals YES @ 0.68 | yes: `unscreened_price_proxy`, `calibrated_model_p` |
| D28_PM_50X | PXMBPB7BC | BLOCK | yes, blocked override | LOST -$4.9801 | Michael Porter Jr. 4+ rebounds YES @ 0.86 | yes: `calibrated_model_p` (raw model_p only) |

Later leg grades also show extra misses on the already-lost 5:27 PM PT tickets, after those tickets had already settled:
- `D28_CONV_100X`: San Jose wins by over 2.5 goals NO @ 0.84; Carolina wins by over 2.5 goals NO @ 0.69.
- `D28_CONV_250X`: those two spread legs, plus Winnipeg over 2.5 goals YES @ 0.68.

## Counts (19 settled tickets)
- **Tickets that passed Pre-Flight:** **0**
  - **False passes** (passed Pre-Flight, then a leg missed): **0**
- **Tickets that FAILED Pre-Flight (`BLOCK`) and were placed anyway:** **19**, all LOST.
  - Blocking findings: **2322** (`calibrated_model_p` 1338, `unscreened_price_proxy` 624, `zero_closed_settled_started` 320, `no_duplicate_no_legs_across_tickets` 40).
  - Every missed leg named above was itself flagged BLOCK on that ticket's receipt.
- **False rejects** (rejected or swapped out by Pre-Flight, then hit): **0** recorded. Incomplete, because `REJECT_LOG.jsonl` has no Dec 28 rows and there is no `2026-12-28_*.md` pass log.
- **UNVERIFIED checks:** **2087** (`sharp_consensus` 1338, `player_availability` 405, `nhl_starting_goalies_confirmed` 191, `maker_scare_off_99c_100c` 53, `injury_report_fresh` 24, `officials_context` 19, `weather_context` 19, `pace_context` 19, `rfq_quote_shopping_log` 19).
- **Tickets that skipped Pre-Flight:** **0** of the 19 settled tickets. All have receipts.

## Build-process note
All 19 losing tickets were Pre-Flight `BLOCK` and were placed anyway. The 10 settled `D28_EVE_*` tickets were audited at 5:30 PM PT, after the Detroit–Buffalo game start recorded on the receipt (4:00 PM PT), and the missed Detroit legs were blocked as `zero_closed_settled_started`. Several tickets also carried `receipt_fill_to_fair_below_absolute_floor` placement flags. This is a placement-process issue, not a model-tail or `p_cal > ask` proposal.
