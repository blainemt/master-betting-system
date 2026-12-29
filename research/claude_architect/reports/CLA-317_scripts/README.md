# CLA-317 scripts: leg-selection rules, QB scramble rate vs man coverage

Written 2026-12-27 (PT). Research only. Report: `../cla-317_leg_selection_rules_qb_scramble_rate_vs_man_coverage.md`.

The runner refused `python3`, `duckdb` and `jq -f`, so every number came from a single-line `jq` program pasted inline in single quotes. Each `sNN_*.jq` file below holds one program body (no trailing newline, no apostrophes). The command lines show the inputs, flags and output; replace `"$(cat X.jq)"` with the pasted body inside the runner, or use `jq -f X.jq` outside it.

**What was re-executed after saving:** `ticket_checks.jq` (full ledger and fixtures) and `s20_w16_tagger.jq` (fixtures). The other bodies are transcriptions of the programs as run; they were not re-run from the saved files. `s13` and `s18` each join two programs that were run as separate calls.

Paths: `S=research/claude_architect/reports/CLA-317_scripts`, `R=research/claude_architect/reports`. Run from the repo root.

## Programs, in the order run

| # | Purpose | Command | Output |
|---|---|---|---|
| s01 | Team-game scramble context: expected starter, his as-of `sr8`, bucket from earlier-season cuts | `cat $R/CLA-312_scripts/ctx.json $R/CLA-222_scripts/feat_asof.jsonl \| jq -c -n "$(cat $S/s01_sctx.jq)"` | `sctx.json` |
| s02 | Receiver floors by scramble bucket, one leg per player-game (yards rung preferred), floors 0.80 / 0.85 / 0.90 | `cat $S/sctx.json $R/CLA-312_scripts/fl_all.jsonl \| jq -c -n "$(cat $S/s02_recv_floor_by_bucket.jq)"` | `res_recv_floor_by_bucket.jsonl` |
| s03 | Quarterback passing floors by scramble bucket | `cat $S/sctx.json $R/CLA-312_scripts/ql.jsonl \| jq -c -n "$(cat $S/s03_qbpass_floor_by_bucket.jq)"` | `res_qbpass_floor_by_bucket.jsonl` |
| s04 | Quarterback rushing leg table from the CLA-132 walk-forward ladder: tightest floor, tightest NO ceiling, every rung | `cat $S/sctx.json $R/CLA-132_scripts/wf2.jsonl \| jq -c -n "$(cat $S/s04_qr_legs.jq)"` | `qr_legs.jsonl` |
| s05 | Rushing floors and ceilings by bucket, defence index, rung, period (expected starters only) | `jq -s -c "$(cat $S/s05_qbrush_cells.jq)" $S/qr_legs.jsonl` | `res_qbrush_cells.jsonl` (177 cells) |
| s06 | Unified leg table: rushing legs, passing floors, receiver floors, game tails | `grep -v '"ty":"rung"' $S/qr_legs.jsonl \| cat $R/CLA-081_scripts/gm.jsonl - $R/CLA-312_scripts/ql.jsonl $R/CLA-312_scripts/fl_all.jsonl \| jq -c -n "$(cat $S/s06_legs_u.jq)"` | `legs_u.jsonl` |
| s07 | Expected starter sits or leaves early, by bucket | `cat $S/sctx.json $R/CLA-132_scripts/qg.jsonl \| jq -c -n "$(cat $S/s07_exit_risk.jq)"` | printed |
| s08 | Pair dependence map (25 cells) | `jq -s -c "$(cat $S/s08_pair_corr.jq)" $S/legs_u.jsonl` | `res_pair_corr.jsonl` |
| s09 | Stability of rushing floor x own receiver floor (period, rung pair, top tenth, 8 quarterbacks, season) | `jq -s -c "$(cat $S/s09_pair_stability.jq)" $S/legs_u.jsonl` | printed |
| s10 | Right-tail rushing rungs (40+) by bucket and defence index, base vs scramble-term Brier | `jq -s -c "$(cat $S/s10_right_tail.jq)" $S/qr_legs.jsonl` | printed |
| s11 | Game tails by number of high-scramble starters; 2025-26 receiver shortfall by quarterback | `cat $S/sctx.json $S/legs_u.jsonl \| jq -c -n "$(cat $S/s11_tails_by_scramble_and_recv_by_qb.jq)"` | printed |
| s12 | Total dispersion around the closing total by scramble group (exclusive groups) | `cat $S/sctx.json $R/CLA-081_scripts/gm.jsonl \| jq -c -n "$(cat $S/s12_total_dispersion.jq)"` | printed |
| s13 | Week 16 Kalshi rushing ladder inventory, then frozen ladder vs mid by rung group (two calls joined) | `jq -s -c "$(cat $S/s13_kx16_inventory_and_ladder_vs_mid.jq)" $R/CLA-132_scripts/kx16_qb_scored.jsonl` | printed |
| s14 | Defence man-rate context: prior season, as-of in season, same game | `jq -s -c "$(cat $S/s14_mctx.jq)" $S/man_def_game.jsonl` | `mctx.json` |
| s14b | Level, spread, year-to-year persistence, top and bottom defences | `jq -c "$(cat $S/s14b_mctx_summary.jq)" $S/mctx.json` | printed |
| s15 | Leg cells by opposing-defence man tercile, crossed with scramble bucket | `cat $S/mctx.json $S/sctx.json $S/legs_u.jsonl \| jq -c -n "$(cat $S/s15_man_cells.jq)"` | `res_man_cells.jsonl` (253 cells) |
| s16 | Realised scrambles vs expected by man tercile and same-game man share | `cat $S/mctx.json $R/CLA-222_scripts/feat_asof.jsonl \| jq -c -n "$(cat $S/s16_scrambles_vs_expected_by_man.jq)"` | printed |
| s17 | Score tests (scramble x man, man alone) and right-tail cells by man tercile | `grep '"ty":"rung"' $S/qr_legs.jsonl \| cat $S/mctx.json - \| jq -c -n "$(cat $S/s17_score_tests.jq)"` | printed |
| s18 | Ledger rushing legs by ticker, then tickets holding a quarterback rushing leg (two calls joined) | `jq -s -c "$(cat $S/s18_ledger_qb_rush_listings.jq)" $R/CLA-312_scripts/led_nfl.jsonl` | printed |
| s20 | Week 16 shadow tagger | `cat $S/mctx.json $S/sctx.json $R/CLA-222_scripts/shadow_nfl06_2026w16.jsonl \| jq -c -n "$(cat $S/s20_w16_tagger.jq)"` | `shadow_cla317_2026w16.jsonl` (350 rows) |
| s20b | Tagger summary | `jq -s -c "$(cat $S/s20b_w16_summary.jq)" $S/shadow_cla317_2026w16.jsonl` | printed |
| tc | Ticket-level rule checker | `jq -s -c "$(cat $S/ticket_checks.jq)" $R/CLA-312_scripts/led_nfl.jsonl` | `ticket_checks_ledger.jsonl` (48 tickets) |

