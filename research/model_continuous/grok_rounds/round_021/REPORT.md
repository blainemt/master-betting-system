# Round 021 — Kalshi combo markup measured from real fills, applied to round 020's 50x–1000x bands
Paper only. Prereg: PREREG.md, committed 63c3709b4 (12:22 AM PT Dec 16) before any markup value was computed. (The prereg text says "~12:40 AM"; the commit time is the real one.) Code: run_r021.py; output: results.txt, results.json, combos_markup.csv. Inputs on disk only: data/real_kalshi_combos.jsonl (read-only) and round_020/tickets.csv. No orders, no fetches. Blaine's 50x–1000x and rollover remarks are ideas to test, not rules.

## Counterargument first
- **These markups come from Blaine's own past builds.** Most were spread across more than 3 games and were not high-alt NO stacks. Only 39 of 236 combos used 3 or fewer games, and only 3 of those had 40+ legs. Round 020's 250x–1000x stacks use 47–62 legs in 3 games, so applying the markup to them is an extrapolation from the leg-count fit.
- **The NHL-assists subgroup is thin.** It has 21 combos from only 2 dates (Dec 8 and Dec 11), so its CI is not reliable.
- **The leg asks were recorded by the placer and may be minutes stale at fill time.** 32 combos with markup below 0.5 or above 5 were dropped as data errors, as preregistered. Almost all of them were above 5, so dropping them makes the markup look smaller, which is generous to the paper edge.
- **Part of the markup is the price tick, not a spread.** Kalshi's minimum price is $0.001, so no contract pays more than 1000x before fees. 47% of fills priced above 200x sat at $0.001–$0.002. For a ticket to actually pay 1000x, the leg asks have to multiply out to about 2000x.
- Everything here is still EXPOSED (Oct 9 – Dec 14). No held-out data was scored.

## Item 1 — markup from real fills (M = fill price ex-fee / product of placement leg asks)
381 combo tickers had fills. 268 had an ask recorded on every leg, and 236 remain after dropping the data errors (35 dates, Oct 21 – Dec 12).
| group | n | geo-mean M [date-clustered 95% CI] | median (IQR) | median legs |
|---|---|---|---|---|
| all | 236 | **1.532 [1.384, 1.673]** | 1.420 (1.055–2.079) | 26 |
| all-in, including fees | 236 | 1.629 [1.470, 1.780] | 1.513 | 26 |
| 3 or fewer games | 39 | 1.266 [1.089, 1.509] | 1.114 | 14 |
| more than 3 games | 197 | 1.591 [1.436, 1.742] | 1.493 | 31 |
| has NHL assists NO | 21 (2 dates) | 1.785 [1.641, 2.333] | 1.679 | 37 |
| no NHL assists NO | 215 | 1.510 [1.345, 1.672] | 1.389 | 25 |
| under 50x | 56 | 1.149 [1.053, 1.238] | 1.038 | 18 |
| 50–200x | 73 | 1.497 [1.314, 1.651] | 1.406 | 30 |
| over 200x | 107 | 1.810 [1.552, 2.057] | 1.769 | 33 |
| 3 or fewer games and 50x+ | 18 | 1.393 [1.105, 1.849] | 1.135 | 14 |

The markup grows with the number of legs: log M = 0.143 + 0.0097 × legs, with the per-leg slope at [0.0054, 0.0144]. The fitted M is 1.27 at 10 legs, 1.54 at 30, 1.87 at 50 and 2.06 at 60. Fitted against the implied multiple instead, M is 1.35 at 50x, 1.46 at 100x, 1.63 at 250x, 1.77 at 500x and 1.92 at 1000x. The round 015 reference of about 1.17 for OT736F sits at the low end, which fits a short, stacked ticket.

