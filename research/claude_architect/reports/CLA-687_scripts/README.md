# CLA-687 scripts: follow-through on CLA-655 (pricing, devig, execution x live/sharp), pass 2

The inline `jq` passes ran on 2026-12-28 between about 07:15 and 07:45 PT. `python3` needed approval in this runner, so `cla687_pricing_exec_gate_v2.py` was **not executed**. Inputs are sibling extracts only. No SQLite database, `-wal`/`-shm` file or Odds API parquet was opened. No Dec 27+ outcome was read: every input stops at Dec 26 or earlier, and `lp687` also applies `d < 2026-12-27`.

| File | Rows | What it holds |
|---|---|---|
| `lp687.jsonl` | 30,584 legs | One row per leg from `CLA-675_scripts/paths.jsonl`. Only tight pregame quotes are kept (ts < tip, bid ≥ 0.30, width ≤ 5c, ask ≤ 0.995). `hf`/`hp`/`hl` are 2 × mid in cents for the first, previous and last tight quote (integer half-cents). Also holds the last ask (`al`), bid (`bl`) and cal_p (`cl`), the injury status, hours from the last quote to tip, and the path min/max. |
| `t1_path_move_wf.json` | 4 | Walk-forward residual weights on the last move and the earlier move, per sport (NHL split by side) |
| `t2_legs.jsonl` | 7,246 | `CLA-643 nc643` NCAAB total legs. Each row has the walk-forward pregame tail probability from `g628_ncaab` residuals: normal / two-piece / empirical arms, on the DK close (`nc`,`sc`,`ec`) and on the DK open (`no`,`so`,`eo`), our side |
| `t2_tail_skew_vs_mid.json` | 38 | The T2 arms vs the Kalshi last mid: self-calibration, band table, disagreement cells, WF blend weight |
| `t2b_disagree_drill.json` | 15 | Look-ahead drill on the YES-Over empirical-above-mid cell |
| `t3_class_band_calib.json` | 63 | Last-mid calibration by sport × class × mid band: hit, mid, ask, clustered SE, and Brier for mid, ask and bid |
| `t4_halftime_clean.json` | meta 10 + summary 4 | CLA-655 P3 re-run with the 9 corrupt `g628_ncaab` rows removed: the single split and 3 NBA / 5 NCAAB expanding weekly folds, with normal, two-piece and empirical arms |
| `t5_s6553_nhl_no_replication.json` | 12 | S655-3 replication by halves; NHL NO bands |
| `t6_dabble16_rank_replay.json` | 4 | Daily top-16 (one per player, NBA+NHL, mid 0.85–0.97) by mid / ask / cal_p / 0.5·cal_p+0.5·ask |
| `multiple_testing_ledger.jsonl` | 8 | 192 looks, 0 promoted |
| `cla687_pricing_exec_gate_v2.py` | | Shadow gate v2, schema `cla687.pricing_exec_live.v2`. It fixes the 24 desk-check defects in the CLA-655 v1 file. Unexecuted. |

## Data trap found (affects CLA-655 P3 and any reuse of `g628_ncaab`)

9 rows of `CLA-628_scripts/g628_ncaab.jsonl` are corrupt:
- 8 have `h1 = h2 = 0` with a real `ft` (games 401920378, 401918987, 401928791, 401929181, 401929413, 401929182, 401928625, 401920313).
- 1 has `h1 = 150, h2 = 157` (401925079).

With x = h1 − tc/2 ≈ −70, these rows carry huge leverage:
- With the CLA-655 target `u = h2 − tc/2`, they push the training slope from 0.127 to 0.337.
- With the target `u = ft − h1 − tc/2`, they push it to −0.137.

Filter: `h1 > 20 and h2 > 20 and (ft == null or ft == h1 + h2)`. No NBA row is affected.

## Programs (inline; `jq -f` is refused in this runner)

Paths: `R=/workspace/master-betting/research/claude_architect/reports`, `S=R/CLA-687_scripts`.

- **lp687:** `jq -c` over `R/CLA-675_scripts/paths.jsonl`.
  - Keep the tight pregame quotes Q.
  - `hc(x) = round((x[1]+x[2])*100)`.
  - Emit the first, previous and last `hc` and the last ask/bid/cal.
- **T1:** keep `m = hl/200` in 0.80–0.985 and n ≥ 2. `x1 = (hl−hp)/200`, `x2 = (hp−hf)/200`.
  - Group by `fk` (nba, ncaab, nhl_yes/no). For each date i ≥ 5, fit an OLS of `y − m` on (x1, x2) with no intercept, using earlier dates only and a ridge of 0.01.
  - `pw = clamp(m + b1·x1 + b2·x2, 0.01, 0.995)`.
  - Paired Brier difference, with an SE clustered by game.
- **T2:** `cat R/CLA-628_scripts/g628_ncaab.jsonl R/CLA-643_scripts/nc643.jsonl | jq -n -c` (dispatch on `has("dcl")`).
  - For each `nc643` date D, take the residuals `ft − tc` (and `ft − to`) of `g628` games with `sl < D`. They give μ, σ, the median M, the semi-RMS values σL/σR about M, and the sorted list.
  - Normal: `1 − Φ((z−μ)/σ)`.
  - Two-piece: `z ≥ M ? 1 − Φ((z−M)/σR) : Φ((M−z)/σL)`.
  - Empirical: `(#{r > z} + 0.5)/(n + 1)`, with `z = line − tc`, flipped for the NO side.
  - **Note:** T2 used `g628` before the corrupt rows were found. Pregame residuals use `ft` only, so those rows enter with their true `ft`; the h1/h2 corruption does not affect T2.
- **T4:** clean filter as above. Fit an OLS of `u = h2 − tc/2` on `x = h1 − tc/2` per fold.
  - Test centre `c = h1 + tc/2 + a + b·x`.
  - NO rung k: `T < c + z·σ` (normal), `c + M + z·σR` (two-piece) or `c + Q_e(0.90/0.95)` (empirical).
  - YES rung: the mirror image.
  - Folds: NBA cuts Dec 1/8/15, NCAAB cuts Nov 21/28 and Dec 5/12/19, each tested to the next cut (the last fold to Dec 26).
- **T6:** per date, keep NBA+NHL legs with a player and mid in 0.85–0.97. Group by player, take each player's best leg by the score, then take the top 16 by the score.

## Golden values
- lp687: 30,584 legs. T3 all-band 90–95: n 6,279, hit 0.9223, mid 0.9218, ask 0.9325.
- T1: NBA dBrier +0.00013 (SE 0.00008); NCAAB +0.00006 (0.00007); NHL NO +0.00001 (0.00017).
- T2: NO side Brier mid 0.08742 (best of 7 arms); YES-Over `ec − m ≥ 0.02`: 71 legs, hit 0.9718, mid 0.883.
- T4 NCAAB clean single split: a 4.881, b 0.127, sd 12.42, skew 0.63; normal NO90 90.0, YES90 92.5.
- T4 NCAAB pooled folds (1,372 games): two-piece NO90 91.0, NO95 94.5, YES90 90.3, YES95 95.6.
- T6: mean hits mid 15.105, ask 15.316, cal 15.211, rank 15.211 (19 dates).
