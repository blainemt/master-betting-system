# GB200-039-R2 refill pass 3 — NCAAF G_minutes_rest: calendar/kickoff, bye-length, travel/streak, ladder-structure, and rank-role variants + red-team

**Lane:** GB200-039 (`G_minutes_rest`, **NCAAF only**, never pooled) · **Refill pass 3** · **Date:** 2026-12-30 · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

New versioned report; prior `00_FBQ-GB200-039-R2_ncaaf_G_minutes_rest.md` (pass 2) was read and **not modified**. Read prior NCAAF lane reports 033-R3, 035-R3, 036-R3 and their ledgers; no identical test repeated (80 new candidate masks matched prior 039-R2 mask hashes and were dropped before evaluation). Work dir: `research/freebuff_runs/00_FBQ-GB200-039-R2_refill3_ncaaf_G_minu_work/`.

## Summary

- **Data / universe:** NCAAF Kalshi 85–95c pregame extract `kalshi_legs_85_95.csv.gz` — **10,816 legs, 58 dates, 1,306 games, 2026-08-27..2026-11-28**. Baseline hit **87.41%** vs mean real ask **90.06%** (**−2.65pp**), vs mid **87.44%** (**−0.03pp**). No official holdout rows (≥ 2026-12-28).
- **Still no NCAAF player props:** minutes/role remain unmeasurable (0 player-prop rows, 0 NCAAF rows in `fs_parlay_legs` and `live_states`). G_minutes_rest for NCAAF is team rest/schedule/bye length, travel/streak, prior-game form, pregame blowout/rank role, and Kalshi ladder structure vs real pregame lines.
- **New features this pass (all pregame-knowable):** ET kickoff day-of-week and hour (10,816/10,816 legs), schedule week (10,816/10,816), neutral site (104 legs), conference game (9,635), FBS-vs-FCS game flag (6,825), postseason (0), conference tier, ranked/top-10 team role; prior-game home/away (consecutive road games), prior-game total points, win/loss streak, last-8 margin, form edge (team L4 − opp L4); Kalshi ladder distance from family max (`alt_dist`), ask bands, quote phases (≤15m/15m/30m/45m/≥120m), width bins, game ticker-count bins, Kalshi spread/total rung bands; bye-length bins (5,6,7,8–9,10–12,13,≥14d).
- **Structural zeros remain:** NCAAF has **0 back-to-back legs** (team rest ≤1d), **0 three-in-four legs** (3 games in 4 days), min team rest **5 days**. Rest bins (team legs): 5d 88, 6d 399, 7d 4,590, 8–9d 391, 10–12d 187, 13d 37, ≥14d 690. Calendar: Mon–Thu 717, Fri 688, Sat 9,406, Sun 5; kickoff ≤12 ET 2,145, 13–17 ET 4,802, ≥18 ET 3,869.
- **New variants tested:** **649 defined / 550 unique new / 450 evaluable** (n≥100, dates≥10; 19 internal duplicate masks + **80 masks matching prior 039-R2** removed). Unique new by family: grid2 345, cross2 56, ladder 31, sched 29, rest2 28, prior2 25, role2 20, triple2 16. Evaluable: grid2 294, ladder 31, sched 28, prior2 25, rest2 24, cross2 18, role2 17, triple2 13.
- **Multiplicity (conservative p = max game-cluster, date-cluster, binomial p):** BH q=0.10 **0 pass**, Bonferroni α=0.05/450 **0 pass**, Bonferroni combined with **9,601 prior NCAAF variants 0 pass**, fold-ok 177, **full discovery pass = 0** (0 KEEP, 0 AVOID). Minimum p_cons is 0.00270 (`both_unranked`, baseline-like −3.21pp, q_BH 0.116). Every one of the 450 evaluable new variants is **NOT CONFIRMED** under the conservative gate; 100 unique new cells were non-evaluable (small n/dates).
- **Top new KEEP leads (all NOT CONFIRMED — fail conservative BH/Bonferroni; no holdout):** `R3G_team_top10|quote60` (leg of a ranked top-10 team, quoted 60m out; both sides) n=134 hit **99.25%** vs ask **89.46%** (**+9.80pp**, mid +10.38pp), 3/3 folds (+10.8/+10.5/+8.5pp), 17 dates / 33 games, top team share 26.1%, LODO min +9.53pp, LOGO min +9.69pp, LOTO min +9.55pp; `rest_team_10_12` (team off a 10–12 day layoff) n=187 hit **97.86%** vs ask **89.39%** (**+8.47pp**, mid +9.09pp), 3/3 folds (+8.9/+7.5/+10.3pp), LODO +7.95pp / LOGO +8.32pp (new bye-length pattern: 10–12d strong, 14d+ −5.01pp); `R3G_dog_ge10|quote60` n=552 hit 95.83% vs 90.79% (+5.04pp, 2/3 folds, F2 −3.7pp); `rest_team_eq9` n=130 +4.75pp (2/3 folds); `R3G_team_ranked|quote60` n=261 +4.72pp (3/3 folds); `R3X_rest_diff_eq0|dog_big_ge14` n=281 +4.43pp (3/3); `neutral_site` n=104 +4.12pp (2/2 folds, only 10 dates).
- **Top new AVOID leads (all NOT CONFIRMED):** `short_after_loss` (team on ≤6d rest after a loss) n=232 hit **78.45%** vs ask **89.97%** (**−11.53pp**, mid −10.91pp), 3/3 folds (−14.3/−11.2/−9.4pp), LODO −13.23pp; `dog_ranked` (ranked team as underdog) n=228 hit 78.95% vs 90.07% (**−11.13pp**, 3/3 folds); `R3G_width_ge4|side_yes` n=902 −10.92pp vs ask but only **−2.82pp vs mid** (mostly crossing cost; top team share 81.0%); `R3X_dow_weeknight|fav` n=105 hit 77.14% vs 88.01% (−10.87pp, 3/3 folds); `R3T_quote30_exact|Spread|side_yes` n=160 −10.56pp vs 88.68% ask (2/3 folds, matches 035-R3 finding); `R3G_dow_friday|pos_home` n=234 −8.89pp (3/3 folds); `R3G_width_ge4|Total` n=1,550 −8.63pp vs ask but **−0.32pp vs mid** (crossing cost only); `road_trip_short` (consecutive road game on ≤6d rest) n=215 −8.58pp (3/3 folds); `dense_4in21_team` (4 games in 21 days) n=368 −7.91pp (3/3 folds); `R3G_non_fbs_game|Total` n=1,874 −7.56pp vs ask, −0.53pp vs mid; `total_line_k_46_55` (Kalshi Total rung 46–55) n=180 −7.69pp (3/3 folds).
- **New descriptive rest/calendar effects (not multiplicity-confirmed):** short rest ≤6d stays negative (team rest 5d −1.34pp, 6d −4.60pp; n=88/399); rest 7d −1.89pp (n=4,590); **8–9d +2.81pp** (n=391); **10–12d +8.47pp** (n=187); 13d +4.73pp (n=37); ≥14d bye −5.01pp (n=690). Day of week: Mon–Thu −3.30pp (n=717), Fri −3.86pp (n=688), Sat −2.52pp (n=9,406). Kickoff ET: ≤12h −0.93pp (n=2,145), 13–17h −4.40pp (n=4,802), 18–19h −0.21pp (n=2,577), 20h+ −3.91pp (n=1,292). Week: weeks 3–4 +2.95pp (4 dates), weeks 9–10 −4.12pp. Ladder: `alt_dist=0` (leg is family max rung) −2.61pp vs ask but +0.76pp vs mid; `alt_dist 7+` −3.33pp vs ask, −0.65pp vs mid. Quote: ≤15m +0.76pp, 30m −3.31pp, 60m −2.33pp, ≥120m −6.68pp vs ask but **+3.46pp vs mid** (wide/crossing cost).
- **Red-team of prior candidates under new cuts:** 039-R2 KEEP `dog_big_ge14|pos_home` (n=113, +9.07pp) stays positive in **13/13** new cuts (min +6.07pp @ ask≥93 n=45); `team_implied_total_le17|pos_home` positive 14/14 (min +5.84pp @ ask≥93); `team_implied_total_le17|quote60` positive 14/14 (min +5.87pp); `prev_blowout21|total_le45` positive 17/17 (min +3.33pp @ alt_dist=0 n=18); `dog_big_ge14|quote60` positive 15/15 (min +4.50pp @ n_tickers≤4 n=24); `spread_gap_ge10|quote60` positive 25/25 (min +0.83pp @ Mon–Thu n=29). 033-R2/R3 KEEP `Spread+leg_line≤7+side=no+60m+width≤1c` positive 15/15 (min +3.25pp @ team_prev_total≥65 n=48); 033-R3 `+pos=away` positive 14/14 (min +6.33pp @ ask≥93). 038-R1 KEEP `P4+side=yes+total 66–70` positive 15/15. **Breaks found:** 035-R3 KEEP `Spread+60m+width≤1c+pos=away` turns negative in `non_fbs_game` n=19 (−0.32pp; 24/25 other cuts positive); 038-R2 KEEP `homeRanked_awayLeg` breaks in `team_prev_total_ge65` n=40 (**−20.62pp**); 038 AVOID `tickers 5–10` turns positive in `team_top10` n=18 (+11.44pp, small). 039-R2 AVOIDs mostly hold: `prev_close7|total_ge60` negative 20/21 cuts (exception team_prev_total≤40 n=17 +8.88pp), `team_prev_close7|side_yes` 22/25, `dense_3in14|pos_home` 19/23, `pit_total_ge60` 23/28. All remain **INCONCLUSIVE / NOT CONFIRMED** (same data, no official holdout).
- **Holdout (scored once, frozen):** official NCAAF Kalshi extract has **0 rows ≥ 2026-12-28** (max 2026-11-28); `real_distinct_legs` cfb has **68 rows, 0 holdout/≥12-28** (max placed 2026-12-26), band n=52 hit 84.62% vs price 89.67% (−5.06pp, 4 dates). Supplemental `real_ticket_legs_export.csv` converted UTC→America/New_York ET: **24 NCAAF rows ≥ 2026-12-28 ET** (2026-12-29, 2026-12-30; games HOU-ORE, PSU-UK, LOU-AUB), **13 settled rows all one game (HOU-ORE, 2026-12-29 ET): 13/13 hit, mean fill 0.8823**; 11 rows on 2026-12-30 unfinalized. Frozen rule selected from new discovery (`R3G_team_top10|quote60`, fallback max-edge NEW KEEP because conservative discovery pass = 0) matches **0 holdout rows** (settled holdout has rest features 13/13, pit 0/13, alt_dist/rank 0/13). One settled game cannot confirm or reject any rule. **CONFIRMED = 0.**

