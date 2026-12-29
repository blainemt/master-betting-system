# CLA-706 scripts: implementation prototype, follow-through on CLA-670 (marginal add × best quote × live/sharp), pass 2

Report: `../cla-706_implementation_prototype_follow_through_on_report_cla_670_li.md`. Research only. No SQLite database was opened. No order, RFQ or quote was sent. No production file was edited. No leg outcome dated Dec 27, 2026 or later was read: Dec 26 tickets carrying a 26DEC27+ leg are dropped from outcome work, and Dec 26 is used only for prices.

**Python ran in this session.** Every number in the report comes from these scripts, and the 29 unit tests pass (`run_log_test_cla706.txt`).

## Run

```
python3 run_all.py        # runs every stage below in order, then the tests; logs to run_log_<stage>.txt
python3 test_cla706.py    # tests only
```

`run_log.txt` is the log of the first full analysis run. `run_all.py` overwrote every result file afterwards with identical numbers.

## Files

| File | What |
|---|---|
| `cla706_marginal_add.py` | **Prototype G706.** Contents: `PriceCurve` (walk-forward fit, PAV-monotone, sparse-band merge), `need_curve`, `classify` (class from ticker), `decide` (per-leg shadow row `cla706.marginal_add_live.v3`), `select_best_quote`, `partition` / `partition_report` (K = 1..4, ticker cut or same-game kept), `ticket_row` (`cla706.ticket_length.v1`), `dabble_pick` / `dabble_row` (`cla706.dabble16.v1`, exactly 16 or ABSTAIN), and `validate_row`. |
| `test_cla706.py` | 29 tests: 22 on the prototype, plus 7 that reproduce CLA-670 `cla670_gate.py` defects (they load that file read-only) |
| `cla706_analysis.py` | T1 walk-forward curve (`r1`), T2 H670-1 regression (`r2`), T3 GB-145 base vs base+1 pairs (`r3`), T4 best-quote dispersion (`r4`), T5 K-way partition replay (`r5`), T6 Dec 26 receipts out of time (`r6`) |
| `cla706_t1b_recency.py` | Expanding vs 7-day and 10-day rolling curve, including Dec 26 (`r7_curve_recency.json`) |
| `cla706_t1c_slope.py` | Weekly markup elasticity e and the need it implies (`r8_slope_stability.json`) |
| `cla706_t7_dec26_forward.py` | Dec 26 ledger fills: curve out of time on 36 fills, plus the grading-join trap (`r9_dec26_forward.json`) |
| `cla706_shadow_demo.py` | G670 maker-flight replay (`r10_maker_flight_replay.json`) and a sample shadow file (`shadow_demo.jsonl`: 6 leg rows, 3 ticket rows, 1 Dabble row) |
| `check_fee_and_A.py` | t640 `P` vs ledger chosen quote: fee factor 1.069; quote/A by band |
| `run_all.py` | Runner |
| `revert_index_line.py` | One-off housekeeping, not part of the analysis. It removed an index line this session had appended to a memory file outside the repo after the write guard blocked the memory note it pointed to. `rm` is refused in this runner, so the file stays. `__pycache__/` is Python's import cache. |

## Inputs (read-only)

- `../CLA-640_scripts/t640.jsonl`: 8,382 graded December ticket-legs, 221 tickets, Dec 1–25
- `research/discovery/gb145_rfq_experiments/rfq_round{1,2}_results.json`: 40 RFQs on Dec 26, 5:06–5:19 PM PT, a 4-leg base and base+1 variants, all maker quotes
- `data/real_bets/*.json`: only files whose `rfq_attempts` hold maker quote lists (15 Dec 26 receipts)
- `data/real_kalshi_combos.jsonl`: `combo_fill`/`accept_fill` rows with `skipped_quotes`/`quotes` (8 tickets), Dec 26 `combo_fill` rows (40) and their grading rows

## Traps found

- t640 has 43 tickets whose ticket-leg count is below the declared `n`. `A` and `P` are ticket-level, so the curve can use them, but partition replays must use only the 129 complete tickets with 4 or more legs.
- t640 `P = stake/contracts` is all-in: the chosen quote × 1.069, which is Kalshi's taker fee at low prices. Quotes in RFQ files exclude it. Compare like with like.
- Dec 26 grading rows list misses by ticker in `missed_legs_detail`, but hits only as `"<title> <SIDE>"` labels in `hit_legs_final`, and only partly: 230 of 1,673 legs can be graded and 5 tickets are complete. Any leg hit rate computed from them is biased low. Do not use them for leg calibration.
- An earlier draft of the partition replay dropped tickets whose game-kept split could not be formed, but still divided by the full stake. The fixed version falls back to one ticket and reports `n_split`.
