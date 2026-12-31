# 00_FBQ-GB200-007-R3 — NBA G_minutes_rest: refill pass 3 (R3)

**Lane:** G_minutes_rest (NBA only) · **Pass:** refill pass 3 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB/API calls, no git push.**

## Summary

- **Scope & data:** NBA only (`sport == "nba"`), real Kalshi ticket legs in the 80–95% band (`0.80 <= price < 0.95`). Discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 slate dates** (folds F1/F2/F3 = 1,279/1,177/1,752). Holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**, scored once after freezing. Independent quote universe: `kalshi_legs_85_95.csv.gz` NBA **13,615 quotes / 393 games / 55 dates** (Oct 21–Dec 26 2026; no holdout rows); team-feature subset **7,249 quotes**, of which **7,218 are December** (team field is absent in Oct/Nov). Multi-season synthetic descriptive: `fs_parlay_legs.parquet` NBA **224,180** eligible rows.
- **Variant count:** **139 new non-empty real-leg discovery variants** (165 defined; 26 skipped: **22 exact-mask repeats** of pass1/R2/refill2/refill3 builders or supervisor sweep cells, **3 internal duplicates**, **1 duplicate rule name**) across **6 families** (45 interaction, 28 schedule, 20 market/side, 19 role, 14 blowout, 13 market-gap). **BH q=0.10 passes: 0** (smallest BH q = **0.860**); **Bonferroni (alpha = 0.05/139 = 0.00036) passes: 0**; fold-stable: **23/139**. Supporting/replication: **39** Kalshi quote-universe variants (42 defined; 3 skipped → 0 BH, 10 fold-stable), **23** FS descriptive synthetic-only variants (1 duplicate skipped; 18 BH-pass *within the descriptive family only*; no edge/ROI claim), **1** real-vig baseline row, **92** real-leg red-team diagnostics, **65** Kalshi red-team rows, **19** post-game blowout diagnostic rows. Frozen holdout evaluations: **36 rules** (15 candidates + 21 references), scored once; **holdout BH passes: 0/36**. Combined R3 multiple-testing ledger: **414 rows**.
- **No new candidate is CONFIRMED on holdout.** Of the 15 frozen discovery candidates: **CONFIRMED = 0, NOT CONFIRMED = 5, INCONCLUSIVE = 10**. References: 0 CONFIRMED / 11 NOT CONFIRMED / 10 INCONCLUSIVE. No discovery variant passed BH/Bonferroni, so under the pre-declared verdict rule no candidate can be CONFIRMED. **Holdout disclosure:** this is the **5th lane look** at the Dec 28–29 holdout (GB200-007, R2, refill2, refill3, then R3); candidates were frozen (SHA-256 `b46627b42ca354af897838bdc62454f1b2309233bef3ef233db16f905ab36b20`) before this stream's single holdout scoring pass.
- **Baseline (80–95% band):** discovery hit **88.19%** vs price **88.52%** (edge **−0.33c**, p_cons=0.570); holdout hit **92.08%** vs **90.27%** (edge **+1.82c**, p_cons=0.587, 10 games). The band remains approximately fairly priced.
- **New R3 discovery signals — all fail multiplicity and/or holdout:**
  - **Unstable-role fine cells (NEW, dominant pattern):** `start_rate in (0.2,0.4]` was **79.07%** vs **88.72%** (**−9.65c**, n=172, 69 games, p_cons=0.0083, BH q=0.860, **not fold-stable**: F1 −16.16c, F2 −0.15c, F3 −12.35c); `start_sometimes & |l5−season|>=5` **−9.52c** (n=133, p=0.024, F1 −0.11c → not fold-stable); `start_sometimes & l5>=25 (strict)` **−6.07c** (n=273, p=0.024, 3/3 folds: −2.78/−6.37/−7.46c); `start_sometimes & three_in_five` **−5.04c** (n=360, p=0.030, 3/3 folds: −0.71/−3.75/−7.38c); `start_sometimes & rest_days>=4` **−9.68c** (n=68, p=0.089, 3/3 folds); `lead_h<1 & start_sometimes` **−4.12c** (n=226, p=0.109, 3/3 folds). Holdout: `start_sometimes & l5>=25` reversed (+3.19c, n=16, 5 games → NOT CONFIRMED); `start_sometimes & three_in_five` repeated the negative direction (−5.14c, n=7, 3 games → INCONCLUSIVE); `start_sometimes & rest_days>=4` had 0 holdout legs → INCONCLUSIVE.
  - **Multi-window role shape (NEW):** `monotone rise (l5>l10>season)` **−2.14c** (n=1,632, 183 games, p=0.031, 3/3 folds: −0.73/−2.00/−3.11c) → holdout **+4.42c** (n=60, 9 games) → **NOT CONFIRMED**. `monotone decline (l5<l10<season)` as an atom was +1.46c (n=210, 60 games, p=0.606, not fold-stable); `min_accel (l5−l10)>=1` **−2.67c** (n=1,283, p=0.053, not fold-stable).
  - **Blowout/spread cells (NEW):** `abs_spread <= 1` **+8.86c** (n=49, 6 games, p=0.039, not fold-stable; only one fold has rows); `abs_spread <=3 & three_in_four` **+4.70c** (n=202, p=0.056, 3/3 folds: +5.63/+10.51/+2.78c) → holdout n=23 but **1 game**, −16.26c → **INCONCLUSIVE** (matches earlier `abs_spread<=4 & three_in_four` reversal). `abs_spread >=9 & rest3+` +2.65c (n=178, fold-stable, p=0.35); `abs_spread >=15` +2.27c (n=73, p=0.70).
  - **New schedule/load/venue atoms are near null:** `b2b_long` (b2b after 3+ days rest) +2.32c (n=282, p=0.32); `b2b_short` (b2b after 2 days rest; equals 3-in-4 & b2b) −2.23c (n=354, p=0.37); `rest_days>=5` −0.41c (n=80, 8 games); `next_gap>=3` +1.00c (n=1,048, p=0.33); `tz_cross3` +1.62c (n=204, p=0.58); `venue_altitude` −1.59c (n=153, p=0.54); `slate_n_games>=10` −0.22c (n=2,664); `slate_n_games<=4` −0.37c (n=270); `away_streak>=4` **−4.41c** (n=212, p=0.116, 3/3 folds; holdout 0 legs); `gp_season<=10` +3.28c (n=308, p=0.083) but early season lives only in Fold 1 (date/load confound, not usable as a fold-stable rule).
