#!/usr/bin/env python3
"""Part 2: Urgent Audit of NBA 3PT NO Upper-Tail Calibration (ORLNVUCEVIC9-3 / BP-54).

Strictly paper-only, zero live wiring, read-only data access, memory-lean (<400MB RSS).
Covers:
  1. BP-54 3PT NO miss autopsy (ORLNVUCEVIC9-3, WASASARR20-3, PORSCISSOKO91-3, CHANREID0-5).
  2. Multi-season NBA box score OOS calibration (2024-25 CV n=25,845 + 2025-26 holdout n=26,224).
  3. 15-night Dec-2026 F3 real-Kalshi KXNBA3PT NO panel calibration by ask band, model_p - ask gap,
     3PT line (N=1,2,3,4+), and player archetype (3PA/3PM volume, Var/Mean, role/minutes shift, 3PT spike).
  4. Strictly OOS paper-only candidate fixes & vetoes (NB2 overdispersion, shrinkage/cap, gap vetoes,
     3PA/minutes-shift vetoes) with dBrier, dBust, exact Kalshi ceil-fee ROI, B=2000 game & date CIs, BH/Holm.
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import pickle
import re
import resource
import sys
import unicodedata
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import nbinom, poisson

REPO = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent
SNAP_GLOB = str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_PATH = REPO / "research/forward_tracker/results.jsonl"
NBA_BOX_GLOB = str(REPO / "data/raw/nba_box/*.json")
COMBOS_PATH = REPO / "data/real_kalshi_combos.jsonl"
PRED_DEC23 = REPO / "data/predictions/nba_2026-12-23.json"
BASE_PARQUET = REPO / "research/freebuff_runs/fs_nba_base.parquet"
PLAYER_FEATS_PKL = REPO / "data/nba_factors/player_features.pkl"
V3_CV_NPZ = REPO / "models/v2/nba/artifacts/v3/player_threes_cv.npz"
V3_HO_NPZ = REPO / "models/v2/nba/artifacts/v3/player_threes_holdout.npz"
V3_FEATS_PKL = REPO / "models/v2/nba/artifacts/v3/features.pkl"

ET = ZoneInfo("America/New_York")
SEED = 20261223
B_BOOT = 2000
SPREAD_MAX = 0.05
MTT_MIN = 5.0
BAD_MMDD = ("11-28", "11-29")
# Production v3_glm NB2 coef from models/v2/nba/artifacts/v3/player_threes.pkl
V3_B0 = -1.35101463
V3_B1 = 0.72460425


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9 ]+", " ", s.lower()).strip()
    return re.sub(r"\s+", " ", s)


def fee_taker_ceil(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_taker_cont(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64)
    return 0.07 * p * (1.0 - p)


def dseed(*parts) -> int:
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2**31 - 1)


def _cluster_codes(clusters) -> tuple[np.ndarray, int]:
    arr = pd.Series(clusters).astype(str).to_numpy()
    _, codes = np.unique(arr, return_inverse=True)
    return codes, int(codes.max()) + 1 if len(codes) else 0


def boot_ratio_ci(num: np.ndarray, den: np.ndarray, clusters, seed_tag: str, B: int = B_BOOT):
    num = np.asarray(num, dtype=np.float64)
    den = np.asarray(den, dtype=np.float64)
    n = len(num)
    if n == 0 or den.sum() <= 0:
        return {"est": None, "ci": [None, None], "p_gt0": None, "n": int(n), "k_clusters": 0}
    est = float(num.sum() / den.sum())
    codes, k = _cluster_codes(clusters)
    if k < 2:
        return {"est": est, "ci": [est, est], "p_gt0": None, "n": int(n), "k_clusters": k}
    c_num = np.bincount(codes, weights=num, minlength=k)
    c_den = np.bincount(codes, weights=den, minlength=k)
    rng = np.random.default_rng(dseed("ratio", seed_tag))
    idx = rng.integers(0, k, size=(B, k))
    s_num = c_num[idx].sum(axis=1)
    s_den = c_den[idx].sum(axis=1)
    valid = s_den > 0
    vals = s_num[valid] / s_den[valid]
    lo, hi = float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))
    p_gt0 = float((np.sum(vals <= 0.0) + 1) / (len(vals) + 1))
    return {"est": est, "ci": [lo, hi], "p_gt0": p_gt0, "n": int(n), "k_clusters": k}


def boot_mean_ci(vals: np.ndarray, clusters, seed_tag: str, B: int = B_BOOT):
    vals = np.asarray(vals, dtype=np.float64)
    n = len(vals)
    if n == 0:
        return {"est": None, "ci": [None, None], "p_two": None, "n": 0, "k_clusters": 0}
    est = float(vals.mean())
    codes, k = _cluster_codes(clusters)
    if k < 2:
        return {"est": est, "ci": [est, est], "p_two": None, "n": int(n), "k_clusters": k}
    c_sum = np.bincount(codes, weights=vals, minlength=k)
    c_cnt = np.bincount(codes, minlength=k).astype(np.float64)
    rng = np.random.default_rng(dseed("mean", seed_tag))
    idx = rng.integers(0, k, size=(B, k))
    bvals = c_sum[idx].sum(axis=1) / c_cnt[idx].sum(axis=1)
    lo, hi = float(np.quantile(bvals, 0.025)), float(np.quantile(bvals, 0.975))
    p_lo = (np.sum(bvals <= 0.0) + 1) / (len(bvals) + 1)
    p_hi = (np.sum(bvals >= 0.0) + 1) / (len(bvals) + 1)
    return {"est": est, "ci": [lo, hi], "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))), "n": int(n), "k_clusters": k}


def bh_holm(pvals: list[float]) -> tuple[list[float], list[float]]:
    m = len(pvals)
    if m == 0:
        return [], []
    p = np.asarray(pvals, dtype=np.float64)
    order = np.argsort(p)
    q_bh = np.empty(m, dtype=np.float64)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * m / rank)
        q_bh[idx] = val
        prev = val
    q_holm = np.empty(m, dtype=np.float64)
    prev = 0.0
    for rank in range(1, m + 1):
        idx = order[rank - 1]
        val = max(prev, min(1.0, p[idx] * (m - rank + 1)))
        q_holm[idx] = val
        prev = val
    return [float(x) for x in q_bh], [float(x) for x in q_holm]


def nb_cdf_lt(thr: np.ndarray, mu: np.ndarray, excess_scale: float = 1.0) -> np.ndarray:
    """P(Y < thr) = P(Y <= thr - 1) under v3_glm NB2 with optional excess_var scale."""
    mu = np.maximum(np.asarray(mu, dtype=np.float64), 0.02)
    k = np.asarray(thr, dtype=np.float64) - 1.0
    if excess_scale <= 0.0:
        return poisson.cdf(k, mu)
    excess = excess_scale * np.exp(V3_B0) * (mu ** V3_B1)
    r = (mu ** 2) / np.maximum(excess, 1e-8)
    p = r / (r + mu)
    return nbinom.cdf(k, r, p)


def eval_3pt_slice(df: pd.DataFrame, tag: str, p_col: str = "model_p_use") -> dict:
    if len(df) == 0:
        return {"n": 0}
    ask = df["ask"].to_numpy(dtype=np.float64)
    mid = df["mid"].to_numpy(dtype=np.float64)
    y = df["y"].to_numpy(dtype=np.float64)
    mp = df[p_col].to_numpy(dtype=np.float64)
    cost_ceil = ask + fee_taker_ceil(ask)
    cost_cont = ask + fee_taker_cont(ask)
    pnl_ceil = y - cost_ceil
    pnl_cont = y - cost_cont
    g = df["game_key"].to_numpy()
    d = df["slate_date_et"].to_numpy()
    r_game = boot_ratio_ci(pnl_ceil, cost_ceil, g, f"{tag}|ceil|g")
    r_date = boot_ratio_ci(pnl_ceil, cost_ceil, d, f"{tag}|ceil|d")
    rc_game = boot_ratio_ci(pnl_cont, cost_cont, g, f"{tag}|cont|g")
    brier_model = float(np.mean((mp - y) ** 2))
    brier_ask = float(np.mean((ask - y) ** 2))
    brier_mid = float(np.mean((mid - y) ** 2))
    return {
        "n": int(len(df)),
        "games": int(df["game_key"].nunique()),
        "dates": int(df["slate_date_et"].nunique()),
        "mean_model_p": float(mp.mean()),
        "mean_ask": float(ask.mean()),
        "mean_mid": float(mid.mean()),
        "hit": float(y.mean()),
        "bust": float(1.0 - y.mean()),
        "hit_minus_ask": float(y.mean() - ask.mean()),
        "model_minus_hit": float(mp.mean() - y.mean()),
        "model_minus_ask": float(mp.mean() - ask.mean()),
        "brier_model": brier_model,
        "brier_ask": brier_ask,
        "brier_mid": brier_mid,
        "roi_ceil": r_game["est"],
        "roi_ceil_game_ci": r_game["ci"],
        "roi_ceil_date_ci": r_date["ci"],
        "p_gt0_game": r_game["p_gt0"],
        "p_gt0_date": r_date["p_gt0"],
        "roi_cont": rc_game["est"],
    }


def parse_nba_box_3pt() -> tuple[pd.DataFrame, dict[str, str]]:
    rows = []
    name_to_pid = {}
    for fp in sorted(glob.glob(NBA_BOX_GLOB)):
        obj = json.load(open(fp))
        raw_dt = obj.get("date", "")
        if not raw_dt:
            continue
        dt_utc = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
        dt_et = dt_utc.astimezone(ET).strftime("%Y-%m-%d")
        gid = str(obj.get("id") or Path(fp).stem)
        for tobj in obj.get("players", []):
            tm = (tobj.get("team") or {}).get("abbreviation", "")
            for sg in tobj.get("statistics", []):
                names = sg.get("names", [])
                for ath in sg.get("athletes", []):
                    aobj = ath.get("athlete") or {}
                    dn = aobj.get("displayName", "")
                    pid = str(aobj.get("id", ""))
                    if not dn or not pid:
                        continue
                    nn = norm_name(dn)
                    name_to_pid[nn] = pid
                    st = dict(zip(names, ath.get("stats", [])))
                    m_raw = str(st.get("MIN", "")).strip()
                    dnp = bool(ath.get("didNotPlay")) or not m_raw or m_raw in ("--", "DNP")
                    mins = 0.0
                    if not dnp:
                        try:
                            if ":" in m_raw:
                                mm, ss = m_raw.split(":")
                                mins = float(mm) + float(ss) / 60.0
                            else:
                                mins = float(m_raw)
                        except ValueError:
                            dnp = True
                    if mins <= 0:
                        dnp = True
                    tpt = str(st.get("3PT", "0-0"))
                    tpm, tpa = np.nan, np.nan
                    if "-" in tpt:
                        try:
                            a, b = tpt.split("-")
                            tpm, tpa = float(a), float(b)
                        except Exception:
                            pass
                    rows.append({
                        "gid": gid, "pid": pid, "pname": nn, "team": tm, "date": dt_et,
                        "dnp": int(dnp), "min": 0.0 if dnp else mins,
                        "tpm": np.nan if dnp else tpm, "tpa": np.nan if dnp else tpa,
                    })
    df = pd.DataFrame(rows).sort_values(["pid", "date", "gid"]).drop_duplicates(["pid", "date", "gid"])
    return df, name_to_pid


def audit_bp54_misses(box_df: pd.DataFrame) -> dict:
    targets = ["ORLNVUCEVIC9-3", "WASASARR20-3", "PORSCISSOKO91-3", "CHANREID0-5"]
    pred23 = json.load(open(PRED_DEC23)).get("players", {})
    combo_legs = {}
    with open(COMBOS_PATH) as f:
        for line in f:
            if not any(t in line for t in targets):
                continue
            d = json.loads(line)
            lbl = d.get("label") or d.get("tag") or ""
            for leg in d.get("legs", []):
                tk = str(leg.get("ticker", ""))
                for t in targets:
                    if t in tk:
                        combo_legs.setdefault(t, []).append({
                            "ticket": lbl, "ticker": tk, "side": leg.get("side"),
                            "ask": leg.get("ask"), "bid": leg.get("bid"),
                            "model_p": leg.get("model_p"), "cal_p": leg.get("cal_p"),
                            "is_lock": leg.get("is_lock"), "player": leg.get("player"),
                        })
    out = {}
    for t in targets:
        recs = combo_legs.get(t, [])
        pname = norm_name(recs[0]["player"]) if recs else ""
        pobj = pred23.get(pname, {})
        th = (pobj.get("markets") or {}).get("player_threes", {})
        thr = int(t.split("-")[-1])
        pmf = th.get("pmf", [])
        p_no_pmf = float(sum(pmf[:thr])) if pmf else None
        # Prior 2026-27 box scores before 2026-12-23
        pb = box_df[(box_df["pname"] == pname) & (box_df["dnp"] == 0) & (box_df["date"] < "2026-12-23")].sort_values("date")
        bstats = {}
        if len(pb):
            tpm = pb["tpm"].to_numpy(dtype=np.float64)
            tpa = pb["tpa"].to_numpy(dtype=np.float64)
            mins = pb["min"].to_numpy(dtype=np.float64)
            bstats = {
                "n_2627_box": int(len(pb)),
                "min_mean_all": float(mins.mean()),
                "min_mean_l3": float(mins[-3:].mean()),
                "tpm_mean_all": float(tpm.mean()),
                "tpm_var_all": float(tpm.var(ddof=1)) if len(tpm) >= 2 else None,
                "tpm_var_over_mean": float(tpm.var(ddof=1) / tpm.mean()) if (len(tpm) >= 2 and tpm.mean() > 0) else None,
                "tpa_mean_all": float(tpa.mean()),
                "tpa_mean_l3": float(tpa[-3:].mean()),
                "pct_hit_ge_thr": float(np.mean(tpm >= thr)),
                "max_tpm": float(tpm.max()),
                "last_5_games": [
                    {"date": r.date, "min": float(r.min), "tpm": float(r.tpm), "tpa": float(r.tpa)}
                    for r in pb.tail(5).itertuples()
                ],
            }
        out[t] = {
            "tickets": [r["ticket"] for r in recs],
            "leg": recs[0] if recs else None,
            "v3_glm": {
                "projected_minutes": pobj.get("projected_minutes"),
                "history_n": pobj.get("history_n"),
                "mean": th.get("mean"),
                "predictive_sd": th.get("predictive_sd"),
                "var_over_mean": (float(th["predictive_sd"])**2 / float(th["mean"])) if th.get("mean") else None,
                "p_no_from_pmf": p_no_pmf,
                "p_no_poisson": float(poisson.cdf(thr - 1, th["mean"])) if th.get("mean") else None,
                "p_no_nb2_2x_excess": float(nb_cdf_lt(np.array([thr]), np.array([th["mean"]]), 2.0)[0]) if th.get("mean") else None,
                "p_no_nb2_3x_excess": float(nb_cdf_lt(np.array([thr]), np.array([th["mean"]]), 3.0)[0]) if th.get("mean") else None,
            },
            "box_2627_prior": bstats,
        }
    return out


def audit_multiseason_oos() -> dict:
    """Audit 2024-25 CV (v3_glm) and 2025-26 holdout on multi-season NBA box scores."""
    cv = np.load(V3_CV_NPZ, allow_pickle=True)
    ho = np.load(V3_HO_NPZ, allow_pickle=True)
    res = {}
    for label, arr, prefix in [
        ("2024-25_CV_v3_glm", cv, "v3_glm"),
        ("2024-25_CV_v1_baseline", cv, "v1_baseline"),
        ("2025-26_holdout_v3_lgbm_avail", ho, "v3_lightgbm_availability"),
    ]:
        mu = np.asarray(arr[f"{prefix}_mean"], dtype=np.float64)
        y = np.asarray(arr[f"{prefix}_target"], dtype=np.float64)
        ok = np.isfinite(mu) & np.isfinite(y)
        mu, y = mu[ok], y[ok]
        # Empirical dispersion by predicted mean bucket
        mu_buckets = {}
        for bname, lo, hi in [("lt0.5", 0.0, 0.5), ("0.5_1.0", 0.5, 1.0), ("1.0_1.5", 1.0, 1.5), ("1.5_2.5", 1.5, 2.5), ("ge2.5", 2.5, 20.0)]:
            m = (mu >= lo) & (mu < hi)
            if m.sum() >= 50:
                ym = y[m]
                mm = mu[m]
                resid_var = float(np.mean((ym - mm) ** 2))
                mu_buckets[bname] = {
                    "n": int(m.sum()),
                    "mean_mu": float(mm.mean()),
                    "mean_y": float(ym.mean()),
                    "resid_var": resid_var,
                    "resid_var_over_mu": float(resid_var / mm.mean()) if mm.mean() > 0 else None,
                    "v3_pred_var_over_mu": float(1.0 + np.exp(V3_B0) * (mm.mean() ** (V3_B1 - 1.0))),
                }
        # Calibration of 3PT NO (y < N) for N=1,2,3,4,5 in upper-tail model_p bins
        calib_by_bin = {}
        all_p_v3, all_p_pois, all_p_nb2x, all_p_nb3x, all_hit, all_N = [], [], [], [], [], []
        for N in [1, 2, 3, 4, 5]:
            pv3 = nb_cdf_lt(np.full(len(mu), N), mu, 1.0)
            ppois = nb_cdf_lt(np.full(len(mu), N), mu, 0.0)
            p2x = nb_cdf_lt(np.full(len(mu), N), mu, 2.0)
            p3x = nb_cdf_lt(np.full(len(mu), N), mu, 3.0)
            hit = (y < N).astype(np.float64)
            all_p_v3.append(pv3); all_p_pois.append(ppois); all_p_nb2x.append(p2x); all_p_nb3x.append(p3x)
            all_hit.append(hit); all_N.append(np.full(len(mu), N))
        pv3 = np.concatenate(all_p_v3)
        ppois = np.concatenate(all_p_pois)
        p2x = np.concatenate(all_p_nb2x)
        p3x = np.concatenate(all_p_nb3x)
        hit = np.concatenate(all_hit)
        Ns = np.concatenate(all_N)
        for bname, lo, hi in [("80_85", 0.80, 0.85), ("85_90", 0.85, 0.90), ("90_95", 0.90, 0.95), ("ge95", 0.95, 1.01)]:
            m = (pv3 >= lo) & (pv3 < hi)
            if m.sum() >= 50:
                calib_by_bin[bname] = {
                    "n": int(m.sum()),
                    "v3_p": float(pv3[m].mean()),
                    "pois_p": float(ppois[m].mean()),
                    "nb2x_p": float(p2x[m].mean()),
                    "nb3x_p": float(p3x[m].mean()),
                    "emp_hit": float(hit[m].mean()),
                    "v3_minus_hit_pp": float((pv3[m].mean() - hit[m].mean()) * 100.0),
                    "pois_minus_hit_pp": float((ppois[m].mean() - hit[m].mean()) * 100.0),
                    "brier_v3": float(np.mean((pv3[m] - hit[m]) ** 2)),
                    "brier_pois": float(np.mean((ppois[m] - hit[m]) ** 2)),
                    "brier_nb2x": float(np.mean((p2x[m] - hit[m]) ** 2)),
                    "brier_nb3x": float(np.mean((p3x[m] - hit[m]) ** 2)),
                }
        res[label] = {"n_player_games": int(len(mu)), "dispersion_by_mu": mu_buckets, "upper_tail_calib": calib_by_bin}
    del cv, ho
    gc.collect()
    return res


def load_results() -> dict:
    res = {}
    with open(RESULTS_PATH) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            tk, r = d.get("ticker"), d.get("result")
            if tk and r in ("yes", "no"):
                res[tk] = 1 if r == "yes" else 0
    return res


def load_f3_3pt_no_panel(res_map: dict, box_df: pd.DataFrame, name_to_pid: dict) -> pd.DataFrame:
    # Also load multi-season player_features.pkl for long-run tpm history
    pf = pickle.load(open(PLAYER_FEATS_PKL, "rb"))[["gid", "pid", "date", "dnp", "min", "tpm"]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)
    pf["tpa"] = np.nan
    base = pq.read_table(BASE_PARQUET, columns=["pid", "player"]).to_pandas()
    for nn, pid in zip(base["player"].map(norm_name), base["pid"].astype(str)):
        name_to_pid.setdefault(nn, pid)
    del base

    all_p = pd.concat([pf[["gid", "pid", "date", "dnp", "min", "tpm", "tpa"]], box_df[["gid", "pid", "date", "dnp", "min", "tpm", "tpa"]]], ignore_index=True)
    all_p = all_p.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    del pf
    gc.collect()

    dnp_set = set(zip(box_df.loc[box_df["dnp"] == 1, "pid"], box_df.loc[box_df["dnp"] == 1, "date"]))
    hist = {}
    date_ord = pd.to_datetime(all_p["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
    pids = all_p["pid"].to_numpy()
    dnp = all_p["dnp"].to_numpy(dtype=np.int8)
    mins = all_p["min"].to_numpy(dtype=np.float32)
    tpms = all_p["tpm"].to_numpy(dtype=np.float32)
    tpas = all_p["tpa"].to_numpy(dtype=np.float32)
    changes = np.flatnonzero(pids[1:] != pids[:-1]) + 1
    starts = np.concatenate([[0], changes])
    ends = np.concatenate([changes, [len(pids)]])
    for s, e in zip(starts, ends):
        pid = str(pids[s])
        pl = (dnp[s:e] == 0) & np.isfinite(mins[s:e]) & (mins[s:e] > 0)
        if pl.any():
            hist[pid] = {
                "d": date_ord[s:e][pl],
                "min": mins[s:e][pl],
                "tpm": tpms[s:e][pl],
                "tpa": tpas[s:e][pl],
            }
    del all_p
    gc.collect()

    # Load daily v3_glm predictions for Dec 2026 to get exact mean & predictive_sd & pmf
    daily_preds = {}  # (date_et, norm_name) -> dict(mean, sd, proj_min, pmf)
    for fp in sorted(glob.glob(str(REPO / "data/predictions/nba_2026-12-??.json"))):
        dt_str = Path(fp).stem.replace("nba_", "")
        obj = json.load(open(fp))
        for k, v in (obj.get("players") or {}).items():
            th = (v.get("markets") or {}).get("player_threes")
            if isinstance(th, dict) and th.get("mean") is not None:
                daily_preds[(dt_str, norm_name(k))] = {
                    "mean": float(th["mean"]),
                    "sd": float(th["predictive_sd"]) if th.get("predictive_sd") is not None else np.nan,
                    "proj_min": float(v["projected_minutes"]) if v.get("projected_minutes") is not None else np.nan,
                    "pmf": th.get("pmf") or [],
                }

    # Read KXNBA3PT snapshots from quote_time_log
    use_cols = [
        "snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
        "minutes_to_tip", "no_bid", "no_ask", "player", "proj_minutes",
        "yes_p_raw", "model_p_raw", "model_p", "side"
    ]
    snaps = sorted(glob.glob(SNAP_GLOB))
    avail = pq.read_schema(snaps[0]).names
    ucols = [c for c in use_cols if c in avail]
    chunks = []
    for fp in snaps:
        df = pd.read_parquet(fp, columns=ucols)
        df = df[df["series"] == "KXNBA3PT"]
        if len(df) == 0:
            continue
        df = df[df["ticker"].isin(res_map)]
        if len(df) == 0:
            continue
        if "side" in df.columns:
            # Prefer NO rows if snapshot is already expanded by side, otherwise keep all and take no_ask/no_bid
            if (df["side"].astype(str).str.lower() == "no").any():
                df = df[df["side"].astype(str).str.lower() == "no"]
        chunks.append(df)
    raw = pd.concat(chunks, ignore_index=True)
    del chunks
    gc.collect()

    gs = pd.to_datetime(raw["game_start_utc"], utc=True, errors="coerce")
    raw["slate_date_et"] = gs.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    raw = raw[pd.to_numeric(raw["minutes_to_tip"], errors="coerce") >= MTT_MIN]
    raw = raw[~raw["slate_date_et"].str.slice(5, 10).isin(BAD_MMDD)]
    raw = raw.sort_values(["ticker", "snapshot_ts_utc"]).drop_duplicates("ticker", keep="last")

    raw["pname"] = raw["player"].fillna("").map(norm_name)
    raw["pid"] = raw["pname"].map(name_to_pid).fillna("")
    is_dnp = np.array([((p, d) in dnp_set) for p, d in zip(raw["pid"], raw["slate_date_et"])], dtype=bool)
    raw = raw[~is_dnp].copy()

    raw["ask"] = pd.to_numeric(raw["no_ask"], errors="coerce")
    raw["bid"] = pd.to_numeric(raw["no_bid"], errors="coerce")
    if raw["ask"].max() > 1.5:
        raw["ask"] /= 100.0
        raw["bid"] /= 100.0
    raw["spread"] = raw["ask"] - raw["bid"]
    raw["mid"] = 0.5 * (raw["ask"] + raw["bid"])
    raw = raw[
        np.isfinite(raw["ask"]) & np.isfinite(raw["bid"]) &
        (raw["ask"] >= 0.80) & (raw["ask"] < 0.995) &
        (raw["spread"] >= 0.0) & (raw["spread"] <= SPREAD_MAX + 1e-9)
    ].copy()

    raw["y_yes"] = raw["ticker"].map(res_map).astype(int)
    raw["y"] = 1 - raw["y_yes"]  # NO wins when YES loses
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw["thr"] = np.ceil(raw["line"].to_numpy(dtype=np.float64) - 1e-9).astype(int)

    # Attach model_p_use (from quote_time_log model_p_raw / 1 - yes_p_raw, cross-checked with daily_preds pmf)
    m_qtl = pd.to_numeric(raw.get("model_p_raw"), errors="coerce")
    if "yes_p_raw" in raw.columns:
        ypr = pd.to_numeric(raw["yes_p_raw"], errors="coerce")
        m_qtl = m_qtl.fillna(1.0 - ypr)
    v3_mu = np.full(len(raw), np.nan)
    v3_sd = np.full(len(raw), np.nan)
    v3_pno = np.full(len(raw), np.nan)
    v3_pmin = pd.to_numeric(raw.get("proj_minutes"), errors="coerce").to_numpy(dtype=np.float64) if "proj_minutes" in raw.columns else np.full(len(raw), np.nan)

    for i, r in enumerate(raw.itertuples(index=False)):
        dp = daily_preds.get((r.slate_date_et, r.pname))
        if dp is not None:
            v3_mu[i] = dp["mean"]
            v3_sd[i] = dp["sd"]
            if not np.isfinite(v3_pmin[i]):
                v3_pmin[i] = dp["proj_min"]
            if dp["pmf"] and r.thr > 0:
                v3_pno[i] = float(sum(dp["pmf"][:r.thr]))

    raw["v3_mu"] = v3_mu
    raw["v3_sd"] = v3_sd
    raw["v3_pno"] = v3_pno
    raw["proj_min"] = v3_pmin
    raw["model_p_use"] = np.where(np.isfinite(m_qtl.to_numpy(dtype=np.float64)), m_qtl.to_numpy(dtype=np.float64), v3_pno)
    raw = raw[np.isfinite(raw["model_p_use"])].copy()
    raw["gap"] = raw["model_p_use"] - raw["ask"]

    # Attach strictly-causal player 3PT history (< slate_date_et)
    n = len(raw)
    prior_n = np.zeros(n, dtype=np.int32)
    prior_tpm_l20 = np.full(n, np.nan)
    prior_tpm_var_mean = np.full(n, np.nan)
    prior_tpa_l20 = np.full(n, np.nan)
    prior_min_l20 = np.full(n, np.nan)
    prior_min_l3 = np.full(n, np.nan)
    prior_tpm_l3 = np.full(n, np.nan)

    pids = raw["pid"].to_numpy()
    dords = pd.to_datetime(raw["slate_date_et"]).map(datetime.toordinal).to_numpy()
    for i in range(n):
        h = hist.get(pids[i])
        if h is None:
            continue
        idx = int(np.searchsorted(h["d"], int(dords[i]), side="left"))
        if idx <= 0:
            continue
        prior_n[i] = idx
        t20 = h["tpm"][max(0, idx - 20):idx]
        t20 = t20[np.isfinite(t20)]
        m20 = h["min"][max(0, idx - 20):idx]
        a20 = h["tpa"][max(0, idx - 20):idx]
        a20 = a20[np.isfinite(a20)]
        if len(t20):
            mu20 = float(t20.mean())
            prior_tpm_l20[i] = mu20
            if len(t20) >= 3 and mu20 > 0.05:
                prior_tpm_var_mean[i] = float(t20.var(ddof=1) / mu20)
            prior_tpm_l3[i] = float(t20[-3:].mean())
        if len(m20):
            prior_min_l20[i] = float(m20.mean())
            prior_min_l3[i] = float(m20[-3:].mean())
        if len(a20):
            prior_tpa_l20[i] = float(a20.mean())

    raw["prior_n"] = prior_n
    raw["prior_tpm_l20"] = prior_tpm_l20
    raw["prior_tpm_vm"] = prior_tpm_var_mean
    raw["prior_tpa_l20"] = prior_tpa_l20
    raw["prior_min_l20"] = prior_min_l20
    raw["prior_min_l3"] = prior_min_l3
    raw["prior_tpm_l3"] = prior_tpm_l3
    raw["min_shift_vs_proj"] = raw["prior_min_l3"] - raw["proj_min"]
    raw["tpm_spike"] = raw["prior_tpm_l3"] - raw["prior_tpm_l20"]

    # Overdispersed NB2 probabilities where v3_mu is available
    has_mu = np.isfinite(raw["v3_mu"].to_numpy(dtype=np.float64))
    raw["p_nb2_2x"] = np.where(has_mu, nb_cdf_lt(raw["thr"].to_numpy(), np.nan_to_num(raw["v3_mu"].to_numpy(), nan=1.0), 2.0), raw["model_p_use"])
    raw["p_nb2_3x"] = np.where(has_mu, nb_cdf_lt(raw["thr"].to_numpy(), np.nan_to_num(raw["v3_mu"].to_numpy(), nan=1.0), 3.0), raw["model_p_use"])
    # Shrinkage toward Kalshi mid when gap >= +5pp or model_p >= 0.95
    raw["p_shrink_mid"] = np.where(
        (raw["gap"] >= 0.05) | (raw["model_p_use"] >= 0.95),
        0.25 * raw["model_p_use"] + 0.75 * raw["mid"],
        raw["model_p_use"],
    )
    raw["p_cap_mid3"] = np.minimum(raw["model_p_use"], raw["mid"] + 0.03)
    return raw


def main():
    print(f"[start] RSS={rss_mb():.1f} MB", flush=True)
    box_df, name_to_pid = parse_nba_box_3pt()
    bp54 = audit_bp54_misses(box_df)
    print(f"[bp54] traced {len(bp54)} 3PT NO misses RSS={rss_mb():.1f} MB", flush=True)

    ms_oos = audit_multiseason_oos()
    print(f"[multiseason] done RSS={rss_mb():.1f} MB", flush=True)

    res_map = load_results()
    df = load_f3_3pt_no_panel(res_map, box_df, name_to_pid)
    print(f"[f3_3pt_no] legs={len(df)} dates={df['slate_date_et'].nunique()} games={df['game_key'].nunique()} RSS={rss_mb():.1f} MB", flush=True)

    # 1. Calibration by ask band
    by_ask = {}
    for bname, lo, hi, inc in [("80_85", 0.80, 0.85, False), ("85_90", 0.85, 0.90, False), ("90_95", 0.90, 0.95, False), ("ge95", 0.95, 0.999, True), ("ge80", 0.80, 0.999, True)]:
        sub = df[(df["ask"] >= lo) & (df["ask"] <= hi)] if inc else df[(df["ask"] >= lo) & (df["ask"] < hi)]
        by_ask[bname] = eval_3pt_slice(sub, f"ask|{bname}")

    # 2. Calibration by model_p - ask gap
    by_gap = {}
    for gname, mask in [
        ("gap_lt0", df["gap"] < 0.0),
        ("gap_0_5pp", (df["gap"] >= 0.0) & (df["gap"] < 0.05)),
        ("gap_ge5pp", df["gap"] >= 0.05),
        ("gap_ge8pp", df["gap"] >= 0.08),
        ("gap_ge10pp", df["gap"] >= 0.10),
        ("model_ge95", df["model_p_use"] >= 0.95),
        ("model_ge_ask_all", df["gap"] >= 0.0),
    ]:
        by_gap[gname] = eval_3pt_slice(df[mask], f"gap|{gname}")

    # 3. Breakdown by 3PT line (N=1,2,3,4+)
    by_line = {}
    for lname, mask in [
        ("N1", df["thr"] == 1),
        ("N2", df["thr"] == 2),
        ("N3", df["thr"] == 3),
        ("N4plus", df["thr"] >= 4),
    ]:
        by_line[lname] = eval_3pt_slice(df[mask], f"line|{lname}")

    # 4. Breakdown by player archetype
    by_arch = {}
    for aname, mask in [
        ("tpa_lt2", df["prior_tpa_l20"] < 2.0),
        ("tpa_2_4", (df["prior_tpa_l20"] >= 2.0) & (df["prior_tpa_l20"] < 4.0)),
        ("tpa_ge4", df["prior_tpa_l20"] >= 4.0),
        ("vm_le1.1", df["prior_tpm_vm"] <= 1.1),
        ("vm_1.1_1.4", (df["prior_tpm_vm"] > 1.1) & (df["prior_tpm_vm"] <= 1.4)),
        ("vm_gt1.4", df["prior_tpm_vm"] > 1.4),
        ("min_shift_ge5", df["min_shift_vs_proj"] >= 5.0),
        ("min_shift_lt5", df["min_shift_vs_proj"] < 5.0),
        ("tpm_spike_ge0.8", df["tpm_spike"] >= 0.8),
        ("stretch_lowmu_hi3pa", (df["v3_mu"] < 1.0) & (df["prior_tpa_l20"] >= 2.5)),
    ]:
        by_arch[aname] = eval_3pt_slice(df[mask.fillna(False)], f"arch|{aname}")

    # 5. Candidate paper-only fixes & vetoes (evaluated against BOTH all >=80c and BP-54 model_p>=ask pool)
    base_pool = df[df["gap"] >= 0.0].copy()  # exact BP-54 model_p >= ask pool
    base_eval_all = eval_3pt_slice(df, "fix|base_all")
    base_eval_ge = eval_3pt_slice(base_pool, "fix|base_ge_ask")

    # Probability recalibration fixes on ALL >=80c legs (paired dBrier vs raw model_p_use)
    prob_fixes = {}
    for fname, pcol in [
        ("NB2_2x_excess", "p_nb2_2x"),
        ("NB2_3x_excess", "p_nb2_3x"),
        ("SHRINK_TO_MID_GAP5_OR_95", "p_shrink_mid"),
        ("CAP_MID_PLUS_3PP", "p_cap_mid3"),
        ("KALSHI_MID_BENCHMARK", "mid"),
    ]:
        b_raw = (df["model_p_use"].to_numpy() - df["y"].to_numpy()) ** 2
        b_new = (df[pcol].to_numpy() - df["y"].to_numpy()) ** 2
        db = b_new - b_raw  # negative = improvement
        g_ci = boot_mean_ci(db, df["game_key"].to_numpy(), f"pfix|{fname}|g")
        d_ci = boot_mean_ci(db, df["slate_date_et"].to_numpy(), f"pfix|{fname}|d")
        # Also evaluate if this recalibrated p is used for the model_p >= ask gate!
        sel = df[df[pcol] >= df["ask"]]
        prob_fixes[fname] = {
            "n_all": int(len(df)),
            "brier_new": float(b_new.mean()),
            "brier_raw": float(b_raw.mean()),
            "dbrier_game": g_ci,
            "dbrier_date": d_ci,
            "gate_ge_ask_eval": eval_3pt_slice(sel, f"pfix_gate|{fname}"),
        }

    # Veto rules applied to BP-54 model_p >= ask pool
    vetoes = {}
    veto_defs = [
        ("VETO_GAP_GE5PP", base_pool["gap"] < 0.05),
        ("VETO_GAP_GE8PP", base_pool["gap"] < 0.08),
        ("VETO_GAP_GE10PP", base_pool["gap"] < 0.10),
        ("VETO_MODEL_GE95_CAP", base_pool["model_p_use"] < 0.95),
        ("VETO_GAP5_OR_GE95", (base_pool["gap"] < 0.05) & (base_pool["model_p_use"] < 0.95)),
        ("VETO_MIN_SHIFT_GE5", ~(base_pool["min_shift_vs_proj"].fillna(0.0) >= 5.0)),
        ("VETO_HIGH_3PA_GE3", ~(base_pool["prior_tpa_l20"].fillna(0.0) >= 3.0)),
        ("VETO_GAP5_OR_MINSHIFT5", (base_pool["gap"] < 0.05) & ~(base_pool["min_shift_vs_proj"].fillna(0.0) >= 5.0)),
        ("VETO_N_LE3_GAP5", ~((base_pool["thr"] <= 3) & (base_pool["gap"] >= 0.05))),
    ]
    base_bust = base_eval_ge["bust"]
    base_roi = base_eval_ge["roi_ceil"]
    for vname, keep_mask in veto_defs:
        kept = base_pool[keep_mask]
        dropped = base_pool[~keep_mask]
        ke = eval_3pt_slice(kept, f"veto_kept|{vname}")
        de = eval_3pt_slice(dropped, f"veto_drop|{vname}")
        vetoes[vname] = {
            "kept": ke,
            "dropped": de,
            "dbust_kept_minus_base_pp": (ke["bust"] - base_bust) * 100.0 if ke.get("n") else None,
            "droi_kept_minus_base_pp": (ke["roi_ceil"] - base_roi) * 100.0 if (ke.get("n") and base_roi is not None) else None,
        }

    # BH / Holm across probability fix dBrier p-values & veto kept ROI p-values
    p_keys, p_vals_g, p_vals_d = [], [], []
    for fname, fv in prob_fixes.items():
        if fv["dbrier_game"]["p_two"] is not None:
            p_keys.append(f"dBrier|{fname}")
            p_vals_g.append(fv["dbrier_game"]["p_two"])
            p_vals_d.append(fv["dbrier_date"]["p_two"])
    for vname, vv in vetoes.items():
        if vv["kept"].get("p_gt0_game") is not None:
            p_keys.append(f"veto_ROI_gt0|{vname}")
            p_vals_g.append(vv["kept"]["p_gt0_game"])
            p_vals_d.append(vv["kept"]["p_gt0_date"])
    qbh_g, qh_g = bh_holm(p_vals_g)
    qbh_d, qh_d = bh_holm(p_vals_d)
    multiplicity = [
        {"test": k, "p_game": pg, "q_bh_game": qbg, "q_holm_game": qhg, "p_date": pd_, "q_bh_date": qbd, "q_holm_date": qhd}
        for k, pg, qbg, qhg, pd_, qbd, qhd in zip(p_keys, p_vals_g, qbh_g, qh_g, p_vals_d, qbh_d, qh_d)
    ]

    out = {
        "meta": {
            "f3_3pt_no_ge80_n": int(len(df)),
            "f3_3pt_no_dates": int(df["slate_date_et"].nunique()),
            "f3_3pt_no_games": int(df["game_key"].nunique()),
            "date_min_et": str(df["slate_date_et"].min()),
            "date_max_et": str(df["slate_date_et"].max()),
            "B_boot": B_BOOT,
            "peak_rss_mb": round(rss_mb(), 1),
        },
        "bp54_misses": bp54,
        "multiseason_oos": ms_oos,
        "f3_by_ask": by_ask,
        "f3_by_gap": by_gap,
        "f3_by_line": by_line,
        "f3_by_archetype": by_arch,
        "base_all_ge80": base_eval_all,
        "base_model_ge_ask": base_eval_ge,
        "prob_fixes": prob_fixes,
        "vetoes": vetoes,
        "multiplicity": multiplicity,
    }
    out_path = OUT_DIR / "part2_results.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"[done] wrote {out_path} peak_rss={rss_mb():.1f} MB", flush=True)


if __name__ == "__main__":
    main()
