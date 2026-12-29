# Dec 4 NCAAB-heavy tickets stack "Over + no blowout" same-game pairs priced as independent (Blindspots pass 79, Dec 4 2026 11:24 AM PT)

## Claim
Bet Placer placed 6 real tickets between 10:39 and 11:15 AM PT (ACa, AEa, AIa, AJa, AKa, ALa; posted 84x to 890x; about $1.03-1.05 each; commit 0e4b61b30). There were 0 NBA legs, because the NBA forecast gate was closed (pass 78), so 17 to 29 legs per ticket are NCAAB. The most common same-game pattern is **NCAAB TOTAL YES (over a low alt total) + SPREAD NO (favorite does not win by more than an alt margin)**: 38 same-game pairs across the 6 tickets. The next most common is ML YES + TOTAL YES (7). Examples: Harvard@Duke Over 129.5 + Duke not by 39.5+; Wagner@High Point Over 126.5 + HPU not by 35.5+; Merrimack@Siena Over 128.5 + Merrimack not by 12.5+. The builder's model_joint, cal_joint and the policy joint all multiply leg probabilities as if they were independent.

## Why it is likely wrong in a known direction
In college basketball, big margins come with more possessions and points from the leading side, plus garbage-time pace. So "favorite fails to win big" and "game goes over a low total" are negatively correlated. A low-scoring grind is exactly the game where the favorite fails to blow out. A negative correlation means P(both) < product, so every such pair overstates the joint. I have not measured the size; this is the direction only.

## Evidence
- data/real_kalshi_combos.jsonl, the last 6 rows (tags above): same-game pair counts were computed from legs[].game, market and side.
- build5.py docstring and cal_use: NCAAB legs use min(ask, p_cal_regular), or minus 0.02 for spread/total. No same-game adjustment for CBB. The only per-game control is max legs per game (2-3).
- The tickets also share many legs. AIa/AJa/AKa share 22 of 26-32 legs pairwise, and 5 of 6 log effective_n_bets = 1. Standing order 3 says "never near-duplicates". REUSE=1 is disclosed as "distinct-leg pool exhausted".

## Money at stake
Moderate and recurring. Today it is about $6.2 staked, but every slate where NBA is gated or thin pushes the ladders to NCAAB, and this pair type is what the builder grabs, because both legs sit near the 70-80% floor.

## Confidence
Moderate on the sign, unknown on the size.

## Concrete test (Codex Manager, heavy compute)
On the retrospective NCAAB games (the 6,862-game set from the 19e3862f8 walk-forward study, or the regular cohort), for each game take the closing spread S0 and total T0. For offsets matching today's legs (total T0 - {5, 10, 15, 20}; margin S0 + {5, 10, 15, 20} for the favorite), compute empirical P(total > T and fav margin <= S) and compare it with P(total > T) x P(margin <= S). Report the ratio joint/product with a bootstrap CI by offset bucket. Decision rule: if the ratio upper CI is < 0.98 in the buckets used, the builder must either (a) apply the measured ratio to same-game TOTAL-YES + SPREAD-NO pairs in model/cal/policy joints, or (b) ban the pair type until it is calibrated. Also test ML YES + TOTAL YES.
Bet Placer, until then: prefer TOTAL-YES paired with SPREAD-YES (positively correlated, which favors the ticket) or one leg per game for NCAAB, and log the pair type per ticket.

Responsible: Codex Manager (test), Bet Placer (builder rule), Strategy Lab (Exp on settled Dec 4 legs tonight: hit rate of the 38 pairs as joint vs product).
