#!/usr/bin/env python3
"""Calibration summary for Kalshi settled markets pulled by kalshi_calib.py.
Per group: n, events, Brier (mid), log loss, calibration by bucket, FLB slope (logistic on logit(mid)),
and the per-leg test: favourite side bought at the executable ask (+ taker fee 0.07*a*(1-a)) vs hit rate,
with event-clustered bootstrap CIs."""
import csv, glob, gzip, math, os, random, sys, json
import numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
GROUPS = {
 "Soccer top-5 EU (EPL/LaLiga/SerieA/Bundesliga/Ligue1)": ["KXEPLGAME","KXLALIGAGAME","KXSERIEAGAME","KXBUNDESLIGAGAME","KXLIGUE1GAME"],
 "EPL only": ["KXEPLGAME"], "UCL": ["KXUCLGAME"], "MLS": ["KXMLSGAME"],
 "Tennis ATP+WTA tour": ["KXATPMATCH","KXWTAMATCH"], "Tennis ATP Challenger": ["KXATPCHALLENGERMATCH"],
 "UFC": ["KXUFCFIGHT"], "Esports (CS2/LoL/Valorant/Dota2)": ["KXCS2GAME","KXLOLGAME","KXVALORANTGAME","KXDOTA2GAME"],
 "NCAA women's basketball": ["KXNCAAWBGAME"], "WNBA": ["KXWNBAGAME"], "Golf PGA (winner/top-N)": ["KXPGATOUR"],
 "EPL totals+BTTS": ["KXEPLTOTAL","KXEPLBTTS"],
 "Soccer totals+BTTS+spreads (EPL/UCL/LaLiga/SerieA/Bundesliga)": ["KXEPLTOTAL","KXEPLBTTS","KXEPLSPREAD","KXUCLTOTAL","KXUCLBTTS","KXUCLSPREAD","KXLALIGATOTAL","KXLALIGABTTS","KXSERIEATOTAL","KXBUNDESLIGATOTAL"],
 "Soccer totals only (5 comps)": ["KXEPLTOTAL","KXUCLTOTAL","KXLALIGATOTAL","KXSERIEATOTAL","KXBUNDESLIGATOTAL"],
 "Soccer spreads (EPL/UCL)": ["KXEPLSPREAD","KXUCLSPREAD"],
 "EPL corners": ["KXEPLCORNERS"], "Tennis ITF": ["KXITFMATCH"],
 "Non-sports: S&P 500 daily range (INXU)": ["KXINXU"], "Non-sports: BTC daily (BTCD)": ["KXBTCD"], "Non-sports: NYC high temp (not combo-eligible)": ["KXHIGHNY"],
}
def load(series):
    rows = []
    for pre in ("calib_", "calibhist_"):
        fn = os.path.join(D, f"{pre}{series}.csv")
        if os.path.exists(fn):
            rows += list(csv.DictReader(open(fn)))
        elif os.path.exists(fn + ".gz"):
            rows += list(csv.DictReader(gzip.open(fn + ".gz", "rt")))
    seen = set(); out = []
    for r in rows:
        if r["ticker"] in seen: continue
        seen.add(r["ticker"]); out.append(r)
    return out
fee = lambda a: 0.07 * a * (1 - a)
def logit(p): p = min(max(p, 0.005), 0.995); return math.log(p / (1 - p))
def fit_slope(x, y, iters=50):
    a, b = 0.0, 1.0
    for _ in range(iters):
        z = a + b * x; p = 1 / (1 + np.exp(-z)); w = p * (1 - p) + 1e-9
        g = np.array([np.sum(y - p), np.sum((y - p) * x)])
        H = np.array([[np.sum(w), np.sum(w * x)], [np.sum(w * x), np.sum(w * x * x)]])
        try: a, b = np.array([a, b]) + np.linalg.solve(H, g)
        except Exception: break
    return a, b
def boot(events, fn, B=400, seed=7):
    rnd = random.Random(seed); keys = list(events); vals = []
    for _ in range(B):
        samp = [r for _ in keys for r in events[keys[rnd.randrange(len(keys))]]]
        v = fn(samp)
        if v is not None: vals.append(v)
    vals.sort(); return (vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]) if vals else (None, None)
