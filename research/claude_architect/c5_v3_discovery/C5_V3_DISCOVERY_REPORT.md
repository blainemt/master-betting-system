

---

## C5-mid + C1-min v3 Discovery Results (Agent37 Tier 2, Dec 26 2026 PT — strictly `<= 2026-12-26`)

**VERDICT: 0 of 100 clearing cell-sides survive Empirical Bayes shrinkage (`shrunk_pnl_pp > 0`). Per frozen v3 rules, C5 is KILLED on the logged series at T-60.** No cell is chosen to advance to the final set. **All numbers below are discovery-only (19 PT dates, Dec 3–26; zero Dec 27+ outcomes read).**

- **Run:** Agent37 Tier 2 batch `5d0a0baa6a484f78b836d6520266db2b` (20.3s compute, $0.00022, instance deleted/verified). Timestamp: `2026-12-27T05:14Z` (`2026-12-26 21:14 PT`).
- **Ledger:** **1 entry**, **132 cell-sides searched**; prior tries in `experiment_log.jsonl` (9,621 total): `FBQ-033` (68 log / 34 report), `FBQ-034` (189 log / 101 report), `FBQ-004` (24), `FBQ-040` (70).
- **Overall T-60 (`57,398` scored markets / `890` games / `19` PT dates; `0` voids/cancellations; `281` scalar settlements scored at `settlement_value_dollars`; `460` active late Dec 26 excluded):**
  - YES midpoint error: **`-0.20 pp`** (max cluster SE `0.35`, `t = -0.58`)
  - YES net profit after ask+fee: **`-2.13 pp`** (SE `0.35`, `t = -6.01`)
  - NO net profit after ask+fee: **`-1.69 pp`** (SE `0.35`, `t = -4.76`)
  - Hierarchical shrinkage (EB): **`tau² = 0.0 pp²`** (`tau = 0.000 pp`) across 100 clearing cell-sides (also `tau² = 0.0` on 56 cells mid-err & PnL) — all cell spread is consistent with sampling noise around the additive cost curve.
- **C1-min (pooled `logit(p) = a + b*logit(mid)`, YES-only, leave-whole-date-out CV, 19 dates):**
  - Unit-weighted: raw `mid` log-loss **`0.473171`** vs CV **`0.473095`** (`Δ = -0.000076`), Brier `0.153864`→`0.153841`, fit `a=-0.0004, b=1.0342`.
  - Unweighted: raw `mid` log-loss **`0.470002`** vs CV **`0.47009`** (`Δ = +0.000088`, **worse**), Brier `0.152837`→`0.152857`, fit `a=0.0037, b=1.0194`.
- **Dropped markets & scalar settlements by series:**
  - T-60: `binary=57,117`, `scalar=281` (`KXNBAREB:68, KXNBA3PT:60, KXNBAAST:53, KXNBAPTS:53, KXNHLPTS:47`), `unsettled_active=460`, `void_cancelled=0`.
  - T-15: `binary=44,879`, `scalar=113` (`KXNBA3PT:30, KXNBAPTS:27, KXNBAREB:24, KXNBAAST:22, KXNHLPTS:10`), `unsettled_active=463`.
  - T-120: `binary=55,012`, `scalar=431` (`KXNBA3PT:106, KXNBAREB:104, KXNBAPTS:92, KXNBAAST:84, KXNHLPTS:45`), `unsettled_active=456`.
- **Diagnostic observation (NOT selectable, discovery noise/structure):** `NCAAB spread` YES `50-70` (`mid_err=+4.73 pp, t=+2.23, pnl=+2.26 pp, t=+1.07, shrunk=-1.97 pp`) and `70-90` (`mid_err=+4.69 pp, t=+2.08, pnl=+2.52 pp, t=+1.12, shrunk=-1.33 pp`) drove the largest raw midpoint gap (mirroring `-4.7 pp` on NO `30-50`/`10-30`), and T-15 showed `NCAAB ML 90+` YES/NO `+2.39/+2.34 pp` (`t≈2.7`, `shrunk=+0.01 pp`). Mild favorite-longshot slope (`b≈1.03`), still ≤0 after EB shrinkage/fees (and NCAAB cannot enter Kalshi parlays).

