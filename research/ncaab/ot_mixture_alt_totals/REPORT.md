# REPORT: OT-Mixture Total Distribution & Spread Heteroskedasticity vs Real Kalshi Alt-Line Asks

- **Date:** 2026-12-23, ~8:00 PM PT (UTC-8)
- **Preregistration:** `PREREG.md` (committed **before** fitting/scoring at `45ba64c5e`)
- **Script / Results:** `run_study.py` -> `results.json`
- **Scope:** Paper / research only. **0 bets, 0 live wiring, 0 protected DB writes, 0 Kalshi API calls.**
- **Seals respected:** `KXNCAAMBTEAMTOTAL` excluded (13 settled PT dates < 14), `coaching_pace` sealed look untouched, 4 flipped neutral games (`401921688`, `401917677`, `401911216`, `401909692`) excluded.

## Blunt Verdict

1. **H1 `PASS_SHAPE` (high confidence — real model upgrade for full-game totals):** On **2027 OOS actuals (`n=2,228` finals)**, replacing Gaussian `T_G` with the exact-mean 2-component OT mixture `T_OT` (fit strictly on 2024–2026) improves NLL by **`-0.008748 [-0.015505, -0.003244]`** (**`p=0.0010`, BH `q=0.0060`**; PT-date-clustered `[-0.015283, -0.003024]`). It improves **both** OT games (`n=118, dNLL=-0.1389`) **and** regulation games (`n=2,110, dNLL=-0.0015`).
2. **Kalshi ALREADY prices the OT right tail (high confidence):** Across **12,102** clean D1 `KXNCAAMBTOTAL` contracts (730 games, 18 PT dates), the Kalshi-mid-implied OT multiplier is **`alpha = 1.15 [1.10, 1.20]`**. Adding `T_OT` cuts MSE vs Kalshi's own mid curve by **46%** (`0.0002227 -> 0.0001197`; `0.0001177` at `alpha=1.15`). So Kalshi's market maker is **not** using a naive Gaussian on alt totals — it actually prices ~15% *more* OT tail than 2024–2026 empirical OT.
3. **H5 `NO_EDGE` (0 / 6 real-ask tail pockets pass; high confidence):** No edge on real Kalshi YES or NO asks after taker/ceil fees. Every unconditional tail bucket loses **-2.0% to -23.2% ceil-fee ROI**.
4. **H2, H3, H4, H6b `KILL`; H6a `OPEN`:** Once OT is separated, regulation total SD needs no `|spread|` heteroskedasticity (`H2 +0.00049, q=0.434`). Spread heteroskedasticity improves 2027 margin actuals nominally (`H6a -0.00298 [-0.00613, -0.00006], p=0.045`) but misses BH-FDR (`q=0.135`) and has zero lift on Kalshi spreads (`H6b +0.000000, q=0.971`).

## Fitted Parameters (2024–2026 Finals Only, `n=16,907`, `OT=5.77%`)

- **Sanity checks:** `corr(actual_margin, -home_spread) = +0.6655`, `corr(actual_total, close_total) = +0.4821`, dropped `49 / 19,184` rows for null periods/scores. Test 2027 OT rate = `5.30%` (`n=2,228`).
- **Gaussian baselines:** `sd_T = 16.529`, `sd_M = 11.205`, `train_mean_e_total = +0.724`.
- **OT logistic `p_OT(|spread|) = sigmoid(a0 + a1 * |spread|)`:** `a0 = -2.2679`, `a1 = -0.07606`.
- **OT shift & component SDs:** `e_reg_mean = -0.442`, `e_ot_mean = +19.774`, **`delta_OT = +20.216 pts`**, `sd_reg = 15.602`, `sd_OT = 19.378`.
- **Hetero `log(sd_reg)`:** `b0 = 2.7348, b1 (early_lt5) = +0.02818, b2 (|spread|) = +0.00098`.
- **Hetero `log(sd_M)`:** `c0 = 2.3823, c1 (early_lt5) = +0.02143, c2 (|spread|) = +0.00365`.

### OT Calibration by `|close_spread|`

| Bucket | n (24–26) | OT % (24–26) | Pred % (24–26) | n (2027) | OT % (2027) | Pred % (2027) |
|---|---:|---:|---:|---:|---:|---:|
| `[0,3]` | 3,890 | 7.74% | 8.24% | 442 | 9.50% | 8.25% |
| `(3,6]` | 4,326 | 6.84% | 6.89% | 429 | 6.53% | 6.91% |
| `(6,10]` | 3,910 | 6.42% | 5.41% | 384 | 8.33% | 5.42% |
| `(10,16]` | 2,760 | 3.41% | 3.85% | 328 | 2.74% | 3.83% |
| `(16,100]` | 2,021 | 1.63% | 1.90% | 645 | 1.09% | 1.56% |

## Primary Hypothesis Table (BH-FDR across 6 tests)

Sign: **candidate minus benchmark (negative = better)**.

| Test | Metric | Mean [95% CI, game-clustered] | p | BH q | Verdict |
|---|---|---:|---:|---:|---|
| `H1` `T_OT - T_G` (2027 actuals) | dNLL | `-0.008748 [-0.015505, -0.003244]` | 0.0010 | **0.0060** | **PASS_SHAPE** |
| `H2` `T_OTH - T_OT` (2027 actuals) | dNLL | `+0.000494 [-0.000573, +0.001619]` | 0.3260 | 0.4344 | KILL |
| `H3` `T_OT - T_G` (Kalshi anchored) | dBrier | `-0.000137 [-0.000377, +0.000112]` | 0.2880 | 0.4344 | OPEN / KILL* |
| `H4` `T_OTH - T_G` (Kalshi anchored) | dBrier | `-0.000121 [-0.000357, +0.000135]` | 0.3620 | 0.4344 | OPEN / KILL* |
| `H6a` `M_HET - M_G` (2027 actuals) | dNLL | `-0.002980 [-0.006128, -0.000062]` | 0.0450 | 0.1350 | OPEN |
| `H6b` `M_HET - M_G` (Kalshi anchored) | dBrier | `+0.000000 [-0.000147, +0.000146]` | 0.9710 | 0.9710 | KILL |

