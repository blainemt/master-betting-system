# NCAAB Rest Differential & Roster-Continuity Drift (`scout-2026-12-02-144`, `147`)

- **Preregistration committed first**: `1e9884249` (`PREREG.md`, before any outcome joining, fitting, or 2026-27 scoring).
- **Script & raw outputs**: `run_tests.py`, `results.json`.
- **Parity check** (vs `data/cbb/features.parquet`, using exact direct normal equations via `spsolve`):
  - 2026-27 through Dec 1 (`n=1,709`): `max |raw_margin diff| = 1.28e-05`, `max |min_games diff| = 0`, `max |home_continuity diff| = 0.0`.
  - 2024–2026: `max |raw_margin diff| = 2.30e-05`, `max |home_continuity diff| = 0.0`.
  - (Small `~1e-5` difference vs `features.parquet` comes from `spsolve` solving the normal equations to machine precision vs `lsqr` stopping at `atol=1e-7`.)
- **Data span** (completed D-I-vs-D-I games, read-only `data/cbb/` updated Dec 23 2026):
  - 2024: `5,723` D-I final (`5,434` w/ close, 2023-11-06..2024-04-08)
  - 2025: `5,759` D-I final (`5,757` w/ close, 2024-11-04..2025-04-07)
  - 2026: `5,752` D-I final (`5,714` w/ close, 2025-11-03..2026-04-06)
  - 2027 holdout: `2,228` D-I final (`2,227` w/ close, 2026-11-01..2026-12-23)

---

## Test 1 — `scout-2026-12-02-144`: NCAAB Rest Differential

### Verdict: `FAIL_KILL` (strict prereg rule: 2024–2026 Flag A Wilson 95% CI includes 50.0%) — **with notable forward-watch signal on Flag A binary**

- **Definitions tried**: 3 (`Flag A`, `Flag N`, `rest_diff_clip`), Bonferroni factor = 2 for primary hypotheses.
- **Continuous rest diff (`rest_diff_clip = clip(home_gap - away_gap, -5, 5)`)**: **dead zero** against both close and model:
  - vs close (2024–26, `n=16,265`): `beta = +0.0328 pts/day` (`se_cl = 0.0453`, boot `[-0.0530, +0.1204]`); 2027 (`n=2,012`): `+0.0915` (`[-0.1086, +0.3067]`).
  - vs model (2024–26, `n=16,580`): `beta = -0.0090 pts/day` (`se_cl = 0.0474`, boot `[-0.1039, +0.0848]`); 2027 (`n=2,013`): `-0.0007` (`[-0.2202, +0.2170]`).
  - Adding `beta_rest * rest_diff_clip` to `cal_margin` on 2027: MAE `10.2344 -> 10.2342` (`dMAE = -0.0001 [-0.0010, +0.0007]`). Do NOT add continuous rest diff to the model.
- **Null rules** (all flat/dead as expected):
  - `Flag N` (`gap >= 4` vs `opp == 3`): 2024–26 `1487-1418-1 (51.19%)`, ROI `-2.31%`; 2027 `265-307-0 (46.33%)`, ROI `-11.56%`.
  - `Flag A2` (`gap >= 3` vs `opp == 2`): 2024–26 `483-504-2 (48.94%)`, ROI `-6.57%`.
  - `opp_gap == 0` sensitivity: `0` games in 2024–2026 (no same-day D-I doubleheaders).
  - `gap_all` sensitivity (including non-D-I games): 2024–26 `194-161-0 (54.65%)`, Wilson `[49.4%, 59.7%]`, ROI `+4.05%` (virtually identical).
- **Binary `Flag A` (`gap >= 3` vs `opp played yesterday gap == 1`)** — every single season >50% ATS, positive vs model, strong 2027 holdout (small `n`):

| Split | W-L-P | ATS Win% | Wilson 95% CI | Avg BE | ROI/$ (boot 95% CI) | Mean m−close |
|---|---|---:|---|---:|---|---:|
| 2024 | 59-44-0 | 57.28% | [47.64%, 66.40%] | 52.60% | +8.85% [-8.27%, +28.54%] | +1.00 |
| 2025 | 69-56-0 | 55.20% | [46.46%, 63.63%] | 52.39% | +5.25% [-15.75%, +26.17%] | +0.57 |
| 2026 | 69-64-0 | 51.88% | [43.46%, 60.20%] | 52.36% | -1.16% [-14.70%, +14.01%] | -0.28 |
| **Train 2024–26** | **197-164-0** | **54.57%** | **[49.41%, 59.63%]** | **52.44%** | **+3.92% [-6.21%, +14.62%]** | **+0.38** |
| **Holdout 2027** | **19-7-0** | **73.08%** | **[53.92%, 86.30%]** | **52.48%** | **+39.38% [+12.30%, +73.59%]** | **+2.08** |
| 2027 post-Dec-2 | 7-1-0 | 87.50% | [52.91%, 97.76%] | 52.47% | +67.22% [+41.65%, +95.07%] | +4.00 |

