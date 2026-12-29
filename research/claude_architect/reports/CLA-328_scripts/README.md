# CLA-328 scripts: leg-selection rules, drives and paint touches

Written 2026-12-27 (about 4:20 PM PT) by a packaging helper for the CLA-328 report (`../cla-328_leg_selection_rules_drives_and_paint_touches.md`). Research only: nothing here places a bet, edits production code or opens a SQLite database.

## Limits

- **Python never ran.** `python3 -c` is refused in this runner. There is no Python port in this folder.
- **`jq -f` is refused.** Each `.jq` file holds a program body only. To run one, paste the body between single quotes in the wrapper shown below. Every body is one line and holds no single quote.
- All paths below are relative to `/workspace/master-betting/`. `R/` stands for `research/claude_architect/reports/`.
- Results for games on December 27, 2026 or later were not opened. The December 27 receipts are read for pre-bet fields only.
- `d27_ticket_prebet_audit.jsonl` was written by the main thread after this helper started. Its program is not saved here.

## Inputs

| Path | Content |
|---|---|
| `R/CLA-233_scripts/stage_a_pg.jsonl` | 7,578 NBA player-games, 2026-27 (box line plus drive, paint and shooting-foul counts); newest slate on disk is 2026-12-25 |
| `R/CLA-233_scripts/stage_b_asof.jsonl` | Strictly-prior drive, paint and foul-drawing features per player-game |
| `R/CLA-078_scripts/nba_2027_ou.jsonl` | 344 games: stored closing spread (negative = home favoured) and total, final scores |
| `R/CLA-233_scripts/legs233.jsonl` | 13,215 real Kalshi NBA legs, Dec 3–25, with last pre-tip quote, result and as-of features |
| `R/CLA-236_scripts/fwd26_legs.jsonl` | 328 unique graded Dec 26 legs (265 matched to a player) |
| `R/CLA-233_scripts/shadow_nba06_2026-12-27.jsonl` | Shadow feature rows for the Dec 27 slate (schema `cla233.nba06.v1`) |
| `data/real_bets/2026-12-27_D27_*.json` | 28 ticket receipts placed Dec 27 (legs, asks, bids; no results read) |

## Run order

1. `p0_build_panel.jq` builds `panel328.jsonl`. Everything named `a*`, `f1` and `rung_*` reads that file.
2. `a1` to `a6`, `f1`, `rung_safest_vs_tighter` in any order.
3. `f2`, `f3`, `f3b`, `f4` read the leg files directly and do not need the panel (f2 needs none of the `a*` outputs).
4. `stage_tagger.jq` is independent of all of the above.

## Programs, wrappers and outputs

| Program | Wrapper | Output | What it does |
|---|---|---|---|
| `p0_build_panel.jq` | `cat R/CLA-233_scripts/stage_a_pg.jsonl R/CLA-233_scripts/stage_b_asof.jsonl R/CLA-078_scripts/nba_2027_ou.jsonl \| jq -c -n '<body>'` | `panel328.jsonl` (3,200 rows) | One row per player-game with 10+ earlier played games: as-of features and terciles, closing spread and total, final margin and total, and for points, rebounds and assists the as-of 90% rung (`k90`), 80% rung (`k80`) and 10% right-tail rung (`kR`) with outcomes |
| `a1_floor_by_tercile.jq` | `jq -s -c '<body>' panel328.jsonl` | `a1_floor_by_tercile.jsonl` | Hit rate of the as-of 90% rung by stat and by drive, paint and foul-draw tercile; slate-clustered SE; split before and from Dec 3 |
| `a2_walkforward_brier.jq` | `jq -s -c '<body>' panel328.jsonl` | `a2_walkforward_brier.jsonl` | Expanding walk-forward tier tables (shrink 20) scored by Brier against the stat base rate; nine models |
| `a3_pair_independence.jq` | `jq -s -c '<body>' panel328.jsonl` | `a3_pair_independence.jsonl` | Joint miss counts against independence for same-team pairs, opponent pairs and same-player stacks, by driver count |
| `a4_blowout_total_missmode.jq` | `jq -s -c '<body>' panel328.jsonl` | `a4_blowout_total_missmode.jsonl` | Spread sign check; floor hit rate by pre-game spread bucket and side, by realised total minus close, by final margin; share of misses with short minutes |
| `a5_game_script_contrasts.jq` | `jq -s -c '<body>' panel328.jsonl` | `a5_game_script_contrasts.json` | Game-clustered contrasts: won against lost, lost by 20+, favourite against underdog, high and low realised totals |
| `a6_right_tail.jq` | `jq -s -c '<body>' panel328.jsonl` | `a6_right_tail.jsonl` | Exceedance of the as-of 10% rung by stat and tercile |
| `f1_fav5_driver_checks.jq` | `jq -s -c '<body>' panel328.jsonl` | `f1_fav5_driver_checks.jsonl` | The favourite-by-5+ and driver cell by window, stat, starter status and projected minutes, plus two walk-forward tier tables |
| `f2_real_legs_fav5_driver.jq` | `cat R/CLA-233_scripts/stage_a_pg.jsonl R/CLA-078_scripts/nba_2027_ou.jsonl R/CLA-233_scripts/legs233.jsonl \| jq -c -n '<body>'` | `f2_real_legs_fav5_driver.jsonl` | Real YES floors (points, rebounds, assists; quote under 5c wide) against the mid, by favourite status, driver flag and market; quote width |
| `f3_dec26_forward.jq` | `cat R/CLA-233_scripts/stage_a_pg.jsonl R/CLA-236_scripts/fwd26_legs.jsonl \| jq -c -n '<body>'` | `f3_dec26_forward.jsonl` | Dec 26 graded legs by driver, paint and foul-draw flag; features from all on-disk games (through Dec 25) |
| `f3b_dec26_contrasts.jq` | same inputs as f3, `jq -c -n '<body>'` | `f3b_dec26_contrasts.json` | The Dec 26 contrasts with player-clustered SE, and the newest slate on disk |
| `f4_assist_cell_and_minutes_real_legs.jq` | `jq -s -c '<body>' R/CLA-233_scripts/legs233.jsonl` | `f4_assist_cell_and_minutes_real_legs.jsonl` | Assist-floor cell by window; projected-minutes split; driver contrasts against the mid with date-clustered SE |
| `rung_safest_vs_tighter.jq` | `jq -s -c '<body>' panel328.jsonl` | printed only, no file | Safest rung against the next tighter rung on the same player-games |
| `stage_tagger.jq` | `cat R/CLA-233_scripts/shadow_nba06_2026-12-27.jsonl data/real_bets/2026-12-27_D27_*.json \| jq -c -n '<body>'` | `shadow_d27_tickets_all.jsonl` | Shadow rule tagger, schema `cla328.nba06.legrules.v1`: one `row:"leg"` per NBA player leg and one `row:"ticket"` per receipt; every row has `promoted:false`, `action:"NONE"` |

