"""Full-season walk-forward GBDT benchmark (XGBoost/LightGBM) vs baselines.
Runs in an Agent37 sandbox; reads one sport's compact parquet files and writes
compact metrics/calibration/selection/summary outputs only (no raw pred dumps).
"""
import argparse, json, math, os, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from scipy.stats import norm, nbinom
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression, Ridge, PoissonRegressor
from sklearn.metrics import log_loss
import xgboost as xgb
import lightgbm as lgb

warnings.filterwarnings("ignore")
RNG = np.random.default_rng(20261227)
KS = 300

def find_file(name):
    cands = [Path(os.environ.get("AGENT37_INPUT_DIR", ".")), Path("."),
             Path(os.environ.get("AGENT37_INPUT_DIR", ".")) / "fs_gbdt_data"]
    for d in cands:
        p = d / name
        if p.exists():
            return str(p)
    raise FileNotFoundError(name)

def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))

def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))

def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = ~np.isnan(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    qv = ranked * m / np.arange(1, m + 1)
    # enforce monotonicity from largest p
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    out = np.empty(m)
    out[order] = qv
    q[ok] = out
    return q

def cluster_boot_ci(gids, vals, B=KS, stat="mean"):
    """cluster bootstrap CI for mean of per-row vals"""
    df = pd.DataFrame({"g": gids, "v": vals})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    g = len(agg)
    if g == 0:
        return (np.nan, np.nan)
    s = agg["sum"].to_numpy(); n = agg["count"].to_numpy()
    idx = RNG.integers(0, g, size=(B, g))
    means = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))

def cluster_p_mean(gids, vals):
    df = pd.DataFrame({"g": gids, "v": vals})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G < 2:
        return np.nan
    s = agg["sum"].to_numpy(); n = agg["count"].to_numpy()
    mean = s.sum() / n.sum()
    se = np.sqrt(np.sum((s - mean * n) ** 2) / (n.sum() ** 2)) * np.sqrt(G / (G - 1))
    if se <= 0 or not np.isfinite(se):
        return np.nan
    return float(2 * norm.sf(abs(mean / se)))

