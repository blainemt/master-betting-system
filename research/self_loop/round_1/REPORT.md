# Round 1 — game lines have not earned admission

**Decision: no promotion.** The registered November 2 test had no quote meeting the fixed freshness requirement at its decision times. Its high-confidence edge selector therefore made no selections. A supplemental audit recovered more earlier prices, but the unchanged selector lost money and the disagreement veto selected nothing. Neither a profitable game-line segment nor a 90%+ large-parlay system is established. Task allocation: **$0**; existing models, builders and bankroll rules remain unchanged.

The experiment was executed, including the failed coverage test, outcome grading, source reconciliation, official settlement checks and promotion decision. A coverage failure is not a successful profitability test. True expected edge remains **unidentified**, rather than estimated as zero or positive.

**What I read and what remains weak.** I read [BLAINE.md](../BLAINE.md), the [NBA prior report](../../codex_fix_newplayers_2026-11-02/REPORT.md), the [Kalshi system report](../../codex_kalshi_system_2026-11-02/REPORT.md), and the all-sports report. The requested all-sports directory contains no `REPORT.md`: its generator writes the repository-root [REPORT.md](../../../REPORT.md), which is the November 2 NHL/NFL/CFB report. I also read its calibration material and the later [portfolio study](../../codex_portfolio_2026-11-02/REPORT.md). No previous `self_loop/round_*/REPORT.md` existed at registration.

- We are still confusing several different goals: leg hit rate, ticket hit rate, probability that any portfolio ticket cashes, and profitable bankroll growth. Forty independent 95% legs cash together only **12.85%** of the time. A 90% chance of cashing forty independent legs requires about **99.737% per leg**. Dependence changes that calculation; it does not validate a favorable answer. A genuine 90%-likely ticket bought at 250× would imply **22,400% expected ROI** before costs. That demands direct extraordinary pricing evidence, not extrapolation from easy individual legs.
- The NBA prior repair improved some broad scores but failed the more relevant Kalshi comparison. The new all-sports models lost their available comparisons against the stronger saved incumbents. Better shrinkage architecture and synthetic calibration are useful research, not permission to replace those incumbents. Rookie/transfer/college translation, DNP risk, confirmed goalies and changing roles remain insufficiently validated.
- Apparent edge is itself a selection mechanism. Cheap tails failed in the previous system study. Neither a 5pp haircut nor a high pooled hit rate repairs a badly selected region. The market is a useful alarm, but a veto needs evidence on both the legs it retains and the opportunities it rejects.
- Near misses are diagnostics, not profit. The portfolio audit corrected the anecdote: November 2 A/C shared Brandon Miller's failed rebound leg; their failures were not all different. Exposure to the same failure cause matters more than counting many appearances as separate successes. Wheels improved coverage without proving positive executable returns or meeting the requested payout floor.
- Game-state minutes, live blowout pace decay, early-clinch timing and negative/nonlinear dependence remain unresolved. Reusing the few known live losses to fit a fix and then scoring those losses would not supply OOS proof. Single-contract calibration also does not certify a multi-game joint tail.
- The operational evidence is still weak: exact original forecast issuance, entry-time depth, same-contract closes, historical fee evidence, actual maker fills/cancels/markouts and rejected RFQs. This round found that scheduled quote coverage is a practical bottleneck even before testing profitability. Another large model/portfolio search cannot repair missing contemporaneous observations.

**Unconventional hypotheses worth falsifying.** These are hypotheses, not promoted features; the full brainstorming and registration are in [PROMPT.md](PROMPT.md).

1. Treat extreme model/market disagreement as evidence of omitted information—injury, goalie, minutes restriction or stale role—rather than the best opportunity. Test retained and vetoed contracts prospectively with the original independent forecast preserved.
2. Build a portfolio around **failure causes**: late-game starter minutes, one team's offensive possessions, goalie uncertainty, shared news. A wheel diversified across player names can still concentrate on one latent shock.
3. Test whether an exact RFQ's markup, withdrawal or refusal predicts joint failure beyond constituent asks. Save rejected/unfilled quotes; accepted tickets alone select the evidence.
4. Test stopping-time opportunities: verified early-clinched legs and the remaining unsettled risk, with original timestamps and stale-quote controls. Postgame knowledge cannot establish such an opportunity.
5. Pair early-clinching low-rung props with game lines only after measuring conditional joint failures under blowouts. A single positive Gaussian correlation factor is unlikely to describe every relevant game-state tail.

I chose the **game-line admission experiment**, because the game-line priority had not established that it adds profitable high-confidence breadth. Another wheel cannot solve a shortage of trustworthy ingredients.

