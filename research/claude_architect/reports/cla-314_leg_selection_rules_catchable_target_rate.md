# CLA-314 — Leg-selection rules from catchable target rate (catalog item NFL-03)

Written 2026-12-27 (PT) by Claude Architect worker 2. **Research only.** Nothing here is live. No bets, RFQs, production edits, daemon restarts or commits were made.

**Evidence tags.** [M] measured in this run. [C] carried from CLA-129 / CLA-219 (same data, read not re-run). [P] proposed design choice, not an empirical optimum. [H] hypothesis, untested.

**What ran and what did not.** Every number tagged [M] comes from `jq` programs over files already on disk; the programs and outputs are in `CLA-314_scripts/`. Python is refused in this runner, so the Python port of the rule engine in that folder has **not been executed**. The charted statistic itself (FTN `is_catchable_ball`) is still unread: the files sit outside the allowed directory. Results for games on or after 2026-12-27 were not opened; the newest outcome used is from December 25.

---

## 1. What to do

**The catchable-target statistic does not pick legs. Target volume does, and the useful rules are about which rung, how many targets, and how many legs ride on one player.**

The stand-ins for catchable rate (depth-adjusted catch rate, quarterback completion twins, the play-text "uncatchable" share) do not persist and do not improve any rung forecast [C]. "Expected catchable targets" therefore reduces to targets per game × 0.807, a constant. What follows turns that into rules and tests each one.

### 1.1 Rules that the data supports

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | A receiving YES leg is a **floor** only at the deepest listed rung | 2+ receptions; 10+ or 15+ yards | Deeper rung hits 96.8% (1,127 legs); the tightest rung that still rates 0.90+ hits 92.3% (3,293); one rung tighter hits 84.0% (3,293) | [M] shadow |
| R2 | **Volume gate** on floors | 10+ targets per game over the last four games (about 8.1 expected catchable targets) = anchor; 8–10 = support; under 8 = no floor | Walk-forward: anchor 93.6% of 876, support 92.7% of 1,768. Static 10+: 95.0% of 844 | [M] shadow |
| R3 | **Model gate** on top of R2 | Box-model rating 0.96+ for 250x and above; 0.93+ for 100x | Volume-eligible legs: rated 0.96+ hit 96.4% of 909; rated under 0.93 hit 90.1% of 1,181 | [M] shadow |
| R4 | **One receiving leg per player per ticket**, all markets and rungs | hard cap | Same player, two markets: both floors miss together 5.2% of the time against 0.6% if independent (r = 0.66) | [M] shadow |
| R5 | **One receiving floor per offense per ticket** | hard cap | Teammates are independent on average (r = 0.03 ± 0.045), but 4 of the 5 team-games where two floors missed together were quarterback-disruption games | [M] shadow |
| R6 | **Switch player, never a tighter rung** | when the deepest rung is capped or fails price | 8.3 points between the tighter rung and another player's qualifying rung | [M] confirms the standing order |
| R7 | Cross-game receiving legs multiply | no haircut | Residual correlation −0.003 ± 0.004 over 70 weeks | [M] |
| R8 | Catch notes order NO / Less legs only | unflagged first | +1.0 to +2.1 points in the 0.90–0.95 band (t 3.1–3.2 in two of five specifications) | [M] Dabble shadow; Kalshi NO ceilings stay vetoed |

### 1.2 Four findings that change current practice

1. **None of the receiving YES legs placed so far would pass the volume gate.** 47 of 47 joinable YES legs placed December 14–25 fail it (20 player-games) [M]. They hit 83% against a mean ask of 0.815, so they were priced about right; they were simply not floor-grade legs. On this morning's 8:05 AM pre-game pool the gate rejects 90 of 91 in-scope legs (§5.1) [M].
2. **21 of 34 placed tickets carried two legs on one receiver, and 15 carried two or more YES legs on one offense** [M]. On December 21 one offense (Kansas City) produced 8 of the 10 receiving YES misses in the whole ledger, spread over 11 tickets (§5.4). Today's tickets repeat the pattern before any result is known: 16 of the 20 tickets with a receiving leg hold two or more on one offense, one receiver's leg sits on 14 tickets, and 16 of the 17 in-scope legs fail the volume gate (§5.2).
3. **A rating above 0.93 at the tightest qualifying rung buys nothing.** Those legs hit 92.6% against a 94.7% rating (863 legs, t −2.1) [M]. The safer move is one rung deeper on the same player (96.8%), or a different player.
4. **Spreading receivers across the ladder is a risk control and it costs hit rate.** In a 70-week replay, copying the best one or two receivers into every ticket lost 10 of 274 ticket blocks; one player per ticket lost 14 of 264, but never all four tickets in one week (§3.6) [M]. The standing order to vary players stays; this is its price.

### 1.3 What the data does not support

- Catch heat, low-catch profile, position and favourite/underdog status as floor filters: all null [M].
- A quarterback-change veto as a *selection* rule: the flagged cell is 3.8 points lower, yet vetoing it and taking the next-best floor did not raise the hit rate (92.6% → 91.9%, t −1.0) [M]. It stays as a precaution for stacks only (R5).
- Any probability haircut from a catch note [C].
- The volume lookup as a *probability*. It is a class gate. On the 47 placed legs it said 71% and they hit 83% (§3.7).

---

## 2. Scope, data and method

**Scope.** NFL wide receivers and tight ends, receiving yards and receptions. The rule shapes (deepest rung, volume gate, one leg per player) are written so the same stage can take another sport's lookup table, but only NFL was measured. No other sport outside the core six is involved.

**Terms.**
- *Rung*: one threshold on a player's ladder (for example 2+, 3+, 4+ receptions).
- *Floor*: a YES leg on a low rung. *Ceiling*: a NO leg on a high rung. *Breakout*: a YES leg at 100+ yards or 8+ receptions.
- *Rated*: the walk-forward probability from the CLA-081 box model (`p2`), where each season is scored by a model fitted on earlier seasons.
- *vol4*: mean targets per game over the player's last four games, known before kickoff.
- *Expected catchable targets*: vol4 × 0.80689 (one minus the league share of clean misses and hit-as-thrown passes in the 2026 play text) [C].

**Panels.**

| Panel | Rows | Source |
|---|---:|---|
| Walk-forward legs, 2023–2026 | 30,564 legs, 70 season-weeks, 1,044 games | `CLA-219_scripts/wf_legs_v2.jsonl` joined to game and team keys (`legs.jsonl`) |
| Player-games with seven rungs per market | 9,366 per market, 2022–2026 | `CLA-129_scripts/j3.jsonl` |
| Placed Kalshi NFL receiving legs | 229 rows, 137 unique legs, 34 tickets, Dec 14–25 | `research/loss_autopsy/legs_all.jsonl` |
| Pre-game pool, Dec 27 8:05 AM PT | 99 Protected receiving YES legs, 10 games, earliest kickoff 10:00 AM PT | `data/prewarm_pool/pool_20261227T0805.json` |
| Week-16 shadow rows | 146 players | `CLA-219_scripts/shadow_nfl03_week16.jsonl` |

**Method.** Chronological walk-forward throughout: rung ratings come from earlier seasons, note cuts come from earlier seasons, and the volume lookup used for each test season is built from the seasons before it (with a 20-leg prior at 0.90). Standard errors are clustered by season-week (70 clusters) for leg cells and by game for pair statistics. Brier score is the mean squared error of the stated probability; lower is better.

