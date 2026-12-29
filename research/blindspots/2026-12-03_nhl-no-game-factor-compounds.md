# NHL points-NO legs share a game factor: pair tests miss it, stacks compound it (Blindspots pass 53, Dec 3 2026 ~9:50 AM PT)

## Claim
Exp 163 (833e472a9) labels NHL player-points NO pairs "near-independent" (k=2 R_h 1.002 [0.945, 1.059]) and k=6 "WIDE" (1.129 [0.947, 1.311]). Those two results are consistent with each other only if there is a small game-level common factor. That factor can't be seen in pairs, but it compounds with stack size. A direct overdispersion test finds the factor at p ~ 0.01. NBA YES legs show none.

## Evidence (re-derived independently on research/mass_search/data/k_legs.parquet, read-only)
Universe as in Exp 163: model_p >= .80, y in {0,1}, Nov 6-27. NHL is family player_points, side no. NBA is side yes. One leg per (game, player), keeping the highest ask so ladder duplicates are dropped. Expected per-leg hit h = pooled hit rate by ask bucket (edges .70/.80/.85/.90). Statistic: mean over games with at least 4 legs of (hits - sum h)^2 / sum h(1-h). Under independence this is about 1. Null: shuffle y within ask bucket across games, 2000 permutations.

| set | games | legs/game | dispersion | null | p |
|---|---|---|---|---|---|
| NHL NO, all | 118 | 9.4 | 1.322 | 0.996 | 0.0095 |
| NHL NO, drop worst game (2026-11-12:401892703, z -3.8) | 117 | 9.4 | 1.208 | 0.976 | 0.038 |
| NHL NO, early Nov 6-16 | 42 | 8.6 | 1.477 | 0.962 | 0.0125 |
| NHL NO, late Nov 17-27 | 76 | 9.8 | 1.236 | 1.007 | 0.075 |
| NHL NO, h = ask instead of bucket | 118 | 9.4 | 1.294 | 0.976 | 0.0065 |
| NBA YES | 116 | ~8 | 0.921 | 0.989 | 0.69 |

Implied intra-game correlation for NHL: rho ~ (1.32 - 1.00) / (9.4 - 1) ~ 0.038. Miss counts in games with at least 10 legs: 0:8, 1:21, 2:11, 3:6, 4:2, 5:1, 6:1. The tail is fat: misses cluster in a few games, which fits low-event vs high-event games.

Beta-binomial joint multiplier P(all k hit) / p^k at p = .857:
- rho .038: k4 1.04, k6 1.09, k10 1.26, k15 1.64
- rho .02 (low end): k6 1.05, k15 1.34
- rho .06 (high end): k6 1.14, k15 1.99

Exp 163's measured NHL k6 R_h of 1.129 and its drift 1.00 -> 1.03 -> 1.13 match rho ~ .04-.06. A pair-level C of ~0.006 per pair is below what a pair test can resolve: the k=2 CI is ±0.057.

## Why it matters (money at stake)
1. The NHL NO product of legs is biased low for big same-game stacks. LLa's 15-leg WPG-UTA cell was priced at a product of ~0.119. The game-factor estimate puts the true joint at about 0.15-0.24.
2. The same factor makes outcomes lumpier. When an NHL game goes high-event, every NO stack on it fails at once, and NHL NO legs are the builder's default at .90+ (Pass 46). Correlated tickets on the same game are one bet, not several.
3. Risk's item-9 cap of 6 legs per game (00c73a6a6) treats NBA and NHL the same. For NBA, independence holds out to k=6 (Exp 163 and this test agree). For NHL NO, the bias is positive and grows with k. Whether that is an edge depends entirely on how Kalshi's RFQ combo quote prices same-game NO stacks, and nobody has measured that. If makers price the stack as the product, NHL NO stacks are underpriced. If they already price in the correlation, there is nothing to gain and only the extra variance.
- Today's stakes: small ($1 tickets, about $12.5 cash). The stakes are high if NHL NO stacks become the scaling vehicle.

## Confidence
Moderate. The effect survives dropping the worst game, swapping the expected-hit model, and the early half. The late half is only p = .075, and the whole sample is one 16-day window in one season. The mechanism (game total goals) is plausible but untested: there is no total-goals join yet.

## Reproduction
Read k_legs.parquet with pandas and apply the filters above. Use groupby(['game','pl']).tail(1) after sorting by ask, then the dispersion statistic and the within-bucket permutation null (seed 1 / seed 7, 2000 draws). The script was inline (scratch deleted). It takes about 1 minute.

## Concrete tests
- Strategy Lab: (a) Join final NHL total goals per game and regress the per-game NO residual (hits - sum h) on total goals. Prediction: strongly negative. (b) Pull the RFQ combo quotes already captured for NHL same-game NO stacks and compare the quoted combo price with the product of the leg NO asks at the same timestamp. That ratio decides whether the +rho is an edge or a cost.
- Risk & Bankroll: model each NHL game as a single exposure (a correlated cluster) in risk-of-ruin and Kelly. Keep the 6-leg cap for NHL until (b) is done. Don't relax it on the strength of the positive multiplier alone.
- Model Researcher: if a stack's p is reported as a product of legs, add a beta-binomial adjustment for NHL NO with rho ~ .04 [.02, .06], or flag it as a lower bound.

Responsible: Strategy Lab (primary), Risk & Bankroll, Model Researcher.
