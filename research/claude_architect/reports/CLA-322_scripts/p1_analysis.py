"""CLA-322 p1: receiver role / drop-proxy leg-rule evidence. Read-only on JSONL extracts; no databases.
Inputs: CLA-227 wf_legs.jsonl + stage_b_asof.jsonl, CLA-315 nfl_graded_legs.jsonl. Output: analysis.json
All features are as-of (strictly before the game); outcomes used only for games before 2026-12-27.
"""
import json, math, collections, re, sys
R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-322_scripts/analysis.json"
res = {}

def cz(rows, key=lambda r: r["g"]):
    """rows: dicts with y,p,g. returns n, hit, mean p, gap, game-clustered z, brier."""
    n = len(rows)
    if n == 0:
        return None
    hit = sum(r["y"] for r in rows) / n
    mp = sum(r["p"] for r in rows) / n
    br = sum((r["y"] - r["p"]) ** 2 for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[key(r)] += r["y"] - r["p"]
    den = math.sqrt(sum(v * v for v in g.values()))
    z = (sum(g.values()) / den) if den > 0 else None
    return {"n": n, "games": len(g), "hit": round(hit, 4), "p": round(mp, 4), "gap_pp": round(100 * (hit - mp), 2),
            "z": None if z is None else round(z, 2), "brier": round(br, 4)}

# ---------- load ----------
hist, slate = [], []
team_of = {}
for l in open(R + "CLA-227_scripts/stage_b_asof.jsonl"):
    r = json.loads(l)
    if r["kind"] == "hist":
        hist.append(r)
        team_of[(r["pid"], r["g"])] = r["tm"]
    elif r["kind"] == "slate":
        slate.append(r)
legs = []
for l in open(R + "CLA-227_scripts/wf_legs.jsonl"):
    r = json.loads(l)
    r["tm"] = team_of.get((r["pid"], r["g"]))
    legs.append(r)
res["counts"] = {"hist": len(hist), "slate": len(slate), "wf_legs": len(legs),
                 "wf_legs_no_team": sum(1 for r in legs if r["tm"] is None),
                 "hist_zero_target_rows": sum(1 for r in hist if (r.get("act") or {}).get("tgt", 0) == 0),
                 "wf_zero_target_legs": sum(1 for r in legs if (r.get("act") or {}).get("tgt", 0) == 0)}

def tpg(r):
    return (r["T"] / r["n"]) if r.get("n") else None

def cells_for(r):
    f, tw = r["f"], r["tw"]
    c = ["all", "pos_" + r["k"]]
    c.append("deep" if f["deep"] else ("shallow" if f["shallow"] else "mid"))
    c.append("part" if f["part"] else "notpart")
    c.append("lowrel" if f["lowrel"] else "notlowrel")
    c.append("hiyac" if f["hiyac"] else "nothiyac")
    s = tw.get("snsh")
    if s is not None:
        c.append("sn>=.80" if s >= 0.80 else ("sn.65-.80" if s >= 0.65 else ("sn.50-.65" if s >= 0.50 else "sn<.50")))
    t = tpg(r)
    if t is not None:
        c.append("tpg>=8" if t >= 8 else ("tpg6-8" if t >= 6 else ("tpg4-6" if t >= 4 else "tpg<4")))
        if s is not None:
            c.append("CORE(sn>=.65&tpg>=6)" if (s >= 0.65 and t >= 6) else "NONCORE")
    cr = tw.get("croe")
    if cr is not None:
        c.append("croe<-.05" if cr < -0.05 else ("croe>+.03" if cr > 0.03 else "croe_mid"))
    return c

# ---------- A1: YES floor classes by role cell ----------
a1 = {}
for cls in ["YES_floor_rec", "YES_floor_recy", "YES_star_rec", "YES_star_recy", "NO_tight_recy", "NO_tight_rec", "NO_r4_recy", "NO_r5_recy"]:
    sub = [r for r in legs if r["c"] == cls]
    by = collections.defaultdict(list)
    for r in sub:
        for c in cells_for(r):
            by[c].append(r)
    out = {}
    for c, rr in sorted(by.items()):
        d = cz(rr)
        seas = {}
        for s in (2023, 2024, 2025, 2026):
            x = [q for q in rr if q["s"] == s]
            if x:
                seas[s] = [len(x), round(100 * (sum(q["y"] for q in x) / len(x) - sum(q["p"] for q in x) / len(x)), 1)]
        d["season_n_gap"] = seas
        out[c] = d
    a1[cls] = out
res["A1_cells"] = a1
# pooled YES floors (rec + recy, 0.90+), one cluster per game
pool = [r for r in legs if r["c"] in ("YES_floor_rec", "YES_floor_recy")]
by = collections.defaultdict(list)
for r in pool:
    for c in cells_for(r):
        by[c].append(r)
res["A1_pooled_yes90"] = {c: cz(rr) for c, rr in sorted(by.items())}

# ---------- A3: pair dependence among YES 0.90+ floors ----------
# one leg per player-game: recy floor preferred, else rec floor
pg = {}
for r in pool:
    k = (r["pid"], r["g"])
    if k not in pg or (r["mk"] == "recy" and pg[k]["mk"] != "recy"):
        pg[k] = r
one = list(pg.values())
bygame = collections.defaultdict(list)
for r in one:
    bygame[r["g"]].append(r)

def role(r):
    return "deep" if r["f"]["deep"] else ("shallow" if r["f"]["shallow"] else "mid")

pairs = collections.defaultdict(list)
for g, rr in bygame.items():
    for i in range(len(rr)):
        for j in range(i + 1, len(rr)):
            a, b = rr[i], rr[j]
            if a["tm"] is None or b["tm"] is None:
                continue
            same = a["tm"] == b["tm"]
            tags = ["same_team" if same else "opp_team"]
            if same:
                tags.append("same:" + "-".join(sorted([a["k"], b["k"]])))
                ra, rb = sorted([role(a), role(b)])
                tags.append("same:role:" + ra + "-" + rb)
                tags.append("same:role_equal" if ra == rb else "same:role_diff")
            for t in tags:
                pairs[t].append((g, a, b))

def pairstat(lst):
    n = len(lst)
    if n == 0:
        return None
    sxy = sxx = syy = 0.0
    dm = 0
    edm = 0.0
    gs = collections.defaultdict(float)
    for g, a, b in lst:
        ea, eb = a["y"] - a["p"], b["y"] - b["p"]
        sxy += ea * eb
        sxx += ea * ea
        syy += eb * eb
        gs[g] += ea * eb
        dm += (1 - a["y"]) * (1 - b["y"])
        edm += (1 - a["p"]) * (1 - b["p"])
    den = math.sqrt(sum(v * v for v in gs.values()))
    return {"pairs": n, "games": len(gs), "corr": round(sxy / math.sqrt(sxx * syy), 4) if sxx > 0 and syy > 0 else None,
            "z": round(sxy / den, 2) if den > 0 else None, "double_miss": dm, "exp_double_miss_indep": round(edm, 1)}
res["A3_pairs"] = {k: pairstat(v) for k, v in sorted(pairs.items())}
# same-player rec x recy floor pair
sp = collections.defaultdict(dict)
for r in pool:
    sp[(r["pid"], r["g"])][r["mk"]] = r
lst = [(k[1], v["rec"], v["recy"]) for k, v in sp.items() if "rec" in v and "recy" in v]
res["A3_same_player_rec_x_recy"] = pairstat(lst)

# clean-block probability: all receiver floors on a team hit, by count, vs independent product
blk = collections.defaultdict(lambda: [0, 0, 0.0])
for g, rr in bygame.items():
    bt = collections.defaultdict(list)
    for r in rr:
        if r["tm"]:
            bt[r["tm"]].append(r)
    for tm, x in bt.items():
        k = min(len(x), 4)
        blk[k][0] += 1
        blk[k][1] += int(all(q["y"] == 1 for q in x))
        pr = 1.0
        for q in x:
            pr *= q["p"]
        blk[k][2] += pr
res["A3_team_block_clean"] = {str(k): {"blocks": v[0], "all_hit": round(v[1] / v[0], 4), "indep_expected": round(v[2] / v[0], 4)} for k, v in sorted(blk.items())}

# ---------- A2: walk-forward role floor table (for legs with no model p) ----------
def snb(s):
    return 3 if s >= 0.80 else (2 if s >= 0.65 else (1 if s >= 0.50 else 0))

def volb(t):
    return 3 if t >= 8 else (2 if t >= 6 else (1 if t >= 4 else 0))

def drole(pos, adot):
    if pos == "WR":
        return "deep" if adot >= 12.0 else ("shallow" if adot < 9.4 else "mid")
    return "deep" if adot >= 7.4 else ("shallow" if adot < 5.9 else "mid")

H = []
for r in hist:
    tw, act = r["tw"], r.get("act") or {}
    if r["pos"] not in ("WR", "TE") or not tw.get("ok") or tw.get("snsh") is None or not tw.get("n"):
        continue
    t = tw["T"] / tw["n"]
    H.append({"s": r["s"], "g": r["g"], "pos": r["pos"], "pid": r["pid"], "tm": r["tm"], "snb": snb(tw["snsh"]), "volb": volb(t),
              "dr": drole(r["pos"], tw["adot"]), "low": (tw.get("crel") is not None and tw["crel"] < -0.066),
              "lowcroe": (tw.get("croe") is not None and tw["croe"] < -0.05),
              "rec": act.get("rec", 0), "recy": act.get("recy", 0), "tgt": act.get("tgt", 0)})
res["A2_rows"] = len(H)
RUNGS = [("rec", 2), ("rec", 3), ("rec", 4), ("recy", 15), ("recy", 20), ("recy", 25), ("recy", 30), ("recy", 40), ("recy", 50)]
M = 20.0
ev = collections.defaultdict(list)
for S in (2023, 2024, 2025, 2026):
    tr = [h for h in H if h["s"] < S]
    te = [h for h in H if h["s"] == S]
    for mk, rg in RUNGS:
        cP = collections.defaultdict(lambda: [0, 0])
        cA = collections.defaultdict(lambda: [0, 0])
        cB = collections.defaultdict(lambda: [0, 0])
        cC = collections.defaultdict(lambda: [0, 0])
        for h in tr:
            y = 1 if h[mk] >= rg else 0
            for d, k in ((cP, h["pos"]), (cA, (h["pos"], h["snb"], h["volb"])), (cB, (h["pos"], h["snb"], h["volb"], h["dr"])),
                         (cC, (h["pos"], h["snb"], h["volb"], h["low"]))):
                d[k][0] += 1
                d[k][1] += y
        for h in te:
            y = 1 if h[mk] >= rg else 0
            nP, hP = cP[h["pos"]]
            pP = hP / nP
            nA, hA = cA[(h["pos"], h["snb"], h["volb"])]
            pA = (hA + M * pP) / (nA + M)
            nB, hB = cB[(h["pos"], h["snb"], h["volb"], h["dr"])]
            pB = (hB + M * pA) / (nB + M)
            nC, hC = cC[(h["pos"], h["snb"], h["volb"], h["low"])]
            pC = (hC + M * pA) / (nC + M)
            ev[(mk, rg)].append({"y": y, "pA": pA, "pB": pB, "pC": pC, "g": h["g"], "s": S, "dr": h["dr"], "low": h["low"], "snb": h["snb"], "volb": h["volb"], "pos": h["pos"]})

def band(rows, pk, lo, hi=1.01):
    x = [dict(y=r["y"], p=r[pk], g=r["g"]) for r in rows if lo <= r[pk] < hi]
    return cz(x)

a2 = {}
allrows = [r for v in ev.values() for r in v]
for lo in (0.85, 0.90):
    selA = [r for r in allrows if r["pA"] >= lo]
    a2["sel_pA>=%.2f" % lo] = {m: cz([dict(y=r["y"], p=r[m], g=r["g"]) for r in selA]) for m in ("pA", "pB", "pC")}
    for m in ("pB", "pC"):
        ent = [r for r in allrows if r[m] >= lo and r["pA"] < lo]
        lev = [r for r in allrows if r[m] < lo and r["pA"] >= lo]
        a2["%s_vs_pA_at_%.2f" % (m, lo)] = {"entering": cz([dict(y=r["y"], p=r[m], g=r["g"]) for r in ent]),
                                           "leaving": cz([dict(y=r["y"], p=r["pA"], g=r["g"]) for r in lev])}
a2["all_rows_brier"] = {m: round(sum((r["y"] - r[m]) ** 2 for r in allrows) / len(allrows), 5) for m in ("pA", "pB", "pC")}
a2["n_all"] = len(allrows)
# per rung in the CORE cell (sn>=.65 & tpg>=6) and other cells: realised hit rates (test seasons pooled) and by depth role
tab = {}
for (mk, rg), rows in ev.items():
    d = {}
    for name, fn in (("core_sn>=.65_tpg>=6", lambda r: r["snb"] >= 2 and r["volb"] >= 2), ("sn>=.80_tpg>=8", lambda r: r["snb"] == 3 and r["volb"] == 3),
                     ("sn>=.65_tpg4-6", lambda r: r["snb"] >= 2 and r["volb"] == 1), ("sn.50-.65_tpg>=4", lambda r: r["snb"] == 1 and r["volb"] >= 1),
                     ("sn<.50", lambda r: r["snb"] == 0), ("tpg<4", lambda r: r["volb"] == 0)):
        x = [r for r in rows if fn(r)]
        if not x:
            continue
        e = {"n": len(x), "hit": round(sum(r["y"] for r in x) / len(x), 4), "pA": round(sum(r["pA"] for r in x) / len(x), 4)}
        for dr in ("deep", "mid", "shallow"):
            xx = [r for r in x if r["dr"] == dr]
            if xx:
                e[dr] = [len(xx), round(sum(r["y"] for r in xx) / len(xx), 4)]
        for lw in (True, False):
            xx = [r for r in x if r["low"] == lw]
            if xx:
                e["lowrel" if lw else "notlow"] = [len(xx), round(sum(r["y"] for r in xx) / len(xx), 4)]
        for s in (2023, 2024, 2025, 2026):
            xx = [r for r in x if r["s"] == s]
            if xx:
                e[str(s)] = [len(xx), round(sum(r["y"] for r in xx) / len(xx), 4)]
        d[name] = e
    tab["%s>=%d" % (mk, rg)] = d
a2["rung_table"] = tab
res["A2_role_table"] = a2

# ---------- A4: right tail by role (as-of role; test seasons 2023-2026) ----------
a4 = {}
for name, fn in (("tpg>=8", lambda h: h["volb"] == 3), ("tpg6-8", lambda h: h["volb"] == 2), ("tpg4-6", lambda h: h["volb"] == 1)):
    for pos in ("WR", "TE"):
        for dr in ("deep", "mid", "shallow"):
            x = [h for h in H if h["s"] >= 2023 and fn(h) and h["pos"] == pos and h["dr"] == dr]
            if len(x) >= 50:
                a4["%s|%s|%s" % (name, pos, dr)] = {"n": len(x), "p80": round(sum(1 for h in x if h["recy"] >= 80) / len(x), 4),
                                                   "p100": round(sum(1 for h in x if h["recy"] >= 100) / len(x), 4),
                                                   "p_rec7": round(sum(1 for h in x if h["rec"] >= 7) / len(x), 4),
                                                   "by_season_p100": {s: round(sum(1 for h in x if h["s"] == s and h["recy"] >= 100) / max(1, sum(1 for h in x if h["s"] == s)), 3) for s in (2023, 2024, 2025, 2026)}}
res["A4_right_tail"] = a4

# ---------- A5: real graded Kalshi receiver legs joined to as-of roles ----------
KT = {"JAC": "JAX", "LAR": "LA"}
def nkey(nm):
    nm = re.sub(r"\s+(Jr\.?|Sr\.?|II|III|IV|V)$", "", nm.strip())
    parts = nm.split()
    first = re.sub(r"[^A-Za-z]", "", parts[0])
    last = re.sub(r"[^A-Za-z]", "", "".join(parts[1:]))
    return (first[:1] + last).upper()
idx = {}
for r in hist:
    if r["s"] == 2026:
        _, _, away, home = r["g"].split("_")
        idx[(away, home, r["tm"], nkey(r["nm"]))] = r
TEAMS = sorted({r["tm"] for r in hist if r["s"] == 2026} | {"JAC", "LAR"}, key=len, reverse=True)
def split_teams(s):
    for a in TEAMS:
        if s.startswith(a) and s[len(a):] in TEAMS:
            return KT.get(a, a), KT.get(s[len(a):], s[len(a):])
    return None, None
real = []
unj = 0
for l in open(R + "CLA-315_scripts/nfl_graded_legs.jsonl"):
    r = json.loads(l)
    if r["fam"] != "rc":
        continue
    seg = r["tk"].split("-")
    away, home = split_teams(r["teams"])
    code = re.sub(r"\d+$", "", seg[2])
    h = None
    for tm in (away, home):
        if tm is None:
            continue
        ktm = {"JAX": "JAC", "LA": "LAR"}.get(tm, tm)
        if code.startswith(ktm):
            h = idx.get((away, home, tm, code[len(ktm):]))
            if h:
                break
    if h is None or not h["tw"].get("ok") or h["tw"].get("snsh") is None:
        unj += 1
        continue
    tw = h["tw"]
    t = tw["T"] / tw["n"]
    real.append({"tk": r["tk"], "side": r["side"], "y": r["y"], "ask": r["ask"], "prot": r["prot"], "ser": r["ser"], "timing": r["timing"], "g": h["g"],
                 "pos": h["pos"], "sn": tw["snsh"], "tpg": t, "dr": drole(h["pos"], tw["adot"]), "low": tw.get("crel") is not None and tw["crel"] < -0.066,
                 "core": tw["snsh"] >= 0.65 and t >= 6, "part": tw["snsh"] < 0.50, "rung": float(seg[3])})
res["A5_join"] = {"joined": len(real), "unjoined_or_no_window": unj}
def rc(rows):
    n = len(rows)
    if not n:
        return None
    wa = [r for r in rows if r["ask"] is not None]
    d = {"n": n, "hit": sum(r["y"] for r in rows), "rate": round(sum(r["y"] for r in rows) / n, 3), "games": len({r["g"] for r in rows})}
    if wa:
        x = cz([dict(y=r["y"], p=r["ask"], g=r["g"]) for r in wa])
        d.update({"ask_n": x["n"], "ask_mean": x["p"], "hit_with_ask": x["hit"], "gap_pp": x["gap_pp"], "z": x["z"]})
    return d
a5 = {}
yes = [r for r in real if r["side"] == "yes"]
no = [r for r in real if r["side"] == "no"]
for nm, base in (("YES_all", yes), ("YES_prot", [r for r in yes if r["prot"]]), ("YES_ask>=.85", [r for r in yes if r["ask"] is not None and r["ask"] >= 0.85]),
                 ("YES_prot_ask>=.85", [r for r in yes if r["prot"] and r["ask"] is not None and r["ask"] >= 0.85]), ("NO_all", no),
                 ("NO_ask>=.85", [r for r in no if r["ask"] is not None and r["ask"] >= 0.85])):
    a5[nm] = {"all": rc(base), "core": rc([r for r in base if r["core"]]), "noncore": rc([r for r in base if not r["core"]]),
              "part": rc([r for r in base if r["part"]]), "deep": rc([r for r in base if r["dr"] == "deep"]), "mid": rc([r for r in base if r["dr"] == "mid"]),
              "shallow": rc([r for r in base if r["dr"] == "shallow"]), "lowrel": rc([r for r in base if r["low"]]),
              "WR": rc([r for r in base if r["pos"] == "WR"]), "TE": rc([r for r in base if r["pos"] == "TE"]),
              "pre_only": rc([r for r in base if r["timing"] == "pre"])}
res["A5_real"] = a5
json.dump(res, open(OUT, "w"), indent=1)
json.dump(real, open(R + "CLA-322_scripts/real_rc_legs_roles.json", "w"))
print(json.dumps(res["counts"]), res["A2_rows"], json.dumps(res["A5_join"]))
