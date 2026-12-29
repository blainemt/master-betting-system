# CLA-068 helper files

Everything in the CLA-068 report was computed with inline `jq` 1.x. Python, DuckDB and awk were refused in this runner, so no parquet file was read and no SQLite database was opened. The `.jq` files here are the exact programs that were pasted inline (the runner refuses `jq -f`); each is one line with no apostrophes.

## Pipeline

| Step | Program | Input | Output |
|---|---|---|---|
| 1 | `01_extract_games.jq` (`cat <pbp>/*.json \| jq -c '<program>'`) | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 games, 2026-09-29 to 2026-12-22) | `games.jsonl`: one record per game, 36 skaters each, shot decomposition by strength state, team PP and pulled-goalie seconds |
| 1b | inline (README of report §3.2) | `research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2025.csv` | `mp2025.jsonl`: prior-season (2025-26) player totals |
| 1c | inline | `research/context/ref_history/nhl_games_refs_asof.csv` (rows starting 2026) | `refs.jsonl`: game id, as-of crew PP-opportunity index |
| 2 | `02_build_features.jq` (`cat mp2025.jsonl refs.jsonl games_sorted.jsonl \| jq -n -c '<program>'`) | step 1 outputs, games sorted by (date, id) | `feat.jsonl`: 21,600 player-game rows; every cumulative field uses games on strictly earlier dates only |
| 3 | `03_predict_variants.jq` (`jq -c '<program>' feat.jsonl`) | `feat.jsonl` | `pred.jsonl`: baseline and feature-variant means per row |
| 4 | inline | `data/predictions/nhl_2026-1[0-2]-[0-3][0-9].json` | `prod.jsonl`: production v3 SOG and points pmfs (16,873 rows, 50 slates) |
| 5 | inline | `pred.jsonl` + `prod.jsonl` | `joined.jsonl`: 12,861 player-games with production pmf, outcome and features |
| 6 | inline | `joined.jsonl` + `../CLA-055_scripts/legs_graded.jsonl` | `dabble_legs_joined.jsonl`: 198 real graded Dabble NHL legs with model probabilities |

## Result files

| File | Report section |
|---|---|
| `res_deviance.jsonl` | §5.1, §5.2, §6 (count deviance, tune and test, all skaters and prop-eligible) |
| `res_trackA_sog_legs.json`, `res_trackA_sog_flips.json` | §5.3 |
| `res_trackA_pts_legs.json` | §6 |
| `res_trackB_sog_legs.json` | §7.1 |
| `res_trackB_sog_blend.jsonl` | §7.2, §7.3 |
| `res_trackB_pts_legs.json` | §7.4 |
| `res_feature_validity.json` | §4 |
| `mp2026_5on4.jsonl` | §4.3 (descriptive check only; a snapshot, never used as a feature) |

## Conventions

- Date-clustered standard error for a mean or a paired difference: with per-date sums `num_d`, `den_d` and `G` dates, `mu = sum(num)/sum(den)`, `se = sqrt(G/(G-1) * sum_d (num_d - mu*den_d)^2) / sum(den)`.
- Tune window: 2026-10-15 to 2026-11-07. Test window: 2026-11-08 to 2026-12-22. Only the NB size (15) and the comment on shrinkage weights used the tune window; every elasticity was fixed at 1 before scoring.
- SOG pmf: negative binomial, size 15, 13 support points. Points pmf: Poisson, 9 support points.
- Tilt of a production pmf by a factor F: `p'(x) = p(x) * F^x / Z`.
