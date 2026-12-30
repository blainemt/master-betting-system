**Blaine's Kalshi scale plan — November 4, 2026**

The goal is to earn thousands, then hundreds of thousands, then millions. The present record does not support increasing stakes. Across every one of the **61 archived Kalshi tickets**, documented all-in outlay is **$156.49**, proceeds are **$35.16**, and net trading P&L is **-$121.33 (-77.5%)**. All 61 tickets are now settled or have an irreversible component loss; none needs a future winning leg to decide its loss. Two returned money, including one scalar payout. The 30 tickets whose actual fee-inclusive maximum payout was at least 250x returned **$0 on $66.33 staked**.

There are two useful research leads: Dabble normal-line Less selections, and a tightly restricted live NBA rebound rule. Neither has established a scalable Kalshi profit at executable prices. The best current deployment is paper research with **$0 allocated to a newly promoted strategy**. The next milestone is 300 or more prospectively recorded, price-qualified decisions with a positive lower confidence bound on net return, rather than a particular large cash.

This report includes newly settled November 4 bets and recovers an older 833x ticket omitted from the prior dollar audit. It does not merely repeat the earlier −75.3% ROI. Market extracts run from 2026-11-05T06:34:26.987266+00:00 to 2026-11-05T06:35:04.659064+00:00; public settlement refresh finished 2026-11-05T08:22:24.506532+00:00. These are UTC timestamps. The market inputs were sealed on November 4 Pacific time; the final settlement refresh extended into November 5 Pacific time to verify the completed November 4 tickets. The bankroll reference is Blaine's $0.89, with $0.8936 saved in the latest receipt; no account balance was queried. P&L here is documented trading P&L, not a reconstruction of deposits, withdrawals, taxes or every account adjustment.

The evidence is preserved in [capture_manifest.json](capture_manifest.json), five sealed compressed column extracts, and the public [settlement evidence](settlements.json.gz). Each database was opened with SQLite `mode=ro` and `query_only`. Each extract is a consistent read of that SELECT, while the three databases were captured separately. This is a retrospective audit of an archive that has already been studied repeatedly. Its slices are research diagnostics, not a fresh blind trial. Repeated snapshots, rungs, players and overlapping tickets do not create independent bets.

The cash record is complete for the documented Kalshi packet scope. [kalshi_tickets.csv](kalshi_tickets.csv) provides every ticket, stake, saved fee, contract count, proceeds, P&L, exact source and settlement basis. [kalshi_legs.json.gz](kalshi_legs.json.gz) provides all 1,503 leg appearances, including player/team where saved. There are 806 distinct ticker/side/mode selections; binary hit rates below exclude scalar results, and repeated exposure within a mode counts once. Pregame/live labels follow the saved packet categories; some just-started or mixed-time tickets were originally labeled pregame, so those categories are descriptive rather than a strict causal pregame/live comparison.

The recovered longshot has the exact same two 3+ goal ticker/side selections in `data/real_entries.jsonl`. Its saved “stake” equals 1,923.07 contracts × $0.0012 = $2.307684 before its $0.161416 fee. Its all-in debit is therefore **$2.4691**, not $2.307684. Its parent market confirms the loss. This audit also restores the four November 3 parent identifiers from their combined receipt file; all 61 packets now match public parent settlements and exact selected leg sets. Two old live entries have only rounded saved stakes; their parent settlements are verified, while the original cash/fee precision remains limited. Saved receipts, rather than a reconstructed fee formula, control historical accounting. See [ground_truth_manifest.json](ground_truth_manifest.json) for source hashes.

| Kalshi exposure | Tickets | All-in stake | Proceeds | Net P&L |
| --- | --- | --- | --- | --- |
| All documented | 61 | $156.49 | $35.16 | -$121.33 |
| Pregame | 48 | $85.61 | $4.42 | -$81.19 |
| Live | 13 | $70.88 | $30.74 | -$40.14 |
| Actual maximum ≥250x | 30 | $66.33 | $0.00 | -$66.33 |

Actual combo CLV is **unavailable for all 61 tickets**. The captured stores do not contain paired entry and preclose quotes for those exact parent combinations. Settlement payout is not a closing price. It would be incorrect to multiply component midpoints, call the result the combo close, and claim a CLV edge. Each ticket explicitly records this gap.

We can measure a narrower component diagnostic: a saved displayed component ask compared with the last valid native bid/ask within 15 minutes before actual game start, after placement. There are 257 covered appearances, or 156 distinct ticker/side components. Their average selected-side midpoint movement is **−2.70 cents per contract**. This is a displayed-component price proxy, with incomplete coverage and selected exposure; it is not the actual combo's executed CLV. All covered and uncovered legs have reasons in [real_leg_clv_proxies.csv](real_leg_clv_proxies.csv), with coverage in [clv_coverage.json](clv_coverage.json).

Dabble's record has a different limit: the grades exist, but actual cash receipts mostly do not. All **28 archived slips or delivery versions** are listed in [dabble_slips.csv](dabble_slips.csv), including candidate pools, an ambiguous delivery, offered variants, superseded revisions and pre-window entries. They must not all be summed as 28 verified independent cash tickets. Every slip has actual profit and actual return recorded as unknown. One ambiguous 20-leg delivery still has an unresolved leg. Exact grouping, final trimmed ticket size, boosts/shields, payout adjustments and many actual stakes are missing.

The four saved stakes total $13.80. Applying their standard-table payout scenarios gives $31.05 returned and +$17.25, but **that is a scenario, not realized Dabble P&L**: some original lines moved and actual terms were not retained. A source manifest with 11 legs may have been trimmed to seven; no hindsight subset is chosen. Standard Hedge partial payouts also mean a slip labeled “L” for failing to sweep can still return money. There are no fully swept delivered slips in this audit window, but that does not mean no Hedge payout. Every graded slip, including its known stake and scenario, appears below.

| Dabble evidence population | Wins / graded | Hit rate | 95% date-cluster interval |
| --- | --- | --- | --- |
| Delivered Less, unique full-game legs | 110/181 | 60.8% | 51.8% to 75.4% |
| Delivered non-TD Less | 96/165 | 58.2% | 50.9% to 73.4% |
| Delivered More | 25/35 | 71.4% | 64.8% to 90.0% |
| Displayed normal-line Less | 6094/9664 | 63.1% | 61.4% to 65.0% |
| Displayed normal-line More | 3044/5930 | 51.3% | 49.8% to 53.1% |

The displayed comparison retains the first pregame forecast at the exact Dabble event/player/stat/strike/side, including a boost or shield at the same strike. It is **forecast accuracy, not additional placed bets**. The 9,664 graded Less rows span just nine event dates and 141 games, and 2,690 additional Less rows remain unresolved in that comparison; grading availability may be selective. The date bootstrap is more realistic than treating every player/rung as independent, but nine dates still provide weak protection against season or selection changes.

Normal-line Less has shown a substantial **accuracy advantage** over normal-line More in the displayed archive: 63.1% versus 51.3%. The standard unadjusted 16-leg Hedge mathematical break-even is about 52.916%, under its binomial assumptions. Delivered non-TD Less is 96/165, or 58.2%, with a 50.6–65.4% ordinary Wilson interval and a 50.9–73.4% date-cluster interval. That narrower real-delivery population does not establish a positive payout-adjusted ROI. Delivered More is 25/35 and promising on its small selected sample; the broad displayed More population is much weaker. Do not discard an individual More type solely because the aggregate is weak, or export the Dabble Less percentage unchanged to a Kalshi NO rung.

These findings justify a predeclared normal-line Less test with verified final slip receipts. They do not justify buying every under, treating a normal Dabble line as equivalent to any Kalshi alternate rung, or multiplying 16 marginal hit rates without accounting for dependence and payout changes. The full scorecards by sport/stat/side are in [dabble_scorecards.json](dabble_scorecards.json); the date-level reconstruction is [dabble_cluster_results.json](dabble_cluster_results.json).

