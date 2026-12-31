# CLA-911: Walk-forward validation of the exact self-created share of all shot attempts (pass 4)

Claude Architect, Worker 4. Written 2026-12-30, about 4:20 to 5:10 AM PT. Research and shadow only: no production code edited, no database opened, no orders, no RFQs, no commits. No result for a game on or after 2026-12-27 was opened; the newest outcome used is 2026-12-25.

Catalog item: NBA-08 in `research/discovery/niche_micro_stats_catalog.md:62` ("Self-created attempts / all attempts, including misses", status NEEDS SCRAPER).

Earlier work on this item: CLA-145 (walk-forward, pass 1), CLA-235 (prototype), CLA-330 (leg rules), CLA-424 (post-mortem), CLA-516 (cross-sport), CLA-609 (live and sharp). This pass does not repeat them. It adds a full prior season of play-by-play that none of them used.

## 1. Verdict

**Reject for promotion. Close NBA-08 as a leg selector and do not build the scraper. $0 of exposure moves. One shadow-only lead is kept on a fixed, pre-registered test.**

1. **New data.** The 2025-26 season play-by-play (`data/nba_factors/summary_slim`, 1,231 real games after removing 4 All-Star exhibitions and 2 misfiled games) gives 18,791 eligible player-games, against 2,963 in 2026-27. Out-of-sample legs rise from about 12,000 in pass 1 to 88,131.
2. **YES floors: no effect, now settled.** On 23,921 out-of-sample floor legs the twin changes the Brier score by −0.00002 ± 0.00003 within 2025-26 and by +0.00008 ± 0.00004 (worse) when coefficients frozen on 2025-26 are applied to 2026-27. At 90%+ the change is −0.000003 ± 0.000009 (9,630 legs) and +0.000009 ± 0.000013 (2,062 legs). The fitted coefficient changes sign across folds.
3. **NO ceilings: a small real effect that stops short of the 90%+ zone.** High-creation players reach rungs above their 20-game mean slightly more often than the mean and spread imply. The coefficient is +0.05 to +0.09 log-odds per SD, positive in all six independent test folds. Pass 1 estimated +0.22 to +0.34, about three times too large, which is why it over-shot out of sample. The Brier gain is confined to legs priced under 90%. At 90%+ it is +0.000002 ± 0.000008 (40,538 legs) and −0.00003 ± 0.00002 (7,563 legs).
4. **The "exact" part adds nothing.** The self-created share of misses, the only component an exact feed could improve, changes Brier by −0.000005 ± 0.000004 next to the free unassisted-make proxy on 54,238 ceiling legs and by 0.000000 at 90%+. The twin and the free proxy are interchangeable (difference +0.000004 ± 0.000006).
5. **Against real Kalshi mids, frozen coefficients point the right way but do not clear any bar.** Points NO ceilings at mid 0.75+ (1,097 legs, 88 games, Dec 3–25): Brier −0.0003 ± 0.0003, residual slope +0.17 ± 0.09 (game clusters) or ± 0.11 (player clusters). YES floors: nothing.
6. **Mechanism.** The effect is a shift in the mean, not extra spread. A low-creation player whose 20-game mean sits at 12–22 points scores 0.12 to 0.28 SD below it next game; a high-creation player scores at or just under it. The spread of outcomes is nearly the same across tiers.
7. **Tail totals: closed.** Pass 1's side observation (high-creation match-ups ran 6 points over the close) has the opposite sign over the full 2025-26 season (−1.4 ± 0.5 points per SD against a team-average baseline, 1,076 games). Tail frequencies beyond ±25 points do not differ.
8. **A data trap was found and fixed during this pass** (section 3.2). Four All-Star exhibition games sit in the 2025-26 folder. Left in, they produce a false "February collapse" in star floors (79% against 94% predicted). Every number below is from the cleaned run.

The standing rules are unaffected: Protected Picks on, *PROT on every YES player prop, 16-leg Dabble slips, switch player instead of tightening a capped ceiling rung, no player NO ceiling traps.

## 2. What is new in this pass

| Question | Pass 1 (CLA-145) | This pass |
|---|---|---|
| Seasons | 2026-27 only | 2025-26 and 2026-27 |
| Eligible player-games | 2,862 | 21,754 |
| Test dates | 28 | 125 within 2025-26, plus 35 in a frozen cross-season fold |
| Out-of-sample floor legs | 3,555 | 23,921 |
| Out-of-sample ceiling legs | 8,445 | 64,210 |
| Cross-season stability of the twin | not testable | r = 0.92 (201 players) |
| Coefficients frozen before the test season | no | yes (fit on 2025-26, applied unchanged to 2026-27) |
| Real-leg test with no tuning on Kalshi data | no (slopes fitted on the same legs) | yes (2025-26 coefficients applied to the mid) |
| Control for the longer-run scoring level | no | yes (season-to-date mean) |
| Mean shift against spread | spread only, one season | both, two seasons |
| Tail totals | 188 games against the close | 1,264 games against a team-average baseline |

## 3. Data and pipeline

| Item | Source | Size |
|---|---|---|
| 2025-26 play-by-play | `data/nba_factors/summary_slim/*.json` | 1,237 files; 1,231 used; 26,715 player-games; 219,000 attempts |
| 2026-27 play-by-play | `data/raw/nba_v2/summary/*.json` | 344 final games, 2026-10-20 to 2026-12-25; 7,631 player-games; 60,265 attempts |
| Graded Kalshi points legs with mid, ask and width | `CLA-609_scripts/j3.jsonl` | 7,150 legs (2,563 points), Dec 3–25, 15 slate dates |

