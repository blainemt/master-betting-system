# CLA-911 scripts and outputs

Report: `../cla-911_walk_forward_validation_exact_self_created_share_of_all_shot.md`

Everything here was built on Dec 30, 2026 with inline `jq` (the runner refuses `python3 -c`). No program files exist; this note records what each stage did so it can be rebuilt. Newest game outcome used: Dec 25, 2026. Games dated Dec 27, 2026 or later are filtered out inside the stage-1 program before anything is written.

## Sources (read-only)

- `data/nba_factors/summary_slim/*.json` — 2025-26 season play-by-play, 1,237 files. Plays carry `t` (shot type), `x` (text), `h`/`a` (running score), `tm`, `ath[]`.
- `data/raw/nba_v2/summary/*.json` — 2026-27 play-by-play, 346 files, 344 final games through Dec 25.
- `../CLA-609_scripts/j3.jsonl` — 7,150 graded Kalshi NBA legs, Dec 3–25, 2026 (2,563 points legs).

## Data traps

1. **All-Star exhibition games sit in the 2025-26 folder.** ESPN ids `401838140`, `401838141`, `401838142`, `401838143` (Feb 15, 2026; totals 68–93; pseudo-team ids 111386, 132374, 132375). Left in, they put star players into low-volume games and fake a February floor failure (79.2% realised against 94.5% predicted; 95.3% against 96.9% once removed). Stage 2 drops them.
2. Two Oct 20, 2026 games are misfiled in the 2025-26 folder. Season is assigned by date (before Jul 1, 2026 = 2025-26) and rows are de-duplicated on game + player.
3. Points are rebuilt from the running-score change on each make. They equal the final score in 1,201 of 1,237 games (2025-26) and 330 of 344 (2026-27).

## Stages

| Stage | Output | What it does |
|---|---|---|
| 1 | `s1_2526.jsonl` (28,056 rows), `s1_2627.jsonl` (7,975 rows) | Per game: shot-type table `T[type] = [makes, unassisted makes]`. Per player-game: attempts, makes, points, threes, free throws, unassisted makes `um`, tip makes, misses by type `ms`. Field goal = text has " makes ", " misses " or " blocks " and type lacks "Heave". Tip = type matches `Tip|Putback`. Unassisted = made, not a tip, text lacks " assists". |
| 2 | `s2c_feat.jsonl` (34,346 rows) | Drops the four All-Star ids, de-duplicates, builds as-of league unassisted rate by shot type (0.30 under 30 makes), then per player-season the previous-20-games window: `scs` (twin), `umr` (free proxy), `scm` (miss side), `m20`, `sd20`, `ft5`, season-to-date `ml`/`nl`, prior-season `pscs`/`pum`/`pm`/`pn`. `ok:true` needs 8 prior games and 60 attempts. |
| 5 | `s5_floor_a.jsonl` (folds 1–4), `s5_floor_b.jsonl` (folds 5–6), `s5_ceil_12/3/4/5/6.jsonl` | Leg rows for rungs 5–40 with `z = (k − 0.5 − m20)/u`, `u = 1.6·sqrt(m20+1)`; floors z ≤ −0.7, ceilings 0.7 ≤ z ≤ 4. Base logistic (ridge 0.5; 1, z, z², log(m20+1), sd20/u, ft5) by Newton; arms as offset fits (ridge 1): `p1` proxy, `p2` twin, `p3` proxy + gap, `pL` longer-run level, `pLs` level + twin. Folds 1–5 = Dec, Jan, Feb, Mar, Apr of 2025-26 (expanding, Oct–Nov train only); fold 6 = fit on all 2025-26, test on 2026-27. One `{"coef":true,...}` row per fold holds the coefficients and the training mean/SD (`MS` = proxy, twin, gap). |
| A | `a1_floor.json`, `a1_ceil.json`, `a3_slopes_floor.json`, `a3_slopes_ceil.json`, `a4_star_floors.json` | Brier deltas with date- and player-clustered SEs, calibration buckets, tiers, moved legs, 16-leg slip replay, right tail, residual slopes by fold, star floors by creation class. |
| M | `m1_persistence.json`, `m2_dispersion.jsonl`, `m4_parity.json` | Cross-season and split-half stability, carry-in check, mean and SD of standardised points by tier, parity with pass 1 on the 7,150 legs (2026-27 only, unaffected by trap 1). |
| B | `b1_team_totals.json` | Team twin against game totals and absolute misses. |
| T | `t4_real_legs.json` | Fold-6 coefficients applied unchanged to the Kalshi mid on `j3.jsonl` points legs; `coef_used` records them. |

## Frozen constants for shadow lead S911-1

From the fold-6 ceiling row in `s5_ceil_6.jsonl` (61,809 training legs): twin mean 0.27689, twin SD 0.13273, twin coefficient 0.09154. Do not refit on anything dated Dec 27, 2026 or later before the pre-registered test is read.

## Superseded files — do not reuse

These came from the first run, before the All-Star games were removed:

`s2_feat.jsonl`, `s3_floor.jsonl`, `s3_ceil_a.jsonl`, `s3_ceil_b.jsonl`, `s3_ceil_c.jsonl`, `s4_floor.jsonl`, `s4_ceil.jsonl`, `a2_floor.json`, `a2_ceil.json`, `a3_slopes.json`, `a5_star_period.json`, `m3_carry.json`.

They are kept only so the before/after comparison in the report can be checked. The `.err` files are empty stderr captures.
