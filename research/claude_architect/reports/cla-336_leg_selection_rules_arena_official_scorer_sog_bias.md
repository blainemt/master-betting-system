# CLA-336 — Leg-Selection Rules: Arena official-scorer SOG bias (NHL-03)

Worker 6, 2026-12-27 (4:22 PM PT start). Research, specification and prototype only. Nothing was placed, no RFQ was created or accepted, no production file was edited, no database was opened, nothing was committed, and no result for a game on or after December 27 was read.

Tags used below: **[V]** measured in this run; **[P]** taken from an earlier brief (CLA-151 or CLA-241) and not re-run; **[POLICY]** a number that needs Blaine's decision.

## 1. Summary

**The rule is: the rink never changes a leg.** Three briefs now agree that the arena shots-on-goal (SOG) factor carries no usable signal for pricing, selecting, vetoing or sizing any leg we can buy. The rule set `cla336.v1` therefore fixes the rink term at "log only", and puts the useful limits on SOG legs where the data does support them: a probability threshold, a per-game cap and a ban on near-even SOG legs in Dabble slips. Stake impact today: $0.

What this brief adds to CLA-151 and CLA-241:

| Question | Result | Sample |
|---|---|---|
| Can a SOG leg be bought on Kalshi at all? | No. Today's pool holds four NHL series (game, spread, team total, total) and no SOG series; the series table has none either. Today's 28 tickets ($80.88) hold seven NHL legs, all puck-line NO or team-total YES | [V] pool and tickets of Dec 27 |
| Are the production model's 90%+ SOG floors real 90% legs? | Yes. 94.0% hit against 92.9% predicted (+1.2 ± 0.8 points), Brier 0.0555. Every one is a 1+ SOG leg | [V] 654 pre-game floors, 33 slates |
| Does the home scorer favour home skaters? | No. Home floors +1.6 ± 1.1 against the model, road floors +0.7 ± 1.1 | [V] 357 and 297 floors |
| Does the rink bucket sort legs the way a generous scorer would? | No. In "high" contexts ceilings break more often (−1.5 ± 0.6), which fits, but 90%+ floors also fail more often (−6.3 ± 2.5), which is the opposite. A counting bias must move every rung the same way | [V] 492 floors, 5,759 ceilings in the outer buckets |
| Does the rink move goal totals or the Over 9.5 tail? | No. Goals per game 6.24 / 6.23 / 6.22 in high / mid / low rinks; games with 10+ goals 7.9% / 6.4% / 8.3% | [V] 2,578 games, three seasons |
| Do SOG legs in one game miss together? | Barely. 90%+ floors: correlation 0.02 ± 0.05, five double misses against 4.0 expected. Near-even 2+ legs: 0.03 ± 0.01 for teammates and for opponents | [V] 782 and 9,912 same-team pairs |
| How do real Dabble SOG legs do? | Badly. 60.1% hit on the near-even lines Dabble offers; "less 2.5" hit 53.8% (43 of 80) | [V] 148 graded legs, 15 slip dates |
| Unseen day (Dec 26) | Rule-stage floors 37 of 41 (90.2% against 92.3%); unders at 92%+ hit 95.2% against 95.1% | [V] 463 graded rule rows |

Recommendations:

1. Adopt the "rink is log-only" rules R1–R5 as the standing answer to catalog row NHL-03. They change nothing in production because nothing in production uses the rink today.
2. For Dabble slips, treat a SOG leg as eligible only at a model probability of 0.90 or more on the offered line, and keep every near-even SOG leg off 16-leg slips. This is the one rule here with a clear effect on slip accuracy, and it needs Blaine's yes before it applies to anything.
3. Keep two shadow flags (S1, S2) in the log. Neither acts. At its in-sample size S1 would reach only about t = 2.8 by the end of the regular season, so do not expect a promotion.
4. Add one pre-bet audit line that is not about rinks: today a single NHL leg (Islanders −2.5 NO at 90c) sits on 14 of 28 tickets carrying $39.30 of the $80.88 staked.

## 2. Scope, data and method

Scope is NHL only, one of the six core sports; no other sport was examined. Every Kalshi parlay keeps Protected Picks on and `*PROT` on every YES player prop. Dabble slips stay at exactly 16 legs. Hit probability and calibration decide everything; no quote value was used.

| Source | Used for | Rows |
|---|---|---|
| `CLA-151_scripts/sk.jsonl` | Production v3 SOG distribution and outcome per skater-game | 12,861 skater-games, 361 games, 49 slates, Oct 21 – Dec 21 2026 |
| `CLA-241_scripts/forecast_gen_times.jsonl`, `game_start_times.jsonl` | Keep only rows whose forecast file was stamped before puck drop | 8,260 skater-games, 232 games, 34 slates |
| `CLA-151_scripts/wf_feat.jsonl` | As-of rink effects, both-team shots, total goals | 3,224 games, 2024-25 to Dec 22 2026; 2,578 with 20+ prior home games at the rink |
| `CLA-241_scripts/shadow_nhl03_20261226.jsonl`, `postmortem_nhl03_20261226.jsonl` | Unseen forward day | 491 skaters, 395 graded, 96 did not dress |
| `CLA-241_scripts/shadow_nhl03_20261227.jsonl` | Today's pre-game feed, for worked examples | 323 skaters, 7 games |
| `CLA-151_scripts/dab.jsonl` | Graded Dabble SOG legs | 149 legs (148 graded, 132 with a model probability), Oct 28 – Dec 17 |
| `data/prewarm_pool/latest_pool.json`, `data/real_bets/2026-12-27_*.json` | Which NHL legs exist and which are on today's tickets (ticker, side, ask, stake only) | 72 NHL pool legs; 28 tickets |

