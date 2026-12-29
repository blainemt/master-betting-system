# Round 1208: exposed chronological cap test — written before calculations

Paper only. This is a new retrospective calculation on already-studied dates, not an independent OOS result. The Dec 2 freeze has not tipped. R1113–R1207 mostly waited; R1112 did not score. The Nov 29 90–100% warning is one date and multiple dependent rungs, not 103 independent games. The 95% engine cap already sends qualifying `leg_prob` cells to ask; it is not a universal raw-probability ceiling.

## Question, design, and controls

Use only the frozen paper-trial grade files for November 21–27 inclusive: train November 21–24, evaluate November 25–27. Do not read November 28–29 or any protected dates/cohorts. Include win/loss player-prop rows with finite model p and exact-side ask, 0 < ask < 1, and distinct ticker/side within date. Original archived prices are indicative, not verified fills. The fixed target population is raw model p > 0.90; retain both sides and all rungs and count dependence. Separately report the raw p [0.70,0.80), [0.80,0.90] controls, unchanged by the candidate.

Fit one pooled cap c by minimizing binary log loss on the train high-probability rows, with predictions min(p,c), c in {0.500,...,0.950} stepping .001; ties choose the largest cap. A raw p exactly 1 is clipped to 1−1e−6 for scores only. The evaluation applies that single fixed cap, with no selection changes. Comparator: raw model p, same-side ask, and the existing `cal_prob` with the currently stored engine parameters, reporting missing cases separately; do not alter any engine or parameters. Report paired Brier, log loss, hit minus p, by sport and market family, and separately 70–80 and 80–90. Report number of dates and event-day keys, and 95% percentile paired game-key and date bootstrap intervals (2,000 draws, fixed seed 1208). Game keys are parsed from ticker event portion, not independently authenticated. With three test dates, date intervals are unstable.

Also report hypothetical one-contract net P&L at each recorded ask using 7% p(1−p) rounded up to cents, and return on cost; no fill or executable quote is implied. Do not select winners after the fact, use no ask substitutions, and do not infer ticket EV. Cap does not change a fixed selection's P&L. Primary direction: candidate minus raw and ask log loss; negative favors candidate. No promotion, even if favorable: this retrospective split was exposed, the cap was motivated by already-seen data, and a fresh preregistered forward test would still be required. This scored protocol opens and closes in this round; no unscored prospective cohort is registered.

## Alternatives retained as hypotheses, not additional tests

1. Cap only p=1 forecast degeneracies and use market otherwise.
2. Let minutes uncertainty, not p itself, drive a lower ceiling.
3. Fit sport-specific asymmetric tail shrink with pooled regularization.
4. Give repeated thresholds from one player one combined weight.
5. Adjust the top tail for late injury-report uncertainty.
6. Model coach-pull, fatigue and hot-streak coefficients on a separately timestamped forward holdout with actual prices.

The above are untested ideas. Item 3 in the manager order remains subsequent work, not a second opportunistic test in this protocol.
