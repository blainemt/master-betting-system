# CLA-306 scripts and reproduction

Follow-through on CLA-261 ("what can go into a Kalshi combo right now"). Report: `../cla-306_implementation_prototype_follow_through_on_report_cla_261_im.md`.

Everything here was produced on 2026-12-27 between 14:33 and 15:00 PT with single-line `jq` programs pasted inline. The runner refuses `python3` and `jq -f`. **`combo_eligibility_v2.py` and `test_combo_eligibility_v2.py` have not been executed.** No database was opened. No result for a game dated Dec 27, 2026 or later was read: every Dec 27 and Dec 28 row in this folder holds pre-game quotes only (`outcome: null`).

Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-306_scripts`, `V1` for `research/claude_architect/reports/CLA-261_scripts`; type both in full where shell variables are refused. `<file.jq>` means the body of that file pasted between single quotes (no program contains an apostrophe).

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_b_leg_lint_v2.jq` | | registry + legs to leg shadow rows (`cla306.combo_elig.leg.v2`); `tmeta` rows pass through |
| `stage_c_ticket_lint_v2.jq` | | ticket headers + leg rows (+ outcome rows) to ticket rows (`cla306.combo_elig.ticket.v2`) |
| `stage_d_picklists.jq` | | leg rows (+ one config row) to rung ranks, exposure-cap rows (`cla306.combo_elig.cap.v1`) and two pick lists per slate (`cla306.combo_elig.picklist.v1`) |
| `adapter_pool_in.jq` | | pool extract + tracker twin quotes to lint input |
| `score_asof_tier.jq`, `score_anchor_sets.jq`, `score_rounding_flips.jq`, `summarize_picks.jq`, `summarize_capexp.jq`, `summarize_tickets.jq` | | scoring and summary programs |
| `asof_in.jsonl` | 18,607 | lint input: one quote per tracked leg 30 minutes before the slate's first tip, Dec 3–27 (Dec 27 ungraded) |
| `replay_asof_v2.jsonl` | 18,607 | stage B v2 on the above |
| `twq_dec27.jsonl` | | standard YES tracker quotes for `26DEC27` tickers with epoch time (twin lookup) |
| `pool_in_20261227.jsonl` | 733 | lint input: last pre-game pool quote per leg, protected rows carrying the twin quote in force at that time |
| `shadow_pool_legs_20261227.jsonl` | 733 | stage B v2 on the above (669 rows dated Dec 27, 64 dated Dec 28); ungraded |
| `shadow_legs_20261227_v2.jsonl` | 1,295 | stage B v2 on CLA-261's Dec 27 tracker candidates (parity run); ungraded |
| `shadow_ticket_legs_v2.jsonl` | 4,030 | stage B v2 on CLA-261's `tickets_in.jsonl` (85 headers, 3,945 legs) |
| `shadow_tickets_v2.jsonl` | 85 | stage C v2 output |
| `cfg_default.json`, `cfg_p95.json`, `cfg_capexp.json` | 1 each | stage D configs: defaults; probability cap 0.95; the 130 default picks marked as capped |
| `picks_asof_p100.jsonl`, `picks_asof_p95.jsonl`, `picks_asof_capexp.jsonl` | | stage D on `replay_asof_v2.jsonl` under each config |
| `shadow_picks_pool_20261227.jsonl` | 4 | stage D (defaults) on the pool shadow rows; ungraded |
| `res_asof_tier.json`, `res_anchor_sets.json` | | scoring outputs |
| `combo_eligibility_v2.py`, `test_combo_eligibility_v2.py` | | Python port of stages A, B v2, C v2, D and 43 tests. Not executed |
| `tests/` | | fixtures and jq-produced expected rows (below) |
| `tests/fixture_examples.jsonl`, `tests/expected_examples.jsonl` | 20 each | the stage B legs used by the direct examples in the test file, and the stage B v2 jq output for them. The two stage D direct examples (YES-side rung ranks with a capped middle rung, pick order on ties) have no jq run behind them |

## Commands

