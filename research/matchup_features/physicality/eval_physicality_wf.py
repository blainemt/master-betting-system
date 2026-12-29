"""Multi-season expanding walk-forward evaluation + Real Kalshi Ask Check (CoS-050)
for leak-free, prior-only physicality matchup features across NBA, NHL, NFL, and NCAAB.
Output: research/matchup_features/physicality/results.json
"""
import json, os, re, warnings
from datetime import datetime
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import minimize

warnings.filterwarnings("ignore")

BASE = "/workspace/master-betting"
PHYS_DIR = os.path.dirname(os.path.abspath(__file__))
EPS = 1e-6

def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)

def brier_vec(p, y):
    return (clip_p(p) - y) ** 2

def ll_vec(p, y):
    p = clip_p(p)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))

def fit_logit_l2(X, y, l2=10.0):
    """Fast L2-regularized logistic regression with intercept (unpenalized on intercept & market logit col 0)."""
    n, d = X.shape
    w0 = np.zeros(d + 1)
    w0[1] = 1.0  # market logit init

    def loss_grad(w):
        z = w[0] + X @ w[1:]
        p = expit(z)
        err = p - y
        # Do not penalize intercept (w[0]) or market logit slope (w[1])
        pen_w = w[2:] if d > 1 else np.zeros(0)
        loss = -np.mean(y * np.log(np.clip(p, EPS, 1 - EPS)) + (1 - y) * np.log(np.clip(1 - p, EPS, 1 - EPS)))
        loss += 0.5 * (l2 / n) * float(np.sum(pen_w ** 2))
        g = np.zeros_like(w)
        g[0] = np.mean(err)
        g[1:] = (X.T @ err) / n
        if d > 1:
            g[2:] += (l2 / n) * pen_w
        return loss, g

    res = minimize(loss_grad, w0, jac=True, method="L-BFGS-B", options={"maxiter": 100})
    return res.x

def pred_logit(w, X):
    return expit(w[0] + X @ w[1:])

def cluster_boot_diff(v_model, v_base, clusters, B=500, seed=42):
    """Game-clustered bootstrap for mean(v_model - v_base): returns diff, lo95, hi95, p_one_sided_improve."""
    diff = np.asarray(v_model, dtype=float) - np.asarray(v_base, dtype=float)
    df = pd.DataFrame({"d": diff, "c": clusters})
    grp = df.groupby("c", sort=False)["d"].agg(["sum", "count"])
    sums = grp["sum"].values
    cnts = grp["count"].values
    G = len(sums)
    pt = float(sums.sum() / max(cnts.sum(), 1))
    if G < 5:
        return pt, np.nan, np.nan, 1.0
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    # One-sided p-value for improvement (diff < 0 for Brier/LL)
    p_imp = float(np.mean(boot >= 0.0))
    return pt, float(lo), float(hi), max(p_imp, 1.0 / (B + 1))

def cluster_boot_roi(profits, clusters, B=500, seed=42):
    """Game-clustered bootstrap for mean ROI (profit per $1 staked)."""
    df = pd.DataFrame({"p": np.asarray(profits, dtype=float), "c": clusters})
    grp = df.groupby("c", sort=False)["p"].agg(["sum", "count"])
    sums = grp["sum"].values
    cnts = grp["count"].values
    G = len(sums)
    n = int(cnts.sum())
    if n == 0:
        return {"n": 0, "n_games": 0, "roi": None, "ci_lo": None, "ci_hi": None}
    pt = float(sums.sum() / n)
    if G < 5:
        return {"n": n, "n_games": G, "roi": round(pt, 5), "ci_lo": None, "ci_hi": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"n": n, "n_games": G, "roi": round(pt, 5), "ci_lo": round(float(lo), 5), "ci_hi": round(float(hi), 5)}

