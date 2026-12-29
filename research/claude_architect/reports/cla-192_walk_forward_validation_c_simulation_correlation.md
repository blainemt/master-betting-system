# CLA-192 — Walk-forward validation: C. Simulation & Correlation

Claude Architect, Worker 3 · 2026-12-27 PT · research and shadow specification only

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB. No other sport appears in any table. Nothing here places a bet, sends or accepts an RFQ, or touches production code. Standing rules are unchanged: Protected Picks stay enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung is replaced by a different player, never by a tighter rung.

---

## 1. Verdict

**Reject.** A game-script simulation layer does not raise the hit rate or improve the calibration of 90%+ legs, protected floors or NO ceilings, and it does not improve the joint probability of NBA same-game leg sets. For legs in different games, plain multiplication of price-anchored leg probabilities is already the correct simulation in every sport tested. Three narrow items go to shadow logging with $0 at risk.

| # | Item tested | Sample (out of sample) | Result | Verdict |
|---|---|---|---|---|
| 1 | Script-state simulation as a leg-level adjustment, NBA 90%+ legs | 1,110 placed legs, 90 games, 13 dates | Brier 0.07451 against 0.07407 at the ask (worse by 0.00044, SE 0.00022) | **Reject** |
| 2 | Same, protected YES floors at 90%+ | 121 legs, 12 games, 2 dates | Brier 0.10353 against 0.10329 for a plain class offset (worse by 0.00024, SE 0.00012) | **Reject** (thin sample) |
| 3 | Same, NO ceilings at 90%+ | 655 legs, 79 games, 12 dates | Brier 0.06792 against 0.06741 at the ask (worse by 0.00051, SE 0.00013) | **Reject** |
| 4 | Script-state mixture as the joint probability of NBA same-game leg sets | 608 unique ticket-game sets, 90 games, 13 dates | 311 wins; product of asks expected 317.2, mixture 317.8; Brier 0.20364 against 0.20362 | **Reject** |
| 5 | Cross-game dependence among tail-total boosters (one per game) | NFL 4,591 games, MLB 8,665, NHL 1,735, NBA 147, NCAAF 102 | Miss-count variance over independent variance: 0.91, 1.05, 1.01, 1.46 ± 1.02, 1.24 ± 1.06 | **Keep independence** |
| 6 | NHL same-team NO points ceilings, joint probability | 119 team-game sets, 9 dates | 76 wins; product of asks expected 68.6, mixture 74.9; Brier unchanged (SE 0.006) | **Shadow** |
| 7 | Dabble 16-leg slips, slip-factor simulation of the hit count | 43 slips after burn-in, 25 dates | Log score +0.057 per slip (SE 0.073) | **Shadow** |
| 8 | NBA YES floors at 90%+ on teams that are 8+ point underdogs | 112 tracked legs, 27 games | Hit 83.9% at a 92.3¢ ask (−8.4 points, SE 3.9); sign reverses before Dec 3 | **Shadow flag** |

Three facts carry the verdict:

1. **The realized game script does move leg outcomes, but only a little of it is knowable before tip.** NBA YES floors at 90%+ on points, rebounds and assists hit 81 of 100 when the player's team lost by 15 or more, against 92–93¢ asks. Yet the pregame blowout forecast from the closing spread scored no better than a constant (Brier 0.2032 against 0.1966 on 93 test games).
2. **The ceiling is low even with perfect foresight.** Margin, total and overtime states together explain about 0.5% of the outcome variance of 90%+ NBA legs. Everything shared inside a team-game explains about 5–6%, and that figure includes same-player ladders. Feeding the simulator the realized state did not improve 90%+ leg Brier (0.07466 against 0.07407).
3. **This agrees with the full simulator already on file.** FBQ-367 ran a possession and stint Monte Carlo (2,000 trajectories per game) on three NBA and four NHL seasons. It scored worse than the closing market on single props and worse than independence on same-game pairs in all eight cells, with 0 of 54 tests surviving multiplicity control.

---

## 2. What the topic is

The reference file `research/discovery/external_models_gap_audit_2026-12-23.md` gives section C two lines:

> Mostly covered (see table). Remaining: SaberSim-style possession sims that produce *joint* player stat distributions conditioned on game script for SGP/combo correlation — our copulas are outcome-level; FBQ-367 is the closest.

So the open claim is specific: a simulator that conditions every player's stat line on a shared game script should describe same-game dependence better than a fixed pair-correlation table, and should sharpen single-leg probabilities through blowout and overtime risk.

Prior work on disk, so this report does not repeat it:

| Study | What it did | Result |
|---|---|---|
| FBQ-367 (`research/freebuff_runs/fbq367_trackC_possession_stint_mc_sim.md`) | Possession and stint Monte Carlo, NBA and NHL, expanding folds | Single props: Brier worse than the close by 0.0088–0.0095 (NBA) and 0.0067–0.0123 (NHL). Same-game pairs: worse than independence by 0.0014–0.0179 in 8 of 8 cells |
| CLA-104 | Outcome-level pair-correlation overlay on 102,784 placed same-game pairs | Overlay did not beat the product of asks (pair Brier 0.1857 against 0.1855) |
| CLA-087 | Cross-game correlation on placed and tracked legs | −0.001 (SE 0.001); no slate factor |
| CLA-178 | Ticket replay, one in-band leg per game | 159 survivors against 158.6 expected at asks |

What was still untested, and is tested here:

- the simulator's own mechanism (dependence through shared script states), fitted and scored walk-forward on real Kalshi legs and real ticket leg sets;
- an upper bound on what any script model could add, using the realized script;
- whether cross-game tail boosters can be simulated as independent, using miss-count dispersion by slate in all sports with data;
- whether a correlated simulation describes Dabble 16-leg hit counts better than an independent one.

---

## 3. Data and method

### 3.1 Sources

