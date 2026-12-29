# CLA-295 scripts: by-sport follow-through prototype

Research only. Nothing here places a bet, sends an RFQ, opens a database or touches production
code. `stake_usd` is `0.00` in every output row.

**How the numbers were made.** Every number in the CLA-295 report came from the jq programs in
this folder, run inline (`jq '<program body>'`) on December 27, 2026. `python3` is refused in the
research runner, so `by_sport_followthrough.py` and `test_by_sport_followthrough.py` have
**never been executed**. They are a line-by-line port and its tests, to be run on a box where
Python is allowed.

**Holdout rule.** No result for a game dated 2026-12-27 or later is read anywhere. The Dec 27
files hold pre-bet quotes, ticket legs and fill prices only. The walk-forward inputs end at game
date 2026-12-26 (`max_leg_date` in the table, checked). The Python port drops any leg dated
2026-12-27 or later whatever `--asof` says (`HOLDOUT_FIRST_DATE`).

## Files

### Programs (one line each; no apostrophes, so the body pastes between single quotes)

| File | Stage | What it does |
|---|---|---|
| `stage_h_pool_legs.jq` | H | One prewarm pool snapshot to quote rows `{t, sd, a, b, tip, lt, d, mp, shp, bp, rp, lty, pl, inj, psrc}`; `generated_pt` + 8 h gives UTC |
| `stage_h2_last_pregame.jq` | H2 | Per ticker and side, the last quote captured before the start time, plus `n_snap, lt0, a0` |
| `../CLA-263_scripts/stage_a_normalise.jq` | A | Sport, class and `kalshi_rec` labels (reused from CLA-263, v2; not copied here) |
| `../CLA-263_scripts/stage_b_universe.jq` | B | By-sport universe table (reused from CLA-263, v2; not copied here) |
| `stage_i_full_audit.jq` | I | Full pre-bet audit, schema `cla295.by_sport_full_audit.v1`; inputs told apart by shape: table (`schema`), pool rows, tickets (`legs`) |
| `stage_j1_placed_wf.jq` | J1 | Walk-forward as-of logit shifts on unique placed legs, dated by game date |
| `stage_j2_ticket_wf.jq` | J2 | Ticket-level expected-miss and all-hit scoring with the table as of each slate date |
| `stage_j3_placed_table.jq` | J3 | Placed-leg sport x class x side table as of 2026-12-27 (anchor = ask, z clustered by game) |
| `score_legs.jq`, `score_cells.jq`, `score_prot.jq` | scoring | Leg calibration and Brier, per-cell gaps, protected-floor haircut test |
| `summary_dec27.jq` | summary | Totals over the Dec 27 audit rows joined to fill receipts |
| `by_sport_followthrough.py` | H, A, I, J1, J2, J3 | Python port (stdlib only). Never executed |
| `test_by_sport_followthrough.py` | tests | unittest file. Never executed |

### Inputs and outputs

