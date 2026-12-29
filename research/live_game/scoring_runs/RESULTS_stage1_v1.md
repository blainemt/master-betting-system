# Stage 1 results: NBA scoring-run prediction v1

Run: 2026-12-25, finished about 7:32 PM PT. Script `study_phase1.py --full --boot 1000`, runtime 418.9 s. Paper only. No database opened.
Prereg: `PREREG_nba_scoring_runs_v1.md` (written before any model was fit).

## Verdict

**Stage 1 FAILS the preregistered gate. Kill under section 7 of the prereg.** On the primary target `run8_300`, baseline+ALL vs baseline in STAGE 1 OOS (303 games, 55,146 rows):

- dBrier **-0.00012 [-0.00042, +0.00018]** (90% game-clustered)
- dLogLoss **-0.00059 [-0.00170, +0.00056]**
- AUROC 0.5999 -> 0.6039

Both intervals include 0, so the five feature families do not show an out-of-sample improvement over score margin, clock, possession, recent margin and pregame team strength. Stage 2 (Kalshi edge) is therefore descriptive only and was **not run**. Nothing is promoted. Confidence that there is no useful Stage 1 gain from these features as implemented: moderate-high.

## Data used

| Split | Games | Rows | lineup_ok games | run8_300 base rate |
|---|---:|---:|---:|---:|
| TRAIN (2025-26, before 2026-02-01 UTC) | 725 | 131,950 | 720 | 0.1502 |
| VALID (2025-26, Feb–Apr 2026) | 506 | 92,092 | 505 | 0.1538 |
| STAGE 1 OOS (2026-27, before Dec 1 PT) | 303 | 55,146 | 284 | 0.1511 |
| STAGE 2 pool (2026-27, Dec 1 PT onward; 146 with Kalshi prices) | 152 | 27,664 | 143 | 0.1380 |

4 All-Star/exhibition games excluded. 0 load failures.

## Primary target `run8_300`, baseline+ALL minus baseline

| Split | dBrier [90% CI] | dLogLoss [90% CI] | AUROC base -> ALL |
|---|---|---|---|
| VALID | -0.00041 [-0.00055, -0.00024] | -0.00150 [-0.00203, -0.00086] | 0.5969 -> 0.6065 |
| STAGE 1 OOS | -0.00012 [-0.00042, +0.00018] | -0.00059 [-0.00170, +0.00056] | 0.5999 -> 0.6039 |
| STAGE 2 pool (PBP only) | +0.00041 [-0.00010, +0.00088] | +0.00134 [-0.00041, +0.00310] | 0.5935 -> 0.5861 |

The gain seen inside 2025-26 (VALID) did not carry into 2026-27.

## Ablation, STAGE 1 OOS, dBrier vs baseline [90% CI]

| Target | +F1 lineup | +F2 fouls/bonus | +F3 turnovers | +F4 shot lag | +F5 fatigue | +ALL |
|---|---|---|---|---|---|---|
| `run8_180` | -0.00001 [-0.00008, +0.00007] | +0.00001 [-0.00001, +0.00003] | +0.00001 [-0.00001, +0.00003] | +0.00001 [-0.00000, +0.00001] | +0.00001 [-0.00000, +0.00002] | +0.00001 [-0.00007, +0.00010] |
| `run10_180` | +0.00000 [-0.00001, +0.00002] | +0.00000 [-0.00000, +0.00001] | +0.00000 [-0.00000, +0.00001] | +0.00000 [-0.00000, +0.00000] | -0.00000 [-0.00001, +0.00000] | +0.00001 [-0.00001, +0.00003] |
| `burst100_180` | +0.00000 [-0.00000, +0.00001] | +0.00000 [-0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | -0.00000 [-0.00000, +0.00000] | -0.00000 [-0.00000, +0.00000] | +0.00000 [-0.00000, +0.00001] |
| `burst122_180` | +0.00000 [-0.00000, +0.00001] | +0.00000 [-0.00000, +0.00000] | -0.00000 [-0.00001, +0.00000] | -0.00000 [-0.00000, -0.00000] | +0.00000 [-0.00000, +0.00000] | -0.00000 [-0.00001, +0.00001] |
| `run8_300` | -0.00010 [-0.00036, +0.00018] | +0.00002 [-0.00003, +0.00006] | +0.00007 [-0.00000, +0.00013] | +0.00000 [-0.00002, +0.00003] | -0.00007 [-0.00015, +0.00000] | -0.00012 [-0.00042, +0.00018] |
| `run10_300` | -0.00002 [-0.00013, +0.00010] | +0.00002 [-0.00002, +0.00005] | +0.00003 [-0.00001, +0.00008] | -0.00000 [-0.00002, +0.00001] | -0.00002 [-0.00006, +0.00001] | -0.00001 [-0.00015, +0.00012] |
| `burst100_300` | +0.00001 [-0.00000, +0.00001] | -0.00000 [-0.00000, +0.00000] | +0.00000 [+0.00000, +0.00001] | +0.00000 [-0.00000, +0.00000] | -0.00000 [-0.00001, -0.00000] | +0.00000 [-0.00001, +0.00001] |
| `burst122_300` | +0.00000 [-0.00002, +0.00002] | -0.00000 [-0.00001, +0.00000] | +0.00000 [-0.00001, +0.00001] | +0.00000 [-0.00000, +0.00000] | -0.00000 [-0.00001, +0.00000] | -0.00000 [-0.00002, +0.00002] |

On the primary target and the other run targets, no single family beats the baseline on STAGE 1 OOS with a 90% interval fully below 0. Two secondary burst cells have intervals just below 0, but the effects are negligible in size: `burst122_180` +F4 shot lag dBrier -0.0000022 [-0.0000043, -0.0000002], and `burst100_300` +F5 fatigue dBrier -0.0000029 [-0.0000058, -0.0000001]. Neither changes the verdict. Full per-model numbers, including ALL-minus-family rows and VALID / Stage 2 pool splits, are in `phase1_stage1_results.json`. Per-row OOS predictions: `phase1_oos_predictions.parquet`. Feature rows: `phase1_rows.parquet`.

## Notes and caveats

- The models are L2 logistic regressions, as preregistered. A nonlinear model could in principle find interactions these miss; that was not preregistered and is not claimed either way.
- Lineup strength is a prior-games on-court plus/minus proxy, not RAPM (no RAPM/EPM/DARKO on disk). Lineup reconstruction failed its consistency flag in 28 of 455 games of 2026-27.
- Shot quality is zone-average expected points only.
- Process note: during this run the kernel OOM-killed a different `python3` process (pid 2856794, about 3.1 GB RSS). I did not identify its owner and did not restart anything.
