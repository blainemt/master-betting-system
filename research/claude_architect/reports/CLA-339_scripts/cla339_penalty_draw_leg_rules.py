#!/usr/bin/env python3
"""CLA-339 NHL-06 leg-selection rule and lint stage (shadow only).

NOT EXECUTED. python3 is refused in the research runner that wrote this file.
The reference implementation is stage_r_rules_fixed.jq (run inline with jq);
this is a line-by-line port. Expected outputs: tests/out_stage_r_fixed.jsonl.

Usage:
    python3 cla339_penalty_draw_leg_rules.py --games G.jsonl --tickets T.jsonl --out OUT.jsonl

Inputs
    games:   cla244.nhl06.v1 rows with row_type == "game" (slate_date, home, away,
             home_games, away_games, xo_idx_home, xo_idx_away, game_idx).
    tickets: one JSON object per line: tag, stake, tm, legs[{ticker, side, ask, bid}].
Output rows (schema cla339.nhl06_rules.v1.1): leg, ticket, game_exposure, summary.
The stage never changes a probability or a stake: prob_adjustment is 0 and
action is LOG_ONLY on every row. No database, no network.
"""
import argparse
import json
import math
import re

SCHEMA = "cla339.nhl06_rules.v1.1"
LEG_CAP = 0.25
GAME_CAP = 0.35
KAL = {"NJD": "NJ", "SJS": "SJ", "LAK": "LA", "TBL": "TB"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
PAIR_TABLE = {
    "TEAM_FLOOR_YES+TEAM_FLOOR_YES:D": ("NEG", -1.5),
    "TEAM_FLOOR_YES+TOTAL_NO:D": ("NEG", -1.4),
    "SPREAD_NO+TEAM_FLOOR_YES:D": ("POS", 5.9),
    "SPREAD_NO+TEAM_FLOOR_YES:S": ("NEG", -3.5),
    "SPREAD_NO+SPREAD_NO:D": ("NEG", -4.0),
    "SPREAD_NO+SPREAD_NO:S": ("NESTED", None),
    "SPREAD_NO+TOTAL_NO:D": ("NEUTRAL", 0.6),
    "TEAM_CEILING_NO+TOTAL_NO:D": ("POS", 3.5),
    "TEAM_CEILING_NO+TEAM_FLOOR_YES:S": ("NEG", -1.7),
    "TEAM_CEILING_NO+TEAM_FLOOR_YES:D": ("NEUTRAL", -0.2),
    "GAME_YES+TEAM_FLOOR_YES:S": ("POS", 8.1),
    "GAME_YES+SPREAD_NO:D": ("NESTED", 9.9),
    "GAME_YES+GAME_YES:D": ("CONTRADICTORY", None),
    "TEAM_FLOOR_YES+TEAM_FLOOR_YES:S": ("NESTED", None),
    "TEAM_CEILING_NO+TEAM_CEILING_NO:S": ("NESTED", None),
    "TOTAL_NO+TOTAL_NO:D": ("NESTED", None),
    "PLAYER_NO+PLAYER_NO:S": ("CLUSTER", None),
}
MEASURED_RUNG = {"TEAM_FLOOR_YES": 2, "TEAM_CEILING_NO": 6, "SPREAD_NO": 3, "TOTAL_NO": 10}


def kal(code):
    return KAL.get(code, code)


def tok(d):
    return d[2:4] + MONTHS[int(d[5:7]) - 1] + d[8:10]


def jq_round(x):
    """jq round(): half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def num(x):
    """Print whole floats the way jq does (2.0 -> 2)."""
    if isinstance(x, float) and x == int(x):
        return int(x)
    return x


def r4(x):
    return None if x is None else num(jq_round(x * 10000) / 10000 + 0)


def r2(x):
    return num(jq_round(x * 100) / 100 + 0)


def fx(v, lo, hi):
    if v is None:
        return "UNKNOWN"
    if v <= lo:
        return "LOW"
    if v >= hi:
        return "HIGH"
    return "MID"


def to_int(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def parse_ticker(t):
    p = t.split("-")
    ser = p[0]
    part = lambda i: p[i] if len(p) > i else None
    if not ser.startswith("KXNHL"):
        q = {"nhl": False, "fam": None, "tm": None, "k": None}
    elif ser == "KXNHLTOTAL":
        q = {"nhl": True, "fam": "TOTAL", "tm": None, "k": to_int(part(2))}
    elif ser == "KXNHLGAME":
        q = {"nhl": True, "fam": "GAME", "tm": part(2), "k": None}
    elif ser in ("KXNHLSPREAD", "KXNHLTEAMTOTAL"):
        m = re.match(r"^([A-Z]+)([0-9]+)$", part(2) or "")
        if m:
            q = {"nhl": True, "fam": "SPREAD" if ser == "KXNHLSPREAD" else "TEAMTOTAL",
                 "tm": m.group(1), "k": int(m.group(2))}
        else:
            q = {"nhl": True, "fam": "OTHER", "tm": None, "k": None}
    elif re.match(r"^KXNHL(PTS|GOAL|AST|SOG)", ser):
        q = {"nhl": True, "fam": "PLAYER", "tm": None, "k": to_int(part(3)), "who": part(2) or ""}
    else:
        q = {"nhl": True, "fam": "OTHER", "tm": None, "k": None}
    q["ser"] = ser
    q["gk"] = part(1)
    return q


def classify(fam, side, k):
    if fam == "TEAMTOTAL":
        if side == "yes":
            return "TEAM_FLOOR_YES" if (2 if k is None else k) <= 2 else "TEAM_TAIL_YES"
        return "TEAM_CEILING_NO" if (6 if k is None else k) >= 5 else "TEAM_LOW_NO"
    if fam == "OTHER" or fam is None:
        return "OTHER"
    return fam + "_" + side.upper()


def feature(cl, xi, xe, gi):
    if re.match(r"^(TEAM|PLAYER)", cl):
        return xi, 1, 0.92, 1.08, 0.118
    if re.match(r"^(SPREAD|GAME)", cl):
        return xe, 0, -0.15, 0.15, 0.143
    if cl.startswith("TOTAL"):
        return gi, 1, 0.94, 1.06, 0.094
    return None, 0, 0, 0, 1


def annotate_leg(leg, games):
    q = parse_ticker(leg["ticker"])
    side = (leg.get("side") or "yes").lower()
    if not q["nhl"]:
        return {"nhl": False}
    g = games.get(q["gk"] or "")
    cl = classify(q["fam"], side, q["k"])
    sd = None
    if g is not None:
        if q["tm"] is not None:
            sd = "home" if kal(g["home"]) == q["tm"] else "away" if kal(g["away"]) == q["tm"] else None
        elif q["fam"] == "PLAYER":
            cands = [("home", kal(g["home"])), ("away", kal(g["away"]))]
            cands = [c for c in cands if q["who"].startswith(c[1])]
            cands.sort(key=lambda c: -len(c[1]))
            sd = cands[0][0] if cands else None
    ok = g is not None and g["home_games"] >= 10 and g["away_games"] >= 10
    xi = xo = None
    if ok and sd is not None:
        xi = g["xo_idx_home"] if sd == "home" else g["xo_idx_away"]
        xo = g["xo_idx_away"] if sd == "home" else g["xo_idx_home"]
    xe = None if xi is None or xo is None else xi - xo
    gi = g["game_idx"] if ok else None
    v, c, lo, hi, sdv = feature(cl, xi, xe, gi)
    raw = fx(v, lo, hi)
    pos = "_YES" in cl
    if q["tm"] is not None:
        team = q["tm"]
    elif sd == "home":
        team = kal(g["home"])
    elif sd == "away":
        team = kal(g["away"])
    else:
        team = None
    if cl == "OTHER":
        elig = "UNCLASSIFIED_SERIES"
    elif cl == "PLAYER_YES" and "PROT" not in q["ser"]:
        elig = "BLOCK_NO_PROT_SERIES"
    elif cl == "PLAYER_NO":
        elig = "BLOCK_PLAYER_NO_CEILING"
    else:
        elig = "ELIGIBLE"
    if raw == "UNKNOWN":
        flag = "UNKNOWN"
    elif raw == "MID":
        flag = "NEUTRAL"
    elif (raw == "HIGH") == pos:
        flag = "FAVOURABLE"
    else:
        flag = "ADVERSE"
    ask = leg.get("ask")
    if ask is None:
        ask = leg.get("side_ask")
    bid = leg.get("bid")
    if bid is None:
        bid = leg.get("side_bid")
    return {
        "nhl": True, "leg": leg["ticker"] + ":" + side, "ticker": leg["ticker"], "side": side,
        "series": q["ser"], "leg_class": cl, "rung": q["k"], "team": team, "game_key": q["gk"],
        "game_known": g is not None, "eligibility": elig, "xi_team": r4(xi), "xi_opp": r4(xo),
        "pp_edge": r4(xe), "game_idx": r4(gi), "pp_raw": raw, "pp_flag": flag,
        "tiebreak_s": None if v is None else r4((1 if pos else -1) * (v - c) / sdv),
        "prob_adjustment": 0, "action": "LOG_ONLY", "ask": ask, "bid": bid,
    }


def classify_pair(a, b):
    same = a["team"] is not None and a["team"] == b["team"]
    key = "+".join(sorted([a["leg_class"], b["leg_class"]])) + (":S" if same else ":D")
    pair_class, gap = PAIR_TABLE.get(key, ("UNMEASURED", None))
    measured = all(
        (x["rung"] == MEASURED_RUNG[x["leg_class"]]) if x["leg_class"] in MEASURED_RUNG else True
        for x in (a, b))
    return {"a": a["leg"], "b": b["leg"], "pair_class": pair_class,
            "joint_gap_pp": gap if measured else None, "rungs_measured": measured}


def jq_group(rows, key):
    """group_by(key): groups sorted by key, original order inside a group."""
    out = {}
    for r in rows:
        out.setdefault(key(r), []).append(r)
    return [out[k] for k in sorted(out, key=lambda k: (k is not None, k))]


def lint_ticket(t, slate):
    legs = t["legs"]
    pairs = [classify_pair(legs[i], legs[j])
             for i in range(len(legs)) for j in range(i + 1, len(legs))
             if legs[i]["game_key"] is not None and legs[i]["game_key"] == legs[j]["game_key"]]
    blocked = [{"leg": x["leg"], "eligibility": x["eligibility"]} for x in legs if x["eligibility"] != "ELIGIBLE"]
    stack = [grp[0]["game_key"] for grp in jq_group(legs, lambda x: x["game_key"]) if len(grp) >= 3]
    count = lambda c: sum(1 for p in pairs if p["pair_class"] == c)
    warn = bool(blocked) or count("NEG") + count("NESTED") + count("CONTRADICTORY") > 0 \
        or bool(stack) or t["duplicate_legs"] > 0
    return {
        "schema_version": SCHEMA, "row_type": "ticket", "slate_date": slate, "tag": t["tag"],
        "stake": t["stake"], "stake_missing": t["stake_missing"], "target_multiple": t["target_multiple"],
        "n_legs": t["n_legs"], "n_nhl_legs": len(legs), "duplicate_legs": t["duplicate_legs"],
        "nhl_legs": [x["leg"] for x in legs], "blocked_legs": blocked, "same_game_pairs": pairs,
        "neg_pairs": count("NEG"), "nested_pairs": count("NESTED"),
        "contradictory_pairs": count("CONTRADICTORY"), "game_stack": stack,
        "adverse_legs": [x["leg"] for x in legs if x["pp_flag"] == "ADVERSE"],
        "lint": "WARN" if warn else "OK", "action": "LOG_ONLY", "stake_change_usd": 0,
    }


def exposure_rows(tickets, day, slate):
    rows = []
    inst = [dict(x, tag=t["tag"], stake=t["stake"]) for t in tickets for x in t["legs"]]
    for grp in jq_group(inst, lambda x: x["leg"]):
        dollars = sum(x["stake"] for x in grp)
        asks = [x["ask"] for x in grp if x["ask"] is not None]
        row = dict(grp[0])
        for k in ("tag", "stake", "ask", "bid", "nhl"):
            row.pop(k, None)
        share = r4(dollars / day) if day > 0 else None
        over = (share or 0) > LEG_CAP
        row.update({
            "tickets": len(grp), "dollars": r2(dollars), "share_of_day": share,
            "ask_min": min(asks) if asks else None, "ask_max": max(asks) if asks else None,
            "schema_version": SCHEMA, "row_type": "leg", "slate_date": slate,
            "cap_flag": "LEG_SHARE_OVER_CAP" if over else None,
            "over_cap_dollars": r2(r2(dollars) - LEG_CAP * day) if over else 0,
        })
        rows.append(row)
    return rows


def game_exposure_rows(tickets, day, slate):
    inst = [{"gk": gk, "stake": t["stake"]}
            for t in tickets for gk in sorted({x["game_key"] for x in t["legs"]}, key=lambda k: (k is not None, k))]
    rows = []
    for grp in jq_group(inst, lambda x: x["gk"]):
        dollars = sum(x["stake"] for x in grp)
        share = r4(dollars / day) if day > 0 else None
        rows.append({
            "schema_version": SCHEMA, "row_type": "game_exposure", "slate_date": slate,
            "game_key": grp[0]["gk"], "tickets": len(grp), "dollars": r2(dollars), "share_of_day": share,
            "cap_flag": "GAME_SHARE_OVER_CAP" if (share or 0) > GAME_CAP else None,
        })
    return rows


def run(game_rows, ticket_rows):
    game_rows = [g for g in game_rows if g.get("row_type") == "game"]
    slate = game_rows[0]["slate_date"] if game_rows else None
    games = {tok(g["slate_date"]) + kal(g["away"]) + kal(g["home"]): g for g in game_rows}
    day = sum((t.get("stake") or 0) for t in ticket_rows)
    tickets = []
    for t in ticket_rows:
        raw = [a for a in (annotate_leg(l, games) for l in t["legs"]) if a["nhl"]]
        dd = []
        for x in raw:
            if not any(y["leg"] == x["leg"] for y in dd):
                dd.append(x)
        tickets.append({"tag": t.get("tag"), "stake": t.get("stake") or 0,
                        "stake_missing": t.get("stake") is None, "target_multiple": t.get("tm"),
                        "n_legs": len(t["legs"]), "duplicate_legs": len(raw) - len(dd), "legs": dd})
    out = exposure_rows(tickets, day, slate)
    out += [lint_ticket(t, slate) for t in tickets if t["legs"]]
    out += game_exposure_rows(tickets, day, slate)
    out.append({
        "schema_version": SCHEMA, "row_type": "summary", "slate_date": slate, "tickets": len(ticket_rows),
        "day_dollars": r2(day), "stake_missing_tickets": sum(1 for t in tickets if t["stake_missing"]),
        "nhl_tickets": sum(1 for t in tickets if t["legs"]), "leg_cap_share": LEG_CAP,
        "game_cap_share": GAME_CAP, "leg_cap_dollars": r2(LEG_CAP * day), "game_cap_dollars": r2(GAME_CAP * day),
    })
    return out


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", required=True)
    ap.add_argument("--tickets", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = run(read_jsonl(a.games), read_jsonl(a.tickets))
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