| File | Rows | Made by |
|---|---|---|
| `in_pool_dec27.jsonl` | 733 | H + H2 on 26 pool snapshots (12,536 snapshot rows); 669 legs dated Dec 27, 64 dated Dec 28 |
| `stage_a_pool_dec27.jsonl` | 733 | Stage A on `in_pool_dec27.jsonl` |
| `universe_pool_2026-12-27.jsonl` | 2 | Stage B on `stage_a_pool_dec27.jsonl` (slates Dec 27 and Dec 28) |
| `tickets_dec27.jsonl` | 23 | Main thread, from the 23 pre-bet receipts in `data/real_bets/2026-12-27_D27_*.json` joined to the pool; extraction program not saved here |
| `receipts_dec27_fill.jsonl` | 23 | Main thread; `{rk, all_in, payout, fnet, ftf, ut, pm, tm}` per ticket; extraction program not saved here |
| `placed_cell_table_2026-12-27.json` | 1 | J3 on `../CLA-263_scripts/audit_tickets_graded.jsonl` |
| `full_audit_2026-12-27.jsonl` | 23 | Stage I with the placed table and the pool |
| `full_audit_graded.jsonl` | 568 | Stage I (final text) on `../CLA-263_scripts/tickets_graded.jsonl`, no table, no pool |
| `wf_plc.jsonl` | 7,308 | J1: 36 table rows and 7,272 leg rows |
| `res_wf_plc_legs.jsonl`, `res_wf_plc_cells.jsonl`, `res_wf_prot.json` | 9 / 18 / 1 | The three scorers on `wf_plc.jsonl` |
| `res_wf_tickets.json` | 1 | J2 on `wf_plc.jsonl` + `full_audit_graded.jsonl` |
| `res_dec27_summary_final.json` | 1 | `summary_dec27.jq` on the final `full_audit_2026-12-27.jsonl` |
| `res_dec27_summary.json` | 1 | **Earlier draft**: summary of the first Stage I run (tracker-quote table, key `ev_haircut`). Kept for the record; use the `_final` file |
| `res_dec27_value.json`, `res_pool_spread_cost.jsonl` | 1 / 8 | Written by the main thread; their programs are not saved in this folder |
| `tests/fixture_table.json`, `tests/fixture_pool.jsonl`, `tests/fixture_tickets_in.jsonl` | 1 / 10 / 8 | Hand-built fixtures (synthetic teams and players, slate 2026-12-20, no outcomes) |
| `tests/fixture_tickets_expected.jsonl` | 8 | Stage I on table + pool + tickets |
| `tests/fixture_tickets_expected_notable.jsonl` | 8 | Stage I on the tickets alone |

## Run order

`jq -f` is refused in the runner: paste each program body between single quotes where the
`<file>` marker stands. Paths are relative to this folder (`S`); the runs used absolute paths.

```bash
# H + H2: pool snapshots -> last pre-game quote per leg
cat /workspace/master-betting/data/prewarm_pool/pool_20261227T*.json \
  | jq -c '<stage_h_pool_legs.jq>' | jq -s -c '<stage_h2_last_pregame.jq>' > S/in_pool_dec27.jsonl

# A, B: labels and universe (CLA-263 programs)
jq -c '<../CLA-263_scripts/stage_a_normalise.jq>' S/in_pool_dec27.jsonl > S/stage_a_pool_dec27.jsonl
jq -s -c '<../CLA-263_scripts/stage_b_universe.jq>' S/stage_a_pool_dec27.jsonl > S/universe_pool_2026-12-27.jsonl

# J3: placed-leg cell table as of Dec 27
jq -s -c '<stage_j3_placed_table.jq>' S/../CLA-263_scripts/audit_tickets_graded.jsonl > S/placed_cell_table_2026-12-27.json

# I: full audit. Table first, then pool rows, then tickets; any of the first two may be left out
cat S/placed_cell_table_2026-12-27.json S/stage_a_pool_dec27.jsonl S/tickets_dec27.jsonl \
  | jq -c -n '<stage_i_full_audit.jq>' > S/full_audit_2026-12-27.jsonl
jq -c -n '<stage_i_full_audit.jq>' S/../CLA-263_scripts/tickets_graded.jsonl > S/full_audit_graded.jsonl

# J1 and scorers
jq -s -c '<stage_j1_placed_wf.jq>' S/../CLA-263_scripts/audit_tickets_graded.jsonl > S/wf_plc.jsonl
jq -s -c '<score_legs.jq>'  S/wf_plc.jsonl > S/res_wf_plc_legs.jsonl
jq -s -c '<score_cells.jq>' S/wf_plc.jsonl > S/res_wf_plc_cells.jsonl
jq -s -c '<score_prot.jq>'  S/wf_plc.jsonl > S/res_wf_prot.json

# J2: ticket-level forecasts
cat S/wf_plc.jsonl S/full_audit_graded.jsonl | jq -c -n '<stage_j2_ticket_wf.jq>' > S/res_wf_tickets.json

# Dec 27 summary
cat S/receipts_dec27_fill.jsonl S/full_audit_2026-12-27.jsonl | jq -c -n '<summary_dec27.jq>' > S/res_dec27_summary_final.json

# fixtures
cat S/tests/fixture_table.json S/tests/fixture_pool.jsonl S/tests/fixture_tickets_in.jsonl \
  | jq -c -n '<stage_i_full_audit.jq>' > S/tests/fixture_tickets_expected.jsonl
jq -c -n '<stage_i_full_audit.jq>' S/tests/fixture_tickets_in.jsonl > S/tests/fixture_tickets_expected_notable.jsonl
```

