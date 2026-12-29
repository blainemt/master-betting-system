# Head coach: score the feature, but do not mistake three games for an edge

R1209 finally scored a short-rest proxy, but its later sample was only three games and its fitted models lost to the ask. R1208's pooled cap also lost to the ask and incumbent. This round scores a separate recent-form coefficient; it does not fix the sample-size or exposure problem. The candidate again loses to the ask and raw forecast. **No model or policy is promoted.**

The [protocol](PREREG.md) was committed as `d33023a84` before fitting and scoring. It uses the previously published R199 settled NFL player-prop ticket sides, with a prior-only numeric-threshold streak proxy. For each side the feature counts how often the player reached the ticker's final integer in their previous three team games and reverses its sign for NO. It is a feature proxy, not verified venue settlement wording. Thirteen of 94 sides lacked a unique player record in all three games and were excluded; the remaining **81** have prior game dates and team/player matches checked. The data, dates and outcomes are **already exposed**: this is a later-date comparison, not an untouched holdout or new independent forward evidence. Historical stat availability at the original quote time, individual fills, exact quote timing and size were not independently authenticated.

The chronological fit used **69 sides, 12 games, two dates and 68 wins** through November 22. It estimated an intercept of **0.56295** and streak coefficient **+0.47189** on the log-odds scale, with fixed raw-model logit and strong L2 shrinkage. The intercept-only control was fitted identically. Almost all training outcomes were wins, all feature values in both splits were positive, and ticket selection and shared games limit interpretation of the coefficient.

| Nov 25–27: 12 sides, 3 games, 3 dates, 7 hits | Mean probability | Brier | Log loss | Hit minus p |
|---|---:|---:|---:|---:|
| Raw model | 88.78% | .32551 | .95129 | −30.45 pp |
| Recorded ask | 80.58% | .26381 | .72552 | −22.25 pp |
| Intercept-only control | 94.18% | .36522 | 1.19449 | −35.84 pp |
| Streak candidate | 94.80% | .36853 | 1.23724 | −36.46 pp |

Candidate minus ask log loss is **+0.51173**, with game-clustered 95% percentile interval **[+0.05978, +1.31990]**. Candidate minus intercept-only is **+0.04275**, interval **[−0.00995, +0.14274]**. Date-cluster intervals coincide because there is one game on each date. These resample fixed predictions and just three clusters, so they are descriptive and do not establish generalizable significance or the absence of a useful streak effect.

For raw model 70–<80%, **0/1** hit; raw/ask/streak log loss **1.47388/1.38629/2.06904**. For 80–<90%, **3/5** hit; raw/ask/streak **.95206/.73111/1.22895**. Combined 70–<90%: **3/6**, mean raw/ask/streak p **85.51%/79.17%/92.79%**, with Brier **.36967/.31245/.42880**. For 90%+, **4/6** hit; raw/ask/streak log loss **.86355/.61072/1.10552**. These tiny, correlated buckets are descriptive.

Hypothetically buying one contract per fixed side at its recorded ask plus the rounded 7% fee proxy gives **−$2.86 on $9.86, −29.01%**; adding one cent to the ask gives **−$2.96 on $9.96, −29.72%**. No fills were verified, and recalibrating probabilities on a fixed selection cannot change its P&L. Receiving yards were **5/9**, raw/ask/streak log loss **1.00250/.71938/1.32905**, hypothetical **−$2.39/$7.39**. Rushing yards were **2/3**, **.79766/.74392/.96181**, **−$0.47/$2.47**. Receptions had no later observations.

R803 remains formally **WAITING** on its unchanged December 18 noon PT minimum and all finality, venue-rule and overlapping-seal gates, as reported in R1110/R1209. It was neither opened nor scored. The Dec 2 college freeze still awaits finals; first tip is 8:00 AM Pacific. The remaining coaching coefficient has not been measured by this study.

The [results](results.json) include data and protocol hashes, all bucket and market scores, optimizer gradients and clustered intervals. `python3 -B research/codex_buckwild_2026-11-17/round_1210/verify.py` independently rebuilt the joins and solved the score equations, and reconciled the test losses and hypothetical dollars. It does not authenticate historical quotes, player availability, contract rules or fills. The requested individual critique of every prior round and full consolidation were not completed; the current instruction prioritizes a scoreable test and protects embargoed data.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x/1000x gross payout needs joint probability above **0.1333%/0.1000%** before costs; actual fill haircut and calibrated joint remain unknown. About **16 GiB** was free at the last check; this round has no bulky derived output to compress, and other workers' files were left alone. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
