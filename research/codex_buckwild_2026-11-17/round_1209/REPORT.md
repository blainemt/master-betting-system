# Head coach: the cap was scored; the rest drill is still too thin

R1208 did useful work by scoring the tail cap instead of waiting, but its cap lost to the ask and the existing engine on exposed dates. This round scores an independently specified chronological fatigue-proxy comparison at recorded Kalshi asks. The training set is badly lopsided and the later set spans only three games, so this is a small exposed experiment, not evidence that we have solved fatigue or beaten the market. No model is promoted.

The [protocol](PREREG.md) was committed as `bf4f42845` before this round's fitting and scoring. It uses only the 94 previously published, selected and settled NFL ticket-side rows from model_continuous R199. Train through Nov 22: **82 sides, 12 games, two dates, 81 hits**. Score Nov 25–27: **12 sides, three games on three dates, seven hits**. This is a later-date split of **already-exposed data**, not an untouched holdout. The 81/82 training outcome explains why the fitted intercept shifts probabilities upward despite subsequent failures. Prior-short-rest exposure and player role share are proxies; neither establishes measured fatigue. The feature and quote histories were assembled retrospectively and their original receipt times, exact-side executability, depth and individual fills were not independently authenticated. Same-game and related-player-rung observations are dependent.

| Later 12 sides | Mean probability | Brier | Log loss | Hit minus probability |
|---|---:|---:|---:|---:|
| Raw model | 88.78% | 0.32551 | 0.95129 | −30.45 pp |
| Recorded ask | 80.58% | 0.26381 | 0.72552 | −22.25 pp |
| Intercept-only control | 94.60% | 0.36865 | 1.22368 | −36.27 pp |
| Prior short-rest coefficient | 94.59% | 0.36839 | 1.22128 | −36.25 pp |
| Current short-rest coefficient | 94.67% | 0.36925 | 1.22907 | −36.33 pp |
| Prior rest × role share | 94.60% | 0.36865 | 1.22367 | −36.27 pp |

The three fitted rest coefficients were **+0.11060, +0.01857 and +0.00650** on the log-odds scale, respectively; each also fits a regularized intercept with raw model logit as offset. All three candidates have worse Brier and log loss than the ask and raw model. Candidate-minus-ask log loss was +0.49576, +0.50356 and +0.49815, respectively. For prior short-rest, the 95% game-cluster percentile interval was **[+0.07706, +1.23004]**; date-cluster results are identical because there is exactly one game on each date. Three clusters, outcome exposure, selection and three exploratory variants make these intervals unreliable for generalization. Small numerical gains against the intercept-only control are not evidence of a fatigue effect, and this is not an adequately powered test.

For raw model 70–<80% there was **0/1** hit, mean raw p 77.10%, ask 75.00%; model/ask log loss **1.47388/1.38629**. For 80–<90% there were **3/5** hits, mean raw p 87.20%, ask 80.00%; log loss **0.95206/0.73111**. The combined 70–<90% band was **3/6**, raw p **85.51%**, ask **79.17%**, model/ask Brier **0.36967/0.31245** and log loss **1.03903/0.84031**. These tiny correlated buckets are descriptive. At 90%+ the hit count was 4/6, with raw p 92.05% and ask 82.00%.

Buying one hypothetical contract per fixed side at its recorded ask plus the rounded 7% fee proxy yields **−$2.86 / $9.86 = −29.01%**. Adding one cent to each ask and recomputing the fee yields **−$2.96 / $9.96 = −29.72%**. These are hypothetical prices and costs, not realized P&L or verified executable fills; changing probabilities on a fixed population cannot change that return. By market, receiving yards scored **5/9**, raw/ask log loss **1.00250/0.71938**, paper **−$2.39/$7.39**; rushing yards scored **2/3**, raw/ask **0.79766/0.74392**, paper **−$0.47/$2.47**; receptions had zero later rows.

## Coverage, next gate and verification

There is no coaching-tendency or recent hot-streak variable in the R199 source, so this round does **not** estimate either coefficient. They remain unscored; a seal-disjoint, settled alt-line dataset with authenticated pregame features and prices is still needed. R803 is formally reported **WAITING**, not scored or retired: R1110 records its December 18 noon PT minimum, complete-finality, native-rules and overlapping-seal gates. No R803 cohort or outcomes were opened here. The December 2 college freeze awaits finals after its 8:00 AM PT first tip; it must also pass its identity and original seal gates before any score.

[Results](results.json) provide source and protocol hashes, coefficients, bucket and market metrics, and paired intervals. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1209/score.py`; the independent `verify.py` solved the penalized score equations separately and checked counts, Brier, log loss, market totals and cost. The broad initial report text search incidentally returned the prior R223 report; no R223 cohort data or embargoed outcome scores were opened or computed. Comprehensive individual critique of all prior rounds and full regrading remain unfinished.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts and 0 new ticket hits**. A 750x/1000x gross payout requires joint hit probability above **0.1333%/0.1000%** before costs; no calibrated joint or actual fill haircut was established. Free disk was approximately **16 GB** and this round produced only small derived files; no files belonging to other work were compressed or deleted. Paper only; no orders, RFQs, tickets, protected-service changes or push.
