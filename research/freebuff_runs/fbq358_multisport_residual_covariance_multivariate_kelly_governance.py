#!/usr/bin/env python3
"""FBQ-358: Out-of-sample residual covariance matrix (within-game, within-sport
cross-game, cross-sport) for Multivariate Kelly sizing on multi-sport edge
streams (FBQ-336 S1+S2+S3 + FBQ-320 S4).

Research only. Read-only inputs only. No SQLite writes, no bets/APIs/secrets,
no live processes touched, no raw prediction dumps written, no git push.
All outputs inside research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp

HERE = Path("/workspace/master-betting/research/freebuff_runs")
BAD_MD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NFL"]
SP = {s: i for i, s in enumerate(SPORTS)}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SEED = 3582026
B = 1000
N_PATHS = 2000
BLOCK_LEN = 5
KELLY_FRAC = 0.25
B0_GRID = [10.0, 50.0, 100.0, 500.0]
SPORT_CAP_FRAC = 0.05
TOTAL_CAP_FRAC = 0.15
S4_H = 0.9660  # FBQ-320 primary K=3 empirical RFQ haircut

PREFIX = "fbq358_multisport_residual_covariance_multivariate_kelly_governance"
OUT_JSON = HERE / f"{PREFIX}.json"
OUT_MD = HERE / f"{PREFIX}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
T0 = time.time()


def log(msg):
    print(f"[FBQ-358 {time.time() - T0:7.1f}s] {msg}", flush=True)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def bootstrap_p_two_sided(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return 1.0
    lo = float(np.mean(v <= 0))
    hi = float(np.mean(v >= 0))
    return float(np.clip(2.0 * min(lo, hi), 1.0 / len(v), 1.0))


def bh_holm(tests):
    if not tests:
        return []
    p = np.array([max(min(float(t.get("p", 1.0)), 1.0), 0.0) for t in tests], float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        q[i] = min(prev, p[i] * m / (rank + 1))
        prev = q[i]
    q = np.clip(q, 0.0, 1.0)
    ph = np.empty(m)
    run = 0.0
    for rank in range(m):
        i = order[rank]
        run = max(run, min(1.0, p[i] * (m - rank)))
        ph[i] = run
    return [dict(id=t["id"], p=float(p[i]), q_bh=float(q[i]), p_holm=float(ph[i]),
                 bh_sig_05=bool(q[i] <= 0.05), holm_sig_05=bool(ph[i] <= 0.05))
            for i, t in enumerate(tests)]


def load_parent(name):
    path = HERE / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Residual covariance blocks from deduped legs (FBQ-333 dedupe rule)
# ---------------------------------------------------------------------------
def load_legs_dedup():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "line",
            "side", "fair", "hit"]
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    n_raw = len(df)
    df = df[df.sport.isin(SPORTS)].copy()
    df["date"] = df["date"].astype(str)
    md = df["date"].str.slice(5, 10)
    n_excl = int(md.isin(BAD_MD).sum())
    df = df[~md.isin(BAD_MD)].copy()
    df["_pref"] = (df["side"] != "YES").astype(int)
    df = df.sort_values(["gid", "player_key", "market", "line", "_pref"])
    df = df.drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy()
    df["e"] = (df["hit"].astype(float) - df["fair"].astype(float)).astype(float)
    df = df[np.isfinite(df["e"]) & df["hit"].notna() & df["fair"].notna()].copy()
    audit = {
        "rows_raw": int(n_raw),
        "rows_excluded_nov28_29": int(n_excl),
        "rows_deduped_by_sport": {s: int((df.sport == s).sum()) for s in SPORTS},
        "dedupe_rule": "one row per (gid, player_key, market, line); prefer side=YES when a mirrored YES/NO pair exists",
    }
    return df, audit


def date_cell_stats(df):
    """Per (date, sport) sufficient stats plus per-date-sport same-gid sums."""
    D_dates = np.array(sorted(df["date"].unique()))
    dmap = {d: i for i, d in enumerate(D_dates)}
    D = len(D_dates)
    n_ds = np.zeros((D, 3))
    S_ds = np.zeros((D, 3))
    Q_ds = np.zeros((D, 3))
    gid_agg = df.groupby(["date", "sport", "gid"], sort=False).agg(
        n=("e", "size"), S=("e", "sum"), Q=("e", lambda v: float((v * v).sum()))).reset_index()
    gid_agg["di"] = gid_agg["date"].map(dmap).values
    gid_agg["si"] = gid_agg["sport"].map(SP).values
    n_ds = np.zeros((D, 3))
    S_ds = np.zeros((D, 3))
    Q_ds = np.zeros((D, 3))
    G2_ds = np.zeros((D, 3))
    Gnn_ds = np.zeros((D, 3))
    for di, si, n, S, Q in zip(gid_agg["di"], gid_agg["si"], gid_agg["n"], gid_agg["S"], gid_agg["Q"]):
        n_ds[di, si] += n
        S_ds[di, si] += S
        Q_ds[di, si] += Q
        G2_ds[di, si] += S * S
        Gnn_ds[di, si] += n * (n - 1)
    # coarse date cells (for date bootstrap)
    cell = dict(n=n_ds, S=S_ds, Q=Q_ds, G2=G2_ds, Gnnp=Gnn_ds + n_ds)
    # gid table (for gid bootstrap)
    gtab = dict(n=gid_agg["n"].to_numpy(float),
                S=gid_agg["S"].to_numpy(float),
                Q=gid_agg["Q"].to_numpy(float),
                col=(gid_agg["di"].to_numpy(int) * 3 + gid_agg["si"].to_numpy(int)))
    return dict(dates=D_dates, D=D, cell=cell, gtab=gtab)


def compute_rhos(n, S, Q, G2, Gnnp):
    """n,S,Q,G2,Gnnp: arrays (...,D,3)  (or (D,3) for point)."""
    n = np.asarray(n, float)
    S = np.asarray(S, float)
    Q = np.asarray(Q, float)
    G2 = np.asarray(G2, float)
    Gnnp = np.asarray(Gnnp, float)
    ntot = n.sum(axis=(-2, -1))
    qtot = Q.sum(axis=(-2, -1))
    var = np.where(ntot > 0, qtot / np.maximum(ntot, 1e-12), np.nan)
    sg_num = (G2 - Q).sum(axis=(-2, -1))
    sg_den = (Gnnp - n).sum(axis=(-2, -1))
    rho_sg = np.where(sg_den > 0, (sg_num / np.maximum(sg_den, 1e-12)) / var, np.nan)
    ss_num = (S * S - G2).sum(axis=(-2, -1))
    ss_den = (n * n - Gnnp).sum(axis=(-2, -1))
    rho_ss = np.where(ss_den > 0, (ss_num / np.maximum(ss_den, 1e-12)) / var, np.nan)
    out = {"same_game": rho_sg, "same_sport": rho_ss}
    for si, spn in enumerate(SPORTS):
        ns = n[..., si]; Ss = S[..., si]; Qs = Q[..., si]
        G2s = G2[..., si]; Gns = Gnnp[..., si]
        v = Qs.sum(axis=-1) / np.maximum(ns.sum(axis=-1), 1e-12)
        num = (Ss * Ss - G2s).sum(axis=-1)
        den = (ns * ns - Gns).sum(axis=-1)
        out["same_sport_" + spn] = np.where(den > 0, (num / np.maximum(den, 1e-12)) / v, np.nan)
    ws_num = (S * S - Q).sum(axis=(-2, -1))
    ws_den = (n * n - n).sum(axis=(-2, -1))
    out["within_sport"] = np.where(ws_den > 0, (ws_num / np.maximum(ws_den, 1e-12)) / var, np.nan)
    for si, spn in enumerate(SPORTS):
        ns = n[..., si]; Ss = S[..., si]; Qs = Q[..., si]
        v = Qs.sum(axis=-1) / np.maximum(ns.sum(axis=-1), 1e-12)
        num = (Ss * Ss - Qs).sum(axis=-1)
        den = (ns * ns - ns).sum(axis=-1)
        out["within_sport_" + spn] = np.where(den > 0, (num / np.maximum(den, 1e-12)) / v, np.nan)
    cnum = 0.0
    cden = 0.0
    for a, b in [(0, 1), (0, 2), (1, 2)]:
        cnum = cnum + (S[..., a] * S[..., b]).sum(axis=-1)
        cden = cden + (n[..., a] * n[..., b]).sum(axis=-1)
    out["cross_sport"] = np.where(cden > 0, (cnum / np.maximum(cden, 1e-12)) / var, np.nan)
    return out


def fit_cov_blocks(df_train, seed):
    st = date_cell_stats(df_train)
    D = st["D"]
    cell = st["cell"]
    # point
    pt = compute_rhos(cell["n"], cell["S"], cell["Q"], cell["G2"], cell["Gnnp"])
    keys = ["same_game", "same_sport", "same_sport_NBA", "same_sport_NHL",
            "same_sport_NFL", "within_sport", "within_sport_NBA", "within_sport_NHL",
            "within_sport_NFL", "cross_sport"]
    point = {k: float(pt[k]) for k in keys}

    # ---- date-cluster bootstrap ----
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    W = np.zeros((B, D), dtype=np.float64)
    np.add.at(W, (np.repeat(np.arange(B), D), idx.ravel()), 1.0)
    Wc = W[:, :, None]
    n_b = Wc * cell["n"][None]
    S_b = Wc * cell["S"][None]
    Q_b = Wc * cell["Q"][None]
    G2_b = (Wc ** 2) * cell["G2"][None]
    Gnnp_b = (Wc ** 2) * cell["Gnnp"][None]
    db = compute_rhos(n_b, S_b, Q_b, G2_b, Gnnp_b)

    # ---- gid-cluster bootstrap ----
    gtab = st["gtab"]
    G = len(gtab["n"])
    K = D * 3
    rows = np.arange(G)
    cols = gtab["col"]
    M_n = sp.csr_matrix((gtab["n"], (rows, cols)), shape=(G, K))
    M_S = sp.csr_matrix((gtab["S"], (rows, cols)), shape=(G, K))
    M_Q = sp.csr_matrix((gtab["Q"], (rows, cols)), shape=(G, K))
    M_n2 = sp.csr_matrix((gtab["n"] ** 2, (rows, cols)), shape=(G, K))
    M_S2 = sp.csr_matrix((gtab["S"] ** 2, (rows, cols)), shape=(G, K))
    rng2 = np.random.default_rng(seed + 71)
    gb_acc = {k: [] for k in keys}
    chunk = 100
    for c0 in range(0, B, chunk):
        c1 = min(B, c0 + chunk)
        cc = c1 - c0
        gidx = rng2.integers(0, G, size=(cc, G))
        Wg = np.zeros((cc, G), dtype=np.float64)
        np.add.at(Wg, (np.repeat(np.arange(cc), G), gidx.ravel()), 1.0)
        Wg2 = Wg * Wg
        n_g = np.asarray(Wg @ M_n)
        S_g = np.asarray(Wg @ M_S)
        Q_g = np.asarray(Wg @ M_Q)
        G2_g = np.asarray(Wg2 @ M_S2)
        Gnnp_g = np.asarray(Wg2 @ M_n2)
        rb = compute_rhos(n_g.reshape(cc, D, 3), S_g.reshape(cc, D, 3),
                          Q_g.reshape(cc, D, 3), G2_g.reshape(cc, D, 3),
                          Gnnp_g.reshape(cc, D, 3))
        for k in keys:
            gb_acc[k].append(np.asarray(rb[k], float))
    gb = {k: np.concatenate(gb_acc[k]) for k in keys}

    # ---- Ledoit-Wolf / empirical-Bayes shrinkage of block correlations toward 0 ----
    shrunk = {}
    detail = {}
    for k in keys:
        dv = db[k]
        gv = gb[k]
        p = point[k]
        se_d = float(np.nanstd(dv, ddof=1))
        se_g = float(np.nanstd(gv, ddof=1))
        lam_d = float(np.clip(se_d ** 2 / max(p ** 2 + se_d ** 2, 1e-12), 0.0, 1.0))
        lam_g = float(np.clip(se_g ** 2 / max(p ** 2 + se_g ** 2, 1e-12), 0.0, 1.0))
        shrunk[k] = float((1.0 - lam_d) * p)
        detail[k] = dict(
            point=p,
            date_ci95=[float(np.nanpercentile(dv, 2.5)), float(np.nanpercentile(dv, 97.5))],
            gid_ci95=[float(np.nanpercentile(gv, 2.5)), float(np.nanpercentile(gv, 97.5))],
            se_date=se_d, se_gid=se_g,
            lw_lambda_date=lam_d, lw_lambda_gid=lam_g,
            shrunk_date=shrunk[k], shrunk_gid=float((1.0 - lam_g) * p),
            p_date=bootstrap_p_two_sided(dv),
            p_gid=bootstrap_p_two_sided(gv),
        )
    # gap: same_sport pooled minus cross_sport
    gap_d = db["same_sport"] - db["cross_sport"]
    gap_g = gb["same_sport"] - gb["cross_sport"]
    gap_point = point["same_sport"] - point["cross_sport"]
    detail["same_sport_minus_cross"] = dict(
        point=float(gap_point),
        date_ci95=[float(np.nanpercentile(gap_d, 2.5)), float(np.nanpercentile(gap_d, 97.5))],
        gid_ci95=[float(np.nanpercentile(gap_g, 2.5)), float(np.nanpercentile(gap_g, 97.5))],
        p_date=bootstrap_p_two_sided(gap_d),
        p_gid=bootstrap_p_two_sided(gap_g),
    )
    wgap_d = db["within_sport"] - db["cross_sport"]
    wgap_g = gb["within_sport"] - gb["cross_sport"]
    detail["within_sport_minus_cross"] = dict(
        point=float(point["within_sport"] - point["cross_sport"]),
        date_ci95=[float(np.nanpercentile(wgap_d, 2.5)), float(np.nanpercentile(wgap_d, 97.5))],
        gid_ci95=[float(np.nanpercentile(wgap_g, 2.5)), float(np.nanpercentile(wgap_g, 97.5))],
        p_date=bootstrap_p_two_sided(wgap_d),
        p_gid=bootstrap_p_two_sided(wgap_g),
    )
    detail["_n_dates"] = int(D)
    detail["_n_gids"] = int(G)
    detail["_n_legs"] = int(len(df_train))
    return dict(point=point, shrunk=shrunk, detail=detail)


# ---------------------------------------------------------------------------
# 2. Reconstruct verified streams S1 (S1+S2+S3 from FBQ-336) and S4 (FBQ-320)
# ---------------------------------------------------------------------------
def build_streams():
    log("loading FBQ-336 parent module and rebuilding S1/S2/S3")
    m336 = load_parent("fbq336_multi_stream_two_phase_10_to_1m_escape_engine.py")
    log("loading FBQ-320 parent module and rebuilding S4")
    m320 = load_parent("fbq320_nhl_focused_preregistered_same_team_points_no_shutout_stacks.py")

    s1, a1 = m336.build_stream1()
    log("S1 built")
    s2, a2 = m336.build_stream2()
    log("S2 built")
    s3, a3 = m336.build_stream3()
    log("S3 built")

    # S4: FBQ-320 line0.5_K3_all (deployable-fix cell)
    c320 = m320.load_team_points()
    # enforce Nov 28-29 exclusion across all seasons (FBQ-320 only had 2026 dates)
    md = c320["date"].astype(str).str.slice(5, 10)
    c320 = c320[~md.isin(BAD_MD)].copy()
    st4 = m320.build_stacks(c320, 0.5, 3)
    if len(st4):
        st4 = st4[st4["reg_all"]].copy()
        md4 = st4["date"].astype(str).str.slice(5, 10)
        st4 = st4[~md4.isin(BAD_MD)].copy()

    out = {}
    s4_meta = {"H": S4_H, "cell": "line0.5_K3_all", "train_lift": {}}
    for fn in ["F1", "F2"]:
        frames = []
        # S1: gap_q90_replace_3.95c primary
        d1 = s1[fn]
        ask = np.clip(d1["p_entry"].to_numpy(float) + 0.0395, 0.01, 0.99)
        p1 = d1["p_low"].to_numpy(float)
        c_t = ask + taker_fee(ask)
        c_m = ask + maker_fee(ask)
        f1 = pd.DataFrame({
            "stream": "S1", "sport": "NFL", "date": d1["date"].astype(str).to_numpy(),
            "gid": d1["gid"].astype(str).to_numpy(), "price": ask,
            "cost_taker": c_t, "cost_maker": c_m, "p": p1,
            "p_kelly": d1["p_iso"].to_numpy(float),
            "hit": d1["hit"].to_numpy(float), "score": p1 - c_t,
        })
        f1 = f1[f1["score"] >= 0.0].copy()
        frames.append(f1)
        # S2: markup 0.00 primary
        d2 = s2[fn]
        ask2 = np.clip(d2["ask"].to_numpy(float), 0.01, 0.99)
        p2 = d2["p_model"].to_numpy(float)
        c_t2 = ask2 + taker_fee(ask2)
        c_m2 = ask2 + maker_fee(ask2)
        f2 = pd.DataFrame({
            "stream": "S2", "sport": d2["sport"].astype(str).to_numpy(),
            "date": d2["date"].astype(str).to_numpy(), "gid": d2["gid"].astype(str).to_numpy(),
            "price": ask2, "cost_taker": c_t2, "cost_maker": c_m2,
            "p": p2, "p_kelly": p2, "hit": d2["hit"].to_numpy(float),
            "score": p2 - c_t2,
        })
        f2 = f2[f2["score"] > 0.0].copy()
        frames.append(f2)
        # S3: H=0.7705 primary
        d3 = s3[fn]
        if len(d3):
            price3 = np.clip(d3["prod_ask"].to_numpy(float) / 0.7705, 0.01, 0.99)
            p3 = np.clip(d3["prod_p"].to_numpy(float) * d3["lift_train"].to_numpy(float),
                         1e-6, 0.9999)
            c_t3 = price3 + taker_fee(price3)
            c_m3 = price3 + maker_fee(price3)
            f3 = pd.DataFrame({
                "stream": "S3", "sport": "NBA", "date": d3["date"].astype(str).to_numpy(),
                "gid": d3["gid"].astype(str).to_numpy(), "price": price3,
                "cost_taker": c_t3, "cost_maker": c_m3, "p": p3,
                "p_kelly": p3, "hit": d3["hit"].to_numpy(float), "score": p3 - c_t3,
            })
            f3 = f3[f3["score"] > 0.0].copy()
            frames.append(f3)
        # S4: FBQ-320 main line0.5_K3_all; correlation-lift probability fitted on train seasons only
        if len(st4):
            fv_meta = [f for f in FOLDS if f["name"] == fn][0]
            tr4 = st4[st4["season"].astype(str).isin(fv_meta["train"])]
            lift4 = float(tr4["y_joint"].mean() / max(tr4["prod_m_row"].mean(), 1e-9)) if len(tr4) else 1.0
            s4_meta["train_lift"][fn] = lift4
            d4 = st4[st4["season"].astype(str) == fv_meta["test"]].copy()
            if len(d4):
                price4 = np.clip(d4["prod_ask"].to_numpy(float) / S4_H, 0.01, 0.99)
                p4 = np.clip(d4["prod_m_row"].to_numpy(float) * lift4, 1e-6, 0.9999)
                c_t4 = price4 + taker_fee(price4)
                c_m4 = price4 + maker_fee(price4)
                f4 = pd.DataFrame({
                    "stream": "S4", "sport": "NHL", "date": d4["date"].astype(str).to_numpy(),
                    "gid": d4["gid"].astype(str).to_numpy(), "price": price4,
                    "cost_taker": c_t4, "cost_maker": c_m4, "p": p4,
                    "p_kelly": p4, "hit": d4["y_joint"].to_numpy(float),
                    "score": p4 - c_t4,
                })
                f4 = f4[f4["score"] > 0.0].copy()
                frames.append(f4)
        out[fn] = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        log(f"{fn} stream tickets total={len(out[fn])} by stream=" +
            str(out[fn]["stream"].value_counts().to_dict()))
    return out, {"S1": a1, "S2": a2, "S3": a3, "S4": s4_meta}


def cluster_boot_roi(profit, cost, clusters, seed, B_=B):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or np.nansum(cost) <= 0:
        return dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    cl = np.asarray(clusters).astype(str)
    g = pd.DataFrame({"cl": cl, "p": profit, "c": cost}).groupby("cl", sort=False).sum().to_numpy(float)
    nc = len(g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B_, nc))
    sums = g[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    rb = sums[:, 0] / den
    rb = rb[np.isfinite(rb)]
    roi = float(np.nansum(profit) / np.nansum(cost))
    if len(rb) == 0:
        return dict(roi=roi, ci=[None, None], p=1.0, n=int(len(profit)), n_clusters=int(nc))
    return dict(roi=roi,
                ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p=bootstrap_p_two_sided(rb),
                n=int(len(profit)), n_clusters=int(nc))


def stream_audit(tickets, tests):
    out = {}
    for fn in ["F1", "F2"]:
        d = tickets[fn]
        out[fn] = {}
        for st in ["S1", "S2", "S3", "S4"]:
            x = d[d["stream"] == st]
            if len(x) == 0:
                out[fn][st] = dict(n=0)
                continue
            roi_t = cluster_boot_roi(x["hit"] - x["cost_taker"], x["cost_taker"], x["gid"],
                                     seed=SEED + hash((fn, st, "gt")) % 9973)
            roi_m = cluster_boot_roi(x["hit"] - x["cost_maker"], x["cost_maker"], x["gid"],
                                     seed=SEED + hash((fn, st, "gm")) % 9973)
            # date-clustered ROI too
            roi_td = cluster_boot_roi(x["hit"] - x["cost_taker"], x["cost_taker"], x["date"],
                                      seed=SEED + hash((fn, st, "dt")) % 9973)
            out[fn][st] = dict(
                n=int(len(x)), n_dates=int(x["date"].nunique()),
                n_gids=int(x["gid"].nunique()),
                mean_price=float(x["price"].mean()),
                mean_p=float(x["p"].mean()),
                hit_rate=float(x["hit"].mean()),
                roi_taker=roi_t["roi"], roi_taker_gid_ci95=roi_t["ci"],
                roi_taker_date_ci95=roi_td["ci"],
                roi_taker_p_gid=roi_t["p"], roi_taker_p_date=roi_td["p"],
                roi_maker=roi_m["roi"], roi_maker_gid_ci95=roi_m["ci"],
                roi_maker_p_gid=roi_m["p"],
                mean_score=float(x["score"].mean()),
            )
            tests.append(dict(id=f"stream|{fn}|{st}|roi_taker|gid", p=roi_t["p"]))
            tests.append(dict(id=f"stream|{fn}|{st}|roi_taker|date", p=roi_td["p"]))
    return out


# ---------------------------------------------------------------------------
# 3. Per-date asset universe and sizing methods A/B/C
# ---------------------------------------------------------------------------
def make_path_dates(n_dates, N, days, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(days / block))
    starts = rng.integers(0, n_dates, size=(N, n_blocks))
    offsets = np.arange(block)[None, None, :]
    seq = ((starts[:, :, None] + offsets) % n_dates).reshape(N, n_blocks * block)[:, :days]
    return seq.astype(np.int32)


def long_only_solve(Sigma, mu):
    a = len(mu)
    f = np.zeros(a)
    active = np.where(mu > 0)[0]
    if len(active) == 0:
        return f
    for _ in range(a + 1):
        if len(active) == 0:
            break
        sub = Sigma[np.ix_(active, active)]
        m = mu[active]
        try:
            sol = np.linalg.solve(sub, m)
        except Exception:
            sol = np.linalg.lstsq(sub, m, rcond=None)[0]
        if np.all(sol >= 0):
            f[active] = sol
            break
        drop = active[int(np.argmin(sol))]
        active = active[active != drop]
    return f


def build_asset_universe(tickets_fn, cov_blocks, seed):
    """Top-1 positive-edge ticket per stream per date -> (D,4) arrays sorted by score."""
    streams = ["S1", "S2", "S3", "S4"]
    d = tickets_fn.copy()
    # top-1 per stream/date by score desc, tie-break gid
    d = d.sort_values(["stream", "date", "score", "gid"], ascending=[True, True, False, True])
    top = d.drop_duplicates(["stream", "date"], keep="first").copy()
    dates = np.array(sorted(top["date"].astype(str).unique()))
    D = len(dates)
    dmap = {dt: i for i, dt in enumerate(dates)}
    sidx = {s: i for i, s in enumerate(streams)}
    recs = {dt: [] for dt in dates}
    for _, r in top.iterrows():
        recs[str(r["date"])].append(r)

    # shrinkage correlations (date bootstrap primary)
    shr = cov_blocks["shrunk"]
    rho_sg = shr["same_game"]
    rho_cross = shr["cross_sport"]
    rho_ss = {s: shr.get("same_sport_" + s, shr["same_sport"]) for s in SPORTS}
    rho_ss_pool = shr["same_sport"]

    costT = np.zeros((D, 4))
    costM = np.zeros((D, 4))
    p_arr = np.zeros((D, 4))
    hit_arr = np.zeros((D, 4))
    stream_arr = np.full((D, 4), -1, dtype=int)
    sport_arr = np.full((D, 4), -1, dtype=int)
    gid_arr = np.full((D, 4), "", dtype=object)
    fracs = {m: {fee: np.zeros((D, 4)) for fee in ["taker", "maker"]}
             for m in ["A", "B", "C"]}

    for dt in dates:
        di = dmap[dt]
        rows = sorted(recs[dt], key=lambda r: (-float(r["score"]), str(r["gid"])))
        a = len(rows)
        if a == 0:
            continue
        ps = np.array([float(r["p"]) for r in rows])
        cT = np.array([float(r["cost_taker"]) for r in rows])
        cM = np.array([float(r["cost_maker"]) for r in rows])
        hs = np.array([float(r["hit"]) for r in rows])
        sps = [str(r["sport"]) for r in rows]
        gs = [str(r["gid"]) for r in rows]
        sts = [sidx[str(r["stream"])] for r in rows]
        # structured shrinkage correlation matrix
        R = np.eye(a)
        for j in range(a):
            for k in range(j + 1, a):
                if sps[j] == sps[k]:
                    if gs[j] == gs[k]:
                        c = rho_sg
                    else:
                        c = rho_ss.get(sps[j], rho_ss_pool)
                else:
                    c = rho_cross
                if not np.isfinite(c):
                    c = 0.0
                c = float(np.clip(c, -0.95, 0.95))
                R[j, k] = c
                R[k, j] = c
        w, v = np.linalg.eigh(R)
        w = np.clip(w, 1e-6, None)
        R = (v * w) @ v.T
        dg = np.sqrt(np.maximum(np.diag(R), 1e-12))
        R = R / np.outer(dg, dg)
        R = 0.5 * (R + R.T)
        for j in range(a):
            costT[di, j] = cT[j]
            costM[di, j] = cM[j]
            p_arr[di, j] = ps[j]
            hit_arr[di, j] = hs[j]
            stream_arr[di, j] = sts[j]
            sport_arr[di, j] = SP.get(sps[j], -1)
            gid_arr[di, j] = gs[j]
        for fee, cc in [("taker", cT), ("maker", cM)]:
            sd = np.sqrt(np.maximum(ps * (1.0 - ps), 1e-12)) / cc
            Sigma = R * np.outer(sd, sd)
            mu = (ps - cc) / cc
            diag = np.maximum(np.diag(Sigma), 1e-12)
            fA = KELLY_FRAC * np.maximum(mu, 0.0) / diag
            # B: sport-cap heuristic (independent Kelly then per-sport and total cap)
            fB = fA.copy()
            for spn in SPORTS:
                msk = np.array([s == spn for s in sps])
                tot_sp = float(fB[msk].sum())
                if tot_sp > SPORT_CAP_FRAC:
                    fB[msk] *= SPORT_CAP_FRAC / tot_sp
            if float(fB.sum()) > TOTAL_CAP_FRAC:
                fB *= TOTAL_CAP_FRAC / float(fB.sum())
            # C: correlation-adjusted multivariate Kelly
            fC_raw = long_only_solve(Sigma, np.maximum(mu, 0.0))
            fC = KELLY_FRAC * np.maximum(fC_raw, 0.0)
            if float(fC.sum()) > 1.0:
                fC *= 1.0 / float(fC.sum())
            fracs["A"][fee][di, :a] = fA
            fracs["B"][fee][di, :a] = fB
            fracs["C"][fee][di, :a] = fC
    universe = dict(
        dates=dates, D=D,
        cost={"taker": costT, "maker": costM},
        p=p_arr, hit=hit_arr, stream=stream_arr, sport=sport_arr, gid=gid_arr,
        fracs=fracs,
    )
    return universe


# ---------------------------------------------------------------------------
# 4. Paired date-block path simulation
# ---------------------------------------------------------------------------
def simulate_paths(universe, frac, cost, N=N_PATHS, horizon=None, seed=SEED):
    D = universe["D"]
    days = D if horizon is None else horizon
    path_dates = make_path_dates(D, N, days, block=BLOCK_LEN, seed=seed)
    hit = universe["hit"]
    frac_t = frac
    W = None
    return path_dates, hit


def run_simulation(universe, path_dates, method, fee, B0, seed):
    D = universe["D"]
    N, T = path_dates.shape
    frac = universe["fracs"][method][fee]
    cost = universe["cost"][fee]
    hit = universe["hit"]
    W = np.full(N, float(B0))
    peak = W.copy()
    maxdd = np.zeros(N)
    ruined = np.zeros(N, dtype=bool)
    sum_r = np.zeros(N)
    sum_r2 = np.zeros(N)
    prevW = W.copy()
    for t in range(T):
        di = path_dates[:, t]
        f = frac[di]
        c = cost[di]
        h = hit[di]
        desired = f * W[:, None]
        for j in range(4):
            cj = c[:, j]
            bj = (desired[:, j] > 1e-12) & (cj > 0) & (W >= cj)
            safe = np.where(cj > 0, cj, 1.0)
            n = np.floor(desired[:, j] / safe)
            n = np.where(bj & (n < 1.0), 1.0, n)
            n = np.minimum(n, np.floor(W / safe))
            n = np.where(bj, n, 0.0)
            pay = n * cj
            W = W - pay + n * h[:, j]
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, (peak - W) / np.maximum(peak, 1e-12), 0.0)
        maxdd = np.maximum(maxdd, dd)
        ruined |= (W < 1.0)
        rr = np.log(np.maximum(W, 0.01) / np.maximum(prevW, 0.01))
        sum_r += rr
        sum_r2 += rr * rr
        prevW = W.copy()
    growth = np.log(np.maximum(W, 0.01) / float(B0)) / max(T, 1)
    mr = sum_r / max(T, 1)
    vr = np.maximum(sum_r2 / max(T, 1) - mr * mr, 1e-18)
    sharpe = mr / np.sqrt(vr) * np.sqrt(252.0)
    return dict(growth=growth, maxdd=maxdd, ruined=ruined.astype(float),
                sharpe=sharpe, terminal=W)


def paired_boot(a, b, seed, B_=B):
    d = np.asarray(a, float) - np.asarray(b, float)
    n = len(d)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B_, n))
    bm = d[idx].mean(axis=1)
    pt = float(d.mean())
    return dict(point=pt,
                ci95=[float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))],
                p=bootstrap_p_two_sided(bm), n=n)


def sim_fold(universe, fn_idx, tests):
    D = universe["D"]
    path_dates = make_path_dates(D, N_PATHS, D, block=BLOCK_LEN,
                                 seed=SEED + 101 * fn_idx)
    results = {}
    for fee in ["taker", "maker"]:
        results[fee] = {}
        for B0 in B0_GRID:
            per = {}
            for m in ["A", "B", "C"]:
                per[m] = run_simulation(universe, path_dates, m, fee, B0,
                                        seed=SEED + 7 * fn_idx)
            res_b = {}
            for m in ["A", "B", "C"]:
                r = per[m]
                res_b[m] = dict(
                    mean_log_growth_rate=float(r["growth"].mean()),
                    max_drawdown_p95=float(np.percentile(r["maxdd"], 95)),
                    p_ruin=float(r["ruined"].mean()),
                    mean_sharpe=float(r["sharpe"].mean()),
                    median_terminal=float(np.median(r["terminal"])),
                    mean_max_drawdown=float(r["maxdd"].mean()),
                )
            diffs = {}
            for cmp_name, hi, lo in [("C_minus_A", "C", "A"), ("C_minus_B", "C", "B"),
                                     ("B_minus_A", "B", "A")]:
                diffs[cmp_name] = {
                    "growth_rate": paired_boot(per[hi]["growth"], per[lo]["growth"],
                                               seed=SEED + hash((fn_idx, fee, B0, cmp_name, "g")) % 99991),
                    "max_drawdown": paired_boot(per[hi]["maxdd"], per[lo]["maxdd"],
                                                seed=SEED + hash((fn_idx, fee, B0, cmp_name, "d")) % 99991),
                    "ruin": paired_boot(per[hi]["ruined"], per[lo]["ruined"],
                                        seed=SEED + hash((fn_idx, fee, B0, cmp_name, "r")) % 99991),
                    "sharpe": paired_boot(per[hi]["sharpe"], per[lo]["sharpe"],
                                          seed=SEED + hash((fn_idx, fee, B0, cmp_name, "s")) % 99991),
                }
                if fee == "taker":
                    for metric in ["growth_rate", "max_drawdown", "ruin", "sharpe"]:
                        tests.append(dict(
                            id=f"path|F{fn_idx}|B0={int(B0)}|{cmp_name}|{metric}",
                            p=diffs[cmp_name][metric]["p"]))
            results[fee][str(int(B0))] = dict(methods=res_b, paired_diffs=diffs)
    # mean sizing fractions by stream/method (taker)
    frac_stats = {}
    for m in ["A", "B", "C"]:
        f = universe["fracs"][m]["taker"]
        act = f > 1e-12
        frac_stats[m] = dict(
            mean_total_fraction=float(f.sum(axis=1).mean()),
            mean_active_fraction=float(f.sum(axis=1)[act.any(axis=1)].mean()) if act.any() else 0.0,
            by_stream={st: float(np.where(universe["stream"] == sidx, f, 0.0).sum(axis=1).mean())
                       for sidx, st in enumerate(["S1", "S2", "S3", "S4"])},
        )
    return dict(n_dates=int(D), n_paths=int(N_PATHS), horizon_days=int(D),
                block_len=int(BLOCK_LEN), results=results, sizing_fractions=frac_stats)


# ---------------------------------------------------------------------------
# 5. F3 Dec-2026 zero-refit sanity (forward legs, no refit)
# ---------------------------------------------------------------------------
def f3_forward_sanity():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "line",
            "side", "fair", "hit"]
    df = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet", columns=cols)
    df = df[df["sport"].isin(["NBA", "NHL"])].copy()
    df["date"] = df["date"].astype(str)
    md = df["date"].str.slice(5, 10)
    df = df[~md.isin(BAD_MD)].copy()
    df = df[np.isfinite(df["fair"]) & np.isfinite(df["hit"])].copy()
    df["_pref"] = (df["side"] != "YES").astype(int)
    df = df.sort_values(["gid", "player_key", "market", "line", "_pref"])
    df = df.drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy()
    df["e"] = (df["hit"].astype(float) - df["fair"].astype(float)).astype(float)
    if len(df) < 50 or df["date"].nunique() < 3:
        return dict(status="insufficient_forward_data", n_rows=int(len(df)))
    # only NBA/NHL exist: compute same-game, same-sport, cross NBA-NHL
    st = date_cell_stats(df.assign(season="2026-27-Dec"))
    pt = compute_rhos(st["cell"]["n"], st["cell"]["S"], st["cell"]["Q"],
                      st["cell"]["G2"], st["cell"]["Gnnp"])
    # bootstrap date-clustered on forward dates
    D = st["D"]
    rng = np.random.default_rng(SEED + 555)
    idx = rng.integers(0, D, size=(B, D))
    W = np.zeros((B, D))
    np.add.at(W, (np.repeat(np.arange(B), D), idx.ravel()), 1.0)
    Wc = W[:, :, None]
    cell = st["cell"]
    rb = compute_rhos(Wc * cell["n"][None], Wc * cell["S"][None], Wc * cell["Q"][None],
                      Wc ** 2 * cell["G2"][None], Wc ** 2 * cell["Gnnp"][None])
    out = dict(status="ok", n_rows=int(len(df)), n_dates=int(D),
               n_by_sport={s: int((df.sport == s).sum()) for s in ["NBA", "NHL"]},
               date_range=[str(df.date.min()), str(df.date.max())],
               zero_refit=True, note="F3 uses Dec-2026 forward legs (NBA/NHL only; no NFL); descriptive residual-correlation sanity, no model refit.")
    for k in ["same_game", "same_sport", "cross_sport"]:
        if k == "cross_sport":
            # only one cross pair NBA-NHL
            pass
        out[k] = dict(point=float(pt[k]),
                      date_ci95=[float(np.nanpercentile(rb[k], 2.5)),
                                 float(np.nanpercentile(rb[k], 97.5))],
                      p_date=bootstrap_p_two_sided(rb[k]))
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    tests = []
    log("loading deduped legs for residual covariance")
    legs, leg_audit = load_legs_dedup()
    log(f"legs deduped={len(legs)} by sport={leg_audit['rows_deduped_by_sport']}")

    tickets, stream_build_meta = build_streams()
    stream_roi = stream_audit(tickets, tests)

    fold_overlap = {}
    folds_cov = {}
    fold_sim = {}
    for fi, fv in enumerate(FOLDS):
        fn = fv["name"]
        tr_legs = legs[legs["season"].isin(fv["train"])].copy()
        te_t = tickets[fn]
        # strict overlap assertions (legs train vs test tickets)
        tr_gids = set(tr_legs["gid"].astype(str))
        te_gids = set(te_t["gid"].astype(str))
        tr_dates = set(tr_legs["date"].astype(str))
        te_dates = set(te_t["date"].astype(str))
        gid_ov = len(tr_gids & te_gids)
        date_ov = len(tr_dates & te_dates)
        assert gid_ov == 0, f"gid overlap {fn}: {gid_ov}"
        assert date_ov == 0, f"date overlap {fn}: {date_ov}"
        assert str(tr_legs["date"].max()) < str(te_t["date"].min()), f"date order {fn}"
        assert not te_t["date"].astype(str).str.slice(5, 10).isin(BAD_MD).any()
        fold_overlap[fn] = dict(
            train_seasons=fv["train"], test_season=fv["test"],
            gid_overlap_n=int(gid_ov), date_overlap_n=int(date_ov),
            zero_gid_overlap=bool(gid_ov == 0), zero_date_overlap=bool(date_ov == 0),
            train_legs=int(len(tr_legs)), test_tickets=int(len(te_t)),
            train_date_max=str(tr_legs["date"].max()), test_date_min=str(te_t["date"].min()),
            test_date_max=str(te_t["date"].max()),
            test_dates=int(te_t["date"].nunique()),
            nov_28_29_test=int(te_t["date"].astype(str).str.slice(5, 10).isin(BAD_MD).sum()),
        )
        log(f"{fn} overlap check gid={gid_ov} date={date_ov} train_legs={len(tr_legs)} test_tickets={len(te_t)}")

        log(f"{fn} fitting residual covariance blocks on train seasons only")
        cb = fit_cov_blocks(tr_legs, seed=SEED + 31 * (fi + 1))
        folds_cov[fn] = cb
        det = cb["detail"]
        for k in ["same_game", "same_sport", "cross_sport", "same_sport_minus_cross",
                  "within_sport", "within_sport_minus_cross"]:
            d = det[k]
            tests.append(dict(id=f"cov|{fn}|{k}|date", p=d["p_date"]))
            tests.append(dict(id=f"cov|{fn}|{k}|gid", p=d["p_gid"]))
        for spn in SPORTS:
            for pref in ["same_sport_", "within_sport_"]:
                d = det[pref + spn]
                tests.append(dict(id=f"cov|{fn}|{pref}{spn}|date", p=d["p_date"]))
                tests.append(dict(id=f"cov|{fn}|{pref}{spn}|gid", p=d["p_gid"]))

        log(f"{fn} building per-date asset universe (top-1 per stream/day)")
        uni = build_asset_universe(te_t, cb, seed=SEED + 13 * fi)
        log(f"{fn} simulating {N_PATHS} paired date-block paths, D={uni['D']}")
        fs = sim_fold(uni, fi + 1, tests)
        fold_sim[fn] = fs
        # keep lightweight universe meta
        fold_sim[fn]["_universe"] = dict(
            n_dates=int(uni["D"]), n_dates_with_trades=int(int((uni["fracs"]["A"]["taker"].sum(axis=1) > 0).sum())),
            active_stream_count_by_date={
                "mean": float((uni["stream"] >= 0).sum(axis=1).mean()),
                "max": int((uni["stream"] >= 0).sum(axis=1).max()),
            },
        )
        del uni

    log("F3 forward Dec-2026 zero-refit sanity")
    f3 = f3_forward_sanity()

    mult = bh_holm(tests)
    qmap = {r["id"]: r for r in mult}
    mult_summary = dict(
        n_tests=len(mult),
        n_bh_sig_05=int(sum(1 for r in mult if r["bh_sig_05"])),
        n_holm_sig_05=int(sum(1 for r in mult if r["holm_sig_05"])),
        min_q_bh=float(min((r["q_bh"] for r in mult), default=1.0)),
        min_p_holm=float(min((r["p_holm"] for r in mult), default=1.0)),
    )

    def ci_pos(ci):
        return ci is not None and ci[0] is not None and ci[0] > 0

    def ci_neg(ci):
        return ci is not None and ci[1] is not None and ci[1] < 0

    def sig(id_):
        r = qmap.get(id_)
        return r is not None and r["q_bh"] <= 0.05

    # EDGE correlation gate: same-sport > cross-sport gap positive, both clusters BH sig, both folds
    corr_gate_folds = {}
    for fn in ["F1", "F2"]:
        d = folds_cov[fn]["detail"]["within_sport_minus_cross"]
        ok = (d["point"] > 0 and ci_pos(d["date_ci95"]) and ci_pos(d["gid_ci95"])
              and sig(f"cov|{fn}|within_sport_minus_cross|date")
              and sig(f"cov|{fn}|within_sport_minus_cross|gid"))
        corr_gate_folds[fn] = bool(ok)
    corr_gate = all(corr_gate_folds.values())

    # EDGE Kelly gate: some B0 where C beats A on growth or Sharpe in both folds, CI>0, BH sig
    kelly_gate_B0 = {}
    for B0 in B0_GRID:
        b = str(int(B0))
        ok_folds = {}
        for fn, fi in [("F1", 1), ("F2", 2)]:
            dd = fold_sim[fn]["results"]["taker"][b]["paired_diffs"]["C_minus_A"]
            ok = False
            for metric in ["growth_rate", "sharpe"]:
                cid = f"path|F{fi}|B0={int(B0)}|C_minus_A|{metric}"
                if dd[metric]["point"] > 0 and ci_pos(dd[metric]["ci95"]) and sig(cid):
                    ok = True
            ok_folds[fn] = bool(ok)
        kelly_gate_B0[b] = ok_folds
    edge_kelly = any(all(v.values()) for v in kelly_gate_B0.values())
    edge_gate = bool(corr_gate and edge_kelly)

    # DEPLOYABLE_FIX gate: C dominates A and B on risk metric (maxdd down or ruin down or Sharpe up)
    # with growth delta >= 0, CI and BH sig, in both folds, at some B0.
    fix_detail = {}
    for B0 in B0_GRID:
        b = str(int(B0))
        ok_both = []
        for cn in ["C_minus_A", "C_minus_B"]:
            ok_folds = {}
            for fn, fi in [("F1", 1), ("F2", 2)]:
                dd = fold_sim[fn]["results"]["taker"][b]["paired_diffs"][cn]
                risk_ok = False
                if ci_neg(dd["max_drawdown"]["ci95"]) and sig(f"path|F{fi}|B0={int(B0)}|{cn}|max_drawdown"):
                    risk_ok = True
                if ci_neg(dd["ruin"]["ci95"]) and sig(f"path|F{fi}|B0={int(B0)}|{cn}|ruin"):
                    risk_ok = True
                if ci_pos(dd["sharpe"]["ci95"]) and sig(f"path|F{fi}|B0={int(B0)}|{cn}|sharpe"):
                    risk_ok = True
                growth_ok = dd["growth_rate"]["point"] >= 0
                ok_folds[fn] = bool(risk_ok and growth_ok)
            ok_both.append(all(ok_folds.values()))
        fix_detail[b] = bool(ok_both[0] and ok_both[1])
    deployable_fix = any(fix_detail.values())

    verdict = "EDGE" if edge_gate else "NO EDGE"
    if deployable_fix:
        verdict = verdict + " + DEPLOYABLE FIX"

    gates = dict(
        EDGE=edge_gate,
        DEPLOYABLE_FIX=deployable_fix,
        correlation_structure_gate=corr_gate,
        correlation_gate_folds=corr_gate_folds,
        kelly_improvement_gate=edge_kelly,
        kelly_gate_B0=kelly_gate_B0,
        deployable_fix_B0=fix_detail,
        EDGE_rule=("Residual structure: within-sport residual correlation > cross-sport with positive date+gid CI "
                   "and BH q<=0.05 in F1 and F2 (decomposition into same-game, same-sport cross-game, cross-sport reported); "
                   "AND correlation-adjusted Multivariate Kelly (C) beats independent fractional Kelly (A) on OOS "
                   "log-wealth growth or Sharpe (paired CI>0, BH q<=0.05) in both folds at some B0."),
        DEPLOYABLE_FIX_rule=("At some common B0, C beats both A and B on risk (lower max drawdown p95 / lower ruin, or higher Sharpe) "
                             "with paired CI excluding 0, BH q<=0.05 and non-negative growth delta, in both F1 and F2."),
    )

    out = dict(
        study="FBQ-358",
        title=("Out-of-Sample Residual Covariance Matrix (Within-Game, Within-Sport, Cross-Sport) "
               "for Multivariate Kelly Sizing on Multi-Sport Edge Streams"),
        seed=SEED, B=B, N_paths=N_PATHS, block_len=BLOCK_LEN,
        generated_at=pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M:%S"),
        verdict=verdict, gates=gates,
        fee_formula="taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
        excluded_dates=["11-28", "11-29"],
        kelly_fraction=KELLY_FRAC,
        B0_grid=B0_GRID,
        sport_cap_fraction=SPORT_CAP_FRAC,
        total_cap_fraction=TOTAL_CAP_FRAC,
        data_audit=leg_audit,
        stream_build_meta=stream_build_meta,
        stream_roi=stream_roi,
        fold_overlap_checks=fold_overlap,
        covariance_blocks={fn: folds_cov[fn] for fn in folds_cov},
        simulation=fold_sim,
        f3_dec2026_zero_refit=f3,
        multiplicity=dict(summary=mult_summary, tests=mult),
        sizing_method_definitions={
            "A_naive_independent_fractional_kelly": "f_k = KELLY_FRAC * max(mu_k,0)/Sigma_kk (diagonal only; ignores correlations)",
            "B_sport_cap_heuristic_kelly": f"independent fractional Kelly then per-sport cap {SPORT_CAP_FRAC} of bankroll and total cap {TOTAL_CAP_FRAC}",
            "C_correlation_adjusted_multivariate_kelly": "f = KELLY_FRAC * Sigma^{-1} mu, long-only active-set projection (non-negativity), $1 integer contract rounding in ledger",
        },
        covariance_model=("Structured hierarchical block residual covariance e=hit-fair: same-game, same-sport cross-game (per sport + pooled), "
                          "and cross-sport ANOVA pair correlations estimated strictly on train seasons (FBQ-333 dedupe rule), "
                          "then empirical-Bayes/Ledoit-Wolf-style shrinkage toward zero using train-fold date-cluster bootstrap SEs; "
                          "per-date asset correlation matrix eigen-clipped to PSD; Sigma = D^{1/2} R D^{1/2} with residual std sqrt(p(1-p))/cost."),
        limitations=[
            "Streams S1-S4 are reconstructed with the exact verified parent configurations (S1 gap_q90_replace_3.95c; S2 markup=0.00; S3 H=0.7705; S4 FBQ-320 line0.5_K3_all H=0.9660).",
            "Residual covariance blocks are estimated from deduped leg residuals (e=hit-fair) on train seasons, not from test outcomes; per-date asset covariance uses model-probability Bernoulli residual std.",
            "Path simulation uses circular date-block bootstrap (block=5) over each test-season active-date distribution; N=2000 paired paths shared across sizing methods and B0 (paired comparison).",
            "Historical asks are proxy/consensus prices; maker stress uses the maker fee formula on the same asset universe as a fee sensitivity.",
            "F3 Dec-2026 forward legs contain NBA and NHL only (no NFL), so F3 is a descriptive residual-correlation sanity check with zero refit.",
            "Read-only inputs only; no SQLite opened, no bets/APIs/secrets/live processes touched; no raw prediction dumps written; no git push.",
        ],
        artifacts={
            "script": f"research/freebuff_runs/{PREFIX}.py",
            "json": f"research/freebuff_runs/{PREFIX}.json",
            "markdown": f"research/freebuff_runs/{PREFIX}.md",
        },
        inputs={
            "parquets": ["fs_parlay_legs.parquet", "fs_parlay_forward_legs.parquet",
                         "fs_parlay_scored_nfl.parquet", "fs_parlay_scored_nhl.parquet",
                         "fs_parlay_part_nba_2023-24_scored.parquet", "fs_nba_base.parquet",
                         "fs_nhl_contracts_features.parquet", "fs_nhl_dataset.parquet",
                         "fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json"],
            "sqlite": "data/odds_hist.db?mode=ro (read-only, inside FBQ-336 S1 rebuild)",
            "sqlite_writes": False,
        },
        read_only_and_safety={
            "bets_placed": False, "trading_apis_called": False, "secrets_read": False,
            "recorders_or_live_processes_touched": False, "raw_prediction_dumps_written": False,
            "sqlite_opened_read_only": True, "git_push": False,
        },
    )

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(out), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON}")
    write_markdown(out)
    log(f"wrote {OUT_MD}")
    append_master(out)
    log("DONE")


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_markdown(P):
    L = []
    A = L.append
    A("# FBQ-358 — Out-of-Sample Residual Covariance Matrix & Multivariate Kelly Governance")
    A("")
    A(f"**Verdict:** **{P['verdict']}** (EDGE={P['gates']['EDGE']}, DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}); "
      f"seed={P['seed']}, B={P['B']}, N_paths={P['N_paths']}, generated={P['generated_at']}.")
    A("")
    A("## 0. Data audit & protocol")
    au = P["data_audit"]
    A(f"- Read-only inputs: deduped `fs_parlay_legs.parquet` (train covariance), `fs_parlay_forward_legs.parquet` (F3), parent stream artifacts; SQLite read-only `data/odds_hist.db?mode=ro` only inside FBQ-336 S1 rebuild; SQLite writes: False.")
    A(f"- Nov 28-29 excluded everywhere; leg rows after dedupe: {sum(au['rows_deduped_by_sport'].values())} ({au['rows_deduped_by_sport']}); excluded rows: {au['rows_excluded_nov28_29']}.")
    A(f"- Dedupe rule: {au['dedupe_rule']}.")
    A("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 zero-refit descriptive.")
    for fn, oc in P["fold_overlap_checks"].items():
        A(f"  - {fn}: gid overlap={oc['gid_overlap_n']}, date overlap={oc['date_overlap_n']}, train legs={oc['train_legs']}, test tickets={oc['test_tickets']}, test dates={oc['test_dates']} ({oc['test_date_min']}..{oc['test_date_max']}), Nov28-29 test rows={oc['nov_28_29_test']}.")
    A("")
    A("## 1. Verified multi-sport edge streams (reconstructed, parent configs)")
    A("")
    A("| Fold | Stream | n | dates | gids | mean price | mean p | hit | ROI taker [gid CI] | p gid | ROI maker |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for fn in ["F1", "F2"]:
        for st in ["S1", "S2", "S3", "S4"]:
            r = P["stream_roi"][fn][st]
            if r.get("n", 0) == 0:
                A(f"| {fn} | {st} | 0 | - | - | - | - | - | - | - | - |")
                continue
            A(f"| {fn} | {st} | {r['n']} | {r['n_dates']} | {r['n_gids']} | {r['mean_price']:.4f} | "
              f"{r['mean_p']:.4f} | {r['hit_rate']:.4f} | {r['roi_taker']:+.4f} {fmt_ci(r['roi_taker_gid_ci95'])} | "
              f"{r['roi_taker_p_gid']:.4g} | {r['roi_maker']:+.4f} |")
    A("")
    A("- S1 = FBQ-311/313 NFL <1h conformal stream (gap_q90_replace_3.95c); S2 = FBQ-316 M2 monotonic-LGBM + Temperature NBA/NHL (markup=0.00); S3 = FBQ-308 shooting-coupled same-player NO clusters (H=0.7705); S4 = FBQ-320 line0.5_K3_all NHL same-team Points-NO stacks (H=0.9660).")
    A("")
    A("## 2. OOS residual covariance blocks (e = hit - fair), fit strictly on train folds")
    A("")
    A("ANOVA pair correlations: same-game (within gid), same-sport cross-game (same date/sport, different gid), cross-sport (same date, different sport), and within-sport combined (same date/sport, including same-game; reproduces FBQ-333 per-sport within-sport values). "
      "Shrinkage = empirical-Bayes / Ledoit-Wolf-style toward zero using train date-clustered bootstrap SE: lambda = se^2/(rho^2+se^2), rho_shrunk = (1-lambda)*rho. "
      "95% CIs: B=1000 date-clustered and gid-clustered bootstrap.")
    A("")
    A("| Fold | Block | Point | Date 95% CI | Gid 95% CI | LW lambda (date) | Shrunk (date) | p_date | p_gid |")
    A("|---|---|---:|---|---|---:|---:|---:|---:|")
    keys = ["same_game", "same_sport", "same_sport_NBA", "same_sport_NHL", "same_sport_NFL",
            "within_sport", "within_sport_NBA", "within_sport_NHL", "within_sport_NFL",
            "cross_sport", "same_sport_minus_cross", "within_sport_minus_cross"]
    for fn in ["F1", "F2"]:
        det = P["covariance_blocks"][fn]["detail"]
        for k in keys:
            d = det[k]
            lam = d.get("lw_lambda_date")
            sh = d.get("shrunk_date")
            A(f"| {fn} | {k} | {d['point']:+.5f} | {fmt_ci(d['date_ci95'])} | {fmt_ci(d['gid_ci95'])} | "
              f"{(f'{lam:.3f}' if lam is not None else 'NA')} | {(f'{sh:+.5f}' if sh is not None else 'NA')} | "
              f"{d['p_date']:.4g} | {d['p_gid']:.4g} |")
    A("")
    A(f"F3 Dec-2026 zero-refit forward sanity: status={P['f3_dec2026_zero_refit'].get('status')}.")
    f3 = P["f3_dec2026_zero_refit"]
    if f3.get("status") == "ok":
        A(f"- n_rows={f3['n_rows']}, dates={f3['n_dates']}, sports={f3['n_by_sport']}, range={f3['date_range']}; {f3['note']}")
        for k in ["same_game", "same_sport", "cross_sport"]:
            d = f3[k]
            A(f"  - {k}: {d['point']:+.5f}, date 95% CI {fmt_ci(d['date_ci95'])}, p_date={d['p_date']:.4g}")
    A("")
    A("## 3. Sizing methods and paired date-block path results")
    A("")
    A(f"Methods: A naive independent fractional Kelly (diagonal Sigma); B sport-cap heuristic Kelly "
      f"(per-sport cap {P['sport_cap_fraction']}, total cap {P['total_cap_fraction']}); "
      f"C correlation-adjusted Multivariate Kelly f*={P['kelly_fraction']}*Sigma^-1*mu with long-only projection and $1 integer contract rounding. "
      f"N={P['N_paths']} paired date-block paths (block={P['block_len']}), horizon=full test-season active-date distribution, B0={P['B0_grid']}, taker fee primary, maker stress secondary.")
    A("")
    for fn in ["F1", "F2"]:
        S = P["simulation"][fn]
        A(f"### {fn} (D={S['n_dates']} active dates, sizing fraction means: " +
          ", ".join(f"{m}={S['sizing_fractions'][m]['mean_total_fraction']:.4f}" for m in ["A", "B", "C"]) + ")")
        A("")
        A("| B0 | Fee | Method | mean log-growth/day | maxDD p95 | P(ruin) | mean Sharpe | median terminal $ |")
        A("|---:|---|---|---:|---:|---:|---:|---:|")
        for fee in ["taker", "maker"]:
            for B0 in B0_GRID:
                b = str(int(B0))
                mm = S["results"][fee][b]["methods"]
                for m in ["A", "B", "C"]:
                    r = mm[m]
                    A(f"| {B0} | {fee} | {m} | {r['mean_log_growth_rate']:+.5f} | {r['max_drawdown_p95']:.4f} | "
                      f"{r['p_ruin']:.4f} | {r['mean_sharpe']:+.3f} | {r['median_terminal']:.2f} |")
        A("")
        A("Paired differences (taker primary; negative maxDD/ruin diff = improvement):")
        A("")
        A("| B0 | Comparison | Metric | Diff | 95% CI | p |")
        A("|---:|---|---|---:|---|---:|")
        for B0 in B0_GRID:
            b = str(int(B0))
            dd = S["results"]["taker"][b]["paired_diffs"]["C_minus_A"]
            for metric in ["growth_rate", "sharpe", "max_drawdown", "ruin"]:
                v = dd[metric]
                A(f"| {B0} | C_minus_A | {metric} | {v['point']:+.5f} | {fmt_ci(v['ci95'])} | {v['p']:.4g} |")
            dd = S["results"]["taker"][b]["paired_diffs"]["C_minus_B"]
            for metric in ["growth_rate", "sharpe", "max_drawdown", "ruin"]:
                v = dd[metric]
                A(f"| {B0} | C_minus_B | {metric} | {v['point']:+.5f} | {fmt_ci(v['ci95'])} | {v['p']:.4g} |")
        A("")
    A("## 4. Multiplicity and gates")
    ms = P["multiplicity"]["summary"]
    A(f"- Full-family tests={ms['n_tests']}, BH q<=0.05={ms['n_bh_sig_05']}, Holm p<=0.05={ms['n_holm_sig_05']}, min BH q={ms['min_q_bh']:.4g}, min Holm p={ms['min_p_holm']:.4g}.")
    g = P["gates"]
    A(f"- Residual structure gate (within-sport > cross-sport, both clusters BH q<=0.05, both folds): {g['correlation_structure_gate']} (folds={g['correlation_gate_folds']}).")
    A(f"- Kelly improvement gate (C beats A on growth or Sharpe, paired CI>0, BH q<=0.05, both folds at some B0): {g['kelly_improvement_gate']}.")
    A(f"- **EDGE={g['EDGE']}** — {g['EDGE_rule']}")
    A(f"- **DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}** — {g['DEPLOYABLE_FIX_rule']} (B0 detail={g['deployable_fix_B0']}).")
    A("")
    A("## 5. Limitations & safety")
    for x in P["limitations"]:
        A(f"- {x}")
    A("")
    A(f"Artifacts: `{PREFIX}.py`, `.json`, `.md`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(P):
    lines = [
        "## FBQ-358 verified summary (2026-12-23)",
        f"1. **Verdict:** **{P['verdict']}** (EDGE={P['gates']['EDGE']}, DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}); residual covariance (same-game / same-sport cross-game / cross-sport) fit strictly on train seasons with FBQ-333 YES/NO dedupe, Ledoit-Wolf-style block shrinkage, Nov 28-29 excluded, F1/F2 zero gid+date overlap, B={P['B']}, N={P['N_paths']} paired date-block paths; read-only inputs (odds_hist.db read-only URI only inside S1 rebuild), no bets/APIs/secrets/live processes.",
        f"2. **Streams (reconstructed parents):** S1 gap_q90 F1 n={P['stream_roi']['F1']['S1'].get('n')} ROI={P['stream_roi']['F1']['S1'].get('roi_taker')} F2 n={P['stream_roi']['F2']['S1'].get('n')} ROI={P['stream_roi']['F2']['S1'].get('roi_taker')}; S2 markup0 F1 n={P['stream_roi']['F1']['S2'].get('n')} ROI={P['stream_roi']['F1']['S2'].get('roi_taker')} F2 n={P['stream_roi']['F2']['S2'].get('n')} ROI={P['stream_roi']['F2']['S2'].get('roi_taker')}; S3 H0.7705 F1 n={P['stream_roi']['F1']['S3'].get('n')} ROI={P['stream_roi']['F1']['S3'].get('roi_taker')} F2 n={P['stream_roi']['F2']['S3'].get('n')} ROI={P['stream_roi']['F2']['S3'].get('roi_taker')}; S4 FBQ-320 K3_all H0.9660 F1 n={P['stream_roi']['F1']['S4'].get('n')} ROI={P['stream_roi']['F1']['S4'].get('roi_taker')} F2 n={P['stream_roi']['F2']['S4'].get('n')} ROI={P['stream_roi']['F2']['S4'].get('roi_taker')}.",
        f"3. **Residual covariance blocks:** F1 same-game={P['covariance_blocks']['F1']['detail']['same_game']['point']:+.5f} same-sport-crossgame={P['covariance_blocks']['F1']['detail']['same_sport']['point']:+.5f} cross-sport={P['covariance_blocks']['F1']['detail']['cross_sport']['point']:+.5f} within-sport-combined={P['covariance_blocks']['F1']['detail']['within_sport']['point']:+.5f} (NHL={P['covariance_blocks']['F1']['detail']['within_sport_NHL']['point']:+.5f}, NFL={P['covariance_blocks']['F1']['detail']['within_sport_NFL']['point']:+.5f}, NBA={P['covariance_blocks']['F1']['detail']['within_sport_NBA']['point']:+.5f}); F2 same-game={P['covariance_blocks']['F2']['detail']['same_game']['point']:+.5f} same-sport-crossgame={P['covariance_blocks']['F2']['detail']['same_sport']['point']:+.5f} cross-sport={P['covariance_blocks']['F2']['detail']['cross_sport']['point']:+.5f} within-sport-combined={P['covariance_blocks']['F2']['detail']['within_sport']['point']:+.5f} (NHL={P['covariance_blocks']['F2']['detail']['within_sport_NHL']['point']:+.5f}, NFL={P['covariance_blocks']['F2']['detail']['within_sport_NFL']['point']:+.5f}, NBA={P['covariance_blocks']['F2']['detail']['within_sport_NBA']['point']:+.5f}); shrinkage lambdas and CIs in JSON/MD; F3 forward status={P['f3_dec2026_zero_refit'].get('status')}.",
        f"4. **Multivariate Kelly governance:** full-family tests={P['multiplicity']['summary']['n_tests']} BH q<=0.05={P['multiplicity']['summary']['n_bh_sig_05']} Holm p<=0.05={P['multiplicity']['summary']['n_holm_sig_05']} min BH q={P['multiplicity']['summary']['min_q_bh']:.4g}; C vs A growth/Sharpe/maxDD/ruin paired diffs by B0={P['B0_grid']} in JSON/MD; correlation structure gate={P['gates']['correlation_structure_gate']} Kelly improvement gate={P['gates']['kelly_improvement_gate']} deployable B0 detail={P['gates']['deployable_fix_B0']}.",
        f"5. **Artifacts:** `{PREFIX}.py/.json/.md`; no temporary raw prediction CSV/parquet dumps written or retained, no SQLite writes, no bets/APIs/secrets/live processes, no git push.",
    ]
    txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
    marker = "## FBQ-358 verified summary"
    if marker in txt:
        txt = txt[:txt.index(marker)].rstrip("\n")
        with open(MASTER, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS")


if __name__ == "__main__":
    main()
