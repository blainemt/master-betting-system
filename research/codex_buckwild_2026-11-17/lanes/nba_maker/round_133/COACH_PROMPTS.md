# Coach as Blaine — round 133

Round 132 built a conditional queue certificate but never proved that the exchange feed supplies its assumptions. Its one-order simulator also lets several orders claim the same trade. A clean synthetic result is not a maker edge. Drill the shared-capacity problem and independently check source semantics; do not mistake a prettier simulator for a fill.

1. Where is an executable price rather than a displayed quote?
2. Who is ahead of us and can we bound hidden priority?
3. Can the same trade be spent twice across candidate orders?
4. Could complementary YES and NO representations alias one trade?
5. What if our hypothetical order itself changes the book?
6. What if a print reports a taker side rather than a seller side?
7. What if the sequence is per subscription, not market-wide?
8. What if the event clock and our arrival clock differ?
9. What if a reconnect erases trades without announcing the loss?
10. Can a cancel or replace lose priority?
11. Is our mid order immediately marketable after latency?
12. What happens at an exact expiry boundary?
13. Can the fill be selective on bad injury news?
14. Could favorable news produce the opposite selection?
15. Which missing observations censor rather than prove no fill?
16. Are fee rounding and maker exceptions decisive at one contract?
17. Does +1c change queue, passivity, and cost together?
18. Are final settlement and DNP rules matched to the contract?
19. Are game and date dependence reflected in uncertainty?
20. How many tests were actually run and adjusted?
21. Does calendar custody prevent data leakage?
22. Would an alternate priority algorithm change capacity claims?
23. Can one fill support several strategy variants without being counted as several actual fills?
24. Do fill-rate and edge both survive a conservative allocation?
25. Is a 750x ticket's joint chance defensible at its actual quote?
26. What evidence would reverse our view in either direction?

Best drill: shared capacity. Why? Per-order certificates reuse the same observations. What else? Unit IDs and complementary side representations can alias. What makes it wrong? A synthetic allocator without source-authenticated IDs merely enforces an assumption. Test exclusivity under independently specified fixtures and a brute-force reference; report only the engineering result.

Second drill: authenticate the official trade and orderbook feed. Why? Without trade side, completeness, and queue bounds an apparent fill is not evidence. What else? Venue priority and timestamps may be documented separately. What makes it wrong? Current public documentation may omit production or historical details; absence from docs is not proof no capability exists.

Third drill: fee and forward design. Why? Gross spread is not net profit. What else? Series and rounding change cost. What makes it wrong? Using a later schedule for an older fill; retain a stress and check the actual effective schedule when a real cohort exists.
