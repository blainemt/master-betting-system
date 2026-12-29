# IDEA-211 PREREG / FREEZE — same-player joint simulator, forward-only (paper only)

Frozen Dec 3 2026 ~12:15 AM PT, BEFORE any scoring. No pre-Dec 3 Kalshi leg was scored with this simulator.

## What is frozen (hashes in `SHA256SUMS`)
- `fit.py` — fit on research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet only (sha256 c35a825d…7ef1), data through Pacific date 2026-11-30. prepare.py NOT run.
  Rolling-origin: each game predicted only from earlier games, fit dates Nov 5-30 (3,824 player-games with >= 3 prior games).
- `params.json` — H = 10-game half-life, K = 60 minutes shrink prior (smallest grid value; boundary noted), v_g = 0.0047 (shock shared by all stats),
  v_s = 0 (no extra shared scoring shock: 3PM/2PM/FTM residual covariance given minutes was ~0, -0.0014), own-shock variances 3PM 0.053, 2PM 0, FTM 0.262, REB 0.020, AST 0.038; minutes s0 = 3.23.
  PTS = 3*3PM + 2*2PM + FTM; minutes ~ Normal(EW mean, sqrt(EW var + s0^2)) clipped [0, 48]; counts Poisson-Gamma.
- `player_states.parquet` — 484 player states as of end of Nov 30 (not updated afterwards: no box collection, prepare.py forbidden). Staleness over 14 nights is a declared handicap.
- `sim.py` — simulator, Kalshi player-code matcher, 20,000 draws per pair, seed = crc32 of the pair key.
- `score_forward.py` — forward scorer with gate.

## Forward test (the only look)
- Sample: settled NBA KXNBAPTS/3PT/REB/AST markets for games dated >= 2026-12-03; first 14 forward nights with settled markets (~Dec 16-17). Sample id `idea211_fwd_dec03_14n`.
- Gate: until 14 nights are settled the scorer prints WAITING and writes/logs nothing. After the one look it refuses to rescore.
- Pairs: NO side at 1 - yes_bid in [.80, .90]; per (player, game, family) the rung nearest .85; all cross-family pairs of the same player.
- Predictions for "both legs win": INDEP a1*a2; PAIR a1*a2*L (Exp 153 NO .80-.90: PTS+3PT 1.075, PTS+REB 1.023, other pairs 1.008); SIM a1*a2*lift_sim. Clipped to [0.001, min(a1, a2)].
- PASS requires all of: late half (forward nights 8-14) log-loss gain SIM vs INDEP with game-clustered 95% CI lower bound > 0 (2000 draws, seed 20261203);
  same vs PAIR; predicted PTS+3PT lift (all 14 nights) inside the realised Exp 153 interval [1.055, 1.097].
- Exclusions counted: DNP/scalar settlements, unmatched player codes, missing pre-start candles.
- Two looks registered (gain vs INDEP, gain vs PAIR). No retuning after the look. Paper only; nothing promoted without the existing promotion rule.
