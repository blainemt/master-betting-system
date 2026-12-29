#!/usr/bin/env python3
"""CLA-267 parity and sensitivity checks (reads JSONL extracts only).

Usage: python3 -I parity_check.py <obs.jsonl> <tl2.jsonl> <replay_wf.jsonl> <nested_pairs.jsonl> <shadow_replay.jsonl>
"""
import json
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla267_findings_shadow as m  # noqa: E402

obs, tl2, wf, pairs, shadow = sys.argv[1:6]
out = {}

# 1. ticket-by-ticket parity with the CLA-206 jq replay
ref = {r["tk"]: r for r in m.read_jsonl(wf)}
mine = {r["ticket_id"]: r for r in m.read_jsonl(shadow)}
diff = []
for tk, r in ref.items():
    s = mine.get(tk)
    if s is None:
        diff.append({"tk": tk, "why": "missing in shadow"})
        continue
    reach_ref = r["posted"] >= r["target"]
    if s["rung_valid"] != reach_ref or s["trim"]["n_surplus"] != r["hiask"]["n"]:
        diff.append({"tk": tk, "tag": r["tag"], "target": r["target"], "posted_ref": r["posted"],
                     "posted_mine": s["posted_multiple"], "A_ref": r["A"], "A_mine": s["ask_product"],
                     "n_ref": r["hiask"]["n"], "n_mine": s["trim"]["n_surplus"], "miss_ref": r["hiask"]["miss"],
                     "e_ref": r["e"], "e_mine": s["resid"], "over_ref": r["overg"], "over_mine": s["over_ratio"]})
out["parity"] = {"ref_rows": len(ref), "mine_rows": len(mine), "differences": diff,
                 "ref_totals": {"tickets": sum(1 for r in ref.values() if r["hiask"]["n"] > 0),
                                "legs": sum(r["hiask"]["n"] for r in ref.values()),
                                "misses": sum(r["hiask"]["miss"] for r in ref.values()),
                                "prot": sum(r["hiask"]["prot"] for r in ref.values())},
                 "max_abs_lnA_gap": round(max(abs(math.log(ref[t]["A"] / mine[t]["ask_product"])) for t in ref if t in mine), 6),
                 "max_abs_resid_gap": round(max(abs(ref[t]["e"] - mine[t]["resid"]) for t in ref if t in mine), 4)}

# 2. margin sensitivity of the trim (walk-forward curves, real fills)
panel = m.load_panel(obs)
curves = m.walk_forward_curves(panel)
legs_by = defaultdict(list)
rows = list(m.read_jsonl(tl2))
for r in rows:
    legs_by[r["tk"]].append(r)
sens = []
for margin in (0.0, 0.05, 0.08, 0.10, 0.15):
    a = defaultdict(float)
    for r in panel:
        if r["src"] != "fill" or r.get("target") is None or r["day"] not in curves:
            continue
        legs = legs_by.get(r["tk"]) or []
        if not legs or len(legs) != r["n"] or any(l["a"] is None for l in legs):
            continue
        L = [{"ticker": l["m"] + ":" + l["s"], "ask": l["a"], "y": l["y"]} for l in legs]
        t = m.trim_to_rung(L, r["P"], r["target"], curves[r["day"]], margin=margin)
        if not t["valid"]:
            continue
        a["reachable"] += 1
        A = math.exp(sum(math.log(l["ask"]) for l in L))
        a["exp_wins_before"] += A
        a["exp_wins_after"] += math.exp(sum(math.log(l["ask"]) for l in t["keep"]))
        if t["surplus"]:
            a["tickets"] += 1
            a["legs"] += len(t["surplus"])
            a["misses"] += sum(1 - l["y"] for l in t["surplus"])
            a["ask_sum"] += sum(l["ask"] for l in t["surplus"])
            a["saved"] += int(all(l["y"] == 1 for l in t["keep"]) and any(l["y"] == 0 for l in t["surplus"]))
    sens.append({"margin": margin, "tickets": int(a["tickets"]), "legs": int(a["legs"]), "misses": int(a["misses"]),
                 "mean_ask": round(a["ask_sum"] / a["legs"], 4) if a["legs"] else None, "saved": int(a["saved"]),
                 "exp_wins_before": round(a["exp_wins_before"], 4), "exp_wins_after": round(a["exp_wins_after"], 4)})
out["margin_sensitivity"] = sens

# 3. nested pairs in detail (subset price predicted from the superset fill)
det = []
for p in m.read_jsonl(pairs):
    if not (p.get("prS") and p.get("prL") and p.get("postedS") and p.get("postedL")):
        continue
    uS, uL = math.log(p["postedS"]), math.log(p["postedL"])
    b = curves.get(p["ld"])
    src = "wf" if b else "full"
    b = b or m.B_FULL
    rl = math.log(p["prL"]) + uL - m.markup(uL, b)
    act = math.log(p["prS"])
    det.append({"ld": p["ld"], "nadd": p.get("nadd"), "postedS": round(p["postedS"], 1), "postedL": round(p["postedL"], 1),
                "src": src, "resid_L": round(rl, 3), "err_carry": round(-(uS - m.markup(uS, b) - rl) - act, 3),
                "err_curve": round(-(uS - m.markup(uS, b)) - act, 3),
                "err_full_credit": round(math.log(p["prL"]) + (uL - uS) - act, 3), "S": p["S"][-9:], "L": p["L"][-9:]})
out["nested_pairs_detail"] = sorted(det, key=lambda d: (d["nadd"] or 0, d["ld"]))
out["nested_pairs_unique_tickets"] = len({d["S"] for d in det} | {d["L"] for d in det})

# 4. placed legs at 98.5c+ (unique leg-sides, earliest ticket), six core sports
std = [r for r in rows if r["sp"] != "cwbb" and r["a"] is not None and r["a"] >= m.ASK_CAP]
uniq = {}
for r in sorted(std, key=lambda r: r["ts"] or ""):
    uniq.setdefault((r["m"], r["s"]), r)
by = defaultdict(lambda: [0, 0])
for r in uniq.values():
    k = r["c7"] + "/" + r["sp"]
    by[k][0] += 1
    by[k][1] += 1 - r["y"]
    by["ALL"][0] += 1
    by["ALL"][1] += 1 - r["y"]
    if r["a"] < 0.995:
        by["ALL_below_995"][0] += 1
        by["ALL_below_995"][1] += 1 - r["y"]
out["placed_985_unique"] = {k: {"legs": v[0], "misses": v[1]} for k, v in sorted(by.items())}
tg = [s for s in mine.values()]
out["targeted_fills_with_985_leg"] = sum(1 for s in tg if any(l["ask"] >= m.ASK_CAP for l in s["legs"]))
out["targeted_max_ask"] = max(l["ask"] for s in tg for l in s["legs"])
out["flag_counts_targeted"] = {}
for s in tg:
    for k, v in s["leg_flag_counts"].items():
        out["flag_counts_targeted"][k] = out["flag_counts_targeted"].get(k, 0) + v
    for k in s["ticket_flags"]:
        out["flag_counts_targeted"]["T:" + k] = out["flag_counts_targeted"].get("T:" + k, 0) + 1
print(json.dumps(out, indent=1))
