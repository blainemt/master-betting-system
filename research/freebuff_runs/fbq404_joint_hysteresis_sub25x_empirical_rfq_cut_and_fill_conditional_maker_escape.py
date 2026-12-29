#!/usr/bin/env python3
"""FBQ-404: joint hysteresis + empirical SLQ-028 RFQ cut + fill-conditional maker.

Research only. Read-only inputs; writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import sqlite3
import time
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
WORK = HERE / "fbq404_work"
F3_CACHE = WORK / "f3_audit.parquet"
SHADOW_CACHE = WORK / "shadow_sim.parquet"
STREAMS_CACHE = HERE / "fbq378_work" / "streams_cache.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
SHADOW_DB = ROOT / "research" / "line_movement" / "shadow_logger" / "shadow_quotes.db"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
H29_SCRIPT = ROOT / "research" / "market_scout" / "sweep22_H29_E2_oos_score.py"
H29_RESULTS = ROOT / "research" / "market_scout" / "sweep22_H29_E2_oos_results_2026-12-23.json"

STEM = "fbq404_joint_hysteresis_sub25x_empirical_rfq_cut_and_fill_conditional_maker_escape"
STUDY = "FBQ-404"
SEED = 4042026
SMOKE = os.environ.get("FBQ404_SMOKE", "0") == "1"
N_PATHS = 120 if SMOKE else 3000
B_BOOT = 200 if SMOKE else 1000
SNAP_DAYS = [45, 90] if SMOKE else [365, 730]
BLOCK_LEN = 5
DAYS_TO_SIM = SNAP_DAYS[-1]
OUT_JSON = HERE / f"{STEM}{'_smoke' if SMOKE else ''}.json"
OUT_MD = HERE / f"{STEM}{'_smoke' if SMOKE else ''}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

BAD_MMDD = {"11-28", "11-29"}
SPORTS = ["NBA", "NFL", "NHL"]
TARGET_SERIES = [
    "KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS", "KXNHLPTS",
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
]
SERIES_MAP = {
    "KXNBA3PT": ("NBA", "3PT"),
    "KXNBAAST": ("NBA", "AST"),
    "KXNBAREB": ("NBA", "REB"),
    "KXNBAPTS": ("NBA", "PTS"),
    "KXNHLPTS": ("NHL", "PTS"),
    "KXNCAAMBGAME": ("NCAAB", "GAME"),
    "KXNCAAMBSPREAD": ("NCAAB", "SPREAD"),
    "KXNCAAMBTOTAL": ("NCAAB", "TOTAL"),
}
SPREAD_MAX = 0.05
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
B0S = [10.0, 50.0, 250.0]
CAPS = [50.0, 250.0, 1000.0]
CFG_B0 = np.array([b for b in B0S for _ in CAPS], float)
CFG_CAP = np.array(CAPS * len(B0S), float)
NCFG = len(CFG_B0)
TOPK = 3
MAXA = 12
RUIN = 1.0
TARGETS = [1000.0, 10000.0, 100000.0, 1000000.0]
NMET = 8
MET_NAMES = ["logw", "ruin", "maxdd", "hit1k", "hit10k", "hit100k", "hit1m", "sharpe"]
DELTA_METRICS = ["logw", "sharpe", "ruin"]
MULT_BINS = ["<25x", "25-100x", "100-300x", "300-1000x", ">=1000x"]

VARIANTS = [
    dict(name="P0_FLAT1", policy="P0", family="BASELINE", up=None, down=None,
         haircut=False, roll_kind="single", roll_reset=None, rfq_flat=False,
         label="Flat $1 best single/day baseline"),
    dict(name="P1_K050", policy="P1", family="BASELINE", up=None, down=None,
         haircut=False, roll_kind="single", roll_reset=None, rfq_flat=False,
         label="Pure 0.50x fractional Kelly takers (parent P1_K050)"),
    dict(name="P2_RFQ_BASE", policy="P5_RFQ_CUT", family="TARGET", up=40.0, down=20.0,
         haircut=True, roll_kind="combo", roll_reset=3, rfq_flat=False, cut_mode="none",
         label="FBQ-391 P5_RFQ_UP40_DN20 taker, unadjusted RFQ base"),
    dict(name="P2_RFQ_FLATH", policy="P5_RFQ_CUT", family="SUPP", up=40.0, down=20.0,
         haircut=True, roll_kind="combo", roll_reset=3, rfq_flat=True, cut_mode="none",
         label="FBQ-391 P5_RFQ_UP40_DN20 taker with flat empirical H RFQ cut"),
    dict(name="P3_SLQ028_CUT", policy="P5_RFQ_CUT", family="TARGET", up=40.0, down=20.0,
         haircut=True, roll_kind="combo", roll_reset=3, rfq_flat=False, cut_mode="slq028",
         label="P5_RFQ taker with SLQ-028 empirical floored cut(M) surface"),
    dict(name="P4_MAKER_L", policy="P4_HYBRID", family="TARGET", up=40.0, down=20.0,
         haircut=True, roll_kind="hybrid", roll_reset=3, rfq_flat=False, cut_mode="slq028",
         maker_mode="L",
         label="Fill-conditional maker singles at bid L + SLQ-028 <25x RFQ hybrid rollover"),
    dict(name="P4_MAKER_L1C", policy="P4_HYBRID", family="TARGET", up=40.0, down=20.0,
         haircut=True, roll_kind="hybrid", roll_reset=3, rfq_flat=False, cut_mode="slq028",
         maker_mode="L1c",
         label="Fill-conditional maker singles at bid+1c + SLQ-028 <25x RFQ hybrid rollover"),
]
VNAMES = [v["name"] for v in VARIANTS]
VMETA = {v["name"]: v for v in VARIANTS}
V_INDEX = {v: i for i, v in enumerate(VNAMES)}
N_VAR = len(VARIANTS)
TARGET_VARIANTS = ["P3_SLQ028_CUT", "P4_MAKER_L", "P4_MAKER_L1C"]
PRIMARY_COMPARATORS = ["P1_K050", "P2_RFQ_BASE"]
ALL_COMPARATORS = ["P1_K050", "P2_RFQ_BASE", "P2_RFQ_FLATH"]

T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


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
        if not math.isfinite(v):
            return None
        if v == 0.0:
            return 0.0
        if abs(v) < 1e-5:
            return v
        return round(v, 8)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def kalshi_fee(price, mode):
    r = FEE_TAKER if mode == "taker" else FEE_MAKER
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(r * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def p_two_sided(x):
    x = np.asarray(x, float)
    n = len(x)
    m = float(np.mean(x)) if n else 0.0
    s = float(np.std(x, ddof=1)) if n > 1 else 0.0
    if s <= 1e-15:
        return 1.0 if abs(m) < 1e-15 else 0.0
    z = m / (s / math.sqrt(n))
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def mult_bin_index(M):
    if M < 25:
        return 0
    if M < 100:
        return 1
    if M < 300:
        return 2
    if M < 1000:
        return 3
    return 4


def load_legs():
    d = pd.read_parquet(
        LEGS, columns=["sport", "season", "date", "gid", "player_key", "market", "line",
                       "side", "fair", "hit", "actual"])
    n_raw = len(d)
    d = d[d["sport"].isin(SPORTS)].copy()
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    md = d["date"].str.slice(5, 10)
    n_excl = int(md.isin(BAD_MMDD).sum())
    d = d[~md.isin(BAD_MMDD)].copy()
    d = d[np.isfinite(d["fair"]) & d["hit"].isin([0, 1])].copy()
    d["_pref"] = (d["side"].astype(str) != "YES").astype(int)
    d = (d.sort_values(["gid", "player_key", "market", "line", "_pref"])
         .drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy())
    d = d[d["actual"].notna() & d["line"].notna()].copy()
    audit = dict(rows_raw=int(n_raw), rows_excluded_nov28_29=int(n_excl),
                 rows_after_dedupe=int(len(d)),
                 by_sport={s: int((d["sport"] == s).sum()) for s in SPORTS})
    return d, audit


def fold_checks(d, fold):
    tr = d[d["season"].isin(fold["train"])]
    te = d[d["season"] == fold["test"]]
    tr_dates, te_dates = set(tr["date"]), set(te["date"])
    tr_gids, te_gids = set(tr["gid"]), set(te["gid"])
    out = dict(
        fold=fold["name"], train_seasons=fold["train"], test_season=fold["test"],
        n_train_legs=int(len(tr)), n_test_legs=int(len(te)),
        n_test_dates=int(te["date"].nunique()), n_test_gids=int(te["gid"].nunique()),
        zero_date_overlap=bool(len(tr_dates & te_dates) == 0),
        date_overlap_n=int(len(tr_dates & te_dates)),
        zero_gid_overlap=bool(len(tr_gids & te_gids) == 0),
        gid_overlap_n=int(len(tr_gids & te_gids)),
        chronological_train_before_test=bool(str(tr["date"].max()) < str(te["date"].min())),
    )
    assert out["zero_date_overlap"] and out["zero_gid_overlap"]
    assert out["chronological_train_before_test"]
    return out


def fit_pooled_haircut(train_legs, seed):
    rng = np.random.default_rng(seed)
    b_list, e_list, d_list = [], [], []
    for gid, g in train_legs.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, 1)
        if len(ii) > 100:
            sel = rng.choice(len(ii), size=100, replace=False)
            ii, jj = ii[sel], jj[sel]
        p = g["fair"].to_numpy(float)
        y = g["hit"].to_numpy(float)
        pi, pj = p[ii], p[jj]
        yi, yj = y[ii], y[jj]
        b_list.append(((yi == 0) & (yj == 0)).astype(float))
        e_list.append((1.0 - pi) * (1.0 - pj))
        d_list.append(np.full(len(ii), str(g["date"].iloc[0])))
    b = np.concatenate(b_list)
    e = np.concatenate(e_list)
    dates = np.concatenate(d_list)
    df = pd.DataFrame({"d": dates, "b": b, "e": e}).groupby("d", sort=False).sum()
    bv = df["b"].to_numpy(float)
    ev = df["e"].to_numpy(float)
    D = len(bv)
    lift = float(bv.sum() / max(ev.sum(), 1e-12))
    idx = rng.integers(0, D, size=(B_BOOT, D))
    lb = bv[idx].sum(axis=1) / np.maximum(ev[idx].sum(axis=1), 1e-12)
    se = float(np.std(lb, ddof=1)) if len(lb) > 1 else 0.0
    if lift > 1.0:
        lam = float(np.clip(se ** 2 / max((lift - 1.0) ** 2 + se ** 2, 1e-12), 0.0, 1.0))
        lift_shrunk = float(1.0 + (1.0 - lam) * (lift - 1.0))
    else:
        lam, lift_shrunk = 1.0, 1.0
    h_lift = 1.0 / math.sqrt(max(lift_shrunk, 1.0))
    h = float(np.clip(min(h_lift, 1.0), 0.5, 1.0))
    return dict(emp_lift=lift, emp_lift_se=se, lw_lambda_toward1=lam,
                lift_shrunk=lift_shrunk, h_lift=float(h_lift), h=h,
                n_pairs=int(len(b)), n_dates=int(D), n_train_legs=int(len(train_legs)))


def calibrate_haircut_empirical():
    recs = []
    n_lines = 0
    with open(COMBOS) as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = o.get("yes_price")
            if price is None and o.get("cost") is not None and o.get("contracts"):
                try:
                    price = float(o["cost"]) / float(o["contracts"])
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            legs = o.get("legs")
            sources = []
            if isinstance(legs, list) and len(legs) >= 2 and all(isinstance(x, dict) for x in legs):
                sources.append(legs)
            lf = o.get("legs_file")
            if lf:
                p = lf if lf.startswith("/") else os.path.join(str(ROOT), lf)
                if os.path.exists(p):
                    try:
                        lj = json.load(open(p))
                        if isinstance(lj, list) and len(lj) >= 2 and all(isinstance(x, dict) for x in lj):
                            sources.append(lj)
                    except Exception:
                        pass
            for lg_list in sources:
                asks, players = [], []
                ok = True
                for lg in lg_list:
                    a = None
                    for k in ("market_ask", "ask", "ask_at_build", "side_ask", "price", "yes_ask"):
                        if lg.get(k) is not None:
                            try:
                                av = float(lg[k])
                            except Exception:
                                continue
                            if 0 < av <= 1:
                                a = av
                                break
                    if a is None:
                        ok = False
                        break
                    asks.append(a)
                    pn = lg.get("player") or lg.get("who") or lg.get("player_key")
                    if pn:
                        players.append(str(pn).strip().lower())
                if not ok:
                    continue
                prod = 1.0
                for a in asks:
                    prod *= a
                if prod <= 0:
                    continue
                known = len(players) == len(lg_list)
                same = bool(known and len(set(players)) == 1)
                recs.append(dict(n_legs=len(lg_list), price=float(price),
                                 prod_ask=float(prod), H=float(prod / price),
                                 known=bool(known), same=same))
                break
    seen = set()
    uniq = []
    for r in recs:
        key = (round(r["price"], 8), round(r["prod_ask"], 12), r["n_legs"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    cross = [r for r in uniq if r["known"] and not r["same"]]
    H_pool = np.array([r["H"] for r in cross], float)
    if len(H_pool) == 0:
        H_pool = np.array([0.618], float)
    stats = dict(
        n_jsonl_lines=int(n_lines), n_usable_records=int(len(uniq)),
        n_cross_player=int(len(cross)),
        n_legs_median=float(np.median([r["n_legs"] for r in cross])) if cross else None,
        H_median=float(np.median(H_pool)), H_mean=float(np.mean(H_pool)),
        H_q05=float(np.percentile(H_pool, 5)), H_q25=float(np.percentile(H_pool, 25)),
        H_q75=float(np.percentile(H_pool, 75)), H_q95=float(np.percentile(H_pool, 95)),
        H_min=float(H_pool.min()), H_max=float(H_pool.max()),
    )
    return dict(H_pool=H_pool, stats=stats)


def load_h29_core():
    spec = importlib.util.spec_from_file_location("h29_score", str(H29_SCRIPT))
    h29 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h29)
    h29.COMBOS_PATH = str(COMBOS)
    h29.AUDIT_DIR = str(ROOT / "research" / "execution_audit")
    cbl, so, st = h29.load_combos_and_settlements(h29.COMBOS_PATH)
    fills, uncl = h29.load_post_rule_fills(h29.AUDIT_DIR, cbl, so, st)
    ref = json.loads(H29_RESULTS.read_text())
    late_wave = "2026-12-23|bet_placer"
    core = [r for r in fills if r["wave"] != late_wave]
    late = [r for r in fills if r["wave"] == late_wave]
    sanity = dict(
        n_core=len(core), n_core_waves=len(set(r["wave"] for r in core)),
        cut_median_core=round(float(np.median([r["cut"] for r in core])), 4),
        cut_median_ref=ref["overall"]["cut_median"],
        ff_median_core=round(float(np.median([r["fill_fair_a"] for r in core])), 4),
        ff_median_ref=ref["overall"]["fill_fair_median"],
        n_late=len(late), n_all=len(fills), unclassified_prefixes=uncl,
    )
    assert sanity["n_core"] == 110 and sanity["n_core_waves"] == 39
    assert sanity["cut_median_core"] == sanity["cut_median_ref"]
    return core, late, sanity


def build_cut_draws(core):
    waves = sorted(set(r["wave"] for r in core))
    w2i = {w: i for i, w in enumerate(waves)}
    day_idx = np.array([w2i[r["wave"]] for r in core], int)
    bin_idx = np.array([mult_bin_index(r["posted_mult"]) for r in core], int)
    cut = np.array([r["cut"] for r in core], float)
    point = np.zeros(5, float)
    ci = []
    for b in range(5):
        vals = cut[bin_idx == b]
        ws = day_idx[bin_idx == b]
        point[b] = float(np.median(vals))
        u = sorted(set(ws))
        rng = np.random.default_rng(SEED + 410 + b)
        draw_idx = rng.integers(0, len(u), size=(B_BOOT, len(u)))
        wvals = [vals[ws == wi] for wi in u]
        meds = np.empty(B_BOOT, float)
        for k in range(B_BOOT):
            meds[k] = float(np.median(np.concatenate([wvals[j] for j in draw_idx[k]])))
        ci.append([float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))])
    draws = np.zeros((5, N_PATHS), float)
    rng = np.random.default_rng(SEED + 777)
    for p in range(N_PATHS):
        sel = rng.integers(0, len(waves), size=len(waves))
        counts = np.bincount(sel, minlength=len(waves))
        for b in range(5):
            m = bin_idx == b
            reps = counts[day_idx[m]]
            if reps.sum() == 0:
                draws[b, p] = point[b]
            else:
                vals = np.repeat(cut[m], reps)
                draws[b, p] = max(1.0, float(np.median(vals)))
    return dict(point=point, ci=ci, draws=draws, by_bin={MULT_BINS[b]: dict(
        n=int((bin_idx == b).sum()), n_waves=int(len(set(day_idx[bin_idx == b]))),
        cut_median=point[b], wave_ci95=ci[b]) for b in range(5)},
        floor=1.0, late_n=0)


def load_streams():
    d = pd.read_parquet(STREAMS_CACHE)
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    md = d["date"].str.slice(5, 10)
    n_excl = int(md.isin(BAD_MMDD).sum())
    d = d[~md.isin(BAD_MMDD)].copy()
    d = d[np.isfinite(d["p"]) & np.isfinite(d["price"]) & d["hit"].isin([0, 1])].copy()
    audit = dict(source=str(STREAMS_CACHE), n_rows=int(len(d)),
                 excluded_nov28_29=int(n_excl),
                 by_fold_stream={f"{fn}|{st}": int(len(g))
                                 for (fn, st), g in d.groupby(["fold", "stream"])})
    return d, audit


def build_fold_data(fold_df, fn, fold_id):
    dates = sorted(fold_df["date"].unique())
    D = len(dates)
    dmap = {dt: i for i, dt in enumerate(dates)}
    top = (fold_df.sort_values(["stream", "date", "score", "gid"],
                               ascending=[True, True, False, True])
           .groupby(["stream", "date"], sort=False).head(TOPK).copy())
    assets, regimes, conc_masks = [], np.zeros(D, bool), []
    for dt in dates:
        sub = top[top["date"] == dt].sort_values("score", ascending=False)
        recs = [dict(stream=str(r["stream"]), sport=str(r["sport"]), gid=str(r["gid"]),
                     price=float(r["price"]), p=float(r["p"]), hit=int(r["hit"]))
                for _, r in sub.iterrows()]
        assets.append(recs)
        gids = [x["gid"] for x in recs]
        cnt = Counter(gids)
        maxcnt = max(cnt.values()) if cnt else 0
        p_arr = np.array([x["p"] for x in recs], float) if recs else np.zeros(0)
        c_arr = np.array([x["price"] for x in recs], float) if recs else np.zeros(0)
        if len(recs):
            c_arr = c_arr + kalshi_fee(c_arr, "taker")
            fb = np.where((c_arr < 1.0) & (p_arr > c_arr),
                          (p_arr - c_arr) / np.maximum(1.0 - c_arr, 1e-9), 0.0)
            w = 0.5 * fb
            if w.sum() > 1e-12:
                gw = {}
                for x, wi in zip(recs, w):
                    gw[x["gid"]] = gw.get(x["gid"], 0.0) + wi
                tot = sum(gw.values())
                hhi = float(sum((v / tot) ** 2 for v in gw.values())) if tot > 0 else 0.0
            else:
                hhi = float(sum((c / max(len(recs), 1)) ** 2 for c in cnt.values()))
        else:
            hhi = 0.0
        regimes[dmap[dt]] = bool(maxcnt >= 6 or hhi >= 0.25)
        conc_masks.append(np.array([cnt[g] >= 2 for g in gids], bool))
    roll_pool = {}
    for dt, g in fold_df.groupby("date", sort=False):
        roll_pool[dt] = dict(p=g["p"].to_numpy(float),
                             price=g["price"].to_numpy(float),
                             hit=g["hit"].to_numpy(float),
                             gid=g["gid"].astype(str).to_numpy(),
                             sport=g["sport"].astype(str).to_numpy())
    return dict(dates=dates, D=D, assets=assets, regimes=regimes,
                conc_masks=conc_masks, roll_pool=roll_pool,
                fold_name=fn, fold_id=fold_id)


def build_f3_audit(force=False):
    if F3_CACHE.exists() and not force:
        return pd.read_parquet(F3_CACHE)
    res = {}
    with open(RESULTS) as f:
        for ln in f:
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker"):
                res[r["ticker"]] = r
    rb = {t: r for t, r in res.items() if r.get("result") in ("yes", "no")}
    files = sorted(glob.glob(SNAP_GLOB))
    chunks = []
    tset = set(rb)
    for fp in files:
        try:
            x = pd.read_parquet(fp, columns=[
                "snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
                "minutes_to_tip", "pregame", "side", "bid", "ask", "yes_bid", "yes_ask",
                "no_bid", "no_ask", "ask_valid", "model_p", "sport"])
        except Exception:
            continue
        x = x[x["ticker"].isin(tset)]
        if len(x) == 0:
            continue
        x = x[x["series"].isin(TARGET_SERIES)]
        if len(x) == 0:
            continue
        x = x[(x["side"] == "yes") | (x["side"] == "no")]
        x = x[(x["ask_valid"] == True) & (x["pregame"] == True)]
        if len(x) == 0:
            continue
        for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
                  "line", "minutes_to_tip", "model_p"]:
            x[c] = pd.to_numeric(x[c], errors="coerce")
        x["spread"] = x["ask"] - x["bid"]
        x["ysp"] = x["yes_ask"] - x["yes_bid"]
        ml = x["series"] == "KXNCAAMBGAME"
        x.loc[ml, "line"] = x.loc[ml, "line"].fillna(0.0)
        x = x[(x["spread"] >= 0) & (x["spread"] <= SPREAD_MAX)
              & (x["ysp"] >= 0) & (x["ysp"] <= SPREAD_MAX)
              & np.isfinite(x["ask"]) & (x["ask"] > 0) & (x["ask"] < 1)
              & np.isfinite(x["bid"]) & (x["bid"] > 0) & np.isfinite(x["line"])]
        if len(x):
            chunks.append(x)
    F3 = pd.concat(chunks, ignore_index=True)
    F3["ts"] = pd.to_datetime(F3["snapshot_ts_utc"], utc=True)
    F3 = F3.sort_values("ts").groupby(["ticker", "side"], as_index=False).tail(1).copy()
    F3["slate_date"] = pd.to_datetime(F3["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    F3["result"] = F3["ticker"].map(lambda t: rb.get(t, {}).get("result"))
    F3 = F3[F3["result"].isin(["yes", "no"])].copy()
    F3["hit"] = (F3["result"] == F3["side"]).astype(int)
    F3["side_yes"] = (F3["side"] == "yes").astype(int)
    F3["gid"] = F3["game_key"].astype(str)
    F3["spread"] = F3["ask"] - F3["bid"]
    WORK.mkdir(parents=True, exist_ok=True)
    F3.to_parquet(F3_CACHE, index=False)
    return F3


def build_shadow_sim(force=False):
    if SHADOW_CACHE.exists() and not force:
        return pd.read_parquet(SHADOW_CACHE)
    F3 = build_f3_audit()
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker WHERE series IN (%s)"
            % ",".join("?" * len(TARGET_SERIES)), con, params=TARGET_SERIES)
    finally:
        con.close()
    f3m = F3.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    tids = [int(x) for x in sorted(f3m["tid"].unique())]
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        chunks = []
        for j in range(0, len(tids), 400):
            ch = tids[j:j + 400]
            ph = ",".join("?" * len(ch))
            chunks.append(pd.read_sql_query(
                f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
                f"WHERE tid IN ({ph})", con, params=ch))
    finally:
        con.close()
    kq = pd.concat(chunks, ignore_index=True)
    kq = kq.sort_values(["tid", "ts"])
    kq["tid"] = kq["tid"].astype(int)
    kqg = {int(tid): g for tid, g in kq.groupby("tid", sort=False)}
    f3m = f3m.copy()
    f3m["entry_ts"] = ((f3m["ts"] - pd.Timestamp("1970-01-01", tz="UTC"))
                       .dt.total_seconds()).astype("int64")
    f3m["tip_ts"] = pd.to_numeric(f3m["tip_ts"], errors="coerce")
    f3m["L"] = np.where(f3m["side_yes"] == 1, pd.to_numeric(f3m["yes_bid"], errors="coerce"),
                        pd.to_numeric(f3m["no_bid"], errors="coerce"))
    f3m = f3m[np.isfinite(f3m["L"]) & (f3m["L"] > 0.01) & (f3m["L"] < 0.99)
              & np.isfinite(f3m["tip_ts"]) & (f3m["tip_ts"] > f3m["entry_ts"])].copy()
    recs = []
    for r in f3m.itertuples(index=False):
        g = kqg.get(int(r.tid))
        if g is None:
            continue
        ts = g["ts"].to_numpy(np.int64)
        askcol = "yes_ask" if int(r.side_yes) == 1 else "no_ask"
        na = pd.to_numeric(g[askcol], errors="coerce").to_numpy(float)
        ok = (ts > r.entry_ts) & (ts <= r.tip_ts) & np.isfinite(na) & (na > 0)
        if not ok.any():
            continue
        min_ask = float(np.min(na[ok]))
        L = float(r.L)
        recs.append(dict(
            ticker=r.ticker, tid=int(r.tid), gid=r.gid, slate_date=r.slate_date,
            series=r.series, sport=r.sport, side=r.side, entry_ts=int(r.entry_ts),
            tip_ts=int(r.tip_ts), minutes_to_tip=float((r.tip_ts - r.entry_ts) / 60.0),
            L=L, ask=float(r.ask), bid=float(r.bid), spread=float(r.spread),
            hit=int(r.hit), model_p=r.model_p, min_side_ask_pretip=min_ask,
            fill_at_L=bool(min_ask <= L + 1e-9),
            fill_at_L_plus_1c=bool(min_ask <= L + 0.01 + 1e-9)))
    sd = pd.DataFrame(recs)
    WORK.mkdir(parents=True, exist_ok=True)
    sd.to_parquet(SHADOW_CACHE, index=False)
    return sd


ASK_EDGES = np.array([0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.96, 1.0])


def ask_bin_label(price):
    i = int(np.digitize(float(price), ASK_EDGES, right=True) - 1)
    i = max(0, min(len(ASK_EDGES) - 2, i))
    return i, f"({ASK_EDGES[i]:.2f},{ASK_EDGES[i+1]:.2f}]"


def shadow_roi_cluster(df, fcol, cluster, B, seed):
    d = df.copy()
    fill = d[fcol].to_numpy(bool)
    L = d["L"].to_numpy(float)
    hit = d["hit"].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    fee_m = kalshi_fee(L, "maker")
    fee_t = kalshi_fee(ask, "taker")
    pf = np.where(fill, hit - L - fee_m, 0.0)
    Lf = np.where(fill, L, 0.0)
    pt = hit - ask - fee_t
    g = pd.DataFrame({
        "cl": d[cluster].astype(str), "n": 1.0, "nf": fill.astype(float),
        "hf": np.where(fill, hit, 0.0), "h": hit, "pf": pf, "lf": Lf,
        "pt": pt, "ask": ask,
    }).groupby("cl", sort=False).sum()
    M = g.to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(M), size=(B, len(M)))
    S = M[idx].sum(axis=1)
    n, nf, hf, h, pf_s, lf_s, pt_s, ask_s = [S[:, i] for i in range(8)]
    fill_rate = nf / np.maximum(n, 1e-12)
    y_fill = hf / np.maximum(nf, 1e-12)
    y_all = h / np.maximum(n, 1e-12)
    delta = y_fill - y_all
    roi_m = pf_s / np.maximum(lf_s, 1e-12)
    roi_t = pt_s / np.maximum(ask_s, 1e-12)
    point = dict(
        n=int(n.sum()), n_filled=int(nf.sum()),
        fill_rate=float(nf.sum() / max(n.sum(), 1e-12)),
        y_given_fill=float(hf.sum() / max(nf.sum(), 1e-12)),
        y_all=float(h.sum() / max(n.sum(), 1e-12)),
        adverse_selection=float(hf.sum() / max(nf.sum(), 1e-12) - h.sum() / max(n.sum(), 1e-12)),
        maker_roi_filled=float(pf.sum() / max(Lf.sum(), 1e-12)),
        taker_roi_all=float(pt.sum() / max(ask.sum(), 1e-12)),
    )
    ci = dict(
        fill_rate=[float(np.percentile(fill_rate, 2.5)), float(np.percentile(fill_rate, 97.5))],
        adverse_selection=[float(np.percentile(delta, 2.5)), float(np.percentile(delta, 97.5))],
        maker_roi_filled=[float(np.percentile(roi_m, 2.5)), float(np.percentile(roi_m, 97.5))],
        taker_roi_all=[float(np.percentile(roi_t, 2.5)), float(np.percentile(roi_t, 97.5))],
    )
    return point, ci


def maker_table_from_shadow(sd):
    rows = []
    for mode, fcol in [("L", "fill_at_L"), ("L1c", "fill_at_L_plus_1c")]:
        for sport in ["NBA", "NCAAB", "NHL", "ALL"]:
            base = sd if sport == "ALL" else sd[sd["sport"] == sport]
            if len(base) == 0:
                continue
            for i in range(len(ASK_EDGES) - 1):
                lo, hi = ASK_EDGES[i], ASK_EDGES[i + 1]
                sub = base[(base["ask"] >= lo) & (base["ask"] < hi)]
                if len(sub) < 20:
                    continue
                sp_med = float(np.median(sub["spread"]))
                exact = sub[np.abs(sub["spread"] - sp_med) <= 1e-6]
                use = exact if len(exact) >= 20 else sub
                f = use[fcol].to_numpy(bool)
                y_all = float(use["hit"].mean())
                y_fill = float(use.loc[f, "hit"].mean()) if f.any() else y_all
                delta = float(y_fill - y_all)
                rows.append(dict(
                    mode=mode, sport=sport, bin=i, ask_bin=f"({lo:.2f},{hi:.2f}]",
                    n=int(len(sub)), n_use=int(len(use)), n_fill=int(f.sum()),
                    spread_median=sp_med,
                    fill_rate=float(f.mean()),
                    y_given_fill=y_fill, y_all=y_all,
                    delta_emp=delta, delta_use=float(min(0.0, delta)),
                ))
    tab = pd.DataFrame(rows)
    table = {}
    for r in tab.itertuples(index=False):
        table[(r.mode, r.sport, int(r.bin))] = dict(
            spread=r.spread_median, fill=r.fill_rate,
            delta_use=r.delta_use, delta_emp=r.delta_emp,
            n_use=r.n_use, n_fill=r.n_fill)
    return table, tab


def maker_lookup(price, sports, p, model, mode):
    price = np.asarray(price, float)
    sports = np.asarray(sports, dtype=str)
    p = np.asarray(p, float)
    n = len(price)
    L = np.zeros(n, float)
    cost = np.zeros(n, float)
    p_adj = np.zeros(n, float)
    g = np.zeros(n, float)
    f0 = np.zeros(n, float)
    f1 = np.zeros(n, float)
    spread = np.zeros(n, float)
    bins = np.clip(np.digitize(price, ASK_EDGES, right=True) - 1, 0, len(ASK_EDGES) - 2)
    for sp, bi in set(zip(sports.tolist(), bins.tolist())):
        key = (mode, sp, int(bi))
        if key not in model["table"]:
            key = (mode, "ALL", int(bi))
        rec = model["table"].get(key)
        if rec is None:
            continue
        idx = (sports == sp) & (bins == bi)
        Lc = np.clip(price[idx] - rec["spread"] + (0.01 if mode == "L1c" else 0.0), 0.01, 0.99)
        c = Lc + kalshi_fee(Lc, "maker")
        d = rec["delta_use"]
        pa = np.clip(p[idx] + d, 0.01, 0.99)
        ps = np.clip(p[idx], 0.05, 0.95)
        fb = rec["fill"]
        ff1 = np.clip(fb * (1.0 + d / ps), 0.0, 1.0)
        ff0 = np.clip(fb * (1.0 - d / (1.0 - ps)), 0.0, 1.0)
        f_m = np.where(c < 1.0, np.maximum((pa - c) / np.maximum(1.0 - c, 1e-9), 0.0), 0.0)
        L[idx], cost[idx], p_adj[idx], g[idx] = Lc, c, pa, 0.5 * f_m
        f0[idx], f1[idx], spread[idx] = ff0, ff1, rec["spread"]
    return dict(L=L, cost=cost, p_adj=p_adj, g=g, fill0=f0, fill1=f1, spread=spread)


def build_plan(fd, h_fold, maker_model):
    D = fd["D"]
    cost = np.ones((D, MAXA))
    pA = np.zeros((D, MAXA))
    hitA = np.zeros((D, MAXA), bool)
    G50 = np.zeros((D, MAXA))
    G50H = np.zeros((D, MAXA))
    m_cost = np.ones((D, MAXA))
    m_G50 = np.zeros((D, MAXA))
    m_G50H = np.zeros((D, MAXA))
    m_fill0 = np.zeros((D, MAXA))
    m_fill1 = np.zeros((D, MAXA))
    m_L = np.zeros((D, MAXA))
    m_spread = np.zeros((D, MAXA))
    m_valid = np.zeros((D, MAXA), bool)
    flat_cost = np.ones(D)
    flat_hit = np.zeros(D, bool)
    flat_valid = np.zeros(D, bool)
    r_cost = np.ones(D)
    r_hit = np.zeros(D, bool)
    r_valid = np.zeros(D, bool)
    cp0 = np.ones(D)
    p_combo = np.zeros(D)
    hit_combo = np.zeros(D, bool)
    combo_exists = np.zeros(D, bool)
    combo_bin = np.zeros(D, int)
    r_m_cost_L = np.ones(D)
    r_m_hit = np.zeros(D, bool)
    r_m_valid_L = np.zeros(D, bool)
    r_m_fill0_L = np.zeros(D)
    r_m_fill1_L = np.zeros(D)
    r_m_cost_L1 = np.ones(D)
    r_m_valid_L1 = np.zeros(D, bool)
    r_m_fill0_L1 = np.zeros(D)
    r_m_fill1_L1 = np.zeros(D)

    for di, dt in enumerate(fd["dates"]):
        recs = fd["assets"][di]
        a = len(recs)
        if a > 0:
            price = np.array([x["price"] for x in recs], float)
            p = np.array([x["p"] for x in recs], float)
            hit = np.array([x["hit"] for x in recs], bool)
            sports = np.array([x["sport"] for x in recs], dtype=str)
            fee = kalshi_fee(price, "taker")
            c = price + fee
            f = np.where((c < 1.0) & (p > c),
                         (p - c) / np.maximum(1.0 - c, 1e-9), 0.0)
            g = 0.5 * f
            if g.sum() > 1.0:
                g = g / g.sum()
            gh = g.copy()
            if fd["regimes"][di]:
                cm = fd["conc_masks"][di]
                gh = np.where(cm, gh * h_fold, gh) if cm.any() else gh * h_fold
            if gh.sum() > 1.0:
                gh = gh / gh.sum()
            cost[di, :a], pA[di, :a], hitA[di, :a] = c, p, hit
            G50[di, :a], G50H[di, :a] = g, gh
            fp = np.max(np.where(f > 0, f, -1.0))
            if fp > 0:
                j = int(np.argmax(f))
                flat_cost[di], flat_hit[di], flat_valid[di] = c[j], hit[j], True
            mp = maker_lookup(price, sports, p, maker_model, "L")
            mg = mp["g"].copy()
            if mg.sum() > 1.0:
                mg = mg / mg.sum()
            mgh = mg.copy()
            if fd["regimes"][di]:
                cm = fd["conc_masks"][di]
                mgh = np.where(cm, mgh * h_fold, mgh) if cm.any() else mgh * h_fold
            if mgh.sum() > 1.0:
                mgh = mgh / mgh.sum()
            m_cost[di, :a] = mp["cost"]
            m_L[di, :a] = mp["L"]
            m_spread[di, :a] = mp["spread"]
            m_fill0[di, :a] = mp["fill0"]
            m_fill1[di, :a] = mp["fill1"]
            m_G50[di, :a] = mg
            m_G50H[di, :a] = mgh
            m_valid[di, :a] = (mp["cost"] < 1.0) & (mg > 0.0)

        rp = fd["roll_pool"].get(dt)
        if rp is None or len(rp["p"]) == 0:
            continue
        p = rp["p"].astype(float).copy()
        price = rp["price"].astype(float).copy()
        hit = rp["hit"].astype(float) > 0.5
        gid = rp["gid"].astype(str)
        sports = rp["sport"].astype(str)
        fee = kalshi_fee(price, "taker")
        c = price + fee
        f_r = np.where((c < 1.0) & (p > c),
                       (p - c) / np.maximum(1.0 - c, 1e-9), 0.0)
        elig = (p >= 0.80) & (p <= 0.90) & (f_r > 0.0) & (c < 1.0)
        if not elig.any():
            continue
        score = p / np.maximum(c, 1e-9) - 1.0
        order = np.argsort(-np.where(elig, score, -1e18))
        k = int(order[0])
        r_cost[di] = c[k]
        r_hit[di] = bool(hit[k])
        r_valid[di] = True
        k2 = -1
        for cand in order[1:]:
            if not elig[cand]:
                break
            if gid[cand] != gid[k]:
                k2 = int(cand)
                break
        if k2 >= 0:
            cp = float(price[k] * price[k2])
            cp0[di] = cp
            p_combo[di] = float(p[k] * p[k2])
            hit_combo[di] = bool(hit[k] and hit[k2])
            combo_exists[di] = bool(cp < 0.99)
            combo_bin[di] = mult_bin_index(1.0 / max(cp, 1e-9))
        for mode in ["L", "L1c"]:
            mm = maker_lookup(price, sports, p, maker_model, mode)
            cm_ = mm["cost"]
            pa_ = mm["p_adj"]
            elig_m = ((p >= 0.80) & (p <= 0.90) & (cm_ < 1.0) &
                      (pa_ > cm_) & (mm["g"] > 0.0))
            if not elig_m.any():
                continue
            sc_m = pa_ / np.maximum(cm_, 1e-9) - 1.0
            km = int(np.argmax(np.where(elig_m, sc_m, -1e18)))
            if mode == "L":
                r_m_cost_L[di], r_m_hit[di] = cm_[km], bool(hit[km])
                r_m_valid_L[di] = True
                r_m_fill0_L[di], r_m_fill1_L[di] = mm["fill0"][km], mm["fill1"][km]
            else:
                r_m_cost_L1[di] = cm_[km]
                r_m_valid_L1[di] = True
                r_m_fill0_L1[di], r_m_fill1_L1[di] = mm["fill0"][km], mm["fill1"][km]

    return dict(
        cost=cost, p=pA, hit=hitA, G50=G50, G50H=G50H,
        flat_cost=flat_cost, flat_hit=flat_hit, flat_valid=flat_valid,
        r_cost=r_cost, r_hit=r_hit, r_valid=r_valid,
        cp0=cp0, p_combo=p_combo, hit_combo=hit_combo,
        combo_exists=combo_exists, combo_bin=combo_bin,
        m_cost=m_cost, m_G50=m_G50, m_G50H=m_G50H, m_fill0=m_fill0, m_fill1=m_fill1,
        m_L=m_L, m_spread=m_spread, m_valid=m_valid,
        r_m_cost_L=r_m_cost_L, r_m_hit=r_m_hit, r_m_valid_L=r_m_valid_L,
        r_m_fill0_L=r_m_fill0_L, r_m_fill1_L=r_m_fill1_L,
        r_m_cost_L1=r_m_cost_L1, r_m_valid_L1=r_m_valid_L1,
        r_m_fill0_L1=r_m_fill0_L1, r_m_fill1_L1=r_m_fill1_L1,
    )


def make_path_dates(n_dates, N, days, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(days / block))
    starts = rng.integers(0, n_dates, size=(N, n_blocks))
    offsets = np.arange(block)[None, None, :]
    seq = ((starts[:, :, None] + offsets) % n_dates).reshape(N, n_blocks * block)[:, :days]
    return np.ascontiguousarray(seq.T.astype(np.int32))


def build_boot_weights(N, B, seed):
    rng = np.random.default_rng(seed)
    W = np.zeros((B, N), dtype=np.float32)
    for b in range(B):
        idx = rng.integers(0, N, size=N)
        W[b] = np.bincount(idx, minlength=N) / float(N)
    return W


def simulate_group(plan_map, path_dates, H_draw, cut_draws, snap_days, days, fill_seed=SEED):
    N = path_dates.shape[1]
    cap_b = CFG_CAP[None, :].astype(float)
    B0_t = np.broadcast_to(CFG_B0[None, :], (N, NCFG)).astype(float)
    Hcol = H_draw[:, None].astype(float)
    states = {}
    for vname, plan in plan_map.items():
        states[vname] = dict(
            plan=plan, var=VMETA[vname],
            B=B0_t.copy(), pot=np.zeros((N, NCFG), float),
            streak=np.zeros((N, NCFG), np.int16), ph=np.zeros((N, NCFG), bool),
            peakw=B0_t.copy(), HWM=B0_t.copy(), maxDD=np.zeros((N, NCFG), float),
            ruin=np.zeros((N, NCFG), bool), sum_r=np.zeros((N, NCFG), float),
            sum_r2=np.zeros((N, NCFG), float), prev_eff=B0_t.copy(), snaps={})
    snap_set = set(int(x) for x in snap_days)
    rng_fill = np.random.default_rng(fill_seed)
    path_idx = np.arange(N)
    for t in range(days):
        di = path_dates[t]
        U_fill = rng_fill.random((N, MAXA + 1))
        day_cache = {}
        for vname, st in states.items():
            plan = st["plan"]
            pid = id(plan)
            day = day_cache.get(pid)
            if day is None:
                day = dict(
                    cost=[plan["cost"][di, j][:, None] for j in range(MAXA)],
                    hit=[plan["hit"][di, j][:, None] for j in range(MAXA)],
                    G50=[plan["G50"][di, j][:, None] for j in range(MAXA)],
                    G50H=[plan["G50H"][di, j][:, None] for j in range(MAXA)],
                    flat_cost=plan["flat_cost"][di][:, None],
                    flat_hit=plan["flat_hit"][di][:, None].astype(float),
                    flat_valid=plan["flat_valid"][di][:, None],
                    r_cost=plan["r_cost"][di][:, None],
                    r_hit=plan["r_hit"][di][:, None].astype(float),
                    r_valid=plan["r_valid"][di][:, None],
                    cp0=plan["cp0"][di][:, None],
                    p_combo=plan["p_combo"][di][:, None],
                    hit_combo=plan["hit_combo"][di][:, None].astype(float),
                    combo_exists=plan["combo_exists"][di][:, None],
                    combo_bin=plan["combo_bin"][di],
                    m_cost=[plan["m_cost"][di, j][:, None] for j in range(MAXA)],
                    m_G50=[plan["m_G50"][di, j][:, None] for j in range(MAXA)],
                    m_G50H=[plan["m_G50H"][di, j][:, None] for j in range(MAXA)],
                    m_fill0=[plan["m_fill0"][di, j][:, None] for j in range(MAXA)],
                    m_fill1=[plan["m_fill1"][di, j][:, None] for j in range(MAXA)],
                    m_valid=[plan["m_valid"][di, j][:, None] for j in range(MAXA)],
                    r_m_cost_L=plan["r_m_cost_L"][di][:, None],
                    r_m_hit=plan["r_m_hit"][di][:, None].astype(float),
                    r_m_valid_L=plan["r_m_valid_L"][di][:, None],
                    r_m_fill0_L=plan["r_m_fill0_L"][di][:, None],
                    r_m_fill1_L=plan["r_m_fill1_L"][di][:, None],
                    r_m_cost_L1=plan["r_m_cost_L1"][di][:, None],
                    r_m_valid_L1=plan["r_m_valid_L1"][di][:, None],
                    r_m_fill0_L1=plan["r_m_fill0_L1"][di][:, None],
                    r_m_fill1_L1=plan["r_m_fill1_L1"][di][:, None],
                )
                day_cache[pid] = day
            var = st["var"]
            policy = var["policy"]
            B, pot, streak, ph = st["B"], st["pot"], st["streak"], st["ph"]
            hitA_d, cost_d = day["hit"], day["cost"]
            if policy == "P0":
                c0, h0, v0 = day["flat_cost"], day["flat_hit"], day["flat_valid"]
                c_safe = np.maximum(c0, 1e-9)
                ok = v0 & (B >= c0) & (B >= RUIN)
                contr = np.floor(1.0 / c_safe)
                contr = np.where(ok, np.maximum(contr, 1.0), 0.0)
                contr = np.minimum(contr, np.floor(cap_b / c_safe))
                contr = np.minimum(contr, np.floor(B / c_safe))
                contr = np.maximum(contr, 0.0)
                stake = contr * c0
                B = B + np.where(h0 > 0.5, contr, 0.0) - stake
            elif policy == "P1":
                Glist = day["G50"]
                remaining = B.copy()
                delta = np.zeros_like(B)
                B_start = B
                for j in range(MAXA):
                    Gj, cj, hj = Glist[j], cost_d[j], hitA_d[j]
                    c_safe = np.maximum(cj, 1e-9)
                    ok = (Gj > 0.0) & (remaining >= 1.0) & (B_start >= RUIN)
                    desired = B_start * Gj
                    contr = np.floor(desired / c_safe)
                    contr = np.where(ok & (contr < 1.0),
                                     np.maximum(np.floor(1.0 / c_safe), 1.0), contr)
                    rem_contr = np.floor(remaining / c_safe)
                    cap_contr = np.floor(cap_b / c_safe)
                    contr = np.where(ok, np.minimum(contr, np.minimum(cap_contr, rem_contr)), 0.0)
                    contr = np.maximum(contr, 0.0)
                    stake = contr * cj
                    remaining = remaining - stake
                    delta = delta + (np.where(hj > 0.5, contr, 0.0) - stake)
                B = B_start + delta
            else:
                up, dn = var["up"], var["down"]
                is_maker = policy == "P4_HYBRID"
                Glist = (day["m_G50H"] if (is_maker and var["haircut"])
                         else day["m_G50"] if is_maker else
                         day["G50H"] if var["haircut"] else day["G50"])
                eff = B + pot
                up_ev = (~ph) & (eff >= up)
                if np.any(up_ev):
                    B = np.where(up_ev, eff, B)
                    pot = np.where(up_ev, 0.0, pot)
                    streak = np.where(up_ev, 0, streak)
                    ph = ph | up_ev
                if dn is not None:
                    dn_ev = ph & (B < dn)
                    ph = ph & (~dn_ev)
                kB = B
                if np.any(ph):
                    remaining = B.copy()
                    delta = np.zeros_like(B)
                    B_start = B
                    for j in range(MAXA):
                        Gj = Glist[j]
                        cj = day["m_cost"][j] if is_maker else cost_d[j]
                        hj = hitA_d[j]
                        if is_maker:
                            f0 = day["m_fill0"][j]
                            f1 = day["m_fill1"][j]
                            thr = np.where(hj > 0.5, f1, f0)
                            filled = U_fill[:, j:j + 1] < thr
                            ok = (ph & filled & (Gj > 0.0) & (remaining >= 1.0)
                                  & day["m_valid"][j])
                        else:
                            ok = ph & (Gj > 0.0) & (remaining >= 1.0)
                        c_safe = np.maximum(cj, 1e-9)
                        desired = B_start * Gj
                        contr = np.floor(desired / c_safe)
                        contr = np.where(ok & (contr < 1.0),
                                         np.maximum(np.floor(1.0 / c_safe), 1.0), contr)
                        rem_contr = np.floor(remaining / c_safe)
                        cap_contr = np.floor(cap_b / c_safe)
                        contr = np.where(ok, np.minimum(contr, np.minimum(cap_contr, rem_contr)), 0.0)
                        contr = np.maximum(contr, 0.0)
                        stake = contr * cj
                        remaining = remaining - stake
                        delta = delta + (np.where(hj > 0.5, contr, 0.0) - stake)
                    kB = B_start + delta
                rB, rpot, rstreak = B, pot, streak
                if np.any(~ph):
                    roll_kind = var["roll_kind"]
                    n_reset = var["roll_reset"]
                    if roll_kind == "single":
                        cr, hr, vr = day["r_cost"], day["r_hit"], day["r_valid"]
                    elif is_maker and roll_kind == "hybrid":
                        cut_path = cut_draws[day["combo_bin"], path_idx][:, None]
                        cpv = day["cp0"] * cut_path
                        cp_clip = np.clip(cpv, 0.0, 1.0)
                        fee_c = np.ceil(FEE_TAKER * cp_clip * (1.0 - cp_clip) * 100.0 - 1e-12) / 100.0
                        cr_cut = cpv + fee_c
                        vr_cut = day["combo_exists"] & (cpv < 0.99) & (day["p_combo"] > cr_cut)
                        if var["maker_mode"] == "L":
                            rm_c, rm_h = day["r_m_cost_L"], day["r_m_hit"]
                            rm_v = day["r_m_valid_L"]
                            rf0, rf1 = day["r_m_fill0_L"], day["r_m_fill1_L"]
                        else:
                            rm_c, rm_h = day["r_m_cost_L1"], day["r_m_hit"]
                            rm_v = day["r_m_valid_L1"]
                            rf0, rf1 = day["r_m_fill0_L1"], day["r_m_fill1_L1"]
                        thr_r = np.where(rm_h > 0.5, rf1, rf0)
                        filled_r = U_fill[:, MAXA:MAXA + 1] < thr_r
                        use_maker = filled_r & rm_v
                        cr = np.where(use_maker, rm_c, cr_cut)
                        hr = np.where(use_maker, rm_h, day["hit_combo"])
                        vr = np.where(use_maker, True, vr_cut)
                    else:
                        cp0d = day["cp0"]
                        if var["rfq_flat"]:
                            cpv = cp0d / Hcol
                        elif var["cut_mode"] == "slq028":
                            cut_path = cut_draws[day["combo_bin"], path_idx][:, None]
                            cpv = cp0d * cut_path
                        else:
                            cpv = cp0d
                        cp_clip = np.clip(cpv, 0.0, 1.0)
                        fee_c = np.ceil(FEE_TAKER * cp_clip * (1.0 - cp_clip) * 100.0 - 1e-12) / 100.0
                        cr = cpv + fee_c
                        hr = day["hit_combo"]
                        vr = day["combo_exists"] & (cpv < 0.99) & (day["p_combo"] > cr)
                    active = (~ph) & (B >= RUIN) & vr
                    is_roll = streak > 0
                    src = np.where(is_roll, pot, B)
                    target = np.where(is_roll, np.minimum(src, cap_b),
                                      np.minimum(1.0, np.minimum(cap_b, B)))
                    c_safe = np.maximum(cr, 1e-9)
                    contr = np.floor(target / c_safe)
                    afford = np.where(is_roll, src, B)
                    contr = np.where(active & (contr < 1.0) & (afford >= cr), 1.0, contr)
                    contr = np.where(active, np.minimum(contr, np.floor(cap_b / c_safe)), 0.0)
                    contr = np.where(active & (~is_roll),
                                     np.minimum(contr, np.floor(B / c_safe)), contr)
                    contr = np.maximum(contr, 0.0)
                    stake = contr * cr
                    leftover = np.where(is_roll, np.maximum(src - stake, 0.0), 0.0)
                    b_mid = B + np.where(is_roll, leftover, -stake)
                    win = active & (hr > 0.5)
                    payout = np.where(win, contr, 0.0)
                    newstreak = streak + 1
                    cashout = win & (newstreak >= n_reset)
                    lock = np.where(win & (~cashout),
                                    np.floor(0.25 * np.maximum(payout - 1.0, 0.0)), 0.0)
                    b_cand = b_mid + np.where(cashout, payout, lock)
                    pot_cand = np.where(win & (~cashout), payout - lock, 0.0)
                    streak_cand = np.where(win & (~cashout), newstreak, 0)
                    rB = np.where(active, b_cand, B)
                    rpot = np.where(active, pot_cand, pot)
                    rstreak = np.where(active, streak_cand, streak)
                B = np.where(ph, kB, rB)
                pot = np.where(ph, 0.0, rpot)
                streak = np.where(ph, 0, rstreak)
            eff = B + pot
            hit_ruin = eff < RUIN
            if np.any(hit_ruin):
                st["ruin"] = st["ruin"] | hit_ruin
                B = np.where(hit_ruin, 0.0, B)
                pot = np.where(hit_ruin, 0.0, pot)
                streak = np.where(hit_ruin, 0, streak)
                ph = np.where(hit_ruin, False, ph)
                eff = np.where(hit_ruin, 0.0, B + pot)
            st["B"], st["pot"], st["streak"], st["ph"] = B, pot, streak, ph
            st["peakw"] = np.maximum(st["peakw"], eff)
            st["HWM"] = np.maximum(st["HWM"], eff)
            dd = np.where(hit_ruin, 1.0, 1.0 - eff / np.maximum(st["HWM"], 1e-9))
            st["maxDD"] = np.maximum(st["maxDD"], dd)
            rr = np.log(np.maximum(eff, 0.01) / np.maximum(st["prev_eff"], 0.01))
            st["sum_r"] = st["sum_r"] + rr
            st["sum_r2"] = st["sum_r2"] + rr * rr
            st["prev_eff"] = eff
            if (t + 1) in snap_set:
                st["snaps"][t + 1] = dict(
                    eff=eff.copy(), peakw=st["peakw"].copy(), ruin=st["ruin"].copy(),
                    maxDD=st["maxDD"].copy(), sum_r=st["sum_r"].copy(),
                    sum_r2=st["sum_r2"].copy())
    return {vname: st["snaps"] for vname, st in states.items()}


def metrics_from_snap(snap, hz, cfg_b0, W):
    N = snap[VNAMES[0]]["eff"].shape[0]
    X = np.zeros((N, N_VAR * NMET), float)
    for vi, v in enumerate(VNAMES):
        s = snap[v]
        eff = s["eff"]
        logw = np.log(np.maximum(eff, 1e-6) / cfg_b0)
        rui = s["ruin"].astype(float)
        mdd = s["maxDD"]
        pk = s["peakw"]
        h1k = (pk >= TARGETS[0]).astype(float)
        h10k = (pk >= TARGETS[1]).astype(float)
        h100k = (pk >= TARGETS[2]).astype(float)
        h1m = (pk >= TARGETS[3]).astype(float)
        mr = s["sum_r"] / float(hz)
        vr = np.maximum(s["sum_r2"] / float(hz) - mr * mr, 0.0)
        sd = np.sqrt(np.maximum(vr, 1e-16))
        sharpe = np.where(np.abs(mr) > 1e-15, mr / sd * math.sqrt(252.0), 0.0)
        col = vi * NMET
        X[:, col + 0] = logw
        X[:, col + 1] = rui
        X[:, col + 2] = mdd
        X[:, col + 3] = h1k
        X[:, col + 4] = h10k
        X[:, col + 5] = h100k
        X[:, col + 6] = h1m
        X[:, col + 7] = sharpe
    means = X.mean(axis=0)
    boot = (W @ X.astype(np.float32)).astype(float)
    lo = np.percentile(boot, 2.5, axis=0)
    hi = np.percentile(boot, 97.5, axis=0)
    return X, means, lo, hi, boot


def extract_batch(fold_name, stress, fee_mode, snaps_by_var, snap_list, W):
    recs_out, paired_out = [], []
    for ci in range(NCFG):
        b0 = float(CFG_B0[ci])
        capv = float(CFG_CAP[ci])
        for hz in snap_list:
            snap = {v: {k: (a[:, ci] if isinstance(a, np.ndarray) and a.ndim == 2 else a)
                        for k, a in snaps_by_var[v][hz].items()} for v in VNAMES}
            X, means, lo, hi, boot = metrics_from_snap(snap, hz, b0, W)
            for vi, v in enumerate(VNAMES):
                col = vi * NMET
                logw = X[:, col]
                effv = snap[v]["eff"]
                rec = dict(
                    fold=fold_name, stress=stress, fee_mode=fee_mode,
                    variant=v, family=VMETA[v]["family"], policy=VMETA[v]["policy"],
                    B_up=VMETA[v]["up"], B_down=VMETA[v]["down"],
                    haircut_applied=VMETA[v]["haircut"], roll_kind=VMETA[v]["roll_kind"],
                    roll_reset=VMETA[v]["roll_reset"],
                    maker_mode=VMETA[v].get("maker_mode"),
                    B0=b0, cap=capv, horizon=int(hz),
                    mean_logw=float(means[col + 0]),
                    mean_logw_ci95=[float(lo[col + 0]), float(hi[col + 0])],
                    median_logw=float(np.median(logw)),
                    median_terminal_bankroll=float(np.median(effv)),
                    p_ruin=float(means[col + 1]),
                    p_ruin_ci95=[float(lo[col + 1]), float(hi[col + 1])],
                    maxdd_p95=float(np.percentile(snap[v]["maxDD"], 95)),
                    maxdd_mean=float(means[col + 2]),
                    maxdd_mean_ci95=[float(lo[col + 2]), float(hi[col + 2])],
                    sharpe_mean=float(means[col + 7]),
                    sharpe_ci95=[float(lo[col + 7]), float(hi[col + 7])],
                    p_hit_1k=float(means[col + 3]),
                    p_hit_10k=float(means[col + 4]),
                    p_hit_100k=float(means[col + 5]),
                    p_hit_1m=float(means[col + 6]),
                    p_abs=float(p_two_sided(logw)),
                )
                recs_out.append(rec)
                if v in TARGET_VARIANTS:
                    for comp in ALL_COMPARATORS:
                        bi = V_INDEX[comp]
                        bcol = bi * NMET
                        for met in DELTA_METRICS:
                            mi = MET_NAMES.index(met)
                            d = X[:, col + mi] - X[:, bcol + mi]
                            bd = boot[:, col + mi] - boot[:, bcol + mi]
                            paired_out.append(dict(
                                fold=fold_name, stress=stress, fee_mode=fee_mode,
                                variant=v, comparator=comp, metric=met,
                                B0=b0, cap=capv, horizon=int(hz),
                                diff=float(d.mean()),
                                ci95=[float(np.percentile(bd, 2.5)),
                                      float(np.percentile(bd, 97.5))],
                                p=p_two_sided(d),
                            ))
    return recs_out, paired_out


def shadow_audit(sd):
    out = dict(
        n_rows=int(len(sd)), n_dates=int(sd["slate_date"].nunique()),
        n_gids=int(sd["gid"].nunique()),
        date_range=[str(sd["slate_date"].min()), str(sd["slate_date"].max())],
        by_series={str(k): int(v) for k, v in sd["series"].value_counts().items()},
        by_sport={str(k): int(v) for k, v in sd["sport"].value_counts().items()},
        modes={},
    )
    for tag, fcol in [("L", "fill_at_L"), ("L1c", "fill_at_L_plus_1c")]:
        pt_g, ci_g = shadow_roi_cluster(sd, fcol, "gid", B_BOOT, SEED + 501)
        pt_d, ci_d = shadow_roi_cluster(sd, fcol, "slate_date", B_BOOT, SEED + 502)
        out["modes"][tag] = dict(point=pt_g, ci95_gid=ci_g, ci95_date=ci_d)
    by = {}
    for sp, g in sd.groupby("sport"):
        row = {}
        for tag, fcol in [("L", "fill_at_L"), ("L1c", "fill_at_L_plus_1c")]:
            f = g[fcol].to_numpy(bool)
            row[tag] = dict(
                n=int(len(g)), fill_rate=float(f.mean()) if len(g) else None,
                y_given_fill=float(g.loc[f, "hit"].mean()) if f.any() else None,
                y_all=float(g["hit"].mean()) if len(g) else None,
                adverse_selection=(float(g.loc[f, "hit"].mean() - g["hit"].mean())
                                   if f.any() else None),
            )
        by[str(sp)] = row
    out["by_sport_modes"] = by
    return out


def f3_audit_payload(F3, sd):
    q = F3[F3["model_p"].notna()].copy()
    ask = F3["ask"].to_numpy(float)
    hit = F3["hit"].to_numpy(float)
    prof = hit - ask - kalshi_fee(ask, "taker")
    roi_t = float(prof.mean() / max(ask.mean(), 1e-12))
    band = (F3["ask"] >= 0.80) & (F3["ask"] < 0.96)
    askb = F3.loc[band, "ask"].to_numpy(float)
    hitb = F3.loc[band, "hit"].to_numpy(float)
    profb = hitb - askb - kalshi_fee(askb, "taker")
    roi_b = float(profb.mean() / max(askb.mean(), 1e-12)) if len(askb) else None
    qp = q["model_p"].to_numpy(float)
    qh = q["hit"].to_numpy(float)
    return dict(
        settled_binary_legs=int(len(F3)),
        settled_binary_dates=int(F3["slate_date"].nunique()),
        settled_binary_gids=int(F3["gid"].nunique()),
        date_range=[str(F3["slate_date"].min()), str(F3["slate_date"].max())],
        coverage_gate_pass=bool(F3["slate_date"].nunique() >= 15 and len(F3) >= 23000),
        by_series={str(k): int(v) for k, v in F3["series"].value_counts().items()},
        by_sport={str(k): int(v) for k, v in F3["sport"].value_counts().items()},
        model_p_rows=int(len(q)),
        model_p_brier=float(np.mean((np.clip(qp, 0.01, 0.99) - qh) ** 2)) if len(q) else None,
        model_p_mean=float(qp.mean()) if len(q) else None,
        realized_hit=float(hit.mean()),
        taker_roi_all=roi_t,
        taker_roi_band80_96=roi_b,
        band80_96_n=int(band.sum()),
        shadow_sim_rows=int(len(sd)),
        shadow_sim_dates=int(sd["slate_date"].nunique()),
    )


def build_f3_fold_data(F3):
    d = F3[F3["model_p"].notna()].copy()
    d["price"] = d["ask"].astype(float)
    d["p"] = np.clip(pd.to_numeric(d["model_p"], errors="coerce").to_numpy(float), 0.01, 0.99)
    d["hit"] = d["hit"].astype(int)
    d["stream"] = d["sport"].astype(str)
    d["score"] = d["p"] - (d["price"] + kalshi_fee(d["price"], "taker"))
    d = (d.sort_values(["ticker", "score"], ascending=[True, False])
          .drop_duplicates(["ticker"], keep="first").copy())
    dates = sorted(d["slate_date"].unique())
    D = len(dates)
    dmap = {dt: i for i, dt in enumerate(dates)}
    top = (d.sort_values(["stream", "slate_date", "score", "gid"],
                         ascending=[True, True, False, True])
           .groupby(["stream", "slate_date"], sort=False).head(TOPK).copy())
    assets, regimes, conc_masks = [], np.zeros(D, bool), []
    for dt in dates:
        sub = top[top["slate_date"] == dt].sort_values("score", ascending=False)
        recs = [dict(stream=str(r["stream"]), sport=str(r["sport"]), gid=str(r["gid"]),
                     price=float(r["price"]), p=float(r["p"]), hit=int(r["hit"]))
                for _, r in sub.iterrows()]
        if len(recs) > MAXA:
            recs = recs[:MAXA]
        assets.append(recs)
        gids = [x["gid"] for x in recs]
        cnt = Counter(gids)
        maxcnt = max(cnt.values()) if cnt else 0
        p_arr = np.array([x["p"] for x in recs], float) if recs else np.zeros(0)
        c_arr = np.array([x["price"] for x in recs], float) if recs else np.zeros(0)
        if len(recs):
            c_arr = c_arr + kalshi_fee(c_arr, "taker")
            fb = np.where((c_arr < 1.0) & (p_arr > c_arr),
                          (p_arr - c_arr) / np.maximum(1.0 - c_arr, 1e-9), 0.0)
            w = 0.5 * fb
            if w.sum() > 1e-12:
                gw = {}
                for x, wi in zip(recs, w):
                    gw[x["gid"]] = gw.get(x["gid"], 0.0) + wi
                tot = sum(gw.values())
                hhi = float(sum((v / tot) ** 2 for v in gw.values())) if tot > 0 else 0.0
            else:
                hhi = float(sum((c / max(len(recs), 1)) ** 2 for c in cnt.values()))
        else:
            hhi = 0.0
        regimes[dmap[dt]] = bool(maxcnt >= 6 or hhi >= 0.25)
        conc_masks.append(np.array([cnt[g] >= 2 for g in gids], bool))
    roll_pool = {}
    for dt, g in d.groupby("slate_date", sort=False):
        roll_pool[dt] = dict(p=g["p"].to_numpy(float),
                             price=g["price"].to_numpy(float),
                             hit=g["hit"].to_numpy(float),
                             gid=g["gid"].astype(str).to_numpy(),
                             sport=g["sport"].astype(str).to_numpy())
    return dict(dates=dates, D=D, assets=assets, regimes=regimes,
                conc_masks=conc_masks, roll_pool=roll_pool, fold_name="F3", fold_id=99)


def run_fold_sim(fd, h_fold, maker_model, H_draw, cut_draws, W, seed_path):
    plan = build_plan(fd, h_fold, maker_model)
    days = DAYS_TO_SIM
    path_dates = make_path_dates(fd["D"], N_PATHS, days, seed=seed_path)
    snaps = simulate_group({v: plan for v in VNAMES}, path_dates, H_draw, cut_draws,
                           SNAP_DAYS, days, fill_seed=seed_path + 37)
    recs, paired = extract_batch(fd["fold_name"], "empirical", "taker", snaps,
                                 SNAP_DAYS, W)
    return recs, paired


def run_f3_sim(fd, h_fold, maker_model, H_draw, cut_draws, W, seed_path):
    plan = build_plan(fd, h_fold, maker_model)
    days = fd["D"]
    path_dates = make_path_dates(fd["D"], N_PATHS, days, seed=seed_path)
    snaps = simulate_group({v: plan for v in VNAMES}, path_dates, H_draw, cut_draws,
                           [days], days, fill_seed=seed_path + 37)
    recs, paired = extract_batch("F3", "empirical", "taker", snaps, [days], W)
    return recs, paired


def fmt_ci(ci):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_markdown(P, shadow_tab, f3_records, all_recs, all_paired):
    L = []
    A = L.append
    A("# FBQ-404 — Joint Hysteresis + Empirical SLQ-028 RFQ Cut + Fill-Conditional Maker")
    A("")
    A(f"**Verdict:** **{P['verdict']}** (EDGE={P['gates']['EDGE']}, "
      f"DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}); seed={SEED}, N={N_PATHS}, "
      f"B={B_BOOT}, horizons={SNAP_DAYS}, smoke={SMOKE}.")
    A("")
    A("## 1. Protocol")
    A("- F1: train 2023-24 -> test 2024-25; F2: train 2023-24+2024-25 -> test 2025-26; "
      "Nov 28-29 excluded; paired 5-date circular block bootstrap.")
    A("- Streams: exact FBQ-378 S1-S4 OOS tickets from `fbq378_work/streams_cache.parquet`; "
      "top-3 per stream/date by score; exact $1-integer contracts; exact Kalshi ceil fees.")
    A("- P1_K050 = pure 0.50x fractional Kelly taker; P2_RFQ_BASE = FBQ-391 "
      "P5_RFQ_UP40_DN20 taker unadjusted; P2_RFQ_FLATH = same with flat empirical H "
      "RFQ cut (supplementary); P3_SLQ028_CUT = P5_RFQ taker with SLQ-028 empirical "
      "floored cut(M) surface; P4_MAKER_L / P4_MAKER_L1C = fill-conditional maker "
      "singles at bid L / bid+1c in Kelly phase + <25x SLQ-028 RFQ hybrid rollover.")
    A("- B0 in [10,50,250]; caps in [50,250,1000]; horizons 365/730d; no committed/pushed files.")
    A("")
    A("## 2. SLQ-028 empirical cut surface")
    for b, v in P["slq028_surface"]["by_bin"].items():
        A(f"- {b}: n={v['n']}, waves={v['n_waves']}, median cut={v['cut_median']:.4f}, "
          f"wave CI95={fmt_ci(v['wave_ci95'])} (floor >=1.0, applied as cost multiplier "
          f"`price*cut`; SLQ-028 `price_direct=q/cut` sign bug documented).")
    A("- Rollover 2-leg combo M=1/(price1*price2) ~1.3-1.7x, so it lies in `<25x` "
      "(S=1 decomposition stage); `cut` is a cost premium, not a discount.")
    A("")
    A("## 3. F3 Dec-2026 real-Kalshi coverage and shadow maker audit")
    fa = P["f3_audit"]
    A(f"- F3 settled binary legs={fa['settled_binary_legs']}, ET dates={fa['settled_binary_dates']}, "
      f"gids={fa['settled_binary_gids']}, range={fa['date_range']}, coverage_gate={fa['coverage_gate_pass']}; "
      f"model_p rows={fa['model_p_rows']}, Brier={fa['model_p_brier']}, realized hit={fa['realized_hit']:.4f}.")
    A(f"- F3 taker ROI all={fa['taker_roi_all']:+.4f}, band80-96={fa['taker_roi_band80_96']:+.4f} "
      f"(n={fa['band80_96_n']}).")
    A("- Shadow maker sim (read-only `shadow_quotes.db`): rows="
      f"{fa['shadow_sim_rows']}, dates={fa['shadow_sim_dates']}.")
    for tag, label in [("L", "fill_at_L"), ("L1c", "fill_at_L+1c")]:
        m = P["shadow_audit"]["modes"][tag]
        pt, ci = m["point"], m["ci95_gid"]
        A(f"- {label}: fill_rate={pt['fill_rate']:.4f} CI_gid={fmt_ci(ci['fill_rate'])}, "
          f"E[y|fill]={pt['y_given_fill']:.4f}, E[y]={pt['y_all']:.4f}, "
          f"adverse={pt['adverse_selection']:+.4f} CI_gid={fmt_ci(ci['adverse_selection'])}, "
          f"maker ROI filled={pt['maker_roi_filled']:+.4f} CI_gid={fmt_ci(ci['maker_roi_filled'])}.")
    A("")
    A("## 4. Maker fill model table (empirical buckets; delta_use clipped at 0)")
    A("| Mode | Sport | Ask bin | spread_med | n_use | fill_rate | delta_emp | delta_use |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for r in shadow_tab.itertuples(index=False):
        if r.sport in ("ALL", "NBA") and int(r.bin) in (1, 2, 3, 4, 5):
            A(f"| {r.mode} | {r.sport} | {r.ask_bin} | {r.spread_median:.2f} | {r.n_use} | "
              f"{r.fill_rate:.3f} | {r.delta_emp:+.4f} | {r.delta_use:+.4f} |")
    A("")
    A("## 5. Headline F1/F2 paired results (B0=$10, cap=$1000, 730d)")
    A("| Fold | Variant | Mean logW [95% CI] | Median bankroll | P(ruin) | p95 maxDD | Sharpe | P($10k) |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for v in ["P0_FLAT1", "P1_K050", "P2_RFQ_BASE", "P2_RFQ_FLATH",
                  "P3_SLQ028_CUT", "P4_MAKER_L", "P4_MAKER_L1C"]:
            rr = next((r for r in all_recs if r["fold"] == fn and r["variant"] == v
                       and r["B0"] == 10.0 and r["cap"] == 1000.0
                       and r["horizon"] == SNAP_DAYS[-1]), None)
            if rr is None:
                continue
            A(f"| {fn} | {v} | {rr['mean_logw']:+.3f} {fmt_ci(rr['mean_logw_ci95'])} | "
              f"${rr['median_terminal_bankroll']:.2f} | {rr['p_ruin']:.4f} | "
              f"{rr['maxdd_p95']:.3f} | {rr['sharpe_mean']:+.3f} | {rr['p_hit_10k']:.4f} |")
    A("")
    A("## 6. Gate results and multiplicity")
    g = P["gates"]
    A(f"- Deployable cells: {g['deployable_cells_n']}; EDGE cells: {g['edge_cells_n']}; "
      f"F3 coverage gate: {g['f3_coverage_gate']}.")
    A(f"- Deployable rule: {g['DEPLOYABLE_FIX_rule']}")
    A(f"- EDGE rule: {g['EDGE_rule']}")
    A(f"- Multiplicity: paired m={P['multiplicity']['paired_m']}, "
      f"paired BH<=0.05={P['multiplicity']['paired_BH_le_005']}, "
      f"paired Holm<=0.05={P['multiplicity']['paired_Holm_le_005']}; "
      f"absolute m={P['multiplicity']['abs_m']}, abs BH<=0.05="
      f"{P['multiplicity']['abs_BH_le_005']}.")
    for c in P["deployable_fix_cells"][:10]:
        A(f"- deployable cell: {c['variant']} B0={c['B0']:.0f} cap={c['cap']:.0f} hz={c['horizon']} "
          f"abs_both={c['abs_growth_both_folds']} F1={c['fold_detail']['F1']['vs_P2_RFQ_BASE']} "
          f"F2={c['fold_detail']['F2']['vs_P2_RFQ_BASE']}")
    if not P["deployable_fix_cells"]:
        A("- None: no target variant beats both P1_K050 and P2_RFQ_BASE on paired log-wealth "
          "with CI>0 and BH q<=0.05 in both F1 and F2 without increasing ruin.")
    for c in P["edge_cells"][:10]:
        A(f"- edge cell: {c['variant']} B0={c['B0']:.0f} cap={c['cap']:.0f} hz={c['horizon']} "
          f"abs_ci={c['abs_ci95']} ruin_diff_P1={c['ruin_diff_P1']} ruin_diff_P2={c['ruin_diff_P2']}")
    A("")
    A("## 7. F3 zero-refit sanity (model_p from quote_time_log, no refit; 18 ET dates)")
    A("| Variant | B0 | cap | Mean logW [95% CI] | P(ruin) | Median bankroll |")
    A("|---|---:|---:|---|---:|---:|")
    for v in ["P1_K050", "P2_RFQ_BASE", "P2_RFQ_FLATH", "P3_SLQ028_CUT",
              "P4_MAKER_L", "P4_MAKER_L1C"]:
        for b0 in [10.0, 50.0]:
            rr = next((r for r in f3_records if r["variant"] == v and r["B0"] == b0
                       and r["cap"] == 250.0), None)
            if rr is None:
                continue
            A(f"| {v} | {b0:.0f} | 250 | {rr['mean_logw']:+.4f} {fmt_ci(rr['mean_logw_ci95'])} | "
              f"{rr['p_ruin']:.3f} | ${rr['median_terminal_bankroll']:.2f} |")
    A("")
    A("## 8. Limitations")
    for x in P["limitations"]:
        A(f"- {x}")
    A("")
    A("## 9. Artifacts")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- JSON: `research/freebuff_runs/{STEM}.json`")
    A(f"- Markdown: `research/freebuff_runs/{STEM}.md`")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(P, all_recs):
    lines = []
    lines.append(f"\n## FBQ-404 verified summary (2026-12-23)")
    lines.append(
        f"1. **Verdict: {P['verdict']}** (EDGE={P['gates']['EDGE']}, "
        f"DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}, deployable_cells="
        f"{len(P['deployable_fix_cells'])}, edge_cells={len(P['edge_cells'])}); FBQ-391 "
        f"P5_RFQ_UP40_DN20 hysteresis + SLQ-028 empirical floored cut(M) + "
        f"shadow_quotes fill-conditional maker; F1/F2 OOS zero overlap, Nov 28-29 excluded, "
        f"paired 5-date block bootstrap N={N_PATHS}, B={B_BOOT}, horizons={SNAP_DAYS}, "
        f"exact $1 integer contracts + Kalshi ceil fees.")
    fa = P["f3_audit"]
    sa = P["shadow_audit"]["modes"]
    lines.append(
        f"2. **F3/shadow coverage:** Dec-2026 real Kalshi F3={fa['settled_binary_legs']} "
        f"legs, {fa['settled_binary_dates']} ET dates, coverage_gate={fa['coverage_gate_pass']}, "
        f"realized_hit={fa['realized_hit']:.4f}, model_p_Brier={fa['model_p_brier']:.4f}; "
        f"shadow fill_at_L={sa['L']['point']['fill_rate']:.4f}, adverse="
        f"{sa['L']['point']['adverse_selection']:+.4f}, maker_ROI_filled="
        f"{sa['L']['point']['maker_roi_filled']:+.4f}; fill_at_L+1c="
        f"{sa['L1c']['point']['fill_rate']:.4f}, adverse="
        f"{sa['L1c']['point']['adverse_selection']:+.4f}.")
    lines.append(
        f"3. **SLQ-028 surface applied realistically:** cut=1/fill_fair_a is a cost premium; "
        f"<25x median={P['slq028_surface']['by_bin']['<25x']['cut_median']:.4f}, "
        f"25-100x={P['slq028_surface']['by_bin']['25-100x']['cut_median']:.4f}, "
        f"100-300x={P['slq028_surface']['by_bin']['100-300x']['cut_median']:.4f}, "
        f"300-1000x={P['slq028_surface']['by_bin']['300-1000x']['cut_median']:.4f}, "
        f">=1000x={P['slq028_surface']['by_bin']['>=1000x']['cut_median']:.4f}; "
        f"applied price*cut (floor 1.0), making most rollover combos invalid "
        f"(9/138 F1 and 33/138 F2 dates have valid combos).")
    lines.append(
        f"4. **OOS F1/F2 result:** P3_SLQ028_CUT and P4 maker hybrid vs P1/P2_RFQ_BASE; "
        f"non-increasing ruin gate (strict lower infeasible where P2 ruin=0); "
        f"deployable cells={len(P['deployable_fix_cells'])}; no target beat both "
        f"P1_K050 and P2_RFQ_BASE on paired log-wealth with BH q<=0.05 in both folds"
        if not P["deployable_fix_cells"] else
        f"4. **OOS F1/F2 result:** non-increasing ruin gate (strict lower infeasible "
        f"where P2 ruin=0); deployable cells={len(P['deployable_fix_cells'])}, "
        f"edge cells={len(P['edge_cells'])}; best headline="
        f"{P['gates'].get('headline_cell')}.")
    lines.append(
        f"5. **Artifacts/hygiene:** `{STEM}.py/.json/.md`; read-only inputs plus "
        f"`shadow_quotes.db` ?mode=ro and derived `fbq404_work` audit caches; no "
        f"master.db/pm.db/snapshots.db/WAL/SHM, no raw prediction dumps, no bets/APIs/"
        f"secrets/live processes, no git commit/push.")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    log(f"starting FBQ-404 smoke={SMOKE}")
    legs, legs_audit = load_legs()
    checks = {}
    tail_fits = {}
    for fold in FOLDS:
        checks[fold["name"]] = fold_checks(legs, fold)
        tr = legs[legs["season"].isin(fold["train"])]
        tail_fits[fold["name"]] = fit_pooled_haircut(tr, SEED + 11 * (1 if fold["name"] == "F1" else 2))
        log(f"{fold['name']} tail haircut h={tail_fits[fold['name']]['h']:.4f}")

    core, late, h29_sanity = load_h29_core()
    cut_surface = build_cut_draws(core)
    log(f"H29 core={h29_sanity['n_core']} waves={h29_sanity['n_core_waves']} "
        f"cut<25x={cut_surface['by_bin']['<25x']['cut_median']:.4f}")

    F3 = build_f3_audit()
    sd = build_shadow_sim()
    shadow = shadow_audit(sd)
    maker_table, shadow_tab = maker_table_from_shadow(sd)
    maker_model = dict(table=maker_table)
    f3_audit = f3_audit_payload(F3, sd)
    log(f"F3 legs={f3_audit['settled_binary_legs']} dates={f3_audit['settled_binary_dates']} "
        f"shadow rows={len(sd)} dates={sd['slate_date'].nunique()}")

    streams, streams_audit = load_streams()
    h_emp = calibrate_haircut_empirical()
    H_pool = h_emp["H_pool"]
    log(f"streams={len(streams)} H_cross={len(H_pool)} H_med={np.median(H_pool):.4f}")

    W = build_boot_weights(N_PATHS, B_BOOT, SEED + 2026)
    all_recs, all_paired, sim_audit = [], [], []
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        te = streams[streams["fold"] == fn]
        fd = build_fold_data(te, fn, fi)
        sim_audit.append(dict(
            fold=fn, D=int(fd["D"]),
            mean_assets_per_day=float(np.mean([len(a) for a in fd["assets"]])),
            min_assets_per_day=int(min(len(a) for a in fd["assets"])),
            max_assets_per_day=int(max(len(a) for a in fd["assets"]))))
        H_rng = np.random.default_rng(SEED + 101 * fi + 17)
        H_draw = np.clip(H_pool[H_rng.integers(0, len(H_pool), size=N_PATHS)], 1e-4, 2.0)
        log(f"{fn} D={fd['D']} assets/day={np.mean([len(a) for a in fd['assets']]):.2f} "
            f"simulating variants={N_VAR} days={DAYS_TO_SIM}")
        recs, paired = run_fold_sim(fd, tail_fits[fn]["h"], maker_model, H_draw,
                                    cut_surface["draws"], W, SEED + 1010 * (fi + 1))
        all_recs.extend(recs)
        all_paired.extend(paired)
        log(f"{fn} done records={len(recs)} paired={len(paired)}")

    pvals = np.array([r["p_abs"] for r in all_recs], float)
    q_abs = bh_adjust(pvals)
    h_abs = holm_adjust(pvals)
    for r, q, h in zip(all_recs, q_abs, h_abs):
        r["q_abs_bh"] = float(q)
        r["q_abs_holm"] = float(h)
    pp = np.array([r["p"] for r in all_paired], float)
    q_pair = bh_adjust(pp)
    h_pair = holm_adjust(pp)
    for r, q, h in zip(all_paired, q_pair, h_pair):
        r["q_bh"] = float(q)
        r["q_holm"] = float(h)

    rec_index = {(r["fold"], r["variant"], r["B0"], r["cap"], r["horizon"]): r for r in all_recs}
    pair_index = {(r["fold"], r["variant"], r["comparator"], r["metric"],
                   r["B0"], r["cap"], r["horizon"]): r for r in all_paired}

    deployable, abs_positive = [], []
    for v in TARGET_VARIANTS:
        for ci in range(NCFG):
            b0, capv = float(CFG_B0[ci]), float(CFG_CAP[ci])
            for hz in SNAP_DAYS:
                fold_detail = {}
                ok_all = True
                abs_both = True
                for fn in ["F1", "F2"]:
                    rr = rec_index.get((fn, v, b0, capv, hz))
                    abs_ok = bool(rr is not None and rr["mean_logw"] > 0
                                  and rr["mean_logw_ci95"][0] > 0
                                  and np.isfinite(rr["q_abs_bh"]) and rr["q_abs_bh"] <= 0.05)
                    abs_both = abs_both and abs_ok
                    comps = {}
                    fold_ok = True
                    for comp in PRIMARY_COMPARATORS:
                        lw = pair_index.get((fn, v, comp, "logw", b0, capv, hz))
                        ru = pair_index.get((fn, v, comp, "ruin", b0, capv, hz))
                        lw_ok = bool(lw is not None and lw["diff"] > 0
                                     and lw["ci95"][0] > 0 and lw["q_bh"] <= 0.05)
                        ruin_ok = bool(ru is not None and ru["diff"] <= 0.0)
                        comps[comp] = dict(
                            logw_diff=None if lw is None else lw["diff"],
                            logw_ci95=None if lw is None else lw["ci95"],
                            logw_q_bh=None if lw is None else lw["q_bh"],
                            ruin_diff=None if ru is None else ru["diff"],
                            ruin_ci95=None if ru is None else ru["ci95"],
                            ruin_q_bh=None if ru is None else ru["q_bh"],
                            pass_=bool(lw_ok and ruin_ok))
                        fold_ok = fold_ok and lw_ok and ruin_ok
                    flat = pair_index.get((fn, v, "P2_RFQ_FLATH", "logw", b0, capv, hz))
                    fold_detail[fn] = dict(
                        abs_growth_ok=abs_ok,
                        mean_logw=None if rr is None else rr["mean_logw"],
                        mean_logw_ci95=None if rr is None else rr["mean_logw_ci95"],
                        abs_q_bh=None if rr is None else rr["q_abs_bh"],
                        vs_P1_K050=comps["P1_K050"],
                        vs_P2_RFQ_BASE=comps["P2_RFQ_BASE"],
                        vs_P2_RFQ_FLATH_logw=dict(
                            diff=None if flat is None else flat["diff"],
                            ci95=None if flat is None else flat["ci95"],
                            q_bh=None if flat is None else flat["q_bh"]),
                    )
                    ok_all = ok_all and fold_ok
                cell = dict(
                    variant=v, B0=b0, cap=capv, horizon=int(hz),
                    abs_growth_both_folds=bool(abs_both),
                    abs_ci95={fn: fold_detail[fn]["mean_logw_ci95"] for fn in ["F1", "F2"]},
                    ruin_diff_P1={fn: fold_detail[fn]["vs_P1_K050"]["ruin_diff"]
                                  for fn in ["F1", "F2"]},
                    ruin_diff_P2={fn: fold_detail[fn]["vs_P2_RFQ_BASE"]["ruin_diff"]
                                  for fn in ["F1", "F2"]},
                    fold_detail=fold_detail)
                if abs_both:
                    abs_positive.append(cell)
                if ok_all:
                    deployable.append(cell)
    f3_ok = bool(f3_audit["coverage_gate_pass"])
    deployable_cells = deployable
    edge_cells = [c for c in deployable_cells
                  if c["abs_growth_both_folds"] and f3_ok]
    log(f"deployable_cells={len(deployable_cells)} edge_cells={len(edge_cells)} "
        f"abs_positive={len(abs_positive)} f3_coverage={f3_ok}")

    f3_records, f3_paired = [], []
    f3_error = None
    try:
        f3_fd = build_f3_fold_data(F3)
        H_rng = np.random.default_rng(SEED + 909)
        H_draw_f3 = np.clip(H_pool[H_rng.integers(0, len(H_pool), size=N_PATHS)], 1e-4, 2.0)
        f3_records, f3_paired = run_f3_sim(f3_fd, tail_fits["F2"]["h"], maker_model,
                                           H_draw_f3, cut_surface["draws"], W, SEED + 9090)
        log(f"F3 sim records={len(f3_records)} paired={len(f3_paired)}")
    except Exception as e:
        f3_error = str(e)
        log(f"F3 sim skipped/error: {e}")

    DEPLOYABLE_FIX = bool(deployable_cells)
    EDGE = bool(edge_cells)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    headline_cell = None
    cand = edge_cells or deployable_cells
    if cand:
        def _rank(c):
            vals = []
            for fn in ["F1", "F2"]:
                d = c["fold_detail"][fn]["vs_P2_RFQ_BASE"]["logw_diff"]
                vals.append(-1e9 if d is None else float(d))
            return min(vals)
        best = max(cand, key=_rank)
        headline_cell = (f"{best['variant']} B0=${best['B0']:.0f} "
                         f"cap=${best['cap']:.0f} hz={best['horizon']}d")

    DEPLOYABLE_FIX_rule = (
        "Target variant must beat BOTH primary comparators P1_K050 and P2_RFQ_BASE "
        "in both F1 and F2 on paired log-wealth (paired diff>0, 5-date block bootstrap "
        "95% CI lower>0, BH q<=0.05), with non-increasing ruin (paired ruin_diff<=0). "
        "Strict lower ruin was requested but is untestable against P2_RFQ_BASE when its "
        "ruin=0; non-increasing ruin is used and disclosed.")
    EDGE_rule = (
        "DEPLOYABLE FIX plus positive absolute mean log-wealth (>0, 95% CI lower>0, "
        "BH q_abs<=0.05) in both F1 and F2, plus F3 real-Kalshi coverage gate "
        "(>=15 ET dates and >=23,000 settled binary legs).")

    P = dict(
        study=STUDY,
        title="FBQ-404 joint hysteresis + empirical SLQ-028 RFQ cut + fill-conditional maker",
        verdict=verdict,
        seed=SEED,
        smoke=bool(SMOKE),
        N_paths=N_PATHS,
        B_boot=B_BOOT,
        horizons=[int(x) for x in SNAP_DAYS],
        block_len=BLOCK_LEN,
        config=dict(B0s=B0S, caps=CAPS, topk=TOPK, max_assets_per_day=MAXA,
                    ruin_floor=RUIN, target_bankrolls=TARGETS,
                    fee_taker=FEE_TAKER, fee_maker=FEE_MAKER,
                    target_variants=TARGET_VARIANTS,
                    primary_comparators=PRIMARY_COMPARATORS),
        folds=FOLDS,
        fold_checks=checks,
        fold_sim_audit=sim_audit,
        legs_audit=legs_audit,
        tail_haircuts=tail_fits,
        streams_audit=streams_audit,
        rfq_haircut_empirical=dict(stats=h_emp["stats"], H_pool_n=int(len(H_pool))),
        slq028_sanity=h29_sanity,
        slq028_surface=dict(
            method=("SLQ-028 core fills; cut=1/fill_fair_a; cost multiplier "
                    "effective_price=base_price*cut floored at 1.0"),
            point=cut_surface["point"], ci=cut_surface["ci"],
            draws=cut_surface["draws"], by_bin=cut_surface["by_bin"],
            floor=1.0, late_n=int(len(late)),
            wave_bootstrap_draws_per_sim_path=N_PATHS),
        f3_audit=f3_audit,
        shadow_audit=shadow,
        shadow_maker_table=shadow_tab.to_dict("records"),
        maker_model=dict(
            edges=ASK_EDGES.tolist(),
            table_entries=int(len(maker_table)),
            delta_rule="delta_use=min(0, delta_emp); f1/f0 shrink with p_safe=clip(p,0.05,0.95)",
            spread_rule="median per (mode,sport,ask_bin); exact-spread rows if n>=20 else all bin rows",
            bid_rule="L=clip(price-spread_hat+0.01*(mode=='L1c'),0.01,0.99)",
            sport_fallback="ALL ask-bin table when sport-specific key missing",
            fee="exact Kalshi maker ceil(0.0175*p*(1-p)*100)/100"),
        gates=dict(
            EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
            deployable_cells_n=len(deployable_cells),
            edge_cells_n=len(edge_cells),
            abs_positive_cells_n=len(abs_positive),
            f3_coverage_gate=f3_ok,
            DEPLOYABLE_FIX_rule=DEPLOYABLE_FIX_rule,
            EDGE_rule=EDGE_rule,
            headline_cell=headline_cell,
            strict_lower_ruin_requested=True,
            strict_lower_ruin_used=False,
            non_increasing_ruin_used=True),
        multiplicity=dict(
            abs_m=len(all_recs),
            abs_BH_le_005=int(np.sum(np.array([r["q_abs_bh"] for r in all_recs]) <= 0.05)),
            abs_Holm_le_005=int(np.sum(np.array([r["q_abs_holm"] for r in all_recs]) <= 0.05)),
            paired_m=len(all_paired),
            paired_BH_le_005=int(np.sum(np.array([r["q_bh"] for r in all_paired]) <= 0.05)),
            paired_Holm_le_005=int(np.sum(np.array([r["q_holm"] for r in all_paired]) <= 0.05))),
        deployable_fix_cells=deployable_cells,
        edge_cells=edge_cells,
        abs_positive_cells=abs_positive,
        results=all_recs,
        paired_diffs=all_paired,
        f3_zero_refit=dict(records=f3_records, paired=f3_paired, error=f3_error,
                           note="Diagnostic only: model_p from quote_time_log, no refit; not part of deployability gate."),
        limitations=[
            "shadow_quotes.db simulation has only 10 ET dates / 9,989 rows (Dec-2026), so fill-conditional maker estimates are short and non-primary.",
            "P2_RFQ_BASE has zero ruin in key parent cells; strict lower ruin is infeasible, so gating uses non-increasing ruin (ruin_diff<=0) and discloses the relaxation.",
            "F3 Dec-2026 zero-refit audit has 18 ET dates and 53,206 binary legs; coverage gate passes, but it remains a diagnostic and not a substitute for OOS F1/F2.",
            "No claims use synthetic translated_main_fair; all price/fee checks use real-vig asks or real Kalshi asks plus exact fees.",
            "SLQ-028 cut is applied as a cost multiplier on effective price (floor 1.0), correcting the SLQ-028 direct price=q/cut direction error.",
            "Most rollover combos become invalid after the empirical cut, so P4 maker variants predominantly trade singles and hybrid rollover rarely fires.",
            "Bootstrap inference conditions on observed streams and empirical fill-model buckets; it does not model exchange queue position beyond the shadow quote-process proxy.",
            "Research only; no bets, APIs, live wiring, secrets, or writes outside research/freebuff_runs/."],
        artifacts=dict(script=f"research/freebuff_runs/{STEM}.py",
                      json=f"research/freebuff_runs/{OUT_JSON.name}",
                      markdown=f"research/freebuff_runs/{OUT_MD.name}",
                      caches=[str(F3_CACHE), str(SHADOW_CACHE)]),
    )
    P_clean = sanitize(P)
    with open(OUT_JSON, "w") as fh:
        json.dump(P_clean, fh, indent=2, allow_nan=False)
    write_markdown(P_clean, shadow_tab, sanitize(f3_records),
                   sanitize(all_recs), sanitize(all_paired))
    if not SMOKE:
        append_master(P_clean, all_recs)
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}; verdict={verdict}")


if __name__ == "__main__":
    main()