```
# lint inputs
jq -c '{ticker: .tk, side: .sd, ask: .a, bid: .b, tip, logged_at: .t, y, d, tb, player: .pl}' research/claude_architect/reports/CLA-298_scripts/asof_legs_l30.jsonl > S/asof_in.jsonl
grep -h "26DEC27" research/claude_architect/reports/CLA-298_scripts/ft_slim.jsonl | jq -c 'select(.sd == "yes") | {twq: true, tk, a, b, e: ((.t[0:19] + "Z" | fromdateiso8601) + 28800)}' > S/twq_dec27.jsonl
cat S/twq_dec27.jsonl research/claude_architect/reports/CLA-295_scripts/in_pool_dec27.jsonl | jq -c -n '<adapter_pool_in.jq>' > S/pool_in_20261227.jsonl

# B. leg lint v2 (registry rows must come first in the stream)
cat V1/registry_20261226.jsonl S/asof_in.jsonl | jq -c -n '<stage_b_leg_lint_v2.jq>' > S/replay_asof_v2.jsonl
cat V1/registry_20261226.jsonl S/pool_in_20261227.jsonl | jq -c -n '<stage_b_leg_lint_v2.jq>' > S/shadow_pool_legs_20261227.jsonl
cat V1/registry_20261226.jsonl V1/cand_20261227.jsonl | jq -c -n '<stage_b_leg_lint_v2.jq>' > S/shadow_legs_20261227_v2.jsonl
cat V1/registry_20261226.jsonl V1/tickets_in.jsonl | jq -c -n '<stage_b_leg_lint_v2.jq>' > S/shadow_ticket_legs_v2.jsonl

# C. ticket lint v2 (outcome rows: any rows without `ticket` that carry `outcome`)
cat S/shadow_ticket_legs_v2.jsonl V1/replay_placed.jsonl | jq -c -n '<stage_c_ticket_lint_v2.jq>' > S/shadow_tickets_v2.jsonl

# D. pick lists and exposure caps (config row first; slurp)
echo '{"cfg":true,"kalshi_n":8,"kalshi_max_per_game":1,"dabble_max_per_game":2,"p_max":1.0,"capped":[]}' > S/cfg_default.json
echo '{"cfg":true,"kalshi_n":8,"kalshi_max_per_game":1,"dabble_max_per_game":2,"p_max":0.95,"capped":[]}' > S/cfg_p95.json
cat S/cfg_default.json S/replay_asof_v2.jsonl | jq -s -c '<stage_d_picklists.jq>' > S/picks_asof_p100.jsonl
cat S/cfg_p95.json S/replay_asof_v2.jsonl | jq -s -c '<stage_d_picklists.jq>' > S/picks_asof_p95.jsonl
jq -s -c '{cfg: true, kalshi_n: 8, kalshi_max_per_game: 1, dabble_max_per_game: 2, p_max: 1.0, capped: [.[] | select(.list == "kalshi_secure" and .slate <= "2026-12-26") | .legs[] | (.ticker + "|" + .side)]}' S/picks_asof_p100.jsonl > S/cfg_capexp.json
cat S/cfg_capexp.json S/replay_asof_v2.jsonl | jq -s -c '<stage_d_picklists.jq>' > S/picks_asof_capexp.jsonl
cat S/cfg_default.json S/shadow_pool_legs_20261227.jsonl | jq -s -c '<stage_d_picklists.jq>' > S/shadow_picks_pool_20261227.jsonl

# scoring (every scoring program filters to slates through 2026-12-26)
jq -s -c '<score_asof_tier.jq>' S/replay_asof_v2.jsonl > S/res_asof_tier.json
jq -s -c '<score_anchor_sets.jq>' research/claude_architect/reports/CLA-103_scripts/panel_trk.jsonl > S/res_anchor_sets.json
cat S/replay_asof_v2.jsonl S/shadow_pool_legs_20261227.jsonl | jq -s -c '<score_rounding_flips.jq>'
jq -s -c '<summarize_picks.jq>' S/picks_asof_p100.jsonl        # and picks_asof_p95.jsonl
jq -s -c '<summarize_capexp.jq>' S/picks_asof_capexp.jsonl
jq -s -c '<summarize_tickets.jq>' S/shadow_tickets_v2.jsonl
```

`st(f)` in `score_asof_tier.jq` gives n, games, hit rate, mean prediction, mean ask, gap (hit minus prediction), a standard error clustered by game, and Brier scores for the prediction and for the ask.

Stage D config row: `{"cfg": true, "capped": ["<ticker>|<side in lower case>", ...], "kalshi_n": 8, "kalshi_max_per_game": 1, "dabble_max_per_game": 2, "p_max": 1}`. Every key is optional.

## Fixtures (`tests/`)

