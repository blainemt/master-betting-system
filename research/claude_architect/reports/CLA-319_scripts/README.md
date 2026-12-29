# CLA-319 scripts: red-zone / scoring-channel leg rules

Research and shadow only. Nothing here places a bet, opens a database or changes a price.
Every `result` field in the shadow files is null: Dec 27 results are sealed and were not opened.

Paths below are relative to `/workspace/master-betting`. `R` = `research/claude_architect/reports`, `D` = `R/CLA-319_scripts`.

## How the programs were run

The runner refused `python3` and `jq -f`, so every jq program was pasted inline as a one-line body between single quotes. Each `.jq` file holds that exact body. The commands below are written with `-f FILE` so they are readable; the `-f` form itself was never executed here.

## What ran and what did not

Ran (2026-12-27):
- a1 to a10, q1, l1: run by the main thread, then re-run into `results/`. Every number matched.
- a6 and s1 table builds: rebuilt and byte-compared (`cmp`) with the stored tables. Identical.
- Split of `shadow_d27_all.jsonl` into legs / tickets / slate: 197 / 28 / 5.
- Tagger v1 (`s2_tagger_step1.jq` + `s2_tagger.jq`) on the main fixture.
- Tagger v2 on the main fixture, the edge fixture, a slate with no tickets, and the Dec 27 receipts.

Did not run:
- Any Python. `cla319_leg_rules.py` and `test_cla319_leg_rules.py` have never been executed.
- Tagger v1 was not re-run on the Dec 27 receipts; the stored `shadow_d27_all.jsonl` was used for the comparison.
- Tagger v1 was not run as a full stage on the zero-stake and null-ask fixtures. Its two crashes there were shown by evaluating the failing expressions alone.

## Commands

