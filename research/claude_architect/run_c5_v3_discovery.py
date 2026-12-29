
import json, math, os
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy.optimize import minimize

inp_dir = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/claude_architect/c5_v3_discovery"))
out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/claude_architect/c5_v3_discovery/out"))
out_dir.mkdir(parents=True, exist_ok=True)

quotes = pd.read_parquet(inp_dir / "discovery_quotes_le_2026_12_26.parquet")
assert str(quotes["game_date_pt"].max()) <= "2026-12-26", "DATE LEAK IN QUOTES!"

settle_rows = [json.loads(ln) for ln in (inp_dir / "settlements_le_2026_12_26.jsonl").read_text().splitlines() if ln.strip()]
settle = pd.DataFrame(settle_rows)

def resolve_y_yes(row):
    st = str(row.get("status") or "").lower()
    res = str(row.get("result") or "").lower()
    svd = row.get("settlement_value_dollars")
    if st not in ("finalized", "settled", "determined"):
        return np.nan, "unsettled_active"
    if res in ("void", "cancelled", "canceled"):
        return np.nan, "void_cancelled"
    if svd not in (None, ""):
        try:
            v = float(svd)
            if 0.0 <= v <= 1.0:
                reason = "scalar" if (res == "scalar" or (0.0 < v < 1.0)) else "binary"
                return v, reason
        except Exception:
            pass
    if res == "yes":
        return 1.0, "binary"
    if res == "no":
        return 0.0, "binary"
    return np.nan, "missing_outcome"

yy = settle.apply(resolve_y_yes, axis=1)
settle["y_yes"] = [x[0] for x in yy]
settle["outcome_kind"] = [x[1] for x in yy]

# Merge quotes with outcomes
df = quotes.merge(settle[["ticker", "y_yes", "outcome_kind", "status", "result", "settlement_value_dollars"]], on="ticker", how="left")
df["outcome_kind"] = df["outcome_kind"].fillna("no_settlement_row")

def cluster_se_wmean(vals, weights, clusters):
    """Weighted mean and cluster-robust SE with G/(G-1) correction."""
    w = np.asarray(weights, dtype=float)
    x = np.asarray(vals, dtype=float)
    c = np.asarray(clusters)
    wsum = w.sum()
    if wsum <= 0 or len(x) == 0:
        return np.nan, np.nan, 0
    mu = float(np.sum(w * x) / wsum)
    # group sums of w_i * (x_i - mu)
    tmp = pd.DataFrame({"c": c, "s": w * (x - mu)}).groupby("c", sort=False)["s"].sum().to_numpy()
    G = len(tmp)
    if G < 2:
        return mu, np.nan, G
    var = (G / (G - 1.0)) * float(np.sum(tmp ** 2)) / (wsum ** 2)
    return mu, float(math.sqrt(max(0.0, var))), G

def logistic(z):
    z = np.clip(z, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))

def logit(p):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))

def log_loss(y, p, w=None):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    if w is None:
        return float(np.mean(ll))
    return float(np.sum(w * ll) / np.sum(w))

def brier(y, p, w=None):
    b = (y - p) ** 2
    if w is None:
        return float(np.mean(b))
    return float(np.sum(w * b) / np.sum(w))

