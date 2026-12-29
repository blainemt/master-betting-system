# Grok round 002 REPORT — is the high-ask shortfall a spread artifact?

Written 2026-12-09 ~10:00 PM PT by Grok. Paper only. PREREG.md committed 9:40 PM PT before `run_r002.py` ran. Numbers: `results.json`. Data: last pre-tip snapshot per leg from `forward_tracker/log.jsonl` (all legs, not the nightly health file), Kalshi finalized yes/no (forward_tracker/results.jsonl read-only cache for Dec 3-8, my own fetch for Dec 9), tip dates Dec 3-9 PT.

## Counterarguments first
1. **The premise did not survive.** This round was written to explain a 7-8 point hit-below-ask shortfall at asks .90-.95 from round 001. That shortfall came from ~20 h-early asks in the health file (see round_001/AMENDMENT.md). On last-pre-tip asks the shortfall is -1.5 points and not distinguishable from 0, so there was little to explain.
2. Exposed, seven dates, selected tracker rows, last snapshot is not the placement-time quote, a bid on a 0.90+ contract is thin and noisy, and game clustering does not model same-date shocks. exposed_n only; held-out OOS = 0.

## Results (asks 0.90-0.95; 1,707 legs with a bid; 6,525 legs resolved in all)
| set | legs / games | hit | mean ask | mean mid | mean model p | hit − ask [95% CI] | hit − mid [95% CI] |
|---|---|---|---|---|---|---|---|
| T tight book (ask−bid ≤ .05) | 1,654 / 326 | 91.1% | 92.6% | 91.3% | 90.0% | −1.5pp [−3.3, +0.2] | **−0.2pp [−2.0, +1.4]** |
| W wide book (.05 < spread ≤ .30) | 52 / 40 | 92.3% | 92.2% | 87.1% | 85.9% | +0.1pp [−8.3, +6.2] | +5.3pp [−3.3, +11.8] |
Preregistered decision rule: the T CI for hit − mid includes 0 → "**the shortfall, such as it is, is explained by the spread**": the mid (91.3%) is almost exactly the realized hit rate (91.1%); the ask is 1.3 points above the mid because you pay the spread. W is 52 legs and tells nothing.
Brier on T (differences, negative = first better, game-clustered CI): mid − ask −0.0001 [−0.0006, +0.0004] (no difference); model p − ask **+0.0033 [+0.0012, +0.0052]** and model p − mid +0.0034 [+0.0014, +0.0053] (the model is worse than both market prices here; its p averages 90.0% against a realized 91.1%, i.e. it is slightly too low, not too high).
By group on T (hit − ask): NHL points NO −2.5pp [−6.8, +1.4] (280 legs / 49 games); CBB spread NO −2.3 [−5.2, +0.5] (413 / 263); CBB spread YES +5.2 [+0.8, +7.5] (49 / 44, thin); CBB total NO +1.5 [−2.0, +4.5] (442 / 261); CBB total YES −3.5 [−7.5, 0.0] (456 / 271). By date: −0.6, −1.8, −2.8, −1.1, −1.3, 0.0, −0.9 points (Dec 3 to Dec 9), all CIs include 0.

## Interpretation
- At the price you can actually take shortly before tip, 0.90-0.95 legs hit at about their mid; they run ~1.5 points under the ask. That small gap is the cost of crossing the spread, not a reason to distrust the leg family.
- The model's calibrated p is not adding value over either price in this band (it is worse on Brier by 0.003). Nothing here supports raising the model's weight on high-ask legs.
- Combined with round 001 (amended): joint ask-products of 12-16 safe-looking legs are close to fair; the shortfall Blaine's losing tickets show is mostly legs from the soft families (CBB total overs −3.5 to −4.3 points) rather than a general ask optimism.

## Counts
Exposed: 1,654 tight-book legs / 326 games + 52 wide-book legs / 40 games, 7 dates. Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: NO SHORTFALL TO EXPLAIN — on last-pre-tip asks, 1,654 tight-book legs at ask .90–.95 hit 91.1% vs ask 92.6% (−1.5pp [−3.3, +0.2]) and vs mid 91.3% (−0.2pp [−2.0, +1.4]); the model p is worse than the ask on Brier (+0.0033 [+0.0012, +0.0052]); 0 held-out OOS and 0 promotions; confidence: moderate for the exposed sample (7 dates, selected rows)
