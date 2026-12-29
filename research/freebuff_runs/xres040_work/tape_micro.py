#!/usr/bin/env python3
"""XRES-040 tape microstructure diagnostics from ess001_trades.parquet.

Read-only. Computes:
  * Kyle's lambda from trade-tape bins at 60s and 300s (signed taker flow Q,
    price change dp, rolling regression through origin, R^2);
  * Hawkes-style clustering proxy from 10s bin counts (branching-ratio proxy
    = 1 - 1/Fano, >0.8 means strong overdispersion);
  * joins trailing features (strictly before entry ts) to XRES-040 entries for
    ticker overlap, and writes compact summary + overlap table.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "xres040_work"
TAPE = HERE / "ess001_trades.parquet"
ENTRIES = WORK / "panel_entries.parquet"


def log(m):
    print(f"[XRES-040 tape] {m}", flush=True)


def rolling_features_for_ticker(df, entry_times, bin_s, roll_bins):
    """Trade-bin rolling lambda/R2 and Hawkes proxy for one ticker.

    df: trades sorted by ts with columns ts_epoch, yes_px, signed_count.
    Returns arrays for entry_times (epoch seconds).
    """
    if len(df) == 0:
        return {k: np.full(len(entry_times), np.nan) for k in
                ["lam", "r2", "hawkes", "n_trades"]}
    t0 = df["ts_epoch"].to_numpy(float)
    p = df["yes_px"].to_numpy(float)
    q = df["signed_count"].to_numpy(float)
    b = np.floor(t0 / bin_s).astype(np.int64) * bin_s
    order = np.argsort(t0)
    t0, p, q, b = t0[order], p[order], q[order], b[order]
    # aggregate by bin
    uniq, idx, inv = np.unique(b, return_index=True, return_inverse=True)
    # last price and last trade time per bin
    nb = len(uniq)
    p_bin = np.zeros(nb); q_bin = np.zeros(nb); end_ts = np.zeros(nb); cnt = np.zeros(nb)
    for j in range(nb):
        m = (inv == j)
        p_bin[j] = p[m][-1]
        q_bin[j] = q[m].sum()
        end_ts[j] = t0[m][-1]
        cnt[j] = m.sum()
    dp = np.diff(p_bin, prepend=np.nan)
    qb = q_bin
    # rolling sums over trailing roll_bins bins (including current)
    qdp = np.where(np.isfinite(dp), qb * dp, 0.0)
    q2 = np.where(np.isfinite(dp), qb * qb, 0.0)
    dp2 = np.where(np.isfinite(dp), dp * dp, 0.0)
    valid = np.isfinite(dp).astype(float)
    def roll(a):
        c = np.concatenate([[0.0], np.cumsum(a)])
        out = np.empty(len(a))
        for i in range(len(a)):
            lo = max(0, i - roll_bins + 1)
            out[i] = c[i + 1] - c[lo]
        return out
    sxy, sxx, syy, nv = roll(qdp), roll(q2), roll(dp2), roll(valid)
    lam = np.where((sxx > 1e-12) & (nv >= 2), sxy / sxx, np.nan)
    r2 = np.where((sxx > 1e-12) & (syy > 1e-12) & (nv >= 2),
                  (sxy * sxy) / (sxx * syy), np.nan)
    # Hawkes proxy on 10s bins over trailing 10*roll_bins window (~ 10 min * roll)
    # Use counts in 10s bins ending at each trade's 10s bin.
    b10 = np.floor(t0 / 10.0).astype(np.int64)
    u10, inv10 = np.unique(b10, return_inverse=True)
    # count per 10s bin
    c10 = np.bincount(inv10)
    # assign to trade positions
    trade_c10_ts = u10[inv10] * 10.0
    # rolling Fano over last N10 = max(12, 10*roll_bins/10?) bins ending at entry time
    N10 = int(max(12, min(180, 10 * roll_bins / max(bin_s / 10.0, 1.0))))
    # compute cumulative counts over consecutive 10s bins (include zero bins via index offsets)
    # simpler: for each query, gather counts in [t - N10*10, t)
    cumc = np.concatenate([[0.0], np.cumsum(c10)])
    start_idx = np.searchsorted(u10, 0)  # not used; compute per query directly from trades
    out = {k: np.full(len(entry_times), np.nan) for k in
           ["lam", "r2", "hawkes", "n_trades"]}
    for ii, qt in enumerate(entry_times):
        # last completed bin strictly before qt
        k = np.searchsorted(end_ts, qt, side="left") - 1
        if k < 0:
            continue
        out["lam"][ii] = lam[k]
        out["r2"][ii] = r2[k]
        out["n_trades"][ii] = cnt[max(0, k - roll_bins + 1):k + 1].sum()
        # hawkes: counts of trades in 10s bins in trailing 600s before qt
        lo_t = qt - 600.0
        m = (t0 >= lo_t) & (t0 < qt)
        if m.sum() < 5:
            continue
        # 10s bins from lo_t to qt (60 bins), count occupancy
        bins = np.floor((t0[m] - lo_t) / 10.0).astype(int)
        counts = np.bincount(bins, minlength=60)
        mu = counts.mean(); var = counts.var()
        if mu > 0:
            fano = var / mu
            out["hawkes"][ii] = max(0.0, 1.0 - 1.0 / fano) if fano > 1 else 0.0
    return out


def main():
    log("loading tape ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    tape = con.execute(f"""
        SELECT ticker, series, CAST(trade_ts AS TIMESTAMPTZ) AS ts,
               side, p_maker, p_taker, count, is_block
        FROM read_parquet('{TAPE}')
        WHERE trade_ts IS NOT NULL AND count > 0
          AND NOT coalesce(is_block, false)
    """).fetchdf()
    tape["ts"] = pd.to_datetime(tape["ts"], utc=True)
    tape = tape.sort_values(["ticker", "ts"]).reset_index(drop=True)
    tape["ts_epoch"] = tape["ts"].astype("int64") / 1e9
    # yes-side trade price and taker-signed count:
    # side is maker side; taker=yes when maker side=no -> +count, else -count.
    tape["yes_px"] = np.where(tape["side"].to_numpy() == "no",
                              tape["p_taker"].to_numpy(), tape["p_maker"].to_numpy()).astype(float)
    tape["signed_count"] = np.where(tape["side"].to_numpy() == "no",
                                    tape["count"].to_numpy(), -tape["count"].to_numpy()).astype(float)
    log(f"trades={len(tape):,} tickers={tape['ticker'].nunique():,} dates={tape['ts'].dt.date.nunique()}")

    # aggregate tape-level distribution by series (diagnostic)
    series_stats = {}
    for s, g in tape.groupby("series"):
        if len(g) < 50:
            continue
        # sample one query per ticker at mid time for distribution
        vals_l60, vals_l300, vals_r2, vals_hk = [], [], [], []
        for tk, gg in g.groupby("ticker"):
            if len(gg) < 20:
                continue
            mid_t = gg["ts_epoch"].iloc[len(gg) // 2]
            f60 = rolling_features_for_ticker(gg, np.array([mid_t]), 60, 12)
            f300 = rolling_features_for_ticker(gg, np.array([mid_t]), 300, 12)
            vals_l60.append(f60["lam"][0]); vals_l300.append(f300["lam"][0])
            vals_r2.append(f300["r2"][0]); vals_hk.append(f300["hawkes"][0])
        def q(a, p):
            a = np.asarray(a, float); a = a[np.isfinite(a)]
            return float(np.percentile(a, p)) if len(a) else None
        series_stats[s] = {
            "n_trades": int(len(g)),
            "n_tickers": int(g["ticker"].nunique()),
            "lambda_60s_p50": q(vals_l60, 50), "lambda_60s_p85": q(vals_l60, 85),
            "lambda_300s_p50": q(vals_l300, 50), "lambda_300s_p85": q(vals_l300, 85),
            "r2_300s_p50": q(vals_r2, 50),
            "hawkes_proxy_p50": q(vals_hk, 50), "hawkes_proxy_p85": q(vals_hk, 85),
            "hawkes_gt_0_8_share": float(np.mean(np.asarray(vals_hk)[np.isfinite(vals_hk)] > 0.8))
            if np.isfinite(vals_hk).any() else None,
        }
    log(f"series stats computed: {list(series_stats.keys())}")

    # overlap with XRES-040 entries
    ent = pd.read_parquet(ENTRIES, columns=[
        "ticker", "side", "regime", "ts", "gid", "slate_et", "sport", "series",
        "model_p", "hit", "bid", "ask", "future_min_ask", "fill_bid"])
    ent["ts"] = pd.to_datetime(ent["ts"], utc=True)
    ent["ts_epoch"] = ent["ts"].astype("int64") / 1e9
    tape_tickers = set(tape["ticker"].unique())
    ov = ent[ent["ticker"].isin(tape_tickers)].copy()
    log(f"overlap entries={len(ov):,} tickers={ov['ticker'].nunique()} "
        f"regimes={ov['regime'].value_counts().to_dict()}")
    rows = []
    for tk, g in ov.groupby("ticker"):
        tg = tape[tape["ticker"] == tk]
        et = g["ts_epoch"].to_numpy(float)
        f60 = rolling_features_for_ticker(tg, et, 60, 12)
        f300 = rolling_features_for_ticker(tg, et, 300, 12)
        g = g.copy()
        g["tape_lambda_60"] = f60["lam"]
        g["tape_lambda_300"] = f300["lam"]
        g["tape_r2_60"] = f60["r2"]
        g["tape_r2_300"] = f300["r2"]
        g["tape_hawkes"] = f300["hawkes"]
        g["tape_n_trades_300"] = f300["n_trades"]
        rows.append(g)
    ov = pd.concat(rows, ignore_index=True) if rows else ov
    keep = ["ticker", "side", "regime", "ts", "gid", "slate_et", "sport", "series",
            "model_p", "hit", "bid", "ask", "future_min_ask", "fill_bid",
            "tape_lambda_60", "tape_lambda_300", "tape_r2_60", "tape_r2_300",
            "tape_hawkes", "tape_n_trades_300"]
    ov[keep].to_parquet(WORK / "tape_overlap.parquet", index=False)
    summary = {
        "n_trades": int(len(tape)),
        "n_tickers": int(tape["ticker"].nunique()),
        "n_series": int(tape["series"].nunique()),
        "series_stats": series_stats,
        "overlap_entries": int(len(ov)),
        "overlap_tickers": int(ov["ticker"].nunique()) if len(ov) else 0,
        "overlap_regimes": ov["regime"].value_counts().to_dict() if len(ov) else {},
        "overlap_lambda300_nonnull": float(ov["tape_lambda_300"].notna().mean()) if len(ov) else None,
        "overlap_r2_300_mean": float(ov["tape_r2_300"].mean()) if len(ov) else None,
        "overlap_hawkes_gt_0_8_share": float((ov["tape_hawkes"] > 0.8).mean()) if len(ov) else None,
    }
    with open(WORK / "tape_summary.json", "w") as fh:
        json.dump(summary, fh, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
