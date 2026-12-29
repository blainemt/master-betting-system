# Exp 12: IDEA-2026-11-29-33, maker bids on 70–80% favourite props (PAPER ONLY, no orders of any kind)

Files:
- Data pull: `exp12_collect.py`. It uses public, unauthenticated GETs only: `/milestones` start_date and `/markets/trades` from the build snapshot to game start.
- Cache: `exp12_cache/`. Neither http_cache.json (31 MB) nor exp12_legs.json (8.7 MB) is committed.
- Analysis: `exp12_idea33_maker.py`, which writes `exp12_idea33_results.json`.

## Verdict: NOT SUPPORTED as an edge (moderate confidence). Resting bids roughly break even; they are not profitable.

**Strongest counterargument first.**
- IDEA-33 was never really "makers win". It was "makers stop paying the spread".
- On that narrower claim the data agrees. On the same legs, a resting bid at mid loses about **0.5 pts** per contract, while taking the ask loses about **3.3 pts**.
- So for any bet we would place anyway, resting saves about 2.5–3 pts per contract.
- Because of that, the test cannot rule out that maker execution is worth using if we ever have a positive-edge model.
- But Exp 13 shows the current model adds nothing over the market. On its own, maker-at-mid is a zero-edge strategy with real adverse selection.

Also note what the backtest cannot see:
- Queue position.
- Our own effect on the book.
- Whether a print at our price would actually have come to us. The `through_seller` definition deals with this most cleanly.

## Universe and data
- Exp 10/11 favourite side with de-vig p in [.70, .80): **6,861 legs**, 18 days (Nov 6–27).
- 0 legs had no start time and 0 trade fetches failed.
- 65,763 public trades between the ~11 AM PT snapshot and game start. 5,268 legs had at least one trade.
- 0% of trades were at sub-cent prices.
- Snapshot spread on the favourite side: median 3¢, mean 3.25¢.

Definitions:
- bid_F = 1 − ask_other. Bid variants: mid, mid floored to the cent, and the de-vig price.
- `touch_any`: any print with F price ≤ bid.
- `touch_seller`: a print where the taker bought the other side, i.e. sold F, at a price ≤ bid.
- `through_seller`: a seller print strictly below our bid.

Fees, from the Kalshi fee schedule PDF effective Jul 7 2026:
- Maker fee = roundup(M·0.0175·C·P(1−P)), with M = 0 unless the series is listed.
- Today's `/series` reports every prop series as `fee_type=quadratic`, which means no maker fee.
- The Nov 6–27 historical setting cannot be verified, so I also report results with M = 1.

## Results (P&L per $1 contract; game-clustered 95% CI)
| variant | fill rate | n filled | filled hit − bid, maker fee 0 [CI] | with 0.0175 fee | taker P&L on the same legs [CI] | hit gap filled − unfilled [CI] | (hit − devig) gap [CI] |
|---|---|---|---|---|---|---|---|
| mid, touch_any | 56.0% | 3,840 | −0.55 [−1.74, +0.68] | −0.87 | −3.29 [−4.52, −2.02] | **−2.46 [−4.53, −0.34]** | −2.11 [−4.19, −0.02] |
| mid, touch_seller | 43.9% | 3,011 | −0.38 [−1.88, +1.19] | −0.71 | −3.10 [−4.63, −1.56] | −1.83 [−3.93, +0.26] | −1.39 [−3.51, +0.72] |
| mid, through_seller | 40.6% | 2,784 | −0.71 [−2.33, +0.90] | −1.04 | −3.43 | −2.27 [−4.38, −0.17] | −1.88 [−4.02, +0.20] |
| mid floor¢, touch_seller | 43.9% | 3,011 | −0.11 [−1.61, +1.46] | −0.44 | −3.10 | −1.83 [−3.93, +0.26] | −1.39 |
| mid floor¢, through_seller | 33.0% | 2,266 | −0.21 [−1.98, +1.57] | −0.54 | −3.29 | −1.54 [−3.85, +0.58] | −1.20 |
| de-vig, touch_any | 44.6% | 3,057 | +0.07 [−1.43, +1.50] | −0.27 | −3.30 | −2.36 [−4.35, −0.35] | −1.94 |
| de-vig, through_seller | 36.4% | 2,498 | +0.04 [−1.71, +1.67] | −0.29 | −3.31 | −2.23 [−4.41, −0.13] | −1.73 |

- Mid (exact) and mid floored to the cent give the same `touch_any` fills, because every print is on a whole cent.
- Taker baseline on all 6,861 legs: hit .7632 vs mean ask .7761, so P&L after the 0.07·P(1−P) taker fee is **−2.51 [−3.50, −1.55]**.

Pre-registered bar:
| test | result |
|---|---|
| fill rate ≥ 20% | **pass** (33–56%) |
| ≥ 500 fills | **pass** |
| filled hit ≥ bid + 1 pt after fees | **FAIL in every cell**. The best is +0.07 pts with CI [−1.43, +1.50]. |
| adverse selection < 2 pts | **fail or borderline**. Filled legs hit 1.5–2.5 pts less often than unfilled legs, and the CI excludes zero for 6 of the 9 variants. |

The legs you get filled on are the ones that lose more often (classic adverse selection), and that eats the half-spread you saved.

Chronological split (mid, touch_seller, maker fee 0):
- Early: −0.35 [−2.18, +1.39], n = 1,884.
- Late: −0.44 [−3.29, +2.38], n = 1,127.

By sport (mid, touch_seller, maker fee 0):
| sport | n filled | P&L | fill rate |
|---|---|---|---|
| NBA | 2,401 | −0.77 | — |
| NFL | 327 | −0.20 | 66% |
| NHL | 283 | +2.65 | — |

The NHL figure is small-sample, and its CI is not computed separately.

## Bankroll illustration (~$12, no invented numbers)
- With mid, touch_seller there were about 167 fills per day across the universe. Capacity is not the constraint for a $12 bankroll.
- The expected edge per filled contract is about 0 (−0.38 pts, CI ±1.5), so the expected compounding is about zero growth.
- Maker execution only matters if it sits on top of a real edge.

## Ideas Bot claims
- Fill-rate and fee facts: recomputed from scratch, not copied. Maker fee 0 on props is confirmed from the fee PDF plus `/series`, as of today.
- I found no Ideas Bot P&L number to replicate for this idea.

## Effect on real bet construction
**None.** No resting orders, no live changes.
- Worth noting for later, as research only: if a positive-edge leg source ever exists, resting at mid instead of lifting the ask saves about 2.5–3 pts per contract on 70–80% favourites. A forward paper arm would have to confirm that.
