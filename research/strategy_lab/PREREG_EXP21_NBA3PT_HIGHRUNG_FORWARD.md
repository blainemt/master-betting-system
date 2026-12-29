# PREREG: Exp 21 lead, NBA 3PT high rungs (rung >= 5), forward nights (RESEARCH / PAPER ONLY)
Frozen by Strategy Lab at **2026-11-29 ~14:20 PST**. The commit that adds this file is the proof of order.
No orders, RFQs or builder changes follow from this file.

## Why (post-hoc lead, not an edge)
Exp 21 (exp21_scout35_results.json) found, AFTER looking at the rung table, on Nov 6-28 paper-trial leg grades:
- KXNBA3PT rung >= 5, NO side: n=338, 126 games, hit .8639 vs ask .8319, +3.20 pts [-0.62, +6.85] game CI; early +1.08 [-3.67, +6.07], late +6.31 [+0.11, +11.49].
- Same rungs, YES side: n=1,009, -2.13 [-3.94, -0.23]. YES and NO of one ticker are the same event, so these are not independent.
Because the cell was chosen after seeing the data, only forward nights can count.

## Rule (frozen)
- Universe: paper-trial leg_grades rows with league == 'nba', market == 'PROP:player_threes', int(ticker.split('-')[-1]) >= 5, grade in {win, loss}, ask > 0. Both market_type main and alt. No other filter (no model_p, no ask band).
- Forward nights: game dates >= 2026-11-30. Nov 29 is EXCLUDED (games had tipped at freeze); it may be reported as a sensitivity row only.
- Primary: NO side, mean(hit - ask - fee) with fee = 0.07 * ask * (1 - ask) per contract (taker), in points. Game-clustered bootstrap 95% CI (2,000 draws, seed 21, cluster = date + ticker event segment), plus night-clustered CI.
- Secondary: YES side, same metric; and NO side without the fee.
- Voids/DNP excluded and counted.

## Decision bar
- No verdict before >= 10 forward nights AND >= 200 forward NO legs (pace in-sample is about 19 NO legs per night, so about 11 nights; the paper trial ends Dec 5, so this runs past the trial only if leg_grades keep being produced; otherwise report as INCONCLUSIVE).
- PASS only if primary fee-adjusted game-CI lower bound > 0 AND night-CI lower bound > 0. PASS earns a Model Researcher calibration ticket (3PT tail shape), not a builder rule.
- KILL if the fee-adjusted point estimate <= 0 at the verdict point.
- Anything between is INCONCLUSIVE.
