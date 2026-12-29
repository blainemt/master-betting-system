# CLA-145: Walk-forward validation of the exact self-created share of all shot attempts

Claude Architect, Worker 2. Written 2026-12-26 (Pacific). Research and shadow only: no production code edited, no database opened, no orders, no RFQs, no commits.

Catalog item: NBA-08 in `research/discovery/niche_micro_stats_catalog.md:62` ("Self-created attempts / all attempts, including misses", status NEEDS SCRAPER, intended for 90%+ Protected YES floors and the Dabble 16-leg slip).

## 1. Verdict

**Reject for promotion. Do not build the NBA-08 scraper. Keep the free twin as a shadow and post-mortem field only.**

1. The exact statistic is not on disk. I built the closest free twin from ESPN play-by-play (344 games, 60,260 attempts): unassisted makes are exact, and each miss is assigned the league unassisted rate of its ESPN shot type, computed from earlier dates only.
2. The twin is a good measurement. It correlates 0.957 with the paid Basketball Index "Overall Shot Creation" grade, 0.89 between season halves, and it does not move when the assumption about misses is changed (r = 1.000 under a 1.25 odds shift).
3. It carries almost no information beyond the free unassisted-make proxy already listed under NBA-07 (r = 0.971 at the player-game level, 0.982 at the season level).
4. Out of sample it improves nothing. Across 28 test dates, adding it to a points model changed the Brier score of 90%+ floors by less than 0.00001 (standard error 0.00001; 1,770 legs) and of 90%+ NO ceilings by +0.0001 ± 0.0001 (6,154 legs). Right-tail 30+ rungs: −0.0001 ± 0.0001 (3,621 legs).
5. Against real Kalshi asks (quote width under 5 cents, Dec 3–25) it does not separate YES floors. One contrast on points NO legs (high-creation players under-hit the ask by 4.2 points) disappears once the player's scoring average, the ask and the rung are controlled (−1.1 ± 1.4 points per SD), and sits entirely in 20 legs at the 35+ rung.
6. Team-level self-created share does not predict NBA totals against the close once teams are treated as the unit (30 teams, t = 1.1), and it does not improve walk-forward tail-total legs.
7. The part an exact feed would add, the self-created share of misses, was null on every real-leg cell and changed sign across walk-forward folds.

No stake, gate or probability change is proposed: $0 of exposure moves on this brief. The standing rules (Protected Picks on, *PROT on every YES player prop, 16-leg Dabble slips, switch player rather than tighten a capped ceiling rung) are unaffected.

Two side observations for the audit queue, neither a promotion (section 10): the BP-87 points NO window at 35+ has thin and unfavourable real-leg evidence (12 of 20 at asks of 90–93 cents), and the top third of games by team self-created share ran 6.0 ± 2.4 points over the close, which fails the team-level check.

## 2. Scope, data and limits

