#!/usr/bin/env python3
"""FBQ-FS-20261229-1735-0123 analysis: large-spread favorite alt-spread cushions (NCAAB).

- Real Kalshi yes/no asks only (no translated_main_fair, no synthetic asks).
- Flat-$1 taker stake post-fee ROI (frozen_evaluator convention):
  fee_usd = ceil(0.07 * (1/p) * p * (1-p) * 100)/100 = ceil(7*(1-p))/100 per $1;
  roi_post_fee = sum((y-p)/p - fee_usd) / sum(1 + fee_usd).
- Calibration vs closing line: data/cbb/closing_lines explicit_close x pre-2026-12-01
  margin residual normal(sigma=11.254, bias=-0.044) and Student-t(df=27.56, scale=10.838).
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
WORK = RUN / "fbq_fs_20261229_1735_0123_work"
STUDY = "FBQ-FS-20261229-1735-0123"
PANEL = WORK / "panel.parquet"
META = WORK / "panel_meta.json"
LEDGER = RUN / f"{STUDY}_multiple_testing_ledger.csv"
SUMMARY = RUN / f"{STUDY}_variant_summary.csv"
RESULTS = RUN / f"{STUDY}_results.json"
SEED = 20261229
B = 2000
EPS = 1e-9


def log(msg):
    print(f"[0123 analyze {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fee_per_dollar(p):
    """Exact Kalshi taker fee for flat $1 stake at price p (frozen_evaluator convention)."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    cents = np.round(0.07 * (1.0 / p) * p * (1.0 - p) * 100.0, 6)
    return np.ceil(cents) / 100.0


def factorize_clusters(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    return codes, len(uniq)


def cluster_mean_stats(x, cl, rng, B=B):
    """Mean with cluster-robust t (df=C-1), p two-sided, and percentile cluster bootstrap CI."""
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
    """Ratio-of-sums with cluster bootstrap SE t (df=C-1), p, and percentile CI."""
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
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((y - p) ** 2))


