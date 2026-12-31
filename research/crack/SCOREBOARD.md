# Market-Cracking Scoreboard (`research/crack/SCOREBOARD.md`)

**Updated (UTC):** 2026-12-31T08:30:30Z | **Holdout Guard:** strictly `game_date < 2026-12-28`
**Rule:** Nothing counts as `CRACKED` unless `edge vs price after fees > 0`, game-clustered 95% CI > 0, BH `q <= 0.05`, `n >= 100`, and independent manager review = `PASS`.

| Hypothesis | Sport | Market | n (games) | Edge vs Price (after fee) | 95% Clustered CI | ROI (after fee) | Δ LogLoss | BH q | Review Verdict | Status |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| CRK-002 NBA Spread Residual-vs-Market (Kalshi) | NBA | SPREAD | 57 (19) | +11.79pp | [+1.52, +19.50]pp | +14.21% | -0.06207 | 0.1919 | PENDING | FAIL_NULL |
| CRK-002b All-Sport Residual-vs-Market (Kalshi) | ALL | GAME_LINES | 131 (61) | +6.51pp | [-1.18, +12.58]pp | +7.72% | -0.02647 | 0.2999 | PENDING | FAIL_NULL |
| CRK-006 H2a Expected-Blowout SRS (NO-side Kalshi) | ALL | ALT_GAME_LINES | 342 (87) | +0.73pp | [-4.92, +4.66]pp | +0.82% | +0.00000 | 0.7716 | PENDING | FAIL_NULL |
| CRK-008a Kalshi NO-Side 0.80-0.95 Band (Retail YES Tax) | ALL | KALSHI_GAME_LINES | 549 (180) | +0.80pp | [-2.40, +3.52]pp | +0.89% | +0.00000 | 0.7038 | PENDING | FAIL_NULL |
| CRK-008b Kalshi YES-Side 0.80-0.95 Band (Control) | ALL | KALSHI_GAME_LINES | 214 (141) | +1.63pp | [-2.50, +5.09]pp | +1.81% | +0.00000 | 0.6147 | PENDING | FAIL_NULL |
| CRK-009 Favorite-Longshot Bias (Sportsbook Alt Favorites 0.80-0.95) | NBA/NCAAB/NFL | ALT_LADDERS | 22748 (5281) | -3.56pp | [-4.01, -3.12]pp | -3.98% | +0.00000 | 1.0000 | PENDING | FAIL_NEGATIVE |
| CRK-018 NBA Close-Spread Foul-Game Total Over (|spread|<=4.5) | NBA | TOTAL | 6037 (6037) | -3.73pp | [-5.04, -2.40]pp | -7.13% | +0.00000 | 1.0000 | PENDING | FAIL_NEGATIVE |
| CRK-022 NFL Key-Number Hook Spreads (-2.5/-6.5/+3.5/+7.5) | NFL | SPREAD | 637 (637) | -3.35pp | [-7.27, +0.58]pp | -6.38% | +0.00000 | 1.0000 | PENDING | FAIL_NULL |
| CRK-027 NFL High-Wind Outdoor Under (wind >= 15 mph) | NFL | TOTAL | 354 (354) | +3.49pp | [-1.64, +8.52]pp | +6.80% | +0.00000 | 0.3858 | PENDING | FAIL_NULL |
| CRK-032 NBA High-Dispersion Steam Follow (spread_std top 20%) | NBA | SPREAD | 404 (404) | -1.91pp | [-6.85, +2.80]pp | -3.64% | +0.00000 | 1.0000 | PENDING | FAIL_NULL |
| CRK-043 NCAAB Tempo-Gap Under (L10 exp_total <= line - 6) | NCAAB | TOTAL | 1484 (1484) | -0.89pp | [-3.47, +1.65]pp | -1.70% | +0.00000 | 1.0000 | PENDING | FAIL_NULL |
| CRK-017 NBA Road B2B Fatigue Under (away B2B vs rested home) | NBA | TOTAL | 2173 (2173) | -3.26pp | [-5.30, -1.23]pp | -6.23% | +0.00000 | 1.0000 | PENDING | FAIL_NEGATIVE |
