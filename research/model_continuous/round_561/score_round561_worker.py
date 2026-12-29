"""Round 561 Agent37 worker: full-season multi-season walk-forward test of NBA
officiating-crew / arena-scorekeeper / rebound-channel context added to a
calibrated closing no-vig main-line over-probability logit baseline.

Each look uses its own single-market panel:
Look 1 (rebounds): baseline y ~ 1 + logit(p_raw) + line; + z(reb_channel_ratio)
Look 2 (assists):  baseline + z(arena_ast_index)
Look 3 (points):   baseline + z(crew_x_fta)

z-scores use training-season non-missing mean/sd only; missing factor values
are set to z = 0 (the training mean), pre-registered. Logistic MLE per fold on
training seasons only, tiny ridge 1e-6 on slopes for numerical stability.

Runs off-box (CoS-108). Reads nba_officiating_panel.csv from AGENT37_INPUT_DIR,
writes result.json and test_preds.csv to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261261
B_BOOT = 2000
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
# (look_name, market, factor)
LOOKS = [
    ("look1_reb_channel_ratio", "player_rebounds", "reb_channel_ratio"),
    ("look2_arena_assist_index", "player_assists", "arena_ast_index"),
    ("look3_crew_x_fta", "player_points", "crew_x_fta"),
]


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    pc = np.clip(p, EPS, 1.0 - EPS)
    return np.log(pc / (1.0 - pc))


def fit_logistic(X, y, maxiter=100, tol=1e-9):
    """Newton-Raphson logistic MLE with tiny ridge on non-intercept slopes."""
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
    it = 0
    for it in range(1, maxiter + 1):
        eta = X @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + np.diag(ridge)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        scale = 1.0
        nll0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta))
        while scale > 1e-4:
            bn = beta + scale * step
            en = X @ bn
            nlln = float(np.sum(np.logaddexp(0.0, en) - y * en))
            if nlln <= nll0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        if np.max(np.abs(scale * step)) < 1e-12 and np.max(np.abs(g)) < tol:
            break
    eta = X @ beta
    p = sigmoid(eta)
    g = X.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g))), it


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng, B=B_BOOT):
    """Game-clustered bootstrap of mean(d). Returns CI, two-sided p."""
    df = pd.DataFrame({"g": gids, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy()
    cnts = agg["count"].to_numpy()
    m = len(sums)
    idx = rng.integers(0, m, size=(B, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def run_look(d, look_name, market, factor, rng):
    sub = d[d["market"] == market].reset_index(drop=True).copy()
    assert len(sub) > 0
    x = sub[factor].to_numpy(dtype=float)
    miss = ~np.isfinite(x)
    y = sub["y"].to_numpy(dtype=float)
    L = logit(sub["p_raw"].to_numpy(dtype=float))
    line = sub["line"].to_numpy(dtype=float)
    seasons = sub["season"].astype(str).to_numpy()

    p_base = np.full(len(sub), np.nan)
    p_chal = np.full(len(sub), np.nan)
    fold_of_row = np.full(len(sub), 0)
    z_all = np.full(len(sub), np.nan)
    coefs = []
    base_coefs = []
    fits_ok = True
    max_grad = 0.0

    for fold_id, test_season, train_seasons in FOLDS:
        tr = np.isin(seasons, train_seasons)
        te = seasons == test_season
        assert tr.sum() > 0 and te.sum() > 0
        assert not np.any(tr & te)
        fold_of_row[te] = fold_id

        xtr_raw = x[tr]
        ok_tr = np.isfinite(xtr_raw)
        mu = float(np.mean(xtr_raw[ok_tr]))
        sd = float(np.std(xtr_raw[ok_tr], ddof=0))
        assert sd > 0 and ok_tr.sum() > 0
        z = np.where(np.isfinite(x), (x - mu) / sd, 0.0)
        z_all[te] = z[te]
        n_missing_train = int((~np.isfinite(xtr_raw)).sum())
        n_missing_test = int((~np.isfinite(x[te])).sum())

        Xtr_base = np.column_stack([np.ones(tr.sum()), L[tr], line[tr]])
        Xte_base = np.column_stack([np.ones(te.sum()), L[te], line[te]])
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        if g_base > 1e-4:
            fits_ok = False
        base_coefs.append({"fold": fold_id, "test_season": test_season,
                           "train_seasons": train_seasons,
                           "coef": {"const": float(b_base[0]), "logit_p": float(b_base[1]),
                                    "line": float(b_base[2])},
                           "max_abs_grad": g_base, "iters": it_base,
                           "n_train": int(tr.sum())})
        p_base[te] = sigmoid(Xte_base @ b_base)

        Xtr = np.column_stack([Xtr_base, z[tr]])
        Xte = np.column_stack([Xte_base, z[te]])
        b, g, it = fit_logistic(Xtr, y[tr])
        max_grad = max(max_grad, g)
        if g > 1e-4:
            fits_ok = False
        coefs.append({
            "fold": fold_id, "test_season": test_season, "train_seasons": train_seasons,
            "coef": {"const": float(b[0]), "logit_p": float(b[1]), "line": float(b[2]),
                     f"z_{factor}": float(b[3])},
            "factor_mu_train": mu, "factor_sd_train": sd,
            "n_missing_train_imputed": n_missing_train,
            "n_missing_test_imputed": n_missing_test,
            "max_abs_grad": g, "iters": it, "n_train": int(tr.sum()),
        })
        p_chal[te] = sigmoid(Xte @ b)

    test_mask = fold_of_row > 0
    idx = np.where(test_mask)[0]
    y_te = y[idx]
    g_te = sub["gid"].astype(str).to_numpy()[idx]
    pb = p_base[idx]
    pc = p_chal[idx]
    n_games_te = len(np.unique(g_te))

    db = (pc - y_te) ** 2 - (pb - y_te) ** 2
    dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
          + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
    lo, hi, pval = cluster_boot(db, g_te, rng)
    lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)
    by_fold = {}
    for f, s, trs in FOLDS:
        m = fold_of_row[idx] == f
        by_fold[str(f)] = {"test_season": s,
                           "n": int(m.sum()),
                           "brier_base": brier(pb[m], y_te[m]),
                           "brier_chal": brier(pc[m], y_te[m]),
                           "dBrier": float(np.mean(db[m])),
                           "n_games": int(len(np.unique(g_te[m])))}
    look_res = {
        "market": market,
        "factor": factor,
        "panel_rows": int(len(sub)),
        "panel_games": int(sub["gid"].nunique()),
        "n": int(len(y_te)),
        "games": int(n_games_te),
        "brier_base": brier(pb, y_te),
        "brier_chal": brier(pc, y_te),
        "dBrier": float(np.mean(db)),
        "dBrier_ci": [lo, hi],
        "dBrier_raw_p": pval,
        "ll_base": logloss(pb, y_te),
        "ll_chal": logloss(pc, y_te),
        "dLogLoss": float(np.mean(dl)),
        "dLogLoss_ci": [lo_ll, hi_ll],
        "dLogLoss_raw_p": p_ll,
        "hit_over": float(np.mean(y_te)),
        "mean_p_base": float(np.mean(pb)),
        "mean_p_raw": float(np.mean(sub["p_raw"].to_numpy()[idx])),
        "by_fold": by_fold,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
    }

    # Descriptive (not a registered look): factor terciles on test rows (raw x)
    xt = x[idx]
    finite = np.isfinite(xt)
    terc = np.array(["missing"] * len(xt), dtype=object)
    if finite.sum() > 0:
        q1, q2 = np.quantile(xt[finite], [1 / 3, 2 / 3])
        terc[finite] = np.where(xt[finite] <= q1, "low",
                                np.where(xt[finite] <= q2, "mid", "high"))
        cuts = [float(q1), float(q2)]
    else:
        cuts = [None, None]
    desc = {"cuts": cuts, "terciles": {}}
    for t in ("low", "mid", "high", "missing"):
        m = terc == t
        if m.sum() == 0:
            continue
        desc["terciles"][t] = {
            "n": int(m.sum()),
            "mean_factor": float(np.nanmean(xt[m])) if finite[m].any() else None,
            "hit_over": float(y_te[m].mean()),
            "mean_p_raw": float(sub["p_raw"].to_numpy()[idx][m].mean()),
            "mean_p_base": float(pb[m].mean()),
        }
    look_res["descriptive_terciles"] = desc

    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx],
        "season": seasons[idx], "market": market, "y": y_te.astype(int),
        "p_raw": sub["p_raw"].to_numpy()[idx],
        f"factor_{factor}": xt,
        "p_base": pb, "p_chal": pc,
    })
    return look_res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    f = IN / "nba_officiating_panel.csv"
    if not f.exists():
        f = next(IN.rglob("nba_officiating_panel.csv"))
    d = pd.read_csv(f)
    d["p_raw"] = d["p_raw"].astype(float)
    d["y"] = d["y"].astype(int)
    d["line"] = d["line"].astype(float)
    d["season"] = d["season"].astype(str)
    d["market"] = d["market"].astype(str)
    d["gid"] = d["gid"].astype(str)
    assert d[["line", "p_raw", "y"]].notna().all().all()
    assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
    assert np.isfinite(logit(d["p_raw"].to_numpy())).all()

    corr_y = {}
    for _, mk, fac in LOOKS:
        s = d.loc[d["market"] == mk, fac]
        c = float(s.corr(d.loc[d["market"] == mk, "y"]))
        corr_y[f"{mk}:{fac}"] = c
        assert abs(c) < 0.25, (mk, fac, c)

    rng = np.random.default_rng(SEED)
    results = {
        "panel_rows": int(len(d)),
        "panel_games": int(d["gid"].nunique()),
        "folds_definition": [{"fold": f_, "test_season": s_, "train_seasons": tr_}
                             for f_, s_, tr_ in FOLDS],
        "factor_corr_with_y": corr_y,
        "looks": {},
        "fits_ok": True,
        "max_abs_grad": 0.0,
    }
    pred_parts = []
    for look_name, market, factor in LOOKS:
        rf = np.random.default_rng(SEED + int(look_name.split("_")[0].replace("look", "")))
        look_res, preds = run_look(d, look_name, market, factor, rf)
        results["looks"][look_name] = look_res
        results["fits_ok"] = bool(results["fits_ok"] and look_res["fits_ok"])
        results["max_abs_grad"] = max(results["max_abs_grad"], look_res["max_abs_grad"])
        pred_parts.append(preds)
        print(look_name, "n", look_res["n"], "games", look_res["games"],
              "dBrier", round(look_res["dBrier"], 7),
              "CI", [round(v, 7) for v in look_res["dBrier_ci"]],
              "raw_p", round(look_res["dBrier_raw_p"], 5),
              "folds", {k: round(v["dBrier"], 7) for k, v in look_res["by_fold"].items()})

    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds.csv", index=False)
    results["test_rows_total_across_looks"] = int(sum(x["n"] for x in results["looks"].values()))
    results["runtime_sec"] = round(time.time() - t0, 2)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({k: results[k] for k in ("panel_rows", "panel_games",
                                              "test_rows_total_across_looks",
                                              "fits_ok", "max_abs_grad")}))


if __name__ == "__main__":
    main()
