# CLA-284 scripts — sportsbook-prop sharp-recipe prototype

Research only. No database, network, production code, bet, RFQ or git action. Every number in the CLA-284 report comes from the jq programs in `stages/`, run inline (single-line, pasted) in the parallel runner on 2026-12-27, 13:25–14:00 PT. **No Python ran in this runner**: `python3 -m unittest …` was refused ("requires approval"). The Python files are written against the jq reference and desk-checked field by field; they have not been executed.

## Files

| File | Lines | Ran? | Content |
|---|---:|---|---|
| `build_book_props.py` | 92 | Yes, by an earlier serial-runner attempt (10:06 PT, which had Python and pandas) | Odds API event-odds parquet → `book_props_<sport>.jsonl` (one row per event, open/close snapshot, market family, player, rung N = "stat ≥ N", per-book American over/under) |
| `probe_parquet.py` | 35 | Yes, same earlier attempt | Parquet layout probe |
| `book_props_nba.jsonl` | 71,735 | output | NBA prop rows, tips 2026-12-16 01:11Z to 2026-12-27 03:40Z, 85 events; close 61,692 rows, open 10,043 |
| `book_props_nhl.jsonl` | 15,280 | output | NHL prop rows, 76 events; close 14,011, open 1,269 |
| `stages/stageA_book_fair.jq` | 1 | jq, yes | Devig one row: two-way proportional; one-sided `sigmoid(logit(p) − logit(1.07/2))`; median across books; `nb`, `n2`, `p2` (two-way-only median), `pbol`/`pdk`/`pfd`; `pd` = UTC date of tip − 8 h; `ks` player codes. Run once per sport: the text shown starts `{sp: "nba"} + .`; the NHL run used `{sp: "nhl"} + .`, the rest is identical. A row that already carries `sp` keeps it, which is how the mixed-sport fixture was run with the NBA text. |
| `stages/bk_fair_nba.jsonl`, `bk_fair_nhl.jsonl` | 71,735 / 15,280 | output | Stage A output |
| `stages/stageB_join.jq` | 1 | jq, yes | Input: `cat bk_fair_nba.jsonl bk_fair_nhl.jsonl ../../CLA-185_scripts/featx.jsonl \| jq -n -c '<program>'`. Key `sport|pd|code|fam|n|kind`; a key reached by two different player names is `amb`; our side = p (YES) or 1 − p (NO) |
| `stages/joined.jsonl` | 17,742 | output | Every NBA/NHL tracked leg with `bo` (open book) and `bc` (close book) blocks |
| `stages/t1_brier.jq` … `t5_reliability.jq` + `.json` | 1 each | jq, yes | Brier vs mid; gap buckets; book-disagrees-at-90; walk-forward logit blend; reliability tables. Input `stages/joined.jsonl` with `jq -s -c` |
| `stages/t6_floor_buyzone.jq`, `t7_floor_flag_wf.jq` + `.json` | 1 each | jq, yes (main thread) | Written by the main thread after the fork started; see the report |
| `stages/ref_leg_row.jq` | 1 | jq, yes | jq re-implementation of `sharp_recipes.leg_row`, used to compute `fixtures/fx_legs_expected.jsonl`. Input `fixtures/fx_legs.jsonl` |
| `stages/ref_audit.jq` | 1 | jq, yes | jq `leg_row` + `ticket_audit` + `slip_audit`. Input `cat fixtures/fx_tickets.jsonl fixtures/fx_slips.jsonl` |
| `sharp_recipes.py` | 716 | **not run** | Shadow sidecar: `leg_row`, `ticket_audit`, `slip_audit`, `book_row_fair` (stage A), `build_book_index` + `join_book` (stage B), `book_as_of`, `kalshi_info_ts`, `joined_to_leg_input`, `fit_logit_blend` (T4), scoring helpers, CLI (`legs|ticket|slip|book_fair`) |
| `test_sharp_recipes.py` | 188 | **not run** (refused) | unittest: parity with every jq fixture plus hand cases |
| `ledger_entry_cla284.json` | 1 object | n/a | Proposed multiple-testing ledger entry (9 versions, about 45 cells). Not appended to `research/freebuff_runs/experiment_log.jsonl` by this research worker |
| `fixtures/fx_book_rows.jsonl` → `fx_book_fair_expected.jsonl` | 12 / 12 | expected by jq stage A | Real rows: one-book two-way, 10-book mixed, 4-book all one-sided, 8-book mixed, Michael Porter Jr., Trey Murphy III (open), Gary Payton II (one-sided single), 6-book one-sided threes; NHL Lafrenière, Stützle, Lekkerimäki (accented), Killorn (6-book two-way sog) |
| `fixtures/fx_kalshi_codes.jsonl` | 20 | expected by jq stage B `kc` | Includes PHIASIMONS in PHIATL (the prefix-order trap), NHL two-letter teams (LA, NJ, TB) |
| `fixtures/fx_join_legs.jsonl`, `fx_join_fair.jsonl` → `fx_join_expected.jsonl` | 24 / 26 / 24 | expected by jq stage B | The featx rows behind the real fixture legs plus every fair row sharing a key, including the Amen/Ausar Thompson and Brandon/Baba Miller code collisions (2 `amb` legs). Check: all 24 output rows are byte-identical (`tojson`) to the same legs in `stages/joined.jsonl` |
| `fixtures/fx_legs.jsonl` → `fx_legs_expected.jsonl` | 35 / 35 | expected by `ref_leg_row.jq` | 26 real tight joined legs (L0–L25: NBA floors at 90%+, floors with book − ask > 3, ceilings at 90%+ with book < 90, ceilings with book − ask < −3, NHL ceilings and floors, 2 ambiguous, 3 without a book, 2 mapped to the open book, 3 whose close predates the logger run, 2 at 50–70c) plus 9 synthetic edge cases (S1–S9: sub-30c, `*PROT` YES under 96c, thin fresh book, soccer, missing ask, `cbb` alias, Dabble model edge, zero bid, capped rung + CLV) |
| `fixtures/fx_tickets.jsonl`, `fx_slips.jsonl` → `fx_audits_expected.jsonl` | 6 / 3 / 9 | expected by `ref_audit.jq` | Tickets: Protected Picks off, YES prop without `*PROT`, NCAAB leg, soccer leg, clean 4 legs at a $0.55 price, sub-30c leg. Slips: 15 legs, 16 legs, 15 + tennis |

