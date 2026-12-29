#!/usr/bin/env python3
"""CLA-342 ticket rules and exposure: Python port of the corrected jq stages (fixed1).

NEVER RUN. This file was written in a runner that refuses python3. It has not
been executed, imported or tested. Treat every line as unverified until
test_cla342_rules.py passes against tests/expected_tickets_fixed.jsonl and
tests/expected_exposure_fixed.json.

Ports stage_rt_ticket_rules_fixed.jq (tickets) and stage_e_exposure_fixed.jq
(exposure). Shadow only: it reads feed and ticket rows and writes JSON.

Usage:
  python3 cla342_rules.py tickets --feed FEED.jsonl --tickets T1.jsonl [T2.jsonl ...] > out.jsonl
  python3 cla342_rules.py exposure --in out.jsonl > exposure.json

Ticket row: tag, d, stake, tgt, n, pp, placed, legs[{t, side, sa, sb}].
Feed row: CLA-247 row with schema == "cla247.nhl09.v1".
"""
import argparse
import json
import math
import re
import sys

KTEAM = {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"}
KT = ["ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET", "EDM",
      "FLA", "LA", "MIN", "MTL", "NSH", "NJ", "NYI", "NYR", "OTT", "PHI", "PIT",
      "SJ", "SEA", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WSH", "WPG"]
CLS = {"KXNHLPTS": "PLAYER", "KXNHLGOAL": "PLAYER", "KXNHLAST": "PLAYER",
       "KXNHLFIRSTGOAL": "PLAYER", "KXNHLGAME": "MONEYLINE",
       "KXNHLSPREAD": "PUCK_LINE", "KXNHLTEAMTOTAL": "TEAM_TOTAL",
       "KXNHLTOTAL": "TOTAL"}
CODE = {"PLAYER": "P", "TEAM_TOTAL": "TT", "PUCK_LINE": "PL", "TOTAL": "TO",
        "MONEYLINE": "ML"}
PAIR_TABLE = {
    "PL-|TT+|same": "OPPOSED", "PL-|TT+|diff": "ALIGNED", "TO-|TT+|na": "OPPOSED",
    "PL-|TO-|na": "NEUTRAL", "TT+|TT+|diff": "OPPOSED_MILD",
    "P-|TT+|same": "OPPOSED", "P+|TT+|same": "ALIGNED", "P-|TO-|na": "ALIGNED",
    "P+|TO-|na": "OPPOSED", "P-|PL-|same": "ALIGNED", "P+|PL-|same": "OPPOSED",
}
FEED_SCHEMA = "cla247.nhl09.v1"


def kteam(c):
    return KTEAM.get(c, c)


def jround(x):
    """jq round: half away from zero (Python round is half to even)."""
    return math.floor(abs(x) + 0.5) * (1.0 if x >= 0 else -1.0)


def r3(x):
    return None if x is None else jround(x * 1000) / 1000


def up(s):
    """jq ascii_upcase then drop everything outside A to Z."""
    s = "".join(chr(ord(ch) - 32) if "a" <= ch <= "z" else ch for ch in s)
    return re.sub("[^A-Z]", "", s)


def nk(name):
    """First initial plus the remaining words, letters A to Z only."""
    w = name.split(" ")
    return up(w[0][0:1] + "".join(w[1:]))


def jkey(v):
    """Sort key matching jq order for null against one other type."""
    return (0, 0) if v is None else (1, v)


def code(leg):
    pre = CODE.get(leg["cl"])
    if pre is None:
        return "OT"
    return pre + ("+" if leg["side"] == "yes" else "-")


def ptype(a, b):
    if a["cl"] == "PLAYER" and b["cl"] == "PLAYER":
        if a["team"] is None or b["team"] is None:
            return "UNMEASURED"
        if a["team"] != b["team"]:
            return "CROSS_TEAM_NEUTRAL"
        if a["side"] != b["side"]:
            return "OPPOSED"
        if a["grp"] == b["grp"]:
            return "ALIGNED_SAME_GROUP"
        return "ALIGNED_SAME_TEAM"
    if a["team"] is None or b["team"] is None:
        rel = "na"
    elif a["team"] == b["team"]:
        rel = "same"
    else:
        rel = "diff"
    k = "|".join(sorted([code(a), code(b)])) + "|" + rel
    return PAIR_TABLE.get(k, "UNMEASURED")


def build_index(feed):
    """Player key table, ambiguous keys, team edge table."""
    pk0 = {}
    for r in feed:
        team = kteam(r["team"])
        keys = {team + nk(r["name_key"])}
        if r.get("player") is not None:
            keys.add(team + nk(r["player"]))
        for k in keys:
            pk0.setdefault(k, []).append(r)
    pk, amb = {}, set()
    for k, rows in pk0.items():
        names = {}
        for r in rows:
            names.setdefault(r["name_key"], r)
        if len(names) == 1:
            pk[k] = next(iter(names.values()))
        else:
            amb.add(k)
    te = {}
    for r in feed:
        te[kteam(r["team"])] = {"e": r.get("team_edge"), "o": kteam(r.get("opp") or "")}
    return pk, amb, te


def build_leg(l, pk, amb, te):
    p = l["t"].split("-")
    ser = p[0]
    if not ser.startswith("KXNHL"):
        return None
    cl = CLS.get(ser, "OTHER")
    gm = p[1] if len(p) > 1 else ""
    pair = gm[7:]
    m = re.findall("[A-Z]+", p[2] if len(p) > 2 else "")
    sub = m[0] if m else None
    subs = sub or ""
    cands = [c for c in KT if subs.startswith(c) and (pair.startswith(c) or pair.endswith(c))]
    tk = sorted(cands, key=len)[-1] if cands else None
    r = pk.get(subs) if cl == "PLAYER" else None
    if cl == "PLAYER":
        team = tk if tk else (kteam(r["team"]) if r else None)
    elif cl == "TOTAL":
        team = None
    elif cl == "OTHER":
        team = tk
    else:
        team = sub
    sa, sb = l.get("sa"), l.get("sb")
    quoted = sa is not None and sb is not None
    mid = r3((sa + sb) / 2) if quoted else None
    wide = ((sa - sb) >= 0.0499) if quoted else None
    if team is None:
        infeed = None
    else:
        x = te.get(team)
        infeed = x is not None and (pair == team + x["o"] or pair == x["o"] + team)
    edge = te[team]["e"] if infeed is True else None
    if cl != "PLAYER":
        fm = None
    elif r:
        fm = "found"
    elif subs in amb:
        fm = "ambiguous"
    else:
        fm = "missing"
    if cl != "PLAYER":
        grp = None
    elif r is None or r.get("ozs_tercile") is None:
        grp = (team or "UNK") + ":U:" + (sub or "?")
    elif r.get("pos_group") == "D":
        grp = team + ":D"
    else:
        grp = team + ":F" + ["L", "M", "H"][int(r["ozs_tercile"])]
    side = l.get("side")
    pos_group = r.get("pos_group") if r else None
    ozs_label = r.get("ozs_label") if r else None
    w1 = (cl == "PLAYER" and side == "no" and pos_group == "F" and ozs_label == "low"
          and sa is not None and sa >= 0.8999 and wide is False)
    if edge is None or cl in ("PLAYER", "TOTAL", "OTHER"):
        w3 = None
    elif -0.03 < edge < 0.03:
        w3 = "FLAT"
    else:
        s = (1 if side == "yes" else -1) * (1 if edge >= 0.03 else -1)
        w3 = "WITH_EDGE" if s > 0 else "AGAINST_EDGE"
    if cl == "PLAYER" and side == "yes":
        verdict = "BLOCK_YES_NOT_PROT"
    elif cl == "PLAYER":
        verdict = "BLOCK_PLAYER_NO_CEILING"
    elif mid is None:
        verdict = "HOLD_NO_QUOTE"
    elif cl == "OTHER":
        verdict = "UNCLASSIFIED_SERIES"
    elif wide:
        verdict = "HOLD_WIDE_QUOTE"
    else:
        verdict = "OK_OZS_NEUTRAL"
    if cl == "PLAYER" and side == "no":
        if mid is None:
            reopened = "NO_QUOTE"
        elif wide:
            reopened = "WIDE_QUOTE"
        elif sa < 0.8999:
            reopened = "BELOW_90"
        else:
            reopened = "ELIGIBLE"
    else:
        reopened = None
    return {
        "t": l["t"], "ser": ser, "cl": cl, "side": side, "ask": sa, "bid": sb,
        "mid": mid, "wide": wide, "gm": gm, "gd": gm[0:7], "team": team,
        "team_in_feed": infeed, "feed_match": fm,
        "player": r.get("player") if r else None, "pos_group": pos_group,
        "ozs_idx": r.get("ozs_idx") if r else None, "ozs_label": ozs_label,
        "ozs_status": r.get("status") if r else None, "grp": grp, "team_edge": edge,
        "w1_low_ozs_fwd_no": w1, "w3": w3, "verdict": verdict,
        "if_reopened": reopened, "prob_delta": 0, "action": "none",
    }


def build_ticket(t, pk, amb, te):
    legs_in = t.get("legs") or []
    skip = sum(1 for l in legs_in if not l["t"].split("-")[0].startswith("KXNHL"))
    L = [x for x in (build_leg(l, pk, amb, te) for l in legs_in) if x is not None]
    pairs = []
    for i in range(len(L)):
        for j in range(i + 1, len(L)):
            if L[i]["gm"] == L[j]["gm"]:
                pairs.append({"a": L[i]["t"], "b": L[j]["t"], "gm": L[i]["gm"],
                              "type": ptype(L[i], L[j])})
    by_grp = {}
    for x in L:
        if x["cl"] == "PLAYER":
            by_grp[x["grp"]] = by_grp.get(x["grp"], 0) + 1
    gs = [{"grp": g, "n": n} for g, n in sorted(by_grp.items()) if n > 1]
    by_team = {}
    for x in L:
        if x["cl"] == "PLAYER" and x["team"] is not None:
            k = (x["gm"], x["team"])
            by_team[k] = by_team.get(k, 0) + 1
    ts = [{"gm": k[0], "team": k[1], "n": n} for k, n in sorted(by_team.items()) if n > 2]
    mids = [x["mid"] for x in L if x["mid"] is not None]
    miss = 0
    for v in mids:
        miss = miss + (1 - v)
    prod = 1
    for v in mids:
        prod = prod * v
    flags = []
    if any(x["verdict"] == "BLOCK_YES_NOT_PROT" for x in L):
        flags.append("L1_YES_PLAYER_NOT_PROT")
    if any(x["verdict"] == "BLOCK_PLAYER_NO_CEILING" for x in L):
        flags.append("L2_PLAYER_NO_CEILING")
    if gs:
        flags.append("L3_DEPLOYMENT_GROUP_STACK")
    if any(pr["type"] == "OPPOSED" for pr in pairs):
        flags.append("L4_OPPOSED_PAIR")
    if ts:
        flags.append("L5_TEAM_SKATER_LEGS_OVER_2")
    if any(x["wide"] is True for x in L):
        flags.append("L6_WIDE_QUOTE")
    if any(x["ask"] is not None and x["ask"] < 0.8499 for x in L):
        flags.append("L7_NHL_LEG_BELOW_85")
    if t.get("pp") is not True:
        flags.append("L8_PROTECTED_PICKS_OFF")
    if any(x["cl"] == "PLAYER" and x["feed_match"] != "found" for x in L):
        flags.append("L9_PLAYER_NOT_IN_FEED")
    if any(x["mid"] is None for x in L):
        flags.append("L10_NO_QUOTE")
    return {
        "schema": "cla342.ticket.v1", "stage_rev": "fixed1", "slate": t.get("d"),
        "tag": t.get("tag"), "stake": t.get("stake"), "target_multiple": t.get("tgt"),
        "legs_total": t.get("n"), "protected_picks": t.get("pp"),
        "nhl_legs": len(L), "non_nhl_legs_skipped": skip,
        "nhl_games": len({x["gm"] for x in L}),
        "legs_off_feed": sum(1 for x in L if x["team"] is not None and x["team_in_feed"] is False),
        "nhl_exp_miss": r3(miss), "nhl_all_hit_product": r3(prod), "flags": flags,
        "watches": {"w1": sum(1 for x in L if x["w1_low_ozs_fwd_no"]),
                    "w3_against": sum(1 for x in L if x["w3"] == "AGAINST_EDGE"),
                    "w3_with": sum(1 for x in L if x["w3"] == "WITH_EDGE")},
        "same_game_pairs": pairs, "group_stacks": gs, "team_stacks": ts,
        "legs": L, "shadow_only": True,
    }


def run_tickets(rows):
    """rows: feed rows and ticket rows in any order. Returns ticket-stage rows."""
    feed = [r for r in rows if r.get("schema") == FEED_SCHEMA]
    pk, amb, te = build_index(feed)
    return [build_ticket(t, pk, amb, te) for t in rows if t.get("tag") is not None]


def _money(x):
    return jround(x * 100) / 100


def run_exposure(tickets):
    """tickets: ticket-stage rows for one receipt date. Returns one object."""
    D = 0
    for t in tickets:
        D = D + (t.get("stake") or 0)

    def share(s):
        return (jround((s / D) * 1000) / 1000) if D > 0 else None

    groups = {}
    for t in tickets:
        for l in t["legs"]:
            k = (l["t"], jkey(l.get("side")))
            groups.setdefault(k, []).append((l, t.get("stake") or 0))
    legs = []
    for k in sorted(groups):
        g = groups[k]
        first = g[0][0]
        s = 0
        for _, st in g:
            s = s + st
        asks = [l["ask"] for l, _ in g if l.get("ask") is not None]
        sh = share(s)
        legs.append({
            "t": first["t"], "side": first.get("side"), "cl": first.get("cl"),
            "gm": first.get("gm"), "ask": first.get("ask"),
            "ask_min": min(asks) if asks else None,
            "ask_max": max(asks) if asks else None,
            "team_edge": first.get("team_edge"), "w3": first.get("w3"),
            "tickets": len(g), "dollars": _money(s), "share": sh,
            "flag": "E1_LEG_OVER_25PCT_OF_DAY" if sh is not None and sh > 0.25 else None,
        })
    legs.sort(key=lambda x: 0 - x["dollars"])
    by_game = {}
    for t in tickets:
        for gm in sorted({l["gm"] for l in t["legs"]}):
            by_game.setdefault(gm, []).append(t.get("stake") or 0)
    games = []
    for gm in sorted(by_game):
        s = 0
        for st in by_game[gm]:
            s = s + st
        sh = share(s)
        games.append({
            "gm": gm, "tickets": len(by_game[gm]), "dollars": _money(s), "share": sh,
            "flag": "E2_GAME_OVER_50PCT_OF_DAY" if sh is not None and sh > 0.5 else None,
        })
    nhl = 0
    for t in tickets:
        if (t.get("nhl_legs") or 0) > 0:
            nhl = nhl + (t.get("stake") or 0)
    return {
        "schema": "cla342.exposure.v1", "stage_rev": "fixed1",
        "slate": tickets[0].get("slate") if tickets else None,
        "tickets": len(tickets),
        "tickets_with_nhl": sum(1 for t in tickets if (t.get("nhl_legs") or 0) > 0),
        "dollars": _money(D), "dollars_with_nhl": _money(nhl),
        "legs": legs, "games": games, "shadow_only": True,
    }


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False)


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-342 shadow ticket rules and exposure (never run).")
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("tickets", help="feed rows plus ticket rows to ticket-stage rows")
    a.add_argument("--feed", required=True)
    a.add_argument("--tickets", required=True, nargs="+")
    b = sp.add_parser("exposure", help="ticket-stage rows to one exposure object")
    b.add_argument("--in", dest="inp", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "tickets":
        rows = read_jsonl(args.feed)
        for path in args.tickets:
            rows = rows + read_jsonl(path)
        for row in run_tickets(rows):
            sys.stdout.write(dump(row) + "\n")
    else:
        sys.stdout.write(dump(run_exposure(read_jsonl(args.inp))) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