- **OLS `flag_a_signed`**:
  - vs close: 2024–26 `+0.5690 pts` (`se_cl = 0.6064`, boot `[-0.67, +1.98]`); 2027 `+2.1968 pts` (`se_cl = 1.7061`, boot `[-1.16, +6.06]`).
  - vs model: 2024–26 **`+1.4958 pts`** (`se_cl = 0.6417`, `t = +2.33`, boot **`[+0.15, +2.98]`**); 2027 `+4.1193 pts` (`se_cl = 2.2311`, boot `[-0.03, +9.49]`).
- **Site breakdown** (exploratory, small non-neutral `n`):
  - `home_rested`: 2024–26 `15-7 (68.18%)`, ROI `+29.58%`; 2027 `10-2 (83.33%)`, ROI `+59.77%` (pooled `25-9 = 73.5%`).
  - `away_rested`: 2024–26 `4-4 (50.00%)`; 2027 `2-1 (66.67%)`.
  - `neutral_rested` (tournaments): 2024–26 `178-153 (53.78%)`, ROI `+2.39%`; 2027 `7-4 (63.64%)`, ROI `+19.27%`.
- **Interpretation**: Formally `FAIL_KILL` because 2024–26 Wilson lower bound is `49.41%` (0.59 pp short of 50%). Do NOT wire a live adjustment yet. However, unlike the flat null rules, `Flag A` is positive in all 4 seasons (`2024..2027`) and clears 0 vs our model (`t=2.33`), making it a worthy candidate for a dedicated **paper-only forward watch** through March 2027 tournament play.

---

## Test 2 — `scout-2026-12-02-147`: NCAAB Roster-Continuity Drift & Carry-Over Refit

### Verdict: `FAIL_KILL` (portal hypothesis of *lowering* `b` is decisively falsified!) — **major opposite-direction finding: raise retention `(a, b)`!**

### Part A — Mean Continuity & Slopes by Season
- **Mean continuity fell sharply** in the portal era:
  - `2024`: all `0.4444` (high-major `0.4353`, other `0.4468`) — source: `earlier_games_returning_minutes`
  - `2025`: all `0.3795` (high-major `0.3591`, other `0.3858`)
  - `2026`: all `0.2737` (high-major `0.2549`, other `0.2795`)
  - `2027`: all `0.2728` (high-major `0.2961`, other `0.2656`) — source: as-of `current_roster_snapshot` (note different source!)
- **Slopes of `(actual_margin - cal_margin)` on `cont_diff`** (boot 95% CI):
  - `2024`: all `-0.42 [-1.69, +0.90]` | `1-5`: **`+5.34 [+2.03, +8.49]`** | `6-12`: `+1.65 [-0.82, +4.09]` | `13+`: `-2.35 [-3.68, -0.92]`
  - `2025`: all `-2.12 [-3.41, -0.97]` | `1-5`: `-0.07 [-3.48, +3.56]` | `6-12`: `-2.47 [-5.01, -0.35]` | `13+`: `-2.49 [-4.03, -0.92]`
  - `2026`: all `-1.17 [-2.37, +0.08]` | `1-5`: `-0.72 [-5.04, +4.22]` | `6-12`: `-1.50 [-3.96, +0.81]` | `13+`: `-1.03 [-2.51, +0.42]`
  - `2027`: all `+0.78 [-1.32, +3.34]` | `1-5`: `+1.87 [-1.86, +5.21]` | `6-12`: `-0.85 [-3.08, +1.76]` | `13+`: `+7.21 [-3.10, +21.89]` (`n=189`)
- **Slopes vs close**: all close to zero in 2024/2025/2027; slightly positive in 2026 (`+1.15 [+0.05, +2.26]`, `13+`: `+1.48 [+0.15, +2.77]`).
- **By tier (vs model)**: high-major teams had *negative* slopes in 2024 (`-3.74 [-6.06, -1.13]`), 2025 (`-3.35 [-6.02, -0.59]`), and 2027 (`-7.68 [-15.25, -0.02]`, `n=224`).

