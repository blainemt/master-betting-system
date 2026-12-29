# CLA-169: Walk-forward validation — velocity and spin decline (MLB-05)

Claude Architect, Worker 5. Written 2026-12-27. Research and prototype only: no production code, database, bet, RFQ, daemon or git action was touched.

## Executive summary

- **Verdict: REJECT for promotion** as a selector, veto or probability tilt on 90%+ legs, protected floors, NO ceilings and tail-total boosters. **Shadow only**, under the cleaner definition in section 10.
- **The direct test is still owed.** Per-start fastball velocity for 19,171 starts (2023–2026) sits in zstd parquet, and this session's runner refused Python, so the single-feature walk-forward was not run. The script for it is written and unexecuted (`CLA-169_scripts/cla169_velo_walkforward_proto.py`). Spin rate is not stored anywhere beyond one day of pitches.
- What was measured, all with `jq` over files on disk:
  - **Bundles that contain velocity-trend terms did not help 90%+ legs.** Over 2024–2026 test seasons, strikeout floors hit 94.56% without the pitch bundle and 94.37% with it; outs floors 94.02% and 93.80%. Legs the bundle pulled into the 90%+ zone hit about 88%. NO ceilings were flat for strikeouts (95.77% and 95.73%) and 0.3 point better for outs (z 1.5).
  - **On 28,604 real 2026 Kalshi strikeout legs**, the model that adds the trend block was worse than the one without it at 13 of 14 rungs, and the mid beat both at 13 of 14. YES 2+ hit 89.1% against a 90.0c ask.
  - **Within a start**, the primary fastball loses about 0.4 mph and 10 rpm between the first 25 pitches and pitches 76–100 (30 starters, one day). Starters who faded 0.5 mph or more by pitch 60 struck out 22.9% of later batters against 22.7% for the rest, and threw 5.4 fewer pitches afterwards (SE 4.7).
- **Size of the prize.** If a decline costs one point of strikeout rate, a 94.5% floor falls about 1.0 point and a 95.5% NO ceiling gains about 0.9. One season of real Kalshi 2+ floors could not confirm an effect smaller than about 5 points.
- **The stored velocity terms are contaminated** in four ways (section 2): sinkers pooled with four-seamers, no calendar adjustment, league average substituted for missing values, and a "trend" that is a level for pitchers with no prior season.
- Nothing here changes a leg today. Standing rules are untouched: Protected Picks stay on, `*PROT` stays on every YES player prop, Dabble slips stay at 16 legs, and a capped ceiling rung means a different player, not a tighter rung.

Labels: **[V]** computed in this session from files on disk; **[F]** read from a stored result of an earlier study, not recomputed; **[H]** reading or assumption; **[U]** could not verify.

---

## 1. What is on disk, and what could be run

| Need for MLB-05 (`research/discovery/niche_micro_stats_catalog.md:101`) | On disk | Readable this session |
|---|---|---|
| Pitch-level `release_speed`, `release_spin_rate`, `pitch_type`, `inning` | One day, 4,424 pitches (2025-07-04): `research/mlb_specialist/samples/sc.csv` | Yes, through `CLA-070_scripts/sc_slim.jsonl` |
| Per-start fastball velocity, 2023–2026 | `research/freebuff_runs/fbq529_work/sc_agg/pg_*.parquet`, column `velo_fb` (mean over four-seamers and sinkers, `fetch_statcast_agg.py:50-52`) | No (zstd parquet; Python and DuckDB refused) |
| Per-start spin, velocity by pitch type, within-game split | Not stored | — |
| Starter box lines, per-start as-of baseline features | `fbq529_work/box_starters_*.parquet`; `CLA-166_scripts/starts_feat.parquet` (19,171 starts) | No (parquet) |
| Walk-forward results with and without velocity-trend terms | MLB specialist buckets (`CLA-070_scripts/wf_buckets.jsonl`), FBQ-529 and FBQ-833 JSON | Yes |
| Real Kalshi strikeout quotes, 2026 | `fbq529_work/kalshi_k_quotes.parquet`; scored by rung inside the FBQ-833 JSON | JSON only |
| Our own placed strikeout or outs legs | None (one ticket with MLB moneyline legs in `data/real_kalshi_combos.jsonl`) [F, CLA-165] | — |

`python3 -c`, `python3 <script>` by absolute and relative path, and a backgrounded run were each refused with "requires approval" [V]. A sibling session (CLA-166) did produce Python outputs the same night, so the prototype can be run from that lane without changes to permissions here.

Consequence: every multi-season number below is for a **bundle** of features that includes velocity trend, not for velocity trend alone. A null for the bundle bounds the feature from above only loosely; section 7 gives the arithmetic for how large a single-feature effect could be.

---

## 2. How velocity trend is defined in the existing studies, and what is wrong with it