## Candidate filters

Gap = hit − mean real ask (probability points; not ROI). Mid edge is diagnostic (hit − mean mid). Fold stability = folds with n≥15 having the same sign as discovery (F1 2026-08-27..10-17; F2 2026-10-20..11-07; F3 2026-11-10..11-28). Verdict uses the conservative gate: BH q≤0.10 on p_cons (max game-cluster, date-cluster, binomial) + Bonferroni α=0.05/450 + fold_ok; no new variant passes, so all new rows are NOT CONFIRMED. Holdout n=0 for all rows (official extract has no ≥12-28 rows); supplemental one-game scoring is separate. No synthetic-ask rows; no ROI or EDGE=True claims.

| Sport | Rule (keep / avoid) | Discovery n | Discovery hit | Discovery price (ask) | Gap vs ask | Mid edge | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | **KEEP** `team_ranked_top10 + quote60` (`R3G_team_top10\|quote60`; both sides, Spread/ML) | 134 | 99.25% | 89.46% | **+9.80pp** | +10.38pp | 3/3 (+10.8 / +10.5 / +8.5) | 0 / — / — | NOT CONFIRMED (conservative BH/Bonf fail; no holdout) |
| NCAAF | **KEEP** `rest_team_10_12` (team off 10–12 day layoff) | 187 | 97.86% | 89.39% | **+8.47pp** | +9.09pp | 3/3 (+8.9 / +7.5 / +10.3) | 0 / — / — | NOT CONFIRMED (conservative fail; no holdout) |
| NCAAF | **KEEP** `dog_ge10 \| quote60` (`R3G_dog_ge10\|quote60`, all side=no) | 552 | 95.83% | 90.79% | +5.04pp | +5.71pp | 2/3 (F2 −3.7) | 0 / — / — | NOT CONFIRMED (conservative fail; folds fail) |
| NCAAF | **KEEP** `rest_team_eq9` | 130 | 94.62% | 89.87% | +4.75pp | +5.90pp | 2/3 (F2 −0.8) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **KEEP** `team_ranked \| quote60` (`R3G_team_ranked\|quote60`) | 261 | 93.87% | 89.15% | +4.72pp | +5.30pp | 3/3 (+3.9 / +8.0 / +3.2) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **KEEP** `rest_diff_eq0 \| dog_big_ge14` (equal rest, big underdog) | 281 | 95.73% | 91.30% | +4.43pp | +5.06pp | 3/3 (+6.0 / +8.7 / +0.5) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **KEEP** `neutral_site` | 104 | 94.23% | 90.12% | +4.12pp | +6.76pp | 2/2 (+4.9 / +1.9) | 0 / — / — | NOT CONFIRMED (only 10 dates) |
| NCAAF | **AVOID** `short_after_loss` (team on ≤6d rest after a loss) | 232 | 78.45% | 89.97% | **−11.53pp** | −10.91pp | 3/3 (−14.3 / −11.2 / −9.4) | 0 / — / — | NOT CONFIRMED (conservative fail; no holdout) |
| NCAAF | **AVOID** `dog_ranked` (ranked team as underdog) | 228 | 78.95% | 90.07% | **−11.13pp** | −10.56pp | 3/3 (−16.1 / −6.5 / −8.9) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `width_ge4 \| side_yes` (ask cost; mid edge −2.82pp) | 902 | 79.93% | 90.86% | **−10.92pp** | −2.82pp | 3/3 (−8.6 / −14.3 / −10.6) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `dow_weeknight \| fav` (Mon–Thu favorite leg) | 105 | 77.14% | 88.01% | **−10.87pp** | −10.31pp | 3/3 (−3.3 / −22.0 / −4.0) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `quote30_exact \| Spread \| side_yes` | 160 | 78.13% | 88.68% | −10.56pp | −9.19pp | 2/3 (F2 +2.4) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `dow_weeknight \| Total \| side_no` | 134 | 80.60% | 89.60% | −9.01pp | −6.10pp | 3/3 (−13.4 / −8.4 / −5.3) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `dow_friday \| pos_home` | 234 | 81.20% | 90.09% | −8.89pp | −8.24pp | 3/3 (−10.7 / −14.2 / −4.6) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `width_ge4 \| Total` (ask cost; mid edge −0.32pp) | 1,550 | 81.94% | 90.57% | −8.63pp | −0.32pp | 3/3 (−8.4 / −8.6 / −8.9) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `road_trip_short` (consecutive road game, ≤6d rest) | 215 | 81.40% | 90.00% | −8.58pp | −7.98pp | 3/3 (−6.0 / −14.4 / −6.1) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `dense_4in21_team` (4 games in 21 days) | 368 | 82.07% | 89.97% | −7.91pp | −7.20pp | 3/3 (−4.2 / −15.9 / −4.9) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `non_fbs_game \| Total` (mid edge −0.53pp) | 1,874 | 82.92% | 90.48% | −7.56pp | −0.53pp | 3/3 (−6.3 / −8.8 / −8.1) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `total_line_k_46_55` (Kalshi Total rung 46–55) | 180 | 81.11% | 88.81% | −7.69pp | −0.78pp | 3/3 (−10.7 / −10.2 / −3.5) | 0 / — / — | NOT CONFIRMED |
| NCAAF | **AVOID** `team_prev_close7` single (prior game ≤7 pts; R2 lead) | 225 | 78.67% | 89.27% | −10.60pp | −7.91pp | 3/3 | 0 / — / — | NOT CONFIRMED (prior 039-R2 lead; no holdout) |

