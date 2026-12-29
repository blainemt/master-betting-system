# CLA-742 scripts (failure-mode and post-mortem review of CLA-706, pass 2)

Report: `../cla-742_failure_mode_and_post_mortem_review_follow_through_on_report.md`. Research only: no database, no network, no order, quote or RFQ, no production edit, no daemon touched, no git command. Every graded leg has a ticker date token from 26DEC03 to 26DEC26, so the Dec 27+ holdout stays sealed. Dec 27–28 fill rows in `combos742.jsonl` are carried along by the extract and were never joined to outcomes.

python3 was refused in this worker session, so every number comes from inline jq (see `cla742_jq_stages.md`). **`cla742_add_ranker.py` is NOT EXECUTED.**

| File | What |
|---|---|
| `cla742_add_ranker.py` | Prototype G742 (stdlib): `p_hat`, `kappa_hat`, `eta`, `add_cost`, `rank_and_build`, `split_display` (floored), `protected_picks_audit`, `usable_miss_count`, `dabble_row`. Not executed. |
| `cla742_jq_stages.md` | The jq programs behind every table, stage by stage |
| `combos742.jsonl` | Slim `combo_fill`/`accept_fill` rows from `data/real_kalshi_combos.jsonl` (S-code, stake, contracts, ask joint, Protected Picks flag and count) |
| `tprice_t640.jsonl`, `tprice_d26.jsonl` | Ticket price tables: Dec 1–25 from `CLA-640_scripts/t640.jsonl`, Dec 26 from the fills |
| `settle742.jsonl` | Dec 21–26 settlement rows (revenue, n_missed at write time) |
| `tickets742.jsonl` | 273 tickets: legs, misses, Π ask, price |
| `ksplit742.jsonl` | 188 complete priced tickets with K = 1..4 split outcomes at e = 0.19 and 0.32 (floored part prices) |
| `halftrim742.jsonl` | 187 tickets: half-multiplier subsets under four leg orders |
| `receipts_d26_audit.jsonl` | 37 Dec 26 receipts: Protected Picks flag, quote count, chosen vs best quote |

Traps found (also in the report):
- `pl735b.jsonl` field `p` on invalid-book legs is (ask + bid)/2 with the bid near 0, a median 37c under the ask. Use p = ask − 1c when `v` is false.
- Settlement rows are written at the first miss: `n_missed` is a lower bound unless `graded_complete` is true.
- `protected_picks_count` in the ledger is the number of `*PROT` legs, not a one-miss insurance count.
- A ticket-anchored power-law price goes below the ask product on short parts. Floor all-in P/A at 1.05.
