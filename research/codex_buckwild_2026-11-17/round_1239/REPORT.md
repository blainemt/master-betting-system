# Head coach: changing the weights did not change a single forecast

R1238's 69 winning NHL sides were selected after extensive examination of the same archive, and 63 used unchanged incumbent forecasts. That is a lead, not proof. This round tests whether repeated player rungs distort the tail fit. **The player-balanced candidate produces exactly the same test predictions as R1230's row-weighted sport fit. No new edge or promotion.**

The [protocol](PREREG.md) was committed as `2a9223d19` before this fit. For each November 19–27 date and sport, the fit gives each earlier-date event/player ticker proxy equal total weight when estimating the incumbent's weight in `ask + w × (incumbent − ask)` for raw p >90%. The archive, dates and model family are **exposed**, not an untouched holdout or a new prospective OOS test. Earlier event dates do not establish that settlements were available before later quotes. The current engine is applied retrospectively; `MODEL_CAP=0.95` treats raw p as missing and falls back to the ask in applicable cells, rather than imposing a universal ceiling.

| Raw p >90%: 731 sides, 608 wins, 124 event-day proxies, 9 dates | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| Player-balanced fit | 82.23% | +0.94 pp | .12399 | .40913 |
| R1230 row-weighted sport fit | 82.23% | +0.94 pp | .12399 | .40913 |

The paired candidate-minus-ask log loss is **−.00203**, with fixed-prediction 95% event-proxy and date bootstrap intervals **[−.00316, −.00122]** and **[−.00347, −.00075]**. Candidate-minus-incumbent is **−.00057**, intervals **[−.00206, +.00071]** and **[−.00148, +.00071]**. Candidate-minus-R1230 is exactly zero. Negative favors the candidate. These descriptive intervals resample nine dates or ticker-derived proxies, omit fitting and repeated-search uncertainty, and do not establish independent significance or a generalizable advantage.

For the latest training set, 185 of 732 player proxies had multiple high-tail rows, but none of the 229 NHL rows whose incumbent differed from ask shared a player proxy with another high-tail row. NFL had no incumbent deviations, and the NBA fitted weights were zero on every test date. Thus balancing had no effect on the fitted predictions. The event and player segments are unverified proxies; correlated players, markets and games remain.

| Sport, >90% player props | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Fixed-side hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 230 / 300 | .15062 / .15062 | .47542 / .47542 | −$13.14 / $243.14 |
| NFL | 214 / 256 | .13547 / .13547 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 164 / 175 | .06155 / .06345 | .24925 / .25774 | +$8.22 / $155.78 |

| Raw p control | Wins / sides | Raw / ask Brier | Raw / ask log loss | Fixed-side hypothetical net / cost |
|---|---:|---:|---:|---:|
| 70–<80% | 2,294 / 3,061 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,384 / 2,913 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 4,678 / 5,974 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves the incumbent unchanged in these lower bands. Above 90%, one hypothetical contract per fixed side at recorded ask plus the rounded-up 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**; ask +1 cent, capped at 99 cents, with recomputed fees nets **−$8.02 / $616.02**. Changing forecasts on fixed sides cannot change returns. Recorded ask timing and depth, game and player identity, contract terms, fees, settlement and execution were not independently authenticated. These are not actual fills or realized P&L.

Market splits, nine fits, hashes, controls and uncertainty are in [results.json](results.json). Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1239/score.py`. A separate [verifier](verify.py) reconstructs the archive and uses bounded optimization; [verification](verification.json) reconciles counts, loss, costs and R1230, with maximum weight difference 5.3×10⁻⁸. It does not authenticate data custody or execution. Four early training-day files were absent; all test dates were present.

At approximately 8:57 AM Pacific, ESPN reported the first priced December 2 college freeze game, UMBC at Army, at halftime. It was not scored. R1209–1211 already scored coaching, fatigue and hot-streak proxies on 12 exposed sides from three games; these are not a verified forward alt-line holdout. No protected cohort was opened. Individual substantive critiques of every prior report and a complete settled-leg regrade were not completed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x/1000x gross payout needs a joint chance above **0.1333%/0.1000%** before costs; joint probabilities, actual fill haircut and whole-day ticket totals remain unknown. Disk free was about 28 GiB. Paper only; no bets, orders, RFQs, production changes or push.
