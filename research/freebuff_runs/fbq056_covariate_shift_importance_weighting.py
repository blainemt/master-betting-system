#!/usr/bin/env python3
"""FBQ-056: covariate-shift correction — classifier density-ratio importance weighting.

Research only. Reads existing parquet files in research/freebuff_runs/. Writes only under
research/freebuff_runs/. No SQLite, no network, no live models, no betting APIs.

Method
------
Per walk-forward season fold we fit a LightGBM domain classifier that separates
train-season rows from test-season rows on PREGAME features only (no hit/actual,
no f_p_model/f_p_market). Out-of-fold P(target|x) gives density-ratio weights
w = e/(1-e) * n_src/n_tgt for the source rows (clipped, renormalised, ESS reported).
A market-offset outcome model (LightGBM with init_score=logit(ask)) plus a Platt
calibrator is fit twice on the same source rows — unweighted and importance-weighted —
and evaluated OOS on the test season. Secondary: Dec 1-16 2026 real Kalshi asks as the
target domain, zero refit on Dec labels.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")
import sys
import json
import time
import math
import gc
import subprocess
import warnings
import zlib

import numpy as np
import pandas as pd
from scipy.special import expit, logit as sp_logit
import lightgbm as lgb
from sklearn.model_selection import StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402  (import only; never edited)

STUDY = "FBQ-056"
SEED = 20261217
B = 1000                      # bootstrap draws (>= 1000 required)
DOMAIN_CAP = 150000           # max rows per domain-classifier fit (RAM-safe on this box)
DOMAIN_ROUNDS = 80
OUT_ROUNDS = 120
K_DOMAIN = 3
EDGE_MARGIN = 0.02            # pre-registered ROI@2pp selection rule
EXCLUDED_DATES = ["2026-11-28", "2026-11-29"]
START = time.time()

JSON_PATH = os.path.join(HERE, "fbq056_covariate_shift_importance_weighting.json")
MD_PATH = os.path.join(HERE, "fbq056_covariate_shift_importance_weighting.md")
PRED_PATH = os.path.join(HERE, "fbq056_covariate_shift_importance_weighting_preds.csv")
CLAIMS_PATH = os.path.join(HERE, "fbq056_headline_claims.json")
LOG_PATH = os.path.join(HERE, "fbq056_run.log")
WORK = os.path.join(HERE, "fbq056_work")
os.makedirs(WORK, exist_ok=True)

# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------
def log(*a):
    msg = time.strftime("%H:%M:%S") + " " + " ".join(str(x) for x in a)
    print(msg, flush=True)
    with open(LOG_PATH, "a") as f:
        f.write(msg + "\n")


def elapsed():
    return time.time() - START


def jdump(obj, path):
    def conv(o):
        if isinstance(o, dict):
            return {str(k): conv(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [conv(v) for v in o]
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            o = float(o)
        if isinstance(o, float) and not math.isfinite(o):
            return None
        return o
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(conv(obj), f, indent=2, allow_nan=False)
    os.replace(tmp, path)


def kalshi_fee(a):
    """Exact Kalshi taker fee per $1-face contract: ceil(7*a*(1-a))/100 dollars."""
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def lg(p):
    return sp_logit(np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5))


def build_matrix(df, feats):
    X = np.empty((len(df), len(feats)), dtype=np.float32)
    for j, c in enumerate(feats):
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=np.float32)
        else:
            v = np.full(len(df), np.nan, dtype=np.float32)
        X[:, j] = v
    return X


def _fill_block(X, off, parent, idx, feats):
    """Write parent rows `idx` into X[off:off+len(idx)] without copying the frame."""
    n = len(idx)
    for j, c in enumerate(feats):
        if c not in parent.columns:
            X[off:off + n, j] = np.nan
            continue
        col = parent[c]
        try:
            v = col.to_numpy(dtype=np.float32, copy=False)
        except (TypeError, ValueError):
            v = pd.to_numeric(col, errors="coerce").to_numpy(dtype=np.float32)
        X[off:off + n, j] = v[idx]


def build_all(src_parent, src_idx, test_parent, test_idx, feats):
    """Single pre-allocated matrix [source rows; test rows] (no intermediate copies)."""
    n_s, n_t = len(src_idx), len(test_idx)
    X = np.empty((n_s + n_t, len(feats)), dtype=np.float32)
    _fill_block(X, 0, src_parent, src_idx, feats)
    _fill_block(X, n_s, test_parent, test_idx, feats)
    return X


def ess(w):
    w = np.asarray(w, float)
    s = w.sum()
    return float(s * s / (w * w).sum()) if (w * w).sum() > 0 else 0.0


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    m = len(p)
    q_bh = np.full(m, np.nan)
    p_holm = np.full(m, np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return p_holm, q_bh
    order = ok[np.argsort(p[ok], kind="mergesort")]
    mm = len(ok)
    ranked = p[order] * mm / np.arange(1, mm + 1)
    for i in range(mm - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q_bh[order] = np.clip(ranked, 0, 1)
    adj = p[order] * (mm - np.arange(0, mm))
    adj = np.maximum.accumulate(adj)
    p_holm[order] = np.clip(adj, 0, 1)
    return p_holm, q_bh


# --------------------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------------------
MK_MAP = {
    "ast": "assists", "pts": "points", "reb": "rebounds", "tpm": "threes",
    "player_points": "points", "player_receptions": "receptions",
    "player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds",
    "player_shots_on_goal": "sog",
}

LEAK_COLS = ["actual", "f_p_model", "f_p_market"]
# columns never needed downstream: skipped at read time to keep the resident set small
PANEL_DROP_READ = ["leg_id", "raw_season", "entity", "actual", "f_alt_line",
                   "f_p_model", "f_p_market"]
FWD_DROP_READ = ["raw_season", "entity", "f_p_model"]


def _read_parquet(path, drop):
    import pyarrow.parquet as pq
    names = [c for c in pq.read_schema(path).names if c not in drop]
    return pd.read_parquet(path, columns=names)


def load_data():
    panel = _read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), PANEL_DROP_READ)
    fwd = _read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"), FWD_DROP_READ)
    audit = {"panel_rows_raw": int(len(panel)), "forward_rows_raw": int(len(fwd))}

    panel = panel[panel.hit.isin([0, 1])].copy()
    fwd = fwd[fwd.hit.isin([0, 1])].copy()
    audit["dropped_nonbinary_hit"] = {"panel": int(audit["panel_rows_raw"] - len(panel)),
                                      "forward": int(audit["forward_rows_raw"] - len(fwd))}

    n_before = len(fwd)
    fwd = fwd[~fwd.date.astype(str).isin(EXCLUDED_DATES)].copy()
    audit["dropped_excluded_dates_2026_11_28_29"] = int(n_before - len(fwd))

    for name, d in (("panel", panel), ("forward", fwd)):
        bad = ~(np.isfinite(d.ask.to_numpy(dtype=float)) & np.isfinite(d.fair.to_numpy(dtype=float))
                & (d.ask.to_numpy(dtype=float) > 0) & (d.ask.to_numpy(dtype=float) < 1))
        audit.setdefault("dropped_invalid_price", {})[name] = int(bad.sum())
    panel = panel[np.isfinite(panel.ask.to_numpy(dtype=float)) & np.isfinite(panel.fair.to_numpy(dtype=float))
                  & (panel.ask.to_numpy(dtype=float) > 0) & (panel.ask.to_numpy(dtype=float) < 1)].copy()
    fwd = fwd[np.isfinite(fwd.ask.to_numpy(dtype=float)) & np.isfinite(fwd.fair.to_numpy(dtype=float))
              & (fwd.ask.to_numpy(dtype=float) > 0) & (fwd.ask.to_numpy(dtype=float) < 1)].copy()
    audit["panel_rows_used"] = int(len(panel))
    audit["forward_rows_used"] = int(len(fwd))

    # market harmonisation across panel (historical) and forward (Kalshi ask) naming
    for d in (panel, fwd):
        d["market_n"] = d.market.astype(str).map(lambda m: MK_MAP.get(m, m))
    vocab = sorted(set(panel.market_n) | set(fwd.market_n))
    mk_code = {m: i for i, m in enumerate(vocab)}
    sp_vocab = sorted(set(panel.sport.astype(str)) | set(fwd.sport.astype(str)))
    sp_code = {s: i for i, s in enumerate(sp_vocab)}
    for d in (panel, fwd):
        d["market_code"] = d.market_n.map(mk_code).astype(np.float32)
        d["sport_code"] = d.sport.astype(str).map(sp_code).astype(np.float32)
        d["side_yes"] = (d.side.astype(str).str.upper() == "YES").astype(np.float32)
        d["month"] = pd.to_numeric(d.date.astype(str).str.slice(5, 7), errors="coerce").astype(np.float32)
        d["logit_ask"] = lg(d.ask.to_numpy(dtype=float)).astype(np.float32)

    # player-skill covariate for the forward folds (panel-only, all strictly pre-decision).
    # Built without panel.assign() — a full-frame copy used to add ~300 MB of RSS here.
    pk = pd.Index(panel["player_key"].astype(str).str.lower().to_numpy())
    skill = pd.Series(panel["f_mean"].to_numpy(), index=pk).groupby(level=0).median()
    panel["player_skill"] = pk.map(skill).to_numpy(dtype=np.float32)
    fwd["player_skill"] = pd.Index(
        fwd["player_key"].astype(str).str.lower().to_numpy()).map(skill).to_numpy(dtype=np.float32)
    match_idx = pd.Index(fwd["player_key"].astype(str).str.lower().to_numpy())
    del pk

    audit["market_vocab"] = vocab
    audit["sport_vocab"] = sp_vocab
    audit["forward_player_key_match_frac"] = float(match_idx.isin(set(skill.index)).mean())
    audit["player_skill_nan_frac_panel"] = float(panel["player_skill"].isna().mean())
    audit["player_skill_nan_frac_forward"] = float(fwd["player_skill"].isna().mean())
    del match_idx
    ps = panel.groupby(["season", "price_source"], observed=True).size().unstack(fill_value=0)
    audit["price_source_by_season"] = {str(k): {str(kk): int(vv) for kk, vv in v.items()}
                                       for k, v in ps.to_dict().items()}
    audit["forward_price_source"] = {str(k): int(v) for k, v in fwd.price_source.value_counts().items()}
    audit["forward_date_min"], audit["forward_date_max"] = str(fwd.date.min()), str(fwd.date.max())
    audit["panel_date_min"], audit["panel_date_max"] = str(panel.date.min()), str(panel.date.max())
    audit["leakage_columns_excluded"] = LEAK_COLS
    audit["leakage_note"] = ("actual/hit are targets; f_p_model/f_p_market excluded (may be fit on later data); "
                             "all remaining f_* are pregame rolling/schedule/context features audited in FBQ-040.")
    audit["excluded_dates_rule"] = EXCLUDED_DATES
    audit["n_forward_excluded_dates_used"] = 0
    ov = {}
    seas = ["2023-24", "2024-25", "2025-26"]
    for i, a in enumerate(seas):
        for b in seas[i + 1:]:
            ov[f"{a}_vs_{b}"] = int(len(set(panel.loc[panel.season == a, "gid"].astype(str))
                                         & set(panel.loc[panel.season == b, "gid"].astype(str))))
    ov["panel_vs_forward"] = int(len(set(panel.gid.astype(str)) & set(fwd.gid.astype(str))))
    audit["gid_overlap"] = ov

    # ---- RAM hygiene: this box OOMs above ~1.6 GB, so shrink resident footprint ----
    drop_cols = [c for c in ("leg_id", "entity", "raw_season", "actual", "f_p_model",
                             "f_p_market", "f_alt_line", "player_key")
                 if c in panel.columns]
    fwd_drop = [c for c in drop_cols if c in fwd.columns]
    panel = panel.drop(columns=drop_cols)
    fwd = fwd.drop(columns=fwd_drop)
    audit["columns_dropped_for_ram"] = drop_cols
    for d in (panel, fwd):
        for c in d.columns:
            dt = d[c].dtype
            if dt == object or pd.api.types.is_string_dtype(dt):
                try:
                    d[c] = d[c].astype("category")
                except (TypeError, ValueError):
                    pass
    gc.collect()
    audit["panel_deep_mb"] = int(panel.memory_usage(deep=True).sum() // 10**6)
    audit["forward_deep_mb"] = int(fwd.memory_usage(deep=True).sum() // 10**6)
    return panel, fwd, audit


BASE_FEATS = ["line", "alt_dist", "ask", "fair", "logit_ask", "side_yes",
              "market_code", "sport_code", "month"]
FEATS_F3 = BASE_FEATS + ["player_skill"]


def rich_feats(panel):
    return BASE_FEATS + [c for c in panel.columns
                         if c.startswith("f_") and c not in ("f_p_model", "f_p_market", "f_alt_line")]


# --------------------------------------------------------------------------------------
# domain classifier -> density-ratio weights
# --------------------------------------------------------------------------------------
def domain_weights(X_all, n_s, n_t, seed, cap=DOMAIN_CAP):
    """Cross-fitted LightGBM domain classifier.

    `X_all` is the caller-built stack of source rows (first n_s) and target rows
    (next n_t); the caller keeps ownership so no second full-size copy is made here.
    OOF P(target|x) is obtained by K-fold cross-fitting over the combined rows; each
    fit is capped at `cap` rows (all rows still receive an OOF prediction from a model
    that never trained on them).
    """
    y_all = np.concatenate([np.zeros(n_s), np.ones(n_t)]).astype(np.int32)
    params = dict(objective="binary", metric="auc", verbose=-1, seed=seed,
                  num_leaves=31, learning_rate=0.05, min_child_samples=100,
                  feature_fraction=0.8, lambda_l2=1.0, num_threads=4)
    oof = np.zeros(len(y_all), dtype=np.float64)
    skf = StratifiedKFold(K_DOMAIN, shuffle=True, random_state=seed)
    fit_sizes = []
    for tr, te in skf.split(X_all, y_all):
        if len(tr) > cap:
            rng = np.random.default_rng(seed + len(fit_sizes))
            tr = np.sort(rng.choice(tr, cap, replace=False))
        fit_sizes.append(int(len(tr)))
        d = lgb.Dataset(X_all[tr], label=y_all[tr], free_raw_data=False)
        m = lgb.train(params, d, num_boost_round=DOMAIN_ROUNDS)
        oof[te] = m.predict(X_all[te])
        del d, m
        gc.collect()
    auc = float(roc_auc_score(y_all, oof))
    e_s = np.clip(oof[:n_s], 1e-4, 1 - 1e-4)
    e_t = np.clip(oof[n_s:], 1e-4, 1 - 1e-4)
    prior = n_s / max(n_t, 1)
    w_raw = (e_s / (1.0 - e_s)) * prior
    q995 = float(np.quantile(w_raw, 0.995))
    w = np.minimum(w_raw, q995)
    w = w / w.mean()
    diag = {
        "domain_auc_oof": auc,
        "n_src": int(n_s), "n_tgt": int(n_t),
        "domain_fit_sizes": fit_sizes,
        "weight_clip_quantile": 0.995, "weight_clip_value_raw": q995,
        "frac_rows_clipped": float((w_raw > q995).mean()),
        "w_raw_quantiles": {str(q): float(np.quantile(w_raw, q))
                            for q in (0, 0.01, 0.25, 0.5, 0.75, 0.95, 0.99, 0.995, 1.0)},
        "w_quantiles": {str(q): float(np.quantile(w, q)) for q in (0, 0.5, 0.9, 0.99, 1.0)},
        "ess_raw": ess(w_raw), "ess_clipped": ess(w),
        "ess_frac_of_n": float(ess(w) / max(n_s, 1)),
        "tgt_mean_e_on_tgt": float(e_t.mean()),
    }
    del y_all, oof
    gc.collect()
    return w, diag


# --------------------------------------------------------------------------------------
# market-offset outcome model + Platt calibrator
# --------------------------------------------------------------------------------------
def fit_offset_model(X_src, y_src, ask_src, X_test, ask_test, weights, seed, rounds=OUT_ROUNDS):
    """LightGBM with init_score=logit(ask); returns raw and Platt-calibrated test probabilities."""
    base_s = lg(ask_src).astype(np.float32)
    base_t = lg(ask_test).astype(np.float32)
    params = dict(objective="binary", verbose=-1, seed=seed, num_leaves=31,
                  learning_rate=0.05, min_child_samples=200, feature_fraction=0.8,
                  bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, num_threads=4)
    out = {}
    for tag, w in (("uw", None), ("w", weights)):
        d = lgb.Dataset(X_src, label=y_src, init_score=base_s, weight=w, free_raw_data=False)
        m = lgb.train(params, d, num_boost_round=rounds)
        d_tr = base_s + m.predict(X_src, raw_score=True)
        d_te = base_t + m.predict(X_test, raw_score=True)
        p_raw_tr = expit(d_tr)
        p_raw_te = expit(d_te)
        # Platt calibrator on source (weighted when importance weights are used)
        z_tr = np.clip(lg(p_raw_tr), -20, 20).reshape(-1, 1)
        platt = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, random_state=seed)
        platt.fit(z_tr, y_src, sample_weight=w)
        z_te = np.clip(lg(p_raw_te), -20, 20).reshape(-1, 1)
        p_cal_te = platt.predict_proba(z_te)[:, 1]
        out[tag + "_raw"] = p_raw_te
        out[tag + "_cal"] = p_cal_te
        out[tag + "_platt_a"] = float(platt.intercept_[0])
        out[tag + "_platt_b"] = float(platt.coef_[0][0])
        del d, m, d_tr, d_te, p_raw_tr, z_tr, z_te
        gc.collect()
    return out


# --------------------------------------------------------------------------------------
# fold runner
# --------------------------------------------------------------------------------------
def run_fold(name, src_parent, src_idx, test_parent, test_idx, feats,
             train_seasons, test_label, price_note):
    n_s, n_t = len(src_idx), len(test_idx)
    log(f"--- FOLD {name}: train={train_seasons} test={test_label} "
        f"n_src={n_s} n_test={n_t} feats={len(feats)}")
    d_s = str(src_parent["date"].to_numpy()[src_idx].max())
    d_t = str(test_parent["date"].to_numpy()[test_idx].min())
    assert d_s < d_t, f"chronology {name}: {d_s} vs {d_t}"
    g_s = np.unique(src_parent["gid"].to_numpy()[src_idx])
    g_t = np.unique(test_parent["gid"].to_numpy()[test_idx])
    assert np.intersect1d(g_s, g_t, assume_unique=True).size == 0, f"gid overlap {name}"
    n_g_s, n_g_t = int(g_s.size), int(g_t.size)
    del g_s, g_t
    y_src = src_parent["hit"].to_numpy(dtype=np.int32)[src_idx]
    ask_src = src_parent["ask"].to_numpy(dtype=np.float64)[src_idx]
    ask_te = test_parent["ask"].to_numpy(dtype=np.float64)[test_idx]

    # one pre-allocated [source; test] matrix, then zero-copy views for both stages
    X_all = build_all(src_parent, src_idx, test_parent, test_idx, feats)
    X_src, X_te = X_all[:n_s], X_all[n_s:]
    t0 = time.time()
    w, ddiag = domain_weights(X_all, n_s, n_t, seed=SEED + zlib.crc32(name.encode()) % 10000)
    log(f"  domain done {time.time()-t0:.1f}s auc={ddiag['domain_auc_oof']:.4f} "
        f"ess={ddiag['ess_clipped']:.0f}/{ddiag['n_src']}")
    # covariate balance: unweighted vs weighted source vs target
    bal = {}
    for v in ("ask", "line", "alt_dist"):
        s = src_parent[v].to_numpy(dtype=float)[src_idx]
        t = test_parent[v].to_numpy(dtype=float)[test_idx]
        sw = float(np.average(s, weights=w))
        bal[v] = {"src_unweighted_mean": float(s.mean()),
                  "src_weighted_mean": sw,
                  "tgt_mean": float(t.mean()),
                  "src_unweighted_sd": float(s.std()),
                  "src_weighted_sd": float(np.sqrt(np.average((s - sw) ** 2, weights=w))),
                  "tgt_sd": float(t.std())}
    t0 = time.time()
    mod = fit_offset_model(X_src, y_src, ask_src, X_te, ask_te, w, seed=SEED + 7)
    log(f"  outcome models done {time.time()-t0:.1f}s "
        f"platt uw b={mod['uw_platt_b']:.3f} w b={mod['w_platt_b']:.3f}")
    sub = test_parent[["hit", "date", "gid", "sport", "season"]].iloc[test_idx]
    pred = pd.DataFrame({
        "outcome": sub["hit"].to_numpy(dtype=np.int32),
        "date": sub["date"].astype(str).to_numpy(),
        "gid": sub["gid"].astype(str).to_numpy(),
        "sport": sub["sport"].astype(str).to_numpy(),
        "season": sub["season"].astype(str).to_numpy(),
        "p_market": ask_te,
        "p_model": mod["w_cal"],
        "p_model_uw_cal": mod["uw_cal"],
        "p_model_uw_raw": mod["uw_raw"],
        "p_model_w_raw": mod["w_raw"],
        "p_model_ask": ask_te,
        "split": "test",
        "fold": name,
    })
    meta = {
        "fold": name, "train_seasons": train_seasons, "test_label": test_label,
        "n_train_rows": int(n_s), "n_eval_rows": int(n_t),
        "n_train_games": n_g_s, "n_eval_games": n_g_t,
        "train_max_date": d_s, "test_min_date": d_t,
        "test_max_date": str(test_parent["date"].to_numpy()[test_idx].max()),
        "gid_overlap_train_test": 0, "n_features": len(feats),
        "features": list(feats), "price_note": price_note,
        "domain": ddiag, "balance": bal,
        "platt": {"uw_a": mod["uw_platt_a"], "uw_b": mod["uw_platt_b"],
                  "w_a": mod["w_platt_a"], "w_b": mod["w_platt_b"]},
        "weight_mean_check": float(w.mean()),
    }
    del X_all, X_src, X_te, mod, y_src, ask_src, ask_te, w, sub
    gc.collect()
    return pred, meta


# --------------------------------------------------------------------------------------
# metrics + clustered bootstrap
# --------------------------------------------------------------------------------------
VARIANTS = ["ask", "uw_cal", "w_cal", "uw_raw", "w_raw"]
COL_OF = {"ask": "p_model_ask", "uw_cal": "p_model_uw_cal", "w_cal": "p_model",
          "uw_raw": "p_model_uw_raw", "w_raw": "p_model_w_raw"}


def ece_bins(p, y, bins=10):
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    n = np.bincount(idx, minlength=bins).astype(float)
    sp = np.bincount(idx, weights=p, minlength=bins)
    sy = np.bincount(idx, weights=y, minlength=bins)
    tot = n.sum()
    e, table = 0.0, []
    for b in range(bins):
        if n[b] <= 0:
            continue
        conf, acc = sp[b] / n[b], sy[b] / n[b]
        e += n[b] / tot * abs(acc - conf)
        table.append({"bin": "[%.1f,%.1f%s" % (edges[b], edges[b + 1], "]" if b == bins - 1 else ")"),
                      "n": int(n[b]), "mean_pred": round(float(conf), 6), "hit_rate": round(float(acc), 6)})
    return float(e), table


class ClusterBoot:
    """Paired cluster bootstrap over one clustering (game or date) for all slice statistics."""

    def __init__(self, y, pvars, ask, sels, codes, seed=SEED):
        self.y = np.asarray(y, float)
        self.pvars = {k: np.clip(np.asarray(v, float), 1e-6, 1 - 1e-6) for k, v in pvars.items()}
        self.ask = np.clip(np.asarray(ask, float), 1e-6, 1 - 1e-6)
        self.sels = {k: np.asarray(v, bool) for k, v in sels.items()}
        codes = np.asarray(codes)
        self.C = int(codes.max()) + 1
        self.n_c = np.bincount(codes, minlength=self.C).astype(np.float64)
        self.brier = {k: np.bincount(codes, weights=(p - self.y) ** 2, minlength=self.C)
                      for k, p in self.pvars.items()}
        self.ll = {k: np.bincount(codes, weights=-(self.y * np.log(p) + (1 - self.y) * np.log(1 - p)),
                                  minlength=self.C)
                   for k, p in self.pvars.items()}
        self.ece_n, self.ece_p, self.ece_y = {}, {}, {}
        edges = np.linspace(0, 1, 11)
        for k, p in self.pvars.items():
            idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
            flat = codes * 10 + idx
            self.ece_n[k] = np.bincount(flat, minlength=self.C * 10).reshape(self.C, 10)
            self.ece_p[k] = np.bincount(flat, weights=p, minlength=self.C * 10).reshape(self.C, 10)
            self.ece_y[k] = np.bincount(flat, weights=self.y, minlength=self.C * 10).reshape(self.C, 10)
        fee = kalshi_fee(self.ask)
        self.prof = {k: np.bincount(codes, weights=(self.y - self.ask - fee) * s, minlength=self.C)
                     for k, s in self.sels.items()}
        self.cap = {k: np.bincount(codes, weights=(self.ask + fee) * s, minlength=self.C)
                    for k, s in self.sels.items()}

    def draws(self, B=B, seed=SEED, chunk=100):
        rng = np.random.default_rng(seed)
        keys = ([f"brier_{k}" for k in self.pvars] + [f"ll_{k}" for k in self.pvars]
                + [f"ece_{k}" for k in self.pvars] + [f"roi_{k}" for k in self.sels])
        out = {k: np.full(B, np.nan) for k in keys}
        for s in range(0, B, chunk):
            b = min(chunk, B - s)
            counts = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C), size=b).astype(np.float64)
            N = counts @ self.n_c
            for k in self.pvars:
                out[f"brier_{k}"][s:s + b] = (counts @ self.brier[k]) / N
                out[f"ll_{k}"][s:s + b] = (counts @ self.ll[k]) / N
                Nm = counts @ self.ece_n[k]
                Pm = counts @ self.ece_p[k]
                Ym = counts @ self.ece_y[k]
                with np.errstate(divide="ignore", invalid="ignore"):
                    conf = np.where(Nm > 0, Pm / np.maximum(Nm, 1), 0.0)
                    acc = np.where(Nm > 0, Ym / np.maximum(Nm, 1), 0.0)
                    out[f"ece_{k}"][s:s + b] = np.sum(
                        np.where(Nm > 0, Nm / N[:, None] * np.abs(acc - conf), 0.0), axis=1)
            for k in self.sels:
                num = counts @ self.prof[k]
                den = counts @ self.cap[k]
                out[f"roi_{k}"][s:s + b] = np.where(den > 0, num / np.maximum(den, 1e-12), np.nan)
        return out


def point_stats(df, variants=VARIANTS):
    y = df.outcome.to_numpy(dtype=float)
    ask = df.p_market.to_numpy(dtype=float)
    fee = kalshi_fee(ask)
    out = {}
    for v in variants:
        p = np.clip(df[COL_OF[v]].to_numpy(dtype=float), 1e-6, 1 - 1e-6)
        e, _ = ece_bins(p, y)
        sel = (p - ask) >= EDGE_MARGIN
        rec = {
            "n": int(len(y)), "hit_rate": float(y.mean()),
            "brier": float(np.mean((p - y) ** 2)),
            "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
            "ece_10bin": e,
            "brier_vs_ask": float(np.mean((p - y) ** 2) - np.mean((ask - y) ** 2)),
            "roi_full_post_fee_one_contract": float(np.sum(y - ask - fee) / np.sum(ask + fee)),
            "roi2pp_n": int(sel.sum()),
            "roi2pp": (float(np.sum((y - ask - fee)[sel]) / np.sum((ask + fee)[sel]))
                       if sel.any() else None),
            "roi2pp_hit_rate": float(y[sel].mean()) if sel.any() else None,
            "roi2pp_mean_ask": float(ask[sel].mean()) if sel.any() else None,
            "mean_p_minus_ask": float(np.mean(p - ask)),
            "mean_hit_minus_ask": float(np.mean(y - ask)),
        }
        out[v] = rec
    return out


def ci_and_p(arr):
    a = np.asarray(arr, float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return [None, None], None
    lo, hi = np.percentile(a, [2.5, 97.5])
    return [float(lo), float(hi)], a


def p_improve(d):
    """One-sided p for H1: the contrast is < 0 (treatment improves)."""
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    return float((np.sum(d >= 0) + 1) / (len(d) + 1))


def p_roi_pos(r):
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return None
    return float((np.sum(r <= 0) + 1) / (len(r) + 1))


# --------------------------------------------------------------------------------------
# evaluator / blind recompute
# --------------------------------------------------------------------------------------
def run_evaluator(preds_path, variant_id, status="keep", col=None, note=None, bootstrap=1000):
    out_json = os.path.join(WORK, "eval_%s.json" % variant_id)
    if os.path.exists(out_json):
        # idempotent re-run: never append a duplicate row to the evaluator ledger
        try:
            with open(out_json) as f:
                prev = json.load(f)
            pm = prev.get("metrics") or {}
            if pm.get("n") is not None and not pm.get("error"):
                rec = {"returncode": 0, "variant_id": variant_id, "status_logged": status,
                       "preds": os.path.basename(preds_path), "col": col,
                       "reused_existing": True}
                rec.update({k: pm.get(k) for k in ("n", "brier", "brier_market", "log_loss",
                                                   "ece_10bin", "roi_post_fee",
                                                   "roi_one_contract_post_fee",
                                                   "p_value_roi_post_fee_le0",
                                                   "p_value_roi_post_fee_le0_row")})
                rec["roi_post_fee_boot95_cluster"] = pm.get("roi_post_fee_boot95_cluster")
                rec["log_row"] = prev.get("log_row")
                log("  eval %s reused (n=%s brier=%s)" %
                    (variant_id, rec.get("n"), rec.get("brier")))
                return rec
        except Exception:
            pass
    cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
           "--preds", preds_path, "--study-id", STUDY, "--variant-id", variant_id,
           "--status", status, "--bootstrap", str(bootstrap), "--out", out_json]
    if col:
        cmd += ["--col", "p_model=" + col]
    if note:
        cmd += ["--note", note]
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    rec = {"returncode": r.returncode, "variant_id": variant_id, "status_logged": status,
           "preds": os.path.basename(preds_path), "col": col}
    try:
        res = json.loads(r.stdout)
        m = res.get("metrics", {})
        rec.update({k: m.get(k) for k in ("n", "brier", "brier_market", "log_loss", "ece_10bin",
                                          "roi_post_fee", "roi_one_contract_post_fee",
                                          "p_value_roi_post_fee_le0",
                                          "p_value_roi_post_fee_le0_row")})
        rec["roi_post_fee_boot95_cluster"] = m.get("roi_post_fee_boot95_cluster")
        rec["log_row"] = res.get("log_row")
        rec["error"] = m.get("error") or res.get("error")
    except Exception as e:
        rec["parse_error"] = "%s: %s" % (type(e).__name__, e)
        rec["stdout_tail"] = r.stdout[-400:]
        rec["stderr_tail"] = r.stderr[-400:]
    log(f"  eval {variant_id} rc={r.returncode} n={rec.get('n')} brier={rec.get('brier')}")
    return rec


def run_multiplicity():
    cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "multiplicity",
           "--study-id", STUDY, "--scope", "study", "--alpha", "0.05"]
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"error": r.stdout[-400:] + r.stderr[-400:]}


def run_blind(preds_path, claims_path):
    out_json = os.path.join(WORK, "blind_recompute.json")
    cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
           "--preds", preds_path, "--claimed", claims_path, "--json"]
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    with open(out_json, "w") as f:
        f.write(r.stdout)
    try:
        res = json.loads(r.stdout)
    except Exception:
        res = {"result": "PROMOTE_BLOCKED", "raw": r.stdout[-800:], "stderr": r.stderr[-400:]}
    res["returncode"] = r.returncode
    log(f"  blind_recompute -> {res.get('result')} rc={r.returncode}")
    return res


# --------------------------------------------------------------------------------------
# report rendering
# --------------------------------------------------------------------------------------
def fmt(x, nd=4):
    if x is None:
        return "—"
    if isinstance(x, (list, tuple)):
        return "[%.4f, %.4f]" % (x[0], x[1]) if x[0] is not None else "—"
    return ("%%.%df" % nd) % x


def render_md(R):
    L = []
    A = L.append
    A("# FBQ-056 — Covariate-shift correction: classifier density-ratio importance weighting")
    A("")
    A("Study `%s` · generated %s · seed %d · bootstrap B=%d · runtime %.0f s"
      % (STUDY, R["generated_pt"], SEED, B, R["runtime_sec"]))
    A("")
    A("## 1. Hypothesis")
    A("")
    A("FBQ-031 showed proxy edges do not transfer to executable asks (real-ask hit − ask −1.43 pp vs "
      "proxy −0.47 pp; distribution-matched real-ask cell ROI −0.19%) and FBQ-033's calibrator helped "
      "proxies but hurt December real asks. This study tests whether part of that failure is **covariate "
      "shift** — a different player/price/rung mix across seasons and venues. Unlabeled target features "
      "are known before tip, so transductive reweighting is legal: weights w(x) = p(target)/p(source) from "
      "a domain classifier on PREGAME features only. If importance-weighted training reduces test-season "
      "calibration error and the proxy-to-real gap versus unweighted training, covariate shift is a real "
      "part of the failure; if it does not, the gap is label shift / price bias instead — itself diagnostic.")
    A("")
    A("## 2. Data")
    A("")
    da = R["data_audit"]
    A("- Primary panel: `fs_parlay_legs.parquet` — %s rows used (raw %s; dropped invalid prices %s, "
      "non-binary hit %s)." % (f"{da['panel_rows_used']:,}", f"{da['panel_rows_raw']:,}",
                               da["dropped_invalid_price"]["panel"],
                               da["dropped_nonbinary_hit"]["panel"]))
    A("- Forward panel: `fs_parlay_forward_legs.parquet` — %s rows used (raw %s; dropped %s rows dated "
      "2026-11-28/29 (never fitted), %s invalid prices, %s non-binary hit). Dates %s..%s, price_source "
      "`kalshi_ask` (executable)." % (f"{da['forward_rows_used']:,}", f"{da['forward_rows_raw']:,}",
                                      da["dropped_excluded_dates_2026_11_28_29"],
                                      da["dropped_invalid_price"]["forward"],
                                      da["dropped_nonbinary_hit"]["forward"],
                                      da["forward_date_min"], da["forward_date_max"]))
    A("- Leakage: %s excluded as targets / possibly-later-fit; all model features are pregame "
      "(rolling prior-game stats, schedule/rest, pregame context, line/alt_dist/side/market/sport, "
      "month, ask/fair and logit(ask)). Forward folds add `player_skill` = panel median of `f_mean` "
      "per player_key (panel ends 2026-04-16, strictly before every forward date)."
      % ", ".join("`%s`" % c for c in da["leakage_columns_excluded"]))
    A("- Prices: historical `ask`/`fair` are proxies (consensus/translated/book), never executable; "
      "only the forward panel carries executable Kalshi asks. Proxy ROI can never earn EDGE.")
    A("- gid overlap across seasons: %s; panel vs forward: %d." %
      (json.dumps(da["gid_overlap"]), da["gid_overlap"]["panel_vs_forward"]))
    A("- Forward player_key match to panel: %.1f%% of rows (player_skill coverage for the 2026-27 folds)."
      % (100 * da["forward_player_key_match_frac"]))
    A("")
    A("## 3. Folds (strict walk-forward, zero gid overlap, no test-season tuning)")
    A("")
    A("| fold | train seasons | test window | n train | n test | train max date | test min date | domain AUC | ESS/n |")
    A("|---|---|---|---|---|---|---|---|---|")
    for k in ("F1", "F2", "F3a", "F3b"):
        m = R["folds"][k]
        A("| %s | %s | %s | %s | %s | %s | %s | %.4f | %.3f |" % (
            m["fold"], ", ".join(m["train_seasons"]), m["test_label"],
            f"{m['n_train_rows']:,}", f"{m['n_eval_rows']:,}",
            m["train_max_date"], m["test_min_date"],
            m["domain"]["domain_auc_oof"], m["domain"]["ess_frac_of_n"]))
    A("")
    A("Domain classifier: LightGBM, %d-fold cross-fitted OOF P(target|x) on pregame features, "
      "weights w = e/(1−e)·n_src/n_tgt clipped at the raw 99.5th percentile and renormalised to mean 1 "
      "(per-fold cap %d rows per fit). Outcome model: LightGBM `init_score=logit(ask)` market offset "
      "(%d rounds) + Platt calibrator, fit twice on identical source rows (unweighted vs weighted). "
      "AUC ≈ 0.5 means no detectable shift."
      % (K_DOMAIN, DOMAIN_CAP, OUT_ROUNDS))
    A("")
    A("### Covariate balance (source vs target, per fold)")
    A("")
    A("| fold | feature | source mean (unw) | source mean (weighted) | target mean |")
    A("|---|---|---|---|---|")
    for k in ("F1", "F2", "F3a", "F3b"):
        for f, b in R["folds"][k]["balance"].items():
            A("| %s | %s | %s | %s | %s |" % (k, f, fmt(b["src_unweighted_mean"], 4),
                                              fmt(b["src_weighted_mean"], 4),
                                              fmt(b["tgt_mean"], 4)))
    A("")
    A("## 4. Results — per season and pooled (full-season primary window)")
    A("")
    A("`w` = importance-weighted, `uw` = unweighted, `cal` = Platt-calibrated, `raw` = offset model "
      "without calibrator, `ask` = market baseline (p_model = ask).")
    A("")
    A("| slice | variant | n | Brier | log loss | ECE(10) | Brier − ask |")
    A("|---|---|---|---|---|---|---|")
    for sl in ("s2024_25", "s2025_26", "s2026_27_ytd", "pooled"):
        for v in ("ask", "uw_cal", "w_cal"):
            m = R["metrics"]["%s::%s" % (sl, v)]
            A("| %s | %s | %s | %s | %s | %s | %s |" % (
                sl, v, f"{m['n']:,}", fmt(m["brier"], 5), fmt(m["log_loss"], 5),
                fmt(m["ece_10bin"], 5), fmt(m["brier_vs_ask"], 5)))
    A("")
    A("### Paired weighted − unweighted differences (headline tests)")
    A("")
    A("| slice | metric | Δ (w − uw) | game-clustered 95% CI | date-clustered 95% CI | p (cons.) |")
    A("|---|---|---|---|---|---|")
    for t in R["registered_tests"]:
        if t["kind"] != "diff_improve" or t.get("baseline") != "uw_cal":
            continue
        A("| %s | %s | %s | %s | %s | %.4g |" % (
            t["slice"], t["metric"], fmt(t["diff"], 5), fmt(t["ci_game"]), fmt(t["ci_date"]),
            t["p_conservative"]))
    A("")
    A("## 5. Dec 2026 real-ask forward sanity check (zero refit on Dec labels)")
    A("")
    A("Target domain = Dec 1-16 2026 Kalshi-ask feature rows (fold F3b); the outcome model and "
      "calibrator are fit on 2023-24..2025-26 labels only. Executable prices.")
    A("")
    A("| variant | n | Brier | log loss | ECE(10) | Brier − ask | mean(p − ask) | mean(hit − ask) | ROI@2pp (post-fee) | n@2pp |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for v in ("ask", "uw_cal", "w_cal", "uw_raw", "w_raw"):
        m = R["metrics"]["dec_2026::%s" % v]
        A("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            v, f"{m['n']:,}", fmt(m["brier"], 5), fmt(m["log_loss"], 5), fmt(m["ece_10bin"], 5),
            fmt(m["brier_vs_ask"], 5), fmt(m["mean_p_minus_ask"], 5), fmt(m["mean_hit_minus_ask"], 5),
            fmt(m["roi2pp"], 5), f"{m['roi2pp_n']:,}"))
    A("")
    A("Dec paired differences (weighted − unweighted):")
    A("")
    A("| metric | contrast | Δ | game 95% CI | date 95% CI | p (cons.) |")
    A("|---|---|---|---|---|---|")
    for t in R["registered_tests"]:
        if t["slice"] != "dec_2026" or t["kind"] != "diff_improve":
            continue
        A("| %s | %s | %s | %s | %s | %.4g |" % (
            t["metric"], "%s vs %s" % (t["treatment"], t["baseline"]),
            fmt(t["diff"], 5), fmt(t["ci_game"]), fmt(t["ci_date"]),
            t["p_conservative"]))
    A("")
    A("## 6. ROI at executable prices (pre-registered selection: p_model ≥ ask + 2 pp, taker fees)")
    A("")
    A("Fee = `ceil(7·a·(1−a))/100` dollars per $1-face contract; ROI = Σ(y − a − fee)/Σ(a + fee). "
      "Historical slices are **proxy** prices (labelled) and cannot earn EDGE.")
    A("")
    A("| slice | variant | price type | n@2pp | ROI@2pp | game 95% CI | date 95% CI | p (ROI≤0, cons.) | full-slice ROI (buy all) |")
    A("|---|---|---|---|---|---|---|---|---|")
    for t in R["registered_tests"]:
        if t["kind"] != "roi":
            continue
        m = R["metrics"]["%s::%s" % (t["slice"], t["variant"])]
        A("| %s | %s | %s | %s | %s | %s | %s | %.4g | %s |" % (
            t["slice"], t["variant"], t["price_type"], f"{m['roi2pp_n']:,}",
            fmt(m["roi2pp"], 5), fmt(t["ci_game"]), fmt(t["ci_date"]), t["p_conservative"],
            fmt(m["roi_full_post_fee_one_contract"], 5)))
    A("")
    A("## 7. Multiplicity")
    A("")
    mp = R["multiplicity"]["registered"]
    A("Every registered test below is counted (m = %d), including discarded/decomposition variants. "
      "Directions: improvement tests are one-sided H1 Δ < 0; ROI tests are one-sided H1 ROI > 0; "
      "conservative p = max(game-clustered, date-clustered). BH and Holm both reported."
      % mp["m"])
    A("")
    A("| id | slice | test | p | q (BH) | p (Holm) | sig (q≤0.05) |")
    A("|---|---|---|---|---|---|---|")
    for t in mp["tests"]:
        A("| %s | %s | %s | %s | %s | %s | %s |" % (
            t["id"], t["slice"], t["name"], fmt(t["p_conservative"], 4), fmt(t["q_bh"], 4),
            fmt(t["p_holm"], 4), "yes" if t["sig_bh"] else "no"))
    A("")
    ev = R["multiplicity"].get("evaluator_ledger", {})
    A("Frozen-evaluator ledger (`frozen_evaluator.py multiplicity --study-id FBQ-056 --scope study`): "
      "%s variants tried (status counts %s); BH q and Bonferroni over the ledger p-values are in "
      "`fbq056_covariate_shift_importance_weighting.json` under `multiplicity.evaluator_ledger`."
      % (ev.get("variants_tried"), json.dumps(ev.get("status_counts"))))
    A("")
    A("## 8. Verdict")
    A("")
    v = R["verdict"]
    A("**%s** — %s" % (v["label"], v["reason"]))
    A("")
    A("Gate rules (pre-declared): EDGE needs post-fee ROI > 0 with **both** game- and date-clustered "
      "95% CI lower bounds > 0 on executable prices, n ≥ 50, BH q ≤ 0.05 and blind-recompute "
      "PROMOTE_OK; historical ask/fair are proxies so no proxy slice can earn EDGE. DEPLOYABLE FIX "
      "needs a BH-significant weighted-vs-unweighted calibration improvement with both clustered CIs "
      "strictly improving *and* no reversal on the Dec real-ask panel; otherwise NO EDGE.")
    A("")
    A("Blind recompute (headline pooled slice): `%s` (n=%s, exit code %s)."
      % (R["blind_recompute"].get("result"), R["blind_recompute"].get("n_recomputed"),
         R["blind_recompute"].get("returncode")))
    A("")
    A("## 9. Limitations")
    A("")
    for x in R["limitations"]:
        A("- " + x)
    A("")
    A("## 10. Five-line summary")
    A("")
    for i, line in enumerate(R["summary_lines"], 1):
        A("%d. %s" % (i, line))
    A("")
    A("## 11. Artifacts")
    A("")
    for x in R["artifacts_list"]:
        A("- `%s`" % x)
    A("")
    return "\n".join(L)


# --------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------
def _header_results():
    return {
        "study": STUDY,
        "title": "Covariate-shift correction: classifier density-ratio importance weighting",
        "generated_pt": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "seed": SEED, "bootstrap_B": B,
        "fee_formula": "ceil(7*a*(1-a))/100 dollars per $1-face contract (Kalshi taker)",
        "roi_definition": "ROI = sum(y - a - fee)/sum(a + fee) over one contract per row",
        "selection_rule": "ROI@2pp: bet rows with p_model >= ask + 0.02 (pre-registered)",
        "excluded_dates": EXCLUDED_DATES,
        "status": "running",
    }


def phase_folds():
    """Phase 1: load data, run the 4 walk-forward folds, persist per-fold predictions.

    Kept in its own process so the heavy panel/matrix memory is released before the
    metrics/evaluator phase (this box OOM-kills processes near 1.6 GB RSS).
    """
    t_folds = time.time()
    log("FBQ-056 phase=folds start; budget 60 min")
    results = _header_results()
    jdump(results, JSON_PATH)

    panel, fwd, audit = load_data()
    feats_rich = rich_feats(panel)
    audit["features_rich"] = feats_rich
    audit["features_forward"] = FEATS_F3
    results["data_audit"] = audit
    jdump(results, JSON_PATH)
    log("data loaded panel=%d fwd=%d rich_feats=%d" % (len(panel), len(fwd), len(feats_rich)))

    seas = ("2023-24", "2024-25", "2025-26")
    season_idx = {}
    season_str = panel["season"].astype(str).to_numpy()
    gid_arr = panel["gid"].to_numpy()
    date_arr = panel["date"].to_numpy()
    for s in seas:
        season_idx[s] = np.flatnonzero(season_str == s)
        i = season_idx[s]
        log("season %s rows %d games %d dates %d"
            % (s, i.size, np.unique(gid_arr[i]).size, np.unique(date_arr[i]).size))
    idx_src_f2 = np.concatenate([season_idx["2023-24"], season_idx["2024-25"]])
    idx_all_panel = np.arange(len(panel))
    fwd_dates = fwd["date"].astype(str).to_numpy()
    fwd_dec_idx = np.flatnonzero((fwd_dates >= "2026-12-01") & (fwd_dates <= "2026-12-16"))
    fwd_idx = np.arange(len(fwd))
    log("forward ytd=%d dec=%d" % (len(fwd), len(fwd_dec_idx)))
    del season_str, gid_arr, date_arr, fwd_dates
    gc.collect()

    folds_meta = {}
    jobs = [
        ("F1", panel, season_idx["2023-24"], panel, season_idx["2024-25"], feats_rich,
         ["2023-24"], "2024-25", "proxy historical prices"),
        ("F2", panel, idx_src_f2, panel, season_idx["2025-26"], feats_rich,
         ["2023-24", "2024-25"], "2025-26", "proxy historical prices"),
        ("F3a", panel, idx_all_panel, fwd, fwd_idx, FEATS_F3,
         ["2023-24", "2024-25", "2025-26"], "2026-27 YTD",
         "executable kalshi_ask (target domain = all YTD rows)"),
        ("F3b", panel, idx_all_panel, fwd, fwd_dec_idx, FEATS_F3,
         ["2023-24", "2024-25", "2025-26"], "Dec 1-16 2026",
         "executable kalshi_ask (target domain = Dec 1-16 rows; zero refit on Dec labels)"),
    ]
    for name, sp, si, tp, ti, ft, trs, tl, note in jobs:
        pred, m = run_fold(name, sp, si, tp, ti, ft, trs, tl, note)
        pred.to_parquet(os.path.join(WORK, "fold_%s.parquet" % name), index=False)
        folds_meta[name] = m
        jdump({"folds_meta": folds_meta, "audit": audit, "feats_rich": feats_rich,
               "feats_forward": FEATS_F3},
              os.path.join(WORK, "fold_meta.json"))
        del pred
        gc.collect()
        del si, ti
        gc.collect()

    del panel, fwd, season_idx, idx_src_f2, idx_all_panel, fwd_dec_idx, fwd_idx, jobs
    gc.collect()
    results["folds"] = folds_meta
    results["folds_runtime_sec"] = round(time.time() - t_folds, 1)
    results["status"] = "folds_done"
    jdump(results, JSON_PATH)
    log("phase=folds complete in %.1f min (RSS peak guard: process exits now)"
        % ((time.time() - t_folds) / 60))
    return 0


def phase_finalize():
    """Phase 2: metrics, clustered bootstraps, registered tests, evaluator, blind, report."""
    log("FBQ-056 phase=finalize start")
    with open(JSON_PATH) as f:
        results = json.load(f)
    with open(os.path.join(WORK, "fold_meta.json")) as f:
        fm = json.load(f)
    folds_meta, audit, feats_rich = fm["folds_meta"], fm["audit"], fm["feats_rich"]
    results["data_audit"] = audit
    results["folds"] = folds_meta

    folds_pred = {k: pd.read_parquet(os.path.join(WORK, "fold_%s.parquet" % k))
                  for k in ("F1", "F2", "F3a", "F3b")}
    log("fold predictions loaded: " + ", ".join("%s=%d" % (k, len(v))
                                                for k, v in folds_pred.items()))

    # ---------------- slices ----------------
    pooled = pd.concat([folds_pred["F1"], folds_pred["F2"], folds_pred["F3a"]], ignore_index=True)
    dec = folds_pred["F3b"]
    slices = {"s2024_25": folds_pred["F1"], "s2025_26": folds_pred["F2"],
              "s2026_27_ytd": folds_pred["F3a"], "pooled": pooled, "dec_2026": dec}
    price_type = {"s2024_25": "proxy", "s2025_26": "proxy", "s2026_27_ytd": "executable",
                  "pooled": "mixed (proxy + executable)", "dec_2026": "executable"}
    results["slices"] = {k: {"n": int(len(v)), "date_min": str(v.date.min()),
                             "date_max": str(v.date.max()), "n_games": int(v.gid.nunique()),
                             "n_dates": int(v.date.nunique()), "price_type": price_type[k],
                             "hit_rate": float(v.outcome.mean())}
                         for k, v in slices.items()}
    jdump(results, JSON_PATH)

    # ---------------- metrics + clustered bootstraps ----------------
    results["metrics"] = {}
    draws = {}
    for name, df in slices.items():
        results["metrics"].update({"%s::%s" % (name, v): m
                                   for v, m in point_stats(df).items()})
        y = df.outcome.to_numpy(dtype=float)
        pvars = {v: df[COL_OF[v]].to_numpy(dtype=float) for v in VARIANTS}
        ask = df.p_market.to_numpy(dtype=float)
        sels = {v: (pvars[v] - ask) >= EDGE_MARGIN for v in VARIANTS}
        sels["all"] = np.ones(len(df), dtype=bool)
        gkeys = df.sport.astype(str) + "::" + df.gid.astype(str)
        dkeys = df.sport.astype(str) + "::" + df.date.astype(str)
        gcodes = pd.factorize(gkeys)[0]
        dcodes = pd.factorize(dkeys)[0]
        bg = ClusterBoot(y, pvars, ask, sels, gcodes, seed=SEED + 1).draws(B=B, seed=SEED + 1)
        bd = ClusterBoot(y, pvars, ask, sels, dcodes, seed=SEED + 2).draws(B=B, seed=SEED + 2)
        draws[name] = {"game": bg, "date": bd,
                       "n_game_clusters": int(len(np.unique(gcodes))),
                       "n_date_clusters": int(len(np.unique(dcodes)))}
        log("  metrics+bootstrap %s done (games=%d dates=%d)" %
            (name, draws[name]["n_game_clusters"], draws[name]["n_date_clusters"]))
        del bg, bd, pvars, sels, y, ask
        gc.collect()
    results["cluster_counts"] = {k: {"n_game_clusters": v["n_game_clusters"],
                                     "n_date_clusters": v["n_date_clusters"]}
                                 for k, v in draws.items()}
    jdump(results, JSON_PATH)

    # ---------------- registered tests ----------------
    tests = []

    def add_diff(tid, sl, metric, a, b, kind="diff_improve", label=None):
        pfx = {"brier": "brier", "log_loss": "ll", "ece_10bin": "ece"}[metric]
        key = f"{pfx}_{a}"
        base_key = f"{pfx}_{b}"
        dg = draws[sl]["game"][key] - draws[sl]["game"][base_key]
        dd = draws[sl]["date"][key] - draws[sl]["date"][base_key]
        pg, _ = ci_and_p(dg)
        pd_, _ = ci_and_p(dd)
        p_g = p_improve(dg)
        p_d = p_improve(dd)
        pt = results["metrics"]["%s::%s" % (sl, a)][metric] - results["metrics"]["%s::%s" % (sl, b)][metric]
        tests.append({"id": tid, "slice": sl, "kind": kind,
                      "name": label or "%s %s: %s vs %s" % (sl, metric, a, b),
                      "metric": metric, "treatment": a, "baseline": b,
                      "diff": float(pt), "ci_game": pg, "ci_date": pd_,
                      "p_game": p_g, "p_date": p_d,
                      "p_conservative": max(p_g, p_d) if (p_g is not None and p_d is not None) else None,
                      "direction": "H1: treatment improves (diff < 0)"})

    def add_roi(tid, sl, variant, price_type):
        key = "roi_" + variant
        dg = draws[sl]["game"][key]
        dd = draws[sl]["date"][key]
        pg, _ = ci_and_p(dg)
        pd_, _ = ci_and_p(dd)
        p_g = p_roi_pos(dg)
        p_d = p_roi_pos(dd)
        m = results["metrics"]["%s::%s" % (sl, variant)]
        tests.append({"id": tid, "slice": sl, "kind": "roi", "variant": variant,
                      "name": "%s ROI@2pp %s (%s)" % (sl, variant, price_type),
                      "metric": "roi2pp", "price_type": price_type,
                      "diff": m["roi2pp"], "n_selected": m["roi2pp_n"],
                      "ci_game": pg, "ci_date": pd_, "p_game": p_g, "p_date": p_d,
                      "p_conservative": max(p_g, p_d) if (p_g is not None and p_d is not None) else None,
                      "direction": "H1: ROI > 0"})

    # T01-T12: weighted vs unweighted, calibrated
    add_diff("T01", "pooled", "brier", "w_cal", "uw_cal")
    add_diff("T02", "pooled", "log_loss", "w_cal", "uw_cal")
    add_diff("T03", "pooled", "ece_10bin", "w_cal", "uw_cal")
    add_diff("T04", "s2024_25", "brier", "w_cal", "uw_cal")
    add_diff("T05", "s2024_25", "log_loss", "w_cal", "uw_cal")
    add_diff("T06", "s2025_26", "brier", "w_cal", "uw_cal")
    add_diff("T07", "s2025_26", "log_loss", "w_cal", "uw_cal")
    add_diff("T08", "s2026_27_ytd", "brier", "w_cal", "uw_cal")
    add_diff("T09", "s2026_27_ytd", "log_loss", "w_cal", "uw_cal")
    add_diff("T10", "dec_2026", "brier", "w_cal", "uw_cal")
    add_diff("T11", "dec_2026", "log_loss", "w_cal", "uw_cal")
    add_diff("T12", "dec_2026", "ece_10bin", "w_cal", "uw_cal")
    # T13-T15: raw (no calibrator) decomposition
    add_diff("T13", "pooled", "brier", "w_raw", "uw_raw")
    add_diff("T14", "pooled", "log_loss", "w_raw", "uw_raw")
    add_diff("T15", "dec_2026", "brier", "w_raw", "uw_raw")
    # T16-T19: model vs ask
    add_diff("T16", "pooled", "brier", "w_cal", "ask", label="pooled Brier: w_cal vs ask")
    add_diff("T17", "pooled", "brier", "uw_cal", "ask", label="pooled Brier: uw_cal vs ask")
    add_diff("T18", "dec_2026", "brier", "w_cal", "ask", label="dec Brier: w_cal vs ask")
    add_diff("T19", "dec_2026", "brier", "uw_cal", "ask", label="dec Brier: uw_cal vs ask")
    # T20-T25: ROI@2pp
    add_roi("T20", "pooled", "uw_cal", "proxy (mixed historical)")
    add_roi("T21", "pooled", "w_cal", "proxy (mixed historical)")
    add_roi("T22", "dec_2026", "uw_cal", "executable kalshi_ask")
    add_roi("T23", "dec_2026", "w_cal", "executable kalshi_ask")
    add_roi("T24", "s2026_27_ytd", "uw_cal", "executable kalshi_ask")
    add_roi("T25", "s2026_27_ytd", "w_cal", "executable kalshi_ask")

    pvals = [t["p_conservative"] for t in tests]
    p_holm, q_bh = bh_holm(pvals)
    for i, t in enumerate(tests):
        t["q_bh"] = None if not np.isfinite(q_bh[i]) else float(q_bh[i])
        t["p_holm"] = None if not np.isfinite(p_holm[i]) else float(p_holm[i])
        t["sig_bh"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["sig_holm"] = bool(t["p_holm"] is not None and t["p_holm"] <= 0.05)
    results["registered_tests"] = tests
    results["multiplicity"] = {"registered": {
        "m": len(tests), "alpha": 0.05,
        "note": ("All registered tests counted, including decomposition and discarded variants. "
                 "Improvement tests one-sided H1 diff<0; ROI tests one-sided H1 ROI>0; "
                 "conservative p = max(game-clustered, date-clustered) percentile bootstrap p."),
        "tests": [{k: t[k] for k in ("id", "slice", "name", "metric", "kind", "diff",
                                     "ci_game", "ci_date", "p_game", "p_date",
                                     "p_conservative", "q_bh", "p_holm", "sig_bh", "sig_holm")}
                  for t in tests]}}
    jdump(results, JSON_PATH)
    log("registered tests m=%d; sig BH=%d" % (len(tests), sum(t["sig_bh"] for t in tests)))

    # ---------------- write prediction files ----------------
    pooled_out = pooled[["outcome", "date", "gid", "sport", "season", "p_market",
                         "p_model", "p_model_uw_cal", "p_model_uw_raw", "p_model_w_raw",
                         "p_model_ask", "split", "fold"]].copy()
    pooled_out.to_csv(PRED_PATH, index=False)
    for name, df in slices.items():
        if name == "pooled":
            continue
        df[["outcome", "date", "gid", "sport", "season", "p_market", "p_model",
            "p_model_uw_cal", "p_model_uw_raw", "p_model_w_raw", "p_model_ask",
            "split", "fold"]].to_parquet(os.path.join(WORK, "preds_%s.parquet" % name),
                                         index=False)
    log("prediction files written; headline=%s (%.1f MB)" %
        (os.path.basename(PRED_PATH), os.path.getsize(PRED_PATH) / 1e6))
    # headline metrics are computed now so the big frames can be released before the
    # evaluator subprocesses run (RAM guard: this box OOMs near 1.6 GB RSS)
    hmet = fe.evaluate(pooled_out, fe.resolve_columns(pooled_out))
    del pooled_out, pooled, slices, dec, folds_pred
    gc.collect()
    log("headline metrics computed; prediction frames freed")
    results["artifacts_list"] = [
        "fbq056_covariate_shift_importance_weighting.md",
        "fbq056_covariate_shift_importance_weighting.json",
        "fbq056_covariate_shift_importance_weighting.py",
        "fbq056_covariate_shift_importance_weighting_preds.csv",
        "fbq056_headline_claims.json",
        "fbq056_run.log",
        "fbq056_work/preds_s2024_25.parquet",
        "fbq056_work/preds_s2025_26.parquet",
        "fbq056_work/preds_s2026_27_ytd.parquet",
        "fbq056_work/preds_dec_2026.parquet",
        "fbq056_work/blind_recompute.json",
    ]

    # ---------------- frozen evaluator runs ----------------
    ev = {}
    runs = []
    for v in ("ask", "uw_cal", "w_cal", "uw_raw", "w_raw"):
        runs.append((PRED_PATH, "pooled_%s" % v, "keep" if v in ("ask", "uw_cal", "w_cal") else "discard",
                     None if v == "w_cal" else COL_OF[v]))
    for sl in ("s2024_25", "s2025_26", "s2026_27_ytd"):
        for v in ("ask", "uw_cal", "w_cal"):
            runs.append((os.path.join(WORK, "preds_%s.parquet" % sl), "%s_%s" % (sl, v), "keep",
                         None if v == "w_cal" else COL_OF[v]))
    for v in ("ask", "uw_cal", "w_cal", "uw_raw", "w_raw"):
        runs.append((os.path.join(WORK, "preds_dec_2026.parquet"), "dec_%s" % v,
                     "keep" if v in ("ask", "uw_cal", "w_cal") else "discard",
                     None if v == "w_cal" else COL_OF[v]))
    for path, vid, status, col in runs:
        ev[vid] = run_evaluator(path, vid, status=status, col=col)
    results["evaluator_runs"] = ev
    mult = run_multiplicity()
    results["multiplicity"]["evaluator_ledger"] = mult
    # Holm over the evaluator ledger p-values (counting every variant tried, incl. discards)
    led = mult.get("variants", [])
    pv = [r.get("p_value") for r in led]
    h, q = bh_holm(pv)
    for i, r in enumerate(led):
        r["q_bh_ledger"] = None if not np.isfinite(q[i]) else float(q[i])
        r["p_holm_ledger"] = None if not np.isfinite(h[i]) else float(h[i])
    results["multiplicity"]["evaluator_ledger"]["variants"] = led
    jdump(results, JSON_PATH)

    # ---------------- headline claims + blind recompute ----------------
    claims = {
        "study": STUDY,
        "slice": "pooled full-season walk-forward OOS, weighted + Platt variant (headline)",
        "description": "outcome/date/gid/p_market/p_model canonical rows for FBQ-056 headline",
        "n": hmet["n"],
        "hit_rate": hmet["hit_rate"],
        "brier": hmet["brier"],
        "brier_market": hmet["brier_market"],
        "log_loss": hmet["log_loss"],
        "ece": hmet["ece_10bin"],
        "roi_one_contract_post_fee": hmet["roi_one_contract_post_fee"],
        "folds": [
            {"fold": folds_meta[k]["fold"], "train_seasons": folds_meta[k]["train_seasons"],
             "test_season": folds_meta[k]["test_label"],
             "train_max_date": folds_meta[k]["train_max_date"],
             "test_min_date": folds_meta[k]["test_min_date"],
             "n_train": folds_meta[k]["n_train_rows"],
             "n_eval": folds_meta[k]["n_eval_rows"]}
            for k in ("F1", "F2", "F3a")
        ],
    }
    jdump(claims, CLAIMS_PATH)
    blind = run_blind(PRED_PATH, CLAIMS_PATH)
    for _k in ("preds", "claimed"):  # keep basenames so artifact refs stay repo-relative
        if isinstance(blind.get(_k), str):
            blind[_k] = os.path.basename(blind[_k])
    results["blind_recompute"] = blind
    results["headline"] = {
        "slice": "pooled", "variant": "w_cal",
        "preds_csv": os.path.basename(PRED_PATH),
        "claims_json": os.path.basename(CLAIMS_PATH),
        "metrics_from_frozen_evaluator": {k: hmet.get(k) for k in (
            "n", "hit_rate", "brier", "brier_market", "brier_skill_vs_market", "log_loss",
            "ece_10bin", "roi_post_fee", "roi_one_contract_post_fee",
            "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0")},
        "paired_w_minus_uw": {t["id"]: {k: t[k] for k in (
            "slice", "metric", "diff", "ci_game", "ci_date", "p_conservative", "q_bh", "p_holm")}
            for t in tests if t["kind"] == "diff_improve" and t["treatment"] == "w_cal"
            and t["baseline"] in ("uw_cal", "ask")},
        "domain_auc": {k: folds_meta[k]["domain"]["domain_auc_oof"] for k in folds_meta},
        "ess": {k: {"ess_clipped": folds_meta[k]["domain"]["ess_clipped"],
                    "ess_frac_of_n": folds_meta[k]["domain"]["ess_frac_of_n"],
                    "n_src": folds_meta[k]["domain"]["n_src"]} for k in folds_meta},
    }
    jdump(results, JSON_PATH)

    # ---------------- verdict ----------------
    edge_ok, edge_detail = False, []
    for t in tests:
        if t["kind"] != "roi" or t["price_type"].startswith("proxy"):
            continue
        m = results["metrics"]["%s::%s" % (t["slice"], t["variant"])]
        ok = (t["diff"] is not None and t["diff"] > 0
              and t["ci_game"][0] is not None and t["ci_game"][0] > 0
              and t["ci_date"][0] is not None and t["ci_date"][0] > 0
              and m["roi2pp_n"] >= 50 and t["sig_bh"]
              and blind.get("result") == "PROMOTE_OK")
        edge_detail.append({"test": t["id"], "slice": t["slice"], "variant": t["variant"],
                            "roi2pp": t["diff"], "ci_game": t["ci_game"], "ci_date": t["ci_date"],
                            "n": m["roi2pp_n"], "q_bh": t["q_bh"],
                            "passes_all_gates": bool(ok)})
        edge_ok = edge_ok or ok

    cal_tests = [t for t in tests if t["kind"] == "diff_improve"
                 and t["treatment"] == "w_cal" and t["baseline"] == "uw_cal"]
    cal_sig = [t for t in cal_tests if t["sig_bh"]
               and t["ci_game"][1] is not None and t["ci_game"][1] < 0
               and t["ci_date"][1] is not None and t["ci_date"][1] < 0]
    dec_brier = next((t for t in cal_tests if t["slice"] == "dec_2026"
                      and t["metric"] == "brier"), None)
    no_reversal = bool(dec_brier is None or dec_brier["diff"] <= 0)
    deploy_ok = bool(cal_sig) and no_reversal

    if edge_ok:
        label, reason = "EDGE", ("post-fee ROI@2pp > 0 with game- and date-clustered CI lower bounds > 0 "
                                 "on executable prices, n >= 50, BH q <= 0.05, blind recompute PROMOTE_OK.")
    elif deploy_ok:
        label = "DEPLOYABLE FIX"
        reason = ("importance weighting yields BH-significant, game- and date-clustered calibration "
                  "improvement versus unweighted training (tests %s) with no reversal on the Dec 1-16 2026 "
                  "real-ask panel, but no standalone executable-price edge."
                  % ", ".join(t["id"] for t in cal_sig))
    else:
        label = "NO EDGE"
        bits = []
        if not cal_sig:
            bits.append("no weighted-vs-unweighted calibration improvement survives BH q <= 0.05 with "
                        "both clustered CIs strictly improving")
        if not no_reversal:
            bits.append("the Dec 2026 real-ask Brier moves the wrong way under weighting (Δ = %s)"
                        % fmt(dec_brier["diff"], 5))
        if not any(d["passes_all_gates"] for d in edge_detail):
            bits.append("no executable-price ROI@2pp slice clears ROI > 0 with both clustered CI lower "
                        "bounds > 0, n >= 50 and BH q <= 0.05")
        if blind.get("result") != "PROMOTE_OK":
            bits.append("blind recompute returned %s" % blind.get("result"))
        reason = "; ".join(bits) + "."
    results["verdict"] = {
        "label": label, "reason": reason,
        "edge_gate_detail": edge_detail,
        "calibration_tests_improving_bh": [t["id"] for t in cal_sig],
        "dec_brier_w_minus_uw": None if dec_brier is None else dec_brier["diff"],
        "dec_no_reversal": no_reversal,
        "rule": ("EDGE: post-fee ROI > 0, game- AND date-clustered CI lower > 0 on executable prices, "
                 "n >= 50, BH q <= 0.05, blind_recompute PROMOTE_OK. DEPLOYABLE FIX: BH-significant "
                 "weighted-vs-unweighted calibration improvement with both clustered CIs improving and no "
                 "Dec real-ask reversal, no standalone edge. Else NO EDGE. Historical ask/fair are proxies."),
    }

    # ---------------- limitations + summary ----------------
    results["limitations"] = [
        "Historical `ask`/`fair` prices are consensus/translated/book proxies; only the 2026-27 forward "
        "panel carries executable Kalshi asks, so pooled ROI mixes proxy and executable prices and only "
        "the Dec/YTD slices can speak to executability.",
        "Fold F1 trains on 2023-24 which has no NCAAB rows, so NCAAB in the 2024-25 test season is a "
        "cold-start sport for both the outcome model and the domain classifier (the sport-mix component "
        "of the domain AUC is structural, not a pricing shift).",
        "Forward folds use a restricted feature set (price/rung/sport/market + player_skill) because "
        "`fs_parlay_forward_legs.parquet` carries no f_* pregame columns; player-identity-level shift is "
        "only partially captured (panel median f_mean, %.1f%% of forward rows match a panel player_key). "
        "player_skill is NaN for %.1f%% of forward rows vs %.1f%% "
        "of panel rows, so part of the F3 domain AUC is structural feature missingness (NCAAB/NHL key "
        "namespaces differ) rather than a pricing shift; the weights respond to it as an observed "
        "covariate difference, which is legal but inflates the apparent separability."
        % (100 * audit["forward_player_key_match_frac"],
           100 * audit["player_skill_nan_frac_forward"],
           100 * audit["player_skill_nan_frac_panel"]),
        "Weights are clipped at the raw 99.5th percentile; ESS/n is reported per fold — residual extreme "
        "weights can still inflate variance, and density-ratio weighting addresses covariate shift only, "
        "not label shift or systematic price bias (if that is the true mechanism, weighting cannot help).",
        "Platt calibration is fit on in-sample offset-model predictions for both arms (identical "
        "procedure, so the paired comparison is fair) but absolute calibration levels inherit any "
        "in-sample optimism.",
        "Nov 28-29 2026 rows (%d forward rows dropped before any fitting) are excluded entirely and "
        "never used for fitting or evaluation."
        % audit["dropped_excluded_dates_2026_11_28_29"],
        "The ROI selection rule (p_model >= ask + 2 pp) is pre-registered single-rule; no alternative "
        "selection thresholds were searched, so ROI tests do not benefit from — or suffer from — "
        "threshold multiplicity.",
    ]

    def qline(tid):
        t = next(x for x in tests if x["id"] == tid)
        return t

    t01, t02, t03 = qline("T01"), qline("T02"), qline("T03")
    t10 = qline("T10")
    t23, t21 = qline("T23"), qline("T21")
    auc_line = ", ".join("%s %.3f" % (k, folds_meta[k]["domain"]["domain_auc_oof"])
                         for k in ("F1", "F2", "F3a", "F3b"))
    results["summary_lines"] = [
        "**OOS metric:** strict multi-season walk-forward (train 2023-24 → 2024-25, +2024-25 → 2025-26, "
        "full seasons → 2026-27 YTD; zero gid overlap), pooled n=%s: importance-weighted vs unweighted "
        "market-offset+Platt Brier Δ %s (log-loss Δ %s, ECE Δ %s); Dec 1-16 2026 real-ask zero-refit "
        "n=%s Brier Δ %s vs unweighted and %s vs ask."
        % (f"{results['slices']['pooled']['n']:,}", fmt(t01["diff"], 5), fmt(t02["diff"], 5),
           fmt(t03["diff"], 5), f"{results['slices']['dec_2026']['n']:,}",
           fmt(t10["diff"], 5),
           fmt(results['metrics']['dec_2026::w_cal']['brier_vs_ask'], 5)),
        "**95%% CI:** pooled Brier Δ game %s date %s; Dec Brier Δ game %s date %s; "
        "BH q over m=%d registered tests: pooled Brier q=%s, Dec Brier q=%s; domain AUC per fold %s."
        % (fmt(t01["ci_game"]), fmt(t01["ci_date"]), fmt(t10["ci_game"]), fmt(t10["ci_date"]),
           len(tests), fmt(t01["q_bh"], 3), fmt(t10["q_bh"], 3), auc_line),
        "**Mechanism:** domain classifiers separate train- from test-season pregame features "
        "(AUC above), weights move source covariate means toward the target (ESS/n per fold in "
        "`folds.*.domain`) — if the paired calibration deltas are ~0 or wrong-signed, the "
        "proxy→real gap is label shift / price bias rather than covariate shift, which weighting cannot fix.",
        "**Verdict:** **%s** — %s" % (label, reason),
        "**Artifacts:** `fbq056_covariate_shift_importance_weighting.md`, `.json`, `.py`, "
        "`fbq056_covariate_shift_importance_weighting_preds.csv` (headline pooled OOS), `fbq056_headline_claims.json`, `fbq056_work/` "
        "(per-slice predictions, evaluator outputs, blind recompute); "
        "blind recompute `%s`." % blind.get("result"),
    ]

    results["finalize_runtime_sec"] = round(elapsed(), 1)
    results["runtime_sec"] = round(float(results.get("folds_runtime_sec", 0) or 0) + elapsed(), 1)
    results["status"] = "complete"
    jdump(results, JSON_PATH)

    md = render_md(results)
    with open(MD_PATH, "w") as f:
        f.write(md)
    log("report written %s (%.1f min elapsed)" % (os.path.basename(MD_PATH), elapsed() / 60))

    # ---------------- MASTER_FINDINGS.md 5-line summary ----------------
    mf_path = os.path.join(HERE, "MASTER_FINDINGS.md")
    block = ["", "## FBQ-056 — Covariate-shift correction: classifier density-ratio importance weighting "
                 "(`fbq056_covariate_shift_importance_weighting.md`)"]
    block += ["%d. %s" % (i, ln) for i, ln in enumerate(results["summary_lines"], 1)]
    with open(mf_path, "a") as f:
        f.write("\n".join(block) + "\n")
    log("MASTER_FINDINGS.md summary appended")
    print(json.dumps({"status": "complete", "verdict": label,
                      "runtime_min": round(elapsed() / 60, 1),
                      "blind": blind.get("result")}, indent=2))
    return 0


def main():
    """Entry point. No arg = run both phases in separate processes (RAM guard)."""
    phase = sys.argv[1] if len(sys.argv) > 1 else None
    if phase == "folds":
        return phase_folds()
    if phase == "finalize":
        return phase_finalize()
    if phase is None:
        log("FBQ-056 dispatcher: running phases folds -> finalize")
        for p in ("folds", "finalize"):
            r = subprocess.run([sys.executable, os.path.abspath(__file__), p])
            if r.returncode != 0:
                log("phase %s failed rc=%d" % (p, r.returncode))
                return r.returncode
        return 0
    log("unknown phase %r (use: folds | finalize)" % phase)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        log("CRASH: %s: %s" % (type(e).__name__, e))
        log(traceback.format_exc())
        raise
