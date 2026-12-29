# Coach: stop simulating a fill from a stale picture

Round 130's prompts uncovered stale initial quotes and stress-dependent maker/taker classification. That was a useful warning, but zero economic cells were testable and it delivered no usable forward replay. Drill the path, coverage and conservative execution state machine. One old image is not a continuous book; a strict cross is not a confirmed fill.

1. Can we know the book before the decision, not after it?
2. What if the quote is 121 seconds old rather than 120?
3. What if it has zero depth?
4. Are both YES and NO books valid?
5. What if the limit touches the ask immediately?
6. Does bid+1 exceed the midpoint?
7. What if cent rounding changes the decision?
8. Are duplicate price rules independent? No.
9. Can a one-cent stress turn maker into taker?
10. Can we prove a queue position or only bound fills?
11. What if the ask equals, rather than falls below, the bid?
12. Does a data gap occur before an apparent cross?
13. Does an intervening sequence gap force censoring?
14. What if the last observation precedes expiry?
15. What happens when the venue halts before expiry?
16. Are decisions and quotes ordered by receipt time?
17. Can a future quote leak into the placement book?
18. What if a timestamp repeats or a sequence reverses?
19. What if a series has a special fee or different rounding?
20. Can an injury report be proven to arrive before the event?
21. How does settlement voiding change adverse selection?
22. Could a 750x quote be repriced after fills and correlation?
23. Are prospective and final seasons separately sealed?
24. Are test cases synthetic rather than evidence of profit?
25. How are 32 price/time/side tests corrected?
26. Is this executable under shared CPU and disk limits?
27. Can failure modes be exercised without touching infrastructure?

## Three-level question ladders

- Why could a crossing overstate fills? Other resting bidders may be ahead; why care? A book snapshot does not document queue executions; what else? Gaps can hide cancellations and reopening; falsifier: independently sequenced queue and aggressor-size records. Build a zero-to-cross bound and censor uncovered paths.
- Why can price stress alter the category? The bid moves one tick; why care? It may reach the ask and become immediately marketable; what else? A tighter same-cent spread changes both classification and cost; falsifier: complete contemporaneous books showing neither outcome. Recompute stressed eligibility and path.
- Why can't engineering tests prove edge? Fixtures have invented prices and no venue settlement; why care? Financial returns are conditional on real fills; what else? Past seasons were repeatedly exposed; falsifier: independent prospectively recorded, settled forward sample meeting the locked gates.

## Five additional blind spots for a future feature universe

- A feed reconnect can reset sequence numbers without a durable reconnection boundary.
- A quote received pre-decision can carry an exchange timestamp after the decision due to clock skew.
- An ask-derived opposite bid may be present while its size is missing or nonpositive.
- Replaying a stressed price using the base path classification may hide instant taker execution.
- A last-before-expiry observation is insufficient evidence of uninterrupted coverage to expiry.

Selected work: build and exercise a local, synthetic-only conservative replay; prospectively the fixed round 37 protocol controls inference. No shared feature-universe or playbook write is within the user-specified lane boundary.
