# CoS-065 Track 2A Evaluation Report — Tail-Bust / Ceiling-Hazard & Floor-Hazard Features

- **Generated:** 2026-12-23 18:12 PST | **0 live wiring** | **All 3 CoS-064 guardrails enforced**
- **Scripts:** `build_nba_tail_hazard.py`, `build_nhl_tail_hazard.py`, `build_nfl_tail_hazard.py`, `eval_cos065_tail_hazard.py`
- **Results artifact:** `research/matchup_features/cos065_tail_hazard/results.json`

---

## 1. Executive Summary

1. **Zero-Leakage Causality Proofs:** All 3 feature parquets (`nba_tail_hazard.parquet` `79,105x137`, `nhl_tail_hazard.parquet` `147,005x99`, `nfl_tail_hazard.parquet` `8,134x133`) have **0.000000 max null rate** and pass the final-date/final-week outcome mutation test with **`mutation_test_max_diff == 0.0`**.
2. **Core Discovery — Main-Line Direction vs Extreme Tail-Bust Modes:**
   - On standard 50/50 main-line Over/Under direction (`fs_nba_base`, `fs_nhl_contracts_features`, `fs_nfl_contracts_features`), closing market `B1_recal` already prices median direction efficiently (`dBrier` vs `B1_recal`: NBA `-0.000012`, NHL `+0.000676`, NFL `+0.000124`; 0/6 pass BH/Holm).
   - **On extreme left-tail (YES floor-bust) and right-tail (NO ceiling-bust) modes, ALL 6 sport x side tail-hazard models beat `B1_recal` strictly out of sample with massive bust-rate separation and survive BOTH BH (`p_bh = 0.0027`) AND Holm (`p_holm = 0.0240`) across 24 tests!** Why: main-line `market_p` encodes only the median (`P(X > line)`), whereas discrete NegBin boundary mass `P_NB(X = N)`, Fano overdispersion `var/mean`, empirical exact-`N` rates, `pp_toi_prior5`, `lagged_targets_pg`, `lagged_max_play_yds`, and blowout/OT risk govern tail thickness!
3. **Real-Ask Ceil-Fee Check (Zero Synthetic-Ask ROI):** On genuine finalized Kalshi asks (`data/real_kalshi_combos.jsonl`, `n = 4,631` at `ask >= 0.80`, `n = 2,203` at `ask >= 0.90`) and `fbq015_legs.parquet` (`ask >= 0.80`), unconditional high-favorite baskets have **11.10% bust rate** (`>=0.80`) and **7.04% bust rate** (`>=0.90`), yielding **negative net ceil-fee ROI (`-1.20% [-2.41%, +0.05%]` at `>=0.80`, `-0.82% [-2.07%, +0.37%]` at `>=0.90`)**. Filtering out the top-hazard quintile is essential before scaling parlays.

---

## 2. Expanding Walk-Forward OOS Results (LightGBM Residual vs `B1_recal`, Game-Clustered 95% CIs, B=1000)

