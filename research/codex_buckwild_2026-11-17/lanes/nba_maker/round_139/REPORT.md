# Head coach: accounting drills do not win games

Round 138 correctly exposed unknown-fill sensitivity, but it scored no real market and repeated the same sealed-cohort blocker. This round moved to a different permitted market and captured real prices. The rep still falls short of a profit test: two book snapshots do not tell us which resting orders filled or what information caused a move. Next drill: preserve the NBA season seal and seek separately registered prospective college books with continuous timestamps, actual trade/queue evidence, and later official settlement; do not promote a college result into NBA.

## Verdict: NEEDS_FORWARD_DATA

**Confidence: high** in the mechanically verified quote arithmetic for the captured books; **unknown** for maker EV, adverse selection, and any sports-model edge. We observed 43 pregame NCAAB games, 86 team markets, and 172 market sides in one Dec 1 slate. The 532 paper intentions include repeated price-rule labels, YES/NO complements, and two team markets per game; they are not independent contracts. No economic settlement test was run: **0 of 8 planned cells**, 0 authenticated hypothetical fills, 0 graded games, no net-EV or adverse-selection estimate, and no corrected p-values or confidence intervals for profitability. The required real settled economic test therefore remains uncompleted; this is not evidence that maker trading wins or loses.

[PREREG.md](PREREG.md), the collector and coaching prompts were committed before price reads as `09be762e5`. This study is separate from the frozen NBA maker protocol and uses no historical box-score replay. It does not score the separately registered R223 college outcomes, whose embargo extends until noon PT Dec 11. Discovery is this one date; the validation and sealed-final windows are separate and have not been captured by this round. The registered 20-date threshold cannot be met in those short windows: a new, separately registered extension is needed before any GO is possible.

## What the real books show

The ESPN pregame schedule and paginated Kalshi open college-game listings identified 56 date-coded events; 8 lacked two valid priced team markets and 5 did not have a unique schedule match. All 86 books on the 43 matched games had both bid sides with displayed size in both captured batches. At initial capture, **136 of 172 sides had a 1¢ spread and 36 had a 2¢ spread**. The two observations were approximately 123 seconds apart. Of 172 unique side quotes, one observed ask fell and 171 were unchanged; none rose. **0 of 532 eligible rule-labeled intentions had a second observed ask strictly below its paper bid.** This is not a fill rate: the intervening path, trade aggressor, queue, latency, halts and counterfactual execution are unknown.

Amounts below are cents per intention. The fee-stress figure is quoted ask minus hypothetical bid minus the specified **unrounded** `0.07 × P × (1−P)` at the bid. It is an entry-price comparison, not expected profit. The actual default maker fee can differ.

| Side / price rule | Intentions; games | Mean ask-minus-bid | Mean after fee stress | +1¢ stress eligible; mean after fee stress |
|---|---:|---:|---:|---:|
| YES / midpoint floor | 86; 43 | 1.00¢ | −0.21¢ | 0; not eligible |
| NO / midpoint floor | 86; 43 | 1.00¢ | −0.21¢ | 0; not eligible |
| YES / midpoint −1¢ | 82; 43 | 2.00¢ | +0.73¢ | 82; −0.27¢ |
| NO / midpoint −1¢ | 82; 43 | 2.00¢ | +0.73¢ | 82; −0.27¢ |
| YES / midpoint −2¢ | 80; 43 | 3.00¢ | +1.70¢ | 80; +0.70¢ |
| NO / midpoint −2¢ | 80; 43 | 3.00¢ | +1.70¢ | 80; +0.70¢ |
| YES / bid +1¢ | 18; 14 | 1.00¢ | −0.50¢ | 0; not eligible |
| NO / bid +1¢ | 18; 14 | 1.00¢ | −0.50¢ | 0; not eligible |

The preregistered game-cluster bootstrap for unadjusted mean savings collapses to the displayed fixed value in every cell: respectively [1.00, 1.00], [2.00, 2.00], [3.00, 3.00] and [1.00, 1.00] cents for each side. This is a mechanical consequence of the observed cent-grid spreads, **not** a useful interval for future profitability. One date cannot represent date-to-date uncertainty. The +1¢ midpoint-floor and bid+1¢ cases fail the preregistered passive/no-above-midpoint gate; the table does not silently treat them as fills.

The [public fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) says the default maker multiplier is zero and lists exceptions; the [fee page](https://kalshi.com/fee-schedule) lists maker charges for most combos. The fee page's dynamic non-standard series table was not independently recoverable in this environment. Exact series, account, date, size and rounding must be authenticated before real maker costs are claimed. The 0.07 formula above is a conservative proxy, not an assertion that these hypothetical maker orders would incur that fee.

## Evidence and limits

[Compressed raw receipts](receipt.json.gz) retain exact source bytes, SHA256, URLs and UTC/monotonic request timestamps. The [independent verification](verification.json) checked all 8 response hashes and reconstructed the prices, valid rules, fee arithmetic and second-snapshot crossing flags for all 532 intention rows. It did not independently verify schedule matching, selection completeness, venue-clock synchronization, book status between snapshots, actual arrival, fill, injury news or settlement. Market selection used the committed round-223 selector and requires two valid initially priced team markets, so this sample excludes less complete listings and is not representative of all college games. The 1¢/2¢ spread concentration may be a consequence of the listing and book eligibility filters.

After the outcome embargo, an independently committed, rule-audited grader must confirm final settlements and handle nonbinary values before grading asks; [the present grader is intentionally disabled](grade_after_embargo.py). In parallel, a separately preregistered prospective collection should retain a complete book/trade path, gaps, as-known tips, exact market rules, news receipt times, and defensible queue/arrival bounds. Compare both directions and every fixed cell, cluster by physical game and date, correct the complete family, and retain fee/+1¢ stress. If queue cannot be evidenced, show outcome-conditioned bounds rather than guess a haircut.

## Scoreboard and parlay readiness

| Sport / market | New priced / settled observations | Model / ask log loss | Calibration; paper ROI at ask |
|---|---:|---|---|
| NCAAB game winners | 172 sides / 0 | Unknown / unknown | Unknown; unknown |
| NBA player props | 0 / 0 | Unknown / unknown | Unknown; unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

The previously exposed selected mixed-sport Nov 13–15 reference remains n=473, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; it is not this study. No independent model probabilities were frozen here. Newly graded 75–<85% / 85–<95% model legs: **0 / 0**. This round built **0** paper 750x+ tickets, observed **0** combo maker prices and **0/0** newly settled ticket hits; full-day totals, calibrated joint chance and actual fill haircut are unknown. Before costs, gross break-even probabilities are **0.133333% for 750x** and **0.100000% for 1000x**; no gap to a valid joint estimate can be computed.

No orders, bets, RFQs or tickets were placed. No NBA 2026–27 holdout, named sealed pools, prior preregistrations, live services, real-bet files or deployed models were accessed or modified. Local commits only.
