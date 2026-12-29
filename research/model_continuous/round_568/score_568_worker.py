"""Round 568 Agent37 scoring worker: full-season multi-season walk-forward test
of a hierarchical player-level random-intercept calibration model on the
closing no-vig main-line NBA prop panel (`fs_nba_base.parquet`).

Baseline : y ~ 1 + logit(p_raw) + line (pooled 4 markets, per fold, training only)
Challenger: baseline + group random intercept b_g, g = (pid, market), with
            Gaussian prior b_g ~ N(0, 1/lam); lam chosen per fold on training
            seasons only by maximizing the Laplace-approximated log marginal
            likelihood over the fixed grid LAM_GRID.
Descriptive (not a registered look): same with g = pid (player only).

Reads fs_nba_base.parquet from AGENT37_INPUT_DIR; writes result.json and
test_preds.csv to AGENT37_OUTPUT_DIR. Runs off-box (CoS-108).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261268
B_BOOT = 2000
LAM_GRID = [10.0, 25.0, 50.0, 100.0, 200.0, 400.0, 800.0]
RIDGE = np.array([0.0, 1e-6, 1e-6])
EXPECTED_SHA = "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07"
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
SCORING = {"player_points", "player_threes"}
LOOKS = [
    ("look1_pooled_all_markets_dBrier", None),
    ("look2_scoring_markets_dBrier", "scoring"),
    ("look3_non_scoring_markets_dBrier", "non_scoring"),
]
EXPECTED_TEST_ROWS = 49231
EXPECTED_TEST_MARKETS = {"player_points": 12957, "player_rebounds": 12719,
                         "player_assists": 12048, "player_threes": 11507}
EXPECTED_TEST_FOLD = {"1": 25256, "2": 23975}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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


def fit_baseline(F, y, maxiter=200, tol=1e-8):
    """Unpenalized logistic MLE with tiny numerical ridge on slopes only."""
    beta = np.zeros(3)
    it = 0
    for it in range(1, maxiter + 1):
        eta = F @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = F.T @ (y - p) - RIDGE * beta
        H = (F * w[:, None]).T @ F + np.diag(RIDGE)
        step = np.linalg.solve(H, g)
        f0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * np.sum(RIDGE * beta * beta))
        scale = 1.0
        while scale > 1e-6:
            bn = beta + scale * step
            en = F @ bn
            fn = float(np.sum(np.logaddexp(0.0, en) - y * en) + 0.5 * np.sum(RIDGE * bn * bn))
            if fn <= f0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        gmax = float(np.max(np.abs(g)))
        if np.max(np.abs(scale * step)) < 1e-12 or gmax < tol:
            break
    eta = F @ beta
    p = sigmoid(eta)
    g = F.T @ (y - p) - RIDGE * beta
    return beta, float(np.max(np.abs(g))), it


def fit_penalized(F, y, codes, lam, maxiter=200, tol=1e-8):
    """Penalized logistic fit: fixed effects + group random intercepts with
    L2 penalty (lam/2)*sum(b^2). exact Schur-complement Newton steps.
    codes: int array, -1 = no group (unseen); training has no -1."""
    valid = codes >= 0
    G = int(codes.max() + 1) if valid.any() else 0
    beta = np.zeros(3)
    b = np.zeros(G)
    c = np.where(valid, codes, 0)

    def parts(beta_, b_):
        eta = F @ beta_
        if G > 0:
            eta = eta + np.where(valid, b_[c], 0.0)
        return eta

    def objective(beta_, b_):
        eta = parts(beta_, b_)
        ll = float(np.sum(y * eta - np.logaddexp(0.0, eta)))
        pen = 0.5 * lam * float(b_ @ b_) + 0.5 * float(RIDGE @ (beta_ * beta_))
        return ll - pen

    it = 0
    gradmax = np.inf
    for it in range(1, maxiter + 1):
        eta = parts(beta, b)
        p = sigmoid(eta)
        w = p * (1.0 - p)
        r = y - p
        g_beta = F.T @ r - RIDGE * beta
        if G > 0:
            g_b = np.bincount(codes[valid], weights=r[valid], minlength=G) - lam * b
        else:
            g_b = np.zeros(0)
        A = (F * w[:, None]).T @ F + np.diag(RIDGE)
        if G > 0:
            B = np.vstack([
                np.bincount(codes[valid], weights=(w * F[:, j])[valid], minlength=G)
                for j in range(3)
            ])
            Dd = np.bincount(codes[valid], weights=w[valid], minlength=G) + lam
            Dinv = 1.0 / Dd
            S = A - (B * Dinv) @ B.T
            rhs = g_beta - B @ (Dinv * g_b)
            step_beta = np.linalg.solve(S, rhs)
            step_b = Dinv * (g_b - B.T @ step_beta)
        else:
            step_beta = np.linalg.solve(A, g_beta)
            step_b = np.zeros(0)
        gradmax = float(np.max(np.abs(g_beta)))
        if G > 0:
            gradmax = max(gradmax, float(np.max(np.abs(g_b))))
        f0 = objective(beta, b)
        scale = 1.0
        while scale > 1e-6:
            bn = beta + scale * step_beta
            bnn = b + scale * step_b
            if objective(bn, bnn) >= f0 - 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step_beta
        b = b + scale * step_b
        stepmax = max(float(np.max(np.abs(scale * step_beta))),
                      float(np.max(np.abs(scale * step_b))) if G > 0 else 0.0)
        if stepmax < 1e-12 or gradmax < tol:
            break

    eta = parts(beta, b)
    p = sigmoid(eta)
    r = y - p
    w = p * (1.0 - p)
    g_beta = F.T @ r - RIDGE * beta
    gmax = float(np.max(np.abs(g_beta)))
    if G > 0:
        g_b = np.bincount(codes[valid], weights=r[valid], minlength=G) - lam * b
        gmax = max(gmax, float(np.max(np.abs(g_b))))

    # Laplace-approximated log marginal likelihood at theta_hat
    ll = float(np.sum(y * eta - np.logaddexp(0.0, eta)))
    pen = 0.5 * lam * float(b @ b)
    A = (F * w[:, None]).T @ F + np.diag(RIDGE)
    if G > 0:
        B = np.vstack([
            np.bincount(codes[valid], weights=(w * F[:, j])[valid], minlength=G)
            for j in range(3)
        ])
        Dd = np.bincount(codes[valid], weights=w[valid], minlength=G) + lam
        Dinv = 1.0 / Dd
        S = A - (B * Dinv) @ B.T
        logdet = float(np.sum(np.log(Dd))) + float(np.linalg.slogdet(S)[1])
        K = 3 + G
    else:
        logdet = float(np.linalg.slogdet(A)[1])
        K = 3
    lml = ll - pen + 0.5 * K * np.log(2.0 * np.pi) - 0.5 * logdet
    return beta, b, {"lml": float(lml), "ll": ll, "pen": float(pen),
                     "logdet": logdet, "max_abs_grad": gmax, "iters": it,
                     "n_groups": G}


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng, B=B_BOOT):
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


def fit_fold_group(Ftr, ytr, codes_tr, Fte, codes_te):
    """Select lam on training rows via Laplace log marginal likelihood, refit,
    predict test rows (unseen group codes -1 -> b = 0)."""
    curve = {}
    fits = {}
    for lam in LAM_GRID:
        beta, b, info = fit_penalized(Ftr, ytr, codes_tr, lam)
        curve[str(lam)] = info["lml"]
        fits[lam] = (beta, b, info)
    lam_best = max(LAM_GRID, key=lambda l: curve[str(l)])
    beta, b, info = fits[lam_best]
    eta_te = Fte @ beta
    seen = codes_te >= 0
    if len(b) > 0:
        eta_te = eta_te + np.where(seen, b[np.where(seen, codes_te, 0)], 0.0)
    p_te = sigmoid(eta_te)
    b_row = np.where(seen, b[np.where(seen, codes_te, 0)], 0.0) if len(b) > 0 else np.zeros(len(Fte))
    return {
        "lam_selected": float(lam_best),
        "lml_by_lam": curve,
        "beta": {"const": float(beta[0]), "logit_p": float(beta[1]), "line": float(beta[2])},
        "n_groups_train": int(info["n_groups"]),
        "b_sd": float(np.std(b)) if len(b) else 0.0,
        "b_mean_abs": float(np.mean(np.abs(b))) if len(b) else 0.0,
        "b_max_abs": float(np.max(np.abs(b))) if len(b) else 0.0,
        "b_frac_abs_lt_1e6": float(np.mean(np.abs(b) < 1e-6)) if len(b) else 1.0,
        "max_abs_grad": float(info["max_abs_grad"]),
        "iters": int(info["iters"]),
    }, p_te, b_row


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    cands = list(IN.rglob("fs_nba_base.parquet"))
    assert cands, "fs_nba_base.parquet not found"
    src = cands[0]
    file_sha = sha256(src)
    assert file_sha == EXPECTED_SHA, f"unexpected sha256 {file_sha}"

    d = pd.read_parquet(src, columns=["gid", "pid", "season", "market", "line",
                                      "nv_over", "actual", "over"])
    d = d.dropna(subset=["line", "nv_over", "actual"])
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    d = d[d["actual"] != d["line"]].copy()
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["season"] = d["season"].astype(str)
    d["market"] = d["market"].astype(str)
    assert len(d) == 73943, len(d)
    assert d["gid"].nunique() == 1297

    y_all = d["over"].to_numpy(float)
    L_all = logit(d["nv_over"].to_numpy(float))
    line_all = d["line"].to_numpy(float)
    season = d["season"].to_numpy()
    market = d["market"].to_numpy()
    gid = d["gid"].to_numpy()
    pid = d["pid"].to_numpy()
    pm = np.array([f"{a}|{b}" for a, b in zip(pid, market)])

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    p_po = np.full(len(d), np.nan)       # descriptive player-only grouping
    b_row = np.full(len(d), np.nan)
    seen_row = np.zeros(len(d), dtype=bool)
    fold_of_row = np.zeros(len(d), dtype=int)
    fold_info = {}
    max_grad = 0.0
    fits_ok = True

    for fid, test_season, train_seasons in FOLDS:
        tr = np.isin(season, train_seasons)
        te = season == test_season
        assert tr.sum() > 0 and te.sum() > 0 and not np.any(tr & te)
        fold_of_row[te] = fid
        Ftr = np.column_stack([np.ones(tr.sum()), L_all[tr], line_all[tr]])
        Fte = np.column_stack([np.ones(te.sum()), L_all[te], line_all[te]])

        # Baseline (pooled 4 markets)
        beta_b, g_b, it_b = fit_baseline(Ftr, y_all[tr])
        max_grad = max(max_grad, g_b)
        if g_b > 1e-4:
            fits_ok = False
        p_base[te] = sigmoid(Fte @ beta_b)

        # Challenger: player x market random intercept
        tr_groups, tr_idx = np.unique(pm[tr], return_inverse=True)
        gmap = {g: i for i, g in enumerate(tr_groups)}
        codes_tr = tr_idx.astype(int)
        codes_te = np.array([gmap.get(g, -1) for g in pm[te]], dtype=int)
        seen_row[te] = codes_te >= 0
        info, p_te, b_te = fit_fold_group(Ftr, y_all[tr], codes_tr, Fte, codes_te)
        p_chal[te] = p_te
        b_row[te] = b_te
        if info["max_abs_grad"] > 1e-4:
            fits_ok = False
        max_grad = max(max_grad, info["max_abs_grad"])

        # Descriptive: player-only grouping
        tr_players, pl_idx = np.unique(pid[tr], return_inverse=True)
        pmap = {g: i for i, g in enumerate(tr_players)}
        info_po, p_po_te, _ = fit_fold_group(
            Ftr, y_all[tr], pl_idx.astype(int),
            Fte, np.array([pmap.get(g, -1) for g in pid[te]], dtype=int))
        p_po[te] = p_po_te
        if info_po["max_abs_grad"] > 1e-4:
            fits_ok = False
        max_grad = max(max_grad, info_po["max_abs_grad"])

        fold_info[str(fid)] = {
            "fold": fid, "test_season": test_season, "train_seasons": train_seasons,
            "n_train": int(tr.sum()), "n_test": int(te.sum()),
            "games_test": int(len(np.unique(gid[te]))),
            "baseline_coef": {"const": float(beta_b[0]), "logit_p": float(beta_b[1]),
                              "line": float(beta_b[2])},
            "baseline_max_abs_grad": float(g_b), "baseline_iters": int(it_b),
            "n_test_rows_unseen_player_market_group": int((codes_te < 0).sum()),
            "n_test_groups": int(len(np.unique(codes_te[codes_te >= 0]))),
            "challenger": info,
            "player_only_descriptive": info_po,
        }

    idx = np.where(fold_of_row > 0)[0]
    assert np.isfinite(p_base[idx]).all() and np.isfinite(p_chal[idx]).all()
    assert np.isfinite(p_po[idx]).all()
    assert np.all((p_base[idx] > 0) & (p_base[idx] < 1))
    assert np.all((p_chal[idx] > 0) & (p_chal[idx] < 1))
    # fixed expected counts
    assert len(idx) == EXPECTED_TEST_ROWS, len(idx)
    te_mkt = pd.Series(market[idx]).value_counts().to_dict()
    assert te_mkt == EXPECTED_TEST_MARKETS, te_mkt
    te_fold = pd.Series(fold_of_row[idx]).value_counts().to_dict()
    assert {str(k): int(v) for k, v in te_fold.items()} == EXPECTED_TEST_FOLD, te_fold

    results = {
        "sample_id": "nba_player_random_intercept_calib_fs_wf_2023_2026",
        "src_file": str(src),
        "sha256_src": file_sha,
        "panel_rows": int(len(d)),
        "panel_games": int(len(np.unique(gid))),
        "fold_info": fold_info,
        "looks": {},
        "fits_ok": True,
        "max_abs_grad": float(max_grad),
    }

    pred_parts = []
    for li, (look_name, subset) in enumerate(LOOKS, start=1):
        if subset == "scoring":
            m = np.isin(market[idx], list(SCORING))
        elif subset == "non_scoring":
            m = ~np.isin(market[idx], list(SCORING))
        else:
            m = np.ones(len(idx), dtype=bool)
        sel = idx[m]
        assert len(sel) > 0
        y_te = y_all[sel]
        pb = p_base[sel]
        pc = p_chal[sel]
        g_te = gid[sel]
        db = (pc - y_te) ** 2 - (pb - y_te) ** 2
        dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
              + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
        rng = np.random.default_rng(SEED)
        lo, hi, pval = cluster_boot(db, g_te, rng)
        lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)
        by_fold = {}
        for fid, s, trs in FOLDS:
            fm = fold_of_row[sel] == fid
            by_fold[str(fid)] = {
                "test_season": s, "n": int(fm.sum()),
                "n_games": int(len(np.unique(g_te[fm]))),
                "brier_base": brier(pb[fm], y_te[fm]),
                "brier_chal": brier(pc[fm], y_te[fm]),
                "dBrier": float(np.mean(db[fm])),
                "ll_base": logloss(pb[fm], y_te[fm]),
                "ll_chal": logloss(pc[fm], y_te[fm]),
            }
        by_market = {}
        mkt_sel = market[sel]
        for mk in sorted(set(mkt_sel)):
            mm = mkt_sel == mk
            by_market[mk] = {
                "n": int(mm.sum()),
                "n_games": int(len(np.unique(g_te[mm]))),
                "brier_base": brier(pb[mm], y_te[mm]),
                "brier_chal": brier(pc[mm], y_te[mm]),
                "dBrier": float(np.mean(db[mm])),
            }
        look_res = {
            "n": int(len(sel)),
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
            "mean_p_chal": float(np.mean(pc)),
            "mean_p_raw": float(d["nv_over"].to_numpy(float)[sel].mean()),
            "by_fold": by_fold,
            "by_market": by_market,
            "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
            "mean_b_group_test": float(np.mean(b_row[sel])),
            "frac_test_rows_unseen_group": float(np.mean(~seen_row[sel])),
        }
        # descriptive player-only grouping on the same rows
        po = p_po[sel]
        dpo = (po - y_te) ** 2 - (pb - y_te) ** 2
        look_res["descriptive_player_only_grouping"] = {
            "brier_chal_player_only": brier(po, y_te),
            "dBrier_player_only": float(np.mean(dpo)),
            "by_fold": {str(fid): float(np.mean(dpo[fold_of_row[sel] == fid]))
                        for fid, _, _ in FOLDS},
        }
        results["looks"][look_name] = look_res
        pred_parts.append(pd.DataFrame({
            "look": look_name, "gid": g_te, "pid": pid[sel], "market": mkt_sel,
            "season": season[sel], "fold": fold_of_row[sel],
            "y": y_te.astype(int), "p_raw": d["nv_over"].to_numpy(float)[sel],
            "p_base": pb, "p_chal": pc, "p_chal_player_only": po, "b_group": b_row[sel],
        }))
        print(look_name, "n", len(sel), "games", look_res["games"],
              "dBrier", round(float(np.mean(db)), 7),
              "CI", [round(lo, 7), round(hi, 7)],
              "raw_p", round(pval, 5),
              "folds", {k: round(v["dBrier"], 7) for k, v in by_fold.items()})

    # descriptive calibration deciles on pooled test rows (based on p_base)
    y_te = y_all[idx]
    pb = p_base[idx]
    pc = p_chal[idx]
    order = np.argsort(pb, kind="stable")
    bands = np.array_split(order, 10)
    deciles = []
    for b_i, bi in enumerate(bands, start=1):
        deciles.append({
            "band": b_i, "n": int(len(bi)),
            "min_p_base": float(pb[bi].min()), "max_p_base": float(pb[bi].max()),
            "mean_p_base": float(pb[bi].mean()),
            "mean_p_chal": float(pc[bi].mean()),
            "hit_over": float(y_te[bi].mean()),
        })
    results["descriptive_calibration_deciles_baseline"] = deciles
    results["descriptive_hit_vs_mean"] = {
        "hit_over": float(y_te.mean()), "mean_p_base": float(pb.mean()),
        "mean_p_chal": float(pc.mean()),
        "mean_p_raw": float(d["nv_over"].to_numpy(float)[idx].mean()),
    }
    results["test_rows_total_across_looks"] = int(sum(x["n"] for x in results["looks"].values()))
    results["fits_ok"] = bool(fits_ok)
    results["max_abs_grad"] = float(max_grad)
    results["runtime_sec"] = round(time.time() - t0, 2)

    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds.csv", index=False)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({k: results[k] for k in ("panel_rows", "panel_games",
                                              "test_rows_total_across_looks",
                                              "fits_ok", "max_abs_grad", "runtime_sec")}))


if __name__ == "__main__":
    main()
