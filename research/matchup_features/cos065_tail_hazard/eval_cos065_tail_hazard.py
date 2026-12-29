"""CoS-065 Track 2A Evaluation:
Strictly out-of-sample expanding walk-forward tail-bust evaluation for NBA, NHL, and NFL
tail-hazard feature parquets (YES and NO separately, >=80% / >=90% favorite slices +
extreme tail-bust targets + discrete exact-N NegBin pmf(N) boundary mass).

Enforces ALL 3 CoS-064 guardrails:
  1. NO synthetic-ask / translated_main_fair ROI claims. Real-ask ROI is reported ONLY on
     genuine offered/finalized Kalshi asks (fbq015_legs.parquet + data/real_kalshi_combos.jsonl)
     with exact Kalshi ceil fee = ceil(0.07 * P * (1-P) * 100) / 100.
  2. ET slate_date joins via ZoneInfo('America/New_York').
  3. Zero maker/fill-rate claims (taker/real-ask only).
"""
import gc, json, math, os
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from sklearn.metrics import roc_auc_score, average_precision_score
import lightgbm as lgb

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
ET_TZ = ZoneInfo("America/New_York")


def clip_p(p, eps=1e-6):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def brier_vec(p, y):
    return (np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2


def ll_vec(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def kalshi_ceil_fee_vec(p):
    p = clip_p(p)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def negbin_pmf_and_tail(k_arr, mu_arr, fano_arr):
    """Exact discrete NegBin pmf(N) and P(X >= N) using log-gamma (vectorized, safe)."""
    k = np.maximum(np.ceil(np.asarray(k_arr, dtype=float)).astype(int), 0)
    mu = np.maximum(np.asarray(mu_arr, dtype=float), 0.01)
    fano = np.maximum(np.asarray(fano_arr, dtype=float), 1.001)
    r = np.clip(mu / (fano - 1.0), 0.05, 500.0)
    p = np.clip(1.0 / fano, 1e-4, 0.9999)

    # pmf at exact k = N
    log_pmf = gammaln(k + r) - gammaln(r) - gammaln(k + 1) + r * np.log(p) + k * np.log(1.0 - p)
    pmf_n = np.clip(np.exp(np.clip(log_pmf, -50.0, 0.0)), 0.0, 1.0)

    # P(X >= k) = 1 - sum_{j=0}^{k-1} pmf(j), capped at k<=30 for speed (continuous yards use Gaussian/p90)
    tail_ge = np.zeros(len(k), dtype=float)
    for i in range(len(k)):
        ki = k[i]
        if ki <= 0:
            tail_ge[i] = 1.0
        elif ki <= 25:
            js = np.arange(ki, dtype=float)
            ri, pi = r[i], p[i]
            lp = gammaln(js + ri) - gammaln(ri) - gammaln(js + 1.0) + ri * math.log(pi) + js * math.log(1.0 - pi)
            tail_ge[i] = float(np.clip(1.0 - np.sum(np.exp(np.clip(lp, -50.0, 0.0))), 0.0, 1.0))
        else:
            # Normal approximation for large yardage thresholds
            sd = math.sqrt(max(mu[i] * fano[i], 1.0))
            tail_ge[i] = 0.5 * math.erfc((ki - 0.5 - mu[i]) / (sd * math.sqrt(2.0)))
    return pmf_n, tail_ge


def fit_logit_l2(X, y, l2=300.0):
    X1 = np.column_stack([np.ones(len(X)), X])
    def obj(w):
        z = X1 @ w
        p = sigmoid(z)
        loss = -np.mean(y * np.log(clip_p(p)) + (1.0 - y) * np.log(clip_p(1.0 - p)))
        reg = 0.5 * l2 * np.sum(w[2:] ** 2) / len(y) if len(w) > 2 else 0.0
        grad = (X1.T @ (p - y)) / len(y)
        if len(w) > 2:
            grad[2:] += (l2 / len(y)) * w[2:]
        return loss + reg, grad
    w0 = np.zeros(X1.shape[1])
    if X1.shape[1] > 1:
        w0[1] = 1.0
    res = minimize(obj, w0, jac=True, method="L-BFGS-B", options={"maxiter": 200})
    return res.x


def pred_logit(w, X):
    return sigmoid(np.column_stack([np.ones(len(X)), X]) @ w)


def fit_lgb_residual(Xtr, b1_tr_logit, ytr, Xte, b1_te_logit):
    params = {
        "objective": "binary",
        "learning_rate": 0.02,
        "num_leaves": 7,
        "max_depth": 3,
        "min_child_samples": 120,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "reg_lambda": 50.0,
        "reg_alpha": 10.0,
        "n_jobs": 2,
        "num_threads": 2,
        "verbose": -1,
        "seed": 42,
    }
    dtr = lgb.Dataset(Xtr, label=ytr, init_score=b1_tr_logit, free_raw_data=True)
    bst = lgb.train(params, dtr, num_boost_round=50)
    raw_te = bst.predict(Xte, raw_score=True)
    return sigmoid(b1_te_logit + raw_te), bst.feature_importance(importance_type="gain")


def cluster_boot_diff(a, b, clusters, B=1000, seed=42):
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    df_c = pd.DataFrame({"c": clusters, "d": diff})
    grp = df_c.groupby("c")["d"].agg(["sum", "count"])
    sums, cnts = grp["sum"].values, grp["count"].values
    G = len(sums); n = int(cnts.sum())
    if n == 0 or G < 5:
        return 0.0, 0.0, 0.0, 1.0
    pt = float(sums.sum() / n)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    pval = float((np.sum(boot >= 0.0) + 1) / (B + 1))
    return round(pt, 6), round(float(lo), 6), round(float(hi), 6), round(pval, 5)


def cluster_boot_mean(vals, clusters, B=1000, seed=42):
    df_c = pd.DataFrame({"c": clusters, "v": np.asarray(vals, dtype=float)})
    grp = df_c.groupby("c")["v"].agg(["sum", "count"])
    sums, cnts = grp["sum"].values, grp["count"].values
    G = len(sums); n = int(cnts.sum())
    if n == 0:
        return {"n": 0, "n_games": 0, "mean": None, "ci_lo": None, "ci_hi": None}
    pt = float(sums.sum() / n)
    if G < 5:
        return {"n": n, "n_games": G, "mean": round(pt, 5), "ci_lo": None, "ci_hi": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"n": n, "n_games": G, "mean": round(pt, 5), "ci_lo": round(float(lo), 5), "ci_hi": round(float(hi), 5)}


def cluster_boot_q5_q1(y_bust, score, clusters, B=1000, seed=42):
    """Compare actual OOS bust rate in Q5 (highest hazard) vs Q1 (lowest hazard) with clustered 95% CI."""
    n = len(y_bust)
    if n < 50:
        return {"n": int(n), "note": "too_small"}
    q20, q80 = np.percentile(score, [20, 80])
    m1 = score <= q20
    m5 = score >= q80
    if m1.sum() < 10 or m5.sum() < 10:
        return {"n": int(n), "note": "degenerate_quintiles"}
    q1 = cluster_boot_mean(y_bust[m1], clusters[m1], B=B, seed=seed)
    q5 = cluster_boot_mean(y_bust[m5], clusters[m5], B=B, seed=seed + 1)
    # Clustered bootstrap of Q5 - Q1 difference
    df_c = pd.DataFrame({"c": clusters, "y": y_bust, "m1": m1.astype(float), "m5": m5.astype(float)})
    df_c["y1"] = df_c["y"] * df_c["m1"]; df_c["y5"] = df_c["y"] * df_c["m5"]
    grp = df_c.groupby("c")[["y1", "m1", "y5", "m5"]].sum()
    G = len(grp)
    if G < 5:
        return {"n": int(n), "q1": q1, "q5": q5, "lift_q5_m_q1": round(q5["mean"] - q1["mean"], 5)}
    y1s, m1s, y5s, m5s = grp["y1"].values, grp["m1"].values, grp["y5"].values, grp["m5"].values
    rng = np.random.default_rng(seed + 2)
    idx = rng.integers(0, G, size=(B, G))
    r1 = y1s[idx].sum(axis=1) / np.maximum(m1s[idx].sum(axis=1), 1.0)
    r5 = y5s[idx].sum(axis=1) / np.maximum(m5s[idx].sum(axis=1), 1.0)
    diff = r5 - r1
    lo, hi = np.percentile(diff, [2.5, 97.5])
    pval = float((np.sum(diff <= 0.0) + 1) / (B + 1))
    return {
        "n": int(n), "n_games": int(G),
        "base_bust": round(float(y_bust.mean()), 5),
        "q1_bust": q1["mean"], "q1_ci": [q1["ci_lo"], q1["ci_hi"]], "q1_n": q1["n"],
        "q5_bust": q5["mean"], "q5_ci": [q5["ci_lo"], q5["ci_hi"]], "q5_n": q5["n"],
        "lift_q5_m_q1": round(float(q5["mean"] - q1["mean"]), 5),
        "lift_ci": [round(float(lo), 5), round(float(hi), 5)],
        "p_lift_gt0": round(pval, 5),
    }


def holm_adjust(pvals):
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)
    adj = np.zeros(m)
    rmax = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, float(pvals[idx]) * (m - rank))
        rmax = max(rmax, val)
        adj[idx] = rmax
    return [round(float(x), 5) for x in adj]


