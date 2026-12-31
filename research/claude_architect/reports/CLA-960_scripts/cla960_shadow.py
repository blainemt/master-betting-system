#!/usr/bin/env python3
"""CLA-960 shadow layer `cla960.sharp_recipe_wf.v1` (research only; changes no price, gate or ticket).

leg_row(leg) takes one pre-game leg and returns a shadow row. The probability of record stays the
tight Kalshi mid; every reverse-engineered recipe offset is fixed at 0 because none survived the
walk-forward. Two post hoc labels (S960-1, S960-2) are logged for the sealed forward test.

Input leg keys: leg_id, sport, market ("moneyline"|"spread"|"total"|"player_*"), side ("yes"|"no"),
bid, ask, model_p (optional), is_prot (bool), quote_ts, tip_ts (epoch seconds, optional).

Self-test:  python3 cla960_shadow.py   (reads CLA-951_scripts/p951.jsonl, prints label counts and hit rates)
"""
import json
import sys

SCHEMA = "cla960.sharp_recipe_wf.v1"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LINE_MK = {"moneyline", "spread", "total"}


def leg_row(leg):
    sport = (leg.get("sport") or "").lower()
    bid, ask = leg.get("bid"), leg.get("ask")
    out = {"schema": SCHEMA, "leg_id": leg.get("leg_id"), "sport": sport, "market": leg.get("market"),
           "side": leg.get("side"), "p_leg": None, "width_c": None, "labels": [], "s960_1": False, "s960_2": False,
           "offset_band": 0.0, "offset_side": 0.0, "offset_model_edge": 0.0, "offset_isotonic": 0.0,
           "model_edge_pp": None, "lead_min": None, "scorable": False}
    if sport not in CORE:
        out["labels"].append("OUT_OF_SCOPE_SPORT")
        return out
    if bid is None or ask is None or bid <= 0.001 or ask >= 0.999 or ask < bid:
        out["labels"].append("NO_TWO_SIDED_QUOTE")
        return out
    mid = (ask + bid) / 2.0
    w = int(round(100 * (ask - bid)))
    out["p_leg"] = round(mid, 4)
    out["width_c"] = w
    if leg.get("quote_ts") and leg.get("tip_ts"):
        out["lead_min"] = round((leg["tip_ts"] - leg["quote_ts"]) / 60.0, 1)
        if out["lead_min"] < 0:
            out["labels"].append("QUOTE_AFTER_TIP")
            return out
    if w > 5:
        out["labels"].append("WIDE_QUOTE")
        return out
    out["scorable"] = True
    is_line = leg.get("market") in LINE_MK
    yes = leg.get("side") == "yes"
    if ask < 0.30:
        out["labels"].append("R_SUB30_ASK")            # 88M exclusion: already our practice, telemetry only
    if 0.50 <= ask < 0.70:
        out["labels"].append("R_BAND_50_70")           # 88M entry band: null, telemetry only
    if leg.get("is_prot") and yes and ask < 0.96:
        out["labels"].append("PROT_YES_UNDER_96")      # standing rule reminder (placed legs: -6.4 pp at 90-96c)
    if sport == "ncaab" and is_line and yes and mid >= 0.95 and w <= 3:
        out["s960_1"] = True
        out["labels"].append("S960_1_NCAAB_YES95")     # no-upset / no-extreme-under leg; shadow lead
    mp = leg.get("model_p")
    if mp is not None:
        out["model_edge_pp"] = round(100 * (mp - mid), 2)
        if sport == "ncaab" and is_line and mid >= 0.90 and (mp - mid) >= 0.03 and w <= 3:
            out["s960_2"] = True
            out["labels"].append("S960_2_MODEL_GE3_AT90")
        if (mp - mid) >= 0.03 and 0.85 <= mid < 0.90:
            out["labels"].append("MODEL_EDGE_85_90_NO_SIGNAL")
    return out


def _selftest():
    R = "/workspace/master-betting/research/claude_architect/reports"
    agg = {}
    n = 0
    with open(R + "/CLA-951_scripts/p951.jsonl") as f:
        for ln in f:
            r = json.loads(ln)
            if r.get("y") is None:
                continue
            row = leg_row({"leg_id": r["l"], "sport": r["s"], "market": r["mk"], "side": r["side"], "bid": r["b"],
                           "ask": r["a"], "model_p": r.get("cp"), "is_prot": "PROT" in r["tk"]})
            n += 1
            for lb in row["labels"] + (["SCORABLE"] if row["scorable"] else []):
                a = agg.setdefault(lb, [0, 0, 0.0])
                a[0] += 1
                a[1] += int(r["y"])
                a[2] += row["p_leg"] or 0.0
    print("rows", n)
    for lb, (c, h, sm) in sorted(agg.items()):
        print(lb, json.dumps({"n": c, "hit": round(100.0 * h / c, 2), "mean_p_leg": round(100.0 * sm / c, 2)}))
    assert leg_row({"sport": "tennis", "bid": 0.5, "ask": 0.52})["labels"] == ["OUT_OF_SCOPE_SPORT"]
    assert leg_row({"sport": "nba", "market": "player_points", "side": "yes", "bid": 0.91, "ask": 0.93,
                    "is_prot": True})["labels"] == ["PROT_YES_UNDER_96"]
    x = leg_row({"sport": "ncaab", "market": "spread", "side": "yes", "bid": 0.96, "ask": 0.97, "model_p": 0.95})
    assert x["s960_1"] and not x["s960_2"] and x["p_leg"] == 0.965 and x["offset_side"] == 0.0
    print("asserts ok")


if __name__ == "__main__":
    sys.exit(_selftest())
