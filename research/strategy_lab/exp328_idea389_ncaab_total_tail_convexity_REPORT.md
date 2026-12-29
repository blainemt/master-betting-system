# Exp 328 — IDEA-2026-12-24-389: Opposite-Side 0.05–0.35 Tail Buying on Kalshi KXNCAAMBTOTAL

- **Timestamp:** 6:22 PM PT Dec 24, 2026
- **Claimed:** `exp_claims.jsonl` #328 (`routine-2026-12-24-1812`)
- **Locked Spec SHA-256:** `ff4bc3f584d1b7f263bf60ac5a547d34cc80c3d28b78e3982aca58ed50ee0e6f`
- **Standing-Order Conflict Flag:** **CONFLICTS** with Dec 2 10:01 PM PT `p >= 0.80` standing order (tests `0.05–0.35` longshot tails). Strictly paper/offline audit; **0 live wiring**.
- **Verdict:** **KILLED — PREMISES REFUTED & SEVERE NEGATIVE EDGE (`-19.99%` taker ROI, `BH q = 0.0000`, `Holm p = 0.0000`; `0/24` cells positive & significant; DO NOT PROMOTE; 0 LIVE WIRING).** Confidence: **High**.

## Strongest Counterargument (Confirmed Head-On)
IDEA-389 extrapolated Exp 326's `chalk_capture` diagnostic (`sigma_imp ≈ 13.14`) to hypothesize that Kalshi `KXNCAAMBTOTAL` under-disperses tails by ~21% vs realized NCAAB `sd = 16.59`, creating a +5pp to +11pp mirror edge on opposite-side `0.05–0.35` longshots. **That premise fails on the full liquid ladder:**
1. **Selection-Artifact Resolution:** `chalk_capture` only records extreme `>=0.88` chalk rungs (with wide spreads up to 15–26c), biasing fitted `sigma_imp` downward to `~13.14`. On the full liquid `quote_time_log` `KXNCAAMBTOTAL` ladder (`537` matched events at `spread <= 0.05`; `569` at `spread <= 0.15`), Kalshi ALREADY prices totals with **`sigma_imp = 16.20` (median `16.13`, IQR `[15.77, 16.51]`)** — within `2.4%` of multi-season realized `sd = 16.59` (`n = 13,697` OOS games, 2025–2027).
2. **Zero Mid-Price Underpricing:** Even at zero spread and zero fee (`C15` `hit - mid` on `0.05–0.35`, `n = 6,637`, `701` events, `19` dates), the opposite tail hits **`-1.32 pp` BELOW mid** (`14.65%` hit vs `15.97%` mid; `CI_ev [-2.66pp, +0.11pp]`, `CI_dt [-2.57pp, +0.06pp]`), with `OVER YES` at `-2.70 pp` and `UNDER NO` at `-0.03 pp`.
3. **Severe Taker & Maker Bleed:** Paying `2.2c` average spread + Kalshi's `1c–2c` ceil-cent taker fee on `17c` average asks produces **`-19.99%` taker ROI** (`CI_dt [-27.37%, -11.90%]`, LODO `[-22.36%, -18.56%]`, `BH q = 0.0000`, `Holm p = 0.0000`), negative in every price band, both sides, and both `CLOSE` (`-16.18%`) and `BLOWOUT` (`-25.26%`) regimes. Passive maker orders (`bid` and `bid+1c`, strict crossing before tip) also bleed `-13.23%` and `-17.69%` on `0.05–0.35`.

## Key Results Summary (24 Locked Cells, 19 Dates Dec 3–23 2026, `B = 2,000` Event & Date Cluster Bootstrap)

