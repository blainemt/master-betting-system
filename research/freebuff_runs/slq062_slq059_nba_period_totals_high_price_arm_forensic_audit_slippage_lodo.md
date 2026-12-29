# SLQ-062 — SLQ-059 NBA period-total high-price arm forensic audit

> **Strongest counterargument tested head-on:** the 83-leg result has only 78 hits; 1.89 legs/game creates overlap, and the 85¢ mean ask conceals a mixed-price set. LODO/L2DO/LOGO, one-leg-per-game, spread caps, and exact-fee +1/+2/+3¢ slippage are reported below.

**Verdict: DIAGNOSTIC WATCH ONLY** — confidence: high that deployment is unjustified; moderate that sample ROI is selection/correlation fragile; low/unknown for the underlying true edge because historical and cross-league priced OOS cannot be estimated.

## Exact reproduction and composition
- Reproduced n=83, games=44, ET dates=15 (2026-12-03..2026-12-23), mean ask=0.8498, hit=93.976%, ROI=9.30%; game CI [0.07553438449909917, 0.12900264085740903], date CI [0.0739565535757871, 0.13796500751800914].
- Parent SLQ-059 reports BH q=0.0129, Holm q=0.1679.
- Ask counts: <75¢=6, 75–92¢=59, >92¢=18, >=90¢=61; exact rounded distribution `{'0.03': 1, '0.06': 4, '0.07': 1, '0.88': 6, '0.89': 10, '0.90': 13, '0.91': 15, '0.92': 15, '0.93': 9, '0.94': 6, '0.95': 3}`.
- Exact rounded spread distribution: `{'0.01': 22, '0.02': 35, '0.03': 19, '0.04': 5, '0.05': 2}`.
- Period/side composition: 1H UNDER/NO n=6 (games=6, dates=6, ROI=150.00%); 1H OVER/YES n=58 (games=35, dates=13, ROI=8.70%); 1Q OVER/YES n=19 (games=15, dates=8, ROI=7.95%).
- The source arm has 1.89 legs/game; hits above cash break-even are only about 6.64 contract-equivalents before clustering uncertainty.

## Stress results
| Slice | n | games | ET dates | ROI | status |
|---|---:|---:|---:|---:|---|
| All source-arm rows | 83 | 44 | 15 | 9.30% | ok |
| Exact ask 75–92¢ rule | 59 | 37 | 13 | 9.42% | TOO SHORT |
| One per game / highest edge | 44 | 44 | 15 | 11.65% | ok |
| Ask 70-80 | 0 | 0 | 0 | n/a | EMPTY |
| Ask 80-85 | 0 | 0 | 0 | n/a | EMPTY |
| Ask 85-90 | 16 | 16 | 9 | 11.58% | TOO SHORT |
| Ask 90-95 | 58 | 34 | 13 | 7.93% | TOO SHORT |
| Spread <= 1¢ | 22 | 20 | 10 | 7.86% | TOO SHORT |
| Spread <= 2¢ | 57 | 33 | 14 | 7.98% | ok |
| Spread <= 3¢ | 76 | 42 | 15 | 7.87% | ok |
| Spread <= 5¢ | 83 | 44 | 15 | 9.30% | ok |
| Ask +1¢, fee recalculated | 83 | 44 | 15 | 8.05% | ok |
| Ask +2¢, fee recalculated | 83 | 44 | 15 | 6.82% | ok |
| Ask +3¢, fee recalculated | 83 | 44 | 15 | 5.62% | ok |
- **LODO:** 15 exclusions; ROI range 7.95% to 10.38%, median 9.33%, nonpositive 0; worst {'excluded_date': '2026-12-06', 'n': 79, 'roi': 0.0795040116703136, 'net_profit': 5.4499999999999975}.
- **L2DO:** 105 exclusions; ROI range 7.73% to 10.77%, median 9.40%, nonpositive 0; worst {'excluded_dates': ['2026-12-06', '2026-12-18'], 'n': 68, 'roi': 0.0772913816689466, 'net_profit': 4.519999999999998}.
- **LOGO:** 44 exclusions; ROI range 8.01% to 9.45%, median 9.32%, nonpositive 0; worst {'excluded_gid': '401937102', 'n': 82, 'roi': 0.08009538504699111, 'net_profit': 5.709999999999996}.
- **Random 1/game:** 2000 repetitions; median ROI 10.51%, 95% resampling range [0.10076206604572392, 0.10953058321479371], nonpositive fraction 0.000.
- Fees use `ceil(0.07*p*(1-p)*100)/100`; the +1/+2/+3¢ tests reprice the taker fee at the penalized ask. Source has no orderbook size; slippage is stress, not measured depth.
- Bankroll uses one integer contract per signal and 2,000 empirical circular 5-ET-day block paths, retaining all same-day/game-clustered legs.
| B0 | E[log(W/B0)] | P(ruin) | max-DD p95 | terminal cash median |
|---:|---:|---:|---:|---:|
| $10 | 0.2549 | 0.721 | 0.800% | $13.20 |
| $50 | 0.1244 | 0.000 | 0.266% | $56.61 |
| $250 | 0.0262 | 0.000 | 0.055% | $256.61 |
- Ruin means cash cannot fund the next single contract; log wealth uses a one-cent floor for zero-cash paths.

## External validation and multiplicity
- **Historical F1/F2 real-vig:** not estimable. Read-only `odds_hist.db` has only player-prop lines; no 1Q/FG game-total pricing. Synthetic `translated_main_fair` rows used for ROI: 0.
- **Cross-league F3:** full Dec-2026 quote/results coverage passes (23 quote ET dates, 65022 quote legs), but settled NBA/NHL/NFL game-total tickers are zero and the cached cross-league series are main-line only; no alt-total ROI can be computed.
- **XRES-033 noise floor:** ROI lift over break-even control 9.30% vs 2× control drift 14.90%; pass=False (external 14-day NBA proxy; not same market).
- Joint family: 168 SLQ-059 parent tests + 25 SLQ-062 forensic tests = 193; BH significant=39, Holm significant=0. Parent-only grid had 14 BH hits and zero Holm hits.

## Data and guardrails
- Seasons: train ['2023-24', '2024-25']; test ['2024-25', '2025-26', 'F3_2026-12']. F3 date range 2026-12-03..2026-12-23, n_days=15, n=83, Nov 28–29 excluded n=0.
- ET slate dates are taken from the SLQ-059 derived panel; no UTC `[:10]` joins were used. All SQLite access used `file:...?...mode=ro` and `query_only=ON`.
- No maker ROI/EDGE claim is made. No bets, APIs, live processes, protected databases, or secrets were touched.
- **Final:** DIAGNOSTIC WATCH ONLY at most; no expansion based on the parent p-value. The independently priceable OOS evidence needed for an EDGE verdict is absent.