- **Red-team of earlier candidates (92 discovery diagnostics):** the pass2/refill2/refill3 role-risk patterns keep their sign and are not one-game/one-player artifacts (**LOGO/LODO worst −5.13c/−5.34c for `start_sometimes`; worst player-removal −5.09c across 178 players; worst team-removal −5.43c across 30 teams; complement +0.12c ns**), but they remain **December-heavy** (Oct −1.91c n=33, Nov −1.59c n=66, Dec −5.37c n=486) and **fail BH**. The exact start-rate profile shows the effect is concentrated in `start_rate ~0.3–0.5` (`0.3` −6.31c, `0.4` −15.17c p=0.0047, `0.5` −6.28c; `0.0` +1.01c, `0.6` +5.71c, `0.9` +4.34c), not monotone across all role values. `min_trend_l10>=3 & b2b` remains **threshold-fragile** (cut >=2: −0.74c; >=4: +6.21c; >=5: +4.56c n=16; alternate `l5−season>=3 & b2b`: −2.29c) and its holdout replication (+10.25c, n=12, 3 games) is NOT CONFIRMED. `side=no & three_in_four` reversed on holdout (−1.79c, n=33) → NOT CONFIRMED; `lead_h>=6 & density_diff<=-1` replicated direction on holdout (+7.11c, n=35, 5 games) but fails discovery BH (q=0.898) → NOT CONFIRMED; `P8590 & three_in_four & l5<25` (+8.65c discovery, 3/3 folds) had n=4 holdout → INCONCLUSIVE.
- **Kalshi independent quote universe (39 new variants, 0 BH, 10 fold-stable):** baseline −1.17pp vs ask / −0.14pp vs mid. Strongest new cells: `K: first_road_game` **−2.60pp vs ask / −1.51pp mid** (n=1,830, 60 games, p=0.014); `K: et_hour>=22` **−3.08pp / −2.09pp** (n=900, p=0.051); `K: slate_n_games>=10` −1.48pp (n=4,107, p=0.055); `K: et_hour>=22 & props` −3.14pp / −2.07pp (n=754, p=0.063); `K: b2b_short` **−3.39pp / −2.22pp** (n=516, fold-stable); `K: opp_g7>=4` −1.19pp (n=3,422, fold-stable); `K: rest_disadv2 & three_in_four` −4.60pp (n=154, fold-stable); `K: three_in_four & away_streak_ge2` −2.63pp (n=302); `K: away_streak>=4 & props` **+2.31pp / +3.37pp** (n=291, fold-stable keep-direction). **Caveat:** all team/schedule fields in the Kalshi extract are populated almost only in December (7,218/7,249), so these new cells are December-only slices and cannot be tested across months (Oct+Nov n≈0). Kalshi red-team LOGO/LODO keep sign but no BH pass; complements sit at baseline (−1.1pp). Caution only, not a filter.
- **FS multi-season synthetic descriptive (23 new variants; fair==ask zero-vig; NO edge/ROI claims):** baseline hit 86.94% vs synthetic fair 87.69%. 18/23 pass BH *within the descriptive family only*. Strongest 3/3-season cells: `f_prior_miss>=0.25 & f_travel>=500` **−4.43pp** (n=11,115), `f_prior_miss>=0.25 & f_min_mean<25` **−4.38pp** (n=14,494), `f_prior_miss>=0.25 & f_three_in_four==1` **−4.12pp** (n=7,836), `f_prior_miss>=0.25 & f_pace>=102` −4.09pp, `f_prior_miss>=0.25 & f_min_mean>=30` −3.48pp, `f_tz<=-1 & f_three_in_four==1` −3.40pp, `f_prior_over<=0.35 & f_pct_min24<0.5` −2.40pp, `f_prior_over<=0.35 & f_three_in_four==1` −2.05pp. **Caveat:** `f_blowout_rate>=0.4 & f_b2b==1` (−15.77pp, n=177) has only **1 valid season** and a degenerate cluster p-value (8e-124); do not promote. `f_rest_days==1 & f_min_mean>=30` is +0.65pp (3/3 seasons) in the opposite (keep) direction. **Real-vig baseline** unchanged: 206 rows, hit 77.67% vs ask 82.71% (−5.04pp), too narrow to validate.
- **Post-game blowout diagnostic (not a pregame filter):** across 3,626 discovery legs with box-score data, blowout rate is 24.4% overall; low-role segments play in more blowouts (`start_rate in (0.2,0.4]` 33.1% and 71.9% hit inside blowouts; `start_sometimes & l5>=25` 26.7%; `start_sometimes & three_in_five` 26.9%; `gp_season<=10` 36.7%) while `slate_n_games<=4` is 4.8% and `b2b_long` 15.0%. Blowouts still hurt props (86.23% hit in-blowout vs 88.72% outside; all-leg mean actual minutes 29.2). `rest_days>=5` shows a high 55.0% blowout rate but n=80/8 games — not usable. Pregame spread remains a poor blowout proxy.

## Table of candidate filters (frozen before holdout; scored once)

**Sport: NBA only. Verdict rule:** INCONCLUSIVE if holdout n<10 or games<3; else CONFIRMED only if discovery BH q<=0.10 pass AND fold-stable AND same sign with |holdout edge|>=0.5c; otherwise NOT CONFIRMED.

