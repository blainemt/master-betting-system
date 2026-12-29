# Exp 90 byproduct — model_p ≥ 0.999 saturation trace (2026-12-01 ~6:30 PM PT)

Read-only. No model code changed. 154 / 62,442 k_legs rows have model_p ≥ 0.999 (153 NBA exact 1.0; 1 NFL at 0.999086). All 153 NBA rows are side=NO, direction=Less.

## Root cause
`models/v2/nba/predict_daily.py` `run()` lines 128–136, when `participation_semantics` is off, sets `mu=0` for `injury_status == 'Out'` and writes `{'mean':0., 'pmf':[1.]}`. `models/v2/nba/verify.py` line 36 asserts that. The paper-trial join (`_build_day1.py` `pmf_yes` / `build_candidates` lines 61, 216–218) then does `model_p_no = 1 - P(yes) = 1.0`. Participation review would reject a zero point mass, but these frozen exports have no `participation_schema`.

All 153 NBA rows match that point mass in the day's `forecasts_frozen/nba_*.json`. 12 player-days, 11 players: Egor Demin, Jaylon Tyson, Tyler Herro (Nov 11); Jalen Suggs (Nov 13); Scottie Barnes (Nov 15); Pelle Larsson, Walker Kessler (Nov 18); Trey Murphy (Nov 20); Ty Jerome (Nov 21); Jaylon Tyson (Nov 23); Austin Reaves (Nov 27); Grayson Allen (Nov 28).

k_legs `injury` often says Available/Questionable/Probable because the builder prefers `latest_injuries` over the forecast's Out tag. Projected minutes are still ~20–32; only the PMF was zeroed.

## Example rows
- `KXNBA3PT-26NOV11BKNNOP-BKNEDEMIN8-1` Egor Demin, NO / Less 1+, ask 0.26, model_p=1.0, y=0 (lost). Forecast: injury Out, mean 0, pmf [1.0], proj_min 24.5. k_legs injury: Available. Same player-day also saturates the 2+, 3+, and 4+ NO rungs (asks 0.43 / 0.70 / 0.87).
- `KXNBA3PT-26NOV11CLENYK-CLEJTYSON20-1` Jaylon Tyson, NO 1+, ask 0.32, model_p=1.0, y=0. Forecast injury Out; k_legs injury Questionable.
- `KXNBA3PT-26NOV15NYKTOR-TORSBARNES4-*` Scottie Barnes, Nov 15, forecast injury Out, pmf [1.0], proj_min 32.6.

The 69 legs with ask ≤ 0.50 hit 31.9% vs 29.7% ask. Do not rank or size on raw model_p ≥ 0.999. The NFL Jennings row (0.999086) is not this path.
