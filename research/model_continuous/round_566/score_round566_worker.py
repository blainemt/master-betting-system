"""Round 566 Agent37 worker: full-season multi-season walk-forward calibration
test on the NBA closing no-vig alt-line translation probabilities
(fs_nba_base.parquet; wide probability support).

Long alt table:
  YES k=1..6: alt_line = line - k, p = p_implied_yes_k, y = hit_yes_k = 1(actual > alt_line)
  NO  k=1..8: alt_line = line + k, p = p_implied_no_k,  y = hit_no_k  = 1(actual < alt_line)
Complete case: p, y, alt_line non-null and 0 < p < 1.

Baseline : raw translation p_raw.
Look 1   : 2-param logistic recalibration sigmoid(a + b*L), L=logit(clip(p_raw)),
           (a,b) fitted per fold on ALL training alt rungs; scored on ALL test rungs.
Look 2   : YES rungs with raw p in [0.85,0.95); scalar logit shift sigmoid(L + delta),
           delta fitted per fold on training YES rungs in the band; scored on test YES band.
Look 3   : NO rungs with raw p in [0.85,0.95); scalar logit shift sigmoid(L + delta),
           delta fitted per fold on training NO rungs in the band; scored on test NO band.

Runs off-box (CoS-108). Reads fs_nba_base.parquet from AGENT37_INPUT_DIR;
writes result.json and test_preds.parquet to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

EPS = 1e-6
SEED = 20261266
B_BOOT = 2000
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
BAND_LO, BAND_HI = 0.85, 0.95
MARKET_CODES = {"player_points": 0, "player_rebounds": 1, "player_assists": 2, "player_threes": 3}

EXPECTED = {
    "panel_rungs": 822305,
    "panel_games": 1297,
    "yes_rungs": 243145,
    "no_rungs": 579160,
    "season_rungs": {"2023-24": 263429, "2024-25": 285793, "2025-26": 273083},
    "test_n_all": 558876,
    "test_games_all": 874,
    "look1": {"n": 558876, "games": 874, "f1": 285793, "f2": 273083,
              "train_n": {1: 263429, 2: 549222}},
    "look2": {"n": 35473, "games": 874, "f1": 18068, "f2": 17405,
              "train_n": {1: 16906, 2: 34974}},
    "look3": {"n": 68272, "games": 874, "f1": 34922, "f2": 33350,
              "train_n": {1: 31686, 2: 66608}},
}


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit_clip(p):
    pc = np.clip(p, EPS, 1.0 - EPS)
    return np.log(pc / (1.0 - pc))


def fit_logistic(X, y, maxiter=100, tol=1e-9, ridge_slopes=1e-6):
    """Newton-Raphson logistic MLE with tiny ridge on non-intercept slopes."""
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, ridge_slopes)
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


def fit_offset(L, y, maxiter=100, tol=1e-10):
    """Scalar intercept-only logistic MLE with offset L: p = sigmoid(a + L)."""
    L = L.astype(float)
    y = y.astype(float)
    a = 0.0
    it = 0
    for it in range(1, maxiter + 1):
        p = sigmoid(a + L)
        g = float(np.sum(y - p))
        w = float(np.sum(p * (1.0 - p)))
        if w <= 0:
            break
        step = g / w
        a += step
        if abs(step) < 1e-13 and abs(g) < tol:
            break
    p = sigmoid(a + L)
    g = float(np.sum(y - p))
    return a, abs(g), it


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng, B=B_BOOT):
    """Game-clustered bootstrap of mean(d). Returns (lo, hi, two-sided p)."""
    df = pd.DataFrame({"g": gids, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy(float)
    cnts = agg["count"].to_numpy(float)
    m = len(sums)
    idx = rng.integers(0, m, size=(B, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def build_rungs(parquet_path: Path):
    f = pq.ParquetFile(parquet_path)
    base = f.read(columns=["gid", "pid", "season", "market", "line", "actual"]).to_pandas()
    assert len(base) == 73943 and base["gid"].nunique() == 1297
    gid = base["gid"].astype(str).to_numpy()
    pid = base["pid"].astype(str).to_numpy()
    season = base["season"].astype(str).to_numpy()
    market = base["market"].astype(str).to_numpy()
    main_line = base["line"].astype(float).to_numpy()
    actual = base["actual"].astype(float).to_numpy()
    assert np.isfinite(actual).all()

    parts = []
    structure_bad = 0
    hit_bad = 0
    for side, kmax in (("yes", 6), ("no", 8)):
        for k in range(1, kmax + 1):
            t = f.read(columns=[f"alt_line_{side}_{k}", f"p_implied_{side}_{k}", f"hit_{side}_{k}"]).to_pandas()
            al = pd.to_numeric(t.iloc[:, 0], errors="coerce").to_numpy(float)
            pv = pd.to_numeric(t.iloc[:, 1], errors="coerce").to_numpy(float)
            hv = pd.to_numeric(t.iloc[:, 2], errors="coerce").to_numpy(float)
            m = (~pd.isna(al)) & (~pd.isna(hv)) & (~pd.isna(pv)) & (pv > 0) & (pv < 1)
            structure_bad += int(np.sum(np.abs(al[m] - (main_line[m] - k if side == "yes" else main_line[m] + k)) > 1e-9))
            if side == "yes":
                hit_bad += int(np.sum((actual[m] > al[m]).astype(float) != hv[m]))
            else:
                hit_bad += int(np.sum((actual[m] < al[m]).astype(float) != hv[m]))
            parts.append(pd.DataFrame({
                "gid": gid[m], "pid": pid[m], "season": season[m], "market": market[m],
                "side": side, "k": k, "alt_line": al[m], "p": pv[m], "y": hv[m].astype(int),
            }))
    a = pd.concat(parts, ignore_index=True)
    assert structure_bad == 0, structure_bad
    assert hit_bad == 0, hit_bad
    assert len(a) == EXPECTED["panel_rungs"], len(a)
    assert a["gid"].nunique() == EXPECTED["panel_games"]
    assert int((a["side"] == "yes").sum()) == EXPECTED["yes_rungs"]
    assert int((a["side"] == "no").sum()) == EXPECTED["no_rungs"]
    assert a["season"].value_counts().sort_index().to_dict() == EXPECTED["season_rungs"]
    assert a.duplicated(["gid", "pid", "market", "side", "k"]).sum() == 0
    assert a.duplicated(["gid", "pid", "market", "side", "alt_line"]).sum() == 0
    assert a[[ "p", "y", "alt_line", "season", "market", "gid", "pid"]].notna().all().all()
    assert set(a["y"].unique()) == {0, 1}
    assert ((a["p"] > 0) & (a["p"] < 1)).all()
    a["L"] = logit_clip(a["p"].to_numpy(float))
    assert np.isfinite(a["L"]).all()
    return a, base


def summarize_look(d_test: pd.DataFrame, look_name: str, look_idx: int,
                   log_cols, coefs, fits_ok, disjoint_ok, max_grad, look_panel_note=""):
    y = d_test["y"].to_numpy(int)
    pr = d_test["p_raw"].to_numpy(float)
    pc = d_test["p_chal"].to_numpy(float)
    assert np.isfinite(pr).all() and np.isfinite(pc).all()
    assert ((pc > 0) & (pc < 1)).all()
    gids = d_test["gid"].to_numpy()
    rng = np.random.default_rng(SEED + look_idx)
    db = (pc - y) ** 2 - (pr - y) ** 2
    dl = (-(y * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
          + (y * np.log(np.clip(pr, 1e-12, 1 - 1e-12)) + (1 - y) * np.log(np.clip(1 - pr, 1e-12, 1 - 1e-12))))
    lo, hi, pval = cluster_boot(db, gids, rng)
    lo_ll, hi_ll, p_ll = cluster_boot(dl, gids, rng)

    by_fold = {}
    for f, s, trs in FOLDS:
        m = d_test["fold"].to_numpy(int) == f
        by_fold[str(f)] = {
            "test_season": s,
            "n": int(m.sum()),
            "n_games": int(d_test.loc[m, "gid"].nunique()),
            "brier_base": brier(pr[m], y[m]),
            "brier_chal": brier(pc[m], y[m]),
            "dBrier": float(np.mean(db[m])),
            "ll_base": logloss(pr[m], y[m]),
            "ll_chal": logloss(pc[m], y[m]),
        }
    by_market = {}
    for mk in sorted(d_test["market"].unique()):
        m = d_test["market"].to_numpy() == mk
        by_market[mk] = {
            "n": int(m.sum()),
            "brier_base": brier(pr[m], y[m]),
            "brier_chal": brier(pc[m], y[m]),
            "dBrier": float(np.mean(db[m])),
        }
    by_side = {}
    for sd in sorted(d_test["side"].unique()):
        m = d_test["side"].to_numpy() == sd
        by_side[sd] = {
            "n": int(m.sum()),
            "brier_base": brier(pr[m], y[m]),
            "brier_chal": brier(pc[m], y[m]),
            "dBrier": float(np.mean(db[m])),
        }
    by_k = {}
    for k in sorted(d_test["k"].unique()):
        m = d_test["k"].to_numpy() == k
        by_k[str(int(k))] = {
            "n": int(m.sum()),
            "brier_base": brier(pr[m], y[m]),
            "brier_chal": brier(pc[m], y[m]),
            "dBrier": float(np.mean(db[m])),
        }

    # row-equal and game-equal sensitivity
    tmp = pd.DataFrame({"gid": gids, "pid": d_test["pid"].to_numpy(), "market": d_test["market"].to_numpy(), "db": db})
    row_means = tmp.groupby(["gid", "pid", "market"], sort=False)["db"].mean()
    game_means = tmp.groupby(["gid"], sort=False)["db"].mean()
    row_eq = float(row_means.mean())
    game_eq = float(game_means.mean())

    # descriptive calibration bands on the raw test p
    bands = [0.0, 0.5, 0.70, 0.80, 0.85, 0.90, 0.95, 1.0]
    cal = []
    for i in range(len(bands) - 1):
        lo_b = bands[i]
        hi_b = bands[i + 1]
        m = (pr >= lo_b) & ((pr < hi_b) if hi_b < 1.0 else (pr <= 1.0))
        if m.sum() == 0:
            continue
        cal.append({
            "band": [lo_b, hi_b],
            "n": int(m.sum()),
            "mean_p_raw": float(pr[m].mean()),
            "mean_p_chal": float(pc[m].mean()),
            "hit": float(y[m].mean()),
            "raw_minus_hit": float(pr[m].mean() - y[m].mean()),
            "chal_minus_hit": float(pc[m].mean() - y[m].mean()),
        })
    cal_by_side = {}
    for sd in ("yes", "no"):
        m_sd = d_test["side"].to_numpy() == sd
        rows = []
        for lo_b, hi_b in ((0.85, 0.90), (0.90, 0.95), (0.95, 1.0)):
            m = m_sd & (pr >= lo_b) & ((pr < hi_b) if hi_b < 1.0 else (pr <= 1.0))
            if m.sum() == 0:
                continue
            rows.append({
                "band": [lo_b, hi_b], "n": int(m.sum()),
                "mean_p_raw": float(pr[m].mean()),
                "hit": float(y[m].mean()),
                "raw_minus_hit": float(pr[m].mean() - y[m].mean()),
            })
        cal_by_side[sd] = rows

    return {
        "look": look_name,
        "look_idx": look_idx,
        "n": int(len(d_test)),
        "games": int(d_test["gid"].nunique()),
        "brier_base": brier(pr, y),
        "brier_chal": brier(pc, y),
        "dBrier": float(np.mean(db)),
        "dBrier_ci": [lo, hi],
        "dBrier_raw_p": pval,
        "ll_base": logloss(pr, y),
        "ll_chal": logloss(pc, y),
        "dLogLoss": float(np.mean(dl)),
        "dLogLoss_ci": [lo_ll, hi_ll],
        "dLogLoss_raw_p": p_ll,
        "hit": float(np.mean(y)),
        "mean_p_raw": float(np.mean(pr)),
        "mean_p_chal": float(np.mean(pc)),
        "by_fold": by_fold,
        "by_market": by_market,
        "by_side": by_side,
        "by_k": by_k,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "coefs": coefs,
        "fits_ok": bool(fits_ok),
        "train_test_gid_disjoint": bool(disjoint_ok),
        "max_abs_grad": float(max_grad),
        "row_equal_weight_dBrier": row_eq,
        "game_equal_weight_dBrier": game_eq,
        "descriptive_calibration_bands": cal,
        "descriptive_calibration_bands_by_side": cal_by_side,
        "note": look_panel_note,
    }, db, dl


def run_look(a: pd.DataFrame, look_name: str, look_idx: int, mask_func, exp,
             fit_kind: str, rng_seed_used: int):
    sub = a[mask_func(a)].reset_index(drop=True)
    assert len(sub) > 0
    seasons = sub["season"].to_numpy()
    p_raw = sub["p"].to_numpy(float)
    y_all = sub["y"].to_numpy(float)
    L_all = sub["L"].to_numpy(float)

    test_parts = []
    coefs = []
    fits_ok = True
    disjoint_ok = True
    max_grad = 0.0
    for fold_id, test_season, train_seasons in FOLDS:
        tr = np.isin(seasons, train_seasons)
        te = seasons == test_season
        assert tr.sum() > 0 and te.sum() > 0
        assert not np.any(tr & te)
        tr_g = set(sub.loc[tr, "gid"].unique())
        te_g = set(sub.loc[te, "gid"].unique())
        if tr_g & te_g:
            disjoint_ok = False
        y_tr = y_all[tr]
        L_tr = L_all[tr]
        if fit_kind == "platt":
            Xtr = np.column_stack([np.ones(int(tr.sum())), L_tr])
            beta, g, it = fit_logistic(Xtr, y_tr)
            max_grad = max(max_grad, g)
            if g > 1e-4:
                fits_ok = False
            p_chal_te = sigmoid(beta[0] + beta[1] * L_all[te])
            coefs.append({"fold": fold_id, "test_season": test_season,
                          "train_seasons": train_seasons, "n_train": int(tr.sum()),
                          "coef": {"const": float(beta[0]), "logit_p": float(beta[1])},
                          "max_abs_grad": g, "iters": it})
        else:
            delta, g, it = fit_offset(L_tr, y_tr)
            max_grad = max(max_grad, g)
            if g > 1e-8:
                fits_ok = False
            p_chal_te = sigmoid(L_all[te] + delta)
            coefs.append({"fold": fold_id, "test_season": test_season,
                          "train_seasons": train_seasons, "n_train": int(tr.sum()),
                          "coef": {"delta": float(delta)},
                          "max_abs_grad": g, "iters": it})
        dte = sub.loc[te, ["gid", "pid", "season", "market", "side", "k", "p", "y"]].copy()
        dte = dte.rename(columns={"p": "p_raw"})
        dte["p_chal"] = p_chal_te
        dte["fold"] = fold_id
        test_parts.append(dte)

    d_test = pd.concat(test_parts, ignore_index=True)
    assert len(d_test) == exp["n"], (look_name, len(d_test), exp["n"])
    assert d_test["gid"].nunique() == exp["games"], (look_name, d_test["gid"].nunique())
    assert int((d_test["fold"] == 1).sum()) == exp["f1"]
    assert int((d_test["fold"] == 2).sum()) == exp["f2"]
    assert [int(c["n_train"]) for c in coefs] == [exp["train_n"][1], exp["train_n"][2]], coefs

    res, db, dl = summarize_look(d_test, look_name, look_idx, None, coefs,
                                 fits_ok, disjoint_ok, max_grad,
                                 "train-only fit; game-clustered bootstrap seed %d" % rng_seed_used)
    preds = d_test[["gid", "fold", "side", "market", "k", "y", "p_raw", "p_chal"]].copy()
    preds["look_id"] = look_idx
    preds["side_code"] = (preds["side"] == "no").astype(int)
    preds["market_code"] = preds["market"].map(MARKET_CODES).astype(int)
    preds["gid_num"] = pd.to_numeric(preds["gid"], errors="raise").astype("int64")
    preds = preds[["look_id", "gid_num", "fold", "side_code", "market_code", "k", "y", "p_raw", "p_chal"]]
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    cands = list(IN.rglob("fs_nba_base.parquet"))
    assert cands, "fs_nba_base.parquet not found in input dir"
    src = cands[0]
    h = hashlib.sha256()
    with open(src, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    src_sha = h.hexdigest()

    a, base = build_rungs(src)
    print("panel rungs", len(a), "games", a["gid"].nunique(), "src_sha", src_sha)

    # Registered looks
    look1_mask = lambda d: pd.Series(True, index=d.index)
    look2_mask = lambda d: (d["side"] == "yes") & (d["p"] >= BAND_LO) & (d["p"] < BAND_HI)
    look3_mask = lambda d: (d["side"] == "no") & (d["p"] >= BAND_LO) & (d["p"] < BAND_HI)

    looks = {}
    pred_parts = []
    for look_idx, (name, mask_func, exp, fit_kind) in enumerate((
        ("look1_all_rungs_platt", look1_mask, EXPECTED["look1"], "platt"),
        ("look2_yes_band_85_95_shift", look2_mask, EXPECTED["look2"], "offset"),
        ("look3_no_band_85_95_shift", look3_mask, EXPECTED["look3"], "offset"),
    ), start=1):
        res, preds = run_look(a, name, look_idx, mask_func, exp, fit_kind, SEED + look_idx)
        looks[name] = res
        pred_parts.append(preds)
        print(name, "n", res["n"], "games", res["games"],
              "dBrier", round(res["dBrier"], 8),
              "CI", [round(v, 8) for v in res["dBrier_ci"]],
              "raw_p", round(res["dBrier_raw_p"], 5),
              "folds", {k: round(v["dBrier"], 8) for k, v in res["by_fold"].items()},
              "coefs", [c["coef"] for c in res["coefs"]])

    # Descriptive (not a registered look): quadratic curvature on all rungs
    sub = a.reset_index(drop=True)
    seasons = sub["season"].to_numpy()
    y_all = sub["y"].to_numpy(float)
    L_all = sub["L"].to_numpy(float)
    curv_parts = []
    curv_coefs = []
    curv_fits_ok = True
    curv_max_grad = 0.0
    for fold_id, test_season, train_seasons in FOLDS:
        tr = np.isin(seasons, train_seasons)
        te = seasons == test_season
        mu_L = float(np.mean(L_all[tr]))
        sd_L = float(np.std(L_all[tr], ddof=0))
        q = ((L_all - mu_L) / sd_L) ** 2
        base_tr = np.column_stack([np.ones(int(tr.sum())), L_all[tr]])
        beta_b, g_b, it_b = fit_logistic(base_tr, y_all[tr])
        curv_max_grad = max(curv_max_grad, g_b)
        if g_b > 1e-4:
            curv_fits_ok = False
        chal_tr = np.column_stack([np.ones(int(tr.sum())), L_all[tr], q[tr]])
        beta_c, g_c, it_c = fit_logistic(chal_tr, y_all[tr])
        curv_max_grad = max(curv_max_grad, g_c)
        if g_c > 1e-4:
            curv_fits_ok = False
        pb = sigmoid(beta_b[0] + beta_b[1] * L_all[te])
        pc = sigmoid(beta_c[0] + beta_c[1] * L_all[te] + beta_c[2] * q[te])
        dte = sub.loc[te, ["gid", "pid", "season", "market", "side", "k", "p", "y"]].copy()
        dte["fold"] = fold_id
        dte["p_base"] = pb
        dte["p_chal_curv"] = pc
        curv_parts.append(dte)
        curv_coefs.append({"fold": fold_id, "test_season": test_season,
                           "n_train": int(tr.sum()),
                           "coef": {"const": float(beta_c[0]), "logit_p": float(beta_c[1]),
                                    "q_curvature": float(beta_c[2])},
                           "L_mu_train": mu_L, "L_sd_train": sd_L,
                           "max_abs_grad": max(g_c, g_b), "iters": [it_b, it_c]})
    cdf = pd.concat(curv_parts, ignore_index=True)
    y_c = cdf["y"].to_numpy(float)
    pb_c = cdf["p_base"].to_numpy(float)
    pc_c = cdf["p_chal_curv"].to_numpy(float)
    db_c = (pc_c - y_c) ** 2 - (pb_c - y_c) ** 2
    rng_c = np.random.default_rng(SEED + 4)
    lo_c, hi_c, p_c = cluster_boot(db_c, cdf["gid"].to_numpy(), rng_c)
    descriptive_curvature = {
        "n": int(len(cdf)), "games": int(cdf["gid"].nunique()),
        "brier_base": brier(pb_c, y_c), "brier_chal_curv": brier(pc_c, y_c),
        "dBrier": float(np.mean(db_c)), "dBrier_ci": [lo_c, hi_c],
        "dBrier_raw_p": p_c, "coefs": curv_coefs,
        "fits_ok": bool(curv_fits_ok), "max_abs_grad": float(curv_max_grad),
        "note": "descriptive only, NOT a registered look; baseline is the fitted logit recalibration y ~ 1 + L",
    }
    print("descriptive curvature dBrier", round(descriptive_curvature["dBrier"], 8),
          "CI", [round(v, 8) for v in descriptive_curvature["dBrier_ci"]])

    test_preds = pd.concat(pred_parts, ignore_index=True)
    test_preds.to_parquet(OUT / "test_preds.parquet", index=False, compression="zstd")

    result = {
        "round": 566,
        "panel": {
            "source": "fs_nba_base.parquet", "src_sha256": src_sha,
            "main_rows": int(len(base)), "main_games": int(base["gid"].nunique()),
            "rungs": int(len(a)), "games": int(a["gid"].nunique()),
            "by_side": a["side"].value_counts().to_dict(),
            "by_season": a["season"].value_counts().sort_index().to_dict(),
            "by_market": a["market"].value_counts().to_dict(),
            "test_n": int(EXPECTED["test_n_all"]), "test_games": int(EXPECTED["test_games_all"]),
        },
        "folds_definition": [{"fold": f, "test_season": s, "train_seasons": tr} for f, s, tr in FOLDS],
        "p_ranges": {"p_yes": [float(a.loc[a["side"] == "yes", "p"].min()), float(a.loc[a["side"] == "yes", "p"].max())],
                     "p_no": [float(a.loc[a["side"] == "no", "p"].min()), float(a.loc[a["side"] == "no", "p"].max())]},
        "looks": looks,
        "descriptive_curvature_all_rungs": descriptive_curvature,
        "test_preds_rows": int(len(test_preds)),
        "rng_seed_base": SEED,
        "rng_seeds_looks": [SEED + 1, SEED + 2, SEED + 3],
        "bootstrap_draws": B_BOOT,
        "counts": {
            "exposed_bookmaker_close_proxy_rungs": int(EXPECTED["test_n_all"]),
            "exposed_look_rows_total": int(sum(v["n"] for v in looks.values())),
            "real_kalshi_comparisons": 0,
            "prospective_legs": 0,
            "held_out_oos": 0,
            "clock_snapshots": 0,
            "promotions": 0,
        },
        "runtime_sec": round(time.time() - t0, 2),
    }
    (OUT / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: result[k] for k in ("panel", "test_preds_rows", "runtime_sec")}))


if __name__ == "__main__":
    main()
