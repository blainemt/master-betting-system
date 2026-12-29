"""CLA-787 W0-W3: chronological walk-forward of the CLA-750 map rules on book-close events.

Inputs (read-only, all derived files, no databases):
  ../CLA-750_scripts/x2_events.jsonl   153,612 events (N fixed-SD Normal, E own empirical map)
  ../CLA-750_scripts/rows_nfl.jsonl    NFL game rows for the pre-2024 standardized map (arm X)
  ../CLA-750_scripts/rows_mlb.jsonl    MLB rows for the negative-binomial arm (arm NB)

Arms scored per event (all use only information dated before the event date):
  N      fixed-SD Normal (CLA-750)
  E      sport's own expanding empirical map (CLA-750)
  X      NFL standardized map, games before 2024-08-01, rescaled by the target sport's sigma
  NB     MLB only: negative binomial on team runs, mean = imp, dispersion by moments on prior rows
  R9P    CLA-750 rule R9' map source fixed per sport (the in-sample choice being audited)
  WFS    walk-forward selection: per (sport, family), the arm among N/E/X(/NB) with the lowest
         cumulative Brier on earlier test dates (N until 15 earlier dates exist)
  SHIFT  N plus a logit offset fitted (one-parameter Newton) on all earlier test events of the
         same (sport, family); N until 15 earlier dates exist
Outputs: wf_events.jsonl (per event arm p's), res_wf_cells.json
"""
import json, math, bisect, collections
from datetime import date
import numpy as np
from scipy.stats import norm, nbinom

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-787_scripts"
SEAL = "2026-12-27"

def load(p):
    with open(p) as f:
        return [json.loads(l) for l in f]

ev = load(R + "/CLA-750_scripts/x2_events.jsonl")
assert all(e["d"] < SEAL for e in ev)
mk = collections.Counter((e["sp"], e["mk"], e["ls"]) for e in ev)
print("families", sorted(mk.items()))

# ---------- W0: reconstruct N from stored fields to pin down the event geometry ----------
def x_of(e):
    """signed threshold distance (in score units) from the implied value"""
    if e["mk"] == "tt":
        base = e["imp"]
    else:
        base = abs(e["me"])  # favourite expected margin
    if e["ls"] == "floor":
        return e["line"] - 0.5 - base
    return e["line"] + 0.5 - base

def sig(e):
    return e["st"] if e["mk"] == "tt" else e["sm"]

bad = 0
for e in ev:
    x = x_of(e); s = sig(e)
    nn = 1 - norm.cdf(x / s) if e["ls"] == "floor" else norm.cdf(x / s)
    if abs(nn - e["N"]) > 1e-6:
        bad += 1
print("N reconstruction mismatches", bad, "of", len(ev))

# ---------- arm X: NFL standardized residuals before 2024-08-01 ----------
nfl = [r for r in load(R + "/CLA-750_scripts/rows_nfl.jsonl") if r["d"] < "2024-08-01"]
tr, mr = [], []
for r in nfl:
    ih, ia = (r["T"] + r["mh"]) / 2, (r["T"] - r["mh"]) / 2
    tr += [r["hs"] - ih, r["as"] - ia]
    fm = (r["hs"] - r["as"]) if r["mh"] >= 0 else (r["as"] - r["hs"])
    mr.append(fm - abs(r["mh"]))
tr, mr = np.array(tr), np.array(mr)
st_n, sm_n = math.sqrt((tr ** 2).mean()), math.sqrt((mr ** 2).mean())
zt, zm = np.sort(tr / st_n), np.sort(mr / sm_n)
print("NFL map games", len(nfl), "rms team", round(st_n, 3), "rms margin", round(sm_n, 3))

def arm_x(e):
    z = zt if e["mk"] == "tt" else zm
    q = x_of(e) / sig(e)
    n = len(z)
    if e["ls"] == "floor":
        c = n - bisect.bisect_right(z, q + 1e-9)
    else:
        c = bisect.bisect_left(z, q - 1e-9)
    return (c + 0.5) / (n + 1)

# ---------- arm NB (MLB team totals only) ----------
mlb = sorted(load(R + "/CLA-750_scripts/rows_mlb.jsonl"), key=lambda r: r["d"])
mlb_dates = [r["d"] for r in mlb]
cum = []  # cumulative sums for moments: sum mu^2, sum ((y-mu)^2 - mu)
s1 = s2 = 0.0
for r in mlb:
    for mu, y in (((r["T"] + r["mh"]) / 2, r["hs"]), ((r["T"] - r["mh"]) / 2, r["as"])):
        s1 += mu * mu; s2 += (y - mu) ** 2 - mu
    cum.append((s1, s2))