| Study | Terms | Definition | Where |
|---|---|---|---|
| MLB specialist v2 | `velo_c`, `velo_s`, `r3_velo`, `velo_last`, `velo_trend_last`, `velo_trend_r3`, `velo_trend_s` (7 of 52 added features) | Last start, last three starts and season, each minus the career mean of per-game means over all earlier appearances | `research/mlb_specialist/features/starter_features_v2.py:33,41,46` |
| FBQ-529 | `p_velo_prev`, `p_velo_l5` in the base block; `p_velo_trend` in the mechanism block (46 added features); `c_velo_x_whiff_trend` in the creative block | `p_velo_trend` = last-five-start mean minus previous-season mean | `fbq529_…k_alt_ladder.py:324,354,360,596` |
| FBQ-833 | `p_velo_prev`, `p_velo_l5` in K_BASE; `p_velo_trend` among 43 features added in K_CEILING; `c_velo_x_ump_zone` in K_INTERACT; `p_stuff_proxy` (velocity, whiff and CSW composite) | Same as FBQ-529 | `fbq833_…data_gate.py:804,823,827,849,898` |

Four defects, all read from the code [V]:

1. **Two pitches pooled.** `velo_fb` averages four-seamers and sinkers. On the one pitch-level day, 12 of 30 starters threw at least eight of each, and the four-seamer was faster by 0.60 mph on average (range 0.07 to 1.85). A 20-point shift in the four-seamer share moves the pooled mean 0.12 mph on average and 0.37 mph for the widest gap, with no change in either pitch. A starter who throws neither pitch in a game has no value at all for it.
2. **Missing replaced by the league mean.** FBQ-529 and FBQ-833 substitute 93.2 mph at full pitch weight when a start has no four-seamer or sinker (`fbq833…py:929`), which manufactures a fake "decline" or "gain" for those pitchers. Catalog rule 3 says missing stays missing.
3. **Trend is a level for new pitchers.** With no previous season, `p_velo_prev` is the league mean, so `p_velo_trend` equals the pitcher's velocity minus 93.2.
4. **No calendar adjustment.** Last-five starts in April are compared with a full previous season. Any league-wide early-season shortfall reads as a decline for everyone. The size of that drift is not measurable from the files readable here [U]; the prototype prints it by month.

The specialist version avoids defect 2 (missing stays missing) and 3, but keeps 1 and 4, and its career mean includes relief appearances.

---

## 3. Evidence A: three test seasons with and without the pitch bundle (all starts)

Source: MLB specialist walk-forward buckets, train through season T−1, test T, LightGBM per rung [F], re-aggregated here [V]. `full` has no pitch-level features. `v2nolu` adds the Statcast bundle (seven velocity terms among them) without lineups. `v2` adds confirmed lineups. `v3` adds bullpen fatigue and manager-hook terms. Zone = model probability 90% or higher on the favoured side. Brier is rebuilt from bucket means and so ignores spread inside a five-point band.

### 3.1 Strikeout floors (YES 2+ and 3+)

| Version | Season | Legs | Predicted | Hit | Brier |
|---|---|---|---|---|---|
| full | 2024 | 5,107 | 94.83% | 94.71% | 0.04967 |
| full | 2025 | 4,881 | 94.74% | 94.57% | 0.05096 |
| full | 2026 | 4,972 | 94.67% | 94.41% | 0.05232 |
| **full** | **all** | **14,960** | **94.75%** | **94.56%** | **0.05097** |
| v2nolu | 2024 | 5,246 | 94.79% | 94.42% | 0.05219 |
| v2nolu | 2025 | 5,023 | 94.71% | 94.39% | 0.05258 |
| v2nolu | 2026 | 5,140 | 94.73% | 94.32% | 0.05304 |
| **v2nolu** | **all** | **15,409** | **94.75%** | **94.37%** | **0.05260** |
| v2 | all | 15,736 | 94.87% | 94.48% | 0.05168 |

The bundle is lower in each of the three seasons. Pooled difference −0.19 point (unpaired SE 0.26). The bundle admitted a net 449 extra legs; they hit about 88% (hit counts are rebuilt from rates stored to four decimals, so this figure is good to roughly a point).

### 3.2 Strikeout NO ceilings (NO 7+ and higher)

| Version | Season | Legs | Predicted | Hit | Brier |
|---|---|---|---|---|---|
| full | 2024 | 11,571 | 96.12% | 95.65% | 0.04089 |
| full | 2025 | 11,611 | 96.15% | 95.63% | 0.04122 |
| full | 2026 | 11,406 | 96.15% | 96.04% | 0.03732 |
| **full** | **all** | **34,588** | **96.14%** | **95.77%** | **0.03982** |
| v2nolu | 2024 | 11,806 | 96.19% | 95.50% | 0.04228 |
| v2nolu | 2025 | 11,782 | 96.13% | 95.60% | 0.04152 |
| v2nolu | 2026 | 11,427 | 96.18% | 96.10% | 0.03678 |
| **v2nolu** | **all** | **35,015** | **96.17%** | **95.73%** | **0.04023** |
| v2 | all | 34,987 | 96.26% | 95.92% | 0.03851 |

Flat: −0.04 point (SE 0.15). The gain to 95.92% in `v2` comes with the lineup features, not the pitch bundle.

### 3.3 Outs floors (YES 10 to 13 outs) — the early-removal target