The plausible Kalshi edges have to clear a single price test. If a contract costs `a` plus fee `F` per contract, call its all-in cost `c`. With our probability `p`, expected profit per contract is `p − c`; expected profit per dollar staked is `p / c − 1`. A 95% likely leg costs too much if its all-in price is 97 cents. An estimated probability must come from our calibrated model; market prices can supply a value check or veto.

For scenarios this study uses the official July 7, 2026 event-contract schedule: general taker coefficient 0.07, applicable series multipliers, and total cost rounded upward to $0.0001. A 90-cent one-contract purchase costs $0.9063. Maker charges depend on the series; ordinary uncovered series have a zero maker multiplier, while listed exceptions and combinations differ. Combo makers generally face a 0.035 coefficient under the listed multiplier. Requesting a combo does not make the customer the market maker. Historical fills retain their actual saved fee. The PDF's illustrative tables still show older coarse rounding; the scenario code follows its operative formula text. Verify the actual series schedule and debit before any future authorized execution. [Official fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), [current fee page](https://kalshi.com/fee-schedule).

Our direct single-market model test matches only the same sport, event, normalized player, stat and exact strike. It uses a quote captured at or before the model decision, no more than 60 seconds old, and the first eligible model decision per selection. It rejects copied market-probability metadata and live placement flags. Quotes after the decision never fill a missing entry. This leaves 490 unique matches; 48,353 displayed rows lacked an eligible quote. The replay covers player props and game totals; spread/home-away semantics were not guessed into an incorrect match. Model versions vary across the archive.

Each replay buys one contract at the displayed selected-side ask and charges the scenario fee. This is a price-availability counterfactual, not a historical fill claim. Missing labels stay unresolved; they are excluded from the graded return denominator, not counted as wins. Thresholds below are parallel descriptive cuts, not five independently validated strategies.

| Asserted model profit per contract ≥ | Graded / selected | Wins | One-contract ROI | 95% date-bootstrap ROI |
| --- | --- | --- | --- | --- |
| 0% of $1 | 129/138 | 70 | -5.6% | -20.7% to 12.5% |
| 1% of $1 | 116/125 | 63 | -4.8% | -20.4% to 12.7% |
| 2% of $1 | 100/109 | 57 | 1.1% | -13.4% to 17.2% |
| 5% of $1 | 63/67 | 33 | -6.2% | -27.5% to 13.8% |
| 10% of $1 | 31/34 | 15 | -9.9% | -42.7% to 24.7% |

The ≥2-cent slice won 57/100 and returned +1.07% on $56.3947 of one-contract cost, with a −13.4% to +17.2% date interval. Its available display-to-close movement averaged −0.84 cents. The ≥5-cent slice lost 6.17%, and the ≥10-cent slice lost 9.88%. More asserted model edge did not reliably produce more profit. The ≥2-cent slice's **equal-dollar** mean return was **−2.87%**, even though its one-contract return was positive; varying entry costs change the stake weighting. A bankroll simulation must use the same staking convention as its estimated edge. The empirical nonnegative Kelly solution is zero for every tested equal-dollar population. See [matched_model_decisions.csv.gz](matched_model_decisions.csv.gz), [model_edge_types.json](model_edge_types.json) and [empirical_growth.json](empirical_growth.json).

Posting limits can improve price without improving the underlying forecast. The maker diagnostic posts one cent above the best YES bid, only when that is strictly below the ask, using the first eligible pregame window quote per ticker. Of **7,406 offers with a subsequent capture within 30 minutes**, **264 (3.6%)** had their next captured ask touch the proposed limit. Median price-plus-taker-fee improvement was **3.24 cents per contract** under a zero maker-fee scenario, roughly 6.5% of a 50-cent entry. But those touched offers had their next midpoint **0.91 cents below the proposed limit on average**. This is adverse-selection evidence, not proof of profitable spread capture. The median next capture was 18.2 minutes later, far too sparse to infer a queue fill or intraminute cancellation.

A maker earns the spread only after favorable fills and inventory management; buying near the bid and selling near the ask is not a guaranteed round trip. Queue ahead, cancellations, competitor speed, public trades, latency and conditional markouts are missing. Identified maker fill count, net profit per dollar and executable daily capacity are therefore **unknown**, not the 3.6% touch rate times every displayed size. A first prospective maker arm should use one-contract paper offers, an inventory cap, a fixed cancel age and markouts at 1/5/30/60 seconds. [Maker observations](maker_observations.csv.gz), [maker summary](maker_summary.json).

News sniping has a measurable monitoring lag but no proven execution edge. The archive contains **552,917 news-lag checks** for **582 news events**. Collapsing repeated checks leaves 44,119 moved book/player/stat/side cells and 556 events with a detected move. Median first detected move is **3.13 minutes**, with a 10th–90th percentile range of 11.2 seconds to 88.9 minutes. Only **8** moved cells are Kalshi.

Those are detector-clock lags, with coarse sampling and censored no-moves. They do not show that we learned the news before a tradable Kalshi quote changed. Some pre-news snapshots are already stale. No dollars of post-news fills are verified. Estimated executable ROI is unavailable and proven capacity is $0. The correct experiment logs source publication, our receipt, model recomputation, native price/depth, exchange trade/cancel sequence and delivery latency on the same clock. It includes no-response and no-edge news events, and participation/scalar-rule effects. [News summary](news_summary.json).

The strongest Kalshi probability lead is the restricted live NBA rebound rule from the existing frozen PBP study. It uses only clocks 12, 24, 30, 36, 40, 44, 46 and 47; our calibrated p in 92–97%; a starter currently on court; fewer than four fouls; at least five prior games; score margin strictly below 15; at least three designated team starters on court; a valid reconstructed lineup; one or two rebounds still needed; and at least four minutes remaining. It selects the first qualifying state per game/family, with the original threshold/player tie order. It is not a continuous scan for whichever leg later wins.

The separate February 8–28 validation was **56/56**, with a Wilson lower bound of 93.58%. The March–April test was **160/165**, or 96.97%, with a Wilson interval of **93.10–98.70%** across 42 dates. These are historical selected-game outcomes, not a current-season trading return. The validation sample still misses the preexisting 100-game validation gate. Current captured in-game real-bet rebounds were only 22/30, or 73.3%; they are a different unrestricted selection process. Do not substitute 160/165 for every live rebound.

The price sensitivity below uses the historical point estimate and its Wilson lower endpoint. Selecting on price can change the selected population's win probability, so even the lower-endpoint column is a scenario rather than a guaranteed bound for cheap quotes.

| YES ask | One-contract all-in cost | ROI at 160/165 | ROI at historical Wilson lower |
| --- | --- | --- | --- |
| $0.88 | $0.8874 | 9.3% | 4.9% |
| $0.90 | $0.9063 | 7.0% | 2.7% |
| $0.92 | $0.9252 | 4.8% | 0.6% |
| $0.95 | $0.9534 | 1.7% | -2.3% |
| $0.97 | $0.9721 | -0.2% | -4.2% |

At a 90-cent ask, this is +7.00% using 160/165 and +2.73% using the historical lower endpoint. At 95 cents, the latter becomes negative. Our paper engine uses the more conservative minimum of the row's own p and a **92% research floor**, then requires at least a two-cent per-contract price gap. That floor is explicitly not a certified current-season confidence bound. We found **zero synchronized current-season fixed-rule price/size candidates** in the available archive; live scheduled-start snapshots alone cannot establish the PBP state. There are 510 rebound tickers with a quote at/after scheduled start, but no complete fixed-rule linkage. Therefore actual edge per dollar and live-rule capacity remain unmeasured. [Frozen evaluator](../codex_live_2026-11-03/evaluate.py), [original evidence policy](../codex_live_2026-11-03/evidence_policy.json), [live book coverage](live_rebound_book_summary.json).

