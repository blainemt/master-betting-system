#!/usr/bin/env python3
"""CLA-320 rushing-leg rule tagger (shadow only): Python port of stage_tagger_v2.jq.

NOT EXECUTED. python3 was refused in the Claude Architect parallel runner on
2026-12-27, so this file has never been run or imported. The jq stage
(stage_tagger_v2.jq) did run; its outputs are the reference:
  fixtures/expected_*.jsonl     (constructed cases)
  shadow_d27_all_v2.jsonl       (the Dec 27 pre-bet ticket legs)
Run test_cla320_leg_rules.py before trusting this port.

Research / shadow only. The tagger never changes a leg, a rung or a stake:
every row carries action "NONE", leg_adjust_pp 0 and stake_change_usd 0.
It reads three row shapes from JSONL and nothing else (no database, no network):
  cla313.leg.v1     one row per ticket leg (ticket, ticker, side, cls, game_key, team, ask, model_p, is_prot)
  cla313.ticket.v1  one row per ticket (ticket, stake_usd)
  cla225.nfl09.v1   box-rate shadow feed (gameday, team, team_fav_pts, status, features.d_box8_z_week)

Usage:
  python3 cla320_leg_rules.py --legs L.jsonl --tickets T.jsonl --box B.jsonl --out out.jsonl
"""
import argparse
import json
import math
import sys

LIGHT_Z = -0.45            # week-centred defence 8+ box z at or below: LIGHT
HEAVY_Z = 0.35             # at or above: HEAVY (the CLA-225 feed cut)
ALIGNED_SHIFT_PP = 2.4     # floor hit shift given an aligned same-game side leg hits
OPPOSED_SHIFT_PP = -1.8    # floor hit shift given an opposed same-game side leg hits
MODEL_P_FLOOR = 0.85       # inclusion floor on the stored model probability
PROT_ASK_FLOOR = 0.96      # sibling-brief finding: protected YES under 96c under-hits
FAV_PTS_CUT = 3            # team_fav_pts >= 3 fav, <= -3 dog, else pk
DOG_SIDE_SHIFT_PP = -3.2   # underdog-side floor shortfall against the research baseline
FAV_SIDE_SHIFT_PP = 2.3    # favourite-side floor excess against the research baseline
FLOOR_PRICE = 0.75         # price (ask, else model_p) at or above: role floor
BREAKOUT_PRICE = 0.35      # price below: role breakout
TEAM_ALIAS = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}   # Kalshi code -> feed code

LEG_IN = "cla313.leg.v1"
TICKET_IN = "cla313.ticket.v1"
BOX_IN = "cla225.nfl09.v1"
LEG_OUT = "cla320.leg.v1"
TICKET_OUT = "cla320.ticket.v1"
SLATE_OUT = "cla320.slate.v1"
SIDE_CLASSES = ("game_spread", "game_ml")


def r4(x):
    """jq: . * 10000 | round / 10000 (half away from zero); None stays None."""
    if x is None:
        return None
    y = x * 10000.0
    r = math.floor(abs(y) + 0.5)
    if y < 0:
        r = -r
    return r / 10000.0


def truthy(v):
    """jq truthiness: only null and false are falsy."""
    return v is not None and v is not False


def jq_add(values):
    """jq add: null is the identity; an empty or all-null list gives None."""
    acc = None
    for v in values:
        if acc is None:
            acc = v
        elif v is not None:
            acc = acc + v
    return acc


