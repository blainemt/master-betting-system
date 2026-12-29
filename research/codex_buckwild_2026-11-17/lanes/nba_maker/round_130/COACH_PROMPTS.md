# Coach's drill — round 130

Round 129 correctly rejected every stale placement for the actual forward gate. But it left us without a quantitative measure of how the first observed post-decision book differed from the quote we would have used. Don't launder that stale quote into a fill or assume the following snapshot was executable at decision time. Study the price error and plan an independently sequenced forward test.

1. What happens to the ask before we see the next snapshot?
2. Could the ask rise as well as fall, and how often?
3. Are we looking at the same market or matching two different contracts?
4. How long after the intended decision is that first observation?
5. What if a quote disappears or has no displayed depth?
6. How many candidate bids cease to be passive on the first later snapshot?
7. Could a one-cent stress produce an immediate taker instead of a maker?
8. What happens when the midpoint falls between cents?
9. Does bid-plus-one cross a one-cent spread at placement?
10. Do repeated price rules inflate sample size?
11. Are dates or games driving the apparent direction?
12. What if no later book arrives before expiration?
13. Is observing a through-price evidence of actual queue execution?
14. Is the timestamp a venue timestamp, a receipt timestamp, or uncertain?
15. Is the scheduled tip the actual tip, and what if tip moves?
16. Does the NO side have reliable ask depth or just an inferred price?
17. Could an injury report move both the ask and the true probability?
18. Can we actually timestamp injury news independently?
19. What is the verified maker fee by series, account, size, and date?
20. How do halts, suspensions, voids, and stat corrections affect P&L?
21. What are the economic and probability break-evens at actual combo fills?
22. Is there any prospective model custody for log loss or calibration?
23. Does this test say anything about market-wide daily opportunity count?
24. Can the next drill isolate stale-price bias without reusing settled outcomes?
25. What would invalidate apparent improvement: latency, spread, queue or fees?
26. Are we mistaking a local four-test correction for the entire research search?

## Selected ladder

Why could a paper maker opportunity be phantom? The decision quote is aged → the ask can change before we observe the market again → a planned passive bid may already cross the first observed ask. What else? It may move the opposite way, or missing snapshots may select particular markets. What would make this wrong? A paired, independently sequenced, contemporaneous comparison could show little or opposite drift; this exposed snapshot study cannot establish the unobserved path.

Why is the first subsequent snapshot useful? It gives a bounded timestamped diagnostic → compare it with the saved placement quote on the same market → measure movement and passive-status changes. What else? It is after placement and may be much later, so it is neither the true placement book nor a fill. Falsifier: no signed change, or balanced opposite changes in a preregistered independent sample.

## Five blind-spot candidates (unverified)

- Snapshots can be preferentially retained when a book changes, biasing first-observation movement.
- A one-cent tick makes bid+1 marketable when spread equals one cent.
- Upward stress can change maker/taker classification, not merely increase cost.
- A rescheduled tip changes both decision horizon and expiry after a plan is frozen.
- A stale ask may produce both false passive classification and false missing opportunities; direction is empirical.

The lane-only write boundary prevents edits to shared feature-universe and playbook files; these are retained here. Round 129's prompts yielded a valid freshness rejection but no estimate of price drift. This round tests the recorded-book diagnostic, not a live execution strategy.
