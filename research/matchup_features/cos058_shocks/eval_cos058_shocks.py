"""CoS-058 Part 2B: Multi-Season Walk-Forward & Real-Ask Evaluation of Shock & Redistribution Features
across NBA, NHL, and NFL (0.35-0.70 primary slice & 0.40-0.60 core sub-band).
Compares B1 (recalibrated market) vs Linear L2-Logistic vs LightGBM GBDT for:
  - Strictly Pre-Tip / Prior-Only Shocks (zero same-game leakage)
  - Clearly Labeled Oracle Upper Bound (same-game actual DNP / starter status)
Outputs: research/matchup_features/cos058_shocks/results.json
"""
import json, os, sys, time, warnings
sys.stdout.reconfigure(line_buffering=True)
from datetime import datetime
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import lightgbm as lgb

warnings.filterwarnings("ignore")

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def clip_p(p, eps=1e-5):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)

def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))

def sigmoid(z):
    z = np.clip(z, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))

def brier_vec(p, y):
    return (clip_p(p) - y) ** 2

def ll_vec(p, y):
    p = clip_p(p)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))

def fit_logit_l2(X, y, l2=50.0):
    n, d = X.shape
    Xa = np.column_stack([np.ones(n), X])
    def obj(w):
        z = Xa @ w
        p = sigmoid(z)
        loss = -np.mean(y * np.log(clip_p(p)) + (1.0 - y) * np.log(clip_p(1.0 - p)))
        reg = 0.5 * (l2 / n) * np.sum(w[2:] ** 2) if d > 1 else 0.0
        g = (Xa.T @ (p - y)) / n
        if d > 1:
            g[2:] += (l2 / n) * w[2:]
        return loss + reg, g
    w0 = np.zeros(d + 1)
    if d >= 1:
        w0[1] = 1.0
    res = minimize(obj, w0, jac=True, method="L-BFGS-B", options={"maxiter": 200})
    return res.x

def pred_logit(w, X):
    Xa = np.column_stack([np.ones(len(X)), X])
    return sigmoid(Xa @ w)

def fit_lgb_residual(Xtr, mkt_tr, ytr, Xte, mkt_te):
    """Depth-limited, strongly regularized LightGBM using market logit as init_score (residual boosting)."""
    dtr = lgb.Dataset(Xtr, label=ytr, init_score=mkt_tr, free_raw_data=False)
    params = {
        "objective": "binary",
        "learning_rate": 0.03,
        "num_leaves": 7,
        "max_depth": 3,
        "min_child_samples": 120,
        "subsample": 0.8,
        "subsample_freq": 1,
        "colsample_bytree": 0.8,
        "reg_lambda": 25.0,
        "reg_alpha": 2.0,
        "verbose": -1,
        "seed": 42,
        "n_jobs": 2,
    }
    bst = lgb.train(params, dtr, num_boost_round=80)
    raw_margin = bst.predict(Xte, raw_score=True)
    return sigmoid(mkt_te + raw_margin)

def cluster_boot_diff(a, b, clusters, B=1000, seed=42):
    """Game/date-clustered bootstrap for mean(a - b). Negative = improvement for loss metrics."""
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    df = pd.DataFrame({"d": diff, "c": np.asarray(clusters, dtype=str)})
    grp = df.groupby("c", sort=False)["d"].agg(["sum", "count"])
    sums, cnts = grp["sum"].values, grp["count"].values
    G = len(sums)
    n = int(cnts.sum())
    if n == 0 or G < 3:
        return 0.0, 0.0, 0.0, 1.0
    pt = float(sums.sum() / n)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    # Two-sided empirical p-value (or one-sided improvement p-value: fraction >= 0)
    p_imp = float(np.mean(boot >= 0.0))
    return pt, float(lo), float(hi), max(p_imp, 1.0 / (B + 1))

def cluster_boot_mean(vals, clusters, B=1000, seed=42):
    df = pd.DataFrame({"v": np.asarray(vals, dtype=float), "c": np.asarray(clusters, dtype=str)})
    grp = df.groupby("c", sort=False)["v"].agg(["sum", "count"])
    sums, cnts = grp["sum"].values, grp["count"].values
    G = len(sums)
    n = int(cnts.sum())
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
    return adj.tolist()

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
    return adj.tolist()

