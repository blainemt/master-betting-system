#!/usr/bin/env python3
"""CLA-915 pass 4, part 4: independent rebuild of blocked-share features from raw NHL play-by-play
(JSON files, no database) and a walk-forward test of an as-of *recent blocked surplus* feature
against the production SOG pmf. Games dated 2026-12-27 or later are skipped."""
import json, math, os, glob, collections
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..")
PBP = "/workspace/master-betting/research/nhl/cos050_cos051_2026-12-22/phys/pbp"
SEAL = "2026-12-27"
M_F = 0.2177
games = []
skipped = 0
for fn in sorted(glob.glob(os.path.join(PBP, "*.json"))):
    try:
        g = json.load(open(fn))
    except Exception:
        skipped += 1
        continue
    gd = g.get("gameDate") or ""
    if not gd or gd >= SEAL:
        skipped += 1
        continue
    cnt = collections.defaultdict(lambda: [0, 0, 0])   # sog, miss, blk
    for p in g.get("plays", []):
        if (p.get("periodDescriptor") or {}).get("periodType") == "SO":
            continue
        t = p.get("typeDescKey"); dt = p.get("details") or {}
        if t == "shot-on-goal" and dt.get("shootingPlayerId"):
            cnt[dt["shootingPlayerId"]][0] += 1
        elif t == "goal" and dt.get("scoringPlayerId"):
            cnt[dt["scoringPlayerId"]][0] += 1
        elif t == "missed-shot" and dt.get("shootingPlayerId"):
            cnt[dt["shootingPlayerId"]][1] += 1
        elif t == "blocked-shot" and dt.get("shootingPlayerId"):
            cnt[dt["shootingPlayerId"]][2] += 1
    dressed = [r["playerId"] for r in g.get("rosterSpots", []) if r.get("positionCode") != "G"]
    games.append((gd, int(g["id"]), dressed, dict(cnt)))
games.sort(key=lambda x: (x[0], x[1]))
print("pbp games", len(games), "skipped", skipped, games[0][0], games[-1][0])

hist = collections.defaultdict(list)       # player -> list of (sog, miss, blk) per prior game
asof = {}
by_date = collections.defaultdict(list)
for gd, gid, dressed, cnt in games:
    by_date[gd].append((gid, dressed, cnt))
for gd in sorted(by_date):
    for gid, dressed, cnt in by_date[gd]:
        for p in dressed:
            h = hist[p]
            if h:
                a = np.array(h, float)
                l10 = a[-10:]
                asof[(gid, p)] = (len(h), a[:, 0].sum(), a[:, 1].sum(), a[:, 2].sum(), len(l10), l10[:, 0].sum(), l10[:, 1].sum(), l10[:, 2].sum())
    for gid, dressed, cnt in by_date[gd]:      # update after the whole date
        for p in dressed:
            hist[p].append(tuple(cnt.get(p, [0, 0, 0])))

rows = [json.loads(l) for l in open(os.path.join(R, "CLA-520_scripts", "nhl_j520.jsonl"))]
rows = [r for r in rows if r["pd"] < SEAL and r.get("mt", True)]
J = []
for r in rows:
    k = (int(r["g"]), int(r["p"]))
    if k not in asof:
        continue
    n, s, mi, b, n10, s10, m10, b10 = asof[k]
    att, att10 = s + mi + b, s10 + m10 + b10
    if att < 10:
        continue
    fb_cum = b / att
    fb10 = (b10 + M_F * 10) / (att10 + 10)
    J.append({"pd": r["pd"], "p": r["p"], "grp": r["grp"], "y": r["y"][:2], "q": r["q"][:2], "f_j": r["f_blk"], "n": n,
              "fb_cum": fb_cum, "fb10": fb10, "drift": fb10 - fb_cum, "sur10": (b10 - M_F * att10) / max(n10, 1),
              "blk10pg": b10 / max(n10, 1), "att10pg": att10 / max(n10, 1), "sog10pg": s10 / max(n10, 1)})
print("panel rows", len(rows), "joined", len(J))
fj = np.array([x["f_j"] for x in J]); fc = np.array([x["fb_cum"] for x in J])
out = {"pbp_games": len(games), "joined": len(J), "reconcile_corr": round(float(np.corrcoef(fj, fc)[0, 1]), 4),
       "reconcile_mean_abs_diff": round(float(np.abs(fj - fc).mean()), 4), "share_within_0.005": round(float((np.abs(fj - fc) < 0.005).mean()), 4)}
