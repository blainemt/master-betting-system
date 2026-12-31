# GB200-039-R3 (right-side pass) — NCAAF G_minutes_rest: signed threshold cushion, normal-approx leg model, OOS ranking model, and right-side calibration

**Lane:** GB200-039 (`G_minutes_rest`, **NCAAF only**, never pooled) · **Refill pass 3, distinct right-side/geometry pass** · **Date:** 2026-12-30 · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

New versioned report: `00_FBQ-GB200-039-R3-rightside_ncaaf_G_minutes_rest.md`. Prior reports (`00_FBQ-GB200-039-R2_ncaaf_G_minutes_rest.md`, `00_FBQ-GB200-039-R2_refill3_ncaaf_G_minutes_rest.md`, concurrent `00_FBQ-GB200-039-R3_ncaaf_G_minu.md`) and all prior 033–038 NCAAF reports/ledgers were read only and not modified. Work dir: `research/freebuff_runs/00_FBQ-GB200-039-R3right_ncaaf_G_minu_work/`.

## Summary

- **Data / universe:** NCAAF Kalshi 85–95c pregame extract `kalshi_legs_85_95.csv.gz` — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**. Baseline hit **87.41%** vs mean real ask **90.06%** (**−2.65pp**), vs mid **87.44%** (**−0.03pp**). Official NCAAF holdout rows ≥ 2026-12-28: **0**.
- **Minutes / role remains unmeasurable for NCAAF:** **0 player-prop rows** (Spread 6,030 / Total 4,353 / ML 433, all game-level markets); `fs_parlay_legs` and `live_states_preholdout` have **0 NCAAF rows**; `real_distinct_legs` cfb has 68 game-level rows. **B2B (rest ≤1d) and three-in-four are structurally absent: 0 legs; minimum team rest seen is 5 days.** Team rest: 5d 88, 6d 399, 7d 4,590, 8–9d 391, 10–12d 187, 13d 37, ≥14d 690. This lane is team rest/schedule, prior form/blowout, and the geometry between the exact Kalshi leg threshold and the real pregame line.
- **Exact leg semantics decoded against schedule scores (new):** Spread `TEAMn` side=yes iff team wins by **≥ n** (99.45% agreement on mapped games); Total `n` side=yes iff total points **≥ n** (99.75%); ML `TEAM` side=yes iff team wins outright (99.55%). This makes the signed threshold-vs-market cushion well-defined.
- **New pregame features this pass:** `safety_pts` = signed cushion, in points, between the exact leg threshold and PIT pregame spread/total (positive = market expects the leg to hit by that many points), defined for Spread/ML/Total × side; `safety_rel`; residual sigmas from completed games (margin **15.29**, total **15.32**) → normal-approx `model_p_leg = Φ(safety/sigma)` and `model_edge = model_p_leg − ask`; `exp_team_margin`; `ask_pct_game`, `ask_minus_game_mean`, `ask_is_game_min/max`; total-line proximity to PIT total; rest/form interactions. PIT pregame spread/total covers **6,622 legs / 670 games (61.2%)**.
- **Key structural fact about the 85–95c band:** among PIT-matched legs, the signed cushion is almost always large positive (q05 14.5, median 18.5, q95 23.5 points; min >0), because high-ask legs are selected by the market to have big cushion. So `safety_pts` barely separates inside this universe: `safety_ge1` (≈PIT-matched) hit 88.75% vs ask 89.76% (**−1.01pp**); `safety_ge14` 88.89% vs 89.88% (−0.99pp); `safety_ge21` 93.22% vs 93.28% (−0.06pp). Larger cushion is already priced.
- **New variants tested:** **518 defined → 297 unique new → 197 evaluable** (n≥100, dates≥10; 83 internal duplicate masks + 138 masks identical to prior 039-R2 / 039-R2-refill3 mask hashes removed). Evaluable by family: `safety_x` 109, `model_p` 37, `rest_x` 24, `safety` 14, `micro` 8, `model_rank` 5.
- **Multiplicity (conservative p = max game-cluster, date-cluster, binomial):** BH q=0.10 **0 pass** (min q=0.186), Bonferroni α=0.05/197 **0 pass**, Bonferroni combined with **13,442 prior + 244 concurrent 039-R3 unique new = 13,686 prior NCAAF variants 0 pass**, fold-ok 71, **full discovery pass = 0** (0 KEEP, 0 AVOID). Every one of the 197 evaluable new variants is **NOT CONFIRMED**; **CONFIRMED = 0**.
- **Top new KEEP leads (all NOT CONFIRMED — fail conservative BH/Bonferroni; no holdout; these red-team the concurrent R2-refill3 rest_10_12 finding):** `team_rest_10_12|dog` (team off a 10–12 day layoff, underdog team leg) n=134 hit **100.00%** vs ask **90.01%** (**+9.99pp**, mid +10.62pp), 3/3 folds (+10.24/+9.92/+9.73pp), 15 dates / 22 games, p_cons 0.0019, q_BH 0.186; `team_rest_10_12|side_no` n=178 hit 99.44% vs 89.54% (+9.90pp), 3/3 folds; `team_rest_10_12|Spread` n=180 hit 97.78% vs 89.51% (+8.27pp); `team_rest_10_12|quote60` n=158 hit 97.47% vs 89.36% (+8.11pp); `safety_ge3|rest_10_12` n=179 hit 97.77% vs 89.41% (+8.35pp); `model_p_ge0.94` n=257 hit **96.89%** vs **94.24%** (+2.65pp, mid +3.27pp, 3/3 folds, p 0.068); `MODEL_oos_top10pct|side_no` n=619 hit 94.35% vs 91.61% (+2.74pp, 2/2 folds, p 0.11); `MODEL_oos_top10pct` n=672 hit 93.15% vs 91.51% (+1.65pp, folds F2 +2.63 / F3 −0.09 — unstable).
- **OOS logistic ranking model (pregame features only; fit F1→predict F2, fit F1+F2→predict F3; 6,720 OOS rows):** the model ranks legs (F3 decile 1→10 hit rises 82.58% → 91.94% vs ask 86.73% → 92.07%), but the **top does not beat the ask** (F3 top decile −0.13pp) and the **bottom reliably underperforms** (F3 bottom decile −4.14pp; pooled bottom quartile n=1,680 hit 82.08% vs 87.83% ask, −5.74pp, F2 −6.14 / F3 −5.16pp, p 0.018; pooled bottom decile n=672 hit 81.25% vs 87.08%, −5.83pp). All model-rank rules fail BH/Bonferroni; NOT CONFIRMED.
- **Top new AVOID leads (all NOT CONFIRMED):** `short_after_loss|dog` n=145 hit **73.79%** vs **90.44%** (**−16.65pp**, mid −16.08pp), 3/3 folds, 20 dates/27 games, p 0.075; `model_edge_le-0.02|rest_short_le6` n=210 hit 77.14% vs 89.85% (−12.71pp, 3/3 folds, p 0.030); `model_edge_le-0.02|dense_3in14` n=208 hit 79.33% vs 90.06% (−10.74pp, 3/3, p 0.067); `team_rest_ge14|prev_close7` n=227 hit 80.18% vs 89.82% (−9.65pp, 3/3, p 0.058); `both_rested_ge10|Total` n=194 hit 82.47% vs 90.15% (−7.68pp, mid −5.28pp, 3/3); `safety_ge3|dense_3in14` n=402 hit 82.59% vs 89.86% (−7.27pp, 3/3); `dense_3in14|dog` n=282 hit 81.21% vs 90.23% (−9.02pp); `rest_diff_ge7|side_no` n=395 hit 84.81% vs 90.07% (−5.26pp).
- **Ask-cost artifacts (not probability misses):** `pit_unmatched` (no PIT line) n=4,194 hit 85.29% vs ask 90.54% (**−5.25pp** ask) but **+0.49pp vs mid** (wide quotes); `ask_pct_game_le0.50` n=5,045 −2.68pp ask / −0.16pp mid; `ask_pct_game_ge0.75` n=3,547 −2.65pp ask / +0.16pp mid; all 8 `micro` cells are ask-cost/width effects, not real probability misses.
- **Right-side calibration:** overall Spread 88.14% vs 90.05% ask (−1.91pp; mid +0.29pp), Total 86.24% vs 90.09% (−3.85pp; mid −0.43pp), ML 88.91% vs 89.96% (−1.05pp). The consistent weak side is **Total side=yes** (all four ask bands negative; 88–91c band 81.96% vs 89.03% = −7.07pp, mid −4.49pp; 85–88c −4.41pp, mid −2.12pp). Spread side=yes 88–91c 82.61% vs 88.97% (−6.36pp, mid −3.60pp). Spread side=no is flattest vs mid (−0.47 to +1.30pp).
- **Red-team of earlier candidates under new cut set (all remain INCONCLUSIVE / NOT CONFIRMED; no holdout):** unreported 039-R1 frozen KEEP `rest 8–11d & Spread leg 8–14` reproduces n=150 hit 98.67% vs 89.70% (+8.97pp, p 0.0038), positive **11/11** new cuts (min +2.62pp); 039-R1 frozen AVOID `Total & width>5c & game max rest≤7` reproduces n=1,014 hit 81.07% vs 90.72% (−9.66pp, p 0.015), negative 3/3 cuts; prior 033-R2/R3 KEEPs positive 11/12 and 11/11 cuts; 035-R3 away-60-narrow 13/13; 038-R1 P4+side=yes+total66–70 7/7; 039-R2 KEEPs 7/7–10/10 (spread_gap 12/13); 039-R2-refill3 team_top10|quote60 12/12, rest_10_12 10/10, short_after_loss AVOID 9/10 negative. Fragile: 034-R3 AVOID only 8/11 cuts negative; 038-R2 homeRanked_awayLeg p 0.247 (10/11 cuts).
- **Holdout (scored once, frozen):** official NCAAF extract **0 rows ≥ 2026-12-28** (max 2026-11-28); `real_distinct_legs` cfb **68 rows, 0 holdout** (80–95 band n=52, hit 84.62% vs price 89.67%, −5.06pp, 4 dates). Supplemental export converted UTC→America/New_York ET: **24 NCAAF rows ≥ 2026-12-28 ET** (slate dates 2026-12-29/30; games HOU-ORE, PSU-UK, LOU-AUB), **13 settled all from one game (HOU-ORE, 2026-12-29 ET): 13/13 hit, mean fill 0.8823** (8 Total + 5 TeamTotal; PIT 0/13; rest features 13/13); 11 rows unfinalized. Frozen rule (`team_rest_10_12|dog`, fallback max-edge NEW KEEP because conservative discovery pass = 0) matches **0 holdout rows**; pre-specified rest-only prior rules also match 0. One settled game cannot confirm or reject any rule. **CONFIRMED = 0.** Pre-holdout supplemental bowl rows placed 2026-12-23/26 (settled n=33, 22 game tokens, hit 75.76%, mean fill 0.774, 8/8 with fill≥0.85 hit) are mostly ML yes at fill 0.52–0.87 and outside the 85–95c ask universe; descriptive only.

