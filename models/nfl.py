"""NFL player models. Runtime is stdlib; train() needs numpy (offline only).
Data: nflverse stats_player_week_{season}.csv + nfldata games.csv (free GitHub releases)."""
import csv, json, math, os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
try: from .harness import norm_name, sigmoid, pois_sf, norm_sf, binary_metrics, calibration, paired_bootstrap
except ImportError: from harness import norm_name, sigmoid, pois_sf, norm_sf, binary_metrics, calibration, paired_bootstrap
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")
COEF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nfl_coefficients.json")
ET = ZoneInfo("America/New_York")
WR6 = {"mean": [4.61185377086931, 4.655497985031644], "scale": [2.856918886149168, 3.061674931104121],
       "coef": [1.1858258631132286, 0.31079769492823034], "intercept": -0.7505171003648546, "cal": [1.153406002118147, -0.05873116447148538]}

def kickoff(g):
    t = g.get("gametime") or "13:00"
    return datetime.fromisoformat(f"{g['gameday']}T{t}").replace(tzinfo=ET).astimezone(timezone.utc)

def load(seasons):
    games = {r["game_id"]: r for r in csv.DictReader(open(os.path.join(RAW, "nfl_games.csv"))) if int(r["season"]) >= min(seasons) - 1}
    rows = []
    for s in seasons:
        fp = os.path.join(RAW, f"nfl_week_{s}.csv")
        if not os.path.exists(fp): continue
        for r in csv.DictReader(open(fp)):
            g = games.get(r["game_id"])
            if not g: continue
            f = lambda k: float(r[k]) if r.get(k) not in (None, "", "NA") else 0.0
            rows.append(dict(pid=r["player_id"], name=r["player_display_name"], pos=r["position"], season=int(r["season"]), week=int(r["week"]),
                             stype=r["season_type"], gid=r["game_id"], team=r["team"], ko=kickoff(g), targets=f("targets"), rec=f("receptions"),
                             recyd=f("receiving_yards"), att=f("attempts"), passyd=f("passing_yards")))
    rows.sort(key=lambda r: r["ko"])
    return rows, games

def histories(rows):
    """For each row, the player's earlier rows (strictly earlier kickoff). Returns dict index->list."""
    by = {}
    out = []
    for r in rows:
        h = by.setdefault(r["pid"], [])
        out.append(list(h))
        h.append(r)
    return out

def wr_feats(r, hist):
    h = [x for x in hist if x["team"] == r["team"] and x["ko"] < r["ko"] and (r["ko"] - x["ko"]).days <= 365]
    # continuous spell: drop anything before the most recent team change
    h8 = h[-8:]
    if len(h8) < 3: return None
    m = lambda k, xs: sum(x[k] for x in xs) / len(xs)
    return dict(p8=m("targets", h8), p3=m("targets", h8[-3:]), hits=sum(x["targets"] >= 6 for x in h8), n=len(h8),
                r8=m("rec", h8), r3=m("rec", h8[-3:]), y8=m("recyd", h8), y3=m("recyd", h8[-3:]))

def wr6_prob(f):
    z = sum(c * (x - mu) / sc for c, x, mu, sc in zip(WR6["coef"], (f["p8"], f["p3"]), WR6["mean"], WR6["scale"])) + WR6["intercept"]
    return sigmoid(WR6["cal"][0] * z + WR6["cal"][1])

def qb_feats(r, hist):
    h = [x for x in hist if x["att"] >= 10 and x["ko"] < r["ko"] and (r["ko"] - x["ko"]).days <= 365][-8:]
    if len(h) < 3: return None
    m = lambda k, xs: sum(x[k] for x in xs) / len(xs)
    return dict(a8=m("att", h), a3=m("att", h[-3:]), y8=m("passyd", h), y3=m("passyd", h[-3:]), n=len(h))

