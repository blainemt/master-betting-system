# CLA-333 — Leg-selection rules from referee crew whistle rate (catalog items NBA-11 and NHL-08)

Written December 27, 2026, 4:10–4:35 PM PT. Research only: no bet, RFQ, production edit, database or network call. Results for games on or after December 27 were not opened.

## Executive summary

1. **Crew whistle rate should not select, veto or re-price any leg.** On 9,646 real Kalshi NBA legs with tight quotes (84 games, Dec 3–25), a crew term made walk-forward Brier worse on 90c+ points legs (0.06808 at the mid, 0.06828 with the term) and on all 90c+ YES floors (0.06999 against 0.07219). Four earlier briefs found the same.
2. **The mechanism is real but small.** One crew SD adds 1.5 free-throw attempts to a whole NBA game. A foul-drawing star gains 0.27 attempts and 0.26 points (±0.31). That moves a points floor by roughly 1 point of hit probability.
3. **Four leads appeared and none is confirmed.** The strongest statistically (rebound legs under low-whistle crews, +5.5 points, z 3.1 on 19 games) went the other way on the Dec 26 forward day (8 of 11 against a 92.6% ask). All four are logged as shadow tags with a pre-registered forward test.
4. **One cell is worth watching:** placed points YES legs in low-whistle games hit 23 of 39 against an 84% ask (z −2.5, 13 games). The wider panel shows the same sign at a fraction of the size (−3.3 points on 133 legs at 75–90c). It becomes tag `W1`, a warning, not a veto.
5. **The live NHL referee veto on NO Over 9.5 has no support.** Over 4,011 games the leg hit 92.8% under high-whistle crews, 92.6% under ordinary crews and 93.6% under low-whistle crews. The veto and its fail-closed path removed 23 of 87 December games. Demoting it is Blaine's decision.
6. **Crews add no same-game clustering.** Floor misses under extreme crews were no more bunched than independence predicts (dispersion 0.57 high, 0.84 low, 1.12 ordinary).
7. **Deliverables:** a rule set (§4), a tested rule-layer prototype (`crew_rules.py`, 18 tests pass), shadow rows for today's 19 pregame crews and 235 pool legs, and promotion criteria (§7).
8. **Also verified:** the Python ports from CLA-238 and CLA-246, never executed before, pass all 32 and 35 of their tests and ran end to end on today's slate.

Evidence tags: **[M]** measured in this brief, **[C]** carried from an earlier brief, **[P]** proposed by judgment, **[H]** hypothesis.

---

## 1. What to do

### 1.1 Rules the data supports

| # | Rule | Basis |
|---|---|---|
| 1 | Book every leg at the mid of a quote under 5c wide. Crew whistle never shifts it | §3.2, §3.3 [M]; CLA-148, 156, 238, 246 [C] |
| 2 | Never drop or add a player leg because of the crew. An unknown crew counts as an ordinary crew | §3.3, §3.4 [M] |
| 3 | No extra same-game haircut for an extreme crew. Existing same-game caps apply unchanged | §3.6 [M] |
| 4 | Record the crew, its z and its bucket on every pre-bet snapshot, and tag misses in the post-mortem | §4.3 |
| 5 | When a safer rung is capped, switch player. The crew bucket only orders candidates priced within half a cent of each other | Standing order; §4.1 |

### 1.2 Findings that change current practice

- **The NHL booster veto costs games and buys nothing.** `check_nhl_referees` (`research/live_snipe/tail_total_boosters.py:899-926`, thresholds at lines 40–42) blocks NO Over 9.5 when the crew's penalty z is 1.0 or higher, and fails closed when the index is missing (lines 912 and 920). History shows no hit-rate gap (§3.7). In December it blocked 13 games and failed closed on 10 more out of 87 [C].
- **The fail-closed path is a name-format fault.** `research/context/build_context_2026-12-08.py:129` indexes the referee table by exact string, so "T.J. Luxmore" and "Frederick L’Ecuyer" never match and all 10 of their December games lost the booster [C; line re-read today].
- **Pregame crews are usable.** Today's pregame snapshot covers all 12 NBA and 7 NHL games, each crew fetched before its tip (§5.1) [M].

### 1.3 What the data does not support

- A points-floor veto under low-whistle crews, or a preference under high-whistle crews (§3.4).
- A veto on foul-prone players under high-whistle crews: 10 of 10 hit here, 94.4% on 107 legs in CLA-148 [M, C].
- A crew offset on assists, rebounds or threes (§3.3, §3.5).
- Any crew rule for NCAAB, NFL, NCAAF or MLB. NCAAB and NCAAF have no pregame officials on disk; NFL referee identity shows no persistence (r −0.02); MLB umpire terms were rejected four times [C].
- Any crew rule for Dabble (§3.9).

### 1.4 Decisions for Blaine

1. **Keep crew whistle out of leg selection.** Recommended. Nothing to change in live code.
2. **NHL referee veto:** demote from block to warning, and fix the name lookup so missing indices stop failing closed. Recommended, but it is a production change and needs your yes. Until then the placer's behaviour stands and the shadow row says `FOLLOW_PRODUCTION_VETO`.
3. **Optional tie-break (off by default):** among candidates priced within half a cent, take the one without a whistle headwind. It costs no hit probability and steers away from the `W1` cell. I would turn it on: if `W1` is noise it is free, and if `W1` is real at the panel's size it is worth about 4 points on each leg it replaces.
4. **`W1` caps stay warnings.** The evidence (z about −2.4 on placed legs, −1.5 on the panel, no walk-forward gain) is short of the forward t of 3.0 that promotion requires.

---

## 2. Scope, data and method

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Crew data exists pregame for NBA and NHL only, so every measured rule is NBA or NHL. The other four get the neutral rule.

**Inputs (all JSONL extracts from earlier briefs; no database was opened).**

