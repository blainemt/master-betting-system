# CLA-083 NCAAB player right-tail breakout: results for the parent report

Written 2026-12-26 19:55 PST by the NCAAB fork. Everything was computed with inline single-line `jq` (programs in `ncaab_README.md`). No SQLite, parquet or network source was opened.

## 0. What finished and what did not

| Item | Status |
|---|---|
| Panel `ncaab_pg.jsonl` | Done (17,291 rows) |
| Window-frequency arm `pe`: flags, finer bands, floors, NO-ceiling, all three stats | Done, all dates, point-in-time (needs no fitting) |
| Shape-only logistic `p0`, expanding walk-forward, points breakout region | Done (4 folds, 37,920 test legs) |
| Shape-only `p0`, points floor region | Done except 8 of 598 rows of the last fold (the process was stopped while writing) |
| Shape-only `p0`, rebounds and assists | **Not computed.** The process was stopped at its background time cap |
| Context arm `p1` (13 weights), any stat | **Not computed.** Three background fits ran about 13 minutes on a loaded box and were stopped with empty output files (`ncaab_oof_pts/reb/ast.jsonl`, 0 bytes) |
| Paired Brier difference `p1 − p0`, `p1` calibration, frozen `p1` weights | **Not computed** |
| Floors at `p0 >= 0.90`, calibration of `p0` by bin in the floor region | **Not computed.** The floor tables below use `pe >= 0.90` instead |

So the evidence on tempo, defence and minutes stability is flag-level (observed rate against `pe`, and against `p0` for points). It is not a fitted context model.

## 1. Panel

`ncaab_pg.jsonl`: one row per player-game, 2026-27 season.

- 17,291 player-games, 2,491 players, 1,774 games, 41 game dates, 2026-11-12 to 2026-12-23.
- Entry rule: at least 5 earlier games played and mean minutes of 18 or more over the window. Window = the player's previous 10 games played (fewer if fewer exist, minimum 5), on strictly earlier dates.
- Modelling population: both teams have as-of features (3 or more earlier games) and the game has a DraftKings close. 15,835 player-games, 40 dates, 2026-11-14 to 2026-12-23. All tables below use this population.

Sources: `CLA-069_scripts/pbp_game_2027.jsonl` (player box lines), `CLA-069_scripts/game_feats_2027.jsonl` (possessions, score, DraftKings closing spread and total as stored in the ESPN summaries, `pace40`).

### 1.1 Fields

| Field | Definition |
|---|---|
| `min, pts, reb, ast` | Outcome (this game). `s` = started tonight, realised, never an input |
| `wp, wr, wa, wm` | Window arrays: points, rebounds, assists, minutes |
| `pmin`, `sdm`, `cvm` | Window mean minutes, sample SD, coefficient of variation `sdm / pmin` |
| `l3` | Mean minutes of the last 3 window games |
| `sr` | Share of window games started |
| `gap` | Days since the previous game played |
| `tf`, `of` | Own team and opponent as-of features over all earlier games (minimum 3): `tempo` = mean `pace40` (possessions per 40 minutes), `oe` = points / own possessions, `de` = points allowed / opponent possessions, `rba` = opponent rebounds per game, `asa` = opponent assists per game |
| `tsp`, `ou` | Closing spread from the player's team view (negative = favoured), closing total |

### 1.2 KenPom twin

The KenPom folder is a single 2026-12-26 snapshot; joining it to earlier games would leak each game's result. `tf` and `of` are raw season-to-date twins built only from earlier dates. They are **not opponent-adjusted**, so a weak `de` partly reflects schedule strength. No KenPom file was read.

### 1.3 Rungs, regions, arms

- Rungs: points 10, 15, 20, 25, 30, 35; rebounds 4, 6, 8, 10, 12, 14; assists 2, 4, 6, 8, 10.
- `mu` = window mean. Breakout region: `mu + d <= k <= mu + dm` (points d = 5, dm = 18; rebounds and assists d = 2.5, dm = 8). Floor region: `k <= mu − d`.
- `pe` = (window games at or above k + 0.5) / (window games + 1).
- `p0` = logistic on `[1, z, z^2, log(mu + 1) − 2]`, `z = (k − 0.5 − mu) / sqrt(mu + 1)`, ridge 0.5 off the intercept, 7 Newton steps. Expanding folds over 5 blocks of 8 dates (train on blocks before B, test on block B, B = 1..4; 32 test dates).
- Standard errors are clustered on game date. Rows repeat across rungs for one player-game.

