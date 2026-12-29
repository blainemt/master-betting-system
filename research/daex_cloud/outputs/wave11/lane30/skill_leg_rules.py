#!/usr/bin/env python3
"""Lane 30 — NFL skill-usage leg-selection, veto, exposure-cap & independence rules engine.

Standalone Python 3 standard library implementation of CLA-318, CLA-319 and CLA-320
for synthetic / research use only (no network, no database, no secrets).

Modules
-------
- CLA-318: First-read target share (WR/TE alpha role floor, target-volume stability,
  small-sample Bayesian shrinkage trap, decoy / route-only veto, Kalshi ladder
  tiering vs Dabble anchor eligibility).
- CLA-319: Red-zone snap share (RB/WR/TE TD & alt-scoring eligibility, goal-line
  package split / vulturing veto, quarterback rush-TD cannibalization discount,
  opponent red-zone defense adjustment).
- CLA-320: 8+ defender box rate (RB rushing-yard / explosive-run veto vs play-action
  WR/TE boost, game-script sensitivity, pregame OL/QB availability gate).

Platform rules
--------------
- Kalshi protected combos on the 100x / 250x / 500x / 1000x ladders: Protected Picks
  enabled, ``*PROT`` mandatory on YES player props, USD dollar-only stakes, and
  player substitution on exposure-cap breaches at the SAME ladder rung (never moved
  to a tighter rung; if no same-rung substitute exists the leg is vetoed).
- Dabble 16-leg slips: ALWAYS exactly 16 legs, max-per-game, same-team and
  QB/WR/RB/TE correlated-stack limits, USD dollar-only stakes.

Research only. Never place bets.
"""

from __future__ import annotations

import copy
import json
import math
import statistics
from collections import Counter
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

# ---------------------------------------------------------------------------
# Version / scope constants
# ---------------------------------------------------------------------------
RULESET_VERSION = "lane30-nfl-skill-usage-v1"
SHADOW_SCHEMA_VERSION = "lane30.shadow.v1"
WORKED_EXAMPLES_VERSION = "lane30.worked_examples.v1"

CORE_6_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
EXAMPLE_DATE = "2026-12-20"

DECISION_ACCEPT = "ACCEPT"
DECISION_VETO = "VETO"
DECISION_SUBSTITUTE = "SUBSTITUTE"

# ---------------------------------------------------------------------------
# Reason codes
# ---------------------------------------------------------------------------
VETO_NON_CORE_SPORT = "VETO_NON_CORE_SPORT"
VETO_NOT_NFL = "VETO_NOT_NFL"
VETO_INVALID_DATE = "VETO_INVALID_DATE"
VETO_HOLDOUT_WINDOW = "VETO_HOLDOUT_WINDOW"
VETO_AFTER_HOLDOUT = "VETO_AFTER_HOLDOUT"
VETO_INVALID_PLATFORM = "VETO_INVALID_PLATFORM"
VETO_NOT_DOLLAR_STAKE = "VETO_NOT_DOLLAR_STAKE"
VETO_INVALID_STAKE_AMOUNT = "VETO_INVALID_STAKE_AMOUNT"
VETO_INVALID_LADDER_TIER = "VETO_INVALID_LADDER_TIER"
VETO_PROTECTED_PICKS_DISABLED = "VETO_PROTECTED_PICKS_DISABLED"
VETO_MISSING_PROT_SUFFIX = "VETO_MISSING_PROT_SUFFIX"
VETO_INVALID_SIDE = "VETO_INVALID_SIDE"
VETO_SIDE_NOT_SUPPORTED = "VETO_SIDE_NOT_SUPPORTED"
VETO_MISSING_FIELD = "VETO_MISSING_FIELD"
VETO_UNSUPPORTED_POSITION = "VETO_UNSUPPORTED_POSITION"
VETO_UNSUPPORTED_MARKET = "VETO_UNSUPPORTED_MARKET"
VETO_INVALID_MODEL_PROB = "VETO_INVALID_MODEL_PROB"
VETO_INVALID_USAGE_DATA = "VETO_INVALID_USAGE_DATA"

VETO_DECOY_ROUTE_ONLY = "VETO_DECOY_ROUTE_ONLY"
VETO_INSUFFICIENT_SAMPLE = "VETO_INSUFFICIENT_SAMPLE"
VETO_SHRINKAGE_TRAP = "VETO_SHRINKAGE_TRAP"
VETO_BELOW_TARGET_SHARE_FLOOR = "VETO_BELOW_TARGET_SHARE_FLOOR"
VETO_BELOW_FIRST_READ_FLOOR = "VETO_BELOW_FIRST_READ_FLOOR"
VETO_TARGET_VOLATILITY = "VETO_TARGET_VOLATILITY"

VETO_BELOW_RZ_SNAP_FLOOR = "VETO_BELOW_RZ_SNAP_FLOOR"
VETO_GOAL_LINE_VULTURE = "VETO_GOAL_LINE_VULTURE"
VETO_GOAL_LINE_SPLIT = "VETO_GOAL_LINE_SPLIT"

VETO_STACKED_BOX_RB = "VETO_STACKED_BOX_RB"
VETO_NEGATIVE_GAME_SCRIPT_RB = "VETO_NEGATIVE_GAME_SCRIPT_RB"
VETO_OL_OUT = "VETO_OL_OUT"
VETO_OL_LIMITED = "VETO_OL_LIMITED"
VETO_QB_NOT_STARTER = "VETO_QB_NOT_STARTER"
VETO_BELOW_PROB_FLOOR = "VETO_BELOW_PROB_FLOOR"

EXPOSURE_CAP_SUBSTITUTION = "EXPOSURE_CAP_SUBSTITUTION"
VETO_EXPOSURE_CAP_NO_SUBSTITUTE = "VETO_EXPOSURE_CAP_NO_SUBSTITUTE"

VETO_KALSHI_SAME_GAME_CORRELATION = "VETO_KALSHI_SAME_GAME_CORRELATION"
VETO_DUPLICATE_PLAYER = "VETO_DUPLICATE_PLAYER"
VETO_CORRELATION_GUARD = "VETO_CORRELATION_GUARD"
VETO_DABBLE_NOT_16 = "VETO_DABBLE_NOT_16"
VETO_DABBLE_MAX_PER_GAME = "VETO_DABBLE_MAX_PER_GAME"
VETO_DABBLE_TEAM_STACK = "VETO_DABBLE_TEAM_STACK"
VETO_DABBLE_QB_STACK = "VETO_DABBLE_QB_STACK"
VETO_DABBLE_DUPLICATE_PLAYER = "VETO_DABBLE_DUPLICATE_PLAYER"
VETO_WRONG_PLATFORM = "VETO_WRONG_PLATFORM"
VETO_INELIGIBLE_LEG = "VETO_INELIGIBLE_LEG"

# ---------------------------------------------------------------------------
# Supported markets / routing
# ---------------------------------------------------------------------------
TD_MARKETS = ("anytime_td", "alt_anytime_td", "first_td", "2plus_td")
RECEIVING_MARKETS = (
    "receiving_yards",
    "alt_receiving_yards",
    "receptions",
    "alt_receptions",
)
RB_RUSH_MARKETS = (
    "rushing_yards",
    "alt_rushing_yards",
    "explosive_runs",
    "20plus_rush",
    "longest_rush",
)
QB_PASSTHROUGH_MARKETS = (
    "passing_yards",
    "alt_passing_yards",
    "passing_tds",
    "alt_passing_tds",
)

# ---------------------------------------------------------------------------
# Kalshi ladder configuration
# ---------------------------------------------------------------------------
TIER_ORDER = {"100x": 1, "250x": 2, "500x": 3, "1000x": 4}
KALSHI_TIERS: dict[str, dict[str, float]] = {
    # Higher multiplier = tighter rung: higher calibrated probability floor,
    # higher usage-share floor bump, lower tolerated target-volume volatility.
    "100x": {"min_prob": 0.45, "share_bump": 0.00, "max_target_cv": 0.45},
    "250x": {"min_prob": 0.50, "share_bump": 0.01, "max_target_cv": 0.42},
    "500x": {"min_prob": 0.56, "share_bump": 0.02, "max_target_cv": 0.38},
    "1000x": {"min_prob": 0.62, "share_bump": 0.03, "max_target_cv": 0.35},
}
KALSHI_MAX_LEGS_PER_GAME = 1
KALSHI_MAX_PAIR_RHO = 0.10
EXPOSURE_CAP_USD_PER_PLAYER = 100.0

# ---------------------------------------------------------------------------
# Dabble configuration
# ---------------------------------------------------------------------------
DABBLE_EXACT_LEGS = 16
DABBLE_MAX_PER_GAME = 3
DABBLE_MAX_PER_TEAM = 2
DABBLE_MAX_QB_PER_TEAM = 1
DABBLE_MAX_QB_STACKS = 2
DABBLE_MAX_PAIR_RHO = 0.35
DABBLE_MIN_PROB = 0.40
DABBLE_ANCHOR_MIN_PROB = 0.55
DABBLE_ANCHOR_SHARE_BUMP = 0.02
DABBLE_ANCHOR_FIRST_READ_BUMP = 0.01
DABBLE_ANCHOR_MAX_CV = 0.35
CLA318_DABBLE_MAX_CV = 0.40

# ---------------------------------------------------------------------------
# CLA-318 thresholds (first-read target share, WR/TE)
# ---------------------------------------------------------------------------
TARGET_SHARE_PRIOR = {"WR": 0.16, "TE": 0.11}
FIRST_READ_PRIOR = {"WR": 0.09, "TE": 0.07}
TARGET_SHARE_PRIOR_STRENGTH = 25.0
FIRST_READ_PRIOR_STRENGTH = 25.0
ALPHA_TARGET_SHARE_FLOOR = {"WR": 0.22, "TE": 0.18}
ALPHA_FIRST_READ_FLOOR = {"WR": 0.12, "TE": 0.10}
CLA318_MIN_GAMES = 4
CLA318_MIN_TEAM_DROPBACKS = 30
CLA318_MIN_TARGETS = 10
CLA318_SMALL_SAMPLE_DROPBACKS = 80
CLA318_DECOY_MIN_ROUTES = 20
CLA318_DECOY_MAX_TARGETS = 2

# ---------------------------------------------------------------------------
# CLA-319 thresholds (red-zone snap share, TD / alt-scoring)
# ---------------------------------------------------------------------------
RZ_PRIOR_MEAN = {"RB": 0.45, "WR": 0.20, "TE": 0.28}
RZ_PRIOR_STRENGTH = 12.0
RZ_SHARE_FLOOR = {"RB": 0.50, "WR": 0.45, "TE": 0.50}
RB_GOAL_LINE_MIN_SHARE = 0.45
RB_GOAL_LINE_VULTURE_PLAYER_SHARE = 0.40
RB_GOAL_LINE_VULTURE_TEAMMATE_SHARE = 0.50
QB_CANNIBAL_THRESHOLD = 0.20
QB_CANNIBAL_SLOPE = 1.25
QB_CANNIBAL_MAX_DISCOUNT = 0.40
LEAGUE_AVG_OPP_RZ_TD_RATE = 0.55
OPP_RZ_ADJ_SLOPE = 0.80
OPP_RZ_ADJ_MIN = 0.80
OPP_RZ_ADJ_MAX = 1.20

# ---------------------------------------------------------------------------
# CLA-320 thresholds (8+ defender box rate, RB rush / WR-TE receiving)
# ---------------------------------------------------------------------------
STACKED_BOX_THRESHOLD = 0.35
PLAY_ACTION_RATE_THRESHOLD = 0.25
PLAY_ACTION_BOX_BOOST = 1.05
GAME_SCRIPT_UNDERDOG = 7.0
GAME_SCRIPT_BIG_UNDERDOG = 10.0
GAME_SCRIPT_FAVORITE = -7.0
RB_UNDERDOG_BOX_FACTOR = 1.10
RB_FAVORITE_BOX_FACTOR = 0.90
RB_UNDERDOG_MULT = 0.90
RB_FAVORITE_MULT = 1.03
REC_UNDERDOG_MULT = 1.04
REC_BIG_UNDERDOG_MULT = 1.06
REC_FAVORITE_MULT = 0.97
OL_LIMITED_RECEIVING_MULT = 0.97

# ---------------------------------------------------------------------------
# Correlation assumptions (synthetic structural estimates, not fitted)
# ---------------------------------------------------------------------------
TEAM_PAIR_CORRELATION = {
    ("QB", "WR"): 0.35,
    ("QB", "TE"): 0.30,
    ("QB", "RB"): 0.15,
    ("WR", "TE"): 0.20,
    ("WR", "WR"): 0.15,
    ("TE", "TE"): 0.05,
    ("WR", "RB"): 0.10,
    ("TE", "RB"): 0.10,
    ("RB", "RB"): -0.10,
}
OPPOSING_SAME_GAME_CORRELATION = -0.05


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
_EPS = 1e-12


class _UsageError(ValueError):
    """Raised when a usage/context payload is incomplete or internally inconsistent."""


