"""Round 590 Agent37 worker: fresh multi-season (2024-2025 seasons) walk-forward
test of NBA/NFL/NHL `alternate_totals` close-ladder microstructure/calibration
channels on the odds_api_historical source (comparator = closing bookmaker
consensus, NOT a Kalshi price).

Looks:
  look1_tail_curvature         factor logit_sq = logit(p_raw)^2, all rows
  look2_cross_book_dispersion  factor disp (std across books, ddof=1), nbooks>=2 rows
  look3_ladder_vig_level       factor overround_mean (mean book overround), all rows

Baseline per fold (training rows only): logistic MLE
  y ~ 1 + logit(p_raw) + z_rung + I(nfl) + I(nhl)   (z_rung train-standardized)
Challenger: baseline + z(factor) with training-only mean/sd.

Runs off-box (CoS-108). Reads alt_totals_panel_590.csv from AGENT37_INPUT_DIR;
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
SEED = 20261295
B_BOOT = 2000
LOOKS = [
    ("look1_tail_curvature", "logit_sq"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_ladder_vig_level", "overround_mean"),
]
SPORTS = ("nba", "nfl", "nhl")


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


def design(d, z_rung):
    L = logit(d["p_raw"].to_numpy(float))
    nfl = (d["sport"].astype(str).to_numpy() == "nfl").astype(float)
    nhl = (d["sport"].astype(str).to_numpy() == "nhl").astype(float)
    return np.column_stack([np.ones(len(d)), L, z_rung, nfl, nhl])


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
    gid = (d["sport"].astype(str) + ":" + d["gid"].astype(str)).to_numpy()
    sp_all = d["sport"].astype(str).to_numpy()

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.zeros(len(d), dtype=int)
    coefs, base_coefs = [], []
    fits_ok = True
    max_grad = 0.0

    folds = [
        (1, pt < "2025-09-01", (pt >= "2025-09-01") & (pt <= "2025-12-31")),
        (2, pt < "2026-01-01", (pt >= "2026-01-01") & (pt < "2026-09-01")),
    ]
    for fold_id, tr, te in folds:
        tr = np.asarray(tr, dtype=bool)
        te = np.asarray(te, dtype=bool)
        assert tr.sum() > 0 and te.sum() > 0
        assert not np.any(tr & te)
        fold_of_row[te] = fold_id
        mu = float(np.nanmean(x[tr]))
        sd = float(np.nanstd(x[tr], ddof=0))
        assert np.isfinite(mu) and np.isfinite(sd) and sd > 0, (look_name, fold_id, mu, sd)
        assert np.isfinite(x[tr]).all() and np.isfinite(x[te]).all()
        z = (x - mu) / sd
        rung_tr = d.loc[tr, "rung"].to_numpy(float)
        rung_mu = float(rung_tr.mean())
        rung_sd = float(rung_tr.std(ddof=0))
        assert np.isfinite(rung_sd) and rung_sd > 0
        z_rung = (d["rung"].to_numpy(float) - rung_mu) / rung_sd

        Xtr_base = design(d.loc[tr], z_rung[tr])
        Xte_base = design(d.loc[te], z_rung[te])
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        if g_base > 1e-4:
            fits_ok = False
        base_coefs.append({"fold": fold_id, "coef": {
            "const": float(b_base[0]), "logit_p": float(b_base[1]), "z_rung": float(b_base[2]),
            "is_nfl": float(b_base[3]), "is_nhl": float(b_base[4])},
            "rung_mu_train": rung_mu, "rung_sd_train": rung_sd,
            "max_abs_grad": g_base, "iters": it_base, "n_train": int(tr.sum())})
        p_base[te] = sigmoid(Xte_base @ b_base)

        Xtr = np.column_stack([Xtr_base, z[tr]])
        Xte = np.column_stack([Xte_base, z[te]])
        b, g, it = fit_logistic(Xtr, y[tr])
        max_grad = max(max_grad, g)
        if g > 1e-4:
            fits_ok = False
        coefs.append({"fold": fold_id, "coef": {
            "const": float(b[0]), "logit_p": float(b[1]), "z_rung": float(b[2]),
            "is_nfl": float(b[3]), "is_nhl": float(b[4]), f"z_{factor}": float(b[5])},
            "factor_mu_train": mu, "factor_sd_train": sd,
            "rung_mu_train": rung_mu, "rung_sd_train": rung_sd,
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
        by_fold[str(f)] = {"n": int(m.sum()),
                           "n_games": int(len(np.unique(g_te[m]))),
                           "brier_base": brier(pb[m], y_te[m]),
                           "brier_chal": brier(pc[m], y_te[m]),
                           "dBrier": float(np.mean(db[m])),
                           "dLogLoss": float(np.mean(dl[m]))}
    by_sport = {}
    sp_te = sp_all[idx]
    for sp in SPORTS:
        m = sp_te == sp
        if m.sum() == 0:
            continue
        by_sport[sp] = {"n": int(m.sum()), "games": int(len(np.unique(g_te[m]))),
                        "brier_base": brier(pb[m], y_te[m]),
                        "brier_chal": brier(pc[m], y_te[m]),
                        "dBrier": float(np.mean(db[m])),
                        "dLogLoss": float(np.mean(dl[m])),
                        "hit_over": float(np.mean(y_te[m])),
                        "mean_p_raw": float(np.mean(p_raw_te[m]))}

    res = {
        "factor": factor,
        "panel_rows": int(len(d)), "panel_games": int(d.groupby(["sport", "gid"]).ngroups),
        "n": int(len(y_te)), "games": int(len(np.unique(g_te))),
        "brier_base": brier(pb, y_te), "brier_chal": brier(pc, y_te),
        "brier_p_raw": brier(p_raw_te, y_te),
        "dBrier": float(np.mean(db)), "dBrier_ci": [lo, hi], "dBrier_raw_p": pval,
        "ll_base": logloss(pb, y_te), "ll_chal": logloss(pc, y_te),
        "dLogLoss": float(np.mean(dl)), "dLogLoss_ci": [lo_ll, hi_ll], "dLogLoss_raw_p": p_ll,
        "hit_over": float(np.mean(y_te)),
        "mean_p_base": float(np.mean(pb)), "mean_p_chal": float(np.mean(pc)),
        "mean_p_raw": float(np.mean(p_raw_te)),
        "by_fold": by_fold,
        "by_sport": by_sport,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_raw_te, pb),
    }
    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "sport": sp_te, "fold": fold_of_row[idx],
        "pt_date": pt[idx], "rung": d.loc[idx, "rung"].to_numpy(float),
        "y": y_te.astype(int), "p_raw": p_raw_te, f"factor_{factor}": xt,
        "p_base": pb, "p_chal": pc,
    })
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    f = IN / "alt_totals_panel_590.csv"
    if not f.exists():
        f = next(IN.rglob("alt_totals_panel_590.csv"))
    d = pd.read_csv(f)
    d["event_id"] = d["event_id"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["pt_date"] = d["pt_date"].astype(str)
    d["sport"] = d["sport"].astype(str)
    d["y"] = d["y"].astype(int)
    for c in ("p_raw", "rung", "disp", "overround_mean", "logit_sq", "nbooks", "ladder_len"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    assert d[["rung", "p_raw", "y", "overround_mean", "logit_sq"]].notna().all().all()
    assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
    print("panel rows", len(d), "events", d.groupby(["sport", "event_id"]).ngroups,
          "games", d.groupby(["sport", "gid"]).ngroups, flush=True)

    corr_y = {}
    for c in ("logit_sq", "disp", "overround_mean"):
        sub = d[d[c].notna()]
        cc = float(sub[c].corr(sub["y"]))
        corr_y[f"pooled:{c}"] = cc
        assert abs(cc) < 0.25, (c, cc)
        for sp in SPORTS:
            s2 = sub[sub["sport"] == sp]
            cc2 = float(s2[c].corr(s2["y"]))
            corr_y[f"{sp}:{c}"] = cc2
            assert abs(cc2) < 0.25, (c, sp, cc2)

    results = {
        "panel_rows": int(len(d)),
        "panel_events": int(d.groupby(["sport", "event_id"]).ngroups),
        "panel_games": int(d.groupby(["sport", "gid"]).ngroups),
        "folds_definition": [
            {"fold": 1, "train": "pt_date < 2025-09-01 (season 1)",
             "test": "2025-09-01..2025-12-31 (season 2 first half)"},
            {"fold": 2, "train": "pt_date < 2026-01-01 (season 1 + 2025 Sep-Dec)",
             "test": "2026-01-01..2026-08-31 (season 2 second half)"},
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
              "dBrier", round(look_res["dBrier"], 8),
              "CI", [round(v, 8) for v in look_res["dBrier_ci"]],
              "raw_p", round(look_res["dBrier_raw_p"], 5), flush=True)
    print("max_abs_grad", results["max_abs_grad"], "fits_ok", results["fits_ok"], flush=True)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds.csv", index=False)
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
