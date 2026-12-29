# Head coach: the last round's sample gate was not an answer

Round 128 did the right thing by stopping when altitude and schedule compression scarcely overlapped, but it left no predictive or priced result. This round drilled a different NBA total feature with enough historical games and made the future quote admission requirements executable. The feature worsened both historical total-tail comparisons; the drill still does not establish whether any Kalshi price is beatable. Next, authenticate the native quote-to-settlement chain and run a preregistered search on genuinely eligible data, instead of presenting another synthetic target as a market result.

**Verdict: NOT_GO** for this feature's prespecified historical development gate; **NEEDS_FORWARD_DATA** for native-market economics and promotion. Confidence is high that the fixed gate failed in these files, and unknown about native-price profitability. The [preregistration](PREREG.md) was committed as `0e2f37f3a` before historical outcome rows were read for this round.

## Historical game-total drill

The challenger adds each team's prior-ten standard deviation of combined points to a baseline with prior scoring, points allowed, win fraction, prior margin and back-to-back status. Histories reset each season and update only after a whole game date. Discovery used 2,129 games in 2022–24; chronological validation used **1,064 games / 144 dates in 2024–25 and 1,065 / 144 in 2025–26**, pooled **2,129 games / 288 dates**. These seasons were previously explored and are not independent, untouched OOS evidence. The synthetic endpoints are full-game total >240.5 and <210.5, not mapped venue contracts. This feature is observed score variation, not verified pace or injury news.

Positive gain means baseline minus challenger log loss favors the feature. Intervals are unadjusted 95% bootstraps resampling physical games and dates separately, conditional on the fitted models. Two-sided BY corrects all six preregistered slots; the two unavailable economic slots receive p=1.

| Endpoint / fit | 2024–25 gain | 2025–26 gain | Pooled gain | Game 95% CI | Date 95% CI | BH / BY q |
|---|---:|---:|---:|---|---|---|
| >240.5 / ridge | −.001081 | −.001989 | −.001535 | [−.002893, −.000189] | [−.002886, −.000147] | .092 / .226 |
| >240.5 / unpenalized | −.001085 | −.001961 | −.001523 | [−.002916, −.000165] | [−.002889, −.000140] | .092 / .226 |
| <210.5 / ridge | −.001728 | −.001351 | −.001539 | [−.003170, +.000091] | [−.003210, +.000062] | .1005 / .246 |
| <210.5 / unpenalized | −.001725 | −.001358 | −.001541 | [−.003174, +.000058] | [−.003187, +.000086] | .1005 / .246 |

The two high-tail BH rejections favor the baseline, not the feature. No BY rejection or development lead occurred; repeated adaptive research and fixed-model intervals further limit inference. For high-tail ridge the observed / baseline / challenger frequencies were **27.34% / 27.47% / 27.58%**, log loss **.559911 / .561446**, and Brier **.188664 / .189419**. For low-tail ridge they were **17.24% / 16.60% / 16.40%**, **.433277 / .434816**, and **.133924 / .134339**. These are not market comparisons. [Results](results.json), [study](study.py) and saved forecasts contain all four comparisons.

Source hash and within-file gates passed; 10, 8, 4 and 8 source games were excluded across the four seasons. The 2024–25 file already lacked seven source games before those exclusions; missed games can distort history. Source publication vintage, revisions, and independence from the broader research archive are not established. Game or date clustering does not resolve repeated-team dependence or model-fitting uncertainty. [Verification](verification.json) recomputes targets, loss differences, bootstrap intervals, sign-flips and BH/BY from saved predictions; it does not independently reconstruct features, refit, or authenticate source data.

## Quote admission and market readiness

The round created a fail-closed [admission function](quote_admission.py) for *already authenticated* fields. Its [synthetic checks](admission_test.json) passed: one acceptable record, 20 independently corrupted records, and a price-only case without model custody. It requires a valid pregame timestamp, positive side-specific depth, contract and rule identities, verified final nonvoid settlement, and, for a model comparison, a prequote custodied forecast. Attestations are inputs, not authenticated by this function. It cannot establish rule/version correctness, actual fills, an edge or source provenance and has not been connected to a real cohort.

No native market rows were queried in this round. **Zero priced cells, economic tests, survivors, or promotions** means fee-adjusted ROI, +1¢ stress, model-versus-market log loss, and quote/settlement coverage are unknown—not zero or proof no cohort exists. Four actual predictive comparisons increase the inherited heterogeneous tally **11,378 → 11,382**; that tally is neither the count of unique priced cells nor a global FDR denominator. [Local test counts](TEST_COUNTS.csv) distinguish the six planned multiplicity slots from executed tests. The explicit round-only scope precludes changing the lane-root ledger or shared playbook; no survivor file is warranted.

[Scoreboard](SCOREBOARD.md): no new independent priced legs, ≥750x paper builds, maker prices, positive-EV proofs, settlements or hits. Gross payout break-even is **0.133333% at 750x** and **0.100000% at 1000x**; calibrated joint chance, actual fill price and gap are unknown. System-wide daily ticket counts are not established.

**Next drill:** preregister a concrete time-bounded, unsealed native cohort; independently authenticate ticker, event, line, side, rule version and final venue settlement, positive quoted depth and pregame capture. A price-only rule needs no model custody but still requires a precommitted rule and verified prices/outcomes. Freeze the 1–4-way cells, count the full family, test both directions, cluster by game, apply BH/BY, compute bootstrap CIs, fee `0.07*P*(1-P)` and recalculated +1¢ stress. A displayed ask is not an actual fill. Keep 2026–27 and named protected pools sealed until their registered authorization. A candidate must pass genuinely prospective OOS before promotion.

**[OURS, OPEN; novelty unverified]**: a rapid reduction in displayed ask size without an ask-price change may precede adverse movement in either direction; an authenticated, timestamped prospective quote chain with unchanged rules can falsify it. No result here tests that claim.

Paper only; no bets, orders, RFQs, venue tickets, model changes, protected services or sealed pools were touched. Commits are local.
