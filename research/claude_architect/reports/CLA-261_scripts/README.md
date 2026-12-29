# CLA-261 scripts and reproduction

Prototype for GB-145 section 1, "what can go into a Kalshi combo right now". Report: `../cla-261_implementation_prototype_1_what_can_go_into_a_kalshi_combo_r.md`.

Everything here was produced on 2026-12-27 between 08:21 and 09:05 PT with single-line `jq` programs pasted inline. The runner refuses `python3` and `jq -f`. **`combo_eligibility.py` and `test_combo_eligibility.py` have not been executed.** No database was opened. Run from the repo root; `S` below stands for `research/claude_architect/reports/CLA-261_scripts` and must be typed in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_registry.jq` | | series table to registry rows |
| `stage_b_leg_lint.jq` | | registry + legs to leg shadow rows (`cla261.combo_elig.leg.v1`); `tmeta` rows pass through |
| `stage_c_ticket_lint.jq` | | ticket headers + leg rows (+ outcome rows) to ticket shadow rows (`cla261.combo_elig.ticket.v1`) |
| `registry_20261226.jsonl` | 167 | stage A output from the Dec 26, 5:00 PM PT snapshot |
| `cand_20261227.jsonl` | 1,295 | last tracker quote per Dec 27 leg (through 08:13 PT) |
| `shadow_legs_20261227.jsonl` | 1,295 | stage B on the above; the registered forward test |
| `replay_in_placed.jsonl` / `replay_placed.jsonl` | 10,216 | placed unique contracts Sep 23 – Dec 26, input and linted |
| `replay_in_prot.jsonl` / `replay_prot.jsonl` | 817 | protected YES legs at placement Dec 21–27, input and linted |
| `tickets_in.jsonl` | 4,030 | 85 ticket headers (`tmeta`) and 3,945 legs, slates from Dec 21 |
| `shadow_ticket_legs.jsonl` | 4,030 | stage B on the above |
| `shadow_tickets.jsonl` | 85 | stage C output |
| `combo_eligibility.py`, `test_combo_eligibility.py`, `tests/` | | Python port, unit tests, fixtures and jq-produced expected rows. Not executed |

## Commands

Stage programs are the bodies of the `.jq` files, pasted inline between single quotes (they contain no apostrophes).

```
# A. registry
jq -c '<stage_a_registry.jq>' research/discovery/gb145_rfq_experiments/series_table.json > S/registry_20261226.jsonl

# candidates for a slate (last quote per leg)
grep -h "26DEC27" research/forward_tracker/log.jsonl | jq -c '{leg, ticker, side, ask, bid, cal_p, tip, logged_at, player, market, threshold, team, game_id}' | jq -s -c 'group_by(.leg) | map(max_by(.logged_at)) | .[] | del(.leg)' > S/cand_20261227.jsonl

# B. leg lint (registry rows must come first in the stream)
cat S/registry_20261226.jsonl S/cand_20261227.jsonl | jq -c -n '<stage_b_leg_lint.jq>' > S/shadow_legs_20261227.jsonl

# replay inputs
jq -c '{ticker: .t, side: .sd, ask: .a, bid: null, cal_p: (.c // null), y, d, hold: (.hold // null)}' research/claude_architect/reports/CLA-171_scripts/plc_cls.jsonl research/claude_architect/reports/CLA-171_scripts/dec26_legs.jsonl > S/replay_in_placed.jsonl
jq -c '{ticker: .m, side: "yes", ask: .a, bid: .b, cal_p: .pc, twin_ask: (.qa.a // null), twin_bid: (.qa.b // null), tip, logged_at: .ts, y, d, tag}' research/claude_architect/reports/CLA-215_scripts/prot_asof.jsonl > S/replay_in_prot.jsonl

# ticket inputs (placement rows; times converted to UTC)
grep "\"ts_pt\"" data/real_kalshi_combos.jsonl | jq -c 'def utc: if . == null then null elif (endswith("Z") or endswith("+00:00")) then (.[0:19] + "Z") elif endswith("-08:00") then ((.[0:19] + "Z" | fromdateiso8601) + 28800 | todate) else null end; select(.row_type == null and .legs != null and .placed == true and .slate_date != null and .slate_date >= "2026-12-21") | . as $t | ((.ts_pt[0:10] + "T" + .ts_pt[11:19] + "Z" | fromdateiso8601) + 28800 | todate) as $ts | (.tag + "@" + .ts_pt[0:10] + "T" + .ts_pt[11:19]) as $k | ({tmeta: true, ticket: $k, slate: .slate_date, ts_utc: $ts, protected_picks: (.protected_picks // null), prot_legs: (.prot_legs // null), n_legs_logged: (.n_legs // null), posted_mult: (.posted_mult // null), fill_multiple: (.fill_multiple // null), stake: (.stake // .all_in // null), prebet_audit_verdict: (.prebet_audit_verdict // null)}, (.legs[] | select((.market_ticker // .ticker) != null and .side != null) | {ticket: $k, ticker: (.market_ticker // .ticker), side, ask: (.side_ask // null), bid: (.side_bid // null), cal_p: (.best_p // .p_cal // .cal_p // .model_p // null), tip: ((.start_utc // .tip_utc // .tip // null)|utc), logged_at: $ts, d: $t.slate_date}))' > S/tickets_in.jsonl

