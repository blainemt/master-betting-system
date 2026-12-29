# CLA-254 scripts: possession-type shadow prototype (catalog NCAAB-06, extended to the NBA)

Built 2026-12-27. Run from the repo root. Everything reads JSON under `data/` and other reports' extracts and writes only into this folder. No SQLite, parquet or network source was opened; no production file was read or changed.

`python3` and `jq -f` are refused in the worker session. What that means for each file:

| File | Executed here? | How |
|---|---|---|
| `stage_a_nba.jq`, `stage_a_ncaab.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-typed with line breaks. The files themselves were not run. With spaces, tabs and line breaks removed, the text of each of the five files was found inside a command that ran (checked against the session log). To run one, join its lines and paste the body inside single quotes (no apostrophes, no comments). If a file disagrees with a golden output in `tests/`, the golden output is right |
| `tests/gen_fixture_summaries.cmd.txt`, `tests/gen_fixture_stage_b.cmd.txt`, `tests/assertions.cmd.txt` | Yes: 43 of 43 assertions pass | The command lines exactly as they ran, copied out of the session log (not re-typed), absolute paths included. `assertions.cmd.txt` is one chained command that begins by writing the seven fixture legs and ends with the 43 assertions. Paste a line into a shell to re-run it |
| `ptype_shadow.py`, `test_ptype_shadow.py` | **No** | Port of the four stages plus a validator and a reader index. Run `python3 ptype_shadow.py --selftest tests` and `python3 -m unittest test_ptype_shadow -v` first; both compare the port with the jq outputs in `tests/` |

`R=research/claude_architect/reports`, `OUT=$R/CLA-254_scripts` (type the paths out; shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_nba.jsonl` | 688 | Stage A, one row per team per final NBA game (344 games, slates 2026-10-20 to 2026-12-25) |
| `stage_a_ncaab.jsonl` | 5,514 | Stage A, one row per team per final NCAAB game (2,757 games, 2026-11-01 to 2026-12-23) |
| `ctx_ncaab.jsonl` | 2,757 | `{cx: 1, g, d1, lined, spread, ou, ...}` from `CLA-044_scripts/analysis_2027.jsonl`; stage B uses `d1` |
| `targets_nba_dec22_dec24.jsonl` | 36 | Team target rows for the Dec 22 and 23 slates from scoreboards; roster = each player's last team before the slate |
| `targets_nba_dec26_dec27.jsonl` | 40 | Team target rows grouped from `CLA-236_scripts/fwd26_targets.jsonl` and `targets_2026-12-27.jsonl` |
| `targets_ncaab_dec27_dec28.jsonl` | 80 | Team target rows from `data/cbb/scoreboard_20261227.json` and `_20261228.json` |
| `stage_b_asof.jsonl` | 5,296 | Stage B: 5,140 history rows (each with its own strictly-earlier features) + 156 targets |
| `shadow_ptype_all_targets.jsonl` | 1,251 | Stage C on every target slate. Schema `cla254.ptype.v1` |
| `shadow_ptype_2026-12-27_28.jsonl` | 528 | The same, tonight and tomorrow only |
| `pm_legs_unseen.jsonl` | 2,168 | Graded legs in stage D input form: 1,903 tracked (Dec 22 and 23, quote under 5 cents wide) + 265 placed (Dec 26) |
| `postmortem_ptype_unseen_dec22_23_26.jsonl` | 2,168 | Stage D output. Schema `cla254.ptype.pm.v1` |
| `legs254.jsonl` | 13,215 | Every leg of `CLA-053_scripts/nba_panel_box.jsonl`; `mt` true on 12,596 with centred features `x`, `ppg`, `pg`; `ho` true on the 2,084 from target-slate rows (Dec 22 and 23) |
| `fwd26_254.jsonl` | 265 | Dec 26 placed legs with features as of Dec 25 |
| `prot254.jsonl` | 376 | `CLA-102_scripts/prot_yes_joined.jsonl` with features (349 matched) |
| `dabble254.jsonl` | 476 | Graded NBA legs of `CLA-088_scripts/legs_u.jsonl` with features (260 matched) |
| `res_wf_nba.jsonl` | 6 | Report 7.2: per group, baseline calibration and ten feature tests (`sz` score z, `bos` one-step slope per SD, `wf_d` walk-forward Brier change against the mid, `wf_z`) |
| `res_flags_nba.jsonl` | 4 | Report 7.3: nine flag cells per group |
| `res_robust_nba.jsonl` | 4 | Report 7.3 robustness: one leg per player-game, weeks, markets, expanding shift rule |
| `res_holdout_dec22_23.json` | 1 | Report 7.4, mid-based cells on the held-back slates |
| `tests/fixture_summaries.jsonl`, `fixture_summary_nba.json`, `fixture_summary_ncaab.json` | 2 games | Synthetic ESPN summaries (300 and 160 plays) |
| `tests/fixture_stage_b_in.jsonl` | 50 | Synthetic league: 26 NBA and 11 NCAAB history rows, 6 context rows, 7 targets |
| `tests/fixture_pm_legs.jsonl` | 7 | One graded leg per tagger branch |
| `tests/out_stage_a_nba.jsonl`, `out_stage_a_ncaab.jsonl`, `out_stage_b.jsonl`, `out_stage_c.jsonl`, `out_stage_d.jsonl` | 2, 2, 42, 12, 7 | jq outputs on the fixtures: the goldens the Python tests compare against. `out_stage_c.jsonl` has `written_utc` removed |

