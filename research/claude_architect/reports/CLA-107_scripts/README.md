# CLA-107 scripts

Report: `../cla-107_kalshi_combo_maker_drop_off_knee_re_quote_timing_and_leg_cou.md`

Standard library only. Read JSON / JSONL files only (no database, no API, no orders).
Run as `python3 -I <script> <section>` from any directory (paths are absolute).

| Script | Sections | What it prints |
|---|---|---|
| `analyze.py` | `timing` | GB-145 quote latency per maker, requote-log quote ages, receipt quote age at fill |
| | `repeat` | Same combo market requested more than once: later best price same / better / worse by gap |
| | `dropoff` | Quote counts, competitive quotes, keep and winning maker by posted multiple, leg count, band, `*PROT` class |
| | `ladder` | Within-wave ladders and slope between neighbouring rungs |
| | `pairs` | KMS-14 nested pairs: elasticity by base price and added band |
| | `legs` | Leg calibration by class and band, walk-forward Brier / log loss; writes `leg_test_cells.json` |
| | `tickets` | Ticket-level walk-forward (wins, expected wins, Brier, miss ratios) |
| | `rungs` | Share of quotes reaching each $5 rung price, logistic reach fits, walk-forward check, price floor |
| `more.py` | `tod` | Residual vs the CLA-079 curve by hour, day, order within day, legs per game |
| | `sides` | NO vs YES hit-minus-ask by period; walk-forward side rule |
| | `mix` | Legs needed and ticket hit probability by class, band and kappa; reach at target posted |
| | `onemiss` | Zero-miss and one-miss counts by rung class; miss ratio by legs per game |
| | `late` | Field layout of the Dec 26 in-game PROT-wave receipts |
| `prot.py` | `receipts` | Dec 25–26 receipts; writes `dec25_26_receipts.json` |
| | `long` | Long-ticket (91+ legs) quote counts by session |
| | `protlegs` | `*PROT` YES legs vs standard YES / NO legs on the same dates, by series and date |
| `latency.py` | — | Quote latency percentiles and first-to-last spread |
| `late_games.py` | — | Legs, `*PROT` legs and legs per game on the Dec 26 in-game receipts |
| `knee_requote_proto.py` | `selftest` | Prototype: posted windows, reach model, knee state, leg-mix builder, re-quote decision |
| `probe1.py`, `probe2.py` | — | File-layout probes |

Traps:
- `obs.jsonl` rows with `nq = None` and a one-element `quotes` list hold the accepted quote only.
- The two-quote tickets with 100+ legs are one 1 AM session (Nov 29), not a leg-count effect.
- `D26LIVE_PROT_*` receipts have no posted multiple, price or maker; rebuild posted from the leg asks.
- Tickets tagged `D26LIVE_PROT_*` / `D26LATE_PROT_*` are 52–60% `*PROT` legs, not all-`*PROT`.
- `more.py mix` prints cost $5.0000 from the rounded per-contract cost; actual outlay is $4.97 / $4.95 / $4.81 / $4.81.
- A case-insensitive search for `SHARD` in receipts matches `shard_transfer`, not the 1-miss collection.
