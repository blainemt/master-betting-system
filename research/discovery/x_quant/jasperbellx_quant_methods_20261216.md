# @jasperbellx — How to Use Quant Methods to Win on Prediction Markets (Dec 16, 2026)

Source: https://x.com/jasperbellx/status/2133183361438867923 (9 slides, 19 sections)

## Directly Relevant to Kalshi Sports-Prop Model
1. **01 Log-Odds Space & 03 Log-Odds Market Blend:** `L(final) = w * L(model) + (1 - w) * L(market)` refit per category; prevents over-trusting raw model disagreements against real asks (directly explains MU-001 real-ask reversal).
2. **02 Shin Margin Removal:** Overround concentrates in cheap longshots; Shin cuts longshot fair prob more than simple division (Strumbelj 2014).
3. **08 Breeden-Litzenberger Strike Ladders:** Kalshi player-prop alt lines form a strike ladder; differencing adjacent bid/ask strikes gives implied bin probabilities, revealing mispriced bins and negative-bin monotonicity breaks.
4. **11–13 Parabolic Fees, Longshot Bias & Maker vs Taker (Becker 2026, 72.1M Kalshi trades):** On Kalshi, contracts <20c all win less than priced; dollar-weighted YES -1.02% vs NO +0.83%; in Kalshi Sports, makers beat takers by +2.23 pp (already queued in FBQ-034).
5. **18 KL-Divergence Ranking (`G* = KL(p || c)`):** Rank legs by log-growth information gain rather than cents of edge (97c vs 95c needs 40% stake for 0.0049 nats vs 10c vs 5c giving 0.0207 nats).
6. **19 Gaussian Copula for Correlated Bets:** Model shared game/slate shocks (`sqrt(rho)*M + sqrt(1-rho)*eps`) for parlay joint win probability and 1-in-20 tail drawdown.

## Lower Priority / Out of Scope
- 05–06 Digital options / BTC 5m–15m gamma-theta.
- 07 Multi-month election uncertainty pull toward 50%.
- 09–10 Polymarket multi-outcome Dutch book / 15–16 two-sided market making / LMSR.
- 17 Multi-week Polymarket OU fade.

## Queued Experiments
- `XRES-006`: Shin devig + walk-forward log-odds market blend on real Kalshi asks.
- `XRES-007`: Breeden-Litzenberger prop-ladder bin distribution & monotonicity test on Kalshi alt ladders.
- `XRES-008`: KL-divergence leg ranking vs raw edge + Gaussian copula correlated parlay tail test.