def jq_key(v):
    """Sort key reproducing jq ordering: null < false < true < numbers < strings."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    return (4, v)


def jq_unique(values):
    out = []
    for v in sorted(values, key=jq_key):
        if not out or out[-1] != v:
            out.append(v)
    return out


def jq_group_by(rows, field):
    """Stable groups in jq key order."""
    keys = jq_unique([r.get(field) for r in rows])
    return [[r for r in rows if r.get(field) == k] for k in keys]


def s_(v):
    """jq string concat treats null as the identity."""
    return "" if v is None else v


def alias(team):
    if team is None:
        return None
    return TEAM_ALIAS.get(team, team)


def to_number(tok):
    """jq: try (tok | tonumber) catch null."""
    if not isinstance(tok, str):
        return None
    try:
        f = float(tok)
    except ValueError:
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return int(f) if f == int(f) else f


def spread_side(fav):
    if fav is None:
        return None
    if fav >= FAV_PTS_CUT:
        return "fav"
    if fav <= -FAV_PTS_CUT:
        return "dog"
    return "pk"


def box_flag(z):
    if z is None:
        return None
    if z <= LIGHT_Z:
        return "LIGHT"
    if z >= HEAVY_Z:
        return "HEAVY"
    return "NEUTRAL"


def leg_role(side, ask, model_p):
    price = ask if ask is not None else model_p
    if side == "no":
        return "no_ceiling"
    if price is None:
        return "unknown"
    if price >= FLOOR_PRICE:
        return "floor"
    if price < BREAKOUT_PRICE:
        return "breakout"
    return "mid"


def tag_ticket(ticket_legs, box):
    """Leg rows (cla320.leg.v1) for the rushing legs of one ticket."""
    rush = []
    for leg in ticket_legs:
        if leg.get("cls") != "rush":
            continue
        row = dict(leg)
        parts = s_(leg.get("ticker")).split("-")
        token = parts[2] if len(parts) > 2 else None
        row["unit"] = leg.get("unit") if truthy(leg.get("unit")) else token
        rush.append(row)
    out = []
    for r in rush:
        parts = s_(r.get("ticker")).split("-")
        team = r.get("team")
        bx = None
        if team is not None:
            bx = box.get(s_(r.get("slate_date")) + "|" + s_(alias(team)))
        z = None if bx is None else bx.get("z")
        fav = None if bx is None else bx.get("fav")
        ss = spread_side(fav)
        bf = box_flag(z)
        role = leg_role(r.get("side"), r.get("ask"), r.get("model_p"))
        game = r.get("game_key")
        side_legs = [g for g in ticket_legs
                     if team is not None and g.get("team") is not None
                     and g.get("game_key") == game and g.get("cls") in SIDE_CLASSES]
        aligned = [g.get("ticker") for g in side_legs
                   if (g.get("side") == "yes" and g.get("team") == team)
                   or (g.get("side") == "no" and g.get("team") != team)]
        opposed = [g.get("ticker") for g in side_legs
                   if (g.get("side") == "yes" and g.get("team") != team)
                   or (g.get("side") == "no" and g.get("team") == team)]
        n_opp = 0
        if r.get("side") == "yes" and team is not None:
            n_opp = len([u for u in rush if u.get("side") == "yes" and u.get("team") is not None
                         and u.get("game_key") == game and u.get("team") != team])
        n_same = 0
        if team is not None:
            n_same = len([u for u in rush if u.get("side") == "yes" and u.get("game_key") == game
                          and u.get("team") == team and u.get("unit") != r.get("unit")])
        n_stack = len([u for u in rush if u.get("unit") == r.get("unit")])
        n_tail = len([g for g in ticket_legs if g.get("game_key") == game
                      and g.get("cls") == "game_total" and g.get("side") == "no"])
        ask = r.get("ask")
        model_p = r.get("model_p")
        is_yes = r.get("side") == "yes"
        tags = []
        if role == "floor" and opposed:
            tags.append("RUSH_FLOOR_VS_OPPOSED_SIDE_LEG")
        if role == "floor" and aligned:
            tags.append("RUSH_FLOOR_WITH_ALIGNED_SIDE_LEG")
        if role == "floor" and n_opp > 0:
            tags.append("RUSH_FLOORS_ON_OPPOSING_TEAMS")
        if role == "floor" and ss == "dog":
            tags.append("RUSH_FLOOR_DOG_SIDE")
        if n_stack > 1:
            tags.append("RUSH_SAME_PLAYER_STACK")
        if role == "no_ceiling":
            tags.append("STANDING_RULE_PLAYER_NO_CEILING")
        if role == "breakout" and n_tail > 0:
            tags.append("BREAKOUT_WITH_SAME_GAME_NO_OVER")
        if is_yes and model_p is not None and model_p < MODEL_P_FLOOR and role == "floor":
            tags.append("MODEL_P_BELOW_85")
        if model_p is None:
            tags.append("MODEL_P_MISSING")
        if is_yes and truthy(r.get("is_prot")) and ask is not None and ask < PROT_ASK_FLOOR:
            tags.append("PROT_BELOW_96C")
        if is_yes and not truthy(r.get("is_prot")):
            tags.append("YES_PROP_NOT_PROT")
        if bf is None:
            tags.append("BOX8_NO_SOURCE")
        elif bf == "HEAVY":
            tags.append("BOX8_DEF_HEAVY")
        elif bf == "LIGHT":
            tags.append("BOX8_DEF_LIGHT")
        if role == "breakout" and bf == "HEAVY":
            tags.append("BOX8_HEAVY_BREAKOUT_WATCH")
        if aligned and opposed:
            link = "BOTH"
        elif aligned:
            link = "ALIGNED"
        elif opposed:
            link = "OPPOSED"
        else:
            link = "NONE"
        cond = 0
        if role == "floor":
            cond = r4((ALIGNED_SHIFT_PP if aligned else 0) + (OPPOSED_SHIFT_PP if opposed else 0))
        side_shift = 0
        if role == "floor" and ss == "dog":
            side_shift = DOG_SIDE_SHIFT_PP
        elif role == "floor" and ss == "fav":
            side_shift = FAV_SIDE_SHIFT_PP
        if role == "no_ceiling":
            would = "VETO_STANDING_RULE"
        elif role == "floor" and opposed and not aligned:
            would = "SWAP_SIDE_LEG_OR_PLAYER"
        else:
            would = "NONE"
        out.append({
            "schema": LEG_OUT,
            "slate_date": r.get("slate_date"),
            "ticket": r.get("ticket"),
            "ticker": r.get("ticker"),
            "side": r.get("side"),
            "series": r.get("series"),
            "game_key": game,
            "team": team,
            "unit": r.get("unit"),
            "rung": to_number(parts[3]) if len(parts) > 3 else None,
            "role": role,
            "ask": ask,
            "model_p": model_p,
            "is_prot": r.get("is_prot"),
            "box_status": "NO_BOX_ROW" if bx is None else bx.get("status"),
            "box_def_z_week": z,
            "box_flag": bf,
            "team_fav_pts": fav,
            "spread_side": ss,
            "side_link": link,
            "aligned_legs": aligned,
            "opposed_legs": opposed,
            "n_opp_team_rush_floors": n_opp,
            "n_same_team_rush_floors": n_same,
            "n_same_player_rush_legs": n_stack,
            "n_same_game_no_over": n_tail,
            "tags": tags,
            "shadow_cond_shift_pp": cond,
            "shadow_side_shift_pp": side_shift,
            "would_action": would,
            "action": "NONE",
            "leg_adjust_pp": 0,
            "stake_change_usd": 0,
        })
    return out


def tag_slate(rows):
    """All output rows for one slate: leg rows, then ticket rows, then one slate row."""
    stake = {}
    for t in rows:
        if t.get("schema") == TICKET_IN:
            stake[t.get("ticket")] = t.get("stake_usd")
    box = {}
    for b in rows:
        if b.get("schema_version") == BOX_IN:
            feats = b.get("features") or {}
            box[s_(b.get("gameday")) + "|" + s_(b.get("team"))] = {
                "status": b.get("status"),
                "z": feats.get("d_box8_z_week"),
                "fav": b.get("team_fav_pts"),
            }
    legs = [l for l in rows if l.get("schema") == LEG_IN]
    slate_date = legs[0].get("slate_date") if legs else None
    total = jq_add(list(stake.values()))
    n_tickets = len(stake)

    tickets = []
    for group in jq_group_by(legs, "ticket"):
        tickets.append({"ticket": group[0].get("ticket"), "legs": tag_ticket(group, box)})
    all_legs = [leg for t in tickets for leg in t["legs"]]

    def stake_sum(group):
        return jq_add([stake.get(k) for k in jq_unique([g["ticket"] for g in group])])

    def share(su):
        if su is None or total is None or total <= 0:
            return None
        return r4(su / total)

    out = list(all_legs)
    skip = ("BOX8_NO_SOURCE", "PROT_BELOW_96C")
    for t in tickets:
        tl = t["legs"]
        opp_sum = jq_add([l["n_opp_team_rush_floors"] for l in tl])
        out.append({
            "schema": TICKET_OUT,
            "slate_date": slate_date,
            "ticket": t["ticket"],
            "stake_usd": stake.get(t["ticket"]),
            "n_rush_legs": len(tl),
            "n_rush_units": len(jq_unique([l["unit"] for l in tl])),
            "n_aligned": len([l for l in tl if l["side_link"] in ("ALIGNED", "BOTH")]),
            "n_opposed": len([l for l in tl if l["side_link"] in ("OPPOSED", "BOTH")]),
            "n_dog_side_floors": len([l for l in tl if l["role"] == "floor" and l["spread_side"] == "dog"]),
            "n_opposing_floor_pairs": (opp_sum if truthy(opp_sum) else 0) / 2,
            "n_same_player_stacks": len(jq_unique([l["unit"] for l in tl if l["n_same_player_rush_legs"] > 1])),
            "n_model_p_below_85": len([l for l in tl if "MODEL_P_BELOW_85" in l["tags"]]),
            "n_box_flagged": len([l for l in tl if l["box_flag"] in ("HEAVY", "LIGHT")]),
            "tags": [g for g in jq_unique([g for l in tl for g in l["tags"]]) if g not in skip],
            "action": "NONE",
            "stake_change_usd": 0,
        })

    units = []
    for group in jq_group_by(all_legs, "unit"):
        su = stake_sum(group)
        n_tix = len(jq_unique([g["ticket"] for g in group]))
        units.append({
            "unit": group[0]["unit"],
            "team": group[0]["team"],
            "game_key": group[0]["game_key"],
            "rungs": jq_unique([g["rung"] for g in group]),
            "ask": group[0]["ask"],
            "model_p": group[0]["model_p"],
            "tickets": n_tix,
            "stake_usd": r4(su),
            "ticket_share": r4(n_tix / n_tickets) if n_tickets > 0 else None,
            "stake_share": share(su),
            "aligned": len([g for g in group if g["side_link"] == "ALIGNED"]),
            "opposed": len([g for g in group if g["side_link"] == "OPPOSED"]),
        })
    games = []
    for group in jq_group_by(all_legs, "game_key"):
        su = stake_sum(group)
        games.append({
            "game_key": group[0]["game_key"],
            "units": len(jq_unique([g["unit"] for g in group])),
            "tickets": len(jq_unique([g["ticket"] for g in group])),
            "stake_usd": r4(su),
            "stake_share": share(su),
        })
    out.append({
        "schema": SLATE_OUT,
        "slate_date": slate_date,
        "n_tickets": n_tickets,
        "slate_stake_usd": r4(total),
        "rush_ticket_legs": len(all_legs),
        "rush_tickets": len(jq_unique([l["ticket"] for l in all_legs])),
        "box_feed": "LIVE" if any(l["box_flag"] is not None for l in all_legs) else "DARK",
        "units": units,
        "games": games,
    })
    return out


def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-320 rushing-leg rule tagger (shadow only)")
    ap.add_argument("--legs", required=True, help="JSONL of cla313.leg.v1 rows")
    ap.add_argument("--tickets", help="JSONL of cla313.ticket.v1 rows (stakes in dollars)")
    ap.add_argument("--box", help="JSONL of cla225.nfl09.v1 box-rate shadow rows")
    ap.add_argument("--out", help="output JSONL (default: stdout)")
    args = ap.parse_args(argv)
    rows = load_jsonl(args.legs)
    if args.tickets:
        rows += load_jsonl(args.tickets)
    if args.box:
        rows += load_jsonl(args.box)
    result = tag_slate(rows)
    sink = open(args.out, "w", encoding="utf-8") if args.out else sys.stdout
    try:
        for row in result:
            sink.write(json.dumps(row, separators=(",", ":")) + "\n")
    finally:
        if args.out:
            sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
