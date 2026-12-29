#!/usr/bin/env python3
"""Explore: apply full-game-line-anchored 1Q/1H models to Kalshi period quotes."""
import glob
import json
import math
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
ET = ZoneInfo("America/New_York")
sys.path.insert(0, f"{ROOT}/research/freebuff_runs/master_audit_work")
import period_loader as PL

# ---------- historical models ----------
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
sig_q = (yq - a_q - b_q * xq).std(ddof=1)
# Q1 game total
gq1 = q1.groupby("game_id", as_index=False)["q1_team"].sum().rename(columns={"q1_team": "q1_game"})
e = espn.merge(gq1, left_on="event_id", right_on="game_id", how="inner").dropna(subset=["total", "q1_game"])
xg, yg = e["total"].astype(float).to_numpy(), e["q1_game"].to_numpy(float)
b_qg, a_qg = np.polyfit(xg, yg, 1)
sig_qg = (yg - a_qg - b_qg * xg).std(ddof=1)

# 1H team model from summary_slim 2025-26
cg = pd.read_parquet(f"{ROOT}/research/freebuff_runs/matchup_rating_work/consensus_games.parquet")
cg = cg[cg["sport"] == "NBA"].copy()
srows = []
for f in glob.glob(f"{ROOT}/data/nba_factors/summary_slim/*.json"):
    d = json.load(open(f))
    date = d.get("date")
    if not date:
        continue
    et = pd.to_datetime(date, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
    cs = d.get("competitors", [])
    if len(cs) != 2:
        continue
    for c in cs:
        vals = []
        for v in (c.get("linescores") or []):
            try:
                vals.append(float(v.get("displayValue")))
            except Exception:
                pass
        if len(vals) >= 2:
            srows.append(dict(et_date=et, gid=d.get("id"), abbr=str(c.get("abbr")).upper(),
                              home=1 if c.get("homeAway") == "home" else 0,
                              h1=sum(vals[:2])))
slim = pd.DataFrame(srows)
slim = slim[(slim["et_date"] >= "2025-10-01") & (slim["et_date"] <= "2026-04-30")]
smap = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
slim["code"] = slim["abbr"].map(lambda x: smap.get(x, x))
pairs = []
for gid, g in slim.groupby("gid"):
    if len(g) != 2:
        continue
    hh = g[g["home"] == 1]; aa = g[g["home"] == 0]
    if len(hh) == 1 and len(aa) == 1:
        pairs.append(dict(gid=gid, et_date=hh.iloc[0]["et_date"], home_code=hh.iloc[0]["code"],
                          away_code=aa.iloc[0]["code"]))
pg = pd.DataFrame(pairs)
m2 = slim.merge(pg.drop(columns=["et_date"]), on="gid", how="inner")
m2 = m2.merge(cg[cg["et_date"] >= "2025-10-01"][["et_date", "home_code", "away_code",
                                                 "close_total", "close_home_spread"]],
              on=["et_date", "home_code", "away_code"], how="left")
m2 = m2[m2["close_total"].notna()].copy()
m2["fg_team_total"] = np.where(m2["code"] == m2["home_code"],
                                (m2["close_total"] - m2["close_home_spread"]) / 2,
                                (m2["close_total"] + m2["close_home_spread"]) / 2)
xh, yh = m2["fg_team_total"].to_numpy(float), m2["h1"].to_numpy(float)
b_h, a_h = np.polyfit(xh, yh, 1)
sig_h = (yh - a_h - b_h * xh).std(ddof=1)
print(f"models: 1H a={a_h:.3f} b={b_h:.3f} sig={sig_h:.3f} n={len(yh)}; "
      f"Q1game a={a_qg:.3f} b={b_qg:.3f} sig={sig_qg:.3f}; Q1team a={a_q:.3f} b={b_q:.3f} sig={sig_q:.3f}")

# ---------- Kalshi panel + join ----------
df = PL.load_period_panel()
df = df[(df["sport"] == "NBA") & (df["et_date"] <= "2026-12-26") &
        (~df["et_date"].isin(["2026-11-28", "2026-11-29"]))].copy()
df["slate_date"] = pd.to_datetime(df["tip_ts"], unit="s", utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
ed = df["teams"] = None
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
print("rows joined full-game lines:", df["close_total"].notna().sum(), "/", len(df))

# restrict to focus markets: 1H TEAMTOTAL and 1Q TOTAL
foc = df[((df["period"] == "1H") & (df["mtype"] == "TEAMTOTAL")) |
         ((df["period"] == "1Q") & (df["mtype"] == "TOTAL"))].copy()
foc = foc[(foc["spread"] <= 0.05) & (foc["close_total"].notna())].copy()
print("focus rows", len(foc), foc.groupby(["period", "mtype"]).size().to_dict())

# implied team full-game total
is_home = foc["team"] == foc["home_code"]
foc["fg_team_total"] = np.where(is_home,
                                (foc["close_total"] - foc["close_home_spread"]) / 2,
                                (foc["close_total"] + foc["close_home_spread"]) / 2)
foc["fg_game_total"] = foc["close_total"]
# model probability of YES (Y > strike)
p_mod = np.full(len(foc), np.nan)
mask_h1 = (foc["period"] == "1H") & (foc["mtype"] == "TEAMTOTAL")
mu = a_h + b_h * foc.loc[mask_h1, "fg_team_total"].to_numpy(float)
r = foc.loc[mask_h1, ["strike"]].to_numpy(float).ravel()
p_mod[mask_h1.to_numpy()] = 1.0 - stats.norm.cdf((r - mu) / sig_h)
mask_q1 = (foc["period"] == "1Q") & (foc["mtype"] == "TOTAL")
mu2 = a_qg + b_qg * foc.loc[mask_q1, "fg_game_total"].to_numpy(float)
r2 = foc.loc[mask_q1, ["strike"]].to_numpy(float).ravel()
p_mod[mask_q1.to_numpy()] = 1.0 - stats.norm.cdf((r2 - mu2) / sig_qg)
foc["p_model"] = p_mod
print("missing p_model", foc["p_model"].isna().sum())

# sides
frames = []
for side, price, y in [("YES", foc["ask"].to_numpy(float), foc["y"].to_numpy(float)),
                       ("NO", 1.0 - foc["bid"].to_numpy(float), 1.0 - foc["y"].to_numpy(float))]:
    t = foc.copy()
    t["side"] = side
    t["price"] = price
    t["side_y"] = y
    if side == "NO":
        t["p_model"] = 1.0 - t["p_model"]
    frames.append(t)
legs = pd.concat(frames, ignore_index=True)
legs["fee"] = np.ceil(0.07 * legs["price"] * (1 - legs["price"]) * 100 - 1e-9) / 100
legs["net"] = legs["side_y"] - legs["price"] - legs["fee"]
legs["cost"] = legs["price"] + legs["fee"]
legs["mkt_edge"] = legs["p_model"] - legs["price"] - legs["fee"]

# folds
FOLDS = [("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
         ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
         ("F3", "2026-12-18", "2026-12-19", "2026-12-26")]
legs["fold"] = ""
for fid, _, ts, te in FOLDS:
    legs.loc[(legs["slate_date"] >= ts) & (legs["slate_date"] <= te), "fold"] = fid
legs["oos"] = legs["fold"] != ""

def stats_cell(g):
    if len(g) == 0:
        return None
    net, cost = g["net"].to_numpy(float), g["cost"].to_numpy(float)
    roi = net.sum() / cost.sum()
    d = g.assign(roi_d=net / cost).groupby("slate_date")["roi_d"].mean()
    t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if len(d) >= 3 and d.std(ddof=1) > 1e-9 else 0.0
    return dict(n=len(g), dates=g["slate_date"].nunique(), mean_price=float(g["price"].mean()),
                hit=float(g["side_y"].mean()), roi=float(roi), date_t=t,
                mean_p_model=float(g["p_model"].mean()), mean_mkt_edge=float(g["mkt_edge"].mean()),
                brier_mkt=float(((g["price"] - g["side_y"]) ** 2).mean()),
                brier_mod=float(((g["p_model"] - g["side_y"]) ** 2).mean()))

legs["band"] = None
for lo, hi, lab in [(0.80, 0.85, "80-85"), (0.85, 0.90, "85-90"), (0.90, 0.95, "90-95"), (0.95, 0.97, "95-97")]:
    legs.loc[(legs["price"] >= lo) & (legs["price"] < hi), "band"] = lab
sub = legs[legs["band"].notna()].copy()
rows = []
for (per, mt, band, side), g in sub.groupby(["period", "mtype", "band", "side"]):
    full = stats_cell(g)
    oos = stats_cell(g[g["oos"]])
    tr = stats_cell(g[~g["oos"]])
    row = dict(market=f"{per}_{mt}", band=band, side=side)
    for k, v in [("full", full), ("train", tr), ("oos", oos)]:
        if v:
            for kk, vv in v.items():
                row[f"{k}_{kk}"] = vv
    rows.append(row)
res = pd.DataFrame(rows)
pd.set_option("display.width", 250)
cols = ["market", "band", "side", "full_n", "full_dates", "full_mean_price", "full_hit", "full_roi", "full_date_t",
        "full_mean_p_model", "full_mean_mkt_edge", "oos_n", "oos_roi", "oos_date_t", "oos_mean_mkt_edge",
        "oos_brier_mkt", "oos_brier_mod"]
print(res[[c for c in cols if c in res.columns]].sort_values(["market", "side", "band"]).to_string(index=False))
# model edge threshold summary
for per, mt in [("1H", "TEAMTOTAL"), ("1Q", "TOTAL")]:
    x = legs[(legs["period"] == per) & (legs["mtype"] == mt) & (legs["side"] == "YES") & (legs["band"] == "85-90")]
    print(f"\n{per} {mt} 85-90 YES: n={len(x)}, mean model edge={(x['mkt_edge'].mean()*100):+.2f}pp, "
          f"p_model-ask={( (x['p_model']-x['price']).mean()*100 ):+.2f}pp")
    if len(x):
        xo = x[x["oos"]]
        print(f"  OOS n={len(xo)}, ROI={xo['net'].sum()/xo['cost'].sum()*100:+.2f}%, "
              f"mean p_model={xo['p_model'].mean():.3f}, mean ask={xo['price'].mean():.3f}, hit={xo['side_y'].mean():.3f}")
        for thr in [-0.02, 0.0, 0.02, 0.04]:
            xf = xo[xo["mkt_edge"] > thr]
            if len(xf):
                print(f"   edge>{thr*100:+.0f}pp: n={len(xf)} ROI={xf['net'].sum()/xf['cost'].sum()*100:+.2f}%")
# check calibration by p_model bins pooled OOS
for per, mt in [("1H", "TEAMTOTAL"), ("1Q", "TOTAL")]:
    x = legs[(legs["period"] == per) & (legs["mtype"] == mt) & (legs["side"] == "YES") & legs["oos"]].copy()
    x["pbin"] = pd.cut(x["p_model"], [0, .5, .7, .8, .85, .9, .95, 1.0])
    g = x.groupby("pbin", observed=True).agg(n=("y", "size"), pmod=("p_model", "mean"),
                                             ask=("price", "mean"), hit=("side_y", "mean"))
    print(f"\ncalibration {per} {mt} OOS YES:")
    print(g.to_string())
