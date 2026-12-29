# Model p loses to the Kalshi price on placed legs, and 37% of placed legs failed the "beats the ask" gate

**Date:** 2026-12-01, 5:55 AM PT (America/Los_Angeles), Pass 4
**Rank:** 1
**Confidence:** Moderate (sign and CI are clear; the price field is build-time price, not strictly fill ask, for 1,024 of 1,431 legs; 9 game-days)
**Responsible bot:** Model Researcher (calibration vs market); Bet Placer (gate enforcement); Codex Manager (builder code that let these through)

## Claim

On real placed ticket legs, the stored model p is a **worse** forecast than the Kalshi price the leg was built at, and the builder/placement path placed hundreds of legs the model itself priced **below** the market, i.e. legs that fail the LEDGER rule "calibrated Model % beats ask + fee."

## Evidence (re-derived on copies; Exp 66 loader reused unchanged except output)

Sample: Strategy Lab Exp 66's own leg set (2,039 graded legs, 64 tickets with a model p; reproduced exactly: 2,039 used, 673 missing model p, 14 void). Price per leg = first of ask > price > ask_now (Exp 66 used only strict fill asks: 276/397 legs; I add the build-time 'price' field, which 1,024 more legs carry).

| cut | legs | games | mean model p | mean price | hit |
| --- | ---: | ---: | ---: | ---: | ---: |
| all legs with a price | 1,431 | 137 | — | — | — |
| model p **below** price | **534** (37%) | 62 | 0.785 | 0.865 | **0.891** |
| model p at/above price | 897 | 117 | 0.864 | 0.830 | **0.842** |

- Brier(model) 0.1181 vs Brier(price) 0.1117: **model − price = +0.0064, game-clustered 95% CI [+0.0023, +0.0104]** (B=2000). Excluding barred Nov 28-29: +0.0086.
- When the model disagrees with the market, the market is closer **in both directions**: the model is 10.6 pts too low where it sits under the price and 2.2 pts too high where it sits over it.
- 21 of 47 priced tickets had a **majority** of legs with model p < price (stake $27.20, P&L −$10.07, 3 wins). Worst: Nov 22 T1/T2/T3 (21–22 NFL yardage legs each, model mean 0.77–0.78 vs price 0.935, 64 of 65 legs below price). The model's own joint on T2/T3 was 0.004 against a 0.23 fill: by the model, those tickets were −98% EV. They won (+$9.72) because the market was right (125 NFL prop legs that day hit 0.968 vs model 0.779 vs price 0.936).
- Exp 66's "model Brier is no better than the ask, CI covers 0" was on 276 strict-ask legs. On the 5x larger set the model is measurably worse.

## Why it matters

1. The leg gate is not being applied to what gets placed. Either the stored p is not the p the builder gated on, or the gate was skipped (Nov 22 T1–T6 and the Oct 29 A/B/C batches are the bulk). Either way, every "beats ask" claim about placed tickets is unverified.
2. If the model is worse than the price on legs, any edge on these tickets comes from the maker's combo pricing or luck, not the model. "Every bet decision comes from OUR model" (standing orders §2) is not true on these tickets in substance.

## Reproduction

`/workspace/scratch/blindspots_2026-12-01/p4/exp66_copy.py` (Exp 66 script, output paths changed, extra fields price/ask_now/raw_p captured) writes exp66_D.pkl; analysis cells in the Pass 4 log. Price = ask.fillna(price).fillna(ask_now). Game-clustered bootstrap seed 4.

## Money at stake

All real tickets. Directly: $27.20 staked on 21 majority-below-price tickets. Indirectly: the bankroll plan assumes the model adds information over the price; on this sample it subtracts it.

## Concrete tests

1. **Model Researcher:** rerun Exp 66's Brier(model) − Brier(price) using the build-time 'price' field as a declared sensitivity, split by sport × series and by p<price vs p≥price. Report whether any segment has model Brier < price Brier with a CI excluding 0. If none: the stored model p must not be called an edge anywhere.
2. **Bet Placer / Codex Manager:** for every ticket since Nov 20, log per leg the p and ask the gate actually used at placement, and flag legs with p < ask + fee. Add a hard pre-placement assertion: refuse a ticket where any leg's calibrated p < fill ask + fee (the frozen rule), and write the refusal to the ledger. Prove it with a unit test that feeds the Nov 22 T2 leg file and expects refusal.
3. **Codex Manager:** explain the 'raw_p' field (mean 0.017 on Nov 22 T2, 0.057 on T3 vs p 0.78): if raw_p is an edge or a different quantity, document it; if it is a probability, the p pipeline is broken.