# C. ticket lint (outcome rows are any stage-B rows without a `ticket` field that carry `outcome`)
cat S/shadow_ticket_legs.jsonl S/replay_placed.jsonl | jq -c -n '<stage_c_ticket_lint.jq>' > S/shadow_tickets.jsonl
```

Scoring helpers (`jq -s`): `st(f)` gives n, clusters, hit, mean prediction, gap, clustered SE and Brier; `cdiff(f; g)` gives the clustered Brier difference. Both are the CLA-171 README definitions (P2, P5) with `.y` renamed to `.outcome`; cluster on `.d` for the placed and tracked panels and on `.game` for the protected panel. Standard filter for the 90c+ tables: `select(.ask != null and .ask >= 0.90 and .ask < 1 and .sport != "wcbb" and .outcome != null)`.

## Python port and tests (not executed)

```
python3 -m unittest test_combo_eligibility -v        # from this folder; 23 tests
python3 combo_eligibility.py registry research/discovery/gb145_rfq_experiments/series_table.json
python3 combo_eligibility.py lint registry_20261226.jsonl cand_20261227.jsonl
python3 combo_eligibility.py tickets shadow_ticket_legs.jsonl replay_placed.jsonl
```

`tests/`: `fixture_legs.jsonl` (32 legs) with `expected_legs.jsonl`; `fixture_ticket.jsonl` (2 headers, 13 legs) with `expected_ticket_legs.jsonl` and `expected_tickets.jsonl`; `fixture_outcomes.jsonl` (6 rows). The expected files were written by the jq programs. The tests compare parsed JSON, so number formatting does not matter; key order does. Five data-parity tests rebuild the linted files in this folder from their inputs and skip when a file is missing.

## Check values

| Check | Value |
|---|---|
| Registry | 167 rows; 99 core (NBA 32, NFL 38, NHL 12, NCAAF 13, NCAAB 4); 18 protected series; 8 YES-only core series; 10 standard prop series with no protected twin; 7 blank sport labels |
| Dec 27 shadow rows | 1,295; `route_to_prot_twin` 442, `use` 850, `switch_leg` 3; `secure90` 198 (expected hits 183.625); `booster_band` 571; 2 wide quotes |
| Placed replay, all rows | 10,216; actions: `use` 7,015, `route_to_prot_twin` 2,397, `drop` 725, `switch_leg` 79 |
| Placed replay, ask 0.90+ | n 3,179, 41 dates; hit 0.9242; Brier ask 0.0697, `p_leg` 0.0696; `secure90_px` 2,445 at 0.9362; rest 734 at 0.8842 |
| Placed replay by fold (secure n, hit) | 82, 0.939; 754, 0.943; 612, 0.920; 909, 0.937; Dec 26: 88, 0.977 |
| Protected replay | 817 rows; 753 graded with ask below 1; 506 before tip in 34 games; hit 0.8419, ask 0.8834, `p_leg` 0.8577 |
| Protected bands before tip (n, hits) | below 0.80: 30, 19; 0.80–0.90: 234, 191; 0.90–0.94: 144, 125; 0.94–0.96: 63, 56; 0.96+: 35, 35 |
| Walk-forward protected cut | Dec 25: cut 0.94, 6 of 8; Dec 26: cut 0.94, 24 of 26 |
| Tracked panel (`CLA-103_scripts/panel_trk.jsonl`), ask 0.90+ | n 9,567, 20 dates; Brier ask 0.0630, mid 0.0629, smaller of model and mid 0.0651 (difference to mid 0.00223, SE 0.00034) |
| Ticket legs | 3,945; blocks: unprotected YES with twin 302, NCAAB 76, ask at 1.00 11, YES with no protected series 4 |
| Tickets | 85; Dec 25–26: 46 tickets, 17 with Protected Picks logged on, 36 with a blocked leg; blocked legs missed 56 of 386, others 491 of 3,372 |
| Ticket `D26LATE_BIG_PROT_5@2026-12-26T21:09:39` | 45 legs, 25 games, `mult_naive` 151.83 (equals logged `posted_mult`), `p_at_most_one_miss` 0.0159 |

## Traps

- In jq `null < 1` is true. Filter `.ask != null` before any `.ask < 1`, or null-ask rows reach the arithmetic.
- Ledger `ts_pt` comes in two layouts (`T` or a space between date and time); build the timestamp from `[0:10]` and `[11:19]`.
- Ledger legs use several field sets. The ask is `side_ask` throughout; `side_bid` exists from Dec 25; tip times are missing on 3,010 of 3,945 legs; the model probability is `best_p`, `p_cal`, `cal_p` or `model_p` depending on the placer.
- `protected_picks` is logged only from the Dec 25 slate. Earlier tickets read as "not confirmed", which is a logging gap.
- Stage B compares `logged_at[0:19]` with `tip[0:19]` as strings, so both must be in the same time zone. The adapters above convert ledger times to UTC; tracker rows are both Pacific.
- The registry is one snapshot. A series missing from it is blocked as `series_not_in_collection_snapshot`; refresh the snapshot before trusting that reason.
- The placed panel has no bids, so every row carries a `no_bid` warning and `secure90` (which needs a tight quote) is false throughout; use `secure90_px` there.
