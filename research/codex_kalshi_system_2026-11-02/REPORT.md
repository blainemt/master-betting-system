# Kalshi system: prove an edge, preserve capital, then scale

Requested Nov 2, 2026, 8:22 PM PT; completed with a Nov 3 morning planner run. **No positive, executable Kalshi edge is established yet. Keep the approximately $10 bankroll in cash.** The useful deliverable is a measurable paper system with explicit entry prices, portfolio limits and promotion gates. It is not a claim that a profitable trading system has already been found.

The most encouraging observations are a few NBA normal-line singles and NBA game-line selections. Their samples are far too short to distinguish an edge from luck. The revised NBA model's very large apparent edges on cheap tail contracts failed badly. Maker orders may improve economics, but recorded quotes do not establish fills. High-payout combos have neither adequate joint-probability validation nor an executable-price backtest.

**Today's output:** [today_plan.json](today_plan.json), generated Nov 3 at 16:08:31 UTC / 08:08:31 AM PT, recommends **zero bets, $0 staked, $10 available**. The local Nov 3 quote inventory has NHL rows but no approved probability adapter for that sport. The requested Nov 2 8:22 PM PT archival run also returns no bets: [request_time_plan.json](request_time_plan.json). Started events and old quotes are not revived. These are local recorded-board plans, not assertions about current exchange-wide availability.

## Model and evidence boundaries

I first read [the new-player fix report](../codex_fix_newplayers_2026-11-02/REPORT.md). Its actual decision was **do not promote** `nba-hierarchical-attempts-2026-11-02-v2`. This study uses that revised model's calibrated probabilities and own-season/archetype/attempt priors for NBA research, without replacing the serving model. The active conservative policy stays unchanged. A structurally improved prior does not guarantee a better market probability.

The NBA artifact fits dispersion in Oct–Dec 2024 and calibration in Jan–Apr 2025, before the replay dates. Forecast features are prior-only. Its real-line calibration and Kalshi results failed the earlier promotion gates: normal-line log loss was 0.69092 versus 0.67856 for normalized paired Kalshi asks; the saved 544-contract Kalshi comparison also regressed after the prior change. Those findings remain relevant and were not overwritten.

This study is a **chronological retrospective forecast evaluation**. It is not a fresh blind policy trial: the short Oct–Nov archive has already been used for model research and many ideas. Thresholds and the 5pp risk haircut are research choices, not fitted confidence bounds. Development is Oct 21/22/28; the labelled later evaluation is Oct 29–Nov 1. Nov 2 and later outcomes do not enter the historical edge tests. All candidate selection precedes outcome lookup; missing outcomes remain missing, with bounds and portfolio stress rather than favorable deletion.

Read-only inventory at the audit snapshot:

| Source | Coverage | What it can establish |
|---|---:|---|
| `snapshots.db`, Kalshi ladders | NBA 282,646; NFL 126,708; NHL 144,275 snapshots | Recorded rungs, bid/ask, age, size where available, pre-start close and later quote touches |
| `master.db`, Kalshi quotes | NBA 580,682; NFL 249,498; NHL 300,457 rows, plus MLB inventoried separately | Same-line game and prop quote comparisons; repeated rows are not new trials |
| `game_lines.db` | 24,506 rows: NBA 1,608; NFL 21,080; NHL 1,818; **0 Kalshi rows** | Prior game models and sportsbook comparisons; alone it cannot prove Kalshi execution or ROI |
| Protected real-bet sources | All 77 files hashed; 24 receipt files extracted | Historical quoted combo prices, debits and fees; existing observational outcomes |
| `data/live_snipe` | All 13 files inventoried, including both shadow databases | One live night, RFQ/accept logs and replayed observations; no independent new edge trials |
| Prior research | Fix, all-sports, 100-ideas, review and postmortem artifacts hashed and consulted | Model provenance, captured grades, alternate-model failures and limitations |

Exact inventories and receipts: [inventory.json](inventory.json), [file_inventory.json](file_inventory.json), [research_sources.json](research_sources.json), [receipts_extract.json](receipts_extract.json). Source universes overlap; they are not pooled as independent observations. CFB has no matched Kalshi price/outcome evidence here. Synthetic thresholds and a well-calibrated box-score model do not fill that gap.