def bh_adjust(pvals):
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)[::-1]
    adj = np.zeros(m)
    rmin = 1.0
    for i, idx in enumerate(order):
        rank = m - i
        val = min(1.0, float(pvals[idx]) * m / rank)
        rmin = min(rmin, val)
        adj[idx] = rmin
    return [round(float(x), 5) for x in adj]


def add_contract_tail_features(df, mkt_stat_map, prefix, mean_suf="mean20", std_suf="std20", p90_suf="p90_20", p10_suf="p10_20", fano_suf="fano20"):
    """Add contract-level strictly causal tail features (NegBin pmf(N), tail, z_to_p90/p10, cushion_no, line==0.5)."""
    n = len(df)
    mu = np.zeros(n); sd = np.ones(n); p90 = np.zeros(n); p10 = np.zeros(n); fano = np.ones(n) * 1.1
    line = df["line"].values.astype(float)
    for mkt, st in mkt_stat_map.items():
        mask = (df["market"] == mkt).values
        if not mask.any():
            continue
        mu[mask] = df.loc[mask, f"{prefix}_{st}_{mean_suf}"].values
        sd[mask] = np.maximum(df.loc[mask, f"{prefix}_{st}_{std_suf}"].values, 0.5)
        p90[mask] = df.loc[mask, f"{prefix}_{st}_{p90_suf}"].values
        p10[mask] = df.loc[mask, f"{prefix}_{st}_{p10_suf}"].values
        fano[mask] = df.loc[mask, f"{prefix}_{st}_{fano_suf}"].values

    pmf_n, tail_ge_n = negbin_pmf_and_tail(line, mu, fano)
    df["th_c_nb_pmf_at_N"] = pmf_n
    df["th_c_nb_tail_ge_N"] = tail_ge_n
    df["th_c_z_to_p90"] = np.clip((line - p90) / sd, -6.0, 6.0)
    df["th_c_z_to_p10"] = np.clip((p10 - line) / sd, -6.0, 6.0)
    df["th_c_cushion_no"] = np.clip((line - mu) / np.maximum(mu, 0.1), -3.0, 10.0)
    df["th_c_line_eq_05"] = (np.abs(line - 0.5) < 1e-6).astype(float)
    return df, ["th_c_nb_pmf_at_N", "th_c_nb_tail_ge_N", "th_c_z_to_p90", "th_c_z_to_p10", "th_c_cushion_no", "th_c_line_eq_05"]


