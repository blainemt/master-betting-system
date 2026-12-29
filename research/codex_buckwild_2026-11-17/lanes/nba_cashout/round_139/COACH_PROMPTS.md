# Coach's questions — round 139

Round 138 got schedules and public books, but no combo bid, no actual exit and no conditional forecast. A seven-combo batch also missed the timing budget. It did not show that cashing out works. The best prompt from that round was to lock an independently timed staggered roster; execute that drill on one previously identified NBA combo, and explicitly test the opposite result too.

1. Can an earlier winner make a survivor worth more than the live bid, or do makers overpay?
2. Does one combo reduce timing skew, or does the book stay empty anyway?
3. Which earliest game must be exchange-final, and what if it is delayed?
4. Does a selected NO leg remain correct when its underlying market settles YES?
5. What if a late game is postponed or a leg voided?
6. Is a displayed bid sized and fresh, or an unusable stub?
7. Could a combo bid disappear before execution?
8. Can same-game dependence make multiplication wrong in either direction?
9. Is cross-game dependence materially different from independence?
10. Could a sale fee erase an apparent premium?
11. Does a one-cent adverse move destroy the edge?
12. Was the entry ask actually observed with size before games started?
13. Is the selection based on past prices or on previously fixed structure?
14. Did the watcher freeze the time before seeing outcomes?
15. How do we know exchange settlement rather than a box-score guess?
16. Would a higher threshold produce both false negatives and false positives?
17. Is the measure incremental sale minus hold, rather than sunk purchase cost?
18. Are shared games and dates clustered when uncertainty is estimated?
19. Do zero quotes mean no liquidity everywhere, or only in this sample?
20. Can live in-game prices mislead while markets are paused?
21. Are orderbook units, fee rounding and refund rules documented?
22. Does a profitable winner-conditioned anecdote survive an unbiased sample?
23. Can delayed exchange finality select for fast games and bias the sample?
24. Does simultaneous slate-wide news reprice multiple unfinished legs?
25. Could NBA Cup late-game strategy change settlement timing or dependence?
26. Could changing bids around finality be cancellations instead of trades?
27. How many false discoveries follow from trying many cash-out thresholds?
28. What sized fill and conditional probability would a 750x ticket actually need?

Five blind spots for a future feature universe (hypotheses only): finality delay × bid withdrawal; simultaneous schedule changes × leg refunds; source-clock skew × apparent arbitrage; orderbook tick-size × near-zero combo depth; identical underlying games × correlated bootstrap clusters. The lane scope forbids editing the shared feature universe.

Question ladder: Why did the prior batch fail? It spent time polling unrelated books; why could that matter? Prices drift during the read and exceed the fixed skew limit; what would disprove the proposed fix? A preregistered single-combo read still exceeds the budget or has no displayed bid. Why can a bid exceed a leg bound? Potential genuine mispricing, settlement mismatch, or timing; what rules out a false claim? Exact same timestamp window, selected-side conversion, finality, rules and real size. Why might selling beat holding? A bid can exceed the conditional payout; why might it not? Spread, fees, dependence and selection; what falsifies it? A game-clustered independent forward estimate whose interval excludes a positive gain. Selected test: one staggered pre-identified NBA combo, timed public native book, then conditional sell-minus-hold in independently settled forward observations; both directions and no manufactured fill.
