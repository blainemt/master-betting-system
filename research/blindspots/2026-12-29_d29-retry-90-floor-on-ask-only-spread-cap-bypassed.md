# D29_RETRY 500X/1000X: "hard 90% floor" applied to ask only; 15 legs above the placer's own 8c spread cap; EV about $0.20 per $1 at mid

Pass 185, 2026-12-29, 3:40 PM PT. Blindspots.

## Claim
The D29_RETRY wave was placed at 9:58 AM PT by `research/live_snipe/dec29_retry/quote.py` (5 receipts, $10.01 all-in). It is labeled "Blaine explicit request (Dec 29 9:50 AM PT): retry D29_OPEN_500X/1000X with hard 90% leg floor". The 90% floor was enforced only as `side_ask >= 0.90`. `build_tickets.py` then picked, per game, the **cheapest** leg at or above 0.90 ask, with no model and no spread check. The result:

1. **The leg floor fails on market probability.** 29/81 legs (500X) and 44/78 legs (1000X) have a market mid below 0.90. 15 legs have spreads of 11-26c, with mids of 0.79-0.86. Example: CSENJIT Over 133.5 YES, ask 0.92 / bid 0.66, mid 0.79. That is not a 90% leg on any reading of Blaine's instruction.
2. **The placer's own validator was bypassed.** quote.py calls `fp._open_rfq_round` directly and never calls `apply_standing_rules`. 15 legs (9 in 500X, 6 in 1000X; 7 + 6 of them over 0.08) exceed fast_parlay_placer's default `--max-spread 0.08`. The validator also rejects 62/59 legs as NCAAB, because its EXCLUDED_SPORT_TOKENS still lists NCAAMB even though the Dec standing order makes NCAAB a core sport. So the validator is stale for NCAAB *and* was skipped. The Dec 17 team lesson (standing orders line 444) says one-off scripts must route through the shared validator.
3. **Price at mid: about $0.20 back per $1.** prod(mid/ask) = 0.226 (500X) and 0.258 (1000X). Times fill/fair (0.9835 / 0.768), EV/$ at mid is **0.222 / 0.199**.
   - The wide-spread legs alone cost 0.459 / 0.558 of EV while supplying only 1.83x / 1.67x of multiplier.
   - Replacing that multiplier with about 6 extra 1-2c-spread legs at 0.91 would cost about 0.94. So the spread-blind "cheapest leg per game" rule roughly halves EV on its own.
4. **No model input.** model_p is null on all 159 legs. 62/59 legs are uncalibrated NCAAB spreads and totals, and the standing order on NCAAB says "paper only until OOS evidence". Both tickets span the same 78 games, so they are near-perfectly correlated losers.

Blaine chose the floor and the retry. He did not choose to fill the floor with 0.66-bid markets or to drop the spread cap. Those were the placer's choices.

## Evidence / reproduction
`python3 research/blindspots/2026-12-29_p185_retry_leg_audit.py` is read-only. It reads `data/real_bets/2026-12-29_D29_RETRY_{500X,1000X}.json` and imports `standing_rule_problems`. Leg selection logic: `research/live_snipe/dec29_retry/build_pool.py` (ask band 0.90-0.99, no bid/spread filter) and `build_tickets.py` (`sorted(..., key=side_ask)`, take first per game).

| ticket | legs | stake | posted | fill | f2f | prod(mid/ask) | EV/$ at mid | mid<0.90 | spread>0.08 |
|---|---|---|---|---|---|---|---|---|---|
| RETRY_500X | 81 | 4.8634 (+0.1751 top-up) | 950x | 1000x | 0.9835 | 0.226 | 0.222 | 29 | 7 |
| RETRY_1000X | 78 | 4.161 (+0.6064 +0.2081) | 1738x | 1428.57x | 0.768 | 0.258 | 0.199 | 44 | 6 |

Caveat: mid is a weak probability estimate for 20c-wide NCAAB alt markets. But the stated floor is 90%, and the bid side (0.66-0.80) says the market will not pay 0.90 for those legs. Reading at bid is worse still.

## Money at stake
- $10.01 on this wave. At mid, expected return is about $2.10 (−$7.9 expected).
- The pattern matters more than the wave. "Retry with a hard X% floor" is a recurring Blaine request (Rinser ALT80/ALT90/90FLOOR the same morning: about $18 more, also model_p null). Every one-off script in research/live_snipe/dec29_* skips the spread cap.
- Confidence: **high** on the counts, the bypass and the arithmetic; **moderate** on magnitude (mid-as-probability).

## Concrete test (fail-closed)
1. **Bugs + Bet Placer.** Make `_open_rfq_round` (or a wrapper every one-off must call) run `standing_rule_problems` with `max_spread` and refuse legs it rejects. Interpret a user "N% floor" as `min(mid, model_p or mid) >= N`, not `ask >= N`. Replay D29_RETRY_500X/1000X: the replay must drop at least the 15 legs with spread over 0.08 and every leg with mid < 0.90, and must log the dropped legs.
2. **Bugs.** Update EXCLUDED_SPORT_TOKENS (or gate NCAAB on a calibrated-pool flag) so the validator matches the current core-6 order. That way a one-off can't argue the validator is "wrong for NCAAB" and skip it whole.
3. **Bet Placer.** Under a fixed floor, choose legs per game by max mid/ask (spread-cost), not min ask. Report prod(mid/ask) on every receipt.
4. **Results & Grading.** When D29 settles, record per-leg outcomes for the 15 wide legs vs the 144 narrow legs. If the wide legs hit at the 0.90 ask rate rather than the about 0.84 mid rate, this finding's magnitude is wrong; say so.

Responsible: Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27) for the validator bypass and stale NCAAB token; Bet Placer for leg selection under user floors; Results & Grading for the settlement check. Risk & Bankroll FYI.