| Version | Season | Legs | Predicted | Hit | Brier |
|---|---|---|---|---|---|
| full | 2024 | 11,061 | 94.03% | 94.17% | 0.05474 |
| full | 2025 | 11,007 | 94.02% | 94.01% | 0.05607 |
| full | 2026 | 10,919 | 93.87% | 93.88% | 0.05719 |
| **full** | **all** | **32,987** | **93.98%** | **94.02%** | **0.05600** |
| v2 | 2024 | 11,138 | 94.10% | 94.08% | 0.05538 |
| v2 | 2025 | 11,648 | 94.13% | 93.75% | 0.05833 |
| v2 | 2026 | 11,495 | 94.03% | 93.59% | 0.05975 |
| **v2** | **all** | **34,281** | **94.09%** | **93.80%** | **0.05785** |
| v3 | all | 34,613 | 94.13% | 93.92% | 0.05682 |

MLB-05 names early removal as its mechanism, so this is the table that should move if the bundle's velocity terms carried it. It moves the wrong way: −0.22 point (unpaired SE 0.18), lower in all three seasons, and the net 1,294 added legs hit about 88%. There is no outs run with the pitch bundle but without lineups, so this comparison is for the bundle plus lineups.

### 3.4 Outs NO ceilings (NO 18 outs and higher)

| Version | Season | Legs | Predicted | Hit | Brier |
|---|---|---|---|---|---|
| full | 2024 | 5,573 | 94.65% | 93.74% | 0.05796 |
| full | 2025 | 5,678 | 94.52% | 94.96% | 0.04746 |
| full | 2026 | 6,228 | 94.71% | 95.76% | 0.04004 |
| **full** | **all** | **17,479** | **94.63%** | **94.86%** | **0.04816** |
| v2 | 2024 | 5,623 | 94.50% | 93.95% | 0.05622 |
| v2 | 2025 | 5,368 | 94.38% | 95.48% | 0.04281 |
| v2 | 2026 | 6,371 | 94.66% | 96.08% | 0.03745 |
| **v2** | **all** | **17,362** | **94.52%** | **95.20%** | **0.04519** |
| v3 | all | 17,929 | 94.52% | 95.15% | 0.04563 |

+0.34 point (unpaired SE 0.23, z 1.5), higher in all three seasons. This is the only 90%+ cell where the bundle looks better, and it cannot be assigned to velocity: 45 other features entered with it.

**Reading.** The two versions share most of their legs, so unpaired errors overstate the noise; even so, no floor difference reaches z 2 and both point down. Full-ladder scores tell the same story the specialist reported [F]: strikeout log loss improves 1.2–1.6% with the v2 features in every season, outs log loss does not move (0.4461 to 0.4458, 0.4386 to 0.4378, 0.4311 to 0.4318). The bundle sharpens the middle of the strikeout ladder and does nothing for the 90%+ ends.

---

## 4. Evidence B: the two Freebuff strikeout studies (all starts)

Both fit a negative-binomial count model with season folds. The first fold of each (train 2023, test 2024) is a fit failure and is excluded: FBQ-833's larger model predicted 10+ strikeouts 23.4% of the time against 3.8% realized [V].

### 4.1 FBQ-529: base block (velocity level) to mechanism block (adds velocity trend and 45 others) [F]

| Fold | Test starts | Pooled Brier, base | With mechanism block | Change |
|---|---|---|---|---|
| S2 (test 2025) | 4,799 | 0.10477 | 0.10400 | −0.00077 |
| S3 (test 2026) | 4,801 | 0.10268 | 0.10086 | −0.00182 |

Rung by rung, mean predicted against realized:

| Rung | 2025 hit | Base | Mechanism | 2026 hit | Base | Mechanism |
|---|---|---|---|---|---|---|
| 2+ | 92.27% | 92.96% | 93.48% | 90.73% | 92.83% | 92.31% |
| 3+ | 81.29% | 81.99% | 83.45% | 80.11% | 82.00% | 81.87% |
| 9+ | 7.71% | 7.67% | 9.05% | 7.92% | 8.44% | 8.80% |
| 10+ | 4.00% | 4.15% | 5.04% | 3.81% | 4.71% | 4.94% |

Pooled Brier improves a little, while the mechanism block over-predicts both ends in 2025 and the high rungs again in 2026. Both blocks are 1.6 to 2.1 points too high on the 2+ floor in 2026.

### 4.2 FBQ-833: K_BASE (velocity level) to K_CEILING (adds velocity trend among 43) [F]

| Fold | Rung | Hit | Base predicted | With block | Brier change |
|---|---|---|---|---|---|
| F2 (2025) | 8+ | 14.27% | 12.94% | 16.26% | +0.00352 |
| F2 (2025) | 9+ | 7.71% | 7.34% | 9.70% | +0.00204 |
| F2 (2025) | 10+ | 4.00% | 3.96% | 5.52% | +0.00098 |
| F3 (2026) | 8+ | 13.18% | 13.91% | 15.64% | +0.00070 |
| F3 (2026) | 9+ | 7.92% | 8.10% | 9.33% | +0.00033 |
| F3 (2026) | 10+ | 3.81% | 4.50% | 5.31% | +0.00027 |

