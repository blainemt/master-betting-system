#!/usr/bin/env python3
"""CLA-313 passing-tree leg-rule shadow tagger.

NOT EXECUTED. python3 was refused in the runner that wrote this file
(2026-12-27). It is a line-for-line port of b2_d27_shadow_tagger.jq, which did
run and is the specification. If the two ever disagree, the jq program wins.

Research / shadow only. Standard library only. No database, network or trading
call. Reads pre-bet fields only: ticket, stake, and per leg sport, series,
ticker, side, game_key, side_ask, model_p. It never reads a result field.

Every row it writes carries action "NONE". Leg rows also carry
leg_adjust_pp 0 and stake_change_usd 0; ticket rows carry stake_change_usd 0.
validate_row() rejects anything else.

CLI:
  python3 cla313_leg_rules.py --direction-shadow PATH --receipts PATH [PATH ...]
      --slate-date YYYY-MM-DD --out-dir DIR
"""
import argparse
import json
import math
import os
import re
import sys

# ---- constants (shadow thresholds; none of them triggers an action) --------
UNIT_CAP = 3              # players per passing tree in one ticket
LEG_CAP = 4               # legs per passing tree in one ticket
TREE_SHARE_CAP = 0.3334   # one third of slate stake, written as in the jq
LEG_COPY_CAP = 5          # one copy per rung of a five-rung ladder
PROT_FLOOR = 0.96         # *PROT YES ask below this gets PROT_BELOW_96C
MODEL_P_FLAG = 0.85       # model probability below this gets MODEL_P_BELOW_85

LEG_SCHEMA = "cla313.leg.v1"
TICKET_SCHEMA = "cla313.ticket.v1"
SLATE_SCHEMA = "cla313.slate.v1"

LEG_KEYS = ["schema", "slate_date", "ticket", "ticker", "side", "series", "cls",
            "game_key", "team", "tree", "unit", "ask", "model_p", "is_prot",
            "dir_status", "qb", "starter_changed", "window_attempts", "tags",
            "action", "leg_adjust_pp", "stake_change_usd"]
TICKET_KEYS = ["schema", "slate_date", "ticket", "stake_usd", "nfl_legs", "trees",
               "max_units_tree", "max_legs_tree", "n_prot_below_96c",
               "n_dir_short", "n_dir_long", "n_qb_no_history",
               "n_model_p_below_85", "n_model_p_missing", "tags", "action",
               "stake_change_usd"]
SLATE_KEYS = ["schema", "slate_date", "tree", "qb", "dir_tag", "starter_changed",
              "tickets", "slate_tickets", "stake_usd", "slate_stake_usd",
              "share_of_slate_stake", "uniq_legs", "units", "max_leg_copies",
              "tags", "action"]

CLASSES = ("pass_qb", "pass_rec", "rush", "game_total", "game_spread",
           "team_total", "other")
LEG_TAGS = ("DIR_NO_ROW", "QB_NO_HISTORY", "DIR_SHORT", "DIR_LONG", "DIR_NONE",
            "QB_LISTED_CHANGE", "QB_OWN_LEG_NO_HISTORY", "YES_PROP_NOT_PROT",
            "PROT_BELOW_96C", "MODEL_P_MISSING", "MODEL_P_BELOW_85")
DIR_TAGS = ("DIR_NO_ROW", "QB_NO_HISTORY", "DIR_SHORT", "DIR_LONG", "DIR_NONE")
TICKET_TAGS = ("TREE_UNITS_OVER_3", "TREE_LEGS_OVER_4",
               "NO_OVER_WITH_SAME_GAME_QB_FLOOR",
               "NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED",
               "YES_PROP_NOT_PROT", "QB_OWN_LEG_NO_HISTORY")
SLATE_TAGS = ("TREE_SHARE_OVER_ONE_THIRD", "LEG_COPIES_OVER_ONE_LADDER")

SHORT_FLAG = "TWIN_SHORT_MISS_PROFILE_DEEP"
LONG_FLAG = "TWIN_LONG_MISS_PROFILE_DEEP"

_QB_RE = re.compile("PASSYDS|PASSCOMP|PASSTDS|PASSINT|PASSATT")


# ---- small helpers that mirror jq behaviour ---------------------------------
def jq_round(x):
    """jq round is C round(): halves go away from zero (Python round() differs)."""
    if x >= 0:
        f = math.floor(x)
        return int(f + 1) if (x - f) >= 0.5 else int(f)
    c = math.ceil(x)
    return int(c - 1) if (c - x) >= 0.5 else int(c)


def r2(x):
    return jq_round(x * 100) / 100


def r3(x):
    return jq_round(x * 1000) / 1000


