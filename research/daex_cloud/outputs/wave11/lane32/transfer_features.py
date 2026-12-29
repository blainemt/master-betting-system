"""Pure-stdlib cross-sport feature transfer, conservation and anti-leakage library.

Covers the 15 queued Lane 32 topics (CLA-520..CLA-534) over the core six sports.
No database, no network, no secrets and no third-party packages are used.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from functools import lru_cache

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING", "GOLF", "F1")

PRE_HOLDOUT_START = date(2025, 11, 1)
SYNTHETIC_END = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Feature keys, fixed synthetic-DGP scaling, and injected true standardized effects.
FEATURE_KEYS = (
    "cla520_shot_conversion",
    "cla521_opp_block_rate",
    "cla522_arena_scorer_bias",
    "cla523_pp1_toi_share",
    "cla524_pp1_change_confirmed",
    "cla525_penalty_draw_rate",
    "cla526_pp_value_sog_uplift",
    "cla527_ref_whistle_rate",
    "cla528_oz_start_share",
    "cla529_empty_net_late_share",
    "cla530_foul_bonus_ft_uplift",
    "cla531_bench_rotation_index",
    "cla532_bench_stability",
    "cla533_tempo_expected_pace",
    "cla534_transition_frequency",
)

FEATURE_SPECS = {
    "cla520_shot_conversion": {"center": 0.443, "scale": 0.041},
    "cla521_opp_block_rate": {"center": 0.280, "scale": 0.015},
    "cla522_arena_scorer_bias": {"center": 0.015, "scale": 0.500},
    "cla523_pp1_toi_share": {"center": 0.550, "scale": 0.050},
    "cla524_pp1_change_confirmed": {"center": 0.001, "scale": 0.105},
    "cla525_penalty_draw_rate": {"center": 2.485, "scale": 0.660},
    "cla526_pp_value_sog_uplift": {"center": 0.005, "scale": 0.010},
    "cla527_ref_whistle_rate": {"center": 5.374, "scale": 0.210},
    "cla528_oz_start_share": {"center": 0.257, "scale": 0.080},
    "cla529_empty_net_late_share": {"center": 0.056, "scale": 0.055},
    "cla530_foul_bonus_ft_uplift": {"center": 4.395, "scale": 1.117},
    "cla531_bench_rotation_index": {"center": 0.905, "scale": 0.027},
    "cla532_bench_stability": {"center": 0.860, "scale": 0.051},
    "cla533_tempo_expected_pace": {"center": 69.857, "scale": 2.141},
    "cla534_transition_frequency": {"center": 0.221, "scale": 0.046},
}

# Standardized log-odds effects injected into synthetic labels. Zero = kill pad.
TRUE_BETA = {
    "cla520_shot_conversion": 0.22,
    "cla521_opp_block_rate": 0.00,
    "cla522_arena_scorer_bias": 0.28,
    "cla523_pp1_toi_share": 0.00,
    "cla524_pp1_change_confirmed": 0.16,
    "cla525_penalty_draw_rate": 0.00,
    "cla526_pp_value_sog_uplift": 0.16,
    "cla527_ref_whistle_rate": 0.12,
    "cla528_oz_start_share": 0.11,
    "cla529_empty_net_late_share": 0.12,
    "cla530_foul_bonus_ft_uplift": 0.20,
    "cla531_bench_rotation_index": 0.16,
    "cla532_bench_stability": 0.00,
    "cla533_tempo_expected_pace": 0.10,
    "cla534_transition_frequency": 0.12,
}


class LaneError(ValueError):
    """Base error for Lane 32 validation failures."""


class ConservationError(LaneError):
    """Raised when an accounting/conservation identity is violated."""


class HoldoutLeakageError(LaneError):
    """Raised when a row/date at or after the pre-holdout cutoff is used."""


class NonCoreSportError(LaneError):
    """Raised for sports outside the core six."""


class FutureLeakageError(LaneError):
    """Raised when a feature would consume data timestamped after its target."""


class RefereeAssignmentError(LaneError):
    """Raised when a referee crew assignment is not strictly pre-game."""


class ComboRuleError(LaneError):
    """Raised when a Kalshi combo guard is breached."""


class DabbleRuleError(LaneError):
    """Raised when a Dabble multi-leg guard is breached."""


# ---------------------------------------------------------------------------
# Shared validation helpers
# ---------------------------------------------------------------------------


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _require_nonneg(name, value):
    if not _is_number(value) or value < 0:
        raise ConservationError(f"{name} must be a finite non-negative number")
    return float(value)


def _require_prob(name, value):
    if not _is_number(value) or value < 0.0 or value > 1.0:
        raise ConservationError(f"{name} must be in [0, 1]")
    return float(value)


@lru_cache(maxsize=8192)
def _parse_iso_date_cached(value):
    if not _ISO_DATE_RE.match(value):
        raise LaneError(f"invalid ISO date: {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise LaneError(f"invalid ISO date: {value!r}") from exc


def parse_iso_date(value):
    """Parse a date or strict YYYY-MM-DD string."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise LaneError(f"invalid ISO date: {value!r}")
    return _parse_iso_date_cached(value)