### Part B — 16-Point Walk-Forward Carry-Over Grid (`retention = clip(a + b * continuity, 0, 1)`)
- Affine calibrator refit strictly on **`2024–2025`** for each `(a, b)`; scored on `2026` (val) and `2026-27` (holdout).
- *(Note: baseline `(0.40, 0.40)` MAE on `2027_all` is `10.4908` here vs `10.2344` in Test 1 because Test 1 used `production_calibration.json` fit on 2024–26 and excluded openers without rest gaps.)*

| Rank | `a` | `b` | `cal_slope` (24-25) | 2024-25 MAE | 2026 Val MAE (early) | 2027 Holdout MAE (early / post-Dec-2) |
|---:|---:|---:|---:|---:|---:|---:|
| **1** | **0.50** | **0.60** | **1.171** | **9.2389** | **9.3999 (10.0899)** | **10.2751 (10.2389 / 9.8158)** |
| 2 | 0.50 | 0.40 | 1.205 | 9.2606 | 9.4307 (10.1353) | 10.3436 (10.3094 / 9.8553) |
| 3 | 0.40 | 0.60 | 1.208 | 9.2683 | 9.4474 (10.1903) | 10.4137 (10.3841 / 9.9006) |
| 4 | 0.50 | 0.20 | 1.237 | 9.2913 | 9.4674 (10.1947) | 10.4228 (10.3923 / 9.8982) |
| **5 (base)** | **0.40** | **0.40** | **1.240** | **9.2982** | **9.4840 (10.2500)** | **10.4908 (10.4648 / 9.9412)** |
| 7 | 0.50 | 0.00 | 1.265 | 9.3308 | 9.5116 (10.2749) | 10.5162 (10.4907 / 9.9515) |
| 11 (portal) | 0.40 | 0.00 | 1.292 | 9.3838 | 9.5774 (10.4248) | 10.7003 (10.6865 / 10.0539) |
| 16 | 0.20 | 0.00 | 1.328 | 9.5216 | 9.7305 (10.7939) | 11.1262 (11.1408 / 10.2860) |

- **Paired bootstrap comparison — best `(0.50, 0.60)` vs baseline `(0.40, 0.40)`**:
  - `2026_all` (`n=5,752`): `9.4840 -> 9.3999` (**`ΔMAE = -0.0841 [-0.1240, -0.0509]`**, RMSE `12.0648 -> 11.9359`).
  - `2026_early` (`n=2,027`): `10.2500 -> 10.0899` (**`ΔMAE = -0.1601 [-0.2559, -0.0798]`**, RMSE `13.2192 -> 12.9591`).
  - `2027_all` (`n=2,228`): `10.4908 -> 10.2751` (**`ΔMAE = -0.2158 [-0.3375, -0.1186]`**, RMSE `13.2953 -> 13.0025`).
  - `2027_early` (`n=2,039`): `10.4648 -> 10.2389` (**`ΔMAE = -0.2259 [-0.3577, -0.1212]`**, RMSE `13.2650 -> 12.9536`).
  - `2027_post_dec2` (`n=811`): `9.9412 -> 9.8158` (**`ΔMAE = -0.1254 [-0.2069, -0.0608]`**, RMSE `12.5626 -> 12.4372`).
- **Paired bootstrap — portal `(0.40, 0.00)` vs baseline `(0.40, 0.40)`**:
  - Significantly **worse** everywhere: `2026_all +0.0934 [+0.0578, +0.1413]`, `2027_all +0.2095 [+0.1137, +0.3378]`, `2027_post_dec2 +0.1127 [+0.0593, +0.1725]`.
- **Key mechanism**: Because mean continuity fell from `0.44 -> 0.27`, the fixed `0.40 + 0.40*c` formula silently compressed average team retention from `0.58` down to `0.51`. At **every** fixed `a`, raising `b` strictly improves MAE across 2024–25, 2026, and 2027 — AND raising `a` from `0.40 -> 0.50` improves MAE dramatically too! Both effects reduce the over-shrinkage toward 0.0 (also evidenced by `cal_slope` dropping monotonically `1.328 -> 1.171`).

## Recommended Next Preregistered Test
1. **Combine `#151 pg8_conf` + higher retention grid (`a in [0.50, 0.60, 0.70, 0.80]`, `b in [0.00, 0.20, 0.40, 0.60]`)**: since `pg8_conf` already yielded `-0.52 MAE` on 2027 and `(0.50, 0.60)` hit the top grid boundary (`-0.216 MAE` on 2027), test whether higher retention *still* adds gain on top of conference-mean prior (program strength persists across seasons even when players transfer!).
2. **Optional paper-only forward watch on `#144 Flag A`** (`gap >= 3` vs `opp_gap == 1`), especially `home_rested`, without touching live bets or models.
3. No changes made to `data/cbb/`, `research/cbb/`, or any live pipeline.
