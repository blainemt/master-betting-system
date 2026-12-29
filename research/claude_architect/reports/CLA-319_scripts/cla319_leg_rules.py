#!/usr/bin/env python3
"""CLA-319 leg rules: shadow tagger for NFL scoring-channel legs.

NEVER EXECUTED. The runner refused every python3 form on 2026-12-27, so this file
is a port of the jq stages that did run (s1_team_ctx_2026w16.jq, s2_tagger_step1_v2.jq,
s2_tagger_v2.jq). Run test_cla319_leg_rules.py before relying on it.

Research / shadow only. It reads ticket receipts and context rows and returns tags.
It places nothing, opens no database and changes no price.
Standard library only.
"""
import json
import math

SCHEMA = "cla319.v1.1"
KALSHI_TEAMS = ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN",
                "DET", "GB", "HOU", "IND", "JAC", "JAX", "KC", "LV", "LAC", "LAR", "LA",
                "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB",
                "TEN", "WAS", "WSH"]
ALIAS = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}
# Residual correlations measured in the report (week-clustered, 2022-2026).
RHO = {"D1": -0.234, "D2": -0.104, "D3": 0.066, "D4": 0.1}
# Share of team-games with 1+ passing touchdown by implied team total band, seasons 2020-2025.
BAND_P_PRE2026 = {"0": 0.6102, "1": 0.6575, "2": 0.6676, "3": 0.7298, "4": 0.7916,
                  "5": 0.8208, "6": 0.8645, "7": 0.8856, "8": 0.9222}
SCORING_MARKS = ("_TD", "GAME_TOTAL", "TEAM_TOTAL", "SPREAD")


def r4(x):
    """jq round at four decimals (half away from zero)."""
    return math.copysign(math.floor(abs(x) * 10000 + 0.5), x) / 10000


def _alt(*vals):
    """jq's // operator: first value that is neither None nor False."""
    for v in vals:
        if v is not None and v is not False:
            return v
    return None


# ---------------------------------------------------------------- team code
def game_teams(gm):
    for a in KALSHI_TEAMS:
        for b in KALSHI_TEAMS:
            if a + b == gm:
                return [a, b]
    return None


def kteam_old(gm, pc):
    """First-version parser, kept as the fallback for unknown game codes."""
    if len(gm) >= 5 and (gm.startswith(pc[0:3]) or gm.endswith(pc[0:3])):
        return pc[0:3]
    if gm.startswith(pc[0:2]) or gm.endswith(pc[0:2]):
        return pc[0:2]
    return None


def kteam(gm, pc):
    """Kalshi team code of a player or line code inside a game code.

    SFKALLEN10 in SFKC -> SF; NENHARRY1 in NENYJ -> NE (the old parser said NEN).
    """
    g = game_teams(gm)
    if g is None:
        return kteam_old(gm, pc)
    cands = [c for c in g if pc.startswith(c)]
    if not cands:
        return None
    return sorted(cands, key=len)[-1]


# ---------------------------------------------------------------- leg class
def classify(leg):
    ser, side = leg["ser"], leg["side"]
    thr = leg["tk"].split("-")[-1]
    if ser.startswith("KXNFLPASSTDS"):
        if side != "yes":
            return "QB_PASS_TD_NO"
        return "QB_PASS_TD_FLOOR" if thr == "1" else "QB_PASS_TD_FLOOR_2PLUS"
    if ser == "KXNFLTD":
        if side == "yes":
            return "YES_TD"
        return "NO_TD_1" if thr == "1" else "NO_TD_2PLUS"
    if ser.startswith("KXNFLRSHYDS"):
        return "RUSH_FLOOR" if side == "yes" else "RUSH_NO"
    if ser.startswith("KXNFLREC"):
        return "REC_FLOOR" if side == "yes" else "REC_NO"
    if ser.startswith("KXNFLPASSYDS"):
        return "QB_YDS_FLOOR" if side == "yes" else "QB_YDS_NO"
    if ser == "KXNFLTOTAL":
        return "GAME_TOTAL_" + side.upper()
    if ser == "KXNFLSPREAD":
        return "SPREAD_" + side.upper()
    if ser == "KXNFLTEAMTOTAL":
        return "TEAM_TOTAL_" + side.upper()
    return "NFL_OTHER"