def add_prior_empirical_breach_rates(df, raw_hist_df, mkt_stat_map, id_col="pid", date_col="slate_date", season_col="season"):
    """Strictly causal .shift(1) contract-level empirical breach rates at line:
       th_c_emp_ge_L15, th_c_emp_ge_L30, th_c_emp_exact_N_L30 (exact-N boundary mass from R&G 1b70152f4).
    """
    # Build per-(pid, season) sorted history lookup of (date_int, stat_vals)
    h = raw_hist_df.copy()
    h[id_col] = h[id_col].astype(str)
    h["_d"] = pd.to_datetime(h[date_col]).astype("int64")
    h = h.sort_values([id_col, season_col, "_d"]).reset_index(drop=True)
    hist_map = {}
    stats_needed = sorted(set(mkt_stat_map.values()))
    for (pid, seas), g in h.groupby([id_col, season_col], sort=False):
        hist_map[(pid, seas)] = (g["_d"].values, {st: g[st].values.astype(float) for st in stats_needed})

    n = len(df)
    ge15 = np.full(n, np.nan); ge30 = np.full(n, np.nan); ex30 = np.full(n, np.nan)
    d_arr = pd.to_datetime(df[date_col]).astype("int64").values
    p_arr = df[id_col].astype(str).values
    s_arr = df[season_col].values
    m_arr = df["market"].values
    l_arr = df["line"].values.astype(float)

    for i in range(n):
        st = mkt_stat_map.get(m_arr[i])
        if st is None:
            continue
        rec = hist_map.get((p_arr[i], s_arr[i]))
        if rec is None:
            continue
        dates, sdict = rec
        # Strictly earlier date (< target date) -> zero leakage!
        pos = int(np.searchsorted(dates, d_arr[i], side="left"))
        if pos < 2:
            continue
        vals = sdict[st][:pos]
        thr = math.ceil(l_arr[i]) if abs(l_arr[i] - round(l_arr[i])) > 1e-6 else l_arr[i]
        v15 = vals[max(0, pos - 15):pos]
        v30 = vals[max(0, pos - 30):pos]
        ge15[i] = float(np.mean(v15 >= thr))
        ge30[i] = float(np.mean(v30 >= thr))
        ex30[i] = float(np.mean(np.abs(v30 - thr) < 1e-6))

    df["th_c_emp_ge_L15"] = np.nan_to_num(ge15, nan=float(np.nanmedian(ge15)) if np.isfinite(ge15).any() else 0.5)
    df["th_c_emp_ge_L30"] = np.nan_to_num(ge30, nan=float(np.nanmedian(ge30)) if np.isfinite(ge30).any() else 0.5)
    df["th_c_emp_exact_N_L30"] = np.nan_to_num(ex30, nan=float(np.nanmedian(ex30)) if np.isfinite(ex30).any() else 0.1)
    return df, ["th_c_emp_ge_L15", "th_c_emp_ge_L30", "th_c_emp_exact_N_L30"]


def run_wf_bust_eval(df, fold_col, test_folds, mkt_p_col, y_bust_col, feat_cols, cluster_col="gid", l2=300.0):
    """Strictly OOS expanding WF evaluation of bust probability vs B1_recal (both L2-logit and LGB residual)."""
    d = df.dropna(subset=[mkt_p_col, y_bust_col]).copy().reset_index(drop=True)
    # mkt_p_col is the probability of bust under the market (1 - market_prob_of_hit)
    d["b1_p"] = clip_p(d[mkt_p_col].values)
    d["b1_logit"] = logit(d["b1_p"].values)

    p_b1_l, p_lin_l, p_gb_l, y_l, c_l, idx_l = [], [], [], [], [], []
    coef_list, gain_list = [], []

    for tf in test_folds:
        tr = d[d[fold_col] < tf]
        te = d[d[fold_col] == tf]
        if len(tr) < 100 or len(te) < 30:
            continue
        ytr = tr[y_bust_col].values.astype(float)
        yte = te[y_bust_col].values.astype(float)
        if ytr.mean() < 0.005 or ytr.mean() > 0.995:
            continue

        w_b1 = fit_logit_l2(tr[["b1_logit"]].values, ytr, l2=0.0)
        p_b1 = pred_logit(w_b1, te[["b1_logit"]].values)

        Xtr = tr[feat_cols].fillna(0.0).values.astype(float)
        Xte = te[feat_cols].fillna(0.0).values.astype(float)
        mu = Xtr.mean(axis=0)
        sd = np.where(Xtr.std(axis=0) > 1e-8, Xtr.std(axis=0), 1.0)
        Xtr_z = np.clip((Xtr - mu) / sd, -5.0, 5.0)
        Xte_z = np.clip((Xte - mu) / sd, -5.0, 5.0)

        w_lin = fit_logit_l2(np.column_stack([tr["b1_logit"].values, Xtr_z]), ytr, l2=l2)
        p_lin = pred_logit(w_lin, np.column_stack([te["b1_logit"].values, Xte_z]))
        coef_list.append(w_lin[2:])

        b1_tr_l = logit(pred_logit(w_b1, tr[["b1_logit"]].values))
        b1_te_l = logit(p_b1)
        p_gb, gain = fit_lgb_residual(np.column_stack([tr["b1_logit"].values, Xtr]), b1_tr_l, ytr, np.column_stack([te["b1_logit"].values, Xte]), b1_te_l)
        gain_list.append(gain[1:])

        p_b1_l.append(p_b1); p_lin_l.append(p_lin); p_gb_l.append(p_gb)
        y_l.append(yte); c_l.append(te[cluster_col].astype(str).values); idx_l.append(te.index.values)

    if not y_l:
        return None

    y = np.concatenate(y_l); c = np.concatenate(c_l); idx = np.concatenate(idx_l)
    p_b1 = np.concatenate(p_b1_l); p_lin = np.concatenate(p_lin_l); p_gb = np.concatenate(p_gb_l)

    def _metrics(p_m, name):
        db, dlo, dhi, dp = cluster_boot_diff(brier_vec(p_m, y), brier_vec(p_b1, y), c)
        dll, llo, lhi, lp = cluster_boot_diff(ll_vec(p_m, y), ll_vec(p_b1, y), c)
        auroc_b1 = round(float(roc_auc_score(y, p_b1)), 5) if 0 < y.mean() < 1 else None
        auroc_m = round(float(roc_auc_score(y, p_m)), 5) if 0 < y.mean() < 1 else None
        prauc_b1 = round(float(average_precision_score(y, p_b1)), 5) if 0 < y.mean() < 1 else None
        prauc_m = round(float(average_precision_score(y, p_m)), 5) if 0 < y.mean() < 1 else None
        qsep = cluster_boot_q5_q1(y, p_m, c)
        return {
            "model": name, "n": int(len(y)), "n_games": int(len(np.unique(c))),
            "base_bust": round(float(y.mean()), 5),
            "brier_b1": round(float(brier_vec(p_b1, y).mean()), 6),
            "brier_m": round(float(brier_vec(p_m, y).mean()), 6),
            "dBrier": db, "dBrier_ci": [dlo, dhi], "p_dBrier": dp,
            "dLL": dll, "dLL_ci": [llo, lhi], "p_dLL": lp,
            "auroc_b1": auroc_b1, "auroc_m": auroc_m, "dAUROC": round(auroc_m - auroc_b1, 5) if (auroc_m and auroc_b1) else None,
            "prauc_b1": prauc_b1, "prauc_m": prauc_m,
            "quintile_sep": qsep,
        }

    # Top feature drivers (standardized L2-logit abs coef + LightGBM gain)
    mean_coef = np.mean(coef_list, axis=0)
    mean_gain = np.mean(gain_list, axis=0)
    top_lin = sorted(zip(feat_cols, mean_coef), key=lambda x: abs(x[1]), reverse=True)[:10]
    top_gb = sorted(zip(feat_cols, mean_gain), key=lambda x: x[1], reverse=True)[:10]

    return {
        "linear": _metrics(p_lin, "TH_L2Logit"),
        "gbdt": _metrics(p_gb, "TH_LGBResid"),
        "top_lin_drivers": [{"feature": k, "std_coef": round(float(v), 5)} for k, v in top_lin],
        "top_gbdt_drivers": [{"feature": k, "gain": round(float(v), 2)} for k, v in top_gb],
        "oof": {"idx": idx, "y": y, "c": c, "p_b1": p_b1, "p_lin": p_lin, "p_gb": p_gb},
    }


