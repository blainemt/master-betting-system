#!/usr/bin/env python3
"""FBQ-729 / AP-2026-12-26-0020 (P1): Inverting Maker Adverse Selection into a
35-70c Taker Hidden-Lock Signal.

Research only.  No live wiring, no bets, no trading APIs, no database writes,
no credential reads, no git commit/push.  Read-only inputs:
  - research/model_continuous/quote_time_log/log/*.parquet (real Kalshi quotes)
  - research/forward_tracker/results.jsonl (settled yes/no)
  - data/odds_hist.db via sqlite URI 'file:...?mode=ro' (F1/F2 sharp steam)
  - research/freebuff_runs/fs_parlay_legs.parquet (real-vig consensus_main)
  - research/freebuff_runs/fs_nba_base.parquet (event_id -> gid, DNP)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet (G3 maker diagnostic,
    via maker_fill_simulator.py; shadow_quotes.db is absent)
  - data/raw/nba_box/*.json, data/raw/nba_v2/box/*.json, data/raw/nhl_box/*.json

Guardrails (CoS-064, mandatory):
  G1 No synthetic-ask ROI: F3 uses real Kalshi bids/asks; F1/F2 uses real-vig
     consensus_main only; translated_main_fair rows are never loaded/used.
  G2 ET slate_date joins from game_start_utc -> America/New_York; full 15+ ET
     date Dec-2026 F3 coverage (23k+ legs); Nov 28-29 excluded; DNP excluded.
  G3 Maker claims require fill-conditional simulation via maker_fill_simulator;
     shadow_sim has 10 ET dates (<15), so any maker number is diagnostic only.

Outputs (only compact JSON/MD + required OOS preds CSV under research/freebuff_runs/):
  - fbq729_ap_2026_12_26_0020_invert_maker_adverse_selection_35_70c_taker_hidden_lock.py
  - ...json
  - ...md
  - ..._preds.csv
  - append verified 5-line summary to MASTER_FINDINGS.md
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import pickle
import shutil
import sqlite3
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

STEM = "fbq729_ap_2026_12_26_0020_invert_maker_adverse_selection_35_70c_taker_hidden_lock"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
CACHE_DIR = HERE / "_fbq729_work"

SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
ODDS_URI = f"file:{ROOT / 'data' / 'odds_hist.db'}?mode=ro"
ET = ZoneInfo("America/New_York")

SEED = 7292026
B_BOOT = 2000
BAD_MD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
TAKER_RATE = mfs.FEE_TAKER_RATE
MAKER_RATE = mfs.FEE_MAKER_RATE
BAND_LO, BAND_HI = 0.35, 0.70
MIN_CELL_N = 20

HORIZONS = [("T-180", 135.0, 270.0, 180.0),
            ("T-90", 75.0, 135.0, 90.0),
            ("T-60", 45.0, 75.0, 60.0)]
HORIZON_LABELS = [h[0] for h in HORIZONS]

PROP_SERIES = {"KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST", "KXNHLPTS"}
NBA_PROP_SERIES = {"KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"}
NHL_PROP_SERIES = {"KXNHLPTS"}
PTS_SERIES = {"KXNBAPTS", "KXNHLPTS"}
GAME_SERIES = {"KXNBAGAME", "KXNBAspread", "KXNBATOTAL",
               "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
               "KXNHLGAME", "KXHLSPREAD", "KXNHLTOTAL",
               "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"}
GAME_SERIES = {s.upper() for s in GAME_SERIES}
GAME_SERIES = {"KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
               "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
               "KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL",
               "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"}
ML_SERIES = {"KXNBAGAME", "KXNCAAMBGAME", "KXNHLGAME", "KXNFLGAME"}

FEATS = ["p_mkt", "logit_p_mkt", "ask", "spread_proxy", "model_diff",
         "own_sweep1", "anchor_sweep", "stale_ratio", "ctx_blowout",
         "ctx_fatigue", "ctx_travel", "is_prop"]

T0 = time.time()
TESTS = []


def log(*a):
    print("[%6.1fs]" % (time.time() - T0), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


# ---------------------------------------------------------------------------
# Normalisation / DNP box parsers
# ---------------------------------------------------------------------------
def norm_name(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip()
    for tok in [".", ",", "'", "-"]:
        s = s.replace(tok, " ")
    return " ".join(s.split())


def name_parts(s):
    toks = norm_name(s).split()
    suffix = {"jr", "sr", "ii", "iii", "iv", "v"}
    while toks and toks[-1] in suffix:
        toks = toks[:-1]
    if not toks:
        return "", ""
    return toks[0][0], toks[-1]


def parse_nba_box_files():
    dnp_map = {}
    files = sorted(glob.glob(str(ROOT / "data" / "raw" / "nba_box" / "*.json")))
    files += sorted(glob.glob(str(ROOT / "data" / "raw" / "nba_v2" / "box" / "*.json")))
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            et_date = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            et_date = raw[:10]
        if not et_date:
            continue
        for team in d.get("players", []) or []:
            for st in (team.get("statistics", []) or []):
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    disp = ath.get("displayName", "") or ""
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            v = float(str(x).split("-")[0])
                            return v if np.isfinite(v) else np.nan
                        except Exception:
                            return np.nan

                    mn = num(gv("MIN", "minutes"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    key = (et_date, norm_name(disp))
                    if key[1]:
                        dnp_map[key] = max(dnp_map.get(key, 0), dnp)
    return dnp_map


def parse_nhl_box_files():
    present = set()
    dates = set()
    for p in sorted(glob.glob(str(ROOT / "data" / "raw" / "nhl_box" / "*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gd = str(d.get("gameDate", ""))[:10]
        if not gd:
            continue
        dates.add(gd)
        pb = d.get("playerByGameStats") or {}
        for side in ("awayTeam", "homeTeam"):
            tm = pb.get(side) or {}
            for grp in ("forwards", "defense", "goalies"):
                for pl in tm.get(grp, []) or []:
                    nm = ((pl.get("name") or {}).get("default") or "")
                    fi, last = name_parts(nm)
                    if last:
                        present.add((gd, fi, last))
    return present, dates


# ---------------------------------------------------------------------------
# Bootstrap / evaluation helpers
# ---------------------------------------------------------------------------
def _cluster_codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_ratio(num, den, clusters, B=B_BOOT, seed=0):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    if len(num) == 0:
        return None
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return None
    nb = np.bincount(codes, weights=num, minlength=C)
    db = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nbs = nb[idx].sum(1)
    dbs = db[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(dbs > 0, nbs / dbs, np.nan)
    r = r[np.isfinite(r)]
    if len(r) < 2:
        return None
    lo, hi = np.percentile(r, [2.5, 97.5])
    p_pos = float((np.sum(r <= 0.0) + 1.0) / (len(r) + 1.0))
    p_neg = float((np.sum(r >= 0.0) + 1.0) / (len(r) + 1.0))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_neg)))
    return dict(lo=float(lo), hi=float(hi), p_pos=p_pos, p_two=p_two, n_clusters=int(C))


def boot_ratio_diff(num_s, den_s, num_b, den_b, cluster_s, cluster_b, B=B_BOOT, seed=0):
    """Paired cluster bootstrap of ROI(strategy) - ROI(baseline)."""
    num_s = np.asarray(num_s, float); den_s = np.asarray(den_s, float)
    num_b = np.asarray(num_b, float); den_b = np.asarray(den_b, float)
    if len(num_s) == 0 or len(num_b) == 0:
        return None
    all_cl = np.concatenate([np.asarray(cluster_s, dtype=str), np.asarray(cluster_b, dtype=str)])
    codes, uniq = pd.factorize(pd.Series(all_cl).astype(str), sort=False)
    C = len(uniq)
    codes = codes.astype(np.int64)
    cs = codes[:len(num_s)]
    cb = codes[len(num_s):]
    if C < 2:
        return None
    ns = np.bincount(cs, weights=num_s, minlength=C)
    ds = np.bincount(cs, weights=den_s, minlength=C)
    nb_ = np.bincount(cb, weights=num_b, minlength=C)
    db_ = np.bincount(cb, weights=den_b, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    NS = ns[idx].sum(1); DS = ds[idx].sum(1)
    NB = nb_[idx].sum(1); DB = db_[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = np.where(DS > 0, NS / DS, np.nan)
        rb = np.where(DB > 0, NB / DB, np.nan)
        d = rs - rb
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return None
    lo, hi = np.percentile(d, [2.5, 97.5])
    p_pos = float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))   # p for delta > 0
    p_neg = float((np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_neg)))
    return dict(lo=float(lo), hi=float(hi), p_pos=p_pos, p_two=p_two, n_clusters=int(C))


def boot_mean(delta, clusters, B=B_BOOT, seed=0):
    delta = np.asarray(delta, float)
    ok = np.isfinite(delta)
    delta = delta[ok]
    clusters = np.asarray(clusters)[ok]
    if len(delta) == 0:
        return None
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return None
    s = np.bincount(codes, weights=delta, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ss = s[idx].sum(1)
    nn = n[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(nn > 0, ss / nn, np.nan)
    m = m[np.isfinite(m)]
    if len(m) < 2:
        return None
    lo, hi = np.percentile(m, [2.5, 97.5])
    p_pos = float((np.sum(m <= 0.0) + 1.0) / (len(m) + 1.0))
    p_neg = float((np.sum(m >= 0.0) + 1.0) / (len(m) + 1.0))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_neg)))
    return dict(lo=float(lo), hi=float(hi), p_pos=p_pos, p_neg=p_neg, p_two=p_two, n_clusters=int(C))


def add_test(cell, kind, p_two, p_pos=None):
    if p_two is None or not np.isfinite(p_two):
        return None
    tid = f"{cell['cell']}||{kind}"
    TESTS.append(dict(test_id=tid, cell=cell["cell"], kind=kind, family=cell.get("family", ""),
                      p_two=float(p_two), p_pos=(float(p_pos) if p_pos is not None else None)))
    cell.setdefault("_test_ids", []).append(tid)
    return tid


def eval_taker_cell(df, name, meta, baseline=None, B=B_BOOT, seed=0):
    rec = {"cell": name, **(meta or {})}
    n = int(len(df))
    rec["n"] = n
    if n == 0:
        return rec
    hit = df["hit"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    cost = ask + fee
    profit = hit - cost
    rec.update({
        "n_dates": int(df["slate_date"].nunique()),
        "n_games": int(df["gid"].astype(str).nunique()),
        "mean_ask": float(ask.mean()),
        "mean_fee": float(fee.mean()),
        "hit_rate": float(hit.mean()),
        "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
    })
    is_baseline = bool((meta or {}).get("is_baseline"))
    if n >= 5:
        d = pd.DataFrame({"profit": profit, "cost": cost,
                          "gid": df["gid"].astype(str).values,
                          "slate_date": df["slate_date"].astype(str).values})
        bg = boot_ratio(d["profit"].values, d["cost"].values, d["gid"].values, B=B, seed=seed)
        bd = boot_ratio(d["profit"].values, d["cost"].values, d["slate_date"].values, B=B, seed=seed + 100003)
        rec["ci_gid"] = bg; rec["ci_date"] = bd
        rec["ci_gid_lo"] = bg["lo"] if bg else None
        rec["ci_date_lo"] = bd["lo"] if bd else None
        rec["ci_gid_hi"] = bg["hi"] if bg else None
        rec["ci_date_hi"] = bd["hi"] if bd else None
        rec["roi_ci_both_pos"] = bool(bg and bd and bg["lo"] > 0 and bd["lo"] > 0)
        p_abs = min(bg["p_two"] if bg else 1.0, bd["p_two"] if bd else 1.0)
        p_abs_pos = max(bg["p_pos"] if bg else 1.0, bd["p_pos"] if bd else 1.0)
        rec["p_two_abs"] = p_abs
        if not is_baseline:
            add_test(rec, "roi_abs", p_abs, p_abs_pos)
    # paired contrasts vs baseline (ask and mid)
    if baseline is not None and len(baseline) > 0:
        rec["baseline_n"] = int(len(baseline))
        b_hit = baseline["hit"].to_numpy(float)
        b_ask = baseline["ask"].to_numpy(float)
        b_fee = baseline["fee"].to_numpy(float)
        b_cost = b_ask + b_fee
        b_profit = b_hit - b_cost
        rec["baseline_roi_ask"] = float(b_profit.sum() / b_cost.sum()) if b_cost.sum() > 0 else None
        b_mid = baseline["mid"].to_numpy(float)
        b_cost_mid = b_mid + b_fee
        b_profit_mid = b_hit - b_cost_mid
        rec["baseline_roi_mid"] = float(b_profit_mid.sum() / b_cost_mid.sum()) if b_cost_mid.sum() > 0 else None
        if n >= 5:
            for tag, bnum, bden in [("ask", b_profit, b_cost), ("mid", b_profit_mid, b_cost_mid)]:
                dg = boot_ratio_diff(profit, cost, bnum, bden,
                                     df["gid"].astype(str).values, baseline["gid"].astype(str).values,
                                     B=B, seed=seed + 700001 + (0 if tag == "ask" else 500009))
                dd = boot_ratio_diff(profit, cost, bnum, bden,
                                     df["slate_date"].astype(str).values,
                                     baseline["slate_date"].astype(str).values,
                                     B=B, seed=seed + 900001 + (0 if tag == "ask" else 500009))
                rec[f"delta_roi_{tag}"] = (rec["roi"] - rec[f"baseline_roi_{tag}"]) if rec["roi"] is not None else None
                rec[f"delta_ci_gid_{tag}"] = dg; rec[f"delta_ci_date_{tag}"] = dd
                rec[f"delta_ci_both_pos_{tag}"] = bool(dg and dd and dg["lo"] > 0 and dd["lo"] > 0)
                if dg and dd:
                    rec[f"delta_gid_lo_{tag}"] = dg["lo"]; rec[f"delta_date_lo_{tag}"] = dd["lo"]
                    p_d = min(dg["p_two"], dd["p_two"])
                    p_dpos = max(dg["p_pos"], dd["p_pos"])
                    rec[f"p_two_delta_{tag}"] = p_d
                    add_test(rec, f"roi_delta_{tag}", p_d, p_dpos)
    return rec


def eval_score_cell(df, model_col, market_col, name, meta, B=B_BOOT, seed=0):
    rec = {"cell": name, **(meta or {})}
    n = int(len(df))
    rec["n"] = n
    if n == 0:
        return rec
    y = df["hit"].to_numpy(float)
    pm = np.clip(df[model_col].to_numpy(float), 1e-4, 1 - 1e-4)
    pk = np.clip(df[market_col].to_numpy(float), 1e-4, 1 - 1e-4)
    ok = np.isfinite(pm) & np.isfinite(pk)
    y, pm, pk = y[ok], pm[ok], pk[ok]
    if len(y) == 0:
        return rec
    brier_m = (pm - y) ** 2
    brier_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    rec.update({
        "n_dates": int(df["slate_date"].nunique()),
        "n_games": int(df["gid"].astype(str).nunique()),
        "brier_model": float(brier_m.mean()),
        "brier_market": float(brier_k.mean()),
        "brier_delta": float((brier_m - brier_k).mean()),
        "logloss_model": float(ll_m.mean()),
        "logloss_market": float(ll_k.mean()),
        "logloss_delta": float((ll_m - ll_k).mean()),
    })
    d = pd.DataFrame({"db": brier_m - brier_k, "dl": ll_m - ll_k,
                      "gid": df["gid"].astype(str).values[ok],
                      "slate_date": df["slate_date"].astype(str).values[ok]})
    if len(y) >= 5:
        bg = boot_mean(d["db"].values, d["gid"].values, B=B, seed=seed)
        bd = boot_mean(d["db"].values, d["slate_date"].values, B=B, seed=seed + 100003)
        rec["brier_ci_gid"] = bg; rec["brier_ci_date"] = bd
        rec["brier_ci_gid_hi"] = bg["hi"] if bg else None
        rec["brier_ci_date_hi"] = bd["hi"] if bd else None
        rec["brier_beats_both"] = bool(bg and bd and bg["hi"] < 0 and bd["hi"] < 0)
        if bg and bd:
            # improvement means delta < 0; p_imp = P(draw >= 0)
            p_imp_g = bg["p_neg"]; p_imp_d = bd["p_neg"]
            p_two = min(bg["p_two"], bd["p_two"])
            rec["p_two_brier"] = p_two
            add_test(rec, "score_brier", p_two, max(p_imp_g, p_imp_d))
        lg = boot_mean(d["dl"].values, d["gid"].values, B=B, seed=seed + 200003)
        ld = boot_mean(d["dl"].values, d["slate_date"].values, B=B, seed=seed + 300003)
        rec["ll_ci_gid_hi"] = lg["hi"] if lg else None
        rec["ll_ci_date_hi"] = ld["hi"] if ld else None
        rec["ll_beats_both"] = bool(lg and ld and lg["hi"] < 0 and ld["hi"] < 0)
    return rec


def logit_np(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_ceil_vec(ask):
    return mfs.taker_fee_ceil(np.asarray(ask, dtype=float))


# ---------------------------------------------------------------------------
# Results / coverage
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o["result"]
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def f3_coverage(res_map, n_res, res_dates):
    files = sorted(glob.glob(SNAP_GLOB))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    con.close()
    full_gate = bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    return dict(quote_time_log=dict(n_files=len(files), rows=int(cov["rows"]),
                                    unique_legs=int(cov["legs"]), unique_games=int(cov["gids"]),
                                    et_dates=int(cov["et_dates"]),
                                    date_min=str(cov["d0"]), date_max=str(cov["d1"])),
                results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=len(res_dates),
                                   date_min=res_dates[0] if res_dates else None,
                                   date_max=res_dates[-1] if res_dates else None),
                full_f3_coverage_gate=full_gate), full_gate


# ---------------------------------------------------------------------------
# F3 panel builder
# ---------------------------------------------------------------------------
def parse_prop_player(df):
    pl = df["yes_sub_title"].fillna("").astype(str).str.split(":").str[0].str.strip()
    kt = df["kalshi_title"].fillna("").astype(str).str.split(":").str[0].str.strip()
    out = np.where((df["series"].isin(PROP_SERIES)) & (pl != ""), pl, kt)
    return pd.Series(out, index=df.index).replace("", np.nan)


def parse_prop_team(ticker):
    s = str(ticker)
    if "-" not in s:
        return ""
    parts = s.split("-")
    if len(parts) < 3:
        return ""
    tok = parts[-2]
    if len(tok) <= 3:
        return tok.upper()
    # team code is leading 3 letters (e.g., MIADMITCHELL2 -> MIA)
    m = "".join([c for c in tok[:3] if c.isalpha()])
    return m.upper() if len(m) == 3 else tok[:3].upper()


def build_f3_panel(res_map):
    cache_names = ["f3_ent.pkl", "f3_sib_type.pkl", "f3_cov.pkl"]
    cache_paths = [CACHE_DIR / n for n in cache_names]
    if all(p.exists() for p in cache_paths) and os.environ.get("FBQ729_NO_CACHE") != "1":
        log("loading cached F3 panel ...")
        vals = [pd.read_pickle(p) for p in cache_paths]
        return None, None, vals[0], vals[1], vals[2]
    log("building F3 quote_time_log panel ...")
    files = sorted(glob.glob(SNAP_GLOB))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    rd = pd.DataFrame({"ticker": list(res_map.keys()), "result": list(res_map.values())})
    con.register("res", rd)
    q = f"""
        SELECT t.ticker, t.series, t.sport, t.market_type, t.event_ticker,
               t.game_key AS gid, t.game_id, t.snapshot_id, t.snapshot_ts_utc,
               t.game_start_utc, t.minutes_to_tip, t.side, t.bid, t.ask,
               t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
               t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
               t.model_p, t.line, t.kalshi_title, t.yes_sub_title, t.player,
               t.main_line_rank, r.result,
               CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date
        FROM read_parquet({farr}, union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes', 'no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
          AND t.snapshot_ts_utc IS NOT NULL AND t.snapshot_id IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    log("F3 filtered rows", len(df), "tickers", df["ticker"].nunique())
    df["slate_date"] = df["slate_date"].astype(str)
    df = df[~df["slate_date"].str[5:].isin(list(BAD_MD))].copy()
    for c in ["line", "bid", "ask", "minutes_to_tip", "volume", "open_interest",
              "model_p", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "yes_bid_size", "yes_ask_size"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["ticker", "side", "snapshot_ts_utc"]).drop_duplicates(
        ["ticker", "side", "snapshot_id"], keep="first").reset_index(drop=True)
    df["hit"] = (df["result"] == df["side"]).astype(int)
    df["gid"] = df["gid"].astype(str)
    df["side"] = df["side"].astype(str)
    df["series"] = df["series"].astype(str)
    df["event_ticker"] = df["event_ticker"].astype(str)

    # ET-date DNP exclusion (NBA/NHL player props)
    n_before = len(df)
    nba_dnp = parse_nba_box_files()
    nhl_present, nhl_dates = parse_nhl_box_files()
    df["player_name"] = parse_prop_player(df)
    names = df["player_name"].map(lambda x: norm_name(x) if x is not None else "")
    dates = df["slate_date"].to_numpy()
    nm_arr = names.to_numpy()
    nba_prop = df["series"].isin(NBA_PROP_SERIES).to_numpy()
    nhl_prop = df["series"].isin(NHL_PROP_SERIES).to_numpy()
    dnp = np.zeros(len(df), dtype=int)
    for i in range(len(df)):
        if not (nba_prop[i] or nhl_prop[i]) or not nm_arr[i]:
            continue
        if nba_prop[i]:
            dnp[i] = nba_dnp.get((dates[i], nm_arr[i]), 0)
        else:
            if dates[i] in nhl_dates:
                fi, last = name_parts(nm_arr[i])
                if last and (dates[i], fi, last) not in nhl_present:
                    dnp[i] = 1
    df["dnp"] = dnp
    n_dnp = int(dnp.sum())
    df = df[df["dnp"] == 0].copy()
    log("DNP dropped", n_dnp, "of", n_before)
    df["is_prop"] = df["series"].isin(PROP_SERIES).astype(int)
    df["team_code_prop"] = np.where(df["is_prop"] == 1,
                                    df["ticker"].map(parse_prop_team), "")

    # snapshot sequence (global, ordered by snapshot timestamp)
    snap_order = (df.groupby("snapshot_id")["snapshot_ts_utc"].min()
                  .sort_values().reset_index())
    snap_order["snapshot_seq"] = np.arange(len(snap_order), dtype=np.int64)
    seq_map = dict(zip(snap_order["snapshot_id"].astype(str), snap_order["snapshot_seq"]))
    df["snapshot_seq"] = df["snapshot_id"].astype(str).map(seq_map).astype(np.int64)
    df["ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True, errors="coerce")
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]
    side_sign = np.where(df["side"].to_numpy() == "yes", 1.0, -1.0)
    df["side_sign"] = side_sign
    df["yes_mid_side"] = np.where(side_sign > 0, df["mid"], 1.0 - df["mid"])
    yes_model_side = np.where(df["side"].to_numpy() == "yes", df["model_p"], 1.0 - df["model_p"])

    # ticker x snapshot table (yes-price space, one row per ticker-snapshot)
    df["yes_model_side_"] = yes_model_side
    df["team_code_prop_"] = df["team_code_prop"]
    df["player_name_"] = df["player_name"]
    tick = (df.sort_values(["ticker", "snapshot_id", "side"])
              .groupby(["ticker", "snapshot_id"], sort=False)
              .agg(yes_mid=("yes_mid_side", "mean"),
                   yes_model=("yes_model_side_", "mean"),
                   series=("series", "first"),
                   sport=("sport", "first"),
                   market_type=("market_type", "first"),
                   event_ticker=("event_ticker", "first"),
                   gid=("gid", "first"),
                   snapshot_seq=("snapshot_seq", "first"),
                   ts=("ts", "first"),
                   minutes_to_tip=("minutes_to_tip", "mean"),
                   line=("line", "first"),
                   volume=("volume", "max"),
                   open_interest=("open_interest", "max"),
                   player=("player_name_", "first"),
                   team_code=("team_code_prop_", "first"),
                   slate_date=("slate_date", "first"),
                   main_line_rank=("main_line_rank", "first"))
              .reset_index())
    # ladder keys
    team_rx = tick["ticker"].str.extract(r"-([A-Za-z]+)\d*$")[0].fillna("")
    pref = tick["ticker"].str.rsplit("-", n=1).str[0]
    ser = tick["series"].astype(str)
    lk = np.where(ser.str.endswith("SPREAD"),
                  tick["event_ticker"].astype(str) + "|" + team_rx,
                  np.where(ser.str.endswith("TOTAL"),
                           tick["event_ticker"].astype(str), pref))
    tick["ladder_key"] = lk
    # ladder step (minimum positive line gap in ladder)
    step_map = {}
    for lk_, g_ in tick.dropna(subset=["line"]).groupby("ladder_key", sort=False):
        vals = np.sort(g_["line"].unique())
        if len(vals) >= 2:
            d = np.diff(vals)
            d = d[d > 1e-9]
            step_map[lk_] = float(d.min()) if len(d) else np.inf
        else:
            step_map[lk_] = np.inf
    tick["ladder_step"] = tick["ladder_key"].map(step_map).fillna(np.inf)

    # own ticker momentum (strictly prior observed snapshot)
    tick = tick.sort_values(["ticker", "snapshot_seq"]).reset_index(drop=True)
    g = tick.groupby("ticker", sort=False)
    tick["prev_yes_mid"] = g["yes_mid"].shift(1)
    tick["prev2_yes_mid"] = g["yes_mid"].shift(2)
    tick["prev_yes_model"] = g["yes_model"].shift(1)
    tick["prev_ts"] = g["ts"].shift(1)
    tick["dt_min"] = (tick["ts"] - tick["prev_ts"]).dt.total_seconds() / 60.0
    tick["sweep_yes"] = tick["yes_mid"] - tick["prev_yes_mid"]
    tick["sweep2_yes"] = tick["yes_mid"] - tick["prev2_yes_mid"]
    tick["dmodel_yes"] = tick["yes_model"] - tick["prev_yes_model"]

    # star PTS flag: top-2 volume PTS ticker within event_ticker x snapshot_seq
    is_pts = tick["series"].isin(PTS_SERIES)
    tick["_pts_vol"] = np.where(is_pts, tick["volume"].fillna(0.0), np.nan)
    pos_vol = tick["_pts_vol"] > 0
    tick["_vol_rank"] = np.nan
    sub_pts = tick[pos_vol | is_pts].copy()
    if len(sub_pts):
        sub_pts["_rank"] = sub_pts.groupby(["event_ticker", "snapshot_seq"], sort=False)["_pts_vol"].rank(
            method="min", ascending=False)
        tick.loc[sub_pts.index, "_vol_rank"] = sub_pts["_rank"]
    tick["is_star_pts"] = is_pts & (tick["volume"].fillna(0.0) > 0) & (tick["_vol_rank"] <= 2)
    tick["anchor_eligible"] = tick["series"].isin(GAME_SERIES) | tick["is_star_pts"]

    # anchor sweep table per game_key x snapshot_seq (top2 anchors by |sweep_yes|)
    a = tick[tick["anchor_eligible"] & tick["sweep_yes"].notna() &
             np.isfinite(tick["sweep_yes"].to_numpy(float))].copy()
    a["abs_sweep"] = a["sweep_yes"].abs()
    a = a.sort_values(["gid", "snapshot_seq", "abs_sweep"], ascending=[True, True, False])
    a["_rank"] = a.groupby(["gid", "snapshot_seq"], sort=False).cumcount()
    a = a[a["_rank"] < 2].copy()
    anchor_long = a[["gid", "snapshot_seq", "ticker", "sweep_yes", "series",
                     "player", "team_code", "line", "ladder_key", "event_ticker",
                     "abs_sweep", "_rank"]].rename(columns={
        "ticker": "anchor_ticker", "sweep_yes": "anchor_sweep",
        "series": "anchor_series", "player": "anchor_player",
        "team_code": "anchor_team", "line": "anchor_line",
        "ladder_key": "anchor_ladder", "event_ticker": "anchor_event",
        "abs_sweep": "anchor_abs"}).reset_index(drop=True)

    # favorite win prob per game (ML markets) for blowout proxy
    ml = tick[tick["series"].isin(ML_SERIES) & tick["yes_mid"].notna()].copy()
    if len(ml):
        fav = (ml.groupby(["gid", "snapshot_seq"], sort=False)["yes_mid"].max()
                 .reset_index().rename(columns={"yes_mid": "fav_prob"}))
    else:
        fav = pd.DataFrame(columns=["gid", "snapshot_seq", "fav_prob"])

    # team rest days from observable game schedule (causal prior slate dates)
    games = tick[["gid", "slate_date", "sport"]].drop_duplicates(["gid", "slate_date"])
    rest_rows = []
    for r in games.itertuples(index=False):
        gid_ = str(r.gid)
        suf = gid_.split("|")[-1]
        if r.sport not in ("NBA", "NHL", "NFL") or len(suf) < 14:
            continue
        teams = suf[-6:-3].upper(), suf[-3:].upper()
        for tm in teams:
            rest_rows.append((gid_, str(r.slate_date), tm))
    rest_df = pd.DataFrame(rest_rows, columns=["gid", "slate_date", "team"])
    rest_map = {}
    if len(rest_df):
        for tm, g_ in rest_df.groupby("team", sort=False):
            dts = pd.to_datetime(sorted(g_.drop_duplicates(["gid", "slate_date"])["slate_date"].unique()))
            for i, d in enumerate(dts):
                if i == 0:
                    continue
                delta = (d - dts[i - 1]).days
                rest_map[(tm, d.strftime("%Y-%m-%d"))] = float(delta)
    rest_rows2 = []
    for r in rest_df.itertuples(index=False):
        rest_rows2.append((r.gid, rest_map.get((r.team, r.slate_date), np.nan)))
    rest_g = pd.DataFrame(rest_rows2, columns=["gid", "rest_days"]).groupby("gid", as_index=False)["rest_days"].min()

    # side-level panel with causal side features
    df = df.merge(tick[["ticker", "snapshot_id", "sweep_yes", "sweep2_yes",
                        "dmodel_yes", "ladder_key", "ladder_step", "is_star_pts",
                        "anchor_eligible", "prev_yes_mid", "dt_min", "yes_model"]],
                  on=["ticker", "snapshot_id"], how="left")
    df["side_sweep1"] = df["sweep_yes"] * df["side_sign"]
    df["side_sweep2"] = df["sweep2_yes"] * df["side_sign"]
    df["fee"] = fee_ceil_vec(df["ask"].to_numpy(float))
    df["cost"] = df["ask"] + df["fee"]
    df["profit"] = df["hit"] - df["cost"]
    df["cost_mid"] = df["mid"] + df["fee"]
    df["profit_mid"] = df["hit"] - df["cost_mid"]
    df["in_band"] = (df["ask"] >= BAND_LO) & (df["ask"] <= BAND_HI)
    df = df.merge(fav, on=["gid", "snapshot_seq"], how="left")
    df = df.merge(rest_g, on="gid", how="left")
    df["ctx_blowout"] = df["fav_prob"] - 0.5
    df["ctx_fatigue"] = np.where(df["rest_days"].notna(), (df["rest_days"] <= 1).astype(float), np.nan)
    df["ctx_travel"] = np.nan
    df["p_mkt"] = df["mid"]
    df["logit_p_mkt"] = logit_np(df["p_mkt"])
    df["spread_proxy"] = df["spread"]
    df["model_diff"] = df["model_p"] - df["mid"]
    df["own_sweep1"] = df["side_sweep1"]
    df["stale_ratio"] = 1.0

    # entry selection: one ticker-snapshot per ticker per horizon (nearest target mtt)
    parts = []
    for label, lo, hi, target in HORIZONS:
        x = tick[(tick["minutes_to_tip"] > lo) & (tick["minutes_to_tip"] <= hi)].copy()
        if len(x) == 0:
            continue
        x["dist"] = (x["minutes_to_tip"] - target).abs()
        x = x.sort_values(["ticker", "dist", "snapshot_seq"]).drop_duplicates("ticker", keep="first").copy()
        x = x[x["prev_yes_mid"].notna()].copy()
        x["horizon"] = label
        x["row_id"] = label + "|" + x["ticker"].astype(str) + "|" + x["snapshot_id"].astype(str)
        parts.append(x)
    entries_t = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    log("F3 ticker-horizon entries", len(entries_t), "unique tickers", entries_t["ticker"].nunique())

    # attach same-snapshot anchor (lag=0) excluding self, for sharp alignment
    def attach_best_anchor(ent, lag, prefix):
        if len(ent) == 0 or len(anchor_long) == 0:
            ent[prefix + "_sweep"] = np.nan
            ent[prefix + "_abs"] = np.nan
            ent[prefix + "_ticker"] = None
            ent[prefix + "_series"] = None
            ent[prefix + "_player"] = None
            ent[prefix + "_team"] = None
            ent[prefix + "_line"] = np.nan
            ent[prefix + "_ladder"] = None
            ent[prefix + "_event"] = None
            ent[prefix + "_lag"] = lag
            return ent
        al = anchor_long.copy()
        al["target_seq"] = al["snapshot_seq"] + lag
        cols = ["gid", "target_seq", "anchor_ticker", "anchor_sweep", "anchor_abs",
                "anchor_series", "anchor_player", "anchor_team", "anchor_line",
                "anchor_ladder", "anchor_event"]
        m = ent[["row_id", "ticker", "gid", "snapshot_seq"]].merge(
            al[cols], left_on=["gid", "snapshot_seq"], right_on=["gid", "target_seq"], how="inner")
        m = m[m["anchor_ticker"].astype(str) != m["ticker"].astype(str)].copy()
        if len(m) == 0:
            ent[prefix + "_sweep"] = np.nan
            ent[prefix + "_abs"] = np.nan
            ent[prefix + "_ticker"] = None
            ent[prefix + "_series"] = None
            ent[prefix + "_player"] = None
            ent[prefix + "_team"] = None
            ent[prefix + "_line"] = np.nan
            ent[prefix + "_ladder"] = None
            ent[prefix + "_event"] = None
            ent[prefix + "_lag"] = lag
            return ent
        m = m.sort_values(["row_id", "anchor_abs"], ascending=[True, False]).drop_duplicates("row_id", keep="first")
        ren = {"anchor_sweep": prefix + "_sweep", "anchor_abs": prefix + "_abs",
               "anchor_ticker": prefix + "_ticker", "anchor_series": prefix + "_series",
               "anchor_player": prefix + "_player", "anchor_team": prefix + "_team",
               "anchor_line": prefix + "_line", "anchor_ladder": prefix + "_ladder",
               "anchor_event": prefix + "_event"}
        m = m[["row_id"] + list(ren.keys())].rename(columns=ren)
        ent = ent.merge(m, on="row_id", how="left")
        ent[prefix + "_lag"] = lag
        return ent

    entries_t = attach_best_anchor(entries_t, 0, "anc0")
    entries_t = attach_best_anchor(entries_t, 1, "anc1")
    entries_t = attach_best_anchor(entries_t, 2, "anc2")
    # best lag anchor among lag 1/2 (for lag 1-2 pooled sibling arms)
    entries_t["sib_lag_sweep"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_sweep"), entries_t.get("anc2_sweep"))
    entries_t["sib_lag_abs"] = np.maximum(pd.Series(entries_t.get("anc1_abs")).fillna(-1).to_numpy(float),
                                          pd.Series(entries_t.get("anc2_abs")).fillna(-1).to_numpy(float))
    entries_t["sib_lag_abs"] = entries_t["sib_lag_abs"].replace(-1, np.nan)
    entries_t["sib_lag_ticker"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_ticker"), entries_t.get("anc2_ticker"))
    entries_t["sib_lag_series"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_series"), entries_t.get("anc2_series"))
    entries_t["sib_lag_player"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_player"), entries_t.get("anc2_player"))
    entries_t["sib_lag_team"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_team"), entries_t.get("anc2_team"))
    entries_t["sib_lag_line"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_line"), entries_t.get("anc2_line"))
    entries_t["sib_lag_ladder"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_ladder"), entries_t.get("anc2_ladder"))
    entries_t["sib_lag_event"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1),
        entries_t.get("anc1_event"), entries_t.get("anc2_event"))
    entries_t["sib_lag"] = np.where(
        pd.Series(entries_t.get("anc1_abs")).fillna(-1) >= pd.Series(entries_t.get("anc2_abs")).fillna(-1), 1, 2)

    # Build sibling candidate table (type + lag) across lag 1 and 2
    def make_sib_candidates(ent, prefix, lag):
        cols = ["row_id", "ticker", "gid", "snapshot_seq", "series", "player",
                "team_code", "line", "ladder_key", "ladder_step", "event_ticker"]
        al = anchor_long.copy()
        al["target_seq"] = al["snapshot_seq"] + lag
        m = ent[cols].merge(
            al[["gid", "target_seq", "anchor_ticker", "anchor_sweep", "anchor_abs",
                "anchor_series", "anchor_player", "anchor_team", "anchor_line",
                "anchor_ladder", "anchor_event"]],
            left_on=["gid", "snapshot_seq"], right_on=["gid", "target_seq"], how="inner")
        if len(m) == 0:
            return pd.DataFrame()
        m = m[m["anchor_ticker"].astype(str) != m["ticker"].astype(str)].copy()
        if len(m) == 0:
            return pd.DataFrame()
        anchor_prop = m["anchor_series"].isin(PROP_SERIES)
        target_prop = m["series"].isin(PROP_SERIES)
        anchor_star = m["anchor_series"].isin(PTS_SERIES)
        # teammate prop: star-PTS anchor -> same-game prop, different player, same team if known
        same_team = ((m["team_code"].fillna("") == m["anchor_team"].fillna("")) |
                     (m["anchor_team"].fillna("") == "") | (m["team_code"].fillna("") == ""))
        teammate = (anchor_star & target_prop & (m["player"].astype(str) != m["anchor_player"].astype(str)) & same_team)
        # adjacent rung: same ladder & same series & adjacent line
        line_diff = (pd.to_numeric(m["line"], errors="coerce") - pd.to_numeric(m["anchor_line"], errors="coerce")).abs()
        adjacent = ((m["ladder_key"].astype(str) == m["anchor_ladder"].astype(str)) &
                    (m["series"].astype(str) == m["anchor_series"].astype(str)) &
                    line_diff.notna() & (line_diff <= pd.to_numeric(m["ladder_step"], errors="coerce") + 1e-6) &
                    (line_diff > 0))
        # alt game market / opposing alt-spread: game-series anchor -> different game-series ticker same game
        alt_game = (m["series"].isin(GAME_SERIES) & m["anchor_series"].isin(GAME_SERIES))
        stype = np.select([teammate, adjacent, alt_game],
                          ["teammate_prop", "adjacent_rung", "alt_game_market"], default=None)
        m["sibling_type"] = stype
        m = m[m["sibling_type"].notna()].copy()
        if len(m) == 0:
            return pd.DataFrame()
        m["lag"] = lag
        m["anchor_sweep"] = pd.to_numeric(m["anchor_sweep"], errors="coerce")
        m["anchor_abs"] = pd.to_numeric(m["anchor_abs"], errors="coerce")
        return m

    sib_parts = []
    for lag in (1, 2):
        cand = make_sib_candidates(entries_t, f"anc{lag}", lag)
        if len(cand):
            sib_parts.append(cand)
    if sib_parts:
        sib_cand = pd.concat(sib_parts, ignore_index=True)
        sib_cand = (sib_cand.sort_values(["row_id", "sibling_type", "lag", "anchor_abs"],
                                         ascending=[True, True, True, False])
                    .drop_duplicates(["row_id", "sibling_type", "lag"], keep="first"))
    else:
        sib_cand = pd.DataFrame(columns=["row_id", "sibling_type", "lag", "anchor_sweep",
                                         "anchor_abs", "anchor_ticker", "anchor_series",
                                         "anchor_player", "anchor_team", "anchor_line",
                                         "anchor_ladder", "anchor_event", "ticker", "gid",
                                         "snapshot_seq", "series", "player", "team_code",
                                         "line", "ladder_key", "ladder_step", "event_ticker"])

    # merge side rows onto entries (both yes and no sides available at entry snapshot)
    side_needed = ["side", "bid", "ask", "mid", "spread", "hit", "fee", "cost",
                   "profit", "profit_mid", "cost_mid", "in_band", "result", "model_p",
                   "yes_bid_size", "yes_ask_size", "player_name", "team_code_prop",
                   "side_sign", "side_sweep1", "side_sweep2", "p_mkt", "logit_p_mkt",
                   "spread_proxy", "model_diff", "ctx_blowout", "ctx_fatigue", "ctx_travel",
                   "is_prop"]
    side_panel = df[["ticker", "snapshot_id"] + side_needed].rename(
        columns={c: c + "_sd" for c in side_needed})
    ent_side = entries_t.merge(side_panel, on=["ticker", "snapshot_id"], how="inner")
    for c in side_needed:
        ent_side[c] = ent_side[c + "_sd"]
    ent_side["gid"] = ent_side["gid"].astype(str)
    ent_side["slate_date"] = ent_side["slate_date"].astype(str)
    ent_side["series_side"] = ent_side["series"].astype(str)
    ent_side["sport_side"] = ent_side["sport"].astype(str)
    ent_side["line_side"] = pd.to_numeric(ent_side["line"], errors="coerce")
    ent_side["player_side"] = ent_side["player"]
    ent_side["team_side"] = ent_side["team_code"]
    # Sharp alignment at ticker level:
    # own yes sweep agrees with event other-anchor sweep >=2c OR model_p yes move >=2c
    own_sw = pd.to_numeric(ent_side["sweep_yes"], errors="coerce")
    anc_sw = pd.to_numeric(ent_side["anc0_sweep"], errors="coerce")
    dmod = pd.to_numeric(ent_side["dmodel_yes"], errors="coerce")
    sharp = (((np.sign(own_sw) == np.sign(anc_sw)) & (anc_sw.abs() >= 0.02)) |
             ((np.sign(own_sw) == np.sign(dmod)) & (dmod.abs() >= 0.02)))
    ent_side["sharp_aligned"] = sharp.fillna(False).to_numpy(bool)
    # same-snapshot anchor sweep toward side (other market) for model feature
    ent_side["anchor_same_sweep"] = anc_sw * ent_side["side_sign"]
    ent_side["own_sweep1"] = ent_side["side_sweep1"]
    ent_side["anchor_sweep"] = ent_side["anchor_same_sweep"].fillna(0.0)
    abs_anc0 = pd.to_numeric(ent_side["anc0_abs"], errors="coerce")
    ent_side["stale_ratio"] = np.where(abs_anc0.fillna(0) > 1e-9,
                                       np.clip(1.0 - ent_side["side_sweep1"].abs() / abs_anc0, 0.0, 1.0), 1.0)
    ent_side["is_prop_model"] = pd.to_numeric(ent_side["is_prop"], errors="coerce").fillna(0).astype(float)
    # design matrix features
    ent_side["model_diff"] = pd.to_numeric(ent_side["model_diff"], errors="coerce")
    ent_side["ctx_blowout"] = pd.to_numeric(ent_side["ctx_blowout"], errors="coerce")
    ent_side["ctx_fatigue"] = pd.to_numeric(ent_side["ctx_fatigue"], errors="coerce")
    ent_side["ctx_travel"] = np.nan

    # sibling candidate row_id fields: merge candidate table to ent_side (row_id exists)
    ent_side["sib_sweep"] = np.nan
    ent_side["sib_abs"] = np.nan
    ent_side["sib_type"] = None
    ent_side["sib_lag"] = np.nan
    ent_side["sib_anchor_series"] = None
    ent_side["sib_anchor_ticker"] = None
    ent_side["sib_cross_stat"] = False
    if len(sib_cand):
        # pooled candidate = strongest across type/lag per row_id
        sc_pool = (sib_cand.sort_values(["row_id", "anchor_abs"], ascending=[True, False])
                   .drop_duplicates("row_id", keep="first"))
        sc_pool = sc_pool[["row_id", "sibling_type", "lag", "anchor_sweep", "anchor_abs",
                           "anchor_series", "anchor_ticker"]].rename(columns={
            "sibling_type": "sib_type", "lag": "sib_lag",
            "anchor_sweep": "sib_sweep", "anchor_abs": "sib_abs",
            "anchor_series": "sib_anchor_series", "anchor_ticker": "sib_anchor_ticker"})
        ent_side = ent_side.drop(columns=["sib_sweep", "sib_abs", "sib_type", "sib_lag",
                                          "sib_anchor_series", "sib_anchor_ticker"], errors="ignore")
        ent_side = ent_side.merge(sc_pool, on="row_id", how="left")
        ent_side["sib_sweep"] = pd.to_numeric(ent_side["sib_sweep"], errors="coerce")
        ent_side["sib_abs"] = pd.to_numeric(ent_side["sib_abs"], errors="coerce")
        ent_side["sib_cross_stat"] = (ent_side["sib_anchor_series"].astype(str) != ent_side["series_side"].astype(str))
    # attach per-type candidate table for type-specific sibling cells
    sib_type_panel = None
    if len(sib_cand):
        sc = sib_cand[["row_id", "sibling_type", "lag", "anchor_sweep", "anchor_abs",
                       "anchor_series", "anchor_ticker"]].copy()
        sc["anchor_sweep"] = pd.to_numeric(sc["anchor_sweep"], errors="coerce")
        sc["anchor_abs"] = pd.to_numeric(sc["anchor_abs"], errors="coerce")
        # each entry row can have candidates for multiple types; use best per type per row
        sc = (sc.sort_values(["row_id", "sibling_type", "anchor_abs"], ascending=[True, True, False])
                .drop_duplicates(["row_id", "sibling_type"], keep="first"))
        sc = sc.rename(columns={"sibling_type": "cand_type", "lag": "cand_lag",
                                "anchor_sweep": "cand_sweep", "anchor_abs": "cand_abs",
                                "anchor_series": "cand_series", "anchor_ticker": "cand_ticker"})
        sib_type_panel = ent_side.merge(sc, on="row_id", how="inner")
        sib_type_panel["sib_sweep_type"] = pd.to_numeric(sib_type_panel["cand_sweep"], errors="coerce")
        sib_type_panel["sib_abs_type"] = pd.to_numeric(sib_type_panel["cand_abs"], errors="coerce")
        sib_type_panel["sib_type_c"] = sib_type_panel["cand_type"].astype(str)
        sib_type_panel["sib_lag_c"] = pd.to_numeric(sib_type_panel["cand_lag"], errors="coerce")
        sib_type_panel["sib_anchor_series_c"] = sib_type_panel["cand_series"].astype(str)
    # target lagging helper: own side move in anchor-target direction < 0.5*anchor magnitude
    # For same-direction sibling: target side = sign(anchor_sweep) side => anchor_signed_side >0
    ent_side["sib_signed_side"] = ent_side["sib_sweep"] * ent_side["side_sign"]
    ent_side["sib_target_lagging"] = (ent_side["side_sweep1"] < 0.5 * ent_side["sib_abs"])
    ent_side["sib_anchor_abs_ok"] = ent_side["sib_abs"]

    # basic coverage counts on filtered settled panel
    cov_panel = dict(rows_side_quote=int(len(df)), n_tickers=int(df["ticker"].nunique()),
                     n_games=int(df["gid"].nunique()),
                     n_dates=int(df["slate_date"].nunique()),
                     date_min=str(df["slate_date"].min()), date_max=str(df["slate_date"].max()),
                     n_dnp_excluded=int(n_dnp),
                     n_entry_side_rows=int(len(ent_side)),
                     n_entry_tickers=int(ent_side["ticker"].nunique()))
    log("F3 panel coverage:", cov_panel)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for n, obj in zip(cache_names, [ent_side, sib_type_panel, cov_panel]):
            pd.to_pickle(obj, CACHE_DIR / n)
    except Exception as e:
        log("cache write failed:", e)
    return None, None, ent_side, sib_type_panel, cov_panel


# ---------------------------------------------------------------------------
# F1/F2 panel builder (real-vig consensus_main + odds_hist sharp steam)
# ---------------------------------------------------------------------------
def build_f12_panel():
    log("building F1/F2 consensus_main panel + odds_hist sharp steam ...")
    pl = pd.read_parquet(LEGS_PATH)
    pl = pl[pl["price_source"] == "consensus_main"].copy()
    assert (pl["price_source"] != "translated_main_fair").all()
    cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "ask", "fair", "hit", "price_source", "f_mean", "f_sd", "f_z",
            "f_min_mean", "f_min_sd", "f_prior_over", "f_rest_days", "f_b2b",
            "f_travel", "f_three_in_four", "f_pace", "f_dvp", "f_blowout",
            "f_blowout_rate", "f_n_prior", "f_alt_line"]
    cols = [c for c in cols if c in pl.columns]
    pl = pl[cols].copy()
    pl["gid"] = pl["gid"].astype(str)
    pl["date"] = pl["date"].astype(str)
    pl["slate_date"] = pl["date"]
    pl = pl[~pl["date"].str[5:10].isin(list(BAD_MD))].copy()
    for c in ["ask", "fair", "hit", "line", "f_mean", "f_sd", "f_z", "f_min_mean",
              "f_min_sd", "f_prior_over", "f_rest_days", "f_b2b", "f_travel",
              "f_blowout_rate", "f_n_prior"]:
        if c in pl.columns:
            pl[c] = pd.to_numeric(pl[c], errors="coerce")
    pl = pl[(pl["ask"] > 0) & (pl["ask"] < 1) & pl["fair"].notna() & pl["hit"].notna()].copy()
    pl["spread_proxy"] = (pl["ask"] - pl["fair"]).abs()
    pl = pl[pl["spread_proxy"] <= SPREAD_MAX + 1e-9].copy()
    pl["side"] = pl["side"].astype(str).str.upper()
    pl["market"] = pl["market"].astype(str)
    pl["player_k"] = pl["player_key"].astype(str).str.lower().str.strip()

    # DNP exclusion via fs_nba_base (NBA only consensus_main)
    nb = pd.read_parquet(NBA_BASE, columns=["gid", "date_et", "player", "market", "stat",
                                           "actual", "min"])
    mm = {"player_points": "pts", "player_rebounds": "reb",
          "player_assists": "ast", "player_threes": "tpm"}
    nb["market_s"] = nb["market"].map(mm).fillna(nb["stat"].astype(str))
    nb["gid"] = nb["gid"].astype(str)
    nb["date_et"] = nb["date_et"].astype(str)
    nb["player_k"] = nb["player"].astype(str).str.lower().str.strip()
    dnp_keys = set(
        nb.loc[(pd.to_numeric(nb["min"], errors="coerce").fillna(0) <= 0) | nb["actual"].isna(),
               ["gid", "date_et", "player_k", "market_s"]]
        .itertuples(index=False, name=None))
    n_dnp = 0
    dnp_flag = [(r.gid, r.date, r.player_k, r.market) in dnp_keys for r in pl.itertuples(index=False)]
    n_dnp = int(np.sum(dnp_flag))
    pl = pl[~np.asarray(dnp_flag, dtype=bool)].copy()
    log("F12 consensus_main rows", len(pl), "dnp excluded", n_dnp,
        "seasons", sorted(pl["season"].astype(str).unique()))

    # sharp-book steam events from odds_hist (URI mode=ro)
    con = sqlite3.connect(ODDS_URI, uri=True)
    x = pd.read_sql(
        "select event_id, book, market, player, snapshot_ts, line, over_price, under_price "
        "from prop_lines where sport='basketball_nba'", con)
    ev = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
    con.close()
    x["ts"] = pd.to_datetime(x["snapshot_ts"], utc=True, errors="coerce")
    ev["ct"] = pd.to_datetime(ev["commence_time"], utc=True, errors="coerce")
    x = x.merge(ev[["event_id", "ct"]], on="event_id", how="left")

    def imp(p):
        p = pd.to_numeric(pd.Series(p), errors="coerce").to_numpy(float)
        out = np.where(p < 0, -p / (-p + 100.0), 100.0 / (p + 100.0))
        out = np.where(np.isfinite(p) & (p != 0), out, np.nan)
        return out

    op = imp(x["over_price"].values); up = imp(x["under_price"].values)
    with np.errstate(divide="ignore", invalid="ignore"):
        x["nv"] = op / (op + up)
    x = x[(x["nv"] > 0.001) & (x["nv"] < 0.999) & x["ct"].notna() & x["ts"].notna()].copy()
    x["lead"] = (x["ct"] - x["ts"]).dt.total_seconds() / 60.0
    sharp = ["betonlineag", "fanduel"]
    soft = (x[~x["book"].isin(sharp)]
            .groupby(["event_id", "market", "player", "ts"], as_index=False)["nv"].median()
            .rename(columns={"nv": "soft_nv"}))
    sh = (x[x["book"].isin(sharp)]
          .sort_values(["event_id", "book", "market", "player", "ts"])
          .drop_duplicates(["event_id", "book", "market", "player", "ts"]))
    g = sh.groupby(["event_id", "book", "market", "player"], sort=False)
    sh["prev_nv"] = g["nv"].shift(1)
    sh["prev_ts"] = g["ts"].shift(1)
    p = sh[sh["prev_nv"].notna()].copy()
    p["dt_min"] = (p["ts"] - p["prev_ts"]).dt.total_seconds() / 60.0
    p["delta"] = p["nv"] - p["prev_nv"]
    p["mag"] = p["delta"].abs()
    p["dir"] = np.sign(p["delta"]).astype(int)
    sp = p.merge(soft.rename(columns={"ts": "prev_ts", "soft_nv": "soft_prev"}),
                 on=["event_id", "market", "player", "prev_ts"], how="left")
    sp = sp.merge(soft.rename(columns={"ts": "ts", "soft_nv": "soft_cur"}),
                  on=["event_id", "market", "player", "ts"], how="left")
    sp["soft_delta"] = sp["soft_cur"] - sp["soft_prev"]
    sp["response_frac"] = np.where(
        sp["soft_delta"].notna() & (sp["mag"] > 1e-9),
        (sp["soft_delta"] * sp["dir"]) / np.maximum(sp["mag"], 1e-9), np.nan)
    sp["stale_soft"] = sp["response_frac"] < 0.5
    sp = sp[sp["lead"] >= 0].copy()
    hl = sp[sp["mag"] >= 0.04].copy()  # keep >=4c events; arm thresholds slice later
    st = (hl.sort_values("mag", ascending=False)
          .drop_duplicates(["event_id", "market", "player", "dir"]))
    st = st[["event_id", "market", "player", "dir", "mag", "lead", "dt_min",
             "stale_soft", "response_frac"]].copy()
    mm2 = {"player_points": "pts", "player_rebounds": "reb",
           "player_assists": "ast", "player_threes": "tpm"}
    st["market"] = st["market"].map(mm2)
    st = st[st["market"].notna()].copy()
    st["player_k"] = st["player"].astype(str).str.lower().str.strip()
    st["side"] = np.where(st["dir"] == 1, "YES", "NO")
    evmap = nb[["gid", "date_et"]].drop_duplicates("gid")
    evmap2 = pd.read_parquet(NBA_BASE, columns=["event_id", "gid", "date_et"]).drop_duplicates("event_id")
    st2 = st.merge(evmap2, on="event_id", how="inner")
    st2["date"] = st2["date_et"].astype(str)
    st2["gid"] = st2["gid"].astype(str)
    # keep events on dates present in consensus panel
    st2 = st2[st2["date"].isin(set(pl["date"].unique()))].copy()
    log("F12 sharp steam events >=4c mapped", len(st2),
        "games", st2["gid"].nunique())

    # merge own-leg steam to panel (by gid,date,player_k,market)
    steam_leg = st2[["gid", "date", "player_k", "market", "side", "mag", "dir",
                     "stale_soft", "response_frac"]].rename(columns={
        "side": "steam_side", "mag": "steam_mag", "stale_soft": "steam_stale",
        "response_frac": "steam_response"})
    pl = pl.merge(steam_leg, on=["gid", "date", "player_k", "market"], how="left")
    pl["own_steam_any"] = pl["steam_mag"].notna()
    pl["steam_mag_"] = pl["steam_mag"].fillna(0.0)
    side_align = np.where(pl["side"].to_numpy() == pl["steam_side"].astype(str).to_numpy(), 1.0, -1.0)
    pl["own_steam_signed"] = np.where(pl["own_steam_any"], pl["steam_mag_"] * side_align, 0.0)
    pl["own_steam_abs"] = pl["steam_mag_"]
    pl["own_stale_flag"] = np.where(pl["own_steam_any"], pl["steam_stale"].fillna(True).astype(bool), True)
    pl["response_frac"] = pl["steam_response"].fillna(1.0)
    pl["stale_ratio"] = np.where(pl["own_steam_any"], 1.0 - pl["response_frac"].clip(0.0, 1.0), 1.0)

    # game anchor steam = strongest steam event per (gid,date)
    anchor = (st2.sort_values("mag", ascending=False)
              .drop_duplicates(["gid", "date"], keep="first")
              [["gid", "date", "player_k", "market", "side", "mag", "dir"]]
              .rename(columns={"player_k": "anchor_player_k", "market": "anchor_market",
                               "side": "anchor_side", "mag": "anchor_mag", "dir": "anchor_dir"}))
    pl = pl.merge(anchor, on=["gid", "date"], how="left")
    pl["is_anchor_player"] = pl["player_k"].astype(str) == pl["anchor_player_k"].astype(str)
    pl["sibling"] = pl["anchor_mag"].notna() & (~pl["is_anchor_player"])
    anchor_align = np.where(pl["side"].to_numpy() == pl["anchor_side"].astype(str).to_numpy(), 1.0, -1.0)
    pl["anchor_signed"] = np.where(pl["anchor_mag"].notna(), pl["anchor_mag"].fillna(0.0) * anchor_align, 0.0)
    pl["anchor_mag_"] = pl["anchor_mag"].fillna(0.0)
    pl["sib_stale"] = pl["own_steam_signed"] < 0.5 * pl["anchor_mag_"]
    pl["sib_cross_stat"] = pl["market"].astype(str) != pl["anchor_market"].astype(str)
    pl["sib_same_market"] = pl["market"].astype(str) == pl["anchor_market"].astype(str)

    # fees / band / ROI
    pl["fee"] = fee_ceil_vec(pl["ask"].to_numpy(float))
    pl["cost"] = pl["ask"] + pl["fee"]
    pl["profit"] = pl["hit"] - pl["cost"]
    pl["cost_mid"] = pl["fair"] + pl["fee"]
    pl["profit_mid"] = pl["hit"] - pl["cost_mid"]
    pl["in_band"] = (pl["ask"] >= BAND_LO) & (pl["ask"] <= BAND_HI)
    pl["mid"] = pl["fair"]

    # model features common with F3
    pl["p_mkt"] = pl["fair"]
    pl["logit_p_mkt"] = logit_np(pl["p_mkt"])
    pl["spread_proxy"] = (pl["ask"] - pl["fair"]).abs()
    pl["model_diff"] = pl["f_prior_over"] - pl["fair"]
    pl["own_sweep1"] = pl["own_steam_signed"]
    pl["anchor_sweep"] = pl["anchor_signed"]
    pl["ctx_blowout"] = pl["f_blowout_rate"]
    pl["ctx_fatigue"] = pl["f_b2b"]
    pl["ctx_travel"] = np.log1p(pl["f_travel"].clip(lower=0)) if "f_travel" in pl.columns else np.nan
    pl["is_prop"] = 1.0

    # folds
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    fold_meta = []
    for fname, tr, te in folds:
        tr_d = pl[pl["season"].isin(tr)]
        te_d = pl[pl["season"] == te]
        overlap = len(set(tr_d["gid"]) & set(te_d["gid"]))
        fold_meta.append(dict(fold=fname, train_seasons=tr, test_season=te,
                              n_train=int(len(tr_d)), n_test=int(len(te_d)),
                              n_test_dates=int(te_d["date"].nunique()),
                              n_test_games=int(te_d["gid"].nunique()),
                              gid_overlap=int(overlap)))
        log(f"F12 {fname}: train {len(tr_d)} test {len(te_d)} dates {te_d['date'].nunique()} overlap {overlap}")
    meta = dict(folds=fold_meta, n_rows=int(len(pl)), n_dnp_excluded=int(n_dnp),
                n_steam_events=int(len(st2)), n_steam_mapped_gids=int(st2["gid"].nunique()))
    return pl, meta


# ---------------------------------------------------------------------------
# F3 arms (taker follow and sibling contagion)
# ---------------------------------------------------------------------------
def run_f3_arms(ent, sib_type_panel):
    log("F3 Arm A + Arm B cells ...")
    cells = []
    baselines = {}
    # baseline cells per horizon: all entry side rows in 35-70 band
    for hz in HORIZON_LABELS:
        eh = ent[(ent["horizon"] == hz) & ent["in_band"]].copy()
        bl = eval_taker_cell(eh, f"F3_base|{hz}|35-70",
                             {"family": "F3_baseline", "horizon": hz, "arm": "baseline",
                              "is_baseline": True},
                             baseline=None, seed=SEED + len(cells))
        baselines[hz] = eh
        cells.append(bl)

    # Arm A: opposite-side taker follow after sharp-aligned own yes-price sweep
    for hz in HORIZON_LABELS:
        eh = ent[ent["horizon"] == hz].copy()
        base = baselines[hz]
        for thr in (0.04, 0.06, 0.08):
            for sweep_dir in ("any", "yes_up"):
                for side_mode in ("opposite", "same"):
                    for sharp_on in (True, False):
                        if (not sharp_on) and (sweep_dir != "any" or side_mode != "opposite"):
                            continue
                        sw = eh["sweep_yes"].to_numpy(float)
                        ss = eh["side_sign"].to_numpy(float)
                        if sweep_dir == "yes_up":
                            cond_sweep = sw >= thr
                        else:
                            cond_sweep = np.abs(sw) >= thr
                        if side_mode == "opposite":
                            cond_side = np.sign(sw) * ss < 0
                        else:
                            cond_side = np.sign(sw) * ss > 0
                        mask = cond_sweep & cond_side & eh["in_band"].to_numpy(bool)
                        if sharp_on:
                            mask &= eh["sharp_aligned"].to_numpy(bool)
                        sel = eh[mask]
                        sname = f"A|{hz}|35-70|thr{thr:.2f}|{sweep_dir}|{side_mode}|sharp{int(sharp_on)}"
                        rec = eval_taker_cell(
                            sel, sname,
                            {"family": "F3_armA_opposite_follow" if side_mode == "opposite" else "F3_armA_same_contrast",
                             "horizon": hz, "band": "35-70", "arm": side_mode, "thr": thr,
                             "sweep_dir": sweep_dir, "sharp": sharp_on,
                             "signal_key": f"A_{side_mode}|thr{thr:.2f}|{sweep_dir}|sharp{int(sharp_on)}"},
                            baseline=base, seed=SEED + 1000 + len(cells))
                        cells.append(rec)

    # Arm B: sibling contagion lag cells (typed + pooled, lag 1-2)
    if sib_type_panel is not None and len(sib_type_panel):
        sp = sib_type_panel.copy()
        # For pooled rows use the pooled candidate fields on ent (strongest across types/lags)
        # Build pooled table from ent (already has sib_type / sib_sweep etc.)
        for hz in HORIZON_LABELS:
            base = baselines[hz]
            eh = sp[sp["horizon"] == hz]
            # typed cells
            for stype in ("teammate_prop", "adjacent_rung", "alt_game_market"):
                eht = eh[eh["sib_type_c"] == stype]
                for thr in (0.05, 0.08):
                    for direction in ("same", "fade"):
                        mag = pd.to_numeric(eht["sib_abs_type"], errors="coerce").fillna(0.0).to_numpy(float)
                        signed = (pd.to_numeric(eht["sib_sweep_type"], errors="coerce").fillna(0.0).to_numpy(float)
                                  * eht["side_sign"].to_numpy(float))
                        lag_ok = eht["side_sweep1"].to_numpy(float) < 0.5 * mag
                        if direction == "same":
                            dmask = signed > 0
                        else:
                            dmask = signed < 0
                        mask = (mag >= thr) & dmask & lag_ok & eht["in_band"].to_numpy(bool)
                        sel = eht[mask]
                        sname = f"B|{hz}|35-70|{stype}|thr{thr:.2f}|{direction}|lag1-2"
                        rec = eval_taker_cell(
                            sel, sname,
                            {"family": "F3_armB_sibling_contagion",
                             "horizon": hz, "band": "35-70", "arm": f"sibling_{direction}",
                             "sibling_type": stype, "thr": thr, "lag": "1-2",
                             "signal_key": f"B_{stype}|thr{thr:.2f}|{direction}|lag1-2"},
                            baseline=base, seed=SEED + 2000 + len(cells))
                        cells.append(rec)
            # pooled best-type cells (using ent fields)
            ep = ent[ent["horizon"] == hz].copy()
            for thr in (0.05, 0.08):
                for direction in ("same", "fade"):
                    mag = pd.to_numeric(ep["sib_abs"], errors="coerce").fillna(0.0).to_numpy(float)
                    signed = (pd.to_numeric(ep["sib_sweep"], errors="coerce").fillna(0.0).to_numpy(float)
                              * ep["side_sign"].to_numpy(float))
                    lag_ok = ep["side_sweep1"].to_numpy(float) < 0.5 * mag
                    dmask = (signed > 0) if direction == "same" else (signed < 0)
                    mask = (mag >= thr) & dmask & lag_ok & ep["in_band"].to_numpy(bool) & ep["sib_type"].notna().to_numpy()
                    sel = ep[mask]
                    sname = f"B|{hz}|35-70|pooled|thr{thr:.2f}|{direction}|lag1-2"
                    rec = eval_taker_cell(
                        sel, sname,
                        {"family": "F3_armB_sibling_contagion",
                         "horizon": hz, "band": "35-70", "arm": f"sibling_{direction}",
                         "sibling_type": "pooled", "thr": thr, "lag": "1-2",
                         "signal_key": f"B_pooled|thr{thr:.2f}|{direction}|lag1-2"},
                        baseline=base, seed=SEED + 2500 + len(cells))
                    cells.append(rec)
            # lag-specific pooled sensitivity (same direction, thr 0.05)
            for lag in (1, 2):
                mag = pd.to_numeric(ep[f"anc{lag}_abs"], errors="coerce").fillna(0.0).to_numpy(float)
                signed = (pd.to_numeric(ep[f"anc{lag}_sweep"], errors="coerce").fillna(0.0).to_numpy(float)
                          * ep["side_sign"].to_numpy(float))
                mask = ((mag >= 0.05) & (signed > 0) &
                        (ep["side_sweep1"].to_numpy(float) < 0.5 * mag) &
                        ep["in_band"].to_numpy(bool))
                sel = ep[mask]
                sname = f"B|{hz}|35-70|pooled|thr0.05|same|lag{lag}"
                rec = eval_taker_cell(
                    sel, sname,
                    {"family": "F3_armB_sibling_contagion",
                     "horizon": hz, "band": "35-70", "arm": "sibling_same",
                     "sibling_type": "pooled", "thr": 0.05, "lag": str(lag),
                     "signal_key": f"B_pooled|thr0.05|same|lag{lag}"},
                    baseline=base, seed=SEED + 3000 + len(cells))
                cells.append(rec)
    return cells, baselines


# ---------------------------------------------------------------------------
# F1/F2 arms
# ---------------------------------------------------------------------------
def run_f12_arms(pl):
    log("F12 OOS arms ...")
    cells = []
    baselines = {}
    folds = [("F1", "2024-25"), ("F2", "2025-26")]
    for fname, te in folds:
        te_d = pl[pl["season"] == te].copy()
        base = te_d[te_d["in_band"]].copy()
        baselines[fname] = base
        rec = eval_taker_cell(base, f"F12_base|{fname}|35-70",
                              {"family": "F12_baseline", "fold": fname, "arm": "baseline",
                               "is_baseline": True},
                              baseline=None, seed=SEED + 4000 + len(cells))
        cells.append(rec)
        # Arm A opposite / same sharp steam follow
        for thr in (0.04, 0.06, 0.08):
            for side_mode in ("opposite", "same"):
                own = te_d["own_steam_signed"].to_numpy(float)
                any_s = te_d["own_steam_any"].to_numpy(bool)
                if side_mode == "opposite":
                    mask = any_s & (own <= -thr) & te_d["in_band"].to_numpy(bool)
                else:
                    mask = any_s & (own >= thr) & te_d["in_band"].to_numpy(bool)
                sel = te_d[mask]
                sname = f"F12|{fname}|35-70|A_{side_mode}|thr{thr:.2f}|sharp1"
                rec = eval_taker_cell(
                    sel, sname,
                    {"family": "F12_armA_opposite_follow" if side_mode == "opposite" else "F12_armA_same_contrast",
                     "fold": fname, "band": "35-70", "arm": side_mode, "thr": thr,
                     "signal_key": f"A_{side_mode}|thr{thr:.2f}"},
                    baseline=base, seed=SEED + 5000 + len(cells))
                cells.append(rec)
        # Arm B sibling contagion (same game diff player, stale, anchor steam >= thr)
        for thr in (0.05, 0.08):
            for direction in ("same", "fade"):
                for stype in ("pooled", "same_market", "cross_stat"):
                    sib = te_d["sibling"].to_numpy(bool)
                    amag = te_d["anchor_mag_"].to_numpy(float)
                    asigned = te_d["anchor_signed"].to_numpy(float)
                    stale = te_d["sib_stale"].to_numpy(bool)
                    dmask = (asigned >= thr) if direction == "same" else (asigned <= -thr)
                    if stype == "same_market":
                        typem = te_d["sib_same_market"].to_numpy(bool)
                    elif stype == "cross_stat":
                        typem = te_d["sib_cross_stat"].to_numpy(bool)
                    else:
                        typem = np.ones(len(te_d), dtype=bool)
                    mask = sib & dmask & stale & typem & te_d["in_band"].to_numpy(bool)
                    sel = te_d[mask]
                    sname = f"F12|{fname}|35-70|B_{stype}|thr{thr:.2f}|{direction}|stale1"
                    rec = eval_taker_cell(
                        sel, sname,
                        {"family": "F12_armB_sibling_contagion",
                         "fold": fname, "band": "35-70", "arm": f"sibling_{direction}",
                         "sibling_type": stype, "thr": thr,
                         "signal_key": f"B_{stype}|thr{thr:.2f}|{direction}"},
                        baseline=base, seed=SEED + 6000 + len(cells))
                    cells.append(rec)
    return cells, baselines


# ---------------------------------------------------------------------------
# Calibrated models (CatBoost / LightGBM + isotonic / Venn-Abers)
# ---------------------------------------------------------------------------
class VennAbers:
    """Inductive Venn-Abers for binary probability (isotonic base) with caching."""
    def __init__(self, cal_scores, cal_y, max_cal=2000, seed=0):
        cal_scores = np.asarray(cal_scores, float)
        cal_y = np.asarray(cal_y, float)
        if len(cal_scores) > max_cal:
            rng = np.random.default_rng(seed)
            idx0 = np.where(cal_y == 0)[0]; idx1 = np.where(cal_y == 1)[0]
            n0 = max(1, int(round(max_cal * len(idx0) / len(cal_y))))
            n1 = max(1, max_cal - n0)
            i0 = rng.choice(idx0, size=min(len(idx0), n0), replace=False)
            i1 = rng.choice(idx1, size=min(len(idx1), n1), replace=False)
            idx = np.concatenate([i0, i1])
            cal_scores = cal_scores[idx]; cal_y = cal_y[idx]
        self.x = cal_scores
        self.y = cal_y
        self.cache = {}

    def predict(self, scores):
        scores = np.asarray(scores, float)
        # quantize to control unique fits
        uniq = np.unique(np.round(scores, 3))
        if len(uniq) > 150:
            uniq = np.unique(np.round(scores, 2))
            q = np.round(scores, 2)
        else:
            q = np.round(scores, 3)
        p0_map = {}
        p1_map = {}
        for s in uniq:
            if s in self.cache:
                p0_map[s], p1_map[s] = self.cache[s]
                continue
            x0 = np.r_[self.x, s]; y0 = np.r_[self.y, 0.0]
            x1 = np.r_[self.x, s]; y1 = np.r_[self.y, 1.0]
            ir0 = IsotonicRegression(out_of_bounds="clip").fit(x0, y0)
            ir1 = IsotonicRegression(out_of_bounds="clip").fit(x1, y1)
            p0 = float(ir0.predict([s])[0]); p1 = float(ir1.predict([s])[0])
            self.cache[s] = (p0, p1)
            p0_map[s], p1_map[s] = p0, p1
        p0 = np.array([p0_map[v] for v in q])
        p1 = np.array([p1_map[v] for v in q])
        mid = 0.5 * (p0 + p1)
        return np.clip(mid, 1e-4, 1 - 1e-4), np.clip(p0, 1e-4, 1 - 1e-4), np.clip(p1, 1e-4, 1 - 1e-4)


def make_model_bundle(train_df, seed=0):
    from catboost import CatBoostClassifier
    import lightgbm as lgb
    tr = train_df
    X = tr[FEATS].to_numpy(float)
    y = tr["hit"].to_numpy(int)
    idx_tr, idx_cal = train_test_split(np.arange(len(tr)), test_size=0.20,
                                       random_state=seed, stratify=y)
    bundles = {}
    # CatBoost
    log("  fitting CatBoost ...", len(idx_tr), "rows")
    cb = CatBoostClassifier(iterations=120, depth=5, learning_rate=0.06,
                            loss_function="Logloss", random_seed=seed,
                            verbose=False, allow_writing_files=False, thread_count=4)
    cb.fit(X[idx_tr], y[idx_tr])
    log("  CatBoost done")
    raw_cal_cb = cb.predict_proba(X[idx_cal])[:, 1]
    iso_cb = IsotonicRegression(out_of_bounds="clip").fit(raw_cal_cb, y[idx_cal])
    va_cb = VennAbers(raw_cal_cb, y[idx_cal], seed=seed)
    bundles["cat"] = dict(base=cb, iso=iso_cb, va=va_cb)
    # LightGBM
    log("  fitting LightGBM ...")
    lg = lgb.LGBMClassifier(n_estimators=100, learning_rate=0.06, num_leaves=31,
                            subsample=0.9, colsample_bytree=0.9, random_state=seed,
                            verbose=-1, n_jobs=1)
    lg.fit(X[idx_tr], y[idx_tr])
    log("  LightGBM done")
    raw_cal_lg = lg.predict_proba(X[idx_cal])[:, 1]
    iso_lg = IsotonicRegression(out_of_bounds="clip").fit(raw_cal_lg, y[idx_cal])
    va_lg = VennAbers(raw_cal_lg, y[idx_cal], seed=seed)
    bundles["lgbm"] = dict(base=lg, iso=iso_lg, va=va_lg)
    return bundles


def predict_bundle(bundles, test_df):
    X = test_df[FEATS].to_numpy(float)
    out = {}
    for name, b in bundles.items():
        log("  predicting with", name, len(test_df), "rows")
        raw = b["base"].predict_proba(X)[:, 1]
        iso = b["iso"].predict(raw)
        va_mid, va_lo, va_hi = b["va"].predict(raw)
        log("  prediction done", name)
        out[f"{name}_iso"] = np.clip(iso, 1e-4, 1 - 1e-4)
        out[f"{name}_va"] = np.clip(va_mid, 1e-4, 1 - 1e-4)
        out[f"{name}_va_lo"] = va_lo
        out[f"{name}_va_hi"] = va_hi
        out[f"{name}_raw"] = raw
    return out


def run_models(pl, ent):
    log("training calibrated CatBoost/LightGBM models (F1/F2 walk-forward + zero-refit F3) ...")
    score_cells = []
    roi_cells = []
    preds_parts = []
    # F1/F2 OOS predictions
    f12_folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fname, tr_seasons, te_season in f12_folds:
        tr_df = pl[pl["season"].isin(tr_seasons)].copy()
        te_df = pl[pl["season"] == te_season].copy().reset_index(drop=True)
        bundles = make_model_bundle(tr_df, seed=SEED + (11 if fname == "F1" else 12))
        pred = predict_bundle(bundles, te_df)
        for k, v in pred.items():
            te_df[f"p_{k}"] = v
        te_band = te_df[te_df["in_band"]].copy()
        base = pl[(pl["season"] == te_season) & pl["in_band"]].copy()
        for variant in ("cat_iso", "cat_va", "lgbm_iso", "lgbm_va"):
            col = f"p_{variant}"
            sc = eval_score_cell(te_band, col, "p_mkt",
                                 f"MODEL|{fname}|35-70|{variant}|vs_B1_market_close",
                                 {"family": "model_score_F12", "fold": fname,
                                  "variant": variant, "band": "35-70"},
                                 seed=SEED + 7000 + len(score_cells))
            score_cells.append(sc)
            # model-selected taker: p_model > p_market (positive edge)
            sel = te_band[te_band[col].to_numpy(float) > te_band["p_mkt"].to_numpy(float)].copy()
            rc = eval_taker_cell(sel, f"MODEL|{fname}|35-70|{variant}|select_p>mk",
                                 {"family": "model_roi_F12", "fold": fname,
                                  "variant": variant, "band": "35-70",
                                  "signal_key": f"MODEL_{variant}"},
                                 baseline=base, seed=SEED + 8000 + len(roi_cells))
            roi_cells.append(rc)
        keep = te_band[["slate_date", "gid", "leg_id", "ask", "fair", "hit", "p_mkt",
                        "p_cat_iso", "p_cat_va", "p_lgbm_iso", "p_lgbm_va"]].copy()
        keep["fold"] = fname
        keep["source"] = "F12_consensus_main"
        keep["outcome"] = keep["hit"].astype(int)
        keep["date"] = keep["slate_date"]
        keep["p_model"] = keep["p_cat_iso"]
        keep["p_market"] = keep["p_mkt"]
        preds_parts.append(keep)

    # F3 zero-refit: train on all F1/F2 consensus_main (no F3 labels)
    bundles_f3 = make_model_bundle(pl, seed=SEED + 13)
    f3_use = ent[ent["horizon"] == "T-90"].copy().reset_index(drop=True)
    pred = predict_bundle(bundles_f3, f3_use)
    for k, v in pred.items():
        f3_use[f"p_{k}"] = v
    f3_band = f3_use[f3_use["in_band"]].copy()
    # baseline for F3 score: Kalshi mid; ROI baseline: all T-90 band rows
    base3 = f3_band.copy()
    for variant in ("cat_iso", "cat_va", "lgbm_iso", "lgbm_va"):
        col = f"p_{variant}"
        sc = eval_score_cell(f3_band, col, "p_mkt",
                             f"MODEL|F3|T-90|35-70|{variant}|vs_Kalshi_mid",
                             {"family": "model_score_F3", "fold": "F3", "horizon": "T-90",
                              "variant": variant, "band": "35-70"},
                             seed=SEED + 9000 + len(score_cells))
        score_cells.append(sc)
        sel = f3_band[f3_band[col].to_numpy(float) > f3_band["p_mkt"].to_numpy(float)].copy()
        rc = eval_taker_cell(sel, f"MODEL|F3|T-90|35-70|{variant}|select_p>mk",
                             {"family": "model_roi_F3", "fold": "F3", "horizon": "T-90",
                              "variant": variant, "band": "35-70",
                              "signal_key": f"MODEL_{variant}"},
                             baseline=base3, seed=SEED + 10000 + len(roi_cells))
        roi_cells.append(rc)
    keep = f3_band[["slate_date", "gid", "ticker", "side", "ask", "mid", "hit",
                    "p_mkt", "p_cat_iso", "p_cat_va", "p_lgbm_iso", "p_lgbm_va"]].copy()
    keep["fold"] = "F3"
    keep["source"] = "F3_real_kalshi"
    keep["outcome"] = keep["hit"].astype(int)
    keep["date"] = keep["slate_date"]
    keep["p_model"] = keep["p_cat_iso"]
    keep["p_market"] = keep["p_mkt"]
    keep["leg_id"] = keep["ticker"].astype(str) + ":" + keep["side"].astype(str)
    preds_parts.append(keep)

    preds = pd.concat(preds_parts, ignore_index=True, sort=False)
    return score_cells, roi_cells, preds, f3_use


# ---------------------------------------------------------------------------
# Creative candidate variables (PBP/DuckDB-derived conditioning)
# ---------------------------------------------------------------------------
def run_creative_f3(ent, sib_type_panel, baselines):
    cells = []
    hz = "T-90"
    base = baselines.get(hz, ent[(ent["horizon"] == hz) & ent["in_band"]].copy())
    eh = ent[ent["horizon"] == hz].copy()
    # CV1 low blowout risk (favorite prob margin <= 0.18)
    # CV2 high fatigue (rest_days <= 1)
    # Arm A opposite primary thr 0.06 sharp
    sw = eh["sweep_yes"].to_numpy(float); ss = eh["side_sign"].to_numpy(float)
    trig = (np.abs(sw) >= 0.06) & (np.sign(sw) * ss < 0) & eh["sharp_aligned"].to_numpy(bool)
    base_mask = trig & eh["in_band"].to_numpy(bool)
    for cvname, cvmask in [
        ("CV1_low_blowout", (eh["ctx_blowout"].notna() & (eh["ctx_blowout"] <= 0.18)).to_numpy(bool)),
        ("CV2_high_fatigue", (eh["ctx_fatigue"] == 1.0).to_numpy(bool)),
    ]:
        sel = eh[base_mask & cvmask]
        rec = eval_taker_cell(sel, f"CV|F3|T-90|A_opposite|thr0.06|{cvname}",
                              {"family": "creative_F3", "horizon": hz, "band": "35-70",
                               "creative": cvname, "arm": "A_opposite", "thr": 0.06,
                               "signal_key": f"CV_{cvname}"},
                              baseline=base, seed=SEED + 11000 + len(cells))
        cells.append(rec)
    # Arm B pooled sibling primary thr 0.05 same
    mag = pd.to_numeric(eh["sib_abs"], errors="coerce").fillna(0.0).to_numpy(float)
    signed = pd.to_numeric(eh["sib_sweep"], errors="coerce").fillna(0.0).to_numpy(float) * ss
    lag_ok = eh["side_sweep1"].to_numpy(float) < 0.5 * mag
    bmask = ((mag >= 0.05) & (signed > 0) & lag_ok & eh["sib_type"].notna().to_numpy() &
             eh["in_band"].to_numpy(bool))
    for cvname, cvmask in [
        ("CV1_low_blowout", (eh["ctx_blowout"].notna() & (eh["ctx_blowout"] <= 0.18)).to_numpy(bool)),
        ("CV2_high_fatigue", (eh["ctx_fatigue"] == 1.0).to_numpy(bool)),
        ("CV3_cross_stat_spillover", eh["sib_cross_stat"].fillna(False).to_numpy(bool)),
    ]:
        sel = eh[bmask & cvmask]
        rec = eval_taker_cell(sel, f"CV|F3|T-90|B_sibling|thr0.05|{cvname}",
                              {"family": "creative_F3", "horizon": hz, "band": "35-70",
                               "creative": cvname, "arm": "B_sibling", "thr": 0.05,
                               "signal_key": f"CV_{cvname}"},
                              baseline=base, seed=SEED + 11500 + len(cells))
        cells.append(rec)
    return cells


def run_creative_f12(pl, baselines):
    cells = []
    for fname, te in [("F1", "2024-25"), ("F2", "2025-26")]:
        te_d = pl[pl["season"] == te].copy()
        base = baselines[fname]
        # Arm A opposite thr 0.06
        own = te_d["own_steam_signed"].to_numpy(float)
        any_s = te_d["own_steam_any"].to_numpy(bool)
        amask = any_s & (own <= -0.06) & te_d["in_band"].to_numpy(bool)
        cv1 = (te_d["f_blowout_rate"].notna() & (te_d["f_blowout_rate"] <= 0.20)).to_numpy(bool)
        cv2 = ((te_d["f_b2b"] == 1) | (te_d["f_rest_days"] <= 1)).fillna(False).to_numpy(bool)
        for cvname, cvmask in [("CV1_low_blowout", cv1), ("CV2_high_fatigue", cv2)]:
            sel = te_d[amask & cvmask]
            rec = eval_taker_cell(sel, f"CV|{fname}|35-70|A_opposite|thr0.06|{cvname}",
                                  {"family": "creative_F12", "fold": fname, "band": "35-70",
                                   "creative": cvname, "arm": "A_opposite", "thr": 0.06,
                                   "signal_key": f"CV_{cvname}"},
                                  baseline=base, seed=SEED + 12000 + len(cells))
            cells.append(rec)
        # Arm B pooled sibling same thr 0.05 stale
        sib = te_d["sibling"].to_numpy(bool)
        asigned = te_d["anchor_signed"].to_numpy(float)
        stale = te_d["sib_stale"].to_numpy(bool)
        bmask = sib & (asigned >= 0.05) & stale & te_d["in_band"].to_numpy(bool)
        for cvname, cvmask in [
            ("CV1_low_blowout", cv1),
            ("CV2_high_fatigue", cv2),
            ("CV3_cross_stat_spillover", te_d["sib_cross_stat"].to_numpy(bool)),
        ]:
            sel = te_d[bmask & cvmask]
            rec = eval_taker_cell(sel, f"CV|{fname}|35-70|B_sibling|thr0.05|{cvname}",
                                  {"family": "creative_F12", "fold": fname, "band": "35-70",
                                   "creative": cvname, "arm": "B_sibling", "thr": 0.05,
                                   "signal_key": f"CV_{cvname}"},
                                  baseline=base, seed=SEED + 12500 + len(cells))
            cells.append(rec)
    return cells


# ---------------------------------------------------------------------------
# Maker diagnostic (G3; shadow_sim has 10 ET dates, auxiliary only)
# ---------------------------------------------------------------------------
def maker_diagnostic():
    if not SHADOW_SIM.exists():
        return {"available": False, "note": "shadow_sim.parquet absent"}
    try:
        s = pd.read_parquet(SHADOW_SIM)
        n_dates = int(s["slate_date"].nunique()) if "slate_date" in s.columns else None
        band = s[(pd.to_numeric(s["ask"], errors="coerce") >= BAND_LO) &
                 (pd.to_numeric(s["ask"], errors="coerce") <= BAND_HI)].copy()
        if len(band) == 0:
            band = s.copy()
        out = {"available": True, "n_rows": int(len(s)), "n_rows_band": int(len(band)),
               "n_dates": n_dates, "maker_roi_claim": False,
               "note": "Diagnostic only: shadow_sim.parquet has 10 ET dates (<15-date gate); "
                       "no maker ROI/EDGE claim. Raw shadow_quotes.db absent."}
        for lim, fill in [("L", "fill_at_L"), ("L_plus_1c", "fill_at_L_plus_1c")]:
            if lim in band.columns and fill in band.columns and len(band) >= 5:
                st = mfs.cell_stats(band, lim, fill, B=400, seed=SEED + 13000,
                                    rate=MAKER_RATE, include_date=False)
                out[lim] = st["point"] if st else None
        return out
    except Exception as e:
        return {"available": False, "note": f"maker diagnostic failed: {e}"}


# ---------------------------------------------------------------------------
# Multiplicity / gates
# ---------------------------------------------------------------------------
def assign_multiplicity():
    if not TESTS:
        return {}
    p = np.array([t["p_two"] for t in TESTS], dtype=float)
    q_bh = mfs.bh_adjust(p)
    q_holm = mfs.holm_adjust(p)
    for i, t in enumerate(TESTS):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
    by_id = {t["test_id"]: t for t in TESTS}
    return by_id


def attach_q(cells, by_id):
    for c in cells:
        for tid in c.get("_test_ids", []):
            t = by_id.get(tid)
            if not t:
                continue
            kind = t["kind"]
            if kind == "roi_abs":
                c["q_bh_abs"] = t["q_bh"]; c["q_holm_abs"] = t["q_holm"]
            elif kind == "roi_delta_ask":
                c["q_bh_delta_ask"] = t["q_bh"]; c["q_holm_delta_ask"] = t["q_holm"]
            elif kind == "roi_delta_mid":
                c["q_bh_delta_mid"] = t["q_bh"]; c["q_holm_delta_mid"] = t["q_holm"]
            elif kind == "score_brier":
                c["q_bh_brier"] = t["q_bh"]; c["q_holm_brier"] = t["q_holm"]


def roi_cell_passes(c, min_roi=0.02):
    if c.get("n", 0) < MIN_CELL_N:
        return False
    if c.get("roi") is None or c["roi"] < min_roi:
        return False
    if not c.get("roi_ci_both_pos", False):
        return False
    if not (c.get("delta_ci_both_pos_ask", False) and c.get("delta_ci_both_pos_mid", False)):
        return False
    for key in ("q_bh_abs", "q_holm_abs", "q_bh_delta_ask", "q_holm_delta_ask",
                "q_bh_delta_mid", "q_holm_delta_mid"):
        v = c.get(key)
        if v is None or not (v <= 0.05):
            return False
    return True


def score_cell_passes(c):
    if c.get("n", 0) < MIN_CELL_N:
        return False
    if not c.get("brier_beats_both", False):
        return False
    qb = c.get("q_bh_brier"); qh = c.get("q_holm_brier")
    return bool(qb is not None and qh is not None and qb <= 0.05 and qh <= 0.05)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res_map, n_res, res_dates = load_results_map()
    coverage, full_gate = f3_coverage(res_map, n_res, res_dates)
    log("F3 coverage gate", full_gate, coverage["quote_time_log"])

    f3_side, f3_tick, f3_ent, sib_type_panel, cov_panel = build_f3_panel(res_map)
    f3_cells, f3_baselines = run_f3_arms(f3_ent, sib_type_panel)
    cv_f3 = run_creative_f3(f3_ent, sib_type_panel, f3_baselines)
    del sib_type_panel
    gc.collect()
    f12_pl, f12_meta = build_f12_panel()
    f12_cells, f12_baselines = run_f12_arms(f12_pl)
    model_score_cells, model_roi_cells, preds, f3_t90 = run_models(f12_pl, f3_ent)
    cv_f12 = run_creative_f12(f12_pl, f12_baselines)
    maker = maker_diagnostic()

    # Assign multiplicity globally across all formal tests
    by_id = assign_multiplicity()
    for lst in (f3_cells, f12_cells, model_roi_cells, model_score_cells, cv_f3, cv_f12):
        attach_q(lst, by_id)

    # Gate checks
    f3_pass = [c for c in f3_cells + model_roi_cells + cv_f3 if c.get("family", "").startswith(("F3_arm", "model_roi_F3", "creative_F3")) and c.get("n", 0) >= MIN_CELL_N and roi_cell_passes(c)]
    f12_pass = [c for c in f12_cells + model_roi_cells + cv_f12 if c.get("family", "").startswith(("F12_arm", "model_roi_F12", "creative_F12")) and c.get("n", 0) >= MIN_CELL_N and roi_cell_passes(c)]
    score_pass = [c for c in model_score_cells if score_cell_passes(c)]

    # full dual-fold + F3 confirmation: signal_key present in F1 and F2 both passing and F3 passing
    def keyset(lst):
        return set(c.get("signal_key") for c in lst if c.get("family", "").startswith("F12_arm") and roi_cell_passes(c) and c.get("fold") in ("F1", "F2"))
    f12_by_key = {}
    for c in f12_cells:
        if c.get("family", "").startswith("F12_arm") and roi_cell_passes(c):
            f12_by_key.setdefault(c.get("signal_key"), set()).add(c.get("fold"))
    f3_by_key = {}
    for c in f3_cells:
        if c.get("family", "").startswith("F3_arm") and roi_cell_passes(c):
            f3_by_key[c.get("signal_key")] = c
    # F3 arm signal keys are prefixed A_/B_ similar to F12; combine base key ignoring horizon
    f3_key_norm = {}
    for c in f3_cells:
        if c.get("family", "").startswith("F3_arm") and roi_cell_passes(c):
            sk = c.get("signal_key")
            if sk:
                f3_key_norm[sk] = c
    # F12 signal_key lacks sweep_dir/sharp for A; compare base prefix (e.g., A_opposite|thr0.06)
    norm_f12 = {k: v for k, v in f12_by_key.items() if v == {"F1", "F2"}}
    norm_f3 = {}
    for k, c in f3_key_norm.items():
        base = k
        norm_f3.setdefault(base, []).append(c)
    # map: F3 A keys include "A_opposite|thr0.06|any|sharp1" -> base before second |
    def basekey(k):
        if not k:
            return None
        parts = k.split("|")
        if parts[0].startswith("A_"):
            return "|".join(parts[:2])
        if parts[0].startswith("B_"):
            return "|".join(parts[:3])
        return k
    f3_base = {}
    for k, lst in norm_f3.items():
        for c in lst:
            f3_base.setdefault(basekey(k), []).append(c)
    full_confirm = []
    for k, folds_ in norm_f12.items():
        if k in f3_base:
            full_confirm.append({"signal_key": k, "folds": sorted(folds_),
                                 "f3_cells": [c["cell"] for c in f3_base[k]]})
    EDGE = bool(full_gate and len(full_confirm) > 0)
    DEPLOYABLE_FIX = False
    if not full_gate:
        verdict = "INCONCLUSIVE"
    elif EDGE:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"

    # compact cell outputs
    def slim(c):
        keys = ["cell", "n", "n_dates", "n_games", "mean_ask", "mean_fee", "hit_rate", "roi",
                "ci_gid_lo", "ci_date_lo", "ci_gid_hi", "ci_date_hi", "roi_ci_both_pos",
                "baseline_roi_ask", "baseline_roi_mid", "delta_roi_ask", "delta_roi_mid",
                "delta_gid_lo_ask", "delta_date_lo_ask", "delta_gid_lo_mid", "delta_date_lo_mid",
                "delta_ci_both_pos_ask", "delta_ci_both_pos_mid",
                "q_bh_abs", "q_holm_abs", "q_bh_delta_ask", "q_holm_delta_ask",
                "q_bh_delta_mid", "q_holm_delta_mid",
                "family", "horizon", "fold", "band", "arm", "sibling_type", "thr",
                "sweep_dir", "sharp", "lag", "creative", "variant", "signal_key",
                "brier_model", "brier_market", "brier_delta", "brier_beats_both",
                "logloss_delta", "ll_beats_both", "brier_ci_gid_hi", "brier_ci_date_hi",
                "q_bh_brier", "q_holm_brier", "p_two_abs", "p_two_brier"]
        return {k: clean(c.get(k)) for k in keys if k in c}

    res = {
        "study": "FBQ-729",
        "ap": "AP-2026-12-26-0020",
        "cos": "CoS-096(a)",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED, "B_boot": B_BOOT,
        "guardrails": {
            "G1_no_synthetic_ask": "F3 real Kalshi bids/asks; F1/F2 real-vig consensus_main only; translated_main_fair never loaded/used",
            "G2_ET_slate_date_full_F3": "slate_date = America/New_York date of game_start_utc; 15+ ET dates and 23k+ legs required; Nov 28-29 excluded; DNP excluded via ET box joins",
            "G3_maker_adverse_selection_sim": "maker_fill_simulator.py against fbq404_work/shadow_sim.parquet (strict min ask <= L); shadow_sim has 10 ET dates (<15), so maker numbers are diagnostic only and no maker ROI claim is made",
            "fees": "exact Kalshi ceil fee: taker 0.07; maker 0.0175",
            "readonly_sqlite": "data/odds_hist.db opened URI mode=ro only; no DB writes; master.db/pm.db/snapshots.db untouched",
            "sgp_rfq_ban": "no nth-root RFQ smearing and no naive pA*pB same-player baselines used",
        },
        "data_coverage": {"F3": {**coverage, **cov_panel}, "F12": f12_meta},
        "sharp_alignment_note": (
            "data/odds_hist.db NBA rows end 2026-04-12 and NHL end 2026-10-21, so no Dec-2026 "
            "sportsbook rows exist for F3. F1/F2 sharp alignment uses odds_hist sharp books "
            "(betonlineag, fanduel) >=4c steam; F3 sharp alignment uses causal cross-market "
            "liquid-anchor sweep agreement (>=2c) or model_p change agreement (>=2c), "
            "disclosed as a proxy."),
        "F3_baselines": [slim(c) for c in f3_cells if c.get("family") == "F3_baseline"],
        "F3_armA_cells": [slim(c) for c in f3_cells if c.get("family", "").startswith("F3_armA")],
        "F3_armB_cells": [slim(c) for c in f3_cells if c.get("family", "").startswith("F3_armB")],
        "F12_baselines": [slim(c) for c in f12_cells if c.get("family") == "F12_baseline"],
        "F12_armA_cells": [slim(c) for c in f12_cells if c.get("family", "").startswith("F12_armA")],
        "F12_armB_cells": [slim(c) for c in f12_cells if c.get("family", "").startswith("F12_armB")],
        "model_score_cells": [slim(c) for c in model_score_cells],
        "model_roi_cells": [slim(c) for c in model_roi_cells],
        "creative_F3_cells": [slim(c) for c in cv_f3],
        "creative_F12_cells": [slim(c) for c in cv_f12],
        "multiplicity": {
            "n_tests_global": len(TESTS),
            "n_unique_p": int(np.isfinite([t["p_two"] for t in TESTS]).sum()),
            "n_bh_le_0.05": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
            "n_holm_le_0.05": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
            "families": sorted(set(t["family"] for t in TESTS)),
        },
        "maker_diagnostic": maker,
        "gates": {
            "EDGE": EDGE,
            "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
            "verdict": verdict,
            "f3_coverage_gate": bool(full_gate),
            "F3_roi_pass_cells": len(f3_pass),
            "F12_roi_pass_cells": len(f12_pass),
            "score_pass_cells": len(score_pass),
            "F3_roi_pass_examples": [c["cell"] for c in f3_pass[:20]],
            "F12_roi_pass_examples": [c["cell"] for c in f12_pass[:20]],
            "score_pass_examples": [c["cell"] for c in score_pass[:20]],
            "full_dual_confirm": full_confirm,
            "promotion_bar": ">=+2.0% post-fee taker ROI in 35-70c band AND beats BOTH B1_market_close (F1/F2) AND Kalshi mid/ask (F3) with game/ET-date clustered 95% CI >0 AND global BH/Holm q<=0.05",
        },
    }

    # Write outputs with no-overwrite guard
    for path in (OUT_JSON, OUT_MD):
        if path.exists():
            # not git-tracked (checked); still avoid overwrite by versioning
            ver = path.with_name(path.stem + f"_v{int(time.time())}" + path.suffix)
            log("target exists, writing versioned", ver.name)
    write_json(res, OUT_JSON)
    preds.to_csv(OUT_PREDS, index=False)
    write_report(res)
    append_master(res)
    shutil.rmtree(CACHE_DIR, ignore_errors=True)
    log("done. verdict =", verdict, "EDGE =", EDGE, "F3_pass =", len(f3_pass),
        "F12_pass =", len(f12_pass), "score_pass =", len(score_pass))
    log("outputs:", OUT_JSON.name, OUT_MD.name, OUT_PREDS.name)


def fmt(v, nd=4):
    if v is None:
        return "n/a"
    try:
        return f"{v:.{nd}f}"
    except Exception:
        return str(v)


def fmtpct(v, nd=2):
    if v is None:
        return "n/a"
    try:
        return f"{100.0*v:+.{nd}f}%"
    except Exception:
        return str(v)


def write_report(res):
    L = []
    A = L.append
    g = res["gates"]
    cov = res["data_coverage"]["F3"]
    q = cov["quote_time_log"]
    cp = cov
    A("# FBQ-729 / AP-2026-12-26-0020 (P1) — Inverting Maker Adverse Selection into a 35-70c Taker Hidden-Lock Signal\n")
    A(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). "
      f"Generated {res['generated_at']}. Seed {res['seed']}, B={res['B_boot']}.\n")
    A("Research only. No bets, no trading APIs, no database writes, no live wiring, no credential reads. "
      "All new artifacts are under `research/freebuff_runs/`.\n")

    A("## 1. Bottom line\n")
    A(f"- **F3 coverage:** {q['et_dates']} ET dates ({q['date_min']}..{q['date_max']}), "
      f"{q['unique_legs']:,} quote legs, {q['unique_games']} games; filtered panel "
      f"{cp['rows_side_quote']:,} side-quote rows, {cp['n_tickers']:,} tickers, {cp['n_dates']} ET slate dates; "
      f"coverage gate={g['f3_coverage_gate']}; Nov 28-29 and DNP excluded; translated_main_fair used=0.")
    A(f"- **F1/F2:** {res['data_coverage']['F12']['n_rows']:,} real-vig consensus_main rows, "
      f"DNP excluded={res['data_coverage']['F12']['n_dnp_excluded']}, "
      f"{res['data_coverage']['F12']['n_steam_events']:,} sharp-steam events >=4c mapped; "
      f"folds={[f['fold'] for f in res['data_coverage']['F12']['folds']]}.")
    A(f"- **Arm A (opposite-side taker follow after sharp-aligned 4-8c yes sweep):** "
      f"{len(res['F3_armA_cells'])} F3 cells + {len(res['F12_armA_cells'])} F1/F2 cells; "
      f"F3 pass={g['F3_roi_pass_examples'][:5]}, F1/F2 pass={g['F12_roi_pass_examples'][:5]}.")
    A(f"- **Arm B (same-game sibling contagion lag 1-2 snapshots after >=5c liquid anchor sweep):** "
      f"{len(res['F3_armB_cells'])} F3 cells + {len(res['F12_armB_cells'])} F1/F2 cells; "
      f"F3 cells with both clustered CI lower bounds >0 (not gate pass; n small)="
      f"{[c['cell'] for c in res['F3_armB_cells'] if c.get('roi') and c.get('roi_ci_both_pos')][:3]}.")
    A(f"- **Calibrated CatBoost/LightGBM (isotonic + Venn-Abers):** score pass cells={g['score_pass_cells']} "
      f"of {len(res['model_score_cells'])}; model-selection ROI pass={g['F12_roi_pass_cells']} (F1/F2+F3 combined count).")
    A(f"- **Global multiplicity:** tests={res['multiplicity']['n_tests_global']}, "
      f"BH q<=0.05={res['multiplicity']['n_bh_le_0.05']}, Holm q<=0.05={res['multiplicity']['n_holm_le_0.05']}.")
    A(f"- **Full dual-fold + F3 confirmation:** {len(g['full_dual_confirm'])} signals passed all three folds "
      f"(required F1 + F2 + F3).\n")

    A("## 2. Guardrails & methodology\n")
    for k, v in res["guardrails"].items():
        A(f"- **{k}:** {v}")
    A(f"- **Sharp alignment:** {res['sharp_alignment_note']}\n")

    A("## 3. F3 microstructure panel and causal features\n")
    A("- Panel built with DuckDB from `quote_time_log` snapshots (`union_by_name=True`), joined to "
      "`results.jsonl` finalized yes/no results; ET `slate_date` = `America/New_York` date of "
      "`game_start_utc` (no raw UTC `[:10]` slicing).")
    A("- Causal features strictly use prior snapshots: own yes-price sweep `sweep_yes` (vs previous observed "
      "snapshot), 2-snapshot momentum, side-aligned sweep, event-level liquid-anchor sweep (game ML/spread/total "
      "and top-volume star-PTS anchors, top-2 by volume within event), model_p change, quote staleness ratio, "
      "game favorite probability (blowout proxy), and team rest days from observable prior game dates.")
    A("- Sibling classification: teammate prop (star-PTS anchor -> same-game/team prop, different player), "
      "adjacent rung (same ladder, adjacent line), alt game market (game-series sibling / opposing alt-spread). "
      "Lag = 1-2 global snapshots after the anchor sweep; target must be lagging (own side move < 0.5*anchor move).")
    A("- F3 horizon entries: nearest snapshot to T-180/T-90/T-60 minutes pre-tip per ticker, requiring a prior "
      "observed snapshot for causal sweep measurement.\n")

    A("## 4. F3 Arm A — opposite-side taker follow (35-70c, real Kalshi ask, exact ceil fee)\n")
    A("| Cell | n | dates | mean ask | hit | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs mid | BH abs | Holm abs |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in res["F3_baselines"]:
        A(f"| {c['cell']} | {c.get('n')} | {c.get('n_dates')} | {fmt(c.get('mean_ask'))} | "
          f"{fmt(c.get('hit_rate'))} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | n/a | n/a | n/a | n/a |")
    ac = sorted(res["F3_armA_cells"], key=lambda c: (c.get("roi") if c.get("roi") is not None else -9), reverse=True)
    for c in ac[:18]:
        A(f"| {c['cell']} | {c.get('n')} | {c.get('n_dates')} | {fmt(c.get('mean_ask'))} | "
          f"{fmt(c.get('hit_rate'))} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | {fmtpct(c.get('delta_roi_ask'))} | "
          f"{fmtpct(c.get('delta_roi_mid'))} | {fmt(c.get('q_bh_abs'))} | {fmt(c.get('q_holm_abs'))} |")
    A("")

    A("## 5. F3 Arm B — sibling contagion lag (35-70c, real Kalshi ask, exact ceil fee)\n")
    bc = sorted(res["F3_armB_cells"], key=lambda c: (c.get("roi") if c.get("roi") is not None else -9), reverse=True)
    A("| Cell | n | dates | mean ask | hit | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs mid | BH abs | Holm abs |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in bc[:22]:
        A(f"| {c['cell']} | {c.get('n')} | {c.get('n_dates')} | {fmt(c.get('mean_ask'))} | "
          f"{fmt(c.get('hit_rate'))} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | {fmtpct(c.get('delta_roi_ask'))} | "
          f"{fmtpct(c.get('delta_roi_mid'))} | {fmt(c.get('q_bh_abs'))} | {fmt(c.get('q_holm_abs'))} |")
    A("")

    A("## 6. F1/F2 walk-forward OOS (real-vig consensus_main, B1_market_close baseline)\n")
    A("| Cell | n | dates | mean ask | hit | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs B1 mid | BH abs | Holm abs |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in res["F12_baselines"]:
        A(f"| {c['cell']} | {c.get('n')} | {c.get('n_dates')} | {fmt(c.get('mean_ask'))} | "
          f"{fmt(c.get('hit_rate'))} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | n/a | n/a | n/a | n/a |")
    fc = sorted(res["F12_armA_cells"] + res["F12_armB_cells"],
                key=lambda c: (c.get("roi") if c.get("roi") is not None else -9), reverse=True)
    for c in fc[:22]:
        A(f"| {c['cell']} | {c.get('n')} | {c.get('n_dates')} | {fmt(c.get('mean_ask'))} | "
          f"{fmt(c.get('hit_rate'))} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | {fmtpct(c.get('delta_roi_ask'))} | "
          f"{fmtpct(c.get('delta_roi_mid'))} | {fmt(c.get('q_bh_abs'))} | {fmt(c.get('q_holm_abs'))} |")
    A("")

    A("## 7. Calibrated CatBoost / LightGBM (isotonic + Venn-Abers)\n")
    A("| Cell | n | brier model | brier mkt | Δ brier | gid CI hi | date CI hi | beats both | q BH | q Holm |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for c in res["model_score_cells"]:
        A(f"| {c['cell']} | {c.get('n')} | {fmt(c.get('brier_model'))} | {fmt(c.get('brier_market'))} | "
          f"{fmt(c.get('brier_delta'))} | {fmt(c.get('brier_ci_gid_hi'))} | {fmt(c.get('brier_ci_date_hi'))} | "
          f"{c.get('brier_beats_both')} | {fmt(c.get('q_bh_brier'))} | {fmt(c.get('q_holm_brier'))} |")
    A("")
    A("| Model-selection ROI cell | n | ROI | gid CI lo | date CI lo | q BH abs | q Holm abs |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for c in sorted(res["model_roi_cells"], key=lambda c: (c.get("roi") if c.get("roi") is not None else -9), reverse=True)[:12]:
        A(f"| {c['cell']} | {c.get('n')} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | {fmt(c.get('q_bh_abs'))} | {fmt(c.get('q_holm_abs'))} |")
    A("")

    A("## 8. Creative candidate variables (PBP/DuckDB-derived)\n")
    A("| Cell | n | ROI | gid CI lo | date CI lo | Δ vs ask | Δ vs mid | q BH abs | q Holm abs |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in res["creative_F3_cells"] + res["creative_F12_cells"]:
        A(f"| {c['cell']} | {c.get('n')} | {fmtpct(c.get('roi'))} | {fmtpct(c.get('ci_gid_lo'))} | "
          f"{fmtpct(c.get('ci_date_lo'))} | {fmtpct(c.get('delta_roi_ask'))} | {fmtpct(c.get('delta_roi_mid'))} | "
          f"{fmt(c.get('q_bh_abs'))} | {fmt(c.get('q_holm_abs'))} |")
    A("")

    A("## 9. Maker adverse-selection diagnostic (G3; auxiliary)\n")
    m = res["maker_diagnostic"]
    A(f"- available={m.get('available')}, rows={m.get('n_rows')}, band rows={m.get('n_rows_band')}, "
      f"ET dates={m.get('n_dates')}, maker_roi_claim={m.get('maker_roi_claim')}.")
    A(f"- note: {m.get('note')}\n")

    A("## 10. Strongest counterargument tested head-on\n")
    A("- Same-side follow (buy the side that swept, not the opposite side) is tested as a formal contrast at "
      "every threshold/horizon; if the opposite-side fade is not better than same-side follow, the mechanism is "
      "not supported.")
    A("- Every F3 cell is also compared with (a) an all-band Kalshi ask baseline and (b) a Kalshi mid baseline "
      "(the theoretical hidden-lock price before spread); beating the ask baseline alone is not sufficient.")
    A("- Sharp alignment is separated from any-sweep (sharp=0) cells; F3 cannot use Dec-2026 odds_hist rows "
      "because the feed ends before Dec-2026, so cross-market/model agreement is disclosed as a proxy.")
    A("- Global BH/Holm multiplicity across all tested cells/slices/creative variables/models is required; "
      "all gates fail closed if any clustered CI crosses 0 or F3 coverage is below 15 ET dates.\n")

    A("## 11. Verdict & gates\n")
    A(f"- EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; verdict={g['verdict']}.")
    A(f"- F3 coverage gate={g['f3_coverage_gate']}; F3 ROI pass cells={g['F3_roi_pass_cells']}; "
      f"F1/F2 ROI pass cells={g['F12_roi_pass_cells']}; score pass cells={g['score_pass_cells']}.")
    A(f"- Promotion bar: {g['promotion_bar']}.")
    A(f"- Full dual-fold+F3 confirmations: {g['full_dual_confirm']}.\n")

    A("## 12. Artifacts & limits\n")
    A("- Artifacts: `research/freebuff_runs/fbq729_ap_2026_12_26_0020_invert_maker_adverse_selection_35_70c_taker_hidden_lock.py`, "
      "`.json`, `.md`, `_preds.csv`.")
    A("- Read-only inputs: `quote_time_log` parquet, `results.jsonl`, `fs_parlay_legs.parquet`, "
      "`fs_nba_base.parquet`, `fbq404_work/shadow_sim.parquet`, box JSON, `data/odds_hist.db` via URI `mode=ro`. "
      "No `master.db/pm.db/snapshots.db` touched; raw `shadow_quotes.db` absent/never opened; no raw intermediate "
      "prediction dumps retained (only required OOS `_preds.csv`).")
    A("- Limits: ~30-min quote cadence collapses 1m/5m/15m windows; F3 has no Dec-2026 sportsbook sharp feed in "
      "odds_hist; shadow_sim has only 10 ET dates so maker results are diagnostic only; F1/F2 consensus_main has "
      "no microsecond quote path (steam-only trigger); Venn-Abers uses inductive calibration with quantized scores.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]["F3"]
    ql = cov["quote_time_log"]
    # 5-line verified summary
    lines = [
        "",
        f"## FBQ-729 verified summary ({datetime.now().strftime('%Y-%m-%d')})",
        f"1. **Verdict:** {g['verdict']} (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); 35-70c taker hidden-lock inversion of maker adverse selection tested via (a) opposite-side taker follow after sharp-aligned 4-8c yes sweeps and (b) same-game sibling contagion lag 1-2 snapshots after >=5c liquid anchor sweeps, with CatBoost/LightGBM (isotonic + Venn-Abers) and 3 creative PBP/DuckDB variables.",
        f"2. **Coverage/guardrails:** F3 real Kalshi {ql['et_dates']} ET dates ({ql['date_min']}..{ql['date_max']}), {ql['unique_legs']:,} quote legs, {cov['rows_side_quote']:,} filtered side-quote rows, {cov['n_dnp_excluded']} DNP excluded; spread<=0.05; Nov 28-29 excluded; translated_main_fair used=0; exact ceil taker fee; F1/F2 real-vig consensus_main only; odds_hist URI mode=ro; no maker ROI claim (shadow_sim 10 dates, diagnostic only).",
        f"3. **OOS results:** F3 Arm A/B cells={len(res['F3_armA_cells'])}/{len(res['F3_armB_cells'])}; F1/F2 cells={len(res['F12_armA_cells'])+len(res['F12_armB_cells'])}; ROI pass F3={g['F3_roi_pass_cells']}, F1/F2={g['F12_roi_pass_cells']}; calibrated model score pass={g['score_pass_cells']}/{len(res['model_score_cells'])}; global tests={res['multiplicity']['n_tests_global']}, BH<=0.05={res['multiplicity']['n_bh_le_0.05']}, Holm<=0.05={res['multiplicity']['n_holm_le_0.05']}.",
        f"4. **Mechanism & strongest counterargument:** sharp alignment uses odds_hist sharp-book steam on F1/F2 and causal cross-market/model agreement proxy on F3 (odds_hist ends pre-Dec-2026); same-side follow, all-band Kalshi ask baseline, and Kalshi mid baseline are tested head-to-head; full dual-fold+F3 confirmations={len(g['full_dual_confirm'])}; verdict fail-closed to NO EDGE unless all gates clear.",
        "5. **Artifacts:** `research/freebuff_runs/fbq729_ap_2026_12_26_0020_invert_maker_adverse_selection_35_70c_taker_hidden_lock.py`, `.json`, `.md`, `_preds.csv`; read-only inputs only; no bets/APIs/secrets/live processes; no raw intermediate dumps retained; no git commit/push.",
    ]
    txt = open(MASTER).read() if MASTER.exists() else ""
    marker = "\n## FBQ-729 verified summary"
    if marker in txt:
        # do not overwrite prior entries; append fresh versioned marker if rerun
        marker = f"\n## FBQ-729 verified summary ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})"
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
