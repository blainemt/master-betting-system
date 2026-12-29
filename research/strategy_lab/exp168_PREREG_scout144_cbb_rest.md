# Exp 168 prereg — scout-2026-12-02-144: NCAAB rest differential vs the closing spread
Frozen Dec 3 2026 ~2:05 PM PT (box clock), before the script or any result existed. Paper/offline, read-only on data/cbb.

Data: data/cbb/games.parquet (final scores, start_utc, home/away ids, neutral), data/cbb/closing_lines.parquet (one explicit_close row per game; home_spread, home/away_spread_odds).
Gap: calendar days between a team's consecutive games in games.parquet (any opponent, start date in America/New_York). First game of a season has no gap (excluded).

Flag A (primary, as the source states it): rested team gap >= 3 (2+ days off) vs opponent gap == 1 (played the previous day). One row per flagged game, from the rested side.
Outcome (a): ATS of the rested side vs the closing spread; pushes dropped. Break-even 52.38% at -110 (also report realized $ per $1 at the actual odds, -110 if missing).
Outcome (b): mean residual = rested-side margin - rested-side closing margin (points).

Slices: FIT = seasons 2024, 2025, 2026 (pooled, plus each season); HOLDOUT = season 2027 (2026-27) through today's finals.
Bootstrap: 4,000 resamples clustered by ET game date, seed 168. 95% percentile CIs.

Counted tests (m += 4): A-ATS FIT pooled; A-ATS HOLDOUT; null N (gap >= 4 vs gap == 3, i.e. 3+ vs 2 days off, either side) ATS FIT; split S (A with opp gap == 1 vs rested gap >= 3 with opp gap == 2) difference in cover rate FIT.
Descriptive (uncounted): by season, by home/neutral/road of the rested side, residual (b).

Kill (from the scout): pooled FIT ATS CI includes 50%, or the sign (cover > 50%) flips across the three fit seasons, or the A minus opp-gap-2 difference CI includes 0. REPLICATED only if FIT pooled CI > 50%, all three fit seasons > 50%, HOLDOUT point > 50% with a CI lower bound > 50% is not required for a lead but is required for anything stronger, and the FIT result survives Bonferroni at the non-grid m after this exp (two-sided z threshold reported in the log). This is a sportsbook-close ATS test, not a Kalshi price test; it cannot be a Strategy Lab WINNER by itself.
