#!/usr/bin/env python3
"""Standalone synthetic Protected Picks and *PROT eligibility check (Lane 69).

PAPER ONLY. Never places orders, never calls a network, never touches a database.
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
DABBLE_LEGS = 16
DATE_CAP = date(2026, 12, 26)
PAPER_PASS = "PAPER_PASS"
PAPER_REJECT = "PAPER_REJECT"
LIVE_PLACEMENT_PATH_EXISTS = False
PAPER_ONLY = True

SPORT_DATES = {
    "NBA": "2026-10-05",
    "NFL": "2026-10-19",
    "NHL": "2026-11-02",
    "NCAAB": "2026-11-16",
    "NCAAF": "2026-12-01",
    "MLB": "2026-12-26",
}

CSV_FIELDS = [
    "case_id",
    "sport",
    "product",
    "synthetic_date",
    "leg_count",
    "scope",
    "stake_dollars",
    "protected_picks_enabled",
    "outcome",
    "reason_code",
    "requested_player",
    "placed_player",
    "live_placement",
    "synthetic",
    "description",
]


def shown(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def stake_error(value: Any) -> str | None:
    if isinstance(value, bool):
        return "REJECT_BOOL_STAKE"
    if not isinstance(value, (int, float)):
        return "REJECT_NON_NUMERIC_STAKE"
    if isinstance(value, float) and not math.isfinite(value):
        return "REJECT_NONFINITE_STAKE"
    if value <= 0:
        return "REJECT_NONPOSITIVE_STAKE"
    return None


def date_error(value: Any) -> str | None:
    if not isinstance(value, str):
        return "REJECT_INVALID_DATE"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return "REJECT_INVALID_DATE"
    if parsed > DATE_CAP:
        return "REJECT_DATE_ON_OR_AFTER_2026_12_27"
    return None


def tag_error(leg: dict[str, Any]) -> str | None:
    side = leg.get("side")
    if side not in (YES, NO):
        return "REJECT_INVALID_SIDE"
    market = leg.get("market_type")
    if market not in ("player_prop", "team_market"):
        return "REJECT_INVALID_MARKET"
    if side == YES and market == "player_prop":
        tag = leg.get("tag")
        if tag is None:
            return "REJECT_MISSING_PROT_TAG"
        if tag != PROT_TAG:
            return "REJECT_INVALID_PROT_TAG"
    return None


def resolve_cap(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    safer = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("role") == "safer_ceiling"
    ]
    current = next((row for row in safer if row.get("player") == player), None)
    if current is None:
        return {"kind": "UNKNOWN"}

    def at_cap(row: dict[str, Any]) -> bool:
        return row["exposure"] >= row["cap"]

    if not at_cap(current):
        return {"kind": "KEEP", "player": player}
    alt = next(
        (row for row in safer if row.get("player") != player and not at_cap(row)),
        None,
    )
    if alt is None:
        return {"kind": "NO_ALT"}
    return {"kind": "SWAP", "player": alt["player"]}


def blank_row(
    case_id: str, ticket: Any, description: str, scope: str = "sport"
) -> dict[str, Any]:
    row: dict[str, Any] = {field: None for field in CSV_FIELDS}
    if isinstance(ticket, dict):
        legs = ticket.get("legs")
        row.update(
            {
                "sport": str(ticket.get("sport", "")),
                "product": str(ticket.get("product", "")),
                "synthetic_date": str(ticket.get("synthetic_date", "")),
                "leg_count": len(legs) if isinstance(legs, list) else 0,
                "stake_dollars": shown(ticket.get("stake")),
                "protected_picks_enabled": bool(
                    ticket.get("protected_picks_enabled", False)
                ),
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
                "protected_picks_enabled": False,
            }
        )
    row.update(
        {
            "case_id": case_id,
            "scope": scope,
            "outcome": PAPER_REJECT,
            "reason_code": "",
            "requested_player": "",
            "placed_player": "",
            "live_placement": False,
            "synthetic": True,
            "description": description,
        }
    )
    return row


def evaluate_case(
    case_id: str, ticket: Any, description: str = "", scope: str = "sport"
) -> dict[str, Any]:
    row = blank_row(case_id, ticket, description, scope)

    def reject(code: str, asked: str = "", placed: str = "") -> dict[str, Any]:
        row["outcome"] = PAPER_REJECT
        row["reason_code"] = code
        row["requested_player"] = asked
        row["placed_player"] = placed
        return row

    if not isinstance(ticket, dict):
        return reject("REJECT_INVALID_CANDIDATE")
    legs = ticket.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE")

    # Stake is checked before any later eligibility check.
    err = stake_error(ticket.get("stake"))
    if err:
        return reject(err)

    sport = ticket.get("sport")
    if sport not in CORE:
        return reject("REJECT_UNSUPPORTED_SPORT")
    err = date_error(ticket.get("synthetic_date"))
    if err:
        return reject(err)

    product = ticket.get("product")
    if product not in ("KALSHI_COMBO", "DABBLE_SLIP"):
        return reject("REJECT_UNKNOWN_PRODUCT")

    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        err = tag_error(leg)
        if err:
            return reject(err)

    if product == "KALSHI_COMBO" and ticket.get("protected_picks_enabled") is not True:
        return reject("REJECT_PROTECTED_PICKS_DISABLED")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_LEGS:
        return reject("REJECT_DABBLE_LEG_COUNT")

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

    row["outcome"] = PAPER_PASS
    row["reason_code"] = "OK_SAME_TIER_SWAP" if swapped else "OK"
    row["requested_player"] = ";".join(asked)
    row["placed_player"] = ";".join(placed)
    row["stake_dollars"] = float(ticket["stake"])
    return row


def make_leg(
    sport: str,
    index: int = 0,
    *,
    side: str = YES,
    market_type: str = "player_prop",
    tag: Any = PROT_TAG,
    **extra: Any,
) -> dict[str, Any]:
    leg = {
        "player": f"Synthetic {sport} Player {index + 1:02d}",
        "side": side,
        "market_type": market_type,
        "tag": tag,
    }
    leg.update(extra)
    return leg


def valid_legs(sport: str, count: int) -> list[dict[str, Any]]:
    return [
        make_leg(
            sport,
            i,
            side=NO if i % 4 == 0 else YES,
            market_type="player_prop",
            tag=None if i % 4 == 0 else PROT_TAG,
        )
        for i in range(count)
    ]


def kalshi_ticket(
    sport: str,
    *,
    legs_list: list[dict[str, Any]],
    protected: bool = True,
    stake: Any = 25.0,
    date_text: str | None = None,
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": "KALSHI_COMBO",
        "synthetic_date": date_text or SPORT_DATES[sport],
        "stake": stake,
        "protected_picks_enabled": protected,
        "legs": legs_list,
    }


def dabble_ticket(
    sport: str, count: int = 16, *, stake: Any = 20.0
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": "DABBLE_SLIP",
        "synthetic_date": SPORT_DATES[sport],
        "stake": stake,
        "protected_picks_enabled": False,
        "legs": valid_legs(sport, count),
    }


def ladder_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Synthetic {sport} Capped"
    alt = f"Synthetic {sport} Alternative"
    ladder = [
        {
            "tier": "L2",
            "player": asked,
            "role": "safer_ceiling",
            "exposure": 200,
            "cap": 200,
        },
        {
            "tier": "L2",
            "player": asked,
            "role": "tighter_rung",
            "exposure": 0,
            "cap": 200,
        },
        {
            "tier": "L2",
            "player": alt,
            "role": "safer_ceiling",
            "exposure": 40,
            "cap": 200,
        },
    ]
    return ladder, asked, alt


def ladder_no_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Synthetic {sport} Capped"
    ladder = [
        {
            "tier": "L2",
            "player": asked,
            "role": "safer_ceiling",
            "exposure": 200,
            "cap": 200,
        },
        {
            "tier": "L2",
            "player": asked,
            "role": "tighter_rung",
            "exposure": 0,
            "cap": 200,
        },
        {
            "tier": "L2",
            "player": f"Synthetic {sport} Other Capped",
            "role": "safer_ceiling",
            "exposure": 200,
            "cap": 200,
        },
        {
            "tier": "L1",
            "player": f"Synthetic {sport} Tighter Tier",
            "role": "safer_ceiling",
            "exposure": 0,
            "cap": 200,
        },
    ]
    return ladder, asked


STAKE_TRAPS = {
    "NBA": ("NaN stake", float("nan")),
    "NFL": ("infinite stake", float("inf")),
    "NHL": ("zero stake", 0),
    "NCAAB": ("negative stake", -5.0),
    "NCAAF": ("bool stake", True),
    "MLB": ("numeric string stake", "25"),
}
TAG_TRAPS = {
    "NBA": ("missing tag", None),
    "NFL": ("lowercase tag", "*prot"),
    "NHL": ("partial tag", "*PRO"),
    "NCAAB": ("extra-character tag", "*PROTX"),
    "NCAAF": ("missing-asterisk tag", "PROT"),
    "MLB": ("trailing-space tag", "*PROT "),
}


def build_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    for sport in CORE:
        specs.append(
            {
                "case_id": f"kalshi_yes_prot_player_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    legs_list=[make_leg(sport, 0, side=YES, tag=PROT_TAG)],
                ),
                "description": f"Synthetic Kalshi YES player prop with exact *PROT for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"kalshi_no_side_no_tag_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    legs_list=[
                        make_leg(sport, 0, side=NO, tag=None)
                    ],
                ),
                "description": f"Synthetic Kalshi NO player prop without *PROT allowed for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"kalshi_non_player_yes_no_tag_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    legs_list=[
                        make_leg(
                            sport,
                            0,
                            side=YES,
                            market_type="team_market",
                            tag=None,
                        )
                    ],
                ),
                "description": f"Synthetic Kalshi YES non-player market without *PROT allowed for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"kalshi_protected_disabled_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    protected=False,
                    legs_list=[make_leg(sport, 0, side=YES, tag=PROT_TAG)],
                ),
                "description": f"Synthetic Kalshi route with Protected Picks disabled rejected for {sport}",
            }
        )
        desc, bad_tag = TAG_TRAPS[sport]
        specs.append(
            {
                "case_id": f"kalshi_bad_tag_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    legs_list=[make_leg(sport, 0, side=YES, tag=bad_tag)],
                ),
                "description": f"Synthetic Kalshi YES player prop with {desc} rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"dabble_16_valid_{sport}",
                "ticket": dabble_ticket(sport, 16),
                "description": f"Synthetic valid 16-leg Dabble slip for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"dabble_15_reject_{sport}",
                "ticket": dabble_ticket(sport, 15),
                "description": f"Synthetic 15-leg Dabble slip rejected for {sport}",
            }
        )
        desc, stake_val = STAKE_TRAPS[sport]
        specs.append(
            {
                "case_id": f"invalid_stake_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    stake=stake_val,
                    legs_list=[make_leg(sport, 0, side=YES, tag=PROT_TAG)],
                ),
                "description": f"Synthetic {desc} rejected before eligibility checks for {sport}",
            }
        )
        ladder, asked, _ = ladder_alt(sport)
        t = kalshi_ticket(
            sport,
            legs_list=[
                make_leg(
                    sport,
                    0,
                    side=YES,
                    tag=PROT_TAG,
                    player=asked,
                    tier="L2",
                )
            ],
        )
        t["ladder"] = ladder
        specs.append(
            {
                "case_id": f"capped_swap_{sport}",
                "ticket": t,
                "description": f"Synthetic capped {sport} player swaps to different same-tier player, never tighter rung",
            }
        )

    # Global guards: invalid dates, non-core sports, no same-tier alternative.
    specs.append(
        {
            "case_id": "date_reject_2026_12_27",
            "ticket": kalshi_ticket(
                "NBA",
                date_text="2026-12-27",
                legs_list=[make_leg("NBA", 0, side=YES, tag=PROT_TAG)],
            ),
            "description": "Synthetic date 2026-12-27 rejected",
        }
    )
    specs.append(
        {
            "case_id": "date_reject_holdout_2026_12_28",
            "ticket": kalshi_ticket(
                "NBA",
                date_text="2026-12-28",
                legs_list=[make_leg("NBA", 0, side=YES, tag=PROT_TAG)],
            ),
            "description": "Synthetic holdout date 2026-12-28 rejected",
        }
    )
    for non_core in ("soccer", "tennis", "UFC"):
        specs.append(
            {
                "case_id": f"non_core_{non_core}",
                "ticket": kalshi_ticket(
                    non_core,
                    date_text="2026-12-01",
                    legs_list=[make_leg("NBA", 0, side=YES, tag=PROT_TAG)],
                ),
                "description": f"Synthetic non-core sport {non_core} rejected",
            }
        )
    ladder2, asked2 = ladder_no_alt("NBA")
    t = kalshi_ticket(
        "NBA",
        legs_list=[
            make_leg(
                "NBA",
                0,
                side=YES,
                tag=PROT_TAG,
                player=asked2,
                tier="L2",
            )
        ],
    )
    t["ladder"] = ladder2
    specs.append(
        {
            "case_id": "capped_no_alt_NBA",
            "ticket": t,
            "description": "Synthetic capped NBA player with no same-tier alternative rejects, never tighter rung",
        }
    )
    for spec in specs:
        if spec["case_id"].startswith(("date_reject_", "non_core_", "capped_no_alt_")):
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
            "pass": sum(1 for r in selected if r["outcome"] == PAPER_PASS),
            "reject": sum(1 for r in selected if r["outcome"] == PAPER_REJECT),
            "total": len(selected),
        }
    overall = {
        "pass": sum(1 for r in rows if r["outcome"] == PAPER_PASS),
        "reject": sum(1 for r in rows if r["outcome"] == PAPER_REJECT),
        "total": len(rows),
    }
    return {
        "label": "SYNTHETIC PAPER ONLY",
        "by_sport": by_sport,
        "global_guards": {
            "reject": sum(
                1
                for r in rows
                if r["scope"] == "global" and r["outcome"] == PAPER_REJECT
            ),
            "total": sum(1 for r in rows if r["scope"] == "global"),
        },
        "overall": overall,
        "all_paper_only": all(
            r["outcome"] in (PAPER_PASS, PAPER_REJECT)
            and r["live_placement"] is False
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
    out_path = Path(__file__).resolve().with_name("eligibility_cases.csv")
    write_csv(out_path, rows)
    summary = summarize(rows)
    print("SYNTHETIC PAPER-ONLY Protected Picks / *PROT eligibility check")
    print("sport  pass  reject  total")
    for sport in CORE:
        x = summary["by_sport"][sport]
        print(f"{sport:<6} {x['pass']:>4}  {x['reject']:>6}  {x['total']:>5}")
    o = summary["overall"]
    print(f"OVERALL {o['pass']:>3}  {o['reject']:>6}  {o['total']:>5}")
    print(f"global_guard_rejects={summary['global_guards']['reject']}")
    print(f"all_paper_only={summary['all_paper_only']} live_path={summary['live_placement_path_exists']}")
    print(f"wrote {out_path} rows={len(rows)}")


if __name__ == "__main__":
    main()
