#!/usr/bin/env python3
"""FS-NHL analysis part 2: walk-forward model benchmark (baselines, XGBoost, LightGBM).

Compares on strict chronological season folds:
  F1 train 2023-24 -> test 2024-25
  F2 train 2023-24..2024-25 -> test 2025-26
  F3 train 2023-24..2025-26 -> test 2026-27
Families:
  baselines: base_rate, Poisson GLM, NB2 (moment dispersion), logistic tail
  (a) GBDT count regressors (Poisson), tail converted with train-estimated NB dispersion
  (b) GBDT tail classifiers P(stat >= k) per threshold
  (c) monotonic-constrained GBDT tail classifier (pooled across k; monotone in line, minutes, usage)
  (d) residual-vs-market models on real-vig book contract lines
      (market-logit feature, market-logit offset, residual regressor y - fair)
Plus F3 Dec-2026 KXNHLPTS points forward check using fold-3 frozen models.

Reads compact parquet inputs from AGENT37_INPUT_DIR; writes JSON/CSV to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import gc
import json
import math
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

warnings.filterwarnings("ignore")

SEED = 20261227
B = int(os.environ.get("FS_NHL_B", "1000"))
QUICK = os.environ.get("FS_NHL_QUICK", "0") == "1"
FEE_TAKER = 0.07
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)

STATS = ["goals", "assists", "points", "sog"]
STAT_COL = {"goals": "y_goals", "assists": "y_assists", "points": "y_points", "sog": "y_sog"}
BASE_THRESH = {
    "goals": [1, 2, 3], "assists": [1, 2, 3],
    "points": [1, 2, 3], "sog": [1, 2, 3, 4, 5, 6],
}
FOLDS = [
    ("F1", ["2023-24"], "2024-25"),
    ("F2", ["2023-24", "2024-25"], "2025-26"),
    ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27"),
]

FEATURES = [
    "toi_prior", "toi_prior3", "toi_trend", "pp_toi_prior", "pp_toi_prior3",
    "pp_share_prior", "pp_share_prior3", "pp_share_trend", "pp_unit_share_prior",
    "shifts_prior", "pos_D", "player_rest", "n_prior",
    "goal_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
    "point_rate60_prior", "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3",
    "adv_toi5", "adv_toi10", "adv_pp_toi10", "adv_pp_share5", "adv_pp_share10",
    "pp_toi_ma10", "pp_share_v_ma10", "goals60_ewm5", "assists60_ewm5",
    "points60_ma10", "sog60_ma10", "icf60_ma10", "on_cf_pct_ewm5",
    "shifts_ma10", "shifts_ewm5",
    "rest", "b2b", "three_in_four", "tz_shift", "east_shift", "travel_km",
    "backup", "goalie_b2b", "g_workload", "home",
    "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_rest", "opp_b2b", "opp_three_in_four", "opp_backup", "opp_goalie_b2b",
    "opp_g_workload", "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10",
    "opp_team_sog_a10",
]
MONO_POS = {
    "toi_prior", "toi_prior3", "pp_toi_prior", "pp_share_prior", "pp_unit_share_prior",
    "shifts_prior", "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
    "sog_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior3",
    "point_rate60_prior3", "sog_rate60_prior3", "adv_toi5", "adv_toi10",
    "adv_pp_toi10", "pp_toi_ma10", "team_gf10", "team_sog_f10",
    "opp_team_ga10", "opp_team_sog_a10", "opp_backup", "opp_goalie_b2b",
}
CFG = {
    "A": {"max_depth": 3, "eta": 0.05, "rounds": 150, "subsample": 0.85, "colsample": 0.80,
          "min_child_weight": 50, "reg_lambda": 2.0, "num_leaves": 15, "learning_rate": 0.05,
          "feature_fraction": 0.80, "bagging_fraction": 0.85, "bagging_freq": 1,
          "min_child_samples": 50, "lambda_l2": 2.0},
    "B": {"max_depth": 5, "eta": 0.03, "rounds": 250, "subsample": 0.80, "colsample": 0.70,
          "min_child_weight": 100, "reg_lambda": 5.0, "num_leaves": 31, "learning_rate": 0.03,
          "feature_fraction": 0.70, "bagging_fraction": 0.80, "bagging_freq": 1,
          "min_child_samples": 100, "lambda_l2": 5.0},
}
if QUICK:
    for _c in CFG.values():
        _c["rounds"] = 8
        _c["eta"] = 0.2
        _c["learning_rate"] = 0.2


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def kalshi_fee(p, rate=FEE_TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, dtype=float), -35, 35)))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return out
    order = idx[np.argsort(p[idx], kind="mergesort")]
    mm = len(idx)
    prev = 1.0
    for rank in range(mm, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * mm / rank)
        out[i] = min(1.0, val)
        prev = val
    return out


class SeasonBoot:
    def __init__(self, groups, seed):
        s = pd.Series(np.asarray(groups, dtype=object))
        s = s.where(s.notna(), "NA").astype(str).replace({"nan": "NA", "None": "NA", "<NA>": "NA"})
        codes, uniq = pd.factorize(s, sort=False)
        if (codes < 0).any():
            codes = np.where(codes < 0, len(uniq), codes)
        self.codes = codes
        self.C = max(int(codes.max()) + 1, 1)
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C), size=B).astype(np.float64)

    def mean_ci(self, vals, mask=None):
        vals = np.asarray(vals, dtype=float)
        codes = self.codes
        if mask is not None:
            vals = vals[mask]
            codes = codes[mask]
        if len(vals) < 1:
            return None
        sums = np.bincount(codes, weights=vals, minlength=self.C)
        cnts = np.bincount(codes, minlength=self.C).astype(float)
        den = self.W @ cnts
        num = self.W @ sums
        ok = den > 0
        if not ok.any():
            return None
        boot = np.full(B, np.nan)
        boot[ok] = num[ok] / den[ok]
        boot = boot[np.isfinite(boot)]
        if len(boot) < 5:
            return None
        est = float(np.nanmean(vals))
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p_le0 = float((1 + np.sum(boot <= 0)) / (len(boot) + 1))
        p_ge0 = float((1 + np.sum(boot >= 0)) / (len(boot) + 1))
        return {"n": int(len(vals)), "est": est, "lo": float(lo), "hi": float(hi),
                "p_le0": min(1.0, p_le0), "p_ge0": min(1.0, p_ge0)}


def brier_logloss(y, p):
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 1e-7, 1 - 1e-7)
    b = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return b, ll


def ece_buckets(y, p):
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    edges = np.linspace(0.0, 1.0, 11)
    buckets = []
    ece = 0.0
    n_all = len(y)
    for i in range(10):
        lo, hi = edges[i], edges[i + 1]
        if i < 9:
            m = (p >= lo) & (p < hi)
        else:
            m = (p >= lo) & (p <= hi)
        n = int(m.sum())
        if n > 0:
            mp = float(np.mean(p[m]))
            hy = float(np.mean(y[m]))
            buckets.append({"lo": round(float(lo), 2), "hi": round(float(hi), 2), "n": n,
                            "mean_p": mp, "hit": hy})
            ece += (n / n_all) * abs(hy - mp)
    return float(ece), buckets


def build_X(df, features, medians=None):
    cols = []
    for c in features:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=np.float64)
        else:
            v = np.full(len(df), np.nan)
        cols.append(v)
    X = np.vstack(cols).T.astype(np.float64) if cols else np.zeros((len(df), 0))
    if medians is None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            medians = np.nanmedian(X, axis=0)
        medians = np.where(np.isfinite(medians), medians, 0.0)
    X = np.where(np.isfinite(X), X, medians)
    X = np.clip(X, -1e6, 1e6)
    return X.astype(np.float32), medians


def fit_xgb(Xtr, ytr, Xte, cfg, kind, mono=None, base_tr=None, base_te=None):
    import xgboost as xgb
    params = {
        "tree_method": "hist", "nthread": 4, "seed": SEED,
        "max_depth": cfg["max_depth"], "eta": cfg["eta"],
        "subsample": cfg["subsample"], "colsample_bytree": cfg["colsample"],
        "min_child_weight": cfg["min_child_weight"], "reg_lambda": cfg["reg_lambda"],
    }
    if kind == "binary":
        params.update({"objective": "binary:logistic", "eval_metric": "logloss"})
    elif kind == "poisson":
        params.update({"objective": "count:poisson", "eval_metric": "poisson-nloglik"})
    else:
        params.update({"objective": "reg:squarederror", "eval_metric": "rmse"})
    if mono is not None:
        params["monotone_constraints"] = tuple(int(v) for v in mono)
    dtr = xgb.DMatrix(Xtr, label=ytr, base_margin=base_tr, missing=np.nan)
    dte = xgb.DMatrix(Xte, base_margin=base_te, missing=np.nan)
    bst = xgb.train(params, dtr, num_boost_round=cfg["rounds"], verbose_eval=False)
    return bst.predict(dte), bst


def fit_lgb(Xtr, ytr, Xte, cfg, kind, mono=None, base_tr=None, base_te=None):
    import lightgbm as lgb
    params = {
        "num_threads": 4, "seed": SEED, "verbosity": -1,
        "max_depth": cfg["max_depth"], "num_leaves": cfg["num_leaves"],
        "learning_rate": cfg["learning_rate"], "feature_fraction": cfg["feature_fraction"],
        "bagging_fraction": cfg["bagging_fraction"], "bagging_freq": cfg["bagging_freq"],
        "min_child_samples": cfg["min_child_samples"], "lambda_l2": cfg["lambda_l2"],
    }
    if kind == "binary":
        params["objective"] = "binary"
        params["metric"] = "binary_logloss"
    elif kind == "poisson":
        params["objective"] = "poisson"
    else:
        params["objective"] = "regression"
    if mono is not None:
        params["monotone_constraints"] = [int(v) for v in mono]
    if base_tr is not None:
        dtr = lgb.Dataset(Xtr, label=ytr, init_score=base_tr)
    else:
        dtr = lgb.Dataset(Xtr, label=ytr)
    bst = lgb.train(params, dtr, num_boost_round=cfg["rounds"])
    if kind == "binary" and base_te is not None:
        raw = bst.predict(Xte, raw_score=True)
        return sigmoid(raw + base_te), bst
    return bst.predict(Xte), bst


def fit_model(lib, kind, Xtr, ytr, Xte, cfg, mono=None, base_tr=None, base_te=None):
    if lib == "xgb":
        return fit_xgb(Xtr, ytr, Xte, cfg, kind, mono, base_tr, base_te)
    return fit_lgb(Xtr, ytr, Xte, cfg, kind, mono, base_tr, base_te)


def nb_tail(mu, alpha, k):
    mu = np.clip(np.asarray(mu, dtype=float), 1e-8, None)
    alpha = max(float(alpha), 1e-5)
    r = 1.0 / alpha
    p = r / (r + mu)
    return nbinom.sf(k - 1, r, p)


def poisson_tail(mu, k):
    mu = np.clip(np.asarray(mu, dtype=float), 1e-8, None)
    return poisson.sf(k - 1, mu)


def estimate_alpha(y, mu):
    y = np.asarray(y, dtype=float)
    mu = np.clip(np.asarray(mu, dtype=float), 1e-6, None)
    den = float(np.mean(mu ** 2))
    if den <= 0:
        return 1e-4
    num = float(np.mean((y - mu) ** 2 - mu))
    return max(num / den, 1e-4)


def tune_cfg(tr_df, lib, family):
    dates = sorted(tr_df["date_et"].astype(str).unique())
    if len(dates) >= 5:
        val_dates = set(dates[int(len(dates) * 0.8):])
        vmask = tr_df["date_et"].astype(str).isin(val_dates).to_numpy()
    else:
        vmask = np.zeros(len(tr_df), dtype=bool)
        vmask[-max(1, len(tr_df) // 5):] = True
    sub = tr_df.loc[~vmask]
    val = tr_df.loc[vmask]
    if len(sub) < 100 or len(val) < 30:
        return "A", CFG["A"]
    Xs, med = build_X(sub, FEATURES)
    Xv, _ = build_X(val, FEATURES, med)
    best = None
    for cname in ["A", "B"]:
        cfg = CFG[cname]
        if family == "tail":
            ytr = (sub["y_points"].to_numpy() >= 1).astype(float)
            yv = (val["y_points"].to_numpy() >= 1).astype(float)
            p, _ = fit_model(lib, "binary", Xs, ytr, Xv, cfg)
            _, ll = brier_logloss(yv, p)
            metric = ll
        else:
            ytr = sub["y_points"].to_numpy(dtype=float)
            yv = val["y_points"].to_numpy(dtype=float)
            p, _ = fit_model(lib, "poisson", Xs, ytr, Xv, cfg)
            metric = float(np.mean((np.clip(p, 0, None) - yv) ** 2))
        if best is None or metric < best[1]:
            best = (cname, metric)
    return best[0], CFG[best[0]]


def contracts_eval(p_yes, df, seed, tag):
    """Evaluate p_yes (P(over)) on contract rows; returns metrics dict."""
    y = df["y_over"].to_numpy(dtype=float)
    fair = df["fair_yes"].to_numpy(dtype=float)
    ask_yes = df["ask_yes"].to_numpy(dtype=float)
    ask_no = df["ask_no"].to_numpy(dtype=float)
    p = np.clip(np.asarray(p_yes, dtype=float), 1e-7, 1 - 1e-7)
    b, ll = brier_logloss(y, p)
    ece, buckets = ece_buckets(y, p)
    bm, llm = brier_logloss(y, np.clip(fair, 1e-7, 1 - 1e-7))
    sb = SeasonBoot(df["gid"].to_numpy(), seed=seed)
    diff = (p - y) ** 2 - (np.clip(fair, 1e-7, 1 - 1e-7) - y) ** 2
    dm = sb.mean_ci(diff)
    # ROI selection both sides, positive EV after fee
    ev_yes = p - (ask_yes + kalshi_fee(ask_yes))
    ev_no = (1.0 - p) - (ask_no + kalshi_fee(ask_no))
    choose_yes = ev_yes >= ev_no
    ev = np.where(choose_yes, ev_yes, ev_no)
    sel = np.isfinite(ev) & np.isfinite(ask_yes) & np.isfinite(ask_no) & (ev > 0)
    roi_res = {"n_selected": int(sel.sum())}
    if sel.sum() > 0:
        side_yes = choose_yes[sel]
        ask = np.where(side_yes, ask_yes[sel], ask_no[sel])
        hit = np.where(side_yes, y[sel], 1.0 - y[sel])
        cost = ask + kalshi_fee(ask)
        ret = (hit - cost) / cost
        sbr = SeasonBoot(df["gid"].to_numpy()[sel], seed=seed + 77)
        rr = sbr.mean_ci(ret)
        roi_res.update({
            "n_yes": int(side_yes.sum()), "n_no": int((~side_yes).sum()),
            "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask)),
            "mean_ev": float(np.mean(ev[sel])),
            "roi_pct": rr["est"] * 100.0 if rr else None,
            "roi_ci": [rr["lo"] * 100.0, rr["hi"] * 100.0] if rr else None,
            "p_roi_le0": rr["p_le0"] if rr else None,
        })
    return {
        "brier": b, "logloss": ll, "ece": ece,
        "brier_market_fair": bm, "logloss_market_fair": llm,
        "delta_brier_vs_market": dm["est"] if dm else None,
        "delta_brier_ci": [dm["lo"], dm["hi"]] if dm else None,
        "p_model_beats_market": dm["p_le0"] if dm else None,
        "roi_selection": roi_res,
        "_buckets": buckets,
    }


def main():
    panel = pd.read_parquet(IN / "panel.parquet")
    panel["gid"] = panel["gid"].astype(str)
    panel["pid"] = panel["pid"].astype(str)
    panel["season"] = panel["season"].astype(str)
    panel["date_et"] = panel["date_et"].astype(str)
    for c in FEATURES:
        if c in panel.columns:
            panel[c] = pd.to_numeric(panel[c], errors="coerce").astype("float32")
        else:
            panel[c] = np.nan
    if QUICK:
        parts = []
        for i, (s, g) in enumerate(panel.groupby("season", sort=False)):
            parts.append(g.sample(min(len(g), 3500), random_state=SEED + i))
        panel = pd.concat(parts, ignore_index=True)

    contracts = pd.read_parquet(IN / "contracts_lines.parquet")
    contracts["gid"] = contracts["gid"].astype(str)
    contracts["pid"] = contracts["pid"].astype(str)
    contracts["season"] = contracts["season"].astype(str)
    contracts["stat"] = contracts["market"].map({"player_points": "points", "player_shots_on_goal": "sog"})
    contracts["k"] = np.floor(pd.to_numeric(contracts["line"], errors="coerce")).astype(int) + 1
    contracts["market_is_sog"] = (contracts["market"] == "player_shots_on_goal").astype(float)
    contracts = contracts[pd.to_numeric(contracts["books"], errors="coerce") >= 2].copy()
    # join panel features for contract rows
    fcols = ["gid", "pid"] + [c for c in FEATURES]
    contracts = contracts.merge(panel[fcols], on=["gid", "pid"], how="left", suffixes=("", "_p"))
    contracts["fair_yes"] = pd.to_numeric(contracts["fair_yes"], errors="coerce").clip(1e-6, 1 - 1e-6)
    contracts["fair_logit"] = logit(contracts["fair_yes"].to_numpy())
    contracts["line"] = pd.to_numeric(contracts["line"], errors="coerce")
    contracts["y_over"] = pd.to_numeric(contracts["y_over"], errors="coerce")
    contracts["y_no"] = 1.0 - contracts["y_over"]
    if QUICK:
        c_parts = [g.sample(min(len(g), 1800), random_state=SEED + i)
                   for i, (_, g) in enumerate(contracts.groupby("season", sort=False))]
        contracts = pd.concat(c_parts, ignore_index=True)

    f3t = None
    f3path = IN / "f3_matched.parquet"
    if f3path.exists():
        f3raw = pd.read_parquet(f3path)
        f3raw["gid"] = f3raw["gid"].fillna(f3raw["ticker"]).astype(str)
        f3raw["pid"] = f3raw["pid"].astype(str)
        f3v = f3raw[f3raw["result"].astype(str).isin(["yes", "no"])].copy()
        yes = f3v[f3v["side"].astype(str).str.lower() == "yes"].copy()
        no = f3v[f3v["side"].astype(str).str.lower() == "no"][["ticker", "ask", "mid_p", "hit"]].rename(
            columns={"ask": "ask_no", "mid_p": "mid_no", "hit": "hit_no"})
        f3t = yes.merge(no, on="ticker", how="left")
        f3t["y_yes"] = (f3t["result"].astype(str).str.lower() == "yes").astype(int)
        f3t["ask_yes"] = pd.to_numeric(f3t["ask"], errors="coerce")
        f3t["mid_yes"] = pd.to_numeric(f3t["mid_p"], errors="coerce")
        f3t["ask_no"] = pd.to_numeric(f3t["ask_no"], errors="coerce")
        f3t["mid_no"] = pd.to_numeric(f3t["mid_no"], errors="coerce")
        f3t["line"] = pd.to_numeric(f3t["line"], errors="coerce")
        f3t["k"] = np.floor(f3t["line"]).astype(int) + 1
        f3t["market_is_sog"] = 0.0
        f3t = f3t[f3t["panel_matched"] == True].copy()
        if QUICK:
            f3t = f3t.sample(min(len(f3t), 1200), random_state=SEED).copy()

    panel_metrics = []
    panel_delta = []
    panel_cal = []
    contracts_metrics = []
    contracts_cal = []
    resid_metrics = []
    f3_metrics = []
    configs_used = {}

    for fold_idx, (fold, train_seasons, test_season) in enumerate(FOLDS):
        tr = panel[panel["season"].isin(train_seasons)].copy()
        te = panel[panel["season"] == test_season].copy()
        if len(tr) < 200 or len(te) < 50:
            continue
        Xtr, med = build_X(tr, FEATURES)
        Xte, _ = build_X(te, FEATURES, med)
        ntr, nte = len(tr), len(te)
        sb_panel = SeasonBoot(te["gid"].to_numpy(), seed=SEED + 100 + fold_idx)

        # choose configs from training-only validation
        cfg_xgb_tail, _ = tune_cfg(tr, "xgb", "tail")
        cfg_lgb_tail, _ = tune_cfg(tr, "lgb", "tail")
        cfg_xgb_reg, _ = tune_cfg(tr, "xgb", "reg")
        cfg_lgb_reg, _ = tune_cfg(tr, "lgb", "reg")
        configs_used[fold] = {"xgb_tail": cfg_xgb_tail, "lgb_tail": cfg_lgb_tail,
                              "xgb_reg": cfg_xgb_reg, "lgb_reg": cfg_lgb_reg}

        preds = {}

        # base rate
        for stat in STATS:
            col = STAT_COL[stat]
            ytr_raw = tr[col].to_numpy(dtype=float)
            for k in BASE_THRESH[stat]:
                preds[(stat, k, "base_rate")] = np.full(nte, float(np.mean(ytr_raw >= k)))

        # Poisson GLM + NB2
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import PoissonRegressor, LogisticRegression
        for stat in STATS:
            col = STAT_COL[stat]
            ytr_raw = tr[col].to_numpy(dtype=float)
            sc = StandardScaler()
            Xs_tr = sc.fit_transform(Xtr)
            Xs_te = sc.transform(Xte)
            glm = PoissonRegressor(alpha=1.0, max_iter=150, tol=1e-3)
            glm.fit(Xs_tr, ytr_raw)
            mu_tr = np.clip(glm.predict(Xs_tr), 1e-6, None)
            mu_te = np.clip(glm.predict(Xs_te), 1e-6, None)
            alpha = estimate_alpha(ytr_raw, mu_tr)
            for k in BASE_THRESH[stat]:
                preds[(stat, k, "poisson_glm")] = poisson_tail(mu_te, k)
                preds[(stat, k, "nb2")] = nb_tail(mu_te, alpha, k)
            # logistic tail
            for k in BASE_THRESH[stat]:
                yt = (ytr_raw >= k).astype(int)
                if yt.sum() == 0 or yt.sum() == len(yt):
                    p = np.full(nte, float(yt.mean()))
                else:
                    lr = LogisticRegression(C=0.5, max_iter=80, tol=1e-3, solver="lbfgs")
                    lr.fit(Xs_tr, yt)
                    p = lr.predict_proba(Xs_te)[:, 1]
                preds[(stat, k, "logit_tail")] = p

        # (a) GBDT count regressors
        for stat in STATS:
            col = STAT_COL[stat]
            ytr_raw = tr[col].to_numpy(dtype=float)
            for lib, mname, cname in [("xgb", "xgb_reg", cfg_xgb_reg), ("lgb", "lgbm_reg", cfg_lgb_reg)]:
                mu_te, bst = fit_model(lib, "poisson", Xtr, ytr_raw, Xte, CFG[cname])
                mu_tr, _ = fit_model(lib, "poisson", Xtr, ytr_raw, Xtr, CFG[cname])
                mu_te = np.clip(mu_te, 1e-6, None)
                mu_tr = np.clip(mu_tr, 1e-6, None)
                alpha = estimate_alpha(ytr_raw, mu_tr)
                for k in BASE_THRESH[stat]:
                    preds[(stat, k, mname)] = nb_tail(mu_te, alpha, k)
                del bst, mu_tr, mu_te
            gc.collect()

        # (b) GBDT tail classifiers per threshold
        for stat in STATS:
            col = STAT_COL[stat]
            ytr_raw = tr[col].to_numpy(dtype=float)
            for k in BASE_THRESH[stat]:
                yt = (ytr_raw >= k).astype(float)
                for lib, mname, cname in [("xgb", "xgb_tail", cfg_xgb_tail), ("lgb", "lgbm_tail", cfg_lgb_tail)]:
                    p, bst = fit_model(lib, "binary", Xtr, yt, Xte, CFG[cname])
                    preds[(stat, k, mname)] = np.clip(p, 1e-7, 1 - 1e-7)
                    del bst
            gc.collect()

        # (c) monotonic-constrained pooled classifier (monotone in line -1, usage/minutes +1)
        mono = [1 if f in MONO_POS else 0 for f in FEATURES] + [-1]
        for stat in STATS:
            col = STAT_COL[stat]
            ytr_raw = tr[col].to_numpy(dtype=float)
            ks = BASE_THRESH[stat]
            nk = len(ks)
            Xstack = np.tile(Xtr, (nk, 1))
            line_col = np.repeat(np.array([k - 0.5 for k in ks], dtype=np.float32), ntr)[:, None]
            Xstack = np.hstack([Xstack, line_col]).astype(np.float32)
            ystack = np.concatenate([(ytr_raw >= k).astype(float) for k in ks])
            dummy = np.hstack([Xte, np.zeros((nte, 1), dtype=np.float32)]).astype(np.float32)
            for lib, mname, cname in [("xgb", "xgb_mono", cfg_xgb_tail), ("lgb", "lgbm_mono", cfg_lgb_tail)]:
                _, bst = fit_model(lib, "binary", Xstack, ystack, dummy, CFG[cname], mono=mono)
                if lib == "xgb":
                    import xgboost as xgb
                    for k in ks:
                        Xk = np.hstack([Xte, np.full((nte, 1), k - 0.5, dtype=np.float32)]).astype(np.float32)
                        p = bst.predict(xgb.DMatrix(Xk, missing=np.nan))
                        preds[(stat, k, mname)] = np.clip(p, 1e-7, 1 - 1e-7)
                else:
                    for k in ks:
                        Xk = np.hstack([Xte, np.full((nte, 1), k - 0.5, dtype=np.float32)]).astype(np.float32)
                        p = bst.predict(Xk)
                        preds[(stat, k, mname)] = np.clip(p, 1e-7, 1 - 1e-7)
                del bst
            del Xstack, ystack, line_col
            gc.collect()

        # panel metrics + calibration + paired deltas
        models_all = ["base_rate", "poisson_glm", "nb2", "logit_tail",
                      "xgb_reg", "lgbm_reg", "xgb_tail", "lgbm_tail", "xgb_mono", "lgbm_mono"]
        gbdt_models = ["xgb_reg", "lgbm_reg", "xgb_tail", "lgbm_tail", "xgb_mono", "lgbm_mono"]
        baselines = ["base_rate", "poisson_glm", "nb2", "logit_tail"]
        for stat in STATS:
            col = STAT_COL[stat]
            y_raw = te[col].to_numpy(dtype=float)
            for k in BASE_THRESH[stat]:
                y = (y_raw >= k).astype(float)
                cell_briers = {}
                cell_ll = {}
                for m in models_all:
                    p = preds[(stat, k, m)]
                    b, ll = brier_logloss(y, p)
                    ece, buckets = ece_buckets(y, p)
                    cell_briers[m] = b; cell_ll[m] = ll
                    panel_metrics.append({
                        "fold": fold, "season": test_season, "stat": stat, "k": int(k),
                        "model": m, "n": int(nte), "brier": b, "logloss": ll, "ece": ece,
                    })
                    if k in BASE_THRESH[stat][:2]:
                        for bk in buckets:
                            panel_cal.append({"fold": fold, "season": test_season, "stat": stat,
                                              "k": int(k), "model": m, **bk})
                yv = y
                for m in models_all:
                    p = preds[(stat, k, m)]
                    diff_b = (p - yv) ** 2 - (preds[(stat, k, "base_rate")] - yv) ** 2
                    db = sb_panel.mean_ci(diff_b)
                    pl = np.clip(p, 1e-7, 1 - 1e-7)
                    plb = np.clip(preds[(stat, k, "base_rate")], 1e-7, 1 - 1e-7)
                    diff_l = (-(yv * np.log(pl) + (1 - yv) * np.log(1 - pl))) - \
                             (-(yv * np.log(plb) + (1 - yv) * np.log(1 - plb)))
                    dl = sb_panel.mean_ci(diff_l)
                    panel_delta.append({
                        "fold": fold, "season": test_season, "stat": stat, "k": int(k),
                        "model": m, "comparison": "base_rate",
                        "delta_brier": db["est"] if db else None,
                        "delta_brier_ci": [db["lo"], db["hi"]] if db else None,
                        "p_model_better": db["p_le0"] if db else None,
                        "delta_logloss": dl["est"] if dl else None,
                        "p_model_better_ll": dl["p_le0"] if dl else None,
                    })
                best_base = min(baselines, key=lambda m: cell_briers[m])
                for m in gbdt_models:
                    p = preds[(stat, k, m)]
                    pb = preds[(stat, k, best_base)]
                    diff_b = (p - yv) ** 2 - (pb - yv) ** 2
                    db = sb_panel.mean_ci(diff_b)
                    pl = np.clip(p, 1e-7, 1 - 1e-7)
                    plb = np.clip(pb, 1e-7, 1 - 1e-7)
                    diff_l = (-(yv * np.log(pl) + (1 - yv) * np.log(1 - pl))) - \
                             (-(yv * np.log(plb) + (1 - yv) * np.log(1 - plb)))
                    dl = sb_panel.mean_ci(diff_l)
                    panel_delta.append({
                        "fold": fold, "season": test_season, "stat": stat, "k": int(k),
                        "model": m, "comparison": f"best_baseline:{best_base}",
                        "delta_brier": db["est"] if db else None,
                        "delta_brier_ci": [db["lo"], db["hi"]] if db else None,
                        "p_model_better": db["p_le0"] if db else None,
                        "delta_logloss": dl["est"] if dl else None,
                        "p_model_better_ll": dl["p_le0"] if dl else None,
                    })

        # ----- contracts test rows -----
        test_pos = te[["gid", "pid"]].reset_index(drop=True).copy()
        test_pos["_pos"] = np.arange(len(test_pos))
        ctest = contracts[contracts["season"] == test_season].merge(test_pos, on=["gid", "pid"], how="inner")
        resid_bundle = None
        if len(ctest) >= 30:
            # cache positions by (stat,k)
            for m in models_all + ["market_fair"]:
                p_all = np.full(len(ctest), np.nan)
                if m == "market_fair":
                    p_all[:] = ctest["fair_yes"].to_numpy(dtype=float)
                else:
                    for (stat, k), idx in ctest.groupby(["stat", "k"]).groups.items():
                        if (stat, k, m) not in preds:
                            continue
                        pos = ctest.loc[idx, "_pos"].to_numpy(dtype=int)
                        p_all[ctest.index.get_indexer(idx)] = preds[(stat, k, m)][pos]
                if np.isfinite(p_all).mean() < 0.99:
                    continue
                for scope, mask in [("ALL", np.ones(len(ctest), dtype=bool))] + [
                    (mk, (ctest["market"] == mk).to_numpy()) for mk in ["player_points", "player_shots_on_goal"]
                ]:
                    if mask.sum() < 30:
                        continue
                    sub = ctest.loc[mask]
                    res = contracts_eval(p_all[mask], sub, seed=SEED + 200 + fold_idx * 1000 + len(contracts_metrics), tag=m)
                    buckets = res.pop("_buckets")
                    row = {"fold": fold, "season": test_season, "model": m, "scope": scope,
                           "n": int(mask.sum()), "games": int(sub["gid"].nunique()), **res}
                    contracts_metrics.append(row)
                    if scope == "ALL":
                        for bk in buckets:
                            contracts_cal.append({"fold": fold, "season": test_season, "model": m, **bk})
            # residual-vs-market models trained on contracts in train seasons
            ctr = contracts[contracts["season"].isin(train_seasons)].copy()
            if len(ctr) >= 200:
                R_BASE = FEATURES + ["line", "market_is_sog"]
                R_FEAT = R_BASE + ["fair_logit"]
                R_RES = R_BASE + ["fair_yes"]
                Xr_tr, med_r = build_X(ctr, R_BASE)
                Xr_te, _ = build_X(ctest, R_BASE, med_r)
                Xf_tr, med_f = build_X(ctr, R_FEAT)
                Xf_te, _ = build_X(ctest, R_FEAT, med_f)
                Xres_tr, med_res = build_X(ctr, R_RES)
                Xres_te, _ = build_X(ctest, R_RES, med_res)
                ytr_r = ctr["y_over"].to_numpy(dtype=float)
                fair_tr = ctr["fair_yes"].to_numpy(dtype=float)
                fair_te = ctest["fair_yes"].to_numpy(dtype=float)
                off_tr = logit(fair_tr)
                off_te = logit(fair_te)
                # residual config tune on train contracts last 20% dates
                cdates = sorted(ctr["slate_date_et"].astype(str).unique()) if "slate_date_et" in ctr.columns else []
                if len(cdates) >= 5:
                    vdates = set(cdates[int(len(cdates) * 0.8):])
                    vm = ctr["slate_date_et"].astype(str).isin(vdates).to_numpy()
                else:
                    vm = np.zeros(len(ctr), dtype=bool)
                    vm[-max(1, len(ctr) // 5):] = True
                subc = ctr.loc[~vm]; valc = ctr.loc[vm]
                cfg_res = {}
                for lib in ["xgb", "lgb"]:
                    best = None
                    if len(subc) > 100 and len(valc) > 30:
                        Xsu, m1 = build_X(subc, R_FEAT); Xvu, _ = build_X(valc, R_FEAT, m1)
                        for cn in ["A", "B"]:
                            pv, _ = fit_model(lib, "binary", Xsu, subc["y_over"].to_numpy(float), Xvu, CFG[cn])
                            _, llv = brier_logloss(valc["y_over"].to_numpy(float), pv)
                            if best is None or llv < best[1]:
                                best = (cn, llv)
                    cfg_res[lib] = best[0] if best else "A"
                # fit models
                resid_preds = {}
                # logistic baseline with market + features
                from sklearn.preprocessing import StandardScaler
                sc = StandardScaler()
                Xf_tr_s = sc.fit_transform(Xf_tr)
                Xf_te_s = sc.transform(Xf_te)
                lr = LogisticRegression(C=0.5, max_iter=100, tol=1e-3, solver="lbfgs")
                lr.fit(Xf_tr_s, ytr_r)
                resid_preds["resid_logit"] = lr.predict_proba(Xf_te_s)[:, 1]
                for lib, mf, mo, mr in [("xgb", "xgb_mkt_feat", "xgb_mkt_off", "xgb_resid_reg"),
                                         ("lgb", "lgbm_mkt_feat", "lgbm_mkt_off", "lgbm_resid_reg")]:
                    cfg = CFG[cfg_res[lib]]
                    p1, _ = fit_model(lib, "binary", Xf_tr, ytr_r, Xf_te, cfg)
                    resid_preds[mf] = np.clip(p1, 1e-7, 1 - 1e-7)
                    p2, _ = fit_model(lib, "binary", Xr_tr, ytr_r, Xr_te, cfg, base_tr=off_tr, base_te=off_te)
                    resid_preds[mo] = np.clip(p2, 1e-7, 1 - 1e-7)
                    p3, _ = fit_model(lib, "reg", Xres_tr, ytr_r - fair_tr, Xres_te, cfg)
                    resid_preds[mr] = np.clip(fair_te + p3, 1e-7, 1 - 1e-7)
                resid_bundle = {"cfg_res": cfg_res, "med_r": med_r, "med_f": med_f, "med_res": med_res,
                                "bst": {}, "R_BASE": R_BASE, "R_FEAT": R_FEAT, "R_RES": R_RES}
                for m, p_all in resid_preds.items():
                    for scope, mask in [("ALL", np.ones(len(ctest), dtype=bool))] + [
                        (mk, (ctest["market"] == mk).to_numpy()) for mk in ["player_points", "player_shots_on_goal"]
                    ]:
                        if mask.sum() < 30:
                            continue
                        sub = ctest.loc[mask]
                        res = contracts_eval(p_all[mask], sub, seed=SEED + 300 + fold_idx * 1000 + len(resid_metrics), tag=m)
                        buckets = res.pop("_buckets")
                        row = {"fold": fold, "season": test_season, "model": m, "scope": scope,
                               "n": int(mask.sum()), "games": int(sub["gid"].nunique()), **res}
                        resid_metrics.append(row)
                        if scope == "ALL":
                            for bk in buckets:
                                contracts_cal.append({"fold": fold, "season": test_season, "model": m, **bk})

        # ----- F3 forward check (fold 3, 2026-27) -----
        if test_season == "2026-27" and f3t is not None and len(f3t) >= 30:
            f3p = f3t.merge(test_pos, on=["gid", "pid"], how="inner")
            if len(f3p) >= 30:
                # panel tail models
                for m in models_all:
                    p_all = np.full(len(f3p), np.nan)
                    for k, idx in f3p.groupby("k").groups.items():
                        if ("points", int(k), m) not in preds:
                            continue
                        pos = f3p.loc[idx, "_pos"].to_numpy(dtype=int)
                        p_all[f3p.index.get_indexer(idx)] = preds[("points", int(k), m)][pos]
                    if np.isfinite(p_all).mean() < 0.99:
                        continue
                    y = f3p["y_yes"].to_numpy(dtype=float)
                    p = np.clip(p_all, 1e-7, 1 - 1e-7)
                    b, ll = brier_logloss(y, p)
                    ece, _ = ece_buckets(y, p)
                    ask_b, _ = brier_logloss(y, np.clip(f3p["ask_yes"].to_numpy(float), 1e-7, 1 - 1e-7))
                    mid_b, mid_ll = brier_logloss(y, np.clip(f3p["mid_yes"].to_numpy(float), 1e-7, 1 - 1e-7))
                    sb = SeasonBoot(f3p["gid"].to_numpy(), seed=SEED + 500 + len(f3_metrics))
                    diff = (p - y) ** 2 - (np.clip(f3p["mid_yes"].to_numpy(float), 1e-7, 1 - 1e-7) - y) ** 2
                    dm = sb.mean_ci(diff)
                    # ROI selection both sides
                    ask_yes = f3p["ask_yes"].to_numpy(float)
                    ask_no = f3p["ask_no"].to_numpy(float)
                    ev_yes = p - (ask_yes + kalshi_fee(ask_yes))
                    ev_no = (1 - p) - (ask_no + kalshi_fee(ask_no))
                    choose_yes = ev_yes >= ev_no
                    ev = np.where(choose_yes, ev_yes, ev_no)
                    sel = np.isfinite(ev) & np.isfinite(ask_yes) & np.isfinite(ask_no) & (ev > 0)
                    roi_res = {"n_selected": int(sel.sum())}
                    if sel.sum() > 0:
                        sy = choose_yes[sel]
                        ask = np.where(sy, ask_yes[sel], ask_no[sel])
                        hit = np.where(sy, y[sel], 1 - y[sel])
                        cost = ask + kalshi_fee(ask)
                        ret = (hit - cost) / cost
                        sbr = SeasonBoot(f3p["gid"].to_numpy()[sel], seed=SEED + 555)
                        rr = sbr.mean_ci(ret)
                        roi_res.update({"n_yes": int(sy.sum()), "n_no": int((~sy).sum()),
                                        "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask)),
                                        "mean_ev": float(np.mean(ev[sel])),
                                        "roi_pct": rr["est"] * 100 if rr else None,
                                        "roi_ci": [rr["lo"] * 100, rr["hi"] * 100] if rr else None,
                                        "p_roi_le0": rr["p_le0"] if rr else None})
                    f3_metrics.append({
                        "fold": fold, "season": test_season, "model": m, "n": int(len(f3p)),
                        "games": int(f3p["gid"].nunique()), "brier": b, "logloss": ll, "ece": ece,
                        "brier_market_ask": ask_b, "brier_market_mid": mid_b,
                        "delta_brier_vs_mid": dm["est"] if dm else None,
                        "delta_brier_ci": [dm["lo"], dm["hi"]] if dm else None,
                        "p_model_beats_market": dm["p_le0"] if dm else None,
                        "roi_selection": roi_res,
                    })
                # residual model F3 application (remaining trained models from contract fold)
                if resid_bundle is not None:
                    # rebuild/train residual models once more to get objects (fast)
                    ctr = contracts[contracts["season"].isin(train_seasons)].copy()
                    R_BASE = FEATURES + ["line", "market_is_sog"]
                    R_FEAT = R_BASE + ["fair_logit"]
                    R_RES = R_BASE + ["fair_yes"]
                    Xr_tr, med_r = build_X(ctr, R_BASE); med_f = None; med_res = None
                    Xf_tr, med_f = build_X(ctr, R_FEAT); Xres_tr, med_res = build_X(ctr, R_RES)
                    ytr_r = ctr["y_over"].to_numpy(float)
                    fair_tr = ctr["fair_yes"].to_numpy(float)
                    off_tr = logit(fair_tr)
                    f3_models = {}
                    # F3 feature matrices: fair = mid_yes
                    f3p2 = f3p.copy()
                    f3p2["fair_yes"] = np.clip(f3p2["mid_yes"].to_numpy(float), 1e-6, 1 - 1e-6)
                    f3p2["fair_logit"] = logit(f3p2["fair_yes"].to_numpy(float))
                    Xr_f3, _ = build_X(f3p2, R_BASE, med_r)
                    Xf_f3, _ = build_X(f3p2, R_FEAT, med_f)
                    Xres_f3, _ = build_X(f3p2, R_RES, med_res)
                    off_f3 = logit(f3p2["fair_yes"].to_numpy(float))
                    # logistic
                    sc2 = StandardScaler()
                    sc2.fit(build_X(ctr, R_FEAT, med_f)[0])
                    lr2 = LogisticRegression(C=0.5, max_iter=100, tol=1e-3, solver="lbfgs")
                    lr2.fit(sc2.transform(build_X(ctr, R_FEAT, med_f)[0]), ytr_r)
                    f3_models["resid_logit"] = lr2.predict_proba(sc2.transform(Xf_f3))[:, 1]
                    cfg_res = resid_bundle.get("cfg_res", {"xgb": "A", "lgb": "A"})
                    for lib, mf, mo, mr in [("xgb", "xgb_mkt_feat", "xgb_mkt_off", "xgb_resid_reg"),
                                             ("lgb", "lgbm_mkt_feat", "lgbm_mkt_off", "lgbm_resid_reg")]:
                        cfg = CFG[cfg_res[lib]]
                        p1, _ = fit_model(lib, "binary", Xf_tr, ytr_r, Xf_f3, cfg)
                        f3_models[mf] = np.clip(p1, 1e-7, 1 - 1e-7)
                        p2, _ = fit_model(lib, "binary", Xr_tr, ytr_r, Xr_f3, cfg, base_tr=off_tr, base_te=off_f3)
                        f3_models[mo] = np.clip(p2, 1e-7, 1 - 1e-7)
                        p3, _ = fit_model(lib, "reg", Xres_tr, ytr_r - fair_tr, Xres_f3, cfg)
                        f3_models[mr] = np.clip(f3p2["fair_yes"].to_numpy(float) + p3, 1e-7, 1 - 1e-7)
                    y = f3p2["y_yes"].to_numpy(float)
                    for m, p_all in f3_models.items():
                        p = np.clip(p_all, 1e-7, 1 - 1e-7)
                        b, ll = brier_logloss(y, p)
                        ece, _ = ece_buckets(y, p)
                        ask_b, _ = brier_logloss(y, np.clip(f3p2["ask_yes"].to_numpy(float), 1e-7, 1 - 1e-7))
                        mid_b, _ = brier_logloss(y, np.clip(f3p2["mid_yes"].to_numpy(float), 1e-7, 1 - 1e-7))
                        sb = SeasonBoot(f3p2["gid"].to_numpy(), seed=SEED + 600 + len(f3_metrics))
                        diff = (p - y) ** 2 - (np.clip(f3p2["mid_yes"].to_numpy(float), 1e-7, 1 - 1e-7) - y) ** 2
                        dm = sb.mean_ci(diff)
                        ask_yes = f3p2["ask_yes"].to_numpy(float); ask_no = f3p2["ask_no"].to_numpy(float)
                        ev_yes = p - (ask_yes + kalshi_fee(ask_yes))
                        ev_no = (1 - p) - (ask_no + kalshi_fee(ask_no))
                        choose_yes = ev_yes >= ev_no
                        ev = np.where(choose_yes, ev_yes, ev_no)
                        sel = np.isfinite(ev) & np.isfinite(ask_yes) & np.isfinite(ask_no) & (ev > 0)
                        roi_res = {"n_selected": int(sel.sum())}
                        if sel.sum() > 0:
                            sy = choose_yes[sel]
                            ask = np.where(sy, ask_yes[sel], ask_no[sel])
                            hit = np.where(sy, y[sel], 1 - y[sel])
                            cost = ask + kalshi_fee(ask)
                            ret = (hit - cost) / cost
                            sbr = SeasonBoot(f3p2["gid"].to_numpy()[sel], seed=SEED + 655)
                            rr = sbr.mean_ci(ret)
                            roi_res.update({"n_yes": int(sy.sum()), "n_no": int((~sy).sum()),
                                            "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask)),
                                            "mean_ev": float(np.mean(ev[sel])),
                                            "roi_pct": rr["est"] * 100 if rr else None,
                                            "roi_ci": [rr["lo"] * 100, rr["hi"] * 100] if rr else None,
                                            "p_roi_le0": rr["p_le0"] if rr else None})
                        f3_metrics.append({
                            "fold": fold, "season": test_season, "model": m, "n": int(len(f3p2)),
                            "games": int(f3p2["gid"].nunique()), "brier": b, "logloss": ll, "ece": ece,
                            "brier_market_ask": ask_b, "brier_market_mid": mid_b,
                            "delta_brier_vs_mid": dm["est"] if dm else None,
                            "delta_brier_ci": [dm["lo"], dm["hi"]] if dm else None,
                            "p_model_beats_market": dm["p_le0"] if dm else None,
                            "roi_selection": roi_res,
                        })
        del preds
        gc.collect()

    out = {
        "meta": {
            "study": "full_season_nhl_edge_model_bench", "B": B, "seed": SEED,
            "quick": QUICK, "folds": FOLDS, "features": FEATURES,
            "thresholds": BASE_THRESH, "fee_rate": FEE_TAKER,
            "configs_used": configs_used,
            "feature_coverage_note": "travel_km/tz_shift/east_shift missing for 75% of 2026-27 rows (games_analysis ends 2026-10-20); median-imputed for linear baselines and NaN-handled by GBDT",
        },
        "panel_metrics": panel_metrics,
        "panel_delta": panel_delta,
        "panel_calibration": panel_cal,
        "contracts_metrics": contracts_metrics,
        "contracts_calibration": contracts_cal,
        "resid_metrics": resid_metrics,
        "f3_metrics": f3_metrics,
    }
    # BH across all panel model comparisons (Brier delta)
    pv = [r["p_model_better"] if r["p_model_better"] is not None else np.nan
          for r in panel_delta if r["comparison"] == "base_rate"]
    qv = bh_q(pv)
    for r, q in zip([r for r in panel_delta if r["comparison"] == "base_rate"], qv):
        r["q_brier_vs_base"] = float(q)
    pv2 = [r["p_model_better"] if r["p_model_better"] is not None else np.nan
           for r in panel_delta if str(r["comparison"]).startswith("best_baseline")]
    qv2 = bh_q(pv2)
    for r, q in zip([r for r in panel_delta if str(r["comparison"]).startswith("best_baseline")], qv2):
        r["q_brier_vs_best_baseline"] = float(q)
    # BH across contracts/resid model market comparisons and ROI tests
    allc = contracts_metrics + resid_metrics
    qc = bh_q([r.get("p_model_beats_market") if r.get("p_model_beats_market") is not None else np.nan for r in allc])
    for r, q in zip(allc, qc):
        r["q_beats_market"] = float(q)
    qr = bh_q([r["roi_selection"].get("p_roi_le0") if r["roi_selection"].get("p_roi_le0") is not None else np.nan for r in allc])
    for r, q in zip(allc, qr):
        r["roi_selection"]["q_roi"] = float(q)
    qf = bh_q([r.get("p_model_beats_market") if r.get("p_model_beats_market") is not None else np.nan for r in f3_metrics])
    for r, q in zip(f3_metrics, qf):
        r["q_beats_market"] = float(q)
    qfr = bh_q([r["roi_selection"].get("p_roi_le0") if r["roi_selection"].get("p_roi_le0") is not None else np.nan for r in f3_metrics])
    for r, q in zip(f3_metrics, qfr):
        r["roi_selection"]["q_roi"] = float(q)

    with open(OUT / "model_bench.json", "w") as fh:
        json.dump(safe(out), fh, indent=2)
    pd.DataFrame(panel_metrics).to_csv(OUT / "panel_metrics.csv", index=False)
    pd.DataFrame(contracts_metrics).to_csv(OUT / "contracts_metrics.csv", index=False)
    pd.DataFrame(resid_metrics).to_csv(OUT / "resid_metrics.csv", index=False)
    pd.DataFrame(f3_metrics).to_csv(OUT / "f3_metrics.csv", index=False)
    print(json.dumps({"panel_metrics": len(panel_metrics), "panel_delta": len(panel_delta),
                      "contracts_metrics": len(contracts_metrics), "resid_metrics": len(resid_metrics),
                      "f3_metrics": len(f3_metrics)}, indent=2))
    print("done model_bench")


if __name__ == "__main__":
    main()