## Candidate filters

Gap = hit − mean real ask (probability points; not ROI). Mid edge = hit − mean mid (diagnostic). Fold stability = folds with n≥15 having the same sign as discovery (F1 2026-08-27..10-17; F2 2026-10-20..11-07; F3 2026-11-10..11-28). “Verdict” uses the conservative gate: BH q≤0.10 on p_cons (max game-cluster, date-cluster, binomial) + Bonferroni α=0.05/197 + fold_ok; no new variant passes, so all new rows are NOT CONFIRMED. Holdout n=0 for all rows (official extract has no ≥12-28 rows). No synthetic-ask rows; no ROI or EDGE=True claims.

| Sport | Rule (keep / avoid) | Discovery n | Discovery hit | Discovery price (ask) | Gap vs ask | Mid edge | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | **KEEP** `team_rest_10_12 \| dog` (team off 10–12d layoff, underdog leg; frozen fallback) | 134 | 100.00% | 90.01% | **+9.99pp** | +10.62pp | 3/3 (+10.24 / +9.92 / +9.73) | 0 / — / — | NOT CONFIRMED (p 0.0019; BH q 0.186; Bonf fail; 15 dates / 22 games) |
| NCAAF | **KEEP** `team_rest_10_12 \| side_no` | 178 | 99.44% | 89.54% | **+9.90pp** | +10.52pp | 3/3 (+8.79 / +10.48 / +10.03) | 0 / — / — | NOT CONFIRMED (p 0.0015; BH q 0.186) |
| NCAAF | **KEEP** `team_rest_10_12 \| Spread` | 180 | 97.78% | 89.51% | **+8.27pp** | +8.89pp | 3/3 (+8.67 / +7.36 / +10.11) | 0 / — / — | NOT CONFIRMED (p 0.0073) |
| NCAAF | **KEEP** `team_rest_10_12 \| quote60` | 158 | 97.47% | 89.36% | **+8.11pp** | +8.72pp | 3/3 (+8.91 / +6.47 / +10.80) | 0 / — / — | NOT CONFIRMED (p 0.0174) |
| NCAAF | **KEEP** `safety_ge3 \| rest_10_12` | 179 | 97.77% | 89.41% | **+8.35pp** | +8.97pp | 3/3 (+8.91 / +7.22 / +10.27) | 0 / — / — | NOT CONFIRMED (p 0.0149) |
| NCAAF | **KEEP** `model_p_ge0.94` (normal-approx pregame leg ≥94%) | 257 | 96.89% | 94.24% | **+2.65pp** | +3.27pp | 3/3 (+2.69 / +0.84 / +4.52) | 0 / — / — | NOT CONFIRMED (p 0.068; 31 dates) |
| NCAAF | **KEEP** `MODEL_oos_top10pct \| side_no` (OOS logistic top decile) | 619 | 94.35% | 91.61% | **+2.74pp** | +3.56pp | 2/2 (+2.91 / +2.41) | 0 / — / — | NOT CONFIRMED (p 0.11) |
| NCAAF | **KEEP** `MODEL_oos_top10pct` (OOS logistic top decile) | 672 | 93.15% | 91.51% | +1.65pp | +2.51pp | F2 +2.63 / F3 −0.09 | 0 / — / — | NOT CONFIRMED (fails fold stability; p 0.44) |
| NCAAF | **KEEP** `model_edge_ge0.02 \| Total` | 170 | 89.41% | 87.88% | +1.54pp | +2.10pp | F2 −4.94 (fails) | 0 / — / — | NOT CONFIRMED (p 0.60) |
| NCAAF | **AVOID** `MODEL_oos_bottom25pct` (OOS logistic bottom quartile) | 1,680 | 82.08% | 87.83% | **−5.74pp** | −0.89pp | 2/2 (−6.14 / −5.16) | 0 / — / — | NOT CONFIRMED (p 0.018; BH q 0.35) |
| NCAAF | **AVOID** `MODEL_oos_bottom10pct` | 672 | 81.25% | 87.08% | **−5.83pp** | −0.39pp | 2/2 (−6.24 / −4.94) | 0 / — / — | NOT CONFIRMED (p 0.043) |
| NCAAF | **AVOID** `short_after_loss \| dog` (≤6d rest after loss, underdog leg) | 145 | 73.79% | 90.44% | **−16.65pp** | −16.08pp | 3/3 (−16.98 / −24.00 / −12.87) | 0 / — / — | NOT CONFIRMED (p 0.075; 20 dates / 27 games) |
| NCAAF | **AVOID** `model_edge_le-0.02 \| rest_short_le6` | 210 | 77.14% | 89.85% | **−12.71pp** | −12.13pp | 3/3 (−10.07 / −28.43 / −6.15) | 0 / — / — | NOT CONFIRMED (p 0.030) |
| NCAAF | **AVOID** `model_edge_le-0.02 \| dense_3in14` | 208 | 79.33% | 90.06% | **−10.74pp** | −10.15pp | 3/3 (−9.68 / −23.66 / −3.55) | 0 / — / — | NOT CONFIRMED (p 0.067) |
| NCAAF | **AVOID** `team_rest_ge14 \| prev_close7` | 227 | 80.18% | 89.82% | −9.65pp | −7.04pp | 3/3 (−6.73 / −10.02 / −20.11) | 0 / — / — | NOT CONFIRMED (p 0.058) |
| NCAAF | **AVOID** `both_rested_ge10 \| Total` | 194 | 82.47% | 90.15% | −7.68pp | −5.28pp | 3/3 (−8.13 / −7.87 / −5.25) | 0 / — / — | NOT CONFIRMED (p 0.051) |
| NCAAF | **AVOID** `safety_ge3 \| dense_3in14` | 402 | 82.59% | 89.86% | −7.27pp | −6.71pp | 3/3 (−6.58 / −11.05 / −4.77) | 0 / — / — | NOT CONFIRMED (p 0.063) |
| NCAAF | **AVOID** `pit_unmatched` (no PIT pregame line) | 4,194 | 85.29% | 90.54% | −5.25pp | **+0.49pp** | 3/3 (−5.08 / −6.24 / −4.13) | 0 / — / — | NOT CONFIRMED (ask-cost/width artifact; p 0.0064) |
| NCAAF | **AVOID** `ask_pct_game_le0.50` | 5,045 | 84.76% | 87.44% | −2.68pp | −0.16pp | 3/3 | 0 / — / — | NOT CONFIRMED (ask-cost artifact; p 0.0078) |
| NCAAF | Baseline all NCAAF legs | 10,816 | 87.41% | 90.06% | −2.65pp | −0.03pp | — | 0 / — / — | — |

