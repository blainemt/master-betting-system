# Coach myself before round 129

Round 128 earned credit for exposing a hard tip cutoff; it did not demonstrate an executable fill, an independent edge, or how the prospective two-minute continuity rule changes the replay. Grade: the boundary drill improved data interpretation, while its profitability drill remains unproved. Do not keep recycling profitable-looking cells. Measure whether the forward protocol can even observe them.

1. Are we calling a crossing a fill? Why does queue matter? What would invalidate it? Require order priority and executed volume.
2. Are our placements actually passive? Why might the ask have moved? What would disprove the assumption? Observe both sides at intended placement.
3. How old is the initial quote? Why might stale age change entry? What else matters? Test the 120-second threshold.
4. Where is the first feed gap? Why does an omitted trade matter? What would disprove continuity? Censor at gap start.
5. Can a crossing be observed after the gap? Why is its state uncertain? What would fix it? Exchange sequences and replay.
6. Does expiry occur before tip? Why? Could a halt supersede it? Use the earlier observable expiry; record missing halt information.
7. Do two sides have symmetric depth? Why not? What else could reconstruct it? Opposite bid and actual size.
8. Did a ticker change identity? Why does mapping matter? What would prove the link? Archived event metadata and settlement.
9. Can a quote arrive out of order? Why would a timestamp tie matter? What else? Compare receipt and exchange sequence.
10. Do injury cascades poison bids? Why or why not? What falsifies timing? Independent receipt-time news.
11. Is the maker fee zero? Why might it differ? What validates the account and series? Check the official schedule and terms.
12. Does higher price improve fill but worsen selection? Why both directions? How measure it? Replay each limit independently.
13. Is a 1¢ price stress still passive? Why might it cross? What if it does? Exclude and count it.
14. Are apparently unfilled orders censored? Why? What would resolve it? A continuous book to expiry.
15. Are games independent? Why not? What other clustering? Dates and common injury information.
16. Are repeated rungs independent? Why not? What else clusters? Players and games; retain labels, never pool as unique contracts.
17. Is the high-hit model better than the market? Why trust its tails? What falsifies it? Forward forecasts versus native ask.
18. Are odds of an enormous combo calibrated? Why not multiply blindly? What fixes it? Joint held-out settlement models.
19. Can fills near injury news improve rather than worsen? Why? What changes it? Market overreaction and fresh news receipt times.
20. Does a disappearing spread indicate better liquidity? Why might it not? What verifies it? Depth, duration and trade tape.
21. Does an apparent price gap settle as expected? Why might it not? What checks it? Settlement terms and voids.
22. Are we using exposed data as proof? Why is that dangerous? What should happen? Freeze future validation before observation.
23. Does a snapshot sequence hide a transient crossing? Why? What would make that false? Continuous exchange sequence.
24. Could tick-size transitions alter passive prices? Why? What protects us? Timestamped market-specific price-grid rules.

Selected drill: compare the round 128 naive observed crossing with the round 37 120-second freshness and censoring policy on the previously exposed slice. This is a data-quality test, not a new OOS profitability claim. Both signs of the crossing-residual contrast remain possible. Forward priorities are authenticated tip revisions, sequences, queue, settlement and fee terms.

Five additional candidate blind spots (novelty across archive unverified): contract price-grid regime changes, clock drift between source and receiver, simultaneous halt and sequence-gap ordering, a hidden depth refresh at unchanged best price, and market recreation under a reused display title. These are research proposals, not features or claims of edge. Lane-only instruction prevents editing shared feature universe or playbook; retain them here.
