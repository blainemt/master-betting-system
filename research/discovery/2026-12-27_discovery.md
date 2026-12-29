# Discovery scan 2026-12-27 (broad_discovery_research)

Scope: lightweight, 8-page webfetch budget. Reddit still blocked (placeholder HTML for old.reddit JSON on r/Kalshi and r/algotrading). arXiv search result pages returned no hits for the two queries tried, so no new papers are cited. Prefetch arXiv hits remain unrelated.

## Gaps considered (from MASTER_FINDINGS.md and queue.json)
- Executable (real-ask) edge is still absent; most studies are NO EDGE.
- Market-access risk is not modelled: sizing and parlay plans assume Kalshi sports contracts stay available.
- Parlay-level outcome data is scarce; calibration of multi-leg joint hits relies on our own tickets.

## Findings

1. **State court orders are restricting Kalshi sports contracts (regulatory availability risk).**
   - Source: https://hn.algolia.com/api/v1/search?query=kalshi%20sports&tags=story (HN index, links below)
   - Massachusetts court blocks Kalshi sports betting in state: https://abcnews.com/US/massachusetts-court-blocks-kalshi-offering-sports-betting-state/story?id=138913306 (2026-12-14)
   - High court upholds order barring Kalshi sports event contracts: https://www.wgbh.org/news/local/2026-12-14/high-court-upholds-order-barring-kalshi-sports-event-contracts (2026-12-14)
   - New York court bars Kalshi sports bets to users under 21: https://www.reuters.com/legal/government/new-york-ag-says-court-bars-kalshi-offering-sports-bets-user-under-21-2026-12-02/ (2026-12-02)
   - California sues Kalshi: https://oag.ca.gov/news/press-releases/attorney-general-bonta-files-lawsuit-against-kalshi-operating-illegal-sports (2026-12-03)
   - Michigan TRO (2026-06-29): https://www.michigan.gov/ag/-/media/Project/Websites/AG/releases/2026/June/KalshiEX-Order-Granting-Temporary-Restraining-Order-06-29-2026.pdf
   - Why it matters: a state halt or age restriction can remove our main execution venue mid-season. This is not a pricing edge, but it bounds position sizing and parlay concentration. Relevant gap: bankroll compounding and RFQ execution.

2. **Sports indexes are being built on Kalshi (new liquidity and pricing venue).**
   - Source: https://www.cnbc.com/2026/12/08/sports-indexes-kalshi-cme-nba.html (2026-12-08)
   - Why it matters: an index product may create a consolidated NBA price that could be a sharper benchmark than single-book closes. It is worth tracking as a benchmark source, not yet as edge evidence.

3. **Parlay loss data from Kalshi is being put behind a paywall.**
   - Source: https://www.sportico.com/business/sports-betting/2026/kalshi-parlay-data-research-dune-access-1234901298/ (2026-08-27)
   - Why it matters: public parlay settlement base rates are becoming scarce, so our own ticket settlements remain the main evidence for joint-hit calibration. No content was used beyond the headline.

4. **Naive last-N averages with a matchup delta (open-source NBA prop tool).**
   - Source: https://github.com/parlayparlor/nba-prop-prediction-model (MIT, 34 stars)
   - Method: last-N game averages for PTS/REB/AST and combos, adjusted by player-vs-opponent deltas. It has no calibration, no market comparison, and no out-of-sample test.
   - Why it matters: a useful naive floor. Any prop model in the queue should beat this baseline and the Kalshi ask, not only a base rate. Signal: low.

5. **Kaggle March Machine Learning Mania 2026 discussion page (title only, no solution text retrieved).**
   - Source: https://www.kaggle.com/competitions/march-machine-learning-mania-2026/discussion
   - Why it matters: nothing usable yet. Signal: low.

## Not used
- Reddit seed subs (all 10): blocked or placeholder HTML; no content.
- GitHub topic page for prediction-markets: 404.

## Verdict for today
No new executable edge. Two candidate experiments follow in 2026-12-27_experiments.json. Both test risk or benchmark questions on existing data and do not duplicate queue titles.
