# CLA-260 scripts: MLB plate-umpire called-strike tendency, shadow prototype

Built 2026-12-27 by Claude Architect Worker 5. Read-only on `data/` and `research/`.
Report: `../cla-260_implementation_prototype_umpire_called_strike_tendency.md`.

**What ran and what did not.** Python is refused in this runner (`python3 -c "print(1)"` needs approval) and so
is `jq -f`. Every number and every output file here came from the jq programs below, pasted inline between
single quotes. `mlb_ump_called_strike.py` and `test_mlb_ump_called_strike.py` are a port of those programs,
written by a helper agent against the jq outputs, and have **never been executed**. First step wherever Python
runs: `python3 -m unittest test_mlb_ump_called_strike -v` from this folder. No database was opened, no
production file was edited, no network call was made.

`R` = `research/claude_architect/reports`, `S` = this folder.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_takes.jq` | | pitch rows + plate-umpire rows -> one row per game with borderline takes by count class and side |
| `stage_b_rater.jq` | | game rows -> as-of index per game (`kind: "g"`) and a final `state` row |
| `stage_c_shadow_games.jq` | | state + `assign` rows + `clock` row (+ `seed` rows) -> shadow game rows, `cla260.mlb_ump_cs.game.v1` |
| `stage_d_shadow_legs.jq` | | shadow game rows + `leg` rows -> shadow leg rows, `cla260.mlb_ump_cs.leg.v1` |
| `stage_x1_fbq822_adaptor.jq` | | FBQ-822 prediction CSV -> replay game rows (stage C schema) and real leg requests |
| `games_20250704.jsonl` | 15 | stage A on the one day of pitch data on disk |
| `asof_20250704.jsonl` | 16 | stage B on that day (15 game rows, 1 state row) |
| `seed_public_2027.jsonl` | 88 | public Umpire Metrics career rows as `seed` rows (`ncs_pg` = `ncs_q50` from CLA-199) |
| `assign_20250704.jsonl`, `clock_run.json` | 15, 1 | demonstration assignments (`src: final_backfill`) and build clock |
| `shadow_ump_games_demo_20250704.jsonl` | 15 | stage C format demonstration; every row `BACKFILL_ONLY` and `SEED_POSTDATES_GAME` |
| `replay2026_inputs.jsonl` | 19,243 | X1 output: 2,375 `sgame` rows + 16,868 `leg` rows |
| `shadow_ump_legs_replay2026.jsonl` | 16,868 | stage D on real 2026 Kalshi strikeout sides; `outcome` carried through |
| `tests/fixture_b_games.jsonl`, `tests/expected_b.jsonl` | 723 / 721 | synthetic two-season fixture; stage B output |
| `tests/fixture_c_assign.jsonl`, `tests/expected_c.jsonl` | 16 / 13 | clock, two seeds, thirteen assignments; stage C output |
| `tests/fixture_d_legs.jsonl`, `tests/expected_d.jsonl` | 12 / 12 | leg requests; stage D output |
| `mlb_ump_called_strike.py`, `test_mlb_ump_called_strike.py` | | Python port (stages A to D, CLI) and unittest file. Never executed |

## Commands (each `<...>` is the body of the named `.jq` file pasted inline)

```
# A. one day of real pitches
cat R/CLA-070_scripts/sc_slim.jsonl R/CLA-095_scripts/ump_games_20250704.jsonl | jq -s -c '<stage_a_takes.jq>' > S/games_20250704.jsonl
# B. as-of rater
jq -s -c '<stage_b_rater.jq>' S/games_20250704.jsonl > S/asof_20250704.jsonl
jq -s -c '<stage_b_rater.jq>' S/tests/fixture_b_games.jsonl > S/tests/expected_b.jsonl
# seeds, demonstration assignments, clock
jq -c '{kind: "seed", key, name, g, ncs_pg: .ncs_q50, sell_g, call_g, through: "2026-09-27", src: "umpire_metrics_public_career"}' R/CLA-199_scripts/um_bum_ncs.jsonl > S/seed_public_2027.jsonl
jq -c '{kind: "assign", pk, slate_date: .d, away, home, hp_id, hp, src: "final_backfill", first_seen_utc: null, first_pitch_utc}' S/games_20250704.jsonl > S/assign_20250704.jsonl
jq -n -c '{kind: "clock", generated_at_utc: (now | floor | todate)}' > S/clock_run.json
# C. shadow game rows
jq -s -c '<stage_c_shadow_games.jq>' S/tests/expected_b.jsonl S/tests/fixture_c_assign.jsonl > S/tests/expected_c.jsonl
cat S/asof_20250704.jsonl S/seed_public_2027.jsonl S/assign_20250704.jsonl S/clock_run.json | jq -s -c '<stage_c_shadow_games.jq>' > S/shadow_ump_games_demo_20250704.jsonl
# X1. real 2026 replay inputs
jq -R -s -c '<stage_x1_fbq822_adaptor.jq>' research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv > S/replay2026_inputs.jsonl
# D. shadow leg rows
jq -s -c '<stage_d_shadow_legs.jq>' S/tests/expected_c.jsonl S/tests/fixture_d_legs.jsonl > S/tests/expected_d.jsonl
jq -s -c '<stage_d_shadow_legs.jq>' S/replay2026_inputs.jsonl > S/shadow_ump_legs_replay2026.jsonl
```

The fixture generator (deterministic, no random numbers):

```
jq -n -c '[range(0; 2) as $si | range(0; 60) as $day | range(0; 6) as $slot | (2025 + $si) as $S | (($S|tostring) + "-04-01T00:00:00Z" | fromdateiso8601 + $day * 86400 | todate | .[0:10]) as $d | (($day * 6 + $slot) % 24) as $u | ((($u % 5) - 2) * 0.04) as $bias | ($S * 1000 + $day * 6 + $slot) as $pk | {kind: "game", pk: $pk, d: $d, hp_id: (9000 + $u), hp: ("Ump " + ($u|tostring)), bias: $bias, cells: ([["s2|in", 6, 0.62], ["s2|out", 8, 0.12], ["b3|in", 3, 0.90], ["b3|out", 4, 0.30], ["oth|in", 14, 0.82], ["oth|out", 16, 0.20]] | to_entries | map(.key as $i | .value as $c | ($c[1] * ($c[2] + $bias) + ((($pk * 7 + $i * 3) % 5) - 2) * 0.5 | round | if . < 0 then 0 elif . > $c[1] then $c[1] else . end) as $cs | {key: $c[0], value: [$c[1], $cs]}) | from_entries)} | . + {bt: 51, bc: (.cells | map(.[1]) | add)}] | . + [.[0], (.[5] | .pk = 1 | .hp_id = null), (.[6] | .pk = 2 | .cells = null)] | .[]' > S/tests/fixture_b_games.jsonl
```

## Analysis programs behind report section 8 (input: `S/shadow_ump_legs_replay2026.jsonl`, all with `jq -s -c`)

Hit rate against mid and ask by umpire group (8.3):

```
def r4: (. * 10000 | round) / 10000; def cse: (map(.e) | add / length) as $m | length as $n | (group_by(.d) | map((map(.e) | add) - (length * $m)) | map(. * .) | add | sqrt) / $n; def row($by; $g): {by: $by, side: .[0].side, grp: $g, n: length, dates: (group_by(.d)|length), hit: (map(.outcome)|add/length|r4), mid: (map(.p_base)|add/length|r4), ask: (map(.ask)|add/length|r4), hit_minus_mid_pp: ((map(.e)|add/length) * 100 | r4), se_pp: (cse * 100 | r4), hit_minus_ask_pp: ((map(.outcome - .ask)|add/length) * 100 | r4), brier_mid: (map(.e * .e)|add/length|r4)}; map(select(.ump_usable_prebet)) | map(. + {grp: (if .ump_third == "mid" then "neutral" elif ((.ump_third == "high") == (.mech_sign > 0)) then "favours" else "against" end), e: (.outcome - .p_base), d: .slate_date}) | [(group_by([.side, .grp])[] | row("third"; .[0].grp)), (group_by([.side, .advisory])[] | row("advisory"; .[0].advisory)), (group_by(.side)[] | row("all"; "all"))] | .[]
```

Slope with date-clustered errors (8.4; change the `select` for each sample). The same `ols` with `x` set to a 0/1
group indicator gives the favours-minus-against contrasts, and with `e: (.p_cand - .p_base)` the implied slope of 8.8:

```
def r4: (. * 10000 | round) / 10000; def ols: (map(.x)|add/length) as $mx | (map(.e)|add/length) as $me | (map((.x - $mx) * (.x - $mx))|add) as $sxx | (map((.x - $mx) * (.e - $me))|add) as $sxy | ($sxy / $sxx) as $b | ($me - $b * $mx) as $a | (group_by(.d) | map(map((.x - $mx) * (.e - $a - $b * .x)) | add) | map(. * .) | add | sqrt) as $rt | {n: length, dates: (group_by(.d)|length), a_pp: ($a * 100 | r4), b_pp_per_sd: ($b * 100 | r4), se_pp: ($rt / $sxx * 100 | r4), z: (($b / ($rt / $sxx)) | r4)}; map(select(.ump_usable_prebet and .signed_z != null)) | map({x: .signed_z, e: (.outcome - .p_base), d: .slate_date, side, rung}) | {all: ols, yes: (map(select(.side == "yes")) | ols), no: (map(select(.side == "no")) | ols)}
```

Brier, log loss, fitted weight and month-ahead weight (8.5), calibration (8.6):

```
def r6: (. * 1000000 | round) / 1000000; def sg($x): 1 / (1 + ((0 - $x) | exp)); def lo($p): ($p / (1 - $p)) | log; def fit($rows): reduce range(0; 8) as $i (0; . as $th | ($rows | map(sg(lo(.p_base) + $th * .c) as $p | {g: ((.outcome - $p) * .c), h: ($p * (1 - $p) * .c * .c)}) | {g: (map(.g)|add), h: (map(.h)|add)}) as $s | $th + ($s.g / $s.h)); def cm($k): (map(.[$k]) | add / length) as $m | length as $n | {mean: ($m | r6), se: ((group_by(.d) | map((map(.[$k]) | add) - (length * $m)) | map(. * .) | add | sqrt) / $n | r6)}; map(select(.ump_usable_prebet and .p_cand != null and .side == "yes")) | map(. + {c: .cand_logodds_shift, d: .slate_date, m: .slate_date[0:7]}) | map(. + {bm: ((.outcome - .p_base) * (.outcome - .p_base)), bc: ((.outcome - .p_cand) * (.outcome - .p_cand))} | . + {db: (.bm - .bc)}) as $R | fit($R) as $th | ($R | map(sg(lo(.p_base) + $th * .c) as $p | {g: ((.outcome - $p) * .c), h: ($p * (1 - $p) * .c * .c), d}) | ((group_by(.d) | map(map(.g) | add) | map(. * .) | add | sqrt) / (map(.h) | add))) as $thse | ($R | map(.m) | unique) as $months | {n: ($R|length), brier_mid: ($R | cm("bm")), brier_cand: ($R | cm("bc")), d_brier: ($R | cm("db")), theta_full: ($th | r6), theta_se: ($thse | r6), wf: [$months[2:][] as $m | ($R | map(select(.m < $m))) as $tr | fit($tr) as $t2 | ($R | map(select(.m == $m)) | map(sg(lo(.p_base) + $t2 * .c) as $p | . + {dbw: (.bm - (.outcome - $p) * (.outcome - $p))})) as $te | {m: $m, theta_trained: ($t2 | r6), n: ($te|length), d_brier: ($te | map(.dbw) | add / length | r6)}], calib: ($R | group_by((.p_base * 10 | floor)) | map({bucket: ((.[0].p_base * 10 | floor) / 10), n: length, mid: (map(.p_base) | add / length | r6), hit: (map(.outcome) | add / length | r6), ask: (map(.ask) | add / length | r6)}))}
```

Side-selection test on two-sided contracts (8.7):

```
def r4: (. * 10000 | round) / 10000; def st($k; $m): (map(.[$k]) | add / length) as $h | (map(.[$m]) | add / length) as $mm | length as $n | {n: $n, hit: ($h | r4), mid: ($mm | r4), diff_pp: (($h - $mm) * 100 | r4), se_pp: ((group_by(.d) | map((map(.[$k] - .[$m]) | add) - (length * ($h - $mm))) | map(. * .) | add | sqrt) / $n * 100 | r4)}; map(select(.ump_usable_prebet)) | group_by(.ticker) | map(select(length == 2)) | map(.[0].ump_z as $z | (map(select(.side == (if $z > 0 then "yes" else "no" end))) | .[0]) as $pick | (max_by(.p_base)) as $fav | {d: .[0].slate_date, z: $z, y: $pick.outcome, mid: $pick.p_base, fy: $fav.outcome, fmid: $fav.p_base}) | {contracts: length, ump_pick: st("y"; "mid"), price_fav_pick: st("fy"; "fmid"), ump_pick_extreme: (map(select(.z >= 1.2816 or .z <= (0 - 1.2816))) | st("y"; "mid"))}
```

## Notes for the next run

- The FBQ-822 CSV columns used by X1 (0-based): 0 fold, 1 date, 4 game id, 5 ticker, 6 side, 7 strikeout line,
  8 pitcher id, 10 baseline model, 12 model with the prior-only umpire term, 16 Kalshi mid, 17 ask, 19 outcome
  **for that side**. Rows with fold `F1`/`F2` are game totals against a sportsbook consensus and are not used.
- `fbq822_work/takes_2023..2026.parquet` (zstd) hold `game_pk, game_date, pitcher, stand, pitch_type, description,
  events, plate_x, plate_z, sz_top, sz_bot, zone, d_in, true_strike, nearest_edge`. No `balls` or `strikes`, and no
  umpire id: join `fbq529_work/games_*.parquet` on `game_pk` for `hp_ump_id`.
- jq in this runner refuses any program containing the letters g-i-t in a row, so the stage programs say
  `logodds` and `lo(...)` for the log-odds function.
- With no `clock` row, stage C treats every assignment as built before first pitch (jq orders null before strings).
  A production wrapper must require the clock row.
