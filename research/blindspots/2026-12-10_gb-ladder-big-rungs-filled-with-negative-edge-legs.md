# Dec 10 GB ladder: GB500 and GB1000 were built almost entirely from legs our own model prices below the Kalshi ask; the placer skipped the dec10_hp fee screen (2026-12-10, pass 131)

**Claim:** The five GB rungs use disjoint leg sets: 271 unique legs, with zero legs shared between any two tickets. The builder spent the positive-edge legs on GB50 and GB100. Then it filled the bigger payout rungs with legs our own raw model rates below the ask:
- GB1000: 61 of 61 legs.
- GB500: 69 of 71 legs.
- GB250: 27 of 53 legs.

The dec10_hp fee screen (0af8b41a8, fixed by BUG-031) requires raw p - ask > fee on every leg. It would have dropped 37 of 53 legs on GB250 and every leg on GB500 and GB1000 that matters. DEC10B passed that screen (pass 129). The GB placer evidently did not run it.

**Evidence** (data/real_kalshi_combos.jsonl, last 5 rows, accept_fill_reconstructed, e10722675):

| ticket | legs | model_p < ask | edge <= taker fee | mean model_p - ask | prod(model_p) | prod(ask) | raw EV at filled mult | all-in |
|---|---|---|---|---|---|---|---|---|
| GB50 | 47 | 0 | 11 | +0.0184 | 0.04498 | 0.01773 | 2.63 | $1.044 |
| GB100 | 39 | 0 | 9 | +0.0197 | 0.02075 | 0.00882 | 1.98 | $1.048 |
| GB250 | 53 | 27 | 37 | -0.0013 | 0.00337 | 0.00354 | 0.95 | $3.580 |
| GB500 | 71 | 69 | 69 | -0.0168 | 0.00045 | 0.00168 | 0.21 | $2.292 |
| GB1000 | 61 | 61 | 61 | -0.0178 | 0.00025 | 0.00086 | 0.26 | $1.974 |

- Fee per leg is 0.07*ask*(1-ask), the same proxy dec10_hp uses.
- Every leg's model_source is model_rerun_nba_2026-12-10.json with p_cal null, so all of these are raw probabilities.
- No ticket repeats a player-market at two thresholds, and no leg appears on opposite sides across tickets.

**Why it matters:**
- $4.27 (GB500 + GB1000) went on tickets where every leg, or all but two, is negative edge by our own model. Counting GB250, $7.85 of today's $10.99 open risk sits on tickets with raw-model EV below 1.
- Pass 130 showed the repeat orders landed on exactly these three tickets.
- This is not "long parlays lose". The defect is that rung size was set by a payout target and then filled with whatever legs were left after the good ones were used. Blaine's Dec 8 7:19 PM PT words: "I think I'm going to many legs again I probably need to do like a 10-50x". Standing orders read that as the fewest, highest-probability legs. A 61-leg ticket made of negative-edge legs is the opposite.

**Reproduction:**
```
python3: for each of the last 5 jsonl rows, count legs with model_p < side_ask,
and legs with model_p - side_ask < 0.07*ask*(1-ask);
compute prod(model_p)*filled_allin_mult.
```

**Money at stake:**
- Today: $4.27 to $7.85 at raw EV 0.21 to 0.95.
- Raw model p has been overconfident before (standing target 2), so true EV is likely lower.
- Forward: every ladder run built this way.

**Confidence:** high on the counts and the screen bypass. The placer script is not in the repo, so the disjoint-partition mechanism is inferred from the leg sets alone.

**Concrete tests:**
1. **Bugs:** locate the GB ladder placer and route its pool through guards.pool_filter (the dec10_hp fee screen). Add a test that fails if any placed leg has raw p - ask <= fee, and a test that fails if a rung is built after the positive-edge pool runs out.
2. **Bet Placer and Strategy Lab:** a rung may be placed only if every leg passes the fee screen and raw EV >= 1. If the pool can't fill a rung, skip the rung. Don't pad it.
3. **Results & Grading:** at settlement, grade GB500 and GB1000 leg hit rates against ask. This is a free out-of-sample check of whether negative raw edge legs underperform the ask.
