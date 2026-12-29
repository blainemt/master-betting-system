"""Round 569 Agent37 scoring worker: full-season multi-season walk-forward test
of same-player cross-market closing-probability context on the closing no-vig
main-line NBA prop panel (`fs_nba_base.parquet`).

Baseline  : y ~ 1 + logit(nv_over) + line (pooled 4 markets, per fold, training only)
Challenger: baseline + market-aligned standardized same-player other-market
            closing logits (4 cols) + missing-indicator dummies (4 cols).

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
SEED = 20261269
B_BOOT = 2000
EXPECTED_SHA = "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07"
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
MARKETS = ["player_points", "player_rebounds", "player_assists", "player_threes"]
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


def fit_logistic(F, y, ridge, maxiter=200, tol=1e-8):
    """Logistic MLE with tiny numerical ridge (vector; 0 for unpenalized cols)."""
    k = F.shape[1]
    beta = np.zeros(k)
    it = 0
    for it in range(1, maxiter + 1):
        eta = F @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = F.T @ (y - p) - ridge * beta
        H = (F * w[:, None]).T @ F + np.diag(ridge)
        step = np.linalg.solve(H, g)
        f0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * np.sum(ridge * beta * beta))
        scale = 1.0
        while scale > 1e-6:
            bn = beta + scale * step
            en = F @ bn
            fn = float(np.sum(np.logaddexp(0.0, en) - y * en) + 0.5 * np.sum(ridge * bn * bn))
            if fn <= f0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        gmax = float(np.max(np.abs(g)))
        if np.max(np.abs(scale * step)) < 1e-12 or gmax < tol:
            break
    eta = F @ beta
    p = sigmoid(eta)
    g = F.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g))), it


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
    for c in ("gid", "pid", "season", "market"):
        d[c] = d[c].astype(str)
    assert len(d) == 73943, len(d)
    assert d["gid"].nunique() == 1297

    N = len(d)
    y_all = d["over"].to_numpy(float)
    L_all = logit(d["nv_over"].to_numpy(float))
    line_all = d["line"].to_numpy(float)
    season = d["season"].to_numpy()
    market = d["market"].to_numpy()
    gid = d["gid"].to_numpy()
    pid = d["pid"].to_numpy()

    # cross-market lookup: same (gid, pid), other market, closing nv_over only
    lut = {}
    for g, p, m, lv in zip(gid, pid, market, L_all):
        lut.setdefault((g, p), {})[m] = lv
    mkt_idx = {m: j for j, m in enumerate(MARKETS)}
    own_idx = np.array([mkt_idx[m] for m in market], dtype=int)
    x_raw = np.full((N, 4), np.nan)
    present = np.zeros((N, 4), dtype=bool)
    for i in range(N):
        others = lut[(gid[i], pid[i])]
        for mj, mk in enumerate(MARKETS):
            if mj == own_idx[i]:
                continue  # never use the row's own market
            if mk in others:
                x_raw[i, mj] = others[mk]
                present[i, mj] = True
    other_mask = np.zeros((N, 4), dtype=bool)
    for i in range(N):
        other_mask[i] = np.arange(4) != own_idx[i]
    missing = other_mask & (~present)
    assert not (present & ~other_mask).any()
    n_other = present.sum(axis=1)

    p_base = np.full(N, np.nan)
    p_chal = np.full(N, np.nan)
    p_desc = np.full(N, np.nan)   # descriptive: x only, no missing dummies
    fold_of_row = np.zeros(N, dtype=int)
    fold_info = {}
    max_grad = 0.0
    fits_ok = True

    for fid, test_season, train_seasons in FOLDS:
        tr = np.isin(season, train_seasons)
        te = season == test_season
        assert tr.sum() > 0 and te.sum() > 0 and not np.any(tr & te)
        assert len(set(gid[tr]) & set(gid[te])) == 0
        fold_of_row[te] = fid

        mu = np.zeros(4)
        sd = np.zeros(4)
        for j, mk in enumerate(MARKETS):
            v = L_all[tr & (market == mk)]
            assert len(v) > 0
            mu[j] = float(v.mean())
            sd[j] = float(v.std(ddof=0))
            assert sd[j] > 0

        def design(mask):
            return np.column_stack([np.ones(int(mask.sum())),
                                    L_all[mask], line_all[mask]])

        F0tr = design(tr)
        F0te = design(te)
        ridge_b = np.array([0.0, 1e-6, 1e-6])
        beta_b, g_b, it_b = fit_logistic(F0tr, y_all[tr], ridge_b)
        max_grad = max(max_grad, g_b)
        if g_b > 1e-4:
            fits_ok = False
        p_base[te] = sigmoid(F0te @ beta_b)

        xcs = (x_raw - mu[None, :]) / sd[None, :]
        xcs = np.where(present, xcs, 0.0)
        dmiss = missing.astype(float)
        Ftr = np.column_stack([F0tr, xcs[tr], dmiss[tr]])
        Fte = np.column_stack([F0te, xcs[te], dmiss[te]])
        ridge_c = np.array([0.0] + [1e-6] * 10)
        beta_c, g_c, it_c = fit_logistic(Ftr, y_all[tr], ridge_c)
        max_grad = max(max_grad, g_c)
        if g_c > 1e-4:
            fits_ok = False
        p_chal[te] = sigmoid(Fte @ beta_c)

        # descriptive: x only, no missing dummies
        Fdtr = np.column_stack([F0tr, xcs[tr]])
        Fdte = np.column_stack([F0te, xcs[te]])
        ridge_d = np.array([0.0] + [1e-6] * 6)
        beta_d, g_d, _ = fit_logistic(Fdtr, y_all[tr], ridge_d)
        max_grad = max(max_grad, g_d)
        if g_d > 1e-4:
            fits_ok = False
        p_desc[te] = sigmoid(Fdte @ beta_d)

        fold_info[str(fid)] = {
            "fold": fid, "test_season": test_season, "train_seasons": train_seasons,
            "n_train": int(tr.sum()), "n_test": int(te.sum()),
            "games_test": int(len(np.unique(gid[te]))),
            "std_mu": {mk: float(mu[j]) for j, mk in enumerate(MARKETS)},
            "std_sd": {mk: float(sd[j]) for j, mk in enumerate(MARKETS)},
            "baseline_coef": {"const": float(beta_b[0]), "logit_p": float(beta_b[1]),
                              "line": float(beta_b[2])},
            "baseline_max_abs_grad": float(g_b), "baseline_iters": int(it_b),
            "challenger_coef": {
                "const": float(beta_c[0]), "logit_p": float(beta_c[1]),
                "line": float(beta_c[2]),
                "x_points": float(beta_c[3]), "x_rebounds": float(beta_c[4]),
                "x_assists": float(beta_c[5]), "x_threes": float(beta_c[6]),
                "miss_points": float(beta_c[7]), "miss_rebounds": float(beta_c[8]),
                "miss_assists": float(beta_c[9]), "miss_threes": float(beta_c[10]),
            },
            "challenger_max_abs_grad": float(g_c), "challenger_iters": int(it_c),
            "test_n_other_distribution": {
                str(k): int((n_other[te] == k).sum()) for k in range(0, 4)
            },
            "test_frac_rows_any_missing": float((missing[te].any(axis=1)).mean()),
        }

    idx = np.where(fold_of_row > 0)[0]
    assert np.isfinite(p_base[idx]).all() and np.isfinite(p_chal[idx]).all()
    assert np.isfinite(p_desc[idx]).all()
    assert np.all((p_base[idx] > 0) & (p_base[idx] < 1))
    assert np.all((p_chal[idx] > 0) & (p_chal[idx] < 1))
    assert len(idx) == EXPECTED_TEST_ROWS, len(idx)
    te_mkt = pd.Series(market[idx]).value_counts().to_dict()
    assert te_mkt == EXPECTED_TEST_MARKETS, te_mkt
    te_fold = pd.Series(fold_of_row[idx]).value_counts().to_dict()
    assert {str(k): int(v) for k, v in te_fold.items()} == EXPECTED_TEST_FOLD, te_fold

    results = {
        "sample_id": "nba_crossmarket_sameplayer_calib_fs_wf_2023_2026",
        "src_file": str(src),
        "sha256_src": file_sha,
        "panel_rows": int(N),
        "panel_games": int(len(np.unique(gid))),
        "fold_info": fold_info,
        "looks": {},
        "fits_ok": True,
        "max_abs_grad": float(max_grad),
    }

    pred_parts = []
    for look_name, subset in LOOKS:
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
            "frac_rows_any_missing": float((missing[sel].any(axis=1)).mean()),
        }
        pd_ = p_desc[sel]
        ddesc = (pd_ - y_te) ** 2 - (pb - y_te) ** 2
        look_res["descriptive_x_only_no_dummies"] = {
            "brier_chal": brier(pd_, y_te),
            "dBrier": float(np.mean(ddesc)),
            "by_fold": {str(fid): float(np.mean(ddesc[fold_of_row[sel] == fid]))
                        for fid, _, _ in FOLDS},
        }
        results["looks"][look_name] = look_res
        pred_parts.append(pd.DataFrame({
            "look": look_name, "gid": g_te, "pid": pid[sel], "market": mkt_sel,
            "season": season[sel], "fold": fold_of_row[sel],
            "y": y_te.astype(int), "p_raw": d["nv_over"].to_numpy(float)[sel],
            "p_base": pb, "p_chal": pc, "p_desc": pd_, "n_other": n_other[sel],
        }))
        print(look_name, "n", len(sel), "games", look_res["games"],
              "dBrier", round(float(np.mean(db)), 7),
              "CI", [round(lo, 7), round(hi, 7)],
              "raw_p", round(pval, 5),
              "folds", {k: round(v["dBrier"], 7) for k, v in by_fold.items()})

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
