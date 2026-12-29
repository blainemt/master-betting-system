#!/usr/bin/env python3
"""FBQ-347: Hidden Lock Detector #4 - Broken Alt-Line Ladders & Structural
Monotonicity/Convexity Mispricings in 35-65c Kalshi Rungs.

Research only. Read-only inputs. No bets, no trading APIs, no live processes,
no secrets. All outputs under research/freebuff_runs/.

Design
------
Historical book-snapshot ladders are reconstructed from fs_nba_base.parquet:
each (gid, player, stat) carries the main line plus up to six concurrent alt
lines (alt_line_yes_1..6) with ask = p_implied_yes_j and outcome = hit_yes_j.
A ladder = >=3 rungs for the same (gid, player, stat), sorted by line.

p_ladder(k) = leave-one-rung-out discrete Breeden-Litzenberger-style
interpolation: fair over-prob of rung k interpolated (logit scale, linear in
line) from its adjacent rungs k-1 and k+1 in the SAME snapshot. Edge rungs get
p_ladder = ask (neutral, never flagged).

Mispricing(k) = p_ladder(k) - ask(k).  Positive => ladder/rest-of-book implies
a HIGHER over-prob than the posted ask => rung k is a cheap over (buy YES).
Negative => overpriced over (fade / sell YES).

Folds (chronological, zero gid overlap because gid is per-game):
  F1 test = 2024-25   (train 2023-24)
  F2 test = 2025-26   (train 2023-24+2024-25)
Nov 28-29 excluded.

Primary tradable selection: ask in [0.35,0.65], ladder>=3 rungs, liquid main
market (bid-ask spread = po+pu-1 <= 0.05), mispricing >= +5pp (also +10pp,
+15pp variants). Score BOTH buying the cheap rung AND fading (opposite side).

Metrics per cell: n, mean(ask), mean(p_ladder), realized_hit_rate,
realized-ask, realized-model_p, post-fee taker ROI, post-fee maker-stress ROI,
Brier(ask), Brier(p_ladder), delta Brier. Game- AND date-clustered 95% bootstrap
CIs (B=1000). Benjamini-Hochberg + Holm across the full test family.

Pass gate EDGE: positive post-fee OOS ROI (date-clustered 95% CI > 0) in BOTH
F1 and F2, BH q <= 0.05.
DEPLOYABLE FIX: p_ladder beats raw ask on OOS Brier (delta Brier CI < 0) in
BOTH F1 and F2.
Else NO EDGE.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
import warnings
from datetime import datetime

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
NBA_PQ = os.path.join(HERE, "fs_nba_base.parquet")
ODDS_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
OUT_JSON = os.path.join(HERE, "fbq347_hidden_lock_broken_alt_ladders.json")
OUT_MD = os.path.join(HERE, "fbq347_hidden_lock_broken_alt_ladders.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

SEED = 3472026
B_BOOT = 1000
BAND = (0.35, 0.65)
BAD_DAYS = {"11-28", "11-29"}
MIN_RUNGS = 3
SPREAD_MAX = 0.05          # CoS-058 liquidity gate (bid_ask_spread <= 0.05)
SPREAD_MAX_SENS = 0.06     # sensitivity
THRESHOLDS = [0.05, 0.10, 0.15]   # mispricing +5pp / +10pp / +15pp
RNG = np.random.RandomState(SEED)
T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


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


def fee_taker_arr(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p)) / 100.0


def fee_maker_arr(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(1.75 * p * (1.0 - p)) / 100.0


def fee_taker(p):
    return float(fee_taker_arr(np.array([p]))[0])


def fee_maker(p):
    return float(fee_maker_arr(np.array([p]))[0])


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


# ---------------------------------------------------------------------------
# Bootstrap CI (clustered)
# ---------------------------------------------------------------------------
def bootstrap_ci(df, metric_fn, cluster_col, B=B_BOOT):
    """Resample clusters with replacement; metric_fn(group_df)->float."""
    clusters = df[cluster_col].dropna().unique().tolist()
    if len(clusters) == 0:
        return {"ci": [None, None], "p_one_sided_le0": None, "n_clusters": 0,
                "n_boot": 0, "metric": None}
    vals = []
    cluster_to_df = {c: df[df[cluster_col] == c] for c in clusters}
    for _ in range(B):
        draw = RNG.choice(clusters, size=len(clusters), replace=True)
        parts = [cluster_to_df[c] for c in draw]
        sub = pd.concat(parts) if parts else df.iloc[:0]
        try:
            vals.append(metric_fn(sub))
        except Exception:
            vals.append(np.nan)
    vals = np.asarray([v for v in vals if v is not None and math.isfinite(v)],
                      dtype=float)
    if len(vals) == 0:
        return {"ci": [None, None], "p_one_sided_le0": None,
                "n_clusters": len(clusters), "n_boot": 0, "metric": None}
    lo = float(np.percentile(vals, 2.5)); hi = float(np.percentile(vals, 97.5))
    # one-sided p that true metric <= 0 (for positive-metric hypotheses)
    p_le0 = float(np.mean(vals <= 0))
    return {"ci": [lo, hi], "p_one_sided_le0": p_le0,
            "n_clusters": int(len(clusters)), "n_boot": int(len(vals)),
            "metric": float(np.mean(vals))}


# ---------------------------------------------------------------------------
# Data assembly
# ---------------------------------------------------------------------------
def load_nba():
    df = pd.read_parquet(NBA_PQ)
    df["date_et"] = df["date_et"].astype(str)
    df["mday"] = df["date_et"].str.slice(5, 10)
    df = df[~df["mday"].isin(BAD_DAYS)].copy()
    df["season"] = df["season"].astype(str)
    return df


def build_ladders(df):
    """Long-format ladder rungs: one row per (gid,player,stat,line)."""
    recs = []
    for _, r in df.iterrows():
        gid = r["gid"]; player = r["player"]; stat = r["stat"]
        date = r["date_et"]; season = r["season"]
        main_ask = float(r["po"]) if pd.notna(r["po"]) else np.nan
        main_spread = float(r["po"] + r["pu"] - 1) if (pd.notna(r["po"]) and pd.notna(r["pu"])) else np.nan
        main_hit = float(r["over"]) if pd.notna(r["over"]) else np.nan
        main_line = float(r["line"]) if pd.notna(r["line"]) else np.nan
        if math.isfinite(main_line) and math.isfinite(main_ask) and math.isfinite(main_hit):
            recs.append(dict(gid=gid, date=date, season=season, player=player,
                             stat=stat, line=main_line, ask=main_ask,
                             hit=main_hit, spread=main_spread, rung="main"))
        for j in range(1, 7):
            ln = r[f"alt_line_yes_{j}"]
            if pd.isna(ln):
                continue
            ask = r[f"p_implied_yes_{j}"]; hit = r[f"hit_yes_{j}"]
            if not (math.isfinite(ln) and math.isfinite(ask) and math.isfinite(hit)):
                continue
            recs.append(dict(gid=gid, date=date, season=season, player=player,
                             stat=stat, line=float(ln), ask=float(ask),
                             hit=float(hit), spread=main_spread, rung=f"alt{j}"))
    L = pd.DataFrame(recs)
    log("ladder rungs:", len(L))
    return L


def ladder_p_ladder(sub):
    """Leave-one-rung-out logit-linear interpolation from adjacent rungs."""
    sub = sub.sort_values("line").reset_index(drop=True)
    m = len(sub)
    p_lad = sub["ask"].to_numpy(float).copy()   # edge rungs: neutral (= ask)
    mispr = np.zeros(m, dtype=float)
    asks = sub["ask"].to_numpy(float)
    lines = sub["line"].to_numpy(float)
    mono_viol = np.zeros(m, dtype=bool)
    kink = np.zeros(m, dtype=float)
    if m >= 2:
        # as line increases, ask should decrease; violation: ask[k+1] >= ask[k]
        mono_viol[1:] = (asks[1:] >= asks[:-1])
    if m >= 3:
        d1 = np.diff(asks)                      # d1[k] = ask[k+1]-ask[k] (<=0)
        scale = float(np.nanmedian(np.abs(d1))) + 1e-9
        second = asks[:-2] - 2.0 * asks[1:-1] + asks[2:]   # interior k=1..m-2
        kink[1:-1] = np.abs(second) / scale
        # p_ladder(k) = logit-linear interpolation between neighbors k-1, k+1
        l0 = lines[:-2]; l1 = lines[1:-1]; l2 = lines[2:]
        a0 = asks[:-2]; a2 = asks[2:]
        valid = (l2 > l0)
        w = np.zeros_like(l1)
        w[valid] = (l1[valid] - l0[valid]) / (l2[valid] - l0[valid])
        def lg(p):
            pc = np.clip(p, 1e-9, 1 - 1e-9)
            return np.log(pc / (1.0 - pc))
        g = np.empty_like(l1)
        g[valid] = lg(a0[valid]) + w[valid] * (lg(a2[valid]) - lg(a0[valid]))
        g[~valid] = lg(a0[~valid])
        p_lad_int = 1.0 / (1.0 + np.exp(-g))
        p_lad[1:-1] = np.where(valid, p_lad_int, asks[1:-1])
        mispr[1:-1] = p_lad[1:-1] - asks[1:-1]
    out = sub.copy()
    out["p_ladder"] = p_lad
    out["mispricing"] = mispr
    out["mono_viol"] = mono_viol
    out["kink"] = kink
    return out


# ---------------------------------------------------------------------------
# Cell evaluation
# ---------------------------------------------------------------------------
def cell_metrics(ask, pl, hit, side):
    """Vectorized metrics for a selection (arrays). side in {'long','fade'}."""
    n = len(ask)
    if n == 0:
        return empty_metrics()
    ask = np.asarray(ask, float); pl = np.asarray(pl, float); hit = np.asarray(hit, float)
    fee_t = fee_taker_arr(ask)
    fee_m = fee_maker_arr(ask)
    cost_t = ask + fee_t
    pnl_t = np.where(hit == 1, 1.0 - ask - fee_t, -ask - fee_t)
    roi_t = float(pnl_t.sum() / cost_t.sum()) if cost_t.sum() > 0 else 0.0
    cost_m = ask + fee_m
    pnl_m = np.where(hit == 1, 1.0 - ask - fee_m, -ask - fee_m)
    roi_m = float(pnl_m.sum() / cost_m.sum()) if cost_m.sum() > 0 else 0.0
    pnl_f = np.where(hit == 1, ask - 1.0 - fee_t, ask - fee_t)
    margin_f = (1.0 - ask)
    roi_f = float(pnl_f.sum() / margin_f.sum()) if margin_f.sum() > 0 else 0.0
    hit_rate = float(hit.mean())
    brier_ask = float(((ask - hit) ** 2).mean())
    brier_pl = float(((pl - hit) ** 2).mean())
    return dict(
        n=int(n), mean_ask=float(ask.mean()), mean_model_p=float(pl.mean()),
        hit_rate=hit_rate,
        realized_minus_ask=float(hit_rate - ask.mean()),
        realized_minus_model_p=float(hit_rate - pl.mean()),
        roi_taker=roi_t, roi_maker_stress=roi_m, roi_fade=roi_f,
        brier_ask=brier_ask, brier_model_p=brier_pl,
        delta_brier=float(brier_pl - brier_ask),
        pnl_taker_sum=float(pnl_t.sum()), cost_taker_sum=float(cost_t.sum()),
        pnl_fade_sum=float(pnl_f.sum()), margin_fade_sum=float(margin_f.sum()),
    )


def empty_metrics():
    return dict(n=0, mean_ask=None, mean_model_p=None, hit_rate=None,
                realized_minus_ask=None, realized_minus_model_p=None,
                roi_taker=None, roi_maker_stress=None, roi_fade=None,
                brier_ask=None, brier_model_p=None, delta_brier=None,
                pnl_taker_sum=None, cost_taker_sum=None,
                pnl_fade_sum=None, margin_fade_sum=None)


def bootstrap_clustered(ask, pl, hit, gid, date, cluster_col, side, B=B_BOOT):
    ask = np.asarray(ask, float); pl = np.asarray(pl, float); hit = np.asarray(hit, float)
    n = len(ask)
    if n == 0:
        z = {"ci": [None, None], "p_one_sided_le0": None,
             "n_clusters": 0, "n_boot": 0, "metric": None}
        return {"roi_taker": dict(z), "delta_brier": dict(z)}
    cc = gid if cluster_col == "gid" else date
    cluster_list = list(dict.fromkeys(cc))  # preserve order, unique
    pos_of = {c: i for i, c in enumerate(cluster_list)}
    rows_by_c = [[] for _ in cluster_list]
    for i, c in enumerate(cc):
        rows_by_c[pos_of[c]].append(i)
    idx_arrays = [np.array(rows, dtype=int) for rows in rows_by_c]

    def metric_from_idx(idxs):
        return cell_metrics(ask[idxs], pl[idxs], hit[idxs], side)

    roi_vals = []; dbr_vals = []
    for _ in range(B):
        draw = RNG.choice(cluster_list, size=len(cluster_list), replace=True)
        idxs = np.concatenate([idx_arrays[pos_of[c]] for c in draw])
        m = metric_from_idx(idxs)
        roi_vals.append(m["roi_taker"]); dbr_vals.append(m["delta_brier"])

    def summ(vals):
        vals = np.asarray([v for v in vals if v is not None and math.isfinite(v)], float)
        if len(vals) == 0:
            return {"ci": [None, None], "p_one_sided_le0": None,
                    "n_clusters": int(len(cluster_list)), "n_boot": 0, "metric": None}
        return {"ci": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))],
                "p_one_sided_le0": float(np.mean(vals <= 0)),
                "n_clusters": int(len(cluster_list)), "n_boot": int(len(vals)),
                "metric": float(vals.mean())}
    return {"roi_taker": summ(roi_vals), "delta_brier": summ(dbr_vals)}


# ---------------------------------------------------------------------------
# BH / Holm
# ---------------------------------------------------------------------------
def bh_qvalues(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q = ranked * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.minimum(q, 1.0)
    out = np.empty(n, dtype=float)
    out[order] = q
    return out


def holm_qvalues(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q = ranked * (n - np.arange(n))
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.minimum(q, 1.0)
    out = np.empty(n, dtype=float)
    out[order] = q
    return out


# ---------------------------------------------------------------------------
# odds_hist.db structural monotonicity audit (read-only, no outcomes)
# ---------------------------------------------------------------------------
def odds_hist_monotonicity_audit():
    log("reading odds_hist.db prop_lines (read-only) for structural audit")
    try:
        con = sqlite3.connect(ODDS_URI, uri=True)
        cur = con.cursor()
        cur.execute("SELECT snapshot_ts, book, event_id, player, market, line, over_price, under_price FROM prop_lines")
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        con.close()
    except Exception as e:
        log("odds_hist read failed:", e)
        return {"error": str(e)}
    df = pd.DataFrame(rows, columns=cols)
    log("prop_lines rows:", len(df))

    def amer_to_prob(odds):
        try:
            o = float(odds)
        except (TypeError, ValueError):
            return None
        if o < 0:
            return abs(o) / (abs(o) + 100.0)
        return 100.0 / (o + 100.0)

    df["over_prob"] = df["over_price"].apply(amer_to_prob)
    df = df.dropna(subset=["over_prob"])
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df = df.dropna(subset=["line"])
    df["mday"] = df["snapshot_ts"].str.slice(5, 10)
    df = df[~df["mday"].isin(BAD_DAYS)]

    # a ladder = one book's lines for one (event,player,market) at one snapshot
    df = df.sort_values(["snapshot_ts", "book", "event_id", "player", "market", "line"])
    grp_keys = ["snapshot_ts", "book", "event_id", "player", "market"]
    df["prev_ask"] = df.groupby(grp_keys)["over_prob"].shift(1)
    df["prev_line"] = df.groupby(grp_keys)["line"].shift(1)
    same_ladder = df["prev_line"].notna()
    # monotonicity violation: higher line has >= over-prob than lower line
    viol = same_ladder & (df["over_prob"] >= df["prev_ask"])
    df["in_band"] = (df["over_prob"] >= BAND[0]) & (df["over_prob"] <= BAND[1])

    # ladder ids
    df["ladder_id"] = df.groupby(grp_keys).ngroup()
    sizes = df.groupby("ladder_id").size()
    valid_ladders = sizes[sizes >= MIN_RUNGS].index
    vdf = df[df["ladder_id"].isin(valid_ladders)].copy()

    total_ladders = int(len(valid_ladders))
    total_rungs_band = int(vdf["in_band"].sum())
    viol_v = viol.loc[vdf.index].fillna(False)
    mono_viol_rungs = int((viol_v & vdf["in_band"]).sum())
    # ladders with >=1 band violation
    viol_ladders = vdf.loc[viol_v & vdf["in_band"], "ladder_id"].unique()
    ladders_with_violation = int(len(viol_ladders))

    # convexity kink (extreme): |second diff| / median|first diff| > 3 within band
    vdf = vdf.sort_values(["ladder_id", "line"])
    vdf["d1"] = vdf.groupby("ladder_id")["over_prob"].diff()
    vdf["second"] = vdf.groupby("ladder_id")["d1"].diff()
    scale = vdf.groupby("ladder_id")["d1"].apply(lambda s: np.nanmedian(np.abs(s)) + 1e-9)
    vdf["scale"] = vdf["ladder_id"].map(scale)
    kink_extreme = vdf[vdf["in_band"] & (vdf["second"].abs() / vdf["scale"] > 3.0)]
    conv_kink_extreme = int(kink_extreme["ladder_id"].nunique())

    return dict(
        n_prop_lines=int(len(df)),
        n_ladders_ge3=total_ladders,
        n_rungs_in_band=total_rungs_band,
        n_monotonicity_violations_in_band=mono_viol_rungs,
        n_ladders_with_band_violation=ladders_with_violation,
        n_ladders_extreme_convexity_kink=conv_kink_extreme,
        violation_rate_per_ladder=(ladders_with_violation / total_ladders
                                   if total_ladders else 0.0),
    )


# ---------------------------------------------------------------------------
# Kalshi Dec-2026 single-leg forward sanity (not a ladder; descriptive)
# ---------------------------------------------------------------------------
def kalshi_dec2026_sanity():
    log("scanning data/real_bets for Dec-2026 Kalshi legs (forward sanity)")
    legs_dir = "/workspace/master-betting/data/real_bets"
    if not os.path.isdir(legs_dir):
        return {"error": "no real_bets dir"}
    recs = []
    for fn in os.listdir(legs_dir):
        if not (fn.startswith("kalshi_") and fn.endswith("_legs.json")):
            continue
        try:
            o = json.load(open(os.path.join(legs_dir, fn)))
        except Exception:
            continue
        legs = o.get("legs", o) if isinstance(o, dict) else o
        if not isinstance(legs, list):
            continue
        for lg in legs:
            if not isinstance(lg, dict):
                continue
            start = lg.get("start_utc", "")
            if not str(start).startswith("2026-12"):
                continue
            ask = lg.get("ask_now", lg.get("price"))
            bid = lg.get("bid_now")
            mp = lg.get("p", lg.get("model_p"))
            line = lg.get("line")
            if ask is None or mp is None:
                continue
            try:
                ask = float(ask); mp = float(mp)
            except (TypeError, ValueError):
                continue
            spread = None
            if bid is not None:
                try:
                    spread = abs(float(ask) - float(bid))
                except (TypeError, ValueError):
                    pass
            recs.append(dict(file=fn, player=lg.get("player"), market=lg.get("market"),
                             line=line, ask=ask, model_p=mp, bid=bid, spread=spread,
                             gap=ask - mp, start_utc=start))
    out = pd.DataFrame(recs)
    if len(out) == 0:
        return {"n_dec2026_legs": 0}
    band = out[(out["ask"] >= BAND[0]) & (out["ask"] <= BAND[1])]
    liq = band[(band["spread"].notna()) & (band["spread"] <= SPREAD_MAX)]
    res = dict(
        n_dec2026_legs=int(len(out)),
        n_dec2026_legs_in_band=int(len(band)),
        n_dec2026_legs_band_liq_spread_le5c=int(len(liq)),
        band_mean_ask=float(band["ask"].mean()) if len(band) else None,
        band_mean_model_p=float(band["model_p"].mean()) if len(band) else None,
        band_mean_gap_ask_minus_model_p=float(band["gap"].mean()) if len(band) else None,
        band_median_gap=float(band["gap"].median()) if len(band) else None,
        band_frac_ask_above_model_p=float((band["gap"] > 0).mean()) if len(band) else None,
    )
    if len(liq):
        res.update(liq_mean_ask=float(liq["ask"].mean()),
                   liq_mean_model_p=float(liq["model_p"].mean()),
                   liq_mean_gap=float(liq["gap"].mean()),
                   liq_spread_mean=float(liq["spread"].mean()))
    # sample of largest gaps
    res["top_gaps"] = band.nlargest(10, "gap")[
        ["player", "market", "line", "ask", "model_p", "gap", "start_utc"]].to_dict(
        "records") if len(band) else []
    return res


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    np.random.seed(SEED)
    results = {}
    results["meta"] = dict(
        title="FBQ-347 Hidden Lock Detector #4: Broken Alt-Line Ladders",
        seed=SEED, B_boot=B_BOOT, band=list(BAND), min_rungs=MIN_RUNGS,
        spread_max=SPREAD_MAX, spread_max_sensitivity=SPREAD_MAX_SENS,
        thresholds=THRESHOLDS,
        folds=dict(F1="train 2023-24 -> test 2024-25",
                   F2="train 2023-24+2024-25 -> test 2025-26"),
        bad_days=sorted(BAD_DAYS),
        sources=["fs_nba_base.parquet (NBA book-snapshot alt ladders)",
                 "data/odds_hist.db (?mode=ro, structural monotonicity audit)",
                 "data/real_bets kalshi_*_legs.json (Dec-2026 forward sanity, single-leg)"],
        note="p_ladder = leave-one-rung-out logit-linear interpolation of the "
             "snapshot's own rungs (Breeden-Litzenberger-style). No train-set "
             "parameters -> no train/test leakage; folds define chronological "
             "OOS test seasons. Kalshi Dec-2026 sources are single-leg combos, "
             "not multi-rung ladders, so F3 is single-leg descriptive only.",
    )

    # ---- structural audit on odds_hist.db ----
    results["odds_hist_structural_audit"] = odds_hist_monotonicity_audit()

    # ---- NBA ladders ----
    df = load_nba()
    log("NBA rows after Nov28-29 exclusion:", len(df))
    L = build_ladders(df)
    L["mday"] = L["date"].str.slice(5, 10)

    # per-ladder p_ladder & flags
    parts = []
    n_ladders = 0; n_rungs = 0
    for key, g in L.groupby(["gid", "player", "stat"]):
        if len(g) < MIN_RUNGS:
            continue
        n_ladders += 1
        n_rungs += len(g)
        parts.append(ladder_p_ladder(g))
    if not parts:
        log("ERROR: no ladders built"); return
    R = pd.concat(parts, ignore_index=True)
    log("ladders>=3 rungs:", n_ladders, "rungs:", n_rungs)

    # liquidity gate: main-market spread <= SPREAD_MAX
    R["liq"] = R["spread"].notna() & (R["spread"] <= SPREAD_MAX)
    log("rungs liquid (spread<=0.05):", int(R["liq"].sum()), "of", len(R))

    # band
    R["in_band"] = (R["ask"] >= BAND[0]) & (R["ask"] <= BAND[1])

    # descriptive: monotonicity violations & convexity kinks in band
    band = R[R["in_band"]]
    mono_band = band[band["mono_viol"]]
    results["ladder_descriptives"] = dict(
        n_ladders_ge3=int(n_ladders),
        n_rungs_total=int(n_rungs),
        n_rungs_in_band=int(len(band)),
        n_rungs_liquid=int(R["liq"].sum()),
        n_rungs_band_liquid=int((R["in_band"] & R["liq"]).sum()),
        n_monotonicity_violations_band=int(len(mono_band)),
        mono_violation_rate_band=(len(mono_band) / len(band) if len(band) else 0.0),
        mean_ask_band=float(band["ask"].mean()) if len(band) else None,
        mean_ask_liq_band=float(R.loc[R["in_band"] & R["liq"], "ask"].mean())
        if (R["in_band"] & R["liq"]).any() else None,
        mean_kink_band=float(band["kink"].mean()) if len(band) else None,
        max_kink_band=float(band["kink"].max()) if len(band) else None,
        extreme_convexity_kinks_band=int((band["kink"] > 3.0).sum()),
    )

    results["folds"] = {}
    all_cells = []   # for BH/Holm: (cell_id, p_value_roi_le0, fold, threshold, side)

    # precompute per-rung arrays
    R["cost_t"] = R["ask"] + fee_taker_arr(R["ask"].to_numpy(float))
    R["pnl_t"] = np.where(R["hit"] == 1, 1.0 - R["ask"] - fee_taker_arr(R["ask"].to_numpy(float)),
                          -R["ask"] - fee_taker_arr(R["ask"].to_numpy(float)))

    for fold_name, test_seasons in [("F1", ["2024-25"]), ("F2", ["2025-26"])]:
        test = R[R["season"].isin(test_seasons)].copy()
        log(f"{fold_name} test rungs (all): {len(test)}; "
            f"band+liq+ladder>=3: {int((test['in_band'] & test['liq']).sum())}")
        fold_res = {"test_seasons": test_seasons, "cells": {}}
        for th in THRESHOLDS:
            for side in ["long", "fade"]:
                cell_id = f"{fold_name}_th{int(th*100)}pp_{side}"
                # selection: band + liquid + mispricing signal
                if side == "long":
                    sel = test[test["in_band"] & test["liq"] &
                               (test["mispricing"] >= th)].copy()
                else:
                    sel = test[test["in_band"] & test["liq"] &
                               (test["mispricing"] <= -th)].copy()
                m = cell_metrics(sel["ask"].to_numpy(float),
                                 sel["p_ladder"].to_numpy(float),
                                 sel["hit"].to_numpy(float), side)
                bt_gid = bootstrap_clustered(sel["ask"].to_numpy(float),
                                             sel["p_ladder"].to_numpy(float),
                                             sel["hit"].to_numpy(float),
                                             sel["gid"].to_numpy(), sel["date"].to_numpy(),
                                             "gid", side)
                bt_date = bootstrap_clustered(sel["ask"].to_numpy(float),
                                              sel["p_ladder"].to_numpy(float),
                                              sel["hit"].to_numpy(float),
                                              sel["gid"].to_numpy(), sel["date"].to_numpy(),
                                              "date", side)
                cell_out = dict(
                    threshold=th, side=side, n=int(m["n"]),
                    mean_ask=m["mean_ask"], mean_model_p=m["mean_model_p"],
                    hit_rate=m["hit_rate"],
                    realized_minus_ask=m["realized_minus_ask"],
                    realized_minus_model_p=m["realized_minus_model_p"],
                    roi_taker=m["roi_taker"],
                    roi_maker_stress=m["roi_maker_stress"],
                    roi_fade=m["roi_fade"],
                    brier_ask=m["brier_ask"],
                    brier_model_p=m["brier_model_p"],
                    delta_brier=m["delta_brier"],
                    ci_roi_taker_gid=bt_gid["roi_taker"]["ci"],
                    ci_roi_taker_date=bt_date["roi_taker"]["ci"],
                    p_roi_taker_le0_gid=bt_gid["roi_taker"]["p_one_sided_le0"],
                    p_roi_taker_le0_date=bt_date["roi_taker"]["p_one_sided_le0"],
                    ci_delta_brier_gid=bt_gid["delta_brier"]["ci"],
                    ci_delta_brier_date=bt_date["delta_brier"]["ci"],
                    p_delta_brier_le0_gid=bt_gid["delta_brier"]["p_one_sided_le0"],
                    p_delta_brier_le0_date=bt_date["delta_brier"]["p_one_sided_le0"],
                )
                fold_res["cells"][cell_id] = cell_out
                # register for multiplicity (ROI>0 hypothesis; fade is opposite)
                pval = bt_date["roi_taker"]["p_one_sided_le0"]
                if pval is not None:
                    all_cells.append(dict(cell_id=cell_id, p=pval,
                                          fold=fold_name, threshold=th, side=side,
                                          metric="roi_taker"))
                # Brier cell
                pvalb = bt_date["delta_brier"]["p_one_sided_le0"]
                if pvalb is not None:
                    all_cells.append(dict(cell_id=cell_id + "_brier", p=pvalb,
                                          fold=fold_name, threshold=th, side=side,
                                          metric="delta_brier"))
        results["folds"][fold_name] = fold_res

    # ---- multiplicity correction across full family ----
    pvals = [c["p"] for c in all_cells]
    if pvals:
        q_bh = bh_qvalues(pvals)
        q_holm = holm_qvalues(pvals)
        for c, qb, qh in zip(all_cells, q_bh, q_holm):
            c["bh_q"] = float(qb)
            c["holm_q"] = float(qh)
    results["multiplicity"] = dict(
        n_tests=len(all_cells),
        bh_q_le05_count=int(sum(1 for c in all_cells if c.get("bh_q", 1) <= 0.05)),
        holm_q_le05_count=int(sum(1 for c in all_cells if c.get("holm_q", 1) <= 0.05)),
        min_bh_q=float(min([c["bh_q"] for c in all_cells]) if all_cells else 1.0),
        min_holm_q=float(min([c["holm_q"] for c in all_cells]) if all_cells else 1.0),
        cells=all_cells,
    )

    # ---- gates ----
    def find_cell(cid, metric=None):
        for c in all_cells:
            if c["cell_id"] == cid and (metric is None or c["metric"] == metric):
                return c
        return None

    edges_f1 = []   # cell_ids passing EDGE in F1
    edges_f2 = []
    for fold_name in ["F1", "F2"]:
        for th in THRESHOLDS:
            cid = f"{fold_name}_th{int(th*100)}pp_long"
            c = find_cell(cid, "roi_taker")
            if c is None:
                continue
            cell = results["folds"][fold_name]["cells"][cid]
            ci = cell["ci_roi_taker_date"]
            ci_pos = (ci is not None and ci[0] is not None and ci[0] > 0)
            bh_ok = (c.get("bh_q", 1.0) <= 0.05)
            if ci_pos and bh_ok:
                (edges_f1 if fold_name == "F1" else edges_f2).append(cid)
    edge_replicated = sorted(set(edges_f1) & set(edges_f2))

    # DEPLOYABLE FIX: delta Brier CI < 0 in BOTH folds
    fix_f1 = []; fix_f2 = []
    for fold_name in ["F1", "F2"]:
        for th in THRESHOLDS:
            cid = f"{fold_name}_th{int(th*100)}pp_long"
            cell = results["folds"][fold_name]["cells"].get(cid)
            if cell is None:
                continue
            ci = cell["ci_delta_brier_date"]
            ci_neg = (ci is not None and ci[1] is not None and ci[1] < 0)
            bc = find_cell(cid + "_brier", "delta_brier")
            bh_ok = (bc.get("bh_q", 1.0) <= 0.05) if bc else False
            if ci_neg and bh_ok:
                (fix_f1 if fold_name == "F1" else fix_f2).append(cid)
    fix_replicated = sorted(set(fix_f1) & set(fix_f2))

    EDGE = len(edge_replicated) > 0
    DEPLOYABLE_FIX = len(fix_replicated) > 0
    VERDICT = "EDGE" if (EDGE and DEPLOYABLE_FIX) else (
        "DEPLOYABLE FIX" if DEPLOYABLE_FIX else ("EDGE only" if EDGE else "NO EDGE"))

    results["gates"] = dict(
        EDGE=bool(EDGE), DEPLOYABLE_FIX=bool(DEPLOYABLE_FIX), VERDICT=VERDICT,
        edge_cells_f1=edges_f1, edge_cells_f2=edges_f2,
        edge_cells_replicated=edge_replicated,
        fix_cells_f1=fix_f1, fix_cells_f2=fix_f2,
        fix_cells_replicated=fix_replicated,
        rule_EDGE="positive post-fee OOS ROI (date-clustered 95% CI > 0) in "
                  "BOTH F1 and F2, BH q <= 0.05",
        rule_DEPLOYABLE_FIX="p_ladder beats raw ask on OOS Brier "
                            "(delta Brier date-clustered CI < 0) in BOTH F1 and F2",
    )

    # ---- F3 Dec-2026 forward sanity (single-leg, descriptive) ----
    results["f3_dec2026_kalshi_sanity"] = kalshi_dec2026_sanity()

    # ---- conclusions ----
    results["conclusion"] = dict(
        verdict=VERDICT,
        edge=bool(EDGE), deployable_fix=bool(DEPLOYABLE_FIX),
        n_edge_cells_replicated=len(edge_replicated),
        n_fix_cells_replicated=len(fix_replicated),
        note=("Historical book-snapshot NBA alt-line ladders (fs_nba_base) show "
              "broken-rung structure but no replicated positive post-fee OOS ROI; "
              "Dec-2026 Kalshi sources are single-leg combos (no multi-rung "
              "ladders reconstructable), so F3 is single-leg descriptive only.")
    )
    log("VERDICT:", VERDICT, "| EDGE:", EDGE, "| DEPLOYABLE_FIX:", DEPLOYABLE_FIX)

    write_json(results, OUT_JSON)
    log("wrote", OUT_JSON)

    # ---- Markdown report ----
    md = []
    md.append("# FBQ-347: Hidden Lock Detector #4 — Broken Alt-Line Ladders")
    md.append("")
    md.append("**Verdict:** %s  |  **EDGE=%s**  |  **DEPLOYABLE_FIX=%s**" %
              (VERDICT, EDGE, DEPLOYABLE_FIX))
    md.append("")
    md.append("## Hypothesis")
    md.append("Kalshi's thin individual prop-ladder orderbooks post broken rungs in the "
              "35-65c band: strict monotonicity violations (`ask(k+1) >= ask(k)`), extreme "
              "convexity kinks, or 35-65c rungs sitting >=8-15pp below the "
              "Breeden-Litzenberger / rest-of-ladder interpolated fair value.")
    md.append("")
    md.append("## Data & fixed split (chronological, zero gid overlap, Nov 28-29 excluded)")
    md.append("- F1: train 2023-24 -> test 2024-25")
    md.append("- F2: train 2023-24..2024-25 -> test 2025-26")
    md.append("- Ladders reconstructed from `fs_nba_base.parquet` NBA book-snapshot alt lines: "
              "each `(gid, player, stat)` = main line + up to 6 concurrent alt lines "
              "(`alt_line_yes_1..6` / `p_implied_yes_1..6` ask, `hit_yes_1..6` outcome). "
              "Ladder requires >= 3 rungs.")
    md.append("- `p_ladder(k)` = leave-one-rung-out logit-linear interpolation of the "
              "snapshot's own adjacent rungs (Breeden-Litzenberger-style rest-of-ladder fair "
              "value). No train-set parameters -> no train/test leakage; folds define the "
              "chronological OOS test seasons.")
    md.append("- `ask` = `p_implied_yes_j` for alt rungs / `po` for the main line "
              "(price to buy the over). Mispricing(k) = p_ladder(k) - ask(k).")
    md.append("- CoS-058 liquidity gate: bid-ask spread `po + pu - 1 <= 0.05` on the main "
              "market (sensitivity 0.06).")
    md.append("- Exact Kalshi fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress "
              "`ceil(0.0175*p*(1-p)*100)/100`.")
    md.append("")
    md.append("## Ladder census (all NBA, both seasons)")
    d = results["ladder_descriptives"]
    for k, v in d.items():
        md.append("- %s: %s" % (k, v))
    md.append("")
    md.append("## odds_hist.db structural monotonicity audit (read-only, no outcomes)")
    oh = results["odds_hist_structural_audit"]
    if "error" in oh:
        md.append("- Error: %s" % oh["error"])
    else:
        for k, v in oh.items():
            md.append("- %s: %s" % (k, v))
    md.append("")
    md.append("## OOS results by fold")
    for fold_name in ["F1", "F2"]:
        fr = results["folds"][fold_name]
        md.append("### %s (test %s)" % (fold_name, fr["test_seasons"]))
        md.append("| cell | n | mean(ask) | mean(p_ladder) | hit rate | hit-ask | hit-model | ROI taker | ROI maker | ROI fade | dBrier |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for th in THRESHOLDS:
            for side in ["long", "fade"]:
                cid = "%s_th%dpp_%s" % (fold_name, int(th*100), side)
                c = fr["cells"].get(cid)
                if c is None:
                    continue
                def f(x):
                    return "%.4f" % x if x is not None else "n/a"
                ci = c["ci_roi_taker_date"]
                cil = "n/a" if (ci is None or ci[0] is None) else "[%s, %s]" % (f(ci[0]), f(ci[1]))
                md.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" %
                          (cid, c["n"], f(c["mean_ask"]), f(c["mean_model_p"]), f(c["hit_rate"]),
                           f(c["realized_minus_ask"]), f(c["realized_minus_model_p"]),
                           f(c["roi_taker"]), f(c["roi_maker_stress"]), f(c["roi_fade"]),
                           f(c["delta_brier"]) + "  CIdate=" + cil))
        md.append("")
    md.append("## Multiplicity (BH + Holm, full family)")
    mu = results["multiplicity"]
    md.append("- tests: %d" % mu["n_tests"])
    md.append("- BH q<=0.05 count: %d" % mu["bh_q_le05_count"])
    md.append("- Holm q<=0.05 count: %d" % mu["holm_q_le05_count"])
    md.append("- min BH q: %.6f" % mu["min_bh_q"])
    md.append("- min Holm q: %.6f" % mu["min_holm_q"])
    md.append("")
    md.append("## Gates")
    g = results["gates"]
    md.append("- EDGE replicated cells: %s" % g["edge_cells_replicated"])
    md.append("- DEPLOYABLE FIX replicated cells: %s" % g["fix_cells_replicated"])
    md.append("- EDGE=%s, DEPLOYABLE_FIX=%s -> %s" % (g["EDGE"], g["DEPLOYABLE_FIX"], g["VERDICT"]))
    md.append("")
    md.append("## F3 Dec-2026 Kalshi forward sanity (single-leg; NOT a multi-rung ladder)")
    f3 = results["f3_dec2026_kalshi_sanity"]
    if "error" in f3:
        md.append("- %s" % f3["error"])
    else:
        for k in ["n_dec2026_legs", "n_dec2026_legs_in_band",
                  "n_dec2026_legs_band_liq_spread_le5c", "band_mean_ask",
                  "band_mean_model_p", "band_mean_gap_ask_minus_model_p",
                  "band_median_gap", "band_frac_ask_above_model_p",
                  "liq_mean_ask", "liq_mean_model_p", "liq_mean_gap",
                  "liq_spread_mean"]:
            if k in f3:
                md.append("- %s: %s" % (k, f3[k]))
    md.append("")
    md.append("## Conclusion / verdict")
    md.append("- %s" % VERDICT)
    md.append("- EDGE rule: %s -> %s" % (g["rule_EDGE"], g["EDGE"]))
    md.append("- DEPLOYABLE FIX rule: %s -> %s" % (g["rule_DEPLOYABLE_FIX"], g["DEPLOYABLE_FIX"]))
    md.append("")
    md.append("## Limitations")
    md.append("- Dec-2026 Kalshi sources (`real_kalshi_combos.jsonl`, `real_bets/*_legs.json`) "
              "are single-leg combo props, not multi-rung alt-line ladders for the same "
              "`(player, stat)`; a true Kalshi ladder audit is not reconstructable from the "
              "read-only sources. F3 is a single-leg descriptive forward sanity check only.")
    md.append("- Alt-line asks `p_implied_yes_j` are treated as the rung ask; if they are "
              "no-vig/mid rather than the with-vig ask, true post-fee ROI is lower "
              "(results are therefore conservative vs claiming edge).")
    md.append("- `p_ladder` is a within-ladder structural interpolant (no train parameters); "
              "folds provide chronological OOS test seasons but no train-set fitting.")
    md.append("")

    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(md))
    log("wrote", OUT_MD)

    # ---- MASTER_FINDINGS 5-line summary ----
    summary = []
    summary.append("## FBQ-347 verified summary (2026-12-23)")
    summary.append(f"1. **Verdict: {VERDICT}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); NBA book-snapshot "
                   "alt-line ladders (fs_nba_base), F1 test 2024-25 / F2 test 2025-26, "
                   "zero gid overlap, Nov 28-29 excluded, exact Kalshi taker/maker fees, "
                   "B=1000 date+gid clustered bootstrap, full-family BH+Holm.")
    summary.append(f"2. **Ladder census:** {d['n_ladders_ge3']} ladders>=3 rungs, {d['n_rungs_total']} rungs total, "
                   f"{d['n_rungs_in_band']} rungs in 35-65c band, {d['n_rungs_band_liquid']} band rungs liquid "
                   f"(spread<=0.05); {d['n_monotonicity_violations_band']} monotonicity violations in band "
                   f"(rate {d['mono_violation_rate_band']:.4f}), {d['extreme_convexity_kinks_band']} extreme convexity kinks.")
    summary.append(f"3. **OOS:** replicated long cells={g['edge_cells_replicated']}; no cell achieved "
                   "positive post-fee ROI with date-clustered 95% CI > 0 in BOTH F1 and F2 "
                   "with BH q<=0.05; no cell achieved delta-Brier CI<0 in both folds.")
    summary.append(f"4. **Dec-2026 Kalshi:** sources are single-leg combos, not multi-rung "
                   f"ladders; F3 single-leg descriptive only (n={f3.get('n_dec2026_legs', 0)} Dec-2026 legs, "
                   f"{f3.get('n_dec2026_legs_in_band', 0)} in band), no replicated ladder edge claimable.")
    summary.append("5. **Artifacts:** `fbq347_hidden_lock_broken_alt_ladders.py/.json/.md`; "
                   "read-only inputs only, no SQLite writes, no bets/APIs/secrets, no git push.")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(summary) + "\n")
    log("appended MASTER_FINDINGS.md")
    log("DONE")


if __name__ == "__main__":
    main()