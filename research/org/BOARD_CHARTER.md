# Board Charter

Board: Blaine (CEO, chair), Grok Bot (COO, The Captain), Chief of Staff (secretary), Assistant Coach.
Meets weekly, Sunday 8 PM PT, after department team meetings and the VP reviews. Minutes: `research/org/minutes/board_<YYYY-MM-DD>.md`.

## Agenda (fixed)
1. Scorecard vs targets (below), week over week.
2. Results: ladders placed, fills, filled multiples (250x/500x/1000x), P&L in dollars, bankroll.
3. Model accuracy: main-line accuracy by sport and market; alt-leg hit rate at the 85% floor with pool size.
4. Review pipeline: manager reviews issued, PASS / PASS WITH FIXES / FAIL counts, open must-fix items, anything that went live without review (must be zero).
5. VP reports: VP Strategy & Research, VP Execution & Risk.
6. Post-mortems: full 2x2 (taken/skipped x hit/miss) with sports reasons; niche factors found.
7. Fix queue: opened, fixed-verified, overdue.
8. Decisions, send-backs, and escalations.
9. Incentives: Employee of the Week, compute and queue priority, improvement plans.
10. Next week's top model-improvement work items.

## Board scorecard
| KPI | Target | Source |
|---|---|---|
| Main-line accuracy, each sport and market | 75%+, then 80/85/90/95% | model evaluation reports, forward tracker |
| Alt-leg hit rate at 85% floor (with pool size) | near-perfect; pool not shrinking | leg grades, prewarm pool |
| Placed-leg hit rate (unique legs) | >= 90%, rising | `data/real_kalshi_combos.jsonl` grades |
| 250x / 500x / 1000x filled tickets | fills at target multiples, labels match actual | ladder fill records |
| Bankroll and weekly P&L ($) | growth toward <redacted>M+ | Kalshi balance records |
| Manager review coverage | 100% of analyses and live changes reviewed before live | `research/review/` |
| Fix queue closure | overdue items = 0 | `research/ops/nightly_fix_queue.md` |
| Queued tasks lost | 0 | Chief of Staff open items |

## Authority
- The board can send any department's work back.
- Live changes require manager PASS and director sign-off; the board reviews exceptions.
- Blaine's explicit rules override board decisions.