Short programs not saved as files:

```
jq -c '.cuts, ([.ctx[]] | group_by(.s) | map({s: .[0].s, n: length, low: (map(select(.sbk=="low"))|length), mid: (map(select(.sbk=="mid"))|length), high: (map(select(.sbk=="high"))|length), nohist: (map(select(.sbk=="nohist"))|length), top10: (map(.top10)|add), stale: (map(select(.ssrc=="stale"))|length), okn: (map(.ok)|add)}))' $S/sctx.json
```

```
jq -s -c 'group_by(.ty+"|"+(.T|tostring)) | map({k:(.[0].ty+"|"+(.[0].T|tostring)), n:length, eq:(map(.eq)|add), part:(map(.part)|add), seasons:(map(.s)|unique), ks:(map(.k)|unique)})' $S/qr_legs.jsonl
```

```
jq -s -c 'group_by(.f) | map({f:.[0].f, n:length, hit:((map(.y)|add)/length*1000|round/10), mp:((map(.p)|add)/length*1000|round/10)})' $S/legs_u.jsonl
```

```
cat $S/mctx.json $R/CLA-222_scripts/feat_asof.jsonl | jq -c -n 'input as $M | inputs | select(.s==2026 and (.nm|test("Mahomes|DeVito|Josh Allen|Darnold|Lamar Jackson|Jalen Hurts|Justin Fields|Jayden Daniels")) and (.w >= 15)) | {nm, tm, opp, w, up, sr8:(.sr8*1000|round/1000), zs:(.zs*100|round/100), ry8, zo:(if .zo then (.zo*100|round/100) else null end), opp_man_prev_z:(($M.prev["2026|"+.opp] // {}).z // null | if . then (.*100|round/100) else null end), opp_man_prev_rate:(($M.prev["2026|"+.opp] // {}).rate // null | if . then (.*1000|round/1000) else null end)}'
```