# ---------------------------------------------------------------- red-zone flags
def rz_flags(f, status):
    """Topic tags from a CLA-224 shadow row's features. Tag only: no rule acts on them."""
    out = []
    conc, orz = f.get("rz_conc"), f.get("opp_rz")
    oi5, est = f.get("opp_i5"), f.get("rz_snap_share_est")
    if conc is not None and conc >= 1.25 and orz is not None and orz >= 3:
        out.append("RZ_HEAVY")
    if conc is not None and conc <= 0.8:
        out.append("RZ_LIGHT")
    if oi5 is not None and oi5 >= 2:
        out.append("I5_ROLE")
    if est is not None and est >= 0.6:
        out.append("TWIN_HI")
    if status == "OK_PROXY_STALE":
        out.append("STALE")
    return out


# ---------------------------------------------------------------- team context
def itt_band(itt):
    return str(max(0, min(8, math.floor((itt - 13) / 2))))


def team_passtd_context(prior_games, itt, lookup=None):
    """As-of passing-touchdown context for one team.

    prior_games: that team's earlier games, oldest first, each {"ptd": passing TDs,
    "rtd": rushing TDs}. Only the last eight are used; fewer than four gives None.
    The target game must not be in the list.
    """
    lookup = BAND_P_PRE2026 if lookup is None else lookup
    pr = prior_games[-8:]
    if len(pr) < 4 or itt is None:
        return None
    rtd = sum(g["rtd"] for g in pr)
    ptd = sum(g["ptd"] for g in pr)
    rsh = (rtd + 3.2) / (rtd + ptd + 8)          # shrunk toward 0.4 with weight 8
    p8 = sum(1 for g in pr if g["ptd"] >= 1) / len(pr)
    band = itt_band(itt)
    p_band = lookup[band]
    flags = []
    if rsh >= 0.45:
        flags.append("RZ_RUN_TILT")
    if rsh < 0.35:
        flags.append("RZ_PASS_TILT")
    if p8 < 0.75:
        flags.append("PASS_TD_GAPS")
    if p_band < 0.85:
        flags.append("BAND_UNDER_85")
    return {"band": band, "itt_lo": 13 + 2 * int(band), "p_band": p_band, "n8": len(pr),
            "rtd8": rtd, "ptd8": ptd, "rsh": r4(rsh), "p8": r4(p8), "flags": flags}


# ---------------------------------------------------------------- receipts
def reduce_receipt(r):
    legs = []
    for l in (r.get("legs") or []):
        tk = _alt(l.get("ticker"), l.get("market_ticker"))
        legs.append({"tk": tk, "ser": _alt(l.get("series"), tk.split("-")[0]),
                     "side": _alt(l.get("side"), "yes"), "ask": l.get("side_ask")})
    return {"tag": r.get("tag"), "slate": _alt(r.get("slate_date")),
            "stake": _alt(r.get("stake"), r.get("requested_stake"), 0), "legs": legs}


# ---------------------------------------------------------------- tagger
def _pair_ok(pair):
    a, b = pair
    return a["ask"] is not None and b["ask"] is not None and a["ask"] > 0 and b["ask"] > 0


def _adj(pairs, rho):
    """First-order relative change of the all-hit probability from flagged pairs."""
    return sum(rho * math.sqrt(((1 - a["ask"]) * (1 - b["ask"])) / (a["ask"] * b["ask"]))
               for a, b in pairs if _pair_ok((a, b)))


