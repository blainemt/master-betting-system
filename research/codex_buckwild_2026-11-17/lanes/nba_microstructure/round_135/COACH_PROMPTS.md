# Coach as Blaine — round 135

Round 134 finished a dependence replay, but a replay on played-only people and sportsbook-derived prices still isn't a Kalshi edge. My prompts demanded forward custody, settlement and real quotes and delivered none. Grade: disciplined arithmetic, failed execution drill. Stop rotating through player pairs. Put the price chain under a sharper test.

1. Why did I assume the cheapest displayed route stays cheapest? Could each book have moved within the same minute?
2. Does a close-price saving survive the worst mark on the chosen route and the best mark on the alternative?
3. Could either team outcome have a robust advantage, or could both signs show up?
4. Do price bounds remain valid after the fee curve, and are actual rounded fees unknown?
5. Are the marks synchronized? Are they backed by size? Were the markets open?
6. Could retrospective selection and missing candles bias the sample?
7. Why is the archived event list not a schedule-complete cohort?
8. What is the maximum observed guaranteed cost gap under the fixed hypothetical accounting?
9. Could a negative bound still conceal an actual contemporaneous cheaper route?
10. Are quoted YES and complementary NO contracts truly settlement-equivalent, including cancellation and overtime?
11. Is the initial price selection at the end of the minute itself retrospective?
12. Could a future update between selection and arrival invalidate the whole bound?
13. Are both game and calendar date dependence measured?
14. Have earlier rounds tested this exact bound rather than merely negative pair arbitrage?
15. Does a one-cent adverse move erase the bound?
16. How much do discrete ticks create ties?
17. Are extreme marks backed by at least one contract or an obsolete quote?
18. Are both historical periods already exposed to prior searches?
19. Can any historical result be promoted without a new pregame custody freeze? No.
20. Would a 750x maker quote transfer any single-leg difference automatically? No.
21. Is our displayed-price gain a prediction improvement against an actual ask? No.
22. How can late injury news change both quote availability and the selected route?
23. Could market status or rule revisions make the two nominal routes pay differently?
24. Are apparent savings mostly duplicate books, asynchronous closes, or stale derived values?
25. Does a complete, independently sequenced future stream falsify the premise?

## Three-level question ladder

Why is a cheaper representation suspect? The decision uses an endpoint and an order arrives later. What else? Intra-minute extrema may be asynchronous, unsized, and either side can update. What would make a robust statement wrong? An incomplete candle or incompatible settlement. Drill: derive a lower bound on the fee-adjusted saving against either route's *entire recorded minute*, explicitly conditional on full accurate candles; this is a retrospective bound, not fill evidence.

Why test both outcome directions? A winner can be represented as team A YES or team B NO, and the opposite as A NO or B YES. What else? They share games and dates. What breaks inference? Related games, selection and tiny calendar coverage; cluster by game and date, use both replay blocks, and do not promote.

Why do this rather than model another joint player pair? Quoting and execution are the bottleneck. What else? Size, status, clock and rule gaps persist even with a good bound. What would change our mind? A separately frozen, schedule-complete event and native depth stream that preserves compatible side definitions and arrival timing.

## Five additional blind spots

- Identical close marks can hide unequal intraminute ranges and deterministic tie-break bias.
- Opposing markets can cease trading at different instants even if their endpoints match.
- A candle's OHLC can straddle a price correction, with extrema no longer contemporaneously accessible.
- Contract equivalence can fail on postponed games or rule amendments even when final winners match.
- Per-contract fee rounding can reverse a sub-cent theoretical advantage.

Selected drill: same-minute representation dominance bound, both directions and both exposed time blocks. It tests robustness of a claimed price comparison, not a betting strategy or a new prediction. The explicit round-only write boundary excludes edits to shared playbook and feature universe; the original claim and blind spots are preserved here for handoff.