def group_by(rows, keyfn):
    """jq group_by: groups ordered by key, input order kept inside a group."""
    groups = {}
    for row in rows:
        groups.setdefault(keyfn(row), []).append(row)
    return [groups[k] for k in sorted(groups)]


def jq_alt(value, fallback):
    """jq `a // b`: b replaces null and false only (an empty string is kept)."""
    return fallback if (value is None or value is False) else value


def kalshi_team(team):
    """nflverse team code -> Kalshi team code (only the two known differences)."""
    if team == "JAX":
        return "JAC"
    if team == "LA":
        return "LAR"
    return team


def parse_team(ticker):
    """Team code from the third ticker segment, as the jq `tm` function.

    A 3-letter prefix is tried only when the game string has 5+ letters.
    Known weakness (documented in README): in a 5-letter game string whose
    2-letter team comes first, a player whose first initial equals the other
    team's first letter is mis-read (LVTEN + LVTTUCKER1 -> "LVT"). Use
    parse_team_from_rows when direction rows for the game are available.
    The jq raises on a ticker with no second segment; this returns None.
    """
    parts = ticker.split("-")
    if len(parts) < 2:
        return None
    gm = parts[1][7:]
    pc = parts[2] if len(parts) > 2 else ""
    if len(pc) < 2:
        return None
    p3, p2 = pc[0:3], pc[0:2]
    if len(gm) >= 5 and (gm.startswith(p3) or gm.endswith(p3)):
        return p3
    if gm.startswith(p2) or gm.endswith(p2):
        return p2
    return None


def parse_team_from_rows(ticker, dindex):
    """Stricter team parse: pick the team from the direction rows of that game.

    Not used by run() (parity with the jq). Returns None when no row matches.
    """
    parts = ticker.split("-")
    if len(parts) < 3:
        return None
    gm, pc = parts[1][7:], parts[2]
    teams = [k.split("|")[1] for k in dindex if k.split("|")[0] == gm]
    hits = [t for t in teams if pc.startswith(t)]
    return max(hits, key=len) if hits else None


def classify(series):
    if _QB_RE.search(series):
        return "pass_qb"
    if "REC" in series:
        return "pass_rec"
    if "RSH" in series:
        return "rush"
    if series == "KXNFLTOTAL":
        return "game_total"
    if series == "KXNFLSPREAD":
        return "game_spread"
    if series == "KXNFLTEAMTOTAL":
        return "team_total"
    return "other"


# ---- stages -----------------------------------------------------------------
def build_direction_index(rows):
    """CLA-218 shadow rows -> {"<kalshi game teams>|<kalshi team>": info}."""
    index = {}
    for r in rows:
        if not isinstance(r, dict) or "kalshi_teams" not in r:
            continue
        index[r["kalshi_teams"] + "|" + kalshi_team(r["team"])] = {
            "status": r.get("status"),
            "flags": r.get("flags"),
            "qb": r.get("expected_qb_name"),
            "chg": r.get("starter_changed"),
            "natt": r.get("window_attempts"),
        }
    return index


def tag_leg(leg, ticket_name, dindex, slate_date):
    ticker = leg["ticker"]
    parts = ticker.split("-")
    series = jq_alt(leg.get("series"), parts[0])
    pc = jq_alt(parts[2] if len(parts) > 2 else None, "")
    team = parse_team(ticker)
    cls = classify(series)
    prot = series.endswith("PROT")
    pt = cls in ("pass_qb", "pass_rec")
    side = leg.get("side")
    ask = leg.get("side_ask")
    model_p = leg.get("model_p")
    game_key = leg.get("game_key")
    team_or_q = team if team is not None else "?"
    d = dindex.get(game_key[7:] + "|" + team_or_q) if pt else None

    tags = []
    if pt:
        if d is None:
            tags.append("DIR_NO_ROW")
        elif d["status"] == "NO_HISTORY":
            tags.append("QB_NO_HISTORY")
        elif SHORT_FLAG in (d["flags"] or []):
            tags.append("DIR_SHORT")
        elif LONG_FLAG in (d["flags"] or []):
            tags.append("DIR_LONG")
        else:
            tags.append("DIR_NONE")
    if d is not None and d["chg"] is True:
        tags.append("QB_LISTED_CHANGE")
    if cls == "pass_qb" and d is not None and d["status"] == "NO_HISTORY":
        tags.append("QB_OWN_LEG_NO_HISTORY")
    if side == "yes" and (pt or cls == "rush") and not prot:
        tags.append("YES_PROP_NOT_PROT")
    # jq: null < 0.96 is true, so a missing ask also gets the tag
    if side == "yes" and prot and (ask is None or ask < PROT_FLOOR):
        tags.append("PROT_BELOW_96C")
    if (pt or cls == "rush") and model_p is None:
        tags.append("MODEL_P_MISSING")
    elif model_p is not None and model_p < MODEL_P_FLAG:
        tags.append("MODEL_P_BELOW_85")

    return {
        "schema": LEG_SCHEMA,
        "slate_date": slate_date,
        "ticket": ticket_name,
        "ticker": ticker,
        "side": side,
        "series": series,
        "cls": cls,
        "game_key": game_key,
        "team": team,
        "tree": (game_key + "|" + team_or_q) if pt else None,
        "unit": pc if pt else None,
        "ask": ask,
        "model_p": model_p,
        "is_prot": prot,
        "dir_status": None if d is None else d["status"],
        "qb": None if d is None else d["qb"],
        "starter_changed": None if d is None else d["chg"],
        "window_attempts": None if d is None else d["natt"],
        "tags": tags,
        "action": "NONE",
        "leg_adjust_pp": 0,
        "stake_change_usd": 0,
    }