# ----- ridge helpers (numpy offline) -----
def ridge_fit(X, y, lam=1.0):
    import numpy as np
    X = np.asarray(X, float); y = np.asarray(y, float)
    mu, sd = X.mean(0), X.std(0); sd[sd == 0] = 1
    Z = (X - mu) / sd; Z1 = np.c_[np.ones(len(Z)), Z]
    I = np.eye(Z1.shape[1]); I[0, 0] = 0
    w = np.linalg.solve(Z1.T @ Z1 + lam * I, Z1.T @ y)
    return {"mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist()}
def emp_sf(line, mu, scale, q):
    """P(Y>line) using empirical standardized residual quantiles q (sorted list), Y = mu + scale*e."""
    t = (line - mu) / scale
    import bisect
    return min(0.995, max(0.005, 1 - bisect.bisect_right(q, t) / len(q)))
def quant(xs, n=200):
    xs = sorted(xs); return [xs[int(i * (len(xs) - 1) / (n - 1))] for i in range(n)]
def ridge_pred(m, x): return m["w"][0] + sum(w * (v - a) / s for w, v, a, s in zip(m["w"][1:], x, m["mu"], m["sd"]))

WRX = lambda f: [f["p8"], f["p3"], f["r8"], f["r3"], f["y8"], f["y3"]]
QBX = lambda f: [f["a8"], f["a3"], f["y8"], f["y3"]]

def train():
    """Walk-forward by season: for test season S, fit on seasons < S (regular+post). Writes coefficients + backtest JSON."""
    import numpy as np
    rows, _ = load(list(range(2020, 2027)))
    H = histories(rows)
    recs = []
    for r, h in zip(rows, H):
        if r["pos"] == "WR":
            f = wr_feats(r, h)
            if f: recs.append(("wr", r, f))
        if r["pos"] == "QB" and r["att"] >= 15:
            f = qb_feats(r, h)
            if f: recs.append(("qb", r, f))
    out = {"generated": datetime.now(timezone.utc).isoformat(), "models": {}}
    wr_test, rec_test, yd_test, qb_test = [], [], [], []
    final = {}
    for S in (2023, 2024, 2025, 2026, 2027):
        tr = [x for x in recs if x[1]["season"] < S]; te = [x for x in recs if x[1]["season"] == S]
        wtr = [x for x in tr if x[0] == "wr"]; qtr = [x for x in tr if x[0] == "qb"]
        mrec = ridge_fit([WRX(f) for _, _, f in wtr], [r["rec"] for _, r, _ in wtr], 5.0)
        myd = ridge_fit([WRX(f) for _, _, f in wtr], [r["recyd"] for _, r, _ in wtr], 5.0)
        mqb = ridge_fit([QBX(f) for _, _, f in qtr], [r["passyd"] for _, r, _ in qtr], 5.0)
        res_yd = np.array([r["recyd"] - ridge_pred(myd, WRX(f)) for _, r, f in wtr]); pr_yd = np.array([max(ridge_pred(myd, WRX(f)), 1) for _, _, f in wtr])
        qyd = quant((res_yd / np.sqrt(pr_yd)).tolist())                                   # empirical residuals, scale sqrt(mu)
        qyd_b = quant([(r["recyd"] - f["y8"]) / math.sqrt(max(f["y8"], 1)) for _, r, f in wtr])
        qqb = quant([r["passyd"] - ridge_pred(mqb, QBX(f)) for _, r, f in qtr]); qqb_b = quant([r["passyd"] - f["y8"] for _, r, f in qtr])
        final = {"wr_rec": mrec, "wr_yd": myd, "wr_yd_q": qyd, "qb_yd": mqb, "qb_q": qqb, "trained_through_season": S - 1}
        for kind, r, f in te:
            date = r["ko"].astimezone(ET).date().isoformat()
            if kind == "wr":
                wr_test.append(dict(date=date, season=S, week=r["week"], y=int(r["targets"] >= 6), model=wr6_prob(f), base=(f["hits"] + 1) / (f["n"] + 2)))
                mu = max(ridge_pred(mrec, WRX(f)), 0.05); line = math.floor(f["r8"]) + 0.5
                rec_test.append(dict(date=date, season=S, y=int(r["rec"] > line), model=pois_sf(line, mu), base=pois_sf(line, max(f["r8"], .05)), err=abs(r["rec"] - mu), berr=abs(r["rec"] - f["r8"])))
                mu = max(ridge_pred(myd, WRX(f)), 1); line = round(f["y8"]) + 0.5
                yd_test.append(dict(date=date, season=S, y=int(r["recyd"] > line), model=emp_sf(line, mu, math.sqrt(mu), qyd), base=emp_sf(line, f["y8"], math.sqrt(max(f["y8"], 1)), qyd_b), err=abs(r["recyd"] - mu), berr=abs(r["recyd"] - f["y8"])))
            else:
                mu = ridge_pred(mqb, QBX(f)); line = round(f["y8"]) + 0.5
                qb_test.append(dict(date=date, season=S, y=int(r["passyd"] > line), model=emp_sf(line, mu, 1, qqb), base=emp_sf(line, f["y8"], 1, qqb_b), err=abs(r["passyd"] - mu), berr=abs(r["passyd"] - f["y8"])))
    json.dump(final, open(COEF, "w"), indent=1)
    def summarize(test, name, desc, base_desc, line_desc, mae=False):
        d = {"name": name, "league": "nfl", "status": "testing", "description": desc, "baseline": base_desc, "line": line_desc,
             "model": binary_metrics(test, "model"), "base": binary_metrics(test, "base"), "paired": paired_bootstrap(test, "model", "base"),
             "calibration": calibration(test, "model"), "calibration_base": calibration(test, "base"),
             "by_season": {s: {"model": binary_metrics([t for t in test if t["season"] == s], "model"), "base": binary_metrics([t for t in test if t["season"] == s], "base")} for s in sorted({t["season"] for t in test})}}
        if mae:
            d["mae"] = round(sum(t["err"] for t in test) / len(test), 2); d["mae_base"] = round(sum(t["berr"] for t in test) / len(test), 2)
            for s in d["by_season"]:
                g = [t for t in test if t["season"] == s]; d["by_season"][s]["mae"] = round(sum(t["err"] for t in g) / len(g), 2); d["by_season"][s]["mae_base"] = round(sum(t["berr"] for t in g) / len(g), 2)
        return d
    wr_test = [t for t in wr_test if t["season"] >= 2024]  # 2023 was the model's calibration season (in-sample)
    out["models"]["nfl_wr6"] = summarize(wr_test, "NFL WR 6+ targets", "Blaine's saved count model (prior-8/prior-3 target means, logistic + Platt calibration; trained 2020-22, calibrated 2023). Fixed coefficients, no refit.",
                                         "Prior hit rate (hits+1)/(n+2) over last 3-8 same-team games", "≥6 targets, conditional on playing")
    out["models"]["nfl_wr_rec"] = summarize(rec_test, "NFL WR receptions", "Ridge on prior-8/3 targets, receptions, yards; Poisson distribution. Refit each season on prior seasons.", "Last-8 receptions mean, Poisson", "Over floor(last-8 mean)+0.5 (pseudo line)", True)
    out["models"]["nfl_wr_yds"] = summarize(yd_test, "NFL WR receiving yards", "Ridge on prior-8/3 targets, receptions, yards; empirical residual distribution (scale √mean) from training seasons. Refit each season.", "Last-8 yards mean + its own empirical residual distribution", "Over round(last-8 mean)+0.5 (pseudo line)", True)
    out["models"]["nfl_qb_yds"] = summarize(qb_test, "NFL QB passing yards", "Ridge on last-8/last-3 attempts and yards (QBs with ≥15 attempts), empirical residuals. Refit each season.", "Last-8 yards mean + empirical residuals", "Over round(last-8 mean)+0.5 (pseudo line)", True)
    return out

# ---------------- runtime (stdlib) ----------------
class Runtime:
    def __init__(self):
        self.ok = False
        try:
            self.coef = json.load(open(COEF))
            self.rows, self.games = load([datetime.now().year - 1, datetime.now().year])
            self.by = {}
            for r in self.rows: self.by.setdefault(r["pid"], []).append(r)
            self.byname = {}
            for r in self.rows: self.byname[norm_name(r["name"])] = r["pid"]
            self.ok = True
        except Exception as ex: print("nfl runtime unavailable:", ex)
    def team_games(self, start_utc, home_abbr, away_abbr):
        st = datetime.fromisoformat(start_utc)
        for g in self.games.values():
            if {g["home_team"], g["away_team"]} == {fix(home_abbr), fix(away_abbr)} and abs((kickoff(g) - st).total_seconds()) < 6 * 3600: return g
    def player_row(self, pid, team, ko):
        return dict(pid=pid, team=team, ko=ko)
    def predict(self, name, team, ko, market, line):
        pid = self.byname.get(norm_name(name))
        if not pid: return None
        hist = [x for x in self.by[pid] if x["ko"] < ko]
        if not hist: return None
        team = team or hist[-1]["team"]; r = dict(pid=pid, team=team, ko=ko)
        pos = hist[-1]["pos"]
        if market in ("player_reception_yds", "player_receptions", "targets6") and pos in ("WR",):
            f = wr_feats(r, hist)
            if not f: return None
            if market == "targets6": return wr6_prob(f)
            if market == "player_receptions": return pois_sf(line, max(ridge_pred(self.coef["wr_rec"], WRX(f)), .05))
            mu = max(ridge_pred(self.coef["wr_yd"], WRX(f)), 1); return emp_sf(line, mu, math.sqrt(mu), self.coef["wr_yd_q"])
        if market == "player_pass_yds" and pos == "QB":
            f = qb_feats(r, hist)
            if not f: return None
            return emp_sf(line, ridge_pred(self.coef["qb_yd"], QBX(f)), 1, self.coef["qb_q"])
        return None
    def wr_candidates(self, teams, ko):
        out = []
        for pid, hist in self.by.items():
            h = [x for x in hist if x["ko"] < ko]
            if not h or h[-1]["pos"] != "WR" or h[-1]["team"] not in teams or (ko - h[-1]["ko"]).days > 21: continue
            f = wr_feats(dict(pid=pid, team=h[-1]["team"], ko=ko), h)
            if f: out.append((h[-1]["name"], h[-1]["team"], wr6_prob(f), f))
        return out
ESPN_FIX = {"WSH": "WAS", "LAR": "LA", "JAX": "JAX"}
def fix(a): return ESPN_FIX.get(a, a)

if __name__ == "__main__":
    res = train()
    json.dump(res, open(os.path.join(os.path.dirname(COEF), "backtest_nfl.json"), "w"), indent=1)
    for k, v in res["models"].items(): print(k, v["model"], v["base"], v.get("mae"), v.get("mae_base"), v["paired"])