## Item 2 — round 020 bands after markup (R = hit/implied; R_adj = R / M from the leg-count fit; CI from both bootstraps combined)
| build | band | legs | R [CI] | M | **R_adj [CI]** | R_adj using pooled M | verdict |
|---|---|---|---|---|---|---|---|
| SA | 50x | 33.7 | 1.124 [0.717, 1.654] | 1.60 | 0.703 [0.445, 1.044] | 0.734 | INCONCLUSIVE |
| SA | 100x | 39.5 | 1.175 [0.732, 1.683] | 1.69 | 0.694 [0.424, 1.019] | 0.767 | INCONCLUSIVE |
| SA | 250x | 47.4 | 1.395 [0.704, 2.176] | 1.83 | 0.764 [0.382, 1.220] | 0.910 | INCONCLUSIVE |
| SA | 500x | 52.6 | 2.324 [0.804, 4.245] | 1.92 | 1.209 [0.407, 2.253] | 1.517 | INCONCLUSIVE |
| SA | 1000x | 56.9 | 1.700 [0.000, 4.207] | 2.00 | 0.848 [0.000, 2.151] | 1.109 | INCONCLUSIVE |
| SM1 (with assists) | 50x | 34.8 | 1.906 [1.068, 3.299] | 1.62 | 1.179 [0.649, 2.064] | 1.244 | INCONCLUSIVE |
| SM1 | 100x | 41.2 | 1.564 [1.055, 2.185] | 1.72 | 0.909 [0.603, 1.301] | 1.021 | INCONCLUSIVE |
| SM1 | 250x | 49.9 | 2.199 [1.228, 3.301] | 1.87 | 1.175 [0.642, 1.835] | 1.435 | INCONCLUSIVE |
| SM1 | 500x | 56.2 | 2.715 [1.141, 4.447] | 1.99 | 1.365 [0.562, 2.269] | 1.772 | INCONCLUSIVE |
| SM1 | 1000x | 62.3 | 3.947 [1.168, 7.322] | 2.11 | 1.870 [0.530, 3.575] | 2.576 | INCONCLUSIVE |
| SX | 250x / 500x / 1000x | 49–61 | 1.78 / 2.87 / 3.25 | 1.85–2.09 | 0.961 / 1.455 / 1.554 (lower bounds 0.53 / 0.67 / 0.61) | | INCONCLUSIVE |
| SL2 (low rungs) | 50x / 100x / 250x / 1000x | 33–58 | 0.71 / 0.75 / 0.91 / 0 | | 0.444 [0.297, 0.614] / 0.445 [0.242, 0.684] / 0.505 [0.230, 0.850] / 0 | | **DEAD** |
SL2 at 500x is INCONCLUSIVE, at 0.571 [0.208, 1.020]. Using the NHL-assists subgroup M for SM1 gives 1.07 / 0.88 / 1.23 / 1.52 / 2.21 across the five bands, again with every CI including 1.0.

## Verdict
- **SM1's paper edge does not survive markup.** Before markup, every SM1 band had a CI lower bound above 1. After markup, none of the 15 SA/SM1/SX cells has a lower bound above 1, so every one is INCONCLUSIVE. No cell is clearly dead either.
- **What failed at 50x and 100x was the price, not the legs.** For high-alt-only stacks (SA), markup pushes the point estimate to about 0.70. Those legs hit a little above their asks, but a 34–40 leg combo is marked up about 1.6–1.7x, which is more than the stacking edge.
- **At 250x–1000x the points stay above 1 but rest on few hits.** SM1 is at 1.18 / 1.37 / 1.87 and SX at 0.96 / 1.46 / 1.55. Those edges come from 7–23 slates with a hit, and the markup at 50–62 legs is extrapolated. Break-even markup: SM1 1000x carries a markup up to 3.95 at its point estimate but only 1.17 at its CI lower bound. SA 500x carries up to 2.32 at its point.
- **The low rungs are the failing legs, and after markup they are dead.** SL2 hits at 0.44–0.51 of the real price at 50x–250x. Low-rung NO legs (NBA points ≤15, threes 1+–2+, NHL points 1+) are a selection failure to remove from big tickets.
- **NHL assists NO are not the problem.** Their combos show a somewhat higher markup (1.79), but that comes from 2 dates and 37-leg tickets, about what the leg-count fit predicts.

## What would make a big ticket pay
Fewer legs for the same multiple, because the markup grows about 1% per leg. That means legs with lower asks, around .80–.88, instead of piling on .95+ legs. Kalshi's $0.001 floor caps the payout at 1000x, so a ticket meant to pay 1000x needs an ask product near 2000x. Round 020's 1000x band was really about 500x after markup.

## Item 3 — Dec 15 held-out
Not scored. The round_017 quotes end at the Dec 14 PT slate. forward_tracker has 5 rows with Dec 15 tickers, and there is no settled Dec 15 pool on disk. The only Dec 15 results on disk are the legs of Blaine's 5 real combos, which are a selected set without placement asks. Nothing was fetched.

## Ticket building
No live change from an exposed result. Candidates for the frozen Dec 15–21 held-out: (1) no low-rung NO legs at any band; (2) judge every band at R / M(legs), never at the raw ask product; (3) for a band target b, aim for an ask product of about M × b; (4) favor fewer, lower-ask legs over many .95+ legs. Promotions: 0.

VERDICT_SUMMARY: combo markup measured from 236 real fills (placer leg asks): geo-mean 1.532 [1.384, 1.673] (all-in 1.629), rising about 1%/leg (fit M 1.60 at 34 legs, 2.0 at 57, 2.1 at 62; 3 or fewer games 1.27 [1.09, 1.51]; assists combos 1.79, 2 dates only); after markup no round 020 cell has a CI lower bound above 1: SA 50x 0.70 [0.45, 1.04], 250x 0.76 [0.38, 1.22], 500x 1.21 [0.41, 2.25], 1000x 0.85 [0, 2.15]; SM1 250x 1.18 [0.64, 1.84], 500x 1.37 [0.56, 2.27], 1000x 1.87 [0.53, 3.58], all INCONCLUSIVE; low rungs DEAD after markup (SL2 50–250x 0.44–0.51, CI upper < 1); $0.001 tick caps payout at 1000x, so 1000x needs an ask product near 2000x; Dec 15 not scoreable from disk; no ticket change; confidence: moderate on markup size and low rungs, low on big-band edges
