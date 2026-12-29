#!/usr/bin/env python3
"""FBQ-416 / CoS-065 Tier-0 (t2715u): Main-Line 50/50 Conviction -> Lowered YES
Alt-Rung Translation (R0 main 50/50 vs R-1 / R-2 lowered YES alt rungs).

Research only. Read-only derived parquet/pkl/json + read-only SQLite ONLY on
research/line_movement/shadow_logger/shadow_quotes.db via ?mode=ro.
No writes outside research/freebuff_runs/. No bets/APIs/secrets/live processes.

Guardrails (CoS-064):
  1. No synthetic-ask ROI claims from translated_main_fair rows. Historical
     F1/F2 is probability/bust/Brier-only; real-ask ROI is F3 real Kalshi.
     NFL historical low alt rungs are real-vig multi-book (reported real-ask).
  2. ET slate_date joins + full multi-date Dec-2026 F3 (quote_time_log +
     results.jsonl; 15+ dates / 23k+ legs panel; Nov 28-29 excluded; scalar/void
     and DNP excluded).
  3. shadow_quotes.db fill-conditional maker adverse-selection simulation.
  4. Prior-season calibrated p_cal only; exact ceil fees; game- AND date-clustered
     95% CIs (B>=1000); BH q and Holm p across the formal test family.
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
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
NBA_BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
NHL_PATH = os.path.join(RUN, "fs_nhl_dataset.parquet")
NFL_PATH = os.path.join(RUN, "fs_nfl_dataset.parquet")
NFL_CON_PATH = os.path.join(RUN, "fs_nfl_contracts_features.parquet")
NHL_CON_PATH = os.path.join(RUN, "fs_nhl_contracts_features.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
NBA_BOX_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
NBA_PF_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
NHL_NAMES_PATH = os.path.join(ROOT, "data", "raw", "nhl_names.json")
OUT_STEM = "fbq416_cos065_t2715u_mainline_to_alt_rung_translation"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")

SEED = 4162026
B_BOOT = 1000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "points"),
}
STATS_NBA = ("pts", "reb", "ast", "tpm")
STATS_NHL = ("points", "sog")
STATS_NFL = ("rec_yds", "rush_yds")
MIN_MIN = {"NBA": 24.0, "NHL": 15.0, "NFL": 0.40}
MIN_PRIOR = {"NBA": 10.0, "NHL": 10.0, "NFL": 8.0}
T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_name(s) -> str:
    import re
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


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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
    v = np.asarray(values, dtype=np.float64)
    c = np.asarray(clusters, dtype=object)
    ok = np.isfinite(v)
    v = v[ok]
    c = c[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    inv, C = _cluster_codes(c)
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
    y = np.asarray(y, dtype=np.float64)
    c = np.asarray(cost, dtype=np.float64)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(y) & np.isfinite(c)
    y, c, cl = y[ok], c[ok], cl[ok]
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


def cluster_boot_diff2(a, ca, b, cb, seed, Bn=B_BOOT, direction="gt0"):
    """Cluster bootstrap for mean(a)-mean(b) with independent cluster resampling."""
    a = np.asarray(a, dtype=np.float64); b = np.asarray(b, dtype=np.float64)
    ca = np.asarray(ca, dtype=object); cb = np.asarray(cb, dtype=object)
    oka = np.isfinite(a); okb = np.isfinite(b)
    a, ca, b, cb = a[oka], ca[oka], b[okb], cb[okb]
    if len(a) == 0 or len(b) == 0:
        return {"n_a": int(len(a)), "n_b": int(len(b)), "mean": None, "ci95": [None, None], "p": None}
    inva, Ca = _cluster_codes(ca); invb, Cb = _cluster_codes(cb)
    sa = np.bincount(inva, weights=a, minlength=Ca); na = np.bincount(inva, minlength=Ca).astype(float)
    sb = np.bincount(invb, weights=b, minlength=Cb); nb = np.bincount(invb, minlength=Cb).astype(float)
    mean = float(a.mean() - b.mean())
    if Ca < 2 or Cb < 2:
        return {"n_a": int(len(a)), "n_b": int(len(b)), "mean": mean, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    ia = rng.integers(0, Ca, size=(Bn, Ca)); ib = rng.integers(0, Cb, size=(Bn, Cb))
    da = sa[ia].sum(axis=1) / na[ia].sum(axis=1)
    db = sb[ib].sum(axis=1) / nb[ib].sum(axis=1)
    draws = da - db
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    else:
        p = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
        p = float(min(1.0, 2.0 * min(p, 1.0 - p + 1.0 / (Bn + 1))))
    return {"n_a": int(len(a)), "n_b": int(len(b)), "mean": mean, "ci95": [float(lo), float(hi)], "p": p}


# ---------------------------------------------------------------------------
# Causal histories and features
# ---------------------------------------------------------------------------
def build_hist(played: pd.DataFrame):
    """played: pid,date,gid,stat,v,minval. Returns dict keyed (pid,stat)."""
    played = played.copy()
    played["pid"] = played["pid"].astype(str)
    played["stat"] = played["stat"].astype(str)
    played["date"] = played["date"].astype(str).str[:10]
    played = played.dropna(subset=["v"]).sort_values(["pid", "stat", "date", "gid"]).reset_index(drop=True)
    played["_ord"] = pd.to_datetime(played["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
    hist = {}
    for (pid, stat), g in played.groupby(["pid", "stat"], sort=False):
        v = g["v"].to_numpy(dtype=np.float64)
        mn = g["minval"].to_numpy(dtype=np.float64)
        h = {
            "ords": g["_ord"].to_numpy(dtype=np.int32),
            "cum": np.concatenate(([0.0], np.cumsum(v))),
            "csq": np.concatenate(([0.0], np.cumsum(v * v))),
            "mcum": np.concatenate(([0.0], np.cumsum(mn))),
            "rmin": pd.Series(v).rolling(20, min_periods=1).min().to_numpy(),
            "rmax": pd.Series(v).rolling(20, min_periods=1).max().to_numpy(),
        }
        hist[(str(pid), str(stat))] = h
    return hist


def attach_features(df: pd.DataFrame, hist: dict, date_col="date", stat_col="stat"):
    df = df.copy()
    n = len(df)
    if n == 0:
        for c in ["prior_n", "n30", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "vmin20", "vmax20"]:
            df[c] = np.nan
        return df
    pids = df["pid"].astype(str).to_numpy()
    dates = df[date_col].astype(str).str[:10].to_numpy()
    stats = df[stat_col].astype(str).to_numpy()
    keys = list(dict.fromkeys(zip(pids, dates, stats)))
    cache = {}
    for pid, dstr, st in keys:
        h = hist.get((str(pid), str(st)))
        empty = (0.0, 0.0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan)
        if h is None:
            cache[(pid, dstr, st)] = empty
            continue
        try:
            dord = datetime.fromisoformat(dstr).toordinal()
        except Exception:
            cache[(pid, dstr, st)] = empty
            continue
        ords = h["ords"]
        idx = int(np.searchsorted(ords, dord, side="left"))
        if idx == 0:
            cache[(pid, dstr, st)] = empty
            continue
        start = max(0, idx - 30)
        cnt = idx - start
        s1 = h["cum"][idx] - h["cum"][start]
        s2 = h["csq"][idx] - h["csq"][start]
        mean = s1 / cnt
        var = max((s2 - s1 * s1 / cnt) / (cnt - 1), 0.0) if cnt > 1 else 0.0
        sd = math.sqrt(var)
        s1m = h["mcum"][idx] - h["mcum"][start]
        mm = s1m / cnt
        # sd of min mean rough: use window on min values if possible
        mvals = []
        mmean_sd = np.nan
        vmin = float(h["rmin"][idx - 1])
        vmax = float(h["rmax"][idx - 1])
        cache[(pid, dstr, st)] = (float(idx), float(cnt), float(mean), float(sd), float(mm), mmean_sd, vmin, vmax)
    arr = [cache[(p, d, s)] for p, d, s in zip(pids, dates, stats)]
    names = ["prior_n", "n30", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "vmin20", "vmax20"]
    for j, nm in enumerate(names):
        df[nm] = [a[j] for a in arr]
    return df


def add_arm_flags(df: pd.DataFrame, line_col: str, sport: str, prefix: str):
    df = df.copy()
    line = pd.to_numeric(df[line_col], errors="coerce").to_numpy(dtype=np.float64)
    sd = np.maximum(pd.to_numeric(df["prior_sd"], errors="coerce").to_numpy(dtype=np.float64), 0.5)
    mean = pd.to_numeric(df["prior_mean"], errors="coerce").to_numpy(dtype=np.float64)
    z = (mean - line) / sd
    thr = np.ceil(line - 1e-9)
    vmin = pd.to_numeric(df["vmin20"], errors="coerce").to_numpy(dtype=np.float64)
    pn = pd.to_numeric(df["prior_n"], errors="coerce").to_numpy(dtype=np.float64)
    pmm = pd.to_numeric(df["prior_min_mean"], errors="coerce").to_numpy(dtype=np.float64)
    df[prefix + "line"] = line
    df[prefix + "z"] = z
    df[prefix + "thr"] = thr
    df[prefix + "fnb20"] = (pn >= MIN_PRIOR[sport]) & np.isfinite(vmin) & (vmin >= thr)
    df[prefix + "cushion"] = (z >= 1.2) & (pmm >= MIN_MIN[sport])
    df[prefix + "r4"] = df[prefix + "cushion"]
    df[prefix + "active"] = (pn >= MIN_PRIOR[sport]) & np.isfinite(pmm) & (pmm >= MIN_MIN[sport])
    return df


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------
FEATURES = {
    "NBA": ["logit_b1", "z_signed", "prior_sd_c", "prior_n_s", "line", "is_pts", "is_reb", "is_ast"],
    "NFL": ["logit_b1", "z_signed", "prior_sd_c", "prior_n_s", "line", "is_pts"],
    "NHL": ["logit_b1", "z_signed", "prior_sd_c", "prior_n_s", "line", "is_sog"],
}


def add_cal_features(d: pd.DataFrame, sport: str):
    d = d.copy()
    b1 = np.clip(pd.to_numeric(d["b1"], errors="coerce").to_numpy(dtype=np.float64), 0.005, 0.995)
    d["b1_c"] = b1
    d["logit_b1"] = logit(b1)
    d["z_signed"] = pd.to_numeric(d["z_signed"], errors="coerce").fillna(0.0)
    d["prior_sd_c"] = np.clip(pd.to_numeric(d["prior_sd"], errors="coerce").fillna(1.0), 0.1, 20.0)
    d["prior_n_s"] = pd.to_numeric(d["prior_n"], errors="coerce").fillna(0.0) / 100.0
    st = d["stat"].astype(str)
    for s in STATS_NBA + STATS_NHL:
        d[f"is_{s}"] = (st == s).astype(float)
    d["is_pts"] = d["is_pts"] if "is_pts" in d.columns else 0.0
    if sport == "NFL":
        d["is_pts"] = (st == "rec_yds").astype(float)
    return d


def fit_pcal(train_df, sport):
    feats = FEATURES[sport]
    tr = train_df.copy()
    X = tr[feats].to_numpy(dtype=np.float64)
    y = tr["y"].to_numpy(dtype=int)
    ok = np.isfinite(X).all(axis=1) & np.isin(y, [0, 1])
    X, y = X[ok], y[ok]
    info = {"n_train": int(len(y)), "fit": False, "sport": sport}
    if len(y) < 200 or len(np.unique(y)) < 2:
        return None, info
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd
    clf = LogisticRegression(C=1.0, max_iter=200, solver="lbfgs").fit(Xs, y)
    info.update({"fit": True, "n_train": int(len(y)), "train_hit": float(y.mean()),
                 "coef": [float(v) for v in clf.coef_[0]], "intercept": float(clf.intercept_[0])})
    return {"mu": mu, "sd": sd, "coef": clf.coef_[0].copy(), "intercept": float(clf.intercept_[0]), "feats": feats}, info


def apply_pcal(df, model, sport):
    df = df.copy()
    if model is None:
        df["p_cal"] = df["b1"].to_numpy(dtype=np.float64)
        return df
    X = df[model["feats"]].to_numpy(dtype=np.float64)
    Xs = (X - model["mu"]) / model["sd"]
    df["p_cal"] = np.clip(sigmoid(Xs @ model["coef"] + model["intercept"]), 0.005, 0.995)
    return df


# ---------------------------------------------------------------------------
# Historical NBA (fs_nba_base: real-vig main + translated alt rungs)
# ---------------------------------------------------------------------------
def load_nba_base_played():
    cols = ["season", "date_et", "gid", "pid", "stat", "line", "actual", "min"]
    b = pd.read_parquet(NBA_BASE_PATH, columns=cols)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    p = b.dropna(subset=["actual"]).drop_duplicates(["gid", "pid", "stat"]).copy()
    p = p.rename(columns={"actual": "v", "min": "minval"})
    p["minval"] = pd.to_numeric(p["minval"], errors="coerce")
    p["v"] = pd.to_numeric(p["v"], errors="coerce")
    return p[["gid", "pid", "date", "stat", "v", "minval"]]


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
                        "player": str(ath.get("displayName", "") or ""),
                        "name_norm": norm_name(ath.get("displayName", "")),
                        "team": team, "dnp": dnp, "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                    })
    box = pd.DataFrame(rows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log(f"Parsed nba_box ET: {len(box):,} player-games, {box['gid'].nunique()} games, {box['date'].min()}..{box['date'].max()}")
    return box


def build_nba_history(box_et):
    pf = pickle.load(open(NBA_PF_PATH, "rb"))[["gid", "pid", "date", "dnp", "min", "pts", "reb", "ast", "tpm"]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)
    played_parts = [pf[pf["dnp"] == 0][["gid", "pid", "date", "min", "pts", "reb", "ast", "tpm"]]]
    bx = box_et[box_et["dnp"] == 0][["gid", "pid", "date", "min", "pts", "reb", "ast", "tpm"]].copy()
    played_parts.append(bx)
    allp = pd.concat(played_parts, ignore_index=True).drop_duplicates(["gid", "pid", "date"])
    rows = []
    for st in ["pts", "reb", "ast", "tpm"]:
        t = allp[["gid", "pid", "date", st, "min"]].rename(columns={st: "v", "min": "minval"})
        t["stat"] = st
        rows.append(t)
    played = pd.concat(rows, ignore_index=True)
    hist = build_hist(played)
    log(f"Built NBA history: {len(hist):,} pid-stat series, {len(played):,} played rows")
    return hist


def build_nba_panel(hist):
    cols = ["season", "date_et", "gid", "pid", "player", "stat", "line", "actual", "over",
            "po", "pu", "nv_over", "mean_stat", "sd_stat", "n_prior", "min_mean",
            "dvp_stat", "pace_game", "blowout_rate_prior", "rest_days", "b2b", "opp_b2b"]
    for k in range(1, 7):
        cols += [f"alt_line_yes_{k}", f"hit_yes_{k}", f"p_implied_yes_{k}"]
    b = pd.read_parquet(NBA_BASE_PATH, columns=cols)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b = b[~b["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    b["season"] = b["season"].astype(str)
    b = attach_features(b, hist, date_col="date", stat_col="stat")
    # main arm
    b["r0_fair"] = pd.to_numeric(b["nv_over"], errors="coerce")
    b["r0_ask"] = pd.to_numeric(b["po"], errors="coerce")
    b["r0_line"] = pd.to_numeric(b["line"], errors="coerce")
    b["r0_y"] = pd.to_numeric(b["over"], errors="coerce")
    b["r0_src"] = "real_vig_main"
    # alt rungs selected by price band from k=1..6
    cand = {}
    for k in range(1, 7):
        cand[k] = {
            "fair": pd.to_numeric(b[f"p_implied_yes_{k}"], errors="coerce").to_numpy(),
            "line": pd.to_numeric(b[f"alt_line_yes_{k}"], errors="coerce").to_numpy(),
            "y": pd.to_numeric(b[f"hit_yes_{k}"], errors="coerce").to_numpy(),
            "k": k,
        }
    fair0 = b["r0_fair"].to_numpy()
    line0 = b["r0_line"].to_numpy()
    n = len(b)
    for arm, (lo, hi, tgt) in [("r1", (0.72, 0.86, 0.80)), ("r2", (0.84, 0.96, 0.90))]:
        best_d = np.full(n, np.inf)
        best_fair = np.full(n, np.nan)
        best_line = np.full(n, np.nan)
        best_y = np.full(n, np.nan)
        for k in range(1, 7):
            f = cand[k]["fair"]
            ln = cand[k]["line"]
            yy = cand[k]["y"]
            ok = np.isfinite(f) & np.isfinite(ln) & np.isfinite(yy) & (f >= lo) & (f <= hi) & (f > fair0) & (ln < line0)
            d = np.abs(f - tgt)
            upd = ok & (d < best_d)
            best_d[upd] = d[upd]
            best_fair[upd] = f[upd]
            best_line[upd] = ln[upd]
            best_y[upd] = yy[upd]
        b[arm + "_fair"] = best_fair
        b[arm + "_ask"] = best_fair  # synthetic translated fair (ROI banned)
        b[arm + "_line"] = best_line
        b[arm + "_y"] = best_y
        b[arm + "_src"] = "translated_fair_synthetic_ask"
    for arm in ["r0", "r1", "r2"]:
        b = add_arm_flags(b, arm + "_line", "NBA", arm + "_")
    b["phys"] = pd.to_numeric(b["dvp_stat"], errors="coerce")
    b["phys_std"] = (b["phys"] - b["phys"].mean()) / max(b["phys"].std(), 1e-9)
    log(f"NBA historical panel: n={len(b):,}, seasons={b['season'].value_counts().sort_index().to_dict()}, "
        f"r1 avail={b['r1_fair'].notna().mean():.2%}, r2 avail={b['r2_fair'].notna().mean():.2%}")
    return b


# ---------------------------------------------------------------------------
# Historical NFL (fs_nfl_contracts_features: real-vig main + real-vig low alts)
# ---------------------------------------------------------------------------
def load_nfl_history():
    d = pd.read_parquet(NFL_PATH, columns=["gid", "pid", "date", "receiving_yards", "rushing_yards",
                                           "receptions", "snap_pct", "offense_snaps"])
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    rows = []
    for st, col in [("rec_yds", "receiving_yards"), ("rush_yds", "rushing_yards")]:
        t = d[["gid", "pid", "date", col, "snap_pct"]].rename(columns={col: "v", "snap_pct": "minval"})
        t["stat"] = st
        rows.append(t)
    played = pd.concat(rows, ignore_index=True).drop_duplicates(["gid", "pid", "stat"]).dropna(subset=["v"])
    hist = build_hist(played)
    log(f"Built NFL history: {len(hist):,} pid-stat series, {len(played):,} played rows")
    return hist


def build_nfl_panel(hist):
    cols = ["event_id", "market", "player", "line", "gid", "pid", "date", "actual", "y", "books",
            "market_p", "over_decimal", "under_decimal", "modal", "season", "alt_dir", "modal_line",
            "snap_pct", "target_share", "air_yards_share", "wopr", "targets_ewm5", "carries_ewm5",
            "receiving_yards_ewm5", "rushing_yards_ewm5", "team_implied_total", "team_spread",
            "wind_mph", "offense_snaps"]
    d = pd.read_parquet(NFL_CON_PATH, columns=cols)
    d = d[d["market"].isin(["player_reception_yds", "player_rush_yds"])].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d = d[~d["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d = d[pd.to_numeric(d["books"], errors="coerce") >= 2].copy()
    d["stat"] = np.where(d["market"] == "player_reception_yds", "rec_yds", "rush_yds")
    d["season"] = d["season"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["ask_imp"] = np.where(pd.to_numeric(d["over_decimal"], errors="coerce") > 0,
                            1.0 / pd.to_numeric(d["over_decimal"], errors="coerce"), np.nan)
    d["fair"] = pd.to_numeric(d["market_p"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    d = d.dropna(subset=["fair", "line", "y"])
    d = d[~d["alt_dir"].astype(str).isin(["high"])].copy()
    main = d[d["alt_dir"] == "main"].sort_values("fair").drop_duplicates(["gid", "pid", "market"], keep="first")
    lows = d[d["alt_dir"] == "low"].sort_values(["gid", "pid", "market", "line"])
    main = main.copy()
    main = attach_features(main, hist, date_col="date", stat_col="stat")
    main["r0_fair"] = main["fair"]
    main["r0_ask"] = main["ask_imp"]
    main["r0_line"] = main["line"]
    main["r0_y"] = main["y"]
    main["r0_src"] = "real_vig_book_contract_main"
    # alt low rungs
    grouped = {k: g for k, g in lows.groupby(["gid", "pid", "market"])}
    n = len(main)
    for arm, (lo, hi, tgt) in [("r1", (0.72, 0.86, 0.80)), ("r2", (0.84, 0.96, 0.90))]:
        fair = np.full(n, np.nan); ask = np.full(n, np.nan); line = np.full(n, np.nan); yy = np.full(n, np.nan)
        for i, r in enumerate(main.itertuples(index=False)):
            g = grouped.get((r.gid, r.pid, r.market))
            if g is None:
                continue
            g = g[(g["line"] < r.line) & (g["fair"] >= lo) & (g["fair"] <= hi) & (g["fair"] > r.fair)]
            if len(g) == 0:
                continue
            idx = (g["fair"] - tgt).abs().idxmin()
            row = g.loc[idx]
            fair[i] = row["fair"]; ask[i] = row["ask_imp"]; line[i] = row["line"]; yy[i] = row["y"]
        main[arm + "_fair"] = fair
        main[arm + "_ask"] = ask
        main[arm + "_line"] = line
        main[arm + "_y"] = yy
        main[arm + "_src"] = "real_vig_book_contract_low_alt"
    for arm in ["r0", "r1", "r2"]:
        main = add_arm_flags(main, arm + "_line", "NFL", arm + "_")
    # physicality/usage feature: wopr for rec, carries_ewm5 for rush (z within market)
    phys = np.where(main["stat"] == "rec_yds", pd.to_numeric(main["wopr"], errors="coerce"),
                    pd.to_numeric(main["carries_ewm5"], errors="coerce"))
    phys = pd.Series(phys, index=main.index)
    main["phys_raw"] = phys
    for mk in main["stat"].unique():
        m = main["stat"] == mk
        s = phys[m]
        main.loc[m, "phys_std"] = (s - s.mean()) / max(s.std(), 1e-9)
    log(f"NFL historical panel: n={len(main):,}, seasons={main['season'].value_counts().sort_index().to_dict()}, "
        f"r1 avail={main['r1_fair'].notna().mean():.2%}, r2 avail={main['r2_fair'].notna().mean():.2%}")
    return main


# ---------------------------------------------------------------------------
# Historical NHL main-line panel (calibration only; no alt rungs historical)
# ---------------------------------------------------------------------------
def load_nhl_history():
    names = json.load(open(NHL_NAMES_PATH))
    pid_to_name = {str(k): str(v) for k, v in names.items()}
    n = pd.read_parquet(NHL_PATH, columns=["gid", "pid", "name", "date", "cur_toi", "y_points", "y_sog",
                                           "opp_team_sog_a10"])
    n["pid"] = n["pid"].astype(str)
    n["date"] = pd.to_datetime(n["date"]).dt.strftime("%Y-%m-%d")
    for pid, nm in zip(n["pid"], n["name"].astype(str)):
        if nm.strip() and pid not in pid_to_name:
            pid_to_name[pid] = nm.strip()
    name_to_pid = {}
    for pid, nm in pid_to_name.items():
        name_to_pid.setdefault(norm_name(nm), pid)
    for pid, nm in zip(n["pid"], n["name"].astype(str)):
        if nm.strip():
            name_to_pid.setdefault(norm_name(nm), pid)
    played_rows = []
    for st, col in [("points", "y_points"), ("sog", "y_sog")]:
        t = n[["gid", "pid", "date", col, "cur_toi"]].rename(columns={col: "v", "cur_toi": "minval"})
        t["stat"] = st
        played_rows.append(t)
    played = pd.concat(played_rows, ignore_index=True)
    played = played[(played["minval"] > 0) & np.isfinite(played["minval"])].drop_duplicates(["gid", "pid", "stat"])
    hist = build_hist(played)
    box_map = {}
    for r in n[["date", "pid", "cur_toi"]].drop_duplicates(["date", "pid"]).itertuples(index=False):
        box_map[(r.date, str(r.pid))] = float(r.cur_toi)
    log(f"Built NHL history: {len(hist):,} pid-stat series, {len(played):,} played rows, names={len(name_to_pid):,}")
    return hist, name_to_pid, box_map, pid_to_name


def build_nhl_hist_panel(hist):
    cols = ["market", "line", "k", "gid", "pid", "date", "season", "actual", "y", "books",
            "market_p", "over_decimal", "under_decimal", "modal"]
    d = pd.read_parquet(NHL_CON_PATH, columns=cols)
    d = d[d["market"].isin(["player_points", "player_shots_on_goal"])].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d = d[~d["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d = d[pd.to_numeric(d["books"], errors="coerce") >= 2].copy()
    d = d[d["season"].astype(str) != "2026-27"].copy()
    d["stat"] = np.where(d["market"] == "player_points", "points", "sog")
    d["season"] = d["season"].astype(str)
    d["gid"] = d["gid"].astype(str); d["pid"] = d["pid"].astype(str)
    d["ask_imp"] = np.where(pd.to_numeric(d["over_decimal"], errors="coerce") > 0,
                            1.0 / pd.to_numeric(d["over_decimal"], errors="coerce"), np.nan)
    d["fair"] = pd.to_numeric(d["market_p"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    d = d.dropna(subset=["fair", "line", "y"])
    d = d.sort_values("fair").drop_duplicates(["gid", "pid", "market"], keep="first")
    d = attach_features(d, hist, date_col="date", stat_col="stat")
    d["r0_fair"] = d["fair"]; d["r0_ask"] = d["ask_imp"]; d["r0_line"] = d["line"]; d["r0_y"] = d["y"]
    d = add_arm_flags(d, "r0_line", "NHL", "r0_")
    log(f"NHL hist main panel: n={len(d):,}, seasons={d['season'].value_counts().sort_index().to_dict()}")
    return d


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi panel + ladders
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_scalar = 0; n_other = 0
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            if t.split("-")[0] not in SERIES_MAP:
                continue
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
            else:
                n_other += 1
    log(f"results.jsonl binary prop tickers: {len(res):,} (scalar drop={n_scalar}, other={n_other})")
    return res, n_scalar, n_other


def load_f3_quotes(res_map):
    snaps = sorted(glob.glob(SNAP_GLOB))
    rows = []
    n_files = 0
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=["ticker", "series", "side", "game_start_utc", "minutes_to_tip", "pregame",
                                            "player", "line", "bid", "ask", "game_key", "snapshot_id"])
        except Exception:
            continue
        n_files += 1
        if len(s) == 0:
            continue
        s = s[s["series"].isin(SERIES_MAP.keys()) & (s["pregame"] == True)].copy()
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(set(res_map.keys()))]
        if len(s) == 0:
            continue
        for c in ["minutes_to_tip", "line", "bid", "ask"]:
            s[c] = pd.to_numeric(s[c], errors="coerce")
        sp = s["ask"] - s["bid"]
        ok = (s["minutes_to_tip"] >= 5.0) & (s["bid"] >= 0.01) & (s["bid"] <= 0.99) & \
             (s["ask"] >= 0.01) & (s["ask"] <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        if len(s):
            rows.append(s[["ticker", "series", "side", "game_start_utc", "minutes_to_tip", "player", "line",
                           "bid", "ask", "game_key"]])
    d = pd.concat(rows, ignore_index=True)
    # keep latest pre-tip quote per ticker-side (smallest minutes_to_tip >= 5)
    d = d.sort_values("minutes_to_tip").drop_duplicates(["ticker", "side"], keep="first").reset_index(drop=True)
    log(f"F3 quotes: files={n_files}, settled valid leg-sides={len(d):,}, tickers={d['ticker'].nunique():,}")
    return d, n_files


def build_f3_ladders(d_all, res_map, box_et, nba_maps, nhl_maps):
    audit_leg_sides = int(len(d_all))
    audit_dates = int(pd.to_datetime(d_all["game_start_utc"], utc=True, errors="coerce")
                      .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d").nunique()) if len(d_all) else 0
    d = d_all[d_all["side"].astype(str).str.lower() == "yes"].copy()
    d["sport"] = d["series"].map(lambda x: SERIES_MAP[x][0])
    d["stat"] = d["series"].map(lambda x: SERIES_MAP[x][1])
    d["y"] = d["ticker"].map(res_map).astype(int)
    d["pname"] = d["player"].map(norm_name)
    gs = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
    d["date"] = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d = d[~d["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    d = d[(d["date"] >= "2026-12-01") & (d["date"] <= "2026-12-31")].copy()
    d["gid"] = d["game_key"].astype(str)
    d["tbase"] = d["ticker"].str.rsplit("-", n=1).str[0]
    d["threshold"] = pd.to_numeric(d["ticker"].str.rsplit("-", n=1).str[1], errors="coerce")
    # DNP / pid mapping
    box_key = {(r.date, r.name_norm): r for r in box_et.itertuples(index=False)}
    nhl_box_map, nhl_name_to_pid = nhl_maps["box_map"], nhl_maps["name_to_pid"]
    nba_name_to_pid = nba_maps["name_to_pid"]
    pids, dnps, boxcov = [], [], []
    for r in d.itertuples(index=False):
        if r.sport == "NBA":
            br = box_key.get((r.date, r.pname))
            if br is not None:
                pids.append(str(br.pid)); dnps.append(int(br.dnp)); boxcov.append(1)
            else:
                pids.append(nba_name_to_pid.get(r.pname, "")); dnps.append(0); boxcov.append(0)
        else:
            pid = nhl_name_to_pid.get(r.pname, "")
            pids.append(pid)
            toi = nhl_box_map.get((r.date, pid))
            if toi is not None:
                boxcov.append(1); dnps.append(1 if toi <= 0 else 0)
            else:
                boxcov.append(0); dnps.append(0)
    d["pid"] = pids; d["dnp"] = dnps; d["box_covered"] = boxcov
    n_dnp = int((d["dnp"] == 1).sum())
    d = d[d["dnp"] == 0].copy()
    log(f"F3 leg universe: n={len(d):,}, dates={d['date'].nunique()} ({d['date'].min()}..{d['date'].max()}), "
        f"games={d['gid'].nunique()}, by_sport={d.groupby('sport').size().to_dict()}, dnp_drop={n_dnp}")

    out = []
    for tb, g in d.groupby("tbase", sort=False):
        g = g.sort_values("threshold")
        if len(g) < 3:
            continue
        g2 = g.assign(dist=(g["ask"] - 0.5).abs())
        r0 = g2.sort_values(["dist", "threshold"]).iloc[0]
        if not (0.42 <= r0["ask"] <= 0.58):
            continue
        lower = g[g["threshold"] < r0["threshold"]].copy()
        if len(lower) < 2:
            continue
        r1c = lower[(lower["ask"] >= 0.68) & (lower["ask"] <= 0.90)].copy()
        if len(r1c) == 0:
            continue
        r1 = r1c.assign(d=(r1c["ask"] - 0.80).abs()).sort_values(["d", "threshold"], ascending=[True, False]).iloc[0]
        r2c = lower[(lower["threshold"] < r1["threshold"]) & (lower["ask"] >= 0.82) & (lower["ask"] <= 0.97)].copy()
        if len(r2c) == 0:
            continue
        r2 = r2c.assign(d=(r2c["ask"] - 0.90).abs()).sort_values(["d", "threshold"], ascending=[True, False]).iloc[0]
        out.append({
            "date": r0["date"], "gid": r0["gid"], "pid": r0["pid"], "player": r0["player"], "pname": r0["pname"],
            "sport": r0["sport"], "stat": r0["stat"], "tbase": tb, "box_covered": int(r0["box_covered"]),
            "r0_ticker": r0["ticker"], "r0_line": float(r0["line"]), "r0_bid": float(r0["bid"]),
            "r0_ask": float(r0["ask"]), "r0_y": int(r0["y"]),
            "r1_ticker": r1["ticker"], "r1_line": float(r1["line"]), "r1_bid": float(r1["bid"]),
            "r1_ask": float(r1["ask"]), "r1_y": int(r1["y"]),
            "r2_ticker": r2["ticker"], "r2_line": float(r2["line"]), "r2_bid": float(r2["bid"]),
            "r2_ask": float(r2["ask"]), "r2_y": int(r2["y"]),
        })
    lad = pd.DataFrame(out)
    log(f"F3 eligible ladders (strict 50/50 main .42-.58 + 2 lower rungs): {len(lad):,}, dates={lad['date'].nunique() if len(lad) else 0}, "
        f"by_sport={lad.groupby('sport').size().to_dict() if len(lad) else {}}")
    return lad, {"n_leg_rows": audit_leg_sides, "n_yes_rows": int(len(d)), "n_dnp_dropped": n_dnp,
                 "dates": audit_dates, "games": int(d["gid"].nunique()),
                 "by_sport": d.groupby("sport").size().to_dict()}


# ---------------------------------------------------------------------------
# Shadow maker simulation
# ---------------------------------------------------------------------------
def run_shadow_sim(ladder, res_map):
    """For F3 ladder arm tickers matched in shadow_quotes.db, compute pre-tip
    fill-conditional maker simulation at T-60/T-30 using kalshi_quotes."""
    tickers = set(ladder["r0_ticker"]) | set(ladder["r1_ticker"]) | set(ladder["r2_ticker"])
    con = sqlite3.connect("file:" + SHADOW_DB + "?mode=ro", uri=True, timeout=20.0)
    tlist = list(tickers)
    meta_parts = []
    for i in range(0, len(tlist), 400):
        ch = tlist[i:i + 400]
        ph = ",".join("?" for _ in ch)
        meta_parts.append(pd.read_sql_query(
            f"SELECT tid, ticker, series, sport, tip_ts, night, event_ticker FROM meta_ticker WHERE ticker IN ({ph})",
            con, params=ch))
    meta = pd.concat(meta_parts, ignore_index=True) if meta_parts else pd.DataFrame()
    if len(meta) == 0:
        con.close()
        return {}, {"matched_tickers": 0, "sim_rows": 0}
    meta["y_yes"] = meta["ticker"].map(res_map)
    meta = meta[meta["y_yes"].notna() & meta["tip_ts"].notna()].copy()
    meta["y_yes"] = meta["y_yes"].astype(int)
    meta["date"] = meta["night"].astype(str).str[:10]
    meta = meta[~meta["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()

    tids = meta["tid"].astype(int).tolist()
    qparts = []
    for i in range(0, len(tids), 400):
        ch = tids[i:i + 400]
        ph = ",".join("?" for _ in ch)
        qparts.append(pd.read_sql_query(
            f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes WHERE tid IN ({ph}) "
            f"AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL ORDER BY tid, ts", con, params=ch))
    con.close()
    qdf = pd.concat(qparts, ignore_index=True) if qparts else pd.DataFrame()
    horizons = [60, 30]
    sim_rows = {h: [] for h in horizons}
    for tid, qg in qdf.groupby("tid", sort=False):
        m = meta[meta["tid"] == tid]
        if len(m) == 0:
            continue
        r = m.iloc[0]
        qg = qg[qg["ts"].astype(float) < float(r.tip_ts)]
        if len(qg) < 2:
            continue
        ts_arr = qg["ts"].to_numpy(dtype=np.float64)
        yb = pd.to_numeric(qg["yes_bid"], errors="coerce").to_numpy(dtype=np.float64)
        ya = pd.to_numeric(qg["yes_ask"], errors="coerce").to_numpy(dtype=np.float64)
        for h in horizons:
            target = float(r.tip_ts) - h * 60.0
            idx_c = np.where((ts_arr >= target - 1800.0) & (ts_arr <= target + 300.0))[0]
            if len(idx_c) == 0:
                continue
            i0 = idx_c[np.argmin(np.abs(ts_arr[idx_c] - target))]
            if i0 >= len(ts_arr) - 1:
                continue
            fut_ya_min = float(np.nanmin(ya[i0 + 1:]))
            b0, a0 = yb[i0], ya[i0]
            sp0 = a0 - b0
            if not (np.isfinite(b0) and np.isfinite(a0)) or b0 < 0.01 or a0 > 0.99 or sp0 < 0 or sp0 > SPREAD_MAX + 1e-9:
                continue
            sim_rows[h].append({
                "ticker": r.ticker, "date": r.date, "gid": str(r.event_ticker),
                "y": int(r.y_yes), "bid": float(b0), "ask": float(a0), "spread": float(sp0),
                "fut_ask_min": fut_ya_min, "time_to_tip": float((float(r.tip_ts) - ts_arr[i0]) / 60.0),
            })
    sim_out = {}
    for h in horizons:
        hdf = pd.DataFrame(sim_rows[h])
        if len(hdf) == 0:
            sim_out[f"T-{h}m"] = {"n": 0}
            continue
        sim_out[f"T-{h}m"] = {}
        for style in ["passive_bid", "penny+1c"]:
            p_post = hdf["bid"].to_numpy() if style == "passive_bid" else np.minimum(hdf["bid"] + 0.01, hdf["ask"] - 0.01)
            okp = p_post >= 0.01
            pp = p_post[okp]; yy = hdf["y"].to_numpy()[okp]
            ff = hdf["fut_ask_min"].to_numpy()[okp]
            gg = hdf["gid"].to_numpy()[okp]; dd = hdf["date"].to_numpy()[okp]
            bb = hdf["bid"].to_numpy()[okp]; ss = hdf["spread"].to_numpy()[okp]
            tt = hdf["time_to_tip"].to_numpy()[okp]
            filled = ff <= pp + 1e-9
            n_post = int(okp.sum()); n_fill = int(filled.sum())
            if n_post == 0:
                continue
            ey_all = float(yy.mean())
            ey_fill = float(yy[filled].mean()) if n_fill else None
            ey_unf = float(yy[~filled].mean()) if (~filled).any() else None
            c_cl = pp + fee_maker_ceil(pp)
            roi_cl = cluster_boot_ratio(yy[filled], c_cl[filled], gg[filled], SEED + 900 + h + (1 if style == "penny+1c" else 0)) if n_fill else {"n": 0}
            roi_cl_date = cluster_boot_ratio(yy[filled], c_cl[filled], dd[filled], SEED + 950 + h + (1 if style == "penny+1c" else 0)) if n_fill else {"n": 0}
            fill_model = {"fit": False, "n_train": n_post}
            if n_post >= 30 and len(np.unique(filled.astype(int))) == 2:
                Xf = np.column_stack([bb, ss, tt])
                muf = Xf.mean(axis=0); sdf = Xf.std(axis=0); sdf = np.where(sdf > 1e-9, sdf, 1.0)
                clf = LogisticRegression(C=1.0, max_iter=100, solver="lbfgs").fit((Xf - muf) / sdf, filled.astype(int))
                fill_model = {"fit": True, "mean_pred_fill": float(clf.predict_proba((Xf - muf) / sdf)[:, 1].mean()),
                              "features": ["bid", "spread", "time_to_tip"]}
            sim_out[f"T-{h}m"][style] = {
                "n_post": n_post, "n_fill": n_fill, "fill_rate": float(n_fill / n_post),
                "ey_all": ey_all, "ey_fill": ey_fill, "ey_unfilled": ey_unf,
                "adverse_selection_gap": float(ey_fill - ey_all) if ey_fill is not None else None,
                "maker_fee0_roi": roi_cl.get("roi"), "maker_fee0_ci_gid": roi_cl.get("ci95"),
                "maker_fee0_p_le0": roi_cl.get("p_le0"),
                "maker_fee0_ci_date": roi_cl_date.get("ci95"), "maker_fee0_p_le0_date": roi_cl_date.get("p_le0"),
                "fill_model": fill_model,
            }
    # per-ticker sim table for cell matching
    sim_frames = []
    for h in horizons:
        if len(sim_rows[h]):
            t = pd.DataFrame(sim_rows[h]).copy()
            t["horizon"] = h
            p_post = np.where(t["bid"].to_numpy() >= 0.01, t["bid"].to_numpy(),
                              np.minimum(t["bid"].to_numpy() + 0.01, t["ask"].to_numpy() - 0.01))
            t["post_L"] = t["bid"].to_numpy()
            t["post_L1"] = np.minimum(t["bid"].to_numpy() + 0.01, t["ask"].to_numpy() - 0.01)
            t["fill_L"] = t["fut_ask_min"].to_numpy() <= t["post_L"].to_numpy() + 1e-9
            t["fill_L1"] = t["fut_ask_min"].to_numpy() <= t["post_L1"].to_numpy() + 1e-9
            sim_frames.append(t)
    sim_tbl = pd.concat(sim_frames, ignore_index=True) if sim_frames else pd.DataFrame()
    log(f"Shadow sim: matched tickers={len(meta):,}, rows={len(sim_tbl):,}")
    return {"horizons": sim_out, "sim_tbl": sim_tbl}, {
        "matched_tickers": int(len(meta)), "sim_rows": int(len(sim_tbl)),
        "nights": sorted(meta["date"].unique().tolist()),
    }


# ---------------------------------------------------------------------------
# Cell evaluation
# ---------------------------------------------------------------------------
def evaluate_cells(arm_df, sport, fold, is_f3=False, seed0=0):
    """arm_df rows already filtered to active rows for one sport/fold/f3."""
    cells = []
    if len(arm_df) == 0:
        return cells
    buckets = arm_df["bucket"].unique().tolist()
    arms = ["R0", "R-1", "R-2"]
    filters = ["none", "F", "R4", "FR"]
    fnb_all = arm_df["fnb20"].astype(bool).to_numpy()
    r4_all = arm_df["r4"].astype(bool).to_numpy()
    arm_all = arm_df["arm"].astype(str).to_numpy()
    for bk in buckets:
        bmask = (arm_df["bucket"] == bk).to_numpy()
        for an in arms:
            amask_base = bmask & (arm_all == an)
            if amask_base.sum() == 0:
                continue
            fmasks = {
                "none": np.ones(len(arm_df), dtype=bool),
                "F": fnb_all,
                "R4": r4_all,
                "FR": fnb_all & r4_all,
            }
            ref = arm_df[amask_base].copy()
            for fn in filters:
                row = arm_df[amask_base & fmasks[fn]].copy()
                if len(row) == 0:
                    continue
                y = row["y"].to_numpy(dtype=np.float64)
                ask = row["ask"].to_numpy(dtype=np.float64)
                b1 = row["b1"].to_numpy(dtype=np.float64)
                pc = row["p_cal"].to_numpy(dtype=np.float64)
                gids = row["gid"].to_numpy()
                dates = row["date"].to_numpy()
                p_ok = np.isfinite(pc) & np.isfinite(b1) & np.isfinite(y)
                br_p = (pc - y) ** 2
                br_b = (b1 - y) ** 2
                llp = -(y * np.log(np.clip(pc, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pc, 1e-6, 1)))
                llb = -(y * np.log(np.clip(b1, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - b1, 1e-6, 1)))
                dbr = br_p - br_b
                dll = llp - llb
                band80 = ask >= 0.80
                band90 = ask >= 0.90
                bust80 = float((1 - y[band80]).mean()) if band80.sum() else None
                bust90 = float((1 - y[band90]).mean()) if band90.sum() else None
                exp_bust80 = float((1 - b1[band80]).mean()) if band80.sum() else None
                exp_bust90 = float((1 - b1[band90]).mean()) if band90.sum() else None
                cell = {
                    "id": f"{sport}|{fold}|{bk}|{an}|{fn}",
                    "sport": sport, "fold": fold, "bucket": bk, "arm": an, "filter": fn,
                    "n": int(len(row)), "n_games": int(row["gid"].nunique()), "n_dates": int(row["date"].nunique()),
                    "mean_b1": float(np.nanmean(b1)), "mean_ask": float(np.nanmean(ask)),
                    "mean_p_cal": float(np.nanmean(pc)), "hit": float(np.nanmean(y)),
                    "hit_minus_b1": float(np.nanmean(y - b1)),
                    "hit_minus_ask": float(np.nanmean(y - ask)),
                    "realized_minus_ask": float(np.nanmean(y - ask)),
                    "bust80": bust80, "bust90": bust90, "n_band80": int(band80.sum()), "n_band90": int(band90.sum()),
                    "exp_bust80": exp_bust80, "exp_bust90": exp_bust90,
                    "dBrier_vs_B1": float(np.nanmean(dbr)),
                    "dLogLoss_vs_B1": float(np.nanmean(dll)),
                    "brier_vs_B1_gid": cluster_boot_mean(dbr, gids, seed0 + 1, direction="lt0"),
                    "brier_vs_B1_date": cluster_boot_mean(dbr, dates, seed0 + 2, direction="lt0"),
                    "ll_vs_B1_gid": cluster_boot_mean(dll, gids, seed0 + 3, direction="lt0"),
                    "ll_vs_B1_date": cluster_boot_mean(dll, dates, seed0 + 4, direction="lt0"),
                }
                if band80.sum() >= 10:
                    cell["bust80_vs_B1_diff"] = float(((1 - y[band80]) - (1 - b1[band80])).mean())
                    cell["bust80_vs_B1_gid"] = cluster_boot_mean((1 - y[band80]) - (1 - b1[band80]), gids[band80], seed0 + 5, direction="lt0")
                    cell["bust80_vs_B1_date"] = cluster_boot_mean((1 - y[band80]) - (1 - b1[band80]), dates[band80], seed0 + 6, direction="lt0")
                if band90.sum() >= 10:
                    cell["bust90_vs_B1_diff"] = float(((1 - y[band90]) - (1 - b1[band90])).mean())
                    cell["bust90_vs_B1_gid"] = cluster_boot_mean((1 - y[band90]) - (1 - b1[band90]), gids[band90], seed0 + 7, direction="lt0")
                    cell["bust90_vs_B1_date"] = cluster_boot_mean((1 - y[band90]) - (1 - b1[band90]), dates[band90], seed0 + 8, direction="lt0")
                # bust reduction vs unfiltered same-arm reference (pair by rows not possible; compare means via boot diff)
                if fn != "none" and len(ref) > 0:
                    ry = ref["y"].to_numpy(dtype=np.float64); rask = ref["ask"].to_numpy(dtype=np.float64)
                    rg = ref["gid"].to_numpy(); rd = ref["date"].to_numpy()
                    r80 = rask >= 0.80
                    if r80.sum() >= 10 and band80.sum() >= 10:
                        cell["bust80_unfiltered"] = float((1 - ry[r80]).mean())
                        cell["bust80_reduction_pp"] = float(((1 - ry[r80]).mean() - (1 - y[band80]).mean()) * 100.0)
                        cell["bust80_red_gid"] = cluster_boot_diff2(1 - ry[r80], rg[r80], 1 - y[band80], gids[band80], seed0 + 31, direction="gt0")
                        cell["bust80_red_date"] = cluster_boot_diff2(1 - ry[r80], rd[r80], 1 - y[band80], dates[band80], seed0 + 32, direction="gt0")
                    r90 = rask >= 0.90
                    if r90.sum() >= 10 and band90.sum() >= 10:
                        cell["bust90_reduction_pp"] = float(((1 - ry[r90]).mean() - (1 - y[band90]).mean()) * 100.0)
                        cell["bust90_red_gid"] = cluster_boot_diff2(1 - ry[r90], rg[r90], 1 - y[band90], gids[band90], seed0 + 33, direction="gt0")
                if is_f3:
                    cost = ask + fee_taker_ceil(ask)
                    prof = y - cost
                    cell["taker_roi_ceil"] = float(prof.sum() / cost.sum()) if cost.sum() > 0 else None
                    cell["taker_profit_sum"] = float(prof.sum())
                    cell["taker_cost_sum"] = float(cost.sum())
                    cell["taker_roi_gid"] = cluster_boot_ratio(y, cost, gids, seed0 + 11)
                    cell["taker_roi_date"] = cluster_boot_ratio(y, cost, dates, seed0 + 12)
                cells.append(cell)
    return cells


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {"meta": {"fbq": "FBQ-416", "cos": "CoS-065 Tier-0 t2715u", "seed": SEED, "B": B_BOOT,
                        "generated": datetime.utcnow().isoformat() + "Z"}}
    # histories
    box_et = parse_nba_box_et()
    nba_hist = build_nba_history(box_et)
    base = pd.read_parquet(NBA_BASE_PATH, columns=["gid", "pid", "player"])
    base["gid"] = base["gid"].astype(str); base["pid"] = base["pid"].astype(str)
    base["nn"] = base["player"].map(norm_name)
    nba_name_to_pid = {}
    for nn, pid in zip(base["nn"], base["pid"]):
        nba_name_to_pid.setdefault(nn, pid)
    for nn, pid in zip(box_et["name_norm"], box_et["pid"].astype(str)):
        if nn and pid:
            nba_name_to_pid.setdefault(nn, pid)
    nba_maps = {"hist": nba_hist, "name_to_pid": nba_name_to_pid}

    nhl_hist, nhl_name_to_pid, nhl_box_map, nhl_pid_to_name = load_nhl_history()
    nhl_maps = {"hist": nhl_hist, "name_to_pid": nhl_name_to_pid, "box_map": nhl_box_map}

    nfl_hist = load_nfl_history()

    # historical panels
    nba = build_nba_panel(nba_hist)
    nfl = build_nfl_panel(nfl_hist)
    nhl_hist_panel = build_nhl_hist_panel(nhl_hist)

    # F3
    res_map, n_scalar, n_other = load_results_map()
    q3, n_files = load_f3_quotes(res_map)
    lad_f3, f3_audit = build_f3_ladders(q3, res_map, box_et, nba_maps, nhl_maps)
    f3_audit.update({"n_files": n_files, "n_scalar_dropped": n_scalar, "n_other_dropped": n_other})
    results["f3_audit"] = f3_audit

    # ---------- Historical NBA panel arm long format ----------
    def make_long(df, sport, arms):
        parts = []
        base_cols = ["date", "gid", "pid", "stat", "phys_std"]
        for arm, pref in arms:
            if pref + "_fair" not in df.columns:
                continue
            pcol = arm.lower().replace("-", "")
            tmp = df[base_cols].copy()
            tmp["arm"] = arm
            tmp["b1"] = df[pref + "_fair"].to_numpy()
            tmp["ask"] = df[pref + "_ask"].to_numpy()
            tmp["y"] = df[pref + "_y"].to_numpy()
            tmp["line_arm"] = df[pref + "_line"].to_numpy()
            tmp["z_signed"] = df[pref + "_z"].to_numpy()
            tmp["fnb20"] = df[pref + "_fnb20"].to_numpy()
            tmp["r4"] = df[pref + "_r4"].to_numpy()
            tmp["active"] = df[pref + "_active"].to_numpy()
            tmp["prior_sd"] = df["prior_sd"].to_numpy()
            tmp["prior_n"] = df["prior_n"].to_numpy()
            tmp["line"] = tmp["line_arm"]
            tmp["b1"] = np.where(np.isfinite(tmp["b1"]), tmp["b1"], tmp["ask"])
            tmp["ok"] = np.isfinite(tmp["b1"]) & np.isfinite(tmp["y"]) & tmp["active"]
            # z for main conviction
            tmp["z_main"] = df["r0_z"].to_numpy()
            tmp["phys"] = df["phys_std"].to_numpy()
            parts.append(tmp)
        long = pd.concat(parts, ignore_index=True)
        return long

    nba_long = make_long(nba, "NBA", [("R0", "r0"), ("R-1", "r1"), ("R-2", "r2")])
    nfl_long = make_long(nfl, "NFL", [("R0", "r0"), ("R-1", "r1"), ("R-2", "r2")])
    # NHL historical only main line (no alt rungs); keep for calibration
    results["coverage"] = {
        "nba_hist": {"n_rows": int(len(nba)), "seasons": nba["season"].value_counts().sort_index().to_dict(),
                     "r1_avail": float(nba["r1_fair"].notna().mean()), "r2_avail": float(nba["r2_fair"].notna().mean()),
                     "price_source_main": "real_vig_consensus_main (po = over ask, nv_over = de-vig fair)",
                     "price_source_alt": "translated synthetic fair (fair == ask) - probability/bust/Brier only, ROI banned"},
        "nfl_hist": {"n_rows": int(len(nfl)), "seasons": nfl["season"].value_counts().sort_index().to_dict(),
                     "r1_avail": float(nfl["r1_fair"].notna().mean()), "r2_avail": float(nfl["r2_fair"].notna().mean()),
                     "price_source": "real-vig multi-book book_contract (main + low alt rungs)"},
        "nhl_hist": {"n_rows": int(len(nhl_hist_panel)), "seasons": nhl_hist_panel["season"].value_counts().sort_index().to_dict(),
                     "alt_rungs_available": False, "note": "fs_nhl_contracts_features / fs_parlay_legs contain no lowered alt rungs historically; F3 real Kalshi only"},
        "f3_quotes": {"n_files": n_files, "n_settled_prop_leg_sides": int(len(q3)),
                      "n_settled_prop_tickers": int(q3["ticker"].nunique()),
                      "dates": int(pd.to_datetime(q3["game_start_utc"], utc=True, errors="coerce")
                                   .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d").nunique()) if len(q3) else 0},
    }

    folds_hist = {"NBA": {"F1": (["2023-24"], ["2024-25"]), "F2": (["2023-24", "2024-25"], ["2025-26"])},
                  "NFL": {"F1": (["2023"], ["2024"]), "F2": (["2023", "2024"], ["2025"])}}

    results["folds"] = {"F1": {"train": "2023-24", "test": "2024-25"},
                        "F2": {"train": "2023-24..2024-25", "test": "2025-26"},
                        "F3": {"test": "Dec-2026 real Kalshi asks"}}
    all_cells = []
    models = {}
    conviction_thresholds = {}
    seed_counter = 1000

    for sport, long_df in [("NBA", nba_long), ("NFL", nfl_long)]:
        long_df = long_df[long_df["ok"]].copy()
        long_df["season"] = None
        # map season back
        if sport == "NBA":
            smap = nba.set_index(["date", "gid", "pid", "stat"])["season"].to_dict()
        else:
            smap = nfl.set_index(["date", "gid", "pid", "stat"])["season"].to_dict()
        long_df["season"] = [smap.get((r.date, r.gid, r.pid, r.stat), "") for r in long_df.itertuples(index=False)]
        long_df = long_df[~long_df["date"].str.slice(5, 10).isin(BAD_MMDD)]
        for fold, (tr_seasons, te_seasons) in folds_hist[sport].items():
            tr = long_df[long_df["season"].isin(tr_seasons)].copy()
            te = long_df[long_df["season"].isin(te_seasons)].copy()
            # zero gid overlap audit
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            # thresholds from training main coinflip active rows
            tr_main = tr[(tr["arm"] == "R0") & tr["b1"].between(0.42, 0.58)]
            if len(tr_main) < 30:
                results.setdefault("fold_audit", {})[f"{sport}|{fold}"] = {"gid_overlap": overlap, "train_main_n": int(len(tr_main)), "skipped": True}
                continue
            z_q80 = float(np.nanquantile(tr_main["z_main"], 0.80))
            phys_q80 = float(np.nanquantile(tr_main["phys"].dropna(), 0.80)) if tr_main["phys"].notna().any() else np.nan
            results.setdefault("fold_audit", {})[f"{sport}|{fold}"] = {
                "gid_overlap": overlap, "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_main_coinflip_n": int(len(tr_main)), "z_q80": z_q80, "phys_q80": phys_q80,
                "test_games": int(te["gid"].nunique()), "test_dates": int(te["date"].nunique()),
                "train_seasons": tr_seasons, "test_seasons": te_seasons,
            }
            # fit p_cal per arm on train active rows
            arm_models = {}
            for an in ["R0", "R-1", "R-2"]:
                tr_arm = tr[tr["arm"] == an].copy()
                if an == "R0":
                    tr_arm = tr_arm[tr_arm["b1"].between(0.42, 0.58)]
                tr_arm = add_cal_features(tr_arm, sport)
                m, info = fit_pcal(tr_arm, sport)
                arm_models[an] = (m, info)
            # bucket test rows: based on main-line conviction (R0 row z_main/phys)
            # merge bucket flags onto all arm rows by (date,gid,pid,stat)
            keycols = ["date", "gid", "pid", "stat"]
            main_flags = te[te["arm"] == "R0"][keycols + ["b1", "z_main", "phys", "season"]].copy()
            main_flags["is_coinflip"] = main_flags["b1"].between(0.42, 0.58)
            main_flags["conv_model"] = main_flags["is_coinflip"] & (main_flags["z_main"] >= z_q80)
            main_flags["conv_phys"] = main_flags["is_coinflip"] & (main_flags["phys"] >= phys_q80) if np.isfinite(phys_q80) else False
            main_flags["conv_combo"] = main_flags["conv_model"] & main_flags["conv_phys"]
            # arm rows with p_cal
            arm_cells = []
            for an in ["R0", "R-1", "R-2"]:
                te_arm = te[te["arm"] == an].merge(
                    main_flags[keycols + ["is_coinflip", "conv_model", "conv_phys", "conv_combo"]],
                    on=keycols, how="inner", suffixes=("", "_mf"))
                if len(te_arm) == 0:
                    continue
                te_arm = te_arm.drop_duplicates(keycols)
                te_arm = add_cal_features(te_arm, sport)
                te_arm["arm"] = an
                m, info = arm_models[an]
                te_arm = apply_pcal(te_arm, m, sport)
                arm_cells.append(te_arm)
            if not arm_cells:
                continue
            te_all = pd.concat(arm_cells, ignore_index=True)
            # bucket labels: MAIN_50_50 (all coinflip active), CONV_MODEL, CONV_PHYS, CONV_COMBO
            # evaluate each bucket separately
            for bk, bmask in [
                ("MAIN_50_50", te_all["is_coinflip"].astype(bool)),
                ("CONV_MODEL", te_all["conv_model"].astype(bool)),
                ("CONV_PHYS", te_all["conv_phys"].astype(bool)),
                ("CONV_COMBO", te_all["conv_combo"].astype(bool)),
            ]:
                sub = te_all[bmask].copy()
                if len(sub) == 0:
                    continue
                sub["bucket"] = bk
                cells = evaluate_cells(sub, sport, fold, is_f3=False, seed0=seed_counter)
                seed_counter += 50
                for c in cells:
                    c["mean_ask_src"] = "synthetic_translated_fair" if (sport == "NBA" and c["arm"] != "R0") else "real_vig"
                all_cells.extend(cells)

    # ---------- NHL historical main-line R0 metrics (context only) ----------
    # (no historical alt rungs; skip buckets, note in coverage)

    # ---------- F3 evaluation ----------
    f3_cells = []
    f3_shadow = {}
    f3_long = pd.DataFrame()
    if len(lad_f3) > 0:
        f3_parts = []
        for sport in ["NBA", "NHL"]:
            sub = lad_f3[lad_f3["sport"] == sport].copy()
            if len(sub) == 0:
                continue
            for an, pref in [("R0", "r0"), ("R-1", "r1"), ("R-2", "r2")]:
                t = sub[["date", "gid", "pid", "pname", "player", "sport", "stat", "tbase", "box_covered"]].copy()
                t["arm"] = an
                t["ticker"] = sub[pref + "_ticker"].to_numpy()
                t["line"] = sub[pref + "_line"].to_numpy()
                t["ask"] = sub[pref + "_ask"].to_numpy()
                t["bid"] = sub[pref + "_bid"].to_numpy()
                t["b1"] = np.clip((t["ask"].to_numpy() + t["bid"].to_numpy()) / 2.0, 0.005, 0.995)
                t["y"] = sub[pref + "_y"].to_numpy()
                hist = nba_maps["hist"] if sport == "NBA" else nhl_maps["hist"]
                t = attach_features(t, hist, date_col="date", stat_col="stat")
                pfx = pref + "_"
                t = add_arm_flags(t, "line", sport, pfx)
                t["z_signed"] = t[pfx + "z"]
                t["fnb20"] = t[pfx + "fnb20"].astype(bool)
                t["r4"] = t[pfx + "r4"].astype(bool)
                t["active"] = t[pfx + "active"].astype(bool)
                f3_parts.append(t)
        f3_long = pd.concat(f3_parts, ignore_index=True) if f3_parts else pd.DataFrame()
        if len(f3_long):
            log(f"F3 arms before active gating: {len(f3_long):,}, by_sport={f3_long.groupby('sport').size().to_dict()}, "
                f"active={f3_long.groupby('sport')['active'].mean().round(3).to_dict()}, "
                f"pid_unmatched={f3_long.groupby('sport')['pid'].apply(lambda s: (s=='') .mean()).round(3).to_dict()}")
            f3_long = f3_long[f3_long["active"]].copy()
            log(f"F3 arms after active gating: {len(f3_long):,}, by_sport_arm={f3_long.groupby(['sport','arm']).size().to_dict()}")
        if len(f3_long):
            keycols = ["date", "gid", "pid", "stat"]
            r0z = f3_long[f3_long["arm"] == "R0"].drop_duplicates(keycols).set_index(keycols)["z_signed"].to_dict()
            f3_long["z_main"] = [r0z.get((r.date, r.gid, r.pid, r.stat), np.nan) for r in f3_long.itertuples(index=False)]

            # historical long all seasons for NBA
            hist_long_nba = nba_long[nba_long["ok"]].copy()
            if len(hist_long_nba):
                smap = nba.set_index(["date", "gid", "pid", "stat"])["season"].to_dict()
                hist_long_nba["season"] = [smap.get((r.date, r.gid, r.pid, r.stat), "") for r in hist_long_nba.itertuples(index=False)]
                hist_long_nba = hist_long_nba[~hist_long_nba["date"].str.slice(5, 10).isin(BAD_MMDD)]
            else:
                hist_long_nba["season"] = []

            for sport in ["NBA", "NHL"]:
                s_mask = (f3_long["sport"] == sport)
                if s_mask.sum() == 0:
                    continue
                if sport == "NBA":
                    hist_main = hist_long_nba[(hist_long_nba["arm"] == "R0") & hist_long_nba["b1"].between(0.42, 0.58)]
                    zcol = "z_main"
                else:
                    hh = nhl_hist_panel[nhl_hist_panel["r0_active"]].copy()
                    hh["arm"] = "R0"
                    hh["b1"] = hh["r0_fair"]
                    hh["ask"] = hh["r0_ask"]
                    hh["y"] = hh["r0_y"]
                    hh["line"] = hh["r0_line"]
                    hh["z_signed"] = hh["r0_z"]
                    hh["fnb20"] = hh["r0_fnb20"]
                    hh["r4"] = hh["r0_r4"]
                    hh["active"] = hh["r0_active"]
                    hist_main = hh[hh["b1"].between(0.42, 0.58)].copy()
                    zcol = "z_signed"
                thr = float(np.nanquantile(hist_main[zcol], 0.80)) if len(hist_main) else np.inf
                conviction_thresholds[sport] = {"z_q80": thr, "n_train_main_coinflip": int(len(hist_main))}
                f3_long.loc[s_mask, "conv_model"] = f3_long.loc[s_mask, "z_main"] >= thr
                f3_long.loc[s_mask, "conv_phys"] = False
                f3_long.loc[s_mask, "conv_combo"] = f3_long.loc[s_mask, "conv_model"]
                f3_long.loc[s_mask, "is_coinflip"] = True
                for an in ["R0", "R-1", "R-2"]:
                    idx = f3_long.index[(f3_long["sport"] == sport) & (f3_long["arm"] == an)]
                    if len(idx) == 0:
                        continue
                    s_arm = f3_long.loc[idx].copy()
                    if sport == "NBA":
                        tr = hist_long_nba[hist_long_nba["arm"] == an].copy()
                        if an == "R0":
                            tr = tr[tr["b1"].between(0.42, 0.58)]
                    else:
                        tr = hist_main.copy()
                    tr = add_cal_features(tr, sport)
                    model, info = fit_pcal(tr, sport)
                    models[f"F3|{sport}|{an}"] = info
                    s_arm = add_cal_features(s_arm, sport)
                    s_arm = apply_pcal(s_arm, model, sport)
                    f3_long.loc[idx, "p_cal"] = s_arm["p_cal"].to_numpy()

            for sport in ["NBA", "NHL"]:
                subp = f3_long[f3_long["sport"] == sport].copy()
                if len(subp) == 0:
                    continue
                for bk, bmask in [
                    ("MAIN_50_50", np.ones(len(subp), dtype=bool)),
                    ("CONV_MODEL", subp["conv_model"].astype(bool).to_numpy()),
                ]:
                    s2 = subp[bmask].copy()
                    if len(s2) == 0:
                        continue
                    s2["bucket"] = bk
                    cells = evaluate_cells(s2, sport, "F3", is_f3=True, seed0=seed_counter)
                    seed_counter += 60
                    f3_cells.extend(cells)

    # attach shadow ticker map
    ticker_arm_map = {}
    if len(f3_long):
        for r in f3_long.itertuples(index=False):
            ticker_arm_map[r.ticker] = {"arm": r.arm, "sport": r.sport, "date": r.date, "gid": r.gid}

    # ---------- Shadow maker sim ----------
    shadow_out, shadow_audit = ({}, {"matched_tickers": 0, "sim_rows": 0})
    if len(lad_f3) > 0:
        shadow_out, shadow_audit = run_shadow_sim(lad_f3, res_map)
        # attach per-cell maker metrics if shadow ticker matches arm tickers
        sim_tbl = shadow_out.get("sim_tbl")
        if isinstance(sim_tbl, pd.DataFrame) and len(sim_tbl) and len(f3_cells):
            # map arm cell tickers: rebuild mapping from f3_long ticker+arm to date/gid/stat
            ticker_info = ticker_arm_map
            st = sim_tbl.copy()
            st["arm"] = [ticker_info.get(t, {}).get("arm") for t in st["ticker"]]
            st["sport"] = [ticker_info.get(t, {}).get("sport") for t in st["ticker"]]
            st = st[st["arm"].notna()].copy()
            keep_cols = [c for c in ["ticker", "arm", "sport", "date", "gid", "horizon", "y", "bid", "ask", "post_L", "post_L1", "fill_L", "fill_L1", "fut_ask_min", "time_to_tip"] if c in st.columns]
            shadow_out["sim_tbl_matched"] = st[keep_cols].to_dict("records")
            # per arm summary across horizons
            arm_sh = {}
            for (h, arm), g in st.groupby(["horizon", "arm"]):
                for style, fillcol, postcol in [("L", "fill_L", "post_L"), ("L+1c", "fill_L1", "post_L1")]:
                    filled = g[fillcol].to_numpy(dtype=bool)
                    n_fill = int(filled.sum())
                    if n_fill == 0:
                        arm_sh[f"{arm}|T-{h}m|{style}"] = {"n_post": int(len(g)), "n_fill": 0}
                        continue
                    pp = g[postcol].to_numpy(dtype=float)[filled]
                    yy = g["y"].to_numpy(dtype=float)[filled]
                    cost = pp + fee_maker_ceil(pp)
                    roi = cluster_boot_ratio(yy, cost, g["gid"].to_numpy()[filled], SEED + 1200 + h)
                    arm_sh[f"{arm}|T-{h}m|{style}"] = {
                        "n_post": int(len(g)), "n_fill": n_fill, "fill_rate": float(n_fill / len(g)),
                        "ey_fill": float(yy.mean()), "ey_all": float(g["y"].mean()),
                        "adverse_selection_gap": float(yy.mean() - g["y"].mean()),
                        "maker_fee0_roi": roi.get("roi"), "maker_fee0_ci_gid": roi.get("ci95"),
                        "maker_fee0_p_le0": roi.get("p_le0"),
                    }
            shadow_out["by_arm"] = arm_sh
        shadow_out.pop("sim_tbl", None)
    results["shadow"] = {"audit": shadow_audit, "horizons": shadow_out.get("horizons", {}), "by_arm": shadow_out.get("by_arm", {})}
    results["models"] = models
    results["conviction_thresholds"] = conviction_thresholds

    # ---------- Combine cells, multiplicity, gate ----------
    hist_cells = [c for c in all_cells]
    for c in hist_cells:
        c["stage"] = "hist"
    for c in f3_cells:
        c["stage"] = "f3"
        c["id"] = f"F3|{c['sport']}|{c['bucket']}|{c['arm']}|{c['filter']}"
    allc = hist_cells + f3_cells

    # collect formal test p-values
    formal = []
    for c in allc:
        if c["stage"] == "hist":
            if c["n"] >= 10:
                formal.append((c["id"] + "|brier_gid", c.get("brier_vs_B1_gid", {}).get("p"), c, "brier_gid"))
                formal.append((c["id"] + "|ll_gid", c.get("ll_vs_B1_gid", {}).get("p"), c, "ll_gid"))
                if c.get("bust80_vs_B1_gid", {}).get("p") is not None:
                    formal.append((c["id"] + "|bust80_gid", c["bust80_vs_B1_gid"].get("p"), c, "bust80_gid"))
                if c.get("bust80_red_gid", {}).get("p") is not None:
                    formal.append((c["id"] + "|bust80red_gid", c["bust80_red_gid"].get("p"), c, "bust80red_gid"))
        else:
            if c["n"] >= 5:
                if c.get("taker_roi_gid", {}).get("p_le0") is not None:
                    formal.append((c["id"] + "|taker_gid", c["taker_roi_gid"].get("p_le0"), c, "taker_gid"))
                if c.get("taker_roi_date", {}).get("p_le0") is not None:
                    formal.append((c["id"] + "|taker_date", c["taker_roi_date"].get("p_le0"), c, "taker_date"))
    pvals = [f[1] for f in formal]
    bh, holm = bh_holm(pvals)
    for i, (fid, pv, c, key) in enumerate(formal):
        c.setdefault("formal_tests", {})[f"{key}_q"] = bh[i]
        c.setdefault("formal_tests", {})[f"{key}_holm"] = holm[i]
    results["multiplicity"] = {
        "n_formal_tests": len(formal),
        "n_bh_le_0.05": int(sum(1 for q in bh if q is not None and q <= 0.05)),
        "n_holm_le_0.05": int(sum(1 for q in holm if q is not None and q <= 0.05)),
        "min_bh_q": float(min([q for q in bh if q is not None], default=np.nan)),
        "min_holm_p": float(min([h for h in holm if h is not None], default=np.nan)),
        "formal_summary": [
            {"test": fid, "p": pv, "q_bh": bh[i], "p_holm": holm[i]}
            for i, (fid, pv, c, key) in enumerate(formal)
        ][:400],
    }

    # F3 coverage gate
    f3_global_dates = int(f3_audit.get("dates", 0))
    f3_global_legs = int(f3_audit.get("n_leg_rows", 0))
    f3_cov_ok = bool(f3_global_dates >= 15 and f3_global_legs >= 23000)
    results["f3_coverage_gate"] = {"panel_dates": f3_global_dates, "panel_leg_sides": f3_global_legs,
                                   "pass": f3_cov_ok, "required": "15+ dates and 23k+ legs at panel level"}
    results["cells_hist"] = hist_cells
    results["cells_f3"] = f3_cells

    # Gate pass evaluation for hist cells: same sport+bucket+arm+filter across F1 and F2
    def hist_key(c):
        return (c["sport"], c["bucket"], c["arm"], c["filter"])

    hist_by = {}
    for c in hist_cells:
        hist_by.setdefault(hist_key(c), {})[c["fold"]] = c

    gate_flags = {}
    for k, v in hist_by.items():
        f1, f2 = v.get("F1"), v.get("F2")
        if not f1 or not f2:
            continue
        def cell_pass(c):
            if c.get("n", 0) < 30:
                return False
            bg = c.get("brier_vs_B1_gid", {}); lg = c.get("ll_vs_B1_gid", {})
            brier_ok = bg.get("mean") is not None and bg["mean"] < 0 and bg.get("p") is not None and bg["p"] <= 0.05
            ll_ok = lg.get("mean") is not None and lg["mean"] < 0 and lg.get("p") is not None and lg["p"] <= 0.05
            # multiplicity q
            brier_q = c.get("formal_tests", {}).get("brier_gid_q")
            ll_q = c.get("formal_tests", {}).get("ll_gid_q")
            bust_ok = False
            for bk in ["bust80_vs_B1_gid", "bust90_vs_B1_gid"]:
                bb = c.get(bk, {})
                if bb.get("mean") is not None and bb["mean"] < 0 and bb.get("p") is not None and bb["p"] <= 0.05:
                    bust_ok = True
            return bool(brier_ok and ll_ok and bust_ok and (brier_q is not None and brier_q <= 0.05) and (ll_q is not None and ll_q <= 0.05))
        hpass = cell_pass(f1) and cell_pass(f2)
        gate_flags[k] = {"F1_pass": cell_pass(f1), "F2_pass": cell_pass(f2), "hist_pass": hpass}

    # F3 pass: positive real-ask taker ROI or fill-conditional maker ROI (and F3 coverage gate)
    f3_by = {}
    for c in f3_cells:
        f3_by.setdefault((c["sport"], c["bucket"], c["arm"], c["filter"]), c)
    f3_pass_flags = {}
    for k, c in f3_by.items():
        tk_g = c.get("taker_roi_gid", {})
        tk_d = c.get("taker_roi_date", {})
        qg = c.get("formal_tests", {}).get("taker_gid_q")
        qd = c.get("formal_tests", {}).get("taker_date_q")
        taker_pos = ((c.get("n", 0) >= 30) and (c.get("n_dates", 0) >= 10) and
                     (tk_g.get("roi") or -1) > 0 and tk_g.get("ci95", [None, None])[0] is not None and tk_g["ci95"][0] > 0 and
                     (tk_d.get("ci95", [None, None])[0] is not None and tk_d["ci95"][0] > 0 and
                     qg is not None and qg <= 0.05 and qd is not None and qd <= 0.05))
        f3_pass_flags[k] = {"taker_positive": bool(taker_pos and f3_cov_ok), "n": c["n"],
                            "n_dates": c.get("n_dates"), "taker_roi": tk_g.get("roi"),
                            "ci_gid": tk_g.get("ci95"), "ci_date": tk_d.get("ci95"),
                            "q_gid": qg, "q_date": qd}
    # maker positive per arm from by_arm (only matching bucket not possible; health check)
    maker_any_pos = False
    for kk, vv in results["shadow"].get("by_arm", {}).items():
        if isinstance(vv, dict) and vv.get("n_fill", 0) >= 20 and (vv.get("maker_fee0_roi") or -1) > 0 and vv.get("maker_fee0_p_le0") is not None and vv["maker_fee0_p_le0"] <= 0.05:
            maker_any_pos = True

    is_edge = False
    deployable = False
    edge_hits = []
    deployable_hits = []
    for k, v in gate_flags.items():
        sport, bk, an, fn = k
        if not str(bk).startswith("CONV_"):
            continue
        if an not in ("R-1", "R-2"):
            continue
        if not v["hist_pass"]:
            continue
        f3p = f3_pass_flags.get(k, {})
        f3_ok = f3p.get("taker_positive", False)
        if f3_ok and f3_cov_ok:
            is_edge = True
            edge_hits.append({"key": list(k), "f3": f3p})
        # deployable fix: filtered arm that cuts bust vs unfiltered in BOTH folds and beats B1 Brier/LL
        if fn != "none":
            c1 = hist_by.get(k, {}).get("F1", {})
            c2 = hist_by.get(k, {}).get("F2", {})
            red1 = c1.get("bust80_red_gid", {})
            red2 = c2.get("bust80_red_gid", {})
            q1 = c1.get("formal_tests", {}).get("bust80red_gid_q")
            q2 = c2.get("formal_tests", {}).get("bust80red_gid_q")
            ok1 = (red1.get("mean") is not None and red1.get("ci95", [None, None])[0] is not None and red1["ci95"][0] > 0 and q1 is not None and q1 <= 0.05)
            ok2 = (red2.get("mean") is not None and red2.get("ci95", [None, None])[0] is not None and red2["ci95"][0] > 0 and q2 is not None and q2 <= 0.05)
            if ok1 and ok2:
                deployable = True
                deployable_hits.append({"key": list(k), "bust_red_F1": red1.get("mean"), "bust_red_F2": red2.get("mean"),
                                        "q_F1": q1, "q_F2": q2, "ci_F1": red1.get("ci95"), "ci_F2": red2.get("ci95")})
    deployable_fix = bool(deployable and not is_edge)
    verdict = "EDGE" if is_edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    results["verdict"] = {
        "verdict": verdict, "EDGE": bool(is_edge), "DEPLOYABLE_FIX": deployable_fix,
        "f3_coverage_gate": f3_cov_ok, "n_hist_gate_pairs": len(gate_flags),
        "n_hist_pass_pairs": int(sum(1 for v in gate_flags.values() if v["hist_pass"])),
        "edge_hits": edge_hits, "deployable_hits": deployable_hits,
        "f3_pass_flags": {f"{k}": v for k, v in f3_pass_flags.items()},
        "gate_flags": {f"{k}": v for k, v in gate_flags.items()},
        "maker_any_positive": maker_any_pos,
    }
    log(f"Verdict: {verdict} (hist_pass_pairs={results['verdict']['n_hist_pass_pairs']}, f3_cov={f3_cov_ok})")

    # save JSON
    with open(JSON_PATH, "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.1f} KB)")

    # ---------- Markdown report ----------
    write_markdown(results)
    append_master_findings(results)
    log("Done.")


def fmt(x, nd=4):
    try:
        if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
            return "n/a"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)


def write_markdown(R):
    L = []
    v = R["verdict"]
    L.append("# FBQ-416 / CoS-065 Tier-0 (t2715u) — Main-Line 50/50 Conviction -> Lowered YES Alt-Rung Translation (R-1 / R-2)\n")
    L.append(f"Generated: {R['meta']['generated']}  |  Seed: {SEED}  |  B={B_BOOT}  |  Verdict: **{v['verdict']}** "
             f"(EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']})\n")
    L.append("## Objective & Hypothesis\n")
    L.append("Test whether strong causal main-line conviction on a 50/50 YES line (model edge / physicality-mismatch top quintile) "
             "translates to higher hit rate, lower >=80%/>=90% bust rate, better OOS tail Brier/log-loss vs closing market B1, "
             "and superior net ceil-fee ROI when dropping 1-2 rungs down the YES alt ladder (R-1 ~75-86c, R-2 ~85-94c), "
             "unfiltered and intersected with YES F_no_bust20 + SL_R4.\n")
    L.append("## Coverage & Guardrail Audit\n")
    cov = R["coverage"]
    L.append(f"- **Historical NBA (F1/F2):** {cov['nba_hist']['n_rows']:,} player-game main lines; seasons {cov['nba_hist']['seasons']}. "
             f"R-1 avail {cov['nba_hist']['r1_avail']:.1%}, R-2 avail {cov['nba_hist']['r2_avail']:.1%}. "
             f"Main price = {cov['nba_hist']['price_source_main']}; alt price = {cov['nba_hist']['price_source_alt']}.")
    L.append(f"- **Historical NFL (F1/F2):** {cov['nfl_hist']['n_rows']:,} main lines; seasons {cov['nfl_hist']['seasons']}; "
             f"R-1 avail {cov['nfl_hist']['r1_avail']:.1%}, R-2 avail {cov['nfl_hist']['r2_avail']:.1%}; source = {cov['nfl_hist']['price_source']}.")
    L.append(f"- **Historical NHL (F1/F2):** {cov['nhl_hist']['n_rows']:,} main lines; seasons {cov['nhl_hist']['seasons']}; "
             f"alt rungs available = {cov['nhl_hist']['alt_rungs_available']} ({cov['nhl_hist']['note']}).")
    fa = R["f3_audit"]
    L.append(f"- **F3 Dec-2026 real Kalshi:** quote_time_log files={fa.get('n_files')}, settled binary prop leg-sides={fa.get('n_leg_rows')}, "
             f"dates={fa.get('dates')} ({fa.get('n_dates_min','')}..), games={fa.get('games')}, by_sport={fa.get('by_sport')}, "
             f"DNP dropped={fa.get('n_dnp_dropped')}, scalar dropped={fa.get('n_scalar_dropped')}, Nov 28-29 excluded.")
    f3cov = R["f3_coverage_gate"]
    L.append(f"- **F3 panel coverage gate:** dates={f3cov['panel_dates']}, leg-sides={f3cov['panel_leg_sides']}, pass={f3cov['pass']} "
             f"(requires {f3cov['required']}). ET slate_date from game_start_utc/nba_box UTC->ET (no raw UTC [:10]); no real_kalshi_combos single-date join.")
    L.append(f"- **F3 eligible ladders (strict 50/50 main ask .42-.58 + R-1/R-2):** {sum(1 for _ in R.get('cells_f3', []))} cells; "
             f"see F3 table below. Shadow matched tickers={R['shadow']['audit'].get('matched_tickers')}, sim rows={R['shadow']['audit'].get('sim_rows')}, "
             f"nights={R['shadow']['audit'].get('nights')}.")
    L.append("- **CoS-064 Guardrails:** (1) no synthetic-ask ROI from translated_main_fair rows (historical is probability/bust/Brier-only; "
             "F3 real Kalshi asks with exact ceil fees); (2) ET slate_date joins + multi-date Dec-2026 F3; (3) shadow_quotes.db ?mode=ro "
             "fill-conditional maker adverse-selection sim; (4) prior-season calibrated p_cal only, game+date clustered 95% CIs (B=1000), BH/Holm.\n")

    L.append("## Pre-Registered Definitions\n")
    L.append("- **R0:** 50/50 main line YES (historical and F3 require closing YES price/fair in [0.42,0.58]); F3 rung nearest 0.50. "
             "**R-1:** lowered YES rung in ~[0.68/0.72, 0.86-0.90] nearest 0.80. **R-2:** lowered YES rung in ~[0.82/0.84, 0.96-0.97] nearest 0.90.")
    L.append("- **Conviction buckets (thresholds fit on training seasons/folds only):** MAIN_50_50 (all coinflip active), "
             "CONV_MODEL (main-line prior-mean cushion z >= train q80), CONV_PHYS (matchup/phys feature >= train q80: NBA dvp_stat, NFL wopr/carries ewm5 z), "
             "CONV_COMBO (both). F3 uses CONV_MODEL only (pre-tip team-defense feed beyond Dec-15 not available; model conviction from prior-season calibration).")
    L.append("- **Filters:** F = YES F_no_bust20 (prior_n >= min & last-20 min stat >= ceil(arm line)); R4 = SL_R4 cushion z>=1.2 & minutes/usage floor; "
             "FR = both. Active-rotation gate applied.")
    L.append("- **Calibration:** prior-season logistic p_cal per arm (logit B1, z_signed, prior_sd, prior_n, line, stat dummies). OOS tail Brier/log-loss vs closing B1. "
             "Fees: taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100.\n")

    L.append("## Historical F1 / F2 OOS Results\n")
    for sport in ["NBA", "NFL"]:
        L.append(f"### {sport}\n")
        for fold in ["F1", "F2"]:
            rows = [c for c in R["cells_hist"] if c["sport"] == sport and c["fold"] == fold]
            if not rows:
                L.append(f"_{fold}: no estimable cells._\n")
                continue
            L.append(f"**{fold}**\n")
            L.append("| Bucket | Arm | Filter | n | hit | mean_b1 | mean_p_cal | hit-B1 | bust80 | bust90 | dBrier vs B1 | dLL vs B1 | Brier CI(game) | LL CI(game) |")
            L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
            for c in sorted(rows, key=lambda x: (x["bucket"], x["arm"], x["filter"])):
                bg = c.get("brier_vs_B1_gid", {}); lg = c.get("ll_vs_B1_gid", {})
                L.append(f"| {c['bucket']} | {c['arm']} | {c['filter']} | {c['n']} | {fmt(c['hit'])} | {fmt(c['mean_b1'])} | "
                         f"{fmt(c['mean_p_cal'])} | {fmt(c['hit_minus_b1'])} | {fmt(c['bust80'])} | {fmt(c['bust90'])} | "
                         f"{fmt(c['dBrier_vs_B1'])} | {fmt(c['dLogLoss_vs_B1'])} | {bg.get('ci95')} | {lg.get('ci95')} |")
            L.append("")

    L.append("## F3 Dec-2026 Real Kalshi Asks (real ask + exact ceil fee)\n")
    if R["cells_f3"]:
        L.append("| Sport | Bucket | Arm | Filter | n | dates | mean_ask | mean_p_cal | hit | bust80 | bust90 | hit-ask | taker ROI ceil | ROI CI(game) | ROI CI(date) |")
        L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
        for c in sorted(R["cells_f3"], key=lambda x: (x["sport"], x["bucket"], x["arm"], x["filter"])):
            tg = c.get("taker_roi_gid", {}); td = c.get("taker_roi_date", {})
            L.append(f"| {c['sport']} | {c['bucket']} | {c['arm']} | {c['filter']} | {c['n']} | {c['n_dates']} | {fmt(c['mean_ask'])} | "
                     f"{fmt(c['mean_p_cal'])} | {fmt(c['hit'])} | {fmt(c['bust80'])} | {fmt(c['bust90'])} | {fmt(c['hit_minus_ask'])} | "
                     f"{fmt(c.get('taker_roi_ceil'))} | {tg.get('ci95')} | {td.get('ci95')} |")
    else:
        L.append("_No eligible near-50/50 main-line ladders with 2 lowered rungs in F3._")
    L.append("")

    L.append("## F3 Shadow Maker Simulation (`shadow_quotes.db` ?mode=ro)\n")
    sh = R["shadow"]
    for hkey, hval in sh.get("horizons", {}).items():
        if not isinstance(hval, dict):
            continue
        for style, sv in hval.items():
            if not isinstance(sv, dict) or "n_post" not in sv:
                continue
            L.append(f"- **{hkey} {style}:** n={sv.get('n_post')}, fill_rate={fmt(sv.get('fill_rate'))}, "
                     f"E[y|fill]={fmt(sv.get('ey_fill'))}, E[y|all]={fmt(sv.get('ey_all'))}, "
                     f"adverse_selection={fmt(sv.get('adverse_selection_gap'))}, maker_fee0_ROI={fmt(sv.get('maker_fee0_roi'))}, "
                     f"CI_gid={sv.get('maker_fee0_ci_gid')}, fill_model={sv.get('fill_model')}")
    L.append("")
    if sh.get("by_arm"):
        L.append("| Arm/Horizon/Style | n_post | n_fill | fill_rate | E[y|fill] | E[y|all] | adverse | maker ROI | CI(gid) |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for kk, vv in sorted(sh["by_arm"].items()):
            if "n_fill" not in vv:
                continue
            L.append(f"| {kk} | {vv.get('n_post')} | {vv.get('n_fill')} | {fmt(vv.get('fill_rate'))} | {fmt(vv.get('ey_fill'))} | "
                     f"{fmt(vv.get('ey_all'))} | {fmt(vv.get('adverse_selection_gap'))} | {fmt(vv.get('maker_fee0_roi'))} | {vv.get('maker_fee0_ci_gid')} |")
        L.append("")

    L.append("## Multiplicity & Gate\n")
    mu = R["multiplicity"]
    L.append(f"- Formal tests={mu['n_formal_tests']}, BH q<=0.05={mu['n_bh_le_0.05']}, Holm p<=0.05={mu['n_holm_le_0.05']}, "
             f"min BH q={fmt(mu['min_bh_q'])}, min Holm p={fmt(mu['min_holm_p'])}.")
    L.append(f"- Historical gate pairs evaluated={v['n_hist_gate_pairs']}, pass both F1&F2={v['n_hist_pass_pairs']}.")
    L.append(f"- F3 coverage gate pass={v['f3_coverage_gate']}; F3 taker-positive pass cells={sum(1 for x in v['f3_pass_flags'].values() if x.get('taker_positive'))}.")
    if v.get("edge_hits"):
        L.append(f"- Edge hits: {v['edge_hits']}")
    L.append(f"- **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}).\n")

    L.append("## Limitations & Hygiene\n")
    L.append("- NBA historical lowered alt rungs come from `fs_nba_base` translated implied fair (fair == ask, zero-vig). "
             "They are used for outcome, bust-rate, calibration/Brier/log-loss only; ZERO historical ROI claim is made from them. "
             "Real-ask ROI is evaluated only on F3 real Kalshi asks (NBA pts/reb/ast/tpm, NHL pts) with exact ceil fees.")
    L.append("- NFL historical low alt rungs are real-vig multi-book (`fs_nfl_contracts_features` alt_dir=low); no F3 NFL prop quotes/results exist in "
             "`quote_time_log`/`results.jsonl`, so NFL is historical-only and cannot enter the F3 ROI gate.")
    L.append("- Historical NHL has no lowered alt rungs in the verified read-only inputs; F3 KXNHLPTS ladders are sparse (rungs 1 point apart, often <3 rungs), "
             "likely few/no eligible ladders.")
    L.append("- F3 near-50/50 main-line ladders are sparse because Kalshi proprop strikes step coarsely (5 pts PTS, 2 pts AST/REB, 1 pt 3PT/NHL); "
             "eligible ladder count and per-cell n are reported honestly. F3 CONV_MODEL uses prior-season z_q80; team-defense physicality feed is not available for Dec 16-23.")
    L.append("- F_no_bust20/SL_R4 historical vmin20/vmax20 and prior mean/sd are rebuilt strictly causally from prior played games per pid/stat; F3 uses "
             "fs_nba_base + ET-converted nba_box (through Dec 22) and fs_nhl_dataset (through Dec 15, lagged for Dec 16-23).")
    L.append("- Read-only derived parquet/pkl/json + read-only SQLite `shadow_quotes.db` via `?mode=ro` only; no master.db/pm.db/snapshots.db/WAL/SHM touched; "
             "no odds_hist.db needed; no bets/APIs/secrets/live processes; no raw prediction dumps written; only script + compact JSON + MD.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"Wrote {MD_PATH}")


def append_master_findings(R):
    path = os.path.join(RUN, "MASTER_FINDINGS.md")
    marker = "FBQ-416 verified summary"
    try:
        txt = open(path).read()
    except Exception:
        txt = ""
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-416; skipping append")
        return
    v = R["verdict"]
    cov = R["coverage"]
    fa = R["f3_audit"]
    mu = R["multiplicity"]
    best = sorted([c for c in R["cells_f3"] if c["n"] >= 5], key=lambda c: -(c.get("taker_roi_ceil") or -9))[:3]
    best_txt = "; ".join(f"{c['sport']}|{c['bucket']}|{c['arm']}|{c['filter']} n={c['n']} ROI={fmt(c.get('taker_roi_ceil'))}" for c in best) or "none"
    lines = [
        f"## {marker} (2026-12-24)",
        f"1. **Verdict:** **{v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); R0 50/50 main-line conviction -> R-1/R-2 lowered YES alt-rung translation across NBA pts/reb/ast/tpm, NHL pts/sog, NFL rush/rec yds; F1/F2 walk-forward, F3 real Kalshi Dec-2026.",
        f"2. **Coverage:** hist NBA={cov['nba_hist']['n_rows']:,} (R-1 avail {cov['nba_hist']['r1_avail']:.1%}, R-2 {cov['nba_hist']['r2_avail']:.1%}; alt translated synthetic fair probability-only), NFL={cov['nfl_hist']['n_rows']:,} (real-vig low alts R-1 {cov['nfl_hist']['r1_avail']:.1%}, R-2 {cov['nfl_hist']['r2_avail']:.1%}), NHL hist={cov['nhl_hist']['n_rows']:,} (no alt rungs); F3 quotes files={fa.get('n_files')} settled leg-sides={fa.get('n_leg_rows')} dates={fa.get('dates')} games={fa.get('games')} by_sport={fa.get('by_sport')}, scalar={fa.get('n_scalar_dropped')}, Nov28-29 excluded, ET slate_date.",
        f"3. **OOS F1/F2:** gate pairs={v['n_hist_gate_pairs']}, pass both folds={v['n_hist_pass_pairs']}; cells tested: NBA/NFL MAIN_50_50 + CONV_MODEL/CONV_PHYS/CONV_COMBO x R0/R-1/R-2 x none/F/R4/FR (prior-season calibrated p_cal, game+date clustered B=1000, BH/Holm across {mu['n_formal_tests']} tests, min BH q={fmt(mu['min_bh_q'])}); no ROI claim from translated rows.",
        f"4. **F3 real asks & shadow:** coverage gate pass={v['f3_coverage_gate']} (panel {R['f3_coverage_gate']['panel_dates']} dates / {R['f3_coverage_gate']['panel_leg_sides']} legs); F3 cells={len(R['cells_f3'])}, best taker ceil ROI: {best_txt}; shadow matched tickers={R['shadow']['audit'].get('matched_tickers')} sim_rows={R['shadow']['audit'].get('sim_rows')} nights={R['shadow']['audit'].get('nights')}, maker_any_positive={v['maker_any_positive']}.",
        f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only derived parquet/pkl/json + shadow_quotes.db ?mode=ro only, no master.db/pm.db/snapshots.db/WAL/SHM, no raw prediction dumps, no bets/APIs/secrets/live processes, no git push.",
    ]
    with open(path, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
