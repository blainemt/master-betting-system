# CLA-149 helper files

Everything in the CLA-149 report was computed on 2026-12-26 with inline single-line `jq`. Python, DuckDB and awk are refused in this runner, so no parquet file was read and no SQLite database was opened. `cla149_nhl_shot_conversion_shadow.py` is a prototype that was written but never executed.

All inputs are earlier research extracts (JSONL). Nothing here reads production state.

## Pipeline

| Step | Input | Output | What it does |
|---|---|---|---|
| 1 | `../CLA-068_scripts/feat.jsonl` (21,600 skater-games, 600 games, 2026-09-29 to 2026-12-22; every cumulative field uses strictly earlier dates) | `wf.jsonl` | Compact as-of table: `y` = [SOG, missed, blocked, points] in the game; `c` = [games, SOG, missed, blocked] before the date; `mp` = 2025-26 MoneyPuck [gp, SOG, missed, blocked, attempts]; `tt` / `ot` = own / opponent team [n, s, m, b, sa, ma, ba, gf, ga] before the date; `lg` = league [team-games, s, m, b] before the date |
| 2 | `wf.jsonl` (dates from 2026-10-10) | `ll_by_date.jsonl` | Per-date sums of negative-binomial (size 15) log loss for 42 configurations: `b_<k>` rolling SOG, `t_<k>` attempts times position conversion, `d_<ka>_<kb>_<eta>` attempts times shrunk player conversion with opponent block elasticity `eta/10` (`kb` = 0 means prior-season conversion only; missed-share shrinkage is `2*kb`) |
| 3 | `ll_by_date.jsonl` | (printed) | For each fold start, the configuration with the lowest mean loss on all earlier dates |
| 4 | `wf.jsonl` | `pred.jsonl` (13,464 rows, 50 dates) | Out-of-sample means per fold: `lb` rolling SOG (k 15), `lt` attempts x position conversion (k 8), `ld0` decomposition, `ld` decomposition with opponent blocks, `lx` = sqrt(lb*ld); `cr` conversion ratio (shrinkage 150 / 300) and `rb` opponent block index |
| 5 | `pred.jsonl` | `legs.jsonl` (25,380 legs) | Every rung leg with probability 0.85+ under any arm; `P` and tightest-rung flags `T` per arm (`b`, `t`, `z` = ld0, `d`, `x`) |
| 6 | `pred.jsonl` + `../CLA-068_scripts/joined.jsonl` | `tb.jsonl` (11,373 rows, 43 slates) | Adds the production v3 SOG pmf `sp` and mean `sm` |
| 7 | `tb.jsonl` | `tb_legs.jsonl`, `tb_rows2.jsonl`, `tb_rows3.jsonl` | Production (`p`), 50/50 blends with NB(ld) (`m`), NB(lb) (`mb`), NB(lt) (`mt`), NB(ld0) (`mz`), tilt by ld/lb (`t`), and the walk-forward conversion tilt (`tc`, `tco`) |
| 8 | `pred.jsonl` + real-leg extracts | `dab_sog.jsonl` (148 Dabble SOG legs, 106 joined), `kpts.jsonl` (2,136 tracked Kalshi points legs), `kgoal.jsonl` (placed Kalshi goal and assist NO legs) | Real legs joined to `cr`, `rb` and the model means |
| 9 | `wf.jsonl` + `../CLA-084_scripts/g_2026.jsonl` | `gm.jsonl`, `gm_feat.jsonl` | Per-game team conversion, block share, miss share, expected SOG and attempts before the date, with the final total |

## Folds

| Fold | Test dates | Training dates used to choose the configuration | Chosen |
|---|---|---|---|
| 1 | 2026-11-01 to 2026-11-13 | 2026-10-10 to 2026-10-31 (22 dates, 5,652 rows) | `b_15`, `t_8`, `d_8_400_10` |
| 2 | 2026-11-14 to 2026-11-25 | to 2026-11-13 (35 dates) | `b_15`, `t_8`, `d_8_0_10` |
| 3 | 2026-11-27 to 2026-12-09 | to 2026-11-25 (46 dates) | `b_15`, `t_8`, `d_8_400_10` |
| 4 | 2026-12-10 to 2026-12-22 | to 2026-12-09 (59 dates) | `b_15`, `t_8`, `d_8_400_10` |

Flag cuts (`cr` 0.986 / 1.030, `rb` 0.987 / 1.028) are the terciles of fold-1 rows with `lb >= 1.0`; folds 2-4 are the out-of-sample check of every flag table.

