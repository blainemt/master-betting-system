# Head-coach review and questions — round 137

Round 136 found tiny Brier-only improvements for blocks against a weak Poisson baseline, with no verified prices. Its appearance sample is closed after three looks. The drill is a distinct, unpriced 2006–07 player-steals sample, not confirmation of those findings. These are self-prompts, not quotations.

1. Can back-to-back change steals in either direction? Why might fatigue reduce defensive activity? What if minutes or opponent pace dominates?
2. Can recent steals form help or hurt? Why may rare events be noisy? What if regression overwhelms a streak?
3. Can opponent steals allowed help? Why could turnovers or pace confound it? What if incomplete boxes bias the feature?
4. Can coaching be fitted? Why is dated coach identity essential? What if the archive has no availability timestamp?
5. Why fix 1+ and 2+? Why avoid selecting after results? What if neither corresponds to an available contract?
6. Are YES and NO complements? Why count each binary outcome only once? What if a contract voids a DNP?
7. Why condition on appearance? Why does that omit injuries? How does a real selection process change the sample?
8. Why exclude yesterday's box scores from form? Why is the lag conservative? What if data were revised much later?
9. Why train only before the held month? Why exclude the last preceding day? How will a synthetic boundary test catch leakage?
10. Why compare each term independently? Why might correlated terms share effects? What causal claim must be avoided?
11. Why use a count baseline? Why might Poisson tails be wrong? How could overdispersion change log loss?
12. Why infer rest from recorded teams? Why can missing boxes misclassify rest? What dated schedule would improve it?
13. What if IDs or game mappings conflict? Why reject whole ambiguous games? How are collisions tested?
14. What if observations cluster by game? Why resample games? Which player, team and date dependencies remain?
15. Why evaluate both directions? Why adjust all planned scores and unavailable tests? What prior search does Holm miss?
16. Why compute coefficient intervals? Why are final-fold refits conditional? What training uncertainty remains in score intervals?
17. Is this a previously examined sample? Why check both ledgers and lane reports? What if unindexed overlap exists?
18. Is the winner family closed? Why does a player steals target differ? What other game-level sample exposure should be acknowledged?
19. Are archival publication times authenticated? Why does this prevent a genuine pregame claim? What timestamped source is needed?
20. Are these actual Kalshi offers? Why are executable asks essential? What do fees and one-cent stress require?
21. Can tiny Brier gains imply profitable tickets? Why must log loss and prices also be tested? What fill haircut applies?
22. Does a 1000x payout imply an edge? Why does correlated joint probability matter? What prospective prices would test it?
23. Can selection by availability alter results? Why might low-minute players have rare steals? What model includes DNPs?
24. Could defensive role change over a season? Why might ten prior games fail at trades? What dated lineup data would help?
25. Could scorer practices affect steals? Why might home scoring differ? What independent recording would reveal it?
26. Could rule and pace drift make old seasons irrelevant? Why avoid market claims? What fresh forward cohort would falsify transfer?

Selected drill: separately fit fatigue, form and opponent steals allowed in monthly walk-forward; coaching stays explicitly unavailable. Five candidate blind spots are role changes, home-scorer bias, archive revisions, missing-game schedule inference and DNP settlement. None is claimed tested independently here.