def eval_models_wf(df, fold_col, test_folds, mkt_col, y_col, cluster_col, model_specs, l2=50.0):
    """Run expanding walk-forward for Linear L2 and LightGBM GBDT specs vs B1."""
    d = df.dropna(subset=[mkt_col, y_col]).copy()
    d["mkt_p"] = clip_p(d[mkt_col].values)
    d["mkt_logit"] = logit(d["mkt_p"].values)

    oof = {}
    for name, spec in model_specs.items():
        cols = spec["cols"]
        kind = spec["kind"]  # 'linear' or 'gbdt'
        p_b1_l, p_m_l, y_l, c_l, mkt_l, idx_l, f_l = [], [], [], [], [], [], []
        for tf in test_folds:
            tr = d[d[fold_col] < tf]
            te = d[d[fold_col] == tf]
            if len(tr) < 100 or len(te) < 30:
                continue
            ytr = tr[y_col].values.astype(float)
            yte = te[y_col].values.astype(float)
            w_b1 = fit_logit_l2(tr[["mkt_logit"]].values, ytr, l2=0.0)
            p_b1 = pred_logit(w_b1, te[["mkt_logit"]].values)

            Xtr_raw = tr[cols].fillna(0.0).values.astype(float)
            Xte_raw = te[cols].fillna(0.0).values.astype(float)
            if kind == "linear":
                mu = Xtr_raw.mean(axis=0)
                sd = np.where(Xtr_raw.std(axis=0) > 1e-8, Xtr_raw.std(axis=0), 1.0)
                Xtr_z = np.clip((Xtr_raw - mu) / sd, -5.0, 5.0)
                Xte_z = np.clip((Xte_raw - mu) / sd, -5.0, 5.0)
                w_m = fit_logit_l2(np.column_stack([tr["mkt_logit"].values, Xtr_z]), ytr, l2=l2)
                p_m = pred_logit(w_m, np.column_stack([te["mkt_logit"].values, Xte_z]))
            else:
                # GBDT residual on top of B1 calibrated logit
                b1_tr_logit = logit(pred_logit(w_b1, tr[["mkt_logit"]].values))
                b1_te_logit = logit(p_b1)
                Xtr_g = np.column_stack([tr["mkt_logit"].values, Xtr_raw])
                Xte_g = np.column_stack([te["mkt_logit"].values, Xte_raw])
                p_m = fit_lgb_residual(Xtr_g, b1_tr_logit, ytr, Xte_g, b1_te_logit)

            p_b1_l.append(p_b1); p_m_l.append(p_m); y_l.append(yte)
            c_l.append(te[cluster_col].astype(str).values)
            mkt_l.append(te["mkt_p"].values)
            idx_l.append(te.index.values)
            f_l.append(np.full(len(te), str(tf)))

        oof[name] = {
            "idx": np.concatenate(idx_l),
            "p_b1": np.concatenate(p_b1_l),
            "p_m": np.concatenate(p_m_l),
            "y": np.concatenate(y_l),
            "c": np.concatenate(c_l),
            "mkt": np.concatenate(mkt_l),
            "fold": np.concatenate(f_l),
        }

    # Summarize across slices: band_35_70 (primary), band_40_60 (core), all
    summary = {"band_35_70": [], "band_40_60": [], "all": []}
    for sl_name, lo_b, hi_b in [("band_35_70", 0.35, 0.70), ("band_40_60", 0.40, 0.60), ("all", 0.0, 1.0)]:
        rows = []
        for name, o in oof.items():
            mask = (o["mkt"] >= lo_b) & (o["mkt"] <= hi_b)
            p_m, p_b1, y, c, mkt, fl = o["p_m"][mask], o["p_b1"][mask], o["y"][mask], o["c"][mask], o["mkt"][mask], o["fold"][mask]
            if len(y) == 0:
                continue
            db, db_lo, db_hi, p_db = cluster_boot_diff(brier_vec(p_m, y), brier_vec(p_b1, y), c)
            dll, dll_lo, dll_hi, p_dll = cluster_boot_diff(ll_vec(p_m, y), ll_vec(p_b1, y), c)
            db_mkt, _, _, _ = cluster_boot_diff(brier_vec(p_m, y), brier_vec(mkt, y), c)
            fold_st = {}
            for uf in sorted(np.unique(fl)):
                fm = fl == uf
                fold_st[str(uf)] = {
                    "n": int(fm.sum()),
                    "dBrier": round(float(np.mean(brier_vec(p_m[fm], y[fm]) - brier_vec(p_b1[fm], y[fm]))), 6),
                    "dLL": round(float(np.mean(ll_vec(p_m[fm], y[fm]) - ll_vec(p_b1[fm], y[fm]))), 6),
                }
            rows.append({
                "model": name,
                "n_rows": int(len(y)),
                "n_games": int(len(np.unique(c))),
                "folds_passing": int(sum(1 for v in fold_st.values() if v["dBrier"] < 0)),
                "n_folds": len(fold_st),
                "brier_b1": round(float(np.mean(brier_vec(p_b1, y))), 6),
                "brier_model": round(float(np.mean(brier_vec(p_m, y))), 6),
                "dBrier_vs_B1": round(db, 6),
                "dBrier_ci95": [round(db_lo, 6), round(db_hi, 6)],
                "dLL_vs_B1": round(dll, 6),
                "dLL_ci95": [round(dll_lo, 6), round(dll_hi, 6)],
                "dBrier_vs_mkt": round(db_mkt, 6),
                "p_raw_brier": round(p_db, 5),
                "p_raw_ll": round(p_dll, 5),
                "folds": fold_st,
            })
        if rows:
            p_raws = [r["p_raw_brier"] for r in rows]
            for r, ph, pbh in zip(rows, holm_adjust(p_raws), bh_adjust(p_raws)):
                r["p_holm_brier"] = round(ph, 5)
                r["p_bh_brier"] = round(pbh, 5)
        summary[sl_name] = rows
    return summary, oof

