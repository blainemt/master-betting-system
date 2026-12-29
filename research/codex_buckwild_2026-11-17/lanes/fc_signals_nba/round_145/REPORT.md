# Head coach: the scorer passed its examples but its significance test can fail

Round 144 made a useful F3 arithmetic scorer and was candid that it had no real priced signal. Its synthetic tests did not check whether a zero-mean binary payoff satisfies the sign-flip test's symmetry assumption. That matters: a low p-value can appear under an exact no-edge model. The next drill is to obtain the original timestamped signal-to-native-ask-to-final-settlement chain and review valid inference before treating any score as a certification. This round does not deliver a real-price economic test.

**Verdict: NEEDS_FORWARD_DATA.** Newly authenticated source signals / priced contracts / settled games / economic tests: **0 / 0 / 0 / 0**. Two already-open studies, F2/F5 and F3, are formally reported below; neither is scored, retired or changed. New economic preregs/cohorts: **0 / 0**. Local economic BY m=0; effects, CIs, adjusted economic p-values, model/market log loss, calibration and ask-plus-fee ROI are **undefined**. No feature or ticket rule was promoted. Confidence is high in the exact synthetic counterexample, unknown in any actual signal's edge.

## Exact counterexample: profitable-looking sample, zero expected profit

The preregistered [synthetic experiment](PREREG.md), committed as `7654353cc` before calculation, assumes 20 independent identical binary games with a 90¢ ask, 0.63¢ unrounded fee, 90.63% win probability and hence **exactly zero expected net profit** per contract. Its fabricated win/loss net is +9.37¢ / −90.63¢. There is no actual market, source or NBA result in this experiment.

[Exact enumeration](exact_null.py) of all 21 possible win counts and all sign patterns yields:

- A nominal two-sided 5% sign-flip test rejects with probability **14.8028%** under this exact zero-mean null.
- All 20 games win with probability **13.9778%**; on that sample the exact two-sided sign-flip p-value is **0.000001907** even though the strategy's expected net is zero.
- With four tests and BY q=.10, the sufficient raw threshold is **0.012**. The exact probability of crossing that threshold for this one null is **14.0044%**. BY needs valid individual p-values; correction does not cure an invalid marginal test.
- Running round 144's unchanged scorer on the fabricated all-win data (`bid=.89`, `ask=.90`, opposite ask `.12`) produces follow-net Monte Carlo p **0.00009999**, BY-adjusted q **0.00020831** and sample mean net **+9.37¢**. These numbers describe a synthetic sample, not a priced trading result. Its fixed 10,000-draw Monte Carlo floor is compatible with the BY threshold, though the exact and Monte Carlo tests are distinct.

The grouped combinatorial calculation agrees for every win count with an independently implemented per-game dynamic recurrence; weights sum to one and the null mean is verified using exact rational arithmetic. Full numeric output is in [exact_null_results.json](exact_null_results.json). The counterexample disproves automatic validity for the **zero-mean return** null when payoff signs are not exchangeable. It does not show every sign-flip assumption is false, validate an alternative test, establish the false-positive rate on actual NBA data, or test the log-loss and bootstrap procedures. Round 144 already disclosed the sign-exchangeability assumption; this quantifies why it cannot simply be assumed from a fair binary contract. Do not use this scorer's net p/q as certification without independent statistical review and a prospectively specified valid approach; do not revise the frozen protocol after observing results.

## Existing studies: what is still missing

**F2/F5 news and monitor timing.** [Round 120](../round_120/REPORT.md) reported discovery Oct 21–Nov 15: 1,405 schedule-linked status-mention rows, 75 documents, 37 games; validation Nov 16–23: 4,042 rows, 172 documents, 61 games. At each of 90/30/5 minutes, **zero** passed its known-time plus recorded-document-receipt proxy. The monitor subset had zero schedule-linked status rows in those dates. These are exposed, previously reported counts and not independently verified current source truth. Exact-ticker mapping among authenticated eligible signals is **undefined (0/0)**. No repricing lag, economic direction or return is established. [Per-day counts](../round_120/news_coverage_daily.csv) include the dates with no eligible data.

**F3 money-versus-ticket divergence.** [Round 139](../round_139/REPORT.md) reported 4,246 schedule-linked discovery consensus rows across 187 games and 868 validation rows across 59 games. All failed the pre-tip flag and were close-only, precluding its 30-minute test; the reported proxy-eligible count was zero at each 90/30/5-minute screen. Exact-ticker mapping among authenticated eligible signals is **undefined (0/0)**, not a market-listing rate. [Per-day counts](../round_139/coverage_daily.csv) are previously reported, not freshly queried. Follow and fade are unestimated, not disproved. The original discovery and validation windows are exposed and cannot alone establish independent OOS evidence.

The parent Nov 25–Dec 21 holdout remains sealed, including metadata, prices and outcomes; this round did not access it. The extension and original promotion gates remain unchanged. Family-wide adaptive F1–F6 test count is unknown. [Collection handoff](REQUEST_UPDATE.md) specifies source and extraction receipts, no-change/failed polls, exact identity, independently timed native two-sided asks and depth, final settlement and decision-level denominators. The user restricts edits to this round plus optional shared logs, so the handoff is local rather than a shared request-file edit. No Firecrawl call was made.

## Scoreboard and long-ticket readiness

| Sport / market | Newly eligible priced / settled | Model vs market log loss / calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA F2/F5 injury-sensitive props | 0 / 0 | Unknown / unknown | Unknown / unknown |
| NBA F3 moneyline | 0 / 0 | Unknown / unknown | Unknown / unknown |
| Other NBA markets and sports | Not assessed | Unknown / unknown | Unknown / unknown |

Round-built ≥750x paper tickets / authenticated maker payouts / positive EV proven / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket count, actual payout-implied probability, calibrated joint probability and fill haircut remain unknown. Gross pre-cost break-even is **0.133333% at 750x** and **0.100000% at 1000x**; the gap to a validated joint is unknown. No executable 99%-versus-50% discrepancy is demonstrated. The separately exposed Nov 13–15 selected mixed-sport reference is n=473, model/ask log loss .375/.313, hit/model/ask 89.6%/79.8%/90.6%; it is not a new OOS score.

Next: obtain and authenticate the requested receipts under the existing studies; score only after the applicable full windows, seals and settlement gates. Retain both directions, exact native side prices, game-cluster uncertainty, fee and +1¢ stress, global multiplicity and independent confirmation. Do not open another cohort while the lane has multiple frozen unscored cohorts. The 750 root-round reports present at inventory were mechanically read (4,128,268 bytes; path-and-content SHA-256 `9621981755a3e4928fd4e8818498c8b2c06d5e865389f8d905f1396e9e8f5844`), not substantively reviewed in full. No bets, orders, RFQs, tickets, source calls, sealed reads, protected-service changes or deployed model changes.
