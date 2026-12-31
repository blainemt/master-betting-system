# GB200-039-R3 — NCAAF G_minutes_rest (refill pass 3): PIT form × rest/role/market-gap variants, red-team, and 2023–2025 mechanism check

**Lane:** GB200-039 (`G_minutes_rest`, **NCAAF only**, never pooled) · **Refill pass 3** · **Date:** 2026-12-30 · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

New versioned report: `00_FBQ-GB200-039-R3_ncaaf_G_minu.md`. Earlier 039 reports and the concurrent `00_FBQ-GB200-039-R2_refill3_ncaaf_G_minutes_rest.md` (published 16:14 PT) were read only; its 550 unique new masks were added to the prior-variant count and its leaders were red-teamed. Work dir: `research/freebuff_runs/00_FBQ-GB200-039-R3_ncaaf_G_minu_work/`.

## Summary

- **Universe:** NCAAF Kalshi 85–95c pregame extract `kalshi_legs_85_95.csv.gz` — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**. Baseline hit **87.41%** vs mean real ask **90.06%** (**−2.65pp**), vs mid **87.44%** (**−0.03pp**). Official NCAAF holdout rows ≥ 2026-12-28: **0**.
- **Minutes / role remains unmeasurable for NCAAF legs:** 0 player-prop rows (all Spread/Total/ML game markets); `fs_parlay_legs`, `live_states` have 0 NCAAF rows; `real_distinct_legs` cfb has 68 game-level rows. **B2B (rest ≤1d) and three-in-four are structurally absent:** 0 legs each; minimum team rest seen is **5 days**; rest counts: 5d 88, 6d 399, 7d 4,590, 8d 261, 9d 130, 10d 73, 11d 82, 12d 32; rest ≥10d 914 legs. So this lane tests team rest/schedule density, prior-game form/blowout, pregame blowout role, and the gap between the Kalshi leg threshold and pregame market/total.
- **New data/family added this pass:** PIT pregame 2026 features (`main_line_75/datasets/ncaaf_games_pit.parquet`) joined to the same 038-R1 game map (with the 9 known wrong fuzzy matches fixed): **6,622 legs / 670 games** have PIT spread/total; **4,156 legs** have PIT L4 form; **4,156+ legs** have L4/total-gap features (`total_gap_l4`, `spread_gap_l4/l8`, L4 points for/against, win %, season win %, momentum, `n_books`, line disagreement). Schedule context added: conference game (9,635 legs), neutral site (104), FBS-only (6,825), ranked team (731), week 1–13.
- **New variants tested:** **288 defined → 244 unique → 182 evaluable** (n≥100, dates≥10). **2 internal duplicate masks + 42 masks identical to prior 039-R2 / concurrent 039-R2-refill3 masks removed** before evaluation. Evaluable by family: `pit_role_cross` 41, `pit_form` 31, `market_gap_rest` 27, `pit_rest_cross` 25, `sched_rest_cross` 23, `triple_new` 15, `opp_spot` 13, `opp_rest_cross` 7.
- **Multiplicity (conservative p = max game-cluster, date-cluster, binomial):** BH q=0.10 **0 pass**, Bonferroni α=0.05/182 **0 pass**, Bonferroni combined with **10,151 prior NCAAF variants 0 pass**, fold-ok 53, **full discovery pass = 0** (0 KEEP, 0 AVOID). Every new variant is **NOT CONFIRMED** under the conservative gate; **CONFIRMED = 0**.
- **Top new KEEP leads (all NOT CONFIRMED — fail conservative BH/Bonferroni; no holdout):**
  - `x_dog|p_total_gap_l4_le-5` (underdog team leg in a game whose pregame total is ≥5 points above recent-scoring expectation, `exp_total_l4 - total_line ≤ −5`) n=235 hit **99.15%** vs ask **90.51%** (**+8.64pp**, mid +9.26pp), 3/3 folds, 16 dates / 44 games, leave-one-date min +8.47pp, leave-one-game min +8.57pp, leave-one-team min +8.52pp. Only 36/235 overlap prior 033-R2 KEEP; residual outside it n=199 **+8.33pp**. Overlaps 039-R2 top cells modestly (19/235 `dog_big_ge14|pos_home`, 24/235 `implied_le17|quote60`, 21/235 `spread_gap_ge10|quote60`). Mostly Spread side=no (223/235).
  - `x_opp_ranked|r_prev_blowout21` (team off a prior-game blowout |margin|≥21 facing a ranked opponent) n=256 hit **97.66%** vs **90.07%** (**+7.59pp**, mid +8.19pp), 3/3 folds, 14 dates / 51 games; residual outside 033-R2 KEEP n=228 +7.33pp.
  - `pit_team_l4_pf_le17` (team scored ≤17 pts/game over prior 4 games) n=425 hit **96.00%** vs **90.14%** (**+5.86pp**, mid +6.57pp), 3/3 folds, 24 dates / 92 games.
  - `x_fav_big14|p_total_gap_l4_le-5` (big favorite ≥14 + total ≥5 above L4 expectation) n=122 hit **95.08%** vs **89.40%** (**+5.68pp**, 2/2 folds, 0 overlap with 033-R2 KEEP).
  - `r_prev_blowout21|p_total_gap_l4_ge5` (team off blowout + pregame total ≥5 below L4 expectation) n=274 +5.17pp, 3/3 folds.
  - `p_total_gap_l4_le-5|Spread|side_no` n=311 +5.14pp, 3/3 folds.
  - `r_prev_blowout21|p_form_vs_line_ge7` (team off blowout whose L4 margin beats the market line by ≥7) n=471 hit **94.69%** vs **89.61%** (**+5.09pp**, mid +5.70pp), 3/3 folds, p_cons 0.0078, residual outside 033-R2 KEEP n=409 +4.30pp.
  - `p_total_gap_l4_le-5|Total|side_yes` n=126 +4.62pp, **2/3 folds** (fails fold gate); `x_team_ranked|Spread|side_yes` n=169 +4.24pp, 3/3 folds.
