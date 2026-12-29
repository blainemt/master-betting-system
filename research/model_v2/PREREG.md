# Pre-registration: live estimator v2 (written 2026-10-21 ~20:35 PT, before PHX@POR, GSW@LAL, SAC@LAC were final)

At the time of writing, DAL@HOU was final (props only). The other three games were at halftime or in the 2nd quarter. I had not looked at any outcome-vs-estimate comparison. This file is committed before grading.

## Data
- `data/live_snipe/scans_2026-10-21.jsonl`: every row the scan loop logs until all games are final. Dedupe on (scan_ts, ticker).
- Keep a row only if 0 < bid and ask < 0.995. Mid = (bid+ask)/2.
- Outcomes come from the final ESPN box score. A prop hits if final stat >= strike. A spread hits if the team's margin > floor_strike. A total hits if the total > floor_strike. A KXNBAGAME leg hits if the team wins.

## Metrics
- **Primary: market-weighted log loss.** Each unique ticker gets total weight 1, spread evenly over its scans, so markets scanned 60 times don't dominate. Brier and row-weighted log loss are secondary.
- **Betting metric:** on rows where est − ask >= 0.03 (the rule the combo builder used), realized hit rate vs mean ask, i.e. realized ROI per $1 at the ask, market-weighted.
- Each metric is reported separately for props (pts/reb/ast/tpm) and game lines (spread/total/ML).

## Candidate models (fixed now)
- M0: current `est`.
- M1: Kalshi mid.
- M2: logit blend σ(w·logit(est) + (1−w)·logit(mid)). w comes from a grid of 0..1 in 0.05 steps, fit separately for props and for game lines.
- M3 (game lines only): recompute est from logged fields with the leader-shrink term removed and sd multiplied by k ∈ {1.0, 1.25, 1.5, 1.75, 2.0}, then blend with mid as in M2. k and w are fit jointly.
- M4: logistic recalibration σ(a + b·logit(est) + c·logit(mid)), fit by ridge-free MLE.

## Validation
- Leave-one-game-out (LOGO): fit on the other games, score on the held-out game. That gives 4 folds for props and 3 for game lines.
- Game-line outcomes are effectively 3 final margins and 3 final totals, so any game-line conclusion is n≈3 and is labeled anecdotal.

## Ship rule
A new estimator becomes the scan default for a kind only if its pooled LOGO primary metric beats both M0 and M1, AND it beats M1 in a majority of held-out games. Otherwise it ships behind a flag (`--est v2`) and the default stays as is. If nothing beats M1, the recommendation is to treat the market mid as the estimate and require est − ask edges only from information the market can't yet price.
