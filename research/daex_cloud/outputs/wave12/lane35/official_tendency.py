"""Synthetic MLB called-strike tendency and core-6 official analogs (CLA-589).

Research only. Every rate, share, and hit-probability shift is synthetic.
This module does not place bets and does not claim a real out-of-sample edge.

The MLB plate umpire stays a logged shadow feature. A fully unpriced 0.30-run
effect is mapped to half a point (0.005) on a 95.5% tail, which is below the
0.01 filter floor. Core-6 analogs share the same shrinkage object and the same
shadow role. filter_unlocked stays false until the preregistered holdout gate.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

SCHEMA = "daex.shadow.official_tendency.v1"
EASTERN = ZoneInfo("America/New_York")

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")

SYNTHETIC_LAST_ELIGIBLE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

FILTER_FLOOR = 0.01
LOW_HISTORY_TRIALS = 80
EXPOSURE_CAP_USD = 50.0
FULL_MOVE_RATE_GAP = 0.05
DABBLE_LEGS = 16
PROT_MARKER = "*PROT"

# Hypothesized MLB zone composition (heart, shadow, chase, waste).
MLB_ZONES = ("heart", "shadow", "chase", "waste")
MLB_ZONE_PRIORS = (0.28, 0.36, 0.24, 0.12)
ZONE_KAPPA = 200

# Hypothesized called-strike prior. +0.04 shrunk CS delta maps to -0.30 runs.
CS_PRIOR = 0.47
CS_KAPPA = 250
RUNS_PER_CS_DELTA = 7.5
RUN_CAP = 0.30
TAIL_HIT_PER_FULL_CAP = 0.005
K_PER_CS_DELTA = 3.75
K_CAP = 0.15

# Quote used only inside the synthetic walk-forward lattice. Not a market.
WALK_FORWARD_QUOTE = 0.955
WALK_FORWARD_START = date(2026, 12, 1)

SPORT_SPECS = (
    {
        "sport": "NBA",
        "official_unit": "officiating_crew",
        "marginal_event": "rim_attack",
        "strict_outcome": "shooting_foul",
        "prior": 0.185,
        "kappa": 800,
        "ceiling": 0.008,
        "hard_never_veto": False,
        "legs": ("player_points", "free_throws", "team_total"),
        "excluded_events": (),
        "not_primary_event": "roughing_is_not_an_nba_event",
        "example_k": 20,
        "example_n": 40,
    },
    {
        "sport": "NFL",
        "official_unit": "officiating_crew",
        "marginal_event": "borderline_contact",
        "strict_outcome": "dpi_or_holding",
        "prior": 0.11,
        "kappa": 400,
        "ceiling": 0.007,
        "hard_never_veto": False,
        "legs": ("pass_yards", "team_total"),
        "excluded_events": (),
        "not_primary_event": "roughing",
        "example_k": 8,
        "example_n": 40,
    },
    {
        "sport": "NHL",
        "official_unit": "referee_pair",
        "marginal_event": "marginal_stick_or_holding",
        "strict_outcome": "minor_penalty",
        "prior": 0.22,
        "kappa": 500,
        "ceiling": 0.006,
        "hard_never_veto": False,
        "legs": ("power_play_points", "goalie_saves_against", "team_total"),
        "excluded_events": (),
        "not_primary_event": "",
        "example_k": 15,
        "example_n": 50,
    },
    {
        "sport": "NCAAB",
        "official_unit": "officiating_crew",
        "marginal_event": "block_charge",
        "strict_outcome": "offensive_charge",
        "prior": 0.46,
        "kappa": 900,
        "ceiling": 0.007,
        "hard_never_veto": False,
        "legs": ("player_points", "team_total"),
        "excluded_events": (),
        "not_primary_event": "nba_shooting_foul",
        "example_k": 30,
        "example_n": 60,
    },
    {
        "sport": "NCAAF",
        "official_unit": "officiating_crew",
        "marginal_event": "borderline_contact",
        "strict_outcome": "dpi_or_holding",
        "prior": 0.10,
        "kappa": 500,
        "ceiling": 0.006,
        "hard_never_veto": False,
        "legs": ("pass_yards", "team_total"),
        "excluded_events": ("targeting",),
        "not_primary_event": "targeting",
        "example_k": 6,
        "example_n": 40,
    },
    {
        "sport": "MLB",
        "official_unit": "plate_umpire",
        "marginal_event": "shadow_zone_taken_pitch",
        "strict_outcome": "called_strike",
        "prior": CS_PRIOR,
        "kappa": CS_KAPPA,
        "ceiling": TAIL_HIT_PER_FULL_CAP,
        "hard_never_veto": True,
        "legs": ("pitcher_strikeouts", "game_total_runs_under"),
        "excluded_events": (),
        "not_primary_event": "",
        "example_k": 8,
        "example_n": 10,
    },
)

_SPEC_BY_SPORT = {spec["sport"]: spec for spec in SPORT_SPECS}


def dump_json(obj):
    """Serialize with stable spacing. allow_nan rejects non-finite metrics."""
    return json.dumps(obj, indent=2, allow_nan=False) + "\n"


def normalize_sport(name):
    """Return the canonical core-6 code or raise ValueError."""
    if not isinstance(name, str):
        raise ValueError("sport must be a string")
    key = name.strip().upper()
    if key not in _SPEC_BY_SPORT:
        raise ValueError("non-core sport: %s" % name)
    return key


def parse_pit(value):
    """Parse a point-in-time value into America/New_York.

    Date-only strings and date objects are midnight Eastern. A trailing Z is
    UTC. Naive datetimes are Eastern. Invalid text raises ValueError.
    """
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime(value.year, value.month, value.day)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("empty point-in-time")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        if len(text) == 10 and text[4] == "-" and text[7] == "-":
            dt = datetime.fromisoformat(text)
        else:
            dt = datetime.fromisoformat(text)
    else:
        raise ValueError("point-in-time must be a date, datetime, or string")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=EASTERN)
    return dt.astimezone(EASTERN)


def window_status(value):
    """Classify the Eastern calendar date of a point-in-time.

    ok: through 2026-12-26.
    after_synthetic_cutoff: 2026-12-27 only.
    holdout_window: 2026-12-28 through 2027-02-25 inclusive.
    not_pre_holdout: after 2027-02-25.
    """
    local = parse_pit(value)
    day = local.date()
    if day <= SYNTHETIC_LAST_ELIGIBLE:
        return "ok"
    if day < HOLDOUT_START:
        return "after_synthetic_cutoff"
    if day <= HOLDOUT_END:
        return "holdout_window"
    return "not_pre_holdout"


def shrink_rate(successes, trials, prior, kappa):
    """Shrink a binomial rate toward prior with kappa pseudo-counts.

    n = 0 returns the prior. The result is rounded to 6 decimals.
    """
    if isinstance(successes, bool) or isinstance(trials, bool):
        raise ValueError("counts must be integers")
    if not isinstance(successes, int) or not isinstance(trials, int):
        raise ValueError("counts must be integers")
    if trials < 0 or successes < 0 or successes > trials:
        raise ValueError("invalid success/trial counts")
    if kappa <= 0:
        raise ValueError("kappa must be positive")
    if trials == 0:
        return round(float(prior), 6)
    value = (successes + float(prior) * float(kappa)) / (trials + float(kappa))
    return round(value, 6)


def shrunk_shares(counts, priors, kappa=ZONE_KAPPA):
    """Dirichlet-style shares. Rounded shares sum to 1.0.

    The residual after 6-decimal rounding is placed on the last component.
    """
    if len(counts) != len(priors) or not counts:
        raise ValueError("counts and priors must be the same non-empty length")
    if kappa <= 0:
        raise ValueError("kappa must be positive")
    total = 0
    for count in counts:
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("counts must be non-negative integers")
        total += count
    raw = [
        (count + float(prior) * float(kappa)) / (total + float(kappa))
        for count, prior in zip(counts, priors)
    ]
    micros = [int(round(value * 1_000_000)) for value in raw]
    micros[-1] += 1_000_000 - sum(micros)
    return [micro / 1_000_000 for micro in micros]


def _clip(value, lo, hi):
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


def map_mlb_effect(cs_delta):
    """Map a shrunk called-strike delta into synthetic run and hit shifts.

    A positive called-strike delta lowers expected runs and raises the hit
    probability of an UNDER total, and it raises expected strikeouts. Both
    hit-probability shifts clip at ±0.005 (half a point at a ±0.30 run cap).
    """
    cs_delta = float(cs_delta)
    run_shift = _clip(-cs_delta * RUNS_PER_CS_DELTA, -RUN_CAP, RUN_CAP)
    under = _clip(-run_shift / RUN_CAP * TAIL_HIT_PER_FULL_CAP, -TAIL_HIT_PER_FULL_CAP, TAIL_HIT_PER_FULL_CAP)
    k_shift = _clip(cs_delta * K_PER_CS_DELTA, -K_CAP, K_CAP)
    k_hit = _clip(k_shift / K_CAP * TAIL_HIT_PER_FULL_CAP, -TAIL_HIT_PER_FULL_CAP, TAIL_HIT_PER_FULL_CAP)
    return {
        "synthetic": True,
        "cs_delta": round(cs_delta, 6),
        "run_shift": round(run_shift, 6),
        "delta_hit_under_total": round(under, 6),
        "k_shift": round(k_shift, 6),
        "delta_hit_pitcher_k": round(k_hit, 6),
        "delta_hit": round(under, 6),
        "ceiling": TAIL_HIT_PER_FULL_CAP,
    }


def map_analog_effect(rate_delta, ceiling, full_move_rate_gap=FULL_MOVE_RATE_GAP):
    """Scale a shrunk rate gap into a hit-prob shift and clip at the ceiling.

    A rate gap of full_move_rate_gap (hypothesized 0.05) is a full ceiling move.
    """
    ceiling = float(ceiling)
    if ceiling <= 0 or ceiling >= FILTER_FLOOR:
        raise ValueError("analog ceiling must sit strictly below the filter floor")
    raw = float(rate_delta) * (ceiling / float(full_move_rate_gap))
    return round(_clip(raw, -ceiling, ceiling), 6)


def classify_feature(delta_hit, filter_unlocked, hard_never_veto, floor=FILTER_FLOOR):
    """Return candidate_filter only if every lock is open.

    The builder keeps filter_unlocked false, and MLB also sets hard_never_veto.
    """
    magnitude = abs(float(delta_hit))
    if magnitude >= float(floor) and filter_unlocked is True and hard_never_veto is not True:
        return "candidate_filter"
    return "shadow_diagnostic"


def _canonical_as_of(value):
    return parse_pit(value).isoformat(timespec="seconds")


def _empty_audit():
    return {
        "rows_seen": 0,
        "accepted_trials": 0,
        "strict_calls": 0,
        "composition_pitches": 0,
        "other_official": 0,
        "rejected": {},
    }


def _bump(audit, reason):
    rejected = audit["rejected"]
    rejected[reason] = rejected.get(reason, 0) + 1


def _rejected_feature(sport, official_id, as_of, reason):
    spec = _SPEC_BY_SPORT[sport]
    return {
        "schema": SCHEMA,
        "research_only": True,
        "place_bets": False,
        "synthetic": True,
        "metric_label": "synthetic",
        "claim": "no_real_out_of_sample_edge",
        "sport": sport,
        "official_id": official_id if isinstance(official_id, str) and official_id.strip() else None,
        "as_of": as_of,
        "accepted": False,
        "reason": reason,
        "veto": False,
        "role": "shadow_diagnostic",
        "filter_candidate": False,
        "filter_unlocked": False,
        "hard_never_veto": spec["hard_never_veto"],
        "low_history": None,
        "trials": None,
        "strict_calls": None,
        "n_eff": None,
        "prior": spec["prior"],
        "kappa": spec["kappa"],
        "shrunk_rate": None,
        "rate_delta": None,
        "delta_hit": None,
        "ceiling": spec["ceiling"],
        "official_unit": spec["official_unit"],
        "marginal_event": spec["marginal_event"],
        "strict_outcome": spec["strict_outcome"],
        "legs": list(spec["legs"]),
        "effect": None,
        "zone_composition": None,
        "audit": _empty_audit(),
    }


def _official_assigned(official_id):
    return isinstance(official_id, str) and official_id.strip() != ""


def _row_time_reject(row, as_of_dt):
    """Return a rejection reason, or None when the row is inside the window.

    Calendar status is applied before the strict as-of cut so a holdout or
    post-cutoff timestamp keeps its own reason when the decision time is earlier.
    """
    try:
        row_dt = parse_pit(row.get("ts"))
    except (ValueError, TypeError, AttributeError):
        return "bad_timestamp"
    status = window_status(row_dt)
    if status != "ok":
        return status
    if row_dt >= as_of_dt:
        return "not_strictly_before_as_of"
    return None


def _finish_feature(sport, official_id, as_of, successes, trials, audit, effect, zone_composition):
    spec = _SPEC_BY_SPORT[sport]
    prior = spec["prior"]
    kappa = spec["kappa"]
    shrunk = shrink_rate(successes, trials, prior, kappa)
    rate_delta = round(shrunk - prior, 6)
    if sport == "MLB":
        effect = map_mlb_effect(rate_delta)
        delta_hit = effect["delta_hit"]
    else:
        delta_hit = map_analog_effect(rate_delta, spec["ceiling"])
        effect = {
            "synthetic": True,
            "rate_delta": rate_delta,
            "delta_hit": delta_hit,
            "ceiling": spec["ceiling"],
            "full_move_rate_gap": FULL_MOVE_RATE_GAP,
        }
    role = classify_feature(
        delta_hit,
        filter_unlocked=False,
        hard_never_veto=spec["hard_never_veto"],
    )
    audit["accepted_trials"] = trials
    audit["strict_calls"] = successes
    return {
        "schema": SCHEMA,
        "research_only": True,
        "place_bets": False,
        "synthetic": True,
        "metric_label": "synthetic",
        "claim": "no_real_out_of_sample_edge",
        "sport": sport,
        "official_id": official_id,
        "as_of": as_of,
        "accepted": True,
        "reason": None,
        "veto": False,
        "role": role,
        "filter_candidate": role == "candidate_filter",
        "filter_unlocked": False,
        "hard_never_veto": spec["hard_never_veto"],
        "low_history": trials < LOW_HISTORY_TRIALS,
        "trials": trials,
        "strict_calls": successes,
        "n_eff": trials,
        "prior": prior,
        "kappa": kappa,
        "shrunk_rate": shrunk,
        "rate_delta": rate_delta,
        "delta_hit": delta_hit,
        "ceiling": spec["ceiling"],
        "official_unit": spec["official_unit"],
        "marginal_event": spec["marginal_event"],
        "strict_outcome": spec["strict_outcome"],
        "legs": list(spec["legs"]),
        "effect": effect,
        "zone_composition": zone_composition,
        "audit": audit,
    }


def mlb_called_strike_tendency(rows, official_id, as_of):
    """Called-strike rate on shadow-zone taken pitches, plus zone shares.

    Swings stay in the zone composition and stay out of the called-strike
    denominator. Unknown zones, non-MLB rows, and out-of-window rows do not
    enter either mean. A missing call on a taken shadow pitch rejects the row.
    """
    if not _official_assigned(official_id):
        try:
            as_of_text = _canonical_as_of(as_of)
        except (ValueError, TypeError):
            raise ValueError("invalid as_of")
        return _rejected_feature("MLB", official_id, as_of_text, "official_unassigned")
    try:
        as_of_dt = parse_pit(as_of)
    except (ValueError, TypeError):
        raise ValueError("invalid as_of")
    as_of_text = as_of_dt.isoformat(timespec="seconds")
    as_of_state = window_status(as_of_dt)
    if as_of_state != "ok":
        return _rejected_feature("MLB", official_id, as_of_text, "as_of_" + as_of_state)

    audit = _empty_audit()
    zone_counts = {zone: 0 for zone in MLB_ZONES}
    successes = 0
    trials = 0
    if rows is None:
        rows = []
    for row in rows:
        audit["rows_seen"] += 1
        if not isinstance(row, dict):
            _bump(audit, "bad_row")
            continue
        time_reason = _row_time_reject(row, as_of_dt)
        if time_reason is not None:
            _bump(audit, time_reason)
            continue
        sport_value = row.get("sport")
        if not isinstance(sport_value, str) or not sport_value.strip():
            _bump(audit, "missing_sport")
            continue
        try:
            sport = normalize_sport(sport_value)
        except ValueError:
            _bump(audit, "non_core_sport")
            continue
        if sport != "MLB":
            _bump(audit, "sport_mismatch")
            continue
        if row.get("official_id") != official_id:
            audit["other_official"] += 1
            continue
        swing = row.get("swing")
        if not isinstance(swing, bool):
            _bump(audit, "swing_not_bool")
            continue
        zone = row.get("zone")
        if zone not in MLB_ZONES:
            _bump(audit, "unknown_zone")
            continue
        if zone == "shadow" and swing is False:
            call = row.get("call")
            if call not in ("strike", "ball"):
                _bump(audit, "missing_call")
                continue
            zone_counts[zone] += 1
            audit["composition_pitches"] += 1
            trials += 1
            if call == "strike":
                successes += 1
            continue
        zone_counts[zone] += 1
        audit["composition_pitches"] += 1

    shares = shrunk_shares(
        [zone_counts[zone] for zone in MLB_ZONES],
        MLB_ZONE_PRIORS,
        ZONE_KAPPA,
    )
    zone_composition = {
        "synthetic": True,
        "zones": list(MLB_ZONES),
        "counts": dict(zone_counts),
        "shares": {zone: share for zone, share in zip(MLB_ZONES, shares)},
        "kappa": ZONE_KAPPA,
        "priors": {zone: prior for zone, prior in zip(MLB_ZONES, MLB_ZONE_PRIORS)},
        "pitches": audit["composition_pitches"],
    }
    return _finish_feature(
        "MLB",
        official_id,
        as_of_text,
        successes,
        trials,
        audit,
        None,
        zone_composition,
    )


def official_tendency(rows, sport, official_id, as_of):
    """Sport entry point. MLB uses called-strike / zone composition.

    Other sports shrink the strict-call rate on that sport's marginal event.
    """
    sport = normalize_sport(sport)
    if sport == "MLB":
        return mlb_called_strike_tendency(rows, official_id, as_of)
    if not _official_assigned(official_id):
        try:
            as_of_text = _canonical_as_of(as_of)
        except (ValueError, TypeError):
            raise ValueError("invalid as_of")
        return _rejected_feature(sport, official_id, as_of_text, "official_unassigned")
    try:
        as_of_dt = parse_pit(as_of)
    except (ValueError, TypeError):
        raise ValueError("invalid as_of")
    as_of_text = as_of_dt.isoformat(timespec="seconds")
    as_of_state = window_status(as_of_dt)
    if as_of_state != "ok":
        return _rejected_feature(sport, official_id, as_of_text, "as_of_" + as_of_state)

    spec = _SPEC_BY_SPORT[sport]
    audit = _empty_audit()
    successes = 0
    trials = 0
    if rows is None:
        rows = []
    for row in rows:
        audit["rows_seen"] += 1
        if not isinstance(row, dict):
            _bump(audit, "bad_row")
            continue
        time_reason = _row_time_reject(row, as_of_dt)
        if time_reason is not None:
            _bump(audit, time_reason)
            continue
        sport_value = row.get("sport")
        if not isinstance(sport_value, str) or not sport_value.strip():
            _bump(audit, "missing_sport")
            continue
        try:
            row_sport = normalize_sport(sport_value)
        except ValueError:
            _bump(audit, "non_core_sport")
            continue
        if row_sport != sport:
            _bump(audit, "sport_mismatch")
            continue
        if row.get("official_id") != official_id:
            audit["other_official"] += 1
            continue
        event = row.get("event")
        if event in spec["excluded_events"]:
            _bump(audit, "excluded_event")
            continue
        if event != spec["marginal_event"]:
            _bump(audit, "wrong_event")
            continue
        strict_call = row.get("strict_call")
        if not isinstance(strict_call, bool):
            _bump(audit, "strict_call_not_bool")
            continue
        trials += 1
        if strict_call is True:
            successes += 1
    return _finish_feature(
        sport,
        official_id,
        as_of_text,
        successes,
        trials,
        audit,
        None,
        None,
    )


def _usd_amount_ok(stake):
    if isinstance(stake, bool) or not isinstance(stake, (int, float)):
        return False
    if not isinstance(stake, (int, float)) or not math.isfinite(float(stake)):
        return False
    if float(stake) <= 0:
        return False
    text = str(stake)
    if "e" in text.lower():
        return False
    if "." in text and len(text.split(".", 1)[1]) > 2:
        return False
    return True


def slip_audit(slip):
    """Audit a synthetic Kalshi or Dabble slip. Never places the slip.

    Kalshi YES player props need Protected Picks and a case-sensitive *PROT
    marker. Dabble slips must have exactly 16 legs. Stakes are positive USD
    with at most two decimal places. Core-6 and the synthetic date window apply.
    """
    reasons = []
    if not isinstance(slip, dict):
        return _slip_result(False, ["bad_slip"], None, 0)
    product_raw = slip.get("product")
    if not isinstance(product_raw, str):
        reasons.append("unknown_product")
        product = None
    else:
        product = product_raw.strip().lower()
        if product not in ("kalshi", "dabble"):
            reasons.append("unknown_product")
    legs = slip.get("legs")
    if not isinstance(legs, list) or not legs:
        reasons.append("empty_slip")
        legs = []
    if product == "dabble" and len(legs) != DABBLE_LEGS:
        reasons.append("dabble_leg_count")
    if product == "kalshi" and slip.get("protected_picks") is not True:
        reasons.append("protected_picks_required")
    for leg in legs:
        if not isinstance(leg, dict):
            reasons.append("bad_leg")
            continue
        sport_value = leg.get("sport")
        try:
            normalize_sport(sport_value)
        except ValueError:
            reasons.append("non_core_sport")
        try:
            status = window_status(leg.get("ts"))
        except (ValueError, TypeError):
            reasons.append("bad_timestamp")
        else:
            if status != "ok":
                reasons.append(status)
        if product == "kalshi" and leg.get("kind") == "player_prop" and leg.get("side") == "YES":
            ticker = leg.get("ticker")
            ticker = ticker if isinstance(ticker, str) else ""
            if PROT_MARKER not in ticker:
                if "*prot" in ticker.lower():
                    reasons.append("prot_marker_case")
                else:
                    reasons.append("prot_marker_missing")
        if any(key in leg for key in ("stake_contracts", "stake_shares", "stake_eur", "contracts", "shares")):
            reasons.append("stake_unit_not_dollars")
        currency = leg.get("currency")
        if currency is not None and str(currency).strip().upper() != "USD":
            reasons.append("stake_not_usd")
        unit = leg.get("unit")
        if unit is not None and str(unit).strip().lower() not in ("usd", "dollars", "dollar"):
            reasons.append("stake_unit_not_dollars")
        if "stake_usd" not in leg:
            reasons.append("stake_not_usd")
        elif not _usd_amount_ok(leg.get("stake_usd")):
            amount = leg.get("stake_usd")
            if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(float(amount) if isinstance(amount, (int, float)) else 0):
                reasons.append("stake_not_usd")
            elif float(amount) <= 0:
                reasons.append("stake_not_positive")
            else:
                reasons.append("stake_precision")
    ordered = []
    for reason in reasons:
        if reason not in ordered:
            ordered.append(reason)
    return _slip_result(not ordered, ordered, product, len(legs))


def _slip_result(ok, reasons, product, leg_count):
    return {
        "schema": SCHEMA,
        "research_only": True,
        "place_bets": False,
        "synthetic": True,
        "ok": ok,
        "reasons": reasons,
        "product": product,
        "leg_count": leg_count,
    }


def ceiling_rung_action(selected_player, stake_usd, exposures, candidates, rung="safer", cap_usd=EXPOSURE_CAP_USD):
    """Keep the safer rung. Switch players when that player's exposure is full.

    There is no tighter-rung parameter. Candidates labeled tighter are ignored.
    The official-tendency feature does not choose or change the rung.
    """
    if not _usd_amount_ok(stake_usd):
        return _rung_result("stop", None, "stake_not_usd", True)
    if rung != "safer":
        return _rung_result("stop", None, "tighter_rung_refused", True)
    if not isinstance(exposures, dict):
        exposures = {}
    if not isinstance(candidates, list):
        candidates = []

    def room(player_id):
        exposure = exposures.get(player_id, 0.0)
        try:
            exposure = float(exposure)
        except (TypeError, ValueError):
            return False
        return exposure + float(stake_usd) <= float(cap_usd) + 1e-9

    def eligible_safer(candidate, player_id):
        if not isinstance(candidate, dict):
            return False
        if candidate.get("player_id") != player_id:
            return False
        if candidate.get("rung", "safer") != "safer":
            return False
        return candidate.get("eligible") is True

    selected = None
    for candidate in candidates:
        if isinstance(candidate, dict) and candidate.get("player_id") == selected_player:
            selected = candidate
            break
    if selected is not None and eligible_safer(selected, selected_player) and room(selected_player):
        return _rung_result("keep", selected_player, None, True)

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        player_id = candidate.get("player_id")
        if player_id == selected_player or not isinstance(player_id, str):
            continue
        if eligible_safer(candidate, player_id) and room(player_id):
            return _rung_result("switch_player", player_id, "exposure_cap_switch_player", True)
    return _rung_result("stop", None, "exposure_cap_no_substitute", True)


def _rung_result(action, player_id, reason, do_not_drop):
    return {
        "schema": SCHEMA,
        "research_only": True,
        "place_bets": False,
        "synthetic": True,
        "action": action,
        "player_id": player_id,
        "rung": "safer" if action in ("keep", "switch_player") else None,
        "reason": reason,
        "do_not_drop_rung": do_not_drop,
        "official_tendency_changes_rung": False,
        "cap_usd": EXPOSURE_CAP_USD,
    }


def _sport_record(spec):
    rate = shrink_rate(spec["example_k"], spec["example_n"], spec["prior"], spec["kappa"])
    rate_delta = round(rate - spec["prior"], 6)
    if spec["sport"] == "MLB":
        effect = map_mlb_effect(rate_delta)
        delta_hit = effect["delta_hit"]
    else:
        delta_hit = map_analog_effect(rate_delta, spec["ceiling"])
        effect = {
            "synthetic": True,
            "rate_delta": rate_delta,
            "delta_hit": delta_hit,
            "ceiling": spec["ceiling"],
        }
    role = classify_feature(delta_hit, filter_unlocked=False, hard_never_veto=spec["hard_never_veto"])
    return {
        "sport": spec["sport"],
        "synthetic": True,
        "official_unit": spec["official_unit"],
        "marginal_event": spec["marginal_event"],
        "strict_outcome": spec["strict_outcome"],
        "prior": spec["prior"],
        "kappa": spec["kappa"],
        "ceiling": spec["ceiling"],
        "hard_never_veto": spec["hard_never_veto"],
        "filter_unlocked": False,
        "role": role,
        "filter_candidate": False,
        "legs": list(spec["legs"]),
        "excluded_events": list(spec["excluded_events"]),
        "not_primary_event": spec["not_primary_event"],
        "worked_example": {
            "synthetic": True,
            "k": spec["example_k"],
            "n": spec["example_n"],
            "shrunk_rate": rate,
            "rate_delta": rate_delta,
            "delta_hit": delta_hit,
            "role": role,
        },
        "effect_example": effect,
    }


def synthetic_walk_forward():
    """26 synthetic pre-holdout days. The lattice is not tuned to separate.

    Holdout, cutoff, and non-core rows are not generated here.
    """
    days = []
    official_id = "ump-walk-forward"
    for index in range(26):
        day = WALK_FORWARD_START + timedelta(days=index)
        trials = 30 + (index % 5) * 40
        raw_p = 0.47 + ((index % 6) - 2) * 0.03
        successes = int(round(trials * raw_p))
        as_of = datetime(day.year, day.month, day.day, 18, 0, tzinfo=EASTERN)
        pitch_ts = datetime(day.year, day.month, day.day, 16, 0, tzinfo=EASTERN)
        rows = []
        for pitch in range(trials):
            rows.append(
                {
                    "sport": "MLB",
                    "official_id": official_id,
                    "ts": pitch_ts.isoformat(timespec="seconds"),
                    "zone": "shadow",
                    "swing": False,
                    "call": "strike" if pitch < successes else "ball",
                }
            )
        feature = mlb_called_strike_tendency(rows, official_id, as_of)
        lattice = ((index * 17 + 3) % 100) / 100
        truth = WALK_FORWARD_QUOTE + feature["delta_hit"]
        quote_hit = lattice < WALK_FORWARD_QUOTE
        hit = lattice < truth
        days.append(
            {
                "date": day.isoformat(),
                "window": window_status(as_of),
                "n": trials,
                "k": successes,
                "raw_p": round(raw_p, 6),
                "shrunk_rate": feature["shrunk_rate"],
                "rate_delta": feature["rate_delta"],
                "delta_hit": feature["delta_hit"],
                "role": feature["role"],
                "filter_candidate": feature["filter_candidate"],
                "u": lattice,
                "truth": round(truth, 6),
                "quote_hit": quote_hit,
                "hit": hit,
                "hit_changed_vs_quote": hit != quote_hit,
            }
        )
    positive = [day for day in days if day["delta_hit"] > 0]
    nonpositive = [day for day in days if day["delta_hit"] <= 0]

    def _rate(group):
        if not group:
            return None
        return round(sum(1 for day in group if day["hit"]) / len(group), 6)

    hit_changes = sum(1 for day in days if day["hit_changed_vs_quote"])
    pos_rate = _rate(positive)
    neg_rate = _rate(nonpositive)
    separates = bool(
        hit_changes > 0
        and pos_rate is not None
        and neg_rate is not None
        and pos_rate > neg_rate
    )
    abs_deltas = [abs(day["delta_hit"]) for day in days]
    return {
        "schema": SCHEMA,
        "synthetic": True,
        "research_only": True,
        "place_bets": False,
        "claim": "no_real_out_of_sample_edge",
        "start": WALK_FORWARD_START.isoformat(),
        "end": SYNTHETIC_LAST_ELIGIBLE.isoformat(),
        "n_days": len(days),
        "all_pre_holdout": all(day["window"] == "ok" and day["date"] <= "2026-12-26" for day in days),
        "leaked_rows_included": 0,
        "filter_candidate_count": sum(1 for day in days if day["filter_candidate"]),
        "max_abs_delta_hit": round(max(abs_deltas), 6) if abs_deltas else 0.0,
        "mean_delta_hit": round(sum(day["delta_hit"] for day in days) / len(days), 6),
        "lattice_separates_hits": separates,
        "lattice_hit_rate_positive_delta": pos_rate,
        "lattice_hit_rate_nonpositive_delta": neg_rate,
        "days_hit_changed_vs_quote": hit_changes,
        "quote": WALK_FORWARD_QUOTE,
        "days": days,
    }


def extreme_called_strike_example():
    """Large synthetic sample so the 0.005 hit-prob ceiling is visible."""
    as_of = "2026-12-26T18:00:00"
    rows = []
    for index in range(10000):
        rows.append(
            {
                "sport": "MLB",
                "official_id": "ump-extreme",
                "ts": "2026-12-26T12:00:00",
                "zone": "shadow",
                "swing": False,
                "call": "strike" if index < 6700 else "ball",
            }
        )
    feature = mlb_called_strike_tendency(rows, "ump-extreme", as_of)
    return {
        "synthetic": True,
        "k": 6700,
        "n": 10000,
        "kappa": CS_KAPPA,
        "prior": CS_PRIOR,
        "shrunk_rate": feature["shrunk_rate"],
        "rate_delta": feature["rate_delta"],
        "run_shift": feature["effect"]["run_shift"],
        "k_shift": feature["effect"]["k_shift"],
        "delta_hit": feature["delta_hit"],
        "delta_hit_pitcher_k": feature["effect"]["delta_hit_pitcher_k"],
        "ceiling": feature["ceiling"],
        "role": feature["role"],
        "filter_candidate": feature["filter_candidate"],
        "hard_never_veto": feature["hard_never_veto"],
        "veto": feature["veto"],
    }


def quantitative_snapshot():
    """Scalars cited by the report. All of them are synthetic."""
    walk = synthetic_walk_forward()
    small = shrink_rate(8, 10, CS_PRIOR, CS_KAPPA)
    extreme = extreme_called_strike_example()
    zero = shrink_rate(0, 0, CS_PRIOR, CS_KAPPA)
    ceilings = {spec["sport"]: spec["ceiling"] for spec in SPORT_SPECS}
    return {
        "schema": SCHEMA,
        "synthetic": True,
        "research_only": True,
        "place_bets": False,
        "claim": "no_real_out_of_sample_edge",
        "small_sample_k": 8,
        "small_sample_n": 10,
        "small_sample_raw_rate": 0.8,
        "small_sample_shrunk_rate": small,
        "zero_trial_shrunk_rate": zero,
        "extreme_shrunk_rate": extreme["shrunk_rate"],
        "extreme_rate_delta": extreme["rate_delta"],
        "extreme_run_shift": extreme["run_shift"],
        "extreme_delta_hit": extreme["delta_hit"],
        "ceilings": ceilings,
        "filter_floor": FILTER_FLOOR,
        "all_ceilings_below_filter_floor": all(value < FILTER_FLOOR for value in ceilings.values()),
        "walk_forward_n_days": walk["n_days"],
        "walk_forward_max_abs_delta_hit": walk["max_abs_delta_hit"],
        "walk_forward_mean_delta_hit": walk["mean_delta_hit"],
        "walk_forward_filter_candidate_count": walk["filter_candidate_count"],
        "walk_forward_lattice_separates_hits": walk["lattice_separates_hits"],
        "walk_forward_days_hit_changed_vs_quote": walk["days_hit_changed_vs_quote"],
        "walk_forward_hit_rate_positive_delta": walk["lattice_hit_rate_positive_delta"],
        "walk_forward_hit_rate_nonpositive_delta": walk["lattice_hit_rate_nonpositive_delta"],
        "roles": {spec["sport"]: "shadow_diagnostic" for spec in SPORT_SPECS},
    }


def preregistered_plan():
    """Holdout scoring plan. Not executed on 2026-12-28 through 2027-02-25."""
    return {
        "status": "not_executed",
        "synthetic_thresholds": True,
        "holdout_start": HOLDOUT_START.isoformat(),
        "holdout_end": HOLDOUT_END.isoformat(),
        "do_not_score_dates": "2026-12-28 through 2027-02-25 inclusive",
        "baseline": "quote_only",
        "treatment": "add shrunk official delta as a logit offset capped at the sport ceiling",
        "metric": "incremental_log_loss_per_leg",
        "promote_to_candidate_filter_if": {
            "log_loss_improvement_per_leg_min": 0.002,
            "improvement_positive_in_each_of_last_n_weeks": 4,
            "abs_mean_residual_does_not_exceed_sport_ceiling": True,
            "min_officials_with_n_eff_gte_kappa": 30,
            "n_eff_definition": "official trial count",
        },
        "otherwise": "remain shadow_diagnostic and do not veto",
        "mlb_extra_lock": "hard_never_veto stays on for the plate umpire",
        "note": "Thresholds are preregistered. This prototype does not estimate them from holdout rows.",
    }


def build_transfer_matrix():
    """Transfer object shared by the six sports. Emitted to transfer_matrix.json."""
    return {
        "schema": SCHEMA,
        "synthetic": True,
        "research_only": True,
        "place_bets": False,
        "claim": "no_real_out_of_sample_edge",
        "task": "CLA-589",
        "constants": {
            "filter_floor": FILTER_FLOOR,
            "low_history_trials": LOW_HISTORY_TRIALS,
            "exposure_cap_usd": EXPOSURE_CAP_USD,
            "exposure_cap_note": "hypothesized project convention, not an estimated market cap",
            "full_move_rate_gap": FULL_MOVE_RATE_GAP,
            "mlb_runs_per_cs_delta": RUNS_PER_CS_DELTA,
            "mlb_run_cap": RUN_CAP,
            "mlb_tail_hit_per_full_cap": TAIL_HIT_PER_FULL_CAP,
            "mlb_k_per_cs_delta": K_PER_CS_DELTA,
            "mlb_k_cap": K_CAP,
            "zone_kappa": ZONE_KAPPA,
            "zone_priors": {zone: prior for zone, prior in zip(MLB_ZONES, MLB_ZONE_PRIORS)},
            "called_strike_prior": CS_PRIOR,
            "called_strike_kappa": CS_KAPPA,
            "synthetic_last_eligible_date": SYNTHETIC_LAST_ELIGIBLE.isoformat(),
            "holdout_start": HOLDOUT_START.isoformat(),
            "holdout_end": HOLDOUT_END.isoformat(),
            "timezone": "America/New_York",
            "dabble_legs": DABBLE_LEGS,
            "prot_marker": PROT_MARKER,
            "prot_marker_case_sensitive": True,
        },
        "sports": [_sport_record(spec) for spec in SPORT_SPECS],
        "worked_examples": {
            "small_sample_shrinkage": {
                "synthetic": True,
                "k": 8,
                "n": 10,
                "prior": CS_PRIOR,
                "kappa": CS_KAPPA,
                "shrunk_rate": shrink_rate(8, 10, CS_PRIOR, CS_KAPPA),
            },
            "zero_shadow_taken": {
                "synthetic": True,
                "k": 0,
                "n": 0,
                "shrunk_rate": shrink_rate(0, 0, CS_PRIOR, CS_KAPPA),
                "rate_delta": 0.0,
            },
            "extreme_ceiling_clip": extreme_called_strike_example(),
        },
        "walk_forward": synthetic_walk_forward(),
        "quantitative_snapshot": quantitative_snapshot(),
        "preregistered_plan": preregistered_plan(),
    }