Cross-market arbitrage needs stronger conditions than a probability disagreement. For a simple binary outcome, buying a Kalshi contract at all-in `c` and the opposite sportsbook outcome with implied probability `q` locks a gain only if `c + q < 1`, both legs fill at the required sizes, and their settlement rules produce complementary payouts. The audit compares exact prop/total strikes, opposing sides, and two quotes no more than 30 seconds apart, with neither quote borrowed from the future. It finds **12,480 matched rows** and **34 first-per-market/book/day apparent covers**, across 34 markets and 6 dates. Median apparent combined-capital return is **0.8%**; maximum is **6.3%**.

There are **zero verified executable arbitrages**. Sportsbook limits, actual acceptances, clock latency and DNP/push/OT/cancellation equivalence are not established. Especially on player props, a sportsbook void and Kalshi scalar resolution can leave a loss even when the headline binary cover looks safe. Kalshi size alone does not identify two-venue capacity. Do not size the hedge from the full sportsbook stake: to match $1 winning payout, its cost is `q`, and total committed capital is `c + q`. [Apparent covers with row IDs and both times](arb_candidates.csv.gz), [arb summary](arb_summary.json).

Combo maker pricing mostly removes the attractive headline payout in these records. For 57 packets with both saved product-of-asks and actual entry price, median retained posted payout is **82.8%**; the range is 2.2% to 181.4%. Values above 100% demonstrate that component and RFQ clocks differ. The earlier stratification had only three one-leg-per-game records with enough data, versus 36 with four or more legs in one game. Their median retention was 93.6% versus 60.4%; this small selected comparison does not identify causation.

