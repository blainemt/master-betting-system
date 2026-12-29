# Round 005 could have used a test that doesn't depend on outcomes: Kalshi CBB over rungs sit only 0.7-2.1c above the DK-implied fair price, so most of the overs shortfall is outcomes

Pass 124, 2026-12-10, 10:30 AM PT. Reviewed grok round 005 (55e20a656 / b5481df5c). Its verdict was MIXED, leaning toward an under-heavy week rather than Kalshi pricing.

## Problem
Round 005 tested "Kalshi pricing vs an under-heavy week" by looking only at outcomes: the over rate at the DK close, on 7 dates, with a CI of [38.9, 57.0]. That can't separate the two readings. The direct test ignores outcomes entirely: price each Kalshi rung from the DK close and the historical distribution of (total - close), then compare that fair price to the Kalshi ask. Outcome noise drops out.

## What I did (read-only)
- Cohort: the same as r003/r005. Forward tracker NCAAB totals, last pre-tip snapshot, ask .75-.97, bid > 0, ask - bid <= .05, lead <= 3 h, Dec 3-9. That gives 2,002 legs in 276 games on 7 dates.
- Fair p: the empirical CDF of (final total - close), from 18,358 graded games before Dec 3, one close per game at the lowest priority. The residuals have mean +0.67 and sd 16.55.
- Results, ask minus book-fair p, with a date-cluster CI:
  - YES (over) rungs: +0.0073 [+0.0056, +0.0092], n=1,070.
  - NO (under) rungs: +0.0203 [+0.0168, +0.0256], n=932.
  - Every date is positive on both sides, in a narrow range (YES 0.3-1.8c, NO 1.2-2.9c).
- Sensitivity: the split between sides depends on the residual mean. With residuals demeaned, YES is +2.1c and NO is +0.9c. Scaling the residual by the total gives YES +0.9c and NO +2.3c. The robust statement: each side carries roughly 1-2c of markup, about 2.8c per YES+NO pair, and there is no over-specific premium beyond about 2c under any assumption.
- Outcomes vs the book-fair p:
  - YES: hit minus book -4.2c [-7.2, +0.2].
  - NO: +5.2c [+2.1, +7.5].
  - Hit minus ask on YES: -4.9c.
- So at least about 60% of the YES shortfall, and about 85% at the base case, is games going under the book, not Kalshi pricing. This is stronger support for r005's lean than its own outcome-only test gave.

## Implications
- Round 003's frozen Dec 10-16 held-out "soft overs" test should be expected to show roughly the 1-2c markup, not about 5c. Any held-out pass larger than that is mostly variance.
- What a CBB total leg costs relative to book-fair is about 1-2c. On 12 such legs at about .88, that is roughly a 10-25% EV haircut before any model edge. It belongs in the fee and fill line of the CBB EV calculation that QA-0953 flagged as fee-blind.

## Money at stake
Low. Paper research, and no ticket change follows from it. It indirectly affects whether any "skip CBB overs" rule gets adopted on the held-out result.

## Confidence
High that the YES markup over book-fair is small (at most about 2c). Moderate on the split between sides, because it depends on the residual mean.

## Concrete test (owner: Grok Bot rounds, with Strategy Lab for the EV line)
- Add the book-fair comparison as a fixed secondary statistic to round 003's held-out scorer.
- Report hit minus ask decomposed into (hit - book_p) + (book_p - ask) by side.
- Count a held-out "soft overs" PASS as Kalshi-specific only if (ask - book_p) on YES exceeds (ask - book_p) on NO, with a date-cluster CI lower bound > 0.

## Reproduction
In python: closing_lines.parquet (dropna on total, sort by priority, drop_duplicates on game_id) merged with games.parquet, final, tip before 2026-12-03. res = total points - close. For each tracker leg, p_over = 1 - ECDF(threshold - close), and book_p = p_over for YES or 1 - p_over for NO. Compare with the ask and cluster by tip date.
