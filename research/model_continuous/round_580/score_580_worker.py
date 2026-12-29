"""Round 580 Agent37 worker: current-season (2026-27) walk-forward test of
alternate PLAYER-prop rung calibration/microstructure channels on the sharp
bookmaker tape (9 player_*_alternate closing ladders, one-sided Over quotes;
comparator = closing bookmaker consensus, NOT a Kalshi price).

Looks:
  look1_tail_curvature         factor logit(p_raw)^2, all rows
  look2_cross_book_dispersion  factor disp (std across books), nbooks>=2 rows
  look3_ladder_depth           factor ladder_len (distinct quoted rungs in the
                               event-player-market ladder), all rows

Baseline per fold (training rows only): logistic MLE
  y ~ 1 + logit(p_raw) + z_point + market one-hot (ref nba_player_points_alternate)
Challenger: baseline + z(factor) with training-only mean/sd.

Runs off-box (CoS-108). Reads player_ladder_panel_580.csv from AGENT37_INPUT_DIR;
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
SEED = 20261280
B_BOOT = 2000
MARKETS = [
    "nba_player_points_alternate", "nba_player_rebounds_alternate",
    "nba_player_assists_alternate", "nba_player_threes_alternate",
    "nfl_player_pass_yds_alternate", "nfl_player_reception_yds_alternate",
    "nfl_player_receptions_alternate", "nfl_player_rush_yds_alternate",
    "nhl_player_shots_on_goal_alternate",
]
REF_MARKET = "nba_player_points_alternate"
MARKET_DUMMIES = [m for m in MARKETS if m != REF_MARKET]
LOOKS = [
    ("look1_tail_curvature", "logit_sq"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_ladder_depth", "ladder_len"),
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


def sm_label(d):
    return (d["sport"].astype(str) + "_" + d["market"].astype(str)).to_numpy()


def design(d, sm, point_mu, point_sd):
    L = logit(d["p_raw"].to_numpy(float))
    mk = sm_label(d)
    cols = [np.ones(len(d)), L]
    zp = np.empty(len(d), dtype=float)
    for i, (m, mk_i) in enumerate(zip(sm, mk)):
        zp[i] = (d["point"].to_numpy(float)[i] - point_mu[m]) / point_sd[m]
    cols.append(zp)
    for m in MARKET_DUMMIES:
        cols.append((mk == m).astype(float))
    return np.column_stack(cols)


def terciles_desc(xt, y_te, p_raw_te, pb):
    finite = np.isfinite(xt)
    terc = np.array(["missing"] * len(xt), dtype=object)
    cuts = [None, None]
    if finite.sum() > 0:
        q1, q2 = np.quantile(xt[finite], [1 / 3, 2 / 3])
        terc[finite] = np.where(xt[finite] <= q1, "low", np.where(xt[finite] <= q2, "mid", "high"))
        cuts = [float(q1), float(q2)]
    desc = {"cuts": cuts, "terciles": {}}
    for t in ("low", "mid", "high"):
        m = terc == t
        if m.sum() == 0:
            continue
        desc["terciles"][t] = {
            "n": int(m.sum()),
            "mean_factor": float(np.nanmean(xt[m])),
            "hit_over": float(y_te[m].mean()),
            "mean_p_raw": float(p_raw_te[m].mean()),
            "mean_p_base": float(pb[m].mean()),
        }
    return desc


def run_look(d, look_name, factor, rng):
    d = d.reset_index(drop=True)
    pt = d["pt_date"].astype(str).to_numpy()
    y = d["y"].to_numpy(float)
    x = d[factor].to_numpy(float)
    p_raw = d["p_raw"].to_numpy(float)
    gid = d["gid"].astype(str).to_numpy()
    sm_all = sm_label(d)

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.zeros(len(d), dtype=int)
    coefs, base_coefs = [], []
    fits_ok = True
    max_grad = 0.0

    folds = [
        (1, pt <= "2026-12-18", (pt >= "2026-12-19") & (pt <= "2026-12-22")),
        (2, pt <= "2026-12-22", pt >= "2026-12-23"),
    ]
    for fold_id, tr, te in folds:
        tr = np.asarray(tr, dtype=bool)
        te = np.asarray(te, dtype=bool)
        assert tr.sum() > 0 and te.sum() > 0
        assert not np.any(tr & te)
        fold_of_row[te] = fold_id
        mu = float(np.nanmean(x[tr]))
        sd = float(np.nanstd(x[tr], ddof=0))
        assert np.isfinite(mu) and np.isfinite(sd) and sd > 0
        assert np.isfinite(x[tr]).all() and np.isfinite(x[te]).all()
        z = (x - mu) / sd

        # training-only per sport x market point standardization
        point_mu, point_sd = {}, {}
        tr_df = d.loc[tr]
        sm_tr = sm_all[tr]
        for m in MARKET_DUMMIES + [REF_MARKET]:
            sub = tr_df[sm_tr == m]["point"].to_numpy(float)
            assert len(sub) > 0, ("training market missing", m)
            pm = float(np.mean(sub))
            ps = float(np.std(sub, ddof=0))
            assert np.isfinite(pm) and np.isfinite(ps) and ps > 0, ("degenerate point sd", m)
            point_mu[m] = pm
            point_sd[m] = ps

        Xtr_base = design(d.loc[tr], sm_all[tr], point_mu, point_sd)
        Xte_base = design(d.loc[te], sm_all[te], point_mu, point_sd)
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        if g_base > 1e-4:
            fits_ok = False
        bcoef = {"const": float(b_base[0]), "logit_p": float(b_base[1]), "z_point": float(b_base[2])}
        for i, m in enumerate(MARKET_DUMMIES):
            bcoef[f"m_{m}"] = float(b_base[3 + i])
        base_coefs.append({"fold": fold_id, "coef": bcoef, "max_abs_grad": g_base,
                           "iters": it_base, "n_train": int(tr.sum())})
        p_base[te] = sigmoid(Xte_base @ b_base)

        Xtr = np.column_stack([Xtr_base, z[tr]])
        Xte = np.column_stack([Xte_base, z[te]])
        b, g, it = fit_logistic(Xtr, y[tr])
        max_grad = max(max_grad, g)
        if g > 1e-4:
            fits_ok = False
        ccoef = dict(bcoef)
        ccoef[f"z_{factor}"] = float(b[-1])
        coefs.append({"fold": fold_id, "coef": ccoef,
                      "factor_mu_train": mu, "factor_sd_train": sd,
                      "max_abs_grad": g, "iters": it, "n_train": int(tr.sum())})
        p_chal[te] = sigmoid(Xte @ b)

    idx = np.where(fold_of_row > 0)[0]
    assert np.isfinite(p_base[idx]).all() and np.isfinite(p_chal[idx]).all()
    y_te = y[idx]; pb = p_base[idx]; pc = p_chal[idx]
    g_te = gid[idx]; xt = x[idx]; p_raw_te = p_raw[idx]

    db = (pc - y_te) ** 2 - (pb - y_te) ** 2
    dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
          + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
    lo, hi, pval = cluster_boot(db, g_te, rng)
    lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)

    by_fold = {}
    for f in (1, 2):
        m = fold_of_row[idx] == f
        by_fold[str(f)] = {"n": int(m.sum()), "n_games": int(len(np.unique(g_te[m]))),
                           "brier_base": brier(pb[m], y_te[m]),
                           "brier_chal": brier(pc[m], y_te[m]),
                           "dBrier": float(np.mean(db[m])),
                           "dLogLoss": float(np.mean(dl[m]))}
    by_sport_market = {}
    sm_te = sm_all[idx]
    for cat in MARKETS:
        m = sm_te == cat
        if m.sum() == 0:
            continue
        by_sport_market[cat] = {"n": int(m.sum()), "games": int(len(np.unique(g_te[m]))),
                                "brier_base": brier(pb[m], y_te[m]),
                                "brier_chal": brier(pc[m], y_te[m]),
                                "dBrier": float(np.mean(db[m])),
                                "dLogLoss": float(np.mean(dl[m]))}

    res = {
        "factor": factor,
        "panel_rows": int(len(d)), "panel_games": int(d["gid"].nunique()),
        "n": int(len(y_te)), "games": int(len(np.unique(g_te))),
        "brier_base": brier(pb, y_te), "brier_chal": brier(pc, y_te),
        "dBrier": float(np.mean(db)), "dBrier_ci": [lo, hi], "dBrier_raw_p": pval,
        "ll_base": logloss(pb, y_te), "ll_chal": logloss(pc, y_te),
        "dLogLoss": float(np.mean(dl)), "dLogLoss_ci": [lo_ll, hi_ll], "dLogLoss_raw_p": p_ll,
        "hit_over": float(np.mean(y_te)),
        "mean_p_base": float(np.mean(pb)), "mean_p_chal": float(np.mean(pc)),
        "mean_p_raw": float(np.mean(p_raw_te)),
        "by_fold": by_fold,
        "by_sport_market": by_sport_market,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_raw_te, pb),
    }
    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx],
        "pt_date": pt[idx], "sport_market": sm_te, "y": y_te.astype(int),
        "p_raw": p_raw_te, f"factor_{factor}": xt, "p_base": pb, "p_chal": pc,
    })
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    f = IN / "player_ladder_panel_580.csv"
    if not f.exists():
        f = next(IN.rglob("player_ladder_panel_580.csv"))
    d = pd.read_csv(f)
    d["event_id"] = d["event_id"].astype(str)
    d["pt_date"] = d["pt_date"].astype(str)
    d["sport"] = d["sport"].astype(str)
    d["market"] = d["market"].astype(str)
    d["y"] = d["y"].astype(int)
    for c in ("p_raw", "point", "disp", "nbooks", "ladder_len"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["logit_sq"] = logit(d["p_raw"].to_numpy(float)) ** 2
    assert d[["p_raw", "point", "ladder_len", "y"]].notna().all().all()
    assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
    assert len(d) == 81817 and int(d["gid"].nunique()) == 183

    corr_y = {}
    for c in ("p_raw", "logit_sq", "disp", "nbooks", "ladder_len"):
        corr_y[f"pooled:{c}"] = float(d[c].corr(d["y"]))
    for c in ("disp", "ladder_len"):
        assert abs(corr_y[f"pooled:{c}"]) < 0.25
        for cat in MARKETS:
            sub = d[(d["sport"] + "_" + d["market"]) == cat]
            cc = float(sub[c].corr(sub["y"]))
            corr_y[f"{cat}:{c}"] = cc
            assert abs(cc) < 0.25, (c, cat, cc)
    corr_y["pooled:logit_sq_vs_logit_p"] = float(d["logit_sq"].corr(pd.Series(logit(d["p_raw"].to_numpy(float)))))

    results = {
        "panel_rows": int(len(d)), "panel_games": int(d["gid"].nunique()),
        "folds_definition": [
            {"fold": 1, "train": "pt_date <= 2026-12-18", "test": "2026-12-19..2026-12-22"},
            {"fold": 2, "train": "pt_date <= 2026-12-22", "test": "2026-12-23..2026-12-26"},
        ],
        "factor_corr_with_y": corr_y,
        "looks": {},
        "fits_ok": True,
        "max_abs_grad": 0.0,
    }
    pred_parts = []
    for i, (look_name, factor) in enumerate(LOOKS):
        li = i + 1
        rng = np.random.default_rng(SEED + li)
        sub = d[d[factor].notna()].reset_index(drop=True)
        look_res, preds = run_look(sub, look_name, factor, rng)
        results["looks"][look_name] = look_res
        results["fits_ok"] = bool(results["fits_ok"] and look_res["fits_ok"])
        results["max_abs_grad"] = max(results["max_abs_grad"], look_res["max_abs_grad"])
        pred_parts.append(preds)
        print(look_name, factor, "n", look_res["n"], "games", look_res["games"],
              "dBrier", round(look_res["dBrier"], 7),
              "CI", [round(v, 7) for v in look_res["dBrier_ci"]],
              "raw_p", round(look_res["dBrier_raw_p"], 5))
    print("max_abs_grad", results["max_abs_grad"], "fits_ok", results["fits_ok"])
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds.csv", index=False)
    print("elapsed_sec", round(time.time() - t0, 2))


if __name__ == "__main__":
    main()
