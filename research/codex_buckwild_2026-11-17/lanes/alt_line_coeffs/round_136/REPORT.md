# Round 136 — exploratory NBA player blocks

## Head-coach review

Round 135's tiny matchup interaction improvement was exposed and unpriced, and did not improve both scores. This round tested a distinct player-block target with a count baseline, rather than treating that association as confirmation. The available signals here remain small and do not establish an edge.

## NEEDS_FORWARD_DATA — Brier gains only

An exposed 2018–19 NBA monthly walk-forward compared three separately fitted terms with prior-appearance Poisson probabilities for manufactured 1+ and 2+ blocked-shot events. Each YES/NO complement is counted once. Differences below are candidate minus baseline; negative favors the term. CIs resample games, and Holm p-values adjust all eight planned term-by-score tests, including the unavailable coaching term.

| Term | Events / games | Log-loss difference [95% CI]; Holm p | Brier difference [95% CI]; Holm p |
|---|---:|---:|---:|
| Back-to-back | 36,782 / 903 | −0.0000073 [−0.0001380, +0.0001217]; 1.0000 | −0.0000689 [−0.0001107, −0.0000276]; 0.0160 |
| Recent block form | 36,782 / 903 | −0.0000149 [−0.0000418, +0.0000118]; 1.0000 | −0.0000056 [−0.0000157, +0.0000046]; 1.0000 |
| Opponent blocks allowed | 36,690 / 901 | −0.0001750 [−0.0003277, −0.0000159]; 0.1799 | −0.0000853 [−0.0001395, −0.0000323]; 0.0160 |
| Coaching identity | unavailable | Dated coaching data unavailable | Unavailable |

The back-to-back baseline and candidate had log loss 0.4310064 versus 0.4309991 and Brier 0.1361429 versus 0.1360740. Its final-fold log-odds coefficient was −0.0507, with a conditional training-game bootstrap 95% CI of [−0.1088, +0.0190].

The form coefficient was +0.0438 [0.0052, 0.0824]; neither out-of-sample score improvement survived Holm. The matchup coefficient was +0.1068 [0.0474, 0.1585]; baseline and candidate log loss were 0.4308448 and 0.4306699, Brier 0.1360632 and 0.1359779. Its unadjusted log-loss CI excludes zero, but its **Holm-adjusted** p-value does not meet the planned threshold. Each coefficient interval used 200 successful training-game bootstrap refits and is conditional on the final fold, not a causal effect.

The apparent Brier gains for back-to-back and matchup meet the preregistered per-metric criterion; log loss does not. Their absolute magnitude is small. The source contains 26,062 valid player appearances and 1,231 mapped games before history and evaluation eligibility; held-month counts appear in the table. The normal comparison is a simple Poisson, and an opponent's blocks allowed can reflect pace and incomplete box scores. Conditional appearance, unknown DNP/void rules and unauthenticated archive revision timing limit any pregame interpretation. Game resampling does not capture all training uncertainty or repeated-player, team and date dependence. Previous adaptive research is not included in the Holm family.

The underlying games overlap R134 and R135. This is the **third and final** look on that appearance sample, not independent confirmation; the sample is now closed. No verified contemporaneous asks, executable fills or actual contract settlement were available, so market log loss, fees, one-cent price stress, paper ROI and 750x+ ticket EV cannot be calculated. No ticket was built and no model or coefficient was promoted or wired.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `36c43845c` and the exploratory look registered before reading historical outcomes. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `bf46b3f0c`; four checks passed. [Results](results.json) and [look records](LOOK_RECORDS.jsonl) preserve source hashes, folds, uncertainty and ledger custody. The shared ledger has unrelated working-tree changes; this round appended its own records without committing other agents' edits. A later study should use a genuinely prospective, timestamped, price-matched block sample and a stronger count model, after checking all family and sample caps; do not reopen this overlapping appearance sample.
