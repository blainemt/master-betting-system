# CLA-151 — Walk-Forward Validation: Arena official-scorer SOG bias (NHL-03)

Worker 6, 2026-12-26. Research only: nothing was placed, no production file was edited, no database was opened.

## 1. Verdict

**Reject as a probability adjustment and as a selection rule. Keep one logged shadow column.**

An arena effect on shots on goal (SOG) exists, but it is small (about ±1% after shrinkage, ±2% at two rinks), it does not look like scorer discretion, and adjusting for it did not improve the hit rate, calibration or Brier score of any 90%+ leg class.

| Use | Result | Decision |
|---|---|---|
| Tilt the production SOG distribution by the arena factor | Brier unchanged on all legs (+0.000002 ± 0.000021), worse on 90%+ YES floors (+0.000093 ± 0.000043), better on NO ceilings by 0.000011 | **Reject** |
| Protected YES floors (1+ SOG at 90%+) | Floors hit *less* in "high-shot" arenas (89.0% vs 95.1%), the opposite of the hypothesis. Legs the tilt added hit 87.2%; legs it removed hit 97.0% | **Reject** |
| NO ceilings (NO on 3+ / 4+ SOG at 90–95%) | Hit 90.9% in high arenas vs 93.4% in low (gap −2.6 ± 0.8 points). Right direction, but 3–5 times larger than the measured shot difference can explain, and found among about twenty cells | **Shadow only** |
| Tail-total boosters (NO Over 9.5, NO Over 8.5, NO Under 3.5) | Arena bucket rates from 2025-26 did not beat the base rate on 2026-27 in any market | **Reject** |
| Dabble 16-leg SOG legs (142 real graded legs) | "Arena-favourable" legs hit 50.0%, unfavourable 67.8%: wrong sign, tiny sample | **Reject** |
| Real Kalshi NHL points legs (2,066 graded) | No monotone relation to the arena factor | **Reject** |
| Pre-bet and post-mortem audit | Log the factor and bucket on every NHL SOG leg; never apply | **Shadow column** |

Stake impact: $0. No leg, rung, stake or slip composition changes as a result of this brief.

This agrees with CLA-068, which rejected a one-season version of the same idea "on this sample; retest on restored seasons". This brief is that retest, with three seasons of game shot totals.

## 2. The question

Catalog entry NHL-03 (`research/discovery/niche_micro_stats_catalog.md:73`) proposes that each rink's official scorer counts shots on goal more or less generously, and that an arena term "after controlling for both teams, home/away status, score and strength, shrunk toward zero" would help the Blow-Up Veto and Dabble prop legs. The catalog itself says fixed percentages for arena bias "are hypotheses to measure, not constants to hard-code" (line 111).

Three things have to be true for the idea to help a leg:

1. Arena effects on SOG exist and persist from past games to future games.
2. The persistent part is not already inside the baseline model.
3. The remaining shift is large enough to move a 90%+ leg.

Sections 4 to 8 test these in order. The first holds weakly, the second partly, the third fails.

## 3. Data used and what is missing

All numbers were computed with inline `jq`; `python3` and `duckdb` are refused in this runner, so no parquet file was read. The programs are in `CLA-151_scripts/README.md`.

| Source | Content | Rows |
|---|---|---|
| `CLA-110_scripts/tg.jsonl` (goalie game logs) | Team shots against per game, home/road flag, final total | 3,224 games: 2024-25 (1,312), 2025-26 (1,312), 2026-27 to Dec 22 (600) |
| `CLA-068_scripts/games.jsonl` (league play-by-play) | Venue name, per-skater SOG, missed and blocked attempts, goals, assists | 600 games of 2026-27 |
| `CLA-068_scripts/joined.jsonl` | Production v3 SOG distribution per skater with the realised count | 12,861 skater-games, 49 dates, Oct 21 to Dec 21 2026 |
| `CLA-088_scripts/legs_u.jsonl` | Graded unique Dabble legs | 149 NHL SOG legs, Oct 28 to Dec 17 |
| `CLA-120_scripts/kl.jsonl` | Graded real Kalshi NHL points legs with ask | 2,136 (2,066 joined) |

Limits of this data:

