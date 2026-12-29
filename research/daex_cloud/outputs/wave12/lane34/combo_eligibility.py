#!/usr/bin/env python3
"""Lane 34 — What can enter a Kalshi combo, core 6 sports (CLA-588).

Deterministic, synthetic-data-only eligibility checker for individual legs and
multi-leg combos on Kalshi protected combos. Python 3 standard library only.
No databases, no network calls, no secrets, research only — never place bets.

Gates implemented per leg
-------------------------
1. Core 6 sport only: NBA, NFL, NHL, NCAAB, NCAAF, MLB.
2. Point-in-time timestamp strictly before 2026-12-28T00:00:00Z; event start after
   the as-of timestamp and also before the holdout cutoff; quote snapshot not after
   as-of and not staler than the sport's staleness limit.
3. `*PROT` suffix mandatory on every YES player prop.
4. Protected Picks enabled.
5. Liquidity / spread / staleness / stake-vs-depth checks using per-sport profiles.
6. Dollar-only USD stakes.
7. Combo-level duplicate / conflicting / overlapping legs and per-sport max legs
   per event.

Per-sport liquidity, spread and staleness thresholds are synthetic / hypothesized
policy values for research and shadow auditing, NOT fitted estimates and NOT a
claim of real out-of-sample edge.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

# ---------------------------------------------------------------------------
# Version / scope constants
# ---------------------------------------------------------------------------
RULESET_VERSION = "lane34-kalshi-combo-eligibility-v1"
EXAMPLES_VERSION = "lane34.eligibility_examples.v1"

CORE_6_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")

# Strictly before this UTC instant. Synthetic examples/tests use dates through
# 2026-12-26 except explicit negative boundary checks on this cutoff.
HOLDOUT_START_UTC = datetime(2026, 12, 28, 0, 0, 0, tzinfo=timezone.utc)
SYNTHETIC_DATE_LIMIT = "2026-12-26"
SYNTHETIC_BASE_AS_OF = datetime(2026, 12, 26, 17, 0, 0, tzinfo=timezone.utc)
SYNTHETIC_BASE_EVENT_START = datetime(2026, 12, 26, 19, 0, 0, tzinfo=timezone.utc)

DECISION_ELIGIBLE = "ELIGIBLE"
DECISION_INELIGIBLE = "INELIGIBLE"

MARKET_TYPES = ("player_prop", "team_market", "game_market")
SIDES = ("YES", "NO")
PROT_SUFFIX = "*PROT"

MAX_STAKE_TO_DEPTH_FRACTION = 0.25

# ---------------------------------------------------------------------------
# Per-sport profiles (synthetic / hypothesized policy thresholds)
# ---------------------------------------------------------------------------
# Higher liquidity / tighter spread / shorter staleness tolerance for NBA and NFL;
# lower thresholds for college sports; college events allow only one leg each.
SPORT_PROFILES: dict[str, dict[str, float]] = {
    "NBA": {
        "max_spread_cents": 2.0,
        "min_top_depth_usd": 500.0,
        "min_volume_24h_usd": 5000.0,
        "min_open_interest_usd": 2000.0,
        "max_quote_age_seconds": 90.0,
        "max_legs_per_event": 2,
    },
    "NFL": {
        "max_spread_cents": 3.0,
        "min_top_depth_usd": 400.0,
        "min_volume_24h_usd": 4000.0,
        "min_open_interest_usd": 1500.0,
        "max_quote_age_seconds": 120.0,
        "max_legs_per_event": 2,
    },
    "NHL": {
        "max_spread_cents": 4.0,
        "min_top_depth_usd": 300.0,
        "min_volume_24h_usd": 2500.0,
        "min_open_interest_usd": 1000.0,
        "max_quote_age_seconds": 150.0,
        "max_legs_per_event": 2,
    },
    "NCAAB": {
        "max_spread_cents": 4.0,
        "min_top_depth_usd": 250.0,
        "min_volume_24h_usd": 2000.0,
        "min_open_interest_usd": 800.0,
        "max_quote_age_seconds": 180.0,
        "max_legs_per_event": 1,
    },
    "NCAAF": {
        "max_spread_cents": 5.0,
        "min_top_depth_usd": 200.0,
        "min_volume_24h_usd": 1500.0,
        "min_open_interest_usd": 600.0,
        "max_quote_age_seconds": 180.0,
        "max_legs_per_event": 1,
    },
    "MLB": {
        "max_spread_cents": 3.0,
        "min_top_depth_usd": 350.0,
        "min_volume_24h_usd": 3000.0,
        "min_open_interest_usd": 1200.0,
        "max_quote_age_seconds": 120.0,
        "max_legs_per_event": 2,
    },
}

# ---------------------------------------------------------------------------
# Reason codes
# ---------------------------------------------------------------------------
REJECT_NON_CORE_SPORT = "REJECT_NON_CORE_SPORT"
REJECT_MISSING_FIELD = "REJECT_MISSING_FIELD"
REJECT_INVALID_FIELD = "REJECT_INVALID_FIELD"
REJECT_INVALID_MARKET_TYPE = "REJECT_INVALID_MARKET_TYPE"
REJECT_INVALID_SIDE = "REJECT_INVALID_SIDE"
REJECT_INVALID_TIMESTAMP = "REJECT_INVALID_TIMESTAMP"
REJECT_HOLDOUT_TIMESTAMP = "REJECT_HOLDOUT_TIMESTAMP"
REJECT_EVENT_ALREADY_STARTED = "REJECT_EVENT_ALREADY_STARTED"
REJECT_EVENT_HOLDOUT = "REJECT_EVENT_HOLDOUT"
REJECT_QUOTE_AFTER_AS_OF = "REJECT_QUOTE_AFTER_AS_OF"
REJECT_STALE_QUOTE = "REJECT_STALE_QUOTE"
REJECT_PROTECTED_PICKS_DISABLED = "REJECT_PROTECTED_PICKS_DISABLED"
REJECT_MISSING_PROT_SUFFIX = "REJECT_MISSING_PROT_SUFFIX"
REJECT_NOT_DOLLAR_STAKE = "REJECT_NOT_DOLLAR_STAKE"
REJECT_INVALID_STAKE_AMOUNT = "REJECT_INVALID_STAKE_AMOUNT"
REJECT_INVALID_QUOTE = "REJECT_INVALID_QUOTE"
REJECT_SPREAD_TOO_WIDE = "REJECT_SPREAD_TOO_WIDE"
REJECT_INVALID_LIQUIDITY = "REJECT_INVALID_LIQUIDITY"
REJECT_THIN_TOP_OF_BOOK = "REJECT_THIN_TOP_OF_BOOK"
REJECT_LOW_VOLUME = "REJECT_LOW_VOLUME"
REJECT_LOW_OPEN_INTEREST = "REJECT_LOW_OPEN_INTEREST"
REJECT_STAKE_EXCEEDS_DEPTH = "REJECT_STAKE_EXCEEDS_DEPTH"

REJECT_EMPTY_COMBO = "REJECT_EMPTY_COMBO"
REJECT_LEG_INELIGIBLE = "REJECT_LEG_INELIGIBLE"
REJECT_DUPLICATE_LEG = "REJECT_DUPLICATE_LEG"
REJECT_CONFLICTING_LEG = "REJECT_CONFLICTING_LEG"
REJECT_OVERLAPPING_MARKET = "REJECT_OVERLAPPING_MARKET"
REJECT_MAX_LEGS_PER_EVENT = "REJECT_MAX_LEGS_PER_EVENT"

_EPS = 1e-12


# ---------------------------------------------------------------------------
# Parsing / small helpers
# ---------------------------------------------------------------------------
def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def parse_timestamp(value: Any) -> datetime | None:
    """Parse a timezone-aware ISO-8601 timestamp and normalize to UTC."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _line_norm(leg: Mapping[str, Any]) -> float | None:
    line = leg.get("line")
    if line is None:
        return None
    return finite_number(line)