def eval_slice_from_oof(d_full, oof, mask_fn, label):
    idx = oof["idx"]
    sub_df = d_full.iloc[idx]
    m = mask_fn(sub_df)
    n = int(m.sum())
    if n < 25:
        return {"slice": label, "n": n, "note": "too_small"}
    y = oof["y"][m]; c = oof["c"][m]
    p_b1 = oof["p_b1"][m]; p_lin = oof["p_lin"][m]; p_gb = oof["p_gb"][m]
    out = {"slice": label, "n": n, "n_games": int(len(np.unique(c))), "base_bust": round(float(y.mean()), 5)}
    for k, pm in [("linear", p_lin), ("gbdt", p_gb)]:
        db, dlo, dhi, dp = cluster_boot_diff(brier_vec(pm, y), brier_vec(p_b1, y), c)
        dll, llo, lhi, lp = cluster_boot_diff(ll_vec(pm, y), ll_vec(p_b1, y), c)
        auroc_b1 = round(float(roc_auc_score(y, p_b1)), 5) if 0 < y.mean() < 1 else None
        auroc_m = round(float(roc_auc_score(y, pm)), 5) if 0 < y.mean() < 1 else None
        out[k] = {
            "dBrier": db, "dBrier_ci": [dlo, dhi], "p_dBrier": dp,
            "dLL": dll, "dLL_ci": [llo, lhi], "p_dLL": lp,
            "auroc_b1": auroc_b1, "auroc_m": auroc_m,
            "quintile_sep": cluster_boot_q5_q1(y, pm, c),
        }
    return out


def eval_fbq015_real_asks(legs_df, sport_name, d_eval, oof_yes, oof_no):
    """Genuine offered real asks ONLY (fbq015_legs.parquet). Exact Kalshi ceil fee."""
    sub = legs_df[legs_df["sport"] == sport_name][["gid", "pid", "market", "line", "side", "ask", "hit"]].copy()
    sub["gid"] = sub["gid"].astype(str); sub["pid"] = sub["pid"].astype(str)
    sub["line"] = sub["line"].astype(float).round(4)
    sub["mkt_norm"] = sub["market"].str.replace("^player_", "", regex=True)

    # Attach OOS bust probabilities from oof_yes (YES bust = under) and oof_no (NO bust = over)
    parts = []
    for side_lbl, oof in [("YES", oof_yes), ("NO", oof_no)]:
        if oof is None:
            continue
        p = d_eval.iloc[oof["idx"]][["gid", "pid", "market", "line"]].copy()
        p["gid"] = p["gid"].astype(str); p["pid"] = p["pid"].astype(str)
        p["line"] = p["line"].astype(float).round(4)
        p["mkt_norm"] = p["market"].str.replace("^player_", "", regex=True)
        p["side"] = side_lbl
        p["p_bust_gb"] = oof["p_gb"]
        p["p_bust_b1"] = oof["p_b1"]
        parts.append(p.drop_duplicates(["gid", "pid", "mkt_norm", "line", "side"]))
    if not parts:
        return {"n_joined": 0}
    pred_df = pd.concat(parts, ignore_index=True)
    j = sub.merge(pred_df[["gid", "pid", "mkt_norm", "line", "side", "p_bust_gb", "p_bust_b1"]],
                  on=["gid", "pid", "mkt_norm", "line", "side"], how="inner")
    if len(j) == 0:
        return {"n_joined": 0}

    ask = clip_p(j["ask"].values)
    hit = j["hit"].values.astype(float)
    bust = 1.0 - hit
    fee = kalshi_ceil_fee_vec(ask)
    net_ret = (hit / (ask + fee)) - 1.0
    gross_ret = (hit / ask) - 1.0
    p_hit_gb = 1.0 - j["p_bust_gb"].values
    ev_net = p_hit_gb - (ask + fee)
    c = j["gid"].values

    out = {"n_joined": int(len(j)), "n_games": int(j["gid"].nunique())}
    for bname, bmask in [
        ("all", np.ones(len(j), dtype=bool)),
        ("all_ev_gt0", ev_net > 0.0),
        ("ask_ge_080", ask >= 0.80),
        ("ask_ge_080_NO", (ask >= 0.80) & (j["side"].values == "NO")),
        ("ask_ge_080_YES", (ask >= 0.80) & (j["side"].values == "YES")),
        ("ask_ge_090", ask >= 0.90),
    ]:
        cnt = int(bmask.sum())
        if cnt < 10:
            out[bname] = {"n": cnt}
            continue
        rec = {
            "n": cnt, "n_games": int(len(np.unique(c[bmask]))),
            "hit_rate": round(float(hit[bmask].mean()), 4),
            "bust_rate": round(float(bust[bmask].mean()), 4),
            "mean_ask": round(float(ask[bmask].mean()), 4),
            "mean_fee": round(float(fee[bmask].mean()), 4),
            "gross_roi": cluster_boot_mean(gross_ret[bmask], c[bmask]),
            "net_ceil_roi": cluster_boot_mean(net_ret[bmask], c[bmask]),
        }
        if cnt >= 50:
            # Also check Q1 (safest 20% hazard) vs Q5 (riskiest 20% hazard) net ceil-fee ROI & bust rate
            sc = j["p_bust_gb"].values[bmask]
            q20, q80 = np.percentile(sc, [20, 80])
            m1 = sc <= q20; m5 = sc >= q80
            rec["q1_safest_bust"] = round(float(bust[bmask][m1].mean()), 4)
            rec["q5_riskiest_bust"] = round(float(bust[bmask][m5].mean()), 4)
            rec["q1_safest_net_roi"] = cluster_boot_mean(net_ret[bmask][m1], c[bmask][m1])
            rec["q5_riskiest_net_roi"] = cluster_boot_mean(net_ret[bmask][m5], c[bmask][m5])
        out[bname] = rec
    return out