Leg counts in the modelling population:

| Stat | Breakout legs | Player-games | Floor legs | Player-games |
|---|---:|---:|---:|---:|
| Points | 41,441 | 15,835 | 2,610 | 2,271 |
| Rebounds | 43,807 | 15,807 | 2,203 | 1,783 |
| Assists | 42,861 | 15,776 | 1,178 | 986 |

### 1.4 Flag cuts

Cuts are the 80th percentiles over the whole panel (a threshold choice that uses no outcome; finer bands are printed in section 4).

| Flag | Rule |
|---|---|
| TEMPO_UP | `(tf.tempo + of.tempo) / 2 >= 72.25` |
| SOFT_DEF | `of.de >= 1.096` |
| MIN_UNSTABLE | `cvm >= 0.303` |
| MIN_TREND | `l3 − pmin >= 4` |
| HIGH_TOTAL | `ou >= 155.5` |

Panel quantiles for reference: mean tempo 20/50/80% = 68.08 / 70.03 / 72.25; `of.de` = 0.960 / 1.028 / 1.096; `cvm` 33/50/67/80% = 0.186 / 0.222 / 0.261 / 0.303; `l3 − pmin` 10/90% = −3.27 / +4.33; implied team total 20/50/80% = 67 / 74 / 81; total 50/80% = 147.5 / 155.5.

## 2. Walk-forward results (points only)

### 2.1 Metrics

