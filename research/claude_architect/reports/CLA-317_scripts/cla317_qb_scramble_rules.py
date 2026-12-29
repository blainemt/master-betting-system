"""cla317_qb_scramble_rules.py -- CLA-317 shadow rule set qb_scramble_rules_v1.

NOT EXECUTED in the research runner (python3 was refused there). This is a
line-by-line port of the jq programs that did run:
  s20_w16_tagger.jq  -> tag_row
  ticket_checks.jq   -> ticket_checks
The fixtures in tests/ were produced by the jq programs; the unittest file
asserts this port reproduces them. Standard library only. Shadow mode: nothing
here places, blocks or prices anything.
"""
import json
import re
from math import sqrt

SCHEMA_VERSION = "cla317.qb_scramble_rules.v1"
RULE_SET = "qb_scramble_rules_v1"
FLOOR_DEFAULT = 0.85
MAN_Z_CUT = 0.43
STALE_HOURS = 6
CUT_SEASON = "2026"
STARTER_FLAGS = ("QB_NOT_LISTED", "QB_NOT_PREV_STARTER", "QB_SPLIT_LAST_GAME")
NON_BLOCKING = ("S4_NO_CEILING_STANDING_ORDER", "Q_STALE")
EXTRA_QB_CODES = ("NETDEVITO", "BUFJALLEN")
RUSH_MARKETS = ("KXNFLRSHYDS", "KXNFLRSHYDSPROT")

R_QBRUSH_OWN_RECV = -0.111
R_QBRUSH_NO_OVER = -0.078
R_QBRUSH_OWN_PASS = 0.0
R_QBPASS_RECV = 0.102

MAX_CLUSTER_RUNGS = 2
MAX_CLUSTER_SHARE = 0.50
MAX_NO_CEILING_TICKETS_PER_WAVE = 1


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def man_tercile(z):
    if z is None:
        return "unknown"
    if z >= MAN_Z_CUT:
        return "manH"
    if z <= -MAN_Z_CUT:
        return "manL"
    return "manM"


def tag_row(r, mctx, cuts, floor=FLOOR_DEFAULT):
    """One shadow row per quarterback x rung x side. cuts = sctx['cuts']['2026']."""
    pv = mctx.get("prev", {}).get(CUT_SEASON + "|" + str(r.get("opponent")))
    mz = pv["z"] if pv else None
    sr8 = r.get("sr8")
    if sr8 is None:
        sbk = "nohist"
    elif sr8 < cuts["c1"]:
        sbk = "low"
    elif sr8 < cuts["c2"]:
        sbk = "mid"
    else:
        sbk = "high"
    t10 = 1 if (sr8 is not None and sr8 >= cuts["c9"]) else 0
    mid = r.get("mid")
    p_leg = mid if (r.get("quote_ok") is True and mid is not None) else None
    sf = len([f for f in (r.get("flags") or []) if f in STARTER_FLAGS])
    rung = r.get("rung")
    side = r.get("side")
    terc = man_tercile(mz)

    flags = []
    if side == "yes":
        if r.get("kalshi_ticker_prot") is None:
            flags.append("S1_NO_PROT_MARKET")
        if rung >= 40:
            flags.append("V4_RIGHT_TAIL_LADDER_ONLY")
    else:
        flags.append("S4_NO_CEILING_STANDING_ORDER")
        if rung < 50:
            flags.append("V3A_CEILING_UNDER_50")
        if terc == "manH":
            flags.append("V3B_CEILING_VS_MAN_HEAVY")
        if t10 == 1 and rung < 60:
            flags.append("V3C_CEILING_TOP10_UNDER_60")
    if p_leg is None:
        flags.append("Q_NO_TIGHT_QUOTE")
    elif p_leg < floor:
        flags.append("I2_BELOW_FLOOR")
    if r.get("status") != "OK" or r.get("qb_role") != "prev_starter" or sf > 0:
        flags.append("I3_STARTER_UNVERIFIED")
    age = r.get("quote_age_h")
    if age is not None and age > STALE_HOURS:
        flags.append("Q_STALE")
    n_blocking = len([f for f in flags if f not in NON_BLOCKING])

    p_base = r.get("p_base")
    if side == "no":
        leg_class = "qb_rush_no_ceiling"
    elif rung >= 40:
        leg_class = "qb_rush_right_tail"
    else:
        leg_class = "qb_rush_floor_candidate"
    return {
        "schema_version": SCHEMA_VERSION,
        "rule_set": RULE_SET,
        "mode": "shadow",
        "generated_from": "CLA-222 shadow_nfl06_2026w16.jsonl",
        "quote_ts_utc": r.get("quote_ts_utc"),
        "kickoff_utc": r.get("kickoff_utc"),
        "game_id": r.get("game_id"),
        "team": r.get("team"),
        "opponent": r.get("opponent"),
        "player_id": r.get("player_id"),
        "player_name": r.get("player_name"),
        "market": "qb_rush_yds",
        "rung": rung,
        "side": side,
        "leg_class": leg_class,
        "kalshi_ticker": r.get("kalshi_ticker"),
        "kalshi_ticker_prot": r.get("kalshi_ticker_prot"),
        "mid": mid,
        "ask": r.get("ask"),
        "quote_ok": r.get("quote_ok"),
        "p_leg": p_leg,
        "p_ladder": p_base,
        "ladder_minus_mid": (p_base - p_leg) if (p_leg is not None and p_base is not None) else None,
        "floor_used": floor,
        "sr8": sr8,
        "scr_bucket": sbk,
        "scr_top10": t10,
        "def_scr_index_z": r.get("zo"),
        "opp_man_prev_rate": pv["rate"] if pv else None,
        "opp_man_prev_z": mz,
        "opp_man_tercile": terc,
        "man_source": "participation_prev_season_2025",
        "qb_role": r.get("qb_role"),
        "status": r.get("status"),
        "rule_flags": flags,
        "n_blocking": n_blocking,
        "would_pass_rules": n_blocking == 0,
        "needs_blaine": side == "no",
        "p_shift": 0,
        "stake_delta_usd": 0,
        "action": "NONE",
        "promoted": False,
        "outcome": None,
    }


