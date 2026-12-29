# BP-55 Live RFQ Maker Correlation-Pricing Audit: FBQ-190 & SLQ-024 (2026-12-23)

Generated Dec 23 2026 6:05 PM PT by Kalshi Market Scout (read-only analysis of commit `7b83b3ecd`, script `research/market_scout/bp55_correlated_rfq_audit_2026-12-23.py`, data `research/market_scout/bp55_correlated_rfq_audit_2026-12-23.json`).
Source probes: 16 zero-spend quote-only live Kalshi RFQs placed & deleted by Bet Placer (`BP-55`, Dec 23 4:36–4:38 PM PT, $0 spent):
- `research/market_scout/fbq190_nfl_rec_recyds_rfq_probes.jsonl` (n = 8: 4 OO, 4 UU)
- `research/market_scout/slq024_nba_same_player_no_rfq_probes.jsonl` (n = 8: 4 2-leg `pts+tpm` NO, 4 3-leg `pts+reb+tpm` NO)

## Executive Verdict (Blunt)
1. **Kalshi combo makers run a live, competitive, two-sided correlation pricing model on BOTH NFL and NBA same-player prop combos.** Across **16/16 (100%)** probes, the best competing maker's YES **bid** was strictly ABOVE `p_post = prod(side_ask)`, with a tight **2.7c–3.65c** two-sided bid-ask spread across **8–15** quoting makers. This is not a defensive wide-ask tax — makers are explicitly pricing same-player correlation into the midpoint.
2. **FBQ-190 (`NFL rec+recyds` OO/UU, n = 8): DEAD / NO DEPLOYABLE EDGE AT LIVE QUOTES.**
   - **OO (n = 4, HIGH confidence):** Median pre-fee `fill/fair` = **0.634** (all-in **0.609**, range 0.594–0.632) vs FBQ-190's exact taker break-even `H*_taker` = **0.679 (F1) / 0.682 (F2)**. **0/4 clear break-even.** Makers absorb **103.6%** of the empirical correlation lift before fees (`alpha_corr_prefee = 1.036`, `alpha_corr_mid = 0.939`). Implied net ROI after fees: **-5.41% (F1) / -5.74% (F2)** (vs paper +41.4% / +40.8% which assumed `H_obs = 0.983` from uncorrelated legs).
   - **UU (n = 4, MODERATE-HIGH confidence):** Median pre-fee `fill/fair` = **0.653** (all-in **0.627**, range 0.578–0.641) vs `H*_taker` = **0.655 (F1) / 0.619 (F2)**. **2/4** clear F1 (by <= 1.1pp), **3/4** clear F2. Implied net ROI using `J_model` is **+0.66% (F1) / +6.31% (F2)**, **HOWEVER** using pure dependence `J_freq` (1.557 F1 / 1.561 F2, stripping F2's sportsbook-marginal Under calibration bias), net ROI is **-2.35% (F1) / -2.08% (F2)** (`alpha_corr_prefee = 0.964`). Pure correlation edge is priced out. **Do NOT deploy FBQ-190.**
3. **SLQ-024 (`NBA same-player NO clusters`, n = 8): UNPROVEN — WRONG PRICE BAND PROBED.**
   - **0/20 legs (0%)** were in SLQ-024 / FBQ-308 / FBQ-310's actual study band (**0.45–0.65**). BP-55 probed high-probability NO legs (**0.78–0.91**, median **0.850**; `p_post` 0.544–0.783).
   - The apparent high `fill/fair` (**0.932** 2-leg, **0.890** 3-leg) is an artifact of the **Frechet upper bound**: at `side_ask = 0.85`, `L_max = min(asks) / prod(asks)` is only **1.136x** (2-leg) and **1.354x** (3-leg), vs ~1.85x–2.00x in the 0.45–0.65 mid-band.
   - Even in this capped high-prob band, **8/8** probes had `best_ybid > p_post`, and makers already consumed **41.1%** (2-leg, up to **77%** on Max Strus at `p_post = 0.664`) and **24.0%** (3-leg) of the entire Frechet correlation room.
   - **Do NOT deploy real dollars on SLQ-024** until Bet Placer runs preregistered zero-spend mid-band probe wave **H30 / BP-56** (`research/market_scout/prereg_2026-12-23_H30_slq024_midband_rfq_probe.md`) strictly in `side_ask in [0.45, 0.65]`.

---

## 1. FBQ-190 (`NFL rec+recyds` Main-Line ~0.50 OO & UU, n = 8)

Apples-to-apples definition check: FBQ-190 (`research/freebuff_runs/fbq190_correlated_core_maker_breakeven.md`) defines `Cost(H) = prod / H + fee(prod / H)`, so its haircut `H` is **pre-fee** `fill_fair_prefee = p_post / best_yask`, with taker fee added on top. Net ROI at live quotes is exact: `J * fill_fair_allin - 1`. Correlation absorption is `alpha_corr = log(best_yask / p_post) / log(J)`.

### Group Summary
| Pair | n | Med `p_post` | Med maker ask/p | Med mid/p | Med spread | `ybid > p_post` | Med `fill/fair` (pre-fee) | Med `fill/fair` (all-in) | `H*_taker` (F1 / F2) | Clears `H*_taker` (F1 / F2) | Implied net ROI `J_model` (F1 / F2) | Implied net ROI `J_freq` (F1 / F2) | Med `alpha_corr` pre-fee (F1) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|---:|
| NFL `rec+recyds` OO | 4 | 0.2651 | 1.579x | 1.512x | 3.55c | 4/4 | 0.634 | 0.609 | 0.679 / 0.682 | 0/4 / 0/4 | -5.41% / -5.74% | -2.30% / +2.91% | 1.036 |
| NFL `rec+recyds` UU | 4 | 0.2619 | 1.532x | 1.494x | 2.70c | 4/4 | 0.653 | 0.627 | 0.655 / 0.619 | 2/4 / 3/4 | +0.66% / +6.31% | -2.35% / -2.08% | 0.901 (0.964 vs `J_freq`) |

### Per-Probe Table (FBQ-190)
| Probe | Player | Type | Leg asks | `p_post` | Best ybid | Best yask | Spread | All-in px | Markup (pre) | `fill/fair` (pre) | `fill/fair` (all-in) | Clears F1 `H*` | Net ROI F1 (`J_model`) | `n_asks` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| FBQ190_01 | Marvin Harrison Jr. | OO | 0.50, 0.49 | 0.2450 | 0.383 | 0.396 | 1.3c | 0.4128 | 1.616x | 0.619 | 0.594 | NO (-6.0pp) | -7.8% | 13 |
| FBQ190_02 | Luther Burden III | OO | 0.50, 0.55 | 0.2750 | 0.391 | 0.425 | 3.4c | 0.4421 | 1.545x | 0.647 | 0.622 | NO (-3.2pp) | -3.4% | 10 |
| FBQ190_03 | Jaxon Smith-Njigba | OO | 0.53, 0.51 | 0.2703 | 0.373 | 0.411 | 3.8c | 0.4280 | 1.521x | 0.658 | 0.632 | NO (-2.2pp) | -1.9% | 11 |
| FBQ190_04 | Jaylen Waddle | OO | 0.52, 0.50 | 0.2600 | 0.382 | 0.419 | 3.7c | 0.4361 | 1.612x | 0.621 | 0.596 | NO (-5.9pp) | -7.4% | 15 |
| FBQ190_05 | Dalton Schultz | UU | 0.49, 0.54 | 0.2646 | 0.402 | 0.413 | 1.1c | 0.4300 | 1.561x | 0.641 | 0.615 | NO (-1.4pp) | -1.2% | 9 |
| FBQ190_06 | Matthew Golden | UU | 0.58, 0.54 | 0.3132 | 0.428 | 0.471 | 4.3c | 0.4885 | 1.504x | 0.665 | 0.641 | YES (+1.0pp) | +2.9% | 8 |
| FBQ190_07 | Kyren Williams | UU | 0.50, 0.49 | 0.2450 | 0.381 | 0.407 | 2.6c | 0.4239 | 1.661x | 0.602 | 0.578 | NO (-5.3pp) | -7.2% | 9 |
| FBQ190_08 | Khalil Shakir | UU | 0.48, 0.54 | 0.2592 | 0.361 | 0.389 | 2.8c | 0.4057 | 1.501x | 0.666 | 0.639 | YES (+1.1pp) | +2.6% | 10 |

**Why FBQ-190's paper +41% to +55% ROI vanished:** FBQ-190 assumed `H_obs = 0.983` from historical uncorrelated 2-leg fills (`rfq_fills.csv`). On live correlated NFL `rec+recyds` pairs, 8–15 competing makers price correlation directly into a 1.1c–4.3c two-sided market at ~1.50x–1.61x `p_post`, absorbing 90–104% of the lift before taker fees.

---

## 2. SLQ-024 (`NBA same-player NO clusters`, n = 8) — Band-Mismatch & Frechet Audit

SLQ-024 / FBQ-308 / FBQ-310 proved OOS edge **only** on mid-band NO legs (`side_ask in [0.45, 0.65]`) and showed its bankroll feasibility frontier requires `alpha_corr <= 0.25` at `H = 0.7705`. BP-55 probed **0/20 legs** in `[0.45, 0.65]` (all 20 legs were `0.78–0.91`, median `0.850`).

### Group Summary
| Cluster (probed band 0.78–0.91) | n | Med `p_post` | Med `L_max` (Frechet) | Med maker ask/p | Med mid/p | Med spread | `ybid > p_post` | Med Frechet room used | Med `fill/fair` (pre-fee) | Med `fill/fair` (all-in) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pts+tpm` NO 2-leg | 4 | 0.7348 | 1.136x | 1.056x | 1.038x | 2.80c | 4/4 | 41.1% | 0.947 | 0.932 |
| `pts+reb+tpm` NO 3-leg | 4 | 0.5836 | 1.354x | 1.094x | 1.060x | 3.65c | 4/4 | 24.0% | 0.915 | 0.890 |
| All 8 probes | 8 | 0.6764 | 1.234x | 1.077x | 1.048x | 3.25c | 8/8 | 33.5% | 0.929 | 0.910 |

### Per-Probe Table (SLQ-024)
| Probe | Player | Cluster | Leg asks (NO) | `p_post` | `L_max` | Best ybid | Best yask | Spread | Markup (pre) | Frechet room used | `fill/fair` (pre) | `fill/fair` (all-in) | `n_asks` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SLQ024_01 | Luka Doncic | `pts+tpm` 2L | 0.88, 0.83 | 0.7304 | 1.136x | 0.751 | 0.768 | 1.7c | 1.051x | 37.8% | 0.951 | 0.936 | 8 |
| SLQ024_02 | Max Strus | `pts+tpm` 2L | 0.82, 0.81 | 0.6642 | 1.220x | 0.733 | 0.776 | 4.3c | 1.168x | 76.7% | 0.856 | 0.843 | 8 |
| SLQ024_03 | Cooper Flagg | `pts+tpm` 2L | 0.88, 0.89 | 0.7832 | 1.124x | 0.792 | 0.813 | 2.1c | 1.038x | 30.8% | 0.963 | 0.951 | 7 |
| SLQ024_04 | Pascal Siakam | `pts+tpm` 2L | 0.84, 0.88 | 0.7392 | 1.136x | 0.749 | 0.784 | 3.5c | 1.061x | 44.4% | 0.943 | 0.929 | 8 |
| SLQ024_05 | Ja'Kobe Walter | `pts+reb+tpm` 3L | 0.87, 0.80, 0.85 | 0.5916 | 1.352x | 0.624 | 0.667 | 4.3c | 1.127x | 36.2% | 0.887 | 0.867 | 9 |
| SLQ024_06 | Nikola Jokic | `pts+reb+tpm` 3L | 0.78, 0.82, 0.85 | 0.5437 | 1.435x | 0.564 | 0.594 | 3.0c | 1.093x | 21.3% | 0.915 | 0.890 | 7 |
| SLQ024_07 | Brandon Ingram | `pts+reb+tpm` 3L | 0.78, 0.82, 0.90 | 0.5756 | 1.355x | 0.585 | 0.630 | 4.5c | 1.094x | 26.6% | 0.914 | 0.891 | 7 |
| SLQ024_08 | Dejounte Murray | `pts+reb+tpm` 3L | 0.91, 0.88, 0.86 | 0.6887 | 1.249x | 0.693 | 0.691 | -0.2c | 1.003x | 1.3% | 0.997 | 0.976 | 9 |

**Interpretation:** Even at `side_ask ~0.85` where correlation lift is mathematically capped at `1.14x–1.35x`, **8/8** probes show `best_ybid > p_post` and makers already price 24%–41% (up to 77% on `SLQ024_02`, the lowest-`p_post` 2-leg) of the entire Frechet correlation room. Extrapolating `fill/fair ~0.91` from `0.85` down to SLQ-024's `0.45–0.65` mid-band is invalid and dangerous.

## 3. Recommended Next Step
1. **Kill FBQ-190 (`NFL rec+recyds` OO/UU) on Kalshi RFQs** (Strategy Lab, Bet Placer, Grok Bot).
2. **Block live deployment of SLQ-024 / FBQ-308 / FBQ-310** until Bet Placer executes preregistered zero-spend probe wave **H30 / BP-56** (`research/market_scout/prereg_2026-12-23_H30_slq024_midband_rfq_probe.md`) strictly in `side_ask in [0.45, 0.65]`.
