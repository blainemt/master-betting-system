#!/usr/bin/env python3
"""MU-001: stat-aware market calibrator for NBA YES high-probability alt legs (candidate upgrade).

Motivation (frozen-evaluator audit, 2026-12-16): FBQ-002's NBA YES tail-risk kept-10% screen was the only
leg-level completed study with positive exact post-fee ROI (+0.28%), but its game-clustered 95% CI
[-0.09%, +0.67%] includes zero and its price is a translated fair proxy. The stat split inside that panel is
stable across seasons: REB/AST YES legs hit above the translated price, 3PT YES legs well below (FBQ-008 low-alt
YES trap). This module asks whether a simple walk-forward recalibration of the market price by stat family
(and line) turns that structure into post-fee value, first on the historical proxy prices and then on REAL
Dec 2026 Kalshi NBA YES asks (forward holdout, never used for fitting or selection).

Research only. Reads derived parquet files read-only; writes only under research/model_upgrades/.
No production model file is read for writing or modified.
"""
import json, os, sys
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
FR = os.path.join(os.path.dirname(HERE), "freebuff_runs")
OUT = os.path.join(HERE, "mu001")
os.makedirs(OUT, exist_ok=True)
BAND = (0.80, 0.98)
MK = {"ast": "ast", "reb": "reb", "pts": "pts", "tpm": "tpm",
      "assists": "ast", "rebounds": "reb", "points": "pts", "threes": "tpm"}
EXCL = {"2026-11-28", "2026-11-29"}


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fee_per_contract(p):
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100


def load_hist():
    l = pd.read_parquet(os.path.join(FR, "fs_parlay_legs.parquet"),
                        columns=["sport", "season", "side", "market", "line", "fair", "hit", "price_source", "date", "gid"])
    x = l[(l.sport == "NBA") & (l.side == "YES") & (l.price_source == "translated_main_fair")].copy()
    x = x[(x.fair >= BAND[0]) & (x.fair <= BAND[1]) & x.hit.notna()]
    x["date"] = x.date.astype(str).str[:10]
    x = x[~x.date.isin(EXCL)]
    return pd.DataFrame({"date": x.date, "gid": x.gid.astype(str), "season": x.season, "mk": x.market.map(MK),
                         "line": x.line.astype(float), "p_market": x.fair.astype(float), "outcome": x.hit.astype(int)})


def load_forward():
    f = pd.read_parquet(os.path.join(FR, "fs_parlay_forward_legs.parquet"))
    x = f[(f.sport == "NBA") & (f.side == "YES")].copy()
    x = x[(x.ask >= BAND[0]) & (x.ask <= BAND[1]) & x.hit.notna()]
    x["date"] = x.date.astype(str).str[:10]
    x = x[~x.date.isin(EXCL)]
    # Kalshi "N+" lines equal historical over-(N-0.5) lines
    return pd.DataFrame({"date": x.date, "gid": x.gid.astype(str), "season": "2026-27-Dec", "mk": x.market.map(MK),
                         "line": x.line.astype(float) - 0.5, "p_market": x.ask.astype(float), "outcome": x.hit.astype(int),
                         "p_prod_model": x.f_p_model.astype(float)})


def design(d, kind):
    lm = logit(d.p_market)
    cols = [lm]
    if kind in ("platt_stat", "platt_stat_line"):
        for m in ("reb", "pts", "tpm"):
            cols.append((d.mk == m).astype(float).to_numpy())
    if kind == "platt_stat_line":
        cols.append(np.log1p(d.line.to_numpy(float)))
        cols.append(((d.mk == "tpm") & (d.line <= 0.5)).astype(float).to_numpy())
    return np.column_stack(cols)


KINDS = ["platt", "platt_stat", "platt_stat_line"]


def fit(train, kind):
    if kind == "identity":
        return None
    m = LogisticRegression(C=1.0, max_iter=1000)
    m.fit(design(train, kind), train.outcome.to_numpy())
    return m


def predict(model, d, kind):
    if kind == "identity":
        return d.p_market.to_numpy(float)
    return model.predict_proba(design(d, kind))[:, 1]


def select(d, p_cal):
    """Pre-registered rule: keep leg iff calibrated P(win) exceeds price + exact cent-rounded taker fee per contract."""
    p = d.p_market.to_numpy(float)
    return p_cal > p + fee_per_contract(p)


def save(d, p_cal, path, mask=None):
    o = pd.DataFrame({"date": d.date, "gid": d.gid, "season": d.season, "outcome": d.outcome,
                      "p_market": d.p_market, "p_model": p_cal})
    if mask is not None:
        o = o[mask]
    o.to_csv(path, index=False)
    return len(o)


def main():
    hist = load_hist()
    fwd = load_forward()
    manifest = {"hist_rows": hist.groupby("season").size().to_dict(), "forward_rows": len(fwd), "files": {}}
    folds = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]
    oos = {k: [] for k in ["identity"] + KINDS}
    coefs = {}
    for test, trs in folds:
        tr = hist[hist.season.isin(trs)]
        te = hist[hist.season == test]
        for k in ["identity"] + KINDS:
            m = fit(tr, k)
            pc = predict(m, te, k)
            t = te.copy(); t["p_cal"] = pc; t["sel"] = select(te, pc)
            oos[k].append(t)
            if m is not None:
                coefs[f"{k}|test={test}"] = {"intercept": float(m.intercept_[0]), "coef": [float(c) for c in m.coef_[0]]}
    for k, parts in oos.items():
        t = pd.concat(parts)
        manifest["files"][f"hist_oos_{k}_all"] = save(t, t.p_cal, os.path.join(OUT, f"hist_oos_{k}_all.csv"))
        manifest["files"][f"hist_oos_{k}_selected"] = save(t, t.p_cal, os.path.join(OUT, f"hist_oos_{k}_selected.csv"), t.sel.to_numpy())
        for s in ("2024-25", "2025-26"):
            ts = t[t.season == s]
            manifest["files"][f"hist_oos_{k}_selected_{s}"] = save(ts, ts.p_cal, os.path.join(OUT, f"hist_oos_{k}_selected_{s}.csv"), ts.sel.to_numpy())
    # forward holdout: fit on all three historical seasons, score real Dec 2026 Kalshi asks
    for k in ["identity"] + KINDS:
        m = fit(hist, k)
        pc = predict(m, fwd, k)
        sel = select(fwd, pc)
        manifest["files"][f"fwd_{k}_all"] = save(fwd, pc, os.path.join(OUT, f"fwd_{k}_all.csv"))
        manifest["files"][f"fwd_{k}_selected"] = save(fwd, pc, os.path.join(OUT, f"fwd_{k}_selected.csv"), sel)
        if m is not None:
            coefs[f"{k}|forward"] = {"intercept": float(m.intercept_[0]), "coef": [float(c) for c in m.coef_[0]]}
    pm = fwd.p_prod_model.to_numpy(float)
    manifest["files"]["fwd_prodmodel_selected"] = save(fwd, pm, os.path.join(OUT, "fwd_prodmodel_selected.csv"), select(fwd, pm))
    manifest["coefs"] = coefs
    json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
    print(json.dumps(manifest["files"], indent=1))


if __name__ == "__main__":
    main()
