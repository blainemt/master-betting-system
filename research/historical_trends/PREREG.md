# Historical trends: did they persist, decay, or reverse? (preregistered Nov 24 2026, ~9:15 PM PT, before any outcome was computed)

Blaine (Nov 24): "use it to see if you can analyze historical trends that have carried over into modern day games or maybe its quite the opposite and thats interesting too."
Paper research only. No Kalshi orders. Trends come from TRENDS_CATALOG.csv (harvested with Firecrawl, sources cited per row).

## Data (fixed before testing)
- NFL: nflverse games.csv (1999-2026; closing spread/total, ML from 2006, rest, weekday/kickoff, roof, temp, wind, div_game). Open lines for NFL25 from SBR archive (2007-2021) only.
- NBA, NHL, CFB, CBB, MLB old/modern: SportsbookReviewsOnline free archives (robots allow): NBA/NHL/CFB 2007-08..2022-23, CBB 2007-08..2021-22, MLB 2010..2021 (open+close).
- NBA/NHL/CFB/MLB recent seasons: ESPN public core-API odds (one fixed provider priority chosen before results: ESPN BET > DraftKings > Caesars > others), open+close.
- CBB 2023-24..2025-26 (+2026-27 YTD): existing data/cbb closing_lines.parquet + games.parquet (ESPN). 2022-23 CBB odds: gap.
- Public ticket splits: only Action Network 2026-27 snapshots (fc_signals.db) -> contrarian/RLM era tests are a documented GAP.

## Eras (season = the season's starting year; 2025 = 2025-26)
- OLD: seasons <= 2014 (NFL 1999-2014; ML-based NFL tests 2006-2014; others from 2007, MLB from 2010).
- BUFFER 2015-2017: reported, not used for verdicts.
- MODERN: 2018-2024.
- HOLDOUT: 2025 season (2025-26; MLB 2025). Used once, after verdicts are fixed on OLD vs MODERN.
- LIVE: 2026-27 YTD, descriptive only.

## Mechanical rules
- Each trend picks at most ONE side per game (if both teams qualify, the game is dropped). So every bet is a separate game: game-level clustering holds by construction.
- Spreads/totals: graded at the closing number; pushes excluded from cover %, count as 0 profit. ROI at the actual close price when available, else -110.
- Moneyline: ROI at the actual closing ML. Also "fair edge" = win rate minus no-vig implied probability.
- Situational inputs (rest, previous result, streaks, prior meeting, travel) use only games earlier in the same season (no lookahead). Rest capped at 4 days for NBA/NHL.
- Exact definitions are in the `mechanical_test` column of TRENDS_CATALOG.csv and in trends.py.

## Statistics
- Primary edge metric: ATS/O-U = cover rate minus 50% (pushes out); ML = win rate minus mean no-vig implied probability. Tested two-sided (both directions); the claimed direction sets the sign.
- Per era: z-test of edge vs 0 (binomial SE for cover rate; for ML, SE of (win - p_fair)). ROI with 95% CI from 2,000 bootstrap resamples of games.
- Era change: z-test of MODERN minus OLD edge.
- Multiple testing: Benjamini-Hochberg (q) and Benjamini-Yekutieli (q_BY) across all MODERN tests together; separately across all era-change tests.
- Verdict (fixed now):
  - PERSISTED: MODERN edge in the claimed direction with q_BH < 0.10.
  - REVERSED: MODERN edge opposite to the claim with q_BH < 0.10.
  - DECAYED: OLD edge in the claimed direction with p < 0.05, and MODERN not significant (q >= 0.10) — moved toward zero.
  - NULL: neither era significant (the trend was never real in this data).
  - Also flagged: EMERGED (OLD not significant, MODERN significant) is reported under PERSISTED/REVERSED by sign.
- Profitability is separate from significance: an angle is "beats the vig" only if MODERN ROI > 0 at real close prices.
- Holdout pass: same sign as MODERN, and holdout ROI > 0. Anything passing correction + holdout is a candidate for Kalshi PAPER tracking only.
- CLV: where open+close exist, report mean line move from open to close toward the trend side (points or no-vig prob). Positive = market moved toward the trend (the trend side got more expensive by close = market learning/pricing it in).
