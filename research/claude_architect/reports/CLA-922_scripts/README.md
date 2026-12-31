# CLA-922 scripts: NHL-08 referee whistle rate, walk-forward validation pass 4

Built 2026-12-30, about 04:57 to 05:40 AM PT, with single-line inline `jq`. `python3 -c` needed approval in this runner and was not run, so `cla922_nhl_ref_whistle.py` is an **unexecuted** port; the jq stages are the reference. `jq -f` is refused in the runner too: every `.jq` file here is a program body to paste inline between single quotes (none contains an apostrophe). No SQLite database, `-wal`/`-shm` file or parquet file was opened. No production file was edited.

**Holdout.** Games dated (Pacific) 2026-12-27 or later are dropped inside the extraction programs before anything is stored. NHL box files above `2026020611` and `research/context` files dated Dec 27 or later were not read. The Dabble ledger is filtered to `event_date < 2026-12-27` before any row is used; only counts were printed from it.

`R` = `/workspace/master-betting`, `S` = `R/research/claude_architect/reports/CLA-922_scripts`.

## Files

| File | Rows | What | Built from |
|---|---:|---|---|
| `e922.jsonl` | 317 | ESPN NHL game rows, Oct 28 to Dec 26 PT: event id `e`, PT date `d`, teams, score, max period `mp`, referees, power-play chances / goals / penalties / PIM per team, DraftKings total open and close, moneylines | `R/data/raw/grading/espn_nhl_*.json` (338 files; 21 sealed files read and dropped by the date filter) |
| `bx922.jsonl` | 493 | NHL box map: `gid`, `d`, `h`, `a`, `hg`, `ag`, state; games 2026020119 to 2026020611 (Oct 16 to Dec 26) | `R/data/raw/nhl_box/` files 119 to 611 only |
| `in922.jsonl` | 4,507 | Rater input, one row per game. `src`: `csv` (4,354: 2023-24 to game 419 of 2026-27), `espn` (116: Nov 28 to Dec 26, no CSV row), `pre` (37: pregame crew only, no outcome) | history CSV + `bx922` + `e922` + `R/research/claude_architect/reports/CLA-246_scripts/pregame_crews_nhl.jsonl` |
| `r922.jsonl` | 4,507 + 1 | Rater output, same rows plus as-of indices; last row `kind: "state"` holds every referee's `{n, s}` after Dec 26 (`R` whistle, `Q` home tilt), team tables and z moments | `in922.jsonl` |
| `gl922.jsonl` | 317 | ESPN games with Poisson means implied by the DraftKings open (`mo`) and close (`mc`), tail probabilities `p_o35`, `p_u75`, `p_u85`, `p_u95`, devigged home moneyline `mlh`, crew z | `r922.jsonl` |
| `legs922.jsonl` | 2,400 | NHL tracker decision legs (all `player_points`; 2,339 NO, 61 YES; Dec 3 to 26) joined to the decision crew z | `R/research/claude_architect/reports/CLA-781_scripts/g781.jsonl` + `r922.jsonl` |
| `placed922.jsonl` | 1,932 | Placed NHL ticket-legs (141 tickets), ticker date token Dec 1 to Dec 26 only, with crew z, production crew index `prod`, box score | `R/research/loss_autopsy/legs_all.jsonl` + `r922.jsonl` + `bx922.jsonl` |
| `shadow_nhl_ref_games_2026-27.jsonl` | 572 | Shadow game rows, schema `cla922.nhl_ref_whistle.game.v2`, `action: "NONE"`, `prob_adjustment: 0` | `r922.jsonl` |
| `r922_variant_ot60.jsonl` | 4,507 | Desk-check variant of the rater with every game scored on 60 minutes (slim rows, no state row). Not used by any reported number | `in922.jsonl` |
| `stage_01..07_*.jq`, `an_01..09_*.jq` | | Program bodies, verbatim | |
| `cla922_nhl_ref_whistle.py` | | Unexecuted Python port of `stage_04_r922.jq` with `--selftest` | |

## Commands

Each `<file.jq>` below stands for the body of that file pasted inline between single quotes.

