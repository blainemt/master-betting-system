import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

INP = Path(os.environ["AGENT37_INPUT_DIR"])
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
B = 5000

k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
u1 = k[k.sport == "NBA"].copy()
u1["ask_r"] = np.round(u1["ask"].astype(float), 2)
u1["date"] = pd.to_datetime(u1["date"]).dt.date
u1["hit"] = u1["outcome_hit"].astype(int)

r = pd.read_parquet(INP / "real_distinct_legs.parquet")
r = r[r.sport == "nba"].copy()
r["price_r"] = np.round(r["price"].astype(float), 2)
r["date"] = pd.to_datetime(r["placed_date"]).dt.date
band = (r["price_r"] >= 0.80 - 1e-9) & (r["price_r"] <= 0.95 + 1e-9)
d = r[(r["is_holdout"] == 0) & band].copy()
h = r[(r["is_holdout"] == 1) & band].copy()


def wilson(hits, n, z=1.96):
    if n <= 0:
        return None
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - hw), min(1.0, c + hw)]


def cell(df, mask):
    s = df[mask]
    n = len(s)
    if n == 0:
        return dict(n=0)
    hits = int(s["hit"].sum())
    return dict(n=n, hits=hits, hit=hits / n, price=float(s["price_r"].mean()),
                edge=hits / n - float(s["price_r"].mean()),
                games=int(s["game_key"].nunique()), dates=int(s["date"].nunique()),
                wilson95=wilson(hits, n))


def boot_p(df, mask, col, seed, stat="acc"):
    rng = np.random.default_rng(seed)
    s = df[mask]
    if len(s) == 0:
        return None
    cl = s[col].dropna().unique()
    cidx = {c: i for i, c in enumerate(cl)}
    G = len(cl)
    rc = s[col].map(cidx).values
    n_c = np.bincount(rc, minlength=G).astype(float)
    h_c = np.bincount(rc, weights=s["hit"].values.astype(float), minlength=G)
    p_c = np.bincount(rc, weights=s["price_r"].values.astype(float), minlength=G)
    counts = rng.multinomial(G, np.full(G, 1.0 / G), size=B).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        hb = (counts @ h_c) / (counts @ n_c)
        pb = (counts @ p_c) / (counts @ n_c)
        eb = hb - pb
    ok = np.isfinite(hb) & np.isfinite(pb)
    hb, eb = hb[ok], eb[ok]
    if stat == "acc":
        return float(((hb <= 0.90).sum() + 1) / (len(hb) + 1))
    return float(((eb <= 0).sum() + 1) / (len(eb) + 1))


def folds(df, n_folds=4):
    dates = sorted(df["date"].unique())
    counts = df.groupby("date").size().reindex(dates).fillna(0).values
    cum = np.cumsum(counts)
    targets = np.linspace(0, cum[-1], n_folds + 1)[1:-1]
    mids = cum - counts / 2.0
    fm = {dt: min(int(np.searchsorted(targets, m, side="right")), n_folds - 1) for dt, m in zip(dates, mids)}
    return df["date"].map(fm).astype(int)


d["fold"] = folds(d)
m = d["mtype"].eq("prop_reb") & (d["price_r"] >= 0.90 - 1e-9) & (d["price_r"] < 0.93 - 1e-9)
hm = h["mtype"].eq("prop_reb") & (h["price_r"] >= 0.90 - 1e-9) & (h["price_r"] < 0.93 - 1e-9)

res = dict(frozen_rule="U2 prop_reb price 0.90-0.93 (ACC>=90%)",
           discovery=cell(d, m), holdout=cell(h, hm),
           p_acc_game_seed777=boot_p(d, m.values, "game_key", 777),
           p_acc_date_seed778=boot_p(d, m.values, "date", 778),
           p_edge_game_seed777=boot_p(d, m.values, "game_key", 777, "edge"),
           p_edge_date_seed778=boot_p(d, m.values, "date", 778, "edge"),
           folds={})
for f in range(4):
    res["folds"][str(f)] = cell(d, m & d["fold"].eq(f))

sub = d[m].copy()
dedup_first = sub.sort_values("ticket").drop_duplicates(subset=["game_key", "date"])
dedup_last = sub.sort_values("ticket", ascending=False).drop_duplicates(subset=["game_key", "date"])
dedup_rand = sub.sample(frac=1.0, random_state=42).drop_duplicates(subset=["game_key", "date"])
cl_mean = sub.groupby(["game_key", "date"]).agg(hit=("hit", "mean"), price=("price_r", "mean"))
res["dedup_first_by_ticket"] = dict(n=len(dedup_first), hit=float(dedup_first["hit"].mean()),
                                   price=float(dedup_first["price_r"].mean()))
res["dedup_last_by_ticket"] = dict(n=len(dedup_last), hit=float(dedup_last["hit"].mean()),
                                  price=float(dedup_last["price_r"].mean()))
res["dedup_random_seed42"] = dict(n=len(dedup_rand), hit=float(dedup_rand["hit"].mean()),
                                 price=float(dedup_rand["price_r"].mean()))
res["cluster_equal_weight_game_date"] = dict(n=len(cl_mean), hit=float(cl_mean["hit"].mean()),
                                            price=float(cl_mean["price"].mean()),
                                            edge=float(cl_mean["hit"].mean() - cl_mean["price"].mean()))

res["u1_reb_ask_bands"] = {}
u1_reb = u1[u1.stat_family == "REB"]
for lo, hi in [(0.85, 0.90), (0.90, 0.93), (0.93, 0.951)]:
    sm = u1_reb[(u1_reb["ask_r"] >= lo - 1e-9) & (u1_reb["ask_r"] < hi - 1e-9)]
    res["u1_reb_ask_bands"][f"{lo}-{hi}"] = dict(
        n=len(sm), hit=float(sm["hit"].mean()) if len(sm) else None,
        ask=float(sm["ask_r"].mean()) if len(sm) else None,
        edge=float(sm["hit"].mean() - sm["ask_r"].mean()) if len(sm) else None,
    )

res["u2_reb_boundary_sensitivity"] = {}
for lo, hi in [(0.89, 0.93), (0.90, 0.92), (0.91, 0.93), (0.90, 0.931)]:
    sm = d[d["mtype"].eq("prop_reb") & (d["price_r"] >= lo - 1e-9) & (d["price_r"] < hi - 1e-9)]
    res["u2_reb_boundary_sensitivity"][f"{lo}-{hi}"] = dict(
        n=len(sm), hit=float(sm["hit"].mean()) if len(sm) else None,
        price=float(sm["price_r"].mean()) if len(sm) else None,
    )

hh = h[hm]
res["holdout_structure"] = dict(games=int(hh["game_key"].nunique()), dates=int(hh["date"].nunique()),
                                per_game=hh.groupby("game_key").size().to_dict(),
                                per_date={str(k): int(v) for k, v in hh.groupby("date").size().to_dict().items()})
res["no_postgame_fields_used"] = True
(OUT / "r3_audit.json").write_text(json.dumps(res, indent=2))
print(json.dumps(res, indent=2))
