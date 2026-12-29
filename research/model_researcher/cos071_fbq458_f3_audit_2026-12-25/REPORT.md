# CoS-071 / FBQ-458 Independent F3 Real-Kalshi Shadow Audit

- **Date:** 2026-12-25 (PST)
- **Owner:** Model Researcher (paper-only, zero live wiring, read-only inputs)
- **Inputs:** `research/matchup_features/physicality/nba_physicality.parquet` (`1cf9b7b80`), `research/freebuff_runs/fbq458_soft_rescue_fbq402_audit.py`, `quote_time_log` + `results.jsonl` (16 ET dates `2026-12-03 .. 2026-12-23`, 104 games), `research/freebuff_runs/fbq404_work/shadow_sim.parquet`
- **Verdict:** **`KILL`** (clear `bust_reduction` / higher-ask tautology — identical failure mode to `FBQ-463` and `FBQ-464`)
- **Confidence:** **High** (100% physicality join on 8,948 real-Kalshi F3 legs across 16 ET dates / 104 games; 0/197 non-`dBust` formal tests survive BH `q <= 0.05`; adding real 2026-27 physicality worsens F3 Brier and ROI vs train-mean imputation).

---

## Executive Summary & Lead Counterargument

1. **Lead counterargument / why `FBQ-458` is a `KILL`:** `FBQ-458`'s advertised `+6.5% .. +8.4%` bust reduction is a **higher-ask tautology**, not real alpha over Kalshi prices. Because `f_logit_b1` is entered as a non-negative monotone feature and absorbs **45.3%** of total pooled L1 weight (`pts` 30.8%, `reb` 59.5%, `ast` 43.7%, `tpm` 51.5%), selecting `top5%` / `top10%` / `top20%` of `p_soft` simply shifts `mean_ask` up by **`+6.68pp` to `+8.77pp`** (from `88.87c` to `95.55c–97.63c`). At those higher asks, bust rates mechanically fall, while **exact ceil-fee taker ROI stays deeply negative (`-2.38%` to `-4.28%`)** and **raw Kalshi mid `B1` beats `FBQ-458` on Brier (`0.104690` vs `0.105101`, `dBrier = -0.000411`)**.
2. **Physicality backfill (`1cf9b7b80`) is 100% clean, but adds zero F3 lift to `FBQ-458`:** Matchup Engineer's backfill is verified 100% causal and 100% joined (`26,842/26,842` overall, `8,948/8,948` on `ask in [0.80, 0.99]`, 0 nulls, 0 DNP leakage, 0 ET date mismatches). However, all 9 physicality features together carry only **6.1%** pooled weight in `FBQ-458`. Replacing 100% train-mean imputation with 100% real 2026-27 physicality produces `r = 0.9880` predictions (`mean |diff| = 0.0034`) and **hurts** F3 `[0.80, 0.99]` Brier (`0.105101` vs `0.105030`) and `rank_top20` taker ROI (`-2.38%` vs `-2.06%`).
3. **No equal-ask-band edge once `B1` is stripped:** Across `80–85c`, `85–90c`, `90–95c`, `>=95c`, and `80–90c` (ALL, YES, NO), **0 of 197 formal tests** survive BH `q <= 0.05` on `roi_ceil`, `excess_vs_b1`, or `dBrier`. Every single one of the 18 BH-significant tests is `dBust_vs_base` driven by a positive `ask` shift. When `B1` is removed (`p_soft - fair_b1`), even the apparent `85–90c` within-band `TOP20` ROI (`+0.82%` ALL, `+2.54%` NO) flips sharply negative (`-2.44%` ALL, `-3.10%` NO).
4. **No incremental lift over live CoS-065 shadow logger (`55d5eadee`):** On the same 16-night F3 YES `[0.80, 0.99]` panel, `ARM1_YES_F_NO_BUST20` (`n=333`) achieves `+1.26% [-2.12%, +4.35%]` taker ROI and `+3.24pp [+0.06%, +5.98%]` vs `B1` mid. Outside `F_no_bust20`, `FBQ-458` YES `top20%` (`n=414`) delivers `+0.06pp` vs `B1` and `-2.12% [-4.97%, +0.43%]` ROI; filtering `F_no_bust20` by `p_soft` top-50% degrades ROI from `+1.26%` to `-1.69%` by pushing `ask` from `91.21c` to `93.98c`.
5. **Maker execution does not rescue `FBQ-458`:** On `shadow_sim.parquet` (`1,765` matched NBA `[0.80, 0.99]` legs across 9 dates; `shadow_quotes.db` was offloaded 2026-12-23), `FBQ-458` `top20%` penny+1c maker ROI is `-3.34% [-10.08%, +1.97%]` (`n=135` fills, `dAS = -0.85pp`) and passive bid has only `21` fills (`7.42%` fill rate, CI `[-7.71%, +8.46%]`).

