# Experiment prereg — NBA recent form split into role change (minutes) vs same-role hot/cold streak (rate), vs real Kalshi asks
Written 2026-12-16T01:05:17-08:00 (PT). Freeze = first commit containing this file. Nothing below has been fit or scored. Author: Grok Bot nightly deep pass (Codex CLI: "usage limit ... try again at Jan 9th, 2027 5:40 PM", checked 1:01 AM PT Dec 16).
Backlog: P6 / B-FORM-01 / B-FORM-02 / X-15 (recent form + minutes/usage slope, split by role change vs same-role hot streak, two-sided, half-lives 2/4/8). Status before tonight: untested vs Kalshi for NBA. Not duplicated: grok round 027 tested NHL player recent form at the leg level (Kalshi-listed games only); Dec 11 nightly tested vacated teammate usage (different feature).

## Feature (inputs only from same-season appearances on strictly earlier dates; appearance = minutes > 0)
- Eligible player-game: >= 10 prior same-season appearances.
- Season baseline S = mean stat over all prior appearances; season minutes Mbar = mean minutes; season rate r = sum(stat)/sum(minutes).
- Half-life h in {2,4,8} appearances, weights 0.5^(k/h), k=0 = most recent prior appearance. EM_h = weighted mean minutes; ER_h = weighted sum stat / weighted sum minutes.
- MF_h = (EM_h - Mbar) * r   (role/minutes change, priced at season efficiency)
- RF_h = (ER_h - r) * EM_h   (same-role hot/cold streak in per-minute production)
- Target y = stat - S. Stats: pts, reb, ast, 3pm.
## Fit (history only, before any 2026-27 or Kalshi scoring)
- data/nba_factors/player_features.pkl seasons 2023, 2024, 2025 (= 2023-24..2025-26 regular seasons).
- Per stat: OLS y ~ 1 + MF_h + RF_h on 2023+2024 for each h; pick h with lowest MSE on 2025. Then refit chosen h on 2023-2025; report per-season coefficients for sign stability. Freeze (a, c_MF, c_RF, h) in frozen_form.json and commit BEFORE any 2026-27/Kalshi scoring. Shift = c_MF*MF + c_RF*RF (intercept NOT applied).
## Endpoints (Holm across 12, alpha .05; 10,000 game-cluster bootstrap, seed 20261216; negative = shift better)
- E1-E4 held-out 2026-27 player-games (ESPN box scores Oct 20 - Dec 15 2026): MSE(y - shift) - MSE(y), per stat.
- E5-E8 Kalshi: forward-tracker NBA prop rows (src=live, LAST pre-tip quote per ticker-side, Dec 3-15 PT, native results): Brier(p') - Brier(served cal_p), p' = Phi(Phi^-1(p) + sgn*shift/sigma), sgn +1 YES (stat >= X), -1 NO; sigma = sd of last 10 appearances, floors pts 3, reb 1.5, ast 1.2, 3pm 0.8; clip [.001,.999].
- E9-E12 same rows: Brier(ask') - Brier(ask), same shift on the ask (does the market under-react to form?).
- Secondary (not in Holm): log loss of the same contrasts; MF-only and RF-only shifts on the ask; two-sided directional slope of (y - ask) on z = sgn*shift/sigma (negative slope = market OVER-reacts to form, i.e. fade); role-change subset (|MF| top quartile) vs streak subset (|RF| top quartile).
## Decision rule
Positive only if E5-E8 or E9-E12 Brier CI excludes 0 on the improving side with Holm p < .05 AND the held-out E-test for that stat improves (same sign). Even then: frozen forward candidate only (>= 30 dates / >= 100 post-freeze games like the calibration gate), not a live promotion. Otherwise negative result. No live model, daemon or DB changed; no bets.
