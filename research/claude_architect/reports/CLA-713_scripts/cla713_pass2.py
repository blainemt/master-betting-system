#!/usr/bin/env python3
"""CLA-713 pass 2: valid-book steam cells, PROT floor bands, ticket miss attribution,
Dabble same-game pairs. Reads only CLA-713 outputs (shadow rows from pre-holdout data)."""
import json, math, os, sys
from collections import defaultdict

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-713_scripts"
sys.path.insert(0, OUT)
from cla713_live_gate_v2 import standing_flags, ACTION_RANK  # noqa: E402
from cla713_followthrough_tests import st, steam_class, uniq_wave  # noqa: E402  (re-runs pass 1; fine, deterministic)

rows = [json.loads(l) for l in open(os.path.join(OUT, "shadow_cla713_placed_legs.jsonl"))]
res = {}

# 1. steam on valid books only (bid >= 0.30, width <= 8c, fill-book mid)
ul = [dict(x, p=x["p_use"], g=x["game"]) for x in uniq_wave(rows) if x["p_use"] is not None]
valid = [x for x in ul if x["bid"] is not None and x["bid"] >= 0.30 and x["width"] is not None and x["width"] <= 0.0801]
res["valid_book_legs"] = len(valid)
for key in ("steam_c", "steam_trk_c"):
    cells = defaultdict(list)
    for x in valid:
        cells[steam_class(x[key])].append(x)
    res["steam_valid|" + key] = {k: {"all": st(v), "h1": st([x for x in v if x["d"] <= "2026-12-15"]),
                                     "h2": st([x for x in v if x["d"] > "2026-12-15"])} for k, v in sorted(cells.items())}

# 2. PROT floor YES by submit-mid band (valid books)
def pb(p):
    return "<0.90" if p < 0.90 else ("0.90-0.955" if p < 0.955 else ">=0.955")
cells = defaultdict(list)
for x in valid:
    if x["cls"] == "PROT_FLOOR_YES":
        cells[pb(x["p"])].append(x)
        cells[pb(x["p"]) + "|" + ("pregame" if (x["lead_min"] or 0) > 0 else "inplay_or_unknown")].append(x)
res["prot_by_mid_band"] = {k: st(v) for k, v in sorted(cells.items())}

# 3. ticket miss attribution under the full v2 gate (standing rules + market state)
def removed(x):
    sport = "excluded" if x["sport_raw"] == "ncaab" else x["sport"]
    sf = standing_flags(x["family"], sport, tail_cert=True, line=1e9, series=x["series"])
    # tail cert assumed granted (we cannot re-run tail_total_boosters); generous to old tickets
    act = x["action"]
    if sf:
        act = "BLOCK"
    return ACTION_RANK[act] >= ACTION_RANK["SWAP"], act, sf


T = defaultdict(list)
for x in rows:
    T[x["ticket"]].append(x)
att = {"tickets": 0, "tickets_with_miss": 0, "misses": 0, "misses_on_removed": 0, "misses_on_requote": 0,
       "rescued_all_misses_on_removed": 0, "rescued_and_kept_ge3": 0, "kept_legs_mean": 0.0,
       "by_removal_reason": defaultdict(lambda: [0, 0])}
kept_sizes = []
exp_obs = defaultdict(lambda: [0.0, 0, 0])
for tid, legs in T.items():
    att["tickets"] += 1
    miss = [l for l in legs if l["y"] == 0]
    if miss:
        att["tickets_with_miss"] += 1
    rem_flags = [removed(l) for l in legs]
    kept = [l for l, (rm, a, s) in zip(legs, rem_flags) if not rm]
    kept_sizes.append(len(kept))
    for l, (rm, a, sf) in zip(legs, rem_flags):
        reason = (sf[0] if sf else (next((f for f in l["flags"] if f.startswith(("G4_", "G3_NO", "G3_EMPTY", "G3_WIDE_OVER", "FLOOR_FAIL"))), "OTHER") if rm else "KEPT"))
        att["by_removal_reason"][reason][0] += 1
        if l["y"] == 0:
            att["by_removal_reason"][reason][1] += 1
            att["misses"] += 1
            if rm:
                att["misses_on_removed"] += 1
            elif a == "REQUOTE":
                att["misses_on_requote"] += 1
        if l["p_use"] is not None:
            e = exp_obs["removed" if rm else "kept"]
            e[0] += 1 - l["p_use"]
            e[1] += 1 - l["y"]
            e[2] += 1
    if miss and all(removed(l)[0] for l in miss):
        att["rescued_all_misses_on_removed"] += 1
        if len(kept) >= 3:
            att["rescued_and_kept_ge3"] += 1
att["by_removal_reason"] = {k: {"legs": v[0], "misses": v[1], "miss_rate": round(v[1] / v[0], 3)} for k, v in sorted(att["by_removal_reason"].items())}
kept_sizes.sort()
att["kept_legs_median"] = kept_sizes[len(kept_sizes) // 2]
att["kept_legs_mean"] = round(sum(kept_sizes) / len(kept_sizes), 1)
att["tickets_with_zero_kept"] = sum(1 for k in kept_sizes if k == 0)
att["exp_vs_obs_misses"] = {k: {"legs": v[2], "exp_miss": round(v[0], 1), "obs_miss": v[1]} for k, v in exp_obs.items()}
res["ticket_attribution"] = att

# 4. Dabble same-game pair outcomes (cap 2 slips)
r713 = json.load(open(os.path.join(OUT, "results713.json")))
sl = r713["F"]["cap2"]["slate_rows"]
res["dabble_cap2_pairs"] = {"pairs": sum(s["same_game_pairs"] for s in sl),
                            "both_miss": sum(s["both_miss_pairs"] for s in sl),
                            "one_miss": sum(s["one_miss_pairs"] for s in sl),
                            "slates": len(sl), "per_slate": [{k: s[k] for k in ("d", "static_hits", "gate_hits", "gate_exp", "same_game_pairs", "both_miss_pairs")} for s in sl]}
sl1 = r713["F"]["cap1"]["slate_rows"]
res["dabble_cap1_per_slate"] = [{k: s[k] for k in ("d", "static_hits", "gate_hits", "static_exp", "gate_exp")} for s in sl1]

json.dump(res, open(os.path.join(OUT, "results713_pass2.json"), "w"), indent=1)
print(json.dumps({"valid": res["valid_book_legs"], "prot": res["prot_by_mid_band"], "att": {k: v for k, v in att.items() if k != "by_removal_reason"}}))
