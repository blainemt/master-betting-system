#!/usr/bin/env python3
"""CLA-436 offensive-zone-start (NHL-09) pre-bet audit + post-mortem prototype.

Research/shadow only. Reads JSONL extracts under this folder; never opens a
database, never places orders, never edits production code.

Modes
  --selftest                 unit checks on the pure functions
  replay --legs L --tickets T --costs C
                             recompute the CLA-436 headline tables (tier
                             panels, two-sided ticket counterfactuals,
                             walk-forward shift) from the saved extracts, as an
                             independent check of the jq passes
  annotate --legs L          emit one cla436.ozs.leg.v1 shadow row per leg
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict

CUTS = (-0.033, 0.057)          # CLA-157 / CLA-247 tercile cuts, unchanged
EDGE_CUT = 0.03                 # CLA-342 W3 team zone-share edge watch
SURGE_SHARE = 0.70              # ex-post deployment surge (post-mortem only)
LOW_SHARE = 0.40
MIN_ENDZONE = 5                 # realised end-zone credits needed to classify
WF_MIN_PRIOR = 20               # walk-forward: legs needed before a shift
TEAM_SERIES = {"KXNHLGAME", "KXNHLSPREAD", "KXNHLTEAMTOTAL"}
PLAYER_SERIES = {"KXNHLPTS", "KXNHLAST", "KXNHLGOAL", "KXNHLSOG"}


def tier(idx):
    if idx is None:
        return None
    if idx < CUTS[0]:
        return 0
    if idx < CUTS[1]:
        return 1
    return 2


def needed_edge(series, side, team_edge):
    """Team zone-share edge of the side the leg needs (team legs only)."""
    if series not in TEAM_SERIES or team_edge is None:
        return None
    return team_edge if side == "yes" else -team_edge


def edge_label(e):
    if e is None:
        return "na"
    if e <= -EDGE_CUT:
        return "AGAINST_EDGE"
    if e >= EDGE_CUT:
        return "WITH_EDGE"
    return "FLAT"


def watch_flags(leg):
    """Pre-bet watch flags. All are LOG ONLY: none passed promotion."""
    ser, side, pg, zt, ask = leg.get("ser"), leg.get("side"), leg.get("pg"), leg.get("zt"), leg.get("a")
    ne = needed_edge(ser, side, leg.get("te"))
    return {
        "W1_low_ozs_fwd_pts_no_90": ser == "KXNHLPTS" and side == "no" and pg == "F" and zt == 0 and (ask or 0) >= 0.90,
        "W2_low_ozs_fwd_no": ser in PLAYER_SERIES and side == "no" and pg == "F" and zt == 0,
        "W3_high_ozs_fwd_ast_goal_no": ser in {"KXNHLAST", "KXNHLGOAL"} and side == "no" and pg == "F" and zt == 2,
        "W4_high_ozs_player_no": ser in PLAYER_SERIES and side == "no" and zt == 2,
        "W5_team_leg_against_edge": ne is not None and ne <= -EDGE_CUT,
        "W6_high_ozs_fwd_pts_yes": ser == "KXNHLPTS" and side == "yes" and pg == "F" and zt == 2,
    }


def postmortem_class(leg):
    """Ex-post class for a graded player leg; uses realised zone counts zR=[oz, dz]."""
    if leg.get("o") not in ("hit", "miss"):
        return "VOID"
    if leg.get("ser") not in PLAYER_SERIES:
        return "GAME_LEG"
    r = leg.get("zR")
    if not r:
        return "NO_REALISED_ZONE"
    n = r[0] + r[1]
    if n < MIN_ENDZONE:
        return "THIN_REALISED_ZONE"
    rs = r[0] / n
    zt = leg.get("zt")
    if rs >= SURGE_SHARE and zt is not None and zt <= 1:
        return "DEPLOYMENT_SURGE"
    if rs >= 0.60 and zt == 2:
        return "SHELTERED_AS_EXPECTED"
    if rs < LOW_SHARE:
        return "DEFENSIVE_DEPLOYMENT"
    return "NEUTRAL_DEPLOYMENT"


def ticket_counterfactual(ticket_legs, ticket_misses_all_sports, flag_fn):
    """Two-sided counterfactual: flagged legs replaced by a different player whose
    hit chance equals the flagged leg's ask. Returns (old_win, new_win_prob, n_flagged)."""
    flagged = [l for l in ticket_legs if l.get("o") != "void" and flag_fn(l)]
    old = 1.0 if ticket_misses_all_sports == 0 else 0.0
    if not flagged:
        return old, old, 0
    fm = sum(1 for l in flagged if l.get("o") == "miss")
    if ticket_misses_all_sports - fm > 0:
        return old, 0.0, len(flagged)
    p = 1.0
    for l in flagged:
        p *= l.get("a") if l.get("a") is not None else 0.9
    return old, p, len(flagged)


