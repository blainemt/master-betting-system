# REPORT — NCAAB Sigma, Season-Start Prior, Poll Prior, Dated League Average (scout-2026-12-02-150, 151, 154, 155)

- **Prereg:** `PREREG.md` committed first in `9a931ca07` (before ESPN poll fetch, post-Dec-1 feature builds, fitting, or reading 2026-27 outcomes).
- **Data:** `data/cbb/` (read-only), zero edits to `research/cbb/` or `data/cbb/`, zero Kalshi calls, zero live DB reads, zero bets/RFQs.
- **Train / Fit:** 2024–2026 final box-valid games (`n=18,822`; 2023 warms up 2024 preseason ratings).
- **Holdout:** 2026-27 only (`n=2,747`, `2026-11-01` to `2026-12-23`; clean post-Dec-2 slice `n=1,028`).
- **Exact parity check (`pg8_global` vs `data/cbb/features.parquet`):** `20,466/20,466` matched, `max |raw_margin diff| = 1.26e-10`, `max |raw_total diff| = 1.59e-11`, `max |min_games diff| = 0`.
- **Bootstrap:** Date-clustered over `game_day` (`B=2,000`, `seed=20261223`).

## Summary verdicts

| Test | Question | Variants tried | Primary 2026-27 result | Verdict |
|---|---|---|---|---|
| **#150** | Heteroskedastic / Student-t sigma | 4 | Best ML LL is baseline `0.40178`; `het_normal +0.00119 [-0.00022, +0.00256]`, `hom_t +0.00018 [-0.00033, +0.00067]`, `het_t +0.00138 [-0.00007, +0.00289]`. | **FAIL_KILL** |
| **#151** | Conference-mean prior & `prior_games` | 5 | **`pg8_conf`** MAE `11.5312 -> 11.0107` (`ΔMAE = -0.5205 [-0.7600, -0.2891]`), RMSE `14.7416 -> 14.0492`, ML LL `0.40178 -> 0.38393`, `min_games<5` `-0.8898 [-1.2607, -0.5036]`, slope `1.4895 -> 1.3983`. `pg12_global` also passes narrowly (`-0.0495 [-0.0861, -0.0121]`, slope worsens `1.6241`). | **PASS (`pg8_conf`)** |
| **#154** | Preseason AP poll prior (`min_games <= 10`) | 1 primary (+2 sens) | All 3 LOSO folds positive (`beta=0.268, 0.237, 0.201`; full `0.2355`), but 2026-27 `ΔMAE = -0.0114 [-0.0587, +0.0379]` (`n=2,400`, `418` nonzero); nonzero subset `-0.0655 [-0.3498, +0.2030]`. | **FAIL_KILL** |
| **#155** | Dated league-avg efficiency vs `105.0` | 1 vs baseline | 2026-27 total MAE `14.1047 -> 14.1974` (`ΔMAE = +0.0927 [+0.0166, +0.1813]`); Nov-minus-Dec bias drift worsened `2.25 -> 3.31`. | **FAIL_KILL** |

---

## #150 — Heteroskedastic / fat-tailed sigma (`FAIL_KILL`)

Baseline affine margin calibrator (2024–2026): `intercept=-0.1856`, `slope=1.4895`, `sd_early=15.7206 (n=4,099)`, `sd_regular=11.8343 (n=14,723)`.

Mean-NLL convergence check confirmed BFGS converged (`ok=True`) for all 3 MLE models to the exact same optima (`max |diff| = 8.0e-7` vs sum-NLL run in `results.json`). Fitted Student-t tails are mildly fat (`nu=22.59` hom, `26.54` het), and fitted `het_normal` slopes match COOPER's sign (`b_|mu|=+0.00854`, `c_nonconf=+0.02116`, `d_tot_c=+0.00182`, `e_early=+0.18283`), yet on held-out 2026-27 **none beat the 2-group normal on ML log loss**:

| Model | 2027 ML LL | 2027 Brier | ΔLL [95% date-cluster CI] | `[0.80,1.00]` bias (n) | Clean post-Dec-2 ΔLL [95% CI] |
|---|---:|---:|---|---:|---|
| `base_2grp_normal` | **0.40178** | 0.13263 | — | +0.30 pp (1,476) | — (`top80=-2.53 pp`) |
| `het_normal` | 0.40296 | **0.13254** | +0.00119 [-0.00022, +0.00256] | +1.06 pp (1,496) | +0.00029 [-0.00230, +0.00325] |
| `hom_t` (`nu=22.59`) | 0.40195 | 0.13267 | +0.00018 [-0.00033, +0.00067] | +0.02 pp (1,503) | +0.00078 [+0.00032, +0.00125] |
| `het_t` (`nu=26.54`) | 0.40316 | 0.13261 | +0.00138 [-0.00007, +0.00289] | +0.86 pp (1,522) | +0.00103 [-0.00148, +0.00391] |

LOSO 2024–2026: `hom_t` was significantly *worse* in all 3 folds (`+0.00073`, `+0.00041`, `+0.00068`); `het_normal` helped in 2026 (`-0.00166 [-0.00286, -0.00048]`) but was flat/noisy in 2024 (`-0.00049`) and 2025 (`+0.00035`). Full 2027 reliability bins for `base_2grp_normal`: `[0.80,0.85)` 81.8% vs 82.5% (n=198), `[0.85,0.90)` 84.8% vs 87.4% (n=231), `[0.90,0.95)` 95.1% vs 92.7% (n=284), `[0.95,1.00]` 98.8% vs 98.2% (n=763). Note `het_normal` pushed `[0.95,1.00]` too conservative (99.3% vs 97.4%, +1.84 pp).

---

## #151 — Season-start prior: conference mean & `prior_games` (`PASS`)

| Variant | Slope (dist to 1) | Train sd_reg / sd_ear | 2027 MAE (n=2,747) | 2027 RMSE | 2027 ML LL | ΔMAE all [95% CI] | `min_games<5` ΔMAE (n=1,358) |
|---|---:|---:|---:|---:|---:|---|---|
| `pg8_global` (base) | 1.4895 (0.490) | 11.834 / 15.721 | 11.5312 | 14.7416 | 0.40178 | — | — (MAE 13.0658) |
| **`pg8_conf`** | **1.3983 (0.398)** | **11.642 / 15.507** | **11.0107** | **14.0492** | **0.38393** | **-0.5205 [-0.7600, -0.2891]** | **-0.8898 [-1.2607, -0.5036]** |
| `pg4_global` | 1.3059 (0.306) | 11.784 / 16.036 | 11.6545 | 14.9083 | 0.40517 | +0.1233 [+0.0633, +0.1789] | +0.2404 [+0.1445, +0.3389] |
| `pg12_global` | 1.6241 (0.624) | 11.860 / 15.549 | 11.4816 | 14.6623 | 0.40132 | -0.0495 [-0.0861, -0.0121] | -0.1413 [-0.2213, -0.0778] |
| `pg16_global` | 1.7306 (0.731) | 11.876 / 15.462 | 11.4753 | 14.6385 | 0.40212 | -0.0559 [-0.1203, +0.0102] | -0.2124 [-0.3602, -0.0968] |

Note: all 2,747 2026-27 games through Dec 23 have `min_games <= 15`, so `<=15` equals `all`.

**Post-hoc robustness check on `pg8_conf` (replicated in every single fold):**
- LOSO 2024 (`n=6,240`): MAE `9.961 -> 9.813` (`-0.1474 [-0.1900, -0.1079]`), LL `0.51535 -> 0.51054` (`-0.00481 [-0.00631, -0.00327]`)
- LOSO 2025 (`n=6,284`): MAE `9.842 -> 9.701` (`-0.1410 [-0.1807, -0.1022]`), LL `0.49776 -> 0.49073` (`-0.00704 [-0.00975, -0.00455]`)
- LOSO 2026 (`n=6,298`): MAE `10.149 -> 9.974` (`-0.1743 [-0.2754, -0.0937]`), LL `0.50475 -> 0.49677` (`-0.00798 [-0.01068, -0.00536]`)
- 2026-27 clean post-Dec-2 (`n=1,028`): MAE `10.900 -> 10.585` (`-0.3147 [-0.5954, -0.1075]`), LL `0.40617 -> 0.39528` (`-0.01089 [-0.01998, -0.00272]`)

