# Head coach: a better tail forecast still loses to the price

Round 164's pooled isotonic fit discarded market-price information and worsened the 70–90% band. This round tests a regularized, signed, price-anchored log-odds correction on the same exposed dates. It improves raw tail forecasts but loses to the ask and the current engine; the small selected paper set also loses. **NOT_GO for promotion; confidence low** because the sample has already been searched and contains only three test dates.

The [protocol](PREREG.md) was committed locally as `a76555714` before fitting. It trains on November 21–24 and scores November 25–27 using the same paper-trial binary player-prop grade files and inclusion rules as R164. All dates have been exposed: this is a chronological evaluation, **not an independent held-out or forward test**, and contributes zero new independent legs. The separately cited 103-side/1,012-side warning was not reconstructed here: other research identifies it as an all-market, single-slate aggregate, not established as player-only. No November 29 grades or embargoed cohorts were opened.

Training had **381 sides, 318 hits, 53 ticker-derived event-day keys and four dates**. The correction is `expit(logit(ask) − 0.02152 + 0.12182 × (logit(raw) − logit(ask)))` for original raw p >90%, with logit inputs clipped to [.001,.999]; it leaves p ≤90% unchanged. Optimization converged (gradient norm 2.5e−7), with an independently fitted solution matching within 1e−5. It can jump at 90% and is not a coherent whole-ladder or joint model. The incumbent uses current engine parameters retrospectively, without verified historical forecast custody. Its `MODEL_CAP=0.95` treats high raw probabilities as missing in applicable cells, with an ask fallback; it is not a universal cap.

| November 25–27 fixed cohort | Sides / event-day keys | Hits | Mean raw / candidate / ask | Brier raw / candidate / ask / incumbent | Log loss raw / candidate / ask / incumbent |
|---|---:|---:|---|---|---|
| Raw >90% | 215 / 47 | 178 | 92.78% / 86.08% / 84.35% | .15792 / .12712 / .11959 / .11910 | .72179 / .41367 / .39573 / .39269 |
| 70–<80% | 1,175 / 49 | 877 | 75.10% / 75.10% / 76.17% | .18821 / .18821 / .17887 / .17925 | .56343 / .56343 / .53942 / .54021 |
| 80–90% inclusive | 1,097 / 49 | 915 | 84.51% / 84.51% / 83.39% | .13856 / .13856 / .13238 / .13264 | .45024 / .45024 / .43126 / .43182 |
| Combined 70–90% | 2,272 / 49 | 1,792 | 79.65% / 79.65% / 79.66% | .16424 / .16424 / .15642 / .15675 | .50878 / .50878 / .48719 / .48787 |

Tail hit rate was **82.79%**, or **−3.29 percentage points against candidate** and **−9.98 pp against raw**. Candidate minus ask log loss is **+0.01794**, event-key bootstrap 95% interval **[−0.00195, +0.05243]**, two-sided centered-bootstrap p **0.2444**, local BH q **0.2444**. Candidate minus incumbent is **+0.02098 [ +0.00162, +0.05558 ]**, p **0.0040**, local q **0.0080**. Positive means the candidate is worse. This BH family has two predeclared comparisons; it does not correct for earlier searching. Event-day keys are unverified game proxies; correlated strikes and sides share games, fixed-fit intervals omit training uncertainty, and three dates cannot establish a robust time split. Log loss clips to [.001,.999]; raw scores differ from studies using 1e−6 clipping. None of these statistics validates an edge.

## Paper economics at recorded asks

The fixed high-tail population costs **$183.89** including rounded per-contract 7% quadratic fee proxy and hypothetically loses **$5.89 (−3.20%)**. Forecast changes alone cannot change this population's P&L. The preregistered candidate screen selects **12 sides in five event-day keys / three dates, 8 hits**, costing **$9.50** and losing **$1.50 (−15.79%)**; event-key bootstrap 95% ROI interval **[−45.26%, +26.78%]**. The same selection at ask +1¢ with recalculated fees costs **$9.60**, loses **$1.60 (−16.67%)**, with zero rows excluded. These are hypothetical one-contract calculations, not verified fills; quote time, depth, game identity, exact settlement and actual fees were not independently authenticated.

| High-tail fixed player-prop sides | Sides / hits | Candidate / ask log loss | Candidate hit − p | Paper net / cost at ask + fee |
|---|---:|---:|---:|---:|
| NBA | 100 / 77 | .47356 / .43214 | −7.82 pp | −$6.12 / $83.12 |
| NFL | 42 / 32 | .57186 / .57162 | −8.61 pp | −$3.70 / $35.70 |
| NHL | 73 / 69 | .24062 / .24467 | +5.98 pp | +$3.93 / $65.07 |

Sport and individual prop-type breakdowns are in [results.json](results.json). They are correlated and descriptive, not separate discoveries. [score.py](score.py) reproduces the results and records hashes; [verify.py](verify.py) independently fits the objective using Nelder–Mead and checks counts, scores, selection and dollar arithmetic. It does not authenticate source custody or execution.

## Coaching, fatigue and streaks

[Main rounds 1209–1211](../../../round_1209/REPORT.md) already scored rest, team-streak and coaching-decision proxies on a later sample of 12 sides in three games. [Playbook claims R164](../../playbook_claims/round_164/REPORT.md) additionally fit joint rest/form coefficients on an exposed NFL alt-total split and scored 130 sides from four later games; its candidate log loss **.63547** trailed the ask **.58229**, with an interval spanning zero against its control. Those reports are exposed proxy analyses, not a fresh, authenticated forward holdout for actual coaching, player fatigue or hot-hand coefficients. No new distinct qualifying forward cohort was identified or scored in this round; repeating those rows would not create more evidence.

R803 is formally **WAITING** for its existing Dec 18 noon Pacific minimum and its finality, venue-rule and applicable seal gates; it was neither scored nor retired. The Dec 2 college freeze awaits its finals after the 8:00 AM Pacific first tip and must pass its original identity and seal gates. Next drill: score a newly settled, seal-disjoint, timestamp-authenticated native-ask cohort; fit no production coefficients on these exposed results.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Fair gross break-even joint probabilities are 0.1333% at 750x and 0.1000% at 1000x before costs; calibrated joint probability and actual fill haircut remain unknown. No maker fill or adverse-selection simulation was conducted. No model was promoted. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push. The comprehensive individual critique of every prior report was not completed.