def side_rows(rows):
    """Favourite side of each market at the executable price: YES at ask if mid>=.5 else NO at 1-bid."""
    out = []
    for r in rows:
        m = float(r["mid"]); a = float(r["ask"]); b = float(r["bid"]); y = int(r["y"])
        if m >= 0.5: out.append((a, y, r["event"], m))
        else: out.append((1 - b, 1 - y, r["event"], 1 - m))
    return out
def ev(rs): return (sum(t[1] - t[0] - fee(t[0]) for t in rs) / len(rs)) if rs else None
def summarize(name, rows):
    if not rows: return None
    p = np.array([float(r["mid"]) for r in rows]); y = np.array([int(r["y"]) for r in rows])
    ev_ = {}
    for r in rows: ev_.setdefault(r["event"], []).append(r)
    brier = float(np.mean((p - y) ** 2)); pc = np.clip(p, .01, .99)
    ll = float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))
    x = np.array([logit(v) for v in p]); a, b = fit_slope(x, y)
    def slope_fn(s):
        xx = np.array([logit(float(r["mid"])) for r in s]); yy = np.array([int(r["y"]) for r in s]); return fit_slope(xx, yy)[1]
    slo, shi = boot(ev_, slope_fn, B=200)
    buckets = []
    for lo in np.arange(0, 1, 0.1):
        msk = (p >= lo) & (p < lo + 0.1)
        if msk.sum(): buckets.append({"bucket": f"{lo:.1f}-{lo+.1:.1f}", "n": int(msk.sum()), "mean_mid": round(float(p[msk].mean()), 3), "hit": round(float(y[msk].mean()), 3)})
    sr = side_rows(rows); sev = {}
    for t in sr: sev.setdefault(t[2], []).append(t)
    legs = []
    for lo, hi in ((0.5, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0), (0.7, 1.0)):
        rs = [t for t in sr if lo <= t[3] < hi]
        if not rs: continue
        evb = {}
        for t in rs: evb.setdefault(t[2], []).append(t)
        ci = boot(evb, ev, B=400)
        legs.append({"side_mid": f"{lo:.2f}-{hi:.2f}", "n": len(rs), "events": len(evb), "mean_mid": round(sum(t[3] for t in rs) / len(rs), 3), "mean_exec_cost": round(sum(t[0] for t in rs) / len(rs), 3),
                     "hit": round(sum(t[1] for t in rs) / len(rs), 3), "ev_per_$1_contract": round(ev(rs), 4), "ev_ci95": [round(c, 4) if c is not None else None for c in ci]})
    spread = float(np.median([float(r["ask"]) - float(r["bid"]) for r in rows]))
    dates = sorted(r["close_time"][:10] for r in rows)
    return {"group": name, "n": len(rows), "events": len(ev_), "from": dates[0], "to": dates[-1], "median_spread": round(spread, 3),
            "brier": round(brier, 4), "logloss": round(ll, 4), "flb_slope": round(float(b), 3), "flb_slope_ci95": [round(slo, 3), round(shi, 3)],
            "buckets": buckets, "fav_side_legs": legs}
if __name__ == "__main__":
    res = []
    for g, ss in GROUPS.items():
        rows = [r for s in ss for r in load(s)]
        s = summarize(g, rows)
        if s: res.append(s)
    # soccer draws separately
    dr = [r for s in GROUPS["Soccer top-5 EU (EPL/LaLiga/SerieA/Bundesliga/Ligue1)"] + ["KXUCLGAME", "KXMLSGAME"] for r in load(s) if r["ticker"].endswith("-TIE")]
    s = summarize("Soccer draws only (all leagues)", dr)
    if s: res.append(s)
    json.dump(res, open(os.path.join(D, "calibration_summary.json"), "w"), indent=1)
    for s in res:
        print(f"\n## {s['group']}: n={s['n']} markets, {s['events']} events, {s['from']}..{s['to']}, med spread {s['median_spread']}, Brier {s['brier']}, logloss {s['logloss']}, FLB slope {s['flb_slope']} CI {s['flb_slope_ci95']}")
        print("  buckets:", "; ".join(f"{b['bucket']} n={b['n']} mid={b['mean_mid']} hit={b['hit']}" for b in s["buckets"]))
        for l in s["fav_side_legs"]: print("  fav side", l)
