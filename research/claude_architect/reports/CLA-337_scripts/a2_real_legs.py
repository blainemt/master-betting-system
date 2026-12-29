#!/usr/bin/env python3
"""CLA-337 pass A2: real Kalshi NHL player legs, ticket exposure, projected-unit labels, Dabble legs.

Inputs (JSONL extracts of earlier briefs; no database, no Dec 27 result is read):
  CLA-242_scripts/shadow_legs_all.jsonl   tracked + placed NHL player legs joined to as-of PP class
  CLA-242_scripts/slip_in_kalshi.jsonl    one row per placed ticket-leg (224 tickets, Dec 1-25)
  CLA-242_scripts/shadow_all.jsonl, CLA-152_scripts/prodj.jsonl, CLA-243_scripts/panel243.jsonl
  CLA-152_scripts/dabble.jsonl            313 graded Dabble NHL legs with as-of PP features
Output: res_A2_real_legs.json
"""
import json, math, os, collections, itertools

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
CUT = "2026-12-26"


def rd(p):
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                yield json.loads(l)


def clus(rows, key, y, p):
    n = len(rows)
    if n == 0:
        return None
    e = [(r[y] - r[p]) for r in rows]
    m = sum(e) / n
    g = collections.defaultdict(float)
    for r, ei in zip(rows, e):
        g[r[key]] += ei - m
    se = math.sqrt(sum(v * v for v in g.values())) / n if len(g) > 1 else None
    return {"n": n, "C": len(g), "hit": round(sum(r[y] for r in rows) / n, 4), "p": round(sum(r[p] for r in rows) / n, 4),
            "gap": round(m, 4), "se": None if se is None else round(se, 4), "z": None if not se else round(m / se, 2),
            "brier": round(sum((r[y] - r[p]) ** 2 for r in rows) / n, 5)}


def both(rows, key="slate_date"):
    """Cell against the ask and against the mid."""
    a = clus(rows, key, "result", "ask")
    if a is None:
        return None
    m = clus([r for r in rows if r.get("mid") is not None], key, "result", "mid")
    a["mid"] = None if m is None else m["p"]
    a["gap_mid"] = None if m is None else m["gap"]
    a["z_mid"] = None if m is None else m["z"]
    a["brier_mid"] = None if m is None else m["brier"]
    return a