## Red-team of prior NCAAF candidates under new cuts (same discovery data)

| Sport | Prior rule | n | hit | ask | Gap vs ask | p_cons | New-cut robustness (n≥15) | Holdout | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| NCAAF | 039-R2 KEEP `dog_big_ge14\|pos_home` | 113 | 100.00% | 90.93% | +9.07pp | 0.0048 | 13/13 cuts positive; min +6.07pp @ ask≥93 (n=45), max +13.06pp @ ask≤88 (n=36) | 0 / — / — | INCONCLUSIVE (no holdout) |
| NCAAF | 039-R2 KEEP `implied_total_le17\|pos_home` | 124 | 100.00% | 91.06% | +8.94pp | 0.0039 | 14/14 positive; min +5.84pp @ ask≥93 (n=50) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 KEEP `implied_total_le17\|quote60` | 202 | 100.00% | 91.28% | +8.72pp | 0.0020 | 14/14 positive; min +5.87pp @ ask≥93 (n=86) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 KEEP `prev_blowout21\|total_le45` | 144 | 97.92% | 89.92% | +8.00pp | 0.0014 | 17/17 positive; min +3.33pp @ alt_dist=0 (n=18) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 KEEP `dog_big_ge14\|quote60` | 248 | 98.79% | 91.09% | +7.70pp | 0.0015 | 15/15 positive; min +4.50pp @ n_tickers≤4 (n=24) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 KEEP `spread_gap_ge10\|quote60` | 323 | 96.28% | 89.43% | +6.86pp | 0.0103 | 25/25 positive; min +0.83pp @ Mon–Thu (n=29) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 AVOID `prev_close7\|total_ge60` | 144 | 73.61% | 89.60% | −15.99pp | 0.0787 | 20/21 negative; exception team_prev_total≤40 n=17 +8.88pp | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 AVOID `team_prev_close7\|side_yes` | 225 | 78.67% | 89.27% | −10.60pp | 0.0318 | 22/25 negative | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 AVOID `dense_3in14\|pos_home` | 240 | 80.00% | 89.95% | −9.95pp | 0.0600 | 19/23 negative | 0 / — / — | INCONCLUSIVE |
| NCAAF | 039-R2 AVOID `pit_total_ge60` | 529 | 84.31% | 89.51% | −5.20pp | 0.0690 | 23/28 negative | 0 / — / — | INCONCLUSIVE |
| NCAAF | 033-R2/R3 KEEP `Spread+leg_line≤7+side=no+60m+width≤1c` | 298 | 97.99% | 89.35% | +8.64pp | 0.0002 | 15/15 positive; min +3.25pp @ team_prev_total≥65 (n=48) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 033-R3 KEEP `above + pos=away` | 196 | 99.49% | 89.74% | +9.74pp | 0.0006 | 14/14 positive; min +6.33pp @ ask≥93 (n=36) | 0 / — / — | INCONCLUSIVE |
| NCAAF | 035-R3 KEEP `Spread+60m+width≤1c+pos=away` | 870 | 95.17% | 89.71% | +5.46pp | 0.0028 | 24/25 positive; **break** non_fbs_game n=19 −0.32pp | 0 / — / — | INCONCLUSIVE |
| NCAAF | 034-R3 approx rebuild `fav_ranked+fbs` (not exact; score/fair filter differs) | 480 | 91.46% | 88.91% | +2.55pp | 0.3025 | Rebuild weaker than 034-R3 source (100% on 114) | 0 / — / — | NOT CONFIRMED (rebuild differs) |
| NCAAF | 038-R1 KEEP `P4+side=yes+total 66–70` | 127 | 100.00% | 89.94% | +10.06pp | 0.0078 | 15/15 positive | 0 / — / — | INCONCLUSIVE |
| NCAAF | 038-R2 KEEP `homeRanked_awayLeg` | 318 | 94.34% | 90.93% | +3.41pp | 0.2469 | **breaks** in team_prev_total≥65 n=40 −20.62pp | 0 / — / — | NOT CONFIRMED |
| NCAAF | 038 AVOID `tickers_game 5–10` | 3,467 | 83.93% | 90.37% | −6.44pp | 0.0051 | 25/28 negative; exception team_top10 n=18 +11.44pp | 0 / — / — | INCONCLUSIVE |
| NCAAF | Baseline all NCAAF legs | 10,816 | 87.41% | 90.06% | −2.65pp | 0.0035 | — | 0 / — / — | — |