| Sport | Dir | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge | Fold stability (F1 / F2 / F3) | Holdout n | Holdout hit | Holdout price | Holdout edge | Verdict |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| NBA | avoid | `start_sometimes & l5>=25 (strict)` | 273 | 82.78% | 88.85% | −6.07c | 3/3 same sign (F1 −2.78c / F2 −6.37c / F3 −7.46c) | 16 | 93.75% | 90.56% | +3.19c | **NOT CONFIRMED** |
| NBA | avoid | `start_sometimes & three_in_five` | 360 | 83.61% | 88.65% | −5.04c | 3/3 same sign (−0.71c / −3.75c / −7.38c) | 7 | 85.71% | 90.86% | −5.14c | **INCONCLUSIVE** |
| NBA | avoid | `monotone rise (l5>l10>season)` | 1,632 | 86.64% | 88.78% | −2.14c | 3/3 same sign (−0.73c / −2.00c / −3.11c) | 60 | 95.00% | 90.58% | +4.42c | **NOT CONFIRMED** |
| NBA | keep | `abs_spread <=3 & three_in_four` | 202 | 93.56% | 88.87% | +4.70c | 3/3 same sign (+5.63c / +10.51c / +2.78c) | 23 | 73.91% | 90.17% | −16.26c | **INCONCLUSIVE** (1 game) |
| NBA | avoid | `start_sometimes & rest_days>=4` | 68 | 79.41% | 89.09% | −9.68c | 3/3 same sign (−20.67c / −4.31c / −28.20c) | 0 | n/a | n/a | n/a | **INCONCLUSIVE** |
| NBA | avoid | `lead_h<1 & start_sometimes` | 226 | 84.96% | 89.08% | −4.12c | 3/3 same sign (−0.63c / −4.68c / −6.20c) | 1 | 100.00% | 91.00% | +9.00c | **INCONCLUSIVE** |
| NBA | avoid | `away_streak>=4` | 212 | 83.96% | 88.37% | −4.41c | 3/3 same sign (−5.71c / −2.58c / −4.24c) | 0 | n/a | n/a | n/a | **INCONCLUSIVE** |
| NBA | avoid | `start_sometimes & l5<25 (strict)` | 312 | 84.94% | 88.54% | −3.60c | 3/3 same sign (−1.53c / −1.32c / −7.26c) | 7 | 100.00% | 90.29% | +9.71c | **INCONCLUSIVE** |
| NBA | avoid | `start_rate == 0.8` | 109 | 83.49% | 88.70% | −5.21c | 3/3 same sign (−6.50c / −3.77c / −5.63c) | 3 | 100.00% | 92.33% | +7.67c | **INCONCLUSIVE** |
| NBA | avoid | `side=no & next_short` | 215 | 84.65% | 88.64% | −3.99c | 3/3 same sign (−5.35c / −5.88c / −2.14c) | 2 | 100.00% | 87.50% | +12.50c | **INCONCLUSIVE** |
| NBA | keep | `min_accel<=-1 & three_in_four` | 140 | 92.86% | 88.94% | +3.92c | 3/3 same sign (+5.07c / +10.81c / +1.35c) | 14 | 92.86% | 91.07% | +1.79c | **NOT CONFIRMED** |
| NBA | avoid | `tz_east2 (2+ zones east)` | 244 | 86.48% | 89.33% | −2.86c | 3/3 same sign (−0.58c / −2.17c / −6.57c) | 8 | 100.00% | 91.00% | +9.00c | **INCONCLUSIVE** |
| NBA | avoid | `l5<25 & next_gap>=3` | 210 | 85.24% | 88.52% | −3.29c | 3/3 same sign (−8.21c / −1.88c / −0.95c) | 10 | 100.00% | 89.90% | +10.10c | **NOT CONFIRMED** |
| NBA | avoid | `abs_spread >=12 & start_sometimes` | 46 | 82.61% | 88.63% | −6.02c | 3/3 same sign (−4.22c / −8.29c / −3.86c) | 6 | 100.00% | 91.33% | +8.67c | **INCONCLUSIVE** |
| NBA | avoid | `alt_spread & rest2` | 50 | 82.00% | 89.42% | −7.42c | 2/2 valid folds same sign (−5.67c / n=2 / −8.60c) | 30 | 93.33% | 89.97% | +3.37c | **NOT CONFIRMED** |

Candidate verdict counts: **CONFIRMED = 0, NOT CONFIRMED = 5, INCONCLUSIVE = 10**. No candidate passed discovery BH q=0.10 (smallest BH q=0.860), so none can be CONFIRMED under the pre-declared rule.

### Reference rules scored in the same single holdout pass

