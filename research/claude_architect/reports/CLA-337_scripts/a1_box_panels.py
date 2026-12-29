#!/usr/bin/env python3
"""CLA-337 pass A1: box-score panels for PP1 time-on-ice share leg rules.

Inputs (JSONL extracts written by earlier briefs; no database is opened):
  CLA-242_scripts/shadow_all.jsonl   as-of PP share features + game outcome per skater-game
  CLA-152_scripts/prodj.jsonl        production v3 shots/points pmfs joined to the same games
Outputs: res_A*.json beside this file.
Every feature is strictly earlier than the game it scores (checked upstream in CLA-242 stage B).
"""
import json, math, os, sys, collections, itertools

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
CUT = "2026-12-26"  # holdout lock: nothing after this slate date is read


def rd(p):
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                yield json.loads(l)


def clus(rows, key, y, p):
    """hit, mean p, gap, cluster-robust SE of the gap, Brier. rows: list of dicts."""
    n = len(rows)
    if n == 0:
        return None
    e = [(r[y] - r[p]) for r in rows]
    m = sum(e) / n
    g = collections.defaultdict(float)
    for r, ei in zip(rows, e):
        g[r[key]] += ei - m
    se = math.sqrt(sum(v * v for v in g.values())) / n if len(g) > 1 else None
    hit = sum(r[y] for r in rows) / n
    return {"n": n, "C": len(g), "hit": round(hit, 4), "p": round(sum(r[p] for r in rows) / n, 4),
            "gap": round(m, 4), "se": None if se is None else round(se, 4),
            "z": None if not se else round(m / se, 2),
            "brier": round(sum((r[y] - r[p]) ** 2 for r in rows) / n, 5)}


