# Exp 330 (IDEA-385): NFL High-Wind (>=15 mph) Cross-Market Transmission to Team Totals, QB Passing/Rush Substitution, Closing Book WR/RB Props & Real Kalshi Ladder Calibration

- **Timestamp:** 2026-12-25 6:39 AM PT
- **Claim:** `exp_claims.jsonl` #330 (`routine-2026-12-25-0617`)
- **Script:** `research/strategy_lab/exp330_nfl_wind_crossmarket.py` (spec SHA-256 `593c0b45ef8b5f86...`; see JSON for full hash)
- **Results JSON:** `research/strategy_lab/exp330_nfl_wind_crossmarket_results.json`
- **Multiplicity:** `N_cells = 18` (BH FDR + Holm-Bonferroni across all 18 locked cells; `(season, week)`-clustered bootstrap `B = 4,000`, `SEED = 330`).

## Strongest Counterargument (Lead)
1. **Closing prop lines likely absorb most of the physical wind drop:** While outdoor `wind >= 15 mph` slashes team passing yards by `-23.19 yds/team` (`Holm p = 0.0090`, 5/5 OOS seasons) relative to a game-total/team-total baseline, **Part B does not condition on closing QB passing-yard prop lines** (not on disk for 2021–2025). When we DO condition on real closing sportsbook lines in **Part C (2023–2025 WR receiving yards, `n = 1,263`)**, the `+4.56 pp` UNDER residual fails BH/Holm (`q_BH = 0.1275`, `p_Holm = 0.5524`), fails against the calm-outdoor control (`+3.52 pp`, `CI [-0.91, +7.91]`), fails real closing book ROI (`+2.03%`, `CI [-6.10%, +9.04%]`), and is overwhelmingly driven by a single season (**2025: `+8.86 pp`** vs **2023: `+1.76 pp`**, **2024: `+0.12 pp`**).
2. **Team-total alt-UNDER is strictly weaker than Exp 324's full-game total alt-UNDER:** Splitting a game total into two team totals halves the mean shift (`-1.38 pts/team` vs `-2.76 pts/game`) while keeping team-level variance high, shrinking the 80%-band edge from Exp 324's `+6.89 pp` (`Holm p = 0.0360`) to `+3.54 pp` (`CI [-0.11, +7.09]`, `BH q = 0.1478`).
3. **Both sub-variants (V-385a rushing substitution & V-385b dome-visitor team total) are refuted:** Rushing-yards 80% YES alt-floor has the **wrong sign** (`-4.18 pp`, `p = 0.1300`), closing book rush-yards OVER is dead zero (`-0.13 pp`, `p = 0.9953`), and dome-visitor team-total alt-UNDER is dead zero (`-0.28 pp`, `p = 0.9803`).
4. **Real Kalshi 2026 prop friction is steep:** At 80c, `KXNFLRECYDS`/`KXNFLREC` have `2.0c` median half-spread + `2.0c` exact ceil-cent taker fee = **`4.0 pp` taker break-even** (`KXNFLPASSYDS`/`KXNFLRSHYDS`: `3.5 pp`; `KXNFLTOTAL`: `3.0 pp`).

