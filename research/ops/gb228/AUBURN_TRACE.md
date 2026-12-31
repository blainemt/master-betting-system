# Auburn projection trace (N-20261230-01) — GB-228, Dec 31 2026

## Symptom
Dec 30 CFB LOU@AUB: the model projected Auburn 22.0 points vs a market main line of 34.5. That gap made Auburn team-total/spread legs look like huge-edge plays.

## Source
- Cache: data/model_gate_cache/gamelines_cfb_2026-12-30.json, LOUAUB home(AUB)=22.01, away(LOU)=30.12.
- Model: CFB artifact joint-team-scores-recovery-v1 (ridge), training_cutoff 2024-01-08, n_train 976.
- Home/away orientation checked and correct (AUB home), so this is not a join or orientation bug.

## Cause (feature contributions to the AUB projection, intercept 30.47)
| feature | z | contribution |
|---|---|---|
| away_n (games played) | +1.68 | -3.52 |
| away_allowed | -1.13 | -3.23 |
| away_scored | +1.85 | -1.69 |
| away_rest (capped 14) | +2.48 | -0.83 |

1. **Out-of-range bowl-season features.** Games-played and rest-day counters were 1.7–2.5 SD outside the training distribution, and the stale 2023-trained linear model extrapolated them. The counters alone cost about 4.4 points.
2. **No opt-out or injury information.** Louisville was missing about 8 starters. The model treats LOU's 2026 form (scored 37.2, allowed 23.4) as intact. AUB's 2026 averages were 29.1 scored / 23.8 allowed.
3. Other Dec 30 large gaps from the same failure class: CFB PSU@UK spread gap 13.5 (edge .265), PSU team total gap 7.5 (edge .256); NCAAB USF 12.2, RMU 10.6, OAK 7.1 (edge ~.24).

## Fix
research/live_snipe/projection_sanity.py (projection_sanity_v1, flag MB_PROJECTION_SANITY, default ON) runs inside mandatory_model_gate.check_leg for every sport. A leg is rejected with "implausible_projection: ..." when the side-first projection vs main line gap exceeds a per-sport/market limit (nba 9/9/14, ncaab 10/9/14, ncaaf 10.5/9.5/14, nfl 8.5/7.5/11, nhl 1.5/1.25/1.75, mlb 2.5/2.0/3.0 for spread/teamtotal/total; period markets scaled) or when main-line edge > 0.25.
Thresholds were set a priori (about 3x typical model-vs-close noise per sport). Dec 30 falls in the holdout (Dec 28 2026–Feb 25 2027), so it was used only to trace the bug, never to tune thresholds.

## Follow-ups (not done here)
- Retrain or refresh the CFB score model on 2024–2026 seasons; clip the n/rest features to their training range.
- Add opt-out/injury availability as a CFB bowl feature.
- Dec 31 dry run: 1 leg flagged (NCAAB UCSD spread, projection -14.7 vs line 1.5). It also failed recal, so the pool is unchanged.