- **Top new AVOID leads (all NOT CONFIRMED):**
  - `x_pit_total_ge60|p_form_vs_line_ge7` (team whose L4 form beats market line by ≥7 in a total ≥60 game) n=145 hit **78.62%** vs **90.19%** (**−11.57pp**, mid −10.95pp), 2/3 folds, 13 dates / 23 games; outside 033-R2 KEEP n=127 −14.75pp.
  - `mg_spread_gap_ge10|ctx_quote30` (Kalshi spread leg threshold ≥10 pts below real pregame spread, quoted 30m out) n=266 hit **78.20%** vs **89.68%** (**−11.48pp**), 3/3 folds, 16 dates / 68 games; this is the 30-minute sibling of the 039-R2 60-minute KEEP, opposite sign, and 0 overlap with 033-R2 KEEP.
  - `r_bye_ge10|p_total_gap_l4_ge5` n=138 −11.44pp, **1/2 folds**; `r_short_le6|p_form_edge_le-7` (short rest after facing strong recent form) n=178 **80.34%** vs **90.52%** (**−10.18pp**), 3/3 folds; `mg_spread_gap_ge7|ctx_quote30` n=324 −10.04pp, 3/3 folds; `o_opp_prev_close7|r_adv_ge3` (rest advantage ≥3d vs opponent off a close game) n=245 −9.64pp, 3/3 folds; `x_implied_ge30|p_form_edge_le-7` n=101 −9.38pp; `r_dense_3in14|p_form_edge_le-7` n=187 −9.25pp, 3/3 folds.
