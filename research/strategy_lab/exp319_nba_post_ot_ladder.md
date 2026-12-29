# Exp 319 — NBA Post-OT & Won-OT Fatigue: Walk-Forward OOS Alt-Spread Ladder, 80%-Band Veto, Close-Win Control & Kalshi KXNBASPREAD Calibration (Scout #397)

- **Spec SHA-256:** `d1839848619e79b7ccf66248f17e2b56a61fa2d445cdb31df7f3dbcd11819459` (`exp319_spec.md`, paper-only offline backtest)
- **Sample:** `7322` historical team-games (2023-24..2025-26) + `654` 2026-27 team-games (Oct 20 – Dec 22, 2026). Walk-forward OOS = 2024-25, 2025-26, 2026-27 (`n=120` single-sided `won_prev_ot`, `n=123` `lost_prev_ot`, `n=243` `any_prev_ot`).
- **Expanding-window baseline non-OT ATS SD:** 2024-25 `13.478`, 2025-26 `13.506`, 2026-27 `13.677`.
- **Empirical Kalshi `KXNBASPREAD` half-spread (`data/snapshots.db`, 18,645 quotes):** 80%-band `0.632c`, 50%-band `0.700c`, 39%-band `0.965c`.

## Strongest Counterargument
1. **0 of 18 formal cells survive BH FDR (`q < 0.05`) or Holm (`p_holm < 0.05`)** (lowest `BH q = 0.126`, lowest `Holm p = 0.162`).
2. **Close-win falsification fails (`C04`):** `won_prev_ot` vs `won_non_ot_close` (previous non-OT win by 1–5 pts) is `-1.67 pts [-4.28, +1.01]` (`p=0.219`, `q=0.438`).
3. **Effect attenuated sharply in 2025-26:** `won_prev_ot` ATS residual fell from `-5.18` (2023-24) and `-4.54` (2024-25) to `-0.90` (2025-26, `-110` fade ROI `-4.55%`, `hit80_diff +2.63pp`).
4. **Both 80%-band & 70%-band VETO cells fail OOS (`C07 -3.65pp [-11.37, +4.19]`, `C08 -2.31pp [-11.88, +5.92]`).**
5. **All Kalshi ladder ROIs (`C09..C16`) use synthetic expanding-window fair-mid + average `snapshots.db` half-spread**, not real historical Kalshi fills, and Scout #397 already inspected 2023–26 & Oct–Dec 22 2026-27.

## Per-Season Diagnostics (`won_prev_ot` vs Controls)
| Season | n (`won_ot`) | `won_ot` ATS | `lost_ot` ATS | `close_win` ATS | `hit80` diff (pp) | Fade `-110` ROI |
|---|---:|---:|---:|---:|---:|---:|
| 2023-24 | 57 | -5.18 | 0.89 | -0.64 | -15.82 | +7.18% |
| 2024-25 | 56 | -4.54 | 0.23 | -0.51 | -8.60 | +26.14% |
| 2025-26 | 50 | -0.90 | -1.20 | -2.21 | +2.63 | -4.55% |
| 2026-27 | 14 | -2.43 | -3.64 | 1.06 | -6.42 | +22.73% |

