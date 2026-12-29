#!/usr/bin/env python3
"""Explore extra: empirical residual CDF model, near-miss strike ladders,
exact inverse pairs, prior-style date-cluster t."""
import glob, json, math, sys
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
ET = ZoneInfo("America/New_York")
sys.path.insert(0, f"{ROOT}/research/freebuff_runs/master_audit_work")
import period_loader as PL

def kalshi_fee(p):
    p = np.asarray(p, float)
    return np.ceil(np.round(0.07 * p * (1 - p) * 100, 6) - 1e-9) / 100.0

# --- historical models ---
pq = pd.read_pickle(f"{ROOT}/data/nba_1q/player_q1.pkl")
q1 = (pq[pq["valid_game"]].groupby(["game_id", "team"], as_index=False)["points"].sum()
      .rename(columns={"points": "q1_team"}))
q1["game_id"] = q1["game_id"].astype(str)
espn = pd.read_csv(f"{ROOT}/research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
espn["event_id"] = espn["event_id"].astype(str)
rows = []
for r in espn.itertuples(index=False):
    hs, tot = float(r.home_spread), float(r.total)
    rows.append((r.season, r.event_id, r.home_team, (tot - hs) / 2.0))
    rows.append((r.season, r.event_id, r.away_team, (tot + hs) / 2.0))
fg = pd.DataFrame(rows, columns=["season", "event_id", "team", "fg_team_total"])
m = q1.merge(fg, left_on=["game_id", "team"], right_on=["event_id", "team"], how="inner").dropna()
xq, yq = m["fg_team_total"].to_numpy(float), m["q1_team"].to_numpy(float)
b_q, a_q = np.polyfit(xq, yq, 1)
res_q = yq - a_q - b_q * xq
sig_q = res_q.std(ddof=1)
# Q1 game
gq1 = q1.groupby("game_id", as_index=False)["q1_team"].sum().rename(columns={"q1_team": "q1_game"})
e = espn.merge(gq1, left_on="event_id", right_on="game_id", how="inner").dropna(subset=["total", "q1_game"])
xg, yg = e["total"].astype(float).to_numpy(), e["q1_game"].to_numpy(float)
b_qg, a_qg = np.polyfit(xg, yg, 1)
res_qg = yg - a_qg - b_qg * xg
sig_qg = res_qg.std(ddof=1)

# 1H model from slim 2025-26
cg = pd.read_parquet(f"{ROOT}/research/freebuff_runs/matchup_rating_work/consensus_games.parquet")
cg = cg[cg["sport"] == "NBA"].copy()
srows = []
for f in glob.glob(f"{ROOT}/data/nba_factors/summary_slim/*.json"):
    d = json.load(open(f))
    date = d.get("date")
    if not date: continue
    et = pd.to_datetime(date, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
    cs = d.get("competitors", [])
    if len(cs) != 2: continue
    for c in cs:
        vals = []
        for v in (c.get("linescores") or []):
            try: vals.append(float(v.get("displayValue")))
            except Exception: pass
        if len(vals) >= 2:
            srows.append(dict(et_date=et, gid=d.get("id"), abbr=str(c.get("abbr")).upper(),
                              home=1 if c.get("homeAway") == "home" else 0, h1=sum(vals[:2])))
slim = pd.DataFrame(srows)
slim = slim[(slim["et_date"] >= "2025-10-01") & (slim["et_date"] <= "2026-04-30")]
smap = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
slim["code"] = slim["abbr"].map(lambda x: smap.get(x, x))
pairs = []
for gid, g in slim.groupby("gid"):
    if len(g) != 2: continue
    hh = g[g["home"] == 1]; aa = g[g["home"] == 0]
    if len(hh) == 1 and len(aa) == 1:
        pairs.append(dict(gid=gid, et_date=hh.iloc[0]["et_date"], home_code=hh.iloc[0]["code"], away_code=aa.iloc[0]["code"]))
pg = pd.DataFrame(pairs)
m2 = slim.merge(pg.drop(columns=["et_date"]), on="gid", how="inner")
m2 = m2.merge(cg[cg["et_date"] >= "2025-10-01"][["et_date", "home_code", "away_code", "close_total", "close_home_spread"]],
              on=["et_date", "home_code", "away_code"], how="left")
m2 = m2[m2["close_total"].notna()].copy()
m2["fg"] = np.where(m2["code"] == m2["home_code"],
                    (m2["close_total"] - m2["close_home_spread"]) / 2,
                    (m2["close_total"] + m2["close_home_spread"]) / 2)
xh, yh = m2["fg"].to_numpy(float), m2["h1"].to_numpy(float)
b_h, a_h = np.polyfit(xh, yh, 1)
res_h = yh - a_h - b_h * xh
sig_h = res_h.std(ddof=1)
print(f"models 1H a={a_h:.3f} b={b_h:.3f} sig={sig_h:.3f} n={len(yh)}; Q1g a={a_qg:.3f} b={b_qg:.3f} sig={sig_qg:.3f}; Q1t a={a_q:.3f} b={b_q:.3f} sig={sig_q:.3f}")

# empirical residual CDF (smoothed with linear interpolation) & Student-t fit
emp_h = np.sort(res_h)
emp_qg = np.sort(res_qg)
def emp_sf(z, res):
    # P(res > z) empirical
    return float((res > z).mean())
def emp_sf_interp(z, res, n_grid=2001):
    qs = np.quantile(res, np.linspace(0, 1, n_grid))
    # P(res > z) = 1 - F(z)
    F = np.searchsorted(qs, z, side="right") / (n_grid - 1)
    # smooth via interpolation over sorted grid
    grid = np.linspace(res.min() - 5, res.max() + 5, n_grid)
    grid = np.quantile(res, np.linspace(0.001, 0.999, 999))
    Fv = np.searchsorted(np.sort(res), grid, side="right") / len(res)
    Fv = np.maximum.accumulate(Fv)
    fz = np.interp(z, grid, Fv, left=0.0, right=1.0)
    return float(1.0 - fz)

# --- Kalshi panel ---
df = PL.load_period_panel()
df = df[(df["sport"] == "NBA") & (df["et_date"] <= "2026-12-26") &
        (~df["et_date"].isin(["2026-11-28", "2026-11-29"]))].copy()
df["slate_date"] = pd.to_datetime(df["tip_ts"], unit="s", utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
ev_teams = (df[df["team"].notna() & (df["team"] != "TIE")].groupby("game_key")["team"]
            .apply(lambda s: tuple(sorted(set(s)))).to_dict())
gm = df[["game_key", "slate_date"]].drop_duplicates("game_key").copy()
gm["pair"] = gm["game_key"].map(ev_teams)
cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
cgw = cg[(cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= "2026-12-26")].copy()
gm = gm.merge(cgw[["et_date", "pair", "home_code", "away_code", "close_total", "close_home_spread",
                    "open_total", "open_home_spread"]], left_on=["slate_date", "pair"],
              right_on=["et_date", "pair"], how="left")
df = df.merge(gm.drop(columns=["et_date", "pair", "slate_date"]), on="game_key", how="left")
foc = df[((df["period"] == "1H") & (df["mtype"] == "TEAMTOTAL")) |
         ((df["period"] == "1Q") & (df["mtype"] == "TOTAL"))].copy()
foc = foc[(foc["spread"] <= 0.05) & (foc["close_total"].notna())].copy()
is_home = foc["team"] == foc["home_code"]
foc["fg_tt"] = np.where(is_home, (foc["close_total"] - foc["close_home_spread"]) / 2,
                        (foc["close_total"] + foc["close_home_spread"]) / 2)
foc["fg_open_tt"] = np.where(is_home, (foc["open_total"] - foc["open_home_spread"]) / 2,
                             (foc["open_total"] + foc["open_home_spread"]) / 2)
p_norm = np.full(len(foc), np.nan)
p_emp = np.full(len(foc), np.nan)
mh = ((foc["period"] == "1H") & (foc["mtype"] == "TEAMTOTAL")).to_numpy()
mu_h = a_h + b_h * foc.loc[mh, "fg_tt"].to_numpy(float)
z_h = (foc.loc[mh, "strike"].to_numpy(float) - mu_h) / sig_h
p_norm[mh] = 1 - stats.norm.cdf(z_h)
# empirical: residual r distribution -> P(Y>K) = P(r > K-mu)
resid_thresh = foc.loc[mh, "strike"].to_numpy(float) - mu_h
p_emp[mh] = [emp_sf_interp(x, res_h) for x in resid_thresh]
mq = ((foc["period"] == "1Q") & (foc["mtype"] == "TOTAL")).to_numpy()
mu_q = a_qg + b_qg * foc.loc[mq, "close_total"].to_numpy(float)
z_q = (foc.loc[mq, "strike"].to_numpy(float) - mu_q) / sig_qg
p_norm[mq] = 1 - stats.norm.cdf(z_q)
p_emp[mq] = [emp_sf_interp(x, res_qg) for x in (foc.loc[mq, "strike"].to_numpy(float) - mu_q)]
foc["p_norm"] = p_norm
foc["p_emp"] = p_emp

# fold
FOLDS = [("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
         ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
         ("F3", "2026-12-18", "2026-12-19", "2026-12-26")]
foc["fold"] = ""
for fid, _, ts, te in FOLDS:
    foc.loc[(foc["slate_date"] >= ts) & (foc["slate_date"] <= te), "fold"] = fid
foc["oos"] = foc["fold"] != ""

# sides + exact inverse
frames = []
for side, price, y, pinv, yinv in [
    ("YES", foc["ask"].to_numpy(float), foc["y"].to_numpy(float),
     1.0 - foc["bid"].to_numpy(float), 1.0 - foc["y"].to_numpy(float)),
    ("NO", 1.0 - foc["bid"].to_numpy(float), 1.0 - foc["y"].to_numpy(float),
     foc["ask"].to_numpy(float), foc["y"].to_numpy(float)),
]:
    t = foc.copy()
    t["side"] = side; t["price"] = price; t["side_y"] = y
    t["inv_price"] = pinv; t["inv_y"] = yinv
    if side == "NO":
        t["p_norm"] = 1.0 - t["p_norm"]; t["p_emp"] = 1.0 - t["p_emp"]
    frames.append(t)
legs = pd.concat(frames, ignore_index=True)
legs["fee"] = kalshi_fee(legs["price"])
legs["inv_fee"] = kalshi_fee(legs["inv_price"])
legs["net"] = legs["side_y"] - legs["price"] - legs["fee"]
legs["cost"] = legs["price"] + legs["fee"]
legs["inv_net"] = legs["inv_y"] - legs["inv_price"] - legs["inv_fee"]
legs["inv_cost"] = legs["inv_price"] + legs["inv_fee"]
legs["edge_norm"] = legs["p_norm"] - legs["price"] - legs["fee"]
legs["edge_emp"] = legs["p_emp"] - legs["price"] - legs["fee"]

def cluster_metrics(g, B=0):
    if len(g) == 0:
        return None
    net, cost = g["net"].to_numpy(float), g["cost"].to_numpy(float)
    roi = net.sum() / cost.sum()
    d = g.groupby("slate_date").agg(net=("net", "sum"), cost=("cost", "sum"))
    droi = (d["net"] / d["cost"]).to_numpy(float)
    D = len(droi)
    dt = float(droi.mean() / (droi.std(ddof=1) / math.sqrt(D))) if D >= 3 and droi.std(ddof=1) > 1e-12 else 0.0
    p = float(stats.t.sf(dt, df=D - 1)) if D >= 3 else 1.0
    gd = g.groupby("game_key").agg(net=("net", "sum"), cost=("cost", "sum"))
    groi = (gd["net"] / gd["cost"]).to_numpy(float)
    gt = float(groi.mean() / (groi.std(ddof=1) / math.sqrt(len(groi)))) if len(groi) >= 3 and groi.std(ddof=1) > 1e-12 else 0.0
    return dict(n=len(g), dates=D, games=g["game_key"].nunique(), mean_price=float(g["price"].mean()),
                hit=float(g["side_y"].mean()), roi=float(roi), date_t=dt, date_p=p, game_t=gt,
                mean_p_norm=float(g["p_norm"].mean()), mean_p_emp=float(g["p_emp"].mean()),
                mean_edge_norm=float(g["edge_norm"].mean()), mean_edge_emp=float(g["edge_emp"].mean()),
                brier_norm=float(((g["p_norm"] - g["side_y"]) ** 2).mean()),
                brier_emp=float(((g["p_emp"] - g["side_y"]) ** 2).mean()),
                brier_mkt=float(((g["price"] - g["side_y"]) ** 2).mean()))

def bh(pvals):
    p = np.asarray(pvals, float); n = len(p)
    if n == 0: return np.array([])
    o = np.argsort(p); q = np.empty(n); run = 1.0
    for i in range(n - 1, -1, -1):
        run = min(run, p[o[i]] * n / (i + 1)); q[o[i]] = min(1.0, run)
    return q

legs["band"] = None
for lo, hi, lab in [(0.80, 0.85, "80-85"), (0.85, 0.90, "85-90"), (0.90, 0.95, "90-95"), (0.95, 0.97, "95-97")]:
    legs.loc[(legs["price"] >= lo) & (legs["price"] < hi), "band"] = lab
sub = legs[legs["band"].notna()].copy()
rows = []
for (per, mt, band, side), g in sub.groupby(["period", "mtype", "band", "side"]):
    full = cluster_metrics(g); oos = cluster_metrics(g[g["oos"]]); tr = cluster_metrics(g[~g["oos"]])
    row = dict(market=f"{per}_{mt}", band=band, side=side)
    for k, v in [("full", full), ("train", tr), ("oos", oos)]:
        if v:
            for kk, vv in v.items(): row[f"{k}_{kk}"] = vv
    # inverse
    invm = cluster_metrics(g.assign(price=g["inv_price"], side_y=g["inv_y"], net=g["inv_net"], cost=g["inv_cost"]), 0)
    if invm:
        row["inv_full_roi"] = invm["roi"]; row["inv_full_price"] = invm["mean_price"]
        oo = g[g["oos"]]
        if len(oo):
            im = cluster_metrics(oo.assign(price=oo["inv_price"], side_y=oo["inv_y"], net=oo["inv_net"], cost=oo["inv_cost"]), 0)
            row["inv_oos_roi"] = im["roi"]
    # paired diff oos
    oo = g[g["oos"]]
    if len(oo):
        diff = oo["net"].to_numpy() / oo["cost"].to_numpy() - oo["inv_net"].to_numpy() / oo["inv_cost"].to_numpy()
        dd = pd.DataFrame({"date": oo["slate_date"].to_numpy(), "d": diff}).groupby("date")["d"].mean()
        row["paired_oos_diff"] = float(diff.mean())
        row["paired_t"] = float(dd.mean() / (dd.std(ddof=1) / math.sqrt(len(dd)))) if len(dd) >= 3 and dd.std(ddof=1) > 1e-12 else 0.0
        row["paired_p"] = float(stats.t.sf(row["paired_t"], df=max(len(dd) - 1, 1))) if len(dd) >= 3 else 1.0
    rows.append(row)
res = pd.DataFrame(rows)
res["bh_oos_p"] = bh(res["oos_date_p"].fillna(1.0))
pd.set_option("display.width", 300)
cols = ["market", "band", "side", "full_n", "full_dates", "full_mean_price", "full_hit", "full_roi", "full_date_t",
        "full_mean_p_norm", "full_mean_p_emp", "full_mean_edge_norm", "full_mean_edge_emp",
        "oos_n", "oos_roi", "oos_date_t", "oos_date_p", "bh_oos_p", "inv_oos_roi", "paired_oos_diff", "paired_t"]
print(res[[c for c in cols if c in res.columns]].sort_values(["market", "side", "band"]).to_string(index=False))
# model edge threshold on OOS target cells
for per, mt in [("1H", "TEAMTOTAL"), ("1Q", "TOTAL")]:
    x = legs[(legs["period"] == per) & (legs["mtype"] == mt) & (legs["side"] == "YES") & (legs["band"] == "85-90")]
    print(f"\n{per} {mt} 85-90 YES: n={len(x)} full ROI={x['net'].sum()/x['cost'].sum()*100:+.2f}% "
          f"edge_norm={(x['edge_norm'].mean()*100):+.2f}pp edge_emp={(x['edge_emp'].mean()*100):+.2f}pp "
          f"p_norm={x['p_norm'].mean():.3f} p_emp={x['p_emp'].mean():.3f} hit={x['side_y'].mean():.3f}")
    xo = x[x["oos"]]
    for col in ["edge_norm", "edge_emp"]:
        for thr in [0.0, 0.02]:
            xf = xo[xo[col] > thr]
            if len(xf):
                print(f"  OOS {col}>{thr*100:+.0f}pp n={len(xf)} ROI={xf['net'].sum()/xf['cost'].sum()*100:+.2f}% "
                      f"t={cluster_metrics(xf)['date_t']:.2f}")
# near-miss adjacent-strike ladder around 85-90 legs
print('\n--- adjacent strike ladders around 85-90 target ---')
foc["mid"] = (foc["bid"] + foc["ask"]) / 2
# for 1H TEAMTOTAL group by game_key+team; for 1Q TOTAL group by game_key
key_cols = np.where((foc["period"] == "1H") & (foc["mtype"] == "TEAMTOTAL"), foc["game_key"] + "|" + foc["team"].fillna(""), foc["game_key"])
foc["ladder_key"] = key_cols
foc["ladder_step"] = foc.groupby("ladder_key")["strike"].rank(method="dense")
tgt = foc[((foc["period"] == "1H") & (foc["mtype"] == "TEAMTOTAL") & (foc["ask"] >= 0.85) & (foc["ask"] < 0.90)) |
          ((foc["period"] == "1Q") & (foc["mtype"] == "TOTAL") & (foc["ask"] >= 0.85) & (foc["ask"] < 0.90))].copy()
print('target legs', len(tgt))
adj_rows = []
for r in tgt.itertuples(index=False):
    sib = foc[(foc["ladder_key"] == r.ladder_key) & (foc["strike"].isin([r.strike - 2, r.strike + 2]))]
    for s in sib.itertuples(index=False):
        adj_rows.append(dict(period=r.period, mtype=r.mtype, direction="lower_strike" if s.strike < r.strike else "higher_strike",
                             price=s.ask, y=s.y, bid=s.bid, slate_date=s.slate_date, game_key=s.game_key,
                             p_norm=s.p_norm, p_emp=s.p_emp))
adj = pd.DataFrame(adj_rows)
print('adj rows', len(adj), adj.groupby(["period", "direction"]).size().to_dict())
if len(adj):
    adj["fee"] = kalshi_fee(adj["price"]); adj["net"] = adj["y"] - adj["price"] - adj["fee"]; adj["cost"] = adj["price"] + adj["fee"]
    for (per, di), g in adj.groupby(["period", "direction"]):
        print(per, di, 'n', len(g), 'mean ask', round(g['price'].mean(), 3), 'hit', round(g['y'].mean(), 3),
              'roi', round(g['net'].sum()/g['cost'].sum()*100, 2), 'high_price_subset n',
              len(g[(g['price'] >= 0.80) & (g['price'] < 0.95)]))