| Sport & Target | OOS n | Base Bust | Q1 (Safest) Bust [95% CI] | Q5 (Riskiest) Bust [95% CI] | Q5 - Q1 Lift [95% CI] | dBrier vs `B1_recal` [95% CI] | AUROC (`B1` -> `TH`) | `p_dBrier` (BH / Holm) |
|---|---:|---:|---|---|---|---:|---:|---:|
| **NBA YES Floor-Bust** (`<=0.5x line`) | 49,231 | 21.78% | **12.09%** [11.46, 12.71] | **38.35%** [37.39, 39.27] | **+26.26 pp** [+25.02, +27.51] | **-0.007360** [-0.007815, -0.006909] | 0.5561 -> **0.6534** | **0.0010** (0.0027 / 0.0240) |
| **NBA NO Ceiling-Bust** (`>=1.5x line`) | 49,231 | 22.16% | **14.30%** [13.68, 14.95] | **38.95%** [38.01, 39.89] | **+24.65 pp** [+23.54, +25.77] | **-0.004894** [-0.005290, -0.004497] | 0.6086 -> **0.6431** | **0.0010** (0.0027 / 0.0240) |
| **NHL YES Floor-Bust** (`actual == 0`) | 10,275 | 35.37% | **12.65%** [11.20, 14.23] | **66.86%** [64.75, 68.84] | **+54.21 pp** [+51.41, +56.76] | **-0.031272** [-0.033344, -0.029253] | 0.6278 -> **0.7656** | **0.0010** (0.0027 / 0.0240) |
| **NHL NO Ceiling-Bust** (`>=max(l+1.5,1.5l)`) | 10,275 | 18.77% | **6.57%** [5.52, 7.64] | **30.41%** [28.31, 32.51] | **+23.85 pp** [+21.46, +26.17] | **-0.001317** [-0.001746, -0.000869] | 0.6448 -> **0.6611** | **0.0010** (0.0027 / 0.0240) |
| **NFL YES Floor-Bust** (`<=0.5x line`) | 28,409 | 25.94% | **19.24%** [17.75, 20.69] | **32.74%** [30.76, 34.72] | **+13.50 pp** [+10.99, +15.79] | **-0.001291** [-0.001826, -0.000764] | 0.5549 -> **0.5739** | **0.0010** (0.0027 / 0.0240) |
| **NFL NO Ceiling-Bust** (`>=1.5x line`) | 28,409 | 27.01% | **15.75%** [14.52, 17.07] | **37.25%** [35.72, 38.80] | **+21.50 pp** [+19.53, +23.45] | **-0.002045** [-0.002536, -0.001578] | 0.5699 -> **0.6100** | **0.0010** (0.0027 / 0.0240) |
| NBA All Main-Line (YES/NO) | 49,231 | 52.28% / 47.72% | 42.40% / 37.63% | 62.37% / 57.60% | +19.98 pp [+18.64, +21.24] | -0.000012 [-0.000103, +0.000075] | 0.5754 -> 0.5755 | 0.3666 (0.6769 / 1.0000) |
| NHL All Main-Line (YES/NO) | 10,275 | 54.43% / 45.57% | 42.77% / 30.61% | 69.49% / 57.28% | +26.72 pp [+23.56, +29.63] | +0.000676 [+0.000213, +0.001118] | 0.6119 -> 0.6082 | 0.9990 (1.0000 / 1.0000) |
| NFL All Main-Line (YES/NO) | 28,409 | 52.15% / 47.85% | 43.61% / 38.03% | 61.97% / 56.39% | +18.36 pp [+16.07, +20.51] | +0.000124 [-0.000302, +0.000539] | 0.5734 -> 0.5673 | 0.7313 (1.0000 / 1.0000) |

### Favorite Slices on Historical `fs_*` Panels
Because `fs_nba_base` is main-line (`nv_over` 0.34–0.64), `>=80%` OOS slices on `fs_*` are sparse:
- **NBA `NO >= 70%` (`n = 286`):** base bust `19.93%`, Q1 `12.07%` vs Q5 `22.41%` (`+10.35 pp`), `dBrier = +0.000324`. `NO >= 80%`: `n = 16` (too small).
- **NHL `NO >= 70%` (`n = 316`):** base bust `20.25%`, Q1 `7.81%` vs Q5 `31.25%` (`+23.44 pp`), `dBrier = +0.000192`. `NO >= 80%`: `n = 60`, base bust `8.33%`, AUROC `0.4491 -> 0.4891`.
- **NFL `NO >= 70%` (`n = 1,024`):** base bust `26.66%`, Q1 `21.46%` vs Q5 `25.85%` (`+4.39 pp`), `dBrier = -0.000120` (`p = 0.4096`), AUROC `0.5009 -> 0.5092`. `NO >= 80%`: `n = 30`, base bust `6.67%`, `dBrier = -0.000610`, AUROC `0.3750 -> 0.4286`.

---

## 3. Real-Ask Kalshi Ceil-Fee Check (NO Synthetic-Ask ROI!)