```bash
# a1  pair correlation of touchdown legs
jq -c 'select(.kind=="p") | {g, tm, pos, t: (.s*100+.w), y: (if .y >= 1 then 1 else 0 end), p}' R/CLA-134_scripts/tdpred.jsonl | jq -s -c -f D/a1_td_pair_corr.jq
# a2  NO-touchdown leg against own win and NO-Over tail
cat R/CLA-073_scripts/nfl.jsonl R/CLA-134_scripts/tdpred.jsonl | jq -s -c -f D/a2_no_td_vs_win_tail.jq
# a3  NO-touchdown leg against yardage floors
grep -h "\"fm\":\"F\"" R/CLA-313_scripts/panel.jsonl | jq -c 'select(.p0 >= 0.85) | {src: "fl", g, tm, pid, c, t, yf: .y, p0}' | cat - R/CLA-134_scripts/tdpred.jsonl | jq -s -c -f D/a3_no_td_vs_floors.jq
# a4  red-zone flags as a veto, 2026 only (pre-step filter reconstructed: the program has no p0 filter; check n 867 on the floors_85 ALL row)
grep -h "\"fm\":\"F\"" R/CLA-313_scripts/panel.jsonl | grep "\"s\":2026" | jq -c 'select(.p0 >= 0.85) | {src: "fl", g, pid, c, yf: .y, p0}' | cat - R/CLA-224_scripts/rzsnap_asof.jsonl R/CLA-134_scripts/tdpred.jsonl | jq -s -c -f D/a4_rz_flag_veto_2026.jq
# a5  snap-share band rule
jq -c '{pid, nm, pos}' R/CLA-134_scripts/pgt.jsonl | sort -u | cat - R/CLA-224_scripts/sn.jsonl R/CLA-134_scripts/tdpred.jsonl | jq -s -c -f D/a5_snap_band.jq
# a6  walk-forward team passing-touchdown table  -> D/team_passtd_wf.jsonl
cat R/CLA-073_scripts/nfl.jsonl R/CLA-134_scripts/pgt.jsonl | jq -s -c -f D/a6_passtd_wf_build.jq
# a6b cells of that table
jq -s -c -f D/a6b_passtd_cells.jq D/team_passtd_wf.jsonl
# a7  season split and the pre-2026 band lookup
cat R/CLA-073_scripts/nfl.jsonl R/CLA-134_scripts/pgt.jsonl | jq -s -c -f D/a7_passtd_season_split.jq
# a8  NO-touchdown leg against own team passing touchdown
cat R/CLA-134_scripts/pgt.jsonl R/CLA-134_scripts/tdpred.jsonl | jq -s -c -f D/a8_no_td_vs_team_passtd.jq
# a9  passing-touchdown floor against win, NO-Over and the other quarterback
cat R/CLA-073_scripts/nfl.jsonl D/team_passtd_wf.jsonl | jq -s -c -f D/a9_passtd_dependence.jq
# a10 rush-score share against real red-zone play mix
cat R/CLA-224_scripts/rz_tg.jsonl D/team_passtd_wf.jsonl | jq -s -c -f D/a10_tilt_fidelity.jq
# q1  Kalshi touchdown quote summary
jq -s -c -f D/q1_td_quote_summary.jq R/CLA-224_scripts/td_quotes_joined.jsonl
# l1  touchdown legs already placed
grep -h "KXNFLTD" research/loss_autopsy/legs_all.jsonl | jq -s -c -f D/l1_placed_td_legs.jq
# s1  team context for 2026 week 16  -> D/team_ctx_2026w16.jsonl
grep -h "\"s\":2026" R/CLA-134_scripts/pgt.jsonl | cat R/CLA-224_scripts/shadow_nfl08_2026w16.jsonl - | jq -s -c -f D/s1_team_ctx_2026w16.jq
# s2  tagger, v1  -> D/shadow_d27_all.jsonl
cat data/real_bets/2026-12-27_*.json | jq -c -f D/s2_tagger_step1.jq | cat - D/team_ctx_2026w16.jsonl R/CLA-224_scripts/shadow_nfl08_2026w16.jsonl | jq -s -c -f D/s2_tagger.jq
# s2  tagger, v2  -> D/shadow_d27_all_v2.jsonl
cat data/real_bets/2026-12-27_*.json | jq -c -f D/s2_tagger_step1_v2.jq | cat - D/team_ctx_2026w16.jsonl R/CLA-224_scripts/shadow_nfl08_2026w16.jsonl | jq -s -c -f D/s2_tagger_v2.jq
# split
jq -c 'select(.kind == "leg")'    D/shadow_d27_all.jsonl > D/shadow_legs_2026-12-27.jsonl
jq -c 'select(.kind == "ticket")' D/shadow_d27_all.jsonl > D/shadow_tickets_2026-12-27.jsonl
jq -c 'select(.kind == "slate")'  D/shadow_d27_all.jsonl > D/shadow_slate_2026-12-27.jsonl
# fixtures
cat D/fixtures/fx_receipts.jsonl | jq -c -f D/s2_tagger_step1.jq    | cat - D/fixtures/fx_team_ctx.jsonl D/fixtures/fx_player_rows.jsonl | jq -s -c -f D/s2_tagger.jq    > D/fixtures/expected_v1_all.jsonl
cat D/fixtures/fx_receipts.jsonl | jq -c -f D/s2_tagger_step1_v2.jq | cat - D/fixtures/fx_team_ctx.jsonl D/fixtures/fx_player_rows.jsonl | jq -s -c -f D/s2_tagger_v2.jq > D/fixtures/expected_v2_all.jsonl
cat D/fixtures/fx_receipts_zero_stake.jsonl D/fixtures/fx_receipts_null_ask.jsonl | jq -c -f D/s2_tagger_step1_v2.jq | jq -c '.stake = 0' | cat - D/fixtures/fx_team_ctx.jsonl D/fixtures/fx_player_rows.jsonl | jq -s -c -f D/s2_tagger_v2.jq > D/fixtures/expected_v2_edge.jsonl
cat D/fixtures/fx_team_ctx.jsonl D/fixtures/fx_player_rows.jsonl | jq -s -c -f D/s2_tagger_v2.jq > D/fixtures/expected_v2_empty.jsonl
# Python (never run)
python3 D/cla319_leg_rules.py receipts.jsonl D/team_ctx_2026w16.jsonl R/CLA-224_scripts/shadow_nfl08_2026w16.jsonl
python3 -m unittest D/test_cla319_leg_rules.py
```

