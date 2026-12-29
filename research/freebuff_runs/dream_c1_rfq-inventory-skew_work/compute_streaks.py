#!/usr/bin/env python3
"""Agent37 job: compute ask-revision streak features on the liquid quote panel and join to shadow_sim.

Reads AGENT37_INPUT_DIR/{quote_panel_liquid.parquet,shadow_sim.parquet}, writes compact parquet + json
to AGENT37_OUTPUT_DIR. Intraday quote-revision only; no outcome/lookahead inputs are used here.
"""
import json
import os

import numpy as np
import pandas as pd

IN = os.environ.get("AGENT37_INPUT_DIR", ".")
OUT = os.environ.get("AGENT37_OUTPUT_DIR", ".")
MAX_GAP_MIN = 360.0
GAP_NS = int(MAX_GAP_MIN * 60 * 1e9)


def streaks(vals, gaps_ns):
    """Signed consecutive same-sign non-zero revision streak; resets on zero or gap > MAX_GAP."""
    n = len(vals)
    out = np.zeros(n, dtype=np.float32)
    run = 0
    last = 0
    for i in range(n):
        v = vals[i]
        if not np.isfinite(v) or gaps_ns[i] > GAP_NS:
            out[i] = 0.0
            run = 0
            last = 0
            continue
        if v == 0:
            out[i] = 0.0
            run = 0
            last = 0
            continue
        s = 1 if v > 0 else -1
        if s == last:
            run += 1
        else:
            run = 1
            last = s
        out[i] = s * run
    return out


def compute_panel(panel):
    panel = panel.sort_values(["ticker", "ts_epoch"]).reset_index(drop=True)
    panel["ts"] = pd.to_datetime(panel["ts_epoch"], unit="s", utc=True)
    g = panel.groupby("ticker", sort=False)
    prev_ts = g["ts"].shift(1)
    prev_bid = g["yes_bid"].shift(1)
    prev_ask = g["yes_ask"].shift(1)
    gap = (panel["ts"] - prev_ts).dt.total_seconds() / 60.0
    panel["gap_prev_min"] = gap
    step_ok = gap <= MAX_GAP_MIN
    panel["d_ask"] = np.where(step_ok, ((panel["yes_ask"] - prev_ask) * 100.0).round(), np.nan)
    panel["d_bid"] = np.where(step_ok, ((panel["yes_bid"] - prev_bid) * 100.0).round(), np.nan)
    panel["mid"] = (panel["yes_ask"] + panel["yes_bid"]) / 2.0
    # next snapshot (strictly later, same ticker)
    nxt_ts = g["ts"].shift(-1)
    nxt_mid = g["mid"].shift(-1)
    nxt_ask = g["yes_ask"].shift(-1)
    panel["gap_next_min"] = (nxt_ts - panel["ts"]).dt.total_seconds() / 60.0
    panel["d_next_mid"] = ((nxt_mid - panel["mid"]) * 100.0)
    panel["d_next_ask"] = ((nxt_ask - panel["yes_ask"]) * 100.0)
    panel.loc[panel["gap_next_min"] > MAX_GAP_MIN, ["d_next_mid", "d_next_ask"]] = np.nan

    n = len(panel)
    sa = np.zeros(n, dtype=np.float32)
    sao = np.zeros(n, dtype=np.float32)
    sb = np.zeros(n, dtype=np.float32)
    sbo = np.zeros(n, dtype=np.float32)
    # group boundaries via ticker codes for speed
    codes, uniq = pd.factorize(panel["ticker"], sort=False)
    bounds = np.flatnonzero(np.diff(codes)) + 1
    starts = np.concatenate([[0], bounds])
    ends = np.concatenate([bounds, [n]])
    d_ask = panel["d_ask"].to_numpy(float)
    d_bid = panel["d_bid"].to_numpy(float)
    gap_ns = (panel["gap_prev_min"].fillna(1e9).to_numpy(float) * 60.0 * 1e9).astype(np.int64)
    d_ask_only = np.where(np.isfinite(d_ask) & np.isfinite(d_bid) & (d_bid == 0), d_ask, np.nan)
    d_bid_only = np.where(np.isfinite(d_bid) & np.isfinite(d_ask) & (d_ask == 0), d_bid, np.nan)
    for s0, e0 in zip(starts, ends):
        sa[s0:e0] = streaks(d_ask[s0:e0], gap_ns[s0:e0])
        sao[s0:e0] = streaks(d_ask_only[s0:e0], gap_ns[s0:e0])
        sb[s0:e0] = streaks(d_bid[s0:e0], gap_ns[s0:e0])
        sbo[s0:e0] = streaks(d_bid_only[s0:e0], gap_ns[s0:e0])
    panel["streak_ask"] = sa
    panel["streak_askonly"] = sao
    panel["streak_bid"] = sb
    panel["streak_bidonly"] = sbo
    return panel


def _find(name):
    direct = os.path.join(IN, name)
    if os.path.exists(direct):
        return direct
    for root, _, files in os.walk(IN):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


