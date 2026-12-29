The strongest counterargument is decisive: the supposed rollover cannot actually be executed as specified. Its first two stages include the same games, so those pregame markets would no longer be available after the first stage settled. The analysis uses one selected, previously exposed ticket and hypothetical stage prices; it does not establish a profit or a model edge. **Verdict: DONE for the narrow paper proxy; confidence high in the arithmetic and the shared-game timing failure, unknown for any general rollover advantage.**

We tested the queue's IDEA-26 against the one strictly reconstructed filled-YES ticket from round 197, using the [protocol](PREREG.md) committed as `90e33a368` before this round's aggregation. The 42 NBA player-prop legs were selected in one October 28 ticket, across three games. All 42 had a recorded model probability, same-side YES ask and finalized result: 41 hit. These are **42 reused exposed real-Kalshi model-versus-ask comparisons**, not additional independent observations: the legs are also in round 194. Mean recorded model probability was 0.78785, mean recorded ask 0.90143, and hit rate 41/42 = 0.97619. Model versus ask Brier was 0.06486 versus 0.03653, and log loss 0.27672 versus 0.21540: model-minus-ask +0.02833 Brier and +0.06131 log loss. The dates, games and selected ticket strongly limit interpretation; a date-cluster interval is unavailable with one date. Recorded `hit_prob` and `yes_ask` are from the ticket leg file; this does not establish exact quote timing, size or executable fills for individual legs.

For the specified arithmetic, consecutive stored leg order makes 11 stages: ten with four legs, one with two. Each hypothetical price is 1.011 times the product of recorded leg asks, capped at 1; we add the preregistered one-contract rounded taker-fee formula. Ten stages won and stage 4 lost. The theoretical all-win gross multiplier after the assumed per-stage fees was **56.76769**, compared with **52.63158** for the actual filled combo's cost and maximum payout before fees. Both terminal $1-return factors were zero because the ticket lost. The 56.76769 is an all-win counterfactual, not a quote, realized return, or feasible rollover. The first and second stages both contain the Lakers–Clippers and Spurs–Jazz games; all later stage quotes and bankroll carryovers are also hypothetical. Prices were not refreshed after settlement, and fractional reinvestment, constant per-contract fee treatment, sizes, and market access were not validated. The short-combo markup is an assumption drawn from a small sample, not a measured quote here.

| Stage | Zero-based leg indices | Hypothetical price | Assumed fee per contract | Result |
|---|---|---:|---:|---|
| 1 | 0–3 | 0.83900 | $0.01 | hit |
| 2 | 4–7 | 0.77935 | $0.02 | hit |
| 3 | 8–11 | 0.85756 | $0.01 | hit |
| 4 | 12–15 | 0.86582 | $0.01 | miss |
| 5 | 16–19 | 0.58962 | $0.02 | hit |
| 6 | 20–23 | 0.70776 | $0.02 | hit |
| 7 | 24–27 | 0.61945 | $0.02 | hit |
| 8 | 28–31 | 0.64850 | $0.02 | hit |
| 9 | 32–35 | 0.47781 | $0.02 | hit |
| 10 | 36–39 | 0.53900 | $0.02 | hit |
| 11 | 40–41 | 0.62733 | $0.02 | hit |

[Results](results.json) retain per-stage games, hits, input hashes and exact scores. [Analysis](analyze.py) and an independent [verification](verify.py) reproduce the arithmetic and check each recorded p/ask against the original leg file, binary result mapping, stage fee, and repeated-game constraint. They do not independently authenticate historical order-book receipts or fills. The observed ticket-level comparison is the **same one** already counted in round 197; it is not a new combo-price observation.

CURRENT 6 remains OPEN / WAITING: its 4,080-row grade file has SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, identical to the prior run; it was not rescored. CURRENT 9 remains OPEN / WAITING: the checked filename patterns found no owned unioned historical-tier ledger. CURRENT 4 remains BLOCKED under the later queue directive; the printed reliability and frozen clock-paper reports already exist. No Nov 29 live-ticket settlements were opened for this test. The next meaningful rollover test needs actual consecutive, independently timestamped settlement and available native stage quotes; do not treat this retrospective proxy as a trading rule. No bets, orders, RFQs, spending, live DB writes, production changes, models or policies promoted.

VERDICT_SUMMARY: DONE with 42 reused exposed real-Kalshi model-versus-ask comparisons across 3 games and 1 ticket, 11 hypothetical stages with 1 missed stage, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