**Registration, model and OOS boundary.** [PROMPT.md](PROMPT.md) was committed as **399783e** before outcome extraction. Code, frozen inputs, forecasts and selections were then committed as **fe0185d**, before the target-final join. [forecast_lock.json](forecast_lock.json) hashes the exact code, model, extracts and selections.

The fixed G01 recipe uses six prior-only team-scoring features, StandardScaler and Ridge(alpha=100) for home/away scores. It fits through season 2023 and estimates margin/total residual scales on seasons 2024–2025. No 2026-season evaluation outcome or betting-price feature fits a parameter. These are season labels: the 2025-season residual sample includes games in early calendar 2026, all before evaluation. Whole target dates are excluded from forecast features. The Normal-tail model is under evaluation; calling its residual fitting “calibration” does not make its selected probabilities certified.

| Sport | Score-training games / last date | Residual games / last date |
|---|---:|---:|
| NBA | 1,231 / 2024-04-14 | 2,462 / 2026-04-12 |
| NHL | 1,312 / 2024-04-18 | 2,624 / 2026-04-16 |
| NFL | 1,123 / 2024-02-11 | 570 / 2026-02-08 |
| CFB | 976 / 2024-01-08 | 1,923 / 2026-01-19 |

All cutoffs precede evaluation. [model_artifacts.json](model_artifacts.json) preserves fitted coefficients and scales. The replay matches **186 earlier saved G01 receipts**, maximum probability difference **1.23e−15**. This is the same model recipe, not a challenger selected after inspecting game-line results.

The primary later date is **November 2 Pacific**, excluded from the earlier G01 game study. October 29–November 1 are diagnostics. This is **chronological retrospective OOS**, not a newly blind prospective trial: earlier reports already exposed aggregate November 2 outcomes and the archive has been researched extensively. Registration before this particular extraction does not undo that exposure.

Each fixture has one decision at **T−30 minutes**. Entry uses the latest exact-strike complementary pair captured together at/before that decision, age at most 15 minutes. The original control requires own p≥85%, ask 10–97¢, and `p−5pp−fee-inclusive-cost ≥3pp`. The candidate additionally requires absolute model/normalized-market disagreement ≤10pp. One leg per fixture is selected by risk-adjusted edge. A normal-rung diagnostic uses an exact earlier sportsbook main-line reference and its separately registered lower probability floor. No thresholds were relaxed after a sparse result.

Inputs include all eligible schedules before grading. Integer non-ML strikes without verified binary semantics are excluded; missing/conflicting outcomes remain explicit. No team totals or live contracts were synthesized. Frozen input/extract hashes are in [input_manifest.json](input_manifest.json).

**Registered result: insufficient contemporaneous coverage.** The schedule join retained **74 fixtures**: NBA 29, NHL 31, NFL 14; CFB zero. Five fixtures were excluded because the schedule receipt was not captured by the fixed decision. The November 2 retained cohort has **12 fixtures: nine NBA, two NHL, one NFL**. These counts describe the available captured cohort, not complete league-wide coverage.

The master-price replay contains **5,344 side rows / 2,672 paired constraints**, mostly stale. Only **186 side rows**, covering **four games on two earlier dates**, meet 15-minute freshness. The nearest November 2 entry quote was **23.00 minutes old at T−30**. Thus **zero November 2 contracts** meet the registered freshness limit. This is a capture failure at the fixed decision—not a claim that the exchange offered no prices.

| Registered arm | Nov 2 selected | Earlier selected | Result |
|---|---:|---:|---|
| ≥85% edge control, fresh | 0 | 0 | No tradable-edge sample |
| ≥85% edge plus disagreement veto, fresh | 0 | 0 | Veto not validated |
| Exact normal-rung diagnostic, fresh | 0 | 0 | No selected normal-line evidence |
| Control with ≤24h stale availability | 1 | 4 | Nov 2 loses; all five return **−19.57%** |
| Veto with ≤24h stale availability | 0 | 0 | Abstention, not demonstrated edge |

The one November 2 stale selection was **Boston @ Houston, Over 208.5**: own p **86.29%**, ask **67¢**, assumed all-in cost **69¢**. The final was Houston 109–Boston 93, so it lost. The later official market GET confirms `KXNBATOTAL-26NOV02BOSHOU-209` resolved No. The quote was **78.41 minutes old at decision** and was never treated as an executable entry. A one-observation loss estimates neither long-run ROI nor a useful confidence interval.

The earlier fresh diagnostic tail also warned against treating p as established: **17/24 wins (70.83%) versus mean p 90.20%**, across only four games/two dates. Model Brier **0.24752** versus normalized-market **0.23635**; log loss **0.78303** versus **0.71940**. These overlapping rung observations have very little independent information. They are not 24 separate games. Detailed metrics and bins are in [metrics.json](metrics.json) and [calibration.json](calibration.json).

