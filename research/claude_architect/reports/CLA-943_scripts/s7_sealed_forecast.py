#!/usr/bin/env python3
"""CLA-943 stage 7: sealed forecast for Dec 27-30 fills (asks and bids at fill only; no outcomes).

Two frozen hypotheses per leg:
  H_mid : p = mid
  H_hc  : p = mid - 0.045 for *PROT YES with ask in [0.90, 0.96); mid - 0.02 for *PROT YES ask in [0.80, 0.90);
          min(mid, 0.976) for any leg with ask >= 0.985; mid otherwise.
Writes sealed_forecast_dec27_30.json (segment forecasts, ticket-level expected wins, value per $1 staked).
"""
import json, math, collections, os
D = os.path.dirname(os.path.abspath(__file__))
CUT = "2026-12-27"
T = [json.loads(l) for l in open(os.path.join(D, "tk943.jsonl"))]
LG = collections.defaultdict(list)
for l in open(os.path.join(D, "lg943.jsonl")):
    l = json.loads(l)
    LG[(l["tag"], l["tse"])].append(l)


def mid(l):
    return (l["a"] + l["b"]) / 2 if l["b"] is not None else l["a"]


def p_hc(l):
    m = mid(l)
    if l["a"] >= 0.985:
        return min(m, 0.976)
    if l["cls"] == "prot_yes" and 0.90 <= l["a"] < 0.96:
        return m - 0.045
    if l["cls"] == "prot_yes" and 0.80 <= l["a"] < 0.90:
        return m - 0.02
    return m


def seg(l):
    if l["sp"] == "NCAAB":
        return "ncaab_team"
    if l["cls"] == "prot_yes":
        return "prot_yes_96plus" if l["a"] >= 0.96 else "prot_yes_lt96"
    if l["cls"] in ("prot_no", "prop_no"):
        return "player_no"
    if l["cls"] == "game_total":
        return "game_total_" + l["s"]
    return l["cls"]


def band(a):
    return "98.5c+" if a >= 0.985 else "90-98.5c" if a >= 0.90 else "80-90c" if a >= 0.80 else "<80c"


uniq = {}
tickets = []
for t in T:
    if not (t["day"] and t["day"] >= CUT and t["core"]):
        continue
    legs = [l for l in LG[(t["tag"], t["tse"])] if l["a"]]
    for l in legs:
        uniq.setdefault((l["t"], l["s"]), l)
    if t["A"] and t["P"] and t["stake"] and t["payout"]:
        pm = math.exp(sum(math.log(max(mid(l), 1e-4)) for l in legs)); ph = math.exp(sum(math.log(max(p_hc(l), 1e-4)) for l in legs))
        lpg = t["n"] / t["ng"]
        tickets.append({"day": t["day"], "tag": t["tag"], "phase": "live" if (t["live"] or 0) > 0 else "pre", "n": t["n"], "lpg": round(lpg, 2), "stake": t["stake"], "payout": t["payout"],
                        "nobid": any(l["b"] is None for l in legs), "p_win_mid": pm, "p_win_hc": ph, "p_win_ask": t["A"],
                        "lb": "lpg<=1.5" if lpg <= 1.5 else "lpg 1.5-3" if lpg <= 3 else "lpg 3-6" if lpg <= 6 else "lpg 6+"})
segs = collections.defaultdict(list)
for l in uniq.values():
    segs[(band(l["a"]), seg(l))].append(l)
seg_rows = []
for (b, s), S in sorted(segs.items()):
    if b == "<80c":
        continue
    seg_rows.append({"band": b, "seg": s, "n": len(S), "games": len({l["g"] for l in S}), "nobid": sum(1 for l in S if l["b"] is None),
                     "mean_ask": round(sum(l["a"] for l in S) / len(S), 4), "exp_hits_mid": round(sum(mid(l) for l in S), 1), "exp_hits_hc": round(sum(p_hc(l) for l in S), 1),
                     "exp_hits_ask": round(sum(l["a"] for l in S), 1)})
agg = collections.defaultdict(lambda: {"tickets": 0, "stake": 0.0, "payout": 0.0, "exp_wins_mid": 0.0, "exp_wins_hc": 0.0, "exp_return_mid": 0.0, "exp_return_hc": 0.0, "exp_return_ask": 0.0})
for t in tickets:
    for key in ((t["phase"], t["lb"], "nobid" if t["nobid"] else "bid"), (t["phase"], "ALL", "ALL"), (t["day"], "ALL", "ALL")):
        a = agg[key]
        a["tickets"] += 1; a["stake"] += t["stake"]; a["payout"] += t["payout"]; a["exp_wins_mid"] += t["p_win_mid"]; a["exp_wins_hc"] += t["p_win_hc"]
        a["exp_return_mid"] += t["payout"] * t["p_win_mid"]; a["exp_return_hc"] += t["payout"] * t["p_win_hc"]; a["exp_return_ask"] += t["payout"] * t["p_win_ask"]
agg_rows = []
for k, a in sorted(agg.items()):
    agg_rows.append({"cell": " | ".join(k), "tickets": a["tickets"], "stake_usd": round(a["stake"], 2), "max_payout_usd": round(a["payout"], 2), "exp_wins_mid": round(a["exp_wins_mid"], 3),
                     "exp_wins_hc": round(a["exp_wins_hc"], 3), "value_per_usd_mid": round(a["exp_return_mid"] / a["stake"], 3), "value_per_usd_hc": round(a["exp_return_hc"] / a["stake"], 3),
                     "value_per_usd_ask": round(a["exp_return_ask"] / a["stake"], 3)})
out = {"frozen_at": "2026-12-30 06:35 PT", "note": "Built from placement-time asks and bids only. No result for any Dec 27+ game was read.",
       "hypotheses": {"H_mid": "p = mid", "H_hc": "PROT YES ask 90-96c: mid - 0.045; PROT YES ask 80-90c: mid - 0.02; ask >= 98.5c: min(mid, 0.976); else mid"},
       "segments_unique_legs": seg_rows, "ticket_cells": agg_rows, "n_unique_legs": len(uniq), "n_tickets": len(tickets)}
json.dump(out, open(os.path.join(D, "sealed_forecast_dec27_30.json"), "w"), indent=1)
print("unique legs", len(uniq), "tickets", len(tickets))
for r in seg_rows:
    print(json.dumps(r))
for r in agg_rows:
    print(json.dumps(r))
