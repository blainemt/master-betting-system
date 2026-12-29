# Exp 172 B — prereg: scout-2026-11-28-15 (NFL underdog moneylines near fair; profitable at closing spread <= 7)
Written Dec 3 2026 ~6:10 PM PT before the script runs. Paper / offline.
Claim (Krieger & Shank, J. Prediction Markets, Feb 2026): flat bets on every NFL underdog ML lose < 1c/game; ROI +2.17% at closing |spread| in (3, 7], +6.55% at <= 3; favourites lose ~4%.
Data: data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv (nflverse): closing away/home_moneyline, spread_line, result. Regular + post season, 2006-2026 (2026 through Nov 30).
Bet: $1 on the underdog (higher American ML; equal MLs dropped) at the listed closing ML; tie = refund (0). Profit if win = ml/100 (ml>0) or 100/|ml| (ml<0).
Slices: DISCOVERY 2006-2024 (overlaps the paper's sample: reproduction only). OOS 2025-2026 seasons (chronologically after the paper's data; primary).
Cells (m += 5): D_all dog all; D_le3 |spread| <= 3; D_3to7 3 < |spread| <= 7; D_gt7 |spread| > 7; FD = dog ROI minus favourite ROI, all games.
Game bootstrap B=4000, seed 1728, 95% CI.
Verdict: PASS only if OOS dog ROI for |spread| <= 7 (D_le3 + D_3to7 pooled, pre-declared primary) has CI lower > 0 and z >= 3.75 (non-grid Bonferroni). FAIL if the OOS primary point estimate <= 0. Otherwise INCONCLUSIVE (direction holds, not proven). Not a Kalshi price test: a pass would only open a Kalshi forward look, never a WINNER.