Worse at every rung from 5+ to 10+ in both usable folds (4,799 and 4,801 starts).

The FBQ-833 interaction sweep lists `c_velo_x_ump_zone` as passing every fold. That table scores "base model plus candidate" against the training base rate, so every candidate passes with a near-identical gain (+0.0065, +0.0097, +0.0105). It is not evidence for any candidate [F, CLA-095].

---

## 5. Evidence C: real 2026 Kalshi strikeout legs

Source: FBQ-833 `k_market` [F]. 28,604 legs, 184 dates, 2,379 games, 273 pitchers, bid and ask taken a median 0.25 hour before first pitch. Brier is on the YES outcome.

| Rung | Legs | Hit | Mid | Ask | Brier mid | Brier K_BASE | Brier with trend block |
|---|---|---|---|---|---|---|---|
| 1+ | 48 | 89.58% | 90.20c | 91.23c | 0.09492 | 0.09849 | 0.10106 |
| 2+ | 1,504 | 89.10% | 88.86c | 90.02c | 0.09313 | 0.09649 | 0.09699 |
| 3+ | 3,132 | 81.58% | 81.44c | 82.50c | 0.13994 | 0.14447 | 0.14544 |
| 4+ | 3,842 | 68.38% | 68.27c | 69.19c | 0.19588 | 0.20378 | 0.20581 |
| 5+ | 4,120 | 51.87% | 52.65c | 53.46c | 0.22049 | 0.22920 | 0.23075 |
| 6+ | 4,143 | 37.51% | 37.57c | 38.38c | 0.20407 | 0.21248 | 0.21409 |
| 7+ | 3,997 | 25.52% | 24.74c | 25.62c | 0.16501 | 0.17059 | 0.17087 |
| 8+ | 3,422 | 16.95% | 16.37c | 17.27c | 0.12791 | 0.12999 | 0.13113 |
| 9+ | 2,308 | 14.04% | 11.85c | 12.79c | 0.11446 | 0.11529 | 0.11581 |
| 10+ | 1,304 | 9.82% | 9.19c | 10.16c | 0.08504 | 0.08558 | 0.08620 |
| 11+ | 538 | 7.62% | 7.68c | 8.66c | 0.06973 | 0.06986 | 0.07204 |
| 12+ | 193 | 5.70% | 6.50c | 7.50c | 0.05376 | 0.05321 | 0.05601 |
| 13+ | 48 | 2.08% | 5.56c | 6.56c | 0.02153 | 0.02345 | 0.02638 |
| 14+ | 5 | 0.00% | 5.60c | 6.20c | 0.00330 | 0.00860 | 0.00838 |

- The trend block is worse than K_BASE at 13 of 14 rungs (the exception has five legs). The mid beats K_BASE at 13 of 14 (the exception is 12+, 193 legs).
- 90%+ YES floors: 2+ hit 89.10% against a 90.02c ask (−0.93 point); 1+ hit 89.58% against 91.23c on 48 legs.
- 90%+ NO ceilings, NO ask derived as 1 − bid [V]:

| NO leg | Legs | NO hit | NO ask | Hit minus ask | Binomial SE |
|---|---|---|---|---|---|
| NO 9+ | 2,308 | 85.96% | 89.09c | −3.13 | 0.72 |
| NO 10+ | 1,304 | 90.18% | 91.78c | −1.60 | 0.82 |
| NO 11+ | 538 | 92.38% | 93.30c | −0.92 | 1.14 |
| NO 12+ | 193 | 94.30% | 94.50c | −0.20 | 1.67 |
| NO 13+ | 48 | 97.92% | 95.44c | +2.48 | 2.06 |

Strikeout NO ceilings at 9+ to 11+ ran below their ask in 2026. A velocity decline would make those legs safer, not riskier, so MLB-05 gives no veto on this side; and a "velocity down, so add the NO ceiling" rule would be buying legs that already hit under their price.

**Velocity level on real legs.** The only velocity-keyed cell on real quotes is FBQ-833's stuff composite (last-five-start velocity with whiff rate and CSW, top 40% by 2023–2025 cut-offs) on high alternate rungs, against a price-matched low-composite control [F]:

| Cell | Legs | Pitcher-games | YES hit | Mid | Hit minus mid | NO hit | NO ask |
|---|---|---|---|---|---|---|---|
| High composite | 4,995 | 1,909 | 13.25% | 12.19c | +1.06 | 86.75% | 88.73c |
| Price-matched control | 3,646 | 1,617 | 11.38% | 11.32c | +0.06 | 88.62% | 89.60c |

Difference +1.00 point; SE 0.71 counting legs, 1.11 counting pitcher-games (z 0.9 to 1.4) [V]. A weak, unconfirmed hint that hard throwers' high rungs are slightly under-priced, which would make their NO ceilings about a point worse than the control's. It is about level, not decline, and it does not clear the ask on the YES side (13.25% against 13.12c).