| Item | Source | Size |
|---|---|---|
| Shot-level play-by-play | `data/raw/nba_v2/summary/*.json` (ESPN) | 344 games, 2026-10-20 to 2026-12-25, 49 Pacific dates |
| Player box lines | `CLA-140_scripts/pg140.jsonl` | 7,578 player-games |
| Real Kalshi legs (tracker, production `cp`, bid, ask, result) | `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 legs, Dec 3–25, 15 slate dates; 9,892 joined |
| Placed *PROT legs | `CLA-102_scripts/prot_yes_joined.jsonl` | 100 points legs, 68 joined |
| Graded Dabble legs | `CLA-088_scripts/legs_u.jsonl` | 476 NBA legs, 175 joined |
| NBA closing totals and walk-forward tail legs | `CLA-085_scripts/nba_feat.jsonl`, `nba_wf_legs.jsonl` | 188 games with a team twin; 147 test games |
| Paid creation grades (one snapshot, Dec 26) | `CLA-093_scripts/feed_players.jsonl` | 165 players joined; used as a same-date cross-check only |

Limits that shape every number below:

- **The exact share is not measurable here.** Free play-by-play records whether a made shot was assisted; it says nothing about whether a miss came off a pass. True tracking labels (dribbles, touch time) are not on disk. Everything is a twin.
- **Sport scope.** The statistic exists only for the NBA among the six core sports; the other five are out of scope by construction, and no non-core sport was touched.
- **One season, short windows.** 35 feature dates, 28 test dates, 15 real-leg dates.
- **Tooling.** Python and DuckDB are refused in this runner, so all work is single-line `jq`. The Python port in the scripts folder has not been executed.
- **Scaling constants.** The standardising constants and the two tercile cuts (0.19, 0.34) come from the whole feature sample. They use no outcomes.

## 3. Exact feature definitions

All features use only games that finished before the prediction date.

**Step 1, shot rows.** Every play with `shootingPlay` and 2 or 3 points attempted. Shooter = first participant. Made = `scoringPlay`. Assisted = made and the text contains " assists". Type = ESPN `type.text` (52 values). Dropped: end-of-period heaves and "No Shot" rows, which are not in the player box. Play-by-play attempts equal the box on 7,548 of 7,578 player-games and are within one on 7,577.

**Step 2, league rate by shot type, as of date d.**
`u_d[type] = unassisted makes / makes` over all games on dates before d. Tips and putbacks are excluded. A type with fewer than 30 earlier makes uses 0.30.

**Step 3, player-game self-created attempts.**
`sc = unassisted non-tip makes + Σ over non-tip misses of u_d[type of the miss]`

**Step 4, features over the player's previous 20 games** (minimum 8 earlier games, 15 mean minutes, 60 attempts):

| Field | Definition |
|---|---|
| `scs` | Σ sc / Σ FGA. The twin of NBA-08. Tips and putbacks stay in the denominator and out of the numerator |
| `um` | unassisted non-tip makes / non-tip makes. The free proxy from NBA-07 |
| `scm` | Σ u_d[type] over misses / non-tip misses. The part only an attempt-level statistic can see |
| `scm − um` | miss-side gap: what misses add beyond makes |
| `scd` | descriptor-only twin: Σ u_d[type] over all non-tip attempts / FGA (ignores the assist flag) |
| `sc36` | self-created attempts per 36 minutes |
| `sc3s` | self-created share of three-point attempts (null under 20 threes) |

Tier cuts used throughout: low `scs < 0.19`, mid `0.19–0.34`, high `≥ 0.34`.

### What the shot types say

| ESPN shot type | Attempts | Makes | Unassisted share of makes |
|---|---:|---:|---:|
| Jump Shot | 18,136 | 6,619 | 3.1% |
| Pullup Jump Shot | 7,191 | 2,739 | 51.8% |
| Driving Layup Shot | 4,894 | 2,359 | 51.5% |
| Driving Floating Jump Shot | 3,583 | 1,568 | 52.5% |
| Step Back Jump Shot | 3,147 | 1,179 | 62.2% |
| Running Layup Shot | 2,049 | 1,188 | 35.9% |
| Running Jump Shot | 1,862 | 663 | 5.3% |
| Driving Finger Roll Layup | 1,483 | 882 | 59.9% |
| Cutting Layup Shot | 1,345 | 877 | 0.7% |
| Fade Away Jump Shot | 1,290 | 503 | 64.6% |
| Turnaround Fade Away Jump Shot | 989 | 395 | 77.7% |
| Cutting Dunk Shot | 713 | 636 | 0.8% |
| Alley Oop Dunk Shot | 587 | 530 | 0.0% |
| Tip Shot, putbacks (kept out of the numerator) | 2,782 | 1,585 | 100% |

The plain "Jump Shot" label is almost purely catch-and-shoot, so the type of a miss carries most of the information the assist flag carries on a make. The rates are stable: between Nov 4 and Dec 25 the as-of values moved from 0.032 to 0.031 (Jump Shot), 0.529 to 0.518 (Pullup), 0.530 to 0.516 (Driving Layup) and 0.650 to 0.621 (Step Back).

Caveat: ESPN credits an assist on about half of made pull-up and driving shots. "Unassisted" is the scorer's convention, not a dribble-count definition.

## 4. Is the twin a valid stand-in?

Player-game feature table: 2,862 rows, 280 players, Nov 4 to Dec 25. Mean `scs` 0.275; 10th, 33rd, 50th, 67th and 90th percentiles 0.112, 0.191, 0.265, 0.339, 0.460.

| Check | Result |
|---|---|
| Correlation with the paid "Overall Shot Creation" grade (165 players, 150+ attempts) | twin 0.957; free proxy 0.946; descriptor-only 0.920 |
| Correlation with paid "Self-Created Shot Making Efficiency" | 0.235 (a different quantity: efficiency, not share) |
| Split-half persistence (106 players, 75+ attempts in each half, split Nov 23) | twin 0.890; free proxy 0.839; miss-side share 0.857 |
| Predicting tonight's realised share (1,925 player-games with 8+ attempts) | twin 0.748; free proxy 0.721; descriptor-only 0.735 |
| Twin vs free proxy | 0.971 (player-game), 0.982 (season) |
| Twin vs scoring volume | 0.565 with points mean, 0.608 with attempts per game |
| Sensitivity: misses 1.25 times likelier (in odds) to be self-created than makes of the same type | level moves 0.316 to 0.334; correlation with the base twin 1.000 |

By vendor role the twin orders players as expected: Primary Ball Handler 0.431 (23 players), Shot Creator 0.398 (68), Movement Shooter 0.217 (35), Stationary Shooter 0.163 (13), Roll + Cut Big 0.158 (8), Stretch Big 0.131 (4). Highest: Gilgeous-Alexander 0.614, Jerome 0.607, Doncic 0.560, Cunningham 0.535, Brunson 0.533. Lowest: Kessler 0.081, Jalen Smith 0.083, Carter Jr. 0.091.

Reading: the twin measures shot creation well, slightly better than the free proxy, and it is insensitive to the one assumption an exact feed would replace. An exact feed can differ from it mainly by a level shift.

## 5. Walk-forward test on points rungs

**Design.** For each feature row and each rung k in {5, 10, …, 40}: `z = (k − 0.5 − m20) / (1.6·sqrt(m20 + 1))`. Floors are rungs with z ≤ −0.7; ceilings and breakouts are rungs with 0.7 ≤ z ≤ 4. The 35 feature dates form five blocks of seven; block 0 trains only, and each later block is predicted by a model fitted on all earlier blocks (28 test dates, Nov 11 to Dec 25).

Base model (logistic, ridge 0.5): intercept, z, z², log mean, recent-minutes change, minutes level, relative SD of points, start share. Arms: **A1** base + free proxy; **A2** base + twin; **A3** base + free proxy + miss-side gap; **A4** base + twin + twin × z.

Brier differences are arm minus base, in units of 0.0001, with date-clustered standard errors. Negative is better.

### 5.1 YES floors

3,555 out-of-fold legs, 230 players. Hit rate 0.898.

| Set | Legs | Hit | Base p | Brier base | A1 Δ | A2 Δ | A3 Δ | A4 Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All floors | 3,555 | 0.898 | 0.885 | 0.0868 | −0.2 ± 1.1 | +0.1 ± 0.6 | −1.1 ± 2.1 | +1.0 ± 1.5 |
| Base p ≥ 0.90 | 1,770 | 0.964 | 0.959 | 0.0339 | 0.0 ± 0.3 | 0.0 ± 0.1 | −0.4 ± 0.7 | +0.5 ± 0.4 |

Calibration buckets (base probability):

| Base p | Legs | Hit | Base p | Twin-arm p | Brier base | Brier twin arm |
|---|---:|---:|---:|---:|---:|---:|
| under 0.80 | 703 | 0.790 | 0.752 | 0.752 | 0.1686 | 0.1686 |
| 0.80–0.90 | 1,082 | 0.860 | 0.851 | 0.851 | 0.1202 | 0.1202 |
| 0.90–0.95 | 680 | 0.937 | 0.927 | 0.927 | 0.0594 | 0.0593 |
| 0.95+ | 1,090 | 0.982 | 0.978 | 0.978 | 0.0180 | 0.0180 |

90%+ floors by twin tier:

| Tier | Legs | Players | Hit | Base p | Twin-arm p | A2 Δ |
|---|---:|---:|---:|---:|---:|---:|
| Low (< 0.19) | 172 | 24 | 0.953 | 0.935 | 0.938 | −1.2 ± 1.2 |
| Mid | 558 | 52 | 0.966 | 0.956 | 0.957 | −0.4 ± 0.2 |
| High (≥ 0.34) | 1,040 | 72 | 0.965 | 0.964 | 0.963 | +0.4 ± 0.3 |

90%+ floors by rung: 5+ 1,152 legs, hit 0.973 (base 0.964); 10+ 451, 0.947 (0.955); 15+ 148, 0.946 (0.934); 20+ and 25+ 19 legs, all hit.

Decision-level checks:

- The twin moved the probability by 0.003 on average (0.001 inside the 90%+ set, 0.036 at most).
- It pushed 18 legs below 0.90, and all 18 hit. It lifted 9 legs above 0.90, and 6 hit. The free proxy did the same (28 pushed out, all hit; 17 lifted in, 14 hit).
- Sixteen highest-probability floors per slate (448 legs): base 6 misses, twin arm 6, free proxy 7. One rung per player (443 legs): base 35 misses, twin arm 36.
- Fitted twin coefficient: −0.03, −0.03, −0.04, −0.07 logit per SD over the four folds. Small, and in the direction of lowering floors for creators.

**Floors: no effect.** The base model already prices the stability of high-creation scorers through the mean and spread of points.

### 5.2 NO ceilings

8,445 out-of-fold legs, 279 players. The rung was reached on 6.9% of legs.

| Set | Legs | NO hit | Base NO p | Brier base | A1 Δ | A2 Δ | A3 Δ | A4 Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All ceilings | 8,445 | 0.931 | 0.930 | 0.0587 | −0.8 ± 1.6 | −1.2 ± 1.6 | −0.2 ± 1.7 | −0.8 ± 1.7 |
| Base NO p ≥ 0.90 | 6,154 | 0.969 | 0.968 | 0.0290 | +0.4 ± 0.6 | +0.5 ± 0.7 | +0.6 ± 0.7 | +0.6 ± 0.7 |

| Base NO p | Legs | NO hit | Base NO p | Twin-arm NO p | A2 Δ |
|---|---:|---:|---:|---:|---:|
| 0.95+ | 4,626 | 0.984 | 0.981 | 0.981 | −0.4 ± 0.2 |
| 0.90–0.95 | 1,528 | 0.925 | 0.928 | 0.928 | +3.2 ± 2.5 |
| 0.80–0.90 | 1,667 | 0.855 | 0.857 | 0.857 | −8.6 ± 4.4 |
| under 0.80 | 624 | 0.760 | 0.756 | 0.753 | +1.5 ± 13.2 |

90%+ NO ceilings by twin tier:

| Tier | Legs | Players | NO hit | Base NO p | Twin-arm NO p | A2 Δ |
|---|---:|---:|---:|---:|---:|---:|
| Low | 2,075 | 113 | 0.975 | 0.970 | 0.975 | −0.5 ± 0.9 |
| Mid | 2,188 | 117 | 0.965 | 0.968 | 0.970 | +0.5 ± 0.8 |
| High | 1,891 | 92 | 0.967 | 0.965 | 0.958 | +1.7 ± 1.5 |

- The fitted twin coefficient is positive and stable (+0.34, +0.29, +0.22, +0.23 per SD): in the training data, creators reach high rungs more often than their mean and spread imply. Out of sample the correction over-shoots for the high tier (predicts 4.2% reach, actual 3.3%) and helps the low tier, for no net gain.
- Legs the twin lifted into the 90%+ NO set (216) hit 0.940 against 0.910 for the 145 it pushed out. That is the right direction, about one standard error, and the free proxy gives the same picture (198 lifted in at 0.939, 137 pushed out at 0.920).
- Inside the 90–96% band the base is calibrated: 2,023 legs, NO hit 0.935 against 0.934 predicted. The twin arm selects 2,025 legs at the same 0.935.
- The miss-side gap coefficient in A3 changed sign across folds (−0.05, −0.02, +0.13, +0.25).

**Ceilings: no usable effect at 90%+.** The only bucket with a nominal gain is 80–90% (z = 2.0, one of sixteen bucket-by-arm looks), which is outside the brief's target and matched by the free proxy.

### 5.3 Right-tail breakouts (30+, 35+, 40+)

| Set | Legs | Players | Reached | Base p | Twin-arm p | A2 Δ |
|---|---:|---:|---:|---:|---:|---:|
| All rungs 30+ | 3,621 | 194 | 0.032 | 0.035 | 0.035 | −1.0 ± 1.2 |
| Low tier | 663 | 55 | 0.003 | 0.013 | 0.010 | −1.7 ± 0.2 |
| Mid tier | 1,309 | 81 | 0.027 | 0.031 | 0.027 | −0.2 ± 1.5 |
| High tier | 1,649 | 85 | 0.048 | 0.047 | 0.053 | −1.3 ± 2.6 |
| Rungs 35+, mean 19+, twin ≥ 0.45 | 257 | 17 | 0.086 | 0.076 | 0.093 | |
| Rungs 35+, mean 19+, twin < 0.45 | 569 | 34 | 0.040 | 0.052 | 0.048 | |

Low-creation players almost never reach 30 (2 of 663 leg rows), and the twin arm captures that with statistical clarity. It has no betting use: those NO legs already hit 99.7% and price near 99 cents, and the same pattern appears by scoring average alone (mean under 15: reached 0.006 against 0.011 predicted). Breakout games come from high-volume creators, which the points mean already identifies.

## 6. Real Kalshi legs against the executable ask

Tracker legs, Dec 3–25, quote width under 5 cents, joined to the as-of twin. Gap = hit rate minus mean ask, in points, with date-clustered standard errors. Slope = change in gap per SD of the feature.

### 6.1 Points

| Side, ask band | Legs | Hit | Ask | Gap | Twin slope | Free-proxy slope | Miss-gap slope |
|---|---:|---:|---:|---:|---:|---:|---:|
| YES, 0.90+ | 130 | 0.885 | 0.917 | −3.2 ± 2.5 | +1.0 ± 3.8 | +1.3 ± 3.6 | −1.2 ± 2.5 |
| YES, 0.75–0.90 | 580 | 0.816 | 0.816 | 0.0 ± 1.5 | +1.4 ± 1.3 | +1.2 ± 1.2 | −1.0 ± 0.9 |
| NO, 0.90+ | 506 | 0.925 | 0.933 | −0.8 ± 0.6 | −2.9 ± 1.2 | −3.0 ± 1.3 | +2.2 ± 1.3 |
| NO, 0.75–0.90 | 770 | 0.823 | 0.831 | −0.8 ± 1.1 | −1.7 ± 1.0 | −1.4 ± 1.1 | +0.6 ± 1.3 |

By twin tier (legs, players, hit vs ask):

| Side, ask band | Low | Mid | High |
|---|---|---|---|
| YES, 0.90+ | 8 legs, 6 players: 0.875 vs 0.910 | 38, 17: 0.895 vs 0.918 | 84, 39: 0.881 vs 0.917 |
| YES, 0.75–0.90 | 156, 54: 0.795 vs 0.808 | 179, 63: 0.816 vs 0.816 | 245, 70: 0.829 vs 0.820 |
| NO, 0.90+ | 210, 65: 0.952 vs 0.939 | 171, 68: 0.924 vs 0.932 | 125, 59: 0.880 vs 0.922 |
| NO, 0.75–0.90 | 233, 72: 0.845 vs 0.830 | 245, 77: 0.820 vs 0.832 | 292, 72: 0.808 vs 0.831 |

**YES floors: nothing.** The 90%+ YES points legs ran 3.2 points under the ask as a group, the same in every tier. Almost all of them belong to mid and high tiers because star floors are creator floors, so the twin cannot rank within the product we actually buy. By scoring average the shortfall is 0.862 vs 0.917 for 20+ scorers (58 legs) and 0.891 vs 0.917 for 15–20 (64 legs); neither is distinguishable from zero.

**NO ceilings: one contrast, and it does not hold up.** High-creation players' 90%+ NO legs hit 0.880 against an ask of 0.922. Checks:

| Check | Result |
|---|---|
| Univariate slope, date clusters | −2.9 ± 1.2 points per SD |
| Univariate slope, player clusters | −2.9 ± 1.7 |
| Slope controlling for prior points mean, ask and rung | −1.1 ± 1.4 (date) / ± 1.5 (player) |
| Prior points mean in the same regression | −7.1 ± 3.7 per 7 points (date) / ± 4.9 (player) |
| Free proxy and miss-side gap jointly | proxy −3.6 ± 1.8; miss gap −0.6 ± 1.9 |
| Date halves (split Dec 12), high tier | first 49 legs 0.857 vs 0.923; second 76 legs 0.895 vs 0.921 |
| By rung, high tier | 20+ and 25+: 70 legs 0.943 vs 0.926; 30+ and up: 51 legs 0.804 vs 0.916 |
| By prior mean, high tier | under 12: 31 legs 0.935 vs 0.928; 12–20: 60 legs 0.950 vs 0.924; 20+: 34 legs (20 players) 0.706 vs 0.912 |
| Rung 35+ only | 20 legs, 14 players: 0.600 vs 0.912 |
| Rung 30 only | 57 legs: 0.912 vs 0.918 |
| Rungs under 28, high tier | 74 legs: 0.932 vs 0.926 |
| Rungs under 28, other tiers | 355 legs: 0.944 vs 0.938 |

Outside the 35+ rung, high-creation NO legs beat their ask slightly. The whole contrast is 20 legs on star scorers (section 10.1), where the twin is a stand-in for "scores 24 a night". Eight cells times three slopes were examined; with 24 slopes, a result near z = 2.4 turns up by chance about one time in three.

The exact-share increment (miss-side gap) is null in all four cells and has no stable sign.

### 6.2 Threes

| Side, ask band | Legs | Hit | Ask | Gap | Twin slope | Self-created 3PA share slope |
|---|---:|---:|---:|---:|---:|---:|
| YES, 0.90+ | 127 | 0.937 | 0.914 | +2.3 ± 2.0 | +1.4 ± 2.6 | +1.6 ± 2.4 |
| YES, 0.75–0.90 | 482 | 0.826 | 0.820 | +0.5 ± 1.1 | −0.8 ± 2.1 | −0.9 ± 1.8 |
| NO, 0.90+ | 615 | 0.938 | 0.936 | +0.3 ± 1.3 | +0.7 ± 1.1 | 0.0 ± 1.3 |
| NO, 0.75–0.90 | 824 | 0.828 | 0.829 | −0.2 ± 1.3 | −1.0 ± 1.1 | −1.9 ± 1.1 |

Null. Whether a shooter creates his own threes or is set up for them does not move threes legs against the ask.

### 6.3 Placed *PROT points floors

68 placed points *PROT legs joined (63 players, two slate dates: Dec 21 and Dec 25). Hit 0.765 against a mean ask of 0.856.

| Tier | Legs | Hit | Ask |
|---|---:|---:|---:|
| Low | 14 | 0.714 | 0.808 |
| Mid | 23 | 0.783 | 0.869 |
| High | 31 | 0.774 | 0.869 |

No tier pattern. Fifteen of the 16 joined misses fall on Dec 21, the slate-wide miss cluster already documented in CLA-140, so these 68 legs amount to about two independent observations.

### 6.4 Dabble 16-leg slips

Of 476 graded NBA Dabble legs, 175 join to a twin (16 dates). Only 39 are points legs, and the joined ones number 10 on the "less" side and fewer than 10 on the "more" side, so the stat the twin speaks to is nearly absent from our slips. All joined legs by side:

| Side | Low | Mid | High |
|---|---|---|---|
| More | 21 legs: 0.667 | 30: 0.600 | 16: 0.625 |
| Less | 32 legs: 0.469 | 29: 0.655 | 47: 0.617 |

Too few legs to conclude anything, and no direction that repeats across sides. The twin gives no basis for choosing or dropping a leg on a 16-leg slip.

## 7. Tail-total boosters

Team twin = team self-created attempts / team attempts over the previous 10 team games; game value = mean of the two teams. 188 games on 30 dates with a closing total. Game mean 0.295, SD 0.021.

| Test | Result |
|---|---|
| Slope of (total − close) per SD of the game twin | +1.6 ± 1.2 points |
| Slope of the absolute miss per SD | −0.4 ± 0.7 |
| Top third (≥ 0.302), 63 games | +6.0 ± 2.4 over the close; the other 125: −0.3 ± 1.1 |
| Fit-then-test, cut fixed from games before Dec 7 | early 29 games +7.8 ± 3.8; later 35 games +4.2 ± 3.0 (others −0.9 ± 1.5) |
| Quintiles, low to high | +2.1, −1.4, +0.1, +3.9, +4.3 |
| Free-proxy version, top third | +5.2 ± 2.0 vs +0.1 ± 1.1 |
| Team concentration in the top third | MIN 13, NO 12, LAL 11, OKC 11, PHX 10, SAC 9 of 126 team slots |
| Team as the unit (30 teams): twin vs mean residual | r = 0.20, t = 1.1; top 10 teams +2.2, other 20 +1.7 |

Walk-forward tail legs from CLA-085 (offsets of 25 to 35 points from the close, base probability 0.90+):

| Leg family | Period | Top third | Others |
|---|---|---|---|
| Over (close − k) | all test games | 147 legs, 49 games: 0.980 (p 0.951) | 294 legs, 98 games: 0.959 (p 0.950) |
| Over (close − k) | Dec 7 onward | 105 legs: 0.971 | 198 legs: 0.970 |
| Under (close + k) | all test games | 147 legs: 0.973 (p 0.950) | 294 legs: 0.966 (p 0.950) |
| Under (close + k) | Dec 7 onward | 105 legs: 0.962 | 198 legs: 0.965 |

The game-level contrast looks interesting with date clusters, is not linear, comes from a handful of teams, and vanishes when teams are the unit. On the legs we would actually place it makes no difference after Dec 7. **No tail-total use.**

## 8. Post-mortem value

For each player-game, the highest floor rung with base probability 0.90+ (1,152 player-games). A miss is tagged minutes (played under 75% of his 20-game minutes), else volume (attempts per minute under 75% of prior), else efficiency.

| Tier | Player-games | Players | Hit | Base p | Misses | Minutes | Volume | Efficiency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 169 | 24 | 0.953 | 0.934 | 8 | 1 | 3 | 4 |
| Mid | 407 | 52 | 0.956 | 0.944 | 18 | 6 | 6 | 6 |
| High | 576 | 72 | 0.946 | 0.944 | 31 | 14 | 7 | 10 |

- High-creation floors miss mostly through lost minutes (14 of 31: early exits, blowouts, injuries), not through a change in role. Their realised self-created share on miss nights was 0.024 below prior, against 0.001 above prior on hit nights.
- The idea that set-up-dependent players have less stable shot volume is not supported. Dispersion of attempts around the minutes-scaled expectation is 0.91, 0.90 and 0.90 across the three tiers (912, 946 and 931 player-games); points dispersion is 2.2, 2.4 and 2.1.
- Use in a post-mortem: the twin can label a miss "role changed" when the realised share falls well below prior. It is a descriptive tag, not a predictor.

## 9. Why an exact feed would not change the answer

An exact feed could add information only through what the twin does not already hold.

1. The twin and the paid creation grade share 92% of their variance (r = 0.957); the twin's own half-season reliability is 0.89. There is little reliable variance left for an exact version to own.
2. The one modelling assumption an exact feed would replace is how misses split. Changing it by a 1.25 odds factor shifts every player by about two points and re-orders nobody.
3. The component unique to an attempt-level statistic, the miss-side gap, was tested directly: −1.2 ± 2.5, −1.0 ± 0.9, +2.2 ± 1.3 and +0.6 ± 1.3 points per SD on the four real points cells, −0.6 ± 1.9 next to the free proxy, and a sign flip across walk-forward folds.
4. Where the twin shows any pattern (NO ceilings on stars, 30+ breakouts), the free proxy shows the same pattern at the same size, and so does the scoring average.

Bar an exact feed must clear before anyone pays for it: a residual, after regressing on the free proxy and the points mean, that moves real 90%+ legs by at least 3 points per SD with player-clustered z ≥ 2.5. Nothing here suggests it would.

## 10. Side observations for the audit queue

### 10.1 Points NO at 35+ (the BP-87 window)

`research/live_snipe/preplacement_gate.py:3553-3563` (as read at 11:35 PM PT on Dec 26) lets a KXNBAPTS NO leg through only at rung 35+, ask ≥ 0.92 and model probability ≥ 0.92.

| Slice of real tracker legs (width under 5 cents) | Legs | Hit | Ask |
|---|---:|---:|---:|
| Rung 35+, all asks | 83 (19 players, 15 dates) | 0.795 | 0.858 |
| Rung 35+, ask under 0.80 | 9 | 0.667 | 0.760 |
| Rung 35+, ask 0.80–0.90 | 54 | 0.889 | 0.854 |
| Rung 35+, ask 0.90–0.93 | 20 (14 players, 11 dates) | 0.600 | 0.912 |
| Rung 35+, ask ≥ 0.92 and model p ≥ 0.92 (the gate's own window) | 3 | 0.667 | 0.927 |

- The 20 legs are stars averaging 19 to 28 points; the rung sits only 7 to 16 points above their mean. Misses: Flagg, Wagner, Curry, Mitchell, Reaves (twice), Booker (twice).
- In the 28-date box panel, comparable 35+ rungs (8 to 15 points above the mean) were reached 7.9% of the time against 8.0% predicted (468 leg rows, 43 players). So the long-run NO rate for this shape is about 92%, and 12 of 20 is probably a bad run plus repeated players. The pooled all-ask gap is −6.3 points with a binomial standard error near 3.8.
- The pattern across ask bands is not monotone, which also points to noise.
- What is solid: the gate's exact window has three real legs behind it, and the production `cp` on these rows tracks the ask (0.89–0.93), so "model p ≥ 0.92" is not independent evidence.

Recommendation: no gate change from this brief. Log every 35+ points NO leg that passes BP-87 in the shadow file below and review at 60 settled legs.

### 10.2 High-creation match-ups and overs

Section 7. Record the game twin in the shadow file; do not act on it.

## 11. Implementable output

### 11.1 Pseudocode

```
for each finished NBA game g before slate date d:
    for each field-goal attempt s (skip heaves):
        tip      = type contains "Tip" or "Putback"
        made     = scoringPlay
        assisted = made and text contains " assists"

