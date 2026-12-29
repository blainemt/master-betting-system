# Exp 334 — IDEA-2026-12-25-402 + V-402a + V-402b: Structural Positive-Correlation SGP Pairs vs Real Kalshi RFQ Quotes

- **Date:** 2026-12-26 6:46 AM PT
- **Spec:** `exp334_idea402_spec.json` (SHA-256 `5e0ef2841618096d79b877b1622b2a8e1550df55d6d45c9b73c2465f611e7eba`)
- **Script:** `exp334_idea402_sgp_corr.py`
- **Results:** `exp334_idea402_results.json`
- **Verdict:** **HARD KILL** (`0/12` cells pass promotion gate under either zero-haircut `cut=1.00` ceiling or realistic `cut=1.05` / `1.0854` / `1.6806` RFQ pricing; `0.0%` LODO across every NBA template)
- **Confidence:** **High** (NBA F3 real-ask panel + 2025-26 full-season replication + NFL 2026 empirical physics; Real-Ask NFL V-402a explicitly **DATA-BLOCKED** at `n=0` settled legs)

## Strongest Counterargument (Lead)
Even under a **fantasy zero-haircut RFQ (`cut = 1.00`, paying only exact ceil-cent taker fees with zero market-maker correlation tax)**, **0 of 9 NBA correlation templates achieve positive ROI** (all 9 are negative `-1.76%` to `-7.20%`, all 9 have **`0.0%` LODO**, and 4/4 T2 Cannibalization NO-NO cells are significantly negative with `BH q <= 0.024`). Two structural reasons kill IDEA-402 from first principles:
1. **Upper-tail probability compression kills correlation lift:** On STD `ask >= 0.80` legs (mean marginal hit `~88%`), even CoS-085C's theoretical Gaussian-copula lift at `rho = +0.12` is only `1.0086x` (`+0.6–0.9pp`), nowhere near the `>= 1.03x` target. Out of sample on 2026-27 F3 settled games (`n=6,172` T1 pairs, `109` games, `17` ET dates), realized lift is **`+0.09pp` (`ratio = 1.0011`, date CI `[-2.03, +2.31]pp`)**, replicated at massive scale on full-season 2025-26 OOS (`n=26,056` pairs, `435` games, `161` dates: **`+0.04pp`, `ratio = 1.0005`, `p = 0.9770`**).
2. **Sign error in Template 2 (Cannibalization NO-NO):** Within-team shot/rebound cannibalization (`tm_corr`: `pts_pts = -0.1041`, `reb_reb = -0.0395`, `ast_ast = -0.0410`) implies **negative** correlation between teammate `NO + NO` outcomes (`P(NO, NO) < P(NO)*P(NO)`), not positive! OOS F3 confirms it: `T2_ALL_NO_NO` (`n=13,093`) realizes **`-0.21pp` lift (`ratio = 0.9973`)**, losing `-5.45% [-7.96%, -3.49%]` (`BH q = 0.006`) at `cut = 1.00` and `-9.62%` at `cut = 1.05`.
3. **Real Kalshi RFQ haircuts finish the job:** Break-even `cut*` across all 9 NBA templates is **`0.9244–0.9812`** (requiring market makers to *subsidize* the bettor by `1.9%–7.6%` below `ask1 * ask2`), whereas real Kalshi historical `cut >= 1.00` RFQs (`Exp 327`, `n=192`) have p5 = `1.0500`, sub-25x median = `1.0497`, and overall median = `1.6806`. At `cut = 1.05`, every template bleeds `-6.09%` to `-11.30%`; at `cut = 1.6806`, `-21.13%` to `-27.38%`.

## Data Hygiene & Sample
- **NBA F3 Real-Ask Panel (`quote_time_log/log/*.parquet` + finalized `results.jsonl`):** `8,992` STD `ask >= 0.80` pregame legs (`spread <= 0.05`, `0` `*PROT` YES, lower-cased sides, Nov 28–29 excluded) across **`109` games and `17` ET dates (`2026-12-03` .. `2026-12-25`)**. 100% non-null `player`, `team`, `proj_minutes`, `model_p`, plus `KXNBASPREAD` implied spreads.
- **Historical RFQ Cuts:** Aligned with Exp 327 (`real_kalshi_combos.jsonl`, skipping `559` `leg_grades` rows, excluding Nov 28–29 & in-game): `n=192` `cut >= 1.00` (p5 `1.0500`, median `1.6806`); `sub25x` median `1.0497`; `safe_leg_requote_log.jsonl` top-level `n=167` multi-leg median `2.9424`, 2-leg cross-game `n=2` mean `0.9904`.
- **NFL V-402a Audit:** `snapshots.db` began capturing `KXNFLPASSYDS` (`289` tickers, `16` events) and `KXNFLRSHYDS` (`801` tickers, `16` events) only on `2026-12-25` (`0` settled in `results.jsonl`). Empirical NFL physics evaluated on `nfl_play_by_play_2026.parquet` (`178` settled 2026 games, `356` team-games, Sep–Nov 2026).

## Primary Results Table (12 Pre-Registered Cells)

