# Strategy graph ideas

Generated 2026-12-30 12:22 AM PT by research/strategy_graph/suggest.py from graph.json built 2026-12-30 12:19 AM PT. Zero-token refresh.

## Bottom line

The graph did not find a new, well-supported edge. Its raw ranking is dominated by generic model families (neural net, GBDT, bandit/Kelly, calibration, conformal) paired with under-studied NCAAF and MLB cells. That is repackaging, and those left nodes have negative neighbourhood priors because failures dominate the record.
One comparison looks genuinely untried: NO-high vs YES-low on NCAAB full-game spreads (SG-01). It is a transfer of a known, not-yet-significant shape pattern, and a descriptive peek while checking sample size leaned against it at 0.85-0.95. Confidence: low.
Co-mention tagging links a signal to every sport and market named in the same document, so some 'tested' and 'helped' edges are noise. SG-01 is missing from candidates.json for that reason.

## Shared preregistration rules

- Split: Walk-forward on non-holdout data only: F1 train 2023-24 -> test 2024-25, F2 -> test 2025-26, F3 2026-27 YTD only if it has 15+ ET slate dates. Nov 28-29 2026 excluded. Dec 2026 real Kalshi asks (pre-Dec 28) are a zero-refit secondary check. Nothing on or after Dec 28 2026 is used.
- Success: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- CoS-064: no translated_main_fair synthetic rows, no maker-ROI claims (shadow_quotes.db is empty), no naive pA*pB or nth-root RFQ baselines.
- Score = graph candidate score (expected value x link-prediction blend / cost). 'not ranked' means the pair was excluded as tested, proposed, or keyword co-mentioned, or is not plausible under the filters.

## Top 10 preregistered tests

### SG-01: NO-high vs YES-low on NCAAB full-game spreads

- Pair: signal:leg_shape_yes_low_no_high -> cell:NCAAB:spread
- Graph score: not ranked (pair excluded from candidates.json)
- Direct graph edges: failed x1 (research/strategy_lab/EXPERIMENT_LOG.md:6570); helped_fix x1 (research/freebuff_runs/MASTER_FINDINGS.md:12490); proposed_together x10 (research/freebuff_runs/MASTER_FINDINGS.md:11236); tested_together x2 (research/freebuff_runs/MASTER_FINDINGS.md:12490)
- Hypothesis: On real Kalshi NCAAB spread ladders, NO contracts priced 0.85-0.95 (NO on a high margin) have a higher hit-minus-ask gap than YES contracts priced 0.85-0.95 (YES on a low margin), and a NO-high-only leg rule beats both baselines after fees.
- Graph evidence: Shape family has CI-positive but not BH-significant rows elsewhere: NBA points 85-95 +0.091 [+0.009,+0.173] q=0.429; NFL totals 85-95 +0.249 [+0.020,+0.477] q=0.429; NFL pass yards 80-85 +0.358 [+0.164,+0.552] q=0.089. NCAAB totals shape was null (+0.011 [-0.009,+0.032]). The ledger has no NCAAB spread shape comparison. NBA/NFL/NHL spread ladders barely list YES-low rungs (NBA 11, NFL 0, NHL 0 in rungs_graded_raw), which is why spreads were never compared; NCAAB spreads do list them.
- Data: research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet, series KXNCAAMBSPREAD, 2026-12-03 to 2026-12-23 (19 ET dates). One snapshot per ticker, the one nearest 30 minutes before tip inside 5-120 minutes. At that rule: NO 0.85-0.95 n=1329, YES 0.85-0.95 n=228, 17 ET dates.
- Split: Only 2026-27 real asks exist, so F1/F2 cannot be run. Primary = the 17 pre-holdout ET dates (meets the 15-date gate). No closing-line reconstruction is used as a price (CoS-064).
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Low: one local script, data already on disk.
- Risk: Counterargument first: a descriptive, unclustered look I ran while checking sample size went the other way at 0.85-0.95 (NO-high gap -0.0137, n=1329; YES-low gap +0.0154, n=228). At 0.80-0.85 it leaned the hypothesised way (NO -0.0098 vs YES -0.0246). Treat that peek as a warning, not a result; the preregistered test is the clustered one. Also YES-low n is small, and the graph's own 'tested' edges on this pair are co-mention noise (FBQ-946 Kelly staking, Exp 332 PROT).
- Novelty: Untried as a NO-high vs YES-low comparison. Placed-side NO vs YES on NCAAB spreads exists (I-85-95-cbb-spread -0.028 [-0.134,+0.079]) but that is side, not ladder shape.
- Confidence: low

### SG-02: Conformal abstention on NCAAF alt ladders

