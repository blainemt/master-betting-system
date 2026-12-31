# 00_FBQ-GB200-013-R3 — GB-200 zero-miss refill pass 3: NHL E_live_state

**Lane:** 00_FBQ-GB200-013-R3 (GB200-013 refill 3, E_live_state, **NHL only**) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live-service edits, no git operations.**

This is a new versioned report. Existing `GB200-013.md`, `00_FBQ-GB200-013-R1.md`, `00_FBQ-GB200-013-R2.md` and all other lane reports were read only and are unchanged. This pass read the prior lane reports and `outputs/` sweep ledgers (`leg_filter_scan_nhl.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`; pregame ticket-leg filters, no live-state overlap) and tested NEW live-state variants and red-team checks only.

## Summary

- **Refill scope (new variants only):** **170 new discovery variants** in 10 families (A peak-margin history; B trailing-goal age/count/last-goal side; C 300s margin trajectory and time since lead decrease; D P3 history; E score context; F two-snapshot/prior-snapshot confirmation; G composites; H red-team anchors/prior failed rules; I negative controls; J loss-analysis follow-ups). **0 name collisions** with the prior 400 variants (121 pass-0 + 138 refill-1 + 141 refill-2). **169/170** non-empty; **158** hit >=97% in discovery; **22** pass BH q=0.10 and **16** pass Bonferroni within this pass; **113** pass the strict pre-holdout screen (discovery hit>=97%, fold-stable, discovery games>=8, PBP overall>=97%, PBP min-season>=97%).
- **Universe (real derived captures, read-only):** discovery = **15726 raw NHL in-states -> 10045 dedup states (6,637 with a leader and final result), 97 games, 16 ET dates (2026-12-09..2026-12-27)**. Holdout scoring input = **3,331 raw -> 2,139 dedup states, 19 events**; **18 final games scored on ET dates 2026-12-28 and 2026-12-29** (event 401893030 on 2026-12-30 had no final score at scoring time and was excluded). All dates come from `start_utc` converted to America/New_York ET (0 mismatches vs supplied `date` in discovery). Holdout was not read for selection; 35 frozen rules + sha256 `3c79be53ed86c392...` were written first, then scored ONCE.
- **Holdout verdicts (35 frozen rules):** **CONFIRMED = 16**, **NOT CONFIRMED = 15**, **INCONCLUSIVE = 4**. CONFIRMED: A1 `P3>=2 <=3:00 next2_confirm` (100% holdout), A2 `margin_change300>=1` (100%), A3 `trail_no_goal_600s` (98.25%), A4 `P3 min_abs>=2` (97.67%), A5 `P3>=2 <=5:00 next2_confirm` (97.78%), A9 `margin0+next2` (97.37%), A10 `noshrank+minabs2` (100%, 6g), A16 `peak_eq2` (100%, 8g), all seven 3+ anchors B1-B7 (100% holdout), and C2 `1-goal <=2:00 no trailing goal 600s` (100%, 11g).
- **Best new 2-goal P3 rule:** `P3|margin>=2|t[0,180]|next2_confirm` — discovery 100% (49g), PBP 99.90% (2380g, min season 99.63%), holdout 100% (47 states / 11 games). This is the strongest new state in the whole pass: two consecutive follow-up snapshots must still confirm the same leader.
- **5:00 2-goal rule split:** `next2_confirm` (A5), `margin0+next2` (A9), `noshrank+minabs2` (A10) and `peak_eq2` (A16) pass holdout 97-100%; the simpler `margin_change300>=0` (A6), `trail_no_goal_600s` (A7) and `min_abs_p3>=2` (A8) fail holdout (96.15%, 95.79%, 94.81%) because they still include the NSH@TB comeback states. At <=3:00 the base filters A1-A4 all pass holdout (97.67-100%).
- **3+ goal P3 anchors are the most reliable:** B1-B7 (P3 lead>=3 <=5:00 with next2 confirm, margin growth, total>=7, peak==3; P3 lead>=3 any time with total>=7 or no trailing goal 600s; P3 exact 3 any time with next2 confirm) are all 100% on holdout (5-9 games) and 99.01-99.97% on 4-season PBP with 1-20 loss games. B8 (`P3>=2 <=10:00 min_abs_p3>=3`) is 3 holdout games -> INCONCLUSIVE.
- **1-goal late leads remain weak:** C1 (`P3>=1 <=2:00 next2_confirm`) and C3 (`<=3:00 next2_confirm`) fail holdout (92.45%, 90.36%); only C2 (`<=2:00 & trailing team no goal in 600s`) passes holdout 100% (11g), but PBP is 98.27% (min season 97.85%, 89 loss games) so treat it as marginal.
- **Red-team peak-history result:** exact 2-goal P3 lead after an earlier 3+ lead (`peak_eq3`) has PBP 98.19% (min season 96.31%) and holdout 76.47% (3g) -> NOT CONFIRMED; a 2-goal lead that never reached 3 (`peak_eq2`) has PBP 99.38% and holdout 100% (8g) -> CONFIRMED. The danger is not "a 2-goal lead" alone: it is a lead that has **shrunk from 3+ to 2**. Caveat: `peak_ge3` (A15) includes 3+ current leads and has higher PBP (99.64%) than peak_eq2, but fails holdout (95.51%) because it includes NSH@TB.
- **Red-team last-goal side:** `P3>=2 <=5:00 & last observed goal by trailing team` fails holdout at 83.33% (4g), though PBP alone is 99.07% (>97%). Do not rely on last-goal side alone; use it only as a warning flag.
- **Negative controls behave correctly:** P2 lead>=3 with next2 confirm (E1) / no trailing goal 600s (E2) fail both PBP (96.04%, 96.14%) and holdout (92.76%, 88.81%) -> NOT CONFIRMED; P1 lead>=2 rules fail PBP (83.7%, 83.3%) -> NOT CONFIRMED (holdout 100% on only 6-7 games shows why the holdout alone is not enough). P2 lead>=3 total>=7 (E3) has PBP 98.79% (min season 97.59%) but discovery only 7 games and not fold-stable -> INCONCLUSIVE.
- **Prior-rule revalidation:** all 17 prior CONFIRMED rules (pass-0 2, refill-1 4, refill-2 11) re-scored on discovery with the R3 tracker: **0 mismatches**; PBP validation of 18 prior variants: **0 mismatches** (18 validation rules checked). Combined multiple testing across all passes: **561 testable variants** ({'pass0': 121, 'refill1': 130, 'refill2': 141, 'refill3': 169}), **32 pass combined BH q=0.10** ({'pass0': 2, 'refill1': 1, 'refill2': 9, 'refill3': 20}), **20 pass combined Bonferroni**.
- **Live prices:** the derived `joined_ladder` raw files are still absent (only `coverage_ladder_latest.json` and `mapping.json` remain), so no new live price join is possible; discovery/holdout price = **n/a** for all new rules. No ROI/EDGE claim is made. No synthetic-ask (`fair==ask`) rows used; no maker-priced claim, so maker fill simulation is not applicable.
- **Holdout disclosure:** holdout dates 2026-12-28/29 were already read by refill passes 1 and 2, and the NSH@TB (2026-12-29) collapse was already disclosed. R3 rules were frozen before this pass read holdout raw states, but the choice of filters is informed by prior pass reports. Treat the 16 CONFIRMED verdicts as directional replication, not independent proof. Every holdout loss of every R3 rule still comes from one game: 401893021 (NSH @ TB, 2026-12-29).