## Descriptive pregame bins (not variants; hit vs mean real ask)

| Block | Bin | n | hit | ask | Gap vs ask | Gap vs mid |
|---|---|---:|---:|---:|---:|---:|
| Team rest | 5d | 88 | 88.64% | 89.98% | −1.34pp | −0.61pp |
| Team rest | 6d | 399 | 85.21% | 89.81% | −4.60pp | −3.97pp |
| Team rest | 7d | 4,590 | 88.21% | 90.11% | −1.89pp | +0.45pp |
| Team rest | 8–9d | 391 | 92.58% | 89.77% | +2.81pp | +4.18pp |
| Team rest | 10–12d | 187 | 97.86% | 89.39% | **+8.47pp** | +9.09pp |
| Team rest | 13d | 37 | 94.59% | 89.86% | +4.73pp | +5.46pp |
| Team rest | ≥14d | 690 | 85.07% | 90.08% | −5.01pp | −2.77pp |
| ET day | Mon–Thu | 717 | 86.33% | 89.63% | −3.30pp | −1.60pp |
| ET day | Fri | 688 | 86.05% | 89.90% | −3.86pp | −3.14pp |
| ET day | Sat | 9,406 | 87.58% | 90.11% | −2.52pp | +0.31pp |
| ET kickoff | ≤12h | 2,145 | 89.09% | 90.02% | −0.93pp | +1.60pp |
| ET kickoff | 13–17h | 4,802 | 85.88% | 90.28% | −4.40pp | −0.79pp |
| ET kickoff | 18–19h | 2,577 | 89.60% | 89.81% | −0.21pp | +1.39pp |
| ET kickoff | ≥20h | 1,292 | 85.91% | 89.83% | −3.91pp | −2.78pp |
| alt_dist | 0 (max rung) | 2,305 | 88.76% | 91.37% | −2.61pp | +0.76pp |
| alt_dist | 2–3 | 1,100 | 88.36% | 89.68% | −1.31pp | −0.61pp |
| alt_dist | 7+ | 5,271 | 86.59% | 89.92% | −3.33pp | −0.65pp |
| Quote time | ≤15m | 310 | 90.65% | 89.89% | +0.76pp | +1.69pp |
| Quote time | 30m | 3,127 | 86.63% | 89.94% | −3.31pp | −2.03pp |
| Quote time | 60m | 6,798 | 87.72% | 90.04% | −2.33pp | +0.77pp |
| Quote time | ≥120m | 263 | 85.55% | 92.23% | −6.68pp | +3.46pp |
| Week | 3–4 | 221 | 93.21% | 90.26% | +2.95pp | +5.17pp |
| Week | 9–10 | 2,480 | 85.93% | 90.05% | −4.12pp | −1.27pp |
| Week | 11+ | 3,093 | 88.10% | 90.05% | −1.94pp | +0.54pp |