\*H3/H4 point estimates are slightly negative (`dLL = -0.000523 [-0.001214, +0.000136]` on H3) and unfiltered H3 (`n=12,451`) is `-0.000101 [-0.000349, +0.000152]`, consistent with real OT shape helping outcomes slightly, but **not** beating Kalshi's already-OT-priced curve.

### Diagnostic: Anchored Curve vs Kalshi Mid (`n=12,102` D1 totals, `8,984` D1 spreads)

- **Kalshi-implied SDs:** Total `16.2` (vs `sd_T = 16.53`); Spread `11.7` (vs `sd_M = 11.20`).
- **`T_G - mid` Brier:** `+0.000131 [-0.000308, +0.000567]`
- **`T_OT - mid` Brier:** `-0.000005 [-0.000327, +0.000288]` (matches Kalshi mid almost identically)
- **`T_OTH - mid` Brier:** `+0.000010 [-0.000311, +0.000320]`
- **`alpha_implied` (Kalshi mid):** **`1.15 [1.10, 1.20]`**, MSE `0.0002227` (`alpha=0`) vs `0.0001197` (`alpha=1.0`) vs `0.0001177` (`alpha=1.15`).
- **Standalone official model `T_OT - T_G` (no market anchor):** `dBrier = -0.000171 [-0.000441, +0.000118]`, `dLL = +0.000013 [-0.000973, +0.001003]` (dominated by official mean error, not tail shape).

## H5 — Real Pre-Tip Kalshi YES & NO Ask Tail Pockets (`edge >= 0.02`, ceil-to-cent fee)

| Pocket | Side | n | Games | Dates | Mean Ask | Hit | Ceil-Fee ROI [95% CI] |
|---|---|---:|---:|---:|---:|---:|---:|
| `close_high_over` | YES | 30 | 23 | 10 | 0.150 | 0.100 | `-37.51% [-108.5%, +73.8%]` |
| `close_high_under` | NO | 3 | 3 | 3 | 0.707 | 0.667 | `-15.01% [-103.3%, +34.3%]` |
| `big_low_over` | YES | 44 | 29 | 12 | 0.768 | 0.750 | `-4.14% [-28.6%, +16.6%]` |
| `big_low_under` | NO | 5 | 4 | 3 | 0.162 | 0.200 | `-18.14% [-110.6%, +231.0%]` |
| `all_edge2pp_yes` | YES | 194 | 135 | 17 | 0.500 | 0.515 | `+0.27% [-25.9%, +29.2%]` |
| `all_edge2pp_no` | NO | 34 | 27 | 12 | 0.345 | 0.324 | `-40.67% [-77.3%, +1.5%]` |

### Unconditional Total Tail Base Rates (Real YES & NO Asks, No Model Filter)

| Slice | Side | n | Games | Dates | Mean Ask | Hit | Ceil-Fee ROI [95% CI] |
|---|---|---:|---:|---:|---:|---:|---:|
| `close_high_over` (`|sp|<=6, k>=mu+4`) | YES | 2,017 | 295 | 18 | 0.201 | 0.186 | `-16.19% [-41.0%, +10.8%]` |
| `close_high_under` (`|sp|<=6, k>=mu+4`) | NO | 2,017 | 295 | 18 | 0.823 | 0.814 | `-2.93% [-7.3%, +1.4%]` |
| `big_low_over` (`|sp|>=12, k<=mu-8`) | YES | 1,367 | 259 | 18 | 0.856 | 0.849 | `-2.42% [-6.8%, +1.5%]` |
| `big_low_under` (`|sp|>=12, k<=mu-8`) | NO | 1,367 | 259 | 18 | 0.164 | 0.151 | `-24.00% [-45.7%, -0.7%]` |
| `all_low_over_m8` (`k<=mu-8`) | YES | 3,888 | 728 | 18 | 0.853 | 0.838 | `-3.42% [-6.2%, -0.8%]` |
| `all_low_under_m8` (`k<=mu-8`) | NO | 3,888 | 728 | 18 | 0.168 | 0.162 | `-16.45% [-30.9%, -1.6%]` |
| `all_high_over_p8` (`k>=mu+8`) | YES | 3,965 | 728 | 18 | 0.162 | 0.141 | `-23.18% [-39.3%, -5.1%]` |
| `all_high_under_p8` (`k>=mu+8`) | NO | 3,965 | 728 | 18 | 0.863 | 0.859 | `-2.02% [-4.6%, +0.4%]` |

## Operational Takeaway

- **For our own model / pricing:** Adopt `T_OT` (2-component exact-mean OT mixture, NOT `T_OTH`) for full-game alt-total probability conversion whenever upgrading the official model; Gaussian `T_G` systematically misprices the OT right tail relative to both 2027 actuals (`q=0.006`) and Kalshi's curve (+46% lower MSE vs Kalshi mid).
- **For betting:** Do **not** trade OT-tail disagreement against Kalshi takers — Kalshi's market maker already embeds `1.15x` the empirical OT tail.
