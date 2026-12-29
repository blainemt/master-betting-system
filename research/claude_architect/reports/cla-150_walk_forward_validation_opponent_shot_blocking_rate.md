# CLA-150 — Walk-forward validation: opponent shot-blocking rate

Claude Architect, Worker 4. Written 2026-12-26 PT. Research only: nothing here changes a model, a gate, a stake or a ticket.

## 1. Verdict

**Reject for promotion. Keep two log-only shadow items.** Opponent shot-blocking rate (catalog item NHL-02) does not improve the hit rate or calibration of any 90%+ leg class we can place, and it does nothing for tail totals.

| Use | Test | Result | Verdict |
|---|---|---|---|
| 90%+ YES floors | 783 out-of-sample NHL shots floors on the production pmf; 41 real Kalshi points YES legs; NBA analogue on 470 real 90c+ YES legs | High-minus-low block tercile: −0.0 ± 2.5 points (shots floors). No Brier gain. NBA: −3.5 ± 6.5 (points), +0.1 ± 2.7 (rebounds) | Reject |
| Protected star floors | NHL has no skater points YES class at 90% (no points 1+ row in the 12,615-row panel reaches it). Nearest class: 1,603 star points 1+ legs at 50%+ | A large gap by opponent (−11.0 ± 3.5), but it belongs to shots allowed, not blocking: inside shots-allowed terciles the block effect is −4.4 ± 5.7 | Reject as a blocking feature; side finding F-1 (§7.3) |
| NO ceilings, real Kalshi | 597 points NO legs at an ask of 90c or more, Dec 3–21 | Against low-block defences they hit 86.7% at a 92.4c ask (−5.7 ± 2.9, game-clustered). Four teams supply 19 of the 28 misses, the effect disappears inside shots-allowed terciles, and it faded from +13.5 to −2.9 across three date blocks | Reject; log shadow flag S1 |
| NO ceilings, model side | 9,862 shots NO legs and 5,687 points NO legs at 90–97% | Shots: +1.0 ± 0.6. Points: −0.2 ± 0.8. No Brier gain in either | Reject |
| Right-tail breakouts | 17,119 shots legs at 3–25% | −2.3 ± 0.7, same sign in all four blocks, survives the shots-allowed control (−2.9 ± 1.1). Tilting the pmf gains 0.0001 Brier (z = −1.7). No Kalshi shots market exists to use it on | Shadow item S2 |
| Tail-total and spread boosters | 324 out-of-sample NHL games | NO Over 9.5 hit 92.2% / 92.6% / 88.0% across block terciles; correlation with the total −0.08. Margin tails flat | Reject |
| Dabble 16-leg accuracy | 438 real graded NHL legs; 14,988 model-side shots legs in the 60–90% band | Real legs point the wrong way (Less legs 64.7% against above-average blockers, 75.7% against below-average). Model side: +4.0 ± 1.0, but the walk-forward tilt gains only 0.00008 Brier (z = −0.8) | Not supported; covered by S2 |
| Combo multiplier efficiency | Follows from the rows above | No leg class is re-priced | No change |
| Pre-bet and post-mortem audit | — | Add six log-only fields (§9.3) | Shadow only |

Stake change proposed: $0. Every recommendation below is log-only.

Three things to know before the detail:

1. **The trait is real but small.** A defence's block rate carries from its earlier games to the next one at r = 0.16. The spread between teams is about ±1.3 points of block share around a 24.2% league rate. For a forward that moves expected shots on goal by about 2%.
2. **Most of what the block index "predicts" is general shot suppression.** High-block defences also allow fewer attempts (54.2 against 57.8 a game). Production already has a shots-allowed term (`models/v2/nhl/v3_features.py:53`). The block index and the shots-allowed index correlate at −0.57.
3. **The one eye-catching real-leg result is a leaky-defence effect, and it has already faded.** It is the same pattern CLA-120 logged with expected goals against: strong on Dec 3–12, gone on Dec 16–21.

## 2. Scope and standing rules

- Topic: catalog item NHL-02 (`research/discovery/niche_micro_stats_catalog.md:72`). NHL is tested at player, real-leg and game level. I added an NBA analogue (opponent blocks per two-point attempt) because protected star floors are mostly NBA legs. NFL, NCAAB, NCAAF and MLB are not covered: NFL and MLB have no comparable statistic, and a college version would need a new pass over 2,757 game files for a feature the two pro tests give no reason to expect anything from. Nothing outside the six core sports was read.
- Protected Picks stay on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. Nothing below suggests otherwise.
- Exposure-cap rule: when a safer ceiling rung is capped, switch player; do not tighten the rung. If shadow flag S1 is ever promoted, its action must be "switch to a player in a different game", never a tighter rung (§9.2).
- Hit probability and calibration come first. Quote EV ranks nothing here. Gaps are quoted against the ask, the mid and the production probability.
- BP-85 already holds Kalshi NHL slips until both goalies are confirmed. Nothing here touches that.
- Tools: Python and DuckDB were refused in this runner. Every number comes from single-line `jq` programs over JSON files. The prototype Python in the scripts folder was **not executed**. No database was opened and no parquet file was read.

## 3. Data

