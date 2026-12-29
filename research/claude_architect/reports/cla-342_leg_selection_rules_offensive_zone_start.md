# CLA-342 — Leg-selection rules: offensive-zone start % (catalog row NHL-09)

Written 2026-12-27 (PT) by Claude Architect, Worker 4. Research, specification and shadow prototype only. Nothing here places, sizes, vetoes or re-prices a live leg, and nothing changes until Blaine has seen it and said yes.

Evidence tags: **[V]** computed in this run from files on disk; **[P]** taken from an earlier brief (CLA-157, CLA-247, CLA-334, CLA-335, CLA-336) and not re-run; **[C]** arithmetic from stated inputs; **[POLICY]** a number that is a choice, not a measurement.

## 1. Summary

Offensive-zone start share (OZS) is an NHL-only statistic, so this brief is about NHL legs. The other five core sports are untouched.

1. **OZS still fails as an inclusion threshold, a veto and a price input.** CLA-157 (walk-forward) and CLA-247 (prototype, Dec 26 forward day) found that already. This run adds a pooled table of 699 real Kalshi points NO legs at 90c+ (Dec 3–26): low-tier forwards −4.4 ± 2.5 points against the ask, but −11.3 in Dec 3–9, −0.4 in Dec 10–21 and +1.2 on Dec 26. A new "recent deployment shift" feature (last 8 games against earlier games) is real as a measurement (r 0.25 with the next game's deployment) and sorts no leg class. [V]
2. **The one use that holds up is grouping.** The tier works as a line proxy. Forward teammates in the same tier have points residuals correlated 0.13–0.16; a high-tier and a low-tier forward on the same team 0.06; opponents 0.00. Same-tier beat cross-tier in 5 of 5 date blocks, and the correlation falls steadily as the index gap widens (0.139 under 0.03, 0.063 at 0.15+). Star forwards in one tier reach 0.36. [V]
3. **So the rule set uses OZS for dependence accounting only**: a deployment-group key (`team:FH`, `team:FM`, `team:FL`, `team:D`) for the pre-bet audit, exposure caps and post-mortems. It never moves a probability.
4. **Kalshi inventory decides most of the Kalshi side.** Kalshi lists 12 NHL series and no NHL `*PROT` series, so the standing rule (YES player props must be `*PROT`) bars every NHL YES player prop. NHL player NO legs are ceiling legs, which the standing orders also bar. What is left for NHL is game-level legs (puck line, team total, total, moneyline), where OZS has no skater to describe. [V]
5. **Game-level legs depend on each other in measurable ways** (600 games): team 2+ goals with the opponent's "not by 3+" leg moves together (phi +0.36, both miss 51 times against 19 expected); team 2+ goals with the same team's "not by 3+" leg is opposed (phi −0.23); a tail-total NO leg is near independent of a puck-line NO leg (+0.07). [V]
6. **One watch item, not a rule:** favourites whose team zone-share edge is +0.03 or more won 68.6% against a 61.7% Kalshi moneyline (+6.9 ± 3.5, 185 games) and their "+1.5" leg beat its ask by 6.6 ± 2.8. A walk-forward correction made Brier worse (0.2433 against 0.2377) and the lead is absent for favourites at 65c or more. [V]
7. **Today's tickets, pre-bet fields only:** 18 of 28 placed tickets carry NHL legs, all game-level, no rule flags inside any ticket. The exposure stage flags one thing: Islanders −2.5 NO sits on 14 tickets carrying $39.30 of the day's $80.88 (48.6%). No December 27 outcome was read. [V]

Nothing in this brief is promotable. Three forward tests are registered in section 10.

## 2. Scope, data and method

**Ran:** inline `jq` only (every `python3` form was refused in this runner). Three stage programs ran on real inputs: ticket rules (`cla342.ticket.v1`), day exposure (`cla342.exposure.v1`) and Dabble slip lint (`cla342.slip.v1`). **Did not run:** the Python port in the scripts folder.

**Not opened:** `master.db`, `pm.db`, `snapshots.db`, any SQLite file, any `-wal`/`-shm` file, the app on port 8787, any network source. No production file was edited, no bet or RFQ was made, nothing was committed.

| Input | Rows | Used for |
|---|---:|---|
| `CLA-157_scripts/pl157.jsonl`, `legs157.jsonl` | 12,861 player-games, 113,535 rung legs (Oct 21–Dec 22) | Pair dependence, deployment shift |
| `CLA-157_scripts/zs_idx.jsonl` | 21,600 skater-games | As-of index, per-game twin counts |
| `CLA-157_scripts/kl157.jsonl`, `CLA-247_scripts/kl247_dec26.jsonl` | 2,136 + 299 real `KXNHLPTS` legs | Tier table, concentration, real-leg pairs |
| `CLA-157_scripts/gm157.jsonl`, `ksp.jsonl` | 600 games, 435 with a Kalshi moneyline | Game-leg dependence, favourite edge |
| `CLA-157_scripts/dab157.jsonl` | 451 graded Dabble NHL legs | Dabble pairs |
| `CLA-247_scripts/shadow_nhl09_20261226/27.jsonl` | 491 / 323 feed rows | Stage input (index, tier, team edge, production rungs) |
| `CLA-335_scripts/tickets335.jsonl` | 67 receipt rows, Dec 26–27 | Stage input (pre-bet leg fields only) |
| `research/discovery/gb145_rfq_experiments/series_table.json` | Kalshi series table | Inventory |

**Timing and leakage.** The index for a game uses only games on strictly earlier dates (CLA-157 build). Tier cuts are fixed at −0.033 / +0.057, learned on player-games before Dec 3; applying them back to Oct 21 uses later information in the two cut values only, never in an outcome. Real Kalshi legs use the last tracker quote before the start time. Standard errors are date-clustered. Play-by-play on disk ends Dec 22, so feeds for Dec 26 and 27 carry `STALE_STATE` on teams that have played since.

**Holdout.** Results for games from December 27 onward are sealed. This run read ticket receipts for Dec 27 through pre-bet fields only (`t`, `side`, `sa`, `sb`, stake, target) and no settlement field.

**Looks taken in this brief:** eight families, about 175 cells (section 4.10). With that many cells, about nine would pass two standard errors by chance.

## 3. Definitions

- **Twin count:** after each five-on-five faceoff a skater is credited once if he is named in an event within 40 seconds and before the next faceoff. The faceoff zone is flipped to the skater's side. [P]
- **OZS index:** `n/(n+30) × (O/(O+D) − position mean) + 30/(n+30) × prior-season relative share`, as-of, where `n = O + D`. [P]
- **Tier:** forwards only: low below −0.033, high at +0.057 or more, mid between. Defencemen form their own class.
- **Deployment group:** `team:FL`, `team:FM`, `team:FH`, `team:D`; `team:U` when the feed has no usable row.
- **Team zone-share edge:** the team's as-of offensive-zone share of its end-zone faceoffs minus the opponent's (at least five prior games each; standard deviation 0.057). [P]
- **Deployment shift (new):** twin share over the skater's last 8 games (at least 30 credited faceoffs) minus his share over all earlier games (at least 40). "Up" is +0.10 or more, "down" is −0.10 or less.
- **Leg probability:** the Kalshi mid, `(ask + bid)/2`; for Dabble the production probability. OZS never changes either (`prob_delta = 0`).
- **Residual:** outcome minus production expectation: points minus the production mean, or a rung's 0/1 result minus its production probability.

## 4. Evidence

### 4.1 What can be bought [V]

The Kalshi series table lists 12 NHL series: `KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTOTAL`, `KXNHLTEAMTOTAL`, `KXNHLPTS`, `KXNHLGOAL`, `KXNHLAST`, `KXNHLFIRSTGOAL`, `KXNHL1P`, `KXNHL1PSPREAD`, `KXNHL1PTOTAL`, `KXNHLF10G`. It lists 18 `*PROT` series: ten NBA, eight NFL, none NHL. There is no shots-on-goal series (CLA-334 and CLA-336 found the same). [V]

Consequences under the standing orders:

- An NHL YES player prop cannot be Protected, so it cannot go on a ticket. No OZS reading changes that.
- An NHL player NO leg (points, goals or assists under a rung) is a ceiling leg. The standing orders bar those. Twelve Dec 26 tickets carried 21 such legs; today's tickets carry none.
- What remains is game-level legs. On Dec 27 the placed NHL legs are five puck-line NO legs and two team-total YES legs.

Dabble offers NHL shots, points and assists (standing orders; goals "less" excluded).

### 4.2 OZS as a floor threshold or veto: prior results [P]

| Leg class (production probabilities, Nov 8–Dec 22) | n | Claim | Hit | Gap |
|---|---:|---:|---:|---:|
| SOG floors 90%+, all | 783 | 92.8% | 92.7% | −0.0 ± 1.0 |
| SOG floors, high tier | 502 | 92.9% | 91.4% | −1.5 ± 1.2 |
| SOG floors, mid tier | 251 | 92.5% | 95.2% | +2.7 ± 1.3 |
| SOG floors, low tier | 30 | 92.0% | 93.3% | +1.3 ± 4.5 |
| Points NO ceilings, low / mid / high | 3,189 / 3,206 / 3,030 | 96.4 / 95.8 / 95.4% | 96.1 / 94.7 / 95.2% | −0.3 / −1.1 / −0.2 |

64% of production YES floors are already high-tier, and the high tier is the one cell below its claim. The catalog's hypothesis (more offensive-zone starts, safer floor) is not supported. Right-tail legs and star points floors were flat by tier in CLA-157. [P]

### 4.3 Real Kalshi points NO legs, 90c+, quote of 5c or less, Dec 3–26 [V]

This pass kept quotes exactly 5c wide (699 legs); CLA-247 and the rule stage treat an exact 5c quote as wide (688 legs). The W1 history on the stricter set is −4.3 ± 2.0 on 108 legs [P], so the reading does not change.

| Class | n | Ask | Hit | Gap vs ask | Dec 3–9 | Dec 10–21 | Dec 26 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Forward, low tier | 109 | 92.4 | 88.1 | −4.4 ± 2.5 | −11.3 ± 3.5 (42) | −0.4 ± 2.5 (51) | +1.2 (16) |
| Forward, mid tier | 182 | 92.4 | 90.1 | −2.3 ± 2.2 | −4.4 ± 3.9 (90) | −0.6 ± 2.2 (74) | +0.9 (18) |
| Forward, high tier | 213 | 92.1 | 94.4 | +2.3 ± 1.5 | +1.7 ± 3.0 (94) | +1.7 ± 2.0 (82) | +5.2 (37) |
| Defence | 195 | 93.3 | 94.9 | +1.6 ± 1.8 | −1.7 ± 3.1 (82) | +3.3 ± 2.3 (85) | +5.7 (28) |

699 legs over 15 dates. The low-tier shortfall is one week (Dec 3–9), the same week three other NHL features "explained". The high-tier forward cell is positive in all three periods but is 1.5 standard errors. Neither supports a rule. Dec 3–21 tiers come from the CLA-157 index and Dec 26 from the CLA-247 prototype index (97% tier agreement [P]).

Concentration: low-tier forwards are 109 of the 699 legs (15.6%), 2 to 17 per slate. The most on one team in one game was 3; the most legs of any tier on one team was 9.

### 4.4 Teammate dependence by deployment tier [V] — the new result

Correlation of residuals between two skaters in the same game, 12,861 player-games, date-clustered standard errors.

| Pair (same team) | Pairs | Points vs mean | Points 1+ rung | Points 2+ rung |
|---|---:|---:|---:|---:|
| Both high tier | 6,219 | 0.134 ± 0.019 | 0.085 ± 0.018 | 0.097 ± 0.016 |
| Both mid tier | 5,111 | 0.136 ± 0.022 | 0.111 ± 0.019 | 0.070 ± 0.017 |
| Both low tier | 4,429 | 0.155 ± 0.025 | 0.128 ± 0.019 | 0.088 ± 0.023 |
| High + mid | 10,289 | 0.106 ± 0.016 | 0.090 ± 0.012 | 0.072 ± 0.012 |
| Low + mid | 9,756 | 0.079 ± 0.016 | 0.082 ± 0.014 | 0.035 ± 0.011 |
| High + low | 10,450 | 0.058 ± 0.014 | 0.043 ± 0.012 | 0.019 ± 0.013 |
| Defenceman + forward (three classes) | 51,107 | 0.100 to 0.106 | 0.070 to 0.102 | 0.038 to 0.072 |
| Two defencemen | 10,846 | 0.035 ± 0.009 | 0.032 ± 0.010 | 0.012 ± 0.007 |
| **Opponents, all 10 classes** | 114,547 | −0.008 to +0.026 | −0.006 to +0.023 | −0.024 to +0.015 |

Robustness on the 46,254 forward-forward teammate pairs:

| Block | Same tier | High + low | Other cross-tier |
|---|---:|---:|---:|
| to Nov 7 | 0.119 ± 0.015 | 0.019 ± 0.022 | 0.074 ± 0.025 |
| Nov 8–21 | 0.165 ± 0.018 | 0.029 ± 0.022 | 0.098 ± 0.015 |
| Nov 22–Dec 5 | 0.132 ± 0.019 | 0.124 ± 0.026 | 0.111 ± 0.033 |
| Dec 6–14 | 0.150 ± 0.034 | 0.090 ± 0.041 | 0.097 ± 0.038 |
| Dec 15–22 | 0.145 ± 0.109 | −0.008 ± 0.054 | 0.090 ± 0.044 |

| Index gap between the two forwards | Pairs | Correlation |
|---|---:|---:|
| under 0.03 | 7,573 | 0.139 ± 0.016 |
| 0.03–0.06 | 7,034 | 0.117 ± 0.016 |
| 0.06–0.10 | 8,387 | 0.120 ± 0.014 |
| 0.10–0.15 | 7,891 | 0.106 ± 0.018 |
| 0.15 or more | 15,369 | 0.063 ± 0.014 |

Same tier is above high-plus-low in 5 of 5 blocks (one block by a hair), and the gap table is monotone apart from one step. Star forwards (both with a production points mean of 0.7 or more): 0.363 ± 0.057 in the same tier (901 pairs), 0.230 ± 0.046 across tiers (883).

**How much this moves a 90%+ ticket.** For pairs where both skaters' "under 2 points" leg sits at a production 90% or more:

| Pair | Pairs | Both win | Product of the two hit rates | Both miss | Both miss if independent | Correlation |
|---|---:|---:|---:|---:|---:|---:|
| Same tier | 6,621 | 90.18% | 89.78% | 45 | 13.9 | 0.081 ± 0.019 |
| Cross tier | 11,776 | 89.22% | 88.96% | 69 | 24.8 | 0.057 ± 0.012 |

At 90%+ the chance both win rises by only 0.3–0.4 points over independence, and the tier adds 0.02 ± 0.02 to the correlation. The visible effect is in the tail: teammates miss together about three times as often as independence implies, in either pairing. On real Kalshi legs the same structure shows at the team level (teammates' NO legs at 90c+, price-adjusted: 0.117 ± 0.038 on 1,136 pairs, 17 double misses; at 85c+ 0.127 ± 0.030 on 3,174, matching CLA-335's 0.13), but the per-tier split there is too thin to read (54 low-low pairs).

Reading: the tier is a usable line proxy. Dependence is large for near-even star legs and small for 90%+ legs, where it mainly decides whether two misses are one event or two.

**Relation to sibling briefs written the same afternoon [P].** CLA-338 measured points legs inside one projected first power-play unit at phi 0.18 (1+ point) and 0.16 (2+ points). CLA-340 measured same-team pairs who both carry power-play exposure at 0.17 and 0.21, against 0.08 and 0.05 for other teammates. Both are stronger than the tier's 0.09–0.13 on the same rungs, so the power-play unit is the better grouping key when a projected unit is available. The tier key needs no lineup page and covers every skater, which makes it the fallback and the even-strength complement (CLA-340 attributes about half of its extra dependence to even-strength linemates). The three briefs agree on direction: same-side teammate pairs hit together more often than the product, opposite-side pairs less, opponents are independent.

### 4.5 Recent deployment shift [V] — new feature, null

2,747 of 21,600 skater-games have enough faceoffs for a shift value (standard deviation 0.112; 19% up, 16% down). It predicts the coming game's deployment: realised share minus earlier share is +0.075 after an up shift, −0.084 after a down shift (r 0.251).

| Leg class | Down | Flat | Up |
|---|---:|---:|---:|
| Points right tail (YES, production 3–25%) | +0.7 ± 1.6 (403) | +2.7 ± 0.9 (1,435) | +1.6 ± 1.6 (452) |
| SOG right tail | −0.7 ± 2.0 (403) | +2.8 ± 0.9 (1,435) | −2.0 ± 1.5 (452) |
| Points NO ceiling | −0.2 ± 1.0 (390) | −1.5 ± 0.6 (1,392) | −1.1 ± 1.1 (429) |
| SOG NO ceiling | +2.1 ± 1.2 (375) | −0.9 ± 0.6 (1,355) | +1.5 ± 0.9 (418) |
| Points floor (1+, production 55%+) | +6.5 ± 4.3 (73) | +5.4 ± 2.5 (278) | +6.2 ± 3.9 (95) |
| SOG floor 90%+ | +5.3 ± 1.5 (62) | +1.0 ± 1.5 (204) | −2.0 ± 3.4 (80) |

Entries are hit rate minus production probability. A coach moving a skater toward offensive-zone starts does not raise his breakout rate (up is below flat on both right tails) and does not endanger NO ceilings. The one cell beyond three standard errors (SOG floors after a down shift, 61 of 62) is one of 18 and runs against the hypothesis. No rule.

### 4.6 Team zone-share edge and the favourite [V]

435 games with a Kalshi moneyline (Oct 23–Dec 22), folded onto the favourite. `ksp.jsonl` writes the favourite in Kalshi team codes (`SJ`, `LA`, `NJ`, `TB`). Without mapping them to league codes, home favourites from those four teams are folded onto the wrong side, and the negative-edge row reads −11.2 ± 6.6 on 66 games instead of the −0.8 ± 7.6 on 46 shown below. My first pass had that error.

| Favourite's edge | n | Moneyline | Won | Gap | "+1.5" leg ask | Leg gap vs ask |
|---|---:|---:|---:|---:|---:|---:|
| −0.03 or less | 46 | 55.2% | 54.3% | −0.8 ± 7.6 | 75.3c | −1.4 ± 7.0 |
| Flat | 204 | 57.8% | 55.9% | −2.0 ± 3.2 | 77.3c | −0.3 ± 3.0 |
| +0.03 or more | 185 | 61.7% | 68.6% | +6.9 ± 3.5 | 79.9c | +6.6 ± 2.8 |
| All | 435 | 59.2% | 61.1% | +1.9 ± 2.1 | 78.2c | +2.5 ± 2.0 |

Checks: both halves agree (+7.1 ± 4.6 to Nov 30, +6.8 ± 5.4 in December). Walk-forward, with each bucket's gap learned on earlier games and applied to 324 later ones: Brier 0.2433 against 0.2377 for the moneyline alone (worse by 0.006 ± 0.005); the positive bucket beat its moneyline in 2 of 4 blocks (55.6 vs 61.0, 76.3 vs 61.0, 80.8 vs 63.0, 54.5 vs 62.3). Among favourites at 65c or more with a positive edge (59 games) the gap is −3.1 ± 6.6 and the "+1.5" leg −4.8 ± 5.6. The "+1.5" ask is the study file's NO ask on the underdog −1.5 line; I did not verify its quote time.

By team (870 team-games), measured against the rate of the team's moneyline band: "scores 2+" −4.5 ± 3.6 with a negative edge, +2.2 ± 2.1 with a positive one; "wins by 3+" −2.8 ± 2.2 and +3.1 ± 3.0. CLA-157 found the same with a regression (edge coefficients under two standard errors once the moneyline is in) and that end-zone faceoff volume does not sort tail totals. [P]

Reading: a team-strength echo the moneyline mostly prices, strongest where prices are near even and absent on the 65c+ favourites a ticket would actually use. Watch W3, log only.

### 4.7 Same-game dependence among game-level legs [V]

600 games. Base rates: total 9 or fewer 92.3%, 8 or fewer 81.7%; home team 2+ goals 83.0%; home team does not win by 3+ 79.3%.

| Pair in one game | Both hit | Product | Phi | Both miss | Expected if independent | Type |
|---|---:|---:|---:|---:|---:|---|
| Team 2+ YES and the opponent's "not by 3+" | 72.5% | 67.2% | +0.36 | 51 | 19.4 | ALIGNED |
| Team 2+ YES and the same team's "not by 3+" | 62.3% | 65.8% | −0.23 | 0 | 21.1 | OPPOSED |
| Team 2+ YES and total 9 or fewer | 75.3% | 76.6% | −0.13 | 0 | 7.8 | OPPOSED |
| Home 2+ YES and away 2+ YES | 66.3% | 67.8% | −0.10 | 10 | 18.7 | OPPOSED_MILD |
| "Not by 3+" and total 9 or fewer | 74.0% | 73.3% | +0.07 | 14 | 9.5 | NEUTRAL |
| "Not by 3+" and total 8 or fewer | 65.5% | 64.8% | +0.05 | 27 | 22.7 | NEUTRAL |

These are unconditional rates, not price-adjusted ones; no pre-game price history for these lines is on disk.

CLA-339 built the same table independently on 611 games and three earlier seasons [P], and the four shared rows agree: +5.9 (here +5.3), −3.5 (−3.5), −1.4 (−1.3), −1.5 (−1.5), joint minus product in points. It adds two pairings this brief did not measure: two puck-line NO legs on opposite teams in one game, −4.0 (OPPOSED: the two failure events exclude each other), and a team over 5.5 NO with the game's Over 9.5 NO, +3.5 (ALIGNED, near duplicates). The stage in section 7 still types those two as `UNMEASURED`; version 1.1 should add them.

### 4.8 Dabble [P] and [V]

By tier, 359 graded legs over 25 dates [P]: "less" 72.7% low (55), 76.9% mid (108), 69.0% high (116); "more" 40% low (5), 63.2% mid (19), 67.9% high (56). No tier is a reason to add or drop a leg.

Same-team scoring-leg pairs on graded slips [V]: same-side "less" 63.9% both hit against a 61.9% product (61 pairs, 17 dates); same-side "more" 46.7% against 36.0% (15 pairs, 4 dates); opposed sides 11.1% against 19.8% (9 pairs, 3 dates). The direction matches section 4.4; the counts are too small to stand alone.

### 4.9 December 26, the graded day [V]

Seventeen placed tickets ($84.76) held NHL legs. Twelve held 21 player NO legs (12 high-tier forwards, 4 mid, 3 low, 2 defencemen), every one joined to the feed; all 21 won [P]. No two sat in one deployment group on one ticket. The three low-tier legs (Minten, Staal, Backlund) carried the W1 watch. Five late tickets held game-level legs: two contained an OPPOSED pair (Los Angeles 2+ YES with Los Angeles −2.5 NO; San Jose 2+ YES with the game's total NO), four a quote 5c wide or more, four a leg under 85c. Of 31 same-game pairs, 22 were of types this brief has not measured (section 11).

### 4.10 Ledger of looks

| Family | Cells | Outcome |
|---|---:|---|
| A teammate / opponent correlation by tier pair | 60 | Tier is a line proxy; adopted for grouping only |
| A2 blocks, index gap, stars, NO-90 pairs | 19 | Supports A; small at 90%+ |
| B real NO legs by tier and period; real pairs | 38 | No veto; W1 and a high-tier lean logged |
| C favourite by team edge | 17 | W3 logged; fails walk-forward Brier |
| D deployment shift | 18 | Null |
| E game-leg pairs | 6 | Pair-type table |
| F team legs by edge | 12 | Null |
| G Dabble pairs | 5 | Too small |

Earlier NHL-09 briefs took about 60 further looks (CLA-157) and 12 (CLA-247).

## 5. Rule set `cla342.v1`

### 5.1 The topic: offensive-zone start share

| Rule | Text | Basis |
|---|---|---|
| Z1 | **No OZS pricing.** Leg probability is the Kalshi mid, or the production probability on Dabble. `prob_delta = 0` always | 4.2, 4.3; CLA-157 5.7 |
| Z2 | **No OZS inclusion threshold.** "High tier" does not qualify a floor, and no index value moves a leg across the 85% or 90% bar | 4.2: high-tier floors −1.5 ± 1.2 |
| Z3 | **No OZS veto.** A low index does not remove a leg. W1 is a logged watch | 4.3: one week |
| Z4 | **No deployment-shift trigger** for breakouts, floors or ceilings | 4.5 |
| Z5 | **No side selection from team zone-share edge.** W3 is a logged watch | 4.6 |
| Z6 | **Deployment group is the fallback dependence key.** Every NHL skater leg carries `team:FL`, `team:FM`, `team:FH` or `team:D`. The audit, the exposure ledger and the post-mortem treat legs in one group as one cluster. Where a projected first power-play unit is known (CLA-338 feed), two skaters on that unit are one cluster whatever their tiers | 4.4 |
| Z7 | **Data quality never blocks.** A skater with no usable feed row gets `team:U` and is treated as a group of his own; `STALE_STATE` and `THIN` are printed on the audit row | Feed after Dec 22 is stale |

### 5.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

| Rule | Text | Kind |
|---|---|---|
| K1 | **Protected Picks on for every ticket; no NHL YES player prop.** No NHL `*PROT` series exists, so every NHL YES player leg is `BLOCK_YES_NOT_PROT`. If Kalshi lists one, it is a new category: single-contract paper test, then Blaine's decision | Standing order |
| K2 | **No NHL player NO leg.** Points, goals and assists NO legs are ceiling legs: `BLOCK_PLAYER_NO_CEILING`. The stage still records what the leg would be if the class reopened (`ELIGIBLE` needs ask 90c+ and a quote under 5c) | Standing order |
| K3 | **No OPPOSED pair on one ticket**: team 2+ YES with the same team's "not by 3+" NO; team 2+ YES with a total NO-over in that game; a skater NO leg with his own team's 2+ YES; a "more" and a "less" style pair on teammates | Proposed veto; 4.7, CLA-335 |
| K4 | **Tail-total boosters.** A NO-over booster may share a game with a puck-line NO leg (phi +0.07) but not with a team-total YES leg (K3). One booster per game. Zone-start volume or edge never adds, removes or re-prices one | 4.7; CLA-157 8.2 |
| K5 | **Capped rung: switch player, and switch group.** If the safer rung on a skater is at its cap, take another skater from a different deployment group and preferably another game. Never the tighter rung on the same skater | Standing order + Z6 |
| K6 | **Quote and floor.** NHL leg ask at or above the floor Blaine sets for the wave (85c or 90c) and quote under 5c; otherwise `L7` / `L6` | Prior briefs (quote-width trap) |
| K7 | **Right tails.** No OZS or shift boost for breakout legs | 4.5; CLA-157 5.4 |
| K8 | **ALIGNED pairs are allowed inside a ticket and counted as one cluster** in the audit and in dollars (5.5) | 4.4, 4.7 |

### 5.3 Dabble 16-leg slips

| Rule | Text | Kind |
|---|---|---|
| D1 | Exactly 16 legs. The lint never adds or drops a leg to reach the count | Standing order |
| D2 | One leg per skater | Standing rule |
| D3 | **No opposed scoring pair on one team** (a "more" on one skater with a "less" on a teammate, points / assists / goals). At star probabilities the pair loses 4 or more points of joint chance | Proposed veto; 4.4 |
| D4 | **Same-group stack is allowed and flagged.** Two same-side scoring legs in one deployment group count as one cluster; the lint prints a pair-adjusted all-hit chance beside the plain product | Info |
| D5 | At most two scoring legs from one team on a slip | [POLICY] |
| D6 | **OZS is never a reason** to include, exclude or rank a leg. Thresholds stay on the production probability and the existing SOG rules (CLA-334, CLA-336) | Z1–Z3 |
| D7 | Shots-on-goal legs are treated as independent of scoring legs and of each other (teammates 0.008 to 0.03) | [P] |

Why D3 and D4 point in opposite directions: Dabble's 16-pick table pays 10,000x at zero misses, 250x at one, 20x at two, 8x at three, 3x at four, 1x at five. Positive dependence raises the chance of zero misses and of several misses together; negative dependence lowers the chance of zero misses. For the stated goal (all 16), aligned stacks help a little and opposed pairs hurt.

### 5.4 Vetoes

Hard today (standing orders): K1, K2, D1, D2. Proposed, awaiting Blaine: K3, D3, D5. There is **no OZS veto**.

### 5.5 Exposure caps in dollars [POLICY]

- **E1, one leg:** no single NHL leg on tickets carrying more than 25% of the day's Kalshi dollars. On $80.88 that is $20.22, about eight tickets at $2.45.
- **E2, one game:** all legs from one NHL game on at most 50% of the day's dollars. ALIGNED legs from one game on different tickets count toward the same game.
- **E3, one deployment group** (only if skater legs return): at most 12.5% of the day's dollars, half of E1, because a group's legs miss together about three times as often as chance.
- **Dabble:** one skater on at most 25% of the day's Dabble dollars and one team's scoring legs on at most 50%. With eight $5 slips ($40): $10 and $20.

### 5.6 Shadow watches (logged, never act)

| Watch | Definition | History | Latest |
|---|---|---|---|
| W1 `LOW_OZS_FWD_NO` | Points NO, ask 90c+, quote under 5c, low-tier forward | −4.4 ± 2.5 on 109 | Dec 26: 15 of 16 |
| W2 `HIGH_OZS_FWD_NO` | Same leg, high-tier forward | +2.3 ± 1.5 on 213 | Dec 26: 36 of 37 |
| W3 `EDGE_SIDE` | Game-level leg whose needed side has a team zone-share edge of ±0.03 or more: `WITH_EDGE` / `AGAINST_EDGE` | Favourite +6.9 ± 3.5; fails walk-forward | Dec 27: 2 legs with, 2 against, 3 flat |
| W4 `SHIFT_UP` | Deployment shift +0.10 or more | Null on six leg classes | Not in the feed yet |

### 5.7 Combo multiplier efficiency

OZS changes no leg probability, so it changes no fair multiple. Three arithmetic points: [C]

- A leg at a 90c mid multiplies the ticket's chance by 0.90. Reaching 100x, 250x, 500x and 1000x from 90c legs alone takes 44, 53, 59 and 66 legs, with 4.4 to 6.6 expected misses.
- An OPPOSED pair wastes multiple: Los Angeles 2+ YES with Los Angeles −2.5 NO has a historical joint rate of 62.3% against a 65.8% product, about 5% off the ticket's true chance for no extra payout.
- An ALIGNED pair (team 2+ YES with the opponent's "not by 3+") has a joint rate of 72.5% against a 67.2% product. That helps one ticket only if the maker does not charge for it, and it doubles the dollars riding on one game event.

## 6. Worked examples (pre-game information only; no December 27 outcome is known here)

**6.1 A high-tier star floor: Jack Hughes.** Index +0.161 (high), feed status `STALE_STATE`. Production: 1+ point 0.695, 1+ shot on goal 0.953. Kalshi: a `KXNHLPTS` YES leg is `BLOCK_YES_NOT_PROT`; the high tier does not rescue it (Z2). Dabble: "more 0.5 points" at 0.695 is not a 90% leg, and high-tier "more" legs have hit 67.9% (56 legs).

**6.2 A low-tier NO leg: Casey Cizikas.** Index −0.142 (low). Production "under 2 points" 0.983. Kalshi: `BLOCK_PLAYER_NO_CEILING`. If the class reopened and the ask were 90c+ on a tight quote, W1 would be printed and nothing else would happen (Z3): the −4.4 point history is −0.4 and +1.2 in the two most recent periods.

**6.3 A capped rung (Dabble).** Hughes "more 0.5 points" (0.695) is at its $10 skater cap. The next slip does not take Hughes "more 1.5 points" (0.333). It takes a different skater in a different group and game, for example Cutter Gauthier (0.624, `ANA:FH`). It does not take Luke Hughes (0.606, `NJD:D`) if the aim is a separate risk: he shares the New Jersey cluster (defenceman-forward correlation 0.10).

**6.4 Today's Kalshi tickets (stage output).** 28 placed tickets, $80.88; 18 carry NHL legs ($49.18). Seven distinct NHL legs:

| Leg | Ask / bid | Tickets | Dollars | Share of day | Team edge | W3 |
|---|---|---:|---:|---:|---:|---|
| Islanders −2.5 NO | 90 / 89 | 14 | $39.30 | 48.6% | +0.021 | flat |
| Montreal −2.5 NO | 85 / 84 | 6 | $14.71 | 18.2% | +0.007 | flat |
| Anaheim −2.5 NO | 87 / 86 | 5 | $12.31 | 15.2% | +0.048 | against |
| Columbus −2.5 NO | 89 / 88 | 5 | $12.31 | 15.2% | −0.023 | flat |
| Boston −2.5 NO | 89 / 87 | 5 | $12.29 | 15.2% | −0.035 | with |
| New Jersey 2+ YES | 90 / 89 | 4 | $9.79 | 12.1% | +0.035 | with |
| Colorado 2+ YES | 91 / 88 | 4 | $9.79 | 12.1% | −0.048 | against |

The table is by receipt date. One ticket placed late on Dec 26 (`D26LATE_BIG_PROT_5`, $4.98) also holds the Islanders, Boston and Columbus legs, so by game date the Islanders leg carries $44.28.

No ticket holds two legs from one game, so no pair flag fires inside a ticket; NHL expected misses per ticket run from 0.105 to 0.625. The only flag is E1 on the Islanders leg. The two "against" watches are log entries: section 4.6 gives no reason to act on them.

**6.5 One game, two tickets.** New Jersey 2+ YES (4 tickets, $9.79) and Boston −2.5 NO (5 tickets, $12.29) are on different tickets but are an ALIGNED pair: both lose if Boston wins big and holds New Jersey to a goal or none. Boston at New Jersey therefore carries $22.09, 27.3% of the day. Colorado at Anaheim is the same shape ($22.10). Under E2 both pass.

**6.6 An opposed pair (Dec 26).** `D26LATE_PROT_500X` held Los Angeles 2+ YES and Los Angeles −2.5 NO. K3 would have asked for one of them to be replaced by a leg from another game.

**6.7 Slip lint, pass and fail** (illustrative lines; the Dabble board was not read). `slip_example_A.json`: six NHL legs from six deployment groups and ten 0.90 placeholders. Result `PASS`, plain all-hit chance 0.0365, pair-adjusted the same, info flag `D7_STALE_STATE`. `slip_example_B.json`: Jack and Luke Hughes "more", Nico Hischier "less 1.5", three Anaheim high-tier forwards "more", a second Jack Hughes leg, an unknown skater, seven placeholders. Result `FAIL` with `D1_NOT_16_LEGS`, `D2_SECOND_LEG_SAME_SKATER`, `D3_OPPOSED_SCORING_PAIR`, `D5_TEAM_SCORING_LEGS_OVER_2`; info `D4_GROUP_STACK`, `D6_NO_OZS_ROW`. The Hughes–Hischier pair falls from 0.537 to 0.493 joint; the three Anaheim star pairs rise from 0.34–0.38 to 0.43–0.47.

**6.8 Post-mortem of a double miss.** Two missed NO legs on teammates in one deployment group are logged as one `GROUP_DOUBLE_MISS` event. History says teammates' 90%+ legs miss together about three times as often as chance, so the second miss is weak evidence against either leg's price.

## 7. Prototype

Stages that ran (bodies in the scripts folder; each is one line pasted inline):

| Stage | File | Input | Output |
|---|---|---|---|
| RT | `stage_rt_ticket_rules.jq` | CLA-247 feed rows, then ticket rows `{tag, d, stake, tgt, n, pp, legs[{t, side, sa, sb}]}` | `cla342.ticket.v1`, one row per ticket |
| E | `stage_e_exposure.jq` | RT rows of one slate | `cla342.exposure.v1`, one object |
| D | `stage_d_sliplint.jq` | Feed rows, then slip rows `{slip_id, legs[{player, sport, team, stat, side, line, p}]}` | `cla342.slip.v1`, one row per slip |

**Fixed variants.** A packaging pass tested RT and E on fixtures built to trip every flag and wrote `stage_rt_ticket_rules_fixed.jq` and `stage_e_exposure_fixed.jq`. Those are the reference versions; the folder's `README.md` lists eleven defects in the first versions. The ones that matter in use: Kalshi tokens drop accented letters, so 5 of 299 Dec 26 tracker tickers miss the feed; a shared initial-plus-surname key on one team resolves to one skater silently; first-period series were typed as full-game legs; a null quote stopped the stage; team edge was looked up by team without checking the game; and `slate` is the receipt date, not the game date. I diffed original against fixed RT output on all 64 placed tickets of Dec 26–27: flags, verdicts, groups, pair types and expected misses are identical. The one change is the W3 label on three legs of `D26LATE_BIG_PROT_5`, whose games belonged to the next slate: the first stage looked up team edge by team alone and borrowed the edge from that team's Dec 26 game, and the fixed stage leaves W3 null when the leg's game is not in the feed. The fixed E output for Dec 27 has the same legs, dollars, shares and flags as the table in section 6.4 and adds `tickets_with_nhl` and `dollars_with_nhl`. Every number in this report is the same under either version.

Logic, in Python-style pseudocode:

```python
def classify(ticker):                      # KXNHLPTS-26DEC26CBJWSH-CBJAFANTILLI19-2
    series, game, token = ticker.split("-")[:3]
    cls = ("PLAYER" if re.search("PTS|GOAL|AST", series) else "MONEYLINE" if series == "KXNHLGAME"
           else "PUCK_LINE" if "SPREAD" in series else "TEAM_TOTAL" if series == "KXNHLTEAMTOTAL"
           else "TOTAL" if "TOTAL" in series else "OTHER")
    return cls, game, re.match("[A-Z]+", token)

def leg_row(leg, feed_by_key, edge_by_team):
    cls, game, sub = classify(leg.t)
    row = feed_by_key.get(sub) if cls == "PLAYER" else None      # key = Kalshi team + initial + surname
    team = kalshi_team(row.team) if row else (None if cls in ("PLAYER", "TOTAL") else sub)
    group = None if cls != "PLAYER" else (
        f"{team or 'UNK'}:U" if row is None or row.ozs_tercile is None
        else f"{team}:D" if row.pos_group == "D" else f"{team}:F{'LMH'[row.ozs_tercile]}")
    wide = leg.sa - leg.sb >= 0.0499
    verdict = ("BLOCK_YES_NOT_PROT" if cls == "PLAYER" and leg.side == "yes"
               else "BLOCK_PLAYER_NO_CEILING" if cls == "PLAYER"
               else "HOLD_WIDE_QUOTE" if wide else "OK_OZS_NEUTRAL")
    edge = edge_by_team.get(team)
    w3 = (None if edge is None or cls in ("PLAYER", "TOTAL", "OTHER") else "FLAT" if abs(edge) < 0.03
          else "WITH_EDGE" if (1 if leg.side == "yes" else -1) * (1 if edge > 0 else -1) > 0
          else "AGAINST_EDGE")
    return dict(cls=cls, game=game, team=team, grp=group, mid=(leg.sa + leg.sb) / 2, wide=wide,
                verdict=verdict, w3=w3, prob_delta=0, action="none")

PAIR = {("PL-", "TT+", "same"): "OPPOSED", ("PL-", "TT+", "diff"): "ALIGNED",
        ("TO-", "TT+", "na"): "OPPOSED",  ("PL-", "TO-", "na"): "NEUTRAL",
        ("TT+", "TT+", "diff"): "OPPOSED_MILD",
        ("P-", "TT+", "same"): "OPPOSED", ("P+", "TT+", "same"): "ALIGNED",
        ("P-", "TO-", "na"): "ALIGNED",   ("P+", "TO-", "na"): "OPPOSED",
        ("P-", "PL-", "same"): "ALIGNED", ("P+", "PL-", "same"): "OPPOSED"}   # else UNMEASURED
# skater-skater: other team -> CROSS_TEAM_NEUTRAL; opposite sides -> OPPOSED;
# same group -> ALIGNED_SAME_GROUP; else ALIGNED_SAME_TEAM

def pair_adjusted(pa, pb, rho):            # slip lint; rho signed, negative when the sides are opposed
    return pa * pb + rho * math.sqrt(pa * (1 - pa) * pb * (1 - pb))
# rho for scoring legs on one team: two defencemen 0.035; defenceman + forward 0.10;
# forwards in one group 0.14 (0.36 if both have P(1+ point) >= 0.50);
# forwards in different tiers 0.08 (0.23 for two stars). Shots legs and opponents: 0.
```

Ticket flags: `L1_YES_PLAYER_NOT_PROT`, `L2_PLAYER_NO_CEILING`, `L3_DEPLOYMENT_GROUP_STACK`, `L4_OPPOSED_PAIR`, `L5_TEAM_SKATER_LEGS_OVER_2`, `L6_WIDE_QUOTE`, `L7_NHL_LEG_BELOW_85`, `L8_PROTECTED_PICKS_OFF`. Exposure flags: `E1_LEG_OVER_25PCT_OF_DAY`, `E2_GAME_OVER_50PCT_OF_DAY`.

## 8. Shadow-output schema

`cla342.ticket.v1` (one row per ticket):

| Field | Type | Meaning |
|---|---|---|
| `slate`, `tag`, `stake`, `target_multiple`, `legs_total`, `protected_picks` | from the receipt | Stake in dollars |
| `nhl_legs`, `nhl_games` | int | NHL legs and distinct games on the ticket |
| `nhl_exp_miss`, `nhl_all_hit_product` | number | Sum of `1 − mid`; product of mids (independent reading) |
| `flags` | string[] | L1–L8 |
| `watches` | object | `w1`, `w3_against`, `w3_with` counts |
| `same_game_pairs` | `{a, b, gm, type}`[] | Pair types from the table in section 7 |
| `group_stacks`, `team_stacks` | object[] | Deployment groups with 2+ skater legs; teams with 3+ |
| `legs[]` | object[] | `t, ser, cl, side, ask, bid, mid, wide, gm, team, player, pos_group, ozs_idx, ozs_label, ozs_status, grp, team_edge, w1_low_ozs_fwd_no, w3, verdict, if_reopened, prob_delta (0), action ("none")` |
| `shadow_only` | true | |

`cla342.exposure.v1`: `slate, tickets, dollars, legs[{t, side, cl, gm, ask, team_edge, w3, tickets, dollars, share, flag}], games[{gm, tickets, dollars, share, flag}]`.

`cla342.slip.v1`: `slip_id, legs, nhl_legs, nhl_groups, exp_miss, all_hit_product, all_hit_pair_adjusted, verdict, hard_flags, info_flags, pairs[{a, b, kind, rho, joint_indep, joint_adj}], nhl_rows[{player, team, stat, side, line, p, grp, ozs_label, star, prob_delta}]`.

Consumers may print these rows beside a ticket or slip. They may not block, re-price, re-rank or resize from them until the matching item in section 10 passes and Blaine approves.

## 9. Pre-bet audit and post-mortem use

Pre-bet, per wave: (1) build the feed for the slate; (2) run RT on the candidate tickets and E on the wave plus tickets already placed that day; (3) print flags and the exposure table. L1 and L2 restate standing orders, so a ticket showing either should not exist. Everything else is advisory.

Post-mortem classes, added to the existing miss attribution:

| Class | When | Use |
|---|---|---|
| `GROUP_DOUBLE_MISS` | Two or more missed legs in one deployment group or one ALIGNED game pair | Counted as one event when scoring a ticket's misses against expectation |
| `OPPOSED_PAIR_LOSS` | A ticket lost exactly one leg of an OPPOSED pair | Counts for K3 |
| `W1_MISS`, `W3_AGAINST_MISS` | A watched leg missed | Feeds the forward tests; no attribution to OZS before they pass |
| `OZS_NOT_A_CAUSE` | Default | A miss is not attributed to zone starts |

## 10. Promotion criteria

General: forward t-stat of 3.0 or more on data dated after the rule was written down, every version counted in the multiple-testing ledger (section 4.10 plus the two earlier briefs), single-contract paper test before any ticket use, and Blaine's yes. Results from December 27 onward stay sealed until a test below is scored once.

| Test | Pre-registered statement | Sample needed | Pass |
|---|---|---|---|
| P1 grouping (Z6) | Forward teammates in one tier have a higher points-residual correlation than a high-plus-low pair | 3,000 new same-tier pairs, about 12 slate days | Difference positive with t ≥ 3.0. Passing only makes the audit grouping standard; it changes no bet |
| P2 opposed pairs (K3, D3) | An OPPOSED game-leg pair hits together less often than the product of its two pre-game mids | 150 new pairs with both quotes logged pre-game | Joint below product with t ≥ 3.0. Until then K3 is advisory |
| P3 favourite edge (W3) | Favourites with an edge of +0.03 or more beat the pre-game ask on the "+1.5" leg | 150 new games with a tight pre-game ask, about seven weeks | Gap positive, t ≥ 3.0, positive in both halves, and still positive for favourites at 60c or more. Then single-contract paper only |
| W1 (inherited from CLA-247) | Low-tier forward NO legs at 90c+ run below the ask | 200 new flagged tracker legs | Gap −3 or worse with t ≤ −3.0 |

Kill rules: drop P3 if the first 75 games show a gap under +2; drop W1 at 200 legs if the gap is inside ±2. The deployment-shift feature is closed; reopening it counts as a new look.

## 11. What was verified, what was not, and limits

Verified this run [V]: every table in sections 4.3–4.7, 4.9 and 6.4; the three stages on real inputs; the Kalshi series inventory.

Not verified or weak:

- One season, 62 days of production legs, 15 dates of real Kalshi legs. The dependence result is structural and well powered; everything on real legs is thin.
- The tier is a proxy. Shift charts and line combinations are not on disk, so "same tier" was not checked against actual linemates.
- Section 4.7 uses base rates. Whether a maker's price already reflects those dependencies is untested (CLA-335 found same-game legs cost price, not accuracy).
- The pair table covers 11 pairings. On Dec 26, 22 of 31 same-game pairs were unmeasured types (total YES, team-total NO, moneyline combinations). They are typed `UNMEASURED`, not safe.
- The slip lint multiplies pair ratios, which overstates the joint chance of a three-leg stack (example B: 0.0385 against a 0.0216 plain product). Read it as an upper bound; D5 fails such slips anyway.
- The "+1.5" ask in section 4.6 has no quote time I could check.
- The ticker-to-skater join keys on Kalshi team code, first initial and surname. It matched 21 of 21 placed legs on Dec 26, but the packaging pass found it misses 5 of 299 tracker tickers that day (accented names) and cannot separate two skaters who share a key. Unmatched skaters fall to a `:U` group; they are never blocked.
- Tickets are grouped by receipt date. A ticket placed late for the next day's games is counted on the wrong slate by the first stage; the fixed stage carries the game date.
- The feed is stale after Dec 22 for teams that have since played; tiers move slowly (the index pools a season), but team edge can drift.
- The Python port was not executed.

## 12. Files

All under `research/claude_architect/reports/CLA-342_scripts/`.

| File | Content |
|---|---|
| `stage_rt_ticket_rules.jq`, `stage_e_exposure.jq`, `stage_d_sliplint.jq` | Stage bodies as first run |
| `stage_rt_ticket_rules_fixed.jq`, `stage_e_exposure_fixed.jq` | Reference versions after the fixture pass |
| `shadow_cla342_tickets_20261226.jsonl`, `shadow_cla342_tickets_20261227.jsonl` (and `_fixed`) | RT output on the 36 and 28 placed tickets |
| `shadow_cla342_exposure_20261226.json`, `shadow_cla342_exposure_20261227.json` (and `_fixed`) | E output per slate |
| `tickets_in_20261226.jsonl`, `tickets_in_20261227.jsonl` | Stage inputs cut from the CLA-335 receipt extract |
| `slip_example_A.json`, `slip_example_B.json`, `sliplint_examples.jsonl` | Slip lint inputs and output |
| `res_A_pair_dependence.jsonl`, `res_A2_pair_robustness.json` | Section 4.4 |
| `res_B_real_legs.json` | Section 4.3 |
| `res_C_favourite_edge.json`, `res_F_team_legs_by_edge.json` | Section 4.6 |
| `res_D_deployment_shift.json` | Section 4.5 |
| `res_E_game_leg_dependence.json` | Section 4.7 |
| `res_G_dabble_pairs.json` | Section 4.8 |
| `pass_*.jq`, `analysis_passes_main.md` | The eight analysis programs (one file each) and a main-thread copy of passes A and A2 with the method notes |
| `README.md`, `tests/` | Run commands, defect list, fixtures and expected outputs for both stage versions |
| `cla342_rules.py`, `test_cla342_rules.py` | Python port of the fixed stages and its unit test. Never executed |
