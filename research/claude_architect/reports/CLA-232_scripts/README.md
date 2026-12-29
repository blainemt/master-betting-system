# CLA-232 scripts: opponent corner and above-the-break three allowance (NBA-05), shadow prototype

Run from the repo root. Everything here reads JSON and CSV under `data/` and other reports' extracts, and writes only into this folder. No SQLite database, parquet file or network source was opened.

## What ran and what did not

`python3` and `jq -f` are refused in the worker session.

| File | Executed here? | How |
|---|---|---|
| `stage_a_zone_counts.jq`, `stage_b_asof_state.jq`, `stage_c_shadow.jq`, `stage_d_leg_flags.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-flowed over several lines by hand. The files themselves were never run with `jq -f`. To run one, join its lines and paste the body inside single quotes (no apostrophes, no comments). |
| `tests/assertions.jq` | Yes, inline: 32 of 32 pass | same |
| `zone3_allowance.py`, `test_zone3_allowance.py` | **No** | Port of the four stages plus a row validator and 28 unittest cases. Run `python3 zone3_allowance.py --selftest` and `python3 -m unittest test_zone3_allowance -v` first; both compare against the jq outputs in `tests/`. |

One difference between the saved stage C file and the real-data run: the saved file selects `has("tg") and .tg == 1 and has("f")`, the real-data run used `has("tg") and .tg == 1`. Every stage B row has `f`, so the output is the same; the extra test lets the fixture input file (which also holds raw targets) be passed alongside.

`R=research/claude_architect/reports`, `OUT=$R/CLA-232_scripts` (type the paths out; shell variables are refused in the runner).

## Run order

```
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_zone_counts.jq>' > $OUT/stage_a_games.jsonl
cat data/raw/nba_v2/scoreboard/2026-1*.json | jq -s -c '[.[] | .events[]? | select(.season.type == 2) | {sc: 1, id, dt: .date, tm: [.competitions[0].competitors[].team.abbreviation]}] | unique_by(.id) | .[]' > $OUT/sched.jsonl
cat data/raw/nba_v2/scoreboard/2026-12-27.json data/predictions/nba_2026-12-27.json | jq -c -n '<slate target builder, below>' > $OUT/targets_slate_2026-12-27.jsonl
cat $OUT/stage_a_games.jsonl $OUT/sched.jsonl $OUT/targets_slate_2026-12-27.jsonl $OUT/targets_legs.jsonl $OUT/targets_parity.jsonl $OUT/targets_placed.jsonl | jq -s -c '<stage_b_asof_state.jq>' > $OUT/stage_b_asof.jsonl
cat $OUT/stage_b_asof.jsonl $OUT/vendor_def_2026-12-26.jsonl | jq -s -c '<stage_c_shadow.jq>' > $OUT/shadow_nba05_2026-12-27.jsonl
grep -h "KXNBA3PT-26DEC27" research/forward_tracker/log.jsonl > $OUT/trk_3pt_2026-12-27.jsonl
cat $OUT/shadow_nba05_2026-12-27.jsonl $OUT/trk_3pt_2026-12-27.jsonl | jq -s -c '<stage_d_leg_flags.jq>' > $OUT/shadow_legs_nba05_2026-12-27.jsonl
```

Stage A over 344 summaries takes under a minute; stages B to D a few seconds each.

Slate target builder (dispatches on a field only one input has):

```
reduce inputs as $r ({ev: {}, pl: [], meta: null}; if ($r | has("events")) then reduce $r.events[] as $e (.; ($e.competitions[0].competitors | map({ab: .team.abbreviation, ha: .homeAway})) as $c | .ev[$e.id] = {tip: $e.date, teams: $c}) else .meta = {generated: $r.generated, injuries_asof: $r.injuries_asof} | .pl = ($r.players | to_entries | map(.value | {id: .athlete_id, nm: .display, t: .team, g: .event_id, inj: .injury_effective_status, pm: .projected_minutes})) end) | . as $S | $S.pl[] | . as $p | ($S.ev[$p.g]) as $e | select($e != null) | ($e.teams | map(.ab)) as $abs | {tg: 1, g: $p.g, dt: $e.tip, slate: (((($e.tip | .[0:16]) + ":00Z" | fromdateiso8601) - 36000) | todate | .[0:10]), id: ($p.id | tostring), nm: $p.nm, t: $p.t, opp: ($abs | map(select(. != $p.t)) | .[0]), ha: ($e.teams | map(select(.ab == $p.t)) | .[0].ha), inj: $p.inj, pm: $p.pm, fg: $S.meta.generated, inj_asof: $S.meta.injuries_asof}
```

Vendor rows (`grep -h ""` because the CSV has no trailing newline): columns 14, 16, 18 (0-indexed) of `league_defense_shooting_frequency_12_26_2026.csv` as `c3f`, `nc3f`, `a3f`, the `Average` row as `lg_*`, and a 30-entry city-to-ESPN-code map (`LA Clippers` LAC, `LA Lakers` LAL, `Golden State` GS, `New York` NY, `San Antonio` SA, `New Orleans` NO, `Utah` UTAH, `Washington` WSH).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_games.jsonl` | 344 | Stage A. Per game: team and player corner, above-the-break and heave attempts and makes, with box lines. Byte-identical to `CLA-142_scripts/g142.jsonl` (`cmp` passes) |
| `sched.jsonl` | 482 | Regular-season schedule from the scoreboard files: `sc: 1`, event `id`, `dt` tip (UTC), `tm` two ESPN codes |
| `targets_slate_2026-12-27.jsonl` | 424 | `tg: 1`. One row per forecast player on the Dec 27 slate (12 games) |
| `targets_legs.jsonl` | 1,356 | `tg: 2`. One row per (date, player, opponent) behind the tracked threes and points legs of `CLA-147_scripts/legs147x.jsonl` |
| `targets_parity.jsonl` | 3,965 | `tg: 3`. One row per player-game row of `CLA-142_scripts/feat142.jsonl` |
| `targets_placed.jsonl` | 1,391 | `tg: 4`. One row per (date, Kalshi player segment) behind the settled threes and points contracts of `CLA-057_scripts/dataset_a_dedup.jsonl` |
| `targets_dabble.jsonl` | 195 | `tg: 5`. One row per (slate, player) behind graded Dabble threes and points legs of `CLA-088_scripts/legs_u.jsonl` |
| `stage_b_asof.jsonl` | 7,136 | Stage B rows for `tg` 1 to 4: `P` player window sums, `OD` opponent defence sums (all earlier games) + `last`, `OD10` last ten, `TD` own defence, `L` league sums, `f` derived features |
| `stage_b_dabble.jsonl` | 195 | Stage B rows for the Dabble targets |
| `vendor_def_2026-12-26.jsonl` | 30 | `vd: 1`. Cleaning the Glass defence shooting frequency, one row per team, with the league row repeated |
| `shadow_nba05_2026-12-27.jsonl` | 436 | Stage C. Schema `cla232.nba05.v1`: 424 player rows + 12 game rows |
| `trk_3pt_2026-12-27.jsonl` | 303 | Forward-tracker rows for today's plain threes legs (one 6:08 AM PT slot) |
| `shadow_legs_nba05_2026-12-27.jsonl` | 303 | Stage D. Schema `cla232.nba05.leg.v1`: one row per tracked leg with zone class and the H1 flag |
| `legs232.jsonl` | 8,997 | Leg panel: 6,890 tracked plain legs (`src: "trk"`, with `in142` = leg was in the CLA-142 join) and 2,107 settled placed contracts (`src: "plc"`), each with `st`, `lz`, `lz10`, `lfl`, `cs`, `mu3`, `a3`, `pmin`, `d_opp`, `d_pl`, `miss`, `nopp` |
| `tests/fixture_summary.json` | 1 game | Synthetic ESPN summary, 14 plays, one per classification branch |
| `tests/fixture_stage_b_inputs.jsonl` | 89 | 36 synthetic games, 39 schedule rows (3 phantom), 11 targets, 3 vendor rows |
| `tests/fixture_truncated.jsonl` | | Same with every game from Nov 10 on removed (leak canary input) |
| `tests/expected_stage_a.jsonl`, `expected_stage_b.jsonl`, `expected_stage_b_truncated.jsonl`, `expected_stage_c.jsonl` | 1, 11, 11, 9 | jq outputs on the fixtures; the goldens the Python tests compare against |

