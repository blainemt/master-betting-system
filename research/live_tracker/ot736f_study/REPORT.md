# OT736F study: was the 0.7% real, and is the real chance much higher? (Dec 15 2026, ~9:35 PM PT)

Read-only experiment. No bets placed, no messages sent. Blaine's "60%+" / "could be 40%" remarks are treated as ideas to test, not rules.

## What OT736F is
U15_EF3OT736F, filled Dec 15 5:26 PM PT, $1.50 all-in, 31.91 contracts, 21.3x. 28 legs, **every leg NO**, across 3 games:
- DEN@POR (NBA, tip 8:00 PM PT): 12 legs, all "X+ points" NO (lines 15+ to 35+).
- NYI@UTA (NHL): 9 legs, "2+ / 3+ points" NO.
- WSH@DAL (NHL): 7 legs, "2+ / 3+ points" NO.
No placement log and no model_p on any leg (Blaine placed it himself).

## Starting chance
- Payout-implied: 1/21.3 = **4.7%**.
- Product of leg mids at 5:27 PM PT (Kalshi 1-min candles): **3.26%**. Product of leg asks: 4.02% (24.9x).
- Tracker first snapshot 8:45 PM PT: 4.57% (then 1.35%, 17.2%, 14.7% in the next minutes: quote noise).
- So OT736F did **not** start at 0.7%. The 0.71% was the live tracker reading at 9:13 PM PT. The ticket that did start near 0.7% was D4OJFS (mid product 0.77%, 34 legs, lost on Schaefer 2+ assists NO).

## Tracker trajectory (OT736F)
8:45 4.57 | 8:48 14.72 | 8:54 10.30 (9 won) | 8:59 1.55 | 9:06 0.81 | 9:13 0.71 | 9:22 8.41 (9 won, 0 lost, 19 open).
Minute-by-minute rebuild from candles with the tracker's own pricing reproduces 0.705% at 9:13 and 8.408% at 9:21-9:26, and swings between 0.07% and 6% from minute to minute between 9:00 and 9:20.

## Why it fell to 0.7% and rose to 8.4%
1. Real move: DeMar DeRozan scored 17 in the 2nd quarter (by 8:54 PM PT). His 20+ YES price went from ~0.065 pregame to ~0.66 at 8:54 and ~0.81-0.83 from 8:59 on. His NO leg fell from ~93% to ~19.5%. That is the real drop, and it is still the weak leg (17 points, 10:14 left in the 3rd at 9:32 PM PT).
2. Quote artifact: from about 9:00 PM PT the WSH@DAL leg books went wide. YES bids stayed at 0.00-0.02 but YES asks jumped to 0.78-0.96 on and off. The tracker prices a leg at the bid/ask mid, so e.g. Rantanen 3+ NO was priced 0.53, Strome 2+ NO 0.515, Dubois 2+ NO 0.51, Leonard 2+ NO 0.605 at 9:13. At 9:13 WSH@DAL was at 16:51 of the 3rd (~3 min left), no goal had been scored since 8:59 PM PT, and every one of those players finished under his line (game ended 9:19:31 PM PT). By 9:21 the asks came back to 0.01 and the ticket read 8.41%.
3. The "live stat error: ValueError" on DeRozan is a detail-text failure only: self-placed tickets have no log row, so `line` is None and the ESPN stat lookup throws. The leg was still priced from the Kalshi book (19.5%), which matched the market. It did not change the number.
4. The tracker counted only 9 won (NYI@UTA). The 7 WSH@DAL legs were decided by the final at 9:19 PM PT but stayed "open" (markets inactive, not settled), which is harmless once their quotes tightened.

