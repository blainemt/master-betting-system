#!/usr/bin/env python3
"""CoS-065 Track 2B (MR-75): Tail-Bust / Ceiling-Hazard Classifier & Empirical 99%+ Leg Filter.

Covers:
  1. Zero-leakage strictly causal (.shift(1) / < game_date) NBA tail-bust & ceiling/floor-hazard
     feature engine unified across 2023-26 player_features.pkl + Dec-2026 nba_box (ET dates).
  2. Strict mutation / zero-leakage unit test (max_abs_diff == 0.0).
  3. Multi-season expanding walk-forward (F1: 2023-24->2024-25, F2: 2023-25->2025-26) on NBA props
     (fs_parlay_legs.parquet, YES & NO separate, ZERO synthetic translated_main_fair ROI claims).
  4. Full multi-date Dec-2026 real-Kalshi zero-refit benchmark (quote_time_log + results.jsonl,
     BOTH all-settled incl. DNP and played-only; plus real_kalshi_combos.jsonl bust autopsy;
     plus shadow_quotes.db RO fill-conditional maker adverse-selection sim).
  5. NHL Track 1B (a74e4360f) real-Kalshi OOS check for X1 (1+ pts NO), X2 (2+ pts NO PP>=2.5 L5),
     X1 U X2, and X5 (Kalshi SPREAD NO 0.80-0.899) + Kaapo Kakko Nov 21 check.

Strict guardrails:
  - Read-only on all DBs (?mode=ro) and data files. Zero live wiring.
  - Memory-lean (<500 MB peak RSS), 2 threads, gc.collect() between phases.
  - Deterministic (SEED=20261223), B=2000 game-clustered & date-clustered 95% CIs, BH & Holm.
  - Exact Kalshi taker ceil fee ceil(7*p*(1-p))/100 & continuous 0.07*p*(1-p) alongside.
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
import sqlite3
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaincc, betainc
from catboost import CatBoostClassifier, Pool

REPO = Path("/workspace/master-betting")
OUT_DIR = REPO / "research/model_researcher/cos065_track2b_tail_bust_2026-12-23"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261223
B = 2000
ET = ZoneInfo("America/New_York")
STATS = ("pts", "reb", "ast", "tpm")
STAT_IDX = {s: i for i, s in enumerate(STATS)}
BAD_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05

SERIES_TO_STAT = {
    "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
    "KXNBAREB": "reb", "KXNBAREBPROT": "reb",
    "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm",
}

T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 9) - 1e-12) / 100.0


def fee_taker_cont(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(np.round(1.75 * p * (1.0 - p), 9) - 1e-12) / 100.0


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return [None, None]
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def ece_10bin(p, y, bins=10):
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if len(p) == 0:
        return None
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    n = len(p)
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p <= hi if i == bins - 1 else p < hi)
        if m.any():
            ece += (m.sum() / n) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(ece)


def bh_holm(pvals):
    m = len(pvals)
    bh = [None] * m
    holm = [None] * m
    valid = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    k = len(valid)
    if k == 0:
        return bh, holm
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for rank in range(k, 0, -1):
        idx, pv = valid[rank - 1]
        q = min(running, pv * k / rank)
        running = q
        bh[idx] = float(min(1.0, q))
    running = 0.0
    for rank in range(1, k + 1):
        idx, pv = valid[rank - 1]
        q = max(running, pv * (k - rank + 1))
        running = q
        holm[idx] = float(min(1.0, q))
    return bh, holm


def cluster_boot_mean(vals, clusters, seed, Bn=B, direction="lt0"):
    vals = np.asarray(vals, dtype=np.float64)
    if len(vals) == 0:
        return {"mean": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    sums = np.bincount(inv, weights=vals, minlength=C)
    cnts = np.bincount(inv, minlength=C).astype(np.float64)
    est = float(vals.mean())
    if C < 2:
        return {"mean": est, "ci95": [est, est], "p_raw": 1.0, "n_clusters": C}
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ cnts, 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    if direction == "lt0":
        p_raw = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    else:
        p_raw = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"mean": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_clusters": C}


def cluster_boot_diff_two_masks(vals, mask_a, mask_b, clusters, seed, Bn=B, direction="lt0"):
    """Cluster-bootstrap mean(vals[mask_a]) - mean(vals[mask_b]) on shared clusters."""
    vals = np.asarray(vals, dtype=np.float64)
    ma = np.asarray(mask_a, dtype=bool)
    mb = np.asarray(mask_b, dtype=bool)
    na, nb = int(ma.sum()), int(mb.sum())
    if na == 0 or nb == 0:
        return {"diff": None, "ci95": [None, None], "p_raw": None, "n_a": na, "n_b": nb}
    est = float(vals[ma].mean() - vals[mb].mean())
    u_cl, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = len(u_cl)
    if C < 2:
        return {"diff": est, "ci95": [est, est], "p_raw": 1.0, "n_a": na, "n_b": nb}
    sa = np.bincount(inv[ma], weights=vals[ma], minlength=C)
    ca = np.bincount(inv[ma], minlength=C).astype(np.float64)
    sb = np.bincount(inv[mb], weights=vals[mb], minlength=C)
    cb = np.bincount(inv[mb], minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    da = (W @ sa) / np.maximum(W @ ca, 1e-12)
    db = (W @ sb) / np.maximum(W @ cb, 1e-12)
    valid = ((W @ ca) > 0) & ((W @ cb) > 0)
    diffs = (da - db)[valid]
    if len(diffs) < 10:
        return {"diff": est, "ci95": [est, est], "p_raw": 1.0, "n_a": na, "n_b": nb}
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    if direction == "lt0":
        p_raw = float((np.sum(diffs >= 0.0) + 1) / (len(diffs) + 1))
    else:
        p_raw = float((np.sum(diffs <= 0.0) + 1) / (len(diffs) + 1))
    return {"diff": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_a": na, "n_b": nb, "n_clusters": C}


def cluster_boot_roi(y, cost, mask, clusters, seed, Bn=B):
    mask = np.asarray(mask, dtype=bool)
    n_tr = int(mask.sum())
    if n_tr == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    y_m = np.asarray(y, dtype=np.float64)[mask]
    c_m = np.asarray(cost, dtype=np.float64)[mask]
    prof = y_m - c_m
    roi = float(prof.sum() / max(c_m.sum(), 1e-12))
    _, inv = np.unique(np.asarray(clusters, dtype=str)[mask], return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"n": n_tr, "roi": roi, "ci95": [roi, roi], "p_le0": 1.0, "n_clusters": C}
    sums = np.bincount(inv, weights=prof, minlength=C)
    caps = np.bincount(inv, weights=c_m, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ caps, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"n": n_tr, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def score_summary(y, p, p_ref, gids, dates, seed_base):
    y = np.asarray(y, dtype=np.float64)
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    p_ref = np.clip(np.asarray(p_ref, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    br = (p - y) ** 2
    br_ref = (p_ref - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    ll_ref = -(y * np.log(p_ref) + (1.0 - y) * np.log(1.0 - p_ref))
    db = br - br_ref
    dl = ll - ll_ref
    return {
        "n": int(len(y)),
        "hit_rate": float(y.mean()),
        "bust_rate": float(1.0 - y.mean()),
        "brier": float(br.mean()),
        "logloss": float(ll.mean()),
        "ece": ece_10bin(p, y),
        "dBrier": float(db.mean()),
        "dBrier_gid": cluster_boot_mean(db, gids, seed_base + 1, direction="lt0"),
        "dBrier_date": cluster_boot_mean(db, dates, seed_base + 2, direction="lt0"),
        "dLogLoss": float(dl.mean()),
        "dLogLoss_gid": cluster_boot_mean(dl, gids, seed_base + 3, direction="lt0"),
        "dLogLoss_date": cluster_boot_mean(dl, dates, seed_base + 4, direction="lt0"),
    }


# ---------------------------------------------------------------------------
# 1. Unified NBA Box Score Loader (Historical player_features + Dec-2026 ET nba_box)
# ---------------------------------------------------------------------------
def parse_nba_box_et():
    name_to_pid = {}
    rows = []
    team_rows = []
    for p in sorted(glob.glob(str(REPO / "data/raw/nba_box/*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw_dt = str(d.get("date", ""))
        date_utc = raw_dt[:10]
        try:
            dt_utc = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
            date_et = dt_utc.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = date_utc
        gid = str(d.get("id", ""))
        comps = d.get("competitors", []) or []
        home = away = None
        score = {}
        periods = 0
        for c in comps:
            abbr = c.get("abbr")
            score[abbr] = float(c.get("score", 0) or 0)
            if c.get("homeAway") == "home":
                home = abbr
            else:
                away = abbr
            periods = max(periods, len(c.get("linescores", []) or []))
        players_list = d.get("players", []) or []
        if not players_list:
            continue
        teams_in_box = [tobj["team"]["abbreviation"] for tobj in players_list if tobj.get("team")]
        for tobj in players_list:
            team = tobj["team"]["abbreviation"]
            if home is not None and away is not None:
                opp = away if team == home else home
                is_home = int(team == home)
            else:
                others = [t for t in teams_in_box if t != team]
                opp = others[0] if others else ""
                is_home = 0
            tpts = score.get(team, np.nan)
            opts = score.get(opp, np.nan)
            tmargin = (tpts - opts) if (np.isfinite(tpts) and np.isfinite(opts)) else np.nan
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(ath.get("id", ""))
                    if pid and nk:
                        name_to_pid.setdefault(nk, pid)
                    vals = a.get("stats", [])

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan

                    mins = num(gv("MIN", "minutes"))
                    pts = num(gv("PTS", "points"))
                    reb = num(gv("REB", "rebounds"))
                    ast = num(gv("AST", "assists"))
                    tp = gv("3PT")
                    tpm = np.nan
                    if tp is not None:
                        try:
                            tpm = float(str(tp).split("-")[0])
                        except Exception:
                            tpm = np.nan
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mins)) or mins <= 0)
                    starter = int(bool(a.get("starter")))
                    rows.append({
                        "gid": gid, "date": date_et, "pid": pid, "name_norm": nk, "player": nm,
                        "team": team, "opp": opp, "home": is_home, "starter": starter, "dnp": dnp,
                        "min": 0.0 if dnp else mins,
                        "pts": np.nan if dnp else pts,
                        "reb": np.nan if dnp else reb,
                        "ast": np.nan if dnp else ast,
                        "tpm": np.nan if dnp else tpm,
                        "margin": tmargin,
                        "periods": periods if periods > 0 else 4,
                        "team_pts": tpts,
                    })
            team_rows.append({
                "gid": gid, "date": date_et, "team": team, "opp": opp, "home": is_home,
                "margin": tmargin, "periods": periods if periods > 0 else 4, "team_pts": tpts,
            })
    return pd.DataFrame(rows), pd.DataFrame(team_rows), name_to_pid


def load_unified_nba_logs():
    """Combine historical player_features.pkl (2023-26) + Dec-2026 nba_box (ET) into one causal log."""
    pf = pickle.load(open(REPO / "data/nba_factors/player_features.pkl", "rb"))[
        ["gid", "pid", "date", "team", "opp", "home", "starter", "dnp", "min", "pts", "reb", "ast", "tpm", "margin", "periods"]
    ].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)

    tg = pickle.load(open(REPO / "data/nba_factors/team_games.pkl", "rb"))[
        ["gid", "date", "team", "opp", "home", "margin", "periods", "pts"]
    ].copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = pd.to_datetime(tg["date"]).dt.strftime("%Y-%m-%d")
    tg = tg.rename(columns={"pts": "team_pts"})

    box_et, team_box_et, name_to_pid = parse_nba_box_et()

    # Also build name_to_pid from fs_nba_base for any historical player names
    base = pd.read_parquet(REPO / "research/freebuff_runs/fs_nba_base.parquet", columns=["gid", "pid", "player"])
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["nn"] = base["player"].map(norm_name)
    gid_nn_to_pid = dict(zip(zip(base["gid"], base["nn"]), base["pid"]))
    for nn, pid in zip(base["nn"], base["pid"]):
        name_to_pid.setdefault(nn, pid)
    del base

    # Combine player logs
    cols = ["gid", "pid", "date", "team", "opp", "home", "starter", "dnp", "min", "pts", "reb", "ast", "tpm", "margin", "periods"]
    all_p = pd.concat([pf[cols], box_et[cols]], ignore_index=True)
    all_p = all_p.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)

    # Combine team logs
    tcols = ["gid", "date", "team", "opp", "home", "margin", "periods", "team_pts"]
    all_t = pd.concat([tg[tcols], team_box_et[tcols]], ignore_index=True)
    all_t = all_t.drop_duplicates(["team", "date", "gid"]).sort_values(["team", "date", "gid"]).reset_index(drop=True)

    del pf, tg, team_box_et
    gc.collect()
    log(f"Unified NBA logs: {len(all_p)} player-games ({all_p['pid'].nunique()} pids, {all_p['date'].min()}..{all_p['date'].max()}), {len(all_t)} team-games")
    return all_p, all_t, box_et, gid_nn_to_pid, name_to_pid


# ---------------------------------------------------------------------------
# 2. Strictly Causal Tail-Bust & Ceiling/Floor-Hazard Feature Index
# ---------------------------------------------------------------------------
def build_causal_team_priors(all_t: pd.DataFrame):
    """Strictly causal (< date) team priors: prior_rating, prior_ot_rate, prior_blow_rate, prior_pts."""
    t_priors = {}
    for team, grp in all_t.groupby("team", sort=False):
        dates = grp["date"].to_numpy()
        margins = grp["margin"].to_numpy(dtype=np.float64)
        periods = grp["periods"].to_numpy(dtype=np.float64)
        tpts = grp["team_pts"].to_numpy(dtype=np.float64)
        n_m = 0
        s_m = 0.0
        n_ot = 0
        n_bl = 0
        n_pt = 0
        s_pt = 0.0
        # Handle same-date grouping strictly: snapshot BEFORE updating with current date
        i = 0
        L = len(dates)
        while i < L:
            d = dates[i]
            j = i
            while j < L and dates[j] == d:
                j += 1
            pr = s_m / (n_m + 10.0)  # shrunk net rating
            ot_r = (n_ot + 0.3) / (n_m + 5.0)
            bl_r = (n_bl + 1.0) / (n_m + 5.0)
            ppg = (s_pt + 5.0 * 114.0) / (n_pt + 5.0)
            t_priors[(team, d)] = (pr, ot_r, bl_r, ppg)
            for k in range(i, j):
                if np.isfinite(margins[k]):
                    s_m += margins[k]
                    n_m += 1
                    if abs(margins[k]) >= 15.0:
                        n_bl += 1
                    if np.isfinite(periods[k]) and periods[k] > 4:
                        n_ot += 1
                if np.isfinite(tpts[k]):
                    s_pt += tpts[k]
                    n_pt += 1
            i = j
    return t_priors


class CausalPlayerHistory:
    """Compact per-player sorted history enabling strictly causal (< date) exact tail-feature queries."""

    def __init__(self, all_p: pd.DataFrame):
        self.hist = {}
        # Convert dates to integer ordinals for ultra-fast binary search
        date_ord = pd.to_datetime(all_p["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
        pids = all_p["pid"].to_numpy()
        dnp = all_p["dnp"].to_numpy(dtype=np.int8)
        starter = all_p["starter"].to_numpy(dtype=np.int8)
        mins = all_p["min"].to_numpy(dtype=np.float32)
        pts = all_p["pts"].to_numpy(dtype=np.float32)
        reb = all_p["reb"].to_numpy(dtype=np.float32)
        ast = all_p["ast"].to_numpy(dtype=np.float32)
        tpm = all_p["tpm"].to_numpy(dtype=np.float32)

        # Group slices (all_p is already sorted by pid, date, gid)
        changes = np.flatnonzero(pids[1:] != pids[:-1]) + 1
        starts = np.concatenate([[0], changes])
        ends = np.concatenate([changes, [len(pids)]])

        for s, e in zip(starts, ends):
            pid = str(pids[s])
            d_all = date_ord[s:e]
            dnp_all = dnp[s:e]
            played = (dnp_all == 0) & np.isfinite(mins[s:e]) & (mins[s:e] > 0)
            self.hist[pid] = {
                "d_all": d_all,
                "dnp_all": dnp_all,
                "d_pl": d_all[played],
                "min": mins[s:e][played],
                "starter": starter[s:e][played],
                "stats": (
                    pts[s:e][played],
                    reb[s:e][played],
                    ast[s:e][played],
                    tpm[s:e][played],
                ),
            }


FEAT_NAMES = [
    "prior_n_log",
    "emp_bust_all",
    "emp_bust_20",
    "emp_bust_10",
    "ever_busted_10",
    "ever_busted_20",
    "ever_busted_40",
    "n_busts_20",
    "games_since_bust",
    "margin_extreme_to_K",
    "margin_q95_q05_to_K",
    "z_rung",
    "poisson_bust_p",
    "nb_bust_p",
    "var_to_mean_40",
    "upper_tail_ratio",
    "min_mean_20",
    "min_sd_20",
    "min_min_10",
    "min_max_10",
    "min_trend",
    "starter_rate_10",
    "role_flip_vol",
    "prior_dnp_rate_10",
    "days_since_played",
    "b2b_flag",
    "abs_spread_proxy",
    "team_ot_rate",
    "team_blow_rate",
    "pace_proxy",
    "is_ast",
    "is_tpm",
    "is_reb",
    "low_count_flag",
    "line_val",
    "market_logit",
]


def extract_tail_features(df: pd.DataFrame, phist: CausalPlayerHistory, t_priors: dict) -> np.ndarray:
    """Fast strictly causal (< game_date) tail-bust / ceiling-floor hazard features.
    Caches per-(pid, date, stat) rolling summaries and vectorizes Poisson/NB tail probs via C ufuncs.
    """
    n = len(df)
    X = np.zeros((n, len(FEAT_NAMES)), dtype=np.float32)

    pids = df["pid"].astype(str).to_numpy()
    dates_str = df["date"].astype(str).str[:10].to_numpy()
    date_ords = pd.to_datetime(dates_str).map(datetime.toordinal).to_numpy(dtype=np.int32)
    stats = df["stat"].astype(str).to_numpy()
    lines = df["line"].to_numpy(dtype=np.float64)
    side_yes = df["side_yes"].to_numpy(dtype=np.int8)
    fairs = np.clip(df["fair"].to_numpy(dtype=np.float64), 1e-5, 1.0 - 1e-5)
    mlogits = np.log(fairs / (1.0 - fairs))
    teams = df["team"].astype(str).to_numpy() if "team" in df.columns else np.full(n, "")
    opps = df["opp"].astype(str).to_numpy() if "opp" in df.columns else np.full(n, "")
    homes = df["home"].fillna(0).to_numpy(dtype=np.float64) if "home" in df.columns else np.zeros(n)

    hist_map = phist.hist
    pg_cache = {}

    mu_arr = np.full(n, np.nan, dtype=np.float64)
    var_arr = np.full(n, np.nan, dtype=np.float64)
    K_arr = np.ceil(lines - 1e-9).astype(np.int32)

    for i in range(n):
        pid = pids[i]
        d_ord = int(date_ords[i])
        d_str = dates_str[i]
        st = stats[i]
        s_idx = STAT_IDX.get(st, 0)
        line = lines[i]
        K = int(K_arr[i])
        sy = int(side_yes[i])

        tp = t_priors.get((teams[i], d_str), (0.0, 0.06, 0.20, 114.0))
        op = t_priors.get((opps[i], d_str), (0.0, 0.06, 0.20, 114.0))
        hr = tp[0] if homes[i] == 1 else op[0]
        ar = op[0] if homes[i] == 1 else tp[0]
        abs_sp = abs((hr - ar) + 2.5)
        ot_r = 0.5 * (tp[1] + op[1])
        bl_r = 0.5 * (tp[2] + op[2])
        pace = tp[3] + op[3]

        X[i, 26] = abs_sp
        X[i, 27] = ot_r
        X[i, 28] = bl_r
        X[i, 29] = pace
        X[i, 30] = 1.0 if st == "ast" else 0.0
        X[i, 31] = 1.0 if st == "tpm" else 0.0
        X[i, 32] = 1.0 if st == "reb" else 0.0
        X[i, 33] = 1.0 if (st in ("ast", "tpm") and K <= 4) else 0.0
        X[i, 34] = line
        X[i, 35] = mlogits[i]

        ckey = (pid, d_ord, s_idx)
        cached = pg_cache.get(ckey)
        if cached is None:
            h = hist_map.get(pid)
            if h is None:
                cached = False
            else:
                idx_pl = int(np.searchsorted(h["d_pl"], d_ord, side="left"))
                idx_all = int(np.searchsorted(h["d_all"], d_ord, side="left"))
                prior_dnp_10 = float(h["dnp_all"][max(0, idx_all - 10):idx_all].mean()) if idx_all > 0 else 0.1
                if idx_pl == 0:
                    cached = ("cold", prior_dnp_10)
                else:
                    vals_all = h["stats"][s_idx][:idx_pl]
                    if not np.isfinite(vals_all).all():
                        vals_all = vals_all[np.isfinite(vals_all)]
                    n_pl = len(vals_all)
                    if n_pl == 0:
                        cached = ("cold", prior_dnp_10)
                    else:
                        v40 = vals_all[max(0, n_pl - 40):n_pl]
                        v20 = vals_all[max(0, n_pl - 20):n_pl]
                        v10 = vals_all[max(0, n_pl - 10):n_pl]
                        m_all = h["min"][:idx_pl]
                        m20 = m_all[max(0, len(m_all) - 20):len(m_all)]
                        m10 = m_all[max(0, len(m_all) - 10):len(m_all)]
                        m5 = m_all[max(0, len(m_all) - 5):len(m_all)]
                        min_mean_20 = float(m20.mean())
                        min_sd_20 = float(m20.std()) if len(m20) > 1 else 4.0
                        min_min_10 = float(m10.min())
                        min_max_10 = float(m10.max())
                        min_trend = float(m5.mean()) - min_mean_20
                        st10 = h["starter"][max(0, idx_pl - 10):idx_pl]
                        sr10 = float(st10.mean())
                        rfv = sr10 * (1.0 - sr10)
                        days_since = float(min(30, d_ord - int(h["d_pl"][idx_pl - 1])))
                        b2b = 1.0 if days_since <= 1.0 else 0.0

                        mean_20 = float(v20.mean())
                        sd_20 = float(v20.std()) if len(v20) > 1 else max(0.8, math.sqrt(max(mean_20, 0.5)))
                        s20 = np.sort(v20)
                        med_20 = float(s20[len(s20) // 2])
                        max_20 = float(s20[-1])
                        min_20 = float(s20[0])

                        mean_40 = float(v40.mean())
                        var_40 = float(v40.var()) if len(v40) > 1 else max(mean_40 * 1.3, 0.5)
                        vtm = min(10.0, var_40 / max(mean_40, 0.25))
                        s40 = np.sort(v40)
                        l40 = len(s40)
                        q90_40 = float(s40[int(0.90 * (l40 - 1))])
                        q95_40 = float(s40[int(0.95 * (l40 - 1))])
                        q05_40 = float(s40[int(0.05 * (l40 - 1))])
                        utr = (q90_40 - med_20) / max(1.0, med_20)

                        cached = (
                            vals_all, v40, v20, v10, n_pl,
                            mean_20, sd_20, max_20, min_20,
                            var_40, vtm, q95_40, q05_40, utr,
                            min_mean_20, min_sd_20, min_min_10, min_max_10, min_trend,
                            sr10, rfv, prior_dnp_10, days_since, b2b,
                        )
            pg_cache[ckey] = cached

        if cached is False or (isinstance(cached, tuple) and isinstance(cached[0], str)):
            X[i, 1:4] = 1.0 - fairs[i]
            X[i, 8] = 10.0
            X[i, 12] = 1.0 - fairs[i]
            X[i, 13] = 1.0 - fairs[i]
            X[i, 14] = 1.5
            X[i, 16] = 20.0
            X[i, 23] = cached[1] if isinstance(cached, tuple) else 0.1
            X[i, 24] = 7.0
            continue

        (
            vals_all, v40, v20, v10, n_pl,
            mean_20, sd_20, max_20, min_20,
            var_40, vtm, q95_40, q05_40, utr,
            min_mean_20, min_sd_20, min_min_10, min_max_10, min_trend,
            sr10, rfv, prior_dnp_10, days_since, b2b,
        ) = cached

        if sy == 0:
            b_all = vals_all >= K
            b40 = v40 >= K
            b20 = v20 >= K
            b10 = v10 >= K
            margin_ext = max_20 - K
            margin_q = q95_40 - K
            z_rung = (K - mean_20) / max(sd_20, 0.5)
        else:
            b_all = vals_all < K
            b40 = v40 < K
            b20 = v20 < K
            b10 = v10 < K
            margin_ext = K - min_20
            margin_q = K - q05_40
            z_rung = (mean_20 - K) / max(sd_20, 0.5)

        n_ba = int(b_all.sum())
        n_b20 = int(b20.sum())
        n_b10 = int(b10.sum())
        if n_ba > 0:
            gsb = float(min(60, n_pl - 1 - int(np.flatnonzero(b_all)[-1])))
        else:
            gsb = 60.0

        X[i, 0] = math.log1p(n_pl)
        X[i, 1] = (n_ba + 0.5) / (n_pl + 2.5)
        X[i, 2] = (n_b20 + 0.25) / (len(v20) + 1.25)
        X[i, 3] = (n_b10 + 0.25) / (len(v10) + 1.25)
        X[i, 4] = 1.0 if n_b10 > 0 else 0.0
        X[i, 5] = 1.0 if n_b20 > 0 else 0.0
        X[i, 6] = 1.0 if b40.any() else 0.0
        X[i, 7] = float(n_b20)
        X[i, 8] = gsb
        X[i, 9] = margin_ext
        X[i, 10] = margin_q
        X[i, 11] = z_rung
        X[i, 14] = vtm
        X[i, 15] = utr
        X[i, 16] = min_mean_20
        X[i, 17] = min_sd_20
        X[i, 18] = min_min_10
        X[i, 19] = min_max_10
        X[i, 20] = min_trend
        X[i, 21] = sr10
        X[i, 22] = rfv
        X[i, 23] = prior_dnp_10
        X[i, 24] = days_since
        X[i, 25] = b2b
        mu_arr[i] = max(mean_20, 0.05)
        var_arr[i] = var_40

    valid = np.isfinite(mu_arr) & (K_arr >= 1)
    if valid.any():
        Kv = K_arr[valid].astype(np.float64)
        muv = mu_arr[valid]
        varv = var_arr[valid]
        syv = side_yes[valid]
        p_lt = np.clip(gammaincc(Kv, muv), 0.0, 1.0)
        pois_p = np.where(syv == 0, 1.0 - p_lt, p_lt)

        od = varv > (muv * 1.05)
        nb_p = pois_p.copy()
        if od.any():
            r_nb = (muv[od] ** 2) / np.maximum(varv[od] - muv[od], 1e-4)
            q_nb = 1.0 - (r_nb / (r_nb + muv[od]))
            p_ge_nb = np.clip(betainc(Kv[od], r_nb, q_nb), 0.0, 1.0)
            nb_p[od] = np.where(syv[od] == 0, p_ge_nb, 1.0 - p_ge_nb)

        X[valid, 12] = pois_p.astype(np.float32)
        X[valid, 13] = nb_p.astype(np.float32)

    return X


def run_leakage_mutation_test(all_p: pd.DataFrame, all_t: pd.DataFrame, sample_df: pd.DataFrame, cutoff_date: str):
    """Mutate ALL games with date >= cutoff_date and assert max_abs_diff == 0.0 for legs on date <= cutoff_date."""
    sub = sample_df[sample_df["date"] <= cutoff_date].head(300).reset_index(drop=True)
    if len(sub) == 0:
        return {"passed": False, "n_checked": 0, "max_abs_diff": None}
    ph1 = CausalPlayerHistory(all_p)
    tp1 = build_causal_team_priors(all_t)
    X1 = extract_tail_features(sub, ph1, tp1)

    rng = np.random.default_rng(SEED + 99)
    p_mut = all_p.copy()
    m_p = p_mut["date"] >= cutoff_date
    for col in ("pts", "reb", "ast", "tpm", "min"):
        p_mut.loc[m_p, col] = rng.uniform(0, 60, size=int(m_p.sum()))
    t_mut = all_t.copy()
    m_t = t_mut["date"] >= cutoff_date
    t_mut.loc[m_t, "margin"] = rng.uniform(-40, 40, size=int(m_t.sum()))
    t_mut.loc[m_t, "team_pts"] = rng.uniform(70, 150, size=int(m_t.sum()))

    ph2 = CausalPlayerHistory(p_mut)
    tp2 = build_causal_team_priors(t_mut)
    X2 = extract_tail_features(sub, ph2, tp2)

    diff = float(np.max(np.abs(X1 - X2)))
    del p_mut, t_mut, ph1, ph2
    gc.collect()
    return {"passed": bool(diff == 0.0), "n_checked": int(len(sub)), "cutoff_date": cutoff_date, "max_abs_diff": diff}


# ---------------------------------------------------------------------------
# 3. Models: B1_recal, M_tail_logit, M_tail_cb, M_tail_ens, Deterministic F_struct
# ---------------------------------------------------------------------------
def fit_platt(p_tr, y_tr):
    z = logit(p_tr)
    y = np.asarray(y_tr, dtype=np.float64)

    def obj(theta):
        a, b = theta
        pp = expit(np.clip(a + b * z, -30, 30))
        nll = -np.mean(y * np.log(np.clip(pp, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - pp, 1e-12, 1.0)))
        return nll + 1e-4 * (a * a + (b - 1.0) ** 2)

    res = minimize(obj, x0=np.array([0.0, 1.0]), method="BFGS")
    return {"a": float(res.x[0]), "b": float(res.x[1])}


def apply_platt(cal, p):
    return np.clip(expit(np.clip(cal["a"] + cal["b"] * logit(p), -30, 30)), 1e-6, 1.0 - 1e-6)


def fit_residual_logit(X_tr, y_tr, off_tr, l2=5e-3):
    mu = np.nanmean(X_tr, axis=0)
    sd = np.nanstd(X_tr, axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    Xn = np.clip(np.nan_to_num((X_tr - mu) / sd, nan=0.0), -6.0, 6.0)
    X_aug = np.column_stack([np.ones(len(Xn)), Xn])
    y = np.asarray(y_tr, dtype=np.float64)
    off = np.asarray(off_tr, dtype=np.float64)
    d = X_aug.shape[1]

    def obj_and_grad(w):
        z = np.clip(off + X_aug @ w, -30, 30)
        p = expit(z)
        nll = -np.mean(y * np.log(np.clip(p, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-12, 1.0)))
        pen = 0.5 * l2 * np.sum(w[1:] ** 2)
        g = (X_aug.T @ (p - y)) / len(y)
        g[1:] += l2 * w[1:]
        return nll + pen, g

    res = minimize(obj_and_grad, x0=np.zeros(d), jac=True, method="L-BFGS-B", options={"maxiter": 120})
    return {"w": res.x.tolist(), "mu": mu.tolist(), "sd": sd.tolist()}


def predict_residual_logit(model, X, off):
    mu = np.asarray(model["mu"], dtype=np.float64)
    sd = np.asarray(model["sd"], dtype=np.float64)
    w = np.asarray(model["w"], dtype=np.float64)
    Xn = np.clip(np.nan_to_num((X - mu) / sd, nan=0.0), -6.0, 6.0)
    z = np.asarray(off, dtype=np.float64) + w[0] + Xn @ w[1:]
    return np.clip(expit(np.clip(z, -30, 30)), 1e-6, 1.0 - 1e-6)


def fit_residual_catboost(X_fit, y_fit, off_fit, X_val, y_val, off_val, seed):
    pfit = Pool(X_fit, label=y_fit, baseline=np.asarray(off_fit, dtype=np.float64))
    pval = Pool(X_val, label=y_val, baseline=np.asarray(off_val, dtype=np.float64))
    cb = CatBoostClassifier(
        iterations=200, learning_rate=0.04, depth=4, l2_leaf_reg=10.0,
        loss_function="Logloss", eval_metric="Logloss",
        random_seed=seed, verbose=False, thread_count=2,
        early_stopping_rounds=25, allow_writing_files=False,
    )
    cb.fit(pfit, eval_set=pval, use_best_model=True)
    return cb


def predict_residual_catboost(cb, X, off):
    pool = Pool(X, baseline=np.asarray(off, dtype=np.float64))
    return np.clip(cb.predict_proba(pool)[:, 1], 1e-6, 1.0 - 1e-6)


def struct_filter_masks(X: np.ndarray, side_yes: int):
    """Deterministic zero-ML structural exclusion filters."""
    prior_n = np.expm1(X[:, 0])
    emp_bust_all = X[:, 1]
    ever_b20 = X[:, 5]
    ever_b40 = X[:, 6]
    margin_ext = X[:, 9]
    min_min_10 = X[:, 18]
    min_trend = X[:, 20]
    prior_dnp_10 = X[:, 23]
    low_count = X[:, 33]

    f_no_bust20 = (prior_n >= 10) & (ever_b20 == 0)
    if side_yes == 0:
        f_strict = (
            (prior_n >= 15) & (ever_b20 == 0) & (emp_bust_all <= 0.04)
            & (margin_ext <= -1.0) & (min_trend <= 3.5)
        )
        f_ex_lowcount = ~((low_count == 1) & (ever_b40 == 1))
    else:
        f_strict = (
            (prior_n >= 15) & (ever_b20 == 0) & (emp_bust_all <= 0.04)
            & (margin_ext <= 0.0) & (min_min_10 >= 18.0) & (prior_dnp_10 <= 0.10)
        )
        f_ex_lowcount = (min_min_10 >= 15.0) & (prior_dnp_10 <= 0.15)
    return {
        "F_no_bust20": f_no_bust20,
        "F_strict_tail": f_strict,
        "F_ex_lowcount_or_dnp": f_ex_lowcount,
    }


def eval_tiers_real_kalshi(y, p_model, p_b1r, ask, gids, dates, seed_base):
    """Evaluate empirical OOS hit rate, bust rate, bust-rate reduction, and exact Kalshi ceil-fee ROI by tier."""
    y = np.asarray(y, dtype=np.float64)
    ask = np.asarray(ask, dtype=np.float64)
    cost_ceil = ask + fee_taker_ceil(ask)
    cost_cont = ask + fee_taker_cont(ask)

    base80 = ask >= 0.80
    base90 = ask >= 0.90
    bust_base80 = float(1.0 - y[base80].mean()) if base80.any() else None
    bust_base90 = float(1.0 - y[base90].mean()) if base90.any() else None

    out = {
        "baseline_ask_ge80": {
            "n": int(base80.sum()),
            "hit_rate": float(y[base80].mean()) if base80.any() else None,
            "bust_rate": bust_base80,
            "mean_ask": float(ask[base80].mean()) if base80.any() else None,
            "roi_ceil": cluster_boot_roi(y, cost_ceil, base80, gids, seed_base + 1),
        },
        "baseline_ask_ge90": {
            "n": int(base90.sum()),
            "hit_rate": float(y[base90].mean()) if base90.any() else None,
            "bust_rate": bust_base90,
            "mean_ask": float(ask[base90].mean()) if base90.any() else None,
            "roi_ceil": cluster_boot_roi(y, cost_ceil, base90, gids, seed_base + 2),
        },
        "tiers": {},
    }

    for ti, thr in enumerate([0.80, 0.90, 0.95, 0.98, 0.99, 0.995]):
        m = p_model >= thr
        n_m = int(m.sum())
        key = f"p>={thr:.3f}" if thr == 0.995 else f"p>={thr:.2f}"
        if n_m == 0:
            out["tiers"][key] = {"n": 0}
            continue
        hits = int(y[m].sum())
        hr = hits / n_m
        br = 1.0 - hr
        ma = float(ask[m].mean())
        be_ceil = float(cost_ceil[m].mean())
        out["tiers"][key] = {
            "n": n_m,
            "n_games": int(len(set(gids[m]))),
            "n_dates": int(len(set(dates[m]))),
            "hit_rate": float(hr),
            "bust_rate": float(br),
            "hit_wilson95": wilson_ci(hits, n_m),
            "hit_gid_boot": cluster_boot_mean(y[m], gids[m], seed_base + 10 + ti * 10, direction="gt0"),
            "delta_bust_vs_ask80_pp": float((br - bust_base80) * 100.0) if bust_base80 is not None else None,
            "delta_bust_vs_ask90_pp": float((br - bust_base90) * 100.0) if bust_base90 is not None else None,
            "mean_ask": ma,
            "breakeven_hit_ceil": be_ceil,
            "mean_p_model": float(p_model[m].mean()),
            "mean_p_b1r": float(p_b1r[m].mean()),
            "roi_ceil_gid": cluster_boot_roi(y, cost_ceil, m, gids, seed_base + 11 + ti * 10),
            "roi_ceil_date": cluster_boot_roi(y, cost_ceil, m, dates, seed_base + 12 + ti * 10),
            "roi_cont_gid": cluster_boot_roi(y, cost_cont, m, gids, seed_base + 13 + ti * 10),
        }
    return out


def eval_equal_ask_bands(y, p_model, p_b1r, ask, X, side_yes, gids, dates, seed_base):
    """Test whether M_tail_ens or deterministic F_struct reduces bust rate & improves ROI WITHIN equal ask bands."""
    y = np.asarray(y, dtype=np.float64)
    bust = 1.0 - y
    ask = np.asarray(ask, dtype=np.float64)
    cost_ceil = ask + fee_taker_ceil(ask)
    fmasks = struct_filter_masks(X, side_yes)
    # Also test M_tail_ens > B1_recal (positive model edge over recalibrated market)
    fmasks["M_tail_gt_B1r"] = (p_model > p_b1r)
    fmasks["M_tail_gt_B1r_plus1c"] = (p_model >= p_b1r + 0.01)

    bands = [
        ("ask_0.80_0.90", (ask >= 0.80) & (ask < 0.90)),
        ("ask_0.90_0.95", (ask >= 0.90) & (ask < 0.95)),
        ("ask_0.95_0.99", (ask >= 0.95) & (ask <= 0.99)),
        ("ask_ge_0.80", (ask >= 0.80)),
    ]
    out = {}
    for bi, (bname, bmask) in enumerate(bands):
        nb = int(bmask.sum())
        if nb == 0:
            out[bname] = {"n": 0}
            continue
        base_br = float(bust[bmask].mean())
        entry = {
            "n": nb,
            "base_hit_rate": float(y[bmask].mean()),
            "base_bust_rate": base_br,
            "base_mean_ask": float(ask[bmask].mean()),
            "base_roi_ceil": cluster_boot_roi(y, cost_ceil, bmask, gids, seed_base + bi * 50 + 1),
            "filters": {},
        }
        for fi, (fname, fmask) in enumerate(fmasks.items()):
            kept = bmask & fmask
            excl = bmask & (~fmask)
            nk = int(kept.sum())
            ne = int(excl.sum())
            if nk == 0:
                entry["filters"][fname] = {"n_kept": 0, "n_excl": ne}
                continue
            k_br = float(bust[kept].mean())
            e_br = float(bust[excl].mean()) if ne > 0 else None
            diff_vs_base = cluster_boot_diff_two_masks(bust, kept, bmask, gids, seed_base + bi * 50 + 10 + fi, direction="lt0")
            entry["filters"][fname] = {
                "n_kept": nk,
                "kept_share": float(nk / nb),
                "n_excl": ne,
                "kept_hit_rate": float(y[kept].mean()),
                "kept_bust_rate": k_br,
                "excl_bust_rate": e_br,
                "kept_mean_ask": float(ask[kept].mean()),
                "delta_bust_vs_band_pp": float((k_br - base_br) * 100.0),
                "rel_bust_red_pct": float((base_br - k_br) / max(base_br, 1e-9) * 100.0),
                "bust_diff_gid": diff_vs_base,
                "kept_roi_ceil_gid": cluster_boot_roi(y, cost_ceil, kept, gids, seed_base + bi * 50 + 25 + fi),
            }
        out[bname] = entry
    return out


# ---------------------------------------------------------------------------
# 4. Real-Kalshi Dec-2026 Panels (Source B: quote_time_log, Source A: combos, Source C: shadow_quotes)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(REPO / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
    return res


def build_dec2026_qtl_panel(box_et: pd.DataFrame, res_map: dict, name_to_pid: dict):
    """Build full multi-date Dec-2026 real-Kalshi NBA panel (INCLUDING DNP for true Kalshi settlement!)."""
    box_key = {}
    for r in box_et.itertuples(index=False):
        box_key[(r.date, r.name_norm)] = r

    snaps = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    best = {}
    cols = ["ticker", "series", "game_date_pt", "minutes_to_tip", "pregame",
            "player", "line", "side", "bid", "ask"]
    n_files = 0
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=cols)
        except Exception:
            continue
        n_files += 1
        s = s[s["series"].isin(SERIES_TO_STAT.keys()) & (s["pregame"] == True)]
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_map)]
        if len(s) == 0:
            continue
        mtt = pd.to_numeric(s["minutes_to_tip"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        bid = pd.to_numeric(s["bid"], errors="coerce")
        sp = ask - bid
        ok = (mtt >= 5.0) & (ask >= 0.01) & (ask <= 0.99) & (bid >= 0.01) & (bid <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        if len(s) == 0:
            continue
        for r in s.itertuples(index=False):
            key = (r.ticker, str(r.side).lower())
            cur = best.get(key)
            if cur is None or float(r.minutes_to_tip) < cur[0]:
                best[key] = (
                    float(r.minutes_to_tip), str(r.game_date_pt)[:10], r.series,
                    r.player, float(r.line), str(r.side).lower(),
                    float(r.bid), float(r.ask), r.ticker
                )

    recs = []
    for (ticker, side), (mtt, gdate, ser, player, line_val, _, bid, ask, _) in best.items():
        if side not in ("yes", "no"):
            continue
        nk = norm_name(player)
        br = box_key.get((gdate, nk))
        if br is not None:
            gid = str(br.gid)
            pid = str(br.pid)
            team = str(br.team)
            opp = str(br.opp)
            home = int(br.home)
            dnp = int(br.dnp)
        else:
            # Player not in box score at all (scratched / inactive -> DNP!)
            pid = name_to_pid.get(nk, "")
            gid = f"unmatched_{gdate}_{ticker.split('-')[1] if '-' in ticker else ''}"
            team = ""
            opp = ""
            home = 0
            dnp = 1
        y_yes = res_map[ticker]
        y = y_yes if side == "yes" else (1 - y_yes)
        recs.append({
            "ticker": ticker, "date": gdate, "gid": gid, "pid": pid,
            "player": player, "team": team, "opp": opp, "home": home, "dnp": dnp,
            "stat": SERIES_TO_STAT[ser], "line": line_val, "side_yes": int(side == "yes"),
            "y": int(y), "ask": ask, "bid": bid,
            "fair": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
            "spread": ask - bid, "minutes_to_tip": mtt,
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].sort_values(["date", "gid", "ticker", "side_yes"]).reset_index(drop=True)
    log(f"Dec-2026 QTL panel: {n_files} snaps -> {len(df)} total settled legs ({int((df['dnp']==0).sum())} played, {int((df['dnp']==1).sum())} DNP) across {df['date'].nunique()} dates")
    return df


def build_dec2026_combos_autopsy(box_et: pd.DataFrame, res_map: dict, name_to_pid: dict):
    """Audit real_kalshi_combos.jsonl Dec-2026 NBA legs (unique ticker+side) + bust autopsy."""
    box_key = {}
    for r in box_et.itertuples(index=False):
        box_key[(r.date, r.name_norm)] = r

    seen = {}
    with open(REPO / "data/real_kalshi_combos.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not str(d.get("placed_at", "")).startswith("2026-12"):
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict) or str(lg.get("sport", "")).lower() != "nba":
                    continue
                ser = str(lg.get("series", ""))
                st = SERIES_TO_STAT.get(ser)
                if st is None:
                    continue
                side = str(lg.get("side", "")).lower()
                if side not in ("yes", "no"):
                    continue
                ticker = str(lg.get("ticker", ""))
                line_val = lg.get("line")
                if line_val is None:
                    m = re.search(r":s*(d+(?:.d+)?)+", str(lg.get("title", "")))
                    line_val = float(m.group(1)) if m else None
                else:
                    line_val = float(line_val)
                if line_val is None:
                    continue
                ask = lg.get("side_ask") or lg.get("ask") or lg.get("ask_at_place")
                bid = lg.get("side_bid") or lg.get("bid")
                try:
                    ask = float(ask) if ask is not None else np.nan
                    bid = float(bid) if bid is not None else (ask - 0.02 if np.isfinite(ask) else np.nan)
                except Exception:
                    continue
                if not (np.isfinite(ask) and 0.01 <= ask <= 0.99):
                    continue
                nk = norm_name(lg.get("player", ""))
                br = box_key.get((slate, nk))
                y = None
                actual = np.nan
                dnp = 0
                if ticker in res_map:
                    y_yes = res_map[ticker]
                    y = y_yes if side == "yes" else (1 - y_yes)
                    if br is not None:
                        dnp = int(br.dnp)
                        actual = getattr(br, st) if dnp == 0 else 0.0
                    else:
                        dnp = 1
                elif br is not None:
                    dnp = int(br.dnp)
                    T = int(math.ceil(line_val - 1e-9))
                    if dnp == 1:
                        y = 0 if side == "yes" else 1
                        actual = 0.0
                    else:
                        actual = getattr(br, st)
                        if np.isfinite(actual):
                            y = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
                if y is None:
                    continue
                key = (slate, ticker or f"{nk}_{st}_{line_val}", side)
                if key not in seen:
                    seen[key] = {
                        "date": slate, "ticker": ticker, "player": lg.get("player"),
                        "gid": str(br.gid) if br is not None else f"combo_{slate}",
                        "pid": str(br.pid) if br is not None else name_to_pid.get(nk, ""),
                        "team": str(br.team) if br is not None else "",
                        "opp": str(br.opp) if br is not None else "",
                        "home": int(br.home) if br is not None else 0,
                        "stat": st, "line": float(line_val), "side_yes": int(side == "yes"),
                        "y": int(y), "ask": float(ask), "bid": float(np.clip(bid, 0.01, ask)),
                        "fair": float(np.clip(0.5 * (ask + np.clip(bid, 0.01, ask)), 0.005, 0.995)),
                        "actual": float(actual) if np.isfinite(actual) else None,
                        "dnp": dnp,
                    }
    df = pd.DataFrame(list(seen.values()))
    log(f"Dec-2026 real_kalshi_combos NBA unique settled legs: {len(df)}")
    return df


def run_shadow_maker_sim(box_et, res_map, name_to_pid, phist, t_priors, models_by_side):
    """Fill-conditional maker adverse-selection sim on shadow_quotes.db (?mode=ro) at T-60m & T-30m."""
    con = sqlite3.connect("file:research/line_movement/shadow_logger/shadow_quotes.db?mode=ro", uri=True)
    mt = pd.read_sql_query("""
        SELECT tid, ticker, series, tip_ts, night, title, strike
        FROM meta_ticker
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    """, con)
    mt["y_yes"] = mt["ticker"].map(res_map)
    mt = mt[mt["y_yes"].notna() & mt["tip_ts"].notna()].copy()
    mt["y_yes"] = mt["y_yes"].astype(int)
    mt["player"] = mt["title"].map(lambda s: str(s or "").split(":")[0].strip())
    mt["name_norm"] = mt["player"].map(norm_name)
    mt["line"] = pd.to_numeric(mt["strike"], errors="coerce") - 0.5

    box_key = {(r.date, r.name_norm): r for r in box_et.itertuples(index=False)}
    matched = []
    for r in mt.itertuples(index=False):
        if not np.isfinite(r.line):
            continue
        br = box_key.get((str(r.night)[:10], r.name_norm))
        matched.append({
            "tid": int(r.tid), "ticker": r.ticker, "date": str(r.night)[:10],
            "gid": str(br.gid) if br is not None else f"sh_{r.night}_{r.tid}",
            "pid": str(br.pid) if br is not None else name_to_pid.get(r.name_norm, ""),
            "player": r.player,
            "team": str(br.team) if br is not None else "",
            "opp": str(br.opp) if br is not None else "",
            "home": int(br.home) if br is not None else 0,
            "dnp": int(br.dnp) if br is not None else 1,
            "stat": SERIES_TO_STAT[r.series], "line": float(r.line),
            "tip_ts": float(r.tip_ts), "y_yes": int(r.y_yes),
        })
    meta_df = pd.DataFrame(matched)
    if len(meta_df) == 0:
        con.close()
        return {"error": "no matched shadow_quotes tickers"}

    horizons = [60, 30]
    h_recs = {h: [] for h in horizons}
    for night, grp in meta_df.groupby("date"):
        t_list = grp["tid"].tolist()
        ph = ",".join("?" for _ in t_list)
        qdf = pd.read_sql_query(f"""
            SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask, last_price
            FROM kalshi_quotes
            WHERE tid IN ({ph})
              AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
              AND no_bid IS NOT NULL AND no_ask IS NOT NULL
            ORDER BY tid, ts
        """, con, params=t_list)
        if len(qdf) == 0:
            continue
        q_by_tid = {tid: g for tid, g in qdf.groupby("tid", sort=False)}
        for r in grp.itertuples(index=False):
            g = q_by_tid.get(r.tid)
            if g is None or len(g) < 2:
                continue
            ts_arr = g["ts"].to_numpy(dtype=np.float64)
            yb = g["yes_bid"].to_numpy(dtype=np.float64)
            ya = g["yes_ask"].to_numpy(dtype=np.float64)
            nb = g["no_bid"].to_numpy(dtype=np.float64)
            na = g["no_ask"].to_numpy(dtype=np.float64)
            lp = pd.to_numeric(g["last_price"], errors="coerce").to_numpy(dtype=np.float64)
            pre = ts_arr <= (r.tip_ts - 60.0)
            if pre.sum() < 2:
                continue
            ts_arr, yb, ya, nb, na, lp = ts_arr[pre], yb[pre], ya[pre], nb[pre], na[pre], lp[pre]
            for h in horizons:
                target = r.tip_ts - h * 60.0
                idx = np.flatnonzero(ts_arr <= target)
                if len(idx) == 0:
                    continue
                i0 = int(idx[-1])
                if i0 >= len(ts_arr) - 1:
                    continue
                for sy in (0, 1):
                    b0 = yb[i0] if sy == 1 else nb[i0]
                    a0 = ya[i0] if sy == 1 else na[i0]
                    sp0 = a0 - b0
                    if not (0.01 <= b0 <= 0.99 and 0.01 <= a0 <= 0.99 and 0.0 <= sp0 <= SPREAD_MAX + 1e-9):
                        continue
                    fut_ask = ya[i0 + 1:] if sy == 1 else na[i0 + 1:]
                    fut_lp = lp[i0 + 1:] if sy == 1 else (1.0 - lp[i0 + 1:])
                    fa_min = float(np.nanmin(fut_ask)) if np.isfinite(fut_ask).any() else 1.0
                    flp_min = float(np.nanmin(fut_lp)) if np.isfinite(fut_lp).any() else 1.0
                    h_recs[h].append({
                        "date": r.date, "gid": r.gid, "pid": r.pid, "player": r.player,
                        "team": r.team, "opp": r.opp, "home": r.home, "dnp": r.dnp,
                        "stat": r.stat, "line": r.line, "side_yes": sy,
                        "y": r.y_yes if sy == 1 else (1 - r.y_yes),
                        "bid": float(b0), "ask": float(a0),
                        "fair": float(np.clip(0.5 * (a0 + b0), 0.005, 0.995)),
                        "fut_ask_min": fa_min, "fut_lp_min": flp_min,
                    })
    con.close()

    sim_out = {}
    for h in horizons:
        hdf = pd.DataFrame(h_recs[h])
        if len(hdf) == 0:
            sim_out[f"T-{h}m"] = {"n": 0}
            continue
        h_res = {"n_total": int(len(hdf)), "n_dates": int(hdf["date"].nunique()), "by_side": {}}
        for sy, sname in ((0, "NO"), (1, "YES")):
            sub = hdf[hdf["side_yes"] == sy].reset_index(drop=True)
            if len(sub) == 0:
                continue
            X = extract_tail_features(sub, phist, t_priors)
            ms = models_by_side[sy]
            p_b1r = apply_platt(ms["platt"], sub["fair"].to_numpy(dtype=np.float64))
            off = logit(p_b1r)
            p_lg = predict_residual_logit(ms["logit"], X, off)
            p_cb = predict_residual_catboost(ms["cb"], X, off)
            p_ens = np.clip(expit(0.5 * logit(p_lg) + 0.5 * logit(p_cb)), 1e-6, 1.0 - 1e-6)
            fmasks = struct_filter_masks(X, sy)

            y = sub["y"].to_numpy(dtype=np.float64)
            bid = sub["bid"].to_numpy(dtype=np.float64)
            ask = sub["ask"].to_numpy(dtype=np.float64)
            fa_min = sub["fut_ask_min"].to_numpy(dtype=np.float64)
            flp_min = sub["fut_lp_min"].to_numpy(dtype=np.float64)
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()

            side_res = {"n": int(len(sub)), "tiers": {}}
            for label, sel in [
                ("M_ens>=0.90", p_ens >= 0.90),
                ("M_ens>=0.95", p_ens >= 0.95),
                ("M_ens>=0.98", p_ens >= 0.98),
                ("M_ens>=0.99", p_ens >= 0.99),
                ("B1r>=0.95", p_b1r >= 0.95),
                ("ask>=0.90+F_strict", (ask >= 0.90) & fmasks["F_strict_tail"]),
            ]:
                tier_d = {"n_quoted": int(sel.sum())}
                if sel.sum() == 0:
                    side_res["tiers"][label] = tier_d
                    continue
                for qname, qpx in (("bid", bid), ("bid+1c", np.minimum(bid + 0.01, ask - 0.01))):
                    valid_q = sel & (qpx >= 0.01) & (qpx <= 0.99)
                    # Conservative fill: future ask or last_price touched <= qpx
                    filled = valid_q & ((fa_min <= qpx + 1e-9) | (flp_min <= qpx + 1e-9))
                    cost_m = qpx + fee_maker_ceil(qpx)
                    nf = int(filled.sum())
                    nq = int(valid_q.sum())
                    tier_d[qname] = {
                        "n_valid": nq,
                        "n_filled": nf,
                        "fill_rate": float(nf / max(nq, 1)),
                        "uncond_hit_rate": float(y[valid_q].mean()) if nq > 0 else None,
                        "filled_hit_rate": float(y[filled].mean()) if nf > 0 else None,
                        "adverse_sel_pp": float((y[filled].mean() - y[valid_q].mean()) * 100.0) if (nf > 0 and nq > 0) else None,
                        "maker_roi_ceil_gid": cluster_boot_roi(y, cost_m, filled, gids, SEED + 700 + h),
                    }
                side_res["tiers"][label] = tier_d
            h_res["by_side"][sname] = side_res
        sim_out[f"T-{h}m"] = h_res
    return sim_out


# ---------------------------------------------------------------------------
# 5. NHL Track 1B (a74e4360f) Real-Kalshi OOS Check (X1, X2, X1 U X2, X5)
# ---------------------------------------------------------------------------
def run_nhl_track1b_oos(res_map: dict):
    """Benchmark NHL Specialist's Track 1B exclusions (X1, X2, X1 U X2, X5) on real Kalshi settled legs."""
    ng = pickle.load(open(REPO / "research/nhl/goalie_features_cache/nhl_games.pkl", "rb"))
    ng = ng[["gameId", "date", "playerId", "name", "team", "pp", "pts"]].copy()
    ng["date"] = pd.to_datetime(ng["date"]).dt.strftime("%Y-%m-%d")
    ng["nn"] = ng["name"].map(norm_name)
    ng = ng.sort_values(["playerId", "date", "gameId"]).reset_index(drop=True)

    # Strictly causal prior-5 PP TOI and prior-10 PTS per playerId (shifted by 1 game, strictly < date)
    nhl_hist = {}
    for pid, grp in ng.groupby("playerId", sort=False):
        d_ord = pd.to_datetime(grp["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
        pp_arr = pd.to_numeric(grp["pp"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
        pts_arr = pd.to_numeric(grp["pts"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
        nn = str(grp["nn"].iloc[-1])
        nhl_hist[nn] = (d_ord, pp_arr, pts_arr)

    # Source 1: quote_time_log + results.jsonl for KXNHLPTS
    snaps = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    best = {}
    cols = ["ticker", "series", "game_date_pt", "minutes_to_tip", "pregame", "player", "line", "side", "bid", "ask"]
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=cols)
        except Exception:
            continue
        s = s[(s["series"] == "KXNHLPTS") & (s["pregame"] == True)]
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_map)]
        if len(s) == 0:
            continue
        mtt = pd.to_numeric(s["minutes_to_tip"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        bid = pd.to_numeric(s["bid"], errors="coerce")
        sp = ask - bid
        ok = (mtt >= 5.0) & (ask >= 0.01) & (ask <= 0.99) & (bid >= 0.01) & (bid <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        for r in s.itertuples(index=False):
            key = (r.ticker, str(r.side).lower())
            cur = best.get(key)
            if cur is None or float(r.minutes_to_tip) < cur[0]:
                best[key] = (
                    float(r.minutes_to_tip), str(r.game_date_pt)[:10], r.player,
                    float(r.line), str(r.side).lower(), float(r.bid), float(r.ask), r.ticker
                )

    recs = []
    for (ticker, side), (mtt, gdate, player, line_val, _, bid, ask, _) in best.items():
        if side != "no":
            continue
        nn = norm_name(player)
        d_ord = datetime.strptime(gdate, "%Y-%m-%d").toordinal()
        pp5 = np.nan
        pts10 = np.nan
        if nn in nhl_hist:
            da, ppa, ptsa = nhl_hist[nn]
            idx = int(np.searchsorted(da, d_ord, side="left"))
            if idx >= 1:
                pp5 = float(ppa[max(0, idx - 5):idx].mean())
            if idx >= 3:
                pts10 = float(ptsa[max(0, idx - 10):idx].mean())
        y = 1 - res_map[ticker]  # NO leg hits when YES result == 0
        # Game key from ticker (e.g., KXNHLPTS-26DEC15EDMMTL-...)
        parts = ticker.split("-")
        gkey = parts[1] if len(parts) > 1 else gdate
        recs.append({
            "ticker": ticker, "date": gdate, "gid": gkey, "player": player,
            "line": line_val, "ask": ask, "bid": bid,
            "fair": float(np.clip(0.5 * (ask + bid), 0.005, 0.995)),
            "y": int(y), "pp_toi_prior5": pp5, "pts_prior10": pts10,
        })
    ndf = pd.DataFrame(recs)
    nhl_out = {"qtl_kxnhlpts_no": {"n_all": int(len(ndf))}}

    if len(ndf) > 0:
        ndf = ndf.sort_values(["date", "ticker"]).reset_index(drop=True)
        # Fit Platt B1_recal on first half of dates, evaluate on all & second half (strict temporal OOS)
        u_dates = sorted(ndf["date"].unique().tolist())
        split_idx = max(1, len(u_dates) // 2)
        h1_dates = set(u_dates[:split_idx])
        is_h1 = ndf["date"].isin(h1_dates).to_numpy()
        platt_nhl = fit_platt(ndf.loc[is_h1, "fair"].to_numpy(), ndf.loc[is_h1, "y"].to_numpy())
        p_b1 = ndf["fair"].to_numpy(dtype=np.float64)
        p_b1r = apply_platt(platt_nhl, p_b1)

        ask = ndf["ask"].to_numpy(dtype=np.float64)
        y = ndf["y"].to_numpy(dtype=np.float64)
        bust = 1.0 - y
        cost_ceil = ask + fee_taker_ceil(ask)
        gids = ndf["gid"].astype(str).to_numpy()
        dates = ndf["date"].astype(str).to_numpy()
        line = ndf["line"].to_numpy(dtype=np.float64)
        pp5 = ndf["pp_toi_prior5"].to_numpy(dtype=np.float64)
        pts10 = ndf["pts_prior10"].to_numpy(dtype=np.float64)

        # X1: 1+ pts NO (line <= 0.6); X2: 2+ pts NO (0.9 < line < 1.6) & pp_toi_prior5 >= 2.5
        x1 = (line <= 0.6)
        x2 = (line > 0.9) & (line < 1.6) & np.isfinite(pp5) & (pp5 >= 2.5)
        x3 = (line > 0.9) & (line < 1.6) & np.isfinite(pts10) & (pts10 >= 0.9)
        x12 = x1 | x2

        ge80 = ask >= 0.80
        ge90 = ask >= 0.90
        b80_res = {
            "n_dates": len(u_dates),
            "dates": u_dates,
            "n_ge80": int(ge80.sum()),
            "n_ge90": int(ge90.sum()),
            "unfiltered_ge80": {
                "n": int(ge80.sum()),
                "bust_rate": float(bust[ge80].mean()) if ge80.any() else None,
                "mean_ask": float(ask[ge80].mean()) if ge80.any() else None,
                "brier_b1": float(np.mean((p_b1[ge80] - y[ge80]) ** 2)) if ge80.any() else None,
                "brier_b1r_h2": float(np.mean((p_b1r[ge80 & (~is_h1)] - y[ge80 & (~is_h1)]) ** 2)) if (ge80 & (~is_h1)).any() else None,
                "roi_ceil_gid": cluster_boot_roi(y, cost_ceil, ge80, gids, SEED + 800),
            },
            "rules_ge80": {},
        }
        for rname, ex_mask in [("X1_1plus_NO", x1), ("X2_2plus_PP2.5", x2), ("X3_2plus_PTS0.9", x3), ("X1_U_X2", x12)]:
            kept = ge80 & (~ex_mask)
            excl = ge80 & ex_mask
            nk, ne = int(kept.sum()), int(excl.sum())
            b80_res["rules_ge80"][rname] = {
                "n_kept": nk, "n_excl": ne,
                "kept_share": float(nk / max(int(ge80.sum()), 1)),
                "excl_bust_rate": float(bust[excl].mean()) if ne > 0 else None,
                "kept_bust_rate": float(bust[kept].mean()) if nk > 0 else None,
                "delta_bust_vs_unfilt_pp": float((bust[kept].mean() - bust[ge80].mean()) * 100.0) if (nk > 0 and ge80.any()) else None,
                "bust_diff_gid": cluster_boot_diff_two_masks(bust, kept, ge80, gids, SEED + 810, direction="lt0"),
                "kept_mean_ask": float(ask[kept].mean()) if nk > 0 else None,
                "excl_mean_ask": float(ask[excl].mean()) if ne > 0 else None,
                "kept_roi_ceil_gid": cluster_boot_roi(y, cost_ceil, kept, gids, SEED + 820),
                "excl_roi_ceil_gid": cluster_boot_roi(y, cost_ceil, excl, gids, SEED + 821),
                "h2_kept_bust": float(bust[kept & (~is_h1)].mean()) if (kept & (~is_h1)).any() else None,
                "h2_unfilt_bust": float(bust[ge80 & (~is_h1)].mean()) if (ge80 & (~is_h1)).any() else None,
            }
        nhl_out["qtl_kxnhlpts_no"].update(b80_res)

    # Source 2: real_kalshi_combos.jsonl check for X5 (SPREAD NO 0.80-0.899) & Kaapo Kakko Nov 21 mismatch
    spread_no = {}
    kakko_hits = []
    with open(REPO / "data/real_kalshi_combos.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict) or str(lg.get("sport", "")).lower() != "nhl":
                    continue
                ticker = str(lg.get("ticker", ""))
                player = str(lg.get("player", "") or lg.get("title", ""))
                side = str(lg.get("side", "")).lower()
                if "kakko" in player.lower() and slate == "2026-11-21":
                    kakko_hits.append({"date": slate, "ticker": ticker, "side": side, "result": lg.get("result") or res_map.get(ticker)})
                if "SPREAD" in str(lg.get("series", "")).upper() or "KXNHLSPREAD" in ticker:
                    ask = lg.get("side_ask") or lg.get("ask") or lg.get("ask_at_place")
                    try:
                        ask = float(ask)
                    except Exception:
                        continue
                    r = str(lg.get("result", "")).lower()
                    if r not in ("yes", "no") and ticker in res_map:
                        r = "yes" if res_map[ticker] == 1 else "no"
                    if r in ("yes", "no") and side == "no" and 0.80 <= ask < 0.90:
                        y = 1 if r == "no" else 0
                        spread_no.setdefault(ticker, {"date": slate, "ticker": ticker, "ask": ask, "y": y})

    if spread_no:
        sdf = pd.DataFrame(list(spread_no.values()))
        y_s = sdf["y"].to_numpy(dtype=np.float64)
        a_s = sdf["ask"].to_numpy(dtype=np.float64)
        c_s = a_s + fee_taker_ceil(a_s)
        nhl_out["combos_x5_spread_no_80_90"] = {
            "n_unique": int(len(sdf)),
            "busts": int((1 - y_s).sum()),
            "bust_rate": float(1.0 - y_s.mean()),
            "mean_ask": float(a_s.mean()),
            "roi_ceil_date": cluster_boot_roi(y_s, c_s, np.ones(len(sdf), dtype=bool), sdf["date"].to_numpy(), SEED + 850),
        }
    else:
        nhl_out["combos_x5_spread_no_80_90"] = {"n_unique": 0}
    nhl_out["kakko_nov21_instances"] = len(kakko_hits)
    log(f"NHL Track 1B OOS check complete: KXNHLPTS NO n={len(ndf)}, X5 combos n={len(spread_no)}, Kakko Nov21 inst={len(kakko_hits)}")
    return nhl_out


# ---------------------------------------------------------------------------
# MAIN PIPELINE
# ---------------------------------------------------------------------------
def main():
    log("=== Starting CoS-065 Track 2B (MR-75) Tail-Bust / Empirical 99%+ Leg Filter ===")
    results = {
        "meta": {
            "seed": SEED, "B": B, "timestamp_pt": datetime.now(ET).isoformat(),
            "tracks_integrated": ["CoS b700f00bc", "NHL Track 1B a74e4360f"],
            "tracks_pending": ["Track 1A Results & Grading bust autopsy", "Track 1B NBA/NFL/NCAAB specialists", "Track 2A Matchup Engineer tail-hazard parquets"],
            "guardrails": [
                "0 live wiring; all DBs ?mode=ro",
                "ZERO translated_main_fair synthetic-ask ROI claims",
                "ET slate_date joins on nba_box",
                "Full multi-date Dec-2026 quote_time_log + results.jsonl (incl. DNP & played-only)",
                "Exact Kalshi ceil fee + shadow_quotes.db fill-conditional maker sim",
            ],
        }
    }

    # 1. Load unified NBA player/team logs
    all_p, all_t, box_et, gid_nn_to_pid, name_to_pid = load_unified_nba_logs()
    phist = CausalPlayerHistory(all_p)
    t_priors = build_causal_team_priors(all_t)

    # Load fs_parlay_legs NBA rows
    cols_pq = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "fair", "hit", "price_source"]
    nba = pd.read_parquet(REPO / "research/freebuff_runs/fs_parlay_legs.parquet", columns=cols_pq, filters=[("sport", "==", "NBA")]).reset_index(drop=True)
    gc.collect()
    nba["gid"] = nba["gid"].astype(str)
    nba["date"] = nba["date"].astype(str).str[:10]
    nba["nn"] = nba["entity"].map(norm_name)
    nba["pid"] = [gid_nn_to_pid.get((g, nn), name_to_pid.get(nn, "")) for g, nn in zip(nba["gid"], nba["nn"])]
    nba["stat"] = nba["market"].astype(str)
    nba["side_yes"] = (nba["side"].astype(str).str.upper() == "YES").astype(np.int8)
    nba["y"] = nba["hit"].astype(np.int8)

    # Attach team/opp/home from all_p
    pg_meta = all_p[["gid", "pid", "team", "opp", "home"]].drop_duplicates(["gid", "pid"])
    nba = nba.merge(pg_meta, on=["gid", "pid"], how="left", sort=False)
    nba["team"] = nba["team"].fillna("")
    nba["opp"] = nba["opp"].fillna("")
    nba["home"] = nba["home"].fillna(0)
    log(f"Loaded NBA WF legs: {len(nba)} rows across {nba['season'].value_counts().sort_index().to_dict()}")

    # 2. Zero-leakage mutation unit test
    mut_hist = run_leakage_mutation_test(all_p, all_t, nba[nba["season"] == "2024-25"], "2025-03-15")
    log(f"Leakage mutation test (hist 2025-03-15): {mut_hist}")
    assert mut_hist["passed"], f"LEAKAGE DETECTED: {mut_hist}"

    # Extract causal features for all NBA WF legs once
    log("Extracting strictly causal tail-hazard features for 779k NBA WF legs...")
    X_nba = extract_tail_features(nba, phist, t_priors)
    log(f"Extracted X_nba shape={X_nba.shape}")

    # 3. Stage 1: Multi-Season Expanding Walk-Forward (F1: 2023-24->2024-25, F2: 2023-25->2025-26)
    wf_folds = [
        ("F1_2024-25", ["2023-24"], "2024-25"),
        ("F2_2025-26", ["2023-24", "2024-25"], "2025-26"),
    ]
    wf_out = {}
    wf_pvals = []
    wf_pkeys = []

    for fname, tr_seasons, te_season in wf_folds:
        wf_out[fname] = {}
        for sy, sname in ((0, "NO"), (1, "YES")):
            m_tr = nba["season"].isin(tr_seasons).to_numpy() & (nba["side_yes"].to_numpy() == sy)
            m_te = (nba["season"].to_numpy() == te_season) & (nba["side_yes"].to_numpy() == sy)

            y_tr = nba.loc[m_tr, "y"].to_numpy(dtype=np.float64)
            f_tr = nba.loc[m_tr, "fair"].to_numpy(dtype=np.float64)
            d_tr = nba.loc[m_tr, "date"].to_numpy()
            X_tr = X_nba[m_tr]

            y_te = nba.loc[m_te, "y"].to_numpy(dtype=np.float64)
            f_te = nba.loc[m_te, "fair"].to_numpy(dtype=np.float64)
            g_te = nba.loc[m_te, "gid"].to_numpy()
            d_te = nba.loc[m_te, "date"].to_numpy()
            ps_te = nba.loc[m_te, "price_source"].to_numpy()
            X_te = X_nba[m_te]

            # Temporal 80/20 split inside train for CatBoost early stopping
            u_dtr = np.sort(np.unique(d_tr))
            val_cut = u_dtr[int(len(u_dtr) * 0.80)]
            is_val = d_tr >= val_cut
            is_fit = ~is_val

            platt = fit_platt(f_tr, y_tr)
            p_b1r_tr = apply_platt(platt, f_tr)
            off_tr = logit(p_b1r_tr)
            p_b1r_te = apply_platt(platt, f_te)
            off_te = logit(p_b1r_te)

            m_lg = fit_residual_logit(X_tr, y_tr, off_tr, l2=5e-3)
            p_lg_te = predict_residual_logit(m_lg, X_te, off_te)

            m_cb = fit_residual_catboost(X_tr[is_fit], y_tr[is_fit], off_tr[is_fit], X_tr[is_val], y_tr[is_val], off_tr[is_val], SEED + sy)
            p_cb_te = predict_residual_catboost(m_cb, X_te, off_te)
            p_ens_te = np.clip(expit(0.5 * logit(p_lg_te) + 0.5 * logit(p_cb_te)), 1e-6, 1.0 - 1e-6)

            s_all = {
                "B1": score_summary(y_te, f_te, p_b1r_te, g_te, d_te, SEED + 10),
                "B1_recal": score_summary(y_te, p_b1r_te, p_b1r_te, g_te, d_te, SEED + 20),
                "M_tail_logit": score_summary(y_te, p_lg_te, p_b1r_te, g_te, d_te, SEED + 30),
                "M_tail_cb": score_summary(y_te, p_cb_te, p_b1r_te, g_te, d_te, SEED + 40),
                "M_tail_ens": score_summary(y_te, p_ens_te, p_b1r_te, g_te, d_te, SEED + 50),
            }
            # Track primary BH/Holm p-values (dBrier & dLogLoss on ALL and fair>=0.80)
            for mname in ("M_tail_logit", "M_tail_cb", "M_tail_ens"):
                wf_pvals.append(s_all[mname]["dBrier_gid"]["p_raw"])
                wf_pkeys.append((fname, sname, "all", mname, "dBrier"))
                wf_pvals.append(s_all[mname]["dLogLoss_gid"]["p_raw"])
                wf_pkeys.append((fname, sname, "all", mname, "dLogLoss"))

            # Calibration on fair >= 0.80, >= 0.90, and consensus_main sensitivity (NO synthetic ROI!)
            ge80 = f_te >= 0.80
            ge90 = f_te >= 0.90
            cm = (ps_te == "consensus_main")
            s_ge80 = score_summary(y_te[ge80], p_ens_te[ge80], p_b1r_te[ge80], g_te[ge80], d_te[ge80], SEED + 60) if ge80.any() else {"n": 0}
            s_ge90 = score_summary(y_te[ge90], p_ens_te[ge90], p_b1r_te[ge90], g_te[ge90], d_te[ge90], SEED + 70) if ge90.any() else {"n": 0}
            s_cm = score_summary(y_te[cm], p_ens_te[cm], p_b1r_te[cm], g_te[cm], d_te[cm], SEED + 80) if cm.sum() >= 20 else {"n": int(cm.sum())}

            # Predicted tier empirical hit rates (NO synthetic ROI)
            tier_wf = {}
            for thr in (0.80, 0.90, 0.95, 0.98, 0.99, 0.995):
                tm = p_ens_te >= thr
                k_t = f"p>={thr:.3f}" if thr == 0.995 else f"p>={thr:.2f}"
                if tm.any():
                    tier_wf[k_t] = {
                        "n": int(tm.sum()),
                        "hit_rate": float(y_te[tm].mean()),
                        "bust_rate": float(1.0 - y_te[tm].mean()),
                        "mean_fair": float(f_te[tm].mean()),
                        "mean_p_ens": float(p_ens_te[tm].mean()),
                    }
                else:
                    tier_wf[k_t] = {"n": 0}

            # Equal fair-band structural filter check
            fmasks = struct_filter_masks(X_te, sy)
            f_eq = {}
            for bname, bmask in [("fair_0.80_0.90", (f_te >= 0.80) & (f_te < 0.90)), ("fair_0.90_0.95", (f_te >= 0.90) & (f_te < 0.95)), ("fair_ge_0.95", f_te >= 0.95)]:
                if not bmask.any():
                    continue
                base_br = float(1.0 - y_te[bmask].mean())
                d_b = {"n": int(bmask.sum()), "base_bust": base_br, "base_fair": float(f_te[bmask].mean()), "filters": {}}
                for fl, fm in fmasks.items():
                    kept = bmask & fm
                    if kept.any():
                        k_br = float(1.0 - y_te[kept].mean())
                        d_b["filters"][fl] = {
                            "n_kept": int(kept.sum()), "kept_share": float(kept.sum() / bmask.sum()),
                            "kept_bust": k_br, "kept_fair": float(f_te[kept].mean()),
                            "delta_bust_pp": float((k_br - base_br) * 100.0),
                        }
                f_eq[bname] = d_b

            wf_out[fname][sname] = {
                "platt_is": platt,
                "all_legs": s_all,
                "fair_ge80_ens_vs_b1r": s_ge80,
                "fair_ge90_ens_vs_b1r": s_ge90,
                "consensus_main_ens_vs_b1r": s_cm,
                "tiers_ens": tier_wf,
                "equal_fair_band_struct": f_eq,
            }
            log(f"WF {fname} {sname}: n={len(y_te)} | B1r Brier={s_all['B1_recal']['brier']:.6f} | Ens dBrier={s_all['M_tail_ens']['dBrier']:+.6f} (p_gid={s_all['M_tail_ens']['dBrier_gid']['p_raw']:.4f}) | dLL={s_all['M_tail_ens']['dLogLoss']:+.6f}")

    bh_wf, holm_wf = bh_holm(wf_pvals)
    wf_mult = {}
    for (fn, sn, sc, mn, met), pv, qb, qh in zip(wf_pkeys, wf_pvals, bh_wf, holm_wf):
        wf_mult[f"{fn}|{sn}|{sc}|{mn}|{met}"] = {"p_raw": pv, "q_bh": qb, "q_holm": qh}
    results["stage1_wf"] = {"folds": wf_out, "multiplicity": wf_mult}

    # 4. Fit Full Historical Models (2023-24 + 2024-25 + 2025-26) for Zero-Refit Dec-2026 Real Kalshi
    log("Fitting full historical (2023-26) zero-refit models for Dec-2026 real Kalshi...")
    models_f3 = {}
    for sy, sname in ((0, "NO"), (1, "YES")):
        m = (nba["side_yes"].to_numpy() == sy)
        y_tr = nba.loc[m, "y"].to_numpy(dtype=np.float64)
        f_tr = nba.loc[m, "fair"].to_numpy(dtype=np.float64)
        d_tr = nba.loc[m, "date"].to_numpy()
        X_tr = X_nba[m]

        u_d = np.sort(np.unique(d_tr))
        val_cut = u_d[int(len(u_d) * 0.85)]
        is_val = d_tr >= val_cut
        is_fit = ~is_val

        platt = fit_platt(f_tr, y_tr)
        p_b1r = apply_platt(platt, f_tr)
        off = logit(p_b1r)
        m_lg = fit_residual_logit(X_tr, y_tr, off, l2=5e-3)
        m_cb = fit_residual_catboost(X_tr[is_fit], y_tr[is_fit], off[is_fit], X_tr[is_val], y_tr[is_val], off[is_val], SEED + 100 + sy)

        # Feature importances (top 10)
        imp = m_cb.get_feature_importance()
        top_imp = sorted([(FEAT_NAMES[j], float(imp[j])) for j in range(len(FEAT_NAMES))], key=lambda x: -x[1])[:12]
        models_f3[sy] = {"platt": platt, "logit": m_lg, "cb": m_cb, "top_cb_features": top_imp}
        log(f"Full 2023-26 {sname} model ready (n={len(y_tr)}, platt={platt}, top3_cb={top_imp[:3]})")

    # Free big WF arrays before Dec-2026
    del nba, X_nba
    gc.collect()

    # 5. Stage 2: Full Multi-Date Dec-2026 Real-Kalshi Zero-Refit Benchmark
    res_map = load_results_map()
    qtl_df = build_dec2026_qtl_panel(box_et, res_map, name_to_pid)

    # Leakage mutation test on Dec-2026 real Kalshi panel too!
    mut_dec = run_leakage_mutation_test(all_p, all_t, qtl_df, "2026-12-15")
    log(f"Leakage mutation test (Dec-2026 2026-12-15): {mut_dec}")
    assert mut_dec["passed"], f"LEAKAGE DETECTED ON DEC-2026: {mut_dec}"
    results["leakage_tests"] = {"historical_2025_03_15": mut_hist, "dec2026_2026_12_15": mut_dec}

    X_qtl = extract_tail_features(qtl_df, phist, t_priors)

    f3_out = {"panel_summary": {
        "n_total": int(len(qtl_df)),
        "n_played": int((qtl_df["dnp"] == 0).sum()),
        "n_dnp": int((qtl_df["dnp"] == 1).sum()),
        "n_dates": int(qtl_df["date"].nunique()),
        "dates": sorted(qtl_df["date"].unique().tolist()),
        "n_games_played": int(qtl_df.loc[qtl_df["dnp"] == 0, "gid"].nunique()),
    }, "all_settled_incl_dnp": {}, "played_only_no_dnp": {}}

    f3_pvals = []
    f3_pkeys = []

    for mode_name, dnp_filter in (("all_settled_incl_dnp", None), ("played_only_no_dnp", 0)):
        for sy, sname in ((0, "NO"), (1, "YES")):
            m = (qtl_df["side_yes"].to_numpy() == sy)
            if dnp_filter is not None:
                m &= (qtl_df["dnp"].to_numpy() == dnp_filter)
            sub = qtl_df[m].reset_index(drop=True)
            Xs = X_qtl[m]
            ms = models_f3[sy]

            y = sub["y"].to_numpy(dtype=np.float64)
            f = sub["fair"].to_numpy(dtype=np.float64)
            ask = sub["ask"].to_numpy(dtype=np.float64)
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()

            p_b1r = apply_platt(ms["platt"], f)
            off = logit(p_b1r)
            p_lg = predict_residual_logit(ms["logit"], Xs, off)
            p_cb = predict_residual_catboost(ms["cb"], Xs, off)
            p_ens = np.clip(expit(0.5 * logit(p_lg) + 0.5 * logit(p_cb)), 1e-6, 1.0 - 1e-6)

            scores = {
                "B1": score_summary(y, f, p_b1r, gids, dates, SEED + 200),
                "B1_recal": score_summary(y, p_b1r, p_b1r, gids, dates, SEED + 210),
                "M_tail_logit": score_summary(y, p_lg, p_b1r, gids, dates, SEED + 220),
                "M_tail_cb": score_summary(y, p_cb, p_b1r, gids, dates, SEED + 230),
                "M_tail_ens": score_summary(y, p_ens, p_b1r, gids, dates, SEED + 240),
            }
            if mode_name == "all_settled_incl_dnp":
                for mname in ("M_tail_logit", "M_tail_cb", "M_tail_ens"):
                    f3_pvals.append(scores[mname]["dBrier_gid"]["p_raw"])
                    f3_pkeys.append((mode_name, sname, mname, "dBrier"))
                    f3_pvals.append(scores[mname]["dLogLoss_gid"]["p_raw"])
                    f3_pkeys.append((mode_name, sname, mname, "dLogLoss"))

            tiers_ens = eval_tiers_real_kalshi(y, p_ens, p_b1r, ask, gids, dates, SEED + 300 + sy * 100)
            tiers_b1r = eval_tiers_real_kalshi(y, p_b1r, p_b1r, ask, gids, dates, SEED + 500 + sy * 100)
            eq_bands = eval_equal_ask_bands(y, p_ens, p_b1r, ask, Xs, sy, gids, dates, SEED + 600 + sy * 100)

            # DNP bust breakdown inside ask >= 0.80 and >= 0.90
            dnp_arr = sub["dnp"].to_numpy()
            dnp_diag = {}
            for thr in (0.80, 0.90, 0.95):
                tm = ask >= thr
                if tm.any():
                    busts = (y[tm] == 0)
                    dnp_busts = busts & (dnp_arr[tm] == 1)
                    dnp_diag[f"ask>={thr:.2f}"] = {
                        "n": int(tm.sum()),
                        "n_dnp": int((dnp_arr[tm] == 1).sum()),
                        "n_busts": int(busts.sum()),
                        "n_dnp_busts": int(dnp_busts.sum()),
                        "dnp_share_of_busts": float(dnp_busts.sum() / max(int(busts.sum()), 1)),
                    }

            f3_out[mode_name][sname] = {
                "scores": scores,
                "tiers_M_tail_ens": tiers_ens,
                "tiers_B1_recal": tiers_b1r,
                "equal_ask_bands": eq_bands,
                "dnp_bust_diag": dnp_diag,
                "top_cb_features": ms["top_cb_features"],
            }
            log(f"Dec-2026 [{mode_name}] {sname}: n={len(y)} | B1r Brier={scores['B1_recal']['brier']:.6f} | Ens dBrier={scores['M_tail_ens']['dBrier']:+.6f} (p_gid={scores['M_tail_ens']['dBrier_gid']['p_raw']:.4f}) | dLL={scores['M_tail_ens']['dLogLoss']:+.6f}")

    bh_f3, holm_f3 = bh_holm(f3_pvals)
    f3_mult = {}
    for (mn, sn, mdl, met), pv, qb, qh in zip(f3_pkeys, f3_pvals, bh_f3, holm_f3):
        f3_mult[f"{mn}|{sn}|{mdl}|{met}"] = {"p_raw": pv, "q_bh": qb, "q_holm": qh}
    f3_out["multiplicity_all_settled"] = f3_mult
    results["stage2_dec2026_qtl"] = f3_out

    # 6. Secondary Panel: real_kalshi_combos.jsonl Dec-2026 NBA bust autopsy
    combos_df = build_dec2026_combos_autopsy(box_et, res_map, name_to_pid)
    combos_out = {"n_unique_legs": int(len(combos_df)), "by_side": {}}
    if len(combos_df) > 0:
        X_cb = extract_tail_features(combos_df, phist, t_priors)
        for sy, sname in ((0, "NO"), (1, "YES")):
            m = combos_df["side_yes"].to_numpy() == sy
            sub = combos_df[m].reset_index(drop=True)
            Xs = X_cb[m]
            if len(sub) == 0:
                continue
            ms = models_f3[sy]
            p_b1r = apply_platt(ms["platt"], sub["fair"].to_numpy(dtype=np.float64))
            off = logit(p_b1r)
            p_ens = np.clip(expit(0.5 * logit(predict_residual_logit(ms["logit"], Xs, off))
                                  + 0.5 * logit(predict_residual_catboost(ms["cb"], Xs, off))), 1e-6, 1.0 - 1e-6)
            sub["p_ens"] = p_ens
            sub["ever_busted_20"] = Xs[:, 5]
            sub["emp_bust_20"] = Xs[:, 2]
            ge80 = sub[sub["ask"] >= 0.80]
            ge90 = sub[sub["ask"] >= 0.90]
            busts80 = ge80[ge80["y"] == 0]
            combos_out["by_side"][sname] = {
                "n_all": int(len(sub)),
                "n_ge80": int(len(ge80)),
                "bust_rate_ge80": float(1.0 - ge80["y"].mean()) if len(ge80) else None,
                "n_ge90": int(len(ge90)),
                "bust_rate_ge90": float(1.0 - ge90["y"].mean()) if len(ge90) else None,
                "busts_ge80_ever_busted_20_share": float(busts80["ever_busted_20"].mean()) if len(busts80) else None,
                "busts_ge80_dnp_count": int(busts80["dnp"].sum()) if len(busts80) else 0,
                "sample_busts_ge80": busts80[["date", "player", "stat", "line", "ask", "actual", "dnp", "p_ens", "ever_busted_20"]].head(15).to_dict("records"),
            }
    results["stage2_dec2026_combos"] = combos_out

    # 7. Shadow quotes maker adverse-selection sim
    log("Running shadow_quotes.db RO fill-conditional maker adverse-selection sim...")
    results["stage2_shadow_maker_sim"] = run_shadow_maker_sim(box_et, res_map, name_to_pid, phist, t_priors, models_f3)

    # 8. NHL Track 1B (a74e4360f) Real-Kalshi OOS Check
    log("Running NHL Track 1B (a74e4360f) real-Kalshi OOS check...")
    results["stage3_nhl_track1b_oos"] = run_nhl_track1b_oos(res_map)

    results["meta"]["peak_rss_mb"] = round(rss_mb(), 1)
    results["meta"]["elapsed_sec"] = round(time.time() - T0, 1)

    out_path = OUT_DIR / "results.json"
    with open(out_path, "w") as fh:
        json.dump(results, fh, indent=2)
    log(f"Saved {out_path} | Peak RSS={rss_mb():.1f} MB | Elapsed={time.time() - T0:.1f}s")


if __name__ == "__main__":
    main()