## Candidate table (35 frozen R3 rules; NHL only)

Prices are **n/a** everywhere (no joined live moneyline ladder available). PBP columns are 4-season historical PBP support (periods 1-3, 30s ticks; 4,395 files, 3,395 regular-season games with scores). Verdict criteria are predeclared in `frozen_rules_refill3.json`.

| Sport | Rule | Discovery n / hit / price | Fold stable | PBP hit / min season | Holdout n / games / hit / price | Verdict |
|---|---|---|---|---|---|---|
| NHL | `R3_A1_late2_180_next2`: P3 lead>=2 <=3:00 + next two snapshots confirm (best new 2-goal rule) (`P3|margin>=2|t[0,180]|next2_confirm`) | 193 / 100.00% / n/a | yes | 99.90% / 99.63% | 47 / 11g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_A2_late2_180_mc1`: P3 lead>=2 <=3:00 + margin grew in last 300s (`P3|margin>=2|t[0,180]|margin_change300>=1`) | 129 / 100.00% / n/a | yes | 99.89% / 99.72% | 25 / 7g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_A3_late2_180_trail600`: P3 lead>=2 <=3:00 + trailing team no goal in last 600s (`P3|margin>=2|t[0,180]|min_trail_age>=600`) | 181 / 100.00% / n/a | yes | 99.85% / 99.81% | 57 / 12g / 98.25% / n/a | **CONFIRMED** |
| NHL | `R3_A4_late2_180_minabs2`: P3 lead>=2 <=3:00 + P3 never within 1 goal (`P3|margin>=2|t[0,180]|min_abs_p3>=2`) | 137 / 100.00% / n/a | yes | 99.85% / 99.47% | 43 / 8g / 97.67% / n/a | **CONFIRMED** |
| NHL | `R3_A5_late2_300_next2`: P3 lead>=2 <=5:00 + next two snapshots confirm (`P3|margin>=2|t[0,300]|next2_confirm`) | 342 / 100.00% / n/a | yes | 99.70% / 99.16% | 90 / 13g / 97.78% / n/a | **CONFIRMED** |
| NHL | `R3_A6_late2_300_mc0`: P3 lead>=2 <=5:00 + margin not smaller than 300s ago (`P3|margin>=2|t[0,300]|margin_change300>=0`) | 389 / 100.00% / n/a | yes | 99.68% / 99.37% | 104 / 14g / 96.15% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A7_late2_300_trail600`: P3 lead>=2 <=5:00 + trailing team no goal in last 600s (`P3|margin>=2|t[0,300]|min_trail_age>=600`) | 285 / 100.00% / n/a | yes | 99.71% / 99.66% | 95 / 13g / 95.79% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A8_late2_300_minabs2`: P3 lead>=2 <=5:00 + P3 never within 1 goal (`P3|margin>=2|t[0,300]|min_abs_p3>=2`) | 236 / 100.00% / n/a | yes | 99.67% / 98.87% | 77 / 9g / 94.81% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A9_late2_300_mc0_next2`: P3 lead>=2 <=5:00 + no 300s margin drop + next two confirm (`P3|margin>=2|t[0,300]|margin0_next2`) | 310 / 100.00% / n/a | yes | 99.78% / 99.36% | 76 / 11g / 97.37% / n/a | **CONFIRMED** |
| NHL | `R3_A10_late2_300_noshrank_minabs2`: P3 lead>=2 <=5:00 + no lead shrink + P3 never within 1 goal (`P3|margin>=2|t[0,300]|noshrank_minabs2`) | 156 / 100.00% / n/a | yes | 99.82% / 99.49% | 51 / 6g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_A11_exact2_300_next2_mc0`: P3 exact 2 lead <=5:00 + next two confirm + no 300s margin drop (`P3|margin==2|t[0,300]|next2_margin0`) | 114 / 100.00% / n/a | yes | 99.54% / 98.97% | 24 / 6g / 91.67% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A12_late2_600_next2`: P3 lead>=2 <=10:00 + next two snapshots confirm (`P3|margin>=2|t[0,600]|next2_confirm`) | 677 / 99.70% / n/a | yes | 99.16% / 98.36% | 173 / 14g / 94.22% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A13_late2_600_mc0`: P3 lead>=2 <=10:00 + margin not smaller than 300s ago (`P3|margin>=2|t[0,600]|margin_change300>=0`) | 733 / 99.45% / n/a | yes | 99.09% / 98.66% | 188 / 14g / 93.62% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A14_exact2_300_peak_eq3`: RED-TEAM: P3 exact 2 <=5:00 after a 3+ lead earlier (shrunk lead) (`P3|margin==2|t[0,300]|peak_eq3`) | 49 / 100.00% / n/a | no | 98.19% / 96.31% | 17 / 3g / 76.47% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A15_late2_300_peak_ge3`: RED-TEAM: P3 lead>=2 <=5:00 where game peak was 3+ (`P3|margin>=2|t[0,300]|peak_ge3`) | 319 / 100.00% / n/a | yes | 99.64% / 99.10% | 89 / 11g / 95.51% / n/a | **NOT CONFIRMED** |
| NHL | `R3_A16_late2_300_peak_eq2`: RED-TEAM: P3 exact 2 <=5:00 never led by 3 (peak==2) (`P3|margin>=2|t[0,300]|peak_eq2`) | 117 / 100.00% / n/a | yes | 99.38% / 98.66% | 32 / 8g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B1_p3_3_300_next2`: P3 lead>=3 <=5:00 + next two snapshots confirm (anchor) (`P3|margin>=3|t[0,300]|next2_confirm`) | 206 / 100.00% / n/a | yes | 99.95% / 99.57% | 56 / 9g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B2_p3_3_300_mc1`: P3 lead>=3 <=5:00 + margin grew in last 300s (anchor) (`P3|margin>=3|t[0,300]|margin_change300>=1`) | 118 / 100.00% / n/a | yes | 99.97% / 99.90% | 25 / 5g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B3_p3_3_300_total7`: P3 lead>=3 <=5:00 + total goals >=7 (anchor) (`P3|margin>=3|t[0,300]|total>=7`) | 130 / 100.00% / n/a | yes | 99.97% / 99.90% | 51 / 7g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B4_p3_3_300_peak_eq3`: P3 lead>=3 <=5:00 where peak was exactly 3 (anchor) (`P3|margin>=3|t[0,300]|peak_eq3`) | 112 / 100.00% / n/a | yes | 99.94% / 99.79% | 40 / 6g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B5_p3_3_1200_total7`: P3 lead>=3 any time + total goals >=7 (anchor) (`P3|margin>=3|t[0,1200]|total>=7`) | 327 / 100.00% / n/a | yes | 99.74% / 99.54% | 85 / 7g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B6_p3_3_1200_trail600`: P3 lead>=3 any time + trailing team no goal in last 600s (anchor) (`P3|margin>=3|t[0,1200]|min_trail_age>=600`) | 647 / 100.00% / n/a | yes | 99.25% / 97.54% | 143 / 9g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B7_p3_eq3_1200_next2`: P3 lead exactly 3 any time + next two snapshots confirm (anchor) (`P3|margin==3|t[0,1200]|next2_confirm`) | 430 / 100.00% / n/a | yes | 99.01% / 97.69% | 83 / 7g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_B8_late2_600_minabs3`: P3 lead>=3* <=10:00 with P3 min abs margin >=3 (follow-up anchor) (`P3|margin>=2|t[0,600]|min_abs_p3>=3`) | 201 / 100.00% / n/a | yes | 99.61% / 98.02% | 58 / 3g / 100.00% / n/a | **INCONCLUSIVE** |
| NHL | `R3_C1_late1_120_next2`: P3 lead>=1 <=2:00 + next two snapshots confirm (`P3|margin>=1|t[0,120]|next2_confirm`) | 173 / 100.00% / n/a | yes | 98.95% / 98.78% | 53 / 15g / 92.45% / n/a | **NOT CONFIRMED** |
| NHL | `R3_C2_late1_120_trail600`: P3 lead>=1 <=2:00 + trailing team no goal in last 600s (`P3|margin>=1|t[0,120]|min_trail_age>=600`) | 184 / 100.00% / n/a | yes | 98.27% / 97.85% | 54 / 11g / 100.00% / n/a | **CONFIRMED** |
| NHL | `R3_C3_late1_180_next2`: P3 lead>=1 <=3:00 + next two snapshots confirm (`P3|margin>=1|t[0,180]|next2_confirm`) | 311 / 99.68% / n/a | yes | 98.10% / 97.65% | 83 / 16g / 90.36% / n/a | **NOT CONFIRMED** |
| NHL | `R3_D1_late2_300_tiedp3`: COUNTERINTUITIVE: P3 lead>=2 <=5:00 after P3 was tied earlier (`P3|margin>=2|t[0,300]|tied_p3=True`) | 31 / 100.00% / n/a | no | 99.72% / 99.31% | 32 / 5g / 100.00% / n/a | **INCONCLUSIVE** |
| NHL | `R3_E1_p2_3_next2`: NEGATIVE CONTROL: P2 lead>=3 any time + next two confirm (`P2|margin>=3|t[1200,2400]|next2_confirm`) | 356 / 100.00% / n/a | yes | 96.04% / 94.95% | 152 / 5g / 92.76% / n/a | **NOT CONFIRMED** |
| NHL | `R3_E2_p2_3_trail600`: NEGATIVE CONTROL: P2 lead>=3 any time + no trailing goal 600s (`P2|margin>=3|t[1200,2400]|min_trail_age>=600`) | 331 / 100.00% / n/a | yes | 96.14% / 95.64% | 134 / 6g / 88.81% / n/a | **NOT CONFIRMED** |
| NHL | `R3_E3_p2_3_total7`: NEGATIVE/FOLOW-UP: P2 lead>=3 any time + total goals >=7 (`P2|margin>=3|t[1200,2400]|total>=7`) | 79 / 100.00% / n/a | no | 98.79% / 97.59% | 1 / 1g / 100.00% / n/a | **INCONCLUSIVE** |
| NHL | `R3_E4_p1_2_next2`: NEGATIVE CONTROL: P1 lead>=2 any time + next two confirm (`P1|margin>=2|t[2400,3600]|next2_confirm`) | 309 / 95.15% / n/a | no | 83.73% / 83.04% | 104 / 7g / 100.00% / n/a | **NOT CONFIRMED** |
| NHL | `R3_E5_p1_2_trail600`: NEGATIVE CONTROL: P1 lead>=2 any time + no trailing goal 600s (`P1|margin>=2|t[2400,3600]|min_trail_age>=600`) | 257 / 93.39% / n/a | no | 83.31% / 82.73% | 56 / 6g / 100.00% / n/a | **NOT CONFIRMED** |
| NHL | `R3_F1_late2_300_mc_neg`: DANGER CONTRAST: P3 lead>=2 <=5:00 and margin shrank in last 300s (`P3|margin>=2|t[0,300]|margin_change300<=-1`) | 31 / 100.00% / n/a | no | 98.32% / 95.05% | 7 / 1g / 100.00% / n/a | **INCONCLUSIVE** |
| NHL | `R3_F2_late2_300_lastgoal_trailer`: RED-TEAM CONTRAST: P3 lead>=2 <=5:00 and last observed goal was trailer (`P3|margin>=2|t[0,300]|last_goal_is_trailer`) | 95 / 100.00% / n/a | yes | 99.07% / 97.51% | 24 / 4g / 83.33% / n/a | **NOT CONFIRMED** |

