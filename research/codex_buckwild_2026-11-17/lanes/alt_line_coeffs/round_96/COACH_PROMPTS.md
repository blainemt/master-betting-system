# Round 96 coaching

Round 95 built interaction inference but did not complete its tests or score real games. That is not a model result. Finish the validation, seek a failure mode, and avoid treating manufactured observations as proof of an edge.

1. Does the bootstrap retain games across every training fold? Why could a duplicated leg distort the fit? What does whole-game weighting require?
2. Do label cutoffs stay fixed if an early game disappears from a resample? Why does that matter? What future information might otherwise enter?
3. Is the side interaction a valid probability model? Why do YES and NO need to add to one? What does asymmetric selection actually measure?
4. Are null probabilities valid? Why can zero bootstrap variation be dangerous? How should non-estimability be reported?
5. Are coefficient confidence intervals included? Why are fold effects different? What does the pooled score actually estimate?
6. Does the fit see only earlier labels? Why are calendar months insufficient by themselves? What about late box-score corrections?
7. Does the baseline exist before the event? Why can't a final-stat baseline be used? What timestamps prove it?
8. Are the games independent? Why might repeated players matter? What does game clustering fail to capture?
9. Is the family already closed? Why doesn't a new date range reopen it? Which prior look counts?
10. Do both directions get a fair test? Why must alternatives be fixed before outcomes? What correction covers both metrics?
11. Are tied sides weighted twice? Why can this alter effective exposure? What happens when selection differs by side?
12. Are missing features silently imputed? Why is missingness informative? What is the eligible population?
13. Does a fatigue feature reflect the team schedule? Why are appearances insufficient? How should a DNP be handled?
14. Is the coach identity known at decision time? Why is a current coach lookup unreliable historically? What resolves the timestamp?
15. Is an opponent matchup computed without the target game? Why exclude same-day games? How are doubleheaders handled?
16. Can training and testing contain one game? Why is fold leakage harmful? What identifies a game uniquely?
17. Can a confidence interval establish profit? Why are asks and fees necessary? What changes at one cent worse?
18. What happens to joint ticket risk? Why are shared game scripts correlated? What does a 1000x fill require?
19. Is the available historical sample already exposed? Why distinguish it from a fresh holdout? What claim is still legitimate?
20. Does a no-lookahead test perturb future data? Why should the past forecast remain fixed? What if a source is revised?
21. Can an optimizer silently fail? Why is numerical convergence not enough? What outputs should fail closed?
22. Are all four Holm tests reported? Why include unfavorable results? What happens when one test is undefined?

Chosen drill: the unfinished interaction test (item c), specifically verify its existing inference implementation and fix demonstrable problems in this round's own files. No real historical data will be scored until an eligible sample and required shared-ledger registration are possible within the round's permitted write scope.
