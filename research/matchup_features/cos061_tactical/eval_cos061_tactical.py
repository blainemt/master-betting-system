"""Multi-season expanding walk-forward OOS evaluation for CoS-061 Tracks A & B
(Game-Script/Rotation + Tactical Defender-Matchup Features) across NBA, NHL, NFL.
- Fits strictly PER-MARKET within each sport (avoiding opposite-signed pooling across pts/reb/ast/tpm or rush/rec)
  using L2-regularized logistic (l2=300) and depth-limited LightGBM residual over market-specific recalibrated B1.
- Stats: B=1000 game-clustered bootstrap 95% CIs + BH & Holm across full 21-test family
- Real asks: fbq015_legs.parquet (100% market-aligned across NBA/NHL/NFL) + data/real_kalshi_combos.jsonl
  with EXACT Kalshi taker ceil-fee: ceil(0.07 * P * (1 - P) * 100) / 100 (Decimal ROUND_CEILING).
"""
import gc, json, os
from decimal import Decimal, ROUND_CEILING
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import lightgbm as lgb

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)

def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))

def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))

def brier_vec(p, y):
    return (p - y) ** 2

def ll_vec(p, y):
    p = clip_p(p)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))

def kalshi_ceil_fee_scalar(p):
    d = Decimal(str(round(float(p), 6)))
    return float((Decimal("0.07") * d * (Decimal("1") - d) * Decimal("100")).to_integral_value(rounding=ROUND_CEILING) / Decimal("100"))

def kalshi_ceil_fee_vec(p_arr):
    p_arr = np.asarray(p_arr, dtype=float)
    uniq, inv = np.unique(np.round(p_arr, 6), return_inverse=True)
    fees = np.array([kalshi_ceil_fee_scalar(u) for u in uniq], dtype=float)
    return fees[inv]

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
        "min_child_samples": 150,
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
    return sigmoid(b1_te_logit + raw_te)

def cluster_boot_diff(a, b, clusters, B=1000, seed=42):
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    df_c = pd.DataFrame({"c": clusters, "d": diff})
    grp = df_c.groupby("c")["d"].agg(["sum", "count"])
    sums, cnts = grp["sum"].values, grp["count"].values
    G = len(sums)
    n = int(cnts.sum())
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