| Cell | Test legs | Player-games | Hit rate | Brier `pe` | Brier `p0` | Log loss `pe` | Log loss `p0` | Brier `p0 − pe` (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Points breakout, 4 folds | 37,920 | 14,500 | 6.03% | 0.0581 | 0.0539 | 0.2283 | 0.2041 | −0.0042 (0.0002) |
| Points breakout, last fold | 9,937 | 3,821 | 6.03% | 0.0576 | 0.0540 | 0.2257 | 0.2038 | −0.0036 (0.0002) |
| Points floor, 4 folds | 2,365 | 2,056 | 80.59% | 0.1601 | 0.1545 | 0.5136 | 0.4851 | −0.0056 (0.0019) |
| Points floor, last fold (590 of 598 rows) | 590 | 511 | 82.71% | 0.1439 | 0.1425 | 0.4711 | 0.4568 | −0.0014 (0.0023) |

Fold sizes, breakout: train 3,521 / 13,973 / 23,429 / 31,504; test 10,452 / 9,456 / 8,075 / 9,937. Floor: train 237 / 943 / 1,532 / 2,012; test 706 / 589 / 480 / 598.

Rebounds, assists and every `p1` column: not computed.

### 2.2 Calibration, points breakout, `p0` (out of fold)

| `p0` bin | n | Mean predicted | Observed |
|---|---:|---:|---:|
| 0–2% | 10,535 | 1.29% | 0.99% |
| 2–4% | 8,316 | 2.89% | 2.85% |
| 4–6% | 4,528 | 4.92% | 4.55% |
| 6–8% | 3,229 | 6.98% | 7.49% |
| 8–12% | 4,758 | 9.89% | 10.24% |
| 12–20% | 5,616 | 15.46% | 14.94% |
| 20–35% | 938 | 21.65% | 18.44% |

Same legs by `pe`:

| `pe` bin | n | Mean predicted | Observed |
|---|---:|---:|---:|
| 0–6% | 16,800 | 4.85% | 3.57% |
| 6–12% | 9,171 | 7.04% | 3.86% |
| 12–20% | 7,340 | 15.13% | 9.39% |
| 20–35% | 4,227 | 24.58% | 13.60% |
| 35%+ | 382 | 38.13% | 18.32% |

Observed breakout rates run a quarter to a half below the window frequency in every bin. Points floor, pooled: mean `p0` 79.90%, mean `pe` 83.99%, observed 80.59% (no finer floor bins were computed).

### 2.3 Frozen weights (fold 4, trained on blocks 0–3)

Order `[1, z, z^2, log(mu + 1) − 2]`.

| Cell | Weights | By fold 1 → 4 |
|---|---|---|
| Points breakout | `[0.551, −1.140, 0.039, −0.961]` | `[0.433, −0.967, 0.014, −1.123]`, `[0.703, −1.201, 0.052, −1.069]`, `[0.554, −1.148, 0.043, −0.982]`, `[0.551, −1.140, 0.039, −0.961]` |
| Points floor | `[0.262, −0.432, 0.118, −0.027]` | `[−0.280, −0.790, −0.035, 0.418]`, `[−1.228, −1.400, −0.143, 0.632]`, `[0.188, −0.418, 0.123, 0.060]`, `[0.262, −0.432, 0.118, −0.027]` |

The breakout weights are stable from fold 2 on. The floor weights are not (237 to 2,012 training legs); treat the floor model as unfit for use.

## 3. Flags in the breakout region

### 3.1 Against `p0`, points, out of fold

| Flag | n on | Observed on | Mean `p0` on | Observed − `p0` (SE) | Lift obs / `p0` | n off | Observed off | Observed − `p0` off (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TEMPO_UP | 7,097 | 6.72% | 6.33% | +0.40 pp (0.38) | 1.06 | 30,823 | 5.88% | −0.34 pp (0.14) |
| SOFT_DEF | 7,194 | 6.92% | 6.26% | +0.66 pp (0.33) | 1.11 | 30,726 | 5.83% | −0.41 pp (0.14) |
| MIN_UNSTABLE | 7,696 | 5.80% | 6.16% | −0.36 pp (0.31) | 0.94 | 30,224 | 6.09% | −0.17 pp (0.15) |
| MIN_TREND | 4,733 | 5.94% | 6.23% | −0.29 pp (0.46) | 0.95 | 33,187 | 6.05% | −0.19 pp (0.12) |
| HIGH_TOTAL | 8,514 | 7.05% | 6.28% | +0.76 pp (0.28) | 1.12 | 29,406 | 5.74% | −0.49 pp (0.14) |

HIGH_TOTAL (2.7 SE) and SOFT_DEF (2.0 SE) lift points breakouts by about a tenth. TEMPO_UP is within one SE. The two minutes flags do nothing for points.

### 3.2 Flag on against flag off, all three stats, all dates (`pe` is near equal on both sides)

Observed breakout rate; n in brackets.

| Flag | Points on | Points off | Rebounds on | Rebounds off | Assists on | Assists off |
|---|---:|---:|---:|---:|---:|---:|
| TEMPO_UP | 6.73% (8,003) | 5.91% (33,438) | 5.65% (8,491) | 5.24% (35,316) | 2.39% (8,198) | 2.23% (34,663) |
| SOFT_DEF | 7.14% (8,039) | 5.81% (33,402) | 6.07% (8,481) | 5.14% (35,326) | 3.00% (8,305) | 2.09% (34,556) |
| MIN_UNSTABLE | 5.99% (8,353) | 6.09% (33,088) | 5.68% (8,873) | 5.23% (34,934) | 1.99% (8,977) | 2.33% (33,884) |
| MIN_TREND | 5.89% (4,941) | 6.10% (36,500) | 6.05% (5,269) | 5.22% (38,538) | 2.66% (5,197) | 2.21% (37,664) |
| HIGH_TOTAL | 7.07% (9,251) | 5.78% (32,190) | 5.58% (9,821) | 5.25% (33,986) | 2.81% (9,489) | 2.11% (33,372) |

Observed − `pe`, on / off (clustered SE of each side 0.2 to 0.5 pp):

| Flag | Points | Rebounds | Assists |
|---|---|---|---|
| TEMPO_UP | −3.81 (0.39) / −4.04 (0.17) | −4.25 (0.47) / −4.41 (0.21) | −5.29 (0.30) / −4.97 (0.21) |
| SOFT_DEF | −2.92 (0.34) / −4.26 (0.18) | −3.70 (0.40) / −4.54 (0.23) | −4.36 (0.30) / −5.19 (0.21) |
| MIN_UNSTABLE | −4.37 (0.32) / −3.90 (0.18) | −4.57 (0.35) / −4.33 (0.24) | −5.15 (0.27) / −5.00 (0.21) |
| MIN_TREND | −4.45 (0.40) / −3.94 (0.17) | −3.63 (0.47) / −4.48 (0.22) | −4.33 (0.37) / −5.12 (0.21) |
| HIGH_TOTAL | −3.23 (0.30) / −4.22 (0.17) | −4.02 (0.41) / −4.49 (0.22) | −4.62 (0.28) / −5.14 (0.22) |

Ratio of on to off rates: SOFT_DEF 1.23 (points), 1.18 (rebounds), 1.44 (assists); HIGH_TOTAL 1.22, 1.06, 1.33; TEMPO_UP 1.14, 1.08, 1.07; MIN_TREND 0.97, 1.16, 1.20; MIN_UNSTABLE 0.98, 1.09, 0.85.

Pooled region summary (all dates): points breakout base 6.07%, mean `pe` 10.07%, Brier `pe` 0.0586 against 0.0570 for the in-sample constant. Rebounds 5.32%, 9.70%, 0.0528 against 0.0504. Assists 2.26%, 7.29%, 0.0253 against 0.0221. **The raw window frequency is worse than a constant in every breakout cell.**

## 4. Finer bands on both sides of each cut (observed breakout rate, n)

Tempo bands `<68 | 68–70 | 70–71.25 | 71.25–72.25 | 72.25–73.5 | 73.5+` (cut at 72.25):

| Stat | <68 | 68–70 | 70–71.25 | 71.25–72.25 | 72.25–73.5 | 73.5+ |
|---|---:|---:|---:|---:|---:|---:|
| Points | 5.22% (8,008) | 5.83% (12,892) | 6.66% (8,153) | 6.04% (4,385) | 6.36% (3,757) | 7.07% (4,246) |
| Rebounds | 5.15% (8,401) | 5.25% (13,645) | 5.44% (8,614) | 5.00% (4,656) | 5.61% (3,958) | 5.69% (4,533) |
| Assists | 1.91% (8,315) | 2.26% (13,435) | 2.35% (8,415) | 2.51% (4,498) | 2.31% (3,848) | 2.46% (4,350) |

Opponent defensive efficiency `<0.96 | 0.96–1.03 | 1.03–1.065 | 1.065–1.096 | 1.096–1.13 | 1.13+` (cut at 1.096):

| Stat | <0.96 | 0.96–1.03 | 1.03–1.065 | 1.065–1.096 | 1.096–1.13 | 1.13+ |
|---|---:|---:|---:|---:|---:|---:|
| Points | 5.09% (8,371) | 5.86% (13,099) | 6.08% (7,074) | 6.57% (4,858) | 7.22% (3,131) | 7.09% (4,908) |
| Rebounds | 4.69% (8,820) | 4.91% (13,887) | 5.44% (7,521) | 6.10% (5,098) | 6.27% (3,317) | 5.95% (5,164) |
| Assists | 1.79% (8,584) | 1.98% (13,608) | 2.21% (7,342) | 2.69% (5,022) | 3.02% (3,275) | 2.98% (5,030) |

Minutes CV `<0.186 | 0.186–0.26 | 0.26–0.303 | 0.303–0.36 | 0.36+` (cut at 0.303):

| Stat | <0.186 | 0.186–0.26 | 0.26–0.303 | 0.303–0.36 | 0.36+ |
|---|---:|---:|---:|---:|---:|
| Points | 6.12% (13,633) | 5.86% (13,937) | 6.60% (5,518) | 6.03% (4,479) | 5.94% (3,874) |
| Rebounds | 5.10% (14,359) | 5.35% (14,683) | 5.24% (5,892) | 5.86% (4,724) | 5.47% (4,149) |
| Assists | 2.52% (13,581) | 2.31% (14,445) | 1.98% (5,858) | 1.80% (4,772) | 2.21% (4,205) |

Minutes trend `l3 − pmin`: `<−4 | −4..−2 | −2..2 | 2..4 | 4..6 | 6+` (cut at 4):

| Stat | <−4 | −4..−2 | −2..2 | 2..4 | 4..6 | 6+ |
|---|---:|---:|---:|---:|---:|---:|
| Points | 5.16% (2,694) | 6.24% (5,031) | 6.03% (20,942) | 6.50% (7,833) | 5.65% (3,450) | 6.44% (1,491) |
| Rebounds | 4.72% (2,882) | 4.62% (5,326) | 5.37% (22,094) | 5.39% (8,236) | 6.18% (3,671) | 5.76% (1,598) |
| Assists | 1.49% (2,880) | 2.20% (5,222) | 2.30% (21,509) | 2.22% (8,053) | 2.48% (3,625) | 3.05% (1,572) |

Closing total `<140 | 140–147.5 | 147.5–152 | 152–155.5 | 155.5–160 | 160+` (cut at 155.5):

| Stat | <140 | 140–147.5 | 147.5–152 | 152–155.5 | 155.5–160 | 160+ |
|---|---:|---:|---:|---:|---:|---:|
| Points | 5.67% (8,712) | 6.05% (11,412) | 5.70% (8,375) | 5.45% (3,691) | 6.42% (4,377) | 7.65% (4,874) |
| Rebounds | 5.36% (9,134) | 5.41% (12,117) | 5.08% (8,836) | 4.85% (3,899) | 5.44% (4,592) | 5.70% (5,229) |
| Assists | 1.98% (9,078) | 2.15% (11,846) | 2.11% (8,671) | 2.25% (3,777) | 2.52% (4,487) | 3.08% (5,002) |

Reading of the bands:

- **Opponent defence is a gradient, not a cut.** The rate rises through every band for all three stats and flattens above 1.13. Use it as a continuous term.
- **Tempo is not monotone around the cut for points** (70–71.25 is above 72.25–73.5). The quintile flag is a threshold artefact for points; the only clear step is the slowest band.
- **Total:** the points and assists effect sits at 160+; 152–155.5 is the lowest band for points and rebounds. A 155.5 cut mixes a flat band with the live one.
- **Minutes CV:** flat for points and rebounds, and it goes the wrong way for assists.
- **Minutes trend:** no pattern for points; a rise for rebounds from +4 and for assists at +6; the −4 band is lowest for points and assists.

## 5. Floors and minutes stability

Legs in the floor region with `pe >= 0.90`: the player cleared the rung in every game of the window (5 of 5 up to 10 of 10). `p0 >= 0.90` floors were not computed.

| Stat | n | Observed | Mean `pe` |
|---|---:|---:|---:|
| Points | 920 | 83.70% | 93.76% |
| Rebounds | 985 | 85.38% | 93.85% |
| Assists | 770 | 90.39% | 94.04% |

By condition (observed, n, observed − `pe` with clustered SE):

| Split | Points | Rebounds | Assists |
|---|---|---|---|
| CV < 0.186 | 83.61% (604), −10.2 pp (2.0) | 87.16% (522), −6.8 pp (1.9) | 89.56% (479), −4.5 pp (1.4) |
| CV 0.186–0.261 | 85.02% (247), −8.8 pp (2.6) | 83.84% (359), −10.0 pp (2.0) | 93.01% (229), −1.0 pp (1.9) |
| CV >= 0.261 | 79.71% (69), −13.5 pp (5.2) | 81.73% (104), −11.8 pp (4.6) | 87.10% (62), −6.9 pp (4.5) |
| Last-3 minutes more than 4 below mean | 74.07% (27), −20.5 pp (8.9) | 81.82% (22), −13.1 pp (8.0) | 81.25% (32), −13.7 pp (7.9) |
| Otherwise | 83.99% (893), −9.8 pp (1.4) | 85.46% (963), −8.4 pp (1.6) | 90.79% (738), −3.2 pp (1.0) |
| Abs spread 15+ | 83.00% (200), −11.0 pp (3.2) | 83.65% (208), −10.4 pp (3.0) | 90.52% (211), −3.7 pp (2.3) |
| Abs spread under 15 | 83.89% (720), −9.8 pp (1.4) | 85.84% (777), −8.0 pp (1.8) | 90.34% (559), −3.7 pp (1.4) |

- **A perfect 10-game record is not a 90% floor in NCAAB.** Points floors that never missed in the window hit 83.7%, rebounds 85.4%. Only assists reach 90%.
- High minutes CV costs 4 to 5 points on points and rebounds floors (within noise: n 69 and 104).
- A falling minutes trend costs about 10 points on points and assists floors and about 4 on rebounds, on 22 to 32 legs each (pooled by hand from the three rows: 20 + 18 + 26 = 64 of 81, 79.0%). Every one of those gaps is inside two standard errors.
- A 15+ spread does not move floors.

Points floor rule check against `p0` (out of fold, all floor legs, not only 90%+): TEMPO_UP on 84.07% against `p0` 80.24% (n 565, +3.8 pp, SE 1.6); SOFT_DEF on 84.46% against 80.24% (n 444, +4.2 pp, SE 1.7); HIGH_TOTAL on 83.15% against 80.35% (n 736, +2.8 pp, SE 1.4); MIN_UNSTABLE on 75.86% against 77.73% (n 87, −1.9 pp, SE 4.4); MIN_TREND up 83.73% against 79.44% (n 209, +4.3 pp, SE 2.7).

## 6. NO-ceiling legs

### 6.1 Points, `1 − p0 >= 0.92`, out of fold

26,608 legs. NO hit 97.03% against a mean model NO probability of 96.90%.

| Flag | n on | NO hit on | Observed − `p0` on, YES side (SE) | n off | NO hit off | Observed − `p0` off (SE) |
|---|---:|---:|---:|---:|---:|---:|
| TEMPO_UP | 4,951 | 96.73% | +0.12 pp (0.29) | 21,657 | 97.10% | −0.19 pp (0.11) |
| SOFT_DEF | 5,047 | 96.83% | +0.08 pp (0.23) | 21,561 | 97.08% | −0.18 pp (0.12) |
| MIN_UNSTABLE | 5,475 | 97.37% | −0.25 pp (0.27) | 21,133 | 96.95% | −0.10 pp (0.11) |
| MIN_TREND | 3,324 | 97.11% | −0.17 pp (0.37) | 23,284 | 97.02% | −0.13 pp (0.12) |
| HIGH_TOTAL | 5,947 | 96.47% | +0.38 pp (0.24) | 20,661 | 97.20% | −0.28 pp (0.12) |

No flag moves a points NO leg by as much as one point. HIGH_TOTAL is the largest (0.73 pp between on and off).

### 6.2 All three stats, `pe <= 0.08` (rung never reached in a window of 6+ games), all dates

| Stat | n | NO hit | `1 − pe` |
|---|---:|---:|---:|
| Points | 24,483 | 96.34% | 94.57% |
| Rebounds | 26,739 | 96.60% | 94.58% |
| Assists | 32,407 | 98.39% | 94.61% |

NO hit with the flag on / off (n on / n off; clustered SE on each side 0.2 to 0.4 pp):

| Flag | Points | Rebounds | Assists |
|---|---|---|---|
| TEMPO_UP | 95.87% / 96.45% (4,426 / 20,057) | 95.74% / 96.80% (4,978 / 21,761) | 98.42% / 98.38% (5,755 / 26,652) |
| SOFT_DEF | 96.00% / 96.43% (4,722 / 19,761) | 96.11% / 96.72% (5,112 / 21,627) | 97.92% / 98.49% (6,167 / 26,240) |
| MIN_UNSTABLE | 96.92% / 96.20% (4,835 / 19,648) | 96.75% / 96.56% (5,141 / 21,598) | 98.64% / 98.32% (6,928 / 25,479) |
| MIN_TREND | 96.69% / 96.30% (2,995 / 21,488) | 96.37% / 96.63% (3,388 / 23,351) | 98.12% / 98.43% (4,263 / 28,144) |
| HIGH_TOTAL | 95.86% / 96.48% (5,342 / 19,141) | 96.01% / 96.77% (6,021 / 20,718) | 98.09% / 98.47% (6,981 / 25,426) |

The largest gap is 1.06 pp (rebounds, TEMPO_UP). Flags cost a NO-ceiling leg half a point to one point; none turns a 96% leg into a 90% leg.

## 7. Caveats

1. **Not a full walk-forward for rebounds, assists or context.** See section 0. Sections 3.2, 4, 5 and 6.2 compare observed rates with a point-in-time window frequency over all dates. No weight was fitted on those legs, so they are leak-free, but they are not out-of-fold model scores.
2. **Flag cuts** are panel-wide 80th percentiles.
3. **As-of team rates are raw**, not opponent-adjusted, and need 3 earlier games. November rows rest on 3 to 6 games per team.
4. **Player windows include games against non-Division-I opponents** (the box exists for those games), which inflates some window means. Scored rows are lined games only.
5. **Tempo** is the game-level `pace40` from the CLA-044 table averaged over a team's earlier games.
6. **Minutes** are whole minutes from the ESPN box. Players with zero minutes have no row, so a missed game is invisible except through `gap`.
7. **No price was used.** No NCAAB player-prop quote (Kalshi, Dabble or a book) was joined, so nothing here says a flag beats a market. Whether any NCAAB player prop is placeable was not checked in this pass.
8. **One season, 40 dates.** The season starts in November, so the first test block is trained on 8 dates.
9. `ncaab_oof0.jsonl` ends with a truncated line (the process was stopped mid-write); read it with `jq -R 'try fromjson catch empty'`.

## 8. Files

| File | Content |
|---|---|
| `ncaab_pg.jsonl` | Panel, 17,291 rows |
| `ncaab_oof0.jsonl` | 8 weight rows, then out-of-fold rows with `pe`, `p0` and `raw` flag inputs: points breakout complete (37,920), points floor 2,365 of 2,373 |
| `ncaab_oof_pts.jsonl`, `ncaab_oof_reb.jsonl`, `ncaab_oof_ast.jsonl` | Empty (stopped fits) |
| `ncaab_README.md` | The jq programs |
