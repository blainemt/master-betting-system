"""Round 557 Agent37 worker: full-season multi-season walk-forward test of NBA
player workload / return-from-absence context (first_back, min_last7) added to a
calibrated closing no-vig main-line over-probability logit baseline.

Baseline : y ~ 1 + logit(p_raw) + line
Look 1   : baseline + z(first_back)
Look 2   : baseline + z(min_last7)
Look 3   : baseline + z(first_back) + z(min_last7)
(z-scores use training-season mean/sd only; logistic MLE per fold on training
seasons only, tiny ridge 1e-6 on slopes for numerical stability.)

Runs off-box (CoS-108). Reads nba_workload_panel.csv from AGENT37_INPUT_DIR,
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
SEED = 20261227
B_BOOT = 2000
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
FACTORS = ["first_back", "min_last7"]
LOOKS = [
    ("look1_first_back", ["first_back"]),
    ("look2_min_last7", ["min_last7"]),
    ("look3_both", ["first_back", "min_last7"]),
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


def bowl(p, y):
    return (p - y) ** 2


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, n_games, rng, B=B_BOOT):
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


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    f = IN / "nba_workload_panel.csv"
    if not f.exists():
        f = next(IN.rglob("nba_workload_panel.csv"))
    d = pd.read_csv(f)
    d["p_raw"] = d["p_raw"].astype(float)
    d["y"] = d["y"].astype(int)
    d["line"] = d["line"].astype(float)
    for c in FACTORS:
        d[c] = d[c].astype(float)
    assert d[["line", "p_raw", "y"] + FACTORS].notna().all().all()
    assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
    assert np.isfinite(logit(d["p_raw"].to_numpy())).all()
    assert np.isfinite(d[FACTORS].to_numpy()).all()

    pred = {name: np.full(len(d), np.nan) for name, _ in LOOKS}
    pred["baseline"] = np.full(len(d), np.nan)
    fold_of_row = np.full(len(d), 0)
    coefs = {name: [] for name, _ in LOOKS}
    base_coefs = []
    fits_ok = True
    max_grad = 0.0

    seasons = d["season"].astype(str).to_numpy()
    for fold_id, test_season, train_seasons in FOLDS:
        tr = np.isin(seasons, train_seasons)
        te = seasons == test_season
        assert tr.sum() > 0 and te.sum() > 0
        assert not np.any(tr & te)
        fold_of_row[te] = fold_id
        mu, sd = {}, {}
        for c in FACTORS:
            mu[c] = float(d.loc[tr, c].mean())
            sd[c] = float(d.loc[tr, c].std(ddof=0))
            assert sd[c] > 0
        L = logit(d["p_raw"].to_numpy())
        line = d["line"].to_numpy()
        y = d["y"].to_numpy().astype(float)

        Xtr_base = np.column_stack([np.ones(tr.sum()), L[tr], line[tr]])
        Xte_base = np.column_stack([np.ones(te.sum()), L[te], line[te]])
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        base_coefs.append({"fold": fold_id, "test_season": test_season,
                           "train_seasons": train_seasons,
                           "coef": {"const": float(b_base[0]), "logit_p": float(b_base[1]),
                                    "line": float(b_base[2])},
                           "max_abs_grad": g_base, "iters": it_base,
                           "n_train": int(tr.sum())})
        if g_base > 1e-4:
            fits_ok = False
        pred["baseline"][te] = sigmoid(Xte_base @ b_base)

        for name, cols in LOOKS:
            ztr = np.column_stack([(d.loc[tr, c].to_numpy() - mu[c]) / sd[c] for c in cols])
            zte = np.column_stack([(d.loc[te, c].to_numpy() - mu[c]) / sd[c] for c in cols])
            Xtr = np.column_stack([Xtr_base, ztr])
            Xte = np.column_stack([Xte_base, zte])
            b, g, it = fit_logistic(Xtr, y[tr])
            max_grad = max(max_grad, g)
            if g > 1e-4:
                fits_ok = False
            coefs[name].append({
                "fold": fold_id, "test_season": test_season, "train_seasons": train_seasons,
                "coef": {"const": float(b[0]), "logit_p": float(b[1]), "line": float(b[2]),
                         **{f"z_{c}": float(b[3 + i]) for i, c in enumerate(cols)}},
                "factor_mu_train": {c: mu[c] for c in cols},
                "factor_sd_train": {c: sd[c] for c in cols},
                "max_abs_grad": g, "iters": it, "n_train": int(tr.sum()),
            })
            pred[name][te] = sigmoid(Xte @ b)

    test_mask = fold_of_row > 0
    assert int(test_mask.sum()) == int(np.isin(seasons, ["2024-25", "2025-26"]).sum())
    y_all = d["y"].to_numpy().astype(float)
    gids = d["gid"].astype(str).to_numpy()
    test_idx = np.where(test_mask)[0]
    y_te = y_all[test_idx]
    g_te = gids[test_idx]
    n_games_te = len(np.unique(g_te))
    rng = np.random.default_rng(SEED)

    results = {
        "panel_rows": int(len(d)),
        "panel_games": int(d["gid"].nunique()),
        "test_rows": int(test_mask.sum()),
        "test_games": int(n_games_te),
        "folds": [{"fold": f, "test_season": s, "train_seasons": tr,
                   "n_test": int((fold_of_row == f).sum()),
                   "n_test_games": int(len(np.unique(gids[fold_of_row == f]))),
                   "n_train": int(np.isin(seasons, tr).sum())} for f, s, tr in FOLDS],
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "looks": {},
        "descriptive": {},
    }

    p_base_te = pred["baseline"][test_idx]
    results["baseline_test"] = {
        "brier": brier(p_base_te, y_te),
        "logloss": logloss(p_base_te, y_te),
        "hit_over": float(np.mean(y_te)),
        "mean_p": float(np.mean(p_base_te)),
    }

    for name, _ in LOOKS:
        p_te = pred[name][test_idx]
        db = bowl(p_te, y_te) - bowl(p_base_te, y_te)
        dl = (-(y_te * np.log(np.clip(p_te, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - p_te, 1e-12, 1 - 1e-12)))
              + (y_te * np.log(np.clip(p_base_te, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - p_base_te, 1e-12, 1 - 1e-12))))
        lo, hi, pval = cluster_boot(db, g_te, n_games_te, rng)
        lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, n_games_te, rng)
        by_fold = {}
        for f, s, tr in FOLDS:
            m = fold_of_row[test_idx] == f
            by_fold[str(f)] = {"test_season": s,
                               "n": int(m.sum()),
                               "brier_base": brier(p_base_te[m], y_te[m]),
                               "brier_chal": brier(p_te[m], y_te[m]),
                               "dBrier": float(np.mean(db[m])),
                               "n_games": int(len(np.unique(g_te[m])))}
        results["looks"][name] = {
            "n": int(len(y_te)),
            "games": int(n_games_te),
            "brier_base": brier(p_base_te, y_te),
            "brier_chal": brier(p_te, y_te),
            "dBrier": float(np.mean(db)),
            "dBrier_ci": [lo, hi],
            "dBrier_raw_p": pval,
            "ll_base": logloss(p_base_te, y_te),
            "ll_chal": logloss(p_te, y_te),
            "dLogLoss": float(np.mean(dl)),
            "dLogLoss_ci": [lo_ll, hi_ll],
            "dLogLoss_raw_p": p_ll,
            "by_fold": by_fold,
            "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        }

    # Descriptive (not registered looks): first_back subgroup and min_last7 terciles
    te_df = d.iloc[test_idx].copy()
    desc = {}
    fb = te_df["first_back"].to_numpy() == 1
    desc["first_back_subgroup"] = {
        "first_back1": {"n": int(fb.sum()), "hit_over": float(y_te[fb].mean()) if fb.sum() else None,
                        "mean_p_raw": float(te_df.loc[fb, "p_raw"].mean()) if fb.sum() else None,
                        "mean_p_base": float(p_base_te[fb].mean()) if fb.sum() else None,
                        "games": int(len(np.unique(g_te[fb]))) if fb.sum() else 0},
        "first_back0": {"n": int((~fb).sum()), "hit_over": float(y_te[~fb].mean()),
                        "mean_p_raw": float(te_df.loc[~fb, "p_raw"].mean()),
                        "mean_p_base": float(p_base_te[~fb].mean()),
                        "games": int(len(np.unique(g_te[~fb])))},
    }
    q1, q2 = te_df["min_last7"].quantile([1 / 3, 2 / 3])
    te_df["terc"] = np.where(te_df["min_last7"] <= q1, "low",
                             np.where(te_df["min_last7"] <= q2, "mid", "high"))
    tdesc = {}
    for t in ("low", "mid", "high"):
        m = te_df["terc"].to_numpy() == t
        tdesc[t] = {"n": int(m.sum()), "mean_min_last7": float(te_df.loc[m, "min_last7"].mean()),
                    "hit_over": float(y_te[m].mean()), "mean_p_raw": float(te_df.loc[m, "p_raw"].mean()),
                    "mean_p_base": float(p_base_te[m].mean())}
    desc["min_last7_terciles"] = tdesc
    desc["min_last7_tercile_cuts"] = [float(q1), float(q2)]
    # Descriptive min_ewm10 tertiles (non-null rows only), not a registered look
    me = te_df["min_ewm10"].notna().to_numpy()
    if me.sum() > 100:
        r1, r2 = te_df.loc[me, "min_ewm10"].quantile([1 / 3, 2 / 3])
        te_df["ewm_terc"] = np.where(te_df["min_ewm10"] <= r1, "low",
                                     np.where(te_df["min_ewm10"] <= r2, "mid", "high"))
        edesc = {}
        for t in ("low", "mid", "high"):
            m = me & (te_df["ewm_terc"].to_numpy() == t)
            edesc[t] = {"n": int(m.sum()), "mean_min_ewm10": float(te_df.loc[m, "min_ewm10"].mean()),
                        "hit_over": float(y_te[m].mean()), "mean_p_raw": float(te_df.loc[m, "p_raw"].mean())}
        desc["min_ewm10_terciles"] = edesc
        desc["min_ewm10_tercile_cuts"] = [float(r1), float(r2)]
    results["descriptive"] = desc

    pd.DataFrame({
        "gid": g_te, "fold": fold_of_row[test_idx], "season": seasons[test_idx],
        "y": y_te.astype(int),
        "p_raw": te_df["p_raw"].to_numpy(),
        "first_back": te_df["first_back"].to_numpy(),
        "min_last7": te_df["min_last7"].to_numpy(),
        "p_base": p_base_te,
        "p_look1_first_back": pred["look1_first_back"][test_idx],
        "p_look2_min_last7": pred["look2_min_last7"][test_idx],
        "p_look3_both": pred["look3_both"][test_idx],
    }).to_csv(OUT / "test_preds.csv", index=False)

    results["runtime_sec"] = round(time.time() - t0, 2)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({k: results[k] for k in ("panel_rows", "panel_games", "test_rows",
                                              "test_games", "fits_ok", "max_abs_grad")}))
    for name, _ in LOOKS:
        r = results["looks"][name]
        print(name, round(r["dBrier"], 7), [round(x, 7) for x in r["dBrier_ci"]],
              round(r["dBrier_raw_p"], 5), r["both_folds_same_sign"],
              {k: round(v["dBrier"], 7) for k, v in r["by_fold"].items()})


if __name__ == "__main__":
    main()
