#!/usr/bin/env python3
"""FBQ-295: Adverse-Selection Ask-Absorption Slope Mapping Across Sports,
Markets, Sides & Liquidity Regimes.

Research only. Read-only derived parquets; writes only under
research/freebuff_runs/. No SQLite opened, no network, no betting APIs,
no secrets, no live processes touched.

Design
------
Universe A (F1/F2 historical, fs_parlay_legs.parquet):
  p_model = FBQ-220 deterministic prior model (prior_over for NBA/NFL/NHL;
            f_p_model for NCAAB, already side-specific).
  book fair = `fair`, ask = `ask`, outcome = `hit`.
  e_book = p - fair, m_ask = ask - fair.
  beta = cov(e_book, m_ask)/var(e_book) (OLS slope of ask premium on
  perceived model edge). Partition sport x market_family x side x prob_band
  (prob bands on p_model: <0.20, 0.20-0.50, 0.50-0.80, >=0.80).

Universe B (FBQ-220 frozen 80-99% panel, F1/F2/F3 consistent stack p_hat):
  Uses fbq283_work/stage1_cache.npz frozen stacked probabilities and the
  FBQ-220 panel builder (p_hat = p_oof on train, p_te on test, p_fwd on F3;
  book = fair for historical, p_prior = f_p_model for F3; ask = ask).
  Used for F1/F2/F3 cross-fold beta rank stability and F3 zero-refit
  low-absorption filter on the 5,055 real-ask F3 panel.

Universe C (corr_legs.parquet, 60,571 Dec-2026 real-ask legs):
  p = model probability, ask = real Kalshi ask, hit = outcome. No separate
  independent book-fair quote exists (forward fair==ask on 99.1% of rows),
  so beta is not identifiable here; used for zero-refit F3 ROI sanity with
  F2-train cell betas mapped by cell key.

Bootstrap: date- and gid-clustered percentile 95% CIs, B=1000, one-sided
p-values for positive ROI / positive paired improvement. Exact Kalshi taker
fee ceil(0.07*p*(1-p)*100)/100 (maker stress ceil(0.0175*...)). BH + Holm
across the FULL family of all logged tests. Gates: EDGE / DEPLOYABLE FIX /
NO EDGE per prompt.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import fbq220_multifamily_priorfit_stack_gate as f220

STUDY = "FBQ-295"
SEED = 2952026
B_BOOT = 1000
N_MIN = 100       # min rows per cell Universe A
N_MIN_B = 40      # min rows per cell Universe B (smaller F3 panel)
BAD_MD = {"11-28", "11-29"}
BETA_GRID = [0.15, 0.25, 0.35]

OUT_JSON = os.path.join(HERE, "fbq295_adverse_selection_ask_absorption_slope_market_regime_map.json")
OUT_MD = os.path.join(HERE, "fbq295_adverse_selection_ask_absorption_slope_market_regime_map.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
CACHE283 = os.path.join(HERE, "fbq283_work", "stage1_cache.npz")

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def fee_taker(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q_bh = np.full(len(p), np.nan)
    q_h = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q_bh, q_h
    pv = p[ok]
    m = len(pv)
    o = np.argsort(pv)
    r = pv[o] * m / np.arange(1, m + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    qb = np.empty(m)
    qb[o] = np.clip(r, 0, 1)
    a = np.maximum.accumulate((m - np.arange(m)) * pv[o])
    qh = np.empty(m)
    qh[o] = np.clip(a, 0, 1)
    q_bh[ok] = qb
    q_h[ok] = qh
    return q_bh, q_h


def family_of(sport, market):
    s = str(sport).upper()
    m = str(market).lower()
    if s == "NBA":
        if m in ("pts", "points"):
            return "PTS"
        if m in ("reb", "rebounds"):
            return "REB"
        if m in ("ast", "assists"):
            return "AST"
        if m in ("tpm", "threes", "3pm", "player_threes"):
            return "3PM"
        if m in ("total",):
            return "Total"
        if m in ("spread",):
            return "Spread"
        if m in ("moneyline", "game", "ml"):
            return "ML"
        return "Other"
    if s == "NHL":
        if m in ("player_shots_on_goal", "shots_on_goal", "sog"):
            return "SOG"
        if m in ("player_points", "points", "goals", "player_goals"):
            return "Goals/Points"
        if m in ("total",):
            return "Total"
        if m in ("spread",):
            return "Spread"
        if m in ("moneyline", "game", "ml"):
            return "ML"
        return "Other"
    if s == "NFL":
        if m in ("player_reception_yds", "player_receptions", "player_rush_yds",
                 "player_receiving_yds", "player_passing_yds", "player_rush_tds",
                 "player_reception_tds", "player_passing_tds"):
            return "Passing/Rushing/Receiving"
        if m in ("total",):
            return "Total"
        if m in ("spread",):
            return "Spread"
        if m in ("moneyline", "game", "ml"):
            return "ML"
        return "Other"
    if s == "NCAAB":
        if m in ("moneyline", "game", "ml"):
            return "ML"
        if m in ("spread",):
            return "Spread"
        if m in ("total",):
            return "Total"
        return "Other"
    return "Other"


def band_of(p):
    p = np.asarray(p, float)
    return np.select(
        [p < 0.20, p < 0.50, p < 0.80],
        ["<0.20", "0.20-0.50", "0.50-0.80"],
        default=">=0.80",
    )


def add_common(d):
    d = d.copy()
    d["sport"] = d["sport"].astype(str).str.upper()
    d["side"] = d["side"].astype(str).str.upper()
    d["date"] = d["date"].astype(str)
    d["family"] = [family_of(s, m) for s, m in zip(d["sport"], d["market"])]
    d["band"] = band_of(d["p"].to_numpy(float))
    d["cell"] = (d["sport"] + "|" + d["family"] + "|" + d["side"] + "|" + d["band"])
    d["e_book"] = d["p"] - d["fair"]
    d["m_ask"] = d["ask"] - d["fair"]
    d["fee"] = fee_taker(d["ask"])
    d["fee_maker"] = fee_maker(d["ask"])
    d["cost"] = d["ask"] + d["fee"]
    d["cost_maker"] = d["ask"] + d["fee_maker"]
    d["e_net"] = d["p"] - d["cost"]
    d["profit"] = d["hit"] - d["cost"]
    d["profit_maker"] = d["hit"] - d["cost_maker"]
    d["cand"] = d["e_net"] > 0
    return d


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def boot_beta(sub, cluster_col, B=B_BOOT, seed=SEED):
    e = sub["e_book"].to_numpy(float)
    m = sub["m_ask"].to_numpy(float)
    ok = np.isfinite(e) & np.isfinite(m)
    e, m = e[ok], m[ok]
    n = len(e)
    if n < 5 or np.var(e) <= 1e-12:
        return {"ci95": [None, None], "p_le0": None}
    keys = sub[cluster_col].astype(str).to_numpy()[ok]
    uniq, inv = np.unique(keys, return_inverse=True)
    G = len(uniq)
    if G < 3:
        return {"ci95": [None, None], "p_le0": None}
    cnt = np.bincount(inv, minlength=G).astype(float)
    se = np.bincount(inv, weights=e, minlength=G)
    sm = np.bincount(inv, weights=m, minlength=G)
    sem = np.bincount(inv, weights=e * m, minlength=G)
    se2 = np.bincount(inv, weights=e * e, minlength=G)
    rng = np.random.default_rng(seed)
    W = rng.integers(0, G, size=(B, G), dtype=np.int32)
    N = W @ cnt
    SE = W @ se
    SM = W @ sm
    SEM = W @ sem
    SE2 = W @ se2
    with np.errstate(divide="ignore", invalid="ignore"):
        num = SEM - SE * SM / N
        den = SE2 - SE * SE / N
        b = np.where((den > 1e-12) & (N > 1), num / den, np.nan)
    b = b[np.isfinite(b)]
    if len(b) == 0:
        return {"ci95": [None, None], "p_le0": None}
    lo, hi = np.percentile(b, [2.5, 97.5])
    return {"ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(b <= 0.0) + 1) / (len(b) + 1))}


def boot_ratio(sub, num_col, den_col, cluster_col, B=B_BOOT, seed=SEED):
    num = sub[num_col].to_numpy(float)
    den = sub[den_col].to_numpy(float)
    ok = np.isfinite(num) & np.isfinite(den)
    if ok.sum() < 5:
        return {"ci95": [None, None], "p_le0": None, "est": None}
    num, den = num[ok], den[ok]
    keys = sub[cluster_col].astype(str).to_numpy()[ok]
    uniq, inv = np.unique(keys, return_inverse=True)
    G = len(uniq)
    if G < 3:
        return {"ci95": [None, None], "p_le0": None, "est": None}
    sn = np.bincount(inv, weights=num, minlength=G)
    sd = np.bincount(inv, weights=den, minlength=G)
    rng = np.random.default_rng(seed)
    W = rng.integers(0, G, size=(B, G), dtype=np.int32)
    N = W @ sn
    D = W @ sd
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(D > 0, N / D, np.nan)
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return {"ci95": [None, None], "p_le0": None, "est": None}
    lo, hi = np.percentile(r, [2.5, 97.5])
    est = float(num.sum() / den.sum()) if den.sum() > 0 else None
    return {"ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(r <= 0.0) + 1) / (len(r) + 1)),
            "est": est}


def paired_diff_ci(sub, sel_mask, num_col, den_col, cluster_col, B=B_BOOT, seed=SEED):
    """Paired ROI difference (selected vs baseline on candidate rows)."""
    num = sub[num_col].to_numpy(float)
    den = sub[den_col].to_numpy(float)
    sel = np.asarray(sel_mask, float)
    keys = sub[cluster_col].astype(str).to_numpy()
    ok = np.isfinite(num) & np.isfinite(den) & np.isfinite(sel)
    num, den, sel, keys = num[ok], den[ok], sel[ok], keys[ok]
    if len(num) < 5:
        return {"ci95": [None, None], "p_le0": None, "est": None}
    uniq, inv = np.unique(keys, return_inverse=True)
    G = len(uniq)
    if G < 3:
        return {"ci95": [None, None], "p_le0": None, "est": None}
    n1 = np.bincount(inv, weights=num * sel, minlength=G)
    d1 = np.bincount(inv, weights=den * sel, minlength=G)
    n0 = np.bincount(inv, weights=num, minlength=G)
    d0 = np.bincount(inv, weights=den, minlength=G)
    rng = np.random.default_rng(seed)
    W = rng.integers(0, G, size=(B, G), dtype=np.int32)
    N1, D1 = W @ n1, W @ d1
    N0, D0 = W @ n0, W @ d0
    with np.errstate(divide="ignore", invalid="ignore"):
        a = np.where(D1 > 0, N1 / D1, np.nan)
        b_ = np.where(D0 > 0, N0 / D0, np.nan)
        diff = a - b_
    diff = diff[np.isfinite(diff)]
    if len(diff) == 0:
        return {"ci95": [None, None], "p_le0": None, "est": None}
    lo, hi = np.percentile(diff, [2.5, 97.5])
    r1 = float((num * sel).sum() / (den * sel).sum()) if (den * sel).sum() > 0 else None
    r0 = float(num.sum() / den.sum()) if den.sum() > 0 else None
    est = None if (r1 is None or r0 is None) else r1 - r0
    return {"ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(diff <= 0.0) + 1) / (len(diff) + 1)),
            "est": est}


def safe_pearson(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 5 or np.std(x) <= 0 or np.std(y) <= 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def safe_spearman(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 5 or np.std(x) <= 0 or np.std(y) <= 0:
        return None
    return float(spearmanr(x, y).statistic)


def cell_stats(sub, min_n, do_cand_roi, seed):
    out = {}
    e = sub["e_book"].to_numpy(float)
    m = sub["m_ask"].to_numpy(float)
    ok = np.isfinite(e) & np.isfinite(m)
    beta = beta_pos = corr = spear = None
    if ok.sum() >= 2 and np.var(e[ok]) > 1e-12:
        ec, mc = e[ok], m[ok]
        beta = float(np.cov(ec, mc, ddof=0)[0, 1] / np.var(ec))
        ep = np.clip(ec, 0.0, None)
        if np.var(ep) > 1e-12:
            beta_pos = float(np.cov(ep, mc, ddof=0)[0, 1] / np.var(ep))
        corr = safe_pearson(ec, mc)
        spear = safe_spearman(ec, mc)
    cand = sub[sub["cand"]]
    n = int(len(sub))
    d = {
        "n": n,
        "n_dates": int(sub["date"].nunique()) if n else 0,
        "n_gids": int(sub["gid"].nunique()) if n else 0,
        "n_candidates": int(len(cand)),
        "mean_p": float(sub["p"].mean()) if n else None,
        "mean_fair": float(sub["fair"].mean()) if n else None,
        "mean_ask": float(sub["ask"].mean()) if n else None,
        "mean_e_book": float(np.nanmean(e)) if n else None,
        "mean_m_ask": float(np.nanmean(m)) if n else None,
        "beta": beta,
        "beta_pos": beta_pos,
        "corr": corr,
        "spearman": spear,
        "beta_ci_date": boot_beta(sub, "date", seed=seed + 1) if beta is not None else {"ci95": [None, None], "p_le0": None},
        "beta_ci_gid": boot_beta(sub, "gid", seed=seed + 2) if beta is not None else {"ci95": [None, None], "p_le0": None},
        "survival_ratio_all": None,
        "survival_ratio_e_book_pos": None,
        "survival_ratio_candidates": None,
        "flat_roi_all": None,
        "cand_roi": None,
        "cand_roi_maker": None,
        "cand_roi_ci_date": {"ci95": [None, None], "p_le0": None},
        "cand_roi_ci_gid": {"ci95": [None, None], "p_le0": None},
    }
    if n:
        den_all = float((sub["hit"] - sub["fair"]).mean())
        if abs(den_all) > 1e-6:
            d["survival_ratio_all"] = float((sub["hit"] - sub["ask"] - sub["fee"]).mean() / den_all)
        pos = sub[sub["e_book"] > 0]
        if len(pos):
            den_pos = float((pos["hit"] - pos["fair"]).mean())
            if abs(den_pos) > 1e-6:
                d["survival_ratio_e_book_pos"] = float((pos["hit"] - pos["ask"] - pos["fee"]).mean() / den_pos)
        if len(cand):
            den_c = float((cand["hit"] - cand["fair"]).mean())
            if abs(den_c) > 1e-6:
                d["survival_ratio_candidates"] = float((cand["hit"] - cand["ask"] - cand["fee"]).mean() / den_c)
        d["flat_roi_all"] = float((sub["profit"].sum() / sub["cost"].sum())) if sub["cost"].sum() > 0 else None
    if len(cand):
        d["cand_roi"] = float(cand["profit"].sum() / cand["cost"].sum()) if cand["cost"].sum() > 0 else None
        d["cand_roi_maker"] = float(cand["profit_maker"].sum() / cand["cost_maker"].sum()) if cand["cost_maker"].sum() > 0 else None
        if do_cand_roi and len(cand) >= 20:
            d["cand_roi_ci_date"] = boot_ratio(cand, "profit", "cost", "date", seed=seed + 3)
            d["cand_roi_ci_gid"] = boot_ratio(cand, "profit", "cost", "gid", seed=seed + 4)
    return d


def map_cell_stats(sub, min_n, do_cand_roi, seed_base):
    out = {}
    groups = sub.groupby("cell", sort=True)
    for ci, (cell, g) in enumerate(groups):
        if len(g) < min_n:
            continue
        out[str(cell)] = cell_stats(g, min_n, do_cand_roi, seed_base + 1000 * ci)
    return out


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------
def load_universe_a():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side",
            "line", "ask", "fair", "hit", "price_source", "f_p_model",
            "f_mean", "f_sd", "f_ewm5_stat", "f_toi", "f_rate_prior"]
    d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=cols)
    log("fs_parlay_legs raw", len(d))
    md = d["date"].astype(str).str[5:10]
    d = d[~md.isin(BAD_MD)].copy()
    log("after Nov28-29 exclusion", len(d))
    p = np.full(len(d), np.nan)
    for sp in ["NBA", "NFL", "NHL"]:
        m = (d["sport"] == sp).to_numpy()
        if not m.any():
            continue
        sub = d.loc[m]
        po = np.full(len(sub), np.nan)
        for mk in sub["market"].unique():
            mm = (sub["market"] == mk).to_numpy()
            po[mm] = f220.prior_over(sp, mk, sub["line"].to_numpy(float)[mm], sub.iloc[mm])
        ps = np.where(sub["side"].to_numpy() == "YES", po, 1.0 - po)
        p[m] = ps
    m = (d["sport"] == "NCAAB").to_numpy()
    p[m] = d.loc[m, "f_p_model"].to_numpy(float)
    d["p"] = p
    valid = (np.isfinite(d["p"]) & np.isfinite(d["fair"]) & np.isfinite(d["ask"]) &
             np.isfinite(d["hit"]) & (d["ask"] > 0) & (d["fair"] > 0) &
             (d["p"] > 0) & (d["p"] < 1) & d["gid"].notna())
    d = d[valid].copy()
    d["hit"] = d["hit"].astype(float)
    d["ask"] = d["ask"].astype(float)
    d["fair"] = d["fair"].astype(float)
    log("Universe A valid", len(d), "seasons", d["season"].value_counts().to_dict())
    d = add_common(d)
    d["gid"] = d["gid"].astype(str)
    return d


def load_universe_b():
    panel, fwd, verify = f220.build_panels()
    z = np.load(CACHE283)
    folds = {
        "F1": (panel[panel["season"] == "2023-24"].copy().reset_index(drop=True),
               panel[panel["season"] == "2024-25"].copy().reset_index(drop=True),
               z["p_oof_F1"], z["p_te_F1"]),
        "F2": (panel[panel["season"].isin(["2023-24", "2024-25"])].copy().reset_index(drop=True),
               panel[panel["season"] == "2025-26"].copy().reset_index(drop=True),
               z["p_oof_F2"], z["p_te_F2"]),
    }
    # fbq220 panel rows include NHL/NBA/NFL with p_prior in [0.8,0.99].
    panel_sorted = panel.copy()
    # build_panels already returns panel in parquet order; FBQ-283 sorted by date,gid,leg_id
    panel_sorted = panel_sorted.sort_values(["date", "gid"]).reset_index(drop=True)
    # NOTE cache was built from panel sorted by [date,gid,leg_id] in FBQ-283
    if "leg_id" in panel.columns:
        panel_sorted = panel.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    out = {}
    for fn, (tr, te, p_oof, p_te) in folds.items():
        # align by sorting exactly as FBQ-283
        if "leg_id" in panel.columns:
            tr = tr.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
            te = te.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
        assert len(tr) == len(p_oof) and len(te) == len(p_te), (fn, len(tr), len(p_oof), len(te), len(p_te))
        tr["p"] = np.clip(np.asarray(p_oof, float), 1e-6, 1 - 1e-6)
        te["p"] = np.clip(np.asarray(p_te, float), 1e-6, 1 - 1e-6)
        tr["fair"] = tr["fair"].astype(float)
        te["fair"] = te["fair"].astype(float)
        # F3-style book proxy for historical FBQ-220 is fair; consistent e_book = p_hat - fair
        out[fn + "_train"] = add_common(tr)
        out[fn + "_test"] = add_common(te)
    fwd = fwd.sort_values(["date", "gid"]).reset_index(drop=True) if "gid" in fwd.columns else fwd.reset_index(drop=True)
    assert len(fwd) == len(z["p_fwd"]), (len(fwd), len(z["p_fwd"]))
    # F3: book = p_prior = f_p_model, ask = real ask; fair column in fwd == ask for 99%.
    # Use book=p_prior as fair so e_book = p_hat - p_prior, m_ask = ask - p_prior (FBQ-283 convention).
    fwd = fwd.copy()
    fwd["p"] = np.clip(np.asarray(z["p_fwd"], float), 1e-6, 1 - 1e-6)
    fwd["fair"] = fwd["p_prior"].astype(float)
    fwd["hit"] = fwd["hit"].astype(float)
    out["F3"] = add_common(fwd)
    log("Universe B folds", {k: len(v) for k, v in out.items()})
    return out, verify


def load_universe_c():
    d = pd.read_parquet(os.path.join(HERE, "corr_legs.parquet"))
    log("corr_legs raw", len(d))
    md = d["date"].astype(str).str[5:10]
    d = d[~md.isin(BAD_MD)].copy()
    d["gid"] = d["game"].astype(str) if "game" in d.columns else d["date"].astype(str)
    d["p"] = pd.to_numeric(d["p"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    valid = (np.isfinite(d["p"]) & np.isfinite(d["ask"]) & np.isfinite(d["hit"]) &
             (d["p"] > 0) & (d["p"] < 1) & (d["ask"] > 0))
    d = d[valid].copy()
    # No independent book fair: fair placeholder = ask so e_book is model edge at ask;
    # beta map is NOT computed on Universe C (documented limitation).
    d["fair"] = d["ask"]
    d = add_common(d)
    log("Universe C valid", len(d), "dates", d["date"].min(), d["date"].max())
    return d


# ---------------------------------------------------------------------------
# Filter evaluation
# ---------------------------------------------------------------------------
def eval_filter(sub_all, train_betas, beta_max, label_ctx):
    """Baseline: all candidate rows (e_net>0). Filtered: candidates whose
    train-fold cell beta <= beta_max. Returns metrics + CIs."""
    cand = sub_all[sub_all["cand"]].copy()
    if len(cand) == 0:
        return None
    betas = cand["cell"].map(lambda c: train_betas.get(c))
    sel = (betas.notna() & (betas.astype(float) <= beta_max)).to_numpy()
    base = {
        "n": int(len(cand)),
        "n_selected": int(sel.sum()),
        "selected_frac": float(sel.mean()) if len(sel) else 0.0,
        "baseline_roi": float(cand["profit"].sum() / cand["cost"].sum()) if cand["cost"].sum() > 0 else None,
        "baseline_roi_maker": float(cand["profit_maker"].sum() / cand["cost_maker"].sum()) if cand["cost_maker"].sum() > 0 else None,
        "filtered_roi": float(cand.loc[sel, "profit"].sum() / cand.loc[sel, "cost"].sum()) if sel.any() and cand.loc[sel, "cost"].sum() > 0 else None,
        "filtered_roi_maker": float(cand.loc[sel, "profit_maker"].sum() / cand.loc[sel, "cost_maker"].sum()) if sel.any() and cand.loc[sel, "cost_maker"].sum() > 0 else None,
        "baseline_roi_ci_date": boot_ratio(cand, "profit", "cost", "date", seed=SEED + 11),
        "baseline_roi_ci_gid": boot_ratio(cand, "profit", "cost", "gid", seed=SEED + 12),
        "filtered_roi_ci_date": boot_ratio(cand[sel], "profit", "cost", "date", seed=SEED + 13) if sel.any() else {"ci95": [None, None], "p_le0": None, "est": None},
        "filtered_roi_ci_gid": boot_ratio(cand[sel], "profit", "cost", "gid", seed=SEED + 14) if sel.any() else {"ci95": [None, None], "p_le0": None, "est": None},
        "diff_roi_ci_date": paired_diff_ci(cand, sel, "profit", "cost", "date", seed=SEED + 15),
        "diff_roi_ci_gid": paired_diff_ci(cand, sel, "profit", "cost", "gid", seed=SEED + 16),
    }
    base["diff_roi"] = base["diff_roi_ci_date"]["est"]
    return base


def beta_map_of(cell_stats_dict):
    return {k: v["beta"] for k, v in cell_stats_dict.items() if v.get("beta") is not None}


def gate_tests_add(tests, name, universe, fold, metric, cluster, res, extra=None):
    if res is None:
        return
    ci = res.get("ci95", [None, None]) if isinstance(res, dict) else [None, None]
    p = res.get("p_le0") if isinstance(res, dict) else None
    est = res.get("est") if isinstance(res, dict) else None
    row = {"test": name, "universe": universe, "fold": fold, "metric": metric,
           "cluster": cluster, "est": est, "ci95": ci, "p": p}
    if extra:
        row.update(extra)
    tests.append(row)


# ---------------------------------------------------------------------------
def main():
    t_all = time.time()
    result = {"study": STUDY, "generated": dt.datetime.now().isoformat(timespec="seconds"),
              "config": {"B_BOOT": B_BOOT, "SEED": SEED, "N_MIN": N_MIN,
                         "N_MIN_B": N_MIN_B, "BETA_GRID": BETA_GRID,
                         "fee_taker": "ceil(0.07*ask*(1-ask)*100)/100",
                         "fee_maker": "ceil(0.0175*ask*(1-ask)*100)/100"}}
    tests = []
    audits = {}

    # ---------------- Universe A ----------------
    log("loading Universe A (historical fs_parlay_legs) ...")
    d = load_universe_a()
    audits["universe_A"] = {
        "rows": int(len(d)),
        "by_sport": d["sport"].value_counts().to_dict(),
        "by_market_family": d["family"].value_counts().to_dict(),
        "by_side": d["side"].value_counts().to_dict(),
        "by_band": d["band"].value_counts().to_dict(),
        "by_season": d["season"].value_counts().to_dict(),
        "date_min": d["date"].min(), "date_max": d["date"].max(),
        "n_candidates": int(d["cand"].sum()),
        "pooled_beta": None, "pooled_corr": None, "pooled_beta_pos": None,
    }
    ec, mc = d["e_book"].to_numpy(float), d["m_ask"].to_numpy(float)
    ok = np.isfinite(ec) & np.isfinite(mc)
    audits["universe_A"]["pooled_beta"] = float(np.cov(ec[ok], mc[ok], ddof=0)[0, 1] / np.var(ec[ok])) if np.var(ec[ok]) > 0 else None
    audits["universe_A"]["pooled_corr"] = safe_pearson(ec, mc)
    epos = np.clip(ec, 0, None)
    audits["universe_A"]["pooled_beta_pos"] = float(np.cov(epos[ok], mc[ok], ddof=0)[0, 1] / np.var(epos[ok])) if np.var(epos[ok]) > 0 else None

    # folds on Universe A
    ua_sets = {}
    for fn, tr_seasons, te_season in [("F1", ["2023-24"], "2024-25"),
                                      ("F2", ["2023-24", "2024-25"], "2025-26")]:
        tr = d[d["season"].isin(tr_seasons)].copy()
        te = d[d["season"] == te_season].copy()
        ov = set(tr["gid"]) & set(te["gid"])
        assert len(ov) == 0, "gid overlap " + fn
        assert str(tr["date"].max()) < str(te["date"].min()), "chronology " + fn
        assert not te["date"].str[5:10].isin(BAD_MD).any()
        assert not tr["date"].str[5:10].isin(BAD_MD).any()
        ua_sets[fn + "_train"] = tr
        ua_sets[fn + "_test"] = te
        audits.setdefault("fold_checks_A", []).append({
            "fold": fn, "train_seasons": tr_seasons, "test_season": te_season,
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_min_date": tr["date"].min(), "train_max_date": tr["date"].max(),
            "test_min_date": te["date"].min(), "test_max_date": te["date"].max(),
            "gid_overlap": int(len(ov)), "nov28_29_leak": False,
        })
    log("Universe A folds", {k: len(v) for k, v in ua_sets.items()})

    ua_cells = {}
    for si, (nm, sub) in enumerate(ua_sets.items()):
        log("cell stats A", nm, len(sub))
        do_roi = nm.endswith("_test")
        ua_cells[nm] = map_cell_stats(sub, N_MIN, do_roi, SEED + 10000 * (si + 1))
        log("  cells", len(ua_cells[nm]))
        # add per-cell candidate ROI>0 tests on test folds
        if do_roi:
            for ci, (cell, st) in enumerate(ua_cells[nm].items()):
                if st["n_candidates"] >= 20 and st["cand_roi_ci_date"]["p_le0"] is not None:
                    gate_tests_add(tests, "cell_cand_roi_gt0|%s|%s|date" % (nm, cell),
                                   "A", nm, "cell_roi", "date", st["cand_roi_ci_date"],
                                   {"cell": cell, "est_roi": st.get("cand_roi")})
                    gate_tests_add(tests, "cell_cand_roi_gt0|%s|%s|gid" % (nm, cell),
                                   "A", nm, "cell_roi", "gid", st["cand_roi_ci_gid"],
                                   {"cell": cell, "est_roi": st.get("cand_roi")})

    # overall pooled per fold for context
    fold_overall = {}
    for nm, sub in ua_sets.items():
        ecf, mcf = sub["e_book"].to_numpy(float), sub["m_ask"].to_numpy(float)
        okf = np.isfinite(ecf) & np.isfinite(mcf)
        fold_overall[nm] = {
            "n": int(len(sub)),
            "n_candidates": int(sub["cand"].sum()),
            "beta": float(np.cov(ecf[okf], mcf[okf], ddof=0)[0, 1] / np.var(ecf[okf])) if np.var(ecf[okf]) > 0 else None,
            "corr": safe_pearson(ecf, mcf),
            "flat_roi_all": float(sub["profit"].sum() / sub["cost"].sum()) if sub["cost"].sum() > 0 else None,
            "cand_roi": float(sub.loc[sub["cand"], "profit"].sum() / sub.loc[sub["cand"], "cost"].sum()) if sub["cand"].sum() > 0 else None,
            "survival_ratio_all": float((sub["hit"] - sub["cost"]).mean() / (sub["hit"] - sub["fair"]).mean()) if abs(float((sub["hit"] - sub["fair"]).mean())) > 1e-6 else None,
        }

    # F1/F2 filter eval Universe A
    ua_filters = {}
    for fn in ["F1", "F2"]:
        train_betas = beta_map_of(ua_cells[fn + "_train"])
        te = ua_sets[fn + "_test"]
        ua_filters[fn] = {"train_beta_cells": len(train_betas), "beta_max": {}}
        for bm in BETA_GRID:
            res = eval_filter(te, train_betas, bm, fn)
            ua_filters[fn]["beta_max"][str(bm)] = res
            if res is not None:
                gate_tests_add(tests, "filter_roi_gt0|A|%s|bmax=%s|date" % (fn, bm),
                               "A", fn, "filter_roi", "date", res["filtered_roi_ci_date"],
                               {"beta_max": bm})
                gate_tests_add(tests, "filter_roi_gt0|A|%s|bmax=%s|gid" % (fn, bm),
                               "A", fn, "filter_roi", "gid", res["filtered_roi_ci_gid"],
                               {"beta_max": bm})
                gate_tests_add(tests, "filter_diff_vs_baseline|A|%s|bmax=%s|date" % (fn, bm),
                               "A", fn, "filter_diff", "date", res["diff_roi_ci_date"],
                               {"beta_max": bm})
                gate_tests_add(tests, "filter_diff_vs_baseline|A|%s|bmax=%s|gid" % (fn, bm),
                               "A", fn, "filter_diff", "gid", res["diff_roi_ci_gid"],
                               {"beta_max": bm})

    # rank stability Universe A
    def rank_stab(map1, map2):
        keys = sorted(set(map1) & set(map2))
        x = [map1[k] for k in keys]
        y = [map2[k] for k in keys]
        return {"n_cells": len(keys),
                "spearman": safe_spearman(x, y),
                "pearson": safe_pearson(x, y),
                "cells": keys}

    b_a = {nm: beta_map_of(ua_cells[nm]) for nm in ua_cells}
    ua_rank = {
        "F1_test_vs_F2_test": rank_stab(b_a["F1_test"], b_a["F2_test"]),
        "F1_train_vs_F2_train": rank_stab(b_a["F1_train"], b_a["F2_train"]),
        "F1_train_vs_F1_test": rank_stab(b_a["F1_train"], b_a["F1_test"]),
    }

    # ---------------- Universe B ----------------
    log("loading Universe B (FBQ-220 frozen stack panel) ...")
    ub, verify220 = load_universe_b()
    audits["universe_B"] = {"rows": {k: int(len(v)) for k, v in ub.items()},
                            "verify220": verify220}
    # fold assertions
    for fn, tr_seasons, te_season in [("F1", ["2023-24"], "2024-25"),
                                      ("F2", ["2023-24", "2024-25"], "2025-26")]:
        tr = ub[fn + "_train"]; te = ub[fn + "_test"]
        ov = set(tr["gid"]) & set(te["gid"])
        assert len(ov) == 0, "B gid overlap " + fn
        assert str(tr["date"].max()) < str(te["date"].min()), "B chronology " + fn
        assert not tr["date"].str[5:10].isin(BAD_MD).any()
        assert not te["date"].str[5:10].isin(BAD_MD).any()
    ub_cells = {}
    for si, (nm, sub) in enumerate(ub.items()):
        log("cell stats B", nm, len(sub))
        ub_cells[nm] = map_cell_stats(sub, N_MIN_B, False, SEED + 50000 * (si + 1))
        log("  cells", len(ub_cells[nm]))
    b_b = {nm: beta_map_of(ub_cells[nm]) for nm in ub_cells}
    ub_rank = {
        "F1_test_vs_F2_test": rank_stab(b_b["F1_test"], b_b["F2_test"]),
        "F2_test_vs_F3": rank_stab(b_b["F2_test"], b_b["F3"]),
        "F1_train_vs_F2_train": rank_stab(b_b["F1_train"], b_b["F2_train"]),
        "F2_train_vs_F3": rank_stab(b_b["F2_train"], b_b["F3"]),
    }
    # F3 filter on Universe B using F2-train cell betas
    ub_f3_filters = {}
    train_betas_b = beta_map_of(ub_cells["F2_train"])
    for bm in BETA_GRID:
        res = eval_filter(ub["F3"], train_betas_b, bm, "F3_B")
        ub_f3_filters[str(bm)] = res
        if res is not None:
            gate_tests_add(tests, "filter_roi_gt0|B_F3|bmax=%s|date" % bm,
                           "B", "F3", "filter_roi", "date", res["filtered_roi_ci_date"],
                           {"beta_max": bm})
            gate_tests_add(tests, "filter_roi_gt0|B_F3|bmax=%s|gid" % bm,
                           "B", "F3", "filter_roi", "gid", res["filtered_roi_ci_gid"],
                           {"beta_max": bm})
            gate_tests_add(tests, "filter_diff_vs_baseline|B_F3|bmax=%s|date" % bm,
                           "B", "F3", "filter_diff", "date", res["diff_roi_ci_date"],
                           {"beta_max": bm})
            gate_tests_add(tests, "filter_diff_vs_baseline|B_F3|bmax=%s|gid" % bm,
                           "B", "F3", "filter_diff", "gid", res["diff_roi_ci_gid"],
                           {"beta_max": bm})

    # ---------------- Universe C ----------------
    log("loading Universe C (corr_legs Dec-2026 real asks) ...")
    uc = load_universe_c()
    audits["universe_C"] = {
        "rows": int(len(uc)),
        "by_sport": uc["sport"].value_counts().to_dict(),
        "by_family": uc["family"].value_counts().to_dict(),
        "by_side": uc["side"].value_counts().to_dict(),
        "by_band": uc["band"].value_counts().to_dict(),
        "date_min": uc["date"].min(), "date_max": uc["date"].max(),
        "n_candidates": int(uc["cand"].sum()),
        "flat_roi_all": float(uc["profit"].sum() / uc["cost"].sum()) if uc["cost"].sum() > 0 else None,
        "cand_roi": float(uc.loc[uc["cand"], "profit"].sum() / uc.loc[uc["cand"], "cost"].sum()) if uc["cand"].sum() > 0 else None,
    }
    uc_f3_filters = {}
    train_betas_a_f2 = beta_map_of(ua_cells["F2_train"])
    for bm in BETA_GRID:
        res = eval_filter(uc, train_betas_a_f2, bm, "F3_C")
        uc_f3_filters[str(bm)] = res
        if res is not None:
            gate_tests_add(tests, "filter_roi_gt0|C_F3|bmax=%s|date" % bm,
                           "C", "F3", "filter_roi", "date", res["filtered_roi_ci_date"],
                           {"beta_max": bm})
            gate_tests_add(tests, "filter_roi_gt0|C_F3|bmax=%s|gid" % bm,
                           "C", "F3", "filter_roi", "gid", res["filtered_roi_ci_gid"],
                           {"beta_max": bm})
            gate_tests_add(tests, "filter_diff_vs_baseline|C_F3|bmax=%s|date" % bm,
                           "C", "F3", "filter_diff", "date", res["diff_roi_ci_date"],
                           {"beta_max": bm})
            gate_tests_add(tests, "filter_diff_vs_baseline|C_F3|bmax=%s|gid" % bm,
                           "C", "F3", "filter_diff", "gid", res["diff_roi_ci_gid"],
                           {"beta_max": bm})

    # ---------------- Multiplicity ----------------
    log("multiplicity across", len(tests), "tests ...")
    pvals = [t["p"] if t["p"] is not None else np.nan for t in tests]
    q_bh, q_h = bh_holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_h):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    mult = {
        "n_tests": len(tests),
        "min_p": float(np.nanmin(pvals)) if np.isfinite(pvals).any() else None,
        "min_q_bh": float(np.nanmin(q_bh)) if np.isfinite(q_bh).any() else None,
        "min_q_holm": float(np.nanmin(q_h)) if np.isfinite(q_h).any() else None,
        "n_bh_sig": int(np.nansum(q_bh <= 0.05)) if np.isfinite(q_bh).any() else 0,
        "n_holm_sig": int(np.nansum(q_h <= 0.05)) if np.isfinite(q_h).any() else 0,
        "tests": tests,
    }
    tmap = {t["test"]: t for t in tests}

    # ---------------- Gates ----------------
    def filter_gate(universe, fold, bm):
        td = tmap.get("filter_roi_gt0|%s|%s|bmax=%s|date" % (universe, fold, bm))
        tg = tmap.get("filter_roi_gt0|%s|%s|bmax=%s|gid" % (universe, fold, bm))
        dd = tmap.get("filter_diff_vs_baseline|%s|%s|bmax=%s|date" % (universe, fold, bm))
        dg = tmap.get("filter_diff_vs_baseline|%s|%s|bmax=%s|gid" % (universe, fold, bm))
        def okpos(t):
            return bool(t and t["ci95"][0] is not None and t["ci95"][0] > 0 and t["q_bh"] is not None and t["q_bh"] <= 0.05)
        return {"roi_pos_date": okpos(td), "roi_pos_gid": okpos(tg),
                "diff_pos_date": okpos(dd), "diff_pos_gid": okpos(dg),
                "roi_pos_both": okpos(td) and okpos(tg),
                "diff_pos_both": okpos(dd) and okpos(dg),
                "roi_ci_date": td["ci95"] if td else [None, None],
                "roi_ci_gid": tg["ci95"] if tg else [None, None],
                "diff_ci_date": dd["ci95"] if dd else [None, None],
                "diff_ci_gid": dg["ci95"] if dg else [None, None],
                "q_bh_roi_date": td["q_bh"] if td else None,
                "q_bh_roi_gid": tg["q_bh"] if tg else None,
                "q_bh_diff_date": dd["q_bh"] if dd else None,
                "q_bh_diff_gid": dg["q_bh"] if dg else None}

    gate_filters = {}
    for bm in BETA_GRID:
        gate_filters[str(bm)] = {
            "F1": filter_gate("A", "F1", bm),
            "F2": filter_gate("A", "F2", bm),
        }
    # EDGE per prompt: positive post-fee ROI in both F1 & F2 with date and gid CI>0 and BH q<=0.05.
    edge_filter = {str(bm): bool(gate_filters[str(bm)]["F1"]["roi_pos_both"] and
                                 gate_filters[str(bm)]["F2"]["roi_pos_both"]) for bm in BETA_GRID}
    deployable_filter = {str(bm): bool(gate_filters[str(bm)]["F1"]["diff_pos_both"] and
                                       gate_filters[str(bm)]["F2"]["diff_pos_both"]) for bm in BETA_GRID}

    # Individual cell EDGE check across both folds (same cell positive ROI both folds both CIs, BH<=0.05)
    cell_edge_cells = []
    common_cells = set(ua_cells["F1_test"]) & set(ua_cells["F2_test"])
    for cell in sorted(common_cells):
        ok_folds = True
        detail = {}
        for fn in ["F1_test", "F2_test"]:
            td = tmap.get("cell_cand_roi_gt0|%s|%s|date" % (fn, cell))
            tg = tmap.get("cell_cand_roi_gt0|%s|%s|gid" % (fn, cell))
            ok = bool(td and tg and td["ci95"][0] is not None and tg["ci95"][0] is not None and
                      td["ci95"][0] > 0 and tg["ci95"][0] > 0 and
                      td["q_bh"] is not None and tg["q_bh"] is not None and
                      td["q_bh"] <= 0.05 and tg["q_bh"] <= 0.05)
            ok_folds = ok_folds and ok
            detail[fn] = {"est_roi": ua_cells[fn][cell].get("cand_roi"),
                          "ci_date": td["ci95"] if td else None, "ci_gid": tg["ci95"] if tg else None,
                          "q_bh_date": td["q_bh"] if td else None, "q_bh_gid": tg["q_bh"] if tg else None}
        if ok_folds:
            cell_edge_cells.append({"cell": cell, "detail": detail})
    edge_pass = bool(any(edge_filter.values()) or len(cell_edge_cells) > 0)
    deployable_pass = bool(any(deployable_filter.values()))
    if edge_pass:
        verdict = "EDGE"
    elif deployable_pass:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    gate_out = {
        "EDGE": edge_pass,
        "DEPLOYABLE_FIX": deployable_pass,
        "NO_EDGE": not (edge_pass or deployable_pass),
        "filter_by_beta_max": gate_filters,
        "edge_filter_by_beta_max": edge_filter,
        "deployable_filter_by_beta_max": deployable_filter,
        "cell_edge_cells": cell_edge_cells,
        "F3_A_filters": {k: (v and {"baseline_roi": v.get("baseline_roi"),
                                    "filtered_roi": v.get("filtered_roi"),
                                    "n": v.get("n"), "n_selected": v.get("n_selected"),
                                    "diff_roi": v.get("diff_roi"),
                                    "diff_ci_date": v.get("diff_roi_ci_date", {}).get("ci95"),
                                    "diff_ci_gid": v.get("diff_roi_ci_gid", {}).get("ci95")})
                          for k, v in ua_filters.items()} if False else None,
        "nil": None,
    }
    # tidy gate_out remove placeholder and build clean F3 gate summary
    gate_out.pop("nil", None)
    gate_out.pop("F3_A_filters", None)

    # best low-beta cells for report
    def top_cells(cells_dict, key="beta", n=15):
        rows = []
        for cell, st in cells_dict.items():
            if st.get(key) is None:
                continue
            rows.append({
                "cell": cell, "n": st["n"], "n_candidates": st["n_candidates"],
                "beta": st["beta"], "beta_pos": st["beta_pos"], "corr": st["corr"],
                "beta_ci_date": st["beta_ci_date"]["ci95"],
                "beta_ci_gid": st["beta_ci_gid"]["ci95"],
                "cand_roi": st["cand_roi"], "flat_roi_all": st["flat_roi_all"],
                "survival_ratio_candidates": st["survival_ratio_candidates"],
                "survival_ratio_e_book_pos": st["survival_ratio_e_book_pos"],
                "mean_e_book": st["mean_e_book"], "mean_m_ask": st["mean_m_ask"],
            })
        rows.sort(key=lambda r: (r["beta"] is None, r["beta"] if r["beta"] is not None else 9e9))
        return rows[:n]

    # ---------------- assemble ----------------
    result.update({
        "verdict": verdict,
        "gates": gate_out,
        "data_audit": audits,
        "fold_overall_A": fold_overall,
        "universe_A": {
            "cell_stats": ua_cells,
            "rank_stability": ua_rank,
            "filter_eval": ua_filters,
            "low_beta_cells_F2_train": top_cells(ua_cells.get("F2_train", {}), "beta", 20),
        },
        "universe_B": {
            "cell_stats": ub_cells,
            "rank_stability": ub_rank,
            "F3_filter_eval": ub_f3_filters,
        },
        "universe_C": {
            "audit": audits["universe_C"],
            "F3_filter_eval": uc_f3_filters,
        },
        "multiplicity": mult,
    })
    write_json(result, OUT_JSON)
    log("wrote JSON", OUT_JSON)

    # ---------------- Markdown report ----------------
    def pct(x):
        return "NA" if x is None else "%.2f%%" % (100.0 * x)

    def f4(x):
        return "NA" if x is None else "%.4f" % x

    def f6(x):
        return "NA" if x is None else "%.6f" % x

    def cistr(t):
        if not t or not t.get("ci95"):
            return "NA"
        lo, hi = t["ci95"]
        return "NA" if lo is None else "[%+.2f%%, %+.2f%%]" % (100 * lo, 100 * hi)

    L = []
    L.append("# FBQ-295 — Adverse-Selection Ask-Absorption Slope Mapping Across Sports, Markets, Sides & Regimes")
    L.append("")
    L.append("Generated: %s. Study: FBQ-295. **Verdict: %s**." % (result["generated"], verdict))
    L.append("")
    L.append("## 1. Hypothesis and design")
    L.append("")
    L.append("Hypothesis: structural market pockets exist where the ask-absorption slope `beta = cov(e_book, m_ask)/var(e_book)` is low (`<= 0.15`) while true model edge survives, so masking high-absorption regimes (`beta >= 0.40`) improves post-fee real-ask ROI. `e_book = p - fair`, `m_ask = ask - fair` (`p` = model probability, `fair` = book fair, `ask` = ask). Partition: sport x market_family x side x prob_band. Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.")
    L.append("")
    L.append("Three read-only universes are used because the prompt inputs have different available fields:")
    L.append("- **Universe A**: `fs_parlay_legs.parquet` (949,971 rows, 2023-24..2025-26). Historical `fair` and `ask` are present; model probability `p` is rebuilt with the frozen FBQ-220 deterministic prior (`prior_over` for NBA/NFL/NHL; `f_p_model` for NCAAB, already side-specific). Primary F1/F2 cell map, survival ratios, rank stability, and OOS low-absorption filter on the full historical universe.")
    L.append("- **Universe B**: FBQ-220 80-99% panel + frozen `fbq283_work/stage1_cache.npz` stacked `p_hat` (F1/F2/F3). Used for a consistent F1/F2/F3 absorption map and F3 zero-refit filter on the 5,055 real-ask legs. Historical book=fair; F3 book proxy=`p_prior=f_p_model` (FBQ-283 convention).")
    L.append("- **Universe C**: `corr_legs.parquet` (60,571 Dec-2026 real-ask legs with `sport, market, side, line, p, ask, hit`). No independent book-fair quote exists (forward `fair==ask` on 99.1% of rows), so `beta` is not identifiable here; used only for zero-refit F3 ROI sanity with F2-train cell betas from Universe A mapped by cell key.")
    L.append("")
    L.append("**Limitations.** Historical asks in Universe A are proxy/book asks, not executable Kalshi asks; Universe B/C F3 uses real Dec-2026 asks. F3 pairs with both YES and NO sides cover only 1,598 of 60,571 rows, so de-vigged fair reconstruction is not feasible. F3 beta is therefore reported only on Universe B (5,055 rows, p_prior in 80-99%). All Nov 28-29 rows excluded; zero gid overlap and strict chronology asserted in-script.")
    L.append("")
    L.append("## 2. Data audit")
    L.append("")
    L.append("| Universe | Rows | Candidates | Date range | Key composition |")
    L.append("|---|---|---|---|---|")
    ua = audits["universe_A"]
    L.append("| A historical | %d | %d | %s..%s | %s |" % (
        ua["rows"], ua["n_candidates"], ua["date_min"], ua["date_max"],
        ", ".join("%s=%d" % (k, v) for k, v in list(ua["by_sport"].items()))))
    ub_ = audits["universe_B"]["rows"]
    L.append("| B FBQ-220 frozen | %d | - | F1/F2/F3 | %s |" % (
        sum(ub_.values()), ", ".join("%s=%d" % (k, v) for k, v in ub_.items())))
    uc_ = audits["universe_C"]
    L.append("| C corr_legs F3 | %d | %d | %s..%s | %s |" % (
        uc_["rows"], uc_["n_candidates"], uc_["date_min"], uc_["date_max"],
        ", ".join("%s=%d" % (k, v) for k, v in list(uc_["by_sport"].items()))))
    L.append("")
    L.append("Universe A pooled diagnostic: beta=%s, beta_pos=%s, corr=%s. Universe C all-row flat ROI=%s, candidate ROI=%s." % (
        f4(ua["pooled_beta"]), f4(ua["pooled_beta_pos"]), f4(ua["pooled_corr"]),
        pct(uc_["flat_roi_all"]), pct(uc_["cand_roi"])))
    L.append("")
    L.append("Fold checks (Universe A):")
    L.append("")
    L.append("| Fold | Train seasons | Test season | n_train | n_test | gid overlap | train max date | test min date |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fc in audits["fold_checks_A"]:
        L.append("| %s | %s | %s | %d | %d | %d | %s | %s |" % (
            fc["fold"], ",".join(fc["train_seasons"]), fc["test_season"],
            fc["n_train"], fc["n_test"], fc["gid_overlap"],
            fc["train_max_date"], fc["test_min_date"]))
    L.append("")
    L.append("## 3. Pooled fold diagnostics (Universe A)")
    L.append("")
    L.append("| Split | n | n_cand | beta | corr | flat ROI all | candidate ROI | survival ratio all |")
    L.append("|---|---|---|---|---|---|---|---|")
    for nm in ["F1_train", "F1_test", "F2_train", "F2_test"]:
        fo = fold_overall[nm]
        L.append("| %s | %d | %d | %s | %s | %s | %s | %s |" % (
            nm, fo["n"], fo["n_candidates"], f4(fo["beta"]), f4(fo["corr"]),
            pct(fo["flat_roi_all"]), pct(fo["cand_roi"]), f4(fo["survival_ratio_all"])))
    L.append("")
    L.append("## 4. Cross-fold beta rank stability")
    L.append("")
    L.append("| Universe | Comparison | n cells | Spearman rho | Pearson r |")
    L.append("|---|---|---|---|---|")
    for key, r in list(ua_rank.items()):
        L.append("| A | %s | %d | %s | %s |" % (key, r["n_cells"], f4(r["spearman"]), f4(r["pearson"])))
    for key, r in list(ub_rank.items()):
        L.append("| B | %s | %d | %s | %s |" % (key, r["n_cells"], f4(r["spearman"]), f4(r["pearson"])))
    L.append("")
    L.append("## 5. Low-absorption regime filter — OOS F1/F2 (Universe A)")
    L.append("")
    L.append("Baseline trades all candidate legs (`p > ask + taker fee`). Filter keeps only cells whose **train-fold** beta <= `beta_max`.")
    L.append("")
    L.append("| Fold | beta_max | n_cand | n_sel | sel frac | baseline ROI | filtered ROI | diff ROI | diff CI date | diff CI gid | filtered CI date | filtered CI gid |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["F1", "F2"]:
        for bm in BETA_GRID:
            r = ua_filters[fn]["beta_max"].get(str(bm))
            if r is None:
                continue
            L.append("| %s | %.2f | %d | %d | %.3f | %s | %s | %s | %s | %s | %s | %s |" % (
                fn, bm, r["n"], r["n_selected"], r["selected_frac"],
                pct(r["baseline_roi"]), pct(r["filtered_roi"]), pct(r["diff_roi"]),
                cistr(r["diff_roi_ci_date"]), cistr(r["diff_roi_ci_gid"]),
                cistr(r["filtered_roi_ci_date"]), cistr(r["filtered_roi_ci_gid"])))
    L.append("")
    L.append("Gate table (BH q<=0.05 and both date/gid 95% CI > 0):")
    L.append("")
    L.append("| beta_max | F1 ROI>0 both | F2 ROI>0 both | F1 diff>0 both | F2 diff>0 both |")
    L.append("|---|---|---|---|---|")
    for bm in BETA_GRID:
        g = gate_filters[str(bm)]
        L.append("| %.2f | %s | %s | %s | %s |" % (
            bm, g["F1"]["roi_pos_both"], g["F2"]["roi_pos_both"],
            g["F1"]["diff_pos_both"], g["F2"]["diff_pos_both"]))
    L.append("")
    L.append("## 6. Lowest-beta cells (F2 train, Universe A)")
    L.append("")
    L.append("| Cell | n | n_cand | beta | beta_pos | corr | beta CI date | beta CI gid | cand ROI | survival (cand) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in result["universe_A"]["low_beta_cells_F2_train"]:
        L.append("| %s | %d | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            r["cell"], r["n"], r["n_candidates"], f4(r["beta"]), f4(r["beta_pos"]),
            f4(r["corr"]),
            "NA" if r["beta_ci_date"][0] is None else "[%+.4f, %+.4f]" % tuple(r["beta_ci_date"]),
            "NA" if r["beta_ci_gid"][0] is None else "[%+.4f, %+.4f]" % tuple(r["beta_ci_gid"]),
            pct(r["cand_roi"]), f4(r["survival_ratio_candidates"])))
    L.append("")
    L.append("## 7. Zero-refit F3 real-ask checks")
    L.append("")
    L.append("### Universe B (FBQ-220 5,055 real-ask panel, beta from F2 train)")
    L.append("")
    L.append("| beta_max | n_cand | n_sel | baseline ROI | filtered ROI | diff ROI | diff CI date | diff CI gid |")
    L.append("|---|---|---|---|---|---|---|---|")
    for bm in BETA_GRID:
        r = ub_f3_filters.get(str(bm))
        if r is None:
            continue
        L.append("| %.2f | %d | %d | %s | %s | %s | %s | %s |" % (
            bm, r["n"], r["n_selected"], pct(r["baseline_roi"]), pct(r["filtered_roi"]),
            pct(r["diff_roi"]), cistr(r["diff_roi_ci_date"]), cistr(r["diff_roi_ci_gid"])))
    L.append("")
    L.append("### Universe C (corr_legs 60,571 real-ask legs, beta from F2 train Universe A)")
    L.append("")
    L.append("| beta_max | n_cand | n_sel | baseline ROI | filtered ROI | diff ROI | diff CI date | diff CI gid |")
    L.append("|---|---|---|---|---|---|---|---|")
    for bm in BETA_GRID:
        r = uc_f3_filters.get(str(bm))
        if r is None:
            continue
        L.append("| %.2f | %d | %d | %s | %s | %s | %s | %s |" % (
            bm, r["n"], r["n_selected"], pct(r["baseline_roi"]), pct(r["filtered_roi"]),
            pct(r["diff_roi"]), cistr(r["diff_roi_ci_date"]), cistr(r["diff_roi_ci_gid"])))
    L.append("")
    L.append("Note: Universe C has no independent book fair; F3 beta cannot be estimated there, so the filter only maps F2-train cell betas by cell key.")
    L.append("")
    L.append("## 8. Multiple testing")
    L.append("")
    L.append("Full family: %d logged tests (cell candidate-ROI tests on F1/F2 test folds, filter ROI>0 tests, filter-vs-baseline paired improvement tests, plus F3 checks); min p=%s, min BH q=%s, min Holm q=%s; BH<=0.05 count=%d, Holm<=0.05 count=%d." % (
        mult["n_tests"], f4(mult["min_p"]), f4(mult["min_q_bh"]), f4(mult["min_q_holm"]),
        mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("")
    L.append("## 9. Gates and verdict")
    L.append("")
    L.append("- **EDGE** (positive post-fee ROI in both F1 & F2, both date+gid 95%% CI > 0, BH q<=0.05): %s." % edge_pass)
    L.append("- **DEPLOYABLE FIX** (OOS improvement over baseline on full test universe in both folds, both date+gid 95%% CI > 0, BH q<=0.05): %s." % deployable_pass)
    L.append("- **NO EDGE**: %s." % (not (edge_pass or deployable_pass)))
    L.append("- Individual cell EDGE hits: %d (%s)." % (len(cell_edge_cells), ", ".join(c["cell"] for c in cell_edge_cells[:10]) or "none"))
    L.append("- **Final verdict: %s**." % verdict)
    L.append("")
    L.append("Artifacts: `fbq295_adverse_selection_ask_absorption_slope_market_regime_map.py/.json/.md`. No raw prediction dumps retained; no SQLite opened; no bets/APIs/secrets/trading calls; no live processes touched.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log("wrote MD", OUT_MD)

    # ---------------- MASTER_FINDINGS 5 lines ----------------
    lines = []
    lines.append("## FBQ-295 — Adverse-selection ask-absorption slope map (2026-12-23): verdict=%s" % verdict)
    lines.append("1. Verdict **%s**; EDGE=%s, DEPLOYABLE_FIX=%s; full test family=%d tests, BH<=0.05=%d, Holm<=0.05=%d." % (
        verdict, edge_pass, deployable_pass, mult["n_tests"], mult["n_bh_sig"], mult["n_holm_sig"]))
    f1o = fold_overall["F1_test"]; f2o = fold_overall["F2_test"]
    lines.append("2. Universe A pooled: F1_test beta=%s corr=%s candROI=%s; F2_test beta=%s corr=%s candROI=%s; beta rank stability F1_test vs F2_test Spearman=%s (n=%d cells)." % (
        f4(f1o["beta"]), f4(f1o["corr"]), pct(f1o["cand_roi"]),
        f4(f2o["beta"]), f4(f2o["corr"]), pct(f2o["cand_roi"]),
        f4(ua_rank["F1_test_vs_F2_test"]["spearman"]), ua_rank["F1_test_vs_F2_test"]["n_cells"]))
    best_f1 = ua_filters["F1"]["beta_max"].get("0.25", {}); best_f2 = ua_filters["F2"]["beta_max"].get("0.25", {})
    lines.append("3. Filter beta_max=0.25 OOS F1: baseline ROI %s -> filtered ROI %s (diff %s, date CI %s, gid CI %s); F2: baseline %s -> filtered %s (diff %s, date CI %s, gid CI %s)." % (
        pct(best_f1.get("baseline_roi")), pct(best_f1.get("filtered_roi")), pct(best_f1.get("diff_roi")),
        cistr(best_f1.get("diff_roi_ci_date")), cistr(best_f1.get("diff_roi_ci_gid")),
        pct(best_f2.get("baseline_roi")), pct(best_f2.get("filtered_roi")), pct(best_f2.get("diff_roi")),
        cistr(best_f2.get("diff_roi_ci_date")), cistr(best_f2.get("diff_roi_ci_gid"))))
    f3b = ub_f3_filters.get("0.25") or {}; f3c = uc_f3_filters.get("0.25") or {}
    lines.append("4. F3 zero-refit beta_max=0.25: Universe B baseline ROI %s -> filtered %s (n_sel=%s); Universe C baseline ROI %s -> filtered %s (n_sel=%s); F3 beta rank F2_test vs F3 Spearman=%s." % (
        pct(f3b.get("baseline_roi")), pct(f3b.get("filtered_roi")), f3b.get("n_selected"),
        pct(f3c.get("baseline_roi")), pct(f3c.get("filtered_roi")), f3c.get("n_selected"),
        f4(ub_rank["F2_test_vs_F3"]["spearman"])))
    lines.append("5. Artifacts: `fbq295_adverse_selection_ask_absorption_slope_market_regime_map.py/.json/.md`; B=1000 date+gid CIs, exact taker/maker fees, full-family BH+Holm; no SQLite, no bets, no secrets, no live processes.")
    marker = "## FBQ-295 — Adverse-selection ask-absorption slope map"
    already = marker in open(MASTER).read() if os.path.exists(MASTER) else False
    if not already:
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines) + "\n")
        log("MASTER_FINDINGS appended")
    else:
        log("MASTER_FINDINGS already contains FBQ-295 block; skipped duplicate append")
    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60.0, 1))


if __name__ == "__main__":
    main()