def _logit(p):
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1 - p))


def _expit(x):
    return 1 / (1 + math.exp(-x))


def walk_forward(rows):
    """Expanding-date logit shift (CLA-240 rule). rows: dicts with d, y, a."""
    out = []
    for d in sorted({r["d"] for r in rows}):
        prior = [r for r in rows if r["d"] < d]
        if len(prior) < WF_MIN_PRIOR:
            sh = 0.0
        else:
            h = sum(r["y"] for r in prior)
            sh = _logit((h + 2) / (len(prior) + 4)) - _logit(sum(r["a"] for r in prior) / len(prior))
        for r in rows:
            if r["d"] == d:
                pc = _expit(_logit(r["a"]) + sh)
                out.append({"d": d, "sh": sh, "ba": (r["a"] - r["y"]) ** 2, "bc": (pc - r["y"]) ** 2})
    scored = [o for o in out if o["sh"] != 0]
    if len(scored) < 2:
        return {"n": len(out), "scored": len(scored), "dbrier": None, "se": None}
    v = [o["bc"] - o["ba"] for o in scored]
    mu = sum(v) / len(v)
    se = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) / math.sqrt(len(v))
    return {"n": len(out), "scored": len(scored), "dbrier": round(mu, 5), "se": round(se, 5)}


def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def unique_legs(legs):
    g = defaultdict(list)
    for l in legs:
        g[l["t"]].append(l)
    out = []
    for rows in g.values():
        r = dict(rows[0])
        asks = [x["a"] for x in rows if x.get("a") is not None]
        r["a"] = sum(asks) / len(asks) if asks else None
        out.append(r)
    return out


def replay(legs_path, tickets_path, costs_path):
    legs = _read_jsonl(legs_path)
    tickets = {t["tk"]: t for t in _read_jsonl(tickets_path)}
    costs = {c["tk"]: c for c in _read_jsonl(costs_path)}
    by_tk = defaultdict(list)
    for l in legs:
        by_tk[l["tk"]].append(l)
    res = {"nhl_tickets": len(by_tk),
           "nhl_won": sum(1 for k in by_tk if tickets.get(k, {}).get("nmiss", 1) == 0),
           "nhl_cost": round(sum(costs.get(k, {}).get("cost", 0) for k in by_tk), 2)}
    # pooled NO player legs by tier (unique, priced, indexed)
    U = [l for l in unique_legs([l for l in legs if l.get("zst") in ("SAME", "STALE")])
         if l.get("a") is not None and l.get("o") in ("hit", "miss")]
    panel = {}
    for t in (0, 1, 2):
        x = [l for l in U if l["side"] == "no" and l.get("zt") == t]
        if x:
            h = sum(1 for l in x if l["o"] == "hit") / len(x)
            a = sum(l["a"] for l in x) / len(x)
            panel[f"t{t}"] = {"n": len(x), "hit": round(100 * h, 1), "ask": round(100 * a, 1), "gap": round(100 * (h - a), 1)}
    res["pooled_no_by_tier"] = panel
    cf = {}
    for name in ("W1_low_ozs_fwd_pts_no_90", "W2_low_ozs_fwd_no", "W3_high_ozs_fwd_ast_goal_no",
                 "W4_high_ozs_player_no", "W5_team_leg_against_edge", "W6_high_ozs_fwd_pts_yes"):
        d_w, usd, n_t = 0.0, 0.0, 0
        for tk, tl in by_tk.items():
            T = tickets.get(tk)
            if T is None:
                continue
            old, new, nf = ticket_counterfactual(tl, T["nmiss"], lambda l, n=name: watch_flags(l)[n])
            if nf == 0:
                continue
            n_t += 1
            d_w += new - old
            usd += (new - old) * costs.get(tk, {}).get("pay", 0)
        cf[name] = {"tickets": n_t, "exp_wins_delta": round(d_w, 2), "usd_net": round(usd, 2)}
    res["counterfactual"] = cf
    wf = {}
    for name in ("W1_low_ozs_fwd_pts_no_90", "W2_low_ozs_fwd_no", "W3_high_ozs_fwd_ast_goal_no", "W4_high_ozs_player_no"):
        rows = [{"d": l["gd"], "y": 1 if l["o"] == "hit" else 0, "a": l["a"]} for l in U if watch_flags(l)[name]]
        wf[name] = walk_forward(rows)
    res["walk_forward"] = wf
    return res


