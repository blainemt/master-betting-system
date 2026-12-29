# Head coach: hurdle arithmetic did not make the economic test trustworthy

Round 144 showed what one-sided prices must overcome, but left the frozen protocols' inference assumption untested. This drill checks it and finds a real statistical failure in a simple break-even example. Do not certify an edge from the original sign-flip p-value merely because the contracts have settled. Next, complete the cohorts' original outcome-free terminality and rule checks after the embargo, then get an independently reviewed valid prospective inference plan; keep any one-date grade descriptive.

**Verdict: NOT_GO for treating the specified sign-flip procedure as automatically valid for a zero-mean binary-profit null; NEEDS_FORWARD_DATA for C1.8 and economic performance. No model promotion.** At 90¢, a nominal 5% two-sided test rejects **14.8028%** of the time even though the true expected profit is exactly zero. At 50¢ it rejects **7.1435%**. These are exact synthetic operating characteristics, not measured market mispricing. There is no real economic effect estimate or CI this round. Confidence is high in the finite enumerations; how much the finding affects the actual cohorts or any multi-date extension is unknown.

## Why the null fails

The plan and coaching board were committed as `ef0f130f4` before the calculation. For each of 20 independent hypothetical games, buy a contract at a fixed price and charge the preregistered unrounded fee `0.07 × ask × (1 − ask)`. The win probability is chosen to equal ask plus fee, making expected net profit exactly zero. Profits are nevertheless asymmetric, so randomly changing signs does not generally produce the correct null distribution.

| Synthetic ask | Fee | Break-even chance | False rejection, nominal 5% | Positive / negative tail | Excess over nominal |
|---|---:|---:|---:|---:|---:|
| 50¢ | 1.7500¢ | 51.7500% | 7.1435% | 2.9781% / 4.1653% | +2.1435 pp |
| 90¢ | 0.6300¢ | 90.6300% | 14.8028% | 13.9778% / 0.8250% | +9.8028 pp |
| 51¢ (+1¢ stress) | 1.7493¢ | 52.7493% | 7.0552% | 3.6307% / 3.4245% | +2.0552 pp |
| 91¢ (+1¢ stress) | 0.5733¢ | 91.5733% | 17.6858% | 17.1940% / 0.4918% | +12.6858 pp |

The +1¢ cases recalculate the fee and the break-even null probability; they are separate synthetic sensitivity designs, not actual slippage or a real-price ROI. For 90¢, all 20 winning has probability 13.9778% under the no-edge null, yet the exact two-sided sign-flip p-value for that outcome is 2/2²⁰ ≈ 0.000001907. This does not validate an alternative estimator, measure real fill probability, or imply that every use of a sign-flip test fails.

[Code](signflip_check.py) enumerates every win count and all conditional sign assignments using integer magnitudes, then averages over the exact binomial null with rational arithmetic. A distinct dynamic-convolution calculation agrees with the combinatorial sign count for every outcome count; it shares the same fixed assumptions and is not an independent real sample. [Results](signflip_results.json) preserve the exact fractions. There are **two primary synthetic scenarios**, two stress sensitivities, **zero settled economic tests** and no economic p- or q-values. No Monte Carlo CI is needed for exact finite enumeration; it does not reproduce the original protocols' finite 20,000-draw randomness, game dependence or date dependence. BH/BY cannot repair an invalid individual p-value simply by being applied to it.

The 90¢ counterexample was already published in [FC signals NBA round 145](../../fc_signals_nba/round_145/REPORT.md), including its identical 14.8028% result; that result appeared in the shared scoreboard during background review before this round's plan. This is a reproduction across lane protocols, not an independent discovery or fresh confirmation. The 50¢ and stressed designs extend the fixed demonstration; neither is evidence about actual CBB data.

## Existing registrations formally reported

| Existing protocol | Status and next gate |
|---|---|
| [R137 CBB width](../round_137/PREREG.md) | Four economic slots unscored; 94 contracts across 47 recorded games on one date. No selected outcomes before **Dec 2, 04:00 PT**, all selected contracts terminal, and independent event identity and official-rule verification linked to the frozen cohort. Its own ≥10-date inferential gate is not met. |
| [R138 CBB balanced width](../round_138/PREREG.md) | Four economic slots unscored; 92 contracts across the same 47 recorded games. Failed book batches and selector tie-break defect permanently prevent inference under this protocol. Same embargo and independent review; later grading is descriptive only. |
| [R139 V3 CBB totals](../round_139/PREREG_V3.md) | Two settlement slots unscored; 94 pairs from the same 47 recorded games. Same embargo, all-terminal and independent verification gates; the exposed single date is not independent replication. |

**Accounting:** three already-open registrations formally reported, zero settled or retired, zero new economic preregs or cohorts. Ten planned economic slots remain unscored; the original p=1 placeholders are not observed p-values. The original R137 and R138 one-date protocols already prohibit inferential economic claims; this counterexample is an additional warning for their specified procedure or future extensions, not a license to alter their frozen specifications after the fact. C1.8, C3.2, C3.4 and C5.5 stay OPEN / SPEC, with no new claim verdict. The proposed [OURS] depth-withdrawal sketch is unregistered and untested; its novelty is unverified.

## Scoreboard and next drill

| Sport / market | Newly settled independent contracts | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| CBB spreads | 0 | Unknown: no independent frozen model forecast or permitted settlement | Unknown / unknown |
| CBB totals | 0 | Unknown: no independent frozen model forecast or permitted settlement | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

Previously exposed mixed-sport selected Nov 13–15 reference, not this cohort: 473 legs, model / ask log loss **0.375 / 0.313**, observed / model / ask **89.6% / 79.8% / 90.6%**. Round-built ≥750x paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals, joint probability, real fill and haircut remain unknown. Gross payout-implied chance before costs is **0.133333% at 750x** and **0.100000% at 1000x**.

After Dec 2 04:00 PT, verify all-terminal status without exposing individual outcomes and authenticate event identity, applicable official settlement rules and fees against each cohort hash before considering a grade. If outcome-blind terminality cannot be established, keep the cohort sealed. The earlier R142 grader check found result-bearing objects are decoded before completeness is established; do not invoke that grader prematurely. Independently evaluate appropriate inference and register any new multi-date economic protocol before new outcomes; do not retrofit this result into a frozen test.

## Scope

The explicit round-only boundary precludes changes to shared playbook, claims registry, integration map, class outline, feature universe and engine; reconciliation is pending. No frozen cohort or protected outcome was opened, no economic claim was newly tested, and the broad archive was not exhaustively reviewed. No bets, orders, RFQs, venue tickets, deletions, protected-service changes or pushes occurred.
