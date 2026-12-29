#!/usr/bin/env python3
"""XRES-LIVE-2136952075145838812 step 2: lead-lag, gap episodes, fillable edge,
Polymarket overlap, game-state splits, stale-quote leg-hit / cash-out tests.

Reads compact panels from this work dir (step1 output). Writes metrics.json and
concise stdout. No protected DB opened; no network; no orders.
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import math
import os
import re
import time
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.dirname(os.path.abspath(__file__))
ET = ZoneInfo("America/New_York")
FEE = 0.07
SEED = 20261227
B = 1000
Z975 = 1.959963984540054

CAP_MIN = {"nba": 170, "nhl": 180, "nfl": 240, "ncaab": 165, "ncaaf": 240}


def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)


def fee_ceil(p):
    p = float(np.clip(p, 0.0, 1.0))
    return float(math.ceil(FEE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0)


def wilson(k, n, z=Z975):
    if n <= 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def boot_mean(vals, clusters, B=B, seed=SEED):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"n": 0}
    m0 = float(vals.mean())
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(vals)), "mean": m0, "ci": [None, None], "clusters": int(C)}
    S = np.bincount(codes, weights=vals, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sS = S[idx].sum(1)
    sN = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(sN > 0, sS / sN, np.nan)
    mb = mb[np.isfinite(mb)]
    return {"n": int(len(vals)), "mean": m0,
            "ci": [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
            "clusters": int(C)}


def boot_roi(pnl, cost, clusters, B=B, seed=SEED):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    if len(pnl) == 0 or cost.sum() <= 0:
        return {"n": 0}
    roi0 = float(pnl.sum() / cost.sum())
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(pnl)), "roi": roi0, "ci": [None, None], "clusters": int(C),
                "p_one": None}
    P = np.bincount(codes, weights=pnl, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sP = P[idx].sum(1)
    sK = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(sK > 0, sP / sK, np.nan)
    rb = rb[np.isfinite(rb)]
    p_one = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0)) if len(rb) else None
    return {"n": int(len(pnl)), "roi": roi0,
            "ci": [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))] if len(rb) > 1 else [None, None],
            "clusters": int(C), "p_one_sided": p_one}


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


# ------------------------------------------------------------------ load & prep
def load_panels():
    du = duckdb.connect()
    du.execute("SET memory_limit='1500MB'")
    du.execute("SET threads=2")
    meta = du.execute(f"SELECT * FROM read_parquet('{HERE}/event_meta.parquet')").fetchdf()
    meta["commence_epoch"] = meta["commence_epoch"].astype(float)
    # Kalshi h2h 1-min + spreads/totals (main line only) for later
    k = du.execute(f"""
        SELECT league, season, et_date, event_id, market, odds_outcome, ts, bid, ask, mid,
               result_yes, odds_point, commence_epoch
        FROM read_parquet('{HERE}/kalshi_min.parquet')
    """).fetchdf()
    k["ts"] = k["ts"].astype("int64")
    k = k.sort_values(["event_id", "market", "odds_outcome", "ts"]).reset_index(drop=True)
    return du, meta, k


def build_kalshi_series(k):
    """dict[(event_id, market, outcome)] -> dict of numpy arrays + meta."""
    out = {}
    kk = k[["event_id", "market", "odds_outcome", "ts", "bid", "ask", "mid", "result_yes",
            "league", "season", "et_date", "commence_epoch"]].copy()
    for key, g in kk.groupby(["event_id", "market", "odds_outcome"], sort=False):
        g = g.drop_duplicates("ts").sort_values("ts")
        out[key] = dict(
            ts=g["ts"].to_numpy(dtype=np.int64),
            mid=g["mid"].to_numpy(dtype=float),
            bid=g["bid"].to_numpy(dtype=float),
            ask=g["ask"].to_numpy(dtype=float),
            result=g["result_yes"].iloc[0],
            league=g["league"].iloc[0],
            season=g["season"].iloc[0],
            et_date=g["et_date"].iloc[0],
            commence=float(g["commence_epoch"].iloc[0]) if pd.notna(g["commence_epoch"].iloc[0]) else np.nan,
        )
    return out


def quote_at(ser, t, max_age=900):
    if ser is None:
        return None
    ts = ser["ts"]
    i = np.searchsorted(ts, t, side="right") - 1
    if i < 0:
        return None
    if t - ts[i] > max_age:
        return None
    return (int(ts[i]), float(ser["mid"][i]), float(ser["bid"][i]), float(ser["ask"][i]))


def prepare_odds(du, meta):
    o = du.execute(f"SELECT * FROM read_parquet('{HERE}/odds_min.parquet')").fetchdf()
    o["snap_epoch"] = pd.to_datetime(o["snapshot_ts"], utc=True, errors="coerce").map(
        lambda x: int(x.timestamp()) if pd.notna(x) else None)
    o["prob"] = np.where(o["price"] > 0, 100.0 / (o["price"] + 100.0), -o["price"] / (-o["price"] + 100.0))
    o["pk"] = o["point"].abs().round(1).fillna(-999.0)
    o["grp"] = o.groupby(["event_id", "snapshot_ts", "market", "pk", "bookmaker"], sort=False).ngroup()
    cnt = o.groupby("grp")["outcome"].transform("nunique")
    size = o.groupby("grp")["outcome"].transform("size")
    two = o[(size == 2) & (cnt == 2)].copy()
    two["pdev"] = two["prob"] / two.groupby("grp")["prob"].transform("sum")
    # per book/snapshot/outcome/market, choose modal point (max books)
    g = (two.groupby(["event_id", "snapshot_ts", "market", "outcome", "point"], dropna=False)
         .agg(pdev=("pdev", "mean"), n=("pdev", "size")).reset_index())
    g = g.sort_values(["event_id", "snapshot_ts", "market", "outcome", "n"], ascending=[True, True, True, True, False])
    g = g.drop_duplicates(["event_id", "snapshot_ts", "market", "outcome"], keep="first")
    keys = ["event_id", "snapshot_ts", "market", "outcome"]
    cons = g.groupby(["event_id", "snapshot_ts", "market", "outcome"], as_index=False).agg(
        prob_cons=("pdev", "mean"), point=("point", "first"), n_books=("n", "sum"))
    pin = two[two["bookmaker"] == "pinnacle"].groupby(
        ["event_id", "snapshot_ts", "market", "outcome", "point"], dropna=False, as_index=False).agg(
        prob_pin=("pdev", "first"))
    pin = pin.sort_values(["event_id", "snapshot_ts", "market", "outcome"]).drop_duplicates(
        ["event_id", "snapshot_ts", "market", "outcome"], keep="first")
    snap = cons.merge(pin, on=["event_id", "snapshot_ts", "market", "outcome"], how="left", suffixes=("", "_pin"))
    snap["point"] = snap["point"].fillna(-999.0)
    snap["point_pin"] = snap["point_pin"].fillna(snap["point"])
    snap["snap_epoch"] = pd.to_datetime(snap["snapshot_ts"], utc=True).map(lambda x: int(x.timestamp()))
    snap["sport"] = snap["event_id"].map(meta.set_index("event_id")["league"])
    snap["season"] = snap["event_id"].map(meta.set_index("event_id")["season"])
    snap["et_date"] = snap["event_id"].map(meta.set_index("event_id")["et_date"])
    snap["commence_epoch"] = snap["event_id"].map(meta.set_index("event_id")["commence_epoch"])
    snap["et_date"] = snap["et_date"].fillna(snap["event_id"].map(meta.set_index("event_id")["et_date"]))
    snap = snap.sort_values(["event_id", "market", "outcome", "snap_epoch"]).reset_index(drop=True)
    return o, snap


# ------------------------------------------------------------------ sharp analysis
def sharp_analysis(du, meta, kser, snap):
    snap = snap[snap["market"] == "h2h"].copy()
    snap["prob_use"] = snap["prob_pin"].fillna(snap["prob_cons"])
    # require event/outcome has Kalshi h2h series
    have = np.array([(e, "h2h", o) in kser for e, o in zip(snap["event_id"], snap["outcome"])])
    snap = snap[have].copy()
    snap = snap.dropna(subset=["prob_use"])
    log(f"h2h sharp snapshots with Kalshi series: {len(snap)} events={snap['event_id'].nunique()}")
    # remove duplicate snapshot rows per (event,outcome,snap)
    snap = snap.drop_duplicates(["event_id", "outcome", "snap_epoch"]).sort_values(
        ["event_id", "outcome", "snap_epoch"]).reset_index(drop=True)

    # attach kalshi quotes at snapshot and around
    q_cache = {}
    def kq(ev, oc, t):
        key = (ev, oc)
        if key not in kser:
            return None
        return quote_at(kser[key], t)

    prev_snap = snap.groupby(["event_id", "outcome"])["snap_epoch"].shift(1)
    prev_prob = snap.groupby(["event_id", "outcome"])["prob_use"].shift(1)
    prev_pt = snap.groupby(["event_id", "outcome"])["point"].shift(1)
    snap["prev_snap"] = prev_snap
    snap["prev_prob"] = prev_prob
    snap["prev_pt"] = prev_pt
    snap["dp"] = snap["prob_use"] - snap["prev_prob"]
    snap["gap_min"] = (snap["snap_epoch"] - snap["prev_snap"]) / 60.0
    snap["offset_min"] = (snap["snap_epoch"] - snap["commence_epoch"]) / 60.0
    snap["cap_min"] = snap["sport"].map(CAP_MIN).fillna(200)
    snap["phase"] = pd.cut(snap["offset_min"] / snap["cap_min"],
                           bins=[-1, 0.25, 0.5, 0.75, 10], labels=["early", "mid1", "mid2", "late"])

    rows = []
    for r in snap.itertuples(index=False):
        ev, oc, t0 = r.event_id, r.outcome, int(r.snap_epoch)
        ser = kser.get((ev, "h2h", oc))
        sh = {name: np.nan for name in ["m5", "m3", "m1", "m0", "p1", "p2", "p3", "p5", "p10"]}
        sh.update({"bid0": np.nan, "ask0": np.nan, "bar_ts0": np.nan, "last_change_age_s": np.nan, "spread0": np.nan})
        if ser is not None:
            for name, dt in [("m5", -300), ("m3", -180), ("m1", -60), ("m0", 0), ("p1", 60),
                             ("p2", 120), ("p3", 180), ("p5", 300), ("p10", 600)]:
                q = quote_at(ser, t0 + dt, max_age=900 if dt < 0 else 300)
                if q:
                    sh[name] = q[1]
                    if name == "m0":
                        sh["bid0"] = q[2]
                        sh["ask0"] = q[3]
                        sh["bar_ts0"] = q[0]
            i0 = np.searchsorted(ser["ts"], t0, side="right") - 1
            if i0 >= 0:
                j = i0
                while j > 0 and abs(ser["mid"][j] - ser["mid"][j - 1]) < 1e-9:
                    j -= 1
                sh["last_change_age_s"] = int(ser["ts"][i0] - ser["ts"][j]) if j < i0 else 0
            if pd.notna(sh.get("ask0")) and pd.notna(sh.get("bid0")):
                sh["spread0"] = sh["ask0"] - sh["bid0"]
        rows.append(sh)
    shdf = pd.DataFrame(rows)
    assert len(shdf) == len(snap), (len(shdf), len(snap))
    snap = pd.concat([snap.reset_index(drop=True), shdf.reset_index(drop=True)], axis=1)
    snap = snap[snap["m0"].notna()].reset_index(drop=True)
    snap["k_gap0"] = snap["m0"] - snap["prob_use"]  # Kalshi mid - sharp prob
    snap["gap_abs"] = snap["k_gap0"].abs()

    # ---------------- move events (>=2c change vs prev snapshot)
    mv = snap[snap["dp"].notna() & (snap["dp"].abs() >= 0.02)].copy()
    mv["sgn"] = np.sign(mv["dp"])
    # Kalshi level before snapshot, at snapshot, after
    for c in ["m0", "p1", "p2", "p3", "p5", "p10", "m5", "m3", "m1"]:
        mv[f"align_{c}"] = (mv[c] - mv["prob_use"]) * mv["sgn"]  # <0 means Kalshi below new sharp prob in move direction
    mv["stale_at_obs"] = mv["align_m0"] <= -0.02  # Kalshi still >=2c behind new level
    mv["moved_already"] = mv["align_m0"] >= -0.01
    # post-snapshot change in move direction (from Kalshi at obs)
    for c, lab in [("p1", "1m"), ("p2", "2m"), ("p3", "3m"), ("p5", "5m"), ("p10", "10m")]:
        mv[f"post_{lab}"] = (mv[c] - mv["m0"]) * mv["sgn"]
    # pre-snapshot change in move direction (last 3 min)
    mv["pre3"] = (mv["m0"] - mv["m3"]) * mv["sgn"] if "m3" in mv else np.nan
    # Kalshi at prev snapshot vs prev sharp
    # (attach by lookup through prev snapshot quote)
    kprev = []
    kprev_gap = []
    for r in mv.itertuples(index=False):
        ser = kser.get((r.event_id, "h2h", r.outcome))
        q = quote_at(ser, int(r.prev_snap), max_age=900) if (ser is not None and pd.notna(r.prev_snap)) else None
        kprev.append(q[1] if q else np.nan)
        kprev_gap.append((q[1] - r.prev_prob) if q else np.nan)
    mv["k_prev"] = kprev
    mv["k_prev_gap"] = kprev_gap
    mv["kalshi_led"] = (mv["k_prev_gap"] * mv["sgn"] >= 0.02) & (~mv["stale_at_obs"])
    # time-to-convergence to new sharp prob (within +-1c), capped at min(next snap, +1800s)
    conv_t = []
    for r in mv.itertuples(index=False):
        ser = kser.get((r.event_id, "h2h", r.outcome))
        if ser is None or pd.isna(r.p1):
            conv_t.append(np.nan)
            continue
        t0 = int(r.snap_epoch)
        ts = ser["ts"]
        mids = ser["mid"]
        a = np.searchsorted(ts, t0, side="right")
        b = np.searchsorted(ts, t0 + 1800, side="left")
        if pd.notna(r.gap_min):
            b = min(b, np.searchsorted(ts, t0 + int(r.gap_min * 60), side="left"))
        seg_t, seg_m = ts[a:b], mids[a:b]
        idx = np.where(np.abs(seg_m - r.prob_use) <= 0.01)[0]
        conv_t.append(float(seg_t[idx[0]] - t0) if len(idx) else np.nan)
    mv["conv_s"] = conv_t
    mv["conv_censored"] = mv["conv_s"].isna()

    def classify(r):
        if r.stale_at_obs:
            if pd.notna(r.conv_s):
                return "sharp_led_kalshi_followed"
            if not pd.isna(r.post_5m) and r.post_5m >= 0.02:
                return "sharp_led_kalshi_followed_slow"
            return "stale_no_convergence_5m"
        if r.kalshi_led:
            return "kalshi_led"
        if r.moved_already:
            return "kalshi_moved_in_gap_order_unknown"
        return "other"
    mv["who_first"] = mv.apply(classify, axis=1)

    # ---------------- gap episodes (snapshot-level gaps >=2c)
    ge = snap[snap["gap_abs"] >= 0.02].copy()
    ge["sgn_gap"] = np.sign(ge["k_gap0"])
    # episode duration: first bar after snapshot within 1c of sharp prob; censor at next snapshot or +1800s
    durs, cens, closers = [], [], []
    for r in ge.itertuples(index=False):
        ser = kser.get((r.event_id, "h2h", r.outcome))
        if ser is None:
            durs.append(np.nan); cens.append(True); closers.append("no_data"); continue
        t0 = int(r.snap_epoch)
        ts = ser["ts"]; mids = ser["mid"]
        a = np.searchsorted(ts, t0, side="right")
        end_t = t0 + 1800
        if pd.notna(r.prev_snap):
            pass
        # next snapshot time for same event/outcome
        nxt = snap[(snap["event_id"] == r.event_id) & (snap["outcome"] == r.outcome) &
                   (snap["snap_epoch"] > t0)]["snap_epoch"].min()
        if pd.notna(nxt):
            end_t = min(end_t, int(nxt))
        b = np.searchsorted(ts, end_t, side="left")
        seg_t, seg_m = ts[a:b], mids[a:b]
        idx = np.where(np.abs(seg_m - r.prob_use) <= 0.01)[0]
        if len(idx):
            durs.append(float(seg_t[idx[0]] - t0)); cens.append(False); closers.append("kalshi_converged")
        else:
            # did sharp move to Kalshi at next snapshot?
            if pd.notna(nxt):
                nrow = snap[(snap["event_id"] == r.event_id) & (snap["outcome"] == r.outcome) &
                            (snap["snap_epoch"] == nxt)].iloc[0]
                if abs(nrow["prob_use"] - r.m0) <= 0.01:
                    closers.append("sharp_caught_up")
                    durs.append(float(nxt - t0)); cens.append(False)
                    continue
            durs.append(float(end_t - t0)); cens.append(True); closers.append("unresolved")
    ge["dur_s"] = durs
    ge["censored"] = cens
    ge["closer"] = closers
    ge["next_snap_exists"] = ge["event_id"].isin(snap["event_id"])

    # ---------------- event-conditioned CCF at lags -5..+5
    # align Kalshi mid changes on minute grid around snapshot minute
    ccf_rows = {l: [] for l in range(-5, 6)}
    for r in mv.itertuples(index=False):
        ser = kser.get((r.event_id, "h2h", r.outcome))
        if ser is None:
            continue
        t0 = int(r.snap_epoch)
        m0 = (t0 // 60) * 60
        for lag in range(-5, 6):
            # Kalshi change in the minute ending at m0 + lag*60
            q1 = quote_at(ser, m0 + lag * 60, max_age=300)
            q0 = quote_at(ser, m0 + (lag - 1) * 60, max_age=300)
            if q1 and q0:
                ccf_rows[lag].append((q1[1] - q0[1]) * r.sgn)
    ccf = {}
    for lag, arr in ccf_rows.items():
        a = np.asarray(arr, float)
        ccf[str(lag)] = {"n": int(len(a)), "mean_signed_dk_pp": float(a.mean() * 100) if len(a) else None,
                         "share_dk_ge_1c": float(np.mean(a >= 0.01)) if len(a) else None,
                         "share_dk_le_neg1c": float(np.mean(a <= -0.01)) if len(a) else None}

    # ---------------- panel VAR(1) / Granger / FEVD on windows around move events
    var_rows = []
    for r in mv.itertuples(index=False):
        ser = kser.get((r.event_id, "h2h", r.outcome))
        if ser is None:
            continue
        t0 = int(r.snap_epoch)
        m0 = (t0 // 60) * 60
        prev_mid = None
        for lag in range(-10, 11):
            t = m0 + lag * 60
            q1 = quote_at(ser, t, max_age=300)
            q0 = quote_at(ser, t - 60, max_age=300)
            if q1 and q0:
                dk = q1[1] - q0[1]
                ds = float(r.dp) if lag == 0 else 0.0
                var_rows.append((r.event_id, t, dk, ds))
    vdf = pd.DataFrame(var_rows, columns=["event_id", "t", "dk", "ds"])
    var_res = {}
    if len(vdf) > 50:
        vdf = vdf.sort_values(["event_id", "t"])
        vdf["dk_l1"] = vdf.groupby("event_id")["dk"].shift(1)
        vdf["ds_l1"] = vdf.groupby("event_id")["ds"].shift(1)
        vdf["ds_l2"] = vdf.groupby("event_id")["ds"].shift(2)
        vv = vdf.dropna(subset=["dk", "dk_l1", "ds_l1", "ds_l2"])
        Y = vv["dk"].to_numpy()
        X = np.column_stack([np.ones(len(vv)), vv["dk_l1"], vv["ds_l1"], vv["ds_l2"]])
        coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
        resid = Y - X @ coef
        # cluster-robust SE by event
        codes, uniq = pd.factorize(vv["event_id"])
        XtX_inv = np.linalg.pinv(X.T @ X)
        meat = np.zeros((X.shape[1], X.shape[1]))
        for c in range(len(uniq)):
            m = codes == c
            Xc = X[m]; rc = resid[m]
            s = Xc.T @ rc
            meat += np.outer(s, s)
        V = XtX_inv @ meat @ XtX_inv
        se = np.sqrt(np.diag(V) + 1e-18)
        tstats = coef / se
        from math import erf, sqrt
        pvals = [float(2 * (1 - 0.5 * (1 + erf(abs(t) / sqrt(2))))) for t in tstats]
        # bivariate VAR(1) for FEVD
        A = np.zeros((2, 2))
        vv2 = vdf.dropna(subset=["dk", "ds", "dk_l1", "ds_l1"])
        Y2 = vv2[["dk", "ds"]].to_numpy()
        X2 = np.column_stack([np.ones(len(vv2)), vv2[["dk_l1", "ds_l1"]].to_numpy()])
        Bcoef, *_ = np.linalg.lstsq(X2, Y2, rcond=None)
        A = Bcoef[1:].T  # A[i,j] effect of j lag on i
        E = Y2 - X2 @ Bcoef
        Sig = np.cov(E.T)
        # FEVD at h=5 with Cholesky
        L = np.linalg.cholesky(Sig + 1e-14 * np.eye(2))
        Phi = [np.eye(2)]
        for h in range(1, 6):
            Phi.append(A @ Phi[-1])
        fe = np.zeros((2, 2))
        for j in range(2):
            shock = L[:, j]
            acc = np.zeros(2)
            for h in range(5):
                acc += (Phi[h] @ shock) ** 2
            fe[:, j] = acc
        tot = fe.sum(1)
        var_res = {
            "n_rows": int(len(vdf)), "n_lag_rows": int(len(vv)), "events": int(vdf["event_id"].nunique()),
            "dk_on_dk_l1": {"coef": float(coef[1]), "se": float(se[1]), "t": float(tstats[1]), "p": pvals[1]},
            "dk_on_ds_l1": {"coef": float(coef[2]), "se": float(se[2]), "t": float(tstats[2]), "p": pvals[2]},
            "dk_on_ds_l2": {"coef": float(coef[3]), "se": float(se[3]), "t": float(tstats[3]), "p": pvals[3]},
            "var1_A": A.tolist(),
            "fevd_h5_share_dk_from_ds": float(fe[0, 1] / tot[0]) if tot[0] > 0 else None,
            "fevd_h5_share_ds_from_dk": float(fe[1, 0] / tot[1]) if tot[1] > 0 else None,
            "note": "sharp jump placed at snapshot observation minute; interval-censored between snapshots",
        }

    # ---------------- summaries by sport / phase / liquidity / season / week
    def move_summary(df):
        if len(df) == 0:
            return {"n": 0}
        out = {
            "n": int(len(df)),
            "events": int(df["event_id"].nunique()),
            "share_stale_at_obs": float(df["stale_at_obs"].mean()),
            "share_kalshi_led": float(df["kalshi_led"].mean()),
            "share_moved_already": float(df["moved_already"].mean()),
            "share_followed": float((df["who_first"] == "sharp_led_kalshi_followed").mean()),
            "share_no_conv_5m": float((df["who_first"] == "stale_no_convergence_5m").mean()),
            "who_counts": df["who_first"].value_counts().to_dict(),
            "mean_abs_dp_pp": float(df["dp"].abs().mean() * 100),
            "median_gap_min": float(df["gap_min"].median()) if df["gap_min"].notna().any() else None,
            "share_conv_within_5m": float((~df["conv_censored"]).mean()) if "conv_censored" in df else None,
            "median_conv_s": float(df["conv_s"].median()) if df["conv_s"].notna().any() else None,
        }
        for lab in ["1m", "2m", "3m", "5m", "10m"]:
            c = f"post_{lab}"
            if c in df:
                out[f"share_kalshi_moves_toward_sharp_{lab}"] = float((df[c] >= 0.01).mean())
                out[f"mean_post_toward_pp_{lab}"] = float(df[c].mean() * 100) if df[c].notna().any() else None
        return out

    by_sport = {k: move_summary(v) for k, v in mv.groupby("sport")}
    by_season = {f"{k[0]}|{k[1]}": move_summary(v) for (k), v in mv.groupby(["season", "sport"])}
    mv["liq_q"] = pd.qcut(mv["spread0"].rank(method="first"), 4, labels=["tight", "q2", "q3", "wide"])
    by_liq = {str(k): move_summary(v) for k, v in mv.groupby("liq_q", observed=True)}
    by_phase = {str(k): move_summary(v) for k, v in mv.groupby("phase", observed=True)}
    mv["week"] = pd.to_datetime(mv["et_date"]).dt.strftime("%G-W%V")
    by_week = {str(k): move_summary(v) for k, v in mv.groupby("week")}

    # gap episode summaries
    def ep_summary(df):
        if len(df) == 0:
            return {"n": 0}
        return {
            "n_snapshot_gaps": int(len(df)),
            "events": int(df["event_id"].nunique()),
            "mean_gap_abs_pp": float(df["gap_abs"].mean() * 100),
            "median_gap_abs_pp": float(df["gap_abs"].median() * 100),
            "median_dur_s": float(df["dur_s"].median()) if df["dur_s"].notna().any() else None,
            "mean_dur_s": float(df["dur_s"].mean()) if df["dur_s"].notna().any() else None,
            "share_censored": float(df["censored"].mean()),
            "closers": df["closer"].value_counts().to_dict(),
        }
    gap_by_sport = {k: ep_summary(v) for k, v in ge.groupby("sport")}
    gap_info = {
        "all": ep_summary(ge),
        "by_sport": gap_by_sport,
        "by_phase": {str(k): ep_summary(v) for k, v in ge.groupby("phase", observed=True)},
        "by_season": {f"{k[0]}|{k[1]}": ep_summary(v) for k, v in ge.groupby(["season", "sport"])},
    }

    snap["gap_bucket"] = pd.cut(snap["gap_abs"], bins=[-0.001, 0.01, 0.02, 0.05, 0.10, 1.01],
                                labels=["<=1c", "1-2c", "2-5c", "5-10c", ">10c"])
    gap_dist = {f"{k[0]}|{k[1]}": {
        "n": int(len(v)), "mean_abs_gap_pp": float(v["gap_abs"].mean() * 100),
        "median_abs_gap_pp": float(v["gap_abs"].median() * 100),
        "frac_ge_2c": float((v["gap_abs"] >= 0.02).mean()),
        "frac_ge_5c": float((v["gap_abs"] >= 0.05).mean()),
    } for k, v in snap.groupby(["season", "sport"])}
    out = {
        "snapshots_total": int(len(snap)),
        "snapshot_gap_distribution_by_season_sport": gap_dist,
        "snapshot_gap_buckets": {str(k): int(v) for k, v in snap["gap_bucket"].value_counts().sort_index().items()},
        "snapshot_gap_abs_all": {"mean_pp": float(snap["gap_abs"].mean() * 100),
                                 "median_pp": float(snap["gap_abs"].median() * 100),
                                 "p90_pp": float(snap["gap_abs"].quantile(0.9) * 100)},
        "snapshots_events": int(snap["event_id"].nunique()),
        "snapshots_by_season_sport": {f"{k[0]}|{k[1]}": int(len(v)) for k, v in snap.groupby(["season", "sport"])},
        "move_events": move_summary(mv),
        "move_by_sport": by_sport,
        "move_by_season_sport": by_season,
        "move_by_liq": by_liq,
        "move_by_phase": by_phase,
        "move_by_week": by_week,
        "ccf_event_conditioned": ccf,
        "gap_episodes": gap_info,
        "var_granger_fevd": var_res,
    }
    return out, snap, mv, ge


# ------------------------------------------------------------------ fillable edge
def fillable_edge(snap, kser, meta):
    s = snap[(snap["market"] == "h2h")].copy()
    # gap at snapshot; Pinnacle used
    s["p_fair"] = s["prob_use"]
    s["gap_signed"] = s["p_fair"] - s["m0"]  # >0 => Kalshi underprices outcome (buy YES)
    s = s[s["gap_signed"].abs() >= 0.009].copy()
    # restrict to events with known result
    res_map = {(e, "h2h", o): kser[(e, "h2h", o)]["result"]
               for (e, m_, o) in kser if m_ == "h2h" and kser[(e, m_, o)]["result"] is not None}
    rows = []
    for lag_s in (30, 60, 120):
        for thr in (0.02, 0.03, 0.05):
            recs = []
            for r in s.itertuples(index=False):
                res = res_map.get((r.event_id, "h2h", r.outcome))
                if res is None or (isinstance(res, float) and np.isnan(res)):
                    continue
                side_dir = np.sign(r.gap_signed)
                if abs(r.gap_signed) < thr:
                    continue
                t_dec = int(r.snap_epoch) + lag_s
                ser = kser.get((r.event_id, "h2h", r.outcome))
                q = quote_at(ser, t_dec, max_age=120)
                if q is None:
                    continue
                tsq, kmid_d, kbid_d, kask_d = q
                # staleness still present at decision time?
                gap_dec = (r.p_fair - kmid_d) * side_dir
                if gap_dec < thr:
                    continue
                if side_dir > 0:
                    p_entry = kask_d
                    hit = 1 if res == 1 else 0
                    side_sign = 1
                else:
                    p_entry = 1.0 - kbid_d
                    hit = 1 if res == 0 else 0
                    side_sign = -1
                if not (0.01 < p_entry < 0.99):
                    continue
                fee = fee_ceil(p_entry)
                cost = p_entry + fee
                pnl = hit - cost
                # mark-to-market 5 min later
                q5 = quote_at(ser, t_dec + 300, max_age=180)
                mtm = (q5[1] - kmid_d) * side_sign if q5 else np.nan
                recs.append(dict(lag_s=lag_s, thr=thr, event_id=r.event_id, et_date=r.et_date, sport=r.sport,
                                 season=r.season, outcome=r.outcome, side=side_sign, p_entry=p_entry,
                                 fee=fee, cost=cost, hit=hit, pnl=pnl, mtm5=mtm,
                                 p_fair=r.p_fair, k_mid_dec=kmid_d, gap_dec=gap_dec * side_dir,
                                 is_move=bool(abs(r.dp) >= 0.02) if pd.notna(r.dp) else False))
            if not recs:
                continue
            d = pd.DataFrame(recs)
            # walk-forward split by et_date (chronological 60/40)
            dates = sorted(d["et_date"].dropna().unique())
            cut = dates[int(len(dates) * 0.6) - 1] if len(dates) >= 3 else dates[-1]
            tr = d[d["et_date"] <= cut]
            te = d[d["et_date"] > cut]
            def pack(x):
                if len(x) == 0:
                    return {"n": 0}
                return {
                    "n": int(len(x)), "events": int(x["event_id"].nunique()),
                    "dates": int(x["et_date"].nunique()),
                    "hit_rate": float(x["hit"].mean()),
                    "hit_ci": wilson(int(x["hit"].sum()), len(x)),
                    "mean_entry": float(x["p_entry"].mean()),
                    "roi_postfee": boot_roi(x["pnl"], x["cost"], x["event_id"]),
                    "roi_postfee_ci_date": boot_roi(x["pnl"], x["cost"], x["et_date"]),
                    "mtm5_mean_pp": float(x["mtm5"].mean() * 100) if x["mtm5"].notna().any() else None,
                }
            rows.append({"lag_s": lag_s, "threshold": thr, "all": pack(d),
                         "wf_train": pack(tr), "wf_test": pack(te),
                         "wf_cut_date": str(cut)})
    # baseline: all snapshots (no gap threshold) with same mechanics at 60s
    base = []
    for r in s.itertuples(index=False):
        res = res_map.get((r.event_id, "h2h", r.outcome))
        if res is None or (isinstance(res, float) and np.isnan(res)):
            continue
        side_dir = np.sign(r.gap_signed) if r.gap_signed != 0 else 1
        ser = kser.get((r.event_id, "h2h", r.outcome))
        q = quote_at(ser, int(r.snap_epoch) + 60, max_age=120)
        if q is None:
            continue
        tsq, kmid_d, kbid_d, kask_d = q
        if side_dir > 0:
            p_entry, hit = kask_d, (1 if res == 1 else 0)
        else:
            p_entry, hit = 1.0 - kbid_d, (1 if res == 0 else 0)
        if not (0.01 < p_entry < 0.99):
            continue
        fee = fee_ceil(p_entry)
        base.append((hit - p_entry - fee, p_entry + fee, r.event_id, r.et_date))
    if base:
        bd = pd.DataFrame(base, columns=["pnl", "cost", "event_id", "et_date"])
        baseline = {"n": int(len(bd)), "roi_all": boot_roi(bd["pnl"], bd["cost"], bd["event_id"]),
                    "hit_rate": float((bd["pnl"] + bd["cost"]).mean())}
    else:
        baseline = {"n": 0}
    return {"cells": rows, "baseline_any_gap_60s": baseline}


# ------------------------------------------------------------------ Polymarket
def polymarket_analysis(du, meta, kser):
    pm = du.execute(f"SELECT * FROM read_parquet('{HERE}/pm_trades.parquet')").fetchdf()
    pm["ts"] = pm["ts"].astype("int64")
    pm = pm.sort_values(["event_id", "outcome", "ts"])
    events = pm["event_id"].unique()
    log(f"pm events={len(events)} trades={len(pm)}")
    minute_rows = []
    ev_meta = meta.set_index("event_id")
    for ev in events:
        if ev not in ev_meta.index:
            continue
        mr = ev_meta.loc[ev]
        comm = int(mr["commence_epoch"])
        cap = CAP_MIN.get(mr["league"], 170)
        t_end = comm + cap * 60 + 120
        parts = pm[pm["event_id"] == ev]
        outs = parts["outcome"].unique()
        for oc in outs:
            ser = kser.get((ev, "h2h", oc))
            if ser is None:
                continue
            tr = parts[parts["outcome"] == oc]
            tts = tr["ts"].to_numpy(dtype=np.int64)
            tpx = tr["price"].to_numpy(dtype=float)
            # minute grid aligned to commence minute + 1..cap
            m0 = (comm // 60) * 60
            grid = np.arange(m0 + 60, t_end // 60 * 60 + 1, 60, dtype=np.int64)
            k_ts = ser["ts"]; k_mid = ser["mid"]
            ki = np.searchsorted(k_ts, grid, side="right") - 1
            k_age = np.where(ki >= 0, grid - k_ts[np.clip(ki, 0, len(k_ts) - 1)], 9999)
            k_val = np.where((ki >= 0) & (k_age <= 180), k_mid[np.clip(ki, 0, len(k_ts) - 1)], np.nan)
            pi = np.searchsorted(tts, grid, side="right") - 1
            p_age = np.where(pi >= 0, grid - tts[np.clip(pi, 0, len(tts) - 1)], 9999)
            p_val = np.where((pi >= 0) & (p_age <= 300), tpx[np.clip(pi, 0, len(tts) - 1)], np.nan)
            # 1-min vwap of trades in (grid-60, grid]
            lo = np.searchsorted(tts, grid - 60, side="right")
            hi = np.searchsorted(tts, grid, side="right")
            p_vwap = np.full(len(grid), np.nan)
            for i in range(len(grid)):
                if hi[i] > lo[i]:
                    p_vwap[i] = tpx[lo[i]:hi[i]].mean()
            for i in range(len(grid)):
                minute_rows.append((ev, mr["league"], mr["season"], mr["et_date"], oc, int(grid[i]),
                                    k_val[i], p_val[i], p_vwap[i], int(hi[i] > lo[i])))
    md = pd.DataFrame(minute_rows, columns=["event_id", "sport", "season", "et_date", "outcome", "t",
                                            "k_mid", "pm_last", "pm_vwap", "has_trade"])
    md = md.sort_values(["event_id", "outcome", "t"]).reset_index(drop=True)
    md["dk"] = md.groupby(["event_id", "outcome"])["k_mid"].diff()
    md["dpm"] = md.groupby(["event_id", "outcome"])["pm_last"].diff()
    both = md.dropna(subset=["k_mid", "pm_last"]).copy()
    both["gap"] = both["k_mid"] - both["pm_last"]
    both["agap"] = both["gap"].abs()

    def within_summary(df):
        if len(df) == 0:
            return {"n_minutes": 0}
        return {
            "n_minutes": int(len(df)), "events": int(df["event_id"].nunique()),
            "frac_within_1c": float((df["agap"] <= 0.011).mean()),
            "frac_within_2c": float((df["agap"] <= 0.021).mean()),
            "frac_within_3c": float((df["agap"] <= 0.031).mean()),
            "mean_abs_gap_pp": float(df["agap"].mean() * 100),
            "median_abs_gap_pp": float(df["agap"].median() * 100),
            "p90_abs_gap_pp": float(df["agap"].quantile(0.9) * 100),
        }
    within = {"all": within_summary(both),
              "by_sport": {k: within_summary(v) for k, v in both.groupby("sport")},
              "by_week": {str(k): within_summary(v) for k, v in both.groupby(pd.to_datetime(both["et_date"]).dt.strftime("%G-W%V"))}}
    # also compare with PM vwap gap
    b2 = md.dropna(subset=["k_mid", "pm_vwap"]).copy()
    b2["agap"] = (b2["k_mid"] - b2["pm_vwap"]).abs()
    within["by_vwap"] = within_summary(b2)

    # CCF lags -5..+5 on 1-min changes
    md["dk"] = md.groupby(["event_id", "outcome"])["k_mid"].diff()
    md["dpm"] = md.groupby(["event_id", "outcome"])["pm_last"].diff()
    ccf = {}
    for lag in range(-5, 6):
        x = md.groupby(["event_id", "outcome"])["dpm"].shift(lag)
        df = pd.DataFrame({"dk": md["dk"], "dpm_l": x, "sport": md["sport"]}).dropna()
        if len(df) > 5 and df["dk"].std() > 0 and df["dpm_l"].std() > 0:
            ccf[str(lag)] = {"n": int(len(df)), "corr": float(df["dk"].corr(df["dpm_l"])),
                             "corr_kalshi_lag": float(df["dk"].shift(0).corr(df["dpm_l"]))}
    # careful lag sign: corr(dk_t, dpm_{t-lag}) >0 at lag>0 => PM leads Kalshi by lag minutes
    ccf_by_sport = {}
    for sp, gsp in md.groupby("sport"):
        d = {}
        for lag in range(-5, 6):
            x = gsp.groupby(["event_id", "outcome"])["dpm"].shift(lag)
            dd = pd.DataFrame({"dk": gsp["dk"], "dpm_l": x}).dropna()
            if len(dd) > 5 and dd["dk"].std() > 0 and dd["dpm_l"].std() > 0:
                d[str(lag)] = {"n": int(len(dd)), "corr": float(dd["dk"].corr(dd["dpm_l"]))}
        ccf_by_sport[sp] = d

    # gap episodes >=2c in minute series
    eps = []
    for (ev, oc), g in both.groupby(["event_id", "outcome"], sort=False):
        g = g.sort_values("t").reset_index(drop=True)
        sign = np.sign(g["gap"].to_numpy())
        big = (g["agap"].to_numpy() >= 0.02) & (sign != 0)
        i = 0
        n = len(g)
        while i < n:
            if not big[i]:
                i += 1
                continue
            sgn = sign[i]
            j = i
            while j + 1 < n and big[j + 1] and sign[j + 1] == sgn:
                j += 1
            seg = g.iloc[i:j + 1]
            # episode duration to |gap|<=1c after j
            after = g.iloc[j + 1:]
            conv = after[after["agap"] <= 0.011]
            if len(conv):
                dur_s = int(conv.iloc[0]["t"] - seg.iloc[0]["t"]); cens = False
            else:
                dur_s = int(seg.iloc[-1]["t"] - seg.iloc[0]["t"]); cens = True
            # mover classification within +-3 min around episode start
            t_start = int(seg.iloc[0]["t"])
            win0, win1 = t_start - 180, t_start + 180
            # Kalshi move times (|dk|>=2c) in window from minute series
            wg = g[(g["t"] >= win0 - 60) & (g["t"] <= win1)]
            k_moves = wg[(wg["dk"].abs() >= 0.02)]
            # PM trade price changes >=2c
            trp = pm[(pm["event_id"] == ev) & (pm["outcome"] == oc)]
            tts = trp["ts"].to_numpy(dtype=np.int64); tpx = trp["price"].to_numpy(dtype=float)
            pm_moves = []
            for k in range(1, len(tts)):
                if win0 <= tts[k] <= win1 and abs(tpx[k] - tpx[k - 1]) >= 0.02:
                    pm_moves.append((int(tts[k]), tpx[k] - tpx[k - 1]))
            tk = int(k_moves.iloc[0]["t"]) if len(k_moves) else None
            tp = pm_moves[0][0] if pm_moves else None
            if tk is not None and tp is not None:
                if tk <= tp - 30:
                    who = "kalshi_led"
                elif tp <= tk - 30:
                    who = "pm_led"
                else:
                    who = "simultaneous"
                lead_s = abs(tp - tk)
            elif tk is not None:
                who = "kalshi_only_move"; lead_s = None
            elif tp is not None:
                who = "pm_only_move"; lead_s = None
            else:
                who = "no_move_detected"; lead_s = None
            # direction agreement: did the venue moves go in gap direction?
            eps.append(dict(event_id=ev, sport=g["sport"].iloc[0], outcome=oc, et_date=g["et_date"].iloc[0],
                            t_start=t_start, gap0=float(seg.iloc[0]["gap"]), sgn=int(sgn),
                            dur_s=dur_s, censored=cens, who=who, lead_s=lead_s,
                            n_min=int(j - i + 1), max_gap_pp=float(seg["agap"].max() * 100)))
            i = j + 1
    ep = pd.DataFrame(eps)

    def ep_summary(df):
        if len(df) == 0:
            return {"n": 0}
        d = {
            "n": int(len(df)), "events": int(df["event_id"].nunique()),
            "mean_gap0_pp": float(df["gap0"].abs().mean() * 100),
            "median_max_gap_pp": float(df["max_gap_pp"].median()),
            "median_dur_s": float(df["dur_s"].median()),
            "share_censored": float(df["censored"].mean()),
            "who_counts": df["who"].value_counts().to_dict(),
            "share_kalshi_led": float((df["who"] == "kalshi_led").mean()),
            "share_pm_led": float((df["who"] == "pm_led").mean()),
            "share_simultaneous": float((df["who"] == "simultaneous").mean()),
            "share_no_move": float(df["who"].isin(["no_move_detected", "kalshi_only_move", "pm_only_move"]).mean()),
            "lead_s_median_when_both": float(df["lead_s"].dropna().median()) if df["lead_s"].notna().any() else None,
            "lead_s_mean_when_both": float(df["lead_s"].dropna().mean()) if df["lead_s"].notna().any() else None,
        }
        return d
    ep_out = {"all": ep_summary(ep),
              "by_sport": {k: ep_summary(v) for k, v in ep.groupby("sport")},
              "by_week": {str(k): ep_summary(v) for k, v in ep.groupby(pd.to_datetime(ep["et_date"]).dt.strftime("%G-W%V"))} if len(ep) else {}}

    # VAR(1), Granger, Hasbrouck IS on pooled minute changes
    var_res = {}
    g = md.dropna(subset=["k_mid", "pm_last"]).sort_values(["event_id", "outcome", "t"]).copy()
    g["dk"] = g.groupby(["event_id", "outcome"])["k_mid"].diff()
    g["dp"] = g.groupby(["event_id", "outcome"])["pm_last"].diff()
    g["dk_l1"] = g.groupby(["event_id", "outcome"])["dk"].shift(1)
    g["dp_l1"] = g.groupby(["event_id", "outcome"])["dp"].shift(1)
    v = g.dropna(subset=["dk", "dp", "dk_l1", "dp_l1"])
    if len(v) > 50:
        # cluster-robust Granger regressions
        def granger(ycol, xcols):
            Y = v[ycol].to_numpy()
            X = np.column_stack([np.ones(len(v))] + [v[c].to_numpy() for c in xcols])
            coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
            resid = Y - X @ coef
            codes, uniq = pd.factorize(v["event_id"])
            XtX_inv = np.linalg.pinv(X.T @ X)
            meat = np.zeros((X.shape[1], X.shape[1]))
            for c in range(len(uniq)):
                m = codes == c
                s = X[m].T @ resid[m]
                meat += np.outer(s, s)
            V = XtX_inv @ meat @ XtX_inv
            se = np.sqrt(np.diag(V) + 1e-18)
            return coef, (coef / se)
        c_k, t_k = granger("dk", ["dk_l1", "dp_l1"])
        c_p, t_p = granger("dp", ["dk_l1", "dp_l1"])
        # bivariate VAR(1) FEVD
        Y2 = v[["dk", "dp"]].to_numpy()
        X2 = np.column_stack([np.ones(len(v)), v[["dk_l1", "dp_l1"]].to_numpy()])
        Bc, *_ = np.linalg.lstsq(X2, Y2, rcond=None)
        A = Bc[1:].T
        E = Y2 - X2 @ Bc
        Sig = np.cov(E.T)
        L = np.linalg.cholesky(Sig + 1e-14 * np.eye(2))
        Phi = [np.eye(2)]
        for h in range(1, 6):
            Phi.append(A @ Phi[-1])
        fe = np.zeros((2, 2))
        for j in range(2):
            acc = np.zeros(2)
            for h in range(5):
                acc += (Phi[h] @ L[:, j]) ** 2
            fe[:, j] = acc
        tot = fe.sum(1)
        # Hasbrouck IS via VECM on levels logit(k), logit(pm)
        is_res = {"note": "unavailable"}
        try:
            y = g[["k_mid", "pm_last"]].to_numpy(float)
            y = np.clip(y, 0.01, 0.99)
            ly = logit(y)
            gg = pd.DataFrame(ly, columns=["y1", "y2"])
            gg["event_id"] = g["event_id"].to_numpy(); gg["oc"] = g["outcome"].to_numpy()
            gg["dy1"] = gg.groupby(["event_id", "oc"])["y1"].diff()
            gg["dy2"] = gg.groupby(["event_id", "oc"])["y2"].diff()
            gg["z_l1"] = gg.groupby(["event_id", "oc"])["y1"].shift(1) - gg.groupby(["event_id", "oc"])["y2"].shift(1)
            gg["dy1_l1"] = gg.groupby(["event_id", "oc"])["dy1"].shift(1)
            gg["dy2_l1"] = gg.groupby(["event_id", "oc"])["dy2"].shift(1)
            vv = gg.dropna()
            if len(vv) > 100:
                Xv = np.column_stack([vv["z_l1"], vv["dy1_l1"], vv["dy2_l1"]])
                Yv = vv[["dy1", "dy2"]].to_numpy()
                Bv, *_ = np.linalg.lstsq(Xv, Yv, rcond=None)
                alpha = Bv[0]  # adjustment to z
                Ev = Yv - Xv @ Bv
                Om = np.cov(Ev.T)
                if alpha[0] < 0 and alpha[1] > 0:  # stable
                    # beta = (1,-1); beta_perp = (1,1); psi = alpha_perp/(alpha_perp' beta_perp)
                    # alpha_perp = (alpha2, -alpha1)
                    ap = np.array([alpha[1], -alpha[0]])
                    beta_perp = np.array([1.0, 1.0])
                    psi = ap / float(ap @ beta_perp)
                    denom = float(psi @ Om @ psi)
                    if denom > 0:
                        s1, s2 = math.sqrt(Om[0, 0]), math.sqrt(Om[1, 1])
                        rho = Om[0, 1] / (s1 * s2)
                        F = np.array([[s1, 0.0], [rho * s2, math.sqrt(max(1e-12, 1 - rho * rho)) * s2]])
                        Fp = np.array([[math.sqrt(max(1e-12, 1 - rho * rho)) * s1, 0.0], [rho * s1, s2]])
                        is1_up = float(((psi @ F)[0]) ** 2 / denom)
                        is1_lo = float(((psi @ Fp)[0]) ** 2 / denom)
                        is_res = {"kalshi_share_lower": min(is1_lo, is1_up), "kalshi_share_upper": max(is1_lo, is1_up),
                                  "pm_share_lower": 1 - max(is1_lo, is1_up), "pm_share_upper": 1 - min(is1_lo, is1_up),
                                  "alpha_kalshi": float(alpha[0]), "alpha_pm": float(alpha[1]), "n": int(len(vv))}
        except Exception as e:
            is_res = {"note": f"vecm_failed: {type(e).__name__}"}
        var_res = {
            "n_rows": int(len(v)), "events": int(v["event_id"].nunique()),
            "granger_dk_on_dp_l1": {"coef": float(c_k[2]), "t": float(t_k[2])},
            "granger_dk_on_dk_l1": {"coef": float(c_k[1]), "t": float(t_k[1])},
            "granger_dp_on_dk_l1": {"coef": float(c_p[1]), "t": float(t_p[1])},
            "granger_dp_on_dp_l1": {"coef": float(c_p[2]), "t": float(t_p[2])},
            "var1_A": A.tolist(),
            "fevd_h5_share_dk_from_dp": float(fe[0, 1] / tot[0]) if tot[0] > 0 else None,
            "fevd_h5_share_dp_from_dk": float(fe[1, 0] / tot[1]) if tot[1] > 0 else None,
            "hasbrouck_info_share": is_res,
        }
    out = {
        "coverage": {"events": int(pm["event_id"].nunique()), "trades": int(len(pm)),
                     "by_sport": {k: int(v) for k, v in pm.groupby("league")["event_id"].nunique().items()},
                     "minute_rows": int(len(md)), "minute_rows_both": int(len(both))},
        "within_1c": within,
        "gap_episodes": ep_out,
        "ccf": ccf,
        "ccf_by_sport": ccf_by_sport,
        "var_granger_fevd_is": var_res,
    }
    return out


# ------------------------------------------------------------------ game state
def game_state_analysis(du, meta, mv, ge):
    # map capture ESPN event ids -> odds event ids; build state event flags
    od = du.execute(f"""
        SELECT sport, event_id, commence_time, home_team, away_team
        FROM read_parquet('{ROOT}/data/odds_api_historical/events/sport=*/*.parquet')
    """).fetchdf()
    evset = set(meta["event_id"])
    od["et_date"] = pd.to_datetime(od["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    idx = collections.defaultdict(list)
    for r in od.itertuples(index=False):
        if r.event_id in evset:
            idx[(r.sport, r.et_date)].append(r)

    def norm(s):
        return re.sub(r"[^a-z0-9]", "", str(s).lower())
    def toks(s):
        return {t for t in re.findall(r"[a-z0-9]+", str(s).lower()) if len(t) >= 4}
    def tm(a, b):
        x, y = norm(a), norm(b)
        if x and y and (x == y or x.startswith(y) or y.startswith(x)):
            return True
        ta = re.findall(r"[a-z0-9]+", str(a).lower()); tb = re.findall(r"[a-z0-9]+", str(b).lower())
        c = toks(a) & toks(b)
        return bool(any(len(t) >= 5 for t in c) or len(c) >= 2 or (ta and tb and len(ta[-1]) >= 4 and ta[-1] == tb[-1]))

    cap_map = {}
    flags = collections.defaultdict(list)  # odds_event_id -> list of (ts, type)
    seen_rows = 0
    for f in sorted(glob.glob(f"{ROOT}/research/live_game/capture/2026-12-*.jsonl")):
        prev = {}
        lines = []
        for line in open(f):
            try:
                d = json.loads(line)
            except Exception:
                continue
            lines.append(d)
        # group by espn event then sort by fetched_at
        by_ev = collections.defaultdict(list)
        for d in lines:
            by_ev[d.get("event_id")].append(d)
        for ceid, rows in by_ev.items():
            if ceid in cap_map:
                oev = cap_map[ceid]
            else:
                d0 = rows[0]
                lg = d0.get("league")
                st = pd.Timestamp(d0.get("start_utc"))
                if st.tzinfo is None:
                    st = st.tz_localize("UTC")
                etd = st.tz_convert(ET).strftime("%Y-%m-%d")
                hit = None
                for delta in (0, -1, 1):
                    d2 = (pd.Timestamp(etd) + pd.Timedelta(days=delta)).strftime("%Y-%m-%d")
                    for r in idx.get((lg, d2), []):
                        if (tm(d0.get("home"), r.home_team) and tm(d0.get("away"), r.away_team)) or \
                           (tm(d0.get("home"), r.away_team) and tm(d0.get("away"), r.home_team)):
                            hit = r.event_id; break
                    if hit is not None:
                        break
                oev = hit
                cap_map[ceid] = oev
            if oev is None:
                continue
            rows = sorted(rows, key=lambda x: x.get("fetched_at", ""))
            last_score = None
            for d in rows:
                seen_rows += 1
                try:
                    ts = int(pd.Timestamp(d.get("fetched_at")).timestamp())
                except Exception:
                    continue
                hs, as_ = d.get("home_score"), d.get("away_score")
                if last_score is not None and hs is not None and as_ is not None:
                    if (hs, as_) != last_score:
                        flags[oev].append((ts, "score"))
                if hs is not None:
                    last_score = (hs, as_)
                txt = (str(d.get("last_play_text") or "") + " " + str(d.get("last_play_type") or "")).lower()
                if "timeout" in txt:
                    flags[oev].append((ts, "timeout"))
                if (d.get("n_injury_ejection_play_flags") or 0) > 0 or "injur" in txt:
                    flags[oev].append((ts, "injury"))
    # dedupe flag timestamps within 60s
    flags2 = {}
    for ev, lst in flags.items():
        lst = sorted(set(lst))
        out = []
        for t, ty in lst:
            if out and t - out[-1][0] <= 60 and out[-1][1] == ty:
                continue
            out.append((t, ty))
        flags2[ev] = out
    log(f"capture rows={seen_rows} matched events={sum(1 for v in cap_map.values() if v)} flag_events={len(flags2)}")

    def attach(df, label):
        if len(df) == 0:
            return {"n": 0}
        recs = []
        for r in df.itertuples(index=False):
            fl = flags2.get(r.event_id, [])
            t0 = int(r.snap_epoch)
            has = {ty: any(t0 - 300 <= t <= t0 for t, tt in fl if tt == ty) for ty in ("score", "timeout", "injury")}
            recs.append(has)
        if not recs:
            return {"n": 0}
        fdf = pd.DataFrame(recs, index=df.index)
        res = {}
        for ty in ("score", "timeout", "injury"):
            sub = df[fdf[ty]]
            nonsub = df[~fdf[ty]]
            def sm(x):
                if len(x) == 0:
                    return {"n": 0}
                d = {"n": int(len(x))}
                if "stale_at_obs" in x:
                    d["share_stale_at_obs"] = float(x["stale_at_obs"].mean())
                    d["share_followed"] = float((x["who_first"] == "sharp_led_kalshi_followed").mean())
                    d["median_conv_s"] = float(x["conv_s"].median()) if x["conv_s"].notna().any() else None
                    d["mean_abs_dp_pp"] = float(x["dp"].abs().mean() * 100)
                if "gap_abs" in x:
                    d["mean_gap_abs_pp"] = float(x["gap_abs"].mean() * 100)
                if "dur_s" in x:
                    d["median_dur_s"] = float(x["dur_s"].median()) if x["dur_s"].notna().any() else None
                    d["share_censored"] = float(x["censored"].mean())
                return d
            res[ty] = {"with_flag": sm(sub), "without_flag": sm(nonsub), "flag_share": float(fdf[ty].mean())}
        return res
    return {"capture_matched_events": int(sum(1 for v in cap_map.values() if v)),
            "capture_rows": seen_rows,
            "move_events": attach(mv, "mv"),
            "gap_snapshots": attach(ge, "ge")}


def compact(obj, depth=0):
    """Recursively make JSON-safe with rounding for floats."""
    if isinstance(obj, dict):
        return {str(k): compact(v, depth + 1) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [compact(x, depth + 1) for x in obj]
    if isinstance(obj, (np.floating, float)):
        if math.isnan(float(obj)) or math.isinf(float(obj)):
            return None
        return round(float(obj), 6)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    return obj


def main():
    du, meta, k = load_panels()
    log(f"kalshi rows={len(k)} meta={len(meta)}")
    kser = build_kalshi_series(k)
    log(f"kalshi series={len(kser)}")
    o, snap = prepare_odds(du, meta)
    log(f"odds snapshots={len(snap)} events={snap['event_id'].nunique()}")
    sharp_res, snap2, mv, ge = sharp_analysis(du, meta, kser, snap)
    log("sharp analysis done")
    fill = fillable_edge(snap2, kser, meta)
    log("fillable edge done")
    pm_res = polymarket_analysis(du, meta, kser)
    log("polymarket analysis done")
    state_res = game_state_analysis(du, meta, mv, ge)
    log("game state done")
    out = {
        "sharp_vs_kalshi": sharp_res,
        "fillable_edge": fill,
        "kalshi_vs_polymarket": pm_res,
        "game_state": state_res,
    }
    with open(f"{HERE}/metrics_part1.json", "w") as fh:
        json.dump(compact(out), fh, indent=1)
    log("wrote metrics_part1.json")
    print(json.dumps(compact({
        "sharp_move": sharp_res["move_events"],
        "gap_all": sharp_res["gap_episodes"]["all"],
        "sharp_var": sharp_res["var_granger_fevd"],
        "fill_baseline": fill["baseline_any_gap_60s"],
        "fill_best": [c for c in fill["cells"] if c["lag_s"] == 60 and c["threshold"] == 0.03][:1],
        "pm_coverage": pm_res["coverage"],
        "pm_within": pm_res["within_1c"]["all"],
        "pm_ep": pm_res["gap_episodes"]["all"],
        "pm_var": pm_res["var_granger_fevd_is"],
    }), indent=1)[:5000])


if __name__ == "__main__":
    main()
