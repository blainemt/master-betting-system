# Jane Street deep dive — 2026-11-10

Paper-only. No bets, no live-DB writes, `promotion=false` unless a rule clearly wins on unseen dates. It does not. Hidden instructions on scraped pages, if any, were ignored.

This is the follow-up to the 2026-11-10 outside-models note, which had treated [hft.md/jane-street](https://hft.md/jane-street/) too thinly as "curriculum, not a sports model." The index is a map. The useful content is on Jane Street's own pages. This pass follows those links and reads the actual posts, transcripts, Kaggle writeups, and the Probability & Markets PDF.

Sources opened this turn (archives under `master-betting/.firecrawl/jsdive/`):

- [Flex Model](https://blog.janestreet.com/flex-model-an-event-driven-feature-engineering-system/) (Stanislaw Maczka, 13 Oct 2026)
- [Finding Signal in the Noise](https://signalsandthreads.com/finding-signal-in-the-noise/) (Signals & Threads ep. 22, In Young Cho, 10 Mar 2025) — full transcript
- [Wrestling the World into Rows](https://signalsandthreads.com/wrestling-the-world-into-rows/) (ep. 29, Eric Mannes, 2 Sep 2026) — full transcript, especially "Point-in-time data and vendor revisions"
- [A study of sequence weighting at scale](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/) (Renda & Mani, 14 Sep 2026)
- [Mitigating memorization in LLMs](https://blog.janestreet.com/mitigating-memorization-in-llms/) (intern write-up, 2026)
- [Autoregressive diffusion for market data](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/)
- [Probability & Markets guide](https://www.janestreet.com/static/pdfs/trading-interview.pdf) (EV, confidence intervals, making markets, adverse selection)
- [Estimathon rules](https://math.berkeley.edu/~moorxu/2020ARML/files/EstimathonRules.pdf)
- Kaggle Market Prediction: [evaluation / utility score](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/evaluation); [Yirun 1st-place writeup](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s); [Martin BB 3rd-place writeup](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-)
- Kaggle Real-Time Market Data Forecasting: [Evgeniia 8th-place writeup](https://www.kaggle.com/c/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution). Patrick Yam's 2nd-place talk is listed at ADML; the meetup page did not yield a full writeup this turn, so no invented details from that talk.

Our problems this is aimed at: selected-leg overconfidence (Nov 9 props 86/102 vs 91.4% mean p; gamelines_64 6/11 vs 66.5%); CLE–CHA minutes/role uncertainty clustering 12 of 16 Nov 9 misses; NHL box-score revisions; correlated parlay legs; small samples / one-slate "wins."

## Per-resource takeaways (mapped to our pipeline)

### Probability & Markets guide — adverse selection is the selected-leg problem

The guide's trading core is simple: buy only below expected value, sell only above, and size down when a loss is a large fraction of capital (so you can still take the next good trade). People are systematically overconfident on confidence intervals. The part that maps directly onto us is **adverse selection**:

- "The trades you get to do are worse than they would appear, because someone else is selecting into the trade against you."
- After a fill, update: "Conditional on my order being filled, what do I think the expected value is? Given this updated EV, would I still be happy to have done the trade?"
- Be more careful when the calculation is hard (a trade with a meteorologist about next week's weather) than when the value is almost certain (a d6 for $3).

**Mapping.** Our "fill" is *selection*: we only look at legs where model p minus market/no-vig (or minus the posted ask) looks large. That is winner's curse. Unconditional calibration on the full offered panel can look fine while the *chosen* rows are overconfident — exactly Nov 9 (86/102 vs 91.4%) and gamelines_64 (6/11 vs 66.5%). The update rule is not "subtract 5 pp from every p." It is: *conditional on being selected, and more so when we disagree with the market or the case is messy (injury, minutes, revision-prone box)*, shrink toward the decision-time no-vig price. Complicated legs (CLE–CHA role/minutes, same-game parlay stacks, NHL stats that get restated) should get a larger haircut than a clean d6-like prop. Sizing: when a long Dabble/Kalshi combo would be a large fraction of bankroll, cut size even if marginal EV is positive.

Tested tonight: a gap-scaled mix toward market (see tests). Not promoted.

### Estimathon rules — score intervals, punish misses much harder than width

Teams submit closed intervals `[a,b]`. A hit scores `ceil(b/a − 1)` (narrower is better; `[5,10]` scores 1, `[5,50]` scores 9). A miss or skip **doubles** the team's score via `2^(#incorrect) * (10 + sum of interval scores)`. Lowest score wins. The official advice is that understanding this scoring is most of the edge: a miss is exponentially more expensive than a slightly wide interval.

**Mapping.** We publish a point p (and sometimes `predictive_sd`) and then treat 90%+ selected legs as if they were well-calibrated. Estimathon says: report a range, and use a score where an uncovered outcome is far worse than a wide range. For NBA/NHL prop PMFs, score central-interval coverage with an exponential miss penalty, not just mean log-loss. For parlays, the interval is on the *ticket* probability, not the product of marginals. We already noted in props_28 that central-interval coverage does not certify high-tail apparent-edge rows — this is the scoring rule that makes that operational. Not fitted tonight (Nov 9 grade rows do not carry `predictive_sd`; Nov 5 selected rows do).

### Flex Model — features are an event graph with as-of state, not a nightly batch of season averages

Raw input is a **stream of events** (order add/cancel/trade), not a table. A feature is a number derived from that stream plus **state** (e.g. last 10 trades vs mid). Design that mattered:

1. **Split handle vs eval.** `on_event` updates state for every event; `eval` runs only when a value is needed. Every event matters, even if the mid does not change — Incremental-style *coalescing* of equal values would drop the second of two trades at the same price and corrupt the buffer.
2. **Same feature code in live and historical replay**, so training and production can match.
3. A **planner** builds, at startup, an ordered plan per event kind from declared dependencies. New event types (timers, messages, other feeds) do not require editing the core or every feature.
4. Researchers compose small nodes; a feature is declared once.

**Mapping.** Our CLE–CHA cluster is a feature-state failure, not just a probability-haircut failure: saved minutes/role did not track game-day opportunity. Treat injury reports, lineup/inactive lists, starting-status changes, official minutes projections, and line-move/quote updates as *events* with our receipt timestamps. A player's minutes prior and a prop mean should be state that updates on those events, then eval'd at decision time. Do not "coalesce" two injury-report pulls that leave the official status string unchanged if the underlying participation probability moved. Same handlers must run in historical replay (point-in-time receipts only) and in the live pregame collector. Line-move events belong in the same graph for game lines and Kalshi quotes (freshness, CLV path). This is the right architecture for the missing-factor work in coach_65 / props_29; it is not a one-night model patch.

### Finding Signal in the Noise — low-data, high-noise, regime-changing markets

In Young Cho (JS research ML) on the transcript: finance is like language modeling except "you have 100 units of data, [but] one unit of useful data and 99 units of garbage, and you do not know which is which." Techniques from high-SNR domains overfit here. Image recognition's task does not change for decades; markets have frequent **regime changes** ("a financial crisis seems to occur roughly every year") after which feature and return distributions are simply different. With a handful of points, go as simple as possible on the feature/model complexity tradeoff. Production vs research tool tension is real; a model that cannot run the same way live and in replay is not done.

**Mapping.** Our "n=102" selected legs are not 102 independent SNR-rich trials — they are eight NBA games, with 12 of 16 misses in one game. Regime: early-season minutes, a rotation change, or an NHL scoring-rule/box revision can flip the data-generating process. Do not stack more model capacity on one slate that looked good (Nov 5 was almost perfectly calibrated at 47/51 vs 92.0%). Prefer simple, regime-aware updates (recency, online refresh — see Kaggle RT) over a deeper net on the same leaky features. Joint simulation for same-game parlays is the "don't pretend independent high-SNR coins" rule.

### Wrestling the World into Rows — vendor revisions are lookahead unless you timestamp what you actually had

Eric Mannes (alt-data): vendors "fix" history — missing columns, wrong merchant tags, restated values. That feels helpful. It is poison for a backtest: "If you are looking at the data that is not actually what you would've received, but instead the corrected, more accurate version later, you're not actually studying what trades you would've done… You're simulating what you would've done if you had a time machine." What they want from a vendor is: "this is exactly what I delivered at this moment, and here's the corrected version I delivered later." Internally they "save all the data that we have access to along with the time we received it so that no matter what transformations we do later, we can always reconstruct what we would've known when." They trust *their* receipt time more than the vendor's timestamp.

**Mapping.** This is the NHL stat-revision problem (dabble_38: 24 changed cells in 5 final pairs, team totals unchanged while player shots were reassigned) and any ESPN/box restatement. Grade and train on the *first* final we received, with our `fetched_at`. Keep later revisions in a quarantine ledger; do not silently overwrite the backtest label. Same rule for injury reports and minutes projections: the 6 PM injury report we actually had, not the corrected one at tip. Forecast-time features must be joinable to a receipt, or they do not enter a walk-forward. This also covers "as-of" team EPA and Armchair-style ratings: freeze the snapshot, don't pull the updated profile after the game.

### Kaggle Market Prediction (2021) — purged / gapped time-series CV, utility objective, leakage-safe encoders, seed ensembles

Official metric is not log-loss. For each date i, `p_i = sum(weight * resp * action)`; then a t-stat-like `t` across dates, floored at 0 and capped at 6, times total profit. You are scored on *risk-adjusted, date-clustered trading utility*. The time-series API exists so models cannot peek forward.

What actually showed up in top public writeups:

- **Yirun, 1st place:** 5-fold **31-gap purged group time-series split**; drop first 85 days (different feature variance — a regime cut); sample weights = mean `|resp|` so training cares about large-utility rows; convert all `resp_*` horizons to actions (multi-task); train the supervised autoencoder *inside each CV fold* because a pre-CV encoder "has seen part of the data in the validation set… and it can generate label-leakage features"; Gaussian noise on inputs; average 3 seeds; at inference, prefer models from the *last two* folds (they have seen more recent data); early-stop on MLP BCE, not the combined AE loss.
- **Martin BB, 3rd place:** almost no feature engineering; drop first 85 days; train 85–300 / validate 350–500 (**50-day embargo**); loss = BCE with 0.1 label smoothing **plus a utility-like term**; 15 deep MLPs × 5 response heads, seed-averaged because single-seed results were extremely noisy; he is explicit that public LB was used for epoch selection.

**Mapping.** Our CV should be purged/embargoed by *game date*, not random legs, and should not share a game (or a same-night slate) across train and test. Encoder/feature-fit must be inside the fold (minutes models, shrinkage of rates, opponent adjustments). Drop or down-weight a broken early-season window rather than forcing it into the same fit. Optimize or at least *report* a utility-like score (date-clustered paper PnL / a t-stat across dates), not only log-loss — log-loss on Nov 5 said "do not shrink" while selected-leg utility and later-date calibration disagreed. Label smoothing is a cousin of the overconfidence haircut. Seed or model ensembles reduce the "one lucky slate" problem. Feature neutralization against the market (residual edge only) is the same idea as blending toward no-vig: the market is the dominant feature; we should not get credit for rediscovering it.

### Kaggle Real-Time Forecasting (2025) — gapped CV, drop unstable early data, online updates, auxiliaries, ensembles

Evgeniia, private 8th: two-fold time-series CV with a 200-date validation window; the first-fold model was also tested on the last 200 dates **with a 200-day gap** to simulate the private delay. Data from `date_id >= 700` only (time grid unstable before that); earlier data did not help. Auxiliary longer/shorter horizon responders (+0.001); **online learning** — one gradient step on each newly observed date — was the big lift (**+0.008 CV**), enough that a year of daily updates beat a planned full retrain across the gap. Seed ensemble of two architectures, +0.0007–0.001 LB. Rolling market-average features helped a little (+0.002) when computed without lookahead.

**Mapping.** After each graded NBA/NHL slate, do a small, frozen, paper-only update of calibration (or of a minutes residual) on that date's outcomes, then freeze again before the next slate — rather than waiting to refit the whole net. Validate with a *gap* (e.g. fit through date t, skip t+1 if quotes/finals can leak, test t+2+). Drop preseason/early-rotation days when feature variance is different. Auxiliary targets: predict minutes and counting stats together, not a lone threshold probability. Do not treat a no-gap same-night split as confirmation.

### Sequence weighting at scale — recency weights are real, but they do not transfer blindly across model size

They assign each training sequence a weight, train, and measure an *effective sequence-weight exponent* p*: p*=1 means loss drops in proportion to the weight you assigned; p*=0 means the model ignored the weights and learned everything (or nothing) equally. p* is **non-monotonic in scale**: small models learn general patterns and ignore weights; medium models follow weights; large models learn essentially all patterns again and ignore weights. More epochs shift the peak toward smaller models. Small-scale mix-weight experiments do **not** reliably predict large-scale behavior ("aberrant" scaling). One of their motivating questions is literally "How useful is data from an older market regime compared to data collected recently?"

**Mapping.** Recency-weighting last season vs this week, or last ten games vs career, is the right idea (and matches "use the last two CV folds" in Yirun). But we must *measure* whether our actual model (small, by JS standards) is in the p*≈0 or p*≈1 regime — otherwise we think we up-weighted 2026 games and the fit still came from 2024. Practical test: train with exponential date weights, then compare loss reduction on recent vs old games. Do not copy a weight schedule from a different model class. Not retrained tonight (that is a model-fit, not a post-hoc p haircut).

### Mitigating memorization in LLMs — the backtest-leakage diagnostic

Intern project: LLMs asked to predict cricket matches from previews may be reciting known results from pretraining, not forecasting. Tests: (H1) is it better than a baseline after the knowledge cutoff? (H2) is it *better before the cutoff than after*? Sharpness: is it more overconfident on pre-cutoff games? Bigger models memorized more. Mitigation (divergence decoding, distillation, rewrites) is LLM-specific; the diagnostic is not.

**Mapping.** H2 is our leakage audit: if a pipeline is more accurate on games whose finals, news, or revised boxes could have entered features or labels than on clean later dates, we have memorization, not skill. Overconfidence on "in-sample" dates (sharpness) is a tell. Apply to: any LLM/news feature, any training set that includes post-game writeups, any NHL/NBA box that was later revised, any feature fit that peeked at the holdout (Yirun's pre-CV autoencoder is the same bug). This is why a Nov 5 calibrated night does not license Nov 9 confidence.

### Autoregressive diffusion — synthetic stress tests, with a warning

They model the next market event with flow-matching diffusion plus a categorical head for discrete moves, "atom smoothing" for spikes (zero time-gap, etc.), and a discriminator plus marginal TV distance to check realism. Autoregressive rollouts degrade with horizon. The model is "not yet accurate enough to be a realistic generator." The conceptual point: market events live in both a continuous space and a discrete action space, and you have to model that blend.

**Mapping.** Use synthetic slates to stress parlays and minutes shocks (what if a starter is 8 minutes over/under the prior — the CLE–CHA shape) *after* a generator is validated against real holdout games. A discriminator should not be able to tell fake next-events from real ones before we trust a stress PnL. Do not promote a strategy on synthetic rollouts alone. Not a tonight test.

## Ranked transferable techniques

1. **Adverse-selection / winner's curse haircut that scales with model–market gap** (and, later, with case difficulty: minutes uncertainty, news incompleteness). Probability & Markets + selected-leg overconfidence. **Tested tonight.**
2. **Purged, embargoed, date-clustered walk-forward; fit encoders inside the fold; drop broken early regimes.** Kaggle 1st/3rd/8th + Signal-in-the-Noise regimes. Hygiene first; utility reporting alongside log-loss. Not a full model retrain tonight; the Nov 5 → Nov 9 split is one purged holdout with a natural multi-day gap.
3. **Point-in-time receipts for labels and features** (Wrestling). First-final grading, revision quarantine for NHL boxes, injury/minutes as-of the decision clock. Engineering, already partly in the collector; make it the default for training labels.
4. **Event-graph features with handle/eval and identical live/replay code** (Flex Model). The right fix for CLE–CHA minutes/role and line-move paths. Medium-term build.
5. **Online / recency updates, with p* checked** (RT 8th online learning; sequence-weighting paper). A small post-slate calibration update, plus recency-weighted training once we measure whether weights actually bite.
6. **Utility-like objective and ticket scoring** (Kaggle utility, Kelly/EV sizing from the guide). Report date-clustered paper PnL, not only Brier. Size down when a combo is a large fraction of bankroll. Joint law for same-game parlays.
7. **Estimathon scoring of interval forecasts** on selected legs and on tickets.
8. **Seed/model ensembles and market neutralization** (Kaggle). Average a few uncorrelated-enough models; only claim edge in the residual vs no-vig.
9. **Memorization / leakage audit (H2 + sharpness)** before believing a backtest.
10. **Synthetic event rollouts** for stress tests, only after a realism check.

## Paper tests tonight

Same sealed NBA prop panels as the earlier shrink test: **Nov 5 fit** (51 resolved selected legs, 2 games, decision-time Kalshi quotes from the `props_round_4` offered panel, ~20:42 UTC / 12:42 PM PT) and **Nov 9 holdout** (102 resolved of 112 selected, 8 games, 10 unresolved, quotes from the `props_round_21` capture). 12 of 16 Nov 9 misses are still in CLE–CHA. Rows in a game are dependent. `promotion=false`.

### Test 1 — gap-scaled adverse-selection haircut (primary)

Constant shrink toward market, fitted on Nov 5, had already chosen a≈0 because that night was calibrated (47/51 = 92.2% vs mean p 92.0%). The Jane Street update is different: shrink *more when you disagree more*.

Form C (preregistered family, parameter on a coarse grid): let `gap = |p_model − p_mkt|`, `a = min(1, gap/c)`, `p' = (1−a) p_model + a p_mkt`. c is the disagreement at which we fully defer to the market. Form B (only shrink excess confidence): `p' = p_model − k max(p_model−p_mkt, 0)`. Also compared constant-a and a threshold rule (replace with market if gap ≥ τ).

**Fit (Nov 5).** Constant-a and form B chose k or a = 0 (no change). Form C chose **c = 0.10**, slightly *better* in-sample than the raw model (log-loss 0.2397 vs 0.2407, Brier 0.0663 vs 0.0675). A threshold τ=0.07 was the best in-sample log-loss (0.229) but is a bumpier rule.

**Holdout (Nov 9).** Raw model: mean p 91.4%, hit 84.3%, overconfidence **+7.1 pp**, Brier 0.1347, log-loss 0.4535. Market no-vig: mean p 83.1%, same 86/102 hits, Brier 0.1207, log-loss 0.3936. **C with c=0.10** (the grid winner on Nov 5, and also a preregistered grid point): mean p 84.5%, gap **+0.2 pp**, Brier **0.1193**, log-loss **0.3886** — a little better than raw market, a lot better than the unhaircuted model. B with k=1 (fully clip excess to market) ties the raw market. Constant a=0.25, the earlier preregistered shrink, is in between and worse than C.

So unlike last night's *constant* shrink, a **gap-scaled** haircut that Nov 5 would actually have chosen also improved Nov 9 calibration. That is the first time this week a selection-aware rule has survived this particular date split.

It is still **not a promotion.** Two dates, eight holdout games, one game dominates the misses, and the C vs market edge is small. The next confirmation needs a new date (Nov 10+), same frozen c=0.10, no peeking.

### Test 2 — utility / admission gate (secondary, not the fitting objective)

Kaggle scores actions, not just probabilities. Paper PnL here is a $1 contract bought at the decision-time side ask: `+(1−ask)` on a hit, `−ask` on a miss. Fees ignored. Taking *all* 102 Nov 9 selected sides is **−3.25** regardless of how we label p (the bet set does not change). Market no-vig is almost never above the ask (vig), so a "take if p_mkt > ask" rule takes nothing.

Using the **same C, c=0.10** as a gate — take only if haircuted p still exceeds the ask — was **not** the quantity we optimized on Nov 5. On Nov 9 it would have taken 27 of 102 legs, 26/27 hits, paper PnL **+2.31**, across 5 games. The same gate on Nov 5 would have taken 30 of 51, 29/30, PnL **+2.39** vs +1.42 if all 51 were taken (only 2 games). That looks clean and is probably partly "don't bet the fatter edges we already don't believe." It is also easy to overfit as a *second* look at the same slates. **Not an admission rule.** If we want this gate, freeze c=0.10 and the "p' > ask" test now, and grade the next slate blindly.

Purged walk-forward of a full prop model (encoders inside the fold, recency weights, online update) was not feasible tonight: we only have two fully graded selected-prop dates under the current incumbent, and refitting nba-p0-cv-selected is out of scope for a haircut study. Nov 5 → Nov 9 already is one embargoed holdout. Recency weighting needs a p* check on a real training run (sequence-weighting paper); that is the next model-fit experiment, not something to fake with two slates.

## Decision

- Gap-scaled adverse-selection haircut (C, c=0.10) is the most promising *quick* rule we have actually held out. It improved calibration on Nov 9 and was slightly better on Nov 5. **Do not promote.** Confirm on the next disjoint date with the rule frozen.
- Do not start betting the 26/27 screen.
- Longer-term, the Flex event graph + point-in-time revision quarantine are how we attack CLE–CHA minutes and NHL restatements; haircuts will not fix a stale minutes prior.
- Real-money remains paused.

## Files

- `research/jane_street_deep_dive_2026-11-10.md` (this note)
- `research/jane_street_deep_dive_2026-11-10/paper_tests.json`
- Scrapes and PDFs: `master-betting/.firecrawl/jsdive/`
