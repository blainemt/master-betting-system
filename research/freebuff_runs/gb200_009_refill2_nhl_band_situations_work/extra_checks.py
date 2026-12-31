#!/usr/bin/env python3
"""GB200-009 R2 extra pre-specified checks: prop-threshold corroboration + supporting detail."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill2_nhl_band_situations_work")


def cluster_stats(g, cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, p2=np.nan, games=0)
    edge = float(g["y"].mean())
    grp = g.groupby(cluster)["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        se = math.sqrt(max((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2), 1e-18))
        p2 = (0.0 if abs(edge) > 0 else 1.0) if se == 0 else float(2 * stats.t.sf(abs(edge / se), df=m - 1))
    return dict(n=n, hit=round(float(g["hit"].mean()), 4), price=round(float(g["price"].mean()), 4),
                edge=round(edge, 4), p2=round(p2, 4) if p2 == p2 else np.nan, games=int(g[cluster].nunique()))


out = {}

# --- real legs: PTS3 detail (discovery only) ---
d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95) & (d.is_holdout == 0)].copy()
d["y"] = d["hit"].astype(float) - d["price"].astype(float)
d["suffix"] = d["market_ticker"].str.rsplit("-", n=1).str[-1]
d["mp"] = d["cal_p"].fillna(d["model_p"])
pts3 = d[(d.series == "KXNHLPTS") & (d.suffix == "3")]
rt3 = {"all": cluster_stats(pts3), "excl_91c": cluster_stats(pts3[pts3.price.round(2) != 0.91]),
       "at_91c": cluster_stats(pts3[pts3.price.round(2) == 0.91]),
       "price_band_mix": pd.cut(pts3.price, [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str).value_counts().to_dict(),
       "date_mix": {str(k): int(v) for k, v in pts3.placed_date.value_counts().sort_index().items()},
       "model_coverage": int(pts3.mp.notna().sum()),
       "teams_top": pts3.subject_team.value_counts().head(5).to_dict()}
out["real_pts3_detail"] = rt3

# --- Kalshi 85-95: threshold 2 vs 3 (independent-ish supporting universe) ---
k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kk = k[(k.sport == "NHL") & (k.stat_family == "NHL Points")].copy()
kk["hit"] = kk.outcome_hit.astype(float)
kk["price"] = kk["ask"].astype(float)
kk["y"] = kk.hit - kk.price
kk["thr"] = kk.kalshi_ticker.str.rsplit("-", n=1).str[-1]
kk["tick"] = kk.price.round(2).map(lambda v: f"{int(round(v*100))}c")
out["kalshi_points_by_thr"] = {
    "thr2": cluster_stats(kk[kk.thr == "2"], cluster="game"),
    "thr3": cluster_stats(kk[kk.thr == "3"], cluster="game"),
    "thr1": cluster_stats(kk[kk.thr == "1"], cluster="game"),
}
out["kalshi_points_thr3_by_tick"] = {
    t: cluster_stats(kk[(kk.thr == "3") & (kk.tick == t)], cluster="game") for t in sorted(kk.tick.unique())
}
out["kalshi_points_thr2_by_tick"] = {
    t: cluster_stats(kk[(kk.thr == "2") & (kk.tick == t)], cluster="game") for t in sorted(kk.tick.unique())
}
out["kalshi_points_89c"] = cluster_stats(kk[kk.tick == "89c"], cluster="game")
out["kalshi_points_89c_thr2"] = cluster_stats(kk[(kk.tick == "89c") & (kk.thr == "2")], cluster="game")
out["kalshi_points_89c_thr3"] = cluster_stats(kk[(kk.tick == "89c") & (kk.thr == "3")], cluster="game")
out["kalshi_points_thr3_by_month"] = {
    m: cluster_stats(kk[(kk.thr == "3") & (kk.date.str[:7] == m)], cluster="game") for m in sorted(kk.date.str[:7].unique())
}

# --- role probe: 3+ bar detail ---
rows_j = []
with open(BASE / "inputs/real_legs_preholdout.jsonl") as f:
    for line in f:
        r = json.loads(line)
        if r.get("sport") == "nhl":
            rows_j.append(r)
rp = pd.DataFrame(rows_j)
rp["hit"] = rp.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
rp = rp[(rp.ask >= 0.80) & (rp.ask < 0.95) & rp.hit.notna()].sort_values("placed").drop_duplicates("ticker").copy()
rp["y"] = rp.hit - rp.ask
rp["price"] = rp["ask"]
rp["game"] = rp.event_id.astype(str)
miss = rp.event_id.isna()
rp.loc[miss, "game"] = "T:" + rp.loc[miss, "ticker"].str.split("-").str[1]
rp["bar"] = np.where(rp.market.isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"]) & rp.thr.notna(),
                     np.where(rp.thr <= 1, "1+", np.where(rp.thr <= 2, "2+", "3+")), "game")
out["role_bar"] = {b: cluster_stats(rp[rp.bar == b], cluster="game") for b in sorted(rp.bar.unique())}
out["role_pts3"] = cluster_stats(rp[(rp.market == "KXNHLPTS") & (rp.bar == "3+")], cluster="game")

(WORK / "extra_checks.json").write_text(json.dumps(out, indent=1, default=str))
print("extra checks written")
for kk_, v in out.items():
    if isinstance(v, dict) and "n" in v:
        print(kk_, v)
    elif isinstance(v, dict) and "all" in v:
        print(kk_, "all", v["all"])
print("kalshi_points_by_thr", out["kalshi_points_by_thr"])
print("role_bar", out["role_bar"])
print("kalshi thr3 by tick", {t: (v["n"], v["edge"], v["p2"]) for t, v in out["kalshi_points_thr3_by_tick"].items() if v["n"] > 0})
print("kalshi thr2 by tick", {t: (v["n"], v["edge"], v["p2"]) for t, v in out["kalshi_points_thr2_by_tick"].items() if v["n"] > 0})
print("kalshi thr3 by month", out["kalshi_points_thr3_by_month"])
