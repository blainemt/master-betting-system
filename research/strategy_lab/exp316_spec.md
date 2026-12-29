# Exp 316 Spec — IDEA-379 + V-379a: Cross-League Primetime / Standalone Marquee High-Total Alt-OVER Veto + KXNFLTEAMTOTAL Capture

**Owner:** Strategy Lab (claimed Exp 316)  
**Date:** 2026-12-23  
**Mode:** PAPER ONLY, read-only offline backtest + read-only public Kalshi KXNFLTEAMTOTAL GET snapshot. Zero live orders, zero live DB touches.

## Datasets (Walk-Forward Multi-Season, Nov 28–29 2026 Excluded)
- **NBA:** gh003_sbr_odds_store.parquet (2021-22, n=1,322), fbq189_games_clean.csv (2023-24..2025-26, n=3,648), data/raw/nba_v2/summary/*.json (2026-27 YTD, n=342, with exact UTC tip times). Gap noted transparently: 2022-23 NBA closing totals are not present in local read-only archives.
- **NHL:** gh003_sbr_odds_store.parquet (2021-22, n=1,400), research/nhl_factors/games_analysis.pkl (2023-24..2026-27 YTD, n=4,084, with exact UTC puck-drop times). Gap noted transparently: 2022-23 NHL closing totals are not present in local read-only archives.
- **Walk-forward implied NHL team totals:** For games_analysis.pkl (2023-26), favorite share of closing total is fit via linear regression on close_p_ml strictly on prior seasons (first season 2023-24 uses 2021-22 SBR fit) -> zero leakage.

## Formal Test Family (16 cells, B=2,000 date-clustered 95% CIs primary + season-level consistency, BH + Holm across all 16)
- **NBA High-Total (closing_total >= 230) Small/Standalone (<=3 games/date) vs Large (>=7 games/date):**
  - M01: Total residual (actual - line) diff
  - M02: 80%-band alt-OVER (actual > line - 12.5) hit-rate diff
  - M03: Favorite team-total residual (fav_actual - fav_implied) diff
  - M04: Underdog team-total residual (dog_actual - dog_implied) diff
  - M05: NBA ALL totals 80%-band alt-OVER (actual > line - 12.5) hit-rate diff (small vs large)
- **V-379a (NBA Christmas Day & Single-Window Marquee vs Crowded 7 PM ET Windows):**
  - M06: NBA Christmas Day (12-25, 2021–25) vs non-Xmas — total residual diff (all totals)
  - M07: NBA Christmas Day (12-25, 2021–25) vs non-Xmas — 80%-band alt-OVER (line - 12.5) hit-rate diff (all totals)
  - M08: NBA Christmas Day >=230 vs non-Xmas >=230 — 80%-band alt-OVER (line - 12.5) hit-rate diff
  - M09: NBA 2026-27 YTD (nba_v2/summary, exact UTC tips) single-window (<=2 tips within +/-15m) vs crowded 7 PM ET window (>=3 tips in 23:00–00:30 UTC) — 80%-band alt-OVER diff (all totals)
  - M10: Same M09 restricted to closing_total >= 230
- **NHL High-Total (closing_total >= 6.5) Small/Standalone & Single-Window vs Large/Crowded:**
  - M11: NHL >=6.5 total residual (actual - line) diff (<=3 vs >=7 games/date)
  - M12: NHL >=6.5 empirical 80%-band alt-OVER (actual >= 4.5, i.e. >= 5 goals) hit-rate diff (<=3 vs >=7 games/date)
  - M13: NHL >=6.5 (2023-26 exact UTC tips) single-window (<=2 tips within +/-15m) vs crowded (>=5 tips) — total residual diff
  - M14: NHL >=6.5 (2023-26 exact UTC tips) single-window vs crowded — empirical 80%-band alt-OVER (actual >= 4.5) hit-rate diff
  - M15: NHL >=6.5 favorite team-total residual diff (<=3 vs >=7 games/date, walk-forward implied)
  - M16: NHL >=6.5 underdog team-total residual diff (<=3 vs >=7 games/date, walk-forward implied)
