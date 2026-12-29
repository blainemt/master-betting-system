#!/usr/bin/env python3
"""FBQ-891 state-level discrete-time hazard exploration (pull + EN goals)."""
import os, math, json
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research", "freebuff_runs", "fbq891_work")
SEED = 891
B_BOOT = 500


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -25, 25)))


def fit_logit(X, y, lam=20.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(X.shape[1] + 1), "mu": np.zeros(X.shape[1]), "sd": np.ones(X.shape[1])}
    mu = X.mean(0)
    sd = X.std(0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        p = float(y.mean())
        w[0] = math.log(max(p, 1e-4) / max(1 - p, 1e-4))
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        p = sigmoid(w[0] + Z @ w[1:])
        g = np.empty_like(w)
        g[0] = (p - y).mean()
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = W.mean()
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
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
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    return sigmoid(mod["w"][0] + Z @ mod["w"][1:])


def boot_diff(y, pm, pb, gid, date, B=B_BOOT, seed=0):
    y = np.asarray(y, float); pm = np.asarray(pm, float); pb = np.asarray(pb, float)
    d = (y - pm) ** 2 - (y - pb) ** 2
    out = {"n": len(y), "dBrier": float(d.mean()), "dBrier_ll": None}
    ll = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6))) + \
         (y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pb, 1e-6, 1 - 1e-6)))
    out["dLogLoss"] = float(ll.mean())
    for name, cl in [("gid", gid), ("date", date)]:
        cl = pd.Series(cl).astype(str).to_numpy()
        u, inv = np.unique(cl, return_inverse=True)
        sums = np.bincount(inv, weights=d)
        cnts = np.bincount(inv)
        rng = np.random.default_rng(seed + 17)
        boots = []
        for _ in range(B):
            idx = rng.integers(0, len(u), len(u))
            boots.append(sums[idx].sum() / cnts[idx].sum())
        out[f"ci_{name}"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        out[f"p_{name}"] = float(np.mean(np.array(boots) <= 0))
    return out


def add_proj(b, tr_games, all_games):
    # fit market mappings on training games only
    tr = tr_games.dropna(subset=["close_tot", "close_p_over", "close_p_ml", "margin", "total"]).copy()
    tr["lml"] = np.log(np.clip(tr.close_p_ml, 0.02, 0.98) / (1 - np.clip(tr.close_p_ml, 0.02, 0.98)))
    tr["lpo"] = np.log(np.clip(tr.close_p_over, 0.05, 0.95) / (1 - np.clip(tr.close_p_over, 0.05, 0.95)))
    Xm = np.column_stack([np.ones(len(tr)), tr.lml, tr.close_tot])
    bm, *_ = np.linalg.lstsq(Xm, tr.margin.to_numpy(float), rcond=None)
    Xt = np.column_stack([np.ones(len(tr)), tr.close_tot, tr.lpo])
    bt, *_ = np.linalg.lstsq(Xt, tr.total.to_numpy(float), rcond=None)
    b = b.copy()
    lml = b["logit_p_ml"].to_numpy(float)
    lpo = b["logit_p_over"].to_numpy(float)
    ct = b["close_tot"].to_numpy(float)
    proj_margin_home = bm[0] + bm[1] * lml + bm[2] * ct
    proj_total = bt[0] + bt[1] * ct + bt[2] * lpo
    trail_is_home = (b["trail_side"] == "home").to_numpy()
    # expected final margin for trailing side vs lead
    b["proj_margin_home"] = proj_margin_home
    b["proj_total"] = proj_total
    b["proj_trail_margin"] = np.where(trail_is_home, proj_margin_home, -proj_margin_home)
    b["proj_trail_deficit"] = -b["proj_trail_margin"]
    b["abs_proj_margin"] = np.abs(proj_margin_home)
    b["proj_total_rel"] = b["total"] - proj_total
    return b


def run():
    b = pd.read_parquet(os.path.join(WORK, "state_features.parquet"))
    ga = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
    ga["gid"] = ga["gid"].astype(str)
    gcols = ["gid", "close_tot", "close_p_over", "close_p_ml", "margin", "total"]
    gm = ga[gcols].copy()
    for c in ["close_tot", "close_p_over", "close_p_ml", "margin", "total"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    # State risk sets
    r = b[(b["abs_margin"].between(1, 3)) & (b["rem_s"] <= 900)].copy()
    r = r.reset_index(drop=True)
    print("risk rows", len(r), "seasons", r.season.value_counts().to_dict())
    print("pull risk", len(r[r.pull_start == 0]), int(r[r.pull_start == 0].pull_event.sum()))
    print("en risk pulled only", len(r[r.pull_start == 1]), int(r[r.pull_start == 1].en_goal.sum()))
    pr = r[(r.pull_start == 1) | (r.pull_event == 1)].copy()
    print("en risk pulled+now", len(pr), int(pr.en_goal.sum()),
          "en goals in pull_event bins", int(pr[pr.pull_event == 1].en_goal.sum()))
    for tag, df in [("pull", r[r.pull_start == 0]), ("en", pr)]:
        print(f"--- {tag} risk seasons")
        print(df.groupby("season").agg(n=("gid", "size"), events=("pull_event" if tag == "pull" else "en_goal", "sum")).to_string())
    # folds
    folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    # feature sets
    base_feats = ["rem_n", "is_m2", "is_m3", "home_lead", "rem_n_x_m1", "rem_n_x_m2"]
    proj_feats = ["proj_total", "proj_trail_deficit", "abs_proj_margin", "proj_total_rel"]
    coach_feats = ["trail_coach_pull1_eb", "trail_coach_fpr_eb", "trail_coach_pull_x_close",
                   "trail_coach_pull_x_late", "trail_coach_en_eb", "trail_coach_pull2_eb"]
    pbp_feats = ["trail_shot_share", "trail_pressure", "trail_sog_minus_lead_p3",
                 "trail_turnover_net", "last_goal_age_min", "last_goal_is_trail",
                 "trail_hits_minus_lead"]
    sched_feats = ["trail_rest", "trail_b2b", "trail_three_in_four", "trail_pdo10",
                   "trail_shot_minus_goal", "lead_b2b", "lead_pdo10"]
    new_feats = ["trail_shot_share", "trail_pressure", "trail_sog_minus_lead_p3",
                 "trail_coach_pull_x_close", "trail_coach_pull_x_late",
                 "trail_pressure_late", "trail_shot_share_x_close"]
    r["rem_n_x_m1"] = r["rem_n"] * r["is_m1"]
    r["rem_n_x_m2"] = r["rem_n"] * r["is_m2"]
    r["trail_pressure_late"] = r["trail_pressure"] * (1 - r["rem_n"])
    r["trail_shot_share_x_close"] = r["trail_shot_share"] * np.exp(-np.abs(r["trail_logit_p_ml"]))
    # fill NaNs in features with median later
    # evaluate each target and model
    results = {}
    for target_name, sub_mask, target_col in [
        ("pull", (r.pull_start == 0), "pull_event"),
        ("en", ((r.pull_start == 1) | (r.pull_event == 1)), "en_goal"),
    ]:
        d_all = r[sub_mask].copy().reset_index(drop=True)
        d_all["pull_now"] = d_all["pull_event"].astype(float)
        results[target_name] = {}
        for fname, tr_seas, te_seas in folds:
            # fit proj mapping on train games
            tr_g = gm[gm.gid.isin(b[b.season.isin(tr_seas)].gid.unique())]
            d = add_proj(d_all, tr_g, gm)
            tr = d[d.season.isin(tr_seas)].copy()
            te = d[d.season.isin(te_seas)].copy()
            # feature sets specific
            sets = {
                "base": base_feats + (["pull_now"] if target_name == "en" else []),
                "proj": base_feats + proj_feats + (["pull_now"] if target_name == "en" else []),
                "coach": base_feats + coach_feats + (["pull_now"] if target_name == "en" else []),
                "proj_coach": base_feats + proj_feats + coach_feats + (["pull_now"] if target_name == "en" else []),
                "full": base_feats + proj_feats + coach_feats + pbp_feats + sched_feats + (["pull_now"] if target_name == "en" else []),
                "new": base_feats + proj_feats + coach_feats + new_feats + (["pull_now"] if target_name == "en" else []),
            }
            # baseline state-only (time+margin+home)
            ytr = tr[target_col].to_numpy(float)
            yte = te[target_col].to_numpy(float)
            base_mod = fit_logit(tr[["rem_n", "is_m2", "is_m3", "home_lead"]].to_numpy(float), ytr, 0.5 * len(ytr))
            pb = pred_logit(base_mod, te[["rem_n", "is_m2", "is_m3", "home_lead"]].to_numpy(float))
            results[target_name][fname] = {"base_rate": float(yte.mean()), "n_test": int(len(te)),
                                           "events": int(yte.sum())}
            for tag, feats in sets.items():
                Xtr = tr[feats].to_numpy(float)
                Xte = te[feats].to_numpy(float)
                # median impute using train
                med = np.nanmedian(Xtr, axis=0)
                med = np.where(np.isfinite(med), med, 0.0)
                Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
                Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
                mod = fit_logit(Xtr, ytr, lam=0.5 * len(ytr))
                pm = pred_logit(mod, Xte)
                st = boot_diff(yte, pm, pb, te["gid"], te["date"], seed=SEED + hash(tag) % 100)
                st["coef"] = {f: float(c) for f, c in zip(feats, mod["w"][1:])} if False else None
                results[target_name][fname][tag] = st
            print(f"== {target_name} {fname} n={len(te)} ev={int(yte.sum())} base={yte.mean():.4f}")
            for tag in sets:
                st = results[target_name][fname][tag]
                print(f"   {tag:12s} dBrier={st['dBrier']:+.5f} CI_gid={st['ci_gid']} dLL={st['dLogLoss']:+.5f}")
    # save compact json
    json.dump(results, open(os.path.join(WORK, "state_model_explore.json"), "w"), indent=2)


if __name__ == "__main__":
    run()