| Source | Content | Use |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 NHL games, Sep 29–Dec 22, 2026, full play-by-play | Block counts and features |
| `CLA-068_scripts/joined.jsonl` | 12,861 player-games, Oct 21–Dec 21, with the production v3 shots and points pmfs and outcomes | Model-side legs |
| `CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl` | Tracked Kalshi `KXNHLPTS` legs with last pre-game bid and ask, and results | Real legs: 2,136 graded with features |
| `CLA-084_scripts/wf_lr.jsonl` | Walk-forward NO Over model for 2026-27 (scoring environment, goalies, referee crew) | Tail-total baseline |
| `CLA-088_scripts/legs_u.jsonl` | 446 graded NHL Dabble legs, Oct 28–Dec 17 | Dabble |
| `data/raw/nba_v2/summary/4019*.json` | 344 NBA games, team blocks and attempts | NBA analogue |
| `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 real Kalshi NBA legs, Dec 3–25 | NBA analogue |

What the data cannot do:

- **One season.** Earlier play-by-play is archived off disk (`data/raw/nhl_pbp/ARCHIVED_TO_DRIVE.md`). The test window is Nov 8–Dec 22, and real Kalshi legs cover 14 dates.
- **No Kalshi shots market.** The tracker holds only `KXNHLPTS`. Shots-on-goal results are model-side or Dabble.
- **No shot origin for blocked shots.** The coordinates on a blocked-shot event are where the block happened. The catalog's "by shot location" split cannot be built; shooter position (forward or defence) stands in for it.
- MoneyPuck files are season snapshots. They were not used as features.

## 4. Feature definitions

### 4.1 Counting blocks correctly

From each play-by-play file, shootout plays dropped:

- An attempt is a `shot-on-goal`, `goal`, `missed-shot` or `blocked-shot` event.
- The shooting side is the roster team of `shootingPlayerId` (or `scoringPlayerId`). The event owner is not used, as the catalog warns.
- **A blocked-shot event with `details.reason == "teammate-blocked"` is not an opponent block.** There are 1,485 of these among 17,955 blocked events (8.3%). CLA-068 counted them as opponent blocks. The corrected index correlates 0.982 with the CLA-068 one and differs by at most 0.030, so the earlier results stand, but the feed should use the corrected count.

Totals for 600 games: 32,948 shots on goal, 17,106 misses, 16,470 opponent blocks, 1,485 teammate blocks. With nine goalie attempts removed these match CLA-068 exactly.

| Split | Attempts | Opponent block share |
|---|---:|---:|
| All | 68,009 | 24.2% |
| Even strength | 55,016 | 25.1% |
| Shooter on the power play | 9,215 | 20.4% |
| Shooter short-handed | 1,279 | 10.8% |
| Forward shooting | 46,105 | 20.3% |
| Defenceman shooting | 21,884 | 32.4% |
| Even strength, shooter leading | 16,148 | 23.7% |
| Even strength, tied | 19,444 | 25.1% |
| Even strength, shooter trailing | 19,424 | 26.2% |

The last three rows are a score effect: a defence protecting a lead blocks more. A team's block rate therefore partly reflects how often it leads, which is one reason the index tracks general defensive quality.

### 4.2 As-of index

For defence T before a game, using only games on strictly earlier dates:

```
b_lg          = league opponent blocks / league attempts faced
opp_block_idx = ((blocks_T + 600 * b_lg) / (attempts_faced_T + 600)) / b_lg
opp_sog_allowed_idx = ((sog_faced_T + 10 * s_lg) / (games_T + 10)) / s_lg      (control)
```

The index is used once the defence has 10 games. Variants tested: even-strength only (500 pseudo-attempts), by shooter position (250 for defencemen, 400 for forwards), last ten games (300), and the CLA-068 definition.

Structural tilt for a shooter, with 2025-26 position priors for blocked and missed shares (b, m) = (0.2205, 0.2690) for forwards and (0.365, 0.2261) for defencemen:

```
F     = (1 - b * opp_block_idx - m) / (1 - b - m)
p'(x) = p(x) * F^(g * x) / Z          g = tilt strength, 1 = taken at face value
```

Across 12,615 player-games F runs from 0.900 to 1.138 with a standard deviation of 0.034.

### 4.3 Is the trait real?

862 defence-games in which both teams had 10 earlier games:

| Predictor (as-of) | r with the game's realised block share | Slope |
|---|---:|---:|
| Shrunk block rate | 0.163 | 0.74 |
| Raw block rate | 0.165 | 0.50 |
| Even-strength only | 0.135 | — |
| Last ten games | 0.136 | — |
| Shooting team's own rate of being blocked | 0.071 | — |

Blocking is a defence trait more than a shooter-team trait, and the season-to-date rate beats the last ten games. A slope of 0.74 says the 600-attempt shrinkage is slightly light.

| Block-index tercile (mean) | Defence-games | Block share | Attempts faced | Shots on goal faced | Goals against | Shots minus shots-allowed model |
|---|---:|---:|---:|---:|---:|---:|
| Low (0.938) | 287 | 22.5% | 57.8 ± 0.5 | 28.9 ± 0.3 | 3.34 ± 0.10 | +0.80 ± 0.27 |
| Middle (1.005) | 287 | 24.4% | 57.6 ± 0.6 | 27.9 ± 0.4 | 3.16 ± 0.12 | +0.07 ± 0.34 |
| High (1.056) | 288 | 24.9% | 54.2 ± 0.5 | 25.9 ± 0.4 | 3.11 ± 0.11 | −0.32 ± 0.36 |

Shots faced fall 10.2% from the low to the high tercile. About 60% of that is fewer attempts and about 40% is the lower share of attempts reaching the net. The last column subtracts a simple model of the shooting team's shot rate times the defence's shots allowed: 1.1 ± 0.5 shots per team-game remain, about 4% of a team's shots.

Arena scoring: league-wide, home defences are credited with blocks on 24.2% of attempts and road defences on 24.2%. Across the 32 buildings the home-minus-road spread is 1.57 points against 1.33 expected from sampling noise, with four buildings beyond two standard errors (Vancouver, Los Angeles and New Jersey high, Vegas low). A scorer effect of under one point may exist. It is too small to matter here.

## 5. Method

- **Blocks:** Nov 8–21, Nov 22–Dec 5, Dec 6–14, Dec 15–22. For each block, tercile cuts and any correction are learned on all rows dated before the block starts. Rows from Oct 21 to Nov 7 are training only.
- **Leg convention:** q is the probability the leg wins and y whether it won. Gap = hit rate minus mean q. "High minus low" is the gap in the high-block tercile minus the gap in the low one. For a YES leg an unpriced blocking effect would make it negative; for a NO leg, positive.
- **Arms:** A0 production; A1 production plus the global gap learned earlier; A2 production plus the tercile's gap learned earlier; At the structural tilt. The feature's value is Brier(A2) − Brier(A1), and Brier(At) − Brier(A0).
- **Errors:** date-clustered throughout (formula in the scripts README). Real-leg results are also clustered by game and by opponent team.
- **Multiple comparisons:** about 55 model-side cells, 7 real-leg classes, 10 NBA classes and the game-level tables were examined. Three or four results at |z| > 2 are expected by chance. Rungs of one player-game are nested, so nearby classes are not independent.

## 6. Model-side results: production pmf, 9,592 player-games, Nov 8–Dec 21

### 6.1 90%+ legs

| Class | Legs | Low: q / hit | Middle: q / hit | High: q / hit | High minus low | Brier | A2 − A1 (×10⁻⁴) | Tilt − production (×10⁻⁴) |
|---|---:|---|---|---|---:|---:|---:|---:|
| Shots YES floor, 90%+ | 783 | 92.8 / 93.3 | 92.7 / 91.7 | 92.9 / 93.4 | −0.0 ± 2.5 | 0.0670 | +3.8 ± 2.1 | −0.2 ± 1.0 |
| Shots NO ceiling, 90–97% | 9,862 | 94.0 / 92.9 | 94.0 / 93.5 | 94.0 / 93.9 | +1.0 ± 0.6 | 0.0611 | +0.1 ± 0.2 | −0.4 ± 0.3 |
| Shots NO ceiling, 97%+ | 17,303 | 99.0 / 98.8 | 99.1 / 99.0 | 99.1 / 98.9 | +0.0 ± 0.2 | 0.0108 | +0.1 ± 0.1 | −0.0 ± 0.0 |
| Points NO ceiling, 90–97% | 5,687 | 94.4 / 94.2 | 94.5 / 94.2 | 94.4 / 94.1 | −0.2 ± 0.8 | 0.0546 | +0.3 ± 0.3 | n/a |
| Points NO ceiling, 97%+ | 10,555 | 99.0 / 98.7 | 99.0 / 98.8 | 99.0 / 98.2 | −0.6 ± 0.4 | 0.0140 | −0.0 ± 0.1 | n/a |
| Points YES floor, 90%+ | 0 | — | — | — | — | — | — | — |

No 90%+ class improves. Positive A2 − A1 means the block label made calibration worse. Production itself is close to calibrated in these classes (shots floors 92.8% predicted, 92.7% realised; shots NO 90–97% runs 0.6 points high; points NO 90–97% runs 0.3 high).

The other variants agree. High minus low for the shots floor: position-matched −2.8 ± 2.1, even-strength +1.6 ± 2.5, last ten games +2.9 ± 2.7. For the shots NO ceiling at 90–97%: +0.9 ± 0.7, +0.5 ± 0.5, +0.7 ± 0.6.

### 6.2 Below 90%: where a lean does appear

| Class | Legs | High minus low | By block | Inside shots-allowed terciles | Tilt − production (×10⁻⁴) |
|---|---:|---:|---|---:|---:|
| Shots YES, 80–90% | 2,532 | −1.2 ± 2.0 | −7.3, +1.0, +4.9, +1.1 | — | +0.6 ± 1.6 |
| Shots YES, 60–80% | 6,330 | −4.1 ± 1.8 | −5.8, −1.0, −6.1, −8.0 | −2.7 ± 1.9 | −1.9 ± 1.9 |
| Shots YES, 40–60% | 5,754 | −3.3 ± 1.5 | — | −5.4 ± 2.0 | −0.2 ± 2.5 |
| Shots NO, 60–90% | 14,988 | +4.0 ± 1.0 | — | +4.4 ± 1.6 | −2.4 ± 1.1 |
| Shots YES right tail, 3–25% | 17,119 | −2.3 ± 0.7 | −4.6, −0.7, −0.4, −2.9 | −2.9 ± 1.1 | −1.0 ± 0.6 |
| Points YES 1+, 50%+ (stars) | 1,603 | −11.0 ± 3.5 | −11.4, −8.5, −16.6, −1.7 | −4.4 ± 5.7 | n/a |
| Points YES right tail, 3–25% | 8,252 | −0.8 ± 1.0 | −0.1, −1.2, −1.1, +0.4 | — | n/a |

In the middle of the shots distribution the block index leans the right way, with a stable sign, and it survives holding shots allowed fixed. The reverse does not hold: inside block terciles the shots-allowed index adds −0.6 ± 1.6 on the NO 60–90% class and −0.4 ± 1.1 on the right tail. So production's shots-allowed term has already used up what shots allowed can say, and blocking is a small separate piece.

Small is the operative word. The right-tail legs hit 12.2% against low-block defences when production said 10.3%, and 9.8% against high-block ones when it said 10.1%.

### 6.3 Star points legs

Star points 1+ legs hit 64.9% against low-block defences (predicted 58.4%) and 53.0% against high-block ones (predicted 57.5%). Sorting by shots allowed gives the mirror image and a slightly larger gap (+12.6 ± 3.5). Holding shots allowed fixed, the block effect is −4.4 ± 5.7; holding blocks fixed, shots allowed still shows +8.5 ± 5.4. This is a general opponent-defence gap in the production points pmf for top scorers. It is not a blocking effect. See F-1 in §7.3.

### 6.4 Does tilting the pmf pay, walk-forward?

The tilt strength g was chosen for each block on earlier dates by count log loss, from {0, 1, 2, 3}. It picked 0, 1, 1, 1.

| Arm | Count log loss vs production (×10⁻⁴) |
|---|---:|
| g = 1 fixed | −5.9 ± 3.9 |
| g = 2 fixed | +5.8 ± 7.9 |
| g = 3 fixed | +35.6 ± 12.0 |
| Walk-forward choice | −1.0 ± 3.3 |

| Band (production YES probability) | Legs | g = 1 Brier change (×10⁻⁴) | Walk-forward (×10⁻⁴) |
|---|---:|---:|---:|
| 90%+ | 783 | −0.2 ± 1.0 | +0.2 ± 0.8 |
| 60–80% | 6,330 | −1.9 ± 1.9 | −0.7 ± 1.7 |
| 40–60% | 5,754 | −0.2 ± 2.5 | +0.8 ± 2.0 |
| 10–40% (NO 60–90%) | 14,989 | −2.4 ± 1.1 | −0.8 ± 1.0 |
| 3–10% (NO 90–97%) | 9,857 | −0.4 ± 0.3 | −0.3 ± 0.2 |
| Under 3% (NO 97%+) | 17,307 | −0.0 ± 0.0 | −0.0 ± 0.0 |

Face value (g = 1) is the right strength; doubling it overshoots. The gain is 0.0002 Brier at best on a base near 0.19, nothing at 90%+, and not significant once the strength is chosen out of sample. CLA-068 reached the same reading on count log loss against production (−4.0 ± 3.7). CLA-149, written the same night on shot-attempt conversion (`cla-149_walk_forward_validation_shot_attempt_to_sog_conversion_block.md`), also reports its opponent-block flag as null against production; I saw only its summary note, not its tables.

## 7. Real Kalshi points legs: 2,082 graded, Dec 3–21

Quotes 5c or wider were dropped (54 legs), following the CLA-125 width rule. Terciles use cuts learned on player-games before Dec 3 (0.981 and 1.027).

### 7.1 Bucket tables

| Class | Legs | Low: ask / hit | Middle: ask / hit | High: ask / hit | High minus low vs ask | Dec 3–7 | Dec 8–12 | Dec 16–21 |
|---|---:|---|---|---|---:|---:|---:|---:|
| NO, ask 90c+ | 597 | 92.4 / 86.7 | 92.4 / 94.2 | 92.7 / 94.4 | +7.4 ± 2.8 | +13.5 ± 1.7 | +6.7 ± 4.6 | −2.9 ± 7.6 |
| NO, ask 80–90c | 818 | 85.1 / 89.2 | 84.9 / 84.1 | 85.0 / 87.6 | −1.6 ± 3.2 | −3.5 | −0.7 | +0.0 |
| NO 2+ | 1,544 | 83.7 / 82.9 | 84.6 / 84.4 | 84.2 / 87.7 | +4.3 ± 2.9 | +7.7 ± 2.2 | +2.9 ± 6.1 | +0.2 ± 8.1 |
| NO 3+ | 242 | 89.6 / 79.4 | 91.0 / 92.9 | 90.6 / 90.0 | +9.6 ± 6.1 | +19.3 | +19.4 | −22.7 |
| NO 1+ | 255 | 69.1 / 66.2 | 69.2 / 66.0 | 69.1 / 70.1 | +3.9 ± 7.1 | −7.2 | +8.3 | +16.0 |
| All NO | 2,041 | 83.0 / 80.7 | 83.3 / 83.0 | 82.6 / 85.3 | +5.0 ± 2.5 | +6.7 ± 2.6 | +5.8 ± 4.7 | −0.3 ± 7.1 |
| YES 1+ | 41 | 75.7 / 78.9 | 73.9 / 75.0 | 75.8 / 92.9 | +13.9 ± 9.6 | — | — | — |

The ask, the mid and production `cp` are all flat across terciles, so none of them prices the opponent. Brier for all NO legs: ask 0.1332, mid 0.1333, `cp` 0.1335. For the 90c+ class: 0.0769, 0.0768, 0.0770.

The 90c+ NO class is the one that matters for ceilings. Against low-block defences 211 legs hit 86.7% at a 92.4c ask: −5.7 points, with an error of 2.0 clustered by date, 2.5 by opponent team (12 teams) and 2.9 by game (63 games).

### 7.2 Why this is not a blocking effect

1. **It disappears inside shots-allowed terciles.**

| Shots-allowed tercile | Low-block legs: gap vs ask | High-block legs: gap vs ask |
|---|---|---|
| Low (tight) | 26 legs, −0.5 | 92 legs, +0.9 |
| Middle | 26 legs, +3.7 | 41 legs, +4.8 |
| High (leaky) | 159 legs, −8.1 | 10 legs, −2.7 |

The whole deficit sits in one cell: defences that both block little and allow many shots.

2. **Four teams carry it.** Chicago, Seattle, St. Louis and San Jose account for 19 of the 28 misses on 88 legs (78% hit). The other eight low-block opponents hit 92.7% on 123 legs, in line with the ask.
3. **It faded.** The low-tercile gap was negative on all five dates from Dec 3 to Dec 7 and on only four of the nine dates after. The last block reversed.
4. **The model side does not show it.** On 5,687 production points NO legs at 90–97% the high-minus-low gap is −0.2 ± 0.8.
5. **YES legs point the other way** (92.9% against high-block defences), on 14 legs.

CLA-120 found the same thing with expected goals against: real NO legs +2.9 against tight opponents and −3.8 against leaky ones, concentrated on Dec 4–13. Block rate is a third proxy for the same early-December run by a few weak defences.

### 7.3 The combined flag, for the shadow log only

Flag S1 = low block index (< 0.981) and high shots-allowed index (≥ 1.020). It was defined after seeing §7.2, so the numbers below are in-sample for the flag's design.

| Set | Legs | Ask | Hit | Gap (game-clustered) |
|---|---:|---:|---:|---:|
| Kalshi NO 90c+, flagged | 159 | 92.3 | 84.3 | −8.1 ± 3.4 |
| Kalshi NO 90c+, not flagged | 438 | 92.5 | 94.3 | +1.8 ± 1.3 |
| Flagged, Dec 3–7 | 65 | 92.4 | 76.9 | −15.5 ± 5.7 |
| Flagged, Dec 8–12 | 61 | 92.2 | 85.2 | −6.9 ± 5.5 |
| Flagged, Dec 16–21 | 33 | 92.6 | 97.0 | +4.4 ± 3.0 |
| Model side, star points NO 90–97%, flagged | 337 | 94.5 | 90.8 | −3.7 ± 1.9 |
| Model side, star points NO 90–97%, not flagged | 1,311 | 94.8 | 94.8 | −0.0 ± 0.6 |
| Model side, all points NO 90–97%, flagged | 1,131 | 94.4 | 93.8 | −0.6 ± 1.0 |
| Model side, shots NO 90–97%, flagged | 2,065 | 94.1 | 92.7 | −1.4 ± 0.6 |

For scale, in dollars: $100 spread evenly across the 159 flagged contracts at their asks returned $91.34, a loss of $8.66. The same $100 on the 438 unflagged legs returned $101.92. This is a description of 14 dates, not a forecast: the last block reversed.

**Side finding F-1, for the NHL model owner.** The production points pmf for top scorers does not respond enough to opponent defence (§6.3, and the star rows above). An opponent shots-allowed or expected-goals-against term in the points model is the thing to test. That is a model change outside this brief, and CLA-120 already recommends it.

## 8. Other uses

### 8.1 Tail totals and spreads: 324 out-of-sample games

Feature: the sum of the two defences' block indices, walk-forward terciles.

| Tercile | Games | Mean total | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | YES Over 2.5 | YES Over 3.5 | NO Over 9.5 vs CLA-084 model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 103 | 6.53 ± 0.27 | 79.6% | 92.2% | 94.2% | 98.1% | 89.3% | +0.4 ± 2.5 |
| Middle | 121 | 6.26 ± 0.16 | 86.0% | 92.6% | 93.4% | 97.5% | 90.1% | +0.2 ± 2.1 |
| High | 100 | 6.10 ± 0.27 | 82.0% | 88.0% | 91.0% | 93.0% | 82.0% | −5.0 ± 2.6 |

The mean total drifts down with blocking (correlation −0.08, about 1.4 standard errors) but the tails do not follow: high-block matchups produced more Overs of 9.5, not fewer. The training base rate for NO Over 9.5 was 91.5% and its Brier 0.0817; no tercile rule beats it. With 29 Overs of 9.5 in the window, this test can only see effects of roughly 8 points or more.

Spread side, by home-minus-away block index: mean home margin −0.15 ± 0.25, −0.36 ± 0.24, +0.23 ± 0.20; margins of three or more goals in 40.9%, 33.0% and 42.2% of games. Nothing to use.

### 8.2 Dabble: 438 real graded NHL legs, Oct 28–Dec 17

The index is centred on the as-of league rate, so splitting at 1.0 needs no fitted cut.

| Legs | Against above-average blockers | Against below-average blockers |
|---|---|---|
| Shots Less | 67 legs, 53.7% hit (model 64.7%) | 45 legs, 66.7% (model 65.9%) |
| Shots More | 19 legs, 57.9% | 10 legs, 70.0% |
| Points Less | 42 legs, 47.6% | 31 legs, 64.5% |
| Assists Less | 70 legs, 75.7% | 59 legs, 83.1% |
| Goals Less | 22 legs, 95.5% | 13 legs, 100% |
| All Less | 201 legs, 64.7% | 148 legs, 75.7% |
| All More | 50 legs, 66.0% | 39 legs, 66.7% |

If blocking helped, Less legs would do better against high blockers. They did worse by 11 points (about 2.3 binomial standard errors, less once same-game legs are allowed for). "Aligned" legs (Less against a high blocker, More against a low one) hit 65.0% on 240 legs; the rest hit 73.2% on 198. I read this as noise around zero, not a reversed effect: the shots Less difference of −13 ± 9 still contains the model-side +4. It does mean there is no real-leg support for using the index to pick Dabble legs.

### 8.3 NBA analogue: opponent blocks per two-point attempt

As-of index with 300 pseudo-attempts, used after 8 games; r = 0.10 with the next game's realised block rate (448 team-games). Real Kalshi legs, Dec 3–25, quotes under 5c wide, cuts learned before Dec 3.

| Class | Legs | Low: ask / hit | High: ask / hit | High minus low vs ask |
|---|---:|---|---|---:|
| Points YES, 90c+ | 137 | 91.7 / 89.7 | 91.6 / 86.0 | −3.5 ± 6.5 |
| Points YES, all | 930 | 81.1 / 79.5 | 80.9 / 79.0 | −0.4 ± 3.2 |
| Points NO, 90c+ | 560 | 93.3 / 93.3 | 93.5 / 91.0 | −2.5 ± 1.9 |
| Points NO, 35+ (the class BP-87 allows) | 83 | 86.3 / 83.9 | 86.9 / 73.1 | −11.4 ± 12.2 |
| Rebounds YES, 90c+ | 333 | 92.5 / 94.5 | 92.3 / 94.4 | +0.1 ± 2.7 |
| Rebounds NO, 90c+ | 528 | 94.1 / 95.5 | 93.7 / 94.2 | −0.9 ± 3.1 |
| All YES, 90c+ | 827 | 92.5 / 93.2 | 92.3 / 92.4 | −0.6 ± 1.9 |
| All NO, 90c+ | 2,237 | 93.8 / 92.0 | 93.7 / 94.3 | +2.3 ± 1.2 |

Nothing for protected floors. Points NO legs lean the wrong way. The pooled NO row (z = 1.9) comes from assists and threes legs, where blocking has no mechanism and where BP-59 already refuses threes NO at 80c or more; with ten classes examined it is within chance. This panel has no `*PROT` tickers, so protected legs were not tested directly.

### 8.4 Combo multiplier efficiency

No leg class is re-priced, so no multiplier changes. The only path by which this topic could have mattered is leg selection, and §7 and §8.2 give no stable selection rule.

## 9. What to build: shadow only

### 9.1 S2 — block tilt on the shots pmf (log only)

For every NHL skater on a slate, log the production shots pmf, the tilt factor F and the tilted probabilities at strength 1. Do not use them in any slip.

Promote into the Dabble probability engine only if all of these hold on forward data collected after 2026-12-27:

1. At least 5,000 forward production shots legs in the 10–40% YES band across at least 30 dates, and at least 300 graded Dabble shots legs.
2. Tilted Brier below production with a date-clustered z of −2 or lower on the first set, and not worse on the second.
3. The high-minus-low tercile gap keeps its sign in at least three of four consecutive two-week blocks.
4. The gain remains with the shots-allowed tercile held fixed.
5. Strength stays at 1. No refitting.

### 9.2 S1 — leaky low-block opponent (log only)

Flag a Kalshi NHL points NO leg at an ask of 90c or more when the opponent's block index is below 0.981 and its shots-allowed index is at least 1.020. Log it and place as normal.

Promote to a pre-bet rule only if, on forward data:

1. At least 360 flagged legs over at least 30 dates. That is the count needed to see a 4-point deficit at two game-clustered standard errors, given the clustering seen here. At 159 flagged legs in 14 dates this takes about 32 slate dates.
2. Flagged legs under-hit the ask by 4 points or more with a game-clustered z of −2 or lower, and unflagged legs do not under-hit.
3. Dropping any single opponent team leaves the sign unchanged.
4. The flag beats the simpler "high shots allowed" flag and CLA-120's expected-goals-against label on the same legs. If it does not, retire S1 and keep whichever of those wins.

If promoted, the action is to **switch to a player in a different game**. It must not move the same player to a tighter rung, and it must not remove Protected Picks or `*PROT`.

### 9.3 Shadow-output schema

One row per team-game, written to a new file such as `data/shadow/nhl_opp_block/<slate_date>.jsonl`. Nothing in production reads it.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla150_opp_block_v1` |
| `asof_date` | date | Slate date; only earlier dates feed the state |
| `game_id`, `team`, `opponent` | int, string, string | `opponent` is the defence being described |
| `status` | string | `ok` or `insufficient_games` (under 10) |
| `n`, `blocks`, `att_faced` | int | Raw sums, so the index can be rebuilt |
| `league_block_share` | float | As-of league rate |
| `opp_block_idx` | float | §4.2 |
| `opp_sog_allowed_idx` | float | Control |
| `block_label` | string | `low_block` (< 0.981), `mid`, `high_block` (≥ 1.027) |
| `leaky_low_block` | bool | S1 |
| `sog_tilt_F`, `sog_tilt_D` | float | Tilt factor for forwards and defencemen |
| `action` | string | Always `log_only` |

