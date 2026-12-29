# FBQ-822 v2 supplemental F3 real-Kalshi K-rung audit (NB2, C10 SELL-chain)

**Verdict: BUM_CANDIDATE_LOSES_TO_KALSHI_MIDPOINT.** BUM candidate significantly loses to the real Kalshi midpoint (date-cluster CI below zero).

Panel: 16,868 tradeable sides (YES=8,330, NO=8,538) from 9,162 contracts, 2,375 games, 184 ET dates (2026-03-25 to 2026-09-27); real pre-tip bid/ask spread <=5c, ask 35-70c, DNP excluded, box-consistent results. Side is not chosen from the outcome. NB2 alpha_K=0.00133193.

## Probability scores vs real Kalshi midpoint (gain = score(market) - score(model))

| model | metric | n | mean gain | date cluster CI | gid cluster CI | q (BH, date) | p (Holm, date) |
|---|---|---|---|---|---|---|---|
| base | brier | 16868 | -0.027361 | [-0.031419, -0.023213] | [-0.031430, -0.022873] | 1.000 | 1.000 |
| base | logloss | 16868 | -0.076054 | [-0.089184, -0.063418] | [-0.088586, -0.064181] | 1.000 | 1.000 |
| zone_proxy | brier | 16868 | -0.041164 | [-0.046748, -0.035879] | [-0.046494, -0.035922] | 1.000 | 1.000 |
| zone_proxy | logloss | 16868 | -0.120588 | [-0.138321, -0.103145] | [-0.138087, -0.104762] | 1.000 | 1.000 |
| bum | brier | 16868 | -0.027363 | [-0.031266, -0.023329] | [-0.031661, -0.023604] | 1.000 | 1.000 |
| bum | logloss | 16868 | -0.076070 | [-0.089760, -0.062692] | [-0.088596, -0.063580] | 1.000 | 1.000 |

## Exploratory fee-adjusted taker ROI (real ask, exact ceil fee)

- Buy every side in the 35-70c band: n=16,868, stake=$9,159.59, P/L=$-472.59, ROI=-5.16%.
- base rule (`p_model > ask + fee`): n=7,152, hit=49.54%, mean ask=51.87c, stake=$3,853.12, P/L=$-310.12, ROI=-8.05%.
- zone_proxy rule (`p_model > ask + fee`): n=7,531, hit=50.52%, mean ask=52.13c, stake=$4,076.81, P/L=$-271.81, ROI=-6.67%.
- bum rule (`p_model > ask + fee`): n=7,142, hit=49.44%, mean ask=51.86c, stake=$3,846.91, P/L=$-315.91, ROI=-8.21%.

## Tail check: 85%+ priced K legs by prior-only umpire terciles

### BUM Raw (primary)

- Definition: side rows with real ask in [0.85, 0.99]; prior-only 2023-2025 pooled BUM Raw (shrunk) terciles; n=10,989, games=2,301, ET dates=184, overall bust rate=10.00%.
- all: high: n=3834, bust=10.33%, ask=91.52c, low: n=3563, bust=9.63%, ask=91.46c, mid: n=3592, bust=10.02%, ask=91.54c; high-low success diff=-0.0070 (95% CI [-0.0232, +0.0084], p=0.805).
- yes: high: n=1229, bust=10.82%, ask=90.18c, low: n=1135, bust=10.40%, ask=90.30c, mid: n=1142, bust=11.38%, ask=90.38c; high-low success diff=-0.0043 (95% CI [-0.0321, +0.0229], p=0.626).
- no: high: n=2605, bust=10.10%, ask=92.15c, low: n=2428, bust=9.27%, ask=92.01c, mid: n=2450, bust=9.39%, ask=92.09c; high-low success diff=-0.0083 (95% CI [-0.0265, +0.0120], p=0.780).
- Extreme total legs: not testable: no MLB total/total-alt market lines or outcomes in local permitted data.
### r_oz (continuity)

- Definition: side rows with real ask in [0.85, 0.99]; prior-only 2023-2025 r_oz terciles (continuity with FBQ-529 analogue); n=10,989, games=2,301, ET dates=184, overall bust rate=10.00%.
- all: high: n=3163, bust=9.39%, ask=91.49c, low: n=4312, bust=10.02%, ask=91.55c, mid: n=3514, bust=10.53%, ask=91.48c; high-low success diff=+0.0063 (95% CI [-0.0094, +0.0217], p=0.214).
- yes: high: n=1032, bust=10.27%, ask=90.44c, low: n=1363, bust=10.71%, ask=90.21c, mid: n=1111, bust=11.61%, ask=90.25c; high-low success diff=+0.0044 (95% CI [-0.0187, +0.0277], p=0.380).
- no: high: n=2131, bust=8.96%, ask=92.01c, low: n=2949, bust=9.70%, ask=92.17c, mid: n=2403, bust=10.03%, ask=92.05c; high-low success diff=+0.0074 (95% CI [-0.0145, +0.0283], p=0.271).
- Extreme total legs: not testable: no MLB total/total-alt market lines or outcomes in local permitted data.

## Limitations

- F1/F2 real-vig consensus_main prices are absent; this is F3-only supplemental evidence.
- NB2 tails of saved prior-only count means are exploratory proxy probabilities, not a validated alt-line distribution.
- 2026 takes may include pitches later overturned by ABS challenge (no local challenge records).
- No maker-ROI claim is made; no maker fill simulation is possible on 0 MLB shadow rows.