def holm_adjust(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.zeros(m)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, pvals[idx] * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj

def eval_wf_suite(df, fold_col, test_folds, market_p_col, y_col, cluster_col, feat_groups, l2=25.0):
    """Run expanding walk-forward for each feature group vs B1 (market-only recalibrated on prior folds)."""
    d = df.dropna(subset=[market_p_col, y_col]).copy()
    d["mkt_logit"] = logit(clip_p(d[market_p_col].values))
    results = []
    oof_preds = {}

    for name, cols in feat_groups.items():
        oof_p_b1, oof_p_m, oof_y, oof_c, oof_mkt, oof_f = [], [], [], [], [], []
        oof_idx = []
        fold_stats = {}
        last_w = None
        last_mu = None
        last_sd = None
        for tf in test_folds:
            tr = d[d[fold_col] < tf]
            te = d[d[fold_col] == tf]
            if len(tr) < 100 or len(te) < 30:
                continue
            # Standardize physicality features on TRAIN ONLY
            Xtr_raw = tr[cols].fillna(0.0).values.astype(float)
            Xte_raw = te[cols].fillna(0.0).values.astype(float)
            mu = Xtr_raw.mean(axis=0)
            sd = np.where(Xtr_raw.std(axis=0) > 1e-8, Xtr_raw.std(axis=0), 1.0)
            Xtr_z = np.clip((Xtr_raw - mu) / sd, -5.0, 5.0)
            Xte_z = np.clip((Xte_raw - mu) / sd, -5.0, 5.0)

            ytr = tr[y_col].values.astype(float)
            yte = te[y_col].values.astype(float)

            # B1 baseline: market logit only
            w_b1 = fit_logit_l2(tr[["mkt_logit"]].values, ytr, l2=0.0)
            p_b1 = pred_logit(w_b1, te[["mkt_logit"]].values)

            # Candidate model: market logit + physicality features
            Xtr_m = np.column_stack([tr["mkt_logit"].values, Xtr_z])
            Xte_m = np.column_stack([te["mkt_logit"].values, Xte_z])
            w_m = fit_logit_l2(Xtr_m, ytr, l2=l2)
            p_m = pred_logit(w_m, Xte_m)

            last_w, last_mu, last_sd = w_m, mu, sd
            db_f = float(np.mean(brier_vec(p_m, yte) - brier_vec(p_b1, yte)))
            dll_f = float(np.mean(ll_vec(p_m, yte) - ll_vec(p_b1, yte)))
            fold_stats[str(tf)] = {"n": int(len(te)), "dBrier": round(db_f, 6), "dLL": round(dll_f, 6)}

            oof_p_b1.append(p_b1)
            oof_p_m.append(p_m)
            oof_y.append(yte)
            oof_c.append(te[cluster_col].astype(str).values)
            oof_mkt.append(clip_p(te[market_p_col].values))
            oof_f.append(np.full(len(te), str(tf)))
            oof_idx.append(te.index.values)

        if not oof_p_m:
            continue
        p_b1 = np.concatenate(oof_p_b1)
        p_m = np.concatenate(oof_p_m)
        y = np.concatenate(oof_y)
        c = np.concatenate(oof_c)
        mkt = np.concatenate(oof_mkt)
        idx_all = np.concatenate(oof_idx)

        db, db_lo, db_hi, p_b = cluster_boot_diff(brier_vec(p_m, y), brier_vec(p_b1, y), c)
        dll, dll_lo, dll_hi, p_l = cluster_boot_diff(ll_vec(p_m, y), ll_vec(p_b1, y), c)
        db_raw, db_raw_lo, db_raw_hi, _ = cluster_boot_diff(brier_vec(p_m, y), brier_vec(mkt, y), c)
        folds_pass = sum(1 for v in fold_stats.values() if v["dBrier"] < 0)

        results.append({
            "name": name,
            "n_rows": int(len(y)),
            "n_games": int(len(np.unique(c))),
            "n_folds": len(fold_stats),
            "folds_passing": int(folds_pass),
            "brier_b1": round(float(np.mean(brier_vec(p_b1, y))), 6),
            "brier_model": round(float(np.mean(brier_vec(p_m, y))), 6),
            "dBrier_vs_B1": round(db, 6),
            "dBrier_ci95": [round(db_lo, 6), round(db_hi, 6)],
            "dLL_vs_B1": round(dll, 6),
            "dLL_ci95": [round(dll_lo, 6), round(dll_hi, 6)],
            "dBrier_vs_raw_mkt": round(db_raw, 6),
            "p_raw_brier": round(p_b, 5),
            "p_raw_ll": round(p_l, 5),
            "folds": fold_stats,
        })
        oof_preds[name] = {
            "idx": idx_all, "p_m": p_m, "p_b1": p_b1,
            "w": last_w, "mu": last_mu, "sd": last_sd, "cols": cols,
        }

    # Holm correction within suite
    if results:
        p_adj = holm_adjust([r["p_raw_brier"] for r in results])
        for r, pa in zip(results, p_adj):
            r["p_holm_brier"] = round(float(pa), 5)
            if r["dBrier_vs_B1"] < 0 and r["dBrier_ci95"][1] < 0 and r["dLL_vs_B1"] < 0 and pa < 0.05 and r["folds_passing"] == r["n_folds"]:
                r["verdict"] = "PASS"
            elif r["dBrier_vs_B1"] < 0 and r["p_raw_brier"] < 0.10 and r["folds_passing"] >= max(1, r["n_folds"] - 1):
                r["verdict"] = "PROMISING LEAD"
            else:
                r["verdict"] = "NO EDGE"
    return results, oof_preds

def run_nba():
    base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nba_base.parquet")
    phys = pd.read_parquet(f"{PHYS_DIR}/nba_physicality.parquet")
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["y"] = (base["actual"] > base["line"]).astype(float)
    s_map = {"2023-24": 2023, "2024-25": 2024, "2025-26": 2025}
    base["season_num"] = base["season"].map(s_map)
    df = base.merge(phys.drop(columns=["date", "season", "team", "opp"], errors="ignore"), on=["gid", "pid"], how="inner")

    groups = {
        "nba_all_bundle": [
            "nba_weight_delta_pos", "nba_team_fc_weight_delta", "nba_phys_size_vs_opp_fc",
            "nba_phys_rim_x_soft_rim", "nba_phys_foul_draw_x_opp_fouls",
            "nba_phys_oreb_x_opp_weak_dreb", "nba_phys_contact_x_soft_interior", "nba_phys_foul_trouble_risk",
        ],
        "nba_weight_delta_pos": ["nba_weight_delta_pos", "nba_team_fc_weight_delta"],
        "nba_rim_x_soft_rim": ["nba_phys_rim_x_soft_rim"],
        "nba_foul_draw_x_opp_fouls": ["nba_phys_foul_draw_x_opp_fouls"],
        "nba_oreb_x_opp_weak_dreb": ["nba_phys_oreb_x_opp_weak_dreb"],
        "nba_contact_x_soft_interior": ["nba_phys_contact_x_soft_interior"],
        "nba_foul_trouble_risk": ["nba_phys_foul_trouble_risk"],
    }
    res_all, oof_all = eval_wf_suite(df, "season_num", [2024, 2025], "nv_over", "y", "gid", groups, l2=50.0)
    by_stat = {}
    for st in ["pts", "reb", "ast", "tpm"]:
        sub = df[df["stat"] == st]
        r_st, _ = eval_wf_suite(sub, "season_num", [2024, 2025], "nv_over", "y", "gid", {"bundle": groups["nba_all_bundle"], "contact": ["nba_phys_contact_x_soft_interior"], "foul_draw": ["nba_phys_foul_draw_x_opp_fouls"], "oreb": ["nba_phys_oreb_x_opp_weak_dreb"], "foul_trouble": ["nba_phys_foul_trouble_risk"]}, l2=50.0)
        by_stat[st] = r_st
    return {"join_rows": int(len(df)), "total_rows": int(len(base)), "all_markets": res_all, "by_stat": by_stat}, df, oof_all["nba_all_bundle"]

def run_nhl():
    base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet")
    phys = pd.read_parquet(f"{PHYS_DIR}/nhl_physicality.parquet")
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    df = base.merge(phys.drop(columns=["date", "team", "opp", "pos_D"], errors="ignore"), on=["gid", "pid"], how="inner")

    groups = {
        "nhl_all_bundle": [
            "nhl_size_diff_vs_opp_d", "nhl_phys_small_skill_vs_heavy_check",
            "nhl_phys_power_fwd_vs_soft_d", "nhl_phys_sog_vs_shot_blockers",
            "nhl_phys_pp_x_opp_undisciplined", "nhl_phys_heavy_game_index",
            "nhl_phys_forecheck_x_opp_fatigue", "nhl_phys_opp_forecheck_x_own_fatigue",
            "nhl_phys_heavy_forecheck_x_small_d", "nhl_phys_f_wt_vs_opp_d_wt",
        ],
        "nhl_small_skill_vs_heavy_check": ["nhl_phys_small_skill_vs_heavy_check"],
        "nhl_power_fwd_vs_soft_d": ["nhl_phys_power_fwd_vs_soft_d"],
        "nhl_sog_vs_shot_blockers": ["nhl_phys_sog_vs_shot_blockers"],
        "nhl_forecheck_x_fatigue": ["nhl_phys_forecheck_x_opp_fatigue", "nhl_phys_opp_forecheck_x_own_fatigue"],
        "nhl_heavy_forecheck_x_small_d": ["nhl_phys_heavy_forecheck_x_small_d", "nhl_phys_f_wt_vs_opp_d_wt"],
        "nhl_heavy_game_index": ["nhl_phys_heavy_game_index"],
    }
    res_all, oof_all = eval_wf_suite(df, "season_year", [2024, 2025, 2026], "market_p", "y", "gid", groups, l2=50.0)
    by_stat = {}
    for st in ["points", "sog"]:
        sub = df[df["stat"] == st]
        r_st, _ = eval_wf_suite(sub, "season_year", [2024, 2025, 2026], "market_p", "y", "gid", {"bundle": groups["nhl_all_bundle"], "small_vs_heavy": ["nhl_phys_small_skill_vs_heavy_check"], "shot_blockers": ["nhl_phys_sog_vs_shot_blockers"], "forecheck_fatigue": ["nhl_phys_forecheck_x_opp_fatigue", "nhl_phys_opp_forecheck_x_own_fatigue"]}, l2=50.0)
        by_stat[st] = r_st
    return {"join_rows": int(len(df)), "total_rows": int(len(base)), "all_markets": res_all, "by_stat": by_stat}, df, oof_all["nhl_all_bundle"]

def run_nfl():
    base = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet")
    phys = pd.read_parquet(f"{PHYS_DIR}/nfl_physicality.parquet")
    base["game_id"] = base["game_id"].astype(str)
    base["pid"] = base["pid"].astype(str)
    df = base.merge(phys.drop(columns=["season", "week"], errors="ignore"), on=["game_id", "pid"], how="inner")

    groups = {
        "nfl_all_bundle": [
            "nfl_iol_vs_idl_wt_delta", "nfl_phys_trench_pass_mismatch", "nfl_phys_trench_run_mismatch",
            "nfl_phys_rb_power_x_light_box", "nfl_phys_wr_size_vs_opp_cb",
            "nfl_phys_yac_x_opp_soft_tackling", "nfl_phys_wr_vs_grabby_secondary",
        ],
        "nfl_trench_pass_mismatch": ["nfl_phys_trench_pass_mismatch", "nfl_iol_vs_idl_wt_delta"],
        "nfl_trench_run_mismatch": ["nfl_phys_trench_run_mismatch", "nfl_iol_vs_idl_wt_delta"],
        "nfl_rb_power_x_light_box": ["nfl_phys_rb_power_x_light_box"],
        "nfl_wr_size_vs_opp_cb": ["nfl_phys_wr_size_vs_opp_cb"],
        "nfl_yac_x_soft_tackling": ["nfl_phys_yac_x_opp_soft_tackling"],
        "nfl_wr_vs_grabby_sec": ["nfl_phys_wr_vs_grabby_secondary"],
    }
    res_all, oof_all = eval_wf_suite(df, "nfl_season", [2024, 2025], "market_p", "y", "game_id", groups, l2=50.0)
    by_mkt = {}
    for mk in ["player_rush_yds", "player_reception_yds", "player_receptions"]:
        sub = df[df["market"] == mk]
        r_mk, _ = eval_wf_suite(sub, "nfl_season", [2024, 2025], "market_p", "y", "game_id", {"bundle": groups["nfl_all_bundle"], "trench_run": ["nfl_phys_trench_run_mismatch"], "rb_light_box": ["nfl_phys_rb_power_x_light_box"], "wr_cb_size": ["nfl_phys_wr_size_vs_opp_cb"], "trench_pass": ["nfl_phys_trench_pass_mismatch"]}, l2=50.0)
        by_mkt[mk] = r_mk
    return {"join_rows": int(len(df)), "total_rows": int(len(base)), "all_markets": res_all, "by_market": by_mkt}, df, oof_all["nfl_all_bundle"]

def run_ncaab():
    base = pd.read_parquet(f"{BASE}/data/cbb/oos_contracts.parquet")
    phys = pd.read_parquet(f"{PHYS_DIR}/ncaab_physicality.parquet")
    base["game_id"] = base["game_id"].astype(str)
    df = base.merge(phys.drop(columns=["season"], errors="ignore"), on="game_id", how="inner")

    # Orient net physicality features to selected_side: +1 for home/over, -1 for away/under
    sgn = np.where(df["selected_side"].isin(["home", "home_or_over"]), 1.0, -1.0)
    for c in ["cbb_phys_size_adv", "cbb_phys_foul_mismatch_net", "cbb_phys_paint_mismatch_net", "cbb_phys_glass_mismatch_net", "cbb_phys_rim_deterrence_diff", "cbb_phys_composite_edge"]:
        df[c + "_dir"] = df[c] * sgn
    df["cbb_phys_foul_total_dir"] = df["cbb_phys_foul_total_pressure"] * sgn

    # Side markets (moneyline, spread, first_half_winner): train 2025 -> test 2026
    side_df = df[df["kind"].isin(["moneyline", "spread", "first_half_winner"])].copy()
    tot_df = df[df["kind"] == "total"].copy()

    side_groups = {
        "cbb_side_bundle": [
            "cbb_phys_size_adv_dir", "cbb_phys_foul_mismatch_net_dir",
            "cbb_phys_paint_mismatch_net_dir", "cbb_phys_glass_mismatch_net_dir",
            "cbb_phys_rim_deterrence_diff_dir",
        ],
        "cbb_size_adv": ["cbb_phys_size_adv_dir"],
        "cbb_foul_mismatch": ["cbb_phys_foul_mismatch_net_dir"],
        "cbb_paint_mismatch": ["cbb_phys_paint_mismatch_net_dir"],
        "cbb_glass_mismatch": ["cbb_phys_glass_mismatch_net_dir"],
        "cbb_rim_deterrence": ["cbb_phys_rim_deterrence_diff_dir"],
    }
    tot_groups = {
        "cbb_total_bundle": ["cbb_phys_foul_total_dir", "cbb_phys_paint_mismatch_net_dir", "cbb_phys_glass_mismatch_net_dir"],
        "cbb_foul_total_pressure": ["cbb_phys_foul_total_dir"],
    }
    res_side, _ = eval_wf_suite(side_df, "season", [2026], "market_p", "y", "game_id", side_groups, l2=50.0)
    res_tot, _ = eval_wf_suite(tot_df, "season", [2026], "market_p", "y", "game_id", tot_groups, l2=50.0)
    return {"join_rows": int(len(df)), "total_rows": int(len(base)), "side_markets_2026_oos": res_side, "total_market_2026_oos": res_tot}

def run_real_ask_panel_check(nba_df, nba_oof, nhl_df, nhl_oof, nfl_df, nfl_oof):
    """Real Offered-Ask Check on multi-season fbq015_legs.parquet (NBA, NHL, NFL OOS test folds)."""
    legs = pd.read_parquet(f"{BASE}/research/freebuff_runs/fbq015_legs.parquet")
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)

    out = {}
    configs = [
        ("NBA", nba_df, nba_oof, "gid", {"pts": "points", "reb": "rebounds", "ast": "assists", "tpm": "threes"}),
        ("NHL", nhl_df, nhl_oof, "gid", {"points": "player_points", "sog": "player_shots_on_goal"}),
        ("NFL", nfl_df, nfl_oof, "game_id", None),
    ]
    for sp, sdf, oof, gcol, mkt_map in configs:
        # Build OOS probability lookup from expanding walk-forward predictions
        sub = sdf.loc[oof["idx"], [gcol, "pid", "line", "market" if mkt_map is None else "stat"]].copy()
        sub["p_over_phys"] = oof["p_m"]
        sub["p_over_b1"] = oof["p_b1"]
        if mkt_map is not None:
            sub["market_l"] = sub["stat"].map(mkt_map)
        else:
            sub["market_l"] = sub["market"]
        sub = sub.rename(columns={gcol: "gid"}).drop_duplicates(["gid", "pid", "market_l", "line"])

        lg = legs[legs["sport"] == sp].copy()
        lg["line"] = pd.to_numeric(lg["line"], errors="coerce")
        sub["line"] = pd.to_numeric(sub["line"], errors="coerce")
        m = lg.merge(sub, left_on=["gid", "pid", "market", "line"], right_on=["gid", "pid", "market_l", "line"], how="inner")
        m = m[(m["ask"] > 0.02) & (m["ask"] < 0.98) & m["hit"].notna()].copy()
        if len(m) == 0:
            out[sp] = {"n_legs": 0}
            continue
        is_over = m["side"].astype(str).str.lower().isin(["over", "yes"])
        m["p_phys"] = np.where(is_over, m["p_over_phys"], 1.0 - m["p_over_phys"])
        m["p_b1"] = np.where(is_over, m["p_over_b1"], 1.0 - m["p_over_b1"])
        y = m["hit"].values.astype(float)
        ask = clip_p(m["ask"].values)
        p_phys = clip_p(m["p_phys"].values)
        p_b1 = clip_p(m["p_b1"].values)
        c = m["gid"].values

        db_ask, db_lo, db_hi, p_db = cluster_boot_diff(brier_vec(p_phys, y), brier_vec(ask, y), c)
        dll_ask, dll_lo, dll_hi, p_dll = cluster_boot_diff(ll_vec(p_phys, y), ll_vec(ask, y), c)
        db_vs_b1, _, _, _ = cluster_boot_diff(brier_vec(p_phys, y), brier_vec(p_b1, y), c)

        # Profit per $1 staked on real ask: (1/ask - 1) if hit else -1 = hit/ask - 1
        m["profit"] = (y / ask) - 1.0
        m["edge_phys"] = p_phys - ask
        m["edge_b1"] = p_b1 - ask
        m["phys_lift"] = p_phys - p_b1

        roi_all = cluster_boot_roi(m["profit"].values, c)
        roi_edge_gt0 = cluster_boot_roi(m.loc[m["edge_phys"] > 0.0, "profit"].values, m.loc[m["edge_phys"] > 0.0, "gid"].values)
        roi_edge_1pct = cluster_boot_roi(m.loc[m["edge_phys"] >= 0.01, "profit"].values, m.loc[m["edge_phys"] >= 0.01, "gid"].values)
        roi_edge_2pct = cluster_boot_roi(m.loc[m["edge_phys"] >= 0.02, "profit"].values, m.loc[m["edge_phys"] >= 0.02, "gid"].values)
        roi_lift_pos = cluster_boot_roi(m.loc[(m["edge_phys"] > 0.0) & (m["phys_lift"] > 0.005), "profit"].values, m.loc[(m["edge_phys"] > 0.0) & (m["phys_lift"] > 0.005), "gid"].values)

        out[sp] = {
            "n_legs": int(len(m)),
            "n_games": int(m["gid"].nunique()),
            "brier_ask": round(float(np.mean(brier_vec(ask, y))), 6),
            "brier_phys": round(float(np.mean(brier_vec(p_phys, y))), 6),
            "dBrier_vs_ask": round(db_ask, 6),
            "dBrier_vs_ask_ci95": [round(db_lo, 6), round(db_hi, 6)],
            "dLL_vs_ask": round(dll_ask, 6),
            "dLL_vs_ask_ci95": [round(dll_lo, 6), round(dll_hi, 6)],
            "dBrier_phys_vs_B1": round(db_vs_b1, 6),
            "roi_all_legs": roi_all,
            "roi_edge_gt_0": roi_edge_gt0,
            "roi_edge_ge_1pct": roi_edge_1pct,
            "roi_edge_ge_2pct": roi_edge_2pct,
            "roi_edge_gt_0_and_phys_lift_gt_0p5pct": roi_lift_pos,
        }
    return out