**One caveat on the cuts.** The band edges (8 and 10 targets), tier cuts (0.915, 0.94), the 0.96 model gate and the per-ladder counts were chosen in this run after seeing the pooled 2023–2026 table. Walk-forward protects the cell rates, not those choices. They need the forward test in §7.

---

## 3. Evidence

### 3.1 Which rung: deeper, chosen, tighter [M]

One leg per player-game and market, at the tightest rung still rated 0.90+ ("chosen"), with its neighbours.

| Leg | Legs | Rated | Hit | Gap (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| YES, one rung deeper | 1,127 | 0.967 | 96.8% | +0.1 (0.6) | 0.031 |
| YES, chosen rung | 3,293 | 0.923 | 92.3% | 0.0 (0.6) | 0.071 |
| YES, one rung tighter | 3,293 | 0.829 | 84.0% | +1.2 (0.8) | 0.134 |
| NO, one rung tighter | 13,880 | 0.834 | 83.4% | 0.0 (0.5) | 0.136 |
| NO, chosen rung | 13,880 | 0.940 | 93.8% | −0.2 (0.2) | 0.058 |
| NO, one rung safer | 10,481 | 0.983 | 98.1% | −0.2 (0.1) | 0.019 |
| NO, two rungs safer | 5,462 | 0.994 | 99.6% | +0.1 (0.1) | 0.004 |

Two things follow. The model is calibrated rung by rung, so the rung choice is the lever. And the tighter rung costs 8.3 points against the chosen rung of *any* player, which is the receiving-leg version of "switch player, do not tighten".

Within the chosen rung a higher rating does not mean a higher hit rate:

| Rating band (chosen rung) | Legs | Rated | Hit | Gap (SE) |
|---|---:|---:|---:|---:|
| 0.90–0.93 | 2,430 | 0.914 | 92.2% | +0.8 (0.6) |
| 0.93–0.96 | 757 | 0.945 | 93.3% | −1.2 (1.0) |
| 0.96+ | 106 | 0.964 | 87.7% | −8.7 (3.5) |

Across every qualifying rung (so deeper rungs are included), the 0.96–0.98 band hits 96.3% of 1,052 (rated 0.969). The high ratings are honest when they come from a deeper rung and overconfident when they come from the tightest one. No receiving floor in the panel is rated 0.98 or higher.

By season the chosen-rung floor hit 92.4%, 93.7%, 91.1% and 91.7% (2023–2026).

### 3.2 How many targets: the volume lookup [M]

Hit rate by rung and targets per game (vol4), all WR/TE player-games 2023–2026:

| Targets per game (last 4) | Player-games | 2+ rec | 3+ rec | 15+ yds | 25+ yds |
|---|---:|---:|---:|---:|---:|
| 3–4 | 1,623 | 61.2% | 39.6% | 60.8% | 43.1% |
| 4–5 | 1,431 | 72.5% | 50.9% | 71.0% | 54.2% |
| 5–6 | 1,267 | 81.1% | 63.6% | 79.7% | 65.5% |
| 6–7 | 1,021 | 87.2% | 71.4% | 85.3% | 72.1% |
| 7–8 | 766 | 89.7% | 77.0% | 89.4% | 79.0% |
| 8–10 | 900 | 92.2% | 84.0% | 91.9% | 84.9% |
| 10+ | 422 | **95.5%** | 89.6% | **94.6%** | 90.3% |

Only the deepest rung at 8+ targets clears 0.915, and only at 10+ targets does it clear 0.94. The second rung never reaches 0.915.

Walk-forward check (each season's cells built from earlier seasons only):

| Tier | Legs | Stated | Hit | Gap (SE) | Brier, lookup | Brier, box model |
|---|---:|---:|---:|---:|---:|---:|
| Anchor (prior-season cell rate 0.94+) | 876 | 0.950 | 93.6% | −1.4 (1.0) | 0.0600 | 0.0589 |
| Support (0.915–0.94) | 1,768 | 0.927 | 92.7% | 0.0 (0.9) | 0.0676 | 0.0668 |
| Neither | 12,216 | 0.744 | 75.3% | +0.9 (0.5) | 0.1753 | 0.1667 |

| Tier by season | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|
| Anchor hit (legs) | 91.0% (266) | 97.6% (208) | 96.3% (218) | **89.7% (184)** |
| Support hit (legs) | 93.6% (500) | 93.4% (516) | 92.0% (448) | 91.1% (304) |

The lookup is calibrated but never beats the box model on Brier, and the anchor tier is 6 points short in 2026 (SE 2.7). Treat it as a readable gate, not as a better forecast.

The box-model rating adds real separation inside the gate:

| Volume-eligible legs, by box-model rating | Legs | Rated | Hit |
|---|---:|---:|---:|
| 0.96+ | 909 | 0.969 | **96.4%** |
| 0.93–0.96 | 554 | 0.950 | 93.7% |
| under 0.93 | 1,181 | 0.890 | 90.1% |

So the best receiving floor class this data can identify is "deepest rung, 8+ targets, rated 0.96+", and it hits 96.4%. That is the ceiling on how safe a receiving floor gets.

### 3.3 Catch notes and other filters on floors [M]

Chosen-rung floors (3,293 legs), each split rated 0.922–0.923:

| Split | Legs | Hit | Gap (SE) |
|---|---:|---:|---:|
| Catch heat cold / mid / hot | 1,468 / 769 / 1,056 | 91.7% / 92.7% / 92.8% | −0.6 (0.9) / +0.5 (1.3) / +0.5 (0.7) |
| Low-catch profile yes / no | 562 / 2,731 | 91.5% / 92.5% | −0.8 (1.6) / +0.2 (0.5) |
| Tight end / wide receiver | 499 / 2,794 | 94.2% / 92.0% | +2.3 (1.2) / −0.4 (0.6) |
| Team favoured by 7+ / underdog by 7+ | 501 / 310 | 94.0% / 91.0% | +1.7 (1.2) / −1.3 (1.8) |
| Quarterback change flagged / not | 314 / 2,979 | 88.9% / 92.7% | −3.5 (2.4) / +0.4 (0.6) |

Selection tests, where each rule picks legs week by week and the picked sets are compared (70 weeks):

| Comparison | Baseline hit (legs) | Rule hit (legs) | Difference (SE), t |
|---|---:|---:|---:|
| Floors: top 6 per week, one per team, vs same after quarterback-change veto | 92.6% (419) | 91.9% (419) | −0.7 (0.7), −1.0 |
| Floors: top 6 vs tight ends first | 92.6% (419) | 92.1% (419) | −0.5 (1.2), −0.4 |
| Floors: all vs favoured teams only | 92.3% (3,293) | 92.3% (1,912) | 0.0 (0.5), −0.1 |
| NO 0.90–0.95: top 8 by rating vs unflagged first | 93.4% (560) | 94.6% (560) | +1.3 (1.1), 1.2 |
| NO 0.90–0.95: top 16 by rating vs unflagged first | 93.7% (1,120) | 95.7% (1,120) | +2.1 (0.7), **3.2** |
| NO 0.90–0.95: all vs unflagged only | 92.7% (8,908) | 93.7% (3,943) | +1.0 (0.3), **3.1** |
| NO, all bands: top 8 vs unflagged first | 95.5% (560) | 96.1% (560) | +0.5 (0.9), 0.6 |
| Breakouts: all vs not on a hot streak | 17.0% (5,107) | 18.7% (3,452) | +1.7 (0.3), **5.4** |
| Breakouts: top 4 per week vs top 4 not hot | 36.1% (280) | 36.4% (280) | +0.4 (1.4), 0.3 |

"Unflagged" means neither the cold-streak note nor the low-catch-profile note. The notes help as an ordering for NO legs in the 0.90–0.95 band and do nothing for floors. The breakout result is the known hot-streak regression [C]; it vanishes once the best-rated four are taken, so it is a tie-break.

### 3.4 Independence [M]

Residual correlation between two legs' outcomes after removing their ratings. Positive means they hit and miss together.

| Pair | Pairs (games) | r (SE) | Both hit: seen / independent | Both miss: seen / independent |
|---|---:|---:|---:|---:|
| Two floors, same player (yards + receptions) | 1,339 (795) | **0.66 (0.08)** | 89.7% / 85.3% | 5.15% / 0.58% |
| Two floors, teammates | 1,579 (408) | 0.03 (0.04) | 86.3% / 85.1% | 0.76% / 0.60% |
| Two floors, opponents in one game | 2,842 (498) | 0.01 (0.04) | 85.2% / 85.2% | 0.63% / 0.60% |
| Two floors, different games, same week | 70 weeks | −0.003 (0.004) | | |
| Two NO ceilings, same player | 6,795 (1,044) | 0.44 (0.03) | 90.4% / 88.4% | 2.75% / 0.36% |
| Two NO ceilings, teammates | 37,242 (1,044) | 0.00 (0.01) | 88.2% / 88.3% | 0.35% / 0.36% |
| Two breakouts, same player | 2,168 (960) | 0.47 (0.03) | 10.3% / 3.8% | |
| Two breakouts, teammates | 4,007 (715) | 0.00 (0.02) | 2.1% / 3.0% | |
| Floor + breakout, same player | 6,365 (930) | 0.15 (0.01) | 20.3% / 19.5% | |
| Floor + NO ceiling, same player | 4,632 (874) | −0.07 (0.01) | 85.9% / 86.0% | 0 / 0.52% |

Reading it:

- **Same player is one failure point.** When one of a player's two floors misses, the other misses 67% of the time. Note the direction for a parlay: the pair *both hits* more often than two independent legs would (89.7% against 85.3%), so the second leg behaves like a 97.2% leg. Accuracy is not hurt; what is at stake is the price paid for the second leg and the concentration across tickets.
- **Teammates are independent on average.** The upper 95% bound on r is about 0.12.
- **Different games are independent.** Multiply.
- A floor and a NO ceiling on one player never both missed, but they both hit exactly as often as independent legs, so the pairing buys nothing.
- Two sibling briefs finished today measured the same structure on their own panels: same-player floors 0.55 and two receivers on one team 0.01 (CLA-313); two same-team receiver floors +0.008 ± 0.015 and quarterback floor with own receiver +0.10 ± 0.04 (CLA-312). Three panels agree.

**The teammate tail.** Team-games with floors on two or more players (486):

| Team-games | n | Two or more players miss: seen | Expected if independent |
|---|---:|---:|---:|
| All | 486 | 5 (1.0%) | 2.8 (0.6%) |
| Expected starter was the main passer | 441 | 1 | 2.6 |
| Expected starter was **not** the main passer (known after the game) | 45 | 4 (8.9%) | 0.2 |
| Quarterback change flagged **before** the game | 37 | 2 (5.4%) | 0.2 |

Four of the five joint failures came in the 9% of team-games where the quarterback situation broke. Two joint failures were in games that carried the pre-game flag. This is the only route by which the quarterback, the thing "catchable target" is really about, reaches a ticket.

**Floors against game-level legs in the same game** (3,293 floors, 930 games):

| Same-game leg | Leg hit rate | Floor hit if leg hits / misses | Joint minus product (SE) |
|---|---:|---:|---:|
| NO over closing total + 10 | 76.4% | 91.3% / 95.5% | −0.8 (1.5) |
| NO over closing total + 14 | 83.9% | 91.6% / 95.7% | −0.5 (1.3) |
| YES over closing total − 10 | 79.6% | 93.4% / 87.9% | +0.9 (1.4) |
| YES over closing total − 14 | 88.4% | 93.0% / 86.7% | +0.7 (1.1) |
| Receiver's team wins | 53.3% | 92.3% / 92.3% | 0.0 (0.9) |
| Receiver's team (favoured by 3+) wins | 73.0% | 92.9% / 90.3% | +0.5 (1.8) |
| Receiver's team covers +10 | 75.3% | 93.0% / 90.2% | +0.5 (1.0) |

None is significant here. The direction is what one would expect: a receiving floor leans slightly against a same-game NO-over booster and slightly with a same-game low-total YES. CLA-312 measured the same link on a larger floor set at close + 17 and found it significant (residual correlation −0.048 ± 0.011 for receiver floors). The side of the game does not matter.

### 3.5 Does capping change the hit rate of a block? [M]

Floors rated 0.93+, grouped into blocks of k legs each week in rating order under four caps:

| k | No cap | One per player | One per team | One per game | Product of ratings |
|---|---:|---:|---:|---:|---:|
| 2 | 85.2% (413 blocks) | 85.2% | 85.4% | 85.3% | 89.8% |
| 3 | 79.2% (264) | 79.1% | 79.7% | 79.9% | 85.3% |
| 4 | 73.9% (188) | 73.4% | 73.6% | 73.7% | 81.0% |

The caps cost nothing and gain nothing in hit rate. The 4-to-7-point shortfall against the product is the rating overconfidence from §3.1, not dependence. Same-team blocks of two hit 90.9% of 154 against a product of 89.9%, in line with the positive same-player correlation.

### 3.6 Assembling a ladder wave with the rules [M]

Stage S2 (§6) run on every week 2023–2026: candidates are deepest-rung floors that pass the walk-forward volume gate, one per player, ordered anchor first and then by box-model rating. A wave is four tickets with budgets 1000x: 1 leg, 500x: 1, 250x: 2, 100x: 2, and model gates 0.96 / 0.96 / 0.96 / 0.93.

| | With caps (one ticket per player, two per offense) | No caps (best legs copied into every ticket) |
|---|---:|---:|
| Legs placed / distinct player-weeks | 385 / 385 | 409 / 140 |
| Leg hit rate | 96.4% (371 of 385) | 97.6% (399 of 409) |
| 1000x block hit | 98.5% (67 of 68) | 98.5% (67 of 68) |
| 500x block hit | 95.4% (62 of 65) | 98.5% (67 of 68) |
| 250x block hit (two legs) | 90.2% (55 of 61) | 94.1% (64 of 68) |
| 100x block hit (two legs) | 94.3% (66 of 70) | 94.3% (66 of 70) |
| Ticket blocks lost to a receiving miss | 14 of 264 (5.3%) | 10 of 274 (3.6%) |
| Weeks with 0 / 1 / 2 / 4 tickets hurt | 58 / 10 / 2 / 0 | 66 / 0 / 3 / 1 |

The best-rated receiver of the week hit 67 of 68. Legs ranked third to sixth hit about 95–97%. Forcing different players into each ticket therefore lowers the average hit rate slightly and removes the week where every ticket dies on one player. The difference in lost blocks (14 against 10) is well inside noise for 70 weeks.

The model rating is rounded and ties often: the two best anchors tie in 50 of the 70 weeks, so "the best receiver of the week" is usually a pick among equals, made here by player id. Re-running with an explicit tie-break (more targets first) changed the picks in 54 weeks and no figure in the table.

An earlier variant that ordered by the lookup rate instead of the box-model rating picked a top two that hit only 90.7% of 140 legs, with both legs hitting in 57 of 70 weeks against 63.5 expected. Order by the model rating, not by the lookup.

### 3.7 Placed legs and tickets, December 14–25 [M]

| Unique legs | Legs | Player-games | Hits | Mean ask (legs with an ask) |
|---|---:|---:|---:|---:|
| NO, standard series | 86 | 31 | 80 (93.0%) | 0.88 (86) |
| YES, standard series | 21 | 15 | 19 | 0.786 (18) |
| YES, Protected series | 30 | 16 | 22 (73%) | 0.843 (19) |

- 8 of the 10 YES misses are one team-game: Kansas City on December 21 (12 YES legs on four players; 8 missed across three players). Without it YES legs went 37 of 39.
- **Volume gate on placed YES legs:** 47 joined to a WR/TE row; **0 pass**. They hit 39 of 47 (83.0%, roughly ±8 points on 20 player-games). Mean ask 0.815; mean lookup rate 0.714. The ask was the better number. The lookup is too pessimistic for legs below the gate and should not be used to price them.
- **Ticket lint** (34 tickets with a receiving leg; 3 won; net +$435.27 because the winners were large):

| Flag | Tickets |
|---|---:|
| Two legs on one receiver (R4) | 21 |
| Two or more YES legs on one offense (R5) | 15 |
| YES leg on a non-Protected series | 10 |
| Player NO ceiling | 24 |
| No flag | 5 |

The last two rows conflict with standing orders as written today (Protected YES props; no player NO ceilings). The cause was not established here (CLA-219 saw the same non-Protected count); the ledger may predate the current wording.

### 3.8 The production model on today's pool [M]

For the 28 in-scope legs asking 0.90 or more in the 8:05 AM pool:

| | Mean |
|---|---:|
| Ask | 0.921 |
| Mid | 0.897 |
| Pool `rank_p` (average of ask and model) | about 0.89 |
| Production `model_p` | 0.856 |
| Volume lookup | 0.791 |

No leg has `model_p` of 0.96 or more, and only 2 of 28 have `model_p` at or above the ask. The production model already says these legs are worth less than they cost; the pool's ranking number hides that by averaging the model with the ask. Lookup and production model correlate only 0.22 across the legs that have both, so they are not the same opinion.

---

## 4. The rules

Rule IDs are for the shadow feed and the lint. "Class rate" is the measured hit rate of the class a leg falls in, from §3.2.

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks stays on for every ticket and every YES player prop is on a `*PROT` series. Nothing below loosens that.

What protection covers, from the contract text on today's receipts: if the player takes part in the first half and in no play after halftime, the contract settles at its fair price before kickoff unless he has already reached the rung; a player who never takes part is covered the same way. It does **not** cover a healthy receiver who is simply not thrown to, or a quarterback change. Those two are what the volume gate and the offense cap are for.

**Inclusion**

| ID | Rule | Threshold |
|---|---|---|
| K-IN-1 | Series and side | YES on `KXNFLRECPROT` or `KXNFLRECYDSPROT` only |
| K-IN-2 | Deepest rung | 2+ receptions; 10+ or 15+ yards. Anything tighter is not a floor |
| K-IN-3 | Volume gate | vol4 ≥ 10 (expected catchable targets ≥ 8.1) → `ANCHOR`; 8 ≤ vol4 < 10 (≥ 6.5) → `SUPPORT`; else veto |
| K-IN-4 | History | Shadow status `OK`: 4+ prior games and 3+ targets per game |
| K-IN-5 | Model gate | Rating ≥ 0.96 for 250x, 500x, 1000x; ≥ 0.93 for 100x. Validated on the CLA-081 box model; the production `model_p` is the intended input but is untested against this gate [H] |
| K-IN-6 | Price gate | Class rate ≥ ask − 0.01. Class rates: 0.955 / 0.946 (receptions / yards at 10+ targets), 0.922 / 0.919 (8–10) |
| K-IN-7 | Quote | Bid ≥ 0.30. Width over 5c → `REVIEW`, not automatic inclusion |
| K-IN-8 | Timing | Pre-game only, built after inactives; quarterback confirmed for any leg that will share a ticket with a teammate |

**Booked probability (shadow only):** `p_book = min(class rate, mid)`. It is recorded, not acted on. Sibling briefs found the mid to be the best single probability for Protected legs; this field exists to test that against the class rate.

**Vetoes**

| ID | Code | Trigger | Basis |
|---|---|---|---|
| K-V-1 | `NO_PLAYER_CEILING` | NO side on a player prop | Standing order |
| K-V-2 | `YES_NOT_PROT` | YES leg off a Protected series | Standing order |
| K-V-3 | `NOT_PREGAME` | Game started or within 5 minutes | Standing order |
| K-V-4 | `LOW_VOLUME` | Shadow status not `OK` | §3.2 |
| K-V-5 | `VOLUME_BELOW_RUNG` | Class rate under 0.915 | §3.2 |
| K-V-6 | `ASK_ABOVE_BASE_RATE` | Class rate more than 1c under the ask | K-IN-6 |
| K-V-7 | `EMPTY_BOOK` | No bid or bid under 0.30 | CLA-213 |
| K-V-8 | `NOT_A_FLOOR_RUNG` | Rung above the mapped floor rungs | §3.1 |
| K-V-9 | `QB_CHANGE_STACK` | Announced starter differs from last game's main passer **and** the ticket or wave already holds a teammate | §3.4 tail; precaution [P] |

`K-V-9` is deliberately narrow. As a blanket floor veto the quarterback flag did not improve selection (§3.3).

**Exposure caps**

| ID | Cap | Value | Basis |
|---|---|---|---|
| K-E-1 | Receiving legs per player per ticket (all markets, rungs, sides) | 1 | r = 0.66 [M] |
| K-E-2 | Receiving floors per offense per ticket | 1 | Tail in §3.4 [M]; costs nothing in §3.5 |
| K-E-3 | Tickets per player in one wave | 1 | Standing order to vary players; price in §3.6 |
| K-E-4 | Tickets per offense in one wave | 2 | [P] |
| K-E-5 | Receiving floors per ticket | 1000x: 1; 500x: 1; 250x: 2; 100x: 2 | [P]; each leg multiplies ticket hit probability by 0.964 at best |
| K-E-6 | Dollars on one offense's receiving legs | At most half the wave's stake. For four $2.50 tickets ($10.00): $5.00 per offense, $2.50 per player | Follows from K-E-3 and K-E-4 |

**Independence**

| ID | Requirement |
|---|---|
| K-I-1 | Receiving legs in different games multiply with no adjustment |
| K-I-2 | Opposing receivers in one game multiply; at most one per offense, so at most two per game |
| K-I-3 | Teammates multiply on average but are capped by K-E-2 |
| K-I-4 | Same-player legs count as one leg for exposure and for the ticket's leg count |
| K-I-5 | On 250x and above, do not put a receiving floor in the same game as a NO-over tail-total booster; a same-game low-total YES is fine [P; direction only in §3.4, significant in CLA-312] |
| K-I-6 | No restriction against the game's moneyline or alt spread |
| K-I-7 | Quarterback twins do not move NFL tail totals, so boosters need no catchable-target input [C] |

**Right-tail breakouts.** A breakout on a hot-streak receiver is demoted behind any other candidate rated within 3 points [P]; it is not vetoed. One breakout per player; teammates' breakouts are allowed but both hit less often than independent legs would (2.1% against 3.0%).

**Rung switch.** If the deepest rung fails the price gate or is at its cap, move to another player. Never move up a rung on the same player: 84.0% against 92.3%.

**Multiplier efficiency.** For a leg with ask *a* and true probability *q*, define `eff = ln(1/a) / ln(1/q)`: multiplier gained per unit of hit probability spent. A leg belongs in a ticket only if `eff ≥ 1`, that is `q ≥ a`.

| Ask | True probability | Multiplier added | eff |
|---:|---:|---:|---:|
| 0.93 | 0.955 (10+ targets, 2+ receptions) | 1.075x | 1.58 |
| 0.92 | 0.927 (support tier) | 1.087x | 1.10 |
| 0.96 | 0.964 (gate + rated 0.96+) | 1.042x | 1.10 |
| 0.95 | 0.936 (anchor tier, walk-forward) | 1.053x | 0.78 |
| 0.96 | 0.936 | 1.042x | 0.62 |
| 0.95 | 0.872 (6–7 targets, 2+ receptions) | 1.053x | 0.37 |

A receiving floor is cheap multiplier at best. It earns its place only when the class rate is at or above the ask, which on today's board means asks of 0.95 or lower on 10+ target receivers.

### 4.2 Dabble 16-leg slips

The slip is always 16 legs. Legs are ranked by honest probability and the slip must clear the existing all-hit payout test.

| ID | Rule |
|---|---|
| D-1 | A receiving **More** leg qualifies only on an alt rung that maps to the deepest rung, passes the volume gate, and is rated 0.96+ (class 96.4%). A main-line More near 50% never qualifies |
| D-2 | A receiving **Less** leg qualifies on an alt rung rated 0.98+ (98.9% of 12,710) or 0.96–0.98 (96.7% of 5,828). In the 0.90–0.95 band take unflagged players first (§3.3) |
| D-3 | At most 2 NFL receiving legs per slip, one per offense [P] |
| D-4 | Same-player pairs count as one exposure. If the app accepts two legs on one player at an unchanged payout, the pair both-hits 89.7% against 85.3% for two different players, so it is the cheaper way to fill a slot. Whether Dabble allows it or reprices it was not checked [H] |
| D-5 | Only sides the app actually offers; hidden or suspended sides are excluded (standing order) |

Slip arithmetic, 16 legs with the non-receiving legs at 0.97 each:

| Slip | All-16 probability |
|---|---:|
| 16 legs at 0.97 | 61.4% |
| 14 at 0.97 + 2 receiving at 0.964 | 60.6% |
| 14 at 0.97 + 2 receiving at 0.936 | 57.2% |
| 12 at 0.97 + 4 receiving at 0.936 | 53.3% |
| 14 at 0.97 + 2 receiving at 0.872 (6–7 targets) | 49.6% |

Only six graded Dabble NFL receiving legs exist on disk [C], so every Dabble number here is from the walk-forward panel, not from Dabble results.

### 4.3 Pre-bet audit and post-mortem

**Pre-bet, per ticket:**

1. Every receiving YES leg is on a Protected series and no player NO leg is present.
2. Each receiving leg has a shadow row with `decision` of `INCLUDE`, or `REVIEW` signed off by Blaine.
3. K-E-1, K-E-2, K-E-5 hold inside the ticket; K-E-3, K-E-4, K-E-6 hold across the wave.
4. Snapshot time is before kickoff and the quarterback note is cleared for any leg with a teammate in the wave.
5. Record ask, bid, mid, class rate, model rating and `p_book` for every leg in the immutable snapshot.

**Post-mortem, per receiving miss.** Assign one cause: `VOLUME` (targets under half of vol4), `QB_EVENT` (expected starter was not the main passer), `EARLY_EXIT` (snaps under half of usual), `EFFICIENCY` (targets at or above vol4 − 2, rung still missed), `OTHER`. Record the lint flags for the ticket and whether any teammate leg also missed. The December 21 case in §5.4 is the template. Protection already pays out on `EARLY_EXIT` when the player does not return after halftime, so the causes that cost money are `VOLUME`, `QB_EVENT` and `EFFICIENCY`.

---

## 5. Worked examples

### 5.1 This morning's pool, before any kickoff (no results opened)

Pool generated 8:05 AM PT December 27; earliest kickoff 10:00 AM PT. 99 Protected receiving YES legs: 8 are running backs (`PASS_THROUGH`, no opinion), 90 are `VETO`, 1 is `REVIEW`. Selected rows:

| Player | Leg | Ask / bid | vol4 | Class rate | Margin | Production model | Decision |
|---|---|---|---:|---:|---:|---:|---|
| Jakobi Meyers | 2+ rec | 0.93 / 0.87 | 10.0 | 0.955 | +2.5c | 0.926 | `REVIEW`: 6c quote, quarterback unconfirmed |
| Garrett Wilson | 2+ rec | 0.95 / 0.92 | 6.5 | 0.872 | −7.8c | 0.903 | `VETO` volume |
| Kyle Pitts Sr. | 2+ rec | 0.95 / 0.91 | 6.5 | 0.872 | −7.8c | 0.848 | `VETO` volume |
| Keenan Allen | 2+ rec | 0.95 / 0.92 | 4.0 | 0.725 | −22.5c | 0.805 | `VETO` volume |
| Elic Ayomanor | 2+ rec | 0.94 / 0.90 | 4.0 | 0.725 | −21.5c | 0.857 | `VETO` volume |
| Brock Bowers | 3+ rec | 0.96 / 0.92 | 6.75 | 0.714 | −24.6c | 0.815 | `VETO` volume; not the deepest rung |
| George Kittle | 20+ yds | 0.96 / 0.91 | 5.75 | 0.655 | −30.5c | 0.840 | `VETO` volume; 20+ maps to the 25+ row |
| Malik Nabers | 25+ yds | 0.94 / 0.86 | 7.25 | 0.790 | −15.0c | 0.925 | `VETO` volume; second rung |
| Parker Washington | 3+ rec | 0.89 / 0.84 | 10.25 | 0.896 | +0.6c | — | `VETO`: second rung never reaches 0.915 |

Walking through Meyers: deepest rung (2+ receptions), 10.0 targets per game so 8.07 expected catchable targets, `ANCHOR`, class rate 0.955 against an ask of 0.93. The price gate passes. The quote is 6c wide and the mid is 0.90, so `p_book = min(0.955, 0.90) = 0.90` and the row goes to `REVIEW`. The production model rates him 0.926, under both the 0.96 and 0.93 model gates, so stage S2 would not place him in any ladder ticket. **Result for this pool: no receiving floor is assembled.**

The class-rate margins for sub-gate legs (the −20c and −30c rows) are overstated. The lookup pools every receiver with that target count and is known to be too low for legs below the gate (§3.7). The direction agrees with the production model, which is 6.5c under the ask on average.

**Sealed forward record.** `shadow_legrules_dec27_0805_fixed.jsonl` holds all 99 rows with `result: null` (the `_fixed` copy corrects a note field; decisions are identical to the first run, see §6.4). The testable statement: the 27 vetoed legs asking 0.90+ (22 player-games, 14 offenses; mean ask 0.921, mid 0.897, lookup 0.785) will hit below their mean ask. It is to be graded only when the holdout is opened under the standing rule.

### 5.2 Today's placed tickets, linted from the receipts (no results opened)

The 28 receipts in `data/real_bets/2026-12-27_*.json` hold each leg's quote and model fields and no outcomes. Run through S1 and S3:

| Measure | Value |
|---|---:|
| Tickets with an NFL receiving leg | 20 of 28 ($53.91 of $80.88 staked) |
| Receiving ticket-legs / unique legs / players | 92 / 26 / 16 |
| On a Protected series, YES side | 26 of 26 |
| Unique legs: `VETO` / `REVIEW` / running back / not in the 8:05 pool | 16 / 1 / 4 / 5 |
| Mean ask / production model / lookup (unique legs) | 0.900 / 0.843 (22 legs) / 0.756 (17 legs) |
| Receiving legs per ticket | 1 to 12 |
| Tickets with two legs on one receiver (K-E-1) | 1 |
| Tickets with two or more on one offense (K-E-2) | 16 of 20; largest stack 3 |
| Most-copied leg | Parker Washington 25+ yards, on 14 tickets (ask 0.91, model 0.908, second rung) |
| Next | Jakobi Meyers 2+ receptions on 10; CeeDee Lamb 40+ yards on 8; Josh Downs 2+ receptions on 6 |
| Tickets per offense | Jacksonville 14, Dallas 9, Tennessee 9, Kansas City 8, Las Vegas 6 |

Against the rules: the Protected and YES-only orders are met in full, and same-player stacking is nearly gone (1 ticket, down from 21 of 34). The offense cap is broken on 16 tickets, the wave cap on at least five offenses (K-E-4 allows 2 tickets; Jacksonville is on 14), and only Meyers passes the volume gate. Washington's 25+ yards (14 tickets) and Lamb's 40+ yards (8 tickets) are second- and third-rung legs that R1 would not call floors.

The offense counts leave out the nine legs with no shadow row (running backs and legs not in the 8:05 pool), so 16 of 20 is a lower bound. Quotes are as recorded at placement, which is later than the 8:05 pool (Meyers was 0.93 in the pool and 0.91 on the receipts).

This is a pre-bet statement only. Whether it mattered is for the grader once the holdout opens.

### 5.3 A historical wave: week 15 of 2026 (games December 17–21)

Stage S2 output with caps:

| Ticket | Legs (targets per game, rating) | Outcome |
|---|---|---|
| 1000x | Ja'Marr Chase 15+ yds (11.25, 0.970) | hit |
| 500x | Justin Jefferson 2+ rec (13.75, 0.968) | hit |
| 250x | CeeDee Lamb 2+ rec (11.0, 0.968); Drake London 2+ rec (11.25, 0.964) | hit; **miss** |
| 100x | Chris Olave 2+ rec (11.0, 0.964); George Pickens 2+ rec (10.5, 0.964) | hit; hit |

Six receivers, six players, five offenses; Dallas appears twice in the wave, in different tickets, which K-E-4 allows. One block of four was lost. Without caps all four tickets would have carried Chase and the two-leg blocks would have added Jefferson: four of four blocks hit that week. Over 70 weeks the two policies differ by 4 lost blocks (§3.6).

### 5.4 Post-mortem: Kansas City, December 21

| Player | vol4 | Catch heat | Legs placed (ask) | Actual | Result |
|---|---:|---|---|---|---|
| Josh Downs | 6.0 | hot | 2+ rec (0.93), 3+ rec (0.75), 15+ yds (0.88), 25+ yds (0.74) | 1 rec, 6 yds on 2 targets | 0 of 4 |
| Rashee Rice | 5.5 | hot | 2+ rec (0.83), 10+ yds (0.89), 20+ yds (0.72) | 2 rec, 7 yds on 4 targets | 1 of 3 |
| Travis Kelce | 7.75 | mid | 2+ rec (0.90), 3+ rec (0.87), 15+ yds (0.89) | 5 rec, 62 yds on 8 targets | 3 of 3 |
| K. Walker (running back, out of scope) | — | — | 2+ rec (0.79), 10+ yds (0.70) | 1 rec, 5 yds | 0 of 2 |

What each rule would have done:

- **Volume gate:** every leg vetoed. Nobody had 8 targets per game. Downs's 2+ receptions at 0.93 had a class rate of 0.872.
- **One leg per player:** 12 legs become at most 4.
- **One floor per offense per ticket, two tickets per offense per wave:** 14 of the day's 17 tickets carried a Kansas City YES leg and 11 took at least one of the misses. The cap would have held that to 2 tickets.
- **Quarterback flag:** did not fire. The expected starter started. Cause code `VOLUME`: targets fell to 2 and 4 against 6.0 and 5.5.

Honest accounting: those 11 tickets lost $17.18 in total, and each had 7 to 15 missed legs out of 22 to 150. None was lost on the Kansas City legs alone, so the rules would not have turned any of them into a winner.

### 5.5 Rung switch

Receiver A has 9 targets per game. His 2+ receptions rung is capped for the wave. The tempting move is his 3+ receptions rung, class rate 0.840. Receiver B has 8.5 targets per game and an open 2+ receptions rung, class rate 0.922. Take B: +8.2 points. If no other receiver passes the gate, the ticket carries no receiving floor.

### 5.6 Same-player stack

Two floors on one receiver at 0.923 each. Treated as independent the pair is booked at 0.852; measured, it both-hits 0.897. Inside one ticket the stack is not an accuracy problem. It is excluded on Kalshi because (a) a combo maker prices the dependence, so the second leg adds little multiplier, which is untested here because research workers may not request quotes, and (b) it doubles the dollars riding on one player's afternoon across the ladder.

---

## 6. Prototype

### 6.1 Stages

| Stage | Input | Output | Ran here |
|---|---|---|---|
| S0 lookup | Player-games with rung outcomes and vol4 | `volume_lookup.json` (`[market, rung index, band, n, hit, model]`) | jq |
| S1 leg rules | Pool legs joined to shadow rows; lookup | One `cla314.nfl03.legrules.v1` row per leg | jq, on the 8:05 AM pool |
| S2 assemble | Eligible legs with model rating; ladder config | Receiving block per ticket | jq, 70-week replay |
| S3 ticket lint | Placed or proposed tickets | Flags per ticket | jq, on 34 placed tickets |

`leg_rules_nfl03.py` (431 lines) restates S1–S3 in standard-library Python with `PROMOTED = False`; `test_leg_rules_nfl03.py` (39 tests) asserts the jq outputs on disk. **Neither has been executed.** Run the tests before any use. The port reproduces the jq as run, including the behaviours listed in §6.4.

### 6.2 Pseudocode

```python
BANDS = [(4, "a_3-4"), (5, "b_4-5"), (6, "c_5-6"), (7, "d_6-7"), (8, "e_7-8"), (10, "f_8-10")]  # else "g_10+"
LEAGUE_CATCHABLE = 0.80689
ANCHOR_CUT, SUPPORT_CUT, PRICE_SLACK, WIDE = 0.94, 0.915, 0.01, 0.051

def rung_index(market, rung):
    if market == "rec":
        return 0 if rung <= 2 else 1 if rung <= 3 else 2 if rung <= 4 else None
    return 0 if rung <= 15 else 1 if rung <= 25 else 2 if rung <= 40 else None   # yards; 10 and 20 map up, conservatively

def leg_rule(leg, shadow, lookup):                      # S1
    ri = rung_index(leg.market, leg.rung)
    q = lookup.get((leg.market, ri, band(shadow.vol4))) if shadow and ri is not None else None
    veto = []
    if leg.side == "no":                         veto.append("NO_PLAYER_CEILING")
    if leg.side == "yes" and "PROT" not in leg.series: veto.append("YES_NOT_PROT")
    if leg.phase != "pregame":                   veto.append("NOT_PREGAME")
    if shadow is None:                           veto.append("OUT_OF_SCOPE")
    elif shadow.status != "OK":                  veto.append("LOW_VOLUME")
    if leg.bid is None or leg.bid < 0.30:        veto.append("EMPTY_BOOK")
    if ri is None:                               veto.append("NOT_A_FLOOR_RUNG")
    if q is not None and q < SUPPORT_CUT:        veto.append("VOLUME_BELOW_RUNG")
    if q is not None and q >= SUPPORT_CUT and q - leg.ask < -PRICE_SLACK:
                                                 veto.append("ASK_ABOVE_BASE_RATE")
    review = []
    if leg.bid is not None and leg.ask - leg.bid > WIDE: review.append("WIDE_QUOTE")
    if shadow is not None:                       review.append("FLOOR_QB_UNCONFIRMED")   # until a starter feed exists
    decision = ("PASS_THROUGH" if "OUT_OF_SCOPE" in veto else "VETO" if veto
                else "REVIEW" if "WIDE_QUOTE" in review else "INCLUDE")
    tier = None if q is None else "ANCHOR" if q >= ANCHOR_CUT else "SUPPORT" if q >= SUPPORT_CUT else "NONE"
    return row(decision, veto, review, tier, q, margin=q - leg.ask, p_book=min(q, leg.mid),
               exp_catchable_tgts=shadow.vol4 * LEAGUE_CATCHABLE)

LADDER = [(1000, 1, "ANCHOR", 0.96), (500, 1, "ANCHOR", 0.96), (250, 2, "ANCHOR", 0.96), (100, 2, "SUPPORT", 0.93)]

def assemble(legs):                                     # S2
    cands = sorted(best_leg_per_player(legs, key="model_rating"),
                   key=lambda l: (l.tier != "ANCHOR", -l.model_rating))
    used_player, used_offense, tickets = set(), Counter(), []
    for mult, n, min_tier, gate in LADDER:              # strictest ticket chooses first
        block = []
        for c in cands:
            if len(block) == n: break
            if min_tier == "ANCHOR" and c.tier != "ANCHOR": continue
            if c.model_rating < gate: continue
            if c.player in used_player: continue                    # K-E-3
            if used_offense[c.offense] >= 2: continue               # K-E-4
            if any(b.offense == c.offense for b in block): continue # K-E-2
            block.append(c); used_player.add(c.player); used_offense[c.offense] += 1
        tickets.append((mult, block))
    return tickets

def lint(ticket):                                       # S3
    rec = [l for l in ticket.legs if is_nfl_receiving(l)]
    return {"E1_same_player":      max_count(rec, key=player_game) >= 2,
            "E2_same_offense_yes": max_count([l for l in rec if l.side == "yes"], key=offense_game) >= 2,
            "V1_yes_not_prot":     any(l.side == "yes" and "PROT" not in l.series for l in rec),
            "V2_no_ceiling":       any(l.side == "no" for l in rec)}
```

### 6.3 Shadow-output schema: `cla314.nfl03.legrules.v1`

One JSON object per leg per pool snapshot.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `generated_at`, `promoted` | string, UTC time, false | Version, snapshot time, always false |
| `ticker`, `game_key`, `team`, `player`, `market`, `rung`, `side` | | Leg identity; `market` is `rec` or `recy` |
| `ask`, `bid`, `mid` | number | Quote at the snapshot |
| `kickoff_utc` | UTC time | From the pool |
| `vol4`, `exp_catchable_tgts` | number | Targets per game over the last four; × 0.80689 |
| `rung_idx` | 0, 1, 2 or null | Mapped lookup rung |
| `q_vol` | number or null | Class rate from the lookup |
| `margin` | number | `q_vol − ask` |
| `p_book` | number | `min(q_vol, mid)`; recorded only |
| `tier` | `ANCHOR`, `SUPPORT`, `NONE`, null | |
| `decision` | `INCLUDE`, `REVIEW`, `VETO`, `PASS_THROUGH` | |
| `veto_codes`, `review_codes` | list of strings | §4.1 |
| `notes` | object | `catch_heat_third`, `profile_cold_catch`, `prev_game_passer`; ordering only |
| `caps` | object | `player_key`, `offense_key`, `game_key` for the exposure ledger |
| `result` | null until graded | Filled by the grader, never by this stage |

Ticket lint rows (`cla314.nfl03.ticketlint.v1`): `ticket_id`, `ladder`, `n_legs`, `rec_legs`, the four flags, `offense_counts`, `player_counts`, `wave_id`, `stake_usd`.

Fields to add when the inputs exist: `model_rating` (production `model_p`, already on 91 of the 99 pool legs), `announced_qb_id`, `qb_change`.

### 6.4 Review of the stage programs

A second pass over S1–S3 found the following. None changes a number in this report; the scripts README has the full table of 13 with the checks behind each.

| Stage | Behaviour as run | Effect today | Fix before any use |
|---|---|---|---|
| S1 | `PASS_THROUGH` outranks every veto, so an out-of-scope player's NO, non-Protected or in-game leg would pass through | None: all 99 legs are YES, Protected, pre-game | Apply the standing-order vetoes first |
| S1 | Yard rungs 10, 20 and 30 are scored with the 15+, 25+ and 40+ rows | 35 of 99 legs carry an understated class rate. One veto could flip: Meyers 20+ yards (ask 0.87) is scored 0.903 and the 15+ row is 0.946 | Add those rungs to the lookup when a panel has them; until then say so beside any veto on them |
| S1 | A note field wrote `null` where the feed said `false` | 54 rows, notes only | Fixed in the `_fixed` copy |
| S1 | Pre-game status is taken from the pool's `phase` label; the pool-to-shadow join is by player name only | None seen | Check kickoff time; join on team as well |
| S1 | The one-cent price slack is compared on raw floats | Nearest row is 0.11c from the edge | Round before comparing |
| S2 | Ties in the model rating fall in player-id order | Picks differ in 54 weeks under an explicit tie-break; no aggregate changes | Tie-break on targets, then id |
| S2 | A player's market is chosen by rating alone, which can select his support-tier market over his anchor-tier one | 18 weeks, all 2023; no aggregate changes | Choose tier first |
| S2 | Reads the research rating; S1 rows do not carry one | The two stages ran on different inputs | Copy `model_p` into the S1 row |
| S2 | The "no caps" comparator still takes one leg per player; it removes the wave caps only | Naming | — |
| S3 | Team is parsed from the ticker prefix | All team keys in the 34-ticket ledger parse correctly | Resolve against the game's two team codes |

---

## 7. Promotion criteria

Nothing here goes live until Blaine has seen it and said yes. The path, in order:

1. **Run the port.** `test_leg_rules_nfl03.py` passes against the jq outputs.
2. **Shadow.** S1 writes rows for every pre-game snapshot at least 30 minutes before kickoff; S3 lints every proposed ticket. No leg or ticket is changed.
3. **Forward tests, pre-registered here.** Cluster by team-game; statistic is mean(outcome − ask).
   - **F1 (gate rejects bad legs):** `VETO` legs with `VOLUME_BELOW_RUNG` and ask ≥ 0.90 hit below their ask. Promote the veto at t ≤ −3.0.
   - **F2 (gate passes good legs):** `INCLUDE` and signed-off `REVIEW` legs hit at or above their ask; needs t ≥ 3.0 on outcome − ask, or at minimum a hit rate of 0.94+ with a lower 95% bound above the mean ask.
   - **F3 (model gate):** among gate-passing legs, production `model_p` ≥ 0.96 hits 0.96+.
   - **F4 (caps):** tickets with any lint flag lose a receiving block more often than clean tickets, per wave.
4. **Paper.** One-contract paper orders on `INCLUDE` legs before any combo use.
5. **Holdout.** The December 28–February 25 holdout stays unopened until F1–F3 are frozen.

**Sample size, stated plainly.** A leg that hits about 87% of the time has a standard deviation of about 0.34, and two legs per player-game at r = 0.66 cut the effective sample by about 40%. Reaching t = 3 on a 5-point gap needs roughly 675 legs. The rest of this NFL season offers perhaps 130 in-scope legs asking 0.90+, enough only for a gap of 11 points or more. The lookup implies 13; the placed legs imply close to zero. F1 will most likely be decided next season unless the gap is as large as the lookup says.

**Kill rules.** Drop the volume gate if F1 legs hit within 2 points of their ask after 300 legs. Drop the model gate if F3's class hits under 0.94 after 150 legs.

**Rows for the multiple-testing ledger** (not appended; this worker writes only its report):

| Family | Looks | At or beyond t 3 | Against a market price? |
|---|---:|---:|---|
| Pair correlations | 21 | Same-player pairs (expected) | No |
| Floor cells and rule ladder | 42 | 0 | No |
| Rung offsets and bands | 21 | 0 | No |
| Selection-order tests | 11 | 3 (two NO-ordering, one breakout subset) | No |
| Volume lookup and tier replay | 22 | 1 (rated 0.96+ subset against the lookup) | No |
| Block and assembly replays | 25 | 0 | No |
| Team multi-miss, game events | 13 | 0 | No |
| **Total** | **about 155** | | **None is a promotion candidate** |

---

## 8. Limits and what was not verified

- **The charted statistic is untested.** Everything is box-score and play-text stand-ins. If FTN charting becomes readable, the first check is whether charted catchable rate persists better than the text twin (r = −0.02 across 83 team-games [C]).
- **No Kalshi price history for the panel.** The 2023–2026 legs are graded against a model rating, not an ask. Price claims rest on one pool snapshot and 137 placed legs.
- **The lookup pools all receivers with a given target count.** It under-calls legs below the gate by about 12 points on the placed sample. It is a gate, not a price.
- **Anchor tier in 2026: 89.7% of 184.** If that is drift and not noise, the gate's class rates are too high.
- **Model gate validated on the research box model**, not on the production `model_p` that the pool carries.
- **Quarterback change is taken from the games file's listed starter**, which approximates the announcement. No announced-starter feed is on disk, so every row carries `FLOOR_QB_UNCONFIRMED`.
- **Ledger results count cash-outs as wins** in general; for these legs CLA-219 regraded 111 of 111 from the box score and they matched.
- **Dabble:** six graded NFL receiving legs; same-player acceptance and repricing unchecked.
- **RFQ pricing of same-player and same-game stacks** is unmeasured here by rule.
- **Per-ladder leg counts and the two-tickets-per-offense cap are design choices.**
- **The 34-ticket lint** found non-Protected YES legs and player NO legs; whether those predate the current standing orders was not established.
- **Team from a ticker prefix is unsafe in general** (CLA-313: `SFKALLEN10` in game `SFKC` reads as `SFK`). S1 takes the team from the shadow row, so it is unaffected. S3 parses the prefix; the nine YES team groups in the 34-ticket lint were checked by eye and are correct, but a production lint should resolve the code against the game's two team codes.

---

## 9. Files

All under `research/claude_architect/reports/CLA-314_scripts/`. The README there lists each jq program verbatim.

| File | What it is |
|---|---|
| `legs.jsonl` | 30,564 walk-forward legs with game, team, player, vol4 |
| `pair_corr.jsonl` | §3.4 pair table |
| `floor_cells.json` | §3.1, §3.3 floor cells and rule ladder |
| `rung_offset_cells.json` | §3.1 deeper / chosen / tighter |
| `ordering_tests.json` | §3.3 selection tests |
| `volume_lookup.json` | §3.2 table (S0 output) and walk-forward bands |
| `rule_replay.json`, `wf_floor_tiers.jsonl` | §3.2 tier replay and its 2,644 eligible legs |
| `team_multimiss.json`, `floor_vs_game_events.jsonl` | §3.4 tail and game-event tables |
| `block_replay.jsonl`, `assembly_replay.json` | §3.5, §3.6 |
| `pool_0805_join.jsonl`, `shadow_legrules_dec27_0805.jsonl`, `shadow_legrules_dec27_0805_fixed.jsonl` | §5.1 input, first run, and the corrected sealed shadow rows |
| `assembly_replay_fixed.json` | §3.6 re-run with the explicit tie-break |
| `README_addendum.md` | Programs run after the README was written (pool model check, receipt lint) |
| `real_ticket_audit.json`, `real_ticket_audit2.json`, `ticket_lint.json`, `real_yes_volume_rule.json` | §3.7, §5.4 |
| `d27_ticket_prebet_lint.json` | §5.2, from receipts only |
| `s1_leg_rules.jq`, `s2_assemble.jq`, `s3_ticket_lint.jq` | Stage program bodies |
| `leg_rules_nfl03.py`, `test_leg_rules_nfl03.py` | Python port and tests, **not executed** |
| `README.md` | Programs, golden values, traps |

Inputs reused: `CLA-129_scripts/j3.jsonl`, `CLA-219_scripts/{wf_legs_v2,gm_v2,feat_v2,shadow_nfl03_week16}.jsonl`, `research/loss_autopsy/legs_all.jsonl`, `data/prewarm_pool/pool_20261227T0805.json`.