def tag_legs(tickets, dindex, slate_date):
    rows = []
    for t in tickets:
        for leg in t.get("legs") or []:
            if leg.get("sport") != "NFL":
                continue
            rows.append(tag_leg(leg, t.get("ticket"), dindex, slate_date))
    return rows


def _count_tag(legs, tag):
    return sum(1 for r in legs if tag in r["tags"])


def ticket_rows(legs, tickets, slate_date):
    stake_of = {}
    for t in tickets:
        stake_of[t.get("ticket")] = t.get("stake")
    out = []
    for grp in group_by(legs, lambda r: r["ticket"]):
        tree_legs = [r for r in grp if r["tree"] is not None]
        trees = []
        for tg in group_by(tree_legs, lambda r: r["tree"]):
            trees.append({"tree": tg[0]["tree"], "legs": len(tg),
                          "units": len(set(r["unit"] for r in tg))})
        no_over_games = [r["game_key"] for r in grp
                         if r["cls"] == "game_total" and r["side"] == "no"]
        max_units = max([t["units"] for t in trees]) if trees else 0
        max_legs = max([t["legs"] for t in trees]) if trees else 0
        tags = []
        if max_units > UNIT_CAP:
            tags.append("TREE_UNITS_OVER_3")
        if max_legs > LEG_CAP:
            tags.append("TREE_LEGS_OVER_4")
        if any(r["cls"] == "pass_qb" and r["game_key"] in no_over_games for r in grp):
            tags.append("NO_OVER_WITH_SAME_GAME_QB_FLOOR")
        if any(r["cls"] == "pass_rec" and r["game_key"] in no_over_games for r in grp):
            tags.append("NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED")
        if any("YES_PROP_NOT_PROT" in r["tags"] for r in grp):
            tags.append("YES_PROP_NOT_PROT")
        if any("QB_OWN_LEG_NO_HISTORY" in r["tags"] for r in grp):
            tags.append("QB_OWN_LEG_NO_HISTORY")
        name = grp[0]["ticket"]
        out.append({
            "schema": TICKET_SCHEMA,
            "slate_date": slate_date,
            "ticket": name,
            "stake_usd": stake_of.get(name),
            "nfl_legs": len(grp),
            "trees": trees,
            "max_units_tree": max_units,
            "max_legs_tree": max_legs,
            "n_prot_below_96c": _count_tag(grp, "PROT_BELOW_96C"),
            "n_dir_short": _count_tag(grp, "DIR_SHORT"),
            "n_dir_long": _count_tag(grp, "DIR_LONG"),
            "n_qb_no_history": _count_tag(grp, "QB_NO_HISTORY"),
            "n_model_p_below_85": _count_tag(grp, "MODEL_P_BELOW_85"),
            "n_model_p_missing": _count_tag(grp, "MODEL_P_MISSING"),
            "tags": tags,
            "action": "NONE",
            "stake_change_usd": 0,
        })
    return out


