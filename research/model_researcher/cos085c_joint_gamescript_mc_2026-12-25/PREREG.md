# PREREGISTRATION — CoS-085C Deliverable (3): Joint NBA Game-Script Monte Carlo Simulator

- **Date:** 2026-12-25 (America/Los_Angeles)
- **Author:** Model Researcher
- **Scope:** Paper-only, strictly out-of-sample design and evaluation of a Joint NBA Game-Script Monte Carlo Simulator (`joint_gamescript_mc.py`). Zero live wiring until proven OOS.
- **Motivation:** On 2026-12-25, 11 of 12 automated tickets busted on `MIA@BOS` (BOS 131, MIA 85; DK BOS -6.5, O/U 226.5) when 4 `~85–94%` YES starter prop legs missed together (Giannis 8+ reb, Klay 2+ 3PM / 10+ PRA, Davion Mitchell 4+ ast, Paul George 10+ pts). Results & Grading's autopsy (`d687aa248`) established: (1) symmetric blowout starter-pulls on BOTH teams (MIA starters played 0 Q4 min; PG on +46 BOS played 2.0 Q4 min), (2) team-shooting-to-assist coupling (MIA 34% FG suppressed both scoring and assists simultaneously), (3) heavy-tailed FG/3PT/reb shooting variance (PG 2-10 FG despite team +46), and (4) zero foul trouble/injuries on the 4 busted legs. Independent marginal models (`B0_INDEP`) and static pairwise copulas fail to price joint game-script downside busts.

---

## 1. Strict Chronological Train / Test Split (ZERO Lookahead)

All structural simulator parameters (margin Student-t df/scale, blowout minutes-haircut curves by `|margin|` & starter/bench & leading/trailing, game pace variance, team offensive efficiency shock & assist/rebound elasticities, foul-trouble/early-exit minutes mixture, NB2 overdispersion `alpha`, and within-team residual correlation matrix) are estimated **strictly on TRAIN** and **frozen** prior to any OOS evaluation:

- **TRAIN (Structural Parameter Fit):**
  - `data/nba_factors/player_features.pkl`, `team_games.pkl`, `pbp_team.pkl`
  - Seasons `2023` (2023–24) and `2024` (2024–25): **2,462 full NBA games** (~52,700 player-game rows).
- **OOS TEST PANEL A (Full-Season Walk-Forward):**
  - `data/nba_factors/player_features.pkl`, `team_games.pkl`, `pbp_team.pkl`
  - Season `2025` (2025–26): **1,231 full NBA games** (~26,400 player-game rows).
  - Player expectations (`exp_min`, per-minute stat rates) computed strictly **lag-1 expanding/rolling prior to game date** (minimum 5 prior games, shrunk toward role prior). Zero future leakage.
- **OOS TEST PANEL B (Real Kalshi F3 NBA Prop Panel, Dec 3 – Dec 25, 2026 ET):**
  - `research/model_continuous/quote_time_log/log/snap_*.parquet` joined to `research/forward_tracker/results.jsonl` (`status == "finalized"`, `result in {"yes","no"}`, pregame `pregame == True` & `minutes_to_tip >= 0`, latest pregame quote per ticker).
  - Series: `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT` (YES side, ~13,539 settled legs across 17 dates and ~105 games).
  - Timestamps converted from UTC to `America/New_York` ET `slate_date_et`.
  - Pregame spreads/totals sourced strictly read-only from `data/game_lines.db?mode=ro` (fallback: pregame `KXNBASPREAD`/`KXNBATOTAL` in `quote_time_log`).
  - Lag-1 2026-27 player rates sourced strictly prior to `slate_date_et` from `data/raw/nba_v2/box/*.json` + `data/raw/nba_box/*.json` (merged with 2025–26 shrinkage priors).
  - **CoS-064 Guardrail:** ZERO rows from `fs_parlay_legs.parquet` `translated_main_fair` (`fair == ask`).

---

## 2. Simulator Architecture (`joint_gamescript_mc.py`)

For each game `g`, draw `S = 4,000` vectorized Monte Carlo scenarios (deterministic seed per `game_id`) with 5 coupled layers:

1. **Game Margin `M_g` (Heavy-Tailed Student-t):**
   - `M_g = mu_margin_g + eps_M`, where `eps_M ~ StudentT(df_M, scale_M)` fit on TRAIN residuals around pregame expected margin (team net-rating diff on Panel A; pregame market spread on Panel B).
2. **Symmetric Blowout Starter-Pull & Minutes Shock `Min_{i,g}`:**
   - Given `|M_g|` and team sign (`leading` vs `trailing`), apply empirically fitted conditional minutes multiplier `m_blow(|M_g|, starter, sign)` (explicitly modeling Q4 starter benching on BOTH losing AND winning teams when `|M_g| >= 15, 20, 25`).
   - Multiply by player-level minutes shock from a **2-component mixture** (normal rotation lognormal + foul-trouble/early-exit downside regime with probability `p_short` and Beta/truncated multiplier fit on TRAIN `min/exp_min < 0.65` & foul trouble), then renormalize teammate minutes softly toward 240 team-minutes (teammate minutes conservation).
