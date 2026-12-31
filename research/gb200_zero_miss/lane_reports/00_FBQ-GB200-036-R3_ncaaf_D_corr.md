# GB200-036-R3 refill 3 — NCAAF D_correlation (same-game / same-player correlation)

**Lane:** D_correlation (NCAAF only) · **Refill pass:** 3 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Prior state:** R1 (`00_FBQ-GB200-036-R1.md`) tested 70 rows; R1 refill1b added 16; R2 (`00_FBQ-GB200-036-R2_ncaaf_D_corr.md`) added 19 primary + 13 leg-level + 7 red-team rows. This pass adds **25 NEW primary variants** (24 evaluable in the BH/Bonferroni family, m=24; 1 small cell n=54), **29 leg-level rows** (26 groups + 3 contrasts), and **5 red-team checks** = **59 recorded rows**, with **0 name overlap** with the 93 prior evaluable new rows. Combined BH with prior rows uses m=117.
- **Universe (same loading rules as R1/R2):** 10,816 raw NCAAF rows → 9 dual-side tickers dropped → **10,798 legs**, **56,039 same-game pairs**, **13,483 SSS same-team same-side triples**, **13,165 SSSS same-team same-side quadruples**, 29,394 / 8,943 cross-game same-side controls, **5,028 / 8,595 new cross-game opposite-side controls**, **1,303 games**, **58 dates**, 2026-08-27 → 2026-11-28. Base leg hit **87.47%**, mean ask **90.06%**, mean mid **87.50%**.
- **Discovery pass (BH q≤0.10 + Bonferroni 0.05/24 + fold sign):** 21/24 delta passes, 12/24 ask-gap passes; **11 rows pass both**, 10 pass delta only, 1 is not evaluable (n=54), 2 controls behave. Verdicts (primary): **11 INCONCLUSIVE** (discovery-supported, no NCAAF holdout), **10 NOT CONFIRMED** (correlation only / ask-gap fails or Bonferroni fails), **2 CONTROLS OK**, **1 small n**, **0 CONFIRMED**. Max combined-BH q among delta passes = 0.0022.
- **Headline — depth amplifies the independence error.** Same-game same-team same-side spread ladders: `SS_st_ss_both60_narrow` (both legs 60m, both width ≤1c) joint **92.29%** vs independence **88.07%** (+4.22pp) and ask product **81.01%** (**+11.27pp**, n=2,748, 254 games, 3/3 folds, BH q_delta 5.1e-05, q_ask 8.0e-08, Bonferroni pass) — the top R3 frozen rule. `SS_st_ss_adjacent_lines` joint **88.54%** vs independence **79.93%** (+8.61pp) and ask product **81.12%** (+7.43pp, n=1,964, 3/3). `SS_st_ss_both_line_4_7` joint **90.51%** vs ask **80.51%** (+10.00pp, n=927, 3/3). `TT_same_side_total_ge55` joint **86.27%** vs ask **81.18%** (+5.09pp, n=1,886, 3/3). **Combo pricing treats correlated legs as independent — yes.**
- **Mechanism (new red-team on 3- and 4-leg ladders):** the ladders are perfectly nested events. Nesting violations = **0.000** at both triple and quad depth; P(all easier legs hit | hardest hits) = **100.0%**; realized joint equals the **hardest-leg** hit rate exactly (triple 87.295% vs 87.295%; quad 87.163% vs 87.163%). The joint matches the hardest-leg mid (+0.74pp, p=0.66 triple; +1.16pp, p=0.60 quad) and hardest-leg ask (−0.09pp, p=0.96; +0.46pp, p=0.84), while the naive ask product sits **−13.33pp / −20.00pp** below realized joint. Fair combo value ≈ hardest-leg probability, not the product.
- **Controls behave:** new cross-game opposite-side controls are null on dependence: `XGAME_SS_opp_side` Δ **−0.12pp** (p=0.73), `XGAME_TT_opp_side` Δ **−0.25pp** (p=0.31). Their ask products sit −2.90pp / −7.26pp below realized joint (normal vig baseline), so same-game ladder gaps are ~10–13pp above the correct independence baseline. Correlation, not a pricing artifact.
- **Red-team jackknife (new cluster):** leave-one-team-out minima stay strongly positive for all three ladder depths: `SS_same_team_same_side` Δ +7.24pp (min +7.03pp, frac positive 1.00, 264 teams); `TRI_SSS` +13.56pp (min +12.97pp, 235 teams); `QUAD_SSSS` +18.76pp (min +17.67pp, 157 teams). Not driven by one team (nor by one game/date per R2).
- **Leg-level 80–95% band (Blaine priority):** no positive ask edge anywhere. Worst cells are high-ask hardest ladder legs: **spread hardest ask 90–95c: 81.63% hit vs 91.58% ask (−9.94pp, p=0.0004, n=196)**; **total hardest ask 85–90c: 82.28% vs 86.87% (−4.59pp, p=1.3e-06, n=1,360)**; **total easiest ask 90–95c: 90.15% vs 93.01% (−2.86pp, p=0.0002, n=1,391)**. Best-behaved cells are ladder middles: spread middle ask 85–90c **+0.31pp** vs ask (p=0.83, n=906) and spread middle ask 90–95c −1.43pp (p=0.27, n=1,477). Spread easiest ask 90–95c is 91.86% hit vs 93.27% ask (−1.41pp, p=0.06, n=1,388). Contrast: spread hardest − easiest within 90–95c = **−8.53pp** edge vs ask (p=0.0012). Baseline is −2.59pp vs ask.
- **Holdout:** official Kalshi NCAAF **0 rows** on/after 2026-12-28 (max date 2026-11-28); `real_distinct_legs` cfb **0 holdout rows** (68 rows, max placed 2026-12-26, 0 player-prop rows). Supplemental export: 24 NCAAF holdout legs (13 settled, all in one game HOU-ORE on 2026-12-29; 11 unfinalized on 2026-12-30), settled = **1 game, 8 tickets, 9 unique markets** (13 ticket-leg rows). Prior frozen all-same-game-2-leg rule: **5/5 = 100% vs 80.78% fill product (+19.22pp)** — pseudo-replicated (effective n = 1 game). R3 frozen top rule `SS_st_ss_both60_narrow` and the SS/TT ladder rules have **holdout n=0** (0 settled spread legs; settled tickets are TeamTotal+Total, no two same-type pure total pairs). **CONFIRMED = 0.**
- **Same-player:** still structurally absent in NCAAF (0 player-prop rows: `player` non-null = 0; leg_type only `game_team`/`game_total`; stat_family only ML/Spread/Total; `real_distinct_legs` cfb player-prop rows = 0; `fs_parlay_legs` has no NCAAF). Empty cell, not a null.
- **Compute:** single local pass, 17.2s, peak RSS **283 MB** (<512 MB ceiling), no heavy offload needed; no DB opened; export holdout dates converted UTC→America/New_York ET (no UTC `[:10]` slicing). No synthetic-ask rows; no taker/maker ROI or EDGE claims; all gaps are probability points vs real ask/mid.