All inputs are JSONL extracts saved by earlier briefs under `research/claude_architect/reports/`. No database and no parquet file was opened.

| Use | File | Content |
|---|---|---|
| Placed NBA legs | `CLA-104_scripts/legs_m.jsonl` | 4,776 unique settled NBA leg-sides from real tickets, Oct 21–Dec 25, with ask, outcome, `*PROT` flag, team side |
| NBA game script | `CLA-077_scripts/nba_games.jsonl` | 344 games: final score by period, DraftKings closing spread and total |
| Ticket leg sets | `CLA-104_scripts/blocks.jsonl` | 2,045 ticket-game leg sets with leg keys and joint outcome |
| Tracked NBA legs | `CLA-077_scripts/nba_legs.jsonl` | 11,638 Kalshi NBA prop legs (Dec 3–25) with last pre-tip ask, team line, margin, total |
| Tracked NHL legs | `CLA-077_scripts/nhl_legs.jsonl` | 2,162 graded `KXNHLPTS` legs with own-team and opponent goals |
| Placed legs, five sports | `CLA-178_scripts/wf_legs.jsonl` | 8,300 unique priced legs with game key and player unit |
| Tail-total tables | `CLA-084/085/086/083_scripts` walk-forward files | Out-of-fold tail probabilities for NHL, NBA, NFL, MLB, NCAAF |
| Dabble | `CLA-111_scripts/wf_slips.jsonl`, `wf_slips_tau.jsonl`, `wf_legs.jsonl` | 54 fully graded 16-leg slips, 962 graded unique legs |

Join of placed NBA legs to game results: 3,317 of 4,776 legs matched (185 of 252 game codes). The unmatched games have no ESPN summary on disk, mostly Dec 22–23.

MLB is out of season, so it has no placed or tracked legs; it appears only in the tail-total test (section 4.9). NCAAB and NCAAF have placed legs but no script join, so they appear only in the dispersion tests.

### 3.2 The simulator twin

A full possession simulator cannot be rebuilt in this runner (Python is refused; every pass is inline `jq`). FBQ-367 already tested the full version. This brief tests the part that is distinctive to a simulator and that can be isolated exactly: **legs are independent given the game script, and dependent only through it.**

Definitions:

- **Script state.** NBA: `OT` (overtime); `H15` (home wins by 15+); `A15` (away wins by 15+); `C` (anything else). Seen from a leg, `H15`/`A15` become `W15` (own team won by 15+) or `L15` (lost by 15+). NHL: own-team goals in five buckets (0–1, 2, 3, 4, 5+).
- **Pregame state probabilities.** Home margin is Normal with mean equal to minus the closing home spread and an SD estimated from earlier games only (prior 13.5 with 30 pseudo-games; it settled at 14.4). Overtime probability is the earlier-game rate with a 3-in-50 prior.
- **Tilt.** For each leg class and state, the mean of (outcome − ask) over legs on earlier dates whose game ended in that state, shrunk by 30 pseudo-legs.
- **Conditional leg probability.** Ask plus the state's tilt, minus the probability-weighted mean tilt, so the leg's marginal probability stays at the ask.
- **Mixture joint.** Sum over states of state probability times the product of conditional leg probabilities.
- **Script-sim marginal.** Ask plus the tilt weighted by this game's state probabilities. It is compared with a **class offset** (the same tilts weighted by the class's average state frequencies). The two differ only by the game's own pregame outlook, which isolates what the script adds.
- **Realized-state forecast.** The same as-of tilts applied to the state that actually happened. No real system can have this; it is the ceiling.

Leg classes: player legs by side, `*PROT` flag and stat family (scoring = points, PRA, threes; rebounds; assists; other); team and game legs by level and side.

### 3.3 Walk-forward split

Every forecast for a date uses only legs and games from earlier dates. The first 13 placed dates (Oct 21–Nov 14; 883 legs, 92 games) are burn-in. The test window is the 13 placed dates from Nov 15 to Dec 25 (2,434 legs, 93 games).

The closing spread is the last pregame line, which is later than some placement times. That favors the simulator, and it still fails.

### 3.4 Scoring

Hit rate, mean forecast, Brier score and sample sizes are reported for every cell. Standard errors of Brier differences are clustered by date (legs, sets) or by game (hit-rate gaps). With 13 test dates the clustered errors are themselves rough.

The **dispersion ratio D** used in sections 4.9 and 4.10 is the squared gap between actual and expected misses in a group, summed over groups, divided by the variance an independent simulation predicts. D near 1 means the independent simulation describes the group; D above 1 means legs fail together more than independence allows.

---

## 4. Results

### 4.1 Realized script and leg outcomes

Tracked Kalshi NBA legs asked at 90¢ or more, Dec 3–25, 88 games. Gap = hit rate − mean ask, in points; SE clustered by game.

| Leg type | Close game (C) | Own team won by 15+ | Own team lost by 15+ | Overtime (2 games) |
|---|---|---|---|---|
| NO points | 90.9% at 93.5¢, n 451 (−2.6, SE 1.4) | 91.2% at 93.2¢, n 91 (−2.0, SE 2.5) | 95.9% at 93.0¢, n 74 (+3.0, SE 2.1) | 83.3%, n 12 |
| NO rebounds | 91.7% at 94.0¢, n 455 (−2.3, SE 1.7) | 92.8% at 94.2¢, n 83 (−1.4, SE 3.1) | 97.1% at 94.1¢, n 70 (+3.0, SE 2.0) | 84.6%, n 13 |
| NO assists | 91.8% at 94.3¢, n 413 (−2.6, SE 1.2) | 94.7% at 94.3¢, n 76 (+0.5, SE 2.6) | 97.2% at 94.2¢, n 71 (+2.9, SE 1.8) | 92.3%, n 13 |
| NO threes | 94.2% at 93.6¢, n 553 (+0.6, SE 1.0) | 85.1% at 93.7¢, n 94 (−8.6, SE 3.5) | 96.6% at 93.7¢, n 89 (+3.0, SE 1.9) | 75.0%, n 20 |
| YES points | 89.2% at 91.9¢, n 111 (−2.8, SE 2.7) | 88.9% at 91.3¢, n 18 | 82.4% at 91.7¢, n 17 (−9.4, SE 8.5) | n 1 |
| YES rebounds | 93.8% at 92.4¢, n 273 (+1.4, SE 1.6) | 87.5% at 92.7¢, n 48 (−5.2, SE 4.7) | 82.0% at 92.3¢, n 50 (−10.3, SE 6.5) | 100%, n 8 |
| YES assists | 91.9% at 93.5¢, n 185 (−1.6, SE 1.9) | 92.6% at 94.1¢, n 27 | 78.8% at 93.1¢, n 33 (−14.3, SE 6.6) | 100%, n 6 |
| YES threes | 91.9% at 91.8¢, n 111 (+0.1, SE 2.7) | 95.5% at 91.6¢, n 22 | 100% at 91.6¢, n 16 | 60.0%, n 5 |