Six fields to copy onto each NHL leg in the pre-bet audit and the post-mortem: `opp_block_idx`, `opp_sog_allowed_idx`, `block_label`, `leaky_low_block`, `sog_tilt_F` (or `_D`), and for shots legs `p_tilted`. The post-mortem should count misses by `block_label` and by `leaky_low_block` each week, which is all the promotion tests above need.

### 9.4 Pseudocode

```
state = empty
for game in finished_games sorted by (date, id):
    if game.date < slate_date:                      # strictly earlier dates
        for defence, shooters in ((home, away_shots), (away, home_shots)):
            state[defence].n         += 1
            state[defence].att_faced += shooters.sog + shooters.missed + shooters.blocked + shooters.teammate_blocked
            state[defence].blocks    += shooters.blocked          # opponent blocks only
            state[defence].sog_faced += shooters.sog
            league += the same four sums

for team, opponent in slate:
    if state[opponent].n < 10: write status = insufficient_games; continue
    b_lg = league.blocks / league.att_faced
    idx  = ((state[opponent].blocks + 600 * b_lg) / (state[opponent].att_faced + 600)) / b_lg
    sfa  = ((state[opponent].sog_faced + 10 * s_lg) / (state[opponent].n + 10)) / s_lg
    write row (idx, sfa, label, leaky_low_block = idx < 0.981 and sfa >= 1.020, tilt factors, action = log_only)
```