Python (not run here):

```bash
python3 by_sport_followthrough.py audit --tickets tickets_dec27.jsonl \
  --table placed_cell_table_2026-12-27.json --pool stage_a_pool_dec27.jsonl --out full_audit_py.jsonl
python3 by_sport_followthrough.py table --graded ../CLA-263_scripts/audit_tickets_graded.jsonl --asof 2026-12-27
python3 -m unittest -v test_by_sport_followthrough.py
```

Python output matches jq numerically, not byte for byte (`0.0` against `0`, key order).

## Saved program text checked against stored outputs

After the programs were saved, each was re-run inline with the saved text (Dec 27, about
2:20 to 2:35 PM PT). `diff` against the stored output:

| Program | Stored output | Result |
|---|---|---|
| `stage_i_full_audit.jq` (table + pool + tickets) | `full_audit_2026-12-27.jsonl` | identical |
| `stage_i_full_audit.jq` (graded tickets) | first-draft `full_audit_graded.jsonl` | 568 rows; verdicts FAIL 377 / WARN 127 / PASS 64 in both; 18,370 leg tuples `(ticket, t, sd, sp, cls, ck, a, o)` equal as a multiset; the file now holds the final-text run |
| `stage_j1_placed_wf.jq` | `wf_plc.jsonl` | identical |
| `stage_j2_ticket_wf.jq` (on the replaced `full_audit_graded.jsonl`) | `res_wf_tickets.json` | identical |
| `stage_j3_placed_table.jq` | `placed_cell_table_2026-12-27.json` | identical |
| `score_legs.jq`, `score_cells.jq`, `score_prot.jq` | the three `res_wf_*` files | identical |
| `../CLA-263_scripts/stage_a_normalise.jq` | `stage_a_pool_dec27.jsonl` | identical |
| `summary_dec27.jq` | `res_dec27_summary.json` | **not the same version**: the stored file is the earlier draft. The saved program ran clean on the final audit file and wrote `res_dec27_summary_final.json` |
| `stage_h_pool_legs.jq`, `stage_h2_last_pregame.jq`, Stage B | | not re-run (`in_pool_dec27.jsonl` was built from the 26 snapshots present at the time; the pool folder may hold more now, so a re-run is not a like-for-like check) |

## Fixtures

Eight tickets, slate 2026-12-20, synthetic names. Table: NBA protected YES cell grade B with
z = -2.8 and shift -0.3961 (shadow haircut fires), NBA NO ceiling grade A, NHL line NO grade C,
NFL protected YES n = 84 (no grade).

| Ticket | Verdict | Warn reasons | What it shows |
|---|---|---|---|
| `FX-I-1-CLEAN` | PASS | | Three games, one leg each; `depth_prot90_unused` nba 2, nfl 1 |
| `FX-I-2-NO-ON-PROT` | WARN | `no_on_prot` | NO side on a protected series is a warn, rule line stays PASS |
| `FX-I-3-NESTED-CORRIDOR` | WARN | `same_game_legs`, `cell_warn` | YES mids 0.95, 0.85 and NO mids 0.92, 0.97 on one player-stat collapse to 0.85 + 0.92 - 1 = 0.77; with the 0.90 NHL leg `p_all_collapsed` = 0.693 against a naive product of 0.6485517; shadow 0.65268; nested 3, corridor 1, safer rung quoted 2 |
| `FX-I-4-NFL-PROT-YDS` | WARN | `nfl_prot_yds_under90` | Receiving yards at 0.87 flagged, receptions at 0.87 not |
| `FX-I-5-STD-YES-NCAAB` | FAIL | | `by_reason`: `ncaab_rule` 1, `yes_prop_use_prot_twin` 1 |
| `FX-I-6-SOCCER` | FAIL | | `scope.n_dropped` 1 |
| `FX-I-7-NULL-ASK` | PASS | | `n_priced` 1 of 2, `price_basis` ask |
| `FX-I-8-FILL-UNDER-FAIR` | WARN | `fill_under_60pct_of_fair` | `fill_to_fair` 0.45, `net_multiple` 400, `value_ratio_mid` 325.128 |

