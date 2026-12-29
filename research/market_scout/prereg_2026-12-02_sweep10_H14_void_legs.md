# Prereg — H14: how do Kalshi combos (KXMVE) settle when a leg settles scalar / is voided (DNP)?

**Frozen:** Wednesday, December 2, 2026, ~5:55 PM PT (America/Los_Angeles), before any combo or leg settlement was fetched for this question. Prompted by the 4:35 PM standing-order item 5 (a ruled-out player left in a ticket) and agenda item 5 (settlement and void-leg rules).

## Data and method
- Every distinct KXMVE ticker in `data/real_kalshi_combos.jsonl` (as of 5:50 PM PT) and every KXMVE ticker in `research/bankroll_scaling/safe_leg_requote_log.jsonl`. Public Kalshi `GET /trade-api/v2/markets?tickers=…` (no auth, no orders) for each combo (status, result, settlement value, rules text, selected legs), then the same call for each leg.
- A combo is "affected" if a selected leg finalized as `scalar` or as voided/cancelled.
- Classify each affected combo: (A) the combo settled NO/0; (B) settled YES/1 (the leg was dropped and the rest hit); (C) a fractional settlement value; (D) something else. Also record the combo outcome implied by the *other* legs (all other legs hit or not), so A vs "dropped leg + another leg missed" can be told apart.
- Also quote the combo's own rules text on void/scalar legs, verbatim.

## Claim rule
Descriptive rule-finding, not an edge claim. **high** = ≥ 5 affected combos where the other legs all hit, all with the same treatment, matching the rules text; **medium** = 2–4 such combos, or rules text alone; else **low**. If the treatment is "a scalar leg pays at its scalar value multiplied into the combo", the cost of a DNP leg is the scalar value (≈ the pre-news mid), not a total loss.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
