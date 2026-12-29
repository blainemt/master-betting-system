#!/usr/bin/env python3
"""GH-026 stage A: load NFL legs (real-vig only), calibrate marginals, build same-game
2-4 leg candidates, and compute joint hit probabilities under independent / Gaussian /
Student-t copula / drive-conditioned models. Emits a small CSV of per-candidate results.
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm, t as tdist
from scipy.stats import chi2

HERE = "/workspace/master-betting/research/freebuff_runs"
LEGS = HERE + "/fs_parlay_scored_nfl.parquet"
B_MC = 3000
NU_T = 5.0
SEED = 20261226

def et_date(s):
    import pandas as pd
    ts = pd.Timestamp(s)
    try:
        return ts.tz_localize("UTC").tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(ts.date())

def load_legs():
    df = pq.read_table(LEGS).to_pandas()
    df = df[df["price_source"] == "book_contract"].copy()
    assert (df["ask"] > df["fair"]).all()
    df["w"] = np.where(df["side"] == "YES", df["hit"].astype(int), 1 - df["hit"].astype(int))
    df["season"] = df["season"].astype(str)
    df["et_date"] = df["date"].map(et_date)
    return df

def make_calibrator(asks, ws, n_bins=8):
    edges = np.quantile(asks, np.linspace(0.0, 1.0, n_bins + 1))
    idx = np.clip(np.searchsorted(edges, asks, side="right") - 1, 0, n_bins - 1)
    p = np.array([float(ws[idx == b].mean()) if (idx == b).any() else float("nan") for b in range(n_bins)])
    def f(a):
        b = int(np.clip(np.searchsorted(edges, a, side="right") - 1, 0, n_bins - 1))
        return float(p[b])
    return f

def calibrate(df):
    p_of_ask = make_calibrator(df["ask"].values, df["w"].values)
    df = df.copy()
    df["p"] = df["ask"].map(p_of_ask).values
    return df

def build_candidates(df):
    cands = []
    for gid, ls in df.groupby("gid"):
        ls = ls.sort_values("leg_id")
        for k in (2, 3, 4):
            sel = []; seen = set()
            for r in ls.itertuples():
                if r.entity not in seen:
                    seen.add(r.entity); sel.append(r)
                    if len(sel) == k:
                        break
            if len(sel) == k:
                cands.append((gid, k, sel))
    return cands

def sim_joint(p, rho, nu, M, rng):
    rho = max(float(rho), 0.0)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    k = len(p)
    z = norm.ppf(p) if nu is None else tdist.ppf(p, nu)
    if k == 1:
        return float(z[0])
    e = rng.standard_normal(M)
    Z = rng.standard_normal((M, k))
    X = np.sqrt(rho) * e[:, None] + np.sqrt(1.0 - rho) * Z
    if nu is not None:
        V = chi2.rvs(nu, size=M, random_state=rng)
        X = X / np.sqrt(V[:, None] / nu)
    return float(np.mean(np.all(X <= z[None, :], axis=1)))

def fit_rho(rows, rng, M=B_MC):
    best = (0.0, np.inf)
    for rho in np.round(np.arange(-0.4, 0.85, 0.1), 3):
        sse = 0.0
        for r in rows:
            p = np.clip(np.array(r["p"]), 1e-6, 1 - 1e-6)
            J = sim_joint(p, rho, None, M, rng)
            sse += (J - r["y"]) ** 2
        mse = sse / len(rows)
        if mse < best[1]:
            best = (float(rho), float(mse))
    return best[0]

def make_rows(df):
    rows = []
    dfi = df.set_index("leg_id")
    for gid, k, sel in build_candidates(df):
        ids = [r.leg_id for r in sel]
        p = [float(dfi.loc[i, "p"]) for i in ids]
        y = float(np.prod([float(dfi.loc[i, "w"]) for i in ids]))
        rows.append({"gid": gid, "k": k, "y": y, "p": p, "ids": ids,
                     "legs": [{"leg_id": i, "market": dfi.loc[i, "market"], "side": dfi.loc[i, "side"],
                               "line": float(dfi.loc[i, "line"]), "ask": float(dfi.loc[i, "ask"]),
                               "p": float(dfi.loc[i, "p"]), "w": float(dfi.loc[i, "w"])} for i in ids]})
    return rows

def add_model_js(rows, df, rho, M=B_MC, seed=SEED):
    rng = np.random.default_rng(seed)
    gdf = {gid: ls for gid, ls in df.groupby("gid")}
    for r in rows:
        p = np.clip(np.array(r["p"]), 1e-6, 1 - 1e-6)
        r["J_ind"] = float(np.prod(p))
        r["J_gauss"] = sim_joint(p, rho, None, M, rng)
        r["J_t"] = sim_joint(p, rho, NU_T, M, rng)
        pD = []
        ls_gid = gdf[r["gid"]]
        for lg in r["legs"]:
            same = ls_gid[(ls_gid.market == lg["market"]) & (ls_gid.side == lg["side"]) & (ls_gid.line == lg["line"])]
            if len(same) >= 2:
                pD.append(float(same["w"].mean()))
            else:
                pD.append(lg["p"])
        r["J_mc"] = float(np.prod(np.clip(pD, 1e-6, 1 - 1e-6)))
    return rows

def main():
    df = calibrate(load_legs())
    rows = make_rows(df)
    print("candidates", len(rows), {k: sum(1 for r in rows if r["k"] == k) for k in (2, 3, 4)})
    rng = np.random.default_rng(SEED)
    rho_best = fit_rho(rows, rng)
    print("best rho", rho_best)
    rows = add_model_js(rows, df, rho_best)
    out = pd.DataFrame([{ "gid": r["gid"], "k": r["k"], "y": r["y"],
                          "J_ind": r["J_ind"], "J_gauss": r["J_gauss"], "J_t": r["J_t"], "J_mc": r["J_mc"]} for r in rows])
    out.to_pickle(HERE + "/gh026_stage1_out.pkl")
    print(out.head(10).to_string())

if __name__ == "__main__":
    main()