## Holdout scoring (frozen rule, scored once)

- Official NCAAF Kalshi extract: **0 rows ≥ 2026-12-28** (max 2026-11-28). `real_distinct_legs` cfb: **68 rows, 0 holdout / ≥12-28**; 80–95 band n=52 hit 84.62% vs price 89.67% (−5.06pp, 4 dates).
- Supplemental export (UTC converted to America/New_York ET): **24 NCAAF rows ≥ 2026-12-28 ET**; slate dates 2026-12-29 and 2026-12-30; game tokens HOU-ORE, PSU-UK, LOU-AUB; **13 settled rows, all one game HOU-ORE on 2026-12-29 ET: 13/13 hit, mean fill 0.8823**; 11 rows on 2026-12-30 unfinalized. Settled feature coverage: rest 13/13, pit pregame spread/total 0/13, Kalshi ladder/rank/calendar fields 0/13.
- Frozen rule (`R3G_team_top10|quote60`, selected by fallback max edge among NEW KEEP because conservative discovery pass = 0): **evaluable holdout n = 0** (rank field absent from export). Scored once; no tuning. One settled game cannot confirm or reject any rule. **CONFIRMED = 0.**

## Variant count and artifacts

- **Prior NCAAF variants read/considered:** **9,601** = 7,366 through 038-R2b (from 039-R2 report) + later R3 NCAAF passes (033-R3 789, 034-R3 39, 035-R3 418, 036-R3 54, 037-R3 350) + 039-R2 585.
- **New variants this pass:** **649 defined** (sched 30, rest2 32, prior2 25, role2 24, ladder 32, grid2 410, cross2 64, triple2 32) → **550 unique new** (19 internal duplicate masks + **80 masks identical to prior 039-R2 masks** removed) → **450 evaluable** (n≥100, dates≥10) = grid2 294 + ladder 31 + sched 28 + prior2 25 + rest2 24 + cross2 18 + role2 17 + triple2 13. **0 discovery pass** (conservative p_cons), 0 BH q≤0.10, 0 Bonferroni-new, 0 Bonferroni-combined; 177 fold-ok. Total considered: **649 new + 9,601 prior = 10,250**.
- **Artifacts (all under `research/freebuff_runs/00_FBQ-GB200-039-R2_refill3_ncaaf_G_minu_work/`):** `gb200_039_r2_refill3.py`, `ledger_new_039R3_NCAAF.csv`, `ledger_new_039R3_NCAAF_evaluable.csv`, `redteam_039R3_NCAAF.csv`, `top_diag_039R3.csv`, `descriptive_bins_039R3.csv`, `summary_039R3_NCAAF.json`, `frozen_rule_039R3.json`, `holdout_score_039R3.json`, `multiple_testing_ledger_039R3.jsonl`, `run.log`, `run.err`. No raw prediction CSV/parquet dumps were created (nothing to clean up).