**Supplemental source audit—explicitly exploratory.** After the registered failure, I audited the separately recorded `snapshots.db` ladders. This source expansion was **not in the original price-source registration** and occurred after primary results/finals were seen. Its [protocol](SOURCE_RECONCILIATION.md), [separate forecast lock](ladder_forecast_lock.json) and results remain separate; it cannot rescue the primary claim. The model, dates, decision, cutoffs, fees and selectors stayed unchanged.

The audit scanned **117,309 spread/total snapshots**, verifying dated fixture tokens, explicit team aliases, native IDs when present, half-point greater-than rules and raw/normalized prices. It retained **2,815 entry tickers / 5,630 sides**. Fresh coverage improves to **1,368 sides / 15 games / two earlier dates**. It still supplies **zero fresh November 2 entries**: the nearest snapshot was **19.79 minutes old at decision**. It supplies no fresh NFL/CFB evidence in this cohort, and no moneyline/team-total/live replay.

| Supplemental earlier fresh cohort | Rows / games / dates | Mean own p | Hit rate | Assumed fee-adjusted paper ROI |
|---|---:|---:|---:|---:|
| All sides | 1,368 / 15 / 2 | 50.00% | 50.00% | −4.36% |
| Own p≥85%, before edge selection | 244 / 15 / 2 | 91.91% | **90.57%** | **−3.16%** |
| Own p≥90%, before edge selection | 158 / 15 / 2 | 94.25% | 94.94% | −0.69% |
| Own p≥95%, before edge selection | 62 / 15 / 2 | 96.58% | 98.39% | +0.74% |
| Registered edge control | 3 / 3 / 1 | 86.30% | 66.67% | **−13.04%** |
| Edge plus 10pp veto | 0 / 0 / 0 | — | — | Undefined; no investment |

All-side means/hit rates of 50% follow from complementary sides; they are not calibration evidence. Nested rungs and same-game markets are correlated. The broad 95% bucket's nominal positive return is **not** the selected policy, does not pass the edge rule, and cannot justify changing the cutoff after seeing results. Its descriptive date-bootstrap ROI interval is **−10.01% to +2.59%**, based on only two dates. Such a bootstrap cannot generate unseen losing regimes.

The 244 high-confidence sides cost **$228.22** for **$221** of realized payoff. High hit rate did not cover price plus fees. Their model/market Brier scores are **0.08186 / 0.08243** and log losses **0.28815 / 0.29118**; neither paired gain has a positive date-cluster lower limit. Pooling also hides a meaningful market difference:

| Supplemental p≥85% region | Rows / games | Mean p | Wins | Paper ROI |
|---|---:|---:|---:|---:|
| NBA spread | 126 / 10 | 92.43% | 120/126 | +0.12% |
| NBA total | 95 / 10 | 91.08% | 78/95 | **−10.01%** |
| NHL puck line | 3 / 2 | 88.25% | 3/3 | +14.50% |
| NHL total | 20 / 5 | 93.16% | 20/20 | +4.93% |

Every row has only two dates; none establishes a calibrated profitable segment. The tiny positive NHL samples cannot subsidize NBA totals or certify another sport. [ladder_subgroups.json](ladder_subgroups.json) contains their observed ticker-close coverage. No game-line type is admitted as calibrated for betting by this round.

The three fresh edge-control legs were October 30 **DET@BKN Over 210.5**, **HOU@DAL Over 213.5**, and **IND@MIA Over 225.5**. They cost **$2.30**, paid **$2**, and lost **30¢**. All had exact ticker closes; average close fair minus entry cost was **−3.97pp**, and fair close movement was **−0.75pp**. Official market results independently confirm their loss/win/win grades. The official five-contract check also confirms the stale control's Minnesota +19.5 spread win and Boston/Houston total loss. [official_market_checks.json](official_market_checks.json) stores the GET responses.

The veto excluded all opportunities. This is not evidence that it learned an injury signal. There is also a useful constraint: the edge rule requires `p≥cost+.08`, while the veto requires `p≤market_fair+.10`, so an eligible quote necessarily has **cost−market_fair≤2pp**. All three selected fresh control prices fail that necessary headroom test. The rule rejected them partly through the economics of spread/fees alone. Some other quotes meet the headroom condition but lack model edge. Do not loosen the veto retrospectively to force a ticket. [constraint_diagnostics.json](constraint_diagnostics.json) preserves the counts.

**Fees, execution and combination limits.** Paper returns buy one $1-payoff contract per row, using actual recorded asks and the registered general fee coefficient with conservative cent-ceiled debit. The [official fee PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) currently specifies a 0.07 coefficient and centicent debit rounding; the original study includes registered centicent and +1¢/+2¢ sensitivities. The current NBA total series GET reports multiplier 1. That is not a historical fill or queue certificate. Volume is not depth, and displayed size is not a claimed fill. No hypothetical maker fills were credited.

