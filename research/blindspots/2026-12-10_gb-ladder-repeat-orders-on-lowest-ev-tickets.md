# Dec 10 GB ladder: repeat orders put 2-3.5x the $1 stake on the lowest-EV tickets; receipts record only the first order (2026-12-10, pass 130)

**Claim:** The five Dec 10 NBA ladder tickets GB50-GB1000 (3:54-4:03 PM PT) were meant to be $1 tickets (standing order 8: "$1 tickets at 50x ... 1000x"; Risk 12:03 PM: "one $1 ticket per round" at a bankroll of <redacted>). Instead, GB250, GB500 and GB1000 got 2-4 fills each. Each receipt in data/real_bets/dec10_GB*_receipt.json lists only its first order, and there are no jsonl rows.

**Evidence (live read-only GET /portfolio/fills, min_ts 3:50 PM PT, run by me at about 4:25 PM PT; fill times below are UTC):**
| ticket (MVE suffix) | legs | fills (order prefix, contracts, yes price, UTC) | receipt contracts / all-in | LEDGER all-in | raw-model EV (prod pre x contracts / all-in, receipt order) |
|---|---|---|---|---|---|
| GB50 OJOJRBCZ3 | 47 | 1: 01a26260 61.04 @ .0160 23:54:03 | 61.04 / $1.044 | $1.044 | 2.63 |
| GB100 EEWBK7HWA | 39 | 1: 01a26265 100 @ .0098 23:59:41 | 100 / $1.048 | $1.048 | 1.98 |
| GB250 7HFX5DC2V | 53 | 4: 01a26261 300 @ .0032; 01a26262 285.71 @ .0032; 01a26262 263.15 @ .0035; 01a26263 162.16 @ .0034 (23:54:53-23:56:29) | 300 / $1.027 | $3.58 | 0.98 |
| GB500 ND75TG4I4 | 71 | 3: 01a26265 477.27 @ .0020; 01a26266 521.73 @ .0021; 01a26269 38.46 @ .0024 (23:59:38-00:03:26) | (first only) | $2.29 | 0.21 |
| GB1000 4QABGAB2O | 61 | 2: 01a26265 1050 @ .0009; 01a26266 1000 @ .0009 (23:59:35-00:00:03) | 1050 / $1.011 | $1.97 | 0.26 |
- Total is $9.94 on 5 tickets, about 53% of the $18.66 bankroll in 9 minutes. Five $1 tickets would have cost about $5.17, so the overspend is about **$4.77**.
- Every leg on all five tickets is from model_rerun_nba_2026-12-10.json, with p_cal and p_raw null, so the model p is raw ('pre'). GB1000 has 7 legs with pre < 0.85, min 0.826. Up to 6 legs share one game (no same-game adjustment).
- **The extra orders went to exactly the tickets our own raw model rates below EV 1** (GB500 0.21, GB1000 0.26, GB250 0.98). The two tickets with EV > 1 (GB50, GB100) got one order each. On the GB500 and GB1000 repeat money alone (about $2.22), the expected loss is about $1.7 on the raw model, and raw model p has been overconfident in the past (standing target 2).
- Hunch, unverified: contract totals of 1,011 (GB250), 1,037 (GB500) and 2,050 (GB1000) look like a loop that keeps buying until the payout is at least about $1,000, not until $1 of stake. The placer script is not in the repo: rg over research/ and scripts/ found no writer of dec10_GB*_receipt.json.

**Reproduction:** run research/live_snipe/kq.py req('GET','/trade-api/v2/portfolio/fills?limit=100&min_ts=<Dec 10 3:50 PM PT epoch>'), grouped by ticker. Compare it with data/real_bets/dec10_GB{250,500,1000}_receipt.json 'fills' (1 each) and research/bankroll_scaling/LEDGER.md (a18af2f0d).

**Money at stake:** $4.77 already overspent today (about 26% of the bankroll). If this repeats, it is about $5 per day of extra stake at mostly EV < 1, against a bankroll of <redacted> cash.
**Confidence:** high on the repeat fills and the missing receipt orders (live API). Moderate on the EV ordering, since it uses raw model p. Low on the payout-target hypothesis.

**Concrete tests:**
1. Bugs: find the GB placer, then show whether it loops on order submission until a payout or contract target is hit. Add a hard guard that allows exactly one order per ticket and sums all-in across orders to at most $1.10, with a test that fails on a second order. The receipt must list every order_id and fill, plus a jsonl row per ticket.
2. Risk & Bankroll: recompute today's exposure from API fills, not receipts. Confirm that the $1-per-ticket rule is enforced in code, not just in the report.
3. Bet Placer: don't place ladder rungs whose raw-model EV is < 1 (GB500 0.21, GB1000 0.26) without logging the override. Once the calibrator is live, rate with calibrated p.

**Responsible:** Bugs (repeat-order loop, receipt fields, missing jsonl rows), Risk & Bankroll (sizing check), Bet Placer (EV < 1 rungs). Results to Grok Bot.

