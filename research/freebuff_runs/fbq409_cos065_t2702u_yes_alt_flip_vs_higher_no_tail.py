#!/usr/bin/env python3
"""FBQ-409 / CoS-065 Addendum (t2702u): Active-Scorer NO-to-YES Alt-Rung Flip
(YES F_no_bust20 + SL_R4_OVERDISP_CUSHION) vs Higher NO Tail (N+1/N+2).

Research only. Read-only derived parquet inputs and read-only SQLite ONLY on
data/odds_hist.db and research/line_movement/shadow_logger/shadow_quotes.db via
?mode=ro. No live APIs, no bets, no secrets, no writes outside this folder.

Guardrails (CoS-064):
  1. No synthetic-ask ROI claims from translated_main_fair historical rows.
     Historical F1/F2 is probability/bust/Brier-only; real-ask ROI is F3.
  2. ET slate_date joins + full multi-date Dec-2026 F3 (quote_time_log +
     results.jsonl, scalar/void_scalar and DNP excluded; 11-28/11-29 excluded).
  3. shadow_quotes.db fill-conditional maker adverse-selection simulation.
  4. Exact/ceil Kalshi fees, game- AND date-clustered 95% CIs (B=1000),
     BH FDR q and Holm p across the formal test family.
  5. Prior-season calibrated p_cal only; no raw uncalibrated model_p.

Outputs:
  fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.json
  fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
import re
import resource
import sqlite3
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
NBA_BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
NHL_PATH = os.path.join(RUN, "fs_nhl_dataset.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
NBA_BOX_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
NBA_PF_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
NHL_NAMES_PATH = os.path.join(ROOT, "data", "raw", "nhl_names.json")
OUT_STEM = "fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")

SEED = 4092026
B_BOOT = 1000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
MIN_MINUTES = {"NBA": 24.0, "NHL": 15.0}
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
STATS_NBA = ("pts", "reb", "ast", "tpm")
STATS_NHL = ("points", "sog")

SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "points"),
}
HIST_MARKET_MAP = {
    "NBA": {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"},
    "NHL": {"player_points": "points", "player_shots_on_goal": "sog"},
}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "Dec-2026"},
}
T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def sigmoid(z):
    z = np.clip(z, -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_taker_exact(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return FEE_TAKER * p * (1.0 - p)


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_exact(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return FEE_MAKER * p * (1.0 - p)


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return [None, None]
    phat = k / n
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((phat * (1.0 - phat) / n) + (z * z / (4.0 * n * n)))
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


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
        idx, p = valid[rank - 1]
        running = min(running, p * k / rank)
        bh[idx] = float(min(1.0, running))
    running_h = 0.0
    for rank in range(1, k + 1):
        idx, p = valid[rank - 1]
        running_h = max(running_h, p * (k - rank + 1))
        holm[idx] = float(min(1.0, running_h))
    return bh, holm


def _cluster_codes(clusters):
    _, inv = np.unique(np.asarray(clusters, dtype=object), return_inverse=True)
    C = int(inv.max()) + 1 if len(inv) else 0
    return inv, C


def cluster_boot_mean(values, clusters, seed, Bn=B_BOOT, direction="two"):
    """Cluster bootstrap CI for a mean. direction: 'gt0' (H1 mean>0), 'lt0', 'two'."""
    v = np.asarray(values, dtype=np.float64)
    v = v[np.isfinite(v)]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    inv, C = _cluster_codes(np.asarray(clusters)[np.isfinite(np.asarray(values, dtype=np.float64))])
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    sum_c = np.bincount(inv, weights=v, minlength=C)
    cnt_c = np.bincount(inv, minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(Bn, C))
    draws = sum_c[idx].sum(axis=1) / cnt_c[idx].sum(axis=1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    else:
        p = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
        p = float(min(1.0, 2.0 * min(p, 1.0 - p + 1.0 / (Bn + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def cluster_boot_ratio(y, cost, clusters, seed, Bn=B_BOOT):
    """Cluster bootstrap aggregate ROI = sum(y-cost)/sum(cost)."""
    y = np.asarray(y, dtype=np.float64)
    c = np.asarray(cost, dtype=np.float64)
    ok = np.isfinite(y) & np.isfinite(c)
    y = y[ok]
    c = c[ok]
    cl = np.asarray(clusters)[ok]
    n = len(y)
    if n == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    tot_c = float(c.sum())
    roi = float((y.sum() - tot_c) / tot_c) if tot_c > 0 else None
    inv, C = _cluster_codes(cl)
    if C < 2 or tot_c <= 0:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    prof_c = np.bincount(inv, weights=(y - c), minlength=C)
    cost_c = np.bincount(inv, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(Bn, C))
    den = cost_c[idx].sum(axis=1)
    num = prof_c[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, 0.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


# ---------------------------------------------------------------------------
# 1. Histories (causal played-game logs)
# ---------------------------------------------------------------------------
def parse_nba_box_et():
    rows = []
    for p in sorted(glob.glob(NBA_BOX_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        gid = str(d.get("id", ""))
        for t in d.get("players", []) or []:
            team = (t.get("team") or {}).get("abbreviation", "")
            for st in t.get("statistics", []) or []:
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    vals = a.get("stats", []) or []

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
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mins)) or (mins <= 0))
                    rows.append({
                        "gid": gid, "pid": str(ath.get("id", "") or ""), "date": date_et,
                        "player": str(ath.get("displayName", "") or ""), "name_norm": norm_name(ath.get("displayName", "")),
                        "team": team, "dnp": dnp, "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                    })
    box = pd.DataFrame(rows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log(f"Parsed nba_box ET: {len(box):,} player-games, {box['gid'].nunique()} games, {box['date'].min()}..{box['date'].max()}")
    return box


def build_hist_from_played(played: pd.DataFrame, cols: list[str]):
    """Build per-pid arrays with prefix sums and rolling-20 min/max for causal features."""
    hist = {}
    played = played.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    ords_all = pd.to_datetime(played["date"].astype(str).str[:10]).map(datetime.toordinal).to_numpy(dtype=np.int32)
    played = played.assign(_ord=ords_all)
    boundaries = np.flatnonzero(np.concatenate(([True], played["pid"].to_numpy()[1:] != played["pid"].to_numpy()[:-1], [True])))
    pids = played["pid"].to_numpy()
    cols_data = {c: played[c].to_numpy(dtype=np.float64) for c in cols}
    for bi in range(len(boundaries) - 1):
        s, e = int(boundaries[bi]), int(boundaries[bi + 1])
        pid = str(pids[s])
        h = {"ords": played["_ord"].to_numpy(dtype=np.int32)[s:e], "cum": {}, "csq": {}, "rmin": {}, "rmax": {}}
        for c in cols:
            arr = cols_data[c][s:e]
            h["cum"][c] = np.concatenate(([0.0], np.cumsum(arr)))
            h["csq"][c] = np.concatenate(([0.0], np.cumsum(arr * arr)))
            sr = pd.Series(arr)
            h["rmin"][c] = sr.rolling(20, min_periods=1).min().to_numpy()
            h["rmax"][c] = sr.rolling(20, min_periods=1).max().to_numpy()
        hist[pid] = h
    return hist


def build_nba_history(box_et: pd.DataFrame):
    pf = pickle.load(open(NBA_PF_PATH, "rb"))[["gid", "pid", "date", "dnp", "min", "pts", "reb", "ast", "tpm"]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)
    cols = ["gid", "pid", "date", "dnp", "min", "pts", "reb", "ast", "tpm"]
    allp = pd.concat([pf[cols], box_et[cols]], ignore_index=True)
    allp = allp.drop_duplicates(["pid", "date", "gid"])
    allp = allp[(allp["dnp"] == 0) & (allp["min"] > 0)].copy()
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        allp = allp[np.isfinite(allp[c].astype(float))]
    hist = build_hist_from_played(allp, ["min", "pts", "reb", "ast", "tpm"])

    base = pd.read_parquet(NBA_BASE_PATH, columns=["gid", "pid", "player"])
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["nn"] = base["player"].map(norm_name)
    gid_nn_to_pid = {k: v for k, v in zip(zip(base["gid"], base["nn"]), base["pid"])}
    name_to_pid = {}
    for nn, pid in zip(base["nn"], base["pid"]):
        name_to_pid.setdefault(nn, pid)
    for nn, pid in zip(box_et["name_norm"], box_et["pid"].astype(str)):
        if nn and pid:
            name_to_pid.setdefault(nn, pid)
    log(f"Built NBA history: {len(hist):,} pids, {sum(len(h['ords']) for h in hist.values()):,} played rows")
    return hist, gid_nn_to_pid, name_to_pid


def build_nhl_history():
    names = json.load(open(NHL_NAMES_PATH))
    pid_to_name = {str(k): str(v) for k, v in names.items()}
    n = pd.read_parquet(NHL_PATH, columns=["gid", "pid", "name", "date", "cur_toi", "y_points", "y_sog"]).copy()
    n["pid"] = n["pid"].astype(str)
    n["date"] = n["date"].astype(str).str[:10]
    # add names where dataset has them
    for pid, nm in zip(n["pid"], n["name"].astype(str)):
        if nm.strip() and pid not in pid_to_name:
            pid_to_name[pid] = nm.strip()
    name_to_pid = {}
    for pid, nm in pid_to_name.items():
        name_to_pid.setdefault(norm_name(nm), pid)
    # also map non-empty dataset names to pids
    for pid, nm in zip(n["pid"], n["name"].astype(str)):
        if nm.strip():
            name_to_pid.setdefault(norm_name(nm), pid)
    played = n[(n["cur_toi"] > 0) & np.isfinite(n["cur_toi"]) & np.isfinite(n["y_points"]) & np.isfinite(n["y_sog"])].copy()
    played = played.rename(columns={"cur_toi": "min", "y_points": "points", "y_sog": "sog"})
    hist = build_hist_from_played(played, ["min", "points", "sog"])
    # box lookup (date, pid) for DNP / coverage
    box_rows = n[["date", "pid", "gid", "cur_toi"]].drop_duplicates(["date", "pid"])
    box_map = {}
    for r in box_rows.itertuples(index=False):
        box_map[(r.date, str(r.pid))] = (str(r.gid), float(r.cur_toi))
    log(f"Built NHL history: {len(hist):,} pids, {len(played):,} played rows, names mapped={len(name_to_pid):,}")
    return hist, name_to_pid, box_map, pid_to_name


def attach_causal_features(df: pd.DataFrame, hist: dict, min_minutes: float, date_col: str = "date"):
    """Attach causal rolling-30 prior stats + exact F_no_bust20 last-20 min/max.

    prior_n = total prior played games in unified history (used by F_no_bust20).
    prior_mean/sd/min_mean/min_sd = last-30 played games (ddof=1, matching fs_parlay_legs f_*).
    vmin20/vmax20 = min/max of last up-to-20 prior played games for stat.
    """
    df = df.copy()
    n = len(df)
    if n == 0:
        for c in ["prior_n", "n30", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "vmin20", "vmax20"]:
            df[c] = np.nan
        df["thr"] = np.nan
        df["fnb20"] = False
        df["cushion_z"] = np.nan
        df["cushion_yes"] = False
        df["r4_yes_keep"] = False
        df["active"] = False
        return df
    pids = df["pid"].astype(str).to_numpy()
    dates = df[date_col].astype(str).str[:10].to_numpy()
    stats = df["stat"].astype(str).to_numpy()
    keys = list(dict.fromkeys(zip(pids, dates, stats)))
    cache = {}
    for pid, dstr, st in keys:
        h = hist.get(str(pid))
        if h is None:
            cache[(pid, dstr, st)] = (0.0, 0.0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan)
            continue
        try:
            dord = datetime.fromisoformat(dstr).toordinal()
        except Exception:
            cache[(pid, dstr, st)] = (0.0, 0.0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan)
            continue
        ords = h["ords"]
        idx = int(np.searchsorted(ords, dord, side="left"))
        if idx == 0:
            cache[(pid, dstr, st)] = (0.0, 0.0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan)
            continue
        if st not in h["cum"]:
            cache[(pid, dstr, st)] = (float(idx), 0.0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan)
            continue
        start = max(0, idx - 30)
        cnt = idx - start
        s1 = h["cum"][st][idx] - h["cum"][st][start]
        s2 = h["csq"][st][idx] - h["csq"][st][start]
        mean = s1 / cnt
        if cnt > 1:
            var = max((s2 - s1 * s1 / cnt) / (cnt - 1), 0.0)
        else:
            var = 0.0
        sd = math.sqrt(var)
        s1m = h["cum"]["min"][idx] - h["cum"]["min"][start]
        s2m = h["csq"]["min"][idx] - h["csq"]["min"][start]
        mm = s1m / cnt
        if cnt > 1:
            varm = max((s2m - s1m * s1m / cnt) / (cnt - 1), 0.0)
        else:
            varm = 0.0
        msd = math.sqrt(varm)
        vmin = float(h["rmin"][st][idx - 1])
        vmax = float(h["rmax"][st][idx - 1])
        cache[(pid, dstr, st)] = (float(idx), float(cnt), float(mean), float(sd), float(mm), float(msd), vmin, vmax)
    arr = [cache[(p, d, s)] for p, d, s in zip(pids, dates, stats)]
    names = ["prior_n", "n30", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "vmin20", "vmax20"]
    for j, nm in enumerate(names):
        df[nm] = [a[j] for a in arr]
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["thr"] = np.ceil(df["line"].to_numpy(dtype=np.float64) - 1e-9)
    side_yes = df["side_yes"].astype(int).to_numpy() == 1
    vmin = df["vmin20"].to_numpy(dtype=np.float64)
    vmax = df["vmax20"].to_numpy(dtype=np.float64)
    thr = df["thr"].to_numpy(dtype=np.float64)
    yes_ok = vmin >= thr
    no_ok = vmax < thr
    ever_busted = np.where(side_yes, ~yes_ok, ~no_ok)
    df["ever_busted_20"] = ever_busted.astype(int)
    df["fnb20"] = (df["prior_n"].to_numpy(dtype=np.float64) >= 10.0) & (~ever_busted)
    df["cushion_z"] = (df["prior_mean"].to_numpy(dtype=np.float64) - df["line"].to_numpy(dtype=np.float64)) / np.maximum(df["prior_sd"].to_numpy(dtype=np.float64), 0.5)
    df["cushion_yes"] = (df["cushion_z"] >= 1.2) & (df["prior_min_mean"].to_numpy(dtype=np.float64) >= min_minutes)
    df["r4_yes_keep"] = df["cushion_yes"]
    df["active"] = (df["prior_min_mean"].to_numpy(dtype=np.float64) >= min_minutes) & (df["prior_n"].to_numpy(dtype=np.float64) >= 10.0)
    return df


# ---------------------------------------------------------------------------
# 2. Historical legs (F1/F2) from shared fs_parlay_legs.parquet
# ---------------------------------------------------------------------------
def load_hist_sport(sport: str, hist_map: dict, min_minutes: float):
    cols = [
        "sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair",
        "hit", "actual", "price_source",
    ]
    df = pd.read_parquet(LEGS_PATH, columns=cols)
    df = df[(df["sport"] == sport) & (df["market"].isin(HIST_MARKET_MAP[sport].keys()))].copy()
    df["stat"] = df["market"].map(HIST_MARKET_MAP[sport])
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df["season"] = df["season"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["pname"] = df["entity"].map(norm_name)
    df["side_yes"] = df["side"].astype(str).str.upper().isin(["YES", "OVER"]).astype(int)
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["fair"] = pd.to_numeric(df["fair"], errors="coerce")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df = df.dropna(subset=["y", "line", "fair", "ask"]).reset_index(drop=True)
    df["y"] = df["y"].astype(int)
    # player pid
    if sport == "NBA":
        gid_nn_to_pid = hist_map["gid_nn"]
        name_to_pid = hist_map["name_to_pid"]
        df["pid"] = [
            gid_nn_to_pid.get((g, nn), name_to_pid.get(nn, ""))
            for g, nn in zip(df["gid"], df["pname"])
        ]
        hist = hist_map["hist"]
    else:
        name_to_pid = hist_map["name_to_pid"]
        df["pid"] = [name_to_pid.get(nn, "") for nn in df["pname"]]
        hist = hist_map["hist"]
    df = attach_causal_features(df, hist, min_minutes, date_col="date")
    df["spread"] = np.nan
    df["bid"] = np.nan
    log(f"Loaded hist {sport}: n={len(df):,}, seasons={df['season'].value_counts().sort_index().to_dict()}, pid_matched={(df['pid']!='').mean():.1%}, active={int(df['active'].sum()):,}")
    return df


# ---------------------------------------------------------------------------
# 3. Dec-2026 F3 real-Kalshi panel (quote_time_log + results.jsonl + ET join)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_scalar = 0
    n_other = 0
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            ser = t.split("-")[0]
            if ser not in SERIES_MAP:
                continue
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
            else:
                n_other += 1
    log(f"results.jsonl binary F3 props: {len(res):,} (dropped scalar/void_scalar={n_scalar}, other={n_other})")
    return res, n_scalar, n_other


def build_f3_legs(box_et, nba_maps, nhl_maps, res_map):
    res_keys = set(res_map.keys())
    snaps = sorted(glob.glob(SNAP_GLOB))
    read_cols = [
        "ticker", "series", "game_start_utc", "game_date_pt", "minutes_to_tip", "pregame",
        "player", "line", "side", "bid", "ask", "proj_minutes", "injury_status", "game_key",
    ]
    parts = []
    n_files = 0
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=read_cols)
        except Exception:
            continue
        n_files += 1
        if len(s) == 0:
            continue
        s = s[s["series"].isin(SERIES_MAP.keys()) & (s["pregame"] == True)].copy()
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_keys)]
        if len(s) == 0:
            continue
        for c in ["minutes_to_tip", "line", "bid", "ask"]:
            s[c] = pd.to_numeric(s[c], errors="coerce")
        sp = s["ask"] - s["bid"]
        ok = (s["minutes_to_tip"] >= 5.0) & (s["bid"] >= 0.01) & (s["bid"] <= 0.99) & \
             (s["ask"] >= 0.01) & (s["ask"] <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        if len(s) == 0:
            continue
        s = s.sort_values(["minutes_to_tip"]).drop_duplicates(["ticker", "side"], keep="first")
        parts.append(s)
    df = pd.concat(parts, ignore_index=True)
    df = df.sort_values(["minutes_to_tip"]).drop_duplicates(["ticker", "side"], keep="first").reset_index(drop=True)
    log(f"F3 quote_time_log: files={n_files}, settled valid pregame leg-sides={len(df):,}")

    # ET slate_date from game_start_utc (not raw UTC)
    gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    et_date = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    fallback = df["game_date_pt"].astype(str).str[:10]
    df["date"] = et_date.where(et_date.notna() & (et_date != "None"), fallback)
    n_bad_date = int(df["date"].str.slice(5, 10).isin(BAD_MMDD).sum())
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    df["sport"] = df["series"].map(lambda x: SERIES_MAP[x][0])
    df["stat"] = df["series"].map(lambda x: SERIES_MAP[x][1])
    df["side_yes"] = (df["side"].astype(str).str.lower() == "yes").astype(int)
    df["y_yes"] = df["ticker"].map(res_map).astype(int)
    df["y"] = np.where(df["side_yes"] == 1, df["y_yes"], 1 - df["y_yes"]).astype(int)
    df["pname"] = df["player"].map(norm_name)
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["fair"] = np.clip((df["ask"] + df["bid"]) / 2.0, 0.005, 0.995)
    df["spread"] = df["ask"] - df["bid"]
    df["gid"] = df["game_key"].astype(str)
    bad_gk = (~df["game_key"].notna()) | (df["gid"].isin(["", "nan", "None"]))
    if bad_gk.any():
        df.loc[bad_gk, "gid"] = df.loc[bad_gk, "ticker"].str.rsplit("-", n=1).str[0]
    df["price_source"] = "kalshi_ask_real"

    # DNP / pid mapping: NBA from ET nba_box, NHL from fs_nhl_dataset when available
    box_key = {(r.date, r.name_norm): r for r in box_et.itertuples(index=False)}
    nhl_box_map, nhl_name_to_pid = nhl_maps["box_map"], nhl_maps["name_to_pid"]
    nba_name_to_pid = nba_maps["name_to_pid"]

    pids, dnp_flags, box_cov = [], [], []
    for r in df.itertuples(index=False):
        if r.sport == "NBA":
            br = box_key.get((r.date, r.pname))
            if br is not None:
                pids.append(str(br.pid))
                dnp_flags.append(int(br.dnp))
                box_cov.append(1)
            else:
                pids.append(nba_name_to_pid.get(r.pname, ""))
                dnp_flags.append(1)
                box_cov.append(0)
        else:
            pid = nhl_name_to_pid.get(r.pname, "")
            pids.append(pid)
            if pid and (r.date, pid) in nhl_box_map:
                box_cov.append(1)
                dnp_flags.append(0 if nhl_box_map[(r.date, pid)][1] > 0 else 1)
            else:
                box_cov.append(0)
                dnp_flags.append(0)
    df["pid"] = pids
    df["dnp"] = dnp_flags
    df["box_covered"] = box_cov
    n_dnp_known = int(((df["dnp"] == 1)).sum())
    df = df[df["dnp"] == 0].copy()

    # causal features per sport
    out_parts = []
    for sport, hist in [("NBA", nba_maps["hist"]), ("NHL", nhl_maps["hist"])]:
        sub = df[df["sport"] == sport].copy()
        if len(sub) == 0:
            continue
        sub = attach_causal_features(sub, hist, MIN_MINUTES[sport], date_col="date")
        out_parts.append(sub)
    df = pd.concat(out_parts, ignore_index=True)
    df["thr"] = np.ceil(df["line"].to_numpy(dtype=np.float64) - 1e-9)
    log(f"F3 primary (DNP dropped={n_dnp_known}, bad_dates={n_bad_date}): n={len(df):,}, dates={df['date'].nunique()} "
        f"({df['date'].min()}..{df['date'].max()}), games={df['gid'].nunique()}, "
        f"by_sport={df.groupby('sport').size().to_dict()}, active={int(df['active'].sum()):,}")
    return df, {"n_files": n_files, "n_dnp_dropped": n_dnp_known, "n_bad_dates": n_bad_date}


# ---------------------------------------------------------------------------
# 4. Calibration (prior-season / prior-fold only)
# ---------------------------------------------------------------------------
def add_cal_features(df: pd.DataFrame):
    df = df.copy()
    b1 = np.clip(pd.to_numeric(df["fair"], errors="coerce").to_numpy(dtype=np.float64), 0.005, 0.995)
    df["b1_fair"] = b1
    df["logit_b1"] = logit(b1)
    df["z_signed"] = (df["prior_mean"].to_numpy(dtype=np.float64) - df["line"].to_numpy(dtype=np.float64)) / np.maximum(df["prior_sd"].to_numpy(dtype=np.float64), 0.5)
    df["prior_sd_c"] = np.clip(df["prior_sd"].to_numpy(dtype=np.float64), 0.1, 20.0)
    df["prior_min_c"] = df["prior_min_mean"].to_numpy(dtype=np.float64) / 10.0
    df["prior_n_s"] = df["prior_n"].to_numpy(dtype=np.float64) / 100.0
    df["fnb20_f"] = df["fnb20"].astype(float)
    df["cushion_f"] = df["cushion_yes"].astype(float)
    st = df["stat"].astype(str)
    for s in STATS_NBA:
        df[f"is_{s}"] = (st == s).astype(float)
    for s in STATS_NHL:
        df[f"is_{s}"] = (st == s).astype(float)
    return df


FEATURES = {
    "NBA": ["logit_b1", "z_signed", "prior_sd_c", "prior_min_c", "prior_n_s", "line", "fnb20_f", "cushion_f", "is_pts", "is_reb", "is_ast"],
    "NHL": ["logit_b1", "z_signed", "prior_sd_c", "prior_min_c", "prior_n_s", "line", "fnb20_f", "cushion_f", "is_sog"],
}


def fit_pcal(train_df: pd.DataFrame, sport: str, side_yes: int):
    """Fit prior-fold logistic p_cal on active-rotation legs for one side."""
    feats = FEATURES[sport]
    tr = train_df[(train_df["side_yes"] == side_yes) & train_df["active"]].copy()
    tr = tr[np.isfinite(tr["b1_fair"].to_numpy(dtype=np.float64))]
    X = tr[feats].to_numpy(dtype=np.float64)
    y = tr["y"].to_numpy(dtype=int)
    ok = np.isfinite(X).all(axis=1) & np.isin(y, [0, 1])
    X = X[ok]
    y = y[ok]
    info = {"n_train": int(len(y)), "fit": False, "sport": sport, "side_yes": int(side_yes)}
    if len(y) < 200 or len(np.unique(y)) < 2:
        return None, info
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd
    clf = LogisticRegression(C=1.0, max_iter=200, solver="lbfgs")
    clf.fit(Xs, y)
    info.update({
        "fit": True, "coef": [float(v) for v in clf.coef_[0]], "intercept": float(clf.intercept_[0]),
        "train_hit": float(y.mean()),
    })
    return {"mu": mu, "sd": sd, "coef": clf.coef_[0].copy(), "intercept": float(clf.intercept_[0]), "feats": feats}, info


def apply_pcal(df: pd.DataFrame, model, sport: str, side_yes: int):
    out = df.copy()
    if "p_cal" not in out.columns:
        out["p_cal"] = np.nan
    mask = out["side_yes"] == side_yes
    if mask.any():
        if model is None:
            out.loc[mask, "p_cal"] = out.loc[mask, "b1_fair"].to_numpy(dtype=np.float64)
        else:
            X = out.loc[mask, model["feats"]].to_numpy(dtype=np.float64)
            Xs = (X - model["mu"]) / model["sd"]
            pred = sigmoid(Xs @ model["coef"] + model["intercept"])
            out.loc[mask, "p_cal"] = np.clip(pred, 0.005, 0.995)
    return out


# ---------------------------------------------------------------------------
# 5. Three-arm matching per player-game
# ---------------------------------------------------------------------------
def build_matched_arms(df: pd.DataFrame, price_col: str):
    """Given leg-level active-universe rows, build NO_ORIG, lowered YES alt arms,
    and higher NO arms (N+1/N+2 + next-posted sensitivity) per player-game-stat."""
    keys = ["date", "gid", "pname", "stat"]
    arm_cols = ["p", "ask", "fair", "y", "p_cal", "line", "thr", "price_source",
                "fnb20", "r4_yes_keep", "cushion_yes", "bid", "fut_ask_min", "time_to_tip", "spread"]
    if len(df) == 0:
        return pd.DataFrame()
    d = df.copy()
    d["p"] = pd.to_numeric(d[price_col], errors="coerce")
    arm_cols = [c for c in arm_cols if c in d.columns]
    d = d[np.isfinite(d["p"])]
    if len(d) == 0:
        return pd.DataFrame()
    d["_dist"] = (d["p"] - 0.87).abs()
    # Original NO rung in 80-94c
    no = d[(d["side_yes"] == 0) & (d["p"] >= 0.80) & (d["p"] <= 0.94)].copy()
    if len(no) == 0:
        return pd.DataFrame()
    no = no.sort_values(keys + ["_dist", "p", "line"]).drop_duplicates(keys, keep="first")
    base_cols = arm_cols
    out = no[keys + base_cols].copy()
    out = out.rename(columns={c: "no_" + c for c in base_cols})

    def merge_arm(out_df, cand_df, prefix):
        if len(cand_df) == 0:
            return out_df
        cc = cand_df.copy()
        cc = cc.rename(columns={c: prefix + c for c in base_cols})
        return out_df.merge(cc[keys + [prefix + c for c in base_cols]], on=keys, how="left")

    # Higher NO rungs (exact threshold N+1 / N+2)
    no_pool = d[d["side_yes"] == 0][keys + base_cols].copy()
    for add, prefix in [(1, "n1_"), (2, "n2_")]:
        tgt = out[keys + ["no_thr"]].copy()
        tgt["_thr_match"] = tgt["no_thr"] + add
        pool = no_pool.rename(columns={"thr": "_thr_match"})
        pool = pool.sort_values("p").drop_duplicates(keys + ["_thr_match"], keep="first")
        mm = tgt.merge(pool, on=keys + ["_thr_match"], how="left")
        mm = mm.drop(columns=["_thr_match", "no_thr"], errors="ignore")
        mm = mm.rename(columns={c: prefix + c for c in base_cols})
        out = out.merge(mm, on=keys, how="left")

    # NEXT_NO sensitivity (next posted NO rung above N)
    tgt = out[keys + ["no_thr"]].copy()
    cand = tgt.merge(no_pool, on=keys, how="inner")
    cand = cand[cand["thr"] > cand["no_thr"]].sort_values(keys + ["thr"]).drop_duplicates(keys, keep="first")
    if len(cand):
        cand = cand.drop(columns=["no_thr"])
        cand = cand.rename(columns={c: "next_" + c for c in base_cols})
        out = out.merge(cand[keys + ["next_" + c for c in base_cols]], on=keys, how="left")
    else:
        for c in base_cols:
            out["next_" + c] = np.nan

    # Lowered YES alt rungs in 80-96c, gated by F_no_bust20 / R4 / both
    yes_pool = d[(d["side_yes"] == 1) & (d["p"] >= 0.80) & (d["p"] <= 0.96)][keys + base_cols].copy()
    cand = out[keys + ["no_thr"]].merge(yes_pool, on=keys, how="inner")
    cand = cand[cand["thr"] < cand["no_thr"]].copy()
    if len(cand):
        cand["_d90"] = (cand["p"] - 0.90).abs()
    filters = {
        "base": np.ones(len(cand), dtype=bool) if len(cand) else np.array([], dtype=bool),
        "f": cand["fnb20"].astype(bool).to_numpy() if len(cand) else np.array([], dtype=bool),
        "r4": cand["r4_yes_keep"].astype(bool).to_numpy() if len(cand) else np.array([], dtype=bool),
        "both": (cand["fnb20"].astype(bool) & cand["r4_yes_keep"].astype(bool)).to_numpy() if len(cand) else np.array([], dtype=bool),
    }
    for fname, fmasks in filters.items():
        prefix = f"yes_{fname}_"
        cf = cand[fmasks].copy() if len(cand) else cand
        if len(cf):
            cf = cf.sort_values(keys + ["thr", "_d90", "p"], ascending=[True, True, True, True, False, True, True])
            cf = cf.drop_duplicates(keys, keep="first")
            cf = cf.drop(columns=["no_thr", "_d90"], errors="ignore")
            out = merge_arm(out, cf, prefix)
        else:
            for c in base_cols:
                out[prefix + c] = np.nan
    return out


def arm_frame(out: pd.DataFrame, prefix: str):
    """Extract one arm's leg-level arrays from matched out frame."""
    col_p = prefix + "p"
    if len(out) == 0 or col_p not in out.columns:
        return pd.DataFrame()
    sub = out[out[col_p].notna()].copy()
    if len(sub) == 0:
        return pd.DataFrame()
    m = pd.DataFrame({
        "date": sub["date"].to_numpy(),
        "gid": sub["gid"].to_numpy(),
        "pname": sub["pname"].to_numpy(),
        "stat": sub["stat"].to_numpy(),
        "p": sub[col_p].to_numpy(dtype=np.float64),
        "y": sub[prefix + "y"].to_numpy(dtype=np.float64),
        "ask": sub[prefix + "ask"].to_numpy(dtype=np.float64) if prefix + "ask" in sub.columns else np.nan,
        "fair": sub[prefix + "fair"].to_numpy(dtype=np.float64) if prefix + "fair" in sub.columns else np.nan,
        "p_cal": sub[prefix + "p_cal"].to_numpy(dtype=np.float64) if prefix + "p_cal" in sub.columns else np.nan,
        "line": sub[prefix + "line"].to_numpy(dtype=np.float64) if prefix + "line" in sub.columns else np.nan,
        "thr": sub[prefix + "thr"].to_numpy(dtype=np.float64) if prefix + "thr" in sub.columns else np.nan,
        "price_source": sub[prefix + "price_source"].to_numpy() if prefix + "price_source" in sub.columns else "na",
        "fnb20": sub[prefix + "fnb20"].to_numpy() if prefix + "fnb20" in sub.columns else np.nan,
        "r4_yes_keep": sub[prefix + "r4_yes_keep"].to_numpy() if prefix + "r4_yes_keep" in sub.columns else np.nan,
    })
    for c in ["bid", "fut_ask_min", "time_to_tip", "spread"]:
        if prefix + c in sub.columns:
            m[c] = sub[prefix + c].to_numpy(dtype=np.float64)
    return m


