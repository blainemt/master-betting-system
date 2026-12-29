#!/usr/bin/env python3
"""FBQ-791: Stacking with same-day earlier-game information (finished early
games on the same ET slate) for later-game predictions.

Research only. Read-only inputs. No bets, no APIs, no secrets, no live wiring.
Guardrails (CoS-064): real-vig consensus_main / real Kalshi asks only
(translated_main_fair rows used=0), ET slate_date ordering/joins, full Dec-2026
F3 quote_time_log+results coverage gate, exact ceil taker fees
ceil(7*p*(1-p))/100, spread<=0.05, DNP excluded, Nov 28-29 excluded; no
maker-ROI claim. Heavy compute is designed for Agent37 Tier 2 via
AGENT37_INPUT_DIR/AGENT37_OUTPUT_DIR (--input-dir/--output-dir locally).

Inputs (compact panels prepared locally from strictly prior box/game/odds
inputs, uploaded to Agent37): hist_nba_props_panel, hist_ncaab_totals_panel,
hist_nba_totals_panel, f3_panel_feat. The preparation scripts are retained in
research/freebuff_runs/fbq791_work/. This worker runs strict season
walk-forward ridge-logit stacking with a market-logit offset, 7 candidate
early-slate features, clustered gid/date bootstraps, global BH/Holm
multiplicity, and fee-adjusted taker ROI at real asks.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit

T0 = time.time()
EPS = 1e-6
SEED = 7912026
B = int(os.environ.get("FBQ791_B", "2000"))

def log(msg):
    print(f"[FBQ-791 analysis {time.time()-T0:6.1f}s] {msg}", flush=True)

def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return f if math.isfinite(f) else None
    if isinstance(v, Path):
        return str(v)
    return v

def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def logit_safe(p, eps=EPS):
    return sp_logit(np.clip(np.asarray(p, float), eps, 1.0 - eps))

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

def logloss(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def ece10(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    edges = np.linspace(0, 1, 11)
    tot = 0.0
    for i in range(10):
        m = (p >= edges[i]) & (p < edges[i + 1] if i < 9 else p <= edges[i + 1])
        if m.any():
            tot += m.sum() / len(y) * abs(p[m].mean() - y[m].mean())
    return float(tot)

def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.minimum.accumulate((pv[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out

def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out

def boot_delta(d, cluster, seed, b=None):
    b = B if b is None else b
    d = np.asarray(d, float)
    cl = np.asarray(cluster).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(d) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    s = np.bincount(codes, weights=d, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(b)
    chunk = 200
    for st in range(0, b, chunk):
        m = min(chunk, b - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = n[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    p_lo = (np.sum(draws <= 0) + 1) / (b + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (b + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2 * min(p_lo, p_hi))), "clusters": int(C)}

def boot_roi_zero(profit, cost, cluster, seed, b=None):
    b = B if b is None else b
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(cluster).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(profit) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    s = np.bincount(codes, weights=profit, minlength=C)
    c = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(b)
    chunk = 200
    for st in range(0, b, chunk):
        m = min(chunk, b - st)
        idx = rng.integers(0, C, size=(m, C), dtype=np.int32)
        den = c[idx].sum(1)
        draws[st:st + m] = np.where(den > 0, s[idx].sum(1) / np.maximum(den, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"ci": [None, None], "p": None, "clusters": int(C)}
    p_lo = (np.sum(draws <= 0) + 1) / (b + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (b + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": float(min(1.0, 2 * min(p_lo, p_hi))), "clusters": int(C)}

def compare_loss(y, p_model, p_base, gid, date, seed, key, fold, family, metric, subset):
    y = np.asarray(y, float)
    dm = np.asarray(p_model, float)
    db = np.asarray(p_base, float)
    if metric == "brier":
        d = (dm - y) ** 2 - (db - y) ** 2
    else:
        lm = -(y * np.log(np.clip(dm, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - dm, EPS, 1 - EPS)))
        lb = -(y * np.log(np.clip(db, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - db, EPS, 1 - EPS)))
        d = lm - lb
    bg = boot_delta(d, gid, seed + 11)
    bd = boot_delta(d, date, seed + 23)
    ps = [x for x in [bg.get("p"), bd.get("p")] if x is not None]
    p_raw = max(ps) if ps else None
    return {"key": key, "fold": fold, "family": family, "metric": metric, "subset": subset,
            "d": float(np.mean(d)), "ci_gid": bg["ci"], "ci_date": bd["ci"],
            "p_gid": bg.get("p"), "p_date": bd.get("p"), "p_raw": p_raw,
            "n": int(len(d)), "clusters_gid": bg.get("clusters"), "clusters_date": bd.get("clusters")}

# ---------------------------------------------------------------------------
# Stacking model
# ---------------------------------------------------------------------------
BASE_COLS = ["market_width", "line_abs", "fee_ceil", "logit_p", "logit_sq", "line_z"]

def fit_stack(train, test, feat_cols, cat_col="market", lam=100.0):
    tr = train.reset_index(drop=True).copy()
    te = test.reset_index(drop=True).copy()
    ntr = len(tr)
    all_df = pd.concat([tr, te], ignore_index=True, sort=False)
    p = pd.to_numeric(all_df["p_market"], errors="coerce").to_numpy(float)
    all_df["logit_p"] = logit_safe(p)
    all_df["logit_sq"] = np.clip(all_df["logit_p"], -8, 8) ** 2
    line = pd.to_numeric(all_df["line"], errors="coerce").fillna(0.0).to_numpy(float)
    all_df["line_abs"] = np.log1p(np.abs(line))
    all_df["fee_ceil"] = fee_ceil(p)
    if "market_width" in all_df.columns:
        mw = pd.to_numeric(all_df["market_width"], errors="coerce").fillna(0.0).to_numpy(float)
    else:
        mw = np.maximum((np.asarray(all_df.get("yes_ask", p), float) + np.asarray(all_df.get("no_ask", 1 - p), float) - 1.0).__abs__() / 2.0, 0.0)
    all_df["market_width"] = np.clip(mw, 0.0, None)
    tr_mask = np.zeros(len(all_df), dtype=bool)
    tr_mask[:ntr] = True
    # line_z per category (train median/MAD)
    cat = all_df[cat_col].astype(str) if cat_col in all_df.columns else pd.Series(["all"] * len(all_df))
    all_df["_cat"] = cat
    med = all_df.loc[tr_mask].groupby("_cat")["line"].median()
    def mad_fn(s):
        m = float((s - s.median()).abs().median())
        return m if m > 1e-9 else (float(s.std()) if s.std() > 1e-9 else 1.0)
    mad = all_df.loc[tr_mask].groupby("_cat")["line"].apply(mad_fn)
    gmed = float(all_df.loc[tr_mask, "line"].median()) if tr_mask.any() else 0.0
    gmad = mad_fn(all_df.loc[tr_mask, "line"]) if tr_mask.any() else 1.0
    medv = np.array([med.get(c, gmed) for c in all_df["_cat"]], float)
    madv = np.array([mad.get(c, gmad) for c in all_df["_cat"]], float)
    all_df["line_z"] = (line - medv) / np.maximum(madv, 1e-6)
    cats = sorted(all_df.loc[tr_mask, "_cat"].dropna().unique().tolist())
    dummy_cols = []
    for c in cats[1:]:
        col = f"_cat_{c}"
        all_df[col] = (all_df["_cat"] == c).astype(float)
        dummy_cols.append(col)
    filled_cols = []
    for f in feat_cols:
        if f in all_df.columns:
            v = pd.to_numeric(all_df[f], errors="coerce")
        else:
            v = pd.Series(np.nan, index=all_df.index)
        col = f"_f_{f}"
        # deviation features: missing -> 0 (neutral); early_n -> 0
        all_df[col] = v.fillna(0.0).astype(float)
        filled_cols.append(col)
    num_cols = BASE_COLS + dummy_cols + filled_cols
    X = all_df[num_cols].astype(float).replace([np.inf, -np.inf], np.nan)
    med_num = X.loc[tr_mask].median().fillna(0.0)
    X = X.fillna(med_num)
    mu = X.loc[tr_mask].mean()
    sd = X.loc[tr_mask].std().replace(0, 1.0).fillna(1.0)
    sd = sd.where(sd > 1e-8, 1.0)
    Z = np.clip(((X - mu) / sd).to_numpy(float), -5.0, 5.0)
    Xtr = np.column_stack([np.ones(ntr), Z[:ntr]])
    Xte = np.column_stack([np.ones(len(all_df) - ntr), Z[ntr:]])
    off_tr = logit_safe(tr["p_market"].to_numpy(float))
    off_te = logit_safe(te["p_market"].to_numpy(float))
    ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    n = max(len(ytr), 1)
    d = Xtr.shape[1]
    pen = np.full(d, lam / n)
    pen[0] = 0.0
    beta = np.zeros(d)
    def loss_fn(b):
        z = off_tr + Xtr @ b
        return float(np.mean(np.logaddexp(0.0, z) - ytr * z)) + 0.5 * float(np.sum(pen * b * b))
    cur = loss_fn(beta)
    converged = False
    nit = 0
    for it in range(40):
        nit = it + 1
        z = off_tr + Xtr @ beta
        mu = expit(z)
        w = np.maximum(mu * (1.0 - mu), 1e-8)
        grad = (Xtr.T @ (mu - ytr)) / n + pen * beta
        H = (Xtr.T * (w / n)) @ Xtr + np.diag(pen + 1e-8)
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        t = 1.0
        for _ in range(12):
            cand = beta - t * step
            val = loss_fn(cand)
            if np.isfinite(val) and val <= cur + 1e-12:
                beta = cand
                cur = val
                break
            t *= 0.5
        else:
            break
        if np.max(np.abs(t * step)) < 1e-8:
            converged = True
            break
    ptr = np.clip(expit(off_tr + Xtr @ beta), EPS, 1 - EPS)
    pte = np.clip(expit(off_te + Xte @ beta), EPS, 1 - EPS)
    coef_names = ["intercept"] + num_cols
    coefs = {k: float(v) for k, v in zip(coef_names, beta)}
    return ptr, pte, coefs, {"n_train": int(ntr), "n_test": int(len(all_df) - ntr),
                             "converged": bool(converged or nit < 40), "nit": int(nit)}

# ---------------------------------------------------------------------------
# ROI trade sim
# ---------------------------------------------------------------------------
def trade_sim(df, p_model, edge_min=0.01, seed=0, label=""):
    d = df.copy().reset_index(drop=True)
    d["p_model"] = np.asarray(p_model, float)
    p = pd.to_numeric(d["p_model"], errors="coerce").to_numpy(float)
    ya = pd.to_numeric(d["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(d["no_ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(d["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(ya) & np.isfinite(na) & np.isfinite(y) & \
         (ya > 0) & (ya < 1) & (na > 0) & (na < 1)
    if "spread_proxy" in d.columns:
        sp = pd.to_numeric(d["spread_proxy"], errors="coerce").fillna(1.0).to_numpy(float)
        ok &= sp <= 0.05 + 1e-9
    if "min_actual" in d.columns:
        mn = pd.to_numeric(d["min_actual"], errors="coerce").fillna(1.0).to_numpy(float)
        ok &= mn >= 1.0
    if "injury_status" in d.columns:
        inj = d["injury_status"].astype(str).str.strip().str.lower().to_numpy()
        ok &= ~np.isin(inj, ["out", "dnp"])
    idx = np.where(ok)[0]
    base = {"label": label, "edge_min": edge_min, "n_eligible": int(len(idx)),
            "trades": 0, "games": 0, "et_dates": 0, "total_stake": 0.0, "total_profit": 0.0,
            "mean_profit": None, "roi": None, "ci_gid": None, "ci_date": None,
            "p_gid": None, "p_date": None, "p_raw": None,
            "fee": "ceil(0.07*p*(1-p)*100)/100", "spread_max": 0.05}
    if len(idx) == 0:
        return base
    ev_y = p[idx] - ya[idx] - fee_ceil(ya[idx])
    ev_n = (1.0 - p[idx]) - na[idx] - fee_ceil(na[idx])
    choose_yes = ev_y >= ev_n
    edge = np.maximum(ev_y, ev_n)
    sel = edge >= edge_min
    j = idx[sel]
    if len(j) == 0:
        return base
    ask = np.where(choose_yes[sel], ya[j], na[j])
    hit = np.where(choose_yes[sel], y[j], 1.0 - y[j])
    fee = fee_ceil(ask)
    profit = hit - ask - fee
    cost = ask + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    g = d["gid"].astype(str).to_numpy()[j] if "gid" in d.columns else np.arange(len(j)).astype(str)
    dt = d["date"].astype(str).to_numpy()[j] if "date" in d.columns else np.arange(len(j)).astype(str)
    bg = boot_roi_zero(profit, cost, g, seed + 1)
    bd = boot_roi_zero(profit, cost, dt, seed + 2)
    ps = [x for x in [bg.get("p"), bd.get("p")] if x is not None]
    out = dict(base)
    out.update({
        "trades": int(len(j)), "games": int(pd.Series(g).nunique()), "et_dates": int(pd.Series(dt).nunique()),
        "total_stake": float(cost.sum()), "total_profit": float(profit.sum()),
        "mean_profit": float(np.mean(profit)), "roi": roi,
        "ci_gid": bg["ci"], "ci_date": bd["ci"], "p_gid": bg.get("p"), "p_date": bd.get("p"),
        "p_raw": max(ps) if ps else None,
    })
    return out

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", default=os.environ.get("AGENT37_INPUT_DIR", "."))
    ap.add_argument("--output-dir", default=os.environ.get("AGENT37_OUTPUT_DIR", "."))
    args = ap.parse_args()
    IN = Path(args.input_dir)
    OUT = Path(args.output_dir)
    OUT.mkdir(parents=True, exist_ok=True)
    log(f"loading panels from {IN} B={B}")

    hn = pd.read_parquet(IN / "hist_nba_props_panel.parquet")
    hct = pd.read_parquet(IN / "hist_ncaab_totals_panel.parquet")
    hnt = pd.read_parquet(IN / "hist_nba_totals_panel.parquet")
    if "line" not in hnt.columns and "close_line" in hnt.columns:
        hnt["line"] = hnt["close_line"]
    for c in ["yes_ask", "no_ask"]:
        if c not in hnt.columns:
            hnt[c] = np.nan
    if "spread_proxy" not in hnt.columns:
        hnt["spread_proxy"] = 0.0
    if "market_width" not in hnt.columns:
        hnt["market_width"] = 0.0
    f3 = pd.read_parquet(IN / "f3_panel_feat.parquet")
    # Fill missing ESPN gid for unmatched Dec-2026 NCAAB Kalshi games with the
    # stable game_key so every row belongs to a real game cluster.
    if "gid" in f3.columns and "game_key" in f3.columns:
        _miss = f3["gid"].isna() | (f3["gid"].astype(str).str.strip().isin(["", "nan", "None"]))
        f3.loc[_miss, "gid"] = f3.loc[_miss, "game_key"].astype(str)
    for x in (hn, hct, hnt, f3):
        if "gid" in x.columns:
            x["gid"] = x["gid"].astype(str)
        if "date" in x.columns:
            x["date"] = x["date"].astype(str).str[:10]
            # Exclude Nov 28-29 from all fitting and scoring per fixed-split rule.
            x.drop(index=x.index[x["date"].str[5:10].isin(["11-28", "11-29"])], inplace=True)
        for c in ["market_width", "spread_proxy", "line", "p_market", "y", "yes_ask", "no_ask", "fee_ceil",
                  "es_early_n", "es_dev_total_close", "es_dev_total_prior", "es_dev_pace",
                  "es_dev_efg", "es_dev_tov", "es_dev_oreb"]:
            if c in x.columns:
                x[c] = pd.to_numeric(x[c], errors="coerce")
        if "es_early_n" in x.columns:
            x["es_early_n"] = x["es_early_n"].fillna(0).astype(float)
            x["later"] = (x["es_early_n"] > 0)
    log(f"loaded hn={len(hn)} hct={len(hct)} hnt={len(hnt)} f3={len(f3)}")

    data_audit = {
        "hist_nba_props_rows": int(len(hn)),
        "hist_nba_props_seasons": hn.groupby("season").size().to_dict(),
        "hist_nba_props_later_rows": int(hn.later.sum()),
        "hist_nba_props_later_gids": int(hn.loc[hn.later, "gid"].nunique()),
        "hist_ncaab_totals_rows": int(len(hct)),
        "hist_ncaab_totals_seasons": hct.groupby("season").size().to_dict(),
        "hist_ncaab_totals_later_rows": int(hct.later.sum()),
        "hist_nba_totals_rows": int(len(hnt)),
        "hist_nba_totals_seasons": hnt.groupby("season").size().to_dict(),
        "f3_rows_all": int(len(f3)),
        "f3_rows_by_sport": f3.groupby("sport").size().to_dict(),
        "f3_rows_by_series": f3.groupby("series").size().to_dict(),
        "f3_later_rows_by_sport": f3[f3.later].groupby("sport").size().to_dict(),
        "f3_panel_dates": int(f3["date"].nunique()),
        "f3_later_dates_nba_ncaab": int(f3[f3.sport.isin(["NBA", "NCAAB"]) & f3.later]["date"].nunique()),
        "f3_translated_used": 0,
        "f3_kxnbatotal_outcome_source": "box_all actual_total (results.jsonl has no KXNBATOTAL settlements)",
        "nov_28_29_excluded": True,
        "et_slate_dates": True,
    }

    NEW_FEATS = ["es_dev_total_close", "es_dev_total_prior", "es_dev_pace",
                 "es_dev_efg", "es_dev_tov", "es_dev_oreb", "es_early_n"]
    PRIMARY_FEATS = ["es_dev_total_close", "es_dev_pace"]

    ALL_TESTS = []
    CELL_RESULTS = {}
    FEATURE_RESULTS = []
    ROI_RESULTS = {}

    def subset_mask(df, subset):
        if subset == "LATER":
            return df["later"].to_numpy(bool) if "later" in df.columns else np.zeros(len(df), bool)
        return np.ones(len(df), dtype=bool)

    def cell_eval(cell_name, fold, train, test, primary_feats, discover_feats, roi_enabled, seed_base,
                  cat_col="market"):
        log(f"cell {cell_name}: train={len(train)} test={len(test)}")
        train = train.reset_index(drop=True)
        test = test.reset_index(drop=True)
        _, p_parent, coefs_parent, info_parent = fit_stack(train, test, [], cat_col=cat_col)
        _, p_cand, coefs_cand, info_cand = fit_stack(train, test, primary_feats, cat_col=cat_col)
        market = np.clip(pd.to_numeric(test["p_market"], errors="coerce").to_numpy(float), EPS, 1 - EPS)
        y = pd.to_numeric(test["y"], errors="coerce").to_numpy(float)
        out = {"cell": cell_name, "fold": fold, "n_train": int(len(train)), "n_test": int(len(test)),
               "primary_features": primary_feats, "model_info_parent": info_parent,
               "model_info_candidate": info_cand,
               "coefs_parent": coefs_parent, "coefs_candidate": coefs_cand,
               "subsets": {}, "roi": {}}
        # save full prediction arrays for combined use
        out["_pred_arrays"] = {"p_parent": p_parent, "p_cand": p_cand, "market": market, "y": y}
        for subset in ["FULL", "LATER"]:
            m = subset_mask(test, subset)
            if m.sum() < 50:
                out["subsets"][subset] = {"n": int(m.sum()), "note": "n<50"}
                continue
            ym = y[m]
            gm = test.loc[m, "gid"].astype(str).to_numpy()
            dm = test.loc[m, "date"].astype(str).to_numpy()
            models = {}
            for nm, pp in [("market", market), ("parent_stack", p_parent), ("es_stack", p_cand)]:
                models[nm] = {"brier": brier(ym, pp[m]), "logloss": logloss(ym, pp[m]),
                              "ece10": ece10(ym, pp[m]), "n": int(m.sum())}
            sub = {"n": int(m.sum()), "gids": int(pd.Series(gm).nunique()), "dates": int(pd.Series(dm).nunique()),
                   "models": models, "tests": []}
            # formal comparisons candidate vs market and vs parent
            tseed = seed_base + (101 if subset == "FULL" else 202)
            for base_nm, pbase in [("market", market), ("parent_stack", p_parent)]:
                for metric in ["brier", "logloss"]:
                    tseed += 37
                    t = compare_loss(ym, p_cand[m], pbase[m], gm, dm, tseed,
                                     f"{cell_name}:{subset}:es_stack_vs_{base_nm}", fold,
                                     f"es_stack_vs_{base_nm}", metric, subset)
                    sub["tests"].append(t)
                    ALL_TESTS.append(t)
            out["subsets"][subset] = sub
            # ROI for candidate (and parent for context)
            if roi_enabled:
                for nm, pp in [("es_stack", p_cand), ("parent_stack", p_parent), ("market", market)]:
                    for edge_min in [0.01, 0.0]:
                        r = trade_sim(test.loc[m].reset_index(drop=True), pp[m], edge_min=edge_min,
                                      seed=seed_base + (301 if subset == "FULL" else 302) + (0 if nm == "es_stack" else 7) + (11 if edge_min == 0.0 else 0),
                                      label=f"{cell_name}:{subset}:{nm}:e{edge_min}")
                        key_suffix = "" if edge_min == 0.01 else "_e0"
                        out["roi"][f"{subset}_{nm}{key_suffix}"] = r
                        if nm == "es_stack":
                            ROI_RESULTS[f"{cell_name}:{subset}:es_stack{key_suffix}"] = r
                            if r.get("trades", 0) > 0 and r.get("p_raw") is not None:
                                t = {"key": f"{cell_name}:{subset}:roi{key_suffix}", "fold": fold, "family": "roi",
                                     "metric": "roi_post_fee", "subset": subset, "d": r["roi"],
                                     "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                                     "p_gid": r["p_gid"], "p_date": r["p_date"], "p_raw": r["p_raw"],
                                     "n": r["trades"], "clusters_gid": r.get("games"),
                                     "clusters_date": r.get("et_dates"), "edge_min": edge_min}
                                ALL_TESTS.append(t)
        # Feature discovery (single-feature increment on LATER subset, vs parent stack)
        if discover_feats:
            m = subset_mask(test, "LATER")
            if m.sum() >= 50:
                ym = y[m]
                gm = test.loc[m, "gid"].astype(str).to_numpy()
                dm = test.loc[m, "date"].astype(str).to_numpy()
                for k, feat in enumerate(discover_feats):
                    if feat not in test.columns or feat not in train.columns:
                        continue
                    cov_tr = float(pd.to_numeric(train[feat], errors="coerce").notna().mean())
                    cov_te = float(pd.to_numeric(test.loc[m, feat], errors="coerce").notna().mean())
                    if cov_tr < 0.02 or cov_te < 0.02:
                        continue
                    _, p_feat, coefs_feat, info_feat = fit_stack(train, test, [feat], cat_col=cat_col)
                    fr = {"cell": cell_name, "fold": fold, "feature": feat, "subset": "LATER",
                          "n_train": int(len(train)), "n_test": int(m.sum()),
                          "coverage_train": cov_tr, "coverage_test": cov_te,
                          "coefficient": coefs_feat.get(f"_f_{feat}"),
                          "brier_parent": brier(ym, p_parent[m]),
                          "brier_candidate": brier(ym, p_feat[m]),
                          "logloss_parent": logloss(ym, p_parent[m]),
                          "logloss_candidate": logloss(ym, p_feat[m]),
                          "tests": []}
                    for metric in ["brier", "logloss"]:
                        t = compare_loss(ym, p_feat[m], p_parent[m], gm, dm,
                                         seed_base + 700 + 13 * k,
                                         f"{cell_name}:LATER:feat:{feat}_vs_parent", fold,
                                         f"feat:{feat}_vs_parent", metric, "LATER")
                        fr["tests"].append(t)
                        ALL_TESTS.append(t)
                        fr[f"d_{metric}"] = t["d"]
                        fr[f"ci_gid_{metric}"] = t["ci_gid"]
                        fr[f"ci_date_{metric}"] = t["ci_date"]
                        fr[f"p_{metric}"] = t["p_raw"]
                    FEATURE_RESULTS.append(fr)
        CELL_RESULTS[cell_name] = out
        return out

    # ---- Historical fixed-split primary (NBA props) ----
    f1 = cell_eval("F1_NBA_PROPS", "F1",
                   hn[hn.season == "2023-24"], hn[hn.season == "2024-25"],
                   PRIMARY_FEATS, NEW_FEATS, True, SEED + 1000, cat_col="market")
    f2 = cell_eval("F2_NBA_PROPS", "F2",
                   hn[hn.season.isin(["2023-24", "2024-25"])], hn[hn.season == "2025-26"],
                   PRIMARY_FEATS, NEW_FEATS, True, SEED + 2000, cat_col="market")
    # ---- Secondary historical totals (not fixed F1/F2 because 2023-24 missing) ----
    s1n = cell_eval("S1_NCAAB_TOTALS", "S1_NCAAB",
                    hct[hct.season == "2024-25"], hct[hct.season == "2025-26"],
                    PRIMARY_FEATS, ["es_dev_total_close", "es_dev_total_prior", "es_dev_pace", "es_early_n"],
                    True, SEED + 3000, cat_col="market")
    hnt_hist = hnt[hnt.season.isin(["2024-25", "2025-26"])].copy()
    s1b = cell_eval("S1_NBA_TOTALS", "S1_NBA",
                    hnt_hist[hnt_hist.season == "2024-25"], hnt_hist[hnt_hist.season == "2025-26"],
                    PRIMARY_FEATS, NEW_FEATS, False, SEED + 4000, cat_col="market")
    # ---- F3 frozen prior-season fits (Dec-2026 Kalshi) ----
    f3_nba_props = f3[(f3.sport == "NBA") & (f3.market != "total")].copy()
    f3_nba_tot = f3[f3.series == "KXNBATOTAL"].copy()
    f3_ncaab_tot = f3[f3.series == "KXNCAAMBTOTAL"].copy()
    c_f3_props = cell_eval("F3_NBA_PROPS", "F3",
                           hn, f3_nba_props, PRIMARY_FEATS, NEW_FEATS, True, SEED + 5000, cat_col="market")
    c_f3_btot = cell_eval("F3_NBA_TOTALS", "F3",
                          hnt_hist, f3_nba_tot, PRIMARY_FEATS, NEW_FEATS, True, SEED + 6000, cat_col="market")
    c_f3_ctot = cell_eval("F3_NCAAB_TOTALS", "F3",
                          hct, f3_ncaab_tot, PRIMARY_FEATS, NEW_FEATS, True, SEED + 7000, cat_col="market")

    # ---- F3 combined cell (NBA props + NBA totals + NCAAB totals) ----
    log("F3 combined cell")
    comb_parts = []
    for nm, src, cell in [("NBA_PROPS", f3_nba_props, c_f3_props),
                          ("NBA_TOTALS", f3_nba_tot, c_f3_btot),
                          ("NCAAB_TOTALS", f3_ncaab_tot, c_f3_ctot)]:
        pa = cell["_pred_arrays"]
        part = src.reset_index(drop=True)[["ticker", "series", "sport", "market", "gid", "date", "line",
                                            "p_market", "yes_ask", "no_ask", "y", "spread_proxy",
                                            "injury_status", "es_early_n", "later"]].copy()
        part["p_parent"] = pa["p_parent"]
        part["p_cand"] = pa["p_cand"]
        part["market"] = pa["market"]
        part["part"] = nm
        comb_parts.append(part)
    comb = pd.concat(comb_parts, ignore_index=True, sort=False)
    comb_out = {"cell": "F3_COMBINED", "fold": "F3", "n_test": int(len(comb)), "subsets": {}, "roi": {}}
    for subset in ["FULL", "LATER"]:
        m = subset_mask(comb, subset)
        ym = comb.loc[m, "y"].to_numpy(float)
        gm = comb.loc[m, "gid"].astype(str).to_numpy()
        dm = comb.loc[m, "date"].astype(str).to_numpy()
        models = {}
        for nm, col in [("market", "market"), ("parent_stack", "p_parent"), ("es_stack", "p_cand")]:
            pp = comb.loc[m, col].to_numpy(float)
            models[nm] = {"brier": brier(ym, pp), "logloss": logloss(ym, pp), "ece10": ece10(ym, pp),
                          "n": int(m.sum())}
        sub = {"n": int(m.sum()), "gids": int(pd.Series(gm).nunique()),
               "dates": int(pd.Series(dm).nunique()), "models": models, "tests": [],
               "by_part": comb.loc[m].groupby("part").size().to_dict()}
        tseed = SEED + 8001 + (101 if subset == "FULL" else 202)
        for base_nm, bcol in [("market", "market"), ("parent_stack", "p_parent")]:
            for metric in ["brier", "logloss"]:
                tseed += 37
                t = compare_loss(ym, comb.loc[m, "p_cand"].to_numpy(float),
                                 comb.loc[m, bcol].to_numpy(float), gm, dm, tseed,
                                 f"F3_COMBINED:{subset}:es_stack_vs_{base_nm}", "F3",
                                 f"es_stack_vs_{base_nm}", metric, subset)
                sub["tests"].append(t)
                ALL_TESTS.append(t)
        comb_out["subsets"][subset] = sub
        # ROI
        for nm, col in [("es_stack", "p_cand"), ("parent_stack", "p_parent"), ("market", "market")]:
            for edge_min in [0.01, 0.0]:
                r = trade_sim(comb.loc[m].reset_index(drop=True), comb.loc[m, col].to_numpy(float), edge_min=edge_min,
                              seed=SEED + 9001 + (301 if subset == "FULL" else 302) + (0 if nm == "es_stack" else 7) + (11 if edge_min == 0.0 else 0),
                              label=f"F3_COMBINED:{subset}:{nm}:e{edge_min}")
                key_suffix = "" if edge_min == 0.01 else "_e0"
                comb_out["roi"][f"{subset}_{nm}{key_suffix}"] = r
                if nm == "es_stack":
                    ROI_RESULTS[f"F3_COMBINED:{subset}:es_stack{key_suffix}"] = r
                    if r.get("trades", 0) > 0 and r.get("p_raw") is not None:
                        t = {"key": f"F3_COMBINED:{subset}:roi{key_suffix}", "fold": "F3", "family": "roi",
                             "metric": "roi_post_fee", "subset": subset, "d": r["roi"],
                             "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                             "p_gid": r["p_gid"], "p_date": r["p_date"], "p_raw": r["p_raw"],
                             "n": r["trades"], "clusters_gid": r.get("games"), "clusters_date": r.get("et_dates"),
                             "edge_min": edge_min}
                        ALL_TESTS.append(t)
    CELL_RESULTS["F3_COMBINED"] = comb_out

    # ---- Global BH/Holm multiplicity across all tests ----
    pvals = [t.get("p_raw") for t in ALL_TESTS]
    qs = bh_adjust(pvals)
    hps = holm_adjust(pvals)
    for t, qv, hpv in zip(ALL_TESTS, qs, hps):
        t["q_bh_global"] = qv
        t["p_holm_global"] = hpv
    # ROI-only BH as well for reporting
    roi_idx = [i for i, t in enumerate(ALL_TESTS) if t.get("family") == "roi"]
    roi_p = [ALL_TESTS[i].get("p_raw") for i in roi_idx]
    roi_q = bh_adjust(roi_p)
    for i, qv in zip(roi_idx, roi_q):
        ALL_TESTS[i]["q_bh_roi_only"] = qv
    mult = {
        "n_tests": int(len(ALL_TESTS)),
        "n_score_tests": int(sum(1 for t in ALL_TESTS if t.get("family") != "roi")),
        "n_roi_tests": int(len(roi_idx)),
        "bh_q_le_0_05": int(sum(1 for t in ALL_TESTS if (t.get("q_bh_global") or 1.0) <= 0.05)),
        "holm_q_le_0_05": int(sum(1 for t in ALL_TESTS if (t.get("p_holm_global") or 1.0) <= 0.05)),
        "bh_q_le_0_05_score": int(sum(1 for t in ALL_TESTS if t.get("family") != "roi" and (t.get("q_bh_global") or 1.0) <= 0.05)),
        "bh_q_le_0_05_roi": int(sum(1 for i in roi_idx if (ALL_TESTS[i].get("q_bh_global") or 1.0) <= 0.05)),
    }

    def find_test(key, metric):
        for t in ALL_TESTS:
            if t.get("key") == key and t.get("metric") == metric:
                return t
        return None

    def score_cell_pass(cell_name, subset, base="market"):
        key = f"{cell_name}:{subset}:es_stack_vs_{base}"
        out = {}
        for metric in ["brier", "logloss"]:
            t = find_test(key, metric)
            if t is None or t.get("d") is None:
                out[metric] = {"pass": False, "reason": "missing"}
                continue
            cg = t.get("ci_gid") or [None, None]
            cd = t.get("ci_date") or [None, None]
            ok = bool(t["d"] < 0 and cg[1] is not None and cd[1] is not None and
                      cg[1] < 0 and cd[1] < 0 and
                      t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05)
            out[metric] = {"pass": ok, "d": t["d"], "ci_gid": cg, "ci_date": cd,
                           "p_raw": t.get("p_raw"), "q_bh": t.get("q_bh_global")}
        out["any_pass"] = bool(out["brier"].get("pass") or out["logloss"].get("pass"))
        return out

    def roi_cell_pass(cell_name, subset="FULL"):
        r = ROI_RESULTS.get(f"{cell_name}:{subset}:es_stack")
        if r is None:
            return {"pass": False, "reason": "no_roi_cell"}
        if r.get("trades", 0) < 50 or r.get("roi") is None:
            return {"pass": False, "reason": "trades_or_roi_missing", "trades": r.get("trades"),
                    "roi": r.get("roi")}
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        rt = None
        for t in ALL_TESTS:
            if t.get("key") == f"{cell_name}:{subset}:roi" and t.get("metric") == "roi_post_fee":
                rt = t
                break
        q = rt.get("q_bh_global") if rt else None
        ok = bool(r["roi"] > 0 and cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                  q is not None and q <= 0.05)
        return {"pass": ok, "trades": r["trades"], "roi": r["roi"], "ci_gid": cg, "ci_date": cd,
                "q_bh": q, "total_stake": r["total_stake"], "total_profit": r["total_profit"]}

    score_gates = {
        "F1_NBA_PROPS_LATER": score_cell_pass("F1_NBA_PROPS", "LATER", "market"),
        "F2_NBA_PROPS_LATER": score_cell_pass("F2_NBA_PROPS", "LATER", "market"),
        "F3_COMBINED_LATER": score_cell_pass("F3_COMBINED", "LATER", "market"),
        "F1_NBA_PROPS_FULL": score_cell_pass("F1_NBA_PROPS", "FULL", "market"),
        "F2_NBA_PROPS_FULL": score_cell_pass("F2_NBA_PROPS", "FULL", "market"),
        "F3_COMBINED_FULL": score_cell_pass("F3_COMBINED", "FULL", "market"),
        "F1_NBA_PROPS_LATER_vs_parent": score_cell_pass("F1_NBA_PROPS", "LATER", "parent_stack"),
        "F2_NBA_PROPS_LATER_vs_parent": score_cell_pass("F2_NBA_PROPS", "LATER", "parent_stack"),
        "F3_COMBINED_LATER_vs_parent": score_cell_pass("F3_COMBINED", "LATER", "parent_stack"),
    }
    roi_gates = {
        "F1_FULL": roi_cell_pass("F1_NBA_PROPS", "FULL"),
        "F2_FULL": roi_cell_pass("F2_NBA_PROPS", "FULL"),
        "F3_FULL": roi_cell_pass("F3_COMBINED", "FULL"),
        "F1_LATER": roi_cell_pass("F1_NBA_PROPS", "LATER"),
        "F2_LATER": roi_cell_pass("F2_NBA_PROPS", "LATER"),
        "F3_LATER": roi_cell_pass("F3_COMBINED", "LATER"),
    }
    score_pass = bool(all(score_gates[k]["any_pass"] for k in
                          ["F1_NBA_PROPS_LATER", "F2_NBA_PROPS_LATER", "F3_COMBINED_LATER"]))
    score_pass_full = bool(all(score_gates[k]["any_pass"] for k in
                               ["F1_NBA_PROPS_FULL", "F2_NBA_PROPS_FULL", "F3_COMBINED_FULL"]))
    roi_pass_full = bool(all(roi_gates[k]["pass"] for k in ["F1_FULL", "F2_FULL", "F3_FULL"]))
    roi_pass_later = bool(all(roi_gates[k]["pass"] for k in ["F1_LATER", "F2_LATER", "F3_LATER"]))

    gates = {
        "score_pass_primary_later_vs_market": score_pass,
        "score_pass_full_vs_market": score_pass_full,
        "roi_pass_full": roi_pass_full,
        "roi_pass_later": roi_pass_later,
        "deployable_fix_candidate": bool(score_pass or score_pass_full),
        "edge_candidate": bool((score_pass or score_pass_full) and roi_pass_full),
        "score_gates": score_gates,
        "roi_gates": roi_gates,
        "ncaab_fixed_f1_f2": "INCONCLUSIVE: fs_parlay_legs NCAAB game markets start 2024-25 (no 2023-24 market rows)",
        "nba_totals_fixed_f1_f2": "INCONCLUSIVE: game_snapshots NBA closing totals start 2024-10-22 (no 2023-24 closing total lines)",
        "nhl_early_slate": "INCONCLUSIVE: no NHL game start-time/score early-slate table in required derived inputs",
    }

    # ---- Compact OOS predictions (required output artifact) ----
    pred_rows = []
    def add_preds(df, p_model, p_parent, fold, subset_label="", f3=False):
        z = pd.DataFrame({
            "fold": fold,
            "date": df["date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "sport": df["sport"].astype(str).to_numpy() if "sport" in df.columns else "",
            "market": df["market"].astype(str).to_numpy() if "market" in df.columns else "",
            "line": pd.to_numeric(df["line"], errors="coerce").to_numpy(float),
            "p_model": np.asarray(p_model, float),
            "p_market": pd.to_numeric(df["p_market"], errors="coerce").to_numpy(float),
            "p_b1": pd.to_numeric(df["p_market"], errors="coerce").to_numpy(float),
            "kalshi_mid": (pd.to_numeric(df["p_market"], errors="coerce").to_numpy(float) if f3 else np.nan),
            "ask": pd.to_numeric(df.get("yes_ask", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float),
            "yes_ask": pd.to_numeric(df.get("yes_ask", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float),
            "no_ask": pd.to_numeric(df.get("no_ask", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float),
            "outcome": pd.to_numeric(df["y"], errors="coerce").to_numpy(float),
            "early_n": pd.to_numeric(df.get("es_early_n", pd.Series(0, index=df.index)), errors="coerce").fillna(0).to_numpy(int),
            "later": (pd.to_numeric(df.get("es_early_n", pd.Series(0, index=df.index)), errors="coerce").fillna(0).to_numpy(float) > 0).astype(int),
            "p_parent": np.asarray(p_parent, float),
        })
        pred_rows.append(z)
    # F1/F2 test predictions
    for cell_name, fold_name, test in [
        ("F1_NBA_PROPS", "F1", hn[hn.season == "2024-25"]),
        ("F2_NBA_PROPS", "F2", hn[hn.season == "2025-26"]),
        ("S1_NCAAB_TOTALS", "S1_NCAAB", hct[hct.season == "2025-26"]),
        ("S1_NBA_TOTALS", "S1_NBA", hnt_hist[hnt_hist.season == "2025-26"]),
    ]:
        pa = CELL_RESULTS[cell_name]["_pred_arrays"]
        test_r = test.reset_index(drop=True)
        if "sport" not in test_r.columns:
            test_r["sport"] = "NCAAB" if "NCAAB" in cell_name else "NBA"
        if "market" not in test_r.columns:
            test_r["market"] = "total"
        add_preds(test_r, pa["p_cand"], pa["p_parent"], fold_name)
    # F3 group predictions
    for cell_name, src in [("F3_NBA_PROPS", f3_nba_props), ("F3_NBA_TOTALS", f3_nba_tot),
                           ("F3_NCAAB_TOTALS", f3_ncaab_tot)]:
        pa = CELL_RESULTS[cell_name]["_pred_arrays"]
        add_preds(src.reset_index(drop=True), pa["p_cand"], pa["p_parent"], "F3", f3=True)
    preds = pd.concat(pred_rows, ignore_index=True, sort=False)
    preds.to_csv(OUT / "preds_primary.csv", index=False)
    log(f"wrote preds_primary rows={len(preds)}")

    # ---- Frozen-evaluator input: F3 combined LATER (primary forward cell) ----
    comb["p_cand"] = pd.to_numeric(comb["p_cand"], errors="coerce")
    comb["p_parent"] = pd.to_numeric(comb["p_parent"], errors="coerce")
    later = comb[comb.later].reset_index(drop=True)
    froz = pd.DataFrame({
        "outcome": later["y"].astype(int).to_numpy(),
        "p_market": later["yes_ask"].to_numpy(float),
        "p_model": later["p_cand"].to_numpy(float),
        "date": later["date"].astype(str).to_numpy(),
        "gid": later["gid"].astype(str).to_numpy(),
        "split": "F3",
    })
    froz = froz[froz["outcome"].isin([0, 1]) & (froz["p_market"] > 0) & (froz["p_market"] < 1)].reset_index(drop=True)
    froz.to_csv(OUT / "f3_primary_preds.csv", index=False)
    log(f"wrote f3_primary_preds rows={len(froz)} dates={froz.date.nunique()} gids={froz.gid.nunique()}")

    # strip private arrays from cell results before JSON
    for k in list(CELL_RESULTS.keys()):
        CELL_RESULTS[k].pop("_pred_arrays", None)

    results = {
        "study": "FBQ-791",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runtime_s": time.time() - T0,
        "bootstrap_B": B,
        "seed": SEED,
        "data_audit": data_audit,
        "feature_definitions": {
            "es_dev_total_close": "mean over completed earlier same-ET-slate games of (actual game total - closing total line [prior expectation fallback when closing line absent])",
            "es_dev_total_prior": "mean over earlier games of (actual total - strictly-prior team scoring expectation)",
            "es_dev_pace": "mean over earlier games of (actual possessions-based pace - strictly-prior team pace expectation)",
            "es_dev_efg": "mean over earlier games of (actual eFG% - strictly-prior team eFG%)",
            "es_dev_tov": "mean over earlier games of (actual turnover rate - strictly-prior team turnover rate)",
            "es_dev_oreb": "mean over earlier games of (actual offensive rebound rate - strictly-prior team ORB rate)",
            "es_early_n": "count of same-ET-slate games whose tip+2.5h <= target decision time",
        },
        "cells": CELL_RESULTS,
        "feature_discovery": FEATURE_RESULTS,
        "roi": ROI_RESULTS,
        "tests": ALL_TESTS,
        "multiplicity": mult,
        "gates": gates,
    }
    with open(OUT / "analysis_results.json", "w", encoding="utf-8") as fh:
        json.dump(clean(results), fh, indent=1, allow_nan=False)
    log(f"wrote analysis_results.json tests={len(ALL_TESTS)} score_pass={score_pass} score_pass_full={score_pass_full} roi_pass_full={roi_pass_full}")

if __name__ == "__main__":
    main()