def eval_sport_wf_per_market(df, fold_col, test_folds, mkt_col, y_col, cluster_col, model_specs, l2=300.0):
    """Fit separate expanding WF models PER MARKET, then pool OOS predictions for sport-level & market-level stats."""
    d = df.dropna(subset=[mkt_col, y_col]).copy().reset_index(drop=True)
    d["mkt_p"] = clip_p(d[mkt_col].values)
    d["mkt_logit"] = logit(d["mkt_p"].values)
    markets = sorted(d["market"].unique())

    oof = {}
    for name, spec in model_specs.items():
        cols = spec["cols"]
        kind = spec["kind"]
        p_b1_l, p_m_l, y_l, c_l, mkt_l, idx_l, f_l, m_l = [], [], [], [], [], [], [], []
        for mk in markets:
            dm = d[d["market"] == mk]
            for tf in test_folds:
                tr = dm[dm[fold_col] < tf]
                te = dm[dm[fold_col] == tf]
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
                m_l.append(np.full(len(te), str(mk)))

        oof[name] = {
            "idx": np.concatenate(idx_l),
            "p_b1": np.concatenate(p_b1_l),
            "p_m": np.concatenate(p_m_l),
            "y": np.concatenate(y_l),
            "c": np.concatenate(c_l),
            "mkt": np.concatenate(mkt_l),
            "fold": np.concatenate(f_l),
            "market": np.concatenate(m_l),
        }

    summary = {}
    for sl_name, lo_b, hi_b in [("all", 0.0, 1.0), ("band_40_60", 0.40, 0.60), ("band_85_95", 0.85, 0.95)]:
        rows = []
        for name, o in oof.items():
            mask = (o["mkt"] >= lo_b) & (o["mkt"] <= hi_b)
            if mask.sum() < 20:
                rows.append({"model": name, "n_rows": int(mask.sum()), "n_games": 0})
                continue
            p_m, p_b1, y, c, fl = o["p_m"][mask], o["p_b1"][mask], o["y"][mask], o["c"][mask], o["fold"][mask]
            db, db_lo, db_hi, p_db = cluster_boot_diff(brier_vec(p_m, y), brier_vec(p_b1, y), c)
            dll, dll_lo, dll_hi, p_dll = cluster_boot_diff(ll_vec(p_m, y), ll_vec(p_b1, y), c)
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
                "brier_m": round(float(np.mean(brier_vec(p_m, y))), 6),
                "dBrier": db, "dBrier_ci": [db_lo, db_hi], "p_dBrier": p_db,
                "ll_b1": round(float(np.mean(ll_vec(p_b1, y))), 6),
                "ll_m": round(float(np.mean(ll_vec(p_m, y))), 6),
                "dLL": dll, "dLL_ci": [dll_lo, dll_hi], "p_dLL": p_dll,
                "folds": fold_st,
            })
        summary[sl_name] = rows

    # Per-market diagnostic for TrackAB_lin and TrackAB_gbdt
    per_mkt = {}
    for mname in ("TrackA_lin", "TrackB_lin", "TrackAB_lin", "TrackAB_gbdt"):
        o = oof[mname]
        per_mkt[mname] = {}
        for mk in markets:
            mm = o["market"] == mk
            db, lo, hi, pval = cluster_boot_diff(brier_vec(o["p_m"][mm], o["y"][mm]), brier_vec(o["p_b1"][mm], o["y"][mm]), o["c"][mm])
            dll, llo, lhi, lpval = cluster_boot_diff(ll_vec(o["p_m"][mm], o["y"][mm]), ll_vec(o["p_b1"][mm], o["y"][mm]), o["c"][mm])
            per_mkt[mname][mk] = {"n": int(mm.sum()), "dBrier": db, "dBrier_ci": [lo, hi], "p_dBrier": pval, "dLL": dll, "p_dLL": lpval}

    # Direct TrackB_full vs TrackB_main interaction gate
    ix_gate = {}
    if "TrackB_lin" in oof and "TrackB_main_lin" in oof:
        o_full, o_main = oof["TrackB_lin"], oof["TrackB_main_lin"]
        db, lo, hi, pval = cluster_boot_diff(brier_vec(o_full["p_m"], o_full["y"]), brier_vec(o_main["p_m"], o_main["y"]), o_full["c"])
        dll, llo, lhi, lpval = cluster_boot_diff(ll_vec(o_full["p_m"], o_full["y"]), ll_vec(o_main["p_m"], o_main["y"]), o_full["c"])
        ix_gate = {"dBrier": db, "dBrier_ci": [lo, hi], "p_dBrier": pval, "dLL": dll, "dLL_ci": [llo, lhi], "p_dLL": lpval}

    return d, oof, summary, ix_gate, per_mkt