## Guardrails / limitations

- **NCAAF only; no pooling.** Uses real observed Kalshi asks only; no `translated_main_fair` synthetic-ask rows; no taker/maker ROI, EDGE=True, or maker fill simulation claimed (no ROI/EDGE claim is made).
- **Read-only inputs only; no SQLite opened, no DB writes, no live models/recorders/:8787, no credentials, no git commit/push, no bets/orders.**
- **ET dates:** schedule joins use America/New_York conversion; supplemental export holdout dates converted UTC→ET before filtering (no UTC `[:10]` slicing).
- **Coverage constraints:** NCAAF Kalshi extract has **no player props** (minutes/role unmeasurable), no live rows, no protected flag; `fs_parlay_legs` and live-state extracts have no NCAAF rows. Pregame pit spread/total exists for **61.2% of legs** (670/1,306 games); rest features cover all but season openers (10,712/10,816 legs); calendar/kickoff/week cover 100% of legs. `real_distinct_legs` cfb is only n=68 (52 in band, 4 dates) and has null rest/b2b fields.
- **Joins:** schedule mapping inherited from 038-R1 with 9 known wrong fuzzy matches corrected; remaining FCS fuzzy matches could add minor noise to rest features, but pit-matched FBS games are cleaner (670 games / 6,622 legs).
- **Single NCAAF season (2026)**; Kalshi 85–95c asks only (no 80–85c rows); no official NCAAF holdout rows exist, so no filter can be CONFIRMED yet. Collect official post-2026-12-28 NCAAF rows before promoting any KEEP/AVOID. `team_top10|quote60` is concentrated (top team share 26.1%; top date share 16.4%) and `rest_team_10_12` is mostly side=no Spread — treat both as leads only.
- **Compute:** single local lightweight pass (~10.8k rows, <512 MB RAM); no heavy offload needed; no shared input parquets modified.
