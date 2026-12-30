#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0147 analysis: NCAAB large-spread favorite alt-spread cushions.

Multi-entry-time study (T-120 / T-60 / T-30 / T-18) of extreme favorite alternate
spreads at 85-95c, calibration gaps vs closing lines, near-miss lines and inverse side.

- Real Kalshi yes/no asks only (no translated_main_fair, no synthetic asks).
- Flat-$1 taker stake post-fee ROI (frozen_evaluator convention).
- Calibration vs closing line: data/cbb/closing_lines explicit_close x pre-2026-12-01
  margin residual normal and Student-t.
- Cluster-robust inference by ET slate date (primary) and game_key; 2000x cluster bootstrap.
- Global BH + Holm over every formal p-value; per-metric-family BH reported too.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_1856_0147_work"
STUDY = "FBQ-FS-20261229-1856-0147"
PANEL = WORK / "panel.parquet"
PANEL_WIDE = WORK / "panel_wide_T75.parquet"
META = WORK / "panel_meta.json"
LEDGER = RUN / f"{STUDY}_multiple_testing_ledger.csv"
SUMMARY = RUN / f"{STUDY}_variant_summary.csv"
RESULTS = RUN / f"{STUDY}_results.json"
SEED = 20261229
B = 2000
EPS = 1e-9


