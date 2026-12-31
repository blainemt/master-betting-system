# CLA-949: Walk-Forward Validation: "Not done" (pass 4)

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-30 (run 06:39–07:10 AM PT) · **Status:** research / spec / prototype only.

No bets, RFQs, production edits, database access, daemon actions, commits or web requests. Every proposal below carries $0 at risk. No outcome of any game dated 2026-12-27 or later was read or used: the NFL game file holds 10 scored rows from Dec 27–28, and they were dropped by date before any residual was computed.

All numbers come from inline single-line `jq` programs (`python3 -c` was refused at the start of the run). The Python in section 10.3 was **not executed**. Programs and outputs are in `research/claude_architect/reports/CLA-949_scripts/`.

## Executive summary

1. **The topic is still a status heading, not a hypothesis.** "Not done" is the last section of `research/discovery/2026-12-26_discovery.md:40-41`: Kaggle winners and r/sportsbook, r/NBAanalytics and other subreddits were "not reachable within the budget". Six earlier briefs covered it (CLA-183, 273, 371, 462, 554, 647). This pass runs only tests those briefs said they could not run, plus the claims in threads harvested since.
2. **Source recheck.** The Kaggle write-ups are still unread: the Dec 27 scout got the discussion page title only, and the Dec 28 and Dec 29 scouts were blocked on Reddit again. The separate `reddit_alpha` harvest grew by backfill: r/sportsbook 268 → 304 threads and r/NBAanalytics 588 → 965, with 18 r/sportsbook threads at signal score 12+ (9 before). The nine added threads carry one testable leg claim, "unders beat overs on player props" (tested in section 6), and one ticket claim, parlay compounding (section 4).
3. **Kaggle recipe K6, season-grouped validation: REJECT as a replacement for chronological walk-forward. It changes nothing.** On 7,506 NFL games (1999–2026) and 113,170 tail events over 21 test seasons, leave-one-season-out scoring differs from strict walk-forward by −0.000005 Brier (season-clustered SE 0.000012). Every recipe verdict is identical under both designs. When each design picks the recipe at 17 successive decision seasons, the two picks score the same forward (difference 0.000000, SE 0.000007).
4. **The earlier rejections repeat on 21 NFL seasons under both designs.** Clipping at 0.95 costs +0.000272 (SE 0.000016) and is worse in 19 to 21 of 21 seasons per class. Sharpening 97%+ to 0.999 costs +0.000072 (SE 0.000007). An 80/20 blend with the Normal is a tie (−0.000003, SE 0.000007).
5. **New ticket-level result for tail-total boosters.** On 361 whole-slate NFL sets (one NO Over leg per game, about 15 legs), the walk-forward empirical tail map's product matched the count of perfect slates: 111, 165 and 235 perfect against 113.8, 161.5 and 230.5 claimed. The fixed-shape Normal claimed 146.0, 205.3 and 272.1, an over-claim of 16% to 32% (z −2.8 to −3.4). Sharpening the top rung claimed 300.1 against 235. On a $10 15-leg booster ticket at the middle rung the Normal says any payout above $17.59 is fair; the realized break-even was $21.88.
6. **Protected floors, the cell CLA-183 marked "not testable", now has a mid.** 421 unique placed `*PROT` YES legs (Dec 21–25) join to the standard twin's tracker mid. With the twin mid available: the walk-forward blend weight on the model is 0 in all three folds, clipping is worse (+0.00015), sharpening moves 9 legs, and the 80/20 blend gains 0.00061 (SE 0.00037, not significant). Legs asked at 90c+ hit 91.7% when the twin mid was 90c+ (108 legs) and 81.4% when it was below (86 legs).
7. **"Unders beat overs": REJECT as a probability term.** At a mid of 90c+ on tight quotes, NBA NO ceilings hit 0.46 pp above the mid (2,280 legs, SE 0.51) and YES floors 0.40 pp below (791 legs, SE 0.66). A side offset learned on earlier dates lost to the mid (+0.000028 Brier, SE 0.000017; better on 3 of 13 dates).
8. **Real Kalshi legs at the tip − 30 min decision row (7,585 legs, 17 test dates, Dec 26 included).** A cap chosen by leave-one-date-out and a cap chosen walk-forward differ by −0.000010 (SE 0.000017). The cap gains 0.00053 in NCAAB (8% of the gap to the mid) and nothing in NBA or NHL. Sharpening costs +0.00053 pooled (z 6.0). This is CLA-183 again at a stricter timestamp.
9. **Verdict: REJECT for promotion, every recipe, every leg class, all six sports. 0 promotions.** Two shadow items are specified: a booster-set joint-claim audit (S949-1) and a validation-design guard (S949-2). The Kalshi mid on a tight quote stays the leg probability.

---

## 0. Scope, method and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis or UFC data was used. One r/sportsbook thread about a tennis settlement was skipped as out of scope.

**Tags.** [M] measured in this run. [R] taken from an earlier report. [C] a claim from a discovery note or a harvested thread, not verified. [D] arithmetic on other numbers. [H] judgment. [U] not verified.

**Leak control.**
- NFL: a "walk-forward" fit for season S uses only seasons before S. A "leave-one-season-out" fit uses every other season, including later ones; that is the design under test. The selection emulation in section 3.4 restricts both designs to seasons before the decision season.
- Kalshi legs: quotes and model values are the tracker's last row at or before tip − 30 min (`CLA-781_scripts/g781.jsonl`). Every fitted quantity for a test date uses strictly earlier dates, except the leave-one-date-out arm, which is the design under test.
- Placed legs: rows are removed by ticker date token, not by slate date.

**Errors.** Standard errors are clustered on season (NFL), slate date (tracker legs) or game (placed legs, which sit on 4 to 10 dates). "ΔBrier" is recipe minus reference; negative is better.

**A defect found and fixed during the run.** The first NFL pass read the favourite line from the wrong column (home spread odds instead of `spread_line`). A sanity check on hit rates (0% and 100% in the two margin classes) caught it. Every NFL number below is from the corrected pass.

---

## 1. What earlier briefs covered and what this pass adds

