#!/usr/bin/env python3
"""CLA-928 stage 3: (1) is the pace tail effect just the size of the total line?  (2) multi-season NCAAB player
floors and ceilings against opponent tempo, with the market-implied team total in the baseline.
Inputs: ncaab928_feat.csv (unsealed only) and data/cbb/player_box_YYYY.parquet restricted to those game ids."""
import json
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/claude_architect/reports/CLA-928_scripts")
f = pd.read_csv(os.path.join(OUT, "ncaab928_feat.csv"))
assert f.game_day.max() < "2026-12-27"
RES = {}


def logit_fit(X, y, ridge=4.0):
    """Newton logistic; X without intercept; ridge on slopes only."""
    Z = np.column_stack([np.ones(len(y)), X]); b = np.zeros(Z.shape[1]); b[0] = np.log(y.mean() / (1 - y.mean()))
    R = np.eye(Z.shape[1]) * ridge; R[0, 0] = 0
    for _ in range(30):
        p = 1 / (1 + np.exp(-Z @ b)); w = p * (1 - p)
        g = Z.T @ (y - p) - R @ b; H = (Z * w[:, None]).T @ Z + R
        d = np.linalg.solve(H, g); b += d
        if np.abs(d).sum() < 1e-9:
            break
    return b


def pred(X, b):
    return 1 / (1 + np.exp(-(b[0] + np.asarray(X) @ b[1:])))


def cl_mean_z(v, cl):
    s = pd.DataFrame({"v": v, "c": cl}).groupby("c").v.agg(["sum", "size"]); m = v.mean()
    se = np.sqrt(((s["sum"] - s["size"] * m) ** 2).sum()) / len(v)
    return float(m), float(m / se) if se > 0 else 0.0


# ---------------- 1. line scale ----------------
fs = f[(f.n_h >= 4) & (f.n_a >= 4) & f.total.notna() & f.sx.notna()].copy().sort_values(["game_day", "game_id"])
fs["ym"] = fs.game_day.str[:7]; fs["absR"] = fs.R.abs()
KS = (10, 15, 20, 25)
for k in KS:
    fs[f"NO{k}"] = (fs.R <= k).astype(float); fs[f"YES{k}"] = (fs.R >= -k).astype(float)
    fs[f"pNO{k}"] = (fs.R <= k / 146.0 * fs.total).astype(float)      # distance scaled to the line (146 = mean line)
    fs[f"pYES{k}"] = (fs.R >= -k / 146.0 * fs.total).astype(float)
print("== 1a. residual SD and tails by closing-line third (cuts fixed at 141.5 / 150.5) ==")
fs["lt"] = np.where(fs.total < 141.5, 0, np.where(fs.total < 150.5, 1, 2))
t = fs.groupby("lt").agg(n=("R", "size"), line=("total", "mean"), R=("R", "mean"), sd=("R", "std"), NO20=("NO20", "mean"), NO25=("NO25", "mean"),
                         YES20=("YES20", "mean"), YES25=("YES25", "mean"), pNO20=("pNO20", "mean"), pYES20=("pYES20", "mean"),
                         pNO25=("pNO25", "mean"), pYES25=("pYES25", "mean")).round(4)
print(t.to_string()); RES["line_third"] = json.loads(t.reset_index().to_json(orient="records"))
print(fs.groupby(["season", "lt"]).agg(n=("R", "size"), sd=("R", "std"), YES20=("YES20", "mean"), NO20=("NO20", "mean")).round(4).to_string())
# within a line third, does as-of pace still matter?
fs["Presid"] = np.nan
b = np.polyfit(fs.total, fs.P, 1); fs["Presid"] = fs.P - np.polyval(b, fs.total)
fs["pr3"] = pd.qcut(fs.Presid, 3, labels=False)
print("YES20 / NO20 by line third x pace-beyond-line third:")
print(fs.pivot_table(index="lt", columns="pr3", values="YES20", aggfunc="mean").round(4).to_string())
print(fs.pivot_table(index="lt", columns="pr3", values="NO20", aggfunc="mean").round(4).to_string())

print("== 1b. expanding monthly walk-forward: pooled rate vs +line vs +line+pace (Brier change x1e5, z) ==")
blocks = [b for b in sorted(fs.ym.unique()) if b >= "2024-11"]
rows = []
for tb in blocks:
    tr = fs[fs.ym < tb]; te = fs[fs.ym == tb]
    if not len(te):
        continue
    mu = tr[["total", "P"]].mean(); sd = tr[["total", "P"]].std()
    Xtr = ((tr[["total", "P"]] - mu) / sd).values; Xte = ((te[["total", "P"]] - mu) / sd).values
    for k in KS:
        for side in ("NO", "YES"):
            r = f"{side}{k}"; ytr = tr[r].values; yte = te[r].values
            pb = np.full(len(te), ytr.mean())
            pl = pred(Xte[:, :1], logit_fit(Xtr[:, :1], ytr)); plp = pred(Xte, logit_fit(Xtr, ytr))
            rows.append(pd.DataFrame({"day": te.game_day.values, "season": te.season.values, "rung": r, "y": yte, "pb": pb, "pl": pl, "plp": plp,
                                      "lt": te["lt"].values}))