Two programs differ from what the main thread first ran: `a6b` reads the stored table instead of rebuilding it (drops `n_all`, adds `pool85_two_plus`); `a7` replaces the list of upcoming games with a count (`unplayed_2026_games_with_lines`, which is 0) and adds `n_all`. `l1` adds `rows_all` and `rows_null_ask`.

## Files

| File | Rows | What it is |
|---|---|---|
| `team_passtd_wf.jsonl` | 2,734 | Walk-forward team-game table, test seasons 2022 to 2026 (a6) |
| `team_ctx_2026w16.jsonl` | 20 | Team context for 2026 week 16 (s1) |
| `shadow_d27_all.jsonl` | 230 | Tagger v1 on the Dec 27 receipts |
| `shadow_d27_all_v2.jsonl` | 230 | Tagger v2 on the same receipts |
| `shadow_legs_2026-12-27.jsonl` | 197 | Leg rows of the v1 file |
| `shadow_tickets_2026-12-27.jsonl` | 28 | Ticket rows |
| `shadow_slate_2026-12-27.jsonl` | 5 | Slate rows (one per passing-touchdown floor) |
| `results/*.json` | 12 files, 1 row each | Re-run outputs of a1 to a5, a6b, a7 to a10, q1, l1 |
| `fixtures/fx_receipts.jsonl` | 6 | Tickets FX_D1, FX_D2_D3, FX_D4, FX_R3, FX_NONFL, FX_BIG ($25 in all) |
| `fixtures/fx_team_ctx.jsonl` | 7 | Team context rows |
| `fixtures/fx_player_rows.jsonl` | 13 | Player rows, including a null `market`, a null `td1_ticker` and null features |
| `fixtures/fx_receipts_zero_stake.jsonl` | 1 | FX_DRY |
| `fixtures/fx_receipts_null_ask.jsonl` | 1 | FX_NULLASK |
| `fixtures/expected_v1_all.jsonl` | 34 | v1 on the main fixture (19 leg, 6 ticket, 9 slate) |
| `fixtures/expected_v2_all.jsonl` | 33 | v2 on the main fixture (19 leg, 6 ticket, 8 slate) |
| `fixtures/expected_v2_edge.jsonl` | 7 | v2 on the two edge receipts, stakes set to 0 |
| `fixtures/expected_v2_empty.jsonl` | 0 | v2 on a slate with no tickets |
| `*.jq` | 18 files | One-line program bodies |
| `cla319_leg_rules.py`, `test_cla319_leg_rules.py` | n/a | Python port of tagger v2 and its tests. Never executed. |

## Golden values

- a1: 21,258 player-games, base rate 0.2305. Same-team pair correlation −0.0256 ± 0.0028, opponents +0.0143 ± 0.0028. NO pool 5,768 legs hit 0.8956 against 0.8755 predicted.
- a2: NO-touchdown leg against own win −0.0727 ± 0.0124; against NO-Over (+17) +0.0995.
- a3: against the same player's floor −0.0278 ± 0.0158; against the quarterback floor −0.0536 ± 0.0145.
- a4: 2026 NO-touchdown 85 pool, 314 legs hit 0.879 against 0.8767. Floors at 85c+, 867 legs hit 0.9146 against 0.9278; RZ_HEAVY 146 legs, residual −0.0731 ± 0.0437.
- a5: 14,492 rows; rule_both 1,065 legs hit 0.9014 against 0.8819.
- a6b: 2,734 team-games hit 0.7842, predicted 0.7786, Brier 0.1627 (base 0.1692). 85 pool 588 hit 0.8912; run-tilt cell 176 hit 0.8523, pass-tilt cell 195 hit 0.9282.
- a7: band lookup `{"0":0.6102,"1":0.6575,"2":0.6676,"3":0.7298,"4":0.7916,"5":0.8208,"6":0.8645,"7":0.8856,"8":0.9222}`.
- a8: pass-catcher NO-touchdown against own team's passing touchdown −0.2342 ± 0.0117; running back −0.0229 ± 0.0244.
- a9: floor against same-game NO-Over (pool) −0.1036 ± 0.0241; the two quarterbacks of one game +0.0662 ± 0.027.
- a10: 120 team-seasons, correlation 0.5177.
- q1: 527 markets on 12 events; graded NO 1+ at 85c+, 18 legs hit 0.9444.
- l1: 61 ledger rows, 2 with a null ask, 59 used on 19 tickets; 32 unique legs hit 0.875 at an average ask of 0.862.
- Fixture: FX_D1 adjustment −0.0288, FX_D2_D3 −0.0158, FX_D4 −0.0319, FX_R3 −0.0353 (v2; v1 gives 0 on FX_R3).

