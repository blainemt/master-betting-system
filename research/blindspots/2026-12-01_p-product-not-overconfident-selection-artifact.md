# "0 wins vs 2.72 expected" was a stored-joint selection artifact; model p-products are noisy both ways, not an upper bound

**Date:** 2026-12-01, 5:55 AM PT (America/Los_Angeles), Pass 4
**Rank:** 2 (supersedes the framing of pass 1 #2, 2026-12-01_safe-stack-p-products-overconfident.md)
**Confidence:** High on the counts; moderate on interpretation (64 tickets, few in the high-p bucket)
**Responsible bot:** Strategy Lab (Exp 66 "upper bound" recommendation); Risk & Bankroll (the 2.72 figure); Model Researcher

## Claim

The 0-vs-2.72 count (Risk's typed_tickets, repeated in Blindspots pass 1) used only tickets with a stored `model_joint`. The Oct 29 A2 safe stack has no stored joint but its legs file carries model p for all 16 legs: product 0.239, and it **won**. Recomputed from leg-level p on every settled ticket that has one:

| set | tickets | wins | sum of model p-products | sum fill-implied | P(this few/many wins) |
| --- | ---: | ---: | ---: | ---: | --- |
| small safe stacks (leg-p, + A14 stored joint) | 9 | 1 | 2.96 | — | P(≤1) = 0.105 |
| all tickets with leg p | 64 | 3 | 3.61 | 4.03 | P(≤3) = 0.49 |
| product ≤ 0.01 | 38 | **2** | **0.10** | 0.93 | **P(≥2) = 0.004** |
| product 0.01–0.1 | 17 | 0 | 0.53 | 0.63 | — |
| product 0.1–0.3 | 6 | 1 | 1.06 | 1.36 | — |
| product > 0.3 | 3 | 0 | 1.92 | 1.11 | — |

(Poisson-binomial, independence across tickets; overlapping tickets make tails fatter, not thinner.)

- Overall, model products are **not** overconfident: 3 wins vs 3.61 expected; the fill-implied 4.03 is no better.
- The high bucket (HAK3LIMOW CBB total, nov26 T1 four same-game WR floors, A14 uncalibrated) is 0 for 3 vs 1.92: three tickets with already-named defects, not a measured model-wide bias.
- The low bucket is wildly **under**confident: Nov 22 T2/T3 won with model products 0.0040/0.0036 against fills of 0.24/0.23. Kalshi's price was right, the model was off by ~60x.

## Why it matters

Strategy Lab Exp 66 says "treat the model p-product as an upper bound, not a forecast." It is not an upper bound: on 2 of 38 tickets it was ~60x too low and those were 2 of the book's 12 lifetime-window wins. The product is noise in both directions, because the legs are miscalibrated both ways by segment (see the Pass 4 rank 1 finding: model worse than price, p<price legs hit 0.891 vs p 0.785). Sizing off min(fill-implied, conservative joint) stays the right call. The reason is that the model joint carries no reliable information, not that it is biased high.

## Reproduction

`/workspace/scratch/blindspots_2026-12-01/p4/typed_join.pkl` = typed_tickets.json joined to jsonl legs_file (93 tickers, 0 multi-mapped) and Exp 66 legs; all-hit on model-p legs matches the Kalshi result on all 64 (0 mismatches).

## Concrete tests

1. **Strategy Lab:** amend Exp 66's recommendation text. Replace "upper bound" with "uninformative: worse than the price at leg level, ±60x at ticket level." Add a ticket-level table like the one above to PROP_VS_GAMELINE_CALIBRATION.md.
2. **Risk & Bankroll:** stop quoting 0 vs 2.72 as evidence of overconfidence. Quote the leg-p recompute (3 vs 3.61 overall; 1 vs 2.96 safe; 2 vs 0.10 sub-1%).
3. **Model Researcher:** NFL yardage floors (Nov 22: 125 legs, model 0.779, price 0.936, hit 0.968) and NBA REB (+0.106 hit−p, CI excludes 0) are underconfident; NHL points and game lines lean overconfident. Recalibrate per series, or default to the price, before any leg p is used in a joint.