| Input | Rows | Use |
|---|---:|---|
| `CLA-148_scripts/nba_legs_crew.jsonl` | 13,215 | Real Kalshi NBA tracker legs, Dec 3–25, with ask, bid, result |
| `CLA-238_scripts/crew_nba.jsonl` | 4,004 games | As-of crew index and centred z, 2023-24 to Dec 25, 2026 |
| `CLA-238_scripts/shadow_crew_games_dec2026.jsonl` | 613 | Pregame crews, Dec 8–26 |
| `CLA-067_scripts/pg.jsonl` | 344 games | Box lines for as-of free-throw and foul rates |
| `research/loss_autopsy/legs_all.jsonl` | 5,016 NBA ticket-legs | Placed legs, Dec 1–25 |
| `CLA-236_scripts/fwd26_legs.jsonl` | 328 | Graded Dec 26 legs (forward day) |
| `CLA-148_scripts/nhl_crew.jsonl` | 4,354 games | NHL as-of crew index and total goals |
| `CLA-078_scripts/nba_2027_ou.jsonl` | 344 | NBA closing totals, 2026-27 |
| `CLA-055_scripts/legs_graded.jsonl` | 362 NBA | Graded Dabble slip legs, Nov 28–Dec 11 |
| `research/context/2026-12-27.json` | 19 games | Today's pregame officials |
| `data/prewarm_pool/placer_compat_pool.json` | 301 legs | Today's candidate pool (file stamped 4:10 PM PT) |

**Feature definitions.**