def eb_shrink_additive(df_cells, val_col, se_col):
    """Empirical Bayes / ridge shrinkage of cell estimate toward sport + type + band additive mean."""
    sub = df_cells[df_cells["clears_60g_12d"] & df_cells[val_col].notna() & df_cells[se_col].notna() & (df_cells[se_col] > 0)].copy()
    if len(sub) < 10:
        return np.full(len(df_cells), np.nan), {"tau2": np.nan, "note": "too_few_cells"}
    y = sub[val_col].to_numpy(dtype=float)
    se2 = (sub[se_col].to_numpy(dtype=float)) ** 2
    # Design matrix: intercept + sport + type + band (ridge stabilized)
    X_df = pd.get_dummies(sub[["sport", "type", "band"]], drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(sub)), X_df.to_numpy(dtype=float)])
    # Estimate prior mean beta via WLS with tiny ridge, and tau2 via method of moments
    def fit_beta(tau2):
        W = 1.0 / (se2 + max(tau2, 1e-9))
        XtW = X.T * W
        reg = np.eye(X.shape[1]) * 1e-3
        reg[0, 0] = 0.0
        beta = np.linalg.solve(XtW @ X + reg, XtW @ y)
        return beta, X @ beta
    beta0, mu0 = fit_beta(0.0)
    resid2 = (y - mu0) ** 2
    p_eff = X.shape[1]
    dof = max(1, len(y) - p_eff)
    # DerSimonian-Laird style excess variance (in pp^2)
    tau2 = max(0.0, float((np.sum(resid2) - np.sum(se2) * (dof / len(y))) / dof))
    beta, mu_sub = fit_beta(tau2)
    # Apply prior to ALL cells (using 0 for unseen dummy cols)
    all_X_df = pd.get_dummies(df_cells[["sport", "type", "band"]], drop_first=True, dtype=float)
    all_X_df = all_X_df.reindex(columns=X_df.columns, fill_value=0.0)
    X_all = np.column_stack([np.ones(len(df_cells)), all_X_df.to_numpy(dtype=float)])
    mu_all = X_all @ beta
    shrunk = np.full(len(df_cells), np.nan)
    for i, row in df_cells.reset_index(drop=True).iterrows():
        yv = row[val_col]
        sev = row[se_col]
        if pd.notna(yv) and pd.notna(sev) and sev > 0:
            v = sev ** 2
            shrunk[i] = float((mu_all[i] * v + yv * tau2) / (v + tau2)) if (v + tau2) > 0 else float(mu_all[i])
        else:
            shrunk[i] = float(mu_all[i])
    return shrunk, {"tau2_pp2": round(tau2, 4), "tau_pp": round(math.sqrt(tau2), 3), "n_fit_cells": int(len(sub))}

