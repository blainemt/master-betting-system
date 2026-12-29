# CLA-143 extracts and programs

Built December 26, 2026 (PT) with single-line `jq` only. Python and DuckDB were refused in the runner, and `jq -f` is refused too, so each saved `.jq` file holds the text that was pasted inline between single quotes. Read-only on `data/` and on other briefs' extracts. No database, no network.

Report: `../cla-143_walk_forward_validation_drives_and_paint_touches.md`.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `pg143.jsonl` | 344 | `data/raw/nba_v2/summary/*.json` with `q01_extract_pg143.jq` | One row per game: `teams[]` (paint, rim, driving attempts and makes, `ftr` free-throw trips) and `players[]` (box line plus `drv`, `drvm`, `pfa`, `pfm`, `ra`, `ram`, `sft`, `sft2`, `sftp`, `sftp2`, `trips`, `apa`, `aall`, `uast`) |
| `feat143_all.jsonl` | 5,436 | `pg143.jsonl` with `q02_features.jq` (`jq -s -c`) | 5,170 player rows (have `gid`, `f`, `mu`, `y`) and 266 game rows (have `gk`, `pint`, `fint`, `dint`, `peff`, `pgap`). Strictly prior-date |
| `legs143.jsonl` | 13,215 | `feat143_all.jsonl` + `CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi legs with `F` = feature row (null when unmatched; 10,532 matched) |
| `legs143b.jsonl` | 10,048 | `feat143_all.jsonl` + `legs143.jsonl` | Width under 5c only. Adds `mid`, scoring-mean control `f.mup`, residualised `drive_res`, `paint_res`, `sfd_res`, terciles `tm`, `ts`, `td`, `tp` |
| `t1_082.jsonl`, `t1_102.jsonl` | 35,411 / 12,155 | features + `CLA-082_scripts/oof_all.jsonl`, `CLA-102_scripts/nba_floor_oof.jsonl` | Box-panel baselines joined on game id and athlete id |
| `tt143.jsonl` | 2,618 | features + `CLA-085_scripts/nba_feat.jsonl`, `nba_wf_legs.jsonl` | `kind: "g"` game rows with residuals, `kind: "leg"` tail legs |
| `cbb_rim.jsonl` | 2,757 | `data/cbb/summaries/*.json` | Per team: shot plays, rim attempts (LayUp, Dunk, Tip), rim makes |
| `cbb_feat.jsonl`, `tt_cbb.jsonl` | 1,767 / 27,666 | `cbb_rim.jsonl` + `CLA-061_scripts/feat.jsonl`, `CLA-085_scripts/ncaab_wf_legs.jsonl` | As-of rim share (`rint`), rim FG% (`reff`), side gap (`rgap`) |
| `res_*.jsonl`, `res_t2_finer.json` | — | See below | Results |
| `cla143_drive_paint_twin.py` | — | — | Prototype logger. **Never executed** |

## Twin rules (ESPN play-by-play)

- Drive attempt: `type.text` contains "Driving".
- Paint attempt: two-pointer with 17 ≤ x ≤ 33 and −6 ≤ y ≤ 14. The hoop sits at about (25, 1.5).
- Rim attempt: two-pointer within 4.5 ft of the hoop.
- Shooting-foul trip drawn: a "Shooting Foul" play lists only the fouler, so the drawn foul is credited to the shooter of the next "Free Throw - 1 of N" play.
- Paint-touch twin: `pfa + sftp2`.

## Walk-forward harness (`q03_wf_harness.jq`)

The saved text is the real-leg run. Every other run changed only two parts: the feature list `$FE` and the row mapping that builds `$ALL` (`cell`, `sd` date, `y` outcome, `pb` baseline probability, `f` features, `hi` true when the leg is the YES side of the modelled event).

| Result file | Input | Row mapping | Features |
|---|---|---|---|
| `res_t2_wf.jsonl` | `legs143.jsonl` | matched, bid present, width < 0.05; cell = market/side; `pb` = mid | 17 player features |
| `res_t1_082.jsonl` | `t1_082.jsonl` | cell = stat/region; `pb` = `.p2`; `hi` = region is `fl` | 17 |
| `res_t1_102.jsonl` | `t1_102.jsonl` | cell = floor/stat; `pb` = `.p` | 17 |
| `res_t2_pooled_wf.jsonl` | `legs143b.jsonl` | mid ≥ 0.85; cells `ALL85/yes`, `ALL85/no`, `PLACEABLE85/no` (assists, threes, points 35+, rebounds 16+) | `mup`, three twins, three residualised twins |
| `res_tt_wf.jsonl` | `tt143.jsonl` | legs; cell = family; `pb` = `.pc` | `pint`, `fint`, `dint`, `peff`, `apgap` |
| `res_cbb_wf.jsonl` | `tt_cbb.jsonl` | legs; cell = family; `pb` = `.pc` | `rint`, `reff`, `rgap` |

Output fields: `c` coefficient per fold, `B0` Brier of the recalibrated baseline, `dB` and `seB` (date-clustered), `dLL`, `seLL`, `b0` and `b1` (90%+ band before and after), `tz` (band by feature tercile at z = ±0.43).

Bucket tables (`res_t2_buckets.jsonl`, `res_t2_control.jsonl`, `res_t2_finer.json`, `res_prot.jsonl`, `res_dabble.jsonl`) use tercile cuts taken from feature rows dated before 2026-12-03 with `pm` ≥ 18.

## Traps met

- After `cat feat143_all.jsonl legs143.jsonl | jq -s`, `select(.gid != null)` also matches leg rows. Select feature rows with `.f != null`.
- Placed Protected legs carry a ticker name token (`JGIDDEY`), not an athlete id. The join key is date + first initial + surname; 218 of 376 matched.
- `tz` terciles use fold-level standardisation; the fixed-cut bucket tables are the ones quoted for real legs.