def slate_rows(legs, tickets, slate_date):
    stake_of = {}
    total = 0
    for i, t in enumerate(tickets):
        stake_of[t.get("ticket")] = t.get("stake")
        total = t.get("stake") if i == 0 else total + t.get("stake")
    out = []
    tree_legs = [r for r in legs if r["tree"] is not None]
    for grp in group_by(tree_legs, lambda r: r["tree"]):
        names = sorted(set(r["ticket"] for r in grp))
        stake = None
        for n in names:                      # same left fold as jq add
            stake = stake_of[n] if stake is None else stake + stake_of[n]
        share = stake / total
        copies = max(len(g) for g in group_by(grp, lambda r: r["ticker"]))
        tags = []
        if share > TREE_SHARE_CAP:
            tags.append("TREE_SHARE_OVER_ONE_THIRD")
        if copies > LEG_COPY_CAP:
            tags.append("LEG_COPIES_OVER_ONE_LADDER")
        out.append({
            "schema": SLATE_SCHEMA,
            "slate_date": slate_date,
            "tree": grp[0]["tree"],
            "qb": grp[0]["qb"],
            "dir_tag": grp[0]["tags"][0],
            "starter_changed": grp[0]["starter_changed"],
            "tickets": len(names),
            "slate_tickets": len(tickets),
            "stake_usd": r2(stake),
            "slate_stake_usd": r2(total),
            "share_of_slate_stake": r3(share),
            "uniq_legs": len(set(r["ticker"] for r in grp)),
            "units": len(set(r["unit"] for r in grp)),
            "max_leg_copies": copies,
            "tags": tags,
            "action": "NONE",
        })
    return out


# ---- validation -------------------------------------------------------------
def _is_zero(v):
    return type(v) in (int, float) and v == 0


def validate_row(row):
    """Raise ValueError unless the row is a well-formed, action-free shadow row."""
    if not isinstance(row, dict):
        raise ValueError("row is not an object")
    schema = row.get("schema")
    if schema == LEG_SCHEMA:
        keys, tagset = LEG_KEYS, LEG_TAGS
    elif schema == TICKET_SCHEMA:
        keys, tagset = TICKET_KEYS, TICKET_TAGS
    elif schema == SLATE_SCHEMA:
        keys, tagset = SLATE_KEYS, SLATE_TAGS
    else:
        raise ValueError("unknown schema: %r" % (schema,))
    if sorted(row.keys()) != sorted(keys):
        raise ValueError("%s: wrong key set" % schema)
    if row["action"] != "NONE":
        raise ValueError("%s: action must be NONE" % schema)
    if "leg_adjust_pp" in row and not _is_zero(row["leg_adjust_pp"]):
        raise ValueError("%s: leg_adjust_pp must be 0" % schema)
    if "stake_change_usd" in row and not _is_zero(row["stake_change_usd"]):
        raise ValueError("%s: stake_change_usd must be 0" % schema)
    if not isinstance(row["tags"], list):
        raise ValueError("%s: tags must be a list" % schema)
    for tag in row["tags"]:
        if tag not in tagset:
            raise ValueError("%s: unknown tag %r" % (schema, tag))
    if schema == LEG_SCHEMA:
        if row["cls"] not in CLASSES:
            raise ValueError("leg: unknown class %r" % (row["cls"],))
        if row["tree"] is not None and (not row["tags"] or row["tags"][0] not in DIR_TAGS):
            raise ValueError("leg: a passing-tree leg must lead with a direction tag")
    if schema == SLATE_SCHEMA and row["dir_tag"] not in DIR_TAGS:
        raise ValueError("slate: dir_tag is not a direction tag")
    return row


def run(direction_rows, tickets, slate_date):
    """Full pass. `tickets` is every receipt of the slate, in file order."""
    tickets = [t for t in tickets if isinstance(t, dict) and "legs" in t]
    dindex = build_direction_index(direction_rows)
    legs = tag_legs(tickets, dindex, slate_date)
    out = {
        "legs": legs,
        "tickets": ticket_rows(legs, tickets, slate_date),
        "slate": slate_rows(legs, tickets, slate_date),
    }
    for part in ("legs", "tickets", "slate"):
        for row in out[part]:
            validate_row(row)
    return out


# ---- input / output ---------------------------------------------------------
def load_json_values(path):
    """One JSON document, or JSON Lines. Returns a list of values."""
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    try:
        value = json.loads(text)
    except ValueError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return value if isinstance(value, list) else [value]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False))
            fh.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-313 shadow tagger (no actions)")
    ap.add_argument("--direction-shadow", required=True)
    ap.add_argument("--receipts", required=True, nargs="+")
    ap.add_argument("--slate-date", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)

    direction_rows = load_json_values(args.direction_shadow)
    tickets = []
    for path in args.receipts:               # keep the given order
        tickets.extend(load_json_values(path))
    out = run(direction_rows, tickets, args.slate_date)

    os.makedirs(args.out_dir, exist_ok=True)
    d = args.slate_date
    write_jsonl(os.path.join(args.out_dir, "shadow_legs_%s.jsonl" % d), out["legs"])
    write_jsonl(os.path.join(args.out_dir, "shadow_tickets_%s.jsonl" % d), out["tickets"])
    write_jsonl(os.path.join(args.out_dir, "shadow_slate_%s.jsonl" % d), out["slate"])
    print("legs %d, tickets %d, trees %d; every action is NONE"
          % (len(out["legs"]), len(out["tickets"]), len(out["slate"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