def eval_live_kalshi_combos_et():
    """Real finalized Kalshi asks from data/real_kalshi_combos.jsonl with ET slate_date join (CoS-064 guardrail #2)."""
    seen = {}
    with open(f"{BASE}/data/real_kalshi_combos.jsonl") as f:
        for line in f:
            r = json.loads(line)
            sdate = r.get("slate_date")
            if not sdate and r.get("placed_at"):
                try:
                    dt = datetime.fromisoformat(str(r["placed_at"]).replace("Z", "+00:00"))
                    sdate = dt.astimezone(ET_TZ).strftime("%Y-%m-%d")
                except Exception:
                    sdate = None
            for lg in (r.get("legs") or []):
                if not isinstance(lg, dict):
                    continue
                outcome = lg.get("outcome")
                ask = lg.get("side_ask")
                if ask is None:
                    ask = lg.get("ask") or lg.get("ask_at_place")
                if outcome not in ("hit", "miss") or ask is None:
                    continue
                ask = float(ask)
                if not (0.01 < ask < 0.99):
                    continue
                sp = str(lg.get("sport") or lg.get("sport_from_series") or "").upper()
                if sp not in ("NBA", "NHL", "NFL"):
                    continue
                tk = str(lg.get("market_ticker") or lg.get("ticker") or "")
                side = str(lg.get("side") or "yes").lower()
                key = (tk, side)
                if key in seen:
                    continue
                parts = tk.split("-")
                gkey = parts[1] if len(parts) >= 2 else tk
                seen[key] = {
                    "sport": sp, "slate_date_et": sdate or "unknown", "gkey": gkey,
                    "side": side, "ask": ask, "hit": 1.0 if outcome == "hit" else 0.0,
                }
    dfk = pd.DataFrame(list(seen.values()))
    out = {"n_unique_legs": int(len(dfk)), "n_et_dates": int(dfk["slate_date_et"].nunique())}
    for band_lbl, lo_b in [("ask_ge_080", 0.80), ("ask_ge_090", 0.90)]:
        b_out = {}
        for sp in ("ALL", "NBA", "NHL", "NFL"):
            for side in ("all", "yes", "no"):
                sub = dfk[dfk["ask"] >= lo_b]
                if sp != "ALL":
                    sub = sub[sub["sport"] == sp]
                if side != "all":
                    sub = sub[sub["side"] == side]
                k = f"{sp}_{side.upper()}"
                if len(sub) < 10:
                    b_out[k] = {"n": int(len(sub))}
                    continue
                y = sub["hit"].values; ask = clip_p(sub["ask"].values)
                fee = kalshi_ceil_fee_vec(ask); c = sub["gkey"].values
                b_out[k] = {
                    "n": int(len(sub)), "n_games": int(sub["gkey"].nunique()),
                    "hit_rate": round(float(y.mean()), 4), "bust_rate": round(float(1.0 - y.mean()), 4),
                    "mean_ask": round(float(ask.mean()), 4), "mean_fee": round(float(fee.mean()), 4),
                    "gross_roi": cluster_boot_mean((y / ask) - 1.0, c),
                    "net_ceil_roi": cluster_boot_mean((y / (ask + fee)) - 1.0, c),
                }
        out[band_lbl] = b_out
    return out