# ---------------------------------------------------------------- tickets

def _seg(ticker, i):
    parts = (ticker or "").split("-")
    return parts[i] if len(parts) > i else ""


def player_code(leg):
    m = re.match(r"[A-Z]+", _seg(leg.get("ticker"), 2))
    return m.group(0) if m else ""


def game_seg(leg):
    return _seg(leg.get("ticker"), 1)


def _side(teams, code):
    for i in (2, 3):
        rest = len(teams) - i
        if 2 <= rest <= 3:
            if code.startswith(teams[:i]):
                return "A"
            if code.startswith(teams[i:]):
                return "B"
    return None


def team_side(leg):
    return _side(game_seg(leg)[7:], player_code(leg))


def rung_of(leg):
    return float((leg.get("ticker") or "").split("-")[-1])


def qb_codes(legs):
    codes = {player_code(l) for l in legs if (l.get("market") or "").startswith("KXNFLPASS")}
    codes.update(EXTRA_QB_CODES)
    return codes


def ticket_checks(legs):
    """legs: ledger leg rows for any number of tickets. Returns one row per ticket,
    ordered by the full combo string (jq group_by order)."""
    qbs = qb_codes(legs)
    groups = {}
    for l in legs:
        groups.setdefault(l["combo"], []).append(l)
    out = []
    for combo in sorted(groups):
        L = groups[combo]
        Q = [l for l in L if l.get("market") in RUSH_MARKETS and player_code(l) in qbs]
        QY = [l for l in Q if l.get("side") == "yes"]
        QN = [l for l in Q if l.get("side") == "no"]
        no_codes = {player_code(l) for l in QN}
        by_code = {}
        for l in Q:
            by_code.setdefault(player_code(l), []).append(l["ticker"])
        details = [
            ("S1_PROT_YES", [l["ticker"] for l in QY if l.get("market") != "KXNFLRSHYDSPROT"]),
            ("V2_BAND", sorted({player_code(l) for l in QY if player_code(l) in no_codes})),
            ("V3A_CEILING_UNDER_50", [l["ticker"] for l in QN if rung_of(l) < 50]),
            ("V5_RUSH_FLOOR_WITH_OWN_RECEIVER",
             [[q["ticker"], l["ticker"]] for q in QY for l in L
              if (l.get("market") or "").startswith("KXNFLREC") and l.get("side") == "yes"
              and game_seg(l) == game_seg(q) and team_side(l) is not None
              and team_side(l) == team_side(q)]),
            ("V6_RUSH_FLOOR_WITH_NO_OVER",
             [[q["ticker"], l["ticker"]] for q in QY for l in L
              if l.get("market") == "KXNFLTOTAL" and l.get("side") == "no"
              and game_seg(l) == game_seg(q)]),
            ("V7_IN_GAME", [l["ticker"] for l in Q
                            if l.get("lead_h") is not None and l["lead_h"] < 0]),
            ("E1_ONE_RUSH_LEG_PER_QB", [by_code[c] for c in sorted(by_code) if len(by_code[c]) > 1]),
            ("E3_ONE_NO_CEILING_PER_TICKET", [l["ticker"] for l in QN] if len(QN) > 1 else []),
        ]
        checks = [{"rule": rule, "status": "FLAG" if d else "PASS", "detail": d}
                  for rule, d in details]
        out.append({
            "combo": combo.split("-")[-1],
            "slate_date": L[0].get("slate_date"),
            "won": L[0].get("ticket_won"),
            "pnl": L[0].get("ticket_pnl"),
            "n_legs": L[0].get("ticket_n_legs"),
            "n_qb_rush": len(Q),
            "qb_rush_legs": [{"ticker": l["ticker"], "market": l.get("market"), "side": l.get("side"),
                              "rung": rung_of(l), "ask": l.get("ask"), "result": l.get("result"),
                              "lead_h": l.get("lead_h")} for l in Q],
            "checks": checks,
            "would_change": any(c["status"] == "FLAG" for c in checks),
        })
    return out