### Top 5 raw cell-sides (T-60, clearing `>=60g/12d` — ALL shrink negative)
| Sport | Type | Band | Side | g | d | Mid err (pp) | Ask+fee PnL (pp) | SE | t | Shrunk (pp) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NBA | spread | 30-50 | NO | 103 | 18 | +7.52 | +5.19 | 5.05 | +1.03 | -2.69 |
| NHL | total | 50-70 | YES | 122 | 17 | +5.05 | +2.86 | 4.45 | +0.64 | -1.69 |
| NHL | total | <10 | YES | 97 | 17 | +3.64 | +2.52 | 3.25 | +0.78 | -1.72 |
| NCAAB | spread | 70-90 | YES | 334 | 17 | +4.69 | +2.52 | 2.25 | +1.12 | -1.33 |
| NCAAB | spread | 50-70 | YES | 577 | 17 | +4.73 | +2.26 | 2.10 | +1.07 | -1.97 |

### Sensitivity (reported only — NEVER used to choose cells)
| Window | Scored m/g/d | YES mid err (pp, t) | YES PnL (pp, t) | NO PnL (pp, t) | C1-min ΔLL (w / unw) | tau² | Shrunk>0 |
| --- | --- | --- | --- | --- | --- | ---: | ---: |
| T-15 [5,25] | 44,992/731/19 | +0.12 (+0.29) | -1.94 (-4.83) | -2.14 (-5.34) | -0.000052 / +0.000084 | 0.0 | 2 |
| T-60 [45,75] (primary) | 57,398/890/19 | -0.20 (-0.58) | -2.13 (-6.01) | -1.69 (-4.76) | -0.000076 / +0.000088 | 0.0 | 0 |
| T-120 [105,135] | 55,443/854/19 | -0.20 (-0.56) | -2.12 (-5.85) | -1.68 (-4.67) | -0.000053 / +0.000103 | 0.0 | 0 |