- **Crew whistle index.** Per referee, a shrunk sum of past game residuals (fouls per 48 minus the league's season-to-date mean, team terms removed), divided by games + 100. The crew index is the sum over the crew. NHL uses power-play chances per 60, carry 0.6 across seasons. Both are strictly prior-date (CLA-238 stage B, CLA-246 stage B) [C].
- **Centred z.** Index minus the mean, over the SD, of rated games of the current season strictly before the slate.
- **Usable crew.** Fetched before tip, every referee has 10+ effective games, snapshot dated before the slate.
- **Bucket.** `HIGH` z ≥ +1.0, `LOW` z ≤ −1.0, `MID` otherwise, `UNKNOWN` if not usable.
- **FT-dependent player.** 6.0+ free-throw attempts per 36 minutes over 5+ earlier games this season.
- **Foul-prone player.** 4.0+ personal fouls per 36 over the same window.
- Both thresholds were fixed before looking at results.

**Panel.** Legs with a bid, a quote under 5c wide and a rated crew: 9,646 legs on 84 games (54 `MID`, 19 `LOW`, 11 `HIGH`). Reference probability is the mid. 6,687 of the legs have a pregame crew on disk; the rest use the post-game crew list, which matched the pregame list in 59 of 60 games [C]. These are standard-series tracker legs. Protected-series legs appear only in the placed-ticket and Dec 26 tables.

**Method.** Hit rate against the mid with game-clustered standard errors. One-parameter offset-logit slopes with a game-clustered sandwich. Expanding walk-forward over four date blocks: fit on earlier dates, score later ones. One forward day (Dec 26). One placebo (crew z taken from the next game in date order).

**Looks taken.** About 220 cells, slopes and fold sets across all passes. At that count, about ten cells beyond |z| 2 are expected by chance if the looks were independent. Promotions: 0.

---

## 3. Evidence

### 3.1 Mechanism size [M]

2026-27, 306 games with a rated crew, per unit of crew whistle z:

| Outcome | Slope per z | SE | Mean |
|---|---:|---:|---:|
| Personal fouls, both teams | +1.32 | 0.35 | 42.8 |
| Free-throw attempts, both teams | +1.50 | 0.64 | 48.6 |
| FT-dependent player's attempts, vs own average (519 player-games) | +0.27 | 0.15 | |
| FT-dependent player's points, vs own average | +0.26 | 0.31 | |

A `LOW` crew at z −1.5 costs a foul-drawing star about 0.4 points. For a floor priced at 92c on a player with a 7-point SD, that is about 0.9 points of hit probability. At 84c it is about 1.4. Any leg effect much larger than that is not coming from the whistle.

### 3.2 Walk-forward [M]

| Leg set | Test legs | Brier at mid | Brier with crew term | Folds better |
|---|---:|---:|---:|---:|
| Points, signed, mid 90c+ | 339 | 0.06808 | 0.06828 | 1 of 2 |
| All YES floors, 90c+ | 397 | 0.06999 | 0.07219 | 0 of 2 |
| Points YES, 75c+ | 430 | 0.14277 | 0.14292 | 0 of 2 |
| Rebounds YES, 75c+ | 548 | 0.11569 | 0.11523 | 1 of 2 |
| Assists YES, 75c+ | 318 | 0.10483 | 0.10339 | 2 of 2 |
| All YES, 75c+ | 2,392 | 0.12074 | 0.12069 | 1 of 3 |

Only assists YES improved in both folds. Its slope has the wrong sign for the mechanism (more whistles should mean fewer assisted baskets), so it is lead `H3`, not a rule.

### 3.3 Slopes by class [M]

Offset-logit slope per unit z, mid 75c+, 84 games:

| Class | Legs | Slope | SE | z |
|---|---:|---:|---:|---:|
| Points YES | 661 | +0.142 | 0.073 | 1.95 |
| Points NO | 1,295 | −0.039 | 0.080 | −0.49 |
| Points, signed | 1,956 | +0.081 | 0.060 | 1.35 |
| Rebounds YES | 869 | −0.172 | 0.084 | −2.06 |
| Rebounds NO | 1,228 | −0.182 | 0.073 | −2.48 |
| Assists YES | 510 | +0.302 | 0.104 | 2.90 |
| Assists NO | 998 | −0.081 | 0.083 | −0.97 |
| Threes YES | 567 | +0.062 | 0.084 | 0.74 |
| Threes NO | 1,394 | −0.120 | 0.076 | −1.58 |
| All YES | 2,607 | +0.061 | 0.048 | 1.27 |

At 90c+, the signed points slope is +0.191 (SE 0.144) and the all-YES slope +0.139 (SE 0.113). Rebound YES and NO legs both improve as whistles fall. A mean shift cannot help both sides, which points to game-cluster noise.

### 3.4 Candidate rule cells, mid 90c+ [M]

Difference is hit rate minus mean mid, in points.

| Candidate | Legs | Games | Hit | Mid | Diff | SE | Dec 3–10 | Dec 11–25 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Points YES × `LOW` (veto?) | 13 | 11 | 76.9% | 91.7% | −14.7 | 12.1 | +8.3 (3) | −21.7 (10) |
| Points YES × `HIGH` (prefer?) | 14 | 7 | 100% | 91.3% | +8.7 | 3.5 | +8.7 (5) | +8.7 (9) |
| Any YES × foul-prone × `HIGH` (veto?) | 10 | 6 | 100% | 93.0% | +7.0 | 3.1 | | |
| Any YES × foul-prone × other crews | 46 | 33 | 95.7% | 92.3% | +3.3 | 3.2 | | |
| Points YES × FT-dependent × `LOW` | 3 | 3 | 66.7% | 93.0% | −26.3 | 31.0 | | |
| Points YES × FT-dependent × `HIGH` | 3 | 2 | 100% | 92.0% | +8.0 | 6.0 | | |
| Points YES × FT-dependent × `MID` | 21 | 20 | 85.7% | 91.8% | −6.1 | 7.5 | | |
| Other YES × `HIGH` | 77 | 11 | 94.8% | 92.8% | +2.0 | 2.1 | | |
| Other YES × `LOW` | 115 | 19 | 92.2% | 92.6% | −0.4 | 2.1 | | |
| All YES × `HIGH` | 91 | 11 | 95.6% | 92.6% | +3.0 | 2.1 | +7.4 | +0.3 |
| All YES × `MID` | 364 | 54 | 92.3% | 92.4% | −0.1 | 1.5 | −1.1 | +0.4 |
| All YES × `LOW` | 128 | 19 | 90.6% | 92.5% | −1.9 | 2.1 | −4.4 | −0.9 |

The points cells point the way the mechanism says, on 13 and 14 legs. In the wider 75–90c band the same cells are −3.3 (133 legs, SE 2.7) under `LOW` and −0.3 (67 legs, SE 5.5) under `HIGH`. The foul-prone veto is refuted. At 96c+ there are no points YES legs under extreme crews at all, so nothing can be said about anchors.

### 3.5 Both sides pooled, mid 75c+ [M]

| Market | Bucket | Legs | Games | Hit | Mid | Diff | SE | z | Dec 3–14 | Dec 15–25 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Points | `HIGH` | 245 | 11 | 85.7% | 85.7% | 0.0 | 2.3 | 0.0 | +4.1 | −5.2 |
| Points | `LOW` | 435 | 19 | 84.4% | 85.4% | −1.1 | 1.5 | −0.7 | −0.4 | −1.8 |
| Rebounds | `HIGH` | 277 | 11 | 85.6% | 86.8% | −1.3 | 2.3 | −0.6 | +1.4 | −4.5 |
| Rebounds | `MID` | 1,357 | 54 | 85.8% | 86.3% | −0.5 | 0.9 | −0.6 | −2.6 | +2.1 |
| Rebounds | `LOW` | 463 | 19 | 91.8% | 86.3% | **+5.5** | 1.8 | **3.11** | +5.4 | +5.6 |
| Assists | `HIGH` | 203 | 11 | 88.7% | 87.9% | +0.8 | 1.7 | 0.5 | +0.7 | +0.9 |
| Assists | `LOW` | 340 | 19 | 85.9% | 87.1% | −1.2 | 1.8 | −0.7 | −4.4 | +1.9 |
| Threes | `HIGH` | 271 | 11 | 83.4% | 86.0% | −2.6 | 2.1 | −1.2 | +0.1 | −5.9 |
| Threes | `LOW` | 416 | 19 | 86.8% | 86.0% | +0.8 | 1.4 | 0.6 | +1.8 | −0.4 |
| All | `HIGH` | 996 | 11 | 85.6% | 86.5% | −0.9 | 1.1 | −0.8 | +1.6 | −3.9 |
| All | `MID` | 4,872 | 54 | 86.7% | 86.3% | +0.4 | 0.6 | 0.8 | −1.2 | +2.5 |
| All | `LOW` | 1,654 | 19 | 87.4% | 86.2% | +1.2 | 0.8 | 1.6 | +1.1 | +1.4 |

The rebound cell under `LOW` crews is the only one beyond z 3, holds in both halves, and vanishes under the placebo (+0.7, SE 1.6). It is lead `H2`. On the forward day it failed (§3.8).

### 3.6 Same-game clustering [M]

One floor per player and market (the highest-priced YES leg at 90c+), summed by game:

| Bucket | Legs | Games | Hit | Mid | Dispersion vs independent | Games with 2+ misses |
|---|---:|---:|---:|---:|---:|---:|
| `HIGH` | 91 | 11 | 95.6% | 92.6% | 0.57 | 0 |
| `MID` | 363 | 54 | 92.3% | 92.4% | 1.12 | 7 |
| `LOW` | 128 | 19 | 90.6% | 92.5% | 0.84 | 2 |

A ratio of 1.0 means misses bunch exactly as independent legs would. Extreme crews show no extra bunching.

### 3.7 Tail-total boosters [M]

**NHL, NO Over 9.5, by as-of crew z (4,011 rated games, 2023-24 to Nov 28, 2026):**

| Bucket | Games | NO Over 9.5 hits | SE | Total ≥ 9 | Total ≤ 3 | Mean goals | Mean penalties |
|---|---:|---:|---:|---:|---:|---:|---:|
| `HIGH` | 781 | 92.8% | 0.9 | 18.2% | 11.0% | 6.28 | 6.08 |
| `MID` | 2,522 | 92.6% | 0.5 | 17.2% | 14.1% | 6.18 | 5.65 |
| `LOW` | 708 | 93.6% | 0.9 | 16.7% | 13.6% | 6.12 | 5.43 |

The crew moves penalties by 0.65 per game and goals by 0.16. The 10-goal tail does not move. In 2026-27 alone the order reverses (93.2%, 94.0%, 90.5% on 59, 266 and 84 games), all within noise. Low-total games (3 or fewer goals) are 3 points rarer under `HIGH` crews (z about 2.3 against `MID`). That is lead `H4`, relevant only to a low-total floor leg.

**NBA, total minus closing total, 2026-27 (306 games):**

| Bucket | Games | Mean | SE | ≥ +15 | ≥ +20 | ≤ −15 | ≤ −20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `HIGH` | 53 | +1.50 | 2.16 | 30.2% | 11.3% | 18.9% | 5.7% |
| `MID` | 203 | 0.00 | 1.23 | 21.2% | 10.8% | 17.7% | 9.9% |
| `LOW` | 50 | −1.62 | 2.40 | 12.0% | 10.0% | 20.0% | 14.0% |

Against the league mean over four seasons the gap between `HIGH` and `LOW` crews is 3.9 points (SE 1.0; 548 and 776 games). Against the close this season it is 3.1 (SE 3.2), so it may or may not be priced. At 20 points past the close, where boosters sit, the over tail is flat (11.3%, 10.8%, 10.0%). The under tail leans the expected way (5.7% against 14.0%, z about 1.4). This supports a tie-break at most.

**BP-88 NBA fast-pace veto (`NBA_FAST_PACE_Z`, line 52, applied at line 1021).** On December pregame crews it fired on 7 of 89 games. Five have a close: mean total minus close +11.9 (SE 6.1), one of five 15+ over. The other 55 averaged +0.6 (SE 2.1), 11 of 55 at 15+ over. Five games cannot judge it. Leave it as coded.

### 3.8 Placed tickets and the forward day [M]

**Placed NBA legs, Dec 1–25, unique by ticker and side, reference = ask:**

| Bucket | Group | Legs | Games | Hit | Ask | Diff | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| `HIGH` | Points YES | 29 | 8 | 75.9% | 84.3% | −8.4 | 9.8 |
| `MID` | Points YES | 112 | 37 | 84.8% | 85.1% | −0.3 | 3.1 |
| `LOW` | Points YES | 39 | 13 | 59.0% | 83.9% | **−25.0** | 10.1 |
| `HIGH` | Other YES | 103 | 11 | 80.6% | 86.4% | −5.9 | 6.7 |
| `MID` | Other YES | 510 | 49 | 87.8% | 85.6% | +2.2 | 1.5 |
| `LOW` | Other YES | 175 | 17 | 85.7% | 85.5% | +0.2 | 3.3 |
| `HIGH` | NO legs | 221 | 10 | 84.2% | 87.6% | −3.5 | 2.4 |
| `MID` | NO legs | 721 | 45 | 89.2% | 87.5% | +1.7 | 1.5 |
| `LOW` | NO legs | 251 | 16 | 91.6% | 88.2% | +3.4 | 2.1 |

The `LOW` points cell is spread over 13 games and 9 dates, with at least one miss in 9 of the 13. Protected and standard series look alike (10 of 16 and 13 of 24; that second pass keeps a leg if any of its rows has a price, so it counts 40 legs, not 39). It is not monotone: `HIGH` is also negative. It is 18 to 28 times the mechanism in §3.1, and it is one of nine cells. My reading: mostly which points legs were placed on which nights, possibly with a small whistle component. It earns the watch tag `W1`.

**Nested rungs do not explain it.** Keeping only the safest points YES rung per player and game:

| Source | Bucket | Player-games | Games | Hit | Reference | Diff | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| Placed legs (ask) | `HIGH` | 33 | 8 | 75.8% | 85.5% | −9.8 | 11.4 |
| Placed legs (ask) | `MID` | 119 | 37 | 83.2% | 85.6% | −2.4 | 4.0 |
| Placed legs (ask) | `LOW` | 41 | 13 | 61.0% | 84.6% | −23.6 | 9.9 |
| Tracker panel, 75c+ (mid) | `HIGH` | 76 | 11 | 85.5% | 84.4% | +1.1 | 4.7 |
| Tracker panel, 75c+ (mid) | `MID` | 403 | 54 | 86.6% | 83.4% | +3.2 | 1.5 |
| Tracker panel, 75c+ (mid) | `LOW` | 139 | 19 | 79.1% | 83.3% | −4.2 | 2.8 |

On the panel, `LOW` runs 7.4 points behind `MID` (z about −2.3). The placed legs and the panel come from the same games, so these are not two independent confirmations. The sign is consistent everywhere it was measured; the size on the panel is three to five times the mechanism; the walk-forward term still did not improve Brier (§3.2).

1,439 of 5,016 ticket-legs had no rated crew or no box on disk and are excluded. Four rows carry a live-state note. A per-ticket table was discarded: the `combo` field is not a unique ticket id in that file.

**Dec 26 (8 games, 248 graded legs with a price; one `LOW` game, one `HIGH` game), reference = ask:**

| Lead | Prediction | Dec 26 |
|---|---|---|
| `W1` points YES × `LOW` | Below ask | 2 of 2 hit |
| `H2` rebounds × `LOW` | Above ask | 8 of 11 hit against 92.6% |
| `H3` assists YES rises with z | `HIGH` above `LOW` | 2 of 2 and 1 of 1 |
| Points YES × `HIGH` | Above ask | 3 of 4 against 88.5% |

One game per extreme bucket settles nothing, but no lead got support and `H2` went the wrong way.

### 3.9 Dabble [M]

362 graded NBA slip legs (Nov 28–Dec 11), almost all main lines priced near 55–62%. Under `HIGH` crews Less legs hit 45.2% against a 60.1% model (62 legs, 6 games, SE 15.9). Under `LOW` crews More legs hit 9 of 11. No cell is near significance, and none of these legs is the deep-floor kind a 16-leg slip needs. No Dabble rule follows.

### 3.10 Right-tail breakouts

The tight-quote panel holds one YES leg priced between 10c and 50c under an extreme crew, so nothing was measured [H]. The mechanism bound: +0.26 points per z for a foul-drawing star is worth under 1 point of probability at a 30-point rung.

---

## 4. The rules

Rule IDs are for the shadow feed and the lint. Everything crew-specific is shadow-only until §7 is met and Blaine says yes.

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks stays on for every ticket. Every YES player prop is on a `*PROT` series. Nothing below loosens that.

**Booked probability.** `p_book = mid` of a quote under 5c wide. `p_shift = 0` for every crew state.

**Inclusion**

| ID | Rule | Threshold |
|---|---|---|
| CR-IN-1 | Crew never qualifies a leg | Existing gates decide (Protected series, price, cushion rules of the stat briefs) |
| CR-IN-2 | Crew tag is usable only if fetched before tip, every referee has 10+ effective games, and the rating snapshot predates the slate | Else bucket `UNKNOWN` |
| CR-IN-3 | `UNKNOWN` is treated as `MID` | No leg is dropped for a missing or stale crew |
| CR-IN-4 | Extreme crew | Centred z ≥ +1.0 (`HIGH`) or ≤ −1.0 (`LOW`) |
| CR-IN-5 | Rating state older than 14 days | Tag recorded with `CR-U2_STATE_STALE`; no tie-break use |
| CR-IN-6 | NCAAB, NFL, NCAAF, MLB | `CR-U0_SPORT_NOT_COVERED`; neutral |

**Vetoes**

| ID | Code | Trigger | Basis |
|---|---|---|---|
| CR-V-1 | `YES_NOT_PROT` | YES player prop off a Protected series | Standing order |
| CR-V-2 | `NO_PLAYER_CEILING` | NO side on a player prop | Standing order |
| CR-V-3 | `NCAAB_EXCLUDED_ON_KALSHI` | NCAAB leg on a live Kalshi ticket | Standing order |
| CR-V-4 | `SPORT_NOT_CORE` | Soccer, tennis, UFC or anything outside the six | Standing order |
| — | None from the crew | | §3.2–§3.5 |

Crew vetoes tested and rejected: points floor under `LOW`, any floor for a foul-prone player under `HIGH`, points floor for an FT-dependent player under `LOW`, non-points floors under either extreme.

**Watch tags (no action)**

| Tag | Trigger | Status |
|---|---|---|
| `W1_PTS_YES_LOW_WHISTLE` | NBA points or PRA YES leg in a `LOW` game | Warning; forward test in §7 |
| `H2_REB_LOW_WHISTLE` | NBA rebound leg in a `LOW` game | Hypothesis; failed first forward day |
| `H3_AST_YES_WHISTLE` | NBA assists YES leg in an extreme game | Hypothesis; wrong-signed for the mechanism |
| `H4_NHL_TOTAL_HIGH_WHISTLE` | NHL total leg in a `HIGH` game | Hypothesis; low-total side only |

**Boosters (independent extreme tail totals and spreads)**

| ID | Rule |
|---|---|
| CR-B-1 | NHL NO Over 9.5: the production referee veto is followed as coded. The shadow row records `FOLLOW_PRODUCTION_VETO` or `PRODUCTION_FAILS_CLOSED`, plus the evidence that neither changes the hit rate |
| CR-B-2 | NBA tail totals: the production fast-pace veto is followed as coded |
| CR-B-3 | Tie-break only [H]: between two NBA NO Over tail boosters at the same price, take the game without a `HIGH` crew. For an NBA low-total floor (YES Over a low line), take the game without a `LOW` crew. For an NHL low-total floor, take the `HIGH` crew first |
| CR-B-4 | Spreads: no crew rule. Nothing measured links crew whistle to margin |

**Exposure caps**

| ID | Cap | Value | Effect | Basis |
|---|---|---|---|---|
| CR-E-1 | Legs under one crew (one game) per ticket | 3 | Warning `CREW_CLUSTER_GT_3` | Matches the per-game cap in the stat briefs; crews add no clustering (§3.6) [P] |
| CR-E-2 | `W1` legs per ticket | 1 | Warning `HEADWIND_LEGS_GT_1` | Precaution while `W1` is tested [P] |
| CR-E-3 | One extreme-crew game across a wave | ≤ 50% of the wave's dollars | Warning | Concentration only [P] |
| CR-E-4 | `W1` legs across a wave | ≤ 25% of the wave's dollars | Warning | Precaution [P] |

In dollars: a ladder of four $2.50 tickets ($10.00) allows $5.00 of tickets touching any one extreme-crew game and $2.50 of tickets carrying a `W1` leg. All four caps warn; none blocks.

**Independence**

| ID | Requirement |
|---|---|
| CR-I-1 | Crews are independent across games: a referee works one game per slate. The lint raises `DUP_REF_ON_SLATE` if a name appears in two games (a data fault) |
| CR-I-2 | Legs in one game share the crew. They are already same-game legs; no further haircut for an extreme crew (§3.6) |
| CR-I-3 | A points YES leg and a total-over leg in the same game share the whistle direction. Existing same-game rules apply; the crew adds nothing [H] |
| CR-I-4 | The crew tag carries no dependence across slates |

**Rung switch.** If the safer rung on a player is at its cap, take another player. Never a tighter rung on the same player. Among other players, sort by `p_book` rounded to half a cent, then by `tie_break_rank` (tailwind +1, neutral 0, headwind −1). Implemented in `pick_replacement`.

**Multiplier efficiency.** Crew tags change no price, so they change no multiplier. The veto does: an NHL NO Over 9.5 leg at a 93c ask adds 1.075x. In December the veto and its fail-closed path removed that booster from 23 of 87 games (26%), with no hit-rate gain to show for it [C, M].

### 4.2 Dabble 16-leg slips

The slip is always exactly 16 legs. Blaine places it.

| ID | Rule |
|---|---|
| CR-D-1 | Crew never adds or removes a slip leg (§3.9) |
| CR-D-2 | `UNKNOWN` crew counts as `MID`. On NHL slates, read the crew when goalies are confirmed (about 2:30 PM PT); a missing crew does not hold the slip |
| CR-D-3 | At most 3 legs per game. Warning only [P] |
| CR-D-4 | At most 2 `W1` legs per slip. Warning only [P] |
| CR-D-5 | Fewer or more than 16 legs: block `DABBLE_NOT_16_LEGS` |
| CR-D-6 | Tie-break as in CR-B-3 and the rung switch, off by default |

What `W1` would cost if it were real at the panel's size: 16 legs at 0.97 clear 61.4% of the time. Swap two for legs that are really 0.95 and the slip clears 58.9%.

### 4.3 Pre-bet audit and post-mortem

**Pre-bet, per ticket.** The immutable snapshot records, for every NBA and NHL leg: crew names, crew status, fetch time, z, bucket, rating-state age, advisory and watch tags. Per ticket: legs per game, count under extreme crews, count of `W1` legs. Per wave: dollar share by game. None of it blocks.

**Post-mortem, per missed leg.** Add four fields: bucket at entry, realised whistle residual (fouls per 48 against the league mean; power-play chances for NHL), the player's free-throw attempts against his own average, and one code:

| Code | Test |
|---|---|
| `WHISTLE_CONSISTENT` | The leg had a whistle sign, the crew was extreme against it before the game, the realised whistle residual was 1+ SD the same way, and the shortfall is no larger than the free-throw swing (points short ≤ attempts short × 0.78) |
| `WHISTLE_NOT_CAUSE` | Any other miss under an extreme crew |
| `FOUL_TROUBLE` | The player had 5+ fouls or 2 in the first quarter. Belongs to the foul-trouble brief, not the crew |

Expect `WHISTLE_CONSISTENT` to be rare. If it is not, §3.1 is wrong and the brief should be reopened.

---

## 5. Worked examples

### 5.1 Today's pregame crews [M]

`today.py` read `research/context/2026-12-27.json`, scored it with the CLA-238 and CLA-246 ports, and applied the rule layer. It ran at 4:20 PM PT, after some tips, but used only the pregame snapshot and ratings dated before the slate. No result was read. All 19 games are usable (every crew fetched before its tip). NBA ratings are as of Dec 25 (2 days old), NHL as of Dec 22 (5 days).

| Game | Crew | z | Bucket | Production veto |
|---|---|---:|---|---|
| MIN@GS | Williams, Sago, Nansel | −2.57 | `LOW` | |
| PHI@LAC | Forte, Goldenberg, Schroeder | −1.61 | `LOW` | |
| POR@DET | DeRosa, Acosta, Mehta | −1.42 | `LOW` | |
| MEM@LAL | Wright, Dagher, Conley | +1.25 | `HIGH` | |
| UTAH@SAC | Malloy, Maddox, Cearley | +1.14 | `HIGH` | |
| EDM@CBJ (NHL) | Dwyer, Brace | +1.77 | `HIGH` | Fires |
| NYR@STL (NHL) | Betker, McCauley | −1.24 | `LOW` | |
| 12 other games | | −0.93 to +0.96 | `MID` | |

Rule output: `leg_action` is `NONE` for all 19. EDM@CBJ gets `FOLLOW_PRODUCTION_VETO`: the live placer will not offer NO Over 9.5 there. On history that leg hits 92.8% under such crews against 92.6% otherwise.

### 5.2 Today's pool, linted [M]

`pool_example.py` matched 235 of 301 pool legs to the 19 games (46 belong to other sports or series, 20 found no game). The pool file is stamped 4:10 PM PT; I did not check each leg's start time.

- Standing-order vetoes: 0.
- Advisory: 24 headwind, 15 tailwind, 196 none.
- Tags: `W1` 20, `H2` 25, `H3` 20, `H4` 1.

The highest-priced `W1` legs:

| Ticker | Game | z | Bid / ask | `p_book` | Decision |
|---|---|---:|---|---:|---|
| `KXNBAPTSPROT-26DEC27PHILAC-PHIJBROWN7-10` | PHI@LAC | −1.61 | 97 / 98 | 0.975 | `INCLUDE`, tagged |
| `KXNBAPTSPROT-26DEC27PHILAC-PHITMAXEY0-15` | PHI@LAC | −1.61 | 94 / 95 | 0.945 | `INCLUDE`, tagged |
| `KXNBAPTSPROT-26DEC27MINGSW-MINADOSUNMU13-10` | MIN@GS | −2.57 | 91 / 92 | 0.915 | `INCLUDE`, tagged |

Each stays eligible. The tag changes nothing about price or stake.

### 5.3 A four-ticket wave in dollars [M]

Four lint fixtures at $2.50 each ($10.00), built from the top of the pool by `p_book` with one leg per player and at most 3 per game. They are not ladder tickets and not recommendations: a real 100x to 1000x ticket carries boosters and cheaper legs. The lint does not depend on the multiplier.

| Fixture | Legs | Max under one crew | Under extreme crews | `W1` legs | Product of mids | Expected misses | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| 1 | 6 | 2 | 2 | 1 | 0.881 | 0.125 | `PASS` |
| 2 | 8 | 2 | 4 | 1 | 0.792 | 0.230 | `PASS` |
| 3 | 10 | 2 | 4 | 0 | 0.704 | 0.345 | `PASS` |
| 4 | 12 | 3 | 7 | 0 | 0.622 | 0.465 | `PASS` |

Wave lint: `WARN`. PHI@LAC (`LOW`) sits under $10.00 of $10.00, UTAH@SAC (`HIGH`) and POR@DET (`LOW`) under $7.50 each, against a $5.00 guide. `W1` legs sit on $5.00 against a $2.50 guide. On a day when 5 of 12 NBA games drew an extreme crew, the 50% guide binds quickly. That is why it warns rather than blocks.

### 5.4 Rung switch [M]

Suppose the J. Brown 10+ points leg (`p_book` 0.975, `LOW` crew) is at its exposure cap. The 15+ rung on the same player is not considered. `pick_replacement` returns `KXNBAPRAPROT-26DEC27BKNNYK-BKNMBROWN0-15` (`p_book` 0.985, `MID` crew): another player, a better price, no headwind. The crew rank only matters between candidates within half a cent; here price alone decided.

### 5.5 Post-mortem, Dec 26 [M]

IND@UTAH had a `LOW` crew (z −1.82). Rebound legs there went 8 of 11 against a 92.6% ask. No rebound leg has a whistle sign, so all three misses code `WHISTLE_NOT_CAUSE`. DET@CHI had a `HIGH` crew (z +1.27); points YES went 3 of 4. The one miss had a tailwind, so it also codes `WHISTLE_NOT_CAUSE`.

### 5.6 What the NHL veto costs a ticket [P]

A 250x ticket that would have taken NO Over 9.5 on EDM@CBJ at a 93c ask loses a 1.075x leg. To reach the same multiplier it must take another leg priced near 93c. History says the vetoed leg was as safe as the ones kept.

---

## 6. Prototype

### 6.1 What ran

| File | What it is | Status |
|---|---|---|
| `CLA-333_scripts/crew_rules.py` | Rule layer: buckets, game rows, leg rows, ticket lint, wave lint, rung switch | Executed |
| `CLA-333_scripts/test_crew_rules.py` | 18 unit tests | 18 pass |
| `CLA-333_scripts/today.py` | Context snapshot → CLA-238 and CLA-246 ports → game rule rows | Executed on Dec 27 |
| `CLA-333_scripts/pool_example.py` | Pool → leg rows, ticket and wave lint | Executed on Dec 27 |
| `CLA-333_scripts/analyze.py`, `fwd.py` | Every table in §3 | Executed; outputs in `out_analyze.txt`, `out_fwd.txt` |
| `CLA-238_scripts/crew_whistle.py` | NBA crew rater port, never run before today | 32 of 32 tests pass |
| `CLA-246_scripts/nhl_ref_whistle.py` | NHL referee rater port, never run before today | 35 of 35 tests pass |

All Python ran with bytecode writing off, so nothing was written into the earlier briefs' folders.

### 6.2 Pseudocode

```
game_row(game):
    usable  = fetched_before_tip and min_ref_games >= 10 and snapshot_date < slate
    bucket  = UNKNOWN if not usable else HIGH if z >= 1 else LOW if z <= -1 else MID
    codes   = watch codes for LOW / HIGH, stale state, production veto state
    return {bucket, codes, leg_action: NONE, p_shift: 0}

leg_row(leg, game):
    vetoes  = standing orders only (YES not Protected, player NO, NCAAB on Kalshi, non-core sport)
    p_book  = mid
    sign    = +1 for NBA points/PRA YES, NHL points YES, total over; mirrored for NO; else 0
    rank    = sign * (+1 if HIGH, -1 if LOW, else 0)
    watch   = W1 if NBA points/PRA YES and LOW; H2, H3, H4 as defined
    return {decision: VETO if vetoes else INCLUDE, p_shadow: p_book, crew_effect: none}

ticket_lint(legs, stake):
    BLOCK on any standing-order veto (or a Dabble slip that is not 16 legs)
    WARN  if > 3 legs under one crew, or > 1 W1 leg (Dabble: > 2)

wave_lint(tickets):
    WARN  if an extreme-crew game carries > 50% of dollars, or W1 legs > 25%
    FAULT if one referee appears in two games of a slate

pick_replacement(blocked, candidates):
    drop the blocked player; sort by p_book (half-cent buckets), then rank; take the first
```

### 6.3 Shadow-output schemas

**`cla333.crew_rules.game.v1`** — one row per game. `sport`, `game_key`, `slate_date`, `crew`, `crew_status`, `usable_prebet`, `whistle_z`, `whistle_bucket`, `state_age_days`, `bp88_veto_fires`, `rule_codes`, `tie_break_codes`, `leg_action` (always `NONE`), `booster_action`, `p_shift` (0), `stake_delta_usd` (0), `promoted` (false), `generated_at_utc`.

**`cla333.crew_rules.leg.v1`** — one row per candidate leg. `leg_key`, `ticket_id`, `platform`, `sport`, `game_key`, `ticker`, `player`, `kind`, `market`, `side`, `prot`, `ask`, `bid`, `p_book`, `p_shadow`, `p_shift` (0), `whistle_bucket`, `whistle_z`, `whistle_sign`, `advisory`, `watch_codes`, `tie_break_rank`, `tie_break_applied` (false), `vetoes`, `decision`, `crew_effect` (`none`), `stake_delta_usd` (0), `promoted` (false), `outcome` (null until graded).

**`cla333.crew_rules.ticket.v1`** — `ticket_id`, `platform`, `stake_usd`, `n_legs`, `legs_by_game`, `max_legs_one_crew`, `legs_extreme_crew`, `legs_unknown_crew`, `headwind_legs`, `p_all_independent`, `expected_misses`, `warnings`, `blocks`, `status`.

**`cla333.crew_rules.wave.v1`** — `tickets`, `wave_usd`, `usd_by_game`, `share_by_game`, `headwind_usd`, `warnings`, `faults`, `status`.

Written today: `shadow_crew_rules_games_2026-12-27.jsonl` (19 rows) and `shadow_crew_rules_legs_2026-12-27_pool.jsonl` (235 rows, ungraded).

### 6.4 Known gaps in the prototype

- The series-to-market map covers points, rebounds, assists, threes, PRA, blocks, steals, shots, totals and spreads. Other series fall to `other` and get no sign.
- Ticker-to-game matching uses a short alias table (NY/NYK, GS/GSW, SA/SAS, NO/NOP, UTAH/UTA, WSH/WAS, NJ/NJD, TB/TBL, LA/LAK, SJ/SJS). Twenty pool legs matched no game; I did not trace why.
- The wave lint counts a ticket's full stake against every game it touches.
- NCAAB legs on Dabble pass with `CR-U0`; no crew is ever attached.

---

## 7. Promotion criteria

Nothing here goes into a live ticket, a Dabble slip or live model code until Blaine has seen it and said yes.

| Item | Test, on games from Dec 27 onward | Pass | Kill |
|---|---|---|---|
| `W1` → cap or veto | Points and PRA Protected YES legs in `LOW` games, hit minus mid, game-clustered | t ≤ −3.0, effect ≤ −4 points, 150+ legs on 40+ `LOW` games, placebo inside ±2, then paper on single contracts | After 40 `LOW` games, t above −1 |
| `H2` rebounds × `LOW` | Rebound legs, both sides | t ≥ 3.0 on 40+ `LOW` games | Second forward block with the wrong sign |
| `H3` assists YES slope | Offset slope per z | t ≥ 3.0 and Brier gain in 3 of 4 forward blocks | Slope under +0.10 after 500 legs |
| `H4` NHL low totals | Total ≤ 3 under `HIGH` against other crews, pregame crews only | t ≥ 3.0 on 150+ `HIGH` games | Gap under 1 point after 150 `HIGH` games |
| Tie-break option | None needed for safety; it changes no price | Blaine's yes | |
| NHL veto demotion | Vetoed against kept NO Over 9.5, pregame crews | Blaine's yes; evidence already 4,011 historical and 87 December games | Vetoed games miss 5+ points more often over the next 100 vetoed games |

Rough timing for `W1`: `LOW` crews drew 19 of 84 games, so 40 `LOW` games take about 175 NBA games, or three to four weeks. A true effect of −4 points needs roughly 80 `LOW` games to reach t 3; an effect the size of the placed-leg cell would show within 10.

Every look in this brief counts in the multiple-testing ledger: about 220 looks, 4 leads, 0 promotions. The Dec 27 onward holdout was not touched.

---

## 8. Limits and what was not verified

- **Short window.** 84 NBA games over 23 days, 11 with a `HIGH` crew. Game-clustered errors are wide; a real effect of 2 points would not be visible.
- **Post-game crew lists** were used where no pregame list is on disk (2,959 of 9,646 legs). They matched pregame lists in 59 of 60 checked games [C].
- **Box coverage.** 344 of about 460 NBA games are on disk, so referee game counts run low and Dec 26 is missing from the rating state.
- **The panel has no Protected-series legs.** Protected legs appear only among placed legs and on Dec 26.
- **Placed-leg asks** are entry prices from the autopsy file. Four rows were entered live. Legs repeat across tickets; I counted each ticker and side once.
- **NHL referee ratings** stop learning from box scores on Nov 28; December uses pregame crews rolled forward to Dec 22 [C].
- **December veto counts** (13 vetoed, 10 failed closed, 64 kept) are carried from CLA-246, not recomputed.
- **Line numbers** in `tail_total_boosters.py` and `build_context_2026-12-08.py` are as read at 4:22 PM PT today. Other agents edit these files.
- **Pool timing.** The pool file was written at 4:10 PM PT. Some games may have started; the example shows the lint, not a pre-game ticket.
- **Shadow row timestamps.** Today's game rows carry the run time (about 4:20 PM PT) in `generated_at_utc`, which is after some tips. In production the stage must run before the first ticket of the slate.
- **Not tested at all:** right-tail breakouts, spreads, NCAAB, NFL, NCAAF, MLB, and any Dabble deep-floor leg.
- **One command was refused** (a combined line-count and version check on two production files), so the booster file's commit id is not recorded here.

---

## 9. Files

All under `research/claude_architect/reports/`.

| Path | Content |
|---|---|
| `cla-333_leg_selection_rules_referee_crew_whistle_rate.md` | This report |
| `CLA-333_scripts/crew_rules.py`, `test_crew_rules.py` | Rule layer and 18 tests |
| `CLA-333_scripts/today.py` | Slate scorer (uses the CLA-238 and CLA-246 ports) |
| `CLA-333_scripts/pool_example.py` | Pool lint example |
| `CLA-333_scripts/analyze.py`, `out_analyze.txt` | Panel, walk-forward, rule cells, dispersion, placed legs, NHL and NBA totals, Dabble, mechanism |
| `CLA-333_scripts/fwd.py`, `out_fwd.txt` | Dec 26 forward day, pooled cells, placebo, fast-pace veto, placed points cells |
| `CLA-333_scripts/check_w1.py`, `out_check_w1.txt` | `W1` cell with one rung per player-game |
| `CLA-333_scripts/README.md` | Commands and golden values |
| `CLA-333_scripts/shadow_crew_rules_games_2026-12-27.jsonl` | 19 game rule rows |
| `CLA-333_scripts/shadow_crew_rules_legs_2026-12-27_pool.jsonl` | 235 leg rule rows, ungraded |

Re-run from any directory: `python3 -B <path>/analyze.py`, `python3 -B <path>/fwd.py`, `python3 -B <path>/today.py 2026-12-27`, `python3 -B <path>/pool_example.py 2026-12-27`. Tests: `python3 -B -m unittest test_crew_rules` from the scripts folder.