## New-variant family scan (170 variants, discovery + PBP)

| Family | Variants | Non-empty | Hit>=97% | Fold-stable | BH pass | Strict candidates | Best strict rule (discovery n / games / hit / PBP) |
|---|---|---|---|---|---|---|---|
| A_peak_history | 12 | 12 | 11 | 8 | 0 | 8 | `P3|margin>=3|t[0,300]|peak_eq3` (112 / 20g / 100.00% / 99.94%) |
| B_trail_goal | 27 | 27 | 25 | 17 | 5 | 17 | `P3|margin>=2|t[0,300]|trail_goals1200=0` (230 / 31g / 100.00% / 99.77%) |
| C_trajectory | 20 | 20 | 19 | 13 | 3 | 13 | `P3|margin>=2|t[0,180]|margin_change300>=0` (246 / 48g / 100.00% / 99.84%) |
| D_p3_history | 25 | 25 | 23 | 14 | 4 | 13 | `P3|margin>=2|t[0,300]|both_scored_p3=False` (283 / 34g / 100.00% / 99.68%) |
| E_score_context | 19 | 19 | 18 | 17 | 1 | 17 | `P3|margin>=2|t[0,300]|leader_score>=5` (201 / 29g / 100.00% / 99.75%) |
| F_confirm2 | 17 | 17 | 17 | 16 | 6 | 15 | `P3|margin>=2|t[0,180]|next2_confirm` (193 / 49g / 100.00% / 99.90%) |
| G_composites | 20 | 20 | 20 | 15 | 2 | 15 | `P3|margin>=2|t[0,300]|noshrank_minabs2` (156 / 21g / 100.00% / 99.82%) |
| H_redteam_anchors | 21 | 20 | 16 | 14 | 1 | 11 | `P3|margin>=3|t[0,300]|next2_confirm` (206 / 31g / 100.00% / 99.95%) |
| I_neg_control | 3 | 3 | 3 | 0 | 0 | 0 |  |
| J_followup | 6 | 6 | 6 | 4 | 0 | 4 | `P3|margin>=3|t[0,300]|margin_change300>=1` (118 / 24g / 100.00% / 99.97%) |

