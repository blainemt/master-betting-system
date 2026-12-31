# CLA-896 helper files

Read-only against repo data; writes only into this folder. Everything ran as single-line inline `jq` (Python needed approval in this runner and never ran). The programs are the CLA-130 README programs with the changes below; the definitions here are enough to regenerate every file.

## Sealed-game guard (run before any parser)

Results for games on or after 2026-12-27 are sealed. `data/raw/nfl_week_2026.csv` (refreshed 2026-12-30) contains them. Drop them first:

```
grep -v -E ',2026_16_(TB_ATL|CLE_BAL|LAC_MIA|ARI_NO|NE_NYJ|CAR_PIT|TEN_LV|SF_KC|JAX_DAL|NYG_DET),|,2026_(1[7-9]|2[0-9])_'
```

Game table: `cut -d, -f1,2,4,5,8,10,27,30,34,38,39 data/raw/nfl_games.csv` (no score columns), keep `gameday <= 2026-12-26`. Do not print columns 9, 11, 13 or 14 of that file: they are final scores.

## Tables

| File | Rows | Build |
|---|---:|---|
| `tg.jsonl` | 3,846 | CLA-130 program B1 on the seven weekly files after the guard |
| `players.jsonl` | 86,789 | One row per QB (`pid`, attempts > 0), RB (`rid`: `car, rush, rec, tgt, ryd`) or defender (`did`, `pg` = DL/LB/DB: `dsk, dqh, tk`). 0-based columns: 12 cmp, 13 att, 14 pass yds, 15 TD, 16 INT, 17 sacks, 21 air yds, 32 carries, 33 rush yds, 44 rec, 45 targets, 46 rec yds, 64 + 66 tackles, 70 def sacks, 72 def QB hits |
| `gm.jsonl` | 1,923 | `g, d, a, h, sp` (positive = home favoured), `tl, roof, aq, hq` |
| `tf.jsonl` | 3,846 | CLA-130 program B3. Changes: team-game rows selected by `.qa != null`; opponent window renamed `d8` (`d` is now the game date); `q.int` and `d8.int` added |

## Walk-forward leg files

Shared: `fit2` = two-parameter logistic with offset, 6 Newton steps, ridge 0.01 on the slope. Chain A then B then C, each using the previous stage as offset, fitted on seasons before the test season S (2022 to 2026). Each add-on feature is fitted alone on the baseline offset. Features and constants: CLA-130 README. New: `svh` (hold >= 0.5 and dpr >= 0.5), `qvh` (hold <= -0.5 and dpr >= 0.5), `plc` (the `hxd` of the row two places on in the same season-week, sorted by game id + team; 0 if the week has fewer than 4 rows).

| File | Rows | Eligibility | Rungs (`ty` floor = YES at or above k; ceil = NO, stays under k) | Chain |
|---|---:|---|---|---|
| `legs_qb.jsonl` | 42,826 | `q.n >= 6`, `d8.n >= 4`, `o.n >= 4`, starter has a stat row | `py` 150/175/200/225 floor, 275/300/325/350 ceil (scale 75); `cmp` 12/15/18/20 floor, 25/28/30 ceil (scale 6); `td` 1 floor, 3 ceil; `int` 2 and 3 ceil (prior INT per game minus k) | A: (prior mean - k) / scale; B: (itt - 22) / 5; C: opponent prior-8 pass yards per attempt z |
| `legs_rb.jsonl` | 30,525 | RB with 6+ prior games in the last-8 window and prior targets per game >= 2; team features eligible | `rec` 1/2/3 floor, 5/6/7 ceil (scale 1.5); `ryd` 5/10/15 floor, 40/50 ceil (scale 12) | A as above; B: (itt - 22) / 5; C: team spread / 7 |
| `legs_df.jsonl` | 28,712 | Defender with 6+ prior games in the last-16 window and 2+ prior tackles per game; opposing starter `q.n >= 6` | Under 0.5 sacks (`y = dsk < 0.5`) | Per position group. A: (prior sacks + 4 * pm) / (n + 4), pm = 0.25 DL, 0.12 LB, 0.02 DB; B: prior QB hits per game; C: (tl - 2 * itt of opposing offence) / 7. Add-ons `zsk` (opposing starter sack-rate z), `hold`. `pfz` = frozen CLA-220 delta on logit(p0) |

## Result files

- `e1_qb.json`, `e1_rb.json`: per family and per feature, mean Brier change and week-clustered t on all legs and on `p0 >= 0.9`; counts of rung tests at t <= -2 and t >= 2, placebo separately.
- `e2_qb.json`, `e2_rb.json`: calibration buckets; 90%+ zone cells for `svh`, `qvh`, slow hold (hold >= 1), heat (dpr >= 1).
- `e3_wk16.json` (QB), `e3_wk16_rb.json`: legs with season 2026 and week 16.
- `d1_def.json`: sack-under models, tag cells, calibration, week 16. `d2_def_select.json`: weekly top-N selection and threshold swaps.
- `w1_qb_flagshift.json`, `w2_rb_flagshift.json`, `w3_def_flagshift.json`: for S in 2023 to 2026, fit intercept-only and intercept-plus-flag recalibrations on earlier out-of-sample legs with `p0 >= 0.9`, score season S. `*_ctrl` keys add prior pass attempts per game, (mean - 33) / 5, before the flag.

Week-clustered t: cluster = season * 100 + week; standard error by linearisation with a C / (C - 1) correction.

## PFF snapshot differencing (executed)

`cat pff/2026-12-26/passing_summary.csv pff/2026-12-27/passing_summary.csv | jq -R -s`, split rows on each header line, group by `player_id`, keep players whose `dropbacks` rose; game time to throw = (later mean * later dropbacks - earlier mean * earlier dropbacks) / added dropbacks. 0-based columns: 4 games, 8 depth of target, 9 `avg_time_to_throw`, 16 `def_gen_pressures`, 18 `dropbacks`, 32 `pressure_to_sack_rate`, 35 `sacks`. Use a safe number parser: blank cells break `tonumber`.

## Traps met

- An empty cell breaks `add / length`; guard on length.
- Passing two leg files to one `jq -s` pools their families. Score each file separately.
- Disk: the three `legs_*.jsonl` files are 60 MB and regenerable.