Tooling: Python is refused in this runner, so every number comes from single-line `jq` programs. Logistic fits use Newton steps written in `jq`. No Python was executed.

### 3.1 One pipeline for both seasons

The 2025-26 files have no box score. Points, attempts and makes are therefore rebuilt from the plays for both seasons in the same way. Points come from the change in the running score on each make.

| Check | 2025-26 | 2026-27 |
|---|---|---|
| Games where rebuilt points equal the final score | 1,201 of 1,237 | 330 of 344 |
| Total absolute difference, all games | 72 points | 38 points |
| Attempts against pass 1 | n/a | 60,265 against 60,260 |
| Twin against pass 1's twin on the real-leg table | n/a | all 7,150 legs joined; r = 1.000; mean absolute difference 0.005 |

Minutes are not available for 2025-26, so the base model uses a shot-volume trend instead of the minutes terms pass 1 used. A player-game exists only if the player logged at least one play.

### 3.2 The All-Star trap

The 2025-26 folder holds four exhibition mini-games dated 2026-02-15 (ESPN ids 401838140 to 401838143, totals of 68 to 93 points, three pseudo-teams). The first run of this pass left them in. Consequences:

- 63 player-game rows with almost no shots landed in the test set and in the 20-game windows of about 24 stars for the following six weeks.
- High-creation star floors in February showed 79.2% hit against 94.5% predicted (226 legs), with 41 of 47 misses on low-volume nights.
- The floor coefficient swung from −0.30 in February to +0.13 in March, and the March ceiling slope was inflated to +0.15.

With the four games removed the February figure is 95.3% against 96.9% (447 legs), the floor slopes are −0.02 and +0.08, and the March ceiling slope is +0.115. Any future use of `summary_slim` must drop these four ids. Two files dated 2026-10-20 in the same folder belong to 2026-27 and are assigned by date.

## 4. Exact feature definitions

All features use only games finished before the prediction date. Same-season windows only.

- **Attempt.** A play that is not a free throw, whose text contains " makes ", " misses " or " blocks ", with a first-listed athlete. Heaves are dropped. Shooter = first athlete. Made = text contains " makes ". Assisted = made and text contains " assists". Tip = type contains "Tip" or "Putback".
- **League rate by shot type, as of date d.** `u_d[type] = unassisted non-tip makes / non-tip makes` over every game on an earlier date, across both seasons in order. A type with fewer than 30 earlier makes uses 0.30.
- **Player-game.** `sc = unassisted non-tip makes + Σ over non-tip misses of u_d[type]`.
- **Window.** The player's previous 20 games this season, needing at least 8 games and 60 attempts.

| Field | Definition |
|---|---|
| `scs` | Σ sc / Σ attempts. The twin of NBA-08 |
| `umr` | unassisted non-tip makes / non-tip makes. The free proxy (NBA-07) |
| `scm` | Σ u_d[type] over misses / non-tip misses. The miss-side share |
| `gap` | `scm − umr`. What an attempt-level statistic adds beyond makes |
| `m20`, `sd20` | mean and SD of points in the window |
| `ft5` | mean attempts in the last 5 games / mean attempts in the window − 1 |
| `ml` | mean points over all earlier games this season (the longer-run level) |
| `lg` | `(ml − m20) / u`, with `u = 1.6·sqrt(m20 + 1)` |
| `pscs` | 2025-26 season twin, for players with 200+ attempts (carry-in for 2026-27) |

Tier cuts are pass 1's: low under 0.19, mid 0.19 to 0.34, high 0.34 and above.

## 5. Is the twin a stable trait?

| Check | Twin | Free proxy | Miss-side share | Gap | Points per game |
|---|---:|---:|---:|---:|---:|
| 2025-26 against 2026-27 (201 players, 200+ and 100+ attempts) | 0.920 | 0.904 | 0.869 | 0.805 | 0.859 |
| First against second half of 2025-26 (223 players, 150+ attempts each) | 0.943 | 0.922 | 0.905 | 0.800 | |

- Mean absolute change between seasons: 0.047. 33 of 201 players moved by more than 0.08. 152 of 201 (76%) stayed in the same tier.
- Twin against free proxy at the player-game level: 0.973 (2025-26), 0.970 (2026-27).
- Predicting tonight's realised share (8+ attempts): twin 0.752 in both seasons; free proxy 0.732 and 0.723.
- **Carry-in.** Last season's twin correlates 0.898 with the realised share in a player's first eight games of 2026-27 (221 players, 40+ attempts; mean absolute difference 0.052). The feature can therefore exist from opening night instead of from game nine.

Reading: creation share is one of the most stable player traits on disk, more stable than scoring itself. That stability is the reason it carries so little news: whatever it implies is visible to anyone pricing the player.

## 6. Walk-forward design

**Legs.** For each eligible player-game and each rung k in {5, 10, …, 40}: `z = (k − 0.5 − m20) / u`. Floors are rungs with z ≤ −0.7. Ceilings are rungs with 0.7 ≤ z ≤ 4. Outcome: points ≥ k.

**Folds.** Chronological and expanding. October and November 2025 train only. December, January, February, March and April are each predicted by a model fitted on all earlier months (125 test dates). A sixth fold fits on all of 2025-26 and predicts 2026-27 with nothing refitted (35 test dates).

**Base model.** Logistic, ridge 0.5: intercept, z, z², log(m20 + 1), sd20 / u, ft5.

**Arms.** Each adds terms on top of the base log-odds, with coefficients fitted on the training folds only (ridge 1), features standardised on the training folds:

| Arm | Added terms |
|---|---|
| P | free proxy |
| T | twin |
| G | free proxy + gap (the exact-feed increment) |
| L | longer-run level `lg` |
| LT | `lg` + twin |

Brier differences are shown in units of 0.0001, arm minus comparison, with date-clustered standard errors. Negative is better. Player-clustered errors are added where a result matters.

## 7. YES floors

### 7.1 Brier by arm

| Set | Legs | Players | Hit | Base p | Brier | P − base | T − base | G − P | T − P | LT − L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-26, all floors | 19,713 | 347 | 0.879 | 0.881 | 0.0985 | −0.20 ± 0.30 | −0.24 ± 0.33 | −0.27 ± 0.30 | −0.04 ± 0.08 | −0.17 ± 0.33 |
| 2025-26, base p ≥ 0.90 | 9,630 | 225 | 0.955 | 0.956 | 0.0421 | −0.05 ± 0.09 | −0.03 ± 0.09 | +0.13 ± 0.10 | +0.01 ± 0.02 | 0.00 ± 0.09 |
| 2026-27 frozen, all floors | 4,208 | 234 | 0.896 | 0.883 | 0.0878 | +0.96 ± 0.39 | +0.81 ± 0.38 | −0.21 ± 0.43 | −0.15 ± 0.08 | +0.23 ± 0.12 |
| 2026-27 frozen, base p ≥ 0.90 | 2,062 | 138 | 0.964 | 0.957 | 0.0344 | +0.11 ± 0.14 | +0.09 ± 0.13 | +0.05 ± 0.13 | −0.03 ± 0.03 | +0.02 ± 0.04 |

### 7.2 Calibration buckets (base probability)

| Base p | 2025-26 legs | Hit | Base p | Twin-arm p | 2026-27 legs | Hit | Base p | Twin-arm p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| under 0.80 | 4,232 | 0.753 | 0.748 | 0.747 | 853 | 0.782 | 0.753 | 0.751 |
| 0.80–0.90 | 5,851 | 0.846 | 0.853 | 0.852 | 1,293 | 0.863 | 0.852 | 0.851 |
| 0.90–0.95 | 3,952 | 0.924 | 0.926 | 0.926 | 808 | 0.932 | 0.927 | 0.926 |
| 0.95+ | 5,678 | 0.977 | 0.977 | 0.977 | 1,254 | 0.984 | 0.976 | 0.976 |

### 7.3 90%+ floors by twin tier

| Tier | 2025-26 legs | Players | Hit | Base p | Twin-arm p | 2026-27 legs | Players | Hit | Base p | Twin-arm p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 699 | 52 | 0.910 | 0.931 | 0.927 | 183 | 27 | 0.945 | 0.934 | 0.932 |
| Mid | 2,877 | 103 | 0.952 | 0.950 | 0.950 | 607 | 54 | 0.967 | 0.952 | 0.952 |
| High | 6,054 | 124 | 0.962 | 0.961 | 0.962 | 1,272 | 77 | 0.965 | 0.962 | 0.963 |

The low tier ran 2.1 points under in 2025-26 and 1.1 points over in 2026-27. No stable sign.

### 7.4 Coefficient stability

Twin slope fitted independently inside each test fold, on top of the base (log-odds per SD, player-clustered):

| Fold | Dec | Jan | Feb | Mar | Apr | 2026-27 | Pooled 2025-26 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All floors | +0.078 ± 0.063 | −0.013 ± 0.046 | −0.020 ± 0.063 | +0.081 ± 0.046 | −0.058 ± 0.085 | −0.069 ± 0.052 | +0.026 ± 0.025 |
| Base p ≥ 0.90 | +0.03 ± 0.11 | +0.03 ± 0.13 | −0.06 ± 0.15 | +0.15 ± 0.11 | +0.13 ± 0.24 | −0.03 ± 0.14 | +0.053 ± 0.067 |

### 7.5 Decision-level checks

- The twin moved a 90%+ floor probability by 0.0011 on average in 2025-26 and 0.0008 in 2026-27 (largest move 0.019).
- 2025-26: it pushed 104 legs below 0.90 and they hit 91.3%; it lifted 72 above 0.90 and they hit 86.1%. That is the wrong way round. 2026-27: 22 pushed out (90.9%), 15 lifted in (all hit).

### 7.6 Protected star floors

Players averaging 18+ points, base p ≥ 0.90. Gap = hit minus base p, in points, player-clustered.

| Creation level | 2025-26 legs | Players | Hit | Base p | Gap | 2026-27 legs | Players | Hit | Base p | Gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 0.34 | 1,338 | 37 | 0.963 | 0.963 | +0.1 ± 0.8 | 291 | 21 | 0.983 | 0.966 | +1.7 ± 0.6 |
| 0.34–0.45 | 1,726 | 48 | 0.967 | 0.964 | +0.3 ± 0.5 | 483 | 26 | 0.952 | 0.965 | −1.3 ± 1.0 |
| 0.45 and above | 2,750 | 46 | 0.963 | 0.969 | −0.6 ± 0.5 | 491 | 23 | 0.978 | 0.969 | +0.9 ± 0.9 |

