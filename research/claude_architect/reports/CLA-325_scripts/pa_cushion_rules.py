#!/usr/bin/env python3
"""CLA-325 assists-leg cushion rules: class tagger, leg tags, ticket audit, day audit.

STATUS: NOT EXECUTED IN THIS RUNNER. Python is refused for Claude Architect
parallel workers, so this file is a desk-checked port of the jq stages that did
run (stage_a_class_tag_fixed.jq, stage_b1_leg_rows.jq, stage_b_ticket_audit.jq).
The jq outputs under tests/ are the reference. Run
`python3 -m unittest test_pa_cushion_rules -v` before trusting it.

Shadow only. Nothing here changes a probability, a stake or a leg list:
every row carries action "NONE", promoted False, leg_adjust_pp 0 and
max_stake_change_usd 0. It reads JSONL files handed to it and writes JSON.
It opens no database, places no order and imports nothing outside the
standard library.

Class definition (as-of 20-game assist mean m20 against the rung):
  side "no"                              -> NO_CEILING   (checked first)
  no feature row, m20 None or n20 < 8    -> UNVERIFIED
  rung 2: m20 >= 5.0 CORE, 4.0 <= m20 < 5.0 THIN, else BARE
  rung 4: m20 >= 7.5 CORE, 6.0 <= m20 < 7.5 THIN, else BARE
  rung 6: m20 >= 9.0 THIN, else BARE
  rung 8 and above: BARE

Known difference from the first jq run (stage_a_class_tag.jq): that program
tested the feature row before the side, so a NO leg without features came out
UNVERIFIED. No Dec 27 row is affected; two Dec 26 NO legs are.
"""

import argparse
import json
import math
import os
import sys

SCHEMA_RULES = "cla325.nba03.rules.v1"
SCHEMA_AUDIT = "cla325.nba03.audit.v1"

CLASSES = ["CORE", "THIN", "BARE", "UNVERIFIED", "NO_CEILING"]
LEG_TAGS = [
    "PA_NO_CEILING",
    "PA_NOT_PROT",
    "PA_PRICE_CUSHION_CONFLICT",
    "PA_MARKET_DISCOUNT",
    "PA_STALE_STATE",
    "PA_LOW_MINUTES",
    "PA_WIDE_QUOTE",
    "PA_UNDER_PROT_FLOOR_96",
]
TICKET_TAGS = ["PA_E2_WEAK_CAP", "PA_V5_NESTED_RUNG", "PA_V4_BAND", "PA_E3_TEAM_CAP"]
PLAYER_TAG = "PA_E1_PLAYER_DAY_CAP"

CLASS_RANK = {"CORE": 0, "THIN": 1, "BARE": 2, "UNVERIFIED": 3}  # anything else ranks 4
CLASS_RATE_REF = {
    ("CORE", 2): 0.974,
    ("CORE", 4): 0.962,
    ("THIN", 2): 0.884,
    ("THIN", 4): 0.872,
    ("THIN", 6): 0.875,
}
MONTHS = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}
ACCENTS = [("ć", "c"), ("č", "c"), ("ö", "o"), ("ū", "u"), ("é", "e")]

PRICE_FLOOR_CONFLICT = 0.90
PROT_FLOOR = 0.96
WIDE_QUOTE = 0.05
LOW_MINUTES = 26
MIN_GAMES = 8
CAP_CORE = 0.50
CAP_OTHER = 0.25


# ---------------------------------------------------------------- helpers

def c_round(v):
    """Round half away from zero, as C round() and jq `round` do."""
    f = math.floor(v)
    d = v - f
    if d > 0.5:
        return f + 1
    if d < 0.5:
        return f
    return f + 1 if v >= 0 else f


def r4(x):
    return c_round(x * 10000) / 10000


def r2(x):
    return c_round(x * 100) / 100


def jq_add(values):
    """jq `add`: left fold, None is the identity, empty list gives None."""
    acc = None
    for v in values:
        if v is None:
            continue
        acc = v if acc is None else acc + v
    return acc


