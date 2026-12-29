"""NBA player props: expected minutes x per-minute rate shrunk to league average (ESPN public box scores).
Runtime stdlib; dispersion fit is stdlib grid search."""
import json, math, os, glob
from datetime import datetime, timezone
try: from .harness import norm_name, pois_sf, nb_sf, binary_metrics, calibration, paired_bootstrap
except ImportError: from harness import norm_name, pois_sf, nb_sf, binary_metrics, calibration, paired_bootstrap
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")
COEF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nba_coefficients.json")
STATS = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes"}
K_MIN = 150.0   # shrinkage weight (minutes) toward league per-minute rate

def load():
    rows = []
    for fp in glob.glob(os.path.join(RAW, "nba_box", "*.json")):
        d = json.load(open(fp))
        for t in d["players"]:
            team = t.get("team", {}).get("abbreviation")
            for s in t.get("statistics", [])[:1]:
                keys = s.get("keys") or []
                for a in s.get("athletes", []):
                    st = a.get("stats") or []
                    if a.get("didNotPlay") or len(st) != len(keys): continue
                    v = dict(zip(keys, st))
                    try: mins = float(v["minutes"])
                    except (ValueError, KeyError): continue
                    if mins <= 0: continue
                    num = lambda k: float(v[k]) if v.get(k) not in (None, "", "--") else 0.0
                    rows.append(dict(pid=a["athlete"]["id"], name=a["athlete"]["displayName"], team=team, date=d["date"][:10], start=d["date"], gid=d["id"],
                                     minutes=mins, points=num("points"), rebounds=num("rebounds"), assists=num("assists"),
                                     threes=float(str(v.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "0-0")).split("-")[0] or 0)))
    rows.sort(key=lambda r: (r["start"], r["gid"]))
    return rows

def feats(h, league):
    h10 = h[-10:]; h25 = h[-25:]
    if len(h10) < 3: return None
    emin = sum(x["minutes"] for x in h10) / len(h10)
    m25 = sum(x["minutes"] for x in h25)
    out = {"n": len(h10), "emin": emin}
    for k in ("points", "rebounds", "assists", "threes"):
        rate = (sum(x[k] for x in h25) + K_MIN * league[k]) / (m25 + K_MIN)
        out[k] = emin * rate; out[k + "_b"] = sum(x[k] for x in h10) / len(h10)
    return out

def walk(rows):
    """Yields (row, feats) with features from strictly earlier games; league rates are running (prior only)."""
    tot = {k: 0.0 for k in ("points", "rebounds", "assists", "threes", "minutes")}
    by = {}; cur_date = None; pending = []
    for r in rows:
        if r["date"] != cur_date:
            for p in pending:
                for k in tot: tot[k] += p[k]
            pending = []; cur_date = r["date"]
        league = {k: (tot[k] / tot["minutes"] if tot["minutes"] else {"points": .46, "rebounds": .18, "assists": .11, "threes": .05}[k]) for k in ("points", "rebounds", "assists", "threes")}
        h = by.setdefault(r["pid"], [])
        f = feats([x for x in h if x["date"] < r["date"]], league)
        if f: yield r, f
        h.append(r); pending.append(r)

def train():
    rows = load(); recs = list(walk(rows))
    split = "2026-01-01"
    fit = [x for x in recs if x[1] and x[0]["date"] < split]; test = [x for x in recs if x[0]["date"] >= split]
    out = {"generated": datetime.now(timezone.utc).isoformat(), "models": {}}; coef = {"K_MIN": K_MIN, "r": {}}
    for mk, k in STATS.items():
        # dispersion r by grid search on fit period (max mean log-lik of NB at pseudo lines via binary log loss)
        def ll(r_):
            s = 0
            for row, f in fit[::3]:
                line = math.floor(f[k + "_b"]) + 0.5; p = nb_sf(line, max(f[k], .05), r_); y = row[k] > line
                p = min(max(p, 1e-6), 1 - 1e-6); s -= math.log(p if y else 1 - p)
            return s
        best = min([2, 4, 8, 15, 30, 60, 1000], key=ll); coef["r"][k] = best
        bt = []
        for row, f in test:
            line = math.floor(f[k + "_b"]) + 0.5
            bt.append(dict(date=row["date"], season="2025-26" if row["date"] < "2026-08-01" else "2026-27", y=int(row[k] > line),
                           model=nb_sf(line, max(f[k], .05), best), base=pois_sf(line, max(f[k + "_b"], .05)),
                           err=abs(row[k] - f[k]), berr=abs(row[k] - f[k + "_b"])))
        d = {"name": f"NBA {k}", "league": "nba", "status": "testing",
             "description": f"Expected minutes (last 10) x per-minute rate (last 25 games) shrunk to running league rate ({K_MIN:g} min weight); negative binomial r={best} fit on Oct–Dec 2025.",
             "baseline": "Last-10 mean, Poisson", "line": "Over floor(last-10 mean)+0.5 (pseudo line)",
             "model": binary_metrics(bt, "model"), "base": binary_metrics(bt, "base"), "paired": paired_bootstrap(bt, "model", "base"),
             "calibration": calibration(bt, "model"), "calibration_base": calibration(bt, "base"),
             "mae": round(sum(b["err"] for b in bt) / len(bt), 3), "mae_base": round(sum(b["berr"] for b in bt) / len(bt), 3),
             "by_season": {s: {"model": binary_metrics([b for b in bt if b["season"] == s], "model"), "base": binary_metrics([b for b in bt if b["season"] == s], "base")} for s in sorted({b["season"] for b in bt})}}
        out["models"][f"nba_{k}"] = d
    json.dump(coef, open(COEF, "w"), indent=1)
    return out

class Runtime:
    def __init__(self):
        self.ok = False
        try:
            self.coef = json.load(open(COEF)); rows = load()
            self.by = {}; tot = {k: 0.0 for k in ("points", "rebounds", "assists", "threes", "minutes")}
            for r in rows:
                self.by.setdefault(norm_name(r["name"]), []).append(r)
                for k in tot: tot[k] += r[k]
            self.league = {k: tot[k] / tot["minutes"] for k in ("points", "rebounds", "assists", "threes")}
            self.ok = True
        except Exception as ex: print("nba runtime unavailable:", ex)
    def predict(self, name, date, market, line):
        k = STATS.get(market); h = self.by.get(norm_name(name))
        if not k or not h: return None
        f = feats([x for x in h if x["date"] < date], self.league)
        if not f: return None
        return nb_sf(line, max(f[k], .05), self.coef["r"][k])
    def mean(self, name, date, market):
        k = STATS.get(market); h = self.by.get(norm_name(name))
        if not k or not h: return None
        f = feats([x for x in h if x["date"] < date], self.league)
        return f and f[k]

if __name__ == "__main__":
    res = train()
    json.dump(res, open(os.path.join(os.path.dirname(COEF), "backtest_nba.json"), "w"), indent=1)
    for k, v in res["models"].items(): print(k, v["model"], v["base"], v["mae"], v["mae_base"], v["paired"])
