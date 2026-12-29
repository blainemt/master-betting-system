# Parlay edge: top 10 testable claims for large Kalshi combos (Dec 1 2026)

Asked by Blaine Dec 1 2026 7:33 PM PT (via Grok Bot): how to win large parlays. Built by Web Research Scout. Research only: no bets, no live daemons or DBs touched, nothing pushed. Hold-out everywhere is 2026-27 only (standing orders line 63).

## Bottom line

- The evidence says large parlays are structurally expensive on Kalshi. Customers have lost about $1B since launch (InGame via Predicted), combos under 2c paid back about $0.85 per $1 before fees, the markup rises with leg count (Moshrefi), and the taker fee is 6.8% of stake on a 5c ticket.
- So the winning plan is not a trick; it is to cut cost per unit of true probability (price bucket, role as maker, quote shopping, fewer but better legs) and to keep only legs with real edge (marginal-leg rule, selection-aware recalibration).
- Two things are new this pass: k-of-n combos (allowed_leg_misses) and requester-ID visibility in RFQs. Both are untested; ranks 6 and 9 are quote-only experiments.
- Everything below is a hypothesis with a test, not a proven edge.

## Ranked top 10

### 1. PE-01 - Sub-2c combo price bucket carries an extra ~15% haircut before fees

- **Verification.** verified source (read the page this pass); our-data test not run
- **Dup-check.** Already FINDINGS #31 (KALSHI-SUB-2C-COMBO-HAIRCUT). Re-verified against the primary page; ranked #1 because every 100x-1000x ticket sits in this bucket.
- **Exact claim.** On Kalshi combos priced under 2c (50x+), the winners paid back about $0.85 per $1 spent before fees (14.9% short of fair). In every other price range the payback landed within about 3% of fair. The fee is also a bigger slice of a cheap ticket: 34c on a $5 ticket at 5c (6.8%) vs 18c on a $5 single at 50c (3.6%).
- **Testable prediction.** For our own fills, (model-fair price) / (quoted price) is lower and realized return per $1 is worse in the <2c bucket than in the 2-10c bucket, by roughly the same ~15 points. If so, a ticket should be bought under 2c only when model edge (model joint p / quote) exceeds about 1.15 plus fee; otherwise rebuild the same legs into a 2-10c ticket.
- **Data needed.** research/bankroll_scaling/safe_leg_requote_log.jsonl (base vs variant quotes), LEDGER.md fills, data/real_kalshi_combos.jsonl, our calibrated leg probabilities at quote time, Kalshi single-leg asks at the same timestamp.
- **How to measure.** Bucket by quoted price (<0.5c, 0.5-2c, 2-5c, 5-20c, 20c+). Per bucket: quote / model-fair, fee % of stake, realized return per $1 on settled tickets, and a bootstrap CI. Then simulate splitting the same dollars into several 2-10c tickets from the same legs and compare expected log growth after fees. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Roughly 15 points of expected return recovered on tickets that move from <2c to 2-10c, at the cost of a lower top-end multiple. Unknown until measured on our fills; the paper's sample is all Kalshi parlay customers, not us.
- **Would Kalshi price it?.** Yes. Kalshi itself prices this: the RFQ quote and the taker fee. We can read the quote for the <2c ticket and for 2-10c variants of the same legs before deciding (RFQ without accepting).
- **Sources.** https://newsletter.predicted.co/p/why-did-kalshi-parlay-customers-lose-1-billion (El Safy & Berisha, Nov 19 2026; opened and read: 3.56M trades, 342 random minutes, Sep 20-Nov 15 2026, InGame data)

### 2. PE-02 - Combo markup over the product of leg prices grows with leg count

