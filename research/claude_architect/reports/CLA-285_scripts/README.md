# CLA-285 scripts: reverse-engineered top traders, implementation prototype

Written 2026-12-27. Research and shadow only. No database, no parquet, no network was opened; every input is a JSONL extract saved by an earlier brief.

**Python status: `tt_shadow.py` and `test_tt_shadow.py` were written against the jq programs below and have NEVER BEEN EXECUTED** (Python is refused in the parallel runner). Every number in the report came from the jq programs. The first job for anyone with Python:

1. `python3 test_tt_shadow.py` (unit tests, hand-computable values) and `python3 tt_shadow.py --selftest` (prints `selftest ok`).
2. Reproduce the protected YES "book agrees" row from `legs_book_nba.jsonl`: unique placed `prot_yes` legs, Dec 21-25 (`tl.jsonl` ends Dec 25), ask 0.90+, one-sided close book, not ambiguous, calibrated book at or above the ask -> **85 legs, 95.3% hit, mean ask 92.4c**.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_book_rows.jq` | - | Stage A. Input: `CLA-284_scripts/book_props_nba.jsonl` (raw Odds API prop rows, Dec 15-26 PT, kinds `open` and `close`). Output: `book_rows_nba.jsonl` |
| `book_rows_nba.jsonl` | 71,735 | One row per event x kind x stat family x player x rung N (N means stat >= N): `d` (PT date), `fam`, `n`, `kind`, name keys `k1`/`k2`, `pl`, `p2` (median proportional devig, two-way books), `pw2` (median power devig), `nb2`, `p1` (median one-sided implied / 1.07), `raw1`, `nb1`, `snap`, `tip` |
| `stage_b_join_legs.jq` | - | Stage B. Input (one `cat`): `book_rows_nba.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl` (tracked legs Dec 3-25 with quote time `lg`), `CLA-274_scripts/panel_trk26.jsonl` (Dec 26 tracked legs with tickers), `CLA-177_scripts/tl.jsonl` (placed ticket-legs with ticket time `ts`). Output: `legs_book_nba.jsonl` |
| `legs_book_nba.jsonl` | 21,366 | Kalshi NBA prop legs (points, rebounds, assists, threes) with `src` (`trk`, `d26`, `plc`), `cls` (`prot_yes`, `std_yes`, `no_ceiling`), ask, bid, mid `m`, result `y`, book our-side probabilities `po`/`pwo` (open, proportional/power) and `pc`/`pwc` (close), `two_o`/`two_c`, `amb` (name key shared by two players that date, dropped), `so`/`sc` book snapshot epochs, `qt` quote or ticket epoch, `o_asof`/`c_asof` |
| `stage_b26_join_placed26.jq` | - | Same join for `CLA-283_scripts/in_placed26.jsonl` (Dec 26 placed legs). Output: `legs_book_nba_p26.jsonl` |
| `legs_book_nba_p26.jsonl` | 288 | Dec 26 placed NBA prop legs joined to the book |
| `analysis_wf_calibrated_book.jq` | - | Walk-forward calibration of the one-sided book (fit on Dec 15-20 tracked legs, score Dec 21-26), edge buckets at 90c+, class split, placed-leg split. Input: `legs_book_nba.jsonl` with `jq -s` |
| `analysis_prot_split.jq` | - | Protected YES book-agree split by date, 93-96c band, stat family; placement lead time. Input: `legs_book_nba.jsonl` with `jq -s` |
| `analysis_dec26_forward.jq` | - | Dec 26 forward test with the frozen deltas. Input: `legs_book_nba_p26.jsonl` with `jq -s` |
| `tt_shadow.py` | - | Python port: devig, calibration, ticker/name join, shadow leg row `cla285.tt_leg.v1`, ticket lint `cla285.tt_ticket.v1`, Dabble 16 picker `cla285.tt_dabble16.v1`, scorecard `cla285.tt_scorecard.v1`. CLI `--legs in.jsonl --book book_rows.jsonl --out shadow.jsonl` (add `--raw-book` for CLA-284 rows, `--require-asof` to drop books newer than the quote), `--selftest`. Not executed |
| `test_tt_shadow.py` | - | unittest file. Not executed |

The `.jq` files hold one program each with no comments (a `#` line is refused by the runner, and `jq -f` is refused, so paste the body inline in single quotes). Programs contain no apostrophes.

## How to run (paths absolute; `R` = `/workspace/master-betting/research/claude_architect/reports`)

```
cat R/CLA-284_scripts/book_props_nba.jsonl | jq -c -n '<stage_a_book_rows.jq>' > R/CLA-285_scripts/book_rows_nba.jsonl
cat R/CLA-285_scripts/book_rows_nba.jsonl R/CLA-053_scripts/nba_panel_box.jsonl R/CLA-274_scripts/panel_trk26.jsonl R/CLA-177_scripts/tl.jsonl | jq -c -n '<stage_b_join_legs.jq>' > R/CLA-285_scripts/legs_book_nba.jsonl
cat R/CLA-285_scripts/book_rows_nba.jsonl R/CLA-283_scripts/in_placed26.jsonl | jq -c -n '<stage_b26_join_placed26.jq>' > R/CLA-285_scripts/legs_book_nba_p26.jsonl
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c '<analysis_wf_calibrated_book.jq>'
cat R/CLA-285_scripts/legs_book_nba.jsonl | jq -s -c '<analysis_prot_split.jq>'
cat R/CLA-285_scripts/legs_book_nba_p26.jsonl | jq -s -c '<analysis_dec26_forward.jq>'
```

