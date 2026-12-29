"""Round 570 Agent37 worker: full-season multi-season walk-forward test of
bookmaker vig structure (overround, over-side vig skew, book breadth) added to
a calibrated closing no-vig main-line over-probability logit baseline (pooled
all-4-market panel).

Baseline : y ~ 1 + logit(p_raw) + line
Look 1   : baseline + z(overround = po + pu)
Look 2   : baseline + z(vig_skew = (po - p_raw)/(overround - 1) - p_raw)
Look 3   : baseline + z(nbooks_all)
(z-scores use training-season mean/sd only; logistic MLE per fold on training
seasons only, tiny ridge 1e-6 on slopes for numerical stability;
missing -> z = 0.)

Runs off-box (CoS-108). Reads nba_vig_structure_panel.csv from
AGENT37_INPUT_DIR, writes result.json and test_preds.csv to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261270
B_BOOT = 2000
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
FACTORS = ["overround", "vig_skew", "nbooks_all"]
LOOKS = [
    ("look1_overround", "overround"),
    ("look2_vig_skew", "vig_skew"),
    ("look3_book_breadth", "nbooks_all"),
]
# Expected baseline reproduction (rounds 560-569, same 49,231 test rows)
EXP_BRIER = 0.244839
EXP_LL = 0.682634
EXP_HIT = 0.477240
EXP_MEANP = 0.474199
EXP_MEAN_RAW = 0.492956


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


def terciles_desc(xt, y_te, p_raw_te, pb):
    finite = np.isfinite(xt)
    terc = np.array(["missing"] * len(xt), dtype=object)
    cuts = [None, None]
    if finite.sum() > 0:
        q1, q2 = np.quantile(xt[finite], [1 / 3, 2 / 3])
        terc[finite] = np.where(xt[finite] <= q1, "low",
                                np.where(xt[finite] <= q2, "mid", "high"))
        cuts = [float(q1), float(q2)]
    desc = {"cuts": cuts, "terciles": {}}
    for t in ("low", "mid", "high", "missing"):
        m = terc == t
        if m.sum() == 0:
            continue
        desc["terciles"][t] = {
            "n": int(m.sum()),
            "mean_factor": float(np.nanmean(xt[m])) if finite[m].any() else None,
            "hit_over": float(y_te[m].mean()),
            "mean_p_raw": float(p_raw_te[m].mean()),
            "mean_p_base": float(pb[m].mean()),
        }
    return desc


def run_look(d, look_name, factor, rng):
    seasons = d["season"].astype(str).to_numpy()
    line = d["line"].to_numpy(float)
    L = logit(d["p_raw"].to_numpy(float))
    y = d["y"].to_numpy(float)
    x = d[factor].to_numpy(float)

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.full(len(d), 0)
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

        miss_tr = ~np.isfinite(x[tr])
        miss_te = ~np.isfinite(x[te])
        mu = float(np.nanmean(x[tr]))
        sd = float(np.nanstd(x[tr], ddof=0))
        assert sd > 0 and np.isfinite(mu) and np.isfinite(sd)
        z = np.where(np.isfinite(x), (x - mu) / sd, 0.0)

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
            "n_missing_train_imputed": int(miss_tr.sum()),
            "n_missing_test_imputed": int(miss_te.sum()),
            "max_abs_grad": g, "iters": it, "n_train": int(tr.sum()),
        })
        p_chal[te] = sigmoid(Xte @ b)

    idx = np.where(fold_of_row > 0)[0]
    assert np.isfinite(p_base[idx]).all() and np.isfinite(p_chal[idx]).all()
    y_te = y[idx]
    pb = p_base[idx]
    pc = p_chal[idx]
    g_te = d["gid"].astype(str).to_numpy()[idx]
    xt = x[idx]
    p_raw_te = d["p_raw"].to_numpy(float)[idx]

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
                           "dLogLoss": float(np.mean(dl[m])),
                           "n_games": int(len(np.unique(g_te[m])))}
    by_market = {}
    mk_te = d["market"].astype(str).to_numpy()[idx]
    for mk in sorted(set(mk_te)):
        m = mk_te == mk
        by_market[mk] = {
            "n": int(m.sum()),
            "games": int(len(np.unique(g_te[m]))),
            "brier_base": brier(pb[m], y_te[m]),
            "brier_chal": brier(pc[m], y_te[m]),
            "dBrier": float(np.mean(db[m])),
            "dLogLoss": float(np.mean(dl[m])),
        }

    res = {
        "market": "pooled_4_markets",
        "factor": factor,
        "panel_rows": int(len(d)),
        "panel_games": int(d["gid"].nunique()),
        "n": int(len(y_te)),
        "games": int(len(np.unique(g_te))),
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
        "mean_p_raw": float(np.mean(p_raw_te)),
        "by_fold": by_fold,
        "by_market": by_market,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_raw_te, pb),
    }

    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx],
        "season": seasons[idx], "market": d["market"].astype(str).to_numpy()[idx],
        "y": y_te.astype(int), "p_raw": p_raw_te,
        f"factor_{factor}": xt, "p_base": pb, "p_chal": pc,
    })
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    f = IN / "nba_vig_structure_panel.csv"
    if not f.exists():
        f = next(IN.rglob("nba_vig_structure_panel.csv"))
    d = pd.read_csv(f)
    d["p_raw"] = d["p_raw"].astype(float)
    d["y"] = d["y"].astype(int)
    d["line"] = d["line"].astype(float)
    d["season"] = d["season"].astype(str)
    d["market"] = d["market"].astype(str)
    d["gid"] = d["gid"].astype(str)
    for c in FACTORS:
        d[c] = d[c].astype(float)
    assert d[["line", "p_raw", "y"] + FACTORS].notna().all().all()
    assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
    assert np.isfinite(logit(d["p_raw"].to_numpy())).all()
    assert len(d) == 73943
    assert int(d["gid"].nunique()) == 1297

    # Leakage guard: univariate correlation of every factor with y < 0.25
    corr_y = {}
    for c in FACTORS:
        cc = float(d[c].corr(d["y"]))
        corr_y[f"pooled:{c}"] = cc
        assert abs(cc) < 0.25, (c, cc)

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
    for look_name, factor in LOOKS:
        rf = np.random.default_rng(SEED + int(look_name.split("_")[0].replace("look", "")))
        look_res, preds = run_look(d, look_name, factor, rf)
        results["looks"][look_name] = look_res
        results["fits_ok"] = bool(results["fits_ok"] and look_res["fits_ok"])
        results["max_abs_grad"] = max(results["max_abs_grad"], look_res["max_abs_grad"])
        pred_parts.append(preds)
        print(look_name, "n", look_res["n"], "games", look_res["games"],
              "dBrier", round(look_res["dBrier"], 7),
              "CI", [round(v, 7) for v in look_res["dBrier_ci"]],
              "raw_p", round(look_res["dBrier_raw_p"], 5),
              "folds", {k: round(v["dBrier"], 7) for k, v in look_res["by_fold"].items()})

    # Baseline reproduction guard against rounds 560-569 (same rows/folds/model)
    b0 = results["looks"]["look1_overround"]
    assert abs(b0["brier_base"] - EXP_BRIER) < 1e-6, b0["brier_base"]
    assert abs(b0["ll_base"] - EXP_LL) < 1e-6, b0["ll_base"]
    assert abs(b0["hit_over"] - EXP_HIT) < 1e-6, b0["hit_over"]
    assert abs(b0["mean_p_base"] - EXP_MEANP) < 1e-6, b0["mean_p_base"]
    assert abs(b0["mean_p_raw"] - EXP_MEAN_RAW) < 1e-6, b0["mean_p_raw"]
    for lk in LOOKS:
        x = results["looks"][lk[0]]
        assert x["n"] == 49231 and x["games"] == 874
        assert abs(x["brier_base"] - EXP_BRIER) < 1e-6
        assert x["fits_ok"] and x["max_abs_grad"] <= 1e-4

    # Descriptive only (not registered): snapshot timing and best-price gap tiers
    seasons = d["season"].astype(str).to_numpy()
    te_mask = np.isin(seasons, ["2024-25", "2025-26"])
    te_rows = d.loc[te_mask].copy()
    desc_extra = {}
    for name, expr in {
        "lead_min": te_rows["lead_min"].to_numpy(float),
        "best_po_gap": (te_rows["best_po"] - te_rows["po"]).to_numpy(float),
        "best_pu_gap": (te_rows["best_pu"] - te_rows["pu"]).to_numpy(float),
        "vig_raw_gap": te_rows["vig_raw_gap"].to_numpy(float),
    }.items():
        xv = expr
        fin = np.isfinite(xv)
        q1, q2 = np.quantile(xv[fin], [1 / 3, 2 / 3])
        terc = np.where(xv <= q1, "low", np.where(xv <= q2, "mid", "high"))
        dd = {"cuts": [float(q1), float(q2)], "terciles": {}}
        yv = te_rows["y"].to_numpy(float)
        prav = te_rows["p_raw"].to_numpy(float)
        for t in ("low", "mid", "high"):
            m = terc == t
            dd["terciles"][t] = {
                "n": int(m.sum()),
                "hit_over": float(yv[m].mean()),
                "mean_p_raw": float(prav[m].mean()),
            }
        desc_extra[name] = dd
    results["descriptive_extra_terciles"] = desc_extra

    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds.csv", index=False)
    results["test_rows_total_across_looks"] = int(sum(x["n"] for x in results["looks"].values()))
    results["runtime_sec"] = round(time.time() - t0, 2)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({k: results[k] for k in ("panel_rows", "panel_games",
                                              "test_rows_total_across_looks",
                                              "fits_ok", "max_abs_grad")}))


if __name__ == "__main__":
    main()
