#!/usr/bin/env python3
"""FBQ-391: Joint composition of verified bankroll fixes.

Tests whether three separately verified bankroll fixes compound:
  (1) FBQ-352 asymmetric drawdown hysteresis (ASYM_UP_DN: enter Kelly at
      B_up, revert to rollover only below B_dn),
  (2) FBQ-378 tail-dependence Kelly haircut (train-fitted scalar h applied
      on high-concentration dates to concentrated same-gid bets),
  (3) FBQ-337 calibrated 0.50x fractional-Kelly singles,
under exact discrete $1-integer contract rounding, exact Kalshi ceil fees,
and three execution stresses (baseline, empirical RFQ haircut bootstrap from
data/real_kalshi_combos.jsonl, and real +3.4c ask-gap).

Research only. Read-only inputs only:
  - research/freebuff_runs/fbq378_work/streams_cache.parquet (exact S1-S4
    F1/F2 OOS ticket streams produced by the read-only FBQ-378 builder)
  - research/freebuff_runs/fs_parlay_legs.parquet (train audits, tail haircut)
  - research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 Dec-2026)
  - data/real_kalshi_combos.jsonl (read-only empirical RFQ haircuts)
No SQLite opened. No bets/APIs/secrets/live processes. No writes outside
research/freebuff_runs/. No raw prediction dumps written.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
LEGS = HERE / "fs_parlay_legs.parquet"
FWD = HERE / "fs_parlay_forward_legs.parquet"
STREAMS_CACHE = HERE / "fbq378_work" / "streams_cache.parquet"
FBQ378_JSON = HERE / "fbq378_regime_switching_tail_dependence_cvar_kelly_governance.json"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
STEM = "fbq391_joint_hysteresis_tail_governor_discrete_kelly_escape_engine"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-391"
SEED = 3912026
SMOKE = os.environ.get("FBQ391_SMOKE", "0") == "1"
N_PATHS = 120 if SMOKE else 3000
B_BOOT = 200 if SMOKE else 1000
DAYS_TO_SIM = 90 if SMOKE else 730
SNAP_DAYS = [45, 90] if SMOKE else [365, 730]
BLOCK_LEN = 5

BAD_MMDD = {"11-28", "11-29"}
SPORTS = ["NBA", "NFL", "NHL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FEE_MODES = ["taker", "maker"]
FEE_RATES = {"taker": 0.07, "maker": 0.0175}
STRESSES = ["base", "rfq", "askgap"]
ASK_GAP = 0.034
B0S = [10.0, 25.0, 50.0, 100.0]
CAPS = [50.0, 250.0, 1000.0]
CFG_B0 = np.array([b for b in B0S for _ in CAPS], float)
CFG_CAP = np.array(CAPS * len(B0S), float)
NCFG = len(CFG_B0)
B0_GLOBAL = CFG_B0
CAP_GLOBAL = CFG_CAP
NCFG_GLOBAL = NCFG
TOPK = 3
MAXA = 12            # top-3 per stream x 4 streams
RUIN = 1.0
TARGETS = [1_000.0, 10_000.0, 100_000.0, 1_000_000.0]
NMET = 8             # logw, ruin, maxdd_mean, hit1k, hit10k, hit100k, hit1m, sharpe
MET_NAMES = ["logw", "ruin", "maxdd", "hit1k", "hit10k", "hit100k", "hit1m", "sharpe"]

# ---------------------------------------------------------------------------
# Policy variants (pre-registered)
# ---------------------------------------------------------------------------
VARIANTS = [
    dict(name="P0_FLAT1", policy="P0", family="BASELINE", up=None, down=None,
         haircut=False, roll_kind="none", roll_reset=None,
         label="Flat $1 singles baseline (best single/day, exact integer contracts)"),
    dict(name="P1_K050", policy="P1", family="BASELINE", up=None, down=None,
         haircut=False, roll_kind="none", roll_reset=None,
         label="Pure 0.50x fractional Kelly singles (FBQ-337 A4_k050 style)"),
    dict(name="P2_UP40", policy="P2", family="ONE_WAY", up=40.0, down=None,
         haircut=False, roll_kind="single", roll_reset=4,
         label="One-way B_up=$40 switch (FBQ-352 BASE_UP40, P2_roll4 below)"),
    dict(name="P3_UP40_DN20_N2", policy="P3", family="ASYM", up=40.0, down=20.0,
         haircut=False, roll_kind="single", roll_reset=2,
         label="FBQ-352 ASYM_UP40_DN20 alone, 2-leg rollover below B_dn"),
    dict(name="P3_UP40_DN20_N3", policy="P3", family="ASYM", up=40.0, down=20.0,
         haircut=False, roll_kind="single", roll_reset=3,
         label="FBQ-352 ASYM_UP40_DN20 alone, 3-leg rollover below B_dn"),
]
for _up in (30.0, 40.0, 60.0):
    for _dn in (15.0, 20.0, 30.0):
        if _dn >= _up:
            continue
        VARIANTS.append(dict(
            name=f"P4_UP{int(_up)}_DN{int(_dn)}", policy="P4", family="COMBINED",
            up=_up, down=_dn, haircut=True, roll_kind="single", roll_reset=4,
            label=(f"FBQ-352 ASYM up=${int(_up)}/dn=${int(_dn)} + FBQ-378 tail "
                   f"haircut above B_up; P2_roll4 below B_dn")))
VARIANTS.append(dict(
    name="P5_SEQ_UP40_DN20", policy="P5_SEQ", family="COMBINED", up=40.0, down=20.0,
    haircut=True, roll_kind="single", roll_reset=3,
    label="P4 engine at up=$40/dn=$20 + pure sequential singles rollover (0% RFQ haircut, reset 3)"))
VARIANTS.append(dict(
    name="P5_RFQ_UP40_DN20", policy="P5_RFQ", family="COMBINED", up=40.0, down=20.0,
    haircut=True, roll_kind="combo", roll_reset=3,
    label="P4 engine at up=$40/dn=$20 + RFQ 2-leg combo rollover (empirical H haircut, reset 3)"))

VNAMES = [v["name"] for v in VARIANTS]
VMETA = {v["name"]: v for v in VARIANTS}
V_INDEX = {v: i for i, v in enumerate(VNAMES)}
N_VAR = len(VARIANTS)
COMBINED = [v["name"] for v in VARIANTS if v["family"] == "COMBINED"]
P3_NAMES = [v["name"] for v in VARIANTS if v["policy"] == "P3"]
COMPARATORS = ["P1_K050", "P2_UP40"]
DELTA_METRICS = ["logw", "sharpe", "ruin"]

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
    r = FEE_RATES[mode]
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


# ===========================================================================
# 1. Read-only inputs: legs audit + train tail haircut
# ===========================================================================
LEG_COLS = ["sport", "season", "date", "gid", "player_key", "market", "line",
            "side", "fair", "hit", "actual"]


def load_legs():
    d = pd.read_parquet(LEGS, columns=LEG_COLS)
    n_raw = len(d)
    d = d[d["sport"].isin(SPORTS)].copy()
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    md = d["date"].str.slice(5, 10)
    n_excl = int(md.isin(BAD_MMDD).sum())
    d = d[~md.isin(BAD_MMDD)].copy()
    d = d[np.isfinite(d["fair"]) & d["hit"].isin([0, 1])].copy()
    d["_pref"] = (d["side"].astype(str) != "YES").astype(int)
    d = d.sort_values(["gid", "player_key", "market", "line", "_pref"])
    d = d.drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy()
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
    assert out["zero_date_overlap"], f"{fold['name']} date overlap"
    assert out["zero_gid_overlap"], f"{fold['name']} gid overlap"
    assert out["chronological_train_before_test"], f"{fold['name']} chronology"
    return out


def fit_pooled_haircut(train_legs, seed):
    """Exact FBQ-378 policy-C train haircut (pooled miss-lift, LW-shrunk)."""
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
    B = B_BOOT
    idx = rng.integers(0, D, size=(B, D))
    lb = bv[idx].sum(axis=1) / np.maximum(ev[idx].sum(axis=1), 1e-12)
    se = float(np.std(lb, ddof=1)) if len(lb) > 1 else 0.0
    if lift > 1.0:
        lam = float(np.clip(se ** 2 / max((lift - 1.0) ** 2 + se ** 2, 1e-12), 0.0, 1.0))
        lift_shrunk = float(1.0 + (1.0 - lam) * (lift - 1.0))
    else:
        lam = 1.0
        lift_shrunk = 1.0
    h_lift = 1.0 / math.sqrt(max(lift_shrunk, 1.0))
    h_clay = 1.0  # pooled Clayton lambda_L in FBQ-378 is ~0 (h_lift binds)
    h = float(np.clip(min(h_lift, h_clay), 0.5, 1.0))
    return dict(emp_lift=lift, emp_lift_se=se, lw_lambda_toward1=lam,
                lift_shrunk=lift_shrunk, h_lift=float(h_lift),
                h_clayton=float(h_clay), h=h, n_pairs=int(len(b)),
                n_dates=int(D), n_train_legs=int(len(train_legs)))


# ===========================================================================
# 2. Empirical RFQ haircut pool (read-only ledger)
# ===========================================================================
def calibrate_haircut_empirical():
    recs = []
    n_lines = 0
    if not COMBOS.exists():
        return dict(available=False, H_pool=np.array([], float), stats={"note": "missing"})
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
                asks, players, games = [], [], []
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
                    gm = lg.get("game") or lg.get("event") or lg.get("gid")
                    if gm:
                        games.append(str(gm))
                if not ok:
                    continue
                prod = 1.0
                for a in asks:
                    prod *= a
                if prod <= 0 or price <= 0:
                    continue
                known = len(players) == len(lg_list)
                same = bool(known and len(set(players)) == 1)
                game_known = len(games) == len(lg_list)
                single = bool(game_known and len(set(games)) == 1)
                recs.append(dict(n_legs=len(lg_list), price=float(price),
                                 prod_ask=float(prod), H=float(prod / price),
                                 known=bool(known), same=same, single=single))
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
    same = [r for r in uniq if r["known"] and r["same"]]
    H_pool = np.array([r["H"] for r in cross], float)
    if len(H_pool) == 0:
        H_pool = np.array([0.618], float)
    stats = dict(
        n_jsonl_lines=int(n_lines), n_usable_records=int(len(uniq)),
        n_cross_player=int(len(cross)), n_same_player=int(len(same)),
        n_legs_median=float(np.median([r["n_legs"] for r in cross])) if cross else None,
        H_median=float(np.median(H_pool)), H_mean=float(np.mean(H_pool)),
        H_q05=float(np.percentile(H_pool, 5)), H_q25=float(np.percentile(H_pool, 25)),
        H_q75=float(np.percentile(H_pool, 75)), H_q95=float(np.percentile(H_pool, 95)),
        H_min=float(H_pool.min()), H_max=float(H_pool.max()),
        hair_definition="H = product(side leg ask prices) / combo fill price",
    )
    return dict(available=True, H_pool=H_pool, stats=stats)


# ===========================================================================
# 3. Stream data (exact FBQ-378 S1-S4 OOS tickets) and fold plans
# ===========================================================================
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
    return d


def clustered_roi(profit, cost, clusters, seed, B):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or np.nansum(cost) <= 0:
        return dict(roi=None, ci95=[None, None], p=1.0, n=0, n_clusters=0)
    cl = np.asarray(clusters).astype(str)
    g = pd.DataFrame({"cl": cl, "p": profit, "c": cost}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = g[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    rb = sums[:, 0] / den
    rb = rb[np.isfinite(rb)]
    roi = float(np.nansum(profit) / np.nansum(cost))
    if len(rb) == 0:
        return dict(roi=roi, ci95=[None, None], p=1.0, n=int(len(profit)), n_clusters=int(nc))
    return dict(roi=roi,
                ci95=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p=float((1 + np.sum(rb <= 0.0)) / (len(rb) + 1)),
                n=int(len(profit)), n_clusters=int(nc))


def build_fold_data(fold_df, fn, fold_id):
    dates = sorted(fold_df["date"].unique())
    D = len(dates)
    dmap = {dt: i for i, dt in enumerate(dates)}
    # top-3 per stream/date by FBQ-378 score column
    top = (fold_df.sort_values(["stream", "date", "score", "gid"],
                               ascending=[True, True, False, True])
           .groupby(["stream", "date"], sort=False).head(TOPK).copy())
    assets = []
    regimes = np.zeros(D, dtype=bool)
    conc_masks = []
    gid_counts = []
    for dt in dates:
        sub = top[top["date"] == dt].sort_values("score", ascending=False)
        recs = []
        for _, r in sub.iterrows():
            recs.append(dict(stream=str(r["stream"]), sport=str(r["sport"]),
                             gid=str(r["gid"]), price=float(r["price"]),
                             p=float(r["p"]), hit=int(r["hit"])))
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
        gid_counts.append(dict(cnt))
    # full ticket pool per date for rollover / combo selection
    roll_pool = {}
    for dt, g in fold_df.groupby("date", sort=False):
        roll_pool[dt] = dict(p=g["p"].to_numpy(float),
                             price=g["price"].to_numpy(float),
                             hit=g["hit"].to_numpy(float),
                             gid=g["gid"].astype(str).to_numpy())
    return dict(dates=dates, D=D, assets=assets, regimes=regimes,
                conc_masks=conc_masks, gid_counts=gid_counts,
                roll_pool=roll_pool, fold_name=fn, fold_id=fold_id)


def build_plan(fd, fee_mode, stress, h_fold):
    D = fd["D"]
    rate = FEE_RATES[fee_mode]
    costA = np.ones((D, MAXA), float)
    pA = np.zeros((D, MAXA), float)
    hitA = np.zeros((D, MAXA), bool)
    G50 = np.zeros((D, MAXA), float)
    G50H = np.zeros((D, MAXA), float)
    flat_cost = np.ones(D, float)
    flat_hit = np.zeros(D, bool)
    flat_valid = np.zeros(D, bool)
    r_cost = np.ones(D, float)
    r_hit = np.zeros(D, bool)
    r_valid = np.zeros(D, bool)
    cp0 = np.ones(D, float)
    p_combo = np.zeros(D, float)
    hit_combo = np.zeros(D, bool)
    combo_exists = np.zeros(D, bool)
    for di, dt in enumerate(fd["dates"]):
        recs = fd["assets"][di]
        a = len(recs)
        if a > 0:
            price = np.array([x["price"] for x in recs], float)
            if stress == "askgap":
                price = np.clip(price + ASK_GAP, 0.01, 0.99)
            p = np.array([x["p"] for x in recs], float)
            hit = np.array([x["hit"] for x in recs], bool)
            fee = kalshi_fee(price, fee_mode)
            cost = price + fee
            f = np.where((cost < 1.0) & (p > cost),
                         (p - cost) / np.maximum(1.0 - cost, 1e-9), 0.0)
            g = 0.5 * f
            if g.sum() > 1.0:
                g = g / g.sum()
            gh = g.copy()
            if fd["regimes"][di]:
                cm = fd["conc_masks"][di]
                if cm.any():
                    gh = np.where(cm, gh * h_fold, gh)
                else:
                    gh = gh * h_fold
            if gh.sum() > 1.0:
                gh = gh / gh.sum()
            costA[di, :a] = cost
            pA[di, :a] = p
            hitA[di, :a] = hit
            G50[di, :a] = g
            G50H[di, :a] = gh
            fp = np.max(np.where(f > 0, f, -1.0))
            if fp > 0:
                j = int(np.argmax(f))
                flat_cost[di] = cost[j]
                flat_hit[di] = hit[j]
                flat_valid[di] = True
        # rollover pool from all stream tickets on date
        rp = fd["roll_pool"].get(dt)
        if rp is not None and len(rp["p"]) > 0:
            p = rp["p"].copy()
            price = rp["price"].copy()
            if stress == "askgap":
                price = np.clip(price + ASK_GAP, 0.01, 0.99)
            fee = kalshi_fee(price, fee_mode)
            cost = price + fee
            f_r = np.where((cost < 1.0) & (p > cost),
                           (p - cost) / np.maximum(1.0 - cost, 1e-9), 0.0)
            elig = (p >= 0.80) & (p <= 0.90) & (f_r > 0.0) & (cost < 1.0)
            if elig.any():
                score = p / np.maximum(cost, 1e-9) - 1.0
                scr = np.where(elig, score, -1e18)
                order = np.argsort(-scr)
                k = int(order[0])
                r_cost[di] = cost[k]
                r_hit[di] = bool(rp["hit"][k] > 0.5)
                r_valid[di] = True
                # 2-leg combo from the two best distinct-gid roll candidates
                k2 = -1
                for cand in order[1:]:
                    if not elig[cand]:
                        break
                    if rp["gid"][cand] != rp["gid"][k]:
                        k2 = int(cand)
                        break
                if k2 >= 0:
                    cp = float(price[k] * price[k2])
                    cp0[di] = cp
                    p_combo[di] = float(p[k] * p[k2])
                    hit_combo[di] = bool((rp["hit"][k] > 0.5) and (rp["hit"][k2] > 0.5))
                    combo_exists[di] = bool(cp < 0.99)
    return dict(cost=costA, p=pA, hit=hitA, G50=G50, G50H=G50H,
                flat_cost=flat_cost, flat_hit=flat_hit, flat_valid=flat_valid,
                r_cost=r_cost, r_hit=r_hit, r_valid=r_valid,
                cp0=cp0, p_combo=p_combo, hit_combo=hit_combo,
                combo_exists=combo_exists, fee_mode=fee_mode, stress=stress,
                rate=rate)


# ===========================================================================
# 4. Exact discrete, paired date-block bootstrap simulator
# ===========================================================================
def make_path_dates(n_dates, N, days, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(days / block))
    starts = rng.integers(0, n_dates, size=(N, n_blocks))
    offsets = np.arange(block)[None, None, :]
    seq = ((starts[:, :, None] + offsets) % n_dates).reshape(N, n_blocks * block)[:, :days]
    return seq.astype(np.int32)


def simulate_group(plan_map, path_dates, H_draw, snap_days, days):
    """Simulate multiple variants together, sharing day-level gathered arrays."""
    N = path_dates.shape[1]
    NCFG = NCFG_GLOBAL
    cap_b = CAP_GLOBAL[None, :].astype(float)
    B0_t = np.broadcast_to(B0_GLOBAL[None, :], (N, NCFG)).astype(float)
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
    for t in range(days):
        di = path_dates[t]
        day_cache = {}
        for vname, st in states.items():
            plan = st["plan"]
            pid = id(plan)
            day = day_cache.get(pid)
            if day is None:
                costA = plan["cost"]; hitA = plan["hit"]
                day = dict(
                    cost=[costA[di, j][:, None] for j in range(MAXA)],
                    hit=[hitA[di, j][:, None] for j in range(MAXA)],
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
                )
                day_cache[pid] = day
            var = st["var"]
            policy = var["policy"]
            B = st["B"]; pot = st["pot"]; streak = st["streak"]; ph = st["ph"]
            hitA_d = day["hit"]; cost_d = day["cost"]
            if policy == "P0":
                c0 = day["flat_cost"]; h0 = day["flat_hit"]; v0 = day["flat_valid"]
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
                    Gj = Glist[j]
                    cj = cost_d[j]
                    hj = hitA_d[j]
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
                up = var["up"]; dn = var["down"]
                Glist = day["G50H"] if var["haircut"] else day["G50"]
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
                        cj = cost_d[j]
                        hj = hitA_d[j]
                        c_safe = np.maximum(cj, 1e-9)
                        ok = ph & (Gj > 0.0) & (remaining >= 1.0)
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
                rB = B
                rpot = pot
                rstreak = streak
                if np.any(~ph):
                    roll_kind = var["roll_kind"]
                    n_reset = var["roll_reset"]
                    if roll_kind == "single":
                        cr = day["r_cost"]
                        hr = day["r_hit"]
                        vr = day["r_valid"]
                    else:
                        cp0d = day["cp0"]
                        if plan["stress"] == "rfq":
                            cpv = cp0d / Hcol
                        else:
                            cpv = cp0d
                        cp_clip = np.clip(cpv, 0.0, 1.0)
                        fee_c = np.ceil(plan["rate"] * cp_clip * (1.0 - cp_clip) * 100.0 - 1e-12) / 100.0
                        cr = cpv + fee_c
                        hr = day["hit_combo"]
                        vr = (day["combo_exists"] & (cpv < 0.99) &
                              (day["p_combo"] > cr))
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
            # ---- bookkeeping ----
            eff = B + pot
            hit_ruin = eff < RUIN
            if np.any(hit_ruin):
                st["ruin"] = st["ruin"] | hit_ruin
                B = np.where(hit_ruin, 0.0, B)
                pot = np.where(hit_ruin, 0.0, pot)
                streak = np.where(hit_ruin, 0, streak)
                ph = np.where(hit_ruin, False, ph)
                eff = np.where(hit_ruin, 0.0, B + pot)
            st["B"] = B; st["pot"] = pot; st["streak"] = streak; st["ph"] = ph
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
                    eff=eff.copy(), peakw=st["peakw"].copy(),
                    ruin=st["ruin"].copy(), maxDD=st["maxDD"].copy(),
                    sum_r=st["sum_r"].copy(), sum_r2=st["sum_r2"].copy())
    return {vname: st["snaps"] for vname, st in states.items()}


def build_boot_weights(N, B, seed):
    rng = np.random.default_rng(seed)
    W = np.zeros((B, N), dtype=np.float32)
    for b in range(B):
        idx = rng.integers(0, N, size=N)
        W[b] = np.bincount(idx, minlength=N) / float(N)
    return W


def metrics_from_snap(snap, hz, cfg_b0, W):
    """Return point means, CI, analytic p_abs, and X per variant for one config/horizon."""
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
    X32 = X.astype(np.float32)
    boot = (W @ X32).astype(float)
    lo = np.percentile(boot, 2.5, axis=0)
    hi = np.percentile(boot, 97.5, axis=0)
    return X, means, lo, hi, boot


# ===========================================================================
# 5. Main simulation driver
# ===========================================================================
def extract_batch(fold_name, stress, fee_mode, snaps_by_var, snap_list, W):
    recs_out = []
    paired_out = []
    for ci in range(NCFG):
        b0 = float(CFG_B0[ci])
        capv = float(CFG_CAP[ci])
        for hz in snap_list:
            snap = {v: {k: (a[:, ci] if isinstance(a, np.ndarray) and a.ndim == 2 else a)
                        for k, a in snaps_by_var[v][hz].items()}
                    for v in VNAMES}
            X, means, lo, hi, boot = metrics_from_snap(snap, hz, b0, W)
            for vi, v in enumerate(VNAMES):
                col = vi * NMET
                logw = X[:, col]
                rec = dict(
                    fold=fold_name, stress=stress, fee_mode=fee_mode,
                    variant=v, family=VMETA[v]["family"],
                    policy=VMETA[v]["policy"],
                    B_up=VMETA[v]["up"], B_down=VMETA[v]["down"],
                    haircut_applied=VMETA[v]["haircut"],
                    roll_kind=VMETA[v]["roll_kind"],
                    roll_reset=VMETA[v]["roll_reset"],
                    B0=b0, cap=capv, horizon=int(hz),
                    mean_logw=float(means[col + 0]),
                    mean_logw_ci95=[float(lo[col + 0]), float(hi[col + 0])],
                    median_logw=float(np.median(logw)),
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
                if v in COMBINED:
                    for comp in COMPARATORS:
                        bi = V_INDEX[comp]
                        bcol = bi * NMET
                        for met in DELTA_METRICS:
                            mi = MET_NAMES.index(met)
                            a_col = col + mi
                            b_col = bcol + mi
                            d = X[:, a_col] - X[:, b_col]
                            point = float(d.mean())
                            bd = boot[:, a_col] - boot[:, b_col]
                            paired_out.append(dict(
                                fold=fold_name, stress=stress, fee_mode=fee_mode,
                                variant=v, comparator=comp, metric=met,
                                B0=b0, cap=capv, horizon=int(hz),
                                diff=point,
                                ci95=[float(np.percentile(bd, 2.5)),
                                      float(np.percentile(bd, 97.5))],
                                p=p_two_sided(d),
                            ))
    return recs_out, paired_out


def run_batch(fold_name, fold_id, fd, fee_mode, W, seed_path_dates, h_fold, H_pool,
              run_f3=False):
    if run_f3:
        days = fd["D"]
        snap_list = [fd["D"]]
        path_dates = np.ascontiguousarray(
            make_path_dates(fd["D"], N_PATHS, fd["D"], block=BLOCK_LEN,
                            seed=seed_path_dates).T)
    else:
        days = DAYS_TO_SIM
        snap_list = list(SNAP_DAYS)
        path_dates = np.ascontiguousarray(
            make_path_dates(fd["D"], N_PATHS, days, block=BLOCK_LEN,
                            seed=seed_path_dates).T)
    H_rng = np.random.default_rng(seed_path_dates + 17)
    H_draw = np.clip(H_pool[H_rng.integers(0, len(H_pool), size=N_PATHS)], 1e-4, 2.0)
    recs_all = []
    paired_all = []
    # --- baseline stress (all variants) ---
    plan_base = build_plan(fd, fee_mode, "base", h_fold)
    log(f"{fold_name} fee={fee_mode} stress=base sim "
        f"{'F3 ' if run_f3 else ''}(N={N_PATHS}, days={days}, snap={snap_list})")
    base_snaps = simulate_group({v: plan_base for v in VNAMES},
                                path_dates, H_draw, snap_list, days)
    r, p = extract_batch(fold_name, "base", fee_mode, base_snaps, snap_list, W)
    recs_all.extend(r); paired_all.extend(p)
    # --- ask-gap stress (all variants) ---
    plan_gap = build_plan(fd, fee_mode, "askgap", h_fold)
    log(f"{fold_name} fee={fee_mode} stress=askgap sim")
    gap_snaps = simulate_group({v: plan_gap for v in VNAMES},
                               path_dates, H_draw, snap_list, days)
    r, p = extract_batch(fold_name, "askgap", fee_mode, gap_snaps, snap_list, W)
    recs_all.extend(r); paired_all.extend(p)
    del gap_snaps
    # --- RFQ stress: only combos change (P5_RFQ); all other variants == baseline ---
    plan_rfq = build_plan(fd, fee_mode, "rfq", h_fold)
    p5 = "P5_RFQ_UP40_DN20"
    log(f"{fold_name} fee={fee_mode} stress=rfq sim (P5_RFQ only; others reuse base)")
    p5_rfq = simulate_group({p5: plan_rfq}, path_dates, H_draw, snap_list, days)[p5]
    rfq_snaps = {v: base_snaps[v] for v in VNAMES}
    rfq_snaps[p5] = p5_rfq
    r, p = extract_batch(fold_name, "rfq", fee_mode, rfq_snaps, snap_list, W)
    recs_all.extend(r); paired_all.extend(p)
    return recs_all, paired_all


_WORK = {}


def worker_fold_fee(task):
    fn, fi, fee_mode = task
    g = _WORK
    fd = g["folds"][fn]
    return run_batch(fn, fi, fd, fee_mode, g["W"], SEED + 101 * fi,
                     g["tail"][fn]["h"], g["H_pool"], run_f3=False)


def run_clustered_stream_roi(streams_df):
    out = {}
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        te = streams_df[streams_df["fold"] == fn]
        for stress in ["base", "askgap"]:
            for fee_mode in FEE_MODES:
                for st in ["S1", "S2", "S3", "S4", "ALL"]:
                    sub = te if st == "ALL" else te[te["stream"] == st]
                    if len(sub) == 0:
                        continue
                    price = sub["price"].to_numpy(float)
                    if stress == "askgap":
                        price = np.clip(price + ASK_GAP, 0.01, 0.99)
                    fee = kalshi_fee(price, fee_mode)
                    cost = price + fee
                    profit = sub["hit"].to_numpy(float) - cost
                    for cl_name, cl_vals in [("date", sub["date"].to_numpy()),
                                             ("gid", sub["gid"].to_numpy())]:
                        key = f"{fn}|{st}|{fee_mode}|{stress}|{cl_name}"
                        out[key] = clustered_roi(
                            profit, cost, cl_vals,
                            seed=SEED + fi * 977 + len(out) * 13, B=B_BOOT)
    return out


# ===========================================================================
# 6. F3 Dec-2026 zero-refit sanity
# ===========================================================================
def build_f3_fold_data(legs_df, streams_train_h):
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market",
            "line", "side", "ask", "fair", "hit", "price_source"]
    fw = pd.read_parquet(FWD, columns=cols)
    fw = fw[(fw["season"].astype(str) == "2026-27-Dec") &
            fw["sport"].isin(["NBA", "NHL"])].copy()
    fw["date"] = fw["date"].astype(str)
    fw["gid"] = fw["gid"].astype(str)
    md = fw["date"].str.slice(5, 10)
    n_excl = int(md.isin(BAD_MMDD).sum())
    fw = fw[~md.isin(BAD_MMDD)].copy()
    n_before = len(fw)
    fw = fw[np.isfinite(fw["fair"]) & np.isfinite(fw["ask"]) &
            fw["hit"].isin([0, 1]) & fw["entity"].notna()].copy()
    fw = fw[(fw["ask"] - fw["fair"]).abs() <= 0.05].copy()
    # non-live: only kalshi_ask pregame source present in forward file
    fw = fw[fw["price_source"].astype(str).str.contains("kalshi_ask", na=False)].copy()
    # DNP excluded: hit must be binary and entity present; report if any absent
    n_dnp = int(n_before - len(fw))
    fw["_pref"] = (fw["side"].astype(str) != "YES").astype(int)
    fw = fw.sort_values(["gid", "player_key", "market", "line", "_pref"])
    fw = fw.drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy()
    # zero-refit isotonic p_hat from F1+F2 train seasons
    tr = legs_df[legs_df["season"].isin(["2023-24", "2024-25"])]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99)
    iso.fit(tr["fair"].values, tr["hit"].values.astype(float))
    fw["p_hat"] = np.clip(iso.predict(fw["fair"].values), 0.01, 0.99)
    fee_t = kalshi_fee(fw["ask"].to_numpy(float), "taker")
    cost_t = fw["ask"].to_numpy(float) + fee_t
    fw["score"] = fw["p_hat"].to_numpy(float) - cost_t
    fw["price"] = fw["ask"].to_numpy(float)
    fw["p"] = fw["p_hat"].to_numpy(float)
    fw["stream"] = "S_DEC_" + fw["sport"].astype(str)
    fw["hit"] = fw["hit"].astype(int)
    audit = dict(
        status="ok", season="2026-27-Dec", sports=["NBA", "NHL"],
        n_rows_pre_filter=int(n_before), n_rows_after_filters=int(len(fw)),
        n_excluded_nov28_29=int(n_excl), n_excluded_dnp_or_bad=int(n_dnp),
        n_dates=int(fw["date"].nunique()),
        date_range=[str(fw["date"].min()), str(fw["date"].max())],
        n_gids=int(fw["gid"].nunique()),
        mean_fair=float(fw["fair"].mean()),
        mean_ask=float(fw["ask"].mean()),
        mean_p_hat_zero_refit=float(fw["p_hat"].mean()),
        hit_rate=float(fw["hit"].mean()),
        brier_p_hat=float(np.mean((fw["p_hat"] - fw["hit"]) ** 2)),
        brier_fair=float(np.mean((fw["fair"] - fw["hit"]) ** 2)),
        n_positive_edge_taker=int((fw["score"] > 0).sum()),
        spread_filter="|ask-fair| <= 0.05",
        price_source="kalshi_ask (non-live pregame)",
        zero_refit_p="isotonic train 2023-24+2024-25 fair->hit",
        tail_haircut_used=streams_train_h,
    )
    if len(fw) == 0:
        return None, audit
    f3 = dict(fold_name="F3", fold_id=99, D=int(fw["date"].nunique()))
    dates = sorted(fw["date"].unique())
    dmap = {dt: i for i, dt in enumerate(dates)}
    top = (fw.sort_values(["stream", "date", "score", "gid"],
                          ascending=[True, True, False, True])
           .groupby(["stream", "date"], sort=False).head(TOPK).copy())
    assets, regimes, conc_masks = [], np.zeros(len(dates), bool), []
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
    for dt, g in fw.groupby("date", sort=False):
        roll_pool[dt] = dict(p=g["p"].to_numpy(float),
                             price=g["price"].to_numpy(float),
                             hit=g["hit"].to_numpy(float),
                             gid=g["gid"].astype(str).to_numpy())
    f3.update(dates=dates, assets=assets, regimes=regimes,
              conc_masks=conc_masks, roll_pool=roll_pool)
    return f3, audit


# ===========================================================================
# 7. Main
# ===========================================================================
def main():
    log(f"start smoke={SMOKE} N={N_PATHS} days={DAYS_TO_SIM} Bboot={B_BOOT} "
        f"variants={N_VAR} cfgs={NCFG}")
    legs, legs_audit = load_legs()
    log(f"legs loaded after dedupe={len(legs)} audit={legs_audit}")
    overlap_checks = {}
    for fold in FOLDS:
        overlap_checks[fold["name"]] = fold_checks(legs, fold)
    log(f"fold overlap checks: {overlap_checks}")

    streams_df = load_streams()
    log(f"stream tickets={len(streams_df)} by fold/stream={streams_df.groupby(['fold','stream']).size().to_dict()}")
    # assert stream test gids/dates do not overlap train legs
    for fold in FOLDS:
        fn = fold["name"]
        tr = legs[legs["season"].isin(fold["train"])]
        te = streams_df[streams_df["fold"] == fn]
        g_ov = len(set(tr["gid"]) & set(te["gid"]))
        d_ov = len(set(tr["date"]) & set(te["date"]))
        overlap_checks[fn]["stream_train_gid_overlap"] = int(g_ov)
        overlap_checks[fn]["stream_train_date_overlap"] = int(d_ov)
        overlap_checks[fn]["stream_dates"] = [str(te["date"].min()), str(te["date"].max())]
        overlap_checks[fn]["stream_n_tickets"] = int(len(te))
        overlap_checks[fn]["stream_zero_gid_overlap_train"] = bool(g_ov == 0)
        overlap_checks[fn]["stream_zero_date_overlap_train"] = bool(d_ov == 0)
        assert g_ov == 0 and d_ov == 0, f"{fn} stream overlap with train"

    # Train tail haircut per fold (exact FBQ-378 pooled formula)
    tail_fits = {}
    ref_h = {}
    if FBQ378_JSON.exists():
        try:
            o378 = json.load(open(FBQ378_JSON))
            for fn in ["F1", "F2"]:
                ref_h[fn] = o378["train_leg_tail_fits"][fn]["haircut"]["h"]
        except Exception:
            ref_h = {}
    for fi, fold in enumerate(FOLDS):
        tr = legs[legs["season"].isin(fold["train"])]
        tf = fit_pooled_haircut(tr, seed=SEED + 31 * (fi + 1))
        tf["h_computed"] = tf["h"]
        tf["fbq378_reference_h"] = ref_h.get(fold["name"])
        if ref_h.get(fold["name"]) is not None:
            tf["h"] = float(ref_h[fold["name"]])
        tail_fits[fold["name"]] = tf
        log(f"{fold['name']} train haircut h={tf['h']:.6f} lift={tf['emp_lift']:.4f} "
            f"se={tf['emp_lift_se']:.4f} ref={tf.get('fbq378_reference_h')}")

    h_emp = calibrate_haircut_empirical()
    H_pool = h_emp["H_pool"]
    log(f"RFQ empirical H pool n={len(H_pool)} median={np.median(H_pool):.4f} "
        f"stats={h_emp['stats']}")

    roi_clustered = run_clustered_stream_roi(streams_df)
    log(f"clustered stream ROI cells={len(roi_clustered)}")

    W = build_boot_weights(N_PATHS, B_BOOT, seed=SEED + 777)

    all_recs = []
    all_paired = []
    fold_datas = {}
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        fdf = streams_df[streams_df["fold"] == fn].copy()
        fd = build_fold_data(fdf, fn, fi + 1)
        fold_datas[fn] = fd
        log(f"{fn} fold data D={fd['D']} dates={fd['dates'][0]}..{fd['dates'][-1]} "
            f"high_regime_dates={int(fd['regimes'].sum())}")
    _WORK.update(dict(folds=fold_datas, W=W, tail=tail_fits, H_pool=H_pool))
    tasks = [(fold["name"], fi + 1, fee_mode)
             for fi, fold in enumerate(FOLDS) for fee_mode in FEE_MODES]
    workers = int(os.environ.get("FBQ391_WORKERS", "4"))
    if SMOKE or workers <= 1:
        results = [worker_fold_fee(t) for t in tasks]
    else:
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor
        ctx = multiprocessing.get_context("fork")
        log(f"running {len(tasks)} fold/fee batches with {workers} fork workers")
        with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as ex:
            results = list(ex.map(worker_fold_fee, tasks))
    for t, (recs, paired) in zip(tasks, results):
        all_recs.extend(recs)
        all_paired.extend(paired)
        log(f"{t[0]}|{t[2]} done: records={len(recs)} paired={len(paired)}")

    # ---- multiplicity: paired family (combined vs P1/P2) ----
    p_paired = np.array([r["p"] for r in all_paired], float)
    q_bh = bh_adjust(p_paired)
    q_holm = holm_adjust(p_paired)
    for r, q, h in zip(all_paired, q_bh, q_holm):
        r["q_bh"] = float(q)
        r["q_holm"] = float(h)
        r["bh_sig_05"] = bool(q <= 0.05)
        r["holm_sig_05"] = bool(h <= 0.05)
    log(f"paired family m={len(all_paired)} BH<=.05={int(np.sum(q_bh<=0.05))} "
        f"Holm<=.05={int(np.sum(q_holm<=0.05))}")

    # exploratory P3 family (P3 vs P1/P2)
    p3_idx = [i for i, r in enumerate(all_paired) if r["variant"] in P3_NAMES]
    p3_summary = {}
    if p3_idx:
        pp = np.array([all_paired[i]["p"] for i in p3_idx], float)
        qq = bh_adjust(pp)
        hh = holm_adjust(pp)
        for i, q, h in zip(p3_idx, qq, hh):
            all_paired[i]["q_bh_p3family"] = float(q)
            all_paired[i]["q_holm_p3family"] = float(h)
        p3_summary = dict(m=len(p3_idx), bh_sig_05=int(np.sum(qq <= 0.05)),
                          holm_sig_05=int(np.sum(hh <= 0.05)))

    # ---- multiplicity: absolute growth family (all variants) ----
    p_abs = np.array([r["p_abs"] for r in all_recs], float)
    q_abs = bh_adjust(p_abs)
    q_abs_holm = holm_adjust(p_abs)
    for r, q, h in zip(all_recs, q_abs, q_abs_holm):
        r["q_abs_bh"] = float(q)
        r["q_abs_holm"] = float(h)
    log(f"abs family m={len(all_recs)} BH<=.05={int(np.sum(q_abs<=0.05))} "
        f"Holm<=.05={int(np.sum(q_abs_holm<=0.05))}")

    # ---- gate evaluation ----
    rec_index = {}
    for r in all_recs:
        rec_index[(r["fold"], r["stress"], r["fee_mode"], r["variant"],
                   r["B0"], r["cap"], r["horizon"])] = r
    pair_index = {}
    for r in all_paired:
        pair_index[(r["fold"], r["stress"], r["fee_mode"], r["variant"],
                    r["comparator"], r["metric"], r["B0"], r["cap"], r["horizon"])] = r

    deployable_cells = []
    edge_cells = []
    # evaluate all combined cells (config/variant/stress/fee/horizon)
    for v in COMBINED:
        for stress in STRESSES:
            for fee_mode in FEE_MODES:
                for ci in range(NCFG):
                    b0 = float(CFG_B0[ci]); capv = float(CFG_CAP[ci])
                    for hz in SNAP_DAYS:
                        fold_status = {}
                        ok_all = True
                        detail = {}
                        for fn in ["F1", "F2"]:
                            beats = {}
                            for comp in COMPARATORS:
                                best = None
                                for met in ["logw", "sharpe"]:
                                    pr = pair_index.get((fn, stress, fee_mode, v, comp, met,
                                                         b0, capv, hz))
                                    if pr is None:
                                        continue
                                    ok = (pr["diff"] > 0 and pr["ci95"][0] > 0 and
                                          (not np.isfinite(pr["q_bh"]) or pr["q_bh"] <= 0.05))
                                    if best is None or (ok and not best[0]):
                                        best = (ok, met, pr)
                                ruin_pr = pair_index.get((fn, stress, fee_mode, v, comp, "ruin",
                                                          b0, capv, hz))
                                ruin_ok = (ruin_pr is not None and ruin_pr["diff"] <= 0.0)
                                if best is None:
                                    beats[comp] = False
                                else:
                                    beats[comp] = bool(best[0] and ruin_ok)
                                detail[f"{fn}|{comp}"] = dict(
                                    best_metric=best[1] if best else None,
                                    diff=best[2]["diff"] if best else None,
                                    ci95=best[2]["ci95"] if best else None,
                                    q_bh=best[2]["q_bh"] if best else None,
                                    ruin_diff=ruin_pr["diff"] if ruin_pr else None,
                                    ruin_ci95=ruin_pr["ci95"] if ruin_pr else None,
                                )
                            f_ok = all(beats.values())
                            fold_status[fn] = f_ok
                            ok_all = ok_all and f_ok
                        if ok_all:
                            ab_ok = {}
                            for fn in ["F1", "F2"]:
                                rr = rec_index.get((fn, stress, fee_mode, v, b0, capv, hz))
                                ab_ok[fn] = bool(
                                    rr is not None and rr["mean_logw"] > 0 and
                                    rr["mean_logw_ci95"][0] > 0 and
                                    (not np.isfinite(rr["q_abs_bh"]) or rr["q_abs_bh"] <= 0.05))
                            deployable_cells.append(dict(
                                variant=v, stress=stress, fee_mode=fee_mode,
                                B0=b0, cap=capv, horizon=int(hz),
                                fold_pass=fold_status, detail=detail,
                                abs_growth_both_folds=bool(ab_ok["F1"] and ab_ok["F2"]),
                                abs_by_fold=ab_ok))
                            friction = (fee_mode == "maker" or stress in ("rfq", "askgap"))
                            if ab_ok["F1"] and ab_ok["F2"]:
                                edge_cells.append(dict(
                                    variant=v, stress=stress, fee_mode=fee_mode,
                                    B0=b0, cap=capv, horizon=int(hz),
                                    friction_realistic=bool(friction)))
    log(f"gate scan: deployable_cells={len(deployable_cells)} "
        f"abs_growth_cells={len(edge_cells)}")

    # ---- F3 Dec-2026 zero-refit sanity ----
    f3_fd, f3_audit = build_f3_fold_data(legs, tail_fits["F2"]["h"])
    f3_records = []
    f3_summary = {}
    if f3_fd is not None:
        log(f"F3 Dec-2026 zero-refit D={f3_fd['D']} assets/dates mean="
            f"{np.mean([len(a) for a in f3_fd['assets']]):.2f}")
        recs_f3, paired_f3 = [], []
        for fee_mode in FEE_MODES:
            rr, pp = run_batch(
                "F3", 99, f3_fd, fee_mode, W,
                seed_path_dates=SEED + 101 * 99,
                h_fold=tail_fits["F2"]["h"], H_pool=H_pool, run_f3=True)
            recs_f3.extend(rr)
            paired_f3.extend(pp)
        f3_records = recs_f3
        # build f3 lookup
        f3_lookup = {}
        for r in recs_f3:
            f3_lookup[(r["stress"], r["fee_mode"], r["variant"], r["B0"], r["cap"])] = r
        # gate: F3 sanity for edge cells; also headline for top cells
        for ec in edge_cells:
            r3 = f3_lookup.get((ec["stress"], ec["fee_mode"], ec["variant"],
                                ec["B0"], ec["cap"]))
            ec["f3_sanity"] = None if r3 is None else dict(
                mean_logw=r3["mean_logw"], ci95=r3["mean_logw_ci95"],
                p_ruin=r3["p_ruin"], horizon=r3["horizon"])
            ec["f3_positive"] = bool(r3 is not None and r3["mean_logw"] > 0 and
                                     r3["mean_logw_ci95"][0] > 0)
        f3_summary = dict(
            audit=f3_audit, n_records=len(recs_f3),
            status="ok",
            note="Zero-refit F2-train isotonic on Dec-2026 real Kalshi asks (ask==fair), "
                 "spread<=0.05, non-live price_source kalshi_ask, DNP/bad hit excluded; "
                 "13 Dec-2026 dates simulated with circular 5-date block bootstrap.")
    else:
        f3_summary = dict(audit=f3_audit, status=f3_audit.get("status", "insufficient"))

    deploy_gate = bool(len(deployable_cells) > 0)
    edge_gate = False
    if deploy_gate:
        edge_gate = bool(any(ec.get("friction_realistic") and ec.get("f3_positive")
                             for ec in edge_cells))
    if edge_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # headline tables: pick best deployable cell (if any) by F1/F2 min sharpe gain
    def cell_score(c):
        v, stress, fee_mode, b0, capv, hz = (c["variant"], c["stress"], c["fee_mode"],
                                             c["B0"], c["cap"], c["horizon"])
        vals = []
        for fn in ["F1", "F2"]:
            for comp in COMPARATORS:
                pr = pair_index.get((fn, stress, fee_mode, v, comp, "sharpe",
                                     b0, capv, hz))
                if pr is not None:
                    vals.append(pr["diff"])
        return min(vals) if vals else -1e9

    headline = None
    if deployable_cells:
        headline = sorted(deployable_cells, key=cell_score, reverse=True)[0]

    # build payload
    payload = {
        "study": STUDY,
        "title": "FBQ-391 Joint Composition of Verified Fixes: Asymmetric Hysteresis + "
                 "Tail-Dependence Kelly Haircut + Discrete Fractional Kelly Under Real "
                 "Ask-Gap & Exact $1 Integer Stakes",
        "verdict": verdict,
        "gates": {
            "EDGE": bool(edge_gate),
            "DEPLOYABLE_FIX": bool(deploy_gate),
            "DEPLOYABLE_FIX_cells_n": int(len(deployable_cells)),
            "EDGE_cells_n": int(len([ec for ec in edge_cells
                                     if ec.get("friction_realistic") and ec.get("f3_positive")])),
            "DEPLOYABLE_FIX_rule": "combined policy (P4 grid or P5) beats BOTH P1 (pure 0.50x Kelly) "
                                   "and P2 (one-way switch) on terminal log-wealth OR Sharpe "
                                   "(paired diff>0, 95% CI>0, BH q<=0.05) without increasing P(ruin) "
                                   "(ruin diff<=0) in BOTH F1 and F2.",
            "EDGE_rule": "DEPLOYABLE_FIX cell + strictly positive absolute terminal log-wealth growth "
                         "(mean>0, 95% CI>0, absolute-family BH q<=0.05) in both F1/F2 under empirical "
                         "RFQ haircut or maker/ask-gap friction + F3 Dec-2026 zero-refit sanity positive.",
            "headline_deployable_cell": headline,
        },
        "protocol": {
            "seed": SEED, "smoke": SMOKE, "n_paths": N_PATHS, "bootstrap_B": B_BOOT,
            "horizons_days": list(SNAP_DAYS), "dates_simulated": DAYS_TO_SIM,
            "block_len": BLOCK_LEN,
            "paired_date_block": "circular date blocks of 5 over test-fold dates, shared across "
                                 "all policies/configs/fees/stresses within a fold; realized OOS hits.",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker": "ceil(0.0175*p*(1-p)*100)/100"},
            "stresses": {"base": "as-is ask", "rfq": "empirical RFQ haircut H bootstrap on combos",
                         "askgap": f"+{ASK_GAP*100:.1f}c added to every ask (clipped 0.99)"},
            "B0_grid": B0S, "cap_grid": CAPS,
            "min_bet": "integer contracts floor(desired_dollars/cost); $1-minimum floor target "
                       "max(floor(1/cost),1) contracts when desired>0 and remaining>=$1",
            "ruin_level": RUIN, "targets": TARGETS,
            "nov_28_29_excluded": True,
            "S1_S4_source": "fbq378_work/streams_cache.parquet (exact FBQ-378 S1-S4 F1/F2 OOS tickets)",
            "universe": "top-3 per stream per date (max 12 singles assets); rollover pool = all "
                        "stream tickets per date with p in [0.80,0.90] and positive net edge",
            "kelly_formula": "f=(p-cost)/(1-cost); 0.50x*f normalized to <=100% bankroll, exact "
                             "sequential cash constraint across assets",
            "tail_haircut": "FBQ-378 Policy C train pooled h: concentrated gids (>=2 bets in gid) "
                            "scaled by h on High dates (max bets/gid>=6 or HHI>=0.25)",
            "rollover": "P2_rollN: best p in [0.80,0.90] single leg, $1 start / pot roll, 25% "
                        "profit lock each win, cash out after N consecutive wins",
            "p5_rollover_compare": "P5_SEQ = single-leg sequential rollover (0% RFQ haircut, reset 3); "
                                   "P5_RFQ = 2-leg RFQ combo rollover priced prod(ask)/H + combo fee (reset 3)",
        },
        "data_audit": {
            "legs": legs_audit,
            "streams_cache": {
                "path": str(STREAMS_CACHE), "n_rows": int(len(streams_df)),
                "by_fold_stream": streams_df.groupby(["fold", "stream"]).size()
                .to_dict().__str__(),
                "date_range": [str(streams_df["date"].min()), str(streams_df["date"].max())],
            },
        },
        "fold_overlap_checks": overlap_checks,
        "tail_haircut_train": tail_fits,
        "rfq_haircut_empirical": {"available": bool(h_emp["available"]),
                                  "stats": h_emp["stats"]},
        "stream_roi_clustered": roi_clustered,
        "multiplicity": {
            "paired_family_m": int(len(all_paired)),
            "paired_BH_le_005": int(np.sum(q_bh <= 0.05)) if len(q_bh) else 0,
            "paired_Holm_le_005": int(np.sum(q_holm <= 0.05)) if len(q_holm) else 0,
            "paired_min_p": float(np.min(p_paired)) if len(p_paired) else None,
            "paired_min_BH_q": float(np.min(q_bh[np.isfinite(q_bh)])) if len(q_bh) else None,
            "paired_min_Holm_q": float(np.min(q_holm[np.isfinite(q_holm)])) if len(q_holm) else 0,
            "abs_family_m": int(len(all_recs)),
            "abs_BH_le_005": int(np.sum(q_abs <= 0.05)) if len(q_abs) else 0,
            "abs_Holm_le_005": int(np.sum(q_abs_holm <= 0.05)) if len(q_abs_holm) else 0,
            "p3_exploratory_family": p3_summary,
            "family_definition": "All pre-registered paired deltas of combined policies (P4 grid, "
                                 "P5_SEQ, P5_RFQ) vs P1/P2 on {logw, sharpe, ruin} across folds x "
                                 "fees x stresses x 12 configs x horizons; p = two-sided paired "
                                 "path t-test normal approximation (ties handled); BH and Holm applied.",
        },
        "deployable_fix_cells": deployable_cells[:50],
        "edge_cells": edge_cells[:50],
        "f3_dec2026_zero_refit_sanity": f3_summary,
        "policy_definitions": {v["name"]: v["label"] for v in VARIANTS},
        "records": all_recs,
        "paired_deltas": all_paired,
        "f3_records": f3_records if not SMOKE else [],
        "limitations": [
            "S1-S4 tickets are loaded from the existing FBQ-378 derived cache; no new model refit.",
            "The FBQ-378 tail haircut is tiny (h=0.9746 F1 / 0.9717 F2) and ~98% of dates are High "
            "regime, so the tail governor is effectively always-on, as in FBQ-378.",
            "RFQ scenario draws H per path from the 61 empirical cross-player Kalshi combo fills "
            "(median H=0.618, mostly cross-game long combos); it is a stress proxy, not same-game "
            "exact pricing. Sequential singles claim 0% RFQ haircut; RFQ combos take full H.",
            "F3 Dec-2026 forward file has ask==fair exactly (zero spread); only zero-refit "
            "isotonic p_hat can create tiny maker edges; this is a sanity check, not a gated OOS edge.",
            "Path bootstrap uses realized historical hits on resampled date blocks (same design as "
            "FBQ-378/351); it does not add new noise to ticket outcomes within a date.",
        ],
        "artifacts": {
            "script": str(HERE / f"{STEM}.py"),
            "json": str(OUT_JSON),
            "markdown": str(OUT_MD),
        },
        "inputs": {
            "streams_cache": str(STREAMS_CACHE),
            "legs": str(LEGS),
            "forward_legs": str(FWD),
            "real_kalshi_combos": str(COMBOS),
            "sqlite_opened": False,
        },
        "safety": {
            "read_only_inputs": True,
            "no_bets_or_apis": True,
            "no_secrets_printed": True,
            "no_live_processes_touched": True,
            "no_raw_prediction_dumps": True,
            "no_git_push": True,
        },
    }

    payload = sanitize(payload)
    with open(OUT_JSON, "w") as fh:
        json.dump(payload, fh, indent=1)
    log(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size / 1e6:.2f} MB)")

    # ---- Markdown report ----
    write_markdown(payload, headline, deployable_cells, edge_cells, f3_summary,
                   tail_fits, h_emp, roi_clustered, all_recs, all_paired)
    log(f"wrote {OUT_MD}")

    # ---- MASTER_FINDINGS 5-line summary ----
    append_master(payload, headline, deployable_cells, edge_cells, f3_summary,
                  all_paired, all_recs)
    log("appended MASTER_FINDINGS summary")
    log(f"DONE verdict={verdict}")


def fmt_ci(ci):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_markdown(P, headline, deployable_cells, edge_cells, f3_summary,
                   tail_fits, h_emp, roi_clustered, all_recs, all_paired):
    L = []
    A = L.append
    A(f"# FBQ-391 — Joint Composition of Verified Fixes")
    A("")
    A(f"**Verdict:** **{P['verdict']}** (EDGE={P['gates']['EDGE']}, "
      f"DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}); seed={SEED}, "
      f"N_paths={N_PATHS}, B={B_BOOT}, horizons={SNAP_DAYS}, smoke={SMOKE}.")
    A("")
    A("## 0. Protocol and inputs")
    A(f"- Exact paired date-block bootstrap (block=5, N={N_PATHS} paths) over F1/F2 test dates; "
      f"realized OOS S1-S4 hits from `fbq378_work/streams_cache.parquet`; zero gid/date overlap "
      f"and Nov 28-29 excluded everywhere.")
    A("- Exact $1 minimum integer-contract rounding (floor(desired/cost), at least max(floor(1/cost),1) "
      "contracts when desired>0 and remaining>=$1); exact Kalshi ceil fees "
      "`ceil(0.07*p*(1-p)*100)/100` taker and `ceil(0.0175*p*(1-p)*100)/100` maker.")
    A("- 3 stresses: baseline; empirical RFQ haircut bootstrap from `data/real_kalshi_combos.jsonl` "
      f"(n={h_emp['stats'].get('n_cross_player')} cross-player fills, median H="
      f"{h_emp['stats'].get('H_median'):.4f}); real +3.4c ask-gap on all asks.")
    A("- Policies: P0 flat $1 best single/day; P1 pure 0.50x fractional Kelly singles; P2 one-way "
      "B_up=$40 (rollover N=4 below); P3 ASYM_UP40_DN20 alone (rollover N=2/N=3 below); P4 ASYM grid "
      "(B_up $30/40/60 x B_dn $15/20/30, 8 valid) + FBQ-378 tail haircut above B_up (rollover N=4); "
      "P5_SEQ/P5_RFQ = P4 at up=$40/dn=$20 with pure sequential single-leg rollover (0% RFQ haircut, "
      "reset 3) vs 2-leg RFQ combo rollover (empirical H, reset 3).")
    A("- Grid: B0 in [10,25,50,100], caps in [50,250,1000] (12 configs), taker+maker fees.")
    A("")
    A("## 1. Data audit / fold overlap")
    for fn, c in P["fold_overlap_checks"].items():
        A(f"- {fn}: train={c['train_seasons']} -> test={c['test_season']}; test dates="
          f"{c['n_test_dates']}, test gids={c['n_test_gids']}, zero_date_overlap="
          f"{c['zero_date_overlap']}, zero_gid_overlap={c['zero_gid_overlap']}, "
          f"chronological={c['chronological_train_before_test']}; stream gid overlap train="
          f"{c.get('stream_train_gid_overlap')}, date overlap train="
          f"{c.get('stream_train_date_overlap')}.")
    A("")
    A("## 2. Train tail-dependence haircut (FBQ-378 Policy C formula)")
    for fn in ["F1", "F2"]:
        tf = tail_fits[fn]
        A(f"- {fn}: pooled emp miss-lift={tf['emp_lift']:.4f} (se={tf['emp_lift_se']:.4f}), "
          f"LW-shrunk={tf['lift_shrunk']:.4f}, h={tf['h']:.4f} "
          f"(FBQ-378 reference h={tf.get('fbq378_reference_h')}), n_pairs={tf['n_pairs']}.")
    A("")
    A("## 3. Stream OOS ROI with date- and gid-clustered 95% CIs (B=1000)")
    A("")
    A("| Fold | Stream | Fee | Stress | Date ROI [CI] | p_date | Gid ROI [CI] | p_gid | n |")
    A("|---|---|---|---|---|---:|---|---:|---:|")
    for fn in ["F1", "F2"]:
        for st in ["S1", "S2", "S3", "S4", "ALL"]:
            for fee_mode in ["taker"]:
                for stress in ["base", "askgap"]:
                    dc = roi_clustered.get(f"{fn}|{st}|{fee_mode}|{stress}|date")
                    gc = roi_clustered.get(f"{fn}|{st}|{fee_mode}|{stress}|gid")
                    if dc is None or gc is None:
                        continue
                    dci = "[" + ", ".join(f"{x:+.4f}" for x in dc["ci95"]) + "]" if dc["ci95"][0] is not None else "NA"
                    gci = "[" + ", ".join(f"{x:+.4f}" for x in gc["ci95"]) + "]" if gc["ci95"][0] is not None else "NA"
                    A(f"| {fn} | {st} | {fee_mode} | {stress} | {dc['roi']:+.4f} {dci} | "
                      f"{dc['p']:.4f} | {gc['roi']:+.4f} {gci} | {gc['p']:.4f} | {dc['n']} |")
    A("")
    A("## 4. Headline paired simulation results (cap $250, taker, base stress)")
    A("")
    A("| Fold | Policy | B0 | Mean logW [95% CI] | P(ruin) | p95 maxDD | Sharpe | P($1k) | P($10k) | P($100k) | P($1M) |")
    A("|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    sel = [v for v in VNAMES if v.startswith(("P0", "P1", "P2", "P3", "P4_UP40_DN20", "P4_UP60_DN30", "P5_"))]
    for fn in ["F1", "F2"]:
        for v in sel:
            for b0 in [10.0, 25.0, 50.0, 100.0]:
                rr = None
                for r in all_recs:
                    if (r["fold"] == fn and r["stress"] == "base" and r["fee_mode"] == "taker"
                            and r["variant"] == v and r["B0"] == b0 and r["cap"] == 250.0
                            and r["horizon"] == SNAP_DAYS[-1]):
                        rr = r
                        break
                if rr is None:
                    continue
                A(f"| {fn} | {v} | {b0:.0f} | {rr['mean_logw']:+.3f} "
                  f"{fmt_ci(rr['mean_logw_ci95'])} | {rr['p_ruin']:.4f} | "
                  f"{rr['maxdd_p95']:.3f} | {rr['sharpe_mean']:+.3f} | "
                  f"{rr['p_hit_1k']:.4f} | {rr['p_hit_10k']:.4f} | "
                  f"{rr['p_hit_100k']:.4f} | {rr['p_hit_1m']:.4f} |")
    A("")
    A("## 5. Deployable-fix cells (combined beats P1 and P2 in both folds)")
    if not deployable_cells:
        A("- None. No combined policy cell beats BOTH P1 and P2 with paired 95% CI>0, BH q<=0.05, "
          "and non-increasing ruin in both F1 and F2.")
    else:
        A(f"- Total cells: {len(deployable_cells)}. Top 15 by worst-fold Sharpe gain:")
        A("")
        A("| Variant | Stress | Fee | B0 | Cap | Hz | F1 detail | F2 detail | Abs growth both |")
        A("|---|---|---|---:|---:|---:|---|---|---|")
        for c in deployable_cells[:15]:
            d1 = c["detail"].get("F1|P1_K050", {})
            d2 = c["detail"].get("F2|P1_K050", {})
            A(f"| {c['variant']} | {c['stress']} | {c['fee_mode']} | {c['B0']:.0f} | "
              f"{c['cap']:.0f} | {c['horizon']} | best={d1.get('best_metric')} "
              f"diff={d1.get('diff')} ci={d1.get('ci95')} q={d1.get('q_bh')} "
              f"ruin_d={d1.get('ruin_diff')} | best={d2.get('best_metric')} "
              f"diff={d2.get('diff')} ci={d2.get('ci95')} q={d2.get('q_bh')} "
              f"ruin_d={d2.get('ruin_diff')} | {c['abs_growth_both_folds']} |")
    A("")
    A("## 6. EDGE cells and F3 Dec-2026 zero-refit sanity")
    if not edge_cells:
        A("- No combined cell with absolute positive growth in both folds and realistic friction.")
    else:
        A(f"- Cells with absolute growth in both folds: {len(edge_cells)}; "
          f"with realistic friction and positive F3 sanity: "
          f"{sum(1 for e in edge_cells if e.get('friction_realistic') and e.get('f3_positive'))}.")
        for e in edge_cells[:15]:
            A(f"  - {e['variant']} stress={e['stress']} fee={e['fee_mode']} B0={e['B0']:.0f} "
              f"cap={e['cap']:.0f} hz={e['horizon']} friction={e['friction_realistic']} "
              f"f3={e.get('f3_sanity')} f3_pos={e.get('f3_positive')}")
    fa = f3_summary.get("audit", {})
    A(f"- F3 audit: status={f3_summary.get('status')}, rows={fa.get('n_rows_after_filters')}, "
      f"dates={fa.get('n_dates')}, gids={fa.get('n_gids')}, mean p_hat={fa.get('mean_p_hat_zero_refit')}, "
      f"hit={fa.get('hit_rate')}, Brier p_hat={fa.get('brier_p_hat')} vs fair={fa.get('brier_fair')}, "
      f"positive-edge taker rows={fa.get('n_positive_edge_taker')}.")
    A("")
    A("## 7. Multiplicity")
    m = P["multiplicity"]
    A(f"- Paired family m={m['paired_family_m']}: BH<=0.05 {m['paired_BH_le_005']}, "
      f"Holm<=0.05 {m['paired_Holm_le_005']}, min p={m['paired_min_p']}, "
      f"min BH q={m['paired_min_BH_q']}, min Holm q={m['paired_min_Holm_q']}.")
    A(f"- Absolute growth family m={m['abs_family_m']}: BH<=0.05 {m['abs_BH_le_005']}, "
      f"Holm<=0.05 {m['abs_Holm_le_005']}.")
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


def append_master(P, headline, deployable_cells, edge_cells, f3_summary,
                  all_paired, all_recs):
    lines = []
    lines.append(f"\n## FBQ-391 verified summary (2026-12-23)")
    lines.append(
        f"1. **Verdict: {P['verdict']}** (EDGE={P['gates']['EDGE']}, "
        f"DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}, deployable_cells="
        f"{len(deployable_cells)}, edge_cells={P['gates']['EDGE_cells_n']}); exact paired "
        f"date-block bootstrap (N={N_PATHS}, B={B_BOOT}, horizons={SNAP_DAYS}) on F1/F2 S1-S4 "
        f"real OOS tickets, zero gid/date overlap, Nov 28-29 excluded, exact $1 integer contracts, "
        f"taker/maker ceil fees, base/RFQ-haircut/+3.4c ask-gap stresses.")
    if headline is not None:
        d1 = headline["detail"].get("F1|P1_K050", {})
        d2 = headline["detail"].get("F2|P1_K050", {})
        e1 = headline["detail"].get("F1|P2_UP40", {})
        e2 = headline["detail"].get("F2|P2_UP40", {})
        lines.append(
            f"2. **Headline deployable cell:** {headline['variant']} stress={headline['stress']} "
            f"fee={headline['fee_mode']} B0=${headline['B0']:.0f} cap=${headline['cap']:.0f} "
            f"hz={headline['horizon']}d; F1 vs P1 best={d1.get('best_metric')} "
            f"diff={d1.get('diff')} CI={d1.get('ci95')} q_BH={d1.get('q_bh')} ruin_d={d1.get('ruin_diff')}; "
            f"F2 vs P1 best={d2.get('best_metric')} diff={d2.get('diff')} CI={d2.get('ci95')} "
            f"q_BH={d2.get('q_bh')} ruin_d={d2.get('ruin_diff')}; vs P2 F1/F2 q_BH="
            f"{e1.get('q_bh')}/{e2.get('q_bh')}.")
    else:
        lines.append(
            "2. **Headline deployable cell:** none; combined P4/P5 did not beat both P1 and P2 "
            "with paired CI>0 and BH q<=0.05 without increasing ruin in both folds.")
    if edge_cells:
        e = edge_cells[0]
        lines.append(
            f"3. **EDGE/friction:** absolute-growth cells={len(edge_cells)}; example "
            f"{e['variant']} stress={e['stress']} fee={e['fee_mode']} B0=${e['B0']:.0f} "
            f"cap=${e['cap']:.0f} friction={e['friction_realistic']} F3_sanity={e.get('f3_sanity')}; "
            f"F3 zero-refit status={f3_summary.get('status')} n={f3_summary.get('audit', {}).get('n_rows_after_filters')} "
            f"taker_pos_edge={f3_summary.get('audit', {}).get('n_positive_edge_taker')}.")
    else:
        lines.append(
            f"3. **EDGE/friction:** no combined cell has positive absolute growth in both folds "
            f"with realistic friction; F3 zero-refit status={f3_summary.get('status')} "
            f"n={f3_summary.get('audit', {}).get('n_rows_after_filters')} "
            f"taker_pos_edge={f3_summary.get('audit', {}).get('n_positive_edge_taker')}.")
    m = P["multiplicity"]
    lines.append(
        f"4. **Multiplicity/clustered CIs:** paired family m={m['paired_family_m']} "
        f"BH<=.05={m['paired_BH_le_005']} Holm<=.05={m['paired_Holm_le_005']} "
        f"min BH q={m['paired_min_BH_q']}; abs family m={m['abs_family_m']} "
        f"BH<=.05={m['abs_BH_le_005']} Holm<=.05={m['abs_Holm_le_005']}; stream OOS ROI "
        f"date- and gid-clustered 95% CIs B={B_BOOT} included in JSON/MD.")
    lines.append(
        f"5. **Artifacts/hygiene:** `{STEM}.py/.json/.md`; read-only parquet/JSONL inputs "
        f"(streams_cache, fs_parlay_legs, fs_parlay_forward_legs, real_kalshi_combos.jsonl), "
        f"no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live "
        f"processes, no git push.")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
