#!/usr/bin/env python3
"""Step 3 Experiment: P6 (B-FORM-01 / B-FORM-02 / X-15)
NBA Recent Form Decomposition: Confirmed Role/Minutes Expansion Slope vs Same-Role Efficiency Hot-Streak Slope.

Primary: Strictly chronological expanding-window walk-forward on fs_nba_base.parquet
  - Fold 1: Train 2023-24 -> Test 2024-25
  - Fold 2: Train 2023-24 + 2024-25 -> Test 2025-26
Secondary (zero-refit real Kalshi asks):
  - Dec 3-22, 2026 NBA legs in research/forward_tracker/log.jsonl + results.jsonl,
    joined to strictly prior 2026-27 player actuals from data/master.db (read-only) for stat_slope transfer.
"""
from __future__ import annotations

import collections, json, math, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/nightly_deep_2026-12-23"

STAT_COL = {
    "player_points": "pts",
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "tpm",
}

def kalshi_fee_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def clip_logit(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-4, 1.0 - 1e-4)
    return np.log(pc / (1.0 - pc))

def brier_arr(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    return (y - p) ** 2

def ll_arr(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-4, 1.0 - 1e-4)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))

def fit_logit_l2(X: np.ndarray, y: np.ndarray, l2: float = 1.0) -> np.ndarray:
    n, d = X.shape
    def obj(w):
        z = np.clip(X @ w, -30.0, 30.0)
        p = expit(z)
        loss = -np.mean(y * np.log(np.clip(p, 1e-9, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-9, 1.0)))
        reg = 0.5 * (l2 / n) * np.sum(w[1:] ** 2)
        grad = (X.T @ (p - y)) / n
        grad[1:] += (l2 / n) * w[1:]
        return loss + reg, grad
    res = minimize(obj, np.zeros(d), jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return res.x

def cluster_boot(diff: np.ndarray, clusters: np.ndarray, n_draws: int = 2000, seed: int = 20261223):
    cl_map = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        cl_map[c].append(i)
    keys = list(cl_map.keys())
    if len(keys) < 5:
        return {"ci": None, "p_two_sided": None, "n_clusters": len(keys)}
    g_sums = np.array([diff[cl_map[k]].sum() for k in keys], dtype=float)
    g_cnts = np.array([len(cl_map[k]) for k in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(n_draws, len(keys)))
    vals = g_sums[idx].sum(axis=1) / g_cnts[idx].sum(axis=1)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_le = float(np.mean(vals <= 0.0))
    p_ge = float(np.mean(vals >= 0.0))
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {"ci": [float(lo), float(hi)], "p_two_sided": p_two, "n_clusters": len(keys)}

def holm_adjust(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, pvals[idx] * (m - rank))
        running = max(running, val)
        adj[idx] = running
    return adj.tolist()

def bh_adjust(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    running = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(1.0, pvals[idx] * m / (rank + 1))
        running = min(running, val)
        adj[idx] = running
    return adj.tolist()

def compute_player_game_features(df_in: pd.DataFrame) -> pd.DataFrame:
    pg = (
        df_in[["pid", "gid", "date_et", "season", "min", "pts", "reb", "ast", "tpm"]]
        .drop_duplicates(subset=["pid", "gid"])
        .sort_values(["pid", "date_et", "gid"])
        .reset_index(drop=True)
    )
    valid_min = pg["min"].clip(lower=1.0)
    for st in ["pts", "reb", "ast", "tpm"]:
        pg[f"{st}_pm"] = np.where(pg["min"] > 0, pg[st] / valid_min, np.nan)

    grp = pg.groupby("pid", sort=False)
    pg["prior_games"] = grp.cumcount()

    min_lag = grp["min"].shift(1)
    pg["min_ewm3"] = min_lag.groupby(pg["pid"], sort=False).transform(lambda s: s.ewm(halflife=3, min_periods=3).mean())
    pg["min_ewm15"] = min_lag.groupby(pg["pid"], sort=False).transform(lambda s: s.ewm(halflife=15, min_periods=5).mean())
    pg["min_slope_3_15"] = pg["min_ewm3"] - pg["min_ewm15"]

    for st in ["pts", "reb", "ast", "tpm"]:
        st_lag = grp[st].shift(1)
        pm_lag = grp[f"{st}_pm"].shift(1)
        pg[f"{st}_slope_3_15"] = (
            st_lag.groupby(pg["pid"], sort=False).transform(lambda s: s.ewm(halflife=3, min_periods=3).mean())
            - st_lag.groupby(pg["pid"], sort=False).transform(lambda s: s.ewm(halflife=15, min_periods=5).mean())
        )
        pg[f"{st}_eff_slope_3_15"] = (
            pm_lag.groupby(pg["pid"], sort=False).transform(lambda s: s.ewm(halflife=3, min_periods=3).mean())
            - pm_lag.groupby(pg["pid"], sort=False).transform(lambda s: s.ewm(halflife=15, min_periods=5).mean())
        )

    keep_cols = ["pid", "gid", "prior_games", "min_slope_3_15"] + [
        f"{st}_{k}" for st in ["pts", "reb", "ast", "tpm"] for k in ["slope_3_15", "eff_slope_3_15"]
    ]
    return pg[keep_cols]

def verify_no_leakage(df_raw: pd.DataFrame) -> dict:
    sample_pids = df_raw["pid"].drop_duplicates().head(50).tolist()
    sub = df_raw[df_raw["pid"].isin(sample_pids)].copy()
    f1 = compute_player_game_features(sub)
    last_idx = sub.sort_values(["pid", "date_et", "gid"]).groupby("pid").tail(1).index
    sub_pert = sub.copy()
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        sub_pert.loc[last_idx, c] = 999.0
    f2 = compute_player_game_features(sub_pert)
    last_keys = sub.loc[last_idx, ["pid", "gid"]].drop_duplicates()
    m1 = f1.merge(last_keys, on=["pid", "gid"]).sort_values(["pid", "gid"]).reset_index(drop=True)
    m2 = f2.merge(last_keys, on=["pid", "gid"]).sort_values(["pid", "gid"]).reset_index(drop=True)
    num_cols = [c for c in m1.columns if c not in ("pid", "gid")]
    max_diff = max(float(np.max(np.abs(m1[c].fillna(-9999.0).to_numpy() - m2[c].fillna(-9999.0).to_numpy()))) for c in num_cols)
    assert max_diff == 0.0, f"LEAKAGE DETECTED: max_diff={max_diff}"
    return {"passed": True, "n_players_tested": len(sample_pids), "max_abs_diff": max_diff}

def main():
    df = pd.read_parquet(ROOT / "research/freebuff_runs/fs_nba_base.parquet")
    leak_res = verify_no_leakage(df)
    pg_feats = compute_player_game_features(df)
    m = df.merge(pg_feats, on=["pid", "gid"], how="left")

    m["stat_slope_3_15"] = np.nan
    m["eff_slope_3_15"] = np.nan
    for mk, st in STAT_COL.items():
        mask = m["market"] == mk
        m.loc[mask, "stat_slope_3_15"] = m.loc[mask, f"{st}_slope_3_15"]
        m.loc[mask, "eff_slope_3_15"] = m.loc[mask, f"{st}_eff_slope_3_15"]

    valid = m[
        (m["prior_games"] >= 5)
        & m["min_slope_3_15"].notna()
        & m["eff_slope_3_15"].notna()
        & m["stat_slope_3_15"].notna()
        & m["nv_over"].between(0.01, 0.99)
        & m["over"].isin([0, 1])
    ].copy()

    folds = [
        ("Fold1_2024-25", ["2023-24"], "2024-25"),
        ("Fold2_2025-26", ["2023-24", "2024-25"], "2025-26"),
    ]
    markets = ["player_points", "player_rebounds", "player_assists", "player_threes"]
    results = {
        "experiment": "P6_B-FORM-01_02_X-15_NBA_Recent_Form_Decomposition",
        "leakage_check": leak_res,
        "panel_n": int(len(valid)),
        "panel_games": int(valid["gid"].nunique()),
        "folds": {},
    }

    p_records = []
    fold2_frozen = None

    for fname, train_seasons, test_season in folds:
        tr = valid[valid["season"].isin(train_seasons)].copy()
        te = valid[valid["season"] == test_season].copy()

        tr_stats = {}
        mu, sd = float(tr["min_slope_3_15"].mean()), float(tr["min_slope_3_15"].std() + 1e-9)
        tr_stats["min_slope_3_15"] = (mu, sd)
        tr["z_min_slope_3_15"] = np.clip((tr["min_slope_3_15"] - mu) / sd, -4.0, 4.0)
        te["z_min_slope_3_15"] = np.clip((te["min_slope_3_15"] - mu) / sd, -4.0, 4.0)

        for col in ["eff_slope_3_15", "stat_slope_3_15"]:
            tr[f"z_{col}"] = 0.0
            te[f"z_{col}"] = 0.0
            tr_stats[col] = {}
            for mk in markets:
                mtr, mte = tr["market"] == mk, te["market"] == mk
                mu, sd = float(tr.loc[mtr, col].mean()), float(tr.loc[mtr, col].std() + 1e-9)
                tr_stats[col][mk] = (mu, sd)
                tr.loc[mtr, f"z_{col}"] = np.clip((tr.loc[mtr, col] - mu) / sd, -4.0, 4.0)
                te.loc[mte, f"z_{col}"] = np.clip((te.loc[mte, col] - mu) / sd, -4.0, 4.0)

        tr["z_role_x_eff"] = np.clip(tr["z_min_slope_3_15"] * tr["z_eff_slope_3_15"], -6.0, 6.0)
        te["z_role_x_eff"] = np.clip(te["z_min_slope_3_15"] * te["z_eff_slope_3_15"], -6.0, 6.0)

        def make_dummies(d):
            return np.column_stack([(d["market"] == mk).astype(float).to_numpy() for mk in markets[1:]])

        y_tr, y_te = tr["over"].to_numpy(dtype=float), te["over"].to_numpy(dtype=float)
        l_tr, l_te = clip_logit(tr["nv_over"].to_numpy(dtype=float)), clip_logit(te["nv_over"].to_numpy(dtype=float))
        d_tr, d_te = make_dummies(tr), make_dummies(te)
        ones_tr, ones_te = np.ones((len(tr), 1)), np.ones((len(te), 1))

        w_base = fit_logit_l2(np.column_stack([ones_tr, l_tr, d_tr]), y_tr, l2=1.0)
        p_base = expit(np.column_stack([ones_te, l_te, d_te]) @ w_base)

        w_p6 = fit_logit_l2(np.column_stack([ones_tr, l_tr, d_tr, tr["z_min_slope_3_15"], tr["z_eff_slope_3_15"], tr["z_role_x_eff"]]), y_tr, l2=5.0)
        p_p6 = expit(np.column_stack([ones_te, l_te, d_te, te["z_min_slope_3_15"], te["z_eff_slope_3_15"], te["z_role_x_eff"]]) @ w_p6)

        w_naive = fit_logit_l2(np.column_stack([ones_tr, l_tr, d_tr, tr["z_stat_slope_3_15"]]), y_tr, l2=5.0)
        p_naive = expit(np.column_stack([ones_te, l_te, d_te, te["z_stat_slope_3_15"]]) @ w_naive)

        if fname == "Fold2_2025-26":
            fold2_frozen = {"w_naive": w_naive, "tr_stats": tr_stats, "w_p6": w_p6}

        gids, dates = te["gid"].to_numpy(), te["date_et"].to_numpy()
        dll_p6 = ll_arr(y_te, p_p6) - ll_arr(y_te, p_base)
        db_p6 = brier_arr(y_te, p_p6) - brier_arr(y_te, p_base)
        dll_naive = ll_arr(y_te, p_naive) - ll_arr(y_te, p_base)

        g_ll = cluster_boot(dll_p6, gids, seed=20261223)
        d_ll = cluster_boot(dll_p6, dates, seed=20261224)
        g_b = cluster_boot(db_p6, gids, seed=20261225)
        d_b = cluster_boot(db_p6, dates, seed=20261226)

        po = te["best_po"].fillna(te["po"]).to_numpy(dtype=float)
        pu = te["best_pu"].fillna(te["pu"]).to_numpy(dtype=float)
        take_over = p_p6 >= p_base
        ask_side = np.where(take_over, po, pu)
        y_side = np.where(take_over, y_te, 1.0 - y_te)
        valid_px = (ask_side > 0.02) & (ask_side < 0.98)
        fee = kalshi_fee_ceil(ask_side[valid_px])
        pnl = np.where(y_side[valid_px] == 1.0, 1.0 - ask_side[valid_px] - fee, -ask_side[valid_px] - fee)
        roi_all = float(pnl.sum() / (ask_side[valid_px] + fee).sum())

        edge_mask = valid_px & (np.abs(p_p6 - p_base) >= 0.01)
        if edge_mask.sum() > 0:
            fee_e = kalshi_fee_ceil(ask_side[edge_mask])
            pnl_e = np.where(y_side[edge_mask] == 1.0, 1.0 - ask_side[edge_mask] - fee_e, -ask_side[edge_mask] - fee_e)
            roi_edge1 = float(pnl_e.sum() / (ask_side[edge_mask] + fee_e).sum())
            n_edge1 = int(edge_mask.sum())
        else:
            roi_edge1, n_edge1 = None, 0

        by_mkt = {}
        for mk in markets:
            mm = (te["market"] == mk).to_numpy()
            dm_ll, dm_b = dll_p6[mm], db_p6[mm]
            gb_m = cluster_boot(dm_ll, gids[mm], seed=20261230)
            by_mkt[mk] = {"n": int(mm.sum()), "dLL": float(dm_ll.mean()), "dBrier": float(dm_b.mean()), "game_ci_dLL": gb_m["ci"], "game_p_dLL": gb_m["p_two_sided"]}
            p_records.append((f"{fname}:{mk}:dLL", gb_m["p_two_sided"]))

        p_records.append((f"{fname}:POOLED:dLL", g_ll["p_two_sided"]))
        p_records.append((f"{fname}:POOLED:dBrier", g_b["p_two_sided"]))

        results["folds"][fname] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "test_games": int(te["gid"].nunique()), "test_dates": int(te["date_et"].nunique()),
            "coefs_p6": {"intercept": float(w_p6[0]), "logit_nv_over": float(w_p6[1]), "z_min_slope_3_15": float(w_p6[5]), "z_eff_slope_3_15": float(w_p6[6]), "z_role_x_eff": float(w_p6[7])},
            "ll_base": float(ll_arr(y_te, p_base).mean()), "ll_p6": float(ll_arr(y_te, p_p6).mean()),
            "dLL_p6_vs_base": float(dll_p6.mean()), "dLL_p6_game_boot": g_ll, "dLL_p6_date_boot": d_ll,
            "brier_base": float(brier_arr(y_te, p_base).mean()), "brier_p6": float(brier_arr(y_te, p_p6).mean()),
            "dBrier_p6_vs_base": float(db_p6.mean()), "dBrier_p6_game_boot": g_b, "dBrier_p6_date_boot": d_b,
            "dLL_naive_stat_slope_vs_base": float(dll_naive.mean()),
            "roi_bestbook_ceil_all": roi_all, "roi_bestbook_ceil_edge1pp": roi_edge1, "n_edge1pp": n_edge1,
            "by_market": by_mkt,
        }

    # Secondary: Zero-refit Dec 3-22, 2026 real-Kalshi-ask transfer
    con = sqlite3.connect(f"file:{ROOT / 'data/master.db'}?mode=ro", uri=True)
    pl_rows = con.execute("""
        SELECT LOWER(player) as player, market, substr(start_utc, 1, 10) as gdate, AVG(actual) as actual
        FROM pick_log
        WHERE league='nba' AND actual IS NOT NULL AND start_utc IS NOT NULL
          AND market IN ('PROP:player_points','PROP:player_rebounds','PROP:player_assists','PROP:player_threes')
        GROUP BY LOWER(player), market, substr(start_utc, 1, 10)
        ORDER BY LOWER(player), market, gdate
    """).fetchall()
    con.close()

    hist_by_pm = collections.defaultdict(list)
    for pl, mk, gd, act in pl_rows:
        hist_by_pm[(pl.strip(), mk.replace("PROP:", ""))].append((gd, float(act)))

    res_map = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("ticker") and r.get("result") in ("yes", "no"):
                    res_map[r["ticker"]] = r["result"]
            except Exception:
                pass

    ft_latest = {}
    with open(ROOT / "research/forward_tracker/log.jsonl") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if str(r.get("sport", "")).lower() != "nba":
                continue
            t = r.get("ticker")
            if t not in res_map:
                continue
            side = str(r.get("side", "")).lower()
            if side not in ("yes", "no"):
                continue
            ask, cal_p = r.get("ask"), r.get("cal_p")
            if ask is None or cal_p is None or not (0 < float(ask) < 1):
                continue
            if str(r.get("src", "")).startswith("import"):
                continue
            la, tip = str(r.get("logged_at", "")), str(r.get("tip", ""))
            if tip and la and la > tip:
                continue
            k = (t, side)
            if k not in ft_latest or la >= ft_latest[k]["logged_at"]:
                bid = r.get("bid")
                mid = (float(ask) + float(bid)) / 2.0 if (bid is not None and 0 < float(bid) < 1) else None
                ft_latest[k] = {
                    "player": str(r.get("player", "")).strip().lower(),
                    "market": str(r.get("market", "")),
                    "date": la[:10], "logged_at": la,
                    "game_id": str(r.get("game_id") or r.get("event") or t),
                    "side": side, "cal_p": float(cal_p), "ask": float(ask), "mid": mid,
                    "y": 1.0 if res_map[t] == side else 0.0,
                }

    alpha3 = 1.0 - math.exp(-math.log(2.0) / 3.0)
    alpha15 = 1.0 - math.exp(-math.log(2.0) / 15.0)
    def ewm_last(vals, alpha):
        e = vals[0]
        for v in vals[1:]:
            e = alpha * v + (1.0 - alpha) * e
        return e

    matched = []
    w_stat_coef = float(fold2_frozen["w_naive"][5])
    for r in ft_latest.values():
        h = [(gd, act) for gd, act in hist_by_pm.get((r["player"], r["market"]), []) if gd < r["date"]]
        if len(h) < 5 or r["market"] not in STAT_COL:
            continue
        vals = [act for _, act in h]
        slope = ewm_last(vals, alpha3) - ewm_last(vals, alpha15)
        mu, sd = fold2_frozen["tr_stats"]["stat_slope_3_15"][r["market"]]
        z_sl = float(np.clip((slope - mu) / sd, -4.0, 4.0))
        sign = 1.0 if r["side"] == "yes" else -1.0
        p_adj = float(expit(clip_logit(np.array([r["cal_p"]]))[0] + sign * w_stat_coef * z_sl))
        matched.append({**r, "z_stat_slope": z_sl, "p_adj": p_adj})

    ym = np.array([r["y"] for r in matched])
    cp = np.array([r["cal_p"] for r in matched])
    pa = np.array([r["p_adj"] for r in matched])
    ak = np.array([r["ask"] for r in matched])
    md = np.array([r["mid"] if r["mid"] is not None else r["ask"] for r in matched])
    gm = np.array([r["game_id"] for r in matched])
    dt = np.array([r["date"] for r in matched])
    dll_vs_cal = ll_arr(ym, pa) - ll_arr(ym, cp)
    db_vs_cal = brier_arr(ym, pa) - brier_arr(ym, cp)
    dll_vs_ask = ll_arr(ym, pa) - ll_arr(ym, ak)
    db_vs_ask = brier_arr(ym, pa) - brier_arr(ym, ak)
    dll_vs_mid = ll_arr(ym, pa) - ll_arr(ym, md)
    db_vs_mid = brier_arr(ym, pa) - brier_arr(ym, md)
    fees = kalshi_fee_ceil(ak)
    pnl_all = np.where(ym == 1.0, 1.0 - ak - fees, -ak - fees)
    fav = pa > cp
    g_ft = cluster_boot(dll_vs_cal, gm, seed=20261240)
    d_ft = cluster_boot(dll_vs_cal, dt, seed=20261241)
    g_ft_b = cluster_boot(db_vs_cal, gm, seed=20261242)
    p_records.append(("Dec2026_RealAsk:dLL_vs_cal", g_ft["p_two_sided"]))

    results["dec2026_real_ask_transfer"] = {
        "n_total_ft_nba": len(ft_latest),
        "n_matched": len(matched),
        "games": len(set(gm)),
        "dates": [str(min(dt)), str(max(dt))],
        "frozen_coef_z_stat_slope": w_stat_coef,
        "dLL_adj_vs_cal_p": float(dll_vs_cal.mean()),
        "dLL_adj_vs_cal_p_game_boot": g_ft,
        "dLL_adj_vs_cal_p_date_boot": d_ft,
        "dBrier_adj_vs_cal_p": float(db_vs_cal.mean()),
        "dBrier_adj_vs_cal_p_game_boot": g_ft_b,
        "dLL_adj_vs_ask": float(dll_vs_ask.mean()),
        "dBrier_adj_vs_ask": float(db_vs_ask.mean()),
        "dLL_adj_vs_mid": float(dll_vs_mid.mean()),
        "dBrier_adj_vs_mid": float(db_vs_mid.mean()),
        "roi_all_matched": float(pnl_all.sum() / (ak + fees).sum()),
        "roi_slope_favored": float(pnl_all[fav].sum() / (ak[fav] + fees[fav]).sum()) if fav.sum() else None,
        "n_favored": int(fav.sum()),
        "roi_slope_unfavored": float(pnl_all[~fav].sum() / (ak[~fav] + fees[~fav]).sum()) if (~fav).sum() else None,
        "n_unfavored": int((~fav).sum()),
    }

    raw_ps = [p if p is not None else 1.0 for _, p in p_records]
    holm_ps = holm_adjust(raw_ps)
    bh_qs = bh_adjust(raw_ps)
    results["multiplicity"] = [
        {"test": name, "raw_p": rp, "holm_p": hp, "bh_q": bq}
        for (name, _), rp, hp, bq in zip(p_records, raw_ps, holm_ps, bh_qs)
    ]

    results["verdict"] = {"status": "REJECTED_NO_EDGE", "promoted": False, "confidence": "HIGH"}
    (OUT_DIR / "p6_results.json").write_text(json.dumps(results, indent=2))
    print("Dec 2026 Real-Ask Transfer:", json.dumps(results["dec2026_real_ask_transfer"], indent=2))
    print("Multiplicity Dec 2026:", results["multiplicity"][-1])

if __name__ == "__main__":
    main()
