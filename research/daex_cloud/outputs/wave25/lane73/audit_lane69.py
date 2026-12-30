#!/usr/bin/env python3
"""Independent synthetic audit of Lane 69 Protected Picks / *PROT eligibility.

PAPER ONLY. No orders, no network, no database access, no Lane 69 imports.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
YES_PROT = "*PROT"
YES = "YES"
NO = "NO"
DABBLE_SIZE = 16
DATE_LIMIT = date(2026, 12, 26)
PASS = "PAPER_PASS"
REJECT = "PAPER_REJECT"
LIVE_PLACEMENT_PATH_EXISTS = False
PAPER_ONLY = True

AUDIT_DATES = {
    "NBA": "2026-09-22",
    "NFL": "2026-10-10",
    "NHL": "2026-10-30",
    "NCAAB": "2026-11-12",
    "NCAAF": "2026-12-05",
    "MLB": "2026-12-24",
}

CSV_COLUMNS = [
    "case_id",
    "sport",
    "product",
    "synthetic_date",
    "leg_count",
    "case_scope",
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
    if parsed > DATE_LIMIT:
        return "REJECT_DATE_ON_OR_AFTER_2026_12_27"
    return None


def leg_problem(leg: dict[str, Any]) -> str | None:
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
        if tag != YES_PROT:
            return "REJECT_INVALID_PROT_TAG"
    return None


def cap_rung(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    safer = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("slot_type") == "safer_ceiling"
    ]
    current = next((row for row in safer if row.get("player") == player), None)
    if current is None:
        return {"result": "UNKNOWN"}

    def capped(row: dict[str, Any]) -> bool:
        return row["exposure_used"] >= row["exposure_cap"]

    if not capped(current):
        return {"result": "KEEP", "player": player}
    alt = next(
        (row for row in safer if row.get("player") != player and not capped(row)),
        None,
    )
    if alt is None:
        return {"result": "NO_ALT"}
    return {"result": "SWAP", "player": alt["player"]}


def evaluate(case_id: str, ticket: Any, description: str, scope: str = "sport") -> dict[str, Any]:
    row: dict[str, Any] = {key: None for key in CSV_COLUMNS}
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
            "case_scope": scope,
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
    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        err = leg_problem(leg)
        if err:
            return reject(err)

    if product == "KALSHI_COMBO" and ticket.get("protected_picks_enabled") is not True:
        return reject("REJECT_PROTECTED_PICKS_DISABLED")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_SIZE:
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
        result = cap_rung(ladder, str(player), tier)
        if result["result"] == "NO_ALT":
            return reject("REJECT_NO_SAME_TIER_ALTERNATIVE", asked=str(player))
        if result["result"] == "UNKNOWN":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", asked=str(player))
        if result["result"] == "SWAP":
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
    market: str = "player_prop",
    tag: Any = YES_PROT,
    **extra: Any,
) -> dict[str, Any]:
    leg = {
        "player": f"Audit {sport} Player {i + 1:02d}",
        "side": side,
        "market_type": market,
        "tag": tag,
    }
    leg.update(extra)
    return leg


def dabble_legs(sport: str, count: int) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for i in range(count):
        if i % 5 == 0:
            result.append(make_leg(sport, i, side=NO, tag=None))
        elif i % 7 == 3:
            result.append(
                make_leg(sport, i, side=YES, market="team_market", tag=None)
            )
        else:
            result.append(make_leg(sport, i, side=YES, tag=YES_PROT))
    return result


def kalshi(
    sport: str,
    legs_list: list[dict[str, Any]],
    *,
    protected: Any = True,
    stake: Any = 30.0,
    date_text: str | None = None,
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": "KALSHI_COMBO",
        "synthetic_date": date_text or AUDIT_DATES[sport],
        "stake": stake,
        "protected_picks_enabled": protected,
        "legs": legs_list,
    }


def dabble(sport: str, count: int = 16) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": "DABBLE_SLIP",
        "synthetic_date": AUDIT_DATES[sport],
        "stake": 22.0,
        "protected_picks_enabled": False,
        "legs": dabble_legs(sport, count),
    }


def ladder_with_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Audit {sport} Capped"
    alt = f"Audit {sport} Alt"
    ladder = [
        {
            "tier": "T4",
            "player": asked,
            "slot_type": "safer_ceiling",
            "exposure_used": 220,
            "exposure_cap": 220,
        },
        {
            "tier": "T4",
            "player": asked,
            "slot_type": "tighter_rung",
            "exposure_used": 0,
            "exposure_cap": 220,
        },
        {
            "tier": "T4",
            "player": alt,
            "slot_type": "safer_ceiling",
            "exposure_used": 35,
            "exposure_cap": 220,
        },
    ]
    return ladder, asked, alt


def ladder_without_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Audit {sport} Capped"
    ladder = [
        {
            "tier": "T4",
            "player": asked,
            "slot_type": "safer_ceiling",
            "exposure_used": 220,
            "exposure_cap": 220,
        },
        {
            "tier": "T4",
            "player": asked,
            "slot_type": "tighter_rung",
            "exposure_used": 0,
            "exposure_cap": 220,
        },
        {
            "tier": "T4",
            "player": f"Audit {sport} Other Capped",
            "slot_type": "safer_ceiling",
            "exposure_used": 220,
            "exposure_cap": 220,
        },
        {
            "tier": "T3",
            "player": f"Audit {sport} Tighter Tier",
            "slot_type": "safer_ceiling",
            "exposure_used": 0,
            "exposure_cap": 220,
        },
    ]
    return ladder, asked


STAKE_BAD = {
    "NBA": ("bool False stake", False),
    "NFL": ("numeric string stake", "30"),
    "NHL": ("negative stake", -3.0),
    "NCAAB": ("NaN stake", float("nan")),
    "NCAAF": ("infinite stake", float("inf")),
    "MLB": ("zero stake", 0),
}
TAG_BAD = {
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
                "case_id": f"yes_prot_player_{sport}",
                "ticket": kalshi(
                    sport, [make_leg(sport, 0, side=YES, tag=YES_PROT)]
                ),
                "description": f"Synthetic Kalshi YES player prop with exact *PROT for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"no_side_no_tag_{sport}",
                "ticket": kalshi(sport, [make_leg(sport, 0, side=NO, tag=None)]),
                "description": f"Synthetic Kalshi NO side without *PROT allowed for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"non_player_yes_no_tag_{sport}",
                "ticket": kalshi(
                    sport,
                    [
                        make_leg(
                            sport,
                            0,
                            side=YES,
                            market="team_market",
                            tag="*prot",
                        )
                    ],
                ),
                "description": f"Synthetic Kalshi YES non-player market ignores *PROT for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"protected_disabled_{sport}",
                "ticket": kalshi(
                    sport,
                    [make_leg(sport, 0, side=YES, tag=YES_PROT)],
                    protected=False,
                ),
                "description": f"Synthetic Kalshi route with Protected Picks disabled rejected for {sport}",
            }
        )
        desc, bad_tag = TAG_BAD[sport]
        specs.append(
            {
                "case_id": f"bad_tag_{sport}",
                "ticket": kalshi(
                    sport, [make_leg(sport, 0, side=YES, tag=bad_tag)]
                ),
                "description": f"Synthetic Kalshi YES player prop with {desc} rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"dabble_valid16_{sport}",
                "ticket": dabble(sport, 16),
                "description": f"Synthetic valid 16-leg Dabble slip for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"dabble_bad_count_{sport}",
                "ticket": dabble(sport, 15),
                "description": f"Synthetic 15-leg Dabble slip rejected for {sport}",
            }
        )
        desc, bad_stake = STAKE_BAD[sport]
        specs.append(
            {
                "case_id": f"bad_stake_{sport}",
                "ticket": kalshi(
                    sport,
                    [make_leg(sport, 0, side=YES, tag=YES_PROT)],
                    stake=bad_stake,
                ),
                "description": f"Synthetic {desc} rejected before eligibility checks for {sport}",
            }
        )
        ladder, asked, _ = ladder_with_alt(sport)
        ticket = kalshi(
            sport,
            [
                make_leg(
                    sport,
                    0,
                    side=YES,
                    tag=YES_PROT,
                    player=asked,
                    tier="T4",
                )
            ],
        )
        ticket["ladder"] = ladder
        specs.append(
            {
                "case_id": f"capped_swap_{sport}",
                "ticket": ticket,
                "description": f"Synthetic capped {sport} player swaps to different same-tier player, never tighter rung",
            }
        )

    specs.append(
        {
            "case_id": "date_guard_2026_12_27",
            "ticket": kalshi(
                "NBA",
                [make_leg("NBA", 0, side=YES, tag=YES_PROT)],
                date_text="2026-12-27",
            ),
            "description": "Synthetic date 2026-12-27 rejected",
        }
    )
    specs.append(
        {
            "case_id": "date_guard_2026_12_28",
            "ticket": kalshi(
                "NBA",
                [make_leg("NBA", 0, side=YES, tag=YES_PROT)],
                date_text="2026-12-28",
            ),
            "description": "Synthetic holdout date 2026-12-28 rejected",
        }
    )
    for sport in ("soccer", "tennis", "UFC"):
        specs.append(
            {
                "case_id": f"non_core_{sport}",
                "ticket": kalshi(
                    sport,
                    [make_leg("NBA", 0, side=YES, tag=YES_PROT)],
                    date_text="2026-12-01",
                ),
                "description": f"Synthetic non-core sport {sport} rejected",
            }
        )
    ladder2, asked2 = ladder_without_alt("NBA")
    t = kalshi(
        "NBA",
        [
            make_leg(
                "NBA",
                0,
                side=YES,
                tag=YES_PROT,
                player=asked2,
                tier="T4",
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
            ("date_guard_", "non_core_", "capped_no_alt_")
        ):
            spec["scope"] = "global"
    return specs


def run_cases() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in build_specs():
        rows.append(
            evaluate(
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
            r for r in rows if r["case_scope"] == "sport" and r["sport"] == sport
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
                if r["case_scope"] == "global" and r["outcome"] == REJECT
            ),
            "total": sum(1 for r in rows if r["case_scope"] == "global"),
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
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_COLUMNS})


def main() -> None:
    rows = run_cases()
    out_path = Path(__file__).resolve().with_name("eligibility_cases.csv")
    write_csv(out_path, rows)
    s = summarize(rows)
    print("SYNTHETIC PAPER-ONLY audit of Lane 69 eligibility")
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
