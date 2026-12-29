# CLA-262 scripts: booster-leg counts prototype

Support files for `../cla-262_implementation_prototype_2_booster_leg_counts.md` (GB-145 section 2, booster-leg counts).

Shadow and research only: no network call, no database, no RFQ, no order. Everything was computed on 2026-12-27 with single-line inline `jq`. **The runner refused `python3` in this session** (`python3 -c` at the start and `python3 cla262_booster_counts.py --selftest` once at the end), so the Python port and its tests have not been executed. Every number below and in the report came from the jq stages. Paths that start with `CLA-` are under `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---:|---|
| `cla262_booster_counts.py` | — | Stdlib-only Python port of the five stages (`vet`, `count_rows`, `leg_rows`, `swap_candidates`, `swap_replay`, `ticket_budget`, `dabble16_budget`, `unit_z`); CLI `--selftest`, `--replay`, `--tickets`. Not executed here |
| `tests/test_cla262_booster_counts.py` | — | unittest: hand-checkable examples, parity with the jq stage-1 fixture output, golden values from the jq runs. Not executed here |
| `tests/fixture_quotes.jsonl` | 18 | Fixture quotes `{tk, sd, a, b, size, state}` |
| `tests/fixture_expected_vet.jsonl` | 18 | Stage-1 jq output on the fixture (executed) |
| `stage1_vet.jq` | 1 line | Stage 1 as run on the panel: defs + `vet` + the panel wrapper |
| `stage2_counts.jq` | 1 line | Stage 2: count rows per (slate, sport, state, class) |
| `stage2b_leg_rows.jq` | 1 line | Leg-level shadow rows with rung rank and swap depth |
| `stage3_swap_replay.jq` | 1 line | Switch-player replay, v2 (pooled substitute) |
| `stage4_ticket_budget.jq` | 1 line | Ticket count budget on `CLA-206_scripts/tl2.jsonl` |
| `stage5_dabble16.jq` | 1 line | Dabble 16-leg slip budget, v2 (guards unpriced slips) |
| `bt_leg_calibration.jq` | 1 line | Leg-level calibration and walk-forward class-shift backtest |
| `legs_panel.jsonl` | 34,514 | Stage-1 rows: tracker panel Dec 3–25 (`CLA-214_scripts/panel2.jsonl`, rows before Dec 26) plus the full Dec 26 graded universe (`CLA-214_scripts/d26.jsonl`); adds `d`, `y`, `pl`, `mk`, `th`, `cp`, `source`. 22 slates, 16,406 eligible |
| `shadow_counts_replay.jsonl` | 167 | Stage-2 rows on `legs_panel.jsonl` (`cla262_booster_counts_v1`) with graded unit misses |
| `swap_replay.jsonl` | 1,291 | Stage-3 rows: one per NO-ceiling ladder with a safest rung at mid 0.90+ and a second eligible rung |
| `res_swap.json` | 1 | Stage-3 summary (all, by sport, halves, Dec 26, by safety band, by stat) |
| `res_leg_calibration.json` | 1 | Output of `bt_leg_calibration.jq` |
| `shadow_ticket_budget_replay.jsonl` | 413 | Stage-4 rows (`cla262_ticket_budget_v1`) for real tickets with every leg priced |
| `shadow_dabble16_replay.jsonl` | 78 | Stage-5 rows (`cla262_dabble16_budget_v1`) for `CLA-111_scripts/wf_slips.jsonl` |
| `legs_d27.jsonl` | 1,295 | Stage-1 rows for today's slate: last pre-tip row per leg in `research/forward_tracker/log.jsonl` (logged 6:08–8:13 AM PT Dec 27), ungraded |
| `shadow_legs_20261227.jsonl` | 563 | Stage-2b rows for Dec 27 (`cla262_booster_leg_v1`), `outcome` null: the forward-test seed |
| `shadow_counts_20261227.jsonl` | 4 | Stage-2 rows for Dec 27 (`jq -s -c '<stage2_counts.jq>' legs_d27.jsonl`), ungraded |

## How each file was built

A saved `.jq` file cannot be run from disk in this runner (`jq -f` and module loading are refused), so each body was pasted inline between single quotes.

- `legs_panel.jsonl`: `cat CLA-214_scripts/panel2.jsonl CLA-214_scripts/d26.jsonl | jq -c '<stage1_vet.jq>'`. Rows with `src` are the Dec 26 universe; tracker rows dated Dec 26 are dropped so no side is counted twice.
- `tests/fixture_expected_vet.jsonl`: `jq -c '<stage1 defs>; vet' tests/fixture_quotes.jsonl` (the same defs with the wrapper replaced by a bare `vet`, so `size` and `state` are honoured).
- `legs_d27.jsonl`: `grep -h "26DEC27" research/forward_tracker/log.jsonl | jq -s -c '<stage1 defs>; map(select(.logged_at < .tip)) | group_by(.leg) | map(max_by(.logged_at)) | .[] | ({tk: .ticker, sd: .side, a: .ask, b: .bid, size: null, state: "pre"} | vet) + {d: "2026-12-27", y: null, pl: .player, mk: .market, th: .threshold, cp: .cal_p, t: .logged_at, tip: .tip, source: "tracker_d27"}'`.
- `shadow_counts_replay.jsonl`: `jq -s -c '<stage2_counts.jq>' legs_panel.jsonl`.
- `shadow_legs_20261227.jsonl`: `jq -s -c '<stage2b_leg_rows.jq>' legs_d27.jsonl`.
- `swap_replay.jsonl`: `jq -s -c '<stage3_swap_replay.jq>' legs_panel.jsonl`.
- `shadow_ticket_budget_replay.jsonl`: `jq -s -c '<stage4_ticket_budget.jq>' CLA-206_scripts/tl2.jsonl`.
- `shadow_dabble16_replay.jsonl`: `jq -c '<stage5_dabble16.jq>' CLA-111_scripts/wf_slips.jsonl` (no `-s`: one slip per line).
- `res_leg_calibration.json`: `jq -s -c '<bt_leg_calibration.jq>' legs_panel.jsonl`.

## Check values (jq outputs; the tests assert them)

| Quantity | Value |
|---|---|
| Stage 1, panel | 34,514 rows, 16,406 eligible, 22 slates; NBA 16,725 (6,570 eligible), NCAAB 14,626 (8,102), NHL 2,971 (1,690), NFL 192 (44); 38 rows where the ticker date differs from the tracker slate |
| Stage 1 reject reasons, panel | ask outside 80–98c 12,878; YES prop without `*PROT` 6,424; width over 4c 3,171; no two-sided quote 20 |
| Stage 2 | 167 rows. NBA NO ceilings: 18 slates, 6,570 eligible sides, 5,285 ladders, 1,555 units (1,525 graded), 98 unit misses against 100.265 expected, z −0.236, dispersion 0.698. NHL NO ceilings: 15 slates, 1,690 eligible, 1,626 units, 169 against 192.92, z −1.854, dispersion 1.545 |
| Stage 3 (pooled) | 1,291 ladders, 1,285 with a pool, 18 dates; safest rung hit 0.9339 at mid 0.9467; tighter rung hit 0.8125 at mid 0.8327; pooled substitute hit 0.9447 at mid 0.9463; substitute minus tighter +0.1323 (date-clustered SE 0.0103); 1 ladder with no substitute within 2c |
| Stage 4 | 413 tickets, 44 slates, 14,598 legs, 2,189 misses, 2,149.43 expected at ask − 1c (2,003.45 at ask), $744.67 staked; 7 clean, 43 with at most one miss; expected misses ≤ 1.68: 24 tickets, 7 clean, 19 at most one miss; above 3.0: 350 tickets, 0 clean, 13 at most one miss; 253 tickets carry `yes_prop_without_prot`; same-unit pairs 56 ladder, 1,487 same side, 99 range, 295 opposite side; clean Brier 0.015719 against 0.016298 for the product of asks. These equal the CLA-214 check values |
| Stage 5 | 78 slips, 24 blocked `unpriced_legs`, none off 16 legs; 54 graded on 28 dates with 298 misses against 314.68 expected; 14 slips at 13 or more hits |
| Leg calibration | 16,267 eligible graded sides, 22 slates: hit 0.8901, mid 0.8890, ask 0.8988; hit − mid +0.0011 (SE 0.0023); Brier at mid 0.0951; walk-forward class shift +0.0001 worse |
| Dec 27 seed | 1,295 sides, 563 eligible: NBA NO ceilings 486 sides, 405 ladders, 123 units on 12 games; NHL 77 sides, 75 units on 7 games |

## Traps

- **Alphabetical tie-break in the substitute.** The first stage-3 draft took the single other-player safest rung nearest in mid, ties broken by ticker. Mids sit on a half-cent grid, so ties are the rule and the tie-break picked `KXNBA3PT` legs almost every time; the substitute then appeared to hit 97.0%. Use the pooled substitute (mean over every other unit's safest rung within 0.0051 of mid): 94.5%.
- **Empty groups divide by zero.** A summary over a subset with no rows fails with "cannot be divided because the divisor is zero"; guard `n == 0` and a single date (`k > 1`) before a clustered error.
- **Dabble slips with unpriced legs.** 24 of 78 slips have a leg with `p` null; `min` and `add` then return null and `r4` fails. Stage 5 emits those slips with the `unpriced_legs` block and no pmf.
- **jq programs cannot be run from a file here.** `jq -f`, `jq -L … import` and `jq "$(cat file)"` are refused. Paste the body inline; keep apostrophes, `#`, and the substring `git` out of programs.
- **`max_by` and `min_by` ties.** jq `max_by` returns the last maximal element and `min_by` the first minimal one. The port uses `max_by_last` and `min_by_first`; a plain Python `max` would pick a different row on tied mids and change unit outcomes.
- **Rounding.** jq `round` is half away from zero; Python `round` is half to even. The port uses `jq_round`.

