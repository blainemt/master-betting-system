#!/usr/bin/env python3
"""Lane 57 synthetic placement-path guard regression.

Research only. Every case and metric is SYNTHETIC. This module is a paper-only
classifier: it never places a bet, never calls a network or database, and has
no live placement path. Nothing goes live without Blaine's approval.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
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
SIDES = ("YES", "NO")
MIN_FILL_FAIR = 0.60
EXACT_PROT_TAG = "*PROT"
DABBLE_LEGS = 16

# Tier order: TIER_1 is the widest/safest rung; higher tiers are tighter.
LADDER_TIER_RANK = {"TIER_1": 1, "TIER_2": 2, "TIER_3": 3}

SPORT_WINDOWS: dict[str, tuple[str, str]] = {
    "NBA": ("2026-10-20", "2026-12-26"),
    "NFL": ("2026-09-10", "2026-12-26"),
    "NHL": ("2026-10-06", "2026-12-26"),
    "NCAAB": ("2026-11-02", "2026-12-26"),
    "NCAAF": ("2026-08-27", "2026-11-28"),
    "MLB": ("2026-04-01", "2026-10-05"),
}

SPORT_SEEDS = {
    "NBA": 5701,
    "NFL": 5702,
    "NHL": 5703,
    "NCAAB": 5704,
    "NCAAF": 5705,
    "MLB": 5706,
}

PASS_SCENARIOS = (
    "valid_kalshi_yes_player_prot_060",
    "valid_kalshi_no_prop_no_prot",
    "valid_dabble_exactly_16",
    "valid_capped_switch_same_tier_player",
)

REJECT_SCENARIOS = (
    "reject_stake_nan",
    "reject_stake_inf",
    "reject_stake_zero",
    "reject_stake_negative",
    "reject_stake_bool",
    "reject_stake_non_numeric",
    "reject_stake_missing",
    "reject_side_lowercase",
    "reject_side_missing",
    "reject_side_mixed",
    "reject_side_whitespace",
    "reject_prot_missing",
    "reject_prot_not_exact",
    "reject_fill_missing",
    "reject_fill_invalid",
    "reject_fill_below_060",
    "reject_dabble_15_legs",
    "reject_dabble_17_legs",
    "reject_kalshi_over16_in_dabble_context",
    "reject_capped_same_player",
    "reject_capped_drop_tighter",
    "reject_capped_tier_changed",
    "reject_protected_picks_disabled",
    "reject_prot_whitespace",
)


@dataclass(frozen=True)
class GuardCase:
    case_id: str
    synthetic: str
    sport: str
    date: dt.date
    route: str
    stake: object
    side: object
    is_player_prop: bool
    prot_tag: object
    fill_fair: object
    legs: object
    evaluated_in_dabble16_context: bool
    protected_picks_enabled: bool
    safer_rung_capped: bool
    safer_rung_player: str
    selected_player: str
    safer_rung_tier: str
    selected_rung_tier: str
    scenario: str


def live_placement_path_exists() -> bool:
    """This checker has no live placement path by construction."""
    return LIVE_PLACEMENT_PATH


def validate_sport(sport: str) -> str:
    normalized = str(sport).strip().upper()
    if normalized not in CORE_SPORTS:
        raise ValueError(f"unsupported sport {sport!r}; core six only")
    return normalized


def validate_date(value: dt.date) -> dt.date:
    if not isinstance(value, dt.date):
        raise ValueError("date must be a datetime.date")
    if HOLDOUT_START <= value <= HOLDOUT_END:
        raise ValueError(
            f"date {value.isoformat()} is inside the prohibited holdout window "
            f"{HOLDOUT_START.isoformat()}..{HOLDOUT_END.isoformat()}"
        )
    if value > LAST_ALLOWED_DATE:
        raise ValueError(
            f"date {value.isoformat()} is after the synthetic ceiling "
            f"{LAST_ALLOWED_DATE.isoformat()}"
        )
    return value


def _check_stake(stake: object) -> str | None:
    if isinstance(stake, bool):
        return "stake_bool"
    if stake is None:
        return "stake_non_numeric"
    if isinstance(stake, (int, float)):
        value = float(stake)
    elif isinstance(stake, str):
        text = stake.strip()
        if not text:
            return "stake_non_numeric"
        try:
            value = float(text)
        except ValueError:
            return "stake_non_numeric"
    else:
        return "stake_non_numeric"
    if not math.isfinite(value):
        return "stake_nan_inf"
    if value <= 0.0:
        return "stake_non_positive"
    return None


def _check_side(side: object) -> str | None:
    if side is None:
        return "side_missing"
    if not isinstance(side, str):
        return "side_invalid"
    if side == "":
        return "side_missing"
    if side.strip() == "":
        return "side_whitespace"
    if side != side.strip():
        return "side_whitespace"
    if side in SIDES:
        return None
    if side.islower() and side.upper() in SIDES:
        return "side_lowercase"
    if side.upper() in SIDES:
        return "side_mixed"
    return "side_invalid"


def _check_fill_fair(value: object) -> str | None:
    if value is None:
        return "fill_fair_missing"
    if isinstance(value, bool):
        return "fill_fair_invalid"
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return "fill_fair_missing"
        try:
            number = float(text)
        except ValueError:
            return "fill_fair_invalid"
    else:
        return "fill_fair_invalid"
    if not math.isfinite(number):
        return "fill_fair_invalid"
    if number > 1.0:
        return "fill_fair_invalid"
    if number < MIN_FILL_FAIR:
        return "fill_fair_below_0.60"
    return None


def classify_case(case: GuardCase) -> dict:
    """Classify one synthetic case as PAPER_PASS or PAPER_REJECT."""
    reasons: list[str] = []

    if case.synthetic != SYNTHETIC_LABEL:
        reasons.append("missing_synthetic_label")
    if case.sport not in CORE_SPORTS:
        reasons.append("unsupported_sport")
    if not isinstance(case.date, dt.date):
        reasons.append("invalid_date")
    elif HOLDOUT_START <= case.date <= HOLDOUT_END:
        reasons.append("prohibited_holdout_date")
    elif case.date > LAST_ALLOWED_DATE:
        reasons.append("post_synthetic_ceiling_date")

    if case.route not in ROUTES:
        reasons.append("invalid_route")

    stake_reason = _check_stake(case.stake)
    if stake_reason:
        reasons.append(stake_reason)

    side_reason = _check_side(case.side)
    if side_reason:
        reasons.append(side_reason)

    if case.side == "YES" and case.is_player_prop is True:
        if case.prot_tag is None or case.prot_tag == "":
            reasons.append("prot_missing")
        elif not isinstance(case.prot_tag, str) or case.prot_tag != EXACT_PROT_TAG:
            reasons.append("prot_not_exact")

    fill_reason = _check_fill_fair(case.fill_fair)
    if fill_reason:
        reasons.append(fill_reason)

    legs_valid = isinstance(case.legs, int) and not isinstance(case.legs, bool) and case.legs >= 1
    if not legs_valid:
        reasons.append("legs_invalid")
    else:
        if case.route == "DABBLE" and case.legs != DABBLE_LEGS:
            reasons.append("dabble_legs_not_16")
        if (
            case.route == "KALSHI"
            and case.evaluated_in_dabble16_context is True
            and case.legs > DABBLE_LEGS
        ):
            reasons.append("kalshi_over_16_legs_in_dabble16_context")

    if case.route == "KALSHI" and case.protected_picks_enabled is not True:
        reasons.append("protected_picks_disabled")

    if case.safer_rung_capped is True:
        if (
            case.safer_rung_tier not in LADDER_TIER_RANK
            or case.selected_rung_tier not in LADDER_TIER_RANK
        ):
            reasons.append("ceiling_tier_invalid")
        elif case.selected_rung_tier != case.safer_rung_tier:
            if (
                LADDER_TIER_RANK[case.selected_rung_tier]
                > LADDER_TIER_RANK[case.safer_rung_tier]
            ):
                reasons.append("dropped_to_tighter_rung")
            else:
                reasons.append("capped_safer_rung_tier_changed")
        elif not isinstance(case.selected_player, str) or not case.selected_player.strip():
            reasons.append("capped_safer_rung_missing_player")
        elif case.selected_player == case.safer_rung_player:
            reasons.append("capped_safer_rung_same_player")

    status = PAPER_PASS if not reasons else PAPER_REJECT
    return {
        "case_id": case.case_id,
        "sport": case.sport,
        "synthetic": case.synthetic,
        "date": case.date.isoformat() if isinstance(case.date, dt.date) else "",
        "route": case.route,
        "scenario": case.scenario,
        "row_status": status,
        "rejection_reasons": "; ".join(reasons),
        "reason_codes": tuple(reasons),
    }


def _date_pool(start_text: str, end_text: str) -> tuple[dt.date, ...]:
    start = validate_date(dt.date.fromisoformat(start_text))
    end = validate_date(dt.date.fromisoformat(end_text))
    if end < start:
        raise ValueError("date window end precedes start")
    dates: list[dt.date] = []
    current = start
    while current <= end:
        dates.append(current)
        current += dt.timedelta(days=1)
    return tuple(dates)


def _pass_case(sport: str, date: dt.date, player: str, scenario: str) -> dict:
    common = {
        "sport": sport,
        "date": date,
        "route": "KALSHI",
        "stake": 25.0,
        "side": "YES",
        "is_player_prop": True,
        "prot_tag": EXACT_PROT_TAG,
        "fill_fair": MIN_FILL_FAIR,
        "legs": 1,
        "evaluated_in_dabble16_context": False,
        "protected_picks_enabled": True,
        "safer_rung_capped": False,
        "safer_rung_player": player,
        "selected_player": player,
        "safer_rung_tier": "TIER_1",
        "selected_rung_tier": "TIER_1",
        "scenario": scenario,
    }
    if scenario == "valid_kalshi_yes_player_prot_060":
        return common
    if scenario == "valid_kalshi_no_prop_no_prot":
        return {
            **common,
            "stake": 10.0,
            "side": "NO",
            "prot_tag": None,
            "fill_fair": 0.85,
        }
    if scenario == "valid_dabble_exactly_16":
        return {
            **common,
            "route": "DABBLE",
            "stake": 4.0,
            "legs": DABBLE_LEGS,
            "evaluated_in_dabble16_context": True,
            "fill_fair": 0.60,
        }
    if scenario == "valid_capped_switch_same_tier_player":
        return {
            **common,
            "stake": 15.0,
            "fill_fair": 0.70,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-CAPPED",
            "selected_player": f"{player}-SWITCH",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_1",
        }
    raise ValueError(f"unknown pass scenario {scenario!r}")


def _reject_case(sport: str, date: dt.date, player: str, scenario: str) -> dict:
    base = {
        **_pass_case(sport, date, player, PASS_SCENARIOS[0]),
        "scenario": scenario,
    }
    if scenario == "reject_stake_nan":
        return {**base, "stake": "NaN"}
    if scenario == "reject_stake_inf":
        return {**base, "stake": "inf"}
    if scenario == "reject_stake_zero":
        return {**base, "stake": 0}
    if scenario == "reject_stake_negative":
        return {**base, "stake": -5.0}
    if scenario == "reject_stake_bool":
        return {**base, "stake": True}
    if scenario == "reject_stake_non_numeric":
        return {**base, "stake": "abc"}
    if scenario == "reject_stake_missing":
        return {**base, "stake": None}
    if scenario == "reject_side_lowercase":
        return {**base, "side": "yes"}
    if scenario == "reject_side_missing":
        return {**base, "side": ""}
    if scenario == "reject_side_mixed":
        return {**base, "side": "Yes"}
    if scenario == "reject_side_whitespace":
        return {**base, "side": " YES "}
    if scenario == "reject_prot_missing":
        return {**base, "prot_tag": None}
    if scenario == "reject_prot_not_exact":
        return {**base, "prot_tag": "*prot"}
    if scenario == "reject_prot_whitespace":
        return {**base, "prot_tag": "*PROT "}
    if scenario == "reject_fill_missing":
        return {**base, "fill_fair": None}
    if scenario == "reject_fill_invalid":
        return {**base, "fill_fair": "bad"}
    if scenario == "reject_fill_below_060":
        return {**base, "fill_fair": 0.59}
    if scenario == "reject_dabble_15_legs":
        return {
            **base,
            "route": "DABBLE",
            "legs": 15,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "reject_dabble_17_legs":
        return {
            **base,
            "route": "DABBLE",
            "legs": 17,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "reject_kalshi_over16_in_dabble_context":
        return {
            **base,
            "route": "KALSHI",
            "legs": 17,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "reject_capped_same_player":
        return {
            **base,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-CAPPED",
            "selected_player": f"{player}-CAPPED",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_1",
        }
    if scenario == "reject_capped_drop_tighter":
        return {
            **base,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-CAPPED",
            "selected_player": f"{player}-OTHER",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_2",
        }
    if scenario == "reject_capped_tier_changed":
        return {
            **base,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-CAPPED",
            "selected_player": f"{player}-OTHER",
            "safer_rung_tier": "TIER_2",
            "selected_rung_tier": "TIER_1",
        }
    if scenario == "reject_protected_picks_disabled":
        return {**base, "protected_picks_enabled": False}
    raise ValueError(f"unknown reject scenario {scenario!r}")


def _generate_sport_cases_impl(sport: str, *, seed: int, window: tuple[str, str]) -> tuple[GuardCase, ...]:
    canonical = validate_sport(sport)
    dates = _date_pool(window[0], window[1])
    rng = random.Random(seed)
    sport_index = CORE_SPORTS.index(canonical)
    scenarios = list(PASS_SCENARIOS)
    for offset in range(4):
        scenarios.append(REJECT_SCENARIOS[(sport_index * 4 + offset) % len(REJECT_SCENARIOS)])
    cases: list[GuardCase] = []
    for index, scenario in enumerate(scenarios, start=1):
        date = validate_date(rng.choice(dates))
        player = f"SYN-P-{canonical}-{index:03d}"
        if scenario in PASS_SCENARIOS:
            payload = _pass_case(canonical, date, player, scenario)
        else:
            payload = _reject_case(canonical, date, player, scenario)
        cases.append(
            GuardCase(
                case_id=f"L57-{canonical}-{index:03d}",
                synthetic=SYNTHETIC_LABEL,
                **payload,
            )
        )
    return tuple(cases)


@lru_cache(maxsize=None)
def _default_cases(sport: str) -> tuple[GuardCase, ...]:
    canonical = validate_sport(sport)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical],
        window=SPORT_WINDOWS[canonical],
    )


def generate_sport_cases(
    sport: str,
    *,
    seed: int | None = None,
    window: tuple[str, str] | None = None,
) -> tuple[GuardCase, ...]:
    canonical = validate_sport(sport)
    if seed is None and window is None:
        return _default_cases(canonical)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical] if seed is None else seed,
        window=SPORT_WINDOWS[canonical] if window is None else window,
    )


def generate_all_cases() -> dict[str, tuple[GuardCase, ...]]:
    return {sport: generate_sport_cases(sport) for sport in CORE_SPORTS}


def analyze_cases(cases: Iterable[GuardCase]) -> dict:
    by_sport = {
        sport: {
            "sport": sport,
            "synthetic": SYNTHETIC_LABEL,
            "total": 0,
            PAPER_PASS: 0,
            PAPER_REJECT: 0,
        }
        for sport in CORE_SPORTS
    }
    overall = {
        "synthetic": SYNTHETIC_LABEL,
        "total": 0,
        PAPER_PASS: 0,
        PAPER_REJECT: 0,
    }
    reason_counts: dict[str, int] = {}
    for case in cases:
        result = classify_case(case)
        overall["total"] += 1
        overall[result["row_status"]] += 1
        if case.sport in by_sport:
            bucket = by_sport[case.sport]
            bucket["total"] += 1
            bucket[result["row_status"]] += 1
        for reason in result["reason_codes"]:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
    return {
        "by_sport": by_sport,
        "overall": overall,
        "reason_counts": dict(sorted(reason_counts.items())),
    }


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
        "date",
        "route",
        "stake",
        "side",
        "is_player_prop",
        "prot_tag",
        "fill_fair",
        "legs",
        "evaluated_in_dabble16_context",
        "protected_picks_enabled",
        "safer_rung_capped",
        "safer_rung_player",
        "selected_player",
        "safer_rung_tier",
        "selected_rung_tier",
        "scenario",
        "row_status",
        "rejection_reasons",
    ]


def case_rows(cases: Iterable[GuardCase]) -> list[dict]:
    rows: list[dict] = []
    for case in cases:
        result = classify_case(case)
        rows.append({
            "case_id": case.case_id,
            "sport": case.sport,
            "synthetic": case.synthetic,
            "date": _cell(case.date),
            "route": _cell(case.route),
            "stake": _cell(case.stake),
            "side": _cell(case.side),
            "is_player_prop": _cell(case.is_player_prop),
            "prot_tag": _cell(case.prot_tag),
            "fill_fair": _cell(case.fill_fair),
            "legs": _cell(case.legs),
            "evaluated_in_dabble16_context": _cell(case.evaluated_in_dabble16_context),
            "protected_picks_enabled": _cell(case.protected_picks_enabled),
            "safer_rung_capped": _cell(case.safer_rung_capped),
            "safer_rung_player": _cell(case.safer_rung_player),
            "selected_player": _cell(case.selected_player),
            "safer_rung_tier": _cell(case.safer_rung_tier),
            "selected_rung_tier": _cell(case.selected_rung_tier),
            "scenario": case.scenario,
            "row_status": result["row_status"],
            "rejection_reasons": result["rejection_reasons"],
        })
    return rows


def write_cases_csv(path: Path, cases: Iterable[GuardCase]) -> None:
    rows = case_rows(cases)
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
    lines.append("# Lane 57 — Synthetic placement-path guard regression")
    lines.append("")
    lines.append(
        "**All cases and every metric in this report are SYNTHETIC.** Research only. "
        "No bets, no live database access, and no real out-of-sample edge is claimed. "
        "This synthetic guard regression cannot establish a real out-of-sample edge. "
        "Nothing goes live without Blaine's approval."
    )
    lines.append("")
    lines.append("## Live placement path check")
    lines.append("")
    lines.append(
        "**No live placement path exists.** `placement_guard_regression.py` is "
        "paper-only (`PLACEMENT_MODE = \"PAPER_ONLY\"`, `LIVE_PLACEMENT_PATH = False`), "
        "has no network, database, subprocess, or order-placement calls, and returns "
        "only PAPER_PASS or PAPER_REJECT labels. No stake is sent anywhere."
    )
    lines.append("")
    lines.append("## Guards enforced")
    lines.append("")
    lines.append(
        "- Stakes are positive finite numeric dollars only. NaN, inf, zero, negative, "
        "bool, missing, and non-numeric stakes are rejected."
    )
    lines.append(
        "- Side must be exactly uppercase `YES` or `NO`. Lowercase, missing, mixed-case, "
        "whitespace-padded, and invalid sides are rejected. Every valid YES player prop "
        "requires the exact tag `*PROT`."
    )
    lines.append(
        "- Fill/fair must be present, valid, finite, and at least 0.60; 0.60 inclusive "
        "passes and anything below 0.60 is rejected."
    )
    lines.append(
        "- Dabble slips must be exactly 16 legs. Kalshi routes over 16 legs are rejected "
        "when evaluated in the Dabble-16 context. Kalshi routes require Protected Picks "
        "enabled."
    )
    lines.append(
        "- If a safer ceiling rung is at its exposure cap, the candidate must switch to a "
        "different player at the same ladder tier. Same-player selection and dropping to a "
        "tighter rung (`TIER_1` -> `TIER_2`/`TIER_3`) are rejected."
    )
    lines.append(
        "- Core six sports only, analyzed separately with no pooling: NBA, NFL, NHL, "
        "NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected. Synthetic dates stay "
        "on/before 2026-12-26 and outside the 2026-12-28..2027-02-25 holdout window."
    )
    lines.append(
        "- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble "
        "slips are actually constructed or submitted; *PROT marking, Protected Picks, "
        "16-leg Dabble slips, dollar stakes, and ceiling-rung switching are checked as "
        "synthetic guard logic only."
    )
    lines.append("")
    lines.append("## Counts overall and by sport (synthetic)")
    lines.append("")
    lines.append("| Scope | Total cases | PAPER_PASS | PAPER_REJECT | Pass rate |")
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
    lines.append("")
    lines.append(
        "Every sport includes valid controls: Kalshi YES player prop with exact `*PROT` "
        "at the 0.60 inclusive boundary, Kalshi NO prop without `*PROT`, a valid 16-leg "
        "Dabble slip, and a capped safer-rung switch to a different player at the same "
        "ladder tier."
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
        "`guard_cases.csv` records every synthetic case with its inputs, row status, and "
        "rejection reasons. `placement_guard_regression.py` never places a bet or calls a "
        "network or database. This is a spreadsheet-style synthetic regression of guard "
        "logic only; it cannot establish a real out-of-sample edge and requires Blaine's "
        "approval before any live change."
    )
    lines.append("")
    return "\n".join(lines)


def write_report(path: Path, analysis: dict) -> None:
    path.write_text(build_report(analysis), encoding="utf-8", newline="\n")


def run(output_dir: Path) -> dict:
    cases_by_sport = generate_all_cases()
    all_cases = [case for sport in CORE_SPORTS for case in cases_by_sport[sport]]
    analysis = analyze_cases(all_cases)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_cases_csv(output_dir / "guard_cases.csv", all_cases)
    write_report(output_dir / "REPORT.md", analysis)
    return analysis


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 57 synthetic placement-path guard regression"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for REPORT.md and guard_cases.csv",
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
    print("No live placement path exists (paper-only checker).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