Fixture leg mapping (real legs): `leg_id = l`, `sport = s`, `market = "player_" + fam`, `side = sd`, `ask = a`, `bid = b`, `is_prot` = ticker series contains `PROT`, `first_ask = fa`, `first_bid = round2(2·fmid − fa)`, `min_ask_since_first` = featx `amin`, `quote_ts = tip − look·3600` (last Kalshi logger run), `book_fair = bc.p` (or `bo.p` for the two open-mapped legs), `book_ts = snap`, `book_n_books = nb`, `entry_price = fa`, `close_mid = mid`. `sharp_recipes.joined_to_leg_input` implements this mapping and a test checks it against all 26 real fixture legs.

## Check values

- `book_props_nba.jsonl` 71,735 rows; `book_props_nhl.jsonl` 15,280. Stage A keeps every row (each has at least one over price).
- Median two-way overround on NBA props: 6.8% (65,659 two-way book quotes; quartiles 6.5% and 7.1%), which supports the 7% one-sided margin.
- `joined.jsonl`: 17,742 NBA/NHL legs; 9,472 in the Dec 15–26 window; 8,596 with a close book; 654 with an open book; 340 ambiguous; 0 with a null code.
- Tight scored panel (`w ≤ 0.0501`, not ambiguous, close present, graded): **7,926 legs on 8 dates** (NBA ceilings 5,065, NBA floors 2,715, NHL ceilings 143, NHL floors 3).
- `kalshi_player_code` with the earlier prefix order (4, 3, 2) differs from the stage-B order (3, 2, 4) on **456 of 17,742 legs** (e.g. `PHIASIMONS` in `PHIATL` → `SIMONS`). The Python now uses (3, 2, 4).

## Traps

- **The close is look-ahead.** The "close" snapshot sits 5.6 minutes *after* the tracker's tip for the median leg and about 51 minutes after the last Kalshi logger run (deciles −58 to −22 minutes). Only **5 of 7,926** scored legs have a book snapshot at or before the Kalshi information time. Every close-based result is an upper bound. `leg_row` marks these rows `BOOK_AFTER_QUOTE` and `book_scorable = false`; use `book_as_of(leg, block, kalshi_info_ts(tip, look))`.
- The open snapshot is about 12 h (NBA) or 24 h (NHL) before tip and mostly main lines only: 654 legs, almost none at 90%+.
- Kalshi and the books spell some names differently (`LAALAFERRIERE` vs "Alexis Lafrenière" → `ALAFRENIERE`), so those legs stay unjoined. Code collisions (ATHOMPSON, BMILLER) are marked `amb` and excluded from scoring.
- Rounding: Python's `round()` is round-half-even on the binary value; jq `round` is C round (half away from zero). `sharp_recipes._r` reproduces jq exactly (`_r(0.125, 2) = 0.13`, built-in gives 0.12). All rounded output fields use `_r`.
- Name folding: the jq `fold` maps a fixed accent list; Python uses a small pre-map (ø, ł, đ, ı) then NFKD. They agree on every name in the fixtures and on every accented name in the two prop files (Lafrenière, Lekkerimäki, Stützle). Known divergence: letters NFKD decomposes but the jq list omits (ő, ř, ě, ș, ț, ů, ą, ę, ķ, ļ …) become plain letters in Python and are dropped in jq. Python's code is the more complete one; a production port should extend the jq list or switch to the Python version and re-key.
- Python splits names on single spaces after removing non-letters, like jq (tabs are dropped, not split).
- jq: `def f($x)` evaluates its argument against the caller's input; the first T1/T4 attempts failed for that reason (`bri($f)`, `fit` needing `$R` as a parameter).
- jq `null < x` is true; every comparison in `ref_leg_row.jq` guards nulls first.

## How to run (when Python is available)

```
python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-284_scripts/test_sharp_recipes.py
python3 /workspace/master-betting/research/claude_architect/reports/CLA-284_scripts/sharp_recipes.py legs --inp fixtures/fx_legs.jsonl
python3 /workspace/master-betting/research/claude_architect/reports/CLA-284_scripts/sharp_recipes.py book_fair --sport nhl --inp book_props_nhl.jsonl
```