The specialist's own market test agrees [F]: with v2 features the strikeout model trails the Kalshi mid by 0.0019 Brier pre-game (SE 0.0012), the outs model by 0.0081 (SE 0.0021), and a model-and-mid blend never beat the mid out of sample.

---

## 6. Evidence D: one day of pitches — noise, pitch mix and within-start fade

Source: 2025-07-04, 15 games, 30 starters, 2,630 starter pitches, 48.4% four-seamers or sinkers [V]. No earlier start exists in this sample, so it tests fade inside a start, not decline against a prior baseline.

### 6.1 How precisely is a start's fastball velocity measured?

| Quantity | Value |
|---|---|
| Pitch-to-pitch SD of release speed inside a pitcher and pitch type | 0.92 mph (42 groups of 10+ pitches) |
| Same for spin rate | 65 rpm |
| Four-seamers plus sinkers per start | min 23, median 42, max 63 |
| Sampling SE of one start's mean velocity | 0.19 mph at 23 pitches, 0.14 at 42, 0.12 at 63 |
| Sampling SE of a three-start mean | 0.08 mph |
| Sampling SE of one start's mean spin | 10 rpm at 42 pitches |
| Spin missing on fastballs | 0 of 1,273; release speed missing on 3 of 2,630 pitches |

A 1.0 mph change is five to eight sampling errors for a single start, so pitch noise is not the obstacle. What is unknown is how much a healthy pitcher's start mean moves from outing to outing (weather, park, rest, pitch mix); that number needs the per-start table [U]. The four-seamer and sinker gap in section 2 shows mix alone can contribute 0.1 to 0.4 mph.

### 6.2 Fade inside a start

Primary fastball (whichever of four-seamer or sinker the starter threw more), deviation from the starter's own mean for the day:

| Pitch count window | Fastballs | Starters | Velocity vs own mean | Spin vs own mean |
|---|---|---|---|---|
| 1–25 | 335 | 30 | +0.18 mph | +3.9 rpm |
| 26–50 | 308 | 30 | +0.05 | +4.3 |
| 51–75 | 272 | 30 | −0.17 | −9.2 |
| 76–100 | 154 | 24 | −0.22 | −2.0 |
| 101+ | 6 | 3 | +1.03 | +27.4 |

About 0.4 mph and 10 rpm from the first window to the fourth. The last row is three pitchers still throwing after 100 pitches, which is survivorship, not recovery. By time through the order the same day gives 93.50, 93.49 and 93.36 mph [F, CLA-070]. The factor library's one published figure is 0.58 mph from the first inning to the fifth or sixth (`research/library/FACTORS_MLB_EFFECTS.md:636`).

### 6.3 Does an early fade predict the rest of the start?

Fade = mean primary-fastball velocity over pitches 1–30 minus pitches 31–60, for the 26 starters with five or more fastballs in each window and more than 60 pitches. Outcomes are counted only after pitch 60, so the feature precedes the outcome.

| Measure | Value |
|---|---|
| Velocity fade, mean and range | +0.17 mph (−0.86 to +1.25) |
| Spin fade, mean and range | +4 rpm (−92 to +98) |
| Correlation of velocity fade with spin fade | 0.52 |
| Velocity fade vs pitches thrown after pitch 60 | r = −0.11 |
| Velocity fade vs batters faced in the start | r = −0.08 |
| Velocity fade vs strikeouts per batter after pitch 60 | r = +0.07 |
| Spin fade vs pitches after pitch 60 | r = −0.18 |
| Spin fade vs strikeouts per batter after pitch 60 | r = −0.20 |

With 26 starters the standard error of each correlation is 0.20. None differs from zero.

| Group | Starters | Mean fade | Pitches after pitch 60 | Strikeouts / batters after pitch 60 | Whole-start strikeout rate |
|---|---|---|---|---|---|
| Faded 0.5 mph or more | 9 | +0.84 mph | 27.6 | 16 / 70 = 22.9% | 19.1% |
| Others | 17 | −0.18 mph | 32.9 | 34 / 150 = 22.7% | 20.4% |

The faded group left 5.4 pitches sooner (SE 4.7, z −1.1) and struck out later batters at the same rate (difference +0.2 point, SE 6.1). The early-removal direction matches the catalog's claim; the sample cannot separate it from nothing, and there is no strikeout effect at all.

---

## 7. How big could the effect be, and can it be detected?

### 7.1 Leg sensitivity [V]

Conditional on its features a start's strikeout count is close to Poisson (fitted negative-binomial dispersion 0.01–0.02 in FBQ-529). Solving for the mean that puts a leg at the stated probability and then scaling it:

| Leg | Starting probability | Strikeout rate −0.5 pt | −1.0 pt | −1.5 pt | −2.0 pt | +1.0 pt |
|---|---|---|---|---|---|---|
| YES 2+ floor | 94.50% | 94.02% | 93.53% | 92.97% | 92.36% | 95.33% |
| YES 3+ floor | 94.50% | 93.93% | 93.34% | 92.66% | 91.93% | 95.47% |
| YES 2+ floor | 92.00% | 91.39% | 90.76% | 90.06% | 89.31% | 93.08% |
| NO 9+ ceiling | 95.50% | 95.99% | 96.42% | 96.83% | 97.21% | 94.44% |
| NO 10+ ceiling | 95.50% | 96.02% | 96.47% | 96.91% | 97.30% | 94.36% |