def main():
    panel = pd.read_parquet(_find("quote_panel_liquid.parquet"))
    panel = compute_panel(panel)
    shadow = pd.read_parquet(_find("shadow_sim.parquet"))

    # ---- event table: all rows with a signal of |streak| >= 2 ----
    sig = (panel["streak_ask"].abs() >= 2) | (panel["streak_askonly"].abs() >= 2)
    ev = panel.loc[sig].copy()
    ev["sign_ask"] = np.sign(ev["streak_ask"])
    ev["sign_askonly"] = np.sign(ev["streak_askonly"])
    ev["rev_mid_ask"] = np.where(
        ev["streak_ask"].abs() >= 2,
        -np.sign(ev["streak_ask"]) * ev["d_next_mid"], np.nan)
    ev["rev_ask_ask"] = np.where(
        ev["streak_ask"].abs() >= 2,
        -np.sign(ev["streak_ask"]) * ev["d_next_ask"], np.nan)
    ev["rev_mid_askonly"] = np.where(
        ev["streak_askonly"].abs() >= 2,
        -np.sign(ev["streak_askonly"]) * ev["d_next_mid"], np.nan)
    ev["rev_ask_askonly"] = np.where(
        ev["streak_askonly"].abs() >= 2,
        -np.sign(ev["streak_askonly"]) * ev["d_next_ask"], np.nan)
    ev_cols = ["ticker", "ts_epoch", "slate_date", "series", "sport", "gid",
               "yes_bid", "yes_ask", "mid", "minutes_to_tip",
               "streak_ask", "streak_askonly", "gap_prev_min", "gap_next_min",
               "d_next_mid", "d_next_ask",
               "rev_mid_ask", "rev_ask_ask", "rev_mid_askonly", "rev_ask_askonly"]
    ev_out = ev[ev_cols].copy()
    ev_path = os.path.join(OUT, "streak_events.parquet")
    ev_out.to_parquet(ev_path, index=False)

    # ---- join side-specific streaks to shadow_sim entry snapshots ----
    key = panel[["ticker", "ts_epoch", "streak_ask", "streak_askonly",
                 "streak_bid", "streak_bidonly"]].copy()
    sh = shadow.copy()
    sh["ts_epoch"] = sh["entry_ts"].astype("int64")
    m = sh.merge(key, on=["ticker", "ts_epoch"], how="left")
    matched = m["streak_ask"].notna() | m["streak_bid"].notna()
    # is_yes == 1 -> own-side ask streak = yes ask streak; side no -> no_ask = 1 - yes_bid
    is_yes = (m["side"].astype(str) == "yes")
    m["side_ask_streak"] = np.where(is_yes, m["streak_ask"], -m["streak_bid"]).astype("float32")
    m["side_askonly_streak"] = np.where(is_yes, m["streak_askonly"], -m["streak_bidonly"]).astype("float32")
    m["streak_matched"] = matched.astype(int)
    sh_out = m[["ticker", "tid", "gid", "slate_date", "series", "sport", "side",
                "entry_ts", "tip_ts", "minutes_to_tip", "L", "ask", "bid", "spread",
                "hit", "model_p", "min_side_ask_pretip", "fill_at_L", "fill_at_L_plus_1c",
                "side_ask_streak", "side_askonly_streak", "streak_matched"]].copy()
    sh_path = os.path.join(OUT, "shadow_streaks.parquet")
    sh_out.to_parquet(sh_path, index=False)

    summary = {
        "panel_rows": int(len(panel)),
        "panel_tickers": int(panel["ticker"].nunique()),
        "panel_et_dates": int(panel["slate_date"].nunique()),
        "panel_date_min": str(panel["slate_date"].min()),
        "panel_date_max": str(panel["slate_date"].max()),
        "event_rows_abs_streak_ge2": int(len(ev_out)),
        "event_tickers": int(ev_out["ticker"].nunique()),
        "events_streak_ask_ge2": int((ev_out["streak_ask"].abs() >= 2).sum()),
        "events_streak_ask_ge3": int((ev_out["streak_ask"].abs() >= 3).sum()),
        "events_streak_askonly_ge2": int((ev_out["streak_askonly"].abs() >= 2).sum()),
        "events_streak_askonly_ge3": int((ev_out["streak_askonly"].abs() >= 3).sum()),
        "events_with_next_quote_ask_ge2": int(ev_out["rev_mid_ask"].notna().sum()),
        "shadow_rows": int(len(sh_out)),
        "shadow_matched_rows": int(matched.sum()),
        "shadow_match_rate": float(matched.mean()),
        "shadow_side_streak_le_m2": int((sh_out["side_ask_streak"] <= -2).sum()),
        "shadow_side_streak_le_m3": int((sh_out["side_ask_streak"] <= -3).sum()),
        "shadow_side_askonly_streak_le_m2": int((sh_out["side_askonly_streak"] <= -2).sum()),
        "shadow_side_askonly_streak_le_m3": int((sh_out["side_askonly_streak"] <= -3).sum()),
        "streak_ask_abs_value_counts": {str(k): int(v) for k, v in
            panel["streak_ask"].abs().value_counts().sort_index().head(12).items()},
        "streak_askonly_abs_value_counts": {str(k): int(v) for k, v in
            panel["streak_askonly"].abs().value_counts().sort_index().head(12).items()},
        "gap_prev_min_median": float(panel["gap_prev_min"].median()),
        "gap_next_min_median": float(panel["gap_next_min"].median()),
    }
    with open(os.path.join(OUT, "compute_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