- Pair: signal:conformal_abstain -> cell:NCAAF:alt_ladder
- Graph score: 0.8032 (raw rank 2 of 782 evaluated candidates; link score 0.6294, aa3 94.6199, node2vec 0.418, spectral 0.1951, left prior -0.461, cell prior -0.25, cost 1.0)
- Direct graph edges: none
- Hypothesis: The FBQ-296 split-conformal abstain rule, applied to NCAAF spread/total alt ladders, selects legs whose fee-adjusted ROI beats B1_market_close and the Kalshi mid.
- Graph evidence: Raw graph rank 3. Transfer edges from NBA alt ladder (helped weight 4, failed 7) and NCAAB alt ladder (helped 2, failed 1). Left-node prior is negative (-0.46).
- Data: No historical NCAAF Kalshi alt ladder found. NCAAF closing_lines_espn covers main lines for 2023 (16125 rows) and 2024 (3140 rows) only. Forward shadow snapshots (research/creative/work/shadow_markets/KXNCAAFSPREAD.json, KXNCAAFTOTAL.json) exist from Dec 29 2026.
- Split: Cannot meet the walk-forward split now. Run only as a forward shadow once 15+ settled ET dates after listing exist; do not score it on closing-line reconstructions.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Medium-high: needs forward collection.
- Risk: FBQ-296 NFL <1h conformal abstain is a recorded EDGE (F1 n=811 ROI +10.79% CI [+2.25%,+19.39%]), but FBQ-312 ported it to NBA <45m and NHL <30m and got NO EDGE. Transfer has already failed once.
- Novelty: No prior NCAAF conformal test found by keyword search. It is a port of a known rule, not a new mechanism.
- Confidence: low

### SG-03: Early-listing mispricing on NCAAB spreads and totals

- Pair: signal:early_listing_timing -> cell:NCAAB:spread
- Graph score: not ranked (pair excluded from candidates.json)
- Direct graph edges: failed x25 (research/freebuff_runs/MASTER_FINDINGS.md:177); inconclusive x2 (research/strategy_lab/EXPERIMENT_LOG.md:5440); proposed_together x15 (research/freebuff_runs/queue/queue.json:14839); tested_together x27 (research/freebuff_runs/MASTER_FINDINGS.md:177)
- Hypothesis: NCAAB spread and total asks quoted 12+ hours before tip are less accurate than the same ticker near tip, and fading the early price (or waiting) beats both baselines after fees.
- Graph evidence: The graph shows failed x25 edges on this pair, but they come from co-mention inside unrelated NCAAB sections (e.g. FBQ-004 residual ensemble, MASTER_FINDINGS.md:177), not an early-listing test. gh029 NCAAB snapshots reach back well before tip (median minutes_to_tip about 860; 3875 tickers have a snapshot 24h+ before tip).
- Data: gh029 kalshi_settled_with_quotes.parquet, KXNCAAMBSPREAD and KXNCAAMBTOTAL, Dec 3-23 2026. Compare first snapshot >=12h before tip with the snapshot nearest 30 minutes before tip.
- Split: 2026-27 YTD only, 19 ET dates pre-holdout. F1/F2 not available.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Low.
- Risk: FBQ-902 tested first-snapshot vs close for NBA/NHL/NFL and returned NO EDGE. FBQ-563 is still only launched. Same mechanism, new sport.
- Novelty: Untried for NCAAB specifically; the mechanism failed in three other sports.
- Confidence: low

### SG-04: Alt-ladder distance on NCAAF team totals

- Pair: signal:alt_ladder_distance -> cell:NCAAF:team_total
- Graph score: 0.0621 (raw rank 57 of 782 evaluated candidates; link score 0.221, aa3 7.3025, node2vec 0.0992, spectral 0.0448, left prior 0.0245, cell prior -0.1429, cost 1.0)
- Direct graph edges: none
- Hypothesis: On NCAAF team-total ladders, the calibration gap depends on distance from the main line, and a distance-conditioned rule beats both baselines.
- Graph evidence: Raw rank 57, score 0.0643. alt_ladder_distance is one of the few left nodes with a non-negative prior (+0.025).
- Data: NCAAF closing lines are main lines only; no NCAAF team-total ladder history found. Needs forward Kalshi snapshots.
- Split: Forward only until 15+ settled ET dates exist.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Medium.
- Risk: Distance effects (ledger family 'distance') have not produced a BH-significant edge in NBA/NFL/NHL.
- Novelty: Untried cell, known signal.
- Confidence: low

### SG-05: Overtime fatigue on NCAAB rebound props