def _leg(l, tc, pc_map):
    p = l["tk"].split("-")
    gm = p[1][7:]
    pcode = p[2] if len(p) > 2 and p[2] is not None else ""
    c = classify(l)
    kt = None if "GAME_TOTAL" in c else kteam(gm, pcode)
    tm = None if kt is None else ALIAS.get(kt, kt)
    pr = pc_map.get(p[1] + "|" + pcode)
    cx = tc.get(gm + "|" + tm) if tm is not None else None
    ask = l["ask"]
    rz = None
    if pr is not None:
        f = pr["f"]
        rz = {"status": pr["st"], "snap_share_l4": f.get("snap_share_l4"),
              "rz_conc": f.get("rz_conc"), "opp_rz": f.get("opp_rz"),
              "opp_i5": f.get("opp_i5"), "rz_snap_share_est": f.get("rz_snap_share_est"),
              "flags": rz_flags(f, pr["st"])}
    ctx = None
    if c == "QB_PASS_TD_FLOOR" and cx is not None:
        ctx = {"itt": cx.get("itt"), "p_band": cx["p_band"],
               "band_gap": (r4(ask - cx["p_band"]) if ask is not None else None),
               "rsh": cx.get("rsh"), "p8": cx.get("p8")}
    if c == "QB_PASS_TD_FLOOR":
        if cx is None:
            notes = ["R3_NO_CTX"]
        else:
            notes = []
            if cx["p_band"] < 0.85:
                notes.append("R3_BAND_UNDER_85")
            if ask is None:
                notes.append("ASK_MISSING")
            elif r4(ask - cx["p_band"]) >= 0.03:
                notes.append("R3_ASK_ABOVE_BAND")
            # jq orders null below every number: a null rsh is never a run tilt and a
            # null p8 counts as "under 0.75". Mirrored here so the port matches the stage.
            if cx.get("rsh") is not None and cx["rsh"] >= 0.45:
                notes.append("R3_RUN_TILT")
            if cx.get("p8") is None or cx["p8"] < 0.75:
                notes.append("R3_PASS_TD_GAPS")
    elif c == "QB_PASS_TD_FLOOR_2PLUS":
        notes = ["R3_RUNG_NOT_1PLUS"]
    elif c == "QB_PASS_TD_NO" or c.startswith("NO_TD"):
        notes = ["R2_PLAYER_NO_OFF_LIVE"]
    elif c == "YES_TD":
        notes = ["R2_YES_TD_NOT_PROT"]
    else:
        notes = []
    return {"tk": l["tk"], "ser": l["ser"], "side": l["side"], "ask": ask, "c": c, "gm": gm,
            "tm": tm, "pc": pcode, "pos": (pr["pos"] if pr is not None else None),
            "rz": rz, "cx": ctx, "notes": notes}


