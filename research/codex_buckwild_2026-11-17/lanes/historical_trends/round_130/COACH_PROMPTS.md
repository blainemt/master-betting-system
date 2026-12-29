# Coach as Blaine — round 130

Round 129 finally checked whether the forecast could predict the wind threshold, but that isn't the bet. Round 127 showed the under-rate contrast changed direction, and neither round established calibrated under probabilities or a priced edge. Grade: timing and denominator drills improved the evidence; the team still has no independent priced win. Drill an actual out-of-time prediction of the total, and do not confuse an old, reused sample with independent proof.

1. Does a forecast that predicts wind also predict under outcomes better than a constant?
2. Why? Predicting a weather intermediate is useless if it doesn't improve the target.
3. What else? Train probabilities in one period and score an untouched later period.
4. What makes that wrong? These seasons and this four-city sample have already been repeatedly examined.
5. Does it improve Brier score, in either direction?
6. Why? Classification accuracy hides probability calibration.
7. What else? Log loss exposes confidently wrong forecasts.
8. What makes that wrong? Sparse training groups can make even smoothed probabilities unstable.
9. What if the prior under rate is already different from 50%?
10. Why? The comparison should be against a trained constant, not a convenient benchmark.
11. What else? Fit the constant using the same games and smoothing as the group model.
12. What makes that wrong? A constant is weaker than an executable market-probability benchmark.
13. How many games were scheduled, matched, scored and missing?
14. Why? Availability filters can bias an apparently favorable sample.
15. What else? Count excluded pushes consistently and disclose date clustering.
16. What makes that wrong? Forecast publication lag is assumed and airports differ from stadiums.
17. Can we look at the 2025 or current-season sealed cohort? No.
18. Does the source's closing total equal a Kalshi ask? No.
19. Can a temporal validation result justify a bet? No, especially after repeated exposure.
20. Should the two score tests be corrected? Yes, with local BH and BY; the larger family remains unknown.
21. Is an under or over possible? Both, with two-sided score comparisons.
22. Will fee and +1 cent stress be included in any eventual economic test? Yes, with native depth and settlement terms.
23. Can a 750x payout prove joint EV? No: joint probability and actual fill price are needed.
24. Which next drill can advance the forward cohort? Independently precommit a new game and collect an eligible forecast and native book.
25. Are we tracking dates and repeated teams? Bootstrap dates, while noting residual team, venue and season dependence.
26. Did we place or request any ticket? No, paper-only research.

## Five additional untested blind spots
- Ground-level stadium shielding can vary by wind direction even when airport speed is unchanged.
- Airport forecast update cadence can differ on weekends and produce uneven effective lead times.
- The chosen forecast-valid hour may fall after kickoff and miss a front crossing during play.
- Forecast availability failures can cluster by station and weather severity rather than at random.
- Closing total rounding near an integer changes push frequency and comparability to Kalshi strikes.

## Original open claim
The information in a wind forecast can predict recorded weather while adding no useful information about the over/under outcome; falsify with improved out-of-time proper scores versus a fixed baseline and then an independent, timestamped, native-price forward cohort. Round 129 only tested weather classification; this round tests the first predictive link on exposed development data, not economic EV.

Selected drill: train a forecast-threshold total model and constant baseline on 2021–22; compare proper scores on 2023–24 in the existing four-venue forecast archive. Do not inspect sealed outcomes. Keep prospective work separate from evaluation.