def parse_timestamp(value):
    """Parse a datetime or ISO datetime/date string for pre-game checks."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        text = value.strip().replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            parsed = parse_iso_date(text)
            return datetime(parsed.year, parsed.month, parsed.day)
    raise LaneError(f"invalid timestamp: {value!r}")


def validate_sport(sport):
    """Return the normalized core-six sport or reject any other sport."""
    if not isinstance(sport, str):
        raise NonCoreSportError("sport must be a string")
    normalized = sport.strip().upper()
    if normalized not in CORE_SPORTS:
        raise NonCoreSportError(
            f"sport {sport!r} is not a core-six sport (allowed: {', '.join(CORE_SPORTS)})"
        )
    return normalized


def validate_row_date(value):
    """Enforce the pre-holdout cutoff: strictly before 2026-12-28.

    Any date in the holdout window 2026-12-28..2027-02-25 is rejected, and any
    date at/after the cutoff is rejected because it cannot be used pre-holdout.
    """
    d = parse_iso_date(value)
    if d >= HOLDOUT_START:
        raise HoldoutLeakageError(
            f"date {d.isoformat()} is at/after pre-holdout cutoff {HOLDOUT_START.isoformat()}"
        )
    return d


def validate_synthetic_range(value):
    """Dataset date must be inside the declared synthetic span and pre-holdout."""
    d = validate_row_date(value)
    if d < PRE_HOLDOUT_START or d > SYNTHETIC_END:
        raise LaneError(
            f"date {d.isoformat()} outside synthetic span "
            f"{PRE_HOLDOUT_START.isoformat()}..{SYNTHETIC_END.isoformat()}"
        )
    return d


def validate_row(row, date_key="game_date", sport_key="sport"):
    """Validate sport and date on a row; returns normalized (sport, date)."""
    if not isinstance(row, dict):
        raise LaneError("row must be a dict")
    sport = validate_sport(row.get(sport_key))
    d = validate_row_date(row.get(date_key))
    return sport, d


def assert_no_future_leakage(rows, as_of_date, date_key="game_date"):
    """Raise FutureLeakageError if any row is dated at/after as_of_date."""
    as_of = parse_iso_date(as_of_date)
    for row in rows:
        d = validate_row_date(row.get(date_key))
        if d >= as_of:
            raise FutureLeakageError(
                f"row dated {d.isoformat()} is not strictly before target {as_of.isoformat()}"
            )
    return True


def strict_prior_rows(rows, as_of_date, date_key="game_date"):
    """Return only rows strictly before as_of_date; reject any later row.

    Same-day rows are excluded (never used), while any row after the target
    date raises FutureLeakageError so upstream off-by-one bugs fail loudly.
    """
    as_of = parse_iso_date(as_of_date)
    kept = []
    for row in rows:
        d = validate_row_date(row.get(date_key))
        if d > as_of:
            raise FutureLeakageError(
                f"future row dated {d.isoformat()} passed for target {as_of.isoformat()}"
            )
        if d < as_of:
            kept.append(row)
    return kept


# ---------------------------------------------------------------------------
# CLA-520: shot attempts = SOG + blocked + missed
# ---------------------------------------------------------------------------


def shot_attempt_conservation(sog, blocked, missed, attempts=None, tolerance=1e-9):
    """Verify attempts = SOG + blocked + missed and return conversion metrics."""
    sog = _require_nonneg("sog", sog)
    blocked = _require_nonneg("blocked", blocked)
    missed = _require_nonneg("missed", missed)
    total = sog + blocked + missed
    if attempts is not None:
        attempts = _require_nonneg("attempts", attempts)
        if abs(attempts - total) > tolerance:
            raise ConservationError(
                f"shot attempt conservation failed: attempts={attempts} != "
                f"sog({sog})+blocked({blocked})+missed({missed})={total}"
            )
        total = attempts
    conversion = 0.0 if total == 0 else sog / total
    return {
        "attempts": total,
        "sog": sog,
        "blocked": blocked,
        "missed": missed,
        "residual": 0.0,
        "conversion_rate": conversion,
    }


def shot_conversion_feature(
    history_rows,
    as_of_date,
    window=10,
    prior_rate=0.45,
    prior_strength=5.0,
    date_key="game_date",
):
    """Rolling empirical-Bayes shot conversion rate from strictly prior rows."""
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    prior.sort(key=lambda r: parse_iso_date(r.get(date_key)))
    if window is not None:
        prior = prior[-window:]
    raw_total = 0.0
    raw_sog = 0.0
    n_games = 0
    for row in prior:
        conv = shot_attempt_conservation(
            row["sog"], row["blocked"], row["missed"], attempts=row.get("attempts")
        )
        raw_total += conv["attempts"]
        raw_sog += conv["sog"]
        n_games += 1
    _require_nonneg("prior_rate", prior_rate)
    _require_nonneg("prior_strength", prior_strength)
    shrunk = (raw_sog + prior_strength * prior_rate) / (raw_total + prior_strength)
    raw_rate = 0.0 if raw_total == 0 else raw_sog / raw_total
    return {
        "conversion_rate": max(0.0, min(1.0, shrunk)),
        "raw_rate": raw_rate,
        "attempts": raw_total,
        "sog": raw_sog,
        "n_games": n_games,
        "prior_rate": prior_rate,
        "prior_strength": prior_strength,
    }


# ---------------------------------------------------------------------------
# CLA-521: opponent shot-blocking rate (rolling, empirical-Bayes shrinkage)
# ---------------------------------------------------------------------------


def opponent_block_rate_shrunk(blocks, attempts, prior_rate=0.30, prior_strength=20.0):
    """Empirical-Bayes blocked-shot rate with a prior pseudo-attempt count."""
    blocks = _require_nonneg("blocks", blocks)
    attempts = _require_nonneg("attempts", attempts)
    if blocks > attempts + 1e-9:
        raise ConservationError("blocks cannot exceed attempts")
    _require_prob("prior_rate", prior_rate)
    _require_nonneg("prior_strength", prior_strength)
    shrunk = (blocks + prior_strength * prior_rate) / (attempts + prior_strength)
    raw = 0.0 if attempts == 0 else blocks / attempts
    return {
        "shrunk_rate": max(0.0, min(1.0, shrunk)),
        "raw_rate": raw,
        "blocks": blocks,
        "attempts": attempts,
        "prior_rate": prior_rate,
        "prior_strength": prior_strength,
    }


def opponent_block_rate_rolling(
    history_rows,
    as_of_date,
    window=20,
    prior_rate=0.30,
    prior_strength=20.0,
    date_key="game_date",
):
    """Rolling opponent block rate over strictly prior games."""
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    prior.sort(key=lambda r: parse_iso_date(r.get(date_key)))
    if window is not None:
        prior = prior[-window:]
    blocks = 0.0
    attempts = 0.0
    for row in prior:
        blocks += _require_nonneg("blocked", row["blocked"])
        attempts += _require_nonneg("attempts", row["attempts"])
    out = opponent_block_rate_shrunk(blocks, attempts, prior_rate, prior_strength)
    out["n_games"] = len(prior)
    return out


# ---------------------------------------------------------------------------
# CLA-522: arena official-scorer SOG bias (paired residual + shrinkage)
# ---------------------------------------------------------------------------


def paired_arena_residual(home_residual, away_residual):
    """Pair home/away scorer residuals: paired = home_residual - away_residual."""
    h = float(home_residual)
    a = float(away_residual)
    if not (_is_number(h) and _is_number(a)):
        raise LaneError("arena residuals must be finite numbers")
    return h - a


def arena_scorer_bias(
    history_rows,
    arena_id,
    as_of_date,
    prior_strength=10.0,
    date_key="game_date",
    arena_key="arena_id",
    home_key="home_residual",
    away_key="away_residual",
):
    """Shrunk home-minus-away paired residual for one arena, strictly pre-target."""
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    residuals = []
    for row in prior:
        if row.get(arena_key) != arena_id:
            continue
        if home_key in row and away_key in row:
            residuals.append(paired_arena_residual(row[home_key], row[away_key]))
        elif "paired_residual" in row:
            residuals.append(float(row["paired_residual"]))
        else:
            raise LaneError("arena observation needs home/away or paired residual")
    _require_nonneg("prior_strength", prior_strength)
    n = len(residuals)
    total = float(sum(residuals))
    bias = total / (n + prior_strength) if (n + prior_strength) > 0 else 0.0
    return {
        "arena_id": arena_id,
        "bias": bias,
        "n_games": n,
        "total_paired_residual": total,
        "prior_strength": prior_strength,
        "raw_mean": (total / n) if n else 0.0,
    }


def apply_scorer_bias_adjustment(observed_sog, estimated_bias, scale=1.0):
    """Debias an observed SOG count by removing shrunk arena scorer bias."""
    obs = _require_nonneg("observed_sog", observed_sog)
    if not _is_number(estimated_bias) or not _is_number(scale):
        raise LaneError("bias and scale must be finite numbers")
    adjusted = max(0.0, obs - scale * estimated_bias)
    return {"observed_sog": obs, "adjusted_sog": adjusted, "bias_removed": obs - adjusted}


# ---------------------------------------------------------------------------
# CLA-523 / CLA-524: PP1 TOI share and projected unit changes
# ---------------------------------------------------------------------------


def pp1_toi_share(pp1_toi, total_pp_toi):
    """PP1 share bounded by total power-play time; rejects share > 1."""
    pp1 = _require_nonneg("pp1_toi", pp1_toi)
    total = _require_nonneg("total_pp_toi", total_pp_toi)
    if pp1 > total + 1e-9:
        raise ConservationError("pp1_toi cannot exceed total_pp_toi")
    share = 0.0 if total == 0 else min(1.0, pp1 / total)
    return {"pp1_toi": pp1, "total_pp_toi": total, "share": share}


def pp1_toi_share_rolling(
    history_rows,
    as_of_date,
    window=10,
    prior_share=0.55,
    shock_drop=0.5,
    date_key="game_date",
    pp1_key="pp1_toi",
    total_pp_key="total_pp_toi",
    toi_key="total_toi",
    injured_key="injured",
):
    """Rolling PP1 share with an injury-shock guard resetting stale history.

    A shock is an injured flag or a total-TOI drop below shock_drop times the
    prior segment mean. Shock rows are excluded and reset the segment so a
    one-game injury does not contaminate the rolling share.
    """
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    prior.sort(key=lambda r: parse_iso_date(r.get(date_key)))
    _require_prob("prior_share", prior_share)
    _require_prob("shock_drop", shock_drop)
    segment = []
    reference_toi = None
    shock_flag = False
    for row in prior:
        if row.get(injured_key, False):
            shock_flag = True
            segment = []
            continue
        toi = _require_nonneg("total_toi", row[toi_key])
        if toi <= 0:
            shock_flag = True
            segment = []
            continue
        if reference_toi is not None and toi < shock_drop * reference_toi:
            shock_flag = True
            segment = []
            continue
        segment.append(row)
        vals = [float(r[toi_key]) for r in segment]
        reference_toi = sum(vals) / len(vals)
    if window is not None:
        segment = segment[-window:]
    pp1_sum = 0.0
    total_sum = 0.0
    for row in segment:
        share_row = pp1_toi_share(row[pp1_key], row[total_pp_key])
        pp1_sum += share_row["pp1_toi"]
        total_sum += share_row["total_pp_toi"]
    if total_sum > 0:
        share = min(1.0, pp1_sum / total_sum)
    else:
        share = prior_share
    return {
        "share": share,
        "n_games": len(segment),
        "shock_guard_triggered": shock_flag,
        "prior_share": prior_share,
    }


def pp1_change_delta(projected_delta, confirmed, gate="confirmed"):
    """Apply a projected PP1-unit change only through the requested gate."""
    if not _is_number(projected_delta):
        raise LaneError("projected_delta must be finite")
    if gate not in ("confirmed", "projected"):
        raise LaneError("gate must be 'confirmed' or 'projected'")
    confirmed = bool(confirmed)
    if gate == "confirmed":
        applied = confirmed
        delta = float(projected_delta) if confirmed else 0.0
    else:
        applied = True
        delta = float(projected_delta)
    return {
        "delta": delta,
        "applied": applied,
        "confirmed": confirmed,
        "gate": gate,
    }


# ---------------------------------------------------------------------------
# CLA-525: team and player penalty-drawing rate
# ---------------------------------------------------------------------------


def penalty_drawing_rate(drawn, exposure, prior_rate=1.5, prior_strength=6.0):
    """Empirical-Bayes penalty-drawing rate per exposure unit."""
    drawn = _require_nonneg("drawn", drawn)
    exposure = _require_nonneg("exposure", exposure)
    _require_nonneg("prior_rate", prior_rate)
    _require_nonneg("prior_strength", prior_strength)
    rate = (drawn + prior_strength * prior_rate) / (exposure + prior_strength)
    raw = 0.0 if exposure == 0 else drawn / exposure
    return {
        "rate": rate,
        "raw_rate": raw,
        "drawn": drawn,
        "exposure": exposure,
        "prior_rate": prior_rate,
        "prior_strength": prior_strength,
    }


def penalty_draw_rate_rolling(
    history_rows,
    as_of_date,
    window=20,
    prior_rate=1.5,
    prior_strength=6.0,
    date_key="game_date",
    drawn_key="penalties_drawn",
    exposure_key="toi_minutes",
    exposure_divisor=60.0,
):
    """Rolling shrunk penalty-drawing rate (default per 60 minutes)."""
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    prior.sort(key=lambda r: parse_iso_date(r.get(date_key)))
    if window is not None:
        prior = prior[-window:]
    drawn = 0.0
    exposure = 0.0
    for row in prior:
        drawn += _require_nonneg(drawn_key, row[drawn_key])
        exposure += _require_nonneg(exposure_key, row[exposure_key])
    exposure = exposure / exposure_divisor if exposure_divisor else exposure
    out = penalty_drawing_rate(drawn, exposure, prior_rate, prior_strength)
    out["n_games"] = len(prior)
    return out


# ---------------------------------------------------------------------------
# CLA-526: penalty and power-play value adjustment
# ---------------------------------------------------------------------------


def pp_value_adjustment(
    base_goal_rate,
    base_sog_rate,
    pp1_share,
    penalty_draw_rate,
    reference_pp_share=0.55,
    reference_penalty_rate=1.5,
    goal_uplift_per_unit=0.12,
    sog_uplift_per_unit=0.10,
    max_multiplier=1.75,
):
    """Adjust goal/SOG rates for excess PP1 deployment and penalty drawing.

    Uplift is zero at or below reference levels and monotone in excess PP1
    share/penalty-draw rate above the reference; multipliers are capped.
    """
    base_goal_rate = _require_nonneg("base_goal_rate", base_goal_rate)
    base_sog_rate = _require_nonneg("base_sog_rate", base_sog_rate)
    pp1_share = _require_prob("pp1_share", pp1_share)
    penalty_draw_rate = _require_nonneg("penalty_draw_rate", penalty_draw_rate)
    _require_prob("reference_pp_share", reference_pp_share)
    _require_nonneg("reference_penalty_rate", reference_penalty_rate)
    _require_nonneg("goal_uplift_per_unit", goal_uplift_per_unit)
    _require_nonneg("sog_uplift_per_unit", sog_uplift_per_unit)
    if max_multiplier < 1.0:
        raise LaneError("max_multiplier must be >= 1")
    share_excess = max(0.0, pp1_share - reference_pp_share)
    if reference_penalty_rate > 0:
        penalty_rel = max(0.0, (penalty_draw_rate - reference_penalty_rate) / reference_penalty_rate)
    else:
        penalty_rel = max(0.0, penalty_draw_rate)
    units = share_excess * (1.0 + 0.5 * penalty_rel)
    goal_mult = min(max_multiplier, 1.0 + goal_uplift_per_unit * units)
    sog_mult = min(max_multiplier, 1.0 + sog_uplift_per_unit * units)
    adj_goal = base_goal_rate * goal_mult
    adj_sog = base_sog_rate * sog_mult
    return {
        "uplift_units": units,
        "goal_multiplier": goal_mult,
        "sog_multiplier": sog_mult,
        "adjusted_goal_rate": adj_goal,
        "adjusted_sog_rate": adj_sog,
        "goal_uplift": adj_goal - base_goal_rate,
        "sog_uplift": adj_sog - base_sog_rate,
    }


# ---------------------------------------------------------------------------
# CLA-527: referee whistle rate (crew shrinkage, pre-game assignment only)
# ---------------------------------------------------------------------------


def referee_whistle_rate(
    history_rows,
    crew_id,
    as_of_date,
    assignment_time,
    game_time,
    prior_rate=5.0,
    prior_strength=10.0,
    date_key="game_date",
    crew_key="ref_crew",
    penalty_key="penalties_called",
):
    """Crew-level shrunk whistle rate using only pre-game crew assignment."""
    assign_ts = parse_timestamp(assignment_time)
    game_ts = parse_timestamp(game_time)
    if assign_ts >= game_ts:
        raise RefereeAssignmentError("referee assignment must be strictly before game time")
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    crew_rows = [r for r in prior if r.get(crew_key) == crew_id]
    penalties = 0.0
    for row in crew_rows:
        penalties += _require_nonneg(penalty_key, row[penalty_key])
    n_games = len(crew_rows)
    _require_nonneg("prior_rate", prior_rate)
    _require_nonneg("prior_strength", prior_strength)
    rate = (penalties + prior_strength * prior_rate) / (n_games + prior_strength)
    return {
        "crew_id": crew_id,
        "whistle_rate": rate,
        "penalties": penalties,
        "n_games": n_games,
        "prior_rate": prior_rate,
        "prior_strength": prior_strength,
    }


# ---------------------------------------------------------------------------
# CLA-528: offensive-zone start conservation (oz + nz + dz = 1.0)
# ---------------------------------------------------------------------------


def zone_start_shares(oz, nz, dz, tolerance=1e-9):
    """Validate zone-start shares sum to 1.0 (oz + nz + dz = 1.0)."""
    oz = _require_nonneg("oz", oz)
    nz = _require_nonneg("nz", nz)
    dz = _require_nonneg("dz", dz)
    total = oz + nz + dz
    if abs(total - 1.0) > tolerance:
        raise ConservationError(f"zone start conservation failed: sum={total} != 1.0")
    return {"oz_share": oz, "nz_share": nz, "dz_share": dz, "sum": total}


def zone_start_shares_from_counts(oz_starts, nz_starts, dz_starts, tolerance=1e-9):
    """Convert non-negative zone-start counts to shares and verify conservation."""
    oz = _require_nonneg("oz_starts", oz_starts)
    nz = _require_nonneg("nz_starts", nz_starts)
    dz = _require_nonneg("dz_starts", dz_starts)
    total = oz + nz + dz
    if total <= 0:
        raise ConservationError("zone start total must be positive")
    shares = zone_start_shares(oz / total, nz / total, dz / total, tolerance=tolerance)
    shares.update({"oz_starts": oz, "nz_starts": nz, "dz_starts": dz, "total_starts": total})
    return shares


# ---------------------------------------------------------------------------
# CLA-529: empty-net TOI share and late pull-timing tail
# ---------------------------------------------------------------------------


def empty_net_features(en_toi, total_toi, late_en_toi, late_total_toi, tolerance=1e-9):
    """Empty-net TOI shares with conservation bounds and pull-timing tail."""
    en = _require_nonneg("en_toi", en_toi)
    total = _require_nonneg("total_toi", total_toi)
    late_en = _require_nonneg("late_en_toi", late_en_toi)
    late_total = _require_nonneg("late_total_toi", late_total_toi)
    if total <= 0:
        raise ConservationError("total_toi must be positive")
    if late_total <= 0:
        raise ConservationError("late_total_toi must be positive")
    if en > total + tolerance:
        raise ConservationError("en_toi cannot exceed total_toi")
    if late_en > en + tolerance:
        raise ConservationError("late_en_toi cannot exceed en_toi")
    if late_en > late_total + tolerance:
        raise ConservationError("late_en_toi cannot exceed late_total_toi")
    if late_total > total + tolerance:
        raise ConservationError("late_total_toi cannot exceed total_toi")
    en_share = min(1.0, en / total)
    late_en_share = min(1.0, late_en / late_total)
    pull_timing_tail = 0.0 if en == 0 else min(1.0, late_en / en)
    return {
        "en_share": en_share,
        "late_en_share": late_en_share,
        "pull_timing_tail": pull_timing_tail,
    }


# ---------------------------------------------------------------------------
# CLA-530: foul drawing vs opponent foul rate (bonus/FT-attempt uplift)
# ---------------------------------------------------------------------------


def poisson_cdf(k, lam):
    """Poisson CDF P(X <= k) using only math stdlib."""
    if k < 0:
        return 0.0
    if lam < 0 or not _is_number(lam):
        raise LaneError("lambda must be non-negative and finite")
    if lam == 0:
        return 1.0
    term = math.exp(-lam)
    total = term
    for i in range(1, int(k) + 1):
        term *= lam / i
        total += term
    return max(0.0, min(1.0, total))


def probability_reach_bonus(opp_foul_rate, threshold=7, half_fraction=0.35):
    """P(Poisson(half_fraction * opp_foul_rate) >= threshold)."""
    rate = _require_nonneg("opp_foul_rate", opp_foul_rate)
    _require_prob("half_fraction", half_fraction)
    if not _is_number(threshold) or threshold < 0:
        raise LaneError("threshold must be non-negative")
    lam = rate * half_fraction
    if threshold <= 0:
        return 1.0
    p_below = poisson_cdf(threshold - 1, lam)
    return max(0.0, min(1.0, 1.0 - p_below))


def foul_bonus_ft_uplift(
    team_fta_rate,
    team_fouls_drawn_rate,
    opp_foul_rate,
    bonus_threshold=7,
    half_fraction=0.35,
    ft_uplift_per_bonus=0.35,
):
    """Expected FT-attempt uplift from reaching the bonus in a half."""
    team_fta = _require_nonneg("team_fta_rate", team_fta_rate)
    drawn = _require_nonneg("team_fouls_drawn_rate", team_fouls_drawn_rate)
    opp = _require_nonneg("opp_foul_rate", opp_foul_rate)
    _require_prob("half_fraction", half_fraction)
    _require_nonneg("ft_uplift_per_bonus", ft_uplift_per_bonus)
    effective_rate = 0.5 * opp + 0.5 * drawn
    bonus_prob = probability_reach_bonus(effective_rate, bonus_threshold, half_fraction)
    uplift = team_fta * bonus_prob * ft_uplift_per_bonus
    return {
        "effective_foul_rate": effective_rate,
        "bonus_probability": bonus_prob,
        "ft_uplift": uplift,
        "adjusted_fta_rate": team_fta + uplift,
    }


# ---------------------------------------------------------------------------
# CLA-531: bench depth and rotation continuity index
# ---------------------------------------------------------------------------


def _minute_shares(minutes_by_player, label="minutes"):
    if not isinstance(minutes_by_player, dict):
        raise LaneError(f"{label} must be a player->minutes dict")
    cleaned = {}
    total = 0.0
    for player, minutes in minutes_by_player.items():
        m = _require_nonneg(f"{label}[{player}]", minutes)
        if m > 0:
            cleaned[player] = m
            total += m
    if total <= 0:
        return {}, 0.0
    return {p: m / total for p, m in cleaned.items()}, total


def rotation_continuity(prev_minutes, curr_minutes):
    """Continuity between consecutive/projected rotations via share cosine and overlap."""
    prev_shares, prev_total = _minute_shares(prev_minutes, "prev_minutes")
    curr_shares, curr_total = _minute_shares(curr_minutes, "curr_minutes")
    if prev_total <= 0 or curr_total <= 0:
        return {"continuity": 0.0, "overlap": 0.0, "cosine": 0.0}
    players = set(prev_shares) | set(curr_shares)
    dot = sum(prev_shares.get(p, 0.0) * curr_shares.get(p, 0.0) for p in players)
    norm_prev = math.sqrt(sum(v * v for v in prev_shares.values()))
    norm_curr = math.sqrt(sum(v * v for v in curr_shares.values()))
    cosine = 0.0 if norm_prev == 0 or norm_curr == 0 else dot / (norm_prev * norm_curr)
    overlap = sum(min(prev_shares.get(p, 0.0), curr_shares.get(p, 0.0)) for p in players)
    return {
        "continuity": max(0.0, min(1.0, cosine)),
        "overlap": max(0.0, min(1.0, overlap)),
        "cosine": max(0.0, min(1.0, cosine)),
    }


def bench_depth_index(minutes_by_player, bench_players=None):
    """Effective number of contributors (exp Shannon entropy) and bench share."""
    shares, total = _minute_shares(minutes_by_player, "minutes")
    if total <= 0:
        return {"effective_depth": 0.0, "bench_share": 0.0, "entropy": 0.0}
    entropy = -sum(p * math.log(p) for p in shares.values() if p > 0)
    effective_depth = math.exp(entropy)
    if bench_players is None:
        bench_share = 1.0
    else:
        bench_set = set(bench_players)
        bench_share = sum(shares.get(p, 0.0) for p in bench_set)
    return {
        "effective_depth": effective_depth,
        "bench_share": max(0.0, min(1.0, bench_share)),
        "entropy": entropy,
    }


def bench_depth_continuity_index(
    prev_minutes, curr_minutes, bench_players=None, max_rotation_size=9
):
    """Composite CLA-531 feature in [0,1]: half continuity, half normalized depth."""
    cont = rotation_continuity(prev_minutes, curr_minutes)
    depth = bench_depth_index(curr_minutes, bench_players)
    depth_norm = min(1.0, depth["effective_depth"] / max(1, max_rotation_size))
    composite = 0.5 * cont["continuity"] + 0.5 * depth_norm
    return {
        "index": max(0.0, min(1.0, composite)),
        "continuity": cont["continuity"],
        "overlap": cont["overlap"],
        "effective_depth": depth["effective_depth"],
        "bench_share": depth["bench_share"],
    }


# ---------------------------------------------------------------------------
# CLA-532: bench-depth minutes stability (variance/blowout-risk penalty)
# ---------------------------------------------------------------------------


def bench_minutes_stability_rolling(
    history_rows,
    as_of_date,
    team_id=None,
    team_key="team_id",
    window=10,
    blowout_margin_threshold=15.0,
    date_key="game_date",
    bench_key="bench_minutes",
    margin_key="score_margin",
):
    """Rolling variance/stability and blowout-risk penalty for bench minutes."""
    prior = strict_prior_rows(history_rows, as_of_date, date_key)
    if team_id is not None:
        prior = [r for r in prior if r.get(team_key) == team_id]
    prior.sort(key=lambda r: parse_iso_date(r.get(date_key)))
    if window is not None:
        prior = prior[-window:]
    values = [_require_nonneg(bench_key, r[bench_key]) for r in prior]
    margins = [abs(float(r.get(margin_key, 0.0))) for r in prior]
    n = len(values)
    if n == 0:
        return {
            "n_games": 0,
            "mean": 0.0,
            "variance": 0.0,
            "std": 0.0,
            "cv": 0.0,
            "stability": 1.0,
            "blowout_rate": 0.0,
            "blowout_risk_penalty": 0.0,
        }
    mean = sum(values) / n
    variance = sum((v - mean) ** 2 for v in values) / n
    std = math.sqrt(variance)
    cv = 0.0 if mean == 0 else std / mean
    blowout_rate = sum(1 for m in margins if m >= blowout_margin_threshold) / n
    stability = math.exp(-cv)
    penalty = min(1.0, cv / (1.0 + cv) + 0.5 * blowout_rate)
    return {
        "n_games": n,
        "mean": mean,
        "variance": variance,
        "std": std,
        "cv": cv,
        "stability": stability,
        "blowout_rate": blowout_rate,
        "blowout_risk_penalty": penalty,
    }


# ---------------------------------------------------------------------------
# CLA-533: tempo suppression and pace-control interaction
# ---------------------------------------------------------------------------


def tempo_suppression_interaction(
    team_pace, opp_pace, league_avg_pace, suppression_strength=0.15, max_suppression=0.5
):
    """Symmetric harmonic-like pace interaction with below-average suppression."""
    team = _require_nonneg("team_pace", team_pace)
    opp = _require_nonneg("opp_pace", opp_pace)
    league = _require_nonneg("league_avg_pace", league_avg_pace)
    if team <= 0 or opp <= 0 or league <= 0:
        raise LaneError("paces must be positive")
    _require_prob("suppression_strength", suppression_strength)
    _require_prob("max_suppression", max_suppression)
    geometric = math.sqrt(team * opp)
    below_gap = max(0.0, (league - geometric) / league)
    suppression = min(max_suppression, suppression_strength * below_gap)
    expected = geometric * (1.0 - suppression)
    return {
        "geometric_pace": geometric,
        "suppression": suppression,
        "expected_pace": expected,
        "pace_gap": abs(team - opp),
    }


# ---------------------------------------------------------------------------
# CLA-534: possession length and transition frequency (shot-clock shift)
# ---------------------------------------------------------------------------

_SHOT_CLOCK_LABELS = ("0_6", "7_12", "13_18", "19_24")
_SHOT_CLOCK_MIDPOINTS = (3.0, 9.5, 15.5, 21.5)


def possession_length_features(
    bucket_counts,
    baseline_shares=None,
    labels=_SHOT_CLOCK_LABELS,
    midpoints=_SHOT_CLOCK_MIDPOINTS,
    tolerance=1e-9,
):
    """Shot-clock bucket shares, mean length, transition freq and shift vs baseline."""
    labels = tuple(labels)
    if len(labels) != len(midpoints):
        raise LaneError("labels and midpoints length mismatch")
    if isinstance(bucket_counts, dict):
        counts = [bucket_counts.get(label, 0.0) for label in labels]
        unknown = set(bucket_counts) - set(labels)
        if unknown:
            raise LaneError(f"unknown shot-clock buckets: {sorted(unknown)}")
    else:
        counts = list(bucket_counts)
    if len(counts) != len(labels):
        raise LaneError("bucket_counts must match bucket labels")
    counts = [_require_nonneg(label, c) for label, c in zip(labels, counts)]
    total = sum(counts)
    if total <= 0:
        raise ConservationError("possession bucket total must be positive")
    shares = [c / total for c in counts]
    share_sum = sum(shares)
    if abs(share_sum - 1.0) > tolerance:
        raise ConservationError("possession shares do not conserve to 1.0")
    entropy = -sum(p * math.log(p) for p in shares if p > 0)
    mean_length = sum(p * m for p, m in zip(shares, midpoints))
    out = {
        "total": total,
        "counts": dict(zip(labels, counts)),
        "shares": dict(zip(labels, shares)),
        "share_sum": share_sum,
        "mean_length": mean_length,
        "transition_frequency": shares[0],
        "entropy": entropy,
    }
    if baseline_shares is not None:
        if isinstance(baseline_shares, dict):
            base = [float(baseline_shares.get(label, 0.0)) for label in labels]
        else:
            base = [float(x) for x in baseline_shares]
        if len(base) != len(labels):
            raise LaneError("baseline_shares must match bucket labels")
        if any((not _is_number(b) or b < 0) for b in base):
            raise ConservationError("baseline_shares must be non-negative")
        bsum = sum(base)
        if abs(bsum - 1.0) > tolerance:
            raise ConservationError("baseline_shares must sum to 1.0")
        tv = 0.5 * sum(abs(p - b) for p, b in zip(shares, base))
        kl = 0.0
        for p, b in zip(shares, base):
            if p > 0 and b > 0:
                kl += p * math.log(p / b)
        out["tv_shift"] = max(0.0, min(1.0, tv))
        out["kl_shift"] = kl
    return out


# ---------------------------------------------------------------------------
# Kalshi combo guards: Protected Picks, *PROT on YES player props, dollar-only
# ---------------------------------------------------------------------------


def validate_kalshi_stake(stake):
    """Enforce dollar-only stakes (reject contracts/shares/units/percent)."""
    allowed_units = {"usd", "dollar", "dollars", "$"}
    rejected = {"contract", "contracts", "share", "shares", "unit", "units", "percent", "pct", "%"}
    if isinstance(stake, bool):
        raise ComboRuleError("stake must be a dollar amount")
    if _is_number(stake):
        if stake <= 0:
            raise ComboRuleError("stake must be positive dollars")
        return {"amount": float(stake), "currency": "USD"}
    if not isinstance(stake, dict):
        raise ComboRuleError("stake must be numeric dollars or a dollar-denominated mapping")
    for forbidden in ("contracts", "shares", "units", "percent"):
        if forbidden in stake:
            raise ComboRuleError(f"non-dollar stake field {forbidden!r} is forbidden")
    amount = stake.get("amount")
    if not _is_number(amount) or amount <= 0:
        raise ComboRuleError("stake amount must be finite and positive")
    unit = stake.get("currency", stake.get("unit", stake.get("stake_unit")))
    if not isinstance(unit, str):
        raise ComboRuleError("stake currency/unit must be explicitly dollar-denominated")
    unit_norm = unit.strip().lower()
    if unit_norm in rejected or unit_norm not in allowed_units:
        raise ComboRuleError(f"dollar-only stake required; got unit {unit!r}")
    return {"amount": float(amount), "currency": "USD"}


def validate_kalshi_combo(legs, protected_picks_enabled, stake):
    """Enforce Kalshi combo rules for a slip and return normalized metadata."""
    if not protected_picks_enabled:
        raise ComboRuleError("Protected Picks must be enabled for Kalshi combos")
    if not isinstance(legs, (list, tuple)) or not legs:
        raise ComboRuleError("combo must contain at least one leg")
    normalized_stake = validate_kalshi_stake(stake)
    checked = []
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            raise ComboRuleError("each leg must be a dict")
        side = str(leg.get("side", "")).strip().upper()
        if side not in ("YES", "NO"):
            raise ComboRuleError(f"leg {idx} side must be YES or NO")
        market_type = str(
            leg.get("market_type", "player_prop" if leg.get("is_player_prop") else "team")
        ).strip().lower()
        is_player_prop = market_type in (
            "player_prop",
            "player",
            "player_props",
            "yes_player_prop",
        ) or bool(leg.get("is_player_prop"))
        ticker = str(leg.get("ticker", ""))
        prot_marked = "*PROT" in ticker.upper() or bool(leg.get("prot"))
        if is_player_prop and side == "YES" and not prot_marked:
            raise ComboRuleError(
                f"leg {idx} YES player prop requires *PROT marker (ticker or prot flag)"
            )
        checked.append(
            {
                "index": idx,
                "side": side,
                "is_player_prop": is_player_prop,
                "prot_required": is_player_prop and side == "YES",
                "prot_marked": prot_marked,
            }
        )
    return {
        "valid": True,
        "n_legs": len(checked),
        "protected_picks_enabled": True,
        "stake": normalized_stake,
        "stake_dollar_only": True,
        "legs": checked,
    }


# ---------------------------------------------------------------------------
# Dabble 16-leg independence flags
# ---------------------------------------------------------------------------


def validate_dabble_16(legs, max_legs=16):
    """Validate Dabble leg limit and 16-leg independence flags.

    Above max_legs is rejected. At exactly max_legs every leg must carry an
    explicit true independence flag and all event_ids must be distinct. For
    smaller slips correlated_event_flags are still reported.
    """
    if not isinstance(legs, (list, tuple)) or not legs:
        raise DabbleRuleError("slip must contain at least one leg")
    if len(legs) > max_legs:
        raise DabbleRuleError(f"Dabble slip has {len(legs)} legs; max is {max_legs}")
    seen_events = {}
    flags = []
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            raise DabbleRuleError("each leg must be a dict")
        event_id = leg.get("event_id")
        if event_id is None:
            raise DabbleRuleError(f"leg {idx} missing event_id")
        flag_value = leg.get("independence_flag", leg.get("independent"))
        explicit_flag = isinstance(flag_value, bool)
        correlated_with = list(seen_events.get(event_id, []))
        seen_events.setdefault(event_id, []).append(idx)
        independent = bool(flag_value) if explicit_flag else False
        if correlated_with:
            independent = False
        flags.append(
            {
                "index": idx,
                "event_id": event_id,
                "explicit_flag": explicit_flag,
                "flag": bool(flag_value) if explicit_flag else False,
                "correlated_with": correlated_with,
                "independent": independent,
            }
        )
    all_independent = all(f["independent"] for f in flags)
    if len(legs) == max_legs:
        missing = [f["index"] for f in flags if not f["explicit_flag"]]
        if missing:
            raise DabbleRuleError(f"16-leg Dabble slip missing independence flags at legs {missing}")
        if not all_independent:
            raise DabbleRuleError("16-leg Dabble slip contains non-independent/correlated legs")
    return {
        "valid": True,
        "n_legs": len(legs),
        "max_legs": max_legs,
        "at_max_legs": len(legs) == max_legs,
        "all_independent": all_independent,
        "flags": flags,
    }