- **Verification.** abstract verified (arXiv 2607.14430 opened). The fitted curve numbers (0.30 wins ~24%, 0.40 ~30%) come from our FINDINGS #19 only and I did not verify them in the paper body
- **Dup-check.** Already FINDINGS #19. Added: combos with more legs also get fewer quoters (Kalshi Help Center says longer or more complex combos can have fewer participants willing to quote), and LOPMM (arXiv 2607.18299) reports 87.03% of 7 days of Kalshi parlay trades have at most 13 legs and 95.13% at most 20, so 20+ leg tickets are in a thin tail.
- **Exact claim.** Kalshi cross-game parlays are priced above the product of their contemporaneous leg prices, with the overpricing growing in leg count, and this holds when the legs themselves are perfectly calibrated. So it is a markup at the parlay-pricing stage, not leg error.
- **Testable prediction.** Regressing log(quote) - sum(log(leg mid or ask)) on number of legs gives a positive, rising slope on our quote log. Each extra leg then needs model edge that beats the incremental markup, so the marginal leg in a 15-leg ticket must be better than the marginal leg in a 3-leg ticket.
- **Data needed.** safe_leg_requote_log.jsonl (legs, quote, ts), single-leg Kalshi asks at the same timestamps, real_kalshi_combos.jsonl fills.
- **How to measure.** Per leg-count bucket (2-3, 4-6, 7-10, 11-15, 16+): median and IQR of quote / product(leg asks) and quote / product(leg mids), plus quote / model-fair. Fit delta in C(p)=p - delta*p(1-p) only if realized hit rates are available. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Direction is documented for Kalshi in general; the size for our legs is unknown. Expect a few points on short combos and more as legs grow. Use as a per-leg edge hurdle, not as a ban.
- **Would Kalshi price it?.** Yes. The RFQ quote is exactly the markup. We can measure it on RFQs without accepting.
- **Sources.** https://arxiv.org/abs/2607.14430 (Moshrefi, Jul 15 2026; 23M moneyline trades) ; https://arxiv.org/abs/2607.18299 (LOPMM, abstract read) ; https://help.kalshi.com/en/articles/13823820-combos (opened: no leg cap listed; no quote means no fill)

### 3. PE-03 - Takers lose, makers win: price combos as a maker (resting bid) instead of always accepting RFQ quotes

