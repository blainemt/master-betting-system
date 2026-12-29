#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0022: microstructure_rfq_timing walk-forward variants F1-F6 (study 0022).

New variants (beyond fbq886's A-E):
  F1 maker fill-conditional adverse selection (CoS-064 maker sim on shadow_sim.parquet):
       E[y | fill_at_L] vs E[y], roi_fill_ceil at maker rate, by sport x limit x ask band.
       Strict ask_crosses_bid_pretip rule yields 0 crossing events in shadow (snapshot stream too
       coarse to observe crossing); reported as untestable limitation, not an edge claim.
  F2 pretip crossing signature: crossing events n=0; near-cross fill/hit contrast.
  F3 minutes_to_tip x ask-band fill/hit grid (shadow).
  F4 Dec-2026 real-Kalshi-ask walk-forward calibration + bet-all ROI by ask band (fbq030).
  F5 near-miss lines (adjacent ladder rungs) and inverse side, real Kalshi asks (fbq030).
  F6 repeat-quote sequence position: fill rate and hit among fills, first vs repeat quote (shadow).

Read-only derived inputs only. All data <= 2026-12-26. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import math
import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "variants"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "fbq667_work"))
import maker_fill_simulator as mfs  # CoS-064 reusable maker fill simulator

CUTOFF = "2026-12-26"
ALPHA = 0.05
B_BOOT = 1500
MIN_N_FORMAL = 20
MIN_DATES_FORMAL = 3

ASK_BANDS = [("ALL35-95", 0.35, 0.95), ("35-65", 0.35, 0.65), ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]
SPORTS = ["NBA", "NCAAB", "NHL"]
LIMITS = [("bid", "fill_at_L", lambda d: d["bid"]),
          ("bid1c", "fill_at_L_plus_1c", lambda d: np.minimum(d["bid"] + 0.01, d["ask"] - 0.01))]


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
def ci_prop(k, n):
    """Wilson 95% CI for a proportion; returns (ci, None) — no hypothesis p here."""
    if n == 0:
        return [None, None]
    z = 1.959963984540054
    ph = k / n
    den = 1 + z * z / n
    centre = (ph + z * z / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(centre - half), float(centre + half)]


def ci_diff_prop(k1, n1, k2, n2):
    """Wilson-ish CI for difference of proportions via row-free normal approximation with bootstrap fallback."""
    if n1 == 0 or n2 == 0:
        return [None, None], None
    p1, p2 = k1 / n1, k2 / n2
    se = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    diff = p1 - p2
    lo = diff - 1.96 * se
    hi = diff + 1.96 * se
    # two-sided p for diff != 0
    z = diff / se if se > 0 else 0.0
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    return [float(lo), float(hi)], float(p)


def bootstrap_roi_ci(L, fill, hit, clusters, B=B_BOOT, seed=1):
    """Cluster bootstrap CI of roi_fill = sum(fill*(hit-L))/sum(fill*L), p(roi<=0)."""
    rng = np.random.default_rng(seed)
    codes, uniques = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniques)
    if C < 2:
        return None, None, None
    L = np.asarray(L, float); f = np.asarray(fill, float); y = np.asarray(hit, float)
    pnl = f * (y - L); cost = f * L
    g_pnl = np.bincount(codes, weights=pnl, minlength=C)
    g_cost = np.bincount(codes, weights=cost, minlength=C)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = g_cost[ii].sum()
        stats_b[b] = g_pnl[ii].sum() / d if d > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return [float(lo), float(hi)], p_le0, float(stats_b.mean() if len(stats_b) else np.nan)


def bh_adjust(pvals):
    p = np.asarray([float(x) if x is not None else np.nan for x in pvals])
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


def holm_adjust(pvals):
    p = np.asarray([float(x) if x is not None else np.nan for x in pvals])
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
        # idx is the pv-position of the (rank+1)-th smallest p; adj stays pv-aligned
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    out[ok] = adj
    return out


# ----------------------------------------------------------------------------------------------
# ledger bookkeeping
# ----------------------------------------------------------------------------------------------
LEDGER = []