## 18 Formal Cells (Walk-Forward OOS 2024-25..2026-27 + 2026-27 Slice, Game-Clustered 95% CI, `B=2,000`)
| Cell | n | Point | 95% CI | p | BH q | Holm | Description |
|---|---:|---:|---|---:|---:|---:|---|
| C01 | 243 | -1.79 pts | [-3.51, -0.01] | 0.047 | 0.169 | 0.705 | OOS any_prev_ot vs non_ot ATS resid |
| C02 | 120 | -2.78 pts | [-5.19, -0.45] | 0.014 | 0.126 | 0.238 | OOS won_prev_ot vs non_ot ATS resid |
| C03 | 123 | -0.83 pts | [-3.20, +1.64] | 0.509 | 0.702 | 1.000 | OOS lost_prev_ot vs non_ot ATS resid [control] |
| C04 | 120 | -1.67 pts | [-4.28, +1.01] | 0.219 | 0.438 | 1.000 | OOS won_prev_ot vs won_non_ot_close(1-5) ATS resid [falsification] |
| C05 | 120 | +12.95 ROI % | [-2.99, +30.45] | 0.107 | 0.285 | 1.000 | OOS Fade won_prev_ot at -110 main-line ATS |
| C06 | 243 | +2.92 ROI % | [-9.65, +14.70] | 0.663 | 0.702 | 1.000 | OOS Fade any_prev_ot at -110 main-line ATS |
| C07 | 120 | -3.65 pp | [-11.37, +4.19] | 0.393 | 0.643 | 1.000 | VETO OOS won_prev_ot 80%-band YES (ats>-10.5) vs non_ot |
| C08 | 120 | -2.31 pp | [-11.88, +5.92] | 0.579 | 0.702 | 1.000 | VETO OOS won_prev_ot 70%-band YES (ats>-6.5) vs non_ot |
| C09 | 120 | +10.91 ROI % | [+2.40, +18.37] | 0.009 | 0.126 | 0.162 | OOS Fade won_prev_ot opp 80%-band YES (synth 0% maker) |
| C10 | 120 | +8.40 ROI % | [+0.06, +15.69] | 0.035 | 0.169 | 0.560 | OOS Fade won_prev_ot opp 80%-band YES (Kalshi taker) |
| C11 | 120 | +18.33 ROI % | [+1.67, +36.67] | 0.047 | 0.169 | 0.705 | OOS Fade won_prev_ot opp main-line YES (synth 0% maker) |
| C12 | 120 | +12.81 ROI % | [-4.67, +28.70] | 0.111 | 0.285 | 1.000 | OOS Fade won_prev_ot opp main-line YES (Kalshi taker) |
| C13 | 120 | -1.53 ROI % | [-22.49, +21.51] | 1.000 | 1.000 | 1.000 | OOS Fade won_prev_ot opp +3.5 aggr YES (synth 0% maker) |
| C14 | 120 | -7.69 ROI % | [-29.29, +11.94] | 0.475 | 0.702 | 1.000 | OOS Fade won_prev_ot opp +3.5 aggr YES (Kalshi taker) |
| C15 | 88 | +10.50 ROI % | [-9.00, +30.00] | 0.338 | 0.608 | 1.000 | OOS Fade won_prev_ot (rest<=1) opp main-line YES (Kalshi taker) |
| C16 | 63 | +18.03 ROI % | [-6.18, +42.24] | 0.155 | 0.349 | 1.000 | OOS Fade won_prev_ot (favorite) opp main-line YES (Kalshi taker) |
| C17 | 14 | -2.45 pts | [-12.05, +8.05] | 0.587 | 0.702 | 1.000 | 2026-27 slice won_prev_ot vs non_ot ATS resid |
| C18 | 14 | -6.42 pp | [-35.27, +16.27] | 0.641 | 0.702 | 1.000 | 2026-27 slice won_prev_ot 80%-band YES (ats>-10.5) vs non_ot |

## Asymmetric Ladder Observation (Unverified Shadow Lead Only)
- `C10` (Fade `won_prev_ot` via opponent 80%-band alt-spread YES, Kalshi taker): `+8.40% [+0.06%, +15.69%]` (`p=0.035`, `BH q=0.169`; by season: 2024-25 `13.84%`, 2025-26 `2.56%`, 2026-27 `7.57%`). `C09` (0% maker): `+10.91% [+2.40%, +18.37%]` (`p=0.009`, `q=0.126`; by season: 2024-25 `16.46%`, 2025-26 `4.92%`, 2026-27 `10.08%`).
- Notice the asymmetry: `won_prev_ot` teams do not reliably lose by 11+ (`C07 -3.65pp`, `C14 -7.69%`), but they rarely **win** by 11+, making the opponent's 80%-band cushion the only rung that clears taker cost on point estimate. Because it fails BH FDR (`q=0.169`), fails close-win falsification (`C04`), and uses synthetic mids, **DO NOT PROMOTE**.

## Verdict
**NO EXECUTABLE EDGE VALIDATED (0/18 BH/Holm pass).** Confidence: **moderate-high** that no live taker edge or veto is proven; **low** that `C10` survives real Kalshi asks in post-Dec-23 prospective holdout. Holdout kill rule (aligned with Scout #397): track post-Dec-23 2026-27 `won_prev_ot` games (`n >= 60`); kill if real-ask `C10` ROI `<= 0%` or `won_prev_ot` ATS `> -1.0 pts`.
