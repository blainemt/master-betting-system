"""Sport 2 — NHL CoS-061 Track C v2 (Joint Game-Script/PP/ENG MC C1 + State-Space C2)
Powered by Matchup Engineer's Track A/B (nhl_tactical_features.parquet) + nhl_raw.pkl.
Evaluates:
  - F1: 2023-24 -> 2024-25 (book contracts)
  - F2: 2023-24..2024-25 -> 2025-26 (book contracts)
  - F2b: 2023-24..2025-26 -> 2026-27 early (through Oct 20, includes 2026-27 PBP HD/xG/GSAx)
  - F3: ZERO-REFIT on Real Dec 3-21, 2026 Kalshi NHL player_points asks (forward_tracker/log.jsonl + results.jsonl)
        with exact Kalshi taker ceil-fee ROI + continuous fee ROI and B=2000 game & date CIs.
"""
import gc
import glob
import json
import math
import os
import pickle
import re
import time
import unicodedata
import numpy as np
import pandas as pd

from common_eval import (
    SEED, BOOT_B, peak_rss_mb, clip_p, logit, sigmoid,
    brier_vec, ll_vec, kalshi_ceil_fee_vec, kalshi_cont_fee_vec,
    fit_per_market_calibrators, apply_per_market_calibrators,
    pred_b1_recal, pred_b1_recal_plus_model,
    eval_pair, cluster_boot_roi, adjust_bh_holm,
)

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
N_SIM = 1500
CHUNK_SIZE = 1000


