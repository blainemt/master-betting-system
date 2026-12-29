# CLA-199 — Walk-Forward Validation: BUM (Baseball Umpire Metric)

**Topic:** catalog item 1, r/Sabermetrics thread 1yja7zz (posted 2026-12-12, u/Medium-Green-7282), `research/discovery/reddit_alpha/catalog.md:5-47`.
**Author:** Claude Architect, Worker 7 (parallel runner). **Written:** 2026-12-27, 02:30 PST.
**Scope:** MLB only. BUM does not exist in NBA, NFL, NHL, NCAAB or NCAAF, and no other sport is touched.
**Status:** research only. Nothing here places a bet, edits production code, opens a database or sends an RFQ.

---

## 1. Verdict and summary

**Verdict: REJECT for promotion.** BUM, and the CALL and SELL numbers published with it, should not gate, veto, select, re-rung, size or boost any leg in 2027 builds. BUM stays a logged shadow field with zero weight.

The case, in order of weight:

1. **BUM is the wrong member of its own family for betting.** It grades accuracy, and accuracy has no direction. Across the 88 umpires in the public table, BUM grade correlates 0.98 with CALL, −0.96 with blown calls per game and −0.70 with SELL. Its correlation with net called strikes per game, the quantity that moves strikeouts, walks and runs, is between −0.06 and −0.56 depending on one unobserved split (which way an umpire's extra blown calls fall), with −0.40 to −0.44 the central value (§4.2). SELL alone correlates 0.75 to 0.95 with the same quantity. Anything BUM says about a strikeout leg, SELL says better.
2. **The sign is the reverse of the grade.** Where a direction exists, low-BUM umpires call more strikes: the bottom third nets about +0.5 called strikes per game and the top third about −0.4 (central case, §4.2). A "bad" umpire is slightly good for a strikeout floor and slightly bad for a NO ceiling.
3. **The effect on a 90%+ leg is a fraction of a point.** Between the extreme thirds of BUM, the predicted difference is +0.13 to +0.50 points on a YES 2+ floor, −0.13 to −0.48 on a NO 9+ ceiling and +0.12 to +0.47 on NO Over close+6.5, if the umpire is known exactly. Carried forward to Opening Day 2027 the central values are +0.27, −0.25 and +0.25 (§4.5).
4. **The executed walk-forward on disk sees nothing of that size.** On 12,240 starts and 9,778 real 2026 Kalshi legs, an umpire index built directly on strikeouts moved floors by +0.90 points (SE 0.59) and real floors against the mid by +0.32 (SE 1.57). No leg-level cell passes a multiple-testing correction (§4.6). BUM is a weaker pointer at the same mechanism.
5. **Leg-level proof is out of reach.** The central BUM contrast needs about 45 seasons to reach z = 2.5 on the 2+ floor and about 90 at its 2027 size (§4.8).
6. **The variance channel is negligible.** The extra wrong calls of a bottom-third umpire add 0.027 to a starter's strikeout variance of roughly 5. That costs a 2+ floor 0.06 points and a NO 9+ ceiling 0.03 (§4.7).
7. **The public numbers cannot be used as a feature anyway.** The table on disk is one career snapshot through 2026-09-27. Joined to earlier games it is a look-ahead, and the leak is largest for the short-record umpires who sit at the top of the board (§4.9).

What does hold up: the thread's persistence claim. BUM is stable across four separate season transitions (0.70 to 0.76) and its numbers are internally consistent (§4.1). That makes it a good umpire grade. It does not make it a betting feature.

**What this session did and did not do.**

- **Executed here [C]:** a cross-section of the public leaderboard (88 umpires, 10,986 plate games); an exact decomposition of net called strikes on 2,267 located takes from 15 games; the direction of blown calls on that day; an in-sample join of public grades to that day's outcomes; consistency checks on the thread's correlations; effect sizes, power and dollar values. All with jq; programs in `CLA-199_scripts/README.md`.
- **Not executed:** a leg-level walk-forward of BUM itself. Three things block it on this box. There is no as-of BUM history (one public snapshot; pitch locations for one day only). Per-game plate umpires for 2023–2026 sit in zstd parquet, and this runner refuses Python and DuckDB. MLB is out of season and no MLB leg has ever been placed.
- **Used instead:** the executed outcome-level umpire walk-forward (`CLA-096_scripts/out_mlb_ump.json`, 6,878 games, 2024–2026). I re-read its real-leg, totals, stability and placebo blocks this session. It bounds what any umpire signal can do to a leg. The BUM-specific numbers are that bound scaled by how well BUM points at the mechanism.
- **Owed run:** `CLA-199_scripts/cla199_bum_asof_walkforward_proto.py`, written and unexecuted. It can decide whether a capped mean shift is worth carrying. It cannot rescue a gate or veto, because its best case is under one point per leg.

Evidence labels:

| Label | Meaning |
|---|---|
| [C] | Computed in this session with jq from files on disk |
| [T] | Reported by the thread author; not reproducible here (his pitch data are not on disk) |
| [W96] | Read from `CLA-096_scripts/out_mlb_ump.json`, an executed walk-forward. Not re-executed |
| [R95], [R170] | Taken from the CLA-095 or CLA-170 report without recomputation |
| [A] | Assumption |

---

## 2. Scope and standing rules

- Six core sports only. This brief concerns MLB.
- Every Kalshi parlay keeps Protected Picks on, and every YES player prop carries *PROT. A strikeout floor under any umpire is still a YES player prop with *PROT.
- Dabble slips are exactly 16 legs.
- When a safer ceiling rung is at its exposure cap, the builder switches to a different pitcher. An umpire grade never justifies a tighter rung on the same pitcher: the term is worth under half a point and one rung is worth 4 to 14 points [R170].
- Legs are ranked by true hit probability and calibration. Prices appear only as hit rate against mid and ask.
- Stakes are in dollars (§5.2).
- "Real legs" below means real 2026 Kalshi quotes with known results, not our tickets.

---

## 3. What BUM is

### 3.1 Definitions [T; formulas from `raw/um_methodology.md` via the catalog]

For every taken pitch, graded on the umpire's original call:

```
d        signed distance (inches) from the pitch to the ball-touch boundary of the 8.5-inch mid-plate zone
         (rulebook box + 1.45 in ball radius; batter-height top and bottom). d > 0 true strike, d < 0 true ball
p        league probability of a called strike at that d, edge and season
g        league accuracy = p if d > 0 else 1 − p.   "close" means g < 0.90 (about 25% of takes)
CALL     Σ (correct − g)                                  calls above the league line
SELL     Σ (called_strike − p) over close true balls       extra strikes on balls just off the plate
BUM raw  100 × (1 − Σ_misses w / Σ (1 − g)·w),  w = −ln(1 − g)   surprisal-weighted misses against expectation
BUM grade  BUM raw mapped to 50–99, 75 = league average
```

### 3.2 The identity that connects accuracy to direction [C]

Write `B` for Σ(called − p) over true balls and `S` for the same sum over true strikes. Then CALL = S − B, and net called strikes above expected is

```
CSAE = S + B = CALL + 2·B = CALL + 2·(SELL + RB)        RB = Σ (called − p) over routine true balls
```

Checked on the one day with locations: the identity holds to 0.001 called strikes in all 15 games (`oneday_game_decomp.jsonl`). It matters because strikeouts, walks and runs respond to CSAE, and BUM, CALL and SELL are each only a piece of it. The public table gives CALL and SELL per game but not RB. RB is tied to blown calls: on the sample day it correlates 0.91 with (blown balls called strikes − blown strikes called balls).

### 3.3 What the thread claims for betting

The catalog's use notes (`catalog.md:41-47`) say a low-BUM or high-SELL umpire raises called strikes, so strikeouts rise, walks fall and totals drop slightly, "useful as a tiebreaker on extreme tail totals". The thread itself makes no betting claim and tests no outcome. Its evidence is about the stability of the grade.

---

## 4. Evidence

### 4.1 The thread's own chronological tests [T, consistency C]

The author's year-to-year correlations are forecasts in time order: season N grades against season N+1 grades, 326 pairs over four transitions.

| Metric | 22→23 (80 pairs) | 23→24 (85) | 24→25 (80) | 25→26 (81) | Pooled |
|---|---:|---:|---:|---:|---:|
| BUM raw | 0.740 | 0.722 | 0.695 | 0.763 | 0.726 |
| CALL/100 | 0.651 | 0.700 | 0.634 | 0.707 | 0.670 |
| SELL/100 | 0.606 | 0.543 | 0.534 | 0.613 | 0.572 |
| Raw accuracy | 0.582 | 0.630 | 0.521 | 0.677 | 0.594 |

With 80 pairs a correlation of 0.73 has a 95% interval of about ±0.10, so the four BUM folds do not differ from each other.

Consistency checks I could run on his numbers:

| Metric | Odd/even half r | Full-season ceiling, mine (his) | First/second half r | Ceiling, mine (his) | Year-to-year over ceiling |
|---|---:|---:|---:|---:|---:|
| BUM raw | 0.618 | 0.764 (0.761) | 0.651 | 0.789 (0.786) | 0.954 |
| CALL/100 | 0.591 | 0.743 (0.741) | 0.576 | 0.731 (0.725) | 0.904 |
| Zone & Routine | 0.551 | 0.711 (0.708) | 0.600 | 0.750 (0.750) | 0.922 |
| Raw accuracy | 0.529 | 0.692 (0.691) | 0.538 | 0.700 (0.695) | 0.860 |
| SELL/100 | 0.621 | 0.766 (0.765) | 0.514 | 0.679 (0.671) | 0.748 |

- Every ceiling reproduces within 0.008. The small gaps are what averaging by season would produce.
- True-talent persistence across a winter is 0.95 for BUM and 0.75 for SELL. Matched half-seasons give the same picture: 0.593/0.631 = 0.94 for BUM and 0.447/0.550 = 0.81 for SELL.
- One figure does not reproduce. The author says the true first-half to second-half SELL correlation is 0.70 to 0.79. From his table it is 0.514/0.621 = 0.83. He may be using a pitch-level noise estimate that is not in the thread. Either way SELL drifts in season and BUM does not.
- In 2026, 2025 grades predicted first-half SELL at 0.608 and second-half SELL at 0.393. The directional half of the family changed under the challenge system in mid-season. BUM did not.
- At game level the grade is weak. With a shrink constant of 8.5 plate games [R95], a prior season's BUM predicts one game's BUM raw at about 0.954 × √(30/38.5) × √(1/9.5) = 0.27, or 7% of single-game variance [C].

What this establishes: **BUM passes a persistence test in four chronological folds.** It says nothing about strikeouts, walks or runs.

### 4.2 Does BUM point in a direction? [C]

Source: `CLA-095_scripts/um_leaderboard.jsonl`, 88 umpires who worked in the past year, career values 2022 to 2026-09-27. These are career averages, in sample. They describe umpires; they are not a forecast.

**Correlations across umpires.**

| Pair | All 88 | 78 with 60+ games | 72 with 100+ games |
|---|---:|---:|---:|
| BUM grade, CALL per game | 0.976 | 0.975 | 0.973 |
| BUM grade, blown calls per game | −0.957 | −0.955 | −0.956 |
| BUM grade, raw accuracy | 0.954 | 0.965 | 0.964 |
| BUM grade, SELL per game | −0.698 | −0.723 | −0.684 |
| CALL, SELL | −0.778 | −0.807 | −0.774 |
| BUM grade, plate games | −0.247 | 0.015 | 0.169 |
| SD of CALL / SELL per game | 0.99 / 0.74 | 0.96 / 0.72 | 0.90 / 0.69 |

BUM grade is CALL under another name at career level. The surprisal weighting buys stability (§4.1), not new information about the zone.

**Net called strikes.** By §3.2, NCS = CALL + 2·SELL + 2·RB. RB is not published. I model it as `q × (blown − league mean blown)`, where `q` is the share of an umpire's excess blown calls that are balls called strikes. On the sample day 18 of 28 blown calls went that way (q = 0.64, SE 0.09); without one nine-blown-call game it was 11 of 19 (0.58); the league curve expected 0.53. I use q = 0.5 as the central case and show 0 to 1.

| q | r(BUM grade, NCS), all 88 | Same, 60+ games | SD of NCS (60+ games) | r(SELL, NCS), 60+ games |
|---:|---:|---:|---:|---:|
| 0 | −0.064 | −0.127 | 0.88 | 0.765 |
| 0.25 | −0.240 | −0.291 | 0.89 | - |
| 0.50 | −0.400 | −0.437 | 0.93 | 0.920 |
| 0.75 | −0.535 | −0.560 | 0.99 | 0.955 |
| 1.00 | −0.640 | −0.656 | 1.07 | - |

For q between 0 and 0.75, BUM grade explains between 0.4% and 31% of the between-umpire variance in net called strikes, 16% to 19% at the central value. SELL explains 56% to 91%.

**Buckets by rank (11 umpires each).**

| Rank | BUM grade | Mean plate games | Under 60 games | CALL/G | SELL/G | Blown/G | Raw accuracy | NCS, q = 0 | NCS, q = 0.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1–11 | 95.8 | 84 | 5 | +1.54 | −0.71 | 0.78 | 93.46% | +0.11 | −0.38 |
| 12–22 | 90.5 | 120 | 2 | +1.13 | −0.60 | 0.94 | 92.97% | −0.07 | −0.40 |
| 23–33 | 84.5 | 134 | 1 | +0.74 | −0.58 | 1.11 | 92.69% | −0.42 | −0.58 |
| 34–44 | 79.5 | 127 | 0 | +0.32 | −0.04 | 1.17 | 92.35% | +0.24 | +0.14 |
| 45–55 | 74.2 | 135 | 1 | −0.04 | −0.07 | 1.31 | 92.05% | −0.18 | −0.14 |
| 56–66 | 70.6 | 140 | 0 | −0.36 | +0.12 | 1.45 | 91.85% | −0.13 | +0.05 |
| 67–77 | 66.7 | 135 | 0 | −0.54 | +0.25 | 1.55 | 91.76% | −0.04 | +0.24 |
| 78–88 | 53.8 | 123 | 1 | −1.66 | +1.03 | 1.86 | 91.11% | +0.41 | +0.99 |

**Thirds, umpires with 60+ plate games (26 each; 3,526 to 3,582 plate games per third).**

| BUM third | Grade range (mean) | CALL/G | SELL/G | Blown/G | NCS, q = 0 (SE) | NCS, q = 0.5 (SE) | NCS, q = 0.75 |
|---|---|---:|---:|---:|---:|---:|---:|
| Top | 81–97 (88.8) | +1.09 | −0.64 | 1.02 | −0.20 (0.16) | −0.45 (0.15) | −0.57 |
| Middle | 71–81 (75.5) | +0.01 | +0.05 | 1.29 | +0.10 (0.15) | +0.12 (0.14) | +0.12 |
| Bottom | 50–70 (62.5) | −0.93 | +0.54 | 1.65 | +0.15 (0.20) | +0.53 (0.20) | +0.72 |
| **Bottom − top** | | −2.01 | +1.18 | +0.63 | **+0.34** (0.26, z 1.3) | **+0.97** (0.25, z 3.9) | **+1.29** |

Reading:

- Inaccurate umpires lean toward the pitcher. The bottom third gives 1.2 more strikes per game on close balls than the top third and takes back 0.5 to 0.8 on true strikes; the rest depends on which way their blown calls fall.
- At the central q the lean is concentrated at the bottom: ranks 1 to 77 average within ±0.6 of zero and ranks 78 to 88 average +0.99.
- At q = 0 the relation is not monotone and not significant. The whole directional content of BUM rests on the unobserved RB term. That is reason enough to log CSAE directly and not infer it from a grade.

### 4.3 One day with pitch locations [C]

2025-07-04, 15 games, 2,267 takes, 484 close, 160 misses (`CLA-095_scripts/join_20250704.jsonl`, `takes_scored_logo_20250704.jsonl`). The public values are career numbers that include this day, so this is an in-sample look.

| Pair (n = 15; the SE of a correlation here is about 0.27) | r |
|---|---:|
| Public BUM grade, the game's own BUM raw | +0.53 |
| Public CALL/G, the game's CALL | +0.77 |
| Public SELL/G, the game's SELL | +0.43 |
| **Public BUM grade, the game's net called strikes (CSAE)** | **−0.52** (z −2.0) |
| The game's CALL, the game's CSAE | −0.53 |
| Public CALL + 2·SELL, the game's CSAE | +0.11 |
| Public BUM grade, strikeouts per plate appearance | −0.40 (z −1.5) |
| Public BUM grade, both starters' strikeouts | +0.01 |
| Public BUM grade, walks per plate appearance | +0.07 |
| Public BUM grade, total runs | −0.24 |
| The game's CSAE, strikeouts per plate appearance / walks per plate appearance | +0.30 / −0.42 |

| Half of the slate by public BUM grade | Games | Mean grade | CSAE | Strikeouts per PA | Both starters' strikeouts | Runs |
|---|---:|---:|---:|---:|---:|---:|
| Low | 7 | 66.7 | +1.27 | 0.235 | 9.29 | 10.7 |
| High | 7 | 90.6 | −0.58 | 0.213 | 10.14 | 9.4 |

- The direction found in §4.2 shows up again: lower grade, more net called strikes, more strikeouts per plate appearance.
- It does not reach the legs we would hold. Starters struck out more under the high-grade half. 29 of 30 starters cleared 2+ and none reached 9+, so the day carries no floor or ceiling information.
- CALL + 2·SELL without RB tracks a single game's CSAE at only 0.21 (0.77 without the one outlier game). RB has an SD of 1.8 called strikes per game that day.

### 4.4 Do the sizes agree with the executed walk-forward? [C from W96]

One SD of net called strikes between umpires is 0.88 to 0.99 per game (§4.2). Pushing that through the response constants gives the between-umpire spread of game outcomes, which the executed run measured independently from box scores (232 umpire-season pairs, 2023–2026):

| Outcome per game, both starters | Pitch route (this report) | Outcome route [W96] | Year-to-year r of the outcome route |
|---|---:|---:|---:|
| Strikeouts | 0.93 × 0.21 × 0.60 = **0.117** | **0.156** | 0.090 (lower bound of the spread is zero) |
| Walks | 0.93 × 0.20 × 0.60 = **0.112** | **0.121** | 0.177 (z 2.7) |
| Runs | 0.93 × 0.135 = **0.126** | **0.237** | 0.107 |

Constants: 0.21 strikeouts and 0.20 walks per flipped call [R95, measured on the sample day and matching the framing literature], 30% of a game's takes per starter [R95], 0.135 runs per called strike [R95].

The walk figures agree within 8% and walks are the one outcome whose spread is itself significant. Strikeouts agree within the noise. Two independent sources give the same small number. The share of it that BUM can reach is |r| = 0.44 at the central q: about **0.05 strikeouts per game, 0.026 per starter, per SD of BUM grade**.

### 4.5 Predicted effect of BUM on our legs [C]

Bottom third of BUM minus top third, umpire known exactly. Sensitivities per strikeout of starter mean are 6.2 (2+), 10.8 (3+), 9.2 (8+), 5.9 (9+) and 3.9 (10+) points [R170]; per run, 2.7 points at close+6.5 and 4.8 at close+4.5 [R95].

| Case | NCS gap | Strikeouts per starter | YES 2+ | YES 3+ | NO 8+ | NO 9+ | NO 10+ | Runs per game | NO Over close+6.5 | NO Over close+4.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| q = 0 | 0.34 | 0.022 | +0.13 | +0.23 | −0.20 | −0.13 | −0.08 | −0.05 | +0.12 | +0.22 |
| q = 0.5 (central) | 0.97 | 0.061 | +0.38 | +0.66 | −0.57 | −0.36 | −0.24 | −0.13 | +0.36 | +0.63 |
| q = 0.75 | 1.29 | 0.081 | +0.50 | +0.88 | −0.75 | −0.48 | −0.32 | −0.17 | +0.47 | +0.84 |
| Central, Opening Day 2027 (× 0.7) | 0.68 | 0.043 | +0.27 | +0.46 | −0.40 | −0.25 | −0.17 | −0.09 | +0.25 | +0.44 |

- The 0.7 factor is 0.81 for one winter of SELL-type decay (§4.1) times about 0.86 for the 28% fall in true SELL spread since 2023 that career averages do not yet show [A from T].
- Challenges remove part of every original-call tendency from the final call. CLA-095 puts the surviving share at 0.5 to 0.8 [A]. Applying it takes the 2027 floor figure to +0.13 to +0.21 points.
- Per SD of BUM grade, not per extreme third, the central effect is 0.16 points on a 2+ floor and 0.15 on a NO 9+ ceiling.
- Signs for anyone reading a grade: **low BUM helps YES strikeout floors and NO Over totals, and hurts NO strikeout ceilings.** No sign is large enough to act on.

### 4.6 The executed leg-level walk-forward [W96]

`bt_mlb_ump.py` (run 2026-12-26 22:44 PST; audited line by line in CLA-170 §4.2, no look-ahead found). It indexes each plate umpire on his earlier strikeout residuals, expanding by date, 2023 burn-in. Thirds use cut points from earlier seasons. The "high" third is the more-strikeouts third, which corresponds to low BUM. I re-read every block quoted below from the output file this session (program P9); the script itself was not re-run.

**Protected YES floors and NO ceilings, all starts, 2024–2026 (12,240 starter rows).**

| Leg | Low third (n 3,359) | Middle (n 5,188) | High third (n 3,693) | High − low (SE) | z | BUM third contrast predicted, central (2027) |
|---|---:|---:|---:|---:|---:|---:|
| YES 2+ | 92.47% | 93.79% | 93.37% | +0.90 (0.59) | 1.5 | +0.38 (+0.27) |
| YES 3+ | 82.49% | 83.85% | 83.70% | +1.21 (0.88) | 1.4 | +0.66 (+0.46) |
| YES 4+ | 69.07% | 70.18% | 69.75% | +0.68 (1.07) | 0.6 | - |
| NO 8+ | 84.70% | 85.10% | 85.03% | +0.33 (0.88) | 0.4 | −0.57 (−0.40) |
| NO 9+ | 91.37% | 91.50% | 91.63% | +0.26 (0.65) | 0.4 | −0.36 (−0.25) |
| NO 10+ | 95.95% | 95.89% | 95.48% | −0.47 (0.48) | −1.0 | −0.24 (−0.17) |

**Real 2026 Kalshi legs, pre-game, width under 5c, ask ≥ 0.85.**

| Set | Third | Legs | Hit | Mid | Hit − mid (SE) | Hit − ask |
|---|---|---:|---:|---:|---:|---:|
| YES floors (3,120 legs, 1,776 games, 181 dates) | Low | 841 | 89.06% | 89.08% | −0.02 (1.10) | −1.03 |
| | Middle | 1,402 | 88.80% | 89.18% | −0.38 (0.91) | −1.40 |
| | High | 877 | 89.62% | 89.32% | +0.30 (1.12) | −0.74 |
| NO ceilings (6,658 legs, 2,158 games, 184 dates) | Low | 1,798 | 91.43% | 91.16% | +0.27 (0.88) | −0.60 |
| | Middle | 3,034 | 90.31% | 91.17% | −0.86 (0.71) | −1.74 |
| | High | 1,826 | 90.25% | 91.10% | −0.85 (0.84) | −1.74 |

Floors, high − low against the mid: +0.32 (SE 1.57, z 0.2). Ceilings: −1.12 (SE 1.22, z −0.9). Slope of (hit − mid) on the index: floors z 1.8 by game, ceilings z −0.5.

**Tail totals, 3,778 games with a clean close, 2024 to August 2025.**

| Leg | Low third (n 998) | Middle (n 1,626) | High third (n 1,154) | High − low (SE) | z | BUM contrast predicted, central (2027) |
|---|---:|---:|---:|---:|---:|---:|
| NO Over close+4.5 | 80.96% | 80.57% | 83.80% | +2.84 (1.61) | 1.8 | +0.63 (+0.44) |
| NO Over close+6.5 | 88.88% | 89.67% | 90.64% | +1.76 (1.29) | 1.4 | +0.36 (+0.25) |
| NO Under close−4.5 | 87.27% | 86.78% | 86.48% | −0.79 (1.41) | −0.6 | - |

Total minus close on the strikeout index: −0.39 runs per unit (z −2.5; placebo p 0.007). It ranks seventh of 52 tests and fails a 5% false-discovery correction [R170]. There is no 2026 totals test.

Mechanism slopes behind those cells: walks z 4.1 (placebo p 0.003), strikeouts z 1.7 (placebo p 0.06). By season the strikeout slope was +0.18, +0.24 and 0.00 in 2024, 2025 and 2026.

Reading for BUM:

- Signs agree with the mechanism on floors and totals. Nothing reaches z = 2 after correction.
- The mid is within 0.4 points of the hit rate in every floor cell. The price already carries whatever the umpire adds.
- Every BUM-predicted contrast is smaller than the standard error of the three-season test built to find it. A BUM version of this table would look like noise whether the mechanism is real or not.
- A veto of the low-strikeout third raised the real-floor hit rate by 0.02 points while discarding 27% of legs [R170]. A BUM-based veto points at the same umpires less accurately.

### 4.7 The variance channel [C]

BUM measures how often an umpire is wrong, so its natural effect is extra noise in ball-strike counts. A bottom-third umpire makes 2.0 more wrong calls per game than a top-third one (the CALL gap in §4.2). Each flips a starter's strikeout expectation by ±0.21, and a starter sees 30% of them:

```
added variance per starter = 2.01 × 0.30 × 0.21² = 0.027 strikeouts²      (starter strikeout variance is 5 or more [A]: mean 4.69, over-dispersed)
change in P(K ≥ k) = (v / 2) × [P(K = k − 1) − P(K = k)]
```

| Leg | Change, bottom third against top third |
|---|---:|
| YES 2+ | −0.06 points |
| YES 3+ | −0.04 |
| NO 8+ | −0.04 |
| NO 9+ | −0.03 |

Noise hurts floors and ceilings alike, as it should, by a few hundredths of a point. There is no "low-BUM games are chaotic" veto in this.

### 4.8 What it would take to see the effect [C]

Seasons of data for the extreme-third contrast to reach z = 2.5, using the cell sizes and clustered errors of §4.6:

| Leg | q = 0 | Central | q = 0.75 | Central at 2027 size |
|---|---:|---:|---:|---:|
| YES 2+ (SE 0.59 over three seasons) | 375 | 45 | 26 | 92 |
| NO 9+ (SE 0.65 over three seasons) | 499 | 60 | 35 | 123 |
| NO Over close+6.5 (SE 1.29 over 1.55 seasons) | 1,032 | 128 | 73 | 260 |

The grade keeps its rank order for years. Its link to the zone does not: SELL loses a quarter of its signal each winter and reshuffled inside 2026. No leg-level gate on BUM can be passed honestly. Any future use has to rest on the chain (as-of grade predicts game CSAE, CSAE predicts strikeouts and walks in the current regime), with leg results as a no-harm check.

### 4.9 Why the public snapshot cannot be backtested [C]

- The table is one snapshot, career scope, through 2026-09-27, limited to umpires who worked in the past year. Umpires who left before then are missing from every earlier season.
- Each graded game is inside the career average. The induced inflation of a slope of game called-strike residual on the career value is σ²/(n·τ²), with single-game noise variance 7.20 and career spread 0.90 [R95]:

| Career plate games | 11 | 23 | 33 | 60 | 137 |
|---|---:|---:|---:|---:|---:|
| Slope inflation | 81% | 39% | 27% | 15% | 6.5% |

- The short-record umpires are not spread evenly. Ten of the 88 have under 60 games; five of them are in the top 11. The top of the board is where the leak and the noise are both largest. Ranks 1 and 2 have 23 and 11 games.
- The same trap has been measured elsewhere in this repo: one PFF snapshot inflated coverage effects four times or more (CLA-118), and single KenPom and Cleaning the Glass snapshots leaked in the same way (CLA-085).

The public site is a validation target for a local rebuild, once per season. It is never a feature.

### 4.10 Other BUM material on disk

| Item | State | Note |
|---|---|---|
| `research/freebuff_runs/queue/FBQ-822_reddit_bum_umpire_skill_mlb.txt` | Queued, not run | Its gate asks for a Brier win over the market plus positive taker return. By §4.8 that returns "no edge" whether or not the chain is real. Amend before launch (ticket B-T4) |
| `research/daex_cloud/outputs/wave3/lane7/lane7_mlb_umpire_bum.py` | Helper code only, no results | Shrinks scorecard accuracy, consistency and called-strike bias at 40 games. "Consistency" is the measure the thread shows rewards a stable biased zone; drop it. No effect is asserted, which is correct |
| `research/live_snipe/tail_total_boosters.py` (BP-88) | 1,281 lines when checked at 02:18 PST on 2026-12-27 | No MLB or umpire branch. None should be added on this evidence |
| CLA-095, CLA-170 | Reports | Design and outcome-level validation. This report adds the BUM-to-direction link, the size cross-check, the variance channel and the leak audit |

---

## 5. Verdict by leg role

### 5.1 Role table

| Role | Evidence | Size | Verdict |
|---|---|---|---|
| 90%+ legs, any class | §4.5, §4.6 | Under half a point between extreme thirds; nothing at z 2 after correction | Reject as gate or selector |
| Protected YES star floors (strikeouts 2+, 3+, *PROT) | 12,240 starts; 3,120 real legs | Predicted +0.27 at 2027 size; observed +0.90 (SE 0.59) for a direct strikeout index, +0.32 (SE 1.57) against the mid | Reject. No veto, no rung change, *PROT unchanged |
| Right-tail breakouts (YES on high rungs) | 7,753 real legs under wide umpires [R170] | Hit 12.28% against a 12.73% ask; wide minus narrow −1.6 (SE 2.2) | Reject. A low grade is not a reason to buy a ceiling YES |
| NO ceilings (8+ to 10+) | 12,240 starts; 6,658 real legs | Predicted −0.17 to −0.40; observed +0.33, +0.26, −0.47 | Reject. Ceilings are the legs a low grade would hurt, by an amount too small to see |
| Tail-total and spread boosters | 3,778 games, pre-2026 | Predicted +0.25 on NO Over close+6.5; observed +1.76 (SE 1.29) | Reject. Not a tiebreaker either: the tie it would break is within its own error |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk | Same marginals | Reject as a leg chooser |
| Combo multiplier efficiency | - | Changes no quote and no multiplier | Not applicable |
| Pre-bet audit | §7.5 | - | One print-only line; never blocks |
| Post-mortem audit | §7.6 | - | Informational tag with a cap on attribution |

### 5.2 Dollars [C]

- **Kalshi combo, six legs at 93%, $25 stake.** Win probability 64.70%, fair payout $38.64. One strikeout leg better by 0.38 points adds $0.10 of expected value; by 0.27 points, $0.07; by 0.13 points, $0.04.
- **Dabble slip, 16 legs at 95%, $10 stake.** Sweep probability 44.01%, fair payout $22.72. Two strikeout legs each better by 0.27 points add $0.06.

Those are the gains from being right about an extreme-third umpire. Being wrong costs the same. Level errors already on record are several times larger: the 2+ floor fell 1.5 points from 2025 to 2026, walk-forward models over-predicted it by 1.6 to 2.1 points, and asks ran about 1 point above realized hit rates on these legs [R95, W96].

---

## 6. Promotion criteria

Fixed before any run. Passing B0 to B5 makes a capped mean shift inside the strikeout and walk marginals (§7.3). B6 to B8 are the bars for any selector, veto or booster use.

| # | Criterion | Pass rule | Status today |
|---|---|---|---|
| B0 | Availability | Timestamped plate-umpire snapshot before decision time for ≥ 98% of games; first-seen lead time measured | **Not measurable.** No pre-game MLB officials snapshot on disk |
| B1 | Rebuild fidelity | Local as-of rebuild reproduces season-level BUM raw year-to-year r within 0.10 of 0.726 and correlates ≥ 0.90 with the public season table | **Not run.** One day rebuilt; pitch locations for other days are not on disk |
| B2 | Persistence at game level | Game BUM raw on the as-of index, t ≥ 4 pooled and positive in each season | **Not run.** Public persistence is strong (§4.1), so this should pass |
| B3 | Direction | Game CSAE on as-of BUM: z ≤ −2.5 pooled and negative in each of the last three seasons. **And** the BUM coefficient given as-of SELL has |z| ≥ 2 | **Not run.** In-sample cross-section: z 1.3 to 3.9 depending on q. If the partial fails, BUM is dropped and only SELL and CSAE are carried |
| B4 | Response | Strikeout and walk residuals on as-of CSAE: z ≥ 2.5 by date, placebo p ≤ 0.01, right sign in 2026 and 2027 separately | **Fail for strikeouts** on the outcome index (z 1.7, 2026 slope 0.00). Walks pass (z 4.1) |
| B5 | No harm | On 90%+ floors and ceilings separately: no rung with a Brier harm at z ≤ −2; calibration gap within ±1.0 point in each BUM third | **Not run for BUM.** The unshrunk outcome index harmed 6+, 8+ and 9+ [R170] |
| B6 | Real prices | Slope of (hit − mid) on the as-of index, z ≥ 2.5 by game, mechanism sign on floors and ceilings both, width under 5c | **Fail** on the outcome index: floors z 1.8, ceilings z −0.5 |
| B7 | Selector or veto | A third-based rule lifts realized hit rate ≥ 1.0 point with z ≥ 2.5 in two separate seasons and on real legs | **Fail.** +0.02 points on real floors. Predicted BUM size is under the bar by construction |
| B8 | Multiplicity | The deciding test passes Benjamini-Hochberg at 5% across every test in the run | Only walks pass in the executed run |

**What would change the verdict:** B1 to B4 passing with 2026 and 2027 shown separately moves CSAE, not BUM, to a capped mean shift. BUM itself is promoted to anything only if the B3 partial passes. Nothing foreseeable reaches B7.

---

## 7. Implementable output

### 7.1 Feature definitions (all as of the day before the game)

Per taken pitch, original call, league curve fitted on the trailing 365 days ending before the first day of the pitch's month:

```
d, edge      = edge_distance(plate_x, plate_z, sz_top, sz_bot, stand)        inches; edge ∈ {in, out, top, bot}
p            = curve[edge][floor(d / 0.25)]                                    widen bins until 200 pitches
g            = p if d > 0 else 1 − p ;  close = g < 0.90
w            = −ln(1 − min(g, 0.995))
```

Per game `G`:

```
CALL_G = Σ (ok − g)          SELL_G = Σ_{d<0, close} (cs − p)        RB_G = Σ_{d<0, not close} (cs − p)
CSAE_G = Σ (cs − p)          check: |CALL_G + 2·(SELL_G + RB_G) − CSAE_G| < 1e-6
AW_G   = Σ_{misses} w        EW_G = Σ (1 − g)·w                      BUMraw_G = 100·(1 − AW_G / EW_G)
```

Per umpire `u` before date `t`, over his `n` earlier plate games:

```
bum_asof   = 100·(1 − (Σ AW + 8.5·ēw) / (Σ EW + 8.5·ēw))        ēw = league mean EW per game to date; shrinks to 0
call_asof  = Σ CALL / (n + 9.5)
sell_asof  = Σ ω·SELL / (Σ ω + 8)        ω = 0.97^(games ago) × 0.81^(winters) × 0.5 if before the 2026 break  [R95]
ncs_asof   = Σ ω·CSAE / (Σ ω + 9)
bum_pct    = rank of bum_asof among umpires active in the trailing 365 days with n ≥ 30
```

BUM and CALL carry no in-season decay (the thread finds none); SELL and CSAE do.

### 7.2 Thresholds

| Name | Rule | Use |
|---|---|---|
| `MIN_UMP` | 30 prior plate games before an umpire is ranked | Below it every index is read as league average |
| `BUM_LOW` / `BUM_HIGH` | `bum_pct` ≤ 0.20 / ≥ 0.80 | Information only. Each should fire on about 20% of covered games; outside 10% to 30% over 30 days means the centring is wrong |
| Strikeout shift cap | |Δλ| ≤ 0.15 strikeouts per starter | Applies only after B0–B5 pass |
| Runs shift cap | |Δ| ≤ 0.15 runs per game | Same |
| Unknown umpire | Index 0, `covered = false` | Never fails closed |

### 7.3 Integration pseudocode (shadow; weight zero today)

```
def ump_bum_shadow(game, leg, now):
    ump = posted_plate_umpire(game, received_before=now)            # None if not posted
    if ump is None or ump.games_prior < MIN_UMP:
        return row(leg, covered=False, d_pp=0.0)
    f = asof_features(ump, as_of=game.date - 1)                      # §7.1
    theta_k, theta_bb, theta_r = 0.0, 0.0, 0.0                       # literature priors 0.21, −0.20, −0.135 × rho_final
                                                                     # stay at 0 until B0–B5 pass
    if leg.market == "pitcher_k":
        d_lambda = clip(theta_k * f.ncs_asof * 0.30, -0.15, 0.15)
        p_shadow = rung_prob(leg, lambda_base + d_lambda)
    elif leg.market == "game_total":
        p_shadow = total_prob(leg, runs_base + clip(theta_r * f.ncs_asof, -0.15, 0.15))
    else:
        p_shadow = leg.p_base
    # BUM enters nothing. It is logged so B3 can be graded.
    return row(leg, covered=True, feats=f, p_shadow=p_shadow, d_pp=100 * (p_shadow - leg.p_base))
```

Rules that do not change: Protected Picks on, *PROT on every YES player prop, 16 legs on Dabble, switch pitcher at an exposure cap.

### 7.4 Prototype and shadow schema

Prototype Python: `CLA-199_scripts/cla199_bum_asof_walkforward_proto.py` (unexecuted). It builds §7.1 from pitch-level Statcast, writes one row per game and reports B2 to B5 by season. Its header lists three self-checks that must pass before any number is quoted.

Shadow row `ump_bum_wf_v1`, one JSON line per candidate leg. It extends CLA-170's `ump_cs_wf_v1` and shares its keys. Values are placeholders showing types.

```json
{
  "schema": "ump_bum_wf_v1",
  "mode": "shadow",
  "sport": "MLB",
  "game_pk": 0,
  "official_date": "2027-04-02",
  "season": 2027,
  "regime": "abs_2026",
  "decision_ts": "2027-04-02T20:10:00Z",
  "first_pitch_ts": "2027-04-02T23:05:00Z",
  "ump": {"hp_id": 0, "src": "posted", "first_seen_ts": "2027-04-02T19:45:12Z", "games_prior": 0, "covered": true},
  "bum": {
    "as_of_date": "2027-04-01",
    "bum_asof": 0.0, "bum_pct": 0.5,
    "call_asof": 0.0, "sell_asof": 0.0, "ncs_asof": 0.0,
    "blown_b2s_per_g": 0.0, "blown_s2b_per_g": 0.0,
    "tilt": {"in": 0.0, "out": 0.0, "top": 0.0, "bot": 0.0},
    "curve_window": "trailing_365d", "curve_fit_month": "2027-04"
  },
  "leg": {
    "leg_key": "KXMLBKS-...", "market": "pitcher_k", "side": "YES", "rung": 2, "prot": true, "role": "yes_floor",
    "p_base": 0.0, "theta": 0.0, "p_shadow": 0.0, "d_pp": 0.0,
    "bid": 0.0, "ask": 0.0, "mid": 0.0, "width": 0.0, "quote_ts": "2027-04-02T20:09:40Z"
  },
  "flags": [],
  "graded": {"hit": null, "actual": null, "hp_actual_id": null,
             "game": {"takes": null, "call": null, "sell": null, "rb": null, "csae": null, "bum_raw": null}}
}
```

- `src` ∈ `posted`, `rotation`, `final_backfill`, `unknown`. Backfill rows never count toward B0.
- `role` ∈ `yes_floor`, `no_ceiling`, `right_tail_yes`, `tail_total_no_over`, `tail_total_yes_over`, `dabble_more`, `dabble_less`.
- `prot` is true on every YES player prop.
- `theta` is 0 and `p_shadow` equals `p_base` until B0–B5 pass.
- Weekly roll-up by `role` × BUM third: legs, games, hit rate, mean `p_base`, mean mid, mean ask, Brier for base and mid, game-clustered SE, and the slope of game `csae` on `bum_asof` and on `sell_asof`.

### 7.5 Pre-bet audit line (print only)

```
MLB <away>@<home>  HP: <name> (src=<posted|rotation|unknown>, prior games <n>)  BUM pct <0–100>  NCS idx <±x.xx>/g  [BUM_LOW|BUM_HIGH]
```

No status, no block, no size change. `unknown` passes silently.

### 7.6 Post-mortem rule

- Next morning, compute the game's CSAE and BUM raw from final Statcast, on original calls.
- Tag `UMP_TIGHT_GAME` at CSAE ≤ −5.4 and `UMP_WIDE_GAME` at ≥ +5.4 (two SDs of single-game noise [R170]). Tag `UMP_ROUGH_GAME` when blown calls are 5 or more; the league mean is 1.3 per game and the sample day had one such game in 15.
- A tight game costs a starter at most 5.4 × 0.21 × 0.30 = 0.34 strikeouts. The tag may be recorded as a contributing factor only on a floor that missed by exactly one strikeout, and never as the primary cause.
- A pre-game BUM grade is never cited as a cause. It predicts 7% of one game's BUM raw (§4.1).

---

## 8. Tickets

| ID | Priority | Owner | Task | Done when |
|---|---|---|---|---|
| B-T1 | P1 | Freebuff or serial runner (Python) | Re-pull pitch-level Statcast 2022–2026 with location columns (CLA-095 ticket U2) and run the §7.4 prototype | `out_bum_wf.json` exists; identity gap under 1e-6; B1–B5 tables by season |
| B-T2 | P1 | Same | From that run, report the direction of blown calls by BUM third (the q of §4.2) and the B3 partial of BUM given SELL | q with an interval; decision to keep or drop `bum_asof` |
| B-T3 | P1 | Same | Feed `out_bum_wf_game_idx.jsonl` into `CLA-096_scripts/bt_mlb_ump.py` in place of its outcome index, for real Kalshi legs at 85c+ and 90c+ and for totals | Third tables for BUM and for CSAE side by side, with the placebo |
| B-T4 | P2 | Strategy Lab | Amend queued FBQ-822 before launch: replace its market-beating gate with B0–B8, require a centred index, original calls and a 2026-only table | Brief amended |
| B-T5 | P1 | Ops | From the first spring game, snapshot Stats API officials every 15 minutes from four hours before first pitch with a receive time (CLA-095 U4) | B0 measurable after seven game days |
| B-T6 | P2 | Whoever owns the cloud lane | In `lane7_mlb_umpire_bum.py`, drop the consistency field and set the game prior from measured reliability (8 to 10 plate games for pitch-level metrics; 230 to 390 for outcome-level ones) | Helper updated; still asserts no effect |
| B-T7 | P2 | Strategy Lab | Export `games_2023..2026.parquet` (`game_pk`, `official_date`, `hp_ump_id`) to JSONL (CLA-095 U1, still open) | A jq-readable umpire key for every game |

No ticket touches production code.

---

## 9. Limitations

- **No leg-level walk-forward of BUM was executed.** The leg tables in §4.6 are for a strikeout-outcome index, read from a saved output. The BUM columns are predictions from a chain, not measurements.
- **The direction result depends on q.** At q = 0 BUM has no usable direction at all; at q = 0.75 it has a moderate one. The one-day estimate of q rests on 28 blown calls, seven of them from one game. Ticket B-T2 settles it.
- **The leaderboard is career data in sample.** §4.2 describes how grades and zone size co-vary across umpires. It is not a forecast, and the top of the board mixes skill with small samples.
- **Per-game public values are rounded** to two decimals for CALL and SELL and to whole grades for BUM. That does not affect correlations of this size.
- **Constants are borrowed.** Strikeouts and walks per flipped call come from one day and the framing literature; points per strikeout from all-starts rung tables. A quarter either way does not change any verdict.
- **The 0.7 forward factor is an assumption** built from the thread's own decay figures. The challenge-survival share is a second, unmeasured discount.
- **One season of real prices,** all at 85c and above, none of them ours.
- **Thread numbers are self-reported.** I checked their internal consistency, not their arithmetic on raw pitches.

---

## Appendix A. Files

| Path | Role |
|---|---|
| `research/discovery/reddit_alpha/catalog.md:5-47`, `raw/bum_thread.txt`, `raw/um_*.md` | Thread, comments and site pages |
| `research/claude_architect/reports/CLA-095_scripts/um_leaderboard.jsonl` | 88 public career rows |
| `.../CLA-095_scripts/takes_scored_logo_20250704.jsonl`, `join_20250704.jsonl` | One day of scored takes; join of public grades, local metrics and outcomes |
| `.../CLA-096_scripts/out_mlb_ump.json`, `bt_mlb_ump.py` | Executed outcome-level walk-forward and its script |
| `.../CLA-199_scripts/um_bum_ncs.jsonl` | Leaderboard rows with net-called-strike proxies at q = 0, 0.5, 0.75 and the BUM third |
| `.../CLA-199_scripts/oneday_game_decomp.jsonl` | Per-game CALL, SELL, RB, CSAE, blown-call direction and identity gap |
| `.../CLA-199_scripts/cla199_bum_asof_walkforward_proto.py` | Unexecuted prototype |
| `.../CLA-199_scripts/README.md` | The jq programs behind every [C] number |
| `research/freebuff_runs/fbq529_work/*.parquet` | Plate umpires, starter lines, Kalshi strikeout quotes (zstd; unread here) |
| `cla-095_...integration.md`, `cla-170_...called_strike_tendency.md` | Design and outcome-level validation this report builds on |
