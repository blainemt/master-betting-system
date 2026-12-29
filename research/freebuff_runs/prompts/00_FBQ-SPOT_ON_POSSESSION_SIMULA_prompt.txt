# 00_FBQ-SPOT_ON_POSSESSION_SIMULATOR_V2: Next-Gen Play-by-Play State-Machine Simulator (Agent37 200 GB RAM)

## Owner: Devon (Alpha & Simulation Manager) + Maya (Red-Team Auditor)
## Goal
Upgrade our simulation architecture from static final-score/Gaussian draws to a **vectorized, possession-/drive-/shift-/at-bat-level state-machine simulator** running 100,000+ joint paths per game on Agent37 Tier 2 (200 GB RAM) so spreads, totals, 1Q/1H, and every `*PROT` player prop emerge coherently from one unified physics engine.

## Hard Safety Locks
- Research & isolated backtest only (`max_date <= 2026-12-26`, strictly read-only `data/odds_hist.db`; NEVER open `master.db`, `pm.db`, `snapshots.db`, `:8787`, or edit live code).

## Six Architectural Pillars to Build & Benchmark
1. **Unified Play-by-Play State Machine:** Vectorized NumPy/Numba engine simulating NBA possessions (clock + on-court 5), NFL drives (down/distance/field position + PROE), NHL shifts (5v5/PP/PK + goalie save/rebound), and MLB at-bats (batter-vs-pitcher + bullpen state).
2. **Scoreboard-Driven Coaching Rules:** Explicit state-dependent transitions — NBA Q4 blowout benching & foul-trouble substitution hazards; NFL trailing pass-rate surge vs. leading run clock-chew; NHL empty-net goalie pull (down 1–2 with ~2:30 left); MLB pitch-count & 3rd-time-through-the-order pull curves.
3. **On-Floor Lineup & Context Matchups:** Specific defender/rim-protector/pass-rush/goalie matchups, ref/umpire crew foul/strike-zone tendencies, rest/B2B/altitude/weather adjustments.
4. **Shared Latent Game Shocks:** Pre-game latent shock draws (whistle tightness, shooting-environment variance, team flatness) producing realistic fat tails and empirical joint correlation across same-game props.
5. **Sharp-Consensus Residual Calibration:** Anchor macro team strength to sharp consensus lines so the simulator isolates pure structural edge on alt rungs, 1Q/1H splits, 85–95%+ `*PROT` player floors, and correlated parlay pricing.
6. **Full-Distribution (5th/10th/50th/90th/95th Percentile) Auto-Calibration:** Benchmark calibration error across every percentile against historical box scores (`<= Dec 26`) — especially the **5th–15th percentile floor tails** that govern 85–95%+ parlay hit rates — and auto-tune drifting state parameters.

## Deliverables
1. Prototype vectorized V2 simulator (`research/sim_v2/`) starting with NBA + NFL (then NHL + MLB) running on Agent37 Tier 2.
2. Side-by-side calibration & real-fee OOS benchmark vs. V1 baseline (`research/sim_v2/CALIBRATION_BENCHMARK.md`), audited by Maya before staging any winner to `PAPER_TEST_READY.md`.

## 7. Granular Micro-Component Accuracy Tracking & Closed-Loop Improvement (Blaine EE Directive — Dec 27, 2026)
Never stop at binary win/loss grading. Every simulated game must output and track `predicted vs. actual` error (MAE, RMSE, bias, and 10th/90th percentile coverage) at the **exact micro-component level**:
- **NBA:** Exact **minutes played** (starters AND 8–15 minute bench/rotation players), per-quarter stint minutes (Q1/Q2/Q3/Q4), usage %, FGA/min, 3PA/min, FTA/min, REB/min, AST/min, foul-trouble sub minute, and blowout exit minute.
- **NFL:** Exact **snap share %**, route participation %, target share, carry share, air yards, red-zone touches, pass attempts, and total team plays/drives.
- **NHL:** Exact **TOI** (even-strength + power-play TOI), shot attempts/60, shots on goal, goalie shots faced & save %, and empty-net time.
- **MLB:** Exact **pitch count**, batters faced, innings pitched, K%/BB%/hard-hit%, and reliever deployment inning.
- **Closed-Loop Auto-Fix (`research/sim_v2/GRANULAR_ACCURACY_TRACKER.md`):** After every historical validation batch (`<= Dec 26`), automatically rank the top 5 largest micro-prediction errors (e.g., *"backup center minutes off by +2.6 min when starter has 2 Q1 fouls"*) and auto-queue targeted model upgrades for Devon until micro-errors shrink monotonically across every sport.

- **Universal EE Extrapolation Rule:** Never limit granular tracking to the examples listed above — systematically predict, grade (`predicted vs. actual`), and auto-calibrate **every measurable factor across all 6 sports and markets**: shot-location splits (rim/midrange/3P), pace & transition frequency, turnover/foul/FT rates, assist conversion, QB pressure/sack/YAC/scramble rates, high-danger goalie save/rebound rates, umpire/referee crew whistle/zone shifts, bullpen fatigue, weather/wind/altitude effects, coach rotation/timeout/empty-net triggers, AND market-microstructure predictions (line-move direction, RFQ payout haircut, live cash-out bid curves).

## 8. Margin-of-Safety, Barely-Hit ("Lucky Win") & Inverse-Line Counterfactual Audit (Blaine EE² Directive — Dec 27, 2026)
Never treat all wins as equal. Across all 6 sports, all periods (1Q/1H/1P/F5/full), and all markets (spreads, totals, `*PROT` player floors & ceilings):
- **Safety-Cushion Grading:** Score every historical and settled leg by exact **margin of safety** (`(actual - threshold) / sigma`), NOT binary `W/L`.
- **Barely-Hit ("Lucky Win") Flag:** Automatically flag every winning leg that cleared by a razor-thin margin (e.g., 10+ PTS landing on 10–11, -2.5 winning by 3, Under 9.5 landing on 9) — these are hidden parlay killers.
- **Inverse-Line Counterfactuals:** For every loss AND every barely-hit win, automatically score the **inverse / opposite-side safe alt line** (e.g., `NO` ceiling vs. `YES` floor, underdog `+alt` vs. favorite `-alt`, `Over` vs. `Under`) to discover where our model systematically picks the sweaty side instead of the crushing-margin side.
- **Selector Objective Upgrade:** Reward legs with BOTH high true hit probability (`85–95%+`) AND high expected safety cushion, penalizing fragile sweat-prone archetypes.
