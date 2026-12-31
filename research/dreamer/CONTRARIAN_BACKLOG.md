# CONTRARIAN BACKLOG — Permanent Invention Loop

Append-only ranked backlog of non-consensus hypotheses from adjacent fields (finance/options math, survival/stochastic modeling, game theory/micro-incentives). Top ideas auto-queue for Devon (Builder) + Maya (Red-Team Auditor). Dead families are retired via research/dreamer/hypothesis_families.jsonl.

## Dream Pass 2026-12-27 (PT) — New inventions (ranked)

| Rank | ID | Field | Title | Score | Evidence fit |
|---:|---|---|---|---:|---|
| 1 | FIN-03 | Financial / options math | RFQ market-maker inventory/skew exploitation | 3.647 | rfq_premium_haircut, maker_adverse_selection, fee_drag |
| 2 | GT-02 | Game theory & micro-incentives | Contract and award milestone incentive drift | 2.938 | coverage_join_gap, historical_to_realized_decay |
| 3 | SUR-02 | Survival & stochastic process modeling | Blowout-benching survival model for starter props | 2.774 | historical_to_realized_decay, threshold_symptom_tuning, multiplicity_failure |

### 1. [FIN-03] RFQ market-maker inventory/skew exploitation (Financial / options math)
- **Non-consensus claim:** We currently model RFQ only as a fixed haircut on product-of-asks. The quote sequence itself carries a directional inventory signal that is ignored by every prior study.
- **Mechanism:** Treat RFQ quote revisions as market-maker inventory signals: repeated one-way revisions imply skew, leaving the lagging opposite-side quote stale (classic MM inventory model).
- **Data:** research/freebuff_runs/fbq404_work/shadow_sim.parquet; research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.json; research/model_continuous/quote_time_log/log/*.parquet
- **Isolated test design:** On shadow_sim.parquet only (raw shadow_quotes.db is offloaded): test whether one-way quoted-ask revision streaks predict next-quote reversion; any maker claim must run maker_fill_simulator.py with fill-conditional adverse selection E[y | ask_crosses_bid_pretip] (strict min ask <= L at bid and bid+1c).
- **Falsification gate:** KILL if fill-conditional EV <= 0 after exact fee and adverse-selection sim, or no revision-streak signal with t >= 2.5.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 2. [GT-02] Contract and award milestone incentive drift (Game theory & micro-incentives)
- **Non-consensus claim:** Micro-incentives are invisible in box-score models and sportsbooks rarely reprice them near thresholds.
- **Mechanism:** Bonus clauses and award-eligibility thresholds (games played, stat triggers) shift late-season usage and minutes in predictable directions.
- **Data:** research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; public contract/milestone notes (research notes only); research/freebuff_runs/_fbq711_work/f3_panel.parquet
- **Isolated test design:** Pre-register milestone player-dates; test late-season alt-line over/under vs matched control players; real asks, exact fee, <= 2026-12-26.
- **Falsification gate:** KILL if n < 30 or t < 2.5.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 3. [SUR-02] Blowout-benching survival model for starter props (Survival & stochastic process modeling)
- **Non-consensus claim:** GC-006 E2 showed blowout explains only ~9.2% of misses yet filters lose post-fee; the fix is a survival curve over margin paths, not a tighter threshold.
- **Mechanism:** Model starter minute survival conditional on the live spread path and backup availability, instead of a static blowout filter.
- **Data:** research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/runpod_gpu/batch19_build/data/nba_games.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet
- **Isolated test design:** Estimate P(starter minutes < L | spread path, opponent, rest) with survival regression; evaluate calibration and real-ask EV by ET slate_date (max 2026-12-26), exact fee.
- **Falsification gate:** KILL if Brier does not improve >= 0.002 OOS or net EV <= 0.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

---

## Dream Pass 2026-12-28 (PT) — New inventions (ranked)

| Rank | ID | Field | Title | Score | Evidence fit |
|---:|---|---|---|---:|---|
| 1 | FIN-01 | Financial / options math | Empirical copula tail-dependence pricing for same-game pairs | 3.596 | rfq_premium_haircut, historical_to_realized_decay, multiplicity_failure |
| 2 | SUR-04 | Survival & stochastic process modeling | Goalie workload / rebound fatigue after 40+ save starts | 2.867 | rfq_premium_haircut, coverage_join_gap |
| 3 | GT-04 | Game theory & micro-incentives | Back-to-back + altitude + timezone circadian decay | 2.752 | historical_to_realized_decay, coverage_join_gap |

### 1. [FIN-01] Empirical copula tail-dependence pricing for same-game pairs (Financial / options math)
- **Non-consensus claim:** Books and our prior stacks price pairs as independent legs although realized same-player lifts are 1.02-1.12 in Dec-2026 F3 (and 1.05-1.62 historically). The mispricing lives in the tails, not the mean.
- **Mechanism:** Price same-game pairs with a fitted empirical copula (tail dependence) instead of the product of marginals; options-style tail-risk pricing.
- **Data:** research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet (outcomes only); research/freebuff_runs/fbq404_work/shadow_sim.parquet
- **Isolated test design:** Fit Gaussian/t copula on 2023-24..2025-26 outcomes; freeze params; test on Dec-2026 F3 real asks by ET slate_date (max 2026-12-26) with exact Kalshi taker fee + FBQ-853 empirical RFQ premium; any maker quote must use maker_fill_simulator.py on shadow_sim.parquet (fill-conditional adverse selection).
- **Falsification gate:** KILL if net real-fill date-clustered t < 2.0 or BH q > 0.05 on pre-registered cells.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 2. [SUR-04] Goalie workload / rebound fatigue after 40+ save starts (Survival & stochastic process modeling)
- **Non-consensus claim:** NHL totals price only confirmed starter status; heavy-workload rebound fatigue after 40+ save nights is not priced.
- **Mechanism:** Model next-start save% and goals against as a function of prior-start shot volume and rest days (workload fatigue survival model).
- **Data:** research/runpod_gpu/batch19_build/data/nhl_games.parquet; research/model_continuous/quote_time_log/log/*.parquet (KXNHL period/full totals); research/freebuff_runs/fbq871_nhl_goalie_role_locked_ledger.csv
- **Isolated test design:** Join confirmed starter + prior save count; test NHL team-total / alt-total under on heavy-workload B2B; real asks, exact fee, ET slate_date <= 2026-12-26.
- **Falsification gate:** KILL if n < 30 or date-clustered t < 2.5 after fee.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 3. [GT-04] Back-to-back + altitude + timezone circadian decay (Game theory & micro-incentives)
- **Non-consensus claim:** Rest effects are treated as a flat B2B dummy; the circadian x altitude interaction is a structural spot the market underweights.
- **Mechanism:** Road back-to-backs that cross 2+ timezones or climb to altitude (DEN/UTA) decay pace and shooting; fade team-total ceilings.
- **Data:** research/runpod_gpu/batch19_build/data/nba_games.parquet; research/runpod_gpu/batch19_build/data/nhl_games.parquet; research/model_continuous/quote_time_log/log/*.parquet
- **Isolated test design:** Pre-register spot classes (road B2B + 2+ TZ, altitude); test team-total under on real asks with exact fee, ET slate_date <= 2026-12-26, date-cluster SE.
- **Falsification gate:** KILL if no class clears BH q <= 0.05 and net EV > 0.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

---

## Dream Pass 2026-12-29 (PT) — New inventions (ranked)

| Rank | ID | Field | Title | Score | Evidence fit |
|---:|---|---|---|---:|---|
| 1 | FIN-02 | Financial / options math | Volatility-of-volatility on player minutes | 2.873 | low_power_small_n, threshold_symptom_tuning, historical_to_realized_decay |
| 2 | GT-05 | Game theory & micro-incentives | Lineup-graph synergy when a specific secondary starter is OUT | 2.765 | historical_to_realized_decay, low_power_small_n |
| 3 | SUR-03 | Survival & stochastic process modeling | Pitcher pitch-count / times-through-order decay curve | 2.685 | coverage_join_gap, low_power_small_n |

### 1. [FIN-02] Volatility-of-volatility on player minutes (Financial / options math)
- **Non-consensus claim:** The market prices alt lines off a point minutes projection; when minutes variance is high, deep-alt tails are systematically under/over-priced like options on a volatile underlying.
- **Mechanism:** Price player minutes as a distribution (vol-of-vol) rather than a point estimate; high-dispersion games (doubtful tags, rotation churn, blowout risk) widen prop tails.
- **Data:** research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet
- **Isolated test design:** Estimate per-player minutes dispersion from prior 20 games + injury tag; bucket alt-line props into high/low vol-of-vol; compare realized hit rate vs real ask on Dec-2026 F3 (ET slate_date, max 2026-12-26); exact fee, BH across <= 12 cells.
- **Falsification gate:** KILL if high-vol bucket does not beat price by a date-clustered t >= 2.5 after fee.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 2. [GT-05] Lineup-graph synergy when a specific secondary starter is OUT (Game theory & micro-incentives)
- **Non-consensus claim:** Prior injury studies only looked at stars; the beneficiary map when a secondary starter is OUT is an unexploited graph signal.
- **Mechanism:** Assist/pass redistributions are predicted by lineup-graph centrality, not star status; when a secondary creator is ruled out, specific teammates absorb usage.
- **Data:** research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet
- **Isolated test design:** Build 5-man lineup graphs from pbp/box; measure centrality; pre-register beneficiary props when a secondary starter is OUT; test real asks, exact fee, <= 2026-12-26.
- **Falsification gate:** KILL if no cell clears t >= 3.0 + BH q <= 0.05.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 3. [SUR-03] Pitcher pitch-count / times-through-order decay curve (Survival & stochastic process modeling)
- **Non-consensus claim:** MLB player prop models we tested use season averages; the market underprices the deterministic 3rd-time-through drop.
- **Mechanism:** Fit strikeout and contact decay as a function of times through the order and pitch count; price K and under props from the decay curve.
- **Data:** MLB panels if present under research/ (data-gap gate: state explicitly if no MLB panel; never fabricate synthetic asks)
- **Isolated test design:** IE first confirm an MLB real-ask panel exists; else record DATA_GAP and stop. Fit on prior seasons, test forward, exact fee, date-cluster SE.
- **Falsification gate:** KILL / DATA_GAP if no real MLB ask panel with >= 15 dates.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

---

## Dream Pass 2026-12-30 (PT) — New inventions (ranked)

| Rank | ID | Field | Title | Score | Evidence fit |
|---:|---|---|---|---:|---|
| 1 | FIN-04 | Financial / options math | Second-scale stale-quote latency on alt thresholds | 2.745 | coverage_join_gap, maker_adverse_selection |
| 2 | SUR-05 | Survival & stochastic process modeling | Return-from-injury minutes ramp curve | 2.737 | low_power_small_n, historical_to_realized_decay |
| 3 | GT-03 | Game theory & micro-incentives | Referee/umpire crew bias interacting with pace and fouls | 1.907 | multiplicity_failure, threshold_symptom_tuning |

### 1. [FIN-04] Second-scale stale-quote latency on alt thresholds (Financial / options math)
- **Non-consensus claim:** Prior velocity studies binned by 30 minutes and found ~0%. The residual may be a seconds-scale stale quote on the alt threshold, not the slow main-line drift.
- **Mechanism:** Latency arbitrage: sharp-book main-line moves propagate to Kalshi alt thresholds with a measurable lag; trade the stale opposite side only when the move is large relative to spread and fee.
- **Data:** research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet; research/model_continuous/quote_time_log/log/*.parquet
- **Isolated test design:** Measure quote-to-move lag in seconds between sharp snapshots and quote_time_log alt thresholds; test taker at real ask with exact fee on Dec-2026 ET dates <= 2026-12-26; date-cluster SE.
- **Falsification gate:** KILL if net EV <= 0 or events < 30 (low power).
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 2. [SUR-05] Return-from-injury minutes ramp curve (Survival & stochastic process modeling)
- **Non-consensus claim:** Markets and our models treat a returning starter as binary active/inactive rather than a ramp distribution.
- **Mechanism:** After a missed stretch, player minutes ramp monotonically over the first 1-3 games back; teammate usage shifts during the ramp.
- **Data:** research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet
- **Isolated test design:** Identify first-game-back players from box-score gaps; test under alt-lines on their first game back and over alt-lines on highest-usage teammate; real asks, exact fee, <= 2026-12-26.
- **Falsification gate:** KILL if no cell clears t >= 3.0 + BH q <= 0.05.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.

### 3. [GT-03] Referee/umpire crew bias interacting with pace and fouls (Game theory & micro-incentives)
- **Non-consensus claim:** Referee effects are usually tested as main effects; the interaction with pace/foul-prone stars is the actual signal and is unpriced.
- **Mechanism:** Crew-level foul rates interact with team pace and player archetype; free-throw props and totals misprice on extreme crews.
- **Data:** research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/strategy_lab/leg_selection_grid_data/periods/snapshots.json
- **Isolated test design:** Join crew assignments (if available; else record DATA_GAP); estimate crew x pace interaction on historical foul totals; freeze; test on Dec-2026 ET dates <= 2026-12-26 with real asks + exact fee.
- **Falsification gate:** KILL if crew data missing or no cell clears BH q <= 0.05.
- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, multiplicity, and maker adverse selection.