def main():
    results = {"nba": {}, "nhl": {}, "nfl": {}, "real_asks_fbq015": {}, "real_asks_live_kalshi": {}}
    all_tests = []  # collect (test_key, p_dBrier, p_lift) for BH/Holm
    legs_df = pd.read_parquet(f"{BASE}/research/freebuff_runs/fbq015_legs.parquet",
                              columns=["sport", "gid", "pid", "market", "line", "side", "ask", "hit"])

    # ================= 1. NBA =================
    print("=== 1. NBA Expanding WF Tail-Bust Eval ===")
    nba_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nba_base.parquet",
                               columns=["gid", "pid", "date_et", "season", "market", "line", "nv_over", "over", "actual"])
    nba_th = pd.read_parquet(f"{OUT_DIR}/nba_tail_hazard.parquet")
    nba_base["gid"] = nba_base["gid"].astype(str); nba_base["pid"] = nba_base["pid"].astype(str)
    nba_th["gid"] = nba_th["gid"].astype(str); nba_th["pid"] = nba_th["pid"].astype(str)
    th_nba_cols = sorted([c for c in nba_th.columns if c.startswith("th_nba_")])
    nba_df = nba_base.merge(nba_th[["gid", "pid", "slate_date"] + th_nba_cols], on=["gid", "pid"], how="inner")

    # Add contract-level causal NegBin pmf(N), z_to_p90/p10, cushion_no + prior empirical breach rates
    nba_mkt_map = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    nba_df, c_cols1 = add_contract_tail_features(nba_df, nba_mkt_map, "th_nba")
    pf_raw = pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
    pf_raw = pf_raw[pf_raw["season"].isin([2023, 2024, 2025])][["pid", "date", "season", "pts", "reb", "ast", "tpm"]].copy()
    pf_raw["slate_date"] = pd.to_datetime(pf_raw["date"]).dt.strftime("%Y-%m-%d")
    pf_raw["season_str"] = pf_raw["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    nba_df, c_cols2 = add_prior_empirical_breach_rates(nba_df, pf_raw, nba_mkt_map, id_col="pid", date_col="slate_date", season_col="season_str" if "season_str" in nba_df.columns else "season")
    del pf_raw; gc.collect()

    feat_nba = th_nba_cols + c_cols1 + c_cols2
    # Targets: YES bust (= under = 1-over), NO bust (= over), YES extreme floor-bust (actual <= 0.5*line), NO extreme ceiling-bust (actual >= 1.5*line)
    nba_df["y_yes_bust"] = 1.0 - nba_df["over"].astype(float)
    nba_df["p_yes_bust_mkt"] = 1.0 - nba_df["nv_over"].astype(float)
    nba_df["y_no_bust"] = nba_df["over"].astype(float)
    nba_df["p_no_bust_mkt"] = nba_df["nv_over"].astype(float)
    nba_df["y_yes_floor_bust"] = (nba_df["actual"].astype(float) <= 0.5 * nba_df["line"].astype(float)).astype(float)
    nba_df["y_no_ceil_bust"] = (nba_df["actual"].astype(float) >= 1.5 * nba_df["line"].astype(float)).astype(float)

    nba_yes = run_wf_bust_eval(nba_df, "season", ["2024-25", "2025-26"], "p_yes_bust_mkt", "y_yes_bust", feat_nba)
    nba_no = run_wf_bust_eval(nba_df, "season", ["2024-25", "2025-26"], "p_no_bust_mkt", "y_no_bust", feat_nba)
    nba_floor = run_wf_bust_eval(nba_df, "season", ["2024-25", "2025-26"], "p_yes_bust_mkt", "y_yes_floor_bust", feat_nba)
    nba_ceil = run_wf_bust_eval(nba_df, "season", ["2024-25", "2025-26"], "p_no_bust_mkt", "y_no_ceil_bust", feat_nba)

    nba_slices = [
        eval_slice_from_oof(nba_df, nba_no["oof"], lambda d: d["nv_over"].values <= 0.30, "NBA_NO_ge_70pct"),
        eval_slice_from_oof(nba_df, nba_no["oof"], lambda d: d["nv_over"].values <= 0.25, "NBA_NO_ge_75pct"),
        eval_slice_from_oof(nba_df, nba_no["oof"], lambda d: d["nv_over"].values <= 0.20, "NBA_NO_ge_80pct"),
    ]
    results["real_asks_fbq015"]["NBA"] = eval_fbq015_real_asks(legs_df, "NBA", nba_df, nba_yes["oof"], nba_no["oof"])
    for k, res in [("nba_yes_all", nba_yes), ("nba_no_all", nba_no), ("nba_yes_floor50", nba_floor), ("nba_no_ceil150", nba_ceil)]:
        res_clean = {kk: vv for kk, vv in res.items() if kk != "oof"}
        results["nba"][k] = res_clean
        all_tests.append((k + "_gbdt", res["gbdt"]["p_dBrier"], res["gbdt"]["quintile_sep"].get("p_lift_gt0", 1.0)))
        all_tests.append((k + "_lin", res["linear"]["p_dBrier"], res["linear"]["quintile_sep"].get("p_lift_gt0", 1.0)))
    results["nba"]["fav_slices"] = nba_slices
    results["nba"]["n_joined"] = int(len(nba_df))
    del nba_base, nba_th, nba_df, nba_yes, nba_no, nba_floor, nba_ceil
    gc.collect()

    # ================= 2. NHL =================
    print("=== 2. NHL Expanding WF Tail-Bust Eval ===")
    nhl_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet",
                               columns=["gid", "pid", "date", "season", "market", "line", "market_p", "y", "actual"])
    nhl_th = pd.read_parquet(f"{OUT_DIR}/nhl_tail_hazard.parquet")
    nhl_base["gid"] = nhl_base["gid"].astype(str); nhl_base["pid"] = nhl_base["pid"].astype(str)
    nhl_th["gid"] = nhl_th["gid"].astype(str); nhl_th["pid"] = nhl_th["pid"].astype(str)
    th_nhl_cols = sorted([c for c in nhl_th.columns if c.startswith("th_nhl_")])
    nhl_df = nhl_base.merge(nhl_th[["gid", "pid", "slate_date", "season_yr"] + th_nhl_cols], on=["gid", "pid"], how="inner")

    nhl_mkt_map = {"player_points": "pts", "player_shots_on_goal": "sog"}
    nhl_df, c1 = add_contract_tail_features(nhl_df, nhl_mkt_map, "th_nhl")
    nhl_raw = pd.read_pickle(f"{BASE}/data/projection_cache/nhl_raw.pkl")[["pid", "date", "points", "sog"]].copy()
    nhl_raw["slate_date"] = pd.to_datetime(nhl_raw["date"]).dt.strftime("%Y-%m-%d")
    nhl_raw["season_yr"] = np.where(pd.to_datetime(nhl_raw["date"]).dt.month >= 9, pd.to_datetime(nhl_raw["date"]).dt.year, pd.to_datetime(nhl_raw["date"]).dt.year - 1)
    nhl_raw = nhl_raw.rename(columns={"points": "pts"})
    nhl_df, c2 = add_prior_empirical_breach_rates(nhl_df, nhl_raw, nhl_mkt_map, id_col="pid", date_col="slate_date", season_col="season_yr")
    del nhl_raw; gc.collect()

    feat_nhl = th_nhl_cols + c1 + c2
    nhl_df["y_yes_bust"] = 1.0 - nhl_df["y"].astype(float)
    nhl_df["p_yes_bust_mkt"] = 1.0 - nhl_df["market_p"].astype(float)
    nhl_df["y_no_bust"] = nhl_df["y"].astype(float)
    nhl_df["p_no_bust_mkt"] = nhl_df["market_p"].astype(float)
    nhl_df["y_yes_floor_bust"] = (nhl_df["actual"].astype(float) == 0.0).astype(float)
    nhl_df["y_no_ceil_bust"] = (nhl_df["actual"].astype(float) >= np.maximum(nhl_df["line"].astype(float) + 1.5, 1.5 * nhl_df["line"].astype(float))).astype(float)

    nhl_yes = run_wf_bust_eval(nhl_df, "season", ["2024-25", "2025-26", "2026-27"], "p_yes_bust_mkt", "y_yes_bust", feat_nhl)
    nhl_no = run_wf_bust_eval(nhl_df, "season", ["2024-25", "2025-26", "2026-27"], "p_no_bust_mkt", "y_no_bust", feat_nhl)
    nhl_floor = run_wf_bust_eval(nhl_df, "season", ["2024-25", "2025-26", "2026-27"], "p_yes_bust_mkt", "y_yes_floor_bust", feat_nhl)
    nhl_ceil = run_wf_bust_eval(nhl_df, "season", ["2024-25", "2025-26", "2026-27"], "p_no_bust_mkt", "y_no_ceil_bust", feat_nhl)

    nhl_slices = [
        eval_slice_from_oof(nhl_df, nhl_no["oof"], lambda d: d["market_p"].values <= 0.30, "NHL_NO_ge_70pct"),
        eval_slice_from_oof(nhl_df, nhl_no["oof"], lambda d: d["market_p"].values <= 0.20, "NHL_NO_ge_80pct"),
        eval_slice_from_oof(nhl_df, nhl_no["oof"], lambda d: d["market_p"].values <= 0.10, "NHL_NO_ge_90pct"),
        eval_slice_from_oof(nhl_df, nhl_yes["oof"], lambda d: d["market_p"].values >= 0.70, "NHL_YES_ge_70pct"),
    ]
    results["real_asks_fbq015"]["NHL"] = eval_fbq015_real_asks(legs_df, "NHL", nhl_df, nhl_yes["oof"], nhl_no["oof"])
    for k, res in [("nhl_yes_all", nhl_yes), ("nhl_no_all", nhl_no), ("nhl_yes_floor0", nhl_floor), ("nhl_no_ceil", nhl_ceil)]:
        results["nhl"][k] = {kk: vv for kk, vv in res.items() if kk != "oof"}
        all_tests.append((k + "_gbdt", res["gbdt"]["p_dBrier"], res["gbdt"]["quintile_sep"].get("p_lift_gt0", 1.0)))
        all_tests.append((k + "_lin", res["linear"]["p_dBrier"], res["linear"]["quintile_sep"].get("p_lift_gt0", 1.0)))
    results["nhl"]["fav_slices"] = nhl_slices
    results["nhl"]["n_joined"] = int(len(nhl_df))
    del nhl_base, nhl_th, nhl_df, nhl_yes, nhl_no, nhl_floor, nhl_ceil
    gc.collect()

    # ================= 3. NFL =================
    print("=== 3. NFL Expanding WF Tail-Bust Eval ===")
    nfl_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet",
                               columns=["gid", "pid", "date", "nfl_season", "market", "line", "market_p", "y", "actual"])
    nfl_th = pd.read_parquet(f"{OUT_DIR}/nfl_tail_hazard.parquet")
    nfl_base["gid"] = nfl_base["gid"].astype(str); nfl_base["pid"] = nfl_base["pid"].astype(str)
    nfl_th["gid"] = nfl_th["gid"].astype(str); nfl_th["pid"] = nfl_th["pid"].astype(str)
    th_nfl_cols = sorted([c for c in nfl_th.columns if c.startswith("th_nfl_")])
    nfl_df = nfl_base.merge(nfl_th[["gid", "pid", "slate_date", "season"] + th_nfl_cols], on=["gid", "pid"], how="inner")

    nfl_mkt_map = {"player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds", "player_receptions": "rec"}
    nfl_df, c1 = add_contract_tail_features(nfl_df, nfl_mkt_map, "th_nfl", mean_suf="mean12", std_suf="std12", p90_suf="p90_12", p10_suf="p10_12", fano_suf="fano12")
    # Build prior empirical breach rates from nfl_base actuals (one row per pid/gid/market -> pivot)
    nfl_hist = nfl_df[["pid", "slate_date", "season", "market", "actual"]].drop_duplicates(["pid", "slate_date", "market"]).pivot(
        index=["pid", "slate_date", "season"], columns="market", values="actual"
    ).reset_index().rename(columns=nfl_mkt_map)
    for st in ("rec_yds", "rush_yds", "rec"):
        if st not in nfl_hist.columns:
            nfl_hist[st] = 0.0
        nfl_hist[st] = nfl_hist[st].fillna(0.0)
    nfl_df, c2 = add_prior_empirical_breach_rates(nfl_df, nfl_hist, nfl_mkt_map, id_col="pid", date_col="slate_date", season_col="season")
    del nfl_hist; gc.collect()

    feat_nfl = th_nfl_cols + c1 + c2
    nfl_df["y_yes_bust"] = 1.0 - nfl_df["y"].astype(float)
    nfl_df["p_yes_bust_mkt"] = 1.0 - nfl_df["market_p"].astype(float)
    nfl_df["y_no_bust"] = nfl_df["y"].astype(float)
    nfl_df["p_no_bust_mkt"] = nfl_df["market_p"].astype(float)
    nfl_df["y_yes_floor_bust"] = (nfl_df["actual"].astype(float) <= 0.5 * nfl_df["line"].astype(float)).astype(float)
    nfl_df["y_no_ceil_bust"] = (nfl_df["actual"].astype(float) >= 1.5 * nfl_df["line"].astype(float)).astype(float)

    nfl_yes = run_wf_bust_eval(nfl_df, "nfl_season", [2024, 2025], "p_yes_bust_mkt", "y_yes_bust", feat_nfl)
    nfl_no = run_wf_bust_eval(nfl_df, "nfl_season", [2024, 2025], "p_no_bust_mkt", "y_no_bust", feat_nfl)
    nfl_floor = run_wf_bust_eval(nfl_df, "nfl_season", [2024, 2025], "p_yes_bust_mkt", "y_yes_floor_bust", feat_nfl)
    nfl_ceil = run_wf_bust_eval(nfl_df, "nfl_season", [2024, 2025], "p_no_bust_mkt", "y_no_ceil_bust", feat_nfl)

    nfl_slices = [
        eval_slice_from_oof(nfl_df, nfl_yes["oof"], lambda d: d["market_p"].values >= 0.80, "NFL_YES_ge_80pct"),
        eval_slice_from_oof(nfl_df, nfl_no["oof"], lambda d: d["market_p"].values <= 0.20, "NFL_NO_ge_80pct"),
        eval_slice_from_oof(nfl_df, nfl_yes["oof"], lambda d: d["market_p"].values >= 0.70, "NFL_YES_ge_70pct"),
        eval_slice_from_oof(nfl_df, nfl_no["oof"], lambda d: d["market_p"].values <= 0.30, "NFL_NO_ge_70pct"),
    ]
    results["real_asks_fbq015"]["NFL"] = eval_fbq015_real_asks(legs_df, "NFL", nfl_df, nfl_yes["oof"], nfl_no["oof"])
    for k, res in [("nfl_yes_all", nfl_yes), ("nfl_no_all", nfl_no), ("nfl_yes_floor50", nfl_floor), ("nfl_no_ceil150", nfl_ceil)]:
        results["nfl"][k] = {kk: vv for kk, vv in res.items() if kk != "oof"}
        all_tests.append((k + "_gbdt", res["gbdt"]["p_dBrier"], res["gbdt"]["quintile_sep"].get("p_lift_gt0", 1.0)))
        all_tests.append((k + "_lin", res["linear"]["p_dBrier"], res["linear"]["quintile_sep"].get("p_lift_gt0", 1.0)))
    results["nfl"]["fav_slices"] = nfl_slices
    results["nfl"]["n_joined"] = int(len(nfl_df))
    del nfl_base, nfl_th, nfl_df, nfl_yes, nfl_no, nfl_floor, nfl_ceil
    gc.collect()

    # Global BH & Holm across all 24 WF tests
    p_brier_all = [x[1] for x in all_tests]
    p_lift_all = [x[2] for x in all_tests]
    bh_b = bh_adjust(p_brier_all); holm_b = holm_adjust(p_brier_all)
    bh_l = bh_adjust(p_lift_all); holm_l = holm_adjust(p_lift_all)
    results["multiple_testing"] = [
        {"test": all_tests[i][0], "p_dBrier": p_brier_all[i], "p_dBrier_bh": bh_b[i], "p_dBrier_holm": holm_b[i],
         "p_lift_gt0": p_lift_all[i], "p_lift_bh": bh_l[i], "p_lift_holm": holm_l[i]}
        for i in range(len(all_tests))
    ]

    # 4. Real finalized Kalshi combos (ET slate_date)
    results["real_asks_live_kalshi"] = eval_live_kalshi_combos_et()

    out_json = os.path.join(OUT_DIR, "results.json")
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved {out_json}")

    # Compact summary printout
    for sp in ("nba", "nhl", "nfl"):
        print(f"\n--- {sp.upper()} (joined={results[sp]['n_joined']}) ---")
        for k, v in results[sp].items():
            if isinstance(v, dict) and "gbdt" in v:
                g = v["gbdt"]; q = g["quintile_sep"]
                print(f"  {k:18s} [LGB] n={g['n']:5d} base={g['base_bust']:.4f} Q1={q.get('q1_bust')} Q5={q.get('q5_bust')} lift={q.get('lift_q5_m_q1')} {q.get('lift_ci')} | dBrier={g['dBrier']:+.6f} {g['dBrier_ci']} p={g['p_dBrier']:.4f} | AUROC={g['auroc_b1']}->{g['auroc_m']}")
        for sl in results[sp]["fav_slices"]:
            if "gbdt" in sl:
                g = sl["gbdt"]; q = g["quintile_sep"]
                print(f"  SLICE {sl['slice']:18s} n={sl['n']:4d} base={sl['base_bust']:.4f} Q1={q.get('q1_bust')} Q5={q.get('q5_bust')} lift={q.get('lift_q5_m_q1')} | dBrier={g['dBrier']:+.6f} p={g['p_dBrier']:.4f} | AUROC={g['auroc_b1']}->{g['auroc_m']}")
            else:
                print(f"  SLICE {sl['slice']:18s} n={sl['n']}")

    print("\n--- REAL ASKS fbq015 ---")
    for sp in ("NBA", "NHL", "NFL"):
        d = results["real_asks_fbq015"][sp]
        for bk in ("all", "all_ev_gt0", "ask_ge_080"):
            r = d.get(bk, {})
            if "net_ceil_roi" in r:
                print(f"  {sp} {bk:12s} n={r['n']:5d} bust={r['bust_rate']:.4f} ask={r['mean_ask']:.4f} fee={r['mean_fee']:.4f} net_roi={r['net_ceil_roi']['mean']} [{r['net_ceil_roi']['ci_lo']}, {r['net_ceil_roi']['ci_hi']}] | Q1_bust={r.get('q1_safest_bust')} Q5_bust={r.get('q5_riskiest_bust')}")
            else:
                print(f"  {sp} {bk:12s} n={r.get('n',0)}")

    print("\n--- LIVE KALSHI REAL ASKS (ET slate_date) ---")
    lk = results["real_asks_live_kalshi"]
    print(f"  total_unique={lk['n_unique_legs']}, n_et_dates={lk['n_et_dates']}")
    for b in ("ask_ge_080", "ask_ge_090"):
        for k in ("ALL_ALL", "ALL_YES", "ALL_NO", "NBA_YES", "NBA_NO", "NHL_NO", "NFL_NO"):
            r = lk[b].get(k, {})
            if "net_ceil_roi" in r:
                print(f"  {b} {k:10s} n={r['n']:4d} bust={r['bust_rate']:.4f} ask={r['mean_ask']:.4f} fee={r['mean_fee']:.4f} net_roi={r['net_ceil_roi']['mean']} [{r['net_ceil_roi']['ci_lo']}, {r['net_ceil_roi']['ci_hi']}]")


if __name__ == "__main__":
    main()
