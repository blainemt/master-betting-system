# Head coach: three games do not prove a coaching edge

R1210 scored a recent-form coefficient but had only three later games and lost to the ask. R1209's rest proxy and R1208's tail cap also lost to the ask. R201 measured fourth-down tendencies but its cross-validation could train on future games. This round uses the same already-exposed sides with a strictly earlier fit; it still loses to the ask and is far too small to settle whether coaching matters. **No model or policy is promoted.**

The [protocol](PREREG.md) was committed as `2aa3c5c8f` before this fit. It reuses R201's selected NFL player-prop sides and team-level historical fraction of runs/passes among fourth-down decisions at the opponent's 34–35. This is a coaching-decision proxy, not verified coach identity, current coach continuity, or a causal coaching effect. Prior games strictly precede the game date; original feature receipt and exact quote times, available size, venue settlement and individual fills were not independently authenticated. The player props do not directly measure team totals, and the entire dataset, including all test outcomes, was already exposed. This is a later-date split, **not an independent held-out or new prospective OOS test**.

Training through November 22 contained **82 sides, 12 games, 2 dates and 81 hits**. The fitted log-odds intercept was **+0.80164** and the team-tendency coefficient **−0.10923**, with the raw model logit as offset and strong L2 regularization. The control fits the same offset and penalty with only an intercept. The one training miss and ticket selection make the fitted intercept particularly fragile.

| Nov 25–27: 12 sides, 3 games, 3 dates, 7 hits | Mean p | Brier | Log loss | Hit minus p |
|---|---:|---:|---:|---:|
| Raw model | 88.78% | .32551 | .95129 | −30.45 pp |
| Recorded ask | 80.58% | .26381 | .72552 | −22.25 pp |
| Intercept-only control | 94.60% | .36865 | 1.22368 | −36.27 pp |
| Coaching-decision proxy | 94.64% | .36889 | 1.22472 | −36.31 pp |

Candidate minus ask log loss is **+0.49921**, game-cluster percentile 95% interval **[+0.08180, +1.23573]**; candidate minus control is **+0.00105 [−0.00192, +0.00369]**. Candidate minus ask Brier is **+0.10508 [+0.03006, +0.24857]**, and minus control **+0.00024 [−0.00021, +0.00082]**. Date and game intervals coincide because each test date contains one game. Fixed-prediction resampling over only three clusters, exposed outcomes, repeated tests and shared players make these descriptive; they do not establish significance or rule out a useful coaching feature.

In the raw-model 70–<80% bucket, **0/1** hit, raw/ask/candidate log loss **1.47388/1.38629/2.16464**; 80–<90%, **3/5**, **.95206/.73111/1.19870**. Combined 70–<90%: **3/6**, mean raw/ask/candidate p **85.51%/79.17%/92.96%**, Brier **.36967/.31245/.43027**. At 90%+ **4/6** hit; raw/ask/candidate log loss **.86355/.61072/1.08976**. These tiny buckets are descriptive.

Buying one hypothetical contract per fixed side at recorded ask plus the rounded 7% fee proxy yields **−$2.86 on $9.86 (−29.01%)**; adding one cent to each ask and recomputing the fee gives **−$2.96 on $9.96 (−29.72%)**. These are neither actual fills nor realized P&L; changing the probability of a fixed selection cannot change its return. By market, receiving yards were **5/9**, raw/ask/candidate log loss **1.00250/.71938/1.30563**, hypothetical **−$2.39/$7.39**; rushing yards **2/3**, **.79766/.74392/.98202**, **−$0.47/$2.47**; receptions had no later sides.

R803 remains formally **WAITING** on its unchanged December 18 noon PT minimum and all finality, venue-rule and overlapping-seal gates, as reported in R1110/R1210. It was not opened, scored or retired. The December 2 college freeze awaits finals after the first tip at 8:00 AM Pacific, as well as its own identity and applicable seal gates. No new economic cohort was opened. An actual coaching test needs authenticated coaching continuity, decisions and prequote features, plus a separately frozen, adequately sized priced cohort.

The [results](results.json) contain input hashes, coefficients, bucket and market metrics and paired cluster intervals. `python3 -B research/codex_buckwild_2026-11-17/round_1211/verify.py` independently reconstructed all 94 source joins and prior-decision histories, solved the score equations, and checked forecast losses and paper dollars. It does not establish timestamp, settlement or execution authenticity. The requested individual critique of every prior round and full consolidation were not completed; the priority order called for a scoreable test and prohibits opening embargoed sets.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x/1000x gross payout needs joint probability above **0.1333%/0.1000%** before costs; actual fill haircut, full-day ticket totals and calibrated joint remain unknown. Approximately **29 GiB** was free at the disk check; no archival was needed. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
