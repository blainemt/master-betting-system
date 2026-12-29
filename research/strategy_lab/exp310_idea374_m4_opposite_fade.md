# Exp 310 — IDEA-374 + V-374a: Opposite-Side Fade / Maker-Provide on Exp 308 M4 Traps

- **Dates:** `2026-12-03` to `2026-12-22` (`18` slate days for pooled/NBA/NCAAB, `9` days `TOO SHORT` for NHL; exact Exp 308 M4 pipeline, `scalar`/`void_scalar` excluded).
- **Strongest counterargument:** Wide bid-ask spreads and taker vig kill **BOTH** sides of Exp 308 M4 traps. Across all `35–70c` and `70–85c` opposite-side **TAKER** fades (`M4A_broken_mono`, `M4A_kink_ge3c/5c`, `M4B_stale_alt_ge3c/5c`, `M4_ALL_UNION`, and every NBA/NHL/NCAAB split in `V-374a`), **0 / 26** taker cells clear the `>+3%` & `CI > 0` gate (pooled `35–70c` opp taker = `-4.75%`, `dCI [-11.06%, +1.33%]`, `gCI [-11.68%, +1.97%]`, `BH q=0.561`). Passive **maker-at-bid+1c** on wide-spread `M4B_stale_alt` (`medSpread = 5.0–5.5c`, 38% > 6c) shows positive raw CIs (`+14.62%` / `+26.79%` in `35–70c`) **ONLY** under an unrealistic 100%-fill / zero-adverse-selection upper bound AND **STILL FAILS BH/Holm multiplicity (`BH q = 0.325 / 0.156`, `Holm q >= 0.306`)**.
- **Confidence:** **High** on closing M4 (zero surviving cells after multiplicity across 52 tested arms).

## Key Results (`35–70c` Primary Band, Ceil Fees)
| Trap Slice | n (days) | Orig Trap ROI | Opp Taker ROI (dCI / gCI) | Opp Maker bid+1c ROI (dCI / gCI) | Med Spread (<=6c%) | BH q (Taker / Maker) |
|---|---:|---:|---|---|---:|---|
| `M4A_broken_mono` | 276 (18d) | -9.52% | -4.98% ([-12.48%, +5.00%] / [-17.60%, +7.99%]) | +3.50% ([-5.20%, +14.99%] / [-10.45%, +16.95%]) | 1.0c (90.6%) | 0.723 / 0.874 |
| `M4A_kink_ge3c` | 465 (18d) | -9.54% | -1.55% ([-10.05%, +7.21%] / [-11.40%, +7.53%]) | +2.79% ([-6.31%, +12.15%] / [-6.91%, +11.83%]) | 1.0c (98.7%) | 0.891 / 0.874 |
| `M4A_kink_ge5c` | 334 (18d) | -8.41% | -2.08% ([-13.80%, +10.47%] / [-14.56%, +9.85%]) | +2.35% ([-9.42%, +15.88%] / [-10.45%, +14.63%]) | 1.0c (98.8%) | 0.891 / 0.891 |
| `M4B_stale_alt_ge3c` | 239 (18d) | -20.80% | -5.54% ([-10.86%, +0.06%] / [-14.35%, +2.97%]) | +14.62% ([+4.24%, +22.90%] / [+1.93%, +26.15%])* | 5.0c (61.5%) | 0.561 / 0.325 |
| `M4B_stale_alt_ge5c` | 120 (16d) | -31.80% | +3.49% ([-5.53%, +13.90%] / [-9.80%, +17.36%]) | +26.79% ([+9.26%, +38.54%] / [+9.14%, +43.96%])* | 5.5c (62.5%) | 0.874 / 0.156 |
| `M4_ALL_UNION` | 717 (18d) | -12.01% | -4.75% ([-11.06%, +1.33%] / [-11.68%, +1.97%]) | +5.14% ([-1.85%, +11.59%] / [-1.90%, +12.71%]) | 1.0c (85.4%) | 0.561 / 0.561 |

*Maker-at-bid+1c assumes 100% passive fill with zero adverse selection and still fails BH/Holm (`q >= 0.156`).

## V-374a Sport Splits (`M4_ALL_UNION`, `35–70c` & `70–85c`)
- **NBA `35–70c`** (`n=146, 14d`): Taker `+3.02%` `[-7.79%, +11.61%]`, Maker `+6.83%` `[-3.89%, +15.83%]`, `BH q >= 0.633`.
- **NHL `35–70c`** (`n=15, 9d`, `TOO SHORT`): Taker `-36.64%`, Maker `-34.57%`, `BH q = 0.561`.
- **NCAAB `35–70c`** (`n=556, 18d`): Taker `-6.16%` `[-11.21%, +0.24%]`, Maker `+5.90%` `[-0.92%, +13.78%]`, `BH q >= 0.561`.
- **NCAAB `70–85c`** (`n=445, 18d`): Taker `-14.32%` `[-31.66%, +0.94%]`, Maker `+0.56%` `[-18.88%, +18.21%]`, `BH q >= 0.561`.

## Verdict
- **IDEA-374 & V-374a:** **FAIL — FORMALLY CLOSE M4.** Wide spreads + taker vig kill both sides; zero cells survive BH/Holm multiplicity.