- **Shots are goalie-charged.** Team SOG is the opposing goalies' shots against. It differs from the play-by-play count by one shot in some games (two of four spot-checked); my reading is that shots into an empty net are the cause. The definition is the same in all three seasons.
- **Misses and blocks exist for 2026-27 only.** Multi-season play-by-play is not on disk, so the recording-signature test (section 5) has one partial season.
- **No score-state or strength control over three seasons.** The catalog asks for both; game logs do not carry them. CLA-068 applied strength-state control on 2026-27 and also found no arena effect.
- **NHL Edge shot-location files are not on disk**, so the catalog's proposed cross-check against Edge was not possible.
- **Neutral sites.** Five 2026-27 games at three neutral venues (ids 2026020182, 2026020309, 2026020321, 2026020560, 2026020577) are excluded from estimation and scoring. Prior seasons have no venue field, so a handful of neutral games remain in those home samples.
- **No Kalshi SOG series in our records.** All 2,461 NHL legs in the tracker extract (`CLA-060_scripts/ft_legs.jsonl`) are `KXNHLPTS`. I did not check Kalshi's live market list. SOG legs reach us only through Dabble.

## 4. Do arena effects exist and persist?

**Estimator.** For team X, take the total SOG by both teams in each game. The raw arena effect is the log of X's home-game mean over X's road-game mean. Using both teams' shots cancels X's own quality and, to first order, home-ice advantage.

**Within a season the spread looks real.**

| Season | SD of raw effect across 32 rinks | Sampling-noise variance | Excess variance | Implied true SD |
|---|---|---|---|---|
| 2024-25 | 3.82% | 0.00099 | 0.00047 | 2.2% |
| 2025-26 | 4.16% | 0.00104 | 0.00068 | 2.6% |
| 2026-27 (to Dec 22) | 5.40% | 0.00214 | 0.00077 | 2.8% |

**Across seasons most of it does not carry over.**

| Pair | Correlation of raw effects (32 rinks) |
|---|---|
| 2024-25 → 2025-26 | 0.13 |
| 2025-26 → 2026-27 | 0.09 |
| 2024-25 → 2026-27 | 0.09 |

If the within-season excess were a fixed property of the rink, the first correlation would be about 0.36. At 0.13 the persistent variance is about 0.00021, a persistent SD of **1.4%**. The standard error of a correlation on 32 rinks is about 0.18, so 0.13 alone is not distinguishable from zero.

Single-season values swing widely for the same rink (raw effect in %, 2024-25 / 2025-26 / 2026-27): Chicago +3.9 / −12.5 / +0.1; Ottawa +3.8 / +3.8 / −10.4; Seattle +3.4 / −1.6 / −10.8; Winnipeg −0.8 / +1.0 / −13.8; Florida +7.5 / +7.4 / −0.1. Carolina is the one steady rink: −7.7 / −5.2 / −6.4.

**Pooled over three seasons two rinks stand out.** With about 100 home and 100 road games each, the noise SD of a raw effect is about 2.0%. Carolina (−6.5%) and Florida (+6.2%) sit beyond three noise SDs; under no arena effect the expected number of such rinks among 32 is 0.07.

| Rink | Home games | Both-team SOG at home | On the road | Raw | Shrunk K=82 | Shrunk K=200 |
|---|---|---|---|---|---|---|
| CAR | 98 | 54.36 | 58.00 | −6.5% | −3.5% | −2.1% |
| VAN | 100 | 52.32 | 54.46 | −4.0% | −2.2% | −1.3% |
| NSH | 100 | 55.92 | 58.09 | −3.8% | −2.1% | −1.3% |
| CHI | 99 | 53.36 | 55.25 | −3.5% | −1.9% | −1.2% |
| NJD | 103 | 54.70 | 56.57 | −3.4% | −1.9% | −1.1% |
| WPG | 100 | 54.02 | 55.47 | −2.6% | −1.5% | −0.9% |
| DAL | 102 | 52.92 | 54.12 | −2.2% | −1.2% | −0.7% |
| … 18 rinks between −1.7% and +2.0% raw … | | | | | | |
| MIN | 99 | 57.61 | 56.05 | +2.7% | +1.5% | +0.9% |
| UTA | 98 | 55.51 | 53.68 | +3.4% | +1.9% | +1.1% |
| BUF | 99 | 57.08 | 55.09 | +3.6% | +2.0% | +1.2% |
| TBL | 101 | 55.94 | 53.82 | +3.9% | +2.1% | +1.3% |
| EDM | 101 | 57.50 | 55.07 | +4.3% | +2.4% | +1.5% |
| FLA | 97 | 57.43 | 53.99 | +6.2% | +3.4% | +2.1% |

