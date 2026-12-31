#!/usr/bin/env python3
"""Red-team of pass-1 candidate shrink_price on NBA discovery data only."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
INPUT = Path("/workspace/master-betting/research/gb200_zero_miss/inputs")


def prep():
    d = pd.read_parquet(INPUT / "real_distinct_legs.parquet")
    n = d[(d["sport"].astype(str).str.lower() == "nba")
          & d["hit"].isin([0, 1]) & d["price"].notna() & d["model_p"].notna()].copy()
    n = n[n["is_holdout"] == 0].copy()
    n["placed_date"] = n["placed_date"].astype(str)
    n["y"] = n["hit"].astype(float)
    n["p"] = n["model_p"].astype(float)
    n["price"] = n["price"].astype(float)
    n["game"] = n["game_key"].astype(str)
    f = np.full(len(n), 4, dtype=int)
    dt = n["placed_date"].values
    f[dt <= "2026-11-15"] = 1
    f[(dt > "2026-11-15") & (dt <= "2026-11-30")] = 2
    f[(dt > "2026-11-30") & (dt <= "2026-12-15")] = 3
    n["fold"] = f
    return n


def ls_w(y, pm, pp):
    diff = pm - pp
    den = float(np.sum(diff * diff))
    return float(np.clip(np.sum(diff * (y - pp)) / den, 0.0, 1.0)) if den > 0 else 0.0


def ll_w(y, pm, pp, grid=np.linspace(0, 1, 201)):
    best, bw = 1e9, 0.0
    for w in grid:
        z = np.clip(w * pm + (1 - w) * pp, 0.001, 0.999)
        ll = -np.mean(y * np.log(z) + (1 - y) * np.log(1 - z))
        if ll < best:
            best, bw = ll, float(w)
    return bw


def cluster_p(delta, clusters):
    d = np.asarray(delta, float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(d) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    g = pd.DataFrame({"d": d, "c": cl}).groupby("c")["d"].agg(["sum", "size"])
    m = len(g)
    n = int(g["size"].sum())
    mean = float(d.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if var <= 0:
        return 0.0 if mean > 0 else 1.0
    return float(1.0 - norm.cdf(mean / np.sqrt(var)))


def main():
    n = prep()
    oos = n[n["fold"].isin([2, 3, 4])].copy()
    y = oos["y"].values
    pm = oos["p"].values
    pp = np.clip(oos["price"].values, 0.001, 0.999)
    band = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)

    out = {"slice":"discovery_oos_all","n":int(len(oos)),
           "w_brier_all": ls_w(y, pm, pp),
           "w_ll_all": ll_w(y, pm, pp),
           "w_brier_band": ls_w(y[band], pm[band], pp[band]),
           "w_ll_band": ll_w(y[band], pm[band], pp[band]),
           "fold_w_brier": {}, "fold_w_ll": {}}
    for k in [1, 2, 3, 4]:
        m = (oos["fold"].values == k)
        if m.sum() < 30:
            continue
        out["fold_w_brier"][str(k)] = ls_w(y[m], pm[m], pp[m])
        out["fold_w_ll"][str(k)] = ll_w(y[m], pm[m], pp[m])
    # early folds 1-2 (training part of fold-3 fit) too
    for label, m in [("fold1_2", (oos["fold"].values <= 2)),
                     ("fold3", (oos["fold"].values == 3)),
                     ("fold4", (oos["fold"].values == 4))]:
        if m.sum() >= 30:
            out["fold_w_brier"][label] = ls_w(y[m], pm[m], pp[m])

    # game-cluster bootstrap CI for optimal LS w (all and band)
    rng = np.random.default_rng(0)
    games = oos["game"].values
    ug = np.unique(games)
    idx_by_g = {g: np.where(games == g)[0] for g in ug}
    for label, mask in [("all", np.ones(len(oos), bool)), ("band", band)]:
        base_idx = np.where(mask)[0]
        ub = np.array(sorted(set(games[base_idx])))
        ws = []
        for _ in range(2000):
            pick = rng.choice(ub, size=len(ub), replace=True)
            idx = np.concatenate([idx_by_g[g] for g in pick])
            idx = idx[mask[idx]]
            if len(idx) < 30:
                continue
            ws.append(ls_w(y[idx], pm[idx], pp[idx]))
        ws = np.array(ws)
        out[f"boot_w_brier_{label}"] = {
            "mean": float(ws.mean()), "p2.5": float(np.percentile(ws, 2.5)),
            "p50": float(np.percentile(ws, 50)), "p97.5": float(np.percentile(ws, 97.5)),
            "share_w_eq_0": float(np.mean(ws <= 1e-6))}

    # Brier delta of fixed shrink weights vs price, cluster p on game and date
    out["shrink_weights_vs_price"] = {}
    for w in [0.25, 0.50, 0.75]:
        pred = np.clip((1 - w) * pm + w * pp, 0.001, 0.999)
        d_price = (pp - y) ** 2 - (pred - y) ** 2
        d_raw = (pm - y) ** 2 - (pred - y) ** 2
        out["shrink_weights_vs_price"][f"w{w}"] = {
            "all_d_brier_vs_price": float(d_price.mean()),
            "all_p_game_price": cluster_p(d_price, games),
            "all_d_brier_vs_raw": float(d_raw.mean()),
            "all_p_game_raw": cluster_p(d_raw, games),
            "band_d_brier_vs_price": float(d_price[band].mean()),
            "band_p_game_price": cluster_p(d_price[band], games[band]),
            "band_d_brier_vs_raw": float(d_raw[band].mean()),
            "band_p_game_raw": cluster_p(d_raw[band], games[band]),
        }

    (HERE / "r3_redteam_shrink_price.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