## Candidate table — new primary variants

Gap = joint hit − mean independence product, and Δ vs ask = joint hit − mean product of real leg asks (probability points; not ROI). "Price" column = mean ask product. Holdout n=0 for all rows (official NCAAF holdout empty). Fold stability = same-sign evaluable folds (n≥30 each): F1 ≤2026-10-17, F2 2026-10-20..11-07, F3 ≥2026-11-10. Discovery pass requires BH q≤0.10, Bonferroni α=0.05/24 and fold sign.

| Sport | Rule | Discovery n | Joint hit | Indep | Δ vs indep | Price (ask prod) | Δ vs ask | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | `SS_st_ss_ladder2` (2-line team-side ladder) | 615 | 84.39% | 74.69% | +9.70pp | 80.40% | +3.99pp | 3/3 | 0 / — / — | NOT CONFIRMED (BH/Bonf delta pass; ask-gap multiplicity fails) |
| NCAAF | `SS_st_ss_ladder3plus` (≥3-line ladder) | 9,513 | 87.60% | 80.53% | +7.07pp | 81.59% | +6.00pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_both_line_le3` | 139 | 87.05% | 77.03% | +10.02pp | 78.72% | +8.33pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap multiplicity fails) |
| NCAAF | `SS_st_ss_both_line_4_7` | 927 | 90.51% | 83.88% | +6.63pp | 80.51% | +10.00pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_any_line_ge8` | 8,226 | 86.77% | 79.42% | +7.36pp | 81.76% | +5.02pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_adjacent_lines` (line gap 1) | 1,964 | 88.54% | 79.93% | +8.61pp | 81.12% | +7.43pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_line_gap_ge2` | 8,164 | 87.13% | 80.22% | +6.90pp | 81.62% | +5.51pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_both_yes` | 602 | 87.54% | 79.12% | +8.42pp | 80.37% | +7.17pp | 3/3 | 0 / — / — | NOT CONFIRMED (BH-only delta pass; Bonferroni fails) |
| NCAAF | `SS_st_ss_both_no` | 9,526 | 87.39% | 80.23% | +7.16pp | 81.59% | +5.80pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_same_quote` | 9,945 | 87.43% | 80.15% | +7.29pp | 81.48% | +5.95pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_both60_narrow` (both 60m & width≤1c) | 2,748 | 92.29% | 88.07% | +4.22pp | 81.01% | **+11.27pp** | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `SS_st_ss_weekday_sat` | 8,454 | 87.60% | 80.37% | +7.24pp | 81.58% | +6.02pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `SS_st_ss_weekday_non_sat` | 1,674 | 86.38% | 79.15% | +7.23pp | 81.21% | +5.17pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `SS_st_ss_any_ask_ge93` | 5,330 | 88.48% | 82.97% | +5.51pp | 84.14% | +4.34pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `SS_st_ss_both_bid_ge85` | 7,257 | 88.40% | 81.07% | +7.33pp | 82.50% | +5.90pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `TT_same_side_total_le44` | 1,144 | 83.13% | 74.41% | +8.72pp | 82.05% | +1.08pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `TT_same_side_total_45_54` | 54 | 87.04% | 77.37% | +9.67pp | 80.06% | +6.98pp | 0/0 | 0 / — / — | NOT CONFIRMED (n too small) |
| NCAAF | `TT_same_side_total_ge55` | 1,886 | 86.27% | 79.22% | +7.04pp | 81.18% | +5.09pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `TT_same_side_same_quote` | 3,054 | 85.20% | 77.58% | +7.62pp | 81.33% | +3.87pp | 3/3 | 0 / — / — | **INCONCLUSIVE** (discovery pass; no holdout) |
| NCAAF | `TT_same_side_both30_narrow` (both 30m & width≤1c) | 487 | 89.73% | 82.92% | +6.81pp | 81.41% | +8.32pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `TT_same_side_weekday_sat` | 2,838 | 85.10% | 77.47% | +7.62pp | 81.57% | +3.52pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `TT_same_side_weekday_non_sat` | 426 | 84.51% | 76.65% | +7.86pp | 81.17% | +3.34pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `TT_same_side_any_ask_ge93` | 1,788 | 86.35% | 80.28% | +6.08pp | 83.95% | +2.40pp | 3/3 | 0 / — / — | NOT CONFIRMED (correlation only; ask-gap fails) |
| NCAAF | `XGAME_SS_opp_side` (control) | 5,028 | 77.49% | 77.61% | −0.12pp | 80.38% | −2.90pp | 1/3 | 0 / — / — | **CONTROL OK** (null as expected) |
| NCAAF | `XGAME_TT_opp_side` (control) | 8,595 | 73.87% | 74.12% | −0.25pp | 81.13% | −7.26pp | 3/3 | 0 / — / — | **CONTROL OK** (null as expected) |

## Controls and mechanism red-team

| Check | n | Joint hit | Hardest hit | Hardest ask | Hardest mid | Ask product | Joint − hard hit | Joint − hard ask | Joint − hard mid | p (ask / mid) | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `RT_BENCH_3s_same_team_same_side` | 13,483 | 87.30% | 87.30% | 87.38% | 86.56% | 73.97% | 0.00pp | −0.09pp | +0.74pp | 0.96 / 0.66 | Nesting violations 0.000; P(all easier hit \| hard hits) = 100.0% |
| `RT_BENCH_4s_same_team_same_side` | 13,165 | 87.16% | 87.16% | 86.71% | 86.01% | 67.16% | 0.00pp | +0.46pp | +1.16pp | 0.84 / 0.60 | Nesting violations 0.000; P(all easier hit \| hard hits) = 100.0% |

**Leave-one-team-out jackknife (new cluster; prior R2 did LOGO/LODO):**

| Candidate | n | Δ vs indep | Teams | Min LOTO Δ | Median LOTO Δ | Max LOTO Δ | Frac positive | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `SS_same_team_same_side` | 10,128 | +7.24pp | 264 | +7.03pp | +7.24pp | +7.34pp | 1.00 | Robust; no holdout |
| `TRI_SSS_same_team_same_side` | 13,483 | +13.56pp | 235 | +12.97pp | +13.56pp | +13.80pp | 1.00 | Robust; no holdout |
| `QUAD_SSSS_same_team_same_side` | 13,165 | +18.76pp | 157 | +17.67pp | +18.78pp | +19.22pp | 1.00 | Robust; no holdout |

Mechanism read: these are monotone nested events, so realized joint ≡ hardest-leg outcome (0 nesting violations at 3- and 4-leg depth; the R2 pair-level residual 0.02% is gone at depth). The joint tracks the hardest-leg mid/ask, while the ask product prices the same event multiple times and understates joint by 5–20pp depending on depth. Cross-game opposite-side controls are null on dependence and show only the normal vig baseline on the ask product.

## Leg-level 80–95% band (Blaine priority)

| Group | n | Hit | Ask | Mid | Hit−ask | Hit−mid | Wilson lo | p(hit−ask ≠0) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `LEG_spread_hardest_ask85_90` | 1,318 | 84.60% | 86.34% | 84.10% | −1.74pp | +0.50pp | 82.55% | 0.065 |
| `LEG_spread_hardest_ask90_95` | 196 | 81.63% | 91.58% | 84.20% | **−9.94pp** | −2.57pp | 75.62% | 0.0004 |
| `LEG_spread_easiest_ask85_90` | 155 | 83.87% | 88.25% | 87.07% | −4.37pp | −3.20pp | 77.27% | 0.14 |
| `LEG_spread_easiest_ask90_95` | 1,388 | 91.86% | 93.27% | 90.80% | −1.41pp | +1.06pp | 90.30% | 0.061 |
| `LEG_spread_middle_ask85_90` | 906 | 88.19% | 87.88% | 87.08% | +0.31pp | +1.11pp | 85.93% | 0.83 |
| `LEG_spread_middle_ask90_95` | 1,477 | 90.45% | 91.88% | 90.46% | −1.43pp | −0.01pp | 88.85% | 0.27 |
| `LEG_total_hardest_ask85_90` | 1,360 | 82.28% | 86.87% | 84.05% | **−4.59pp** | −1.77pp | 80.16% | 1.3e-06 |
| `LEG_total_hardest_ask90_95` | 160 | 83.75% | 91.72% | 82.14% | −7.98pp | +1.61pp | 77.25% | 0.019 |
| `LEG_total_easiest_ask85_90` | 128 | 81.25% | 88.16% | 85.14% | −6.91pp | −3.89pp | 73.62% | 0.044 |
| `LEG_total_easiest_ask90_95` | 1,391 | 90.15% | 93.01% | 90.24% | −2.86pp | −0.09pp | 88.47% | 0.0002 |
| `LEG_spread_ladder_size_2` | 1,230 | 86.42% | 89.67% | 85.94% | −3.25pp | +0.48pp | 84.39% | 0.012 |
| `LEG_spread_ladder_size_3plus` | 4,216 | 89.16% | 90.23% | 88.75% | −1.07pp | +0.41pp | 88.19% | 0.27 |
| `LEG_spread_line_le3` | 495 | 85.45% | 89.06% | 86.90% | −3.60pp | −1.45pp | 82.08% | 0.16 |
| `LEG_spread_line_4_7` | 972 | 89.09% | 89.50% | 87.84% | −0.41pp | +1.26pp | 86.98% | 0.79 |
| `LEG_spread_line_ge8` | 4,561 | 88.25% | 90.28% | 87.98% | −2.03pp | +0.27pp | 87.28% | 0.014 |
| `LEG_quote_60` | 6,794 | 87.74% | 90.04% | 86.97% | −2.31pp | +0.77pp | 86.94% | 0.0013 |
| `LEG_quote_30` | 3,127 | 86.63% | 89.94% | 88.67% | −3.31pp | −2.03pp | 85.39% | 0.0071 |
| `LEG_weekday_sat` | 9,392 | 87.57% | 90.11% | 87.28% | −2.53pp | +0.29pp | 86.89% | 0.0002 |
| `LEG_weekday_non_sat` | 1,406 | 86.77% | 89.76% | 89.00% | −2.98pp | −2.23pp | 84.90% | 0.036 |
| `LEG_ask_bin_85_87` | 2,770 | 84.26% | 86.06% | 84.08% | −1.80pp | +0.18pp | 82.86% | 0.027 |
| `LEG_ask_bin_88_90` | 3,016 | 85.18% | 88.93% | 86.67% | −3.75pp | −1.49pp | 83.87% | 4.8e-07 |
| `LEG_ask_bin_91_92` | 2,086 | 88.93% | 91.53% | 89.21% | −2.60pp | −0.28pp | 87.51% | 0.0013 |
| `LEG_ask_bin_93_95` | 2,926 | 91.83% | 93.97% | 90.39% | −2.14pp | +1.44pp | 90.78% | 0.0007 |
| `LEG_market_ML` | 433 | 88.91% | 89.96% | 89.42% | −1.05pp | −0.51pp | 85.61% | 0.60 |
| `LEG_market_Spread` | 6,028 | 88.16% | 90.05% | 87.87% | −1.90pp | +0.29pp | 87.32% | 0.010 |
| `LEG_market_Total` | 4,337 | 86.37% | 90.08% | 86.81% | −3.71pp | −0.43pp | 85.32% | 2.6e-08 |

Contrasts (cluster-robust on hit−ask): spread hardest − easiest within 90–95c = **−8.53pp** (p=0.0012); spread hardest 90–95 − 85–90 = **−8.20pp** (p=0.0046); total hardest − easiest within 90–95c = **−5.11pp** (p=0.082). **Actionable read for Blaine:** among 80–95% NCAAF legs, the worst per-leg accuracy relative to price is the **hardest (lowest-mid) leg of a spread ladder priced 90–95c** and the **ends of total ladders** — avoid those. Ladder **middles** (spread ask 85–90c, +0.31pp vs ask) and ML legs (−1.05pp, p=0.60) are closest to fair. No cell has a statistically positive ask or mid edge; do not convert this into an EDGE claim.

## Holdout score (frozen rules, scored once, reported separately)

| Source | Scope | n | Joint | Price product | Gap | Note |
|---|---|---:|---:|---:|---:|---|
| `kalshi_legs_85_95` NCAAF | rows ≥2026-12-28 | 0 | — | — | — | max date 2026-11-28 |
| `real_distinct_legs` cfb | `is_holdout=1` | 0 | — | — | — | 68 rows, max placed 2026-12-26; 0 player-prop rows |
| `real_ticket_legs_export` NCAAF | settled same-game 2-leg groups ≥2026-12-28 ET | 5 groups | 100.00% | 80.78% | +19.22pp | **1 game (HOU-ORE), 8 tickets, 9 unique markets; pseudo-replicated** |
| `real_ticket_legs_export` NCAAF | R3 frozen top rule `SS_st_ss_both60_narrow` / SS same-team same-side pairs | 0 | — | — | — | 0 settled spread legs in holdout (settled tickets TeamTotal+Total) |
| `real_ticket_legs_export` NCAAF | R3 `TT_same_side` pure total pairs | 0 | — | — | — | 8 settled total legs, but no two same-side pure total legs in one ticket |
| `real_ticket_legs_export` NCAAF | holdout unfinalized legs | 11 legs | — | — | — | not settled; excluded from scoring |

**Nothing is CONFIRMED.** Every discovery-supported row is INCONCLUSIVE because NCAAF has zero official holdout rows. The export's 5/5 (+19.22pp) is one game with shared legs across tickets; it cannot confirm any rule and its direction is not evidence for the R3 candidates.

## Variant count

- **This pass:** **25 new primary variants** (24 evaluable, m=24; 1 small cell n=54), **29 leg-level rows** (26 groups + 3 contrasts), **5 red-team checks** (2 hardest-leg/nesting benchmarks + 3 leave-one-team-out jackknifes) = **59 recorded rows**. BH q≤0.10 + Bonferroni 0.05/24: 22 BH delta passes, 19 BH ask passes, 21 delta passes, 12 ask passes, 11 rows pass both. Combined BH with 93 prior evaluable new rows: m=117; max combined q among delta passes = 0.0022.
- **Cumulative for lane 036 across R1–R3:** 70 (R1) + 16 (R1b) + 19 (R2) + 25 (R3) = **130 primary variant rows** (122 new variants + 8 prior-category rechecks), plus R2's 13 leg-level + 7 red-team rows and R3's 29 leg-level + 5 red-team rows. **0 CONFIRMED**, 11 INCONCLUSIVE (R3 discovery-supported, no holdout), 10 NOT CONFIRMED (R3), 2 controls OK, 1 small n.

## Artifacts

- Script: `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/gb200_036_r3_refill3.py`
- Ledger: `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/ledger_new_R3_NCAAF.csv`
- Leg-level: `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/leglevel_R3_NCAAF.csv`
- Red-team: `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/redteam_R3_NCAAF.csv`
- Holdout score: `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/holdout_score_R3.csv`
- Summary: `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/summary_R3_NCAAF.json`
- Multiple-testing ledger (local): `research/freebuff_runs/00_FBQ-GB200-036-R3_ncaaf_D_corr_work/multiple_testing_ledger_R3.jsonl`
- Logs: `run.log`, `run.err`
- No raw prediction CSV/parquet dumps were created; no shared inputs were modified; all prior reports left unchanged.
