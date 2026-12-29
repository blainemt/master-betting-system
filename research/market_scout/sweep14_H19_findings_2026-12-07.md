# Sweep 14 findings: H19, prop FLB out-of-sample (Dec 3–6) and spread width

**Written:** Monday, December 7, 2026, ~4:25 PM PT. Prereg: `prereg_2026-12-07_sweep14_H19_prop_oos_spread.md` (committed before any settlement was fetched). Script: `sweep14_H19_score.py`; output: `sweep14_H19_results.json`. Data: read-only backup of news_watch.db (Dec 7 ~4:05 PM PT) and public Kalshi GET /markets. No orders.

## Sample
6,548 prop markets with a [tip − 6 h, tip − 30 min] snapshot, 48 games (NBA 14, NHL 34), game dates Dec 3–6. Settled 1,956 yes / 4,475 no / 117 scalar (DNP, excluded). 12,042 scored sides. 0 unmatched games.

## H19a: replicates. High-probability NO prop legs still lose money at the ask.
- **Primary (NO side, ask ≥ 75¢, NBA + NHL pooled):** ROI after fee **−2.49%** (C=100: −1.91%), 95% game-clustered CI **−4.41% to −0.62%**, n = 2,926 sides / 48 games, halves −2.7% / −2.3%, hit − ask −1.0 pp. Sweep 8b in-sample was −1.4% to −2.8%. **No positive edge. Confidence that the true value is ≤ 0: high** (CI upper < 0, both halves negative, out of sample).
- Named secondary, NBA YES ≥ 95¢: −1.3% (n = 49, 14 games, hit − ask −0.2 pp). The sweep 8b "real overpricing" (hit − ask −6.6 pp) did **not** replicate at this size. Low confidence either way.
- No cell has a CI above 0. The best cell is NBA YES 75–90¢ at +3.4% (CI −0.6% to +7.4%, 14 games, halves −0.7% / +6.6%). It is one of 22 cells, not preregistered as primary, and low confidence: noise until shown otherwise.
- Longshots (< 25¢) lose 10–38% again, mostly because of the fee and spread (hit − ask is only about −0.3 to −1.5 pp, except NBA NO 10–25¢ at −5.5 pp).

## H19b: prediction not supported, and there is no edge either way
- Near tip, spreads are almost always tight. Of 8,208 sides at 25–99¢ with both asks, 7,555 have overround ≤ 2¢ and only 175 (2.1%) have ≥ 4¢.
- Wide ROI −1.8% (CI −5.7% to +0.7%) vs narrow −3.2% (CI −4.1% to −2.3%). Difference +1.4 pp, CI −2.4 to +4.0: not significant. The prediction that wide is worse is **not supported**. Wide is not an edge either, because its CI includes 0.
- **Confidence: low.** There are too few wide markets near tip for spread width to matter in practice.

## Practical read for ticket building
- At the ask near tip, each prop leg at 75¢+ costs about 2–2.5% of its price on its own. Across a 30-leg stack, that compounds to roughly a 0.975^30 ≈ 0.47 multiplier on fair value before any model edge. The model has to beat the market by more than that.
- Spread filtering is not a useful lever near tip, because nearly every prop is 1–2¢ wide.

## Data note (not fixed by me; read-only)
The latest quote row in news_watch.db is 2026-12-07T04:58Z (Dec 6, 8:58 PM PT). watch.log still ticks every 3 minutes, but every line shows `quote_changes=0` through Dec 7, 3:56 PM PT. The news/quote watcher appears to have stopped capturing Kalshi quotes. H10b forward scoring (due Dec 16) and any later prop sweep depend on it.