- By rung, 2025-26: 5+ 0.986 (base 0.987, 2,786 legs); 10+ 0.947 (0.951, 2,297); 15+ 0.934 (0.939, 653); 20+ 0.949 (0.915, 78).
- 122 of the 207 star-floor misses in 2025-26 (59%) came on nights when the player took under 60% of his usual attempts. The share is 55%, 61% and 59% across the three creation levels. Star floors miss through lost volume (early exits, blowouts, injuries), in every creation class alike. This repeats pass 1's finding on six times the sample.
- Highest-creation stars by month: December 0.970, January 0.964, February 0.953, March 0.965, April 0.958 (base 0.968 to 0.971); 2026-27 0.978.

**Floors: reject.** No arm improves floors in either design, the coefficient has no stable sign, the twin removes better legs than it adds, and star floors are calibrated in every creation class.

## 8. NO ceilings

### 8.1 Brier by arm

| Set | Legs | Players | NO hit | Base NO p | Brier | P − base | T − base | G − P | T − P | LT − L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-26, all ceilings | 54,238 | 439 | 0.932 | 0.934 | 0.0580 | −0.25 ± 0.21 | −0.22 ± 0.25 | −0.05 ± 0.04 | +0.04 ± 0.06 | −0.15 ± 0.23 |
| 2025-26, base NO p ≥ 0.90 | 40,538 | 439 | 0.968 | 0.969 | 0.0303 | +0.02 ± 0.07 | +0.02 ± 0.08 | 0.00 ± 0.01 | 0.00 ± 0.02 | +0.06 ± 0.08 |
| 2026-27 frozen, all ceilings | 9,972 | 300 | 0.930 | 0.934 | 0.0597 | −1.51 ± 0.48 | −1.79 ± 0.46 | +0.01 ± 0.00 | −0.29 ± 0.14 | −1.70 ± 0.42 |
| 2026-27 frozen, base NO p ≥ 0.90 | 7,563 | 300 | 0.966 | 0.967 | 0.0317 | −0.28 ± 0.21 | −0.27 ± 0.21 | 0.00 ± 0.00 | +0.01 ± 0.05 | −0.26 ± 0.20 |

With player clusters the frozen all-ceilings twin result is −1.79 ± 0.62 (z = −2.9); at 90%+ it is −0.27 ± 0.23.

### 8.2 Where the gain sits (twin arm minus base)

| Base NO p | 2025-26 legs | NO hit | Base | Δ Brier | 2026-27 legs | NO hit | Base | Δ Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| under 0.80 | 3,259 | 0.742 | 0.747 | −3.61 ± 2.19 | 597 | 0.747 | 0.746 | −12.82 ± 5.11 |
| 0.80–0.90 | 10,441 | 0.853 | 0.857 | −0.07 ± 0.84 | 1,812 | 0.839 | 0.858 | −4.52 ± 1.49 |
| 0.90–0.95 | 9,684 | 0.925 | 0.928 | −0.01 ± 0.31 | 1,887 | 0.915 | 0.927 | −1.28 ± 0.86 |
| 0.95+ | 30,854 | 0.982 | 0.982 | +0.03 ± 0.04 | 5,676 | 0.983 | 0.981 | +0.07 ± 0.06 |

The gain is in rungs close to the player's mean. It fades to nothing by 0.95.

### 8.3 Coefficient stability

Twin slope fitted independently inside each test fold (log-odds of reaching the rung per SD, player-clustered):

| Fold | Dec | Jan | Feb | Mar | Apr | 2026-27 | Pooled 2025-26 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All ceilings | +0.020 ± 0.044 | +0.037 ± 0.037 | +0.028 ± 0.061 | +0.115 ± 0.046 | +0.067 ± 0.108 | +0.170 ± 0.055 | +0.054 ± 0.022 |
| Base NO p 0.75–0.90 | +0.010 ± 0.047 | +0.096 ± 0.037 | −0.012 ± 0.075 | +0.084 ± 0.046 | +0.162 ± 0.090 | +0.209 ± 0.067 | +0.060 ± 0.022 |
| Base NO p ≥ 0.90 | −0.006 ± 0.069 | −0.075 ± 0.058 | +0.126 ± 0.075 | +0.152 ± 0.068 | −0.083 ± 0.186 | +0.106 ± 0.073 | +0.037 ± 0.034 |

Training-fold coefficients were +0.102, +0.077, +0.065, +0.076, +0.077 and +0.092. The free proxy gives +0.053 ± 0.023 pooled, the same as the twin. The gap coefficient next to the proxy was −0.026, −0.026, −0.051, −0.028, −0.013 and −0.001: slightly negative and shrinking to zero.

### 8.4 90%+ NO ceilings by tier

| Tier | 2025-26 legs | Players | NO hit | Base | Twin arm | 2026-27 legs | Players | NO hit | Base | Twin arm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 12,843 | 194 | 0.9713 | 0.9704 | 0.9729 | 2,416 | 126 | 0.9735 | 0.9689 | 0.9718 |
| Mid | 14,078 | 233 | 0.9688 | 0.9695 | 0.9698 | 2,688 | 128 | 0.9647 | 0.9683 | 0.9686 |
| High | 13,617 | 177 | 0.9637 | 0.9661 | 0.9628 | 2,459 | 99 | 0.9610 | 0.9646 | 0.9608 |

Inside the 0.90–0.96 band:

| Tier | 2025-26 legs | NO hit | Base | Twin arm | 2026-27 legs | NO hit | Base | Twin arm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 3,712 | 0.936 | 0.934 | 0.940 | 699 | 0.944 | 0.932 | 0.938 |
| Mid | 4,206 | 0.932 | 0.934 | 0.935 | 832 | 0.921 | 0.934 | 0.934 |
| High | 4,721 | 0.931 | 0.934 | 0.927 | 922 | 0.923 | 0.934 | 0.927 |