def name_key(name):
    """Letters-only lower-case key. jq: five accent gsubs, ascii_downcase, strip non a-z."""
    s = name
    for a, b in ACCENTS:
        s = s.replace(a, b)
    out = []
    for ch in s:
        if "A" <= ch <= "Z":
            ch = chr(ord(ch) + 32)  # ASCII-only lower-casing, as ascii_downcase
        if "a" <= ch <= "z":
            out.append(ch)
    return "".join(out)


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


# ---------------------------------------------------------------- stage A

def load_features(rows):
    """Shadow-feed rows (cla230.nba03.v1 shape) -> dict keyed by name_key.

    A later row with the same key overwrites an earlier one, as in the jq.
    """
    feats = {}
    for r in rows:
        f = r.get("features") or {}
        prod = r.get("prod") or {}
        feats[name_key(r["player_name"])] = {
            "m20": f.get("m20"),
            "min20": f.get("min20"),
            "n20": f.get("n20"),
            "st": r.get("status"),
            "fl": r.get("flags"),
            "miss": r.get("team_games_missing"),
            "last": r.get("asof_last_game_date"),
            "pm": prod.get("projected_minutes"),
        }
    return feats


def cushion_class(side, rung, feat):
    if side == "no":
        return "NO_CEILING"
    if feat is None:
        return "UNVERIFIED"
    m20 = feat.get("m20")
    n20 = feat.get("n20")
    if m20 is None or n20 is None or n20 < MIN_GAMES:
        return "UNVERIFIED"
    if (rung == 2 and m20 >= 5) or (rung == 4 and m20 >= 7.5):
        return "CORE"
    if (rung == 2 and m20 >= 4) or (rung == 4 and m20 >= 6) or (rung == 6 and m20 >= 9):
        return "THIN"
    return "BARE"


def tag_legs(legs, feats):
    """Leg-slot rows {tag, stake, nl, tk, side, ask, bid, rung, pl, ...} -> rows with class."""
    out = []
    for leg in legs:
        s = feats.get(name_key(leg["pl"]))
        row = dict(leg)
        row["cls"] = cushion_class(leg.get("side"), leg.get("rung"), s)
        # jq `x // null` only replaces null and false; 0 is kept, so no `or` here
        row["m20"] = s["m20"] if s is not None else None
        row["min20"] = s["min20"] if s is not None else None
        row["n20"] = s["n20"] if s is not None else None
        row["stale"] = s["miss"] if s is not None else None
        row["last"] = s["last"] if s is not None else None
        row["pm"] = s["pm"] if s is not None else None
        out.append(row)
    return out


# ---------------------------------------------------------------- stage B1

def slate_date(token):
    """'26DEC27' -> '2026-12-27'."""
    return "20" + token[0:2] + "-" + (MONTHS.get(token[2:5]) or "") + "-" + token[5:7]


def leg_tags(side, prot, ask, cls, stale, min20, width):
    yes = side == "yes"
    tags = []
    if side == "no":
        tags.append("PA_NO_CEILING")
    if yes and not prot:
        tags.append("PA_NOT_PROT")
    if yes and ask is not None and ask >= PRICE_FLOOR_CONFLICT and cls in ("BARE", "UNVERIFIED"):
        tags.append("PA_PRICE_CUSHION_CONFLICT")
    if yes and cls == "CORE" and ask is not None and ask < PRICE_FLOOR_CONFLICT:
        tags.append("PA_MARKET_DISCOUNT")
    if stale is not None and stale >= 1:
        tags.append("PA_STALE_STATE")
    if min20 is not None and min20 < LOW_MINUTES:
        tags.append("PA_LOW_MINUTES")
    if width is not None and width >= WIDE_QUOTE:
        tags.append("PA_WIDE_QUOTE")
    if yes and ask is not None and ask < PROT_FLOOR:
        tags.append("PA_UNDER_PROT_FLOOR_96")
    return tags