def ledger_row(phase, variant, sport, period, mtype, band, side, near_miss, inverse_side,
               n, n_dates, n_games, stat_name, stat, ci, p, formal, note=""):
    row = {
        "phase": phase, "study_id": "FBQ-FS-20261228-1733-0022", "family": "microstructure_rfq_timing",
        "variant_id": variant, "sport": sport, "period": period, "mtype": mtype, "band": band,
        "side": side, "near_miss": near_miss, "inverse_side": inverse_side,
        "n": int(n) if n is not None else None, "n_dates": n_dates, "n_games": n_games,
        "stat_name": stat_name, "stat": None if stat is None else float(stat),
        "ci_lo": None if ci is None or ci[0] is None else float(ci[0]),
        "ci_hi": None if ci is None or ci[1] is None else float(ci[1]),
        "p": None if p is None else float(p), "formal": bool(formal), "note": note,
    }
    LEDGER.append(row)
    return row


def finalize_ledger(path):
    rows = [r for r in LEDGER if r["formal"]]
    pvals = [r["p"] for r in rows]
    q = bh_adjust(pvals)
    h = holm_adjust(pvals)
    qf = [x for x in q if x is not None]
    hf = [x for x in h if x is not None]
    for i, r in enumerate(rows):
        r["q_bh"] = None if q[i] is None or np.isnan(q[i]) else float(q[i])
        r["holm"] = None if h[i] is None or np.isnan(h[i]) else float(h[i])
    # diagnostic rows get no multiplicity adjustment
    for r in LEDGER:
        if not r["formal"]:
            r["q_bh"] = None; r["holm"] = None
    import csv
    cols = ["phase", "study_id", "variant_id", "sport", "period", "mtype", "band", "side",
            "near_miss", "inverse_side", "n", "n_dates", "n_games", "stat_name", "stat",
            "ci_lo", "ci_hi", "p", "q_bh", "holm", "formal", "note"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in LEDGER:
            w.writerow({c: r.get(c) for c in cols})
    return LEDGER


# ----------------------------------------------------------------------------------------------
# F1: maker fill-conditional adverse selection (CoS-064)
# ----------------------------------------------------------------------------------------------
def stream_future_min_ask(df):
    """Recompute future min ask from the snapshot stream (sorted by entry_ts per ticker-side).

    Snapshot-stream granularity is too coarse to observe crossing: this returns min of asks at
    strictly later snapshots. Used only as a documentation/caveat measure.
    """
    df = df.sort_values(["ticker", "side", "entry_ts"]).reset_index(drop=True)
    g = df.groupby(["ticker", "side"], sort=False)
    df = df.copy()
    df["revmin"] = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
    g2 = df.groupby(["ticker", "side"], sort=False)
    df["fma_stream"] = g2["revmin"].shift(-1)
    return df


def variant_F1(shadow):
    """F1: maker fill-conditional adverse selection (CoS-064 maker sim on shadow_sim.parquet).

    E[y | fill_at_L] vs E[y], roi_fill_ceil at maker rate 0.0175 with exact ceil fee,
    by sport x limit (bid / bid+1c) x ask band; clustered bootstrap CIs by game and date.
    The strict ask_crosses_bid_pretip rule (min side ask <= L) is applied via the shadow
    cache's min_side_ask_pretip pretip-min-ask proxy. Separately, the recomputed
    snapshot-stream future min ask never crosses the bid (0 events), so the snapshot stream
    is too coarse to observe crossing; that rule is reported as a limitation, not an edge.
    No maker-priced ROI/EDGE claim is made unless a cell clears the gate (roi>0, both CI lowers
    > 0, BH q <= 0.05).
    """
    std = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")
    # snapshot-stream caveat: recomputed future min ask never crosses the bid
    st = stream_future_min_ask(shadow.dropna(subset=["ask", "bid", "entry_ts"]))
    n_stream_cross = int((st["fma_stream"] <= st["bid"] + 1e-9).sum())
    print("F1 standardized rows:", len(std), "| sim-convention crossing events:",
          int(std["ask_crosses_bid_pretip"].sum()), "| stream-recomputed crossing events:", n_stream_cross)

    cells = []
    for sport in SPORTS:
        sub = std[std["sport"] == sport].copy()
        for limit_name, L_col, fill_col in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            for band, lo, hi in ASK_BANDS:
                m = (sub["ask"] > lo) & (sub["ask"] <= hi)
                if m.sum() < MIN_N_FORMAL:
                    continue
                cell = sub[m].copy()
                cs = mfs.cell_stats(cell, L_col, fill_col, B=1000, seed=21, rate=mfs.FEE_MAKER_RATE)
                if cs is None:
                    continue
                pt = cs["point"]
                n = pt["n"]; dates = pt["n_dates"]; games = pt["n_games"]
                formal = (n >= MIN_N_FORMAL) and (dates >= MIN_DATES_FORMAL)
                roi = pt["roi_fill_ceil"]
                ci_gid = cs["ci_gid"].get("roi_fill_ceil") if cs.get("ci_gid") else None
                p_gid = cs["ci_gid"].get("p_roi_fill_pos") if cs.get("ci_gid") else None
                ci_date = cs["ci_date"].get("roi_fill_ceil") if cs.get("ci_date") else None
                p_date = cs["ci_date"].get("p_roi_fill_pos") if cs.get("ci_date") else None
                mean_l = pt["close_price"]
                edge_cents = None
                if pt["y_fill"] is not None and mean_l is not None:
                    edge_cents = pt["y_fill"] - mean_l - mfs.kalshi_fee_ceil(np.array([mean_l]), mfs.FEE_MAKER_RATE)[0]
                ci = ci_gid
                p = p_gid
                ledger_row("V1_formal", "F1_maker_fill_adverse_selection", sport, "shadow",
                           "FILL_ROI", band, "both", False, False,
                           n, dates, games, "roi_fill_ceil_maker", roi, ci, p, formal,
                           "limit=%s fill_rate=%.4f y_fill=%s y_all=%s adverse_vs_all=%s edge_cents=%.4f roi_date_p=%s" %
                           (limit_name, pt["fill_rate"], None if pt["y_fill"] is None else round(pt["y_fill"], 4),
                            None if pt["y_all"] is None else round(pt["y_all"], 4),
                            None if pt["adverse_vs_all"] is None else round(pt["adverse_vs_all"], 4),
                            None if edge_cents is None else round(edge_cents, 4),
                            None if p_date is None else round(p_date, 4)))
                cells.append({"sport": sport, "limit": limit_name, "band": band, "n": n,
                              "n_dates": dates, "n_games": games, "fill_rate": pt["fill_rate"],
                              "y_fill": pt["y_fill"], "y_all": pt["y_all"],
                              "adverse_vs_all": pt["adverse_vs_all"],
                              "roi_fill_ceil": roi, "roi_ci_gid": ci_gid, "p_roi_gid": p_gid,
                              "roi_ci_date": ci_date, "p_roi_date": p_date,
                              "edge_cents_fill": edge_cents, "formal": formal})
    ledger_row("V1_limitation", "F1_maker_fill_adverse_selection", "ALL", "shadow", "FILL_RULE",
               "ALL35-95", "both", False, False, len(std), int(std["slate_date"].nunique()),
               int(std["gid"].nunique()), "stream_recomputed_crossing_events", float(n_stream_cross), None, None, False,
               "snapshot-stream future min ask never <= bid (0 events): stream too coarse to observe crossing; "
               "fill labels follow min_side_ask_pretip <= L rule (12.6% of rows)")
    pd.DataFrame(cells).to_parquet(OUT / "F1_cells.parquet", index=False)
    print("F1 cells:", len(cells), "| formal:", sum(c["formal"] for c in cells))
    return cells


# ----------------------------------------------------------------------------------------------
# F2: pretip crossing signature
# ----------------------------------------------------------------------------------------------
def variant_F2(shadow):
    """F2: pretip crossing signature.

    Two pretip-min-ask proxies: (a) sim convention (min_side_ask_pretip <= L): crossing events
    equal fill events by construction (consistency check, diagnostic); (b) snapshot-stream future
    min ask near-cross (approaches within 2c but does not cross at snapshot granularity): fill
    rate and hit among fills, near-cross vs rest, by side. Tests whether quotes that almost cross
    the resting bid fill more often and whether those fills are adversely selected.
    """
    std = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")
    sh = stream_future_min_ask(shadow.dropna(subset=["ask", "bid", "entry_ts", "hit", "fill_at_L"]))
    sh["near_cross"] = ((sh["fma_stream"] <= sh["bid"] + 0.02 + 1e-9) & (sh["fma_stream"] > sh["bid"] + 1e-9)).astype(int)
    print("F2 sim-convention crossing events:", int(std["ask_crosses_bid_pretip"].sum()),
          "| stream near-cross events:", int(sh["near_cross"].sum()),
          "| stream exact-cross events:", int((sh["fma_stream"] <= sh["bid"] + 1e-9).sum()))

    cells = []
    # (a) sim convention: crossing == fill by construction; report consistency only (diagnostic)
    n_cross = int(std["ask_crosses_bid_pretip"].sum())
    n_fill = int(std["fill_at_L"].sum())
    ledger_row("V2_diag", "F2_pretip_crossing", "ALL", "shadow", "FILL_CONSISTENCY", "ALL35-95", "both", False, False,
               len(std), int(std["slate_date"].nunique()), int(std["gid"].nunique()),
               "n_cross_vs_fill", float(abs(n_cross - n_fill)), None, None, False,
               "sim-convention crossing events=%d fill_at_L events=%d (identical by construction)" % (n_cross, n_fill))

    # (b) stream near-cross contrast, by side
    for side in ["yes", "no"]:
        sub = sh[sh["side"] == side].copy()
        nc = sub["near_cross"].astype(bool)
        n_near = int(nc.sum()); n_rest = int((~nc).sum())
        fill_near = float(sub.loc[nc, "fill_at_L"].mean()) if n_near else None
        fill_rest = float(sub.loc[~nc, "fill_at_L"].mean()) if n_rest else None
        k_near = int(sub.loc[nc, "fill_at_L"].sum()) if n_near else 0
        k_rest = int(sub.loc[~nc, "fill_at_L"].sum()) if n_rest else 0
        hit_near = float(sub.loc[nc & (sub["fill_at_L"] == 1), "hit"].mean()) if k_near else None
        hit_rest = float(sub.loc[~nc & (sub["fill_at_L"] == 1), "hit"].mean()) if k_rest else None
        formal = (n_near >= MIN_N_FORMAL) and (n_rest >= MIN_N_FORMAL)
        ci, p = ci_diff_prop(k_near, n_near, k_rest, n_rest) if formal else (None, None)
        ledger_row("V2_formal", "F2_pretip_crossing", "ALL", "shadow", "FILL", "ALL35-95", side,
                   True, False, len(sub), int(sh["slate_date"].nunique()), int(sh["gid"].nunique()),
                   "fill_rate_near_minus_rest", None if fill_near is None or fill_rest is None else fill_near - fill_rest,
                   ci, p, formal,
                   "n_near=%d n_rest=%d fill_near=%s fill_rest=%s hit_near=%s hit_rest=%s" %
                   (n_near, n_rest,
                    None if fill_near is None else round(fill_near, 4),
                    None if fill_rest is None else round(fill_rest, 4),
                    None if hit_near is None else round(hit_near, 4),
                    None if hit_rest is None else round(hit_rest, 4)))
        cells.append({"side": side, "n_near": n_near, "n_rest": n_rest, "fill_near": fill_near,
                      "fill_rest": fill_rest, "hit_near": hit_near, "hit_rest": hit_rest, "formal": formal})
    pd.DataFrame(cells).to_parquet(OUT / "F2_cells.parquet", index=False)
    print("F2 cells:", len(cells))
    return cells


# ----------------------------------------------------------------------------------------------
# F3: mtt x ask-band fill/hit grid
# ----------------------------------------------------------------------------------------------
def variant_F3(shadow):
    cells = []
    buckets = [(0.0, 30.0, "<30m"), (30.0, 60.0, "30-60m"), (60.0, 180.0, "60-180m"), (180.0, np.inf, ">180m")]
    for sport in SPORTS:
        sub = shadow[shadow["sport"] == sport].copy()
        for b_lo, b_hi, b_lab in buckets:
            mb = ((sub["minutes_to_tip"] >= b_lo) & (sub["minutes_to_tip"] < b_hi)) if b_hi < np.inf else (sub["minutes_to_tip"] >= b_lo)
            subb = sub[mb].copy()
            for band, lo, hi in ASK_BANDS:
                if band == "ALL35-95":
                    m = pd.Series(True, index=subb.index)
                else:
                    m = (subb["ask"] > lo) & (subb["ask"] <= hi)
                cell = subb[m]
                n = len(cell)
                if n < MIN_N_FORMAL:
                    continue
                dates = cell["slate_date"].nunique(); games = cell["gid"].nunique()
                fill_rate = float(cell["fill_at_L"].mean())
                fill_1c = float(cell["fill_at_L_plus_1c"].mean())
                k = int(cell["fill_at_L"].sum())
                ci = ci_prop(k, n)
                p = None
                hit_fill = float(cell.loc[cell["fill_at_L"] == 1, "hit"].mean()) if k > 0 else None
                y_all = float(cell["hit"].mean())
                formal = dates >= MIN_DATES_FORMAL
                ledger_row("V3_formal", "F3_mtt_ask_grid", sport, "shadow", "FILL", band, "both", False, False,
                           n, dates, games, "fill_rate_at_L", fill_rate, ci, p, formal,
                           "mtt=%s fill_1c=%.4f hit_fill=%s y_all=%.4f" %
                           (b_lab, fill_1c, None if hit_fill is None else round(hit_fill, 4), y_all))
                cells.append({"sport": sport, "mtt": b_lab, "band": band, "n": n, "n_dates": dates,
                              "n_games": games, "fill_rate": fill_rate, "fill_1c": fill_1c,
                              "hit_fill": hit_fill, "y_all": y_all, "formal": formal})
    pd.DataFrame(cells).to_parquet(OUT / "F3_cells.parquet", index=False)
    print("F3 cells:", len(cells), "| formal:", sum(c["formal"] for c in cells))
    return cells


# ----------------------------------------------------------------------------------------------
# F4: Dec-2026 real-ask walk-forward calibration / bet-all ROI
# ----------------------------------------------------------------------------------------------
def wf_folds(dates):
    dates = sorted(dates)
    # 3 expanding folds; test windows strictly after train; all test <= cutoff (panel already cut)
    folds = [
        (["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"],
         ["2026-12-06", "2026-12-07", "2026-12-08"]),
        (["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05",
          "2026-12-06", "2026-12-07", "2026-12-08"],
         ["2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12"]),
        (["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05",
          "2026-12-06", "2026-12-07", "2026-12-08", "2026-12-10", "2026-12-11", "2026-12-12"],
         ["2026-12-13", "2026-12-16"]),
    ]
    return folds


def variant_F4(dec):
    cells = []
    oos_rows = []
    folds = wf_folds(dec["date"].unique())
    for fi, (tr, te) in enumerate(folds):
        te_df = dec[dec["date"].isin(te)].copy()
        oos_rows.append(te_df.assign(fold=fi + 1))
        for band, lo, hi in ASK_BANDS:
            cell = te_df[te_df["ask"].gt(lo) & te_df["ask"].le(hi)] if band != "ALL35-95" else te_df
            n = len(cell)
            if n < 5:
                continue
            hit = float(cell["y"].mean()); ask = float(cell["ask"].mean()); fee = float(cell["fee"].mean())
            k = int(cell["y"].sum())
            ci = ci_prop(k, n)
            p = None
            gap = hit - ask
            se = np.sqrt(hit * (1 - hit) / n) if 0 < hit < 1 else 0.0
            pgap = 2 * (1 - stats.norm.cdf(abs(gap / se))) if se > 0 else None
            roi_pre = float((cell["y"] - cell["ask"]).sum() / cell["ask"].sum()) if cell["ask"].sum() > 0 else None
            cost = cell["ask"] + cell["fee"]
            roi_post = float((cell["y"] - cost).sum() / cost.sum()) if cost.sum() > 0 else None
            # p(roi_post <= 0) via bootstrap over rows (no clusters: legs; use game proxy=row since no gid)
            rng = np.random.default_rng(2026)
            pnl = cell["y"].to_numpy(float) - cost.to_numpy(float)
            cst = cost.to_numpy(float)
            draws = []
            for _b in range(800):
                ii = rng.integers(0, n, n)
                d = cst[ii].sum()
                draws.append(pnl[ii].sum() / d if d > 0 else np.nan)
            draws = [d for d in draws if np.isfinite(d)]
            proi = float((np.sum(np.asarray(draws) <= 0) + 1) / (len(draws) + 1)) if draws else None
            ci_roi = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))] if draws else None
            ledger_row("V4_formal", "F4_real_ask_walkforward", "NBA", "dec2026", "CALIB_ROI", band, "both", False, False,
                       n, len(te), None, "realized_hit", hit, ci, pgap, False,
                       "fold=%d mean_ask=%.4f gap=%.4f roi_pre=%.4f roi_post=%.4f p_roi=%.4f" %
                       (fi + 1, ask, gap, roi_pre if roi_pre is not None else None,
                        roi_post if roi_post is not None else None, proi if proi is not None else None))
            cells.append({"fold": fi + 1, "band": band, "n": n, "hit": hit, "mean_ask": ask,
                          "gap": hit - ask, "p_gap": pgap, "roi_pre": roi_pre, "roi_post": roi_post,
                          "roi_ci": ci_roi, "p_roi": proi})
    oos = pd.concat(oos_rows, ignore_index=True)
    for band, lo, hi in ASK_BANDS:
        cell = oos[oos["ask"].gt(lo) & oos["ask"].le(hi)] if band != "ALL35-95" else oos
        n = len(cell)
        if n < MIN_N_FORMAL:
            continue
        hit = float(cell["y"].mean()); ask = float(cell["ask"].mean())
        k = int(cell["y"].sum()); dates = int(cell["date"].nunique())
        ci = ci_prop(k, n)
        p = None
        gap = hit - ask
        se = np.sqrt(hit * (1 - hit) / n) if 0 < hit < 1 else 0.0
        pgap = 2 * (1 - stats.norm.cdf(abs(gap / se))) if se > 0 else None
        cost = cell["ask"] + cell["fee"]
        roi_post = float((cell["y"] - cost).sum() / cost.sum()) if cost.sum() > 0 else None
        pnl = cell["y"].to_numpy(float) - cost.to_numpy(float); cst = cost.to_numpy(float)
        rng = np.random.default_rng(7)
        draws = []
        for _b in range(1500):
            ii = rng.integers(0, n, n)
            d = cst[ii].sum()
            draws.append(pnl[ii].sum() / d if d > 0 else np.nan)
        draws = [d for d in draws if np.isfinite(d)]
        proi = float((np.sum(np.asarray(draws) <= 0) + 1) / (len(draws) + 1)) if draws else None
        ci_roi = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))] if draws else None
        formal = dates >= MIN_DATES_FORMAL
        ledger_row("V4_formal", "F4_real_ask_walkforward", "NBA", "dec2026", "CALIB_ROI", band, "both", False, False,
                   n, dates, None, "oos_realized_hit", hit, ci, pgap, formal,
                   "pooled OOS 3 folds mean_ask=%.4f gap=%.4f roi_post=%.4f p_roi=%.4f" %
                   (ask, gap, roi_post if roi_post is not None else None, proi if proi is not None else None))
        cells.append({"fold": "pooled_oos", "band": band, "n": n, "n_dates": dates, "hit": hit,
                      "mean_ask": ask, "gap": gap, "p_gap": pgap, "roi_post": roi_post,
                      "roi_ci": ci_roi, "p_roi": proi, "formal": formal})
    f4df = pd.DataFrame(cells)
    if "fold" in f4df.columns:
        f4df["fold"] = f4df["fold"].astype(str)
    f4df.to_parquet(OUT / "F4_cells.parquet", index=False)
    print("F4 cells:", len(cells), "| formal:", sum(c.get("formal", False) for c in cells))
    return cells, oos


