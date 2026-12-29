# FBQ-264: Two-Phase Bankroll Regime Switching

**Verdict: NO EDGE**

## Method
- Full-season F1/F2 chronological folds reused from FBQ-230/233; zero `gid` overlap and Nov 28-29 exclusion are inherited and verified.
- Phase 1 splits the 10% budget equally between staggered C(N,2) RR and the empirical clean 16-leg hedge distribution. Phase 2 switches to FBQ-230 conformal-gated singles.
- Exact taker fee formula, $1 minimum, $50/$250/$1,000 caps, 10,000 paired paths, and 1,000 paired bootstrap replicates were used. BH and Holm cover every tested fold/cap/threshold/metric cell.

## Result
- No threshold/cap cell was promoted: this construction does not establish a statistically significant improvement over pure singles on both ruin and P($10k) in both folds after multiplicity correction.
- The $250-cap result is the primary pass/fail cell; 24-month terminal wealth and reach probabilities remain model-implied and use historical book-implied prices, not live asks.
- Comparators include pure singles and an aligned FBQ-230 dynamic-tiered baseline; the JSON also retains the published FBQ-230 s50/$250/$10 cells for audit.

## Limitations
- The hedge component is an empirical 16-leg payout distribution with limited clean slips and no seasonal Dabble history; it is not evidence of executable edge.
- The Dec 2026 real-ask panel is not used for primary inference. No SQLite database, live API, recorder, or trading process was touched.

## Artifacts
- `fbq264_two_phase_bankroll_regime_switching.py`
- `fbq264_two_phase_bankroll_regime_switching_compounding.json`
