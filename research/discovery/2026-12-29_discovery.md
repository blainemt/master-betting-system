# Discovery scout, 2026-12-29 (Sora / Devon / Maya)

Scope: research only. No bets, no live model or production changes, no queue edits.

## Gap context (from MASTER_FINDINGS.md and queue.json)
- Every completed study is NO EDGE on executable prices. The one repeatable pattern is calibration (NCAAB 90%+ overconfidence, real-ask calibration maps), and the parlay-construction/RFQ tax.
- Open queue items near our gaps: FBQ-950 (thin vs liquid quote age and depth), FBQ-948 (NHL B2B SOG opening vs closing), FBQ-952 (Venn-Abers on parlay-level gaps), FBQ-944/945/946 (portfolio and bankroll construction).
- Prefetch: Reddit blocked again. All 8 seed subs returned 403 or skipped; old.reddit top.json for r/sportsbook returned HTML placeholder. No Reddit content was used. HN, arXiv and GitHub returned 200 but the keyword hits are mostly generic.

## Findings

1. **Select models by calibration, not accuracy (sports betting).**
   Walsh and Joshi (arXiv 2303.06021, v4 Feb 2024) train NBA models over several seasons and bet one held-out season at published odds. Calibration-based selection gave ROI +34.69% vs -35.17% for accuracy-based selection; best case +36.93% vs +5.56%.
   - Why it matters: gap = model selection rule. Our selection has been by Brier/accuracy on proxy prices; this paper argues for calibration-first selection.
   - Caveats: one test season, odds-based ROI with no fee model, and the ROI spread is large enough to suggest small-sample noise. Treat as a hypothesis for a frozen walk-forward test on real asks (see experiment 1).
   - URL: https://arxiv.org/abs/2303.06021 (signal: medium).

2. **Base-rate prior-shift recalibration.**
   arXiv 2611.26716 (already tracked) reports base-rate prior shift cutting decision-model ECE from 0.10 to 0.015 vs Platt/isotonic in a financial domain. Sports transfer is untested. Experiment 2 tests this on NBA/NHL/NFL legs with trailing base rates.
   - URL: https://arxiv.org/abs/2611.26716 (already in sources; signal kept medium).

3. **Open-source backtest harness for walk-forward sports models.**
   georgedouzas/sports-betting (MIT, about 886 stars, 2026 commits) is a scikit-learn-style toolbox with DataLoader, ClassifierBettor and `backtest` using TimeSeriesSplit, and it reports yield per bet and ROI by train/test window. Its design (train window, then bet on the next window) matches our walk-forward discipline. Its MCP server has a "place bet" path, which we do not use or copy.
   - Why it matters: a reference for the walk-forward reporting layout, not a source of edge.
   - URL: https://github.com/georgedouzas/sports-betting (signal: medium for method reference, low for edge).

4. **Public Polymarket NBA calibration (small sample).**
   HN item 46617567 ("NBA Edge Index"): Polymarket pregame teams priced 80%+ won 82% (n=119); 60-69% won 63%. Directionally consistent with our overconfidence finding in the NCAAB and NBA 90%+ buckets, but n is small and it is a different market.
   - URL: https://news.ycombinator.com/item?id=46617567 (signal: low).

5. **Reddit access.** Still blocked from this box (403 or HTML placeholder). No new subreddit was verified, so no new Reddit source is added as usable. The seed list stays low signal.

## Not used (checked, low relevance)
- arXiv prefetch hits (physics, video, robotics, copula-named math papers): unrelated to sports or market pricing.
- GitHub prefetch hits: generic calibration libraries and LLM "Jev" decision models with no sports data or OOS test.
- Sports hobby repos (kyleskom NBA ML, parlayparlor): no calibration or market-price test.

## Adversarial check (Maya)
- Walsh-Joshi's result is a single-season bet test with published odds and no vig/fee model, and the earlier FBQ-004/FBQ-033 results show calibration-only fixes did not survive real asks. Do not promote it on this evidence. It is a candidate, to be tested on real asks with frozen rules.