# ----------------------------------------------------------------------------------------------
# F5: near-miss lines + inverse side (fbq030)
# ----------------------------------------------------------------------------------------------
def variant_F5(dec):
    cells = []
    # main line per (date, market) = modal line
    modal = dec.groupby(["date", "market"])["line"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else s.median())
    dec2 = dec.merge(modal.rename("main_line"), on=["date", "market"], how="left")
    # ladder step = min positive distance between distinct lines within (date, market)
    def step(s):
        u = np.sort(s.unique())
        if len(u) < 2:
            return 1.0
        d = np.diff(u)
        d = d[d > 0]
        return float(d.min()) if len(d) else 1.0
    steps = dec2.groupby(["date", "market"])["line"].apply(step).rename("step")
    dec2 = dec2.merge(steps, on=["date", "market"], how="left")
    dec2["near_miss"] = (np.abs(dec2["line"] - dec2["main_line"]) == dec2["step"])
    cells = []
    for nm in [False, True]:
        for side in ["yes", "no"]:
            cell = dec2[(dec2["near_miss"] == nm) & (dec2["side"] == side)].copy()
            n = len(cell)
            if n < 5:
                continue
            hit = float(cell["y"].mean()); ask = float(cell["ask"].mean())
            k = int(cell["y"].sum()); dates = int(cell["date"].nunique())
            ci = ci_prop(k, n)
            p = None
            cost = cell["ask"] + cell["fee"]
            roi_post = float((cell["y"] - cost).sum() / cost.sum()) if cost.sum() > 0 else None
            pnl = cell["y"].to_numpy(float) - cost.to_numpy(float); cst = cost.to_numpy(float)
            rng = np.random.default_rng(3)
            draws = []
            for _b in range(1500):
                ii = rng.integers(0, n, n)
                d = cst[ii].sum()
                draws.append(pnl[ii].sum() / d if d > 0 else np.nan)
            draws = [d for d in draws if np.isfinite(d)]
            proi = float((np.sum(np.asarray(draws) <= 0) + 1) / (len(draws) + 1)) if draws else None
            ci_roi = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))] if draws else None
            formal = (n >= MIN_N_FORMAL) and (dates >= MIN_DATES_FORMAL)
            ledger_row("V5_formal", "F5_near_miss_inverse", "NBA", "dec2026", "NM_ROI", "ALL35-95", side,
                       nm, not nm, n, dates, None, "oos_hit_rate", hit, ci, p, formal,
                       "main_line=%.1f near_miss=%s roi_post=%.4f p_roi=%.4f" %
                       (float(cell["main_line"].iloc[0]) if n else None, nm,
                        roi_post if roi_post is not None else None, proi if proi is not None else None))
            cells.append({"near_miss": nm, "side": side, "inverse": not nm, "n": n, "n_dates": dates,
                          "hit": hit, "mean_ask": ask, "roi_post": roi_post, "roi_ci": ci_roi,
                          "p_roi": proi, "formal": formal})
    # near-miss vs main contrast within side (paired contrast cells)
    for side in ["yes", "no"]:
        a = dec2[(dec2["near_miss"] == False) & (dec2["side"] == side)]
        b = dec2[(dec2["near_miss"] == True) & (dec2["side"] == side)]
        if len(a) and len(b):
            ha = float(a["y"].mean()); hb = float(b["y"].mean())
            ci, p = ci_diff_prop(int(a["y"].sum()), len(a), int(b["y"].sum()), len(b))
            formal = (len(a) >= MIN_N_FORMAL) and (len(b) >= MIN_N_FORMAL)
            ledger_row("V5_formal", "F5_near_miss_inverse", "NBA", "dec2026", "NM_CONTRAST", "ALL35-95", side,
                       True, True, len(a) + len(b), int(dec2["date"].nunique()), None,
                       "hit_diff_near_minus_main", hb - ha, ci, p, formal,
                       "main_hit=%.4f near_hit=%.4f" % (ha, hb))
            cells.append({"contrast": side, "n_main": len(a), "n_near": len(b),
                          "hit_main": ha, "hit_near": hb, "diff": hb - ha, "p": p, "formal": formal})
    pd.DataFrame(cells).to_parquet(OUT / "F5_cells.parquet", index=False)
    print("F5 cells:", len(cells), "| formal:", sum(c["formal"] for c in cells if "formal" in c))
    return cells, dec2


