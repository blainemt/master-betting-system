# Pre-Flight Audit — 2026-12-28

Updated: Dec 28, 2026 ~8:18 PM PT (Results & Grading evening settlement check).

Scope this pass: the **24** Dec 28 tickets settled so far (2 at 5:27 PM PT, 8 at 6:48 PM PT, 8 at 7:10 PM PT, 1 at 7:30 PM PT, 1 at 7:43 PM PT, 2 at 7:44 PM PT, 2 at 7:53 PM PT). The rest of the Dec 28 slate is still open, so this audit will be updated as more tickets settle and legs finalize.

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-28` (file still stale since `2026-12-23`, 625 lines).
- `research/preflight/2026-12-28_*.md`: **0** files.
- `research/preflight/receipts/2026-12-28/*.json`: receipts exist for the placed Dec 28 model tickets. The untracked `36ZKWPHWD` combo has no receipt.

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
| untracked 36ZKWPHWD | 36ZKWPHWD | no receipt | skipped Pre-Flight | WON +$0.9633 | none (Boston wins YES and Toronto wins YES both hit) | n/a |
| D28_EVE_90B_100X | FD4FJ6IB6 | BLOCK | yes, blocked override | LOST -$4.9944 | Cleveland over 116.5 points NO @ 0.91 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_EVE_90B_500X | FJSM7TM6L | BLOCK | yes, blocked override | LOST -$4.9765 | Cleveland over 116.5 points NO @ 0.91 | yes: `unscreened_price_proxy`, `calibrated_model_p`, `zero_closed_settled_started` |
| D28_CONV_1000X | QPGXNVICE | BLOCK | yes, blocked override | LOST -$4.9675 | Neemias Queta 2+ assists YES @ 0.66 | yes: `calibrated_model_p` (raw model_p only) |
| D28_CONV_500X | IT3HTDGX2 | BLOCK | yes, blocked override | LOST -$4.9035 | Neemias Queta 2+ assists YES @ 0.66 | yes: `calibrated_model_p` (raw model_p only) |

Later leg grades also show extra misses on already-lost tickets, after those tickets had already settled:
- `D28_CONV_100X`: San Jose wins by over 2.5 goals NO @ 0.84; Carolina wins by over 2.5 goals NO @ 0.69.
- `D28_CONV_250X`: those two spread legs, plus Winnipeg over 2.5 goals YES @ 0.68.
- Cleveland over 116.5 points NO @ 0.91 later missed on `D28_EVE_90A_50X`, `D28_EVE_90A_250X`, and `D28_EVE_90A_1000X`.
- Boston over 130.5 points NO @ 0.94 later missed on `D28_EVE_90A_100X`, `D28_EVE_90A_500X`, `D28_EVE_90B_50X`, `D28_EVE_90B_250X`, and `D28_EVE_90B_1000X`.

## Counts (24 settled tickets)
- **Tickets that passed Pre-Flight:** **0**
  - **False passes** (passed Pre-Flight, then a leg missed): **0**
- **Tickets that FAILED Pre-Flight (`BLOCK`) and were placed anyway:** **23**, all LOST.
  - Blocking findings: **2736** (`calibrated_model_p` 1556, `unscreened_price_proxy` 737, `zero_closed_settled_started` 394, `no_duplicate_no_legs_across_tickets` 49).
  - Every missed leg named above on a receipted ticket was itself flagged BLOCK on that ticket's receipt.
- **False rejects** (rejected or swapped out by Pre-Flight, then hit): **0** recorded. Incomplete, because `REJECT_LOG.jsonl` has no Dec 28 rows and there is no `2026-12-28_*.md` pass log.
- **UNVERIFIED checks:** **2409** (`sharp_consensus` 1556, `player_availability` 458, `nhl_starting_goalies_confirmed` 214, `maker_scare_off_99c_100c` 61, `injury_report_fresh` 28, `officials_context` 23, `weather_context` 23, `pace_context` 23, `rfq_quote_shopping_log` 23).
- **Tickets that skipped Pre-Flight:** **1** (`36ZKWPHWD`, untracked, no receipt). It won.

## Build-process note
All 23 losing settled Dec 28 tickets were Pre-Flight `BLOCK` and were placed anyway. The newly settled `D28_EVE_90B_100X` and `D28_EVE_90B_500X` were audited at 5:30 PM PT, after the Cleveland–Boston game start recorded on the receipt (5:00 PM PT), and the missed Cleveland team-total NO leg was blocked as `zero_closed_settled_started` and as an unscreened price-proxy leg with no model probability. `D28_CONV_500X` and `D28_CONV_1000X` were blocked because legs, including Neemias Queta 2+ assists YES, had raw `model_p` only and no calibrated probability; that Queta leg's raw `model_p` was 0.7041, under the 80% leg floor. This is a placement-process issue, not a model-tail or `p_cal > ask` proposal.

## Update — Dec 28, 2026 ~9:12 PM PT

7 more Dec 28 tickets settled, all LOST: `D28_PM_100X`, `D28_PM_250X`, `D28_PM_500X`, `D28_PM_1000X`, `D28_EVE_85_250X`, `D28_EVE_85_500X`, `D28_EVE_85_1000X`. Settled Dec 28 tickets are now **31**. No Dec 28 tickets remain open.

| Ticket | Suffix | PF verdict | Placed? | Result | Missed leg(s) | Missed leg flagged BLOCK? |
|---|---|---|---|---|---|---|
| D28_PM_100X | YW6W4GFLJ | BLOCK | yes, blocked override | LOST -$4.9728 | Brandin Podziemski 2+ assists YES @ 0.94; Brandin Podziemski 2+ rebounds YES @ 0.95 | yes, both: `calibrated_model_p` |
| D28_PM_250X | XDPFDHQZU | BLOCK | yes, blocked override | LOST -$4.9487 | those two Podziemski legs; Malachi Fields 10+ receiving yards YES @ 0.87 | yes, all three: `calibrated_model_p` |
| D28_PM_500X | T7JK5JMKD | BLOCK | yes, blocked override | LOST -$4.9373 | those two Podziemski legs; Malachi Fields 10+ receiving yards YES @ 0.87 | yes, all three: `calibrated_model_p` |
| D28_PM_1000X | PRKJHJJXR | BLOCK | yes, blocked override | LOST -$4.9377 | those two Podziemski legs; Jahmyr Gibbs 15+ receiving yards YES @ 0.87; Malachi Fields 10+ receiving yards YES @ 0.87 | yes: Podziemski and Fields on `calibrated_model_p`; Gibbs on `calibrated_model_p` and `unscreened_price_proxy` (no model probability) |
| D28_EVE_85_250X | D2ETRDZ53 | BLOCK | yes, blocked override | LOST -$4.9945 | Malachi Fields 10+ receiving yards YES @ 0.85 | yes: `calibrated_model_p`, `open_market` |
| D28_EVE_85_500X | SVGX4TUF5 | BLOCK | yes, blocked override | LOST -$4.9974 | Malachi Fields 10+ receiving yards YES @ 0.85 | yes: `calibrated_model_p`, `open_market` |
| D28_EVE_85_1000X | EC26R465A | BLOCK | yes, blocked override | LOST -$4.8904 | Malachi Fields 10+ receiving yards YES @ 0.85 | yes: `calibrated_model_p`, `open_market` |

Sources rechecked: `research/preflight/REJECT_LOG.jsonl` still has **0** rows dated `2026-12-28`. `research/preflight/2026-12-28_*.md`: **0** files.

## Counts (31 settled tickets)
- **Tickets that passed Pre-Flight:** **0**
  - **False passes** (passed Pre-Flight, then a leg missed): **0**
- **Tickets that FAILED Pre-Flight (`BLOCK`) and were placed anyway:** **30**, all LOST.
  - Blocking findings: **3374** (`calibrated_model_p` 1984, `unscreened_price_proxy` 849, `zero_closed_settled_started` 461, `no_duplicate_no_legs_across_tickets` 80).
  - Every missed leg named on a receipted ticket was itself flagged BLOCK on that ticket's receipt.
- **False rejects** (rejected or swapped out by Pre-Flight, then hit): **0** recorded. Incomplete, because `REJECT_LOG.jsonl` has no Dec 28 rows and there is no `2026-12-28_*.md` pass log.
- **UNVERIFIED checks:** **2893** (`sharp_consensus` 1984, `player_availability` 458, `nhl_starting_goalies_confirmed` 242, `maker_scare_off_99c_100c` 61, `officials_context` 30, `weather_context` 30, `pace_context` 30, `rfq_quote_shopping_log` 30, `injury_report_fresh` 28).
- **Tickets that skipped Pre-Flight:** **1** (`36ZKWPHWD`, untracked, no receipt). It won.

## Build-process note
All 7 newly settled tickets were Pre-Flight `BLOCK` and were placed anyway. The missed Podziemski and Fields legs were blocked because they had raw `model_p` only and no calibrated probability. Jahmyr Gibbs 15+ receiving yards YES on `D28_PM_1000X` was also blocked as an unscreened price-proxy leg with no model probability. The three `D28_EVE_85` tickets were audited at 5:32 PM PT, and the Fields leg was also blocked on `open_market`. This is a placement-process issue, not a model-tail or `p_cal > ask` proposal.


## Update — Dec 28, 2026 ~10:35 PM PT

No new Dec 28 tickets settled since the 9:12 PM PT check. Settled Dec 28 tickets remain **31**. No Dec 28 tickets are open.

Minnesota–Denver legs finalized after those tickets had already settled and lost. Each newly missed leg was flagged BLOCK on the placed ticket's Pre-Flight receipt:

| Missed leg | Side / ask | Tickets | Receipt checks |
|---|---|---|---|
| Minnesota wins by over 8.5 points | NO @ 0.87 | D28_EVE_85_250X, D28_EVE_85_1000X | BLOCK: `calibrated_model_p`, `price_proxy` |
| Denver over 103.5 points | YES @ 0.91 | D28_EVE_90A_1000X, D28_EVE_90B_100X, D28_EVE_90B_250X, D28_EVE_90B_500X, D28_EVE_90B_1000X | BLOCK: `calibrated_model_p`, `price_proxy` |
| Nikola Jokić 4+ assists | YES @ 0.99 | D28_OPEN_50X, D28_OPEN_100X, D28_OPEN_250X, D28_OPEN_500X, D28_OPEN_1000X, D28_EVE_90B_1000X | BLOCK: `calibrated_model_p`; OPEN receipts also `player_status` UNVERIFIED |
| Nikola Jokić 6+ assists | YES @ 0.89 | D28_PM_50X | BLOCK: `calibrated_model_p` |
| Cameron Johnson 2+ rebounds | YES @ 0.86 | D28_EVE_85_250X, D28_EVE_85_500X, D28_EVE_85_1000X, D28_PM_50X | BLOCK: `calibrated_model_p` |
| Cameron Johnson 1+ threes | YES @ 0.86 | D28_EVE_85_250X, D28_EVE_85_500X, D28_EVE_85_1000X | BLOCK: `calibrated_model_p` |
| Cameron Johnson 10+ points+rebounds+assists | YES @ 0.91 | D28_EVE_90A_50X, D28_EVE_90A_100X, D28_EVE_90A_250X, D28_EVE_90A_500X, D28_EVE_90A_1000X, D28_EVE_90B_1000X, D28_PM_100X, D28_PM_250X, D28_PM_500X, D28_PM_1000X | BLOCK: `calibrated_model_p` |
| LaMelo Ball 3+ threes | YES @ 0.66 | D28_CONV_50X, D28_CONV_1000X | BLOCK: `calibrated_model_p`; `player_status` UNVERIFIED |

Sources rechecked: `research/preflight/REJECT_LOG.jsonl` still has **0** rows dated `2026-12-28`. `research/preflight/2026-12-28_*.md`: **0** files.

## Counts (31 settled tickets, unchanged)
- **Tickets that passed Pre-Flight:** **0**
  - **False passes** (passed Pre-Flight, then a leg missed): **0**
- **Tickets that FAILED Pre-Flight (`BLOCK`) and were placed anyway:** **30**, all LOST.
- **False rejects** (rejected or swapped out by Pre-Flight, then hit): **0** recorded. Incomplete, because `REJECT_LOG.jsonl` has no Dec 28 rows and there is no `2026-12-28_*.md` pass log.
- **UNVERIFIED checks:** **2893** (unchanged ticket set).
- **Tickets that skipped Pre-Flight:** **1** (`36ZKWPHWD`, untracked, no receipt). It won.

## Build-process note
The newly finalized misses were on tickets already lost, and each of those legs was Pre-Flight `BLOCK` for no calibrated probability and was placed anyway. Cameron Johnson 1+ threes YES had raw model_p 0.7953 and LaMelo Ball 3+ threes YES had raw model_p 0.6515, both under the 80% leg floor. This is a placement-process issue, not a model-tail or `p_cal > ask` proposal.