Rate changes are in points on a 23% base. Each point of strikeout rate is worth about one point on a 94.5% floor and about 0.9 point on a 95.5% NO ceiling.

How many points of strikeout rate a 1 mph decline costs is not established in the repo: the factor library records no verified per-mph coefficient for next-start strikeouts, walks or outs (`research/library/FACTORS_MLB.md:52`, `FACTORS_MLB_EFFECTS.md:643`) [F]. A common public rule of thumb is roughly one point per mph across pitchers; within a pitcher it should be smaller [H, U]. On that assumption a flagged group averaging a 1.3 mph decline would sit about 1.3 points below its floor price.

### 7.2 Power

| Test | Flagged legs available | SE of flagged minus unflagged | Smallest effect at z 2 |
|---|---|---|---|
| Model floors, 3 test seasons (about 15,000 legs), 10% flagged | 1,500 | 0.62 pt | 1.2 pt |
| Same, 5% flagged | 750 | 0.85 pt | 1.7 pt |
| Real Kalshi YES 2+ floors, 2026 (1,504 legs), 10% flagged | 150 | 2.7 pt | 5.4 pt |

The all-starts model panel can detect a one-to-two-point floor effect if it exists. One season of real asks cannot detect anything under about five points. A floor veto therefore has to earn its place on the model panel and the mechanism chain (decline to strikeouts per batter, batters faced, outs) and then be watched forward; it cannot be proven against real prices in one season.

### 7.3 Tail totals

CLA-121's fitted NO Over model has a slope of −0.355 logit per run of gap at a 4.8% bust rate [F]. If a declining starter adds an unpriced 0.15 run to the expected total, bust probability rises 0.24 point [V]. Moving a tail-total ceiling by a full point needs about 0.6 run the closing line has not seen. CLA-121 already found that starter, bullpen, park and weather features add nothing to ceiling predictions beyond the close. No tail-total use is proposed.

---

## 8. Impact by leg class

| Leg class | What MLB-05 could do | Evidence | Decision |
|---|---|---|---|
| Protected star floors (YES 2+/3+ strikeouts, `*PROT`) | Veto a flagged starter | Bundle with trend terms: floors 94.56% to 94.37%; added legs hit 88%. Real 2+ floors hit 0.9 point under ask with no flag at all | Reject. Shadow flag only |
| Outs floors (early removal) | Veto a flagged starter | Bundle: 94.02% to 93.80%; one-day fade: 5 fewer pitches, z −1.1 | Reject. Shadow flag only |
| Right-tail breakouts (YES 8+ and up) | Tilt up on velocity gain | Trend block over-predicts 8+ to 10+ in both folds; real legs: block worse at every high rung | Reject |
| NO ceilings (NO 9+ and up) | Add NO when velocity is down | Bundle flat (95.77% to 95.73%); real NO 9+ to 11+ hit 0.9–3.1 points under ask; hard throwers' ceilings about a point worse (z about 1) | Reject. Never a reason to add a NO leg |
| Tail-total and spread boosters | Veto NO Over behind a declining starter | 0.24 point per 0.15 unpriced run | Reject |
| Dabble 16-leg accuracy | Swap out a flagged pitcher leg | If a flagged leg truly runs one point low, swapping it lifts a 16-leg slip at 94.5% a leg from 40.0% to 40.4%. Unproven | Shadow tag; slip stays at 16 legs |
| Combo multiplier efficiency | None | A veto replaces a leg with another player's leg at a similar price, so the multiplier is unchanged | No change |
| Pre-bet audit | Show the flag beside any pitcher leg | Costs nothing; builds the forward sample | Shadow field |
| Post-mortem | Tag missed pitcher legs with realized velocity against baseline | Tells whether misses cluster on in-game velocity loss | Shadow field |

Stakes: the shadow stage risks $0. If the flag is ever promoted it only removes or swaps legs; it never adds dollars to a ticket.

---

## 9. Verdict and promotion criteria

**REJECT for promotion. Keep as a shadow field. Run the single-feature test before any further time is spent.**

The rejection rests on three results and one gap: bundles carrying the trend terms did not raise any 90%+ floor in three seasons; on real 2026 quotes the trend block made the model worse and the mid was better than both; the within-start mechanism showed no strikeout effect and an early-exit effect inside its noise; and the feature has never been tested alone under a clean definition.

Pre-registered gates for the prototype (thresholds fixed here, before any run):

