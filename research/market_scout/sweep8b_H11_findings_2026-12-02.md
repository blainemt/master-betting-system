# Sweep 8b findings — H11 prop FLB at tip − 30 min (post-hoc snapshot addendum)

**Written:** Wednesday, December 2, 2026, ~6:30 AM PT. Prereg: `prereg_2026-12-02_sweep8_H11_prop_flb.md` plus the dated post-hoc addendum `prereg_2026-12-02_sweep8b_H11_tip_addendum.md` (~5:55 AM PT). Script: `sweep8b_H11_tip.py`; cells: `sweep8b_H11_results.json`. Tip times came from the public ESPN scoreboard (all 872 Kalshi prop events matched, 0 unmatched). Snapshot: the last quote within [tip − 6 h, tip − 30 min]. No orders.

## Sample
39,978 prop markets, 245 games (NBA 118, NHL 127). Settled 13,228 yes / 25,263 no / 1,487 scalar (DNP, excluded). 73,826 scored sides. **Clean set** (the 16 sweep-8 games excluded): 67,279 sides, NBA 104 games / NHL 127.

## Result — no cell passes; every NBA/NHL bucket is negative after fees (clean set, ROI at 1-contract fee, 95% game-clustered CI)
| | L1 <.10 | L2 .10–.25 | M .25–.75 | F2 .75–.90 | F3 .90–.95 | F4 ≥.95 |
|---|---|---|---|---|---|---|
| NBA YES | −33.9% (3,148) | −13.8% | −7.3% | −3.4% | −2.8% | **−7.9%** (409; hit−ask −6.6 pp) |
| NBA NO | −14.5% (655) | −14.6% | −5.2% | −2.8% | −2.2% | −2.2% (1,625) |
| NHL YES | −34.0% (4,344) | −17.4% | −8.0% | −4.9% (42) | — | — |
| NHL NO | — | — | −4.1% | **−1.35%** (3,020; CI −3.1% to +0.3%) | −2.2% | −1.55% (1,974) |
Halves agree in sign almost everywhere. **Net edge after fees: none. Confidence the true value is ≤ 0 in every NBA cell and in NHL L1–M/F3/F4: HIGH** (CI upper < 0, n ≫ 200, ≥ 100 games, both halves).

## What it means (structural)
- **Classic favorite-longshot shape, driven by fees and spread, not by mispricing.** Hit rate minus ask is only about −0.5 to −1.7 pp in most cells. The per-dollar loss balloons on longshots because the fee 0.07·P(1−P) and a 1–2¢ spread are huge relative to a 5–20¢ price.
- **Cheapest prop legs to hold:** NO side at 75¢+ (−1.4% to −2.8%), with NHL NO 75–90¢ the closest to break-even. **Most expensive:** any YES under 25¢ (−14% to −34%), and NBA YES at 95¢+ (−7.9%, real overpricing: hit−ask −6.6 pp, n=409, 104 games).
- For Blaine's ~30-leg 75% stacks: as singles, each prop leg at 75–95¢ costs about 2–3% at the ask. Pick the NO side of a prop line over a YES at the same price, and never use NBA YES ≥95¢ props as "safe" filler.
- Sweep 8 (11 AM ET, 16 games) said the same thing, with bigger losses because spreads are wider early. Entering near tip is cheaper than entering in the morning.

## Handoffs
Strategy Lab, Bet Placer and Model Researcher (see the parent message).
