#!/usr/bin/env python3
"""Nightly Dreaming Synthesizer (zero-Grok, read-only).

One nightly pass (2:00 AM PT via research/dreamer/nightly_dreamer_loop.sh):
  1. Scans the last 24-72h of Freebuff / DAEX / Agent37 / Runpod research outputs,
     EXPLORATION_LOG.md, research/alpha_scanner/ALPHA_DIGEST.md, and settled ticket
     post-mortems in data/real_kalshi_combos.jsonl (strictly read-only).
  2. Writes the Spawn-style cross-week (7-14 day) dream pass to DREAM_JOURNAL.md.
  3. Answers the mandatory architectural questions and appends 1-2 concrete
     Architectural Improvement RFCs to ARCHITECTURAL_RFCS.md (isolated benchmarks only;
     never edits live code).
  4. Invents 3 non-consensus contrarian hypotheses (finance/options, survival/stochastic,
     game-theory/micro-incentives) and ranks them in CONTRARIAN_BACKLOG.md.
  5. Auto-queues top-priority next-day test specs + the top RFC prototype + the top
     contrarian prototype into research/freebuff_runs/queue/ (Devon = builder,
     Maya = red-team). Specs pass validate_queue_brief.py (default + strict).

Hard rules: no SQLite, no writes to data/, no credential reads, no git-tracked
report overwritten, evaluation slate dates capped at 2026-12-26.

Usage:
  python3 research/dreamer/nightly_dreamer.py [--dry-run] [--no-queue] [--force]
       [--as-of YYYY-MM-DD] [--window-hours 72] [--cross-week-days 14]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dreamer_common as C  # noqa: E402

# --------------------------------------------------------------------------- #
# Contrarian invention bank (3 mechanisms per pass, one from each field)
# --------------------------------------------------------------------------- #
MECHANISMS = [
    # -------- finance / options math --------
    {
        "id": "FIN-01", "category": "finance_options_math", "slug": "copula_tail_dependence",
        "title": "Empirical copula tail-dependence pricing for same-game pairs",
        "mechanism": "Price same-game pairs with a fitted empirical copula (tail dependence) instead of the product of marginals; options-style tail-risk pricing.",
        "non_consensus": "Books and our prior stacks price pairs as independent legs although realized same-player lifts are 1.02-1.12 in Dec-2026 F3 (and 1.05-1.62 historically). The mispricing lives in the tails, not the mean.",
        "evidence_boost": ["rfq_premium_haircut", "historical_to_realized_decay", "multiplicity_failure"],
        "data": "research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet (outcomes only); research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        "test": "Fit Gaussian/t copula on 2023-24..2025-26 outcomes; freeze params; test on Dec-2026 F3 real asks by ET slate_date (max 2026-12-26) with exact Kalshi taker fee + FBQ-853 empirical RFQ premium; any maker quote must use maker_fill_simulator.py on shadow_sim.parquet (fill-conditional adverse selection).",
        "falsify": "KILL if net real-fill date-clustered t < 2.0 or BH q > 0.05 on pre-registered cells.",
        "sport": "NBA/NFL/NHL",
    },
    {
        "id": "FIN-02", "category": "finance_options_math", "slug": "minutes_vol_of_vol",
        "title": "Volatility-of-volatility on player minutes",
        "mechanism": "Price player minutes as a distribution (vol-of-vol) rather than a point estimate; high-dispersion games (doubtful tags, rotation churn, blowout risk) widen prop tails.",
        "non_consensus": "The market prices alt lines off a point minutes projection; when minutes variance is high, deep-alt tails are systematically under/over-priced like options on a volatile underlying.",
        "evidence_boost": ["low_power_small_n", "threshold_symptom_tuning", "historical_to_realized_decay"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet",
        "test": "Estimate per-player minutes dispersion from prior 20 games + injury tag; bucket alt-line props into high/low vol-of-vol; compare realized hit rate vs real ask on Dec-2026 F3 (ET slate_date, max 2026-12-26); exact fee, BH across <= 12 cells.",
        "falsify": "KILL if high-vol bucket does not beat price by a date-clustered t >= 2.5 after fee.",
        "sport": "NBA",
    },
    {
        "id": "FIN-03", "category": "finance_options_math", "slug": "rfq_inventory_skew",
        "title": "RFQ market-maker inventory/skew exploitation",
        "mechanism": "Treat RFQ quote revisions as market-maker inventory signals: repeated one-way revisions imply skew, leaving the lagging opposite-side quote stale (classic MM inventory model).",
        "non_consensus": "We currently model RFQ only as a fixed haircut on product-of-asks. The quote sequence itself carries a directional inventory signal that is ignored by every prior study.",
        "evidence_boost": ["rfq_premium_haircut", "maker_adverse_selection", "fee_drag"],
        "data": "research/freebuff_runs/fbq404_work/shadow_sim.parquet; research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.json; research/model_continuous/quote_time_log/log/*.parquet",
        "test": "On shadow_sim.parquet only (raw shadow_quotes.db is offloaded): test whether one-way quoted-ask revision streaks predict next-quote reversion; any maker claim must run maker_fill_simulator.py with fill-conditional adverse selection E[y | ask_crosses_bid_pretip] (strict min ask <= L at bid and bid+1c).",
        "falsify": "KILL if fill-conditional EV <= 0 after exact fee and adverse-selection sim, or no revision-streak signal with t >= 2.5.",
        "sport": "cross-sport",
    },
    {
        "id": "FIN-04", "category": "finance_options_math", "slug": "stale_quote_latency",
        "title": "Second-scale stale-quote latency on alt thresholds",
        "mechanism": "Latency arbitrage: sharp-book main-line moves propagate to Kalshi alt thresholds with a measurable lag; trade the stale opposite side only when the move is large relative to spread and fee.",
        "non_consensus": "Prior velocity studies binned by 30 minutes and found ~0%. The residual may be a seconds-scale stale quote on the alt threshold, not the slow main-line drift.",
        "evidence_boost": ["coverage_join_gap", "maker_adverse_selection"],
        "data": "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet; research/model_continuous/quote_time_log/log/*.parquet",
        "test": "Measure quote-to-move lag in seconds between sharp snapshots and quote_time_log alt thresholds; test taker at real ask with exact fee on Dec-2026 ET dates <= 2026-12-26; date-cluster SE.",
        "falsify": "KILL if net EV <= 0 or events < 30 (low power).",
        "sport": "NBA/NHL",
    },
    {
        "id": "FIN-05", "category": "finance_options_math", "slug": "gamma_pin_round_strikes",
        "title": "Pin risk at round-number alt strikes near game time",
        "mechanism": "Options-style gamma pinning: concentrated open interest at round-number thresholds (e.g., 19.5/20.5) creates local price pinning that fades late extreme drift.",
        "non_consensus": "Sports bettors ignore strike-level positioning; prediction-market makers hedge at round numbers and can pin prices into tip-off.",
        "evidence_boost": ["fee_drag", "threshold_symptom_tuning"],
        "data": "research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet",
        "test": "Compare late pre-tip drift of quotes on .5 round-number strikes vs non-round strikes; fade extreme drift only at round hooks; real ask, exact fee, ET slate_date, max 2026-12-26.",
        "falsify": "KILL if date-clustered t < 2.5 after fee and multiplicity.",
        "sport": "cross-sport",
    },
    # -------- survival & stochastic processes --------
    {
        "id": "SUR-01", "category": "survival_stochastic", "slug": "foul_trouble_hazard",
        "title": "Foul-trouble hazard curves for 1H player props",
        "mechanism": "Discrete-time hazard model for a player's 2nd/3rd foul by minute; hazard depends on referee crew foul rate, pace, and player foul-proneness.",
        "non_consensus": "1H points/assists markets price full-game fractions and ignore the survival probability that a starter sits after early fouls; crew interaction is unpriced.",
        "evidence_boost": ["threshold_symptom_tuning", "low_power_small_n"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/strategy_lab/leg_selection_grid_data/periods/snapshots.json",
        "test": "Fit hazard on historical box scores; freeze; test 1H/2Q under props for foul-prone starters under high-foul crews on Dec-2026 ET dates <= 2026-12-26 with real asks + exact fee.",
        "falsify": "KILL if no pre-registered cell clears date-cluster t >= 3.0 and BH q <= 0.05.",
        "sport": "NBA",
    },
    {
        "id": "SUR-02", "category": "survival_stochastic", "slug": "blowout_bench_survival",
        "title": "Blowout-benching survival model for starter props",
        "mechanism": "Model starter minute survival conditional on the live spread path and backup availability, instead of a static blowout filter.",
        "non_consensus": "GC-006 E2 showed blowout explains only ~9.2% of misses yet filters lose post-fee; the fix is a survival curve over margin paths, not a tighter threshold.",
        "evidence_boost": ["historical_to_realized_decay", "threshold_symptom_tuning", "multiplicity_failure"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/runpod_gpu/batch19_build/data/nba_games.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet",
        "test": "Estimate P(starter minutes < L | spread path, opponent, rest) with survival regression; evaluate calibration and real-ask EV by ET slate_date (max 2026-12-26), exact fee.",
        "falsify": "KILL if Brier does not improve >= 0.002 OOS or net EV <= 0.",
        "sport": "NBA",
    },
    {
        "id": "SUR-03", "category": "survival_stochastic", "slug": "pitch_count_ttto_decay",
        "title": "Pitcher pitch-count / times-through-order decay curve",
        "mechanism": "Fit strikeout and contact decay as a function of times through the order and pitch count; price K and under props from the decay curve.",
        "non_consensus": "MLB player prop models we tested use season averages; the market underprices the deterministic 3rd-time-through drop.",
        "evidence_boost": ["coverage_join_gap", "low_power_small_n"],
        "data": "MLB panels if present under research/ (data-gap gate: state explicitly if no MLB panel; never fabricate synthetic asks)",
        "test": "IE first confirm an MLB real-ask panel exists; else record DATA_GAP and stop. Fit on prior seasons, test forward, exact fee, date-cluster SE.",
        "falsify": "KILL / DATA_GAP if no real MLB ask panel with >= 15 dates.",
        "sport": "MLB",
    },
    {
        "id": "SUR-04", "category": "survival_stochastic", "slug": "goalie_workload_rebound",
        "title": "Goalie workload / rebound fatigue after 40+ save starts",
        "mechanism": "Model next-start save% and goals against as a function of prior-start shot volume and rest days (workload fatigue survival model).",
        "non_consensus": "NHL totals price only confirmed starter status; heavy-workload rebound fatigue after 40+ save nights is not priced.",
        "evidence_boost": ["rfq_premium_haircut", "coverage_join_gap"],
        "data": "research/runpod_gpu/batch19_build/data/nhl_games.parquet; research/model_continuous/quote_time_log/log/*.parquet (KXNHL period/full totals); research/freebuff_runs/fbq871_nhl_goalie_role_locked_ledger.csv",
        "test": "Join confirmed starter + prior save count; test NHL team-total / alt-total under on heavy-workload B2B; real asks, exact fee, ET slate_date <= 2026-12-26.",
        "falsify": "KILL if n < 30 or date-clustered t < 2.5 after fee.",
        "sport": "NHL",
    },
    {
        "id": "SUR-05", "category": "survival_stochastic", "slug": "injury_return_minutes_ramp",
        "title": "Return-from-injury minutes ramp curve",
        "mechanism": "After a missed stretch, player minutes ramp monotonically over the first 1-3 games back; teammate usage shifts during the ramp.",
        "non_consensus": "Markets and our models treat a returning starter as binary active/inactive rather than a ramp distribution.",
        "evidence_boost": ["low_power_small_n", "historical_to_realized_decay"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet",
        "test": "Identify first-game-back players from box-score gaps; test under alt-lines on their first game back and over alt-lines on highest-usage teammate; real asks, exact fee, <= 2026-12-26.",
        "falsify": "KILL if no cell clears t >= 3.0 + BH q <= 0.05.",
        "sport": "NBA/NHL",
    },
    # -------- game theory & micro-incentives --------
    {
        "id": "GT-01", "category": "game_theory_micro_incentives", "slug": "coach_rotation_rigidity",
        "title": "Coach rotation rigidity in first-quarter minute scripts",
        "mechanism": "Some coaches run near-deterministic first-quarter rotations; 1Q prop distributions are narrower than the market's full-game-scaled pricing.",
        "non_consensus": "The market treats 1Q props as proportional cuts of full-game lines; coach-specific rotation rigidity is an unpriced structural prior.",
        "evidence_boost": ["threshold_symptom_tuning", "1q_1h_mispricing"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/strategy_lab/leg_selection_grid_data/periods/snapshots.json; research/strategy_lab/leg_selection_grid_data/periods/mk_*.json",
        "test": "Cluster coaches by 1Q minute variance (historical play-by-play/box); test high-probability 1Q floors priced as full-game fractions; real asks, exact fee, ET slate_date <= 2026-12-26.",
        "falsify": "KILL if BH q > 0.05 or OOS EV <= 0.",
        "sport": "NBA",
    },
    {
        "id": "GT-02", "category": "game_theory_micro_incentives", "slug": "contract_milestone_incentives",
        "title": "Contract and award milestone incentive drift",
        "mechanism": "Bonus clauses and award-eligibility thresholds (games played, stat triggers) shift late-season usage and minutes in predictable directions.",
        "non_consensus": "Micro-incentives are invisible in box-score models and sportsbooks rarely reprice them near thresholds.",
        "evidence_boost": ["coverage_join_gap", "historical_to_realized_decay"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; public contract/milestone notes (research notes only); research/freebuff_runs/_fbq711_work/f3_panel.parquet",
        "test": "Pre-register milestone player-dates; test late-season alt-line over/under vs matched control players; real asks, exact fee, <= 2026-12-26.",
        "falsify": "KILL if n < 30 or t < 2.5.",
        "sport": "NBA/NFL",
    },
    {
        "id": "GT-03", "category": "game_theory_micro_incentives", "slug": "referee_crew_foul_pace",
        "title": "Referee/umpire crew bias interacting with pace and fouls",
        "mechanism": "Crew-level foul rates interact with team pace and player archetype; free-throw props and totals misprice on extreme crews.",
        "non_consensus": "Referee effects are usually tested as main effects; the interaction with pace/foul-prone stars is the actual signal and is unpriced.",
        "evidence_boost": ["multiplicity_failure", "threshold_symptom_tuning"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/strategy_lab/leg_selection_grid_data/periods/snapshots.json",
        "test": "Join crew assignments (if available; else record DATA_GAP); estimate crew x pace interaction on historical foul totals; freeze; test on Dec-2026 ET dates <= 2026-12-26 with real asks + exact fee.",
        "falsify": "KILL if crew data missing or no cell clears BH q <= 0.05.",
        "sport": "NBA",
    },
    {
        "id": "GT-04", "category": "game_theory_micro_incentives", "slug": "b2b_altitude_circadian",
        "title": "Back-to-back + altitude + timezone circadian decay",
        "mechanism": "Road back-to-backs that cross 2+ timezones or climb to altitude (DEN/UTA) decay pace and shooting; fade team-total ceilings.",
        "non_consensus": "Rest effects are treated as a flat B2B dummy; the circadian x altitude interaction is a structural spot the market underweights.",
        "evidence_boost": ["historical_to_realized_decay", "coverage_join_gap"],
        "data": "research/runpod_gpu/batch19_build/data/nba_games.parquet; research/runpod_gpu/batch19_build/data/nhl_games.parquet; research/model_continuous/quote_time_log/log/*.parquet",
        "test": "Pre-register spot classes (road B2B + 2+ TZ, altitude); test team-total under on real asks with exact fee, ET slate_date <= 2026-12-26, date-cluster SE.",
        "falsify": "KILL if no class clears BH q <= 0.05 and net EV > 0.",
        "sport": "NBA/NHL",
    },
    {
        "id": "GT-05", "category": "game_theory_micro_incentives", "slug": "lineup_graph_secondary_out",
        "title": "Lineup-graph synergy when a specific secondary starter is OUT",
        "mechanism": "Assist/pass redistributions are predicted by lineup-graph centrality, not star status; when a secondary creator is ruled out, specific teammates absorb usage.",
        "non_consensus": "Prior injury studies only looked at stars; the beneficiary map when a secondary starter is OUT is an unexploited graph signal.",
        "evidence_boost": ["historical_to_realized_decay", "low_power_small_n"],
        "data": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet",
        "test": "Build 5-man lineup graphs from pbp/box; measure centrality; pre-register beneficiary props when a secondary starter is OUT; test real asks, exact fee, <= 2026-12-26.",
        "falsify": "KILL if no cell clears t >= 3.0 + BH q <= 0.05.",
        "sport": "NBA",
    },
]

CATEGORY_LABELS = {
    "finance_options_math": "Financial / options math",
    "survival_stochastic": "Survival & stochastic process modeling",
    "game_theory_micro_incentives": "Game theory & micro-incentives",
}

# --------------------------------------------------------------------------- #
# Architectural RFC templates (1-2 per pass; isolated benchmark only)
# --------------------------------------------------------------------------- #
RFC_TEMPLATES = [
    {
        "key": "rfc_execution_cost_envelope",
        "slug": "execution-cost-envelope",
        "short": "EXEC",
        "title": "Unified Real-Fill Cost Envelope (exact fee + RFQ premium + maker adverse selection) in the shared evaluator",
        "triggers": ["rfq_premium_haircut", "fee_drag", "maker_adverse_selection"],
        "problem": ("Each study re-prices edges from product-of-leg-asks or zero-vig fair prices, so the same class of "
                    "edge dies after the empirical RFQ premium and exact fee. Compute is spent re-discovering the same kill."),
        "root_cause": ("Execution cost is modeled ad hoc per study (or not at all). Evidence in the last dream window: "
                       "{evidence} Every marginal product-of-asks candidate flips negative once the RFQ/haircut and exact "
                       "taker fee are applied (GC-006 E1: +0.96% product-of-asks vs -10.2% to -15.0% RFQ/haircut; MA-03: "
                       "RFQ haircut makes -10.4%; FBQ-870 KILL)."),
        "architecture": ("One pure-Python module `research/execution_cost_model.py` (read-only, never edits live code): "
                         "`kalshi_taker_fee(p)` = ceil(0.07*C*p*(1-p)*100)/100 with C=1/p; "
                         "`rfq_premium(n_legs, price_band, corr_class)` fit from FBQ-853 fills; "
                         "`maker_adverse_selection(...)` wrapping `research/freebuff_runs/maker_fill_simulator.py` against "
                         "`research/freebuff_runs/fbq404_work/shadow_sim.parquet` "
                         "(fill-conditional E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c). "
                         "`frozen_evaluator.py` reports gross EV, fee-only EV, and net-real-fill EV side by side; every "
                         "queue brief declares its execution class up front."),
        "impact": ("Kills the recurring false-positive class immediately (1,798 invalid_fee log rows and repeated "
                   "RFQ-dead combo/period studies in the window); frees compute for families that can clear a real fill."),
        "benchmark": ("Isolated prototype under `research/freebuff_runs/dream_rfc_exec_*` (Agent37 if heavy). Re-evaluate "
                      "the 10 most recent candidate panels (GC-006 E1/E6, MA-02/03, FBQ-870) with the envelope on. "
                      "PASS if every previously-failing panel shows net-real-fill EV <= 0 and at least one study demonstrates "
                      "correct fee-only flagging; FAIL if any protected/live file changes or any ROI uses translated_main_fair."),
    },
    {
        "key": "rfc_coverage_join_gateway",
        "slug": "coverage-join-gateway",
        "short": "COV",
        "title": "Single ET Slate-Date Quote Panel + Coverage Manifest + Pre-Registered Cell Budget",
        "triggers": ["coverage_join_gap", "multiplicity_failure", "leakage_finding"],
        "problem": ("Studies rebuild joins independently, hit missing sport/date coverage mid-run, then sweep hundreds of "
                    "unregistered cells that cannot clear multiplicity."),
        "root_cause": ("No shared canonical panel/manifest and no pre-registered cell budget. Evidence: {evidence} "
                       "GC-006 F3 audit shows 24 ET dates / 68,254 tickers available, yet repeated studies report NFL/MLB/NCAAB "
                       "coverage missing or zero BH winners across 63+101+9 (MA-01/02/03) and 133 (E3) formal cells."),
        "architecture": ("`research/quote_panel/` with per-sport ET-date-partitioned parquet built once from "
                         "`quote_time_log` + `results.jsonl` (Dec-2026 F3 gate: >= 15 ET dates, >= 23k legs; max slate_date "
                         "2026-12-26), a `manifest.json` (dates/tickers/settled counts, America/New_York slate_date, no "
                         "UTC [:10] slicing), and `research/experiment_registry.jsonl` where each study registers formal cells "
                         "and receives an alpha-spending cell budget; the evaluator writes results back automatically."),
        "impact": ("Removes duplicate joins, surfaces coverage gaps before any compute, and makes multiplicity control "
                   "structural instead of after-the-fact."),
        "benchmark": ("Isolated build of manifest + registry under `research/freebuff_runs/dream_rfc_cov_*`. Re-run MA-01/02/03 "
                      "cells from the registry. PASS if manifest coverage matches the GC-006 audit (24 ET dates, >= 23k settled "
                      "tickers <= 2026-12-26) and registry reproduces published counts exactly with zero re-coded joins."),
    },
    {
        "key": "rfc_joint_gamescript_sim",
        "slug": "joint-gamescript-sim",
        "short": "SIM",
        "title": "Joint Game-Script Simulation Layer (minutes x pace x blowout hazard x foul trouble)",
        "triggers": ["historical_to_realized_decay", "threshold_symptom_tuning", "low_power_small_n"],
        "problem": ("Repeated threshold tweaks (blowout filters, margin cutoffs, spread gates) each patch one piece of the same "
                    "game-script process; small marginal gains fail OOS."),
        "root_cause": ("No shared joint simulator: prop models take point estimates of minutes/pace and ignore their dependence. "
                       "Evidence: {evidence} GC-006 E2: blowout raises miss rate (11.22% vs 8.57%) but explains only ~9.2% of "
                       "misses, while all spread/minute filters lose post-fee (-1.3% to -2.1%)."),
        "architecture": ("One isolated simulator under `research/game_sim/` that generates joint distributions of minutes, pace, "
                         "margin path, foul trouble and player stats from historical box/pbp parquet; the evaluator consumes its "
                         "outputs. Filters become parameters of one model, not separate ad-hoc rules."),
        "impact": ("One mechanism explains blowout benching, foul trouble, garbage time and pace interactions, reducing dead-end "
                   "sweeps and improving joint prop calibration."),
        "benchmark": ("Prototype on NBA Dec-2026 real-ask F3 panel (`_fbq711_work/f3_panel.parquet`) via Agent37. PASS if OOS "
                      "Brier improves >= 0.002 with date-cluster CI excluding 0 at the fee-neutral gate on 2026-12-03..2026-12-26."),
    },
    {
        "key": "rfc_maker_fill_digital_twin",
        "slug": "maker-fill-digital-twin",
        "short": "MAKER",
        "title": "Maker-Fill Digital Twin: adverse-selection-priced shadow fills as first-class evaluator output",
        "triggers": ["maker_adverse_selection", "rfq_premium_haircut"],
        "problem": ("Maker studies quote ROI without fill probability or adverse selection, yet fills happen preferentially when "
                    "informed flow crosses the bid."),
        "root_cause": ("No shared fill simulator wired into the evaluator; raw shadow_quotes.db was offloaded, so studies must "
                       "use shadow_sim.parquet or they skip the sim. Evidence: {evidence}"),
        "architecture": ("A reusable wrapper around `maker_fill_simulator.py` + `fbq404_work/shadow_sim.parquet` reporting "
                         "fill-conditional E[y | ask_crosses_bid_pretip] (strict min ask <= L at bid and bid+1c) and fill rate; "
                         "every maker hypothesis auto-reports adverse-selection-adjusted EV."),
        "impact": ("Prices the -0.81pp to -2.19pp fill adverse selection into every maker claim and blocks unsupported maker ROI."),
        "benchmark": ("Re-run FBQ-865 / GC-006 maker claims through the wrapper. PASS if fill-conditional EV reproduces the "
                      "published -0.81pp..-2.19pp range within tolerance and every maker claim without the sim is flagged."),
    },
    {
        "key": "rfc_unified_calibration_layer",
        "slug": "unified-calibration-layer",
        "short": "CAL",
        "title": "Unified Shrunk Calibration Layer (empirical-Bayes by sport x market x price band)",
        "triggers": ["historical_to_realized_decay", "leakage_finding"],
        "problem": ("Calibration is re-invented per study with different bins and shrinkage; gains do not compound and "
                    "prior-fit improvements fail to replicate forward."),
        "root_cause": ("No shared walk-forward calibration module. Evidence: {evidence}"),
        "architecture": ("One calibration module producing shrunk p by sport x market x price band with frozen walk-forward "
                         "priors and coverage diagnostics; shared by prop/period studies without touching live models."),
        "impact": ("Compounds calibration learning across studies and removes repeated prior-fit replication failures."),
        "benchmark": ("Fit on 2023-26 outcomes, test on Dec-2026 F3 real asks <= 2026-12-26. PASS if Brier improves vs "
                      "per-study calibration with date-cluster CI excluding 0."),
    },
    {
        "key": "rfc_loss_autopsy_closed_loop",
        "slug": "loss-autopsy-closed-loop",
        "short": "AUTOPSY",
        "title": "Closed Loss-Autopsy -> Feature-Queue -> Dreamer Loop",
        "triggers": ["coverage_join_gap"],
        "problem": ("Real-ticket post-mortems and research hypotheses live in separate files; failing ticket patterns do not "
                    "reliably become pre-registered tests."),
        "root_cause": ("No mechanical link from `research/loss_autopsy/feature_improvement_queue.jsonl` into the dreamer/ledger "
                       "loop. Evidence: {evidence}"),
        "architecture": ("A small mapper that turns each missed-leg root-cause slice (e.g., PROT slice overpricing) into one "
                         "ledger family entry plus one pre-registered queue test spec, with dedupe by slice key."),
        "impact": ("Every real losing pattern becomes a tracked hypothesis family and a testable spec, closing the loop."),
        "benchmark": ("Replay the 2026-12-26 postmortem through the loop. PASS if every root-cause slice yields one registry "
                      "entry and zero manual steps."),
    },
]


# --------------------------------------------------------------------------- #
# Facts
# --------------------------------------------------------------------------- #
def read_feature_queue(limit: int = 5) -> list[dict]:
    p = C.REPO / "research" / "loss_autopsy" / "feature_improvement_queue.jsonl"
    out = []
    if not p.exists():
        return out
    try:
        with open(p, "r", errors="replace") as f:
            for i, line in enumerate(f):
                if i >= 200 or len(out) >= limit:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                ev = d.get("evidence") or {}
                out.append({
                    "id": d.get("id"), "slate": d.get("slate"), "severity": d.get("severity"),
                    "fix_type": d.get("fix_type"), "target": d.get("target"),
                    "slice": (d.get("affected_slice") or {}).get("value"),
                    "dimension": (d.get("affected_slice") or {}).get("dimension"),
                    "platform": (d.get("affected_slice") or {}).get("platform"),
                    "proposal": str(d.get("proposal") or "")[:180],
                    "n": ev.get("n"), "actual_hit_rate": ev.get("actual_hit_rate"),
                    "flags": ev.get("flags") or [],
                })
    except Exception:
        pass
    return out


def gather_facts(args) -> dict:
    as_of = args.as_of or C.pt_date_str()
    recent = C.scan_recent_outputs(days=float(args.cross_week_days))
    window_s = float(args.window_hours) * 3600.0
    short = [r for r in recent if float(r.get("age_hours", 1e9)) * 3600.0 <= window_s]

    tag_counts = Counter()
    tag_examples: dict[str, list[str]] = {}
    for r in recent:
        for t in r["tags"]:
            tag_counts[t] += 1
            ex = tag_examples.setdefault(t, [])
            if r["path"] not in ex and len(ex) < 4:
                ex.append(r["path"])
    short_tag_counts = Counter()
    for r in short:
        for t in r["tags"]:
            short_tag_counts[t] += 1
    short_tag_examples: dict[str, list[str]] = {}
    for r in short:
        for t in r["tags"]:
            ex = short_tag_examples.setdefault(t, [])
            if r["path"] not in ex and len(ex) < 3:
                ex.append(r["path"])

    verdict_counts = Counter()
    kills = []
    for r in recent:
        v = (r.get("verdict") or "").upper()
        if not v:
            continue
        if "KILL" in v:
            verdict_counts["KILL"] += 1
            if len(kills) < 6:
                kills.append((r["path"], r["verdict"]))
        elif "NO EDGE" in v:
            verdict_counts["NO EDGE"] += 1
        elif "EDGE" in v:
            verdict_counts["EDGE-or-other"] += 1
        else:
            verdict_counts["OTHER"] += 1

    sports_counts = Counter()
    for r in recent:
        for s in r.get("sports", []):
            sports_counts[s.upper()] += 1

    exp = C.scan_experiment_log(days_back=float(args.cross_week_days), as_of=as_of)
    bets = C.scan_real_bets(days_back=float(args.cross_week_days), as_of=as_of)
    autopsy = C.scan_loss_autopsy()
    feature_queue = read_feature_queue()
    alpha = C.read_alpha_digest()
    expl = C.read_exploration_logs()
    fams = C.load_families()
    queue_obj = C.load_json(C.QUEUE_JSON, default={}) or {}
    qitems = queue_obj.get("items") or []

    return {
        "as_of": as_of,
        "date_str": as_of,
        "compact": as_of.replace("-", ""),
        "stamp": C.pt_stamp(),
        "window_hours": float(args.window_hours),
        "cross_week_days": float(args.cross_week_days),
        "recent": recent,
        "short": short,
        "tag_counts": tag_counts,
        "tag_examples": tag_examples,
        "short_tag_counts": short_tag_counts,
        "short_tag_examples": short_tag_examples,
        "verdict_counts": verdict_counts,
        "kills": kills,
        "sports_counts": sports_counts,
        "experiment_log": exp,
        "real_bets": bets,
        "autopsy": autopsy,
        "feature_queue": feature_queue,
        "alpha": alpha,
        "exploration_logs": expl,
        "families": fams,
        "queue_items_total": len(qitems),
        "queue_items_recent14": sum(1 for i in qitems if str(i.get("created_at") or "") >= "2026-12-13"),
    }


# --------------------------------------------------------------------------- #
# Next-day evidence-based hypotheses
# --------------------------------------------------------------------------- #
STANDARD_GATE = (
    "PASS (EDGE) only if OOS net fee-adjusted EV > 0 with date-cluster 95% CI lower bound > 0, "
    "BH q <= 0.05 over <= 12 pre-registered cells, n >= 50, and blind_recompute.py exits PROMOTE_OK; "
    "otherwise NO EDGE / INCONCLUSIVE."
)


def build_next_hypotheses(facts: dict) -> list[dict]:
    cands: list[dict] = []
    fq = facts.get("feature_queue") or []
    prot = None
    for row in fq:
        if str(row.get("slice") or "").upper() == "PROT":
            prot = row
            break
    if prot is None and fq:
        prot = fq[0]

    if prot:
        cands.append({
            "key": "h_prot_slice_veto_reprice",
            "slug": "prot-slice-veto-reprice",
            "title": "PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)",
            "hypothesis": (
                f"The PROT-protected leg slice is overpriced: over the last 7d n={prot.get('n')} legs hit "
                f"{float(prot.get('actual_hit_rate') or 0):.4f} vs ask-implied price ~0.881 while flags show "
                f"{', '.join(prot.get('flags') or []) or 'hit_rate_below_price'}. Hypothesis: a pre-registered "
                "veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample."),
            "evidence": (
                f"research/loss_autopsy/feature_improvement_queue.jsonl slice {prot.get('platform')}/{prot.get('slice')} "
                f"(id {prot.get('id')}, severity {prot.get('severity')}); research/loss_autopsy/postmortems/postmortem_latest.md; "
                "master audit: 0 certified forward real-fee winners."),
            "data": (
                "research/model_continuous/quote_time_log/log/*.parquet (ET slate_date via America/New_York, "
                "15+ dates / 23k+ legs from quote_time_log + results.jsonl); research/freebuff_runs/_fbq711_work/f3_panel.parquet; "
                "research/loss_autopsy/counterfactuals_all.jsonl; read-only data/real_kalshi_combos.jsonl for ticket post-mortems only."),
            "split": (
                "Derive/train slice stats through 2026-12-12; walk-forward test 2026-12-13..2026-12-26 ET "
                "(max_date <= 2026-12-26; Dec 27+ holdout sealed)."),
            "gate": STANDARD_GATE,
            "artifacts": (
                "research/freebuff_runs/dream_h1_prot_slice_veto_reprice.md, "
                "research/freebuff_runs/dream_h1_prot_slice_veto_reprice.json, "
                "per-row predictions CSV research/freebuff_runs/dream_h1_prot_slice_veto_reprice_preds.csv "
                "(delete after frozen_evaluator.py per disk hygiene)."),
            "score": 3.2 + (0.5 if prot.get("severity") == "high" else 0.0),
            "source": "loss_autopsy feature_improvement_queue",
        })

    # alpha digest top concept -> concrete test (copula / calibration / market microstructure)
    alpha_items = facts.get("alpha", {}).get("items") or []
    top = alpha_items[0] if alpha_items else None
    top_concepts = " ".join(i.get("concepts", "") for i in alpha_items[:5]).lower()
    if top and ("copula" in top_concepts or "correlation" in top_concepts or "joint" in top_concepts):
        cands.append({
            "key": "h_copula_joint_tail_pricing",
            "slug": "copula-joint-tail-pricing",
            "title": "Copula joint-tail pricing for same-game pairs under the real RFQ envelope",
            "hypothesis": (
                "A frozen empirical copula (tail dependence) beats the product of marginals for same-game pair legs, "
                "and keeps positive net EV after exact Kalshi fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks."),
            "evidence": (
                f"ALPHA_DIGEST top item '{top.get('title')}' (score {top.get('score')}, concepts: {top.get('concepts')}); "
                "GC-006 E1 historical same-player lifts 1.05-1.62 vs realized F3 1.017-1.106, product-of-asks +0.96% but "
                "RFQ/haircut -10.2% to -15.0%; ledger positive_correlation_stacks dead-end 0.97, best forward t=2.14."),
            "data": (
                "research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; "
                "research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet (outcomes only, never for ROI); "
                "research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker sim input)."),
            "split": (
                "Fit copula on 2023-24..2025-26 outcomes only; freeze; test on Dec-2026 F3 real asks "
                "2026-12-03..2026-12-26 (18 ET dates, 57,566 side-legs), max_date <= 2026-12-26."),
            "gate": STANDARD_GATE,
            "artifacts": (
                "research/freebuff_runs/dream_h2_copula_joint_tail_pricing.md, "
                "research/freebuff_runs/dream_h2_copula_joint_tail_pricing.json, "
                "per-row predictions CSV research/freebuff_runs/dream_h2_copula_joint_tail_pricing_preds.csv "
                "(delete after evaluation)."),
            "score": 2.6 + float(top.get("score", 0.0)) / 10.0,
            "source": "ALPHA_DIGEST + GC-006 E1",
        })
    elif top_concepts:
        cands.append({
            "key": "h_alpha_top_concept",
            "slug": "alpha-top-concept-test",
            "title": f"Forward real-ask test of ALPHA_DIGEST top concept: {top.get('title', '')[:80]}",
            "hypothesis": (
                f"The top-ranked external idea (score {top.get('score')}, concepts: {top.get('concepts')}) yields "
                "a forward real-ask edge on Dec-2026 F3 panels after exact fee and RFQ/maker fill costs."),
            "evidence": f"research/alpha_scanner/ALPHA_DIGEST.md candidate {top.get('candidate') or 'n/a'}; master audit 0 certified winners.",
            "data": "research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/fbq404_work/shadow_sim.parquet.",
            "split": "Train on data through 2026-11-30; walk-forward test 2026-12-01..2026-12-26 ET (max_date <= 2026-12-26).",
            "gate": STANDARD_GATE,
            "artifacts": ("research/freebuff_runs/dream_h2_alpha_top_concept.md, research/freebuff_runs/dream_h2_alpha_top_concept.json, "
                          "per-row predictions CSV research/freebuff_runs/dream_h2_alpha_top_concept_preds.csv."),
            "score": 2.4,
            "source": "ALPHA_DIGEST",
        })

    # environment / injury schedule untested gap
    env = facts.get("families", {}).get("environment_injury_schedule", {})
    if env:
        cands.append({
            "key": "h_late_scratch_usage_lag",
            "slug": "late-scratch-usage-lag",
            "title": "Late-scratch usage-redistribution lag on secondary starters",
            "hypothesis": (
                "When a >=25% usage starter is ruled OUT within 2 hours of tip-off, teammate alt-line unders/overs and "
                "1H totals remain priced from pre-news quotes for a measurable lag window; a pre-registered post-news "
                "test captures positive fee-adjusted EV on real asks."),
            "evidence": (
                f"ledger environment_injury_schedule: versions={env.get('versions_tested')}, dead-end={env.get('dead_end_rate')}, "
                "seed untested=306; research/runpod_gpu/batch19_injury_latency_report.md; quote_time_log carries post-news snapshots."),
            "data": (
                "research/model_continuous/quote_time_log/log/*.parquet (ET slate_date); "
                "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; "
                "research/forward_tracker/results.jsonl; research/freebuff_runs/fbq795_work/f3_panel.parquet."),
            "split": (
                "Pre-register scratch window on data through 2026-12-05; walk-forward test 2026-12-06..2026-12-26 ET "
                "(max_date <= 2026-12-26)."),
            "gate": STANDARD_GATE,
            "artifacts": (
                "research/freebuff_runs/dream_h3_late_scratch_usage_lag.md, "
                "research/freebuff_runs/dream_h3_late_scratch_usage_lag.json, "
                "per-row predictions CSV research/freebuff_runs/dream_h3_late_scratch_usage_lag_preds.csv."),
            "score": 2.0 + (0.5 if facts.get("tag_counts", {}).get("coverage_join_gap", 0) > 0 else 0.0),
            "source": "hypothesis_families ledger gap + runpod batch19",
        })

    cands.sort(key=lambda c: -float(c["score"]))
    return cands


# --------------------------------------------------------------------------- #
# Architectural RFCs
# --------------------------------------------------------------------------- #
def evidence_brief(facts: dict) -> str:
    tc = facts.get("tag_counts", {})
    parts = []
    top_tags = sorted(tc.items(), key=lambda kv: -kv[1])[:4]
    if top_tags:
        parts.append("recent report failure tags: " + ", ".join(f"{k}={v}" for k, v in top_tags))
    exp = facts.get("experiment_log", {})
    if exp.get("rows"):
        parts.append(
            f"experiment_log last {int(facts.get('cross_week_days', 14))}d rows={exp.get('rows')} "
            f"invalid_fee={exp.get('invalid_fee')} discard={exp.get('n_discard')} "
            f"keep={exp.get('keep')} paper_candidate={exp.get('paper_candidate')}")
    rb = facts.get("real_bets", {})
    if rb.get("tickets"):
        roi = f"{rb['roi']:+.3f}" if rb.get("roi") is not None else "n/a"
        parts.append(f"settled real tickets in window={rb['tickets']} win_rate={rb.get('win_rate')} net_pnl={rb.get('pnl_sum')} roi={roi}")
    return "; ".join(parts) if parts else "no structured evidence in window"


def build_rfcs(facts: dict, state: dict) -> list[dict]:
    tc = facts.get("tag_counts", {})
    rows = []
    for tmpl in RFC_TEMPLATES:
        score = sum(float(tc.get(t, 0)) for t in tmpl["triggers"]) + 1.0
        rows.append((score, tmpl))
    rows.sort(key=lambda x: -x[0])

    done_keys = set(state.get("rfcs_keys_done") or [])
    fresh = [r for r in rows if r[1]["key"] not in done_keys]
    picked = fresh[:2]
    if len(picked) < 2:
        reuse = [r for r in rows if r[1]["key"] in done_keys][: 2 - len(picked)]
        picked += reuse
    out = []
    for i, (score, tmpl) in enumerate(picked, 1):
        ev = evidence_brief(facts)
        rfc = dict(tmpl)
        rfc["score"] = round(float(score), 2)
        rfc["root_cause_rendered"] = tmpl["root_cause"].replace("{evidence}", ev)
        rfc["rfc_id"] = f"RFC-DREAM-{facts['compact']}-{i:02d}"
        out.append(rfc)
    return out


# --------------------------------------------------------------------------- #
# Contrarian invention
# --------------------------------------------------------------------------- #
def _rotate_bonus(date_str: str, mech_id: str) -> float:
    h = hashlib.sha256(f"{date_str}:{mech_id}".encode()).hexdigest()
    return int(h[:6], 16) / float(0xFFFFFF) * 0.35


def build_contrarian(facts: dict, state: dict) -> list[dict]:
    tc = facts.get("tag_counts", {})
    recent_map = state.get("contrarian_recent") or {}
    date_str = facts["date_str"]
    picked = []
    for cat in CATEGORY_LABELS:
        best = None
        for m in MECHANISMS:
            if m["category"] != cat:
                continue
            boost = sum(min(float(tc.get(t, 0)), 40.0) / 40.0 for t in m["evidence_boost"])
            score = 1.0 + 0.8 * boost + _rotate_bonus(date_str, m["id"])
            last = recent_map.get(m["id"])
            if last and last >= date_str:
                score -= 2.0
            elif last:
                try:
                    d1 = datetime.strptime(last, "%Y-%m-%d")
                    d2 = datetime.strptime(date_str, "%Y-%m-%d")
                    if (d2 - d1).days < 14:
                        score -= 1.2
                except Exception:
                    pass
            if best is None or score > best[0]:
                best = (score, m)
        if best is not None:
            m = dict(best[1])
            m["score"] = round(float(best[0]), 3)
            m["invented_pt"] = facts["stamp"]
            m["invented_date_pt"] = date_str
            picked.append(m)
    picked.sort(key=lambda x: -float(x["score"]))
    for i, m in enumerate(picked, 1):
        m["rank"] = i
    return picked


# --------------------------------------------------------------------------- #
# Renderers
# --------------------------------------------------------------------------- #
def render_journal(facts: dict, next_hyps: list[dict], rfcs: list[dict],
                   contrarian: list[dict], queued_paths: list[str],
                   retired_fams: list[str], pass_no: int = 1) -> str:
    tc = facts.get("tag_counts", {})
    stc = facts.get("short_tag_counts", {})
    exp = facts.get("experiment_log", {})
    rb = facts.get("real_bets", {})
    au = facts.get("autopsy", {})
    alpha = facts.get("alpha", {})
    date_str = facts["date_str"]
    heading = f"## Dream Pass {date_str} (PT)"
    if pass_no > 1:
        heading += f" (run {pass_no})"

    lines = [heading, ""]
    lines.append(f"- Pass time: {facts['stamp']} | recent window: last {int(facts['window_hours'])}h | "
                 f"cross-week horizon: {int(facts['cross_week_days'])} days | as_of {facts['as_of']} "
                 f"(evaluation slate max_date <= {C.MAX_SLATE_DATE})")
    lines.append(f"- Inputs scanned: {len(facts['recent'])} recent research files "
                 f"({len(facts['short'])} in last {int(facts['window_hours'])}h), "
                 f"{alpha.get('n_items', 0)} alpha-digest items, {exp.get('rows', 0)} experiment-log rows "
                 f"({exp.get('n_studies', 0)} studies), {rb.get('tickets', 0)} settled real tickets in window, "
                 f"{len(facts.get('exploration_logs') or [])} exploration-log lines, "
                 f"{len(facts.get('feature_queue') or [])} loss-autopsy feature-queue rows.")
    lines.append("")

    lines.append("### 1. What changed (last 24-72h)")
    vc = facts.get("verdict_counts", {})
    if facts["short"]:
        lines.append(f"- Recent files: {len(facts['short'])}. Verdict mix in cross-week outputs: "
                     + ", ".join(f"{k}={v}" for k, v in vc.most_common(5)))
        for r in facts["short"][:6]:
            v = r["verdict"] or "(no explicit verdict line)"
            lines.append(f"  - `{r['path']}` ({r['mtime_pt']} PT) — {v[:130]}")
    else:
        lines.append("- No new research files in the last 24-72h window.")
    if exp.get("rows"):
        lines.append(f"- Experiment log: {exp.get('rows')} rows / {exp.get('n_studies')} studies since {exp.get('cutoff')}; "
                     f"discard={exp.get('n_discard')}, invalid_fee={exp.get('invalid_fee')}, keep={exp.get('keep')}, "
                     f"paper_candidate={exp.get('paper_candidate')}. Top logged families: "
                     + ", ".join(f"{k}={v}" for k, v in (exp.get("top_families") or [])[:5]))
    if facts.get("exploration_logs"):
        for e in facts["exploration_logs"][:3]:
            lines.append(f"- EXPLORATION_LOG `{e['path']}`: {e['line']}")
    else:
        lines.append("- `EXPLORATION_LOG.md` is present but empty (no new entries).")
    lines.append("")

    lines.append("### 2. Recurring failure modes (7-14 day cross-week)")
    lines.append("| Failure mode | Cross-week hits | 24-72h hits | Example evidence |")
    lines.append("|---|---:|---:|---|")
    for tag, n in sorted(tc.items(), key=lambda kv: -kv[1])[:8]:
        ex = facts["tag_examples"].get(tag, [])[:2]
        lines.append(f"| {tag} | {n} | {stc.get(tag, 0)} | {', '.join('`'+e+'`' for e in ex) or '—'} |")
    if not tc:
        lines.append("| (none detected) | 0 | 0 | — |")
    lines.append("")

    lines.append("### 3. Cross-sport blind spots")
    concepts = Counter()
    for it in (alpha.get("items") or [])[:10]:
        for c in re.split(r"[,;/|]", it.get("concepts") or ""):
            c = c.strip().lower()
            if c:
                concepts[c] += 1
    if concepts:
        lines.append("- Alpha concepts with no certified cross-sport family: "
                     + ", ".join(f"`{c}`" for c, _ in concepts.most_common(6)))
    sports = facts.get("sports_counts", Counter())
    if sports:
        lines.append("- Sports mentioned in recent reports: "
                     + ", ".join(f"{s}={n}" for s, n in sports.most_common()))
    lines.append(f"- Coverage/join gaps flagged in {tc.get('coverage_join_gap', 0)} recent files "
                 f"(examples: {', '.join(facts['tag_examples'].get('coverage_join_gap', [])[:2]) or 'n/a'}).")
    retired = retired_fams
    lines.append(f"- Retired dead-end families (compute migrated away): {', '.join(retired) if retired else 'none yet'}.")
    lines.append("")

    lines.append("### 4. Real-ticket post-mortems (read-only `data/real_kalshi_combos.jsonl`)")
    if rb.get("present"):
        roi = f"{rb['roi']:+.2%}" if rb.get("roi") is not None else "n/a"
        wr = f"{rb['win_rate']:.1%}" if rb.get("win_rate") is not None else "n/a"
        lines.append(f"- Window {rb.get('cutoff')}..{rb.get('max_date')}: tickets={rb.get('tickets')}, "
                     f"wins={rb.get('wins')}, losses={rb.get('losses')}, win_rate={wr}, "
                     f"stake=${rb.get('stake_sum')}, net_pnl=${rb.get('pnl_sum')}, ROI={roi} "
                     f"(dates {rb.get('date_min')}..{rb.get('date_max')}).")
    else:
        lines.append("- `data/real_kalshi_combos.jsonl` not found.")
    if au.get("root_causes"):
        lines.append("- Latest loss autopsy root causes (Kalshi missed occurrences): "
                     + ", ".join(f"{k}={v['kalshi']}" for k, v in au["root_causes"].items()))
    if facts.get("feature_queue"):
        fq0 = facts["feature_queue"][0]
        lines.append(f"- Top flagged slice: {fq0.get('platform')}/{fq0.get('slice')} n={fq0.get('n')} "
                     f"hit_rate={fq0.get('actual_hit_rate')} flags={fq0.get('flags')}")
    lines.append("")

    lines.append("### 5. High-conviction next hypotheses")
    for i, h in enumerate(next_hyps, 1):
        lines.append(f"{i}. **{h['title']}** (score {h['score']:.2f}, source: {h['source']})")
        lines.append(f"   - Hypothesis: {h['hypothesis']}")
        lines.append(f"   - Evidence: {h['evidence']}")
    lines.append("")

    lines.append("### 6. Mandatory architectural questions (task tunnel-vision cure)")
    top_tag = sorted(tc.items(), key=lambda kv: -kv[1])[:1]
    top_tag_txt = f"`{top_tag[0][0]}` ({top_tag[0][1]} files)" if top_tag else "no dominant tag"
    root_map = {
        "rfq_premium_haircut": "RFQ premium/haircut is not priced into candidate evaluation",
        "fee_drag": "exact taker fee and liquidity cost are missing or inconsistent across studies",
        "maker_adverse_selection": "maker fills are evaluated without fill-conditional adverse selection",
        "multiplicity_failure": "cells are tested without a pre-registered budget, so the best-of-N fails BH",
        "coverage_join_gap": "coverage/join gaps are found mid-study instead of from one canonical ET-date panel",
        "historical_to_realized_decay": "historical dependence/lift decays in forward real-ask data",
        "low_power_small_n": "events are too rare for the tested sample, so effects stay underpowered",
        "leakage_finding": "leakage checks are re-done per study instead of by one shared pipeline",
        "threshold_symptom_tuning": "threshold/filter tweaks patch symptoms of one missing joint model",
        "crash_or_infra": "infrastructure/session failures interrupt otherwise valid tests",
    }
    top_tag_key = top_tag[0][0] if top_tag else ""
    root_reason = root_map.get(top_tag_key, "repeated studies re-discover the same dead end")
    tag_summary = ", ".join(f"`{k}`={v}" for k, v in sorted(tc.items(), key=lambda kv: -kv[1])[:3])
    lines.append(f"1. **Root-cause pattern (what one flaw explains 3+ dead ends/losses?):** {root_reason}. "
                 f"Window keyword hits: {tag_summary} ({top_tag_txt}); experiment-log invalid_fee rows="
                 f"{exp.get('invalid_fee', 0)}; repeated RFQ/fee-dead combo and period studies (GC-006 E1/E3/E6, "
                 f"MA-01/02/03, FBQ-870) die on the same class of cost/multiplicity gap.")
    lines.append(f"2. **Symptom vs. architecture:** we keep adding thresholds/filters (blowout margins, spread gates, "
                 f"price bands) instead of one shared real-fill cost envelope + canonical ET-date quote panel + joint "
                 f"game-script simulator; see RFCs {', '.join(r['rfc_id'] for r in rfcs)}.")
    lines.append("3. **What haven't we built yet?:** (a) a fill-conditional maker digital twin wired into the evaluator; "
                 "(b) a unified empirical-Bayes calibration layer with frozen walk-forward priors; "
                 "(c) a lineup-graph / foul-trouble hazard simulator. The contrarian backlog below ranks the top 3 "
                 "non-consensus inventions from adjacent fields.")
    lines.append("")

    lines.append("### 7. Tonight's outputs")
    for i, r in enumerate(rfcs):
        qnote = "prototype spec auto-queued" if i == 0 else "owners Devon + Maya; spec available for next pass"
        lines.append(f"- RFC: `{r['rfc_id']}` — {r['title']} ({qnote})")
    for c in contrarian:
        lines.append(f"- Contrarian rank {c['rank']} ({CATEGORY_LABELS[c['category']]}, score {c['score']}): **{c['title']}** "
                     f"[{c['id']}] — {c['non_consensus']}")
    if queued_paths:
        for qp in queued_paths:
            lines.append(f"- Auto-queued spec: `{qp}`")
    else:
        lines.append("- Auto-queued specs: none (dry-run, --no-queue, or already queued today).")
    lines.append("")
    return "\n".join(lines) + "\n"


def render_rfc_section(facts: dict, rfc: dict, queued_spec: str | None) -> str:
    lines = []
    lines.append(f"## {rfc['rfc_id']} — {rfc['title']}")
    lines.append("")
    lines.append(f"- **Status:** PROPOSED (isolated prototype only; never edits live production code) | "
                 f"created {facts['stamp']} | trigger score {rfc['score']}")
    lines.append(f"- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)")
    lines.append(f"- **Auto-queued prototype spec:** {('`' + queued_spec + '`') if queued_spec else '*(not queued this pass)*'}")
    lines.append("")
    lines.append(f"### Problem statement")
    lines.append(rfc["problem"])
    lines.append("")
    lines.append("### Root cause (evidence from past runs)")
    lines.append(rfc["root_cause_rendered"])
    lines.append("")
    lines.append("### Proposed clean architecture")
    lines.append(rfc["architecture"])
    lines.append("")
    lines.append("### Expected impact")
    lines.append(rfc["impact"])
    lines.append("")
    lines.append("### Isolated benchmark test")
    lines.append(rfc["benchmark"])
    lines.append("")
    lines.append("### Guardrails")
    lines.append("- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.")
    lines.append("- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.")
    lines.append("- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.")
    lines.append("- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with "
                 "fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.")
    lines.append("- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.")
    lines.append("")
    return "\n".join(lines) + "\n"


def render_contrarian_section(facts: dict, contrarian: list[dict]) -> str:
    lines = []
    lines.append(f"## Dream Pass {facts['date_str']} (PT) — New inventions (ranked)")
    lines.append("")
    lines.append("| Rank | ID | Field | Title | Score | Evidence fit |")
    lines.append("|---:|---|---|---|---:|---|")
    for c in contrarian:
        lines.append(f"| {c['rank']} | {c['id']} | {CATEGORY_LABELS[c['category']]} | {c['title']} | {c['score']} | "
                     f"{', '.join(c['evidence_boost'])} |")
    lines.append("")
    for c in contrarian:
        lines.append(f"### {c['rank']}. [{c['id']}] {c['title']} ({CATEGORY_LABELS[c['category']]})")
        lines.append(f"- **Non-consensus claim:** {c['non_consensus']}")
        lines.append(f"- **Mechanism:** {c['mechanism']}")
        lines.append(f"- **Data:** {c['data']}")
        lines.append(f"- **Isolated test design:** {c['test']}")
        lines.append(f"- **Falsification gate:** {c['falsify']}")
        lines.append(f"- **Owner tags:** Devon (Builder) prototypes; Maya (Red-Team Auditor) checks leakage, exact fee, "
                     f"multiplicity, and maker adverse selection.")
        lines.append("")
    return "\n".join(lines) + "\n"


def render_queue_spec(facts: dict, spec_id: str, kind: str, title: str, hypothesis: str,
                      evidence: str, data: str, split: str, gate: str, artifacts: str,
                      extra_roles: str = "") -> str:
    lines = [
        f"# {spec_id}: {title}",
        "",
        f"**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass {facts['date_str']} PT, {kind}).  ",
        "**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. "
        "**Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.",
        "",
        "## Objective / Hypothesis",
        hypothesis,
        "",
        f"Evidence feeding this spec: {evidence}",
        "",
        "## Data & Fixed Split",
        f"Data: {data}",
        "",
        f"Fixed split: {split}",
        "",
        "## Output Artifacts",
        artifacts,
        "",
        "## Pass/Fail Gate",
        gate,
        "",
        "## Non-Negotiable Hard Limits (MUST OBEY)",
        "- Read-only SQLite only via URI `file:<path>?mode=ro` if absolutely needed; NEVER touch `master.db`, `pm.db`, "
        "`snapshots.db`, `odds_hist.db`, `-wal`/`-shm`; prefer existing derived parquet/jsonl.",
        "- Never place/modify live orders or RFQs; never call trading APIs; never read or print credential files or API keys.",
        "- Never edit live models, recorders, port 8787, or running processes; never git push (local commits only and only if asked).",
        "- Research only; all new scripts/outputs inside `research/freebuff_runs/`; evaluation slate dates max 2026-12-26 "
        "(Dec 27+ and Dec 28-Feb 25 holdout sealed); never overwrite a git-tracked report (`git ls-files --error-unmatch` first).",
        "- CoS-064 Guardrail 1: real-vig `consensus_main` or real Kalshi asks only; NEVER use `translated_main_fair` "
        "(fair == ask, zero-vig synthetic rows) for any ROI or EDGE claim.",
        "- CoS-064 Guardrail 2: convert UTC timestamps to America/New_York ET `slate_date` before joining `quote_time_log` "
        "and box-score data; require full multi-date Dec-2026 F3 coverage (15+ ET dates, 23k+ legs from `quote_time_log` + "
        "`results.jsonl`), never single-date `real_kalshi_combos.jsonl` alone.",
        "- CoS-064 Guardrail 3: any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` "
        "against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` was offloaded by Backup Bot) "
        "for fill-conditional adverse-selection simulation (`E[y | ask_crosses_bid_pretip]`, strict `min ask <= L` at bid and "
        "bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in.",
        "- CoS-108: offload heavy Python compute to Runpod first until exhausted, then Agent37 only, via (`research/agent37_fleet/agent37_runner.py run-batch ...`) "
        "and keep local Python lightweight (<512 MB RAM); read concise JSON summaries only.",
        "- Disk hygiene: delete intermediate prediction dumps (`*_preds.csv`, `*_predictions.parquet`, etc.) after "
        "`frozen_evaluator.py` / `blind_recompute.py`; keep compact eval JSONs, report, and scripts only.",
        "",
        "## Red-Team Checklist (Maya)",
        "- [ ] Split is strictly chronological; no post-tip data or holdout leakage (ET slate_date joins only).",
        "- [ ] Exact Kalshi fee and RFQ/maker fill assumptions re-checked from raw quotes.",
        "- [ ] Multiplicity controlled (pre-registered cells, BH q <= 0.05).",
        "- [ ] `frozen_evaluator.py` / `blind_recompute.py` rerun before any promote.",
    ]
    if extra_roles:
        lines += ["", "## Roles", extra_roles]
    lines.append("")
    return "\n".join(lines)


def append_section(path: Path, header: str, section: str, date_str: str, force_new: bool = False) -> Path:
    target = C.safe_target(path, date_str)
    target.parent.mkdir(parents=True, exist_ok=True)
    existing = ""
    if target.exists():
        try:
            existing = target.read_text(errors="replace")
        except Exception:
            existing = ""
    if not existing.strip():
        with open(target, "w") as f:
            f.write(header.rstrip() + "\n\n")
            f.write(section.rstrip() + "\n")
        return target
    # avoid duplicating the same pass heading
    first_line = section.strip().splitlines()[0] if section.strip() else ""
    if not force_new and first_line and first_line in existing:
        return target
    with open(target, "a") as f:
        f.write("\n---\n\n")
        f.write(section.rstrip() + "\n")
    return target


def load_state() -> dict:
    return C.load_json(C.STATE, default={}) or {}


def save_state(state: dict, date_str: str, dry_run: bool) -> None:
    if dry_run:
        return
    p = C.safe_target(C.STATE, date_str)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w") as f:
        json.dump(state, f, indent=2, sort_keys=False)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Nightly Dreaming Synthesizer (zero-Grok, read-only)")
    ap.add_argument("--dry-run", action="store_true", help="compute and print; write nothing")
    ap.add_argument("--no-queue", action="store_true", help="do not write queue specs")
    ap.add_argument("--force", action="store_true", help="run again on the same PT date")
    ap.add_argument("--force-queue", action="store_true", help="queue specs even if already queued today")
    ap.add_argument("--as-of", default=None, help="PT date YYYY-MM-DD (default: today PT)")
    ap.add_argument("--window-hours", type=float, default=72.0)
    ap.add_argument("--cross-week-days", type=float, default=14.0)
    ap.add_argument("--max-hypotheses", type=int, default=2)
    ap.add_argument("--max-contrarian-queue", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    facts = gather_facts(args)
    date_str = facts["date_str"]
    state = load_state()

    # Idempotency: one pass per PT date unless --force
    state_path = C.STATE
    if (not args.force and state.get("last_pass_date_pt") == date_str
            and Path(state_path).exists()):
        print(f"[dreamer] pass already done for {date_str} PT; use --force to re-run")
        return 0

    pass_no = int(state.get("pass_count_by_date", {}).get(date_str, 0)) + 1 if args.force else 1
    if args.force and state.get("last_pass_date_pt") == date_str:
        pass_no = int(state.get("last_pass_no", 1)) + 1

    next_hyps = build_next_hypotheses(facts)
    rfcs = build_rfcs(facts, state)
    contrarian = build_contrarian(facts, state)

    fams = facts.get("families", {})
    retired_fams = sorted([f for f, r in fams.items() if r.get("retired")])

    queued_paths: list[str] = []
    queue_plan: list[tuple[str, dict]] = []

    already_queued_today = any(date_str.replace("-", "") in q for q in (state.get("queued_specs") or []))
    if not args.no_queue and (args.force_queue and args.force or not already_queued_today):
        compact = facts["compact"]
        # 1-2 top next-day hypotheses
        for i, h in enumerate(next_hyps[: max(1, args.max_hypotheses)], 1):
            spec_id = f"00_FBQ-DREAM-{compact}-T{i}-{h['slug']}"
            queue_plan.append((spec_id, {
                "role": "hyp",
                "kind": "top next-day test",
                "title": h["title"],
                "hypothesis": h["hypothesis"],
                "evidence": h["evidence"],
                "data": h["data"],
                "split": h["split"],
                "gate": h["gate"],
                "artifacts": h["artifacts"],
                "roles": "",
            }))
        # top RFC prototype
        if rfcs:
            r = rfcs[0]
            spec_id = f"00_FBQ-DREAM-{compact}-RFC1-{r['slug']}"
            queue_plan.append((spec_id, {
                "role": "rfc",
                "kind": f"architectural RFC prototype ({r['rfc_id']})",
                "title": f"Prototype + isolated benchmark: {r['title']}",
                "hypothesis": f"Prototype {r['rfc_id']} in isolation and run its pre-registered benchmark. "
                              f"Problem: {r['problem']}",
                "evidence": r["root_cause_rendered"],
                "data": "research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet; "
                        "research/freebuff_runs/fbq795_work/f3_panel.parquet; research/freebuff_runs/fbq404_work/shadow_sim.parquet; "
                        "research/freebuff_runs/gc006_f3_coverage_audit.json; research/freebuff_runs/experiment_log.jsonl.",
                "split": "Fixed chronological split: build/calibrate on data through 2026-12-02; evaluate 2026-12-03..2026-12-26 ET "
                         "(max_date <= 2026-12-26).",
                "gate": "Pass/Fail: " + r["benchmark"],
                "artifacts": "research/freebuff_runs/dream_rfc_prototype_report.md, research/freebuff_runs/dream_rfc_prototype_results.json, "
                             "prototype script(s) under research/freebuff_runs/dream_rfc_work/.",
                "roles": "Devon (Builder): prototype the isolated module and run the benchmark. "
                         "Maya (Red-Team Auditor): verify no live code was edited, check leakage/fees/multiplicity, "
                         "confirm real-ask/RFQ evidence.",
            }))
        # top contrarian
        for i, c in enumerate(contrarian[: max(1, args.max_contrarian_queue)], 1):
            spec_id = f"00_FBQ-DREAM-{compact}-C{i}-{c['slug'].replace('_', '-')}"
            queue_plan.append((spec_id, {
                "role": "contrarian",
                "kind": f"contrarian prototype rank {c['rank']} ({c['id']}, {CATEGORY_LABELS[c['category']]})",
                "title": f"Contrarian prototype: {c['title']}",
                "hypothesis": f"{c['non_consensus']} Test: {c['mechanism']}",
                "evidence": f"Invented by dream pass {date_str} (score {c['score']}, evidence fit: {', '.join(c['evidence_boost'])}); "
                            "see research/dreamer/CONTRARIAN_BACKLOG.md.",
                "data": c["data"],
                "split": "Fixed chronological split: fit/calibrate on data through 2026-12-02; walk-forward test 2026-12-03..2026-12-26 ET "
                         "(max_date <= 2026-12-26; Dec 27+ holdout sealed).",
                "gate": "PASS (EDGE) only if pre-registered cells clear date-cluster t >= 3.0, BH q <= 0.05, n >= 50 with "
                        "real-fee positive EV; otherwise NO EDGE / INCONCLUSIVE. " + c["falsify"],
                "artifacts": f"research/freebuff_runs/dream_c{i}_{c['slug'].replace('_', '-')}_report.md, "
                             f"research/freebuff_runs/dream_c{i}_{c['slug'].replace('_', '-')}_results.json, "
                             f"per-row predictions research/freebuff_runs/dream_c{i}_{c['slug'].replace('_', '-')}_preds.csv (delete after evaluation).",
                "roles": "Devon (Builder): prototype and test the mechanism in isolation. "
                         "Maya (Red-Team Auditor): adversarial review for leakage, fees, multiplicity and maker adverse selection.",
            }))

    queued_by_role: dict[str, str] = {}
    for spec_id, body in queue_plan:
        if args.dry_run:
            qp_rel = f"research/freebuff_runs/queue/{spec_id}.md"
            queued_paths.append(qp_rel)
            if body.get("role") == "rfc":
                queued_by_role.setdefault("rfc", qp_rel)
            continue
        qp = C.unique_queue_path(C.QUEUE_DIR, spec_id)
        qp.parent.mkdir(parents=True, exist_ok=True)
        spec_md = render_queue_spec(
            facts, qp.stem, body["kind"], body["title"], body["hypothesis"], body["evidence"],
            body["data"], body["split"], body["gate"], body["artifacts"], body["roles"])
        with open(qp, "w") as f:
            f.write(spec_md)
        qp_rel = str(qp.relative_to(C.REPO))
        queued_paths.append(qp_rel)
        if body.get("role") == "rfc":
            queued_by_role.setdefault("rfc", qp_rel)

    journal_section = render_journal(facts, next_hyps, rfcs, contrarian, queued_paths, retired_fams, pass_no)
    rfc_sections = [render_rfc_section(facts, r, queued_by_role.get("rfc") if i == 0 else None)
                    for i, r in enumerate(rfcs)]
    contrarian_section = render_contrarian_section(facts, contrarian)

    journal_path = C.safe_target(C.JOURNAL, facts["compact"])
    rfc_path = C.safe_target(C.RFCS, facts["compact"])
    contrarian_path = C.safe_target(C.CONTRARIAN, facts["compact"])

    if not args.dry_run:
        journal_path = append_section(C.JOURNAL, "# DREAM JOURNAL — Nightly Dreaming Synthesizer\n\n"
                                      "Append-only. One section per nightly dream pass. Zero-Grok local synthesis from research outputs.\n"
                                      "Scope: read-only derived files; no SQLite; evaluation slate dates capped at 2026-12-26.",
                                      journal_section, facts["compact"], force_new=args.force)
        rfc_path = append_section(C.RFCS, "# ARCHITECTURAL RFCS — Spawn-Style Dreaming Pass\n\n"
                                  "Append-only. Each pass produces 1-2 concrete Architectural Improvement RFCs with evidence, "
                                  "proposed clean architecture, expected impact, and an isolated benchmark test. "
                                  "No live production code is edited.",
                                  "\n---\n\n".join(rfc_sections), facts["compact"], force_new=args.force)
        contrarian_path = append_section(C.CONTRARIAN, "# CONTRARIAN BACKLOG — Permanent Invention Loop\n\n"
                                         "Append-only ranked backlog of non-consensus hypotheses from adjacent fields "
                                         "(finance/options math, survival/stochastic modeling, game theory/micro-incentives). "
                                         "Top ideas auto-queue for Devon (Builder) + Maya (Red-Team Auditor). "
                                         "Dead families are retired via research/dreamer/hypothesis_families.jsonl.",
                                         contrarian_section, facts["compact"], force_new=args.force)
        # machine-readable contrarian sidecar
        cj_path = C.safe_target(C.CONTRARIAN_JSONL, facts["compact"])
        existing_ids = set()
        if cj_path.exists():
            for line in cj_path.read_text(errors="replace").splitlines():
                try:
                    existing_ids.add((json.loads(line).get("invented_date_pt"), json.loads(line).get("id")))
                except Exception:
                    pass
        with open(cj_path, "a") as f:
            for c in contrarian:
                key = (c["invented_date_pt"], c["id"])
                if key in existing_ids:
                    continue
                f.write(json.dumps(c) + "\n")

        # state update
        recent_map = dict(state.get("contrarian_recent") or {})
        for c in contrarian:
            recent_map[c["id"]] = date_str
        state.update({
            "last_pass_pt": facts["stamp"],
            "last_pass_date_pt": date_str,
            "last_pass_no": pass_no,
            "rfcs_keys_done": sorted(set(state.get("rfcs_keys_done") or []) | {r["key"] for r in rfcs}),
            "rfcs_done": (state.get("rfcs_done") or []) + [r["rfc_id"] for r in rfcs],
            "contrarian_recent": recent_map,
            "queued_specs": (state.get("queued_specs") or []) + queued_paths,
            "retired_families": retired_fams,
        })
        save_state(state, facts["compact"], args.dry_run)

    summary = {
        "generated_pt": facts["stamp"],
        "as_of": facts["as_of"],
        "dry_run": bool(args.dry_run),
        "pass_no": pass_no,
        "journal": str(journal_path.relative_to(C.REPO)) if str(journal_path).startswith(str(C.REPO)) else str(journal_path),
        "rfcs": str(rfc_path.relative_to(C.REPO)) if str(rfc_path).startswith(str(C.REPO)) else str(rfc_path),
        "contrarian": str(contrarian_path.relative_to(C.REPO)) if str(contrarian_path).startswith(str(C.REPO)) else str(contrarian_path),
        "rfc_ids": [r["rfc_id"] for r in rfcs],
        "next_hypotheses": [h["title"] for h in next_hyps[: max(1, args.max_hypotheses)]],
        "contrarian_top": [f"{c['id']} {c['title']}" for c in contrarian],
        "queued_specs": queued_paths,
        "retired_families": retired_fams,
        "inputs": {
            "recent_files": len(facts["recent"]),
            "recent_72h_files": len(facts["short"]),
            "alpha_items": facts.get("alpha", {}).get("n_items", 0),
            "experiment_log_rows": facts.get("experiment_log", {}).get("rows", 0),
            "settled_tickets": facts.get("real_bets", {}).get("tickets", 0),
            "failure_tags": dict(facts.get("tag_counts", {})),
        },
    }
    if not args.dry_run:
        lp = C.safe_target(C.LAST_RUN, facts["compact"])
        with open(lp, "w") as f:
            json.dump(summary, f, indent=2)
        summary["last_run_json"] = str(lp.relative_to(C.REPO))

    if args.json:
        print(json.dumps(summary, indent=2))
        return 0
    print(f"[dreamer] pass {facts['date_str']} PT (run {pass_no}) {'DRY-RUN' if args.dry_run else 'written'}")
    print(f"  inputs: files={summary['inputs']['recent_files']} (72h={summary['inputs']['recent_72h_files']}), "
          f"alpha_items={summary['inputs']['alpha_items']}, exp_rows={summary['inputs']['experiment_log_rows']}, "
          f"settled_tickets={summary['inputs']['settled_tickets']}")
    top_tags = sorted(summary["inputs"]["failure_tags"].items(), key=lambda kv: -kv[1])[:5]
    print("  failure tags: " + ", ".join(f"{k}={v}" for k, v in top_tags))
    print("  RFCs: " + "; ".join(f"{r['rfc_id']} {r['title'][:70]}" for r in rfcs))
    print("  contrarian: " + " | ".join(f"{c['rank']}. [{c['id']}] {c['title']}" for c in contrarian))
    print("  queued: " + (", ".join(queued_paths) if queued_paths else "none"))
    if args.dry_run:
        print(f"  dry-run outputs would be: {summary['journal']}, {summary['rfcs']}, {summary['contrarian']}")
    else:
        print(f"  wrote: {summary['journal']}, {summary['rfcs']}, {summary['contrarian']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
