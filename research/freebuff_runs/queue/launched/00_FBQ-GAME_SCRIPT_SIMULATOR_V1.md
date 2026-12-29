# 00_FBQ-GAME_SCRIPT_SIMULATOR_V1: Full Game-Script & Positive-Correlation Simulator (NBA, NFL, NHL, MLB)

## Mandate (Blaine Direct Order, Dec 27 2026 9:45 PM PT)
Build **way better game simulations** that model actual game physics and shared latent drivers so **positive correlations** (QB yards + WR yards, PG assists + scorer points, ace pitcher + Under, elite goalie + Under) and **tail risks** (NBA 4th-quarter blowout benching, NFL trailing pass-heavy scripts, MLB pitch-count/bullpen hooks) emerge naturally instead of leg-by-leg approximations.

## Architecture to Build & Walk-Forward Test (Offload Heavy MC to Agent37 / Runpod GPU)
1. **NBA Quarter-by-Quarter Game-Script Simulator:**
   - Shared latent game factors per simulated game: pace/possessions, team offensive/defensive efficiency shocks, foul-trouble/whistle rate, and margin trajectory by quarter.
   - **Explicit 4th-quarter blowout benching rule:** When simulated Q3/Q4 margin exceeds threshold (e.g. 16–22+ pts), starter minutes dynamically truncate and bench usage rises — directly predicting when "92%" star floors actually bust!
   - **Positive correlation coupling:** Point guard assists coupled to teammate made FGs; high-pace tight-spread scripts lifting both teams' scoring floors jointly.
2. **NFL Drive-Level Game-Script Simulator:**
   - Simulate score state by quarter -> dynamic pass/run play-calling shift (leading favorite runs heavy -> RB yards/attempts; trailing underdog throws 40+ times -> QB + WR1/TE receiving yards).
   - Explicitly model key-number margin clustering (3, 7, 6, 10, 14) and QB+WR1/TE positive correlation.
3. **NHL Goalie + xG + Line-Stack Simulator:**
   - Confirmed starting goalie save-rate draw + team 5v5 xG + special-teams PP1 correlation (Center assists + Winger points/SOG) + empty-net late-goal dynamics -> calibrated extreme tail totals (Under 8.5 / 9.5) and goalie+Under stacks.
4. **Validation & Kalshi Evaluation (Strictly Walk-Forward, max_date <= 2026-12-26):**
   - Compare Simulator joint & marginal probabilities (10,000–100,000 paths/game via Agent37 Tier 2 or Runpod GPU) against: (a) naive independent leg math, (b) current leg-level model, and (c) **real historical Kalshi pregame asks & combo quotes**.
   - Measure: marginal 85–95%+ calibration (Brier, ECE, tail-bust AUC), **positive-correlation SGP joint hit rate vs. market pricing**, and forward out-of-sample ROI after real Kalshi fees (`0.07*P*(1-P)` taker / `$0` maker).

## Strict Guardrails
- NEVER touch `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, or live production models.
- Read-only `data/odds_hist.db` (`?mode=ro`, `PRAGMA query_only = ON`) + existing research parquet/JSONL files only.
- Hard cutoff: `max_date <= 2026-12-26` (0 Dec 27+ or Dec 28–Feb 25 holdout rows).
- Offload all heavy Monte Carlo/training to Agent37 (`agent37_runner.py`) or Runpod GPU — keep local box RAM >= 3 GiB free.
- Log all variants in the multiple-testing ledger. Save code & report under `/workspace/master-betting/research/game_sim/` and `/workspace/master-betting/research/freebuff_runs/outputs/game_script_simulator_v1.md`.

## 1Q & 1H Extension (Dabble 16-Leg & Kalshi — Blaine Dec 27, 9:46 PM PT)
- Explicitly output **1st Quarter (1Q)** and **1st Half (1H)** simulated player-prop and total distributions (NBA Q1/1H starter-rotation minutes & usage, NFL 1Q/1H scripted-drive volume, NHL 1P fresh-goalie/zero-empty-net distributions).
- Test whether 1Q/1H high-probability floors beat full-game floors on hit rate & calibration by eliminating Q4 blowout benching, and evaluate suitability for **Dabble 16-leg slips** and Kalshi 1Q/1H markets.