| Cell | n_pairs | Games / Dates | P_emp vs P_indep | Lift (pp / ratio) | MC Lift Ratio | cut=1.00 ROI [Date 95% CI] | cut=1.05 ROI | BE cut* | Singles ROI | LODO | BH q (1.00) | Holm p (1.00) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `T1_ALL` | 6,172 | 109 / 17 | 78.01% vs 77.93% | +0.09pp (1.0011) | 1.0086 | -2.33% [-4.98, +0.59] | -6.64% | 0.9749 | -1.39% | 0.0% | 0.1499 | 0.5277 |
| `T1_PTS_REB` | 2,707 | 108 / 17 | 76.91% vs 76.83% | +0.08pp (1.0011) | 1.0091 | -3.08% [-6.41, +0.48] | -7.35% | 0.9671 | -1.74% | 0.0% | 0.1499 | 0.5277 |
| `T1_3PT_REB` | 3,465 | 109 / 17 | 78.87% vs 78.78% | +0.09pp (1.0012) | 1.0083 | -1.76% [-4.87, +1.98] | -6.09% | 0.9812 | -1.11% | 0.0% | 0.4222 | 1.0000 |
| `T2_ALL_NO_NO` | 13,093 | 109 / 17 | 77.38% vs 77.59% | -0.21pp (0.9973) | 0.9962 | **-5.45% [-7.96, -3.49]** | -9.62% | 0.9417 | -2.85% | 0.0% | **0.0060** | **0.0120** |
| `T2_PTS_NO_NO` | 5,329 | 109 / 17 | 77.78% vs 78.12% | -0.33pp (0.9957) | 0.9935 | **-4.40% [-7.48, -1.43]** | -8.60% | 0.9529 | -2.21% | 0.0% | **0.0200** | 0.0500 |
| `T2_REB_NO_NO` | 4,632 | 109 / 17 | 76.30% vs 76.29% | +0.00pp (1.0001) | 0.9975 | **-6.74% [-10.36, -4.03]** | -10.85% | 0.9282 | -3.66% | 0.0% | **0.0060** | **0.0120** |
| `T2_AST_NO_NO` | 3,132 | 109 / 17 | 78.29% vs 78.61% | -0.32pp (0.9959) | 0.9975 | **-5.34% [-8.34, -2.06]** | -9.52% | 0.9427 | -2.73% | 0.0% | **0.0240** | 0.0720 |
| `T3_ALL` | 1,286 | 103 / 17 | 74.96% vs 74.57% | +0.39pp (1.0053) | 1.0063 | -3.82% [-8.88, +0.08] | -8.09% | 0.9599 | -2.33% | 0.0% | 0.1259 | 0.4238 |
| `T3_BLOWOUT` (`|spr|>=7.5`) | 347 | 34 / 12 | 72.62% vs 72.76% | -0.14pp (0.9980) | 1.0124 | -7.20% [-18.46, +4.42] | -11.30% | 0.9244 | -3.69% | 0.0% | 0.2745 | 0.8236 |

### Variant Results (`V-402b` & `V-402a`)
- **`V402b_T1_SG_vs_CG`** (`n=6,029`, `108g`, `16d`): SG `77.86%` vs matched-ask CG `76.65%` (`dHit = +1.21pp [+0.06, +2.36]`, game CI `[-0.87, +3.33]`, `dROI = +1.46%`, `p = 0.063`, `BH q = 0.126`). Note: because `T1_ALL`'s own same-game correlation lift is only `+0.09pp`, the `+1.21pp` vs random CG REB legs reflects Leg-2 Big-REB selection bias rather than same-game correlation — and absolute SG ROI is still negative (`-2.53%` at `cut=1.00`, `-6.64%` at `cut=1.05`).
- **`V402b_T2_SG_vs_CG`** (`n=12,856`, `108g`, `16d`): SG `77.33%` vs matched-ask CG `76.98%` (`dHit = +0.34pp [-0.64, +1.35]`, `dROI = +0.41%`, `p = 0.554`, `BH q = 0.554`).
- **`V402a_NFL_2026_PHYS`:** Real-Ask Kalshi panel **DATA-BLOCKED (`n=0` settled)**. On `178` settled 2026 NFL games (`356` team-games, Sep–Nov 2026), `r(QB_PassYds_A, RB1_RushYds_B) = +0.043`; at 80th-pct QB Pass NO (`<= 270.0` yds) + 20th-pct Opp RB1 Rush YES (`>= 38.0` yds), `P_emp = 63.76%` vs `P_indep = 64.99%` (**lift `-1.23pp`, `p = 0.517`**); in lopsided scripts (`|spread| >= 7`, `n=88`), lift is `+0.12pp` (noise).

### Secondary Full-Season 2025-26 NBA OOS Physics Replication (`fs_parlay_legs.parquet`, 435g / 161d)
- `PTS/3PT NO x REB YES` (`n=26,056`): `P_emp = 82.23%` vs `P_indep = 82.19%` -> **lift `+0.04pp [-0.86, +0.90]`, `ratio = 1.0005`, `p = 0.9770`**.
- `PTS NO x PTS NO` (`n=25,958`): `P_emp = 74.30%` vs `P_indep = 74.55%` -> **lift `-0.24pp [-1.62, +1.09]`, `ratio = 0.9968`, `p = 0.6833`**.
- `REB NO x REB NO` (`n=26,000`): `P_emp = 84.52%` vs `P_indep = 84.54%` -> **lift `-0.03pp [-1.02, +1.11]`, `ratio = 0.9997`, `p = 0.9790`**.

## Multiplicity & Decision
- `N_cells = 12` (`0/12` positive & significant; `4/12` BH `q < 0.05` and `2/12` Holm `p < 0.05`, all significantly negative).
- **HARD KILL — NO PROSPECTIVE LEDGER FROZEN.** Do not chase structural 2-leg SGP correlation lift on STD `>= 0.80` Kalshi NBA/NFL props; upper-tail correlation lift is `< 0.4pp` and is overwhelmed by `~1.5–2.5%` leg vig + ceil fees even before any RFQ haircut.