def analyze_window(win_name):
    w_all = df[df["window"] == win_name].copy()
    # Dropped markets by reason (unique tickers)
    tk_stat = w_all.drop_duplicates("ticker")
    dropped_reasons = tk_stat["outcome_kind"].value_counts().to_dict()
    scalar_by_series = tk_stat[tk_stat["outcome_kind"] == "scalar"]["series"].value_counts().to_dict()

    w = w_all[w_all["y_yes"].notna()].copy()
    assert str(w["game_date_pt"].max()) <= "2026-12-26"
    w["y_side"] = np.where(w["side"] == "yes", w["y_yes"], 1.0 - w["y_yes"])
    w["mid"] = (w["bid_v"] + w["ask_v"]) / 2.0
    w["fee"] = 0.07 * w["ask_v"] * (1.0 - w["ask_v"])
    w["mid_err_pp"] = 100.0 * (w["y_side"] - w["mid"])
    w["ask_pnl_pp"] = 100.0 * (w["y_side"] - w["ask_v"] - w["fee"])
    w["v3_type"] = np.where(w["market_type"].str.startswith("prop_"), "prop", w["market_type"])

    bins = [-np.inf, 0.10, 0.30, 0.50, 0.70, 0.90, np.inf]
    labels = ["<10", "10-30", "30-50", "50-70", "70-90", "90+"]
    w["band"] = pd.cut(w["mid"], bins=bins, labels=labels, right=False).astype(str)

    # Global unit weights: each player-stat-game (for props) or game-type (for ML/spread/total) sums to 1.0 per side
    w["unit_key"] = np.where(
        w["v3_type"] == "prop",
        w["sport"] + "|" + w["market_type"] + "|" + w["game_key"] + "|" + w["player"].fillna("UNK"),
        w["sport"] + "|" + w["market_type"] + "|" + w["game_key"],
    )
    unit_sizes = w.groupby(["unit_key", "side"])["ticker"].transform("count")
    w["w_unit"] = 1.0 / unit_sizes

    def summarize_sub(sub, metric_col):
        mu, se_g, ng = cluster_se_wmean(sub[metric_col], sub["w_unit"], sub["game_key"])
        _, se_d, nd = cluster_se_wmean(sub[metric_col], sub["w_unit"], sub["game_date_pt"])
        if math.isnan(se_g) and math.isnan(se_d):
            se = np.nan
        elif math.isnan(se_d):
            se = se_g
        elif math.isnan(se_g):
            se = se_d
        else:
            se = max(se_g, se_d)
        t = (mu / se) if (pd.notna(mu) and pd.notna(se) and se > 0) else np.nan
        return dict(mu=mu, se=se, se_g=se_g, se_d=se_d, t=t, ng=ng, nd=nd)

    cells = []
    cell_sides = []
    for sp in ["NBA", "NCAAB", "NHL"]:
        types = ["moneyline", "spread", "total"] if sp == "NCAAB" else ["moneyline", "prop", "spread", "total"]
        for vt in types:
            for b in labels:
                g = w[(w["sport"] == sp) & (w["v3_type"] == vt) & (w["band"] == b)]
                gy = g[g["side"] == "yes"]
                gn = g[g["side"] == "no"]
                nt = int(g["ticker"].nunique())
                ng = int(g["game_key"].nunique())
                nd = int(g["game_date_pt"].nunique())
                clears = (ng >= 60 and nd >= 12)
                sm_mid = summarize_sub(g, "mid_err_pp") if len(g) else {}
                sm_pnl = summarize_sub(g, "ask_pnl_pp") if len(g) else {}
                sm_y = summarize_sub(gy, "ask_pnl_pp") if len(gy) else {}
                sm_n = summarize_sub(gn, "ask_pnl_pp") if len(gn) else {}
                sm_ym = summarize_sub(gy, "mid_err_pp") if len(gy) else {}
                sm_nm = summarize_sub(gn, "mid_err_pp") if len(gn) else {}
                r = lambda x: None if (x is None or (isinstance(x, float) and math.isnan(x))) else round(float(x), 3)
                cells.append({
                    "sport": sp, "type": vt, "band": b,
                    "rows": int(len(g)), "yes_rows": int(len(gy)), "no_rows": int(len(gn)),
                    "tickers": nt, "games": ng, "dates": nd,
                    "w_eff": r(g["w_unit"].sum()) if len(g) else 0.0,
                    "clears_60g_12d": bool(clears),
                    "mid_err_pp": r(sm_mid.get("mu")), "mid_err_se": r(sm_mid.get("se")), "mid_err_t": r(sm_mid.get("t")),
                    "pnl_all_pp": r(sm_pnl.get("mu")), "pnl_all_se": r(sm_pnl.get("se")), "pnl_all_t": r(sm_pnl.get("t")),
                    "yes_mid_err_pp": r(sm_ym.get("mu")), "no_mid_err_pp": r(sm_nm.get("mu")),
                    "yes_pnl_pp": r(sm_y.get("mu")), "yes_pnl_se": r(sm_y.get("se")), "yes_pnl_t": r(sm_y.get("t")), "yes_g": int(gy["game_key"].nunique()), "yes_d": int(gy["game_date_pt"].nunique()),
                    "no_pnl_pp": r(sm_n.get("mu")), "no_pnl_se": r(sm_n.get("se")), "no_pnl_t": r(sm_n.get("t")), "no_g": int(gn["game_key"].nunique()), "no_d": int(gn["game_date_pt"].nunique()),
                })
                for side_name, sub_s, sm_s, sm_sm in [("yes", gy, sm_y, sm_ym), ("no", gn, sm_n, sm_nm)]:
                    sng = int(sub_s["game_key"].nunique()) if len(sub_s) else 0
                    snd = int(sub_s["game_date_pt"].nunique()) if len(sub_s) else 0
                    cell_sides.append({
                        "sport": sp, "type": vt, "band": b, "side": side_name,
                        "rows": int(len(sub_s)), "games": sng, "dates": snd,
                        "w_eff": r(sub_s["w_unit"].sum()) if len(sub_s) else 0.0,
                        "clears_60g_12d": bool(sng >= 60 and snd >= 12),
                        "mid_err_pp": r(sm_sm.get("mu")), "mid_err_se": r(sm_sm.get("se")), "mid_err_t": r(sm_sm.get("t")),
                        "pnl_pp": r(sm_s.get("mu")), "pnl_se": r(sm_s.get("se")), "pnl_se_g": r(sm_s.get("se_g")), "pnl_se_d": r(sm_s.get("se_d")), "pnl_t": r(sm_s.get("t")),
                        "mean_ask": r(float(np.average(sub_s["ask_v"], weights=sub_s["w_unit"]))) if len(sub_s) else None,
                        "mean_mid": r(float(np.average(sub_s["mid"], weights=sub_s["w_unit"]))) if len(sub_s) else None,
                        "mean_spread_c": r(100.0 * float(np.average(sub_s["ask_v"] - sub_s["bid_v"], weights=sub_s["w_unit"]))) if len(sub_s) else None,
                        "mean_fee_c": r(100.0 * float(np.average(sub_s["fee"], weights=sub_s["w_unit"]))) if len(sub_s) else None,
                    })

    cells_df = pd.DataFrame(cells)
    cs_df = pd.DataFrame(cell_sides)
    shr_mid, info_mid = eb_shrink_additive(cells_df, "mid_err_pp", "mid_err_se")
    shr_pnl, info_pnl = eb_shrink_additive(cells_df, "pnl_all_pp", "pnl_all_se")
    cells_df["shrunk_mid_err_pp"] = np.round(shr_mid, 3)
    cells_df["shrunk_pnl_all_pp"] = np.round(shr_pnl, 3)

    shr_cs, info_cs = eb_shrink_additive(cs_df, "pnl_pp", "pnl_se")
    cs_df["shrunk_pnl_pp"] = np.round(shr_cs, 3)

    # C1-min: pooled recalibration logit(p) = a + b * logit(mid) on ONE side per market (YES only), leave-whole-date-out CV
    wy = w[w["side"] == "yes"].copy()
    x_all = logit(wy["mid"].to_numpy(dtype=float))
    y_all = wy["y_yes"].to_numpy(dtype=float)
    w_all_u = wy["w_unit"].to_numpy(dtype=float)
    dates_all = wy["game_date_pt"].to_numpy()
    raw_mid = wy["mid"].to_numpy(dtype=float)

    def fit_platt(x, y, wt):
        def obj(params):
            a, b = params
            p = np.clip(logistic(a + b * x), 1e-6, 1.0 - 1e-6)
            return float(np.sum(wt * (-(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))) / np.sum(wt))
        res = minimize(obj, np.array([0.0, 1.0]), method="BFGS")
        return float(res.x[0]), float(res.x[1])

    oof_p_w = np.zeros(len(wy))
    oof_p_u = np.zeros(len(wy))
    for dt in sorted(np.unique(dates_all)):
        tr = dates_all != dt
        te = ~tr
        aw, bw = fit_platt(x_all[tr], y_all[tr], w_all_u[tr])
        au, bu = fit_platt(x_all[tr], y_all[tr], np.ones(tr.sum()))
        oof_p_w[te] = logistic(aw + bw * x_all[te])
        oof_p_u[te] = logistic(au + bu * x_all[te])
    full_aw, full_bw = fit_platt(x_all, y_all, w_all_u)
    full_au, full_bu = fit_platt(x_all, y_all, np.ones(len(wy)))

    c1_min = {
        "n_markets_yes_only": int(len(wy)),
        "n_dates": int(len(np.unique(dates_all))),
        "unit_weighted": {
            "raw_mid_logloss": round(log_loss(y_all, raw_mid, w_all_u), 6),
            "c1_cv_logloss": round(log_loss(y_all, oof_p_w, w_all_u), 6),
            "delta_logloss_c1_minus_mid": round(log_loss(y_all, oof_p_w, w_all_u) - log_loss(y_all, raw_mid, w_all_u), 6),
            "raw_mid_brier": round(brier(y_all, raw_mid, w_all_u), 6),
            "c1_cv_brier": round(brier(y_all, oof_p_w, w_all_u), 6),
            "full_fit_a": round(full_aw, 4), "full_fit_b": round(full_bw, 4),
        },
        "unweighted": {
            "raw_mid_logloss": round(log_loss(y_all, raw_mid), 6),
            "c1_cv_logloss": round(log_loss(y_all, oof_p_u), 6),
            "delta_logloss_c1_minus_mid": round(log_loss(y_all, oof_p_u) - log_loss(y_all, raw_mid), 6),
            "raw_mid_brier": round(brier(y_all, raw_mid), 6),
            "c1_cv_brier": round(brier(y_all, oof_p_u), 6),
            "full_fit_a": round(full_au, 4), "full_fit_b": round(full_bu, 4),
        },
    }

    # Overall pooled summary
    overall_pnl_y = summarize_sub(w[w["side"]=="yes"], "ask_pnl_pp")
    overall_pnl_n = summarize_sub(w[w["side"]=="no"], "ask_pnl_pp")
    overall_mid_y = summarize_sub(w[w["side"]=="yes"], "mid_err_pp")

    # Top cell-sides (clearing >=60g & >=12d) by shrunk_pnl_pp
    qual = cs_df[cs_df["clears_60g_12d"] & (cs_df["shrunk_pnl_pp"] > 0)].sort_values("shrunk_pnl_pp", ascending=False)
    top_qual = qual.head(10).to_dict("records")
    top_raw = cs_df[cs_df["clears_60g_12d"]].sort_values("pnl_pp", ascending=False).head(10).to_dict("records")
    worst_raw = cs_df[cs_df["clears_60g_12d"]].sort_values("pnl_pp", ascending=True).head(5).to_dict("records")

    return {
        "window": win_name,
        "dropped_tickers_by_reason": dropped_reasons,
        "scalar_tickers_by_series": scalar_by_series,
        "scored_rows": int(len(w)),
        "scored_tickers": int(w["ticker"].nunique()),
        "scored_games": int(w["game_key"].nunique()),
        "scored_dates": int(w["game_date_pt"].nunique()),
        "date_range": [str(w["game_date_pt"].min()), str(w["game_date_pt"].max())],
        "overall": {
            "yes_mid_err_pp": round(overall_mid_y["mu"], 3), "yes_mid_err_se": round(overall_mid_y["se"], 3), "yes_mid_err_t": round(overall_mid_y["t"], 3),
            "yes_pnl_pp": round(overall_pnl_y["mu"], 3), "yes_pnl_se": round(overall_pnl_y["se"], 3), "yes_pnl_t": round(overall_pnl_y["t"], 3),
            "no_pnl_pp": round(overall_pnl_n["mu"], 3), "no_pnl_se": round(overall_pnl_n["se"], 3), "no_pnl_t": round(overall_pnl_n["t"], 3),
        },
        "eb_info": {"cells_mid": info_mid, "cells_pnl": info_pnl, "cell_sides_pnl": info_cs},
        "c1_min": c1_min,
        "cells_clearing_60g_12d": int(cells_df["clears_60g_12d"].sum()),
        "cell_sides_clearing_60g_12d": int(cs_df["clears_60g_12d"].sum()),
        "top_shrunk_positive_cell_sides": top_qual,
        "top_raw_cell_sides": top_raw,
        "worst_raw_cell_sides": worst_raw,
        "cells_66": cells_df.to_dict("records"),
        "cell_sides_132": cs_df.to_dict("records"),
    }