- **Rest / blowout effects are weak and unstable across seasons (2023–2025 PIT game-level mechanism check):** across 2023–2025 (7,354 team-games), short rest ≤6d had cover rate **49.61%** vs 49.01% baseline (slight positive), but in 2026 it was **45.95%** vs 48.78% (negative); Kalshi 2026 short-rest legs were −4.01pp vs ask. Long layoff ≥10d cover 49.38% in 2023–25 and 50.71% in 2026; Kalshi bye −1.86pp. Prior blowout loss/win are real team-quality signals (2023–25 win rate 39.2% off a 21+ loss vs 60.2% off a 21+ win; 2026 38.4% vs 54.4%) but **the market prices them** (cover rates ≈ 50% both roles), which explains why raw rest/blowout filters do not clear multiplicity at 85–95c. Signal appears only in the interaction with pregame total/form disagreement (`total_gap_l4`, `form_vs_line`), and that interaction is not yet multiplicity-confirmed.
- **Red-team of earlier NCAAF candidates (all remain INCONCLUSIVE/NOT CONFIRMED; no holdout):** Prior KEEPs hold across the new PIT-form / total-gap cuts: 033-R2 KEEP `Spread+leg≤7+no+60m+width≤1c` positive **16/16** cuts (min +1.5pp); 033-R3 `+away` positive **15/15** (min +4.7pp); 039-R2 `dog_big_ge14|pos_home` **11/11** (min +8.1pp); `implied_le17|pos_home` **13/13**; `implied_le17|quote60` **15/15**; `prev_blowout21|total_le45` **13/13**; `dog_big_ge14|quote60` **15/15**; `spread_gap_ge10|quote60` **17/17** (min +2.3pp); 038-R1 `P4+side=yes+total66–70` **8/8**; concurrent-draft `team_top10|quote60` **17/17** (min +3.2pp), `rest_10_12` **14/14** (min +1.7pp). **Fragile prior rules:** 034-R3 `fav_ranked_fbs` positive 12/16 (min −4.4pp); 038-R2 `homeRanked_awayLeg` positive 13/16 (min −4.7pp). Prior AVOIDs mostly hold but break in some cuts: `prev_close7|total_ge60` negative 12/15 (3 positive cuts), `team_prev_close7|side_yes` 10/12, `dense_3in14|pos_home` 13/15, `pit_total_ge60` 12/16. Concurrent-draft `short_after_loss` negative 11/15 cuts (min −29.7pp, 4 positive cuts), `dog_ranked` negative 10/13, `width_ge4|side_yes` negative 6/6.
- **Holdout (scored once, frozen):** official NCAAF extract has **0 rows ≥ 2026-12-28**; `real_distinct_legs` cfb has 68 rows, 0 holdout/≥12-28 (80–95 band n=52, hit 84.62% vs price 89.67%, 4 dates). Supplemental `real_ticket_legs_export.csv` converted UTC→America/New_York ET: 24 NCAAF rows ≥ 2026-12-28 ET (2026-12-29/30; games HOU-ORE, PSU-UK, LOU-AUB), **13 settled rows all one game HOU-ORE (2026-12-29 ET): 13/13 hit, mean fill 0.8823**; 11 rows on 2026-12-30 unfinalized. Frozen rule (`x_dog|p_total_gap_l4_le-5`, fallback max-edge NEW KEEP because conservative discovery pass = 0): **evaluable holdout n = 0** (PIT `total_gap_l4` is unavailable for the 12-29/30 holdout games; settled holdout has rest features 13/13, PIT 0/13). One settled game cannot confirm or reject any rule. **CONFIRMED = 0.**

## Candidate filter table

Sport is NCAAF for every row. Price = mean real Kalshi ask (probability points; not ROI). Holdout = official NCAAF holdout rows ≥ 2026-12-28 (all 0; supplemental one-game score separate).