## Known defects in version 1 (report section 7.9)

Both are specified for v1.1 and were left unchanged so the jq, the port, the fixtures and the tests stay identical.

- **Moneyline and spread on one game are keyed as two units.** On NCAAB lines (best side per game, family and class; standardised residuals against the mid) they are correlated +0.344 (SE 0.131; 294 pairs; both missed 11 times against 1.7 expected). Total with spread is −0.006 (SE 0.022; 1,673 pairs; 6 against 6.3) and total with moneyline −0.024 (343 pairs). Fix: one `margin` family for `SPREAD`, `WINMARGIN`, `GAME` and their period variants.
- **`range` is applied to any two same-series legs on one game.** It is exact for player props and for a total NO with a total YES (0 of 613 pairs both missed), and not for two team totals or most spread combinations on different teams. Fix: require the same player, or the game-total family.

The program for the check: group NCAAB eligible graded rows by `[d, unit, cls]`, keep `max_by(.mid)`, add `z = (y − p) / sqrt(p(1 − p))`, group by `[d, game]`, and average `z_i × z_j` over pairs by family pair, with a date-clustered error.

## Where the port differs from the jq

- `ticket_budget` uses the mid when a leg carries a bid and sets `p_source` to `mid`; the jq stage always used ask − 1c because `tl2.jsonl` has no bids. Identical on the replay.
- `ticket_budget` returns `misses` and `unit_misses` as null for ungraded legs; the jq stage only ever saw graded tickets.
- `leg_rows` falls back to the ticker-derived `slate` when a row has no `d`.
- `swap_candidates` and `swap_summary` have no jq twin (the jq replay measured the rule; it did not rank candidates).
- Pair typing, kept identical to the jq: two game-line legs with the same series on one game but different teams are typed `range`. The exact both-hit identity is right for alt spreads (both teams cannot cover a positive margin) and wrong for two team totals on different teams, which can both miss.