out = {}
L = [r for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_all.jsonl")) if r["slate_date"] <= CUT and r["src"] != "trk_dec27"]
G = [r for r in L if r["result"] is not None and r["joined"] and r["pp_class"] not in (None, "unknown") and r["ask"] is not None]
T = [r for r in G if r["src"] in ("trk_dec03_21", "ft_dec26") and r["quote_before_start"] and r["width"] is not None and round(r["width"], 3) < 0.05]
PL = [r for r in G if r["src"] == "placed_dec01_22"]
out["counts"] = {"graded_joined": len(G), "tracked_tight": len(T), "placed_unique": len(PL),
                 "tracked_dates": sorted({r["slate_date"] for r in T}), "placed_dates": len({r["slate_date"] for r in PL})}

# ---------------------------------------------------------------- 1. class x ask band, tracked NO legs
BANDS = ((0.80, 0.85, "a80_85"), (0.85, 0.90, "a85_90"), (0.90, 0.95, "a90_95"), (0.95, 1.01, "a95"), (0.85, 1.01, "a85"), (0.90, 1.01, "a90"))
c1 = {}
NO = [r for r in T if r["side"] == "no"]
for lo, hi, tag in BANDS:
    sel = [r for r in NO if lo <= r["ask"] < hi]
    c1[tag] = {"all": both(sel)}
    for c in ("PP1", "PP2", "noPP"):
        c1[tag][c] = both([r for r in sel if r["pp_class"] == c])
out["1_tracked_NO_by_class_band"] = c1
c1r = {}
for rung in (1, 2, 3):
    for c in ("PP1", "PP2", "noPP"):
        c1r["rung%d_%s_a85" % (rung, c)] = both([r for r in NO if r["rung"] == rung and r["pp_class"] == c and r["ask"] >= 0.85])
out["1b_tracked_NO_by_rung_class_ask85"] = c1r
YES = [r for r in T if r["side"] == "yes"]
out["1c_tracked_YES"] = {"all": both(YES), "PP1": both([r for r in YES if r["pp_class"] == "PP1"]),
                         "ask_ge85": both([r for r in YES if r["ask"] >= 0.85])}

# ---------------------------------------------------------------- 2. candidate selection rules, NO legs, ask 85-95c
dates = sorted({r["slate_date"] for r in NO})
split = dates[len(dates) // 2]
RULES = {
    "S0_all": lambda r: True,
    "S1_off_first_unit(PP2|noPP)": lambda r: r["pp_class"] in ("PP2", "noPP"),
    "S2_PP1": lambda r: r["pp_class"] == "PP1",
    "S3_PP1_share_ge75": lambda r: r["pp_class"] == "PP1" and (r["pp_share_l10"] or 0) >= 0.75,
    "S4_role_up": lambda r: r["pp_role_change"] == "up",
    "S5_first_unit_uncertain": lambda r: r["p_first_unit_tonight"] is not None and 0.25 <= r["p_first_unit_tonight"] <= 0.75,
    "S6_PP1_stable(p1u>=0.9,no change)": lambda r: r["pp_class"] == "PP1" and r["pp_role_change"] == "none" and (r["p_first_unit_tonight"] or 0) >= 0.9,
    "S7_noPP_stable(p1u<=0.05)": lambda r: r["pp_class"] == "noPP" and r["p_first_unit_tonight"] is not None and r["p_first_unit_tonight"] <= 0.05,
}
c2 = {}
for nm, fn in RULES.items():
    for lo, hi, tag in ((0.85, 0.951, "ask85_95"), (0.90, 1.01, "ask90")):
        sel = [r for r in NO if lo <= r["ask"] < hi and fn(r)]
        c2["%s|%s" % (nm, tag)] = {"all": both(sel), "first_half": both([r for r in sel if r["slate_date"] < split]),
                                   "second_half": both([r for r in sel if r["slate_date"] >= split])}
out["2_rule_replay_tracked_NO"] = {"split_date": split, "cells": c2}

# walk-forward class offset against the mid (NO legs, ask >= 0.85)


def lg(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def inv(x):
    return 1 / (1 + math.exp(-x))


def wf(sel, keyf, base="mid", min_n=20):
    hist = collections.defaultdict(lambda: [0, 0, 0.0])
    res = []
    for d in sorted({r["slate_date"] for r in sel}):
        today = [r for r in sel if r["slate_date"] == d]
        for r in today:
            n, h, sp_ = hist[keyf(r)]
            off = (lg((h + 2) / (n + 4)) - lg(sp_ / n)) if n >= min_n else 0.0
            res.append({"d": d, "y": r["result"], "p": r[base], "q": inv(lg(r[base]) + off)})
        for r in today:
            hh = hist[keyf(r)]
            hh[0] += 1; hh[1] += r["result"]; hh[2] += r[base]
    n = len(res)
    dv = [((x["y"] - x["q"]) ** 2 - (x["y"] - x["p"]) ** 2) for x in res]
    m = sum(dv) / n
    g = collections.defaultdict(float)
    for x, v in zip(res, dv):
        g[x["d"]] += v - m
    se = math.sqrt(sum(v * v for v in g.values())) / n
    return {"n": n, "C": len(g), "brier_base": round(sum((x["y"] - x["p"]) ** 2 for x in res) / n, 5),
            "brier_rule": round(sum((x["y"] - x["q"]) ** 2 for x in res) / n, 5), "diff": round(m, 5), "se": round(se, 5),
            "z": round(m / se, 2) if se else None}


sel = [r for r in NO if r["ask"] >= 0.85 and r["mid"] is not None]
out["2b_walk_forward_vs_mid"] = {"class_offset": wf(sel, lambda r: r["pp_class"]),
                                 "class_x_rung_offset": wf(sel, lambda r: (r["pp_class"], r["rung"])),
                                 "role_change_offset": wf(sel, lambda r: r["pp_role_change"] or "na")}

# ---------------------------------------------------------------- 3. placed unique legs, against the ask
c3 = {}
for ser in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST"):
    for c in ("PP1", "PP2", "noPP"):
        sel = [r for r in PL if r["series"] == ser and r["side"] == "no" and r["pp_class"] == c]
        c3["%s_NO_%s" % (ser, c)] = clus(sel, "slate_date", "result", "ask")
        sel9 = [r for r in sel if r["ask"] >= 0.90]
        c3["%s_NO_%s_ask90" % (ser, c)] = clus(sel9, "slate_date", "result", "ask")
    c3["%s_NO_all" % ser] = clus([r for r in PL if r["series"] == ser and r["side"] == "no"], "slate_date", "result", "ask")
c3["YES_all"] = clus([r for r in PL if r["side"] == "yes"], "slate_date", "result", "ask")
out["3_placed_unique_legs_vs_ask"] = c3

# ---------------------------------------------------------------- 4. pairs of tracked points NO legs
byd = collections.defaultdict(list)
for r in NO:
    if r["rung"] == 2 and r["series"] == "KXNHLPTS" and r["mid"] is not None:
        byd[r["slate_date"]].append(r)


def pairs_cell(P):
    n = len(P)
    if not n:
        return None
    obs = sum(1 for a, b in P if a["result"] == 0 and b["result"] == 0) / n
    exp = sum((1 - a["mid"]) * (1 - b["mid"]) for a, b in P) / n
    hit2 = sum(1 for a, b in P if a["result"] == 1 and b["result"] == 1) / n
    exph = sum(a["mid"] * b["mid"] for a, b in P) / n
    g = collections.defaultdict(float)
    ex = [((1 if (a["result"] == 0 and b["result"] == 0) else 0) - (1 - a["mid"]) * (1 - b["mid"])) for a, b in P]
    m = sum(ex) / n
    for (a, b), e in zip(P, ex):
        g[a["slate_date"]] += e - m
    se = math.sqrt(sum(v * v for v in g.values())) / n if len(g) > 1 else None
    return {"n": n, "C": len(g), "both_miss": round(obs, 4), "both_miss_if_indep": round(exp, 4), "ratio": round(obs / exp, 3) if exp else None,
            "both_hit": round(hit2, 4), "both_hit_if_indep": round(exph, 4), "excess_miss": round(m, 4),
            "se": None if se is None else round(se, 4), "z": None if not se else round(m / se, 2)}


same_unit, same_team_mixed, cross_team, other_game = [], [], [], []
for d, rows in byd.items():
    rows = sorted(rows, key=lambda r: r["leg"])
    for a, b in itertools.combinations(rows, 2):
        if a["kalshi_code_key"] == b["kalshi_code_key"] and a["team"] == b["team"]:
            continue
        if a["team"] == b["team"]:
            if a["pp_class"] == "PP1" and b["pp_class"] == "PP1":
                same_unit.append((a, b))
            else:
                same_team_mixed.append((a, b))
        elif a["event_id"] == b["event_id"]:
            cross_team.append((a, b))
        else:
            other_game.append((a, b))
out["4_pairs_tracked_points_NO2"] = {"same_team_both_PP1": pairs_cell(same_unit), "same_team_other": pairs_cell(same_team_mixed),
                                     "same_game_cross_team": pairs_cell(cross_team), "other_game_same_date": pairs_cell(other_game)}

# ---------------------------------------------------------------- 5. tickets: NHL player legs per ticket and per team
cls_of = {}
for r in L:
    if r["src"] == "placed_dec01_22":
        cls_of[r["leg"]] = r
tk = collections.defaultdict(list)
for r in rd(os.path.join(R, "CLA-242_scripts", "slip_in_kalshi.jsonl")):
    if r["slate_date"] <= CUT:
        tk[r["slip_id"]].append(r)
n_pts_no = collections.Counter()
team_groups = collections.defaultdict(lambda: {"tickets": set(), "missed_tickets": set(), "stake": 0.0, "legs": set()})
sole = {"tickets_with_nhl_player_leg": 0, "lost_with_exactly_one_miss": 0, "of_which_the_miss_is_nhl_player_NO": 0,
        "lost_where_any_nhl_player_NO_missed": 0, "lost_total": 0}
per_ticket_groups = collections.Counter()
grp_out = collections.Counter()
for sid, legs in tk.items():
    nhl = [x for x in legs if x["sport"] == "nhl" and x["ticker"].split("-")[0] in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST")]
    n_pts_no[min(sum(1 for x in nhl if x["ticker"].startswith("KXNHLPTS") and x["side"] == "no"), 6)] += 1
    if not nhl:
        continue
    sole["tickets_with_nhl_player_leg"] += 1
    lost = legs[0]["ticket_won"] is False
    misses = [x for x in legs if x["result"] == "miss"]
    nhl_miss = [x for x in nhl if x["result"] == "miss" and x["side"] == "no"]
    if lost:
        sole["lost_total"] += 1
        if nhl_miss:
            sole["lost_where_any_nhl_player_NO_missed"] += 1
        if len(misses) == 1:
            sole["lost_with_exactly_one_miss"] += 1
            if nhl_miss:
                sole["of_which_the_miss_is_nhl_player_NO"] += 1
    stake = -(legs[0]["ticket_pnl"] or 0) if lost else 0.0
    gcount = collections.Counter()
    gmiss = collections.Counter()
    for x in nhl:
        j = cls_of.get(x["leg"])
        if j is None or j.get("team") is None:
            continue
        key = (x["slate_date"], j["team"])
        gcount[key] += 1
        if x["result"] == "miss":
            gmiss[key] += 1
        g = team_groups[key]
        g["tickets"].add(sid); g["legs"].add(x["leg"])
        if x["result"] == "miss":
            g["missed_tickets"].add(sid)
        g["stake"] += 0  # placeholder; stake added once per ticket below
    for key in gcount:
        team_groups[key]["stake"] += stake
        per_ticket_groups[min(gcount[key], 4)] += 1
        grp_out[(min(gcount[key], 3), "miss2+" if gmiss[key] >= 2 else "miss1" if gmiss[key] == 1 else "clean")] += 1
tg = sorted(team_groups.items(), key=lambda kv: -len(kv[1]["tickets"]))
out["5_tickets"] = {
    "tickets": len(tk),
    "tickets_by_n_KXNHLPTS_NO_legs(6=6+)": dict(sorted(n_pts_no.items())),
    "sole_miss": sole,
    "team_groups": len(tg),
    "ticket_team_groups_by_legs_in_group(4=4+)": dict(sorted(per_ticket_groups.items())),
    "ticket_team_groups_outcome": {"%d_legs|%s" % k: v for k, v in sorted(grp_out.items())},
    "slate_team_groups_by_tickets_holding": {
        "groups": len(tg),
        "held_by_1": sum(1 for k, v in tg if len(v["tickets"]) == 1),
        "held_by_2_4": sum(1 for k, v in tg if 2 <= len(v["tickets"]) <= 4),
        "held_by_5_9": sum(1 for k, v in tg if 5 <= len(v["tickets"]) <= 9),
        "held_by_10p": sum(1 for k, v in tg if len(v["tickets"]) >= 10)},
    "top_groups": [{"slate": k[0], "team": k[1], "tickets": len(v["tickets"]), "tickets_with_a_miss_in_group": len(v["missed_tickets"]),
                    "unique_legs": len(v["legs"]), "stake_usd_on_lost_tickets": round(v["stake"], 2)} for k, v in tg[:12]],
}
# share of a slate's tickets killed (>=1 miss) by its most-held team group
by_slate = collections.defaultdict(list)
for k, v in tg:
    by_slate[k[0]].append(v)
conc = []
for d, vs in sorted(by_slate.items()):
    n_t = len({s for v in vs for s in v["tickets"]})
    top = max(vs, key=lambda v: len(v["tickets"]))
    conc.append({"slate": d, "tickets_with_nhl_player_legs": n_t, "max_tickets_on_one_team": len(top["tickets"]),
                 "share": round(len(top["tickets"]) / n_t, 3), "missed_in_that_group": len(top["missed_tickets"])})
out["5b_slate_concentration"] = conc

# ---------------------------------------------------------------- 6. unit labels known before the game, on SOG / points floors
lab = {}
for r in rd(os.path.join(R, "CLA-243_scripts", "panel243.jsonl")):
    lab[(r["eid"], r["k"])] = r
P = {}
for r in rd(os.path.join(R, "CLA-152_scripts", "prodj.jsonl")):
    P[(r["d"], r["t"], r["nm"])] = r
fl = []
for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_all.jsonl")):
    if r["source"] != "replay_game" or r["pp_class"] == "unknown" or r["slate_date"] > CUT:
        continue
    pj = P.get((r["slate_date"], r["team"], r["player_name"]))
    lb = lab.get((r["event_id"], r["player_key"]))
    if not pj or not lb:
        continue
    p1 = 1 - pj["sp"][0]
    fl.append({"d": r["slate_date"], "cls": r["pp_class"], "c": lb["c"], "il": lb["il"], "ib": lb["ib"], "inow": lb["inow"],
               "p": p1, "y": 1 if r["outcome"]["sog"] >= 1 else 0, "gap_days": lb["gap"],
               "p_no2": pj["pp"][0] + pj["pp"][1], "y_no2": 1 if r["outcome"]["points"] < 2 else 0})
c6 = {"joined_rows": len(fl), "labels": dict(collections.Counter(x["c"] for x in fl))}
F = [x for x in fl if x["p"] >= 0.85]
for c in ("STAY", "INCV", "UPL", "UPV", "DNL", "RET", "NONE", "NA"):
    c6["YES_sog1_p85|" + c] = clus([x for x in F if x["c"] == c], "d", "y", "p")
c6["YES_sog1_p85|PP1_in_last_unit"] = clus([x for x in F if x["cls"] == "PP1" and x["il"] is True], "d", "y", "p")
c6["YES_sog1_p85|PP1_not_in_last_unit"] = clus([x for x in F if x["cls"] == "PP1" and x["il"] is False], "d", "y", "p")
c6["YES_sog1_p85|PP1_PM_in_unit_tonight"] = clus([x for x in F if x["cls"] == "PP1" and x["inow"] is True], "d", "y", "p")
c6["YES_sog1_p85|PP1_PM_out_of_unit_tonight"] = clus([x for x in F if x["cls"] == "PP1" and x["inow"] is False], "d", "y", "p")
N2 = [dict(x, p=x["p_no2"], y=x["y_no2"]) for x in fl if x["p_no2"] >= 0.85]
for c in ("STAY", "INCV", "UPL", "UPV", "DNL", "RET", "NONE"):
    c6["NO_pts2_p85|" + c] = clus([x for x in N2 if x["c"] == c], "d", "y", "p")
out["6_unit_labels_on_production_floors"] = c6

# ---------------------------------------------------------------- 7. Dabble NHL legs
DB = []
for r in rd(os.path.join(R, "CLA-152_scripts", "dabble.jsonl")):
    f = r["f"]
    if r["date"] > CUT or r["hit"] is None:
        continue
    if f is None:
        f = {"na": None, "sh10": None, "rk5": 99}
    if f["na"] is None or f["na"] < 5 or f["sh10"] is None:
        c = "unknown"
    elif f["rk5"] <= 5 and f["sh10"] >= 0.45:
        c = "PP1"
    elif f["sh10"] >= 0.15:
        c = "PP2"
    else:
        c = "noPP"
    DB.append({"d": r["date"], "stat": r["stat"], "line": r["line"], "side": r["side"], "y": r["hit"], "pm": r["pm"], "a": r["a"], "cls": c,
               "sh10": f["sh10"]})
c7 = {"n": len(DB), "dates": len({x["d"] for x in DB}), "by_class": dict(collections.Counter(x["cls"] for x in DB))}
for side in ("more", "less"):
    for c in ("PP1", "PP2", "noPP", "unknown"):
        sel = [x for x in DB if x["side"] == side and x["cls"] == c]
        c7["%s|%s|vs_model" % (side, c)] = clus([x for x in sel if x["pm"] is not None], "d", "y", "pm")
        c7["%s|%s|vs_anchor" % (side, c)] = clus([x for x in sel if x["a"] is not None], "d", "y", "a")
for stat in ("shots_on_goal", "points", "assists", "goals"):
    for side in ("more", "less"):
        sel = [x for x in DB if x["stat"] == stat and x["side"] == side and x["pm"] is not None]
        c7["%s|%s|vs_model" % (stat, side)] = clus(sel, "d", "y", "pm")
sel = [x for x in DB if x["pm"] is not None and x["pm"] >= 0.75]
c7["model_p_ge75"] = clus(sel, "d", "y", "pm")
c7["model_p_ge75_noPP_or_PP2_less"] = clus([x for x in sel if x["side"] == "less" and x["cls"] in ("noPP", "PP2")], "d", "y", "pm")
c7["model_p_ge75_PP1"] = clus([x for x in sel if x["cls"] == "PP1"], "d", "y", "pm")
out["7_dabble_nhl_legs"] = c7

json.dump(out, open(os.path.join(HERE, "res_A2_real_legs.json"), "w"), indent=1)
print("wrote res_A2_real_legs.json", out["counts"]["graded_joined"], out["counts"]["tracked_tight"], out["counts"]["placed_unique"])
