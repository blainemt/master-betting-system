#!/usr/bin/env python3
"""Reusable fill-conditional Kalshi maker-limit simulator (CoS-064 / AP-1615 / FBQ-400).

Research only. Read-only quote inputs. No live wiring, no orders, no API calls.

Core model
----------
A passive buy limit order is posted on one side (yes/no) of a Kalshi market at
snapshot time t0 with limit price L.  The order is filled before tip when the
minimum observed ask on that side over snapshots strictly after t0 and before
tip is <= L (strict crossing rule, min ask <= L).  Maker ROI uses the exact
Kalshi ceil fee schedule entered as a standard maker rate (0.0175 = 0.07/4),
with optional zero-fee / taker-rate stress variants.

All inference uses game- and date-clustered bootstrap (B >= 1000) and
BH/Holm multiplicity correction.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

FEE_TAKER_RATE = 0.07
FEE_MAKER_RATE = 0.0175
FEE_MAKER_EXACT_RATE = 0.0175
SPREAD_MAX = 0.05

# Non-overlapping nearest-snapshot time-to-tip strata for ~30-minute quote logs.
# Each tuple is (lo_minutes_exclusive, hi_minutes_inclusive, label_minutes).
TARGET_BINS = [
    (135.0, 270.0, 180),
    (75.0, 135.0, 90),
    (45.0, 75.0, 60),
    (22.5, 45.0, 30),
    (0.0, 22.5, 15),
]
TARGETS_MINUTES = [180, 90, 60, 30, 15]

# Ask-price bands requested in FBQ-400.
ASK_BANDS = [
    ("35-65", 0.35, 0.65),
    ("65-80", 0.65, 0.80),
    ("80-95", 0.80, 0.95),
]
ALL_LIQUID_BAND = ("ALL35-95", 0.35, 0.95)
SPREAD_BUCKETS = [
    ("1c", 0.0, 0.011),
    ("2c", 0.011, 0.021),
    ("3-5c", 0.021, 0.0501),
]
CALIB_BANDS = [
    ("<35", 0.0, 0.35),
    ("35-65", 0.35, 0.65),
    ("65-80", 0.65, 0.80),
    ("80-95", 0.80, 0.95),
    (">=95", 0.95, 1.0001),
]
TAIL_BANDS = [
    (">=80", 0.80, 1.0001),
    (">=90", 0.90, 1.0001),
]


# ---------------------------------------------------------------------------
# Fees and passive limit prices
# ---------------------------------------------------------------------------
def kalshi_fee_ceil(price, rate=FEE_MAKER_RATE):
    """Exact Kalshi ceil fee per contract: ceil(rate*p*(1-p)*100)/100."""
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee_ceil(price):
    return kalshi_fee_ceil(price, FEE_MAKER_RATE)


def taker_fee_ceil(price):
    return kalshi_fee_ceil(price, FEE_TAKER_RATE)


def maker_fee_exact(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return FEE_MAKER_EXACT_RATE * p * (1.0 - p)


def passive_limit(bid, ask, variant="bid"):
    """Return the valid cent-tick passive limit price for a posting style.

    bid       : resting order at the current best bid.
    bid1c     : bid + 1c, capped at ask - 1c so the order stays passive
                (when spread is 1c this equals the bid).
    mid       : floor-to-cent midpoint, capped at ask - 1c.
    bid1c_raw : bid + 1c without the passive cap (sensitivity only; when
                spread is 1c this is marketable/taker-like, not passive).
    """
    bid = np.asarray(bid, dtype=float)
    ask = np.asarray(ask, dtype=float)
    if variant == "bid":
        L = bid
    elif variant == "bid1c":
        L = np.minimum(bid + 0.01, ask - 0.01)
    elif variant == "mid":
        mid = np.floor(((bid + ask) / 2.0) * 100.0 + 1e-9) / 100.0
        L = np.minimum(np.maximum(mid, bid), ask - 0.01)
    elif variant == "bid1c_raw":
        L = bid + 0.01
    else:
        raise ValueError(f"unknown variant: {variant}")
    return L


# ---------------------------------------------------------------------------
# Data loading and resting-order reconstruction
# ---------------------------------------------------------------------------
def load_settled_results(results_path):
    """Load forward_tracker results.jsonl into {ticker: 'yes'|'no'}."""
    import json

    out = {}
    with open(results_path) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                out[r["ticker"]] = r["result"]
    return out


def load_quote_panel(snap_glob, results_path, series, spread_max=SPREAD_MAX,
                     bad_mmdd=("11-28", "11-29")):
    """Build the real-Kalshi pregame quote panel joined to settled results.

    Uses only real Kalshi yes/no bid/ask fields from quote_time_log.
    Never uses translated_main_fair or any synthetic zero-vig price.
    ET slate_date is computed from game_start_utc (UTC -> America/New_York).
    """
    import duckdb

    results = load_settled_results(results_path)
    rd = pd.DataFrame({"ticker": list(results.keys()), "result": list(results.values())})
    con = duckdb.connect()
    con.register("res", rd)
    ph = ",".join("'" + s.replace("'", "''") + "'" for s in series)
    q = f"""
        SELECT t.ticker, t.side, t.series, t.sport, t.game_key AS gid,
               t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip,
               t.pregame, t.bid, t.ask, t.yes_bid, t.yes_ask,
               t.no_bid, t.no_ask, (t.ask - t.bid) AS spread,
               t.model_p, t.model_source, t.model_status,
               t.ask_valid, r.result
        FROM read_parquet('{snap_glob}') t
        JOIN res r USING(ticker)
        WHERE t.series IN ({ph})
          AND t.side IN ('yes', 'no')
          AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {float(spread_max)}
          AND t.minutes_to_tip > 0
          AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    if len(df) == 0:
        return df
    df["snapshot_ts_utc"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    df["game_start_utc"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["ts"] = df["snapshot_ts_utc"]
    df["gt"] = df["game_start_utc"]
    df["slate_date"] = df["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    if bad_mmdd:
        df = df[~df["slate_date"].str[5:].isin(list(bad_mmdd))].copy()
    df["hit"] = (df["result"] == df["side"]).astype(int)
    df["side_yes"] = (df["side"] == "yes").astype(int)
    df["spread"] = pd.to_numeric(df["spread"], errors="coerce")
    for c in ["bid", "ask", "minutes_to_tip", "model_p", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    return df


def add_future_min_ask(quotes):
    """Add future_min_ask (strictly later pre-tip snapshots) and n_future."""
    q = quotes.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    g = q.groupby(["ticker", "side"], sort=False)
    revmin = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
    q["revmin"] = revmin
    q["future_min_ask"] = g["revmin"].shift(-1)
    q["n_future"] = g["ts"].transform("size") - g.cumcount() - 1
    return q


def add_resting_orders(quotes, target_bins=TARGET_BINS, require_future=True):
    """Select one entry snapshot per ticker-side per time-to-tip stratum.

    quotes must already have future_min_ask (call add_future_min_ask first).
    Returns an entry DataFrame with horizon, limits and fill flags for
    variants bid / bid1c / mid plus raw bid+1c sensitivity.
    """
    if "future_min_ask" not in quotes.columns:
        quotes = add_future_min_ask(quotes)
    parts = []
    for lo, hi, label in target_bins:
        x = quotes[(quotes["minutes_to_tip"] > lo) & (quotes["minutes_to_tip"] <= hi)].copy()
        if len(x) == 0:
            continue
        x["dist_to_target"] = (x["minutes_to_tip"] - label).abs()
        x = x.sort_values(["ticker", "side", "dist_to_target", "ts"])
        x = x.drop_duplicates(["ticker", "side"], keep="first").copy()
        if require_future:
            x = x[x["future_min_ask"].notna()].copy()
        x["horizon"] = label
        x["ask_crosses_bid_pretip"] = (x["future_min_ask"] <= x["bid"] + 1e-9).astype(int)
        x["L_bid"] = passive_limit(x["bid"], x["ask"], "bid")
        x["L_1c"] = passive_limit(x["bid"], x["ask"], "bid1c")
        x["L_mid"] = passive_limit(x["bid"], x["ask"], "mid")
        x["L_1c_raw"] = passive_limit(x["bid"], x["ask"], "bid1c_raw")
        fma = x["future_min_ask"].to_numpy(float)
        x["fill_bid"] = (fma <= x["L_bid"].to_numpy(float) + 1e-9).astype(int)
        x["fill_1c"] = (fma <= x["L_1c"].to_numpy(float) + 1e-9).astype(int)
        x["fill_mid"] = (fma <= x["L_mid"].to_numpy(float) + 1e-9).astype(int)
        x["fill_1c_raw"] = (fma <= x["L_1c_raw"].to_numpy(float) + 1e-9).astype(int)
        parts.append(x)
    if not parts:
        return pd.DataFrame()
    out = pd.concat(parts, ignore_index=True)
    return out


def standardize_shadow_cache(path):
    """Standardize a shadow_quotes.db-derived fill cache to the panel schema.

    Expects columns ticker, gid, slate_date, series, sport, side, minutes_to_tip,
    bid, ask, spread, hit, model_p, min_side_ask_pretip (or future_min_ask).
    """
    s = pd.read_parquet(path).copy()
    if "min_side_ask_pretip" in s.columns and "future_min_ask" not in s.columns:
        s["future_min_ask"] = pd.to_numeric(s["min_side_ask_pretip"], errors="coerce")
    s["bid"] = pd.to_numeric(s["bid"], errors="coerce")
    s["ask"] = pd.to_numeric(s["ask"], errors="coerce")
    s["spread"] = pd.to_numeric(s["spread"], errors="coerce")
    s["hit"] = pd.to_numeric(s["hit"], errors="coerce").fillna(0).astype(int)
    s["model_p"] = pd.to_numeric(s.get("model_p"), errors="coerce")
    s["slate_date"] = s["slate_date"].astype(str)
    s["gid"] = s["gid"].astype(str)
    s["ask_crosses_bid_pretip"] = (
        s["future_min_ask"].to_numpy(float) <= s["bid"].to_numpy(float) + 1e-9
    ).astype(int)
    for variant, col in [("bid", "L_bid"), ("bid1c", "L_1c"), ("mid", "L_mid"),
                         ("bid1c_raw", "L_1c_raw")]:
        s[col] = passive_limit(s["bid"], s["ask"], variant)
        fcol = "fill_" + ("bid" if variant == "bid" else "1c" if variant == "bid1c"
                          else "mid" if variant == "mid" else "1c_raw")
        s[fcol] = (s["future_min_ask"].to_numpy(float) <= s[col].to_numpy(float) + 1e-9).astype(int)
    return s


# ---------------------------------------------------------------------------
# Cluster bootstrap inference
# ---------------------------------------------------------------------------
def _factorize_clusters(df, cluster_col):
    cl = df[cluster_col].astype(str).to_numpy()
    codes, uniques = pd.factorize(cl, sort=False)
    return codes, len(uniques)


def _pct_ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def _p_pos(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    return float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))


def _point_metrics(L, fill, hit, ask, pcal, rate=FEE_MAKER_RATE):
    L = np.asarray(L, float)
    f = np.asarray(fill, bool).astype(float)
    y = np.asarray(hit, float)
    a = np.asarray(ask, float)
    p = np.asarray(pcal, float)
    fee_m = kalshi_fee_ceil(L, rate)
    fee_t = kalshi_fee_ceil(L, FEE_TAKER_RATE)
    fee_ex = maker_fee_exact(L)
    cost = L + fee_m
    n = len(L)
    nf = float(f.sum())
    n_p = float(np.isfinite(p).sum())
    y_all = float(y.mean()) if n else None
    y_fill = float(y[f > 0].mean()) if nf > 0 else None
    nun = n - nf
    y_unf = float(y[f == 0].mean()) if nun > 0 else None
    ask_mean = float(np.nanmean(a)) if np.isfinite(a).any() else None
    p_mean = float(np.nanmean(p)) if n_p > 0 else None
    rma = float(np.nanmean(y - a)) if np.isfinite(a).any() else None
    cost_f = cost[f > 0]
    pnl_f = y[f > 0] - cost_f
    cost_t = L + fee_t
    pnl_ft = y[f > 0] - cost_t[f > 0]
    cost_ex = L + fee_ex
    pnl_fx = y[f > 0] - cost_ex[f > 0]
    pnl_f0 = y[f > 0] - L[f > 0]
    pnl_u = y - cost
    return dict(
        n=int(n),
        n_fill=int(nf),
        fill_rate=float(nf / n) if n else None,
        y_all=y_all,
        y_fill=y_fill,
        y_unfilled=y_unf,
        adverse_vs_all=(float(y_fill - y_all) if y_fill is not None and y_all is not None else None),
        adverse_vs_unfilled=(float(y_fill - y_unf) if y_fill is not None and y_unf is not None else None),
        mean_ask=ask_mean,
        mean_p_cal=p_mean,
        n_p_cal=int(n_p),
        p_cal_coverage=(float(n_p / n) if n else None),
        realized_hit_rate=y_all,
        realized_minus_ask=rma,
        tail_bust_rate=(float(1.0 - y_all) if y_all is not None else None),
        roi_uncond_ceil=(float(pnl_u.sum() / cost.sum()) if cost.sum() > 0 else None),
        roi_fill_ceil=(float(pnl_f.sum() / cost_f.sum()) if cost_f.sum() > 0 else None),
        roi_fill_ceil_07=(float(pnl_ft.sum() / cost_t[f > 0].sum()) if cost_t[f > 0].sum() > 0 else None),
        roi_fill_exact=(float(pnl_fx.sum() / cost_ex[f > 0].sum()) if cost_ex[f > 0].sum() > 0 else None),
        roi_fill_fee0=(float(pnl_f0.sum() / L[f > 0].sum()) if L[f > 0].sum() > 0 else None),
    )


def _bootstrap_one(L, fill, hit, ask, pcal, clusters, B=1000, seed=0, rate=FEE_MAKER_RATE):
    """Per-cluster bootstrap. Returns dict of CI arrays and p-values."""
    L = np.asarray(L, float)
    f = np.asarray(fill, bool).astype(float)
    y = np.asarray(hit, float)
    a = np.asarray(ask, float)
    p = np.asarray(pcal, float)
    cl = np.asarray(clusters, dtype=object)
    codes, C = _factorize_clusters(pd.DataFrame({"cl": cl}), "cl")
    if C < 2:
        return {"n_clusters": C}
    fee_m = kalshi_fee_ceil(L, rate)
    cost = L + fee_m
    pnl_f = f * (y - cost)
    cost_f = f * cost
    rma_ok = np.isfinite(a)
    rma_row = np.where(rma_ok, y - a, 0.0)
    # Sufficient per-cluster statistics (10 arrays).
    vals = [
        np.ones(len(L)),
        f,
        y,
        f * y,
        rma_row,
        rma_ok.astype(float),
        pnl_f,
        cost_f,
        y - cost,
        cost,
    ]
    M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    RNG = np.random.default_rng(seed)
    idx = RNG.integers(0, C, size=(B, C))
    S = np.empty((B, M.shape[1]), dtype=float)
    for k in range(M.shape[1]):
        S[:, k] = M[:, k][idx].sum(1)
    n = S[:, 0]
    nf = S[:, 1]
    ysum = S[:, 2]
    yf = S[:, 3]
    rma_n = S[:, 4]
    rma_d = S[:, 5]
    pnlf = S[:, 6]
    costf = S[:, 7]
    pnlu = S[:, 8]
    costu = S[:, 9]

    with np.errstate(divide="ignore", invalid="ignore"):
        fill_rate = nf / n
        y_all = ysum / n
        y_fill = yf / nf
        y_unf = np.where((n - nf) > 0, (ysum - yf) / (n - nf), np.nan)
        adv_all = y_fill - y_all
        adv_unf = y_fill - y_unf
        rma = np.where(rma_d > 0, rma_n / rma_d, np.nan)
        tail_bust = 1.0 - y_all
        roi_fill = np.where(costf > 0, pnlf / costf, np.nan)
        roi_uncond = np.where(costu > 0, pnlu / costu, np.nan)

    return {
        "n_clusters": int(C),
        "fill_rate": _pct_ci(fill_rate),
        "y_fill": _pct_ci(y_fill),
        "y_all": _pct_ci(y_all),
        "adverse_vs_all": _pct_ci(adv_all),
        "adverse_vs_unfilled": _pct_ci(adv_unf),
        "realized_minus_ask": _pct_ci(rma),
        "tail_bust_rate": _pct_ci(tail_bust),
        "roi_fill_ceil": _pct_ci(roi_fill),
        "roi_uncond_ceil": _pct_ci(roi_uncond),
        "p_roi_fill_pos": _p_pos(roi_fill),
        "p_rma_two": _p_two(rma),
    }


def cell_stats(df, limit_col, fill_col, B=1000, seed=0, rate=FEE_MAKER_RATE,
               include_date=True):
    """Full point estimates + game/date clustered bootstrap CIs for one cell."""
    if df is None or len(df) == 0:
        return None
    L = df[limit_col].to_numpy(float)
    fill = df[fill_col].to_numpy(bool)
    hit = df["hit"].to_numpy(float)
    ask = pd.to_numeric(df.get("ask", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float)
    pcal = pd.to_numeric(df.get("model_p", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float)
    point = _point_metrics(L, fill, hit, ask, pcal, rate=rate)
    point["n_games"] = int(df["gid"].nunique()) if "gid" in df else None
    point["n_dates"] = int(df["slate_date"].nunique()) if "slate_date" in df else None
    point["close_price"] = float(np.mean(L)) if len(L) else None
    point["edge_cents_fill"] = (
        float((point["y_fill"] - point["close_price"] - float(kalshi_fee_ceil(point["close_price"], rate))))
        if point["y_fill"] is not None else None
    )
    boot_g = _bootstrap_one(L, fill, hit, ask, pcal, df["gid"].to_numpy(), B=B,
                            seed=seed, rate=rate)
    out = dict(point=point, ci_gid=boot_g)
    if include_date:
        boot_d = _bootstrap_one(L, fill, hit, ask, pcal, df["slate_date"].to_numpy(),
                                B=B, seed=seed + 100003, rate=rate)
        out["ci_date"] = boot_d
    return out


def calibration_cell(df, B=1000, seed=0):
    """Calibration metrics + clustered CIs for an ask band subset."""
    if df is None or len(df) == 0:
        return None
    y = df["hit"].to_numpy(float)
    a = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    p = pd.to_numeric(df.get("model_p", pd.Series(np.nan, index=df.index)),
                      errors="coerce").to_numpy(float)
    n = len(df)
    n_p = int(np.isfinite(p).sum())
    point = dict(
        n=n,
        n_games=int(df["gid"].nunique()),
        n_dates=int(df["slate_date"].nunique()),
        mean_ask=float(np.nanmean(a)) if np.isfinite(a).any() else None,
        mean_p_cal=float(np.nanmean(p)) if n_p > 0 else None,
        n_p_cal=n_p,
        p_cal_coverage=float(n_p / n) if n else None,
        realized_hit_rate=float(y.mean()),
        realized_minus_ask=float(np.nanmean(y - a)),
        tail_bust_rate=float(1.0 - y.mean()),
    )
    if n_p > 0:
        m = np.isfinite(p)
        point["brier_p_cal"] = float(np.mean((p[m] - y[m]) ** 2))
    else:
        point["brier_p_cal"] = None

    def boot(cluster_col, seed_i):
        codes, C = _factorize_clusters(df, cluster_col)
        if C < 2:
            return {}
        V = np.isfinite(a).astype(float)
        rma_row = np.where(V > 0, y - a, 0.0)
        N = np.bincount(codes, minlength=C).astype(float)
        Y = np.bincount(codes, weights=y, minlength=C)
        AS = np.bincount(codes, weights=np.where(V > 0, a, 0.0), minlength=C)
        RN = np.bincount(codes, weights=rma_row, minlength=C)
        RNG = np.random.default_rng(seed_i)
        idx = RNG.integers(0, C, size=(B, C))
        n_b = N[idx].sum(1)
        y_b = Y[idx].sum(1)
        a_b = AS[idx].sum(1)
        rma_b = np.where(n_b > 0, RN[idx].sum(1) / n_b, np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            hit_b = y_b / n_b
            ask_b = a_b / n_b
            bust_b = 1.0 - hit_b
        return {
            "n_clusters": int(C),
            "realized_hit_rate": _pct_ci(hit_b),
            "mean_ask": _pct_ci(ask_b),
            "realized_minus_ask": _pct_ci(rma_b),
            "tail_bust_rate": _pct_ci(bust_b),
            "p_rma_two": _p_two(rma_b),
        }

    return dict(point=point, ci_gid=boot("gid", seed),
                ci_date=boot("slate_date", seed + 100003))


def tail_stats(df, B=1000, seed=0):
    """Calibration + tail-bust stats for a subset (same layout as calibration_cell)."""
    return calibration_cell(df, B=B, seed=seed)


# ---------------------------------------------------------------------------
# Multiplicity adjustment
# ---------------------------------------------------------------------------
def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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
    p = np.asarray(pvals, dtype=float)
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