def norm_name(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def ridge_fit(X, y, l2=250.0):
    mu = X.mean(axis=0)
    sd = np.where(X.std(axis=0) > 1e-8, X.std(axis=0), 1.0)
    Xs = np.clip((X - mu) / sd, -5.0, 5.0)
    Xa = np.column_stack([np.ones(len(Xs)), Xs])
    P = np.eye(Xa.shape[1]) * l2
    P[0, 0] = 1e-6
    w = np.linalg.solve(Xa.T @ Xa + P, Xa.T @ y)
    return {"w": w, "mu": mu, "sd": sd}


def ridge_pred(mod, X):
    Xs = np.clip((X - mod["mu"]) / mod["sd"], -5.0, 5.0)
    Xa = np.column_stack([np.ones(len(Xs)), Xs])
    return Xa @ mod["w"]


def parse_toi_min(s) -> float:
    if not isinstance(s, str) or ":" not in s:
        return 0.0
    try:
        mm, ss = s.split(":")
        return float(mm) + float(ss) / 60.0
    except Exception:
        return 0.0


def load_nhl_historical():
    with open(f"{BASE}/data/projection_cache/nhl_raw.pkl", "rb") as f:
        raw = pickle.load(f)
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw["date_str"] = pd.to_datetime(raw["date"]).dt.strftime("%Y-%m-%d")

    tac = pd.read_parquet(f"{BASE}/research/matchup_features/cos061_tactical/nhl_tactical_features.parquet")
    tac["gid"] = tac["gid"].astype(str)
    tac["pid"] = tac["pid"].astype(str)
    ta_cols = sorted([c for c in tac.columns if c.startswith("ta_nhl_")])
    tb_cols = sorted([c for c in tac.columns if c.startswith("tb_nhl_")])

    # 1-to-1 merge onto full skater history
    pg = raw.merge(tac[["gid", "pid", "season_yr", "pos_D", "has_pbp_2026"] + ta_cols + tb_cols], on=["gid", "pid"], how="inner")
    assert len(pg) == len(raw), f"NHL raw/tac mismatch: {len(pg)} != {len(raw)}"
    del raw, tac
    gc.collect()

    for _c in ta_cols + tb_cols:
        pg[_c] = pg[_c].astype(np.float32)
    pg = pg.sort_values(["pid", "date_str", "gid"]).reset_index(drop=True)
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
    pg["season"] = pg["season_yr"].map(smap)

    c_cols = ["event_id", "gid", "pid", "date", "season", "market", "stat", "player", "line", "k", "actual", "y", "market_p"]
    cdf = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nhl_contracts_features.parquet", columns=c_cols)
    cdf["gid"] = cdf["gid"].astype(str)
    cdf["pid"] = cdf["pid"].astype(str)
    cdf["date_str"] = pd.to_datetime(cdf["date"]).dt.strftime("%Y-%m-%d")
    cdf["k_int"] = np.ceil(cdf["line"]).astype(np.int32)

    seasons = sorted(cdf["season"].unique())
    for i in range(len(seasons)):
        for j in range(i + 1, len(seasons)):
            s1 = set(cdf.loc[cdf["season"] == seasons[i], "gid"])
            s2 = set(cdf.loc[cdf["season"] == seasons[j], "gid"])
            assert len(s1 & s2) == 0, f"NHL gid overlap {seasons[i]} vs {seasons[j]}"

    return pg, cdf, ta_cols, tb_cols


def run_nhl_kalman_c2(pg, train_mask, ta_cols, tb_cols):
    """Strictly causal NHL skater Kalman state-space filter on (TOI, PP-TOI, SOG/60, PTS/60)."""
    pg_tr = pg.loc[train_mask]
    priors = {}
    for is_d in (0, 1):
        sub = pg_tr[pg_tr["pos_D"] == is_d]
        toi = np.maximum(sub["opportunity"].values.astype(np.float64), 1.0)
        pp = np.maximum(sub["pp_toi"].fillna(0.0).values.astype(np.float64), 0.0)
        sog60 = sub["sog"].values.astype(np.float64) / toi * 60.0
        pts60 = sub["points"].values.astype(np.float64) / toi * 60.0
        priors[is_d] = {
            "toi_mu": float(toi.mean()), "toi_var": float(max(toi.var(), 6.0)),
            "pp_mu": float(pp.mean()), "pp_var": float(max(pp.var(), 1.5)),
            "sog_mu": float(sog60.mean()), "sog_var": float(max(sog60.var(), 4.0)),
            "pts_mu": float(pts60.mean()), "pts_var": float(max(pts60.var(), 1.5)),
        }

    n = len(pg)
    mu_toi = np.empty(n, dtype=np.float64)
    sd_toi = np.empty(n, dtype=np.float64)
    mu_pp = np.empty(n, dtype=np.float64)
    mu_sog = np.empty(n, dtype=np.float64)
    mu_pts = np.empty(n, dtype=np.float64)

    pids = pg["pid"].values
    seasons = pg["season"].values
    teams = pg["team"].values
    pos_d = pg["pos_D"].values.astype(np.int32)
    toi_act = pg["opportunity"].fillna(0.0).values.astype(np.float64)
    pp_act = pg["pp_toi"].fillna(0.0).values.astype(np.float64)
    sog_act = pg["sog"].fillna(0.0).values.astype(np.float64)
    pts_act = pg["points"].fillna(0.0).values.astype(np.float64)
    toi_cv10 = pg["ta_nhl_toi_cv10"].values.astype(np.float64)
    pp_trend = np.abs(pg["ta_nhl_pp_share_trend"].values.astype(np.float64))

    phi_t, Q_t, R_t = 0.94, 0.85, 8.5
    phi_p, Q_p, R_p = 0.92, 0.18, 2.2
    phi_s, Q_s, R_s = 0.96, 0.25, 22.0
    phi_pt, Q_pt, R_pt = 0.96, 0.08, 12.0

    prev_pid = prev_sea = prev_tm = None
    t_s = t_v = p_s = p_v = s_s = s_v = pt_s = pt_v = 0.0
    final_states = {}

    for i in range(n):
        pid = pids[i]
        sea = seasons[i]
        tm = teams[i]
        pr = priors[int(pos_d[i])]

        if pid != prev_pid:
            t_s, t_v = pr["toi_mu"], pr["toi_var"]
            p_s, p_v = pr["pp_mu"], pr["pp_var"]
            s_s, s_v = pr["sog_mu"], pr["sog_var"]
            pt_s, pt_v = pr["pts_mu"], pr["pts_var"]
        else:
            qm = 1.0
            if sea != prev_sea:
                t_s = 0.60 * t_s + 0.40 * pr["toi_mu"]
                p_s = 0.55 * p_s + 0.45 * pr["pp_mu"]
                s_s = 0.65 * s_s + 0.35 * pr["sog_mu"]
                pt_s = 0.65 * pt_s + 0.35 * pr["pts_mu"]
                qm += 2.5
            if tm != prev_tm:
                qm += 2.0
            qm += 2.0 * float(pp_trend[i])
            qm *= float(np.clip(toi_cv10[i] / 0.15, 0.7, 2.0))

            t_s = phi_t * t_s + (1.0 - phi_t) * pr["toi_mu"]
            t_v = (phi_t ** 2) * t_v + Q_t * qm
            p_s = phi_p * p_s + (1.0 - phi_p) * pr["pp_mu"]
            p_v = (phi_p ** 2) * p_v + Q_p * qm
            s_s = phi_s * s_s + (1.0 - phi_s) * pr["sog_mu"]
            s_v = (phi_s ** 2) * s_v + Q_s * min(qm, 3.0)
            pt_s = phi_pt * pt_s + (1.0 - phi_pt) * pr["pts_mu"]
            pt_v = (phi_pt ** 2) * pt_v + Q_pt * min(qm, 3.0)

        mu_toi[i] = t_s
        sd_toi[i] = math.sqrt(max(t_v + R_t, 2.0))
        mu_pp[i] = max(p_s, 0.0)
        mu_sog[i] = max(s_s, 0.5)
        mu_pts[i] = max(pt_s, 0.2)

        yt = toi_act[i]
        if yt >= 1.0:
            Kt = t_v / (t_v + R_t)
            t_s = t_s + Kt * (yt - t_s)
            t_v = max((1.0 - Kt) * t_v, 0.5)

            Kp = p_v / (p_v + R_p)
            p_s = max(p_s + Kp * (pp_act[i] - p_s), 0.0)
            p_v = max((1.0 - Kp) * p_v, 0.1)

            w_toi = 16.0 / max(yt, 4.0)
            Ks = s_v / (s_v + R_s * w_toi)
            s_s = max(s_s + Ks * (sog_act[i] / yt * 60.0 - s_s), 0.3)
            s_v = max((1.0 - Ks) * s_v, 0.05)

            Kpt = pt_v / (pt_v + R_pt * w_toi)
            pt_s = max(pt_s + Kpt * (pts_act[i] / yt * 60.0 - pt_s), 0.1)
            pt_v = max((1.0 - Kpt) * pt_v, 0.02)

        final_states[pid] = (t_s, t_v, p_s, p_v, s_s, s_v, pt_s, pt_v, int(pos_d[i]), tm, sea)
        prev_pid, prev_sea, prev_tm = pid, sea, tm

    X_ta = pg[ta_cols].fillna(0.0).values.astype(np.float64)
    X_tb = pg[tb_cols].fillna(0.0).values.astype(np.float64)
    valid_tr = train_mask & (toi_act >= 2.0)

    m_toi = ridge_fit(X_ta[valid_tr], toi_act[valid_tr] - mu_toi[valid_tr], l2=400.0)
    m_pp = ridge_fit(X_ta[valid_tr], pp_act[valid_tr] - mu_pp[valid_tr], l2=400.0)
    obs_sog60 = sog_act / np.maximum(toi_act, 1.0) * 60.0
    obs_pts60 = pts_act / np.maximum(toi_act, 1.0) * 60.0
    m_sog = ridge_fit(X_tb[valid_tr], obs_sog60[valid_tr] - mu_sog[valid_tr], l2=600.0)
    m_pts = ridge_fit(X_tb[valid_tr], obs_pts60[valid_tr] - mu_pts[valid_tr], l2=600.0)

    out = pd.DataFrame({
        "gid": pg["gid"].values,
        "pid": pg["pid"].values,
        "c2_toi_mu": np.clip(mu_toi + ridge_pred(m_toi, X_ta), 3.0, 29.0),
        "c2_toi_sd": sd_toi,
        "c2_pp_mu": np.clip(mu_pp + ridge_pred(m_pp, X_ta), 0.0, 8.0),
        "c2_sog60_mu": np.clip(mu_sog + ridge_pred(m_sog, X_tb), 0.5, 22.0),
        "c2_pts60_mu": np.clip(mu_pts + ridge_pred(m_pts, X_tb), 0.2, 10.0),
    })
    for _c in ["c2_toi_mu", "c2_toi_sd", "c2_pp_mu", "c2_sog60_mu", "c2_pts60_mu"]:
        assert np.isfinite(out[_c].values).all(), f"Non-finite in {_c}"
    models = {"priors": priors, "m_toi": m_toi, "m_pp": m_pp, "m_sog": m_sog, "m_pts": m_pts, "final_states": final_states}
    return out, models


def fit_nhl_dispersion(df_tr):
    k_map = {}
    for mkt, rcol in [("player_shots_on_goal", "c2_sog60_mu"), ("player_points", "c2_pts60_mu")]:
        sub = df_tr[df_tr["market"] == mkt]
        lam = np.maximum(sub["c2_toi_mu"].values / 60.0 * sub[rcol].values, 0.05)
        y = sub["actual"].values.astype(np.float64)
        excess = np.mean((y - lam) ** 2 - lam)
        denom = np.mean(lam ** 2)
        k_map[mkt] = 60.0 if excess <= 1e-4 else float(np.clip(denom / excess, 2.5, 60.0))
    return k_map


def simulate_c1_nhl(df, k_map, seed=SEED):
    """Joint NHL Game-Script + PP Cascade + 6v5 ENG Tail MC Simulator (float32, chunked)."""
    n = len(df)
    p_over = np.empty(n, dtype=np.float64)
    rng = np.random.default_rng(seed)

    mkt_arr = df["market"].values
    k_int = df["k_int"].values.astype(np.int32)
    toi_mu = df["c2_toi_mu"].values.astype(np.float32)
    toi_sd = (0.55 * df["c2_toi_sd"].values + 0.45 * np.clip(df["ta_nhl_toi_std10"].fillna(2.5).values, 1.0, 6.0)).astype(np.float32)
    pp_mu = df["c2_pp_mu"].values.astype(np.float32)
    ev_mu = np.maximum(toi_mu - pp_mu, 2.0).astype(np.float32)

    close_ml = np.clip(df["ta_nhl_close_p_ml"].fillna(0.5).values, 0.2, 0.8).astype(np.float32)
    opp_pens = np.clip(df["tb_nhl_opp_pens_taken_proxy"].fillna(0.0).values, -1.5, 2.0).astype(np.float32)
    top_eng = np.clip(df["ta_nhl_top_x_eng_script"].fillna(0.0).values, 0.0, 3.0).astype(np.float32)
    dog_pull = np.clip(df["ta_nhl_dog_x_own_pull_secs"].fillna(0.0).values, 0.0, 180.0).astype(np.float32)

    rate_mu = np.where(mkt_arr == "player_shots_on_goal", df["c2_sog60_mu"].values, df["c2_pts60_mu"].values).astype(np.float32)
    is_pts = (mkt_arr == "player_points")
    k_vec = np.where(mkt_arr == "player_shots_on_goal", k_map["player_shots_on_goal"], k_map["player_points"]).astype(np.float32)

    for start in range(0, n, CHUNK_SIZE):
        end = min(start + CHUNK_SIZE, n)
        ml = end - start

        mu_dg = (close_ml[start:end, None] - np.float32(0.5)) * np.float32(4.0)
        dg = mu_dg + rng.normal(0.0, 2.1, size=(ml, N_SIM)).astype(np.float32)
        z_tot = rng.normal(0.0, 0.14, size=(ml, N_SIM)).astype(np.float32)
        lam_pp = np.clip(np.float32(3.1) * (np.float32(1.0) + np.float32(0.12) * opp_pens[start:end, None]), 1.5, 5.5)
        pp_opp = rng.poisson(lam_pp, size=(ml, N_SIM)).astype(np.float32)

        ev_sim = ev_mu[start:end, None] + rng.normal(0.0, 1.0, size=(ml, N_SIM)).astype(np.float32) * toi_sd[start:end, None]
        own_pull_mask = ((dg <= -0.5) & (dg >= -2.5)).astype(np.float32)
        opp_pull_mask = ((dg >= 0.5) & (dg <= 2.5)).astype(np.float32)
        blow_mask = np.clip(dg - np.float32(2.5), 0.0, 3.0)
        ev_sim = np.clip(ev_sim + own_pull_mask * (dog_pull[start:end, None] / np.float32(120.0)) - np.float32(0.35) * blow_mask, 1.0, 28.0)
        pp_sim = np.clip(pp_mu[start:end, None] * (pp_opp / np.float32(3.1)), 0.0, 10.0)
        tot_toi = ev_sim + pp_sim

        kc = k_vec[start:end, None]
        rm = rate_mu[start:end, None] * np.exp(z_tot)
        r_draw = rng.gamma(shape=kc, scale=rm / kc).astype(np.float32)
        eng_bump = opp_pull_mask * top_eng[start:end, None] * np.where(is_pts[start:end, None], np.float32(0.05), np.float32(0.08))
        lam = np.clip(np.nan_to_num(tot_toi / np.float32(60.0) * r_draw + eng_bump, nan=0.5, posinf=50.0, neginf=1e-4), np.float32(1e-4), np.float32(50.0))
        y_sim = rng.poisson(lam)

        p_over[start:end] = np.mean(y_sim >= k_int[start:end, None], axis=1)

    return clip_p(p_over, eps=5e-4)


def run_f3_kalshi_nhl(c2_models, k_map, cal_all):
    """ZERO-REFIT evaluation on Dec 3-21, 2026 Real Kalshi NHL player_points asks."""
    res_map = {}
    with open(f"{BASE}/research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("result") in ("yes", "no"):
                res_map[r["ticker"]] = r["result"]

    ft_rows = []
    with open(f"{BASE}/research/forward_tracker/log.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if str(r.get("sport", "")).lower() != "nhl":
                continue
            if r.get("market") != "player_points":
                continue
            t = r.get("ticker")
            if t not in res_map:
                continue
            ask = r.get("ask")
            bid = r.get("bid")
            if ask is None or bid is None or ask <= 0.01 or ask >= 0.99:
                continue
            side = str(r.get("side", "")).lower()
            if side not in ("yes", "no"):
                continue
            y_win = 1.0 if res_map[t] == side else 0.0
            ft_rows.append({
                "ticker": t,
                "event": r.get("event", ""),
                "game_id": str(r.get("game_id", "")),
                "tip": str(r.get("tip", "")),
                "tip_date": str(r.get("tip", ""))[:10],
                "ts": str(r.get("ts") or r.get("model_generated") or ""),
                "player": str(r.get("player", "")),
                "player_norm": norm_name(str(r.get("player", ""))),
                "team": str(r.get("team", "")),
                "threshold": int(r.get("threshold", 1)),
                "side": side,
                "ask": float(ask),
                "bid": float(bid),
                "mid": 0.5 * (float(ask) + float(bid)),
                "y": y_win,
            })

    ft = pd.DataFrame(ft_rows)
    ft = ft.sort_values(["ticker", "side", "ts"]).drop_duplicates(subset=["ticker", "side"], keep="last").reset_index(drop=True)

    name2pid = {}
    for fp in sorted(glob.glob(f"{BASE}/research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json")):
        with open(fp) as f:
            d = json.load(f)
        for rs in d.get("rosterSpots", []):
            pid = str(rs.get("playerId", ""))
            fn = (rs.get("firstName") or {}).get("default", "")
            ln = (rs.get("lastName") or {}).get("default", "")
            nn = norm_name(f"{fn} {ln}")
            if nn and pid:
                name2pid[nn] = pid

    ft["pid"] = ft["player_norm"].map(name2pid)
    n_total_ft = len(ft)
    ft = ft[ft["pid"].notna()].reset_index(drop=True)
    n_matched_ft = len(ft)

    box_rows = []
    for fp in sorted(glob.glob(f"{BASE}/data/raw/nhl_box/*.json")):
        with open(fp) as f:
            b = json.load(f)
        gdate = str(b.get("gameDate", ""))[:10]
        if gdate <= "2026-10-20":
            continue
        gid = str(b.get("id", ""))
        pbg = b.get("playerByGameStats") or {}
        for side_k in ("homeTeam", "awayTeam"):
            tm_d = pbg.get(side_k) or {}
            tm_abbr = str((b.get(side_k) or {}).get("abbrev", ""))
            for grp_k, is_d in [("forwards", 0), ("defense", 1)]:
                for sk in tm_d.get(grp_k, []):
                    box_rows.append({
                        "gid": gid,
                        "pid": str(sk.get("playerId", "")),
                        "date": gdate,
                        "team": tm_abbr,
                        "pos_D": is_d,
                        "toi": parse_toi_min(sk.get("toi", "0:00")),
                        "points": float(sk.get("points", 0)),
                        "sog": float(sk.get("sog", 0)),
                    })

    bdf = pd.DataFrame(box_rows).sort_values(["date", "gid"]).reset_index(drop=True)
    states = dict(c2_models["final_states"])
    priors = c2_models["priors"]
    phi_t, Q_t, R_t = 0.94, 0.85, 8.5
    phi_pt, Q_pt, R_pt = 0.96, 0.08, 12.0

    box_by_date = {dt: grp for dt, grp in bdf.groupby("date")}
    ft_dates = sorted(ft["tip_date"].unique())
    all_dates = sorted(set(box_by_date.keys()) | set(ft_dates))

    pred_lookup = {}
    for dt in all_dates:
        # 1. BEFORE seeing games on date dt, score any F3 contracts on dt
        if dt in ft_dates:
            sub_pids = ft.loc[ft["tip_date"] == dt, "pid"].unique()
            for pid in sub_pids:
                st = states.get(pid)
                if st is None:
                    pr = priors[0]
                    pred_lookup[(dt, pid)] = (pr["toi_mu"], math.sqrt(pr["toi_var"] + R_t), pr["pts_mu"])
                else:
                    t_s, t_v, p_s, p_v, s_s, s_v, pt_s, pt_v, is_d, tm, sea = st
                    pr = priors[is_d]
                    t_pr = phi_t * t_s + (1.0 - phi_t) * pr["toi_mu"]
                    t_vp = (phi_t ** 2) * t_v + Q_t
                    pt_pr = max(phi_pt * pt_s + (1.0 - phi_pt) * pr["pts_mu"], 0.2)
                    pred_lookup[(dt, pid)] = (t_pr, math.sqrt(max(t_vp + R_t, 2.0)), pt_pr)

        # 2. AFTER scoring dt, update states with boxscore outcomes from dt
        if dt in box_by_date:
            for row in box_by_date[dt].itertuples(index=False):
                pid = row.pid
                is_d = int(row.pos_D)
                pr = priors[is_d]
                st = states.get(pid)
                if st is None:
                    t_s, t_v = pr["toi_mu"], pr["toi_var"]
                    p_s, p_v = pr["pp_mu"], pr["pp_var"]
                    s_s, s_v = pr["sog_mu"], pr["sog_var"]
                    pt_s, pt_v = pr["pts_mu"], pr["pts_var"]
                else:
                    t_s, t_v, p_s, p_v, s_s, s_v, pt_s, pt_v, _, _, _ = st
                    t_s = phi_t * t_s + (1.0 - phi_t) * pr["toi_mu"]
                    t_v = (phi_t ** 2) * t_v + Q_t
                    pt_s = phi_pt * pt_s + (1.0 - phi_pt) * pr["pts_mu"]
                    pt_v = (phi_pt ** 2) * pt_v + Q_pt
                yt = float(row.toi)
                if yt >= 1.0:
                    Kt = t_v / (t_v + R_t)
                    t_s = t_s + Kt * (yt - t_s)
                    t_v = max((1.0 - Kt) * t_v, 0.5)
                    w_toi = 16.0 / max(yt, 4.0)
                    Kpt = pt_v / (pt_v + R_pt * w_toi)
                    pt_s = max(pt_s + Kpt * (float(row.points) / yt * 60.0 - pt_s), 0.1)
                    pt_v = max((1.0 - Kpt) * pt_v, 0.02)
                states[pid] = (t_s, t_v, p_s, p_v, s_s, s_v, pt_s, pt_v, is_d, row.team, "2026-27")

    rng = np.random.default_rng(SEED + 99)
    n_f = len(ft)
    p_yes_raw = np.empty(n_f, dtype=np.float64)
    k_pts = np.float32(k_map["player_points"])
    for idx_i, row in enumerate(ft.itertuples(index=False)):
        t_mu, t_sd, pt_mu = pred_lookup[(row.tip_date, row.pid)]
        toi_s = np.clip(rng.normal(t_mu, t_sd, size=N_SIM).astype(np.float32), 2.0, 28.0)
        z_tot = rng.normal(0.0, 0.14, size=N_SIM).astype(np.float32)
        rm = np.float32(pt_mu) * np.exp(z_tot)
        r_d = rng.gamma(shape=k_pts, scale=rm / k_pts).astype(np.float32)
        y_s = rng.poisson(np.clip(np.nan_to_num(toi_s / np.float32(60.0) * r_d, nan=0.5, posinf=50.0, neginf=1e-4), np.float32(1e-4), np.float32(50.0)))
        p_yes_raw[idx_i] = float(np.mean(y_s >= row.threshold))

    p_yes_raw = clip_p(p_yes_raw, eps=5e-4)
    cal_pp = cal_all["player_points"]
    mid_yes = np.where(ft["side"].values == "yes", ft["mid"].values, 1.0 - ft["mid"].values)
    p_b1_recal_yes = pred_b1_recal(np.array(cal_pp["w_b1"]), mid_yes)
    p_comb_yes = pred_b1_recal_plus_model(np.array(cal_pp["w_comb"]), mid_yes, p_yes_raw)

    p_mod_side = np.where(ft["side"].values == "yes", p_yes_raw, 1.0 - p_yes_raw)
    p_b1_mid_side = clip_p(ft["mid"].values)
    p_b1_recal_side = np.where(ft["side"].values == "yes", p_b1_recal_yes, 1.0 - p_b1_recal_yes)
    p_comb_side = np.where(ft["side"].values == "yes", p_comb_yes, 1.0 - p_comb_yes)

    y_ft = ft["y"].values.astype(np.float64)
    g_cl = ft["event"].values
    d_cl = ft["tip_date"].values
    ask_arr = ft["ask"].values.astype(np.float64)
    ceil_fee = kalshi_ceil_fee_vec(ask_arr)
    cont_fee = kalshi_cont_fee_vec(ask_arr)

    roi_table = {}
    for name, p_arr in [("standalone_v2", p_mod_side), ("B1_recal", p_b1_recal_side), ("B1_recal_plus_v2", p_comb_side)]:
        roi_table[name] = {}
        for edge_thr in (0.0, 0.02, 0.05):
            mask = (p_arr - (ask_arr + ceil_fee)) > edge_thr
            if mask.sum() == 0:
                roi_table[name][f"edge_gt_{int(edge_thr*100)}pp"] = {"n": 0}
                continue
            stake_ceil = ask_arr[mask] + ceil_fee[mask]
            prof_ceil = y_ft[mask] - stake_ceil
            stake_cont = ask_arr[mask] + cont_fee[mask]
            prof_cont = y_ft[mask] - stake_cont
            roi_table[name][f"edge_gt_{int(edge_thr*100)}pp"] = {
                "n": int(mask.sum()),
                "hit_rate": round(float(y_ft[mask].mean()), 5),
                "mean_ask": round(float(ask_arr[mask].mean()), 5),
                "ceil_fee_game": cluster_boot_roi(prof_ceil, stake_ceil, g_cl[mask]),
                "ceil_fee_date": cluster_boot_roi(prof_ceil, stake_ceil, d_cl[mask]),
                "cont_fee_game": cluster_boot_roi(prof_cont, stake_cont, g_cl[mask]),
            }

    return {
        "n_total_unique_tickers": int(n_total_ft),
        "n_matched": int(n_matched_ft),
        "n_games": int(ft["event"].nunique()),
        "n_dates": int(ft["tip_date"].nunique()),
        "date_range": [str(ft["tip_date"].min()), str(ft["tip_date"].max())],
        "standalone_v2_vs_B1_mid": eval_pair(p_mod_side, p_b1_mid_side, y_ft, g_cl, d_cl),
        "B1_recal_plus_v2_vs_B1_recal": eval_pair(p_comb_side, p_b1_recal_side, y_ft, g_cl, d_cl),
        "B1_recal_plus_v2_vs_B1_mid": eval_pair(p_comb_side, p_b1_mid_side, y_ft, g_cl, d_cl),
        "real_ask_roi": roi_table,
    }


def run_causality_mutation_test(pg, ta_cols, tb_cols):
    last_dt = pg["date_str"].max()
    tr_mask = (pg["season"] != "2026-27").values
    c2_orig, _ = run_nhl_kalman_c2(pg, tr_mask, ta_cols, tb_cols)

    pg_mut = pg.copy()
    mut_mask = (pg_mut["date_str"] == last_dt)
    for col in ["opportunity", "pp_toi", "sog", "points"]:
        pg_mut.loc[mut_mask, col] = 999.0
    c2_mut, _ = run_nhl_kalman_c2(pg_mut, tr_mask, ta_cols, tb_cols)

    idx = mut_mask.values
    max_diff = 0.0
    for col in ["c2_toi_mu", "c2_toi_sd", "c2_pp_mu", "c2_sog60_mu", "c2_pts60_mu"]:
        d = float(np.max(np.abs(c2_orig.loc[idx, col].values - c2_mut.loc[idx, col].values)))
        max_diff = max(max_diff, d)
    assert max_diff == 0.0, f"NHL CAUSALITY MUTATION FAILED: {max_diff}"
    return {"last_date": str(last_dt), "n_mutated_pg": int(mut_mask.sum()), "max_diff": max_diff}


def main():
    t0 = time.time()
    print("[NHL v2] Loading historical data...")
    pg, cdf, ta_cols, tb_cols = load_nhl_historical()
    print(f"[NHL v2] Loaded {len(pg)} skater-games, {len(cdf)} contracts, RSS={peak_rss_mb()} MB")

    mut_res = run_causality_mutation_test(pg, ta_cols, tb_cols)
    print(f"[NHL v2] Causality mutation check PASSED: {mut_res}")

    folds = [
        ("F1_2425", ["2023-24"], "2024-25"),
        ("F2_2526", ["2023-24", "2024-25"], "2025-26"),
        ("F2b_2627_early", ["2023-24", "2024-25", "2025-26"], "2026-27"),
    ]

    out = {
        "sport": "NHL",
        "n_skater_games": int(len(pg)),
        "n_contracts": int(len(cdf)),
        "n_ta_cols": len(ta_cols),
        "n_tb_cols": len(tb_cols),
        "causality_mutation": mut_res,
        "folds": {},
    }
    pvals_family = {}

    for fname, tr_seasons, te_season in folds:
        print(f"[NHL v2] Running fold {fname} (train={tr_seasons} -> test={te_season})...")
        pg_tr_mask = pg["season"].isin(tr_seasons).values
        c2_df, _ = run_nhl_kalman_c2(pg, pg_tr_mask, ta_cols, tb_cols)

        sub = cdf[cdf["season"].isin(tr_seasons + [te_season])].copy().reset_index(drop=True)
        mc_cols = ["gid", "pid", "ta_nhl_toi_std10", "ta_nhl_close_p_ml", "tb_nhl_opp_pens_taken_proxy",
                   "ta_nhl_top_x_eng_script", "ta_nhl_dog_x_own_pull_secs"]
        sub = sub.merge(c2_df, on=["gid", "pid"], how="inner")
        sub = sub.merge(pg[mc_cols], on=["gid", "pid"], how="inner")

        is_tr = sub["season"].isin(tr_seasons).values
        is_te = (sub["season"] == te_season).values

        k_map = fit_nhl_dispersion(sub.loc[is_tr])
        sub["p_v2"] = simulate_c1_nhl(sub, k_map, seed=SEED)

        cal_v2 = fit_per_market_calibrators(sub.loc[is_tr], "market", "market_p", "p_v2", "y", l2_res=10.0)
        te = sub.loc[is_te].reset_index(drop=True)
        p_b1_recal, p_b1_plus_v2 = apply_per_market_calibrators(te, "market", "market_p", "p_v2", cal_v2)

        y_te = te["y"].values.astype(np.float64)
        p_b1_raw = clip_p(te["market_p"].values)
        g_cl = te["gid"].values
        d_cl = te["date_str"].values

        fold_res = {
            "n_train": int(is_tr.sum()),
            "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()),
            "n_dates": int(te["date_str"].nunique()),
            "k_v2": {k: round(v, 3) for k, v in k_map.items()},
            "calibrators_v2": cal_v2,
            "standalone_v2_vs_B1_raw": eval_pair(te["p_v2"].values, p_b1_raw, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_recal": eval_pair(p_b1_plus_v2, p_b1_recal, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_raw": eval_pair(p_b1_plus_v2, p_b1_raw, y_te, g_cl, d_cl),
            "per_market_vs_B1_recal": {},
        }
        for mkt, idx in te.groupby("market").groups.items():
            idx = np.asarray(idx)
            fold_res["per_market_vs_B1_recal"][str(mkt)] = eval_pair(
                p_b1_plus_v2[idx], p_b1_recal[idx], y_te[idx], g_cl[idx], d_cl[idx]
            )

        pvals_family[f"{fname}_brier_game"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["brier_game"]["p_one"]
        pvals_family[f"{fname}_ll_game"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["ll_game"]["p_one"]
        pvals_family[f"{fname}_brier_date"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["brier_date"]["p_one"]
        pvals_family[f"{fname}_ll_date"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["ll_date"]["p_one"]

        out["folds"][fname] = fold_res
        print(
            f"[NHL v2] {fname}: B1_recal+v2 vs B1_recal dBrier={fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['delta']:+.6f} "
            f"CI={fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_lo']:+.6f},{fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_hi']:+.6f} "
            f"dLL={fold_res['B1_recal_plus_v2_vs_B1_recal']['ll_game']['delta']:+.6f} RSS={peak_rss_mb()} MB"
        )
        del sub, te, c2_df
        gc.collect()

    print("[NHL v2] Fitting frozen 2023-24..2026-10-20 model for ZERO-REFIT F3 Dec 3-21 Kalshi asks...")
    all_tr = np.ones(len(pg), dtype=bool)
    c2_all, c2_models = run_nhl_kalman_c2(pg, all_tr, ta_cols, tb_cols)
    mc_cols = ["gid", "pid", "ta_nhl_toi_std10", "ta_nhl_close_p_ml", "tb_nhl_opp_pens_taken_proxy",
               "ta_nhl_top_x_eng_script", "ta_nhl_dog_x_own_pull_secs"]
    sub_all = cdf.merge(c2_all, on=["gid", "pid"], how="inner").merge(pg[mc_cols], on=["gid", "pid"], how="inner")
    k_all = fit_nhl_dispersion(sub_all)
    sub_all["p_v2"] = simulate_c1_nhl(sub_all, k_all, seed=SEED)
    cal_all = fit_per_market_calibrators(sub_all, "market", "market_p", "p_v2", "y", l2_res=10.0)
    del sub_all, c2_all
    gc.collect()

    f3_res = run_f3_kalshi_nhl(c2_models, k_all, cal_all)
    out["F3_kalshi_real_asks_dec3_21"] = f3_res
    pvals_family["F3_brier_game"] = f3_res["B1_recal_plus_v2_vs_B1_recal"]["brier_game"]["p_one"]
    pvals_family["F3_ll_game"] = f3_res["B1_recal_plus_v2_vs_B1_recal"]["ll_game"]["p_one"]
    pvals_family["F3_brier_date"] = f3_res["B1_recal_plus_v2_vs_B1_recal"]["brier_date"]["p_one"]
    pvals_family["F3_ll_date"] = f3_res["B1_recal_plus_v2_vs_B1_recal"]["ll_date"]["p_one"]

    print(
        f"[NHL v2] F3 Kalshi Dec 3-21 (n={f3_res['n_matched']}/{f3_res['n_total_unique_tickers']}): "
        f"B1_recal+v2 vs B1_recal dBrier={f3_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['delta']:+.6f} "
        f"CI={f3_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_lo']:+.6f},{f3_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_hi']:+.6f} "
        f"RSS={peak_rss_mb()} MB"
    )

    out["multiplicity_nhl"] = adjust_bh_holm(pvals_family)
    out["peak_rss_mb"] = peak_rss_mb()
    out["runtime_sec"] = round(time.time() - t0, 2)

    out_path = os.path.join(OUT_DIR, "nhl_results.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"[NHL v2] DONE in {out['runtime_sec']}s, peak RSS={out['peak_rss_mb']} MB -> {out_path}")


if __name__ == "__main__":
    main()
