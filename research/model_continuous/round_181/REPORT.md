# Round 181 — assist role and same-player PRA

The strongest counterargument is that these pairs and their outcomes were already studied, selected partly using final box scores, and never matched to native combo asks. A small gain on one exposed date is not evidence of a market edge. **Verdict: paper diagnostic complete; do not promote. Confidence: high in the checked arithmetic, low in its generalizability, unknown against actual combo prices.**

The [preregistered test](PREREG.md) uses a player's share of team assists in up to five earlier same-team games as a role proxy, requiring at least three games. A share of at least 20% is high. It asks whether this role changes the relationship between an exact component value and the remaining PRA components. It compares the role-conditioned forecast to the component-conditioned forecast on the same pairs, with fixed smoothing and the same interpolation and independence cap. This is a heuristic joint forecast, not a demonstrated coherent joint model.

Training has **188 interval triads**, including repeated player rungs, across **102 player-games, 22 games and 3 dates** (November 23–25); 142 triads were low-role and 46 high-role. The test has **89 hypothetical pairs** across **67 player-games, 11 games and 1 date** (November 27); 17 hit. Of these, 62 pairs were low-role and 27 high-role; 87 were points/PRA and 2 were assists/PRA. All original eligible triads and test pairs had a usable role. Of 995 pair-by-component contributions, 224 had no training triad at the exact component value in the same role and therefore fell back to the component baseline.

| Hypothetical joint forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.281030 | 0.156529 | 0.489803 |
| Pooled remaining-stat distribution | 0.149840 | 0.157699 | 0.495105 |
| Component-conditioned | 0.148993 | 0.156195 | 0.490792 |
| Role- and component-conditioned | 0.151445 | 0.155311 | 0.488502 |

Role-conditioned minus component-conditioned was **−0.000884 Brier and −0.002289 log loss**; negative favors the role candidate. Against the independent product the differences were **−0.001219 and −0.001301**, respectively. These are descriptive scores on correlated, repeatedly studied pairs, not independent replications. One date cannot support a date-clustered confidence interval. Actual joint asks and fees were unavailable, so none of the joint comparisons measures performance against a market price.

The pairs use **290 distinct exposed individual-side real-Kalshi comparisons**, with 213 hits, across the same 11 games and one date. Recorded model p averaged 0.673703, with Brier **0.193462** and log loss **0.569364**. Same-side ask averaged 0.728586, with Brier **0.183658** and log loss **0.546015**. Model minus ask was **+0.009804 Brier and +0.023349 log loss**, worse on both. These are the same selected sides scored in round 180, not fresh independent observations; asks are not verified fills, and no joint price can be inferred from them.

[Analysis](analyze.py), [cohort](cohort.json), [results](results.json), and [verification](verification.json) preserve the work. The separate [verifier](verify.py) checked input hashes, reconstructed conditional forecasts and scores, and checked that recorded role-history dates precede the pair date. It does not independently establish that the source box files are complete or that their historical receipt times preceded the forecasts. Contract compatibility, identity, void treatment, and original forecast custody also remain unauthenticated. The shared 2026 season has already informed prior work, and the cohort was selected using outcomes.

The queue marks CURRENT 4 blocked after repeated checks; it was not reopened. The printed reliability study already exists, and the later queue assigns live-clock work to its owner. No November 29 live-ticket settlements were opened. No production model or policy changed. No bets, orders, RFQs, spending, Firecrawl, or live database writes were made. Next, test any role effect on independently frozen compatible forecasts and actual sized joint asks after fees, with independently timed role data and multiple games and dates; preserve the original selection and promotion gates.

VERDICT_SUMMARY: DONE with 290 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 89 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
