#!/usr/bin/env python3
"""Quick pregame check: do coach priors add to real-vig close for total/spread?"""
import os, math, json
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research", "freebuff_runs", "fbq891_work")
SEED = 891


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -25, 25)))


def fit_logit(X, y, lam):
    X = np.asarray(X, float); y = np.asarray(y, float)
    ok = np.isfinite(y) & np.isfinite(X).all(1)
    X, y = X[ok], y[ok]
    n = len(y)
    mu = X.mean(0); sd = X.std(0); sd = np.where(sd < 1e-8, 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0)
    w = np.zeros(Z.shape[1] + 1)
    for _ in range(30):
        p = sigmoid(w[0] + Z @ w[1:])
        g = np.empty_like(w); g[0] = (p - y).mean(); g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = W.mean(); H[0, 1:] = W @ Z / n; H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_logit(mod, X):
    X = np.asarray(X, float)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0)
    return sigmoid(mod["w"][0] + Z @ mod["w"][1:])


def fit_offset(X, y, off, lam):
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(off, float)
    ok = np.isfinite(y) & np.isfinite(X).all(1) & np.isfinite(off)
    X, y, off = X[ok], y[ok], off[ok]
    n = len(y)
    mu = X.mean(0); sd = X.std(0); sd = np.where(sd < 1e-8, 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0)
    w = np.zeros(Z.shape[1] + 1)
    for _ in range(30):
        p = sigmoid(off + w[0] + Z @ w[1:])
        g = np.empty_like(w); g[0] = (p - y).mean(); g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = W.mean(); H[0, 1:] = W @ Z / n; H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_offset(mod, X, off):
    X = np.asarray(X, float)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0)
    return sigmoid(np.asarray(off, float) + mod["w"][0] + Z @ mod["w"][1:])


def boot(y, pm, pb, gid, date, B=1000, seed=0):
    y = np.asarray(y, float); pm = np.asarray(pm, float); pb = np.asarray(pb, float)
    d = (y - pm) ** 2 - (y - pb) ** 2
    ll = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6))) + \
         (y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pb, 1e-6, 1 - 1e-6)))
    out = {"n": len(y), "dBrier": float(d.mean()), "dLogLoss": float(ll.mean())}
    for nm, cl in [("gid", gid), ("date", date)]:
        cl = pd.Series(cl).astype(str).to_numpy()
        u, inv = np.unique(cl, return_inverse=True)
        sums = np.bincount(inv, weights=d); cnts = np.bincount(inv)
        rng = np.random.default_rng(seed + 31)
        bs = []
        for _ in range(B):
            idx = rng.integers(0, len(u), len(u))
            bs.append(sums[idx].sum() / cnts[idx].sum())
        out["ci_" + nm] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    return out