- Pair: signal:overtime_fatigue -> cell:NCAAB:prop_rebounds
- Graph score: 0.1188 (raw rank 38 of 782 evaluated candidates; link score 0.9328, aa3 119.9092, node2vec 0.7798, spectral 0.7213, left prior -0.6629, cell prior -0.4444, cost 2.5)
- Direct graph edges: none
- Hypothesis: After a previous game went to overtime, NCAAB rebound props are mispriced relative to the close, and a fatigue adjustment beats both baselines.
- Graph evidence: Raw rank 41, link score 0.92, but left prior -0.66. Its 'helped_fix' neighbours (FBQ-028 survival models, FBQ-399 structural leg filter) are not overtime tests; the positive evidence is co-mention noise.
- Data: NCAAB props exist only Dec 15-24 2026 (<15 dates). NCAAB schedule/box in the lake can flag overtime.
- Split: Fails the 15 ET date gate. Park until more prop dates are recorded.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: High (cost multiplier 2.5).
- Risk: No real positive evidence; small sample.
- Novelty: No keyword hits for overtime x NCAAB props.
- Confidence: very low

### SG-06: Shrinkage pooling on NCAAF moneylines

- Pair: signal:shrinkage_pooling -> cell:NCAAF:moneyline
- Graph score: 0.5044 (raw rank 9 of 782 evaluated candidates; link score 0.7216, aa3 76.1834, node2vec 0.6549, spectral 0.4046, left prior -0.6321, cell prior -0.1111, cost 1.0)
- Direct graph edges: none
- Hypothesis: Shrinking team ratings toward a pooled prior improves NCAAF moneyline probabilities over B1_market_close and the Kalshi mid.
- Graph evidence: Raw rank 9, score 0.4974. Transfer from NBA and NFL moneyline helped edges, left prior -0.63.
- Data: NCAAF schedule 2001-2026 and closing_lines_espn 2023-2024.
- Split: Closing lines exist for 2023-2024 only, so F2 (2025-26) has no closing price. Compare against closing line on 2024 only; cannot claim a Kalshi-mid win without Kalshi prices.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Low compute, weak price coverage.
- Risk: Generic modelling change; shrinkage has mostly failed elsewhere (prior negative).
- Novelty: Repackaged generic method.
- Confidence: very low

### SG-07: Pace on NCAAB PRA props

- Pair: signal:pace -> cell:NCAAB:prop_pra
- Graph score: 0.1434 (raw rank 36 of 782 evaluated candidates; link score 0.6749, aa3 46.0863, node2vec 0.7313, spectral 0.6106, left prior -0.6383, cell prior 0.0, cost 2.5)
- Direct graph edges: none
- Hypothesis: Expected pace shifts NCAAB points+rebounds+assists distributions enough to beat both baselines on alt rungs.
- Graph evidence: Raw rank 38, score 0.1424, left prior -0.64.
- Data: NCAAB props only Dec 15-24 2026.
- Split: Fails the 15-date gate.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: High (2.5).
- Risk: NCAAB totals tempo features were null (adj tempo/eff side accuracy 0.5012, n=23563).
- Novelty: Known feature family.
- Confidence: very low

### SG-08: Spread width / liquidity on MLB moneylines

- Pair: signal:spread_width_liquidity -> cell:MLB:moneyline
- Graph score: not ranked (pair excluded from candidates.json)
- Direct graph edges: none
- Hypothesis: Wide Kalshi bid-ask spreads on MLB moneylines mark mispriced quotes that a width filter can exploit.
- Graph evidence: Raw rank 36, score 0.1525, left prior -0.65.
- Data: MLB lacks historical prices (picklog cache has 5 MLB spread and 7 MLB total rows, 1 date).
- Split: Not runnable until 2027 MLB Kalshi ladders exist.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: High (3.0).
- Risk: No price history; liquidity filters have not produced edges elsewhere.
- Novelty: Untried because untestable now.
- Confidence: very low

### SG-09: Weather and wind on NCAAF totals

- Pair: signal:weather_wind -> cell:NCAAF:total
- Graph score: not ranked (pair excluded from candidates.json)
- Direct graph edges: proposed_together x4 (research/scout/hypotheses.jsonl:41)
- Hypothesis: High wind lowers NCAAF totals more than the closing total reflects.
- Graph evidence: Graph edge is proposed_together only (4). Weather helped edges elsewhere are co-mention noise.
- Data: No NCAAF weather table in the lake manifest. Closing lines 2023-2024.
- Split: Needs a weather source joined point-in-time; otherwise blocked.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Medium-high.
- Risk: Outdoor weather edges in NFL have not survived fees in prior tests.
- Novelty: Proposed before, not tested.
- Confidence: very low

