#!/usr/bin/env python3
"""CLA-915 pass 4, part 5: SOG NO ceilings (NO 3+, NO 4+) at 90%+ from the full production pmf,
joined to the CLA-520 panel by (date, generated stamp, athlete_id, event_id). JSON only, no database.
Prediction files dated 2026-12-27 or later are never opened."""
import json, math, os, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..")
PRED = "/workspace/master-betting/data/predictions"
SEAL = "2026-12-27"
rows = [json.loads(l) for l in open(os.path.join(R, "CLA-520_scripts", "nhl_j520.jsonl"))]
rows = [r for r in rows if r["pd"] < SEAL and r.get("mt", True)]
rows.sort(key=lambda r: (r["pd"], r["g"], r["p"]))
need = sorted(set(r["pd"] for r in rows))
idx = {}
nfiles = 0
for dte in need:
    for fn in glob.glob(os.path.join(PRED, "nhl_%s*.json" % dte)):
        if "provenance" in fn:
            continue
        try:
            dd = json.load(open(fn))
        except Exception:
            continue
        gen = dd.get("generated")
        nfiles += 1
        for nm, pl in (dd.get("players") or {}).items():
            mk = (pl.get("markets") or {}).get("player_shots_on_goal")
            if not mk or not mk.get("pmf"):
                continue
            idx[(gen, str(pl.get("athlete_id")), str(pl.get("event_id")))] = mk["pmf"]
J, miss, bad = [], 0, 0
for r in rows:
    pmf = idx.get((r["gen"], str(r["p"]), str(r["g"])))
    if pmf is None:
        miss += 1
        continue
    c = np.cumsum(pmf)
    q = [1 - c[0], 1 - c[1], 1 - c[2], 1 - c[3]]
    if abs(q[0] - r["q"][0]) > 1e-6:
        bad += 1
        continue
    J.append((r["pd"], r["grp"], str(r["p"]), r["y"], q, r["f_blk"]))
print("files", nfiles, "panel", len(rows), "joined", len(J), "no pmf", miss, "q1 mismatch", bad)
pdv = np.array([x[0] for x in J]); grp = np.array([x[1] for x in J]); pid = np.array([x[2] for x in J])
Y = np.array([x[3] for x in J], float); Q = np.array([x[4] for x in J], float); fb = np.array([x[5] for x in J], float)
tdates = [t for t in sorted(set(pdv)) if t >= "2026-11-15"]
out = {"files": nfiles, "joined": len(J), "no_pmf": miss, "q1_mismatch": bad, "test_dates": len(tdates)}


def cl(dv, c):
    u, inv = np.unique(c, return_inverse=True)
    s = np.bincount(inv, weights=dv - dv.mean())
    return math.sqrt(len(u) / (len(u) - 1) * float((s ** 2).sum())) / len(dv), len(u)


tilt = np.full((len(J), 4), np.nan); T = np.full(len(J), -1)
for G in ("F", "D"):
    gm = grp == G
    for t in tdates:
        tr = gm & (pdv < t); te = gm & (pdv == t)
        if te.sum() == 0 or tr.sum() < 300:
            continue
        mu = fb[tr].mean(); x = fb[tr] - mu
        c1, c2 = np.quantile(fb[tr], [1 / 3, 2 / 3])
        T[te] = np.where(fb[te] <= c1, 0, np.where(fb[te] <= c2, 1, 2))
        for k in range(4):
            B = float((x * (Y[tr, k] - Q[tr, k])).sum() / (x * x).sum())
            tilt[te, k] = np.clip(Q[te, k] + 0.5 * B * (fb[te] - mu), 0.005, 0.995)