- **Verification.** Becker abstract verified (SSRN 7217640 opened); combo maker-fee ratio verified in Kalshi changelog and fee-schedule excerpt (direct fee-schedule fetch blocked by a Vercel checkpoint). Whether a resting bid on a combo book fills at a better price is untested
- **Dup-check.** Partly known: research/market_scout/sweep1_findings_2026-12-01.md notes combo maker fees are 50% of taker and that our account was 294/296 taker fills. No existing entry tests acting as the maker on combos. Treat as NEW.
- **Exact claim.** Across 72.1M Kalshi trades liquidity takers earned -1.12% per trade and makers +1.12%, and maker returns did not depend on position direction (accommodating biased flow, not forecasting). Combo maker fees are 50% of the taker fee (independent NFL-only combos have no maker fee; fee-schedule excerpt lists combos 'excluding uncorrelated NFL'). Our fills are almost all taker.
- **Testable prediction.** For the same legs, a resting bid placed below the best RFQ quote on the combo's own order book either fills at a price better than the RFQ by more than the fee saved, or does not fill. If fills occur at all, the average all-in cost (price + fee) beats the RFQ taker cost. Caveat from the changelog: when a quoter executes against an order that has rested less than 5 seconds, the fees swap (quoter pays maker fee, the resting order pays taker fee), so a quickly hit bid pays the taker fee.
- **Data needed.** Read-only combo order-book snapshots (best bid/ask on the combo market) next to the RFQ quote at the same second for the same legs; fee-schedule table; resting-order outcomes only after Strategy Lab approves a tiny forward test.
- **How to measure.** Paper first: for N logged combos, record RFQ quote vs the combo book's best bid/ask. Count how often the book has any bid at all and how far below the RFQ price. Compute maker cost (50% fee) vs taker cost. Only then a preregistered forward test with tiny size. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Fee alone: at 5c the taker fee is about 0.0033 per contract (6.65% of price, my arithmetic: 0.07*0.05*0.95); half of that is about 3.3% of price. Fill probability is the unknown and could kill it (thin combo books; Kalshi says payout may be unavailable when nobody quotes).
- **Would Kalshi price it?.** Yes, Kalshi prices it directly (maker vs taker fee on combos). Whether a combo book has resting liquidity is read from the order book.
- **Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7217640 (Becker, The Microstructure of Wealth Transfer in Prediction Markets; SSRN date Jan 18 2026, while FINDINGS #40 says Aug 2026) ; https://docs.kalshi.com/changelog (Aug 20 and Aug 22 2026 entries: maker fees on combos, multiplier 0.5, 5-second fee swap, NFL-independent exemption) ; https://www.totalis.trade/blogs/kalshi-combos-vs-totalis-parlays (secondary; taker 0.07*p*(1-p), maker reduced by market)

### 4. PE-04 - Add a leg only if it is +EV at its RFQ marginal price (quote_with / quote_without)

- **Verification.** abstract verified (arXiv 2603.26620 opened). The marginal-price application to Kalshi RFQ is our inference
- **Dup-check.** Already FINDINGS #70 (PARLAY-ACTIVE-LEG-CRITERION) and related to #01 (safe-leg requote). Kept in the top 10 because it is the cleanest decision rule for building large parlays.
- **Exact claim.** Under multiplicative parlay pricing with independent events, a parlay is active if and only if each of its legs is active in the one-event Kelly problem, and growth lost by forbidding parlays is fourth order in a low-edge regime. For Kalshi RFQ the leg's price is not its own ask but quote(with leg) / quote(without leg).
- **Testable prediction.** A leg with p_model * [quote_with / quote_without] * (fee adjustment) <= 1 lowers expected log growth even when it raises the headline multiple. On our requote log, the 'safe' legs with the smallest marginal multiplier (near 1.00x) are the ones that fail this test most often.
- **Data needed.** safe_leg_requote_log.jsonl (base vs variant quotes), calibrated leg p, settlements.
- **How to measure.** For each logged variant: compute marginal multiplier, model p, edge test; compare realized return of 'active' vs 'inactive' legs. Independence assumption fails for correlated legs, so run separately on cross-game and same-game sets. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Drops legs that add risk without edge; likely reduces ticket length. Size unknown.
- **Would Kalshi price it?.** Yes. Requires two RFQs (with and without the leg), both readable without accepting.
- **Sources.** https://arxiv.org/abs/2603.26620 (Long, 2026; math.OC; 10 pages)

### 5. PE-05 - Selected legs are overconfident: recalibrate on the selection policy before multiplying

- **Verification.** supporting paper verified (arXiv 2611.22595 abstract opened; ad-ranking production setting, not betting). Applying it to our scanner is our hypothesis
- **Dup-check.** Already FINDINGS #113 (SELECTION-AWARE-LEG-RECALIBRATION). Re-verified source.
- **Exact claim.** A score calibrated on all items is not calibrated on the subset that passes a selection filter, and post-hoc selection-policy-aware recalibration (FAR) cut decision-time ECE by 60-80% in a live two-region production A/B test (their ranking setting). Our combo legs are the top-edge subset of all candidate legs.
- **Testable prediction.** Replaying our scanner's selection rule on history, legs that pass are overconfident (predicted p above realized), and the gap is larger for legs picked on larger model-minus-price edge. A calibrator fit only on selected legs reduces selected-leg ECE and log loss on held-out data. With 10-90 legs the error compounds multiplicatively in the combo.
- **Data needed.** Historical model predictions + Kalshi/book prices + outcomes 2021+; the scanner selection rule replayed; settled legs in LEDGER.md and data/real_kalshi_combos.jsonl.
- **How to measure.** ECE and log loss of selected legs under global vs selected-only calibrator; combo hit rate predicted vs realized by leg count. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Shrinks combo EV estimates; changes which legs make the cut. Magnitude unknown (their 60-80% figure is for ads, not betting).
- **Would Kalshi price it?.** Indirect. Kalshi prices the legs; the correction is ours. It tells us which quotes are truly above model fair price.
- **Sources.** https://arxiv.org/abs/2611.22595 (Somani et al., Lost in the Funnel) ; https://arxiv.org/abs/2611.38213 (PostTail threshold recalibration, abstract read; supporting)

### 6. PE-06 - Kalshi combos with allowed_leg_misses (k-of-n): check whether 'one miss allowed' is priced like a binomial

- **Verification.** field name and meaning read in the Kalshi API changelog (docs.kalshi.com/changelog). That entry is dated Dec 4 2026 and a related one Dec 3 2026, which is later than today's date, so treat date and live availability as unverified. Whether the Kalshi app or our account can request such combos is unverified. The pricing claim is untested
- **Dup-check.** NEW. Searched research/ and scripts/ for allowed_leg_misses and leg_miss: no hits besides unrelated text.
- **Exact claim.** Combo markets and RFQs on combos now include allowed_leg_misses: the number of selected legs that may lose while the combo still pays Yes (0 is a standard combo). A related entry says a combo that allows leg misses can settle at a fraction such as 0.0081. Our calculation: for 12 independent legs at 0.90 each, P(all hit) = 0.2824 and P(at most one miss) = 0.6590, 2.33x more likely.
- **Testable prediction.** If quoted prices for k=1 are close to the standard parlay price times the leg count factor (a binomial under independence), but real legs are positively correlated or our model beats the leg prices, then a k=1 ticket on 10-16 high-probability legs has a better hit rate per dollar than the k=0 version. Positive correlation helps k=0 more than k=1 (the all-hit event gains), so k=1 value is highest with negatively or weakly correlated legs. If makers price k=1 at a heavy markup, there is no edge.
- **Data needed.** RFQ quotes for the same leg set at k=0 and k=1 (and k=2) over many baskets; our leg probabilities; correlation estimates between legs; hit rates and payout fractions on any k>=1 tickets.
- **How to measure.** Quote-only study first: price(k=1) / price(k=0) vs model ratio P(at most 1 miss) / P(all hit) under independence and under a copula. Then, if the ratio is favorable, a preregistered forward paper test. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Unknown. A possible way to turn a 16-leg slip toward a higher hit rate (the Dabble goal in standing orders). Pure speculation until quotes are seen.
- **Would Kalshi price it?.** Yes if the product is live: Kalshi prices k>=1 combos by RFQ. If our account cannot request them, say so.
- **Sources.** https://docs.kalshi.com/changelog (Dec 3-4 2026 entries on allowed_leg_misses, value_dollars, is_ordered)

### 7. PE-07 - Correlated legs: price the joint with a copula and compare to the quote (same player, same game)

- **Verification.** Watts abstract verified (arXiv 2611.10152 opened); OddsShopper worked example read; whether Kalshi makers already price correlation is unverified
- **Dup-check.** Already FINDINGS #20 (NBA-SAME-PLAYER-COPULA). This pass adds the OddsShopper worked example and the explicit contrast with the cross-game markup in PE-02.
- **Exact claim.** A per-player Gaussian copula on points, rebounds and assists, fit only on that player's previous games, matches or beats independence at low thresholds and gives large gains at high joint thresholds (~22,000 player-observations). An independence product therefore underprices positively dependent overs. OddsShopper's illustration: legs at 60% and 45% give 27% if independent, but 33% if P(B|A)=55%.
- **Testable prediction.** On same-game and same-player stacks, the Kalshi quote sits at or above the independence product on average, but below a calibrated copula joint for a subset (positively dependent overs at high thresholds). In cross-game combos, correlation is zero by construction and the PE-02 markup is the whole story.
- **Data needed.** Player game logs 2021-22 to 2025-26; same-game combo quotes (quote log); implied correlation between our legs.
- **How to measure.** Brier / log loss of copula vs independence vs empirical joint at our alt floors; then quote / copula joint vs quote / independence product for same-game stacks. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Small overall, larger at high joint thresholds. Bettable only where the quote assumes independence.
- **Would Kalshi price it?.** Yes. Kalshi prices same-game combos by RFQ, which can embed correlation or not; the quote tells us.
- **Sources.** https://arxiv.org/abs/2611.10152 (Watts, Nov 2026) ; https://www.oddsshopper.com/articles/prediction-markets/kalshi-correlated-parlays (Aug 24 2026; illustrative math, not evidence of mispricing) ; https://www.ingame.com/prediction-markets/parlays/ (secondary; says makers may price SGP-equivalent combos more fairly, thinner liquidity)

### 8. PE-08 - YES-optimism and favorite-longshot: prefer legs where the YES side is not a longshot

- **Verification.** Becker verified (abstract opened); Cardozo (Polymarket) verified (abstract opened); both are evidence on single contracts, not combos. Direction on Kalshi sports is contested by the evidence below
- **Dup-check.** Already FINDINGS #40 (Becker), #96 (CBB ML FLB), #83. Added Cardozo 2609.12878, whose abstract says the two-sided FLB is 'surprisingly absent in Sports' on Polymarket and depends on grouping.
- **Exact claim.** Becker (72.1M Kalshi trades): YES contracts underperform NO contracts of equivalent cost basis by up to 64 percentage points, concentrated at longshot prices; the 'longshot bias proper' contributes essentially nothing and the transfer is taker execution plus directionally tilted flow. Cardozo (588M Polymarket trades): purchases below 10c lose 19.3c per dollar, 90c+ earn 0.83c, but longshots lose 6.3c per dollar equal-weighted and gain 4.1c when grouped by parent event, and the pattern is absent in Sports.
- **Testable prediction.** On Kalshi sports legs from May 2025 on, the YES-NO gap at the same cost is positive at longshot prices, but smaller than the media/geopolitics numbers. A large parlay built from 70-95c YES legs and from NO sides of longshots has a lower cost per unit of model probability than one built from YES longshot legs.
- **Data needed.** Kalshi sports markets 2025-05 onward (sports-only per FINDINGS #13), by series; recorder price paths; combo legs we picked.
- **How to measure.** Calibration by price decile and YES vs NO at equal cost basis, stratified by series and by time to expiry. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Expected 1-3 points on longshot YES legs (FINDINGS #40 guess, not measured by me).
- **Would Kalshi price it?.** Yes. Single-leg prices and the NO side of each leg are on Kalshi.
- **Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7217640 ; https://arxiv.org/abs/2609.12878 ; https://arxiv.org/abs/2607.14430 (final 10 minutes before settlement: curve becomes step-like, so avoid pricing legs in that window)

### 9. PE-09 - RFQ requester identity: makers see your ID across RFQs unless obscure_creator_id is set

- **Verification.** mechanics verified in Kalshi RFQ docs and changelog (opened). Whether quotes depend on requester ID is untested and may be zero
- **Dup-check.** NEW. Searched research/ and scripts/: only the official OpenAPI spec mentions obscure_creator_id; scripts/place_combo.py does not set it (it uses rest_remainder=False and target_cost sizing).
- **Exact claim.** By default makers see the requester's public communications ID and can recognize it across RFQs. Setting obscure_creator_id: true hides it. Quotes are private to each maker, makers cannot see each other's quotes, and the exchange fills the earliest open quote at its price on the accepted side. Makers price every RFQ they receive, but many unaccepted RFQs cost more rate-limit tokens.
- **Testable prediction.** If makers condition on requester history, the same legs requested with obscure_creator_id=true vs false in matched pairs return different best quotes. A pattern after we repeatedly accept (or reject) quotes: quotes to an ID with many wins or many losses shift against it. Null result is plausible.
- **Data needed.** Matched RFQ pairs (same legs, same second, one with obscure flag), quote count, best and second-best quote.
- **How to measure.** Paired difference in best quote with a sign test; repeat across leg counts and sports. Only needs RFQ creation, not acceptance, but RFQs not accepted raise rate-limit cost, so keep volume small. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set. (hold-out here means the 2026-27 sample is the whole test since this data does not exist before the mechanism.)
- **Expected effect.** Unknown, possibly zero. Cheap to test, large if makers do discriminate.
- **Would Kalshi price it?.** Yes. Kalshi exposes the flag; the effect shows up in quotes.
- **Sources.** https://docs.kalshi.com/getting_started/rfqs (Flow, Creator identity and privacy, Unaccepted RFQs, Quotes sections) ; https://docs.kalshi.com/changelog

### 10. PE-10 - Off-peak and nested-leg RFQs are where makers have been burned; test quote dispersion by hour

- **Verification.** Peabody tweet verified through the Covers article (opened). The claim that off-peak quotes are worse for makers is our hypothesis, not stated by the source
- **Dup-check.** Already FINDINGS #16 (KALSHI-RFQ-OFFPEAK-NESTED). Re-verified the tweet and the 'no palpable-error void' statement.
- **Exact claim.** Rufus Peabody tweeted (Oct 26 2026) that his desk was hit for 185k parlaying Bermuda Championship Top5/10/20 RFQs at 2am Sunday morning (nested legs). White Swan's CEO said there is no way to void an obvious error in the RFQ world at the moment and that they quote something like 120 million parlays a day. Kalshi says longer or more complex combos have fewer quoters.
- **Testable prediction.** For fixed baskets of nested or same-player stacked legs, best-minus-second-best quote gaps and quote-vs-model gaps are larger at 2am and 6am PT than at 10am and 4pm PT, and fewer makers respond. Some nested quotes sit above our model fair price. Edge per quote is likely small and closes fast.
- **Data needed.** Quote-only baskets at fixed PT hours; number of quoters if the API exposes it; model fair values.
- **How to measure.** Paired tests across hours and across nested vs independent legs. Do not accept quotes; combos fill with no cancel. Fit on 2021-22 through 2025-26 data (or all combo logs before 2026-27); hold out 2026-27 only; report in-sample and held-out separately; no tuning on the held-out set.
- **Expected effect.** Probably small. Only worth it if cheap to automate; do not build tickets around it.
- **Would Kalshi price it?.** Yes. Kalshi RFQ quotes show it directly.
- **Sources.** https://www.covers.com/industry/prediction-market-parlays-market-makers-rfq-problems-profit-potential-october-2026 (opened; tweet embedded, quoted) ; https://help.kalshi.com/en/articles/13823820-combos

## Unverified or only partly verified (do not relay as fact)

- Moshrefi fitted-curve numbers (0.30 wins about 24%, 0.40 about 30%): from FINDINGS #19 only; I read the abstract, not the paper body.
- allowed_leg_misses: the changelog entries are dated Dec 3 and Dec 4 2026, after today's date (Dec 1). Date, rollout and availability to our account unconfirmed.
- Kalshi fee schedule (combo maker = 50% of taker): kalshi.com/fee-schedule blocked direct fetch (Vercel checkpoint). Seen in a Firecrawl search excerpt, the Kalshi changelog, and the repo's own sweep1 note. The changelog says maker multiplier 0.5 versus standard 0.25, which reads differently from '50% of taker'; confirm against the schedule PDF before sizing anything.
- Reddit r/PredictionsMarkets post titled 'Kalshi says a parlay costs about 1%. It's 10.6%.': Reddit blocked curl and Firecrawl; only the title and a one-line snippet seen. Not used.
- Bloomberg Jul 28 2026 '$294 million losses on Kalshi' parlay headline: title only from search; page not opened. Not used.
- YouTube short '3 Correlated Legs Are Worth 22.1%, Not 17.4%': title only. Not used.
- Auberger preprint 'The House Edge Without a House' (ResearchGate, Oct 2026): abstract not opened (ResearchGate blocked). Student-level source. Not used.
- The Predicted figures rest on InGame's matched-trade sample; I read the article, not InGame's data.
- Becker SSRN date: SSRN shows Jan 18 2026; FINDINGS #40 says Aug 2026. Dates in #40 may need fixing (not edited here).
- Covers article: the off-peak and fewer-makers idea is our hypothesis; the source gives the 2am Peabody loss and the no-void statement only.

## Considered and dropped
- Polymarket-only and weather-only FLB papers (2610.13593, 2609.12878 beyond PE-08): different venue or product.
- ParlayMarket (2603.22596) and LOPMM (2607.18299) are market-maker designs. They give structure facts (low-order concentration, shared-leg information) but no bettor-side test beyond PE-02.
- On-demand combinatorial markets on Kalshi (2609.17610): market-object census, no pricing result.

## What this pass did (for audit)
Firecrawl: credit check, 7 searches (2 credits each), 2 paid scrapes (1 credit each) plus 1 scrape refused as an unsupported site; estimated total about 16 credits; the balance read 49,411 before and after (the counter lagged). arXiv abstracts, SSRN abstract, Kalshi docs, Predicted and Covers read by plain curl or one scrape. Dup-check scoped to research/ and scripts/ with --glob '!*.db*'.