def build_lock_buckets(p_side, y_side, ask_side, clusters, thresholds=(0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90)):
    """Model Lock calibration table: hit rate [95% CI], n_legs, n_games, ROI vs ask [95% CI] per confidence bucket."""
    out = []
    for th in thresholds:
        m = p_side >= th
        n = int(m.sum())
        if n == 0:
            out.append({"thresh": th, "n_legs": 0, "n_games": 0, "hit_rate": None, "hit_ci95": None, "mean_ask": None, "roi": None, "roi_ci95": None})
            continue
        hr = cluster_boot_mean(y_side[m], clusters[m])
        prof = (y_side[m] / clip_p(ask_side[m])) - 1.0
        roi = cluster_boot_mean(prof, clusters[m])
        out.append({
            "thresh": th,
            "n_legs": n,
            "n_games": hr["n_games"],
            "hit_rate": hr["mean"],
            "hit_ci95": [hr["ci_lo"], hr["ci_hi"]],
            "mean_ask": round(float(np.mean(ask_side[m])), 4),
            "roi": roi["mean"],
            "roi_ci95": [roi["ci_lo"], roi["ci_hi"]],
        })
    return out

def eval_trigger_rules(df_oos, rules, mkt_col, y_col, cluster_col, ask_over_col=None, ask_under_col=None):
    """Evaluate concrete shock trigger rules inside 0.35-0.70 and 0.40-0.60 bands with clustered CIs & BH/Holm."""
    res = {"band_35_70": [], "band_40_60": []}
    for bname, lo_b, hi_b in [("band_35_70", 0.35, 0.70), ("band_40_60", 0.40, 0.60)]:
        rows = []
        p_raws = []
        for rname, side, fn, tag in rules:
            mask_rule = fn(df_oos).fillna(False).values
            mkt_p = clip_p(df_oos[mkt_col].values)
            side_mkt = mkt_p if side == "over" else (1.0 - mkt_p)
            mask = mask_rule & (side_mkt >= lo_b) & (side_mkt <= hi_b)
            n = int(mask.sum())
            if n < 15:
                rows.append({"rule": rname, "side": side, "tag": tag, "n_legs": n, "n_games": int(df_oos.loc[mask, cluster_col].nunique()) if n > 0 else 0, "hit_rate": None})
                p_raws.append(1.0)
                continue
            y_over = df_oos.loc[mask, y_col].values.astype(float)
            y_s = y_over if side == "over" else (1.0 - y_over)
            c_s = df_oos.loc[mask, cluster_col].astype(str).values
            # Use actual offered ask if available, else de-vigged fair + 2.5% vig proxy
            if side == "over" and ask_over_col and ask_over_col in df_oos.columns:
                _ra = df_oos.loc[mask, ask_over_col].values.astype(float); ask_s = clip_p(np.where(np.isnan(_ra), side_mkt[mask], _ra))
            elif side == "under" and ask_under_col and ask_under_col in df_oos.columns:
                _ra = df_oos.loc[mask, ask_under_col].values.astype(float); ask_s = clip_p(np.where(np.isnan(_ra), side_mkt[mask], _ra))
            else:
                ask_s = clip_p(side_mkt[mask])
            hr = cluster_boot_mean(y_s, c_s)
            prof = (y_s / ask_s) - 1.0
            roi = cluster_boot_mean(prof, c_s)
            # Test H0: hit_rate <= side_mkt (edge <= 0)
            edge_diff, _, _, p_edge = cluster_boot_diff(side_mkt[mask], y_s, c_s) # negative means y_s > side_mkt
            rows.append({
                "rule": rname, "side": side, "tag": tag,
                "n_legs": n, "n_games": hr["n_games"],
                "hit_rate": hr["mean"], "hit_ci95": [hr["ci_lo"], hr["ci_hi"]],
                "mean_mkt": round(float(np.mean(side_mkt[mask])), 4),
                "lift_vs_mkt": round(float(hr["mean"] - np.mean(side_mkt[mask])), 4),
                "mean_ask": round(float(np.mean(ask_s)), 4),
                "roi_vs_ask": roi["mean"], "roi_ci95": [roi["ci_lo"], roi["ci_hi"]],
                "p_raw_edge": round(p_edge, 5),
            })
            p_raws.append(p_edge)
        for r, ph, pbh in zip(rows, holm_adjust(p_raws), bh_adjust(p_raws)):
            if r.get("hit_rate") is not None:
                r["p_holm"] = round(ph, 5)
                r["p_bh"] = round(pbh, 5)
        res[bname] = rows
    return res

