#!/usr/bin/env python3
"""CLA-812 T3: Dec 28 pool builds, PRICES ONLY (no outcomes are read; Dec 27+
results are sealed).

Part A, build-to-build drift at real Kalshi build leads, per (sport, leg_type):
  mid move, floor loss on p_use = min(mid, best_p), sharp/model gap, *PROT ask
  >= 0.96 share and width persistence, dropout.
Part B, lint of the 11:55 rung files against lsr812 rules (see report section 5).

Inputs: data/prewarm_pool/pool_20261228T*.json and rung_*.json (read-only).
Outputs: t3_drift.json, t3_lint.json, t3_lint_legs.jsonl beside this script.
"""
import glob
import json
import math
import os
from collections import defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
POOL = "/workspace/master-betting/data/prewarm_pool"
FLOOR = 0.90
PROT_MIN_ASK = 0.96


def ts(s):
    if s is None:
        return None
    s = s.replace("Z", "+00:00")
    return datetime.fromisoformat(s).astimezone(timezone.utc).timestamp()


def leg_view(l, gen):
    a, b = l.get("side_ask"), l.get("side_bid")
    if a is None or b is None:
        return None
    mid = (a + b) / 2
    bp = l.get("best_p") if l.get("prob_source") in ("model", "sharp") else None
    st = ts(l.get("start_utc"))
    return {"tk": l["ticker"], "s": l.get("side", "yes"), "sp": l.get("sport"), "lt": l.get("leg_type") or l.get("kind"),
            "kind": l.get("kind"), "gk": l.get("game_key"), "player": l.get("player"), "team": l.get("team"),
            "prot": bool(l.get("protected")), "a": a, "b": b, "mid": mid, "w": round(100 * (a - b)),
            "bp": bp, "ps": l.get("prob_source"), "p_use": min(mid, bp) if bp is not None else mid,
            "lead": (st - gen) / 60 if st else None, "phase": l.get("phase"), "start": st,
            "sharp_age": l.get("sharp_age_min"), "tail_vetted": l.get("tail_vetted"), "line": l.get("line")}