def annotate(legs_path):
    for l in _read_jsonl(legs_path):
        flags = watch_flags(l)
        ne = needed_edge(l.get("ser"), l.get("side"), l.get("te"))
        yield {
            "schema": "cla436.ozs.leg.v1", "ticket": l.get("tk"), "slate_date": l.get("sd"), "game_date": l.get("gd"),
            "leg_ticker": l.get("t"), "series": l.get("ser"), "side": l.get("side"), "ask": l.get("a"),
            "player_id": l.get("p"), "pos_group": l.get("pg"), "ozs_idx": l.get("zi"), "ozs_tier": l.get("zt"),
            "ozs_status": l.get("zst"), "team_edge": l.get("te"), "needed_edge": ne, "edge_label": edge_label(ne),
            "watch": flags, "any_watch": any(flags.values()), "prob_delta": 0.0, "action": "none",
            "outcome": l.get("o"), "pm_class": postmortem_class(l),
        }


def selftest():
    assert tier(-0.05) == 0 and tier(-0.033) == 1 and tier(0.0569) == 1 and tier(0.057) == 2 and tier(None) is None
    assert needed_edge("KXNHLSPREAD", "no", 0.04) == -0.04
    assert needed_edge("KXNHLGAME", "yes", 0.04) == 0.04
    assert needed_edge("KXNHLTOTAL", "no", 0.04) is None
    assert edge_label(-0.03) == "AGAINST_EDGE" and edge_label(0.029) == "FLAT" and edge_label(None) == "na"
    leg = {"ser": "KXNHLPTS", "side": "no", "pg": "F", "zt": 0, "a": 0.91}
    f = watch_flags(leg)
    assert f["W1_low_ozs_fwd_pts_no_90"] and f["W2_low_ozs_fwd_no"] and not f["W4_high_ozs_player_no"]
    assert not watch_flags(dict(leg, a=0.89))["W1_low_ozs_fwd_pts_no_90"]
    assert watch_flags({"ser": "KXNHLSPREAD", "side": "no", "te": 0.05})["W5_team_leg_against_edge"]
    assert postmortem_class({"o": "miss", "ser": "KXNHLPTS", "zR": [8, 2], "zt": 1}) == "DEPLOYMENT_SURGE"
    assert postmortem_class({"o": "miss", "ser": "KXNHLPTS", "zR": [7, 3], "zt": 2}) == "SHELTERED_AS_EXPECTED"
    assert postmortem_class({"o": "hit", "ser": "KXNHLPTS", "zR": [1, 2], "zt": 2}) == "THIN_REALISED_ZONE"
    assert postmortem_class({"o": "hit", "ser": "KXNHLPTS", "zR": [1, 5], "zt": 2}) == "DEFENSIVE_DEPLOYMENT"
    assert postmortem_class({"o": "void", "ser": "KXNHLPTS"}) == "VOID"
    fl = lambda l: l.get("flag")
    legs = [{"o": "miss", "a": 0.9, "flag": True}, {"o": "hit", "a": 0.8, "flag": False}]
    assert ticket_counterfactual(legs, 1, fl) == (0.0, 0.9, 1)          # rescued at the ask
    assert ticket_counterfactual(legs, 2, fl) == (0.0, 0.0, 1)          # another miss elsewhere
    won = [{"o": "hit", "a": 0.9, "flag": True}]
    assert ticket_counterfactual(won, 0, fl) == (1.0, 0.9, 1)          # winner put at risk
    assert ticket_counterfactual(won, 0, lambda l: False) == (1.0, 1.0, 0)
    wf = walk_forward([{"d": f"2026-12-{i:02d}", "y": 1, "a": 0.9} for i in range(1, 31)])
    assert wf["n"] == 30 and wf["scored"] == 10
    print("selftest ok: 21 checks")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("replay")
    r.add_argument("--legs", required=True)
    r.add_argument("--tickets", required=True)
    r.add_argument("--costs", required=True)
    a = sub.add_parser("annotate")
    a.add_argument("--legs", required=True)
    args = ap.parse_args()
    if args.selftest:
        selftest()
    elif args.cmd == "replay":
        print(json.dumps(replay(args.legs, args.tickets, args.costs), indent=1))
    elif args.cmd == "annotate":
        for row in annotate(args.legs):
            print(json.dumps(row, separators=(",", ":")))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
