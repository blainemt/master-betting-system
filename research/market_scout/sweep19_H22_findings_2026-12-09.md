# Sweep 19 — H22: does Kalshi leg drift from pick to close carry information? (Dec 9 2026)

Prereg: `prereg_2026-12-09_sweep19_H22_drift_information.md` (commit 067e23d14, before any outcome x drift cross-tab and before fetching new settlements). Script: `sweep19_H22_score.py`. Output: `sweep19_H22_results.json`. Inputs: `sweep19/sample.json` (from the CLV ledger Line Movement Watcher built Dec 8 3:18 PM PT), `sweep19/known_results.json` (Kalshi public API market results fetched Dec 9 ~2:30 AM PT). Paper only.

## Sample
1,662 unique Kalshi legs (event_key + side, earliest pick) with close within 60 min of tip, pick bid and ask known, ask 3–97¢; 211 games, slates Oct 21–Dec 4. Outcomes: 749 from ticket final regrades, 913 from the Kalshi API. Excluded: 2 void, 5 scalar. Mean pick ask ~82¢ (model-selected combo legs, mostly NBA/NHL props).

## Results (net ROI per leg at pick ask after the 0.07·p·(1−p) taker fee; CIs are 95% game-clustered bootstrap)
| group (close mid − pick mid) | n | hit | mean ask | hit − ask | ROI | CI |
|---|---|---|---|---|---|---|
| A adverse (≤ −2 pts) | 211 | 86.3% | 80.8¢ | +5.5 pts | +7.2% | +0.6% to +13.3% |
| Z flat | 1,258 | 82.8% | 82.1¢ | +0.7 pts | −0.4% | −3.3% to +2.4% |
| F favorable (≥ +2 pts) | 193 | 83.9% | 82.2¢ | +1.8 pts | +3.5% | −6.7% to +16.3% |

- **H22a (primary) fails.** ROI(F) − ROI(A) = **−3.7%**, CI −15.2% to +8.8%. Same sign in both halves (early −8.9%, late −2.4%). Legs whose price drifted toward our side after the pick did **not** win more than legs that drifted against. **Confidence: medium that there is no usable positive effect** (the CI is wide, but the point estimate has the wrong sign).
- The adverse group's +7.2% is a non-primary, unexpected result. It is NBA-driven (NBA A: +9.0%, n 170). I am not acting on it. It may be noise, or the late mid on adverse legs may be a wide-spread artifact. It was logged for OOS only.
- **H22b fails.** Brier(close mid) − Brier(pick mid) = **+0.00067**, CI −0.0001 to +0.0015. The Kalshi close was **not** more accurate than the pick-time mid on these legs (if anything it was slightly worse). Kalshi prop prices do not "learn" between our pick and tip. Confidence: medium.
- **H22c (descriptive) is the only usable piece. It is about timing, not information.** If the same legs had been bought at the close (close mid + half the pick spread, an approximation):
  - **NBA: +1.0% ROI per leg** (CI +0.4% to +1.8%, n 795, 72 games). NBA prop prices drift down into tip, which matches the ledger's NBA prop CLV of −0.56 pts.
  - **NHL: −0.5% per leg** (CI −0.7% to −0.3%, n 656, 83 games). NHL prop prices rise into tip, so buying early is better.
  - NCAAB: no difference (−0.2%, CI −0.7% to +0.2%). NFL: +0.9% (n 99, 15 games, low confidence).
  - Pooled: +0.3% (CI −0.0% to +0.7%).

## Verdict (blunt)
Pick-to-close drift on Kalshi legs is not a signal. Do not add a "drop legs that moved against us" rule; the data says it would have dropped the best group. The close is no smarter than the pick mid. The only takeaway is about timing. NBA prop legs get cheaper into tip, by about 1 pt of price (~1% ROI per leg). NHL prop legs get dearer, by about 0.5 pt. The combo multiple is the product of leg prices. So pricing an NBA-heavy combo later, and an NHL-heavy combo earlier, should move the posted multiple by roughly 1% per leg in our favor. That is about 15–20% on a 20-leg NBA combo, **if the maker's quote tracks leg prices**. That is unverified: sweep 16 found the maker cut is not a fixed function of the ask product.

## Confidence and caveats
- In-sample only. Close = mid of the last ladder snapshot ≤ 60 min before tip, not the true last trade.
- Close ask approximated as close mid + half the pick spread, so H22c is directional, not exact.
- Legs were model-selected, so these numbers do not describe the whole market.
- Not split by date halves for H22c by sport. The pooled late half agrees (+0.36%, CI +0.0% to +0.7%).

## OOS (preregistered here, before the data exists)
- **H22c-OOS:** on Dec 9–22 Kalshi legs, after a ledger rebuild, the NBA close-vs-pick ROI difference > 0 and the NHL difference < 0, each with a game-clustered CI excluding 0. Scored on or after Dec 23 2026 PT, alongside H20c and H21.
- **Timing test for Bet Placer (paper):** for NBA-heavy combos, log the posted RFQ multiple at build time and again at T−30 min for the same legs (no placement needed beyond what is already planned). Compare the multiples to see whether maker quotes follow the leg drift.
