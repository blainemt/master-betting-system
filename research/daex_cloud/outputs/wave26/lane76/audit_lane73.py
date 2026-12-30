#!/usr/bin/env python3
"""Independent synthetic audit of Lane 73 Protected Picks and *PROT eligibility.

PAPER ONLY. No order path, no network, no database access, no Lane 73 imports.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
EXACT_TAG = "*PROT"
YES = "YES"
NO = "NO"
DABBLE_REQUIRED = 16
MAX_DATE = date(2026, 12, 26)
PASS = "PAPER_PASS"
REJECT = "PAPER_REJECT"
LIVE_PLACEMENT_PATH_EXISTS = False
PAPER_ONLY = True

DATES = {
    "NBA": "2026-10-01",
    "NFL": "2026-10-13",
    "NHL": "2026-10-27",
    "NCAAB": "2026-11-09",
    "NCAAF": "2026-11-29",
    "MLB": "2026-12-22",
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


def text_value(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def stake_issue(value: Any) -> str | None:
    if isinstance(value, bool):
        return "REJECT_BOOL_STAKE"
    if not isinstance(value, (int, float)):
        return "REJECT_NON_NUMERIC_STAKE"
    if isinstance(value, float) and not math.isfinite(value):
        return "REJECT_NONFINITE_STAKE"
    if value <= 0:
        return "REJECT_NONPOSITIVE_STAKE"
    return None


def date_issue(value: Any) -> str | None:
    if not isinstance(value, str):
        return "REJECT_INVALID_DATE"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return "REJECT_INVALID_DATE"
    if parsed > MAX_DATE:
        return "REJECT_DATE_ON_OR_AFTER_2026_12_27"
    return None


def leg_issue(leg: dict[str, Any]) -> str | None:
    side = leg.get("side")
    if side not in (YES, NO):
        return "REJECT_INVALID_SIDE"
    market_type = leg.get("market_type")
    if market_type not in ("player_prop", "team_market"):
        return "REJECT_INVALID_MARKET"
    if side == YES and market_type == "player_prop":
        tag = leg.get("tag")
        if tag is None:
            return "REJECT_MISSING_PROT_TAG"
        if tag != EXACT_TAG:
            return "REJECT_INVALID_PROT_TAG"
    return None


def resolve_cap(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    safer = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("rung_class") == "safer_ceiling"
    ]
    current = next((row for row in safer if row.get("player") == player), None)
    if current is None:
        return {"kind": "UNKNOWN"}

    def full(row: dict[str, Any]) -> bool:
        return row["used"] >= row["cap"]

    if not full(current):
        return {"kind": "KEEP", "player": player}
    replacement = next(
        (row for row in safer if row.get("player") != player and not full(row)),
        None,
    )
    if replacement is None:
        return {"kind": "NO_ALT"}
    return {"kind": "SWAP", "player": replacement["player"]}


def blank_row(
    case_id: str, ticket: Any, description: str, scope: str = "sport"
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
                "stake_dollars": text_value(ticket.get("stake")),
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
            "outcome": REJECT,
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

    # Stake first, before eligibility rules.
    err = stake_issue(ticket.get("stake"))
    if err:
        return reject(err)

    if ticket.get("sport") not in CORE:
        return reject("REJECT_UNSUPPORTED_SPORT")
    err = date_issue(ticket.get("synthetic_date"))
    if err:
        return reject(err)

    product = ticket.get("product")
    if product not in ("KALSHI_COMBO", "DABBLE_SLIP"):
        return reject("REJECT_UNKNOWN_PRODUCT")
    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        err = leg_issue(leg)
        if err:
            return reject(err)

    if product == "KALSHI_COMBO" and ticket.get("protected_picks_enabled") is not True:
        return reject("REJECT_PROTECTED_PICKS_DISABLED")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_REQUIRED:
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
        cap = resolve_cap(ladder, str(player), tier)
        if cap["kind"] == "NO_ALT":
            return reject("REJECT_NO_SAME_TIER_ALTERNATIVE", asked=str(player))
        if cap["kind"] == "UNKNOWN":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", asked=str(player))
        if cap["kind"] == "SWAP":
            swapped = True
            placed.append(str(cap["player"]))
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
    market_type: str = "player_prop",
    tag: Any = EXACT_TAG,
    **extra: Any,
) -> dict[str, Any]:
    leg = {
        "player": f"Synthetic {sport} Player {i + 1:02d}",
        "side": side,
        "market_type": market_type,
        "tag": tag,
    }
    leg.update(extra)
    return leg


def dabble_legs(sport: str, count: int) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for i in range(count):
        if i % 4 == 0:
            result.append(make_leg(sport, i, side=NO, tag=None))
        elif i % 9 == 5:
            result.append(
                make_leg(sport, i, side=YES, market_type="team_market", tag=None)
            )
        else:
            result.append(make_leg(sport, i, side=YES, tag=EXACT_TAG))
    return result


def kalshi_ticket(
    sport: str,
    legs_list: list[dict[str, Any]],
    *,
    protected: Any = True,
    stake: Any = 18.5,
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


def dabble_ticket(sport: str, count: int = 16) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": "DABBLE_SLIP",
        "synthetic_date": DATES[sport],
        "stake": 14.0,
        "protected_picks_enabled": False,
        "legs": dabble_legs(sport, count),
    }


def ladder_with_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Synthetic {sport} Capped"
    alt = f"Synthetic {sport} Replacement"
    ladder = [
        {
            "tier": "T6",
            "player": asked,
            "rung_class": "safer_ceiling",
            "used": 160,
            "cap": 160,
        },
        {
            "tier": "T6",
            "player": asked,
            "rung_class": "tighter_rung",
            "used": 0,
            "cap": 160,
        },
        {
            "tier": "T6",
            "player": alt,
            "rung_class": "safer_ceiling",
            "used": 25,
            "cap": 160,
        },
    ]
    return ladder, asked, alt


def ladder_no_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Synthetic {sport} Capped"
    ladder = [
        {
            "tier": "T6",
            "player": asked,
            "rung_class": "safer_ceiling",
            "used": 160,
            "cap": 160,
        },
        {
            "tier": "T6",
            "player": asked,
            "rung_class": "tighter_rung",
            "used": 0,
            "cap": 160,
        },
        {
            "tier": "T6",
            "player": f"Synthetic {sport} Other Capped",
            "rung_class": "safer_ceiling",
            "used": 160,
            "cap": 160,
        },
        {
            "tier": "T5",
            "player": f"Synthetic {sport} Tighter Tier",
            "rung_class": "safer_ceiling",
            "used": 0,
            "cap": 160,
        },
    ]
    return ladder, asked


BAD_STAKES = {
    "NBA": ("negative stake", -2.5),
    "NFL": ("bool True stake", True),
    "NHL": ("numeric string stake", "18.5"),
    "NCAAB": ("NaN stake", float("nan")),
    "NCAAF": ("infinite stake", float("inf")),
    "MLB": ("zero stake", 0),
}
BAD_TAGS = {
    "NBA": ("missing tag", None),
    "NFL": ("lowercase tag", "*prot"),
    "NHL": ("partial tag", "*PRO"),
    "NCAAB": ("extra-character tag", "*PROTX"),
    "NCAAF": ("leading-space tag", " *PROT"),
    "MLB": ("trailing-space tag", "*PROT "),
}


def build_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    for sport in CORE:
        specs.append(
            {
                "case_id": f"kalshi_yes_prot_{sport}",
                "ticket": kalshi_ticket(
                    sport, [make_leg(sport, 0, side=YES, tag=EXACT_TAG)]
                ),
                "description": f"Synthetic Kalshi YES player prop with exact *PROT for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"kalshi_no_no_tag_{sport}",
                "ticket": kalshi_ticket(
                    sport, [make_leg(sport, 0, side=NO, tag=None)]
                ),
                "description": f"Synthetic Kalshi NO player prop without *PROT allowed for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"kalshi_non_player_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    [
                        make_leg(
                            sport,
                            0,
                            side=YES,
                            market_type="team_market",
                            tag="*prot",
                        )
                    ],
                ),
                "description": f"Synthetic Kalshi YES non-player market ignores *PROT for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"kalshi_protected_off_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    [make_leg(sport, 0, side=YES, tag=EXACT_TAG)],
                    protected=False,
                ),
                "description": f"Synthetic Kalshi route with Protected Picks disabled rejected for {sport}",
            }
        )
        desc, bad_tag = BAD_TAGS[sport]
        specs.append(
            {
                "case_id": f"kalshi_bad_tag_{sport}",
                "ticket": kalshi_ticket(
                    sport, [make_leg(sport, 0, side=YES, tag=bad_tag)]
                ),
                "description": f"Synthetic Kalshi YES player prop with {desc} rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"dabble_16_ok_{sport}",
                "ticket": dabble_ticket(sport, 16),
                "description": f"Synthetic valid 16-leg Dabble slip for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"dabble_15_bad_{sport}",
                "ticket": dabble_ticket(sport, 15),
                "description": f"Synthetic 15-leg Dabble slip rejected for {sport}",
            }
        )
        desc, bad_stake = BAD_STAKES[sport]
        specs.append(
            {
                "case_id": f"bad_stake_{sport}",
                "ticket": kalshi_ticket(
                    sport,
                    [make_leg(sport, 0, side=YES, tag=EXACT_TAG)],
                    stake=bad_stake,
                ),
                "description": f"Synthetic {desc} rejected before eligibility checks for {sport}",
            }
        )
        ladder, asked, _ = ladder_with_alt(sport)
        t = kalshi_ticket(
            sport,
            [
                make_leg(
                    sport,
                    0,
                    side=YES,
                    tag=EXACT_TAG,
                    player=asked,
                    tier="T6",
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

    specs.append(
        {
            "case_id": "date_bad_2026_12_27",
            "ticket": kalshi_ticket(
                "NBA",
                [make_leg("NBA", 0, side=YES, tag=EXACT_TAG)],
                date_text="2026-12-27",
            ),
            "description": "Synthetic date 2026-12-27 rejected",
        }
    )
    specs.append(
        {
            "case_id": "date_bad_holdout_2026_12_28",
            "ticket": kalshi_ticket(
                "NBA",
                [make_leg("NBA", 0, side=YES, tag=EXACT_TAG)],
                date_text="2026-12-28",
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
                    [make_leg("NBA", 0, side=YES, tag=EXACT_TAG)],
                    date_text="2026-12-01",
                ),
                "description": f"Synthetic non-core sport {non_core} rejected",
            }
        )
    ladder2, asked2 = ladder_no_alt("NBA")
    t = kalshi_ticket(
        "NBA",
        [
            make_leg(
                "NBA",
                0,
                side=YES,
                tag=EXACT_TAG,
                player=asked2,
                tier="T6",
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
        if spec["case_id"].startswith(
            ("date_bad_", "non_core_", "capped_no_alt_")
        ):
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
    out_path = Path(__file__).resolve().with_name("eligibility_cases.csv")
    write_csv(out_path, rows)
    s = summarize(rows)
    print("SYNTHETIC PAPER-ONLY audit of Lane 73 eligibility")
    print("sport  pass  reject  total")
    for sport in CORE:
        x = s["by_sport"][sport]
        print(f"{sport:<6} {x['pass']:>4}  {x['reject']:>6}  {x['total']:>5}")
    o = s["overall"]
    print(f"OVERALL {o['pass']:>3}  {o['reject']:>6}  {o['total']:>5}")
    print(f"global_guard_rejects={s['global_guards']['reject']}")
    print(f"all_paper_only={s['all_paper_only']} live_path={s['live_placement_path_exists']}")
    print(f"wrote {out_path} rows={len(rows)}")


if __name__ == "__main__":
    main()