## Red-team and multiple-testing ledger

- **Per-pass multiple testing (R3):** 170 variants (169 non-empty); **BH q=0.10 = 22**, **Bonferroni = 16**; every variant is logged in `refill3_variant_ledger.csv` with cluster SE (clustered by game), p_cons, q_bh, BH/Bonferroni flags, fold stats and losses. Folds: F1 Dec 9-12, F2 Dec 13-18, F3 Dec 19-27.
- **Combined across all passes:** 561 testable variants; combined BH q=0.10 passes **32** ({'pass0': 2, 'refill1': 1, 'refill2': 9, 'refill3': 20}); combined Bonferroni **20**. R3 contributes 20 combined BH passes. Full list in `combined_multiple_testing_r3.csv`.
- **Prior confirmed rules:** 17 prior confirmed rules re-scored with R3 tracker had 0 discovery mismatches; 18 prior PBP validation variants had 0 mismatches (0 mismatches). Prior R2 verdicts therefore stand unchanged.
- **PBP loss-event analysis (4-season, 4,395 files, 30s ticks):**
  - Base-rule loss profile: `P3|margin>=2|t[0,300]` PBP 99.57% (2832g, 26 loss games); `P3|margin>=2|t[0,600]` PBP 99.00% (2966g, 68 loss games); `P3|margin>=2|t[0,180]` PBP 99.79% (2772g, 12 loss games); `P3|margin>=3|t[0,1200]` PBP 99.32% (2023g, 25 loss games); `P3|margin==3|t[0,1200]` PBP 98.92% (1791g, 25 loss games); `P3|margin>=3|t[0,300]` PBP 99.92% (1866g, 4 loss games); `P3|margin==2|t[0,300]` PBP 99.03% (1853g, 26 loss games); `P3|margin>=1|t[0,120]` PBP 98.08% (3654g, 128 loss games); `P2|margin>=3|t[1200,2400]` PBP 95.75% (1110g, 65 loss games); `P1|margin>=2|t[2400,3600]` PBP 83.20% (1273g, 250 loss games).