# ----------------------------------------------------------------------------------------------
# F6: repeat-quote sequence position
# ----------------------------------------------------------------------------------------------
def variant_F6(shadow):
    cells = []
    for sport in SPORTS:
        sub = shadow[shadow["sport"] == sport].copy().sort_values(["gid", "side", "entry_ts"])
        sub["seq"] = sub.groupby(["gid", "side"]).cumcount() + 1
        sub["is_repeat"] = (sub["seq"] >= 2).astype(int)
        dates_n = sub["slate_date"].nunique(); games_n = sub["gid"].nunique()
        for rep in [0, 1]:
            cell = sub[sub["is_repeat"] == rep].copy()
            n = len(cell)
            if n < MIN_N_FORMAL:
                continue
            k = int(cell["fill_at_L"].sum())
            fill_rate = float(cell["fill_at_L"].mean())
            ci = ci_prop(k, n)
            p = None
            hit_fill = float(cell.loc[cell["fill_at_L"] == 1, "hit"].mean()) if k > 0 else None
            formal = dates_n >= MIN_DATES_FORMAL
            ledger_row("V6_formal", "F6_repeat_quote_sequence", sport, "shadow", "FILL", "ALL35-95", "both", False, False,
                       n, dates_n, games_n, "fill_rate_at_L", fill_rate, ci, p, formal,
                       "sequence_position=%s hit_fill=%s" % ("repeat" if rep else "first",
                                                             None if hit_fill is None else round(hit_fill, 4)))
            cells.append({"sport": sport, "position": "repeat" if rep else "first", "n": n,
                          "fill_rate": fill_rate, "hit_fill": hit_fill, "formal": formal})
        # contrast first vs repeat within sport
        a = sub[sub["is_repeat"] == 0]; b = sub[sub["is_repeat"] == 1]
        if len(a) and len(b):
            ci, p = ci_diff_prop(int(a["fill_at_L"].sum()), len(a), int(b["fill_at_L"].sum()), len(b))
            formal = (len(a) >= MIN_N_FORMAL) and (len(b) >= MIN_N_FORMAL)
            ledger_row("V6_formal", "F6_repeat_quote_sequence", sport, "shadow", "FILL_CONTRAST", "ALL35-95", "both", False, False,
                       len(a) + len(b), dates_n, games_n, "fill_rate_diff_repeat_minus_first",
                       float(b["fill_at_L"].mean() - a["fill_at_L"].mean()), ci, p, formal,
                       "first=%.4f repeat=%.4f" % (a["fill_at_L"].mean(), b["fill_at_L"].mean()))
            cells.append({"sport": sport, "contrast": True, "n_first": len(a), "n_repeat": len(b),
                          "fill_first": float(a["fill_at_L"].mean()), "fill_repeat": float(b["fill_at_L"].mean()),
                          "diff": float(b["fill_at_L"].mean() - a["fill_at_L"].mean()), "p": p, "formal": formal})
    pd.DataFrame(cells).to_parquet(OUT / "F6_cells.parquet", index=False)
    print("F6 cells:", len(cells), "| formal:", sum(c["formal"] for c in cells if "formal" in c))
    return cells


