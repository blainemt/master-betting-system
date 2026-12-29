# Head coach: another cap is not new evidence

R1241's sport-specific ceiling beat the raw model but had worse log loss than the incumbent. More subtly, R1230's earlier-date shrink assumed that the previous day's grades were available before each new quote. A two-calendar-day training lag leaves a small apparent gain against the ask, but the difference against the current engine remains uncertain. **NOT_GO: no promotion.** This is a reused, exposed archive, not a new independent OOS edge; a two-day lag still does not prove historical grade availability.

The [protocol](PREREG.md) was committed as `9e9fe81a5` before the fit. On Nov 19–27, for each sport and date, it fits a sport-specific weight on earlier Nov 6–27 grades through two calendar days before the test date, blending the retrospective current engine toward the recorded ask only for original model p >90%. The comparison uses the same rows as R1230. The engine's `MODEL_CAP=0.95` makes raw p missing and falls back to ask in applicable cells; it is not a universal probability cap. Current parameters were applied retrospectively. Four early training-day files were missing; all test-date files were present. Event-day identifiers are ticker-derived proxies, not independently verified games. The recorded asks, depth, settlement and fills have not been independently authenticated.

| Previously exposed >90% raw player-prop sides: 608/731 wins, 9 dates | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| Lagged sport shrink | 82.22% | +0.96 pp | .12404 | .40933 |
| R1230 unlagged sport shrink | 82.23% | +0.94 pp | .12399 | .40913 |

Candidate minus ask log loss is **−.00183**, with 95% fixed-prediction event-proxy and date bootstrap intervals **[−.00287, −.00104]** and **[−.00347, −.00044]**. Candidate minus current engine is **−.00037**, intervals **[−.00183, +.00102]** and **[−.00139, +.00079]**; candidate minus R1230 is **+.00020**. Negative favors the candidate. These intervals resample only nine dates or 124 unverified event proxies, condition on fitted forecasts, and omit fit and extensive repeated-search uncertainty. They do not establish a profitable or generalizable advantage.

| Sport, raw p >90% | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 230 / 300 | .15062 / .15062 | .47542 / .47542 | −$13.14 / $243.14 |
| NFL | 214 / 256 | .13547 / .13547 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 164 / 175 | .06174 / .06345 | .25010 / .25774 | +$8.22 / $155.78 |

NBA's candidate equals ask and NFL's candidate, ask and incumbent coincide; the aggregate improvement against ask is in NHL. Sports results are exposed and selected for analysis, not separately validated.

| Raw p control | Wins / sides | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| 70–<80% | 2,294 / 3,061 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,384 / 2,913 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 4,678 / 5,974 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The lower bands retain the incumbent. The high-tail hypothetical one-contract fixed population at each recorded ask plus a rounded 7% quadratic fee costs **$608.90**, returns $608 and nets **−$0.90 (−0.15%)**; ask +1¢, capped at 99¢ with recomputed fees, nets **−$8.02 / $616.02 (−1.30%)**. Reforecasting fixed sides cannot change returns. These calculations do not prove actual fills or realized P&L.

[Results](results.json) contain sport and market splits, controls, all nine fitted weights and source hashes. `python3 -B research/codex_buckwild_2026-11-17/round_1242/score.py` reproduces them. A separate [verifier](verify.py) rebuilds source rows and solves bounded objectives independently; [verification](verification.json) reconciles high-band counts, Brier, log loss and costs, with maximum weight difference 4.2×10⁻⁷. It does not authenticate receipt time, game identity or execution.

The first priced Dec 2 college freeze game, UMBC at Army, remained in progress at approximately 9:09 AM Pacific. Its original pregame, identity, contract and final-settlement gates still apply. R1209–1211 already tested rest, hot-streak and coaching-decision proxies on only 12 exposed sides in three games: each lost to ask and none establishes the requested forward holdout. R803 is formally **WAITING** under its Dec 18 noon Pacific and existing finality, rules and overlapping-seal conditions; it was not opened or retired. No protected cohort was accessed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. A 750x/1000x payout requires joint hit probability over **0.1333%/0.1000%** before costs; a calibrated joint chance and actual fill haircut remain unknown. Disk fell from approximately 27 GB to 13 GB free during this round; our derived results are small, so no eligible bulky derived files were archived. The shared scoreboard already contained extensive uncommitted changes: the new entry was appended in the working tree, while its standalone copy is included in this round’s commit without staging others’ edits. Full individual critiques of every earlier round and a complete settled-leg regrade were not completed. Paper only; no bets, orders, RFQs, production changes or pushes.