def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _below(value: float, floor: float) -> bool:
    return value < floor - _EPS


def _at_least(value: float, threshold: float) -> bool:
    return value >= threshold - _EPS


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _req_int(usage: Mapping[str, Any], key: str) -> int:
    value = usage.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _UsageError(key)
    return value


def _req_float(
    usage: Mapping[str, Any],
    key: str,
    *,
    lo: float | None = None,
    hi: float | None = None,
    default: float | None = None,
) -> float:
    value = usage.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _UsageError(key)
    result = float(value)
    if not math.isfinite(result):
        raise _UsageError(key)
    if lo is not None and result < lo:
        raise _UsageError(key)
    if hi is not None and result > hi:
        raise _UsageError(key)
    return result


def parse_game_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Shrinkage & calibration helpers
# ---------------------------------------------------------------------------
def shrink_rate(
    successes: float,
    trials: float,
    prior_mean: float,
    prior_strength: float,
) -> float:
    """Beta-Binomial posterior mean.

    ``(successes + prior_strength * prior_mean) / (trials + prior_strength)``

    Parameters
    ----------
    successes : observed event count (e.g. targets).
    trials : observed opportunity count (e.g. team dropbacks).
    prior_mean : prior rate for the position/role (0..1).
    prior_strength : prior sample size in trials (must be > 0).
    """
    if trials < 0 or successes < 0 or successes > trials:
        raise ValueError("require 0 <= successes <= trials")
    if prior_strength <= 0:
        raise ValueError("prior_strength must be > 0")
    if not (0.0 <= prior_mean <= 1.0):
        raise ValueError("prior_mean must be in [0, 1]")
    return (successes + prior_strength * prior_mean) / (trials + prior_strength)


def brier_score(probabilities: Sequence[float], outcomes: Sequence[int]) -> float:
    """Mean squared error of probabilistic forecasts (lower is better)."""
    if len(probabilities) != len(outcomes) or not probabilities:
        raise ValueError("probabilities and outcomes must be non-empty and equal length")
    total = 0.0
    for prob, outcome in zip(probabilities, outcomes):
        if isinstance(prob, bool) or not isinstance(prob, (int, float)):
            raise ValueError("probabilities must be numeric")
        p = float(prob)
        if not math.isfinite(p) or p < 0.0 or p > 1.0:
            raise ValueError("probabilities must be in [0, 1]")
        if outcome not in (0, 1, True, False):
            raise ValueError("outcomes must be 0/1")
        total += (p - float(outcome)) ** 2
    return total / len(probabilities)


def expected_calibration_error(
    probabilities: Sequence[float],
    outcomes: Sequence[int],
    n_bins: int = 10,
) -> float:
    """Equal-width Expected Calibration Error (ECE)."""
    if len(probabilities) != len(outcomes) or not probabilities:
        raise ValueError("probabilities and outcomes must be non-empty and equal length")
    if not isinstance(n_bins, int) or n_bins < 1:
        raise ValueError("n_bins must be a positive integer")
    bins: list[list[tuple[float, float]]] = [[] for _ in range(n_bins)]
    for prob, outcome in zip(probabilities, outcomes):
        if isinstance(prob, bool) or not isinstance(prob, (int, float)):
            raise ValueError("probabilities must be numeric")
        p = float(prob)
        if not math.isfinite(p) or p < 0.0 or p > 1.0:
            raise ValueError("probabilities must be in [0, 1]")
        if outcome not in (0, 1, True, False):
            raise ValueError("outcomes must be 0/1")
        idx = min(n_bins - 1, int(p * n_bins))
        bins[idx].append((p, float(outcome)))
    n = len(probabilities)
    ece = 0.0
    for group in bins:
        if not group:
            continue
        avg_p = sum(p for p, _ in group) / len(group)
        avg_y = sum(y for _, y in group) / len(group)
        ece += (len(group) / n) * abs(avg_p - avg_y)
    return ece


# ---------------------------------------------------------------------------
# Global / platform gate validation
# ---------------------------------------------------------------------------
def validate_scope(leg: Mapping[str, Any]) -> list[str]:
    reasons: list[str] = []
    sport = leg.get("sport")
    if sport not in CORE_6_SPORTS:
        reasons.append(VETO_NON_CORE_SPORT)
    elif sport != "NFL":
        reasons.append(VETO_NOT_NFL)

    parsed_date = parse_game_date(leg.get("game_date"))
    if parsed_date is None:
        reasons.append(VETO_INVALID_DATE)
    elif parsed_date >= HOLDOUT_START:
        if parsed_date <= HOLDOUT_END:
            reasons.append(VETO_HOLDOUT_WINDOW)
        else:
            reasons.append(VETO_AFTER_HOLDOUT)
    return reasons


def validate_stake(stake: Any) -> list[str]:
    """USD dollar-only stake gate. Rejects units / shares / contracts / non-positive."""
    if not isinstance(stake, Mapping):
        return [VETO_NOT_DOLLAR_STAKE, VETO_INVALID_STAKE_AMOUNT]
    reasons: list[str] = []
    if stake.get("currency") != "USD":
        reasons.append(VETO_NOT_DOLLAR_STAKE)
    amount = stake.get("amount")
    if (
        isinstance(amount, bool)
        or not isinstance(amount, (int, float))
        or not math.isfinite(amount)
        or amount <= 0
    ):
        reasons.append(VETO_INVALID_STAKE_AMOUNT)
    return reasons


def validate_kalshi_product(leg: Mapping[str, Any]) -> list[str]:
    reasons: list[str] = []
    if leg.get("ladder_tier") not in KALSHI_TIERS:
        reasons.append(VETO_INVALID_LADDER_TIER)
    if leg.get("protected_picks_enabled") is not True:
        reasons.append(VETO_PROTECTED_PICKS_DISABLED)
    if leg.get("side") == "YES":
        code = leg.get("product_code")
        if not isinstance(code, str) or not code.endswith("*PROT"):
            reasons.append(VETO_MISSING_PROT_SUFFIX)
    return reasons


def _validate_identity(leg: Mapping[str, Any]) -> list[str]:
    reasons: list[str] = []
    for key in ("leg_id", "game_id", "player_id", "team", "opponent", "position", "market"):
        value = leg.get(key)
        if not isinstance(value, str) or not value.strip():
            reasons.append(VETO_MISSING_FIELD)
    return reasons


def route_module(position: Any, market: Any) -> tuple[str | None, list[str], str | None]:
    """Return (primary_module, modules_applied, route_error)."""
    if not isinstance(position, str) or not isinstance(market, str):
        return None, [], VETO_UNSUPPORTED_POSITION
    if position not in ("QB", "RB", "WR", "TE"):
        return None, [], VETO_UNSUPPORTED_POSITION
    if position == "QB":
        # Handled by the QB pass-through branch in evaluate_leg.
        return None, [], VETO_UNSUPPORTED_POSITION
    m = market.lower()
    if m in TD_MARKETS:
        return "CLA-319", ["CLA-319"], None
    if position in ("WR", "TE") and m in RECEIVING_MARKETS:
        return "CLA-318", ["CLA-318", "CLA-320"], None
    if position == "RB" and m in RB_RUSH_MARKETS:
        return "CLA-320", ["CLA-320"], None
    return None, [], VETO_UNSUPPORTED_MARKET


# ---------------------------------------------------------------------------
# Decision construction
# ---------------------------------------------------------------------------
def _new_decision(leg: Mapping[str, Any]) -> dict[str, Any]:
    stake = leg.get("stake")
    stake_usd: float | None = None
    if isinstance(stake, Mapping):
        amount = stake.get("amount")
        if (
            isinstance(amount, (int, float))
            and not isinstance(amount, bool)
            and math.isfinite(amount)
        ):
            stake_usd = float(amount)
    return {
        "leg_id": leg.get("leg_id"),
        "player_id": leg.get("player_id"),
        "game_id": leg.get("game_id"),
        "game_date": leg.get("game_date"),
        "platform": leg.get("platform"),
        "ladder_tier": leg.get("ladder_tier"),
        "position": leg.get("position"),
        "market": leg.get("market"),
        "side": leg.get("side"),
        "stake_usd": stake_usd,
        "primary_module": None,
        "modules_applied": [],
        "decision": DECISION_VETO,
        "reason_codes": [],
        "selected_leg_id": None,
        "selected_player_id": None,
        "rung_changed": False,
        "substitute_for": None,
        "replacement": None,
        "model_prob": leg.get("model_prob"),
        "adjusted_prob": None,
        "min_prob_floor": None,
        "raw_features": {},
        "adjustments": {},
        "dabble_anchor_eligible": False,
    }


# ---------------------------------------------------------------------------
# CLA-320 receiving context (used inside CLA-318 for WR/TE receiving legs)
# ---------------------------------------------------------------------------
def _receiving_context_adjustments(
    usage: Mapping[str, Any], model_prob: float
) -> tuple[list[str], float, dict[str, Any]]:
    ol_status = usage.get("ol_status")
    qb_status = usage.get("qb_status")
    if ol_status not in ("full", "limited", "out"):
        raise _UsageError("ol_status")
    if qb_status not in ("starter", "backup", "out"):
        raise _UsageError("qb_status")
    box_rate = _req_float(usage, "opp_8plus_box_rate", lo=0.0, hi=1.0)
    pa_rate = _req_float(usage, "team_play_action_rate", lo=0.0, hi=1.0)
    spread = _req_float(usage, "team_spread")

    reasons: list[str] = []
    if qb_status != "starter":
        reasons.append(VETO_QB_NOT_STARTER)
    if ol_status == "out":
        reasons.append(VETO_OL_OUT)

    if spread >= GAME_SCRIPT_BIG_UNDERDOG - _EPS:
        script_mult = REC_BIG_UNDERDOG_MULT
    elif spread >= GAME_SCRIPT_UNDERDOG - _EPS:
        script_mult = REC_UNDERDOG_MULT
    elif spread <= GAME_SCRIPT_FAVORITE + _EPS:
        script_mult = REC_FAVORITE_MULT
    else:
        script_mult = 1.0

    pa_active = (
        box_rate >= STACKED_BOX_THRESHOLD - _EPS
        and pa_rate >= PLAY_ACTION_RATE_THRESHOLD - _EPS
    )
    pa_mult = PLAY_ACTION_BOX_BOOST if pa_active else 1.0
    ol_mult = OL_LIMITED_RECEIVING_MULT if ol_status == "limited" else 1.0

    adjusted = _clamp(model_prob * script_mult * pa_mult * ol_mult, 0.0, 1.0)
    mods = {
        "qb_status": qb_status,
        "ol_status": ol_status,
        "opp_8plus_box_rate": round(box_rate, 6),
        "team_play_action_rate": round(pa_rate, 6),
        "team_spread": round(spread, 6),
        "game_script_mult": round(script_mult, 6),
        "play_action_box_active": pa_active,
        "play_action_mult": round(pa_mult, 6),
        "ol_limited_mult": round(ol_mult, 6),
    }
    return reasons, adjusted, mods