The direction is the same in both seasons: low-creation NO ceilings hit 0.1 to 1.2 points over the base, high-creation ones 0.2 to 1.1 points under. The size at 90%+ is a fraction of a point.

### 8.5 Decision-level checks

- Mean probability move at 90%+: 0.0021 (2025-26) and 0.0024 (2026-27); largest 0.028.
- 2025-26: 542 legs pushed below 0.90 hit 87.6%; 399 lifted above hit 91.0%. Right direction. 2026-27: 118 pushed out hit 88.1%; 80 lifted in hit 87.5%. No gain.

**Ceilings: a real but small effect, no use at 90%+.** It is identical for the free proxy, so nothing in it argues for an exact feed.

## 9. Right-tail breakouts (rungs 30+)

| Set | Legs | Players | Reached | Base p | Twin-arm p | Δ Brier |
|---|---:|---:|---:|---:|---:|---:|
| 2025-26 low tier | 3,251 | 101 | 0.007 | 0.011 | 0.010 | −0.20 ± 0.06 |
| 2025-26 mid tier | 7,172 | 142 | 0.020 | 0.027 | 0.027 | +0.05 ± 0.07 |
| 2025-26 high tier | 10,275 | 139 | 0.041 | 0.043 | 0.047 | +1.01 ± 0.58 |
| 2026-27 low tier | 763 | 56 | 0.001 | 0.013 | 0.012 | −0.52 ± 0.05 |
| 2026-27 mid tier | 1,481 | 85 | 0.026 | 0.026 | 0.026 | −0.04 ± 0.14 |
| 2026-27 high tier | 2,062 | 88 | 0.048 | 0.043 | 0.047 | −1.56 ± 0.94 |

Rungs 35+ for players averaging 19+:

| Group | 2025-26 legs | Players | Reached | Base p | 2026-27 legs | Players | Reached | Base p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Twin ≥ 0.45 | 1,844 | 39 | 0.060 | 0.067 | 344 | 20 | 0.081 | 0.066 |
| Twin < 0.45 | 2,511 | 59 | 0.034 | 0.049 | 654 | 35 | 0.041 | 0.046 |

- Low-creation players almost never reach 30 (0.7% and 0.1%). The twin captures that with statistical clarity and no betting use: those NO legs already sit near 99 cents.
- For high-creation players the twin arm over-predicts breakouts in 2025-26 and under-predicts them in 2026-27. No YES tilt.
- A points NO at 35+ on a high-creation star hit 94.0% over 2025-26 and 91.9% in 2026-27. Pass 1 found such legs asked at 0.912 on Kalshi (20 legs, 12 hits). The long-run rate says that price is about fair, so the 12 of 20 was a bad run and there is no edge on either side. The other stars' 35+ NO rate is 96.6% and 95.9%.

## 10. Mechanism: a shift in the mean, not extra spread

Standardised next-game residual `e = (points − m20) / u`, 2025-26, eligible rows with m20 ≥ 8 (player-clustered errors):

| m20 band | Tier | Rows | Players | Mean e | SD of e | P(e ≥ +1.5) | P(e ≤ −1.5) |
|---|---|---:|---:|---:|---:|---:|---:|
| 8–12 | Low | 2,228 | 118 | +0.04 ± 0.03 | 1.12 | 0.105 | 0.059 |
| 8–12 | Mid | 1,712 | 124 | +0.06 ± 0.04 | 1.12 | 0.096 | 0.062 |
| 8–12 | High | 1,027 | 76 | +0.04 ± 0.04 | 1.16 | 0.105 | 0.069 |
| 12–16 | Low | 867 | 58 | −0.12 ± 0.04 | 1.08 | 0.070 | 0.097 |
| 12–16 | Mid | 1,486 | 87 | −0.01 ± 0.03 | 1.05 | 0.089 | 0.073 |
| 12–16 | High | 1,231 | 76 | +0.08 ± 0.03 | 1.13 | 0.108 | 0.070 |
| 16–22 | Low | 113 | 12 | −0.28 ± 0.07 | 1.02 | 0.053 | 0.115 |
| 16–22 | Mid | 1,065 | 61 | −0.10 ± 0.03 | 1.04 | 0.059 | 0.081 |
| 16–22 | High | 1,771 | 78 | −0.04 ± 0.02 | 1.07 | 0.080 | 0.085 |
| 22+ | Mid | 273 | 15 | −0.07 ± 0.08 | 1.04 | 0.070 | 0.088 |
| 22+ | High | 1,358 | 43 | −0.11 ± 0.02 | 1.00 | 0.055 | 0.078 |

- At a 12–22 point mean, a low-creation player's recent average over-states his next game by 0.12 to 0.28 SD (0.7 to 1.9 points). A set-up-dependent player with a mid-teens average is more often on a hot run than a creator with the same average.
- The spread differs by at most 0.08 between tiers and reverses at 22+. CLA-516 suggested testing role-specific overdispersion against ladder spacing. This table answers it: the role effect is in the mean.
- The same direction shows in 2026-27 on small cells (12–16 band: −0.10, +0.18, +0.19).
- Adding the season-to-date mean to the model absorbs about a third of the twin's ceiling gain inside 2025-26 (−0.22 falls to −0.15) and none of it in 2026-27, where seasons are 30 games old and the two means nearly coincide.

## 11. Real Kalshi legs against the mid, with frozen coefficients