u[d][type] = (makes − assisted makes) / makes over non-tip shots in games before d
             (0.30 until the type has 30 makes)

for each player p on slate d with ≥ 8 earlier games:
    W = last 20 games before d          # require mean minutes ≥ 15, attempts ≥ 60
    um_makes = Σ_W unassisted non-tip makes
    sx       = Σ_W Σ_non-tip misses u[d][type]
    scs20    = (um_makes + sx) / Σ_W FGA
    um20     = um_makes / Σ_W non-tip makes
    scm20    = sx / Σ_W non-tip misses
    tier     = low if scs20 < 0.19, high if scs20 ≥ 0.34, else mid

shadow only: write one row per candidate points or threes leg; p_adjust = 0; gate_effect = "none"
```

Prototype: `CLA-145_scripts/cla145_self_created_twin.py` (`load_games`, `league_rates_asof`, `player_game_rows`, `features`, `shadow_row`, `--selftest`). It has not been run. The jq programs that produced every number are in `CLA-145_scripts/README.md`.

### 11.2 Shadow-output schema

One JSON line per candidate leg, written before tip, results back-filled after grading. Suggested path: `research/claude_architect/reports/CLA-145_scripts/shadow/cla145_shadow_YYYY-MM-DD.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla145_self_created_shadow_v1` |
| `written_at` | ISO time | must precede `tip` |
| `slate_date`, `event_id`, `athlete_id`, `player` | | identifiers (ESPN ids) |
| `ticker`, `side`, `rung`, `prot` | | Kalshi leg; `prot` true for *PROT series |
| `bid`, `ask`, `model_p` | number | quote and production probability at write time |
| `scs20`, `um20`, `scm20`, `sc36`, `sc3s20` | number | features from section 3 |
| `fa20`, `n20` | integer | attempts and games in the window |
| `tier` | low / mid / high | fixed cuts 0.19 and 0.34 |
| `game_scs10` | number | mean of the two teams' 10-game twin (section 7) |
| `bp87_points_no` | boolean | leg is a 35+ points NO that passed BP-87 |
| `p_adjust` | number | always 0.0 |
| `gate_effect` | string | always `none` |
| `result`, `actual`, `minutes`, `t_scs` | | graded outcome, realised stat, minutes, realised share |
| `miss_tag` | minutes / volume / efficiency / role | post-mortem label; `role` when `t_scs` is 0.10 or more below `scs20` on 8+ attempts |

### 11.3 Promotion criteria

All must hold on shadow rows collected after Dec 26, on legs with quote width under 5 cents and ask 0.90+:

1. At least 400 flagged legs across 30 slate dates and 60 players in the cell being promoted.
2. Flagged minus unflagged gap in (hit − ask) of 3 points or more, z ≥ 2.5 with date clusters and with player clusters.
3. The effect survives a regression with prior points mean, ask and rung (player-clustered z ≥ 2).
4. Fit-then-test: same sign and at least half the size in the later half of dates.
5. Walk-forward Brier gain of 0.0005 or more on 90%+ legs, clustered z ≥ 2.
6. Legs the feature removes from the 90%+ set hit less often than legs it adds.
7. The miss-side gap is significant next to the free proxy. If only the free proxy passes, promote the free proxy and close NBA-08.

Kill rule: if criteria 2 and 3 fail at 400 flagged legs, stop writing the shadow file.

Current standing against these: criterion 1 fails (125 legs in the only cell with a contrast), criterion 3 fails (z = 0.8), criterion 5 fails, criterion 6 fails on floors, criterion 7 fails.

### 11.4 What this means for each priority in the brief

| Priority | Finding |
|---|---|
| Protected star floors | No change. Star floors are all mid and high tier; the twin cannot rank them. Minutes loss, not role, drives their misses |
| Right-tail breakouts | Breakouts come from high-volume creators; the points mean already says so. No YES tilt |
| Tail-total and spread boosters | No effect on walk-forward tail legs; game contrast fails the team-level check |
| Dabble 16-leg accuracy | Ten joined points legs; no evidence either way; no selection rule |
| Combo multiplier efficiency | Leg probabilities move 0.001 on 90%+ floors, so no multiplier is affected |
| Pre-bet audit | Nothing to add to the gate. Shadow-log 35+ points NO legs (section 10.1) |
| Post-mortem audit | `miss_tag` and realised-share fields are cheap and descriptive |
| Ceiling rung at its exposure cap | Switching player remains the rule. The twin offers no ranking of replacements; under the 28 rung, high-creation NO legs hit 0.932 vs an ask of 0.926, so creators need not be avoided as replacements |

## 12. Caveats

- One season, 28 test dates, 15 real-leg dates. Date clustering understates uncertainty when the same players recur; player-clustered errors are given where the result mattered.
- The base points model here is a compact stand-in for production. Real-leg results use the executable ask instead and reach the same conclusion.
- Real legs are tracker legs, not placed tickets, apart from the 68 *PROT legs.
- The vendor snapshot is dated Dec 26 and was never used as a feature.
- Tier cuts and scaling constants were set on the full feature sample.
- The Python port is unexecuted.

## 13. Files

`research/claude_architect/reports/CLA-145_scripts/`: `README.md` (programs and field guide), `sh145.jsonl`, `u145.json`, `pg145.jsonl`, `feat145.jsonl`, `oof_floor.jsonl`, `oof_ceil.jsonl`, `legs145.jsonl`, `cla145_self_created_twin.py`.