Without the table and pool the same tickets give PASS, WARN (`no_on_prot`), WARN
(`same_game_legs`), WARN (`nfl_prot_yds_under90`), FAIL, FAIL, PASS, WARN
(`fill_under_60pct_of_fair`); every leg is grade `none` and `p_all_shadow` equals
`p_all_collapsed`.

## Behaviour kept as run (the port mirrors it; none of it was changed)

1. `under_target: false` and `complete: false` come out as `null`, because `x // null` treats
   false as missing. 16 of the 23 Dec 27 tickets have `under_target: false` in the input and
   `null` in the audit row.
2. An out-of-scope leg fails the ticket (`scope.n_dropped`) but its price stays in
   `p_all_product`, `p_all_collapsed` and `value.groups`.
3. A leg with no ask is left out of every price line and raises no warn; `n_priced < n_legs` is
   the only sign.
4. `p_all_collapsed` can differ from `p_all_product` in the last digit with no nested group
   (`1 + 0.92 - 1` is `0.9200000000000002`).
5. The leg `pk` in Stage I is set only on four-part tickers; Stage A also sets it on three-part
   non-line tickers (double-double style). Such a leg is its own group in Stage I.
6. `cz` is reported for any cell present in the table, graded or not; `pc` and `cell_warn` use it
   only at grade A or B.

## jq semantics check (run Dec 27, used by the port and the tests)

| Expression | jq result |
|---|---|
| `fit` on asks 0.9, 0.92, 0.95, 0.85, 0.88, 0.97, 0.91, 0.83 with outcomes 1, 1, 1, 0, 1, 1, 0, 1 | -1.15251381799345 (CLA-263 golden -1.1525138179934502) |
| sigmoid(logit(0.90) + that shift) | 0.7397579270375064 |
| `fit` on an empty list; on two hits | 0; 8 (clipped) |
| `0.00005 * 10000 \| round / 10000`; `2.5 \| round`; `-2.5 \| round`; `0.12345` to 4 places | 0.0001; 3; -3; 0.1235 |
| `"a" + null + "b"`; `[] \| min`; `([] \| min) // 1`; `false // null`; `0 // 7` | "ab"; null; 1; null; 0 |
| `null < 1`; `null >= 1` | true; false |
| `group_by(.k)` on keys b, a, b with values 1, 2, 3 | [[2], [1, 3]] |
| shadow price for ask 0.96 and 0.86 with shift -0.3961 | 0.9417; 0.8052 |

## Golden values (read from the result files with jq)