## Notes on the programs as saved

- `f3_dec26_forward.jq`: the field `last_max` is the slate of the last row in file order, not the newest slate. Use `newest_slate_on_disk` from `f3b` (2026-12-25).
- `rung_safest_vs_tighter.jq`: the `by_dt` field in the first output object is a dead placeholder (three nulls). The per-tercile numbers are in the three objects that follow.
- `a4_blowout_total_missmode.jq` and `f1`: the team-side spread is `sp` for the home team and `−sp` for the away team; the sign check in `a4` shows home favourites won 591 of 916 rows.
- Panel legs are conditioned on the player logging a minute (`min > 0`), which is not known before the game.
- Terciles use the cuts frozen in CLA-143: drive 1.94 / 3.08, paint 5.99 / 8.34, foul-draw 1.17 / 1.75 per 36 minutes.

## Fixtures

`fixtures/` holds synthetic inputs for the tagger, its output, an edge run, and `assertions.md`: 29 assertions, 22 PASS and 7 FAIL, with ten defects listed and a one-line fix for each. The tagger was not changed; the December 27 output file was produced by the program exactly as saved.

| File | Content |
|---|---|
| `fixtures/shadow_fixture.jsonl` | 8 invented shadow rows (statuses OK, OK_STALE, THIN_SAMPLE, NO_HISTORY; flags DRIVER_HI, DRIVER_LO, FOULDRAW_HI, PAINT_HI, LISTED_OUT) |
| `fixtures/tickets_fixture.json` | 5 invented receipts, one JSON object per line |
| `fixtures/expected_tagger_output.jsonl` | Tagger output on the two files above: 20 leg rows, 5 ticket rows |
| `fixtures/edge_shadow.jsonl`, `fixtures/edge_tickets.json` | Two-letter team code; a ticket with no quotes; a ticket after it |
| `fixtures/edge_output.jsonl`, `fixtures/edge_stderr.txt` | 3 rows, then the jq error that stops the run |
| `fixtures/assertions.md` | Expectations, observed values, PASS or FAIL, and the defect list |

## Added by the main thread after packaging
- d27_ticket_prebet_audit.jq: cat data/real_bets/2026-12-27_D27_*.json piped to jq -c -n with this body; output d27_ticket_prebet_audit.jsonl (expected misses, fair multiple at mids and asks, filled multiple times product of mids, per ticket and per rung).
- d27_yes_player_exposure.jq: jq -s -c with this body on shadow_d27_tickets_all.jsonl; prints player exposure across the 24 YES-floor tickets (report section 6.1). The per-wave summary and the defect checks in report section 7 were ad hoc one-liners and are not saved.