`f` keys in stage B: `cs` shrunk corner share; `ix`, `ix10` index blocks (`c3f`, `ab3f`, `idx_corner`, `idx_atb`, `idx_flat`, `dev3`) on all earlier games and on the last ten; `lz`, `lz10` log zone index; `own_dev3`, `game_xtf`; `mu3`, `a3`, `pmin` window means; `dep` share of points from threes; `d_opp`, `d_pl` days since the last game on disk; `miss_opp`, `miss_team`, `sched_opp` schedule counts.

## Golden values (real data)

| Check | Value |
|---|---|
| Stage A vs `g142.jsonl` | identical, 344 rows |
| Stage B sums vs `feat142.jsonl` (opponent block, last-ten block, league block, player window, window length, games played) | 3,965 of 3,965 on each |
| Scheduled regular-season games before Dec 27 / on disk | 466 / 344 |
| Shadow rows / games / keys per player row / feature keys | 436 / 12 / 32 / 37 |
| Player status counts | OK 18, OK_STALE 305, THIN_SAMPLE 69, NO_HISTORY 32 |
| Player flag counts | ZONE_HI 85, ZONE_LO 72, H1_PLAYER 57 (50 not listed out), H2_GAME 112, CORNER_SPECIALIST 48, TWIN_VENDOR_SPLIT 3, STALE_OPP_WINDOW 354, STALE_PLAYER_WINDOW 353, INCOMPLETE_OPP_WINDOW 301, TEAM_CHANGED 2, LISTED_OUT 72 |
| Game flags | H2_GAME 4 (OKCHOU, BKNNYK, MILORL, INDDEN), STALE_DEF_WINDOW 11 |
| Twin vs vendor on today's 24 opponents | r 0.938 flat index, 0.981 corner, 0.893 above the break; log zone index r 0.941 over 323 eligible players |
| Leg rows / joined / H1-flagged | 303 / 290 / 3 |
| Tracked legs joined with 8+ games on both sides | 6,677 of 6,890 (CLA-142 joined 5,377) |