# ---------------------------------------------------------------------------
# CLA-318 evaluator
# ---------------------------------------------------------------------------
def _eval_cla318_into(
    leg: Mapping[str, Any],
    decision: dict[str, Any],
    min_prob_floor: float,
    share_bump: float,
    tier_cfg: Mapping[str, float] | None,
) -> None:
    usage = leg["usage"]
    pos = leg["position"]
    model_prob = float(leg["model_prob"])

    targets = _req_int(usage, "targets")
    team_dropbacks = _req_int(usage, "team_dropbacks")
    first_read = _req_int(usage, "first_read_targets")
    routes_run = _req_int(usage, "routes_run")
    decoy_flag = usage.get("decoy_flag", False)
    if not isinstance(decoy_flag, bool):
        raise _UsageError("decoy_flag")

    raw_targets_by_game = usage.get("targets_by_game")
    if not isinstance(raw_targets_by_game, list) or not raw_targets_by_game:
        raise _UsageError("targets_by_game")
    targets_by_game: list[int] = []
    for value in raw_targets_by_game:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise _UsageError("targets_by_game")
        targets_by_game.append(value)
    if team_dropbacks <= 0 or first_read > targets or targets > team_dropbacks:
        raise _UsageError("share_bounds")
    if sum(targets_by_game) != targets:
        raise _UsageError("targets_by_game_sum")

    raw_ts = targets / team_dropbacks
    shrunk_ts = shrink_rate(
        targets, team_dropbacks, TARGET_SHARE_PRIOR[pos], TARGET_SHARE_PRIOR_STRENGTH
    )
    raw_fr = first_read / team_dropbacks
    shrunk_fr = shrink_rate(
        first_read, team_dropbacks, FIRST_READ_PRIOR[pos], FIRST_READ_PRIOR_STRENGTH
    )

    games = len(targets_by_game)
    mean_targets = statistics.fmean(targets_by_game)
    if mean_targets > 0:
        cv_value = statistics.pstdev(targets_by_game) / mean_targets
    else:
        cv_value = math.inf

    target_floor = round(ALPHA_TARGET_SHARE_FLOOR[pos] + share_bump, 6)
    first_floor = round(ALPHA_FIRST_READ_FLOOR[pos] + share_bump, 6)
    max_cv = (
        float(tier_cfg["max_target_cv"]) if tier_cfg is not None else CLA318_DABBLE_MAX_CV
    )

    reasons: list[str] = []
    if (
        games < CLA318_MIN_GAMES
        or team_dropbacks < CLA318_MIN_TEAM_DROPBACKS
        or targets < CLA318_MIN_TARGETS
    ):
        reasons.append(VETO_INSUFFICIENT_SAMPLE)

    route_only = (
        routes_run >= CLA318_DECOY_MIN_ROUTES
        and targets <= CLA318_DECOY_MAX_TARGETS
    )
    if decoy_flag or route_only:
        reasons.append(VETO_DECOY_ROUTE_ONLY)

    small_sample = team_dropbacks < CLA318_SMALL_SAMPLE_DROPBACKS
    if _below(shrunk_ts, target_floor):
        if _at_least(raw_ts, target_floor) and small_sample:
            reasons.append(VETO_SHRINKAGE_TRAP)
        else:
            reasons.append(VETO_BELOW_TARGET_SHARE_FLOOR)
    if _below(shrunk_fr, first_floor):
        if _at_least(raw_fr, first_floor) and small_sample:
            reasons.append(VETO_SHRINKAGE_TRAP)
        else:
            reasons.append(VETO_BELOW_FIRST_READ_FLOOR)

    if cv_value > max_cv + _EPS:
        reasons.append(VETO_TARGET_VOLATILITY)

    rec_reasons, adjusted_prob, mods = _receiving_context_adjustments(usage, model_prob)
    reasons.extend(rec_reasons)
    if _below(adjusted_prob, min_prob_floor):
        reasons.append(VETO_BELOW_PROB_FLOOR)

    decision["raw_features"] = {
        "position": pos,
        "targets": targets,
        "team_dropbacks": team_dropbacks,
        "routes_run": routes_run,
        "first_read_targets": first_read,
        "games": games,
        "raw_target_share": round(raw_ts, 6),
        "shrunk_target_share": round(shrunk_ts, 6),
        "raw_first_read_share": round(raw_fr, 6),
        "shrunk_first_read_share": round(shrunk_fr, 6),
        "target_cv": round(cv_value, 6) if math.isfinite(cv_value) else None,
        "target_share_floor": target_floor,
        "first_read_floor": first_floor,
        "max_target_cv": max_cv,
        "small_sample_dropbacks_threshold": CLA318_SMALL_SAMPLE_DROPBACKS,
    }
    adjustments = dict(mods)
    adjustments["min_prob_floor"] = min_prob_floor
    adjustments["adjusted_prob"] = round(adjusted_prob, 6)
    decision["adjustments"] = adjustments
    decision["adjusted_prob"] = round(adjusted_prob, 6)

    anchor_eligible = False
    if leg.get("platform") == "dabble" and not reasons:
        anchor_target_floor = round(
            ALPHA_TARGET_SHARE_FLOOR[pos] + DABBLE_ANCHOR_SHARE_BUMP, 6
        )
        anchor_first_floor = round(
            ALPHA_FIRST_READ_FLOOR[pos] + DABBLE_ANCHOR_FIRST_READ_BUMP, 6
        )
        anchor_eligible = (
            not _below(shrunk_ts, anchor_target_floor)
            and not _below(shrunk_fr, anchor_first_floor)
            and cv_value <= DABBLE_ANCHOR_MAX_CV + _EPS
            and not _below(adjusted_prob, DABBLE_ANCHOR_MIN_PROB)
        )
    decision["dabble_anchor_eligible"] = anchor_eligible
    decision["decision"] = DECISION_ACCEPT if not reasons else DECISION_VETO
    decision["reason_codes"] = _dedupe(reasons)


# ---------------------------------------------------------------------------
# CLA-319 evaluator
# ---------------------------------------------------------------------------
def _eval_cla319_into(
    leg: Mapping[str, Any],
    decision: dict[str, Any],
    min_prob_floor: float,
    share_bump: float,
) -> None:
    usage = leg["usage"]
    pos = leg["position"]
    model_prob = float(leg["model_prob"])

    rz_snaps = _req_int(usage, "red_zone_snaps")
    team_rz = _req_int(usage, "team_red_zone_snaps")
    if team_rz <= 0 or rz_snaps > team_rz:
        raise _UsageError("red_zone")
    opp_rate = _req_float(
        usage,
        "opp_red_zone_td_rate",
        lo=0.0,
        hi=1.0,
        default=LEAGUE_AVG_OPP_RZ_TD_RATE,
    )

    reasons: list[str] = []
    rz_raw = rz_snaps / team_rz
    rz_shrunk = shrink_rate(
        rz_snaps, team_rz, RZ_PRIOR_MEAN[pos], RZ_PRIOR_STRENGTH
    )
    rz_floor = round(RZ_SHARE_FLOOR[pos] + share_bump, 6)
    if _below(rz_shrunk, rz_floor):
        reasons.append(VETO_BELOW_RZ_SNAP_FLOOR)

    gl_share: float | None = None
    teammate_share: float | None = None
    qb_share: float | None = None
    qb_cannibal_discount = 0.0
    if pos == "RB":
        gl_carries = _req_int(usage, "goal_line_carries")
        team_gl = _req_int(usage, "team_goal_line_carries")
        teammate_gl = _req_int(usage, "teammate_max_goal_line_carries")
        qb_gl = _req_int(usage, "qb_goal_line_carries")
        if (
            team_gl <= 0
            or gl_carries > team_gl
            or teammate_gl > team_gl
            or qb_gl > team_gl
        ):
            raise _UsageError("goal_line")
        gl_share = gl_carries / team_gl
        teammate_share = teammate_gl / team_gl
        qb_share = qb_gl / team_gl
        if (
            _at_least(teammate_share, RB_GOAL_LINE_VULTURE_TEAMMATE_SHARE)
            and gl_share < RB_GOAL_LINE_VULTURE_PLAYER_SHARE - _EPS
        ):
            reasons.append(VETO_GOAL_LINE_VULTURE)
        elif gl_share < RB_GOAL_LINE_MIN_SHARE - _EPS:
            reasons.append(VETO_GOAL_LINE_SPLIT)
        if _at_least(qb_share, QB_CANNIBAL_THRESHOLD):
            qb_cannibal_discount = min(
                QB_CANNIBAL_MAX_DISCOUNT, QB_CANNIBAL_SLOPE * qb_share
            )

    rz_mult = _clamp(
        1.0 + OPP_RZ_ADJ_SLOPE * (opp_rate - LEAGUE_AVG_OPP_RZ_TD_RATE),
        OPP_RZ_ADJ_MIN,
        OPP_RZ_ADJ_MAX,
    )
    adjusted_prob = _clamp(
        model_prob * rz_mult * (1.0 - qb_cannibal_discount), 0.0, 1.0
    )
    if _below(adjusted_prob, min_prob_floor):
        reasons.append(VETO_BELOW_PROB_FLOOR)

    features: dict[str, Any] = {
        "position": pos,
        "red_zone_snaps": rz_snaps,
        "team_red_zone_snaps": team_rz,
        "raw_rz_snap_share": round(rz_raw, 6),
        "shrunk_rz_snap_share": round(rz_shrunk, 6),
        "rz_snap_share_floor": rz_floor,
        "opp_red_zone_td_rate": round(opp_rate, 6),
    }
    if pos == "RB":
        features.update(
            {
                "goal_line_carries": _req_int(usage, "goal_line_carries"),
                "team_goal_line_carries": _req_int(usage, "team_goal_line_carries"),
                "goal_line_share": round(gl_share or 0.0, 6),
                "teammate_max_goal_line_share": round(teammate_share or 0.0, 6),
                "qb_goal_line_share": round(qb_share or 0.0, 6),
            }
        )
    adjustments = {
        "opp_rz_td_multiplier": round(rz_mult, 6),
        "qb_goal_line_share": round(qb_share or 0.0, 6),
        "qb_cannibal_discount": round(qb_cannibal_discount, 6),
        "min_prob_floor": min_prob_floor,
        "adjusted_prob": round(adjusted_prob, 6),
    }
    decision["raw_features"] = features
    decision["adjustments"] = adjustments
    decision["adjusted_prob"] = round(adjusted_prob, 6)
    decision["decision"] = DECISION_ACCEPT if not reasons else DECISION_VETO
    decision["reason_codes"] = _dedupe(reasons)


# ---------------------------------------------------------------------------
# CLA-320 evaluator (RB rushing / explosive-run markets)
# ---------------------------------------------------------------------------
def _eval_cla320_rb_into(
    leg: Mapping[str, Any],
    decision: dict[str, Any],
    min_prob_floor: float,
) -> None:
    usage = leg["usage"]
    model_prob = float(leg["model_prob"])

    ol_status = usage.get("ol_status")
    qb_status = usage.get("qb_status")
    if ol_status not in ("full", "limited", "out"):
        raise _UsageError("ol_status")
    if qb_status not in ("starter", "backup", "out"):
        raise _UsageError("qb_status")
    box_rate = _req_float(usage, "opp_8plus_box_rate", lo=0.0, hi=1.0)
    spread = _req_float(usage, "team_spread")

    reasons: list[str] = []
    if qb_status != "starter":
        reasons.append(VETO_QB_NOT_STARTER)
    if ol_status == "out":
        reasons.append(VETO_OL_OUT)
    elif ol_status == "limited":
        reasons.append(VETO_OL_LIMITED)

    if spread >= GAME_SCRIPT_UNDERDOG - _EPS:
        script_box_factor = RB_UNDERDOG_BOX_FACTOR
        script_mult = RB_UNDERDOG_MULT
    elif spread <= GAME_SCRIPT_FAVORITE + _EPS:
        script_box_factor = RB_FAVORITE_BOX_FACTOR
        script_mult = RB_FAVORITE_MULT
    else:
        script_box_factor = 1.0
        script_mult = 1.0

    effective_box_rate = min(1.0, box_rate * script_box_factor)
    if _at_least(effective_box_rate, STACKED_BOX_THRESHOLD):
        reasons.append(VETO_STACKED_BOX_RB)
    if spread >= GAME_SCRIPT_BIG_UNDERDOG - _EPS:
        reasons.append(VETO_NEGATIVE_GAME_SCRIPT_RB)

    adjusted_prob = _clamp(model_prob * script_mult, 0.0, 1.0)
    if _below(adjusted_prob, min_prob_floor):
        reasons.append(VETO_BELOW_PROB_FLOOR)

    decision["raw_features"] = {
        "position": "RB",
        "opp_8plus_box_rate": round(box_rate, 6),
        "team_spread": round(spread, 6),
        "effective_box_rate": round(effective_box_rate, 6),
        "stacked_box_threshold": STACKED_BOX_THRESHOLD,
        "qb_status": qb_status,
        "ol_status": ol_status,
    }
    adjustments = {
        "game_script_box_factor": round(script_box_factor, 6),
        "game_script_prob_multiplier": round(script_mult, 6),
        "min_prob_floor": min_prob_floor,
        "adjusted_prob": round(adjusted_prob, 6),
    }
    decision["adjustments"] = adjustments
    decision["adjusted_prob"] = round(adjusted_prob, 6)
    decision["decision"] = DECISION_ACCEPT if not reasons else DECISION_VETO
    decision["reason_codes"] = _dedupe(reasons)