def tag_slate(tickets, team_ctx_rows, player_rows):
    """tickets: output of reduce_receipt. Returns leg rows, then ticket rows, then slate rows."""
    tc = {r["kt"] + "|" + r["tm"]: r for r in team_ctx_rows if r.get("p_band") is not None}
    pc_map = {}
    for r in player_rows:
        m = r.get("market")
        if r.get("schema_version") is None or not m or m.get("td1_ticker") is None:
            continue
        p = m["td1_ticker"].split("-")
        pc_map[p[1] + "|" + p[2]] = {"tm": r.get("team"), "pos": r.get("position"),
                                     "st": r.get("status"), "f": r.get("features") or {}}
    total = sum(t["stake"] for t in tickets) if tickets else None
    slates = sorted({t["slate"] for t in tickets if t.get("slate") is not None})
    slate = None if not slates else (slates[0] if len(slates) == 1 else ",".join(slates))
    X = [{"tag": t["tag"], "stake": t["stake"], "n": len(t["legs"]),
          "L": [_leg(l, tc, pc_map) for l in t["legs"] if l["ser"].startswith("KXNFL")]}
         for t in tickets]
    out = []
    for t in X:
        for g in t["L"]:
            out.append({"schema": SCHEMA, "kind": "leg", "slate": slate, "ticket": t["tag"],
                        "stake": t["stake"], "ticker": g["tk"], "series": g["ser"],
                        "side": g["side"], "ask": g["ask"], "leg_class": g["c"],
                        "game": g["gm"], "team": g["tm"], "player_code": g["pc"],
                        "position": g["pos"], "rz": g["rz"], "team_ctx": g["cx"],
                        "rule_notes": g["notes"], "action": "SHADOW_TAG_ONLY", "result": None})
    for t in X:
        L = t["L"]
        S = [g for g in L if any(m in g["c"] for m in SCORING_MARKS)]
        Q = [g for g in L if g["c"] == "QB_PASS_TD_FLOOR"]
        N = [g for g in L if g["c"].startswith("NO_TD")]
        GT = [g for g in L if g["c"] == "GAME_TOTAL_NO"]
        same = [(a, b) for a in N for b in Q if a["tm"] is not None and a["tm"] == b["tm"]]
        D1 = [(a, b) for a, b in same if a["pos"] in ("WR", "TE")]
        D1U = [(a, b) for a, b in same if a["pos"] is None]
        D2 = [(a, b) for a in Q for b in GT if a["gm"] == b["gm"]]
        D3 = [(Q[i], Q[j]) for i in range(len(Q)) for j in range(i + 1, len(Q))
              if Q[i]["gm"] == Q[j]["gm"] and Q[i]["tm"] != Q[j]["tm"]]
        D4 = [(a, b) for a in N for b in GT if a["gm"] == b["gm"]]
        games = sorted({g["gm"] for g in S})
        CL = [{"game": gm, "n": sum(1 for g in S if g["gm"] == gm),
               "classes": sorted({g["c"] for g in S if g["gm"] == gm})} for gm in games]
        mx = max([c["n"] for c in CL], default=0)
        cc = {}
        for g in L:
            cc[g["c"]] = cc.get(g["c"], 0) + 1
        flags = []
        if mx >= 4:
            flags.append("C1_SCORING_CLUSTER_4PLUS")
        if D1:
            flags.append("D1_NO_TD_WITH_OWN_QB_PASS_TD")
        if D1U:
            flags.append("D1_POSITION_UNKNOWN")
        if D2:
            flags.append("D2_PASS_TD_WITH_SAME_GAME_NO_OVER")
        if D3:
            flags.append("D3_BOTH_QBS_ONE_GAME")
        if any(len(g["notes"]) > 0 for g in Q):
            flags.append("R3_NOTE_ON_PASS_TD_LEG")
        if any(not _pair_ok(p) for p in D1 + D2 + D3 + D4):
            flags.append("PAIR_ASK_MISSING")
        adj = _adj(D1, RHO["D1"]) + _adj(D2, RHO["D2"]) + _adj(D3, RHO["D3"]) + _adj(D4, RHO["D4"])
        out.append({"schema": SCHEMA, "kind": "ticket", "slate": slate, "ticket": t["tag"],
                    "stake": t["stake"], "n_legs": t["n"], "n_nfl": len(L), "class_counts": cc,
                    "scoring_clusters": CL, "max_scoring_cluster": mx,
                    "pairs": {"D1": len(D1), "D2": len(D2), "D3": len(D3), "D4": len(D4),
                              "D1_pos_unknown": len(D1U)},
                    "rel_joint_adj": r4(adj), "flags": flags, "result": None})
    groups = {}
    for t in X:
        for g in t["L"]:
            if g["c"] == "QB_PASS_TD_FLOOR":
                groups.setdefault(g["tk"] + "|" + g["side"], []).append((g, t["stake"]))
    for key in sorted(groups):
        rows = groups[key]
        g0 = rows[0][0]
        d = sum(s for _, s in rows)
        has_dollars = total is not None and total > 0
        if has_dollars:
            flags = ["E1_OVER_25PCT_SLATE_DOLLARS"] if d / total > 0.25 else []
        else:
            flags = ["NO_SLATE_DOLLARS"]
        out.append({"schema": SCHEMA, "kind": "slate", "slate": slate, "key": g0["tk"],
                    "side": g0["side"], "leg_class": g0["c"], "team": g0["tm"],
                    "ask": g0["ask"], "team_ctx": g0["cx"], "rule_notes": g0["notes"],
                    "tickets": len(rows), "dollars": r4(d),
                    "share_of_slate_dollars": (r4(d / total) if has_dollars else None),
                    "flags": flags, "result": None})
    return out


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv):
    """python3 cla319_leg_rules.py receipts.jsonl team_ctx.jsonl player_rows.jsonl > shadow.jsonl"""
    if len(argv) != 4:
        raise SystemExit(main.__doc__)
    tickets = [reduce_receipt(r) for r in read_jsonl(argv[1])]
    for row in tag_slate(tickets, read_jsonl(argv[2]), read_jsonl(argv[3])):
        print(json.dumps(row, separators=(",", ":")))


if __name__ == "__main__":
    import sys
    main(sys.argv)
