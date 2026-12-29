# Handoff — AP-2026-12-26-0021

Updated 2026-12-26 09:21 PST (PT). **Offline research input only. Do not promote the CoS-095B impact model; zero live wiring.**

AP-2026-12-26-0021 asks whether garbage-time-filtered role and lineup changes, physicality mismatches, and sharp-book alternate-line movement identify 35–70¢ Kalshi opportunities in secondary-beneficiary props and favored-team alternate-spread cushions.

## Available inputs

| Artifact | Join key | Use |
|---|---|---|
| nba_impact_priors.parquet | gid, pid, ET slate_date | 26 imp_nba_* player features, 2023-10-24 to 2026-12-26 |
| nba_team_impact_priors.parquet | gid, team, ET slate_date | Team and opponent impact, non-garbage Four Factors, vacated impact |
| nba_impact_priors_2026-12-26.parquet | same player key | 268 pre-tip players in 8 games |
| oos_predictions.parquet | gid, slate_date, cohort | Saved walk-forward predictions |
| ../cos100_paid_feeds/ | canonical IDs through dated crosswalks | Paid-feed validation, normalization, and as-of joins |

For secondary beneficiaries, start with imp_nba_vacated_impact_prevg, imp_nba_min_ewm, imp_nba_bpm_trend, imp_nba_player_share_of_team_impact, and imp_nba_ng_pts36_prior. Add imp_nba_phys_size_vs_opp_fc, imp_nba_phys_rim_x_soft_rim, imp_nba_phys_oreb_x_opp_weak_dreb, imp_nba_phys_contact_x_soft_interior, and opponent non-garbage rim/three-point features. For favored cushions, orient team differences toward the favorite. Use only imp_nba_* columns as model features; identifiers and outcomes are not features.

## Required exclusion

Hard-exclude NBA YES player props when the pregame projected minutes are **≤18**. MR-80 found that such YES props priced ≥75¢ hit 75.68% against an 84.26% average ask (−8.58 percentage points). This evaluation applies the exclusion across all YES price bands, uses recorded pregame proj_minutes, falls back to prior imp_nba_min_ewm, and rejects YES rows if neither estimate exists. Never substitute realized target-game minutes. Report before and after results.

## Current evidence after MR-80 exclusion

| Cohort | N | Δ Brier vs B1 [95% CI] | Δ log loss [95% CI] | Selected contracts | After-fee ROI [95% CI] | Net P&L, one contract each |
|---| ---| ---| ---| ---| ---| ---| 
| props/historical/35_70/after_mr80 | 92,026 | -0.00008 [-0.00028, +0.00010] | -0.00016 [-0.00056, +0.00021] | — | — | — |
| props/fbq015/35_70/after_mr80 | 92,028 | -0.00008 [-0.00028, +0.00010] | -0.00017 [-0.00056, +0.00020] | 99 | -12.08% [-33.88%, +6.40%] | -$6.87 |
| props/f3_kalshi/35_70/after_mr80 | 8,540 | -0.00003 [-0.00042, +0.00036] | -0.00008 [-0.00090, +0.00075] | 662 | -3.64% [-8.86%, +1.70%] | -$15.92 |
| props/f3_kalshi/ge80/after_mr80 | 6,498 | -0.00007 [-0.00017, +0.00004] | -0.00046 [-0.00093, +0.00002] | 2,436 | -2.18% [-3.61%, -0.68%] | -$47.00 |
| props/real_combos/35_70/after_mr80 | 224 | +0.00048 [-0.00138, +0.00239] | +0.00108 [-0.00299, +0.00533] | 53 | +6.80% [-8.14%, +21.20%] | $2.42 |
| games/cushion/pooled | 14,595 | -0.00030 [-0.00078, +0.00017] | -0.00083 [-0.00254, +0.00083] | — | — | — |
| games/f3_kalshi_fav_cushion | 1,123 | +0.00060 [-0.00279, +0.00404] | +0.00120 [-0.00558, +0.00810] | 1 | -100.00% [-100.00%, -100.00%] | -$0.55 |
| games/f3_kalshi_fav_cushion/35_70 | 217 | -0.00247 [-0.00842, +0.00465] | -0.00493 [-0.01683, +0.00934] | 1 | -100.00% [-100.00%, -100.00%] | -$0.55 |

Full results, calibration, and BH/Holm corrections are in [REPORT.md](REPORT.md) and results.json. No result group passed the predictive gate.

## Remaining work for the full hypothesis

1. Wait for Data Guardian to publish manifests under /workspace/master-betting/data/_guardian_paid_feeds/<source>/YYYY-MM-DD/, then validate and normalize. Sources are kenpom, cleaning_the_glass, evolving_hockey, pff, and bball_index.
2. Populate dated, unique team/player crosswalks. Use paid snapshots only when as_of_date < target_date and capture precedes the decision and game start. December 26 captures first qualify for December 27 targets.
3. Add timestamped pregame injury information and Odds API sharp alternate-line movement. The current vacated-impact feature only reflects the previous game.
4. Train monotone-constrained boosted models and fit isotonic or Venn-Abers calibration on separate chronological data. Test 2–3 leg same-game combinations with a Student-t or Clayton copula under CoS-052.
5. Retain CoS-064 guardrails: recorded asks only, exact ceiling taker fee, ET slate_date, no maker or fill-rate claims, and the full multi-date F3 panel rather than only the selected combo log. Keep the existing logistic results as the comparison baseline.
