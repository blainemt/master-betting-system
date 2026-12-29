"""NHL skater shots-on-goal models (NHL public API boxscores, api-web.nhle.com). Runtime stdlib; train() uses numpy."""
import json, math, os, glob
from datetime import datetime, timezone
try: from .harness import norm_name, pois_pmf, pois_sf, binary_metrics, calibration, paired_bootstrap
except ImportError: from harness import norm_name, pois_pmf, pois_sf, binary_metrics, calibration, paired_bootstrap
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")
COEF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nhl_coefficients.json")
PRIOR, W, LAST = 1.5576436187283813, 10, 10   # from Blaine's published baseline

def toi_min(s):
    try: m, sec = s.split(":"); return int(m) + int(sec) / 60
    except Exception: return 0.0

def load(seasons=None):
    rows = []
    for fp in glob.glob(os.path.join(RAW, "nhl_box", "*.json")):
        gid = os.path.basename(fp)[:-5]
        if seasons and gid[:4] not in seasons: continue
        d = json.load(open(fp))
        if not all(d.get(k) for k in ("awayTeam", "homeTeam", "playerByGameStats")): continue
        for side in ("awayTeam", "homeTeam"):
            team = d[side]["abbrev"]
            for grp in ("forwards", "defense"):
                for p in d["playerByGameStats"][side].get(grp, []):
                    t = toi_min(p.get("toi", "0:00"))
                    if t <= 0: continue
                    rows.append(dict(pid=p["playerId"], name=p["name"]["default"], team=team, pos="D" if grp == "defense" else "F",
                                     season=gid[:4], gid=gid, start=d["startTimeUTC"], date=d["gameDate"], sog=int(p.get("sog", 0)), toi=t))
    rows.sort(key=lambda r: (r["start"], r["gid"]))
    return rows

def feats(hist, date):
    h = [x for x in hist if x["date"] < date][-LAST:]   # strictly earlier dates, same season (caller passes season history)
    n = len(h); s = sum(x["sog"] for x in h)
    lam0 = (s + W * PRIOR) / (n + W)
    toi = sum(x["toi"] for x in h) / n if n else 0.0
    return dict(n=n, lam0=lam0, toi=toi)

def X(f, pos): return [math.log1p(f["lam0"]), math.log1p(f["toi"]), 1.0 if pos == "D" else 0.0, math.log1p(f["n"]), 1.0 if f["n"] == 0 else 0.0]

def fit_poisson(Xs, ys, l2=1.0, iters=30):
    import numpy as np
    Xa = np.asarray(Xs, float); y = np.asarray(ys, float)
    mu_, sd_ = Xa.mean(0), Xa.std(0); sd_[sd_ == 0] = 1
    Z = np.c_[np.ones(len(Xa)), (Xa - mu_) / sd_]
    w = np.zeros(Z.shape[1]); w[0] = math.log(y.mean())
    for _ in range(iters):
        eta = Z @ w; m = np.exp(eta); g = Z.T @ (y - m) - l2 * np.r_[0, w[1:]]
        Hm = (Z * m[:, None]).T @ Z + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)])
        step = np.linalg.solve(Hm, g); w += step
        if np.abs(step).max() < 1e-9: break
    return {"mu": mu_.tolist(), "sd": sd_.tolist(), "w": w.tolist()}

def pred(m, x): return math.exp(m["w"][0] + sum(w * (v - a) / s for w, v, a, s in zip(m["w"][1:], x, m["mu"], m["sd"])))

def build(rows):
    by = {}; recs = []
    for r in rows:
        key = (r["pid"], r["season"]); h = by.setdefault(key, [])
        f = feats(h, r["date"]); recs.append((r, f)); h.append(r)
    return recs