Method:

- **Information timing.** Rink effects are as-of (built only from games before the one predicted). The model probability is the production distribution in the last forecast file before puck drop. Headline numbers use the strictly pre-game rows ("pre"); all-row numbers are shown beside them where they differ.
- **Chronological splits.** The season is cut into thirds at November 12 and November 30. Any offset is fitted on the first two thirds and scored on the last. December 26 is a separate unseen day.
- **Errors.** Standard errors are clustered by slate date (calibration) or by game (rink cells and pairs). All 1,039 floors come from 104 players and errors are not clustered by player, so they are somewhat too small.
- **Tools.** Python is refused in this runner. Every number comes from an inline `jq` program; the programs and outputs are in `CLA-336_scripts/`.
- **Holdout.** Results from December 27 onward stay sealed. Today's files were read for pre-game fields only.

## 3. Definitions

- **e82(R)**: rink R's as-of log effect on both-team SOG, shrunk with K = 82 (CLA-241 stage 2).
- **v_own**: the skater's own-form rink term. Home skater: 0.5 × e82(host). Road skater: e82(host) − 0.5 × e82(his own home rink).
- **Rink bucket**: high if v_own ≥ +0.008, low if v_own ≤ −0.008, mid otherwise, `na` at a neutral site. Thresholds are CLA-151's and were chosen in-sample there.
- **p_model**: production P(SOG ≥ k). **p_used** is always equal to p_model.
- **Roles**: `FLOOR_90` is the highest rung k with p_model ≥ 0.90; `FLOOR_85` is the highest rung at 0.85 or more for a skater with no rung at 0.90; `OVER_80` is the highest rung k ≥ 2 with p_model ≥ 0.80, when that is not already the floor rung; `UNDER_92` is the lowest rung with P(SOG < k) ≥ 0.92.
- **Dabble line** for rung k is k − 0.5 ("more 1.5" is 2+ SOG).

## 4. Evidence

### 4.1 What can be bought [V]

Today's candidate pool holds 72 NHL legs in four series: `KXNHLGAME` 1, `KXNHLSPREAD` 18, `KXNHLTEAMTOTAL` 40, `KXNHLTOTAL` 13. No series name in the pool or in `gb145_rfq_experiments/series_table.json` contains "SOG" or "shots". The CLA-241 feed's `kalshi_sog_series_seen` is false on all 323 rows. The forward tracker's NHL player lines are all `KXNHLPTS` [P].

Today's tickets (pre-bet fields only): 28 tickets, $80.88 staked, 18 with an NHL leg.

| Leg | Side | Ask | Tickets | Dollars on those tickets |
|---|---|---|---|---|
| Islanders win by over 2.5 | NO | 90c | 14 | $39.30 |
| Montreal win by over 2.5 | NO | 85c | 6 | $14.71 |
| Columbus win by over 2.5 | NO | 89c | 5 | $12.31 |
| Anaheim win by over 2.5 | NO | 87–88c | 5 | $12.31 |
| Boston win by over 2.5 | NO | 89c | 5 | $12.29 |
| New Jersey over 1.5 goals | YES | 90c | 4 | $9.79 |
| Colorado over 1.5 goals | YES | 91c | 4 | $9.79 |

So on Kalshi the topic reaches us only through game-level legs, and section 4.5 shows the rink does not move those. SOG legs themselves exist only on Dabble.

### 4.2 Calibration of the production SOG distribution [V]

Pre-game rows, 34 slates.

| Leg class | n | Hit | Model | Hit − model | Brier |
|---|---|---|---|---|---|
| 1+ at 0.96 or more | 50 | 98.0% | 96.5% | +1.5 ± 1.9 | 0.0198 |
| 1+ at 0.93–0.96 | 231 | 97.0% | 94.4% | +2.5 ± 1.1 | 0.0298 |
| 1+ at 0.90–0.93 | 374 | 91.7% | 91.4% | +0.3 ± 1.1 | 0.0761 |
| **All 90%+ floors** | **654** | **94.0%** | **92.9%** | **+1.2 ± 0.8** | **0.0555** |
| 1+ at 0.85–0.90 | 928 | 87.9% | 87.4% | +0.5 ± 1.1 | 0.1058 |
| 1+ at 0.80–0.85 | 970 | 83.5% | 82.5% | +1.1 ± 1.0 | 0.1376 |
| 1+ at 0.70–0.80 | 1,960 | 76.3% | 75.1% | +1.2 ± 1.0 | 0.1807 |
| 2+ at 0.80 or more | 155 | 85.8% | 83.3% | +2.5 ± 4.2 | 0.1218 |
| 2+ at 0.70–0.80 | 399 | 78.2% | 74.4% | +3.8 ± 2.0 | 0.1699 |
| 2+ at 0.60–0.70 | 833 | 66.4% | 64.7% | +1.7 ± 1.6 | 0.2220 |
| 2+ at 0.50–0.60 | 1,096 | 56.7% | 54.8% | +1.8 ± 1.5 | 0.2463 |
| 3+ at 0.60–0.70 | 137 | 63.5% | 64.3% | −0.8 ± 5.5 | 0.2334 |
| 3+ at 0.70 or more | 12 | 50.0% | 71.9% | −21.9 ± 14.5 | 0.2966 |
| NO ceiling, first rung at 0.90+ | 8,020 | 93.0% | 93.9% | −0.9 ± 0.4 | 0.0647 |