| Check | Value | Source |
|---|---|---|
| Pool universe, Dec 27, NBA | 443 sides; 415 at 80%+; protected YES 336 at 80%+, 172 at 90%+, 60 at 95%+; 12 games | `universe_pool_2026-12-27.jsonl` |
| Pool universe, Dec 27, NFL | 203 sides; 162 at 80%+; protected YES 127 / 33 / 4; 9 games | same |
| Pool universe, Dec 27, NHL | 23 game-line sides; 7 games | same |
| Graded replay | 568 tickets; FAIL 377, WARN 127, PASS 64; 18,370 legs | `full_audit_graded.jsonl` |
| Placed table | 8,027 unique legs; 46 dates; max leg date 2026-12-26; pooled shift -0.0441 | `placed_cell_table_2026-12-27.json` |
| Table, NBA protected YES | n 705; 7 dates; 43 games; shift -0.3961; z -2.8; grade B | same |
| Table, NFL protected YES | n 84; 4 dates; 7 games; shift -1.0139; z -2.03; no grade | same |
| Table, NBA NO ceiling; NHL NO ceiling | n 2,055, z 0.27, grade A; n 1,087, z 1.24, grade A | same |
| Walk-forward size | 36 test dates; 7,272 legs; 629 games | `wf_plc.jsonl`, `res_wf_plc_legs.jsonl` |
| Ask 0.80 to 0.98 | 6,031 legs; 34 dates; 587 games; hit 0.8819 against ask 0.8896; gap -0.0076; SE 0.0043 by date, 0.0050 by game | `res_wf_plc_legs.jsonl` |
| Brier, same band | ask 0.10145; pooled 0.10146; sport 0.10148; cell 0.10144; cell unshrunk 0.10140 | same |
| Paired Brier, same band | sport minus pooled +0.00003 (SE 0.00008); cell minus pooled -0.00002 (0.00002); cell unshrunk minus ask -0.00005 (0.00013) | same |
| By sport, same band (gap; SE by date / by game) | NBA 3,927: -0.0074 (0.0052 / 0.0061); NCAAB 502: -0.0275 (0.0103 / 0.0189); NFL 542: -0.0305 (0.0159 / 0.0168); NHL 1,022: +0.0129 (0.0116 / 0.0116); NCAAF 38: +0.0039 | same |
| Ask 0.85+; 0.90+ | 4,881 legs, gap -0.0020 (0.0043); 2,905 legs, hit 0.9225 against 0.9283 | same |
| Cell, NBA protected YES | 647 legs; 7 dates; 42 games; hit 0.8501 against 0.8930; gap -0.0429; SE 0.0058 by date, 0.0153 by game | `res_wf_plc_cells.jsonl` |
| Cell, NFL protected YES | 73 legs; 4 dates; 7 games; hit 0.7397 against 0.8751; gap -0.1353; SE 0.0366 by date, 0.0668 by game | same |
| Cell, NBA NO ceiling; NHL NO ceiling | 1,846 legs, 141 games, +0.0026 (0.0082); 900 legs, 111 games, +0.0159 (0.0125) | same |
| Protected haircut, as-of | 401 NBA legs; 26 games; Dec 23, 25, 26; hit 0.8628; ask 0.9026; unshrunk as-of forecast 0.8615; shrunk 0.8938 | `res_wf_prot.json` |
| Protected haircut, Brier | ask 0.11608; shrunk cell 0.11550; unshrunk cell 0.11451; unshrunk minus ask -0.00157 (SE 0.00171 by game) | same |
| NFL protected YES, all asks | 84 legs; 7 games; hit 0.7024 against 0.8606 | same |
| Ticket level | 353 tickets; 31 dates; 13,214 legs; misses 5.5212 against 4.9209 from asks; gap +0.6004 (SE 0.2177) | `res_wf_tickets.json` |
| Ticket level, other arms (gap) | pooled +0.6284; sport +0.7116; cell +0.6502; cell unshrunk +0.5802 | same |
| Ticket level, spread and wins | squared error over independent variance 1.1891; 5 wins against 12.2413 summed ask products | same |
| Ticket level, by size | 16 legs or fewer: 52 tickets, -0.0567 (0.1300), 3 wins against 8.1106; 17 to 40: 176, +0.5783 (0.2208), 2 against 3.6167; over 40: 125, +0.9048 (0.3374), 0 against 0.5140 | same |
| Dec 27 audit | 23 tickets; 1,689 ticket-legs; 450 unique legs; 23 WARN, 0 FAIL, 0 PASS | `res_dec27_summary_final.json` |
| Dec 27 warn reasons (tickets) | `same_game_legs` 23; `cell_warn` 19; `fill_under_60pct_of_fair` 12; `nfl_prot_yds_under90` 9; `no_on_prot` 4 | same |
| Dec 27 dollars | stake $68.73; payout if all hit $27,769.54; expected payout $14.75 at mids, $10.14 with the shadow haircut | same |
| Dec 27 misses and shape | expected misses 7.47 at mids, 8.20 shadow; 73.43 legs from 14.7 games per ticket; no ticket with one leg per game | same |
| Dec 27 fills | 12 of 23 below 60% of fair; 7 of those flagged `under_target` | same |
| Dec 27 unique-leg flags | `prot_under95` 201; `cell_warn` 210; `no_on_prot` 84; `cell_none` 49; `nfl_prot_yds_under90` 14; safer rung quoted 6 | same |
| Dec 27 ticket-leg totals | protected YES 1,113 (872 under 0.95, 249 under 0.90, 241 at 0.95+); NO on protected 180; nested 0; corridors 0; rule fails 0; unpriced 0 | `full_audit_2026-12-27.jsonl` |