def main():
    ga = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
    ga["gid"] = ga["gid"].astype(str)
    ga["date"] = pd.to_datetime(ga["date"]).dt.strftime("%Y-%m-%d")
    ga["season_s"] = ga["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    td = pd.read_parquet(os.path.join(WORK, "team_date_coach_prior.parquet"))
    td["date"] = td["date"].astype(str)
    cols = ["team_abbr", "date", "coach_pull1_eb", "coach_pull2_eb", "coach_fpr_eb",
            "coach_en_eb", "coach_pull_any_eb"]
    th = td[cols].rename(columns={"team_abbr": "team_h",
                                  **{c: "h_" + c for c in cols if c not in ("team_abbr", "date")}})
    ta = td[cols].rename(columns={"team_abbr": "team_a",
                                  **{c: "a_" + c for c in cols if c not in ("team_abbr", "date")}})
    d = ga.merge(th, on=["team_h", "date"], how="left").merge(ta, on=["team_a", "date"], how="left")
    print("coach merge cov", d["h_coach_pull1_eb"].notna().mean(), d["a_coach_pull1_eb"].notna().mean())
    # market probabilities
    d["p_over_mkt"] = np.clip(d["close_p_over"], 0.02, 0.98)
    d["l_over_mkt"] = np.log(d["p_over_mkt"] / (1 - d["p_over_mkt"]))
    d["y_over"] = (d["total"] > d["close_tot"]).astype(float)
    d["p_pl_mkt"] = np.clip(d["close_p_pl_fav"], 0.02, 0.98)
    d["l_pl_mkt"] = np.log(d["p_pl_mkt"] / (1 - d["p_pl_mkt"]))
    d["fav_margin"] = np.where(d["close_pl_fav_home"].astype(bool), d["margin"], -d["margin"])
    d["y_pl"] = (d["fav_margin"] > 1.5).astype(float)
    d["logit_p_ml"] = np.log(np.clip(d["close_p_ml"], 0.02, 0.98) / (1 - np.clip(d["close_p_ml"], 0.02, 0.98)))
    d["close_game"] = np.exp(-np.abs(d["logit_p_ml"]))
    d["coach_pull_diff"] = d["h_coach_pull1_eb"] - d["a_coach_pull1_eb"]
    d["coach_pull_sum"] = d["h_coach_pull1_eb"] + d["a_coach_pull1_eb"]
    d["coach_fpr_sum"] = (d["h_coach_fpr_eb"] + d["a_coach_fpr_eb"]) / 600.0
    d["coach_en_sum"] = d["h_coach_en_eb"] + d["a_coach_en_eb"]
    d["coach_x_close"] = d["coach_pull_sum"] * d["close_game"]
    d["coach_en_x_close"] = d["coach_en_sum"] * d["close_game"]
    d = d[d["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    d = d.dropna(subset=["logit_p_ml", "close_tot", "close_p_over", "close_p_pl_fav", "close_pl_fav_home"])
    print("panel", len(d), d.groupby("season_s").size().to_dict())
    print("over hit vs mkt", d.y_over.mean(), d.p_over_mkt.mean(), "pl", d.y_pl.mean(), d.p_pl_mkt.mean())
    folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    feats = ["coach_pull_diff", "coach_pull_sum", "coach_fpr_sum", "coach_en_sum",
             "coach_x_close", "coach_en_x_close", "close_game"]
    out = {}
    for target, mcol, lcol in [("total", "p_over_mkt", "l_over_mkt"), ("spread", "p_pl_mkt", "l_pl_mkt")]:
        out[target] = {}
        for fname, trs, tes in folds:
            tr = d[d.season_s.isin(trs)]; te = d[d.season_s.isin(tes)]
            ytr = tr["y_over" if target == "total" else "y_pl"].to_numpy(float)
            yte = te["y_over" if target == "total" else "y_pl"].to_numpy(float)
            pb = te[mcol].to_numpy(float)
            off_tr = tr[lcol].to_numpy(float); off_te = te[lcol].to_numpy(float)
            Xtr = tr[feats].to_numpy(float); Xte = te[feats].to_numpy(float)
            med = np.nanmedian(Xtr, 0); med = np.where(np.isfinite(med), med, 0.0)
            Xtr = np.where(np.isfinite(Xtr), Xtr, med); Xte = np.where(np.isfinite(Xte), Xte, med)
            mod = fit_offset(Xtr, ytr, off_tr, lam=0.3 * len(ytr))
            pm = pred_offset(mod, Xte, off_te)
            st = boot(yte, pm, pb, te.gid, te.date, seed=SEED + hash(target + fname) % 50)
            st["base_brier"] = float(np.mean((yte - pb) ** 2))
            st["model_brier"] = float(np.mean((yte - pm) ** 2))
            out[target][fname] = st
            print(f"== {target} {fname} n={len(te)} hit={yte.mean():.4f} mkt_brier={st['base_brier']:.5f} model={st['model_brier']:.5f} "
                  f"dBrier={st['dBrier']:+.6f} CI={st['ci_gid']} dLL={st['dLogLoss']:+.6f}")
    json.dump(out, open(os.path.join(WORK, "pregame_check.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