Readings:

- No skater reaches 0.90 on the 2+ rung. Every 90%+ SOG floor is "at least one shot" from a high-volume shooter (model mean about 2.5 or more).
- Floors are calibrated or slightly better than stated in every band. By season third the 90%+ floors run +2.1 ± 0.8, +0.5 ± 1.2 and +0.3 ± 2.9, so the early surplus has faded to zero.
- NO ceilings are overstated by about 0.9 points (z = −2.3). This is model-wide, not a rink effect.
- The top of the 3+ rung is unreliable (12 legs).
- All rows instead of pre-game rows: floors 93.3% against 92.8% on 1,039 legs; ceilings 93.2% against 93.9% on 12,500.

### 4.3 Home against road [V]

If the home scorer credited home skaters more freely, home floors would beat the model and road floors would trail it.

| Class | Home n | Home hit − model | Road n | Road hit − model |
|---|---|---|---|---|
| 90%+ floors, pre-game | 357 | +1.6 ± 1.1 | 297 | +0.7 ± 1.1 |
| 90%+ floors, all rows | 566 | +1.7 ± 0.9 | 473 | −1.0 ± 1.2 |
| NO ceilings, pre-game | 4,005 | −0.6 ± 0.5 | 4,015 | −1.2 ± 0.5 |

The pre-game home-minus-road gap on floors is 0.8 ± 1.5 points. On all rows it is 2.7 ± 1.4 (z = 1.9), and that version includes forecasts stamped after puck drop. No side rule follows.

### 4.4 The rink bucket against the model [V]

High bucket minus low bucket, in points of (hit − model), game-clustered. A scorer who counts generously must lift every YES rung and hurt every NO ceiling.

| Leg class | Own-form gap, all rows | Own-form gap, pre-game | Host-rink gap, all rows | Sign a scorer bias needs | Observed sign |
|---|---|---|---|---|---|
| 90%+ floors (1+) | −6.3 ± 2.5 (221 / 271) | −6.6 ± 3.3 (133 / 170) | −4.9 ± 2.0 | + | − |
| Floors at 0.85+ | −2.1 ± 1.8 (542 / 637) | −2.8 ± 2.2 | −3.3 ± 1.6 | + | − |
| 1+ at 0.70–0.90 | +2.5 ± 1.5 (1,328 / 1,406) | +2.5 ± 1.9 | +1.1 ± 1.3 | + | + |
| 2+ at 0.50+ | −2.2 ± 2.5 (839 / 974) | −1.1 ± 3.1 | +0.5 ± 2.2 | + | − / 0 |
| NO ceilings at 0.90+ | −1.5 ± 0.6 (2,846 / 2,913) | −1.7 ± 0.7 | −1.0 ± 0.5 | − | − |

The signs disagree. Ceilings and mid-probability floors lean the scorer's way; the safest floors and the near-even 2+ legs lean the other way. A location shift cannot do that. What the table describes is slightly more spread in "high" contexts, with both tails missing a little more often, and CLA-241 traced the ceiling part to road skaters whose season rate was built in a low-count home rink [P].

By season third, the 90%+ floor gap is −3.9 ± 3.5, −5.1 ± 3.7 and −10.0 ± 5.1 (all rows). Offsets fitted on the first two thirds and applied to the last third change Brier by −0.0018 ± 0.0015 on 138 floors (z = −1.2), −0.0002 ± 0.0003 on floors at 0.85+, −0.0001 ± 0.0004 on 1+ at 0.70–0.90, −0.0006 ± 0.0006 on 2+ legs and −0.00009 ± 0.00010 on ceilings. None reaches z = 2. On pre-game rows the last third holds 61 outer-bucket floors, 12 of them in the low bucket, which is too few to score.

Named rinks (all rows): at Carolina, the only rink with a steady three-season effect [P], floors hit 95.7% against 91.7% (46 legs, 10 games) and ceilings 92.6% against 94.0% (392 legs). Carolina skaters on the road went over their ceilings more than the model said: 91.0% against 94.1% (178 legs, 10 games, −3.1 ± 1.7). At Florida floors hit 86.5% against 92.5% (37 legs). None of these is large enough to act on.

### 4.5 Game totals and the tail-total booster [V]

Three seasons, 2,578 non-neutral games with at least 20 earlier home games at the rink, bucketed on the host rink's as-of effect at ±0.008.

| Host rink bucket | Games | Goals per game | Both-team SOG | 10+ goals | 9+ goals | 3 or fewer |
|---|---|---|---|---|---|---|
| High | 735 | 6.24 | 55.7 | 7.9% | 16.5% | 12.4% |
| Mid | 1,130 | 6.23 | 55.0 | 6.4% | 18.0% | 12.6% |
| Low | 713 | 6.22 | 55.3 | 8.3% | 18.5% | 13.5% |

The slope of total goals on the rink effect is 1.35 ± 3.38 goals per unit of log effect, which is 0.02 goals for a one-standard-deviation rink. The as-of rink effect barely carries forward into shots either: 0.5 shots between high and low rinks out of 55. A "NO Over 9.5" leg would have hit 92.1%, 93.6% and 91.7% of the time in high, mid and low rinks, with no order to it.

Home and away shot residuals in the same game correlate at −0.14. A scorer who counted generously for both benches would push that above zero; the negative sign is the usual score effect (the trailing team shoots more).

Not tested here: puck-line and team-total tails by rink. The three-season table has total goals only, not goals by team. CLA-151 tested three tail-total markets and found bucket rates no better than the base rate [P].