| Cell | Metric / Slice | n (events, dates) | Mean | CI_event | CI_date | LODO | BH q | Holm p |
|---|---|---:|---:|---|---|---|---|---|
| **C1** | **CBB Taker ROI 0.05–0.35 (spr≤5c)** | **6,637 (701, 19)** | **-19.99%** | [-29.26%, -10.35%] | [-27.37%, -11.90%] | [-22.36%, -18.56%] | **0.0000** | **0.0000** |
| C2 | CBB Taker ROI 0.05–0.15 (spr≤5c) | 3,123 (660, 19) | -18.82% | [-33.18%, -3.61%] | [-30.97%, -3.92%] | [-22.69%, -16.60%] | 0.0549 | 0.2880 |
| C3 | CBB Taker ROI 0.15–0.25 (spr≤5c) | 2,055 (674, 19) | -18.39% | [-27.17%, -9.08%] | [-28.97%, -8.11%] | [-22.27%, -16.29%] | **0.0000** | **0.0000** |
| C4 | CBB Taker ROI 0.25–0.35 (spr≤5c) | 1,459 (676, 19) | -24.75% | [-32.02%, -17.51%] | [-31.97%, -17.69%] | [-26.83%, -22.90%] | **0.0000** | **0.0000** |
| C5 | CBB Taker ROI OVER YES 0.05–0.35 | 3,203 (658, 19) | -27.40% | [-40.96%, -12.75%] | [-40.94%, -5.04%] | [-32.28%, -22.44%] | 0.0570 | 0.3230 |
| C6 | CBB Taker ROI UNDER NO 0.05–0.35 | 3,434 (690, 19) | -13.08% | [-27.56%, +2.75%] | [-30.97%, +0.84%] | [-17.99%, -9.97%] | 0.1600 | 1.0000 |
| C9 | CBB Taker ROI CLOSE (`|spr|≤4.5`) | 1,871 (194, 19) | -16.18% | [-33.20%, +1.85%] | [-35.55%, -1.40%] | [-21.92%, -11.98%] | 0.1600 | 1.0000 |
| C10 | CBB Taker ROI BLOWOUT (`|spr|≥14.5`) | 1,524 (163, 19) | -25.26% | [-42.88%, -6.23%] | [-37.59%, -13.60%] | [-28.75%, -21.38%] | 0.0520 | 0.2470 |
| **C11** | **Mirror Chalk 0.65–0.95 (spr≤5c)** | **6,194 (701, 19)** | **-0.86%** | [-2.58%, +0.92%] | [-2.33%, +0.72%] | [-1.25%, -0.48%] | 0.4188 | 1.0000 |
| C12 | CBB Taker ROI 0.05–0.35 (spr≤15c) | 7,323 (735, 19) | -22.24% | [-30.78%, -13.18%] | [-30.87%, -14.17%] | [-24.47%, -20.12%] | **0.0000** | **0.0000** |
| C15 | CBB Hit − Mid (pp) 0.05–0.35 | 6,637 (701, 19) | -1.32 pp | [-2.66, +0.11] | [-2.57, +0.06] | [-1.63, -1.06] | 0.1600 | 1.0000 |
| C16 | CBB Hit − Mid (pp) 0.05–0.15 | 3,123 (660, 19) | +0.30 pp | [-1.11, +1.85] | [-0.95, +1.71] | [-0.10, +0.55] | 0.7817 | 1.0000 |
| C19 | CBB Maker BID 0.05–0.35 (11.4% fill) | 762 (366, 17) | -13.23% | [-34.82%, +9.74%] | [-36.78%, +10.39%] | [-21.78%, -8.60%] | 0.3560 | 1.0000 |
| C20 | CBB Maker BID+1c 0.05–0.35 (25.3% fill) | 1,689 (570, 17) | -17.69% | [-31.95%, -0.76%] | [-36.65%, +3.21%] | [-24.06%, -14.17%] | 0.1600 | 1.0000 |
| C21 | CBB Maker BID 0.05–0.15 (5.0% fill) | 153 (118, 17) | +7.23% | [-43.36%, +71.25%] | [-49.36%, +57.45%] | [-6.41%, +19.76%] | 0.8484 | 1.0000 |
| C22 | CBB Maker BID+1c 0.05–0.15 (16.2% fill) | 495 (315, 17) | -7.91% | [-36.41%, +24.04%] | [-47.85%, +45.41%] | [-23.97%, -0.25%] | 0.7920 | 1.0000 |
| C23 | NBA Control Taker ROI 0.05–0.35 | 1,588 (102, 16) | -29.43% | [-54.43%, -4.64%] | [-59.98%, +4.00%] | [-42.18%, -24.02%] | 0.1600 | 1.0000 |
| C24 | NBA Control Hit − Mid (pp) 0.05–0.35 | 1,588 (102, 16) | -2.38 pp | [-5.60, +1.11] | [-5.90, +1.89] | [-4.14, -1.70] | 0.3560 | 1.0000 |

## Multiplicity
`N_cells = 24` (`0/24` positive & significant; `4/24` pass Holm `p < 0.05` and `5/24` pass BH `q < 0.05`, all **significantly negative**). Updated `m = 6,286 + 24 = 6,310`.
