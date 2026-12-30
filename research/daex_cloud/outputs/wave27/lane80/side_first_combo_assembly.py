#!/usr/bin/env python3
"""Lane 80 synthetic side-first combo assembler (paper only).

Research only. Every leg, ticket, and metric is SYNTHETIC. No real market data
is used, no bet is placed, and no network or database is called. This module is
self-contained and does not import earlier lane files.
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
LAST_ALLOWED_DATE = dt.date(2026, 12, 26)
HOLDOUT_START = dt.date(2026, 12, 28)
HOLDOUT_END = dt.date(2027, 2, 25)
SYNTHETIC_LABEL = "SYNTHETIC"

PLACEMENT_MODE = "PAPER_ONLY"
LIVE_PLACEMENT_PATH = False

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
LADDER_TIER_RANK = {"TIER_1": 1, "TIER_2": 2, "TIER_3": 3}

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


@dataclass(frozen=True)
class PaperLeg:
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
    safer_rung_capped: bool
    safer_rung_player: str
    selected_player: str
    safer_rung_tier: str
    selected_rung_tier: str


@dataclass(frozen=True)
class PaperTicket:
    case_id: str
    synthetic: str
    sport: str
    ticket_date: dt.date
    route: str
    stake: object
    protected_picks_enabled: bool
    legs: tuple[PaperLeg, ...]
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


def _parse_number(value: object) -> tuple[float | None, str | None]:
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
            number = float(text)
        except ValueError:
            return "stake_non_numeric"
    elif isinstance(stake, (int, float)):
        number = float(stake)
    else:
        return "stake_non_numeric"
    if not math.isfinite(number):
        return "stake_nan_inf"
    if number <= 0.0:
        return "stake_non_positive"
    return None


def _date_reasons(value: object, reasons: list[str]) -> None:
    if not isinstance(value, dt.date):
        _append_once(reasons, "invalid_date")
        return
    if value > LAST_ALLOWED_DATE:
        _append_once(reasons, "date_on_or_after_2026_12_27")
    if HOLDOUT_START <= value <= HOLDOUT_END:
        _append_once(reasons, "prohibited_holdout_date")


def _direction_ok(leg: PaperLeg) -> bool:
    if leg.lean == "OVER":
        return leg.side == "YES" and leg.alt_position == "lower"
    if leg.lean == "UNDER":
        return leg.side == "NO" and leg.alt_position == "higher"
    return False


def _leg_reasons(leg: PaperLeg) -> list[str]:
    reasons: list[str] = []
    if leg.synthetic != SYNTHETIC_LABEL:
        _append_once(reasons, "missing_synthetic_label")
    if leg.sport not in CORE_SPORTS:
        _append_once(reasons, "unsupported_sport")
    _date_reasons(leg.date, reasons)

    if not _direction_ok(leg):
        _append_once(reasons, "against_lean")

    model_p, model_error = _parse_number(leg.model_p)
    if model_error == "missing":
        _append_once(reasons, "model_p_missing")
    elif model_error == "invalid" or model_p is None or not (0.0 <= model_p <= 1.0):
        _append_once(reasons, "model_p_invalid")
    else:
        if model_p + 1e-12 < MIN_MODEL_P:
            _append_once(reasons, "model_p_below_0.85")

    ask, ask_error = _parse_number(leg.side_ask)
    if ask_error == "missing":
        _append_once(reasons, "side_ask_missing")
    elif ask_error == "invalid" or ask is None or not (0.0 <= ask <= 1.0):
        _append_once(reasons, "side_ask_invalid")

    if model_p is not None and ask is not None and model_p + 1e-12 < ask:
        _append_once(reasons, "model_p_below_ask")

    status_text = leg.status.strip().upper().replace("-", "_").replace(" ", "_") if isinstance(leg.status, str) else ""
    if not status_text:
        _append_once(reasons, "status_missing")
    elif status_text in BANNED_STATUSES:
        _append_once(reasons, "player_status_banned")

    if leg.is_prop is True:
        if leg.starter_equivalent is not True:
            minutes, minute_error = _parse_number(leg.projected_minutes)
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

    if leg.safer_rung_capped is True:
        if (
            leg.safer_rung_tier not in LADDER_TIER_RANK
            or leg.selected_rung_tier not in LADDER_TIER_RANK
        ):
            _append_once(reasons, "ceiling_tier_invalid")
        elif leg.selected_rung_tier != leg.safer_rung_tier:
            if (
                LADDER_TIER_RANK[leg.selected_rung_tier]
                > LADDER_TIER_RANK[leg.safer_rung_tier]
            ):
                _append_once(reasons, "dropped_to_tighter_rung")
            else:
                _append_once(reasons, "capped_safer_rung_tier_changed")
        elif (
            not isinstance(leg.safer_rung_player, str)
            or not leg.safer_rung_player.strip()
            or not isinstance(leg.selected_player, str)
            or not leg.selected_player.strip()
        ):
            _append_once(reasons, "capped_safer_rung_missing_player")
        elif leg.selected_player == leg.safer_rung_player:
            _append_once(reasons, "capped_safer_rung_same_player")
    return reasons


def classify_ticket(ticket: PaperTicket) -> dict:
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
        core_leg_sports = {leg.sport for leg in legs if leg.sport in CORE_SPORTS}
        if len(core_leg_sports) < 2:
            _append_once(reasons, "mixed_requires_multiple_core_sports")

    for leg in legs:
        if ticket.sport in CORE_SPORTS:
            if leg.sport not in CORE_SPORTS:
                _append_once(reasons, "unsupported_sport")
            elif leg.sport != ticket.sport:
                _append_once(reasons, "sport_mismatch")
        elif ticket.sport == MIXED_BUCKET:
            if leg.sport not in CORE_SPORTS:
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
    model_p: object = None,
    side_ask: object = None,
    lean: str | None = None,
    side: str | None = None,
    alt_position: str | None = None,
) -> PaperLeg:
    is_prop = (index % 4 != 0)
    default_lean = "OVER" if index % 2 == 1 else "UNDER"
    if lean is None:
        lean = default_lean
    if side is None:
        side = "YES" if lean == "OVER" else "NO"
    if alt_position is None:
        alt_position = "lower" if lean == "OVER" else "higher"
    if model_p is None:
        model_p = round(0.90 + (index % 4) * 0.01, 4)
    if side_ask is None:
        side_ask = round(0.85 + (index % 3) * 0.01, 4)
    if is_prop and index % 5 == 0:
        starter_equivalent = True
        minutes = 18.0
    else:
        starter_equivalent = False
        minutes = 30.0 if is_prop else None
    prot_tag = EXACT_PROT_TAG if (is_prop and side == "YES") else None
    return PaperLeg(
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
        prot_tag=prot_tag,
        safer_rung_capped=False,
        safer_rung_player="",
        selected_player=leg_id,
        safer_rung_tier="TIER_1",
        selected_rung_tier="TIER_1",
    )


def _pure_ticket(
    sport: str,
    case_id: str,
    scenario: str,
    *,
    route: str = "KALSHI",
    stake: object = 25.0,
    n_legs: int = 3,
    protected: bool = True,
) -> PaperTicket:
    date = SPORT_DATES[sport]
    legs = tuple(
        _valid_leg(sport, f"{case_id}-L{i:02d}", date, i)
        for i in range(1, n_legs + 1)
    )
    return PaperTicket(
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


def _mutated_ticket(sport: str, case_id: str, scenario: str) -> PaperTicket:
    if scenario in ("dabble_15_legs", "dabble_17_legs"):
        n_legs = 15 if scenario == "dabble_15_legs" else 17
        return _pure_ticket(
            sport,
            case_id,
            scenario,
            route="DABBLE",
            stake=5.0,
            n_legs=n_legs,
        )
    ticket = _pure_ticket(sport, case_id, scenario)
    leg = ticket.legs[0]
    if scenario == "against_lean_side_over":
        new_leg = replace(leg, lean="OVER", side="NO", alt_position="lower")
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "against_lean_alt_over":
        new_leg = replace(leg, lean="OVER", side="YES", alt_position="higher")
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "against_lean_under":
        new_leg = replace(leg, lean="UNDER", side="NO", alt_position="lower")
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "model_p_missing":
        new_leg = replace(leg, model_p=None)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "model_p_below_085":
        new_leg = replace(leg, model_p=0.84, side_ask=0.82)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "model_p_below_ask":
        new_leg = replace(leg, model_p=0.90, side_ask=0.92)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "model_p_invalid_nan":
        new_leg = replace(leg, model_p=float("nan"))
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "role_minutes_below_25":
        new_leg = replace(leg, is_prop=True, starter_equivalent=False, projected_minutes=20.0)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "role_minutes_missing":
        new_leg = replace(leg, is_prop=True, starter_equivalent=False, projected_minutes=None)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario.startswith("status_"):
        status_value = {
            "status_out": "OUT",
            "status_doubtful": "Doubtful",
            "status_questionable": "QUESTIONABLE",
            "status_gtd": "GTD",
            "status_dtd": "DTD",
            "status_just_traded": "just-traded",
        }[scenario]
        new_leg = replace(leg, status=status_value)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "prot_missing":
        new_leg = replace(leg, side="YES", is_prop=True, prot_tag=None)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "prot_not_exact":
        new_leg = replace(leg, side="YES", is_prop=True, prot_tag="*prot")
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "prot_whitespace":
        new_leg = replace(leg, side="YES", is_prop=True, prot_tag="*PROT ")
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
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
        new_leg = replace(
            leg,
            safer_rung_capped=True,
            safer_rung_player="SYN-P-SAFE",
            selected_player="SYN-P-SAFE",
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_1",
        )
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "ceiling_drop_tighter":
        new_leg = replace(
            leg,
            safer_rung_capped=True,
            safer_rung_player="SYN-P-SAFE",
            selected_player="SYN-P-OTHER",
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_2",
        )
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario in ("holdout_date_dec29", "date_dec27"):
        bad_date = dt.date(2026, 12, 29) if scenario == "holdout_date_dec29" else dt.date(2026, 12, 27)
        new_legs = tuple(replace(item, date=bad_date) for item in ticket.legs)
        return replace(ticket, ticket_date=bad_date, legs=new_legs)
    if scenario == "noncore_leg_soccer":
        new_leg = replace(leg, sport="SOC")
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    if scenario == "pure_ticket_cross_sport_leg":
        other = "NFL" if sport != "NFL" else "NBA"
        new_leg = replace(leg, sport=other)
        return replace(ticket, legs=(new_leg,) + ticket.legs[1:])
    raise ValueError(f"unknown reject scenario {scenario!r}")


def _mixed_ticket(case_id: str, scenario: str, sports: Sequence[str], *, route: str = "KALSHI") -> PaperTicket:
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
    return PaperTicket(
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


def _generate_bucket_tickets(sport: str) -> tuple[PaperTicket, ...]:
    if sport == MIXED_BUCKET:
        mixed_pass_six = _mixed_ticket(
            "L80-MIXED-001", "mixed_kalshi_six_sports_clean", CORE_SPORTS
        )
        mixed_pass_three = _mixed_ticket(
            "L80-MIXED-002", "mixed_kalshi_three_sports_clean", ("NBA", "NFL", "MLB")
        )
        noncore = _mixed_ticket(
            "L80-MIXED-003",
            "mixed_noncore_leg_tennis",
            ("NBA", "NFL", "MLB", "NCAAB"),
        )
        first_leg = noncore.legs[2]
        noncore = replace(
            noncore,
            legs=noncore.legs[:2]
            + (replace(first_leg, sport="TENNIS"),)
            + noncore.legs[3:],
        )
        against = _mixed_ticket(
            "L80-MIXED-004", "mixed_against_lean_leg", ("NBA", "NFL", "MLB")
        )
        first = against.legs[0]
        against = replace(
            against,
            legs=(replace(first, lean="OVER", side="YES", alt_position="higher"),)
            + against.legs[1:],
        )
        return (mixed_pass_six, mixed_pass_three, noncore, against)

    canonical = validate_sport(sport)
    sport_index = CORE_SPORTS.index(canonical)
    tickets: list[PaperTicket] = []
    tickets.append(
        _pure_ticket(
            canonical,
            f"L80-{canonical}-P01",
            "valid_kalshi_pure_3_legs",
            route="KALSHI",
            stake=25.0,
            n_legs=3,
        )
    )
    tickets.append(
        _pure_ticket(
            canonical,
            f"L80-{canonical}-P02",
            "valid_dabble_16_legs",
            route="DABBLE",
            stake=5.0,
            n_legs=DABBLE_LEGS,
        )
    )
    for offset in range(6):
        scenario = REJECT_SCENARIOS[(sport_index * 6 + offset) % len(REJECT_SCENARIOS)]
        case_id = f"L80-{canonical}-R{offset + 1:02d}"
        tickets.append(_mutated_ticket(canonical, case_id, scenario))
    return tuple(tickets)


@lru_cache(maxsize=None)
def _default_bucket_tickets(bucket: str) -> tuple[PaperTicket, ...]:
    if bucket not in BUCKETS:
        raise ValueError(f"unknown bucket {bucket!r}")
    return _generate_bucket_tickets(bucket)


def generate_bucket_tickets(bucket: str) -> tuple[PaperTicket, ...]:
    if bucket not in BUCKETS:
        raise ValueError(f"unknown bucket {bucket!r}")
    return _default_bucket_tickets(bucket)


def generate_all_tickets() -> dict[str, tuple[PaperTicket, ...]]:
    return {bucket: generate_bucket_tickets(bucket) for bucket in BUCKETS}


def analyze_tickets(tickets: Iterable[PaperTicket]) -> dict:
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


def _leg_summary(leg: PaperLeg) -> str:
    prot = "-" if leg.prot_tag is None else str(leg.prot_tag).strip() or "<blank>"
    minute_text = "-" if leg.projected_minutes is None else str(leg.projected_minutes)
    base = (
        f"{leg.leg_id}:{leg.sport}:{leg.lean}/{leg.side}/{leg.alt_position}:"
        f"p={leg.model_p}:a={leg.side_ask}:prop={int(leg.is_prop)}:min={minute_text}:"
        f"st={int(leg.starter_equivalent)}:{leg.status}:prot={prot}"
    )
    if leg.safer_rung_capped is True:
        base += (
            f":cap={leg.safer_rung_tier}>{leg.selected_rung_tier}:"
            f"{leg.safer_rung_player}>{leg.selected_player}"
        )
    return base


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
        "legs_summary",
        "row_status",
        "rejection_reasons",
    ]


def case_rows(tickets: Iterable[PaperTicket]) -> list[dict]:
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
            "legs_summary": " | ".join(_leg_summary(leg) for leg in legs),
            "row_status": result["row_status"],
            "rejection_reasons": result["rejection_reasons"],
        })
    return rows


def write_cases_csv(path: Path, tickets: Iterable[PaperTicket]) -> None:
    rows = case_rows(tickets)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _pct(part: int, total: int) -> str:
    if total == 0:
        return "n/a"
    return f"{100.0 * part / total:.1f}%"


def build_report(analysis: dict) -> str:
    lines: list[str] = []
    lines.append("# Lane 80 — Synthetic side-first combo assembly across the core 6 sports")
    lines.append("")
    lines.append(
        "**All legs, paper tickets, and every metric in this report are SYNTHETIC.** "
        "Research only. No real market data is used, no bets are placed, and no live "
        "database or network is accessed. This synthetic prototype cannot establish a "
        "real out-of-sample edge. Nothing goes live without Blaine's approval."
    )
    lines.append("")
    lines.append("## Live placement path check")
    lines.append("")
    lines.append(
        "**No live placement path exists.** `side_first_combo_assembly.py` is paper-only "
        "(`PLACEMENT_MODE = \"PAPER_ONLY\"`, `LIVE_PLACEMENT_PATH = False`), has no "
        "network, database, subprocess, or order-placement calls, and returns only "
        "PAPER_PASS or PAPER_REJECT."
    )
    lines.append("")
    lines.append("## Rules enforced")
    lines.append("")
    lines.append(
        "- Side-first direction only: lean OVER -> YES on a lower alt; lean UNDER -> NO "
        "on a higher alt. Against-lean alts cannot enter a combo."
    )
    lines.append(
        "- Each leg needs synthetic `model_p` present, `model_p >= 0.85`, and "
        "`model_p >= side_ask`."
    )
    lines.append(
        "- Props need projected minutes >= 25 or starter equivalent; Out, Doubtful, "
        "Questionable, GTD, DTD, and just-traded statuses are rejected."
    )
    lines.append(
        "- Every YES player prop requires the exact tag `*PROT`; Protected Picks must "
        "stay enabled on every paper ticket."
    )
    lines.append(
        "- Stakes are positive finite numeric dollars only; NaN, inf, zero, negative, "
        "bool, missing, and non-numeric stakes are rejected."
    )
    lines.append(
        "- Kalshi combos use core-6 legs only. Mixed core-6 Kalshi combos are kept in a "
        "separate `MIXED_CORE6` bucket and are not mixed into any single sport's counts. "
        "Pure-sport tickets require every leg to match that ticket's sport. Dabble slips "
        "must be exactly 16 legs; any other Dabble leg count rejects."
    )
    lines.append(
        "- If a safer ceiling rung is capped, the ticket must switch to a different "
        "player at the same ladder tier; same-player selection and dropping to a tighter "
        "rung are rejected."
    )
    lines.append(
        "- Soccer, tennis, and UFC are rejected. Synthetic dates stay on/before "
        "2026-12-26; dates on/after 2026-12-27 are rejected, including the Dec 28 2026 "
        "through Feb 25 2027 holdout window."
    )
    lines.append(
        "- The shelved slow-price idea is skipped. No actual Kalshi combo or Dabble slip "
        "is placed or submitted; stakes are dollar-only synthetic fields. Reported "
        "progress is against the synthetic assembly target only."
    )
    lines.append("")
    lines.append("## PAPER_PASS / PAPER_REJECT counts (synthetic)")
    lines.append("")
    lines.append("| Scope | Total | PAPER_PASS | PAPER_REJECT | Pass rate |")
    lines.append("|---|---:|---:|---:|---:|")
    overall = analysis["overall"]
    lines.append(
        f"| **Overall** | {overall['total']} | {overall[PAPER_PASS]} | "
        f"{overall[PAPER_REJECT]} | {_pct(overall[PAPER_PASS], overall['total'])} |"
    )
    for sport in CORE_SPORTS:
        row = analysis["by_sport"][sport]
        lines.append(
            f"| {sport} | {row['total']} | {row[PAPER_PASS]} | {row[PAPER_REJECT]} | "
            f"{_pct(row[PAPER_PASS], row['total'])} |"
        )
    mixed = analysis["mixed_core6"]
    lines.append(
        f"| {MIXED_BUCKET} (mixed core-6 Kalshi bucket, not a sport) | {mixed['total']} | "
        f"{mixed[PAPER_PASS]} | {mixed[PAPER_REJECT]} | "
        f"{_pct(mixed[PAPER_PASS], mixed['total'])} |"
    )
    lines.append("")
    lines.append(
        "Core-6 sport counts are isolated per sport. The mixed core-6 Kalshi bucket is "
        "reported separately and never added to another sport's counts."
    )
    lines.append("")
    lines.append("## Key behavior checks")
    lines.append("")
    lines.append(
        "- **Against-lean legs excluded: YES.** Any leg not matching OVER->YES lower-alt "
        "or UNDER->NO higher-alt is rejected with `against_lean`."
    )
    lines.append(
        "- **Dabble 16-leg behavior: exactly 16 legs pass; any other Dabble leg count "
        "rejects with `dabble_legs_not_16`.** Valid 16-leg Dabble controls exist for "
        "every core sport."
    )
    lines.append(
        "- **Mixed core-6 Kalshi combos:** valid mixed core-6 Kalshi combos pass in the "
        "separate mixed bucket; non-core legs and against-lean legs reject."
    )
    lines.append("")
    lines.append("## Synthetic accuracy progress (assembly-only, no edge claim)")
    lines.append("")
    lines.append(
        "- **Main-line accuracy target (75%+): not measured here (0 synthetic outcome "
        "evaluations).** This assembly-only prototype generates no win/loss outcome "
        "labels and evaluates no predictive model, so measured progress toward 75%+ "
        "main-line accuracy is not demonstrated. PAPER_PASS counts are eligibility "
        "gates, not hit-rate accuracy."
    )
    lines.append(
        "- **Alt-line accuracy target (near-perfect): not measured here (0 synthetic "
        "outcome evaluations).** No synthetic alt-line hit rate is computed, so no "
        "near-perfect alt-line claim is made."
    )
    lines.append(
        "- These are limitations, not a real out-of-sample edge. Measuring main-line or "
        "alt-line accuracy requires separate labeled validation, and any live change "
        "requires Blaine's approval."
    )
    lines.append("")
    lines.append("## Rejection reasons observed in the synthetic grid")
    lines.append("")
    lines.append("| Reason code | Count |")
    lines.append("|---|---:|")
    for reason, count in analysis["reason_counts"].items():
        lines.append(f"| {reason} | {count} |")
    lines.append("")
    lines.append("## Method and scope")
    lines.append("")
    lines.append(
        "`side_first_combo_assembly.py` deterministically generates synthetic candidate "
        "legs and assembled paper tickets for each core sport separately plus mixed "
        "core-6 Kalshi combos. `combo_cases.csv` records every paper ticket with leg "
        "summaries, row status, and rejection reasons. This is a synthetic engineering "
        "prototype only; it cannot establish a real out-of-sample edge, and any live "
        "change requires Blaine's approval."
    )
    lines.append("")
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
        description="Lane 80 synthetic side-first combo assembler"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for combo_cases.csv and REPORT.md",
    )
    args = parser.parse_args(argv)
    analysis = run(args.output_dir)
    overall = analysis["overall"]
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
    print("No live placement path exists (paper-only assembler).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