| Reference | Rule | Discovery n / hit / price | Discovery edge | Holdout n / games / hit / price | Holdout edge | Verdict |
|---|---|---:|---:|---:|---:|---|
| band_80_85 | `price 0.80-0.85` | 786 / 80.15% / 82.26% | −2.11c | 7 / 4 / 100.00% / 82.29% | +17.71c | INCONCLUSIVE |
| band_85_90 | `price 0.85-0.90` | 1,430 / 87.41% / 87.15% | +0.26c | 70 / 10 / 88.57% / 87.47% | +1.10c | NOT CONFIRMED |
| band_90_95 | `price 0.90-0.95` | 1,992 / 91.92% / 91.98% | −0.06c | 163 / 10 / 93.25% / 91.81% | +1.44c | NOT CONFIRMED |
| r2_start_strict | `R2: start_rate in (0,0.5] strict` | 585 / 83.93% / 88.68% | −4.75c | 23 / 7 / 95.65% / 90.48% | +5.17c | NOT CONFIRMED |
| r2_p8085_home_ss | `R2: P08085 & home & start_sometimes` | 57 / 59.65% / 82.33% | −22.68c | 0 / 0 / — | — | INCONCLUSIVE |
| r2_p8085_ss_rest2 | `R2: P08085 & start_sometimes & rest2` | 58 / 62.07% / 82.21% | −20.14c | 0 / 0 / — | — | INCONCLUSIVE |
| r2_props_ss_rest3p | `R2: props & start_sometimes & rest3+` | 160 / 79.38% / 88.87% | −9.49c | 2 / 2 / 100.00% / 90.50% | +9.50c | INCONCLUSIVE |
| r2_rdf_ss | `R2: rest_diff>=1 & start_sometimes` | 117 / 79.49% / 89.42% | −9.93c | 5 / 3 / 100.00% / 90.80% | +9.20c | INCONCLUSIVE |
| r2_abs4_ss | `R2: abs_spread<=4 & start_sometimes` | 229 / 81.66% / 88.59% | −6.93c | 3 / 1 / 100.00% / 90.33% | +9.67c | INCONCLUSIVE |
| r2_abs4_t34 | `R2: abs_spread<=4 & three_in_four` | 292 / 92.47% / 88.43% | +4.03c | 23 / 1 / 73.91% / 90.17% | −16.26c | INCONCLUSIVE |
| r2_tr10p_b2b | `R2: min_trend_l10>=3 & b2b` | 116 / 93.97% / 88.95% | +5.02c | 12 / 3 / 100.00% / 89.75% | +10.25c | NOT CONFIRMED |
| r3_ss_late_et | `R3: start_sometimes & late_et` | 176 / 78.98% / 88.52% | −9.54c | 3 / 1 / 100.00% / 91.00% | +9.00c | INCONCLUSIVE |
| r3_side_no_t34 | `R3: side=no & three_in_four` | 418 / 93.30% / 89.05% | +4.25c | 33 / 6 / 87.88% / 89.67% | −1.79c | NOT CONFIRMED |
| r3_p8590_t34_l5 | `R3: P8590 & three_in_four & l5<25` | 77 / 96.10% / 87.45% | +8.65c | 4 / 3 / 100.00% / 86.50% | +13.50c | INCONCLUSIVE |
| r3_lead6_dens | `R3: lead_h>=6 & density_diff<=-1` | 74 / 93.24% / 86.53% | +6.72c | 35 / 5 / 97.14% / 90.03% | +7.11c | NOT CONFIRMED |
| b2b | `b2b (provided)` | 636 / 88.36% / 88.58% | −0.21c | 56 / 3 / 87.50% / 90.09% | −2.59c | NOT CONFIRMED |
| rest3p | `rest_days >= 3` | 1,107 / 87.35% / 88.71% | −1.35c | 29 / 3 / 89.66% / 90.07% | −0.41c | NOT CONFIRMED |
| three_in_four | `three_in_four` | 954 / 89.62% / 88.38% | +1.25c | 100 / 6 / 87.00% / 90.21% | −3.21c | NOT CONFIRMED |
| l5_lt25 | `base_l5_min < 25` | 771 / 88.07% / 88.72% | −0.65c | 26 / 9 / 100.00% / 90.15% | +9.85c | NOT CONFIRMED |
| props | `all props` | 3,628 / 88.12% / 88.78% | −0.66c | 138 / 10 / 93.48% / 90.62% | +2.86c | NOT CONFIRMED |
| sweep_rest_b2b_ss | `sweep: rest_b=b2b\|start_b=sometimes` | 101 / 86.14% / 88.89% | −2.75c | 2 / 1 / 100.00% / 89.00% | +11.00c | INCONCLUSIVE |

Holdout BH q=0.10 passes: **0/36**. Verdict counts: overall 20 INCONCLUSIVE / 16 NOT CONFIRMED; candidate 10 INCONCLUSIVE / 5 NOT CONFIRMED; reference 10 INCONCLUSIVE / 11 NOT CONFIRMED.

## Discovery leaderboard (top 20 of 139 formal new variants; 0 BH, 0 Bonferroni, 23 fold-stable)

| ID | Family | Rule | n | Games | Hit | Price | Edge | p_cons | BH q | Fold-stable |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| R5D030 | role_new_r5 | `start_rate in (0.2,0.4]` | 172 | 69 | 79.07% | 88.72% | −9.65c | 0.0083 | 0.860 | no |
| R5D060 | interaction_new_r5 | `start_sometimes & \|l5-season\|>=5` | 133 | 51 | 78.95% | 88.47% | −9.52c | 0.0241 | 0.860 | no |
| R5D058 | interaction_new_r5 | `start_sometimes & l5>=25 (strict)` | 273 | 90 | 82.78% | 88.85% | −6.07c | 0.0242 | 0.860 | yes |
| R5D048 | interaction_new_r5 | `start_sometimes & three_in_five` | 360 | 96 | 83.61% | 88.65% | −5.04c | 0.0297 | 0.860 | yes |
| R5D045 | role_new_r5 | `monotone rise (l5>l10>season)` | 1,632 | 183 | 86.64% | 88.78% | −2.14c | 0.0309 | 0.860 | yes |
| R5D113 | blowout_new_r5 | `abs_spread <= 1` | 49 | 6 | 97.96% | 89.10% | +8.86c | 0.0393 | 0.898 | no |
| R5D041 | role_new_r5 | `min_accel (l5-l10) >= 1` | 1,283 | 204 | 85.81% | 88.48% | −2.67c | 0.0528 | 0.898 | no |
| R5D116 | blowout_new_r5 | `abs_spread <=3 & three_in_four` | 202 | 15 | 93.56% | 88.87% | +4.70c | 0.0559 | 0.898 | yes |
| R5D023 | schedule_new_r5 | `gp_season<=10 (early-season load)` | 308 | 63 | 90.91% | 87.63% | +3.28c | 0.0834 | 0.898 | no |
| R5D052 | interaction_new_r5 | `start_sometimes & rest_days>=4` | 68 | 23 | 79.41% | 89.09% | −9.68c | 0.0887 | 0.898 | yes |
| R5D120 | blowout_new_r5 | `abs_spread >=9 & b2b_short` | 119 | 10 | 79.83% | 88.07% | −8.24c | 0.0908 | 0.898 | no |
| R5D014 | schedule_new_r5 | `first_road_game (first away game after home)` | 942 | 110 | 87.05% | 88.93% | −1.88c | 0.1049 | 0.898 | no |
| R5D128 | market_gap_new_r5 | `lead_h<1 & start_sometimes` | 226 | 71 | 84.96% | 89.08% | −4.12c | 0.1088 | 0.898 | yes |
| R5D009 | schedule_new_r5 | `away_streak>=4` | 212 | 30 | 83.96% | 88.37% | −4.41c | 0.1162 | 0.898 | yes |
| R5D057 | interaction_new_r5 | `start_sometimes & l5<25 (strict)` | 312 | 106 | 84.94% | 88.54% | −3.60c | 0.1310 | 0.898 | yes |
| R5D084 | interaction_new_r5 | `P9295 & start_sometimes` | 167 | 83 | 89.82% | 93.01% | −3.19c | 0.1442 | 0.898 | no |
| R5D046 | role_new_r5 | `start_always(>=0.9) & three_in_four` | 531 | 70 | 91.15% | 88.77% | +2.38c | 0.1513 | 0.898 | no |
| R5D024 | schedule_new_r5 | `gp_season>=25 (late-season load)` | 2,451 | 94 | 87.56% | 88.74% | −1.18c | 0.1540 | 0.898 | no |
| R5D068 | interaction_new_r5 | `l5<25 & b2b_short` | 70 | 13 | 77.14% | 87.80% | −10.66c | 0.1569 | 0.898 | no |
| R5D133 | market_gap_new_r5 | `lead_h>=6 & start_sometimes` | 50 | 18 | 76.00% | 85.42% | −9.42c | 0.1621 | 0.898 | no |