# ---------------------------------------------------------------------------
# Main leg evaluator
# ---------------------------------------------------------------------------
def evaluate_leg(leg: Mapping[str, Any]) -> dict[str, Any]:
    """Evaluate one synthetic NFL player-prop leg under the Lane 30 rules engine."""
    if not isinstance(leg, Mapping):
        raise TypeError("leg must be a mapping")
    decision = _new_decision(leg)

    reasons: list[str] = []
    reasons.extend(_validate_identity(leg))
    reasons.extend(validate_scope(leg))
    reasons.extend(validate_stake(leg.get("stake")))

    platform = leg.get("platform")
    if platform not in ("kalshi", "dabble"):
        reasons.append(VETO_INVALID_PLATFORM)

    side = leg.get("side")
    if side not in ("YES", "NO"):
        reasons.append(VETO_INVALID_SIDE)
    elif side != "YES":
        reasons.append(VETO_SIDE_NOT_SUPPORTED)

    if platform == "kalshi":
        reasons.extend(validate_kalshi_product(leg))

    model_prob = leg.get("model_prob")
    if (
        isinstance(model_prob, bool)
        or not isinstance(model_prob, (int, float))
        or not math.isfinite(model_prob)
        or not (0.0 <= float(model_prob) <= 1.0)
    ):
        reasons.append(VETO_INVALID_MODEL_PROB)

    if reasons:
        decision["reason_codes"] = _dedupe(reasons)
        return decision

    assert platform in ("kalshi", "dabble")
    p_model = float(model_prob)
    tier_cfg = KALSHI_TIERS[leg["ladder_tier"]] if platform == "kalshi" else None
    min_prob_floor = (
        float(tier_cfg["min_prob"]) if tier_cfg is not None else DABBLE_MIN_PROB
    )
    share_bump = float(tier_cfg["share_bump"]) if tier_cfg is not None else 0.0
    decision["min_prob_floor"] = min_prob_floor

    position = leg["position"]
    market = leg["market"].lower()

    # QB legs are not scored by CLA-318..320; accepted only as calibrated,
    # availability-checked pass-through legs for stack accounting.
    if position == "QB":
        if market not in QB_PASSTHROUGH_MARKETS:
            decision["reason_codes"] = [VETO_UNSUPPORTED_MARKET]
            return decision
        decision["primary_module"] = "QB-PASSTHROUGH"
        decision["modules_applied"] = []
        usage = leg.get("usage")
        if isinstance(usage, Mapping):
            qb_status = usage.get("qb_status", "starter")
            if qb_status != "starter":
                reasons.append(VETO_QB_NOT_STARTER)
        if _below(p_model, min_prob_floor):
            reasons.append(VETO_BELOW_PROB_FLOOR)
        decision["raw_features"] = {"qb_passthrough": True}
        decision["adjustments"] = {
            "min_prob_floor": min_prob_floor,
            "adjusted_prob": round(p_model, 6),
        }
        decision["adjusted_prob"] = round(p_model, 6)
        decision["decision"] = DECISION_ACCEPT if not reasons else DECISION_VETO
        decision["reason_codes"] = _dedupe(reasons)
        if decision["decision"] == DECISION_ACCEPT:
            decision["selected_leg_id"] = leg["leg_id"]
            decision["selected_player_id"] = leg["player_id"]
        return decision

    module, modules, route_error = route_module(position, market)
    if route_error is not None or module is None:
        decision["reason_codes"] = [route_error or VETO_UNSUPPORTED_MARKET]
        return decision

    usage = leg.get("usage")
    if not isinstance(usage, Mapping):
        decision["reason_codes"] = [VETO_INVALID_USAGE_DATA]
        return decision

    decision["primary_module"] = module
    decision["modules_applied"] = modules
    try:
        if module == "CLA-318":
            _eval_cla318_into(leg, decision, min_prob_floor, share_bump, tier_cfg)
        elif module == "CLA-319":
            _eval_cla319_into(leg, decision, min_prob_floor, share_bump)
        elif module == "CLA-320":
            _eval_cla320_rb_into(leg, decision, min_prob_floor)
    except _UsageError:
        decision["decision"] = DECISION_VETO
        decision["reason_codes"] = [VETO_INVALID_USAGE_DATA]
        decision["raw_features"] = {}
        decision["adjustments"] = {}
        decision["adjusted_prob"] = None
        decision["dabble_anchor_eligible"] = False
        return decision

    if decision["decision"] == DECISION_ACCEPT:
        decision["selected_leg_id"] = leg["leg_id"]
        decision["selected_player_id"] = leg["player_id"]
    return decision


# ---------------------------------------------------------------------------
# Correlation / independence guard
# ---------------------------------------------------------------------------
def estimate_pairwise_correlation(
    leg_a: Mapping[str, Any], leg_b: Mapping[str, Any]
) -> float:
    """Synthetic structural pairwise correlation estimate between two legs."""
    pid_a = leg_a.get("player_id")
    if pid_a is not None and pid_a == leg_b.get("player_id"):
        return 1.0
    if leg_a.get("game_id") is None or leg_a.get("game_id") != leg_b.get("game_id"):
        return 0.0
    if leg_a.get("team") == leg_b.get("team"):
        key = tuple(sorted((str(leg_a.get("position")), str(leg_b.get("position")))))
        return TEAM_PAIR_CORRELATION.get(key, 0.10)
    return OPPOSING_SAME_GAME_CORRELATION


def check_kalshi_independence(legs: Sequence[Mapping[str, Any]]) -> list[str]:
    reasons: list[str] = []
    player_counts = Counter(leg.get("player_id") for leg in legs)
    if any(count > 1 for pid, count in player_counts.items() if pid is not None):
        reasons.append(VETO_DUPLICATE_PLAYER)
    game_counts = Counter(leg.get("game_id") for leg in legs)
    if any(count > KALSHI_MAX_LEGS_PER_GAME for count in game_counts.values() if count):
        reasons.append(VETO_KALSHI_SAME_GAME_CORRELATION)
    for leg_a, leg_b in combinations(legs, 2):
        if abs(estimate_pairwise_correlation(leg_a, leg_b)) > KALSHI_MAX_PAIR_RHO + _EPS:
            reasons.append(VETO_CORRELATION_GUARD)
    return _dedupe(reasons)


def check_dabble_structure(legs: Sequence[Mapping[str, Any]]) -> list[str]:
    """Structural stack/duplicate/correlation checks for a Dabble slip."""
    reasons: list[str] = []
    player_counts = Counter(leg.get("player_id") for leg in legs)
    if any(count > 1 for pid, count in player_counts.items() if pid is not None):
        reasons.append(VETO_DABBLE_DUPLICATE_PLAYER)

    game_counts = Counter(leg.get("game_id") for leg in legs)
    if any(count > DABBLE_MAX_PER_GAME for count in game_counts.values()):
        reasons.append(VETO_DABBLE_MAX_PER_GAME)

    team_counts = Counter(leg.get("team") for leg in legs)
    if any(count > DABBLE_MAX_PER_TEAM for count in team_counts.values()):
        reasons.append(VETO_DABBLE_TEAM_STACK)

    qb_by_team = Counter(
        leg.get("team") for leg in legs if leg.get("position") == "QB"
    )
    if any(count > DABBLE_MAX_QB_PER_TEAM for count in qb_by_team.values()):
        reasons.append(VETO_DABBLE_QB_STACK)
    qb_stack_teams = sum(
        1
        for team, count in qb_by_team.items()
        if count >= 1 and team_counts.get(team, 0) >= 2
    )
    if qb_stack_teams > DABBLE_MAX_QB_STACKS:
        reasons.append(VETO_DABBLE_QB_STACK)

    for leg_a, leg_b in combinations(legs, 2):
        if estimate_pairwise_correlation(leg_a, leg_b) > DABBLE_MAX_PAIR_RHO + _EPS:
            reasons.append(VETO_CORRELATION_GUARD)
    return _dedupe(reasons)


def dabble_slip_counts(legs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    game_counts = Counter(leg.get("game_id") for leg in legs)
    team_counts = Counter(leg.get("team") for leg in legs)
    qb_by_team = Counter(
        leg.get("team") for leg in legs if leg.get("position") == "QB"
    )
    positions = Counter(leg.get("position") for leg in legs)
    return {
        "legs": len(legs),
        "games": len(game_counts),
        "max_per_game": max(game_counts.values()) if game_counts else 0,
        "teams": len(team_counts),
        "max_per_team": max(team_counts.values()) if team_counts else 0,
        "qb_stacks": sum(
            1
            for team, count in qb_by_team.items()
            if count >= 1 and team_counts.get(team, 0) >= 2
        ),
        "position_counts": {str(k): int(positions[k]) for k in sorted(positions)},
    }


def evaluate_dabble_slip(
    legs: Sequence[Mapping[str, Any]], stake: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Validate an exact-16-leg Dabble slip and evaluate every leg."""
    if isinstance(legs, (str, bytes)) or not isinstance(legs, Sequence):
        raise TypeError("legs must be a sequence of leg mappings")
    reasons: list[str] = []
    if len(legs) != DABBLE_EXACT_LEGS:
        reasons.append(VETO_DABBLE_NOT_16)
    if stake is not None:
        reasons.extend(validate_stake(stake))

    leg_results: list[dict[str, Any]] = []
    for leg in legs:
        if not isinstance(leg, Mapping):
            raise TypeError("each leg must be a mapping")
        result = evaluate_leg(leg)
        leg_results.append(result)
        if leg.get("platform") != "dabble":
            reasons.append(VETO_WRONG_PLATFORM)
        if result["decision"] != DECISION_ACCEPT:
            reasons.append(VETO_INELIGIBLE_LEG)

    reasons.extend(check_dabble_structure(list(legs)))
    reason_codes = _dedupe(reasons)
    counts = dabble_slip_counts(list(legs))
    counts["anchor_eligible_count"] = sum(
        1 for result in leg_results if result.get("dabble_anchor_eligible")
    )

    stake_usd: float | None = None
    if isinstance(stake, Mapping):
        amount = stake.get("amount")
        if (
            isinstance(amount, (int, float))
            and not isinstance(amount, bool)
            and math.isfinite(amount)
        ):
            stake_usd = float(amount)
    return {
        "slip_type": "DABBLE_16",
        "valid": len(reason_codes) == 0,
        "leg_count": len(legs),
        "required_leg_count": DABBLE_EXACT_LEGS,
        "stake_usd": stake_usd,
        "reason_codes": reason_codes,
        "counts": counts,
        "leg_results": leg_results,
    }


# ---------------------------------------------------------------------------
# Exposure book & Kalshi substitution router
# ---------------------------------------------------------------------------
class ExposureBook:
    """Tracks open USD exposure per player against a per-player cap."""

    def __init__(self, cap_usd: float = EXPOSURE_CAP_USD_PER_PLAYER):
        if not isinstance(cap_usd, (int, float)) or cap_usd <= 0:
            raise ValueError("cap_usd must be > 0")
        self.cap_usd = float(cap_usd)
        self.exposure: dict[str, float] = {}

    def current(self, player_id: str) -> float:
        return self.exposure.get(player_id, 0.0)

    def remaining(self, player_id: str) -> float:
        return max(0.0, self.cap_usd - self.current(player_id))

    def can_add(self, player_id: str, amount_usd: float) -> bool:
        return (
            isinstance(amount_usd, (int, float))
            and not isinstance(amount_usd, bool)
            and math.isfinite(amount_usd)
            and amount_usd > 0
            and self.current(player_id) + float(amount_usd) <= self.cap_usd + _EPS
        )

    def add(self, player_id: str, amount_usd: float) -> None:
        if not self.can_add(player_id, amount_usd):
            raise ValueError("exposure cap exceeded")
        self.exposure[player_id] = self.current(player_id) + float(amount_usd)

    def snapshot(self) -> dict[str, float]:
        return {
            str(player_id): round(amount, 2)
            for player_id, amount in sorted(self.exposure.items())
        }


def _stake_amount(leg: Mapping[str, Any]) -> float | None:
    stake = leg.get("stake")
    if not isinstance(stake, Mapping):
        return None
    amount = stake.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return None
    if not math.isfinite(amount):
        return None
    return float(amount)


def route_kalshi_leg(
    leg: Mapping[str, Any],
    substitutes: Sequence[Mapping[str, Any]] = (),
    exposure_book: ExposureBook | None = None,
    existing_legs: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Accept/veto a Kalshi leg with USD exposure-cap player substitution.

    When the primary player is at/over the per-player cap, try eligible substitute
    legs at the SAME ladder rung only. A different rung (tighter or looser) is never
    used. If no same-rung substitute exists the leg is vetoed.
    """
    primary = evaluate_leg(leg)
    if primary["decision"] != DECISION_ACCEPT:
        return primary
    if leg.get("platform") != "kalshi":
        primary["decision"] = DECISION_VETO
        primary["reason_codes"] = _dedupe(
            list(primary.get("reason_codes", [])) + [VETO_WRONG_PLATFORM]
        )
        primary["selected_leg_id"] = None
        primary["selected_player_id"] = None
        return primary

    book = exposure_book if exposure_book is not None else ExposureBook()
    stake_amount = _stake_amount(leg)
    assert stake_amount is not None
    original_player = leg["player_id"]
    original_tier = leg["ladder_tier"]
    exposure_before = book.current(original_player)

    if book.can_add(original_player, stake_amount):
        book.add(original_player, stake_amount)
        primary["selected_leg_id"] = leg["leg_id"]
        primary["selected_player_id"] = original_player
        primary["exposure_cap_usd"] = round(book.cap_usd, 2)
        primary["exposure_before_usd"] = round(exposure_before, 2)
        primary["exposure_after_usd"] = round(book.current(original_player), 2)
        primary["rung_changed"] = False
        return primary

    # Exposure cap hit: seek a same-tier player substitute.
    candidates: list[tuple[float, str, str, Mapping[str, Any], dict[str, Any]]] = []
    for index, candidate in enumerate(substitutes or ()):
        if not isinstance(candidate, Mapping):
            continue
        cand_id = str(candidate.get("leg_id", f"candidate-{index}"))
        if candidate.get("platform") != "kalshi":
            continue
        # NEVER change the ladder rung: exact tier equality is required.
        if candidate.get("ladder_tier") != original_tier:
            continue
        if candidate.get("market") != leg.get("market"):
            continue
        if candidate.get("position") != leg.get("position"):
            continue
        if candidate.get("player_id") == original_player:
            continue
        if candidate.get("side") != "YES":
            continue
        cand_stake = _stake_amount(candidate)
        if cand_stake is None or abs(cand_stake - stake_amount) > 1e-9:
            continue
        candidate_result = evaluate_leg(candidate)
        if candidate_result["decision"] != DECISION_ACCEPT:
            continue
        if not book.can_add(candidate["player_id"], cand_stake):
            continue
        if existing_legs:
            combined = list(existing_legs) + [candidate]
            if check_kalshi_independence(combined):
                continue
        adjusted = candidate_result.get("adjusted_prob")
        if not isinstance(adjusted, (int, float)):
            adjusted = 0.0
        candidates.append(
            (
                -float(adjusted),
                str(candidate.get("player_id")),
                cand_id,
                candidate,
                candidate_result,
            )
        )

    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    if candidates:
        _, _, _, chosen, chosen_result = candidates[0]
        chosen_stake = _stake_amount(chosen)
        assert chosen_stake is not None
        chosen_before = book.current(chosen["player_id"])
        book.add(chosen["player_id"], chosen_stake)
        substitute = copy.deepcopy(primary)
        substitute["decision"] = DECISION_SUBSTITUTE
        substitute["reason_codes"] = [EXPOSURE_CAP_SUBSTITUTION]
        substitute["selected_leg_id"] = chosen["leg_id"]
        substitute["selected_player_id"] = chosen["player_id"]
        substitute["substitute_for"] = {
            "leg_id": leg["leg_id"],
            "player_id": original_player,
        }
        substitute["replacement"] = chosen_result
        substitute["ladder_tier"] = original_tier
        substitute["ladder_tier_after"] = chosen["ladder_tier"]
        substitute["rung_changed"] = False
        substitute["exposure_cap_usd"] = round(book.cap_usd, 2)
        substitute["exposure_before_usd"] = round(exposure_before, 2)
        substitute["replacement_exposure_before_usd"] = round(chosen_before, 2)
        substitute["exposure_after_usd"] = round(
            book.current(chosen["player_id"]), 2
        )
        return substitute

    rejected = copy.deepcopy(primary)
    rejected["decision"] = DECISION_VETO
    rejected["reason_codes"] = [VETO_EXPOSURE_CAP_NO_SUBSTITUTE]
    rejected["selected_leg_id"] = None
    rejected["selected_player_id"] = None
    rejected["ladder_tier"] = original_tier
    rejected["rung_changed"] = False
    rejected["exposure_cap_usd"] = round(book.cap_usd, 2)
    rejected["exposure_before_usd"] = round(exposure_before, 2)
    rejected["exposure_after_usd"] = round(exposure_before, 2)
    return rejected


# ---------------------------------------------------------------------------
# Shadow-output JSON schema & helpers
# ---------------------------------------------------------------------------
SHADOW_DECISION_REQUIRED_KEYS = (
    "leg_id",
    "player_id",
    "game_id",
    "game_date",
    "platform",
    "ladder_tier",
    "position",
    "market",
    "side",
    "stake_usd",
    "primary_module",
    "modules_applied",
    "decision",
    "reason_codes",
    "selected_leg_id",
    "selected_player_id",
    "rung_changed",
    "substitute_for",
    "replacement",
    "model_prob",
    "adjusted_prob",
    "min_prob_floor",
    "raw_features",
    "adjustments",
    "dabble_anchor_eligible",
)

SHADOW_OUTPUT_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": SHADOW_SCHEMA_VERSION,
    "title": "Lane30ShadowOutput",
    "description": "Shadow-mode leg-selection decision log for CLA-318..320.",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "schema_version",
        "mode",
        "run_id",
        "generated_at",
        "engine",
        "decisions",
        "summary",
        "metadata",
    ],
    "properties": {
        "schema_version": {"const": SHADOW_SCHEMA_VERSION},
        "mode": {"const": "shadow"},
        "run_id": {"type": "string"},
        "generated_at": {"type": "string"},
        "engine": {
            "type": "object",
            "required": [
                "name",
                "ruleset_version",
                "core_sports",
                "holdout_start",
                "holdout_end",
            ],
            "properties": {
                "name": {"const": "nfl-skill-usage-leg-rules"},
                "ruleset_version": {"const": RULESET_VERSION},
                "core_sports": {
                    "type": "array",
                    "items": {"enum": list(CORE_6_SPORTS)},
                },
                "holdout_start": {"const": HOLDOUT_START.isoformat()},
                "holdout_end": {"const": HOLDOUT_END.isoformat()},
            },
        },
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": list(SHADOW_DECISION_REQUIRED_KEYS),
                "properties": {
                    "leg_id": {"type": ["string", "null"]},
                    "player_id": {"type": ["string", "null"]},
                    "game_id": {"type": ["string", "null"]},
                    "game_date": {"type": ["string", "null"]},
                    "platform": {"type": ["string", "null"]},
                    "ladder_tier": {"type": ["string", "null"]},
                    "position": {"type": ["string", "null"]},
                    "market": {"type": ["string", "null"]},
                    "side": {"type": ["string", "null"]},
                    "stake_usd": {"type": ["number", "null"]},
                    "primary_module": {"type": ["string", "null"]},
                    "modules_applied": {"type": "array", "items": {"type": "string"}},
                    "decision": {"enum": [DECISION_ACCEPT, DECISION_VETO, DECISION_SUBSTITUTE]},
                    "reason_codes": {"type": "array", "items": {"type": "string"}},
                    "selected_leg_id": {"type": ["string", "null"]},
                    "selected_player_id": {"type": ["string", "null"]},
                    "rung_changed": {"type": "boolean"},
                    "substitute_for": {"type": ["object", "null"]},
                    "replacement": {"type": ["object", "null"]},
                    "model_prob": {"type": ["number", "null"]},
                    "adjusted_prob": {"type": ["number", "null"]},
                    "min_prob_floor": {"type": ["number", "null"]},
                    "raw_features": {"type": "object"},
                    "adjustments": {"type": "object"},
                    "dabble_anchor_eligible": {"type": "boolean"},
                },
            },
        },
        "summary": {
            "type": "object",
            "required": [
                "total",
                "accepted",
                "vetoed",
                "substituted",
                "veto_reason_counts",
            ],
            "properties": {
                "total": {"type": "integer"},
                "accepted": {"type": "integer"},
                "vetoed": {"type": "integer"},
                "substituted": {"type": "integer"},
                "veto_reason_counts": {"type": "object"},
            },
        },
        "metadata": {"type": "object"},
    },
}