### 4.6 Independence [V]

Pair correlation of leg results within a game, using each leg's model probability as its mean. A calibration offset adds a small positive term to every figure.

| Leg class | Legs | Same-team correlation | Opposing-team correlation | Same-team double misses, observed / expected | Game-level dispersion |
|---|---|---|---|---|---|
| 90%+ floors | 1,039 | 0.024 ± 0.051 | −0.025 ± 0.037 | 5 / 4.0 of 782 pairs | 0.94 |
| Floors at 0.85+ | 2,501 | 0.017 ± 0.015 | −0.004 ± 0.014 | 47 / 46.4 of 4,112 | 0.97 |
| 1+ at 0.70+ | 7,128 | 0.009 ± 0.006 | −0.001 ± 0.006 | — | 1.03 |
| 2+ at 0.50+ (Dabble-type lines) | 3,956 | 0.031 ± 0.011 | 0.027 ± 0.011 | — | 1.28 |
| NO ceilings at 0.90+ | 12,500 | 0.003 ± 0.004 | −0.002 ± 0.004 | 477 / 378 of 102,179 | 1.12 |
| SOG count residual, every skater | 12,861 | 0.015 ± 0.004 | −0.002 ± 0.004 | — | — |

All rows. On pre-game rows the same-team figures are 0.044 ± 0.077, 0.026 ± 0.020, 0.012 ± 0.008, 0.041 ± 0.014, 0.008 ± 0.006 and 0.020 ± 0.006.

- High floors in one game are independent for practical purposes. On December 26, 40 same-team floor pairs produced no double miss (0.3 expected).
- Near-even lines share a small game-level factor: about 0.03 for teammates and opponents alike, and misses per game vary 28% more than independent legs would. This is the only place where a shared counting factor could be hiding, and it is small.
- The ceiling double-miss excess (477 against 378) is the 0.9-point calibration shortfall squared, not dependence: the correlation is 0.003.
- Real Dabble legs agree in direction. Across 36 games with two or more graded SOG legs (181 pairs), 40 pairs both missed against 31.5 expected. Same-direction pairs: 37 double misses and 38 double hits in 137. Opposite-direction pairs: 17 double hits in 44, against about 19 if independent. The samples are small; the rules use 0.03 as the estimate and 0.10 as a stress value.

For an all-or-nothing slip, positive dependence between two legs in the same direction raises the chance that both hit, so it does not hurt slip accuracy. It matters for two other reasons: an over and an under in one game work against each other, and the same game repeated across many slips concentrates the day's dollars.

### 4.7 Graded Dabble SOG legs [V]

148 graded legs from Blaine's slips on 15 dates: 89 hit, 60.1%. "Less 2.5", the most common leg, hit 43 of 80 (53.8%). The table below uses the 132 legs that carry the slip engine's model probability (`pf`), so its counts are slightly smaller.

| Cut | n | Hit | Engine probability |
|---|---|---|---|
| All | 132 | 59.1% | 64.3% |
| Less 1.5 | 24 | 66.7% | 58.2% |
| Less 2.5 | 75 | 52.0% | 66.3% |
| Less 3.5 | 10 | 80.0% | 73.1% |
| More 1.5 | 20 | 60.0% | 60.3% |
| More 2.5 | 3 | 100% | 58.7% |
| Engine probability 0.75+ | 28 | 50.0% | 79.5% |
| Engine probability 0.65–0.75 | 13 | 38.5% | 69.2% |
| Engine probability 0.55–0.65 | 76 | 68.4% | 60.3% |

Brier is 0.2594 for the engine probability against 0.2417 for a constant 59%, so on these legs the engine's ranking is worse than no ranking. The legs it liked most (0.75 and up) hit half the time. Rink sign does nothing: "less" legs hit 56.5% where the rink term is positive (46) and 57.6% where it is not (59); a generous rink should hurt unders.

Every graded Dabble SOG line was 1.5, 2.5 or 3.5. None was the 0.5 line where the model's 90%+ floors live.

### 4.8 December 26, the unseen day [V]

The rule stage (section 7, corrected version) run on the December 26 feed and graded from the league box. 103 of 566 rule rows belong to skaters who did not dress and are excluded.

| Role or flag | Graded | Hit | Model | Brier |
|---|---|---|---|---|
| `FLOOR_90` | 41 | 90.2% (37) | 92.3% | 0.0871 |
| `FLOOR_85` | 39 | 87.2% (34) | 87.5% | 0.1149 |
| `OVER_80` | 5 | 60.0% (3) | 82.5% | 0.2841 |
| `UNDER_92` | 378 | 95.2% (360) | 95.1% | 0.0443 |
| Floors in the high / mid / low bucket | 13 / 20 / 8 | 84.6% / 90.0% / 100% | 92.1% / 92.6% / 91.8% | — |
| Flag S1 | 10 | 80.0% (8) | 91.3% | 0.1752 |
| Flag S2 | 68 | 95.6% (65) | 95.0% | 0.0419 |
| Unders without a flag | 310 | 95.2% | 95.1% | 0.0448 |

Floors missed by 2.0 points on the day, inside one standard error for 41 legs. The top two anchors per game hit 18 of 20; anchors ranked third or lower hit 19 of 21. The bucket order (high below low) repeats, on 13 and 8 legs. S2 did not separate at all.

### 4.9 Ledger of looks in this brief