Expected files are the output of the saved stage pasted inline on the fixture input.

| Input | Rows | Expected | Covers |
|---|---:|---|---|
| `fixture_legs_v2.jsonl` | 49 | `expected_legs_v2.jsonl` | the 32 CLA-261 legs; row 33 a real wide book (ask 0.94, bid 0.86: anchored at ask minus 3c, never secure); row 34 a real empty book; row 35 a synthetic sub-cent quote; rows 36–49 game-event classes, twin age 30 / 200 / 180, five route cases, tickers with and without a numeric last part, a decimal threshold |
| `fixture_picks_legs.jsonl` | 36 | `fixture_picks_in.jsonl` (stage B v2 rows) | hand-made slates `2027-01-05` (31 legs, 11 games) and `2027-01-06` (5 legs, 3 games); tickers, quotes and `y` values are invented |
| `fixture_picks_in.jsonl` + `cfg_nocap.json` | | `expected_picks_nocap.jsonl` (4 rows) | 8-leg secure list, 16-leg Dabble list, short slate returns `DABBLE_NOT_16` with no legs |
| same + `cfg_cap.json` | | `expected_picks_cap.jsonl` (9 rows) | one capped rung: `rung_at_exposure_cap`, `same_rung_as_capped` (protected-series row at the same threshold), two `tighter_rung_than_capped`, one row with only `subject_capped`; the list moves to a different player |
| same + `cfg_p95.json` | | `expected_picks_p95.jsonl` (4 rows) | probability cap; first slate cannot fill 16 under the cap |
| `fixture_ticket_v2.jsonl` (CLA-261 `T_CLEAN`, `T_BAD` plus `T_FRESH`, `T_LONG`) | 33 | `expected_ticket_legs_v2.jsonl`, then with `fixture_outcomes.jsonl` (6 invented outcomes, copied from CLA-261) `expected_tickets_v2.jsonl` (4 rows) | `registry_stale` on and off, `exp_miss_ge_2`, `class_unvalidated_leg`, return per dollar with and without a fill multiple |

The 0.90 line. Probed in jq: (0.91, 0.89), (0.92, 0.88), (0.905, 0.895), (0.915, 0.885), (0.925, 0.875), (0.935, 0.865), (0.90, 0.90), 0.93 − 0.03 and 0.91 − 0.01 all evaluate to exactly 0.9 in doubles. No double-precision edge was found among the probed pairs. A raw mid below 0.90 that rounds to 0.9000 occurs at one-cent ticks only for books 8c or wider (0.94/0.86 to 0.98/0.82), and those are anchored at ask minus 3c, not at the mid. Row 35 (ask 0.90004, bid 0.89994, raw mid 0.89999) is the one fixture where the rounded comparison and the CLA-261 raw comparison disagree; sub-cent quotes do not occur in the real rows. The plain boundary case (mid exactly 0.90, secure) is row 3.

## Python port and tests (not executed)

```
python3 -m unittest test_combo_eligibility_v2 -v     # from this folder; 43 tests
python3 combo_eligibility_v2.py lint ../CLA-261_scripts/registry_20261226.jsonl asof_in.jsonl
python3 combo_eligibility_v2.py tickets shadow_ticket_legs_v2.jsonl ../CLA-261_scripts/replay_placed.jsonl
python3 combo_eligibility_v2.py picks replay_asof_v2.jsonl cfg_default.json
```

| Group | Tests | What they assert |
|---|---:|---|
| `TestFixtureParity` | 8 | the port reproduces every expected file above and the 167-row registry, row for row, including key order |
| `TestExamples` | 26 | rounding helpers; the 0.90 line (one-cent pairs, the sub-cent row, wide and empty books); game-event classes; twin age rule; protected 96c rule; route fields; thresholds and ladder keys; cost fields; CLA-261 rules that must not move; the model probability never moves `p_leg`; rung ranks on both sides; cap states; the pick moving to a different player; Dabble exactly 16 or empty; one leg per game; probability cap; tie order; ticket warnings, cost and return fields |
| `TestDataParity` | 9 | the port reproduces the four linted files (1,295, 18,607, 733 and 4,030 rows), the 85 ticket rows and the four pick-list files; each skips if a file is missing |

Three examples have no jq run behind them and were derived by reading the programs: the YES-side rung ranks with a capped middle rung, the tie-order case, and the NO-ceiling leg that carries a `route_ask`. The tests compare parsed JSON, so `1` and `1.0` are equal; the CLI text is JSON-equal to the jq output, not byte-equal.