wf = pd.concat(rows, ignore_index=True)
W = {}
for r in sorted(wf.rung.unique()) + ["k20plus", "all"]:
    w = wf if r == "all" else (wf[wf.rung.isin(["NO20", "NO25", "YES20", "YES25"])] if r == "k20plus" else wf[wf.rung == r])
    d1 = ((w.pl - w.y) ** 2 - (w.pb - w.y) ** 2).values; d2 = ((w.plp - w.y) ** 2 - (w.pl - w.y) ** 2).values
    a = cl_mean_z(d1, w.day.values); c = cl_mean_z(d2, w.day.values)
    W[r] = [len(w), round(1e5 * a[0], 1), round(a[1], 2), round(1e5 * c[0], 1), round(c[1], 2)]
    print(r, "n", len(w), "line vs pooled %.1f (z %.2f) | pace added to line %.1f (z %.2f)" % (1e5 * a[0], a[1], 1e5 * c[0], c[1]))
RES["wf_line"] = W
w = wf[wf.rung.isin(["YES20", "YES25"])]
print("YES k>=20 line-vs-pooled by season:", {int(s): round(1e5 * (((x.pl - x.y) ** 2 - (x.pb - x.y) ** 2).mean()), 1) for s, x in w.groupby("season")})
print("calibration of the line model on YES20, by line third (test rows): pooled prob / line prob / realised")
w = wf[wf.rung == "YES20"]
c = w.groupby("lt").agg(n=("y", "size"), pooled=("pb", "mean"), line=("pl", "mean"), real=("y", "mean")).round(4); print(c.to_string())
RES["cal_YES20_line"] = json.loads(c.reset_index().to_json(orient="records"))
w = wf[wf.rung == "NO20"]
c = w.groupby("lt").agg(n=("y", "size"), pooled=("pb", "mean"), line=("pl", "mean"), real=("y", "mean")).round(4); print(c.to_string())
RES["cal_NO20_line"] = json.loads(c.reset_index().to_json(orient="records"))

# ---------------- 2. player floors and ceilings ----------------
gid = set(f.game_id)
pb = []
for s in (2024, 2025, 2026, 2027):
    p = pd.read_parquet(os.path.join(ROOT, f"data/cbb/player_box_{s}.parquet"),
                        columns=["game_id", "season", "athlete_id", "team_id", "minutes", "points", "rebounds", "did_not_play"])
    pb.append(p[p.game_id.isin(gid)])
pb = pd.concat(pb)
for c in ("minutes", "points", "rebounds"):
    pb[c] = pd.to_numeric(pb[c], errors="coerce")
pb = pb[(pb.minutes > 0) & pb.points.notna()]
pb = pb.merge(f[["game_id", "game_day", "home_id", "away_id", "home_score", "away_score", "t_h", "t_a", "n_h", "n_a", "sx",
                 "home_spread", "total"]], on="game_id")
pb = pb.sort_values(["season", "athlete_id", "game_day"])
grp = pb.groupby(["season", "athlete_id"])
pb["n_prior"] = grp.cumcount()
for c in ("minutes", "points", "rebounds"):
    pb["m_" + c] = grp[c].transform(lambda x: x.shift().expanding().mean())
# team as-of scoring norm
tg = pd.concat([f[["season", "game_id", "game_day", "home_id", "home_score"]].rename(columns={"home_id": "team_id", "home_score": "sc"}),
                f[["season", "game_id", "game_day", "away_id", "away_score"]].rename(columns={"away_id": "team_id", "away_score": "sc"})])