def build_rule_rows(tagged):
    rows = []
    for t in tagged:
        parts = t["tk"].split("-")
        ev = parts[1]
        tok = parts[2]
        ask = t.get("ask")
        bid = t.get("bid")
        # width is rounded before any comparison: 0.94 - 0.89 is 0.04999999999999993 in floats
        width = None if (ask is None or bid is None) else r4(ask - bid)
        prot = "PROT" in t["tk"]
        m20 = t.get("m20")
        rung = t.get("rung")
        cls = t.get("cls")
        rows.append({
            "schema_version": SCHEMA_RULES,
            "mode": "shadow",
            "slate_date": slate_date(ev[0:7]),
            "ticket_tag": t.get("tag"),
            "ticker": t["tk"],
            "side": t.get("side"),
            "rung": rung,
            "player": t.get("pl"),
            "player_token": tok,
            "team": tok[0:3],
            "game_key": ev[7:],
            "ask": ask,
            "bid": bid,
            "mid": None if width is None else r4((ask + bid) / 2),
            "width": width,
            "tight": False if width is None else width < WIDE_QUOTE,
            "prot": prot,
            "m20": m20,
            "min20": t.get("min20"),
            "n20": t.get("n20"),
            "state_stale_games": t.get("stale"),
            "cushion_ratio": None if (m20 is None or rung is None or rung == 0) else r4(m20 / rung),
            "cushion_class": cls,
            "class_rate_ref": CLASS_RATE_REF.get((cls, rung)),
            "tags": leg_tags(t.get("side"), prot, ask, cls, t.get("stale"), t.get("min20"), width),
            "action": "NONE",
            "promoted": False,
            "leg_adjust_pp": 0,
            "max_stake_change_usd": 0,
        })
    return rows


# ---------------------------------------------------------------- stage B2

def _groups(rows, keyfn):
    """jq group_by: groups ordered by key, rows inside a group in input order."""
    d = {}
    for r in rows:
        d.setdefault(keyfn(r), []).append(r)
    return [d[k] for k in sorted(d)]


def _count(values, names):
    return {n: sum(1 for v in values if v == n) for n in names}


def _rank(cls):
    return CLASS_RANK.get(cls, 4)


