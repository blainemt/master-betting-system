# Head coach: the same rungs cannot create a new edge

R1234's date-weighted refit extracted essentially the same tiny apparent improvement as an earlier exposed sport fit, using 731 correlated sides. The next drill reduces the influence of games with many listed rungs by selecting one side per ticker-derived event-day. The result still fails against the ask and incumbent. It is a new analysis of old outcomes, not a new out-of-sample edge. **No model or policy is promoted.**

The [protocol](PREREG.md) was committed as `12c2b5f41` before the fit. Among previously exposed paper-trial player props, one original model probability above 90% was selected per event-day using a deterministic hash independent of outcome, price, and sport. For each November 19–27 test date, the ask-anchored log-odds correction was fitted on earlier available event-days. The nine evaluation dates had **124 sides and 105 wins**, with 124 distinct ticker-derived event-day proxies. Earlier games may not have been graded before the later quotes; the proxy is not an authenticated game identifier. This is an **exposed chronological split**, not an independent forward holdout.

| Forecast, 124 high-tail sides | Mean probability | Hit minus probability | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 92.32% | −7.64 pp | .13665 | .52198 |
| Recorded ask | 85.70% | −1.02 pp | .12918 | .42392 |
| Current engine | 86.52% | −1.84 pp | .12904 | .42255 |
| Event-sampled fitted correction | 85.62% | −0.94 pp | .13142 | .42828 |

Candidate minus ask log loss was **+0.00436**, with 95% proxy-event bootstrap interval **[−0.01204, +0.02135]**, and date-cluster interval **[−0.00875, +0.01650]**. Candidate minus incumbent was **+0.00573**, event-proxy interval **[−0.01135, +0.02349]**. Positive favors the comparator. Intervals hold the fitted predictions fixed, omit fitting and repeated-search uncertainty, and only nine dates are represented. Treating one proxy event as a game is an assumption, and neither interval proves equivalence or a market edge. All log losses clip probabilities to [.001, .999].

For one hypothetical contract per fixed selected side, ask plus a rounded 7% quadratic fee proxy costs **$107.68**, pays $105, and nets **−$2.68 (−2.49%)**. Ask +1 cent, capped at 99 cents, with fee recomputed, nets **−$3.88 on $108.88 (−3.56%)**. These are not actual trades: receipt time, depth, settlement wording, fee applicability and fills were not authenticated. Reforecasting fixed sides cannot change their returns.

| Sport / player props | Hits / sides | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 44 / 57 | .54312 / .53385 | −$5.10 / $49.10 |
| NFL | 9 / 10 | .45196 / .46120 | +$0.97 / $8.03 |
| NHL | 52 / 57 | .30928 / .30744 | +$1.45 / $50.55 |

These selected sport splits are small and exposed; individual market types and dates are in [results.json](results.json). Original model 70–<80% control: **2,294/3,061**, raw/ask Brier **.18643/.17976**, log loss **.55937/.54174**, hypothetical net **−$65.60/$2,359.60**. Original model 80–90% inclusive: **2,384/2,913**, Brier **.14917/.14478**, log loss **.47619/.46247**, hypothetical net **−$71.78/$2,455.78**. Together: **4,678/5,974**, mean raw p **79.69%**, hit **78.31%**, raw/ask log loss **.51881/.50309**, net **−$137.38/$4,815.38**. These are all sides, not the one-event sample, and overlap within events.

The requested next coaching, fatigue and hot-streak coefficient step has already been attempted on exposed NFL player-prop proxy data in R1209–1211: each later set had only **12 sides from three games** and each candidate lost to the ask. Those proxies are not a properly authenticated alt-game-line forward holdout and do not settle the requested coefficient question. An independently frozen, priced, adequately sized game-line cohort with prior-only features remains needed; this round does not manufacture one or re-run the same three games. R803 is formally **WAITING**, not scored or retired, until its original December 18 noon PT minimum and finality, settlement and applicable seal gates. The December 2 college freeze still requires finals and its independent identity, actual-start, settlement and applicable seal checks; the first scheduled tip was 8:00 AM Pacific. No protected cohort was opened.

Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1235/score.py` and `python3 -B research/codex_buckwild_2026-11-17/round_1235/verify.py`. The independent verifier reconstructs the selected keys, source and engine hashes, coefficients using the score equations, counts, proper scores, control counts and paper cost. Its maximum fitted coefficient difference was **3.6e−9**; it does not authenticate data custody or execution. The prereg was committed before fitting.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 verified maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x / 1000x gross payout requires more than **0.1333% / 0.1000%** joint hit probability before costs. A calibrated joint, actual fill haircut and full-day ticket totals remain unknown. Approximately **28 GiB** were free at the initial check, above the cleanup threshold. The individual critique of every prior round and complete settled-leg regrade were not performed; the specified priority was this scoreable analysis, with embargoes preserved. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
