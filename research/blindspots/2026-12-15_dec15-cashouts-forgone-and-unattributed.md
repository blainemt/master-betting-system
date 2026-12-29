# Dec 15 cash-outs: all three sold tickets settled YES. $74.03 forgone, and the seller is unknown

Pass 154, 2026-12-15 ~11:35 PM PT. Responsible: Risk & Bankroll (exit rule), Results & Grading (close rows, attribution). Confidence: high on the facts; low on any rule drawn from n=3.

## Facts (read-only Kalshi API)
- The three untracked Dec 15 fills were all sold mid-game:
  - PKOKQD at 10:11 PM PT, YES .876
  - EF3OT736F at 10:41:45 PM PT, YES .633
  - W2OOXWOEE at 10:41:17 PM PT, YES .395
  - The last two sales were 28 seconds apart, both as taker fills.
- All three combos then settled YES (11:04, 11:05 and 11:17 PM PT).
- Held to expiry they would have paid $142.35. The sales returned $68.32 after fees. That is $74.03 forgone, more than the night's whole +$61.14 realized.
- No bot commit or log records who sold. The R&G close row says "who sold it is not recorded". The sell order ids are in GET /portfolio/fills.
- None of these tickets has model_p on any leg or a Pre-Flight log. The night's only profit came from a no-model arm, and that arm is invisible to every model calibration set.

## Why it matters
- Exits are a live, unmodeled decision with real money attached. One night, three exits, all sold at prices that were too low in hindsight.
- With n=3 this is not evidence that the bid was mispriced: a .395 exit on a 38-leg ticket can be fair and still lose to a YES.
- No rule or log exists to judge the exits at all: there is no logged mark-vs-model at the time of sale and no record of which actor sold.

## Concrete test
1. For every sell fill since Nov 1 (GET /portfolio/fills action=sell), log the sale YES price, then the market result.
2. Compute sum(result) - sum(sale price) per contract, with a date-cluster bootstrap.
   - If realized exceeds the sale price beyond the CI, exits are leaving money and need a rule.
   - If it does not, the bid is fair and Dec 15 is noise.
3. Add an exit log (actor, mark, legs remaining, model p of the remaining legs) before any further sale. IDEA-126 already proposes the bid-lag test, so this gives it real data.