def audit(rule_rows, tickets):
    L = list(rule_rows)
    # jq sort_by(.tag): null sorts before any string
    T = sorted(tickets, key=lambda t: (t.get("tag") is not None, t.get("tag") or ""))
    nt = len(T)
    tot = jq_add([t.get("stake") for t in T])
    if not nt or not tot:
        raise ValueError("audit needs at least one ticket with a stake")

    tk_out = []
    for t in T:
        g = [r for r in L if r["ticket_tag"] == t.get("tag")]
        weak = sum(1 for r in g if r["side"] == "yes" and r["cushion_class"] in ("BARE", "UNVERIFIED"))
        nest = sum(1 for grp in _groups(g, lambda r: (r["player_token"], r["side"])) if len(grp) > 1)
        band = sum(1 for grp in _groups(g, lambda r: r["player_token"])
                   if len(set(r["side"] for r in grp)) > 1)
        team_sizes = [len(grp) for grp in _groups(g, lambda r: (r["game_key"], r["team"]))]
        teamcap = sum(1 for n in team_sizes if n > 2)
        tags = []
        if weak > 1:
            tags.append("PA_E2_WEAK_CAP")
        if nest > 0:
            tags.append("PA_V5_NESTED_RUNG")
        if band > 0:
            tags.append("PA_V4_BAND")
        if teamcap > 0:
            tags.append("PA_E3_TEAM_CAP")
        tk_out.append({
            "tag": t.get("tag"),
            "n_legs": t.get("n_legs"),
            "stake": t.get("stake"),
            "assists_legs": len(g),
            "core": sum(1 for r in g if r["cushion_class"] == "CORE"),
            "thin": sum(1 for r in g if r["cushion_class"] == "THIN"),
            "bare": sum(1 for r in g if r["cushion_class"] == "BARE"),
            "unverified": sum(1 for r in g if r["cushion_class"] == "UNVERIFIED"),
            "no_ceiling": sum(1 for r in g if r["cushion_class"] == "NO_CEILING"),
            "weak_yes": weak,
            "max_team_legs": max(team_sizes) if team_sizes else 0,
            "tags": tags,
        })

    pl_out = []
    for grp in _groups(L, lambda r: (r["player_token"], r["side"])):
        tg = sorted(set(r["ticket_tag"] for r in grp))
        d = jq_add([t.get("stake") for t in T if t.get("tag") in tg])
        worst = None
        for r in grp:  # jq max_by keeps the last of equal maxima; ties are the same string
            if worst is None or _rank(r["cushion_class"]) >= _rank(worst):
                worst = r["cushion_class"]
        n = len(tg)
        ts = n / nt
        ds = d / tot
        if worst == "CORE":
            cap = ts > CAP_CORE or ds > CAP_CORE
        else:
            cap = ts > CAP_OTHER or ds > CAP_OTHER
        asks = [r["ask"] for r in grp]
        first = grp[0]
        pl_out.append({
            "player_token": first["player_token"],
            "player": first["player"],
            "team": first["team"],
            "side": first["side"],
            "tickets": n,
            "ticket_share": r4(ts),
            "dollars": r2(d),
            "dollar_share": r4(ds),
            "rungs": sorted(set(r["rung"] for r in grp)),
            "classes": sorted(set(r["cushion_class"] for r in grp)),
            "worst_class": worst,
            "min_ask": None if any(a is None for a in asks) else min(asks),  # jq min: null is smallest
            "tags": [PLAYER_TAG] if cap else [],
        })
    pl_out.sort(key=lambda p: (-p["tickets"], p["player_token"], p["side"]))

    all_leg_tags = [tag for r in L for tag in r["tags"]]
    all_ticket_tags = [tag for t in tk_out for tag in t["tags"]]
    dates = sorted(set(r["slate_date"] for r in L))
    distinct = _groups(L, lambda r: r["ticker"] + "|" + r["side"])
    return {
        "schema_version": SCHEMA_AUDIT,
        "mode": "shadow",
        "slate_date": dates[0] if dates else None,
        "tickets": tk_out,
        "players": pl_out,
        "summary": {
            "tickets": nt,
            "day_stake": r2(tot),
            "assists_tickets": sum(1 for t in tk_out if t["assists_legs"] > 0),
            "leg_slots": len(L),
            "distinct_legs": len(distinct),
            "slots_by_class": _count([r["cushion_class"] for r in L], CLASSES),
            "distinct_by_class": _count([grp[0]["cushion_class"] for grp in distinct], CLASSES),
            "leg_tag_slots": _count(all_leg_tags, LEG_TAGS),
            "ticket_tag_counts": _count(all_ticket_tags, TICKET_TAGS),
            "player_sides": len(pl_out),
            "player_day_cap": sum(1 for p in pl_out if p["tags"]),
        },
    }


# ---------------------------------------------------------------- CLI

def run(legs_path, features_path, tickets_path, out_dir):
    feats = load_features(read_jsonl(features_path))
    tagged = tag_legs(read_jsonl(legs_path), feats)
    rows = build_rule_rows(tagged)
    result = audit(rows, read_jsonl(tickets_path))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "tagged.jsonl"), "w", encoding="utf-8") as fh:
        for r in tagged:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(out_dir, "shadow_rules.jsonl"), "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(out_dir, "audit.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-325 assists cushion rules (shadow only)")
    ap.add_argument("--legs", required=True, help="JSONL of assists leg-slots: tag, stake, nl, tk, side, ask, bid, rung, pl")
    ap.add_argument("--features", required=True, help="JSONL shadow feed with player_name and features.m20/min20/n20")
    ap.add_argument("--tickets", required=True, help="JSONL of every ticket of the day: tag, stake, n_legs")
    ap.add_argument("--out", required=True, help="output directory (tagged.jsonl, shadow_rules.jsonl, audit.json)")
    args = ap.parse_args(argv)
    result = run(args.legs, args.features, args.tickets, args.out)
    json.dump(result["summary"], sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