About 300 cells were printed across ten passes, about 185 of them rink contrasts, and they overlap heavily. Two candidates are named and counted as tested versions: S1 (new here) and S2 (CLA-241's ceiling flag restated for road skaters). The largest rink contrast found, S1 at z = −1.95, is what the most extreme of that many overlapping looks should look like with no effect present.

## 5. Rule set `cla336.v1`

### 5.1 The topic: rink and official scorer

| Rule | Text | Basis |
|---|---|---|
| R1 | **No rink pricing.** `p_used = p_model` on every SOG leg. The tilted probability is written to the log and nowhere else | Tilt worsens floor Brier by 0.000093 ± 0.000043 [P]; section 4.4 |
| R2 | **No rink promotion or demotion.** The bucket may not move a leg across a threshold, add or drop a leg, or reorder candidates | Section 4.4: signs disagree across rungs |
| R3 | **No rink term in game-level legs.** NHL total, team-total and puck-line legs ignore rink state. Goalie, expected-goal and referee filters are untouched | Section 4.5 |
| R4 | **Neutral sites.** Rink state is `na`; the leg is neither blocked nor helped; the audit row carries `NEUTRAL_SITE_RINK_NA` | 8 floors and 108 ceilings at neutral sites, nothing unusual [V] |
| R5 | **Shadow flags S1 and S2 are logged and never act** (definitions in 5.6) | Sections 4.4, 4.8 |

### 5.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

| Rule | Text |
|---|---|
| K1 | **Inventory.** No SOG series is listed, so no ladder carries a SOG leg. The rule stage marks every row `NOT_LISTED` |
| K2 | **If Kalshi lists one.** YES only, on a `*PROT` market, with Protected Picks on. It is a new category: single-contract paper tests first, no live ticket until Blaine has seen the result and said yes. SOG NO ceilings are blocked (standing rule on ceiling traps; the model overstates them by 0.9 points) |
| K3 | **Capped rung.** If a skater's 1+ rung is at its exposure cap, switch to another skater. Never move to 2+ on the same skater: today's 18 anchors sit at 0.905–0.961 on 1+ and 0.70–0.85 on 2+ |
| K4 | **Independence.** A future SOG leg counts as an ordinary same-game leg. "Same rink" is not a dependence class. Spread SOG legs across games so that no maker haircut for same-game legs is paid on legs that are in fact independent (correlation 0.02 ± 0.05) |
| K5 | **Boosters.** Rink state never adds, removes or reprices a tail-total, team-total or puck-line booster |
| K6 | **Right-tail legs.** No rink boost for 4+ or 5+ SOG breakouts. The production distribution is unreliable above 0.70 on the 3+ rung (6 of 12) |

### 5.3 Dabble 16-leg slips

| Rule | Text | Basis |
|---|---|---|
| D1 | **Anchor.** A SOG "more" leg is an anchor only at p_model ≥ 0.90 on the offered line | 94.0% hit, 654 legs |
| D2 | **Filler.** p_model 0.85–0.90 on the floor rung, or ≥ 0.80 on a 1.5+ line, at most one per slip, and only when the slip cannot reach 16 legs at 0.90 from other markets | 87.9% (928) and 85.8% (155) |
| D3 | **Exclude** every SOG leg below 0.80, which covers all near-even lines | 60.1% realised on 148 legs |
| D4 | **Unders.** Never an anchor. Last-resort filler only at P ≥ 0.92 | −0.9 ± 0.4 at 0.90+; 95.2% at 0.92+ on Dec 26 |
| D5 | **One leg per skater**; no second rung on the same skater | Standing rule |
| D6 | **Per-game cap: two SOG legs.** No over and under from the same game | Section 4.6 |
| D7 | **Per-slip cap: four SOG legs** [POLICY] | Keeps one stat family to a quarter of the slip |
| D8 | **Exactly 16 legs.** The rules never add or remove a leg to change the count | Standing rule |
| D9 | **Rink is never a reason** for any of the above | R1, R2 |

Why D3 matters: sixteen legs at 0.94 all hit 37.2% of the time, at 0.90 18.5%, at 0.85 7.4%. Replacing one 0.94 anchor with a 0.60 near-even SOG leg multiplies the slip's chance by 0.64.

**Relation to CLA-334**, which finished during this run and covers SOG legs from the shot-conversion side. Its independent measurements agree with this brief: 1+ floors at 0.90+ hit 92.8% against a 92.8% claim on 1,002 legs (here 93.3% against 92.8% on 1,039, a window ten days longer at the start); teammates' floor misses correlate +0.016 ± 0.054 (here +0.024 ± 0.051); Dabble SOG legs hit 60.1%. Its caps differ from D6 and D7: it allows two SOG legs per team-game, three per game and up to six on a slip if a 0.5 line exists. Both sets of caps are policy numbers, since the legs are independent either way. Until Blaine picks one, the lint in this brief applies the stricter pair (two per game, four per slip). CLA-334 also found the Dabble no-vig price beats the production model on "less" legs, which supports D4.

### 5.4 Vetoes

Hard vetoes (apply once Blaine approves the Dabble rules): D3, D5, the over-and-under half of D6, and K2's block on SOG NO ceilings. Data-quality holds: a skater with status other than `OK`, or a feed stamped at or after puck drop, produces no row.

There is **no rink veto**. S1 and S2 are flags.

### 5.5 Exposure caps in dollars [POLICY]

- Kalshi SOG: $0 live while the series is unlisted or in its paper phase.
- Dabble: one skater's SOG leg on at most 25% of the day's Dabble dollars, and all SOG legs from one game on at most 50%. With eight $5 slips ($40), that is two slips ($10) per skater and four slips ($20) per game.
- The rink never raises or lowers a cap.

### 5.6 Shadow flags

| Flag | Definition | History | Dec 26 |
|---|---|---|---|
| `S1_HIGH_RINK_THIN_FLOOR` | `FLOOR_90`, bucket high, p_model below 0.93 | 86.3% against 91.5% on 124 legs, 69 games (−5.2 ± 2.7); pre-game 84.9% on 73 | 8 of 10 |
| `S2_ROAD_LOW_HOME_RINK_CEILING` | Under leg, road skater, own home rink e82 ≤ −0.008 | 92.3% against 94.0% on 1,814 ceilings (−1.6 ± 0.6). That history is for first-rung ceilings at 0.90+; the stage flags unders at 0.92+, a stricter set with no history of its own | 65 of 68, same as unflagged |

### 5.7 Combo multiplier efficiency

Nothing here changes a multiplier. Because the rink leaves every leg probability alone, the fair multiple of any ticket is unchanged. The one efficiency point is K4: if SOG legs are ever listed, placing two in one game risks a same-game price haircut on legs that are independent.

## 6. Worked examples (pre-game information only; no December 27 outcome is known here)

### 6.1 Leon Draisaitl, 1+ SOG at Columbus

p_model 0.9606. Road skater. Host rink (Nationwide Arena) e82 = +0.0052; his own rink e82 = +0.0239. v_own = 0.0052 − 0.5 × 0.0239 = −0.0067, bucket mid. Tilted value 0.9596, logged only. Verdicts: Kalshi `NOT_LISTED`; Dabble `ANCHOR_OK` if a 0.5 line is offered. His 2+ rung is 0.845, an `OVER_80` filler on a 1.5 line.

### 6.2 David Pastrnak, 1+ SOG at New Jersey

p_model 0.9175. Prudential Center is the slate's steadiest low rink (e82 = −0.0182, same sign in three of three seasons). v_own = −0.0182 − 0.5 × (−0.0013) = −0.0175, bucket low. The tilt would cut him to 0.9136, the largest move among today's anchors. R1 keeps 0.9175, and history says that is right: low-bucket floors under 0.93 hit 93.3% against 91.4% predicted (163 legs).

### 6.3 A capped rung: Connor McDavid

Suppose McDavid 1+ (0.9431) already sits on two $5 slips, the $10 skater cap of a $40 day. The next slip takes a different skater from a different game at 0.90 or better, for example Jason Robertson (0.9388, Dallas at Montreal). It does not take McDavid 2+ (0.794), which gives up 15 points of hit probability.

### 6.4 Four anchors in one game

Edmonton at Columbus has four `FLOOR_90` candidates: Draisaitl (0.961), McDavid (0.943), Zach Werenski (0.935) and Evan Bouchard (0.913), ranked 1 to 4. D6 allows two of them on a slip. The third SOG leg comes from another game (Cutter Gauthier 0.9608, Jack Hughes 0.9526, Matthew Schaefer 0.9503).

### 6.5 Slip lint, pass and fail

`slip_example_A.json`: Draisaitl, Hughes, Schaefer and Gauthier at 1+ from four games, plus twelve placeholder non-SOG legs at 0.90 that stand in for the rest of the slip. Result: 16 legs, 4 SOG, no violations, all-hit probability 0.236.

`slip_example_B.json`: three Oilers floors (Draisaitl, McDavid, Bouchard), an under from the same game (Max Jones, less 2.5 at 0.981), one illustrative 0.72 under, ten placeholders. Result: `FAIL` with `L1_NOT_16_LEGS`, `L2_SOG_OVER_SLIP_CAP_4`, `L3_SOG_SAME_GAME_OVER_2`, `L4_SOG_OVER_UNDER_SAME_GAME`, `L5_SOG_LEG_BELOW_80`, `L7_SOG_UNDER_BELOW_92`.

### 6.6 Today's Kalshi tickets

Islanders −2.5 NO at 90c is on 14 of 28 tickets, which carry $39.30 of the day's $80.88. UBS Arena's e82 is −0.0005; R3 says the rink is irrelevant and section 4.5 agrees. The audit point is the concentration: 49% of the day's dollars need that one leg.

### 6.7 If a `*PROT` SOG series appears

The feed flips `kalshi_sog_series_seen` to true. "More" rows become `PAPER_ONLY_NEW_CATEGORY_PROT_REQUIRED`, "less" rows `BLOCK_NO_CEILING`. No live leg until the paper test passes section 10 and Blaine approves.

### 6.8 Post-mortem of a missed floor

On December 26 four `FLOOR_90` legs missed. CLA-241's grader found the rink term covered at most 4.1% of any miss margin that day [P]. Under rule P1 (section 9) none is attributed to the rink.

## 7. Prototype

### 7.1 What ran

Three stages ran as inline `jq` on real files. A packaging pass then tested them on constructed fixtures, found nine defects (section 11) and saved corrected bodies with a `_v2` suffix. **The `_v2` bodies are the reference**; both versions and both sets of outputs are kept.

- **Stage 5, rules** (`stage5_rules_v2.jq`): CLA-241 feed → `rules336_v2_<date>.jsonl`. December 27: 371 rows (18 `FLOOR_90`, 35 `FLOOR_85`, 4 `OVER_80`, 314 `UNDER_92`; S2 on 49; S1 on none; all `NOT_LISTED`). December 26: 566 rows.
- **Stage 6, slip lint** (`stage6_sliplint_v2.jq`): slip JSON → `sliplint_examples_v2.jsonl`, identical to the first version's output on both example slips.
- **Stage 7, grader** (`stage7_grade_v2.jq`): rules + CLA-241 post-mortem → `rules336_pm_v2_20261226.jsonl`.

Fixtures (13 skaters over three games, seven slips, a post-mortem file) and expected outputs for both versions are in `tests/`. A Python port (`cla336_rules.py`) and a unittest file that asserts equality with the expected files sit beside them. **Python cannot be executed in this runner, so the port and its tests have never been run**; the `jq` outputs are the reference.

### 7.2 Logic

```
for each skater row in the pre-game feed with status == "OK":
    v      = arena_v_own_k82
    bucket = "na" if neutral_site else "high" if v >= 0.008 else "low" if v <= -0.008 else "mid"
    floor  = highest rung k with p_yes >= 0.90; if none, highest rung k with p_yes >= 0.85
    over   = highest rung k >= 2 with p_yes >= 0.80, if different from floor
    under  = lowest rung k with (1 - p_yes) >= 0.92
    emit one row per leg found:
        role            FLOOR_90 if floor.p >= 0.90 else FLOOR_85; OVER_80; UNDER_92
        p_used          = p_model                     # R1: never the tilt
        kalshi_verdict  = NOT_LISTED unless a SOG series is seen
                          (then PAPER_ONLY_NEW_CATEGORY_PROT_REQUIRED for more, BLOCK_NO_CEILING for less)
        dabble_verdict  = ANCHOR_OK (FLOOR_90) | FILLER_ONLY (FLOOR_85, OVER_80) | FILLER_LAST_RESORT (UNDER_92)
        shadow_flags    = S1 if FLOOR_90 and bucket == high and p < 0.93
                          S2 if under and road skater and own home rink e82 <= -0.008
                          NEUTRAL_SITE_RINK_NA, RINK_STATE_STALE as applicable
        rink_action     = "NONE"; stake_usd_change = 0
rank rows within (game, direction) by p_model descending -> game_dir_rank

lint(slip):
    L0 any leg without a probability
    L1 legs != 16                      L5 any SOG leg with p < 0.80
    L2 SOG legs > 4                    L6 same skater twice
    L3 > 2 SOG legs in one game        L7 SOG under with p < 0.92
    L4 over and under in one game      L8 rink_action other than NONE
    p_all_independent = product of p
    pair factor       = product over same-game SOG pairs of 1 + s * 0.03 * sqrt(q_i q_j / (p_i p_j)),
                        s = +1 same direction, -1 opposite
```

## 8. Shadow-output schema

`cla336.rules.v1`, one row per candidate SOG leg:

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date`, `game_id`, `start_utc`, `venue`, `home`, `away` | string | Identity |
| `athlete_id`, `player`, `team`, `is_home` | string, bool | Skater |
| `stat` | string | `shots_on_goal` |
| `role`, `direction`, `k`, `dabble_line` | string, string, int, number | Leg |
| `p_model`, `p_used`, `p_rink_tilt_info` | number | `p_used` equals `p_model`; the tilt is information only |
| `rink_bucket`, `rink_v_own_k82`, `host_e82`, `own_home_e82`, `neutral_site` | string, number, bool | Rink state |
| `kalshi_sog_series_seen`, `kalshi_verdict` | bool, string | Inventory gate |
| `dabble_verdict` | string | `ANCHOR_OK`, `FILLER_ONLY`, `FILLER_LAST_RESORT` |
| `shadow_flags` | array | S1, S2, `NEUTRAL_SITE_RINK_NA`, `RINK_STATE_STALE` |
| `game_dir_rank` | int | Rank within game and direction |
| `rink_action`, `stake_usd_change`, `prot_required_on_yes` | string, number, bool | Always `NONE`, 0, true |

`cla336.rules.pm.v1` adds `grade_status` (`GRADED`, `DNP`, `NO_BOX`), `actual_sog` and `leg_hit`. `cla336.sliplint.v1` holds `slip_id`, `n_legs`, `n_sog`, `sog_legs`, `violations`, `p_all_independent`, `sog_pair_factor`, `p_all_adjusted`, `verdict`.

## 9. Pre-bet audit and post-mortem use

Pre-bet:

1. Run stage 5 on the slate feed after the last pre-game forecast. Refuse a feed stamped at or after any game's start.
2. Kalshi: assert no ticket leg belongs to a SOG series unless it is a logged paper contract; assert every row has `rink_action == "NONE"`.
3. Dabble: lint each 16-leg slip with stage 6; any violation is shown to Blaine before he places it.
4. Record the day's largest single-leg dollar share across tickets (today 49%).

Post-mortem:

- **P1.** A miss is attributed to the rink only if the rink shift is at least 25% of the miss margin. No miss has reached 5% [P].
- **P2.** Grade every rule row with stage 7 and report hit, model and Brier by role and by flag, as in section 4.8.
- **P3.** Skaters who did not dress are reported separately and never scored as misses.
- **P4.** Keep a running count of S1 and S2 legs for section 10.

## 10. Promotion criteria

Nothing in this brief is live. The house rules apply: Blaine sees it first, single-contract paper tests first, every tested version counted, one untouched holdout, forward t-stat of 3.0 or more.

| Item | To promote | Realistic outlook |
|---|---|---|
| R1–R5 (rink is log-only) | Blaine's acknowledgement; no test needed because nothing changes | Ready |
| D1–D9 (Dabble SOG rules) | Blaine's yes. Then a forward check: `ANCHOR_OK` legs hit 90% or more over at least 150 graded legs, with the date-clustered lower bound above 87% | About 18 anchors a slate, so roughly two weeks of slates |
| S1 as a veto ("needs 0.93 in the high bucket") | At least 150 flagged legs from Dec 27 on; flagged minus unflagged 0.90–0.93 floors with date-clustered t ≤ −3.0; same sign in both halves; holds under the matchup form of the rink term | About 2.5 flags a slate gives about 250 by season end. At the in-sample gap that is t ≈ −2.8, and the in-sample gap is the extreme of many looks. Unlikely |
| S2 | Same test on unders | December 26 showed no gap. Unlikely |
| A SOG leg on a live Kalshi ticket | A `*PROT` series exists; 100 or more paper single contracts; hit rate at or above the protected quote's mid with t ≥ 3.0 against the 90% bar; Blaine's yes | Not possible today |
| Re-opening the rink as a price term | New data only: multi-season play-by-play with shot coordinates or league tracking files | Closed until then |

Stop rule: retire S1 and S2 at the end of the regular season if neither reaches |t| = 2.

## 11. What was verified, what was not, and limits

Verified in this run [V]: every table in section 4 except rows tagged [P]; the three stages on real feeds; the two slip examples.

Not verified:

- The Python port has not been executed.
- Puck-line and team-total tails were not tested against the rink.
- What `pf` in the Dabble extract represents was taken from the CLA-151 README ("model pf"); 17 legs have none.
- No web source was consulted (withheld in this runner). Published work on scorer effects is not cited because it could not be checked.

Limits:

- One season of skater legs, 49 slates, 104 players behind all 90%+ floors. Errors are not clustered by player.
- 36% of the 49-slate rows come from forecast files stamped at or after puck drop. Headline numbers use the 8,260 pre-game rows.
- Everything is relative to the production model, not to a price, because no SOG price exists.
- The Dabble legs are those chosen for slips, so their hit rate reflects selection as well as the market.
- The ±0.008 bucket and K = 82 were chosen in CLA-151 on overlapping data.
- Correlations use model probabilities as means, so they are biased slightly upward.
- A rink effect cannot identify a scorer. It also absorbs how the home team plays at home.

Defects found by the packaging pass in the first version of the stages, all fixed in the `_v2` bodies unless noted. I re-ran the corrected stages on the real feeds and compared row by row.

| # | Stage | Defect | Effect on real output |
|---|---|---|---|
| 1 | 5 | The floor was the highest rung at 0.85 or more, so a skater at 0.96 on 1+ and 0.86 on 2+ lost his 1+ anchor | December 26: one skater (Matthew Schaefer) moves from `FLOOR_85` at 2+ to `FLOOR_90` at 1+ plus `OVER_80`; 565 rows become 566. Section 4.8 uses the corrected output, which now matches the independent count of 41 floors. December 27: none |
| 2 | 5 | Rank within a game was sorted on the rounded probability | Tie order only: 10 rows on December 27, 22 on December 26, none among the top two anchors of a game today |
| 3 | 5 | A missing home-rink value raised flag S2 (in `jq`, null compares below any number) | None |
| 4 | 5 | A missing tilt or missing rung list stopped the whole slate | None |
| 5 | 5 | A probability of 0.89996 prints as 0.9 while keeping role `FLOOR_85` | Documented, not changed: roles use the unrounded value |
| 6 | 6 | Only the exact label `shots_on_goal` was recognised, so a slip labelled `SOG` passed every rule | Example slips unchanged |
| 7 | 6 | Crash on a zero probability in a pair, a missing leg list or a missing probability | Fixed; adds `L0_LEG_MISSING_P` |
| 8 | 6 | A missing probability counted as below the floors; two missing names counted as one player | Fixed |
| 9 | 7 | A numeric skater id failed the join | None |

No figure in sections 4.2 to 4.7 depends on the stages; those come from the analysis passes on `legs336.jsonl`, which define the floor as the highest rung at 0.90 or more.

## 12. Files

All under `research/claude_architect/reports/CLA-336_scripts/`:

| File | Content |
|---|---|
| `legs336.jsonl` | 12,861 skater-games with pre-game flag, rung probabilities, floor and ceiling rungs, rink terms |
| `res_A_calibration.jsonl` | Section 4.2 and 4.3 |
| `res_B_dependence.jsonl` | Section 4.6 |
| `res_C_rink_cells.jsonl`, `res_C2_thirds_wf.jsonl`, `res_S1_thin_floor.json` | Section 4.4 and 5.6 |
| `res_T_totals.json` | Section 4.5 |
| `res_D_dabble.json` | Section 4.7 |
| `res_F_forward_dec26.json`, `rules336_pm_v2_20261226.jsonl`, `res_G_grade_v2_20261226.json` | Section 4.8 |
| `rules336_v2_20261227.jsonl`, `rules336_v2_20261226.jsonl` | Rule-stage output, corrected version (the files without `_v2` are the first version) |
| `slip_example_A.json`, `slip_example_B.json`, `sliplint_examples_v2.jsonl` | Section 6.5 |
| `build_legs336.jq`, `an_*.jq` | The extract and analysis programs, one line each, as run |
| `stage5_rules_v2.jq`, `stage6_sliplint_v2.jq`, `stage7_grade_v2.jq` | Reference stages (first versions kept beside them) |
| `tests/` | Fixtures and expected outputs for both versions, plus a defect set |
| `cla336_rules.py`, `test_cla336_rules.py` | Python port and tests, never executed |
| `README.md` | Inputs, the command for every program, what ran |