ok = ~np.isnan(tilt[:, 0])
res = []
for G in ("F", "D"):
    for k in range(4):
        m = ok & (grp == G)
        dv = (tilt[m, k] - Y[m, k]) ** 2 - (Q[m, k] - Y[m, k]) ** 2
        se, nc = cl(dv, pdv[m]); sep, _ = cl(dv, pid[m])
        res.append({"g": G, "k": k + 1, "n": int(m.sum()), "base_rate": round(float(Y[m, k].mean()), 4), "mean_q": round(float(Q[m, k].mean()), 4),
                    "brier_prod": round(float(((Q[m, k] - Y[m, k]) ** 2).mean()), 5), "dB_half_e5": round(float(dv.mean()) * 1e5, 1),
                    "se_date_e5": round(se * 1e5, 1), "t_date": round(float(dv.mean()) / se, 2), "t_player": round(float(dv.mean()) / sep, 2), "dates": nc})
        print(json.dumps(res[-1]))
out["tilt_all_rungs"] = res

print("\nNO ceilings: production calibration buckets and blocked-share terciles (test window)")
EDG = [0.80, 0.85, 0.90, 0.93, 0.96, 0.98, 1.0001]
cei = {}
for G in ("F", "D"):
    for k in (2, 3):
        m = ok & (grp == G)
        p = 1 - Q[:, k]; yy = 1 - Y[:, k]; pt = 1 - tilt[:, k]
        bk = []
        for lo, hi in zip(EDG[:-1], EDG[1:]):
            b = m & (p >= lo) & (p < hi)
            if b.sum():
                bk.append({"lo": lo, "hi": hi, "n": int(b.sum()), "mean_p": round(float(p[b].mean()), 4), "hit": round(float(yy[b].mean()), 4),
                           "gap_pp": round(100 * float((yy[b] - p[b]).mean()), 2), "brier": round(float(((p[b] - yy[b]) ** 2).mean()), 5),
                           "brier_tilt": round(float(((pt[b] - yy[b]) ** 2).mean()), 5)})
        key = "%s NO %d+" % (G, k + 1)
        s90 = m & (p >= 0.90)
        tt = []
        for j in range(3):
            b = s90 & (T == j)
            tt.append({"T": j + 1, "n": int(b.sum()), "hit": round(float(yy[b].mean()), 4) if b.sum() else None,
                       "mean_p": round(float(p[b].mean()), 4) if b.sum() else None})
        b1, b3 = s90 & (T == 0), s90 & (T == 2)
        g = None
        if b1.sum() > 5 and b3.sum() > 5:
            mm = b1 | b3
            x = (T[mm] == 2).astype(float); r_ = (yy - p)[mm]
            w = r_ * (x / x.sum() - (1 - x) / (1 - x).sum())
            u, inv = np.unique(pdv[mm], return_inverse=True)
            s = np.bincount(inv, weights=w)
            gv = float(w.sum()); se = math.sqrt(len(u) / (len(u) - 1) * float(((s - s.mean()) ** 2).sum()))
            g = {"T3_minus_T1_resid_pp": round(100 * gv, 2), "se_pp": round(100 * se, 2), "t": round(gv / se, 2)}
        dv = (pt[s90] - yy[s90]) ** 2 - (p[s90] - yy[s90]) ** 2
        se90, _ = cl(dv, pdv[s90])
        up = m & (p < 0.90) & (pt >= 0.90); dn = m & (p >= 0.90) & (pt < 0.90)
        cei[key] = {"buckets": bk, "slice90": {"n": int(s90.sum()), "hit": round(float(yy[s90].mean()), 4), "mean_p": round(float(p[s90].mean()), 4),
                                               "brier": round(float(((p[s90] - yy[s90]) ** 2).mean()), 5),
                                               "dB_half_e5": round(float(dv.mean()) * 1e5, 1), "t_date": round(float(dv.mean()) / se90, 2)},
                    "terciles90": tt, "gap90": g,
                    "reclass": {"promoted": [int(up.sum()), round(float(yy[up].mean()), 4) if up.sum() else None],
                                "demoted": [int(dn.sum()), round(float(yy[dn].mean()), 4) if dn.sum() else None]}}
        print(key, json.dumps(cei[key]))
out["no_ceilings"] = cei
json.dump(out, open(os.path.join(HERE, "res_pmf915.json"), "w"), indent=1)