| Brief | What it did | What it left open |
|---|---|---|
| CLA-183 (walk-forward) | Rejected clip, sharpen, 80/20 blend; mid ranks first | Season-grouped validation "needs more than one season"; blend on protected floors "not testable (no mid)"; audit thresholds had "no demonstrated power" |
| CLA-273 (prototype) | Built and ran the recipe-audit engine | — |
| CLA-371 (rules) | Source gate R0, admission band, Dabble rank by market probability | — |
| CLA-462 (post-mortem) | Skipped pipeline steps cost the diagnosis, not hit rate | — |
| CLA-554 (cross-sport) | Empirical tail map beats the Normal in MLB and NHL; symmetric augmentation and isotonic on the ask rejected | NFL only "second half"; no ticket-level test |
| CLA-647 (live/sharp) | Steam adds nothing beyond close and level | — |

| Pass-4 test | New data or design | Section |
|---|---|---|
| A. Season-grouped validation against walk-forward (Kaggle K6) | 28 NFL seasons, three validation designs, selection emulation | 3 |
| A2. Joint claim of whole-slate booster sets | 361 NFL slates, 5,429 legs | 4 |
| B. Recipes on placed legs with the tracker twin mid | 2,111 unique placed legs with a tight twin quote | 5 |
| C. "Unders beat overs" from the newly harvested threads | 3,071 NBA prop legs at mid 90c+, 13 test dates | 6 |
| D. Date-grouped against walk-forward cap; 90%+ bands at tip − 30 min | 7,585 tracker legs, Dec 26 included | 7 |

---

## 2. Source recheck [M]

| Source named in the note | State on Dec 30 | Change since the earlier briefs |
|---|---|---|
| Kaggle winners | Still only the three-write-up summary in `2026-12-17_discovery.md:29-31`. The Dec 27 scout reached the competition's discussion page "title only, no solution text retrieved" (`2026-12-27_discovery.md:34`) | None. Web access is withheld in this runner and I did not fetch |
| r/sportsbook | 304 threads in `reddit_alpha/posts.jsonl`; 18 at signal score 12+; none with comments | +36 threads, +9 high-signal, all undated backfill |
| r/NBAanalytics | 965 threads; 96 at score 12+; 12 with comments | +377 since CLA-183, +194 since CLA-554 |
| Both subreddits, threads created Dec 1–26 | 121 (78 + 43) | Same count as CLA-371 |
| Both subreddits, threads created Dec 27 or later | 0 | Nothing from the sealed window is in the harvest |

The harvest as a whole holds 7,979 threads (5,102 at CLA-183).

The nine added high-signal r/sportsbook threads [C]:

| Thread | Claim | Maps to | Status |
|---|---|---|---|
| "Are under player prop bets better than overs?" | Unders win when a game goes off script (blowout, injury, foul trouble); a ladder of overs loses every rung at once | NO ceilings against YES floors at equal price | **Tested, section 6: rejected** |
| "A discussion on parlay betting" | A per-leg edge compounds across legs | Joint claim against realized perfect tickets | **Tested, section 4**: an over-claim compounds the same way |
| Four closing-line-value threads | Beat the close | CLA-098 found our CLV measure biased [R] | Not re-run |
| "Does anyone bet using Kelly Criterion?" | Staking | Stakes are Blaine's call, in dollars | Out of scope |
| "Different Variables for NBA Player Prop Models" | Defence against position, similar-spread games | Sport micro-stat briefs: null against the mid [R] | Not re-run |
| "Berkeley Sports Analytics NBA model just released" | A daily fantasy projection model | No reproducible pre-game feature | Nothing to test |

---

## 3. Test A: season-grouped validation against chronological walk-forward (Kaggle K6)

### 3.1 Design [M]

- **Games.** `data/raw/nfl_games.csv`, every scored game with a closing total and spread before 2026-12-27: 7,506 games, 28 seasons (1999–2026), 31 pick'em games excluded from the margin classes.
- **Residuals.** Total: final total − closing total (SD 13.41, mean +0.72). Margin: favourite margin − favourite line (SD 13.16, mean +0.09).
- **Events.** For distance k ∈ {14.25, 17.25, 21.25, 24.25, 28.25} points, which a Normal prices at about 86%, 90%, 94%, 96.5% and 98%:

| Class | Event | Booster it stands for |
|---|---|---|
| `tot_up` | total < close + k | NO Over on a high alt total |
| `tot_dn` | total > close − k | YES Over on a low alt total |
| `mar_up` | favourite margin < line + k | NO on a big favourite alt spread |
| `mar_dn` | favourite margin > line − k | YES on the underdog plus a big number |

- **Arms.** N = Normal(0, training SD), the production shape (`prewarm_pool.py:880-881` holds NFL constants of 13.5 for both; the training SD here ran 13.42–13.68 for totals and 13.20–13.25 for margins). E = empirical share of training residuals, half-count smoothed. Ec = E clipped at 0.95 (K2). Es = E with 97%+ moved to 0.999 (K3). B = 0.8 E + 0.2 N (K4).
- **Validation designs.** WF: train on seasons before the test season. LOSO: train on all other seasons (the Kaggle season-grouped design). WF5: train on the five seasons before.
- **Test seasons.** 2006–2026 (21 seasons, 113,170 events).

### 3.2 Recipe verdicts are the same under both designs [M]

Pooled over the four classes; Brier of N 0.061090, E 0.060970 (WF) and 0.060965 (LOSO).

| Contrast | Walk-forward ΔBrier (SE) | Season-grouped ΔBrier (SE) | Same verdict? |
|---|---:|---:|---|
| E − N | −0.000120 (0.000036) | −0.000116 (0.000034) | Yes |
| Clip 0.95 − E | +0.000272 (0.000016) | +0.000272 (0.000016) | Yes |
| Sharpen 97%+ − E | +0.000072 (0.000007) | +0.000089 (0.000007) | Yes |
| Blend 80/20 − E | −0.000003 (0.000007) | 0.000000 (0.000007) | Yes |

By class, walk-forward:

| Class | Events | Hit | N claim | E claim | Brier N | Brier E | E − N (SE) | Clip − E (SE) | Sharpen − E (SE) | Seasons E beats N |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `tot_up` (NO Over tail) | 28,305 | 91.91% | 92.75% | 91.38% | 0.072470 | 0.072433 | −0.000037 (0.000074) | +0.000100 (0.000015) | +0.000073 (0.000021) | 13 of 21 |
| `tot_dn` (YES Over floor) | 28,305 | 94.58% | 92.75% | 94.59% | 0.049873 | 0.049527 | −0.000346 (0.000088) | +0.000527 (0.000042) | +0.000092 (0.000015) | 18 of 21 |
| `mar_up` (NO big favourite) | 28,280 | 92.84% | 93.00% | 92.38% | 0.064451 | 0.064478 | +0.000026 (0.000050) | +0.000226 (0.000034) | +0.000061 (0.000015) | 9 of 21 |
| `mar_dn` (YES dog plus points) | 28,280 | 93.73% | 93.00% | 93.57% | 0.057564 | 0.057442 | −0.000122 (0.000051) | +0.000233 (0.000031) | +0.000063 (0.000012) | 15 of 21 |

