# Round 137 — exploratory NBA player steals

## Head-coach review

Round 136's small Brier gains for blocks were unpriced and did not also improve log loss. Its appearance sample was closed after three looks. This round tested a distinct steals target on older appearances, with a declared overlap with an earlier game-winner look. Neither result establishes a betting edge.

## NEEDS_FORWARD_DATA — no term improved after Holm adjustment

An **exposed, unpriced, retrospective** 2006–07 NBA monthly walk-forward compared three separately fitted terms with prior-appearance Poisson probabilities for manufactured 1+ and 2+ steal events. YES and NO are exact complements, counted once per binary event; this is not a selected-side or actual contract analysis. Differences are candidate minus baseline, so negative favors the term. Percentile intervals resample whole games. Holm p-values adjust all eight planned term-by-score comparisons, including two unavailable coaching comparisons.

| Term | Events / games | Log-loss difference [95% game-clustered CI]; Holm p | Brier difference [95% game-clustered CI]; Holm p |
|---|---:|---:|---:|
| Back-to-back | 39,418 / 1,005 | +0.0000572 [−0.0000527, +0.0001693]; 1.000 | +0.0000626 [+0.0000208, +0.0001076]; 0.032 |
| Recent steals form | 39,418 / 1,005 | −0.0000479 [−0.0001263, +0.0000253]; 1.000 | −0.0000210 [−0.0000496, +0.0000081]; 1.000 |
| Opponent steals allowed | 39,418 / 1,005 | −0.0002716 [−0.0005282, −0.0000241]; 0.220 | −0.0000502 [−0.0001496, +0.0000419]; 1.000 |
| Coaching identity | unavailable | No dated coaching data | No dated coaching data |

Back-to-back **worsened** Brier under the planned Holm test; its baseline and candidate Brier scores were 0.1852415 and 0.1853041. The final-fold log-odds coefficient was −0.00245, with conditional training-game bootstrap 95% CI [−0.05282, +0.04274]. Recent form's final-fold coefficient was +0.06851 [0.01789, 0.12286]; neither score improved after Holm. Matchup's was +0.10805 [0.05897, 0.16680]; baseline versus candidate log loss was 0.5574023 versus 0.5571307. The matchup log-loss CI excludes zero before multiplicity adjustment, but the Holm-adjusted p-value does not meet 0.05. These coefficient intervals use 200 successful refits of training games in the final fold and describe association, not causation.

The source contains 24,851 valid player appearances across 1,228 mapped games before history and evaluation eligibility. The baseline is a simple Poisson, not the production model; opponent totals can reflect pace or incomplete boxes. Predictions condition on appearing and do not model DNP/void rules. Archive receipt and correction times are unauthenticated. Game-clustered score intervals do not include all refitting uncertainty or repeated-player, team and date dependence; prior adaptive research is outside the Holm family. The earlier 2006–07 home-winner analysis used overlapping games and was already exposed: this is conservatively the second game-level look, not independent confirmation. Unindexed prior work may also exist.

There are no authenticated contemporaneous Kalshi asks, fills or compatible settlement terms. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be estimated. No ticket was built, no model promoted or live wiring changed. The scoreboard's market and ticket metrics therefore have no new observations from this round.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `006d11683`, and the exploratory look was registered before historical outcomes were read. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `df4020bcb`; all four checks passed. [Results](results.json) and [look records](LOOK_RECORDS.jsonl) preserve source hashes, folds, uncertainty and ledger custody. The next test should use timestamped, price-matched prospective steals or another eligible fresh family, after checking both family and overlapping-sample caps; do not interpret this old unpriced comparison as evidence of executable EV.
