# Model scoreboard

2026-10-20 P0 review. Lower log loss is better. Holdouts were previously examined; diagnostic only.
CV alone selected independent P0 families; 2026 live labels did not tune candidates.
All markets remain paper-only: no matched executable-contract/provenance proof of sportsbook superiority.
NBA/NHL scores average pseudo + fixed lines; NFL primary scores use pseudo lines (WR6: 5.5).
Live windows use cached outcomes, independently unverified; NBA has only 63 eligible player-games.

| Sport / market | Chosen family | CV LL | Holdout LL | Live LL (n) |
|---|---|---|---|---|
| NBA / player_points | v3_glm_empirical | 0.3592 | 0.3583 | 0.3516 (63) |
| NBA / player_rebounds | v3_glm_empirical | 0.4243 | 0.4215 | 0.4231 (63) |
| NBA / player_assists | v3_glm | 0.3420 | 0.3441 | 0.3092 (63) |
| NBA / player_threes | v3_glm | 0.4491 | 0.4500 | 0.4312 (63) |
| NBA / player_points_rebounds_assists | p0_minutes_rate150_nb2_empirical | 0.3204 | 0.3202 | 0.3066 (63) |
| NHL / player_shots_on_goal | v3_glm | 0.5013 | 0.4960 | 0.4953 (5039) |
| NHL / player_points | v3_glm | 0.4746 | 0.4789 | 0.4787 (5039) |
| NFL / targets6 | p0_v2_ensemble_no_dvp | 0.4477 | 0.4178 | 0.4868 (652) |
| NFL / player_receptions | p0_lightgbm_no_dvp | 0.6602 | 0.6404 | 0.6542 (1014) |
| NFL / player_reception_yds | p0_v2_glm_no_dvp | 0.6682 | 0.6618 | 0.6732 (1014) |
| NFL / player_pass_yds | p0_v2_glm_no_dvp | 0.6831 | 0.6781 | 0.7004 (170) |
| NFL / player_rush_yds | p0_v2_ensemble_no_dvp | 0.6726 | 0.6626 | 0.6492 (395) |

## Games

| Sport / market | Chosen | Holdout LL | Live LL |
|---|---|---|---|
| NBA / h2h | glm | 0.6036 | — (not evaluated) |
| NBA / spreads | elo | — | — (not evaluated) |
| NBA / totals | elo | — | — (not evaluated) |
| NHL / h2h | glm | 0.6886 | — (not evaluated) |
| NHL / spreads | elo | — | — (not evaluated) |
| NHL / totals | lgbm | — | — (not evaluated) |
| NFL / h2h | glm | 0.6455 | — (not evaluated) |
| NFL / spreads | elo | 0.6952 | — (not evaluated) |
| NFL / totals | elo | 0.6954 | — (not evaluated) |

NFL receptions fails the prespecified shuffled-label check (gain 0.0224 > 0.02); unconfirmed and runtime blocked.

## NFL v4 skepticism check

Pre-2026 base refits, frozen angle coefficients; 2026 only used as a confirmation veto.
V4 retains DvP/market-feature ancestry and is not the selected independent P0 deployment.
| Market | v2 live LL | v3 challenger live LL | v4 live LL | V4 confirmation |
|---|---|---|---|---|
| player_reception_yds | 0.6693 | 0.6956 | 0.6522 | point-loss confirmed |
| player_rush_yds | 0.6490 | 0.6763 | 0.6369 | point-loss confirmed |

## Limits and gates

NBA inferred target-game absences and NHL unverified current goalie identities are excluded from P0 fits.
NHL SOG shrunk shots/60 × L5 TOI, opponent and rest ablations are compared to clean v3 GLM.
NBA EWMA half-life 10, cumulative minutes × rate tau 0/150/300, and directly modeled joint PRA are evaluated.
NFL DvP and sportsbook total/implied-total inputs are excluded; share/attempts challengers use actual earlier team pass attempts.
Chosen-family OOF arrays, calibration comparisons and leakage diagnostics are retained under artifacts/p0/.
Power/Shin, exact push masses, distribution line conversion and immutable replay fixtures are tested.
Confidence is Unknown without validated uncertainty; predictive outcome SD is not estimation uncertainty.
Bootstrap/refit and chronological identity/Platt/isotonic tools require forward coverage before runtime promotion.
Sparse per-market blending retains explicitly labeled unvalidated defaults; no fabricated learned weight.
Missing historical publication times prevent news/availability proof. No confirmed-absence rotation fit is claimed.
Game models retain the existing unproven market-edge verdict; daily game forecasts use their saved selected H2H families.
Free keyless feed implementation plan: docs/FREE_ODDS_PLAN.md. No odds collection performed here.