Prototype: `CLA-150_scripts/cla150_opp_block_shadow.py` (`--selftest` checks the teammate-block rule, the shootout rule, the no-same-date rule and the tilt). It was not run here.

## 10. What I am unsure about

- **One season and 14 real-leg dates.** Every real-leg statement rests on Dec 3–21. The fade in §7 could itself be noise; that is why S1 is logged and not discarded.
- **The model-side lean in §6.2 is real in sign but may not be worth having.** It is about 2% of expected shots. A Dabble shots leg at 65% moves by roughly one point.
- **The Dabble sample is small and selected.** Legs were chosen by a model, so the comparison is not a clean test of the feature.
- **Shrinkage constants were not tuned.** The slope of 0.74 suggests about 800 pseudo-attempts would calibrate the index better. I left 600 to stay comparable with CLA-068; it would not change a verdict.
- **Team-level clustering.** Blocking is a team trait with 32 units. Date-clustered errors on model-side cells are probably somewhat too small.
- **Production line references** are to the files as read at 11:52 PM PT on Dec 26: `models/v2/nhl/v3_features.py` (121 lines; the shots-allowed term is at line 53 and there is no block term), `research/live_snipe/preplacement_gate.py` (4,060 lines), `research/live_snipe/tail_total_boosters.py` (1,281 lines, no block term). Other agents edit these files during the day.