All 139 discovery rows are in `discovery_ledger.csv`; every row is in the combined multiple-testing ledger. Family counts: interaction_new_r5=45, schedule_new_r5=28, market_side_new_r5=20, role_new_r5=19, blowout_new_r5=14, market_gap_new_r5=13. The 23 fold-stable set includes (n>=50): `start_sometimes & l5>=25` −6.07c, `start_sometimes & three_in_five` −5.04c, `monotone rise` −2.14c, `abs_spread<=3 & three_in_four` +4.70c, `start_sometimes & rest_days>=4` −9.68c, `lead_h<1 & start_sometimes` −4.12c, `away_streak>=4` −4.41c, `start_sometimes & l5<25` −3.60c, `start_rate==0.8` −5.21c, `side=no & next_short` −3.99c, `min_accel<=-1 & three_in_four` +3.92c, `tz_east2` −2.86c, `l5<25 & next_gap>=3` −3.29c, `base_l10_min<20` −2.85c, `abs_spread>=9 & rest3+` +2.65c, `min_swing_l10>=3 & b2b` +3.00c, `monotone decline & three_in_four` +5.27c (n=51).

## Red-team of earlier signals (discovery robustness — diagnostics, not in BH family)

**Exact start-rate profile (rounded 0.1):** 0.0 +1.01c (n=280, p=0.70); 0.1 −1.74c (n=214); 0.2 −2.52c (n=134); 0.3 −6.31c (n=101); **0.4 −15.17c (n=65, p=0.0047, fold-stable)**; 0.5 −6.28c (n=71); 0.6 +5.71c (n=41); 0.7 +2.39c (n=92); 0.8 −5.23c (n=115); 0.9 +4.34c (n=107); 1.0 −0.10c (n=2,406). The avoid is concentrated in ~0.3–0.5, not all values.

**`start_sometimes` strata (n=585, edge −4.75c, p=0.0092, 3/3 folds, LOGO −5.13c, LODO −5.34c, top date share 13.5%):** l5<20 −7.19c (n=88); 20–25 −2.19c; 25–30 −5.61c; >=30 −7.41c; base_n<=15 +2.01c (ns) vs >15 −5.70c (p=0.0046); dnp>=1 +3.81c (ns) vs dnp==0 −5.23c (p=0.0058); price 80–85 −18.31c (n=97, p=0.0022), 85–90 −1.44c, 90–95 −2.53c; home −5.81c, away −3.29c; prop_pts −8.22c (p=0.051), prop_ast −6.03c, prop_reb −2.95c, prop_3pt −1.73c; Oct −1.91c (n=33), Nov −1.59c (n=66), **Dec −5.37c (n=486, p=0.0086)**; complement (not sometimes) +0.12c (n=3,041, p=0.86). Player LOO: 178 players, top-5 share 15.0%, worst removal Max Strus −5.09c; team LOO 30 teams, worst DAL −5.43c. Prior triples unchanged: `P8085 & home & start_sometimes` −22.68c (n=57, p=0.0017, LOGO −24.16c/LODO −25.72c, top date 21.1%), `P8085 & start_sometimes & rest2` −20.14c (n=58), `props & start_sometimes & rest3+` −9.49c (n=160), `rest_diff>=1 & start_sometimes` −9.93c (n=117), `start_sometimes & late_et` −9.54c (n=176, LOGO −10.5c/LODO −10.9c).

**`min_trend_l10>=3 & b2b` (keep direction):** base +5.02c (n=116, p=0.101, 3/3 folds, LOGO +7.23c/LODO +6.34c, top date 30.2%). Thresholds: >=2 −0.74c (n=224), >=3 +5.02c, >=4 +6.21c (n=47), >=5 +4.56c (n=16); alternate `l5−season>=3` −2.29c (n=208), `l5−season>=5` −5.68c (n=69). By month Oct+Nov +11.13c (n=8) / Dec +4.56c (n=108); by price 80–85 −5.46c (n=13), 85–90 +8.54c (n=41), 90–95 +4.89c (n=62); props +5.02c (=all, n=116 because b2b only on props); complement `not b2b` −0.97c (n=711). **Fragile; NOT CONFIRMED.**

**`side=no & three_in_four` (refill3):** base +4.25c (n=418, p=0.0054, 3/3 folds, LOGO +5.03c/LODO +5.53c, top date 39.2%); Dec +4.45c (p=0.019), Oct+Nov +2.49c (n=43 ns); 85–90 +5.90c (p=0.019), 90–95 +3.53c (p=0.068), 80–85 +1.73c ns; `side=yes & three_in_four` −1.09c (n=536 ns); by mtype2 spread +0.52c (n=23), alt_spread +1.14c (n=28), team_total +13.58c (n=12); holdout reversed → NOT CONFIRMED.

**`lead_h>=6 & density_diff<=-1` (refill3):** base +6.72c (n=74, p=0.122, 3/3 folds, LOGO +8.01c/LODO +9.84c); lead>=3 +1.06c (n=271 ns), lead>=12 +6.00c (n=21); density<=-2 −5.20c (n=5); Oct+Nov +8.53c (n=30) / Dec +5.48c (n=44); complement −2.48c (n=382 ns). Holds direction on holdout (+7.11c, n=35, 5 games) but fails discovery BH → NOT CONFIRMED.