tg = tg.sort_values(["season", "team_id", "game_day"])
tg["team_norm"] = tg.groupby(["season", "team_id"]).sc.transform(lambda x: x.shift().expanding().mean())
pb = pb.merge(tg[["game_id", "team_id", "team_norm"]], on=["game_id", "team_id"])
home = pb.team_id == pb.home_id
pb["t_own"] = np.where(home, pb.t_h, pb.t_a); pb["t_opp"] = np.where(home, pb.t_a, pb.t_h)
pb["itt"] = pb.total / 2 - np.where(home, pb.home_spread, -pb.home_spread) / 2
pb["itt_rel"] = pb.itt - pb.team_norm
pb["pace_own"] = pb.t_opp - pb.t_own                     # expected game pace against the team's own norm
P = pb[(pb.n_prior >= 5) & (pb.m_minutes >= 24) & (pb.m_points >= 10) & (pb.n_h >= 4) & (pb.n_a >= 4) & pb.itt_rel.notna() & pb.t_opp.notna()].copy()
P["F50"] = (P.points >= 0.5 * P.m_points).astype(float); P["F35"] = (P.points >= 0.35 * P.m_points).astype(float)
P["C180"] = (P.points <= 1.8 * P.m_points).astype(float)
P["RF40"] = np.where(P.m_rebounds >= 6, (P.rebounds >= 0.4 * P.m_rebounds).astype(float), np.nan)
P["RC180"] = np.where(P.m_rebounds >= 6, (P.rebounds <= 1.8 * P.m_rebounds).astype(float), np.nan)
print("== 2. NCAAB rotation players:", len(P), "player-games;", P.groupby("season").size().to_dict(), "==")
P["o3"] = P.groupby("season").t_opp.transform(lambda x: pd.qcut(x, 3, labels=False))
tab = P.groupby("o3")[["F50", "F35", "C180", "RF40", "RC180"]].mean().round(4)
print("raw hit rate by opponent tempo third (0 = slowest opponent):"); print(tab.to_string())
print("mean implied team total vs own norm by third:", P.groupby("o3").itt_rel.mean().round(2).to_dict())
RES["player_raw"] = json.loads(tab.reset_index().to_json(orient="records"))
PL = {}
for leg in ("F50", "F35", "C180", "RF40", "RC180"):
    d = P[P[leg].notna()]
    out = []
    for ts in (2025, 2026, 2027):
        tr = d[d.season < ts]; te = d[d.season == ts]
        base = ["itt_rel", "m_minutes"]
        mu = tr[base + ["t_opp", "pace_own", "sx"]].mean(); sd = tr[base + ["t_opp", "pace_own", "sx"]].std()
        z = lambda x, cols: ((x[cols] - mu[cols]) / sd[cols]).values
        p0 = np.full(len(te), tr[leg].mean())
        p1 = pred(z(te, base), logit_fit(z(tr, base), tr[leg].values))
        rec = {"day": te.game_day.values, "season": ts, "y": te[leg].values, "p0": p0, "p1": p1}
        for x in ("t_opp", "pace_own", "sx"):
            bb = logit_fit(z(tr, base + [x]), tr[leg].values)
            rec["p_" + x] = pred(z(te, base + [x]), bb); rec["b_" + x] = bb[-1]
            # raw: feature alone, no market baseline
            rec["r_" + x] = pred(z(te, [x]), logit_fit(z(tr, [x]), tr[leg].values))
        out.append(pd.DataFrame(rec))
    o = pd.concat(out)
    row = {"n_test": len(o), "hit": round(o.y.mean(), 4), "brier_pooled": round(((o.p0 - o.y) ** 2).mean(), 5),
           "brier_market_base": round(((o.p1 - o.y) ** 2).mean(), 5)}
    for x in ("t_opp", "pace_own", "sx"):
        a = cl_mean_z(((o["r_" + x] - o.y) ** 2 - (o.p0 - o.y) ** 2).values, o.day.values)
        c = cl_mean_z(((o["p_" + x] - o.y) ** 2 - (o.p1 - o.y) ** 2).values, o.day.values)
        row[x] = {"raw_vs_pooled_e5": round(1e5 * a[0], 1), "raw_z": round(a[1], 2), "added_to_market_e5": round(1e5 * c[0], 1),
                  "added_z": round(c[1], 2), "coef_by_fold": [round(float(v), 3) for v in o.groupby("season")["b_" + x].first()]}
    PL[leg] = row
    print(leg, json.dumps(row))
RES["player_wf"] = PL
# top-class check: legs the market-baseline model puts at 90%+, by opponent tempo third (walk-forward predictions)
d = P.copy(); res = []
for ts in (2025, 2026, 2027):
    tr = d[d.season < ts]; te = d[d.season == ts].copy()
    mu = tr[["itt_rel", "m_minutes"]].mean(); sd = tr[["itt_rel", "m_minutes"]].std()
    te["p35"] = pred(((te[["itt_rel", "m_minutes"]] - mu) / sd).values, logit_fit(((tr[["itt_rel", "m_minutes"]] - mu) / sd).values, tr.F35.values))
    res.append(te)
te = pd.concat(res); hi = te[te.p35 >= 0.90]
t2 = hi.groupby("o3").agg(n=("F35", "size"), pred=("p35", "mean"), hit=("F35", "mean")).round(4)
print("points floor (35% of own mean) where the market-baseline model says 90%+, by opponent tempo third:"); print(t2.to_string())
RES["player_top"] = json.loads(t2.reset_index().to_json(orient="records"))
json.dump(RES, open(os.path.join(OUT, "res928b.json"), "w"), indent=1)