def eval_fbq015_real_asks(legs_df, sport_name, d_eval, oof_dict, model_names=("TrackA_lin", "TrackB_lin", "TrackAB_lin", "TrackAB_gbdt")):
    sub_legs = legs_df[legs_df["sport"] == sport_name][["gid", "pid", "market", "line", "side", "ask", "hit"]].copy()
    sub_legs["gid"] = sub_legs["gid"].astype(str)
    sub_legs["pid"] = sub_legs["pid"].astype(str)
    sub_legs["line"] = sub_legs["line"].astype(float).round(4)
    sub_legs["mkt_norm"] = sub_legs["market"].str.replace("^player_", "", regex=True)

    out = {}
    for mname in model_names:
        if mname not in oof_dict:
            continue
        o = oof_dict[mname]
        pred_df = d_eval.iloc[o["idx"]][["gid", "pid", "market", "line"]].copy()
        pred_df["gid"] = pred_df["gid"].astype(str)
        pred_df["pid"] = pred_df["pid"].astype(str)
        pred_df["line"] = pred_df["line"].astype(float).round(4)
        pred_df["mkt_norm"] = pred_df["market"].str.replace("^player_", "", regex=True)
        pred_df["p_over"] = o["p_m"]
        pred_df["p_b1_over"] = o["p_b1"]
        pred_df = pred_df.drop_duplicates(["gid", "pid", "mkt_norm", "line"])

        j = sub_legs.merge(pred_df[["gid", "pid", "mkt_norm", "line", "p_over", "p_b1_over"]], on=["gid", "pid", "mkt_norm", "line"], how="inner")
        if len(j) == 0:
            out[mname] = {"n_joined": 0}
            continue
        is_over = j["side"].str.lower().isin(["over", "yes"])
        p_side = np.where(is_over, j["p_over"].values, 1.0 - j["p_over"].values)
        p_b1_side = np.where(is_over, j["p_b1_over"].values, 1.0 - j["p_b1_over"].values)
        ask = clip_p(j["ask"].values)
        y = j["hit"].values.astype(float)
        c = j["gid"].values
        fee = kalshi_ceil_fee_vec(ask)
        cost_net = ask + fee
        gross_ret = (y / ask) - 1.0
        net_ret = (y / cost_net) - 1.0
        ev_net = p_side - cost_net

        m_res = {"n_joined": int(len(j)), "n_games": int(j["gid"].nunique())}
        for bname, bmask in [
            ("all_ev_gt0", ev_net > 0.0),
            ("all_ev_ge02", ev_net >= 0.02),
            ("band_40_60_ev_gt0", (ask >= 0.40) & (ask <= 0.60) & (ev_net > 0.0)),
            ("band_85_95_ev_gt0", (ask >= 0.85) & (ask <= 0.95) & (ev_net > 0.0)),
            ("b1_all_ev_gt0", (p_b1_side - cost_net) > 0.0),
        ]:
            if bmask.sum() < 10:
                m_res[bname] = {"n": int(bmask.sum())}
                continue
            m_res[bname] = {
                "n": int(bmask.sum()),
                "n_games": int(len(np.unique(c[bmask]))),
                "hit_rate": round(float(y[bmask].mean()), 4),
                "mean_ask": round(float(ask[bmask].mean()), 4),
                "mean_fee": round(float(fee[bmask].mean()), 4),
                "gross_roi": cluster_boot_mean(gross_ret[bmask], c[bmask]),
                "net_ceil_roi": cluster_boot_mean(net_ret[bmask], c[bmask]),
            }
        out[mname] = m_res
    return out

def eval_live_kalshi_jsonl():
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
                seen[key] = {"sport": sp, "gkey": gkey, "ask": ask, "hit": 1.0 if outcome == "hit" else 0.0}
    dfk = pd.DataFrame(list(seen.values()))
    out = {}
    for bname, lo_b, hi_b in [("all", 0.01, 0.99), ("band_40_60", 0.40, 0.60), ("band_85_95", 0.85, 0.95)]:
        b_out = {}
        for sp in ("NBA", "NHL", "NFL", "ALL"):
            sub = dfk if sp == "ALL" else dfk[dfk["sport"] == sp]
            sub = sub[(sub["ask"] >= lo_b) & (sub["ask"] <= hi_b)]
            if len(sub) == 0:
                b_out[sp] = {"n_legs": 0}
                continue
            y = sub["hit"].values
            ask = clip_p(sub["ask"].values)
            fee = kalshi_ceil_fee_vec(ask)
            c = sub["gkey"].values
            b_out[sp] = {
                "n_legs": int(len(sub)), "n_games": int(sub["gkey"].nunique()),
                "hit_rate": round(float(y.mean()), 4), "mean_ask": round(float(ask.mean()), 4),
                "mean_fee": round(float(fee.mean()), 4),
                "gross_roi": cluster_boot_mean((y / ask) - 1.0, c),
                "net_ceil_roi": cluster_boot_mean((y / (ask + fee)) - 1.0, c),
            }
        out[bname] = b_out
    return out

