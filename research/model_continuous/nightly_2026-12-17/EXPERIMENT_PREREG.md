# Experiment prereg — NHL opposing confirmed-starter goalie quality -> skater POINTS props (P3 / B-INJ-02 / X-06), full-season walk-forward + real Kalshi asks
Written 2026-12-17T01:08:44-08:00 (PT). Freeze = first commit containing this file. Nothing below has been fit or scored (box scores are being downloaded; no model run). Author: Grok Bot nightly deep pass; Codex CLI checked 1:03 AM PT Dec 17: "You've hit your usage limit ... try again at Jan 9th, 2027 5:40 PM".
Why new: prior P3 rounds (514, 575, 618, 639, 654) tested goalie features only on goalie SAVES, with mixed starter definitions, and never against Kalshi skater-points asks. Not duplicated by Matchup Engineer phase 5 (NBA), rounds 497/498 (CBB), FBQ-0xx (regimes/sizing), round 060 (NBA high-alt NO), Dec 16 nightly (NBA form). Full-season walk-forward is the PRIMARY gate (standing order Dec 16 11:41 PM PT); Kalshi Dec rows are secondary.

## Data
Public api-web.nhle.com boxscores, regular season 2023-24, 2024-25, 2025-26 (fit/walk-forward) and 2026-27 to Dec 16 (held out). Starting goalie = box-score starter flag (proxy for the confirmed starter announced pregame; counterargument: a late swap after confirmation is rare but possible, and the market may already price confirmation).
## Features (strictly earlier games only)
- League save% LG = all prior dataset games (expanding). Starter S's shrunk save% = (saves_S + 1500*LG)/(SA_S + 1500) over all prior dataset games (any season). GQ = 100*(shrunk_S - LG) (pp above league).
- BK = 1 if S started < 50% of his team's prior games that season (needs >= 5 prior team games, else 0).
- Skater baseline lam0 = (pts_season + 10*prior_rate)/(gp_season + 10); prior_rate = previous season pts/GP if >= 20 GP in dataset, else position-group (F/D) mean of prior season (2023-24 uses 2023-24 expanding position mean). Eligible: >= 5 prior same-season games with TOI > 0, and the game's TOI > 0.
## Model
Poisson GLM, offset log(lam0): log lam = log lam0 + a + b1*GQ + b2*BK (challenger) vs log lam0 + a (baseline). Opponent-goalie only; no other terms.
## Primary endpoints (full-season walk-forward; game-cluster bootstrap 10,000, seed 20261217; positive = challenger better)
- H1: fit 2023-24 -> test 2024-25; H2: fit 2023-24..2024-25 -> test 2025-26. Metric: mean per-player-game Poisson log-likelihood gain (challenger - baseline). Secondary: binary log-loss gain at 1+ and 2+ points.
- Freeze: refit on 2023-24..2025-26, write frozen_goalie.json and COMMIT before any 2026-27 or Kalshi scoring.
## Secondary endpoints (frozen coefficients)
- H3: 2026-27 box scores to Dec 16, same metric.
- K1: Kalshi forward-tracker NHL player_points rows (src=live, LAST pre-tip quote per ticker-side, native results, health_rows_last.csv.gz of this nightly): Brier(ask') - Brier(ask); K2: Brier(p') - Brier(served cal_p). p' : invert YES prob P(X>=k)=1-PoissonCDF(k-1;lam) to lam, multiply by f = exp(b1*GQ + b2*(BK - mean BK in fit data)), recompute; NO side = 1 - YES. Clip [.001,.999]. Game-cluster bootstrap.
- Diagnostics (not in Holm): log-loss versions; two-sided slope of (y - ask) on log f (does the market under/over-react to the goalie?); BK=1 subset.
## Decision rule
Holm across {H1,H2,K1,K2}, alpha .05. Positive only if H1 and H2 both improve with CI excluding 0 AND b1 has the same sign in both folds AND (K1 or K2) improves with CI excluding 0 and Holm p < .05. Even then: frozen forward candidate only (>= 30 post-freeze dates / >= 100 games, V4-style gate), not a live promotion. Otherwise negative result. No live model, daemon or DB touched; no bets.