def metrics_block(pidx, y, gid, season, model, market, segment, partial):
    p = np.clip(np.asarray(pidx, dtype=float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, dtype=float)
    if len(y) == 0:
        return None
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {
        "sport": SPORT, "market": market, "season": int(season), "partial": bool(partial),
        "segment": segment, "model": model, "n": int(len(y)),
        "games": int(pd.Series(gid).nunique()),
        "hit_rate": float(np.mean(y)), "mean_p": float(np.mean(p)),
        "cal_gap_pp": float((np.mean(y) - np.mean(p)) * 100.0),
        "brier": brier, "logloss": ll,
    }

def band(price):
    if price < 0.50: return "<0.50"
    if price < 0.60: return "0.50-0.60"
    if price < 0.70: return "0.60-0.70"
    if price < 0.80: return "0.70-0.80"
    if price < 0.90: return "0.80-0.90"
    if price < 0.95: return "0.90-0.95"
    return "0.95-1.00"

BAND_ORDER = ["<0.50", "0.50-0.60", "0.60-0.70", "0.70-0.80", "0.80-0.90", "0.90-0.95", "0.95-1.00"]
CAL_EDGES = [0.0, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0001]
CAL_LABELS = ["0.00-0.40", "0.40-0.50", "0.50-0.60", "0.60-0.70", "0.70-0.80", "0.80-0.90", "0.90-0.95", "0.95-1.00"]

def cal_bucket(p):
    p = np.asarray(p)
    idx = np.digitize(p, CAL_EDGES[1:-1])
    return np.array([CAL_LABELS[i] for i in idx])

class Preprocessor:
    def __init__(self, features):
        self.features = features
        self.imp = SimpleImputer(strategy="median")
        self.sc = StandardScaler()
    def fit(self, df):
        X = df[self.features].to_numpy(dtype=float)
        self.imp.fit(X)
        self.sc.fit(self.imp.transform(X))
        return self
    def transform(self, df):
        return self.sc.transform(self.imp.transform(df[self.features].to_numpy(dtype=float)))

def fit_logistic(tr, features, C=1.0):
    pre = Preprocessor(features).fit(tr)
    X = pre.transform(tr)
    clf = LogisticRegression(C=C, max_iter=500, solver="lbfgs")
    clf.fit(X, tr["y"].astype(int).to_numpy())
    return pre, clf

def pred_logistic(pre, clf, df):
    return clf.predict_proba(pre.transform(df))[:, 1]

def tune_logistic(tr, features):
    seasons = sorted(tr["season"].unique())
    if len(seasons) >= 2:
        vs = seasons[-1]
        a = tr[tr["season"] < vs]; b = tr[tr["season"] == vs]
    else:
        g = tr["gid"].astype(str).unique(); rng = np.random.default_rng(42); rng.shuffle(g)
        vg = set(g[:max(1, len(g) // 5)])
        b = tr[tr["gid"].astype(str).isin(vg)]; a = tr[~tr["gid"].astype(str).isin(vg)]
    if len(a) < 50 or len(b) < 20 or b["y"].nunique() < 2:
        return 1.0
    best, bestll = 1.0, 1e9
    for C in [0.1, 1.0]:
        try:
            pre, clf = fit_logistic(a, features, C=C)
            p = np.clip(pred_logistic(pre, clf, b), 1e-4, 1 - 1e-4)
            ll = float(log_loss(b["y"].astype(int), p, labels=[0, 1]))
            if ll < bestll:
                bestll, best = ll, C
        except Exception:
            pass
    return best

def choose_train_val(tr, gid_col="gid"):
    seasons = sorted(tr["season"].unique())
    if len(seasons) >= 2:
        vs = seasons[-1]
        return tr[tr["season"] < vs].copy(), tr[tr["season"] == vs].copy(), "last_training_season"
    g = tr["gid"].astype(str).unique(); rng = np.random.default_rng(42); rng.shuffle(g)
    vg = set(g[:max(1, int(len(g) * 0.2))])
    b = tr[tr["gid"].astype(str).isin(vg)].copy(); a = tr[~tr["gid"].astype(str).isin(vg)].copy()
    return a, b, "group_holdout"

def make_tree_params(depth, kind):
    if kind == "xgb":
        return dict(max_depth=int(depth), learning_rate=0.05, n_estimators=250, subsample=0.85,
                    colsample_bytree=0.8, min_child_weight=5, reg_lambda=1.0,
                    tree_method="hist", n_jobs=4, random_state=42, verbosity=0)
    else:
        return dict(max_depth=int(depth), num_leaves=int(2 ** depth), learning_rate=0.05,
                    n_estimators=250, subsample=0.85, colsample_bytree=0.8,
                    min_child_samples=30, reg_lambda=1.0, n_jobs=4, random_state=42,
                    verbosity=-1)

def monotone_list(features, mapping):
    return [int(mapping.get(f, 0)) for f in features]

def fit_xgb_reg(Xtr, ytr, features, depth, mono=None, objective="reg:squarederror"):
    params = dict(learning_rate=0.05, max_depth=int(depth), subsample=0.85,
                  colsample_bytree=0.8, min_child_weight=5, reg_lambda=1.0,
                  tree_method="hist", n_jobs=4, random_state=42, verbosity=0)
    if objective == "count:poisson":
        # poisson objective
        model = xgb.XGBRegressor(objective="count:poisson", **params)
    else:
        model = xgb.XGBRegressor(objective="reg:squarederror", **params)
    if mono is not None:
        model.set_params(monotone_constraints=tuple(mono))
    model.fit(Xtr, ytr)
    return model

def fit_lgb_reg(Xtr, ytr, features, depth, mono=None, objective="l2"):
    params = dict(max_depth=int(depth), num_leaves=int(2 ** depth), learning_rate=0.05,
                  n_estimators=250, subsample=0.85, colsample_bytree=0.8,
                  min_child_samples=30, reg_lambda=1.0, n_jobs=4, random_state=42,
                  verbosity=-1)
    if objective == "poisson":
        model = lgb.LGBMRegressor(objective="poisson", **params)
    else:
        model = lgb.LGBMRegressor(objective="l2", **params)
    if mono is not None:
        model.set_params(monotone_constraints=list(mono))
    model.fit(Xtr, ytr)
    return model

def fit_xgb_clf(Xtr, ytr, depth, mono=None):
    model = xgb.XGBClassifier(
        objective="binary:logistic", eval_metric="logloss", learning_rate=0.05,
        max_depth=int(depth), n_estimators=250, subsample=0.85, colsample_bytree=0.8,
        min_child_weight=5, reg_lambda=1.0, tree_method="hist", n_jobs=4,
        random_state=42, verbosity=0)
    if mono is not None:
        model.set_params(monotone_constraints=tuple(mono))
    model.fit(Xtr, ytr)
    return model

def fit_lgb_clf(Xtr, ytr, depth, mono=None):
    model = lgb.LGBMClassifier(
        objective="binary", learning_rate=0.05, max_depth=int(depth),
        num_leaves=int(2 ** depth), n_estimators=250, subsample=0.85,
        colsample_bytree=0.8, min_child_samples=30, reg_lambda=1.0,
        n_jobs=4, random_state=42, verbosity=-1)
    if mono is not None:
        model.set_params(monotone_constraints=list(mono))
    model.fit(Xtr, ytr)
    return model

def fit_xgb_offset(Xtr, ytr, bm_tr, depth):
    dtrain = xgb.DMatrix(Xtr, label=ytr, base_margin=bm_tr)
    params = dict(objective="binary:logistic", eval_metric="logloss", learning_rate=0.05,
                  max_depth=int(depth), subsample=0.85, colsample_bytree=0.8,
                  min_child_weight=5, reg_lambda=1.0, tree_method="hist", n_jobs=4,
                  seed=42)
    return xgb.train(params, dtrain, num_boost_round=250)

def pred_xgb_offset(model, Xte, bm_te):
    d = xgb.DMatrix(Xte, base_margin=bm_te)
    return model.predict(d)

def fit_lgb_offset(Xtr, ytr, bm_tr, depth):
    ds = lgb.Dataset(Xtr, label=ytr, init_score=bm_tr, free_raw_data=False)
    params = dict(objective="binary", learning_rate=0.05, max_depth=int(depth),
                  num_leaves=int(2 ** depth), min_child_samples=30, subsample=0.85,
                  subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                  n_jobs=4, seed=42, verbosity=-1)
    return lgb.train(params, ds, num_boost_round=250)

def pred_lgb_offset(model, Xte, bm_te):
    raw = model.predict(Xte, raw_score=True)
    return sigmoid(raw + bm_te)

def tune_depth_reg(tr_df, reg_features, target_col):
    a, b, how = choose_train_val(tr_df)
    if len(a) < 100 or len(b) < 50:
        return 3, how
    res = {}
    for lib in ["xgb", "lgb"]:
        best, bestrmse = 3, 1e18
        for depth in [3, 5]:
            try:
                if lib == "xgb":
                    m = fit_xgb_reg(a[reg_features].to_numpy(float), a[target_col].to_numpy(float), reg_features, depth)
                else:
                    m = fit_lgb_reg(a[reg_features].to_numpy(float), a[target_col].to_numpy(float), reg_features, depth)
                pr = m.predict(b[reg_features].to_numpy(float))
                rmse = float(np.sqrt(np.mean((pr - b[target_col].to_numpy(float)) ** 2)))
                if rmse < bestrmse:
                    bestrmse, best = rmse, depth
            except Exception:
                pass
        res[lib] = best
    return res, how

def tune_depth_clf(tr_df, features, mono_map=None, mode="clf"):
    a, b, how = choose_train_val(tr_df)
    if len(a) < 100 or len(b) < 30 or b["y"].nunique() < 2:
        return {"xgb": 3, "lgb": 3}, how
    res = {}
    for lib in ["xgb", "lgb"]:
        best, bestll = 3, 1e9
        mono = monotone_list(features, mono_map) if mono_map else None
        for depth in [3, 5]:
            try:
                Xa = a[features].to_numpy(float); ya = a["y"].astype(int).to_numpy()
                Xb = b[features].to_numpy(float); yb = b["y"].astype(int).to_numpy()
                if mode == "offset":
                    bm_a = logit(a["market_p"].to_numpy(float)); bm_b = logit(b["market_p"].to_numpy(float))
                    if lib == "xgb":
                        m = fit_xgb_offset(Xa, ya, bm_a, depth); pr = pred_xgb_offset(m, Xb, bm_b)
                    else:
                        m = fit_lgb_offset(Xa, ya, bm_a, depth); pr = pred_lgb_offset(m, Xb, bm_b)
                else:
                    if lib == "xgb":
                        m = fit_xgb_clf(Xa, ya, depth, mono)
                    else:
                        m = fit_lgb_clf(Xa, ya, depth, mono)
                    pr = m.predict_proba(Xb)[:, 1]
                pr = np.clip(pr, 1e-4, 1 - 1e-4)
                ll = float(-np.mean(yb * np.log(pr) + (1 - yb) * np.log(1 - pr)))
                if ll < bestll:
                    bestll, best = ll, depth
            except Exception:
                pass
        res[lib] = best
    return res, how

def make_synthetic_contracts(games_tr, market_cfg, features_clf, rng):
    """Build synthetic threshold rows from game stat outcomes for first test season
    when no prior contract rows exist (NFL 2023, NCAAB 2024)."""
    center_col = market_cfg.get("synth_center_col")
    offsets = market_cfg.get("synth_offsets", [0.0])
    g = games_tr.copy()
    if center_col not in g.columns:
        # fallback to rolling mean of target
        g["_center"] = g["stat_value"].mean()
        center_col = "_center"
    rows = []
    fixed_line = market_cfg.get("synth_fixed_line", None)
    for off in offsets:
        t = g.copy()
        if fixed_line is not None:
            t["line"] = float(fixed_line)
        else:
            t["line"] = pd.to_numeric(t[center_col], errors="coerce") + float(off)
        t = t[t["line"].notna()].copy()
        t["y"] = (t["stat_value"].astype(float) > t["line"].astype(float)).astype(float)
        rows.append(t)
    out = pd.concat(rows, ignore_index=True)
    if len(out) > 250000:
        out = out.sample(n=250000, random_state=42).reset_index(drop=True)
    return out

def dist_tail(mu, line, stat_type, alpha=None, sigma=None):
    mu = np.clip(np.asarray(mu, dtype=float), 1e-3, None)
    line = np.asarray(line, dtype=float)
    if stat_type == "count":
        # NB with mean mu and dispersion alpha: var = mu + alpha*mu^2
        a = max(float(alpha if alpha is not None else 0.05), 1e-4)
        r = 1.0 / a
        p = r / (r + mu)
        k = np.floor(line)
        return nbinom.sf(k, r, p)
    else:
        s = max(float(sigma if sigma is not None else 1.0), 1e-4)
        return norm.sf(line, loc=mu, scale=s)

def estimate_resid_params(mu_tr, y_tr, stat_type):
    mu_tr = np.clip(np.asarray(mu_tr, dtype=float), 1e-3, None)
    resid = np.asarray(y_tr, dtype=float) - mu_tr
    if stat_type == "count":
        num = np.mean(resid ** 2 - mu_tr)
        den = np.mean(mu_tr ** 2)
        alpha = float(np.clip(num / den if den > 0 else 0.05, 0.01, 5.0))
        return alpha, None
    else:
        sigma = float(np.clip(np.std(resid), 1e-3, None))
        return None, sigma

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sport", required=True)
    args = parser.parse_args()
    global SPORT
    SPORT = args.sport.lower()
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
    outdir.mkdir(parents=True, exist_ok=True)
    meta = json.load(open(find_file(f"{SPORT}_meta.json")))
    contracts = pd.read_parquet(find_file(f"{SPORT}_contracts.parquet"))
    games = pd.read_parquet(find_file(f"{SPORT}_games.parquet"))
    alts = None
    try:
        alts = pd.read_parquet(find_file(f"{SPORT}_alts.parquet"))
    except Exception:
        pass
    lines_log = []
    def log(*a):
        s = " ".join(str(x) for x in a)
        print(s, flush=True)
        lines_log.append(s)

    features_clf = meta.get("features_clf") or meta.get("features")
    features_reg = meta.get("features_reg") or meta.get("features")
    markets = meta["markets"]
    test_seasons = meta.get("test_seasons", [])
    partial_seasons = set(meta.get("partial_seasons", []))

    metric_rows = []
    comp_rows = []
    cal_rows = []
    sel_season_rows = []
    sel_band_rows = []
    alt_rows = []
    hp_rows = []

    for market, mcfg in markets.items():
        log("MARKET", market)
        con_all = contracts[contracts["market"] == market].dropna(
            subset=["y", "line", "market_p", "price_primary", "price_secondary"]).copy()
        gam_all = games[games["market"] == market].dropna(subset=["stat_value"]).copy()
        stat_type = mcfg.get("stat_type", "count")
        if stat_type == "continuous_normal":
            stat_type_dist = "continuous"
        else:
            stat_type_dist = stat_type
        poisson_ok = bool(mcfg.get("poisson", False)) and bool((gam_all["stat_value"] >= 0).all())
        for test_season in test_seasons:
            is_partial = int(test_season) in partial_seasons
            con_te = con_all[con_all["season"] == test_season].copy()
            if len(con_te) == 0:
                continue
            gam_tr = gam_all[gam_all["season"] < test_season].copy()
            con_tr = con_all[(con_all["season"] < test_season)].copy()
            log(f"  test {test_season} partial={is_partial} contracts_test={len(con_te)} con_train={len(con_tr)} games_train={len(gam_tr)}")
            synth_mode = False
            if len(con_tr) < 200:
                synth_mode = True
                tr_clf = make_synthetic_contracts(gam_tr, mcfg, features_clf, RNG)
                log("    synthetic threshold training rows:", len(tr_clf))
            else:
                tr_clf = con_tr.copy()

            # ---------- baselines ----------
            feeds = {}
            # market
            feeds["market"] = con_te["market_p"].to_numpy(float)
            # logistic
            logC = tune_logistic(tr_clf, features_clf)
            pre_l, clf_l = fit_logistic(tr_clf, features_clf, C=logC)
            p_log = pred_logistic(pre_l, clf_l, con_te)
            feeds["logistic"] = p_log
            hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                            "model": "logistic", "param": f"C={logC}", "cv": "last_train_season_or_group_holdout"})
            # parametric baseline: mean model on games + residual distribution
            Xreg_tr = gam_tr[features_reg].to_numpy(float)
            yreg_tr = gam_tr["stat_value"].astype(float).to_numpy()
            if stat_type_dist == "count":
                base_est = PoissonRegressor(alpha=1.0, max_iter=300)
            else:
                base_est = Ridge(alpha=1.0)
            base_mean = Pipeline([("imp", SimpleImputer(strategy="median")),
                                  ("sc", StandardScaler()), ("est", base_est)])
            base_mean.fit(Xreg_tr, yreg_tr)
            mu_tr = base_mean.predict(Xreg_tr)
            alpha_p, sigma_p = estimate_resid_params(mu_tr, yreg_tr, stat_type_dist)
            mu_te = base_mean.predict(con_te[features_reg].to_numpy(float))
            feeds["parametric"] = dist_tail(mu_te, con_te["line"].to_numpy(float), stat_type_dist, alpha_p, sigma_p)

            # ---------- variant (a) regressors / count models -> tail ----------
            depth_reg, cv_how_reg = tune_depth_reg(gam_tr, features_reg, "stat_value")
            log("    reg depth CV:", depth_reg, cv_how_reg)
            reg_models = {}
            for lib in ["xgb", "lgb"]:
                depth = depth_reg.get(lib, 3)
                nm = f"{lib}_l2_tail"
                try:
                    if lib == "xgb":
                        m = fit_xgb_reg(Xreg_tr, yreg_tr, features_reg, depth)
                    else:
                        m = fit_lgb_reg(Xreg_tr, yreg_tr, features_reg, depth)
                    mu_tr_m = m.predict(Xreg_tr)
                    a_m, s_m = estimate_resid_params(mu_tr_m, yreg_tr, stat_type_dist)
                    mu_te_m = m.predict(con_te[features_reg].to_numpy(float))
                    feeds[nm] = dist_tail(mu_te_m, con_te["line"].to_numpy(float), stat_type_dist, a_m, s_m)
                    reg_models[nm] = (m, depth)
                    hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                    "model": nm, "param": f"depth={depth},n=250,lr=0.05", "cv": cv_how_reg})
                except Exception as e:
                    log("    fail", nm, repr(e))
                # monotone-constrained L2 regressor tail
                nm_mono = f"{lib}_mono_reg_tail"
                try:
                    mono_reg = monotone_list(features_reg, mcfg.get("monotone_reg", {}))
                    if lib == "xgb":
                        mm = fit_xgb_reg(Xreg_tr, yreg_tr, features_reg, depth, mono=mono_reg)
                    else:
                        mm = fit_lgb_reg(Xreg_tr, yreg_tr, features_reg, depth, mono=mono_reg)
                    mu_tr_mm = mm.predict(Xreg_tr)
                    a_mm, s_mm = estimate_resid_params(mu_tr_mm, yreg_tr, stat_type_dist)
                    mu_te_mm = mm.predict(con_te[features_reg].to_numpy(float))
                    feeds[nm_mono] = dist_tail(mu_te_mm, con_te["line"].to_numpy(float), stat_type_dist, a_mm, s_mm)
                    hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                    "model": nm_mono,
                                    "param": f"depth={depth},n=250,lr=0.05,mono={len(mcfg.get('monotone_reg', {}))}",
                                    "cv": cv_how_reg})
                except Exception as e:
                    log("    fail", nm_mono, repr(e))
                if poisson_ok:
                    nm2 = f"{lib}_poisson_tail"
                    try:
                        obj = "count:poisson" if lib == "xgb" else "poisson"
                        if lib == "xgb":
                            m2 = fit_xgb_reg(Xreg_tr, yreg_tr, features_reg, depth, objective=obj)
                        else:
                            m2 = fit_lgb_reg(Xreg_tr, yreg_tr, features_reg, depth, objective=obj)
                        mu_tr_m2 = m2.predict(Xreg_tr)
                        a_m2, s_m2 = estimate_resid_params(mu_tr_m2, yreg_tr, stat_type_dist)
                        mu_te_m2 = m2.predict(con_te[features_reg].to_numpy(float))
                        feeds[nm2] = dist_tail(mu_te_m2, con_te["line"].to_numpy(float), stat_type_dist, a_m2, s_m2)
                        hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                        "model": nm2, "param": f"depth={depth},n=250,lr=0.05", "cv": cv_how_reg})
                    except Exception as e:
                        log("    fail", nm2, repr(e))

            # ---------- variant (b) tail classifiers ----------
            Xtr_c = tr_clf[features_clf].to_numpy(float)
            ytr_c = tr_clf["y"].astype(int).to_numpy()
            Xte_c = con_te[features_clf].to_numpy(float)
            depth_clf, cv_how_clf = tune_depth_clf(tr_clf, features_clf, None, "clf")
            log("    clf depth CV:", depth_clf, cv_how_clf)
            for lib in ["xgb", "lgb"]:
                depth = depth_clf.get(lib, 3)
                nm = f"{lib}_clf"
                try:
                    m = fit_xgb_clf(Xtr_c, ytr_c, depth) if lib == "xgb" else fit_lgb_clf(Xtr_c, ytr_c, depth)
                    feeds[nm] = m.predict_proba(Xte_c)[:, 1]
                    hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                    "model": nm, "param": f"depth={depth},n=250,lr=0.05", "cv": cv_how_clf})
                except Exception as e:
                    log("    fail", nm, repr(e))

            # ---------- variant (c) monotone GBDTs ----------
            mono_map = mcfg.get("monotone_clf", {})
            mono = monotone_list(features_clf, mono_map)
            for lib in ["xgb", "lgb"]:
                depth = depth_clf.get(lib, 3)
                nm = f"{lib}_mono"
                try:
                    m = fit_xgb_clf(Xtr_c, ytr_c, depth, mono) if lib == "xgb" else fit_lgb_clf(Xtr_c, ytr_c, depth, mono)
                    feeds[nm] = m.predict_proba(Xte_c)[:, 1]
                    hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                    "model": nm, "param": f"depth={depth},n=250,lr=0.05,mono={len(mono_map)}", "cv": cv_how_clf})
                except Exception as e:
                    log("    fail", nm, repr(e))

            # ---------- variant (d) residual-vs-market ----------
            if not synth_mode and len(con_tr) >= 200 and con_tr["market_p"].notna().mean() > 0.95:
                Xtr_d = con_tr[features_clf].to_numpy(float)
                ytr_d = con_tr["y"].astype(int).to_numpy()
                bm_tr = logit(con_tr["market_p"].to_numpy(float))
                bm_te = logit(con_te["market_p"].to_numpy(float))
                depth_off, cv_how_off = tune_depth_clf(con_tr, features_clf, None, "offset")
                for lib in ["xgb", "lgb"]:
                    depth = depth_off.get(lib, 3)
                    nm = f"{lib}_offset"
                    try:
                        if lib == "xgb":
                            m = fit_xgb_offset(Xtr_d, ytr_d, bm_tr, depth)
                            feeds[nm] = pred_xgb_offset(m, Xte_c, bm_te)
                        else:
                            m = fit_lgb_offset(Xtr_d, ytr_d, bm_tr, depth)
                            feeds[nm] = pred_lgb_offset(m, Xte_c, bm_te)
                        hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                        "model": nm, "param": f"depth={depth},n=250,lr=0.05,base_margin=logit(market_p)",
                                        "cv": cv_how_off})
                    except Exception as e:
                        log("    fail", nm, repr(e))
                # residual regressor
                nm = "xgb_resid"
                try:
                    depth_r = depth_off.get("xgb", 3)
                    r_tr = ytr_d - con_tr["market_p"].to_numpy(float)
                    m = fit_xgb_reg(Xtr_d, r_tr, features_clf, depth_r)
                    feeds[nm] = np.clip(con_te["market_p"].to_numpy(float) + m.predict(Xte_c), 1e-3, 1 - 1e-3)
                    hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                    "model": nm, "param": f"depth={depth_r},n=250,lr=0.05,resid=y-market_p",
                                    "cv": cv_how_off})
                except Exception as e:
                    log("    fail", nm, repr(e))

            # ---------- variant (e) blend ----------
            try:
                comps = [logit(feeds[k]) for k in ["xgb_clf", "lgb_clf", "logistic"] if k in feeds]
                feeds["blend_gbdt_logit"] = sigmoid(np.mean(comps, axis=0))
                hp_rows.append({"sport": SPORT, "market": market, "season": int(test_season),
                                "model": "blend_gbdt_logit", "param": "equal logit blend xgb_clf+lgb_clf+logistic",
                                "cv": "n/a"})
            except Exception as e:
                log("    fail blend", repr(e))

            # ---------- metrics by segment ----------
            se = con_te["segment"].astype(str).to_numpy()
            y_over = con_te["y"].to_numpy(float)
            gid = con_te["gid"].astype(str).to_numpy()
            mp = con_te["market_p"].to_numpy(float)
            seg_defs = {
                "main": (se == "main", False, False),
                "low_alt_yes": (se == "low_alt_yes", False, True),  # over side
                "high_alt_no": (se == "high_alt_no", True, True),   # under side
            }
            # also include any alt_other as high? keep separate skip
            model_names = list(feeds.keys())
            for seg, (mask, flip, is_alt) in seg_defs.items():
                if mask.sum() == 0:
                    continue
                y_eval = (1 - y_over[mask]) if flip else y_over[mask]
                mp_eval = (1 - mp[mask]) if flip else mp[mask]
                g_eval = gid[mask]
                # baseline market metrics row
                for model in ["market"] + [mm for mm in model_names if mm != "market"]:
                    p_raw = mp_eval if model == "market" else feeds[model][mask]
                    p_eval = (1 - np.asarray(p_raw, dtype=float)) if (flip and model != "market") else np.asarray(p_raw, dtype=float)
                    row = metrics_block(p_eval, y_eval, g_eval, test_season, model, market, seg, is_partial)
                    if row:
                        metric_rows.append(row)

            # ---------- paired comparisons on main segment ----------
            mask_m = se == "main"
            y_m = y_over[mask_m]; g_m = gid[mask_m]; mp_m = mp[mask_m]
            err_market = (mp_m - y_m) ** 2
            for base in ["market", "logistic", "parametric"]:
                if base == "market":
                    p_base = mp_m
                else:
                    p_base = np.asarray(feeds[base][mask_m], dtype=float)
                err_base = (np.clip(p_base, 1e-4, 1 - 1e-4) - y_m) ** 2
                for model in model_names:
                    if model == base:
                        continue
                    p_mod = np.clip(np.asarray(feeds[model][mask_m], dtype=float), 1e-4, 1 - 1e-4)
                    d = (p_mod - y_m) ** 2 - err_base
                    mean_d = float(np.mean(d))
                    lo, hi = cluster_boot_ci(g_m, d)
                    pval = cluster_p_mean(g_m, d)
                    comp_rows.append({
                        "sport": SPORT, "market": market, "season": int(test_season),
                        "partial": bool(is_partial), "model": model, "vs": base,
                        "n": int(mask_m.sum()), "games": int(pd.Series(g_m).nunique()),
                        "delta_brier": mean_d, "ci_lo": lo, "ci_hi": hi, "p_value": pval,
                    })

            # ---------- calibration by predicted bucket (pooled per season+model+segment) ----------
            for seg, (mask, flip, is_alt) in seg_defs.items():
                if mask.sum() == 0:
                    continue
                y_eval = (1 - y_over[mask]) if flip else y_over[mask]
                for model in ["market"] + [mm for mm in model_names if mm != "market"]:
                    p_raw = mp[mask] if model == "market" else np.asarray(feeds[model][mask], dtype=float)
                    p_eval = (1 - p_raw) if (flip and model != "market") else p_raw
                    p_eval = np.clip(np.asarray(p_eval, dtype=float), 1e-4, 1 - 1e-4)
                    b = cal_bucket(p_eval)
                    dfc = pd.DataFrame({"b": b, "p": p_eval, "y": y_eval})
                    for bname, grp in dfc.groupby("b"):
                        if len(grp) < 20:
                            continue
                        cal_rows.append({
                            "sport": SPORT, "market": market, "season": int(test_season),
                            "partial": bool(is_partial), "segment": seg, "model": model,
                            "bucket": bname, "n": int(len(grp)),
                            "mean_pred": float(grp["p"].mean()), "hit_rate": float(grp["y"].mean()),
                            "gap_pp": float((grp["y"].mean() - grp["p"].mean()) * 100.0),
                        })

            # ---------- selection ROI / hit rate by ask band ----------
            p_pri = mp = con_te["market_p"].to_numpy(float)
            price_pri = con_te["price_primary"].to_numpy(float)
            price_sec = con_te["price_secondary"].to_numpy(float)
            y_pri = con_te["y"].to_numpy(float)
            gid_all = con_te["gid"].astype(str).to_numpy()
            for model in model_names:
                p_m = np.clip(np.asarray(feeds[model], dtype=float), 1e-4, 1 - 1e-4)
                p_s = 1.0 - p_m
                # select primary / secondary where edge vs offered price >= 0.02
                sel_p = (p_m - price_pri >= 0.02) & (price_pri >= 0.05) & (price_pri <= 0.97)
                sel_s = (p_s - price_sec >= 0.02) & (price_sec >= 0.05) & (price_sec <= 0.97) & (~sel_p)
                for side_flag, mask_side, p_side, pr_side, y_side, mp_side in [
                    ("primary", sel_p, p_m, price_pri, y_pri, mp),
                    ("secondary", sel_s, p_s, price_sec, 1.0 - y_pri, 1.0 - mp),
                ]:
                    if mask_side.sum() == 0:
                        continue
                    pp = pr_side[mask_side]
                    yy = y_side[mask_side]
                    fee = np.ceil(7.0 * pp * (1.0 - pp)) / 100.0
                    cost = pp + fee
                    roi = (yy - cost) / cost * 100.0
                    edge_mkt = (yy - mp_side[mask_side]) * 100.0
                    gg = gid_all[mask_side]
                    sel_season_rows.append({
                        "sport": SPORT, "market": market, "season": int(test_season),
                        "partial": bool(is_partial), "model": model, "side": side_flag,
                        "n": int(mask_side.sum()), "games": int(pd.Series(gg).nunique()),
                        "hit_rate": float(np.mean(yy)), "mean_p": float(np.mean(p_side[mask_side])),
                        "mean_price": float(np.mean(pp)), "edge_market_pp": float(np.mean(edge_mkt)),
                        "roi_pct": float(np.mean(roi)),
                        "roi_ci_lo": cluster_boot_ci(gg, roi)[0],
                        "roi_ci_hi": cluster_boot_ci(gg, roi)[1],
                        "p_roi": cluster_p_mean(gg, roi),
                    })
                    bands = np.array([band(x) for x in pp])
                    for bname in BAND_ORDER:
                        bm = bands == bname
                        if bm.sum() < 30:
                            continue
                        yy2 = yy[bm]; pp2 = pp[bm]; roi2 = roi[bm]; gg2 = gg[bm]
                        sel_band_rows.append({
                            "sport": SPORT, "market": market, "season": int(test_season),
                            "partial": bool(is_partial), "model": model, "side": side_flag,
                            "ask_band": bname, "n": int(bm.sum()),
                            "games": int(pd.Series(gg2).nunique()),
                            "hit_rate": float(np.mean(yy2)), "mean_p": float(np.mean(p_side[mask_side][bm])),
                            "mean_price": float(np.mean(pp2)),
                            "edge_market_pp": float(np.mean((yy2 - mp_side[mask_side][bm]) * 100.0)),
                            "roi_pct": float(np.mean(roi2)),
                            "roi_ci_lo": cluster_boot_ci(gg2, roi2)[0],
                            "roi_ci_hi": cluster_boot_ci(gg2, roi2)[1],
                            "p_roi": cluster_p_mean(gg2, roi2),
                        })
        # ---------- NCAAB-style alt calibration (unpriced, no ROI) ----------
        if alts is not None and market in ["spread", "total"]:
            for eval_season in meta.get("alt_eval_seasons", []):
                alt_te = alts[(alts["market"] == market) & (alts["season"] == eval_season)].copy()
                if len(alt_te) == 0:
                    continue
                gam_tr = gam_all[gam_all["season"] < eval_season].copy()
                # synthetic threshold grid across directions for alt classifier
                if len(gam_tr) > 0:
                    center = mcfg.get("synth_center_col")
                    rng = np.random.default_rng(123)
                    if len(gam_tr) > 8000:
                        gam_s = gam_tr.sample(n=8000, random_state=7)
                    else:
                        gam_s = gam_tr
                    parts = []
                    line_grid = sorted(alt_te["line"].astype(float).dropna().unique().tolist())
                    # use the same (fixed, outcome-free) threshold grid as the alt test file
                    for direction in [1, -1]:
                        for lv in line_grid:
                            t = gam_s.copy()
                            t["line_raw"] = float(lv)
                            t["direction"] = direction
                            t["line"] = float(lv)
                            t["line_oriented"] = (float(lv) if market == "spread"
                                                   else direction * float(lv))
                            t["y"] = (direction * t["stat_value"].astype(float)
                                      > t["line_oriented"].astype(float)).astype(int)
                            parts.append(t)
                    tr_alt = pd.concat(parts, ignore_index=True)
                    if len(tr_alt) > 250000:
                        tr_alt = tr_alt.sample(n=250000, random_state=11).reset_index(drop=True)
                    alt_feats = ["line_oriented", "direction"] + features_reg
                    # align eval features
                    alt_te["line_oriented"] = alt_te["line_oriented"].astype(float)
                    alt_te["direction"] = alt_te["direction"].astype(float)
                    for col in features_reg:
                        alt_te[col] = pd.to_numeric(alt_te[col], errors="coerce")
                    Xa = tr_alt[alt_feats].to_numpy(float); ya = tr_alt["y"].astype(int).to_numpy()
                    Xb = alt_te[alt_feats].to_numpy(float); yb = alt_te["y"].astype(float).to_numpy()
                    alt_preds = {"existing_model": alt_te["p_existing"].to_numpy(float)}
                    for lib in ["xgb", "lgb"]:
                        try:
                            m = fit_xgb_clf(Xa, ya, 3) if lib == "xgb" else fit_lgb_clf(Xa, ya, 3)
                            alt_preds[f"{lib}_alt_clf"] = m.predict_proba(Xb)[:, 1]
                        except Exception as e:
                            log("    fail alt clf", lib, repr(e))
                    for nm, pr in alt_preds.items():
                        pr = np.clip(pr, 1e-4, 1 - 1e-4)
                        brier = float(np.mean((pr - yb) ** 2))
                        ll = float(-np.mean(yb * np.log(pr) + (1 - yb) * np.log(1 - pr)))
                        alt_rows.append({
                            "sport": SPORT, "market": market, "season": int(eval_season),
                            "model": nm, "n": int(len(yb)), "games": int(alt_te["gid"].nunique()),
                            "hit_rate": float(yb.mean()), "mean_p": float(pr.mean()),
                            "brier": brier, "logloss": ll,
                            "note": "synthetic unpriced alt grid; calibration only; no ROI",
                        })
                        bb = pd.DataFrame({"b": cal_bucket(pr), "p": pr, "y": yb})
                        for bname, grp in bb.groupby("b"):
                            if len(grp) < 50:
                                continue
                            cal_rows.append({
                                "sport": SPORT, "market": market, "season": int(eval_season),
                                "partial": False, "segment": "synthetic_alt", "model": nm,
                                "bucket": bname, "n": int(len(grp)),
                                "mean_pred": float(grp["p"].mean()), "hit_rate": float(grp["y"].mean()),
                                "gap_pp": float((grp["y"].mean() - grp["p"].mean()) * 100.0),
                            })

    # ---------- assemble, BH, write ----------
    metrics = pd.DataFrame(metric_rows)
    comps = pd.DataFrame(comp_rows)
    cal = pd.DataFrame(cal_rows)
    sel_s = pd.DataFrame(sel_season_rows)
    sel_b = pd.DataFrame(sel_band_rows)
    targets = pd.DataFrame(alt_rows)
    hps = pd.DataFrame(hp_rows)

    if len(comps):
        comps["q_value"] = bh(comps["p_value"].to_numpy(float))
        # merge q into metrics for main segment comparisons
        main_m = metrics[metrics["segment"] == "main"].copy()
        for base in ["market", "logistic", "parametric"]:
            sub = comps[comps["vs"] == base][["market", "season", "model", "delta_brier", "ci_lo", "ci_hi", "p_value", "q_value"]]
            sub = sub.rename(columns={c: f"d_brier_{base}_{c}" for c in ["delta_brier", "ci_lo", "ci_hi", "p_value", "q_value"]})
            main_m = main_m.merge(sub, on=["market", "season", "model"], how="left")
        main_other = metrics[metrics["segment"] != "main"].copy()
        metrics = pd.concat([main_m, main_other], ignore_index=True, sort=False)
    if len(sel_s):
        sel_s["q_roi"] = bh(sel_s["p_roi"].to_numpy(float))
    if len(sel_b):
        sel_b["q_roi"] = bh(sel_b["p_roi"].to_numpy(float))

    # summary flags per market/model across full test seasons
    summary = []
    if len(comps):
        main_cmp = comps[~comps["partial"]].copy()
        for (market, model), grp in main_cmp.groupby(["market", "model"]):
            if model in ["market", "logistic", "parametric"]:
                continue
            seasons = sorted(grp["season"].unique())
            rec = {"sport": SPORT, "market": market, "model": model, "test_seasons": ",".join(map(str, seasons))}
            ok = True
            for base in ["market", "logistic", "parametric"]:
                sub = grp[grp["vs"] == base]
                beat = bool((sub["delta_brier"] < 0).all()) if len(sub) == len(seasons) else False
                rec[f"beats_{base}_all_seasons"] = beat
                rec[f"mean_delta_brier_{base}"] = float(sub["delta_brier"].mean()) if len(sub) else np.nan
                if not beat:
                    ok = False
            rec["beats_both_baselines_and_market_all_seasons"] = ok
            summary.append(rec)
    summary_df = pd.DataFrame(summary)

    metrics.to_csv(outdir / f"fs_gbdt_{SPORT}_metrics.csv", index=False)
    comps.to_csv(outdir / f"fs_gbdt_{SPORT}_comparisons.csv", index=False)
    cal.to_csv(outdir / f"fs_gbdt_{SPORT}_calibration.csv", index=False)
    sel_s.to_csv(outdir / f"fs_gbdt_{SPORT}_selection_season.csv", index=False)
    sel_b.to_csv(outdir / f"fs_gbdt_{SPORT}_selection_bands.csv", index=False)
    if len(targets) == 0:
        targets = pd.DataFrame(columns=["sport", "market", "season", "model", "n", "games",
                                        "hit_rate", "mean_p", "brier", "logloss", "note"])
    targets.to_csv(outdir / f"fs_gbdt_{SPORT}_alt_calibration.csv", index=False)
    hps.to_csv(outdir / f"fs_gbdt_{SPORT}_hyperparams.csv", index=False)
    summary_df.to_csv(outdir / f"fs_gbdt_{SPORT}_summary.csv", index=False)
    out = {
        "sport": SPORT,
        "rows_contracts": int(len(contracts)),
        "rows_games": int(len(games)),
        "test_seasons": test_seasons,
        "partial_seasons": list(partial_seasons),
        "markets": list(markets.keys()),
        "metrics_rows": int(len(metrics)),
        "summary": summary,
        "note": "Walk-forward; all fits/tuning use earlier seasons only. Synthetic threshold training used only where no prior contracts exist (NFL 2023, NCAAB 2024).",
    }
    json.dump(out, open(outdir / f"fs_gbdt_{SPORT}_summary.json", "w"), indent=2)
    (outdir / f"fs_gbdt_{SPORT}_run.log").write_text("\n".join(lines_log))
    log("DONE", SPORT, "rows", len(metrics), len(comps), len(sel_s), len(sel_b))

if __name__ == "__main__":
    main()
