# Exp 323 Results: NCAAB Post-OT & Back-to-Back (1-Day Rest) Fatigue

- **Spec:** `research/strategy_lab/exp323_spec.md` (SHA-256: `3f653ea5a030251ae60c340afe8440ee3ffed6991405380531621652f71380cc`)
- **Script:** `research/strategy_lab/exp323_cbb_fatigue.py` | **JSON:** `research/strategy_lab/exp323_results.json`
- **Dataset:** 27,808 completed NCAAB games (2023-2027); 19,184 matched to closing lines (2024-2027); 790 real Kalshi `KXNCAAMBSPREAD`/`KXNCAAMBTOTAL` recorder events (Dec 2026).
- **Verdict:** **`NO_EDGE`** for standalone betting (**High confidence**); **Opposite-sign defensive UNDER-trap lead** on post-OT/B2B totals (**Moderate confidence**, not promoted).

## Strongest Counterargument First
1. **Unconditional CBB closing-total OVER drift:** Across all 19,169 games with closing totals in 2024-2027, `mean(total_resid) = +0.64 pts [+0.39, +0.90]` (`NON-OT = +0.60 pts [+0.34, +0.85]`). Roughly half of `C08` (`+1.42 pts`) is baseline drift rather than OT fatigue.
2. **Opposite-sign post-hoc discipline & vig:** Pre-registered H1 for `C06`/`C08` was **UNDER (`< 0`)**. The observed **OVER** residual (`ANY_OT_SHORT - NON_OT = +0.82 pts`, positive in 4/4 seasons) still yields **`-0.91% [-6.81%, +4.54%]`** exact-vig OVER ROI (`p=0.762`), failing to clear sportsbook vig or Kalshi taker fees.
3. **Cross-sport port failure:** Scout #397's NBA won-OT ATS fade (`C03`, `n=515`) is flat (`+0.002 pts [-0.93, +0.90]`, `p=0.9880`). `B2B_UNILAT` (`C04`, `+0.56 pts [-0.48, +1.75]`) fails significance and shows no H2 collapse tail (`C11 = -0.32 pts [-1.47, +0.79]`).
4. **Real Kalshi taker cells lose across the board:** `C16` YES `-2.93% [-31.01%, +23.38%]`, `C17` NO `-9.43% [-35.05%, +15.59%]`, `C18` Total NO `-13.14% [-31.85%, -2.02%]`.

## Formal 18-Cell Summary (Game-Day Clustered 95% Bootstrap CIs, B=4,000)
| Cell | Description | n (days) | Mean | 95% CI | p (2-sided) | BH q | Holm p |
|------|-------------|----------|------|--------|-------------|------|--------|
| C01 | OT_UNILAT opp ATS resid (pts) | 961 (282) | +0.190 | [-0.479, +0.817] | 0.5815 | 0.7476 | 1.0000 |
| C02 | OT_UNILAT opp ATS ROI (exact vig) | 961 (282) | -2.96% | [-8.88%, +2.89%] | 0.2970 | 0.6210 | 1.0000 |
| C03 | OT_UNILAT_WON opp ATS resid (pts) | 515 (240) | +0.002 | [-0.932, +0.901] | 0.9880 | 0.9880 | 1.0000 |
| C04 | B2B_UNILAT opp ATS resid (pts) | 478 (96) | +0.564 | [-0.478, +1.750] | 0.3105 | 0.6210 | 1.0000 |
| C05 | B2B_UNILAT opp ATS ROI (exact vig) | 478 (96) | +4.45% | [-5.39%, +15.20%] | 0.3740 | 0.6732 | 1.0000 |
| C06 | BOTH_B2B total resid (pts, H1<0) | 709 (101) | +0.965 | [-0.173, +2.095] | 0.0945 | 0.2835 | 1.0000 |
| C07 | BOTH_B2B UNDER ROI (exact vig) | 709 (101) | -9.24% | [-16.43%, -2.16%] | 0.0125 | 0.0612 | 0.2000 |
| C08 | ANY_OT_SHORT total resid (pts, H1<0) | 989 (285) | +1.418 | [+0.496, +2.320] | 0.0025 | 0.0315 | 0.0450 |
| C09 | ANY_OT_SHORT UNDER ROI (exact vig) | 989 (285) | -8.24% | [-13.87%, -2.72%] | 0.0035 | 0.0315 | 0.0595 |
| C10 | CLOSE_REG_CTRL falsification ATS (pts) | 1894 (375) | -0.093 | [-0.586, +0.395] | 0.7045 | 0.8454 | 1.0000 |
| C11 | B2B_UNILAT H2-minus-H1 margin (pts) | 478 (96) | -0.316 | [-1.469, +0.786] | 0.5765 | 0.7476 | 1.0000 |
| C12 | B2B_UNILAT WF-OOS synth alt-85 (pp) | 346 (72) | +2.28pp | [-1.60pp, +5.84pp] | 0.2415 | 0.6210 | 1.0000 |
| C13 | BOTH_B2B WF-OOS synth alt-UNDER-85 (pp) | 500 (74) | +0.20pp | [-2.39pp, +2.68pp] | 0.8620 | 0.9127 | 1.0000 |
| C14 | Held-out 2027 B2B_UNILAT ATS (pts) | 34 (18) | +0.735 | [-1.853, +3.500] | 0.5535 | 0.7476 | 1.0000 |
| C15 | Held-out 2027 BOTH_B2B total (pts) | 95 (15) | +3.521 | [+0.773, +6.687] | 0.0150 | 0.0612 | 0.2250 |
| C16 | Kalshi SPREAD YES rested taker ROI | 249 (12) | -2.93% | [-31.01%, +23.38%] | 0.7770 | 0.8741 | 1.0000 |
| C17 | Kalshi SPREAD NO fatigued taker ROI | 128 (14) | -9.43% | [-35.05%, +15.59%] | 0.4710 | 0.7476 | 1.0000 |
| C18 | Kalshi TOTAL NO UNDER taker ROI | 497 (13) | -13.14% | [-31.85%, -2.02%] | 0.0170 | 0.0612 | 0.2380 |

## Per-Season Consistency & Post-Hoc Baseline Diagnostic
- `ANY_OT_SHORT` vs `NON-OT` total residual by season: **2024** `+1.42 vs +0.91` (`+0.52`), **2025** `+1.56 vs +0.61` (`+0.96`), **2026** `+1.14 vs +0.55` (`+0.60`), **2027** `+1.77 vs -0.05` (`+1.82`).
- Regulation-only (`periods == 2`): `ANY_OT_SHORT` `+0.32 pts [-0.59, +1.26]` vs `NON-OT` `-0.56 pts [-0.82, -0.29]` (diff `+0.88 pts`); current-game OT rate `6.57%` vs `5.65%`.
- Exact-vig OVER ROI on `ANY_OT_SHORT`: `-0.91% [-6.81%, +4.54%]` (`p=0.762`) vs `NON-OT` `-4.67% [-6.13%, -3.20%]`.
