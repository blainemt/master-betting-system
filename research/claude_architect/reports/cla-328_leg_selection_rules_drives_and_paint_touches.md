# CLA-328 — Leg-Selection Rules: Drives and Paint Touches

**Author:** Claude Architect, Worker 6 · **Date:** December 27, 2026 (run 3:54–4:23 PM PT) · **Status:** research and shadow only. Nothing here changes a live leg, rung, price, stake or model.

**Evidence tags.** [V] computed in this session from files on disk. [R] reported by an earlier brief and not re-run. [P] a proposal. [U] unverified.

**Holdout.** No result for a game on or after December 27 was opened. Today's ticket receipts were read for their pre-bet fields only (legs, quotes, stakes, multiples).

---

## Executive summary

**Drive, paint-touch and foul-drawing flags should not select, veto, rank or size any leg.** This is the fourth look at the topic (CLA-143, CLA-233, this brief's box panel, and one unseen slate) and the answer has not moved. The rules this topic can support are structural: how many legs sit on one player, which side of a game the floors come from, and which rung to take. Those rules are measured below and none of them is specific to drivers.

1. **Flags on an unseen slate: the sign reversed.** On December 26, 125 placed `*PROT` role floors split 82.0% (50 legs on high-drive players) against 93.3% (75 legs on everyone else), with matching asks of 90.8c and 90.5c. The gap is −11.7 ± 7.3 points, player-clustered [V]. The earlier data leaned the other way. A flag that flips sign on its first unseen slate is not a selector.
2. **Why drivers looked better before: minutes.** In a model-free panel of 3,279 floor rungs, high-drive players hit 92.0% against 90.1% for the rest. Among players projected for 30+ minutes the gap is 92.6% against 92.1% [V]. On real Kalshi floors at 90%+ the gap to the mid is +0.3 ± 1.7 points [V]. The market already prices who plays a lot.
3. **No tier table beats a flat 90%.** Seven expanding walk-forward tables (drive, paint, foul-drawing, own hit rate, clean last ten, two interactions) were scored on 2,925 legs over 26 test slates. None lowers Brier against the plain base rate; the best is +0.00002 ± 0.00018 [V].
4. **A player's own history overstates his floor by 4.4 points.** Rungs cleared in 95.5% of earlier games were cleared 91.1% of the time in the next game [V]. "He has hit this in 19 of 20" is not a leg probability.
5. **A tighter rung costs 15 points. Switching players costs none.** On the same 1,084 player-games the safest rung hit 94.8% and the next rung up hit 79.4% [V]. This is the standing rule, now with a number.
6. **Two legs on one player miss together twice as often as chance.** 30 joint misses against 14.3 expected in 1,950 same-player pairs (ρ ≈ 0.10) [V]. Teammates and opponents show no such link (7 against 12.7, and 11 against 12.5). Count a same-player stack as one exposure, and do not cap teammates on drive grounds.
7. **Floors follow the game result.** They hit 92.7% when the player's team wins and 89.5% when it loses (+3.1 ± 1.0, game-clustered), and 82.4% in losses by 20 or more [V]. The pre-game spread does not predict this (favourites against underdogs: +0.3 ± 1.0). So floors belong on the side the ticket's own side leg backs.
8. **Tail-total boosters are independent of points floors**, as the standing order requires: +0.5 ± 2.1 points when the game lands 20+ over the close [V].
9. **Today's 28 tickets, pre-bet view.** Drive flags sit on 45% of YES player legs and would have changed nothing. The structural audit is what stands out: 4.5 to 11.4 expected misses per ticket at the quoted mids, one player's floor in 20 of the 24 floor tickets ($57.68 of $67.51), and three 1000x tickets filled at 492x [V].

**Decision.** Ship rule set `cla328.nba06.legrules.v1` as a log-only audit. Retire drive and paint flags as selection inputs unless real tracking data arrives. Keep two watch flags (S1 and a new H1) on a futility clock.

---

## 1. What to do

### 1.1 Rules the data supports [P]

| # | Rule | Evidence |
|---|---|---|
| C1 | **Safest rung only.** If a player's safest rung is at its exposure cap, take a different player. Never step up a rung. | 94.8% → 79.4% on 1,084 player-games (§4.6) |
| C2 | **One exposure per player.** A second leg on the same player is allowed only in a different stat, counts as one unit in every exposure and expected-miss tally, and is priced with ρ = 0.10. No third leg. | 30 joint misses vs 14.3 expected (§4.4) |
| C3 | **Floors from the backed side.** If a ticket holds a YES moneyline or YES spread on team A, its floors in that game come from team A. | 92.7% vs 89.5%; 82.4% in 20+ losses (§4.5) |
| C4 | **No own-history probabilities.** A leg's probability is the anchor already in use (the mid on quotes under 5c wide). A player's past hit rate at the rung is context only. | 95.5% → 91.1%; Brier +0.0015 ± 0.0007 (§4.2) |
| C5 | **Boosters stay game-level and high-side.** NO Over tail totals are independent of player floors and need no pairing rule. | +0.5 ± 2.1 (§4.5) |
| C6 | **No teammate cap from this topic.** Two floors on teammates, including two drivers, need no extra limit beyond existing same-game caps. | 7 vs 12.7; 2 vs 2.9 for driver pairs (§4.4) |

### 1.2 What the data does not support

- Preferring, avoiding or re-pricing any leg because the player is a high or low driver, paint-toucher or foul-drawer (§4.1, §4.3, §4.7).
- A projected-minutes threshold as a selector. The box panel favours 30+ minute players; real legs priced it the other way (−1.6 ± 1.4 against +2.7 ± 1.2) (§4.3).
- A spread-based veto. Underdogs of 10+ ran −2.4 ± 2.4 points (§4.5).
- Any right-tail or NO-ceiling use (§4.8).

### 1.3 Findings that bear on current practice

- **Leg count dominates leg choice.** Today's tickets carry 38 to 129 legs. A flag worth 2 points on one leg cannot matter against 4.5 to 11.4 expected misses (§6.1).
- **Copies concentrate the stake.** 51 of 116 floor players sit in at least half of today's 24 floor tickets (§6.1). CLA-269 found one copy per leg per wave beat four [R].
- **Three 1000x tickets filled at 491.9x**, the same multiple as their 500x siblings, while carrying up to 124 legs (§6.1). CLA-302 reported a multiplier cap binding on December 27 [R].

---

## 2. Scope, data and method

**Scope.** NBA only. The statistic exists for basketball alone; NCAAB rim share was tested as a team feature in CLA-143 and was null [R], and NCAAB legs are excluded from live tickets. NFL, NHL, NCAAF and MLB legs pass through the rules untouched. No soccer, tennis or UFC.

**The statistic.** True NBA tracking drives and paint touches are not on disk. Every feature is the play-by-play twin from CLA-143 and CLA-233: driving shots, lane shots plus lane shooting fouls, and shooting-foul trips, per 36 minutes, shrunk toward the league rate [R]. It sees only drives that end in a shot.

| Source | Content | Size [V] |
|---|---|---|
| `CLA-233_scripts/stage_a_pg.jsonl`, `stage_b_asof.jsonl` | Box lines and strictly-prior drive, paint and foul-draw features per player-game | 7,578 player-games, 344 games, Oct 20 – Dec 25 |
| `CLA-078_scripts/nba_2027_ou.jsonl` | ESPN closing spread and total per game | 344 games |
| `CLA-233_scripts/legs233.jsonl` | Real Kalshi NBA legs with last pre-tip bid and ask | 13,215 legs, 17 dates, Dec 3–25 |
| `CLA-233_scripts/prot233.jsonl` | Placed `*PROT` YES legs | 371 graded, 4 dates |
| `CLA-236_scripts/fwd26_legs.jsonl` | Graded December 26 legs from placed tickets | 328 unique legs, 265 matched to a player |
| `CLA-233_scripts/shadow_nba06_2026-12-27.jsonl` | Today's drive and paint shadow rows | 424 players |
| `data/real_bets/2026-12-27_D27_*.json` | Today's receipts, pre-bet fields | 28 tickets, $80.88 |

**Tools.** `python3` is refused in this runner. Every number comes from single-line inline `jq`. Programs and outputs are in `CLA-328_scripts/`.

**The floor panel (new here).** For each player-game with 10+ earlier games played, and for points, rebounds and assists, the *safest rung* is the highest Kalshi ladder rung (points in fives, rebounds and assists in twos) that the player cleared in at least 90% of his earlier games. Only earlier slates are used. Rows need a projected-minutes proxy of 20+ (half the season mean, half the last five). That gives 3,279 floor legs on 32 slates, 1,295 of them points. The panel is model-free and price-free: it shows which floors hit, not which are mispriced. Price questions go to the real-leg tables.

**Walk-forward.** Tier tables are expanding: each test slate is scored with cell rates from earlier slates only, shrunk by 20 pseudo-legs, starting once 300 legs exist. Terciles use the CLA-143 cuts frozen on rows before December 3 (drive 1.94 / 3.08, paint 5.99 / 8.34, foul-draw 1.17 / 1.75) [R].

**Errors.** ± is one standard error, clustered by slate for panel hit rates, by game for game-result contrasts, by date for real legs and by player for December 26.

**Looks.** About 270 cells were computed in this session without correction (§4.9). Read every z below with that in mind.

---

## 3. Definitions

| Term | Definition |
|---|---|
| `DRIVER_HI` / `DRIVER_LO` | `drive36` ≥ 3.08 / < 1.94 driving shots per 36, as-of |
| `PAINT_HI` | `paint36` ≥ 8.34 paint touches (twin) per 36 |
| `FOULDRAW_HI` | `sfd36` ≥ 1.75 shooting-foul trips per 36 |
| Usable flag | shadow status `OK` or `OK_STALE`; otherwise flags are suppressed |
| Safest rung | lowest-risk rung offered for the player and stat; in the panel, the as-of 90% rung |
| Tighter rung | the next ladder rung above the safest |
| Same-player stack | two or more legs on one player in one ticket |
| Nested pair | two rungs of the same stat on one player |
| Backed side | the team named in a YES moneyline or YES spread leg of the ticket |
| Opposed floor | a YES floor on a player of the other team in that game |
| Expected misses | Σ (1 − mid) over a ticket's legs |
| Exposure unit | one player in one ticket, however many legs he carries |

---

## 4. Evidence

### 4.1 Floors by drive, paint and foul-draw tercile [V]

Panel floors, all three stats. As-of rate is the share of earlier games that cleared the rung.

| Feature | Low tercile | Middle | High tercile |
|---|---|---|---|
| Drive | 727 legs, 90.1% ± 1.1 | 854, 90.2% ± 0.9 | 1,698, **92.0% ± 0.7** |
| Paint touch | 617, 88.7% ± 1.5 | 1,098, 91.5% ± 0.7 | 1,564, 91.8% ± 0.7 |
| Foul-draw | 685, 90.1% ± 1.4 | 956, 89.6% ± 0.9 | 1,638, **92.4% ± 0.7** |

All 3,279 legs: 91.1% ± 0.5 against a 95.5% as-of rate. By stat: points 92.0% ± 0.7 (1,295), rebounds 90.1% ± 0.9 (1,314), assists 91.5% ± 1.3 (670).

High-drive by stat: points 92.5 / 91.6 / 91.9 (flat); rebounds 89.6 / 89.0 / 91.3; assists 81.6 (49 legs) / 89.7 / 93.1. Both halves of the season agree in sign for the high tercile (drive: 91.8% before December 3, 92.2% after; others 88.0% and 91.5%).

**The gap is minutes, not drives.**

| Projected minutes | High-drive | Others | High foul-draw | Others |
|---|---|---|---|---|
| 30+ | 1,292 legs, 92.6% ± 0.8 | 746, 92.1% ± 1.1 | 1,244, 92.9% ± 0.9 | 794, 91.6% ± 0.9 |
| 20–30 | 406, 90.4% ± 1.6 | 835, 88.4% ± 1.1 | 394, 90.9% ± 1.6 | 847, 88.2% ± 1.0 |

Three quarters of high-drive floor legs belong to 30+ minute players; under half of the others do. Within a minutes band the drive gap is 0.5 to 2.0 points with errors of 1.4 to 1.9.

### 4.2 Walk-forward tier tables [V]

2,925 test legs, 26 test slates, hit rate 91.4%.

| Predictor | Brier | Difference vs base ± SE | Mean prediction |
|---|---:|---|---:|
| Base: expanding rate per stat | 0.07897 | — | 90.2% |
| + drive tercile | 0.07923 | +0.00026 ± 0.00024 | 90.3% |
| + paint tercile | 0.07925 | +0.00028 ± 0.00037 | 90.3% |
| + foul-draw tercile | 0.07917 | +0.00020 ± 0.00022 | 90.3% |
| + own as-of rate ≥ 95% | 0.07907 | +0.00010 ± 0.00014 | 90.3% |
| + clean last ten games | 0.07899 | +0.00002 ± 0.00018 | 90.5% |
| + (as-of rate ≥ 95%) × drive | 0.07943 | +0.00046 ± 0.00022 | 90.4% |
| Flat 90% | 0.07892 | −0.00005 ± 0.00015 | 90.0% |
| **Raw own as-of rate** | 0.08046 | **+0.00149 ± 0.00067** | **95.6%** |

Nothing beats the base, and the base does not beat a constant. The raw own-history rate is the one predictor that is clearly worse (z = 2.2): it promises 95.6% and delivers 91.4%. This is rule C4.

### 4.3 Is any of it unpriced? Real Kalshi floors against the mid [V]

YES legs on points, rebounds and assists, quote under 5c wide, five or more earlier games. Gap is hit rate minus mean mid.

| Set | Legs | Hit | Mid | Gap ± SE | Brier (mid) |
|---|---:|---:|---:|---|---:|
| Mid 90%+ | 658 | 92.6% | 92.7% | −0.1 ± 0.8 | 0.0688 |
| Mid 85–90% | 722 | 89.2% | 87.5% | +1.7 ± 1.4 | 0.0969 |

| Contrast (difference in gap) | Legs | Result |
|---|---|---|
| High-drive minus others, 90%+ | 366 vs 292 | +0.3 ± 1.7 |
| High-drive minus others, 85%+ | 730 vs 650 | +1.5 ± 1.6 |
| 30+ minutes minus under 30, 85%+ | 855 vs 525 | −1.3 ± 2.2 |
| 30+ minutes, 90%+ (gap itself) | 416 | −1.6 ± 1.4 |
| 20–30 minutes, 90%+ (gap itself) | 215 | +2.7 ± 1.2 |

The mid is calibrated at 90%+ and no flag moves it. The minutes advantage in the box panel is fully priced and, if anything, slightly over-priced. Quote width does not differ either: 1.6c for high-drive legs and 1.7c for the rest, so drivers offer no multiplier-efficiency edge.

**The one loud cell, and why it is not a rule.** In the panel, high-drive floors on teams favoured by 5+ hit 94.4% (514 legs) against 87.5% for other floors on those teams (481), about 4 standard errors. It holds in both halves (94.1 vs 83.7, then 94.6 vs 90.6) and in all three stats. Out of sample in the walk-forward it still shows (94.2% vs 88.8%), yet the Brier gain is −0.00009 ± 0.00025. Part of it is bench players: non-driver bench floors on favourites hit 79.5% (88 legs). On real legs it is priced: +1.7 ± 3.2 (74 legs) against +0.8 ± 3.5 (75) at 90%+. It is one of roughly 270 cells. Logged, not used.

### 4.4 Independence: who misses together [V]

Panel floors. q is the single-leg miss rate; "expected" is pairs × q².

| Pair type | Pairs | q | Both miss | Expected | Ratio | φ |
|---|---:|---:|---:|---:|---:|---:|
| **Same player, different stat** | 1,950 | 8.6% | **30** | 14.3 | **2.10** | +0.103 |
| — high-drive players | 1,254 | 7.9% | 16 | 7.8 | 2.05 | +0.090 |
| — low-drive players | 262 | 10.1% | 7 | 2.7 | 2.61 | +0.181 |
| — points + rebounds | 919 | 8.7% | 15 | 6.9 | 2.18 | +0.112 |
| — points + assists | 565 | 8.3% | 9 | 3.9 | 2.30 | +0.118 |
| — rebounds + assists | 466 | 8.7% | 6 | 3.5 | 1.70 | +0.067 |
| Teammates, points floors | 1,766 | 8.5% | 7 | 12.7 | 0.55 | −0.041 |
| — both high-drive | 413 | 8.4% | 2 | 2.9 | 0.69 | −0.028 |
| Teammates, any stats | 11,578 | 9.3% | 87 | 99.5 | 0.87 | −0.013 |
| Opponents, points floors | 2,086 | 7.7% | 11 | 12.5 | 0.88 | −0.010 |
| — both high-drive | 582 | 8.5% | 5 | 4.2 | 1.19 | +0.017 |

What this means for a ticket:

- **Same player.** If one leg misses, the other misses 17.9% of the time instead of 8.6%. Both legs hit 84.3% of the time against 83.5% under independence. The pair is one event with two prices. Treating it as two independent anchors overstates how many separate things must go right, and it doubles one player's weight in the ticket. Rule C2.
- **Teammates.** Slightly negative: when one misses, a teammate picks up the production. A pair hits 83.4% against 83.7% under independence, a 0.3-point cost that needs no rule. Two drivers on one team are no worse (2 joint misses against 2.9). Rule C6.
- **Opponents.** Independent.
- Driver status changes none of these.

Triples were not measured; the cap of two in C2 holds until they are.

### 4.5 Game script: floors and the result [V]

| Contrast (game-clustered) | Legs | Hit | Difference ± SE |
|---|---|---|---|
| Team won vs team lost | 1,664 vs 1,615 | 92.7% vs 89.5% | **+3.1 ± 1.0** |
| — high-drive players | 857 vs 841 | 93.9% vs 90.1% | +3.8 ± 1.4 |
| — others | 807 vs 774 | 91.3% vs 88.9% | +2.4 ± 1.7 |
| Lost by 20+ vs the rest | 239 vs 3,040 | 82.4% vs 91.8% | **−9.4 ± 2.5** |
| Won by 20+ vs the rest | 250 vs 3,029 | 90.4% vs 91.2% | −0.8 ± 1.8 |
| Pre-game favourite vs underdog | 1,738 vs 1,541 | 91.3% vs 91.0% | +0.3 ± 1.0 |
| Pre-game underdog of 10+ vs the rest | 234 vs 3,045 | 88.9% vs 91.3% | −2.4 ± 2.4 |
| Points floors, total 20+ over close | 172 vs 1,123 | 92.4% vs 91.9% | +0.5 ± 2.1 |
| Points floors, total 20+ under close | 111 vs 1,184 | 89.2% vs 92.2% | −3.0 ± 3.1 |
| — high-drive players | 60 vs 635 | 85.0% vs 92.6% | −7.6 ± 5.0 |

- The result matters and the spread does not predict it. So this is a dependence rule, not a selection rule: a floor is tied to its own team's win. A ticket holding "team A wins" should take that game's floors from team A (92.7% given the win) and not from the opponent (89.5% given the loss). Over five floors that is 68% against 57%. Rule C3.
- Big wins do not cost floors. The blowout risk is one-sided: it is the losing team's floors that fail.
- **Boosters.** A NO Over tail-total leg fails only in a very high-scoring game, and floors are unmoved there. That is the independence the standing order asks of boosters. Rule C5. A low-side YES Over booster would fail together with driver points floors (−7.6 ± 5.0 on 60 legs); too thin for a rule, noted for the log.
- **Miss mode.** 81 of 291 missed floors (28%) came with minutes under 75% of projection, and the share is the same in each drive tercile (29%, 26%, 28%). Most misses are ordinary bad nights at normal minutes.

### 4.6 Safest rung against a tighter rung [V]

1,084 player-stat-games where a tighter rung exists that the player had cleared in 80%+ of earlier games.

| Rung | As-of rate | Hit ± SE |
|---|---:|---|
| Safest | 96.4% | **94.8% ± 0.9** |
| Next rung up | 83.6% | **79.4% ± 1.4** |

By drive tercile the tighter rung hits 76.6%, 77.5% and 81.3%. Stepping up costs 15 points on every kind of player. An average safest rung on a different player hits 91.1%. Rule C1.

### 4.7 The flags on placed Protected legs, and on December 26 [V]

Placed `*PROT` YES legs, December 21–25 (4 dates, descriptive):

| Stat | High-drive: legs, hit, ask | Others: legs, hit, ask |
|---|---|---|
| Assists | 54, 88.9%, 90.4c | 31, 77.4%, 87.4c |
| Points | 46, 78.3%, 88.2c | 52, 71.2%, 84.9c |
| Rebounds | 64, 87.5%, 90.3c | 124, 89.5%, 89.7c |

**December 26: one unseen slate.** Features use every game on disk (newest slate December 25), so they are strictly earlier. Outcomes come from graded placed-ticket legs. No drive brief had scored this slate.

| Set | High-drive: legs, hit, ask | Others: legs, hit, ask | Difference in gap ± SE |
|---|---|---|---|
| Role floors (points, rebounds, assists, PRA) | 50, **82.0%**, 90.8c | 75, **93.3%**, 90.5c | **−11.7 ± 7.3** |
| Same, ask 90c+ | 32, 84.4% | 43, 97.7% | −12.8 ± 7.8 |
| Assists only | 13, 76.9%, 92.3c | 11, 90.9%, 90.4c | −15.9 ± 15.5 |
| High paint-touch vs rest (no threes) | 43, 97.7% | 83, 84.3% | +12.2 ± 5.6 |

All 144 matched `*PROT` YES legs: 87.5% against a 90.8c ask; at 90c+, 88 legs, 92.0% against 94.8c.

Every leaning from earlier data reversed. Drivers were the weak group. High paint-touch floors, the one cell CLA-233 saw under its mid in both of its sets [R], were the strong group. Twenty players carry the 50 driver legs, so this is one night's noise as much as anything. That is the point: these flags do not survive a new slate.

### 4.8 Watch flags and the right tail [V]

**H1 (new): an assist floor on a non-driver hits under its mid.** It was the weakest cell in the panel (87.8% on 205 legs against 93.1% for drivers) and on real 90%+ legs (88.4% against a 93.2% mid, −4.8 ± 2.9, 69 legs).

| Window | Non-driver assist floors, 90%+ | Driver assist floors, 90%+ |
|---|---|---|
| Dec 3–13 | 39 legs, **−8.8 ± 3.2** | 68, +1.9 ± 2.3 |
| Dec 16–21 | 17, +1.1 ± 5.9 | 63, −1.1 ± 4.8 |
| Dec 22–25 | 13, −0.6 ± 6.3 | 41, +1.4 ± 5.1 |
| Dec 26 (placed, vs ask) | 11, +0.5 | 13, −15.4 |

The contrast is −5.5 ± 4.3 at 90%+ and −2.9 ± 2.8 at 85%+. It is an early-December effect that faded and then reversed, the same shape S1 showed in CLA-233 [R]. Watch only.

**S1 (from CLA-143): a NO ceiling on a high foul-drawer hits under its mid.** December 26: flagged NO legs at 85c+ went 15 of 15; unflagged went 20 of 25. No support. Standing orders exclude player NO ceilings in any case.

**Right tail.** Rungs a player had cleared in at most 10% of earlier games (mean 4.5%) were cleared 9.4% of the time for points (2,129 legs), 8.9% for rebounds and 7.7% for assists. By foul-draw tercile, points breakouts are flat: 9.4%, 9.7%, 9.2%. By drive tercile: 8.5%, 10.2%, 9.6%. Assist breakouts lean higher for high paint-touch and foul-draw players (9.2% and 9.5% against 6.4% and 6.7%, errors near 1.0). The only trade that leaning points to is a NO ceiling, which is excluded. One general fact is useful for audits: a ceiling a player "almost never" reached is reached about twice as often as his history says.

### 4.9 Ledger of looks

| Block | Cells |
|---|---:|
| Floor rate by stat, feature and tercile (§4.1) | 40 |
| Walk-forward predictors (§4.2, §4.3) | 11 |
| Pair dependence (§4.4) | 22 |
| Spread, total, margin, miss mode, contrasts (§4.5) | 56 |
| Favourite × driver checks, minutes splits (§4.1, §4.3) | 30 |
| Real-leg cells and contrasts (§4.3, §4.8) | 51 |
| Rung comparison (§4.6) | 5 |
| Placed Protected and December 26 (§4.7) | 28 |
| Right tail (§4.8) | 30 |
| **Total** | **about 270** |

At 270 looks about 13 cells would pass |z| ≥ 2 by chance and fewer than one would pass |z| ≥ 3. Results above 3: the rung step (§4.6), same-player stacks (about 4), losses by 20+ (3.8), won against lost (3.1), and the favourite × driver cell (about 4, which fails on price). **Promotions: 0.** All 270 belong in the multiple-testing ledger under CLA-328.

---

## 5. The rules — `cla328.nba06.legrules.v1` (shadow only)

Every row carries `promoted=false` and `action="NONE"`. Standing orders are restated where a rule touches them; no rule relaxes one.

### 5.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Leg level**

| Code | Rule | Output |
|---|---|---|
| L0 | Protected Picks on for the ticket. Standing. | — |
| L1 | A YES player prop must be a `*PROT` market. Standing. | `L1_PROT_REQUIRED` |
| L2 | A player NO leg is outside standing construction. It appears only on Blaine's direct request (receipt `leg_type` begins `owner_requested`). Tag it; add `S1_WATCH` if the player is `FOULDRAW_HI`. Never tighten a ceiling rung; at a cap, switch player. | `L2_PLAYER_NO_CEILING`, `S1_WATCH` |
| L3 | Flags are used only when the shadow status is `OK` or `OK_STALE`. Otherwise they are suppressed. | `L3_FLAGS_SUPPRESSED`, `L3_UNRESOLVED` |
| L4 | H1 watch: assists YES floor, usable flags, not `DRIVER_HI`. Log only. | `L4_H1_WATCH_AST_NONDRIVER` |
| L5 | Listed out in the forecast file: send to the existing injury check. | `L5_LISTED_OUT` |
| L6 | Quote 5c or wider: the mid is not a usable anchor for this leg (CLA-125 [R]). | `L6_WIDE_QUOTE` |
| L7 | **Inclusion threshold.** Unchanged: Blaine's probability floor (85% or 90%) is tested against the anchor probability. Drive, paint and foul-draw flags add 0.0 points. A player's own hit rate at the rung adds 0.0 points (C4). | — |
| L8 | **Rung.** Take the lowest rung that meets the ask floor for the ticket. Never take a second rung of the same stat on one player (nested pair). | `L8_NESTED_PAIR` |

**Ticket level**

| Code | Rule | Threshold |
|---|---|---|
| T1 | Same-player stack (C2) | At most 2 legs per player, different stats. Joint probability p₁p₂ + 0.10·√(p₁q₁p₂q₂). One exposure unit. |
| T2 | Opposed floor (C3) | 0 YES floors on the opponent of a team the ticket backs with a YES moneyline or YES spread in that game. |
| T3 | Teammates (C6) | No drive-based limit. Existing same-game caps apply unchanged. |
| T4 | Boosters (C5) | Game-level, extreme, high side (NO Over). No booster on a player. No low-side YES Over booster in a game where the ticket holds a points floor on a `DRIVER_HI` player (log only; 60 legs). |
| T5 | Expected-miss audit | Report Σ(1 − mid) and the product of mids beside the filled multiple. Stacks count once. |

**Wave level (the four or five rungs placed together)**

| Code | Rule | Threshold |
|---|---|---|
| W1 | Player exposure | Report, per player, the tickets and dollars that carry him. Flag any player in more than half the wave's tickets. The cap value itself is CLA-269's and CLA-305's to set [R]; this brief adds only that drive flags never raise it. |
| W2 | Replacement order at a cap | Next player by anchor probability. Drive flags do not reorder. Never the same player's tighter rung (C1). |
| W3 | Vary players across tickets | Standing. Report the share of players present in every ticket of the wave. |

**Multiplier efficiency.** No leg class is re-priced, so no multiplier changes by flag. Quote width is the same for drivers and others (§4.3). The efficiency loss visible today is in leg count and the multiple cap (§6.1), not in which players were chosen.

### 5.2 Dabble 16-leg slips

| Code | Rule |
|---|---|
| D0 | Exactly 16 legs. Blaine places the slip. Standing. |
| D1 | No leg is added, dropped or ranked by a drive, paint or foul-draw flag. 181 graded role-stat legs showed no ordering in CLA-233 [R], and nothing here changes that. |
| D2 | One leg per player. A second leg on a player shares his night (ρ ≈ 0.10 at floor rungs; unmeasured at Dabble's main lines [U]) and counts as one exposure in the slip's miss tally. |
| D3 | A "more" leg on a role stat is tied to its team's result (§4.5). Do not hold it beside a leg that needs that team to lose heavily. |
| D4 | No own-history probability. The slip's leg probabilities come from the model and the book line, never from "hit in N of the last M". |
| D5 | Log the three flags beside each NBA leg for the post-mortem. |

### 5.3 Pre-bet audit and post-mortem

**Pre-bet, per ticket:** leg count; exposure units; stack players and nested pairs; opposed floors; expected misses; product of mids; filled multiple × product of mids; wide-quote legs; H1 and S1 tags. **Per wave:** players per ticket count, dollars per player, share of players in every ticket.

**Post-mortem, per settled leg:** join the shadow row and record hit or miss by flag, by backed or opposed side, by stack membership and by team result. This is the forward sample for H1, S1, C2 and C3. A miss on a stacked player counts once.

---

## 6. Worked examples (pre-bet information only)

### 6.1 Today's 28 tickets through the tagger [V]

The stage ran on all 28 receipts. They hold 296 unique NBA player legs; 122 players resolved to a shadow row (8 `OK`, 113 `OK_STALE`, 1 `THIN_SAMPLE`) and at most one leg per ticket did not resolve. `DRIVER_HI` sits on 152 of the 296 legs and on 44.8% of YES player ticket-legs.

| Rung | Tickets | Legs | Expected misses | Filled multiple × product of mids |
|---|---:|---|---|---|
| 50x | 4 | 38–49 | 4.49–4.79 | $0.39–$0.48 |
| 100x | 6 | 45–77 | 5.10–6.07 | $0.23–$0.55 |
| 250x | 6 | 56–97 | 6.06–7.81 | $0.09–$0.49 |
| 500x | 6 | 68–116 | 6.90–10.34 | $0.01–$0.39 |
| 1000x | 6 | 73–129 | 8.65–11.38 | $0.003–$0.21 |

The last column is the gross return per $1 staked if legs were independent and worth their mids. Stake-weighted over $80.88 it is $0.22. Legs are not independent and Protected mids are soft, so this is an audit number, not a forecast. Its message is the leg count.

- **Multiple cap.** `D27_PROT_A_1000X`, `D27_PROT_B_1000X` and `D27_PROT_C90_1000X` filled at 491.9x, the same as `D27_PROT_A_500X`, with 73, 88 and 124 legs. At the product of asks those tickets imply 21,000x to 38,000x.
- **Player exposure across the 24 floor tickets ($67.51).** 116 players. Deni Avdija and Daniss Jenkins are each in 20 tickets ($57.68, 85% of the stake). Jalen Brunson, Jaren Jackson Jr., Yaxel Lendeborg and Desmond Bane are each in 19 (82%). 51 players are in 12 or more tickets. In `D27_NBA_YES90`, 61 of 68 players are in all four tickets.
- **Stacks (T1).** Ten tickets hold stacks, 2 to 18 stacked players each. Seven of the ten are 500x or 1000x tickets; the `D27_PM_PROT` wave has them at every rung. One triple, in `D27_NBA_NO90_1000X`. Nested pairs: 0.
- **Opposed floors (T2).** 4 in total (§6.4).
- **L1:** 0 YES player legs off a Protected market. **L5:** 0 listed out. **L6:** 36 unique NBA player legs quoted 5c or wider. The stage as run reported 28: it missed eight quotes exactly 5c wide (§7, defect D4).
- **Checks on the join.** One unique leg did not resolve (a Clippers rebound floor). Receipt and shadow names differ on four players by accents only. No bid or ask is null on any of the 2,085 ticket-legs.
- **Flags changed nothing**, by construction.

### 6.2 One leg

`KXNBAPTSPROT` Jalen Brunson 15+ points, 0.93 ask / 0.90 bid, in `D27_NBA_YES90_1000X`. Flags: `DRIVER_HI`, `PAINT_HI`, `FOULDRAW_HI`, status `OK_STALE`. L7: anchor 0.915, flag credit 0.0. Verdict: eligible, unchanged.

### 6.3 A same-player stack

The same ticket also holds Brunson 2+ assists at 0.99 / 0.96 (mid 0.975). Independent product: 0.915 × 0.975 = 0.892. With ρ = 0.10: 0.892 + 0.10 × √(0.915 × 0.085 × 0.975 × 0.025) = 0.892 + 0.004 = **0.896**. T1 passes (two legs, different stats) and Brunson counts as one exposure unit in this ticket. The ticket also stacks Giannis Antetokounmpo (6+ rebounds, 2+ assists) and James Harden (10+ points, 1+ three). The pair adds 2.5 points of expected miss for almost no multiple (the assist leg costs 0.99).

### 6.4 An opposed floor

`D27_PROT_B_1000X` holds "Houston wins" YES at 0.92. In that game it also holds two Houston floors (Sengun 4+ assists, Durant 2+ assists) and two Oklahoma City floors (Stirtz 1+ three at 0.91, Topic 5+ points at 0.87). T2 tags the two Oklahoma City legs. Given a Houston win, panel floors on the winning side hit 92.7% and on the losing side 89.5%. Replacement under W2: the next Houston player, or a player from another game, by anchor probability.

### 6.5 A rung at its cap

Suppose a player's 6+ rebounds leg has reached the wave's copy cap and his 8+ leg is quoted at 0.88. C1: do not take 8+. In the panel the step from safest to next rung is 94.8% to 79.4%. W2: take the next player's safest rung by anchor probability (panel average 91.1%). His drive tercile does not enter the choice. (The 8:05 AM pool offered no player three rungs of one stat, so this example is constructed from panel rates.)

### 6.6 An H1 watch tag

`KXNBAASTPROT` Josh Hart 2+ assists, 0.94 / 0.91, `drive36` 1.08, projected 32.9 minutes. L4 tags it. 11 of today's 43 unique assist YES legs carry the tag. Action: none.

### 6.7 The NO wave

`D27_NBA_NO90` holds 84 unique player NO legs, all on Protected markets, mean ask 91.6c: steals 3+ (29), threes 5+ (16), double-doubles (9), blocks 3+ (8), points 30+ and 35+ (9), and far assist and rebound ceilings. Each receipt leg reads `leg_type: owner_requested_high_ceiling_no`, so the wave was placed at Blaine's request. `S1_WATCH` lands on 36 of the 84. Action: none; the tags feed the S1 forward sample.

### 6.8 A Dabble slip

A 16-leg slip with eleven NBA legs. D1: flags logged, no leg moved. D2: if it holds "more" on a player's points and on his assists, drop one and take the next leg on a different player. D3: if it holds "more" on a guard's points and a leg that needs his team to lose by a wide margin, replace one. The slip stays at 16.

---

## 7. Prototype

**What ran.** `stage_tagger.jq` ran inline on the 28 receipts and wrote `shadow_d27_tickets_all.jsonl` (leg rows and ticket rows). No Python was run.

**Fixtures: 22 of 29 checks pass** [V]. A helper agent built synthetic shadow rows and receipts, ran the saved stage on them, and wrote `fixtures/assertions.md`. The seven failures are real defects in the stage as saved. None is fixed yet. I checked each against today's receipts:

| # | Defect | Effect on today's numbers |
|---|---|---|
| D1 | Team codes are cut at three characters; a two-letter code would mark a same-team floor as opposed | None: all 23 codes in today's side legs have three letters |
| D2 | A ticket with no quoted leg raises an error and drops every later ticket | None: no null ask or bid in 2,085 ticket-legs |
| D3 | `max_legs_one_player` is null when no player resolves | None |
| D4 | The 5c width test misses some quotes exactly 5c wide (float comparison) | **L6 count was 28; corrected to 36 in §6.1** |
| D5 | A moneyline NO leg is not read as backing the opponent | None: 0 moneyline NO legs, 0 spread YES legs today |
| D6 | The nested-pair count ignores side, so a NO ceiling plus a YES floor on one stat counts | None: the count is 0 on every ticket and can only over-count |
| D7 | A null bid sets the mid to the ask and understates expected misses | None: no null bid |
| D8 | An ambiguous player token resolves to the longest prefix without checking the name | None: names agree on every resolved leg apart from accents |
| D9 | `LISTED_OUT` is lost for players whose flags are suppressed | None: no ticket player is listed out under any status |
| D10 | Ticket-level expected misses and wide-quote counts cover all legs; leg rows cover NBA player legs only | Read §6.1's expected misses as whole-ticket figures |

**Two labels to correct as well.** The executed stage writes `L2_PLAYER_NO_CEILING:BLOCK_STANDING` and `L1_PROT_REQUIRED:BLOCK_STANDING`. An audit stage should not say "block", and for owner-requested legs it is wrong. The spec above uses the bare codes and adds `OWNER_REQUESTED` when `leg_type` begins `owner_requested`. Rule L8 (`L8_NESTED_PAIR`) and the wave row are specified here and not yet in the stage. All of this is ticket K2.

### 7.1 Pseudocode

```python
RHO_STACK = 0.10
USABLE = {"OK", "OK_STALE"}

def tag_leg(leg, shadow):            # shadow: Kalshi player prefix -> cla233 row
    row = resolve_longest_prefix(leg.ticker, shadow)   # remainder ^([0-9]+|[A-Z]{1,2})?$
    usable = row is not None and row.status in USABLE
    flags = set(row.flags) if usable else set()
    mid = (leg.ask + leg.bid) / 2 if leg.bid is not None else leg.ask
    rules = []
    if leg.is_player:
        if leg.side == "yes" and not leg.protected:        rules.append("L1_PROT_REQUIRED")
        if leg.side == "no":
            rules.append("L2_PLAYER_NO_CEILING")
            if str(leg.leg_type).startswith("owner_requested"): rules.append("OWNER_REQUESTED")
            if "FOULDRAW_HI" in flags:                      rules.append("S1_WATCH")
        if row is None:                                     rules.append("L3_UNRESOLVED")
        elif not usable:                                    rules.append("L3_FLAGS_SUPPRESSED")
        if leg.side == "yes" and leg.stat == "AST" and usable and "DRIVER_HI" not in flags:
                                                            rules.append("L4_H1_WATCH_AST_NONDRIVER")
        if "LISTED_OUT" in flags:                           rules.append("L5_LISTED_OUT")
    if leg.bid is not None and leg.ask - leg.bid >= 0.05:   rules.append("L6_WIDE_QUOTE")
    return Tagged(leg, row, flags, mid, rules, flag_credit_pp=0.0)

def tag_ticket(legs):
    by_player = group(l for l in legs if l.player_id)       # exposure units
    stacks  = [g for g in by_player if len(g) >= 2]
    nested  = [g for g in stacks if len({l.stat for l in g}) < len(g)]
    backed  = {(l.game_key, l.team) for l in legs
               if l.series in ("KXNBAGAME", "KXNBASPREAD") and l.side == "yes"}
    opposed = [l for l in legs if l.is_player and l.side == "yes"
               and any(g == l.game_key and t != l.team for g, t in backed)]
    return dict(units=len(by_player), stack_players=len(stacks),
                over_two=[g for g in stacks if len(g) > 2], nested=len(nested),
                opposed=len(opposed),
                exp_miss=sum(1 - l.mid for l in legs),
                prod_mid=prod(l.mid for l in legs),
                promoted=False, action="NONE")

def stack_joint(p1, p2):
    return p1 * p2 + RHO_STACK * ((p1 * (1 - p1) * p2 * (1 - p2)) ** 0.5)

def replacement(capped_leg, candidates):                    # W2
    pool = [c for c in candidates if c.player_id != capped_leg.player_id]
    return max(pool, key=lambda c: c.anchor_p)              # flags never enter
```

### 7.2 Shadow-output schema

**Leg row** (`row="leg"`)

| Field | Type | Note |
|---|---|---|
| `schema` | string | `cla328.nba06.legrules.v1` |
| `ticket`, `tk`, `side`, `ser`, `kind`, `gk` | string | ticket id, ticker, side, series, kind, game key |
| `pl`, `pid`, `tm`, `stat`, `k` | string / number | player, ESPN id, Kalshi team code, stat, rung |
| `ask`, `bid`, `mid`, `mp` | number or null | side quotes, mid, upstream model probability |
| `prot` | bool | Protected market |
| `status`, `usable` | string, bool | shadow status and whether flags may be read |
| `d36`, `p36`, `s36`, `pmin` | number or null | twin rates and projected minutes |
| `fl` | string[] | `DRIVER_HI`, `DRIVER_LO`, `PAINT_HI`, `FOULDRAW_HI`, `LISTED_OUT` |
| `rules` | string[] | codes from §5.1 |
| `promoted`, `action` | false, `"NONE"` | inert |

**Ticket row** (`row="ticket"`): `ticket`, `ts_pt`, `stake_usd`, `filled_mult`, `n_legs`, `n_nba_player`, `resolved`, `usable`, `driver_hi_legs`, `fouldraw_hi_legs`, `paint_hi_legs`, `players`, `stack_players`, `stack3_players`, `max_legs_one_player`, `nested_same_stat_players`, `opposed_side_floors`, `yes_nonprot_player`, `player_no_legs`, `h1_watch`, `listed_out`, `wide_quote_legs`, `exp_miss_mid`, `prod_mid`, `promoted`, `action`.

**Wave row** [P] (computed here as a summary, not yet written by the stage): `wave`, `tickets`, `wave_stake_usd`, `players`, `in_every_ticket`, `in_half_or_more`, `max_player_share`, `top_players[]` with `{name, tickets, stake_usd}`.

There is no field that can carry a probability shift, a rung change or a stake change.

---

## 8. Promotion criteria [P]

Standing bar: forward, out-of-sample, cluster-robust t ≥ 3.0, logged in the multiple-testing ledger, paper-tested on single contracts, then Blaine's yes. Only data logged from December 27 onward counts.

| Item | Promote when all hold | Retire when |
|---|---|---|
| **Drive, paint, foul-draw flags as selectors** | Not eligible. Reopen only if real tracking fields arrive and pass a new pre-registered test. | Now. |
| **C2 / T1 stack unit** | 40+ slates; 400+ placed same-player pairs; joint-miss ratio ≥ 1.5 with player-game-clustered t ≥ 3.0; holds on `*PROT` quotes and not only on panel rungs. | Ratio under 1.2 at 400 pairs. |
| **C3 / T2 backed side** | 60+ games with a YES side leg and floors on both teams; backed-minus-opposed floor hit rate ≥ +3.0 points, game-clustered t ≥ 3.0; same sign in both halves. | Difference under +1.0 at 60 games. |
| **C1 rung** | Already a standing order. Log safest and tighter rung outcomes for every capped player; no promotion needed. | — |
| **C4 own-history** | Audit rule only; no promotion needed. | — |
| **H1 assist floor on a non-driver** | 30+ new slates; 300+ flagged and 300+ unflagged 90%+ assist floors under 5c wide; flagged gap ≤ −3.0 points with date-clustered t ≤ −3.0; unflagged ≥ −0.5; same sign in both halves; walk-forward Brier below the mid with z ≤ −2. | At 15 slates and 150+ flagged legs, if the gap is at or above −1.0. December 26 already counts against it. |
| **S1** | Unchanged from CLA-233 §9 [R]. | CLA-233's interim look: 15 forward dates and 300+ flagged legs. December 26 adds 15 flagged legs, all hits. |

If H1 or S1 ever passed, its only permitted use is ordering otherwise-equal replacement players. It never tightens a rung, never removes Protected, and never changes a stake.

**Ledger entry for this brief:** about 270 looks, 0 promotions, 2 watch flags carried, 2 structural rules (C2, C3) registered for forward test.

---

## 9. Tickets

| ID | Work | Done when |
|---|---|---|
| K1 | Run `stage_tagger.jq` on every wave before placement, log-only. | Ticket and leg rows exist for each placed ticket. |
| K2 | Fix tagger defects D1–D10 (one-line fixes are listed in `fixtures/assertions.md`); rename the two `:BLOCK_STANDING` labels and add `OWNER_REQUESTED`; add the nested-pair code and a wave row. | 29 of 29 fixture checks pass with the new labels. |
| K3 | Port the stage to Python and run it against the fixtures in a session where Python runs. | Output equals `fixtures/expected_tagger_output.jsonl` apart from the K2 renames. |
| K4 | Backfill ESPN summaries for December 22, 23, 24 and 26. 113 of today's 122 ticket players are `OK_STALE`. | 90% of rows `OK` on five straight slates. |
| K5 | Post-mortem join (§5.3) for the December 27 tickets once results may be opened. | Rows by stack, side and flag in the ledger. |
| K6 | Enter the 270 looks in the multiple-testing ledger. | Entry present. |

---

## 10. Limits and what was not verified

- **Not the tracking statistic.** The twin misses drives that end in a pass or a turnover. Real tracking fields are not on disk and web access is withheld [R].
- **One partial season.** 32 panel slates, 17 real-leg dates, one unseen slate.
- **Panel rungs are proxies.** They are built from each player's own history, not from Kalshi quotes. They show hit rates and dependence, not prices. Every price claim rests on the real-leg tables.
- **The panel conditions on the player appearing** (minutes above zero). Protected rules settle some early exits at the pre-game fair price [R]; the panel counts a short night as a miss if the rung was not reached.
- **The real-leg tables reuse CLA-233's legs.** Only December 26 is new, and its features are one to four days stale because summaries for December 22–24 are missing.
- **December 26 asks** are the median ask across placed tickets, not a last pre-tip quote.
- **Spread is missing for 634 of 3,396 real YES legs**; they are excluded from the favourite cells only.
- **Stack dependence is measured on different-stat pairs at floor rungs.** Triples, nested pairs and Dabble main lines were not measured.
- **Expected misses use quoted mids**, including Protected quotes that are often wide. Treat §6.1 as an audit view.
- **Player exposure in §6.1 counts any YES leg on the player.** It does not weigh how safe each leg is.
- **No correction for about 270 looks.**
- **Python never ran.** The stage ran as inline jq. The pseudocode in §7.1 is a specification, not tested code.
- **The tagger has ten known defects** (§7). One changed a reported count, which is corrected. The others did not touch today's receipts but will on other slates until K2 is done.
- **The analysis programs were saved after they ran**, by a helper agent copying them from the session. Only the tagger was re-executed from its saved file. The other `.jq` files were not re-run against their outputs.
- **Dates.** Nothing dated December 27 or later was graded. Receipts were read for pre-bet fields only.

---

## 11. Files (`research/claude_architect/reports/CLA-328_scripts/`)

| File | Content |
|---|---|
| `panel328.jsonl` | 3,200 player-games with as-of rungs, features, spread, total, margin |
| `a1_floor_by_tercile.jsonl` | §4.1 |
| `a2_walkforward_brier.jsonl` | §4.2 |
| `a3_pair_independence.jsonl` | §4.4 |
| `a4_blowout_total_missmode.jsonl`, `a5_game_script_contrasts.json` | §4.5 |
| `a6_right_tail.jsonl` | §4.8 |
| `f1_fav5_driver_checks.jsonl`, `f2_real_legs_fav5_driver.jsonl` | §4.1, §4.3 |
| `f3_dec26_forward.jsonl`, `f3b_dec26_contrasts.json` | §4.7 |
| `f4_assist_cell_and_minutes_real_legs.jsonl` | §4.3, §4.8 |
| `shadow_d27_tickets_all.jsonl` | §6: leg and ticket rows for today's 28 receipts |
| `d27_ticket_prebet_audit.jsonl`, `.jq` | §6.1: expected misses and multiples |
| `d27_yes_player_exposure.jq` | §6.1: player exposure across the 24 floor tickets (run on `shadow_d27_tickets_all.jsonl` with `jq -s -c`) |
| `p0_build_panel.jq`, `a1`–`a6`, `f1`–`f4`, `rung_safest_vs_tighter.jq`, `stage_tagger.jq` | program bodies, one line each; paste inline (`jq -f` is refused in this runner) |
| `README.md` | inputs, run order and the wrapper command for each program |
| `fixtures/` | synthetic shadow rows and receipts, expected tagger output, `assertions.md` (22 of 29 pass; defects D1–D10 with fixes) |