## Appendix A. Build programs

Run from the repo root. `S/` is `research/claude_architect/reports/CLA-150_scripts/`. Analysis passes are described in `S/README.md`; their outputs are the `res_*` files.

**A1. `tg150.jsonl`**

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '.homeTeam.id as $hid | (.rosterSpots | reduce .[] as $r ({}; .[($r.playerId|tostring)] = {t: (if $r.teamId == $hid then "h" else "a" end), pos: (if $r.positionCode == "D" then "D" elif $r.positionCode == "G" then "G" else "F" end)})) as $R | [.plays[] | select(.periodDescriptor.periodType != "SO")] as $pl | def st($side; $c): (if $side == "h" then {og: $c[3:4], os: ($c[2:3]|tonumber), xg: $c[0:1], xs: ($c[1:2]|tonumber)} else {og: $c[0:1], os: ($c[1:2]|tonumber), xg: $c[3:4], xs: ($c[2:3]|tonumber)} end) | if .xg == "0" or .og == "0" then "ot" elif .os > .xs then "pp" elif .os < .xs then "sh" else "ev" end; def inc($sd; $k): .[$sd][$k] = ((.[$sd][$k] // 0) + 1); (reduce $pl[] as $e ({hs: 0, as: 0, unk: 0, h: {}, a: {}}; ($e.details // {}) as $d | if ($e.typeDescKey == "shot-on-goal" or $e.typeDescKey == "missed-shot" or $e.typeDescKey == "blocked-shot" or $e.typeDescKey == "goal") then ((($d.shootingPlayerId // $d.scoringPlayerId // 0) | tostring)) as $k | ($R[$k]) as $r | if $r == null then (.unk += 1) else ($r.t) as $sd | st($sd; ($e.situationCode // "1551")) as $s | (if $e.typeDescKey == "blocked-shot" then (if ($d.reason // "blocked") == "teammate-blocked" then "tb" else "b" end) elif $e.typeDescKey == "missed-shot" then "m" else "s" end) as $ty | (if $sd == "h" then (.hs - .as) else (.as - .hs) end) as $df | (if $df > 0 then "L" elif $df < 0 then "R" else "T" end) as $ss | inc($sd; $s + "_" + $ty) | inc($sd; $r.pos + "_" + $ty) | (if $s == "ev" then inc($sd; "ev" + $ss + "_" + $ty) else . end) | (if $e.periodDescriptor.number <= 2 then inc($sd; "p12_" + $ty) else . end) | (if $e.typeDescKey == "goal" then (if $sd == "h" then .hs += 1 else .as += 1 end) else . end) end else . end)) as $S | {gid: .id, d: .gameDate, h: .homeTeam.abbrev, a: .awayTeam.abbrev, hg: .homeTeam.score, ag: .awayTeam.score, v: .venue.default, unk: $S.unk, H: $S.h, A: $S.a}' > S/tg150.jsonl
```

**A2. `gf150.jsonl`** (one chronological pass; a game enters the state only when the pass reaches a later date)

```
jq -c -n 'def g($o; $k): ($o[$k] // 0); def side($o): {s: (g($o;"ev_s")+g($o;"pp_s")+g($o;"sh_s")+g($o;"ot_s")), m: (g($o;"ev_m")+g($o;"pp_m")+g($o;"sh_m")+g($o;"ot_m")), b: (g($o;"ev_b")+g($o;"pp_b")+g($o;"sh_b")+g($o;"ot_b")), tb: (g($o;"ev_tb")+g($o;"pp_tb")+g($o;"sh_tb")+g($o;"ot_tb")), ev_att: (g($o;"ev_s")+g($o;"ev_m")+g($o;"ev_b")+g($o;"ev_tb")), ev_b: g($o;"ev_b"), ev_s: g($o;"ev_s"), pp_att: (g($o;"pp_s")+g($o;"pp_m")+g($o;"pp_b")+g($o;"pp_tb")), pp_b: g($o;"pp_b"), D_att: (g($o;"D_s")+g($o;"D_m")+g($o;"D_b")+g($o;"D_tb")), D_b: g($o;"D_b"), F_att: (g($o;"F_s")+g($o;"F_m")+g($o;"F_b")+g($o;"F_tb")), F_b: g($o;"F_b"), T_att: (g($o;"evT_s")+g($o;"evT_m")+g($o;"evT_b")+g($o;"evT_tb")), T_b: g($o;"evT_b")} | .att = (.s + .m + .b + .tb); def upd($T; $x; $y; $rd; $gf; $ga): ($T // {n:0, af:0, bk:0, bk68:0, afe:0, bke:0, afp:0, bkp:0, afD:0, bkD:0, afF:0, bkF:0, afT:0, bkT:0, afr:0, bkr:0, nr:0, sf:0, mf:0, oa:0, ob:0, os:0, gf:0, ga:0, L:[]}) | .n += 1 | .af += $x.att | .bk += $x.b | .bk68 += ($x.b + $x.tb) | .afe += $x.ev_att | .bke += $x.ev_b | .afp += $x.pp_att | .bkp += $x.pp_b | .afD += $x.D_att | .bkD += $x.D_b | .afF += $x.F_att | .bkF += $x.F_b | .afT += $x.T_att | .bkT += $x.T_b | (if $rd then (.afr += $x.att | .bkr += $x.b | .nr += 1) else . end) | .sf += $x.s | .mf += $x.m | .oa += $y.att | .ob += $y.b | .os += $y.s | .gf += $gf | .ga += $ga | .L = ((.L + [[$x.att, $x.b, $x.s]]) | .[-10:]); def lgu($x; $rd): .tg += 1 | .af += $x.att | .bk += $x.b | .bk68 += ($x.b + $x.tb) | .afe += $x.ev_att | .bke += $x.ev_b | .afp += $x.pp_att | .bkp += $x.pp_b | .afD += $x.D_att | .bkD += $x.D_b | .afF += $x.F_att | .bkF += $x.F_b | .afT += $x.T_att | .bkT += $x.T_b | .sf += $x.s | (if $rd then (.afr += $x.att | .bkr += $x.b) else . end); def apply($p): side($p.H) as $xh | side($p.A) as $xa | .tm[$p.h] = upd(.tm[$p.h]; $xa; $xh; false; $p.hg; $p.ag) | .tm[$p.a] = upd(.tm[$p.a]; $xh; $xa; true; $p.ag; $p.hg) | .lg = (.lg | lgu($xh; true) | lgu($xa; false)); [inputs] | sort_by([.d, .gid]) | reduce .[] as $g ({date: null, pend: [], tm: {}, lg: {tg:0, af:0, bk:0, bk68:0, afe:0, bke:0, afp:0, bkp:0, afD:0, bkD:0, afF:0, bkF:0, afT:0, bkT:0, afr:0, bkr:0, sf:0}, out: []}; (if $g.d != .date then (reduce .pend[] as $p (.; apply($p)) | .pend = [] | .date = $g.d) else . end) | .out += [{gid: $g.gid, d: $g.d, h: $g.h, a: $g.a, hg: $g.hg, ag: $g.ag, v: $g.v, lg: .lg, H: (.tm[$g.h] // null), A: (.tm[$g.a] // null), RH: side($g.H), RA: side($g.A)}] | .pend += [$g]) | .out[]' S/tg150.jsonl > S/gf150.jsonl
```

In `gf150.jsonl`, `H` and `A` describe each team as a defence. A home shooter faces `A`; an away shooter faces `H`.