Reading:

- YES floors on points, rebounds and assists hit 81 of 100 when the player's team lost by 15+, against asks near 92¢.
- NO ceilings run about 3 points above their ask in the same state, in all four stats.
- NO threes ceilings run 8.6 points under their ask when the player's team won by 15+.
- Overtime rests on two games; no conclusion.

Protected YES floors on placed tickets (all asks, matched games, Oct 21–Dec 25):

| Family | Close game | Own team lost by 15+ | Own team won by 15+ |
|---|---|---|---|
| Scoring | 82.0% at 86.2¢, n 100, 9 games | 64.5% at 86.3¢, n 31, 5 games | 85.2% at 85.0¢, n 27, 5 games |
| Rebounds | 92.4% at 87.6¢, n 66, 9 games | 66.7% at 88.9¢, n 18, 4 games | 93.3% at 87.5¢, n 15, 5 games |
| Assists | 85.7% at 87.9¢, n 35, 9 games | 55.6% at 87.5¢, n 9, 5 games | 77.8% at 86.6¢, n 9, 4 games |

Pooled, 21 of the 56 protected-floor misses (37.5%) came from the 58 legs (18.7% of legs) whose team lost by 15+. That is useful for post-mortem attribution. It rests on about five games.

So the simulator's premise is true after the fact. The rest of the section asks whether it is usable before the fact.

### 4.2 Ceiling: how much of a leg's outcome is script at all

Share of the variance of (outcome − ask) explained by group membership, tracked NBA legs at 90¢+. "Adjusted" subtracts the share that group counts alone would produce by chance, (K − 1)/n.

| Legs | n | 4 states (margin, OT) | 16 states (margin × total-vs-line, OT) | Team-game (176 groups) |
|---|---:|---|---|---|
| All NO at 90¢+ | 2,578 | 0.66% (adjusted 0.55%) | 1.16% (adjusted 0.58%) | 11.8% (adjusted 5.0%) |
| All YES at 90¢+ | 931 | 0.91% (adjusted 0.59%) | 2.14% (adjusted 0.53%) | 24.7% (adjusted 5.9%) |

A script model built on margin, total and overtime can explain about half a percent of what happens to a 90%+ leg. Two different-player legs that each load on the script that much cannot be correlated by more than about 0.006 through it. Everything shared inside a team-game, from any cause, caps at about 0.05–0.06, and that cap includes several rungs on one player.

### 4.3 Walk-forward, single legs (placed NBA legs, Nov 15–Dec 25)

Brier scores. "Sim − offset" isolates the pregame script outlook; SE clustered by date.