```
cat R/data/raw/grading/espn_nhl_*.json | jq -c '<stage_01_e922.jq>' > S/e922.jsonl
cat R/data/raw/nhl_box/20260201*.json R/data/raw/nhl_box/20260202*.json R/data/raw/nhl_box/20260203*.json R/data/raw/nhl_box/20260204*.json R/data/raw/nhl_box/20260205*.json R/data/raw/nhl_box/202602060*.json R/data/raw/nhl_box/2026020610.json R/data/raw/nhl_box/2026020611.json | jq -c '<stage_02_bx922.jq>' > S/bx922.jsonl
cat R/research/context/ref_history/nhl_games_refs_asof.csv S/bx922.jsonl S/e922.jsonl R/research/claude_architect/reports/CLA-246_scripts/pregame_crews_nhl.jsonl | jq -R -s -c '<stage_03_in922.jq>' > S/in922.jsonl
jq -s -c '<stage_04_r922.jq>' S/in922.jsonl > S/r922.jsonl
jq -c '<stage_05_gl922.jq>' S/r922.jsonl > S/gl922.jsonl
grep -h '"s":"nhl"' R/research/claude_architect/reports/CLA-781_scripts/g781.jsonl | cat S/r922.jsonl - | jq -c -n '<stage_06_legs922.jq>' > S/legs922.jsonl
grep -h -i "KXNHL" R/research/loss_autopsy/legs_all.jsonl | cat S/r922.jsonl S/bx922.jsonl - | jq -c -n '<stage_07_placed922.jq>' > S/placed922.jsonl

jq -s -c '<an_01_coverage.jq>' S/r922.jsonl
jq -s -c '<an_02_persistence.jq>' S/r922.jsonl
jq -s -c '<an_03_game_level_wf.jq>' S/gl922.jsonl
jq -s -c '<an_04_leg_tables.jq>' S/legs922.jsonl
jq -s -c '<an_05_leg_wf.jq>' S/legs922.jsonl
jq -s -c '<an_06_leg_placebo.jq>' S/legs922.jsonl
jq -s -c '<an_07_placed_tables.jq>' S/placed922.jsonl
cat S/r922.jsonl S/bx922.jsonl | jq -c -n '<an_08_season_tails_veto.jq>'
cat S/r922.jsonl R/data/iteration/dabble_2026-12-29/dabble_ledger.csv | jq -R -s -c '<an_09_dabble.jq>'
```

The shadow file is one inline call on `r922.jsonl`: select `kind == null and s == 2026 and usrc != null`, then emit the fields listed under "Shadow schema".

## Rater definition (`stage_04_r922.jq`)

Parameters, unchanged from CLA-156 and CLA-246: referee shrink `K` 100, team shrink 8, league prior weight 30 games, season carry 0.6, rated at 10 or more prior games for every referee in the crew.

- `y` = power-play chances, both teams, times 60 / minutes; minutes 63 if the game went past regulation, else 60.
- `t` = home chances minus away chances (the new home-tilt outcome).
- League mean as of the date: season-to-date mean blended with last season's mean at weight 30.
- Team terms: whistle `T` = shrunk mean of each team's `y` minus league; net tilt `N` = shrunk mean of own minus opponent chances relative to the league home edge. Both reset each season.
- Residuals: `e_w = y - league - home term - away term`; `e_t = t - league tilt - home net + away net`.
- Referee rating = sum of prior residuals / (prior games + 100). Crew index = sum over the two referees.
- Only games on strictly earlier dates enter a game's index: every row of a date group is scored from the state saved before that date.
- `z` = (index - mean) / SD over rated games of the current season strictly before the date; last season's moments until 100 rated games exist.

## Field guide for `r922.jsonl`