The man/zone decode (`man_def_game.jsonl`, `man_decode_check.json`, `_cols_*.json`) was done by a helper with the od + jq snappy decoder from `$R/CLA-225_scripts/README_decode.md`; its method line is in `man_decode_check.json`.

## Ticket checker replay (48 ledger tickets, six with a quarterback rushing leg)

| Rule | Tickets flagged | Of those, won |
|---|---:|---:|
| S1_PROT_YES | 1 | 0 |
| V2_BAND | 0 | 0 |
| V3A_CEILING_UNDER_50 | 5 | 2 |
| V5_RUSH_FLOOR_WITH_OWN_RECEIVER | 1 | 0 |
| V6_RUSH_FLOOR_WITH_NO_OVER | 0 | 0 |
| V7_IN_GAME | 1 | 0 |
| E1_ONE_RUSH_LEG_PER_QB | 0 | 0 |
| E3_ONE_NO_CEILING_PER_TICKET | 2 | 0 |

The six tickets are the combo tails MM4QD2JQL, 4TEI6JE5J, STEJPPM3N, N5BBAM5LS, MZNGRATHN, E2I2NMAUR; every one trips at least one rule. The two winners (MZNGRATHN, E2I2NMAUR) trip only V3A, on Darnold 20+ rushing yards NO, which hit.

## Tests

| File | Content |
|---|---|
| `tests/fixture_rows.jsonl` | 16 rows: 15 real Week 16 rows and 1 synthetic row (`synthetic: true`, priced protected ticker, mid 0.91, fresh quote) |
| `tests/expected_rows.jsonl` | The tagger run inline on those rows with the real `mctx.json` and `sctx.json`. Every flag appears at least once; four rows pass |
| `tests/fixture_tickets.jsonl` | 141 leg rows: all NFL legs of the six real tickets (slim fields) plus two synthetic tickets (`SYN-V2BAND`, `SYN-V5V6`) |
| `tests/expected_tickets.jsonl` | 8 ticket rows. The six real ones are byte-identical to their rows in `ticket_checks_ledger.jsonl` |
| `cla317_qb_scramble_rules.py`, `test_cla317_qb_scramble_rules.py` | Python port and unittest file. **Not executed in this runner** |

## Field guide

