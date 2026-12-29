"""Shadow engine for CLA-302..308.

Research only. Synthetic inputs only. Never places a bet.
Python 3 stdlib. No network, no database, no secrets.

Joint hit probability is the independence product. Under positive
dependence that product is a lower bound on P(all legs hit), so EV
computed from it is conservative for same-direction parlays.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SCHEMA = "daex.shadow.combo_mlb_hook.v1"
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
NON_CORE_EXAMPLES = ("SOCCER", "TENNIS", "UFC")

NY = ZoneInfo("America/New_York")
# Point-in-time rows must be strictly before this instant.
PRE_HOLDOUT_DEADLINE = datetime(2026, 12, 28, 0, 0, tzinfo=NY)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

# CLA-302. Shrink a small-sample model probability toward 0.50.
# Shrinking toward the quote cannot flip a raw edge; a constant prior can.
CALIBRATION_PRIOR = 0.50
CALIBRATION_KAPPA = 20.0
MIN_POST_ADD_JOINT = 0.001
DABBLE_MAX_LEGS = 16

# CLA-303 Dec 26 tight-liquidity template (preregistered, not fit on fills).
TEMPLATE_ID = "dec26-tight-liquidity"
TEMPLATE_DATE = "2026-12-26"
FILL_FAIR_FLOOR = 0.60
LIQUIDITY_TEMPLATE = {
    "NBA": {
        "max_spread": 0.03,
        "min_depth_usd": 500.0,
        "thin_veto_depth_usd": 250.0,
        "max_staleness_s": 60.0,
        "min_contracts": 50,
    },
    "NFL": {
        "max_spread": 0.03,
        "min_depth_usd": 500.0,
        "thin_veto_depth_usd": 250.0,
        "max_staleness_s": 60.0,
        "min_contracts": 50,
    },
    "NHL": {
        "max_spread": 0.05,
        "min_depth_usd": 250.0,
        "thin_veto_depth_usd": 100.0,
        "max_staleness_s": 45.0,
        "min_contracts": 25,
    },
    "NCAAB": {
        "max_spread": 0.06,
        "min_depth_usd": 200.0,
        "thin_veto_depth_usd": 80.0,
        "max_staleness_s": 45.0,
        "min_contracts": 20,
    },
    "NCAAF": {
        "max_spread": 0.05,
        "min_depth_usd": 250.0,
        "thin_veto_depth_usd": 100.0,
        "max_staleness_s": 45.0,
        "min_contracts": 25,
    },
    "MLB": {
        "max_spread": 0.04,
        "min_depth_usd": 300.0,
        "thin_veto_depth_usd": 120.0,
        "max_staleness_s": 60.0,
        "min_contracts": 30,
    },
}

# CLA-304 GB-145.
GB145_ID = "GB-145"
PROT_MARKER = "*PROT"
BOOSTER_MIN_HIT = 0.55
BOOSTER_MIN_GROSS_LIFT = 1.15
RHO_WARN = 0.15
RHO_VETO = 0.40
MAX_PLAYER_EXPOSURE_USD = 50.0
MAX_STAKE_USD = 1000.0
RHO_SAME_PLAYER_SAME_STAT = 0.90
RHO_SAME_PLAYER = 0.55
RHO_SAME_TEAM = 0.25
RHO_SAME_GAME = 0.15

# CLA-305 ladders. hard_cap is booster legs, not total legs.
LADDERS = {
    "100x": {"target_multiplier": 100.0, "hard_cap_boosters": 6, "min_joint_hit": 0.008},
    "250x": {"target_multiplier": 250.0, "hard_cap_boosters": 8, "min_joint_hit": 0.004},
    "500x": {"target_multiplier": 500.0, "hard_cap_boosters": 10, "min_joint_hit": 0.002},
    "1000x": {"target_multiplier": 1000.0, "hard_cap_boosters": 12, "min_joint_hit": 0.001},
}

# CLA-307 MLB-05.
PITCH_GROUP = {
    "FF": "fastball",
    "SI": "fastball",
    "FT": "fastball",
    "CT": "fastball",
    "SL": "breaking",
    "CB": "breaking",
    "CU": "breaking",
    "SW": "breaking",
    "KC": "breaking",
    "CH": "offspeed",
    "SP": "offspeed",
    "FS": "offspeed",
    "FO": "offspeed",
}
RECENT_WINDOW = 15
MIN_RECENT_PITCHES = 10
MIN_BASELINE_PITCHES = 8
MIN_PITCH_FLOOR = MIN_RECENT_PITCHES + MIN_BASELINE_PITCHES
VELO_DROP_MODERATE_MPH = 1.5
VELO_DROP_SEVERE_MPH = 2.5
SPIN_DROP_MODERATE_RPM = 80.0
SPIN_DROP_SEVERE_RPM = 150.0

# CLA-308 MLB-04. Prior mean 3.5/10 = 0.35.
HOOK_PRIOR_ALPHA = 3.5
HOOK_PRIOR_BETA = 6.5
HOOK_PRIOR_STRENGTH = HOOK_PRIOR_ALPHA + HOOK_PRIOR_BETA
TTO_WEIGHT = {1: 0.05, 2: 0.25, 3: 1.0}
BULLPEN_MODIFIER_FLOOR = 0.70
BULLPEN_MODIFIER_SPAN = 0.50
OUTS_HAIRCUT = 0.65
FATIGUE_K_MULTIPLIER = 0.92
LOW_HISTORY_OPPS = 8

_DECISION_RANK = {"pass": 0, "warn": 1, "veto": 2, "reject": 3}


def dump_json(obj) -> str:
    """Canonical LF JSON used for shadow files."""
    return json.dumps(obj, indent=2, allow_nan=False) + "\n"


def normalize_sport(value):
    if not isinstance(value, str):
        return None
    sport = value.strip().upper()
    return sport or None


def parse_pit(value):
    """Parse a point-in-time timestamp and convert it to America/New_York.

    A date-only string is midnight Eastern. Naive datetimes are Eastern.
    Z suffixes are UTC.
    """
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime(value.year, value.month, value.day, tzinfo=NY)
    elif isinstance(value, str):
        text = value.strip()
        if len(text) == 10:
            dt = datetime.fromisoformat(text).replace(tzinfo=NY)
        else:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=NY)
    else:
        raise ValueError("pit timestamp must be a date, datetime, or ISO string")
    return dt.astimezone(NY)


def pit_window_status(value):
    """Return ok, holdout_window, or not_pre_holdout."""
    dt = parse_pit(value)
    local_date = dt.date()
    if HOLDOUT_START <= local_date <= HOLDOUT_END:
        return "holdout_window"
    if dt >= PRE_HOLDOUT_DEADLINE:
        return "not_pre_holdout"
    return "ok"


def _require_unit_interval(name, value, allow_one=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    upper_ok = number <= 1.0 if allow_one else number < 1.0
    if number <= 0.0 or not upper_ok:
        raise ValueError(f"{name} out of range")
    return number


def _worst(decisions):
    return max(decisions, key=lambda item: _DECISION_RANK[item])


def net_return_multiple(gross_multiplier, fee_on_profit):
    """Dollars returned per $1 staked if the combo wins.

    ``gross_multiplier`` is decimal odds and includes the stake.
    The fee is charged on profit only.
    """
    gross = float(gross_multiplier)
    fee = float(fee_on_profit)
    if gross < 1.0:
        raise ValueError("gross multiplier must be >= 1")
    if not 0.0 <= fee <= 0.5:
        raise ValueError("fee_on_profit must be in [0, 0.5]")
    profit = gross - 1.0
    return 1.0 + profit * (1.0 - fee)


def combo_pricing(legs, fee_on_profit=0.0):
    """Independence joint, gross decimal multiplier, net return, EV per $1."""
    joint = 1.0
    gross = 1.0
    for leg in legs:
        joint *= _require_unit_interval("model_hit_prob", leg["model_hit_prob"], allow_one=True)
        quote = _require_unit_interval("best_quote", leg["best_quote"], allow_one=False)
        gross *= 1.0 / quote
    net = net_return_multiple(gross, fee_on_profit)
    return {
        "n_legs": len(legs),
        "joint_hit_prob": joint,
        "gross_multiplier": gross,
        "net_return_multiple": net,
        "ev_per_dollar": joint * net - 1.0,
        "fee_on_profit": float(fee_on_profit),
    }


def calibrated_hit_prob(model_hit_prob, n_eff, prior=CALIBRATION_PRIOR, kappa=CALIBRATION_KAPPA):
    """Shrink ``model_hit_prob`` toward ``prior`` with ``kappa`` pseudo-counts."""
    p_model = _require_unit_interval("model_hit_prob", model_hit_prob, allow_one=True)
    if isinstance(n_eff, bool) or not isinstance(n_eff, (int, float)):
        raise ValueError("n_eff must be a real number")
    n_eff = float(n_eff)
    if n_eff < 0.0 or not math.isfinite(n_eff):
        raise ValueError("n_eff must be >= 0")
    prior = float(prior)
    kappa = float(kappa)
    if kappa < 0.0:
        raise ValueError("kappa must be >= 0")
    return (p_model * n_eff + prior * kappa) / (n_eff + kappa)


def marginal_leg_effect(legs, candidate, fee_on_profit=0.0, min_joint_hit=MIN_POST_ADD_JOINT):
    """CLA-302. Exact deltas from adding ``candidate`` at its best quote.

    Break-even marginal hit probability is the p that leaves EV unchanged.
    With a zero profit-fee it equals the candidate quote. The stopping rule
    uses the calibrated probability, so a small-sample model can show a raw
    EV gain and still stop.
    """
    fee = float(fee_on_profit)
    before = combo_pricing(legs, fee)
    quote = _require_unit_interval("best_quote", candidate["best_quote"], allow_one=False)
    p_model = _require_unit_interval("model_hit_prob", candidate["model_hit_prob"], allow_one=True)
    n_eff = candidate.get("n_eff", CALIBRATION_KAPPA)
    p_cal = calibrated_hit_prob(p_model, n_eff)

    gross_after = before["gross_multiplier"] / quote
    net_after = net_return_multiple(gross_after, fee)
    # EV' = EV  ⇒  J * p * net_after - 1 = J * net_before - 1  ⇒  p = net_before / net_after.
    p_be = before["net_return_multiple"] / net_after
    joint_after = before["joint_hit_prob"] * p_model
    ev_after = joint_after * net_after - 1.0
    joint_after_cal = before["joint_hit_prob"] * p_cal
    ev_after_cal = joint_after_cal * net_after - 1.0

    reasons = []
    if p_cal + 1e-12 < p_be:
        reasons.append("marginal_calibration_hurts_true_win_rate")
    if joint_after < float(min_joint_hit):
        reasons.append("joint_hit_below_floor")
    if len(legs) + 1 > DABBLE_MAX_LEGS:
        reasons.append("dabble_leg_cap")

    after = {
        "n_legs": len(legs) + 1,
        "joint_hit_prob": joint_after,
        "gross_multiplier": gross_after,
        "net_return_multiple": net_after,
        "ev_per_dollar": ev_after,
        "fee_on_profit": fee,
    }
    return {
        "cla": "CLA-302",
        "before": before,
        "after": after,
        "delta_multiplier": gross_after - before["gross_multiplier"],
        "delta_joint_hit_prob": joint_after - before["joint_hit_prob"],
        "delta_ev": ev_after - before["ev_per_dollar"],
        "delta_ev_calibrated": ev_after_cal - before["ev_per_dollar"],
        "break_even_marginal_hit_prob": p_be,
        "model_hit_prob": p_model,
        "calibrated_hit_prob": p_cal,
        "calibration_prior": CALIBRATION_PRIOR,
        "calibration_kappa": CALIBRATION_KAPPA,
        "n_eff": float(n_eff),
        "best_quote": quote,
        "stop": bool(reasons),
        "stop_reasons": reasons,
        "decision": "stop" if reasons else "add",
    }


def liquidity_gate(quote):
    """CLA-303. Pass, warn, or veto one series quote. Reject non-core sports."""
    sport = normalize_sport(quote.get("sport", quote.get("series")))
    if sport not in LIQUIDITY_TEMPLATE:
        return {
            "cla": "CLA-303",
            "template": TEMPLATE_ID,
            "template_date": TEMPLATE_DATE,
            "sport": sport,
            "decision": "reject",
            "reasons": ["non_core_sport"],
            "warnings": [],
            "spread": None,
            "thresholds": None,
        }

    limits = LIQUIDITY_TEMPLATE[sport]
    reasons = []
    warnings = []
    try:
        bid = float(quote["bid"])
        ask = float(quote["ask"])
        depth = float(quote["depth_usd"])
        contracts = float(quote["best_contracts"])
        age = float(quote["quote_age_s"])
    except (KeyError, TypeError, ValueError):
        return {
            "cla": "CLA-303",
            "template": TEMPLATE_ID,
            "template_date": TEMPLATE_DATE,
            "sport": sport,
            "decision": "veto",
            "reasons": ["quote_incomplete"],
            "warnings": [],
            "spread": None,
            "thresholds": dict(limits),
        }

    numbers = (bid, ask, depth, contracts, age)
    if not all(math.isfinite(item) for item in numbers):
        reasons.append("quote_non_finite")
    # Six decimals keeps a quote that sits on a published cap from
    # tripping a veto because 0.40 + 0.03 is not exact in binary.
    spread = round(ask - bid, 6)
    depth = round(depth, 6)
    age = round(age, 6)
    contracts = round(contracts, 6)
    if ask < bid:
        reasons.append("crossed_market")
    elif spread > limits["max_spread"]:
        reasons.append("spread_wide")
    elif spread > 0.75 * limits["max_spread"]:
        warnings.append("spread_near_cap")

    if age < 0.0:
        reasons.append("quote_age_invalid")
    elif age > limits["max_staleness_s"]:
        reasons.append("quote_stale")
    elif age > 0.75 * limits["max_staleness_s"]:
        warnings.append("quote_aging")

    if depth < limits["thin_veto_depth_usd"]:
        reasons.append("thin_market")
    elif depth < limits["min_depth_usd"]:
        warnings.append("depth_below_preferred")

    if contracts < limits["min_contracts"]:
        reasons.append("thin_contracts")

    fill_fair = quote.get("fill_fair")
    if fill_fair is not None:
        try:
            fill_fair = float(fill_fair)
        except (TypeError, ValueError):
            reasons.append("fill_fair_invalid")
        else:
            if not math.isfinite(fill_fair) or fill_fair < 0.0 or fill_fair > 1.0:
                reasons.append("fill_fair_invalid")
            elif fill_fair < FILL_FAIR_FLOOR:
                reasons.append("fill_fair_below_absolute_floor")

    decision = "veto" if reasons else ("warn" if warnings else "pass")
    return {
        "cla": "CLA-303",
        "template": TEMPLATE_ID,
        "template_date": TEMPLATE_DATE,
        "sport": sport,
        "decision": decision,
        "reasons": reasons,
        "warnings": warnings,
        "spread": spread,
        "bid": bid,
        "ask": ask,
        "depth_usd": depth,
        "best_contracts": contracts,
        "quote_age_s": age,
        "thresholds": dict(limits),
    }


def _is_yes_player_prop(leg):
    side = str(leg.get("side", "")).strip().upper()
    prop = str(leg.get("prop_type", "")).strip().lower()
    return side == "YES" and prop == "player_prop"


def _has_prot(leg):
    ticker = leg.get("market_ticker")
    return isinstance(ticker, str) and PROT_MARKER in ticker


def pairwise_rho(left, right):
    """Deterministic same-game dependence score in [0, 1]."""
    if left.get("event_id") != right.get("event_id"):
        return 0.0
    if (
        left.get("market_ticker")
        and left.get("market_ticker") == right.get("market_ticker")
        and str(left.get("side", "")).upper() != str(right.get("side", "")).upper()
    ):
        return 1.0
    player = left.get("player_id")
    if player and player == right.get("player_id"):
        stat = left.get("stat")
        if stat and stat == right.get("stat"):
            return RHO_SAME_PLAYER_SAME_STAT
        return RHO_SAME_PLAYER
    team = left.get("team_id")
    if team and team == right.get("team_id"):
        return RHO_SAME_TEAM
    return RHO_SAME_GAME


def legs_conflict(left, right):
    if left.get("event_id") != right.get("event_id"):
        ticker_clash = (
            left.get("market_ticker")
            and left.get("market_ticker") == right.get("market_ticker")
            and str(left.get("side", "")).upper() != str(right.get("side", "")).upper()
        )
        return bool(ticker_clash)
    if (
        left.get("market_ticker")
        and left.get("market_ticker") == right.get("market_ticker")
        and str(left.get("side", "")).upper() != str(right.get("side", "")).upper()
    ):
        return True
    player = left.get("player_id")
    stat = left.get("stat")
    direction = left.get("direction")
    other_direction = right.get("direction")
    if (
        player
        and player == right.get("player_id")
        and stat
        and stat == right.get("stat")
        and direction
        and other_direction
        and str(direction).lower() != str(other_direction).lower()
    ):
        return True
    return False


def legs_duplicate(left, right):
    return bool(
        left.get("market_ticker")
        and left.get("market_ticker") == right.get("market_ticker")
        and str(left.get("side", "")).upper() == str(right.get("side", "")).upper()
    )


def stake_is_dollar_cents(stake):
    if isinstance(stake, bool) or not isinstance(stake, (int, float)):
        return False
    if isinstance(stake, float) and not math.isfinite(stake):
        return False
    if stake <= 0.0 or stake > MAX_STAKE_USD:
        return False
    cents = round(float(stake) * 100.0)
    return abs(float(stake) - (cents / 100.0)) <= 1e-8


def _check(check_id, decision, detail):
    return {"id": check_id, "decision": decision, "detail": detail}


def evaluate_gb145(combo, candidate=None, book_exposure=None, alternates=None):
    """CLA-304. Deterministic pass/warn/veto for one combo, plus an optional leg."""
    book_exposure = dict(book_exposure or {})
    alternates = list(alternates or [])
    legs = list(combo.get("legs") or [])
    considered = legs + ([candidate] if candidate is not None else [])
    checks = []

    sports = [normalize_sport(leg.get("sport")) for leg in considered]
    if considered and all(sport in CORE_SPORTS for sport in sports):
        checks.append(_check("core_sport", "pass", "core-6 only"))
    elif not considered:
        checks.append(_check("core_sport", "veto", "combo has no legs"))
    else:
        bad = sorted({sport for sport in sports if sport not in CORE_SPORTS})
        checks.append(_check("core_sport", "reject", f"non_core_sport:{bad}"))

    if combo.get("protected_picks") is True:
        checks.append(_check("protected_picks_on", "pass", "Protected Picks ON"))
    else:
        checks.append(_check("protected_picks_on", "veto", "protected_picks_off"))

    missing_prot = [
        leg.get("leg_id", leg.get("market_ticker"))
        for leg in considered
        if _is_yes_player_prop(leg) and not _has_prot(leg)
    ]
    if missing_prot:
        checks.append(_check("prot_flag", "veto", f"yes_player_prop_missing_*PROT:{missing_prot}"))
    else:
        checks.append(_check("prot_flag", "pass", "*PROT present on every YES player prop"))

    stake = combo.get("stake_usd")
    unit = combo.get("stake_unit", "USD")
    contracts = combo.get("stake_contracts")
    currency = combo.get("currency", "USD")
    dollar_reasons = []
    if contracts is not None:
        dollar_reasons.append("contract_stake")
    if unit != "USD" or currency != "USD":
        dollar_reasons.append("non_usd")
    if not stake_is_dollar_cents(stake):
        dollar_reasons.append("stake_not_positive_usd_cents")
    if dollar_reasons:
        checks.append(_check("dollar_stake", "veto", ",".join(dollar_reasons)))
    else:
        checks.append(_check("dollar_stake", "pass", f"stake_usd={stake}"))

    cash = combo.get("cash_before_usd")
    if cash is None:
        checks.append(_check("cash_before", "warn", "cash_before_missing"))
    else:
        try:
            cash_value = float(cash)
        except (TypeError, ValueError):
            cash_value = float("nan")
        if not math.isfinite(cash_value) or (isinstance(stake, (int, float)) and cash_value < float(stake)):
            checks.append(_check("cash_before", "veto", "insufficient_cash"))
        else:
            checks.append(_check("cash_before", "pass", f"cash_before_usd={cash_value}"))

    if len(considered) > DABBLE_MAX_LEGS:
        checks.append(_check("dabble_leg_cap", "veto", f"legs={len(considered)} cap={DABBLE_MAX_LEGS}"))
    else:
        checks.append(_check("dabble_leg_cap", "pass", f"legs={len(considered)} cap={DABBLE_MAX_LEGS}"))

    pairs = []
    conflict = False
    duplicate = False
    for i, left in enumerate(considered):
        for right in considered[i + 1 :]:
            if legs_duplicate(left, right):
                duplicate = True
            if legs_conflict(left, right):
                conflict = True
            rho = pairwise_rho(left, right)
            if rho > 0.0:
                pairs.append(
                    {
                        "left": left.get("leg_id", left.get("market_ticker")),
                        "right": right.get("leg_id", right.get("market_ticker")),
                        "rho": rho,
                    }
                )
    max_rho = max((item["rho"] for item in pairs), default=0.0)
    if conflict:
        checks.append(_check("independence", "veto", "conflicting_event_legs"))
    elif duplicate:
        checks.append(_check("independence", "veto", "duplicate_leg"))
    elif max_rho > RHO_VETO:
        checks.append(_check("independence", "veto", f"max_rho={max_rho}"))
    elif max_rho > RHO_WARN:
        checks.append(_check("independence", "warn", f"max_rho={max_rho}"))
    else:
        checks.append(_check("independence", "pass", f"max_rho={max_rho}"))

    substitution = None
    exposure_decision = "pass"
    exposure_detail = "no player over the cap"
    if isinstance(stake, (int, float)) and not isinstance(stake, bool):
        players = []
        for leg in considered:
            player = leg.get("player_id")
            if player and player not in players:
                players.append(player)
        over = []
        exposures = {}
        for player in players:
            exposures[player] = float(book_exposure.get(player, 0.0)) + float(stake)
            if exposures[player] > MAX_PLAYER_EXPOSURE_USD:
                over.append(player)
        if over and candidate is not None and candidate.get("player_id") in over:
            replacement = None
            for alternate in alternates:
                alt_player = alternate.get("player_id")
                if not alt_player or alt_player in players:
                    continue
                projected = float(book_exposure.get(alt_player, 0.0)) + float(stake)
                if projected > MAX_PLAYER_EXPOSURE_USD:
                    continue
                gate = combo_eligibility(alternate, legs)
                if gate["eligible"]:
                    replacement = alternate
                    break
            if replacement is None:
                exposure_decision = "veto"
                exposure_detail = f"exposure_cap_no_substitute:{over}"
            else:
                exposure_decision = "warn"
                exposure_detail = "exposure_cap_substitution"
                substitution = {
                    "from_player_id": candidate.get("player_id"),
                    "to_player_id": replacement.get("player_id"),
                    "to_leg_id": replacement.get("leg_id"),
                    "to_market_ticker": replacement.get("market_ticker"),
                    "exposure_before_usd": float(book_exposure.get(candidate.get("player_id"), 0.0)),
                    "exposure_if_kept_usd": exposures[candidate.get("player_id")],
                    "cap_usd": MAX_PLAYER_EXPOSURE_USD,
                    "reason": "player exposure would exceed the cap",
                }
        elif over:
            exposure_decision = "veto"
            exposure_detail = f"exposure_cap:{over}"
        else:
            exposure_detail = exposures or "no player legs"
    checks.append(_check("exposure_cap", exposure_decision, exposure_detail))

    booster_decision = "pass"
    booster_detail = "not_a_booster"
    subject = candidate if candidate is not None else None
    if subject is not None and str(subject.get("role", "")).lower() == "booster":
        failures = []
        try:
            hit = float(subject["model_hit_prob"])
            lift = 1.0 / float(subject["best_quote"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            hit = float("nan")
            lift = float("nan")
        if not math.isfinite(hit) or hit < BOOSTER_MIN_HIT:
            failures.append("hit_prob_below_min")
        if not math.isfinite(lift) or lift < BOOSTER_MIN_GROSS_LIFT:
            failures.append("multiplier_lift_below_min")
        if normalize_sport(subject.get("sport")) not in CORE_SPORTS:
            failures.append("non_core_sport")
        if _is_yes_player_prop(subject) and not _has_prot(subject):
            failures.append("missing_*PROT")
        liquid = liquidity_gate(_quote_from_leg(subject))
        if liquid["decision"] in ("veto", "reject"):
            failures.append("liquidity_" + liquid["decision"])
        if failures:
            booster_decision = "veto"
            booster_detail = ",".join(failures)
        else:
            booster_detail = f"hit={hit} lift={lift}"
    checks.append(_check("booster_eligibility", booster_decision, booster_detail))

    decision = _worst(check["decision"] for check in checks)
    return {
        "cla": "CLA-304",
        "rule_pack": GB145_ID,
        "decision": decision,
        "checks": checks,
        "max_pairwise_rho": max_rho,
        "dependence_pairs": pairs,
        "substitution": substitution,
        "protected_picks": combo.get("protected_picks") is True,
        "dollar_stake": stake_is_dollar_cents(stake) and contracts is None and unit == "USD",
    }


def _quote_from_leg(leg):
    return {
        "sport": leg.get("sport"),
        "bid": leg.get("bid"),
        "ask": leg.get("ask"),
        "depth_usd": leg.get("depth_usd"),
        "best_contracts": leg.get("best_contracts"),
        "quote_age_s": leg.get("quote_age_s"),
        "fill_fair": leg.get("fill_fair"),
    }


def _hard_cap(n_core, ladder_name):
    ladder = LADDERS[ladder_name]
    room = max(0, DABBLE_MAX_LEGS - n_core)
    return min(ladder["hard_cap_boosters"], room)


def booster_sensitivity(core_legs, booster, ladder_name, fee_on_profit=0.0):
    """CLA-305. One ladder: hard cap, optimal count, dilution-versus-lift rows."""
    if ladder_name not in LADDERS:
        raise ValueError("unknown ladder")
    ladder = LADDERS[ladder_name]
    _require_unit_interval("model_hit_prob", booster["model_hit_prob"], allow_one=True)
    _require_unit_interval("best_quote", booster["best_quote"], allow_one=False)
    base = combo_pricing(core_legs, fee_on_profit)
    hard_cap = _hard_cap(base["n_legs"], ladder_name)
    rows = []
    best_n = 0
    best_ev = None
    joint_cap = 0
    core_below = base["joint_hit_prob"] < ladder["min_joint_hit"]
    for n in range(0, hard_cap + 1):
        legs = list(core_legs) + [booster] * n
        priced = combo_pricing(legs, fee_on_profit)
        dilution = base["joint_hit_prob"] - priced["joint_hit_prob"]
        ratio = None
        if base["joint_hit_prob"] > 0.0:
            ratio = dilution / base["joint_hit_prob"]
        row = {
            "n_boosters": n,
            "total_legs": priced["n_legs"],
            "gross_multiplier": priced["gross_multiplier"],
            "multiplier_lift": priced["gross_multiplier"] / base["gross_multiplier"],
            "multiplier_delta": priced["gross_multiplier"] - base["gross_multiplier"],
            "joint_hit_prob": priced["joint_hit_prob"],
            "hit_prob_dilution": dilution,
            "hit_prob_dilution_ratio": ratio,
            "ev_per_dollar": priced["ev_per_dollar"],
            "reaches_target": priced["gross_multiplier"] + 1e-12 >= ladder["target_multiplier"],
            "below_joint_floor": priced["joint_hit_prob"] < ladder["min_joint_hit"],
        }
        if rows:
            row["delta_ev_vs_prev"] = priced["ev_per_dollar"] - rows[-1]["ev_per_dollar"]
        else:
            row["delta_ev_vs_prev"] = 0.0
        rows.append(row)
        if not row["below_joint_floor"]:
            joint_cap = n
        if not row["below_joint_floor"] and (best_ev is None or priced["ev_per_dollar"] > best_ev + 1e-12):
            best_ev = priced["ev_per_dollar"]
            best_n = n
    if core_below:
        joint_cap = 0
        best_n = 0
    reachable = any(row["reaches_target"] and not row["below_joint_floor"] for row in rows)
    n_to_target = next((row["n_boosters"] for row in rows if row["reaches_target"]), None)
    return {
        "cla": "CLA-305",
        "ladder": ladder_name,
        "target_multiplier": ladder["target_multiplier"],
        "hard_cap_boosters": hard_cap,
        "structural_cap_boosters": ladder["hard_cap_boosters"],
        "dabble_room": max(0, DABBLE_MAX_LEGS - base["n_legs"]),
        "min_joint_hit": ladder["min_joint_hit"],
        "effective_cap_boosters": 0 if core_below else joint_cap,
        "optimal_boosters": best_n,
        "target_reachable": reachable,
        "n_boosters_to_target": n_to_target,
        "core": base,
        "booster_hit_prob": float(booster["model_hit_prob"]),
        "booster_quote": float(booster["best_quote"]),
        "booster_gross_lift": 1.0 / float(booster["best_quote"]),
        "assumption": "exchangeable independent boosters; identical quote and hit probability",
        "sensitivity": rows,
    }


def booster_ladder_table(core_legs, booster, fee_on_profit=0.0):
    """CLA-305 for 100x, 250x, 500x, and 1000x."""
    table = {
        name: booster_sensitivity(core_legs, booster, name, fee_on_profit)
        for name in LADDERS
    }
    return {
        "cla": "CLA-305",
        "ladders": table,
        "optimal_by_ladder": {name: item["optimal_boosters"] for name, item in table.items()},
        "hard_cap_by_ladder": {name: item["hard_cap_boosters"] for name, item in table.items()},
    }


def combo_eligibility(leg, existing_legs=None, as_of=None):
    """CLA-306. One deterministic admission check for a leg entering a combo now."""
    existing_legs = list(existing_legs or [])
    reasons = []
    sport = normalize_sport(leg.get("sport"))
    if sport not in CORE_SPORTS:
        reasons.append("non_core_sport")

    pit_raw = leg.get("pit_ts")
    if pit_raw is None:
        reasons.append("pit_timestamp_missing")
    else:
        try:
            pit = parse_pit(pit_raw)
        except (TypeError, ValueError):
            reasons.append("pit_timestamp_invalid")
            pit = None
        if pit is not None:
            status = pit_window_status(pit)
            if status != "ok":
                reasons.append(status)
            if as_of is not None:
                try:
                    decision_time = parse_pit(as_of)
                except (TypeError, ValueError):
                    reasons.append("as_of_invalid")
                else:
                    if pit > decision_time:
                        reasons.append("future_vs_as_of")

    if _is_yes_player_prop(leg) and not _has_prot(leg):
        reasons.append("yes_player_prop_missing_*PROT")

    liquid = liquidity_gate(_quote_from_leg(leg))
    if liquid["decision"] in ("veto", "reject"):
        reasons.append("liquidity_" + liquid["decision"])
        reasons.extend(f"liquidity:{reason}" for reason in liquid["reasons"])

    for prior in existing_legs:
        if legs_duplicate(leg, prior):
            reasons.append("duplicate_leg")
            break
    for prior in existing_legs:
        if legs_conflict(leg, prior):
            reasons.append("conflicting_event_leg")
            break

    # Preserve order while dropping repeats.
    deduped = []
    for reason in reasons:
        if reason not in deduped:
            deduped.append(reason)
    return {
        "cla": "CLA-306",
        "eligible": not deduped,
        "reasons": deduped,
        "sport": sport,
        "liquidity_decision": liquid["decision"],
        "holdout_start": HOLDOUT_START.isoformat(),
        "holdout_end": HOLDOUT_END.isoformat(),
        "pre_holdout_deadline": PRE_HOLDOUT_DEADLINE.isoformat(),
    }


def _row_time_rejection(row, as_of):
    """Return a rejection reason for one MLB history row, or None to keep it."""
    sport = normalize_sport(row.get("sport", "MLB"))
    if sport != "MLB":
        return "non_mlb"
    raw = row.get("ts", row.get("pit_ts", row.get("game_ts")))
    if raw is None:
        return "timestamp_missing"
    try:
        ts = parse_pit(raw)
    except (TypeError, ValueError):
        return "timestamp_invalid"
    status = pit_window_status(ts)
    if status != "ok":
        return status
    if as_of is not None and ts >= parse_pit(as_of):
        return "future_dated"
    return None


def mlb_velocity_spin(pitches, as_of, pitcher_id=None):
    """CLA-307 / MLB-05. Rolling pitch-group velocity and spin drop.

    Eligible pitches are strictly before ``as_of`` and strictly before the
    holdout. Fatigue cannot fire until the group has ``MIN_PITCH_FLOOR``
    pitches (8 baseline + 10 in the recent window).
    """
    rejected = {}
    kept = []
    for row in pitches:
        if pitcher_id is not None and row.get("pitcher_id") not in (None, pitcher_id):
            continue
        reason = _row_time_rejection(row, as_of)
        if reason is None and row.get("pitch_type") not in PITCH_GROUP:
            reason = "unknown_pitch_type"
        if reason is not None:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        kept.append(row)

    groups_present = {}
    for row in kept:
        group = PITCH_GROUP[row["pitch_type"]]
        groups_present.setdefault(group, []).append(row)

    groups = {}
    any_flag = False
    for group, rows in sorted(groups_present.items()):
        ordered = sorted(rows, key=lambda item: parse_pit(item.get("ts")))
        # Floor is 8 baseline pitches plus at least 10 recent. The recent
        # window then grows to 15 once enough earlier pitches exist.
        recent_n = 0
        if len(ordered) >= MIN_PITCH_FLOOR:
            recent_n = min(RECENT_WINDOW, len(ordered) - MIN_BASELINE_PITCHES)
        baseline_rows = ordered[:-recent_n] if recent_n else []
        recent_rows = ordered[-recent_n:] if recent_n else []
        floor_met = (
            recent_n >= MIN_RECENT_PITCHES and len(baseline_rows) >= MIN_BASELINE_PITCHES
        )
        entry = {
            "n_pitches": len(ordered),
            "n_baseline": len(baseline_rows),
            "n_recent": len(recent_rows),
            "floor_met": floor_met,
            "min_pitch_floor": MIN_PITCH_FLOOR,
            "fatigue_flag": False,
            "severity": "none",
        }
        if floor_met:
            def _mean(rows, key):
                return round(sum(float(item[key]) for item in rows) / len(rows), 6)

            base_velo = _mean(baseline_rows, "velo")
            rec_velo = _mean(recent_rows, "velo")
            base_spin = _mean(baseline_rows, "spin")
            rec_spin = _mean(recent_rows, "spin")
            velo_drop = round(base_velo - rec_velo, 6)
            spin_drop = round(base_spin - rec_spin, 6)
            fatigue = velo_drop >= VELO_DROP_MODERATE_MPH or spin_drop >= SPIN_DROP_MODERATE_RPM
            severe = velo_drop >= VELO_DROP_SEVERE_MPH or spin_drop >= SPIN_DROP_SEVERE_RPM
            entry.update(
                {
                    "n_baseline": len(baseline_rows),
                    "n_recent": len(recent_rows),
                    "baseline_velo_mph": base_velo,
                    "recent_velo_mph": rec_velo,
                    "velo_drop_mph": velo_drop,
                    "baseline_spin_rpm": base_spin,
                    "recent_spin_rpm": rec_spin,
                    "spin_drop_rpm": spin_drop,
                    "fatigue_flag": fatigue,
                    "severity": "severe" if severe and fatigue else ("moderate" if fatigue else "none"),
                }
            )
            any_flag = any_flag or fatigue
        groups[group] = entry

    return {
        "cla": "CLA-307",
        "mlb_id": "MLB-05",
        "pitcher_id": pitcher_id,
        "as_of": None if as_of is None else parse_pit(as_of).isoformat(),
        "groups": groups,
        "fatigue_flag": any_flag,
        "rejected_rows": sum(rejected.values()),
        "rejection_counts": rejected,
        "kept_rows": len(kept),
        "thresholds": {
            "recent_window": RECENT_WINDOW,
            "min_pitch_floor": MIN_PITCH_FLOOR,
            "velo_drop_moderate_mph": VELO_DROP_MODERATE_MPH,
            "velo_drop_severe_mph": VELO_DROP_SEVERE_MPH,
            "spin_drop_moderate_rpm": SPIN_DROP_MODERATE_RPM,
            "spin_drop_severe_rpm": SPIN_DROP_SEVERE_RPM,
        },
    }


def mlb_tto_hook(history, state, as_of=None):
    """CLA-308 / MLB-04. Manager quick-hook index and outs/K cap adjustment.

    Hook propensity is shrunk toward 0.35. A fresh bullpen raises it
    (modifier 0.70 + 0.50 * freshness). Expected outs and strikeouts are
    then capped. This is a shadow adjustment, not a placement veto.
    """
    rejected = {}
    hooks = 0
    opps = 0
    manager_id = state.get("manager_id")
    for row in history:
        if manager_id is not None and row.get("manager_id") not in (None, manager_id):
            continue
        reason = _row_time_rejection(row, as_of)
        if reason is not None:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        if row.get("reached_tto3") is not True:
            continue
        if row.get("hooked_on_tto3") not in (True, False):
            rejected["inconsistent_hook"] = rejected.get("inconsistent_hook", 0) + 1
            continue
        opps += 1
        if row.get("hooked_on_tto3") is True:
            hooks += 1

    freshness = state.get("bullpen_freshness")
    if isinstance(freshness, bool) or not isinstance(freshness, (int, float)):
        raise ValueError("bullpen_freshness must be a number in [0, 1]")
    freshness = float(freshness)
    if not math.isfinite(freshness) or freshness < 0.0 or freshness > 1.0:
        raise ValueError("bullpen_freshness must be in [0, 1]")

    times_through = int(state["times_through"])
    if times_through < 1:
        raise ValueError("times_through must be >= 1")
    tto_key = 3 if times_through >= 3 else times_through
    base_outs = float(state["base_expected_outs"])
    outs_recorded = float(state["outs_recorded"])
    base_ks = float(state["base_expected_ks"])
    if base_outs <= 0.0 or outs_recorded < 0.0 or outs_recorded > base_outs or base_ks < 0.0:
        raise ValueError("outs and strikeout expectations are inconsistent")

    raw = (hooks + HOOK_PRIOR_ALPHA) / (opps + HOOK_PRIOR_STRENGTH)
    modifier = BULLPEN_MODIFIER_FLOOR + BULLPEN_MODIFIER_SPAN * freshness
    effective = min(1.0, raw * modifier)
    weight = TTO_WEIGHT[tto_key]
    blend = effective * weight
    remaining = base_outs - outs_recorded
    adjusted_remaining = remaining * (1.0 - OUTS_HAIRCUT * blend)
    adjusted_outs = outs_recorded + adjusted_remaining
    fatigue_flag = bool(state.get("fatigue_flag"))
    k_scale = adjusted_outs / base_outs
    adjusted_ks = base_ks * k_scale * (FATIGUE_K_MULTIPLIER if fatigue_flag else 1.0)
    k_line = state.get("k_prop_line")
    k_warning = k_line is not None and adjusted_ks + 1e-12 < float(k_line)

    return {
        "cla": "CLA-308",
        "mlb_id": "MLB-04",
        "manager_id": manager_id,
        "as_of": None if as_of is None else parse_pit(as_of).isoformat(),
        "opportunities_tto3": opps,
        "hooks_tto3": hooks,
        "hook_propensity": raw,
        "hook_prior_mean": HOOK_PRIOR_ALPHA / HOOK_PRIOR_STRENGTH,
        "low_history": opps < LOW_HISTORY_OPPS,
        "bullpen_freshness": freshness,
        "bullpen_modifier": modifier,
        "hook_score_effective": effective,
        "times_through": times_through,
        "tto_weight": weight,
        "base_expected_outs": base_outs,
        "outs_recorded": outs_recorded,
        "adjusted_expected_outs": adjusted_outs,
        "outs_cap_delta": adjusted_outs - base_outs,
        "base_expected_ks": base_ks,
        "fatigue_flag": fatigue_flag,
        "fatigue_k_multiplier": FATIGUE_K_MULTIPLIER if fatigue_flag else 1.0,
        "adjusted_expected_ks": adjusted_ks,
        "k_prop_line": None if k_line is None else float(k_line),
        "k_cap_warning": k_warning,
        "shadow_only": True,
        "rejected_rows": sum(rejected.values()),
        "rejection_counts": rejected,
    }


def _leg_public(leg):
    keys = (
        "leg_id",
        "sport",
        "event_id",
        "market_ticker",
        "side",
        "prop_type",
        "player_id",
        "team_id",
        "stat",
        "direction",
        "role",
        "model_hit_prob",
        "best_quote",
        "bid",
        "ask",
        "depth_usd",
        "best_contracts",
        "quote_age_s",
        "fill_fair",
        "pit_ts",
        "n_eff",
    )
    return {key: leg[key] for key in keys if key in leg}


def build_shadow(
    combo,
    candidate=None,
    book_exposure=None,
    alternates=None,
    booster=None,
    pitches=None,
    hook_history=None,
    hook_state=None,
    as_of=None,
    fee_on_profit=0.0,
):
    """Single shadow ticket for the parlay builder, Dabble 16-leg cap, and pre-bet audit."""
    legs = list(combo.get("legs") or [])
    eligibility = [combo_eligibility(leg, legs[:index], as_of=as_of) for index, leg in enumerate(legs)]
    candidate_gate = None if candidate is None else combo_eligibility(candidate, legs, as_of=as_of)
    marginal = None if candidate is None else marginal_leg_effect(legs, candidate, fee_on_profit)
    liquidity = [liquidity_gate(_quote_from_leg(leg)) for leg in legs]
    rules = evaluate_gb145(combo, candidate=candidate, book_exposure=book_exposure, alternates=alternates)
    ladders = None
    if booster is not None:
        ladders = booster_ladder_table(legs, booster, fee_on_profit)
    fatigue = None
    if pitches is not None:
        fatigue = mlb_velocity_spin(pitches, as_of, pitcher_id=(hook_state or {}).get("pitcher_id"))
    hook = None
    if hook_history is not None and hook_state is not None:
        state = dict(hook_state)
        if fatigue is not None and "fatigue_flag" not in state:
            state["fatigue_flag"] = fatigue["fatigue_flag"]
        hook = mlb_tto_hook(hook_history, state, as_of=as_of)

    blocking = []
    warnings = []
    if rules["decision"] in ("veto", "reject"):
        blocking.append("gb145_" + rules["decision"])
    elif rules["decision"] == "warn":
        warnings.append("gb145_warn")
    for gate in eligibility:
        if not gate["eligible"]:
            blocking.append("leg_ineligible")
            break
    if candidate_gate is not None and not candidate_gate["eligible"]:
        blocking.append("candidate_ineligible")
    if marginal is not None and marginal["stop"]:
        warnings.append("marginal_stop")
    if hook is not None and hook["k_cap_warning"]:
        warnings.append("pitcher_k_cap_below_prop")

    if blocking:
        decision = "veto"
    elif warnings:
        decision = "warn"
    else:
        decision = "pass"

    priced = combo_pricing(legs, fee_on_profit)
    return {
        "schema": SCHEMA,
        "research_only": True,
        "place_bets": False,
        "as_of_pit": None if as_of is None else parse_pit(as_of).isoformat(),
        "holdout": {
            "reject_from": HOLDOUT_START.isoformat(),
            "reject_through": HOLDOUT_END.isoformat(),
            "pre_holdout_deadline": PRE_HOLDOUT_DEADLINE.isoformat(),
        },
        "core_sports": list(CORE_SPORTS),
        "combo": {
            "combo_id": combo.get("combo_id"),
            "stake_usd": combo.get("stake_usd"),
            "stake_unit": combo.get("stake_unit", "USD"),
            "currency": combo.get("currency", "USD"),
            "protected_picks": combo.get("protected_picks") is True,
            "cash_before_usd": combo.get("cash_before_usd"),
            "target_ladder": combo.get("target_ladder"),
            "legs": [_leg_public(leg) for leg in legs],
            "n_legs": len(legs),
            "dabble_max_legs": DABBLE_MAX_LEGS,
            "legs_remaining": max(0, DABBLE_MAX_LEGS - len(legs)),
            "gross_multiplier": priced["gross_multiplier"],
            "joint_hit_prob": priced["joint_hit_prob"],
            "net_return_multiple": priced["net_return_multiple"],
            "ev_per_dollar": priced["ev_per_dollar"],
            "fee_on_profit": float(fee_on_profit),
        },
        "marginal_leg": marginal,
        "liquidity": liquidity,
        "gb145": rules,
        "booster_plan": ladders,
        "eligibility": eligibility,
        "candidate_eligibility": candidate_gate,
        "mlb_fatigue": fatigue,
        "mlb_tto_hook": hook,
        "pre_bet_audit": {
            "decision": decision,
            "candidate_decision": None if marginal is None else marginal["decision"],
            "blocking_reasons": blocking,
            "warnings": warnings,
            "dollar_stake_ok": rules["dollar_stake"],
            "protected_picks_on": rules["protected_picks"],
            "within_dabble_16": len(legs) <= DABBLE_MAX_LEGS,
            "fill_fair_floor": FILL_FAIR_FLOOR,
            "shadow_features_are_not_vetoes": ["CLA-307", "CLA-308"],
        },
    }


def _sample_leg(**overrides):
    base = {
        "sport": "NBA",
        "event_id": "EVT",
        "market_ticker": "NBA-SAMPLE*PROT",
        "side": "YES",
        "prop_type": "player_prop",
        "player_id": "p",
        "team_id": "T",
        "model_hit_prob": 0.70,
        "best_quote": 0.62,
        "bid": 0.60,
        "ask": 0.62,
        "depth_usd": 2000.0,
        "best_contracts": 100,
        "quote_age_s": 12.0,
        "pit_ts": "2026-12-27T18:00:00-05:00",
        "n_eff": 80,
        "role": "core",
    }
    base.update(overrides)
    return base


def example_inputs():
    """Fixed synthetic book dated 2026-12-27. No market data."""
    as_of = "2026-12-27T20:00:00-05:00"
    legs = [
        _sample_leg(
            leg_id="L1",
            sport="NBA",
            event_id="NBA-20261227-A",
            market_ticker="NBA-PTS-A1-O25*PROT",
            player_id="A1",
            team_id="ATL",
            model_hit_prob=0.70,
            best_quote=0.62,
            bid=0.60,
            ask=0.62,
        ),
        _sample_leg(
            leg_id="L2",
            sport="NFL",
            event_id="NFL-20261227-B",
            market_ticker="NFL-REC-B1-O5*PROT",
            player_id="B1",
            team_id="BUF",
            model_hit_prob=0.68,
            best_quote=0.60,
            bid=0.58,
            ask=0.60,
            depth_usd=1800.0,
        ),
        _sample_leg(
            leg_id="L3",
            sport="NHL",
            event_id="NHL-20261227-C",
            market_ticker="NHL-TOTAL-C-U6.5",
            side="NO",
            prop_type="total",
            player_id=None,
            team_id=None,
            model_hit_prob=0.66,
            best_quote=0.58,
            bid=0.56,
            ask=0.58,
            depth_usd=900.0,
            best_contracts=40,
        ),
    ]
    candidate = _sample_leg(
        leg_id="M1",
        sport="NBA",
        event_id="NBA-20261227-D",
        market_ticker="NBA-REB-D1-O8*PROT",
        player_id="D1",
        team_id="DET",
        model_hit_prob=0.72,
        best_quote=0.60,
        bid=0.58,
        ask=0.60,
        n_eff=8,
        role="marginal",
    )
    booster = _sample_leg(
        leg_id="BOOST",
        sport="MLB",
        event_id="MLB-BOOST",
        market_ticker="MLB-BOOSTER",
        side="NO",
        prop_type="total",
        player_id=None,
        model_hit_prob=0.64,
        best_quote=0.55,
        bid=0.53,
        ask=0.55,
        depth_usd=700.0,
        best_contracts=40,
        role="booster",
        n_eff=100,
    )
    pitches = []
    for index in range(20):
        pitches.append(
            {
                "pitcher_id": "P1",
                "sport": "MLB",
                "pitch_type": "FF",
                "velo": 96.0,
                "spin": 2300.0,
                "ts": f"2026-12-27T18:{index:02d}:00-05:00",
            }
        )
    for index in range(15):
        pitches.append(
            {
                "pitcher_id": "P1",
                "sport": "MLB",
                "pitch_type": "FF",
                "velo": 94.2,
                "spin": 2240.0,
                "ts": f"2026-12-27T19:{index:02d}:00-05:00",
            }
        )
    # Leakage rows. They must not move the baseline or the recent window.
    pitches.append(
        {
            "pitcher_id": "P1",
            "sport": "MLB",
            "pitch_type": "FF",
            "velo": 80.0,
            "spin": 1000.0,
            "ts": "2026-12-27T20:00:00-05:00",
        }
    )
    pitches.append(
        {
            "pitcher_id": "P1",
            "sport": "MLB",
            "pitch_type": "FF",
            "velo": 80.0,
            "spin": 1000.0,
            "ts": "2026-12-28T12:00:00-05:00",
        }
    )
    history = []
    for index in range(10):
        history.append(
            {
                "manager_id": "MGR1",
                "sport": "MLB",
                "game_ts": f"2026-08-{index + 1:02d}T19:00:00-04:00",
                "reached_tto3": True,
                "hooked_on_tto3": index < 6,
            }
        )
    history.append(
        {
            "manager_id": "MGR1",
            "sport": "MLB",
            "game_ts": "2026-12-28T13:00:00-05:00",
            "reached_tto3": True,
            "hooked_on_tto3": True,
        }
    )
    combo = {
        "combo_id": "shadow-sample-1",
        "stake_usd": 10.00,
        "stake_unit": "USD",
        "currency": "USD",
        "protected_picks": True,
        "cash_before_usd": 100.00,
        "target_ladder": "100x",
        "legs": legs,
    }
    hook_state = {
        "manager_id": "MGR1",
        "pitcher_id": "P1",
        "bullpen_freshness": 0.80,
        "times_through": 3,
        "base_expected_outs": 18.0,
        "outs_recorded": 14.0,
        "base_expected_ks": 7.0,
        "k_prop_line": 5.5,
    }
    return {
        "combo": combo,
        "candidate": candidate,
        "book_exposure": {"A1": 10.0},
        "alternates": [],
        "booster": booster,
        "pitches": pitches,
        "hook_history": history,
        "hook_state": hook_state,
        "as_of": as_of,
        "fee_on_profit": 0.0,
    }


def example_shadow():
    return build_shadow(**example_inputs())


def synthetic_walk_forward():
    """27 pre-holdout days. The calibrated probability is the synthetic truth.

    This checks that the stop rule separates the synthetic hits. It is not
    a market result and it is not evidence of an edge.
    """
    core_a = _sample_leg(
        leg_id="C1",
        event_id="WF-A",
        market_ticker="WF-A*PROT",
        player_id="WA",
        model_hit_prob=0.66,
        best_quote=0.60,
        n_eff=200,
    )
    core_b = _sample_leg(
        leg_id="C2",
        sport="NFL",
        event_id="WF-B",
        market_ticker="WF-B*PROT",
        player_id="WB",
        team_id="NYJ",
        model_hit_prob=0.64,
        best_quote=0.58,
        bid=0.56,
        ask=0.58,
        n_eff=200,
    )
    rows = []
    for i in range(27):
        pit = datetime(2026, 12, 1, 18, 0, tzinfo=NY) + timedelta(days=i)
        p_model = 0.50 + (i % 6) * 0.03
        n_eff = 4 if i % 2 == 0 else 100
        candidate = _sample_leg(
            leg_id=f"W{i}",
            sport="NHL",
            event_id=f"WF-{i}",
            market_ticker="WF-C",
            side="NO",
            prop_type="total",
            player_id=None,
            model_hit_prob=p_model,
            best_quote=0.56,
            bid=0.54,
            ask=0.56,
            depth_usd=800.0,
            best_contracts=40,
            n_eff=n_eff,
            pit_ts=pit.isoformat(),
            role="marginal",
        )
        effect = marginal_leg_effect([core_a, core_b], candidate, fee_on_profit=0.0)
        u = ((i * 17 + 3) % 100) / 100.0
        realized_hit = u < effect["calibrated_hit_prob"]
        rows.append(
            {
                "day_index": i,
                "pit_ts": pit.isoformat(),
                "model_hit_prob": p_model,
                "n_eff": n_eff,
                "calibrated_hit_prob": effect["calibrated_hit_prob"],
                "break_even_marginal_hit_prob": effect["break_even_marginal_hit_prob"],
                "delta_ev": effect["delta_ev"],
                "decision": effect["decision"],
                "stop_reasons": list(effect["stop_reasons"]),
                "synthetic_hit": realized_hit,
            }
        )

    def _rate(subset):
        if not subset:
            return None
        return sum(1 for row in subset if row["synthetic_hit"]) / len(subset)

    added = [row for row in rows if row["decision"] == "add"]
    stopped = [row for row in rows if row["decision"] == "stop"]
    calibration_only = [
        row
        for row in stopped
        if row["delta_ev"] > 0.0 and "marginal_calibration_hurts_true_win_rate" in row["stop_reasons"]
    ]

    def _mean(subset, key):
        return sum(row[key] for row in subset) / len(subset)

    return {
        "label": "synthetic_deterministic_not_market_data",
        "dgp": (
            "synthetic truth equals calibrated hit probability; "
            "a single lattice draw uses u=((i*17+3)%100)/100 and is not a validation"
        ),
        "window": "2026-12-01..2026-12-27",
        "n_days": len(rows),
        "n_add": len(added),
        "n_stop": len(stopped),
        "n_calibration_stop_despite_raw_ev_gain": len(calibration_only),
        "mean_calibrated_hit_prob_when_added": _mean(added, "calibrated_hit_prob"),
        "mean_calibrated_hit_prob_when_stopped": _mean(stopped, "calibrated_hit_prob"),
        "lattice_hit_rate_when_added": _rate(added),
        "lattice_hit_rate_when_stopped": _rate(stopped),
        "lattice_separates_hits": _rate(added) > _rate(stopped),
        "mean_delta_ev_when_added": _mean(added, "delta_ev"),
        "mean_delta_ev_when_stopped": _mean(stopped, "delta_ev"),
        "rows": rows,
    }


def quantitative_snapshot():
    """Numbers the report quotes. All synthetic."""
    core = [
        _sample_leg(model_hit_prob=0.80, best_quote=0.70, player_id=None, prop_type="total", side="NO", market_ticker="CORE"),
    ]
    candidate = _sample_leg(
        model_hit_prob=0.70,
        best_quote=0.58,
        n_eff=4,
        player_id=None,
        prop_type="total",
        side="NO",
        market_ticker="CAND",
    )
    zero = marginal_leg_effect(core, candidate, fee_on_profit=0.0)
    ten = marginal_leg_effect(core, candidate, fee_on_profit=0.10)
    return {
        "candidate_quote": candidate["best_quote"],
        "fee_zero_break_even": zero["break_even_marginal_hit_prob"],
        "fee_zero_delta_multiplier": zero["delta_multiplier"],
        "fee_zero_delta_joint_hit_prob": zero["delta_joint_hit_prob"],
        "fee_zero_delta_ev": zero["delta_ev"],
        "fee_10pct_break_even": ten["break_even_marginal_hit_prob"],
        "fee_10pct_delta_ev": ten["delta_ev"],
        "small_sample_calibrated_hit_prob": zero["calibrated_hit_prob"],
        "small_sample_decision": zero["decision"],
    }