The archived discovery already identifies these game-line series:

| Sport | Moneyline | Spread | Total | Team total |
|---|---|---|---|---|
| NBA | KXNBAGAME | KXNBASPREAD | KXNBATOTAL | KXNBATEAMTOTAL |
| NHL | KXNHLGAME | KXNHLSPREAD | KXNHLTOTAL | KXNHLTEAMTOTAL |
| NFL | KXNFLGAME | KXNFLSPREAD | KXNFLTOTAL | KXNFLTEAMTOTAL |
| CFB | KXNCAAFGAME | KXNCAAFSPREAD | KXNCAAFTOTAL | KXNCAAFTEAMTOTAL |

[game_series_review.json](game_series_review.json) preserves that **November 2 archived discovery**, including associated-event counts. NHL team totals had zero listed cross-category associations in that snapshot. Listing a series does not prove that an exact side/rung/live mixture is accepted or quoted. The [collection API schema](https://docs.kalshi.com/api-reference/multivariate/get-multivariate-event-collections) exposes event/side/size constraints; an exact combination still needs its own evidence. No RFQ or order was sent. There is no defensible 250–1000× joint-price/ROI result from this test, and no new game-line mix was enabled in any builder.

**Honest edge estimate and promotion decision.** The registered policy has **zero qualifying decisions**, so neither expected ROI nor the veto's incremental trading value can be estimated. Its realized task cashflow is zero because it abstained. The stale five-selection control returned −19.57%; the supplemental three fresh control selections returned −13.04%. Those are observed small-sample, quote-based research returns—not forecasts of future ROI. The larger supplemental ≥85% pool returned −3.16% despite a 90.57% hit rate. None supports positive income, increased stakes or a 90%+ large-parlay claim.

The preregistered gates required each unchanged sport/market/side/rung segment to have ≥500 settled selections, ≥200 events, ≥60 dates, ≥80% verified exact closes, positive ROI/CLV and proper-score lower limits, selected calibration within ±3pp, execution/issuance evidence and a fresh prospective confirmation. **No segment passes.** Sparse positive buckets and cash abstention are not promotions. [promotion.json](promotion.json) records no model, builder or allocation changes.

**Concrete next step.** Build and validate a research-only, fixture-based capture bridge **before another model/portfolio search**. Keep the recorder and serving system running. Write complete ticker/side/strike/rules/fee/depth and original own-model forecast/version at T−45 and T−30, plus exact same-contract paired closes between T−15 and start. Record every scheduled game, failed request, abstention and rejected quote; measure coverage against fixtures, not snapshot-row counts. First check entry/close completeness over ten consecutive slates, with ≥95% eligible-fixture entry coverage and ≥90% exact close coverage as engineering targets. These are data-quality gates, not edge certification.

Then run the unchanged admission rule prospectively at its registered checkpoints. If it continues selecting nothing, report infeasibility and diagnose price headroom; do not weaken gates until a separate new experiment is registered. NBA totals need particular attention to pace/blowout/rotation and tail calibration, using new dates. Maker-price improvements require observed executions/adverse-selection evidence; request/quote availability alone is insufficient. Only after a segment earns positive price-specific evidence should it enter a separately quoted joint portfolio test with the ≥250× floor intact.

**Reproduction and checks.** From the repository root, using the frozen extracts already committed:

```bash
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_1/experiment.py prepare
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_1/experiment.py grade
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_1/source_reconciliation.py prepare
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_1/source_reconciliation.py grade
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_1/verify.py
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_1/diagnostics.py
OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/self_loop/round_1 -p 'test_*.py' -v
```

Prepare verifies existing locks rather than rebuilding them. Grading reuses frozen finals. **14 tests passed** for date leakage, outcome-blind selection, exact quote pairing, handicap orientation, settlement conflicts, fees, fixture aliases and insufficient-sample rejection. Independent verification checks **2,815 native strikes**, complementary probabilities/outcomes, selection constraints, five official settlements and cross-source forecast parity. The original generic `independent_final_agreement` field means agreement between two local stores, not independence of their upstream provider; the later official market checks are separate settlement evidence.

All task writes are confined to this round's research directory. [protected_verification.json](protected_verification.json) compares 263 initial protected files: **no real-bet file changed and none disappeared**. Ten list files changed and 4 protected paths appeared concurrently; they were left untouched and excluded from task staging. No command placed a bet/RFQ, changed a frozen list, restarted :8787/recorder, deleted a file or pushed. Local commits preserve the registration, sealed pre-grade forecasts and final research artifacts.