def nb_r_before(d):
    i = bisect.bisect_left(mlb_dates, d)
    if i == 0:
        return None
    a, b = cum[i - 1]
    return a / b if b > 0 else 1e6

nb_cache = {}
def arm_nb(e):
    if not (e["sp"] == "mlb" and e["mk"] == "tt"):
        return None
    if e["d"] not in nb_cache:
        nb_cache[e["d"]] = nb_r_before(e["d"])
    r = nb_cache[e["d"]]
    if r is None:
        return None
    mu = e["imp"]; p = r / (r + mu)
    if e["ls"] == "floor":
        return float(nbinom.sf(e["line"] - 1, r, p))  # P(Y >= S)
    return float(nbinom.cdf(e["line"], r, p))         # P(Y <= U)

R9P = {"nfl": "E", "ncaaf": "X", "nba": "X", "ncaab": "N", "mlb": "E"}

for e in ev:
    e["X"] = arm_x(e)
    e["NB"] = arm_nb(e)
    e["fam"] = e["mk"] + "_" + e["ls"]
    e["R9P"] = e[R9P[e["sp"]]] if not (e["sp"] == "nfl" and False) else None

# ---------- walk-forward selection and shift ----------
ARMS_BASE = ["N", "E", "X"]
def clip(p):
    return min(max(p, 1e-4), 1 - 1e-4)
def lo(p):
    p = clip(p); return math.log(p / (1 - p))
def ilo(z):
    return 1 / (1 + math.exp(-z))

def fit_shift(L, Y):
    """one-parameter logit offset by Newton on arrays of base log-odds L and outcomes Y"""
    b = 0.0
    for _ in range(25):
        p = 1 / (1 + np.exp(-(L + b)))
        g = (Y - p).sum(); h = (p * (1 - p)).sum()
        if h <= 0: break
        step = g / h; b += step
        if abs(step) < 1e-8: break
    return b

BURN = 15
groups = collections.defaultdict(list)
for e in ev:
    groups[(e["sp"], e["fam"])].append(e)
for key, es in groups.items():
    arms = ARMS_BASE + (["NB"] if key[0] == "mlb" and key[1].startswith("tt") else [])
    es.sort(key=lambda e: e["d"])
    bydate = collections.OrderedDict()
    for e in es:
        bydate.setdefault(e["d"], []).append(e)
    cumb = {a: 0.0 for a in arms}; ndates = 0
    Lh, Yh = [], []
    for d, day in bydate.items():
        if ndates >= BURN:
            best = min(arms, key=lambda a: cumb[a])
            b = fit_shift(np.array(Lh), np.array(Yh))
        else:
            best, b = "N", 0.0
        for e in day:
            e["WFS"] = e[best]; e["WFS_arm"] = best
            e["SHIFT"] = ilo(lo(e["N"]) + b); e["shift_b"] = b
            e["wf_ok"] = ndates >= BURN
        for e in day:
            for a in arms:
                cumb[a] += (e[a] - e["y"]) ** 2
            Lh.append(lo(e["N"])); Yh.append(e["y"])
        ndates += 1

for e in ev:
    e["R9P"] = e[R9P[e["sp"]]]

with open(OUT + "/wf_events.jsonl", "w") as f:
    for e in ev:
        f.write(json.dumps({k: e[k] for k in ("sp", "fam", "side", "fav", "line", "imp", "k", "d", "g", "y", "N", "E", "X", "NB", "R9P", "WFS", "WFS_arm", "SHIFT", "shift_b", "wf_ok", "T")}) + "\n")

# ---------- scoring ----------
def dz(vals, dates):
    """mean and date-clustered z of vals"""
    v = np.array(vals, float); n = len(v)
    if n < 2: return float(v.mean()) if n else None, None
    m = v.mean(); by = collections.defaultdict(float)
    for x, d in zip(v - m, dates): by[d] += x
    se = math.sqrt(sum(s * s for s in by.values())) / n
    return float(m), (float(m / se) if se > 0 else None)