def train():
    rows = load(); recs = build(rows)
    out = {"generated": datetime.now(timezone.utc).isoformat(), "models": {}}
    test = []; final = None
    for S in ("2025", "2026", "2027"):
        tr = [(r, f) for r, f in recs if r["season"] < S and r["season"] >= "2024"]
        m = fit_poisson([X(f, r["pos"]) for r, f in tr], [r["sog"] for r, f in tr]); final = dict(m, trained_through=f"{int(S)-1}-season", n_train=len(tr))
        for r, f in recs:
            if r["season"] != S: continue
            lam = pred(m, X(f, r["pos"])); lam0 = f["lam0"]
            t = dict(date=r["date"], season=r["season"], gid=r["gid"], sog=r["sog"], lam=lam, lam0=lam0,
                     lp=math.log(max(pois_pmf(r["sog"], lam), 1e-12)), lp0=math.log(max(pois_pmf(r["sog"], lam0), 1e-12)))
            test.append(t)
    json.dump(final, open(COEF, "w"), indent=1)
    seas = {"2025": "2025-26", "2026": "2026-27 (to date)"}
    for line in (1.5, 2.5, 3.5):
        bt = [dict(date=t["date"], season=t["season"], y=int(t["sog"] > line), model=pois_sf(line, t["lam"]), base=pois_sf(line, t["lam0"])) for t in test]
        d = {"name": f"NHL SOG over {line}", "league": "nhl", "status": "testing",
             "description": "Poisson regression on shrunken last-10 SOG mean, last-10 TOI, position, sample size (NHL API boxscores). Refit before each season on prior seasons. PP/PK TOI shares from the original candidate are not available in boxscores.",
             "baseline": f"Last-10 SOG mean shrunk to {PRIOR:.3f} with weight 10, Poisson (Blaine's published baseline)", "line": f"Over {line}",
             "model": binary_metrics(bt, "model"), "base": binary_metrics(bt, "base"), "paired": paired_bootstrap(bt, "model", "base"),
             "calibration": calibration(bt, "model"), "calibration_base": calibration(bt, "base"),
             "by_season": {seas[s]: {"model": binary_metrics([b for b in bt if b["season"] == s], "model"), "base": binary_metrics([b for b in bt if b["season"] == s], "base")} for s in seas if any(b["season"] == s for b in bt)}}
        out["models"][f"nhl_sog_{str(line).replace('.', '_')}"] = d
    out["models"]["nhl_sog_1_5"]["count_logscore"] = {"model": round(sum(t["lp"] for t in test) / len(test), 4), "base": round(sum(t["lp0"] for t in test) / len(test), 4), "n": len(test)}
    return out

class Runtime:
    def __init__(self):
        self.ok = False
        try:
            self.coef = json.load(open(COEF))
            names = json.load(open(os.path.join(RAW, "nhl_names.json")))
            # This directory also contains ESPN-ID captures (4018...). Their
            # filename prefix is not an NHL season. Select the latest season
            # from usable skater rows, never from the largest cache filename.
            rows = load()
            latest = max(r['season'] for r in rows)
            rows = [r for r in rows if r['season'] == latest]
            self.by = {}
            for r in rows: self.by.setdefault(r["pid"], []).append(r)
            self.byname = {norm_name(v): int(k) for k, v in names.items()}
            self.display = {int(k): v for k, v in names.items()}
            self.ok = True
        except Exception as ex: print("nhl runtime unavailable:", ex)
    def lam(self, name, date):
        pid = self.byname.get(norm_name(name))
        if pid is None or pid not in self.by: return None, None
        h = self.by[pid]; f = feats(h, date)
        return pred(self.coef, X(f, h[-1]["pos"])), f
    def predict(self, name, date, line):
        lam, f = self.lam(name, date)
        return None if lam is None else pois_sf(line, lam)
    def candidates(self, teams, date):
        out = []
        for pid, h in self.by.items():
            if h[-1]["team"] not in teams or pid not in self.display: continue
            if len([x for x in h if x["date"] < date][-5:]) < 3: continue
            f = feats(h, date); lam = pred(self.coef, X(f, h[-1]["pos"]))
            out.append((self.display[pid], h[-1]["team"], lam, f["lam0"]))
        return out

if __name__ == "__main__":
    res = train()
    json.dump(res, open(os.path.join(os.path.dirname(COEF), "backtest_nhl.json"), "w"), indent=1)
    for k, v in res["models"].items(): print(k, v["model"], v["base"], v["paired"], v.get("count_logscore"))
