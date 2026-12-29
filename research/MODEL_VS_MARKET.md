# Model versus market evidence · 2026-10-21 UTC
Testing models; edges unproven. A low predictive loss alone does not show a tradable edge.

|Market|Evidence of beating paired de-vigged market?|
|---|---|
|NBA points, rebounds, assists, threes, PRA props|None: no usable free historical paired prop-price archive in the audit. Pseudo/fixed-line model scores are not market comparisons.|
|NHL shots, points, goals props|None: historical paired prop prices unavailable free; count-model holdouts do not establish sportsbook superiority.|
|NFL receptions, receiving/rushing/passing yards, targets props|None: no historical matched prop-market baseline. Frozen v4 point-loss improvements compare models, not executable market prices.|
|NFL moneyline|No: holdout market LL 0.6070 vs blend 0.6080; improvement CI [-0.0039, 0.0017].|
|NFL spread|No: holdout market LL 0.6922 vs blend 0.6941; improvement CI [-0.0049, 0.0015].|
|NFL total|No: holdout market LL 0.6936 vs blend 0.6938; improvement CI [-0.0027, 0.0027].|
|NBA moneyline/spread/total|No established superiority: CV improvements include zero; comparable 2025–26 market holdouts unavailable.|
|NHL moneyline/spread/total|No established superiority: moneyline/total CV improvement intervals include zero; spread blend worse; comparable market holdout unavailable.|
|MLB game lines/props|No demonstrated deployed model-versus-market evidence in this evaluation.|

NFL intervals are date-clustered 95% CIs on market-minus-blend log loss.
Model coefficients conditional on freely fitted market coefficients are inconclusive;
blend performance may reflect recalibration. Historical spread/total juice can be assumed
-110 where absent: this is not independently reconstructed bookmaker information.
Sources: models/v2/games/README.md and results.json; research/MODEL_SCOREBOARD.md;
research/FREE_ODDS_SOURCES.md; copied data/master.db snapshot.

Live pick_log snapshot: 4,002 observations; 0 non-null results; 0 captured close_fair.
These are selected displayed forecasts, not independent outcomes or executed wagers.
No live win-rate, calibration, CLV or ROI superiority estimate is available yet.

Daily iterate loop: grade supported outcomes and voids; compare model, market-only
and blended probabilities on identical contracts using log loss, Brier and reliability.
Measure same-line paired pregame consensus CLV, quote age/coverage, hit rates by
league/market/probability/edge, ticket realized payouts versus expected payouts,
and net paper ROI at recorded venue prices/fees with push/void rules.
Keep append-only pick-time forecasts; split chronologically by leg-day and preserve
timestamp boundaries. Promote only with >=200 evaluation outcomes and lower
out-of-sample log loss; otherwise retain visibly unvalidated defaults or market-only.
Report uncertainty, missing closes, selection bias, assumed correlations and execution
limits. Positive retrospective EV or a reused holdout never establishes profitability.
