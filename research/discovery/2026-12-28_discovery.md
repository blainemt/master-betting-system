# Broad discovery research: 2026-12-28

Scheduled job `broad_discovery_research`. Research only: no bets, no live model or production changes, no git commits.

Gaps taken from `research/freebuff_runs/MASTER_FINDINGS.md`: every completed study is NO EDGE or DEPLOYABLE FIX. The recurring failures are (a) proxy prices that vanish on real Kalshi asks, (b) overconfident raw p on 90%+ legs, (c) RFQ haircut and same-game concentration tax, and (d) no verified OOS edge after fees.

Prefetch status (2026-12-28): all 10 seed Reddit subs returned 403 or were skipped after blocks. HN, arXiv and GitHub returned 200. Reddit was not usable from this box. Web fetches to Reddit `top.json` also returned 403.

## Findings

### 1. Prediction-market calibration depends on time-to-expiry (gap: real-ask calibration, FBQ-033)
- Source: https://arxiv.org/abs/2607.14430 (submitted 2026-07-15). Kalshi moneyline trades, 23M trades.
- Calibration parameters sit at perfect-calibration values mid-life but depart sharply near expiry. In the last 10 minutes the calibration curve turns step-like (Prelec curvature above 1). Cross-game parlays are overpriced relative to the product of leg prices, and the overpricing grows with leg count.
- Why it matters: our real-ask calibration map (FBQ-033) bins by sport, stat, side and price band but not by time-to-first-tip. Our RFQ fill/fair haircut also grows with legs. This paper gives a published, sign-consistent hypothesis for both. Caveat: moneyline only, not props.

### 2. Base-rate anchoring beats recalibration on a decision model (gap: 90%+ leg overconfidence)
- Source: https://arxiv.org/abs/2611.26716 (submitted 2026-11-19). Nasdaq-100 weekly "down in 4 weeks" model, 88 out-of-sample weeks.
- Raw model mean 0.48 vs observed 0.38, ECE 0.10. A prior shift to the historical base rate, using no test-period outcomes, cut ECE to 0.015. Platt and isotonic recalibration made the forecasts worse. Half-Kelly return rose from 3.1% to 14.5%/yr after the shift.
- Why it matters: our NCAAB 90%+ legs are overconfident (-2.35 pp per FBQ-004 and FBQ-ncaab study), and our isotonic/Platt attempts also failed OOS. A pre-registered base-rate prior shift is a cheap, untested variant. Caveat: financial domain; the transfer to sports is a hypothesis.

### 3. Polymarket favorite-longshot bias is absent in sports and depends on grouping (gap: metric weighting)
- Source: https://arxiv.org/abs/2609.12878 (submitted 2026-09-11). 588M Polymarket trades. Longshots lose 6.3 c/$ per contract but gain 4.1 c/$ when grouped by parent event. The two-sided pattern is "surprisingly absent in Sports."
- Why it matters: our ROI and Brier numbers are per leg with flat $1 weights, which is the same contract-vs-event issue. Our MASTER_FINDINGS show sign flips under weighting (FBQ-062, FBQ-098). The paper supports a game-clustered reporting rule. It also says no favorite-longshot edge in sports markets, consistent with our NO EDGE results on 80-98% legs.

### 4. Polymarket efficiency: calibration errors sit in thin markets; taker edges negative after fees (gap: thin-market / fee drag)
- Source: https://arxiv.org/abs/2612.15568 (submitted 2026-09-07). 766M on-chain trades, 491K markets.
- Calibration error is about 3x larger in the lowest-volume quartile. Leakage-safe GBDT fails to beat raw prices OOS. Taker strategies return -14% to -53% after fees and spreads. Passive maker profits collapse above a $15 capital cap.
- Why it matters: consistent with FBQ-022 (thin markets) and ESS-001 (maker edge). The $15 capacity cap is a useful prior for maker-side sizing. Not a sports paper.

### Lower-priority items (not used as findings)
- GitHub `parlayparlor/nba-prop-prediction-model` (35 stars): a small nba_api projection script with no calibration, no out-of-sample test and no market prices. Low value.
- Reddit: no content obtained (403). Not usable from this box.

## Maya (red-team audit)
- The Kalshi TTE result (finding 1) is an academic claim on moneylines. Our prior conclusions were on props. Treat it as a hypothesis, not evidence.
- The base-rate prior shift (finding 2) was tested on a single 88-week stock sample with a regime-stable base rate. Sports 90%+ base rates may be less stable. Require a multi-season test before any use.
- All four papers are very new (July to November 2026) and unreplicated. None comes with code linked in our fetch.

## Devon (builder) next step
- Build a TTE-bucketed real-ask calibration table on existing Dec 1-16 RFQ and ticket logs, read-only. See experiment slugs in `2026-12-28_experiments.json`.

## Sora (open exploration) log
- Sora's exploration log, `research/alpha_scanner/EXPLORATION_LOG.md`, was not updated in this scheduled run to keep the tool budget.