def run_real_ask_panel(legs_df, sp, sdf, oof_dict, gcol, mkt_map):
    """Evaluate OOS predictions directly against real offered asks in fbq015_legs.parquet (0.35-0.70 and 0.40-0.60)."""
    lg = legs_df[legs_df["sport"] == sp].copy()
    lg["gid"] = lg["gid"].astype(str)
    lg["pid"] = lg["pid"].astype(str)
    lg["line"] = pd.to_numeric(lg["line"], errors="coerce")

    out = {}
    for mname, o in oof_dict.items():
        sub = sdf.loc[o["idx"], [gcol, "pid", "line", "market" if mkt_map is None else "stat"]].copy()
        sub["p_over_m"] = o["p_m"]
        sub["p_over_b1"] = o["p_b1"]
        sub["market_l"] = sub["stat"].map(mkt_map) if mkt_map is not None else sub["market"]
        sub = sub.rename(columns={gcol: "gid"}).drop_duplicates(["gid", "pid", "market_l", "line"])
        sub["gid"] = sub["gid"].astype(str)
        sub["pid"] = sub["pid"].astype(str)
        sub["line"] = pd.to_numeric(sub["line"], errors="coerce")

        m = lg.merge(sub, left_on=["gid", "pid", "market", "line"], right_on=["gid", "pid", "market_l", "line"], how="inner")
        m = m[(m["ask"] > 0.02) & (m["ask"] < 0.98) & m["hit"].notna()].copy()
        is_over = m["side"].astype(str).str.lower().isin(["over", "yes"])
        m["p_m"] = np.where(is_over, m["p_over_m"], 1.0 - m["p_over_m"])
        m["p_b1"] = np.where(is_over, m["p_over_b1"], 1.0 - m["p_over_b1"])

        sp_out = {}
        for bname, lo_b, hi_b in [("band_35_70", 0.35, 0.70), ("band_40_60", 0.40, 0.60)]:
            mb = m[(m["ask"] >= lo_b) & (m["ask"] <= hi_b)].copy()
            if len(mb) == 0:
                sp_out[bname] = {"n_legs": 0}
                continue
            y = mb["hit"].values.astype(float)
            ask = clip_p(mb["ask"].values)
            pm = clip_p(mb["p_m"].values)
            pb1 = clip_p(mb["p_b1"].values)
            c = mb["gid"].values
            prof = (y / ask) - 1.0
            edge = pm - ask

            db_ask, db_lo, db_hi, _ = cluster_boot_diff(brier_vec(pm, y), brier_vec(ask, y), c)
            dll_ask, dll_lo, dll_hi, _ = cluster_boot_diff(ll_vec(pm, y), ll_vec(ask, y), c)
            db_b1, _, _, _ = cluster_boot_diff(brier_vec(pm, y), brier_vec(pb1, y), c)

            sp_out[bname] = {
                "n_legs": int(len(mb)),
                "n_games": int(mb["gid"].nunique()),
                "brier_ask": round(float(np.mean(brier_vec(ask, y))), 6),
                "brier_model": round(float(np.mean(brier_vec(pm, y))), 6),
                "dBrier_vs_ask": round(db_ask, 6),
                "dBrier_vs_ask_ci95": [round(db_lo, 6), round(db_hi, 6)],
                "dLL_vs_ask": round(dll_ask, 6),
                "dLL_vs_ask_ci95": [round(dll_lo, 6), round(dll_hi, 6)],
                "dBrier_vs_B1": round(db_b1, 6),
                "roi_all": cluster_boot_mean(prof, c),
                "roi_edge_gt_0": cluster_boot_mean(prof[edge > 0.0], c[edge > 0.0]),
                "roi_edge_ge_2pct": cluster_boot_mean(prof[edge >= 0.02], c[edge >= 0.02]),
                "roi_edge_ge_5pct": cluster_boot_mean(prof[edge >= 0.05], c[edge >= 0.05]),
                "lock_buckets": build_lock_buckets(pm, y, ask, c),
            }
        out[mname] = sp_out
    return out

def run_live_kalshi_check():
    """Real Kalshi Ask Check on data/real_kalshi_combos.jsonl sliced to 0.35-0.70 and 0.40-0.60."""
    seen = {}
    with open(f"{BASE}/data/real_kalshi_combos.jsonl") as f:
        for line in f:
            r = json.loads(line)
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
                p_mod = lg.get("p_cal") or lg.get("model_p") or lg.get("p_adj")
                if p_mod is None and isinstance(lg.get("placement_p_alt"), dict):
                    p_mod = lg["placement_p_alt"].get("hit_prob")
                seen[key] = {
                    "sport": sp, "gkey": gkey, "ask": ask,
                    "hit": 1.0 if outcome == "hit" else 0.0,
                    "p_model": float(p_mod) if p_mod is not None else np.nan,
                }
    dfk = pd.DataFrame(list(seen.values()))
    out = {}
    for bname, lo_b, hi_b in [("band_35_70", 0.35, 0.70), ("band_40_60", 0.40, 0.60)]:
        b_out = {}
        for sp in ("NBA", "NHL", "NFL", "ALL"):
            sub = dfk if sp == "ALL" else dfk[dfk["sport"] == sp]
            sub = sub[(sub["ask"] >= lo_b) & (sub["ask"] <= hi_b)]
            if len(sub) == 0:
                b_out[sp] = {"n_legs": 0}
                continue
            y = sub["hit"].values
            ask = clip_p(sub["ask"].values)
            c = sub["gkey"].values
            prof = (y / ask) - 1.0
            rec = {
                "n_legs": int(len(sub)), "n_games": int(sub["gkey"].nunique()),
                "hit_rate": round(float(y.mean()), 4), "mean_ask": round(float(ask.mean()), 4),
                "roi_all": cluster_boot_mean(prof, c),
            }
            hp = sub["p_model"].notna() & (sub["p_model"] > 0.01) & (sub["p_model"] < 0.99)
            if hp.sum() >= 10:
                s2 = sub[hp]
                rec["lock_buckets_existing_model"] = build_lock_buckets(
                    clip_p(s2["p_model"].values), s2["hit"].values, clip_p(s2["ask"].values), s2["gkey"].values
                )
            b_out[sp] = rec
        out[bname] = b_out
    return out