## Scoring helpers (input `legs232.jsonl`, `jq -s -c`)

```
def zc: if .lz >= 0.03 then "HI" elif .lz <= (0 - 0.03) then "LO" else "MID" end;
def cs(f; kf): length as $n | ((map(f) | add) / $n) as $m | (group_by(kf) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | {m: $m, se: (if $C > 1 then ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end), C: $C};
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp));
def wf(fl): . as $A | (map(.sd) | unique) as $D | [range(0; ($D | length)) as $i | ($A | map(select(.sd < $D[$i] and fl))) as $tr | (if ($tr | length) >= 20 then ((((($tr | map(.hit) | add) + 2) / (($tr | length) + 4)) | lg) - (($tr | map(.ask) | add / length) | lg)) else 0 end) as $sh | $A[] | select(.sd == $D[$i]) | . as $l | select(fl) | {sd: $l.sd, ntr: ($tr | length), sh: $sh, hit: $l.hit, ask: $l.ask, p: ((($l.ask | lg) + $sh) | sg)}];
```

Filters used in the report: eligible = `.st == "OK" and .ask != null`; tracked legs also need `(.ask - .bid) < 0.05`; placed legs have no bid, so no width filter; cluster key for placed legs is the ticker event segment (`.tk | split("-")[1]`), for tracked legs the date. `wf(fl)` scores only rows with `ntr >= 20`. The box-panel pass reads `CLA-142_scripts/oof142.jsonl`, `st == "tpm"`, with `lz = .f.zone * 0.07`.

## Traps met

- The summary folder holds 344 of 466 scheduled games: nothing for Nov 18 to Nov 30 (93 games), nothing for Dec 22, 23 and 26 (26 games), and 2 of 5 for Dec 25. A date-based stage B still produces rows for those slates, built on older games; the row says so (`opp_games_missing`, `STALE_*`, `INCOMPLETE_OPP_WINDOW`).
- `null <= number` is true in jq, so `ZONE_LO` needs an explicit null test.
- `first(range(2; 15) | select(...))` yields nothing if no rung qualifies, which would drop the whole row; that needs a made-threes mean near 10, which no player has. The Python port returns `None` instead.
- `dataset_a_dedup.jsonl` has 48 plain threes YES contracts with a null ask; two protected threes tickers did not fit the ticker pattern and were dropped.
- The tracker log for Dec 27 has plain `KXNBA3PT` rows only (303), no `KXNBA3PTPROT` rows, so the leg file records `prot_ask: null`.
- Target `nm` is kept as given ("ED ECHO" in the fixture), so join stage B leg targets on the normalized name.
- Dabble `team` is not always one of the event's two teams; those legs are skipped (the builder keeps a leg only when `team` is in the scheduled event).