### All 66 cells — T-60 discovery (including small cells)
| Sport | Type | Band | g | d | 60g/12d? | Mid err | YES PnL (t) | NO PnL (t) | Shrunk all |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| NBA | moneyline | <10 | 0 | 0 | small | — | — (—) | — (—) | -0.98 |
| NBA | moneyline | 10-30 | 38 | 13 | small | +9.66 | +7.87 (+1.05) | +7.98 (+1.07) | -1.75 |
| NBA | moneyline | 30-50 | 78 | 18 | Y | +1.25 | -0.98 (-0.18) | -0.92 (-0.17) | -2.34 |
| NBA | moneyline | 50-70 | 78 | 18 | Y | -1.46 | -3.89 (-0.70) | -3.41 (-0.62) | -0.67 |
| NBA | moneyline | 70-90 | 39 | 13 | small | -9.14 | -10.43 (-1.42) | -11.27 (-1.51) | -0.38 |
| NBA | moneyline | 90+ | 0 | 0 | small | — | — (—) | — (—) | -0.18 |
| NBA | prop | <10 | 117 | 18 | Y | -0.43 | -1.95 (-5.38) | -1.13 (-1.37) | -1.77 |
| NBA | prop | 10-30 | 117 | 18 | Y | -0.63 | -2.70 (-4.67) | -2.31 (-2.95) | -2.54 |
| NBA | prop | 30-50 | 117 | 18 | Y | -0.26 | -2.69 (-3.07) | -2.51 (-2.96) | -3.13 |
| NBA | prop | 50-70 | 117 | 18 | Y | +0.15 | -2.33 (-2.76) | -2.01 (-2.29) | -1.47 |
| NBA | prop | 70-90 | 117 | 18 | Y | +0.72 | -1.40 (-1.73) | -0.97 (-1.68) | -1.17 |
| NBA | prop | 90+ | 117 | 18 | Y | +0.42 | -1.34 (-1.60) | -0.73 (-1.98) | -0.97 |
| NBA | spread | <10 | 116 | 18 | Y | +2.09 | +0.90 (+0.51) | — (—) | -1.52 |
| NBA | spread | 10-30 | 116 | 18 | Y | +0.86 | -1.52 (-0.76) | +7.48 (+0.96) | -2.29 |
| NBA | spread | 30-50 | 116 | 18 | Y | +0.89 | -4.26 (-1.81) | +5.19 (+1.03) | -2.88 |
| NBA | spread | 50-70 | 116 | 18 | Y | -1.01 | -10.23 (-2.04) | -0.29 (-0.12) | -1.22 |
| NBA | spread | 70-90 | 116 | 18 | Y | -0.62 | -10.94 (-1.41) | -1.72 (-0.86) | -0.93 |
| NBA | spread | 90+ | 116 | 18 | Y | -2.17 | — (—) | -3.27 (-1.85) | -0.72 |
| NBA | total | <10 | 116 | 18 | Y | -0.81 | -3.50 (-1.76) | -0.87 (-0.36) | -1.76 |
| NBA | total | 10-30 | 116 | 18 | Y | -0.47 | -1.98 (-0.65) | -2.85 (-0.92) | -2.53 |
| NBA | total | 30-50 | 116 | 18 | Y | +0.89 | +0.60 (+0.14) | -3.69 (-0.86) | -3.12 |
| NBA | total | 50-70 | 116 | 18 | Y | -0.74 | -1.56 (-0.36) | -4.59 (-1.08) | -1.46 |
| NBA | total | 70-90 | 116 | 18 | Y | +0.29 | -0.55 (-0.18) | -2.53 (-0.80) | -1.16 |
| NBA | total | 90+ | 116 | 18 | Y | +0.91 | -1.53 (-0.62) | +1.05 (+0.52) | -0.96 |
| NCAAB | moneyline | <10 | 130 | 16 | Y | -1.75 | -2.48 (-1.89) | -2.63 (-2.02) | -1.37 |
| NCAAB | moneyline | 10-30 | 186 | 17 | Y | -2.08 | -3.98 (-1.40) | -3.46 (-1.20) | -2.14 |
| NCAAB | moneyline | 30-50 | 253 | 17 | Y | +1.90 | -0.26 (-0.08) | -0.32 (-0.10) | -2.73 |
| NCAAB | moneyline | 50-70 | 253 | 17 | Y | -1.77 | -3.80 (-1.24) | -4.08 (-1.31) | -1.07 |
| NCAAB | moneyline | 70-90 | 187 | 17 | Y | +1.89 | -0.17 (-0.06) | +0.74 (+0.26) | -0.77 |
| NCAAB | moneyline | 90+ | 130 | 16 | Y | +1.75 | +1.08 (+0.83) | +0.95 (+0.72) | -0.57 |
| NCAAB | spread | <10 | 633 | 17 | Y | -0.55 | -1.97 (-3.91) | -3.31 (-2.16) | -1.92 |
| NCAAB | spread | 10-30 | 639 | 17 | Y | -0.89 | -1.59 (-1.53) | -6.95 (-3.01) | -2.68 |
| NCAAB | spread | 30-50 | 643 | 17 | Y | -2.25 | -2.86 (-1.64) | -7.25 (-3.38) | -3.28 |
| NCAAB | spread | 50-70 | 643 | 17 | Y | +2.33 | +2.26 (+1.07) | -1.58 (-0.98) | -1.61 |
| NCAAB | spread | 70-90 | 639 | 17 | Y | +0.97 | +2.52 (+1.12) | -1.87 (-1.79) | -1.32 |
| NCAAB | spread | 90+ | 633 | 17 | Y | +0.41 | +0.09 (+0.05) | -1.20 (-2.33) | -1.11 |
| NCAAB | total | <10 | 618 | 17 | Y | +0.19 | -2.21 (-1.74) | -1.46 (-1.27) | -2.15 |
| NCAAB | total | 10-30 | 642 | 17 | Y | -0.12 | -2.70 (-1.74) | -2.26 (-1.51) | -2.92 |
| NCAAB | total | 30-50 | 642 | 17 | Y | -1.59 | -4.08 (-1.61) | -4.04 (-1.89) | -3.52 |
| NCAAB | total | 50-70 | 642 | 17 | Y | +1.48 | -0.80 (-0.38) | -1.13 (-0.43) | -1.85 |
| NCAAB | total | 70-90 | 642 | 17 | Y | +0.33 | -2.28 (-1.51) | -1.67 (-1.19) | -1.56 |
| NCAAB | total | 90+ | 624 | 17 | Y | -0.36 | -2.49 (-2.24) | -1.89 (-1.52) | -1.35 |
| NHL | moneyline | <10 | 0 | 0 | small | — | — (—) | — (—) | -0.88 |
| NHL | moneyline | 10-30 | 13 | 12 | small | -2.44 | -4.34 (-0.35) | -4.26 (-0.34) | -1.65 |
| NHL | moneyline | 30-50 | 111 | 17 | Y | -2.63 | -4.88 (-1.01) | -4.77 (-1.01) | -2.24 |
| NHL | moneyline | 50-70 | 111 | 17 | Y | +2.63 | +0.40 (+0.09) | +0.50 (+0.10) | -0.58 |
| NHL | moneyline | 70-90 | 13 | 12 | small | +2.44 | +0.62 (+0.05) | +0.62 (+0.05) | -0.28 |
| NHL | moneyline | 90+ | 0 | 0 | small | — | — (—) | — (—) | -0.08 |
| NHL | prop | <10 | 124 | 17 | Y | -0.33 | -1.78 (-2.05) | — (—) | -1.67 |
| NHL | prop | 10-30 | 124 | 17 | Y | -1.30 | -3.01 (-2.58) | -9.62 (-1.93) | -2.44 |
| NHL | prop | 30-50 | 124 | 17 | Y | -1.02 | -2.99 (-1.79) | -4.12 (-2.04) | -3.03 |
| NHL | prop | 50-70 | 124 | 17 | Y | +1.11 | -0.99 (-0.49) | -1.29 (-0.78) | -1.37 |
| NHL | prop | 70-90 | 124 | 17 | Y | +0.99 | +5.22 (+1.07) | -0.96 (-0.81) | -1.08 |
| NHL | prop | 90+ | 124 | 17 | Y | +0.60 | — (—) | -0.74 (-0.89) | -0.87 |
| NHL | spread | <10 | 22 | 15 | small | +0.28 | -0.77 (-0.13) | — (—) | -1.43 |
| NHL | spread | 10-30 | 121 | 17 | Y | -1.04 | -2.70 (-1.22) | — (—) | -2.20 |
| NHL | spread | 30-50 | 116 | 17 | Y | +2.95 | +1.78 (+0.33) | -11.46 (-0.76) | -2.79 |
| NHL | spread | 50-70 | 116 | 17 | Y | -3.17 | +7.00 (+0.46) | -6.28 (-1.14) | -1.13 |
| NHL | spread | 70-90 | 121 | 17 | Y | +1.34 | — (—) | -0.28 (-0.13) | -0.83 |
| NHL | spread | 90+ | 26 | 16 | small | -2.31 | — (—) | -3.38 (-0.57) | -0.63 |
| NHL | total | <10 | 124 | 17 | Y | +1.11 | +2.52 (+0.78) | -0.70 (-0.40) | -1.67 |
| NHL | total | 10-30 | 124 | 17 | Y | +0.25 | -1.29 (-0.38) | -1.49 (-0.47) | -2.44 |
| NHL | total | 30-50 | 124 | 17 | Y | -2.91 | -2.29 (-0.50) | -7.25 (-1.63) | -3.03 |
| NHL | total | 50-70 | 124 | 17 | Y | +2.91 | +2.86 (+0.64) | -2.09 (-0.46) | -1.36 |
| NHL | total | 70-90 | 124 | 17 | Y | -0.27 | -1.59 (-0.50) | -2.10 (-0.62) | -1.07 |
| NHL | total | 90+ | 124 | 17 | Y | -1.07 | -0.84 (-0.48) | -4.55 (-1.42) | -0.87 |

### Caveats & scope limits
- **Logged series only:** misses `KXNBATEAMTOTAL`, NBA PRA, `KXNBAREBPROT`, `KXNBA3PTPROT`, `KXNHLAST`, `KXNHLANYGOAL`, NHL SOG, NFL props, MLB.
- **3-date full-listing dropped-event audit:** still owed before choosing any cell (moot for selection since 0 cells qualify, still open for audit completeness).
- **Pooled NBA props:** pts/reb/ast/3pt pooled; stat splits exploratory only.
- **G3 (Pinnacle)** stays separate (waiting on matched Pinnacle counts); **G1/G2** on hold.