### SG-10: Neural net on NCAAB moneylines

- Pair: model:neural_net -> cell:NCAAB:moneyline
- Graph score: 0.7664 (raw rank 3 of 782 evaluated candidates; link score 0.6946, aa3 87.9684, node2vec 0.4868, spectral 0.461, left prior -0.4968, cell prior -0.5471, cost 1.0)
- Direct graph edges: none
- Hypothesis: A neural net on NCAAB pregame features beats B1_market_close and the Kalshi mid.
- Graph evidence: Raw rank 1, score 0.8156, driven by link prediction and transfer edges from NBA/NFL/NHL moneyline; left prior -0.50.
- Data: NCAAB schedule, team box, closing_lines_espn.
- Split: Walk-forward on non-holdout data only: F1 train 2023-24 -> test 2024-25, F2 -> test 2025-26, F3 2026-27 YTD only if it has 15+ ET slate dates. Nov 28-29 2026 excluded. Dec 2026 real Kalshi asks (pre-Dec 28) are a zero-refit secondary check. Nothing on or after Dec 28 2026 is used.
- Success metric: Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests.
- Cost: Low.
- Risk: Included to show what the raw ranking prefers. Model-family swaps have not beaten the close in this repo's record.
- Novelty: Repackaged generic model family.
- Confidence: very low

## Raw automatic ranking (top 15, for audit)

1. 0.8249 model:neural_net -> cell:NCAAF:moneyline (link 0.6319, cost 1.0)
2. 0.8032 signal:conformal_abstain -> cell:NCAAF:alt_ladder (link 0.6294, cost 1.0)
3. 0.7664 model:neural_net -> cell:NCAAB:moneyline (link 0.6946, cost 1.0)
4. 0.7551 model:bandit_kelly -> cell:NCAAF:period_1h_1q (link 0.5832, cost 1.0)
5. 0.6234 model:gbdt -> cell:NCAAF:period_1h_1q (link 0.7428, cost 1.0)
6. 0.6155 model:gbdt -> cell:NCAAF:combo_parlay (link 0.7391, cost 1.3)
7. 0.5409 model:calibration_layer -> cell:NCAAF:alt_ladder (link 0.6809, cost 1.0)
8. 0.5259 model:neural_net -> cell:NCAAF:combo_parlay (link 0.5579, cost 1.3)
9. 0.5044 signal:shrinkage_pooling -> cell:NCAAF:moneyline (link 0.7216, cost 1.0)
10. 0.5008 model:conformal -> cell:NCAAF:alt_ladder (link 0.6265, cost 1.0)
11. 0.4621 model:calibration_layer -> cell:NCAAF:combo_parlay (link 0.7033, cost 1.3)
12. 0.4602 signal:shrinkage_pooling -> cell:NCAAF:alt_ladder (link 0.6613, cost 1.0)
13. 0.3077 model:conformal -> cell:NCAAF:period_1h_1q (link 0.688, cost 1.0)
14. 0.3065 model:copula -> cell:NCAAF:team_total (link 0.6248, cost 1.0)
15. 0.2950 signal:conformal_abstain -> cell:MLB:alt_ladder (link 0.852, cost 3.0)

## Novel but low-confidence ideas

- NCAAB 1H spread NO-high vs YES-low: lean_groups_ncaab has only 1 YES-low rung at 0.80-0.95 (50 NO-high), so it cannot be compared yet.
- Quote-age / stale-quote filter on NCAAB spreads: gh029 has quote_age_min and quote_unchanged_prev. Not checked for prior tests; treat as unchecked.
- NHL goals model-lean alignment: the positive NHL lean result is on points with lean_model (+0.136 [+0.053,+0.219], q=0.12, 5 clusters). Goals only has lean_base rows, which are null. Needs the model lean attached to goals.
- Side-first lean on NCAAF spreads/totals: graph shows proposed_together only. Closing lines exist for 2023-2024; no Kalshi history found.
- Entry timing inside the last hour for NCAAB totals, comparing 60-minute and 10-minute snapshots. Related early-listing tests failed elsewhere (FBQ-902).

## Limits

- Link prediction uses length-3 paths for Adamic-Adar / common neighbours, node2vec as PPMI-SVD (window 2, dim 32) and spectral embeddings (deterministic, CPU).
- Verdict labels were tightened so negated EDGE text and DEPLOYABLE_FIX=False are not counted as helped; helped edges from later-killed studies (FBQ-587, FBQ-625) are relabelled failed.
- No dedicated killed-list file exists; killed status comes from KILLED/RETRACTED verdict text and retired queue status.