def build_shadow_output(
    decisions: Sequence[Mapping[str, Any]],
    *,
    run_id: str = "synthetic-shadow-run",
    generated_at: str = "2026-12-27T12:00:00Z",
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a shadow-mode decision-log payload conforming to SHADOW_OUTPUT_SCHEMA."""
    decisions_copy = [copy.deepcopy(dict(item)) for item in decisions]
    veto_reason_counts: Counter[str] = Counter()
    accepted = 0
    vetoed = 0
    substituted = 0
    for item in decisions_copy:
        decision = item.get("decision")
        if decision == DECISION_ACCEPT:
            accepted += 1
        elif decision == DECISION_SUBSTITUTE:
            substituted += 1
        elif decision == DECISION_VETO:
            vetoed += 1
            for reason in item.get("reason_codes", []):
                veto_reason_counts[str(reason)] += 1
    return {
        "schema_version": SHADOW_SCHEMA_VERSION,
        "mode": "shadow",
        "run_id": str(run_id),
        "generated_at": str(generated_at),
        "engine": {
            "name": "nfl-skill-usage-leg-rules",
            "ruleset_version": RULESET_VERSION,
            "core_sports": list(CORE_6_SPORTS),
            "holdout_start": HOLDOUT_START.isoformat(),
            "holdout_end": HOLDOUT_END.isoformat(),
        },
        "decisions": decisions_copy,
        "summary": {
            "total": len(decisions_copy),
            "accepted": accepted,
            "vetoed": vetoed,
            "substituted": substituted,
            "veto_reason_counts": {
                key: int(veto_reason_counts[key]) for key in sorted(veto_reason_counts)
            },
        },
        "metadata": copy.deepcopy(dict(metadata)) if metadata is not None else {},
    }


def validate_shadow_output(payload: Any) -> list[str]:
    """Return a list of schema-conformance errors (empty when valid)."""
    errors: list[str] = []
    if not isinstance(payload, Mapping):
        return ["payload must be an object"]
    for key in SHADOW_OUTPUT_SCHEMA["required"]:
        if key not in payload:
            errors.append(f"missing top-level key: {key}")
    if payload.get("schema_version") != SHADOW_SCHEMA_VERSION:
        errors.append("schema_version mismatch")
    if payload.get("mode") != "shadow":
        errors.append("mode must be 'shadow'")
    if not isinstance(payload.get("run_id"), str):
        errors.append("run_id must be a string")
    if not isinstance(payload.get("generated_at"), str):
        errors.append("generated_at must be a string")
    if not isinstance(payload.get("metadata"), Mapping):
        errors.append("metadata must be an object")

    engine = payload.get("engine")
    if not isinstance(engine, Mapping):
        errors.append("engine must be an object")
    else:
        for key in ("name", "ruleset_version", "core_sports", "holdout_start", "holdout_end"):
            if key not in engine:
                errors.append(f"engine missing key: {key}")
        if engine.get("name") != "nfl-skill-usage-leg-rules":
            errors.append("engine.name mismatch")
        if engine.get("ruleset_version") != RULESET_VERSION:
            errors.append("engine.ruleset_version mismatch")
        if engine.get("holdout_start") != HOLDOUT_START.isoformat():
            errors.append("engine.holdout_start mismatch")
        if engine.get("holdout_end") != HOLDOUT_END.isoformat():
            errors.append("engine.holdout_end mismatch")
        sports = engine.get("core_sports")
        if not isinstance(sports, list) or list(sports) != list(CORE_6_SPORTS):
            errors.append("engine.core_sports mismatch")

    decisions = payload.get("decisions")
    if not isinstance(decisions, list):
        errors.append("decisions must be an array")
    else:
        for index, decision in enumerate(decisions):
            if not isinstance(decision, Mapping):
                errors.append(f"decision[{index}] must be an object")
                continue
            for key in SHADOW_DECISION_REQUIRED_KEYS:
                if key not in decision:
                    errors.append(f"decision[{index}] missing key: {key}")
            if decision.get("decision") not in (
                DECISION_ACCEPT,
                DECISION_VETO,
                DECISION_SUBSTITUTE,
            ):
                errors.append(f"decision[{index}] has invalid decision value")
            reasons = decision.get("reason_codes")
            if not isinstance(reasons, list) or not all(
                isinstance(item, str) for item in reasons
            ):
                errors.append(f"decision[{index}].reason_codes must be a list of strings")
            modules = decision.get("modules_applied")
            if not isinstance(modules, list) or not all(
                isinstance(item, str) for item in modules
            ):
                errors.append(f"decision[{index}].modules_applied must be a list of strings")
            if not isinstance(decision.get("raw_features"), Mapping):
                errors.append(f"decision[{index}].raw_features must be an object")
            if not isinstance(decision.get("adjustments"), Mapping):
                errors.append(f"decision[{index}].adjustments must be an object")
            if not isinstance(decision.get("rung_changed"), bool):
                errors.append(f"decision[{index}].rung_changed must be a boolean")
            if decision.get("decision") == DECISION_SUBSTITUTE:
                if not isinstance(decision.get("replacement"), Mapping):
                    errors.append(f"decision[{index}] SUBSTITUTE requires replacement object")
                if not isinstance(decision.get("substitute_for"), Mapping):
                    errors.append(f"decision[{index}] SUBSTITUTE requires substitute_for object")
            if decision.get("decision") == DECISION_ACCEPT:
                if not isinstance(decision.get("selected_leg_id"), str):
                    errors.append(f"decision[{index}] ACCEPT requires selected_leg_id")

    summary = payload.get("summary")
    if not isinstance(summary, Mapping):
        errors.append("summary must be an object")
    else:
        for key in ("total", "accepted", "vetoed", "substituted", "veto_reason_counts"):
            if key not in summary:
                errors.append(f"summary missing key: {key}")
    return errors


# ---------------------------------------------------------------------------
# Worked-example builders (synthetic data only)
# ---------------------------------------------------------------------------
def _wr_usage(**overrides: Any) -> dict[str, Any]:
    usage: dict[str, Any] = {
        "routes_run": 250,
        "team_dropbacks": 300,
        "targets": 78,
        "first_read_targets": 48,
        "targets_by_game": [17, 20, 19, 22],
        "decoy_flag": False,
        "ol_status": "full",
        "qb_status": "starter",
        "opp_8plus_box_rate": 0.22,
        "team_play_action_rate": 0.28,
        "team_spread": -2.5,
    }
    usage.update(overrides)
    return usage


def _te_usage(**overrides: Any) -> dict[str, Any]:
    usage: dict[str, Any] = {
        "routes_run": 170,
        "team_dropbacks": 250,
        "targets": 60,
        "first_read_targets": 35,
        "targets_by_game": [15, 15, 15, 15],
        "decoy_flag": False,
        "ol_status": "full",
        "qb_status": "starter",
        "opp_8plus_box_rate": 0.22,
        "team_play_action_rate": 0.28,
        "team_spread": -2.5,
    }
    usage.update(overrides)
    return usage


def _rb_td_usage(**overrides: Any) -> dict[str, Any]:
    usage: dict[str, Any] = {
        "red_zone_snaps": 24,
        "team_red_zone_snaps": 40,
        "goal_line_carries": 14,
        "team_goal_line_carries": 20,
        "teammate_max_goal_line_carries": 4,
        "qb_goal_line_carries": 2,
        "opp_red_zone_td_rate": 0.50,
    }
    usage.update(overrides)
    return usage


def _rb_rush_usage(**overrides: Any) -> dict[str, Any]:
    usage: dict[str, Any] = {
        "ol_status": "full",
        "qb_status": "starter",
        "opp_8plus_box_rate": 0.22,
        "team_spread": -2.5,
    }
    usage.update(overrides)
    return usage


def _kalshi_leg(
    leg_id: str,
    player_id: str,
    position: str,
    market: str,
    tier: str,
    model_prob: float,
    usage: Mapping[str, Any],
    *,
    team: str = "DET",
    opponent: str = "GB",
    game_id: str = "EX-G01",
    game_date: str = EXAMPLE_DATE,
    stake_usd: float = 28.0,
    product_code: str | None = None,
    protected_picks_enabled: bool = True,
    sport: str = "NFL",
    side: str = "YES",
    stake_currency: str = "USD",
) -> dict[str, Any]:
    if product_code is None:
        product_code = f"{leg_id}-YES*PROT"
    return {
        "leg_id": leg_id,
        "sport": sport,
        "game_id": game_id,
        "game_date": game_date,
        "player_id": player_id,
        "player_name": player_id,
        "team": team,
        "opponent": opponent,
        "position": position,
        "market": market,
        "side": side,
        "platform": "kalshi",
        "ladder_tier": tier,
        "product_code": product_code,
        "protected_picks_enabled": protected_picks_enabled,
        "stake": {"amount": stake_usd, "currency": stake_currency},
        "model_prob": model_prob,
        "market_prob": None,
        "usage": copy.deepcopy(dict(usage)),
    }


def _dabble_leg(
    leg_id: str,
    player_id: str,
    position: str,
    market: str,
    model_prob: float,
    usage: Mapping[str, Any],
    *,
    team: str,
    opponent: str,
    game_id: str,
    game_date: str = EXAMPLE_DATE,
    stake_usd: float = 10.0,
) -> dict[str, Any]:
    return {
        "leg_id": leg_id,
        "sport": "NFL",
        "game_id": game_id,
        "game_date": game_date,
        "player_id": player_id,
        "player_name": player_id,
        "team": team,
        "opponent": opponent,
        "position": position,
        "market": market,
        "side": "YES",
        "platform": "dabble",
        "ladder_tier": None,
        "product_code": f"DAB-{leg_id}",
        "protected_picks_enabled": None,
        "stake": {"amount": stake_usd, "currency": "USD"},
        "model_prob": model_prob,
        "market_prob": None,
        "usage": copy.deepcopy(dict(usage)),
    }


def build_valid_dabble_slip_legs() -> list[dict[str, Any]]:
    """Deterministic synthetic valid 16-leg Dabble slip (all constraints pass)."""
    legs = [
        # Game 1 (3 legs): KC QB+WR stack #1, BUF WR opposite.
        _dabble_leg(
            "DAB-G01-KC-QB", "QB_KC", "QB", "passing_yards", 0.68,
            {"qb_status": "starter"}, team="KC", opponent="BUF", game_id="EX-G01",
        ),
        _dabble_leg(
            "DAB-G01-KC-WR", "WR_KC", "WR", "receiving_yards", 0.70,
            _wr_usage(), team="KC", opponent="BUF", game_id="EX-G01",
        ),
        _dabble_leg(
            "DAB-G01-BUF-WR", "WR_BUF", "WR", "receiving_yards", 0.68,
            _wr_usage(), team="BUF", opponent="KC", game_id="EX-G01",
        ),
        # Game 2 (3 legs): DET QB+WR stack #2, GB TE opposite.
        _dabble_leg(
            "DAB-G02-DET-QB", "QB_DET", "QB", "passing_yards", 0.68,
            {"qb_status": "starter"}, team="DET", opponent="GB", game_id="EX-G02",
        ),
        _dabble_leg(
            "DAB-G02-DET-WR", "WR_DET", "WR", "receiving_yards", 0.72,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G02",
        ),
        _dabble_leg(
            "DAB-G02-GB-TE", "TE_GB", "TE", "receptions", 0.68,
            _te_usage(), team="GB", opponent="DET", game_id="EX-G02",
        ),
        # Game 3 (2 legs)
        _dabble_leg(
            "DAB-G03-SF-WR", "WR_SF", "WR", "receiving_yards", 0.70,
            _wr_usage(), team="SF", opponent="LAR", game_id="EX-G03",
        ),
        _dabble_leg(
            "DAB-G03-LAR-RB", "RB_LAR", "RB", "rushing_yards", 0.60,
            _rb_rush_usage(), team="LAR", opponent="SF", game_id="EX-G03",
        ),
        # Game 4 (2 legs)
        _dabble_leg(
            "DAB-G04-PHI-WR", "WR_PHI", "WR", "alt_receiving_yards", 0.66,
            _wr_usage(), team="PHI", opponent="DAL", game_id="EX-G04",
        ),
        _dabble_leg(
            "DAB-G04-DAL-RB", "RB_DAL", "RB", "anytime_td", 0.58,
            _rb_td_usage(), team="DAL", opponent="PHI", game_id="EX-G04",
        ),
        # Game 5 (2 legs)
        _dabble_leg(
            "DAB-G05-BAL-TE", "TE_BAL", "TE", "receiving_yards", 0.66,
            _te_usage(), team="BAL", opponent="CIN", game_id="EX-G05",
        ),
        _dabble_leg(
            "DAB-G05-CIN-WR", "WR_CIN", "WR", "receiving_yards", 0.68,
            _wr_usage(), team="CIN", opponent="BAL", game_id="EX-G05",
        ),
        # Game 6 (2 legs)
        _dabble_leg(
            "DAB-G06-MIA-RB", "RB_MIA", "RB", "rushing_yards", 0.60,
            _rb_rush_usage(), team="MIA", opponent="NYJ", game_id="EX-G06",
        ),
        _dabble_leg(
            "DAB-G06-NYJ-WR", "WR_NYJ", "WR", "receiving_yards", 0.66,
            _wr_usage(), team="NYJ", opponent="MIA", game_id="EX-G06",
        ),
        # Game 7 (2 legs)
        _dabble_leg(
            "DAB-G07-MIN-WR", "WR_MIN", "WR", "receiving_yards", 0.70,
            _wr_usage(), team="MIN", opponent="CHI", game_id="EX-G07",
        ),
        _dabble_leg(
            "DAB-G07-CHI-RB", "RB_CHI", "RB", "explosive_runs", 0.60,
            _rb_rush_usage(), team="CHI", opponent="MIN", game_id="EX-G07",
        ),
    ]
    return legs


def build_dabble_qb_stack_violation_legs() -> list[dict[str, Any]]:
    """16 otherwise-valid legs with 3 QB stacks (KC, DET, SF) -> QB stack veto."""
    legs = build_valid_dabble_slip_legs()
    for index, leg in enumerate(legs):
        if leg["leg_id"] == "DAB-G03-LAR-RB":
            legs[index] = _dabble_leg(
                "DAB-G03-SF-QB", "QB_SF", "QB", "passing_yards", 0.68,
                {"qb_status": "starter"}, team="SF", opponent="LAR", game_id="EX-G03",
            )
            break
    return legs


def build_dabble_team_stack_violation_legs() -> list[dict[str, Any]]:
    """16 otherwise-valid legs with KC QB+WR+TE (3 same-team legs) -> team stack veto."""
    legs = build_valid_dabble_slip_legs()
    for index, leg in enumerate(legs):
        if leg["leg_id"] == "DAB-G01-BUF-WR":
            legs[index] = _dabble_leg(
                "DAB-G01-KC-TE", "TE_KC", "TE", "receptions", 0.68,
                _te_usage(), team="KC", opponent="BUF", game_id="EX-G01",
            )
            break
    return legs


def build_dabble_per_game_violation_legs() -> list[dict[str, Any]]:
    """16 otherwise-valid legs with 4 legs in EX-G06 -> max-per-game veto."""
    legs = build_valid_dabble_slip_legs()
    for leg in legs:
        if leg["leg_id"] in ("DAB-G07-MIN-WR", "DAB-G07-CHI-RB"):
            leg["game_id"] = "EX-G06"
            leg["opponent"] = "NYJ" if leg["team"] == "MIN" else "MIA"
    return legs


def _compact_slip_evaluation(evaluation: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "valid": evaluation["valid"],
        "leg_count": evaluation["leg_count"],
        "required_leg_count": evaluation["required_leg_count"],
        "stake_usd": evaluation["stake_usd"],
        "reason_codes": list(evaluation["reason_codes"]),
        "counts": copy.deepcopy(dict(evaluation["counts"])),
        "leg_decisions": [
            {
                "leg_id": result["leg_id"],
                "decision": result["decision"],
                "reason_codes": list(result["reason_codes"]),
                "adjusted_prob": result["adjusted_prob"],
                "dabble_anchor_eligible": result["dabble_anchor_eligible"],
            }
            for result in evaluation["leg_results"]
        ],
    }


def build_worked_examples() -> dict[str, Any]:
    """Build the deterministic synthetic worked-example payload."""
    kalshi_examples: list[dict[str, Any]] = []

    def add_kalshi(example_id: str, description: str, leg: Mapping[str, Any]) -> None:
        kalshi_examples.append(
            {
                "example_id": example_id,
                "description": description,
                "leg": copy.deepcopy(dict(leg)),
                "decision": evaluate_leg(leg),
            }
        )

    # --- CLA-318: Kalshi ladder tiering ---
    add_kalshi(
        "cla318_wr_alpha_100x_pass",
        "WR alpha: 78 targets / 300 dropbacks, shrunk target share 0.2523, "
        "shrunk first-read 0.1546, CV 0.092; passes 100x floors and probability floor.",
        _kalshi_leg(
            "EX318-01", "WR_ALPHA_A", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G01",
        ),
    )
    add_kalshi(
        "cla318_wr_alpha_1000x_pass",
        "Same WR alpha at the 1000x rung: clears 0.25 shrunk target share, 0.15 "
        "shrunk first-read share, CV 0.35 and 0.62 calibrated probability floor.",
        _kalshi_leg(
            "EX318-02", "WR_ALPHA_A", "WR", "receiving_yards", "1000x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G01",
        ),
    )
    wr_boundary_usage = _wr_usage(
        routes_run=160,
        team_dropbacks=180,
        targets=45,
        first_read_targets=28,
        targets_by_game=[11, 12, 10, 12],
    )
    add_kalshi(
        "cla318_wr_boundary_250x_pass",
        "WR boundary: 45/180 raw 0.25, shrunk 0.2390 >= 250x floor 0.23; passes 250x.",
        _kalshi_leg(
            "EX318-03", "WR_BOUNDARY_B", "WR", "receiving_yards", "250x", 0.64,
            wr_boundary_usage, team="DET", opponent="GB", game_id="EX-G02",
        ),
    )
    add_kalshi(
        "cla318_wr_boundary_500x_veto",
        "Same WR boundary at 500x: shrunk 0.2390 < 0.24 target-share floor "
        "(adequate sample, not a small-sample trap).",
        _kalshi_leg(
            "EX318-04", "WR_BOUNDARY_B", "WR", "receiving_yards", "500x", 0.64,
            wr_boundary_usage, team="DET", opponent="GB", game_id="EX-G02",
        ),
    )
    add_kalshi(
        "cla318_wr_boundary_1000x_veto",
        "Same WR boundary at 1000x: fails both shrunk target share (0.2390 < 0.25) "
        "and shrunk first-read share (0.1476 < 0.15).",
        _kalshi_leg(
            "EX318-05", "WR_BOUNDARY_B", "WR", "receiving_yards", "1000x", 0.64,
            wr_boundary_usage, team="DET", opponent="GB", game_id="EX-G02",
        ),
    )
    add_kalshi(
        "cla318_wr_small_sample_trap_100x_veto",
        "Small-sample Bayesian shrinkage trap: 12/50 raw 0.24 above 0.22 floor, "
        "shrunk (12+4)/(50+25)=0.2133 below floor with 50 < 80 dropbacks -> trap veto.",
        _kalshi_leg(
            "EX318-06", "WR_SMALL_SAMPLE", "WR", "receiving_yards", "100x", 0.62,
            _wr_usage(
                routes_run=45, team_dropbacks=50, targets=12,
                first_read_targets=7, targets_by_game=[3, 3, 3, 3],
            ),
            team="DET", opponent="GB", game_id="EX-G03",
        ),
    )
    add_kalshi(
        "cla318_wr_decoy_route_only_100x_veto",
        "Decoy / route-only veto: otherwise strong WR usage flagged decoy_flag=True.",
        _kalshi_leg(
            "EX318-07", "WR_DECOY", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(decoy_flag=True), team="DET", opponent="GB", game_id="EX-G04",
        ),
    )
    add_kalshi(
        "cla318_wr_target_volatility_100x_veto",
        "Target-volume instability: per-game targets [10,45,8,42] (105 total) "
        "CV 0.659 > 0.45 tier cap -> volatility veto.",
        _kalshi_leg(
            "EX318-08", "WR_VOLATILE", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(
                targets=105, first_read_targets=70, routes_run=260,
                targets_by_game=[10, 45, 8, 42],
            ),
            team="DET", opponent="GB", game_id="EX-G05",
        ),
    )
    add_kalshi(
        "cla318_te_alpha_250x_pass",
        "TE alpha: 60/250 raw 0.24, shrunk 0.2282 >= TE floor 0.19; first-read "
        "shrunk 0.1336 >= 0.11; passes 250x.",
        _kalshi_leg(
            "EX318-09", "TE_ALPHA_A", "TE", "receiving_yards", "250x", 0.68,
            _te_usage(), team="DET", opponent="GB", game_id="EX-G06",
        ),
    )

    # --- CLA-319: red-zone snap share / TD ---
    rb_td_default = _rb_td_usage()
    add_kalshi(
        "cla319_rb_td_100x_pass",
        "RB TD: RZ snaps 24/40 shrunk 0.5654 >= 0.50; goal-line share 0.70; "
        "opp RZ TD rate 0.50 -> 0.96x; 0.58*0.96 = 0.5568 >= 0.45 -> pass 100x.",
        _kalshi_leg(
            "EX319-01", "RB_TD_A", "RB", "anytime_td", "100x", 0.58,
            rb_td_default, team="PHI", opponent="DAL", game_id="EX-G11",
        ),
    )
    add_kalshi(
        "cla319_rb_td_250x_alt_scoring_pass",
        "Alt-scoring market (alt_anytime_td) uses same CLA-319 gate; adjusted "
        "probability 0.5568 >= 0.50 -> pass 250x.",
        _kalshi_leg(
            "EX319-02", "RB_TD_A", "RB", "alt_anytime_td", "250x", 0.58,
            rb_td_default, team="PHI", opponent="DAL", game_id="EX-G11",
        ),
    )
    add_kalshi(
        "cla319_rb_td_500x_prob_floor_veto",
        "Same RB TD at 500x: adjusted probability 0.5568 < 0.56 rung floor -> veto.",
        _kalshi_leg(
            "EX319-03", "RB_TD_A", "RB", "anytime_td", "500x", 0.58,
            rb_td_default, team="PHI", opponent="DAL", game_id="EX-G11",
        ),
    )
    add_kalshi(
        "cla319_rb_td_1000x_prob_floor_veto",
        "Same RB TD at 1000x: adjusted probability 0.5568 < 0.62 rung floor -> veto.",
        _kalshi_leg(
            "EX319-04", "RB_TD_A", "RB", "anytime_td", "1000x", 0.58,
            rb_td_default, team="PHI", opponent="DAL", game_id="EX-G11",
        ),
    )
    add_kalshi(
        "cla319_rb_td_goal_line_vulture_veto",
        "Goal-line vulturing veto: RB goal-line share 5/20=0.25 < 0.40 while a "
        "teammate owns 12/20=0.60 >= 0.50 -> VETO_GOAL_LINE_VULTURE.",
        _kalshi_leg(
            "EX319-05", "RB_TD_VULTURED", "RB", "anytime_td", "100x", 0.66,
            _rb_td_usage(
                goal_line_carries=5, teammate_max_goal_line_carries=12,
                qb_goal_line_carries=3, opp_red_zone_td_rate=0.55,
            ),
            team="PHI", opponent="DAL", game_id="EX-G12",
        ),
    )
    add_kalshi(
        "cla319_rb_td_goal_line_split_veto",
        "Goal-line package split: RB goal-line share 8/20=0.40 < 0.45 floor with "
        "no single vulture (teammate 7/20=0.35) -> VETO_GOAL_LINE_SPLIT.",
        _kalshi_leg(
            "EX319-06", "RB_TD_SPLIT", "RB", "anytime_td", "100x", 0.66,
            _rb_td_usage(
                goal_line_carries=8, teammate_max_goal_line_carries=7,
                qb_goal_line_carries=2, opp_red_zone_td_rate=0.55,
            ),
            team="PHI", opponent="DAL", game_id="EX-G13",
        ),
    )
    add_kalshi(
        "cla319_rb_td_qb_cannibal_discount_veto",
        "QB rush-TD cannibalization: QB goal-line share 7/20=0.35 -> discount "
        "min(0.40, 1.25*0.35)=0.40; 0.70*(1-0.40)=0.42 < 0.45 -> veto prob floor.",
        _kalshi_leg(
            "EX319-07", "RB_TD_CANNIBAL", "RB", "anytime_td", "100x", 0.70,
            _rb_td_usage(
                red_zone_snaps=26, goal_line_carries=10,
                teammate_max_goal_line_carries=3, qb_goal_line_carries=7,
                opp_red_zone_td_rate=0.55,
            ),
            team="PHI", opponent="DAL", game_id="EX-G14",
        ),
    )
    rb_td_opp_boost = _rb_td_usage(
        goal_line_carries=14, teammate_max_goal_line_carries=6,
        qb_goal_line_carries=0, opp_red_zone_td_rate=0.70,
    )
    add_kalshi(
        "cla319_rb_td_opponent_rz_boost_500x_pass",
        "Opponent RZ defense adjustment: opp RZ TD rate 0.70 -> multiplier "
        "min(1.20, 1+0.8*0.15)=1.12; 0.55*1.12=0.616 >= 0.56 -> pass 500x.",
        _kalshi_leg(
            "EX319-08", "RB_TD_MATCHUP", "RB", "anytime_td", "500x", 0.55,
            rb_td_opp_boost, team="PHI", opponent="DAL", game_id="EX-G15",
        ),
    )
    add_kalshi(
        "cla319_rb_td_opponent_rz_boost_1000x_veto",
        "Same boosted RB TD at 1000x: adjusted 0.616 < 0.62 rung floor -> veto.",
        _kalshi_leg(
            "EX319-09", "RB_TD_MATCHUP", "RB", "anytime_td", "1000x", 0.55,
            rb_td_opp_boost, team="PHI", opponent="DAL", game_id="EX-G15",
        ),
    )
    add_kalshi(
        "cla319_wr_td_below_rz_floor_veto",
        "WR TD with RZ snap share 8/30 raw 0.267, shrunk 0.2476 < 0.45 WR floor "
        "-> veto.",
        _kalshi_leg(
            "EX319-10", "WR_TD_BENCH", "WR", "anytime_td", "100x", 0.60,
            {
                "red_zone_snaps": 8,
                "team_red_zone_snaps": 30,
                "opp_red_zone_td_rate": 0.55,
            },
            team="DET", opponent="GB", game_id="EX-G16",
        ),
    )

    # --- CLA-320: 8+ defender box rate ---
    add_kalshi(
        "cla320_rb_rush_250x_pass",
        "RB rushing yards with neutral script (-2.5) and 22% opp 8+ box rate; "
        "0.54 >= 0.50 -> pass 250x.",
        _kalshi_leg(
            "EX320-01", "RB_RUSH_A", "RB", "rushing_yards", "250x", 0.54,
            _rb_rush_usage(), team="SF", opponent="LAR", game_id="EX-G21",
        ),
    )
    add_kalshi(
        "cla320_rb_rush_500x_prob_floor_veto",
        "Same RB rushing leg at 500x: 0.54 < 0.56 probability floor -> veto.",
        _kalshi_leg(
            "EX320-02", "RB_RUSH_A", "RB", "rushing_yards", "500x", 0.54,
            _rb_rush_usage(), team="SF", opponent="LAR", game_id="EX-G21",
        ),
    )
    add_kalshi(
        "cla320_rb_rush_stacked_box_veto",
        "Stacked-box RB veto: opp 8+ box rate 0.36 >= 0.35 -> VETO_STACKED_BOX_RB "
        "even though calibrated probability 0.70 clears the 100x floor.",
        _kalshi_leg(
            "EX320-03", "RB_RUSH_STACKED", "RB", "rushing_yards", "100x", 0.70,
            _rb_rush_usage(opp_8plus_box_rate=0.36, team_spread=-1.0),
            team="SF", opponent="LAR", game_id="EX-G22",
        ),
    )
    add_kalshi(
        "cla320_wr_play_action_boost_1000x_pass",
        "Play-action WR boost in the same stacked-box context (opp box 0.36, "
        "PA rate 0.30): 0.60*1.05=0.63 >= 0.62 -> pass 1000x.",
        _kalshi_leg(
            "EX320-04", "WR_PA_BOOST", "WR", "receiving_yards", "1000x", 0.60,
            _wr_usage(
                opp_8plus_box_rate=0.36, team_play_action_rate=0.30,
                team_spread=-1.0,
            ),
            team="SF", opponent="LAR", game_id="EX-G22",
        ),
    )
    add_kalshi(
        "cla320_wr_no_play_action_veto",
        "Control WR without stacked box / play-action boost: 0.60 < 0.62 -> "
        "VETO_BELOW_PROB_FLOOR, showing the stacked-box flip.",
        _kalshi_leg(
            "EX320-05", "WR_NO_BOOST", "WR", "receiving_yards", "1000x", 0.60,
            _wr_usage(
                opp_8plus_box_rate=0.22, team_play_action_rate=0.10,
                team_spread=-1.0,
            ),
            team="SF", opponent="LAR", game_id="EX-G23",
        ),
    )
    add_kalshi(
        "cla320_rb_rush_game_script_underdog_veto",
        "Game-script sensitivity: RB at +8 underdog has box factor 1.10; "
        "0.34*1.10=0.374 >= 0.35 -> VETO_STACKED_BOX_RB.",
        _kalshi_leg(
            "EX320-06", "RB_RUSH_DOG", "RB", "rushing_yards", "250x", 0.64,
            _rb_rush_usage(opp_8plus_box_rate=0.34, team_spread=8.0),
            team="SF", opponent="LAR", game_id="EX-G24",
        ),
    )
    add_kalshi(
        "cla320_rb_rush_favorite_pass",
        "Game-script sensitivity: same 0.34 box rate as -7 favorite -> factor "
        "0.90 gives 0.306 < 0.35 and 0.54*1.03=0.5562 >= 0.50 -> pass 250x.",
        _kalshi_leg(
            "EX320-07", "RB_RUSH_FAV", "RB", "rushing_yards", "250x", 0.54,
            _rb_rush_usage(opp_8plus_box_rate=0.34, team_spread=-7.0),
            team="SF", opponent="LAR", game_id="EX-G25",
        ),
    )
    add_kalshi(
        "cla320_rb_rush_big_underdog_script_veto",
        "Double-digit underdog (+10) RB rushing veto even with a low 0.22 box "
        "rate -> VETO_NEGATIVE_GAME_SCRIPT_RB.",
        _kalshi_leg(
            "EX320-08", "RB_RUSH_BIG_DOG", "RB", "rushing_yards", "100x", 0.70,
            _rb_rush_usage(opp_8plus_box_rate=0.22, team_spread=10.0),
            team="SF", opponent="LAR", game_id="EX-G26",
        ),
    )
    add_kalshi(
        "cla320_rb_rush_ol_limited_veto",
        "Pregame OL gate: limited OL vetoes RB rushing/explosive-run legs.",
        _kalshi_leg(
            "EX320-09", "RB_RUSH_OL", "RB", "rushing_yards", "100x", 0.70,
            _rb_rush_usage(ol_status="limited"),
            team="SF", opponent="LAR", game_id="EX-G27",
        ),
    )
    add_kalshi(
        "cla320_wr_qb_backup_veto",
        "Pregame QB gate: backup QB vetoes WR/TE receiving legs.",
        _kalshi_leg(
            "EX320-10", "WR_QB_BACKUP", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(qb_status="backup"),
            team="SF", opponent="LAR", game_id="EX-G28",
        ),
    )
    add_kalshi(
        "cla320_wr_ol_out_veto",
        "Pregame OL gate: OL out vetoes WR/TE receiving legs.",
        _kalshi_leg(
            "EX320-11", "WR_OL_OUT", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(ol_status="out"),
            team="SF", opponent="LAR", game_id="EX-G29",
        ),
    )

    # --- Global / platform gate examples ---
    global_gate_examples: list[dict[str, Any]] = []

    def add_global(example_id: str, description: str, leg: Mapping[str, Any]) -> None:
        global_gate_examples.append(
            {
                "example_id": example_id,
                "description": description,
                "leg": copy.deepcopy(dict(leg)),
                "decision": evaluate_leg(leg),
            }
        )

    add_global(
        "global_pre_holdout_date_pass",
        "Pre-holdout date 2026-12-27 is strictly before the 2026-12-28 cutoff -> pass.",
        _kalshi_leg(
            "EXG-01", "WR_ALPHA_A", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G31",
            game_date="2026-12-27",
        ),
    )
    add_global(
        "global_holdout_start_date_veto",
        "Holdout-window date 2026-12-28 rejected -> VETO_HOLDOUT_WINDOW.",
        _kalshi_leg(
            "EXG-02", "WR_ALPHA_A", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G32",
            game_date="2026-12-28",
        ),
    )
    add_global(
        "global_holdout_end_date_veto",
        "Holdout-window date 2027-02-25 rejected -> VETO_HOLDOUT_WINDOW.",
        _kalshi_leg(
            "EXG-03", "WR_ALPHA_A", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G33",
            game_date="2027-02-25",
        ),
    )
    add_global(
        "global_non_core_sport_veto",
        "Soccer rejected as outside the Core 6 sports -> VETO_NON_CORE_SPORT.",
        _kalshi_leg(
            "EXG-04", "WR_SOCCER", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="ARS", opponent="CHE", game_id="EX-G34",
            game_date=EXAMPLE_DATE, sport="Soccer",
        ),
    )
    add_global(
        "global_non_nfl_core_sport_veto",
        "NBA is Core 6 but outside this NFL-only usage engine -> VETO_NOT_NFL.",
        _kalshi_leg(
            "EXG-05", "G_NBA", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="BOS", opponent="LAL", game_id="EX-G35",
            game_date=EXAMPLE_DATE, sport="NBA",
        ),
    )
    add_global(
        "global_missing_prot_suffix_veto",
        "Kalshi YES player prop without *PROT suffix -> VETO_MISSING_PROT_SUFFIX.",
        _kalshi_leg(
            "EXG-06", "WR_NO_PROT", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G36",
            product_code="EXG-06-YES",
        ),
    )
    add_global(
        "global_protected_picks_disabled_veto",
        "Protected Picks disabled on Kalshi combo -> VETO_PROTECTED_PICKS_DISABLED.",
        _kalshi_leg(
            "EXG-07", "WR_UNPROTECTED_BOOK", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G37",
            protected_picks_enabled=False,
        ),
    )
    add_global(
        "global_units_stake_veto",
        "Stake denominated in units rather than USD dollars -> VETO_NOT_DOLLAR_STAKE.",
        _kalshi_leg(
            "EXG-08", "WR_UNITS", "WR", "receiving_yards", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G38",
            stake_currency="units",
        ),
    )
    add_global(
        "global_invalid_tier_veto",
        "Ladder tier 2000x not on the supported 100x/250x/500x/1000x ladder -> veto.",
        _kalshi_leg(
            "EXG-09", "WR_BAD_TIER", "WR", "receiving_yards", "2000x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G39",
        ),
    )
    add_global(
        "global_qb_passthrough_pass",
        "QB passing_yards pass-through leg (0.68 >= 0.45) accepted for stack accounting.",
        _kalshi_leg(
            "EXG-10", "QB_PASS_A", "QB", "passing_yards", "100x", 0.68,
            {"qb_status": "starter"}, team="DET", opponent="GB", game_id="EX-G40",
        ),
    )
    add_global(
        "global_rb_receiving_unsupported_veto",
        "RB receptions not scored by CLA-318..320 -> VETO_UNSUPPORTED_MARKET.",
        _kalshi_leg(
            "EXG-11", "RB_UNSUPPORTED", "RB", "receptions", "100x", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G41",
        ),
    )

    # --- Exposure-cap substitution routing examples ---
    substitution_examples: list[dict[str, Any]] = []
    sub_primary = _kalshi_leg(
        "SUB-01", "WR_PRIMARY_CAPPED", "WR", "receiving_yards", "500x", 0.70,
        _wr_usage(), team="DET", opponent="GB", game_id="EX-G51", stake_usd=25.0,
    )
    sub_same_high = _kalshi_leg(
        "SUB-02", "WR_SUB_HIGH", "WR", "receiving_yards", "500x", 0.72,
        _wr_usage(), team="MIN", opponent="CHI", game_id="EX-G52", stake_usd=25.0,
    )
    sub_same_low = _kalshi_leg(
        "SUB-03", "WR_SUB_LOW", "WR", "receiving_yards", "500x", 0.66,
        _wr_usage(), team="BAL", opponent="CIN", game_id="EX-G53", stake_usd=25.0,
    )
    sub_tighter = _kalshi_leg(
        "SUB-04", "WR_SUB_TIGHTER", "WR", "receiving_yards", "1000x", 0.80,
        _wr_usage(), team="SF", opponent="LAR", game_id="EX-G54", stake_usd=25.0,
    )
    sub_looser = _kalshi_leg(
        "SUB-05", "WR_SUB_LOOSER", "WR", "receiving_yards", "250x", 0.66,
        _wr_usage(), team="PHI", opponent="DAL", game_id="EX-G55", stake_usd=25.0,
    )

    book1 = ExposureBook(cap_usd=100.0)
    book1.add("WR_PRIMARY_CAPPED", 80.0)
    res1 = route_kalshi_leg(
        sub_primary, substitutes=[sub_same_low, sub_tighter, sub_same_high], exposure_book=book1
    )
    substitution_examples.append(
        {
            "example_id": "exposure_cap_substitution_same_tier_500x",
            "description": "Primary WR at $80/$100 exposure with $25 stake -> cap breach; "
            "higher-probability 1000x candidate is ignored (different rung), same-500x "
            "substitute WR_SUB_HIGH chosen ($0.72 > $0.66).",
            "leg": copy.deepcopy(sub_primary),
            "substitutes": [
                copy.deepcopy(sub_same_low),
                copy.deepcopy(sub_tighter),
                copy.deepcopy(sub_same_high),
            ],
            "exposure_seed_usd": {"WR_PRIMARY_CAPPED": 80.0},
            "exposure_cap_usd": 100.0,
            "decision": res1,
            "book_snapshot_after": book1.snapshot(),
        }
    )

    book2 = ExposureBook(cap_usd=100.0)
    book2.add("WR_PRIMARY_CAPPED", 80.0)
    res2 = route_kalshi_leg(
        sub_primary, substitutes=[sub_tighter, sub_looser], exposure_book=book2
    )
    substitution_examples.append(
        {
            "example_id": "exposure_cap_no_same_tier_substitute_500x_veto",
            "description": "Same cap breach at 500x with only 1000x (tighter) and 250x "
            "(looser) substitutes available -> VETO_EXPOSURE_CAP_NO_SUBSTITUTE; rung is "
            "never changed and book is unchanged.",
            "leg": copy.deepcopy(sub_primary),
            "substitutes": [copy.deepcopy(sub_tighter), copy.deepcopy(sub_looser)],
            "exposure_seed_usd": {"WR_PRIMARY_CAPPED": 80.0},
            "exposure_cap_usd": 100.0,
            "decision": res2,
            "book_snapshot_after": book2.snapshot(),
        }
    )

    book3 = ExposureBook(cap_usd=100.0)
    res3 = route_kalshi_leg(sub_primary, substitutes=[sub_same_high], exposure_book=book3)
    substitution_examples.append(
        {
            "example_id": "exposure_cap_under_cap_accept_500x",
            "description": "Fresh book, $25 stake under $100 player cap -> primary leg "
            "accepted; exposure $25/$100.",
            "leg": copy.deepcopy(sub_primary),
            "substitutes": [copy.deepcopy(sub_same_high)],
            "exposure_seed_usd": {},
            "exposure_cap_usd": 100.0,
            "decision": res3,
            "book_snapshot_after": book3.snapshot(),
        }
    )

    # --- Dabble 16-leg slip examples ---
    valid_legs = build_valid_dabble_slip_legs()
    valid_eval = evaluate_dabble_slip(valid_legs, stake={"amount": 10.0, "currency": "USD"})
    invalid_15_legs = valid_legs[:-1]
    invalid_15_eval = evaluate_dabble_slip(
        invalid_15_legs, stake={"amount": 10.0, "currency": "USD"}
    )
    qb_violation_legs = build_dabble_qb_stack_violation_legs()
    qb_violation_eval = evaluate_dabble_slip(
        qb_violation_legs, stake={"amount": 10.0, "currency": "USD"}
    )
    team_violation_legs = build_dabble_team_stack_violation_legs()
    team_violation_eval = evaluate_dabble_slip(
        team_violation_legs, stake={"amount": 10.0, "currency": "USD"}
    )
    per_game_violation_legs = build_dabble_per_game_violation_legs()
    per_game_violation_eval = evaluate_dabble_slip(
        per_game_violation_legs, stake={"amount": 10.0, "currency": "USD"}
    )

    anchor_legs = [
        _dabble_leg(
            "DAB-ANCHOR-01", "WR_ANCHOR_A", "WR", "receiving_yards", 0.70,
            _wr_usage(), team="DET", opponent="GB", game_id="EX-G61",
        ),
        _dabble_leg(
            "DAB-ANCHOR-02", "WR_BOUNDARY_B", "WR", "receiving_yards", 0.64,
            wr_boundary_usage, team="MIN", opponent="CHI", game_id="EX-G62",
        ),
        _dabble_leg(
            "DAB-ANCHOR-03", "WR_BELOW_FLOOR", "WR", "receiving_yards", 0.66,
            _wr_usage(targets=40, first_read_targets=22, team_dropbacks=300,
                      routes_run=230, targets_by_game=[10, 10, 10, 10]),
            team="BAL", opponent="CIN", game_id="EX-G63",
        ),
    ]
    anchor_evaluations = []
    for leg in anchor_legs:
        anchor_evaluations.append(
            {
                "leg": leg,
                "decision": evaluate_leg(leg),
            }
        )

    dabble_examples = {
        "valid_16_leg_slip": {
            "description": "Exact 16-leg Dabble slip: 2 QB+WR stacks (KC, DET), max 3 "
            "per game, max 2 per team, all USD $10 stakes, all legs pass CLA gates.",
            "slip_stake": {"amount": 10.0, "currency": "USD"},
            "legs": valid_legs,
            "evaluation": _compact_slip_evaluation(valid_eval),
        },
        "invalid_15_leg_slip": {
            "description": "Valid 16-leg slip truncated to 15 legs -> VETO_DABBLE_NOT_16.",
            "leg_ids": [leg["leg_id"] for leg in invalid_15_legs],
            "evaluation": _compact_slip_evaluation(invalid_15_eval),
        },
        "invalid_qb_stack_3_legs": {
            "description": "16 legs with three QB stacks (KC, DET, SF) -> "
            "VETO_DABBLE_QB_STACK.",
            "leg_ids": [leg["leg_id"] for leg in qb_violation_legs],
            "evaluation": _compact_slip_evaluation(qb_violation_eval),
        },
        "invalid_team_stack_3_legs": {
            "description": "16 legs with KC QB+WR+TE (3 same-team legs) -> "
            "VETO_DABBLE_TEAM_STACK.",
            "leg_ids": [leg["leg_id"] for leg in team_violation_legs],
            "evaluation": _compact_slip_evaluation(team_violation_eval),
        },
        "invalid_4_legs_same_game": {
            "description": "16 legs with 4 legs in EX-G06 -> VETO_DABBLE_MAX_PER_GAME.",
            "leg_ids": [leg["leg_id"] for leg in per_game_violation_legs],
            "evaluation": _compact_slip_evaluation(per_game_violation_eval),
        },
        "anchor_eligibility": {
            "description": "WR_ANCHOR_A is Dabble-anchor eligible (shrunk 0.2523/0.1546); "
            "WR_BOUNDARY_B passes base Dabble floor but is NOT anchor eligible "
            "(shrunk 0.2390 < 0.24 anchor floor); WR_BELOW_FLOOR vetoed.",
            "evaluations": anchor_evaluations,
        },
    }

    return {
        "schema_version": WORKED_EXAMPLES_VERSION,
        "source": "skill_leg_rules.build_worked_examples()",
        "assumptions": {
            "holdout_cutoff": "strictly before 2026-12-28; holdout 2026-12-28..2027-02-25 rejected",
            "data": "synthetic only; no external data or network",
            "stakes": "USD dollar-only",
            "exposure_cap_usd_per_player": EXPOSURE_CAP_USD_PER_PLAYER,
        },
        "kalshi_examples": kalshi_examples,
        "global_gate_examples": global_gate_examples,
        "substitution_examples": substitution_examples,
        "dabble_examples": dabble_examples,
    }


def _main() -> None:  # pragma: no cover - simple CLI helper
    import argparse

    parser = argparse.ArgumentParser(description="Lane 30 synthetic rules engine")
    parser.add_argument(
        "--write-worked-examples",
        action="store_true",
        help="write worked_examples.json next to this module",
    )
    args = parser.parse_args()
    if args.write_worked_examples:
        out_path = Path(__file__).with_name("worked_examples.json")
        payload = build_worked_examples()
        text = json.dumps(payload, indent=2, sort_keys=False, allow_nan=False) + "\n"
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
        return
    payload = build_worked_examples()
    print(json.dumps(payload, indent=2, allow_nan=False))


if __name__ == "__main__":  # pragma: no cover
    _main()