# ------------------------------------------------------------------ waves

def wave_checks(tickets):
    """tickets: [{"ticket_id", "rung", "stake_usd", "clusters": {cluster_id: n_legs},
    "n_qb_rush_no": int}] for one wave. A quarterback cluster may sit on at most
    2 of the 4 rungs and 50% of the wave's dollars; at most one ticket in the wave
    may hold a quarterback rushing NO ceiling."""
    usd = sum(t["stake_usd"] for t in tickets)
    agg = {}
    for t in tickets:
        for cid in t.get("clusters", {}):
            a = agg.setdefault(cid, {"rungs": set(), "stake_usd": 0.0})
            a["rungs"].add(t["rung"])
            a["stake_usd"] += t["stake_usd"]
    rows = []
    for cid in sorted(agg):
        a = agg[cid]
        share = a["stake_usd"] / usd if usd else 0.0
        rows.append({"cluster": cid, "rungs": sorted(a["rungs"]), "n_rungs": len(a["rungs"]),
                     "stake_usd": round(a["stake_usd"], 2), "share_stake": round(share, 4),
                     "status": "FLAG" if (len(a["rungs"]) > MAX_CLUSTER_RUNGS
                                          or share > MAX_CLUSTER_SHARE) else "PASS"})
    no_tix = [t["ticket_id"] for t in tickets if t.get("n_qb_rush_no", 0) > 0]
    return {"clusters": rows,
            "no_ceiling_tickets": no_tix,
            "no_ceiling_status": "FLAG" if len(no_tix) > MAX_NO_CEILING_TICKETS_PER_WAVE else "PASS",
            "status": "FLAG" if (any(r["status"] == "FLAG" for r in rows)
                                 or len(no_tix) > MAX_NO_CEILING_TICKETS_PER_WAVE) else "PASS"}


# ------------------------------------------------------- joint probability

def cluster_id(leg):
    if leg.get("side") == "yes" and leg.get("stat_group") in ("qb_rushing", "qb_passing", "receiving"):
        return "%s|%s" % (leg["game_id"], leg["team"])
    return None


def _is_no_over(leg):
    return leg.get("stat_group") == "game_total" and leg.get("side") == "no"


def pair_r(a, b):
    """Residual correlation used for reporting only. Zero unless measured."""
    ca, cb = cluster_id(a), cluster_id(b)
    if ca and ca == cb:
        groups = {a["stat_group"], b["stat_group"]}
        same_player = a.get("player_key") == b.get("player_key")
        if groups == {"qb_rushing", "qb_passing"} and same_player:
            return R_QBRUSH_OWN_PASS
        if groups == {"qb_rushing", "receiving"} and not same_player:
            return R_QBRUSH_OWN_RECV
        if groups == {"qb_passing", "receiving"} and not same_player:
            return R_QBPASS_RECV
        return 0.0
    for x, y in ((a, b), (b, a)):
        if (_is_no_over(x) and y.get("side") == "yes" and y.get("stat_group") == "qb_rushing"
                and y.get("game_id") == x.get("game_id")):
            return R_QBRUSH_NO_OVER
    return 0.0


def _sd(p):
    return sqrt(p * (1.0 - p))


def joint(legs):
    """(product, first-order dependence-adjusted joint). Never a price."""
    prod, adj = 1.0, 0.0
    for l in legs:
        prod *= l["p_leg"]
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            r = pair_r(legs[i], legs[j])
            if r:
                pi, pj = legs[i]["p_leg"], legs[j]["p_leg"]
                adj += r * _sd(pi) * _sd(pj) / (pi * pj)
    return prod, prod * (1.0 + adj)


def pick_replacement(dropped, pool, ticket):
    """Different player, different quarterback cluster, same family, probability at
    least the dropped leg's, never unprotected for protected. A tighter rung on the
    same player is never offered because the same player is never offered."""
    used_players = {l.get("player_key") for l in ticket} | {dropped.get("player_key")}
    used_clusters = ({cluster_id(l) for l in ticket} | {cluster_id(dropped)}) - {None}
    ok = [c for c in pool
          if c.get("player_key") not in used_players
          and cluster_id(c) not in used_clusters
          and c.get("leg_family") == dropped.get("leg_family")
          and c["p_leg"] >= dropped["p_leg"]
          and (c.get("is_prot") or not dropped.get("is_prot"))]
    return max(ok, key=lambda c: c["p_leg"]) if ok else None


if __name__ == "__main__":
    import sys
    here = sys.argv[1] if len(sys.argv) > 1 else "."
    mctx = json.load(open(here + "/mctx.json"))
    cuts = json.load(open(here + "/sctx.json"))["cuts"][CUT_SEASON]
    for row in load_jsonl(here + "/tests/fixture_rows.jsonl"):
        print(json.dumps(tag_row(row, mctx, cuts)))