Clipping was worse than E in 19, 21, 20 and 20 of 21 seasons. Sharpening was worse in 11 of the 12 seasons that had a 97%+ `tot_up` rung, and in 19, 17 and 18 of 21 seasons in the other classes.

### 3.3 Season-grouped scoring is not optimistic [M]

| Contrast | ΔBrier (SE) | Seasons grouped design scored better |
|---|---:|---|
| LOSO − WF, arm E, pooled | −0.000005 (0.000012) | 11, 9, 11 and 12 of 21 by class |
| LOSO − WF, arm N, pooled | −0.000009 (0.000009) | |
| LOSO − WF, arm E, 2006–2015 | +0.000021 (0.000017) | |
| LOSO − WF, arm E, 2016–2026 | −0.000029 (0.000014) | |
| Rolling five seasons − expanding, arm E | −0.000009 (0.000017) | |

The largest of these is 0.00003, a tenth of the clip effect. A rolling window does not help, so the small drift in section 3.5 is not something a shorter memory fixes.

### 3.4 Which recipe would each design have picked, and how did the pick score forward? [M]

At each decision season D (2010–2026, 17 seasons) both designs see only seasons before D.
- Prequential: score each arm on seasons 2006 to D − 1 with fits from strictly earlier seasons.
- Season-grouped: score each arm on seasons 1999 to D − 1, each with a fit from all the other seasons before D.
- The picked arm is then fitted on all seasons before D and scored on D.

| Class | Prequential picks | Grouped picks | Same pick | Forward Brier, prequential pick | Forward Brier, grouped pick | Grouped − prequential (SE) | Pick − N (SE) |
|---|---|---|---:|---:|---:|---:|---:|
| Pooled | B 15, E 2 | E 16, B 1 | 3 of 17 | 0.059673 | 0.059673 | 0.000000 (0.000007) | −0.000114 (0.000034) |
| `tot_up` | B 16, E 1 | E 15, B 2 | 1 | 0.070880 | 0.070895 | +0.000015 (0.000018) | −0.000022 (0.000069) |
| `tot_dn` | B 12, E 5 | E 17 | 5 | 0.049090 | 0.049075 | −0.000015 (0.000019) | −0.000342 (0.000083) |
| `mar_up` | E 8, N 5, B 4 | B 17 | 4 | 0.062244 | 0.062254 | +0.000010 (0.000018) | +0.000035 (0.000044) |
| `mar_dn` | E 12, N 4, B 1 | B 14, E 3 | 4 | 0.056465 | 0.056440 | −0.000025 (0.000027) | −0.000122 (0.000049) |

The designs disagree on the label in 14 of 17 seasons and agree on the score to the sixth decimal. E and B are the same forecast to within 0.000003, so the label is noise.

Both designs' estimates were too pessimistic about the next season, by the same amount: realized minus estimated Brier for arm E was −0.0041 (SE 0.0011) prequential and −0.0034 (SE 0.0012) grouped, mean absolute error 0.0051 for both. The cause is that the tails thinned: `mar_up` hit 91.73% in 2006–2015 and 93.83% in 2016–2026; `tot_up` 91.54% and 92.24%.

### 3.5 Reliability buckets, tail-total and alt-spread boosters [M]

Banded on the walk-forward empirical claim. Gaps are hit − claim in points, season-clustered SE.

