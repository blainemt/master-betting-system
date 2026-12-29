# Overlap audit (2026-11-30, before scoring)

Paper-only. This folder is the Model Researcher quant-models track. Do not write into or rewrite files in:

- `research/form_matchup_2026-11-30/` (another executor: hot/cold and player-matchup coefficients)
- `research/alt_factors_2026-11-30/` (another executor: coaching / fatigue / blowout on alt lines)
- `research/cbb_track_2026-11-30/` (another executor: NCAAB pregame track)
- Strategy Lab's NBA 70-80% over-confidence test and the IDEA-60 forward look
- Frozen PREREGs: `research/model_continuous/holdout_2026-11-29/PREREG.md`, `research/model_continuous/live_clock_2026-11-29/PREREG.md`
- `data/cbb/*` shared files; `data/engine/alt_ladder_v1.json` (frozen R_prod); `engine/alt_ladder.py`; Bet Placer; sizing; live daemons; `supervisor.sh`

## Prior work we must not redo blindly

- Frozen R_prod (`data/engine/alt_ladder_v1.json` `leg_prob`): NBA prop `p = 0.13*model + 0.87*ask`, NHL prop `0.35`, NFL and all game lines `w=0` (ask only); raw model `p >= 0.95` treated as missing → ask. Promoted 2026-11-28. Do not change it.
- `engine/alt_ladder.py` already has a pairwise same-game term `j = pa*pb + rho*sqrt(pa(1-pa)pb(1-pb))` clamped to Fréchet bounds, with fitted `rho` on slates `< 2026-11-09` (prop-prop rho was negative and is not credited in production). Not rewritten here.
- `research/model_shrink/` (2026-10-28): a different shrink toward market; verdict was `rejected_candidate`. Different sample and rule. This track is a new prereg vs real Kalshi asks.
- Strategy Lab Exp 5 (`EXP5_RESULTS.md`): same-game correlation versus maker pricing; verdict NOT CONFIRMED. Different target (maker fill ratio, not joint calibration vs realized all-hit).
- Strategy Lab Exp 45: reported a game-level miss dispersion ratio of 1.465 on NBA YES 0.70-0.85 sides, Exp 43 cache, dates Nov 6-30 (includes the barred Nov 28-29 window). Claim is UNVERIFIED for this track. Recompute with the same formula, excluding Nov 28-29, as a diagnostic only.
- Strategy Lab `exp47_samegame_copula_calib.py` exists (Gaussian copula + ask calibration on Exp 43 cache, train Nov 6-19, test Nov 20-30). That test window includes Nov 28-29, which we are barred from using to fit or choose a rule. We do not run, edit, or adopt Exp 47. This track uses `k_legs.parquet` (has `model_p` and timed asks), a different split (train through Nov 21, eval Nov 22-27), and keeps Nov 28-29 closed.
- `engine/parlay.py` already implements fractional Kelly (default 1/4, 1% cap) under an independence / simultaneous-bet assumption. No production sizing change. Paper shadow replay only.
- `k_legs.parquet` has no asks above 0.90 (`ask` max = 0.90). Any 0.90-0.99 calibration claim is blocked-no-data in this file.

## Sample inventory

See `SAMPLE_INVENTORY.md` (counts and coverage only; no hit rates). Headline: no pre-2026-27 Kalshi prop asks on disk. Usable priced+graded `k_legs` are 59,874 legs, 261 games, 2026-11-06 through 2026-11-27, all with `tts_h > 0`. Nov 28 rows in `k_legs` (2,568) are excluded. Nov 29 is absent from `k_legs`.