| Sport | Rule (new R3 variants unless labeled prior) | Discovery n | Hit % | Price % | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---|---|---|
| NCAAF | KEEP `x_dog \| total_gap_l4≤−5` (dog leg, market total ≥5 over L4 expectation) | 235 | 99.15 | 90.51 | 3/3 (+9.5 / +9.0 / +7.3) | 0 / — / — | NOT CONFIRMED (conservative BH/Bonf fail; no holdout) |
| NCAAF | KEEP `opp_ranked \| prev_blowout21` | 256 | 97.66 | 90.07 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | KEEP `pit_team_l4_pf≤17` (team L4 scoring ≤17) | 425 | 96.00 | 90.14 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | KEEP `fav_big≥14 \| total_gap_l4≤−5` | 122 | 95.08 | 89.40 | 2/2 | 0 / — / — | NOT CONFIRMED |
| NCAAF | KEEP `prev_blowout21 \| total_gap_l4≥5` | 274 | 94.89 | 89.72 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | KEEP `total_gap_l4≤−5 \| Spread \| side=no` | 311 | 95.18 | 90.04 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | KEEP `prev_blowout21 \| form_vs_line≥7` | 471 | 94.69 | 89.61 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | KEEP `total_gap_l4≤−5 \| Total \| side=yes` | 126 | 94.44 | 89.83 | 2/3 | 0 / — / — | NOT CONFIRMED (fold fail) |
| NCAAF | KEEP `team_ranked \| Spread \| side=yes` | 169 | 92.90 | 88.66 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `pit_total≥60 \| form_vs_line≥7` | 145 | 78.62 | 90.19 | 2/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `spread_gap≥10 \| quote30` | 266 | 78.20 | 89.68 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `bye≥10d \| total_gap_l4≥5` | 138 | 78.26 | 89.70 | 1/2 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `short_rest≤6 \| form_edge≤−7` | 178 | 80.34 | 90.52 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `spread_gap≥7 \| quote30` | 324 | 79.94 | 89.98 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `opp_prev_close7 \| rest_adv≥3` | 245 | 80.41 | 90.04 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `implied_total≥30 \| form_edge≤−7` | 101 | 80.20 | 89.57 | 2/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | AVOID `dense_3in14 \| form_edge≤−7` | 187 | 81.28 | 90.53 | 3/3 | 0 / — / — | NOT CONFIRMED |
| NCAAF | Prior 033-R2 KEEP `Spread+leg≤7+no+60m+width≤1c` | 298 | 97.99 | 89.35 | 16/16 new cuts positive | 0 / — / — | INCONCLUSIVE (discovery positive; no holdout) |
| NCAAF | Prior 039-R2 KEEP `dog_big_ge14 \| pos_home` | 113 | 100.00 | 90.93 | 11/11 new cuts positive | 0 / — / — | INCONCLUSIVE |
| NCAAF | Prior 039-R2 KEEP `spread_gap≥10 \| quote60` | 323 | 96.28 | 89.43 | 17/17 new cuts positive | 0 / — / — | INCONCLUSIVE |
| NCAAF | Prior 038-R2 KEEP `homeRanked_awayLeg` | 318 | 94.34 | 90.93 | 13/16; min −4.7pp | 0 / — / — | NOT CONFIRMED (fragile cut) |
| NCAAF | Prior 039-R3draft KEEP `team_top10 \| quote60` | 134 | 99.25 | 89.46 | 17/17 new cuts positive | 0 / — / — | INCONCLUSIVE |

## Multi-season mechanism check (descriptive; not a leg filter, not in multiplicity)

PIT games 2023–2025 pooled (7,354 team-games) vs 2026 reference (1,597 team-games), team perspective:

- **Short rest ≤6d:** 2023–25 cover 49.61%, mean margin +1.17 vs baseline +0.01; 2026 cover 45.95%, mean margin −1.98 vs −0.78. **Not stable**, matching the weak/mixed 2026 Kalshi short-rest leg result (−4.01pp).
- **Bye ≥10d:** 2023–25 cover 49.38%, 2026 50.71%; 2026 Kalshi bye legs −1.86pp. No reliable edge.
- **Prior blowout loss (≤−21):** win rate 39.19% (2023–25) / 38.43% (2026), mean margin −5.78 / −6.90; **cover rate 51.53% / 45.04%** — the spread mostly absorbs it.
- **Prior blowout win (≥+21):** win rate 60.17% / 54.44%, mean margin +5.21 / +2.66, cover 48.26% / 45.83%.
- **Short rest after a loss:** 2023–25 win 44.97%, cover 46.15%; 2026 win 43.28%, cover 41.79% — the direction of the Kalshi AVOID `short_after_loss` (−11.53pp) is supported at game level in both periods, but the 2026 cover rate is below 50% while 2023–25 is only mildly below.
- **Conclusion:** rest/blowout alone is priced into spreads; the exploitable part at 85–95c (if any) is the **interaction with the Kalshi leg threshold and pregame line/form disagreement**, and those cells need more dates and an official holdout before promotion.