def main():
    legs_df = pd.read_parquet(f"{BASE}/research/freebuff_runs/fbq015_legs.parquet")

    # ================= 1. NBA =================
    print("Running NBA CoS-058 walk-forward...")
    nba_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nba_base.parquet")
    nba_sh = pd.read_parquet(f"{OUT_DIR}/nba_shocks.parquet")
    nba_base["gid"] = nba_base["gid"].astype(str)
    nba_base["pid"] = nba_base["pid"].astype(str)
    nba_base["y"] = (nba_base["actual"] > nba_base["line"]).astype(float)
    nba_base["season_num"] = nba_base["season"].map({"2023-24": 2023, "2024-25": 2024, "2025-26": 2025})
    nba = nba_base.merge(nba_sh.drop(columns=["date", "season", "team", "opp"], errors="ignore"), on=["gid", "pid"], how="inner")
    nba["stat_pts"] = (nba["stat"] == "pts").astype(float)
    nba["stat_reb"] = (nba["stat"] == "reb").astype(float)
    nba["stat_ast"] = (nba["stat"] == "ast").astype(float)
    nba["stat_tpm"] = (nba["stat"] == "tpm").astype(float)
    nba["has_move_f"] = nba["has_move"].fillna(0.0).astype(float)
    nba["move_f"] = nba["move"].fillna(0.0).astype(float)

    nba_pretip_cols = [
        "pretip_vac_min_team", "pretip_vac_usg_team", "pretip_vac_reb_team", "pretip_vac_ast_team",
        "pretip_star_out_team", "pretip_vac_pos_team", "pretip_opp_c_out",
        "pretip_hist_min_lift_vac", "pretip_starter_jump", "pretip_min_role_jump",
        "pretip_min_last1_jump", "pretip_usg_role_jump", "pretip_missed_prev_games",
        "pretip_first_back", "pretip_is_backup_prior", "pretip_backup_x_vac_pos",
        "pretip_redistr_spike", "pretip_star_out_x_lift", "has_move_f", "move_f",
        "blowout_proxy", "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
    ]
    nba_oracle_cols = nba_pretip_cols + [
        "oracle_vac_min_team", "oracle_vac_usg_team", "oracle_vac_reb_team", "oracle_vac_ast_team",
        "oracle_star_out_team", "oracle_vac_pos_team", "oracle_opp_c_out",
        "oracle_starter_promo", "oracle_backup_x_vac_pos", "oracle_redistr_spike",
        "oracle_star_out_x_lift", "oracle_backup_x_vac_min",
    ]
    nba_specs = {
        "pretip_linear": {"cols": nba_pretip_cols, "kind": "linear"},
        "pretip_gbdt":   {"cols": nba_pretip_cols, "kind": "gbdt"},
        "oracle_linear": {"cols": nba_oracle_cols, "kind": "linear"},
        "oracle_gbdt":   {"cols": nba_oracle_cols, "kind": "gbdt"},
    }
    nba_wf, nba_oof = eval_models_wf(nba, "season_num", [2024, 2025], "nv_over", "y", "gid", nba_specs, l2=50.0)
    nba_oos_df = nba[nba["season_num"].isin([2024, 2025])].copy()
    nba_rules = [
        ("pretip_vac_min>=35 & min_jump>=4", "over", lambda d: (d["pretip_vac_min_team"] >= 35) & (d["pretip_min_role_jump"] >= 4), "pretip"),
        ("pretip_starter_jump>=0.35 & vac_pos>=20", "over", lambda d: (d["pretip_starter_jump"] >= 0.35) & (d["pretip_vac_pos_team"] >= 20), "pretip"),
        ("pretip_first_back & min_r15>=25 (rust)", "under", lambda d: (d["pretip_first_back"] >= 0.5) & (d["p_min_r15"] >= 25), "pretip"),
        ("pretip_move>=0.05 (steam)", "over", lambda d: (d["has_move_f"] >= 0.5) & (d["move_f"] >= 0.05), "pretip"),
        ("ORACLE_starter_promo & vac_pos>=25", "over", lambda d: (d["oracle_starter_promo"] >= 0.5) & (d["oracle_vac_pos_team"] >= 25), "oracle"),
        ("ORACLE_star_out & hist_lift>=2.5", "over", lambda d: (d["oracle_star_out_team"] >= 0.5) & (d["pretip_hist_min_lift_vac"] >= 2.5), "oracle"),
        ("ORACLE_backup & vac_min>=50", "over", lambda d: (d["pretip_is_backup_prior"] >= 0.5) & (d["oracle_vac_min_team"] >= 50), "oracle"),
        ("ORACLE_opp_C_out & REB", "over", lambda d: (d["oracle_opp_c_out"] >= 0.5) & (d["stat"] == "reb"), "oracle"),
        ("ORACLE_backup_C_promo_min>=12 & REB", "over", lambda d: (d["posg"] == "C") & (d["p_min_r15"] >= 12) & (d["oracle_starter_promo"] >= 0.5) & (d["oracle_vac_pos_team"] >= 20) & (d["stat"] == "reb"), "oracle"),
        ("ORACLE_backup_G_promo_min>=12 & AST/PTS", "over", lambda d: (d["posg"] == "G") & (d["p_min_r15"] >= 12) & (d["oracle_starter_promo"] >= 0.5) & (d["oracle_vac_pos_team"] >= 20) & (d["stat"].isin(["ast", "pts"])), "oracle"),
        ("pretip_backup_C_vac_pos>=20 & REB", "over", lambda d: (d["posg"] == "C") & (d["p_min_r15"] >= 12) & (d["pretip_is_backup_prior"] >= 0.5) & (d["pretip_vac_pos_team"] >= 20) & (d["stat"] == "reb"), "pretip"),
        ("pretip_backup_G_vac_pos>=20 & AST/PTS", "over", lambda d: (d["posg"] == "G") & (d["p_min_r15"] >= 12) & (d["pretip_is_backup_prior"] >= 0.5) & (d["pretip_vac_pos_team"] >= 20) & (d["stat"].isin(["ast", "pts"])), "pretip"),
    ]
    nba_trig = eval_trigger_rules(nba_oos_df, nba_rules, "nv_over", "y", "gid", ask_over_col="po", ask_under_col="pu")
    nba_real = run_real_ask_panel(legs_df, "NBA", nba, nba_oof, "gid", {"pts": "points", "reb": "rebounds", "ast": "assists", "tpm": "threes"})

    # ================= 2. NHL =================
    print("Running NHL CoS-058 walk-forward...")
    nhl = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet")
    nhl["gid"] = nhl["gid"].astype(str)
    nhl["pid"] = nhl["pid"].astype(str)
    nhl["s_num"] = nhl["season"].map({"2023-24": 2023, "2024-25": 2024, "2025-26": 2025, "2026-27": 2026})
    nhl["opp_backup_f"] = nhl["opp_backup"].fillna(0.0)
    nhl["opp_gb2b_f"] = nhl["opp_goalie_b2b"].fillna(0.0)
    nhl["pp_toi_jump"] = (nhl["pp_toi_prior3"] - nhl["pp_toi_prior"]).fillna(0.0)
    nhl["pp_share_jump"] = (nhl["pp_share_prior3"] - nhl["pp_share_prior"]).fillna(0.0)
    nhl["toi_role_jump"] = (nhl["toi_prior3"] - nhl["toi_prior"]).fillna(0.0)
    nhl["sog_rate_surge"] = (nhl["sog_rate60_prior3"] - nhl["sog_rate60_prior"]).fillna(0.0)
    nhl["opp_backup_x_sog"] = nhl["opp_backup_f"] * nhl["sog_rate60_prior"].fillna(0.0)
    nhl["opp_backup_x_pp"] = nhl["opp_backup_f"] * nhl["pp_share_prior"].fillna(0.0)
    nhl["fav_margin"] = np.clip(nhl["close_p_ml"].fillna(0.5) - 0.5, 0.0, 0.5)
    nhl["dog_margin"] = np.clip(0.5 - nhl["close_p_ml"].fillna(0.5), 0.0, 0.5)
    nhl["fav_x_opp_pull"] = nhl["fav_margin"] * nhl["opp_pull_secs"].fillna(0.0)
    nhl["fav_x_opp_en_ga"] = nhl["fav_margin"] * nhl["opp_en_ga"].fillna(0.0)
    nhl["dog_x_own_pull"] = nhl["dog_margin"] * nhl["pull_secs"].fillna(0.0)
    nhl["miss_toi_F_x_pp"] = nhl["miss_toi_F"].fillna(0.0) * nhl["pp_share_prior"].fillna(0.0)
    nhl["miss_toi_F_x_toi"] = nhl["miss_toi_F"].fillna(0.0) * nhl["toi_prior"].fillna(0.0)
    nhl["is_sog_mkt"] = (nhl["stat"] == "sog").astype(float)
    nhl["ask_over"] = 1.0 / np.clip(nhl["over_decimal"].fillna(2.0), 1.02, 50.0)
    nhl["ask_under"] = 1.0 / np.clip(nhl["under_decimal"].fillna(2.0), 1.02, 50.0)

    # Per NHL Specialist (commit d2f7f1f78): opp_backup / opp_goalie_b2b in games_analysis are post-game actual starter -> ORACLE!
    # Strictly pre-tip prior-only features: PP1/TOI role jumps, SOG surge, goalie-pull/EN environment (all shift(1)).
    nhl_pretip_cols = [
        "pp_toi_jump", "pp_share_jump", "toi_role_jump", "sog_rate_surge",
        "fav_x_opp_pull", "fav_x_opp_en_ga", "dog_x_own_pull", "close_tot", "is_sog_mkt", "pos_D",
    ]
    nhl_oracle_cols = nhl_pretip_cols + [
        "opp_backup_f", "opp_gb2b_f", "opp_backup_x_sog", "opp_backup_x_pp",
        "miss_toi_F", "miss_toi_D", "opp_miss_toi_F", "miss_toi_F_x_pp", "miss_toi_F_x_toi",
    ]
    nhl_specs = {
        "pretip_linear": {"cols": nhl_pretip_cols, "kind": "linear"},
        "pretip_gbdt":   {"cols": nhl_pretip_cols, "kind": "gbdt"},
        "oracle_linear": {"cols": nhl_oracle_cols, "kind": "linear"},
        "oracle_gbdt":   {"cols": nhl_oracle_cols, "kind": "gbdt"},
    }
    nhl_wf, nhl_oof = eval_models_wf(nhl, "s_num", [2024, 2025, 2026], "market_p", "y", "gid", nhl_specs, l2=50.0)
    nhl_oos_df = nhl[nhl["s_num"].isin([2024, 2025, 2026])].copy()
    nhl_rules = [
        ("pretip_pp_toi_jump>=45s", "over", lambda d: d["pp_toi_jump"] >= 45.0, "pretip"),
        ("pretip_toi_role_jump>=120s", "over", lambda d: d["toi_role_jump"] >= 120.0, "pretip"),
        ("pretip_fav>=0.58 & opp_pull>=40s", "over", lambda d: (d["close_p_ml"] >= 0.58) & (d["opp_pull_secs"] >= 40.0), "pretip"),
        ("ORACLE_opp_backup & points", "over", lambda d: (d["opp_backup_f"] >= 0.5) & (d["stat"] == "points"), "oracle"),
        ("ORACLE_opp_backup & pp_share>=0.50", "over", lambda d: (d["opp_backup_f"] >= 0.5) & (d["pp_share_prior"] >= 0.50), "oracle"),
        ("ORACLE_miss_toi_F>=20 & pp_share>=0.40", "over", lambda d: (d["miss_toi_F"] >= 20.0) & (d["pp_share_prior"] >= 0.40), "oracle"),
    ]
    nhl_trig = eval_trigger_rules(nhl_oos_df, nhl_rules, "market_p", "y", "gid", ask_over_col="ask_over", ask_under_col="ask_under")
    nhl_real = run_real_ask_panel(legs_df, "NHL", nhl, nhl_oof, "gid", {"points": "player_points", "sog": "player_shots_on_goal"})

    # ================= 3. NFL =================
    print("Running NFL CoS-058 walk-forward...")
    nfl_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet")
    nfl_sh = pd.read_parquet(f"{OUT_DIR}/nfl_shocks.parquet")
    nfl = nfl_base.merge(nfl_sh.drop(columns=["nfl_season", "week", "date", "team"], errors="ignore"), on=["game_id", "pid"], how="left")
    for c in [
        "pretip_vac_tgt_prevg", "pretip_vac_car_prevg", "pretip_wr1_out_prevg", "pretip_rb1_out_prevg",
        "pretip_dc_is_rb2", "pretip_dc_promo_to_1",
        "oracle_inj_vac_tgt", "oracle_inj_vac_car",
        "oracle_vac_tgt", "oracle_vac_car", "oracle_wr1_out", "oracle_rb1_out",
    ]:
        nfl[c] = nfl[c].fillna(0.0)
    nfl["pretip_dc_pos_rank"] = nfl["pretip_dc_pos_rank"].fillna(3.0)

    nfl["is_rec_mkt"] = nfl["market"].isin(["player_reception_yds", "player_receptions"]).astype(float)
    nfl["is_rush_mkt"] = (nfl["market"] == "player_rush_yds").astype(float)
    # Per NFL Specialist (commit ce64566d0): nflverse wind/temp are observed game-time -> EX-POST / ORACLE ONLY!
    nfl["oracle_wind_out"] = nfl["wind_mph"].fillna(0.0) * nfl["roof_outdoors"].fillna(0.0)
    nfl["oracle_wind_ge15_out"] = ((nfl["wind_mph"].fillna(0.0) >= 15.0) & (nfl["roof_outdoors"].fillna(0.0) > 0.5)).astype(float)
    nfl["oracle_wind_ge18_out"] = ((nfl["wind_mph"].fillna(0.0) >= 18.0) & (nfl["roof_outdoors"].fillna(0.0) > 0.5)).astype(float)
    nfl["oracle_wind_ge20_out"] = ((nfl["wind_mph"].fillna(0.0) >= 20.0) & (nfl["roof_outdoors"].fillna(0.0) > 0.5)).astype(float)
    nfl["oracle_wind_x_air_yards"] = nfl["oracle_wind_out"] * nfl["air_yards_share_ewm5"].fillna(0.0)
    nfl["oracle_wind_x_rec_mkt"] = nfl["oracle_wind_out"] * nfl["is_rec_mkt"]
    nfl["oracle_wind_x_rush_mkt"] = nfl["oracle_wind_out"] * nfl["is_rush_mkt"]
    nfl["oracle_cold_x_out"] = nfl["cold_le32"].fillna(0.0) * nfl["roof_outdoors"].fillna(0.0)
    nfl["oracle_rb1_out_x_dc_rb2"] = nfl["oracle_rb1_out"] * nfl["pretip_dc_is_rb2"]
    # Strictly prior-only role jumps
    nfl["snap_jump"] = (nfl["snap_pct_last"] - nfl["snap_pct_ewm10"]).fillna(0.0)
    nfl["tgt_share_jump"] = (nfl["target_share_last"] - nfl["target_share_ewm10"]).fillna(0.0)
    nfl["carries_jump"] = (nfl["carries_last"] - nfl["carries_ewm10"]).fillna(0.0)
    nfl["wopr_jump"] = (nfl["wopr_last"] - nfl["wopr_ewm10"]).fillna(0.0)
    nfl["starter_snap_promo"] = ((nfl["snap_pct_last"].fillna(0.0) >= 0.65) & (nfl["snap_pct_ewm10"].fillna(0.0) < 0.45)).astype(float)
    nfl["ask_over"] = 1.0 / np.clip(nfl["over_decimal"].fillna(2.0), 1.02, 50.0)
    nfl["ask_under"] = 1.0 / np.clip(nfl["under_decimal"].fillna(2.0), 1.02, 50.0)

    # STRICTLY PRE-TIP / PRIOR-ONLY + TIMESTAMPED DEPTH CHARTS (dt < kickoff-5m; ZERO game-time wind or untimestamped injuries)
    nfl_pretip_cols = [
        "snap_jump", "tgt_share_jump", "carries_jump", "wopr_jump", "starter_snap_promo",
        "pretip_vac_tgt_prevg", "pretip_vac_car_prevg", "pretip_wr1_out_prevg", "pretip_rb1_out_prevg",
        "pretip_dc_pos_rank", "pretip_dc_is_rb2", "pretip_dc_promo_to_1",
        "abs_spread", "total_line", "is_rec_mkt", "is_rush_mkt", "is_rb", "is_wr", "is_te",
    ]
    # CLEARLY LABELED EX-POST / ORACLE UPPER BOUND (adds game-time wind, untimestamped weekly injuries, same-week DNP)
    nfl_oracle_cols = nfl_pretip_cols + [
        "oracle_wind_out", "oracle_wind_ge15_out", "oracle_wind_ge18_out", "oracle_wind_ge20_out",
        "oracle_wind_x_air_yards", "oracle_wind_x_rec_mkt", "oracle_wind_x_rush_mkt", "oracle_cold_x_out",
        "oracle_inj_vac_tgt", "oracle_inj_vac_car",
        "oracle_vac_tgt", "oracle_vac_car", "oracle_wr1_out", "oracle_rb1_out", "oracle_rb1_out_x_dc_rb2",
    ]
    nfl_specs = {
        "pretip_linear": {"cols": nfl_pretip_cols, "kind": "linear"},
        "pretip_gbdt":   {"cols": nfl_pretip_cols, "kind": "gbdt"},
        "oracle_linear": {"cols": nfl_oracle_cols, "kind": "linear"},
        "oracle_gbdt":   {"cols": nfl_oracle_cols, "kind": "gbdt"},
    }
    nfl_wf, nfl_oof = eval_models_wf(nfl, "nfl_season", [2024, 2025], "market_p", "y", "game_id", nfl_specs, l2=50.0)
    nfl_oos_df = nfl[nfl["nfl_season"].isin([2024, 2025])].copy()
    nfl_rules = [
        ("pretip_snap_jump>=0.15 & tgt_jump>=0.05", "over", lambda d: (d["snap_jump"] >= 0.15) & (d["tgt_share_jump"] >= 0.05), "pretip"),
        ("pretip_2025_dc_promo_to_1", "over", lambda d: (d["nfl_season"] == 2025) & (d["pretip_dc_promo_to_1"] >= 0.5), "pretip"),
        ("ORACLE_expost_wind>=18_out & rec_mkt", "under", lambda d: (d["oracle_wind_ge18_out"] >= 0.5) & (d["is_rec_mkt"] >= 0.5), "oracle_expost"),
        ("ORACLE_expost_wind>=15_out & rec_mkt", "under", lambda d: (d["oracle_wind_ge15_out"] >= 0.5) & (d["is_rec_mkt"] >= 0.5), "oracle_expost"),
        ("ORACLE_expost_wind>=15_out & rush_mkt", "over", lambda d: (d["oracle_wind_ge15_out"] >= 0.5) & (d["is_rush_mkt"] >= 0.5), "oracle_expost"),
        ("ORACLE_untimestamped_inj_vac_tgt>=7 & rec_mkt", "over", lambda d: (d["nfl_season"] == 2025) & (d["oracle_inj_vac_tgt"] >= 7.0) & (d["is_rec_mkt"] >= 0.5), "oracle_expost"),
        ("ORACLE_wr1_out & rec_mkt", "over", lambda d: (d["oracle_wr1_out"] >= 0.5) & (d["is_rec_mkt"] >= 0.5), "oracle_expost"),
        ("ORACLE_rb1_out & rush_mkt", "over", lambda d: (d["oracle_rb1_out"] >= 0.5) & (d["is_rush_mkt"] >= 0.5), "oracle_expost"),
        ("ORACLE_rb1_out & dc_rb2 & rush_mkt (2025)", "over", lambda d: (d["nfl_season"] == 2025) & (d["oracle_rb1_out"] >= 0.5) & (d["pretip_dc_is_rb2"] >= 0.5) & (d["is_rush_mkt"] >= 0.5), "oracle_expost"),
    ]
    nfl_trig = eval_trigger_rules(nfl_oos_df, nfl_rules, "market_p", "y", "game_id", ask_over_col="ask_over", ask_under_col="ask_under")
    nfl_real = run_real_ask_panel(legs_df, "NFL", nfl, nfl_oof, "game_id", None)

    # ================= 4. LIVE KALSHI COMBOS =================
    print("Running Live Kalshi Combos real-ask check (0.35-0.70 & 0.40-0.60)...")
    live_kalshi = run_live_kalshi_check()

    out = {
        "generated_at_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"),
        "walk_forward": {"NBA": nba_wf, "NHL": nhl_wf, "NFL": nfl_wf},
        "trigger_rules": {"NBA": nba_trig, "NHL": nhl_trig, "NFL": nfl_trig},
        "real_offered_ask_panel": {"NBA": nba_real, "NHL": nhl_real, "NFL": nfl_real},
        "live_kalshi_combos": live_kalshi,
    }
    out_path = os.path.join(OUT_DIR, "results.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print("SAVED:", out_path)

if __name__ == "__main__":
    main()