# ---------------------------------------------------------------------------
# 6. Metrics
# ---------------------------------------------------------------------------
def losses(prob, y):
    p = np.clip(np.asarray(prob, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    yy = np.asarray(y, dtype=np.float64)
    brier = (p - yy) ** 2
    ll = -(yy * np.log(p) + (1.0 - yy) * np.log(1.0 - p))
    return brier, ll


def eval_arm(arm: pd.DataFrame, is_f3: bool, seed_i: int, label: str):
    n = len(arm)
    if n == 0:
        return {"n": 0, "label": label}
    y = arm["y"].to_numpy(dtype=np.float64)
    p = arm["p"].to_numpy(dtype=np.float64)
    ask = arm["ask"].to_numpy(dtype=np.float64)
    fair = arm["fair"].to_numpy(dtype=np.float64)
    b1 = np.where(np.isfinite(fair), np.clip(fair, 0.005, 0.995), np.clip(p, 0.005, 0.995))
    pc = np.where(np.isfinite(arm["p_cal"].to_numpy(dtype=np.float64)), np.clip(arm["p_cal"].to_numpy(dtype=np.float64), 0.005, 0.995), b1)
    gids = arm["gid"].to_numpy()
    dates = arm["date"].to_numpy()
    hit = float(y.mean())
    bust = 1.0 - hit
    ge80 = p >= 0.80
    ge90 = p >= 0.90
    hit_g, hit_d = cluster_boot_mean(y, gids, seed_i + 1, direction="two"), cluster_boot_mean(y, dates, seed_i + 2, direction="two")
    bust_g, bust_d = cluster_boot_mean(1.0 - y, gids, seed_i + 3, direction="two"), cluster_boot_mean(1.0 - y, dates, seed_i + 4, direction="two")
    ask_valid = np.isfinite(ask)
    rma = y - ask
    rma_g = cluster_boot_mean(rma[ask_valid], gids[ask_valid], seed_i + 5, direction="two") if ask_valid.any() else {"mean": None, "ci95": [None, None]}
    rma_d = cluster_boot_mean(rma[ask_valid], dates[ask_valid], seed_i + 6, direction="two") if ask_valid.any() else {"mean": None, "ci95": [None, None]}
    rmaf = y - fair
    rmaf_g = cluster_boot_mean(rmaf[np.isfinite(fair)], gids[np.isfinite(fair)], seed_i + 7, direction="two") if np.isfinite(fair).any() else {"mean": None, "ci95": [None, None]}
    # Brier / log-loss vs B1 (positive dBrier = p_cal better than B1)
    br_b1, ll_b1 = losses(b1, y)
    br_pc, ll_pc = losses(pc, y)
    dbrier = br_b1 - br_pc
    dll = ll_b1 - ll_pc
    db_g = cluster_boot_mean(dbrier, gids, seed_i + 8, direction="gt0")
    db_d = cluster_boot_mean(dbrier, dates, seed_i + 9, direction="gt0")
    dl_g = cluster_boot_mean(dll, gids, seed_i + 10, direction="gt0")
    dl_d = cluster_boot_mean(dll, dates, seed_i + 11, direction="gt0")
    res = {
        "n": int(n), "n_games": int(arm["gid"].nunique()), "n_days": int(arm["date"].nunique()),
        "date_min": str(arm["date"].min()), "date_max": str(arm["date"].max()),
        "too_short_flag": bool(arm["date"].nunique() < 14),
        "mean_price": float(np.nanmean(p)),
        "mean_ask": float(np.nanmean(ask)) if ask_valid.any() else None,
        "mean_fair_b1": float(np.nanmean(b1)) if np.isfinite(fair).any() else None,
        "mean_p_cal": float(np.nanmean(pc)),
        "realized_hit": hit, "hit_wilson95": wilson_ci(int(y.sum()), n),
        "hit_ci_gid": hit_g["ci95"], "hit_ci_date": hit_d["ci95"],
        "bust_rate": bust, "bust_ci_gid": bust_g["ci95"], "bust_ci_date": bust_d["ci95"],
        "n_ge80": int(ge80.sum()), "bust_ge80": float((1.0 - y[ge80]).mean()) if ge80.any() else None,
        "n_ge90": int(ge90.sum()), "bust_ge90": float((1.0 - y[ge90]).mean()) if ge90.any() else None,
        "realized_minus_ask": float(np.nanmean(rma)) if ask_valid.any() else None,
        "realized_minus_ask_ci_gid": rma_g["ci95"], "realized_minus_ask_ci_date": rma_d["ci95"],
        "realized_minus_fair": float(np.nanmean(rmaf)) if np.isfinite(fair).any() else None,
        "realized_minus_fair_ci_gid": rmaf_g["ci95"],
        "brier_b1": float(br_b1.mean()), "brier_p_cal": float(br_pc.mean()),
        "logloss_b1": float(ll_b1.mean()), "logloss_p_cal": float(ll_pc.mean()),
        "dBrier_vs_B1": float(dbrier.mean()), "dBrier_gid": db_g, "dBrier_date": db_d,
        "dLogLoss_vs_B1": float(dll.mean()), "dLogLoss_gid": dl_g, "dLogLoss_date": dl_d,
    }
    # tail (>=90c) score vs B1
    if ge90.sum() >= 10:
        b90, l90 = losses(b1[ge90], y[ge90])
        bp90, lp90 = losses(pc[ge90], y[ge90])
        res["dBrier_ge90_vs_B1"] = float((b90 - bp90).mean())
        res["dLogLoss_ge90_vs_B1"] = float((l90 - lp90).mean())
        res["n_ge90_score"] = int(ge90.sum())
    if is_f3 and ask_valid.all():
        c_ex = ask + fee_taker_exact(ask)
        c_cl = ask + fee_taker_ceil(ask)
        res["roi_exact_gid"] = cluster_boot_ratio(y, c_ex, gids, seed_i + 12)
        res["roi_ceil_gid"] = cluster_boot_ratio(y, c_cl, gids, seed_i + 13)
        res["roi_ceil_date"] = cluster_boot_ratio(y, c_cl, dates, seed_i + 14)
        # synthetic ban check: F3 is real Kalshi ask
        res["roi_source"] = "real_kalshi_ask"
    else:
        res["roi_source"] = "SYNTHETIC_HIST_PROXY_NO_ROI_CLAIM"
        # real-vig consensus_main subset only (auxiliary, never gate on synthetic translated rows)
        ps = arm["price_source"].astype(str).to_numpy()
        rv = np.isin(ps, ["consensus_main", "book_contract", "book_game_contract"]) & ask_valid
        if rv.sum() >= 10:
            c_cl = ask[rv] + fee_taker_ceil(ask[rv])
            res["realvig_roi_ceil_gid"] = cluster_boot_ratio(y[rv], c_cl, gids[rv], seed_i + 15)
            res["realvig_n"] = int(rv.sum())
        else:
            res["realvig_n"] = int(rv.sum())
    return res


def paired_comparison(out: pd.DataFrame, alt_prefix: str, base_prefix: str, is_f3: bool, seed_i: int):
    """Paired player-game comparison alt vs base on matched keys."""
    ap = out.get(alt_prefix + "p")
    bp = out.get(base_prefix + "p")
    if ap is None or bp is None:
        return {"n": 0}
    m = out[ap.notna() & bp.notna()].copy()
    if len(m) == 0:
        return {"n": 0}
    y_a = m[alt_prefix + "y"].to_numpy(dtype=np.float64)
    y_b = m[base_prefix + "y"].to_numpy(dtype=np.float64)
    p_a = m[alt_prefix + "p"].to_numpy(dtype=np.float64)
    p_b = m[base_prefix + "p"].to_numpy(dtype=np.float64)
    ask_a = m[alt_prefix + "ask"].to_numpy(dtype=np.float64)
    ask_b = m[base_prefix + "ask"].to_numpy(dtype=np.float64)
    fair_a = m[alt_prefix + "fair"].to_numpy(dtype=np.float64)
    fair_b = m[base_prefix + "fair"].to_numpy(dtype=np.float64)
    pc_a = m[alt_prefix + "p_cal"].to_numpy(dtype=np.float64)
    pc_b = m[base_prefix + "p_cal"].to_numpy(dtype=np.float64)
    pc_a = np.where(np.isfinite(pc_a), np.clip(pc_a, 0.005, 0.995), np.clip(np.where(np.isfinite(fair_a), fair_a, p_a), 0.005, 0.995))
    pc_b = np.where(np.isfinite(pc_b), np.clip(pc_b, 0.005, 0.995), np.clip(np.where(np.isfinite(fair_b), fair_b, p_b), 0.005, 0.995))
    gids = m["gid"].to_numpy()
    dates = m["date"].to_numpy()
    bust_a = 1.0 - y_a
    bust_b = 1.0 - y_b
    dbust = bust_a - bust_b
    outd = {
        "n": int(len(m)), "n_games": int(m["gid"].nunique()), "n_days": int(m["date"].nunique()),
        "alt_bust": float(bust_a.mean()), "base_bust": float(bust_b.mean()),
        "bust_diff_pp": float(dbust.mean() * 100.0),
        "bust_gid": cluster_boot_mean(dbust, gids, seed_i + 1, direction="lt0"),
        "bust_date": cluster_boot_mean(dbust, dates, seed_i + 2, direction="lt0"),
        "alt_mean_p": float(p_a.mean()), "base_mean_p": float(p_b.mean()),
    }
    # >=90c subset (both legs >= 0.90)
    ge90 = (p_a >= 0.90) & (p_b >= 0.90)
    if ge90.sum() >= 10:
        d90 = dbust[ge90]
        outd["n_ge90"] = int(ge90.sum())
        outd["bust_diff_ge90_pp"] = float(d90.mean() * 100.0)
        outd["bust_ge90_gid"] = cluster_boot_mean(d90, gids[ge90], seed_i + 3, direction="lt0")
        outd["bust_ge90_date"] = cluster_boot_mean(d90, dates[ge90], seed_i + 4, direction="lt0")
    else:
        outd["n_ge90"] = int(ge90.sum())
    # paired Brier/log-loss using p_cal (loss_alt - loss_base; negative = alt better)
    br_a, ll_a = losses(pc_a, y_a)
    br_b, ll_b = losses(pc_b, y_b)
    dbr = br_a - br_b
    dll = ll_a - ll_b
    outd["brier_loss_diff"] = float(dbr.mean())
    outd["brier_gid"] = cluster_boot_mean(dbr, gids, seed_i + 5, direction="lt0")
    outd["brier_date"] = cluster_boot_mean(dbr, dates, seed_i + 6, direction="lt0")
    outd["logloss_loss_diff"] = float(dll.mean())
    outd["logloss_gid"] = cluster_boot_mean(dll, gids, seed_i + 7, direction="lt0")
    outd["logloss_date"] = cluster_boot_mean(dll, dates, seed_i + 8, direction="lt0")
    if is_f3:
        ca = ask_a + fee_taker_ceil(ask_a)
        cb = ask_b + fee_taker_ceil(ask_b)
        roi_a = (y_a - ca) / ca
        roi_b = (y_b - cb) / cb
        droi = roi_a - roi_b
        outd["alt_roi_ceil_meanleg"] = float(roi_a.mean())
        outd["base_roi_ceil_meanleg"] = float(roi_b.mean())
        outd["roi_diff_pp"] = float(droi.mean() * 100.0)
        outd["roi_diff_gid"] = cluster_boot_mean(droi, gids, seed_i + 9, direction="gt0")
        outd["roi_diff_date"] = cluster_boot_mean(droi, dates, seed_i + 10, direction="gt0")
    return outd


# ---------------------------------------------------------------------------
# 7. Shadow_quotes.db fill-conditional maker adverse-selection sim
# ---------------------------------------------------------------------------
def run_shadow_sim(nba_maps, nhl_maps, res_map):
    con = sqlite3.connect("file:" + SHADOW_DB + "?mode=ro", uri=True, timeout=20.0)
    mt = pd.read_sql_query(
        "SELECT tid, ticker, series, sport, tip_ts, night, title, strike, event_ticker "
        "FROM meta_ticker WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')",
        con,
    )
    mt["y_yes"] = mt["ticker"].map(res_map)
    mt = mt[mt["y_yes"].notna() & mt["tip_ts"].notna() & mt["night"].notna()].copy()
    mt["y_yes"] = mt["y_yes"].astype(int)
    mt["player"] = mt["title"].astype(str).str.split(":").str[0].str.strip()
    mt["pname"] = mt["player"].map(norm_name)
    mt["sport"] = mt["series"].map(lambda x: SERIES_MAP[x][0])
    mt["stat"] = mt["series"].map(lambda x: SERIES_MAP[x][1])
    mt["line"] = pd.to_numeric(mt["strike"], errors="coerce") - 0.5
    mt["date"] = mt["night"].astype(str).str[:10]
    mt = mt[~mt["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    mt = mt[mt["line"].notna()].copy()
    # pid map
    pids = []
    for r in mt.itertuples(index=False):
        if r.sport == "NBA":
            pids.append(nba_maps["name_to_pid"].get(r.pname, ""))
        else:
            pids.append(nhl_maps["name_to_pid"].get(r.pname, ""))
    mt["pid"] = pids
    # causal features for meta (one row per ticker; stat lines) with side placeholder
    feats_parts = []
    for sport, hist in [("NBA", nba_maps["hist"]), ("NHL", nhl_maps["hist"])]:
        sub = mt[mt["sport"] == sport].copy()
        if len(sub) == 0:
            continue
        sub["side_yes"] = 1
        sub = attach_causal_features(sub, hist, MIN_MINUTES[sport], date_col="date")
        feats_parts.append(sub)
    mt = pd.concat(feats_parts, ignore_index=True) if feats_parts else mt
    log(f"Shadow meta matched to results: {len(mt):,} tickers, {mt['date'].nunique()} nights, "
        f"pid_matched={(mt['pid']!='').mean():.1%}, active={(mt['active']).mean():.1%}")
    mt = mt[mt["active"]].copy()

    horizons = [60, 30]
    sim_rows = {h: [] for h in horizons}
    for date, grp in mt.groupby("date"):
        t_list = grp["tid"].astype(int).tolist()
        if not t_list:
            continue
        ph = ",".join("?" for _ in t_list)
        qdf = pd.read_sql_query(
            f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
            f"WHERE tid IN ({ph}) AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL "
            f"AND no_bid IS NOT NULL AND no_ask IS NOT NULL ORDER BY tid, ts",
            con, params=t_list,
        )
        if len(qdf) == 0:
            continue
        rmap = {int(r.tid): r for r in grp.itertuples(index=False)}
        for tid, qg in qdf.groupby("tid", sort=False):
            r = rmap.get(int(tid))
            if r is None:
                continue
            qg = qg[qg["ts"].astype(float) < float(r.tip_ts)]
            if len(qg) < 2:
                continue
            ts_arr = qg["ts"].to_numpy(dtype=np.float64)
            yb = qg["yes_bid"].to_numpy(dtype=np.float64)
            ya = qg["yes_ask"].to_numpy(dtype=np.float64)
            nb = qg["no_bid"].to_numpy(dtype=np.float64)
            na = qg["no_ask"].to_numpy(dtype=np.float64)
            for h in horizons:
                target = float(r.tip_ts) - h * 60.0
                idx_c = np.where((ts_arr >= target - 1800.0) & (ts_arr <= target + 300.0))[0]
                if len(idx_c) == 0:
                    continue
                i0 = idx_c[np.argmin(np.abs(ts_arr[idx_c] - target))]
                if i0 >= len(ts_arr) - 1:
                    continue
                fut_ya_min = float(np.nanmin(ya[i0 + 1:]))
                fut_na_min = float(np.nanmin(na[i0 + 1:]))
                ttt = (float(r.tip_ts) - ts_arr[i0]) / 60.0
                for side_yes, b0, a0, fmin, yval in [
                    (1, yb[i0], ya[i0], fut_ya_min, r.y_yes),
                    (0, nb[i0], na[i0], fut_na_min, 1 - r.y_yes),
                ]:
                    sp0 = a0 - b0
                    if b0 < 0.01 or a0 > 0.99 or sp0 < 0.0 or sp0 > SPREAD_MAX + 1e-9:
                        continue
                    sim_rows[h].append({
                        "date": r.date, "gid": str(r.event_ticker), "pname": r.pname, "pid": str(r.pid),
                        "sport": r.sport, "stat": r.stat, "line": float(r.line), "side_yes": int(side_yes),
                        "y": int(yval), "bid": float(b0), "ask": float(a0), "spread": float(sp0),
                        "fut_ask_min": float(fmin), "time_to_tip": float(ttt),
                        "prior_n": r.prior_n, "n30": r.n30, "prior_mean": r.prior_mean,
                        "prior_sd": r.prior_sd, "prior_min_mean": r.prior_min_mean,
                        "prior_min_sd": r.prior_min_sd, "vmin20": r.vmin20, "vmax20": r.vmax20,
                    })
    con.close()

    sim_out = {}
    formal_cells = []
    seed_i = 80000
    for h in horizons:
        hdf = pd.DataFrame(sim_rows[h])
        if len(hdf) == 0:
            sim_out[f"T-{h}m"] = {"n": 0}
            continue
        hdf["fair"] = np.clip((hdf["ask"] + hdf["bid"]) / 2.0, 0.005, 0.995)
        hdf["p_cal"] = np.nan
        hdf["price_source"] = "shadow_taker_ask"
        # flags per sport
        parts = []
        for sport, minmin in MIN_MINUTES.items():
            sub = hdf[hdf["sport"] == sport].copy()
            if len(sub) == 0:
                continue
            sub["thr"] = np.ceil(sub["line"].to_numpy(dtype=np.float64) - 1e-9)
            sy = sub["side_yes"].to_numpy() == 1
            thr = sub["thr"].to_numpy(dtype=np.float64)
            vmin = sub["vmin20"].to_numpy(dtype=np.float64)
            vmax = sub["vmax20"].to_numpy(dtype=np.float64)
            ever = np.where(sy, ~(vmin >= thr), ~(vmax < thr))
            sub["fnb20"] = (sub["prior_n"].to_numpy(dtype=np.float64) >= 10.0) & (~ever)
            sub["cushion_yes"] = (((sub["prior_mean"].to_numpy(dtype=np.float64) - sub["line"].to_numpy(dtype=np.float64))
                                   / np.maximum(sub["prior_sd"].to_numpy(dtype=np.float64), 0.5)) >= 1.2) & \
                                  (sub["prior_min_mean"].to_numpy(dtype=np.float64) >= minmin)
            sub["r4_yes_keep"] = sub["cushion_yes"]
            sub["active"] = (sub["prior_min_mean"].to_numpy(dtype=np.float64) >= minmin) & \
                            (sub["prior_n"].to_numpy(dtype=np.float64) >= 10.0)
            parts.append(sub)
        hdf = pd.concat(parts, ignore_index=True) if parts else hdf
        h_res = {"n_legs": int(len(hdf)), "n_days": int(hdf["date"].nunique()),
                 "date_min": str(hdf["date"].min()), "date_max": str(hdf["date"].max()),
                 "too_short_flag": int(hdf["date"].nunique()) < 14, "sports": {}}
        for sport in ["NBA", "NHL"]:
            sp = hdf[(hdf["sport"] == sport) & (hdf["active"])].copy()
            sp_res = {"n_legs_active": int(len(sp)), "arms": {}}
            if len(sp) == 0:
                h_res["sports"][sport] = sp_res
                continue
            out = build_matched_arms(sp, "ask")
            arm_defs = [("NO_ORIG", "no_"), ("YES_ALT_BOTH", "yes_both_"), ("NO_N1", "n1_"), ("NO_N2", "n2_")]
            for aname, pref in arm_defs:
                arm = arm_frame(out, pref)
                if len(arm) == 0:
                    sp_res["arms"][aname] = {"n_post": 0}
                    continue
                bid = arm["bid"].to_numpy(dtype=np.float64)
                ask = arm["ask"].to_numpy(dtype=np.float64)
                fam = arm["fut_ask_min"].to_numpy(dtype=np.float64)
                y = arm["y"].to_numpy(dtype=np.float64)
                gids = arm["gid"].to_numpy()
                dates = arm["date"].to_numpy()
                ttt = arm["time_to_tip"].to_numpy(dtype=np.float64) if "time_to_tip" in arm.columns else np.full(len(arm), h)
                spr = arm["spread"].to_numpy(dtype=np.float64) if "spread" in arm.columns else (ask - bid)
                arm_res = {"n_post": int(len(arm)), "styles": {}}
                sp_res["arms"][aname] = arm_res
                for style in ["passive_bid", "penny+1c"]:
                    p_post = bid if style == "passive_bid" else np.minimum(bid + 0.01, ask - 0.01)
                    okp = p_post >= 0.01
                    pp = p_post[okp]
                    yy = y[okp]
                    ff = fam[okp]
                    gg = gids[okp]
                    dd = dates[okp]
                    bb = bid[okp]
                    ss = spr[okp]
                    tt = ttt[okp]
                    filled = ff <= pp + 1e-9
                    n_post = int(okp.sum())
                    n_fill = int(filled.sum())
                    if n_post == 0:
                        continue
                    ey_all = float(yy.mean())
                    ey_fill = float(yy[filled].mean()) if n_fill else None
                    ey_unf = float(yy[~filled].mean()) if (~filled).any() else None
                    c_ex = pp + fee_maker_exact(pp)
                    c_cl = pp + fee_maker_ceil(pp)
                    roi_cl = cluster_boot_ratio(yy[filled], c_cl[filled], gg[filled], seed_i + 1) if n_fill else {"n": 0}
                    roi_cl_date = cluster_boot_ratio(yy[filled], c_cl[filled], dd[filled], seed_i + 4) if n_fill else {"n": 0}
                    roi_ex = cluster_boot_ratio(yy[filled], c_ex[filled], gg[filled], seed_i + 2) if n_fill else {"n": 0}
                    roi_naive = cluster_boot_ratio(yy, c_cl, gg, seed_i + 3)
                    # P(fill | bid, spread, time_to_tip)
                    fill_model = {"fit": False, "n_train": n_post}
                    if n_post >= 30 and len(np.unique(filled.astype(int))) == 2:
                        Xf = np.column_stack([bb, ss, tt])
                        muf = Xf.mean(axis=0); sdf = Xf.std(axis=0); sdf = np.where(sdf > 1e-9, sdf, 1.0)
                        clf = LogisticRegression(C=1.0, max_iter=100, solver="lbfgs").fit((Xf - muf) / sdf, filled.astype(int))
                        pred = clf.predict_proba((Xf - muf) / sdf)[:, 1]
                        fill_model = {"fit": True, "coef": [float(v) for v in clf.coef_[0]],
                                      "intercept": float(clf.intercept_[0]),
                                      "mean_pred_fill": float(pred.mean()),
                                      "features": ["bid", "spread", "time_to_tip"]}
                    arm_res["styles"][style] = {
                        "n_post": n_post, "n_fill": n_fill,
                        "fill_rate": float(n_fill / n_post) if n_post else None,
                        "ey_all": ey_all,
                        "ey_given_ask_crosses_bid_pretip": ey_fill,
                        "ey_unfilled": ey_unf,
                        "adv_gap_vs_all_pp": float((ey_fill - ey_all) * 100.0) if ey_fill is not None else None,
                        "adv_gap_vs_unfilled_pp": float((ey_fill - ey_unf) * 100.0) if (ey_fill is not None and ey_unf is not None) else None,
                        "naive_ceil_roi": roi_naive.get("roi"),
                        "fill_cond_exact_gid": roi_ex,
                        "fill_cond_ceil_gid": roi_cl,
                        "fill_cond_ceil_date": roi_cl_date,
                        "fill_model": fill_model,
                    }
                    if n_fill >= 20 and roi_cl.get("roi") is not None:
                        formal_cells.append({
                            "id": f"F3|SHADOW|{sport}|T-{h}m|{style}|{aname}|fill_cond_ceil|gid",
                            "family": "F3_SHADOW_MAKER", "fold": "F3", "sport": sport,
                            "direction": "higher_better", "metric": roi_cl.get("roi"),
                            "ci95": roi_cl.get("ci95"), "n": n_fill,
                            "p_raw": roi_cl.get("p_le0"),
                        })
                arm_res["n_post"] = int(sum(v.get("n_post", 0) for v in arm_res["styles"].values())) if arm_res["styles"] else 0
                seed_i += 20
            h_res["sports"][sport] = sp_res
        sim_out[f"T-{h}m"] = h_res
    return sim_out, formal_cells


# ---------------------------------------------------------------------------
# 8. Main evaluation
# ---------------------------------------------------------------------------
def main():
    box_et = parse_nba_box_et()
    nba_hist, gid_nn_to_pid, nba_name_to_pid = build_nba_history(box_et)
    nhl_hist, nhl_name_to_pid, nhl_box_map, pid_to_name = build_nhl_history()
    nba_maps = {"hist": nba_hist, "gid_nn": gid_nn_to_pid, "name_to_pid": nba_name_to_pid}
    nhl_maps = {"hist": nhl_hist, "name_to_pid": nhl_name_to_pid, "box_map": nhl_box_map}

    res_map, n_scalar, n_other = load_results_map()
    df_hist = {
        "NBA": load_hist_sport("NBA", nba_maps, MIN_MINUTES["NBA"]),
        "NHL": load_hist_sport("NHL", nhl_maps, MIN_MINUTES["NHL"]),
    }
    df_f3, f3_build_meta = build_f3_legs(box_et, nba_maps, nhl_maps, res_map)

    # Add calibration features
    for sp in ["NBA", "NHL"]:
        df_hist[sp] = add_cal_features(df_hist[sp])
    df_f3 = add_cal_features(df_f3)

    # gid overlap checks
    coverage = {
        "hist": {},
        "f3": {
            "n_files": f3_build_meta["n_files"],
            "n_dnp_dropped": f3_build_meta["n_dnp_dropped"],
            "n_bad_dates": f3_build_meta["n_bad_dates"],
            "n_legs_primary": int(len(df_f3)),
            "n_games": int(df_f3["gid"].nunique()),
            "n_dates_all_primary": int(df_f3["date"].nunique()),
            "date_min": str(df_f3["date"].min()) if len(df_f3) else None,
            "date_max": str(df_f3["date"].max()) if len(df_f3) else None,
            "by_sport": {},
            "n_scalar_dropped_results": int(n_scalar),
            "n_other_results": int(n_other),
        },
    }
    for sp in ["NBA", "NHL"]:
        s = df_f3[df_f3["sport"] == sp]
        coverage["f3"]["by_sport"][sp] = {
            "n_legs": int(len(s)),
            "n_dates": int(s["date"].nunique()),
            "n_games": int(s["gid"].nunique()),
            "date_min": str(s["date"].min()) if len(s) else None,
            "date_max": str(s["date"].max()) if len(s) else None,
            "n_active": int(s["active"].sum()),
            "n_boxes_covered": int(s["box_covered"].sum()),
            "n_pid_matched": int((s["pid"] != "").sum()),
        }
    for sp in ["NBA", "NHL"]:
        d = df_hist[sp]
        coverage["hist"][sp] = {
            "n_legs": int(len(d)),
            "n_active": int(d["active"].sum()),
            "n_games": int(d["gid"].nunique()),
            "n_dates": int(d["date"].nunique()),
            "seasons": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
            "pid_matched": float((d["pid"] != "").mean()),
            "gid_overlap": {},
        }
        for fname, fdef in FOLDS.items():
            if fname == "F3":
                continue
            tr_g = set(d[d["season"].isin(fdef["train"])]["gid"].unique())
            te_g = set(d[d["season"].isin(fdef["test"])]["gid"].unique())
            coverage["hist"][sp]["gid_overlap"][fname] = int(len(tr_g & te_g))

    results = {
        "study": "FBQ-409 CoS-065 t2702u active-scorer NO-to-YES alt-rung flip vs higher NO tail",
        "date": "2026-12-23",
        "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "historical_roi_claim": "NONE (translated_main_fair rows are probability-only; real-vig consensus_main reported as auxiliary only)",
            "f3_source": "real Kalshi asks from quote_time_log pregame snapshots with spread<=0.05, ET slate_date, scalar/void_scalar + DNP excluded, 11-28/29 excluded",
            "shadow_maker_sim": "shadow_quotes.db?mode=ro fill-conditional with min future ask <= posted bid / bid+1c, adverse selection reported",
            "calibrated_probability": "prior-fold logistic p_cal fitted only on prior seasons (F1: 2023-24, F2: 2023-24..2024-25, F3: 2023-24..2025-26)",
        },
        "definitions": {
            "active_rotation": "NBA prior_min_mean (last 30 played games) >= 24.0; NHL prior_TOI_mean (last 30) >= 15.0; prior_n >= 10",
            "YES_F_no_bust20": "exact 7cba1bb9f: prior_n >= 10 (unified causal history) and ever_busted_20 == 0 over last up-to-20 prior played stat values",
            "YES_R4_OVERDISP_CUSHION": "((prior_mean - line)/max(prior_sd,0.5)) >= 1.2 AND prior_min_mean >= 24 NBA / 15 NHL",
            "NO_ORIG": "NO leg in 80-94c (historical band uses fair; F3 uses real Kalshi ask)",
            "YES_ALT_BOTH": "lowered YES alt rung (threshold < NO_ORIG threshold; 80-96c) passing F_no_bust20 AND R4, closest lowered threshold then price to 0.90",
            "NO_N1": "higher NO rung at exact threshold N+1 (same player-game)",
            "NO_N2": "higher NO rung at exact threshold N+2 (same player-game)",
            "NEXT_NO": "sensitivity: next posted higher NO threshold above N",
            "bands": ">=80% and >=90% refer to leg price (fair for hist, real ask for F3)",
            "fees": "taker exact 0.07*p*(1-p), ceil ceil(0.07*p*(1-p)*100)/100; maker 0.0175*p*(1-p) exact/ceil",
        },
        "coverage": coverage,
        "calibration_models": {},
        "folds": {},
        "shadow_maker_sim": {},
    }
    formal_cells = []
    seed_i = 10000

    # Pre-fit calibration models per fold/sport/side
    cal_models = {}
    for fold_name, fdef in FOLDS.items():
        for sp in ["NBA", "NHL"]:
            tr_seasons = fdef["train"]
            if fold_name == "F3":
                train_df = df_hist[sp]
            else:
                train_df = df_hist[sp][df_hist[sp]["season"].isin(tr_seasons)]
            for side in [0, 1]:
                model, info = fit_pcal(train_df, sp, side)
                cal_models[(fold_name, sp, side)] = model
                results["calibration_models"][f"{fold_name}|{sp}|{'YES' if side == 1 else 'NO'}"] = info
    log("Fitted prior-season p_cal models: " + str(sum(v.get("fit", False) for v in results["calibration_models"].values())) + " / " + str(len(results["calibration_models"])))

    # Per fold/sport evaluation
    for fold_name, fdef in FOLDS.items():
        fold_out = {"train": fdef["train"], "test": fdef["test"], "sports": {}}
        for sp in ["NBA", "NHL"]:
            if fold_name == "F3":
                base = df_f3[df_f3["sport"] == sp].copy()
                price_col = "ask"
                is_f3 = True
            else:
                base = df_hist[sp][df_hist[sp]["season"].isin(fdef["test"])].copy()
                price_col = "fair"
                is_f3 = False
            # apply p_cal by side (preserve both sides)
            base["p_cal"] = np.nan
            for side in [0, 1]:
                base = apply_pcal(base, cal_models[(fold_name, sp, side)], sp, side)
            base["p_cal"] = base["p_cal"].fillna(base["b1_fair"]).clip(0.005, 0.995)
            test_active = base[base["active"]].copy()
            out = build_matched_arms(test_active, price_col)
            arm_names = ["NO_ORIG", "YES_ALT_BASE", "YES_ALT_F", "YES_ALT_R4", "YES_ALT_BOTH", "NO_N1", "NO_N2", "NEXT_NO"]
            pref_map = {
                "NO_ORIG": "no_", "YES_ALT_BASE": "yes_base_", "YES_ALT_F": "yes_f_",
                "YES_ALT_R4": "yes_r4_", "YES_ALT_BOTH": "yes_both_",
                "NO_N1": "n1_", "NO_N2": "n2_", "NEXT_NO": "next_",
            }
            arms_eval = {}
            arm_frames = {}
            for aname in arm_names:
                af = arm_frame(out, pref_map[aname])
                arm_frames[aname] = af
                seed_i += 30
                arms_eval[aname] = eval_arm(af, is_f3, seed_i, aname)
            # arm score vs B1 formal cells (primary arms)
            for aname in ["NO_ORIG", "YES_ALT_BOTH", "NO_N1", "NO_N2"]:
                ae = arms_eval[aname]
                if ae.get("n", 0) == 0:
                    continue
                for metric, key, cl in [
                    ("brier", "dBrier_gid", "gid"), ("brier", "dBrier_date", "date"),
                    ("log_loss", "dLogLoss_gid", "gid"), ("log_loss", "dLogLoss_date", "date"),
                ]:
                    blk = ae.get(key, {})
                    if blk.get("p") is not None:
                        formal_cells.append({
                            "id": f"F{fold_name[-1]}|{sp}|ARM|{aname}|score|{metric}|{cl}",
                            "family": "SCORE_VS_B1", "fold": fold_name, "sport": sp,
                            "direction": "higher_better", "metric": blk.get("mean"),
                            "ci95": blk.get("ci95"), "n": blk.get("n"), "p_raw": blk.get("p"),
                        })
            # paired comparisons
            comps = [
                ("YES_BOTH_vs_NO_ORIG", "yes_both_", "no_"),
                ("YES_BOTH_vs_NO_N1", "yes_both_", "n1_"),
                ("YES_BOTH_vs_NO_N2", "yes_both_", "n2_"),
                ("NO_N1_vs_NO_ORIG", "n1_", "no_"),
                ("NO_N2_vs_NO_ORIG", "n2_", "no_"),
            ]
            comps_eval = {}
            for cname, ap, bp in comps:
                seed_i += 40
                ce = paired_comparison(out, ap, bp, is_f3, seed_i)
                comps_eval[cname] = ce
                if ce.get("n", 0) == 0:
                    continue
                for key, cl in [("bust_gid", "gid"), ("bust_date", "date")]:
                    blk = ce.get(key, {})
                    if blk.get("p") is not None:
                        formal_cells.append({
                            "id": f"F{fold_name[-1]}|{sp}|PAIR|{cname}|bust|{cl}",
                            "family": "PAIR_BUST", "fold": fold_name, "sport": sp,
                            "direction": "lower_better", "metric": ce.get("bust_diff_pp"),
                            "ci95": blk.get("ci95"), "n": ce.get("n"), "p_raw": blk.get("p"),
                        })
                if cname == "YES_BOTH_vs_NO_ORIG":
                    for key, cl in [("bust_ge90_gid", "gid"), ("bust_ge90_date", "date")]:
                        blk = ce.get(key, {})
                        if blk.get("p") is not None:
                            formal_cells.append({
                                "id": f"F{fold_name[-1]}|{sp}|PAIR|{cname}|bust_ge90|{cl}",
                                "family": "PAIR_BUST_GE90", "fold": fold_name, "sport": sp,
                                "direction": "lower_better", "metric": ce.get("bust_diff_ge90_pp"),
                                "ci95": blk.get("ci95"), "n": ce.get("n_ge90"), "p_raw": blk.get("p"),
                            })
                if cname in ("YES_BOTH_vs_NO_ORIG", "YES_BOTH_vs_NO_N1", "YES_BOTH_vs_NO_N2"):
                    for mkey, label in [("brier_gid", "brier"), ("brier_date", "brier"),
                                        ("logloss_gid", "log_loss"), ("logloss_date", "log_loss")]:
                        blk = ce.get(mkey, {})
                        cl = "gid" if mkey.endswith("_gid") else "date"
                        if blk.get("p") is not None:
                            vkey = "brier_loss_diff" if label == "brier" else "logloss_loss_diff"
                            formal_cells.append({
                                "id": f"F{fold_name[-1]}|{sp}|PAIR|{cname}|{label}|{cl}",
                                "family": "PAIR_SCORE", "fold": fold_name, "sport": sp,
                                "direction": "lower_better", "metric": ce.get(vkey),
                                "ci95": blk.get("ci95"), "n": ce.get("n"), "p_raw": blk.get("p"),
                            })
                if is_f3 and cname == "YES_BOTH_vs_NO_ORIG":
                    for key, cl in [("roi_diff_gid", "gid"), ("roi_diff_date", "date")]:
                        blk = ce.get(key, {})
                        if blk.get("p") is not None:
                            formal_cells.append({
                                "id": f"F3|{sp}|TAKERPAIR|{cname}|roi_ceil|{cl}",
                                "family": "F3_TAKER_PAIR_ROI", "fold": fold_name, "sport": sp,
                                "direction": "higher_better", "metric": ce.get("roi_diff_pp"),
                                "ci95": blk.get("ci95"), "n": ce.get("n"), "p_raw": blk.get("p"),
                            })
            # F3 taker ROI cells for primary arms
            if is_f3:
                for aname in ["NO_ORIG", "YES_ALT_BOTH", "NO_N1", "NO_N2"]:
                    ae = arms_eval.get(aname, {})
                    for key, cl in [("roi_ceil_gid", "gid"), ("roi_ceil_date", "date")]:
                        blk = ae.get(key, {})
                        if blk.get("p_le0") is not None:
                            formal_cells.append({
                                "id": f"F3|{sp}|TAKER|{aname}|roi_ceil|{cl}",
                                "family": "F3_TAKER_ROI", "fold": fold_name, "sport": sp,
                                "direction": "higher_better", "metric": blk.get("roi"),
                                "ci95": blk.get("ci95"), "n": blk.get("n"), "p_raw": blk.get("p_le0"),
                            })
            fold_out["sports"][sp] = {
                "n_test_legs": int(len(base)),
                "n_active_legs": int(len(test_active)),
                "n_no_orig_keys": int(len(out)),
                "arms": arms_eval,
                "comparisons": comps_eval,
                "matched_presence": {
                    "no": int(out["no_p"].notna().sum()) if len(out) else 0,
                    "yes_both": int(out["yes_both_p"].notna().sum()) if len(out) and "yes_both_p" in out else 0,
                    "n1": int(out["n1_p"].notna().sum()) if len(out) and "n1_p" in out else 0,
                    "n2": int(out["n2_p"].notna().sum()) if len(out) and "n2_p" in out else 0,
                    "all3_n1": int((out["no_p"].notna() & out["yes_both_p"].notna() & out["n1_p"].notna()).sum()) if len(out) and "n1_p" in out else 0,
                    "all3_n2": int((out["no_p"].notna() & out["yes_both_p"].notna() & out["n2_p"].notna()).sum()) if len(out) and "n2_p" in out else 0,
                },
            }
        results["folds"][fold_name] = fold_out
        log(f"Evaluated fold {fold_name}: "
            f"NBA arms NO_ORIG n={fold_out['sports']['NBA']['arms']['NO_ORIG'].get('n',0)}, "
            f"YES_BOTH n={fold_out['sports']['NBA']['arms']['YES_ALT_BOTH'].get('n',0)}, "
            f"NO_N1 n={fold_out['sports']['NBA']['arms']['NO_N1'].get('n',0)}, "
            f"NO_N2 n={fold_out['sports']['NBA']['arms']['NO_N2'].get('n',0)}")

    # Shadow maker sim
    log("Running shadow_quotes.db fill-conditional maker sim...")
    shadow_res, shadow_cells = run_shadow_sim(nba_maps, nhl_maps, res_map)
    results["shadow_maker_sim"] = shadow_res
    formal_cells.extend(shadow_cells)

    # Multiplicity
    bh, holm = bh_holm([c.get("p_raw") for c in formal_cells])
    for i, c in enumerate(formal_cells):
        c["q_bh"] = bh[i]
        c["p_holm"] = holm[i]
    results["formal_tests"] = {
        "n_cells": len(formal_cells),
        "n_finite": int(sum(1 for c in formal_cells if c.get("p_raw") is not None)),
        "cells": formal_cells,
    }
    log(f"Multiplicity: {len(formal_cells)} cells, finite={sum(1 for c in formal_cells if c.get('p_raw') is not None)}")

    # ---------------- Verdict computation ----------------
    cells_by_id = {c["id"]: c for c in formal_cells}

    def cell_sig_neg(cid):
        c = cells_by_id.get(cid)
        if not c or c.get("q_bh") is None:
            return False
        ci = c.get("ci95") or [None, None]
        return ci[1] is not None and ci[1] < 0 and c["q_bh"] <= 0.05

    def cell_sig_pos(cid):
        c = cells_by_id.get(cid)
        if not c or c.get("q_bh") is None:
            return False
        ci = c.get("ci95") or [None, None]
        return ci[0] is not None and ci[0] > 0 and c["q_bh"] <= 0.05

    # Gate checks across F1 & F2 (NBA primary; NHL noted separately)
    def fold_pair_bust_ok(sp, comp):
        return all(cell_sig_neg(f"{fold}|{sp}|PAIR|{comp}|bust|gid") or cell_sig_neg(f"{fold}|{sp}|PAIR|{comp}|bust|date")
                   for fold in ["F1", "F2"])

    def fold_pair_bust_both_clusters_ok(sp, comp):
        return all(cell_sig_neg(f"{fold}|{sp}|PAIR|{comp}|bust|gid") and cell_sig_neg(f"{fold}|{sp}|PAIR|{comp}|bust|date")
                   for fold in ["F1", "F2"])

    def fold_pair_score_ok(sp, comp, metric):
        return all(cell_sig_neg(f"{fold}|{sp}|PAIR|{comp}|{metric}|gid") or cell_sig_neg(f"{fold}|{sp}|PAIR|{comp}|{metric}|date")
                   for fold in ["F1", "F2"])

    def fold_arm_b1_score_ok(sp, arm, metric):
        return all(cell_sig_pos(f"{fold}|{sp}|ARM|{arm}|score|{metric}|gid") or cell_sig_pos(f"{fold}|{sp}|ARM|{arm}|score|{metric}|date")
                   for fold in ["F1", "F2"])

    def f3_roi_ok(sp):
        taker = any(cell_sig_pos(f"F3|{sp}|TAKER|YES_ALT_BOTH|roi_ceil|{cl}")
                    for cl in ["gid", "date"])
        maker = any(cell_sig_pos(f"F3|SHADOW|{sp}|T-{h}m|{style}|YES_ALT_BOTH|fill_cond_ceil|gid")
                    for h in [60, 30] for style in ["passive_bid", "penny+1c"])
        return taker, maker

    gate = {}
    for sp in ["NBA", "NHL"]:
        g = {
            "bust_vs_NO_ORIG_F1F2": fold_pair_bust_both_clusters_ok(sp, "YES_BOTH_vs_NO_ORIG"),
            "bust_vs_NO_N1_F1F2": fold_pair_bust_both_clusters_ok(sp, "YES_BOTH_vs_NO_N1"),
            "bust_vs_NO_N2_F1F2": fold_pair_bust_both_clusters_ok(sp, "YES_BOTH_vs_NO_N2"),
            "bust_ge90_vs_NO_ORIG_F1F2": all(cell_sig_neg(f"{fold}|{sp}|PAIR|YES_BOTH_vs_NO_ORIG|bust_ge90|gid") or
                                              cell_sig_neg(f"{fold}|{sp}|PAIR|YES_BOTH_vs_NO_ORIG|bust_ge90|date") for fold in ["F1", "F2"]),
            "pair_brier_vs_NO_ORIG_F1F2": fold_pair_score_ok(sp, "YES_BOTH_vs_NO_ORIG", "brier"),
            "pair_logloss_vs_NO_ORIG_F1F2": fold_pair_score_ok(sp, "YES_BOTH_vs_NO_ORIG", "log_loss"),
            "pair_brier_vs_NO_N1_F1F2": fold_pair_score_ok(sp, "YES_BOTH_vs_NO_N1", "brier"),
            "pair_brier_vs_NO_N2_F1F2": fold_pair_score_ok(sp, "YES_BOTH_vs_NO_N2", "brier"),
            "pair_logloss_vs_NO_N1_F1F2": fold_pair_score_ok(sp, "YES_BOTH_vs_NO_N1", "log_loss"),
            "pair_logloss_vs_NO_N2_F1F2": fold_pair_score_ok(sp, "YES_BOTH_vs_NO_N2", "log_loss"),
            "b1_brier_F1F2": fold_arm_b1_score_ok(sp, "YES_ALT_BOTH", "brier"),
            "b1_logloss_F1F2": fold_arm_b1_score_ok(sp, "YES_ALT_BOTH", "log_loss"),
        }
        taker, maker = f3_roi_ok(sp)
        g["f3_sport_taker_roi_positive"] = taker
        g["f3_sport_maker_roi_positive"] = maker
        gate[sp] = g

    # overall F3 coverage gate (15+ dates, 23k+ leg-sides? report actual)
    f3_days = coverage["f3"]["n_dates_all_primary"]
    f3_cov_ok = f3_days >= 15
    nba_g = gate["NBA"]
    nhl_g = gate["NHL"]
    # Primary gate uses NBA (NHL historical arm sample is sparse; both reported)
    edge_hist = (nba_g["bust_vs_NO_ORIG_F1F2"] and nba_g["bust_vs_NO_N1_F1F2"] and nba_g["bust_vs_NO_N2_F1F2"]
                 and nba_g["pair_brier_vs_NO_ORIG_F1F2"] and nba_g["pair_logloss_vs_NO_ORIG_F1F2"]
                 and nba_g["pair_brier_vs_NO_N1_F1F2"] and nba_g["pair_logloss_vs_NO_N1_F1F2"]
                 and nba_g["pair_brier_vs_NO_N2_F1F2"] and nba_g["pair_logloss_vs_NO_N2_F1F2"])
    edge_f3_roi = nba_g["f3_sport_taker_roi_positive"] or nba_g["f3_sport_maker_roi_positive"]
    is_edge = bool(f3_cov_ok and edge_hist and edge_f3_roi)
    deployable_hist = (nba_g["bust_vs_NO_ORIG_F1F2"] and nba_g["bust_ge90_vs_NO_ORIG_F1F2"]
                       and nba_g["b1_brier_F1F2"] and nba_g["b1_logloss_F1F2"])
    is_deployable_fix = bool(deployable_hist and not is_edge)
    verdict = "EDGE" if is_edge else ("DEPLOYABLE FIX" if is_deployable_fix else "NO EDGE")
    results["verdict"] = {
        "verdict": verdict,
        "EDGE": is_edge,
        "DEPLOYABLE_FIX": is_deployable_fix,
        "f3_coverage_gate": f3_cov_ok,
        "gate_by_sport": gate,
        "primary_gate_sport": "NBA (NHL historical arm sample is negligible; NHL F3 reported separately)",
    }
    log(f"Verdict: {verdict} (EDGE={is_edge}, DEPLOYABLE_FIX={is_deployable_fix}, F3 dates={f3_days})")

    results["verdict"]["formal_cells_significant"] = [
        {"id": c["id"], "n": c.get("n"), "metric": c.get("metric"), "q_bh": c.get("q_bh"),
         "p_holm": c.get("p_holm"), "ci95": c.get("ci95")}
        for c in formal_cells if c.get("q_bh") is not None and c["q_bh"] <= 0.05
    ]

    with open(JSON_PATH, "w") as fh:
        json.dump(results, fh, indent=2)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.1f} KB)")

    # Print concise summary
    print("\n=== FBQ-409 VERDICT:", verdict, "===")
    for fold in ["F1", "F2", "F3"]:
        for sp in ["NBA", "NHL"]:
            spd = results["folds"][fold]["sports"][sp]
            print(f"{fold}|{sp}: presence={spd['matched_presence']}")
            for aname in ["NO_ORIG", "YES_ALT_BOTH", "NO_N1", "NO_N2"]:
                a = spd["arms"][aname]
                if a.get("n", 0) == 0:
                    print(f"   {aname}: n=0")
                    continue
                extra = ""
                if fold == "F3":
                    rc = a.get("roi_ceil_gid", {})
                    extra = f" ROI_ceil={rc.get('roi')} CI={rc.get('ci95')} p={rc.get('p_le0')}"
                print(f"   {aname}: n={a['n']} hit={a['realized_hit']:.4f} bust={a['bust_rate']:.4f} "
                      f"mean_ask={a.get('mean_ask')} p_cal={a['mean_p_cal']:.4f} "
                      f"dBrier_vs_B1={a['dBrier_vs_B1']:+.4f} dLL={a['dLogLoss_vs_B1']:+.4f}{extra}")
            for cname, ce in spd["comparisons"].items():
                if ce.get("n", 0):
                    print(f"   PAIR {cname}: n={ce['n']} bust_diff={ce['bust_diff_pp']:+.2f}pp "
                          f"gidCI={ce['bust_gid'].get('ci95')} p={ce['bust_gid'].get('p')} "
                          f"brier_diff={ce.get('brier_loss_diff')} gidCI={ce.get('brier_gid',{}).get('ci95')} "
                          f"ll_diff={ce.get('logloss_loss_diff')} gidCI={ce.get('logloss_gid',{}).get('ci95')}")


if __name__ == "__main__":
    main()
