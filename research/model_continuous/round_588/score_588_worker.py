"""Round 588 Agent37 worker: powered multi-season (2024-2025) walk-forward test
of NFL key-number 3/7 alternate-spread rung channels on the fresh
odds_api_historical close_alts source (comparator = closing bookmaker
consensus, NOT a Kalshi price).

Looks (SCH-P06 replication on fresh seasons):
  look1_keynum_inclusion_signed   factor key_inclusion in {+1,-1,0}, boundary rows
  look2_keynum_exact_rung         factor key_exact_rung 0/1, all rows
  look3_keynum_implied_mass_signed factor key_inclusion * implied key mass,
                                   boundary rows (non-missing)

Baseline per fold (training rows only): logistic MLE
  y ~ 1 + logit(p_raw) + rung
Challenger: baseline + z(factor) with training-only mean/sd.

Runs off-box (CoS-108). Reads nfl_keynum_altspread_panel_588.csv from
AGENT37_INPUT_DIR; writes result.json and test_preds.csv to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261288
B_BOOT = 2000
LOOKS = [
    ("look1_keynum_inclusion_signed", "key_inclusion"),
    ("look2_keynum_exact_rung", "key_exact_rung"),
    ("look3_keynum_implied_mass_signed", "key_implied_mass_signed"),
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


def design(d):
    L = logit(d["p_raw"].to_numpy(float))
    rung = d["rung"].to_numpy(float)
    return np.column_stack([np.ones(len(d)), L, rung])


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

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.zeros(len(d), dtype=int)
    coefs, base_coefs = [], []
    fits_ok = True
    max_grad = 0.0

    folds = [
        (1, pt <= "2025-02-28", (pt >= "2025-09-01") & (pt <= "2025-11-15")),
        (2, pt <= "2025-11-15", pt >= "2025-11-16"),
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

        Xtr_base = design(d.loc[tr])
        Xte_base = design(d.loc[te])
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        if g_base > 1e-4:
            fits_ok = False
        base_coefs.append({"fold": fold_id, "coef": {
            "const": float(b_base[0]), "logit_p": float(b_base[1]), "rung": float(b_base[2])},
            "max_abs_grad": g_base, "iters": it_base, "n_train": int(tr.sum())})
        p_base[te] = sigmoid(Xte_base @ b_base)

        Xtr = np.column_stack([Xtr_base, z[tr]])
        Xte = np.column_stack([Xte_base, z[te]])
        b, g, it = fit_logistic(Xtr, y[tr])
        max_grad = max(max_grad, g)
        if g > 1e-4:
            fits_ok = False
        coefs.append({"fold": fold_id, "coef": {
            "const": float(b[0]), "logit_p": float(b[1]), "rung": float(b[2]),
            f"z_{factor}": float(b[3])},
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
        by_fold[str(f)] = {"n": int(m.sum()),
                           "n_games": int(len(np.unique(g_te[m]))),
                           "brier_base": brier(pb[m], y_te[m]),
                           "brier_chal": brier(pc[m], y_te[m]),
                           "dBrier": float(np.mean(db[m])),
                           "dLogLoss": float(np.mean(dl[m]))}

    keyv = d.loc[idx, "key_val"].to_numpy(float) if "key_val" in d.columns else np.full(len(idx), np.nan)
    rung_te = d.loc[idx, "rung"].to_numpy(float)
    by_key = {}
    for kcat, mask in (("key3", np.isclose(np.abs(keyv), 3.0)), ("key7", np.isclose(np.abs(keyv), 7.0))):
        if mask.sum() == 0:
            continue
        by_key[kcat] = {"n": int(mask.sum()), "games": int(len(np.unique(g_te[mask]))),
                        "brier_base": brier(pb[mask], y_te[mask]),
                        "brier_chal": brier(pc[mask], y_te[mask]),
                        "dBrier": float(np.mean(db[mask])),
                        "dLogLoss": float(np.mean(dl[mask]))}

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
        "by_key_descriptive": by_key,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_raw_te, pb),
    }
    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx],
        "pt_date": pt[idx], "rung": rung_te, "key_val": keyv,
        "y": y_te.astype(int), "p_raw": p_raw_te, f"factor_{factor}": xt,
        "p_base": pb, "p_chal": pc,
    })
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    f = IN / "nfl_keynum_altspread_panel_588.csv"
    if not f.exists():
        f = next(IN.rglob("nfl_keynum_altspread_panel_588.csv"))
    d = pd.read_csv(f)
    d["event_id"] = d["event_id"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["pt_date"] = d["pt_date"].astype(str)
    d["y"] = d["y"].astype(int)
    for c in ("p_raw", "rung", "key_inclusion", "key_exact_rung", "key_implied_mass_signed"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    if "key_val" in d.columns:
        d["key_val"] = pd.to_numeric(d["key_val"], errors="coerce")
    assert d[["rung", "p_raw", "y"]].notna().all().all()
    assert ((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()
    assert len(d) == 48784 and int(d["gid"].nunique()) == 570, (len(d), d["gid"].nunique())

    corr_y = {}
    for c in ("key_inclusion", "key_exact_rung", "key_implied_mass_signed"):
        sub = d[d[c].notna()]
        cc = float(sub[c].corr(sub["y"]))
        corr_y[c] = cc
        assert abs(cc) < 0.25, (c, cc)

    results = {
        "panel_rows": int(len(d)), "panel_games": int(d["gid"].nunique()),
        "folds_definition": [
            {"fold": 1, "train": "pt_date <= 2025-02-28 (2024 season)",
             "test": "2025-09-01..2025-11-15 (2025 early season)"},
            {"fold": 2, "train": "pt_date <= 2025-11-15 (2024 + 2025 early)",
             "test": "pt_date >= 2025-11-16 (2025 late season)"},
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
        if factor == "key_inclusion":
            # pre-registered: look 1 scored only on boundary rows (sign in {+1,-1})
            sub = d[d["key_inclusion"] != 0].reset_index(drop=True)
            assert len(sub) == 4556, len(sub)
        elif factor == "key_exact_rung":
            # pre-registered: look 2 scored on all rows (indicator 0/1)
            sub = d.reset_index(drop=True)
            assert len(sub) == 48784, len(sub)
        else:
            sub = d[d[factor].notna()].reset_index(drop=True)
            assert len(sub) == 4554, len(sub)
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