**Important calibration caveat for `>= 80%` leg floors:** Although `pg8_conf` strongly improves MAE, RMSE, and ML LL everywhere and pushes 1,000 games into `[0.95, 1.00]` (hit **98.80%** vs pred **98.55%**, `+0.25 pp`) and `[0.90, 0.95)` (n=255, hit **92.55%** vs pred **92.85%**, `-0.30 pp`), its `[0.80, 0.85)` bin underperforms (**73.18%** hit vs **82.50%** pred, `n=179`, Wilson `[66.26%, 79.14%]`) and `[0.85, 0.90)` is `83.43%` vs `87.58%` (`n=175`). Do **not** treat raw `pg8_conf` `p >= 0.80` as a standalone floor without pairing it with the market-normal leg gate (`research/codex_manager/ncaab_leg_gate/`).

**Recommended follow-up (paper/shadow only):** Preregister a clean shadow/forward evaluation combining `pg8_conf` (plus possibly testing `pg8_conf` vs `pg12_conf`) with the `ncaab_leg_gate` closing-line filter — do not edit live `research/cbb/model.py` until Blaine/Model Researcher promotes it.

---

## #154 — Preseason AP poll prior (`FAIL_KILL`)

All 4 preseason AP poll JSONs cached under `espn_polls/` (all published strictly pre-tipoff: Oct 13–19 of each season; team counts: 2024=44, 2025=55, 2026=45, 2027=44).
- Train (`min_games <= 10`, `n=7,199`, `1,341` nonzero): `beta = +0.23548`.
- LOSO betas (all positive): 2024 `+0.26828` (`ΔMAE -0.0085 [-0.0790, +0.0587]`), 2025 `+0.23691` (`-0.0197 [-0.0625, +0.0256]`), 2026 `+0.20112` (`-0.0387 [-0.0718, -0.0067]`).
- **2026-27 holdout (`min_games <= 10`, `n=2,400`, `418` nonzero):** MAE `11.6592 -> 11.6478`, `ΔMAE = -0.0114 [-0.0587, +0.0379]`; nonzero-only `-0.0655 [-0.3498, +0.2030]`.
- Sensitivities: with-intercept (`int=2.480`, `beta=0.1399`, `ΔMAE=-0.1183 [-0.3047, +0.0529]`); `min_games <= 15` (`beta=0.1290`, `ΔMAE=-0.0134 [-0.0392, +0.0130]`). Right sign every year, too sparse/small to clear the kill rule.

---

## #155 — Dated league-average efficiency vs `105.0` (`FAIL_KILL`)

The hypothesis guessed efficiency *rises* through the season, so fixed `105.0` would over-predict November totals. **The data show the exact opposite:** baseline residuals (`actual - mean_total`) are **strongly positive in early November and fall through the season**:
- **2024–2026 weekly baseline residuals:** `W0 +6.26 (n=858)`, `W1 +3.32 (1,097)`, `W2 +0.31 (1,112)`, `W3 -0.01 (1,117)`, `W4 +0.48`, `W5 +0.30`, `W6 +1.29`, `W7 +0.86`, `W8 +0.89`, `W9 -1.49`, `W10 -0.27`, `W11 -0.78`, `W12 -2.35`, `W13 -1.21`, `W14 -1.07`, `W15 -0.99`, `W16 -1.06`, `W17 -0.29`, `W18 -1.99`, `W19 -3.12`.
- **2026-27 weekly baseline residuals:** `W0 +4.64 (437)`, `W1 +1.42 (380)`, `W2 +2.05 (367)`, `W3 -0.62 (396)`, `W4 -1.67 (371)`, `W5 +0.13 (309)`, `W6 +0.98 (298)`, `W7 -0.26 (189)`.
- `eff_asof` ranged `103.696–106.592` in 2026-27 (starting *below* 105 in W0–W1), which shifted calibrator `intercept` from `4.60 -> 14.09` and `slope` from `0.980 -> 0.917`, **worsening** Nov bias (`+1.90 -> +2.78`), Nov-minus-Dec drift (`2.25 -> 3.31`), and total MAE (`14.1047 -> 14.1974`, `ΔMAE = +0.0927 [+0.0166, +0.1813]`, RMSE `17.9666 -> 18.0856`).

## Artifacts
- `PREREG.md`, `run_tests.py`, `results.json`, `espn_polls/ap_preseason_{2024,2025,2026,2027}.json`, `REPORT.md`.