All 32 rows are in `CLA-151_scripts/arena_table_asof_2026-12-22.json`.

**No rink persistently favours its home team.** The home-minus-visitor tilt (home team's SOG at home over on the road, minus the same ratio for opponents) averages +6.5% to +9.3%, which is ordinary home-ice advantage. Its rink-to-rink pattern correlates −0.06, +0.01 and +0.05 across seasons. The "home scorer pads the home team" version of the idea has no support.

**Shrinkage constants.** K is the number of games per side at which the raw effect is trusted halfway.

- K = 82, from 2024-25 alone (41 × 0.00099 / 0.00047). Available before any test season.
- K = 200, from the 2024-25 → 2025-26 covariance (41 × 0.00099 / 0.00021). Strictly as-of only for 2026-27 scoring.

Both are reported everywhere below, plus the unshrunk raw effect a bettor would use naively.

## 5. Is it a scorer effect?

A scorer who is generous with "on goal" turns misses into shots. That shows up as a higher on-goal share of unblocked attempts at home than on the road, for both teams. The 2026-27 play-by-play lets this be checked (league per game: 54.9 SOG, 28.4 misses, 29.9 blocks; on-goal share 0.659).

| What the prior two seasons' SOG effect predicts in 2026-27 | Correlation across 32 rinks |
|---|---|
| SOG effect | 0.13 |
| All attempts (SOG + misses + blocks) | 0.17 |
| Unblocked attempts | 0.20 |
| Missed shots | 0.10 |
| Blocked shots | −0.02 |
| **On-goal share of unblocked attempts** | **−0.01** |

The part that persists goes with attempt volume, not with the on-goal call. Carolina shows it most clearly: −6.5% in the prior two seasons, and in 2026-27 SOG −6.9%, all attempts −6.9%, misses −6.6%, blocks −7.3%, on-goal share −0.1%. Every event type is down by the same amount. That is either real game flow at that rink or a uniform undercount of every attempt; it is not discretion over what counts as on goal.

Within 2026-27 alone the on-goal share effect has an SD of 3.7% against 2.4% of binomial noise, and it correlates 0.71 with the same season's SOG effect. That correlation is partly mechanical (the same shot counts are in both numbers) and it is not predicted by prior seasons, so I do not read it as a stable scorer trait.

The data on disk cannot separate "real" from "recorded" for the volume effect. For prediction it does not matter: either way the question is whether it carries forward.

## 6. Walk-forward test on team shots

**Design.** Test games are every non-neutral game of 2025-26 and 2026-27 (1,907 games); each has at least one full prior season. Everything for a game on date *d* uses only games on earlier dates.

- Baseline: each team's shots for and against per game (current season weight 1, earlier seasons 0.35, ten prior games at 27.7), home and away multipliers 1.0164 and 0.9836 from 2024-25. Predicted home SOG = 1.0164 × for_H × against_A / 27.7, and likewise for the visitor.
- Arena adjustment: a team's season rates already contain half of its own rink's effect, so the correction for a game at H's rink is **V = 0.5 × (e_H − e_A)** on the log scale, for both sides.
- Score: regress the log of actual over predicted game SOG on V. A slope of 1 means the adjustment is correctly sized; 0 means it carries nothing. Standard errors are clustered by date.

| Shrinkage | Seasons | Slope ± SE | SD of V | RMSE of log residual, baseline → adjusted |
|---|---|---|---|---|
| K = 82 | 2025-26 | 0.72 ± 0.42 | 1.01% | 0.14818 → 0.14803 |
| K = 82 | 2026-27 | 0.53 ± 0.59 | 1.05% | 0.14536 → 0.14534 |
| K = 82 | both | **0.65 ± 0.34** | 1.03% | 0.14731 → 0.14720 |
| K = 200 | both | 1.14 ± 0.61 | 0.58% | 0.14731 → 0.14716 |
| Raw, no shrinkage | both | 0.30 ± 0.15 | 2.30% | 0.14731 → 0.14802 (worse) |
| Naive: tonight's rink only, e_H (K = 82) | both | 0.09 ± 0.24 | 1.42% | 0.14731 → 0.14787 (worse) |

Bucket view (K = 82):

| V bucket | Games | Mean V | Actual SOG | Baseline | Actual ÷ baseline |
|---|---|---|---|---|---|
| Low (≤ −0.8%) | 418 | −1.40% | 54.61 | 56.16 | 0.972 |
| Middle | 1,075 | −0.01% | 54.91 | 55.85 | 0.983 |
| High (≥ +0.8%) | 414 | +1.37% | 55.90 | 56.12 | 0.996 |

Reading:

- The matchup adjustment has the right sign and roughly the right size (slope 0.65 to 1.14, about two standard errors from zero). The bucket ratios spread by 2.4% for a 2.8% spread in V.
- The gain is negligible: the adjusted model removes about 0.15% of the residual variance. A game total of 55 shots has a one-game SD of about 8; the arena term moves the expectation by about 0.8 shots in the outer buckets and by 1.9 shots for the most extreme pairing (Carolina visiting Florida).
- The unshrunk factor and the "tonight's rink" shortcut both make predictions worse. Anyone applying a published rink percentage directly would lose accuracy.
- By side, the visitor's shots respond (1.12 ± 0.48) and the home team's do not (0.17 ± 0.52). The two are not significantly different. If it holds, it points to how the home team defends at home rather than to a scorer who inflates everyone.

A first pass used a different split (0.5 × e_H for the home side, e_H − 0.5 × e_A for the visitor) and gave 0.36 ± 0.31 on game totals. That form is wrong for a baseline with an opponent term; it is reported so the search is visible.

## 7. Walk-forward test on skater legs

**Design.** The baseline is the production v3 SOG distribution for each skater-game (CLA-068 extract), 49 slates from Oct 21 to Dec 21 2026. The arena factor for each game uses only earlier dates, pooling 2024-25, 2025-26 and 2026-27 to date. The adjusted distribution is the production one tilted by exp(V): p′(x) ∝ p(x) · exp(V·x). The elasticity is fixed at 1; nothing was fitted on these slates.

Legs are every rung k = 1…6 of every skater-game. A **floor** is YES on k+ where production says P(k+) ≥ 0.90. A **ceiling** is NO on k+ where production says P(k+) ≤ 0.10. Three forms of V were scored:

- (i) own-rate form: home skater 0.5 × e_H, road skater e_H − 0.5 × e_A. Primary, fixed before scoring.
- (ii) matchup form: 0.5 × (e_H − e_A), the right one if production's opponent term already carries the opponent's rink.
- (iii) naive: e_H.

### 7.1 Mean shots

Production under-forecasts SOG by 3.1% overall on these slates (actual ÷ expected 1.031). Against that, by arena bucket (form i, K = 82):

| V bucket | Skater-games | Actual SOG | Expected | Ratio ± SE |
|---|---|---|---|---|
| ≤ −1.2% | 1,592 | 2,463 | 2,388 | 1.031 ± 0.023 |
| −1.2% to −0.4% | 2,710 | 3,994 | 4,026 | 0.992 ± 0.018 |
| −0.4% to +0.4% | 3,680 | 5,766 | 5,497 | 1.049 ± 0.017 |
| +0.4% to +1.2% | 3,073 | 4,737 | 4,556 | 1.040 ± 0.021 |
| ≥ +1.2% | 1,806 | 2,700 | 2,597 | 1.040 ± 0.029 |

Slope of the residual on V: form (i) 0.65 ± 0.68, form (ii) 1.06 ± 0.83, form (iii) 0.26 ± 0.58; with K = 200, form (i) 1.27 ± 1.15; raw 0.42 ± 0.37. None is distinguishable from zero, and none is distinguishable from one. Forty-nine slates cannot settle a ±1% effect.

### 7.2 Hit rate, calibration and Brier on 90%+ legs

Form (i), K = 82, all 12,861 skater-games:

| Leg class | Legs | Dates | Hit rate | Predicted, production | Predicted, tilted | Brier, production | Brier, tilted | Change ± SE |
|---|---|---|---|---|---|---|---|---|
| Floors, YES 1+ at ≥ 90% | 1,039 | 48 | 93.26% | 92.79% | 92.77% | 0.0622 | 0.0623 | +0.000093 ± 0.000043 |
| Ceilings, NO k+ at ≥ 90% | 36,801 | 49 | 96.85% | 97.26% | 97.26% | 0.0296 | 0.0296 | −0.000011 ± 0.000004 |
| All rungs 1+ to 6+ | 77,166 | 49 | 25.32% | 24.53% | 24.54% | 0.1122 | 0.1122 | +0.000002 ± 0.000021 |

| Variant | Floors | Ceilings | All rungs |
|---|---|---|---|
| K = 200 | +0.000054 ± 0.000026 | −0.000007 ± 0.000003 | −0.000003 ± 0.000012 |
| Raw, no shrinkage | +0.000185 ± 0.000080 | −0.000016 ± 0.000008 | +0.000032 ± 0.000039 |
| Form (ii), K = 82 | +0.000045 | −0.000005 | −0.000011 |
| Form (iii), K = 82 | +0.000146 | −0.000006 | +0.000013 |

Every floor entry is positive (worse). The ceiling entries are negative but in the sixth decimal place: the tilt moves a leg probability by about 0.3 points in the outer buckets, so it cannot change Brier materially. Every 90%+ floor in the production distribution is a 1+ rung; there are no 2+ floors at 90%.

**Legs that cross the 90% line because of the tilt** are the only legs whose selection would change:

| Variant | Floors added: n, hit | Floors removed: n, hit | Ceilings added: n, hit | Ceilings removed: n, hit |
|---|---|---|---|---|
| K = 82 | 39, 87.2% | 33, 97.0% | 162, 88.3% | 173, 89.0% |
| K = 200 | 22, 90.9% | 19, 100% | 91, 84.6% | 108, 89.8% |
| Raw | 64, 90.6% | 65, 98.5% | 303, 88.1% | 331, 89.7% |

In all three variants the tilt brings in legs that hit less often than the legs it pushes out. Samples are small, but there is no variant in which the swap helps.

### 7.3 Bucket tables

Form (i), K = 82. Low is V ≤ −0.8%, high is V ≥ +0.8%.

| Class | Arena bucket | Legs | Hit rate | Production | Tilted |
|---|---|---|---|---|---|
| Floor, YES 1+ | Low | 271 | 95.20% | 92.69% | 92.36% |
| | Middle | 547 | 93.97% | 92.79% | 92.80% |
| | High | 221 | 89.14% | 92.89% | 93.20% |
| Ceiling, 90–95% | Low | 1,839 | 93.47% | 92.69% | 93.03% |
| | Middle | 4,315 | 91.59% | 92.68% | 92.67% |
| | High | 1,815 | 90.85% | 92.70% | 92.34% |
| Ceiling, 95–98% | Low | 2,057 | 97.03% | 96.63% | 96.82% |
| | Middle | 4,842 | 95.97% | 96.68% | 96.67% |
| | High | 2,008 | 95.97% | 96.69% | 96.50% |
| Ceiling, 98%+ | Low | 4,609 | 99.31% | 99.36% | 99.40% |
| | Middle | 10,630 | 99.05% | 99.35% | 99.35% |
| | High | 4,686 | 99.13% | 99.38% | 99.33% |

Ceilings by rung (all arenas): NO 2+ 83 legs, 89.2% against 92.0% predicted; NO 3+ 4,054, 92.2% against 93.7%; NO 4+ 8,732, 95.7% against 96.2%; NO 5+ 11,431, 97.4% against 97.7%; NO 6+ 12,500, 98.7% against 98.8%. Production is 0.1 to 1.4 points overconfident on SOG ceilings at 3+ and above (2.8 points on the 83 NO 2+ legs), regardless of arena. That is larger than anything the arena term does.

### 7.4 The one cell that is not null

High-minus-low gaps in hit rate (neutral sites excluded; date-clustered SE, arena-clustered in brackets):

| Class | Form (i) | Form (ii) | Form (iii) |
|---|---|---|---|
| Floors, YES 1+ | −6.1 ± 2.5 [2.7] | −0.9 ± 2.2 | −4.7 ± 2.1 |
| Ceilings 90–95% | **−2.6 ± 0.7 [0.8]** | −1.3 ± 0.7 | −1.4 ± 0.6 |
| Ceilings 90–95%, Oct 21–Nov 20 | −3.4 ± 0.9 | −1.7 ± 1.0 | −1.7 ± 1.0 |
| Ceilings 90–95%, Nov 21–Dec 21 | −1.9 ± 1.1 | −0.8 ± 1.1 | −1.1 ± 0.8 |
| Ceilings 95–98% | −1.0 ± 0.6 | −0.6 ± 0.6 | −0.6 ± 0.6 |
| All ceilings | −0.9 ± 0.3 | −0.5 ± 0.3 | −0.4 ± 0.3 |

The ceiling gap under form (i) is in the hypothesised direction, holds in both halves, and survives dropping any single rink (range −3.0 to −2.3). I still do not promote it, for four reasons:

1. **It is too big for its cause.** In this band a 2.6-point change in a 3+ rung needs about a 10% difference in a skater's expected shots. The two buckets differ by about 3% in V, and the measured difference in actual-over-expected shots is 1.8% ± 2.7%.
2. **Floors contradict it.** If high-arena games had more shots, YES 1+ floors would hit more there. They hit 6.1 points less. Both leg types doing worse in one bucket and better in the other is not a shift in shot volume.
3. **The per-rink table has no gradient.** Carolina, the lowest rink, hit 90.6%; Florida, the highest, 91.7%; Chicago 95.2%, Utah 89.9%, Calgary 94.4%.
4. **It was found by looking.** About twenty cells were examined across three forms, three bands and two halves. One at three standard errors is unremarkable.

As a rule it would also do little: dropping high-bucket ceilings in the 90–95% band lifts the kept set from 91.85% to 92.15% and costs 23% of the legs.

## 8. Real legs

### 8.1 Dabble SOG legs

142 of 149 graded unique legs joined to a game (seven have no team). These are near-coin-flip lines (1.5 and 2.5), not 90% legs; they are the only real SOG legs on disk.

| Group | Legs | Hit rate | Mean model probability |
|---|---|---|---|
| "Less" legs, low-shot rink (e_H ≤ −0.5%) | 46 | 56.5% | 64.1% |
| "Less" legs, middle | 31 | 61.3% | 66.8% |
| "Less" legs, high-shot rink (e_H ≥ +0.5%) | 35 | 60.0% | 65.2% |
| Arena-favourable, form (ii) | 54 | 50.0% | 61.9% |
| Arena-unfavourable, form (ii) | 59 | 67.8% | 66.4% |
| Arena-favourable, form (i) | 53 | 56.6% | 63.7% |
| Arena-unfavourable, form (i) | 48 | 66.7% | 65.4% |

"Favourable" means a Less leg with V ≤ −0.4% or a More leg with V ≥ +0.4%. The favourable legs did worse. The standard error of each difference is about 9 points, so this is no evidence either way, and certainly none for an arena veto. The larger fact in this table is the standing one: Less legs hit 5 to 8 points below the model in every arena bucket.

### 8.2 Kalshi points legs

SOG has no direct path to points, but points legs are the NHL player props we actually place, so the arena factor was checked against them (2,066 graded legs, Dec 3–21).

| NO 2+ points, by tonight's rink | Legs | Dates | Hit | Ask | Hit − ask ± SE |
|---|---|---|---|---|---|
| Low-shot rink | 379 | 12 | 79.2% | 83.9% | −4.7 ± 2.0 |
| Middle | 668 | 13 | 86.5% | 84.2% | +2.4 ± 1.8 |
| High-shot rink | 458 | 11 | 86.7% | 84.3% | +2.4 ± 2.7 |

By matchup form (ii), all NO legs: low −1.3 ± 2.1 (451), middle −1.2 ± 1.6 (956), high +1.4 ± 2.0 (605). NO legs with an ask of 90c or more: low −4.3 ± 3.5 (152), middle −0.2 ± 1.3 (250), high −3.3 ± 2.2 (201). Only 54 YES legs joined.

There is no consistent relation. The one cell beyond two standard errors (low-shot rinks under-hitting) is the opposite of what fewer recorded shots would imply, and it disappears in the matchup form.

### 8.3 Assists per goal

Scorers also award assists, which would reach points legs directly. In 2026-27 the league averages 1.686 assists per goal; home teams 1.700, visitors 1.671. The rink-level home-minus-road difference has an SD of 0.059 against 0.079 expected from sampling alone. No rink-specific assist generosity is detectable in one partial season.

## 9. Tail-total boosters

A scorer cannot create goals, but a real pace effect could. Game totals by the as-of rink factor (K = 82, test seasons 2025-26 and 2026-27):

| Rink bucket (e_H) | Games | Goals per game | NO Over 9.5 | NO Over 8.5 | NO Under 3.5 | NO Under 2.5 |
|---|---|---|---|---|---|---|
| Low (≤ −1%) | 469 | 6.32 | 92.8% | 80.8% | 88.1% | 97.7% |
| Middle | 966 | 6.26 | 93.2% | 81.6% | 87.4% | 96.6% |
| High (≥ +1%) | 472 | 6.29 | 91.7% | 83.7% | 87.9% | 96.8% |

Walk-forward: bucket rates learned on 2025-26 (1,312 games), scored on 2026-27 (595 games) against the 2025-26 base rate.

| Market | 2026-27 hit rate | Brier, base rate | Brier, arena buckets | Change ± SE |
|---|---|---|---|---|
| NO Over 9.5 | 92.3% | 0.0714 | 0.0714 | +0.00005 ± 0.00012 |
| NO Over 8.5 | 81.5% | 0.1507 | 0.1515 | +0.00081 ± 0.00053 |
| NO Under 3.5 | 88.7% | 0.1002 | 0.1003 | +0.00009 ± 0.00018 |

Arena buckets are worse than the base rate in all three markets. Reject for boosters.

## 10. Effect on each priority

| Priority | Finding |
|---|---|
| Protected star floors | No Kalshi SOG series in our records, so no *PROT SOG floor exists to improve. On production distributions the arena tilt made 90%+ floors worse. No change. |
| Right-tail breakouts | The arena term moves expected shots by about ±1%; a right-tail rung moves by about 0.3 points. Not a breakout signal. |
| Extreme tail-total and spread boosters | Null on NO Over 9.5, NO Over 8.5 and NO Under 3.5. |
| Dabble 16-leg accuracy | Wrong sign on 142 real legs, within noise. Slips stay at exactly 16 legs; no arena veto. |
| Combo multiplier efficiency | Not applicable: no SOG leg enters a Kalshi combo, and the points-leg check was null. |
| Pre-bet and post-mortem audit | Log the factor and bucket (section 11). A separate, existing settlement note matters more for SOG legs: ESPN and the league box disagree on a skater's SOG in 1.39% of skater-games (CLA-112), so the audit should record which feed graded each SOG leg. |

Standing rules are untouched: NHL is one of the six core sports and nothing else was examined; every Kalshi parlay keeps Protected Picks enabled and *PROT on every YES player prop; Dabble slips stay at exactly 16 legs; when a safer ceiling rung is at its exposure cap, the builder switches player rather than tightening the rung. Hit probability and calibration, not quote value, decided the verdict.

## 11. Implementable output (shadow only)

### 11.1 Feature definition

For game *g* with home team H, visitor A, date *d*:

```
T_g      = home SOG + away SOG                       (goalie-charged shots)
For team X, over non-neutral games on dates < d, seasons 2024-25 onward, equal weight:
  nH, HT = count and sum of T over X's home games
  nR, RT = count and sum of T over X's road games
raw_X    = ln( (HT/nH) / (RT/nR) )
n_X      = 2·nH·nR / (nH + nR)
e_X      = raw_X · n_X / (n_X + K)     K = 200 (sensitivity K = 82); e_X = 0 if nH < 5 or nR < 5
arena_v_matchup = 0.5 · (e_H − e_A)
arena_v_own     = 0.5 · e_H            for a home skater
                = e_H − 0.5 · e_A      for a road skater
arena_bucket    = "low" if arena_v_own ≤ −0.008, "high" if ≥ +0.008, else "mid"
```

Do not use raw_X or e_H alone: both made out-of-sample predictions worse (section 6).

### 11.2 Pseudocode

```
state = running (nH, HT, nR, RT) per team
for each date d in order:
    for each game g on d:                 # read state first
        e_H, e_A = shrink(state[H]), shrink(state[A])
        emit feature row for g
    for each finished non-neutral game g on d:   # then update
        state[H].home += T_g ; state[A].road += T_g

for each NHL SOG leg (player p, rung k, side s) on tonight's slate:
    v      = arena_v_own(p)
    p_prod = production P(leg)
    p_tilt = P(leg) under pmf'(x) ∝ pmf(x)·exp(arena_v_matchup · x)
    write shadow row; DO NOT change p_prod, the rung, the stake or the slip
```

A Python version with a self-test is in `CLA-151_scripts/cla151_arena_sog_shadow.py`. It has **not been executed** (the runner refuses Python); run `--selftest` before relying on it.

### 11.3 Shadow-output schema

One JSON line per NHL SOG leg considered, written before puck drop.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `"cla151-v1"` |
| `asof_utc` | string | Time the row was written; must precede puck drop |
| `game_id`, `home`, `away` | int, string, string | League game id and team codes |
| `neutral_site` | bool | True suppresses the feature (all arena fields 0) |
| `athlete_id`, `is_home` | string, bool | Player and side |
| `stat`, `rung`, `side` | string, int, string | `shots_on_goal`, k of k+, `yes`/`no` (Dabble More/Less mapped) |
| `venue_book` | string | `dabble` or `kalshi` |
| `arena_e_home`, `arena_e_away` | float | Shrunk log effects, K = 200 |
| `arena_v_matchup`, `arena_v_own` | float | Section 11.1 |
| `arena_bucket` | string | `low` / `mid` / `high` |
| `n_home_games` | int | Home games behind `arena_e_home` |
| `p_prod` | float | Production probability of the leg as bet |
| `p_shadow_tilt` | float | Same after the tilt |
| `applied` | bool | Always `false` |
| `grade_feed` | string | Feed that graded the leg (`espn` / `league`), filled after the game |
| `result` | int or null | 1 hit, 0 miss, null until graded |

### 11.4 Promotion criteria

Review at the end of the 2026-27 regular season. Criteria 1, 2, 3 and 5 use forward rows only (dates after Dec 22 2026); criterion 4 may pool the 49 slates already scored. The 712 regular-season games still to play are roughly 100 slates. Forward rows alone would give a mean-shot slope SE near 0.5; pooled with the slates already scored, near 0.4, enough to tell one from zero.

Promote the **NO-ceiling flag** (skip or down-rank NO SOG ceilings in the high bucket) only if all of these hold on forward data:

1. At least 1,500 graded ceiling legs in the 90–95% band in each of the low and high buckets, over at least 80 slates.
2. High-minus-low hit-rate gap of −1.5 points or more negative, with an arena-clustered z of −2.5 or beyond, on forward rows alone.
3. The floor gap has the consistent sign: YES 1+ floors in the high bucket hit no worse than 1 standard error below the low bucket.
4. The slope of actual-over-expected shots on `arena_v_own` is between 0.5 and 1.5 with z ≥ 2.
5. The gap is negative in each half of the forward window.

Promote the **probability tilt** only if, in addition, tilted Brier on 90%+ legs is lower than production with a date-clustered z of −2 or beyond, and the legs it adds to the 90%+ set hit at least as often as the legs it removes (at least 100 of each).

Applying it to **real slips** needs one more gate: at least 300 graded real SOG legs (Dabble, or a Kalshi SOG series if one lists) with favourable-minus-unfavourable hit rate of +3 points or more.

Stop logging and close the item if, at that review, the slope's z is below 1 and the ceiling gap is inside ±1 point.

## 12. Limitations

- **One season of skater legs.** The 49 slates cannot resolve a ±1% effect on mean shots (slope SE 0.68). The rejection rests on the size of the effect and on Brier and flips going the wrong way, not on proof of zero.
- **No score or strength control across seasons.** A real pace effect and a counting effect are mixed in the estimate.
- **The scorer cannot be identified.** The league files name no scorer; a rink effect also absorbs how the home team plays at home. Section 5 suggests the latter matters more.
- **Production already has an opponent term** whose handling of rink effects I did not read in code. Forms (i) and (ii) bracket the two cases; neither helps.
- **Goalie-charged shots** differ slightly from the skater totals that settle props.
- **Dabble sample** is 142 legs on 15 dates, at coin-flip lines.
- **About twenty leg cells were examined.** The single cell beyond three standard errors (section 7.4) should be read with that in mind.

What would change the verdict: multi-season play-by-play with venue, misses and blocks restored to disk (a real recording-signature test and three seasons of skater legs), or the forward criteria in section 11.4 being met.

## 13. Files

All under `research/claude_architect/reports/CLA-151_scripts/`:

| File | Content |
|---|---|
| `README.md` | Build programs and method notes |
| `g3.jsonl` | 3,224 games, three seasons: home and away SOG, total goals |
| `neutral.jsonl` | Five neutral-site games of 2026-27 |
| `wf_state.jsonl` | Each game with both teams' prior home/road shot sums by season |
| `wf_feat.jsonl` | Each game with as-of arena effects (raw, K = 82, K = 200) and baseline shot predictions |
| `arena_table_asof_2026-12-22.json` | Current factor for all 32 rinks |
| `sk.jsonl` | 12,861 skater-games: production SOG distribution, outcome, side, arena terms |
| `gsmb.jsonl` | 2026-27 per-game SOG, misses, blocks |
| `dab.jsonl` | 149 Dabble SOG legs with arena terms |
| `cla151_arena_sog_shadow.py` | Unexecuted prototype with `--selftest` |