def main():
    results = {"nba": {}, "nhl": {}, "nfl": {}, "real_asks_fbq015": {}, "real_asks_live_kalshi": {}}
    legs_df = pd.read_parquet(f"{BASE}/research/freebuff_runs/fbq015_legs.parquet", columns=["sport", "gid", "pid", "market", "line", "side", "ask", "hit"])

    # ================= 1. NBA =================
    print("=== 1. NBA Per-Market Expanding WF ===")
    nba_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nba_base.parquet", columns=["gid", "pid", "season", "market", "line", "nv_over", "over"])
    nba_feat = pd.read_parquet(f"{OUT_DIR}/nba_tactical_features.parquet")
    nba_base["gid"] = nba_base["gid"].astype(str); nba_base["pid"] = nba_base["pid"].astype(str)
    nba_feat["gid"] = nba_feat["gid"].astype(str); nba_feat["pid"] = nba_feat["pid"].astype(str)
    ta_nba = sorted([c for c in nba_feat.columns if c.startswith("ta_nba_")])
    tb_nba = sorted([c for c in nba_feat.columns if c.startswith("tb_nba_")])
    tb_nba_main = [c for c in tb_nba if "_ix_" not in c]
    nba_df = nba_base.merge(nba_feat[["gid", "pid"] + ta_nba + tb_nba], on=["gid", "pid"], how="inner")
    nba_specs = {
        "TrackA_lin": {"cols": ta_nba, "kind": "linear"},
        "TrackA_gbdt": {"cols": ta_nba, "kind": "gbdt"},
        "TrackB_main_lin": {"cols": tb_nba_main, "kind": "linear"},
        "TrackB_lin": {"cols": tb_nba, "kind": "linear"},
        "TrackB_gbdt": {"cols": tb_nba, "kind": "gbdt"},
        "TrackAB_lin": {"cols": ta_nba + tb_nba, "kind": "linear"},
        "TrackAB_gbdt": {"cols": ta_nba + tb_nba, "kind": "gbdt"},
    }
    d_nba, oof_nba, sum_nba, ix_nba, pm_nba = eval_sport_wf_per_market(nba_df, "season", ["2024-25", "2025-26"], "nv_over", "over", "gid", nba_specs, l2=300.0)
    results["nba"] = {"n_joined": len(nba_df), "summary": sum_nba, "trackb_ix_vs_main": ix_nba, "per_market": pm_nba}
    results["real_asks_fbq015"]["NBA"] = eval_fbq015_real_asks(legs_df, "NBA", d_nba, oof_nba)
    del nba_base, nba_feat, nba_df, d_nba, oof_nba
    gc.collect()

    # ================= 2. NHL =================
    print("=== 2. NHL Per-Market Expanding WF ===")
    nhl_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet", columns=["gid", "pid", "season", "market", "line", "market_p", "y"])
    nhl_feat = pd.read_parquet(f"{OUT_DIR}/nhl_tactical_features.parquet")
    nhl_base["gid"] = nhl_base["gid"].astype(str); nhl_base["pid"] = nhl_base["pid"].astype(str)
    nhl_feat["gid"] = nhl_feat["gid"].astype(str); nhl_feat["pid"] = nhl_feat["pid"].astype(str)
    ta_nhl = sorted([c for c in nhl_feat.columns if c.startswith("ta_nhl_")])
    tb_nhl = sorted([c for c in nhl_feat.columns if c.startswith("tb_nhl_")])
    tb_nhl_main = [c for c in tb_nhl if "_ix_" not in c]
    nhl_df = nhl_base.merge(nhl_feat[["gid", "pid"] + ta_nhl + tb_nhl], on=["gid", "pid"], how="inner")
    nhl_specs = {
        "TrackA_lin": {"cols": ta_nhl, "kind": "linear"},
        "TrackA_gbdt": {"cols": ta_nhl, "kind": "gbdt"},
        "TrackB_main_lin": {"cols": tb_nhl_main, "kind": "linear"},
        "TrackB_lin": {"cols": tb_nhl, "kind": "linear"},
        "TrackB_gbdt": {"cols": tb_nhl, "kind": "gbdt"},
        "TrackAB_lin": {"cols": ta_nhl + tb_nhl, "kind": "linear"},
        "TrackAB_gbdt": {"cols": ta_nhl + tb_nhl, "kind": "gbdt"},
    }
    d_nhl, oof_nhl, sum_nhl, ix_nhl, pm_nhl = eval_sport_wf_per_market(nhl_df, "season", ["2024-25", "2025-26", "2026-27"], "market_p", "y", "gid", nhl_specs, l2=300.0)
    results["nhl"] = {"n_joined": len(nhl_df), "summary": sum_nhl, "trackb_ix_vs_main": ix_nhl, "per_market": pm_nhl}
    results["real_asks_fbq015"]["NHL"] = eval_fbq015_real_asks(legs_df, "NHL", d_nhl, oof_nhl)
    del nhl_base, nhl_feat, nhl_df, d_nhl, oof_nhl
    gc.collect()

    # ================= 3. NFL =================
    print("=== 3. NFL Per-Market Expanding WF ===")
    nfl_base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet", columns=["gid", "pid", "nfl_season", "market", "line", "market_p", "y"])
    nfl_feat = pd.read_parquet(f"{OUT_DIR}/nfl_tactical_features.parquet")
    nfl_base["gid"] = nfl_base["gid"].astype(str); nfl_base["pid"] = nfl_base["pid"].astype(str)
    nfl_feat["gid"] = nfl_feat["gid"].astype(str); nfl_feat["pid"] = nfl_feat["pid"].astype(str)
    ta_nfl = sorted([c for c in nfl_feat.columns if c.startswith("ta_nfl_")])
    tb_nfl = sorted([c for c in nfl_feat.columns if c.startswith("tb_nfl_")])
    tb_nfl_main = [c for c in tb_nfl if "_ix_" not in c]
    nfl_df = nfl_base.merge(nfl_feat[["gid", "pid"] + ta_nfl + tb_nfl], on=["gid", "pid"], how="inner")
    nfl_specs = {
        "TrackA_lin": {"cols": ta_nfl, "kind": "linear"},
        "TrackA_gbdt": {"cols": ta_nfl, "kind": "gbdt"},
        "TrackB_main_lin": {"cols": tb_nfl_main, "kind": "linear"},
        "TrackB_lin": {"cols": tb_nfl, "kind": "linear"},
        "TrackB_gbdt": {"cols": tb_nfl, "kind": "gbdt"},
        "TrackAB_lin": {"cols": ta_nfl + tb_nfl, "kind": "linear"},
        "TrackAB_gbdt": {"cols": ta_nfl + tb_nfl, "kind": "gbdt"},
    }
    d_nfl, oof_nfl, sum_nfl, ix_nfl, pm_nfl = eval_sport_wf_per_market(nfl_df, "nfl_season", [2024, 2025], "market_p", "y", "gid", nfl_specs, l2=300.0)
    results["nfl"] = {"n_joined": len(nfl_df), "summary": sum_nfl, "trackb_ix_vs_main": ix_nfl, "per_market": pm_nfl}
    results["real_asks_fbq015"]["NFL"] = eval_fbq015_real_asks(legs_df, "NFL", d_nfl, oof_nfl)
    del nfl_base, nfl_feat, nfl_df, d_nfl, oof_nfl, legs_df
    gc.collect()

    # ================= 4. FULL-FAMILY BH + HOLM (21 TESTS) =================
    for sl_name in ("all", "band_40_60", "band_85_95"):
        p_b_list, p_l_list, refs = [], [], []
        for sp in ("nba", "nhl", "nfl"):
            for r in results[sp]["summary"][sl_name]:
                if "p_dBrier" in r:
                    p_b_list.append(r["p_dBrier"])
                    p_l_list.append(r["p_dLL"])
                    refs.append(r)
        bh_b, holm_b = bh_adjust(p_b_list), holm_adjust(p_b_list)
        bh_l, holm_l = bh_adjust(p_l_list), holm_adjust(p_l_list)
        for r, q_b, h_b, q_l, h_l in zip(refs, bh_b, holm_b, bh_l, holm_l):
            r["p_dBrier_bh"] = q_b
            r["p_dBrier_holm"] = h_b
            r["p_dLL_bh"] = q_l
            r["p_dLL_holm"] = h_l

    # ================= 5. LIVE KALSHI ASKS =================
    results["real_asks_live_kalshi"] = eval_live_kalshi_jsonl()

    out_json = os.path.join(OUT_DIR, "results.json")
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved results to {out_json}")

    for sp in ("nba", "nhl", "nfl"):
        print(f"\n--- {sp.upper()} (all OOS rows, per-market WF) ---")
        for r in results[sp]["summary"]["all"]:
            if "dBrier" in r:
                print(f"  {r['model']:16s} n={r['n_rows']:5d} folds={r['folds_passing']}/{r['n_folds']} dBrier={r['dBrier']:+.6f} {r['dBrier_ci']} p_bh={r['p_dBrier_bh']:.4f} p_holm={r['p_dBrier_holm']:.4f} | dLL={r['dLL']:+.6f} p_bh={r['p_dLL_bh']:.4f}")
        print("  TrackB_full vs TrackB_main:", results[sp]["trackb_ix_vs_main"])
        print("  Per-market TrackAB_gbdt:", {k: (v["dBrier"], v["dBrier_ci"], v["p_dBrier"]) for k, v in results[sp]["per_market"]["TrackAB_gbdt"].items()})

    print("\n--- REAL ASKS fbq015 (gross & net ceil-fee ROI) ---")
    for sp in ("NBA", "NHL", "NFL"):
        for m in ("TrackA_lin", "TrackB_lin", "TrackAB_lin", "TrackAB_gbdt"):
            d = results["real_asks_fbq015"][sp].get(m, {})
            ev0 = d.get("all_ev_gt0", {})
            b40 = d.get("band_40_60_ev_gt0", {})
            print(f"  {sp} {m:13s} (joined={d.get('n_joined',0)}) | all_ev>0: n={ev0.get('n',0)} gross={ev0.get('gross_roi',{}).get('mean')} net={ev0.get('net_ceil_roi',{}).get('mean')} [{ev0.get('net_ceil_roi',{}).get('ci_lo')}, {ev0.get('net_ceil_roi',{}).get('ci_hi')}] | 40-60: n={b40.get('n',0)} net={b40.get('net_ceil_roi',{}).get('mean')}")

    print("\n--- LIVE KALSHI ASKS (data/real_kalshi_combos.jsonl) ---")
    for b in ("all", "band_40_60", "band_85_95"):
        r = results["real_asks_live_kalshi"][b]["ALL"]
        print(f"  {b:12s} ALL: n={r.get('n_legs',0)} hit={r.get('hit_rate')} ask={r.get('mean_ask')} fee={r.get('mean_fee')} gross={r.get('gross_roi',{}).get('mean')} net={r.get('net_ceil_roi',{}).get('mean')} [{r.get('net_ceil_roi',{}).get('ci_lo')}, {r.get('net_ceil_roi',{}).get('ci_hi')}]")

if __name__ == "__main__":
    main()