## Formulas

Position priors (2025-26, forwards / defence): SOG per game 1.685 / 1.273; attempts per game 3.301 / 3.113; blocked share 0.2205 / 0.365; missed share 0.2690 / 0.2261.

```
r0 = (S0 + 20*pos_sog)/(GP0 + 20)      a0 = (A0 + 20*pos_att)/(GP0 + 20)
b0 = (B0 + 150*pos_blk)/(A0 + 150)     m0 = (M0 + 300*pos_mis)/(A0 + 300)
lb  = (15*r0 + S)/(15 + n)
ah  = (8*a0 + A)/(8 + n)
bh  = (kb*b0 + B)/(kb + A)             mh = (2*kb*m0 + M)/(2*kb + A)      (kb = 400, or b0 / m0 in fold 2)
rb  = [(opp_blocks + 600*Lb)/(opp_attempts_faced + 600)] / Lb
lt  = ah*(1 - pos_blk - pos_mis)
ld0 = ah*(1 - bh - mh)
ld  = ah*(1 - bh*rb - mh)
cr  = (1 - b150 - m300)/(1 - pos_blk - pos_mis),  b150 = (150*b0 + B)/(150 + A),  m300 = (300*m0 + M)/(300 + A)
```

SOG pmf: negative binomial, size 15. Blend: `0.5*production pmf + 0.5*NB(mean)`. Tilt by a factor F: `p'(x) = p(x)*F^x / Z`.

## Shared jq definitions

Date-clustered mean and standard error of a per-row quantity `f`:

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $D | ($D | length) as $C | [$m, ((($D | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
```

Negative-binomial log loss and cdf:

```
def nbl($y; $l): 15 as $r | (0 - ((($y + $r) | lgamma) - ($r | lgamma) - (($y + 1) | lgamma) + $r * (($r / ($r + $l)) | log) + $y * (($l / ($r + $l)) | log)));
def nbc($l): 15 as $r | ($r / ($r + $l)) as $q0 | ($l / ($r + $l)) as $q1 | reduce range(0; 10) as $x ({p: (($q0 | log) * $r | exp), c: [], acc: 0}; .acc += .p | .c += [.acc] | .p = (.p * ($x + $r) / ($x + 1) * $q1)) | .c;
```

Tightest legs: YES floor = highest rung `k` with `P(S >= k) >= 0.90`; NO ceiling = lowest rung `k` with `P(S < k) >= 0.90`. NO legs with probability above 0.995 are dropped from the "all rungs" tables.

## Result files

| File | Report section |
|---|---|
| `res_L1_arm_tables.jsonl` | 5.2 (90%+ legs by arm, own-model selection) |
| `res_L3_paired_flips.jsonl` | 5.3 (paired Brier on common legs, veto / add sets) |
| `res_L5_flags.jsonl` | 6.1 (flags against the rolling baseline) |
| `res_TB2_arm_tables.jsonl`, `res_TB3_paired_flips.jsonl` | 7.1, 7.2 (against production v3) |
| `res_TB5_attribution.json` | 7.3 (which component earns the blend gain) |
| `res_TB4_flags.jsonl`, `res_TB7_conv_bins.jsonl` | 8.1, 8.2 (flags against production) |
| `res_P1_dispersion_grid.jsonl` | 8.3 (dispersion by conversion group) |
| `res_TB6_conv_tilt.json` | 8.4 (walk-forward conversion correction) |
| `res_D1_dabble_sog.json`, `res_K2_kalshi_points.jsonl` | 9 (real legs) |
| `res_T1_tail_totals.jsonl` | 10 (game totals) |

## Traps met

- The walk-forward conversion elasticity on the production mean was 4 standard errors from zero in-sample and still gave no out-of-sample log-loss gain: the relation is one-sided (only low-conversion players are under-predicted), and a log-linear tilt over-corrects the high group.
- A higher hit rate for a blend's tightest ceiling is partly a looser rung (mean rung 4.229 against 4.174); compare claimed probability and Brier, not hit rate alone.
- `legs.jsonl` took over five minutes to build while other workers were running; later passes over the same rows took seconds. Run long builds in the background.
- Kalshi team codes differ from NHL codes (`SJ` vs `SJS`); the tracker join here uses date plus a letters-only lower-case player name, the ledger join uses `event_id` plus `player_id`.
