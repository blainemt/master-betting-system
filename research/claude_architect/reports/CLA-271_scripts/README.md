# CLA-271 scripts

Support files for `../cla-271_implementation_prototype_gap_context_from_masterfindings_md.md` (implementation prototype of the "Gap context" rules left by CLA-181 and CLA-208).

Everything here was executed on 2026-12-27 with `python3` 3.13, standard library only. Inputs are JSONL extracts from earlier briefs plus one `grep` of the forward-tracker log. No database, network call, RFQ or order. Paths are relative to `research/claude_architect/reports/`.

## Files

| File | Content |
|---|---|
| `cla271_gap_context.py` | The module: `leg_features`, `rank_legs`, `five_leg_check`, `drift_state`, `fit_k100`, `price_hat`, `price_hat_0006`, `delivered_payout`, `ticket_audit`, `dabble_slip`, `promotion_checks`, and the `replay` and `today` commands |
| `test_cla271_gap_context.py` | 32 unit tests (all pass) |
| `ticket_replay.py` | Leg and ticket functions over 224 placed tickets |
| `print_tables.py` | Text tables from `res_replay.json` |
| `res_replay.json` | Cap table, five-leg check, promotion windows, drift summary, width table, RFQ, Dabble, reliability |
| `res_ticket_replay.json` | Ticket and placed-leg cells, class crosstab |
| `res_today_2026-12-27.json` | Today's slate summary and drift state |
| `shadow_legs_replay.jsonl` | 3,550 leg rows, forward window, 3-hour quotes (`cla271_gap_context.leg.v1`) |
| `shadow_drift_replay.jsonl` | 49 drift rows (`.drift.v1`) plus the realised gap on each build date |
| `shadow_rfq_replay.jsonl` | 169 scored fills (`.rfq.v1`) |
| `shadow_tickets_replay.jsonl` | 224 ticket rows (`.ticket.v1`) with realised misses |
| `shadow_dabble_replay.jsonl` | 22 slip rows (`.dabble.v1.slip`) |
| `shadow_legs_2026-12-27.jsonl`, `shadow_drift_2026-12-27.jsonl` | Today's ungraded slate, written 9:20 AM PT |
| `tracker_dec27_raw.jsonl` | 3,337 tracker rows with a Dec 27 tip |
| `*_stdout.json` | Console output of the three commands |

## Commands

```
python3 CLA-271_scripts/test_cla271_gap_context.py
python3 -I CLA-271_scripts/cla271_gap_context.py replay CLA-185_scripts/panel.jsonl CLA-181_scripts/fills_sp.jsonl CLA-088_scripts/legs_u.jsonl CLA-271_scripts
python3 -I CLA-271_scripts/print_tables.py CLA-271_scripts/res_replay.json
python3 -I CLA-271_scripts/ticket_replay.py CLA-175_scripts/tl.jsonl CLA-185_scripts/panel.jsonl CLA-271_scripts
python3 -I CLA-271_scripts/cla271_gap_context.py today CLA-271_scripts/tracker_dec27_raw.jsonl CLA-185_scripts/panel.jsonl CLA-181_scripts/fills_sp.jsonl CLA-271_scripts 2026-12-27
```

`tracker_dec27_raw.jsonl` was made from the repository root with `grep -h -F '"tip":"2026-12-27' research/forward_tracker/log.jsonl`.

## Check values

| Quantity | Value |
|---|---|
| Panel rows | 32,773 |
| NCAAB, last quote, forward | 2,068 legs, hit 0.9154, Brier change of the cap −0.00380 (SE 0.00079), keep 1,696 at 0.9363 |
| NCAAB, 3 h, forward | 1,847 legs, hit 0.9117, Brier 0.08102 → 0.07660, change −0.00442 (SE 0.00111), keep 1,527 at 0.9371, drop 320 at 0.7906 |
| NCAAB, 3 h, claim | 3,824 legs, change −0.00436 (SE 0.00111), keep 3,267 at 0.9409 |
| Five-leg, last quote, forward | 46 tickets, 37 won, 37.70 predicted (capped), 41.98 (raw) |
| Five-leg, 3 h, forward | 45 tickets, 35 won, 37.17 predicted, 40.83 raw |
| Promotion windows, 3 h | 15 windows; checks pass 14 / 13 / 12 / 13; all four 10; evaluable 10; all four and evaluable 7 |
| Promotion windows, last quote | 15 windows; all four 14; evaluable 11; all four and evaluable 10 |
| Drift, NCAAB | 20 build dates, 17 ready, model alert on 15, capped alert on Dec 21 and Dec 22 |
| RFQ | 169 fills, 14 dates; mean abs. log error 0.634 / 0.311 / 0.287 (product / $0.0006 rule / one constant); paired −0.024 (SE 0.033) |
| RFQ, 3+ sports | 52 fills; 1.006 / 0.486 / 0.344; bias of the constant +0.222 |
| `k100` from all December fills | 0.0010362 |
| Dabble slips of 16 | 22 (19 through Dec 16: 11.21 expected, 10.68 hit) |
| Placed tickets | 224 priced; forward 123 tickets, $258.01, 621.6 expected misses, 734 actual |
| Protected YES floors under 96c, forward | 687 legs, hit 0.809, ask 0.874 |
| Class crosstab | 4,749 of 4,749 legs agree with the ledger class |
| Today | 1,310 legs (NBA 1,201, NHL 109, NCAAB 0); 446 NBA rows flagged `prot_missing` |

## Traps

- The tracker logs base series only. Every NBA YES prop row is flagged `prot_missing`; the `*PROT` twin's quote has to come from the builder.
- `tl.jsonl` has no bids, so `audit_est` equals the placed ask in the ticket replay.
- A clustered standard error of zero (identical gap on every date) gives a z-score capped at ±99, not a division error.
- "`cal_p` above the ask" needs a margin for NBA: 129 of 813 forward legs are above it, none by more than 0.6c.
- An inline Python block with braces and quotes in a heredoc is refused by this session's permission layer; put the code in a file.