**Design.** One pre-specified transfer, with nothing fitted on Kalshi data. Coefficients come from the 2025-26 fit: ceilings +0.0915 (twin), +0.0853 (free proxy), +0.0849 (twin next to the longer-run level); floors +0.026, +0.028, +0.008. Each graded points leg (quote width under 5 cents) gets `p' = logistic(logit(mid) ± c·twin_z)`. YES legs with z ≤ −0.7 are floors; NO legs with z ≥ 0.7 are ceilings. The score is Brier against the last pre-tip mid. "Residual slope" is the coefficient the Kalshi data would choose for itself on top of the mid; it is reported for size only.

| Family, mid band | Legs | Games | Players | Hit | Mid | Ask | Brier (mid) | Twin − mid (game cl.) | (player cl.) | Proxy − mid | Residual slope |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO ceiling, 0.90+ | 413 | 85 | 170 | 0.937 | 0.932 | 0.940 | 0.0587 | −1.93 ± 1.48 | ± 1.59 | −1.92 ± 1.37 | +0.28 ± 0.18 |
| NO ceiling, 0.75–0.90 | 684 | 88 | 191 | 0.841 | 0.841 | 0.849 | 0.1331 | −3.75 ± 3.94 | ± 4.21 | −2.70 ± 3.77 | +0.15 ± 0.11 |
| NO ceiling, 0.75+ | 1,097 | 88 | 211 | 0.877 | 0.875 | 0.883 | 0.1051 | −3.06 ± 2.55 | ± 2.84 | −2.41 ± 2.45 | +0.17 ± 0.09 |
| YES floor, 0.90+ | 86 | 57 | 49 | 0.907 | 0.917 | 0.925 | 0.0851 | +0.13 ± 0.62 | ± 0.68 | −0.15 ± 0.65 | −0.11 ± 0.38 |
| YES floor, 0.75–0.90 | 427 | 87 | 145 | 0.843 | 0.829 | 0.836 | 0.1317 | −0.34 ± 1.38 | ± 1.40 | −0.09 ± 1.41 | +0.06 ± 0.12 |
| YES floor, 0.75+ | 513 | 88 | 149 | 0.854 | 0.843 | 0.851 | 0.1239 | −0.26 ± 1.17 | ± 1.17 | −0.10 ± 1.20 | +0.05 ± 0.12 |

NO ceilings at mid 0.90+ by tier:

| Tier | Legs | Players | Hit | Mid | Ask | Twin-arm p |
|---|---:|---:|---:|---:|---:|---:|
| Low | 180 | 62 | 0.956 | 0.937 | 0.946 | 0.942 |
| Mid | 140 | 65 | 0.929 | 0.932 | 0.941 | 0.933 |
| High | 93 | 50 | 0.914 | 0.921 | 0.929 | 0.913 |

Robustness for NO ceilings at 0.75+: before Dec 13, 529 legs, −3.40 ± 3.94, slope +0.20 ± 0.14; from Dec 13, 568 legs, −2.75 ± 3.34, slope +0.14 ± 0.12; excluding rungs 35+, 1,021 legs, −2.13 ± 2.53, slope +0.13 ± 0.11.

Reading:

- **YES floors: nothing**, on the mid as on the box model. The 86 floors at 0.90+ ran 1.0 point under the mid and 1.8 under the ask, in line with the known *PROT and thin-cushion costs, not with creation.
- **NO ceilings: right sign, same size in both halves, t between 1.1 and 1.9 depending on the clustering.** The Kalshi mid does not visibly price the effect (the residual slope, +0.17, is no smaller than the box coefficient, +0.09), but 15 slate dates cannot establish it. These are also the legs on which pass 1 first saw the contrast, so only the coefficient is independent evidence.
- **It could not change a ticket in any case.** At a 0.93 mid the offset moves the probability by about 0.6 points per SD: roughly +0.7 for a typical low-creation player and −0.8 for a typical high-creation one. The ask sits 0.9 points above the mid. The largest effect on offer is smaller than the half-spread, and standing orders bar player NO ceiling traps regardless.

## 12. Tail-total boosters

Team twin = team self-created attempts / team attempts over the previous 10 team games; game value = mean of the two teams. There are no closing totals on disk for 2025-26 in a readable form, so the baseline is a walk-forward team-average total: mean of (team A scored + team B allowed) and (team B scored + team A allowed), season to date, both teams with 10+ games.

| Test | 2025-26 (1,076 games, 146 dates) | 2026-27 (188 games, 30 dates) |
|---|---:|---:|
| Slope of (total − baseline) per SD of the game twin | −1.41 ± 0.55 | +0.98 ± 1.25 |
| Top third of games | −2.52 ± 1.10 | +2.01 ± 2.44 |
| Other two thirds | −0.53 ± 0.81 | −2.55 ± 1.26 |
| Slope of the absolute miss per SD | −0.39 ± 0.40 | −1.07 ± 0.65 |
| P(total > baseline + 25): top third / bottom third | 8.6% / 9.2% | 7.9% / 4.8% |
| P(total < baseline − 25): top third / bottom third | 10.0% / 11.7% | 3.2% / 8.1% |
| Mean absolute miss: top third / bottom third | 15.1 / 16.0 | 12.8 / 13.5 |
| Team as the unit (30 teams): twin against mean residual | r = −0.25 | r = +0.03 |

- Pass 1's "high-creation games go over" (+6.0 ± 2.4 against the close, 63 games) reverses sign over a full season. It was noise.
- Tail frequencies beyond ±25 points do not differ by twin in the large sample, and the absolute miss is, if anything, slightly smaller in high-creation games. **No use for tail-total or spread boosters, in either direction.**
- Limit: the baseline is a team average, not a market close. A close would shrink these contrasts further, not enlarge them.

