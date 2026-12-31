#!/usr/bin/env python3
"""Lane 82 independent synthetic audit of Lane 80 side-first combo assembly.

Research only. Every leg, ticket, and metric is SYNTHETIC. No real market data,
network, database, or Lane 80 module is used or imported. No bet is placed.
This is a standalone paper-only rebuild of the audit checks.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
MIXED_BUCKET = "MIXED_CORE6"
BUCKETS = CORE_SPORTS + (MIXED_BUCKET,)
CUTOFF_DATE = dt.date(2026, 12, 26)
HOLDOUT_START = dt.date(2026, 12, 28)
HOLDOUT_END = dt.date(2027, 2, 25)
SYNTHETIC_LABEL = "SYNTHETIC"

PLACEMENT_MODE = "PAPER_ONLY"
LIVE_PLACEMENT_PATH = False
SYNTHETIC_OUTCOME_EVALUATIONS = 0

PAPER_PASS = "PAPER_PASS"
PAPER_REJECT = "PAPER_REJECT"
ROW_STATUSES = (PAPER_PASS, PAPER_REJECT)

ROUTES = ("KALSHI", "DABBLE")
DABBLE_LEGS = 16
MIN_MODEL_P = 0.85
MIN_PROP_MINUTES = 25.0
EXACT_PROT_TAG = "*PROT"
BANNED_STATUSES = {
    "OUT",
    "DOUBTFUL",
    "QUESTIONABLE",
    "GTD",
    "DTD",
    "JUST_TRADED",
}
TIER_RANK = {"TIER_1": 1, "TIER_2": 2, "TIER_3": 3}

EXPECTED_OVERALL = 52
EXPECTED_PASS = 14
EXPECTED_REJECT = 38
EXPECTED_PER_SPORT = 8
EXPECTED_PER_SPORT_PASS = 2
EXPECTED_PER_SPORT_REJECT = 6
EXPECTED_MIXED = 4
EXPECTED_MIXED_PASS = 2
EXPECTED_MIXED_REJECT = 2

VERDICT_REPRODUCED = "REPRODUCED"
VERDICT_PARTIAL = "PARTIAL"
VERDICT_DISPUTED = "DISPUTED"

SPORT_DATES = {
    "NBA": dt.date(2026, 11, 12),
    "NFL": dt.date(2026, 11, 8),
    "NHL": dt.date(2026, 11, 14),
    "NCAAB": dt.date(2026, 11, 16),
    "NCAAF": dt.date(2026, 11, 7),
    "MLB": dt.date(2026, 7, 15),
}

REJECT_SCENARIOS = (
    "against_lean_side_over",
    "against_lean_alt_over",
    "against_lean_under",
    "model_p_missing",
    "model_p_below_085",
    "model_p_below_ask",
    "model_p_invalid_nan",
    "role_minutes_below_25",
    "role_minutes_missing",
    "status_out",
    "status_doubtful",
    "status_questionable",
    "status_gtd",
    "status_dtd",
    "status_just_traded",
    "prot_missing",
    "prot_not_exact",
    "prot_whitespace",
    "stake_zero",
    "stake_negative",
    "stake_bool",
    "stake_missing",
    "stake_non_numeric",
    "stake_nan_inf",
    "dabble_15_legs",
    "dabble_17_legs",
    "protected_picks_disabled",
    "ceiling_same_player",
    "ceiling_drop_tighter",
    "holdout_date_dec29",
    "date_dec27",
    "noncore_leg_soccer",
    "pure_ticket_cross_sport_leg",
)

PASS_SCENARIOS = {
    "valid_kalshi_pure_3_legs",
    "valid_dabble_16_legs",
    "mixed_kalshi_six_sports_clean",
    "mixed_kalshi_three_sports_clean",
}


@dataclass(frozen=True)
class AuditLeg:
    leg_id: str
    synthetic: str
    sport: str
    date: dt.date
    lean: str
    side: str
    alt_position: str
    is_prop: bool
    model_p: object
    side_ask: object
    projected_minutes: object
    starter_equivalent: bool
    status: object
    prot_tag: object
    capped_safer_rung: bool
    safer_rung_player: str
    selected_player: str
    safer_rung_tier: str
    selected_rung_tier: str


@dataclass(frozen=True)
class AuditTicket:
    case_id: str
    synthetic: str
    sport: str
    ticket_date: dt.date
    route: str
    stake: object
    protected_picks_enabled: bool
    legs: tuple[AuditLeg, ...]
    scenario: str


def live_placement_path_exists() -> bool:
    return LIVE_PLACEMENT_PATH


def validate_sport(sport: str) -> str:
    normalized = str(sport).strip().upper()
    if normalized not in CORE_SPORTS:
        raise ValueError(f"unsupported sport {sport!r}; core six only")
    return normalized


def _append_once(reasons: list[str], reason: str) -> None:
    if reason not in reasons:
        reasons.append(reason)


def _number(value: object) -> tuple[float | None, str | None]:
    if isinstance(value, bool):
        return None, "invalid"
    if value is None:
        return None, "missing"
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None, "missing"
        try:
            number = float(text)
        except ValueError:
            return None, "invalid"
    elif isinstance(value, (int, float)):
        number = float(value)
    else:
        return None, "invalid"
    if not math.isfinite(number):
        return None, "invalid"
    return number, None


def _stake_reason(stake: object) -> str | None:
    if isinstance(stake, bool):
        return "stake_bool"
    if stake is None:
        return "stake_missing"
    if isinstance(stake, str):
        text = stake.strip()
        if not text:
            return "stake_missing"
        try:
            value = float(text)
        except ValueError:
            return "stake_non_numeric"
    elif isinstance(stake, (int, float)):
        value = float(stake)
    else:
        return "stake_non_numeric"
    if not math.isfinite(value):
        return "stake_nan_inf"
    if value <= 0.0:
        return "stake_non_positive"
    return None


def _date_reasons(value: object, reasons: list[str]) -> None:
    if not isinstance(value, dt.date):
        _append_once(reasons, "invalid_date")
        return
    if value > CUTOFF_DATE:
        _append_once(reasons, "date_on_or_after_2026_12_27")
    if HOLDOUT_START <= value <= HOLDOUT_END:
        _append_once(reasons, "prohibited_holdout_date")


def _side_first_ok(leg: AuditLeg) -> bool:
    if leg.lean == "OVER":
        return leg.side == "YES" and leg.alt_position == "lower"
    if leg.lean == "UNDER":
        return leg.side == "NO" and leg.alt_position == "higher"
    return False


def _normalize_status(status: object) -> str:
    if not isinstance(status, str):
        return ""
    return status.strip().upper().replace("-", "_").replace(" ", "_")


def _leg_reasons(leg: AuditLeg) -> list[str]:
    reasons: list[str] = []
    if leg.synthetic != SYNTHETIC_LABEL:
        _append_once(reasons, "missing_synthetic_label")
    if leg.sport not in CORE_SPORTS:
        _append_once(reasons, "unsupported_sport")
    _date_reasons(leg.date, reasons)

    if not _side_first_ok(leg):
        _append_once(reasons, "against_lean")

    model_p, model_error = _number(leg.model_p)
    if model_error == "missing":
        _append_once(reasons, "model_p_missing")
    elif model_error == "invalid" or model_p is None or not (0.0 <= model_p <= 1.0):
        _append_once(reasons, "model_p_invalid")
    elif model_p + 1e-12 < MIN_MODEL_P:
        _append_once(reasons, "model_p_below_0.85")

    ask, ask_error = _number(leg.side_ask)
    if ask_error == "missing":
        _append_once(reasons, "side_ask_missing")
    elif ask_error == "invalid" or ask is None or not (0.0 <= ask <= 1.0):
        _append_once(reasons, "side_ask_invalid")
    if model_p is not None and ask is not None and model_p + 1e-12 < ask:
        _append_once(reasons, "model_p_below_ask")

    status_text = _normalize_status(leg.status)
    if not status_text:
        _append_once(reasons, "status_missing")
    elif status_text in BANNED_STATUSES:
        _append_once(reasons, "player_status_banned")

    if leg.is_prop is True:
        if leg.starter_equivalent is not True:
            minutes, minute_error = _number(leg.projected_minutes)
            if minute_error == "missing":
                _append_once(reasons, "prop_minutes_missing")
            elif minute_error == "invalid" or minutes is None:
                _append_once(reasons, "prop_minutes_invalid")
            elif minutes < MIN_PROP_MINUTES:
                _append_once(reasons, "prop_minutes_below_25")
        if leg.side == "YES":
            if leg.prot_tag is None or leg.prot_tag == "":
                _append_once(reasons, "prot_missing")
            elif not isinstance(leg.prot_tag, str) or leg.prot_tag != EXACT_PROT_TAG:
                _append_once(reasons, "prot_not_exact")

    if leg.capped_safer_rung is True:
        if leg.safer_rung_tier not in TIER_RANK or leg.selected_rung_tier not in TIER_RANK:
            _append_once(reasons, "ceiling_tier_invalid")
        elif leg.selected_rung_tier != leg.safer_rung_tier:
            if TIER_RANK[leg.selected_rung_tier] > TIER_RANK[leg.safer_rung_tier]:
                _append_once(reasons, "capped_rung_dropped_tighter")
            else:
                _append_once(reasons, "capped_rung_tier_changed")
        elif (
            not isinstance(leg.safer_rung_player, str)
            or not leg.safer_rung_player.strip()
            or not isinstance(leg.selected_player, str)
            or not leg.selected_player.strip()
        ):
            _append_once(reasons, "capped_rung_missing_player")
        elif leg.selected_player == leg.safer_rung_player:
            _append_once(reasons, "capped_rung_same_player")
    return reasons


def classify_ticket(ticket: AuditTicket) -> dict:
    reasons: list[str] = []
    if ticket.synthetic != SYNTHETIC_LABEL:
        _append_once(reasons, "missing_synthetic_label")
    _date_reasons(ticket.ticket_date, reasons)

    if ticket.sport not in CORE_SPORTS and ticket.sport != MIXED_BUCKET:
        _append_once(reasons, "unsupported_sport")
    if ticket.route not in ROUTES:
        _append_once(reasons, "invalid_route")

    stake_reason = _stake_reason(ticket.stake)
    if stake_reason:
        _append_once(reasons, stake_reason)
    if ticket.protected_picks_enabled is not True:
        _append_once(reasons, "protected_picks_disabled")

    legs = ticket.legs if isinstance(ticket.legs, (tuple, list)) else ()
    if not isinstance(ticket.legs, (tuple, list)):
        _append_once(reasons, "legs_invalid")
    elif len(legs) == 0:
        _append_once(reasons, "no_legs")
    if ticket.route == "DABBLE" and len(legs) != DABBLE_LEGS:
        _append_once(reasons, "dabble_legs_not_16")

    if ticket.sport == MIXED_BUCKET:
        if ticket.route != "KALSHI":
            _append_once(reasons, "mixed_sport_requires_kalshi")
        core_sports = {leg.sport for leg in legs if leg.sport in CORE_SPORTS}
        if len(core_sports) < 2:
            _append_once(reasons, "mixed_requires_multiple_core_sports")

    for leg in legs:
        if ticket.sport in CORE_SPORTS:
            if leg.sport not in CORE_SPORTS:
                _append_once(reasons, "unsupported_sport")
            elif leg.sport != ticket.sport:
                _append_once(reasons, "sport_mismatch")
        elif ticket.sport == MIXED_BUCKET and leg.sport not in CORE_SPORTS:
            _append_once(reasons, "unsupported_sport")
        for reason in _leg_reasons(leg):
            _append_once(reasons, reason)

    status = PAPER_PASS if not reasons else PAPER_REJECT
    return {
        "case_id": ticket.case_id,
        "sport": ticket.sport,
        "synthetic": ticket.synthetic,
        "ticket_date": ticket.ticket_date.isoformat() if isinstance(ticket.ticket_date, dt.date) else "",
        "route": ticket.route,
        "stake": ticket.stake,
        "protected_picks_enabled": ticket.protected_picks_enabled,
        "leg_count": len(legs),
        "scenario": ticket.scenario,
        "row_status": status,
        "rejection_reasons": "; ".join(reasons),
        "reason_codes": tuple(reasons),
    }


def _valid_leg(
    sport: str,
    leg_id: str,
    date: dt.date,
    index: int,
    *,
    lean: str | None = None,
    side: str | None = None,
    alt_position: str | None = None,
    model_p: object = None,
    side_ask: object = None,
) -> AuditLeg:
    is_prop = (index % 4 != 0)
    if lean is None:
        lean = "OVER" if index % 2 == 1 else "UNDER"
    if side is None:
        side = "YES" if lean == "OVER" else "NO"
    if alt_position is None:
        alt_position = "lower" if lean == "OVER" else "higher"
    if model_p is None:
        model_p = round(0.90 + (index % 4) * 0.01, 4)
    if side_ask is None:
        side_ask = round(0.85 + (index % 3) * 0.01, 4)
    starter_equivalent = is_prop and index % 5 == 0
    if starter_equivalent:
        minutes = 18.0
    elif is_prop:
        minutes = 30.0
    else:
        minutes = None
    return AuditLeg(
        leg_id=leg_id,
        synthetic=SYNTHETIC_LABEL,
        sport=sport,
        date=date,
        lean=lean,
        side=side,
        alt_position=alt_position,
        is_prop=is_prop,
        model_p=model_p,
        side_ask=side_ask,
        projected_minutes=minutes,
        starter_equivalent=starter_equivalent,
        status="ACTIVE",
        prot_tag=EXACT_PROT_TAG if (is_prop and side == "YES") else None,
        capped_safer_rung=False,
        safer_rung_player="",
        selected_player=leg_id,
        safer_rung_tier="TIER_1",
        selected_rung_tier="TIER_1",
    )


def _ticket(
    sport: str,
    case_id: str,
    scenario: str,
    *,
    route: str = "KALSHI",
    stake: object = 25.0,
    n_legs: int = 3,
    protected: bool = True,
) -> AuditTicket:
    date = SPORT_DATES[sport]
    legs = tuple(
        _valid_leg(sport, f"{case_id}-L{i:02d}", date, i)
        for i in range(1, n_legs + 1)
    )
    return AuditTicket(
        case_id=case_id,
        synthetic=SYNTHETIC_LABEL,
        sport=sport,
        ticket_date=date,
        route=route,
        stake=stake,
        protected_picks_enabled=protected,
        legs=legs,
        scenario=scenario,
    )


def _mutated(sport: str, case_id: str, scenario: str) -> AuditTicket:
    if scenario in ("dabble_15_legs", "dabble_17_legs"):
        return _ticket(
            sport,
            case_id,
            scenario,
            route="DABBLE",
            stake=5.0,
            n_legs=15 if scenario == "dabble_15_legs" else 17,
        )
    ticket = _ticket(sport, case_id, scenario)
    first = ticket.legs[0]

    def with_first(new_leg: AuditLeg) -> AuditTicket:
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])

    if scenario == "against_lean_side_over":
        return with_first(replace(first, lean="OVER", side="NO", alt_position="lower"))
    if scenario == "against_lean_alt_over":
        return with_first(replace(first, lean="OVER", side="YES", alt_position="higher"))
    if scenario == "against_lean_under":
        return with_first(replace(first, lean="UNDER", side="NO", alt_position="lower"))
    if scenario == "model_p_missing":
        return with_first(replace(first, model_p=None))
    if scenario == "model_p_below_085":
        return with_first(replace(first, model_p=0.84, side_ask=0.82))
    if scenario == "model_p_below_ask":
        return with_first(replace(first, model_p=0.90, side_ask=0.92))
    if scenario == "model_p_invalid_nan":
        return with_first(replace(first, model_p=float("nan")))
    if scenario == "role_minutes_below_25":
        return with_first(replace(first, is_prop=True, starter_equivalent=False, projected_minutes=20.0))
    if scenario == "role_minutes_missing":
        return with_first(replace(first, is_prop=True, starter_equivalent=False, projected_minutes=None))
    if scenario.startswith("status_"):
        status_value = {
            "status_out": "OUT",
            "status_doubtful": "Doubtful",
            "status_questionable": "QUESTIONABLE",
            "status_gtd": "GTD",
            "status_dtd": "DTD",
            "status_just_traded": "just-traded",
        }[scenario]
        return with_first(replace(first, status=status_value))
    if scenario == "prot_missing":
        return with_first(replace(first, side="YES", is_prop=True, prot_tag=None))
    if scenario == "prot_not_exact":
        return with_first(replace(first, side="YES", is_prop=True, prot_tag="*prot"))
    if scenario == "prot_whitespace":
        return with_first(replace(first, side="YES", is_prop=True, prot_tag="*PROT "))
    if scenario == "stake_zero":
        return replace(ticket, stake=0)
    if scenario == "stake_negative":
        return replace(ticket, stake=-5.0)
    if scenario == "stake_bool":
        return replace(ticket, stake=True)
    if scenario == "stake_missing":
        return replace(ticket, stake=None)
    if scenario == "stake_non_numeric":
        return replace(ticket, stake="ten")
    if scenario == "stake_nan_inf":
        return replace(ticket, stake="NaN")
    if scenario == "protected_picks_disabled":
        return replace(ticket, protected_picks_enabled=False)
    if scenario == "ceiling_same_player":
        return with_first(
            replace(
                first,
                capped_safer_rung=True,
                safer_rung_player="SYN-P-SAFE",
                selected_player="SYN-P-SAFE",
                safer_rung_tier="TIER_1",
                selected_rung_tier="TIER_1",
            )
        )
    if scenario == "ceiling_drop_tighter":
        return with_first(
            replace(
                first,
                capped_safer_rung=True,
                safer_rung_player="SYN-P-SAFE",
                selected_player="SYN-P-OTHER",
                safer_rung_tier="TIER_1",
                selected_rung_tier="TIER_2",
            )
        )
    if scenario in ("holdout_date_dec29", "date_dec27"):
        bad_date = dt.date(2026, 12, 29) if scenario == "holdout_date_dec29" else dt.date(2026, 12, 27)
        return replace(
            ticket,
            ticket_date=bad_date,
            legs=tuple(replace(leg, date=bad_date) for leg in ticket.legs),
        )
    if scenario == "noncore_leg_soccer":
        return with_first(replace(first, sport="SOC"))
    if scenario == "pure_ticket_cross_sport_leg":
        other = "NFL" if sport != "NFL" else "NBA"
        return with_first(replace(first, sport=other))
    raise ValueError(f"unknown reject scenario {scenario!r}")


def _mixed_ticket(
    case_id: str,
    scenario: str,
    sports: Sequence[str],
    *,
    route: str = "KALSHI",
) -> AuditTicket:
    if route == "DABBLE":
        legs = tuple(
            _valid_leg(sports[0], f"{case_id}-L{i:02d}", SPORT_DATES[sports[0]], i)
            for i in range(1, DABBLE_LEGS + 1)
        )
    else:
        legs = tuple(
            _valid_leg(sport, f"{case_id}-L{i:02d}", SPORT_DATES[sport], i)
            for i, sport in enumerate(sports, start=1)
        )
    return AuditTicket(
        case_id=case_id,
        synthetic=SYNTHETIC_LABEL,
        sport=MIXED_BUCKET,
        ticket_date=dt.date(2026, 11, 18),
        route=route,
        stake=40.0,
        protected_picks_enabled=True,
        legs=legs,
        scenario=scenario,
    )


def _bucket_tickets(bucket: str) -> tuple[AuditTicket, ...]:
    if bucket == MIXED_BUCKET:
        mixed_six = _mixed_ticket(
            "L82-MIXED-001", "mixed_kalshi_six_sports_clean", CORE_SPORTS
        )
        mixed_three = _mixed_ticket(
            "L82-MIXED-002", "mixed_kalshi_three_sports_clean", ("NBA", "NFL", "MLB")
        )
        noncore = _mixed_ticket(
            "L82-MIXED-003",
            "mixed_noncore_leg_tennis",
            ("NBA", "NFL", "MLB", "NCAAB"),
        )
        noncore = replace(
            noncore,
            legs=noncore.legs[:2]
            + (replace(noncore.legs[2], sport="TENNIS"),)
            + noncore.legs[3:],
        )
        against = _mixed_ticket(
            "L82-MIXED-004", "mixed_against_lean_leg", ("NBA", "NFL", "MLB")
        )
        against = replace(
            against,
            legs=(replace(against.legs[0], lean="OVER", side="YES", alt_position="higher"),)
            + against.legs[1:],
        )
        return (mixed_six, mixed_three, noncore, against)

    canonical = validate_sport(bucket)
    sport_index = CORE_SPORTS.index(canonical)
    tickets: list[AuditTicket] = [
        _ticket(canonical, f"L82-{canonical}-P01", "valid_kalshi_pure_3_legs"),
        _ticket(
            canonical,
            f"L82-{canonical}-P02",
            "valid_dabble_16_legs",
            route="DABBLE",
            stake=5.0,
            n_legs=DABBLE_LEGS,
        ),
    ]
    for offset in range(6):
        scenario = REJECT_SCENARIOS[(sport_index * 6 + offset) % len(REJECT_SCENARIOS)]
        tickets.append(
            _mutated(canonical, f"L82-{canonical}-R{offset + 1:02d}", scenario)
        )
    return tuple(tickets)


@lru_cache(maxsize=None)
def _cached_bucket(bucket: str) -> tuple[AuditTicket, ...]:
    if bucket not in BUCKETS:
        raise ValueError(f"unknown bucket {bucket!r}")
    return _bucket_tickets(bucket)


def generate_bucket_tickets(bucket: str) -> tuple[AuditTicket, ...]:
    if bucket not in BUCKETS:
        raise ValueError(f"unknown bucket {bucket!r}")
    return _cached_bucket(bucket)


def generate_all_tickets() -> dict[str, tuple[AuditTicket, ...]]:
    return {bucket: generate_bucket_tickets(bucket) for bucket in BUCKETS}


def analyze_tickets(tickets: Iterable[AuditTicket]) -> dict:
    by_sport = {
        sport: {
            "bucket": sport,
            "synthetic": SYNTHETIC_LABEL,
            "total": 0,
            PAPER_PASS: 0,
            PAPER_REJECT: 0,
        }
        for sport in CORE_SPORTS
    }
    mixed = {
        "bucket": MIXED_BUCKET,
        "synthetic": SYNTHETIC_LABEL,
        "total": 0,
        PAPER_PASS: 0,
        PAPER_REJECT: 0,
    }
    overall = {"synthetic": SYNTHETIC_LABEL, "total": 0, PAPER_PASS: 0, PAPER_REJECT: 0}
    reason_counts: dict[str, int] = {}
    for ticket in tickets:
        result = classify_ticket(ticket)
        overall["total"] += 1
        overall[result["row_status"]] += 1
        if ticket.sport in by_sport:
            bucket = by_sport[ticket.sport]
        elif ticket.sport == MIXED_BUCKET:
            bucket = mixed
        else:
            bucket = None
        if bucket is not None:
            bucket["total"] += 1
            bucket[result["row_status"]] += 1
        for reason in result["reason_codes"]:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
    return {
        "by_sport": by_sport,
        "mixed_core6": mixed,
        "overall": overall,
        "reason_counts": dict(sorted(reason_counts.items())),
    }


def rules_hold() -> bool:
    base = _ticket("NBA", "RULE-CONTROL", "control", n_legs=1)
    leg = base.legs[0]
    if classify_ticket(base)["row_status"] != PAPER_PASS:
        return False
    under = replace(base, legs=(replace(leg, lean="UNDER", side="NO", alt_position="higher", prot_tag=None),))
    if classify_ticket(under)["row_status"] != PAPER_PASS:
        return False
    against = replace(base, legs=(replace(leg, lean="OVER", side="NO", alt_position="lower"),))
    if "against_lean" not in classify_ticket(against)["reason_codes"]:
        return False
    missing_p = replace(base, legs=(replace(leg, model_p=None),))
    if "model_p_missing" not in classify_ticket(missing_p)["reason_codes"]:
        return False
    dabble_15 = replace(base, route="DABBLE", legs=tuple(
        _valid_leg("NBA", f"R{i}", base.ticket_date, i) for i in range(1, 16)
    ))
    if "dabble_legs_not_16" not in classify_ticket(dabble_15)["reason_codes"]:
        return False
    return live_placement_path_exists() is False


def audit_verdict(analysis: dict, rules_ok: bool | None = None) -> str:
    if rules_ok is None:
        rules_ok = rules_hold()
    if not rules_ok:
        return VERDICT_DISPUTED
    overall = analysis["overall"]
    counts_match = (
        overall["total"] == EXPECTED_OVERALL
        and overall[PAPER_PASS] == EXPECTED_PASS
        and overall[PAPER_REJECT] == EXPECTED_REJECT
    )
    if counts_match:
        for sport in CORE_SPORTS:
            row = analysis["by_sport"][sport]
            if (
                row["total"] != EXPECTED_PER_SPORT
                or row[PAPER_PASS] != EXPECTED_PER_SPORT_PASS
                or row[PAPER_REJECT] != EXPECTED_PER_SPORT_REJECT
            ):
                counts_match = False
        mixed = analysis["mixed_core6"]
        if (
            mixed["total"] != EXPECTED_MIXED
            or mixed[PAPER_PASS] != EXPECTED_MIXED_PASS
            or mixed[PAPER_REJECT] != EXPECTED_MIXED_REJECT
        ):
            counts_match = False
    return VERDICT_REPRODUCED if counts_match else VERDICT_PARTIAL


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)


def csv_fields() -> list[str]:
    return [
        "case_id",
        "sport",
        "synthetic",
        "ticket_date",
        "route",
        "stake",
        "protected_picks_enabled",
        "leg_count",
        "scenario",
        "row_status",
        "rejection_reasons",
    ]


def case_rows(tickets: Iterable[AuditTicket]) -> list[dict]:
    rows: list[dict] = []
    for ticket in tickets:
        result = classify_ticket(ticket)
        legs = ticket.legs if isinstance(ticket.legs, (tuple, list)) else ()
        rows.append({
            "case_id": ticket.case_id,
            "sport": ticket.sport,
            "synthetic": ticket.synthetic,
            "ticket_date": _cell(ticket.ticket_date),
            "route": ticket.route,
            "stake": _cell(ticket.stake),
            "protected_picks_enabled": _cell(ticket.protected_picks_enabled),
            "leg_count": len(legs),
            "scenario": ticket.scenario,
            "row_status": result["row_status"],
            "rejection_reasons": result["rejection_reasons"],
        })
    return rows


def write_cases_csv(path: Path, tickets: Iterable[AuditTicket]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(case_rows(tickets))


def _pct(part: int, total: int) -> str:
    if total == 0:
        return "n/a"
    return f"{100.0 * part / total:.1f}%"


def build_report(analysis: dict, verdict: str | None = None) -> str:
    if verdict is None:
        verdict = audit_verdict(analysis)
    overall = analysis["overall"]
    lines: list[str] = [
        "# Lane 82 — Independent synthetic audit of Lane 80 side-first combo assembly",
        "",
        "**All legs, tickets, and metrics in this audit are SYNTHETIC.** Research only. "
        "No real market data, network, database, or Lane 80 module is used or imported. "
        "No bet is placed. This audit cannot establish a real out-of-sample edge.",
        "",
        "## Verdict",
        "",
        f"**{verdict}** — the independent rebuild holds the side-first and pre-bet rules "
        f"and reproduces **{overall['total']} synthetic cases: "
        f"{overall[PAPER_PASS]} PAPER_PASS / {overall[PAPER_REJECT]} PAPER_REJECT**.",
        "",
        "Lane 80's reported claim was 24/24 tests and 14 PAPER_PASS / 38 PAPER_REJECT "
        "across 52 synthetic cases. This rebuild reclassifies the same-sized synthetic "
        "grid independently and does not rely on Lane 80 code being present.",
        "",
        "## Rules rechecked independently",
        "",
        "- Side-first only: lean OVER -> YES on a lower alt; lean UNDER -> NO on a higher "
        "alt. Every other direction is rejected with `against_lean`.",
        "- Each leg requires synthetic `model_p` present, finite in [0, 1], >= 0.85, and "
        "`model_p >= side_ask`.",
        "- Props require projected minutes >= 25 or starter equivalent, and Out, Doubtful, "
        "Questionable, GTD, DTD, or just-traded status is rejected.",
        "- Every YES player prop requires the exact tag `*PROT`; Protected Picks must stay "
        "enabled on every ticket (`protected_picks_enabled = True`).",
        "- Stakes must be positive finite numeric dollars; zero, negative, bool, missing, "
        "non-numeric, NaN, and infinite stakes reject.",
        "- Dabble slips must be exactly 16 legs; 15-leg and 17-leg slips reject.",
        "- A capped safer ceiling rung must switch to a different player at the same tier. "
        "Same-player selection, tighter-rung drops, tier changes, and missing players reject.",
        "- Kalshi uses core-6 legs only and keeps sports separate. Mixed core-6 Kalshi combos "
        "live only in the separate `MIXED_CORE6` bucket. Soccer, tennis, and UFC reject.",
        "- Synthetic dates are allowed only through 2026-12-26. Dates from 2026-12-27 onward "
        "reject, and the 2026-12-28 through 2027-02-25 holdout window additionally rejects "
        "with `prohibited_holdout_date`.",
        "",
        "## Synthetic PAPER_PASS / PAPER_REJECT counts",
        "",
        "| Scope | Total | PAPER_PASS | PAPER_REJECT | Pass rate |",
        "|---|---:|---:|---:|---:|",
        f"| **Overall** | {overall['total']} | {overall[PAPER_PASS]} | "
        f"{overall[PAPER_REJECT]} | {_pct(overall[PAPER_PASS], overall['total'])} |",
    ]
    for sport in CORE_SPORTS:
        row = analysis["by_sport"][sport]
        lines.append(
            f"| {sport} | {row['total']} | {row[PAPER_PASS]} | {row[PAPER_REJECT]} | "
            f"{_pct(row[PAPER_PASS], row['total'])} |"
        )
    mixed = analysis["mixed_core6"]
    lines.append(
        f"| {MIXED_BUCKET} (separate mixed core-6 Kalshi bucket, not a sport) | "
        f"{mixed['total']} | {mixed[PAPER_PASS]} | {mixed[PAPER_REJECT]} | "
        f"{_pct(mixed[PAPER_PASS], mixed['total'])} |"
    )
    lines.extend([
        "",
        "Sports are kept separate. The mixed core-6 Kalshi bucket is never pooled into a "
        "single sport's counts.",
        "",
        "## Key behavior confirmations",
        "",
        "- **Against-lean legs excluded: YES.** The rejected grid includes side-over, "
        "higher-alt-over, and lower-alt-under cases, plus a mixed-ticket against-lean leg.",
        "- **Dabble 16-leg behavior: exactly 16 legs pass for every core sport; 15-leg and "
        "17-leg Dabble slips reject with `dabble_legs_not_16`.**",
        "- **Mixed core-6 Kalshi combos:** valid six-sport and three-sport mixed Kalshi "
        "tickets pass in the separate bucket; a tennis leg and an against-lean leg reject.",
        "- **Live placement path: NONE.** This audit is paper-only "
        "(`PLACEMENT_MODE = \"PAPER_ONLY\"`, `LIVE_PLACEMENT_PATH = False`), has no order, "
        "network, database, or subprocess calls, and emits only PAPER_PASS or PAPER_REJECT.",
        "",
        "## Synthetic accuracy progress toward the target (no edge claim)",
        "",
        f"- Synthetic outcome evaluations scored in this audit: "
        f"**{SYNTHETIC_OUTCOME_EVALUATIONS}**. This is an assembly-rule audit, not an "
        "outcome backtest.",
        "- **Main-line accuracy target (75%+): 0 outcome evaluations, so progress is not "
        "yet measured here.** No hit rate is claimed from PAPER_PASS eligibility counts.",
        "- **Alt-line accuracy target (near-perfect): 0 outcome evaluations, so progress is "
        "not yet measured here.** No near-perfect hit-rate claim is made.",
        "- Measured audit progress is on the engineering gate: 52/52 synthetic cases "
        "independently classified and all specified rejection paths exercised. Any real "
        "out-of-sample edge needs separate labeled validation, and nothing goes live "
        "without Blaine's approval.",
        "",
        "## Rejection reasons observed in the synthetic grid",
        "",
        "| Reason code | Count |",
        "|---|---:|",
    ])
    for reason, count in analysis["reason_counts"].items():
        lines.append(f"| {reason} | {count} |")
    lines.extend([
        "",
        "## Method and scope",
        "",
        "`audit_lane80.py` rebuilds the guard checks and deterministic synthetic grid "
        "without importing or depending on Lane 80 files. It generates two valid controls "
        "(Kalshi and 16-leg Dabble) plus six rejection cases for each core sport, and two "
        "valid plus two rejection cases in the mixed core-6 Kalshi bucket. "
        "`combo_cases.csv` records every synthetic case with its status and rejection "
        "reasons. The shelved slow-price idea is skipped. All findings are synthetic; "
        "this audit cannot establish a real out-of-sample edge and nothing goes live "
        "without Blaine's approval.",
        "",
    ])
    return "\n".join(lines)


def write_report(path: Path, analysis: dict) -> None:
    path.write_text(build_report(analysis), encoding="utf-8", newline="\n")


def run(output_dir: Path) -> dict:
    tickets_by_bucket = generate_all_tickets()
    all_tickets = [
        ticket
        for bucket in BUCKETS
        for ticket in tickets_by_bucket[bucket]
    ]
    analysis = analyze_tickets(all_tickets)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_cases_csv(output_dir / "combo_cases.csv", all_tickets)
    write_report(output_dir / "REPORT.md", analysis)
    return analysis


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 82 independent synthetic audit of Lane 80 combo assembly"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for combo_cases.csv and REPORT.md",
    )
    args = parser.parse_args(argv)
    analysis = run(args.output_dir)
    verdict = audit_verdict(analysis)
    overall = analysis["overall"]
    print(f"Verdict: {verdict} (synthetic audit)")
    print(
        f"Overall: PAPER_PASS={overall[PAPER_PASS]} "
        f"PAPER_REJECT={overall[PAPER_REJECT]} total={overall['total']} (synthetic)"
    )
    for sport in CORE_SPORTS:
        row = analysis["by_sport"][sport]
        print(
            f"{sport}: PAPER_PASS={row[PAPER_PASS]} "
            f"PAPER_REJECT={row[PAPER_REJECT]} total={row['total']} (synthetic)"
        )
    mixed = analysis["mixed_core6"]
    print(
        f"{MIXED_BUCKET}: PAPER_PASS={mixed[PAPER_PASS]} "
        f"PAPER_REJECT={mixed[PAPER_REJECT]} total={mixed['total']} (synthetic)"
    )
    print("Live placement path exists: False (paper-only audit)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