---

## 1. Independent Verification of `nba_physicality.parquet` (`1cf9b7b80`) & F3 Join

| Check | Result | Status |
|---|---:|---|
| `nba_physicality.parquet` shape & dates | `89,225 x 39`, `2023-10-24 .. 2026-12-25` | PASS |
| `nba_physicality_2026_27.parquet` shape & dates | `10,120 x 39`, `2026-10-20 .. 2026-12-25` (`177` Dec 25 pre-tip) | PASS |
| Primary key uniqueness (`(gid, pid)` & `(slate_date, pid)`) | `True` / `True` | PASS |
| Nulls across 26 physicality cols (full / 2026-27 / 9 FBQ-458 cols) | `0 / 0 / 0` | PASS |
| Causality: `n_prior_p == 0` (`n=514`) prior-rate std | `0.0` on all 5 prior rates (`first_game_prior_exact = True`) | PASS |
| Causality: `n_prior_p` strictly increments by `+1` per player | `True` | PASS |
| F3 join on `(slate_date -> date, pid)` — all legs | `26,842 / 26,842 (100.00%)` (16 ET dates, 104 games) | PASS |
| F3 join on `(slate_date -> date, pid)` — `ask in [0.80, 0.99]` | `8,948 / 8,948 (100.00%)` (`YES=2,905`, `NO=6,043`), 0 imputation | PASS |
| DNP leakage in F3 (`nba_box` played verification) | `0` rows (`26,842 / 26,842` played) | PASS |
| ET `slate_date` vs Kalshi ticker date-token mismatches | `0` rows | PASS |

