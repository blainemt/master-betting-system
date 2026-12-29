#!/usr/bin/env python3
"""Lane 46 — Core-6 pre-bet guard checklist (research only; synthetic data only).

Combines the reproduced Lane 42/43 guard findings into a deterministic research-only
pre-bet checklist for synthetic Kalshi protected combos and Dabble 16-leg slips across
NBA, NFL, NHL, NCAAB, NCAAF and MLB.

Never places bets and does not propose going live. No network, databases, secrets,
port 8787, git operations, or writes outside outputs/lane46/. All dates in synthetic
fixtures are 2026-12-26 (strictly before the 2026-12-28 holdout window).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path
from typing import Any, Mapping, Sequence

sys.dont_write_bytecode = True

SCHEMA_VERSION = "lane46.checklist_results.v1"
RULESET_VERSION = "lane46-prebet-guard-checklist-v1"

CORE_6_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
MARKET_TYPES = ("player_prop", "team_market", "game_market")
SIDES = ("YES", "NO")
TIER_ORDER = {"100x": 1, "250x": 2, "500x": 3, "1000x": 4}
SAFER_TO_TIGHTER_TIERS = ("100x", "250x", "500x", "1000x")
PROT_SUFFIX = "*PROT"
FILL_FAIR_FLOOR = 0.60
DABBLE_EXACT_LEGS = 16
DABBLE_LEG_CAP = 16
SYNTHETIC_DATE_LIMIT = "2026-12-26"
SYNTHETIC_LAST_DATE = date(2026, 12, 26)
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"
EXPOSURE_CAP_USD = 25.0
DEFAULT_STAKE_USD = 5.0

DECISION_PASS = "PASS"
DECISION_REJECT = "REJECT"
DECISION_NO_SWAP = "NO_SWAP_NEEDED"
DECISION_SUBSTITUTE = "SUBSTITUTE"

REJECT_MISSING_FIELD = "REJECT_MISSING_FIELD"
REJECT_INVALID_PLATFORM = "REJECT_INVALID_PLATFORM"
REJECT_NON_CORE_SPORT = "REJECT_NON_CORE_SPORT"
REJECT_INVALID_DATE = "REJECT_INVALID_DATE"
REJECT_DATE_AFTER_SYNTHETIC_LIMIT = "REJECT_DATE_AFTER_SYNTHETIC_LIMIT"
REJECT_INVALID_SIDE = "REJECT_INVALID_SIDE"
REJECT_INVALID_MARKET_TYPE = "REJECT_INVALID_MARKET_TYPE"
REJECT_MISSING_PROT_SUFFIX = "REJECT_MISSING_PROT_SUFFIX"
REJECT_NOT_DOLLAR_STAKE = "REJECT_NOT_DOLLAR_STAKE"
REJECT_INVALID_STAKE_AMOUNT = "REJECT_INVALID_STAKE_AMOUNT"
REJECT_MISSING_FILL_FAIR = "REJECT_MISSING_FILL_FAIR"
REJECT_INVALID_FILL_FAIR = "REJECT_INVALID_FILL_FAIR"
REJECT_FILL_FAIR_BELOW_FLOOR = "REJECT_FILL_FAIR_BELOW_FLOOR"
REJECT_INVALID_LADDER_TIER = "REJECT_INVALID_LADDER_TIER"
REJECT_PROTECTED_PICKS_DISABLED = "REJECT_PROTECTED_PICKS_DISABLED"
REJECT_EMPTY_SLIP = "REJECT_EMPTY_SLIP"
REJECT_DABBLE_NOT_16 = "REJECT_DABBLE_NOT_16"
REJECT_DABBLE_LEG_CAP = "REJECT_DABBLE_LEG_CAP"
REJECT_INVALID_LEDGER = "REJECT_INVALID_LEDGER"
REJECT_INVALID_CAP = "REJECT_INVALID_CAP"
EXPOSURE_CAP_SAME_RUNG_PLAYER_SUBSTITUTION = (
    "EXPOSURE_CAP_SAME_RUNG_PLAYER_SUBSTITUTION"
)
REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE = (
    "REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE"
)
REJECT_TIGHTER_RUNG_FORBIDDEN = "REJECT_TIGHTER_RUNG_FORBIDDEN"

CHECKLIST_STEPS = (
    {
        "step": 1,
        "name": "core6_sport_and_synthetic_date_gate",
        "function": "evaluate_leg_guard",
        "detail": "Core 6 only; date must be ISO date <= 2026-12-26.",
    },
    {
        "step": 2,
        "name": "dollar_only_finite_positive_stake",
        "function": "_validate_stake",
        "detail": "Reject NaN/inf/non-positive/non-numeric/bool amounts and non-USD currency.",
    },
    {
        "step": 3,
        "name": "side_exact_and_prot_on_yes_player_props",
        "function": "evaluate_leg_guard",
        "detail": "side must be exact YES/NO; lowercase/missing side is invalid; YES player props require market_ticker ending *PROT.",
    },
    {
        "step": 4,
        "name": "fill_fair_required_and_floor_060",
        "function": "_validate_fill_fair",
        "detail": "Both slip and every leg must carry numeric fill_fair >= 0.60; missing/invalid rejected.",
    },
    {
        "step": 5,
        "name": "kalshi_protected_picks_enabled",
        "function": "evaluate_slip",
        "detail": "Kalshi protected combo slip must have protected_picks_enabled true.",
    },
    {
        "step": 6,
        "name": "dabble_exact_16_and_dabble16_leg_cap",
        "function": "evaluate_slip",
        "detail": "Dabble slips must be exactly 16 legs; Kalshi route marked as Dabble 16-leg slip rejects >16 legs.",
    },
    {
        "step": 7,
        "name": "exposure_cap_same_rung_player_substitution",
        "function": "evaluate_exposure_swap",
        "detail": "If player is at exposure cap, switch to a different player at the exact same ladder tier; never use a tighter tier as fallback.",
    },
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _dedupe(items: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _finite_positive_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _finite_nonnegative_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def parse_iso_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _sanitize_for_json(value: Any) -> Any:
    """Convert non-finite floats to tagged strings so audit spec JSON has no NaN literals."""
    if isinstance(value, float):
        if math.isnan(value):
            return "<float NaN>"
        if math.isinf(value):
            return "<float +Infinity>" if value > 0 else "<float -Infinity>"
        return value
    if isinstance(value, Mapping):
        return {str(k): _sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_for_json(v) for v in value]
    return copy.deepcopy(value)


# ---------------------------------------------------------------------------
# Individual guard validators
# ---------------------------------------------------------------------------
def _validate_stake(stake: Any) -> list[str]:
    """USD-only finite positive numeric stake; reject bool/NaN/inf/non-numeric."""
    if not isinstance(stake, Mapping):
        return [REJECT_NOT_DOLLAR_STAKE, REJECT_INVALID_STAKE_AMOUNT]
    reasons: list[str] = []
    if stake.get("currency") != "USD":
        reasons.append(REJECT_NOT_DOLLAR_STAKE)
    if _finite_positive_number(stake.get("amount")) is None:
        reasons.append(REJECT_INVALID_STAKE_AMOUNT)
    return _dedupe(reasons)


def _validate_fill_fair(value: Any, present: bool) -> list[str]:
    """Missing or non-finite fill/fair rejected; floor 0.60 inclusive."""
    if not present or value is None:
        return [REJECT_MISSING_FILL_FAIR]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return [REJECT_INVALID_FILL_FAIR]
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return [REJECT_INVALID_FILL_FAIR]
    if not math.isfinite(number):
        return [REJECT_INVALID_FILL_FAIR]
    if number < FILL_FAIR_FLOOR:
        return [REJECT_FILL_FAIR_BELOW_FLOOR]
    return []


def evaluate_leg_guard(
    leg: Mapping[str, Any], platform: str = "kalshi"
) -> dict[str, Any]:
    """Check one synthetic leg against combined side/*PROT/stake/fill_fair/tier/sport/date guards."""
    reasons: list[str] = []
    if not isinstance(leg, Mapping):
        return {
            "eligible": False,
            "leg_id": None,
            "player_id": None,
            "sport": None,
            "reason_codes": [REJECT_MISSING_FIELD],
        }

    if not _non_empty_str(leg.get("leg_id")) or not _non_empty_str(
        leg.get("player_id")
    ):
        reasons.append(REJECT_MISSING_FIELD)

    sport = leg.get("sport")
    if sport not in CORE_6_SPORTS:
        reasons.append(REJECT_NON_CORE_SPORT)

    parsed_date = parse_iso_date(leg.get("date"))
    if parsed_date is None:
        reasons.append(REJECT_INVALID_DATE)
    elif parsed_date > SYNTHETIC_LAST_DATE:
        reasons.append(REJECT_DATE_AFTER_SYNTHETIC_LIMIT)

    # Stake is optional at leg level (slip-level stake covers the slip), but if a
    # leg-level stake is present it must also pass the dollar/finite guard.
    if "stake" in leg:
        reasons.extend(_validate_stake(leg.get("stake")))

    # Fill/fair is required on every leg as well as on the slip; missing is failure.
    reasons.extend(
        _validate_fill_fair(leg.get("fill_fair"), "fill_fair" in leg)
    )

    market_type = leg.get("market_type")
    if market_type not in MARKET_TYPES:
        reasons.append(REJECT_INVALID_MARKET_TYPE)

    side = leg.get("side")
    if side not in SIDES:
        # Lowercase/missing/None/whitespace/other side values are invalid side
        # encodings; do NOT silently treat them as unprotected YES or as NO.
        reasons.append(REJECT_INVALID_SIDE)
    elif side == "YES" and market_type == "player_prop":
        ticker = leg.get("market_ticker")
        if not isinstance(ticker, str) or not ticker.endswith(PROT_SUFFIX):
            reasons.append(REJECT_MISSING_PROT_SUFFIX)

    if platform == "kalshi":
        if leg.get("ladder_tier") not in TIER_ORDER:
            reasons.append(REJECT_INVALID_LADDER_TIER)
    elif leg.get("ladder_tier") is not None and leg.get("ladder_tier") not in TIER_ORDER:
        reasons.append(REJECT_INVALID_LADDER_TIER)

    codes = _dedupe(reasons)
    return {
        "eligible": len(codes) == 0,
        "leg_id": leg.get("leg_id"),
        "player_id": leg.get("player_id"),
        "sport": sport,
        "side": side,
        "market_type": market_type,
        "ladder_tier": leg.get("ladder_tier"),
        "fill_fair": leg.get("fill_fair"),
        "reason_codes": codes,
    }


# ---------------------------------------------------------------------------
# Slip checklist
# ---------------------------------------------------------------------------
def evaluate_slip(slip: Mapping[str, Any]) -> dict[str, Any]:
    """Apply all slip-level and leg-level guards to a Kalshi combo or Dabble slip."""
    if not isinstance(slip, Mapping):
        raise TypeError("slip must be a mapping")

    platform = slip.get("platform")
    default_format = (
        "dabble_16" if platform == "dabble" else "kalshi_protected_combo"
    )
    slip_format = slip.get("slip_format", default_format)
    slip_reasons: list[str] = []
    leg_results: list[dict[str, Any]] = []

    if platform not in ("kalshi", "dabble"):
        slip_reasons.append(REJECT_INVALID_PLATFORM)

    stake = slip.get("stake")
    slip_reasons.extend(_validate_stake(stake))
    stake_amount = None
    if isinstance(stake, Mapping):
        stake_amount = _finite_positive_number(stake.get("amount"))

    slip_reasons.extend(
        _validate_fill_fair(slip.get("fill_fair"), "fill_fair" in slip)
    )

    if platform == "kalshi" and slip.get("protected_picks_enabled") is not True:
        slip_reasons.append(REJECT_PROTECTED_PICKS_DISABLED)

    raw_legs = slip.get("legs")
    legs: list[Any] = list(raw_legs) if isinstance(raw_legs, list) else []
    if not isinstance(raw_legs, list) or not legs:
        slip_reasons.append(REJECT_EMPTY_SLIP)

    # Exact-16 Dabble rule and Dabble-16 context leg cap.
    if platform == "dabble":
        if len(legs) != DABBLE_EXACT_LEGS:
            slip_reasons.append(REJECT_DABBLE_NOT_16)
        if len(legs) > DABBLE_LEG_CAP:
            slip_reasons.append(REJECT_DABBLE_LEG_CAP)
    elif platform == "kalshi" and slip_format == "dabble_16":
        if len(legs) > DABBLE_LEG_CAP:
            slip_reasons.append(REJECT_DABBLE_LEG_CAP)
        elif len(legs) != DABBLE_EXACT_LEGS:
            slip_reasons.append(REJECT_DABBLE_NOT_16)

    all_reasons: list[str] = list(slip_reasons)
    for leg in legs:
        if not isinstance(leg, Mapping):
            leg_result = {
                "eligible": False,
                "leg_id": None,
                "player_id": None,
                "reason_codes": [REJECT_MISSING_FIELD],
            }
        else:
            leg_result = evaluate_leg_guard(
                leg, platform=platform if platform in ("kalshi", "dabble") else "kalshi"
            )
        leg_results.append(leg_result)
        all_reasons.extend(leg_result["reason_codes"])

    slip_reason_codes = _dedupe(slip_reasons)
    reason_codes = _dedupe(all_reasons)
    eligible = len(reason_codes) == 0
    return {
        "slip_id": slip.get("slip_id"),
        "platform": platform,
        "slip_format": slip_format,
        "leg_count": len(legs),
        "stake_usd": stake_amount,
        "fill_fair": (
            float(slip["fill_fair"])
            if isinstance(slip.get("fill_fair"), (int, float))
            and not isinstance(slip.get("fill_fair"), bool)
            and math.isfinite(float(slip["fill_fair"]))
            else None
        ),
        "decision": DECISION_PASS if eligible else DECISION_REJECT,
        "eligible": eligible,
        "slip_level_reason_codes": slip_reason_codes,
        "reason_codes": reason_codes,
        "leg_results": leg_results,
    }


# ---------------------------------------------------------------------------
# Exposure-cap / rung-preservation guard
# ---------------------------------------------------------------------------
def is_tighter_rung(primary_tier: Any, other_tier: Any) -> bool:
    """True if other_tier is a tighter (riskier higher-multiplier) ladder rung."""
    if primary_tier not in TIER_ORDER or other_tier not in TIER_ORDER:
        return False
    return TIER_ORDER[other_tier] > TIER_ORDER[primary_tier]


def _validate_ledger(ledger: Any) -> tuple[dict[str, float] | None, list[str]]:
    if ledger is None:
        return {}, []
    if not isinstance(ledger, Mapping):
        return None, [REJECT_INVALID_LEDGER]
    out: dict[str, float] = {}
    for player_id, exposure in ledger.items():
        if not _non_empty_str(player_id):
            return None, [REJECT_INVALID_LEDGER]
        parsed = _finite_nonnegative_number(exposure)
        if parsed is None:
            return None, [REJECT_INVALID_LEDGER]
        out[str(player_id)] = parsed
    return out, []


def evaluate_exposure_swap(
    primary_leg: Mapping[str, Any],
    alternatives: Sequence[Mapping[str, Any]],
    ledger: Mapping[str, Any] | None = None,
    stake_usd: Any = DEFAULT_STAKE_USD,
    cap_usd: Any = EXPOSURE_CAP_USD,
    platform: str = "kalshi",
) -> dict[str, Any]:
    """If primary player is at exposure cap, substitute a different player at SAME tier.

    Never drops to a tighter rung. If no same-tier valid player is available, reject
    even if a tighter-rung candidate exists.
    """
    reasons: list[str] = []
    stake_reasons = _validate_stake({"amount": stake_usd, "currency": "USD"})
    if stake_reasons:
        reasons.extend(stake_reasons)
    stake_value = _finite_positive_number(stake_usd)
    cap_value = _finite_positive_number(cap_usd)
    if cap_value is None:
        reasons.append(REJECT_INVALID_CAP)
    ledger_values, ledger_reasons = _validate_ledger(ledger)
    if ledger_reasons:
        reasons.extend(ledger_reasons)
    if reasons:
        return {
            "decision": DECISION_REJECT,
            "eligible": False,
            "reason_codes": _dedupe(reasons),
            "selected_leg_id": None,
            "selected_player_id": None,
            "selected_tier": None,
            "tighter_rung_used": False,
            "rung_changed": False,
            "tighter_candidates_ignored": [],
            "other_tier_candidates": [],
        }

    assert stake_value is not None and cap_value is not None
    ledger_map = ledger_values or {}
    primary_result = evaluate_leg_guard(primary_leg, platform=platform)
    if not primary_result["eligible"]:
        return {
            "decision": DECISION_REJECT,
            "eligible": False,
            "reason_codes": list(primary_result["reason_codes"]),
            "selected_leg_id": None,
            "selected_player_id": None,
            "selected_tier": None,
            "tighter_rung_used": False,
            "rung_changed": False,
            "tighter_candidates_ignored": [],
            "other_tier_candidates": [],
        }

    primary_player = primary_leg["player_id"]
    primary_tier = primary_leg["ladder_tier"]
    existing_primary = ledger_map.get(primary_player, 0.0)
    exposure_if_kept = existing_primary + stake_value

    base = {
        "primary_leg_id": primary_leg.get("leg_id"),
        "primary_player_id": primary_player,
        "primary_tier": primary_tier,
        "stake_usd": stake_value,
        "cap_usd": cap_value,
        "player_exposure_before_usd": existing_primary,
        "exposure_if_kept_usd": exposure_if_kept,
        "tighter_rung_used": False,
        "rung_changed": False,
    }

    if exposure_if_kept <= cap_value + 1e-12:
        return {
            **base,
            "decision": DECISION_NO_SWAP,
            "eligible": True,
            "reason_codes": [],
            "selected_leg_id": primary_leg.get("leg_id"),
            "selected_player_id": primary_player,
            "selected_tier": primary_tier,
            "tighter_candidates_ignored": [],
            "other_tier_candidates": [],
            "same_tier_replacement_candidates_considered": 0,
        }

    same_tier_candidates: list[tuple[tuple[float, str], Mapping[str, Any], dict[str, Any], float]] = []
    other_tier_candidates: list[dict[str, Any]] = []
    tighter_candidates_ignored: list[dict[str, Any]] = []
    same_tier_rejected_reasons: list[dict[str, Any]] = []

    for alt in alternatives or ():
        if not isinstance(alt, Mapping):
            continue
        alt_result = evaluate_leg_guard(alt, platform=platform)
        if not alt_result["eligible"]:
            continue
        alt_player = alt["player_id"]
        alt_tier = alt["ladder_tier"]
        if alt_player == primary_player:
            continue
        if alt_tier != primary_tier:
            record = {
                "leg_id": alt.get("leg_id"),
                "player_id": alt_player,
                "tier": alt_tier,
                "is_tighter": is_tighter_rung(primary_tier, alt_tier),
            }
            other_tier_candidates.append(record)
            if record["is_tighter"]:
                tighter_candidates_ignored.append(record)
            continue
        alt_exposure_before = ledger_map.get(alt_player, 0.0)
        alt_exposure_after = alt_exposure_before + stake_value
        if alt_exposure_after > cap_value + 1e-12:
            same_tier_rejected_reasons.append(
                {
                    "leg_id": alt.get("leg_id"),
                    "player_id": alt_player,
                    "reason": "player_already_at_cap",
                    "exposure_after_usd": alt_exposure_after,
                }
            )
            continue
        prob = alt.get("model_hit_prob", 0.0)
        if (
            isinstance(prob, bool)
            or not isinstance(prob, (int, float))
            or not math.isfinite(float(prob))
        ):
            prob_value = 0.0
        else:
            prob_value = float(prob)
        sort_key = (-prob_value, str(alt_result["leg_id"]))
        same_tier_candidates.append((sort_key, alt, alt_result, alt_exposure_after))

    if same_tier_candidates:
        same_tier_candidates.sort(key=lambda item: item[0])
        _, chosen, chosen_result, chosen_exposure_after = same_tier_candidates[0]
        return {
            **base,
            "decision": DECISION_SUBSTITUTE,
            "eligible": True,
            "reason_codes": [EXPOSURE_CAP_SAME_RUNG_PLAYER_SUBSTITUTION],
            "selected_leg_id": chosen.get("leg_id"),
            "selected_player_id": chosen["player_id"],
            "selected_tier": chosen["ladder_tier"],
            "selected_leg": _sanitize_for_json(dict(chosen)),
            "selected_model_hit_prob": chosen.get("model_hit_prob"),
            "replacement_exposure_after_usd": chosen_exposure_after,
            "same_tier_replacement_candidates_considered": len(same_tier_candidates),
            "same_tier_rejected_candidates": same_tier_rejected_reasons,
            "other_tier_candidates": other_tier_candidates,
            "tighter_candidates_ignored": tighter_candidates_ignored,
        }

    reasons = [REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE]
    if tighter_candidates_ignored:
        reasons.append(REJECT_TIGHTER_RUNG_FORBIDDEN)
    return {
        **base,
        "decision": DECISION_REJECT,
        "eligible": False,
        "reason_codes": _dedupe(reasons),
        "selected_leg_id": None,
        "selected_player_id": None,
        "selected_tier": None,
        "same_tier_replacement_candidates_considered": 0,
        "same_tier_rejected_candidates": same_tier_rejected_reasons,
        "other_tier_candidates": other_tier_candidates,
        "tighter_candidates_ignored": tighter_candidates_ignored,
    }


# ---------------------------------------------------------------------------
# Upstream context (read-only hashes of Lane 42/43/45 files)
# ---------------------------------------------------------------------------
def upstream_context(root: Path | None = None) -> dict[str, Any]:
    outputs = Path(__file__).resolve().parent.parent if root is None else root
    files = (
        "lane45/audit_results.json",
        "lane45/REPORT.md",
        "lane42/guard_results.json",
        "lane42/REPORT.md",
        "lane43/conflict_results.json",
        "lane43/REPORT.md",
    )
    hashes: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for rel in files:
        path = outputs / rel
        if not path.is_file():
            missing.append(f"outputs/{rel}")
            continue
        data = path.read_bytes()
        hashes[f"outputs/{rel}"] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
    lane45_summary = {}
    lane45_path = outputs / "lane45/audit_results.json"
    if lane45_path.is_file():
        try:
            payload = json.loads(lane45_path.read_text(encoding="utf-8"))
            summary = payload.get("summary", {})
            lane45_summary = {
                "overall_status": summary.get("overall_status"),
                "claims_total": summary.get("claims_total"),
                "claims_reproduced": summary.get("claims_reproduced"),
                "claims_disputed": summary.get("claims_disputed"),
            }
        except (OSError, ValueError, TypeError):
            lane45_summary = {}
    return {
        "sources_missing": missing,
        "files_sha256": hashes,
        "lane45_audit_summary": lane45_summary,
        "context_note": (
            "Lane 46 was built from the reproduced Lane 45/Lane 42/Lane 43 findings; "
            "those files were read only and not modified."
        ),
    }


# ---------------------------------------------------------------------------
# Synthetic example builders
# ---------------------------------------------------------------------------
def make_example_leg(
    sport: str,
    leg_id: str,
    player_id: str,
    *,
    tier: str | None = "250x",
    side: str = "YES",
    market_type: str = "player_prop",
    market_ticker: str | None = None,
    fill_fair: float = 0.74,
    date_str: str = SYNTHETIC_DATE_LIMIT,
    model_hit_prob: float = 0.78,
) -> dict[str, Any]:
    if market_ticker is None:
        if side == "YES" and market_type == "player_prop":
            market_ticker = f"SYN-{player_id}-YES{PROT_SUFFIX}"
        else:
            market_ticker = f"SYN-{player_id}-{side}"
    leg: dict[str, Any] = {
        "leg_id": leg_id,
        "sport": sport,
        "date": date_str,
        "player_id": player_id,
        "side": side,
        "market_type": market_type,
        "market_ticker": market_ticker,
        "fill_fair": fill_fair,
        "model_hit_prob": model_hit_prob,
    }
    if tier is not None:
        leg["ladder_tier"] = tier
    return leg


def _base_kalshi_slip(sport: str, slip_id: str | None = None) -> dict[str, Any]:
    return {
        "slip_id": slip_id or f"SYN-{sport}-KALSHI-01",
        "platform": "kalshi",
        "slip_format": "kalshi_protected_combo",
        "protected_picks_enabled": True,
        "stake": {"amount": DEFAULT_STAKE_USD, "currency": "USD"},
        "fill_fair": 0.74,
        "legs": [
            make_example_leg(
                sport,
                f"LEG-{sport}-K1",
                f"{sport}-PLAYER-1",
                tier="250x",
                fill_fair=0.72,
                model_hit_prob=0.79,
            ),
            make_example_leg(
                sport,
                f"LEG-{sport}-K2",
                f"{sport}-PLAYER-2",
                tier="250x",
                side="NO",
                market_ticker=f"SYN-{sport}-PLAYER-2-NO",
                fill_fair=0.70,
                model_hit_prob=0.74,
            ),
        ],
    }


def _base_dabble_slip(sport: str) -> dict[str, Any]:
    legs = []
    for index in range(DABBLE_EXACT_LEGS):
        legs.append(
            make_example_leg(
                sport,
                f"LEG-{sport}-D{index + 1:02d}",
                f"{sport}-DPLAYER-{index + 1:02d}",
                tier=None,
                fill_fair=round(0.66 + (index % 5) * 0.015, 3),
                model_hit_prob=round(0.70 + (index % 4) * 0.02, 3),
            )
        )
    return {
        "slip_id": f"SYN-{sport}-DABBLE-16",
        "platform": "dabble",
        "slip_format": "dabble_16",
        "stake": {"amount": DEFAULT_STAKE_USD, "currency": "USD"},
        "fill_fair": 0.71,
        "legs": legs,
    }


def _swap_fixture(sport: str) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, float]]:
    primary = make_example_leg(
        sport,
        f"SWAP-{sport}-PRIMARY",
        f"{sport}-CAPPED-PLAYER",
        tier="250x",
        fill_fair=0.70,
        model_hit_prob=0.76,
    )
    alternatives = [
        make_example_leg(
            sport,
            f"SWAP-{sport}-SAME-TIER-A",
            f"{sport}-ALT-SAME-TIER-A",
            tier="250x",
            fill_fair=0.69,
            model_hit_prob=0.79,
        ),
        make_example_leg(
            sport,
            f"SWAP-{sport}-SAME-TIER-B",
            f"{sport}-ALT-SAME-TIER-B",
            tier="250x",
            fill_fair=0.68,
            model_hit_prob=0.74,
        ),
        make_example_leg(
            sport,
            f"SWAP-{sport}-TIGHTER-FALLBACK",
            f"{sport}-ALT-TIGHTER",
            tier="1000x",
            fill_fair=0.69,
            model_hit_prob=0.90,
        ),
    ]
    ledger = {f"{sport}-CAPPED-PLAYER": EXPOSURE_CAP_USD}
    return primary, alternatives, ledger


def _rejection_case(
    example_id: str,
    description: str,
    slip: Mapping[str, Any],
    expected_reason: str,
) -> dict[str, Any]:
    result = evaluate_slip(slip)
    return {
        "example_id": example_id,
        "description": description,
        "input": _sanitize_for_json(dict(slip)),
        "expected_reason": expected_reason,
        "result": result,
        "expected_matched": (
            result["decision"] == DECISION_REJECT
            and expected_reason in result["reason_codes"]
        ),
    }


def _swap_example(
    example_id: str,
    description: str,
    primary: Mapping[str, Any],
    alternatives: Sequence[Mapping[str, Any]],
    ledger: Mapping[str, Any],
    stake_usd: float = DEFAULT_STAKE_USD,
    cap_usd: float = EXPOSURE_CAP_USD,
) -> dict[str, Any]:
    result = evaluate_exposure_swap(
        primary,
        alternatives,
        ledger=ledger,
        stake_usd=stake_usd,
        cap_usd=cap_usd,
    )
    return {
        "example_id": example_id,
        "description": description,
        "primary_leg": _sanitize_for_json(dict(primary)),
        "alternatives": _sanitize_for_json([dict(x) for x in alternatives]),
        "ledger": _sanitize_for_json(dict(ledger)),
        "stake_usd": stake_usd,
        "cap_usd": cap_usd,
        "result": result,
    }


def build_checklist_results() -> dict[str, Any]:
    """Build deterministic checklist results and worked synthetic examples."""
    kalshi_valid: list[dict[str, Any]] = []
    dabble_valid: list[dict[str, Any]] = []
    swap_valid: list[dict[str, Any]] = []
    for sport in CORE_6_SPORTS:
        k_slip = _base_kalshi_slip(sport)
        k_result = evaluate_slip(k_slip)
        kalshi_valid.append(
            {
                "example_id": f"valid_kalshi_{sport}",
                "sport": sport,
                "description": (
                    f"Synthetic {sport} Kalshi protected combo with USD $5 stake, "
                    "fill_fair >= .60, YES player prop *PROT and NO prop without *PROT."
                ),
                "slip": k_slip,
                "result": k_result,
            }
        )
        d_slip = _base_dabble_slip(sport)
        d_result = evaluate_slip(d_slip)
        dabble_valid.append(
            {
                "example_id": f"valid_dabble_16_{sport}",
                "sport": sport,
                "description": (
                    f"Synthetic {sport} Dabble slip with exactly 16 legs, USD $5 stake, "
                    "fill_fair >= .60, all YES player props with *PROT."
                ),
                "slip": d_slip,
                "result": d_result,
            }
        )
        primary, alternatives, ledger = _swap_fixture(sport)
        swap_example = _swap_example(
            f"exposure_same_rung_substitute_{sport}",
            (
                f"{sport} capped player at 250x: switch to a different player at same "
                "250x tier; 1000x tighter candidate ignored."
            ),
            primary,
            alternatives,
            ledger,
        )
        swap_valid.append(swap_example)

    # Positive controls.
    floor_slip = _base_kalshi_slip("NBA", "SYN-CONTROL-FLOOR-060")
    floor_slip["fill_fair"] = 0.60
    for leg in floor_slip["legs"]:
        leg["fill_fair"] = 0.60
    floor_result = evaluate_slip(floor_slip)
    no_side_control = _base_kalshi_slip("NBA", "SYN-CONTROL-NO-SIDE")
    no_side_control["legs"][0] = make_example_leg(
        "NBA",
        "LEG-NBA-NO-PROT",
        "NBA-NO-PROP",
        tier="250x",
        side="NO",
        market_ticker="SYN-NBA-NO-PROP-NO",
        fill_fair=0.72,
    )
    no_side_result = evaluate_slip(no_side_control)
    game_control = _base_kalshi_slip("NBA", "SYN-CONTROL-GAME-MARKET")
    game_control["legs"][0] = make_example_leg(
        "NBA",
        "LEG-NBA-GAME-YES",
        "NBA-GAME-MARKET",
        tier="250x",
        side="YES",
        market_type="game_market",
        market_ticker="SYN-NBA-GAME-YES",
        fill_fair=0.72,
    )
    game_result = evaluate_slip(game_control)
    under_cap_primary, under_cap_alts, _ = _swap_fixture("NBA")
    under_cap_swap = _swap_example(
        "exposure_under_cap_no_swap_needed",
        "NBA primary player below cap: no substitution needed.",
        under_cap_primary,
        under_cap_alts,
        {"NBA-CAPPED-PLAYER": 5.0},
    )
    control_pass_examples = [
        {
            "example_id": "control_fill_fair_exact_060_passes",
            "description": "fill/fair exactly .60 is at the floor and passes.",
            "slip": floor_slip,
            "result": floor_result,
            "expected_matched": floor_result["decision"] == DECISION_PASS,
        },
        {
            "example_id": "control_no_side_player_prop_without_prot_passes",
            "description": "Valid NO-side player prop does not require *PROT.",
            "slip": no_side_control,
            "result": no_side_result,
            "expected_matched": no_side_result["decision"] == DECISION_PASS,
        },
        {
            "example_id": "control_yes_game_market_without_prot_passes",
            "description": "YES non-player game market does not require *PROT.",
            "slip": game_control,
            "result": game_result,
            "expected_matched": game_result["decision"] == DECISION_PASS,
        },
        {
            **under_cap_swap,
            "expected_matched": (
                under_cap_swap["result"]["decision"] == DECISION_NO_SWAP
                and under_cap_swap["result"]["eligible"] is True
            ),
        },
    ]

    # Guard rejection examples (synthetic mutations of the NBA base slips).
    rejection_examples: list[dict[str, Any]] = []

    def base_kalshi() -> dict[str, Any]:
        return _base_kalshi_slip("NBA")

    # Non-finite / bad stakes.
    for example_id, description, amount_or_value, reason in (
        ("nan_stake", "NaN stake amount rejected.", float("nan"), REJECT_INVALID_STAKE_AMOUNT),
        ("inf_stake", "+inf stake amount rejected.", float("inf"), REJECT_INVALID_STAKE_AMOUNT),
        ("zero_stake", "Zero stake rejected.", 0.0, REJECT_INVALID_STAKE_AMOUNT),
        ("negative_stake", "Negative stake rejected.", -5.0, REJECT_INVALID_STAKE_AMOUNT),
        ("non_numeric_stake", "String stake rejected.", "5", REJECT_INVALID_STAKE_AMOUNT),
        ("bool_stake_true", "Boolean True stake rejected.", True, REJECT_INVALID_STAKE_AMOUNT),
        ("bool_stake_false", "Boolean False stake rejected.", False, REJECT_INVALID_STAKE_AMOUNT),
    ):
        slip = base_kalshi()
        slip["stake"]["amount"] = amount_or_value
        rejection_examples.append(
            _rejection_case(example_id, description, slip, reason)
        )

    units_slip = base_kalshi()
    units_slip["stake"]["currency"] = "units"
    rejection_examples.append(
        _rejection_case(
            "non_usd_stake_units",
            "Stake currency units rejected; dollars only.",
            units_slip,
            REJECT_NOT_DOLLAR_STAKE,
        )
    )
    leg_stake_slip = base_kalshi()
    leg_stake_slip["legs"][0]["stake"] = {"amount": float("nan"), "currency": "USD"}
    rejection_examples.append(
        _rejection_case(
            "leg_level_nan_stake",
            "Leg-level NaN stake also rejected.",
            leg_stake_slip,
            REJECT_INVALID_STAKE_AMOUNT,
        )
    )

    # Side casing / *PROT behavior.
    lower_slip = base_kalshi()
    lower_slip["legs"][0]["side"] = "yes"
    lower_slip["legs"][0]["market_ticker"] = "SYN-NBA-PLAYER-1-YES"
    rejection_examples.append(
        _rejection_case(
            "lowercase_side_yes_without_prot",
            "side='yes' without *PROT is invalid side, not accepted as unprotected YES.",
            lower_slip,
            REJECT_INVALID_SIDE,
        )
    )
    missing_side_slip = base_kalshi()
    del missing_side_slip["legs"][0]["side"]
    missing_side_slip["legs"][0]["market_ticker"] = "SYN-NBA-PLAYER-1-YES"
    rejection_examples.append(
        _rejection_case(
            "missing_side_without_prot",
            "Missing side without *PROT is invalid side.",
            missing_side_slip,
            REJECT_INVALID_SIDE,
        )
    )
    mixed_slip = base_kalshi()
    mixed_slip["legs"][0]["side"] = "Yes"
    mixed_slip["legs"][0]["market_ticker"] = "SYN-NBA-PLAYER-1-YES"
    rejection_examples.append(
        _rejection_case(
            "mixed_case_side_without_prot",
            "side='Yes' is invalid side.",
            mixed_slip,
            REJECT_INVALID_SIDE,
        )
    )
    ws_slip = base_kalshi()
    ws_slip["legs"][0]["side"] = "YES "
    ws_slip["legs"][0]["market_ticker"] = "SYN-NBA-PLAYER-1-YES"
    rejection_examples.append(
        _rejection_case(
            "whitespace_side_without_prot",
            "side='YES ' is invalid side.",
            ws_slip,
            REJECT_INVALID_SIDE,
        )
    )
    no_prot_slip = base_kalshi()
    no_prot_slip["legs"][0]["market_ticker"] = "SYN-NBA-PLAYER-1-YES"
    rejection_examples.append(
        _rejection_case(
            "uppercase_yes_missing_prot",
            "Valid YES player prop without *PROT suffix rejected.",
            no_prot_slip,
            REJECT_MISSING_PROT_SUFFIX,
        )
    )
    lower_prot_slip = base_kalshi()
    lower_prot_slip["legs"][0]["market_ticker"] = "SYN-NBA-PLAYER-1-YES*prot"
    rejection_examples.append(
        _rejection_case(
            "uppercase_yes_lowercase_prot_suffix",
            "*PROT suffix is case-sensitive; lowercase *prot rejected.",
            lower_prot_slip,
            REJECT_MISSING_PROT_SUFFIX,
        )
    )

    # Fill/fair missing, below floor, invalid.
    missing_slip_ff = base_kalshi()
    del missing_slip_ff["fill_fair"]
    rejection_examples.append(
        _rejection_case(
            "missing_slip_fill_fair",
            "Missing slip fill_fair rejected rather than passing.",
            missing_slip_ff,
            REJECT_MISSING_FILL_FAIR,
        )
    )
    missing_leg_ff = base_kalshi()
    del missing_leg_ff["legs"][0]["fill_fair"]
    rejection_examples.append(
        _rejection_case(
            "missing_leg_fill_fair",
            "Missing leg fill_fair rejected rather than passing.",
            missing_leg_ff,
            REJECT_MISSING_FILL_FAIR,
        )
    )
    below_slip_ff = base_kalshi()
    below_slip_ff["fill_fair"] = 0.599
    rejection_examples.append(
        _rejection_case(
            "fill_fair_below_floor_slip",
            "Slip fill_fair .599 below .60 floor rejected.",
            below_slip_ff,
            REJECT_FILL_FAIR_BELOW_FLOOR,
        )
    )
    below_leg_ff = base_kalshi()
    below_leg_ff["legs"][0]["fill_fair"] = 0.599
    rejection_examples.append(
        _rejection_case(
            "fill_fair_below_floor_leg",
            "Leg fill_fair .599 below .60 floor rejected.",
            below_leg_ff,
            REJECT_FILL_FAIR_BELOW_FLOOR,
        )
    )
    nan_ff_slip = base_kalshi()
    nan_ff_slip["fill_fair"] = float("nan")
    rejection_examples.append(
        _rejection_case(
            "fill_fair_nan_invalid",
            "NaN fill_fair is invalid rather than below floor.",
            nan_ff_slip,
            REJECT_INVALID_FILL_FAIR,
        )
    )
    str_ff_slip = base_kalshi()
    str_ff_slip["fill_fair"] = "0.80"
    rejection_examples.append(
        _rejection_case(
            "fill_fair_non_numeric_invalid",
            "String fill_fair is invalid.",
            str_ff_slip,
            REJECT_INVALID_FILL_FAIR,
        )
    )

    # Dabble exact-16 and Kalshi route in Dabble-16 context.
    dabble_15 = _base_dabble_slip("NBA")
    dabble_15["legs"] = dabble_15["legs"][:15]
    rejection_examples.append(
        _rejection_case(
            "dabble_15_legs",
            "Dabble slip with 15 legs rejected; exact 16 required.",
            dabble_15,
            REJECT_DABBLE_NOT_16,
        )
    )
    dabble_17 = _base_dabble_slip("NBA")
    extra = copy.deepcopy(dabble_17["legs"][-1])
    extra["leg_id"] = "LEG-NBA-D17"
    extra["player_id"] = "NBA-DPLAYER-17"
    extra["market_ticker"] = "SYN-NBA-DPLAYER-17-YES*PROT"
    dabble_17["legs"].append(extra)
    rejection_examples.append(
        _rejection_case(
            "dabble_17_legs",
            "Dabble slip with 17 legs rejected for not 16 and over leg cap.",
            dabble_17,
            REJECT_DABBLE_LEG_CAP,
        )
    )
    kalshi_dabble_context = {
        "slip_id": "SYN-NBA-KALSHI-ROUTE-17-IN-DABBLE16-CONTEXT",
        "platform": "kalshi",
        "slip_format": "dabble_16",
        "protected_picks_enabled": True,
        "stake": {"amount": DEFAULT_STAKE_USD, "currency": "USD"},
        "fill_fair": 0.72,
        "legs": [
            make_example_leg(
                "NBA",
                f"ROUTE-LEG-{i:02d}",
                f"ROUTE-PLAYER-{i:02d}",
                tier="250x",
                fill_fair=0.70,
                model_hit_prob=0.75,
            )
            for i in range(1, 18)
        ],
    }
    rejection_examples.append(
        _rejection_case(
            "kalshi_route_17_legs_in_dabble_16_context",
            "Kalshi route with 17 legs rejected when presented as a Dabble 16-leg slip.",
            kalshi_dabble_context,
            REJECT_DABBLE_LEG_CAP,
        )
    )

    # Other global gates.
    picks_off = base_kalshi()
    picks_off["protected_picks_enabled"] = False
    rejection_examples.append(
        _rejection_case(
            "kalshi_protected_picks_disabled",
            "Kalshi combo with Protected Picks disabled rejected.",
            picks_off,
            REJECT_PROTECTED_PICKS_DISABLED,
        )
    )
    soccer_slip = base_kalshi()
    soccer_slip["legs"][0]["sport"] = "Soccer"
    rejection_examples.append(
        _rejection_case(
            "non_core_sport_soccer",
            "Soccer rejected; core 6 sports only.",
            soccer_slip,
            REJECT_NON_CORE_SPORT,
        )
    )
    bad_tier = base_kalshi()
    bad_tier["legs"][0]["ladder_tier"] = "2000x"
    rejection_examples.append(
        _rejection_case(
            "invalid_ladder_tier",
            "Ladder tier 2000x rejected.",
            bad_tier,
            REJECT_INVALID_LADDER_TIER,
        )
    )

    # Exposure swap rejection/control examples.
    primary, alternatives, ledger = _swap_fixture("NBA")
    only_tighter = [alternatives[2]]
    swap_reject_tighter = _swap_example(
        "exposure_only_tighter_available_reject",
        "Primary at 250x is capped; only 1000x tighter candidate exists -> reject, never tighten.",
        primary,
        only_tighter,
        ledger,
    )
    swap_reject_all_capped = _swap_example(
        "exposure_same_tier_candidates_also_capped_reject",
        "Primary and same-tier alternatives are at cap; no same-tier substitute -> reject.",
        primary,
        alternatives[:2],
        {
            "NBA-CAPPED-PLAYER": EXPOSURE_CAP_USD,
            "NBA-ALT-SAME-TIER-A": EXPOSURE_CAP_USD,
            "NBA-ALT-SAME-TIER-B": EXPOSURE_CAP_USD,
        },
    )
    swap_rejection_examples = [swap_reject_tighter, swap_reject_all_capped]

    summary = {
        "kalshi_valid_examples_total": len(kalshi_valid),
        "kalshi_valid_examples_pass": sum(
            1
            for e in kalshi_valid
            if e["result"]["decision"] == DECISION_PASS
        ),
        "dabble_valid_examples_total": len(dabble_valid),
        "dabble_valid_examples_pass": sum(
            1 for e in dabble_valid if e["result"]["decision"] == DECISION_PASS
        ),
        "exposure_same_rung_substitute_examples_total": len(swap_valid),
        "exposure_same_rung_substitute_examples_correct": sum(
            1
            for e in swap_valid
            if e["result"]["decision"] == DECISION_SUBSTITUTE
            and e["result"]["selected_tier"] == e["result"]["primary_tier"]
            and e["result"]["tighter_rung_used"] is False
            and bool(e["result"]["tighter_candidates_ignored"])
        ),
        "control_pass_examples_total": len(control_pass_examples),
        "guard_rejection_examples_total": len(rejection_examples),
        "guard_rejection_examples_rejected_with_expected_reason": sum(
            1 for e in rejection_examples if e["expected_matched"]
        ),
        "exposure_swap_rejection_examples_total": len(swap_rejection_examples),
        "exposure_swap_rejection_examples_correct": sum(
            1
            for e in swap_rejection_examples
            if e["result"]["decision"] == DECISION_REJECT
            and e["result"]["selected_leg_id"] is None
            and e["result"]["tighter_rung_used"] is False
            and (
                e["example_id"] != "exposure_only_tighter_available_reject"
                or (
                    REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE
                    in e["result"]["reason_codes"]
                    and REJECT_TIGHTER_RUNG_FORBIDDEN
                    in e["result"]["reason_codes"]
                    and len(e["result"]["tighter_candidates_ignored"]) == 1
                )
            )
        ),
    }
    all_expected = (
        summary["kalshi_valid_examples_pass"] == summary["kalshi_valid_examples_total"] == 6
        and summary["dabble_valid_examples_pass"]
        == summary["dabble_valid_examples_total"]
        == 6
        and summary["exposure_same_rung_substitute_examples_correct"]
        == summary["exposure_same_rung_substitute_examples_total"]
        == 6
        and all(e["expected_matched"] for e in control_pass_examples)
        and summary["guard_rejection_examples_rejected_with_expected_reason"]
        == summary["guard_rejection_examples_total"]
        and summary["exposure_swap_rejection_examples_correct"]
        == summary["exposure_swap_rejection_examples_total"]
        == 2
    )
    summary["all_expected_behavior_observed"] = all_expected

    return {
        "schema_version": SCHEMA_VERSION,
        "ruleset_version": RULESET_VERSION,
        "synthetic_only": True,
        "research_only": True,
        "real_oos_edge_claimed": False,
        "no_go_live_proposed": True,
        "holdout_window": {"start": HOLDOUT_START, "end": HOLDOUT_END},
        "synthetic_date_limit": SYNTHETIC_DATE_LIMIT,
        "constants": {
            "core_6_sports": list(CORE_6_SPORTS),
            "tier_order": dict(TIER_ORDER),
            "fill_fair_floor": FILL_FAIR_FLOOR,
            "dabble_exact_legs": DABBLE_EXACT_LEGS,
            "dabble_leg_cap": DABBLE_LEG_CAP,
            "exposure_cap_usd": EXPOSURE_CAP_USD,
            "default_stake_usd": DEFAULT_STAKE_USD,
            "prot_suffix": PROT_SUFFIX,
        },
        "upstream_context": upstream_context(),
        "checklist_steps": list(CHECKLIST_STEPS),
        "worked_examples": {
            "valid_kalshi_by_sport": kalshi_valid,
            "valid_dabble_16leg_by_sport": dabble_valid,
            "exposure_same_rung_substitute_by_sport": swap_valid,
            "control_pass_examples": control_pass_examples,
            "guard_rejection_examples": rejection_examples,
            "exposure_swap_rejection_examples": swap_rejection_examples,
        },
        "summary": summary,
        "verified_vs_hypothesized": {
            "verified": (
                "Deterministic guard behavior on synthetic inputs: finite USD stake, exact "
                "side/*PROT, required fill_fair >= .60, exact-16 Dabble and Dabble-16 "
                "route cap, same-rung exposure substitution, core-6/date checks."
            ),
            "hypothesized": [
                "All probabilities, quotes, fill/fair values, caps, stakes and dates are synthetic policy assumptions.",
                "No real venue behavior or real out-of-sample edge is validated.",
                "No proposition to go live; research-only checklist.",
            ],
        },
    }


def _main() -> None:  # pragma: no cover - CLI helper
    parser = argparse.ArgumentParser(description="Lane 46 pre-bet guard checklist")
    parser.add_argument(
        "--write-results",
        action="store_true",
        help="write checklist_results.json next to this module",
    )
    args = parser.parse_args()
    results = build_checklist_results()
    if args.write_results:
        out_path = Path(__file__).with_name("checklist_results.json")
        text = json.dumps(results, indent=2, sort_keys=False, allow_nan=False) + "\n"
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
    else:
        print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":  # pragma: no cover
    _main()