### Stage A row

`sport`, `g` ESPN event id, `dt` tip (UTC), `slate` (tip minus 10 h), `k` / `ok` join keys (abbreviation for NBA, ESPN team id for NCAAB), `ab`, `oab`, `ha`, `sc`, `osc`; `c` and `oc`: `{TYPE: [possessions, points]}` for the team and its opponent; `pl` (NBA): `{id, nm, pts, fga, tp, tf, ep, ef, lp, lf}` = points and field-goal attempts in all, transition (`TS`+`TD`), early (`EM`+`HE`) and late-clock (`HL`) possessions.

Types: `TS` steal start, first action within `w1`; `TD` defensive-rebound start within `w1`; `EM` after a make within `w1`; `HE` other start within `w1`; `HM` first action in (`w1`, `w2`]; `HL` after `w2`; `U` no first action. `w1`, `w2` = 8, 16 s (NBA) and 10, 20 s (NCAAB).

### Stage B row

Game fields as above plus `tg` (1 = target), `L` league rates, `LP` league player shares, `f` / `of` team and opponent as-of rates (null under 4 games), `m` / `om` matchup features for the team and for the opponent, `act` realised sums (history rows), `pl[]`: `{id, nm, inj, pm, a: {g, ldt, ppg, tppg, trp, lcp, trf} or null, act}`.

## Run order

```
cat data/raw/nba_v2/summary/4019*.json | jq -c '<stage_a_nba.jq>' > $OUT/stage_a_nba.jsonl
cat data/cbb/summaries/*.json | jq -c '<stage_a_ncaab.jq>' > $OUT/stage_a_ncaab.jsonl          (background, about two minutes)
jq -c '{cx: 1, g: .id, d1: .d1, lined: .lined, spread: .spread, ou: .ou, neutral: .neutral, sh: .sh, sa: .sa, h_id: .h_id}' $R/CLA-044_scripts/analysis_2027.jsonl > $OUT/ctx_ncaab.jsonl
(target builders: see below)
cat $OUT/stage_a_nba.jsonl $OUT/stage_a_ncaab.jsonl $OUT/targets_*.jsonl $OUT/ctx_ncaab.jsonl | jq -s -c '<stage_b_asof.jq>' > $OUT/stage_b_asof.jsonl    (background, about a minute)
jq -c '<stage_c_shadow.jq>' $OUT/stage_b_asof.jsonl > $OUT/shadow_ptype_all_targets.jsonl
cat $OUT/shadow_ptype_all_targets.jsonl $OUT/pm_legs_unseen.jsonl | jq -c -n '<stage_d_postmortem.jq>' > $OUT/postmortem_ptype_unseen_dec22_23_26.jsonl
cat $OUT/tests/out_stage_a_nba.jsonl $OUT/tests/out_stage_a_ncaab.jsonl $OUT/tests/out_stage_b.jsonl $OUT/tests/out_stage_c.jsonl $OUT/tests/out_stage_d.jsonl | jq -s -c '<the assertion program: the last jq program in tests/assertions.cmd.txt>'
```

Wait for a background stage to finish before the next one reads its file.

Target builders:

- NBA from existing player targets: `cat <player target files> | jq -s -c 'group_by([.slate, .g, .t]) | map({tg: 1, sport: "nba", g: .[0].g, dt: .[0].dt, slate: .[0].slate, k: .[0].t, ok: .[0].opp, ab: .[0].t, oab: .[0].opp, ha: .[0].ha, pl: map({id, nm, inj, pm})}) | .[]'`
- NBA from scoreboards (no forecast file): read `events[]` for game id, tip and the two abbreviations; list each team's players as those whose latest stage A row **before the slate** was with that team.
- NCAAB: `events[]` with `status.type.name == "STATUS_SCHEDULED"`, two rows per game, `k` = ESPN team id, `pl: []`.

## Golden values (real data)

| Check | Value |
|---|---|
| NBA stage A rows / games / slates / possessions | 688 / 344 / 49 / 68,207 |
| NBA rebuilt points equal the final score | 688 of 688 |
| NBA possessions, 8 s transition count, transition points equal `CLA-163_scripts/nba_tg.jsonl` | 688 / 688 / 688 (10,822 transition possessions) |
| NBA type counts TS, TD, EM, HE, HM, HL, U | 4,164 / 6,658 / 2,750 / 1,041 / 31,906 / 21,400 / 288 |
| NBA player rows / points / transition / early / late-clock points | 7,221 / 77,786 / 13,549 / 3,912 / 23,477 |
| NCAAB type cells equal `CLA-164_scripts/ptype_game_2027.jsonl` | 33,641 of 33,641 (one CLA-164 team key has no row here) |
| NCAAB type counts TS, TD, EM, HE, HM, HL, U | 27,554 / 67,881 / 23,246 / 8,397 / 157,810 / 98,397 / 3,193 |
| Stage B rows: NBA history / with features / targets | 688 / 564 / 76 |
| Stage B rows: NCAAB history / with features / targets | 4,452 / 2,832 / 80 |
| Leak failures (team, player) | 0, 0 |
| NCAAB matchup features equal `CLA-164_scripts/game_ptype_feats.jsonl` to 1e-9 | 2,676 of 2,832 (154 within 0.002; 5 games sit on another slate date) |
| League before Dec 27, NBA `tr`, `ts`, `em`, `hl`, `pt`, `ph`, `pp` | 0.1587, 0.0610, 0.0556, 0.3138, 1.252, 1.119, 1.140 |
| League player shares, NBA `tr`, `lc`, `trf` | 0.1742, 0.3018, 0.1463 |
| Shadow rows tonight: NBA team / NBA player / NCAAB team | 24 / 424 / 80 |
| Shadow rows with a non-`none` action; leak failures | 0; 0 |
| Fixture assertions | 43 of 43 |

## Scoring notes

- Leg flags on a `legs254.jsonl` row use the stage C cuts on `x`: `TR_DEP_HI` `x.trp >= 0.05`; `LATE_SCORER` `x.lcp >= 0.055`; `LATE_CLOCK_HI` `x.hl >= 0.045`; `TR_ENV_HI/LO` `x.tr >= 0.021` / `<= -0.021`; `OPP_TR_ALLOW_HI` / `OPP_TR_DENY` `x.trd >= 0.014` / `<= -0.014`.
- Report 7.2 and 7.3 filter: `.mt and (.ask - .bid) < 0.05`, mid = `(ask + bid) / 2`, `0.9 <= mid < 0.99`; fit dates are rows with `.ho != true`. Report 7.4 uses stage D cells (ask >= 0.90).
- The walk-forward and contrast functions are the ones in `CLA-164_scripts/README.md` step 7 and `CLA-236_scripts/README.md` (`fit2`, `dck`, `wf`), with `logit(mid)` as the offset and folds starting Dec 10, 15 and 20.

## Traps met

- A cell defined on mid >= 0.90 and the same cell on ask >= 0.90 differ by a few percent of legs; lead L1 kept its sign on the held-back slates under the first and lost it under the second. Define forward cells on the ask.
- jq emits object keys sorted, so `pl` comes out ordered by athlete id; the Python port sorts to match.
- `(now | floor | todate)` makes stage C output differ run to run; the fixture golden has `written_utc` deleted.
- The NBA classifier skips games with 100 or fewer plays; a fixture must be longer than that.
- Summaries are missing for the Dec 22, 23, 24 and 26 NBA slates, so those slates can only be target rows.
- NCAAB slate = tip minus 10 h differs from the Eastern date on five games, which is the whole gap to CLA-164's feature table.