## Prices, fees and the entry rule

For a binary contract paying $1, let `q` be its entry price, `C` its contract quantity, and `F` total fees. The all-in debit is `D=C*q+F`. Expected profit is `C*p-D`, and expected ROI is `C*p/D-1`. A 90% hit rate loses money at an all-in price above 90¢.

The official [fee PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) gives a general taker coefficient of 0.07 in `C*q*(1-q)`, a special-market maker coefficient of 0.0175 times the relevant multiplier, and default maker multiplier zero. The [current fee schedule](https://kalshi.com/fee-schedule) lists combo maker fees at half the taker rate, excluding uncorrelated NFL combos. A resting limit does not guarantee a fill. [Official limit-order explanation](https://help.kalshi.com/en/articles/13823811-limit-orders).

The current PDF says total debit rounds up to a **centicent**, while its displayed one-contract table rounds to cents. I preserve those sources in [official_sources.json](official_sources.json). The primary small-bankroll replay conservatively ceilings debit to **1¢**, and [fee_slippage_sensitivity.json](fee_slippage_sensitivity.json) repeats fixed selections at **$0.0001** rounding and 1–2¢ extra slippage. Actual recorded receipt fees supersede assumed formulas. No incentives, rebates or cash interest are counted. Verify series multipliers and exact displayed debit before treating any candidate as executable.

Example: one 50¢ contract costs 52¢ under the conservative fee ceiling, or 51.75¢ under centicent rounding. At `p=.55`, predicted ROI is 5.77% under the conservative assumption. A 5pp probability error changes that into negative value.

The fixed research rule is:

1. Price 10–90¢; normal-line variant uses a verified sportsbook-main reference and a nearby Kalshi rung. A market-center proxy is labelled separately.
2. Define `p_risk=max(.001, calibrated_model_p-.05)`. This haircut is a stress assumption, **not** a validated lower confidence bound.
3. Require `p_risk - all_in_cost_per_contract >= .03`.
4. Rank by that margin divided by cost, take up to six singles, use each player once across all rungs/stats/sides, and at most two players per game. No quota is filled with weaker bets.
5. Separate 15-minute fresh quotes from 60-minute and 24-hour availability sensitivities. The actual daily planner is stricter: five-minute quotes, fifteen-minute projections, verified roles/availability/rules/fees and at least ten minutes before start.

An entry limit must satisfy this net rule; a model-minus-ask difference alone does not qualify. A maker alternative starts 2¢ below the ask, expires within five minutes and never chases the ask. Taker and maker plans are alternatives sharing the same risk budget.

## Which markets show an edge?

The coherent NBA replay has 17,388 side observations across **seven quoted nights**, drawn from 13 scheduled slates. Only 2,622 side observations are within 15 minutes of the common pre-slate decision. After excluding missing played-player outcomes, there are 16,842 graded sides, including 1,504 normal-line sides. Both sides of a contract are correlated complements; their pooled 50% hit rate is a mathematical identity.

The table below uses revised NBA probabilities, the fixed selector above and fees. Stakes for ROI are one contract per selected leg; these are quote-based paper results without a claim of fills or uniform available depth. ROI is profit divided by total debit, not an average of individual percentage returns. Intervals resample whole dates. With fewer than 60 dates, they are descriptive and cannot pass promotion.

| Strategy | Resolved / selected | Dates | Net paper ROI | Descriptive 95% date interval | Assessment |
|---|---:|---:|---:|---:|---|
| NBA normal rungs, quotes ≤15m | 6 / 6 | 1 | **+28.2%** | Not estimable across dates | 4 wins on Oct 31; encouraging, unproved |
| NBA normal rungs, quotes ≤60m | 12 / 12 | 2 | +1.9% | −27.8% to +28.2% | No demonstrated edge |
| NBA normal rungs, quotes ≤24h | 21 / 22 | 4 | **−4.9%** | −66.1% to +30.1% | Stale-price sensitivity, not an execution backtest |
| NBA all rungs, quotes ≤15m | 6 / 6 | 1 | **−100%** | Not estimable across dates | Cheap tails looked attractive and all lost |
| NBA all rungs, quotes ≤24h | 37 / 38 | 7 | **−14.2%** | −81.2% to +71.7% | Later evaluation alone: −66.3%, 23 resolved |
| Easy NBA Yes alts, ≤24h, 5pp haircut | 1 / 1 | 1 | +26.6% | Not estimable | One observation, no fresh qualifying selection |
| Easy NBA Yes alts, ≤24h, no haircut | 5 / 5 | 1 | −2.9% | Not estimable | High hit rate did not establish value |

The all-rung selector concentrated on 10–15¢ contracts whose revised model probabilities were about 38%. That is **failed tail extrapolation**, not a credible 200% expected ROI opportunity. The five-point haircut does not repair such large errors. Main-reference rungs are the better research priority, but are not validated either. The closest-to-market-center proxy won 4/6 for +66.0% on one date; it is not a verified sportsbook main-line test and does not justify a new strategy.

Normal-line all-side Brier was 0.24858, worse than the prior report's paired-price benchmark. Across 1,716 graded easy-Yes-alt observations, the hit rate was 84.15%, mean revised p 72.43%, and indiscriminately buying one of each lost 3.95% after fees. Those overlapping rungs are a diagnostic, not 1,716 independent trades. Market/side breakdowns are in [descriptive_cohorts.json](descriptive_cohorts.json); selected results, later-date splits and missing-outcome bounds are in [singles_metrics.json](singles_metrics.json). No individual NBA stat or side has enough independent selected evidence to be called a winner.

Switching to centicent fee rounding moves the 24-hour normal result from −4.86% to −4.15%; adding 2¢ slippage moves it to −8.91% under the conservative fee rule. Fee refinement does not rescue the conclusion.

### NFL, NHL, CFB and game contracts

For NFL/NHL props I join originally logged probabilities, with prior-grade-only calibration where available, to exact-event/player/stat/line ladder asks at issuance. I retain ungraded contracts before selection. Saved grades are checked against saved actuals; these are not promoted all-sports-model forecasts. Quote/outcome coverage remains too thin to establish a tradable edge. The broader [all-sports calibration study](../codex_allsports_2026-11-02/CALIBRATION.md) has useful count-model evidence, but that is a different estimand from profit at Kalshi asks.

| Cohort | Evidence after fees | Decision |
|---|---|---|
| NFL props, including pass/rush/receiving/reception rungs | 43 resolved across two nights, −15.7% indiscriminately; fixed fresh-edge selector 5 resolved / 6 selected, −14.8%, one date | No validated edge; one selected outcome remains unresolved |
| NHL props, mostly goals | 28 resolved on one night, +2.9% indiscriminately; **no** selections clear the fixed haircut/edge rule | No evidence for a model-selected strategy |
| NHL shots/saves/points/assists | Some model calibration and displayed picks exist, but insufficient matching execution-price evidence | Collect exact rungs/prices; no allocation |
| CFB props/game lines | No matched Kalshi evaluation set | Unsupported for capital allocation |

`game_lines.db` has no Kalshi rows, but `master.db` does. I joined the **fixed G01 research game model** from the prior 100-ideas study to same-line Kalshi asks before its recorded issuance, matching exact start and full team names or exact abbreviations. This yields 161 price matches; 22 lack a qualifying earlier quote, 27 fail exact fixture matching. G01 was not chosen by selecting the best G01–G06 result. It is still an unpromoted research model on a reused archive.

Fresh-price edge-selected game results:

| Game market | Selected resolved | Dates | Paper ROI | Practical limit |
|---|---:|---:|---:|---|
| NBA moneyline | 3 | 2 | +41.8% | No trustworthy CLV sample or ticker in this quote extract |
| NBA spread | 5 | 3 | +54.4% | Same games/side dependence and very few dates |
| NBA total | 3 | 2 | −35.9% | No positive evidence |
| NHL moneyline / puck line | 1 / 1 | 1 each | +138.1% / +53.8% | Single observations |
| NHL total | 0 | 0 | — | No qualifying selection |
| NFL moneyline / spread | 0 / 0 | 0 | — | No qualifying fresh selection |
| NFL total | 1 | 1 | −100% | Single observation |

Some tiny game-cohort bootstrap intervals are entirely positive because every observed date contributed positive profit. With only 2–3 dates and extensive earlier research, this is **not** statistically credible proof of a positive edge. It cannot represent unseen losing dates. We also lack contract tickers in these game-quote rows, independent close coverage and a frozen executable policy. Game-line forecast evidence therefore remains below the capital-allocation gate. See [game_metrics.json](game_metrics.json), [game_Kalshi_matches.jsonl.gz](game_Kalshi_matches.jsonl.gz), and the prior [model-versus-market audit](../MODEL_VS_MARKET.md).

## Maker orders: attractive prices are conditional on execution

For the same fixed selected candidates, I test limits 2¢ and 5¢ below the recorded ask, both zero maker fees and a 0.0175 maker coefficient. Every subsequent **pre-start** recorded ask is inspected. A touch means a later ask reached the limit; it is not evidence that a resting order had priority or executed. Conversely a resting bid could fill between snapshots without an ask touch. These are observation-based scenarios, not statistically identified bounds on fills.

For six fresh normal-line offers, only **one** 2¢-lower limit was later touched; it won. None of the six 5¢-lower limits were touched. For 38 all-rung offers in the 24-hour arm, four 2¢-lower limits were touched, and **all four lost**; none of the 5¢-lower limits were touched. The latter is an example of adverse selection: fills can concentrate on contracts whose fair probability is falling.

[maker_metrics.json](maker_metrics.json) reports offer/touch rates, conditional outcomes, hypothetical all-filled outcomes, special-maker-fee sensitivity and probability deterioration of 0/2/5/10pp. There is no observed order queue or cancel/fill ledger for these newly selected orders. **Do not multiply a full-fill ROI by an invented fill rate and call it expected profit.** Maker trading is a priority for prospective measurement, not a currently proved source of profit.

## Small parlays and 500–1000x normal-line combos

Small combinations are evaluated explicitly. Select two or three normal-line candidates from **different games**, each player once, before seeing any outcomes. Price the conjunction only as a labelled product-of-asks scenario, then apply RFQ markups of 1.0, 1.25 and 2.65 plus fees. Cross-game independence is an approximation; Frechet joint-probability bounds are retained in the replay extracts.

| Scenario | Resolved | Wins | Paper ROI at product price | At 1.25× product price | At 2.65× product price |
|---|---:|---:|---:|---:|---:|
| Two normal legs, quotes ≤15m | 1 | 1 | +284.6% | +212.5% | +53.8% |
| Three normal legs, quotes ≤15m | 1 | 0 | −100% | −100% | −100% |
| Two normal legs, quotes ≤24h | 4 | 1 | +37.0% | +9.9% | −46.5% |
| Three normal legs, quotes ≤24h | 3 | 0 | −100% | −100% | −100% |

These are **not executable combo ROIs**. The two-leg 24-hour product-price interval is −100% to +219%; the evidence is much too short. Three losses do not prove that a three-leg bet has negative expectation. See [small_combo_metrics.json](small_combo_metrics.json).

The exact normal-rung 500–1000x builder from the prior fix found only **two** feasible main-reference combos across 13 slates; both lost. It uses 8–15 normal legs rather than padding 40 easy alts. Product-of-ask payout is not an exchange RFQ. The recorded Oct 31 D800 receipt quoted 0.0011, about 909x before fees, against a leg-price product of 0.000414665, about 2412x. That is a roughly 2.65× price markup. Across 24 receipt files, available RFQ/product ratios have median 1.81 and range 0.95–4.24; these heterogeneous selected receipts are **not** a transferable pricing model.

Existing locally graded real combos show 33 binary settled entries, $109.55 total debit and $30.74 payout: **−$78.81 / −71.94%**, plus one unresolved void-leg check. This is an observational ledger with incomplete independent settlement reconciliation, not a test of this new policy. It is kept separate from 117 older official account settlements from Aug 15–Oct 21. The older payload has zero settlement revenue, about $2,765.71 in cost fields and $34.89 fees, but includes three netted YES/NO positions and sell records; cost-field arithmetic is not a reconciled lifetime account ROI. The 114 YES-only settlements all resolved No. Neither source validates a combo edge. [real_metrics.json](real_metrics.json).

The system therefore allows **zero mandatory parlays**. A future two- or three-leg sleeve needs exact time-stamped RFQ, constituent identity, fee and joint-probability validation. A 500–1000x sleeve needs the same and a defensible lower joint-probability estimate; broad Frechet bounds often have a zero lower bound. A per-leg win rate and two historical giant-combo losses cannot estimate that tail reliably.

## Portfolio and bankroll simulations

Primary simulation resamples **whole historical nights**, including no-quote/no-bet nights, to preserve observed within-night correlation. There are 13 nights, 20,000 paths, 100 future nights, seed 20261102, and $10 initial wealth. Missing/scalar outcomes count as losses in the stress simulation rather than deleting a night. Unit-normalized scenarios risk 1% of current bankroll on each available single, up to six, and optionally 0.1% on an available main-reference jackpot. Fractional unit stakes are illustrative and do not establish exchange minimum-size support.

| Historical-night scenario | Final bankroll, median [5th,95th] | Median / 95th max drawdown | Interpretation |
|---|---|---|---|
| Current validated policy: hold cash | **<redacted> [<redacted><redacted>]** | **0% / 0%** | The only presently enabled allocation |
| Fresh all-rung singles | $6.10 [$4.76,$7.81] | 39.0% / 52.4% | Replaying apparent cheap-tail edges loses capital |
| All-rung singles, 24h availability | $6.32 [$3.12,$13.45] | 50.3% / 72.1% | Wide uncertainty; 84.4% finish below $10 |
| Fresh normal singles | $11.11 [$10.54,$11.71] | 0% / 0% | **Not a trustworthy forecast:** the only selected observed night won |
| Fresh normal singles plus unpriced jackpot | $10.88 [$10.37,$11.52] | 0.30% / 0.60% | Same sample defect; product price only |

For fresh all-rung singles, observed mean daily return was −0.462% with 1.664% daily standard deviation, while the model claimed +0.918% daily expected return. That disagreement defeats using the model's EV as a capital-growth forecast. Whole-night resampling also assumes the tiny sample represents future regimes; it cannot manufacture unseen losses or rare jackpot wins.

To expose the optimistic fresh-normal bootstrap, a separate 5,000-path scenario samples Bernoulli outcomes using the same selections, either revised-model probabilities or paired-market probabilities, with within-game latent correlation 0 or .15. At market probabilities and .15 correlation, median ending wealth is **$9.71**, 5–95% range **$8.62–$10.84**, median/95th maximum drawdown **6.5%/15.3%**, and 66.8% finish below $10. These probabilities and correlations are assumptions, not estimates of true performance. The model-probability version looks better because it assumes the disputed model edge is true.

The actual integer-contract, quarter-Kelly sizing simulation is more relevant to $10. Fresh normal-line candidates produce **zero feasible bets** under a 2% position cap, so wealth stays $10. If unvalidated cheap-tail candidates are allowed, the same sizing replay ends around **$8.48 median**, with roughly 15.2% median drawdown; the halved caps then make further integer orders infeasible. Small unit prices do not make a weak probability estimate safe.

A separate 750x jackpot stress illustrates payout concentration. Even if true ROI were **+20% before fees**, the win probability would be only .0016. Over 100 daily tickets, roughly **85%** of paths get no win. Risking 1% per ticket leaves a typical bankroll at **<redacted>**; risking 0.1% leaves **$9.05** on the no-win path. Full Kelly at a genuinely known 20% ROI is only `.20/749 = .0267%` of bankroll; quarter Kelly is **.0067%**, about **$0.00067 on $10**. This does not support $1 daily lottery tickets. Analytic expected wealth is recorded separately because finite Monte Carlo means become unstable when rare multi-win paths dominate.

All assumptions, variance estimates, integer-size feasibility, dependence scenarios and quantiles are in [portfolio_simulation.json](portfolio_simulation.json). No simulation converts unvalidated model EV into a credible promise of returns.

## Operating policy and scaling

**Stage 0, now:** paper only, actual allocation zero, keep $10 cash. Do not add money to compensate for losses. Record unchanged-policy decisions before start, including abstentions and offered maker orders that never fill. Continue evaluating singles before any large-combo sleeve.

**Future portfolio design, conditional on independent validation:** zero to six singles daily; aim for 80–100% of allocated risk in the validated single-contract segments, with maker and taker as alternative entry methods. A two- or three-leg sleeve may receive at most 10% of the day's risk once separately validated. A 500–1000x sleeve may receive at most 1% of the day's risk, additionally capped by quarter Kelly; permit at most one or two **only when** qualified quotes and diversification exist. Those are ceilings, never daily quotas. At $10, both combo sleeves remain zero.

For binary all-in cost `c`, full Kelly's fraction of bankroll **at risk** is `(p-c)/(1-c)`, floored at zero. The implemented fraction is one quarter of this using the explicit `p_risk` haircut, then capped by:

- 2% of bankroll per player/idea, 3% per game, 10% total daily risk;
- available cash after open positions and all resting-order collateral;
- one player across all stats/rungs/sides; avoid overlapping combos with singles;
- integer contracts and visible taker depth; never round a tiny stake up to a minimum;
- the applicable series fee including order-size rounding.

For example, `.52` cost and `.55` risk p gives quarter Kelly of 1.5625%, only 15.6¢ on $10. One contract needs about $33.28 bankroll to fit that Kelly amount. Under the 2% cap alone, a 52¢ contract requires at least $26. Do **not** loosen the risk rule or use bad cheap tails to force a trade. Fractional combo receipts do not establish fractional single-contract minimums; use a one-contract minimum until supported by verified series rules.

Promotion is segment-specific: sport × market × normal/alt × side × maker/taker × policy version. Do not let a successful cohort subsidize an unvalidated one. Before even reviewing a larger paper allocation, require, for the unchanged segment:

1. **At least 500 settled binary decisions, 200 distinct events and 60 distinct dates.** Deduplicate repeated displays and nested versions. Count outcomes of all selected candidates, not only those conveniently graded.
2. At least **80% valid exact-contract close coverage**, captured before start and within 15 minutes of it. Both net ROI and net close value must have date-cluster 95% lower limits above zero. Net close value is closing no-vig side probability minus fee-inclusive entry cost per contract; also track close-minus-entry market movement separately.
3. Selected-region calibration error at most 3pp, reliable probability buckets, and no material deterioration for rookies, market, side or recent role changes. An overall 50% complementary-side score cannot pass this test.
4. Maker evidence needs actual timestamped fills, partial fills, cancellations, queue/depth observations, stale-order time and post-fill markouts. Ask touches are insufficient. Taker paper fills need recorded depth. No fee-incentive assumptions without receipts.
5. Repeat on a new prospective fixed-policy period, with checkpoints preregistered at 500 then 1,000, 2,000 and 5,000 settled decisions. These are review minimums, not evidence that 500 is adequately powered. A 2pp independent probability advantage near 50% needs roughly 2,400 observations just for a nominal 95% margin, and around 4,900 for 80% power, before clustering and multiple testing.

At a passed fresh checkpoint, move a **paper stake cap** by at most 25%; no doubling after a win, no leverage, no loss-chasing, and no extrapolation beyond observed depth. Use the smaller of estimated edge and a defensible calibration lower estimate; replace the arbitrary 5pp haircut only with separately validated uncertainty. A changed model, selector, fee regime or market mix starts a new validation period. Actual funding or orders remain outside this task's authorization.

Scale-down rules apply before the next slate, with cash/open-risk reconciled:

- At a 10% drawdown from the post-promotion bankroll high, halve caps. At 20%, stop new exposure and return to paper diagnostics; never increase stakes to recover.
- Suspend a segment if fee assumptions fail, price/line identity is ambiguous, timestamps are stale, availability/role is unverified, or the recorder/close coverage is unavailable.
- At each fixed 100-settlement monitoring batch, investigate negative mean net CLV or selected calibration error above 5pp; suspend if either persists for two nonoverlapping batches. A material model or grading defect stops immediately.
- At a scheduled checkpoint, if either positive-ROI or positive-CLV confidence gate fails, do not scale. If the interval's upper limit is below zero, retire that segment until a new prospective test.
- Giants need separate joint validation and real RFQ economics. A few hundred tickets with approximately one-in-750 win probabilities cannot estimate their realized ROI precisely; do not use a lucky jackpot to unlock scaling.

[assess_edge.py](assess_edge.py) computes the basic settled-count, event/date, net-ROI, exact-close, calibration, unchanged-policy and fill-evidence checks from a prospective ledger. It cannot auto-promote the policy. Its count/CI checks are necessary but not a substitute for bucket/subgroup review or the new prospective confirmation. [policy.json](policy.json) deliberately has no validated segments.

## Daily procedure and runnable planner

1. **Before the slate:** read latest recorded quotes, model artifact/version, scheduled starts, news/availability and account cash/open exposures. Freeze the day's policy hash. Do not use target-game minutes or final starter information.
2. **At T−60 to T−30:** compare verified normal-line rungs first; inspect alts and game markets only in their own paper cohorts. Recompute the revised NBA prior strictly before the target UTC date, also excluding the current as-of UTC date during archival replay. Other sports need their own approved adapter before the planner can recommend them.
3. **Immediately before a paper decision:** require five-minute quotes, fifteen-minute projections, at least ten minutes before start, a noncrossed spread ≤10¢, exact side/line, cleared injury/role/availability and verified settlement/fees. Recheck available depth and reserve all resting-order risk.
4. Run the planner. It prints `ticker`, Yes/No side, `price_limit`, `contracts`, fee-inclusive `stake`, `model_p`, `risk_p`, raw/net edge and expected ROI for qualified paper recommendations. It may return no bets. Small and normal 500–1000x combo watchlists have **zero stake** until exact RFQ and joint validation exist.
5. Save original decisions and abstentions in a new research ledger; do not edit frozen lists or real-bet files. Save maker offers even when unfilled. No order/RFQ/cancellation function is present in these scripts.
6. **Before start:** capture exact-contract paired closes, timestamps, sizes and any changed availability. Cancelled/expired paper offers remain in the denominator of fill-rate analysis. A stale paper limit does not become a hypothetical fill after the fact.
7. **After settlement:** obtain venue settlement/rule evidence; independently check final boxes where appropriate. Keep DNP, push, scalar, missing and void cases explicit. For actual historical fills, use actual fees and cashflows. Reconcile all decisions, then run segment diagnostics and the fixed-checkpoint evidence assessment.

From the repo root:

```bash
# Current PT date and actual current time; local data only, JSON to stdout.
python3 research/codex_kalshi_system_2026-11-02/daily_plan.py

# Exact archival request-time replay; never treated as today's price.
python3 research/codex_kalshi_system_2026-11-02/daily_plan.py \
  --date 2026-11-02 --as-of '2026-11-03T04:22:00+00:00'

# Evidence-complete supplied candidates, still paper only.
python3 research/codex_kalshi_system_2026-11-02/daily_plan.py \
  --input /path/to/reviewed_candidates.json --exposure /path/to/exposure.json \
  --bankroll 10 --research-only

# Evaluate an append-only prospective ledger, one segment/policy at a time.
python3 research/codex_kalshi_system_2026-11-02/assess_edge.py /path/to/paper_ledger.jsonl
```

Candidate input is an array or `{"candidates": [...]}`. Each row needs ticker, sport, event ID, player/key, market/line, Over/Under selection, bid, ask, ask size, captured/start timestamps, `state=pre`, revised `model_policy`, probability-as-of and projection-generation timestamps. Evidence-complete research rows also need `availability_confirmed`, `rules_verified`, `role_status=stable|confirmed_starter`, `injury_status=clear|available`, and `fee_schedule_verified`; fee rates are explicit where nonstandard. Normal-combo rows need `is_main=true` and a real `main_line_source`. Do not populate verification flags without evidence. Local raw quote input deliberately leaves those checks false instead of inventing them.

A future validated recommendation additionally requires a reviewed validated policy/segment, `calibration_status=validated`, and a verified exposure file captured within five minutes: `captured_at`, `verified`, `available_cash`, `total_at_risk`, `high_water_bankroll`, `event_at_risk` mapping, and `players` as `[sport, player_key]` pairs. The planner halves sizing at 10% drawdown and sets it to zero at 20%. The current policy cannot be overridden into validation by `--research-only`.

The prospective assessment ledger records `ticker`, `side=yes|no`, event ID, segment, policy hash, `entered_at`, `start_utc`, `quote_at`, `forecast_at`, `settled_at`, locked decision, contracts, **outlay including fees**, payout, original model p, win/loss result, order type and fill evidence. Close fields are `close_fair`, `close_at`, and exact `close_contract="TICKER:side"`. Qualifying fill evidence is `taker_paper_observed_depth` or `actual_timestamped_fill`; a maker touch is insufficient. Refunds/scalars and unresolved decisions must remain in the full operational ledger even though the binary assessment reports them separately as excluded; reconcile their rate before promotion. `assess_edge.py` does not write policy or any shared data.

## What would make the system better?

The highest-value next improvement is **fresh, complete prospective evidence**, not more parlay legs:

- Capture pregame normal rungs every few minutes with immutable event/player IDs, full bid/ask depth, exact rules, model issuance and original policy hash. The seven-night sample currently collapses to one selected fresh normal night.
- Calibrate the **selected** price/edge region separately. The revised main-line calibrator extrapolates poorly to cheap tails. Require market-relative proper-score improvement and profitable selection at actual prices, with uncertainty, on new dates.
- Log exact RFQs and fees for small and large combos, including rejected quotes. Compare RFQ cost with a validated joint distribution rather than a product of favorable leg asks.
- Measure maker fills/cancels and post-fill markouts. Test whether saved spread/fees exceed adverse selection, rather than assuming full fills.
- Add timestamped news and confirmed role/minutes evidence, then test whether Kalshi actually lags the information after fees. A plausible news-latency mechanism is not yet an observed edge here.
- For NHL/NFL/CFB, join the improved sport-specific priors to exact executable contracts and independent closes. Keep good synthetic calibration separate from a market-profit claim.

**Honest conclusion:** expected return from an enabled betting strategy is not currently identifiable as positive. Normal-line NBA singles and a few game-line results deserve continued paper collection; the broad apparent-edge/tail strategy failed, and maker/combination execution remains unproved. The enabled system holds cash, measures prices/outcomes consistently, and only earns the right to scale after a new, adequately sized fixed-policy record.

## Reproduction and preservation

```bash
OPENBLAS_NUM_THREADS=2 python3 research/codex_kalshi_system_2026-11-02/analyze.py
OPENBLAS_NUM_THREADS=2 python3 research/codex_kalshi_system_2026-11-02/supplement.py
python3 -m pytest -q research/codex_kalshi_system_2026-11-02/test_system.py tests/test_nba_hierarchical.py
```

The full audit reads local databases and the prior task's frozen research extracts. It can take time on the large quote table; it writes only this research directory. Reruns can see newly recorded data. Saved extracts/metrics are the receipts for the numbers above; `supplement.py` works from those extracts. Tests passed **50/50**, covering fee rounding, Kelly sizing, minimum-size abstention, player/game/daily/cash/existing-exposure caps, drawdown scaling/stops, maker limits, timestamp/start/version/availability/rule rejection, outcome-blind selection and failure to promote tiny samples or maker touches.

Protected hashes and process checks are in [protected_verification.json](protected_verification.json). No task code writes `data/real_bets`, `data/lists`, serving artifacts or account state. No real orders, RFQs or cancellations were made. No task command restarted :8787 or controlled the recorder. The same app PID was observed, but its printed start time shifted; the receipt documents that discrepancy rather than claiming independently proved continuous uptime. All real-bet hashes and primary frozen JSON hashes match. Nineteen rendered list artifacts changed concurrently, including one `.rerender.json`; they were not written, restored or staged by this task. The repository has substantial unrelated existing changes; this task's local commit includes only the new system research artifacts and code. Nothing was pushed.
