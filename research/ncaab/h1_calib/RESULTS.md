# 1H Distributional Calibration Results (Dec 23, 2026)

Preregistration: `research/ncaab/h1_calib/PREREG.md` (committed `a7017658c` **before** writing or running `eval_h1_calib.py`).
Script: `research/ncaab/h1_calib/eval_h1_calib.py` -> `results_20261223.json`.
Paper / research only. All parameters fit **strictly on 2024-2026 final games** (`n = 18,835`). Sign convention: **candidate minus benchmark (negative = better)**. Game-clustered bootstrap (`B = 2,000`, seed `20261223`).

## Bottom line

- **KILL as a Kalshi ask edge; KEEP official 1H Gaussian SD (`C0`) (medium-high confidence).** None of `C1..C4` beats the real pre-tip Kalshi yes ask on `KXNCAAMB1HTOTAL`, `KXNCAAMB1HSPREAD`, or `KXNCAAMB1H`, and none beats `C0` on either alt-line series. On `KXNCAAMB1H` (3-way), heteroskedastic SD (`C1` / `C3`) actually **significantly worsens** Brier vs `C0` (`+0.00055 [+0.00015, +0.00089]`).
- **Student-t heavy tails are NOT a missing piece in 1H** (high confidence on 2024-2026 fit): MLE degrees of freedom are `50.89` (`h1_total`) and `44.65` (`h1_margin`) — first-half scores are effectively Gaussian.
- **On 2027 actuals (`n = 2,747`), heteroskedastic SD (`C1`) does track real spread/total variance monotonically**, but the effect is modest (`h1_margin dNLL = -0.00298`, SE `0.00171`; `h1_total dNLL = -0.00102`, SE `0.00113`) and does not translate into better pricing vs real Kalshi asks.

## Training Fits (2024-2026, `n = 18,835`)

- **`h1_total`:**
  - `C1` hetero Gaussian `log(sd)`: `[2.3498, +0.0993*early_lt5, +0.0335*z_raw_total, -0.0503*mg_cap15]`
  - `C2` Student-t: `scale_k = 0.9804`, `df = 50.89`
  - `C3` hetero Student-t: `[2.3309, +0.0978, +0.0335, -0.0487]`, `df = 56.56`
  - `C4` cov mean (`intercept, raw_total, predicted_tempo, neutral`): `[-10.6812, +0.4059, +0.3044, -1.6726]`, `sd_early = 11.071`, `sd_reg = 10.005`
- **`h1_margin`:**
  - `C1` hetero Gaussian `log(sd)`: `[2.3418, +0.0056*early_lt5, +0.0388*z_abs_raw_margin, -0.1132*mg_cap15]`
  - `C2` Student-t: `scale_k = 0.9777`, `df = 44.65`
  - `C3` hetero Student-t: `[2.3187, +0.0071, +0.0395, -0.1090]`, `df = 51.28`
  - `C4` cov mean (`intercept, raw_margin, neutral, raw_margin*neutral`): `[-0.2423, +0.8139, +0.8711, -0.1647]`, `sd_early = 10.483`, `sd_reg = 9.331`

## Eval A — 2027 Out-of-Sample Actuals (`n = 2,747` finals)

| Target | Model | Mean NLL | dNLL vs C0 (SE) | Var(z) | Emp SD | Pred SD |
|---|---|---:|---:|---:|---:|---:|
| `h1_total` | C0 | 3.81494 | 0 | 1.042 | 10.95 | 10.75 |
| `h1_total` | C1 | 3.81392 | -0.00102 (0.00113) | 1.008 | 10.95 | 10.93 |
| `h1_total` | C2 | 3.81454 | -0.00040 (0.00050) | 1.042 | 10.95 | 10.76 |
| `h1_total` | C3 | 3.81359 | -0.00135 (0.00120) | 1.010 | 10.95 | 10.92 |
| `h1_total` | C4 | 3.81395 | -0.00099 (0.00156) | 1.079 | 10.93 | 10.53 |
| `h1_margin` | C0 | 3.76961 | 0 | 1.081 | 10.46 | 10.02 |
| `h1_margin` | C1 | 3.76663 | -0.00298 (0.00171) | 1.032 | 10.46 | 10.24 |
| `h1_margin` | C2 | 3.76930 | -0.00031 (0.00051) | 1.080 | 10.46 | 10.02 |
| `h1_margin` | C3 | 3.76656 | -0.00305 (0.00173) | 1.034 | 10.46 | 10.23 |
| `h1_margin` | C4 | 3.77084 | +0.00123 (0.00089) | 1.107 | 10.47 | 9.90 |

Predicted-SD tercile monotonicity for `C1` (2027 actuals):
- `h1_total`: low `pred 10.09 / emp 10.58` | mid `10.96 / 10.66` | high `11.73 / 11.24`
- `h1_margin`: low `pred 9.54 / emp 9.59` | mid `10.10 / 9.91` | high `11.08 / 11.30`