- **2-goal shrink nuance from PBP loss events:** base `P3 exact2 <=5:00` (PBP 99.03%, 26 loss games): `lead_shrank=False`/`peak_eq2` raises PBP to 99.38% (12 loss games); `peak_eq3` (shrunk from 3) is 98.19% (12 loss games, min season 96.31%); `min_abs_p3>=2` is 99.67-99.85% at <=3:00-5:00; `next2_confirm` is 99.70-99.90%; `margin_change300>=1` is 99.78-99.89%. Filter rescue percentages and winner-drop costs are in `pbp_loss_analysis.json`.
- **Anchor rescue:** base `P3>=3 any` (PBP 99.32%, 25 loss games): `total>=7` -> 99.74% (6 loss games), `next2_confirm` -> 99.37% (20), `leader_score>=4` -> 99.37% (17). Base `P3>=2 <=3:00` (PBP 99.57%, 26 loss games): `min_abs_p3>=3` -> 99.87% (2 loss games), `next2_confirm` -> 99.70% (16), `margin_change300>=1` -> 99.78% (8).
- **Counterintuitive / INCONCLUSIVE results:** `P3>=2 <=5:00 & tied_in_p3=True` (D1) passed holdout 100% (5g) and PBP 99.72%, but discovery only 6 games and not fold-stable -> INCONCLUSIVE; `margin_change300<=-1` at <=5:00 (F1) passed holdout 7 states/1 game but PBP min season 95.05% -> INCONCLUSIVE; P2>=3 total>=7 (E3) PBP 98.79% but discovery 7 games/not fold-stable and 1 holdout state -> INCONCLUSIVE.

