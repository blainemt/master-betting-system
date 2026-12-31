#!/usr/bin/env python3
"""GB200-009 R1 extra red-team checks for new discovery candidates + fs_parlay side fix."""
import json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill1_nhl_band_situations_work")


def cluster_stats(g, cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hit=None, price=None, edge=None, p2=None, games=0)
    edge = float(g["y"].mean())
    grp = g.groupby(cluster)["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan; p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        se = float(math.sqrt((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)))
        p2 = (0.0 if abs(edge) > 0 else 1.0) if se == 0 else float(2 * stats.t.sf(abs(edge / se), df=m - 1))
    return dict(n=n, hits=int(g["hit"].sum()), hit=round(float(g["hit"].mean()), 4),
                price=round(float(g["price"].mean()), 4), edge=round(edge, 4),
                p2=round(p2, 4) if p2 == p2 else None, games=int(g[cluster].nunique()))


d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95)].copy()
d["y"] = d["hit"].astype(float) - d["price"].astype(float)
d["eq"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
disc = d[d.is_holdout == 0].copy().reset_index(drop=True)
start_et = pd.to_datetime(disc["start"], utc=True, errors="coerce").dt.tz_convert(ZoneInfo("America/New_York"))
disc["start_hour"] = start_et.dt.hour
disc["mtype2"] = disc["mtype2"].fillna(disc["mtype"]).astype(str)

out = {}
# price cent table
pc = disc.groupby(disc.price.round(2)).agg(n=("hit", "size"), hit=("hit", "mean"),
                                            price=("price", "mean"), edge=("y", "mean"))
out["price_cent_table"] = {f"{int(round(k*100))}c": {"n": int(v.n), "hit": round(float(v.hit), 4),
                                                 "edge": round(float(v.edge), 4)} for k, v in pc.iterrows()}
# 91c detail
g91 = disc[(disc.price.round(2) == 0.91)]
out["price91"] = {
    "st": cluster_stats(g91),
    "eq_share": round(float(g91.eq.mean()), 4),
    "by_market": {str(k): {"n": int(len(v)), "hit": round(float(v.hit.mean()), 4)}
                  for k, v in g91.groupby("mtype2")},
    "by_side": {str(k): {"n": int(len(v)), "hit": round(float(v.hit.mean()), 4)}
                for k, v in g91.groupby("side")},
    "by_date": {str(k): {"n": int(len(v)), "hit": round(float(v.hit.mean()), 4),
                         "edge": round(float(v.y.mean()), 4)}
                for k, v in g91.groupby("placed_date")},
    "by_tag_top": {str(k): int(v) for k, v in g91["tag"].fillna("nan").value_counts().head(8).items()},
    "n_dates": int(g91.placed_date.nunique()),
    "hit_90_92_other": cluster_stats(disc[(disc.price.round(2) != 0.91)]),
}
# new candidate detail masks
disc["f_band"] = pd.cut(disc["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str)
masks = {
    "ntickets1_band83_86": (disc.n_tickets == 1) & (disc.price >= 0.83) & (disc.price < 0.86),
    "start20_21_away": (disc.start_hour >= 20) & (disc.start_hour <= 21) & (disc.home_away == "away"),
    "weekend_band86_89": (start_et.dt.dayofweek >= 5) & (disc.price >= 0.86) & (disc.price < 0.89),
    "ntickets2_3_model90_95": (disc.n_tickets >= 2) & (disc.n_tickets <= 3) & (disc.cal_p.fillna(disc.model_p) >= 0.90) & (disc.cal_p.fillna(disc.model_p) < 0.95),
    "price91_no": (disc.price.round(2) == 0.91) & (disc.side == "no"),
    "price91_pts_no": (disc.price.round(2) == 0.91) & (disc.side == "no") & (disc.mtype2 == "prop_pts"),
}
out["new_candidates"] = {}
for nm, m in masks.items():
    g = disc[m]
    vc = g.placed_date.value_counts()
    loo = [float(g[g.placed_date != dt].y.mean()) for dt in vc.index if len(g[g.placed_date != dt]) >= 10]
    out["new_candidates"][nm] = {
        "st": cluster_stats(g), "eq_share": round(float(g.eq.mean()), 4),
        "by_market": {str(k): int(v) for k, v in g.mtype2.value_counts().items()},
        "n_dates": int(g.placed_date.nunique()),
        "top_date": str(vc.index[0]) if len(vc) else None,
        "top_date_share": round(float(vc.iloc[0] / len(g)), 4) if len(g) else None,
        "by_date_top": {str(k): {"n": int(v), "edge": round(float(g[g.placed_date == k].y.mean()), 4)}
                        for k, v in vc.head(6).items()},
        "loo_date_edge_min": round(min(loo), 4) if loo else None,
        "loo_date_edge_max": round(max(loo), 4) if loo else None,
        "no_eq": cluster_stats(g[~g.eq]),
    }
# Kalshi ask-cent table
k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kk = k[k.sport == "NHL"].copy()
kk["hit"] = kk.outcome_hit.astype(float)
kk["price"] = kk["ask"].astype(float)
kk["y"] = kk.hit - kk.price
askt = kk.groupby(kk["ask"].round(2)).agg(n=("hit", "size"), hit=("hit", "mean"), edge=("y", "mean"))
out["kalshi_ask_table"] = {f"{int(round(kv*100))}c": {"n": int(v.n), "hit": round(float(v.hit), 4),
                                                   "edge": round(float(v.edge), 4)}
                         for kv, v in askt.iterrows()}
# fs_parlay side fix
fs = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet",
                     columns=["sport", "season", "gid", "market", "side", "ask", "fair", "hit"])
fs = fs[fs.sport.astype(str).str.upper() == "NHL"].copy()
fs = fs[(fs.ask >= 0.80) & (fs.ask < 0.95) & (fs.fair < fs.ask)].copy()
fs["price"] = fs["ask"].astype(float)
fs["y"] = fs.hit.astype(float) - fs.price
frt = {"n": int(len(fs)), "baseline": cluster_stats(fs, cluster="gid")}
for lab, m in {
    "points_no": (fs.market == "player_points") & (fs.side == "NO"),
    "points_yes": (fs.market == "player_points") & (fs.side == "YES"),
    "sog_no": (fs.market == "player_shots_on_goal") & (fs.side == "NO"),
    "season_2023_24": fs.season == "2023-24",
    "season_2024_25_plus": fs.season != "2023-24",
}.items():
    frt[lab] = cluster_stats(fs[m], cluster="gid")
out["fs_parlay_fixed"] = frt
(WORK / "extra_checks.json").write_text(json.dumps(out, indent=1, default=str))
print("extra checks written")
print("price cent table:", {k: (v["n"], v["hit"]) for k, v in out["price_cent_table"].items()})
print("kalshi ask table:", {k: (v["n"], v["hit"]) for k, v in out["kalshi_ask_table"].items()})
print("fs fixed:", out["fs_parlay_fixed"])