| Field | Meaning |
|---|---|
| `src`, `gid`, `d`, `s` | source (`csv` / `espn` / `pre`), game id (`E` + ESPN event for `espn`, `P` + ESPN event for `pre`), date, season start year |
| `h2`, `a2` | team keys (first two letters, three for the New York teams); null on games 1 to 118 of 2026-27 |
| `kt` | Kalshi away + home code, e.g. `WSHEDM`; joins to a ticker's game token after the 7-character date |
| `e` | ESPN event id when an ESPN summary exists |
| `refs` | crew of record (normalised keys); `pre` = pregame crew from `research/context`, with `fa` fetch time, `ptip` tip, `prod` production crew index |
| `usrc` | crew used for decisions: `pre` when a pregame crew exists, else `rec` |
| `zu`, `idxu`, `nu` | decision crew whistle z, raw index (chances per 60), minimum prior games |
| `zr`, `idxr`, `nr` | the same for the crew of record |
| `ztu`, `ztr`, `tixu` | home-tilt z for the decision crew and the crew of record, raw tilt index |
| `same` | pregame crew equals crew of record (null when only one exists) |
| `y`, `t`, `e_w`, `e_t` | realised chances per 60, realised home-minus-away chances, whistle and tilt residuals |
| `lg`, `lt`, `th`, `ta`, `nh`, `na` | as-of league means and team terms |
| `zmu`, `zsd` | z centring moments used on that date |
| `ou_c`, `oo_c`, `uo_c`, `ol_o`, `oo_o`, `uo_o`, `ml_h`, `ml_a` | DraftKings close and open total with prices, moneylines |
| `xppo`, `xrefs` | ESPN chance count and crew on CSV rows, for the parity check |

Rated for decisions = `nu >= 10 and zu != null`. Buckets: `HIGH` z >= 1, `LOW` z < -1, else `MID`.

## Shadow schema `cla922.nhl_ref_whistle.game.v2`

`schema_version`, `mode` ("shadow"), `game_key` (`d|kt`; `d|gid` on the 118 early-October games that have no team codes), `slate_date`, `kalshi_pair`, `espn_event_id`, `crew_source`, `crew_known_pregame`, `ref_keys`, `ref_n_min`, `ref_idx_pp60`, `ref_z`, `ref_tilt_z`, `bucket`, `league_pp60_asof`, `action` (always "NONE"), `prob_adjustment` (always 0).

572 rows: HIGH 83, MID 371, LOW 108, UNRATED 10. Crew source: 87 pregame, 485 crew of record. No duplicate keys.

## Golden values

| Check | Value |
|---|---|
| `in922` rows by source | csv 4,354 (1,312 / 1,312 / 1,311 / 419 by season), espn 116, pre 37; total 4,507 |
| ESPN against the official CSV, 201 overlap games | chance count equal in 201 of 201; referee pair equal in 201 of 201 |
| 2026-27 rows | 572; with outcome 535; crew of record rated 525; decision crew rated 562 |
| Games after Nov 28 with a crew | 145, all rated; 87 pregame, 58 crew of record; pregame equals record in 50 of 50 |
| Decision z, 2026-27 | mean -0.061, SD 1.033; 83 HIGH, 108 LOW |
| Persistence, chances per 60 per z | pooled +0.199 (SE 0.032, t 6.27, r 0.100, 4,077 games); 2023 +0.121, 2024 +0.196, 2025 +0.220, 2026 to Nov 28 +0.360 (417), after Nov 28 +0.156 (SE 0.190, 108) |
| z to total goals | +0.051 (SE 0.032) on 3,960 games |
| Home tilt | tilt z to realised chance difference +0.050 (SE 0.025, r 0.031); to home margin -0.025 (SE 0.039) |
| Games with a close, rated | 313 of 317 |
| z to open-to-close move | +0.039 goals (SE 0.014, t 2.72); to final minus close +0.015 (SE 0.121) |
| Game-level walk-forward Brier, close vs close + crew (203 test games) | Over 3.5 YES 0.11339 / 0.11517; NO Over 7.5 0.19859 / 0.20555; NO Over 8.5 0.15590 / 0.15767; NO Over 9.5 0.09264 / 0.09276 |
| Tracker legs | 2,400; matched 2,304 (Dec 21 has no crew source); tight and rated 2,250 on 105 games |
| NO legs at mid 0.90+ | 515 legs, hit 93.2 vs mid 92.2; HIGH 91.7 / 92.0 (60), MID 93.4 / 92.2 (347), LOW 93.5 / 92.4 (108); slope -0.51 points per z (SE 1.20) |
| All NO legs | slope -0.71 (SE 0.94) on 2,202; placebo 49 of 104 shifts as large |
| Leg walk-forward Brier, 1,451 test legs on 9 dates | mid 0.12522; crew terms 0.12567, 0.12552, 0.12566 |
| Placed legs | 1,932 ticket-legs; 1,630 graded and rated; 678 unique |
| Season tails, 445 rated 2026-27 games, NO Over 9.5 | HIGH 60 of 64, MID 269 of 290, LOW 80 of 91 |
| Deployed veto replay, 87 pregame games, NO Over 9.5 | vetoed 12 of 13, kept 59 of 64, failed closed 9 of 10 |
| Dabble NHL | 563 distinct legs; 394 graded, priced and rated; less 60.7 vs model 69.5 (285), more 67.0 vs 58.8 (109) |