Stage B runs in a few minutes (it holds the whole book index in memory).

## Check values

- `book_rows_nba.jsonl` 71,735 rows; open 10,043 rows (85 events, median 12.1 h before tip, almost all two-way main lines); close 61,692 rows (median 4.4 minutes before tip, mostly one-sided alt Overs).
- `legs_book_nba.jsonl` 21,366 rows; `legs_book_nba_p26.jsonl` 288 rows (251 joined to a close, 11 two-sided, 11 ambiguous).
- Tracked tight legs (`src` not `plc`, width 5c or less), Dec 15-26: 7,849 legs; 372 ambiguous; 7,208 with a close; 772 with a two-sided close; 461 with an open (409 as-of); only 5 with a close stamped before the Kalshi quote.
- Two-way close, power devig, 772 legs: Brier minus mid -0.00032 (SE 0.00106); proportional -0.00020 (SE 0.00085).
- Two-way open, power devig, 461 legs: +0.00263 (SE 0.00333).
- One-sided close, raw / 1.07, 6,436 legs: hit 85.4, book 82.3, Brier minus mid +0.00092 (SE 0.00023).
- Walk-forward deltas fitted on Dec 15-20 (2,594 rows): yes -0.2698, no -0.4890 (logit shift on raw implied Over).
- Dec 21-26 calibrated, 3,842 legs: Brier minus mid +0.00031 (SE 0.00040); raw +0.00077 (SE 0.00029). At ask 90c+ (1,334 legs): +0.00024 (SE 0.00042).
- Dec 21-26, 90c+, edge buckets (calibrated book minus ask): at least +3 pp 30 legs 93.3% vs 92.1c; 0 to +3 545 legs 92.5% vs 92.0c; -3 to 0 727 legs 93.1% vs 94.3c; at most -3 32 legs 90.6% vs 95.7c.
- Dec 21-26, 90c+, tracked NO ceilings with book at or above ask: 252 legs, 94.8% vs 91.7c ask, +3.8 pp vs mid (SE 1.4); placed NO ceilings same filter: 91 legs, 89.0% vs 92.0c.
- Placed protected YES, unique legs, Dec 21-26, ask 90c+: 215 legs, 87.0% vs 92.9c; book agrees 85 legs 95.3% vs 92.4c (+2.9, SE 0.8); book 3+ pp under 16 legs 68.8%. Same split by date: Dec 21 89.4 vs 77.5, Dec 22 100 vs 75, Dec 23 97.6 vs 78.9, Dec 25 95.8 vs 80.0 (all asks; see `analysis_prot_split.jq`). Inside 93-96c: 34 legs 91.2% vs 48 legs 77.1%. Placement median 3.07 h before tip, so the close book is about 3 hours later than the decision.
- Dec 26 forward (frozen deltas), placed protected YES at 90c+: 77 legs 68 hits (ask 93.9c); book agrees 25 of 27 (ask 93.7c); others 43 of 50 (ask 93.9c); book 3+ pp under 13 of 13 (ask 96.7c).

## Programs saved by the main thread after the port was written

| File | Input | Check values |
|---|---|---|
| `analysis_prot_split_exact.jq` | `cat legs_book_nba.jsonl legs_book_nba_p26.jsonl \| jq -s -c` | In-sample agree 85 legs, 81 hits, ask 92.4, +2.9 (date SE 0.8); other 130 legs, 106 hits, ask 93.2; Dec 26 agree 25/27, other 43/50; pooled agree 112 legs 106 hits, other 180 legs 149 hits; ask 96c+ 8/8 and 40/40 |
| `analysis_ncaab_tail_asof.jq` | `cat R/CLA-194_scripts/ncaab_bk_ref.json R/CLA-194_scripts/ncaab_bk.jsonl \| jq -c -n` | 6,837 total legs; tail 25+ from the **open** line, open book at or above ask: 202 legs, 122 games, 189 hits, ask 93.7, -0.1 (game SE 2.3); from the close line with the close book: 149 legs, 148 hits, ask 95.1, +4.2 (0.7) |

Desk-check of the port against the jq (main thread): `tt_prot_book_warn` was missing its 96c upper bound. It now requires `0.90 <= ask < 0.96` (constant `PROT_WARN_TOP`), matching the report, and a test for a 97c leg was added. No other divergence was found in devig, calibration, ticker parse, name keys or the ambiguity drop.

## Traps

- Name keys collide: Davion and Donovan Mitchell are both `dmitchell` on Dec 16. The first join version silently took the later row and produced 19 "90c+" legs with a 58% book. Stage B now drops any key shared by two players on a date (`amb`).
- The book close is about 4 minutes before tip and is later than every Kalshi quote and every ticket in this panel. All close-based results are upper bounds with look-ahead; the open is as-of but covers main lines only.
- At 90c+ the book posts one-sided alt Overs only. A raw `/1.07` margin under-predicts our side by about 3 pp; calibrate before comparing with an ask.
- `tl.jsonl` has rows with an empty `ts`; `fromdateiso8601` stops the stream unless guarded (the `ep` try/catch).