def part_a():
    obs = defaultdict(list)
    gens = []
    for f in sorted(glob.glob(os.path.join(POOL, "pool_20261228T*.json"))):
        q = json.load(open(f))
        g = ts(q["generated_pt"])
        gens.append(g)
        for l in q["legs"]:
            v = leg_view(l, g)
            if v is None or v["lead"] is None or v["lead"] <= 0:
                continue
            v["gen"] = g
            obs[v["tk"] + "|" + v["s"]].append(v)
    last_gen = max(gens)
    groups = defaultdict(list)
    for k, vs in obs.items():
        vs.sort(key=lambda x: x["gen"])
        f = vs[0]
        L = vs[-1]
        if (L["gen"] - f["gen"]) < 3600:
            continue
        groups[(f["sp"], f["lt"])].append((f, L, vs))
    out = []
    for (sp, lt), items in sorted(groups.items()):
        n = len(items)

        def share(pred):
            return round(sum(1 for it in items if pred(*it)) / n, 4)
        rec = {"sp": sp, "lt": lt, "n_legs": n,
               "lead_first_med_min": sorted(it[0]["lead"] for it in items)[n // 2],
               "lead_last_med_min": sorted(it[1]["lead"] for it in items)[n // 2],
               "mean_dmid_c": round(100 * sum(it[1]["mid"] - it[0]["mid"] for it in items) / n, 2),
               "share_absdmid_ge2c": share(lambda f, L, v: abs(L["mid"] - f["mid"]) >= 0.0199),
               "floor_lost_p_use": share(lambda f, L, v: f["p_use"] >= FLOOR and L["p_use"] < FLOOR),
               "floor_lost_mid": share(lambda f, L, v: f["mid"] >= FLOOR and L["mid"] < FLOOR),
               "rose_into_floor_p_use": share(lambda f, L, v: f["p_use"] < FLOOR and L["p_use"] >= FLOOR),
               "ever_below_floor_between": share(lambda f, L, v: f["p_use"] >= FLOOR and any(x["p_use"] < FLOOR for x in v)),
               "dropped_before_last_build": share(lambda f, L, v: L["gen"] < last_gen - 60 and L["start"] > last_gen)}
        withp = [it for it in items if it[1]["bp"] is not None]
        if withp:
            m = len(withp)
            rec.update({"n_with_best_p": m,
                        "mean_mid_minus_bestp_c_last": round(100 * sum(it[1]["mid"] - it[1]["bp"] for it in withp) / m, 2),
                        "share_bestp_binds_last": round(sum(1 for it in withp if it[1]["bp"] < it[1]["mid"]) / m, 4),
                        "share_absgap_ge3c_last": round(sum(1 for it in withp if abs(it[1]["mid"] - it[1]["bp"]) >= 0.0299) / m, 4),
                        "mean_dbestp_pp": round(100 * sum(it[1]["bp"] - (it[0]["bp"] if it[0]["bp"] is not None else it[1]["bp"]) for it in withp) / m, 2),
                        "floor_lost_bestp_only": round(sum(1 for it in withp if it[0]["bp"] is not None and it[0]["bp"] >= FLOOR and it[1]["bp"] < FLOOR) / m, 4)})
        if lt == "prot_yes_floor":
            rec.update({"ask_ge96_first": share(lambda f, L, v: f["a"] >= PROT_MIN_ASK),
                        "ask_ge96_last": share(lambda f, L, v: L["a"] >= PROT_MIN_ASK),
                        "crossed_below96": share(lambda f, L, v: f["a"] >= PROT_MIN_ASK and L["a"] < PROT_MIN_ASK),
                        "crossed_above96": share(lambda f, L, v: f["a"] < PROT_MIN_ASK and L["a"] >= PROT_MIN_ASK),
                        "wide5_first": share(lambda f, L, v: f["w"] >= 5),
                        "wide5_last": share(lambda f, L, v: L["w"] >= 5),
                        "wide5_persist_given_first": (round(sum(1 for f, L, v in items if f["w"] >= 5 and L["w"] >= 5) /
                                                            max(1, sum(1 for f, L, v in items if f["w"] >= 5)), 4))})
        out.append(rec)
    return {"builds": len(gens), "keys_total": len(obs), "groups": out}


def lint_leg(v, seen_game, seen_player, seen_total_no):
    t = []
    if v["sp"] == "NCAAB":
        t.append("BLOCK_NCAAB")
    if v["s"] == "yes" and v["kind"] == "prot_prop" and not v["prot"]:
        t.append("BLOCK_YES_PROP_NOT_PROT")
    if v["kind"] == "prot_prop" and v["s"] == "no":
        t.append("BLOCK_PLAYER_NO_CEILING")
    if v["kind"] == "prot_prop" and v["s"] == "yes" and v["a"] < PROT_MIN_ASK:
        t.append("BLOCK_PROT_ASK_LT_96")
    if v["w"] >= 5:
        t.append("BLOCK_WIDTH_GE_5C")
    if v["p_use"] < FLOOR:
        t.append("BLOCK_P_USE_LT_90")
    if v["bp"] is None:
        t.append("WARN_NO_MODEL_OR_SHARP_P")
    elif v["a"] > 0 and math.log(v["a"] / v["p_use"]) > 0.025:
        t.append("WARN_ASK_ABOVE_P_USE_2_5PCT")
    if v["lead"] is not None and v["lead"] > 720:
        t.append("HOLD_LEAD_GT_12H")
    if v["lead"] is not None and v["lead"] < 10:
        t.append("BLOCK_LEAD_LT_10M")
    if v["kind"] in ("team_total", "spread") and v["s"] == "no" and v["sp"] == "NFL" and v["kind"] == "team_total":
        t.append("WARN_NFL_TOTAL_FAT_TAIL")
    if seen_game[v["gk"]] > 3:
        t.append("CAP_GAME_GT_3")
    if v["player"] and seen_player[v["player"]] > 1:
        t.append("CAP_PLAYER_GT_1")
    if v["s"] == "no" and v["kind"] == "team_total" and seen_total_no[v["gk"]] > 1:
        t.append("CAP_TOTAL_NO_PER_GAME_GT_1")
    return t


def part_b():
    res = {"rungs": [], "cross_rung": {}}
    use = defaultdict(int)
    rows = []
    for r in ("100X", "250X", "500X", "1000X"):
        q = json.load(open(os.path.join(POOL, "rung_%s.json" % r)))
        g = ts(q["generated_pt"])
        views = [leg_view(l, g) for l in q["legs"]]
        views = [v for v in views if v]
        sg, spl, stn = defaultdict(int), defaultdict(int), defaultdict(int)
        tags = defaultdict(int)
        clean = []
        for v in sorted(views, key=lambda x: -x["p_use"]):
            sg[v["gk"]] += 1
            if v["player"]:
                spl[v["player"]] += 1
            if v["s"] == "no" and v["kind"] == "team_total":
                stn[v["gk"]] += 1
            tg = lint_leg(v, sg, spl, stn)
            for x in tg:
                tags[x] += 1
            use[v["tk"] + "|" + v["s"]] += 1
            blocking = [x for x in tg if x.startswith("BLOCK") or x.startswith("CAP")]
            rows.append({"rung": r, "tk": v["tk"], "s": v["s"], "sp": v["sp"], "lt": v["lt"], "a": v["a"],
                         "w": v["w"], "mid": round(v["mid"], 4), "best_p": v["bp"], "p_use": round(v["p_use"], 4),
                         "lead_min": round(v["lead"]) if v["lead"] is not None else None, "tags": tg})
            if not blocking:
                clean.append(v)
        prod_ask = math.prod(v["a"] for v in views)
        prod_p = math.prod(v["p_use"] for v in views)
        cp_a = math.prod(v["a"] for v in clean) if clean else None
        cp_p = math.prod(v["p_use"] for v in clean) if clean else None
        res["rungs"].append({"rung": r, "n_legs": len(views), "posted_mult_file": q["posted_mult"],
                             "inv_prod_ask": round(1 / prod_ask, 2), "joint_p_use": prod_p,
                             "max_legs_per_game": max(sg.values()), "games": len(sg),
                             "by_sport": dict(sorted(((s, sum(1 for v in views if v["sp"] == s)) for s in {v["sp"] for v in views}))),
                             "tags": dict(sorted(tags.items(), key=lambda kv: -kv[1])),
                             "clean_legs": len(clean),
                             "clean_inv_prod_ask": round(1 / cp_a, 2) if cp_a else None,
                             "clean_joint_p_use": cp_p})
    res["cross_rung"] = {"legs_in_more_than_2_rungs": sum(1 for k, c in use.items() if c > 2), "unique_legs": len(use)}
    with open(os.path.join(HERE, "t3_lint_legs.jsonl"), "w") as f:
        for x in rows:
            f.write(json.dumps(x) + "\n")
    return res


if __name__ == "__main__":
    a = part_a()
    json.dump(a, open(os.path.join(HERE, "t3_drift.json"), "w"), indent=1)
    b = part_b()
    json.dump(b, open(os.path.join(HERE, "t3_lint.json"), "w"), indent=1)
    print("builds", a["builds"], "keys", a["keys_total"])
    for g in a["groups"]:
        print(json.dumps(g))
    for r in b["rungs"]:
        print(json.dumps(r))
    print(json.dumps(b["cross_rung"]))
