# Head coach — round 150 prompts

Round 149 accurately stopped at the two-cohort cap, but a one-line report gave the next operator no practical seal enforcement. Round 147 found a possible identity bug; round 143's synthetic scorer lacks release and source authentication. Drill the release boundary and fail-closed evidence checks without examining the cohorts. No prompts below assert a discovered advantage.

1. Can NCAAB alt spreads have a priced positive edge, or are costs larger than any narrow-win benefit?
2. Can the reverse pair be cheap enough to win, or is its bounded payoff fatal after fees?
3. Does the real winner contract settle identically to the spread in overtime, or do terms diverge?
4. Could game cancellation or a correction make the nominal implication false?
5. Does the recorded best bid really imply executable opposite depth, or was the displayed quantity stale?
6. Do sequential quote timestamps conceal changes before both legs could be bought?
7. Is the mapping to the same team and game unique, or can duplicate tickers silently change the selected side?
8. Could an alternate strike be incorrectly interpreted as a strict versus inclusive threshold?
9. Does one malformed observation invalidate a registered cohort-wide all-terminal requirement?
10. Does a post-tip schedule correction make a captured quote ineligible?
11. Can a later game result be mistaken for final native settlement?
12. Does the release check use Pacific time correctly, including daylight transitions?
13. Can naive or caller-supplied timestamps release a seal prematurely?
14. Can string values such as 'false' accidentally satisfy a truthiness check?
15. Can passing a validation subset masquerade as all captured markets settled?
16. Can a missing or duplicate ticker leave a market unchecked?
17. Are both positive and negative directions counted in the multiplicity family?
18. Can a missing slot silently shrink BH/BY's denominator?
19. Can a stressed ask above one be clipped, instead of excluded as registered?
20. Do same-game clusters rather than side rows determine uncertainty?
21. Could player rest help an alt total, or does the market already price the workload?
22. Can late lineup changes produce a real sized ask discrepancy, or do the books reprice first?
23. Is the apparent model/ask gap a model calibration error instead of a true opportunity?
24. Can same-game dependence plus an actual maker haircut make a large paper ticket positive EV, or does it erase the theoretical edge?
25. How many independently frozen games are needed to distinguish a sparse long-odds effect from noise?
26. Would a data gap or provider clock skew produce a fake stale quote?

## Question ladders

- Release: why wait? To protect prospective inference. What else can go wrong? A caller can skip a time gate or check a subset. What falsifies a guard? Synthetic fixtures that call the loader before release, pass a nonboolean gate, omit or duplicate a market, or treat nonterminal settlement as final.
- Pair identity: why might the payoff implication fail? An incorrectly linked side or unequal terms. What else? Identical team labels under different tickers or void policies. What would refute the guarantee? A valid native settlement with spread YES and winner NO, or one leg voided under a different rule.
- Stale prices: why might a gap be attractive? A slow book may lag new information. What else? Fake timestamp freshness or size without a fill. What disproves the candidate? Independent timed asks, known news availability and eventual settlement showing no fee- and slippage-adjusted positive out-of-sample return.

## Five candidate blind spots, novelty across the entire project unverified

- A quote's apparent age starts at a metadata update rather than its last order-book change.
- The same ticker can be mapped to two distinct named winner markets in an event response.
- A valid current depth definition can differ from implementation at the historical capture time.
- A subset of final markets can be mistaken for the full preregistered set.
- A zero-variance game-profit sample can produce misleading statistical significance.

Best actionable drill now: implement and adversarially test a synthetic-only pre-outcome release guard; report both sealed cohorts formally. This checks software behavior only and opens no new economic hypothesis. After a cohort is properly scored or retired, preregister a forward priced NBA feature search using real asks and both directions.