# ---------------------------------------------------------------------------
# Leg decision + eligibility evaluation
# ---------------------------------------------------------------------------
def _base_decision(leg: Mapping[str, Any]) -> dict[str, Any]:
    stake_obj = leg.get("stake")
    stake_usd: float | None = None
    if isinstance(stake_obj, Mapping):
        amount = finite_number(stake_obj.get("amount"))
        if amount is not None and amount > 0:
            stake_usd = amount
    line = leg.get("line")
    if line is not None:
        parsed_line = finite_number(line)
        if parsed_line is not None:
            line_out: Any = parsed_line
        else:
            line_out = line
    else:
        line_out = None
    return {
        "leg_id": leg.get("leg_id"),
        "sport": leg.get("sport"),
        "event_id": leg.get("event_id"),
        "market_key": leg.get("market_key"),
        "market_type": leg.get("market_type"),
        "market_family": leg.get("market_family"),
        "subject_id": leg.get("subject_id"),
        "line": line_out,
        "side": leg.get("side"),
        "product_code": leg.get("product_code"),
        "stake_usd": stake_usd,
        "decision": DECISION_INELIGIBLE,
        "eligible": False,
        "reason_codes": [],
        "raw_features": {},
    }


def evaluate_leg(leg: Mapping[str, Any]) -> dict[str, Any]:
    """Evaluate one synthetic Kalshi combo leg against all Lane 34 gates."""
    if not isinstance(leg, Mapping):
        raise TypeError("leg must be a mapping")
    decision = _base_decision(leg)
    reasons: list[str] = []

    # Structural validation first.
    for key in (
        "leg_id",
        "sport",
        "event_id",
        "market_key",
        "market_type",
        "market_family",
        "subject_id",
        "side",
    ):
        if not _non_empty_str(leg.get(key)):
            reasons.append(REJECT_MISSING_FIELD)
    if leg.get("line") is not None and finite_number(leg.get("line")) is None:
        reasons.append(REJECT_INVALID_FIELD)
    if reasons:
        decision["reason_codes"] = _dedupe(reasons)
        return decision

    sport = str(leg["sport"])
    if sport not in CORE_6_SPORTS:
        decision["reason_codes"] = [REJECT_NON_CORE_SPORT]
        return decision
    profile = SPORT_PROFILES[sport]

    market_type = leg["market_type"]
    side = leg["side"]

    # Market type / side.
    if market_type not in MARKET_TYPES:
        reasons.append(REJECT_INVALID_MARKET_TYPE)
    if side not in SIDES:
        reasons.append(REJECT_INVALID_SIDE)

    # Protected Picks + *PROT on every YES player prop.
    if leg.get("protected_picks_enabled") is not True:
        reasons.append(REJECT_PROTECTED_PICKS_DISABLED)
    if market_type == "player_prop" and side == "YES":
        code = leg.get("product_code")
        if not isinstance(code, str) or not code.endswith(PROT_SUFFIX):
            reasons.append(REJECT_MISSING_PROT_SUFFIX)

    # Dollar-only stake.
    stake_obj = leg.get("stake")
    stake_amount: float | None = None
    if not isinstance(stake_obj, Mapping):
        reasons.append(REJECT_NOT_DOLLAR_STAKE)
        reasons.append(REJECT_INVALID_STAKE_AMOUNT)
    else:
        if stake_obj.get("currency") != "USD":
            reasons.append(REJECT_NOT_DOLLAR_STAKE)
        amount = finite_number(stake_obj.get("amount"))
        if amount is None or amount <= 0:
            reasons.append(REJECT_INVALID_STAKE_AMOUNT)
        else:
            stake_amount = amount

    # Point-in-time / staleness / event timing.
    as_of = parse_timestamp(leg.get("as_of_ts"))
    quote_ts = parse_timestamp(leg.get("quote_ts"))
    event_ts = parse_timestamp(leg.get("event_start_ts"))
    quote_age: float | None = None
    if as_of is None or quote_ts is None or event_ts is None:
        reasons.append(REJECT_INVALID_TIMESTAMP)
    else:
        if as_of >= HOLDOUT_START_UTC:
            reasons.append(REJECT_HOLDOUT_TIMESTAMP)
        else:
            if event_ts <= as_of:
                reasons.append(REJECT_EVENT_ALREADY_STARTED)
            elif event_ts >= HOLDOUT_START_UTC:
                reasons.append(REJECT_EVENT_HOLDOUT)
            if quote_ts > as_of:
                reasons.append(REJECT_QUOTE_AFTER_AS_OF)
            else:
                quote_age = (as_of - quote_ts).total_seconds()
                if quote_age > float(profile["max_quote_age_seconds"]) + _EPS:
                    reasons.append(REJECT_STALE_QUOTE)

    # Quote / spread.
    bid = finite_number(leg.get("bid_cents"))
    ask = finite_number(leg.get("ask_cents"))
    spread: float | None = None
    if bid is None or ask is None or not (0.0 < bid <= ask < 100.0):
        reasons.append(REJECT_INVALID_QUOTE)
    else:
        spread = ask - bid
        if spread > float(profile["max_spread_cents"]) + _EPS:
            reasons.append(REJECT_SPREAD_TOO_WIDE)

    # Liquidity / depth.
    depth = finite_number(leg.get("top_depth_usd"))
    volume = finite_number(leg.get("volume_24h_usd"))
    open_interest = finite_number(leg.get("open_interest_usd"))
    stake_to_depth: float | None = None
    if (
        depth is None
        or volume is None
        or open_interest is None
        or depth < 0
        or volume < 0
        or open_interest < 0
    ):
        reasons.append(REJECT_INVALID_LIQUIDITY)
    else:
        if depth < float(profile["min_top_depth_usd"]) - _EPS:
            reasons.append(REJECT_THIN_TOP_OF_BOOK)
        if volume < float(profile["min_volume_24h_usd"]) - _EPS:
            reasons.append(REJECT_LOW_VOLUME)
        if open_interest < float(profile["min_open_interest_usd"]) - _EPS:
            reasons.append(REJECT_LOW_OPEN_INTEREST)
        if depth > 0 and stake_amount is not None:
            stake_to_depth = stake_amount / depth
        if (
            stake_amount is not None
            and depth is not None
            and stake_amount > MAX_STAKE_TO_DEPTH_FRACTION * depth + _EPS
        ):
            reasons.append(REJECT_STAKE_EXCEEDS_DEPTH)

    decision["raw_features"] = {
        "thresholds": copy.deepcopy(profile),
        "as_of_ts": _iso(as_of) if as_of is not None else None,
        "quote_ts": _iso(quote_ts) if quote_ts is not None else None,
        "event_start_ts": _iso(event_ts) if event_ts is not None else None,
        "quote_age_seconds": round(quote_age, 3) if quote_age is not None else None,
        "bid_cents": bid,
        "ask_cents": ask,
        "spread_cents": round(spread, 6) if spread is not None else None,
        "top_depth_usd": depth,
        "volume_24h_usd": volume,
        "open_interest_usd": open_interest,
        "stake_to_depth_ratio": round(stake_to_depth, 6) if stake_to_depth is not None else None,
        "max_stake_to_depth_fraction": MAX_STAKE_TO_DEPTH_FRACTION,
    }
    decision["reason_codes"] = _dedupe(reasons)
    decision["eligible"] = len(decision["reason_codes"]) == 0
    decision["decision"] = DECISION_ELIGIBLE if decision["eligible"] else DECISION_INELIGIBLE
    return decision


