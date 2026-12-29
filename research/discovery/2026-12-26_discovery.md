# Discovery scout, 2026-12-26

Scope: read-only research. No bets, no trading APIs, no queue edits. Tool budget used: about 14 calls.

## Gap context (from MASTER_FINDINGS.md and queue.json)
- Biggest open gaps: real-ask calibration of 90%+ legs (NCAAB overconfidence, FBQ-004/033), proxy-to-ask transfer (FBQ-031), RFQ haircut and leg-count markup (FBQ-005/016, GH-001, XRES-003), and calibrator drift across seasons (FBQ-043).
- Recent verdicts: every completed study is NO EDGE after fees on executable prices. The only DEPLOYABLE FIX items are the NCAAB ask-or-0.94-0.95 cap and the split-sport RFQ rule.

## Findings

1. **Base-rate prior shift beats Platt and isotonic on a decision model.** arXiv 2611.26716 (Zajac and Dyrek, Nov 2026). Raw decision-model probabilities overstated declines (mean 0.48 vs observed 0.38, ECE 0.10). A prior shift to the historical base rate, using no test-period outcomes, cut ECE to 0.015. Platt, isotonic and model combination all made forecasts worse.
   - Why it matters: matches our finding that isotonic degraded 2027 NCAAB 90%+ calibration (FBQ-004). A base-rate or league-prior shift toward the ask is a cheaper candidate than another calibrator sweep.
   - Source: https://arxiv.org/abs/2611.26716

2. **Polymarket calibration error sits in thin contracts; volume weighting reverses the favourite-longshot signal.** arXiv 2612.15568 (Kampakis et al., 766M on-chain trades). Count-weighted reverse FLB of -12.3 pp in 0.90-0.95 favourites turned into +6.3 pp under volume weighting. A GBDT on leakage-safe features failed to beat raw prices out of sample. Taker strategies lost 14% to 53% after fees and spreads; maker profit collapsed above a $15 capital cap.
   - Why it matters: our calibration tables weight by leg count. Volume weighting could flip the sign of thin-market price-bucket findings (XRES-001, FBQ-022). The maker-cap result is a direct warning for ESS-001.
   - Source: https://arxiv.org/abs/2612.15568

3. **Selecting specifications against experimental benchmarks beats fit-based selection.** arXiv 2611.06111 (Chen and Lim). The best-fitting model is often not the one that recovers the causal quantity. Calibration against estimand-aligned benchmarks is recommended.
   - Why it matters: supports choosing our calibrators and filters by realized ROI or ask-anchored Brier, not in-sample fit. Methodological, low direct edge.
   - Source: https://arxiv.org/abs/2611.06111

4. **Market beats LLMs on sorting, not calibration.** arXiv 2612.19068. The gap is in sorting, resolution explains 79 to 99 percent of the shortfall, and no monotone rescaling recovers more than about a fifth of it. Low relevance to our GBDT stack; included as a reminder that rescaling alone rarely closes gaps.
   - Source: https://arxiv.org/abs/2612.19068

5. **Conformal and risk-control tooling is mature.** MAPIE (about 1.7k stars, v1 released 2025, 2026 update adds risk control and adaptive conformal) implements conformalized quantile regression, Learn-Then-Test and conformal risk control. Relevant to queued FBQ-046 (CQR) and to a multiplicity-controlled leg selector. No edge claim.
   - Source: https://github.com/scikit-learn-contrib/MAPIE

6. **Sports-betting hobby repos are low signal.** The GitHub sports-betting topic page lists 887 repos, mostly scrapers or hobby models. georgedouzas/sports-betting (879 stars) has a backtest framework that could be a reference for walk-forward ROI code. Not validated; treat as a code pattern only.
   - Source: https://github.com/topics/sports-betting

7. **HN NBA Edge Index (Polymarket).** Teams priced 80%+ won 82% (n=119). Small sample and a Polymarket-only proxy. Low signal; reinforces that heavy favourites are roughly calibrated in aggregate.
   - Source: https://news.ycombinator.com/item?id=46617567

## Source status
- Reddit (old.reddit .rss for r/Kalshi and r/algotrading) returned HTML placeholders, not feeds. No content used. Prefetch 403/skip stands.
- websearch returned 429 this run.
- arXiv search page (`prediction market calibration`, 210 results) was reachable via webfetch and is usable as a discovery source.

## Not done
- Kaggle winners, r/sportsbook, r/nbaanalytics and other subreddits: not reachable within the budget.
