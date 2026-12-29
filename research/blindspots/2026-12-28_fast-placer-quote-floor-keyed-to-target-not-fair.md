# fast_parlay_placer accepts RFQ quotes against the rung target, never against posted fair; D28_OPEN_500X paid 8.8x the ask basis

- Date: 2026-12-28, Pass 183 (3:28 PM PT)
- Responsible: Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27) for the code; Bet Placer (owner of the D28 runs); Risk & Bankroll FYI.
- Confidence: high on the mechanism and the numbers below (re-derived from research/live_snipe/dec28_open/live.json, dec28_conv/live.json, data/real_kalshi_combos.jsonl). Unknown on which --min-fill-ratio the 4:32 AM run used (the placer does not persist its CLI args).

## Claim
1. The only price check before `accept` in `place_rung_live` (research/live_snipe/fast_parlay_placer.py:805) is `quote_multiple >= target_multiple * min_fill_ratio`. Posted fair (ask product) is never consulted. With the default 0.5, the implied fill/fair floor on the 10 D28 rungs is **0.19 to 0.38**: the placer would accept paying 2.6x to 5.2x the ask-basis price. The place_combo/preplacement_gate path uses `min_fill_to_fair 0.85` (scripts/place_combo.py:2488); fast_parlay_placer bypasses it.
2. **D28_OPEN_500X**: posted 1312.3x (1/product of the 107 side_asks after 5 collection drops), quotes received [158.7, 107.5, 2.4, 2.4], accepted 158.73x. 158.73 / 500 = 0.317 < 0.5, so the default floor would have refused it. The live run must have used --min-fill-ratio <= 0.31. No record of the argument exists in live.json.
3. **D28_OPEN_500X and D28_OPEN_1000X** hit `ComboRowRefusal: under_target_requires_allow_under_target; under_target_requires_override_reason` at 4:32 AM. They entered data/real_kalshi_combos.jsonl only in R&G commit 4b0bc2cd5 (3:24 PM PT, about 11 h later), with `under_target_exception = None`. Any bot that read the jsonl between those times saw 8 D28 tickets, not 10. The live order still went through: the refusal is logging-only, after the fill.
4. `--enforce-audit-pass` defaults to False (fast_parlay_placer.py:1080), so all 10 D28 rungs filled with prebet verdict BLOCK (block_checks on 500X: calibrated_model_p, unscreened_price_proxy). This is already in QA-2026-12-28-0759. The point here is that it is a default, not an operator choice.
5. Post-fill `api_check.combo_legs = 0` on D28_OPEN_100X and _250X, so the leg set was not verified for 2 of 5 tickets.

## Evidence (re-derived)
| ticket | target | posted (ask basis) | filled mult (after fee) | fill/fair | stake | ask-basis value |
|---|---|---|---|---|---|---|
| OPEN_50X | 50 | 91.5 | 94.5 | 1.033 | 4.9934 | 5.156 |
| OPEN_100X | 100 | 168.4 | 164.0 | 0.974 | 4.9974 | 4.868 |
| OPEN_250X | 250 | 493.8 | 373.9 | 0.757 | 4.9529 | 3.750 |
| OPEN_500X | 500 | 1312.3 | 148.4 | 0.113 | 4.9546 | 0.560 |
| OPEN_1000X | 1000 | 2515.3 | 934.6 | 0.372 | 4.8634 | 1.807 |
| CONV_50X | 50 | 71.7 | 58.5 | 0.815 | 4.9715 | 4.054 |
| CONV_100X | 100 | 169.3 | 101.6 | 0.600 | 4.9688 | 2.982 |
| CONV_250X | 250 | 374.1 | 164.0 | 0.438 | 4.9974 | 2.191 |
| CONV_500X | 500 | 659.0 | 424.9 | 0.645 | 4.9035 | 3.162 |
| CONV_1000X | 1000 | 1351.7 | 719.0 | 0.532 | 4.9675 | 2.642 |

Total: $49.5704 staked for $31.1735 of ask-basis value (stake-weighted fill/fair 0.629). That is before the PROT YES under-hit haircut (Pass 182; QA-0759 puts the empirical E[ret] at $4.43). At a 0.85 fair floor only OPEN_50X and OPEN_100X ($9.99) would have filled.

Counter-argument considered: a quote below the ask product can reflect positive same-game correlation that the product ignores, which would make the ask product an underestimate of the joint. That cuts both ways. The YES floors are positively correlated within a game, but nothing in the placer measures it, and the 500X book had 4 makers, the best at 158.7x against 1312x. Either makers are pricing joint dependence the model doesn't have (then the ask-basis "fair" in every receipt is wrong), or the placer is a price-taker on the worst side. Neither case justifies accepting without a fair-relative check.

## Reproduction
```
python3 - <<'EOF'
import json,math
for f in ['research/live_snipe/dec28_open/live.json','research/live_snipe/dec28_conv/live.json']:
  for r in json.load(open(f))['rungs']:
    L=r['legs']; fair=1/math.prod(x['side_ask'] for x in L)
    print(r['label'], r['target_multiple'], round(fair,1), r['quote_multiple'], round(r['quote_multiple']/r['target_multiple'],3), r.get('logging_error'))
EOF
sed -n 800,810p research/live_snipe/fast_parlay_placer.py
```

## Money at stake
D28: about $18.40 of ask-basis value given up on $49.57 (37%). The same placer did Dec 27 (stake-weighted fill/fair 0.51 on $68.73 per QA-1480). At about $50/day through this path, that is about $15-25/day lost before PROT bias, against $462 cash.

## Concrete test (Bugs)
1. In place_rung_live, before accept: compute `fair = 1/prod(side_ask of res['legs'] after collection drops)`. Refuse if `quote_multiple / fair < min_fill_to_fair` (default 0.85, same as place_combo), and record `decision = quote_below_fair_floor`.
2. Persist `vars(args)` (min_fill_ratio, enforce_audit_pass, skip_audit) in live.json and in every jsonl row.
3. Make --enforce-audit-pass default True in live mode, and require an explicit `--override-reason` to disable it.
4. On ComboRowRefusal after a fill, write the row anyway, flagged `logging_refused=true` with the reason, so the jsonl never lags the API.
5. Regression test: replay the dec28_open 500X rung (quotes [158.7,107.5,2.4,2.4], fair 1312.3) and assert no accept. Replay OPEN_50X (101.0 vs 91.5) and assert accept.