print("reconcile f_blk (CLA-520 extract vs raw rebuild):", out)

pdv = np.array([x["pd"] for x in J]); grp = np.array([x["grp"] for x in J]); pidv = np.array([str(x["p"]) for x in J])
Y = np.array([x["y"] for x in J], float); Q = np.array([x["q"] for x in J], float)
FE = {k: np.array([x[k] for x in J], float) for k in ("fb_cum", "fb10", "drift", "sur10", "blk10pg", "att10pg")}
tdates = [t for t in sorted(set(pdv)) if t >= "2026-11-15"]


def cl(dv, c):
    u, inv = np.unique(c, return_inverse=True)
    s = np.bincount(inv, weights=dv - dv.mean())
    return math.sqrt(len(u) / (len(u) - 1) * float((s ** 2).sum())) / len(dv)


def wf(feats, G, k, h):
    gm = grp == G
    pt = np.full(len(J), np.nan)
    for t in tdates:
        tr = gm & (pdv < t); te = gm & (pdv == t)
        if te.sum() == 0 or tr.sum() < 300:
            continue
        X = np.c_[[FE[f][tr] - FE[f][tr].mean() for f in feats]].T
        r = Y[tr, k] - Q[tr, k]
        B = np.linalg.solve(X.T @ X + 1e-9 * np.eye(len(feats)), X.T @ r)
        Xt = np.c_[[FE[f][te] - FE[f][tr].mean() for f in feats]].T
        pt[te] = np.clip(Q[te, k] + h * (Xt @ B), 0.005, 0.995)
    ok = ~np.isnan(pt)
    dv = (pt[ok] - Y[ok, k]) ** 2 - (Q[ok, k] - Y[ok, k]) ** 2
    sd, sp = cl(dv, pdv[ok]), cl(dv, pidv[ok])
    return {"n": int(ok.sum()), "dB_e5": round(float(dv.mean()) * 1e5, 1), "se_date_e5": round(sd * 1e5, 1),
            "t_date": round(float(dv.mean()) / sd, 2), "t_player": round(float(dv.mean()) / sp, 2)}, pt


res = []
for G in ("F", "D"):
    for feats in (["fb_cum"], ["fb10"], ["drift"], ["sur10"], ["blk10pg"], ["att10pg"], ["fb_cum", "drift"], ["sur10", "att10pg"]):
        for k in (0, 1):
            for h in (0.5, 1.0):
                r_, _ = wf(feats, G, k, h)
                r_.update({"g": G, "feats": "+".join(feats), "k": k + 1, "h": h})
                res.append(r_)
                print(json.dumps(r_))
out["wf"] = res

# 90%+ floors: hit by walk-forward tercile of sur10 (forwards)
gm = grp == "F"
tab = {}
for f in ("sur10", "drift", "fb_cum"):
    T = np.full(len(J), -1)
    for t in tdates:
        tr = gm & (pdv < t); te = gm & (pdv == t)
        if te.sum() == 0 or tr.sum() < 300:
            continue
        c1, c2 = np.quantile(FE[f][tr], [1 / 3, 2 / 3])
        T[te] = np.where(FE[f][te] <= c1, 0, np.where(FE[f][te] <= c2, 1, 2))
    for lab, mk in (("q1>=0.90", Q[:, 0] >= 0.90), ("q1 0.85-0.90", (Q[:, 0] >= 0.85) & (Q[:, 0] < 0.90)), ("all", np.ones(len(J), bool))):
        tab["%s|%s" % (f, lab)] = [{"T": j + 1, "n": int((gm & mk & (T == j)).sum()),
                                   "hit1": round(float(Y[gm & mk & (T == j), 0].mean()), 4) if (gm & mk & (T == j)).sum() else None,
                                   "q1": round(float(Q[gm & mk & (T == j), 0].mean()), 4) if (gm & mk & (T == j)).sum() else None}
                                  for j in range(3)]
        print(f, lab, tab["%s|%s" % (f, lab)])
out["floor_terciles"] = tab
json.dump(out, open(os.path.join(HERE, "res_pbp915.json"), "w"), indent=1)