*(Note: Matchup Engineer's `8,429` figure corresponds to `fair_b1 in [0.80, 0.99]`, whereas `ask in [0.80, 0.99]` has `8,948` rows; both are `100.00%` matched.)*

---

## 2. Fitted Model Weights & Physicality Ablation on F3 `[0.80, 0.99]`

- **Pooled model weights:** `f_logit_b1 = 0.62962` (**45.3%** of total weight) vs sum of all 9 physicality features `= 0.08506` (**6.1%**).
  - By stat (`f_logit_b1` share vs 9-phys share): `pts` 30.8% / 6.1%, `reb` 59.5% / 3.3%, `ast` 43.7% / 17.6%, `tpm` 51.5% / 0.7%.
- **Real physicality (100% matched) vs original train-mean imputation (0% matched) on F3 `[0.80, 0.99]` (`n=8,948`):**
  - `corr(p_soft, p_soft_nophys) = 0.9880`, `mean |diff| = 0.003356`, `p95 |diff| = 0.01509`.
  - Full-band Brier: **`B1 = 0.104690`** < `p_soft_nophys = 0.105030` < `p_soft_with_phys = 0.105101`.
  - `rank_top20` (`n=1,790`) taker ROI (exact ceil fee): **`-2.38% [-3.68%, -1.20%]` WITH physicality** vs `-2.06% [-3.21%, -0.97%]` WITHOUT physicality.

---

## 3. F3 Real-Kalshi Taker Results (Exact Ceil Fee `ceil(7*ask*(1-ask))/100`, `B=2000` Game-Clustered CIs)

### 3.1 Global Selection on `ask in [0.80, 0.99]` (Tautology Proof)

| Side | Subset | n | Mean Ask | dAsk vs Base | Hit | Bust | dBust vs Base | Excess vs B1 Mid [gid CI] | dBrier | Taker ROI Ceil [gid CI] | ROI Cont |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| ALL | Base `[0.80,0.99]` | 8,948 | 88.87% | — | 87.75% | 12.25% | — | -0.04pp [-0.84%, +0.72%] | -0.000411 | **-2.50%** [-3.33%, -1.66%] | -2.00% |
| ALL | `rank_top5` | 447 | 97.63% | **+8.77pp** | 94.41% | 5.59% | -6.66pp | -2.01pp [-4.22%, -0.06%] | +0.000362 | **-4.28%** [-6.60%, -2.18%] | -3.46% |
| ALL | `rank_top10` | 895 | 96.79% | **+7.93pp** | 95.20% | 4.80% | -7.44pp | -0.41pp [-1.80%, +0.86%] | -0.000156 | **-2.66%** [-4.06%, -1.31%] | -1.87% |
| ALL | `rank_top20` | 1,790 | 95.55% | **+6.68pp** | 94.25% | 5.75% | -6.49pp | -0.13pp [-1.36%, +1.03%] | -0.000297 | **-2.38%** [-3.68%, -1.20%] | -1.67% |
| ALL | `train_thr_top10` | 20 | 98.85% | **+9.98pp** | 95.00% | 5.00% | -7.25pp | -2.70pp [-11.95%, +2.47%] | +0.000158 | **-4.86%** [-14.20%, +0.30%] | -3.97% |
| ALL | `train_thr_top20` | 284 | 98.00% | **+9.13pp** | 96.13% | 3.87% | -8.38pp | -0.64pp [-2.87%, +1.26%] | +0.000029 | **-2.90%** [-5.05%, -0.84%] | -2.05% |
| ALL | `resid_top20` (`p_soft-B1`) | 1,790 | 84.73% | -4.14pp | 84.13% | 15.87% | +3.62pp | +0.48pp [-1.15%, +2.02%] | -0.000720 | **-2.27%** [-4.17%, -0.49%] | -1.74% |
| ALL | `nonmkt_36f_top20` | 1,790 | 93.31% | +4.45pp | 92.63% | 7.37% | -4.87pp | +0.43pp [-0.92%, +1.70%] | -0.000235 | **-1.81%** [-3.26%, -0.46%] | -1.19% |
| YES | Base `[0.80,0.99]` | 2,905 | 87.61% | — | 87.02% | 12.98% | — | +0.45pp [-0.81%, +1.74%] | -0.000716 | **-1.98%** [-3.40%, -0.47%] | -1.50% |
| YES | `rank_top20` | 581 | 93.64% | **+6.04pp** | 92.77% | 7.23% | -5.75pp | +0.19pp [-2.10%, +2.28%] | -0.000135 | **-1.98%** [-4.35%, +0.28%] | -1.37% |
| YES | `resid_top20` | 581 | 82.89% | -4.72pp | 81.58% | 18.42% | +5.44pp | -0.22pp [-3.27%, +2.59%] | -0.002102 | **-3.32%** [-7.05%, +0.25%] | -2.73% |
| NO | Base `[0.80,0.99]` | 6,043 | 89.47% | — | 88.10% | 11.90% | — | -0.28pp [-1.36%, +0.73%] | -0.000265 | **-2.75%** [-3.89%, -1.64%] | -2.23% |
| NO | `rank_top20` | 1,209 | 96.43% | **+6.96pp** | 94.95% | 5.05% | -6.85pp | -0.25pp [-1.62%, +1.10%] | -0.000332 | **-2.54%** [-3.87%, -1.24%] | -1.78% |
| NO | `resid_top20` | 1,209 | 83.05% | -6.43pp | 80.56% | 19.44% | +7.54pp | -1.41pp [-3.80%, +0.99%] | -0.000197 | **-4.68%** [-7.48%, -1.80%] | -4.12% |

### 3.2 Equal-Ask Bands (`within_top20_psoft` vs `within_top20_resid`)

| Band | Side | Base ROI | `TOP20 p_soft` dAsk | `TOP20 p_soft` exB1 | `TOP20 p_soft` ROI [gid CI] | `TOP20 resid` dAsk | `TOP20 resid` exB1 | `TOP20 resid` ROI [gid CI] |
|---|---|---:|---:|---:|---|---:|---:|---|
| `80–85c` | ALL | -4.73% | +0.54pp | +0.26pp | -2.45% [-7.28%, +1.99%] | -0.36pp | +0.13pp | -3.13% [-7.92%, +1.47%] |
| `80–85c` | YES | -3.60% | +0.85pp | +1.28pp | -1.05% [-7.37%, +5.54%] | -0.71pp | +1.91pp | -1.17% [-8.26%, +5.49%] |
| `80–85c` | NO | -5.50% | +1.42pp | -1.26pp | -3.75% [-9.61%, +1.94%] | -0.85pp | +0.95pp | -2.46% [-8.18%, +2.74%] |
| `85–90c` | ALL | -1.02% | +0.75pp | +2.63pp | +0.82% [-1.88%, +3.30%] | -0.11pp | -0.06pp | **-2.44%** [-5.78%, +0.60%] |
| `85–90c` | YES | -0.29% | +1.18pp | +3.14pp | +1.43% [-2.72%, +5.47%] | -0.84pp | -0.82pp | **-3.46%** [-9.13%, +1.74%] |
| `85–90c` | NO | -1.43% | +1.57pp | +4.08pp | +2.54% [-0.81%, +5.78%] | -0.99pp | -0.56pp | **-3.10%** [-7.49%, +1.03%] |
| `90–95c` | ALL | -2.20% | +1.03pp | -0.41pp | -2.50% [-5.62%, +0.30%] | -0.21pp | +0.24pp | -2.01% [-4.63%, +0.45%] |
| `90–95c` | YES | -2.19% | +1.65pp | +1.91pp | -0.02% [-3.73%, +3.32%] | -0.89pp | +0.17pp | -2.27% [-7.27%, +2.28%] |
| `90–95c` | NO | -2.20% | +1.47pp | +0.48pp | -1.53% [-4.58%, +1.07%] | -0.42pp | -2.43pp | -4.99% [-8.89%, -1.55%] |
| `>=95c` | ALL | -2.69% | +1.40pp | -0.45pp | -2.70% [-4.89%, -0.74%] | -0.23pp | -0.49pp | -2.81% [-5.46%, -0.49%] |
| `>=95c` | YES | -2.30% | +1.84pp | +1.03pp | -1.25% [-6.17%, +1.37%] | -0.58pp | +1.22pp | -1.18% [-8.51%, +3.72%] |
| `>=95c` | NO | -2.76% | +1.49pp | -0.88pp | -3.11% [-5.70%, -0.83%] | +0.09pp | +0.22pp | -2.13% [-5.04%, +0.27%] |
| `80–90c` | ALL | -2.62% | +2.41pp | +2.01pp | +0.08% [-2.12%, +2.16%] | -1.40pp | +0.27pp | **-2.65%** [-5.24%, -0.36%] |
| `80–90c` | YES | -1.82% | +2.95pp | +2.32pp | +0.42% [-2.80%, +3.47%] | -2.56pp | +0.79pp | **-2.26%** [-7.01%, +2.38%] |
| `80–90c` | NO | -3.10% | +3.38pp | +2.68pp | +0.91% [-1.57%, +3.39%] | -3.06pp | +0.35pp | **-2.94%** [-6.81%, +0.98%] |

- **Multiplicity (`197` formal tests):** `18` pass BH `q <= 0.05` (0 pass Holm `p <= 0.05`), and **all 18 are `dBust_vs_base`**. **0 / 197** pass BH on `roi_ceil`, `excess_vs_b1`, or `dBrier`.

---

## 4. Incremental Check vs Live CoS-065 Shadow Logger (`55d5eadee`)

On the same 16-night F3 YES `[0.80, 0.99]` panel (`n=2,905`):
- **Overlap:** `FBQ-458` YES `top20%` (`n=581`) overlaps `167/333` (`50.15%`, Jaccard `0.2236`) of `ARM1_YES_F_NO_BUST20` and `383/581` (`65.92%`, Jaccard `0.3121`) of `SL_R4_OVERDISP_CUSHION`.
- **Standalone & Incremental Performance:**

| Arm / Combination | n | Mean Ask | Hit | Excess vs B1 [gid CI] | dBrier | Taker ROI Ceil [gid CI] |
|---|---:|---:|---:|---|---:|---|
| `ARM1_YES_F_NO_BUST20` (CoS-065 live shadow) | 333 | 91.21% | 93.39% | **+3.24pp** [+0.06%, +5.98%] | +0.000967 | **+1.26%** [-2.12%, +4.35%] |
| `YES_SL_R4_OVERDISP_CUSHION` (CoS-065 live shadow) | 1,029 | 90.30% | 90.86% | +1.59pp [+0.00%, +3.19%] | -0.000279 | -0.54% [-2.38%, +1.24%] |
| `ARM1_YES_F_NO_BUST20` + `FBQ-458 p_soft top50%` | 166 | 93.98% | 93.37% | +0.47pp [-3.92%, +4.14%] | +0.000134 | **-1.69%** [-6.44%, +2.22%] |
| `FBQ-458 YES top20%` **excluding** `F_no_bust20` | 414 | 93.51% | 92.51% | +0.06pp [-2.55%, +2.62%] | -0.000246 | **-2.12%** [-4.97%, +0.43%] |
| `FBQ-458 YES resid top20%` **excluding** `F_no_bust20` | 549 | 82.75% | 80.87% | -0.79pp [-3.89%, +2.21%] | -0.002615 | **-4.03%** [-7.67%, -0.42%] |

---

## 5. Maker Adverse-Selection Check (`shadow_sim.parquet`)

*(Note: `shadow_quotes.db` was offloaded on 2026-12-23 per `offload_20261223T2205_shadow_quotes_manifest.json`; this check uses its extracted `research/freebuff_runs/fbq404_work/shadow_sim.parquet` — 9 NBA dates `< 15`-night gate, `1,765` matched `[0.80, 0.99]` legs.)*

| Cohort | Posted | Passive Bid Fill | Bid dAS | Bid Maker ROI [gid CI] | Penny+1c Fill | +1c dAS | +1c Maker ROI [gid CI] |
|---|---:|---:|---:|---|---:|---:|---|
| `ALL [0.80,0.99]` | 1,765 | 189 (10.71%) | -2.29pp | -1.38% [-7.91%, +3.86%] | 1,038 (58.81%) | -0.23pp | -0.05% [-1.98%, +1.80%] |
| `FBQ-458 TOP20 p_soft` | 283 | 21 (7.42%) | +4.78pp | +3.04% [-7.71%, +8.46%] | 135 (47.70%) | -0.85pp | **-3.34%** [-10.08%, +1.97%] |
| `FBQ-458 TOP10 p_soft` | 113 | 5 (4.42%) | +6.48pp | +6.84% (n=5, unusable) | 51 (45.13%) | +4.14pp | +1.22% [-5.90%, +5.53%] |
| `FBQ-458 TOP20 resid` | 508 | 86 (16.93%) | -2.73pp | **-4.03%** [-15.43%, +4.61%] | 326 (64.17%) | +4.51pp | +0.50% [-3.60%, +4.33%] |
| `COS065 ARM1 YES F_no_bust20` | 123 | 13 (10.57%) | +6.36pp | +12.26% [+10.29%, +14.55%] | 64 (52.03%) | +8.61pp | **+8.86%** [+4.35%, +11.49%] |

---

## 6. Final Verdict & Recommendation

- **Verdict:** **`KILL`** `FBQ-458` (soft-monotone 37f ridge) as a betting/shadow candidate and downgrade its `MASTER_FINDINGS.md` status from `DEPLOYABLE FIX` to `KILL / NO EDGE (bust_reduction / higher-ask tautology)`, matching `FBQ-463` and `FBQ-464`.
- **Keep `nba_physicality.parquet` (`1cf9b7b80`):** The feature backfill itself is clean, strictly causal, and 100% joined; it simply has no edge inside `FBQ-458`'s market-dominated monotone ridge.
- **No change to CoS-065 prospective shadow logger (`55d5eadee`):** `ARM1_YES_F_NO_BUST20` and `t2702u` Side-Flip A2/A3 remain the right shadow leads without adding `FBQ-458`.
