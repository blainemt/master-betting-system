# FBQ-262: Shared Hedge-Reserve Allocation Under Concurrent Ticket Contention

## Verdict
**NO EDGE.** The reserve allocation comparison is a risk/sizing simulation, not an executable betting edge. No explicit `s0*` plus joint-Kelly rule met corrected positive OOS log-wealth and lower ruin in both F1 and F2.

## Design
- Inputs: audited FBQ-237 OOS ticket panels; SQLite was not opened.
- F1/F2 are the fixed chronological folds; Nov 28-29 are excluded in the upstream panel and gid overlap is inherited as zero.
- Ticket caps: 3, 5, 10, 20. Reserve fractions: 5%, 10%, 15%, 25%, 40%, 60%. Bankroll tiers: $20, $50, $200, $1,000, $10,000.
- Policies: unreserved, pro-rata, highest-multiple-first priority, and numerical joint expected-log Kelly subject to one shared reserve.
- Exact taker and maker-stress fee formulas are applied. Date-block bootstrap uses 1,000 replicates and BH/Holm correction spans all result rows.

## Interpretation
Early-leg survival is sampled from the audited FBQ-237 multiple identity, while final-leg outcomes are the held-out observed outcomes. Twelve- and 24-month paths repeat the held-out season block; they are horizon stress summaries, not additional seasons.

## Artifacts
- `fbq262_hedge_reserve_cash_allocation_concurrent_tickets.py`
- `fbq262_hedge_reserve_cash_allocation_concurrent_tickets.json`

## Reproducibility
No database, live process, trading API, secret, or environment variable was accessed.