## Live price comparison

- **New R3 rules:** price = **n/a** for all. The derived `research/live_game/capture/joined_ladder/` directory still contains only `coverage_ladder_latest.json` and `mapping.json`; the Dec 9-13 raw joined spread-ladder files used in pass 1 are absent. Holdout (Dec 28-29) has no joined live ladder either.
- Prior pass-1 proxy table (leading-team -1.5 spread yes-ask, win-by-2+ proxy, Dec 9-13, NOT live moneyline) remains the only real live-ladder price evidence; it is carried in `00_FBQ-GB200-013-R2.md` and is not re-used as an outright ask. **No ROI/EDGE claim is made.** No synthetic-ask (`fair==ask`) rows used. Maker fill simulation is not applicable because no maker-priced claim is made.

## Post-holdout diagnostics

- Union of the 16 CONFIRMED rules: discovery 1037 states / 68g / 100.00%; holdout 234 states / 16g / 98.72% (losses 3, all in game 401893021).
- Union of 3+ anchors B rules: holdout 177 states / 9g / 100.00% (0 losses). Union of 2-goal A rules: holdout 94.23% (12 losses, all NSH@TB). Union of 1-goal C rules: holdout 92.16% (8 losses, all NSH@TB).
- Every loss event across all 35 rules is in one game (`['401893021']`); 17 rules include NSH@TB loss states, 18 rules exclude them. Discovery LOO-date and coverage-restricted checks: only the two P1 negative controls fall below 97% on LOO; all strict candidates are >=97% on discovery LOO-date and coverage-restricted discovery.

