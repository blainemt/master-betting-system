# Head-coach drill — round 118

Round 117 was a clean improvement in timing but its interaction did not improve a weak, unpriced model. It cannot tell us whether an executable parlay wins. Round 98 built a coherent favorite-side matchup interaction but never scored it. This round must test that unfinished design, not recycle the fatigue interaction or call the result a market edge.

1. Is matchup stronger when the baseline favors YES? It might instead be stronger when it favors NO; test both directions.
2. Is the NO probability the exact complement? If not, fix the model before trusting any score.
3. Why might orientation matter? The thresholds sample different parts of the score distribution. What else? Favorite status can proxy threshold distance. What would invalidate the interpretation? The baseline may be misspecified, so this is not a causal side effect.
4. Why use prior opponent points allowed? It is available in the archive. What else? It combines opponent offense and pace. What would make it wrong? Treating it as pure defense.
5. Why lag score history? Scores may not be known at tip. What else? Data corrections can be later. What would make the lag insufficient? Missing original receipt timestamps; disclose it.
6. Are both side representations duplicated? Count each event once.
7. Could a team play twice on a date? Exclude conflicting games.
8. Does the current game feed the prior state? Synthetic perturbations must show it does not.
9. Does the previous-day score leak? Test it separately from schedule presence.
10. Are training outcomes earlier than every evaluation month? Enforce a boundary embargo.
11. Are monthly coefficients refit without using that month's outcomes? Check explicitly.
12. Is the main matchup term already in the comparator? Include it.
13. Is baseline-favorite orientation already in the comparator? Include it.
14. Is this actual selected-side interaction? No; it is the baseline-favorite proxy and must be named accordingly.
15. Are opposing outcomes coherent? Derive NO as one minus YES.
16. Does bootstrap retain both teams and thresholds? Sample whole games.
17. Do repeated teams and dates remain dependent? Yes; note the limitation.
18. Does resampling include refit uncertainty in score intervals? No; report that limitation.
19. Can null effects and reversals be detected? Use two-sided tests.
20. How many tests were run? Holm correct both prespecified score comparisons.
21. Is the historical source exposed? Yes; do not label it a sealed holdout.
22. Does a historical improvement beat a live ask? Unknown without timed prices.
23. Are payout, fees and slippage known? No; make no EV claim.
24. Should we promote a coefficient? No; independent priced forward proof is required.
25. What happens to this sample after the study? It reaches three conservative overlapping looks and closes.

Candidate blind spots for later work, not claimed novel: asymmetric injury availability by favored side; neutral-court roster truncation; threshold-grid rounding; overtime settlement wording; stale defense after coach changes. These require authenticated inputs and an eligible future protocol.
