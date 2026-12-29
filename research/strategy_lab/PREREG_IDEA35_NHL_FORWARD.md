# PREREG: IDEA-35, NHL de-vig calibration layer, forward nights (RESEARCH / PAPER ONLY)
Frozen by Strategy Lab at **2026-11-29 06:26:30 PST** (America/Los_Angeles). The commit that adds this file is the proof of order.
- Nothing here changes the live model, the engine, picks, the builder or Bet Placer.
- No forward data existed at freeze time: Nov 28 paper-trial leg grades are absent; days/2026-11-28/grades.json is a Day-1 placeholder.

## Frozen layer
- **PRIMARY:** the refit on all NHL nights ≤ Nov 27 (exp15_idea35_results.json `refit_le_11-27`).
  - **a = 1.2661, c = −0.1877.**
  - fitted_p = sigmoid(a·logit(p_dv) + c).
- **SECONDARY:** the Nov 20 freeze from Exp 13, a = 1.1908, c = −0.1406. It is scored the same way and reported, but it is not decisive.
- **Why the refit is primary:**
  - It uses 122 games instead of 72.
  - Every forward night is out of sample for it.
  - The Nov 20 freeze put only about 10 legs per night in the ≥ 1 pt bucket (168 over 16 nights), which would make 300 forward legs take about 30 nights.
  - The refit's in-sample count is about 28 per night (447/16). That is an upper bound because it is in-sample, so the leg count is uncertain.
  - The cost: the refit includes the Nov 21–27 data that motivated the idea. The forward test is what settles that.

## Universe (exactly Exp 13/15 NHL)
- Source: paper-trial leg_grades, data/paper_trial_2026-11-06_to_2026-12-05/days/YYYY-MM-DD/leg_grades*.json.gz, loaded with research/strategy_lab/exp11_idea32_under.py `load()`.
- Filters:
  - market starts with 'PROP'
  - both sides quoted
  - YES graded win/loss
  - league nhl
  - model_p present (as in Exp 13)
- **Forward nights:** dates **≥ 2026-11-28** (neither coefficient set used them). A sensitivity check excluding Nov 28 is also reported.
- Favourite = the side with de-vig p_dv = ask/(yes_ask+no_ask) ≥ .5.
- Voids and ungraded legs are dropped and counted.
- Prices are the paper-trial build-snapshot asks (~11 AM PT), not the close.

## Primary metric
- Edge = fitted_p − raw ask of the favourite side.
- **Top bucket = edge ≥ 1 pt (0.01).** Secondary buckets: ≥ 2 pts, ≥ 3 pts, the complement (< 1 pt) and all favourites.
- Per bucket: n, games, nights, mean(hit − raw ask), with a game-clustered bootstrap 95% CI (2,000 draws, cluster = date + ticker event segment) and a night-clustered CI.
- Calibration check: refit a,c on forward nights only, with a cluster sandwich SE, and report the 95% CI of a.
- Log loss of fitted_p vs raw de-vig and vs raw ask on forward legs, with game-clustered CIs.

## Decision rule (fixed now)
- **No verdict before ≥ 10 forward NHL nights and ≥ 300 top-bucket legs.**
- **Supported** only if top-bucket hit − raw ask ≥ +1 pt with the game-clustered CI > 0.
- **Kill** if either holds:
  - the forward-only fitted a has a 95% CI that includes 1.0; or
  - the top-bucket mean is within its mean half-spread of 0.
- Even if supported, this is a note to Model Researcher (a calibration feature), not a change Strategy Lab makes. It does not override "our model decides".

## Known limits at freeze
- The paper trial ends 2026-12-05, so at most 8 NHL nights are available (Nov 28–Dec 5). Reaching 10 nights needs the trial, or an equivalent snapshot-and-grade process, to continue. If it does not, this prereg ends **undetermined**, not passed.
- Baseline on the same split (not evidence): with the Nov 20 freeze, the Nov 21–27 top bucket was +0.50 pts [−5.62, +6.54], n=70, 34 games. No leg cleared 2 pts.