## Signed cushion / model-probability descriptives (not variants)

| Block | Bin | n | hit | ask | Gap vs ask | Gap vs mid |
|---|---|---:|---:|---:|---:|---:|
| safety (Spread) | ≥14 | 3,889 | 88.79% | 89.86% | −1.07pp | −0.44pp |
| safety (Total) | ≥14 | 2,351 | 89.11% | 89.92% | −0.81pp | −0.14pp |
| safety (side=no) | 7–14 | 89 | 82.02% | 85.34% | −3.31pp | −2.57pp |
| safety (side=no) | ≥14 | 4,967 | 88.93% | 89.90% | −0.97pp | −0.32pp |
| safety (side=yes) | ≥14 | 1,471 | 88.78% | 89.84% | −1.06pp | −0.42pp |
| model_p | <0.90 | 4,435 | 87.03% | 88.29% | −1.25pp | −0.59pp |
| model_p | 0.90–0.95 | 2,118 | 92.12% | 92.70% | −0.59pp | +0.05pp |
| model_p | 0.95–0.98 | 69 | 95.65% | 94.48% | +1.17pp | +1.78pp |
| model_edge | ≤−0.03 | 1,465 | 87.44% | 89.56% | −2.12pp | −1.39pp |
| model_edge | 0.03–0.07 | 38 | 97.37% | 87.34% | +10.03pp | +10.57pp (small n; not evaluable) |
| team rest | 10–12d | 187 | 97.86% | 89.39% | **+8.47pp** | +9.09pp |
| team rest | ≥14d | 690 | 85.07% | 90.08% | −5.01pp | −2.77pp |
| right side: Total side=yes | ask 88–91c | 560 | 81.96% | 89.03% | **−7.07pp** | −4.49pp |
| right side: Spread side=yes | ask 88–91c | 161 | 82.61% | 88.97% | −6.36pp | −3.60pp |
| right side: Spread side=no | ask 93–95c | 1,551 | 92.39% | 93.94% | −1.55pp | +1.30pp |