## Tagger v1 defects and what v2 changes

Each defect was shown by a fixture. `s2_tagger.jq` was left as it was; the fixes are in `s2_tagger_v2.jq`.

1. Team code. `NENHARRY1` in game `NENYJ` parsed as team `NEN`, so the pair with the New England quarterback floor was missed (FX_R3). v2 splits the game code against a fixed list of Kalshi codes.
2. Rung. A 2+ passing-touchdown leg was classed as the 1+ floor and judged against the 1+ band (FX_R3). v2 class `QB_PASS_TD_FLOOR_2PLUS`, note `R3_RUNG_NOT_1PLUS`.
3. Side. A NO side on a passing-touchdown market was classed as the floor and added to the YES leg's slate dollars: 3 tickets, $15, share 0.6 in v1 against 2, $12.50, 0.5 in v2 (FX_R3 with FX_BIG). v2 class `QB_PASS_TD_NO`; slate rows are keyed by ticker and side.
4. Float boundary. Ask 0.83 against band 0.80 printed a gap of 0.03 but did not get `R3_ASK_ABOVE_BAND` (FX_R3). v2 tests the rounded gap.
5. Zero slate dollars: division error (FX_DRY). v2 writes a null share and `NO_SLATE_DOLLARS`.
6. Null ask: subtraction and multiplication errors (FX_NULLASK). v2 writes `ASK_MISSING`, `PAIR_ASK_MISSING` and leaves the pair out of the adjustment.
7. The slate date was written into the program. v2 reads `slate_date` from the receipts.
8. A NO-touchdown player with no position row was dropped from the D1 count without a trace. v2 counts it as `pairs.D1_pos_unknown` with flag `D1_POSITION_UNKNOWN`.

On the Dec 27 receipts v2 changes nothing of substance: 230 rows each, and no row differs once `schema`, the new slate `side` field and `pairs.D1_pos_unknown` are set aside.

## Traps

- `y` in `R/CLA-134_scripts/tdpred.jsonl` is a touchdown COUNT (0 to 5), not a flag. Convert with `if .y >= 1 then 1 else 0 end`.
- `td_shadow.implied_team_total` is null on some rows of the CLA-224 shadow file. s1 keeps only rows where it is present.
- `.market` is null on shadow rows without a quote; reading its fields or keys without a guard errors.
- `research/loss_autopsy/legs_all.jsonl` repeats a leg once per ticket and holds two KXNFLTD rows with a null ask.
- `R/CLA-073_scripts/nfl.jsonl` has no unplayed 2026 games with lines. Week 16 implied totals came from the CLA-224 shadow file.
- `research/freebuff_runs/dabble_hedge_legs.csv` does not exist; graded Dabble legs are in `R/CLA-055_scripts/legs_graded.jsonl`.
- jq sorts null below every number. A context row with a null `p8` would get `R3_PASS_TD_GAPS`. The 20-row week 16 table has no null `p8`, `rsh` or `p_band`.
- The Python port rounds with half-away-from-zero to match jq; Python's own `round` would not.