If a displayed 500x becomes 22% of that payout, it becomes 110x before fees; at 70–90% retention it becomes 350–450x. The relevant value test is the model's **joint** probability versus the exact combination's all-in cost. A product of marginal asks is not an executable combo quote or an independent joint forecast. Existing logs held 99 RFQs but just one explicit multiple-quote panel. They cannot estimate shopping gains or missing maker capacity. The largest documented stake in this packet archive is **$12.65**, not evidence that the same offer accepts $1,000. Actual combo realized return was −77.5%; no positive maker-discount ROI or scalable combo capacity is identified. [Pricing audit](parlay_pricing.json), [earlier full quote-panel audit](../codex_parlay_strategy_2026-11-04/quote_audit.json). Kalshi documents live RFQ pricing, unguaranteed fills and product/scalar settlement in its [combo rules explanation](https://help.kalshi.com/en/articles/13823820-combos). No RFQ was sent for this task.

The practical strategy ranking is therefore:

1. **Restricted live-rebound singles, paper only:** strongest separate-game probability evidence; the next experiment must measure prices, conditional calibration, latency and available size.
2. **Normal-line Less transfer test:** strongest broad displayed normal-line signal; require a calibrated own forecast at the exact Kalshi NO strike and an executable price, alongside a separate Dabble receipt test.
3. **Maker singles on genuinely validated game lines or props:** possible execution improvement; the current touch data show why fills and adverse selection must be measured first.
4. **News and cross-venue covers:** promising mechanisms with insufficient synchronized execution evidence; maintain paper denominators and settlement equivalence checks.
5. **Big combo construction:** current realized evidence is poor, pricing coverage is insufficient, and joint tail uncertainty is large. Keep its research allocation zero.

None of this ranks a demonstrated profitable production strategy. It ranks the next experiments by evidence quality and the missing measurement that can disprove them.

Liquidity sets a second ceiling. The store has **694,001 ladder snapshots**, **37,885 distinct tickers**, and 17 series. There are 539,807 valid two-sided pregame rows and 7,713 valid rows at/after scheduled start; other valid rows lack a usable start time and are not silently called pregame. The representative capacity sample chooses the **last valid snapshot 15–120 minutes before start**, once per ticker/event day: 25,916 market-day observations across nine event dates. It is not one simultaneous entire-market book.

Captured market metadata contains top bid/ask sizes. The [raw-capture audit](raw_capture_inventory.json) finds zero saved orderbook URLs. We do not have a time series of all price levels or queue sequences for the evaluated markets. Thus dollars at the best ask are measurable; the shape of price impact after that level, replenishment and our fills are not. Kalshi's book represents YES and NO bids; each ask is the complement of the opposite bid. Missing NO ask size is filled only by the equivalent YES bid size, never a guessed constant. [Orderbook mechanics](https://docs.kalshi.com/getting_started/orderbook_responses).

Across representative observations, median YES top depth is $153.95, the 90th percentile is $2,643.32, median NO top depth is $79.80, and median spread is 0.02. Prices and depths vary dramatically by series:

| Series | Market-days | Median YES dollars | 90th pct YES dollars | Median NO dollars | Median spread |
| --- | --- | --- | --- | --- | --- |
| KXNBA3PT | 3275 | $72.24 | $955.97 | $47.74 | 4.0 cents |
| KXNBAAST | 2457 | $50.40 | $1,117.55 | $33.06 | 4.0 cents |
| KXNBAPRA | 1656 | $69.53 | $1,239.62 | $25.24 | 9.0 cents |
| KXNBAPTS | 2860 | $72.45 | $1,830.30 | $39.64 | 3.0 cents |
| KXNBAREB | 3320 | $89.05 | $1,249.26 | $23.59 | 4.0 cents |
| KXNBASPREAD | 2122 | $439.84 | $14,455.38 | $1,969.09 | 1.0 cents |
| KXNBATOTAL | 1885 | $884.18 | $10,026.82 | $901.80 | 1.0 cents |
| KXNFLPASSYDS | 171 | $576.00 | $6,335.78 | $168.02 | 1.0 cents |
| KXNFLREC | 707 | $97.83 | $2,215.50 | $169.75 | 2.0 cents |
| KXNFLRECYDS | 1107 | $388.11 | $3,155.36 | $375.36 | 1.0 cents |
| KXNFLRSHYDS | 473 | $249.84 | $3,647.25 | $358.02 | 1.0 cents |
| KXNFLSPREAD | 228 | $23,684.02 | $243,522.13 | $38,826.34 | 1.0 cents |
| KXNFLTOTAL | 171 | $32,703.92 | $307,982.81 | $16,864.23 | 1.0 cents |
| KXNHLGOAL | 2527 | $434.78 | $2,380.19 | $24.75 | 2.0 cents |
| KXNHLPTS | 2412 | $21.93 | $294.68 | $24.33 | 3.0 cents |
| KXNHLSPREAD | 168 | $2,478.09 | $22,483.31 | $12,929.48 | 1.0 cents |
| KXNHLTOTAL | 377 | $2,401.07 | $24,199.13 | $598.31 | 1.0 cents |

The sum of the two side displays at those separate per-market window times averages **$16,137,188.47 per observed event date**. This large inventory number is not daily executable edge capacity: it includes both alternative sides, opposing outcomes and nested rungs, correlated markets, different clock times and a few very large NFL books. Many of those prices are efficient or bad for our model. Observed within-day increases in cumulative pregame contract volume average about **7,051,388 contracts per date**, but contracts are not stake dollars, first-to-last sampling misses turnover, and no share of that volume is proven accessible to us at an edge. See [representative books](capacity_representatives.csv.gz), [series capacity](capacity_by_series.csv) and [observed volume](observed_volume_daily.csv).

The more relevant inventory is the quoted size beside our own model's apparent value decisions. At each net ROI level below, each ticker/day is counted once on its strongest asserted side. These are observed one-pass sizes at decision times, not refill assumptions, and the denominator is all nine observed event dates. The model edge is unvalidated:

| Asserted fee-net model ROI ≥ | Market-days | One-pass displayed stake, all dates | Per observed date | Median market stake | Validated positive-edge capacity |
| --- | --- | --- | --- | --- | --- |
| 1.0% | 129 | $36,350.64 | $4,038.96 | $55.93 | $0 established |
| 3.0% | 114 | $31,216.63 | $3,468.51 | $51.60 | $0 established |
| 5.0% | 92 | $25,250.65 | $2,805.63 | $42.00 | $0 established |
| 10.0% | 61 | $18,405.03 | $2,045.00 | $51.00 | $0 established |

The same matrix by sport is [capacity_by_roi.csv](capacity_by_roi.csv); fixed per-contract gaps are in [model_edge_summary.json](model_edge_summary.json). A conservative future capacity calculation should walk the full opposite-side book, stop at the marginal all-in price where `p_lower / c − 1` falls below the chosen ROI floor, and aggregate by physical game as well as series. Count only new size supported by trade/replenishment evidence; never add the same 50 contracts again at every poll. Record the resulting volume-weighted price and fees. At present, depth beyond the first level and validated `p_lower` are unavailable, so an exact positive-edge price-impact curve cannot honestly be estimated.

For actual **individual bet sizes**, the observed top level gives a useful limit:

| Series | YES top covers $1k | YES top covers $10k | YES top covers $100k |
| --- | --- | --- | --- |
| KXNBAREB | 12.6% | 0.0% | 0.0% |
| KXNBAPTS | 16.8% | 0.6% | 0.0% |
| KXNBATOTAL | 47.4% | 10.1% | 0.2% |
| KXNFLSPREAD | 87.3% | 58.3% | 22.4% |
| KXNFLTOTAL | 93.0% | 76.0% | 29.2% |
| KXNHLPTS | 1.2% | 0.0% | 0.0% |

An NBA rebound bet of $1,000 exceeds the first ask level in about 87.4% of representative markets; no observed rebound YES first level covers $10,000. NHL points is tighter still. NFL totals often cover five figures, but there are only two relevant observed dates and no independent game-line edge here. These are all-rung unconditional book statistics; the safe live-rebound slice could be much thinner. Paying through more levels to reach a desired stake can erase the edge.

If **$1k/$10k/$100k instead means bankroll**, a 10% cash-at-risk daily limit gives at most <redacted>/<redacted>/$10,000 of one-cycle daily turnover, before the value-capacity limit. At a hypothetical verified 3% net ROI, that is $3/$30/$300 expected daily profit, or $750/$7,500/$75,000 over 250 active days. If strategy capacity is only $100/day, all three bankrolls earn only $3/day in expectation. Current proven daily positive-edge turnover is $0, so those profit figures are scenarios. [scale_ceiling.csv](scale_ceiling.csv) gives 1/3/5% ROI and capacity cases.

The bankroll math should begin with measured returns. The actual ticket population has a −88.9% equal-dollar mean return and sample return variance 0.3694; the ≥2-cent matched singles population has a −2.87% equal-dollar mean and variance 0.7336. Their historical nonnegative Kelly optimum is **zero**. Expected log growth is concave, and its derivative at zero is the expected return; a negative derivative rules out a positive optimum on this empirical distribution. This does not prove every future sports strategy fails. It shows why the present record cannot finance a positive-edge growth projection.

For a future binary single with all-in cost `c`, true probability `p`, and fraction `f` of cash at risk, the win wealth factor is `1 + f(1/c − 1)` and the loss factor is `1 − f`. Full Kelly is `max(0, (p − c)/(1 − c))`; quarter-Kelly uses one fourth of it. Return variance per dollar is `p(1−p)/c²`. With overlapping games or correlated selections, optimize the joint bankroll outcome rather than adding independent Kelly fractions.

The reproducible simulator starts at $0.8936 plus explicit hypothetical deposits. It uses 5,000 paths over 365 days, reserves a whole daily batch, rounds down to whole contracts, caps each bet at 1% of cash and a batch at 10%, and assumes at most <redacted> available per bet. No borrowing or same-batch reuse of unsettled winnings occurs. The live scenario allows four opportunities per day, roughly 165 historical selected games / 42 dates **before** a price gate; actual price-qualified frequency could be lower. The diversified 3% comparator uses an unmeasured ten opportunities/day. Deposits are cash contributions, never profit. Fractional contracts could reduce the operational minimum if supported; they do not create edge.

At the present bankroll, all capped scenarios hold cash: even one near-90-cent contract is above the risk allowance. A $100 seed is enough to consider a $1 risk ceiling only after a strategy is validated; a deposit alone does not pass that gate. The table shows quarter-Kelly capped single scenarios. Its “lower” probability is the historical 160/165 Wilson endpoint, not a certified current price-conditioned bound:

| Scenario | Initial / monthly deposit | Year-end median | 5th–95th pct cash | Median profit excluding deposits |
| --- | --- | --- | --- | --- |
| live_point_at_90 | $100.00 / $0.00 | $205.31 | $182.82–$225.93 | $104.42 |
| live_point_at_90 | $100.00 / $100.00 | $2,214.37 | $2,050.19–$2,377.40 | $913.47 |
| live_point_at_90 | $1,000.00 / $100.00 | $4,695.32 | $4,257.94–$5,146.63 | $2,494.43 |
| live_lower_at_90 | $100.00 / $0.00 | $136.70 | $120.70–$152.70 | $35.80 |
| live_lower_at_90 | $100.00 / $100.00 | $1,580.88 | $1,424.71–$1,752.58 | $279.99 |
| live_lower_at_90 | $1,000.00 / $100.00 | $2,914.54 | $2,547.30–$3,327.34 | $713.65 |
| hypothetical_3pct_net | $100.00 / $0.00 | $202.99 | $105.66–$432.23 | $102.10 |
| hypothetical_3pct_net | $100.00 / $100.00 | $2,161.02 | $1,288.75–$3,757.87 | $860.13 |
| hypothetical_3pct_net | $1,000.00 / $100.00 | $4,463.94 | $2,326.91–$8,991.60 | $2,263.05 |

Even the favorable live point-estimate scenario with $100 now and $100/month has median year-end cash around $2,214, including $1,300 of deposits. The historical-lower scenario has median $1,581, or about $280 of trading gains beyond the original $0.8936 and deposits. None of these capped live simulations reached $100,000 or $1 million. They assume the same favorable entry price is repeatedly available, transferable historical accuracy, and four qualifying games every day. Those assumptions are unproven.

Risk of ruin has two meanings here. With ideal continuously divisible fractional sizing below 100%, the bankroll need not hit exact zero; it can still become too small to trade. We report **operational ruin** as cash below the cost of one contract, and also a 50% peak-to-trough drawdown. Without deposits, the starting $0.8936 is already below the $0.9063 live scenario contract. Its zero trading losses reflect abstention, not a successful growth strategy. In 5,000 capped ordinary 3%-edge paths with $1,000 initially and $100/month, about 1.22% hit a 50% drawdown under independent draws; dependence and probability error can be worse. “Zero observed ruin” is not zero true ruin risk.

Full and quarter-Kelly outputs are both saved. On high estimated-edge live bets, the 1% risk limit binds both, so their implemented stake can be identical. [probability_error_stress.json](probability_error_stress.json) separately removes those prudential caps and uses the optimistic 160/165 probability for sizing while the actual win rate falls. It includes same-day shocks, so it exposes estimation error instead of granting the simulator an oracle that always shrinks Kelly when truth deteriorates.

| Actual win rate, sized as 96.97% | Kelly fraction | Per-bet cap | Median year-end cash from <redacted> seed | P(50% drawdown) | P(cash below one contract) |
| --- | --- | --- | --- | --- | --- |
| 90.0% | quarter=0.25 | 1.0% | $90.49 | 0.0% | 0.0% |
| 90.0% | quarter=0.25 | 100.0% | $5.12 | 99.9% | 0.0% |
| 90.0% | fraction=1.0 | 1.0% | $90.49 | 0.0% | 0.0% |
| 90.0% | fraction=1.0 | 100.0% | $3.20 | 99.9% | 2.6% |
| 88.0% | quarter=0.25 | 1.0% | $90.25 | 0.0% | 0.0% |
| 88.0% | quarter=0.25 | 100.0% | $4.95 | 100.0% | 0.0% |
| 88.0% | fraction=1.0 | 1.0% | $90.25 | 0.0% | 0.0% |
| 88.0% | fraction=1.0 | 100.0% | $3.17 | 100.0% | 2.2% |

An additional historical repeat-loss stress samples equal-dollar returns from all 61 actual tickets and repeats $1 entries ten times/day, pausing whenever cash is below <redacted>. All 4,000 simulated paths with either a $100 or $1,000 one-time deposit reached that operational floor within a year. With $100/month, the median year-end cash was only about <redacted> after <redacted> deposited. This is a warning from the observed loss distribution, not a precise forecast of future ruin: it assumes the old mix repeats, and ignores same-ticket dependence, which can make losses more concentrated. Kelly on that distribution holds cash. [empirical_growth.json](empirical_growth.json), [bankroll scenarios](bankroll_scenarios.csv), [simulation code](bankroll.py).

Long parlays cannot turn ordinary high leg accuracy into 90–95% ticket accuracy. Under independence:

| True leg probability | 10-leg ticket hit | 20-leg ticket hit | 40-leg ticket hit |
| --- | --- | --- | --- |
| 85.0% | 19.7% | 3.9% | 0.2% |
| 90.0% | 34.9% | 12.2% | 1.5% |
| 95.0% | 59.9% | 35.8% | 12.9% |
| 97.0% | 73.7% | 54.4% | 29.6% |

Forty 95% legs have two expected misses and cash only 12.85% of the time. Missing one to three legs is consistent with ordinary compounding. A 40-leg ticket needs roughly **99.737% per leg** for 90% ticket accuracy, or **99.872%** for 95%, assuming independence. Correlation changes the product, but that does not create free payout: makers can price the dependence, and shared exposure magnifies portfolio losses. A fairly priced 90%-winning ticket pays only about 1.11x before costs. Combining a 90% hit rate with a 250x payout would imply $225 expected return per dollar, an extraordinary pricing error that this archive does not show.

The preferred structure after validation is **many separately priced singles spread across physical games**, with cash held when there is no value. A two- or three-leg combo is only a comparator when its exact quote beats a separately calibrated joint forecast and its concentration/settlement terms are acceptable. One game per ticket is the initial research baseline; multiple rungs on one athlete do not diversify. No combo is described as correlation-safe merely because the players differ. The earlier equal-budget portfolio study found fully settled three-disjoint-ticket ROI −6.6% and four-use 12-ticket-wheel ROI −18.4% under modeled 80% retention. The wheels failed even a 30x minimum payout gate on later dates. That was modeled pricing, not actual executable subset quotes, but it does not support scaling wheels. [Prior portfolio audit](../codex_parlay_strategy_2026-11-04/REPORT.md).

This singles-first research recommendation follows the current request's permission to compare singles and small combinations. It does not silently change Blaine's existing ≥250x combo-builder rule or any serving builder.

Game lines are part of the capacity path. The captured `game_lines.db` has 26,522 joined records, but timestamps matter: only 48 NBA, 57 NHL and 15 NFL events in the observed-pregame central-market group. NFL also has 7,369 documented closing spread/total games and other historical sources. These provide distribution training and later-outcome tests, but a retrospective close cannot be an entry-time signal. The current store has no comparable CFB/CBB game-line training inventory in this extraction. Exact rows by sport/market/timing status are in [game_line_inventory.csv](game_line_inventory.csv).

Research should fit our own possession/score or goal/drive distributions with predecision team strength, lineup, rest, venue and pace inputs, validate by season and event date, and calibrate ML/spread/total/team-total cells separately. Use margins and blowout risk to constrain prop minutes. The prior NFL virtual alternate-line experiment found strong score-tail hit rates, but it used thresholds around historical closes without native alternate prices; it does not establish a tradable model edge. NBA/NHL totals and NFL spreads/totals have the displayed depth needed for larger stakes if an independently calibrated own model can beat fees and price impact. No game-line type earns promotion merely from this liquidity table.

The promotion roadmap is conditional on evidence, with a default cash allocation of zero. A large winning ticket alone never advances a stage. If a gate fails, remain in paper or return to the last proven smaller stage; keep the frozen model and rejection record so the denominator cannot be rewritten.

| Stage | Size / capital envelope | Required promotion evidence | Stop or demote rule |
| --- | --- | --- | --- |
| 0: now | Paper only; real research stake $0 | Finish synchronized price/state/depth collection; immutable receipts; exact-fee accounting. Freeze rule/model before forward outcomes. Rebound evidence must reach ≥100 separate validation games. | Missing clocks, identity, price, fees or settlement rules → skip. |
| 1: initial validation | $1–$5 only after a paper gate, explicit future authorization and roughly $100–$500 ring-fenced bankroll; ≤1% per bet | ≥300 distinct graded prospective bets, ≥100 physical games and ≥30 independent slates; net ROI lower 95% bound >0 with game/slate clustering; exact-line CLV lower bound >0; calibrated price-conditioned probabilities. Compare incumbent and cash; count all rejected/unfilled opportunities. | Any data-integrity failure stops admission. >5pp calibration deterioration, negative rolling CLV/ROI evidence or a 10% bankroll drawdown → paper review. |
| 2: repeatability | $5–$25, still ≤quarter-Kelly and ≤1%/bet, ≤5%/game, ≤10%/slate | ≥1,000 total graded bets and ≥60 slates, fresh untouched block confirms stage-1 edge; net positive after actual fees/slippage; both probability and fill models calibrated; daily depth supports at least 5× intended usage. | At 10% drawdown cut sizes in half; 20% peak drawdown stop and revalidate. Thresholds are risk policy, not claimed optimal rules. |
| 3: modest scale | $25–$100, with ≥$2.5k–$10k bankroll and no greater risk fractions | ≥3,000 graded bets / ≥100 slates, relevant season transition checked; positive net-return lower bound at new size; measured book walk/queue fills and inventory tails; separate paper controls for maker vs taker. | Reject added size when marginal edge falls below the validated floor. No averaging down to regain a target. |
| 4: thousands | $100–$1,000 only if bankroll and measured per-market marginal depth support it | At least another independent quarter at target-size paper execution; actual-size slippage, queue/latency, withdrawals and operations reconciled. $1k/market is ineligible for most present NBA props. | Cap strategy turnover at validated opportunity capacity; unused cash stays unused. |
| 5: larger business | $10k–$100k tickets require roughly $1m–$10m bankroll at 1% risk, plus suitable markets | Multi-season edge after model and execution costs; deep game-line capacity or many independent markets; robust operations, inventory and concentration model. No date promise. | Never infer $100k quote acceptance from a $1 quote. Reassess marginal profit after each size increase. |

N≥300 is a floor, not enough evidence by itself. For a 3% net edge around a roughly 52-cent all-in contract, the probability gap is only about 1.6 points; a simple independent binomial calculation needs on the order of **4,000 bets** just to put a normal-approximation two-sided 95% lower bound above break-even at the point estimate. Shared games, multiple testing, model changes and a desired power target require more. Predeclare the primary endpoint and a fixed evaluation date or use an anytime-valid interval; do not promote on the first lucky daily crossing. Unresolved outcomes remain in coverage reports and sensitivity bounds.

At a verified 3% return per staked dollar, $1,000 cumulative profit requires about **$33,333 of turnover**; $100,000 requires **$3.33 million**; $1 million requires **$33.33 million**. To earn $100,000 or $1 million over 250 active days needs roughly **$13,333/day or $133,333/day of genuinely positive-edge turnover**, respectively, before operating costs and taxes. At a 10% daily bankroll allocation that suggests at least about $133,333 or $1.33 million of capital, plus the capacity. These are arithmetic targets, not demonstrated available trades. At 1% net ROI the turnover requirement triples. [Required turnover](required_turnover.csv).

The exact next three builds are:

1. **Complete the synchronized live-rebound paper feed around the working engine delivered here.** At each of the eight fixed clocks, submit the complete player bundle using the frozen model and correct earlier-game priors. Join exact athlete/team/event/native rung, record our state receipt time, exchange quote time and full depth/trades, then run the fixed first-state rule. Freeze feature/model hashes and record skips as well as paper intents. Measure conditional win rate by ask band and markouts before estimating ROI or turnover. This is the first build priority because 160/165 is the strongest separate-game probability evidence and the missing price evidence is decisive.
2. **Close the cash ledger and run the normal-line Less transfer experiment.** Preserve original Dabble receipts with final trimmed leg sets, adjusted payout table, stake and actual credit; join exact prestart and closing quotes. Register normal-line Less by sport/stat without treating thousands of displayed rows as paid bets. Paper an exact-rung Kalshi NO single only when our model and fresh price qualify; compare it against the Dabble selection and cash. The deliverable is an append-only, all-venue ledger with actual dollars and paired CLV, not another aggregate accuracy card.
3. **Build a calibrated game-line and execution capacity test.** Produce independent ML/spread/total/team-total forecasts for NBA/NHL/NFL, with CFB/CBB only after adequate timestamped inputs exist. Compare taker vs fixed maker quotes using recorded queues/trades, markouts, cancellations and full-depth book walks. Evaluate marginal after-fee ROI at $1/$5/$25/$100 and only then larger increments, with game-level inventory caps. Add news and cross-venue controls to the same clocked dataset. This build is the route to larger capacity if its forecast and execution evidence pass.

The first working component is [paper_live_rebounds.py](paper_live_rebounds.py). It has a frozen-model scoring path for raw current player features, a JSONL decision input, strict state/quote clocks, exact player/game/rung matching, price/depth gates, first-state consumption even when price fails, quarter-Kelly risk ceilings and append-only output under [research/paper_trading/scale_live_rebounds_v1](../paper_trading/scale_live_rebounds_v1/). It imports no network or execution client. Every record says `paper_only=true`, `order_ready=false` and `assumed_filled=false`. A paper intent reserves hypothetical cash; it does not count as a fill or profit. There is no ongoing scheduler or daemon.

The real archive replay logged **165 skips and zero hypothetical fills**, all because synchronized native quotes were absent. No synthetic winning fills were inserted. Unit tests separately exercise a labeled synthetic qualifying quote, wrong rung/player/game, stale/future clocks, missing depth, risk sizing at $0.8936, outcome leakage, frozen-model inference, fee/scalar accounting and protection of real-bet/slip files. A prospective complete clock-bundle collector is still required; this component does not claim that a production live feed exists.

Reproduce the sealed analysis from the repository root:

```bash
python3 research/codex_scale_plan_2026-11-04/ground_truth.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_scale_plan_2026-11-04/analyze_markets.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_scale_plan_2026-11-04/supplement.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_scale_plan_2026-11-04/dabble_uncertainty.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_scale_plan_2026-11-04/bankroll.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_scale_plan_2026-11-04/empirical_growth.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_scale_plan_2026-11-04 -p 'test_scale_plan.py' -v
python3 research/codex_scale_plan_2026-11-04/paper_live_rebounds.py --replay
python3 research/codex_scale_plan_2026-11-04/write_report.py
```

`capture.py` refuses to overwrite a sealed extraction; use a new research directory for a new capture. `ground_truth.py --refresh` makes public settlement GETs only and is intentionally outside the sealed offline replay. The ordinary ground-truth replay reuses the saved settlement response. The paper journal deduplicates identical decision inputs; later runs append a new run summary, never erase prior entries. For new decision JSONL use `paper_live_rebounds.py --input /path/to/rows.jsonl`; add `--score-players` only for complete raw feature rows produced with prior-only inputs. The hypothetical bankroll default is explicitly $100 for research; it is not the account balance and does not authorize capital deployment.

The validation result is **nine targeted tests passed**; see [tests_final.log](tests_final.log). Original `data/real_bets` files and Dabble slip manifests matched their initial hashes. 9 list Markdown files changed while other Codex runs were active; their hashes are recorded in [protection_check.json](protection_check.json), and none was reverted or edited by these scripts. This task writes only its research directory and its uniquely named paper-trading subdirectory. It placed no bet, order or RFQ, deleted no data, restarted neither :8787 nor the recorder, and did not push. The local commit is recorded in the final task response.

Official market mechanics were verified from the linked Kalshi primary sources. Firecrawl was unavailable because its connected account had insufficient credits; web retrieval supplied the documentation. A separate direct PDF GET received HTTP 429, so the evidence record clearly says it used the web tool rather than claiming a successful downloaded PDF. [Official-source notes](official_sources.json).

The detailed ticket tables below are a reviewable accounting appendix. Payouts include scalar treatment where applicable. Source identifiers link to immutable originals; complete source/fee fields remain in the machine-readable files.

| Every Kalshi ticket | Mode | Legs: win/loss/scalar/pending | All-in stake | Proceeds | Net P&L | Actual combo CLV |
| --- | --- | --- | --- | --- | --- | --- |
| [combo_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_combo_2026-10-21_legs.json) | pregame | 36/7/0/0 | $4.90 | $0.00 | -$4.90 | unavailable |
| [combo2_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_combo2_2026-10-21_legs.json) | live | 8/6/0/0 | $2.78 | $0.00 | -$2.78 | unavailable |
| [combo3_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_combo3_2026-10-21_legs.json) | live | 5/6/0/0 | $9.07 | $0.00 | -$9.07 | unavailable |
| [bet4_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_bet4_2026-10-21_legs.json) | live | 4/0/0/0 | $8.60 | $30.74 | $22.14 | unavailable |
| [bet5_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_bet5_2026-10-21_legs.json) | live | 6/3/0/0 | $8.88 | $0.00 | -$8.88 | unavailable |
| [bet6_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_bet6_2026-10-21_legs.json) | live | 3/2/0/0 | $12.65 | $0.00 | -$12.65 | unavailable |
| [bet7_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_bet7_2026-10-21_legs.json) | live | 2/2/0/0 | $9.12 | $0.00 | -$9.12 | unavailable |
| [bet8_2026-10-21](/workspace/master-betting/data/real_bets/kalshi_bet8_2026-10-21_legs.json) | live | 3/2/0/0 | $9.20 | $0.00 | -$9.20 | unavailable |
| [longshot_833_2026-10-28](/workspace/master-betting/data/real_bets/kalshi_longshot_833_2026-10-28_legs.json) | pregame | 0/2/0/0 | $2.47 | $0.00 | -$2.47 | unavailable |
| [soft_stack_2026-10-28](/workspace/master-betting/data/real_bets/kalshi_soft_stack_2026-10-28_legs.json) | pregame | 41/1/0/0 | $2.49 | $0.00 | -$2.49 | unavailable |
| [live_soft_2026-10-28](/workspace/master-betting/data/real_bets/kalshi_live_soft_2026-10-28_legs.json) | live | 15/5/0/0 | $2.50 | $0.00 | -$2.50 | unavailable |
| [soft_pg_2026-10-28](/workspace/master-betting/data/real_bets/kalshi_soft_pg_2026-10-28_legs.json) | pregame | 29/13/0/0 | $2.21 | $0.00 | -$2.21 | unavailable |
| [A1_strong_large_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_A1_strong_large_2026-10-29_legs.json) | pregame | 30/1/0/0 | $1.38 | $0.00 | -$1.38 | unavailable |
| [A2_strong_soft_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_A2_strong_soft_2026-10-29_legs.json) | pregame | 16/0/1/0 | $1.39 | $4.42 | $3.03 | unavailable |
| [B1_large_700_1000x_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_B1_large_700_1000x_2026-10-29_legs.json) | pregame | 41/4/0/0 | $1.37 | $0.00 | -$1.37 | unavailable |
| [B2_alt_700_1000x_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_B2_alt_700_1000x_2026-10-29_legs.json) | pregame | 28/5/1/0 | $1.38 | $0.00 | -$1.38 | unavailable |
| [C1_alt_500x_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_C1_alt_500x_2026-10-29_legs.json) | pregame | 45/4/0/0 | $1.37 | $0.00 | -$1.37 | unavailable |
| [C2_nhl_nogoal_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_C2_nhl_nogoal_2026-10-29_legs.json) | pregame | 23/3/0/0 | $1.37 | $0.00 | -$1.37 | unavailable |
| [C3_massive_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_C3_massive_2026-10-29_legs.json) | pregame | 46/9/0/0 | $1.30 | $0.00 | -$1.30 | unavailable |
| [C4_hit_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_C4_hit_2026-10-29_legs.json) | pregame | 17/3/1/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [C5_live_2026-10-29](/workspace/master-betting/data/real_bets/kalshi_C5_live_2026-10-29_legs.json) | live | 11/4/0/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [A_big_2026-10-30](/workspace/master-betting/data/real_bets/kalshi_A_big_2026-10-30_legs.json) | pregame | 10/3/0/0 | $1.37 | $0.00 | -$1.37 | unavailable |
| [B_5x_2026-10-30](/workspace/master-betting/data/real_bets/kalshi_B_5x_2026-10-30_legs.json) | pregame | 6/2/0/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [C_200x_2026-10-30](/workspace/master-betting/data/real_bets/kalshi_C_200x_2026-10-30_legs.json) | pregame | 13/1/0/0 | $4.63 | $0.00 | -$4.63 | unavailable |
| [C_500x_2026-10-30](/workspace/master-betting/data/real_bets/kalshi_C_500x_2026-10-30_legs.json) | pregame | 10/4/0/0 | $2.58 | $0.00 | -$2.58 | unavailable |
| [K250_2026-10-30](/workspace/master-betting/data/real_bets/kalshi_K250_2026-10-30_legs.json) | pregame | 7/3/0/0 | $1.36 | $0.00 | -$1.36 | unavailable |
| [k85b_2026-10-31](/workspace/master-betting/data/real_bets/kalshi_k85b_2026-10-31_legs.json) | pregame | 11/1/0/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [a175_2026-10-31](/workspace/master-betting/data/real_bets/kalshi_a175_2026-10-31_legs.json) | pregame | 18/1/0/0 | $1.38 | $0.00 | -$1.38 | unavailable |
| [a250_2026-10-31](/workspace/master-betting/data/real_bets/kalshi_a250_2026-10-31_legs.json) | pregame | 20/1/0/0 | $1.38 | $0.00 | -$1.38 | unavailable |
| [d800_2026-10-31](/workspace/master-betting/data/real_bets/kalshi_d800_2026-10-31_legs.json) | pregame | 33/7/0/0 | $1.36 | $0.00 | -$1.36 | unavailable |
| [d500_2026-10-31](/workspace/master-betting/data/real_bets/kalshi_d500_2026-10-31_legs.json) | pregame | 29/6/0/0 | $1.32 | $0.00 | -$1.32 | unavailable |
| [nfl_n1000_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_n1000_2026-11-01_legs.json) | pregame | 28/11/0/0 | $1.87 | $0.00 | -$1.87 | unavailable |
| [nfl_n500_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_n500_2026-11-01_legs.json) | pregame | 27/10/0/0 | $1.90 | $0.00 | -$1.90 | unavailable |
| [nfl_n250_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_n250_2026-11-01_legs.json) | pregame | 21/10/0/0 | $1.94 | $0.00 | -$1.94 | unavailable |
| [nfl_td1_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_td1_2026-11-01_legs.json) | pregame | 6/5/0/0 | $2.63 | $0.00 | -$2.63 | unavailable |
| [nfl_alta_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_alta_2026-11-01_legs.json) | pregame | 27/10/0/0 | $1.89 | $0.00 | -$1.89 | unavailable |
| [nfl_altb_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_altb_2026-11-01_legs.json) | pregame | 25/9/0/0 | $1.94 | $0.00 | -$1.94 | unavailable |
| [nfl_altc_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_nfl_altc_2026-11-01_legs.json) | pregame | 25/10/0/0 | $1.80 | $0.00 | -$1.80 | unavailable |
| [day2_b_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_day2_b_2026-11-01_legs.json) | pregame | 26/9/0/0 | $1.49 | $0.00 | -$1.49 | unavailable |
| [day2_c_2026-11-01](/workspace/master-betting/data/real_bets/kalshi_day2_c_2026-11-01_legs.json) | pregame | 27/6/0/0 | $1.50 | $0.00 | -$1.50 | unavailable |
| [nov2_live2_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_live2_2026-11-02_legs.json) | live | 13/2/0/0 | $2.61 | $0.00 | -$2.61 | unavailable |
| [nov2_live3a_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_live3a_2026-11-02_legs.json) | live | 12/2/0/0 | $1.31 | $0.00 | -$1.31 | unavailable |
| [nov2_a_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_a_2026-11-02_legs.json) | pregame | 37/1/0/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [nov2_b_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_b_2026-11-02_legs.json) | pregame | 36/1/0/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [nov2_c_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_c_2026-11-02_legs.json) | pregame | 32/1/0/0 | $1.39 | $0.00 | -$1.39 | unavailable |
| [nov2_big1_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_big1_2026-11-02_legs.json) | pregame | 37/4/0/0 | $1.34 | $0.00 | -$1.34 | unavailable |
| [nov2_big2_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_big2_2026-11-02_legs.json) | pregame | 45/4/0/0 | $1.32 | $0.00 | -$1.32 | unavailable |
| [nov2_safe25_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_safe25_2026-11-02_legs.json) | pregame | 40/4/0/0 | $2.30 | $0.00 | -$2.30 | unavailable |
| [nov2_live1_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_live1_2026-11-02_legs.json) | live | 14/2/0/0 | $1.38 | $0.00 | -$1.38 | unavailable |
| [nov2_live4m_2026-11-02](/workspace/master-betting/data/real_bets/kalshi_nov2_live4m_2026-11-02_legs.json) | live | 18/3/0/0 | $1.38 | $0.00 | -$1.38 | unavailable |
| [nov3_nov3_small_legs](/workspace/master-betting/data/real_bets/kalshi_nov3_nov3_small_legs.json) | pregame | 15/1/0/0 | $1.80 | $0.00 | -$1.80 | unavailable |
| [nov3_nov3_large2_legs](/workspace/master-betting/data/real_bets/kalshi_nov3_nov3_large2_legs.json) | pregame | 41/4/0/0 | $1.79 | $0.00 | -$1.79 | unavailable |
| [nov3_nov3_x300b_legs](/workspace/master-betting/data/real_bets/kalshi_nov3_nov3_x300b_legs.json) | pregame | 19/7/0/0 | $1.44 | $0.00 | -$1.44 | unavailable |
| [nov3_nov3_x500b_legs](/workspace/master-betting/data/real_bets/kalshi_nov3_nov3_x500b_legs.json) | pregame | 20/6/0/0 | $1.50 | $0.00 | -$1.50 | unavailable |
| [nov4_safe_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_safe_legs.json) | pregame | 9/2/0/0 | $1.50 | $0.00 | -$1.50 | unavailable |
| [nov4_big1_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_big1_legs.json) | pregame | 13/3/0/0 | $1.49 | $0.00 | -$1.49 | unavailable |
| [nov4_big2_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_big2_legs.json) | pregame | 13/3/0/0 | $1.49 | $0.00 | -$1.49 | unavailable |
| [nov4_big3_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_big3_legs.json) | pregame | 10/6/0/0 | $1.44 | $0.00 | -$1.44 | unavailable |
| [nov4_safe30_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_safe30_legs.json) | pregame | 19/1/0/0 | $1.50 | $0.00 | -$1.50 | unavailable |
| [nov4_safe50_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_safe50_legs.json) | pregame | 20/1/0/0 | $1.49 | $0.00 | -$1.49 | unavailable |
| [nov4_safe3_legs](/workspace/master-betting/data/real_bets/kalshi_nov4_safe3_legs.json) | pregame | 9/1/0/0 | $2.90 | $0.00 | -$2.90 | unavailable |

Every archived Dabble slip/version is below. A standard-table return multiple is an unadjusted scenario; it is not an actual cash credit. Candidate pools and revisions remain visible and separate. Actual P&L and actual CLV remain unknown for every row because the necessary paired receipts/quotes are missing.

| Every Dabble slip/version | Cohort | Win/loss/void/unresolved | Saved stake | Standard return scenario | Actual P&L / CLV |
| --- | --- | --- | --- | --- | --- |
| 2026-10-21_entry1 | pre_window | 12/4/0/0 | $5.00 | 3x | unknown / unavailable |
| 2026-10-21_entry2 | pre_window | 11/5/0/0 | $3.30 | 1x | unknown / unavailable |
| 2026-10-21_entry3 | pre_window | 12/4/0/0 | $4.00 | 3x | unknown / unavailable |
| 2026-10-28_less16 | delivered | 10/6/0/0 | $1.50 | 0.5x | unknown / unavailable |
| 2026-10-29_initial_top20 | ungrouped_candidates | 9/11/0/0 | unknown | not established | unknown / unavailable |
| 2026-10-29_slip1 | delivered | 7/7/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-29_slip2 | ambiguous_delivery | 7/12/0/1 | unknown | not established | unknown / unavailable |
| 2026-10-30_1q_candidates | ungrouped_candidates | 5/13/0/0 | unknown | not established | unknown / unavailable |
| 2026-10-30_3k15 | delivered | 7/8/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_3k16 | delivered | 7/9/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_7k | delivered | 8/8/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_kahuna | delivered | 7/9/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_kahuna_variant | offered_variant | 7/9/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_last2 | delivered | 9/7/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_slip1 | delivered | 8/8/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_slip1_morning | archived_revision | 9/6/1/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_slip2 | delivered | 7/8/1/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_slip2_morning | archived_revision | 6/9/1/0 | unknown | 0x | unknown / unavailable |
| 2026-10-30_slip3 | delivered | 6/10/0/0 | unknown | 0x | unknown / unavailable |
| 2026-10-31_d16 | delivered | 13/3/0/0 | unknown | 8x | unknown / unavailable |
| 2026-11-01_props16 | delivered | 10/6/0/0 | unknown | 0.5x | unknown / unavailable |
| 2026-11-01_td_safe | delivered | 14/2/0/0 | unknown | 20x | unknown / unavailable |
| 2026-11-01_td_scorer | delivered | 10/6/0/0 | unknown | 0.5x | unknown / unavailable |
| 2026-11-02_d16 | delivered | 14/2/0/0 | unknown | 20x | unknown / unavailable |
| 2026-11-03_dabble | delivered | 2/3/0/0 | unknown | 0x | unknown / unavailable |
| 2026-11-03_delivered11b | delivered | 9/2/0/0 | unknown | not established | unknown / unavailable |
| 2026-11-03_delivered16 | delivered | 9/7/0/0 | unknown | 0x | unknown / unavailable |
| 2026-11-03_delivered8 | delivered | 3/5/0/0 | unknown | 0x | unknown / unavailable |

Native Kalshi bet-type hit rates count each ticker/side once per pregame/live mode, excluding scalar outcomes from the binary denominator. These are selected legs bought inside combos, not realized single-bet ROI. A high hit rate at a higher cost can still lose money, and games/players overlap. Full precision and Wilson intervals are in [kalshi_hit_types.json](kalshi_hit_types.json).

| Mode | Series | Side | Wins / binary grades | Hit rate | Scalar/pending |
| --- | --- | --- | --- | --- | --- |
| live | KXNBA3PT | no | 2/2 | 100.0% | 0 |
| live | KXNBA3PT | yes | 4/11 | 36.4% | 0 |
| live | KXNBAAST | yes | 15/20 | 75.0% | 0 |
| live | KXNBAGAME | yes | 2/3 | 66.7% | 0 |
| live | KXNBAPTS | no | 2/3 | 66.7% | 0 |
| live | KXNBAPTS | yes | 26/29 | 89.7% | 0 |
| live | KXNBAREB | yes | 22/30 | 73.3% | 0 |
| live | KXNBASPREAD | yes | 10/11 | 90.9% | 0 |
| live | KXNBATOTAL | no | 0/1 | 0.0% | 0 |
| live | KXNBATOTAL | yes | 4/10 | 40.0% | 0 |
| live | KXNHLGAME | yes | 1/2 | 50.0% | 0 |
| live | KXNHLGOAL | no | 3/3 | 100.0% | 0 |
| live | KXNHLSPREAD | no | 1/1 | 100.0% | 0 |
| live | KXNHLTOTAL | no | 1/3 | 33.3% | 0 |
| pregame | KXNBA3PT | no | 10/16 | 62.5% | 0 |
| pregame | KXNBA3PT | yes | 56/66 | 84.8% | 0 |
| pregame | KXNBAAST | no | 4/4 | 100.0% | 0 |
| pregame | KXNBAAST | yes | 76/87 | 87.4% | 0 |
| pregame | KXNBAGAME | yes | 6/7 | 85.7% | 0 |
| pregame | KXNBAPRA | yes | 1/2 | 50.0% | 0 |
| pregame | KXNBAPTS | no | 2/2 | 100.0% | 0 |
| pregame | KXNBAPTS | yes | 27/35 | 77.1% | 0 |
| pregame | KXNBAREB | no | 0/1 | 0.0% | 0 |
| pregame | KXNBAREB | yes | 134/145 | 92.4% | 1 |
| pregame | KXNBASPREAD | no | 2/3 | 66.7% | 0 |
| pregame | KXNBASPREAD | yes | 5/7 | 71.4% | 0 |
| pregame | KXNBATEAMTOTAL | yes | 46/53 | 86.8% | 0 |
| pregame | KXNBATOTAL | no | 1/2 | 50.0% | 0 |
| pregame | KXNBATOTAL | yes | 21/24 | 87.5% | 0 |
| pregame | KXNCAAF1HTOTAL | yes | 1/3 | 33.3% | 0 |
| pregame | KXNCAAFSPREAD | yes | 0/2 | 0.0% | 0 |
| pregame | KXNCAAFTEAMTOTAL | yes | 8/10 | 80.0% | 0 |
| pregame | KXNCAAFTOTAL | yes | 5/5 | 100.0% | 0 |
| pregame | KXNCAAMB1H | yes | 5/5 | 100.0% | 0 |
| pregame | KXNCAAMBGAME | yes | 5/6 | 83.3% | 0 |
| pregame | KXNCAAMBSPREAD | yes | 5/5 | 100.0% | 0 |
| pregame | KXNCAAMBTOTAL | yes | 4/5 | 80.0% | 0 |
| pregame | KXNFLGAME | yes | 1/1 | 100.0% | 0 |
| pregame | KXNFLPASSYDS | yes | 6/7 | 85.7% | 0 |
| pregame | KXNFLREC | yes | 5/7 | 71.4% | 0 |
| pregame | KXNFLRECYDS | yes | 25/35 | 71.4% | 0 |
| pregame | KXNFLRSHYDS | yes | 7/10 | 70.0% | 0 |
| pregame | KXNFLSPREAD | no | 1/1 | 100.0% | 0 |
| pregame | KXNFLTD | yes | 6/11 | 54.5% | 0 |
| pregame | KXNFLTOTAL | no | 1/1 | 100.0% | 0 |
| pregame | KXNFLTOTAL | yes | 2/2 | 100.0% | 0 |
| pregame | KXNHLGAME | yes | 2/3 | 66.7% | 0 |
| pregame | KXNHLGOAL | no | 34/39 | 87.2% | 1 |
| pregame | KXNHLGOAL | yes | 0/2 | 0.0% | 0 |
| pregame | KXNHLPTS | yes | 5/9 | 55.6% | 0 |
| pregame | KXNHLSPREAD | no | 9/11 | 81.8% | 0 |
| pregame | KXNHLTOTAL | no | 4/6 | 66.7% | 0 |
| pregame | KXNHLTOTAL | yes | 32/35 | 91.4% | 0 |