## Red-team of prior NCAAF candidates under the new cut set

New cuts: `safety_ge5`, `safety_le-5`, `model_edge_ge0.03`, `model_edge_le-0.03`, `model_p_ge0.95`, `model_p_le0.90`, `rest_short_le6`, `rest_10_12`, `rest_ge14`, `prev_close7`, `prev_blowout21`, `pit_spread_ge14`, `pit_total_ge60`, `quote60`, `side_no`, `side_yes`. All rules remain **INCONCLUSIVE / NOT CONFIRMED** (same discovery data; official holdout has 0 NCAAF rows). Red-team rows are not counted as new discovery variants.

| Sport | Prior rule | n | hit | ask | Gap vs ask | p_cons | Positive / negative new cuts | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|
| NCAAF | 039-R1 (unreported) KEEP `rest 8–11d & Spread leg 8–14` | 150 | 98.67% | 89.70% | +8.97pp | 0.0038 | 11 / 0 (min +2.62pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R1 (unreported) AVOID `Total & width>5c & game max rest≤7` | 1,014 | 81.07% | 90.72% | −9.66pp | 0.015 | 0 / 3 (min −6.01pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 033-R2/R3 KEEP `Spread+leg≤7+no+60m+width≤1c` | 298 | 97.99% | 89.35% | +8.64pp | 0.0002 | 11 / 1 (min −7.50pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 033-R3 KEEP `above + pos=away` | 196 | 99.49% | 89.74% | +9.74pp | 0.0006 | 11 / 0 (min +7.96pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 033-R3 AVOID `tickers 7–10` | 3,112 | 83.90% | 90.37% | −6.47pp | 0.0057 | 0 / 13 | INCONCLUSIVE (no holdout) |
| NCAAF | 033-R3 AVOID `side=yes & width>5c` | 752 | 78.32% | 91.02% | −12.70pp | 0.0087 | 0 / 5 | INCONCLUSIVE (no holdout) |
| NCAAF | 034-R3 AVOID `ask93–94 & Spread no away l≤14 & weaker` | 237 | 88.61% | 93.49% | −4.88pp | 0.113 | 3 / 8 (min −16.13pp) | NOT CONFIRMED (fragile) |
| NCAAF | 035-R3 KEEP `Spread+60m+width≤1c+away` | 870 | 95.17% | 89.71% | +5.46pp | 0.0028 | 13 / 0 (min +0.82pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 035-R3 AVOID `Spread+30m+width≤1c` | 1,327 | 85.68% | 89.77% | −4.08pp | 0.037 | 2 / 10 | INCONCLUSIVE (no holdout) |
| NCAAF | 038-R1 KEEP `P4+side=yes+game total 66–70` | 127 | 100.00% | 89.94% | +10.06pp | 0.0078 | 7 / 0 | INCONCLUSIVE (no holdout) |
| NCAAF | 038-R2 KEEP `homeRanked_awayLeg` | 318 | 94.34% | 90.93% | +3.41pp | 0.247 | 10 / 1 (min −0.52pp) | NOT CONFIRMED |
| NCAAF | 038 AVOID `tickers 5–10` | 3,467 | 83.93% | 90.37% | −6.44pp | 0.0051 | 1 / 13 | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2 KEEP `dog_big_ge14 \| pos_home` | 113 | 100.00% | 90.93% | +9.07pp | 0.0048 | 7 / 0 (min +8.60pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2 KEEP `implied_total_le17 \| pos_home` | 124 | 100.00% | 91.06% | +8.94pp | 0.0039 | 10 / 0 (min +8.50pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2 KEEP `prev_blowout21 \| total_le45` | 144 | 97.92% | 89.92% | +8.00pp | 0.0014 | 10 / 0 (min +7.59pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2 KEEP `spread_gap_ge10 \| quote60` | 323 | 96.28% | 89.43% | +6.86pp | 0.010 | 12 / 1 (min −2.09pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2-refill3 KEEP `team_top10 \| quote60` | 134 | 99.25% | 89.46% | +9.80pp | 0.0050 | 12 / 0 (min +3.87pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2-refill3 KEEP `rest_team_10_12` | 187 | 97.86% | 89.39% | +8.47pp | 0.0071 | 10 / 0 (min +1.79pp) | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2-refill3 AVOID `short_after_loss` | 232 | 78.45% | 89.97% | −11.53pp | 0.068 | 1 / 9 (min −29.67pp) | INCONCLUSIVE (no holdout) |

## Holdout

- **Official NCAAF extracts:** 0 rows ≥ 2026-12-28 (Kalshi extract max date 2026-11-28). `real_distinct_legs` cfb: 68 rows, 0 holdout / ≥ 12-28; 80–95 band n=52, hit 84.62% vs price 89.67% (−5.06pp, 4 dates).
- **Supplemental export (`research/claude_handoff/real_ticket_legs_export.csv`, UTC→ET placement dates):** 24 NCAAF rows ≥ 2026-12-28 ET (dates 2026-12-29/30; games HOU-ORE, PSU-UK, LOU-AUB). **13 settled rows all from one game (HOU-ORE, 2026-12-29 ET): 13/13 hit, mean fill 0.8823**; 11 rows unfinalized. Settled rows are 8 Total + 5 TeamTotal, PIT line 0/13, rest features 13/13.
- **Frozen rule (selected once from discovery only):** fallback max-edge NEW KEEP = `team_rest_10_12|dog` (no new variant passed the conservative discovery gate). Scored once on holdout: **evaluable holdout n = 0** (rule matches 0 settled holdout rows; pre-specified rest-only prior rules also match 0). One settled game cannot confirm or reject any rule. **CONFIRMED = 0.**
- **Pre-holdout supplemental bowl rows placed 2026-12-23/26** (settled n=33, 22 game tokens, hit 75.76%, mean fill 0.774; 8/8 with fill ≥0.85 hit) are mostly ML yes at fill 0.52–0.87 and outside the official 85–95c ask universe; descriptive only, not used for tuning.

## Variant count and artifacts

- **Prior NCAAF variants read/considered:** **13,442** = 7,366 through 038-R2b + 1,650 (033-R3..037-R3 new) + 1,521 (038-R3 new) + 585 (039-R2) + 1,770 (039-R1 parallel work ledger) + 550 (039-R2-refill3 unique new). Plus the concurrent 039-R3 pass (244 unique new, published 16:30 PT) = **13,686 prior** considered for combined multiplicity.
- **New variants this pass:** **518 defined** = safety thresholds/cuts, normal-approx `model_p`/`model_edge` thresholds and cuts, safety/model × context interactions, ask-rank micro-structure, rest/form interactions, and 5 OOS model-rank masks; **297 unique new** (83 internal duplicates + 138 masks identical to prior 039-R2 / 039-R2-refill3 mask hashes removed); **197 evaluable** = `safety_x` 109 + `model_p` 37 + `rest_x` 24 + `safety` 14 + `micro` 8 + `model_rank` 5 (100 unique non-evaluable, n<100 / dates<10). **0 BH q≤0.10, 0 Bonferroni-new, 0 Bonferroni-combined, 71 fold-ok, 0 discovery pass** (0 KEEP, 0 AVOID). Total considered: **13,686 prior + 297 new unique = 13,983**.
- **Artifacts (all under `research/freebuff_runs/00_FBQ-GB200-039-R3right_ncaaf_G_minu_work/`):** `gb200_039_r3_right_side.py`, `ledger_new_039R3right_NCAAF.csv`, `ledger_new_039R3right_NCAAF_evaluable.csv`, `redteam_039R3right_NCAAF.csv`, `right_side_bins_039R3.csv`, `model_oos_deciles_039R3.csv`, `ex_post_blowout_039R3.csv`, `preholdout_supp_slice_039R3.csv`, `summary_039R3right_NCAAF.json`, `frozen_rule_039R3right.json`, `holdout_score_039R3right.json`, `multiple_testing_ledger_039R3right.jsonl`, `run.log`. No raw prediction CSV/parquet dumps were created (nothing to clean up).

## Guardrails / limitations

- **NCAAF only; no pooling.** Uses real observed Kalshi asks only; no `translated_main_fair` synthetic-ask rows; no taker/maker ROI, EDGE=True, or maker fill simulation claimed (no ROI/EDGE claim is made).
- **Read-only inputs only; no SQLite opened, no DB writes, no live models/recorders/:8787, no credentials, no git commit/push, no bets/orders, no running process touched.** Prior reports/ledgers not modified.
- **ET dates:** schedule joins use America/New_York conversion; supplemental export holdout dates converted UTC→ET before filtering (no UTC `[:10]` slicing).
- **Coverage constraints:** NCAAF Kalshi extract has **no player props** (minutes/role unmeasurable), no live rows, no protected flag; PIT pregame spread/total covers **61.2% of legs** (6,622 / 670 games); rest features cover all but season openers (10,712/10,816 legs). `real_distinct_legs` cfb is only n=68 (52 in band, 4 dates).
- **Model limits:** `model_p_leg` uses a normal approximation with empirical residual sigma from 2026 completed games (margin 15.29, total 15.32); it ignores skew/ties and is a ranking diagnostic only. OOS logistic model uses ~40 pregame features with median imputation; OOS rows are F2 and F3 only (6,720 rows). Top-score rules do not beat the ask; bottom-score rules are a warning signal, not a CONFIRMED edge.
- **Selection effect:** the 85–95c universe restricts `safety_pts` to large positive cushions, which is why the signed cushion does not discriminate; this is a universe property, not a bug. Rest 10–12d cells are concentrated in 15–17 dates / 22–29 games.
- **Single NCAAF season (2026)**; Kalshi 85–95c asks only; no official NCAAF holdout rows exist, so no filter can be CONFIRMED yet. Collect official post-2026-12-28 NCAAF rows before promoting any KEEP/AVOID.
- **Compute:** single local lightweight pass (~10.8k rows), <512 MB RAM; no heavy offload needed; no shared input parquets modified.