BKT = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01)]
def buckets(es, arm):
    out = []
    for lo_, hi in BKT:
        s = [e for e in es if e[arm] is not None and lo_ <= e[arm] < hi]
        if s:
            out.append({"b": f"{lo_:.2f}-{min(hi,1):.2f}", "n": len(s), "p": round(float(np.mean([e[arm] for e in s])), 4), "hit": round(float(np.mean([e["y"] for e in s])), 4)})
    return out

def ece(es, arm):
    tot = 0; acc = 0.0
    for b in buckets(es, arm):
        acc += b["n"] * abs(b["hit"] - b["p"]); tot += b["n"]
    return round(acc / tot * 100, 2) if tot else None

res = []
for key, es in sorted(groups.items()):
    t = [e for e in es if e["wf_ok"]]
    if not t: continue
    arms = ["N", "E", "X", "R9P", "WFS", "SHIFT"] + (["NB"] if key[0] == "mlb" and key[1].startswith("tt") else [])
    if key[0] == "nfl":
        arms.remove("X")  # X is a subset of NFL own history
    dates = [e["d"] for e in t]
    row = {"sp": key[0], "fam": key[1], "n": len(t), "dates": len(set(dates)), "games": len(set(e["g"] for e in t)), "hit": round(float(np.mean([e["y"] for e in t])), 4)}
    bn = [(e["N"] - e["y"]) ** 2 for e in t]
    row["brier_N"] = round(float(np.mean(bn)), 5)
    for a in arms:
        ba = [(e[a] - e["y"]) ** 2 for e in t]
        m, z = dz([x - y for x, y in zip(ba, bn)], dates)
        g, gz = dz([e["y"] - e[a] for e in t], dates)
        row[a] = {"p": round(float(np.mean([e[a] for e in t])), 4), "gap_pp": round(g * 100, 2), "gap_z": None if gz is None else round(gz, 2),
                  "brier": round(float(np.mean(ba)), 5), "dB_vs_N": round(m, 6), "dB_z": None if z is None else round(z, 2), "ece_pp": ece(t, a)}
        # 90%+ by the arm's own p
        s = [e for e in t if e[a] >= 0.90]
        if s:
            g9, z9 = dz([e["y"] - e[a] for e in s], [e["d"] for e in s])
            row[a]["p90"] = {"n": len(s), "hit": round(float(np.mean([e["y"] for e in s])), 4), "p": round(float(np.mean([e[a] for e in s])), 4), "gap_pp": round(g9 * 100, 2), "z": None if z9 is None else round(z9, 2)}
        row[a]["buckets"] = buckets(t, a)
    row["wfs_arm_share"] = dict(collections.Counter(e["WFS_arm"] for e in t))
    row["shift_b_last"] = round(t[-1]["shift_b"], 4)
    # chronological thirds for SHIFT vs N
    ds = sorted(set(dates)); th = [ds[len(ds) // 3], ds[2 * len(ds) // 3]]
    thirds = []
    for lo_d, hi_d in ((ds[0], th[0]), (th[0], th[1]), (th[1], "9999")):
        s = [e for e in t if lo_d <= e["d"] < hi_d]
        if s:
            m, z = dz([(e["SHIFT"] - e["y"]) ** 2 - (e["N"] - e["y"]) ** 2 for e in s], [e["d"] for e in s])
            m2, z2 = dz([(e["R9P"] - e["y"]) ** 2 - (e["N"] - e["y"]) ** 2 for e in s], [e["d"] for e in s])
            thirds.append({"from": lo_d, "n": len(s), "dB_shift": round(m, 6), "z_shift": None if z is None else round(z, 2), "dB_r9p": round(m2, 6), "z_r9p": None if z2 is None else round(z2, 2)})
    row["thirds"] = thirds
    res.append(row)

with open(OUT + "/res_wf_cells.json", "w") as f:
    json.dump(res, f, indent=1)
for r in res:
    print(r["sp"], r["fam"], r["n"], r["dates"], "hit", r["hit"], "BrierN", r["brier_N"])
    for a in ["N", "E", "X", "NB", "R9P", "WFS", "SHIFT"]:
        if a in r:
            q = r[a]
            print("   ", a, "p", q["p"], "gap", q["gap_pp"], "z", q["gap_z"], "dB", q["dB_vs_N"], "z", q["dB_z"], "ece", q["ece_pp"], "p90", q.get("p90"))
    print("    WFS arms", r["wfs_arm_share"], "shift_b_last", r["shift_b_last"])
    print("    thirds", r["thirds"])