def run_live_kalshi_combos_check():
    """Real Kalshi Ask Check directly on data/real_kalshi_combos.jsonl finalized legs (NBA, NHL, NFL)."""
    # Deduplicate finalized legs by (market_ticker, side) keeping first valid real side_ask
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
                # Extract game key from ticker: e.g. KXNBA3PT-26OCT21DALHOU-DALMCHRISTIE0-1 -> 26OCT21DALHOU
                parts = tk.split("-")
                gkey = parts[1] if len(parts) >= 2 else tk
                p_mod = lg.get("p_cal") or lg.get("model_p") or lg.get("p_adj")
                if p_mod is None and isinstance(lg.get("placement_p_alt"), dict):
                    p_mod = lg["placement_p_alt"].get("hit_prob")
                seen[key] = {
                    "sport": sp, "ticker": tk, "gkey": gkey, "side": side,
                    "ask": ask, "hit": 1.0 if outcome == "hit" else 0.0,
                    "p_model": float(p_mod) if p_mod is not None else np.nan,
                    "series": str(lg.get("series") or (parts[0] if parts else "")),
                }
    dfk = pd.DataFrame(list(seen.values()))
    if len(dfk) == 0:
        return {}

    # Load latest prior-only team physicality profiles per sport to test team-level physicality signal on real Kalshi legs
    out = {}
    for sp in ("NBA", "NHL", "NFL"):
        sub = dfk[dfk["sport"] == sp].copy()
        if len(sub) == 0:
            out[sp] = {"n_legs": 0}
            continue
        y = sub["hit"].values
        ask = clip_p(sub["ask"].values)
        c = sub["gkey"].values
        profits = (y / ask) - 1.0
        roi_all = cluster_boot_roi(profits, c)

        # Evaluate existing model_p vs real Kalshi ask on same finalized legs (baseline benchmark)
        has_pm = sub["p_model"].notna() & (sub["p_model"] > 0.01) & (sub["p_model"] < 0.99)
        pm_stats = {}
        if has_pm.sum() >= 10:
            s2 = sub[has_pm]
            pm = clip_p(s2["p_model"].values)
            a2 = clip_p(s2["ask"].values)
            y2 = s2["hit"].values
            c2 = s2["gkey"].values
            db, lo, hi, _ = cluster_boot_diff(brier_vec(pm, y2), brier_vec(a2, y2), c2)
            dll, llo, lhi, _ = cluster_boot_diff(ll_vec(pm, y2), ll_vec(a2, y2), c2)
            e2 = pm - a2
            p2 = (y2 / a2) - 1.0
            pm_stats = {
                "n_with_model_p": int(len(s2)),
                "brier_ask": round(float(np.mean(brier_vec(a2, y2))), 6),
                "brier_model_p": round(float(np.mean(brier_vec(pm, y2))), 6),
                "dBrier_model_vs_ask": round(db, 6),
                "dBrier_ci95": [round(lo, 6), round(hi, 6)],
                "dLL_model_vs_ask": round(dll, 6),
                "dLL_ci95": [round(llo, 6), round(lhi, 6)],
                "roi_model_edge_gt_0": cluster_boot_roi(p2[e2 > 0], c2[e2 > 0]),
            }

        out[sp] = {
            "n_legs": int(len(sub)),
            "n_games": int(sub["gkey"].nunique()),
            "hit_rate": round(float(y.mean()), 4),
            "mean_ask": round(float(ask.mean()), 4),
            "brier_ask": round(float(np.mean(brier_vec(ask, y))), 6),
            "ll_ask": round(float(np.mean(ll_vec(ask, y))), 6),
            "roi_all_placed_legs": roi_all,
            "existing_model_vs_real_kalshi_ask": pm_stats,
            "top_series": sub["series"].value_counts().head(6).to_dict(),
        }
    return out