# ---------------------------------------------------------------------------
# Combo-level checks: duplicate / conflicting / overlapping / per-event cap
# ---------------------------------------------------------------------------
def check_combo(legs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Evaluate a Kalshi combo: every leg plus structure, duplicates and conflicts."""
    if isinstance(legs, (str, bytes)) or not isinstance(legs, Sequence):
        raise TypeError("legs must be a sequence of leg mappings")
    leg_mappings: list[Mapping[str, Any]] = []
    for leg in legs:
        if not isinstance(leg, Mapping):
            raise TypeError("each leg must be a mapping")
        leg_mappings.append(leg)

    leg_results = [evaluate_leg(leg) for leg in leg_mappings]
    reasons: list[str] = []
    if not leg_mappings:
        reasons.append(REJECT_EMPTY_COMBO)
    if any(result["decision"] != DECISION_ELIGIBLE for result in leg_results):
        reasons.append(REJECT_LEG_INELIGIBLE)

    leg_id_counts = Counter(
        leg.get("leg_id")
        for leg in leg_mappings
        if _non_empty_str(leg.get("leg_id"))
    )
    if any(count > 1 for count in leg_id_counts.values()):
        reasons.append(REJECT_DUPLICATE_LEG)

    for index_a in range(len(leg_mappings)):
        leg_a = leg_mappings[index_a]
        for index_b in range(index_a + 1, len(leg_mappings)):
            leg_b = leg_mappings[index_b]
            if leg_a.get("sport") != leg_b.get("sport"):
                continue
            event_a = leg_a.get("event_id")
            if not _non_empty_str(event_a) or event_a != leg_b.get("event_id"):
                continue

            market_a = leg_a.get("market_key")
            market_b = leg_b.get("market_key")
            side_a = leg_a.get("side")
            side_b = leg_b.get("side")
            if _non_empty_str(market_a) and market_a == market_b:
                if side_a == side_b:
                    reasons.append(REJECT_DUPLICATE_LEG)
                else:
                    reasons.append(REJECT_CONFLICTING_LEG)
                continue

            family_a = leg_a.get("market_family")
            family_b = leg_b.get("market_family")
            if not _non_empty_str(family_a) or family_a != family_b:
                continue
            if family_a == "moneyline":
                reasons.append(REJECT_CONFLICTING_LEG)
                continue
            subject_a = leg_a.get("subject_id")
            subject_b = leg_b.get("subject_id")
            if not _non_empty_str(subject_a) or subject_a != subject_b:
                continue
            if side_a != side_b:
                reasons.append(REJECT_CONFLICTING_LEG)
            elif _line_norm(leg_a) == _line_norm(leg_b):
                reasons.append(REJECT_DUPLICATE_LEG)
            else:
                reasons.append(REJECT_OVERLAPPING_MARKET)

    event_counts = Counter(
        (leg.get("sport"), leg.get("event_id"))
        for leg in leg_mappings
        if _non_empty_str(leg.get("sport")) and _non_empty_str(leg.get("event_id"))
    )
    for (sport, _event_id), count in sorted(event_counts.items(), key=lambda item: (str(item[0][0]), str(item[0][1]))):
        profile = SPORT_PROFILES.get(str(sport))
        if profile is not None and count > int(profile["max_legs_per_event"]):
            reasons.append(REJECT_MAX_LEGS_PER_EVENT)

    reason_codes = _dedupe(reasons)
    total_stake = 0.0
    for result in leg_results:
        amount = result.get("stake_usd")
        if isinstance(amount, (int, float)) and not isinstance(amount, bool):
            total_stake += float(amount)
    eligible = len(reason_codes) == 0
    sports = sorted(
        {
            str(leg.get("sport"))
            for leg in leg_mappings
            if _non_empty_str(leg.get("sport"))
        }
    )
    return {
        "eligible": eligible,
        "decision": DECISION_ELIGIBLE if eligible else DECISION_INELIGIBLE,
        "reason_codes": reason_codes,
        "leg_count": len(leg_mappings),
        "sports": sports,
        "total_stake_usd": round(total_stake, 2),
        "leg_results": leg_results,
    }


# ---------------------------------------------------------------------------
# Synthetic eligibility examples builder
# ---------------------------------------------------------------------------
def _make_example_leg(
    leg_id: str, sport: str, overrides: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Build a synthetic leg that is eligible by default for a Core 6 sport."""
    profile = SPORT_PROFILES.get(sport, SPORT_PROFILES["NBA"])
    leg: dict[str, Any] = {
        "leg_id": leg_id,
        "sport": sport,
        "event_id": f"SYN-{sport}-20261226-GAME1",
        "market_key": f"KX{sport}-PROP-{leg_id}",
        "market_type": "player_prop",
        "market_family": "player_primary_stat",
        "subject_id": f"{sport}-SUBJ-{leg_id}",
        "line": 1.5,
        "side": "YES",
        "product_code": f"KX{sport}-{leg_id}-YES{PROT_SUFFIX}",
        "protected_picks_enabled": True,
        "stake": {"amount": 25.0, "currency": "USD"},
        "as_of_ts": _iso(SYNTHETIC_BASE_AS_OF),
        "quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=30)),
        "event_start_ts": _iso(SYNTHETIC_BASE_EVENT_START),
        "bid_cents": 49,
        "ask_cents": 50,
        "top_depth_usd": round(float(profile["min_top_depth_usd"]) * 1.6, 2),
        "volume_24h_usd": round(float(profile["min_volume_24h_usd"]) * 1.5, 2),
        "open_interest_usd": round(float(profile["min_open_interest_usd"]) * 1.5, 2),
    }
    if overrides:
        leg.update(copy.deepcopy(dict(overrides)))
    return leg


def _compact_combo_result(result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "eligible": result["eligible"],
        "decision": result["decision"],
        "reason_codes": list(result["reason_codes"]),
        "leg_count": result["leg_count"],
        "sports": list(result["sports"]),
        "total_stake_usd": result["total_stake_usd"],
        "leg_decisions": [
            {
                "leg_id": item["leg_id"],
                "sport": item["sport"],
                "decision": item["decision"],
                "reason_codes": list(item["reason_codes"]),
            }
            for item in result["leg_results"]
        ],
    }


def build_eligibility_examples() -> dict[str, Any]:
    """Build the deterministic synthetic examples payload for Lane 34."""
    per_sport_eligible: list[dict[str, Any]] = []
    boundary_examples: dict[str, list[dict[str, Any]]] = {}

    for sport in CORE_6_SPORTS:
        profile = SPORT_PROFILES[sport]
        leg = _make_example_leg(f"ELIG-{sport}-01", sport)
        per_sport_eligible.append(
            {
                "sport": sport,
                "description": (
                    f"Default synthetic {sport} YES player prop with comfortable "
                    f"liquidity, 1c spread, 30s quote age, USD $25 stake and *PROT."
                ),
                "leg": leg,
                "decision": evaluate_leg(leg),
            }
        )

        max_spread = int(profile["max_spread_cents"])
        max_age = int(profile["max_quote_age_seconds"])
        boundary_specs = [
            (
                "spread_at_limit_pass",
                {"bid_cents": 49, "ask_cents": 49 + max_spread},
                f"{sport} spread exactly at max {max_spread}c passes.",
            ),
            (
                "spread_over_limit_fail",
                {"bid_cents": 49, "ask_cents": 50 + max_spread},
                f"{sport} spread one cent over max {max_spread}c fails.",
            ),
            (
                "quote_age_at_limit_pass",
                {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age))},
                f"{sport} quote age exactly at {max_age}s staleness limit passes.",
            ),
            (
                "quote_age_over_limit_fail",
                {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age + 1))},
                f"{sport} quote age {max_age + 1}s exceeds {max_age}s limit.",
            ),
        ]
        entries: list[dict[str, Any]] = []
        for suffix, overrides, description in boundary_specs:
            bleg = _make_example_leg(f"BND-{sport}-{suffix}", sport, overrides)
            entries.append(
                {
                    "example_id": f"{sport.lower()}_{suffix}",
                    "description": description,
                    "leg": bleg,
                    "decision": evaluate_leg(bleg),
                }
            )
        boundary_examples[sport] = entries

    global_gate_examples: list[dict[str, Any]] = []

    def add_global(
        example_id: str,
        description: str,
        sport: str,
        overrides: Mapping[str, Any],
    ) -> None:
        leg = _make_example_leg(f"GLB-{example_id}", sport, overrides)
        global_gate_examples.append(
            {
                "example_id": example_id,
                "description": description,
                "leg": leg,
                "decision": evaluate_leg(leg),
            }
        )

    add_global(
        "non_core_sport_soccer",
        "Soccer is outside the Core 6 and rejected immediately.",
        "Soccer",
        {"product_code": "KXSOCCER-GLB-YES*PROT"},
    )
    add_global(
        "holdout_as_of_cutoff",
        "as_of timestamp exactly at 2026-12-28T00:00:00Z is not strictly before the cutoff.",
        "NBA",
        {
            "as_of_ts": "2026-12-28T00:00:00Z",
            "quote_ts": "2026-12-28T00:00:00Z",
            "event_start_ts": "2026-12-28T01:00:00Z",
        },
    )
    add_global(
        "event_start_in_holdout",
        "Pre-cutoff as_of/quote but event start 2026-12-28T01:00:00Z enters the holdout window.",
        "NBA",
        {"event_start_ts": "2026-12-28T01:00:00Z"},
    )
    add_global(
        "missing_prot_suffix",
        "YES player prop product_code missing mandatory *PROT suffix.",
        "NBA",
        {"product_code": "KXNBA-GLB-YES"},
    )
    add_global(
        "protected_picks_disabled",
        "Kalshi combo leg with protected_picks_enabled false rejected.",
        "NBA",
        {"protected_picks_enabled": False},
    )
    add_global(
        "quote_stale_nba_91s",
        "NBA quote 91s old exceeds 90s max staleness.",
        "NBA",
        {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=91))},
    )
    add_global(
        "quote_after_as_of",
        "Quote timestamp later than as_of snapshot rejected.",
        "NBA",
        {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF + timedelta(seconds=5))},
    )
    add_global(
        "event_already_started",
        "Event start equal to as_of snapshot rejected as already started.",
        "NBA",
        {"event_start_ts": _iso(SYNTHETIC_BASE_AS_OF)},
    )
    add_global(
        "units_stake",
        "Stake denominated in units rather than USD dollars rejected.",
        "NBA",
        {"stake": {"amount": 25.0, "currency": "units"}},
    )
    add_global(
        "zero_stake",
        "Zero stake amount rejected.",
        "NBA",
        {"stake": {"amount": 0.0, "currency": "USD"}},
    )
    add_global(
        "wide_spread_nba_3c",
        "NBA 3c spread exceeds 2c max spread.",
        "NBA",
        {"bid_cents": 49, "ask_cents": 52},
    )
    add_global(
        "thin_top_of_book_nba",
        "NBA top-of-book depth $100 below $500 minimum (stake $25 equals 25% cap).",
        "NBA",
        {"top_depth_usd": 100.0},
    )
    add_global(
        "low_volume_nba",
        "NBA 24h volume $1,000 below $5,000 minimum.",
        "NBA",
        {"volume_24h_usd": 1000.0},
    )
    add_global(
        "low_open_interest_nba",
        "NBA open interest $500 below $2,000 minimum.",
        "NBA",
        {"open_interest_usd": 500.0},
    )
    add_global(
        "stake_exceeds_depth_nba",
        "NBA stake $150 exceeds 25% of $500 top depth ($125.00 cap).",
        "NBA",
        {"top_depth_usd": 500.0, "stake": {"amount": 150.0, "currency": "USD"}},
    )
    add_global(
        "invalid_quote_crossed",
        "Crossed quote bid 55 > ask 50 is invalid.",
        "NBA",
        {"bid_cents": 55, "ask_cents": 50},
    )
    add_global(
        "invalid_timestamp",
        "Non-ISO as_of timestamp rejected.",
        "NBA",
        {"as_of_ts": "not-a-timestamp"},
    )
    add_global(
        "no_side_player_prop_without_prot_allowed",
        "NO-side player prop has no *PROT requirement and is eligible.",
        "NBA",
        {"side": "NO", "product_code": "KXNBA-GLB-NO"},
    )
    add_global(
        "game_market_yes_without_prot_allowed",
        "YES game market (not a player prop) has no *PROT requirement and is eligible.",
        "NBA",
        {
            "market_type": "game_market",
            "market_family": "moneyline",
            "subject_id": "GAME",
            "line": None,
            "product_code": "KXNBA-GAME-YES",
        },
    )
    add_global(
        "invalid_market_type",
        "Unknown market_type rejected.",
        "NBA",
        {"market_type": "future_parlay"},
    )
    add_global(
        "invalid_side",
        "Unknown side rejected.",
        "NBA",
        {"side": "MAYBE"},
    )

    # Combo examples.
    combo_examples: list[dict[str, Any]] = []

    def add_combo(example_id: str, description: str, legs: list[dict[str, Any]]) -> None:
        combo_examples.append(
            {
                "example_id": example_id,
                "description": description,
                "legs": copy.deepcopy(legs),
                "result": _compact_combo_result(check_combo(legs)),
            }
        )

    nba1 = _make_example_leg("C-NBA-1", "NBA")
    nba2 = _make_example_leg("C-NBA-2", "NBA")
    add_combo(
        "valid_nba_two_leg_same_event",
        "Two different NBA player props in the same event allowed (NBA max 2 per event).",
        [nba1, nba2],
    )

    mixed = [_make_example_leg(f"C-MIX-{sport}", sport) for sport in CORE_6_SPORTS]
    add_combo(
        "valid_mixed_core6_six_leg",
        "One eligible leg from each Core 6 sport, six distinct events, total $150 stake.",
        mixed,
    )

    dup_base = _make_example_leg("C-DUP-1", "NBA")
    dup_copy = copy.deepcopy(dup_base)
    dup_copy["leg_id"] = "C-DUP-2"
    add_combo(
        "invalid_duplicate_same_market_side_line",
        "Two legs on the same event/market/family/subject/side/line -> duplicate.",
        [dup_base, dup_copy],
    )

    conflict_yes = _make_example_leg("C-CONF-1", "NBA", {"subject_id": "NBA-P-CONF"})
    conflict_no = copy.deepcopy(conflict_yes)
    conflict_no["leg_id"] = "C-CONF-2"
    conflict_no["side"] = "NO"
    conflict_no["product_code"] = "KXNBA-CONF-NO"
    add_combo(
        "invalid_conflicting_opposite_sides",
        "YES and NO on the same NBA player prop market conflict.",
        [conflict_yes, conflict_no],
    )

    overlap_a = _make_example_leg(
        "C-OVL-1", "NBA", {"subject_id": "NBA-P-OVL", "line": 25.5}
    )
    overlap_b = _make_example_leg(
        "C-OVL-2", "NBA",
        {"subject_id": "NBA-P-OVL", "line": 30.5, "market_key": "KXNBA-PROP-OVL-30"},
    )
    add_combo(
        "invalid_overlapping_same_side_lines",
        "Same NBA player/family/side at 25.5 and 30.5 are nested overlapping legs.",
        [overlap_a, overlap_b],
    )

    ml_a = _make_example_leg(
        "C-ML-1", "NBA",
        {
            "market_type": "game_market", "market_family": "moneyline",
            "subject_id": "GAME", "line": None, "product_code": "KXNBA-ML-BOS-YES",
        },
    )
    ml_b = _make_example_leg(
        "C-ML-2", "NBA",
        {
            "market_type": "game_market", "market_family": "moneyline",
            "subject_id": "GAME", "line": None,
            "market_key": "KXNBA-ML-LAL", "product_code": "KXNBA-ML-LAL-YES",
        },
    )
    add_combo(
        "invalid_moneyline_conflict",
        "Two different team moneylines on the same NBA event conflict.",
        [ml_a, ml_b],
    )

    nba_three = [_make_example_leg(f"C-NBA3-{i}", "NBA") for i in (1, 2, 3)]
    add_combo(
        "invalid_nba_three_legs_same_event",
        "Three different NBA legs in one event exceed NBA max 2 per event.",
        nba_three,
    )

    ncaab_two = [_make_example_leg(f"C-NCAAB2-{i}", "NCAAB") for i in (1, 2)]
    add_combo(
        "invalid_ncaab_two_legs_same_event",
        "Two NCAAB legs in one event exceed NCAAB/NCAAF max 1 per event.",
        ncaab_two,
    )

    bad_leg = _make_example_leg(
        "C-BAD-1", "NBA",
        {"event_id": "SYN-NBA-20261226-GAME2", "bid_cents": 49, "ask_cents": 53},
    )
    add_combo(
        "invalid_combo_with_ineligible_leg",
        "A structurally clean combo containing one wide-spread leg is ineligible.",
        [nba1, bad_leg],
    )

    return {
        "schema_version": EXAMPLES_VERSION,
        "source": "combo_eligibility.build_eligibility_examples()",
        "ruleset_version": RULESET_VERSION,
        "synthetic_only": True,
        "holdout_start_utc": _iso(HOLDOUT_START_UTC),
        "synthetic_date_limit": SYNTHETIC_DATE_LIMIT,
        "notes": [
            "All metrics, thresholds, prices, depth, volume, open interest and timestamps are synthetic.",
            "Eligibility thresholds are hypothesized research policy values, not fitted real-world estimates.",
            "Negative boundary checks reference the 2026-12-28 cutoff; all other synthetic dates are <= 2026-12-26.",
        ],
        "sport_profiles": copy.deepcopy(SPORT_PROFILES),
        "per_sport_eligible_legs": per_sport_eligible,
        "per_sport_boundary_examples": boundary_examples,
        "global_gate_examples": global_gate_examples,
        "combo_examples": combo_examples,
    }


def _main() -> None:  # pragma: no cover - CLI helper
    parser = argparse.ArgumentParser(description="Lane 34 Kalshi combo eligibility checker")
    parser.add_argument(
        "--write-examples",
        action="store_true",
        help="write eligibility_examples.json next to this module",
    )
    args = parser.parse_args()
    payload = build_eligibility_examples()
    if args.write_examples:
        out_path = Path(__file__).with_name("eligibility_examples.json")
        text = json.dumps(payload, indent=2, sort_keys=False, allow_nan=False) + "\n"
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
    else:
        print(json.dumps(payload, indent=2, allow_nan=False))


if __name__ == "__main__":  # pragma: no cover
    _main()
