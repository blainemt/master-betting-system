#!/usr/bin/env python3
"""Independent synthetic audit of Lane 78 side-first alt-line direction logic.

PAPER ONLY. No order path, no network, no database access, no Lane 78 imports.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
PROT_TAG = "*PROT"
YES = "YES"
NO = "NO"
LEAN_OVER = "OVER"
LEAN_UNDER = "UNDER"
MODEL_FLOOR = 0.85
DABBLE_LEGS = 16
MAX_DATE = date(2026, 12, 26)
PASS = "PAPER_PASS"
REJECT = "PAPER_REJECT"
LIVE_PLACEMENT_PATH_EXISTS = False
PAPER_ONLY = True

DATES = {
    "NBA": "2026-09-25",
    "NFL": "2026-10-09",
    "NHL": "2026-10-23",
    "NCAAB": "2026-11-06",
    "NCAAF": "2026-11-24",
    "MLB": "2026-12-18",
}

CSV_FIELDS = [
    "case_id",
    "sport",
    "product",
    "synthetic_date",
    "leg_count",
    "scope",
    "stake_dollars",
    "outcome",
    "reason_code",
    "requested_player",
    "placed_player",
    "live_placement",
    "synthetic",
    "description",
]

BAD_STATUSES = ("Out", "Doubtful", "Questionable", "GTD", "DTD")


def shown(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def stake_problem(value: Any) -> str | None:
    if isinstance(value, bool):
        return "REJECT_BOOL_STAKE"
    if not isinstance(value, (int, float)):
        return "REJECT_NON_NUMERIC_STAKE"
    if isinstance(value, float) and not math.isfinite(value):
        return "REJECT_NONFINITE_STAKE"
    if value <= 0:
        return "REJECT_NONPOSITIVE_STAKE"
    return None


def date_problem(value: Any) -> str | None:
    if not isinstance(value, str):
        return "REJECT_INVALID_DATE"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return "REJECT_INVALID_DATE"
    if parsed > MAX_DATE:
        return "REJECT_DATE_ON_OR_AFTER_2026_12_27"
    return None


def resolve_cap(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    safer = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("rung_type") == "safer_ceiling"
    ]
    current = next((row for row in safer if row.get("player") == player), None)
    if current is None:
        return {"kind": "UNKNOWN"}

    def capped(row: dict[str, Any]) -> bool:
        return row["exposure"] >= row["cap"]

    if not capped(current):
        return {"kind": "KEEP", "player": player}
    alt = next(
        (row for row in safer if row.get("player") != player and not capped(row)),
        None,
    )
    if alt is None:
        return {"kind": "NO_ALT"}
    return {"kind": "SWAP", "player": alt["player"]}


def leg_problem(leg: dict[str, Any]) -> str | None:
    lean = leg.get("lean")
    if lean not in (LEAN_OVER, LEAN_UNDER):
        return "REJECT_INVALID_LEAN"

    main_line = leg.get("main_line")
    alt_line = leg.get("alt_line")
    if (
        isinstance(main_line, bool)
        or isinstance(alt_line, bool)
        or not isinstance(main_line, (int, float))
        or not isinstance(alt_line, (int, float))
        or not math.isfinite(float(main_line))
        or not math.isfinite(float(alt_line))
    ):
        return "REJECT_INVALID_LINE"

    side = leg.get("side")
    if side not in (YES, NO):
        return "REJECT_INVALID_SIDE"
    expected_side = YES if lean == LEAN_OVER else NO
    if side != expected_side:
        return "REJECT_AGAINST_LEAN"
    if lean == LEAN_OVER and not (alt_line < main_line):
        return "REJECT_ALT_LINE_DIRECTION"
    if lean == LEAN_UNDER and not (alt_line > main_line):
        return "REJECT_ALT_LINE_DIRECTION"

    model_p = leg.get("model_p")
    if model_p is None:
        return "REJECT_MISSING_MODEL_P"
    if isinstance(model_p, bool) or not isinstance(model_p, (int, float)):
        return "REJECT_INVALID_MODEL_P"
    if not math.isfinite(float(model_p)):
        return "REJECT_INVALID_MODEL_P"
    if model_p < MODEL_FLOOR:
        return "REJECT_MODEL_P_BELOW_0_85"
    side_ask = leg.get("side_ask")
    if isinstance(side_ask, bool) or not isinstance(side_ask, (int, float)):
        return "REJECT_INVALID_SIDE_ASK"
    if not math.isfinite(float(side_ask)):
        return "REJECT_INVALID_SIDE_ASK"
    if model_p < side_ask:
        return "REJECT_MODEL_P_BELOW_SIDE_ASK"

    market_type = leg.get("market_type")
    if market_type not in ("player_prop", "team_market"):
        return "REJECT_INVALID_MARKET"
    if market_type == "player_prop":
        status = leg.get("status", "Active")
        if status in BAD_STATUSES:
            return f"REJECT_PLAYER_STATUS_{str(status).upper()}"
        if leg.get("just_traded") is True:
            return "REJECT_JUST_TRADED"
        if leg.get("minutes_restricted") is True:
            return "REJECT_MINUTES_RESTRICTED"
        if leg.get("blowout_bench_risk") is True:
            return "REJECT_BLOWOUT_BENCH_RISK"
        minutes = leg.get("projected_minutes")
        starter = leg.get("starter_equivalent") is True
        if isinstance(minutes, bool) or not isinstance(minutes, (int, float)):
            return "REJECT_INVALID_PROJECTED_MINUTES"
        if minutes < 25 and not starter:
            return "REJECT_MINUTES_BELOW_25"
        if side == YES:
            tag = leg.get("tag")
            if tag is None:
                return "REJECT_MISSING_PROT_TAG"
            if tag != PROT_TAG:
                return "REJECT_INVALID_PROT_TAG"
    return None


def evaluate_case(
    case_id: str,
    ticket: Any,
    description: str = "",
    scope: str = "sport",
) -> dict[str, Any]:
    row: dict[str, Any] = {key: None for key in CSV_FIELDS}
    if isinstance(ticket, dict):
        legs = ticket.get("legs")
        row.update(
            {
                "sport": str(ticket.get("sport", "")),
                "product": str(ticket.get("product", "")),
                "synthetic_date": str(ticket.get("synthetic_date", "")),
                "leg_count": len(legs) if isinstance(legs, list) else 0,
                "stake_dollars": shown(ticket.get("stake")),
            }
        )
    else:
        row.update(
            {
                "sport": "",
                "product": "",
                "synthetic_date": "",
                "leg_count": 0,
                "stake_dollars": "",
            }
        )
    row.update(
        {
            "case_id": case_id,
            "scope": scope,
            "outcome": REJECT,
            "reason_code": "",
            "requested_player": "",
            "placed_player": "",
            "live_placement": False,
            "synthetic": True,
            "description": description,
        }
    )

    def reject(code: str, asked: str = "", placed: str = "") -> dict[str, Any]:
        row["outcome"] = REJECT
        row["reason_code"] = code
        row["requested_player"] = asked
        row["placed_player"] = placed
        return row

    if not isinstance(ticket, dict):
        return reject("REJECT_INVALID_CANDIDATE")
    legs = ticket.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE")

    err = stake_problem(ticket.get("stake"))
    if err:
        return reject(err)

    if ticket.get("sport") not in CORE:
        return reject("REJECT_UNSUPPORTED_SPORT")
    err = date_problem(ticket.get("synthetic_date"))
    if err:
        return reject(err)

    product = ticket.get("product")
    if product not in ("KALSHI_COMBO", "DABBLE_SLIP"):
        return reject("REJECT_UNKNOWN_PRODUCT")
    if product == "KALSHI_COMBO" and ticket.get("protected_picks_enabled") is not True:
        return reject("REJECT_PROTECTED_PICKS_DISABLED")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_LEGS:
        return reject("REJECT_DABBLE_LEG_COUNT")

    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        err = leg_problem(leg)
        if err:
            return reject(err)

    ladder = ticket.get("ladder", [])
    if ladder is None:
        ladder = []
    if not isinstance(ladder, list):
        return reject("REJECT_INVALID_CANDIDATE")
    asked: list[str] = []
    placed: list[str] = []
    swapped = False
    for leg in legs:
        player = leg.get("player")
        tier = leg.get("tier")
        if player is None or tier is None or not ladder:
            continue
        asked.append(str(player))
        result = resolve_cap(ladder, str(player), tier)
        if result["kind"] == "NO_ALT":
            return reject("REJECT_NO_SAME_TIER_ALTERNATIVE", asked=str(player))
        if result["kind"] == "UNKNOWN":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", asked=str(player))
        if result["kind"] == "SWAP":
            swapped = True
            placed.append(str(result["player"]))
        else:
            placed.append(str(player))

    row["outcome"] = PASS
    row["reason_code"] = "OK_SAME_TIER_SWAP" if swapped else "OK"
    row["requested_player"] = ";".join(asked)
    row["placed_player"] = ";".join(placed)
    row["stake_dollars"] = float(ticket["stake"])
    return row


def make_leg(
    sport: str,
    i: int = 0,
    *,
    side: str = YES,
    lean: str = LEAN_OVER,
    main_line: float = 220.5,
    alt_line: float = 214.5,
    market_type: str = "player_prop",
    model_p: Any = 0.91,
    side_ask: float = 0.88,
    tag: Any = PROT_TAG,
    projected_minutes: Any = 30,
    starter_equivalent: bool = False,
    minutes_restricted: bool = False,
    blowout_bench_risk: bool = False,
    status: str = "Active",
    just_traded: bool = False,
    **extra: Any,
) -> dict[str, Any]:
    leg = {
        "player": f"Synthetic {sport} Player {i + 1:02d}",
        "market_type": market_type,
        "lean": lean,
        "main_line": main_line,
        "alt_line": alt_line,
        "side": side,
        "model_p": model_p,
        "side_ask": side_ask,
        "tag": tag,
        "projected_minutes": projected_minutes,
        "starter_equivalent": starter_equivalent,
        "minutes_restricted": minutes_restricted,
        "blowout_bench_risk": blowout_bench_risk,
        "status": status,
        "just_traded": just_traded,
    }
    leg.update(extra)
    return leg


def kalshi(
    sport: str,
    legs_list: list[dict[str, Any]],
    *,
    protected: Any = True,
    stake: Any = 25.0,
    date_text: str | None = None,
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": "KALSHI_COMBO",
        "synthetic_date": date_text or DATES[sport],
        "stake": stake,
        "protected_picks_enabled": protected,
        "legs": legs_list,
    }


def dabble(sport: str, count: int) -> dict[str, Any]:
    legs = [
        make_leg(sport, i, side=YES, tag=PROT_TAG)
        for i in range(count)
    ]
    return {
        "sport": sport,
        "product": "DABBLE_SLIP",
        "synthetic_date": DATES[sport],
        "stake": 20.0,
        "protected_picks_enabled": False,
        "legs": legs,
    }


def ladder_with_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Synthetic {sport} Capped"
    alt = f"Synthetic {sport} Alt"
    ladder = [
        {
            "tier": "T2",
            "player": asked,
            "rung_type": "safer_ceiling",
            "exposure": 240,
            "cap": 240,
        },
        {
            "tier": "T2",
            "player": asked,
            "rung_type": "tighter_rung",
            "exposure": 0,
            "cap": 240,
        },
        {
            "tier": "T2",
            "player": alt,
            "rung_type": "safer_ceiling",
            "exposure": 30,
            "cap": 240,
        },
    ]
    return ladder, asked, alt


def ladder_no_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Synthetic {sport} Capped"
    ladder = [
        {
            "tier": "T2",
            "player": asked,
            "rung_type": "safer_ceiling",
            "exposure": 240,
            "cap": 240,
        },
        {
            "tier": "T2",
            "player": asked,
            "rung_type": "tighter_rung",
            "exposure": 0,
            "cap": 240,
        },
        {
            "tier": "T2",
            "player": f"Synthetic {sport} Other Capped",
            "rung_type": "safer_ceiling",
            "exposure": 240,
            "cap": 240,
        },
        {
            "tier": "T1",
            "player": f"Synthetic {sport} Tighter Tier",
            "rung_type": "safer_ceiling",
            "exposure": 0,
            "cap": 240,
        },
    ]
    return ladder, asked


STAKE_BAD = {
    "NBA": [("missing stake", None), ("negative stake", -1.0), ("bool stake", False)],
    "NFL": [("NaN stake", float("nan")), ("numeric string stake", "25"), ("bool stake", True)],
    "NHL": [("infinite stake", float("inf")), ("negative stake", -25), ("currency string stake", "$25")],
    "NCAAB": [("negative-infinite stake", float("-inf")), ("zero stake", 0), ("numeric string stake", "10")],
    "NCAAF": [("zero stake", 0.0), ("bool stake", True), ("numeric string stake", "25.0")],
    "MLB": [("numeric string stake", "5"), ("negative stake", -0.01), ("bool stake", False)],
}


def build_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    for sport in CORE:
        base_over = make_leg(
            sport, 0, side=YES, lean=LEAN_OVER, main_line=220.5, alt_line=214.5,
            model_p=0.91, side_ask=0.88, tag=PROT_TAG, projected_minutes=30,
        )
        base_under = make_leg(
            sport, 0, side=NO, lean=LEAN_UNDER, main_line=220.5, alt_line=226.5,
            model_p=0.92, side_ask=0.89, tag=None, projected_minutes=22,
            starter_equivalent=True,
        )

        # Three valid PAPER_PASS cases per sport.
        specs.append(
            {
                "case_id": f"pass_over_yes_lower_{sport}",
                "ticket": kalshi(sport, [base_over]),
                "description": f"Synthetic OVER lean -> YES lower alt, secure role, exact *PROT for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"pass_under_no_higher_{sport}",
                "ticket": kalshi(sport, [base_under]),
                "description": f"Synthetic UNDER lean -> NO higher alt, starter-equivalent secure role for {sport}",
            }
        )
        non_player = make_leg(
            sport, 0, side=YES, lean=LEAN_OVER, main_line=220.5, alt_line=214.5,
            market_type="team_market", model_p=0.90, side_ask=0.88, tag=None,
        )
        specs.append(
            {
                "case_id": f"pass_nonplayer_alt_{sport}",
                "ticket": kalshi(sport, [non_player]),
                "description": f"Synthetic valid YES non-player alt without *PROT or role fields for {sport}",
            }
        )

        # 1-2: high-probability alts against the model lean.
        against_over = make_leg(
            sport, 0, side=NO, lean=LEAN_OVER, main_line=220.5, alt_line=226.5,
            model_p=0.96, side_ask=0.90, tag=None,
        )
        against_under = make_leg(
            sport, 0, side=YES, lean=LEAN_UNDER, main_line=220.5, alt_line=214.5,
            model_p=0.96, side_ask=0.90, tag=PROT_TAG,
        )
        specs.append(
            {
                "case_id": f"reject_against_lean_over_{sport}",
                "ticket": kalshi(sport, [against_over]),
                "description": f"Synthetic high-prob NO higher alt against OVER lean rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"reject_against_lean_under_{sport}",
                "ticket": kalshi(sport, [against_under]),
                "description": f"Synthetic high-prob YES lower alt against UNDER lean rejected for {sport}",
            }
        )

        # 3-4: same side but wrong line direction.
        specs.append(
            {
                "case_id": f"reject_line_direction_over_{sport}",
                "ticket": kalshi(
                    sport,
                    [make_leg(sport, 0, side=YES, lean=LEAN_OVER, main_line=220.5, alt_line=226.5)],
                ),
                "description": f"Synthetic OVER YES alt on higher line rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"reject_line_direction_under_{sport}",
                "ticket": kalshi(
                    sport,
                    [make_leg(sport, 0, side=NO, lean=LEAN_UNDER, main_line=220.5, alt_line=214.5, tag=None)],
                ),
                "description": f"Synthetic UNDER NO alt on lower line rejected for {sport}",
            }
        )

        # 5-8: model_p guards.
        for suffix, desc, overrides, code in (
            ("missing", "missing model_p", {"model_p": None}, "REJECT_MISSING_MODEL_P"),
            ("below_floor", "model_p 0.84 below 0.85", {"model_p": 0.84, "side_ask": 0.80}, "REJECT_MODEL_P_BELOW_0_85"),
            ("below_ask", "model_p 0.88 below ask 0.90", {"model_p": 0.88, "side_ask": 0.90}, "REJECT_MODEL_P_BELOW_SIDE_ASK"),
            ("invalid", "bool model_p", {"model_p": True}, "REJECT_INVALID_MODEL_P"),
        ):
            leg = make_leg(sport, 0, **overrides)
            specs.append(
                {
                    "case_id": f"reject_model_p_{suffix}_{sport}",
                    "ticket": kalshi(sport, [leg]),
                    "description": f"Synthetic {desc} rejected for {sport}",
                    "expected_code": code,
                }
            )

        # 9-17: secure role and availability guards.
        role_cases = [
            ("minutes_below_25", "projected minutes 24", {"projected_minutes": 24}, "REJECT_MINUTES_BELOW_25"),
            ("minutes_restricted", "minutes restriction", {"minutes_restricted": True}, "REJECT_MINUTES_RESTRICTED"),
            ("blowout_risk", "high blowout-bench risk", {"blowout_bench_risk": True}, "REJECT_BLOWOUT_BENCH_RISK"),
            ("status_out", "status Out", {"status": "Out"}, "REJECT_PLAYER_STATUS_OUT"),
            ("status_doubtful", "status Doubtful", {"status": "Doubtful"}, "REJECT_PLAYER_STATUS_DOUBTFUL"),
            ("status_questionable", "status Questionable", {"status": "Questionable"}, "REJECT_PLAYER_STATUS_QUESTIONABLE"),
            ("status_gtd", "status GTD", {"status": "GTD"}, "REJECT_PLAYER_STATUS_GTD"),
            ("status_dtd", "status DTD", {"status": "DTD"}, "REJECT_PLAYER_STATUS_DTD"),
            ("just_traded", "just-traded player", {"just_traded": True}, "REJECT_JUST_TRADED"),
        ]
        for suffix, desc, overrides, code in role_cases:
            leg = make_leg(sport, 0, **overrides)
            specs.append(
                {
                    "case_id": f"reject_{suffix}_{sport}",
                    "ticket": kalshi(sport, [leg]),
                    "description": f"Synthetic {desc} rejected for {sport}",
                    "expected_code": code,
                }
            )

        # 18-20: exact *PROT tag guards.
        for suffix, desc, tag, code in (
            ("missing", "missing *PROT", None, "REJECT_MISSING_PROT_TAG"),
            ("lowercase", "lowercase *prot", "*prot", "REJECT_INVALID_PROT_TAG"),
            ("extra", "extra-character *PROTX", "*PROTX", "REJECT_INVALID_PROT_TAG"),
        ):
            leg = make_leg(sport, 0, tag=tag)
            specs.append(
                {
                    "case_id": f"reject_tag_{suffix}_{sport}",
                    "ticket": kalshi(sport, [leg]),
                    "description": f"Synthetic YES player prop with {desc} rejected for {sport}",
                    "expected_code": code,
                }
            )

        # 21-23: stake guards.
        for idx, (desc, bad_stake) in enumerate(STAKE_BAD[sport], start=1):
            specs.append(
                {
                    "case_id": f"reject_stake_{idx}_{sport}",
                    "ticket": kalshi(sport, [make_leg(sport, 0)], stake=bad_stake),
                    "description": f"Synthetic {desc} rejected before side-first checks for {sport}",
                }
            )

        # 24-27: ticket/product/date guards.
        specs.append(
            {
                "case_id": f"reject_protected_disabled_{sport}",
                "ticket": kalshi(sport, [make_leg(sport, 0)], protected=False),
                "description": f"Synthetic Kalshi route with Protected Picks disabled rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"reject_dabble15_{sport}",
                "ticket": dabble(sport, 15),
                "description": f"Synthetic 15-leg Dabble slip rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"reject_dabble17_{sport}",
                "ticket": dabble(sport, 17),
                "description": f"Synthetic 17-leg Dabble slip rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"reject_date_dec27_{sport}",
                "ticket": kalshi(
                    sport, [make_leg(sport, 0)], date_text="2026-12-27"
                ),
                "description": f"Synthetic date 2026-12-27 rejected for {sport}",
            }
        )

    for non_core in ("soccer", "tennis", "UFC"):
        specs.append(
            {
                "case_id": f"reject_non_core_{non_core}",
                "ticket": kalshi(
                    non_core,
                    [make_leg("NBA", 0)],
                    date_text="2026-12-01",
                ),
                "description": f"Synthetic non-core sport {non_core} rejected",
            }
        )
    for spec in specs:
        if spec["case_id"].startswith("reject_non_core_"):
            spec["scope"] = "global"
    return specs


def run_cases() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in build_specs():
        rows.append(
            evaluate_case(
                spec["case_id"],
                copy.deepcopy(spec["ticket"]),
                spec["description"],
                spec.get("scope", "sport"),
            )
        )
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_sport: dict[str, dict[str, int]] = {}
    for sport in CORE:
        selected = [
            r for r in rows if r["scope"] == "sport" and r["sport"] == sport
        ]
        by_sport[sport] = {
            "pass": sum(1 for r in selected if r["outcome"] == PASS),
            "reject": sum(1 for r in selected if r["outcome"] == REJECT),
            "total": len(selected),
        }
    return {
        "label": "SYNTHETIC PAPER ONLY",
        "by_sport": by_sport,
        "global_guards": {
            "reject": sum(
                1
                for r in rows
                if r["scope"] == "global" and r["outcome"] == REJECT
            ),
            "total": sum(1 for r in rows if r["scope"] == "global"),
        },
        "overall": {
            "pass": sum(1 for r in rows if r["outcome"] == PASS),
            "reject": sum(1 for r in rows if r["outcome"] == REJECT),
            "total": len(rows),
        },
        "against_lean_cases": sum(
            1 for r in rows if "against_lean" in r["case_id"]
        ),
        "against_lean_rejected": sum(
            1
            for r in rows
            if "against_lean" in r["case_id"] and r["outcome"] == REJECT
        ),
        "all_paper_only": all(
            r["outcome"] in (PASS, REJECT) and r["live_placement"] is False
            for r in rows
        ),
        "live_placement_path_exists": LIVE_PLACEMENT_PATH_EXISTS,
    }


def write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_FIELDS})


def main() -> None:
    rows = run_cases()
    out_path = Path(__file__).resolve().with_name("side_first_cases.csv")
    write_csv(out_path, rows)
    s = summarize(rows)
    print("SYNTHETIC PAPER-ONLY audit of Lane 78 side-first alt-line direction")
    print("sport  pass  reject  total")
    for sport in CORE:
        x = s["by_sport"][sport]
        print(f"{sport:<6} {x['pass']:>4}  {x['reject']:>6}  {x['total']:>5}")
    o = s["overall"]
    print(f"OVERALL {o['pass']:>3}  {o['reject']:>6}  {o['total']:>5}")
    print(f"global_guard_rejects={s['global_guards']['reject']}")
    print(f"against_lean={s['against_lean_rejected']}/{s['against_lean_cases']} rejected")
    print(f"all_paper_only={s['all_paper_only']} live_path={s['live_placement_path_exists']}")
    print(f"wrote {out_path} rows={len(rows)}")


if __name__ == "__main__":
    main()