## Evidence / files

Work directory: `research/freebuff_runs/gb200_013_refill3_nhl_live_state_work/`

| File | Content |
|---|---|
| `live_features_r3.py`, `variants_r3.py` | R3 tracker/feature matcher (extends R2 fields) + 170 new variant definitions |
| `discover_refill3.py`, `refill3_variant_ledger.csv`, `discovery_summary.json`, `discover_refill3.out` | Discovery scan, folds, BH/Bonferroni, coverage |
| `pbp_refill3_scan.py`, `pbp_refill3_ledger.csv`, `pbp_refill3_validation.csv`, `pbp_refill3_summary.json` | 4-season PBP support for 170 new variants + 18-rule R2 compatibility check (0 mismatches) |
| `pbp_loss_analysis.py`, `pbp_loss_analysis.json`, `pbp_loss_analysis.out` | PBP loss-event deep dive and filter-rescue table |
| `redteam_r3.py`, `redteam_r3.json`, `redteam_r3.out`, `combined_multiple_testing_r3.csv` | Combined 561-variant BH/Bonferroni, prior confirmed revalidation, anchor rescue |
| `freeze_refill3.py`, `frozen_rules_refill3.json`, `frozen_rules_refill3.sha256`, `freeze_refill3.out` | 35 frozen rules selected before holdout |
| `holdout_eval_refill3.py`, `holdout_eval_refill3.json`, `holdout_eval_refill3.out` | Single holdout scoring pass (Dec 28-29) |
| `post_holdout_checks.py`, `post_holdout_checks.json`, `post_holdout_checks.out` | LOO-date, coverage, unions, loss attribution |
| `joined_ledger_r3.csv` | Compact discovery+PBP joined ledger (170 rows) |
| `00_FBQ-GB200-013-R3_nhl_E_live_s.md` | This report (new versioned file) |

Inputs read (read-only): `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` (NHL only), prior `lane_reports/GB200-013.md`, `00_FBQ-GB200-013-R1.md`, `00_FBQ-GB200-013-R2.md`, prior work-dir ledgers/frozen rules, `research/gb200_zero_miss/outputs/leg_filter_*`, `research/live_game/capture/2026-12-28.jsonl`, `2026-12-29.jsonl`, `2026-12-30.jsonl` (NHL only, holdout, scored once), `research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`. No `.db` opened.

## Recommended next steps

1. **Anchor the NHL live ladder with 3+ P3 leads**: B1-B7 are 100% holdout and 99.0-99.97% PBP. Prefer `P3 lead>=3 <=5:00` plus `next2_confirm`, `margin_change300>=1`, `total>=7`, or `peak_eq3`; `P3 lead>=3 any time` plus `total>=7` or trailing team no goal 600s is the broad anchor.
2. **For 2-goal P3 leads at <=3:00 use `next2_confirm`** (A1, best new rule: discovery 100%/49g, PBP 99.90%/2380g, holdout 100%/11g); `margin_change300>=1`, `trail_no_goal_600s` and `min_abs_p3>=2` also pass holdout at <=3:00.
3. **At 5:00, require two-snapshot confirmation** (A5/A9) or `noshrank+minabs2` (A10) / `peak_eq2` (A16); do NOT use simple `margin_change>=0`, `trail_no_goal_600s` or `min_abs_p3>=2` alone at <=5:00 — they fail holdout on NSH@TB.
4. **Reject exact 2-goal leads that shrank from a 3+ lead** (`peak_eq3` holdout 76.47%, PBP 98.19%): a current 2-goal margin equals the game peak is the safer state.
5. **For 1-goal late leads**, only C2 (`<=2:00` and trailing team no goal 600s) passed holdout (100%/11g), but PBP 98.27% leaves real risk; keep it out of 97%+ anchor use and forward-test it.
6. Restore/collect a multi-date live KXNHLGAME moneyline quote log and re-run price comparison; the Dec 9-13 joined files are gone.
7. Treat the 18-game holdout as a smoke test, not proof: forward-test confirmed rules on >=15 NHL dates with real live ML asks, and keep NSH@TB (2026-12-29) as a standing red-team case.