## Live recomputation at 9:13 PM PT
- 12 NBA legs at halftime, market prices: product 8.63%.
- 9 NYI@UTA legs: won = 1.
- 7 WSH@DAL legs: tracker 8.2% combined; last tight quotes (8:59 PM) 74%; simple Poisson on season points rate and ~3 min left 92%; settled-won 100%.
- Recomputed ticket: **6.4% (tight quotes) to 8.0% (Poisson)**, upper bound 8.6%. Tracker said 0.71%. So the 0.7% was an understatement of roughly 9-11x, and the 8.4% at 9:22 was the corrected level. Nothing supports 40% or 60%: DeRozan NO alone was ~19.5%.

## Model / history view of the starting chance
No model_p was logged for these legs and there is no Dec 15 NBA/NHL prediction file. Proxy: each player's 2026-27 season rate of staying under the line before Dec 15 (ESPN boxes in data/raw and the guardian backfill).
- Season-rate product: **3.08%**; shrunk toward the market: 3.55%; market mid product 3.26%.
- Legs where the season rate is worse than the market: Jamal Murray 35+ NO (68% vs 85.5%), Julian Strawther 15+ NO (57% vs 84%, only 7 games), Dylan Strome 2+ NO (78% vs 87%), Ryan Leonard 2+ NO (74% vs 86%).
- Same-team stacking of these NO legs shows no correlation boost: DEN 7 legs joint 43.5% vs 42.0% independence; POR 5 legs 64.0% vs 67.7%.
- Conclusion: the history proxy puts the starting chance at about 3%, the same as the market. Not 40-60%.

## Historical check
- Settled Kalshi combos in data/real_kalshi_combos.jsonl: 378. Wins: 5, all priced at 10%+ implied (1.5x-4.3x).
- Implied 0.5-1.0%: 59 tickets, 0 wins (0.43 expected at the price). Implied under 10%: 346 tickets, 0 wins.
- With 0/59, the 95% upper bound on the true hit rate is about 5%. A true 40% would give ~24 wins, a true 5% ~3.
- Live climbs did not predict wins: Dec 8 FW2 0.6% -> 16.1% and FW3 0.7% -> 8.1%, Dec 10 GB100 0.6% -> 18.7%, Dec 11 K30 2.2% -> 18.5%. All lost.

## What is different about OT736F vs bot tickets
- All 28 legs NO on points, lines far above the player's usual scoring (NBA 15+/20+/25+/30+/35+; NHL 2+/3+ points). Mean leg ~88%.
- Only 3 games, 7-12 legs per game. Bot tickets spread across 7-16 games and mixed market types.
- Dec 11 bot tickets: mostly NHL goals/assists NO (1+/2+) plus CBB totals/unders; killed repeatedly by the same CBB unders (LAMORST, UNIUCI, WYOCSU) and NYR@DET NHL legs.
- Dec 12 bot tickets: 40-57 legs, mix of YES low lines and NO, heavy on assists/rebounds; 5-9 misses each; model joint ~ ask joint (e.g. D12_50 1.03% vs 0.95%).
- Dec 14 (Blaine): 33 of 35 YES, lost on 3 YES legs.
- Dec 15 Blaine losses: D4OJFS (NBA 3PM NO + NHL 2+ assists NO) lost on Schaefer 2+ assists; JSAQWU (steals NO + NHL 1+ assists NO, 19 legs on 1+ assists) lost on Eklund 1+ assist.
- Pattern worth testing: NHL assists NO at 1+ is a low bar (season rates of staying at 0 assists ~30-70%), while NHL points 2+/3+ NO and NBA high-points NO are higher bars.

## Extrapolated, testable method (proposal, not validated)
1. Tracker fix first: when a leg's bid/ask spread is wide (e.g. > 0.25) late in a game, do not use the mid. Use the box score (final or live stat plus time left) or the last tight quote. Price decided-but-unsettled legs from the box score.
2. Build tickets like OT736F only as a paper arm: all-NO points legs with lines well above season norms, few games, no NHL 1+ assists NO, no YES low lines. Score the joint from season rates / model, not from the price.
3. Judge by settled results over many tickets. Current evidence says these tickets are priced about right (3-5%), not 40-60%.