results = {
    "T60": analyze_window("T60"),
    "T15": analyze_window("T15"),
    "T120": analyze_window("T120"),
    "ledger": {
        "entry_count": 1,
        "cell_sides_searched": 132,
        "prior_tries_experiment_log_total": 9621,
        "prior_tries": {"FBQ-033": {"log_rows": 68, "report_variants": 34}, "FBQ-034": {"log_rows": 189, "report_variants": 101}, "FBQ-004": {"log_rows": 24}, "FBQ-040": {"log_rows": 70}},
    }
}

(out_dir / "c5_v3_discovery_results.json").write_text(json.dumps(results, indent=2))

# Print concise summary for stdout logs
for wn in ("T60", "T15", "T120"):
    r = results[wn]
    print(f"=== {wn} === scored={r['scored_tickers']}m/{r['scored_games']}g/{r['scored_dates']}d dropped={r['dropped_tickers_by_reason']}")
    print(f"  OVERALL: {r['overall']}")
    print(f"  C1-min (unit-w): {r['c1_min']['unit_weighted']}")
    print(f"  C1-min (unw):    {r['c1_min']['unweighted']}")
    print(f"  EB info: {r['eb_info']['cell_sides_pnl']}")
    print(f"  CLEARING: cells={r['cells_clearing_60g_12d']}/66, cell_sides={r['cell_sides_clearing_60g_12d']}/132")
    print(f"  TOP_SHRUNK_POS (up to 5):")
    for x in r["top_shrunk_positive_cell_sides"][:5]:
        print(f"    {x['sport']} {x['type']} {x['band']} {x['side'].upper()}: n={x['rows']} g={x['games']} d={x['dates']} mid_err={x['mid_err_pp']}pp pnl={x['pnl_pp']}pp (SE={x['pnl_se']}, t={x['pnl_t']}) shrunk={x['shrunk_pnl_pp']}pp")
    print(f"  TOP_RAW (top 5):")
    for x in r["top_raw_cell_sides"][:5]:
        print(f"    {x['sport']} {x['type']} {x['band']} {x['side'].upper()}: n={x['rows']} g={x['games']} d={x['dates']} mid_err={x['mid_err_pp']}pp pnl={x['pnl_pp']}pp (SE={x['pnl_se']}, t={x['pnl_t']}) shrunk={x['shrunk_pnl_pp']}pp")