def lg(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def inv(x):
    return 1 / (1 + math.exp(-x))


# ---------------------------------------------------------------- load
S = []
for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_all.jsonl")):
    if r["source"] != "replay_game" or r["slate_date"] > CUT:
        continue
    S.append(r)
P = {}
for r in rd(os.path.join(R, "CLA-152_scripts", "prodj.jsonl")):
    if r["d"] > CUT:
        continue
    P[(r["d"], r["t"], r["nm"])] = r

rows = []
for r in S:
    o = r["outcome"]
    f = r["features"] or {}
    pj = P.get((r["slate_date"], r["team"], r["player_name"]))
    rows.append({
        "d": r["slate_date"], "g": r["event_id"], "t": r["team"], "o": r["opponent"], "nm": r["player_name"],
        "id": r["espn_athlete_id"], "pos": r["position"], "cls": r["pp_class"], "sh10": f.get("pp_share_l10"),
        "sd10": f.get("pp_share_sd10"), "rc": r["pp_role_change"], "rk5": f.get("pp_rank5"),
        "n45": f.get("games_ge45_l10"), "s10": f.get("sog_pg_l10"), "pt10": f.get("pts_pg_l10"),
        "toi10": f.get("toi_sec_l10"), "etp": f.get("exp_team_pp_sec"), "status": r["status"],
        "unit": r["pp1_unit_key"], "flags": r["flags"],
        "pts": o["points"], "gl": o["goals"], "ast": o["assists"], "sog": o["sog"],
        "ysh": o["pp_share"], "tpp": o["team_pp_sec"], "ypp": o["pp_sec"], "toi": o["toi_sec"],
        "sp": pj["sp"] if pj else None, "pp": pj["pp"] if pj else None,
    })
print("rows", len(rows), "with prod pmf", sum(1 for r in rows if r["sp"]), "dates", len({r["d"] for r in rows}))
K = [r for r in rows if r["cls"] != "unknown"]
out = {}

# ---------------------------------------------------------------- A. base rates by class / share band
EV = {"pts1": lambda r: r["pts"] >= 1, "pts2": lambda r: r["pts"] >= 2, "pts3": lambda r: r["pts"] >= 3,
      "g1": lambda r: r["gl"] >= 1, "g2": lambda r: r["gl"] >= 2, "a1": lambda r: r["ast"] >= 1,
      "a2": lambda r: r["ast"] >= 2, "sog1": lambda r: r["sog"] >= 1, "sog2": lambda r: r["sog"] >= 2,
      "sog3": lambda r: r["sog"] >= 3, "sog4": lambda r: r["sog"] >= 4}


def band(r):
    if r["cls"] == "PP1":
        return "PP1_ge75" if r["sh10"] >= 0.75 else ("PP1_60_75" if r["sh10"] >= 0.60 else "PP1_45_60")
    return r["cls"]


A = {}
for name, grp in (("class", lambda r: r["cls"]), ("band", band)):
    A[name] = {}
    for k, it in itertools.groupby(sorted(K, key=grp), key=grp):
        it = list(it)
        A[name][k] = {"n": len(it), **{e: round(sum(1 for r in it if fn(r)) / len(it), 4) for e, fn in EV.items()}}
out["A_base_rates"] = A

# ---------------------------------------------------------------- B. production calibration by class at 85%+ / 90%+


def cum(pmf, k):
    return sum(pmf[:k])


LEG = {
    # name: (prob from pmfs, outcome)
    "YES_sog1": (lambda r: 1 - cum(r["sp"], 1), lambda r: r["sog"] >= 1),
    "YES_sog2": (lambda r: 1 - cum(r["sp"], 2), lambda r: r["sog"] >= 2),
    "YES_sog3": (lambda r: 1 - cum(r["sp"], 3), lambda r: r["sog"] >= 3),
    "YES_pts1": (lambda r: 1 - cum(r["pp"], 1), lambda r: r["pts"] >= 1),
    "NO_pts1": (lambda r: cum(r["pp"], 1), lambda r: r["pts"] < 1),
    "NO_pts2": (lambda r: cum(r["pp"], 2), lambda r: r["pts"] < 2),
    "NO_pts3": (lambda r: cum(r["pp"], 3), lambda r: r["pts"] < 3),
    "NO_sog2": (lambda r: cum(r["sp"], 2), lambda r: r["sog"] < 2),
    "NO_sog3": (lambda r: cum(r["sp"], 3), lambda r: r["sog"] < 3),
    "NO_sog4": (lambda r: cum(r["sp"], 4), lambda r: r["sog"] < 4),
    "NO_sog5": (lambda r: cum(r["sp"], 5), lambda r: r["sog"] < 5),
}
KP = [r for r in K if r["sp"] and r["pp"]]
legs = []
for r in KP:
    for name, (pf, yf) in LEG.items():
        p = pf(r)
        legs.append({"leg": name, "d": r["d"], "g": r["g"], "t": r["t"], "id": r["id"], "cls": r["cls"], "band": band(r),
                     "sh10": r["sh10"], "sd10": r["sd10"], "rc": r["rc"], "status": r["status"], "p": p,
                     "y": 1 if yf(r) else 0, "ysh": r["ysh"], "tpp": r["tpp"], "s10": r["s10"], "pt10": r["pt10"]})
print("pmf legs", len(legs), "dates", len({l["d"] for l in legs}))
B = {}
for name in LEG:
    B[name] = {}
    for lo, hi, tag in ((0.85, 1.01, "p85"), (0.90, 1.01, "p90"), (0.85, 0.90, "p85_90"), (0.90, 0.95, "p90_95"), (0.95, 1.01, "p95")):
        sel = [l for l in legs if l["leg"] == name and lo <= l["p"] < hi]
        cell = {"all": clus(sel, "d", "y", "p")}
        for c in ("PP1", "PP2", "noPP"):
            cell[c] = clus([l for l in sel if l["cls"] == c], "d", "y", "p")
        B[name][tag] = cell
out["B_prod_calibration"] = B

# walk-forward class offset on production p (85%+ rows per leg type)


def walk_forward(sel, keyf, min_n=50):
    """For each date, shift logit(p) by the class offset learned on earlier dates only."""
    dates = sorted({l["d"] for l in sel})
    hist = collections.defaultdict(lambda: [0, 0, 0.0])  # n, hits, sum p
    res = []
    for d in dates:
        today = [l for l in sel if l["d"] == d]
        for l in today:
            n, h, sp_ = hist[keyf(l)]
            if n >= min_n:
                off = lg((h + 2) / (n + 4)) - lg(sp_ / n)
            else:
                off = 0.0
            res.append({"d": d, "y": l["y"], "p": l["p"], "q": inv(lg(l["p"]) + off), "used": n >= min_n, "k": keyf(l)})
        for l in today:
            hh = hist[keyf(l)]
            hh[0] += 1; hh[1] += l["y"]; hh[2] += l["p"]
    return res


def paired(res):
    n = len(res)
    if not n:
        return None
    dv = [((r["y"] - r["q"]) ** 2 - (r["y"] - r["p"]) ** 2) for r in res]
    m = sum(dv) / n
    g = collections.defaultdict(float)
    for r, x in zip(res, dv):
        g[r["d"]] += x - m
    se = math.sqrt(sum(v * v for v in g.values())) / n
    return {"n": n, "C": len(g), "used": sum(1 for r in res if r["used"]),
            "brier_base": round(sum((r["y"] - r["p"]) ** 2 for r in res) / n, 5),
            "brier_rule": round(sum((r["y"] - r["q"]) ** 2 for r in res) / n, 5),
            "diff": round(m, 5), "se": round(se, 5), "z": round(m / se, 2) if se else None}


WF = {}
for name in LEG:
    sel = [l for l in legs if l["leg"] == name and l["p"] >= 0.85]
    if len(sel) < 200:
        continue
    WF[name] = {"class_offset": paired(walk_forward(sel, lambda l: l["cls"])),
                "band_offset": paired(walk_forward(sel, lambda l: l["band"])),
                "pooled_offset": paired(walk_forward(sel, lambda l: "all"))}
out["B_walk_forward_offsets"] = WF

# ---------------------------------------------------------------- C. role stability inside PP1 / PP2
C = {}
for name in ("YES_sog1", "YES_sog2", "NO_pts2", "NO_pts3", "NO_sog4", "NO_sog5"):
    sel = [l for l in legs if l["leg"] == name and l["p"] >= 0.85]
    c = {}
    c["PP1_ge75"] = clus([l for l in sel if l["band"] == "PP1_ge75"], "d", "y", "p")
    c["PP1_60_75"] = clus([l for l in sel if l["band"] == "PP1_60_75"], "d", "y", "p")
    c["PP1_45_60"] = clus([l for l in sel if l["band"] == "PP1_45_60"], "d", "y", "p")
    c["role_up"] = clus([l for l in sel if l["rc"] == "up"], "d", "y", "p")
    c["role_down"] = clus([l for l in sel if l["rc"] == "down"], "d", "y", "p")
    c["unstable_sd20"] = clus([l for l in sel if l["sd10"] is not None and l["sd10"] >= 0.20], "d", "y", "p")
    c["stable_sd10"] = clus([l for l in sel if l["sd10"] is not None and l["sd10"] < 0.10 and l["cls"] == "PP1"], "d", "y", "p")
    c["status_OK"] = clus([l for l in sel if l["status"] == "OK"], "d", "y", "p")
    c["status_STALE"] = clus([l for l in sel if l["status"] == "OK_STALE"], "d", "y", "p")
    # post-mortem only (uses tonight's realised share): deployment shortfall
    c["PM_deploy_down25_PP1"] = clus([l for l in sel if l["cls"] == "PP1" and l["ysh"] is not None and l["tpp"] >= 120 and l["ysh"] - l["sh10"] <= -0.25], "d", "y", "p")
    c["PM_deploy_held_PP1"] = clus([l for l in sel if l["cls"] == "PP1" and l["ysh"] is not None and l["tpp"] >= 120 and l["ysh"] - l["sh10"] > -0.25], "d", "y", "p")
    c["PM_team_pp_lt120_PP1"] = clus([l for l in sel if l["cls"] == "PP1" and l["tpp"] < 120], "d", "y", "p")
    C[name] = c
out["C_role_stability"] = C

# ---------------------------------------------------------------- D. dependence between players


def pair_stats(pairs, ea, eb=None):
    eb = eb or ea
    n = len(pairs)
    if n == 0:
        return None
    a = [1 if ea(x) else 0 for x, _ in pairs]
    b = [1 if eb(y) else 0 for _, y in pairs]
    pa, pb = sum(a) / n, sum(b) / n
    p11 = sum(1 for i in range(n) if a[i] and b[i]) / n
    den = math.sqrt(pa * (1 - pa) * pb * (1 - pb))
    phi = (p11 - pa * pb) / den if den > 0 else None
    # cluster SE of the excess by game
    g = collections.defaultdict(float)
    ex = [(a[i] * b[i] - pa * pb) for i in range(n)]
    m = sum(ex) / n
    for (x, _), e in zip(pairs, ex):
        g[x["g"]] += e - m
    se = math.sqrt(sum(v * v for v in g.values())) / n
    return {"n": n, "games": len(g), "pa": round(pa, 4), "pb": round(pb, 4), "p11": round(p11, 4), "indep": round(pa * pb, 4),
            "ratio": round(p11 / (pa * pb), 3) if pa * pb > 0 else None, "phi": None if phi is None else round(phi, 4),
            "excess": round(m, 4), "se": round(se, 4), "z": round(m / se, 2) if se else None}


bygt = collections.defaultdict(list)
for r in K:
    bygt[(r["g"], r["t"])].append(r)
byg = collections.defaultdict(list)
for r in K:
    byg[r["g"]].append(r)
same_unit, pp1_pp2, cross = [], [], []
for (g, t), L in bygt.items():
    p1 = [r for r in L if r["cls"] == "PP1"]
    p2 = [r for r in L if r["cls"] == "PP2"]
    same_unit += list(itertools.combinations(p1, 2))
    pp1_pp2 += [(a, b) for a in p1 for b in p2]
for g, L in byg.items():
    teams = sorted({r["t"] for r in L})
    if len(teams) == 2:
        a_ = [r for r in L if r["t"] == teams[0] and r["cls"] == "PP1"]
        b_ = [r for r in L if r["t"] == teams[1] and r["cls"] == "PP1"]
        cross += [(a, b) for a in a_ for b in b_]
# different games, same date: one PP1 skater per team, pairs across games
byd = collections.defaultdict(list)
for r in K:
    if r["cls"] == "PP1":
        byd[r["d"]].append(r)
xgame = []
for d, L in byd.items():
    L = sorted(L, key=lambda r: (r["g"], r["t"], r["id"]))
    for i in range(len(L)):
        for j in range(i + 1, len(L)):
            if L[i]["g"] != L[j]["g"] and (hash((L[i]["id"], L[j]["id"])) % 7 == 0):
                xgame.append((L[i], L[j]))
D = {}
for nm, pairs in (("same_unit_PP1", same_unit), ("PP1_x_PP2_teammate", pp1_pp2), ("PP1_cross_team_same_game", cross), ("PP1_other_game_same_date", xgame)):
    D[nm] = {e: pair_stats(pairs, fn) for e, fn in EV.items() if e in ("pts1", "pts2", "pts3", "g1", "a1", "sog2", "sog3")}
    # co-miss of two YES SOG 2+ floors (both under 2)
    D[nm]["miss_sog2_both"] = pair_stats(pairs, lambda r: r["sog"] < 2)
    D[nm]["miss_pts1_both"] = pair_stats(pairs, lambda r: r["pts"] < 1)
# halves for the headline cell
ds = sorted({a["d"] for a, _ in same_unit})
mid = ds[len(ds) // 2]
D["same_unit_PP1_halves"] = {"split": mid,
                             "pts2_h1": pair_stats([p for p in same_unit if p[0]["d"] < mid], EV["pts2"]),
                             "pts2_h2": pair_stats([p for p in same_unit if p[0]["d"] >= mid], EV["pts2"]),
                             "sog2_h1": pair_stats([p for p in same_unit if p[0]["d"] < mid], EV["sog2"]),
                             "sog2_h2": pair_stats([p for p in same_unit if p[0]["d"] >= mid], EV["sog2"])}
# unit-level: how many of a team's PP1 skaters reach 2+ points in one game
cnt = collections.Counter()
for (g, t), L in bygt.items():
    p1 = [r for r in L if r["cls"] == "PP1"]
    if len(p1) >= 3:
        cnt[min(sum(1 for r in p1 if r["pts"] >= 2), 4)] += 1
D["unit_games_by_n_PP1_with_2plus_points"] = dict(sorted(cnt.items()))
out["D_dependence"] = D

# ---------------------------------------------------------------- E. PP1 legs against game-level booster events
tg = collections.defaultdict(lambda: collections.defaultdict(int))
for r in rows:
    tg[r["g"]][r["t"]] += r["gl"]
E = {}
ev_game = {
    "total_ge7": lambda own, opp: own + opp >= 7, "total_ge8": lambda own, opp: own + opp >= 8,
    "total_ge10": lambda own, opp: own + opp >= 10, "total_le4": lambda own, opp: own + opp <= 4,
    "team_ge4": lambda own, opp: own >= 4, "team_ge5": lambda own, opp: own >= 5,
    "team_wins_by2": lambda own, opp: own - opp >= 2, "team_loses_by2": lambda own, opp: opp - own >= 2,
    "opp_ge4": lambda own, opp: opp >= 4,
}
p1rows = [r for r in K if r["cls"] == "PP1" and len(tg[r["g"]]) == 2]
for en, fn in ev_game.items():
    cell = {}
    for an, af in (("pts2", EV["pts2"]), ("pts3", EV["pts3"]), ("g1", EV["g1"]), ("sog3", EV["sog3"]), ("pts0", lambda r: r["pts"] == 0)):
        n = len(p1rows)
        a = [1 if af(r) else 0 for r in p1rows]
        b = []
        for r in p1rows:
            own = tg[r["g"]][r["t"]]
            opp = sum(v for k, v in tg[r["g"]].items() if k != r["t"])
            b.append(1 if fn(own, opp) else 0)
        pa, pb = sum(a) / n, sum(b) / n
        p11 = sum(1 for i in range(n) if a[i] and b[i]) / n
        den = math.sqrt(pa * (1 - pa) * pb * (1 - pb))
        cell[an] = {"n": n, "p_player": round(pa, 4), "p_game": round(pb, 4), "p_game_given_player": round(p11 / pa, 4) if pa else None,
                    "p_player_given_game": round(p11 / pb, 4) if pb else None, "phi": round((p11 - pa * pb) / den, 4) if den else None}
    E[en] = cell
games = {g: v for g, v in tg.items() if len(v) == 2}
tot = [sum(v.values()) for v in games.values()]
E["game_totals_excl_shootout_goal"] = {"games": len(tot), "ge7": round(sum(1 for x in tot if x >= 7) / len(tot), 4),
                                       "ge8": round(sum(1 for x in tot if x >= 8) / len(tot), 4),
                                       "ge9": round(sum(1 for x in tot if x >= 9) / len(tot), 4),
                                       "ge10": round(sum(1 for x in tot if x >= 10) / len(tot), 4)}
# expected PP seconds (as-of) against tail totals, walk-forward tercile cut
gt = {}
for r in rows:
    if r["etp"] is not None and r["g"] in games:
        gt.setdefault(r["g"], {"d": r["d"], "etp": {}})["etp"][r["t"]] = r["etp"]
gl = sorted(({"g": g, "d": v["d"], "x": sum(v["etp"].values()), "tot": sum(games[g].values())} for g, v in gt.items() if len(v["etp"]) == 2), key=lambda z: z["d"])
hi, lo = [], []
for i, z in enumerate(gl):
    prior = sorted(q["x"] for q in gl if q["d"] < z["d"])
    if len(prior) < 60:
        continue
    c_hi = prior[int(len(prior) * 2 / 3)]
    c_lo = prior[int(len(prior) / 3)]
    (hi if z["x"] >= c_hi else lo if z["x"] < c_lo else []).append(z)
E["tail_total_by_expected_pp_seconds_walk_forward"] = {
    "hi_tercile": {"n": len(hi), "ge8": round(sum(1 for z in hi if z["tot"] >= 8) / max(len(hi), 1), 4), "ge10": round(sum(1 for z in hi if z["tot"] >= 10) / max(len(hi), 1), 4), "mean": round(sum(z["tot"] for z in hi) / max(len(hi), 1), 3)},
    "lo_tercile": {"n": len(lo), "ge8": round(sum(1 for z in lo if z["tot"] >= 8) / max(len(lo), 1), 4), "ge10": round(sum(1 for z in lo if z["tot"] >= 10) / max(len(lo), 1), 4), "mean": round(sum(z["tot"] for z in lo) / max(len(lo), 1), 3)}}
out["E_game_level"] = E

json.dump(out, open(os.path.join(HERE, "res_A1_box_panels.json"), "w"), indent=1)
with open(os.path.join(HERE, "pmf_legs.jsonl"), "w") as f:
    for l in legs:
        if l["p"] >= 0.80:
            f.write(json.dumps(l) + "\n")
print("wrote res_A1_box_panels.json")
