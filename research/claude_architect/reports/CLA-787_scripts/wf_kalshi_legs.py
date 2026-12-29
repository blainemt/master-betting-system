"""CLA-787 W5: chronological walk-forward on real Kalshi legs (CLA-635 st635.jsonl, Dec 3-25).

Question: does any learned per-family correction to the last pre-tip mid improve 90%+ leg calibration
out of sample, or does p_leg = mid (R1) hold forward?  Arms per leg:
  MID    last pre-tip mid (lm)
  OFF    mid + logit offset fitted on all earlier dates of the same family (expanding, burn 5 dates)
  OFFB   same but the offset is fitted only on legs in the same mid band (80-90, 90-96, 96+)
Families: (sport, market, side). Band: lm >= 0.80, lw <= 0.05. Game-clustered z.
"""
import json, math, collections
import numpy as np
R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-787_scripts"
rows = []
with open(R + "/CLA-635_scripts/st635.jsonl") as f:
    for l in f:
        r = json.loads(l)
        if r["d"] >= "2026-12-27" or r["y"] is None: continue
        if r["lm"] is None or r["lw"] is None: continue
        if r["lm"] >= 0.80 and r["lw"] <= 0.0501:
            rows.append(r)
def band(m):
    return "80-90" if m < 0.90 else ("90-96" if m < 0.96 else "96+")
def lo(p):
    p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))
def fit(L, Y):
    b = 0.0
    L = np.array(L); Y = np.array(Y)
    for _ in range(30):
        p = 1 / (1 + np.exp(-(L + b))); g = (Y - p).sum(); h = (p * (1 - p)).sum()
        if h <= 0: break
        s = g / h; b += s
        if abs(s) < 1e-9: break
    return float(b)
def cz(vals, cl):
    v = np.array(vals, float); n = len(v)
    if n < 2: return float(v.mean()) if n else None, None
    m = v.mean(); by = collections.defaultdict(float)
    for x, c in zip(v - m, cl): by[c] += x
    se = math.sqrt(sum(s * s for s in by.values())) / n
    return float(m), (float(m / se) if se > 0 else None)

fam = collections.defaultdict(list)
for r in rows:
    fam[(r["s"], r["m"], r["sd"])].append(r)
BURN = 5
res = []
for key, rs in sorted(fam.items()):
    rs.sort(key=lambda r: r["d"])
    dates = sorted(set(r["d"] for r in rs))
    hist = []
    for i, d in enumerate(dates):
        day = [r for r in rs if r["d"] == d]
        if i >= BURN:
            b = fit([lo(h["lm"]) for h in hist], [h["y"] for h in hist])
            bb = {}
            for bd in ("80-90", "90-96", "96+"):
                hh = [h for h in hist if band(h["lm"]) == bd]
                bb[bd] = fit([lo(h["lm"]) for h in hh], [h["y"] for h in hh]) if len(hh) >= 50 else 0.0
            for r in day:
                r["OFF"] = 1 / (1 + math.exp(-(lo(r["lm"]) + b)))
                r["OFFB"] = 1 / (1 + math.exp(-(lo(r["lm"]) + bb[band(r["lm"])])))
                r["wf"] = True
        hist += day
    t = [r for r in rs if r.get("wf")]
    if len(t) < 100: continue
    out = {"fam": "/".join(key), "n": len(t), "games": len(set(r["g"] for r in t)), "dates": len(set(r["d"] for r in t)), "hit": round(float(np.mean([r["y"] for r in t])), 4), "mid": round(float(np.mean([r["lm"] for r in t])), 4)}
    g, z = cz([r["y"] - r["lm"] for r in t], [r["g"] for r in t])
    out["gap_mid_pp"] = round(g * 100, 2); out["gap_mid_z"] = None if z is None else round(z, 2)
    bm = [(r["lm"] - r["y"]) ** 2 for r in t]
    out["brier_mid"] = round(float(np.mean(bm)), 5)
    for a in ("OFF", "OFFB"):
        d_, z_ = cz([(r[a] - r["y"]) ** 2 - x for r, x in zip(t, bm)], [r["g"] for r in t])
        out["dB_" + a] = round(d_, 6); out["dB_" + a + "_z"] = None if z_ is None else round(z_, 2)
    bands = []
    for bd in ("80-90", "90-96", "96+"):
        s = [r for r in t if band(r["lm"]) == bd]
        if s:
            g2, z2 = cz([r["y"] - r["lm"] for r in s], [r["g"] for r in s])
            d3, z3 = cz([(r["OFFB"] - r["y"]) ** 2 - (r["lm"] - r["y"]) ** 2 for r in s], [r["g"] for r in s])
            bands.append({"band": bd, "n": len(s), "hit": round(float(np.mean([r["y"] for r in s])), 4), "mid": round(float(np.mean([r["lm"] for r in s])), 4), "gap_pp": round(g2 * 100, 2), "z": None if z2 is None else round(z2, 2), "dB_OFFB": round(d3, 6), "dB_OFFB_z": None if z3 is None else round(z3, 2)})
    out["bands"] = bands
    res.append(out)
# pooled 90%+ (mid >= 0.90) by sport
pool = []
for sp in ("nba", "nhl", "ncaab"):
    s = [r for r in rows if r.get("wf") and r["s"] == sp and r["lm"] >= 0.90]
    if s:
        g, z = cz([r["y"] - r["lm"] for r in s], [r["g"] for r in s])
        d_, z_ = cz([(r["OFF"] - r["y"]) ** 2 - (r["lm"] - r["y"]) ** 2 for r in s], [r["g"] for r in s])
        pool.append({"sp": sp, "n": len(s), "games": len(set(r["g"] for r in s)), "hit": round(float(np.mean([r["y"] for r in s])), 4), "mid": round(float(np.mean([r["lm"] for r in s])), 4), "gap_pp": round(g * 100, 2), "z": None if z is None else round(z, 2), "brier_mid": round(float(np.mean([(r["lm"] - r["y"]) ** 2 for r in s])), 5), "dB_OFF": round(d_, 6), "dB_OFF_z": None if z_ is None else round(z_, 2)})
json.dump({"families": res, "pooled_90plus": pool}, open(OUT + "/res_wf_kalshi_legs.json", "w"), indent=1)
for o in res:
    print(o["fam"], o["n"], o["games"], o["dates"], "hit", o["hit"], "mid", o["mid"], "gap", o["gap_mid_pp"], o["gap_mid_z"], "dB_OFF", o["dB_OFF"], o["dB_OFF_z"], "dB_OFFB", o["dB_OFFB"], o["dB_OFFB_z"])
    for b in o["bands"]: print("    ", b)
for p in pool: print("POOL", p)