| Gate | Test | Pass | Kill |
|---|---|---|---|
| G1 persistence | Correlation between the last start's centred change and the next start's change against the same baseline, 2023–2025 | 0.30 or higher | Below 0.15: the change is noise and the brief closes |
| G2 mechanism | Starts with centred three-start change of −1.0 mph or lower: strikeouts per batter minus as-of rate, and batters faced minus expected | Strikeout residual −1.0 point or lower, or batters faced −0.75 or lower, date-clustered z −2.5 or beyond, same sign in 2025 and 2026 | Both inside ±0.5 point and ±0.4 batter |
| G3 ladder | Baseline plus velocity change against baseline, strikeout and outs ladders, test 2025 and 2026 | Log loss lower in both seasons, pooled date-clustered z −2 or beyond, outs not worse | Either season worse |
| G4 lock zone | Flagged floors on the baseline's 90%+ set: hit minus baseline probability | −1.5 points or lower, z −2.5 or beyond, 750+ flagged legs; unflagged floors not below their previous hit rate; equal-count hit rate up 0.3 point | Residual inside ±0.75 point |
| G5 real asks | Flagged YES floors on quotes no wider than 5c: hit minus ask | −3 points or lower on 400+ flagged legs | Fewer than 400 legs: stay in shadow, no veto |
| G6 forward shadow | 2027 season, flag written at least 60 minutes before first pitch | 300+ flagged starter-games; flagged-leg Brier of the shadow probability at or below baseline; no capture after first pitch | Any post-first-pitch capture voids the sample |

Promotion to a floor veto needs G1 to G4 and G6. G5 upgrades it from "veto in the pre-bet audit" to "hard gate". A NO-ceiling or tail-total use is not on the table under any gate outcome in this document.

---

## 10. Implementation

### 10.1 Data to collect

The stored `velo_fb` cannot support a clean test of MLB-05. Add one table to the Statcast aggregation (the unexecuted draft `CLA-070_scripts/agg_statcast_v2_draft.py` already sketches a pitcher-game by pitch-type table with velocity and spin sums):

```
pv_<season>: one row per game_pk x pitcher x pitch_type
  n, v_sum, v_sumsq, spin_sum, spin_n,
  v_first15_sum, v_first15_n, v_last15_sum, v_last15_n      # by pitch order within the game, this pitch type
  first_pitch_idx, last_pitch_idx, is_starter, capture_ts_utc, source
```

Source: Baseball Savant `statcast_search/csv`, one day per request (25,000-row cap, about one request every three seconds [F, `research/mlb_specialist/PLAN.md:64`]). Four seasons is about 760 requests.

### 10.2 Feature definitions

All quantities use starts strictly before the game date. Missing stays missing.

| Field | Definition |
|---|---|
| `primary_fb_type` | Most-thrown of FF, SI, FC over the pitcher's previous 11 starts |
| `v_start` | Mean release speed of `primary_fb_type` in one start; missing below 12 such pitches |
| `v_last`, `v_l3` | `v_start` of the previous start; mean over the previous three starts (two or more present) |
| `v_base` | Mean `v_start` over the eight starts before the recent window; needs three or more, none older than 400 days |
| `d_l3_raw`, `d_last_raw` | `v_l3 − v_base`; `v_last − v_base` (baseline for the latter is starts 2 to 9 back) |
| `league_drift` | Mean of the same raw change over all starters' starts in the trailing 21 days, strictly earlier dates, shrunk with 60 pseudo-starts at zero |
| `d_l3`, `d_last` | Raw change minus `league_drift` |
| `own_sd` | Pitcher's start-to-start SD of `v_start` from earlier starts, shrunk to the league value with weight 8 |
| `z_l3`, `z_last` | `d_l3 / (own_sd / sqrt(3))`; `d_last / own_sd` |
| `spin_d_l3` | Same construction on mean spin rate of `primary_fb_type` |
| `bu_d_l3` | Same construction on spin divided by velocity (separates grip or release change from arm speed) |
| `fade_last` | First-15 minus last-15 mean velocity of `primary_fb_type` in the previous start |
| `fb_share_shift` | Change in `primary_fb_type` share of fastballs, recent window minus baseline (diagnostic for arsenal change) |
| `days_rest` | Days since previous start |

Flags (pre-registered; frozen before the first scored fold):

| Flag | Rule |
|---|---|
| `VELO_DOWN` | (`d_l3` ≤ −1.0 mph and `z_l3` ≤ −2) or (`d_last` ≤ −1.5 mph and `z_last` ≤ −2) |
| `VELO_UP` | `d_l3` ≥ +1.0 mph and `z_l3` ≥ +2 |
| `SPIN_DOWN` | `spin_d_l3` ≤ −100 rpm and absolute `d_l3` below 0.5 mph |
| `MISSING` | Any input missing; never treated as zero |

The 1.0 mph cut is five or more sampling errors of a start mean (section 6.1). Whether it is two or more of a pitcher's own outing-to-outing SDs is what `z` checks, and what gate G1 measures.

### 10.3 Pseudocode

