# NCAAB price-free walk-forward preregistration

Registered 2026-12-04T14:15:26Z, before inspecting this build's data or model results. Paper only.

- Predict home wins from team results and schedules alone, never odds. Each game-day forecast uses only games completed before that date. Fix model parameters before evaluating; no tuning on evaluation results. Retain all eligible games and report season/date coverage and missing data.
- Primary market test: paired game-level loss differences, model minus independently captured pre-tip closing de-vigged two-sided moneyline. Use the same matched games for both. Test mean differences for log loss and Brier with two-sided, date-clustered paired randomization (fixed seed); apply Holm correction across these two tests. Report both corrected p values and unadjusted estimates, all market counts and capture caveats. Spread assessment is descriptive and excludes pushes.
- Pass requires the model's mean log loss to be lower than the de-vigged closing market, Holm-adjusted p < 0.05 for log loss, and at least 150 matched games. Passing historical data does not establish prospective success.
- Also compare the date-specific historical home-win rate and a plain fixed-parameter Elo baseline. Report aggregate and seasonal home-win log loss/Brier and 70–80%, 80–90% predicted-probability calibration, including counts. Specify whose probability is binned.
- Freeze untipped Dec 4–5 paper forecasts with UTC creation time and provenance. No money, orders, external messages, or alterations to existing forecasts.