## Desk-check (run on the real files)

| Suspected defect | Test | Result |
|---|---|---|
| A game entered twice (CSV row and ESPN row, or pregame row and ESPN row, a day apart) | same team pair within one day across sources; duplicate `d + kt` keys | none (0, 0, 0) |
| Referee alias split | referees with fewer than 12 weighted games in the final state | one (10.6 games) of 46; every crew after Nov 28 is rated |
| Same-date leakage | referee keys appearing twice in one date group | 25, all on the 8 pseudo-dates of Oct 6 to 15, 2026 (two real days merged). The direction is conservative: those games do not see each other. None on a real date |
| Pseudo-dates for games 1 to 118 | persistence refit without the 117 rated pseudo-dated games | pooled +0.192 (t 6.02) vs +0.199 (t 6.27). The 2026-to-Nov-28 block is +0.278 (SE 0.127, t 2.19, 300 games) vs +0.360 (t 3.19, 417 games): quote the block with that caveat. No leg, close or tail number uses those games |
| Overtime minutes rule: 218 of 535 games of 2026-27 have no overtime flag and are scored on 60 minutes | rater rerun with 60 minutes for every game | decision z correlation 0.99942 on 2026-27 (max difference 0.094, 10 bucket changes of 562); after Nov 28 0.99954, 1 bucket change of 145. No reported number moves beyond rounding |
| Pregame crew known at decision time | fetch time against tip | 87 of 87 fetched before tip, earliest lead 54 minutes, median 331; none inside the 30-minute decision cut |
| Walk-forward split | code read: leg folds train on `d < test date`; game folds train on `d < fold start` | strictly earlier dates in both |
| Cluster keys | code read | legs by game token, placed legs by date + pair, Dabble by event id |
| Dabble ledger comma shift | field counts | 34 NHL rows have 28 or 30 fields; result, side and model probability still sit in the expected columns, so none is lost. The 169 legs dropped are 166 without a model probability (151 in November), 1 unresolved, 2 without a crew |
| Veto replay misses the `high_penalty` flag (not stored in `prod`) | compare with CLA-246 | counts identical (13 / 64 / 10) |

## Traps

- An unguarded slope cell divides by zero when every leg in it shares one z (a threshold group of one leg aborted the first leg-table run). Use the guarded `sl` and `cm` in `an_04_leg_tables.jq`.
- ESPN header dates are UTC. Convert to Pacific before applying the Dec 27 seal.
- `data/raw/nhl_box` files above `2026020611` are sealed games. Name the globs explicitly; never `cat` the folder.
- The history CSV gives 2026-27 rows a placeholder date and blank teams. Games 119 to 419 take date and teams from the box map; games 1 to 118 get pseudo-dates (12 games per day from Oct 6) and no team term. Do not use them in any dated test.
- The history CSV ends at game 419; eight Nov 28 games (420 to 427) exist only as ESPN rows.
- `legs_all.jsonl` counts cashed-out legs as hits and carries Dec 27+ tickers on earlier slate dates: filter on the ticker date token, as `stage_07` does.
- NHL tracker legs are all `player_points`; there is no NHL Protected series, so these legs inform calibration and Dabble only.
- `r922.jsonl` ends with a state row; every pass selects `kind == null`.
- A dispatch on `has("kt")` separates rater rows from tracker rows; tracker rows are then picked with `.s == "nhl"`.
