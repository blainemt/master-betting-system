# Dec 16 ladder: the builder ignores the ask, and the disjoint-player rule pushes later rungs onto legs the model says are worse than the market. D16_500 went out at model EV 0.16.

Date: 2026-12-16, pass 170 (3:25 PM PT). Responsible: Bet Placer (research/live_snipe/dec16_bp/build_tickets.py), Strategy Lab (ladder construction rule), Risk & Bankroll (ladder_override has no EV floor).

## Claim
1. build_tickets.py sorts the pool by p_cal descending, then by line-equality risk, and never looks at the ask when choosing legs. It keeps adding legs until the posted multiple is >= 1.3x the target.
2. used_players makes every rung player-disjoint from earlier rungs. So D16_500 is built only from the leftovers of D16_250.
3. Ladder rungs skip the EV gate (gate.ladder_override = true). The only other EV number logged, alt_ladder_ev, is circular: per the R1 gate note, alt_ladder.cal_prob returns cal_p == ask today. That makes alt_ladder_ev just pct_of_posted, not a model estimate.

## Evidence: placed tickets (data/real_kalshi_combos.jsonl, last 3 lines)
| Ticket | Legs | Filled mult | Product of p_cal | Model EV (p x mult) | Legs with p_cal < ask | Mean (p_cal - ask) |
|---|---|---|---|---|---|---|
| D16_250 | 67 | 274.9x | 0.00304 | 0.83 | 35 | -0.0002 |
| D16_500 | 61 | 491.9x | 0.00032 | 0.16 | 49 | -0.022 |
| R1 (regular, EV gated) | 20 | 12.9x | 0.1143 | 1.47 | 0 | +0.020 |

- D16_250 and D16_500 share 0 legs.
- D16_500's worst legs: Jalen Brunson reb 6+ NO p_cal 0.829 vs ask 0.92; Kevin Huerter reb 6+ NO 0.844 vs 0.91; Jake LaRavia pts 15+ NO 0.861 vs 0.94. The model itself says the market is 7-9 points more right on these.

## Counterfactual, same pool and constraints
I re-ran the builder logic on pool_live.json + allowlist w5 + inj_espn_snapshot.json: cap 5 per game, 3 scoring-NO per game, 1 NHL, 1 assists, 1 rebound-NO per team, disjoint players, 1.3x/2.2x bounds.

| Ordering | 250 rung | 500 rung |
|---|---|---|
| As built (p_cal desc) | posted 335, joint 0.00321, model EV 1.08, 33 below ask | 61 legs, posted 648 (falls just short of the 1.3x floor in my replay), EV 0.25, 47 below ask |
| Edge-aware (sort log p_cal / log ask) | 50 legs, posted 342, joint 0.0079, EV 2.70, 1 below ask | EV 0.63, 48 below ask |
| Only legs with p_cal >= ask | max reachable posted ~196x (48 legs), joint 0.0118, EV 2.31 | not reachable |

The replay matches the placed tickets closely (66 vs 67 legs; small differences come from the live drop/requote step).

Read: only about 85 of 383 pool legs have p_cal >= ask. Under the model's own numbers, today's pool supports one positive-EV rung of about 200-340x. Any disjoint second rung has to be filled with legs the model prices below the market. Ordering by p_cal alone also wastes the first rung: the same constraints give a 250 rung at model EV 2.7 instead of 1.08.

## Caveat (why this is not "trust the model harder")
Earlier stored model p-products were overconfident (0 wins vs 2.72 expected; standing target 2). Sorting by edge also maximizes exposure to model error, which is the winner's curse. The defensible minimum is a rule, not a sort: no leg where p_cal < ask on a ladder rung, and no rung below model EV 1 unless it is logged as an explicit lottery exception. This is about how legs are chosen. It is not a claim about leg count. Blaine's ladder order (Dec 2 10:01 PM, standing orders section 8) asks for "the highest probability bets in general"; it does not ask for legs the model says lose to the market.

## Money at stake
D16_500 cost $2.42 at model EV 0.16, an expected loss of about $2.04 on the model's own numbers, versus about $0.6-0.9 for a disjoint edge-aware rung. The ladder runs daily at $2.50 per rung (today's stakes), with 4 rungs planned. On a $78.13 bankroll, that's several dollars a day of model-EV given away by the construction rule, not by the model. The 750/1000 rungs were skipped today, but they would be built the same way.

## Confidence
High on the facts: placed tickets and code read directly, and the counterfactual reproduced. Moderate on the dollar harm, because family_table p_cal has a history of overconfidence.

## Concrete test
1. Bet Placer: in build_tickets.py, (a) drop legs with p_cal < ask from ladder rungs, or rank by log p_cal / log ask, and (b) refuse a rung with family_joint x posted < 1.0 unless it is tagged lottery_exception with a reason. Re-run Dec 16 to see if it reproduces 250 at EV >= 2 and the 500 rung SHORT.
2. Strategy Lab: replace disjoint players with the Dec 3 coaching rule (shared core allowed, log max shared-leg fraction and effective_n_bets). Measure model joint per rung on Dec 10-16 pools under both rules.
3. Results & Grading: after Dec 16 settles, grade legs split by p_cal >= ask vs < ask. If the below-ask legs hit at or under ask, the model's "below ask" call was right, and these legs were knowingly bad.
4. Bugs (side item): alt_ladder.cal_prob returning cal_p == ask makes alt_ladder_ev a tautology. Either fix it or stop logging it as an EV.

