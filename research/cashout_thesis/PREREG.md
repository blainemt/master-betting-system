# GB-218 Thesis-driven live parlay cash-out — preregistration (SHADOW)

Written Dec 30, 2026, ~8:30 PM PT, before any backfill or shadow grading was run.

Blaine (Dec 30, 8:08 PM PT): wants automatic cash-out "when things seem sketchy ... having a real thesis behind it",
and "Everything we do should have our own thesis NEVER blindly following kalshi".
Standing rule kept: "Live auto-cash-out OFF; never cash out big-upside tickets early" (Dec 26). This system runs in shadow only.

## Decision rule (frozen)
Inputs: OUR live leg probabilities from in-game state (score, margin, time left, player stat vs line, minutes played,
projected remaining minutes, starter/bench, foul trouble, close-game/blowout rotation, pace, usage, in-game injury/ejection).
Kalshi prices are never an input to our probability. The Kalshi sell value is only the comparison.

Ticket live p = product over unsettled legs of our live leg p (won legs = 1; same-game legs treated as independent, logged).
Hold EV = ticket live p x full payout (contracts x $1).
Cash-out value = net sell proceeds after the Kalshi fee (0.07 x C x p x (1-p)).

Recommend CASH_OUT when a sell value is known AND one of:
- R1 (value): cash-out net >= 1.10 x Hold EV, AND cash-out net > stake (locks a profit), AND our ticket live p < 0.85.
- R2 (thesis dead leg): some unsettled leg has our live p <= 0.35 with a thesis flag (minutes/rotation/foul/stat pace),
  AND cash-out net > stake.
Guardrail G1 (big upside, Dec 26): never recommend when payout / stake >= 20 AND our ticket live p >= 0.50 AND the
shakiest unsettled leg has our live p > 0.35.
If no sell value is known (combo book empty, RFQ needed), log the thesis and mark the decision NO_SELL_VALUE (never a recommendation).

## Grading
Per ticket, the FIRST recommendation is graded: delta = cash-out net at that moment - what holding paid
(settlement payout, $0 if lost; Protected Pick refunds counted as paid).

## Go-live bar (all required)
1. >= 30 graded tickets with a shadow/backfill recommendation.
2. Mean delta > 0 and one-sided bootstrap (10,000 resamples over tickets) p < 0.05.
3. Total delta across graded recommendations > 0.
4. Guardrail: zero recommendations on tickets that went on to win at >= 20x stake while our ticket live p was >= 0.50
   and no leg was thesis-dead.
5. Live sell path dry-run tests pass; LIVE flag stays OFF until the bar is met and the flip is recorded.
Single primary hypothesis (m = 1). Logged in multiple_testing_ledger.jsonl and mirrored to
research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl.