## Variant count and artifacts

- **Prior NCAAF variants considered:** **10,151** = 9,601 through 039-R2 (7,366 + later 033/034/035/036/037-R3 + 039-R2 585) + **550 unique new from concurrent 039-R2-refill3 report**. Our masks were deduped against both 039-R2 and 039-R2-refill3 ledgers.
- **New variants this pass:** **288 defined** → **244 unique new** (2 internal duplicates + **42 masks matching prior** removed) → **182 evaluable** (n≥100, dates≥10) = `pit_role_cross` 41 + `pit_form` 31 + `market_gap_rest` 27 + `pit_rest_cross` 25 + `sched_rest_cross` 23 + `triple_new` 15 + `opp_spot` 13 + `opp_rest_cross` 7. **0 discovery pass**, 0 BH, 0 Bonferroni-new, 0 Bonferroni-combined; 53 fold-ok. Total considered: **288 new + 10,151 prior = 10,439**.
- **Artifacts (all under `research/freebuff_runs/00_FBQ-GB200-039-R3_ncaaf_G_minu_work/`):** `gb200_039_r3.py`, `ledger_new_039R3_NCAAF.csv`, `ledger_new_039R3_NCAAF_evaluable.csv`, `redteam_039R3_NCAAF.csv`, `top_diag_039R3.csv`, `ex_post_blowout_039R3.csv`, `ex_post_rest_blowout_039R3.csv`, `mechanism_check_039R3.csv`, `mechanism_check_039R3.json`, `summary_039R3_NCAAF.json`, `frozen_rule_039R3.json`, `holdout_score_039R3.json`, `multiple_testing_ledger_039R3.jsonl`, `run.log`. No raw prediction CSV/parquet dumps were created (nothing to delete).

## Guardrails / limitations

- **NCAAF only; no pooling.** Real observed Kalshi asks only; no `translated_main_fair` synthetic-ask rows; no taker/maker ROI, EDGE=True, or maker fill simulation claimed (no ROI/EDGE claim is made).
- **Read-only inputs only; no SQLite opened, no DB writes, no live models/recorders/:8787, no credentials, no git commit/push, no bets/orders.**
- **ET dates:** schedule and supplemental joins use America/New_York conversion; no UTC `[:10]` slicing.
- **Coverage constraints:** NCAAF Kalshi extract has no player props (minutes/role unmeasurable), no live rows, no protected flag; `fs_parlay_legs` and live-state extracts have no NCAAF rows; PIT spread/total exists for 61.2% of legs (670/1,306 games) and PIT L4 form for 4,156 legs; rest features cover all but season openers (10,712/10,816 legs). `real_distinct_legs` cfb is only n=68 (4 dates). Single NCAAF season (2026) for the Kalshi legs; 2023–2025 mechanism check is game-level only.
- **Join noise:** schedule mapping inherited from 038-R1 with 9 known wrong fuzzy matches corrected; remaining FCS fuzzy matches may add minor noise to rest features, but PIT-matched games are cleaner.
- **No official NCAAF holdout rows exist**; all new and prior candidates remain NOT CONFIRMED / INCONCLUSIVE until official post-2026-12-28 NCAAF rows are collected.
- **Compute:** single local lightweight pass (~10.8k Kalshi rows + ~9k PIT team-games), well under 512 MB RAM; no heavy offload needed; no shared input parquets modified.