**`P8590 & three_in_four & l5<25` (refill3):** +8.65c (n=77, p=0.0157, 3/3 folds, LOGO +9.91c/LODO +10.48c, top date 35.1%); l5<28 cut +5.17c (n=133, p=0.089); Oct+Nov +12.69c (n=13) / Dec +7.83c (n=64); holdout n=4 → INCONCLUSIVE.

**New-feature profiles (discovery atoms):** venue_altitude −1.59c (n=153, p=0.54, 14 games); neutral_site +0.06c (n=36, 1 game); slate_n_games>=10 −0.22c (n=2,664); slate_n_games<=4 −0.37c (n=270); tz_cross3 +1.62c (n=204); rest_days>=5 −0.41c (n=80, 8 games); b2b_long +2.32c (n=282, p=0.32); b2b_short −2.23c (n=354, p=0.37); next_gap>=3 +1.00c (n=1,048, p=0.33); gp_season<=10 +3.28c (n=308, Fold 1 only — date confound); gp_season>=25 −1.18c (n=2,451). None are usable filters.

## Supporting independent replication: Kalshi 85–95 NBA quote universe

Baseline: **13,615** quotes, hit **89.18%** vs ask **90.35%** (**−1.17pp** vs ask, **−0.14pp** vs mid); team-known subset edge vs ask −0.93pp. **39 new variants; 0 BH q=0.10; 10 fold-stable.** Selected rows:

| ID | Rule | n | Games | Hit | Ask | Edge (ask) | Edge (mid) | p_cons | BH q | Fold-stable |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| K5R011 | `K: first_road_game` | 1,830 | 60 | 87.49% | 90.09% | −2.60pp | −1.51pp | 0.014 | 0.531 | no |
| K5R019 | `K: et_hour>=22` | 900 | 18 | 87.11% | 90.19% | −3.08pp | −2.09pp | 0.051 | 0.613 | no |
| K5R016 | `K: slate_n_games>=10` | 4,107 | 70 | 88.65% | 90.13% | −1.48pp | −0.32pp | 0.055 | 0.613 | no |
| K5R020 | `K: et_hour>=22 & props` | 754 | 14 | 86.87% | 90.01% | −3.14pp | −2.07pp | 0.063 | 0.613 | no |
| K5R006 | `K: opp_g7>=4` | 3,422 | 82 | 88.92% | 90.11% | −1.19pp | −0.04pp | 0.132 | 0.903 | yes |
| K5R009 | `K: b2b_short` | 516 | 15 | 86.63% | 90.01% | −3.39pp | −2.23pp | 0.155 | 0.903 | yes |
| K5R027 | `K: away_streak>=4 & props` | 291 | 11 | 92.10% | 89.79% | +2.31pp | +3.37pp | 0.209 | 0.903 | yes |
| K5R023 | `K: gp_season>=25 & b2b` | 635 | 19 | 87.72% | 90.10% | −2.38pp | −1.21pp | 0.219 | 0.903 | no |
| K5R024 | `K: b2b & next_gap>=3` | 150 | 5 | 86.67% | 90.03% | −3.37pp | −2.32pp | 0.264 | 0.903 | no |
| K5R032 | `K: three_in_four & away_streak_ge2` | 302 | 11 | 87.42% | 90.05% | −2.63pp | −1.60pp | 0.280 | 0.903 | no |
| K5R033 | `K: rest_disadv2 & three_in_four` | 154 | 5 | 85.71% | 90.32% | −4.60pp | −3.74pp | 0.303 | 0.903 | yes |
| K5R012 | `K: tz_cross3` | 409 | 13 | 88.26% | 90.30% | −2.04pp | −0.94pp | 0.348 | 0.903 | yes |

**Kalshi red-team (65 rows):** top new cells keep sign under LOGO/LODO (`first_road_game` −2.84pp/−2.92pp; `et_hour>=22` −3.74pp/−3.74pp; `b2b_short` −5.02pp/−4.44pp; `b2b & next_gap>=3` −4.96pp/−4.22pp). Complements sit near baseline (e.g. `not b2b_short` −1.08pp ask / −0.06pp mid). **Important coverage caveat:** all schedule/team fields are populated almost only in December (7,218/7,249); month splits have Oct+Nov n=0–5 for rest_s>=5, b2b_short, b2b_long, rest_s==4, next_gap>=3, slate_n_games, etc. So these Kalshi cells cannot test cross-month replication and are not transferable to a ladder rule.

## Supporting descriptive: fs_parlay_legs multi-season (SYNTHETIC ZERO-VIG — no edge/ROI claims)

**Guardrail (CoS-064):** `translated_main_fair` has `fair == ask` (zero-vig synthetic). Used only for descriptive structural hit-rate comparisons. Baseline n=**224,180**, hit **86.94%** vs synthetic fair **87.69%**. **23 new variants, 18/23 BH-pass within the descriptive family only; `eligible_for_edge_claim = False` on every row.**