## Key Results (All 18 Locked Cells)
| Cell | Sample | Clusters | Est | 95% CI | Raw p | BH q | Holm p |
|---|---|---:|---:|---|---:|---:|---:|
| `TT1_HW_80` (Team-total 80% UNDER, wind>=15) | n=408 (204g) | 108 | +3.54 pp | [-0.11, +7.09] | 0.0575 | 0.1478 | 0.6898 |
| `TT2_HW_85` (Team-total 85% UNDER, wind>=15) | n=408 (204g) | 108 | **+3.97 pp** | **[+1.07, +6.74]** | 0.0070 | **0.0252** | 0.0980 |
| `TT3_CALM_CTRL_80` (Calm outdoor <10 control) | n=2,372 | 193 | -0.07 pp | [-1.71, +1.52] | 0.9453 | 0.9953 | 1.0000 |
| `TT4_DOME_VISITOR_HW_80` (V-385b dome visitor) | n=65 | 50 | -0.28 pp | [-10.86, +9.54] | 0.9803 | 0.9953 | 1.0000 |
| `TT5_HIGH_TT_HW_80` (Implied TT >= 24.0) | n=129 | 80 | +0.35 pp | [-6.03, +6.47] | 0.8953 | 0.9953 | 1.0000 |
| `TT6_HW_VS_CALM_MEAN` (Mean TT resid diff) | 408/2,372 | 193 | **-1.38 pts** | **[-2.36, -0.38]** | 0.0065 | **0.0252** | 0.0975 |
| `QB1_PASS_HW_80` (Team pass yds 80% UNDER) | n=190 | 50 | **+9.50 pp** | **[+4.75, +13.97]** | 0.0005 | **0.0030** | **0.0090** |
| `QB2_PASS_HW_85` (Team pass yds 85% UNDER) | n=190 | 50 | **+8.69 pp** | **[+5.60, +11.59]** | 0.0005 | **0.0030** | **0.0090** |
| `QB3_PASS_HW_VS_CALM_MEAN` (Mean pass yds diff) | 190/1,078 | 96 | **-23.19 yds** | **[-32.79, -13.25]** | 0.0005 | **0.0030** | **0.0090** |
| `RB1_RUSH_YDS_HW_FLOOR80` (V-385a rush 80% floor) | n=190 | 50 | -4.18 pp | [-9.66, +1.06] | 0.1300 | 0.2599 | 1.0000 |
| `RB2_RUSH_ATT_HW_VS_CALM_MEAN` (V-385a carries) | 190/1,078 | 96 | +0.61 att | [-0.29, +1.47] | 0.1700 | 0.3059 | 1.0000 |
| `BK1_RECYDS_HW_UNDER_ALL` (Book WR rec yds UNDER) | n=1,263 | 22 | +4.56 pp | [+0.29, +8.33] | 0.0425 | 0.1275 | 0.5524 |
| `BK2_RECYDS_HW_UNDER_ALT70` (Book alt-UNDER>=70%) | n=34 | 12 | +2.85 pp | [-9.20, +24.04] | 0.6578 | 0.8458 | 1.0000 |
| `BK3_REC_HW_UNDER_ALL` (Book receptions UNDER) | n=581 | 22 | +0.98 pp | [-3.02, +4.79] | 0.6138 | 0.8458 | 1.0000 |
| `BK4_RUSHYDS_HW_OVER_ALL` (V-385a book rush OVER) | n=622 | 22 | -0.13 pp | [-8.45, +8.03] | 0.9953 | 0.9953 | 1.0000 |
| `BK5_RECYDS_CALM_CTRL` (Book WR calm control) | n=10,826 | 53 | +1.04 pp | [-0.83, +2.86] | 0.2669 | 0.4368 | 1.0000 |
| `BK6_RECYDS_HW_VS_CALM_DIFF` (Book WR HW - Calm) | 1,263/10,826 | 54 | +3.52 pp | [-0.91, +7.91] | 0.1095 | 0.2463 | 1.0000 |
| `BK7_RECYDS_HW_BOOK_ROI` (Book WR UNDER ROI) | n=1,263 | 22 | +2.03% | [-6.10%, +9.04%] | 0.5929 | 0.8458 | 1.0000 |

## V-308a Spec Curve & Season Consistency
- **Team-Total Alt-UNDER (2016–2025):** Positive in **8/10** OOS seasons; V-308a locked spec curve (40 specs: wind >=12/14/15/16/18 x q=75/80/85/90 x emp/gauss) **PASSES**: `90.0%` positive, `47.5%` clear 0.
- **Team Passing Yards Alt-UNDER (2021–2025):** Positive in **5/5** OOS seasons (`+13.38, +9.30, +2.18, +10.65, +8.12 pp`).
- **Closing Book WR Receiving Yards UNDER (2023–2025):** Unstable across seasons (**2023: `+1.76 pp` / `-2.72%` ROI; 2024: `+0.12 pp` / `-7.27%` ROI; 2025: `+8.86 pp` / `+10.49%` ROI**).

## Verdict & Confidence
- **V-385a (Rushing Substitution YES Floor) & V-385b (Dome-Visitor Team-Total UNDER):** **KILLED** (High confidence).
- **WR Receiving Yards / Receptions Closing-Line Residual (Part C):** **NO EDGE / DO NOT PROMOTE** (Moderate-High confidence; single-season 2025 spike, fails BH/Holm and real closing book ROI, and faces `4.0 pp` Kalshi taker break-even).
- **Team-Total Alt-UNDER (`TT2_HW_85` `+3.97 pp`, `BH q = 0.0252`) & QB Passing Yards Physical Truncation (`QB1` `+9.50 pp`, `Holm p = 0.0090`):** **MECHANISM CONFIRMED / PROSPECTIVE SHADOW LEAD ONLY — DO NOT PROMOTE (0 LIVE WIRING).** Full-game `KXNFLTOTAL` (Exp 324, `+6.89 pp`, `3.0 pp` taker BE) remains strictly superior to `KXNFLTEAMTOTAL` (`+3.54–3.97 pp`), and `KXNFLPASSYDS` requires prospective real closing Kalshi prop-line conditioning before any promotion. Confidence: **High** on physical mechanism & kills; **Low** on surviving real Kalshi prop taker friction once conditioned on closing QB prop lines.
