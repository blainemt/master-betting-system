# CLA-248 helper files: empty-net time-on-ice share prototype (NHL-10)

Everything that produced a number in the CLA-248 report ran as **inline `jq`** in this folder's stage order. `python3` and `jq -f` are refused in the runner, so:

- the `.jq` files are the **reference implementation** (one line each, no apostrophes; run by pasting the file body between single quotes);
- `en_toi_share.py` and `test_en_toi_share.py` are a standard-library Python port that has **not been executed**. Run `python3 -m unittest test_en_toi_share.py` first; it asserts equality with the jq goldens in `tests/`.

No SQLite database was opened. Nothing here is read by a live path.

## Stage order and commands

| Stage | Program | Input (in `cat` order) | Output |
|---|---|---|---|
| 1 | `stage1_states.jq` | `cat <pbp dir>/*.json \| jq -c` | `stage1_games.jsonl` (600 games; md5 equals `CLA-158_scripts/en_games.jsonl`) |
| 1b | `stage1b_box_states.jq` | `cat <box files> \| jq -c` | `stage1b_box_states.jsonl` (611 games to Dec 26) |
| 2 | `stage2_asof.jq` | `echo {"cutoff":"YYYY-MM-DD"} \| cat - stage1b_box_states.jsonl stage1_games.jsonl \| jq -n -c` | `state248_<cutoff>.jsonl` (1 league row, 32 team rows, player rows) |
| 3 | `stage3_shadow.jq` | `cat state248_<cutoff>.jsonl cuts_20261223.json <predictions nhl_DATE.json> <schedule DATE.json> <espn DATE.json> \| jq -n -c` | `shadow_nhl10_<DATE>.jsonl` (schema `cla248.nhl10.v1`) |
| 4a | `stage4a_legs.jq` | `cat shadow_nhl10_<DATE>.jsonl <legs.jsonl> \| jq -n -c` | `legs_nhl10_<DATE>.jsonl` (schema `cla248.nhl10.leg.v1`) |
| 4b | `stage4b_postmortem.jq` | `cat legs_nhl10_<DATE>.jsonl stage1_games.jsonl stage1b_box_states.jsonl \| jq -n -c` | `postmortem_nhl10_<DATE>.jsonl` (schema `cla248.nhl10.pm.v1`) |
| 1c | `stage1c_espn_goals.jq` | `cat data/raw/grading/espn_nhl_*.json \| jq -c` | `stage1c_espn_goals.jsonl` (317 final games, Oct 28 to Dec 26) |
| 4c | `stage4c_postmortem_espn.jq` | `cat postmortem_nhl10_<DATE>.jsonl stage1c_espn_goals.jsonl stage1b_box_states.jsonl \| jq -n -c` | `postmortem_nhl10_<DATE>_espn.jsonl` (rows with no NHL play-by-play re-tagged from ESPN goal plays) |

Stages 1c and 4c were added after the Python port was specified; they exist only as jq. `res_espn_adapter_validation.json` holds the adapter check against play-by-play (612 team-games); its program is the stage 1c command followed by a join on date and teams, described in report section 6.1.

Paths used: play-by-play `research/nhl/cos050_cos051_2026-12-22/phys/pbp/` (600 games to Dec 22); box scores `research/nhl/cos050_cos051_2026-12-22/phys/box/` plus `data/raw/nhl_box/2026020601..611.json` (Dec 26); forecasts `data/predictions/nhl_<DATE>.json`; schedule `data/raw/nhl_v2/schedule/<DATE>.json`; moneyline `data/raw/nhl_v2/espn/<DATE>.json`.