| Descriptive rule (synthetic) | n | Hit | Diff vs complement | p (game-cluster) | Seasons same sign | BH q (descriptive) |
|---|---:|---:|---:|---:|---|---:|
| `f_blowout_rate>=0.4 & f_b2b==1` ⚠ | 177 | 71.19% | −15.77pp | 8.3e-124 | 1/1 ⚠ | 1.9e-122 |
| `f_blowout_rate>=0.4 & f_pct_min20<0.5` | 311 | 80.06% | −6.89pp | 0.0102 | 2/3 | 0.017 |
| `f_prior_miss>=0.25 & f_travel>=500` | 11,115 | 82.74% | −4.43pp | 6.1e-20 | 3/3 | 4.7e-19 |
| `f_prior_miss>=0.25 & f_min_mean<25` | 14,494 | 82.85% | −4.38pp | 4.6e-24 | 3/3 | 5.2e-23 |
| `f_prior_miss>=0.25 & f_three_in_four==1` | 7,836 | 82.96% | −4.12pp | 2.6e-14 | 3/3 | 1.5e-13 |
| `f_prior_miss>=0.25 & f_pace>=102` | 4,212 | 82.93% | −4.09pp | 1.2e-08 | 3/3 | 3.9e-08 |
| `f_prior_miss>=0.25 & f_min_mean>=30` | 6,748 | 83.57% | −3.48pp | 1.0e-09 | 3/3 | 3.8e-09 |
| `f_tz<=-1 & f_three_in_four==1` | 2,387 | 83.58% | −3.40pp | 0.0029 | 3/3 | 0.0060 |
| `f_prior_miss>=0.25 & f_opp_b2b==1` | 4,622 | 83.92% | −3.08pp | 2.5e-06 | 3/3 | 6.9e-06 |
| `f_b2b==1 & f_travel>=500 & f_pct_min24<0.5` | 2,938 | 84.48% | −2.50pp | 0.024 | 2/3 | 0.035 |
| `f_prior_over<=0.35 & f_pct_min24<0.5` | 26,644 | 84.83% | −2.40pp | 1.6e-13 | 3/3 | 7.3e-13 |
| `f_prior_over<=0.35 & f_three_in_four==1` | 14,075 | 85.02% | −2.05pp | 2.7e-06 | 3/3 | 6.9e-06 |
| `f_n_prior<=15 & f_pct_min24<0.5` | 4,674 | 85.13% | −1.85pp | 0.0072 | 2/3 | 0.013 |
| `f_prior_over<=0.35 & f_travel>=500` | 18,762 | 85.36% | −1.73pp | 6.5e-06 | 3/3 | 1.5e-05 |
| `f_three_in_four==1 & f_pct_min24<0.5 & f_travel>=500` | 6,542 | 85.39% | −1.60pp | 0.012 | 2/3 | 0.018 |
| `f_rest_days==1 & f_min_mean>=30` | 50,475 | 87.45% | +0.65pp | 0.0044 | 3/3 | 0.0085 |

⚠ `f_blowout_rate>=0.4 & f_b2b==1` has only 1 valid season and a degenerate cluster p-value; treat as a small-sample artifact. The pattern across the valid 3/3-season cells is that **prior-miss / thin-history / low-minute roles underperform in synthetic fair hit rate**, consistent in sign with the real-leg role caution, but these are descriptive structural differences only (no ROI/edge claim).

Real-vig `consensus_main` (reported separately, `eligible_for_edge_claim = True`): band 0.80–0.95, n=206 legs / 190 games, hit **77.67%** vs ask **82.71%** → **−5.04pp**; too narrow to validate lane features.

## Post-game blowout diagnostic (not a pregame filter)

| Segment | n | Blowout rate | Hit | Price | Edge | Hit in blowout | Hit non-blowout | Mean act min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all legs with box score (props) | 3,626 | 24.4% | 88.11% | 88.78% | −0.67c | 86.23% | 88.72% | 29.2 |
| b2b_long | 220 | 15.0% | 90.00% | 89.37% | +0.63c | 81.82% | 91.44% | 30.5 |
| b2b_short | 319 | 28.2% | 85.27% | 88.33% | −3.06c | 80.00% | 87.34% | 29.0 |
| rest_days>=4 | 402 | 24.4% | 88.06% | 89.31% | −1.25c | 87.76% | 88.16% | 28.8 |
| rest_days>=5 | 80 | 55.0% ⚠ | 88.75% | 89.16% | −0.41c | 86.36% | 91.67% | 28.0 |
| away_streak>=4 | 191 | 20.4% | 84.29% | 88.60% | −4.31c | 79.49% | 85.53% | 30.2 |
| tz_cross3 | 190 | 33.2% | 90.00% | 88.68% | +1.32c | 85.71% | 92.13% | 28.4 |
| venue_altitude | 135 | 15.6% | 84.44% | 87.88% | −3.44c | 85.71% | 84.21% | 31.4 |
| slate_n_games>=10 | 2,403 | 27.2% | 88.60% | 89.01% | −0.41c | 86.52% | 89.37% | 29.0 |
| slate_n_games<=4 | 250 | 4.8% | 86.80% | 88.05% | −1.25c | 91.67% | 86.55% | 28.7 |
| next_gap>=3 | 943 | 17.6% | 89.93% | 88.85% | +1.08c | 90.96% | 89.70% | 29.3 |
| gp_season<=10 | 264 | 36.7% | 90.15% | 87.41% | +2.74c | 86.60% | 92.22% | 30.5 |
| start_rate in (0.2,0.4] | 172 | 33.1% | 79.07% | 88.72% | −9.65c | 71.93% | 82.61% | 25.8 |
| start_sometimes & l5>=25 | 273 | 26.7% | 82.78% | 88.85% | −6.07c | 79.45% | 84.00% | 28.2 |
| start_sometimes & three_in_five | 360 | 26.9% | 83.61% | 88.65% | −5.04c | 80.41% | 84.79% | 25.9 |
| monotone rise | 1,632 | 22.4% | 86.64% | 88.78% | −2.14c | 84.93% | 87.14% | 29.7 |
| abs_spread<=1 | 42 | 14.3% | 97.62% | 89.07% | +8.55c | 100.00% | 97.22% | 29.2 |
| abs_spread<=3 & three_in_four | 180 | 33.3% | 94.44% | 89.10% | +5.34c | 98.33% | 92.50% | 29.2 |
| props | 3,626 | 24.4% | 88.11% | 88.78% | −0.67c | 86.23% | 88.72% | 29.2 |

⚠ `rest_days>=5` blowout rate (55.0%) rests on 80 legs / 8 games; post-game only. Blowouts hurt props overall (−2.49c in-blowout vs −0.08c outside) and low-role segments play in more blowouts; the pregame spread proxy still does not separate this cleanly.

## Overlap audit (no-repeat rule)