By `min_games` bucket (`C0`, 2027 actuals):
- `h1_total`: `0-4` (n=1,358) emp `11.08` vs pred `11.47` (`var_z 0.934`) | `5-8` (n=698) `10.08` vs `10.06` (`1.004`) | `9+` (n=691) `11.06` vs `10.06` (`1.210`). Flag for later observation: `9+` is unexpectedly noisy in December 2027 finals.
- `h1_margin`: `0-4` emp `11.10` vs pred `10.69` (`1.077`) | `5-8` `9.63` vs `9.36` (`1.059`) | `9+` `9.48` vs `9.36` (`1.027`).

## Eval B — Real Pre-Tip Kalshi Asks (`lag_min <= 60`)

| Series (n / g / d) | Model | dBrier vs ask [95% CI] | dLL vs ask | dBrier vs C0 [95% CI] | Verdict |
|---|---|---:|---:|---:|---|
| `KXNCAAMB1HTOTAL` (2,470 / 190 / 17) | C0 | -0.00009 [-0.00736, +0.00596] | -0.00762 | 0 | OPEN |
| `KXNCAAMB1HTOTAL` | C1 | +0.00000 [-0.00730, +0.00616] | -0.00744 | +0.00010 [-0.00027, +0.00045] | OPEN |
| `KXNCAAMB1HTOTAL` | C2 | -0.00008 [-0.00731, +0.00598] | -0.00760 | +0.00002 [-0.00006, +0.00010] | OPEN |
| `KXNCAAMB1HTOTAL` | C3 | +0.00000 [-0.00731, +0.00615] | -0.00745 | +0.00010 [-0.00023, +0.00041] | OPEN |
| `KXNCAAMB1HTOTAL` | C4 | +0.00036 [-0.00638, +0.00628] | -0.00560 | +0.00046 [-0.00174, +0.00267] | OPEN |
| `KXNCAAMB1HSPREAD` (2,470 / 190 / 17) | C0 | +0.00009 [-0.00582, +0.00581] | -0.00485 | 0 | OPEN |
| `KXNCAAMB1HSPREAD` | C1 | +0.00029 [-0.00583, +0.00601] | -0.00393 | +0.00020 [-0.00020, +0.00058] | OPEN |
| `KXNCAAMB1HSPREAD` | C2 | +0.00006 [-0.00588, +0.00579] | -0.00499 | -0.00003 [-0.00011, +0.00004] | OPEN |
| `KXNCAAMB1HSPREAD` | C3 | +0.00024 [-0.00586, +0.00598] | -0.00412 | +0.00015 [-0.00022, +0.00048] | OPEN |
| `KXNCAAMB1HSPREAD` | C4 | -0.00010 [-0.00589, +0.00568] | -0.00502 | -0.00019 [-0.00102, +0.00055] | OPEN |
| `KXNCAAMB1H` (1,086 / 362 / 18) | C0 | +0.00499 [+0.00016, +0.00948] | +0.01079 | 0 | FAIL |
| `KXNCAAMB1H` | C1 | +0.00554 [+0.00071, +0.00993] | +0.01340 | +0.00055 [+0.00015, +0.00089] | FAIL |
| `KXNCAAMB1H` | C2 | +0.00492 [+0.00005, +0.00945] | +0.01055 | -0.00007 [-0.00017, +0.00003] | FAIL |
| `KXNCAAMB1H` | C3 | +0.00546 [+0.00063, +0.00990] | +0.01310 | +0.00046 [+0.00012, +0.00076] | FAIL |
| `KXNCAAMB1H` | C4 | +0.00549 [+0.00085, +0.00982] | +0.01181 | +0.00049 [-0.00030, +0.00132] | FAIL |

Descriptive `C0` slices (all `OPEN`):
- `KXNCAAMB1HTOTAL` `alt_ge2` (n=2,280): `dBrier = -0.00025 [-0.00723, +0.00568]`, `dLL = -0.00779 [-0.03581, +0.01414]`
- `KXNCAAMB1HTOTAL` `tail_15` (n=958): `dBrier = -0.00583 [-0.01877, +0.00256]`, `dLL = -0.03106 [-0.09405, +0.01076]`
- `KXNCAAMB1HSPREAD` `alt_ge2` (n=2,183): `dBrier = -0.00016 [-0.00643, +0.00564]`, `dLL = -0.00631 [-0.02304, +0.00969]`
- `KXNCAAMB1HSPREAD` `tail_15` (n=1,318): `dBrier = -0.00262 [-0.00705, +0.00071]`, `dLL = -0.01541 [-0.03078, -0.00134]`
- `early_half` / `late_half` and `sens_01_99` match the main verdicts; no candidate improves meaningfully on `C0` in either half.

## Takeaway

Do not pursue 1H Gaussian-to-t or heteroskedastic-SD calibration patches for Kalshi pricing — the market already prices 1H variance cleanly, and `C1` hurts `KXNCAAMB1H` 3-way. Next higher-value target is `KXNCAAMBTEAMTOTAL` once Dec 23 settles as PT date 14 (already preregistered in `PREREG_TEAMTOTAL_VS_KALSHI_ASK.md`), plus growing `1HSPREAD`/`1HTOTAL` sample past 350 games.