3. **Shared Game Pace `P_g`:**
   - `P_g = exp(z_pace)`, `z_pace ~ N(0, sigma_pace^2)` shared across all players in game `g`.
4. **Team Offensive Efficiency / Shooting Shock `E_{t,g}` (Margin-Coupled + Assist/Rebound Coupled):**
   - `E_{t,g}` correlates positively with team margin shock `+M_g` (home) / `-M_g` (away) and directly scales team `PTS`, `3PM`, and `AST` rates via empirically fitted elasticities (`beta_pts`, `beta_3pm`, `beta_ast`) — capturing the `MIA@BOS` 34%-FG assist-collapse mechanism — while missed shots (`-E_{t,g}` and `-E_{opp,g}`) scale team `OREB`/`DREB` (`REB`) environment.
5. **Heavy-Tailed Discrete Count Production + Within-Team Residual Copula:**
   - Per-player stat counts `Y_{i,k}` (`PTS`, `REB`, `AST`, `3PM`; `PRA = PTS + REB + AST` derived directly in each draw!) generated via Negative Binomial (NB2 / Poisson-Gamma with TRAIN-fitted overdispersion `alpha_k`) driven by correlated uniform draws from a within-team empirical Gaussian copula over residual stat shocks.

---

## 3. Baselines & Model Variants

1. **`B0_INDEP_GAUSS`**: Independent normal approximation per leg (`mu = exp_min * rate`, empirical variance, no shared game script).
2. **`B0_INDEP_NB`**: Independent NB2 marginals (same lag-1 player rates & `exp_min`, NO blowout pull, NO pace shock, NO team efficiency shock, NO foul-trouble mixture, NO within-team copula).
3. **`B0_PAIRWISE_COPULA`**: Existing repo `engine/sim.py`-style static pairwise Gaussian copula over NB2 marginals (using `data/correlations.json` NBA correlations).
4. **`B1_CURRENT_MODEL`** (Panel B F3): Served repo `model_p` in `quote_time_log` (joint probability under independence).
5. **`B1_MARKET_CLOSE`** (Panel B F3): Real pregame Kalshi `mid` (and `ask`), joint probability under independence.
6. **`MC_JOINT_STANDALONE`**: Full Joint Game-Script MC simulator using lag-1 pregame player rates + `exp_min` / `proj_minutes` + pregame spread/total.
7. **`MC_JOINT_ANCHORED_MODEL`** & **`MC_JOINT_ANCHORED_MARKET`** (Panel B F3): Same Joint Game-Script MC simulator where each player's baseline per-minute rate is anchored to match the single-leg marginal location of `B1_CURRENT_MODEL` or `B1_MARKET_CLOSE` (isolating pure joint-script correlation & downside-tail shape value without conflating marginal news/lineup skill).

---

## 4. Primary OOS Metrics & Decision Rules

All uncertainty intervals use **clustered bootstrap `B = 2,000`** clustered by `slate_date_et` (and cross-checked by `game_id`).

1. **Single-Leg Downside-Tail Calibration (YES props):**
   - Overall Brier score, Log-Loss, and upper-tail buckets: `[0.80, 0.85)`, `[0.85, 0.90)`, `[0.90, 0.95)`, `>= 0.85`, `>= 0.90`.
   - Upper-tail ECE, mean calibration bias (`mean(p) - emp_hit`), and downside bust rate `1 - emp_hit`.
2. **Multi-Leg Joint Hit & Joint Bust Calibration (2-leg, 3-leg, 4-leg SGP & Cross-Game):**
   - Constructed deterministically from held-out games on Panel A (high-prob `>=0.80` starter SGP & cross-game combos, plus blowout-regime `|margin| >= 15` & `>= 20` slices) and Panel B (real Kalshi `>=0.80` and `>=0.85` SGP & cross-game combos).
   - Metrics: Joint-win Brier & Log-Loss on `I(all legs hit)`, joint calibration error `mean(P_joint) - emp_joint_hit`, and **joint-bust tail ratio** (`P(2+ legs miss)` and `P(all legs miss)` predicted vs empirical).
3. **Economic Taker Check on F3 (Panel B):**
   - Net taker ROI after Kalshi ceil fee `ceil(7 * ask * (1 - ask)) / 100` (and continuous `0.07 * ask * (1 - ask)` reported alongside).
   - **Strict Edge Gate:** Do NOT claim taker edge unless `B = 2,000` date-clustered 95% CI lower bound `> 0` AND beats `B1_MARKET_CLOSE` on Brier and Log-Loss.
4. **Promotion / Integration Gate (Calibration / Joint-Pricing Only vs Live Edge):**
   - **PASS (Joint-Pricing / Gate Integration):** Beats `B0_INDEP_NB` and `B0_PAIRWISE_COPULA` on SGP joint-win Brier & Log-Loss with date-clustered 95% CI strictly `< 0` (improvement) AND reduces upper-tail / SGP overconfidence bias on both Panel A and Panel B.
   - **HOLD / KILL:** If joint MC fails to beat `B0_INDEP_NB` / `B1_MARKET_CLOSE` OOS or worsens upper-tail calibration.