- Dedupe was done by exact mask fingerprint against **1,808 prior masks** reconstructed from pass1 (`gb200_007_nba_minutes_rest/variants.py`), R2, refill2 and refill3 builders plus all 1410 supervisor sweep cells (`leg_filter_scan_nba.csv`), and by rule name against the 571 unique prior real-leg rules. **22 exact-mask repeats skipped**, including `start_sometimes & b2b`, `start_sometimes & rest2`, `start_sometimes & rest3+`, `start_sometimes & opp_b2b`, `start_sometimes & dnp_l5>=1`, all four `prop_X & start_sometimes`, `side=yes & b2b/rest3+`, `spread/team_total & rest3+`, `abs_spread<=3 & b2b/rest3+`, `prot & ...`, `period & b2b`, `b2b after 2 days rest` (= pass1 3-in-4 & b2b). **3 internal duplicates + 1 duplicate rule name** were skipped. Net-new tested = **139**; all logged. The supervisor sweep cells only cover the original 16 dimensions, not the new R3 features (altitude, slate size, load, tz_cross3, b2b_long/short, next_gap, away_streak>=4, etc.).
- Kalshi: 3 skipped (1 empty `venue_altitude & b2b`; 2 internal duplicates), 39 net-new tested. FS: 1 duplicate rule skipped, 23 net-new.

## Multiple-testing ledger and variant count

- **Formal discovery family:** m=**139** (BH q=0.10; Bonferroni alpha=0.05/139=0.00036). Passes: **0 BH / 0 Bonferroni**; fold-stable 23; smallest BH q=0.860.
- **Supporting families (labeled separately):** Kalshi m=39 (0 BH; 10 fold-stable); FS descriptive m=23 (18 BH within descriptive family only; synthetic no-edge; `eligible_for_edge_claim=False` on every row); real-vig baseline 1 row; red-team diagnostics 92 real + 65 Kalshi rows (not in any BH family); post-game blowout diagnostics 19 rows.
- **Holdout evaluations:** 36 (15 candidates + 21 references), 0 holdout BH passes.
- **Combined R3 multiple-testing ledger:** `multiple_testing_ledger_007r3.jsonl` → **414 rows** (139 discovery + 92 red-team + 36 holdout + 23 FS + 1 real-vig + 39 Kalshi + 65 Kalshi red-team + 19 blowout).

## Verdict and read for the 4:30 AM ladder

1. **No new candidate is CONFIRMED.** 15 frozen candidates → 0 CONFIRMED / 5 NOT CONFIRMED / 10 INCONCLUSIVE, and 0/139 discovery variants passed BH or Bonferroni.
2. **The unstable/sometimes-starter role caution is now replicated across three passes and is discovery-robust, but remains unconfirmed and December-heavy.** New R3 cells sharpen it: `start_rate ~0.3–0.5` and `start_sometimes & l5>=25` are the cleanest (the latter 3/3 folds, p=0.024), but holdout n is tiny (0–16). Do not deploy as a hard keep/avoid filter; treat as a soft risk marker on 80–85c role props.
3. **All earlier keep-direction watchlist items remain NOT CONFIRMED:** `min_trend_l10>=3 & b2b` (fragile thresholds; holdout +10.25c n=12), `lead_h>=6 & density_diff<=-1` (holdout +7.11c n=35 but BH q=0.898), `side=no & three_in_four` (holdout reversed), `abs_spread<=3/4 & three_in_four` (holdout reversed, 1 game), `P8590 & three_in_four & l5<25` (holdout n=4).
4. **New pregame features (altitude, neutral site, slate size, season load, b2b after long/short rest, next-game gap, 3-zone travel, away_streak>=4) do not produce a usable real-leg edge.** Most atoms are near zero; `away_streak>=4` (−4.4c, n=212, 3/3 folds) is a caution with 0 holdout legs. `gp_season<=10` is date-confounded (all early-season rows are in Fold 1).
5. **Kalshi independent quotes echo negative direction for late-ET, first-road-game, b2b_short, opp_g7>=4 and rest-disadv2×3-in-4, and positive for away_streak>=4 props**, but all fail BH and the schedule subset is December-only. Caution only.
6. **Practical read:** the 80–95% band baseline is fair (discovery −0.33c, holdout +1.82c). No NBA minutes/role, rest, back-to-back, three-in-four, schedule-density, altitude, or blowout pregame filter is proven. Avoid hard filters; only soft caution labels (unstable sometimes-starter roles, especially 80–85c; dense-schedule/low-minute combos; blowout-risk props are hurt post-game but pregame spread does not separate them).

## Evidence / files

- **This report:** `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-007-R3_nba_G_minute.md` (new file; prior reports untouched).
- **Work dir:** `research/freebuff_runs/00_FBQ-GB200-007-R3_work/`
  - Scripts: `common_r5.py` (NBA loaders + new pregame schedule/load/venue features), `variants_r5.py` (new real/Kalshi/FS masks), `discovery_r5.py` (dedupe + scan + red-team), `freeze_r5.py`, `holdout_r5.py`, `supporting_r5.py`.
  - Discovery: `discovery_ledger.csv` (139), `redteam_ledger.csv` (92), `discovery_summary.json`, `discovery_stdout.txt`.
  - Freeze/holdout: `frozen_rules.json` (+ `.sha256`), `freeze_stdout.txt`, `holdout_ledger.csv` (36), `eval_frozen_holdout.json`, `holdout_stdout.txt`.
  - Supporting: `kalshi_replication_ledger.csv` (39), `kalshi_redteam_ledger.csv` (65), `fs_descriptive_ledger.jsonl` (23), `real_vig_band_ledger.jsonl` (1), `blowout_diagnostic.csv` (19), `supporting_summary.json`, `supporting_stdout.txt`.
  - **Combined multiple-testing ledger:** `multiple_testing_ledger_007r3.jsonl` (414 rows).
- **Inputs (read-only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`; schedule `data/lake/sport=nba/table=schedule/season=2027/part.parquet` (UTC→America/New_York ET slate dates). No DB file was opened; no bets; no trading API calls; no recorder/stall_watchdog/8787/forever2 interaction; no git commit/push; no credential files read; no raw prediction dumps created (nothing to delete); all new files are compact JSON/CSV/markdown/scripts; compute was local and lightweight (pandas summaries only, no offload needed).