## 13. Dabble 16-leg slips and combo multipliers

Simulated slip: on each slate, one floor per player (the highest rung at 90%+), then the 16 highest probabilities.

| Season | Ranking | Slates | Legs | Misses | Perfect slips | One miss | Perfect slips predicted |
|---|---|---:|---:|---:|---:|---:|---:|
| 2025-26 | Base | 124 | 1,984 | 61 | 79 | 31 | 70.3 |
| 2025-26 | Twin arm | 123 | 1,968 | 64 | 76 | 33 | 69.9 |
| 2026-27 | Base | 28 | 448 | 12 | 18 | 8 | 15.3 |
| 2026-27 | Twin arm | 28 | 448 | 12 | 18 | 8 | 15.2 |

- The twin does not improve a 16-leg floor slip: three more misses on 2,000 legs in one season, none in the other.
- Leg accuracy on these slips was 96.9% and 97.3%; 64% of simulated slips were perfect. That is a box-model result on points floors only. It is not a forecast for real Dabble slips, whose lines sit closer to the median.
- Combo multiplier efficiency: the twin moves a 90%+ leg by 0.001 to 0.002. The joint probability of a six-leg ticket moves by under 1% of itself, which no posted multiple reflects.

## 14. Pre-bet and post-mortem auditing

- **Pre-bet.** Nothing to add to any gate. Two lint facts worth keeping: exclude the four All-Star ids from any 2025-26 feature build, and treat a points NO at 35+ on a high-creation star as a roughly 92–94% leg whatever the model says.
- **Post-mortem.** The useful tag is volume, not creation: 59% of star-floor misses came with attempts under 60% of the player's norm, uniformly across creation classes. A miss label of "low volume" (attempts under 0.6 × the 20-game mean) can be computed from play-by-play alone on the night.

## 15. Multiple-testing ledger and red-team notes

Looks taken in this pass, all reported above: about 40 Brier contrasts (5 arms × 2 families × 2 designs × 2 sets), 42 fold slopes, 26 real-leg cells, 16 team-total cells, 12 star-floor cells and 22 dispersion cells. About 160 in all, on top of roughly 450 real-leg looks counted by CLA-609 on the same December legs.

- The largest result is the frozen cross-season twin gain on all ceilings: z = −3.9 with date clusters, −2.9 with player clusters. At 160 looks the two-sided 5% bar is about z = 3.6. It passes on one clustering and fails on the other.
- It is a gain over a compact box model, not over a market price, and it sits outside the 90%+ zone.
- The 2026-27 gain is seven times the within-2025-26 gain (−1.79 against −0.22). One explanation is an untested confound: early in a season the 20-game mean is noisy, and creation share may stand in for last season's scoring level. Last season's points per game is on the 2026-27 rows (`pm`) but has no 2024-25 counterpart to train on. Any follow-up should first add `(pm − m20) / u` as a control on the 2026-27 rows.
- The first run of this pass contained a false finding from contaminated data (section 3.2). It was caught because the misses clustered in one month on low-volume nights. Month-by-month and miss-cause splits should be standard before any tier contrast is reported.
- No holdout was opened. Dec 27 onward stays sealed for the forward test below.

## 16. Implementable output

### 16.1 Pseudocode

```
EXCLUDE = {401838140, 401838141, 401838142, 401838143}      # 2026 All-Star mini-games

for each finished NBA game g not in EXCLUDE, before slate date d:
    for each play p with a first athlete:
        if type contains "Free Throw": count attempt; +1 point if " makes "
        elif text has " makes " / " misses " / " blocks " and type lacks "Heave":
            made     = " makes " in text
            tip      = type contains "Tip" or "Putback"
            assisted = made and " assists" in text
            points  += score change on the play (2 or 3) if made

u[d][type] = unassisted non-tip makes / non-tip makes over all earlier dates (0.30 under 30 makes)

for each player on slate d:
    W = previous 20 games this season
    if len(W) >= 8 and attempts(W) >= 60:
        scs = (unassisted non-tip makes + Σ misses u[d][type]) / attempts
        umr = unassisted non-tip makes / non-tip makes
        src = "L20"
    elif prior-season attempts >= 200:
        scs = prior-season twin; src = "carry"          # r = 0.90 with the first 8 games
    else: scs = null
    tier = low if scs < 0.19, high if scs >= 0.34, else mid

shadow only, for each points NO leg with z >= 0.7 and mid >= 0.75, quote width < 0.05:
    twin_z   = (scs - 0.2769) / 0.1327                  # 2025-26 ceiling training mean and SD
    p_shadow = logistic(logit(mid_no) - 0.0915 * twin_z)
    p_adjust = 0.0 ; gate_effect = "none"
```

The constants 0.2769, 0.1327 and 0.0915 are frozen (they are the fold-6 ceiling row in `CLA-911_scripts/s5_ceil_6.jsonl`: twin mean 0.27689, SD 0.13273, coefficient 0.09154). They must not be refitted on any data dated Dec 27, 2026 or later before the test in 16.3 is read.

### 16.2 Shadow-output schema

