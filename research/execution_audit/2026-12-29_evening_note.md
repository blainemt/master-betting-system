# Execution audit, Dec 29 2026 evening note (new waves D29_PM and D29_NBANHL)

Written Dec 29 2026 7:55 PM PT. Source: data/real_kalshi_combos.jsonl (read-only), research/execution_audit/execution_audit.py --date 2026-12-29 (slate now 27 fills, was 14 this morning). Full per-fill table: 2026-12-29.md. All unsettled.

## New fills (13): every ticket 100% of posted size filled, quote age at fill 11.5-25.6 s, 0 slippage vs chosen quote, fee 6.4-6.6% of stake

| ladder | placer | n | median fill/fair(a) | >= 0.85 | legs | protected legs | avg leg ask |
|---|---|---|---|---|---|---|---|
| D29_PM (CBB-heavy, 32-55 CBB legs) | live_snipe/dec29_pm/place.py | 7 | 1.067 | 5/7 | 42-81 | 4-7 | 0.909-0.915 |
| D29_NBANHL (0 CBB) | live_snipe/dec29_nbanhl/place.py | 6 | 0.346 | 0/6 | 54-95 | 27-51 | 0.919-0.926 |

Pre-fee filled multiple vs posted (product of side asks):
- PM: 50X 62.5 vs 51.5; 100X 135 vs 99; 250X 312 vs 274; 500X 556 vs 547; 1000X 1,111 vs 1,399. The makers paid above the ask product up to ~500x and 0.79 of it at 1,399x.
- NBANHL: 50X 38 vs 98; 100X 128 vs 381; 250X 294 vs 804; 500X 588 vs 1,573; 1000X 312 vs 1,007.

## Findings
1. The D29_NBANHL_1000X ticket (88 legs, $2.93) was filled at 312x, about half the 500X ticket's 588x (95 legs). The "1000X" rung bought a lower payout than the rung below it. It was flagged under_target with allow_under_target (Blaine's $3 ladder request), so placing it followed the fill rule; the problem is leg selection, not the fill.
2. NBA/NHL tickets lost about 2/3 of the posted multiple to the maker at every rung (fill/fair 0.29-0.37). CBB-heavy tickets with few protected legs did not (0.74-1.28). This matches Dec 27 (PROT tickets capped near 492x) and Dec 28 PM/EVE (median 0.277).
3. Two causes are mixed together here and n=13 cannot separate them: sport (NBA/NHL props vs CBB game lines) and protected-leg count (27-51 vs 4-7). Hypothesis, not a finding yet: makers price protected NBA/NHL prop legs well below their ask, so each added protected leg costs multiple instead of adding it.

## Recommendations (Bet Placer / placer owners; fill rule respected, nothing here blocks a fill)
- Before building a rung, RFQ the smaller rung and size the posted multiple near what makers actually paid. For NBA/NHL protected-prop tickets on Dec 29 the observed payout stopped near ~590x; a posted 1000X rung built from more of the same legs paid less. Stop adding legs once the quoted payout stops rising, then take the best quote.
- To reach 1000x on NBA/NHL, swap in non-protected or CBB-type legs rather than stacking more protected props (test below).
- Log per-leg protected flag and sport in chosen_quote so the maker cut can be split by leg type.

## Test to run out of sample
Per ticket, regress log(filled_mult / posted_mult) on protected-leg count and NBA/NHL-leg count, on fills from Dec 30 2026 onward only. Confirm if the protected-leg coefficient is negative with 95% CI excluding 0 at n >= 30 tickets.

Confidence: high on the execution numbers (deterministic from logged posted vs filled multiple). Low on the cause split.