- `sctx.json`: `{cuts, ctx}`. `cuts[season]` = `c1`, `c2` (tercile cuts), `c8`, `c9` (80th, 90th percentile) of `sr8` over full starts in earlier seasons. `ctx["game_id|team"]` = `eqb`/`eqn` expected starter (previous game's primary passer, from CLA-312), `ok` 1 if he was the listed starter, `sr8` his as-of scramble rate, `ssrc` (`asof` same-week row, `stale` an earlier row, `none`), `sbk` (`low`, `mid`, `high`, `nohist`), `top10`, `top20`, `zo` defence scramble index z, `a_scr`/`a_ry`/`a_pid` the actual full starter's realised scrambles, rushing yards and id.
- `mctx.json`: `prev["season|def"]` = that defence's regular-season man rate in the previous season, `z` within that season, `lab` labelled plays. `asof["season|week|def"]` = man rate over the defence's earlier games that season (4+ games, 20+ defences), `z` across defences that week. `game["game_id|offence"]` = same-game `gm_man`, `gm_zone`, `def`. `season_stats[season]` = mean and SD of defence man rates.
- `qr_legs.jsonl`: one row per quarterback-game leg. `ty` `fl` (tightest rung with `p0` at or above `T`), `ce` (lowest rung with NO probability at or above `T`; `p` and `y` are NO-side), `rung` (every rung, YES-side, with `p3`). `eq` 1 = the quarterback is the expected starter. `part` 1 = partial game. `sbk`, `top10` from his own `zs`. `zo` defence scramble index z, `fav` spread.
- `legs_u.jsonl`: `f` family (`qrfl80/85/90`, `qrce80/85/90`, `qpf`, `rcf80/85/90`, `no14`, `no17`, `yes14`, `yes17`), `g`, `tm`, `pid`, `wk` (season x 100 + week), `p`, `y`. Tail rows have `tm` and `pid` set to `-`. Rushing rows are expected starters only.
- `man_def_game.jsonl`: one row per game x possession team: `off`, `def`, `n_man`, `n_zone`, `n_other` (unlabelled, about half of plays; labels sit on pass plays), `s`, `w` (1 to 22).
- `shadow_cla317_2026w16.jsonl`: schema `cla317.qb_scramble_rules.v1`. One row per quarterback x rung x side from the Dec 26 18:20Z snapshot. `p_leg` = tight-quote mid for that side, `p_ladder` = frozen ladder for that side, `rule_flags`, `n_blocking` (flags other than the standing-order and stale-quote markers), `would_pass_rules`, `needs_blaine` (true for every NO row), `p_shift` 0, `action` NONE.
- `ticket_checks_ledger.jsonl`: `combo` tail, `slate_date`, `won`, `pnl`, `n_legs`, `n_qb_rush`, `qb_rush_legs`, `checks` (`rule`, `status`, `detail`), `would_change`.

## Traps and desk-check findings

1. **All-hit cells give a misleading cluster z.** `qrfl90|prev|manL` is 24 of 24 with z 4.22; the exact chance of 24 hits at 91.5% a leg is about 12%.
2. **Man share level differs by season** (0.42, 0.49, 0.32 of labelled plays), so rank defences within a season; never compare raw rates across seasons.
3. **NO-side rows of the CLA-222 shadow file carry side-specific `mid`, `ask` and `p_base`** (already 1 minus the YES value).
4. **`eq == 1` means the leg's quarterback is the expected starter.** Rows with `eq == 0` are outcome-selected starts.
5. **In-game count.** The per-ticker listing in s18 takes the minimum `lead_h` across tickets. Mahomes 15+ NO was in game on one ticket only (4TEI6JE5J, both of its rushing legs at -0.05 h); on MM4QD2JQL it went in 0.09 h before kickoff.
6. **`lead_h` is null on the Dec 25 rows** (date-only timestamps), so V7 cannot judge the Allen and Darnold legs and passes them.
7. **The tagger does not block on `Q_STALE`.** The four NO rows that pass rest on quotes 19.4 hours old; read them as "would pass on that snapshot".
8. **V3B passes when the man tercile is unknown.** All 20 Week 16 team pairs had a label, so nothing was affected.
9. **The tagger has no kickoff guard of its own.** It relies on the CLA-222 input being pre-kickoff (quote time Dec 26 18:20Z).
10. **`H0` means two things.** In s11 it is every game with no high-scramble starter (527, includes two-low games); in s12 the groups are exclusive (428).
11. **`nothigh` includes no-history starters** in s02 and s15; in s07 it excludes them.
12. `sctx.json` has no cuts for 2020; all 533 rows that season are `nohist`, and no panel uses them.
13. s04 rebuilds `sr8` from `zs` (0.0507 + 0.0214 x zs) for the bucket; agreement with the `sctx.json` bucket at the cut points was not checked.
14. Tail legs count an exact tie with close plus or minus 14 or 17 as a hit on both sides.
15. The checker's S1 covers quarterback rushing legs only; unprotected YES receiver legs on the same tickets are outside it. Its V5 matches any YES `KXNFLREC*` leg on the quarterback's team, running backs included.
16. The checker's team-side split of the game segment is a prefix heuristic; it was right on all eight fixture tickets and is not proven for every team-code pair.
