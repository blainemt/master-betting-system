#!/usr/bin/env python3
"""Part 1: Independent F3 Validation & Overlap Audit of FBQ-399 (YES_VA95) and FBQ-409 (YES_ALT_BOTH vs NO_ORIG).

Strictly paper-only, zero live wiring, all DBs read-only (?mode=ro), memory-lean (<400MB RSS).
CoS-064 & CoS-065 guardrails:
  - Zero ROI claims from translated_main_fair (fair == ask) synthetic rows.
  - ET America/New_York slate_date joins for nba_box + quote_time_log + results.jsonl.
  - Exact Kalshi taker ceil fee ceil(7*ask*(1-ask))/100 (cont alongside), B=2000 game & date clustered CIs.
  - BH & Holm multiplicity adjustment.
  - shadow_quotes.db (?mode=ro) fill-conditional maker check.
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
import unicodedata
import zlib
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

REPO = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent
SNAP_GLOB = str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_PATH = REPO / "research/forward_tracker/results.jsonl"
NBA_BOX_GLOB = str(REPO / "data/raw/nba_box/*.json")
SHADOW_DB = REPO / "research/line_movement/shadow_logger/shadow_quotes.db"
FBQ399_JSON = REPO / "research/freebuff_runs/fbq399_cos065_empirical_99pct_structural_leg_filter.json"
FBQ409_JSON = REPO / "research/freebuff_runs/fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.json"
HIST_PARQUET = REPO / "research/freebuff_runs/fs_parlay_legs.parquet"
BASE_PARQUET = REPO / "research/freebuff_runs/fs_nba_base.parquet"
PLAYER_FEATS_PKL = REPO / "data/nba_factors/player_features.pkl"

ET = ZoneInfo("America/New_York")
SEED = 20261223
B_BOOT = 2000
SPREAD_MAX = 0.05
MTT_MIN = 5.0
BAD_MMDD = ("11-28", "11-29")
SERIES_TO_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STAT_IDX = {"pts": 0, "reb": 1, "ast": 2, "tpm": 3}
BANDS = [
    ("80_85", 0.80, 0.85, False),
    ("85_90", 0.85, 0.90, False),
    ("90_95", 0.90, 0.95, False),
    ("ge95", 0.95, 0.999, True),
    ("ge80", 0.80, 0.999, True),
]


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


def fee_maker_ceil(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64)
    return np.ceil(1.75 * p * (1.0 - p) - 1e-12) / 100.0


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


def eval_slice(df: pd.DataFrame, tag: str) -> dict:
    if len(df) == 0:
        return {"n": 0}
    ask = df["ask"].to_numpy(dtype=np.float64)
    y = df["y"].to_numpy(dtype=np.float64)
    cost_ceil = ask + fee_taker_ceil(ask)
    cost_cont = ask + fee_taker_cont(ask)
    pnl_ceil = y - cost_ceil
    pnl_cont = y - cost_cont
    g = df["game_key"].to_numpy()
    d = df["slate_date_et"].to_numpy()
    r_game = boot_ratio_ci(pnl_ceil, cost_ceil, g, f"{tag}|ceil|game")
    r_date = boot_ratio_ci(pnl_ceil, cost_ceil, d, f"{tag}|ceil|date")
    rc_game = boot_ratio_ci(pnl_cont, cost_cont, g, f"{tag}|cont|game")
    return {
        "n": int(len(df)),
        "games": int(df["game_key"].nunique()),
        "dates": int(df["slate_date_et"].nunique()),
        "mean_ask": float(ask.mean()),
        "hit": float(y.mean()),
        "bust": float(1.0 - y.mean()),
        "hit_minus_ask": float(y.mean() - ask.mean()),
        "roi_ceil": r_game["est"],
        "roi_ceil_game_ci": r_game["ci"],
        "roi_ceil_date_ci": r_date["ci"],
        "p_gt0_game": r_game["p_gt0"],
        "p_gt0_date": r_date["p_gt0"],
        "roi_cont": rc_game["est"],
        "roi_cont_game_ci": rc_game["ci"],
    }


def eval_bands(df: pd.DataFrame, prefix: str) -> dict:
    out = {}
    for bname, lo, hi, inc_hi in BANDS:
        if inc_hi:
            sub = df[(df["ask"] >= lo) & (df["ask"] <= hi)]
        else:
            sub = df[(df["ask"] >= lo) & (df["ask"] < hi)]
        out[bname] = eval_slice(sub, f"{prefix}|{bname}")
    return out


def parse_nba_box_et() -> tuple[pd.DataFrame, dict[str, str]]:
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
                    def fnum(k):
                        try:
                            return float(st.get(k, 0))
                        except Exception:
                            return np.nan
                    tpt = str(st.get("3PT", "0-0"))
                    tpm = np.nan
                    if "-" in tpt:
                        try:
                            tpm = float(tpt.split("-")[0])
                        except Exception:
                            pass
                    rows.append({
                        "gid": gid, "pid": pid, "date": dt_et, "dnp": int(dnp),
                        "min": 0.0 if dnp else mins,
                        "pts": np.nan if dnp else fnum("PTS"),
                        "reb": np.nan if dnp else fnum("REB"),
                        "ast": np.nan if dnp else fnum("AST"),
                        "tpm": np.nan if dnp else tpm,
                    })
    return pd.DataFrame(rows), name_to_pid


def load_causal_history():
    cols = ["gid", "pid", "date", "dnp", "min", "pts", "reb", "ast", "tpm"]
    pf = pickle.load(open(PLAYER_FEATS_PKL, "rb"))[cols].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)
    box_et, name_to_pid = parse_nba_box_et()
    base = pq.read_table(BASE_PARQUET, columns=["pid", "player"]).to_pandas()
    for nn, pid in zip(base["player"].map(norm_name), base["pid"].astype(str)):
        name_to_pid.setdefault(nn, pid)
    del base
    all_p = pd.concat([pf[cols], box_et[cols]], ignore_index=True)
    all_p = all_p.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    del pf
    gc.collect()

    # Build played set on (pid, date) from box_et for played-only filter
    played_set = set(zip(box_et.loc[box_et["dnp"] == 0, "pid"], box_et.loc[box_et["dnp"] == 0, "date"]))
    dnp_set = set(zip(box_et.loc[box_et["dnp"] == 1, "pid"], box_et.loc[box_et["dnp"] == 1, "date"]))

    # Compact per-pid arrays
    hist = {}
    date_ord = pd.to_datetime(all_p["date"]).map(datetime.toordinal).to_numpy(dtype=np.int32)
    pids = all_p["pid"].to_numpy()
    dnp = all_p["dnp"].to_numpy(dtype=np.int8)
    mins = all_p["min"].to_numpy(dtype=np.float32)
    stats = [all_p[s].to_numpy(dtype=np.float32) for s in ("pts", "reb", "ast", "tpm")]
    changes = np.flatnonzero(pids[1:] != pids[:-1]) + 1
    starts = np.concatenate([[0], changes])
    ends = np.concatenate([changes, [len(pids)]])
    for s, e in zip(starts, ends):
        pid = str(pids[s])
        played = (dnp[s:e] == 0) & np.isfinite(mins[s:e]) & (mins[s:e] > 0)
        if played.any():
            hist[pid] = {
                "d_pl": date_ord[s:e][played],
                "min": mins[s:e][played],
                "stats": tuple(x[s:e][played] for x in stats),
            }
    del all_p, box_et
    gc.collect()
    return hist, name_to_pid, played_set, dnp_set


def load_results() -> dict:
    res = {}
    with open(RESULTS_PATH) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            tk = d.get("ticker")
            r = d.get("result")
            if tk and r in ("yes", "no"):
                res[tk] = 1 if r == "yes" else 0
    return res


def load_f3_nba_panel(res_map: dict, hist: dict, name_to_pid: dict, dnp_set: set) -> pd.DataFrame:
    use_cols = [
        "snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
        "minutes_to_tip", "yes_bid", "yes_ask", "no_bid", "no_ask", "player"
    ]
    snaps = sorted(glob.glob(SNAP_GLOB))
    chunks = []
    for fp in snaps:
        df = pd.read_parquet(fp, columns=use_cols)
        df = df[df["series"].isin(SERIES_TO_STAT.keys())]
        if len(df) == 0:
            continue
        df = df[df["ticker"].isin(res_map)]
        if len(df) == 0:
            continue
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
    # Exclude confirmed DNPs
    is_dnp = [((p, d) in dnp_set) for p, d in zip(raw["pid"], raw["slate_date_et"])]
    n_dnp = int(sum(is_dnp))
    raw = raw[~np.array(is_dnp, dtype=bool)].copy()

    raw["stat"] = raw["series"].map(SERIES_TO_STAT)
    raw["y_yes"] = raw["ticker"].map(res_map).astype(int)
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw["thr"] = np.ceil(raw["line"].to_numpy(dtype=np.float64) - 1e-9)
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        v = pd.to_numeric(raw[c], errors="coerce")
        if v.max() > 1.5:
            v = v / 100.0
        raw[c] = v

    sides = []
    for side_yes, ask_col, bid_col in [(1, "yes_ask", "yes_bid"), (0, "no_ask", "no_bid")]:
        s = raw.copy()
        s["side_yes"] = side_yes
        s["side"] = "yes" if side_yes == 1 else "no"
        s["ask"] = s[ask_col]
        s["bid"] = s[bid_col]
        s["spread"] = s["ask"] - s["bid"]
        s["mid"] = 0.5 * (s["ask"] + s["bid"])
        s["y"] = s["y_yes"] if side_yes == 1 else (1 - s["y_yes"])
        s = s[
            np.isfinite(s["ask"]) & np.isfinite(s["bid"]) &
            (s["ask"] > 0.01) & (s["ask"] < 0.995) &
            (s["spread"] >= 0.0) & (s["spread"] <= SPREAD_MAX + 1e-9)
        ]
        s = s.drop(columns=["yes_bid", "yes_ask", "no_bid", "no_ask"], errors="ignore")
        sides.append(s)
    legs = pd.concat(sides, ignore_index=True)
    del raw, sides
    gc.collect()

    # Strictly causal features matching shadow_logger.py (CoS-065) AND fbq409
    n = len(legs)
    prior_n = np.zeros(n, dtype=np.int32)
    prior_min_l20 = np.full(n, np.nan)
    prior_mean_l20 = np.full(n, np.nan)
    prior_sd_l20 = np.full(n, np.nan)
    ever_busted_20 = np.full(n, np.nan)
    # Also rolling-30 for FBQ-409 exact check
    prior_min_l30 = np.full(n, np.nan)
    prior_mean_l30 = np.full(n, np.nan)
    prior_sd_l30 = np.full(n, np.nan)

    pids = legs["pid"].to_numpy()
    dords = pd.to_datetime(legs["slate_date_et"]).map(datetime.toordinal).to_numpy()
    stats = legs["stat"].to_numpy()
    Ks = legs["thr"].to_numpy(dtype=np.float64)
    sy = legs["side_yes"].to_numpy(dtype=np.int32)

    for i in range(n):
        h = hist.get(pids[i])
        if h is None:
            continue
        idx = int(np.searchsorted(h["d_pl"], int(dords[i]), side="left"))
        if idx <= 0:
            continue
        prior_n[i] = idx
        s_all = h["stats"][STAT_IDX[stats[i]]][:idx]
        s20 = s_all[max(0, idx - 20):idx]
        m20 = h["min"][max(0, idx - 20):idx]
        prior_mean_l20[i] = float(s20.mean())
        prior_sd_l20[i] = max(float(s20.std(ddof=0)) if len(s20) >= 2 else 0.5, 0.1)
        prior_min_l20[i] = float(m20.mean())
        if np.isfinite(Ks[i]):
            bust20 = (s20 < Ks[i]) if sy[i] == 1 else (s20 >= Ks[i])
            ever_busted_20[i] = 1.0 if bool(bust20.any()) else 0.0
        s30 = s_all[max(0, idx - 30):idx]
        m30 = h["min"][max(0, idx - 30):idx]
        prior_mean_l30[i] = float(s30.mean())
        prior_sd_l30[i] = max(float(s30.std(ddof=0)) if len(s30) >= 2 else 0.5, 0.1)
        prior_min_l30[i] = float(m30.mean())

    legs["prior_n"] = prior_n
    legs["prior_min_l20"] = prior_min_l20
    legs["prior_mean_l20"] = prior_mean_l20
    legs["prior_sd_l20"] = prior_sd_l20
    legs["ever_busted_20"] = ever_busted_20
    legs["keep_f_nobust20"] = (prior_n >= 10) & np.isfinite(ever_busted_20) & (ever_busted_20 == 0.0)
    # CoS-065 exact SL_R4_OVERDISP_CUSHION (YES):
    denom20 = np.maximum(np.nan_to_num(prior_sd_l20, nan=0.5), 0.5)
    ex_yes_cos = (((np.nan_to_num(prior_mean_l20, nan=0.0) - legs["line"].to_numpy()) / denom20) < 1.2) | (np.nan_to_num(prior_min_l20, nan=0.0) < 24.0)
    legs["keep_sl_r4_yes"] = ~ex_yes_cos
    # FBQ-409 exact cushion_yes (rolling-30, min>=20, z>=1.2):
    denom30 = np.maximum(np.nan_to_num(prior_sd_l30, nan=0.5), 0.5)
    legs["fbq409_r4_yes"] = (((np.nan_to_num(prior_mean_l30, nan=0.0) - legs["line"].to_numpy()) / denom30) >= 1.2) & (np.nan_to_num(prior_min_l30, nan=0.0) >= 20.0)
    legs["active"] = (prior_n >= 10) & (np.nan_to_num(prior_min_l20, nan=0.0) >= 20.0)
    legs.attrs["n_dnp_excluded"] = n_dnp
    return legs


def run_shadow_maker_sim(tickers_by_arm: dict[str, pd.DataFrame]) -> dict:
    if not SHADOW_DB.exists():
        return {"available": False}
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    all_tks = set()
    for df in tickers_by_arm.values():
        if len(df):
            all_tks.update(df["ticker"].unique().tolist())
    tks_list = sorted(all_tks)
    tid_map = {}
    for i in range(0, len(tks_list), 500):
        chunk = tks_list[i:i+500]
        ph = ",".join(["?"] * len(chunk))
        rows = con.execute(f"SELECT tid, ticker, tip_ts FROM meta_ticker WHERE ticker IN ({ph})", chunk).fetchall()
        for tid, tk, tip_ts in rows:
            tid_map[tk] = (tid, tip_ts)

    tids = [v[0] for v in tid_map.values()]
    quote_stats = {}
    tid_to_tk = {v[0]: (k, v[1]) for k, v in tid_map.items()}
    for i in range(0, len(tids), 300):
        chunk = tids[i:i+300]
        ph = ",".join(["?"] * len(chunk))
        rows = con.execute(
            f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes WHERE tid IN ({ph}) ORDER BY tid, ts",
            chunk,
        ).fetchall()
        by_tid = defaultdict(list)
        for r in rows:
            by_tid[r[0]].append(r)
        for tid, qrows in by_tid.items():
            tk, tip_ts = tid_to_tk[tid]
            pre = [r for r in qrows if tip_ts is None or r[1] <= tip_ts - 60]
            if len(pre) < 2:
                continue
            anchor_ts = (tip_ts - 3600) if tip_ts else pre[0][1]
            idx0 = 0
            for j, r in enumerate(pre):
                if r[1] >= anchor_ts:
                    idx0 = j
                    break
            if idx0 >= len(pre) - 1:
                continue
            _, _, yb0, ya0, nb0, na0 = pre[idx0]
            fut = pre[idx0 + 1:]
            def norm_p(x):
                if x is None:
                    return np.nan
                x = float(x)
                return x / 100.0 if x > 1.5 else x
            yb0, ya0, nb0, na0 = norm_p(yb0), norm_p(ya0), norm_p(nb0), norm_p(na0)
            fut_ya = [norm_p(r[3]) for r in fut if r[3] is not None]
            fut_na = [norm_p(r[5]) for r in fut if r[5] is not None]
            quote_stats[tk] = {
                "yb0": yb0, "ya0": ya0, "nb0": nb0, "na0": na0,
                "min_fut_ya": min(fut_ya) if fut_ya else np.nan,
                "min_fut_na": min(fut_na) if fut_na else np.nan,
            }
    con.close()

    out = {}
    for arm_name, df in tickers_by_arm.items():
        if len(df) == 0:
            out[arm_name] = {"n_matched": 0}
            continue
        rows = []
        for _, r in df.iterrows():
            qs = quote_stats.get(r["ticker"])
            if qs is None:
                continue
            if int(r["side_yes"]) == 1:
                b0, a0, mfa = qs["yb0"], qs["ya0"], qs["min_fut_ya"]
            else:
                b0, a0, mfa = qs["nb0"], qs["na0"], qs["min_fut_na"]
            if not (np.isfinite(b0) and np.isfinite(a0) and np.isfinite(mfa) and 0.01 < b0 < a0 < 0.995):
                continue
            p_pass = b0
            p_pen = min(b0 + 0.01, a0 - 0.01)
            rows.append({
                "y": float(r["y"]),
                "p_pass": p_pass, "fill_pass": bool(mfa <= p_pass + 1e-9),
                "p_pen": p_pen, "fill_pen": bool(mfa <= p_pen + 1e-9),
            })
        if not rows:
            out[arm_name] = {"n_matched": 0}
            continue
        rdf = pd.DataFrame(rows)
        e_all = float(rdf["y"].mean())
        def summ(pcol, fcol):
            f = rdf[rdf[fcol]]
            nf = len(f)
            if nf == 0:
                return {"n_fill": 0, "fill_rate": 0.0}
            ey = float(f["y"].mean())
            p = f[pcol].to_numpy(dtype=np.float64)
            y = f["y"].to_numpy(dtype=np.float64)
            c0 = p
            cm = p + fee_maker_ceil(p)
            return {
                "n_fill": int(nf),
                "fill_rate": float(nf / len(rdf)),
                "e_y_fill": ey,
                "adverse_sel_pp": float((ey - e_all) * 100.0),
                "mean_fill_price": float(p.mean()),
                "roi_fee0": float((y - c0).sum() / c0.sum()),
                "roi_maker_ceil": float((y - cm).sum() / cm.sum()),
            }
        out[arm_name] = {
            "n_matched": int(len(rdf)),
            "e_y_all": e_all,
            "passive_bid": summ("p_pass", "fill_pass"),
            "penny_plus1c": summ("p_pen", "fill_pen"),
        }
    return {"available": True, "arms": out}


def main():
    print(f"[start] RSS={rss_mb():.1f} MB", flush=True)
    hist, name_to_pid, played_set, dnp_set = load_causal_history()
    res_map = load_results()
    legs = load_f3_nba_panel(res_map, hist, name_to_pid, dnp_set)
    print(f"[panel] F3 NBA legs={len(legs)} dates={legs['slate_date_et'].nunique()} games={legs['game_key'].nunique()} active={int(legs['active'].sum())} RSS={rss_mb():.1f} MB", flush=True)

    # Fit causal Venn-Abers (FBQ-399 YES_VA95) strictly on real-vig hist NBA legs (translated_main_fair excluded)
    hcols = ["date", "gid", "sport", "side", "line", "ask", "fair", "hit", "price_source"]
    avail = pq.read_schema(HIST_PARQUET).names
    hdf = pd.read_parquet(HIST_PARQUET, columns=[c for c in hcols if c in avail])
    n_tmf = int((hdf["price_source"] == "translated_main_fair").sum()) if "price_source" in hdf.columns else 0
    if "price_source" in hdf.columns:
        hdf = hdf[hdf["price_source"] != "translated_main_fair"]
    if "sport" in hdf.columns:
        hdf = hdf[hdf["sport"].astype(str).str.upper() == "NBA"]
    hdf = hdf[np.isfinite(hdf["ask"]) & np.isfinite(hdf["hit"]) & (hdf["ask"] > 0.02) & (hdf["ask"] < 0.995)]
    hdf["side_yes"] = hdf["side"].astype(str).str.lower().isin(["yes", "over"]).astype(int)
    hkey = (hdf["gid"].astype(str) + "|" + hdf["side"].astype(str) + "|" + hdf["line"].astype(str)).map(
        lambda s: zlib.crc32(s.encode("utf-8")) % 100
    ).to_numpy()
    tr_p = hdf[hkey >= 30]
    tr_c = hdf[hkey < 30]
    def feat_mat(d):
        p = np.clip(d["ask"].to_numpy(dtype=np.float64), 1e-4, 1 - 1e-4)
        return np.column_stack([np.log(p / (1.0 - p)), d["side_yes"].to_numpy(dtype=np.float64)])
    clf = LogisticRegression(C=1.0, max_iter=1000)
    clf.fit(feat_mat(tr_p), tr_p["hit"].to_numpy(int))
    s_cal = np.clip(clf.predict_proba(feat_mat(tr_c))[:, 1], 1e-6, 1 - 1e-6)
    y_cal = tr_c["hit"].to_numpy(float)
    s_test = np.clip(clf.predict_proba(feat_mat(legs))[:, 1], 1e-6, 1 - 1e-6)
    grid = np.round(s_test, 2)
    lo_map = {}
    for s in np.unique(grid):
        iso0 = IsotonicRegression(increasing=True, out_of_bounds="clip").fit(np.append(s_cal, s), np.append(y_cal, 0.0))
        iso1 = IsotonicRegression(increasing=True, out_of_bounds="clip").fit(np.append(s_cal, s), np.append(y_cal, 1.0))
        lo_map[s] = min(float(iso0.predict([s])[0]), float(iso1.predict([s])[0]))
    legs["va_plow"] = np.array([lo_map[g] for g in grid], dtype=np.float64)
    va_audit = {
        "hist_translated_main_fair_excluded": n_tmf,
        "hist_nba_real_vig_n": int(len(hdf)),
        "yes_va95_n_ge80": int(((legs["side_yes"] == 1) & (legs["ask"] >= 0.80) & (legs["va_plow"] >= 0.95)).sum()),
        "yes_va95_min_ask": float(legs.loc[(legs["side_yes"] == 1) & (legs["va_plow"] >= 0.95), "ask"].min()) if ((legs["side_yes"] == 1) & (legs["va_plow"] >= 0.95)).any() else None,
    }
    del hdf, tr_p, tr_c
    gc.collect()

    base_yes = legs[(legs["side_yes"] == 1) & (legs["ask"] >= 0.80)].copy()
    yes_va95 = base_yes[base_yes["va_plow"] >= 0.95].copy()
    arm1_yes_fnb = base_yes[base_yes["keep_f_nobust20"]].copy()

    # Side-flip matching
    act = legs[legs["active"]].copy()
    keys = ["slate_date_et", "game_key", "pid", "stat"]

    def build_flip(no_lo, no_hi, yes_lo, yes_hi, r4_col):
        no_base = act[(act["side_yes"] == 0) & (act["ask"] >= no_lo) & (act["ask"] <= no_hi)].copy()
        no_base["_d"] = (no_base["ask"] - 0.87).abs()
        no_base = no_base.sort_values(keys + ["_d", "ask", "thr"]).drop_duplicates(keys, keep="first")

        yes_pool = act[(act["side_yes"] == 1) & (act["ask"] >= yes_lo) & (act["ask"] <= yes_hi)].copy()
        cand = no_base[keys + ["thr", "ticker", "ask", "y"]].rename(
            columns={"thr": "base_no_thr", "ticker": "base_no_ticker", "ask": "base_no_ask", "y": "base_no_y"}
        ).merge(yes_pool, on=keys, how="inner")
        cand = cand[cand["thr"] < cand["base_no_thr"]].copy()
        cand["_d90"] = (cand["ask"] - 0.90).abs()

        def pick(mask):
            c = cand[mask].copy()
            if len(c) == 0:
                return c
            return c.sort_values(keys + ["thr", "_d90", "ask"], ascending=[True, True, True, True, False, True, True]).drop_duplicates(keys, keep="first")

        return {
            "no_base": no_base,
            "yes_base": pick(np.ones(len(cand), dtype=bool)),
            "yes_f": pick(cand["keep_f_nobust20"].to_numpy(bool)),
            "yes_r4": pick(cand[r4_col].to_numpy(bool)),
            "yes_both": pick((cand["keep_f_nobust20"] & cand[r4_col]).to_numpy(bool)),
        }

    cos065_flip = build_flip(0.80, 0.92, 0.80, 0.92, "keep_sl_r4_yes")
    fbq409_flip = build_flip(0.80, 0.94, 0.80, 0.96, "fbq409_r4_yes")

    tk_a2 = set(cos065_flip["yes_f"]["ticker"])
    tk_a3 = set(cos065_flip["yes_r4"]["ticker"])
    tk_a2_and_a3 = tk_a2 & tk_a3
    tk_a2_or_a3 = tk_a2 | tk_a3
    tk_409_both = set(fbq409_flip["yes_both"]["ticker"])
    tk_arm1 = set(arm1_yes_fnb["ticker"])
    tk_va95 = set(yes_va95["ticker"])

    def overlap_stats(a: set, b: set) -> dict:
        inter = len(a & b)
        union = len(a | b)
        return {
            "n_a": len(a), "n_b": len(b), "intersection": inter,
            "jaccard": float(inter / union) if union else 0.0,
            "pct_a_in_b": float(inter / len(a)) if a else 0.0,
            "pct_b_in_a": float(inter / len(b)) if b else 0.0,
        }

    overlaps = {
        "fbq409_both_vs_cos065_A2": overlap_stats(tk_409_both, tk_a2),
        "fbq409_both_vs_cos065_A3": overlap_stats(tk_409_both, tk_a3),
        "fbq409_both_vs_cos065_A2_inter_A3": overlap_stats(tk_409_both, tk_a2_and_a3),
        "fbq409_both_vs_cos065_A2_union_A3": overlap_stats(tk_409_both, tk_a2_or_a3),
        "fbq409_both_vs_cos065_Arm1_Fnb20": overlap_stats(tk_409_both, tk_arm1),
        "fbq399_va95_vs_cos065_Arm1_Fnb20": overlap_stats(tk_va95, tk_arm1),
        "fbq399_va95_vs_fbq409_both": overlap_stats(tk_va95, tk_409_both),
    }

    df_409_both = fbq409_flip["yes_both"]
    df_409_inc = df_409_both[~df_409_both["ticker"].isin(tk_a2_or_a3)].copy()
    df_409_in_80_92 = df_409_both[df_409_both["ask"] <= 0.92].copy()
    df_409_in_92_96 = df_409_both[df_409_both["ask"] > 0.92].copy()

    def paired_diff(df_alt: pd.DataFrame, tag: str) -> dict:
        if len(df_alt) == 0:
            return {"n": 0}
        y_alt = df_alt["y"].to_numpy(dtype=np.float64)
        a_alt = df_alt["ask"].to_numpy(dtype=np.float64)
        c_alt = a_alt + fee_taker_ceil(a_alt)
        y_no = df_alt["base_no_y"].to_numpy(dtype=np.float64)
        a_no = df_alt["base_no_ask"].to_numpy(dtype=np.float64)
        c_no = a_no + fee_taker_ceil(a_no)
        dbust = y_no - y_alt
        droi = (y_alt - c_alt) / c_alt - (y_no - c_no) / c_no
        g = df_alt["game_key"].to_numpy()
        d = df_alt["slate_date_et"].to_numpy()
        return {
            "n": int(len(df_alt)),
            "alt_hit": float(y_alt.mean()), "no_hit": float(y_no.mean()),
            "alt_ask": float(a_alt.mean()), "no_ask": float(a_no.mean()),
            "dbust_game": boot_mean_ci(dbust, g, f"{tag}|dbust|g"),
            "dbust_date": boot_mean_ci(dbust, d, f"{tag}|dbust|d"),
            "droi_game": boot_mean_ci(droi, g, f"{tag}|droi|g"),
            "droi_date": boot_mean_ci(droi, d, f"{tag}|droi|d"),
        }

    arms_eval = {
        "BASE_YES_ge80": eval_bands(base_yes, "BASE_YES"),
        "FBQ399_YES_VA95": eval_bands(yes_va95, "YES_VA95"),
        "COS065_ARM1_YES_FNB20": eval_bands(arm1_yes_fnb, "ARM1_FNB20"),
        "COS065_C_BASE_NO_80_92": eval_bands(cos065_flip["no_base"], "COS065_NO"),
        "COS065_A2_FLIP_YES_FNB20": eval_bands(cos065_flip["yes_f"], "COS065_A2"),
        "COS065_A3_FLIP_YES_R4": eval_bands(cos065_flip["yes_r4"], "COS065_A3"),
        "FBQ409_NO_ORIG_80_94": eval_bands(fbq409_flip["no_base"], "FBQ409_NO"),
        "FBQ409_YES_ALT_BOTH_80_96": eval_bands(df_409_both, "FBQ409_BOTH"),
        "FBQ409_YES_ALT_BOTH_80_92_subset": eval_slice(df_409_in_80_92, "FBQ409_BOTH_80_92"),
        "FBQ409_YES_ALT_BOTH_92_96_incremental": eval_slice(df_409_in_92_96, "FBQ409_BOTH_92_96"),
        "FBQ409_YES_ALT_BOTH_not_in_A2_or_A3": eval_slice(df_409_inc, "FBQ409_INC"),
    }

    paired_eval = {
        "FBQ409_YES_ALT_BOTH_vs_NO_ORIG": paired_diff(df_409_both, "FBQ409_BOTH_vs_NO"),
        "COS065_A2_vs_NO_BASE": paired_diff(cos065_flip["yes_f"], "COS065_A2_vs_NO"),
        "COS065_A3_vs_NO_BASE": paired_diff(cos065_flip["yes_r4"], "COS065_A3_vs_NO"),
    }

    test_keys, test_p_game, test_p_date = [], [], []
    for aname in ["FBQ399_YES_VA95", "FBQ409_YES_ALT_BOTH_80_96", "COS065_ARM1_YES_FNB20", "COS065_A2_FLIP_YES_FNB20", "COS065_A3_FLIP_YES_R4"]:
        for bname in ["80_85", "85_90", "90_95", "ge95", "ge80"]:
            cell = arms_eval[aname][bname]
            if cell.get("n", 0) >= 10 and cell.get("p_gt0_game") is not None:
                test_keys.append(f"{aname}|{bname}")
                test_p_game.append(cell["p_gt0_game"])
                test_p_date.append(cell["p_gt0_date"])
    q_bh_g, q_holm_g = bh_holm(test_p_game)
    q_bh_d, q_holm_d = bh_holm(test_p_date)
    multiplicity = [
        {"cell": k, "p_game": pg, "q_bh_game": qbg, "q_holm_game": qhg, "p_date": pd_, "q_bh_date": qbd, "q_holm_date": qhd}
        for k, pg, qbg, qhg, pd_, qbd, qhd in zip(test_keys, test_p_game, q_bh_g, q_holm_g, test_p_date, q_bh_d, q_holm_d)
    ]

    shadow_sim = run_shadow_maker_sim({
        "FBQ399_YES_VA95": yes_va95,
        "FBQ409_YES_ALT_BOTH": df_409_both,
        "FBQ409_NO_ORIG": fbq409_flip["no_base"],
        "COS065_ARM1_YES_FNB20": arm1_yes_fnb,
        "COS065_A2_FLIP_YES_FNB20": cos065_flip["yes_f"],
        "COS065_A3_FLIP_YES_R4": cos065_flip["yes_r4"],
    })

    out = {
        "meta": {
            "f3_nba_legs": int(len(legs)),
            "f3_nba_dates": int(legs["slate_date_et"].nunique()),
            "f3_nba_games": int(legs["game_key"].nunique()),
            "n_dnp_excluded": int(legs.attrs.get("n_dnp_excluded", 0)),
            "date_min_et": str(legs["slate_date_et"].min()),
            "date_max_et": str(legs["slate_date_et"].max()),
            "B_boot": B_BOOT,
            "peak_rss_mb": round(rss_mb(), 1),
        },
        "va_audit": va_audit,
        "va95_ask_quantiles": {str(q): float(np.quantile(yes_va95["ask"], q)) for q in [0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0]} if len(yes_va95) else {},
        "overlaps": overlaps,
        "arms_eval": arms_eval,
        "paired_eval": paired_eval,
        "multiplicity": multiplicity,
        "shadow_maker_sim": shadow_sim,
    }
    out_path = OUT_DIR / "part1_results.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"[done] wrote {out_path} peak_rss={rss_mb():.1f} MB", flush=True)


if __name__ == "__main__":
    main()
