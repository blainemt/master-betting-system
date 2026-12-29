# Dec 17 ladder placer skipped better RFQ quotes on the same combo because of a target-multiple band (Pass 173, 2026-12-17 ~3:30 PM PT)

## Claim
`/workspace/dec17_ladder/place_ladder.py` (Blaine requests pt2512u/pt2513u) only accepts a quote if `tier['lo'] <= mult <= tier['hi']` (line 280). On all six Dec 17 ladder tickets (`D17_LAD_25/50/100/250/500/1000`, jsonl lines 1393-1398, 2:08-2:17 PM PT, $5.84 all-in), the placer's own log shows a better quote on the same combo and the same RFQ: more contracts for about the same $1 or less. The placer passed over it because its multiple was above the rung's `hi`.

## Evidence (from `/workspace/dec17_ladder/run1.log` and `run.log`, plus the receipts)
| Ticket | Filled contracts / all-in / mult | Best quote seen (all-in, contracts, mult, % of posted) | Ask-EV filled -> best | Extra payout if the ticket wins |
|---|---|---|---|---|
| D17_LAD_25 | 31.15 / $0.9980 / 31.2x | 0.9979, 34.60, 34.7x, 96.7% | $0.869 -> $0.965 | $3.45 |
| D17_LAD_50 | 62.11 / $0.9959 / 62.4x (hi 65) | 0.9945, 77.51, 77.9x, 95.7% | $0.763 -> $0.952 | $15.40 |
| D17_LAD_100 | 121.95 / $0.9913 / 123.0x (hi 128) | 0.9920, 144.92, 146.1x, 96.9% | $0.809 -> $0.961 | $22.97 |
| D17_LAD_250 (att 2 filled) | 303.03 / $0.9726 / 311.6x (hi 315) | 0.9934, 357.14, 359.5x, 91.6% | $0.772 -> $0.910 | $54.11 |
| D17_LAD_500 | 588.23 / $0.9441 / 623.1x (hi 630) | 0.9808, 833.33, 849.6x, 78.0% | $0.540 -> $0.765 | $245.10 |
| D17_LAD_1000 | 1250.00 / $0.9363 / 1335.0x (hi 1350) | 0.9172, 1428.57, 1557.5x, 60.8% | $0.488 -> $0.558 | $178.57 |
| **Total** | **$5.8382 staked** | | **$4.241 -> $5.111** | **$519.60** |

- Ask-EV is the product of the logged leg `side_ask` times contracts. It assumes the legs are priced fairly at the ask, so it is a lower-bound-style yardstick, not a model claim.
- The skipped quotes also had a higher share of posted value (pct) than the filled quotes in every case.
- Code: `ok = [c for c in Q if c['allin'] <= STAKE_CAP and c['age'] < 85 and c['pct'] >= tier['min_pct'] and tier['lo'] <= c['mult'] <= tier['hi']]`, then `chosen_pool.sort(key=lambda c: (-c['pct'], ...))`. Within one RFQ, pct = mult / posted with the same posted value, so the band is the only reason a higher-pct quote loses.
- The same `tier['lo'] <= c['mult'] <= tier['hi']` filter is in `/workspace/dec17_max_kalshi/place_high_fast.py:244` and `place_final2.py:239`. Those runs left no quote log, so I could not check whether they skipped better quotes too.

## Caveats
- The log prints only the top 4 quotes and does not show quote age. A better quote could in principle have been older than 85 s. It was listed as `open` during the same ~24 s polling window, and the code re-checks that the chosen quote is still open right before accepting.
- We cannot know after the fact whether the maker would have confirmed. That is true of any RFQ accept.
- The band may have been meant to keep each rung near its label (25x, 50x, ...). Even so, for the same legs and the same $1, a higher payout is strictly better for Blaine. The rung label does not change the ticket's value.

## Other defects on the same six tickets (logged honestly, but they break standing rules)
- Every leg has `p_cal == side_ask` (109/109 legs). `place_ladder.py:173` calls `cal_prob(None, ask, ...)`, so the ask gets stamped as `p_cal`. This is the alt_ladder tautology from Pass 170.
- The tickets carry 1, 4, 7, 9, 7 and 9 NCAAB legs (37 in total). CoS-037 says 0 NCAAB paper-model legs per ticket, and the Dec 17 slate plan says "NCAAB 0 per ticket". This repeats Pass 172 (NCAAB paper legs on real tickets).
- No ticket logs `model_floor`.

## Reproduction
```
cd /workspace/master-betting
sed -n 20,30p /workspace/dec17_ladder/place_ladder.py; sed -n 278,284p /workspace/dec17_ladder/place_ladder.py
cat /workspace/dec17_ladder/run1.log /workspace/dec17_ladder/run.log | grep -E "^\[" -A0 ; grep -E "top4|ACCEPTING" /workspace/dec17_ladder/run*.log
python3 - <<'PY'
import json, math
L=open('data/real_kalshi_combos.jsonl').read().splitlines()
best={'D17_LAD_25':34.60,'D17_LAD_50':77.51,'D17_LAD_100':144.92,'D17_LAD_250':357.14,'D17_LAD_500':833.33,'D17_LAD_1000':1428.57}
for l in L:
    r=json.loads(l)
    if r.get('tag') in best:
        pa=math.prod(x['side_ask'] for x in r['legs'])
        print(r['tag'], r['contracts'], round(pa*r['contracts'],3), round(pa*best[r['tag']],3))
PY
```

## Money at stake
$5.84 staked. About $0.87 of expected value was given up at ask prices ($4.24 filled vs $5.11 available). If a ticket wins, the payout is up to $519.60 lower across the six. The MAX placers use the same band filter, and about $5.90 more was staked through them.

## Confidence
High that better quotes were listed and skipped, and that the band is the cause (log plus code). Moderate on the dollar figure, because maker confirmation and quote age are not logged.

## Concrete test
Replay the six logged quote sets offline with the band removed and keep allin <= $1.00, age < 85 s, pct >= min_pct. The chosen quote should be the best-pct one in the table above. Then Bugs removes the upper `hi` bound (keep a lower bound only if a rung must reach its target), logs every quote seen with its age in the receipt, and checks the MAX placers for the same filter.

## Responsible
Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27) for the band filter and the `p_cal = ask` stamp. Bet Placer for quote choice and the NCAAB legs on request tickets. Risk & Bankroll FYI.