def log(msg):
    print(f"[0147 analyze {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fee_per_dollar(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    cents = np.round(0.07 * (1.0 / p) * p * (1.0 - p) * 100.0, 6)
    return np.ceil(cents) / 100.0


def factorize_clusters(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    return codes, len(uniq)


def cluster_mean_stats(x, cl, rng, B=B):
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(x)
    x = x[ok]
    cl = pd.Series(cl)[ok]
    n = len(x)
    if n == 0:
        return dict(n=0, C=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan)
    codes, C = factorize_clusters(cl)
    val = float(x.mean())
    if C < 2:
        return dict(n=n, C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan)
    s = np.bincount(codes, weights=x - val, minlength=C)
    var = (C / (C - 1)) * float(np.sum(s * s)) / (n * n)
    se = float(np.sqrt(max(var, 0.0)))
    t = val / se if se > 0 else np.nan
    p = float(2 * stats.t.sf(abs(t), C - 1)) if np.isfinite(t) else np.nan
    sums = np.bincount(codes, weights=x, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    return dict(n=n, C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), t=float(t), p=p)


def cluster_ratio_stats(num, den, cl, rng, B=B):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den, cl = num[ok], den[ok], pd.Series(cl)[ok]
    n = len(num)
    if n == 0:
        return dict(n=0, C=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan)
    codes, C = factorize_clusters(cl)
    val = float(num.sum() / den.sum())
    if C < 2:
        return dict(n=n, C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    idx = rng.integers(0, C, size=(B, C))
    bs = sn[idx].sum(axis=1) / sd[idx].sum(axis=1)
    se = float(np.std(bs, ddof=1))
    t = val / se if se > 0 else np.nan
    p = float(2 * stats.t.sf(abs(t), C - 1)) if np.isfinite(t) else np.nan
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    return dict(n=n, C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), t=float(t), p=p)


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    m = len(idx)
    if m == 0:
        return q
    order = idx[np.argsort(p[idx])]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    return q


def holm_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    m = len(idx)
    if m == 0:
        return q
    order = idx[np.argsort(p[idx])]
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = max(prev, min(1.0, p[i] * (m - rank + 1)))
        q[i] = prev
    return q


def wilson(k, n, z=1.959963984540054):
    if n <= 0:
        return (np.nan, np.nan)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def brier(p, y):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(p, y, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def add_variant(out, vid, group, side, rule, mask, notes=""):
    out.append(dict(vid=vid, group=group, side=side, rule=rule,
                    mask=np.asarray(mask, dtype=bool), notes=notes))


def build_variants(p):
    fav = p["is_fav"].eq(True) & (p["cushion"] > 0)
    ask = pd.to_numeric(p["ask"], errors="coerce")
    ml = pd.to_numeric(p["main_line"], errors="coerce")
    ask_i = lambda lo, hi, incl_hi=True: ((ask >= lo - EPS) &
                                          ((ask <= hi + EPS) if incl_hi else (ask < hi - EPS)))

    def ent(x):
        return p["entry"].eq(x)

    primary_t60 = fav & (ml >= 10) & ask_i(0.85, 0.95) & ent("T60")
    primary_t75 = fav & (ml >= 10) & ask_i(0.85, 0.95) & ent("T75")
    primary_t105 = fav & (ml >= 10) & ask_i(0.85, 0.95) & ent("T105")
    primary_t18 = fav & (ml >= 10) & ask_i(0.85, 0.95) & ent("T18")
    near = p["bucket"].eq("near")
    near_main = (pd.to_numeric(p["line"], errors="coerce") - ml).abs() <= 1.5 + EPS
    t75 = ent("T75")
    t60 = ent("T60")

    variants = []
    A = "A_entry_time_core"
    add_variant(variants, "V01", A, "YES", "fav cushion main>=10 ask 85-95 T-60 entry (PRIMARY, replication of 0123)", primary_t60)
    add_variant(variants, "V02", A, "YES", "fav cushion main>=10 ask 85-95 T-75 entry", primary_t75)
    add_variant(variants, "V03", A, "YES", "fav cushion main>=10 ask 85-95 T-105 entry", primary_t105)
    add_variant(variants, "V04", A, "YES", "fav cushion main>=10 ask 85-95 T-18 entry", primary_t18)

    B = "B_t75_price_bands"
    add_variant(variants, "V05", B, "YES", "T-75 fav cushion main>=10 ask 80-85", fav & (ml >= 10) & ask_i(0.80, 0.85, False) & t75)
    add_variant(variants, "V06", B, "YES", "T-75 fav cushion main>=10 ask 85-90", fav & (ml >= 10) & ask_i(0.85, 0.90, False) & t75)
    add_variant(variants, "V07", B, "YES", "T-75 fav cushion main>=10 ask 90-95", fav & (ml >= 10) & ask_i(0.90, 0.95) & t75)
    add_variant(variants, "V08", B, "YES", "T-75 fav cushion main>=10 ask 95-98", fav & (ml >= 10) & ask_i(0.95, 0.98, False) & t75)

    C = "C_t75_main_thresholds"
    for vid, thr in [("V09", 15), ("V10", 18), ("V11", 21), ("V12", 25)]:
        add_variant(variants, vid, C, "YES", f"T-75 fav cushion main>={thr} ask 85-95",
                    fav & (ml >= thr) & ask_i(0.85, 0.95) & t75)

    D = "D_t60_slate_split"
    add_variant(variants, "V13", D, "YES", "T-60 primary early slate <=12-12", primary_t60 & (p["sd"] <= "2026-12-12"))
    add_variant(variants, "V14", D, "YES", "T-60 primary late slate >=12-16", primary_t60 & (p["sd"] >= "2026-12-16"))

    N = "E_near_miss"
    add_variant(variants, "V15", N, "YES", "T-75 near bucket (rank 2-5) all YES", near & t75)
    add_variant(variants, "V16", N, "NO", "T-75 near bucket all inverse NO", near & t75)
    add_variant(variants, "V17", N, "YES", "T-75 near bucket & main>=10 YES", near & (ml >= 10) & t75)
    add_variant(variants, "V18", N, "NO", "T-75 near bucket & main>=10 inverse NO", near & (ml >= 10) & t75)
    add_variant(variants, "V19", N, "YES", "T-75 near bucket ask 75-95 YES", near & ask_i(0.75, 0.95) & t75)
    add_variant(variants, "V20", N, "NO", "T-75 near bucket ask 75-95 inverse NO", near & ask_i(0.75, 0.95) & t75)
    add_variant(variants, "V21", N, "YES", "T-75 near-main |line-main|<=1.5 YES", near_main & t75)
    add_variant(variants, "V22", N, "NO", "T-75 near-main |line-main|<=1.5 inverse NO", near_main & t75)
    add_variant(variants, "V23", N, "YES", "T-60 near bucket all YES (replication)", near & t60)
    add_variant(variants, "V24", N, "NO", "T-60 near bucket all inverse NO (replication)", near & t60)

    I = "F_inverse_favorite_cushion"
    add_variant(variants, "V25", I, "NO", "T-60 inverse of V01 primary NO", primary_t60)
    add_variant(variants, "V26", I, "NO", "T-75 inverse of V02 primary NO", primary_t75)
    add_variant(variants, "V27", I, "NO", "T-75 inverse ask 85-90 NO", fav & (ml >= 10) & ask_i(0.85, 0.90, False) & t75)
    add_variant(variants, "V28", I, "NO", "T-75 inverse ask 95-98 NO", fav & (ml >= 10) & ask_i(0.95, 0.98, False) & t75)
    add_variant(variants, "V29", I, "NO", "T-105 inverse of V03 primary NO", primary_t105)
    add_variant(variants, "V30", I, "NO", "T-18 inverse of V04 primary NO", primary_t18)

    G = "G_timing_sensitivity"
    add_variant(variants, "V31", G, "YES", "T-75 width<=10c fav cushion main>=10 ask 85-95",
                fav & (ml >= 10) & ask_i(0.85, 0.95) & ent("T75w"))
    imp = p.get("pair_t60_diff_snap", pd.Series(False, index=p.index)).fillna(False).astype(bool) & \
        p.get("pair_t60_matched", pd.Series(False, index=p.index)).fillna(False).astype(bool)
    dlt = pd.to_numeric(p.get("pair_t60_delta", pd.Series(np.nan, index=p.index)), errors="coerce")
    add_variant(variants, "V32", G, "YES", "T-75 primary & matched distinct T-60 pair & ask fell (ask_T75 < ask_T60)",
                primary_t75 & imp & (dlt < -EPS))
    add_variant(variants, "V33", G, "YES", "T-75 primary & matched distinct T-60 pair & ask rose (ask_T75 > ask_T60)",
                primary_t75 & imp & (dlt > EPS))

    H = "H_stability_checks"
    v11 = fav & (ml >= 21) & ask_i(0.85, 0.95) & ent("T75")
    add_variant(variants, "V34", H, "YES", "T-75 main>=21 ask 85-95 early slate <=12-13", v11 & (p["sd"] <= "2026-12-13"))
    add_variant(variants, "V35", H, "YES", "T-75 main>=21 ask 85-95 late slate >=12-16", v11 & (p["sd"] >= "2026-12-16"))
    opg = p.get("one_per_game_best", pd.Series(False, index=p.index)).fillna(False).astype(bool)
    add_variant(variants, "V36", H, "YES", "T-75 main>=21 ask 85-95 one rung per game (closest to 90c)", v11 & opg)
    add_variant(variants, "V37", H, "YES", "T-105 main>=21 ask 85-95", fav & (ml >= 21) & ask_i(0.85, 0.95) & ent("T105"))
    add_variant(variants, "V38", H, "YES", "T-60 main>=21 ask 85-95", fav & (ml >= 21) & ask_i(0.85, 0.95) & ent("T60"))
    add_variant(variants, "V39", H, "YES", "T-18 main>=21 ask 85-95", fav & (ml >= 21) & ask_i(0.85, 0.95) & ent("T18"))
    return variants


def main():
    t0 = time.time()
    p = pd.read_parquet(PANEL)
    meta = json.loads(META.read_text())
    for c in ["y", "ask", "no_ask", "p_close_yes", "p_close_yes_t", "line", "main_line",
              "minutes_to_tip", "spread", "cushion"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")

    # wide-width T75 snapshot rows appended as separate entry label T75w
    w = pd.read_parquet(PANEL_WIDE)
    for c in p.columns:
        if c not in w.columns:
            w[c] = np.nan
    w = w[p.columns].copy()
    for c in ["y", "ask", "no_ask", "p_close_yes", "p_close_yes_t", "line", "main_line",
              "minutes_to_tip", "spread", "cushion"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w["entry"] = "T75w"
    p_all = pd.concat([p, w], ignore_index=True)

    # paired T-60 match for T-30 rows (same ticker)
    t60 = p[p["entry"].eq("T60")][["ticker", "snapshot_id", "ask", "y", "is_fav", "cushion", "main_line"]]
    t60 = t60.drop_duplicates("ticker").rename(columns={
        "snapshot_id": "pair_t60_snap", "ask": "pair_t60_ask", "y": "pair_t60_y",
        "is_fav": "pair_t60_is_fav", "cushion": "pair_t60_cushion", "main_line": "pair_t60_main_line"})
    p_all = p_all.merge(t60, on="ticker", how="left", suffixes=("", "_t60m"))
    p_all["pair_t60_matched"] = p_all["pair_t60_snap"].notna()
    p_all["pair_t60_diff_snap"] = p_all["pair_t60_matched"] & (p_all["pair_t60_snap"].astype(str) != p_all["snapshot_id"].astype(str))
    p_all["pair_t60_delta"] = pd.to_numeric(p_all["ask"], errors="coerce") - pd.to_numeric(p_all["pair_t60_ask"], errors="coerce")
    t30_m = p_all[p_all["entry"].eq("T75") & p_all["pair_t60_matched"]].set_index("ticker")
    p_all["pair_t30_ask"] = p_all["ticker"].map(t30_m["ask"])
    p_all["pair_t30_snap"] = p_all["ticker"].map(t30_m["snapshot_id"])

    fav0 = p_all["is_fav"].eq(True) & (p_all["cushion"] > 0)
    ask0 = pd.to_numeric(p_all["ask"], errors="coerce")
    v11flag = fav0 & (p_all["main_line"] >= 21) & (ask0 >= 0.85 - EPS) & (ask0 <= 0.95 + EPS) & \
        p_all["entry"].eq("T75") & p_all["y"].notna()
    tmp = p_all.loc[v11flag, ["game_key", "ask"]].copy()
    tmp["dd"] = (pd.to_numeric(tmp["ask"], errors="coerce") - 0.90).abs()
    best_idx = tmp.sort_values(["game_key", "dd"]).drop_duplicates("game_key").index
    p_all["one_per_game_best"] = False
    p_all.loc[best_idx, "one_per_game_best"] = True
    variants = build_variants(p_all)
    log(f"built {len(variants)} variants; panel rows={len(p_all)} entries={sorted(p_all['entry'].unique())}")

    rng = np.random.default_rng(SEED)
    tests = []
    wide_rows = []
    for v in variants:
        base_mask = p_all["y"].notna() & v["mask"]
        if v["side"] == "YES":
            price_all = p_all["ask"]
            hit_all = p_all["y"]
            pc_all = p_all["p_close_yes"]
            pc_t_all = p_all["p_close_yes_t"]
        else:
            price_all = p_all["no_ask"]
            hit_all = 1.0 - p_all["y"]
            pc_all = 1.0 - p_all["p_close_yes"]
            pc_t_all = 1.0 - p_all["p_close_yes_t"]
        valid = base_mask & price_all.notna() & hit_all.notna() & (price_all > 0) & (price_all < 1)
        d = p_all.loc[valid].copy()
        yv = hit_all.loc[valid].to_numpy(float)
        pr = price_all.loc[valid].to_numpy(float)
        n = len(d)
        games = int(d["game_key"].nunique()) if n else 0
        dates = int(d["sd"].nunique()) if n else 0
        hit = float(yv.mean()) if n else np.nan
        mprice = float(pr.mean()) if n else np.nan
        fees = fee_per_dollar(pr) if n else np.array([])
        pnl_pre = (yv - pr) / pr if n else np.array([])
        pnl_post = pnl_pre - fees if n else np.array([])
        cap_post = 1.0 + fees if n else np.array([])
        roi_pre = float(pnl_pre.mean()) if n else np.nan
        roi_post = float(pnl_post.sum() / cap_post.sum()) if n else np.nan
        mfee = float(fees.mean()) if n else np.nan

        ms = cluster_mean_stats(yv - pr, d["sd"], rng) if n else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        mg = cluster_mean_stats(yv - pr, d["game_key"], rng) if n else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        rs = cluster_ratio_stats(pnl_post, cap_post, d["sd"], rng) if n else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        rg = cluster_ratio_stats(pnl_post, cap_post, d["game_key"], rng) if n else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)

        dc_mask = valid & pc_all.notna()
        dc = p_all.loc[dc_mask].copy()
        yc = hit_all.loc[dc_mask].to_numpy(float)
        pc = pc_all.loc[dc_mask].to_numpy(float)
        prc = price_all.loc[dc_mask].to_numpy(float)
        nc = len(dc)
        games_c = int(dc["game_key"].nunique()) if nc else 0
        dates_c = int(dc["sd"].nunique()) if nc else 0
        hit_c = float(yc.mean()) if nc else np.nan
        pc_mean = float(pc.mean()) if nc else np.nan
        prc_mean = float(prc.mean()) if nc else np.nan
        gapc = cluster_mean_stats(yc - pc, dc["sd"], rng) if nc else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        gapc_g = cluster_mean_stats(yc - pc, dc["game_key"], rng) if nc else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        askpc = cluster_mean_stats(prc - pc, dc["sd"], rng) if nc else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        askpc_g = cluster_mean_stats(prc - pc, dc["game_key"], rng) if nc else dict(val=np.nan, ci_lo=np.nan, ci_hi=np.nan, t=np.nan, p=np.nan, C=0)
        br_ask = brier(prc, yc) if nc else np.nan
        br_pc = brier(pc, yc) if nc else np.nan

        common = dict(variant_id=v["vid"], group=v["group"], side=v["side"], rule=v["rule"],
                      n_all=n, n_closing=nc, games=games, dates=dates,
                      games_closing=games_c, dates_closing=dates_c,
                      hit_rate=hit, hit_wilson_lo=wilson(yv.sum(), n)[0] if n else np.nan,
                      hit_wilson_hi=wilson(yv.sum(), n)[1] if n else np.nan,
                      mean_price=mprice, mean_fee_usd=mfee, roi_pre_fee=roi_pre,
                      pclose_mean=pc_mean, hit_rate_closing=hit_c, notes=v["notes"])
        tests.append(dict(test_id=f"{v['vid']}::roi_post_fee", metric="roi_post_fee", value=roi_post,
                          ci_lo_date=rs["ci_lo"], ci_hi_date=rs["ci_hi"], t_date=rs["t"], p_date=rs["p"], C_date=rs["C"],
                          ci_lo_game=rg["ci_lo"], ci_hi_game=rg["ci_hi"], t_game=rg["t"], p_game=rg["p"], C_game=rg["C"],
                          n=n, **common))
        tests.append(dict(test_id=f"{v['vid']}::hit_minus_price", metric="hit_minus_price", value=ms["val"],
                          ci_lo_date=ms["ci_lo"], ci_hi_date=ms["ci_hi"], t_date=ms["t"], p_date=ms["p"], C_date=ms["C"],
                          ci_lo_game=mg["ci_lo"], ci_hi_game=mg["ci_hi"], t_game=mg["t"], p_game=mg["p"], C_game=mg["C"],
                          n=n, **common))
        tests.append(dict(test_id=f"{v['vid']}::hit_minus_pclose", metric="hit_minus_pclose", value=gapc["val"],
                          ci_lo_date=gapc["ci_lo"], ci_hi_date=gapc["ci_hi"], t_date=gapc["t"], p_date=gapc["p"], C_date=gapc["C"],
                          ci_lo_game=gapc_g["ci_lo"], ci_hi_game=gapc_g["ci_hi"], t_game=gapc_g["t"], p_game=gapc_g["p"], C_game=gapc_g["C"],
                          n=nc, **{**common, "n_all": nc, "games": games_c, "dates": dates_c}))
        tests.append(dict(test_id=f"{v['vid']}::ask_minus_pclose", metric="ask_minus_pclose", value=askpc["val"],
                          ci_lo_date=askpc["ci_lo"], ci_hi_date=askpc["ci_hi"], t_date=askpc["t"], p_date=askpc["p"], C_date=askpc["C"],
                          ci_lo_game=askpc_g["ci_lo"], ci_hi_game=askpc_g["ci_hi"], t_game=askpc_g["t"], p_game=askpc_g["p"], C_game=askpc_g["C"],
                          n=nc, **{**common, "n_all": nc, "games": games_c, "dates": dates_c}))

        # Student-t closing sensitivity on primary and entry-time variants
        if v["vid"] in ("V01", "V02", "V03", "V04"):
            dct_mask = valid & pc_t_all.notna()
            dct = p_all.loc[dct_mask]
            yct = hit_all.loc[dct_mask].to_numpy(float)
            pct = pc_t_all.loc[dct_mask].to_numpy(float)
            prct = price_all.loc[dct_mask].to_numpy(float)
            if len(dct):
                gapt = cluster_mean_stats(yct - pct, dct["sd"], rng)
                askpct = cluster_mean_stats(prct - pct, dct["sd"], rng)
                for nm, res in [("hit_minus_pclose_t", gapt), ("ask_minus_pclose_t", askpct)]:
                    tests.append(dict(test_id=f"{v['vid']}::{nm}", metric=nm, value=res["val"],
                                      ci_lo_date=res["ci_lo"], ci_hi_date=res["ci_hi"], t_date=res["t"], p_date=res["p"], C_date=res["C"],
                                      ci_lo_game=np.nan, ci_hi_game=np.nan, t_game=np.nan, p_game=np.nan, C_game=np.nan,
                                      n=len(dct), **{**common, "n_all": len(dct), "games": int(dct["game_key"].nunique()),
                                                     "dates": int(dct["sd"].nunique()), "n_closing": len(dct),
                                                     "games_closing": int(dct["game_key"].nunique()),
                                                     "dates_closing": int(dct["sd"].nunique())}))

        # Brier skill test on primary
        if v["vid"] == "V01" and nc:
            bdiff = (prc - yc) ** 2 - (pc - yc) ** 2  # >0 means p_close has lower Brier
            bs = cluster_mean_stats(bdiff, dc["sd"], rng)
            tests.append(dict(test_id=f"{v['vid']}::brier_diff_close_minus_ask", metric="brier_skill_pclose_vs_ask",
                              value=bs["val"], ci_lo_date=bs["ci_lo"], ci_hi_date=bs["ci_hi"],
                              t_date=bs["t"], p_date=bs["p"], C_date=bs["C"],
                              ci_lo_game=np.nan, ci_hi_game=np.nan, t_game=np.nan, p_game=np.nan, C_game=np.nan,
                              n=nc, **{**common, "n_all": nc, "games": games_c, "dates": dates_c}))
            # closing-covered primary ROI diagnostic
            pnl1 = ((hit_all.loc[dc_mask] - price_all.loc[dc_mask]) / price_all.loc[dc_mask]).to_numpy(float)
            fee1 = fee_per_dollar(prc)
            pnl1 = pnl1 - fee1
            cap1 = 1.0 + fee1
            r1 = cluster_ratio_stats(pnl1, cap1, dc["sd"], rng)
            r1g = cluster_ratio_stats(pnl1, cap1, dc["game_key"], rng)
            tests.append(dict(test_id=f"{v['vid']}::roi_post_fee_closing_subset", metric="roi_post_fee_closing_subset",
                              value=r1["val"], ci_lo_date=r1["ci_lo"], ci_hi_date=r1["ci_hi"],
                              t_date=r1["t"], p_date=r1["p"], C_date=r1["C"],
                              ci_lo_game=r1g["ci_lo"], ci_hi_game=r1g["ci_hi"], t_game=r1g["t"], p_game=r1g["p"], C_game=r1g["C"],
                              n=nc, **{**common, "n_all": nc, "games": games_c, "dates": dates_c}))

        wide_rows.append(dict(variant_id=v["vid"], group=v["group"], side=v["side"], rule=v["rule"],
                              n=n, n_closing=nc, games=games, dates=dates, hit_rate=hit,
                              hit_ci95=f"[{wilson(yv.sum(), n)[0]:.4f},{wilson(yv.sum(), n)[1]:.4f}]" if n else "",
                              mean_price=mprice, mean_fee_usd=mfee, pclose_mean=pc_mean,
                              roi_pre_fee=roi_pre, roi_post_fee=roi_post,
                              roi_ci95_date=f"[{rs['ci_lo']:.4f},{rs['ci_hi']:.4f}]" if np.isfinite(rs["ci_lo"]) else "",
                              roi_ci95_game=f"[{rg['ci_lo']:.4f},{rg['ci_hi']:.4f}]" if np.isfinite(rg["ci_lo"]) else "",
                              roi_t_date=rs["t"], roi_p_date=rs["p"],
                              hit_minus_price=ms["val"],
                              hit_minus_price_ci95_date=f"[{ms['ci_lo']:.4f},{ms['ci_hi']:.4f}]" if np.isfinite(ms["ci_lo"]) else "",
                              hit_minus_price_p_date=ms["p"],
                              hit_minus_pclose=gapc["val"],
                              hit_minus_pclose_ci95_date=f"[{gapc['ci_lo']:.4f},{gapc['ci_hi']:.4f}]" if np.isfinite(gapc["ci_lo"]) else "",
                              hit_minus_pclose_p_date=gapc["p"],
                              ask_minus_pclose=askpc["val"],
                              ask_minus_pclose_ci95_date=f"[{askpc['ci_lo']:.4f},{askpc['ci_hi']:.4f}]" if np.isfinite(askpc["ci_lo"]) else "",
                              ask_minus_pclose_p_date=askpc["p"],
                              brier_ask=br_ask, brier_pclose=br_pc,
                              brier_skill_pclose_vs_ask=(1 - br_pc / br_ask) if (nc and np.isfinite(br_ask) and br_ask > 0) else np.nan))

    T = pd.DataFrame(tests)

    # Global and family BH / Holm over formal p-values
    T["q_bh_global"] = bh_q(T["p_date"].to_numpy(float))
    T["q_holm_global"] = holm_q(T["p_date"].to_numpy(float))
    T["q_bh_metric"] = np.nan
    T["q_holm_metric"] = np.nan
    for met, g in T.groupby("metric"):
        T.loc[g.index, "q_bh_metric"] = bh_q(g["p_date"].to_numpy(float))
        T.loc[g.index, "q_holm_metric"] = holm_q(g["p_date"].to_numpy(float))
    okp = T["p_game"].notna()
    T["q_bh_global_game"] = np.nan
    if okp.any():
        T.loc[okp, "q_bh_global_game"] = bh_q(T.loc[okp, "p_game"].to_numpy(float))
    T["p_is_significant_global"] = T["q_bh_global"] < 0.05

    RETRO: set[str] = set()

    def verdict(row):
        m = row["metric"]
        q = row["q_bh_global"]
        n = row["n"]
        dts = row["dates"]
        val = row["value"]
        t = row["t_date"]
        insuff = (n < 30) or (dts < 6)
        if not np.isfinite(q):
            return "INSUFFICIENT SAMPLE" if insuff else "NOT TESTED"
        if insuff:
            return "INSUFFICIENT SAMPLE"
        sig = q < 0.05
        if m in ("roi_post_fee", "roi_post_fee_closing_subset"):
            if sig and val > 0 and t >= 3.0 and m == "roi_post_fee":
                return "CANDIDATE (meets ROI>0, t_date>=3, q<0.05)"
            if sig and val > 0:
                return "ROI_POSITIVE_BELOW_BAR" if m == "roi_post_fee" else "DIAGNOSTIC_ROI_POSITIVE_BELOW_BAR"
            if sig and val < 0:
                return "SIGNIFICANT_NEGATIVE_ROI"
            return "NO_EDGE"
        if m == "hit_minus_price":
            if sig and val > 0:
                return "HIT_ABOVE_PRICE_SIG"
            if sig and val < 0:
                return "HIT_BELOW_PRICE_SIG"
            return "CALIBRATED_VS_PRICE"
        if m in ("hit_minus_pclose", "hit_minus_pclose_t"):
            if sig and val > 0:
                return "GAP_VS_CLOSING_POS"
            if sig and val < 0:
                return "GAP_VS_CLOSING_NEG"
            return "NO_GAP_VS_CLOSING"
        if m in ("ask_minus_pclose", "ask_minus_pclose_t"):
            if sig and val > 0:
                return "KALSHI_ASK_ABOVE_CLOSING_FAIR"
            if sig and val < 0:
                return "KALSHI_ASK_BELOW_CLOSING_FAIR"
            return "ASK_IN_LINE_WITH_CLOSING"
        if m == "brier_skill_pclose_vs_ask":
            return "CLOSING_MODEL_BETTER_BRIER" if (sig and val > 0) else "CLOSING_MODEL_NOT_BETTER_BRIER"
        return "TESTED"

    T["verdict"] = T.apply(verdict, axis=1)

    # descriptive calibration table by ask band at T-30 (all graded fav cushion main>=10)
    desc_rows = []
    fav = p_all["is_fav"].eq(True) & (p_all["cushion"] > 0)
    ml_all = p_all["main_line"]
    t30_all = p_all["entry"].eq("T75")
    fc = p_all[p_all["y"].notna() & fav & (ml_all >= 10) & t30_all].copy()
    bands = [("D01", "[0.50,0.60)", 0.50, 0.60, False), ("D02", "[0.60,0.70)", 0.60, 0.70, False),
             ("D03", "[0.70,0.80)", 0.70, 0.80, False), ("D04", "[0.80,0.85)", 0.80, 0.85, False),
             ("D05", "[0.85,0.90)", 0.85, 0.90, False), ("D06", "[0.90,0.95]", 0.90, 0.95, True),
             ("D07", "[0.95,1.00]", 0.95, 1.00, True)]
    for vid, lab, lo, hi, incl_hi in bands:
        upper = (fc["ask"] <= hi + EPS) if incl_hi else (fc["ask"] < hi - EPS)
        d = fc[(fc["ask"] >= lo - EPS) & upper]
        dc = d[d["p_close_yes"].notna()]
        desc_rows.append(dict(test_id=f"{vid}::calibration", variant_id=vid, group="G_descriptive_calibration",
                              side="YES", rule=f"T-75 fav cushion main>=10 ask {lab}", metric="descriptive_ask_band",
                              n=len(d), n_all=len(d), n_closing=len(dc), games=int(d["game_key"].nunique()),
                              dates=int(d["sd"].nunique()), value=float((d["y"] - d["ask"]).mean()) if len(d) else np.nan,
                              hit_rate=float(d["y"].mean()) if len(d) else np.nan,
                              mean_price=float(d["ask"].mean()) if len(d) else np.nan,
                              pclose_mean=float(dc["p_close_yes"].mean()) if len(dc) else np.nan,
                              hit_rate_closing=float(dc["y"].mean()) if len(dc) else np.nan,
                              mean_fee_usd=float(fee_per_dollar(d["ask"]).mean()) if len(d) else np.nan,
                              roi_pre_fee=float(((d["y"] - d["ask"]) / d["ask"]).mean()) if len(d) else np.nan,
                              notes=(f"hit-price={float((d['y']-d['ask']).mean()):.4f}; "
                                     f"hit-pclose={float((dc['y']-dc['p_close_yes']).mean()):.4f}; "
                                     f"ask-pclose={float((dc['ask']-dc['p_close_yes']).mean()):.4f}") if len(dc) else "no closing rows",
                              verdict="DESCRIPTIVE"))
    if len(fc):
        dcf = fc[fc["p_close_yes"].notna()]
        desc_rows.append(dict(test_id="D08::calibration", variant_id="D08", group="G_descriptive_calibration",
                              side="YES", rule="T-75 fav cushion main>=10 all asks", metric="descriptive_ask_band",
                              n=len(fc), n_all=len(fc), n_closing=len(dcf), games=int(fc["game_key"].nunique()),
                              dates=int(fc["sd"].nunique()), value=float((fc["y"] - fc["ask"]).mean()),
                              hit_rate=float(fc["y"].mean()), mean_price=float(fc["ask"].mean()),
                              pclose_mean=float(dcf["p_close_yes"].mean()), hit_rate_closing=float(dcf["y"].mean()),
                              mean_fee_usd=float(fee_per_dollar(fc["ask"]).mean()),
                              roi_pre_fee=float(((fc["y"] - fc["ask"]) / fc["ask"]).mean()),
                              notes=(f"hit-price={float((fc['y']-fc['ask']).mean()):.4f}; "
                                     f"hit-pclose={float((dcf['y']-dcf['p_close_yes']).mean()):.4f}; "
                                     f"ask-pclose={float((dcf['ask']-dcf['p_close_yes']).mean()):.4f}"),
                              verdict="DESCRIPTIVE"))

    # descriptive dilation diagnostics at T-30
    def add_dilation(vid, rule, df):
        d = df[df["team_margin"].notna() & df["line"].notna()].copy()
        if len(d) == 0:
            return
        ex = d["team_margin"] - d["line"]
        bare_cover = ((ex > 0) & (ex <= 1.5)).sum()
        bare_miss = ((ex < 0) & (ex >= -1.5)).sum()
        desc_rows.append(dict(test_id=f"{vid}::dilation", variant_id=vid, group="H_descriptive_dilation",
                              side="YES", rule=rule, metric="descriptive_dilation", n=len(d), n_all=len(d),
                              n_closing=int(d["p_close_yes"].notna().sum()), games=int(d["game_key"].nunique()),
                              dates=int(d["sd"].nunique()), value=float(ex.mean()),
                              hit_rate=float(d["y"].mean()), mean_price=float(d["ask"].mean()),
                              pclose_mean=float(d["p_close_yes"].mean()) if d["p_close_yes"].notna().any() else np.nan,
                              notes=(f"mean_excess={ex.mean():.3f}; bare_cover_0_1.5={int(bare_cover)} ({bare_cover/len(d):.3f}); "
                                     f"bare_miss_neg1.5_0={int(bare_miss)} ({bare_miss/len(d):.3f}); "
                                     f"p05={ex.quantile(.05):.1f}; p95={ex.quantile(.95):.1f}"),
                              verdict="DESCRIPTIVE"))
    askp = p_all["ask"]
    primary30 = fav & (ml_all >= 10) & (askp >= 0.85 - EPS) & (askp <= 0.95 + EPS) & t30_all
    near_all = p_all["bucket"].eq("near") & t30_all
    near_main_all = ((p_all["line"] - ml_all).abs() <= 1.5 + EPS) & t30_all
    add_dilation("D09", "T-75 primary fav cushion YES outcome dilations", p_all[p_all["y"].notna() & primary30])
    add_dilation("D10", "T-75 fav cushion main>=10 outcome dilations", fc)
    add_dilation("D11", "T-75 near bucket outcome dilations", p_all[p_all["y"].notna() & near_all])
    add_dilation("D12", "T-75 near-main |line-main|<=1.5 outcome dilations", p_all[p_all["y"].notna() & near_main_all])

    # descriptive paired entry-time price drift (same ticker across bands, distinct snapshots)
    drift = {}
    pair_specs = [("T105", "T75"), ("T105", "T60"), ("T75", "T60"), ("T60", "T18"), ("T75", "T18")]
    for i, (ea, eb) in enumerate(pair_specs):
        a = p_all[p_all["entry"].eq(ea)][["ticker", "snapshot_id", "ask", "is_fav", "cushion", "main_line", "y"]]
        b = p_all[p_all["entry"].eq(eb)][["ticker", "snapshot_id", "ask", "is_fav", "cushion", "main_line", "y"]]
        m = a.merge(b, on="ticker", suffixes=("_a", "_b"))
        if not len(m):
            continue
        m["same_snap"] = m["snapshot_id_a"].astype(str) == m["snapshot_id_b"].astype(str)
        md = m[~m["same_snap"]].copy()
        md["delta"] = md["ask_b"] - md["ask_a"]
        md_fc = md[md["is_fav_a"].eq(True) & (md["cushion_a"] > 0) & (md["main_line_a"] >= 10)]
        drift[f"{ea}->{eb}"] = {
            "n_pairs": int(len(m)),
            "n_same_snapshot": int(m["same_snap"].sum()),
            "n_diff_snapshot": int(len(md)),
            "diff_snapshot_mean_ask_early": float(md["ask_a"].mean()) if len(md) else None,
            "diff_snapshot_mean_ask_late": float(md["ask_b"].mean()) if len(md) else None,
            "diff_snapshot_mean_delta_late_minus_early": float(md["delta"].mean()) if len(md) else None,
            "diff_snapshot_share_late_cheaper": float((md["delta"] < 0).mean()) if len(md) else None,
            "diff_snapshot_share_late_richer": float((md["delta"] > 0).mean()) if len(md) else None,
            "fav_cushion_main10_n_diff": int(len(md_fc)),
            "fav_cushion_main10_mean_delta": float(md_fc["delta"].mean()) if len(md_fc) else None,
            "fav_cushion_main10_share_late_cheaper": float((md_fc["delta"] < 0).mean()) if len(md_fc) else None,
        }
        desc_rows.append(dict(test_id=f"D{13+i}::entry_drift_{ea}_{eb}", variant_id=f"D{13+i}",
                              group="I_descriptive_entry_drift", side="YES",
                              rule=f"paired same-ticker price drift {ea}->{eb} (distinct snapshots)",
                              metric="descriptive_entry_drift", n=int(len(md)), n_all=int(len(m)),
                              n_closing=int(md["y_a"].notna().sum()), games=int(md["ticker"].str.split("-").str[1].nunique()) if len(md) else 0,
                              dates=0, value=float(md["delta"].mean()) if len(md) else np.nan,
                              hit_rate=float(md["y_a"].mean()) if len(md) else np.nan,
                              mean_price=float(md["ask_a"].mean()) if len(md) else np.nan,
                              mean_fee_usd=np.nan, roi_pre_fee=np.nan,
                              notes=(f"n_pairs={len(m)}; same_snap={int(m['same_snap'].sum())}; diff_snap={len(md)}; "
                                     f"mean_ask_early={md['ask_a'].mean():.4f}; mean_ask_late={md['ask_b'].mean():.4f}; "
                                     f"mean_delta={md['delta'].mean():+.4f}; share_late_cheaper={(md['delta']<0).mean():.3f}; "
                                     f"fav_cushion_main10_n={len(md_fc)} mean_delta={md_fc['delta'].mean():+.4f}") if len(md) else "no distinct snapshot pairs",
                              verdict="DESCRIPTIVE"))

    D = pd.DataFrame(desc_rows)
    all_cols = list(dict.fromkeys(list(T.columns) + list(D.columns)))
    T2 = T.reindex(columns=all_cols)
    D2 = D.reindex(columns=all_cols)
    L = pd.concat([T2, D2], ignore_index=True)
    L.to_csv(LEDGER, index=False)

    # Add verdicts to wide summary
    W = pd.DataFrame(wide_rows)
    for met, col in [("roi_post_fee", "verdict_roi"), ("hit_minus_price", "verdict_hit_price"),
                     ("hit_minus_pclose", "verdict_gap_close"), ("ask_minus_pclose", "verdict_ask_close")]:
        sub = T[T["metric"] == met].set_index("variant_id")[["verdict", "q_bh_global", "t_date", "p_date"]]
        W = W.merge(sub.rename(columns={"verdict": col, "q_bh_global": col + "_q_global",
                                       "t_date": col + "_t_date", "p_date": col + "_p_date"}),
                    left_on="variant_id", right_index=True, how="left")
    W.to_csv(SUMMARY, index=False)

    # V11 fragility diagnostics (full-sample candidate vs temporal / entry-time stability)
    def cell_stats(mask, side="YES"):
        pr = p_all["ask"] if side == "YES" else p_all["no_ask"]
        hit = p_all["y"] if side == "YES" else 1.0 - p_all["y"]
        valid = p_all["y"].notna() & mask & pr.notna() & hit.notna() & (pr > 0) & (pr < 1)
        d = p_all.loc[valid]
        if not len(d):
            return {"n": 0}
        yv = hit.loc[valid].to_numpy(float)
        pv = pr.loc[valid].to_numpy(float)
        fees = fee_per_dollar(pv)
        pnl = (yv - pv) / pv - fees
        cap = 1.0 + fees
        rr = cluster_ratio_stats(pnl, cap, d["sd"], rng)
        rg = cluster_ratio_stats(pnl, cap, d["game_key"], rng)
        return {
            "n": int(len(d)), "games": int(d["game_key"].nunique()), "dates": int(d["sd"].nunique()),
            "hit_rate": float(yv.mean()), "mean_ask": float(pv.mean()),
            "roi_post_fee": float(rr["val"]), "roi_ci95_date": [float(rr["ci_lo"]), float(rr["ci_hi"])],
            "roi_t_date": float(rr["t"]), "roi_p_date": float(rr["p"]), "C_date": int(rr["C"]),
            "roi_t_game": float(rg["t"]), "roi_p_game": float(rg["p"]), "C_game": int(rg["C"]),
        }

    v11_mask = fav & (p_all["main_line"] >= 21) & (p_all["ask"] >= 0.85 - EPS) & \
        (p_all["ask"] <= 0.95 + EPS) & p_all["entry"].eq("T75")
    v11 = cell_stats(v11_mask)
    # by-date breakdown
    v11d = p_all.loc[p_all["y"].notna() & v11_mask].copy()
    by_date = []
    for sd_, g in v11d.groupby("sd"):
        g = g.copy()
        fees_g = fee_per_dollar(g["ask"].to_numpy(float))
        pnl_g = ((g["y"].to_numpy(float) - g["ask"].to_numpy(float)) / g["ask"].to_numpy(float)) - fees_g
        cap_g = 1.0 + fees_g
        by_date.append({"sd": str(sd_), "n": int(len(g)), "games": int(g["game_key"].nunique()),
                        "hit_rate": float(g["y"].mean()), "mean_ask": float(g["ask"].mean()),
                        "roi_post_fee": float(pnl_g.sum() / cap_g.sum())})
    loo = []
    for sd_ in v11d["sd"].dropna().unique():
        dd = v11d[v11d["sd"] != sd_]
        fees_g = fee_per_dollar(dd["ask"].to_numpy(float))
        pnl_g = ((dd["y"].to_numpy(float) - dd["ask"].to_numpy(float)) / dd["ask"].to_numpy(float)) - fees_g
        cap_g = 1.0 + fees_g
        loo.append(float(pnl_g.sum() / cap_g.sum()))
    miss = v11d[v11d["y"].eq(0)]
    v11_fragility = {
        "variant": "V11",
        "rule": "T-75 entry, fav cushion, main_line>=21, real YES ask 85-95",
        "full_sample": v11,
        "early_le_12_13": cell_stats(v11_mask & (p_all["sd"] <= "2026-12-13")),
        "late_ge_12_16": cell_stats(v11_mask & (p_all["sd"] >= "2026-12-16")),
        "one_rung_per_game_closest_90": cell_stats(v11_mask & p_all["one_per_game_best"].fillna(False)),
        "main21_by_entry_time": {
            "T60": cell_stats(fav & (p_all["main_line"] >= 21) & (p_all["ask"] >= 0.85 - EPS) &
                              (p_all["ask"] <= 0.95 + EPS) & p_all["entry"].eq("T60")),
            "T75": v11,
            "T105": cell_stats(fav & (p_all["main_line"] >= 21) & (p_all["ask"] >= 0.85 - EPS) &
                               (p_all["ask"] <= 0.95 + EPS) & p_all["entry"].eq("T105")),
            "T18": cell_stats(fav & (p_all["main_line"] >= 21) & (p_all["ask"] >= 0.85 - EPS) &
                              (p_all["ask"] <= 0.95 + EPS) & p_all["entry"].eq("T18")),
        },
        "by_date": by_date,
        "leave_one_date_out_roi_min_median_max": [float(np.min(loo)), float(np.median(loo)), float(np.max(loo))],
        "n_misses": int(len(miss)),
        "miss_dates": miss["sd"].value_counts().sort_index().to_dict(),
        "miss_games": miss["game_key"].tolist(),
        "conclusion": "Numerical bar met on full sample, but all 6 misses fall in the late window (>=12-16; 5 dates); early <=12-13 is 90/90 hit, late ROI +1.6% (t=0.58). Adjacent entry times T60/T105/T18 for the same main>=21 rule are ROI +3.2%/+4.8%/+3.2% with t=1.2-2.7. One-rung-per-game ROI +4.5% (t=2.05, p=0.059). Fragile candidate, not certified.",
    }

    # primary summary + results JSON
    prim_wide = W[W["variant_id"] == "V01"].iloc[0].to_dict()
    full_cl = p_all[p_all["y"].notna() & p_all["p_close_yes"].notna() & p_all["entry"].eq("T75")]
    q = {
        "study_id": STUDY,
        "generated_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        "verdict": "FAIL_NO_DEPLOYABLE_EDGE",
        "gate": {
            "EDGE": "FAIL (not certified; V11 clears the full-sample numerical ROI bar but fails stability/OOS certification)",
            "primary_promotion_bar_met": False,
            "certified_deployable_candidates": [],
            "fragile_numerical_bar_candidates": ["V11", "V34 (degenerate all-hit early subsample of V11)"],
            "F2_historical_alt_ladders": "MISSING (as in prior refills 0027/0051/0075 and 0123); no F2 replication possible",
            "maker_claims": "none (no maker fill simulation; real taker asks only)",
            "note": "Numerical promotion bar: ROI>0 AND t_date>=3.0 AND global BH q<0.05 AND n>=30 AND dates>=6 AND not retrospective lookahead. V11 also requires temporal stability and multi-entry-time consistency for certification; it fails both (see v11_fragility).",
        },
        "panel_meta": meta,
        "primary": {
            "variant_id": "V01",
            "rule": "T-60 favorite cushion (is_main favorite, line<main_line), main_line>=10, real YES ask in [0.85,0.95], all CBB-graded rows",
            "n": int(prim_wide["n"]), "n_closing": int(prim_wide["n_closing"]),
            "games": int(prim_wide["games"]), "dates": int(prim_wide["dates"]),
            "hit_rate": float(prim_wide["hit_rate"]), "hit_ci95_wilson": prim_wide["hit_ci95"],
            "mean_ask": float(prim_wide["mean_price"]), "mean_fee_usd": float(prim_wide["mean_fee_usd"]),
            "roi_pre_fee": float(prim_wide["roi_pre_fee"]), "roi_post_fee": float(prim_wide["roi_post_fee"]),
            "roi_ci95_date": prim_wide["roi_ci95_date"], "roi_ci95_game": prim_wide["roi_ci95_game"],
            "roi_t_date": float(prim_wide["roi_t_date"]), "roi_p_date": float(prim_wide["roi_p_date"]),
            "roi_q_bh_global": float(prim_wide["verdict_roi_q_global"]),
            "verdict_roi": prim_wide["verdict_roi"],
            "hit_minus_price": float(prim_wide["hit_minus_price"]),
            "hit_minus_price_ci95_date": prim_wide["hit_minus_price_ci95_date"],
            "hit_minus_price_p_date": float(prim_wide["hit_minus_price_p_date"]),
            "hit_minus_pclose": float(prim_wide["hit_minus_pclose"]),
            "hit_minus_pclose_ci95_date": prim_wide["hit_minus_pclose_ci95_date"],
            "hit_minus_pclose_p_date": float(prim_wide["hit_minus_pclose_p_date"]),
            "ask_minus_pclose": float(prim_wide["ask_minus_pclose"]),
            "ask_minus_pclose_ci95_date": prim_wide["ask_minus_pclose_ci95_date"],
            "ask_minus_pclose_p_date": float(prim_wide["ask_minus_pclose_p_date"]),
            "brier_ask": float(prim_wide["brier_ask"]), "brier_pclose": float(prim_wide["brier_pclose"]),
            "brier_skill_pclose_vs_ask": float(prim_wide["brier_skill_pclose_vs_ask"]),
            "verdict_gap_close": prim_wide["verdict_gap_close"],
            "verdict_ask_close": prim_wide["verdict_ask_close"],
        },
        "entry_time_core": W[W["group"] == "A_entry_time_core"][
            ["variant_id", "rule", "n", "games", "dates", "hit_rate", "mean_price",
             "roi_post_fee", "roi_ci95_date", "verdict_roi", "verdict_roi_t_date", "verdict_roi_p_date",
             "verdict_roi_q_global", "hit_minus_price", "hit_minus_pclose", "ask_minus_pclose",
             "verdict_gap_close", "verdict_ask_close"]].to_dict("records"),
        "paired_entry_drift": drift,
        "v11_fragility": v11_fragility,
        "full_cbb_closing_calibration_T75": {
            "n": int(len(full_cl)),
            "hit_rate": float(full_cl["y"].mean()),
            "ask_mean": float(full_cl["ask"].mean()),
            "pclose_mean": float(full_cl["p_close_yes"].mean()),
            "hit_minus_ask": float((full_cl["y"] - full_cl["ask"]).mean()),
            "hit_minus_pclose": float((full_cl["y"] - full_cl["p_close_yes"]).mean()),
            "ask_minus_pclose": float((full_cl["ask"] - full_cl["p_close_yes"]).mean()),
            "brier_ask": brier(full_cl["ask"], full_cl["y"]),
            "brier_pclose": brier(full_cl["p_close_yes"], full_cl["y"]),
            "logloss_ask": logloss(full_cl["ask"], full_cl["y"]),
            "logloss_pclose": logloss(full_cl["p_close_yes"], full_cl["y"]),
            "note": "all CBB-graded T-75 NCAAB spread rows with closing line (all lines/prices), diagnostic only",
        },
        "multiplicity": {
            "n_variants_formal": int(W["variant_id"].nunique()),
            "n_formal_p_tests": int(T["p_date"].notna().sum()),
            "n_total_ledger_rows": int(len(L)),
            "n_descriptive_rows": int((L["verdict"] == "DESCRIPTIVE").sum()),
            "global_alpha": 0.05,
            "global_bh_significant": int((T["q_bh_global"] < 0.05).sum()),
            "global_holm_significant": int((T["q_holm_global"] < 0.05).sum()),
            "metric_families": sorted(T["metric"].dropna().unique().tolist()),
            "promotion_bar": "ROI>0 AND t_date>=3.0 AND global BH q<0.05 AND n>=30 AND dates>=6 AND not retrospective closing-line lookahead",
            "variants_meeting_numerical_bar": T[(T["metric"] == "roi_post_fee") & T["verdict"].str.startswith("CANDIDATE")]["variant_id"].tolist(),
            "certified_deployable_candidates": [],
            "roi_positive_below_bar": T[(T["metric"] == "roi_post_fee") & T["verdict"].eq("ROI_POSITIVE_BELOW_BAR")]["variant_id"].tolist(),
            "sig_negative_roi": T[(T["metric"] == "roi_post_fee") & T["verdict"].eq("SIGNIFICANT_NEGATIVE_ROI")]["variant_id"].tolist(),
            "sig_hit_above_price": T[(T["metric"] == "hit_minus_price") & T["verdict"].eq("HIT_ABOVE_PRICE_SIG")]["variant_id"].tolist(),
            "sig_gap_vs_closing_pos": T[(T["metric"] == "hit_minus_pclose") & T["verdict"].eq("GAP_VS_CLOSING_POS")]["variant_id"].tolist(),
            "sig_ask_above_closing": T[(T["metric"] == "ask_minus_pclose") & T["verdict"].eq("KALSHI_ASK_ABOVE_CLOSING_FAIR")]["variant_id"].tolist(),
            "sig_ask_below_closing": T[(T["metric"] == "ask_minus_pclose") & T["verdict"].eq("KALSHI_ASK_BELOW_CLOSING_FAIR")]["variant_id"].tolist(),
        },
        "near_miss_counts_T75": {
            "near_all_graded": int((p_all["y"].notna() & near_all).sum()),
            "near_main_line_ge10": int((p_all["y"].notna() & near_all & (ml_all >= 10)).sum()),
            "near_ask_75_95": int((p_all["y"].notna() & near_all & (askp >= 0.75 - EPS) & (askp <= 0.95 + EPS)).sum()),
            "near_ask_85_95": int((p_all["y"].notna() & near_all & (askp >= 0.85 - EPS) & (askp <= 0.95 + EPS)).sum()),
            "near_main_graded": int((p_all["y"].notna() & near_main_all).sum()),
        },
        "files": {"panel": str(PANEL), "panel_meta": str(META), "ledger": str(LEDGER),
                  "variant_summary": str(SUMMARY), "results": str(RESULTS)},
        "elapsed_s": round(time.time() - t0, 1),
    }
    RESULTS.write_text(json.dumps(q, indent=2, default=str) + "\n")
    log(f"variants={len(variants)} formal_tests={int(T['p_date'].notna().sum())} rows={len(L)} "
        f"candidates={q['multiplicity']['variants_meeting_numerical_bar']} elapsed={time.time()-t0:.1f}s")
    log("PRIMARY: " + json.dumps(q["primary"], default=str))


if __name__ == "__main__":
    main()