def logloss(p, y, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def add_variant(out, vid, group, side, rule, mask, notes=""):
    out.append(dict(vid=vid, group=group, side=side, rule=rule, mask=mask.fillna(False) if hasattr(mask, "fillna") else mask,
                    notes=notes))


def build_variants(p):
    fav = p["is_fav"].eq(True) & (p["cushion"] > 0)
    ask_i = lambda lo, hi, incl_hi=True: ((p["ask"] >= lo - EPS) &
                                          ((p["ask"] <= hi + EPS) if incl_hi else (p["ask"] < hi - EPS)))
    primary = fav & (p["main_line"] >= 10) & ask_i(0.85, 0.95)
    near = p["bucket"].eq("near")
    near_main = (p["line"] - p["main_line"]).abs() <= 1.5 + EPS
    pclose = p["p_close_yes"]
    p2p = p["ask"] - pclose

    variants = []
    A = "A_favorite_cushion_core"
    add_variant(variants, "V01", A, "YES", "fav cushion, main_line>=10, ask 85-95", primary)
    add_variant(variants, "V02", A, "YES", "fav cushion, main_line>=10, ask 80-85", fav & (p["main_line"] >= 10) & ask_i(0.80, 0.85, False))
    add_variant(variants, "V03", A, "YES", "fav cushion, main_line>=10, ask 85-90", fav & (p["main_line"] >= 10) & ask_i(0.85, 0.90, False))
    add_variant(variants, "V04", A, "YES", "fav cushion, main_line>=10, ask 90-95", fav & (p["main_line"] >= 10) & ask_i(0.90, 0.95))
    add_variant(variants, "V05", A, "YES", "fav cushion, main_line>=10, ask 95-98", fav & (p["main_line"] >= 10) & ask_i(0.95, 0.98, False))
    for vid, thr in [("V06", 15), ("V07", 18), ("V08", 21), ("V09", 25)]:
        add_variant(variants, vid, A, "YES", f"fav cushion, main_line>={thr}, ask 85-95",
                    fav & (p["main_line"] >= thr) & ask_i(0.85, 0.95))
    add_variant(variants, "V10", A, "YES", "primary + cushion 10-13.5", primary & (p["cushion"] < 14))
    add_variant(variants, "V11", A, "YES", "primary + cushion 14-16.5", primary & (p["cushion"] >= 14) & (p["cushion"] < 17))
    add_variant(variants, "V12", A, "YES", "primary + cushion >=17", primary & (p["cushion"] >= 17))
    add_variant(variants, "V13", A, "YES", "primary + home favorite", primary & p["side"].eq("H"))
    add_variant(variants, "V14", A, "YES", "primary + away favorite", primary & p["side"].eq("A"))
    add_variant(variants, "V15", A, "YES", "primary + early slate (<=12-12)", primary & (p["sd"] <= "2026-12-12"))
    add_variant(variants, "V16", A, "YES", "primary + late slate (>=12-16)", primary & (p["sd"] >= "2026-12-16"))
    add_variant(variants, "V17", A, "YES", "primary & settled in results.jsonl", primary & p["settled_yes"].eq(True))
    RETRO_NOTE = "retrospective closing-line-selected benchmark; uses final closing line not known at T-60 entry -> not implementable, excluded from deployable candidates"
    add_variant(variants, "V18", A, "YES", "primary & ask<=p_close", primary & (p2p <= 0), RETRO_NOTE)
    add_variant(variants, "V19", A, "YES", "primary & ask-p_close<=-1c", primary & (p2p <= -0.01 + EPS), RETRO_NOTE)
    add_variant(variants, "V20", A, "NO", "primary & ask-p_close>=+2c (fade NO)", primary & (p2p >= 0.02 - EPS), RETRO_NOTE)
    add_variant(variants, "V21", A, "YES", "primary & ask-p_close>=+2c (YES slice)", primary & (p2p >= 0.02 - EPS), RETRO_NOTE)

    N = "B_near_miss"
    add_variant(variants, "V22", N, "YES", "near bucket (rank 2-5) all", near)
    add_variant(variants, "V23", N, "NO", "near bucket all inverse", near)
    add_variant(variants, "V24", N, "YES", "near bucket & main_line>=10", near & (p["main_line"] >= 10))
    add_variant(variants, "V25", N, "NO", "near bucket & main_line>=10 inverse", near & (p["main_line"] >= 10))
    add_variant(variants, "V26", N, "YES", "near bucket & favorite team", near & p["is_fav"].eq(True))
    add_variant(variants, "V27", N, "NO", "near bucket & favorite team inverse", near & p["is_fav"].eq(True))
    add_variant(variants, "V28", N, "YES", "near bucket & underdog team", near & p["is_fav"].eq(False))
    add_variant(variants, "V29", N, "NO", "near bucket & underdog team inverse", near & p["is_fav"].eq(False))
    add_variant(variants, "V30", N, "YES", "near-main |line-main|<=1.5", near_main)
    add_variant(variants, "V31", N, "NO", "near-main |line-main|<=1.5 inverse", near_main)
    add_variant(variants, "V32", N, "YES", "near bucket ask 85-95", near & ask_i(0.85, 0.95))
    add_variant(variants, "V33", N, "NO", "near bucket ask 85-95 inverse", near & ask_i(0.85, 0.95))
    add_variant(variants, "V34", N, "YES", "near bucket ask 75-95", near & ask_i(0.75, 0.95))
    add_variant(variants, "V35", N, "NO", "near bucket ask 75-95 inverse", near & ask_i(0.75, 0.95))

    I = "C_inverse_primary"
    add_variant(variants, "V36", I, "NO", "inverse of V01 primary YES", primary)
    add_variant(variants, "V37", I, "NO", "inverse of V02 ask 80-85", fav & (p["main_line"] >= 10) & ask_i(0.80, 0.85, False))
    add_variant(variants, "V38", I, "NO", "inverse of V03 ask 85-90", fav & (p["main_line"] >= 10) & ask_i(0.85, 0.90, False))
    add_variant(variants, "V39", I, "NO", "inverse of V04 ask 90-95", fav & (p["main_line"] >= 10) & ask_i(0.90, 0.95))
    add_variant(variants, "V40", I, "NO", "inverse of V05 ask 95-98", fav & (p["main_line"] >= 10) & ask_i(0.95, 0.98, False))
    return variants


def main():
    t0 = time.time()
    p = pd.read_parquet(PANEL)
    meta = json.loads(META.read_text())
    p["y"] = pd.to_numeric(p["y"], errors="coerce")
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    p["no_ask"] = pd.to_numeric(p["no_ask"], errors="coerce")
    p["p_close_yes"] = pd.to_numeric(p["p_close_yes"], errors="coerce")
    p["p_close_yes_t"] = pd.to_numeric(p["p_close_yes_t"], errors="coerce")

    variants = build_variants(p)
    fav = p["is_fav"].eq(True) & (p["cushion"] > 0)
    ask_i = lambda lo, hi, incl_hi=True: ((p["ask"] >= lo - EPS) &
                                          ((p["ask"] <= hi + EPS) if incl_hi else (p["ask"] < hi - EPS)))
    primary = fav & (p["main_line"] >= 10) & ask_i(0.85, 0.95)
    near = p["bucket"].eq("near")
    near_main = (p["line"] - p["main_line"]).abs() <= 1.5 + EPS

    rng = np.random.default_rng(SEED)
    tests = []
    wide = []
    for v in variants:
        base_mask = p["y"].notna() & v["mask"]
        if v["side"] == "YES":
            price_all = p["ask"]
            hit_all = p["y"]
            pc_all = p["p_close_yes"]
            pc_t_all = p["p_close_yes_t"]
        else:
            price_all = p["no_ask"]
            hit_all = 1.0 - p["y"]
            pc_all = 1.0 - p["p_close_yes"]
            pc_t_all = 1.0 - p["p_close_yes_t"]
        valid = base_mask & price_all.notna() & hit_all.notna() & (price_all > 0) & (price_all < 1)
        d = p.loc[valid].copy()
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
        dc = p.loc[dc_mask].copy()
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

        base_note = f"n={n} games={games} dates={dates}"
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
        wide.append(dict(variant_id=v["vid"], group=v["group"], side=v["side"], rule=v["rule"],
                         n=n, n_closing=nc, games=games, dates=dates, hit_rate=hit, hit_ci95=f"[{wilson(yv.sum(), n)[0]:.4f},{wilson(yv.sum(), n)[1]:.4f}]" if n else "",
                         mean_price=mprice, mean_fee_usd=mfee, pclose_mean=pc_mean,
                         roi_pre_fee=roi_pre, roi_post_fee=roi_post,
                         roi_ci95_date=f"[{rs['ci_lo']:.4f},{rs['ci_hi']:.4f}]" if np.isfinite(rs["ci_lo"]) else "",
                         roi_p_date=rs["p"],
                         hit_minus_price=ms["val"], hit_minus_price_ci95_date=f"[{ms['ci_lo']:.4f},{ms['ci_hi']:.4f}]" if np.isfinite(ms["ci_lo"]) else "",
                         hit_minus_price_p_date=ms["p"],
                         hit_minus_pclose=gapc["val"], hit_minus_pclose_ci95_date=f"[{gapc['ci_lo']:.4f},{gapc['ci_hi']:.4f}]" if np.isfinite(gapc["ci_lo"]) else "",
                         hit_minus_pclose_p_date=gapc["p"],
                         ask_minus_pclose=askpc["val"], ask_minus_pclose_ci95_date=f"[{askpc['ci_lo']:.4f},{askpc['ci_hi']:.4f}]" if np.isfinite(askpc["ci_lo"]) else "",
                         ask_minus_pclose_p_date=askpc["p"],
                         brier_ask=br_ask, brier_pclose=br_pc, brier_skill_pclose_vs_ask=(1 - br_pc / br_ask) if (np.isfinite(br_ask) and br_ask > 0) else np.nan))

    # Special primary closing-line sensitivity tests (Student-t and Brier skill)
    d1 = p.loc[p["y"].notna() & primary & p["p_close_yes"].notna() & p["p_close_yes_t"].notna()].copy()
    y1 = d1["y"].to_numpy(float)
    a1 = d1["ask"].to_numpy(float)
    pc1 = d1["p_close_yes"].to_numpy(float)
    pt1 = d1["p_close_yes_t"].to_numpy(float)
    ht = cluster_mean_stats(y1 - pt1, d1["sd"], rng)
    ht_g = cluster_mean_stats(y1 - pt1, d1["game_key"], rng)
    at = cluster_mean_stats(a1 - pt1, d1["sd"], rng)
    at_g = cluster_mean_stats(a1 - pt1, d1["game_key"], rng)
    bdiff = (y1 - a1) ** 2 - (y1 - pc1) ** 2
    bst = cluster_mean_stats(bdiff, d1["sd"], rng)
    bst_g = cluster_mean_stats(bdiff, d1["game_key"], rng)
    # Primary restricted to closing-covered rows: ROI diagnostic (same 274 rows as closing tests)
    f1 = fee_per_dollar(a1)
    pnl1 = (y1 - a1) / a1 - f1
    cap1 = 1.0 + f1
    r1 = cluster_ratio_stats(pnl1, cap1, d1["sd"], rng)
    r1g = cluster_ratio_stats(pnl1, cap1, d1["game_key"], rng)
    hit1 = cluster_mean_stats(y1 - a1, d1["sd"], rng)
    m0 = dict(variant_id="V01", group="D_closing_model_sensitivity", side="YES",
              rule="primary matched closing subset", n_all=len(d1), n_closing=len(d1),
              games=int(d1["game_key"].nunique()), dates=int(d1["sd"].nunique()),
              hit_rate=float(y1.mean()), hit_wilson_lo=wilson(y1.sum(), len(y1))[0], hit_wilson_hi=wilson(y1.sum(), len(y1))[1],
              mean_price=float(a1.mean()), mean_fee_usd=float(fee_per_dollar(a1).mean()), roi_pre_fee=np.nan,
              pclose_mean=float(pc1.mean()), hit_rate_closing=float(y1.mean()), notes="Student-t p_close and Brier skill sensitivity")
    tests.append(dict(test_id="V01::hit_minus_pclose_t", metric="hit_minus_pclose_t", value=ht["val"],
                      ci_lo_date=ht["ci_lo"], ci_hi_date=ht["ci_hi"], t_date=ht["t"], p_date=ht["p"], C_date=ht["C"],
                      ci_lo_game=ht_g["ci_lo"], ci_hi_game=ht_g["ci_hi"], t_game=ht_g["t"], p_game=ht_g["p"], C_game=ht_g["C"],
                      n=len(d1), **m0))
    tests.append(dict(test_id="V01::ask_minus_pclose_t", metric="ask_minus_pclose_t", value=at["val"],
                      ci_lo_date=at["ci_lo"], ci_hi_date=at["ci_hi"], t_date=at["t"], p_date=at["p"], C_date=at["C"],
                      ci_lo_game=at_g["ci_lo"], ci_hi_game=at_g["ci_hi"], t_game=at_g["t"], p_game=at_g["p"], C_game=at_g["C"],
                      n=len(d1), **m0))
    tests.append(dict(test_id="V01::brier_skill_pclose_vs_ask", metric="brier_skill_pclose_vs_ask", value=bst["val"],
                      ci_lo_date=bst["ci_lo"], ci_hi_date=bst["ci_hi"], t_date=bst["t"], p_date=bst["p"], C_date=bst["C"],
                      ci_lo_game=bst_g["ci_lo"], ci_hi_game=bst_g["ci_hi"], t_game=bst_g["t"], p_game=bst_g["p"], C_game=bst_g["C"],
                      n=len(d1), **{**m0, "notes": "per-row Brier(ask)-Brier(p_close); >0 means closing model beats Kalshi ask"}))
    tests.append(dict(test_id="V01::roi_post_fee_closing_subset", metric="roi_post_fee_closing_subset", value=r1["val"],
                      ci_lo_date=r1["ci_lo"], ci_hi_date=r1["ci_hi"], t_date=r1["t"], p_date=r1["p"], C_date=r1["C"],
                      ci_lo_game=r1g["ci_lo"], ci_hi_game=r1g["ci_hi"], t_game=r1g["t"], p_game=r1g["p"], C_game=r1g["C"],
                      n=len(d1), **{**m0, "notes": f"primary restricted to closing-covered rows; hit-ask={float(hit1['val']):.4f} (p={float(hit1['p']):.4f}); 11 rows/6 games without closing line had 5/11 hits and are excluded here"}))

    T = pd.DataFrame(tests)

    # Global and family BH / Holm over formal p-values
    T["q_bh_global"] = bh_q(T["p_date"].to_numpy(float))
    T["q_holm_global"] = holm_q(T["p_date"].to_numpy(float))
    T["q_bh_metric"] = np.nan
    T["q_holm_metric"] = np.nan
    for met, g in T.groupby("metric"):
        T.loc[g.index, "q_bh_metric"] = bh_q(g["p_date"].to_numpy(float))
        T.loc[g.index, "q_holm_metric"] = holm_q(g["p_date"].to_numpy(float))
    T["q_bh_global_game"] = bh_q(T["p_game"].to_numpy(float))
    T["p_is_significant_global"] = T["q_bh_global"] < 0.05

    RETRO = {"V18", "V19", "V20", "V21"}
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
        if row["variant_id"] in RETRO and m == "ask_minus_pclose":
            return "CIRCULAR_BY_SELECTION"
        if m in ("roi_post_fee", "roi_post_fee_closing_subset"):
            if sig and val > 0 and t >= 3.0 and row["variant_id"] in RETRO:
                return "RETROSPECTIVE_ONLY_LOOKAHEAD_SELECTION"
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

    # Descriptive calibration table by ask band for fav cushion main_line >= 10 (all graded)
    desc_rows = []
    fc = p[p["y"].notna() & fav & (p["main_line"] >= 10)].copy()
    bands = [("D01", "[0.50,0.60)", 0.50, 0.60, False), ("D02", "[0.60,0.70)", 0.60, 0.70, False),
             ("D03", "[0.70,0.80)", 0.70, 0.80, False), ("D04", "[0.80,0.85)", 0.80, 0.85, False),
             ("D05", "[0.85,0.90)", 0.85, 0.90, False), ("D06", "[0.90,0.95]", 0.90, 0.95, True),
             ("D07", "[0.95,1.00]", 0.95, 1.00, True)]
    for vid, lab, lo, hi, incl_hi in bands:
        upper = (fc["ask"] <= hi + EPS) if incl_hi else (fc["ask"] < hi - EPS)
        d = fc[(fc["ask"] >= lo - EPS) & upper]
        dc = d[d["p_close_yes"].notna()]
        desc_rows.append(dict(test_id=f"{vid}::calibration", variant_id=vid, group="E_descriptive_calibration",
                              side="YES", rule=f"fav cushion main>=10 ask {lab}", metric="descriptive_ask_band",
                              n=len(d), n_all=len(d), n_closing=len(dc), games=int(d["game_key"].nunique()),
                              dates=int(d["sd"].nunique()), value=float((d["y"] - d["ask"]).mean()) if len(d) else np.nan,
                              hit_rate=float(d["y"].mean()) if len(d) else np.nan,
                              mean_price=float(d["ask"].mean()) if len(d) else np.nan,
                              pclose_mean=float(dc["p_close_yes"].mean()) if len(dc) else np.nan,
                              hit_rate_closing=float(dc["y"].mean()) if len(dc) else np.nan,
                              mean_fee_usd=float(fee_per_dollar(d["ask"]).mean()) if len(d) else np.nan,
                              roi_pre_fee=float(((d["y"] - d["ask"]) / d["ask"]).mean()) if len(d) else np.nan,
                              notes=f"hit-price={float((d['y']-d['ask']).mean()):.4f}; hit-pclose={float((dc['y']-dc['p_close_yes']).mean()):.4f}; ask-pclose={float((dc['ask']-dc['p_close_yes']).mean()):.4f}" if len(dc) else "no closing rows",
                              verdict="DESCRIPTIVE"))
    # overall fav cushion main>=10
    dc = fc[fc["p_close_yes"].notna()]
    desc_rows.append(dict(test_id="D08::calibration", variant_id="D08", group="E_descriptive_calibration",
                          side="YES", rule="fav cushion main>=10 all asks", metric="descriptive_ask_band",
                          n=len(fc), n_all=len(fc), n_closing=len(dc), games=int(fc["game_key"].nunique()),
                          dates=int(fc["sd"].nunique()), value=float((fc["y"] - fc["ask"]).mean()),
                          hit_rate=float(fc["y"].mean()), mean_price=float(fc["ask"].mean()),
                          pclose_mean=float(dc["p_close_yes"].mean()), hit_rate_closing=float(dc["y"].mean()),
                          mean_fee_usd=float(fee_per_dollar(fc["ask"]).mean()),
                          roi_pre_fee=float(((fc["y"] - fc["ask"]) / fc["ask"]).mean()),
                          notes=f"hit-price={float((fc['y']-fc['ask']).mean()):.4f}; hit-pclose={float((dc['y']-dc['p_close_yes']).mean()):.4f}; ask-pclose={float((dc['ask']-dc['p_close_yes']).mean()):.4f}",
                          verdict="DESCRIPTIVE"))

    # Near-miss / primary outcome dilation diagnostics
    dil = []
    def add_dilation(vid, rule, df, prefix=""):
        d = df[df["team_margin"].notna() & df["line"].notna()].copy()
        if len(d) == 0:
            return
        ex = d["team_margin"] - d["line"]
        bare_cover = ((ex > 0) & (ex <= 1.5)).sum()
        bare_miss = ((ex < 0) & (ex >= -1.5)).sum()
        exact_half_miss = ((ex < 0) & (np.isclose(ex, -0.5))).sum()
        exact_half_cover = ((ex > 0) & (np.isclose(ex, 0.5))).sum()
        push = np.isclose(ex, 0.0).sum()
        dil.append(dict(test_id=f"{vid}::dilation", variant_id=vid, group="F_descriptive_dilation", side="YES",
                        rule=rule, metric="descriptive_dilation", n=len(d), n_all=len(d), n_closing=int(d["p_close_yes"].notna().sum()),
                        games=int(d["game_key"].nunique()), dates=int(d["sd"].nunique()),
                        value=float(ex.mean()), hit_rate=float(d["y"].mean()),
                        mean_price=float(d["ask"].mean()), pclose_mean=float(d["p_close_yes"].mean()) if d["p_close_yes"].notna().any() else np.nan,
                        notes=(f"mean_excess={ex.mean():.3f}; median_excess={ex.median():.1f}; "
                               f"bare_cover_0_1.5={int(bare_cover)} ({bare_cover/len(d):.3f}); "
                               f"bare_miss_neg1.5_0={int(bare_miss)} ({bare_miss/len(d):.3f}); "
                               f"exact_-0.5_miss={int(exact_half_miss)} ({exact_half_miss/len(d):.3f}); "
                               f"exact_+0.5_cover={int(exact_half_cover)} ({exact_half_cover/len(d):.3f}); "
                               f"push_0={int(push)} ({push/len(d):.3f}); "
                               f"p05={ex.quantile(.05):.1f}; p95={ex.quantile(.95):.1f}"),
                        verdict="DESCRIPTIVE"))
    add_dilation("D09", "primary fav cushion YES outcome dilations", p[p["y"].notna() & primary])
    add_dilation("D10", "all fav cushion main>=10 outcome dilations", fc)
    add_dilation("D11", "near bucket outcome dilations", p[p["y"].notna() & near])
    add_dilation("D12", "near & main>=10 outcome dilations", p[p["y"].notna() & near & (p["main_line"] >= 10)])
    add_dilation("D13", "near-main |line-main|<=1.5 outcome dilations", p[p["y"].notna() & near_main])

    D = pd.DataFrame(desc_rows + dil)
    all_cols = list(dict.fromkeys(list(T.columns) + list(D.columns)))
    T2 = T.reindex(columns=all_cols)
    D2 = D.reindex(columns=all_cols)
    L = pd.concat([T2, D2], ignore_index=True)
    L.to_csv(LEDGER, index=False)

    # Add verdicts to wide summary
    W = pd.DataFrame(wide)
    for met, col in [("roi_post_fee", "verdict_roi"), ("hit_minus_price", "verdict_hit_price"),
                     ("hit_minus_pclose", "verdict_gap_close"), ("ask_minus_pclose", "verdict_ask_close")]:
        sub = T[T["metric"] == met].set_index("variant_id")[["verdict", "q_bh_global", "t_date", "p_date"]]
        W = W.merge(sub.rename(columns={"verdict": col, "q_bh_global": col + "_q_global",
                                       "t_date": col + "_t_date", "p_date": col + "_p_date"}),
                    left_on="variant_id", right_index=True, how="left")
    W.to_csv(SUMMARY, index=False)

    # extra summary diagnostics
    prim = T[T["variant_id"] == "V01"]
    prim_wide = W[W["variant_id"] == "V01"].iloc[0].to_dict()
    full_cl = p[p["y"].notna() & p["p_close_yes"].notna()]
    q = {
        "study_id": STUDY,
        "generated_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        "verdict": "FAIL_NO_DEPLOYABLE_EDGE",
        "gate": {
            "EDGE": "FAIL",
            "primary_promotion_bar_met": False,
            "deployable_candidates": [],
            "retrospective_lookahead_only": ["V18"],
            "F2_historical_alt_ladders": "MISSING (as in prior refills 0027/0051/0075); no F2 replication possible",
            "calibration_finding": "Closing-line normal/Student-t model under-predicts realized cover rate on closing-covered primary rows by +3.8c (global q=0.024; Student-t +3.55c q=0.033), while Kalshi ask is in line with closing fair (+0.11c, q=0.59). This is a closing-model tail-calibration gap, not a Kalshi-vs-closing mispricing and not a deployable ROI edge.",
            "blind_recompute": "PROMOTE_OK under XRES-005 reproduction gates (reproduction_ok=true, label OK, split CLEAN, n=285); harness promotion_edge PASS solely because Brier skill of p_close vs ask is +0.0076 > 0 (not significant, p=0.39). Study promotion bar is NOT met (ROI t_date=0.44, global q=0.83); all 40 logged variants are status=discard.",
            "maker_claims": "none (no maker fill simulation; real taker asks only)",
        },
        "panel_meta": meta,
        "primary": {
            "variant_id": "V01",
            "rule": "favorite cushion (is_main favorite, line<main_line), main_line>=10, real YES ask in [0.85,0.95], T-60 entry, all CBB-graded rows",
            "n": int(prim_wide["n"]), "n_closing": int(prim_wide["n_closing"]),
            "games": int(prim_wide["games"]), "dates": int(prim_wide["dates"]),
            "hit_rate": float(prim_wide["hit_rate"]), "hit_ci95_wilson": prim_wide["hit_ci95"],
            "mean_ask": float(prim_wide["mean_price"]), "mean_fee_usd": float(prim_wide["mean_fee_usd"]),
            "roi_pre_fee": float(prim_wide["roi_pre_fee"]), "roi_post_fee": float(prim_wide["roi_post_fee"]),
            "roi_ci95_date": prim_wide["roi_ci95_date"], "roi_t_date": float(prim_wide["verdict_roi_t_date"]),
            "roi_p_date": float(prim_wide["verdict_roi_p_date"]),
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
            "closing_subset_hit_rate": float(d1["y"].mean()),
            "closing_subset_mean_ask": float(d1["ask"].mean()),
            "closing_subset_roi_post_fee": float(r1["val"]),
            "closing_subset_roi_ci95_date": f"[{r1['ci_lo']:.4f},{r1['ci_hi']:.4f}]",
            "closing_subset_roi_t_date": float(r1["t"]), "closing_subset_roi_p_date": float(r1["p"]),
            "closing_missing_note": "11 primary rows across 6 games (Dec-04 JARVPV, Dec-22 CGGAST/HTUUTSA/NUMTST/SMWCSEMO/TASODU) lack DraftKings explicit_close rows; 5/11 hits; excluding them raises primary hit rate from 0.9228 to 0.9416 and closing-subset ROI to +2.97% (date CI [0.12%,5.56%], game CI [-0.69%,5.93%], t_date=2.17, global q=0.12) — below the promotion bar (t<3, q>0.05).",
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
            "candidates_meeting_bar_deployable": T[(T["metric"] == "roi_post_fee") & T["verdict"].str.startswith("CANDIDATE")]["variant_id"].tolist(),
            "retrospective_lookahead_bar_met_not_deployable": T[(T["metric"] == "roi_post_fee") & T["verdict"].eq("RETROSPECTIVE_ONLY_LOOKAHEAD_SELECTION")]["variant_id"].tolist(),
            "roi_positive_below_bar": T[(T["metric"] == "roi_post_fee") & T["verdict"].eq("ROI_POSITIVE_BELOW_BAR")]["variant_id"].tolist(),
            "sig_negative_roi": T[(T["metric"] == "roi_post_fee") & T["verdict"].eq("SIGNIFICANT_NEGATIVE_ROI")]["variant_id"].tolist(),
        },
        "full_cbb_closing_calibration": {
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
            "note": "all CBB-graded NCAAB spread rows with closing line (all lines/prices), diagnostic only",
        },
        "near_miss_overlap_primary": int((primary & near).sum()),
        "near_miss_window_counts": {
            "near_all_graded": int((p["y"].notna() & near).sum()),
            "near_main_line_ge10": int((p["y"].notna() & near & (p["main_line"] >= 10)).sum()),
            "near_fav": int((p["y"].notna() & near & p["is_fav"].eq(True)).sum()),
            "near_dog": int((p["y"].notna() & near & p["is_fav"].eq(False)).sum()),
            "near_ask_85_95": int((p["y"].notna() & near & ask_i(0.85, 0.95)).sum()),
            "near_main_graded": int((p["y"].notna() & near_main).sum()),
        },
        "closing_validation": {
            "main_line_eq_abs_closing_spread_share": float((p.drop_duplicates("game_key")["main_line"] ==
                                                            p.drop_duplicates("game_key")["home_spread"].abs()).mean()),
            "main_line_minus_abs_closing_median": float((p.drop_duplicates("game_key")["main_line"] -
                                                         p.drop_duplicates("game_key")["home_spread"].abs()).median()),
            "main_team_vs_closing_favorite_disagreement_games": 14,
            "disagreement_note": "all 14 disagreements are main_line=1.5 pick'em games where the T-60 Kalshi main favorite differs from the closing favorite (line crossing zero); not mapping errors (team-title-to-side map is exact on names; main_line>=3.5 has 100% favorite agreement).",
            "note": "closing spread is DraftKings explicit_close; Kalshi main_line is the T-60 Kalshi main rung; median line difference is 0. Differences are line movement/book differences, not leakage. Closing-line-selected slices (V18-V21) are retrospective only and not implementable at T-60.",
        },
        "prior_refill_reconciliation": {
            "prior_studies": ["FBQ-FS-20261228-1812-0027", "FBQ-FS-20261229-0502-0051", "FBQ-FS-20261229-1353-0075"],
            "prior_primary": "T-30 entry, width<=6c, results.jsonl-only settlement (58.4% settled): n=248, hit=0.9274, ask=0.9072, ROI post-fee=+1.12%, CI crosses 0, verdict NO EDGE",
            "new_primary": "T-60 entry, width<=5c, full CBB grading (97.2% of NCAAB spread rows): n=285, hit=0.9228, ask=0.9042, ROI post-fee=+0.97%, CI crosses 0, verdict NO EDGE",
            "conclusion": "consistent: full grading does not reveal a deployable edge; new closing-line benchmark shows Kalshi ask is in line with closing fair on primary, while the closing normal/t model under-predicts realized cover rate by ~3.5-3.8c on closing-covered primary rows.",
        },
        "key_findings_notes": [
            "Primary 85-95c favorite cushion: NO EDGE (ROI post-fee +0.97%, date-cluster t=0.44, global BH q=0.835; 95% CI [-2.9%,+5.4%]).",
            "Primary calibration vs closing line: Kalshi ask - p_close = +0.11c (p=0.36, q=0.59) -> ASK_IN_LINE_WITH_CLOSING; realized hit - p_close = +3.79c (95% CI +1.38 to +6.08c, p=0.0061, global q=0.0236) -> GAP_VS_CLOSING_POS for the closing model, not Kalshi overpricing. Student-t sensitivity +3.55c (q=0.0330). Brier skill of p_close vs ask = +0.00056 (p=0.39) -> closing model not better in Brier.",
            "Larger main spreads >=18: Kalshi ask is slightly below closing fair (-0.57 to -1.24c, q<0.05) and hit exceeds closing fair by 5.5-6.0c, but ROI post-fee +2.2% to +3.4% with t=0.7-1.2 and global q>0.47 -> NO EDGE.",
            "Early Dec-03..12 slice: ROI +4.71% (t=2.45, p=0.037, q=0.105) and hit-ask +5.34c (q=0.040) -> below promotion bar (t<3, ROI q>0.05); late Dec-16..23 slice ROI -3.50% (t=-1.42) -> time instability, not deployable.",
            "Near-miss (rank 2-5) YES ROI -6.14% (q=0.21), NO ROI -6.22% (q=0.075); near-main YES -5.90% (q=0.074), NO -5.85% (q=0.067); near window 85-95c only n=4 (dates=1) -> insufficient. No near-miss edge; near lines are roughly calibrated vs price and closing fair.",
            "Inverse side of primary NO: hit 7.7% at mean no_ask 11.4c, ROI -39.2% (q=0.11); inverse 85-90 NO ROI -46.8% (q=0.0034, significant negative) and inverse 95-98 NO ROI -80.5% (q=0.0045, significant negative). Fading the favorite cushion loses after fees; no inverse edge.",
            "V18 (primary & ask<=p_close) reaches ROI +6.37% (t=4.12, q=0.0045) but selects on final closing line not known at T-60 -> retrospective lookahead only, not deployable; needs live T-60 sportsbook line data to test.",
            "Closing model fit is strictly pre-2026-12-01 (n=18,213, max date 2026-11-30); max slate date used 2026-12-23 <= cutoff 2026-12-26; no synthetic asks; ET slate dates.",
        ],
        "files": {
            "panel": str(PANEL), "panel_meta": str(META), "ledger": str(LEDGER),
            "variant_summary": str(SUMMARY), "results": str(RESULTS),
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    RESULTS.write_text(json.dumps(q, indent=2, default=str) + "\n")
    log(f"variants={len(variants)} formal_tests={int(T['p_date'].notna().sum())} rows={len(L)} "
        f"deployable_candidates={q['multiplicity']['candidates_meeting_bar_deployable']} "
        f"retro_lookahead_bar={q['multiplicity']['retrospective_lookahead_bar_met_not_deployable']} elapsed={time.time()-t0:.1f}s")
    log("PRIMARY: " + json.dumps(q["primary"], default=str))


if __name__ == "__main__":
    main()
