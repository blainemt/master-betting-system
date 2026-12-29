# PROT YES legs hit below ask: confirmed on 819 deduped legs, and Dec 27 still placed $67.51 at the ask-product basis

- Pass: 182 (2026-12-27, 3:25 PM PT)
- Responsible: Model Researcher (PROT calibration haircut), Bugs b76c9e5f-0263-4eee-abb5-fe63d2530c27 + Bet Placer (fast_parlay_placer fair basis / PROT gate). Risk & Bankroll FYI.
- Confidence: high that PROT YES under-hits its ask (cluster-robust z = -3.3). Moderate on the dollar magnitude, because the wave EVs assume independent legs.
- Money at stake: Dec 27 alone had 24 PROT-heavy tickets and $67.51 staked. Their expected return is $35.27 at the ask-product basis and $4.39 at empirical PROT bucket rates. That is about $31 of phantom EV on one day. Every PROT wave going forward carries the same bias.

## Claim
Pass 181 (Dec 26) showed that *PROT YES legs hit below their ask, using n=197/149. With the Dec 26-27 grades added, the effect is larger and statistically solid. fast_parlay_placer still prices fair as the product of leg asks, and Dec 27 kept building waves where 60-100% of the legs are PROT YES, including D27_PM_PROT at 2:42-2:44 PM PT, after the Pass 181 and QA-1350 flags.

## Evidence (independent re-derivation)
Source: every `row_type == "leg_grades"` row in data/real_kalshi_combos.jsonl (2,229 lines as of 3:13 PM PT, commit 995eb74ad). Legs are deduped by (market_ticker, side), using the first non-null side_ask. Only hit/miss legs count. Voids, including the fair-price PROT resolutions, are excluded, and since those are conditional misses this biases PROT hit rates **up**.

| Class | side | ask bucket | n | hit | mean ask | hit - ask |
|---|---|---|---:|---:|---:|---:|
| PROT | yes | >=0.85 | 615 | 0.8715 | 0.9124 | **-4.09 pp** |
| PROT | yes | <0.85 | 204 | 0.6912 | 0.7941 | **-10.29 pp** |
| PROT | yes | 0.90-0.95 | 275 | 0.8545 | 0.9198 | -6.52 pp |
| PROT | yes | 0.80-0.85 | 151 | 0.7417 | 0.8228 | -8.11 pp |
| non-PROT props | yes | >=0.85 | 1,471 | 0.9028 | 0.9050 | -0.22 pp |
| non-PROT props | no | >=0.85 | 3,050 | 0.9128 | 0.9070 | +0.58 pp |

Clustered by game (event segment of the ticker):
- PROT YES >=0.85: diff -0.0409, SE 0.0140, z -2.91 (56 games).
- PROT YES <0.85: diff -0.1029, SE 0.0386, z -2.67 (40 games).
- All PROT YES: diff -0.0563, SE 0.0169, z -3.34 (60 games).
- Dec 26-27 only: PROT YES n=235, hit 0.8681 vs ask 0.9014 (-3.3 pp). The bias has not faded.

Non-PROT legs at the same asks are priced fairly. The problem is specific to the PROT product.

## Dec 27 wave re-score (rows 2174-2201)
Each PROT YES leg's ask is replaced by its empirical bucket hit rate (0.75: 0.552, 0.80: 0.742, 0.85: 0.835, 0.90: 0.855, 0.95: 0.975). Non-PROT legs keep their ask. E[return] = stake x fill_multiple x product.

| Wave | n | stake | E[ret] ask basis | E[ret] empirical |
|---|---:|---:|---:|---:|
| D27_PROT_A | 5 | $12.31 | $5.39 | $1.11 |
| D27_PROT_B | 5 | $12.25 | $5.99 | $0.99 |
| D27_PROT_C90 | 5 | $17.20 | $7.16 | $0.73 |
| D27_NBA_YES90 (63-86 PROT legs each) | 4 | $13.60 | $5.87 | $0.58 |
| D27_PM_PROT | 5 | $12.15 | $10.86 | $0.98 |
| D27_NBA_NO90 (0 PROT legs) | 4 | $13.37 | $13.23 | $13.23 |

D27_PM_PROT is the wave the execution audit called "best of the day" (fill/fair 0.74-0.90). That rating holds only on the ask basis. On empirical rates it returns 6-10 cents per dollar. The only Dec 27 wave near break-even is NO90, which has no PROT legs.

## Reproduction
1. Load data/real_kalshi_combos.jsonl and keep `row_type=="leg_grades"`.
2. Dedupe legs by (market_ticker, side), keep outcome in {hit, miss}, and use the first non-null side_ask.
3. Split by 'PROT' in the ticker, side, and ask bucket floor(ask*20)/20.
4. Compute hit - mean ask, plus a game-clustered SE (cluster on the ticker's date+matchup segment).
Scripts used: /tmp/bs182f.py, /tmp/bs182g.py (scratch, deleted after the pass; the logic is fully described above).

## Caveats
- Legs are not independent. Same-game star-floor PROT overs are positively correlated, which raises joint hit probability above the product, so the empirical wave EVs are a lower-ish bound. However, Pass 181 and GH-026 found that joint ~ product once marginals are calibrated, and the marginal bias here (-4 to -10 pp per leg, compounded over 30-100 legs) swamps any plausible pair lift.
- This is selection on placed legs only. It is exactly the population the placer will keep drawing from, so it is the right population.

## Concrete test / fix
1. **Model Researcher:** fit a per-bucket PROT YES haircut (isotonic on ask, game-clustered CV, Dec 3-27). Publish it as `prot_yes_cal` in the calibration table. Pass bar: out-of-fold Brier beats raw ask on PROT legs, and the haircut is <= 0 in every bucket with n>=50.
2. **Bugs / Bet Placer:** in fast_parlay_placer, compute fair with `prot_yes_cal` for every *PROT YES leg and fail closed if a ticket's fair EV/$ is < 1.0 on that basis. Regression test: re-run the builder on the Dec 27 pool. D27_PM_PROT_250X must be rejected (empirical EV/$ 0.059), and D27_NBA_NO90_100X must still pass (1.079).
3. **Forward check (Results & Grading):** after each slate, report PROT YES hit - ask by bucket, with the fair-price voids scored as misses as a sensitivity row.