# ----------------------------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------------------------
def main():
    shadow = pd.read_parquet(ROOT / "fbq404_work/shadow_sim.parquet")
    dec = pd.read_parquet(ROOT / "fbq030_rows_dec2026.parquet")
    for c in ["ask"]:
        shadow[c] = pd.to_numeric(shadow[c], errors="coerce")
        dec[c] = pd.to_numeric(dec[c], errors="coerce")
    shadow = shadow[shadow["slate_date"] <= CUTOFF].copy()
    dec = dec[dec["date"] <= CUTOFF].copy()

    f1 = variant_F1(shadow)
    f2 = variant_F2(shadow)
    f3 = variant_F3(shadow)
    f4, oos = variant_F4(dec)
    f5, dec2 = variant_F5(dec)
    f6 = variant_F6(shadow)

    ledger_path = ROOT / "FBQ-FS-20261228-1733-0022_multiple_testing_ledger.csv"
    finalize_ledger(ledger_path)

    n_formal = sum(1 for r in LEDGER if r["formal"])
    n_sig = sum(1 for r in LEDGER if r["formal"] and r["q_bh"] is not None and r["q_bh"] <= ALPHA)
    summary = {"study_id": "FBQ-FS-20261228-1733-0022", "family": "microstructure_rfq_timing",
               "cutoff": CUTOFF, "n_ledger_rows": len(LEDGER), "n_formal_cells": n_formal,
               "n_formal_q_bh_le_05": int(n_sig),
               "variants": ["F1", "F2", "F3", "F4", "F5", "F6"],
               "f1_n_cells": len(f1), "f2_n_cells": len(f2), "f3_n_cells": len(f3),
               "f4_n_cells": len(f4), "f5_n_cells": len(f5), "f6_n_cells": len(f6)}
    with open(OUT / "summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    print("ledger written:", ledger_path)


if __name__ == "__main__":
    main()