One JSON line per candidate leg, written before tip, graded afterwards. Suggested path: `research/claude_architect/reports/CLA-911_scripts/shadow/cla911_shadow_YYYY-MM-DD.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla911_nba08_frozen_offset_v1` |
| `written_at`, `tip` | ISO time | `written_at` must precede `tip` |
| `slate_date`, `event_id`, `athlete_id`, `player` | | identifiers |
| `ticker`, `side`, `rung`, `prot` | | Kalshi leg; `prot` true for *PROT series |
| `bid`, `ask`, `mid`, `width` | number | quote at write time |
| `m20`, `u`, `z` | number | 20-game mean, scale, rung distance |
| `scs`, `umr`, `src`, `tier` | | twin, free proxy, `L20` or `carry`, tier |
| `twin_z`, `p_shadow` | number | frozen standardisation and offset probability |
| `p_adjust` | number | always 0.0 |
| `gate_effect` | string | always `none` |
| `result`, `actual`, `fga`, `low_volume` | | graded outcome, points, attempts, attempts under 0.6 × norm |

### 16.3 Promotion criteria (lead S911-1, points NO ceilings only)

All must hold on shadow rows from Dec 27, 2026 onward, read once:

1. At least 3,000 graded legs over 40 or more slate dates and 150 or more players, mid 0.75+, width under 5 cents.
2. Brier(p_shadow) − Brier(mid) negative with t ≤ −3.0 under game clusters and under player clusters.
3. Residual slope on the mid positive with t ≥ 3.0 under player clusters.
4. Same sign in each half of the dates.
5. The gain survives a control for last season's points per game.
6. The free proxy does not match the twin. If it does, record the free proxy and close NBA-08.

Sizing: the December slope is +0.17 ± 0.09 on 1,097 legs. If the true value is 0.17, t = 3 needs about 2,900 legs (some 40 slate dates). If it is the box value 0.09, it needs about 10,500 legs (some 145 dates). Even on success the use is limited to ranking, because the shift is smaller than the half-spread and player NO ceilings are barred from live tickets today. Blaine's sign-off is required before anything changes.

Kill rule: stop writing the shadow file at 3,000 legs if criterion 2 fails, or on Feb 28, 2027, whichever comes first.

Standing against these today: criterion 1 fails (1,097 legs, 15 dates), criterion 2 fails (t = −1.2 and −1.1), criterion 3 fails (t = 1.6), criterion 4 passes, criterion 5 untested, criterion 6 fails (free proxy −2.41 against twin −3.06, not separable).

### 16.4 What this means for each priority in the brief

| Priority | Finding |
|---|---|
| Protected star floors | No change. Calibrated in every creation class on 5,814 star-floor legs; misses are volume losses, not role |
| Right-tail breakouts | Low creators almost never reach 30; high-creation stars reach 35+ about 6–8% of the time. Already in the mean. No YES tilt |
| NO ceilings | Real but tiny tilt (low creators safer, high creators riskier by under a point at 90%+). Below the half-spread. Shadow only |
| Tail-total and spread boosters | No effect on level or tails over 1,264 games. Pass 1's side observation closed |
| Dabble 16-leg accuracy | 61 against 64 misses on 2,000 simulated legs. No selection rule |
| Combo multiplier efficiency | Leg probabilities move 0.001 to 0.002. No multiplier affected |
| Pre-bet audit | Exclude All-Star ids from feature builds. Nothing added to a gate |
| Post-mortem audit | Tag misses by low shot volume (59% of star-floor misses) |
| Ceiling rung at its exposure cap | Switch player, as the rule says. If two replacements are otherwise equal, the lower-creation player is marginally the safer NO; this is a tie-break, not a rule |
| Exact feed (scraper) | Not justified. The miss-side increment is zero to five decimal places |

## 17. Caveats

- The base model is a compact stand-in for production and has no minutes terms for 2025-26. Real-leg results use the Kalshi mid instead.
- Player-games exist only for players who logged a play, so a player who sat is not a leg here. Real standard-series legs settle NO on a late scratch; *PROT legs do not.
- Points are rebuilt from the running score and match the final score exactly in 97% of games.
- Tier cuts are pass 1's fixed values. Standardising constants come from training folds only.
- The real-leg panel is tracker legs, Dec 3–25, 15 slate dates, already examined by five earlier briefs.
- The tail-total baseline is a team average, not a closing line.
- All work was done in `jq`. No Python was run, and the scripts folder holds extracts and outputs, with the programs described in its README.

## 18. Files

`research/claude_architect/reports/CLA-911_scripts/`:

| File | Content |
|---|---|
| `s1_2526.jsonl`, `s1_2627.jsonl` | per-game shot-type tables and per-player-game counts from play-by-play |
| `s2c_feat.jsonl` | 34,346 player-game rows with as-of features (All-Star games removed) |
| `s5_floor_a.jsonl`, `s5_floor_b.jsonl` | out-of-fold floor legs with every arm's probability, plus coefficient rows |
| `s5_ceil_12.jsonl`, `s5_ceil_3.jsonl`, `s5_ceil_4.jsonl`, `s5_ceil_5.jsonl`, `s5_ceil_6.jsonl` | the same for ceilings |
| `a1_floor.json`, `a1_ceil.json` | Brier, calibration, tier, moved-leg, slip and right-tail tables |
| `a3_slopes_floor.json`, `a3_slopes_ceil.json` | residual slopes by fold |
| `a4_star_floors.json` | star floors by creation level, period and rung |
| `m1_persistence.json`, `m2_dispersion.jsonl` | stability and mean-shift tables |
| `b1_team_totals.json` | team twin against totals |
| `t4_real_legs.json` | frozen-coefficient test on Kalshi legs |
| `README.md` | stage descriptions and the superseded first-run files (`s2_feat`, `s3_*`, `s4_*`, `a2_*`, `a3_slopes.json`, `a5_*`, `m3_carry.json`), which include the All-Star games and must not be reused |