Exact Kalshi ceil fee applied: `fee = ceil(0.07 * ask * (1 - ask) * 100) / 100`. Strictly separated from probability/Brier calibration above.

### A. `fbq015_legs.parquet` (Genuine Offered Asks Joined to OOS Predictions)

| Sport & Slice | n | Bust Rate | Mean Ask | Mean Ceil Fee | Net Ceil-Fee ROI [95% CI] | Q1 Safest Bust vs Q5 Riskiest Bust |
|---|---:|---:|---:|---:|---:|---|
| NBA `ask >= 0.80` | 166 | 18.67% | 0.8375 | 0.0150 | **-4.70%** [-11.81%, +2.30%] | **8.82%** vs **14.71%** |
| NHL `ask >= 0.80` | 13 | 23.08% | 0.8580 | 0.0146 | **-12.32%** [-59.70%, +8.70%] | n < 50 |
| NFL `ask >= 0.80` | 30 | 6.67% | 0.9079 | 0.0103 | **+1.96%** [-10.20%, +10.28%] | n < 50 |
| NBA `all_ev_gt0` | 25 | 40.00% | 0.5926 | 0.0200 | -3.50% [-35.15%, +33.50%] | n < 50 |
| NHL `all_ev_gt0` | 523 | 51.43% | 0.5102 | 0.0200 | -8.68% [-17.63%, +1.82%] | 43.81% vs 63.81% |
| NFL `all_ev_gt0` | 194 | 48.97% | 0.5005 | 0.0195 | -2.43% [-17.35%, +14.40%] | 38.46% vs 64.10% |

### B. `data/real_kalshi_combos.jsonl` (Finalized Real Kalshi Legs, Deduplicated by `(ticker, side)`, ET `slate_date`)

| Band & Slice | n | Bust Rate | Mean Ask | Mean Ceil Fee | Net Ceil-Fee ROI [95% CI] |
|---|---:|---:|---:|---:|---:|
| `ask >= 0.80` ALL | 4,631 | 11.10% | 0.8884 | 0.0111 | **-1.20%** [-2.41%, +0.05%] |
| `ask >= 0.80` YES | 1,757 | 11.33% | 0.8862 | 0.0112 | **-1.18%** [-3.22%, +0.87%] |
| `ask >= 0.80` NO | 2,874 | 10.96% | 0.8898 | 0.0110 | **-1.22%** [-2.83%, +0.19%] |
| `ask >= 0.80` NBA YES / NO | 1,617 / 1,537 | 10.95% / 10.47% | 0.8877 / 0.8940 | 0.0112 / 0.0107 | -0.92% / -1.12% |
| `ask >= 0.80` NHL NO | 983 | 11.09% | 0.8819 | 0.0113 | -0.46% [-3.09%, +2.43%] |
| `ask >= 0.80` NFL NO | 354 | 12.71% | 0.8937 | 0.0112 | **-3.72%** [-6.68%, -0.82%] |
| `ask >= 0.90` ALL | 2,203 | 7.04% | 0.9275 | 0.0100 | **-0.82%** [-2.07%, +0.37%] |
| `ask >= 0.90` YES / NO | 811 / 1,392 | 7.89% / 6.54% | 0.9273 / 0.9276 | 0.0100 / 0.0100 | -1.73% / -0.30% |
| `ask >= 0.90` NBA YES / NO | 779 / 820 | 7.70% / 6.71% | 0.9271 / 0.9257 | 0.0100 / 0.0100 | -1.50% / -0.31% |
| `ask >= 0.90` NHL NO / NFL NO | 388 / 184 | 6.44% / 5.98% | 0.9258 / 0.9395 | 0.0100 / 0.0100 | +0.03% / -0.96% |

---

## 4. Next Step for Model Researcher Track 2B
All 3 clean causal parquets + `HANDOFF_COS065.md` are ready for Track 2B's Tail-Bust / Ceiling-Hazard Classifier & Empirical 99%+ Leg Filter (YES & NO) on multi-season expanding WF + Dec-2026 real-Kalshi F3 panels. **0 live wiring.**
