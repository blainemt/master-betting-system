#!/usr/bin/env python3
"""Bookmaker closing-odds calibration (football-data.co.uk; partial season files fetched via WebFetch,
first ~175-217 matches of each file because the fetch truncates at 100 KB). 1X2 and O/U 2.5."""
import csv, glob, gzip, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_calib import fit_slope, logit
rows = []
for fn in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data/fd_partial/*.csv.gz"))):
    lines = [l.rstrip() for l in gzip.open(fn, "rt") if l.strip()]
    if not lines: continue
    hdr = lines[0].split(","); hdr = [h.strip() for h in hdr]
    for l in lines[1:]:
        v = l.strip().split(",")
        if len(v) < len(hdr) - 2 or not v[0] in ("E0", "SP1"): continue
        r = dict(zip(hdr, v))
        try:
            ph = [float(r[k]) for k in ("PSCH", "PSCD", "PSCA")]; bh = [float(r[k]) for k in ("B365CH", "B365CD", "B365CA")]
            ftr = r["FTR"]; g = int(r["FTHG"]) + int(r["FTAG"])
        except Exception: continue
        ou = None
        try: ou = (float(r["PC>2.5"]), float(r["PC<2.5"]))
        except Exception: pass
        rows.append((os.path.basename(fn), ph, bh, ftr, g, ou))
def summ(name, P, Y):
    P = np.array(P); Y = np.array(Y)
    a, b = fit_slope(np.array([logit(p) for p in P]), Y)
    bk = []
    for lo in np.arange(0, 1, .1):
        m = (P >= lo) & (P < lo + .1)
        if m.sum(): bk.append(f"{lo:.1f}-{lo+.1:.1f} n={int(m.sum())} p={P[m].mean():.3f} hit={Y[m].mean():.3f}")
    return {"set": name, "n": len(P), "brier": round(float(np.mean((P - Y) ** 2)), 4), "flb_slope": round(float(b), 3), "buckets": bk}
out = []
P = []; Y = []; Pb = []; D = []; Dy = []; F = []; Fy = []
for fn, ph, bh, ftr, g, ou in rows:
    ip = [1 / x for x in ph]; s = sum(ip); dv = [x / s for x in ip]
    ib = [1 / x for x in bh]
    for k, o in enumerate("HDA"):
        P.append(dv[k]); Y.append(1 if ftr == o else 0); Pb.append(ib[k])
    D.append(dv[1]); Dy.append(1 if ftr == "D" else 0)
    fav = int(np.argmax([dv[0], dv[2]])) * 2; F.append(dv[fav]); Fy.append(1 if ftr == "HDA"[fav] else 0)
out.append(summ("Pinnacle closing 1X2, de-vigged (all outcomes)", P, Y))
out.append(summ("Bet365 closing 1X2, raw implied incl. vig", Pb, Y))
out.append(summ("Pinnacle closing draw only, de-vigged", D, Dy))
out.append(summ("Pinnacle closing favourite to win, de-vigged", F, Fy))
O = []; Oy = []
for fn, ph, bh, ftr, g, ou in rows:
    if ou:
        a, b = 1 / ou[0], 1 / ou[1]; O.append(a / (a + b)); Oy.append(1 if g > 2.5 else 0)
out.append(summ("Pinnacle closing over 2.5, de-vigged", O, Oy))
print(json.dumps({"matches": len(rows), "files": sorted(set(r[0] for r in rows)), "results": out}, indent=1))
json.dump({"matches": len(rows), "results": out}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data/fd_closing_calibration.json"), "w"), indent=1)
