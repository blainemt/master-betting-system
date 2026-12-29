# Projection workstream pre-registration — 2026-10-21 (written and committed before any result below is computed)

Thesis under test: we can predict a player's stat better than the closing prop line. Prior evidence: production families lose to the close on Brier/log loss in all 9 sport-markets; market-anchored residuals gained only ~0.1–0.2% log loss. This study diagnoses why and attacks the largest error component.

## Markets (9, fixed)
NBA points, rebounds, assists, threes; NHL points, shots on goal; NFL receptions, receiving yards, rushing yards. Lines and prices: data/odds_hist.db only (cached; zero Odds API spend). Outcome joins reuse odds_hist.eval.contracts (same join policy as the prior evaluation).

## Walk-forward discipline
Every model (opportunity, rate, distribution, blend) is fit only on games strictly before the test date's season block; refits are monthly (NBA/NHL) or weekly (NFL) on strictly earlier dates. No full-season aggregates, no post-game injury corrections leak backward.
- Primary test block: last completed season with lines (NBA 2025-26, NHL 2025-26, NFL 2025) plus NHL 2026-27-to-date as a fresh block.
- Secondary: the prior season (NBA/NHL 2024-25, NFL 2024).
- Honesty note: the primary blocks were already examined by earlier v2/v3 work, so they are not blind. Only the NHL 2026-27 block and future forward data are untouched.

## Part 1 — error decomposition (descriptive, no go/no-go)
Stat = opportunity × rate (NBA minutes; NHL TOI and PP TOI where available; NFL offensive snaps / routes proxy / targets for receiving, carries for rushing). For each market report, on the test blocks:
1. MSE of the full projection; MSE when the realized opportunity replaces projected opportunity (oracle opportunity); MSE when a realized-rate oracle replaces the projected rate. Opportunity share = drop in MSE from oracle opportunity.
2. Projected-opportunity error (MAE/RMSE, bias, DNP/zero-opportunity misses) for each candidate opportunity model.
3. Distribution error: log loss of P(over line) from our mean with (a) the production distribution, (b) a dispersion fitted walk-forward (NegBin / empirical residual quantiles), versus the market. This separates mean error from shape/calibration error.
4. Public projections (RotoWire projected minutes, DailyFaceoff lines/PP units) are compared only where historical captures exist; they do not exist for past seasons, so that comparison is forward-only and reported as such.

## Part 2 — opportunity models (compared on the same rows)
Baselines: last-N mean, EWMA (half-lives 3/5/10 games), ridge on lagged opportunity + context. Challenger: XGBoost on the same features plus context — rest/back-to-back, home/away, team and teammate absences known before the game (from prior-game participation only; no post-hoc injury report), recent role change, blowout risk proxy (from the closing game spread/total where available pregame, else team strength differential), coach/team rotation depth, NHL PP-unit membership proxy (recent PP TOI share / PP points share), NFL route-participation proxy (snap share × pass rate) and target share. Model selection on the secondary block only; the primary block is scored once per frozen candidate.

## Part 3 — scoring vs the close (confirmatory)
Candidates per market (fixed list): C1 = new full projection (best opportunity model × walk-forward rate, walk-forward dispersion) → P(over); C2 = market-anchored blend logit(p)=a+b·logit(p_mkt)+c·z with z=(proj−line)/σ̂, coefficients fit on strictly earlier dates. p_mkt = no-vig median across books of the latest pregame snapshot for that player/line.
Metrics: Brier and log loss vs p_mkt with date-clustered 95% CI (paired); paper bets at the median book price when |p − p_mkt| ≥ 0.03 on the better side, one bet per player-market-game at the modal line; ROI with date-clustered bootstrap 95% CI (5000 reps, seed 20261021).
GO for a market requires ALL of, on the primary block: (i) log-loss improvement vs market with clustered 95% CI lower bound > 0 and Benjamini–Hochberg q < 0.05 across the 18 (market × candidate) tests; (ii) ≥ 200 paper bets; (iii) ROI CI lower bound > 0 at the median book price; (iv) the same sign (improvement and ROI > 0) on the secondary block. Anything else = NO-GO, logged in research/NEGATIVE_RESULTS.md.

## Part 4 — consequences
GO: ship as a new versioned model (new version id; existing forecasts and pick_log rows untouched) and a paper angle tagged `paper:projection_v4_<market>`, still subject to forward CLV tracking. NO-GO: negative results logged, nothing shipped. Opportunity-model improvements that reduce projection error but do not beat the close are reported as such and not wired into betting.
