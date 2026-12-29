# Coach's board — round 140

Round 139's smaller batch solved the timing problem for one case but returned no bid; a fast empty book still does not price a cash-out. Its unrun slot also was not scheduled. Broaden the locked convenience frame and test a payoff bound before inventing a fair-value model. Do not recycle empty-book counts as evidence of a sell advantage.

1. Why might combo bids be absent before tip but appear after finality? What else explains that? What falsifies this across the same contracts?
2. Why might the bid exceed the cheapest remaining-leg ask? What if settlement rules differ? What sized, simultaneous books verify it?
3. Why might the apparent excess reverse? What if the cheapest leg book is stale? What happens under a one-cent stress?
4. Why could early winning legs improve liquidity? What if makers withdraw instead? How many independent slates support either direction?
5. Why could early losses leave a misleading bid? What if a market has not finalized? How will finality be verified before a sale comparison?
6. Why use the minimum remaining-leg ask as a ceiling? What if the combo voids differently? What document establishes the payoff implication?
7. Why might a product of mids understate same-game correlation? What if it overstates it? Where is independent calibration?
8. Why might fees erase a price gap? What if actual fees round upward? Is the reported fee an approximation?
9. Why could displayed depth vanish? What if it is only a tiny quantity? Are receipt time and one-contract size recorded?
10. Why could the prices be inconsistent in a fast market? What if requests straddle a move? Does the frame finish within ten seconds?
11. Why are seven-leg quotes less available than two-leg quotes? What if discovery oversamples illiquid instruments? How would a representative sample change it?
12. Why might NBA and NFL behave differently? What if the NFL sample shares one game? Can they be estimated separately?
13. Why might a selected live survivor be biased? What if a losing leg was omitted? Is every leg and side checked?
14. Why might holding beat selling even with a positive nominal bid? What if remaining legs are strongly dependent? Do actual outcomes settle after capture?
15. Why could early sell outperform hold? What if survivors cluster on the same games? Are connected-game components resampled?
16. Why should the model beat the market? What if its apparent edge is retrospective? Was the conditional forecast frozen before observation?
17. Why can one win mislead us about a 1000x ticket? What if a maker haircut destroys EV? Where are actual price and calibrated joint?
18. Why are alt lines more liquid than props? What if live injury news reverses that? Are market types separated?
19. Why could fatigue change a late game leg? What if the book already prices it? Where is an independent predictive test?
20. Why could a coach's rotation after a blowout affect prop survivors? What if garbage time helps reserves? Does a dated forecast beat an ask?
21. Why could injury news create an exit opportunity? What if both books reprice together? Are the receipt times truly comparable?
22. Why might rules on DNP and refunds break a payoff ceiling? What if a combo is provisional? Are incompatible contracts excluded?
23. Why might a sparse roster look representative? What if the source page is capped? Is the denominator and cap reported?
24. Why might clustering by ticker understate uncertainty? What if many tickets share games? Are transitive game clusters used?
25. Why promote a threshold at all? What if no priced survivors appear? Is the answer unknown instead of zero?

Five blind spots for future designs: partial-game void propagation, contract-size precision, same-game early-final and still-active legs, stale server book timestamps versus receipt time, and later orderbook liquidity conditional on the initial empty state. These are ideas, not observed effects. This round selects the upper-bound contradiction screen and its fee/stress sensitivity; it also prepares the same cohort for a fixed later survivor observation. Full feature-universe and playbook writes are outside the user-authorized lane.