Leg input rows for stage 4a need `d, k (ticker), pl, tm, opp, sd, th, ask, bid, cp` and optionally `w` (result). `legs_in_kalshi_<DATE>.jsonl` are those rows cut from `CLA-240_scripts/kl240.jsonl`.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage1_games.jsonl` | 600 | per game: pulled-goalie seconds by side (`S`), score at 55:00, per-skater involvement and stat parts by state (`P`) |
| `stage1b_box_states.jsonl` | 611 | per game from the box alone: `B.hp` / `B.ap` own-goalie-pulled seconds (home / away) from goalie TOI, `B.heng` / `B.aeng` empty-net goals for, skater lines `hsk` / `ask` |
| `state248_20261128.jsonl` | 826 | as-of state used for the golden row |
| `state248_20261221.jsonl`, `_20261226`, `_20261227` | 865+ | as-of states for the parity slate, the forward day and today |
| `cuts_20261223.json` | 1 | frozen tercile cutpoints (Dec 9 to Dec 22 rows of `CLA-158_scripts/en_lab.jsonl`) and the moneyline constants |
| `shadow_nhl10_20261221.jsonl` | 222 | parity slate |
| `shadow_nhl10_20261226.jsonl` | 491 | forward day (forecast stamped Dec 25 7:33 PM PT, before every start) |
| `shadow_nhl10_20261227.jsonl` | 323 | today |
| `legs_nhl10_20261221.jsonl`, `_20261226` | 96, 299 | annotated tracked Kalshi points legs |
| `postmortem_nhl10_20261221.jsonl`, `_20261226` | 96, 299 | flip tags (play-by-play path, box-only path) |
| `res_fwd_dec26_model.json` | | forward-day context forecast and tilt Brier |
| `res_fwd_dec26_kalshi.json` | | forward-day Kalshi legs by bucket, flip status counts |
| `res_kalshi_no_by_moneyline.json` | | tracked NO legs Dec 3 to Dec 26 by moneyline bucket and date block |
| `res_context_walkforward.json` | | as-of context against realised seconds, 770 team-games |
| `tests/` | | synthetic play-by-play fixture, expected stage 1 output, golden state and shadow rows, `assertions.jq` and its printed result |

## Parity and acceptance checks that ran

| Check | Result |
|---|---|
| Stage 1 output against `CLA-158_scripts/en_games.jsonl` | identical md5 `81960521abe931efb94544686028abad` |
| Stage 2 at cutoff 2026-11-28, player 8481542 | `ev 306, eo 7, xo 15, teo 63, txo 122, tev 5223`; league `seo 25563, n 828` (equals the CLA-158 golden row) |
| Stage 3 indices on the Dec 21 slate against `CLA-158_scripts/en_lab.jsonl` | 175 rows matched, maximum absolute difference 0 on all 15 indices |
| Stage 1b seconds against stage 1 seconds | 1,200 team-games, r 0.970, box minus play-by-play +8.4 s; empty-net goals equal on 1,200 of 1,200 |
| Stage 4b recount against the tracked grade | 96 of 96 (Dec 21), 292 of 292 (Dec 26) |
| Stage 4b flips on Dec 21 against CLA-158 parts | the same 4 legs |
| Stage 1c against play-by-play, 612 team-games | goal counts equal on 611; empty-net goals equal on 609 (115 against 116) |
| Stage 4c on Dec 26 | 292 legs tagged from ESPN; ESPN-name points equal box points on 291; 45 missed NO legs: 2 `FLIP`, 1 `FLIP_POSSIBLE_6V5`, 42 `NO_FLIP` |

## Conventions

- Team codes are NHL abbreviations; `LA, NJ, SJ, TB, UTAH` are mapped to `LAK, NJD, SJS, TBL, UTA`.
- Player joins for legs use team plus a letters-only lowercase name.
- Date-clustered standard error: per-date sums `num_d`, `den_d`, `G` dates, `se = sqrt(G/(G-1) * sum_d (num_d - mu*den_d)^2) / sum(den)`. On the single forward day the cluster is the game (11 games).
- Floor = YES rung with production probability at or above 0.90; ceiling = NO rung at or above 0.90.
- `generated_at_utc` is the only non-deterministic field; delete it before comparing files.

## Analysis programs

Each is one saved program, run by pasting its body inline.

| Program | Command shape | Output |
|---|---|---|
| `an_box_vs_pbp.jq` | `cat stage1b_box_states.jsonl ../CLA-158_scripts/en_games.jsonl \| jq -n -c` | printed (report section 6.1) |
| `an_ml_fit.jq` | `cat stage1b_box_states.jsonl ../CLA-073_scripts/nhl_espn_odds.jsonl \| jq -n -c` | printed (section 6.2, moneyline) |
| `an_context_walkforward.jq` | `cat stage1b_box_states.jsonl stage1_games.jsonl \| jq -n -c` | `res_context_walkforward.json` |
| `an_fwd_model.jq` | `cat shadow_nhl10_20261226.jsonl stage1b_box_states.jsonl \| jq -n -c` | `res_fwd_dec26_model.json` |
| `an_fwd_kalshi.jq` | `jq -s -c '<body>' postmortem_nhl10_20261226.jsonl` | `res_fwd_dec26_kalshi.json` |
| `an_kalshi_moneyline.jq` | `cat stage1b_box_states.jsonl ../CLA-073_scripts/nhl_espn_odds.jsonl ../CLA-240_scripts/kl240.jsonl \| jq -n -c` | `res_kalshi_no_by_moneyline.json` |

The `an_*.jq` files were typed from the executed commands after the fact and were not re-run from the saved text; if a re-run differs from a `res_*.json` file, the `res_*.json` file is what the report used.
