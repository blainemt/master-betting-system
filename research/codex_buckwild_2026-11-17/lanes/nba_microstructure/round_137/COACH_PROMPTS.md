# Coach as Blaine — round 137, before preregistration

Round 136 did the hard arithmetic but only on previously selected, unsized historical candles. All four +1¢ stress means were negative. It supplied neither a settlement-backed forecast nor executable economics. Its prompts correctly demanded arrival clocks and actual depth, but did not get them. Stop dressing up an old candle as a fill. Drill a forward, timestamped native-book question and explicitly account for missing books.

## Twenty-five questions, both ways
1. Can two adjacent NBA alt rungs contradict each other after fees, or does the book preserve monotonicity?
2. Do inversions disappear when both books have size, or does depth make them more actionable?
3. Does requiring a later observation remove apparent gaps, or persistently expose a price mismatch?
4. Does a decision-to-arrival delay destroy an apparent gap, or can it remain?
5. Can positive depth vanish without price movement, or can liquidity appear without repricing?
6. Are both outcomes actually the same settlement proposition, or do pushes and overtime break equivalence?
7. Are ticks simultaneous, or are apparent contradictions stale combinations?
8. Is market status open, or did a suspended market leave a ghost quote?
9. Does a first capture understate opportunities, or overstate stale prices?
10. Are NO asks derived from YES bids, and is that bid really sized?
11. Does a one-cent adverse move erase the difference, or does enough gap remain?
12. Does the fee apply per contract and round up, or is the proxy misleading?
13. Does the screen miss empty ladders, or is the listed universe incomplete?
14. Could a team-total and game-total relationship imply a bound, or are settlement domains mismatched?
15. Can nearby tip times explain stale books, or is the pattern unrelated to timing?
16. Does an injury surprise change a market more slowly, or does liquidity withdraw first?
17. Does recording an API request midpoint hide network delay, or bound it usefully?
18. Do large displayed prices belong to better depth, or is the top offer only tiny?
19. Does a favorite have a coherent opposing representation, or do distinct settlement rules make it false?
20. Can a price-based forecast improve log loss, or do spreads make it worse?
21. Are apparent price advantages robust across dates, or driven by one game?
22. Does a game-cluster interval remain positive, or collapse under date clustering?
23. Does conditioning on eventual settlement introduce selection, or is every listed candidate accounted for?
24. Do makers offer a 750x price close to an independence product, or haircut it sharply?
25. Can we calibrate a 0.1% joint chance, or do we lack enough independent paper observations?

## Three-level question ladder
Why might a quote contradiction look real? Because adjacent book reads are asynchronous. Why does that matter? One side may have moved before the other arrives. What would make it wrong? A precommitted complete, simultaneous stream with measured arrival and size may preserve the contradiction after fees and stress. Test a prospective timestamped screen, classify asynchronous REST prices as indicative and never call them fills.

Why might a nominal gap not be a model edge? The relevant contracts may have different settlement or the gap may be a receipt artifact. Why? Rules, snapshots and sizes have separate clocks. What would make that wrong? Verified exact rules, same observation window, positive depth and later settlement, on a separately frozen forward universe.

## Five proposed blind spots, not established factors
- Book-depth withdrawal speed even while the best price remains unchanged.
- Cross-market status transitions between successive request receipts.
- Fractional contract depth versus fee rounding and minimum paper stake.
- Market listing lag relative to official game rescheduling.
- A rung whose settlement rules changed between event creation and quote capture.

## Decision
Pursue a prospective native NBA alt-ladder monotonicity screen with bidirectional settlement outcomes and fixed costs, but only if the exact accessible source and outcome protocol can be preregistered first. No historic-candle replay, fake execution, or 99% claim. Original open claim: when asynchronously observed alt-rung marks appear inconsistent, a later sized snapshot plus a one-cent stress will eliminate most measured advantages; falsify on independently sampled, synchronized books where the stressed contradiction persists. This is a testable question, not a finding.