## Check values

| Check | Value |
|---|---|
| v1 parity, Dec 27 tracker candidates | 1,295 rows; 0 differing rows on all 42 shared fields; same row order; 11 new fields |
| v1 parity, 32 CLA-261 fixture legs | one row differs (`KXNFLOT-26DEC27DALNYG` NO): `struct_status` PASS to WARN, `warn_reasons` gains `class_unvalidated_for_tier`, `secure90` true to false |
| Rounded comparison on real rows | rounding flips 0 of 19,340 (18,607 as-of rows + 733 pool rows; anchor source respected); 331 rows sit exactly at 0.90 (own mid 313, ask minus 3c 15, twin mid 3) and agree both ways |
| `flips_up` in `res_asof_tier.json` | 99. This is NOT a rounding count: all 99 are wide or empty books anchored at ask minus 3c. `score_rounding_flips.jq` is the correct count |
| As-of replay, graded through Dec 26 | 16,945 legs, 19 dates; actions `use` 11,582, `route_to_prot_twin` 5,194, `drop` 125, `switch_leg` 44 |
| As-of replay, ask 0.90+ | n 5,123, 222 games; hit 0.9170; `p_leg` 0.9233; ask 0.9338; Brier `p_leg` 0.0759, ask 0.0765 |
| `secure90` | 3,146 legs, 221 games; hit 0.9387; `p_leg` 0.9318; gap +0.0068 (SE 0.0047); Brier 0.0576 (ask 0.0575) |
| `secure90` by fold (n, hit) | 719, 0.9263; 1,075, 0.9340; 1,107, 0.9494; Dec 26: 245, 0.9469 |
| `secure90` by sport | NBA 2,611 at 0.9406 (`p_leg` 0.9338); NHL 535 at 0.9290 (0.9220) |
| `secure90` by `p_leg` band | 0.90–0.93: 1,525 at 0.9292 (0.9132; gap +0.0160, SE 0.0063); 0.93–0.96: 1,129 at 0.9415 (0.9417); 0.96+: 492 at 0.9614 (0.9668) |
| Usable, not secure | 685 at 0.8905 (`p_leg` 0.8949): wide book 82 at 0.8537 (0.9226); tight 603 at 0.8955 (0.8912) |
| Routed standard YES, ask 0.90+ | 1,208 at 0.9114 (0.9166); mid 0.90+ and tight: 911 at 0.9199 (0.9244) |
| Booster band | 7,779 at 0.8834 (`p_leg` 0.8801) |
| Anchor sets (`panel_trk.jsonl`), NCAAB | priced 90c+: n 5,420, Brier mid 0.0580, model 0.0623, smaller of the two 0.0620. Model 90%+: n 4,638, Brier mid 0.0721, model 0.0774, smaller 0.0724; of those, mid below 0.90: 1,128 hit 0.8209. Mid 0.90+ with model below 0.90: 1,311 hit 0.9329 |
| Pool shadow rows | 733, no BLOCK; `wide_quote` 87, `ask_99_plus_maker_risk` 19; `secure90` 191; protected YES 535 (NBA 364, NFL 171): anchor twin mid 193, own mid 283, ask minus 3c 59; secure 48 (NBA 45, NFL 3) |
| Pool twin quotes | found for 287 of 535 protected legs; median age 97 minutes, maximum 464; 70 older than 180 minutes, 24 wider than 5c |
| Pick lists, defaults, through Dec 26 | secure list: 19 slates, 12 full; 128 graded legs, 122 hits, mean `p_leg` 0.9650; 17 fully graded lists, 12 clean (13.39 expected). Dabble 16: 13 slates; 203 graded legs, 194 hits, mean 0.9636; 8 fully graded slips, 1 clean (4.23 expected), 7 with at most one miss |
| Pick lists, `p_max` 0.95 | secure list: 127 legs, 121 hits, mean 0.9459; 16 fully graded, 11 clean (11.00 expected). Dabble 16: 204 legs, 195 hits, mean 0.9456; 9 fully graded, 5 clean (3.60 expected), 8 with at most one miss |
| Cap experiment | 130 capped rungs, all rank 1 (128 graded, 122 hits, mean 0.9650). Next-tighter rung: 116 (114 graded, 100 hits, mean 0.8507), 22 of them secure (21 hits). Switch-player list: 129 legs (126 graded, 121 hits, mean 0.9584). Cap rows: 134 tighter rungs, 738 with only `subject_capped` |
| Tickets | 85; BLOCK 77, WARN 8; `exp_miss_ge_2` 83, `same_game_legs` 83, `same_player_pairs` 60, `ask_99_plus_leg` 8, `wide_quote_leg` 6, `in_play_leg` 1; no ticket has a slate label of Dec 27 or later, so `registry_stale` fires on none |
| Tickets by slate (graded legs, misses, expected misses on graded legs) | Dec 21: 1,458, 222, 197.36; Dec 22: 242, 32, 26.43; Dec 23: 317, 71, 53.60; Dec 25: 322, 31, 46.28; Dec 26: 1,419, 191, 179.15 |
| Pool pick lists (ungraded) | Dec 27: secure 8 of 176 candidates, `p_all_hit` 0.8683; Dabble 16 of 669 candidates in 15 games, 0.7091. Dec 28: secure 3 (SHORT, 15 candidates); Dabble 16 of 64, 0.3014 |