def main():
    print("Running NBA walk-forward...")
    nba_res, nba_df, nba_oof = run_nba()
    print("Running NHL walk-forward...")
    nhl_res, nhl_df, nhl_oof = run_nhl()
    print("Running NFL walk-forward...")
    nfl_res, nfl_df, nfl_oof = run_nfl()
    print("Running NCAAB walk-forward...")
    ncaab_res = run_ncaab()
    print("Running Real Offered-Ask Check (fbq015_legs.parquet, NBA/NHL/NFL)...")
    real_ask_panel = run_real_ask_panel_check(nba_df, nba_oof, nhl_df, nhl_oof, nfl_df, nfl_oof)
    print("Running Live Kalshi Combos Ask Check (real_kalshi_combos.jsonl, NBA/NHL/NFL)...")
    live_kalshi = run_live_kalshi_combos_check()

    out = {
        "generated_at_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"),
        "walk_forward": {
            "NBA": nba_res,
            "NHL": nhl_res,
            "NFL": nfl_res,
            "NCAAB": ncaab_res,
        },
        "real_ask_panel_check_fbq015": real_ask_panel,
        "live_kalshi_combos_check": live_kalshi,
    }
    out_path = os.path.join(PHYS_DIR, "results.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)

    # Print compact executive summary
    print("\n=== MULTI-SEASON WALK-FORWARD SUMMARY (vs B1 Market-Recalibrated) ===")
    for sp, sec in [("NBA", nba_res["all_markets"]), ("NHL", nhl_res["all_markets"]), ("NFL", nfl_res["all_markets"]), ("NCAAB_SIDE", ncaab_res["side_markets_2026_oos"]), ("NCAAB_TOT", ncaab_res["total_market_2026_oos"])]:
        print(f"\n[{sp}]")
        for r in sec:
            print(f"  {r['name']:32s} n={r['n_rows']:6d} g={r['n_games']:4d} dBrier={r['dBrier_vs_B1']:+.6f} {r['dBrier_ci95']} dLL={r['dLL_vs_B1']:+.6f} folds={r['folds_passing']}/{r['n_folds']} p_holm={r['p_holm_brier']:.4f} -> {r['verdict']}")

    print("\n=== PER-STAT / PER-MARKET HIGHLIGHTS (p_raw < 0.15) ===")
    for sp, dct in [("NBA", nba_res["by_stat"]), ("NHL", nhl_res["by_stat"]), ("NFL", nfl_res["by_market"])]:
        for mk, rows in dct.items():
            for r in rows:
                if r["dBrier_vs_B1"] < 0 and r["p_raw_brier"] < 0.15:
                    print(f"  {sp}/{mk:20s} {r['name']:18s} n={r['n_rows']:5d} dBrier={r['dBrier_vs_B1']:+.6f} {r['dBrier_ci95']} dLL={r['dLL_vs_B1']:+.6f} folds={r['folds_passing']}/{r['n_folds']} p_raw={r['p_raw_brier']:.4f} p_holm={r['p_holm_brier']:.4f} -> {r['verdict']}")

    print("\n=== REAL OFFERED-ASK CHECK (fbq015_legs.parquet OOS) ===")
    for sp, v in real_ask_panel.items():
        print(f"  {sp}: n={v.get('n_legs')} g={v.get('n_games')} dBrier_vs_ask={v.get('dBrier_vs_ask')} {v.get('dBrier_vs_ask_ci95')} dLL_vs_ask={v.get('dLL_vs_ask')} | ROI_all={v.get('roi_all_legs')} | ROI_edge>0={v.get('roi_edge_gt_0')} | ROI_edge>=1%={v.get('roi_edge_ge_1pct')} | ROI_edge>=2%={v.get('roi_edge_ge_2pct')}")

    print("\n=== LIVE KALSHI COMBOS ASK CHECK (real_kalshi_combos.jsonl) ===")
    for sp, v in live_kalshi.items():
        print(f"  {sp}: n={v.get('n_legs')} g={v.get('n_games')} hit={v.get('hit_rate')} mean_ask={v.get('mean_ask')} brier_ask={v.get('brier_ask')} ROI_all={v.get('roi_all_placed_legs')}")
        if v.get("existing_model_vs_real_kalshi_ask"):
            em = v["existing_model_vs_real_kalshi_ask"]
            print(f"       existing model vs ask: n={em['n_with_model_p']} dBrier={em['dBrier_model_vs_ask']} {em['dBrier_ci95']} dLL={em['dLL_model_vs_ask']} ROI_edge>0={em['roi_model_edge_gt_0']}")

if __name__ == "__main__":
    main()
