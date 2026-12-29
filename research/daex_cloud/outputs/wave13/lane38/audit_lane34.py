#!/usr/bin/env python3
"""Lane 38 — Independent audit of Lane 34 Kalshi combo eligibility gates (CLA-588).

This auditor reads the Lane 34 deliverables under outputs/lane34/ (read-only),
re-implements the documented Lane 34 gates independently, recomputes every example
and boundary case, and runs an additional synthetic probe battery against the Lane 34
checker loaded in memory from source (no import caching, no __pycache__ writes, no
writes to outputs/lane34/).

Research only. Synthetic data only. No databases, network, secrets, bets, git pushes
or PRs. All thresholds are hypothesized synthetic policy values; no real out-of-sample
edge is claimed.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Iterable, Mapping, Sequence

AUDIT_SCHEMA_VERSION = "lane38.audit_results.v1"
AUDIT_RULESET = "lane38-independent-audit-of-lane34-v1"
AUDITED_RULESET_VERSION = "lane34-kalshi-combo-eligibility-v1"

CORE_6_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
HOLDOUT_START_UTC = datetime(2026, 12, 28, 0, 0, 0, tzinfo=timezone.utc)
SYNTHETIC_DATE_LIMIT = "2026-12-26"
SYNTHETIC_BASE_AS_OF = datetime(2026, 12, 26, 17, 0, 0, tzinfo=timezone.utc)
SYNTHETIC_BASE_EVENT_START = datetime(2026, 12, 26, 19, 0, 0, tzinfo=timezone.utc)

MARKET_TYPES = ("player_prop", "team_market", "game_market")
SIDES = ("YES", "NO")
PROT_SUFFIX = "*PROT"
MAX_STAKE_TO_DEPTH_FRACTION = 0.25

DECISION_ELIGIBLE = "ELIGIBLE"
DECISION_INELIGIBLE = "INELIGIBLE"

# Expected per-sport thresholds transcribed independently from Lane 34 REPORT.md §2.2.
EXPECTED_PROFILES: dict[str, dict[str, float]] = {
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

# Reason codes expected from Lane 34 REPORT.md / observed surface.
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
# Independent helper functions
# ---------------------------------------------------------------------------
def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def parse_timestamp(value: Any) -> datetime | None:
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


def _line_value(leg: Mapping[str, Any]) -> float | None:
    line = leg.get("line")
    if line is None:
        return None
    return _finite(line)


# ---------------------------------------------------------------------------
# Independent re-implementation of Lane 34 leg gate (from REPORT.md)
# ---------------------------------------------------------------------------
def independent_evaluate_leg(
    leg: Mapping[str, Any], profiles: Mapping[str, Mapping[str, float]] | None = None
) -> dict[str, Any]:
    if not isinstance(leg, Mapping):
        raise TypeError("leg must be a mapping")
    profiles = profiles if profiles is not None else EXPECTED_PROFILES
    reasons: list[str] = []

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
    if leg.get("line") is not None and _finite(leg.get("line")) is None:
        reasons.append(REJECT_INVALID_FIELD)
    if reasons:
        codes = _dedupe(reasons)
        return {
            "eligible": False,
            "decision": DECISION_INELIGIBLE,
            "reason_codes": codes,
        }

    sport = str(leg["sport"])
    if sport not in CORE_6_SPORTS:
        return {
            "eligible": False,
            "decision": DECISION_INELIGIBLE,
            "reason_codes": [REJECT_NON_CORE_SPORT],
        }
    profile = profiles[sport]

    market_type = leg["market_type"]
    side = leg["side"]
    if market_type not in MARKET_TYPES:
        reasons.append(REJECT_INVALID_MARKET_TYPE)
    if side not in SIDES:
        reasons.append(REJECT_INVALID_SIDE)

    if leg.get("protected_picks_enabled") is not True:
        reasons.append(REJECT_PROTECTED_PICKS_DISABLED)
    if market_type == "player_prop" and side == "YES":
        code = leg.get("product_code")
        if not isinstance(code, str) or not code.endswith(PROT_SUFFIX):
            reasons.append(REJECT_MISSING_PROT_SUFFIX)

    stake_obj = leg.get("stake")
    stake_amount: float | None = None
    if not isinstance(stake_obj, Mapping):
        reasons.append(REJECT_NOT_DOLLAR_STAKE)
        reasons.append(REJECT_INVALID_STAKE_AMOUNT)
    else:
        if stake_obj.get("currency") != "USD":
            reasons.append(REJECT_NOT_DOLLAR_STAKE)
        amount = _finite(stake_obj.get("amount"))
        if amount is None or amount <= 0:
            reasons.append(REJECT_INVALID_STAKE_AMOUNT)
        else:
            stake_amount = amount

    as_of = parse_timestamp(leg.get("as_of_ts"))
    quote_ts = parse_timestamp(leg.get("quote_ts"))
    event_ts = parse_timestamp(leg.get("event_start_ts"))
    if as_of is None or quote_ts is None or event_ts is None:
        reasons.append(REJECT_INVALID_TIMESTAMP)
    elif as_of >= HOLDOUT_START_UTC:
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

    bid = _finite(leg.get("bid_cents"))
    ask = _finite(leg.get("ask_cents"))
    spread: float | None = None
    if bid is None or ask is None or not (0.0 < bid <= ask < 100.0):
        reasons.append(REJECT_INVALID_QUOTE)
    else:
        spread = ask - bid
        if spread > float(profile["max_spread_cents"]) + _EPS:
            reasons.append(REJECT_SPREAD_TOO_WIDE)

    depth = _finite(leg.get("top_depth_usd"))
    volume = _finite(leg.get("volume_24h_usd"))
    open_interest = _finite(leg.get("open_interest_usd"))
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
        if (
            stake_amount is not None
            and stake_amount > MAX_STAKE_TO_DEPTH_FRACTION * depth + _EPS
        ):
            reasons.append(REJECT_STAKE_EXCEEDS_DEPTH)

    codes = _dedupe(reasons)
    eligible = len(codes) == 0
    return {
        "eligible": eligible,
        "decision": DECISION_ELIGIBLE if eligible else DECISION_INELIGIBLE,
        "reason_codes": codes,
    }


# ---------------------------------------------------------------------------
# Independent re-implementation of Lane 34 combo structural checks (REPORT §2.3)
# ---------------------------------------------------------------------------
def independent_check_combo(
    legs: Sequence[Mapping[str, Any]],
    profiles: Mapping[str, Mapping[str, float]] | None = None,
) -> dict[str, Any]:
    profiles = profiles if profiles is not None else EXPECTED_PROFILES
    leg_results = [independent_evaluate_leg(leg, profiles) for leg in legs]
    reasons: list[str] = []
    if not legs:
        reasons.append(REJECT_EMPTY_COMBO)
    if any(not result["eligible"] for result in leg_results):
        reasons.append(REJECT_LEG_INELIGIBLE)

    leg_ids = Counter(
        leg.get("leg_id") for leg in legs if _non_empty_str(leg.get("leg_id"))
    )
    if any(count > 1 for count in leg_ids.values()):
        reasons.append(REJECT_DUPLICATE_LEG)

    for index_a in range(len(legs)):
        leg_a = legs[index_a]
        for index_b in range(index_a + 1, len(legs)):
            leg_b = legs[index_b]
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
            elif _line_value(leg_a) == _line_value(leg_b):
                reasons.append(REJECT_DUPLICATE_LEG)
            else:
                reasons.append(REJECT_OVERLAPPING_MARKET)

    event_counts = Counter(
        (leg.get("sport"), leg.get("event_id"))
        for leg in legs
        if _non_empty_str(leg.get("sport")) and _non_empty_str(leg.get("event_id"))
    )
    for (sport, _event_id), count in sorted(
        event_counts.items(), key=lambda item: (str(item[0][0]), str(item[0][1]))
    ):
        profile = profiles.get(str(sport))
        if profile is not None and count > int(profile["max_legs_per_event"]):
            reasons.append(REJECT_MAX_LEGS_PER_EVENT)

    codes = _dedupe(reasons)
    eligible = len(codes) == 0
    total_stake = 0.0
    for result, leg in zip(leg_results, legs):
        if result["eligible"]:
            stake = leg.get("stake")
            if isinstance(stake, Mapping):
                amount = _finite(stake.get("amount"))
                if amount is not None and amount > 0:
                    total_stake += amount
        else:
            stake = leg.get("stake")
            if isinstance(stake, Mapping):
                amount = _finite(stake.get("amount"))
                if amount is not None and amount > 0:
                    total_stake += amount
    return {
        "eligible": eligible,
        "decision": DECISION_ELIGIBLE if eligible else DECISION_INELIGIBLE,
        "reason_codes": codes,
        "total_stake_usd": round(total_stake, 2),
    }


# ---------------------------------------------------------------------------
# Subject loader (read-only, no import cache / no __pycache__ writes)
# ---------------------------------------------------------------------------
def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_lane34(lane34_dir: Path) -> ModuleType:
    source_path = lane34_dir / "combo_eligibility.py"
    source = source_path.read_text(encoding="utf-8")
    module = ModuleType("lane34_subject_readonly_for_audit")
    module.__file__ = str(source_path)
    module.__package__ = ""
    # Execute directly from source: bypasses importlib bytecode cache completely.
    exec(compile(source, str(source_path), "exec"), module.__dict__)
    return module


# ---------------------------------------------------------------------------
# Probe construction
# ---------------------------------------------------------------------------
def make_probe_leg(
    probe_id: str, sport: str = "NBA", overrides: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    profile = EXPECTED_PROFILES.get(sport, EXPECTED_PROFILES["NBA"])
    leg: dict[str, Any] = {
        "leg_id": probe_id,
        "sport": sport,
        "event_id": f"SYN-{sport}-20261226-GAME1",
        "market_key": f"KX{sport}-PROBE-{probe_id}",
        "market_type": "player_prop",
        "market_family": "player_primary_stat",
        "subject_id": f"{sport}-PROBE-SUBJ-{probe_id}",
        "line": 1.5,
        "side": "YES",
        "product_code": f"KX{sport}-{probe_id}-YES{PROT_SUFFIX}",
        "protected_picks_enabled": True,
        "stake": {"amount": 25.0, "currency": "USD"},
        "as_of_ts": _iso(SYNTHETIC_BASE_AS_OF),
        "quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=30)),
        "event_start_ts": _iso(SYNTHETIC_BASE_EVENT_START),
        "bid_cents": 49,
        "ask_cents": 50,
        "top_depth_usd": round(float(profile["min_top_depth_usd"]) * 1.5, 2),
        "volume_24h_usd": round(float(profile["min_volume_24h_usd"]) * 1.5, 2),
        "open_interest_usd": round(float(profile["min_open_interest_usd"]) * 1.5, 2),
    }
    if overrides:
        leg.update(copy.deepcopy(dict(overrides)))
    return leg


def _reproduced(expected: Mapping[str, Any], actual: Mapping[str, Any]) -> bool:
    return (
        bool(expected["eligible"]) == bool(actual["eligible"])
        and expected["decision"] == actual["decision"]
        and set(expected["reason_codes"]) == set(actual["reason_codes"])
    )


def run_probe_suite(subject: ModuleType) -> dict[str, Any]:
    probes: list[dict[str, Any]] = []

    def add_leg(
        category: str,
        probe_id: str,
        sport: str,
        overrides: Mapping[str, Any] | None = None,
    ) -> None:
        leg = make_probe_leg(probe_id, sport, overrides)
        expected = independent_evaluate_leg(leg)
        actual = subject.evaluate_leg(leg)
        probes.append(
            {
                "probe_id": probe_id,
                "category": category,
                "kind": "leg",
                "sport": sport,
                "expected_decision": expected["decision"],
                "actual_decision": actual.get("decision"),
                "expected_reasons": list(expected["reason_codes"]),
                "actual_reasons": list(actual.get("reason_codes", [])),
                "reproduced": _reproduced(expected, actual),
            }
        )

    def add_combo(category: str, probe_id: str, legs: list[dict[str, Any]]) -> None:
        expected = independent_check_combo(legs)
        actual = subject.check_combo(legs)
        probes.append(
            {
                "probe_id": probe_id,
                "category": category,
                "kind": "combo",
                "leg_count": len(legs),
                "expected_decision": expected["decision"],
                "actual_decision": actual.get("decision"),
                "expected_reasons": list(expected["reason_codes"]),
                "actual_reasons": list(actual.get("reason_codes", [])),
                "reproduced": _reproduced(expected, actual),
            }
        )

    # Per-sport baseline and threshold boundary probes.
    cross_profile_rows: list[dict[str, Any]] = []
    for sport in CORE_6_SPORTS:
        profile = EXPECTED_PROFILES[sport]
        max_spread = int(profile["max_spread_cents"])
        max_age = int(profile["max_quote_age_seconds"])
        min_depth = float(profile["min_top_depth_usd"])
        min_volume = float(profile["min_volume_24h_usd"])
        min_oi = float(profile["min_open_interest_usd"])
        cap_stake = round(0.25 * min_depth, 2)

        add_leg("baseline", f"{sport.lower()}_baseline", sport, {})
        add_leg(
            "spread",
            f"{sport.lower()}_spread_at_limit",
            sport,
            {"bid_cents": 49, "ask_cents": 49 + max_spread},
        )
        add_leg(
            "spread",
            f"{sport.lower()}_spread_over_limit",
            sport,
            {"bid_cents": 49, "ask_cents": 50 + max_spread},
        )
        add_leg(
            "depth",
            f"{sport.lower()}_depth_at_min",
            sport,
            {"top_depth_usd": min_depth},
        )
        add_leg(
            "depth",
            f"{sport.lower()}_depth_below_min",
            sport,
            {"top_depth_usd": round(min_depth - 0.01, 2)},
        )
        add_leg(
            "volume",
            f"{sport.lower()}_volume_at_min",
            sport,
            {"volume_24h_usd": min_volume},
        )
        add_leg(
            "volume",
            f"{sport.lower()}_volume_below_min",
            sport,
            {"volume_24h_usd": round(min_volume - 0.01, 2)},
        )
        add_leg(
            "open_interest",
            f"{sport.lower()}_oi_at_min",
            sport,
            {"open_interest_usd": min_oi},
        )
        add_leg(
            "open_interest",
            f"{sport.lower()}_oi_below_min",
            sport,
            {"open_interest_usd": round(min_oi - 0.01, 2)},
        )
        add_leg(
            "quote_age",
            f"{sport.lower()}_quote_age_at_limit",
            sport,
            {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age))},
        )
        add_leg(
            "quote_age",
            f"{sport.lower()}_quote_age_over_limit",
            sport,
            {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age + 1))},
        )
        add_leg(
            "stake_depth",
            f"{sport.lower()}_stake_at_25pct_depth",
            sport,
            {
                "top_depth_usd": min_depth,
                "stake": {"amount": cap_stake, "currency": "USD"},
            },
        )
        add_leg(
            "stake_depth",
            f"{sport.lower()}_stake_over_25pct_depth",
            sport,
            {
                "top_depth_usd": min_depth,
                "stake": {"amount": round(cap_stake + 0.01, 2), "currency": "USD"},
            },
        )

        # Cross-profile claim from Lane 34 REPORT §4.
        same_metrics = {
            "bid_cents": 49,
            "ask_cents": 52,
            "top_depth_usd": 300.0,
            "volume_24h_usd": 2500.0,
            "open_interest_usd": 1000.0,
            "quote_ts": _iso(SYNTHETIC_BASE_AS_OF - timedelta(seconds=120)),
        }
        probe_id = f"{sport.lower()}_same_metrics_cross_profile"
        leg = make_probe_leg(probe_id, sport, same_metrics)
        expected = independent_evaluate_leg(leg)
        actual = subject.evaluate_leg(leg)
        probes.append(
            {
                "probe_id": probe_id,
                "category": "cross_profile",
                "kind": "leg",
                "sport": sport,
                "expected_decision": expected["decision"],
                "actual_decision": actual.get("decision"),
                "expected_reasons": list(expected["reason_codes"]),
                "actual_reasons": list(actual.get("reason_codes", [])),
                "reproduced": _reproduced(expected, actual),
            }
        )
        cross_profile_rows.append(
            {
                "sport": sport,
                "spread_cents": 3.0,
                "quote_age_seconds": 120.0,
                "top_depth_usd": 300.0,
                "volume_24h_usd": 2500.0,
                "open_interest_usd": 1000.0,
                "expected_decision": expected["decision"],
                "actual_decision": actual.get("decision"),
                "expected_reasons": list(expected["reason_codes"]),
                "actual_reasons": list(actual.get("reason_codes", [])),
                "reproduced": _reproduced(expected, actual),
            }
        )

        # Legs-per-event cap probes (combo level).
        cap = int(profile["max_legs_per_event"])
        at_limit = [
            make_probe_leg(
                f"{sport.lower()}_event_at_{index}",
                sport,
                {
                    "subject_id": f"{sport}-EVENT-SUBJ-{index}",
                    "market_key": f"KX{sport}-EVENT-{index}",
                },
            )
            for index in range(1, cap + 1)
        ]
        add_combo(
            "legs_per_event",
            f"{sport.lower()}_legs_per_event_at_limit_{cap}",
            at_limit,
        )
        over_limit = [
            make_probe_leg(
                f"{sport.lower()}_event_over_{index}",
                sport,
                {
                    "subject_id": f"{sport}-EVENT-SUBJ-{index}",
                    "market_key": f"KX{sport}-EVENT-{index}",
                },
            )
            for index in range(1, cap + 2)
        ]
        add_combo(
            "legs_per_event",
            f"{sport.lower()}_legs_per_event_over_limit_{cap + 1}",
            over_limit,
        )

    # Global probes.
    for non_core in ("Soccer", "Tennis", "UFC"):
        add_leg(
            "sport_scope",
            f"non_core_{non_core.lower()}",
            non_core,
            {"product_code": f"KX{non_core}-PROBE-YES{PROT_SUFFIX}"},
        )
    add_leg(
        "timestamp",
        "as_of_cutoff_exact",
        "NBA",
        {
            "as_of_ts": "2026-12-28T00:00:00Z",
            "quote_ts": "2026-12-28T00:00:00Z",
            "event_start_ts": "2026-12-28T01:00:00Z",
        },
    )
    add_leg(
        "timestamp",
        "late_dec26_23_59_59_allowed",
        "NBA",
        {
            "as_of_ts": "2026-12-26T23:59:59Z",
            "quote_ts": "2026-12-26T23:59:29Z",
            "event_start_ts": "2026-12-26T23:59:59.500000Z",
        },
    )
    add_leg(
        "timestamp",
        "event_start_in_holdout",
        "NBA",
        {"event_start_ts": "2026-12-28T01:00:00Z"},
    )
    add_leg(
        "timestamp",
        "event_equals_as_of",
        "NBA",
        {"event_start_ts": _iso(SYNTHETIC_BASE_AS_OF)},
    )
    add_leg(
        "timestamp",
        "quote_after_as_of",
        "NBA",
        {"quote_ts": _iso(SYNTHETIC_BASE_AS_OF + timedelta(seconds=1))},
    )
    add_leg("timestamp", "invalid_as_of", "NBA", {"as_of_ts": "not-a-timestamp"})
    add_leg(
        "timestamp", "naive_as_of", "NBA", {"as_of_ts": "2026-12-26T17:00:00"}
    )

    add_leg(
        "prot",
        "missing_prot_yes_player_prop",
        "NBA",
        {"product_code": "KXNBA-PROBE-YES"},
    )
    add_leg(
        "prot",
        "valid_prot_yes_player_prop",
        "NBA",
        {"product_code": "KXNBA-PROBE-YES*PROT"},
    )
    add_leg(
        "prot",
        "no_side_player_prop_no_prot_allowed",
        "NBA",
        {"side": "NO", "product_code": "KXNBA-PROBE-NO"},
    )
    add_leg(
        "prot",
        "game_yes_no_prot_allowed",
        "NBA",
        {
            "market_type": "game_market",
            "market_family": "moneyline",
            "subject_id": "GAME",
            "line": None,
            "product_code": "KXNBA-GAME-YES",
        },
    )
    add_leg(
        "protected_picks",
        "protected_picks_disabled",
        "NBA",
        {"protected_picks_enabled": False},
    )

    add_leg(
        "dollar_stake",
        "units_currency",
        "NBA",
        {"stake": {"amount": 25.0, "currency": "units"}},
    )
    add_leg(
        "dollar_stake",
        "shares_currency",
        "NBA",
        {"stake": {"amount": 25.0, "currency": "shares"}},
    )
    add_leg(
        "dollar_stake",
        "zero_amount",
        "NBA",
        {"stake": {"amount": 0.0, "currency": "USD"}},
    )
    add_leg(
        "dollar_stake",
        "negative_amount",
        "NBA",
        {"stake": {"amount": -5.0, "currency": "USD"}},
    )
    add_leg(
        "dollar_stake",
        "string_amount",
        "NBA",
        {"stake": {"amount": "25", "currency": "USD"}},
    )

    add_leg("quote_validity", "bid_zero", "NBA", {"bid_cents": 0, "ask_cents": 50})
    add_leg("quote_validity", "ask_100", "NBA", {"bid_cents": 49, "ask_cents": 100})
    add_leg("quote_validity", "crossed_quote", "NBA", {"bid_cents": 55, "ask_cents": 50})

    # Combo integrity probes.
    dup_base = make_probe_leg("combo_dup_base", "NBA")
    dup_leg = copy.deepcopy(dup_base)
    dup_leg["leg_id"] = "combo_dup_copy"
    add_combo("combo_integrity", "duplicate_same_market", [dup_base, dup_leg])

    conf_yes = make_probe_leg("combo_conf_yes", "NBA", {"subject_id": "NBA-CONF"})
    conf_no = copy.deepcopy(conf_yes)
    conf_no["leg_id"] = "combo_conf_no"
    conf_no["side"] = "NO"
    conf_no["product_code"] = "KXNBA-CONF-NO"
    add_combo("combo_integrity", "conflicting_opposite_sides", [conf_yes, conf_no])

    ovl_25 = make_probe_leg(
        "combo_ovl_25", "NBA", {"subject_id": "NBA-OVL", "line": 25.5}
    )
    ovl_30 = make_probe_leg(
        "combo_ovl_30",
        "NBA",
        {
            "subject_id": "NBA-OVL",
            "line": 30.5,
            "market_key": "KXNBA-OVL-30",
        },
    )
    add_combo("combo_integrity", "overlapping_same_side_lines", [ovl_25, ovl_30])

    ml_a = make_probe_leg(
        "combo_ml_a",
        "NBA",
        {
            "market_type": "game_market",
            "market_family": "moneyline",
            "subject_id": "GAME",
            "line": None,
            "product_code": "KXNBA-ML-A-YES",
        },
    )
    ml_b = make_probe_leg(
        "combo_ml_b",
        "NBA",
        {
            "market_type": "game_market",
            "market_family": "moneyline",
            "subject_id": "GAME",
            "line": None,
            "market_key": "KXNBA-ML-B",
            "product_code": "KXNBA-ML-B-YES",
        },
    )
    add_combo("combo_integrity", "moneyline_conflict", [ml_a, ml_b])

    mixed = [make_probe_leg(f"combo_mixed_{sport}", sport) for sport in CORE_6_SPORTS]
    add_combo("combo_integrity", "valid_mixed_core6", mixed)

    good = make_probe_leg("combo_good", "NBA")
    bad = make_probe_leg(
        "combo_bad",
        "NBA",
        {
            "event_id": "SYN-NBA-20261226-GAME2",
            "bid_cents": 49,
            "ask_cents": 53,
        },
    )
    add_combo("combo_integrity", "combo_with_ineligible_leg", [good, bad])
    add_combo("combo_integrity", "empty_combo", [])

    category_summary: dict[str, dict[str, Any]] = {}
    for record in probes:
        bucket = category_summary.setdefault(
            record["category"], {"total": 0, "reproduced": 0, "disputed_ids": []}
        )
        bucket["total"] += 1
        if record["reproduced"]:
            bucket["reproduced"] += 1
        else:
            bucket["disputed_ids"].append(record["probe_id"])
    for bucket in category_summary.values():
        bucket["all_reproduced"] = bucket["total"] == bucket["reproduced"]

    return {
        "total": len(probes),
        "reproduced": sum(1 for p in probes if p["reproduced"]),
        "disputed": sum(1 for p in probes if not p["reproduced"]),
        "disputed_ids": [p["probe_id"] for p in probes if not p["reproduced"]],
        "category_summary": {
            key: category_summary[key] for key in sorted(category_summary)
        },
        "probes": probes,
        "cross_profile_reproduction": cross_profile_rows,
    }


# ---------------------------------------------------------------------------
# Audit examples JSON independently
# ---------------------------------------------------------------------------
def _decision_record(result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "eligible": bool(result.get("eligible")),
        "decision": result.get("decision"),
        "reason_codes": list(result.get("reason_codes", [])),
    }


def _compare_leg_example(
    expected: Mapping[str, Any],
    recorded: Mapping[str, Any],
    code_actual: Mapping[str, Any],
) -> dict[str, Any]:
    expected_ok = bool(expected["eligible"]) == bool(recorded.get("eligible"))
    expected_codes = set(expected["reason_codes"]) == set(recorded.get("reason_codes", []))
    expected_decision = expected["decision"] == recorded.get("decision")
    code_ok = bool(code_actual["eligible"]) == bool(recorded.get("eligible"))
    code_codes = set(code_actual["reason_codes"]) == set(recorded.get("reason_codes", []))
    code_decision = code_actual["decision"] == recorded.get("decision")
    return {
        "eligible_match": expected_ok,
        "decision_match": expected_decision,
        "reason_set_match": expected_codes,
        "exact_reason_order_match": expected["reason_codes"]
        == list(recorded.get("reason_codes", [])),
        "code_matches_recorded": code_ok and code_codes and code_decision,
        "reproduced": expected_ok and expected_decision and expected_codes and code_ok and code_codes and code_decision,
    }


def audit_lane34_examples(
    lane34_dir: Path,
    examples: Mapping[str, Any],
    subject: ModuleType,
) -> dict[str, Any]:
    leg_entries: list[dict[str, Any]] = []
    for item in examples.get("per_sport_eligible_legs", []):
        leg_entries.append(
            {
                "group": "per_sport_eligible",
                "example_id": f"per_sport_eligible:{item.get('sport')}",
                "sport": item.get("sport"),
                "leg": item["leg"],
                "recorded": item["decision"],
            }
        )
    for sport, rows in examples.get("per_sport_boundary_examples", {}).items():
        for row in rows:
            leg_entries.append(
                {
                    "group": "per_sport_boundary",
                    "example_id": row["example_id"],
                    "sport": sport,
                    "leg": row["leg"],
                    "recorded": row["decision"],
                }
            )
    for row in examples.get("global_gate_examples", []):
        leg_entries.append(
            {
                "group": "global_gate",
                "example_id": row["example_id"],
                "sport": row["leg"].get("sport"),
                "leg": row["leg"],
                "recorded": row["decision"],
            }
        )

    group_stats: dict[str, dict[str, int]] = {}
    details: list[dict[str, Any]] = []
    boundary_recomputation: dict[str, dict[str, Any]] = {}
    global_rows: list[dict[str, Any]] = []
    global_allowed = 0
    global_rejected = 0
    global_reason_counts: Counter[str] = Counter()
    all_legs_for_dates: list[tuple[str, Mapping[str, Any]]] = []

    for entry in leg_entries:
        leg = entry["leg"]
        sport = str(leg.get("sport"))
        profile = EXPECTED_PROFILES.get(sport)
        expected = independent_evaluate_leg(leg, EXPECTED_PROFILES)
        recorded = entry["recorded"]
        code_actual = subject.evaluate_leg(leg)
        comparison = _compare_leg_example(expected, recorded, code_actual)
        reproduced = comparison["reproduced"]
        bucket = group_stats.setdefault(
            entry["group"], {"total": 0, "reproduced": 0, "disputed": 0}
        )
        bucket["total"] += 1
        if reproduced:
            bucket["reproduced"] += 1
        else:
            bucket["disputed"] += 1
        detail = {
            "example_id": entry["example_id"],
            "group": entry["group"],
            "sport": sport,
            "expected_decision": expected["decision"],
            "recorded_decision": recorded.get("decision"),
            "expected_reasons": list(expected["reason_codes"]),
            "recorded_reasons": list(recorded.get("reason_codes", [])),
            "actual_code_decision": code_actual.get("decision"),
            "actual_code_reasons": list(code_actual.get("reason_codes", [])),
            "reproduced": reproduced,
            "comparison": comparison,
        }
        details.append(detail)
        all_legs_for_dates.append((entry["example_id"], leg))

        if entry["group"] == "per_sport_boundary" and sport in EXPECTED_PROFILES:
            sport_bucket = boundary_recomputation.setdefault(
                sport,
                {
                    "max_spread_cents": EXPECTED_PROFILES[sport]["max_spread_cents"],
                    "max_quote_age_seconds": EXPECTED_PROFILES[sport]["max_quote_age_seconds"],
                    "examples": [],
                },
            )
            sport_bucket["examples"].append(
                {
                    "example_id": entry["example_id"],
                    "spread_cents": recorded.get("raw_features", {}).get("spread_cents"),
                    "quote_age_seconds": recorded.get("raw_features", {}).get("quote_age_seconds"),
                    "expected_decision": expected["decision"],
                    "recorded_decision": recorded.get("decision"),
                    "expected_reasons": list(expected["reason_codes"]),
                    "recorded_reasons": list(recorded.get("reason_codes", [])),
                    "reproduced": reproduced,
                }
            )
        if entry["group"] == "global_gate":
            if recorded.get("decision") == DECISION_ELIGIBLE:
                global_allowed += 1
            else:
                global_rejected += 1
            for reason in recorded.get("reason_codes", []):
                global_reason_counts[str(reason)] += 1
            global_rows.append(
                {
                    "example_id": entry["example_id"],
                    "expected_decision": expected["decision"],
                    "recorded_decision": recorded.get("decision"),
                    "expected_reasons": list(expected["reason_codes"]),
                    "recorded_reasons": list(recorded.get("reason_codes", [])),
                    "reproduced": reproduced,
                }
            )

    for sport_bucket in boundary_recomputation.values():
        sport_bucket["all_reproduced"] = all(
            row["reproduced"] for row in sport_bucket["examples"]
        )

    # Combo examples.
    combo_rows: list[dict[str, Any]] = []
    combo_reason_counts: Counter[str] = Counter()
    for item in examples.get("combo_examples", []):
        legs = item["legs"]
        recorded = item["result"]
        expected = independent_check_combo(legs, EXPECTED_PROFILES)
        code_actual = subject.check_combo(legs)
        reproduced = (
            bool(expected["eligible"]) == bool(recorded.get("eligible"))
            and expected["decision"] == recorded.get("decision")
            and set(expected["reason_codes"]) == set(recorded.get("reason_codes", []))
            and bool(code_actual.get("eligible")) == bool(recorded.get("eligible"))
            and code_actual.get("decision") == recorded.get("decision")
            and set(code_actual.get("reason_codes", []))
            == set(recorded.get("reason_codes", []))
            and round(float(expected["total_stake_usd"]), 2)
            == round(float(recorded.get("total_stake_usd", 0.0)), 2)
        )
        for reason in recorded.get("reason_codes", []):
            combo_reason_counts[str(reason)] += 1
        combo_rows.append(
            {
                "example_id": item["example_id"],
                "leg_count": recorded.get("leg_count"),
                "sports": list(recorded.get("sports", [])),
                "total_stake_usd": recorded.get("total_stake_usd"),
                "expected_decision": expected["decision"],
                "recorded_decision": recorded.get("decision"),
                "expected_reasons": list(expected["reason_codes"]),
                "recorded_reasons": list(recorded.get("reason_codes", [])),
                "actual_code_reasons": list(code_actual.get("reason_codes", [])),
                "reproduced": reproduced,
            }
        )
        for leg in legs:
            all_legs_for_dates.append((item["example_id"], leg))

    combo_valid = sum(1 for row in combo_rows if row["recorded_decision"] == DECISION_ELIGIBLE)
    combo_invalid = sum(1 for row in combo_rows if row["recorded_decision"] == DECISION_INELIGIBLE)

    # Date compliance check (only valid YYYY-MM-DD prefixes count as dates).
    date_prefixes: set[str] = set()
    positive_dates: set[str] = set()
    cutoff_example_ids: set[str] = set()
    invalid_timestamp_example_ids: set[str] = set()
    for example_id, leg in all_legs_for_dates:
        for key in ("as_of_ts", "quote_ts", "event_start_ts"):
            value = leg.get(key)
            if isinstance(value, str) and len(value) >= 10:
                prefix = value[:10]
                try:
                    datetime.strptime(prefix, "%Y-%m-%d")
                except ValueError:
                    invalid_timestamp_example_ids.add(example_id)
                    continue
                date_prefixes.add(prefix)
                if prefix == "2026-12-28":
                    cutoff_example_ids.add(example_id)
    for detail in details:
        if detail["recorded_decision"] == DECISION_ELIGIBLE:
            leg = next(
                l for eid, l in all_legs_for_dates if eid == detail["example_id"]
            )
            for key in ("as_of_ts", "quote_ts", "event_start_ts"):
                value = str(leg.get(key))
                prefix = value[:10]
                try:
                    datetime.strptime(prefix, "%Y-%m-%d")
                except ValueError:
                    continue
                positive_dates.add(prefix)
    for item in examples.get("combo_examples", []):
        if item.get("result", {}).get("eligible"):
            for leg in item["legs"]:
                for key in ("as_of_ts", "quote_ts", "event_start_ts"):
                    prefix = str(leg.get(key))[:10]
                    try:
                        datetime.strptime(prefix, "%Y-%m-%d")
                    except ValueError:
                        continue
                    positive_dates.add(prefix)
    disallowed_dates = sorted(
        d for d in date_prefixes if d not in {SYNTHETIC_DATE_LIMIT, "2026-12-28"}
    )
    date_compliance = {
        "synthetic_date_limit": SYNTHETIC_DATE_LIMIT,
        "observed_example_dates": sorted(date_prefixes),
        "positive_eligible_example_dates": sorted(positive_dates),
        "positive_examples_only_on_synthetic_date_limit": positive_dates
        == {SYNTHETIC_DATE_LIMIT},
        "cutoff_2026_12_28_only_in_negative_examples": all(
            detail["recorded_decision"] == DECISION_INELIGIBLE
            for detail in details
            if detail["example_id"] in cutoff_example_ids
        ),
        "cutoff_date_example_ids": sorted(cutoff_example_ids),
        "invalid_timestamp_example_ids": sorted(invalid_timestamp_example_ids),
        "disallowed_gap_dates": disallowed_dates,
    }

    total_leg_examples = len(details)
    reproduced_leg_examples = sum(1 for d in details if d["reproduced"])
    disputed_leg_examples = [
        d["example_id"] for d in details if not d["reproduced"]
    ]
    total_combo_examples = len(combo_rows)
    reproduced_combo_examples = sum(1 for row in combo_rows if row["reproduced"])
    disputed_combo_examples = [
        row["example_id"] for row in combo_rows if not row["reproduced"]
    ]

    return {
        "total_leg_examples": total_leg_examples,
        "reproduced_leg_examples": reproduced_leg_examples,
        "disputed_leg_examples": len(disputed_leg_examples),
        "disputed_leg_example_ids": disputed_leg_examples,
        "group_stats": {key: group_stats[key] for key in sorted(group_stats)},
        "leg_example_details": details,
        "boundary_recomputation": boundary_recomputation,
        "global_gate_audit": {
            "total": len(global_rows),
            "allowed": global_allowed,
            "rejected": global_rejected,
            "all_reproduced": all(row["reproduced"] for row in global_rows),
            "rejection_reason_counts": {
                key: int(global_reason_counts[key]) for key in sorted(global_reason_counts)
            },
            "examples": global_rows,
        },
        "combo_examples_audit": {
            "total": total_combo_examples,
            "reproduced": reproduced_combo_examples,
            "disputed": len(disputed_combo_examples),
            "disputed_ids": disputed_combo_examples,
            "eligible_combos": combo_valid,
            "ineligible_combos": combo_invalid,
            "reason_counts": {
                key: int(combo_reason_counts[key]) for key in sorted(combo_reason_counts)
            },
            "examples": combo_rows,
        },
        "date_compliance": date_compliance,
    }


# ---------------------------------------------------------------------------
# Main audit result builder
# ---------------------------------------------------------------------------
def build_audit_results(lane34_dir: Path | None = None) -> dict[str, Any]:
    if lane34_dir is None:
        lane34_dir = Path(__file__).resolve().parent.parent / "lane34"
    lane34_dir = Path(lane34_dir)
    required_files = (
        "combo_eligibility.py",
        "test_combo_eligibility.py",
        "eligibility_examples.json",
        "REPORT.md",
    )
    missing_files = [name for name in required_files if not (lane34_dir / name).exists()]
    if missing_files:
        raise FileNotFoundError(f"missing Lane 34 files: {missing_files}")

    file_hashes = {
        name: {
            "sha256": _sha256_file(lane34_dir / name),
            "bytes": (lane34_dir / name).stat().st_size,
        }
        for name in required_files
    }
    examples = json.loads((lane34_dir / "eligibility_examples.json").read_text(encoding="utf-8"))
    subject = load_lane34(lane34_dir)

    # Profile & constant audit.
    examples_profiles = examples.get("sport_profiles", {})
    code_profiles = getattr(subject, "SPORT_PROFILES", {})
    profile_checks = {
        "expected_profiles_match_reported_examples": examples_profiles == EXPECTED_PROFILES,
        "expected_profiles_match_lane34_code": code_profiles == EXPECTED_PROFILES,
        "core6_sports_match": tuple(getattr(subject, "CORE_6_SPORTS", ())) == CORE_6_SPORTS,
        "holdout_start_utc_match": getattr(subject, "HOLDOUT_START_UTC", None)
        == HOLDOUT_START_UTC,
        "stake_depth_fraction_match": float(
            getattr(subject, "MAX_STAKE_TO_DEPTH_FRACTION", -1.0)
        )
        == MAX_STAKE_TO_DEPTH_FRACTION,
        "prot_suffix_constant_match": getattr(subject, "PROT_SUFFIX", None) == PROT_SUFFIX,
        "market_types_match": tuple(getattr(subject, "MARKET_TYPES", ())) == MARKET_TYPES,
        "sides_match": tuple(getattr(subject, "SIDES", ())) == SIDES,
    }
    all_profile_checks = all(profile_checks.values())

    examples_audit = audit_lane34_examples(lane34_dir, examples, subject)
    probe_audit = run_probe_suite(subject)

    disputed_gates: list[str] = []
    if not all_profile_checks:
        disputed_gates.append("profile_or_constant_mismatch")
    for category, bucket in probe_audit["category_summary"].items():
        if not bucket["all_reproduced"]:
            disputed_gates.append(f"probe:{category}")
    if examples_audit["disputed_leg_examples"]:
        disputed_gates.append("examples:legs")
    if examples_audit["combo_examples_audit"]["disputed"]:
        disputed_gates.append("examples:combos")
    if not examples_audit["date_compliance"]["positive_examples_only_on_synthetic_date_limit"]:
        disputed_gates.append("date_compliance")
    disputed_gates = _dedupe(disputed_gates)

    expected_categories = (
        "baseline",
        "spread",
        "depth",
        "volume",
        "open_interest",
        "quote_age",
        "stake_depth",
        "legs_per_event",
        "cross_profile",
        "sport_scope",
        "timestamp",
        "prot",
        "protected_picks",
        "dollar_stake",
        "quote_validity",
        "combo_integrity",
    )
    reproduced_categories = [
        category
        for category in expected_categories
        if probe_audit["category_summary"].get(category, {}).get("all_reproduced")
    ]
    all_examples_reproduced = (
        examples_audit["disputed_leg_examples"] == 0
        and examples_audit["combo_examples_audit"]["disputed"] == 0
    )
    all_probes_reproduced = probe_audit["disputed"] == 0
    all_reproduced = (
        all_profile_checks
        and all_examples_reproduced
        and all_probes_reproduced
        and not disputed_gates
    )

    # Hypothesized thresholds summary (all numeric gates are synthetic/hypothesized).
    hypothesized_thresholds = {
        "status": "HYPOTHESIZED_SYNTHETIC_THRESHOLDS_NOT_EMPIRICALLY_VALIDATED",
        "per_sport": EXPECTED_PROFILES,
        "global": {
            "max_stake_to_depth_fraction": MAX_STAKE_TO_DEPTH_FRACTION,
            "holdout_start_utc": _iso(HOLDOUT_START_UTC),
            "prot_suffix": PROT_SUFFIX,
            "dollar_currency": "USD",
        },
        "note": (
            "All numeric thresholds are synthetic policy assumptions. This audit verifies "
            "deterministic implementation consistency only; it does not validate profitability "
            "or a real out-of-sample edge."
        ),
    }

    return {
        "schema_version": AUDIT_SCHEMA_VERSION,
        "auditor": "lane38-independent-audit",
        "audit_ruleset": AUDIT_RULESET,
        "audited_lane34_dir": "outputs/lane34",
        "audited_ruleset_version": AUDITED_RULESET_VERSION,
        "audited_files_sha256": file_hashes,
        "synthetic_only": True,
        "real_oos_edge_claimed": False,
        "overall_status": "ALL_REPRODUCED" if all_reproduced else "DISPUTED",
        "summary": {
            "profiles_and_constants_match": all_profile_checks,
            "leg_examples_total": examples_audit["total_leg_examples"],
            "leg_examples_reproduced": examples_audit["reproduced_leg_examples"],
            "leg_examples_disputed": examples_audit["disputed_leg_examples"],
            "combo_examples_total": examples_audit["combo_examples_audit"]["total"],
            "combo_examples_reproduced": examples_audit["combo_examples_audit"]["reproduced"],
            "combo_examples_disputed": examples_audit["combo_examples_audit"]["disputed"],
            "probes_total": probe_audit["total"],
            "probes_reproduced": probe_audit["reproduced"],
            "probes_disputed": probe_audit["disputed"],
            "disputed_gates": disputed_gates,
            "overall_reproduced": all_reproduced,
        },
        "expected_profiles": EXPECTED_PROFILES,
        "profile_audit": {
            "checks": profile_checks,
            "all_match": all_profile_checks,
            "reported_sport_profiles": examples_profiles,
            "lane34_code_sport_profiles": code_profiles,
            "lane34_constants": {
                "CORE_6_SPORTS": list(getattr(subject, "CORE_6_SPORTS", ())),
                "HOLDOUT_START_UTC": _iso(getattr(subject, "HOLDOUT_START_UTC"))
                if getattr(subject, "HOLDOUT_START_UTC", None) is not None
                else None,
                "MAX_STAKE_TO_DEPTH_FRACTION": getattr(
                    subject, "MAX_STAKE_TO_DEPTH_FRACTION", None
                ),
                "PROT_SUFFIX": getattr(subject, "PROT_SUFFIX", None),
                "MARKET_TYPES": list(getattr(subject, "MARKET_TYPES", ())),
                "SIDES": list(getattr(subject, "SIDES", ())),
            },
        },
        "leg_examples_audit": examples_audit,
        "probe_audit": probe_audit,
        "reproduced_vs_hypothesized": {
            "reproduced_gate_categories": reproduced_categories,
            "reproduced_examples": {
                "leg_examples_reproduced": examples_audit["reproduced_leg_examples"],
                "leg_examples_total": examples_audit["total_leg_examples"],
                "combo_examples_reproduced": examples_audit["combo_examples_audit"]["reproduced"],
                "combo_examples_total": examples_audit["combo_examples_audit"]["total"],
            },
            "disputed_gates": disputed_gates,
            "hypothesized_thresholds": hypothesized_thresholds,
        },
    }


def _main() -> None:  # pragma: no cover - CLI helper
    parser = argparse.ArgumentParser(description="Lane 38 independent audit of Lane 34")
    parser.add_argument(
        "--write-results",
        action="store_true",
        help="write audit_results.json next to this module",
    )
    args = parser.parse_args()
    results = build_audit_results()
    if args.write_results:
        out_path = Path(__file__).with_name("audit_results.json")
        text = json.dumps(results, indent=2, sort_keys=False, allow_nan=False) + "\n"
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
    else:
        print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":  # pragma: no cover
    _main()