## Traps

- In jq `null < 1` is true. Filter `.ask != null` before any `.ask < 1`.
- Stage B reads the stream once: registry rows (key `reg`) must come before the legs, or every core series is blocked as `series_not_in_collection_snapshot`.
- Stage B compares `logged_at[0:19]` with `tip[0:19]` as strings, so both must be in the same time zone. Tracker rows are both Pacific; pool rows are both UTC; ledger rows were converted to UTC by the CLA-261 adapter.
- A jq program containing the three letters g-i-t in a row anywhere (for example inside the usual word for log-odds, or a word for a numeral) is refused by this runner. Name such fields differently.
- Holdout lock: results for games dated Dec 27, 2026 or later stay unopened. Every scoring program here filters to `2026-12-26` or earlier. Do not join outcomes onto `shadow_pool_legs_20261227.jsonl`, `shadow_legs_20261227_v2.jsonl`, `shadow_picks_pool_20261227.jsonl` or the Dec 27 rows of `replay_asof_v2.jsonl` until the owner releases them.
- `secure90_px` is price-only: it is true on wide and empty books whose ask minus 3c reaches 0.90 (fixture rows 33 and 34). Use `secure90` wherever a bid is available. `n_secure90_px` on a ticket counts blocked legs too.
- `half_spread_cost` is a half-spread only when `p_anchor_source` is `own_mid`. On `ask_minus_3c` rows it is the fixed 3c haircut in log terms; on `twin_mid` rows it is the protected ask against the twin mid and can be negative (4 pool rows have a twin mid above the protected ask, so `p_leg` exceeds the ask there).
- When a protected leg's twin quote is wide or older than 180 minutes the anchor falls back to the protected book's own mid, which is usually higher. Two pool legs are secure that way while their (wide) twin mid is below 0.90: `KXNBAASTPROT-26DEC27PHILAC-PHIVEDGECOMBE77-2` and `KXNBAREBPROT-26DEC27PHILAC-LACAGORDON32-2`. Fixture rows 36 and 37 show the same leg secure at twin age 200 and not secure at twin age 30.
- A 99c leg keeps `secure90` (the maker-risk code is a warning), so with the default config such legs sort to the top of both pick lists; 19 pool legs are in that state. Set `p_max` to keep them out.
- Stage D matches `capped` entries as exact `ticker|side` strings with the side in lower case. An entry with `NO` in capitals, or a ticker that is not among the slate's rows, is ignored without a message.
- Ladders exist only for prop tickers whose last part is a number. Totals, team totals and spreads carry the line inside the third part, so they get no `ladder_key`, no `rung_rank` and no tighter-rung protection from stage D.
- `registry_stale` compares the registry snapshot date with the ticket's slate label. The ticket placed at 21:09 PT on Dec 26 for Dec 27 games carries the slate label `2026-12-26`, so it is not flagged.
- Ticket probabilities multiply only legs that have a `p_leg`. A leg with no ask is left out of `p_all_hit`, `exp_miss` and `ret_per_dollar_clean`, which then overstate.
- The Dabble list ranks by the Kalshi price of the same proposition and includes legs blocked for Kalshi (standard YES props, NCAAB) and wide-book legs. Match the Dabble line to the Kalshi rung before use.