| Class | Band | Events | Seasons | Hit | E walk-forward | Gap (SE) | E grouped | Gap (SE) | Normal | Gap (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO Over tail | 85–90 | 5,661 | 21 | 88.98% | 88.37% | +0.61 (0.37) | 88.80% | +0.18 (0.39) | 89.83% | −0.85 (0.37) |
| NO Over tail | 90–95 | 9,668 | 21 | 94.05% | 93.43% | +0.62 (0.31) | 93.77% | +0.28 (0.32) | 95.02% | −0.97 (0.31) |
| NO Over tail | 95–97 | 4,057 | 15 | 96.23% | 96.15% | +0.08 (0.25) | 96.30% | −0.07 (0.25) | 97.39% | −1.16 (0.25) |
| NO Over tail | 97+ | 3,258 | 12 | 97.36% | 97.17% | +0.19 (0.27) | 97.16% | +0.20 (0.27) | 98.18% | −0.82 (0.26) |
| YES Over floor | 85–90 | 5,661 | 21 | 87.56% | 87.62% | −0.05 (0.45) | 87.72% | −0.15 (0.45) | 85.33% | +2.24 (0.43) |
| YES Over floor | 90–95 | 5,661 | 21 | 92.19% | 92.02% | +0.17 (0.34) | 92.21% | −0.02 (0.34) | 89.83% | +2.37 (0.32) |
| YES Over floor | 95–97 | 5,661 | 21 | 96.13% | 96.11% | +0.02 (0.26) | 96.13% | 0.00 (0.26) | 94.14% | +1.99 (0.26) |
| YES Over floor | 97+ | 11,322 | 21 | 98.50% | 98.59% | −0.09 (0.13) | 98.56% | −0.06 (0.13) | 97.22% | +1.28 (0.13) |
| NO big favourite | 90–95 | 5,656 | 21 | 94.25% | 93.85% | +0.40 (0.36) | 94.19% | +0.07 (0.37) | 94.40% | −0.15 (0.35) |
| NO big favourite | 95–97 | 5,656 | 21 | 96.27% | 95.95% | +0.32 (0.30) | 96.22% | +0.05 (0.31) | 96.51% | −0.24 (0.29) |
| NO big favourite | 97+ | 5,656 | 21 | 98.14% | 98.03% | +0.12 (0.20) | 98.15% | 0.00 (0.21) | 98.27% | −0.12 (0.20) |
| YES dog plus points | 90–95 | 10,511 | 21 | 92.94% | 92.81% | +0.13 (0.34) | 92.93% | +0.02 (0.34) | 92.10% | +0.84 (0.33) |
| YES dog plus points | 95–97 | 6,457 | 21 | 96.14% | 96.39% | −0.25 (0.23) | 96.36% | −0.21 (0.22) | 96.26% | −0.12 (0.21) |
| YES dog plus points | 97+ | 5,656 | 21 | 98.11% | 98.20% | −0.09 (0.17) | 98.16% | −0.05 (0.17) | 98.27% | −0.16 (0.16) |
| All four classes | 90–95 | 31,496 | 21 | 93.38% | 93.05% | +0.34 (0.17) | 93.28% | +0.10 (0.18) | 93.00% | +0.38 (0.18) |
| All four classes | 95–97 | 21,831 | 21 | 96.19% | 96.16% | +0.03 (0.12) | 96.25% | −0.06 (0.12) | 95.99% | +0.20 (0.11) |
| All four classes | 97+ | 25,892 | 21 | 98.19% | 98.20% | −0.01 (0.08) | 98.21% | −0.01 (0.08) | 97.80% | +0.39 (0.08) |

Reading:
- NFL totals are right-skewed. The Normal over-claims every NO Over band by 0.8 to 1.2 points and under-claims every YES Over band by 1.3 to 2.4. This is the MLB and NHL pattern of CLA-554, now measured for the NFL on all 21 seasons.
- The walk-forward empirical map is inside one point in every band. It runs 0.3 to 0.6 points conservative at 85–95% because the tails thinned over the sample; the grouped fit sees the later seasons and closes about half of that. This is the only place the two designs differ, and it is worth 0.000005 Brier.
- The 97%+ band hits 98.19% against a 98.20% claim. Sharpening needs 99.05% (the break-even from CLA-183 section 8) [D]. It falls 0.9 point short.

---

## 4. Test A2: joint claims of whole-slate booster sets, multiplier efficiency [M]

One `tot_up` leg per game for every game of a regular-season week, seasons 2006–2026: 361 slates, 5,429 legs, 15.0 legs per slate on average. Each leg carries the walk-forward claim for its season. The ticket claim is the product over the slate.

| Distance | Leg claim E / N | Misses | Expected E / N | Perfect slates | Claimed by E | Claimed by N | E sharpened | E clipped 0.95 | z of perfect − E | z of perfect − N | Dispersion |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| close + 21.25 | 92.58% / 94.14% | 369 | 403.1 / 318.2 | 111 | 113.8 | 146.0 | 113.8 | 113.8 | −0.28 | −2.81 | 0.81 |
| close + 24.25 | 94.77% / 96.31% | 259 | 283.8 / 200.4 | 165 | 161.5 | 205.3 | 161.5 | 160.9 | +0.37 | −3.15 | 0.86 |
| close + 28.25 | 97.06% / 98.14% | 146 | 159.9 / 101.2 | 235 | 230.5 | 272.1 | 300.1 | 167.2 | +0.58 | −3.37 | 0.87 |

Brier score of the slate claim (lower is better): E 0.2104, 0.2476, 0.2284; N 0.2194, 0.2594, 0.2380; sharpened E at the top rung 0.2947; clipped E at the top rung 0.2627.

Findings:
- **The Normal's 1-to-1.5-point leg over-claim compounds to a 16–32% ticket over-claim** on 15 legs (146.0 / 111 = 1.32, 205.3 / 165 = 1.24, 272.1 / 235 = 1.16) [D]. The r/sportsbook parlay thread is right that a per-leg edge compounds; an over-claim compounds the same way.
- **Sharpening over-claims the top rung by 28%** (300.1 against 235). **Clipping under-claims it by 29%** (167.2 against 235) and would reject tickets that are fairly priced.
- **In dollars, $10 ticket, middle rung** [D]: realized break-even payout $21.88 (165 of 361); the empirical product says $22.36; the Normal says $17.59.
- **Cross-game misses were slightly under-dispersed.** The table's dispersion column is measured against the E claim. Against the realized leg rate the variance of misses per slate was 0.89, 0.94 and 0.95 of binomial. Perfect slates ran below the independent product at the realized leg rate: 111 against 125.7, 165 against 173.4, 235 against 239.7 (z −1.6, −0.9, −0.5). The empirical product lands on the count partly because its 0.6-point leg under-claim offsets that. Read "calibrated at ticket level" as "within noise", not as proof of independence.

---

## 5. Test B: Kaggle recipes on placed legs with a real twin mid [M]

`CLA-792_scripts/P4_placed.jsonl` joins 10,158 graded placed ticket-legs (Dec 1–26) to the tracker mid of the same leg, with the `PROT` suffix stripped for the join. De-duplicated to one row per leg and restricted to a twin quote of 5c or tighter: 2,111 unique legs. This is the mid CLA-183 did not have.

### 5.1 Legs the production model rates 90%+

ΔBrier is against raw `cal_p`; SE clustered by game.

| Class | Legs | Games | Dates | Hit | `cal_p` | Ask | Twin mid | Brier `cal_p` | Brier mid | Clip 0.95 Δ | Sharpen Δ | Blend 80/20 Δ | Mid Δ | 97%+ legs (hit) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `*PROT` YES floors | 148 | 24 | 4 | 85.14% | 92.68% | 93.30% | 90.83% | 0.12879 | 0.12625 | +0.00015 (0.00005) | −0.00004 (0.00002) | −0.00061 (0.00037) | −0.00254 (0.00183) | 9 (9) |
| Standard YES props | 143 | 63 | 9 | 86.01% | 92.74% | 92.06% | 90.97% | 0.13006 | 0.12262 | −0.00301 (0.00217) | +0.00089 (0.00062) | −0.00165 (0.00124) | −0.00744 (0.00594) | 11 (5) |
| Player NO ceilings | 237 | 93 | 10 | 90.72% | 92.57% | 92.09% | 90.53% | 0.08383 | 0.08406 | 0.00000 (0.00013) | −0.00002 (0.00001) | −0.00019 (0.00026) | +0.00023 (0.00126) | 5 (5) |
| Other NO legs (source class `OTHER_NO`, NBA, Dec 23 only) | 78 | 14 | 1 | 88.46% | 91.95% | 92.41% | 89.96% | 0.10417 | 0.10855 | 0 | 0 | +0.00050 (0.00030) | +0.00438 (0.00213) | 0 |

### 5.2 Legs the twin mid rates 90%+

| Class | Legs | Games | Hit | Twin mid | Hit − mid (game SE), pp | Ask | Hit − ask, pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES floors | 112 | 23 | 91.96% | 92.04% | −0.07 (2.99) | 93.87% | −1.90 |
| Standard YES props | 151 | 70 | 88.08% | 91.59% | −3.51 (3.25) | 92.35% | −4.27 |
| Player NO ceilings | 238 | 111 | 94.54% | 91.85% | +2.69 (1.40) | 92.63% | +1.91 |

### 5.3 Protected floors asked at 90c or more, split on the twin mid

| Set | Legs | Games | Hit | Ask | Twin mid |
|---|---:|---:|---:|---:|---:|
| Twin mid ≥ 0.90 | 108 | 23 | 91.67% | 94.23% | 91.98% |
| Twin mid < 0.90 | 86 | 22 | 81.40% | 91.15% | 88.22% |
| Ask ≥ 0.96 | 24 | 15 | 100% | 97.17% | 94.17% |
| Ask 0.90–0.95 | 170 | 24 | 85.29% | 92.26% | 89.77% |

By date the split holds on Dec 21 (90.7% of 54 against 82.2% of 45) and Dec 23 (95.0% of 40 against 78.1% of 32) and reverses on Dec 25 (83.3% of 12 against 87.5% of 8).

**Walk-forward blend weight (K4) on protected floors.** For each test date the weight w on `cal_p` in w × `cal_p` + (1 − w) × twin mid is chosen by log loss on earlier dates. It is **0 in all three folds**. On the 69 test legs the Brier score is 0.12433 for `cal_p` and 0.12319 for the chosen blend, which is the twin mid [D].

Reading:
- **Protected floors.** With the twin mid in hand, the blend recipe again reduces to "use the mid", as it did for NCAAB and NHL in CLA-183. Clipping and sharpening move nothing that matters. The ask over-states by 5.8 points at 90c+ and the twin mid by 3.2 (game SE 3.0), so the twin mid is the better anchor but is not shown calibrated on 4 dates.
- **The twin-mid split** repeats CLA-171 and CLA-792 on de-duplicated legs. It is a selection rule, not a recalibration, and it is already a shadow rule. When a protected leg fails it, **switch to a different player**; keep Protected on and do not move to a tighter rung.
- **Standard YES props at 97%+ went 5 for 11.** Sharpening those is the most expensive single error in this report (+0.00089). They are unprotected YES props, which the standing rules already exclude.
- **Placed NO ceilings at twin mid 90c+ hit 2.7 points above the mid** (z 1.9 with game clustering, 1 of about 350 cells examined). Not a finding.

---

## 6. Test C: "unders beat overs on player props" (r/sportsbook) [M]

### 6.1 Bucket table, tight quotes (5c or less), Dec 3–26

| Sport and side | Mid band | Legs | Dates | Hit | Mid | Hit − mid (SE), pp |
|---|---|---:|---:|---:|---:|---:|
| NBA NO ceilings | 80–85 | 1,525 | 18 | 81.11% | 82.46% | −1.35 (1.21) |
| NBA NO ceilings | 85–90 | 1,981 | 18 | 87.94% | 87.38% | +0.55 (0.47) |
| NBA NO ceilings | 90–95 | 1,896 | 18 | 92.93% | 92.25% | +0.68 (0.56) |
| NBA NO ceilings | 95–99 | 815 | 18 | 95.95% | 96.12% | −0.17 (0.79) |
| NBA YES floors (standard series) | 80–85 | 997 | 18 | 81.24% | 82.39% | −1.15 (0.97) |
| NBA YES floors | 85–90 | 1,099 | 18 | 89.26% | 87.47% | +1.80 (1.08) |
| NBA YES floors | 90–95 | 805 | 18 | 91.80% | 91.97% | −0.17 (0.69) |
| NBA YES floors | 95–99 | 109 | 18 | 95.41% | 96.07% | −0.66 (1.81) |
| NHL NO ceilings | 80–85 | 415 | 15 | 88.43% | 82.54% | +5.89 (1.98) |
| NHL NO ceilings | 85–90 | 549 | 15 | 87.43% | 87.47% | −0.04 (1.90) |
| NHL NO ceilings | 90–95 | 503 | 15 | 92.84% | 92.04% | +0.80 (1.42) |
| NHL NO ceilings | 95–99 | 33 | 9 | 100% | 95.67% | +4.33 |

### 6.2 Walk-forward side offset, NBA props at mid 90c+

For each test date (the sixth date onward, 13 dates), each side's offset is the shrunk mean of hit − mid on earlier dates, Σ(y − mid) / (n + 200). The learned offsets were +0.16 pp (NO) and +0.32 pp (YES) in the first fold and +0.43 and −0.21 in the last.

| Set | Legs | Hit | Mid | Hit − mid (SE), pp | Brier mid | Brier mid + offset | Δ (SE) | Dates better |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Both sides | 3,071 | 93.42% | 93.18% | +0.24 (0.42) | 0.061277 | 0.061305 | +0.000028 (0.000017) | 3 of 13 |
| NO ceilings | 2,280 | 93.90% | 93.44% | +0.46 (0.51) | 0.057180 | 0.057197 | +0.000017 (0.000023) | 6 of 13 |
| YES floors | 791 | 92.04% | 92.43% | −0.40 (0.66) | 0.073089 | 0.073146 | +0.000057 (0.000028) | 4 of 13 |

Reading:
- The NO − YES contrast at 90c+ is +0.86 points with an SE near 0.83 [D]. The thread's sign is there; the size is inside the noise and the mid already carries it.
- The offset arm loses to the mid. This matches CLA-781's class-offset result on a wider band (+0.000079, t 1.3) [R].
- The thread's mechanism (blowout, injury, foul trouble all help the under) is real, but it is the reason NO ceilings are quoted where they are. No side term.
- The thread's second point, that a ladder of overs on one player loses every rung together, is the same-player stacking penalty already measured (−3.8 points, CLA-282) [R]. The rule stands: vary players across legs and tickets.
- The NHL NO 80–85 cell (+5.9, z 3.0) is one cell of 14 in this table, outside the 90%+ scope, and found after the fact. No action.

---

## 7. Test D: real Kalshi legs at the tip − 30 min decision row [M]

### 7.1 Cap chosen by leave-one-date-out against walk-forward

Legs with `cal_p` ≥ 0.90 on a tight quote; test dates are the sixth date onward per sport. Cap levels 0.93 to 0.999, chosen by log loss.

| Sport | Legs | Dates | Hit | `cal_p` | Mid | Brier raw | Walk-forward cap Δ (SE) | Leave-one-date-out cap Δ (SE) | Grouped − walk-forward (SE) | Mid Δ (SE) | Sharpen Δ (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 3,208 | 13 | 93.39% | 93.46% | 93.00% | 0.061602 | +0.000024 (0.000024) | +0.000007 (0.000018) | −0.000017 (0.000023) | +0.000008 (0.000089) | +0.000072 (0.000022) |
| NCAAB | 3,913 | 15 | 91.92% | 94.91% | 92.12% | 0.074396 | −0.000530 (0.000126) | −0.000535 (0.000117) | −0.000005 (0.000020) | −0.006551 (0.001063) | +0.000961 (0.000141) |
| NHL | 464 | 10 | 93.32% | 92.65% | 91.43% | 0.062109 | +0.000201 (0.000240) | +0.000203 (0.000184) | +0.000002 (0.000147) | +0.000082 (0.000366) | 0 |
| All | 7,585 | 17 | 92.63% | 94.16% | 92.45% | 0.068233 | −0.000251 (0.000076) | −0.000261 (0.000073) | −0.000010 (0.000017) | −0.003371 (0.000721) | +0.000526 (0.000087) |

Caps chosen: NBA 0.96 in 6 of 13 walk-forward folds (0.95 in 3, 0.99 in 3, 0.94 in 1) and in 12 of 13 grouped folds; NCAAB 0.95 in 13 of 15 walk-forward folds and all 15 grouped folds; NHL 0.93 in all 10 walk-forward folds and 0.98 in 9 of 10 grouped folds.

Reading: the grouped design changes the cap's measured gain by 0.00001. The cap recovers 8% of the NCAAB gap to the mid (0.00053 of 0.00655) and nothing in NBA or NHL. CLA-183 measured 9% on the last pre-game quote; a decision row 30 minutes earlier and one more date do not change it.

### 7.2 Reliability of 90%+ legs by band

| Predictor | Sport | Band | Legs | Dates | Hit | Claimed | Hit − claimed (SE), pp |
|---|---|---|---:|---:|---:|---:|---:|
| Mid | All | 90–93 | 4,450 | 22 | 91.96% | 91.49% | +0.47 (0.44) |
| Mid | All | 93–95 | 1,703 | 21 | 93.25% | 93.97% | −0.73 (0.63) |
| Mid | All | 95–97 | 1,990 | 22 | 96.43% | 95.78% | +0.65 (0.54) |
| Mid | All | 97+ | 1,540 | 22 | 97.92% | 97.51% | +0.41 (0.43) |
| Mid | NBA | 97+ | 215 | 18 | 96.74% | 97.35% | −0.60 (0.93) |
| Mid | NCAAB | 97+ | 1,323 | 20 | 98.11% | 97.54% | +0.57 (0.51) |
| `cal_p` | All | 90–93 | 4,848 | 22 | 90.41% | 91.67% | −1.26 (0.47) |
| `cal_p` | All | 93–95 | 1,277 | 19 | 93.34% | 93.96% | −0.62 (0.75) |
| `cal_p` | All | 95–97 | 750 | 18 | 95.47% | 96.03% | −0.56 (0.77) |
| `cal_p` | All | 97+ | 2,907 | 22 | 94.94% | 97.65% | −2.70 (0.37) |
| `cal_p` | NBA | 97+ | 269 | 18 | 96.65% | 97.69% | −1.03 (0.73) |
| `cal_p` | NCAAB | 90–93 | 2,661 | 20 | 89.14% | 91.82% | −2.68 (0.49) |
| `cal_p` | NCAAB | 97+ | 2,636 | 20 | 94.76% | 97.64% | −2.88 (0.41) |

The mid's 97%+ band hits 97.92%. Sharpening it needs 98.7% [D]. NCAAB `cal_p` has no leg between 93% and 97%, as CLA-183 noted.

---

## 8. Dabble 16-leg slips

No new Dabble measurement was possible. The graded slip-leg file used by CLA-055 and CLA-183 (`research/freebuff_runs/dabble_hedge_legs.csv`) is no longer on disk, and the one Dabble extract left in a sibling folder (`CLA-921_scripts/dab921.jsonl`, 562 NHL legs) has no price or builder probability.

What carries over [R]:
- The Kaggle recipes are exact no-ops on Dabble legs: no leg reaches 0.97, so there is nothing to sharpen or clip (CLA-183 section 9).
- Rank the 16 by the market's no-vig probability (CLA-371).
- Section 4 applies by arithmetic: a per-leg over-claim of one point on 16 legs near 65% is a ticket over-claim of about 28% (1.0154 to the 16th power) [D]. Slips stay at exactly 16 legs.

---

## 9. Verdicts

| Item | 90%+ legs | Protected floors | NO ceilings | Tail-total boosters | Verdict |
|---|---|---|---|---|---|
| K6 season-grouped validation | Date-grouped cap differs from walk-forward by −0.000010 (0.000017) | Not separately testable on 4 dates | Same pooled result | Season-grouped differs by −0.000005 (0.000012); identical forward score in 17 selection seasons | **REJECT as a change.** Keep chronological walk-forward: it costs nothing here and is the design that protects against leaks a feature-free map cannot show |
| K2 clip | −0.00025 against raw, 8% of the NCAAB gap, nothing elsewhere | +0.00015, worse | 0.00000 | +0.00010 to +0.00053, worse in 19–21 of 21 seasons | **REJECT** (unchanged) |
| K3 sharpen | +0.00053, z 6.0 | 9 legs, uninformative | −0.00002 on 5 legs | +0.00006 to +0.00009; ticket claim 28% high | **REJECT** (unchanged) |
| K4 blend 80/20 | — | Weight on the model 0 in 3 of 3 folds | −0.00019 (0.00026) | −0.000003 (0.000007) | **REJECT** as a recipe; it is the anchor at reduced strength |
| R1 "unders beat overs" | Offset loses to the mid, +0.000028 | — | +0.46 (0.51) at 90c+ | — | **REJECT** as a probability term |
| Empirical tail map for NFL totals | — | — | — | Beats the Normal on YES Over floors (z −3.9, 18 of 21 seasons); ties on NO Over; ticket claim calibrated | **Keep in shadow** as the no-quote fallback beside CLA-554's map. Not a new promotion |
| Twin-mid split on protected floors | — | 91.7% against 81.4% | — | — | Already shadow (CLA-171, CLA-792); confirmed on unique legs |

**Promotions: 0.** Nothing here may touch live tickets, Dabble slips or live model code. The research-only hold of December 27 stays in force.

---

## 10. Implementable output

### 10.1 Feature definitions

| Field | Definition | Inputs (all known before the game) |
|---|---|---|
| `r_tot`, `r_mar` | final total − closing total; favourite margin − favourite line | Training games only |
| `p_emp` | (count of training residuals on the winning side of the strike + 0.5) / (n + 1) | Residuals of all seasons before the game's season |
| `p_norm` | Φ(distance / SD), SD from `prewarm_pool.py:880-881` | Closing line, strike |
| `d_shape` | `p_norm` − `p_emp` | |
| `joint_emp`, `joint_norm`, `joint_mid` | product over the ticket's legs | |
| `joint_overclaim` | the claim the ticket was built on ÷ `joint_mid` if every leg has a tight mid, else ÷ `joint_emp` | |
| `breakeven_payout_usd` | stake ÷ the denominator used above | Stake in dollars |
| `design_gap` | Brier under grouped validation − Brier under walk-forward, same arm, same test rows | Any calibrator proposal |
| `twin_mid`, `flag_prot_twin_lt90` | standard twin's mid on a quote 5c or tighter; flag if below 0.90 | Twin quote at build time |

### 10.2 Thresholds (shadow, $0 at risk)

| Rule | Threshold | Evidence | Shadow action |
|---|---|---|---|
| S949-1 Booster-set over-claim | `joint_overclaim` > 1.15 on a ticket with 8 or more tail-total or alt-spread legs | Normal ran 1.16–1.32 on 361 slates; the empirical product ran 0.98–1.03 | Log `BOOSTER_JOINT_OVERCLAIM`; print the break-even payout in dollars |
| S949-2 Validation-design guard | abs(`design_gap`) > 0.0002 Brier | Measured gap 0.000005–0.000029 on feature-free maps; 0.0002 is about ten of those standard errors [H] | Mark the proposal `LEAK_SUSPECT`; require a strictly chronological re-run before any verdict |
| A3 Sharpening guard (CLA-183) | any probability written above its source value | Sections 3, 4, 7 | Fail the audit row |
| Twin-mid check (CLA-171) | `flag_prot_twin_lt90` | Section 5.3 | Propose a different player; Protected stays on; never a tighter rung |

No side term, no clip, no blend. The thresholds 1.15 and 0.0002 are judgment set from the ranges above, not fitted.

### 10.3 Prototype (Python; **not executed**, the runner refuses Python)

Saved as `CLA-949_scripts/cla949_design_audit.py`. Core logic:

```python
import math

def emp_p(train, k, side):
    n = len(train)
    c = sum(1 for r in train if (r < k if side == "up" else r > -k))
    return (c + 0.5) / (n + 1)

def norm_p(k, sd):
    return 0.5 * (1.0 + math.erf(k / (sd * math.sqrt(2.0))))

def brier_cell(p, hit_rate):
    # mean (p - y)^2 over events that share one claim p
    return p * p - 2.0 * p * hit_rate + hit_rate

def design_scores(rows_by_season, k, side):
    # rows_by_season: {season: [residual, ...]}; returns (wf, loso, loso - wf)
    seasons = sorted(rows_by_season)
    tot = wf = lo = 0.0
    for s in seasons[7:]:          # 1999-2005 are burn-in; test seasons start 2006
        test = rows_by_season[s]
        h = sum(1 for r in test if (r < k if side == "up" else r > -k)) / len(test)
        past = [r for t in seasons if t < s for r in rows_by_season[t]]
        rest = [r for t in seasons if t != s for r in rows_by_season[t]]
        wf += len(test) * brier_cell(emp_p(past, k, side), h)
        lo += len(test) * brier_cell(emp_p(rest, k, side), h)
        tot += len(test)
    return wf / tot, lo / tot, (lo - wf) / tot

def ticket_audit(legs, stake_usd, claim_key="p_norm"):
    # legs: dicts with p_norm, p_emp, and mid (None if no tight quote)
    claim = math.prod(l[claim_key] for l in legs)
    use_mid = all(l.get("mid") is not None for l in legs)
    ref = math.prod(l["mid"] if use_mid else l["p_emp"] for l in legs)
    ratio = claim / ref
    return {
        "n_legs": len(legs), "stake_usd": stake_usd,
        "joint_claim": claim, "joint_ref": ref,
        "ref_src": "mid" if use_mid else "emp",
        "joint_overclaim": ratio,
        "breakeven_payout_usd": stake_usd / ref,
        "flag_booster_joint_overclaim": len(legs) >= 8 and ratio > 1.15,
    }
```

The saved file adds the arm definitions, the leg and ticket rows of section 10.4, scope and standing-rule checks (core six sports, `*PROT` on YES player props, Protected Picks on, exactly 16 Dabble legs) and a self-test.

First checks when Python is available: `python3 cla949_design_audit.py --selftest` must print `selftest ok`, and `design_scores` on the `a0_nfl.jsonl` total residuals at k = 21.25, side "up", must reproduce the walk-forward and grouped claims in `a2_join.jsonl` season by season.

### 10.4 Shadow-output schema (one JSON line per audited ticket)

```json
{
  "schema": "cla949.design_audit.v1",
  "ts_utc": "2026-12-30T15:10:00Z",
  "ticket_id": "string",
  "venue": "kalshi | dabble",
  "stake_usd": 0.0,
  "n_legs": 15,
  "protected_picks": true,
  "joint_claim": 0.5687, "claim_src": "p_norm | cal_p",
  "joint_ref": 0.4473, "ref_src": "mid | emp",
  "joint_overclaim": 1.271,
  "breakeven_payout_usd": 22.36,
  "flag_booster_joint_overclaim": true,
  "legs": [{
    "ticker": "string", "sport": "nba|nfl|nhl|ncaab|ncaaf|mlb",
    "leg_class": "PROT_YES_FLOOR|NO_CEILING|TAIL_TOTAL_NO|TAIL_TOTAL_YES|ALT_SPREAD_NO|ALT_SPREAD_YES",
    "side": "yes|no", "strike": 62.5, "close_line": 41.5, "distance": 21.0,
    "p_norm": 0.941, "p_emp": 0.926, "d_shape": 0.015, "n_train": 7000,
    "ask": null, "bid": null, "mid": null,
    "twin_mid": null, "flag_prot_twin_lt90": false,
    "quote_ts_utc": null, "minutes_to_start": null,
    "result": null, "graded_ts_utc": null
  }],
  "proposal_checks": [{"proposal_id": "string", "design_gap": -0.000005, "flag_leak_suspect": false}]
}
```

### 10.5 Promotion and demotion criteria (pre-registered)

Nothing below can be evaluated until results for games from December 27 onward are opened for research, and that is Blaine's decision.

S949-1 (booster-set audit) may become a pre-bet warning only if all hold on tickets never used to set it:
1. At least 150 audited sets of 8 or more booster legs over at least 30 slates, in sports with real Kalshi tail-total or alt-spread quotes.
2. Flagged sets realize a perfect-ticket rate below their claim with a forward t-statistic of 3.0 or more, and unflagged sets are inside ±1 standard error of theirs.
3. The reference product (mid, or empirical where no tight mid exists) has a slate-level calibration z inside ±2.
4. Same sign in both chronological halves.

The empirical NFL map may replace the Normal as the no-quote fallback only if, on legs that do have a tight mid, it sits within ±1.0 point of the hit rate in every 90%+ band, scores within +0.0005 Brier of the mid, and beats the Normal with a forward t of 3.0 or more. The NFL has one regular-season week and the playoffs left this season, so this is a 2027-season test; MLB follows from spring under CLA-554 and CLA-647.

S949-2 is a process rule and needs no outcome data. Retire it if 20 consecutive proposals show a gap below 0.00005.

Demotion: retire S949-1 after 60 slates without meeting conditions 1–4, or at once if flagged sets out-perform their claim by 2 standard errors.

---

## 11. How the standing rules apply

- Protected Picks stays enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Section 5 uses the standard twin only as a price reference.
- When a protected or ceiling leg fails a check, or a safer rung is at its exposure cap, the replacement is a **different player**, never a tighter rung.
- Dabble slips stay at exactly 16 legs.
- Hit probability and calibration rank above quote EV. The dollar figures are break-even payouts on a $10 ticket; no stake is proposed.
- No NCAAB conclusion here changes live-ticket eligibility.

---

## 12. Multiple-testing ledger

About 354 cells were examined in this run (file `multiple_testing_ledger.jsonl`):

| Family | Cells |
|---|---:|
| A: NFL design contrasts (7 groups × 11), buckets (69), selection (30), sets (12) | 188 |
| B: placed legs (84), protected split and folds (15) | 99 |
| C: side bands (14), offset walk-forward (3) | 17 |
| D: cap designs (20), reliability bands (30) | 50 |

A Bonferroni bound over 354 cells needs about |z| ≥ 3.8. What clears it: the clip and sharpen rejections (z 10 to 17), sharpening on tracker legs (z 6.0), the NCAAB cap and mid gains (z 4.2 and 6.2), the Normal's bias on YES Over floors (z 5 to 10 by band) and E − N on YES Over floors (z −3.9, a repeat of CLA-554's direction). The slate-level Normal over-claim (z −2.8 to −3.4, three correlated cells) does not clear it on its own; it follows from the leg-level bias, which does at 95–97% (z −4.6).

No positive result is claimed, so no correction changes a verdict.

---

## 13. Limits and what was not verified

- **K6 was tested on maps with no features.** Season-grouped validation can leak through features that carry later information (player identity, encodings fitted on all seasons). A feature-free residual map cannot show that. The result says the design is harmless here, not that it is safe for a fitted model.
- **NFL events are line-relative research events, not Kalshi prices.** Distances use a .25 offset so no event can push; they are not exact Kalshi strikes. The Normal arm uses the training SD, not the production constant (13.5 for both NFL totals and margins as read at about 6:58 AM PT; the training SD was 13.42–13.68 and 13.20–13.25). With 13.5 the margin claims would be slightly lower than shown [U].
- **Only the NFL was run for K6.** MLB raw schedules and several multi-season extracts used by earlier briefs have been offloaded; NBA, NCAAB and NCAAF have one or two seasons.
- **Placed legs are a selected sample.** Protected floors sit on 4 dates and 24 games. The twin mid is the tracker's tip − 30 min row, not the quote at placement time.
- **Section 4's sets take every game of a week.** Real tickets choose legs; selection could change the dispersion.
- **Kaggle text** is still the Dec 17 scout summary; I did not read the write-ups [C]. K7 (symmetric matchup rows) was covered by CLA-554 as residual mirroring only.
- **Thread claims** were read from 700-character excerpts of harvested self-text; none has comments on disk.
- **Dabble:** no measurement (section 8).
- **The Python prototype was not executed.**
- **Sealed window.** The count of scored NFL rows dated Dec 27–28 (10) was seen while filtering; no score or result from them was printed or used.

---

## 14. Files and reproduction

All under `research/claude_architect/reports/CLA-949_scripts/`:

| File | Rows | What it is |
|---|---:|---|
| `a0_nfl.jsonl` | 7,506 | NFL games before Dec 27, 2026 with total and favourite-margin residuals |
| `a1_cells.jsonl` | 1,260 | Per test season × design × class × side × distance: claims and hit rate |
| `a2_join.jsonl` | 420 | The three designs side by side per cell |
| `a3_cells.jsonl`, `a4_buckets.jsonl` | 7 / 23 | Sections 3.2, 3.3, 3.5 |
| `a5_gcv.jsonl`, `a6_select.jsonl` | 6,460 / 85 | Grouped fits restricted to the past; section 3.4 |
| `a8_sets.jsonl` | 1,083 | Whole-slate booster sets, section 4 |
| `b0_placed_u.jsonl`, `b1_placed_recipes.jsonl` | 2,147 / 4 | Unique placed legs with a twin mid; section 5 |
| `c1_side_wf.jsonl` | 3,071 | Walk-forward side offset rows, section 6.2 |
| `d1_cap_designs.jsonl`, `d2_bands.jsonl` | 7,585 / 30 | Section 7 |
| `cla949_design_audit.py` | | Section 10.3 prototype. **Not executed.** |
| `multiple_testing_ledger.jsonl` | 4 | Section 12 |
| `README.md` | | The `jq` programs and golden values |

Golden values for a re-run: `a0_nfl.jsonl` has 7,506 rows (SD of the total residual 13.409); pooled walk-forward Brier 0.060970 for E and 0.061090 for N on 113,170 events; perfect slates 111, 165, 235 of 361; 108 and 86 protected legs in the twin-mid split with 99 and 70 hits.