| Group | n | Games | Dates | Hit | Ask | Brier ask | Brier class offset | Brier script-sim | Brier realized state | Sim − offset (SE) | Sim − ask (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| All legs | 2,434 | 93 | 13 | 87.35% | 86.92% | 0.10549 | 0.10547 | 0.10531 | 0.10462 | −0.00015 (0.00006) | −0.00017 (0.00031) |
| Ask 90¢+ | 1,110 | 90 | 13 | 91.89% | 92.44% | 0.07407 | 0.07436 | 0.07451 | 0.07466 | +0.00014 (0.00010) | +0.00044 (0.00022) |
| Protected YES, all asks | 302 | 12 | 2 | 82.78% | 87.01% | 0.13955 | 0.13843 | 0.13854 | 0.13842 | +0.00011 (0.00015) | −0.00102 (0.00018) |
| Protected YES, 90¢+ | 121 | 12 | 2 | 88.43% | 92.63% | 0.10398 | 0.10329 | 0.10353 | 0.10301 | +0.00024 (0.00012) | −0.00045 (0.00054) |
| NO ceilings, 90¢+ | 655 | 79 | 12 | 92.67% | 92.53% | 0.06741 | 0.06773 | 0.06792 | 0.06782 | +0.00019 (0.00006) | +0.00051 (0.00013) |
| NO ceilings, all asks | 1,259 | 83 | 12 | 88.96% | 88.29% | 0.09436 | 0.09466 | 0.09462 | 0.09450 | −0.00003 (0.00009) | +0.00026 (0.00018) |
| Standard YES, 90¢+ | 307 | 76 | 12 | 91.21% | 92.20% | 0.07974 | 0.08055 | 0.08049 | 0.08125 | −0.00007 (0.00030) | +0.00075 (0.00061) |
| Team and game legs | 168 | 36 | 8 | 92.26% | 83.38% | 0.07922 | 0.07668 | 0.07599 | 0.06709 | −0.00069 (0.00068) | −0.00323 (0.00148) |
| Team and game legs, 85¢+ | 90 | 22 | 7 | 94.44% | 88.69% | 0.05584 | 0.05430 | 0.05284 | 0.04564 | −0.00146 (0.00093) | −0.00300 (0.00067) |

Reading:

- On every 90%+ player-leg group the script-sim is worse than the ask, and worse than or equal to the plain class offset.
- The one "all legs" gain (−0.00015) is 0.1% of the Brier score and comes entirely from legs under 90¢.
- Protected YES legs improve against the raw ask only because the class runs 4 points under its ask; the class offset captures that without any script input. This group has two dates.
- The realized state helps only team and game legs (−0.012), which are script by construction. For 90%+ player legs even the realized state does not help.
- The game's own script outlook moved the forecast away from the class offset by 0.6 points on average and by more than 1 point on 19.5% of legs. It is a small adjustment that points the wrong way at the top.

Calibration buckets, all test legs:

| Ask bucket | n | Games | Hit | Mean ask | Mean script-sim | Brier ask | Brier script-sim |
|---|---:|---:|---:|---:|---:|---:|---:|
| Under 0.90 | 1,324 | 90 | 83.53% | 0.8230 | 0.8273 | 0.13183 | 0.13114 |
| 0.90–0.92 | 391 | 80 | 89.51% | 0.9056 | 0.9086 | 0.09383 | 0.09476 |
| 0.92–0.94 | 412 | 80 | 91.99% | 0.9251 | 0.9267 | 0.07389 | 0.07387 |
| 0.94–0.96 | 251 | 81 | 94.02% | 0.9430 | 0.9461 | 0.05610 | 0.05646 |
| 0.96–0.99 | 56 | 24 | 98.21% | 0.9664 | 0.9657 | 0.01797 | 0.01873 |

Hit rate when legs are bucketed by the forecast itself (the selection view):

| Bucket | Bucketed by ask: n, hit | Bucketed by script-sim: n, hit |
|---|---|---|
| 0.90–0.92 | 391, 89.5% | 400, 90.5% |
| 0.92–0.94 | 412, 92.0% | 395, 92.2% |
| 0.94–0.96 | 251, 94.0% | 204, 92.6% |
| 0.96–0.99 | 56, 98.2% | 90, 96.7% |

Picking the top legs by simulated probability instead of by ask lowers the hit rate of the two top buckets (94.0% to 92.6%, and 98.2% to 96.7%).

By leg type, hit against ask and script-sim in the 90¢+ buckets:

| Type | 0.90–0.92 | 0.92–0.94 | 0.94–0.96 | 0.96–0.99 |
|---|---|---|---|---|
| NO ceilings | n 212: hit 89.6%, ask 0.906, sim 0.904 | n 254: 93.3%, 0.925, 0.923 | n 151: 94.7%, 0.943, 0.939 | n 38: 97.4%, 0.969, 0.964 |
| Standard YES | n 123: 89.4%, 0.905, 0.921 | n 102: 91.2%, 0.924, 0.937 | n 73: 93.2%, 0.943, 0.965 | n 9: 100%, 0.962, 0.990 |
| Protected YES | n 46: 89.1%, 0.908, 0.896 | n 39: 82.1%, 0.928, 0.913 | n 27: 92.6%, 0.945, 0.935 | n 9: 100%, 0.961, 0.947 |

Standard YES legs run 1.0–1.2 points under their ask in the 0.90–0.96 buckets, and the as-of tilts (class offset and script outlook together) push the forecast up by 1.3–2.1 points. Earlier dates had these classes above their asks; the test window did not.

### 4.4 Walk-forward, same-game leg sets

Unique ticket-game leg sets from real tickets with every leg matched to a result, Nov 15–Dec 25. The check that each set's outcome equals the minimum of its legs' outcomes passed on all 608.

| Group | Sets | Games | Wins | Σ product of asks | Σ mixture | Σ realized state | Brier product | Brier mixture | Brier realized state | Mixture − product (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| All (2+ legs) | 608 | 90 | 311 | 317.2 | 317.8 | 321.5 | 0.20362 | 0.20364 | 0.20300 | +0.00002 (0.00017) |
| No player repeated | 455 | 82 | 261 | 262.4 | 262.6 | 265.2 | 0.19969 | 0.19983 | 0.19878 | +0.00015 (0.00010) |
| 5+ legs | 336 | 75 | 131 | 141.3 | 141.8 | 143.1 | 0.20861 | 0.20855 | 0.20793 | −0.00006 (0.00023) |
| 10+ legs | 80 | 26 | 15 | 16.9 | 17.1 | 17.6 | 0.14938 | 0.14921 | 0.14399 | −0.00017 (0.00063) |

By the product of asks:

| Product of asks | Sets | Mean legs | Wins | Hit | Mean product | Mean mixture |
|---|---:|---:|---:|---:|---:|---:|
| Under 0.20 | 53 | 13.8 | 7 | 13.2% | 0.114 | 0.116 |
| 0.20–0.40 | 96 | 7.8 | 21 | 21.9% | 0.306 | 0.309 |
| 0.40–0.60 | 212 | 5.4 | 105 | 49.5% | 0.504 | 0.505 |
| 0.60–0.80 | 205 | 3.8 | 141 | 68.8% | 0.681 | 0.682 |
| 0.80+ | 42 | 2.2 | 37 | 88.1% | 0.841 | 0.841 |

The mixture changes the joint probability by +0.4% on average (largest +8.6%). It is as well calibrated as the product of asks and no better. The realized state does not help either (−0.0006, SE 0.0020). NBA same-game sets survive at 0.98 of the product of asks (311 against 317.2), which is leg-level shortfall, not dependence; CLA-104 and CLA-178 found the same.

### 4.5 Pair correlation: measured against what the script implies

Player legs on different players in one game, test window, residuals centered on the as-of class offset. SE clustered by game.

| Pair type | Pairs | Games | Measured φ (SE) | Mixture-implied φ |
|---|---:|---:|---|---:|
| Same team, YES + YES | 4,078 | 86 | +0.058 (0.056) | +0.004 |
| Same team, NO + NO | 5,571 | 79 | +0.004 (0.019) | +0.001 |
| Same team, NO + YES | 6,174 | 83 | −0.008 (0.010) | −0.001 |
| Opposing teams, YES + YES | 4,506 | 77 | −0.024 (0.019) | +0.000 |
| Opposing teams, NO + NO | 5,916 | 76 | +0.028 (0.020) | −0.001 |
| Opposing teams, NO + YES | 7,505 | 81 | +0.003 (0.021) | +0.002 |

No measured value is more than 1.4 SE from zero. The script implies correlations no larger than 0.004, which matches the 0.006 ceiling of section 4.2. There is nothing here for a joint simulator to model.

### 4.6 Is the pregame script forecast itself any good?

| Window | Games | Predicted 15+ margin | Realized | Predicted OT | Realized OT | Brier, blowout forecast | Brier, constant |
|---|---:|---:|---:|---:|---:|---:|---:|
| Burn-in (Oct 21–Nov 14) | 92 | 35.8% | 41.3% | 5.4% | 5.4% | 0.2584 | 0.2424 |
| Test (Nov 15–Dec 25) | 93 | 35.3% | 26.9% | 5.2% | 2.2% | 0.2032 | 0.1966 |

In the test window, games with a predicted blowout chance of 25–35% ended in one 21.8% of the time (55 games); games at 35%+ did so 34.2% of the time (38 games). The spread ranks games weakly and misses the level by 8 points. A simulator inherits this: the state that matters most to YES floors is the one the pregame line forecasts worst.

### 4.7 The one pregame script cell that stands out

Tracked NBA legs at 90¢+, by the team's closing line. SE clustered by game.

| Team's closing line | YES legs: n, games, hit, ask, gap (SE) | NO legs: n, games, hit, ask, gap (SE) |
|---|---|---|
| Underdog by 8+ | 112, 27, 83.9%, 92.3¢, −8.4 (3.9) | 374, 27, 93.3%, 93.6¢, −0.3 (1.3) |
| Underdog by 3–7.5 | 169, 33, 89.9%, 92.1¢, −2.1 (2.5) | 478, 33, 93.1%, 94.1¢, −1.0 (1.3) |
| Within 2.5 | 300, 28, 93.3%, 92.5¢, +0.8 (1.5) | 810, 28, 91.2%, 93.8¢, −2.6 (1.2) |
| Favorite by 3–7.5 | 200, 33, 90.5%, 93.0¢, −2.5 (3.1) | 501, 33, 90.2%, 93.8¢, −3.5 (2.7) |
| Favorite by 8+ | 150, 27, 92.7%, 92.7¢, +0.0 (2.5) | 415, 27, 95.4%, 93.7¢, +1.7 (1.3) |

One cell of ten reaches two standard errors: YES floors on teams that are 8+ point underdogs. Checks:

| Check | n | Games | Hit | Ask | Gap (SE) |
|---|---:|---:|---:|---:|---|
| Tracked, Dec 3–13 | 50 | 13 | 88.0% | 92.3¢ | −4.3 (5.7) |
| Tracked, Dec 14–25 | 62 | 14 | 80.6% | 92.3¢ | −11.7 (5.4) |
| Tracked, team lost by 15+ | 27 | 6 | 74.1% | 92.1¢ | −18.0 (8.4) |
| Tracked, team did not lose by 15+ | 85 | 21 | 87.1% | 92.4¢ | −5.3 (4.1) |
| Tracked, same teams, asks 80–90¢ | 233 | 27 | 85.4% | 84.6¢ | +0.8 (3.6) |
| Tracked, underdog by 6–7.5 | 37 | 8 | 97.3% | 92.0¢ | +5.3 (2.0) |
| Placed tickets, before Dec 3 | 50 | 20 | 96.0% | 93.4¢ | +2.7 (2.3) |
| Placed tickets, from Dec 3 | 61 | 17 | 77.0% | 92.2¢ | −15.2 (5.7) |
| Placed, from Dec 3, protected only | 32 | 6 | 71.9% | 92.4¢ | −20.5 (5.1); one date |

The cell is negative in both December halves and positive on the 50 placed legs before Dec 3. The December placed legs overlap the tracked panel in time, so they are not a second sample; and 32 of them are protected legs from a single date. The neighboring 6–7.5 bucket and the 80–90¢ band on the same teams show nothing. A rule frozen on Dec 3–13 would not have been selected (−4.3, SE 5.7).

This is a shadow flag, not a veto. It is the only place where the simulator's mechanism (blowout minutes loss) shows up in a pregame variable.

### 4.8 NHL: the one sport where the script is a real common factor

Tracked `KXNHLPTS` NO legs asked at 85¢+, Dec 3–25, 1,106 legs, 99 games.

| Own-team goals | Legs | Games | Hit | Mean ask |
|---|---:|---:|---:|---:|
| 0–1 | 193 | 35 | 97.9% | 90.5¢ |
| 2 | 193 | 36 | 95.9% | 90.5¢ |
| 3 | 249 | 45 | 92.0% | 90.1¢ |
| 4 | 200 | 35 | 88.5% | 90.3¢ |
| 5+ | 271 | 43 | 69.7% | 90.0¢ |

Own-team goals explain 10.0% of these legs' outcome variance, about 18 times the NBA figure. Walk-forward results on Dec 8–25 (667 legs, 122 team-games, 9 dates):

| Test | Result |
|---|---|
| Single legs: ask against as-of offset | Brier 0.10244 against 0.10246; no change |
| Single legs: realized goal bucket with as-of tilts | Brier 0.09257; −0.00986 (SE 0.00175) |
| Team-game sets, one leg per player, 2+ players (119 sets, mean 5.4 legs) | 76 wins; product of asks 68.6; mixture 74.9; realized bucket 74.7 |
| Same sets, Brier | Product 0.21237; mixture 0.21239 (difference +0.00002, SE 0.00596); realized bucket 0.14127 |
| Sets of 4+ legs (101) | 61 wins; product 54.8; mixture 60.9 |
| Sets of 2–3 legs (18) | 15 wins; product 13.8; mixture 14.0 |

Reading:

- Same-team NHL NO points legs fail together. The sets won 76 times against 68.6 expected at the product of asks, even though the single legs ran 1.7 points under their asks (88.6% against 90.3¢). Scaling the product down for that shortfall gives roughly 62 expected, so the dependence is worth roughly 14 wins in 119 sets. This agrees with the +0.15 teammate correlation in the CLA-104 table.
- The mixture gets the total right (74.9 against 76) but does not improve Brier, because it cannot tell which team will score five. The realized bucket would cut Brier by a third.
- For a parlay, positive dependence among its own legs helps: the ticket needs all of them, so legs that fail together cost one loss, not several. It does not make any single leg more likely to hit.
- Whether the pregame implied team total predicts the 5+ state well enough to move single-leg hit rates could not be tested. The NHL odds extract matched 45 test legs on 10 team-games. With the in-sample bucket rates above and a Poisson team total, the implied hit rate is 91.3% at an implied 2.6 goals and 86.7% at 3.5 goals for the same 90¢ ask. That is an implication, not a measurement, and asks may already reflect it.

### 4.9 Cross-game independence for tail boosters and 90%+ legs

**Research tail tables, one leg per game** (the highest out-of-fold probability at 0.90+ in each game), dispersion by slate. NFL slates are season-weeks; the others are dates.

| Sport and table | Games | Slates | Hit | Mean forecast | D by slate (SE) | Top-4 sets: wins of N | Σ product (centered) |
|---|---:|---:|---:|---:|---|---|---|
| NFL totals, 2010–2026 | 4,591 | 357 | 97.36% | 97.07% | 0.905 (0.092) | 284 of 325 | 292.8 (296.4) |
| NFL totals, 2021+ | 1,652 | 126 | 97.03% | 97.15% | 0.784 (0.099) | 100 of 116 | 104.4 (103.9) |
| MLB tails, 2022+ | 8,665 | 685 | 96.27% | 96.46% | 1.050 (0.072) | 574 of 674 | 594.2 (589.6) |
| NHL NO over, 2025–2027 | 1,735 | 229 | 94.87% | 96.07% | 1.010 (0.172) | 159 of 188 | 165.4 (157.4) |
| NHL NO over, 2026-27 | 510 | 72 | 93.92% | 95.28% | 0.694 (0.165) | 42 of 52 | 44.6 (42.1) |
| NBA tail totals and spreads, 2026-27 | 147 | 23 | 97.96% | 99.14% | 1.456 (1.016) | 15 of 15 | 14.8 (14.1) |
| NCAAF NO ceilings, one per event | 102 | 16 | 99.02% | 99.21% | 1.240 (1.059) | 5 of 5 | 4.9 (4.9) |

**Placed Kalshi legs at 90¢+** (`CLA-178_scripts/wf_legs.jsonl`):

| Sport | Legs | Hit | Ask | D within game, all legs (SE) | D within game, one leg per player (SE) | D by slate, one leg per game (SE; slates) |
|---|---:|---:|---:|---|---|---|
| NBA | 2,236 | 92.40% | 93.04% | 1.393 (0.197) | 1.048 (0.132) | 0.694 (0.183; 35) |
| NHL | 435 | 93.79% | 92.51% | 1.334 (0.415) | 1.489 (0.513) | 1.047 (0.437; 18) |
| NFL | 248 | 93.55% | 93.85% | 0.922 (0.365) | 1.436 (0.398) | 0.760 (0.292; 11) |
| NCAAB | 317 | 91.17% | 92.53% | 1.291 (0.257) | not applicable (game-level legs) | 1.163 (0.434; 12) |
| NCAAF | 32 | 84.38% | 91.62% | 0.776 (0.212) | not applicable | 0.878 (0.650; 4) |

Reading:

- Across games, D sits at or near 1 wherever the sample can resolve it (NFL 0.91, MLB 1.05, NHL 1.01 on tails; NBA 0.69 on placed legs). An independent simulation of one booster per game needs no slate factor. NBA and NCAAF tail tables and NCAAF placed legs are too small to say anything.
- Within an NBA game, D is 1.39 with every leg and 1.05 with one leg per player. The excess is several rungs on one player, which the existing same-player rule already handles.
- NHL and NFL one-leg-per-player values (1.49 and 1.44) sit about one standard error above 1, consistent with section 4.8 for NHL.
- Top-four sets fall short of their product (NFL 284 against 292.8; MLB 574 against 594.2) while D stays near 1. That is overstatement at the top of a ranking, which CLA-183 measured at the 97%+ band, not legs failing together. Correlation modeling does not fix it; a cap or price anchor does.

MLB has no in-season legs; its row is the research tail table only. NCAAB has no tail table with game and date keys in a readable file, so its evidence is the placed-leg row.

### 4.10 Dabble 16-leg slips

54 slips with all 16 legs graded, 28 dates, 728 unique legs. Forecasts are the CLA-111 walk-forward engine probabilities.

| Quantity | Actual | Independent simulation | Slip factor 0.4 | Slip factor 0.5 |
|---|---:|---:|---:|---:|
| Mean hits per slip | 10.48 | 10.17 | — | — |
| Variance ratio of hits | 1.58 | 1.00 | — | — |
| Slips with 16 of 16 | 0 | 0.57 | 0.85 | 1.04 |
| Slips with 14+ | 7 | 4.74 | 6.34 | 7.18 |
| Slips with 8 or fewer | 13 | 13.12 | 14.73 | 15.30 |
| Log score of the hit count, in sample | — | −123.68 | −120.26 | −120.50 |

Residual pair correlation among unique legs on the same date (date-clustered SE):

| Relation | Pairs | Dates | Correlation (SE) |
|---|---:|---:|---|
| Different events | 13,827 | 37 | +0.037 (0.010) |
| Same event, same team | 800 | 35 | +0.065 (0.042) |
| Same event, opposing teams | 2,023 | 36 | −0.005 (0.012) |

Walk-forward test: for each date, pick the slip factor with the best log score on earlier slips (independent until 10 slips exist), then score that date's slips. Gain over the independent simulation on the 43 slips scored after burn-in (25 dates): +0.057 per slip (SE 0.073). A fixed factor of 0.4 gains +0.071 (SE 0.056).

Reading:

- Dabble hit counts are more spread out than an independent simulation says. The dependence is slate-wide (legs in different events move together), not game script: same-event opposing-team pairs show none, and same-team pairs are within 1.6 SE of zero.
- A slate-wide factor is what a drifting probability scale looks like. Some dates run well above the engine and some well below (for example 7.4 hits against 9.8 expected on seven Oct 30 slips; 11.3 against 8.8 on four Dec 25 slips).
- The slip-factor simulation moves the hit-count distribution the right way in the upper tail but the walk-forward gain is under one standard error. It stays in shadow. It does not change which 16 legs are best.

### 4.11 What this means for combo multiplier efficiency

- NBA: the script mixture puts same-game dependence at +0.4% of the joint on average. The maker's flat same-game charge measured in GB-145 is 5.7%. Each added same-game NBA leg costs multiplier and buys no survival. The "one in-band leg per game" preference from CLA-178 stands.
- NHL same-team NO points legs are the only cell where measured dependence (76 wins against 68.6 at asks on five-leg sets) is of the same order as the charge. The sample is 9 dates. No change to construction is proposed until the shadow criteria in section 5.5 are met.
- Cross-game boosters: no slate factor, so the posted multiple is being compared with the right joint probability when legs come from different games.

---

## 5. Deliverables

### 5.1 Feature definitions

| Feature | Definition | Inputs available before the bet |
|---|---|---|
| `p_blowout_own_loss` | (1 − P(OT)) · Φ((−14.5 − μ)/σ), μ = own team's expected margin = −(team's latest pregame line), σ = 14.4 | Pregame spread |
| `p_ot` | 0.05 (NBA; refit monthly as (OT games + 3)/(games + 50)) | Constant |
| `team_line` | Own team's latest pregame point spread; positive = underdog | Pregame spread |
| `flag_yes_floor_big_dog` | NBA YES player leg (always `*PROT`), price ≥ 0.90, `team_line` ≥ +8.0 | Price, spread |
| `nhl_team_lambda` | Implied own-team goals: total/2 ± (favorite win probability − 0.5)/0.48 | Pregame total and moneyline |
| `p_nhl_5plus` | 1 − Σ_{k≤4} Poisson(k; `nhl_team_lambda`) | Same |
| `flag_nhl_same_team_no_stack` | 2+ NO `KXNHLPTS` legs at price ≥ 0.85 on different players of one team in one ticket | Ticket legs |
| `p_block_product` | Product of the legs' price-anchored probabilities in one ticket-game set | Prices |
| `p_block_mixture` | Σ_s π_s Π_i clip(p_i + tilt[c_i][s] − Σ_s π_s tilt[c_i][s], 0.01, 0.995) | Prices, state probabilities, as-of tilt table |
| `slate_dispersion_D` | Rolling 20-slate Σ(M − E)²/ΣV over one 90%+ leg per game | Graded legs |

The price-anchored probability is whatever the gate already uses for the leg (earlier briefs support the lower of model and mid). This brief changes no leg probability.

### 5.2 Thresholds

| Item | Threshold | Action now | Action if promoted |
|---|---|---|---|
| `flag_yes_floor_big_dog` | price ≥ 0.90 and line ≥ +8.0 | Log | Replace the leg with a protected floor on a different player from a different team; never drop protection, never move to a tighter rung |
| `flag_nhl_same_team_no_stack` | 2+ legs | Log product and mixture | Use the mixture as the ticket's survival estimate in the pre-bet audit |
| `slate_dispersion_D` | D − 2·SE above 1.5 | Raise a review note | None automatic |
| Dabble slip factor | 0.4 (fixed) | Log both pmfs | Report slip odds from the factor pmf |

### 5.3 Pseudocode

```
# pre-bet audit, per ticket (shadow)
for game, legs in group_by_game(ticket.legs):
    p_prod = product(leg.p for leg in legs)
    if sport == NBA and spread is known:
        pi = nba_state_probs(home_spread, sigma=14.4, p_ot=0.05)      # OT, H15, A15, C
        cond = {s: [clip(l.p + tilt[l.cls][rel(s, l.side)] - sum(pi[t] * tilt[l.cls][rel(t, l.side)] for t in pi))
                    for l in legs] for s in pi}
    elif sport == NHL and team total is known:
        pi = poisson_buckets(team_lambda)                              # 0-1, 2, 3, 4, 5+
        cond = same pattern with tilt[bucket]
    else:
        pi, cond = {C: 1}, {C: [l.p for l in legs]}
    p_mix = sum(pi[s] * product(cond[s]) for s in pi)
    flags = [f for l in legs for f in leg_flags(l)]
    write_shadow_row(ticket, game, p_prod, p_mix, pi, flags)           # never blocks, never resizes

# post-mortem, per graded ticket
for game, legs in group_by_game(ticket.legs):
    state = realized_state(game)                                       # L15 / W15 / C / OT, or goal bucket
    for leg in missed(legs):
        tag(leg, "script:" + rel(state, leg.side))                     # e.g. script:L15 on a YES floor
update_tilt_table(strictly earlier dates only)
update_slate_dispersion(one 90%+ leg per game)
```

A runnable version is in `CLA-192_scripts/cla192_script_mixture.py`. **It has not been executed** (Python is refused in this runner). Its self-test holds golden values taken from the `jq` run; run `--selftest` and expect `PASS` before any use.

### 5.4 Shadow-output schema

One JSONL row per ticket-game set, written at audit time and completed at grading:

```json
{
  "schema": "cla192_script_mixture_shadow_v1",
  "ts": "2026-12-27T18:05:00-08:00",
  "ticket": "S2026...",
  "game": "26DEC27BOSNYK",
  "sport": "nba",
  "n_legs": 4,
  "state_probs": {"OT": 0.05, "H15": 0.21, "A15": 0.10, "C": 0.64},
  "p_block_product": 0.6561,
  "p_block_mixture": 0.6583,
  "ratio_mixture_to_product": 1.0034,
  "legs": [
    {"leg": "KXNBAREB-...|yes", "cls": "P.yes*.REB", "p": 0.92, "team_line": 8.5,
     "flag_yes_floor_big_dog": true, "p_blowout_own_loss": 0.31}
  ],
  "flags": ["yes_floor_big_dog"],
  "action": "SHADOW_ONLY",
  "stake_dollars_changed": 0.00,
  "graded": {"y_block": null, "realized_state": null, "n_miss": null}
}
```

One row per slate and sport for the dispersion audit:

```json
{"schema": "cla192_dispersion_audit_v1", "slate": "2026-12-27", "sport": "nhl",
 "n_legs": 9, "misses": 1, "expected_misses": 0.74, "variance": 0.68,
 "rolling20_D": 1.05, "rolling20_se": 0.41}
```

### 5.5 Promotion criteria

All tests use legs graded after 2026-12-27, the thresholds frozen above, and cluster-robust errors.

| Item | Promote when | Reject when |
|---|---|---|
| `flag_yes_floor_big_dog` | 400+ flagged legs on 60+ games and 15+ dates; hit − price at or below −0.04 with game-clustered z at or below −2; unflagged 90%+ YES legs within ±0.02 of price | Gap above −0.02 at that sample, or the sign is positive on 150+ legs |
| NHL same-team NO joint | 300+ team-game sets on 25+ slates; wins over product of prices at or above 1.05 with the date-clustered lower 95% bound above 1.00; mixture Brier lower than product Brier by 0.002 or more with z at or below −2 | Ratio lower bound includes 1.00 at that sample |
| NHL implied-total leg flag (not yet defined as a rule) | First capture pregame totals and moneylines for every slate; then 500+ NO legs with a team total; top-tercile gap at or below −0.03, z at or below −2 | Fewer than 3 points of spread between terciles |
| Dabble slip factor | 60+ new graded 16-leg slips on 30+ dates; walk-forward log-score gain per slip above 0 with date-clustered z at or above 2; 14+ count closer to actual than the independent pmf | Gain at or below 0 |
| NBA script mixture | Not eligible. Reopen only if a new state variable explains more than 2% of 90%+ leg outcome variance after the (K − 1)/n adjustment | — |
| Cross-game correlation term | Not eligible. Reopen only if `slate_dispersion_D` minus 2·SE exceeds 1.5 on a rolling 20 slates in any sport | — |

At the December rate (112 flagged tracked legs in 23 days) the big-underdog flag needs about 80 days of shadow data.

---

## 6. Use in pre-bet and post-mortem audits

- **Pre-bet.** Keep the ticket survival estimate as the product of price-anchored leg probabilities. Log the mixture beside it. Do not rank or veto legs on any script variable. The only candidate, the big-underdog YES flag, failed replication before Dec 3.
- **Post-mortem.** Tag each missed leg with the realized state seen from its team. This separates misses the script explains (37.5% of protected-floor misses sat in games the team lost by 15+) from misses it does not. It explains losses; it did not predict them.
- **Monitoring.** Track `slate_dispersion_D` by sport. It is the direct check that the independent simulation behind every posted-multiple comparison still holds.

---

## 7. Limits

- Every pass ran as inline `jq`; Python and DuckDB are refused in this runner. The Python prototype is unexecuted.
- The simulator tested here is a four-state (NBA) and five-bucket (NHL) twin, not a possession simulator. Finer states were bounded, not simulated: 16 states explain no more than 4 after adjustment (section 4.2). The full simulator's failure is FBQ-367's result, not mine.
- Protected YES floors in the joined test window sit on 2 dates and 12 games. The protected-floor rows cannot support a positive claim in either direction.
- The NBA test window has 13 placed dates; date-clustered errors on 13 clusters are rough. The tracked-leg tables cover Dec 3–25 only.
- The closing spread is later than some placement times. That favors the simulator.
- Overtime rests on two or three games.
- NHL pregame team totals matched only 45 test legs, so no pregame NHL leg rule could be tested.
- Asks on placed legs come from the CLA-104 extract and were not re-derived. Tracked asks are the last pre-tip ask, which can differ from a fill.
- The team-game variance share (5–6%) includes multiple rungs on one player, so it overstates different-player dependence.
- NCAAB and MLB have no script-level test: NCAAB has no joined script table here, and MLB is out of season.
- The tail tables' top-four shortfall was not decomposed further; the claim that it is ranking overstatement rests on D near 1 and on CLA-183's 97%+ band result.

---

## 8. Files

Under `research/claude_architect/reports/CLA-192_scripts/`:

| File | Content |
|---|---|
| `README.md` | Definitions, every pass by input and formula, golden values, pitfalls |
| `nba_placed.jsonl` | 4,776 placed NBA legs joined to game results (3,317 matched) |
| `wf_legs.jsonl` | 3,317 walk-forward leg rows: state probabilities, as-of tilts, forecasts |
| `wf_blocks.jsonl` | 864 unique ticket-game sets: product, mixture, realized-state product, outcome |
| `nhl_wf.jsonl` | 1,106 NHL NO points legs: as-of bucket tilts, realized bucket |
| `cla192_script_mixture.py` | Prototype mixture, dispersion audit and shadow writer; never executed |