```
for each probable starter P on slate date D (run when probables post, again 90 min before first pitch):
    starts = P's starts with date < D, newest first, from pv_<season>
    type   = argmax over {FF, SI, FC} of pitches in starts[0:11]
    v[i]   = mean speed of `type` in starts[i] if n >= 12 else missing
    recent = v[0:3]; base = v[3:11] restricted to starts within 400 days of D
    if count(recent) < 2 or count(base) < 3: write flag = MISSING; continue
    d_l3_raw = mean(recent) - mean(base)
    drift    = sum(d_l3_raw of all starters with start date in [D-21, D-1]) / (count + 60)
    d_l3     = d_l3_raw - drift
    own_sd   = sqrt((sd(earlier start means)^2 * n + LEAGUE_SD^2 * 8) / (n + 8))
    z_l3     = d_l3 / (own_sd / sqrt(3))
    flag     = VELO_DOWN / VELO_UP / SPIN_DOWN / NONE by the table above
    for each candidate leg on P (strikeouts, outs):
        p_base   = current model or mid
        p_shadow = p_base                      # until gate G3 supplies a coefficient
        write shadow row; action = "none"; stake_usd = 0
```

Ticket rules stay as they are: every Kalshi parlay keeps Protected Picks on, every YES player prop keeps `*PROT`, a Dabble slip has exactly 16 legs, and when a ceiling rung is at its exposure cap the builder moves to a different player. If a flag is ever promoted, a vetoed leg is replaced by another player's leg, never by a tighter rung on the same pitcher.

### 10.4 Shadow-output schema

One JSON line per starter per slate, `research/shadow/mlb_velo_decline/<slate_date>.jsonl`:

```
{
  "slate_date": "2027-04-02", "game_pk": 0, "pitcher_id": 0, "pitcher_name": "", "team": "", "opp": "",
  "capture_ts_utc": "", "first_pitch_utc": "", "minutes_before_first_pitch": 0, "source": "savant_statcast_search_csv",
  "primary_fb_type": "FF", "n_fb_last": 0, "n_recent_starts": 0, "n_base_starts": 0,
  "v_last": null, "v_l3": null, "v_base": null, "d_l3_raw": null, "league_drift": null, "d_l3": null, "d_last": null,
  "own_sd": null, "z_l3": null, "z_last": null,
  "spin_l3": null, "spin_base": null, "spin_d_l3": null, "bu_d_l3": null, "fade_last": null, "fb_share_shift": null, "days_rest": null,
  "flag": "VELO_DOWN | VELO_UP | SPIN_DOWN | NONE | MISSING",
  "legs": [{"venue": "kalshi | dabble", "market": "K | OUTS", "rung": 0, "side": "YES | NO", "prot": true,
            "ticker": "", "yes_bid": null, "yes_ask": null, "width": null, "p_base": null, "p_shadow": null}],
  "action": "none", "stake_usd": 0,
  "result": {"k": null, "outs": null, "bf": null, "pitches": null, "v_actual": null, "v_actual_minus_base": null, "graded_ts_utc": null}
}
```

### 10.5 Prototype

`CLA-169_scripts/cla169_velo_walkforward_proto.py` (never executed) runs stage by stage on what is on disk today:

| Stage | Output | Gate |
|---|---|---|
| A | Coverage, start-to-start SD, share of starts flagged, month-by-month league drift, persistence of a change into the next start | G1 |
| B | Next-start strikeouts per batter, batters faced, outs and floor-miss rates by velocity-change bucket, by season, date-clustered | G2 |
| C | Baseline against four velocity arms on strikeout and outs ladders, test 2024–2026; lock-zone hit, residual, Brier, equal-count hit rate; flagged-cell residuals | G3, G4 |
| D | Real 2026 Kalshi legs no wider than 5c: hit minus ask and minus mid by flag | G5 |

It uses the pooled `velo_fb`, so its first run answers "is there anything here at all" under defect 1 of section 2. After the re-pull in 10.1 only the input column changes. It reads CLA-166's per-start table for the baseline features, so both briefs are judged against the same baseline (strikeout floors 94.11% on 14,101 legs, strikeout NO ceilings 97.31% on 60,518, outs floors 94.77% on 16,733, outs NO ceilings 93.70% on 7,450 [F, `CLA-166_scripts/results.json`]).

---

## 11. Limits

- No single-feature result exists. Sections 3 to 5 are for bundles of 43 to 52 features; a small real velocity effect could be hidden inside them, in either direction.
- Section 3 standard errors are binomial and unpaired, from bucket files without dates. The compared versions share most legs, so true paired errors are smaller; date clustering would make them larger. Brier there is rebuilt from bucket means.
- Section 6 is one day and 30 starters. It measures fade inside a start, which is a different quantity from decline against earlier starts.
- Real-price evidence is strikeouts only, one season, quotes a median 15 minutes before first pitch. No Kalshi outs or earned-run panel was read here; CLA-168 reports that the stored outs pull has one market per pitcher-game near 50%, so no 90%+ outs leg exists in it [F].
- Spin rate has no multi-season evidence of any kind. Everything said about spin beyond section 6 is specification.
- The per-mph strikeout elasticity is an outside rule of thumb that could not be checked; web access is withheld in this runner.
- The CLA-166 baseline figures were read from that brief's result file and not recomputed.
- The prototype has never run. Expect small fixes.

## Appendix: reproduction

Programs, inputs and saved extracts are in `research/claude_architect/reports/CLA-169_scripts/README.md`. Saved outputs: `r_lockzone.jsonl` (section 3) and `r_within_start.json` (section 6, with per-starter rows).
