#!/usr/bin/env python3
"""XRES-LIVE-2137144555770396715 — Price-band profit decomposition & two-sided
passive ladder research worker (runs on Agent37 Tier 2 sandbox).

Reads exported research inputs from AGENT37_INPUT_DIR and writes one compact JSON
to AGENT37_OUTPUT_DIR. No live wiring, no DB writes, no bets, no API calls.

Inputs (uploaded flat into AGENT37_INPUT_DIR):
  ess001_trades.parquet            real Kalshi public sports trade tape (maker+taker)
  shadow_sim.parquet               FBQ-404 real-Kalshi pre-tip fill cache (mandatory)
  maker_fill_simulator.py          FBQ-400 reusable fill/adverse-selection simulator
  f3_audit.parquet                 F3 Dec-2026 real Kalshi asks (18 ET dates)
  fs_parlay_forward_legs.parquet  real kalshi_ask forward legs (57 ET dates)
  kalshi_k_quotes.parquet          MLB K-prop real Kalshi pregame bid/ask + min ask
  consensus_main_slim.parquet      real-vig book consensus_main (NBA, 3 seasons)
  kalshi_ingame.parquet            in-game Kalshi quotes (volatility/volume regime)
  game_start_map.parquet           event occurrence_datetime (optional)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

T0 = time.time()
IN = Path(os.environ["AGENT37_INPUT_DIR"]) if "AGENT37_INPUT_DIR" in os.environ else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if "AGENT37_OUTPUT_DIR" in os.environ else IN
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN))
import maker_fill_simulator as mfs  # noqa: E402

ET = ZoneInfo("America/New_York")
B_BOOT = 1000
B_SUB = 500
SEED = 2137144555
HOLDOUT = "2026-12-27"
STUDY = "XRES-LIVE-2137144555770396715"
NOV_BAD = {"11-28", "11-29"}
Z = 1.959963984540054

SPORT_OF_SERIES = {
    "KXNBAGAME": "NBA", "KXNBAPTS": "NBA", "KXNBAREB": "NBA", "KXNBA1H": "NBA",
    "KXNHLGAME": "NHL", "KXNCAAMBGAME": "NCAAB", "KXNFLGAME": "NFL",
    "KXATPMATCH": "Tennis",
}
CORE6 = ["NBA", "NFL", "MLB", "NHL", "NCAAB", "Tennis"]

BAND_EDGES = [i * 0.05 for i in range(21)]
BAND_LABELS = [f"{i*5}-{i*5+5}" for i in range(20)]


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def to_epoch_s(s):
    t = pd.to_datetime(s, utc=True, format="ISO8601")
    return ((t - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)).astype("int64")


def band_of(p):
    p = np.asarray(p, dtype=float)
    idx = np.clip(np.floor(p * 20.0 + 1e-9).astype(int), 0, 19)
    return idx


def band_subset(df, lo, hi):
    """Inclusive cheapest edge, exclusive upper edge except last band."""
    p = df["price"].to_numpy(float)
    if hi >= 1.0:
        return df[(p >= lo - 1e-9) & (p <= 1.0 + 1e-9)]
    return df[(p >= lo - 1e-9) & (p < hi - 1e-9)]


# ---------------------------------------------------------------------------
# Cluster-robust inference (analytic, event-clustered)
# ---------------------------------------------------------------------------
def cluster_ratio_ci(profit, cap, groups):
    P = np.asarray(profit, float)
    C = np.asarray(cap, float)
    G_rows = np.asarray(groups, dtype=object)
    totC = float(C.sum())
    if totC <= 0 or len(P) == 0:
        return None
    roi = float(P.sum() / totC)
    dfg = pd.DataFrame({"g": G_rows, "p": P, "c": C})
    agg = dfg.groupby("g", sort=False)[["p", "c"]].sum()
    G = len(agg)
    if G > 1:
        resid = agg["p"].to_numpy() - roi * agg["c"].to_numpy()
        var = (G / (G - 1.0)) * float(np.sum(resid ** 2)) / (totC * totC)
        se = math.sqrt(max(var, 0.0))
    else:
        se = float("nan")
    if se and math.isfinite(se) and se > 0:
        lo = roi - Z * se
        hi = roi + Z * se
        p_one = 0.5 * math.erfc(roi / (se * math.sqrt(2.0)))
        t = roi / se
    else:
        lo = hi = p_one = t = None
    return {"roi": roi, "ci_lo": lo, "ci_hi": hi, "se": (se if se and math.isfinite(se) else None),
            "p_one": p_one, "t": t, "n_groups": int(G)}


def cluster_mean_ci(val, groups):
    V = np.asarray(val, float)
    ok = np.isfinite(V)
    if ok.sum() == 0:
        return None
    V = V[ok]
    G_rows = np.asarray(groups, dtype=object)[ok]
    n = len(V)
    mu = float(V.mean())
    dfg = pd.DataFrame({"g": G_rows, "v": V})
    agg = dfg.groupby("g", sort=False)["v"].agg(["sum", "count"])
    G = len(agg)
    if G > 1:
        resid = agg["sum"].to_numpy() - mu * agg["count"].to_numpy()
        var = (G / (G - 1.0)) * float(np.sum(resid ** 2)) / (n * n)
        se = math.sqrt(max(var, 0.0))
    else:
        se = float("nan")
    if se and math.isfinite(se) and se > 0:
        lo = mu - Z * se
        hi = mu + Z * se
        p_two = 2.0 * 0.5 * math.erfc(abs(mu) / (se * math.sqrt(2.0)))
        t = mu / se
    else:
        lo = hi = p_two = t = None
    return {"mean": mu, "ci_lo": lo, "ci_hi": hi, "se": (se if se and math.isfinite(se) else None),
            "p_two": p_two, "t": t, "n_groups": int(G)}


def ratio_cell(df, profit_col, cap_col, gcol="gid"):
    if df is None or len(df) == 0:
        return None
    r = cluster_ratio_ci(df[profit_col].to_numpy(), df[cap_col].to_numpy(), df[gcol].to_numpy())
    if r is None:
        return None
    out = {
        "n": int(len(df)),
        "contracts": float(df["count"].sum()) if "count" in df.columns else None,
        "hit": float(df["outcome"].mean()) if "outcome" in df.columns else None,
        "mean_price": float(df["price"].mean()),
        "roi": r["roi"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
        "se": r["se"], "p_one": r["p_one"], "t": r["t"],
        "n_groups": r["n_groups"],
    }
    return out


# ---------------------------------------------------------------------------
# Regime features from in-game Kalshi quote tape
# ---------------------------------------------------------------------------
def build_regime_features(ingame_path):
    cols = ["league", "et_date", "event_id", "commence", "market", "side_k",
            "floor", "ts", "mid", "vol", "bid", "ask"]
    g = pd.read_parquet(ingame_path, columns=cols)
    g["et_date"] = g["et_date"].astype(str)
    # durations (minutes) from commence to last snapshot per event (h2h)
    g["comm_s"] = to_epoch_s(g["commence"])
    dur = (g.groupby(["league", "et_date", "event_id"])
             .agg(max_ts=("ts", "max"), comm=("comm_s", "first"), n=("ts", "size"))
             .reset_index())
    dur["dur_min"] = (dur["max_ts"] - dur["comm"]) / 60.0
    dur = dur[(dur["dur_min"] > 30) & (dur["dur_min"] < 300)]
    dur_sport = dur.groupby("league")["dur_min"].median().to_dict()

    # day x sport regime features from h2h quotes
    x = g[g["market"] == "h2h"].sort_values(["event_id", "ts"])
    x = x.copy()
    x["dmid"] = x.groupby("event_id")["mid"].diff().abs()
    ev = x.groupby(["league", "et_date", "event_id"]).agg(
        dmid_mean=("dmid", "mean"), vol_last=("vol", "max")).reset_index()
    day = ev.groupby(["league", "et_date"]).agg(
        vol_metric=("dmid_mean", "mean"),
        volume_metric=("vol_last", "sum"),
        events=("event_id", "nunique")).reset_index()
    # league-specific medians for high/low regime
    med = day.groupby("league").agg(vol_med=("vol_metric", "median"),
                                    volu_med=("volume_metric", "median")).reset_index()
    day = day.merge(med, on="league", how="left")
    day["vol_hi"] = (day["vol_metric"] > day["vol_med"]).astype(int)
    day["volume_hi"] = (day["volume_metric"] > day["volu_med"]).astype(int)
    return day, dur_sport


# ---------------------------------------------------------------------------
# Module 1: real Kalshi public trade tape, 5c bands x sport x live/pregame x month
# ---------------------------------------------------------------------------
def analyse_tape(path, dur_sport, variants):
    log("loading ess001 trade tape ...")
    cols = ["series", "gid", "close_time", "period", "trade_ts", "time_bucket",
            "p_maker", "p_taker", "outcome", "taker_win", "count", "is_block",
            "maker_profit_1usd", "maker_cap_1usd", "taker_profit_1usd", "taker_cap_1usd"]
    df = pd.read_parquet(path, columns=cols)
    df = df[~df["is_block"]].copy()
    df["sport"] = df["series"].map(SPORT_OF_SERIES)
    df = df[df["sport"].notna()].copy()
    # ET slate date from close_time (UTC -> America/New_York)
    ct = pd.to_datetime(df["close_time"], utc=True, format="ISO8601")
    df["slate_date"] = ct.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["slate_month"] = df["slate_date"].str[:7]
    df = df[df["slate_date"] < HOLDOUT].copy()
    df = df[~df["slate_date"].str[5:].isin(list(NOV_BAD))].copy()
    df["trade_ts_s"] = to_epoch_s(df["trade_ts"])
    df["close_s"] = to_epoch_s(df["close_time"])
    # duration-calibrated live/pregame proxy
    s2l = {"NBA": "nba", "NHL": "nhl", "NCAAB": "ncaab", "NFL": "nfl"}
    dur = df["sport"].map(lambda s: dur_sport.get(s2l.get(s, ""), None))
    dur = dur.fillna(120.0)
    df["tip_est_s"] = df["close_s"] - (dur * 60.0)
    df["live_proxy"] = np.where(df["trade_ts_s"] >= df["tip_est_s"], "live", "pregame")
    log(f"  tape rows={len(df):,} dates={df['slate_date'].nunique()} "
        f"sports={df['sport'].value_counts().to_dict()} dur_sport={dur_sport}")

    # maker and taker views on their own price
    mk = df.copy()
    mk["price"] = mk["p_maker"]; mk["profit"] = mk["maker_profit_1usd"]
    mk["cap"] = mk["maker_cap_1usd"]; mk["hit"] = mk["outcome"]
    tk = df.copy()
    tk["price"] = tk["p_taker"]; tk["profit"] = tk["taker_profit_1usd"]
    tk["cap"] = tk["taker_cap_1usd"]; tk["hit"] = tk["taker_win"]

    out = {"coverage": {
        "rows": int(len(df)), "dates": int(df["slate_date"].nunique()),
        "date_min": df["slate_date"].min(), "date_max": df["slate_date"].max(),
        "sports": {k: int(v) for k, v in df["sport"].value_counts().items()},
        "periods": sorted(df["period"].dropna().unique().tolist()),
        "n_games": int(df["gid"].nunique()),
        "live_proxy_share": float((df["live_proxy"] == "live").mean()),
        "time_bucket": {k: int(v) for k, v in df["time_bucket"].value_counts().items()},
        "duration_min_by_sport": {k: float(v) for k, v in dur_sport.items()},
    }}

    def band_table(data, col, fam):
        rows = []
        for i, lab in enumerate(BAND_LABELS):
            sub = data[(data["price"] >= i * 0.05 - 1e-9) & (
                data["price"] < (i + 1) * 0.05 - 1e-9 if i < 19 else data["price"] <= 1.0 + 1e-9)]
            if len(sub) == 0:
                continue
            st = ratio_cell(sub, col, "cap", "gid")
            if st is None:
                continue
            st["band"] = lab
            st["mean_price_band"] = float(i * 0.05 + 0.025) if i < 19 else 0.975
            rows.append(st)
            add_variant(variants, f"{fam}_{lab}", fam, f"{fam} price band {lab}", st)
        return rows

    out["maker_band_5c"] = band_table(mk, "profit", "tape_maker_band_5c")
    out["taker_band_5c"] = band_table(tk, "profit", "tape_taker_band_5c")

    # per sport x band (maker)
    sp_rows = {}
    for sp in [s for s in CORE6 if s in set(df["sport"])]:
        d = mk[mk["sport"] == sp]
        sp_rows[sp] = band_table(d, "profit", f"tape_maker_{sp}_band_5c")
    out["maker_band_5c_by_sport"] = sp_rows

    # tail groups by sport (cheap<=30, mid, high>=90)
    def group_table(data, fam, group_col=None):
        rows = []
        groups = {"cheap_le30": (0.0, 0.30), "mid_30_70": (0.30, 0.70),
                  "high_ge70": (0.70, 0.90), "high_ge90": (0.90, 1.0001)}
        items = [("ALL", data)] if group_col is None else list(data.groupby(group_col))
        for gname, d0 in items:
            for gname2, (lo, hi) in groups.items():
                sub = band_subset(d0.assign(price=d0["price"]), lo, hi)
                if len(sub) == 0:
                    continue
                st = ratio_cell(sub, "profit", "cap", "gid")
                if st is None:
                    continue
                st["group"] = gname2
                st["segment"] = str(gname)
                rows.append(st)
                add_variant(variants, f"{fam}_{gname}_{gname2}", fam,
                            f"{fam} {gname} {gname2}", st)
        return rows

    out["maker_tail_pooled"] = group_table(mk, "tape_maker_tail")
    out["taker_tail_pooled"] = group_table(tk, "tape_taker_tail")
    out["maker_tail_by_sport"] = group_table(mk, "tape_maker_sport_tail", group_col="sport")

    # live vs pregame (duration proxy) and exact time_bucket
    out["maker_tail_by_live_proxy"] = group_table(mk, "tape_maker_liveproxy_tail", group_col="live_proxy")
    out["maker_tail_by_time_bucket"] = group_table(mk, "tape_maker_timebucket_tail", group_col="time_bucket")
    out["taker_tail_by_live_proxy"] = group_table(tk, "tape_taker_liveproxy_tail", group_col="live_proxy")

    # month (regime) cheap/high maker
    month_rows = []
    for m, d0 in mk.groupby("slate_month"):
        for gl, (lo, hi) in {"cheap_le30": (0, 0.30), "high_ge90": (0.90, 1.0001)}.items():
            sub = band_subset(d0, lo, hi)
            if len(sub) < 20:
                continue
            st = ratio_cell(sub, "profit", "cap", "gid")
            if st is None:
                continue
            st["month"] = m; st["group"] = gl
            month_rows.append(st)
            add_variant(variants, f"tape_maker_month_{m}_{gl}", "tape_maker_month",
                        f"tape maker month {m} {gl}", st)
    out["maker_month_cheap_high"] = month_rows

    # period (quarter / season) walk-forward for pre-registered cheap<=30 and high>=90 rules
    periods = sorted(df["period"].dropna().unique().tolist())
    per_rows = []
    for p in periods:
        d0 = mk[mk["period"] == p]
        for gl, (lo, hi) in {"cheap_le30": (0, 0.30), "high_ge90": (0.90, 1.0001)}.items():
            sub = band_subset(d0, lo, hi)
            if len(sub) == 0:
                continue
            st = ratio_cell(sub, "profit", "cap", "gid")
            if st is None:
                continue
            st["period"] = p; st["group"] = gl
            per_rows.append(st)
            add_variant(variants, f"tape_maker_period_{p}_{gl}", "tape_maker_period",
                        f"tape maker period {p} {gl}", st)
    out["maker_period_cheap_high"] = per_rows

    # forward OOS: last two chronological quarters as forward slice
    fwd_periods = periods[-2:] if len(periods) >= 2 else periods
    is_periods = [p for p in periods if p not in fwd_periods]
    fwd = {}
    for split_name, plist in [("IS", is_periods), ("FORWARD", fwd_periods)]:
        d0 = mk[mk["period"].isin(plist)]
        fwd[split_name] = {"periods": plist}
        for gl, (lo, hi) in {"cheap_le30": (0, 0.30), "high_ge90": (0.90, 1.0001)}.items():
            sub = band_subset(d0, lo, hi)
            st = ratio_cell(sub, "profit", "cap", "gid") if len(sub) else None
            if st:
                fwd[split_name][gl] = st
        for gl, (lo, hi) in {"cheap_le30": (0, 0.30), "high_ge90": (0.90, 1.0001)}.items():
            sub = band_subset(d0, lo, hi)
            if len(sub):
                st = ratio_cell(sub, "profit", "cap", "gid")
                if st:
                    add_variant(variants, f"tape_forward_{split_name}_{gl}", "tape_forward",
                                f"tape {split_name} {gl}", st)
    out["maker_forward_tape"] = fwd

    return out, df


# ---------------------------------------------------------------------------
# Module: real-Kalshi pregame ask panels (f3, forward legs, MLB, consensus_main)
# ---------------------------------------------------------------------------
def taker_roi_arrays(ask, hit, rate=0.07):
    """Flat-$1 stake taker ROI per row with exact ceil fee (contracts = 1/p)."""
    p = np.asarray(ask, float)
    y = np.asarray(hit, float)
    ok = np.isfinite(p) & np.isfinite(y) & (p > 0) & (p < 1)
    p = p[ok]; y = y[ok]
    contracts = 1.0 / p
    fee = np.ceil(rate * contracts * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    profit = contracts * (y - p) - fee
    cap = contracts * p + fee
    return profit, cap, ok


def ask_panel_analysis(df, price_col, hit_col, gid_col, date_col, sport_col,
                       fam, variants, label, month_col=None, season_col=None,
                       extra_groups=None):
    out = {"label": label, "coverage": {
        "rows": int(len(df)),
        "dates": int(df[date_col].nunique()) if date_col else None,
        "sports": {str(k): int(v) for k, v in df[sport_col].value_counts().items()} if sport_col and sport_col in df.columns else None,
    }}
    d = df.copy()
    d["price"] = pd.to_numeric(d[price_col], errors="coerce")
    d["hitv"] = pd.to_numeric(d[hit_col], errors="coerce")
    d = d[np.isfinite(d["price"]) & np.isfinite(d["hitv"]) & (d["price"] > 0) & (d["price"] < 1)].copy()
    prof, cap, _ = taker_roi_arrays(d["price"].to_numpy(), d["hitv"].to_numpy())
    d["profit"] = prof
    d["cap"] = cap
    gidx = d[gid_col].astype(str).to_numpy() if gid_col else d.index.astype(str).to_numpy()
    didx = d[date_col].astype(str).to_numpy() if date_col else gidx

    # 5c band table: ROI (taker) + calibration RMA (hit-ask)
    band_rows = []
    for i, lab in enumerate(BAND_LABELS):
        if i < 19:
            m = (d["price"] >= i * 0.05 - 1e-9) & (d["price"] < (i + 1) * 0.05 - 1e-9)
        else:
            m = (d["price"] >= i * 0.05 - 1e-9) & (d["price"] <= 1.0 + 1e-9)
        sub = d[m]
        if len(sub) == 0:
            continue
        r_roi = cluster_ratio_ci(sub["profit"].to_numpy(), sub["cap"].to_numpy(),
                                 sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
        r_rma = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                                sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
        row = {"band": lab, "n": int(len(sub)), "mean_ask": float(sub["price"].mean()),
               "hit_rate": float(sub["hitv"].mean()),
               "roi_taker": r_roi["roi"] if r_roi else None,
               "roi_lo": r_roi["ci_lo"] if r_roi else None,
               "roi_hi": r_roi["ci_hi"] if r_roi else None,
               "roi_p": r_roi["p_one"] if r_roi else None,
               "rma": r_rma["mean"] if r_rma else None,
               "rma_lo": r_rma["ci_lo"] if r_rma else None,
               "rma_hi": r_rma["ci_hi"] if r_rma else None,
               "rma_p": r_rma["p_two"] if r_rma else None}
        band_rows.append(row)
        add_variant(variants, f"{fam}_band_{lab}", fam, f"{label} ask band {lab}", {
            "n": row["n"], "roi": row["roi_taker"], "p_one": row["roi_p"]},
            extra={"rma": row["rma"]})
    out["band_5c"] = band_rows

    # tails: cheap<=30, >=90, >=95, >=80
    tails = {}
    for nm, m in [
        ("cheap_le30", d["price"] <= 0.30 + 1e-9),
        ("high_ge90", d["price"] >= 0.90 - 1e-9),
        ("high_ge95", d["price"] >= 0.95 - 1e-9),
        ("high_ge80", d["price"] >= 0.80 - 1e-9),
        ("all", np.ones(len(d), bool)),
    ]:
        sub = d[m]
        if len(sub) == 0:
            continue
        r_roi = cluster_ratio_ci(sub["profit"].to_numpy(), sub["cap"].to_numpy(),
                                 sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
        r_rma = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                                sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
        r_date = None
        if date_col:
            r_date = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                                     sub[date_col].astype(str).to_numpy())
        tails[nm] = {
            "n": int(len(sub)), "mean_ask": float(sub["price"].mean()),
            "hit_rate": float(sub["hitv"].mean()),
            "roi_taker": r_roi["roi"] if r_roi else None,
            "roi_lo": r_roi["ci_lo"] if r_roi else None,
            "roi_hi": r_roi["ci_hi"] if r_roi else None,
            "roi_p": r_roi["p_one"] if r_roi else None,
            "rma": r_rma["mean"] if r_rma else None,
            "rma_lo": r_rma["ci_lo"] if r_rma else None,
            "rma_hi": r_rma["ci_hi"] if r_rma else None,
            "rma_p": r_rma["p_two"] if r_rma else None,
            "rma_date_lo": r_date["ci_lo"] if r_date else None,
            "rma_date_hi": r_date["ci_hi"] if r_date else None,
            "n_games": int(sub[gid_col].nunique()) if gid_col else None,
            "n_dates": int(sub[date_col].nunique()) if date_col else None,
        }
        add_variant(variants, f"{fam}_tail_{nm}", fam, f"{label} tail {nm}", {
            "n": len(sub), "roi": tails[nm]["roi_taker"], "p_one": tails[nm]["roi_p"]},
            extra={"rma": tails[nm]["rma"]})
    out["tails"] = tails

    if sport_col and sport_col in d.columns:
        sp = {}
        for spn, d0 in d.groupby(sport_col):
            for nm, m in [("cheap_le30", d0["price"] <= 0.30 + 1e-9),
                          ("high_ge90", d0["price"] >= 0.90 - 1e-9)]:
                sub = d0[m]
                if len(sub) < 20:
                    continue
                r_roi = cluster_ratio_ci(sub["profit"].to_numpy(), sub["cap"].to_numpy(),
                                         sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
                r_rma = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                                        sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
                sp[f"{spn}_{nm}"] = {"n": int(len(sub)), "mean_ask": float(sub["price"].mean()),
                                     "hit_rate": float(sub["hitv"].mean()),
                                     "roi_taker": r_roi["roi"] if r_roi else None,
                                     "roi_p": r_roi["p_one"] if r_roi else None,
                                     "rma": r_rma["mean"] if r_rma else None,
                                     "rma_p": r_rma["p_two"] if r_rma else None}
                add_variant(variants, f"{fam}_{spn}_{nm}", fam, f"{label} {spn} {nm}",
                            {"n": len(sub), "roi": sp[f"{spn}_{nm}"]["roi_taker"],
                             "p_one": sp[f"{spn}_{nm}"]["roi_p"]})
        out["by_sport"] = sp

    if month_col and month_col in d.columns:
        mo = {}
        for mname, d0 in d.groupby(month_col):
            for nm, m in [("cheap_le30", d0["price"] <= 0.30 + 1e-9),
                          ("high_ge90", d0["price"] >= 0.90 - 1e-9)]:
                sub = d0[m]
                if len(sub) < 20:
                    continue
                r_roi = cluster_ratio_ci(sub["profit"].to_numpy(), sub["cap"].to_numpy(),
                                         sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
                r_rma = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                                        sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
                mo[f"{mname}_{nm}"] = {"n": int(len(sub)), "mean_ask": float(sub["price"].mean()),
                                       "hit_rate": float(sub["hitv"].mean()),
                                       "roi_taker": r_roi["roi"] if r_roi else None,
                                       "roi_p": r_roi["p_one"] if r_roi else None,
                                       "rma": r_rma["mean"] if r_rma else None}
                add_variant(variants, f"{fam}_month_{mname}_{nm}", fam,
                            f"{label} month {mname} {nm}",
                            {"n": len(sub), "roi": mo[f"{mname}_{nm}"]["roi_taker"],
                             "p_one": mo[f"{mname}_{nm}"]["roi_p"]})
        out["by_month"] = mo

    if season_col and season_col in d.columns:
        ss = {}
        for sn, d0 in d.groupby(season_col):
            for nm, m in [("cheap_le30", d0["price"] <= 0.30 + 1e-9),
                          ("high_ge90", d0["price"] >= 0.90 - 1e-9)]:
                sub = d0[m]
                if len(sub) == 0:
                    continue
                r_roi = cluster_ratio_ci(sub["profit"].to_numpy(), sub["cap"].to_numpy(),
                                         sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
                r_rma = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                                        sub[gid_col].astype(str).to_numpy() if gid_col else sub.index.astype(str))
                ss[f"{sn}_{nm}"] = {"n": int(len(sub)), "mean_ask": float(sub["price"].mean()),
                                    "hit_rate": float(sub["hitv"].mean()),
                                    "roi_taker": r_roi["roi"] if r_roi else None,
                                    "roi_p": r_roi["p_one"] if r_roi else None,
                                    "rma": r_rma["mean"] if r_rma else None}
                add_variant(variants, f"{fam}_season_{sn}_{nm}", fam,
                            f"{label} season {sn} {nm}",
                            {"n": len(sub), "roi": ss[f"{sn}_{nm}"]["roi_taker"],
                             "p_one": ss[f"{sn}_{nm}"]["roi_p"]})
        out["by_season"] = ss

    return out


# ---------------------------------------------------------------------------
# Module 2: two-sided passive ladder via maker_fill_simulator on shadow_sim
# ---------------------------------------------------------------------------
def analyse_shadow_ladder(path, regime_day, variants):
    log("loading shadow_sim and running maker_fill_simulator ...")
    s = mfs.standardize_shadow_cache(path)
    s["slate_date"] = s["slate_date"].astype(str)
    s = s[s["slate_date"] < HOLDOUT].copy()
    s["sport_u"] = s["sport"].astype(str).str.upper()
    log(f"  shadow rows={len(s):,} tickers={s['ticker'].nunique():,} dates={s['slate_date'].nunique()}")

    out = {"coverage": {
        "rows": int(len(s)), "tickers": int(s["ticker"].nunique()),
        "dates": int(s["slate_date"].nunique()),
        "date_list": sorted(s["slate_date"].unique().tolist()),
        "sports": {k: int(v) for k, v in s["sport_u"].value_counts().items()},
        "sides": {k: int(v) for k, v in s["side"].value_counts().items()},
        "median_minutes_to_tip": float(s["minutes_to_tip"].median()),
        "fill_rate_bid": float(s["fill_bid"].mean()),
        "fill_rate_bid1c": float(s["fill_1c"].mean()),
    }}

    VAR = {"bid": ("L_bid", "fill_bid"), "bid1c": ("L_1c", "fill_1c"),
           "bid1c_raw": ("L_1c_raw", "fill_1c_raw")}
    seed_ctr = [SEED]

    def next_seed():
        seed_ctr[0] += 1013
        return seed_ctr[0]

    def cell(df, variant, B=B_BOOT):
        if df is None or len(df) == 0:
            return None
        Lc, Fc = VAR[variant]
        return mfs.cell_stats(df, Lc, Fc, B=B, seed=next_seed(), include_date=True)

    # band 5c on L_bid (limit price)
    band_rows = []
    for variant in ["bid", "bid1c", "bid1c_raw"]:
        Lc, Fc = VAR[variant]
        for i, lab in enumerate(BAND_LABELS):
            if i < 19:
                m = (s[Lc] >= i * 0.05 - 1e-9) & (s[Lc] < (i + 1) * 0.05 - 1e-9)
            else:
                m = (s[Lc] >= i * 0.05 - 1e-9) & (s[Lc] <= 1.0 + 1e-9)
            sub = s[m]
            if len(sub) == 0:
                continue
            st = cell(sub, variant, B=B_SUB if len(sub) < 500 else B_BOOT)
            if st is None:
                continue
            pt = st["point"]
            row = {"variant": variant, "band": lab, "n": pt["n"], "n_fill": pt["n_fill"],
                   "fill_rate": pt["fill_rate"], "y_fill": pt["y_fill"], "y_all": pt["y_all"],
                   "adverse_vs_all": pt["adverse_vs_all"],
                   "roi_fill": pt["roi_fill_ceil"], "roi_uncond": pt["roi_uncond_ceil"],
                   "ci_gid_lo": st["ci_gid"].get("roi_fill_ceil", [None, None])[0],
                   "ci_gid_hi": st["ci_gid"].get("roi_fill_ceil", [None, None])[1],
                   "ci_date_lo": st["ci_date"].get("roi_fill_ceil", [None, None])[0],
                   "ci_date_hi": st["ci_date"].get("roi_fill_ceil", [None, None])[1],
                   "p_roi_fill_pos": st["ci_gid"].get("p_roi_fill_pos"),
                   "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates")}
            band_rows.append(row)
            add_variant(variants, f"shadow_ladder_{variant}_{lab}", "shadow_ladder_band",
                        f"shadow two-sided ladder {variant} L band {lab}",
                        {"n": pt["n"], "n_fill": pt["n_fill"], "roi": pt["roi_fill_ceil"],
                         "p_one": st["ci_gid"].get("p_roi_fill_pos")})
    out["ladder_band_5c"] = band_rows

    # tail groups
    def tail_cells(df, variant, tag, B=B_BOOT):
        Lc, Fc = VAR[variant]
        rows = []
        for nm, m in [
            ("cheap_le30", df[Lc] <= 0.30 + 1e-9),
            ("mid_30_70", (df[Lc] > 0.30 - 1e-9) & (df[Lc] < 0.70 - 1e-9)),
            ("high_ge70", df[Lc] >= 0.70 - 1e-9),
            ("high_ge90", df[Lc] >= 0.90 - 1e-9),
            ("all", np.ones(len(df), bool)),
        ]:
            sub = df[m]
            if len(sub) == 0:
                continue
            st = cell(sub, variant, B=B)
            if st is None:
                continue
            pt = st["point"]
            row = {"tag": tag, "variant": variant, "group": nm, "n": pt["n"],
                   "n_fill": pt["n_fill"], "fill_rate": pt["fill_rate"],
                   "y_fill": pt["y_fill"], "y_all": pt["y_all"],
                   "adverse_vs_all": pt["adverse_vs_all"],
                   "roi_fill": pt["roi_fill_ceil"], "roi_uncond": pt["roi_uncond_ceil"],
                   "ci_gid_lo": st["ci_gid"].get("roi_fill_ceil", [None, None])[0],
                   "ci_gid_hi": st["ci_gid"].get("roi_fill_ceil", [None, None])[1],
                   "ci_date_lo": st["ci_date"].get("roi_fill_ceil", [None, None])[0],
                   "ci_date_hi": st["ci_date"].get("roi_fill_ceil", [None, None])[1],
                   "p_roi_fill_pos": st["ci_gid"].get("p_roi_fill_pos"),
                   "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates")}
            rows.append(row)
            add_variant(variants, f"shadow_ladder_{tag}_{variant}_{nm}", "shadow_ladder_tail",
                        f"shadow two-sided ladder {tag} {variant} {nm}",
                        {"n": pt["n"], "n_fill": pt["n_fill"], "roi": pt["roi_fill_ceil"],
                         "p_one": st["ci_gid"].get("p_roi_fill_pos")})
        return rows

    out["ladder_tail_pooled"] = (tail_cells(s, "bid", "pooled") + tail_cells(s, "bid1c", "pooled")
                                   + tail_cells(s, "bid1c_raw", "pooled"))
    # by side and sport
    side_rows = []
    for sd in ["yes", "no"]:
        side_rows += tail_cells(s[s["side"] == sd], "bid", f"side_{sd}")
    out["ladder_tail_by_side"] = side_rows
    sp_rows = []
    for sp in ["NBA", "NCAAB", "NHL"]:
        sp_rows += tail_cells(s[s["sport_u"] == sp], "bid", f"sport_{sp}")
    out["ladder_tail_by_sport"] = sp_rows

    # P&L concentration by 5c band on filled bid orders (flat $1 stake per order)
    fee_m = mfs.maker_fee_ceil(s["L_bid"].to_numpy(float))
    cost = s["L_bid"].to_numpy(float) + fee_m
    hit = s["hit"].to_numpy(float)
    fill = s["fill_bid"].to_numpy(bool)
    pnl = np.where(fill, (hit - cost) / cost, 0.0)  # ROI per $1 staked, 0 if unfilled
    band_idx = band_of(s["L_bid"].to_numpy(float))
    pnl_by_band = {BAND_LABELS[i]: float(pnl[band_idx == i].sum()) for i in range(20)}
    fills_by_band = {BAND_LABELS[i]: int((fill & (band_idx == i)).sum()) for i in range(20)}
    total_pnl = float(pnl.sum())
    conc = []
    for lab in BAND_LABELS:
        conc.append({
            "band": lab,
            "pnl_share": (pnl_by_band[lab] / total_pnl if abs(total_pnl) > 1e-12 else None),
            "fill_share": (fills_by_band[lab] / max(int(fill.sum()), 1)),
            "pnl_flat1": pnl_by_band[lab],
            "fills": fills_by_band[lab],
        })
    out["pnl_concentration_bid"] = {
        "total_pnl_flat1": total_pnl, "total_fills": int(fill.sum()),
        "by_band": conc,
        "cheap_le30_pnl": float(pnl[s["L_bid"] <= 0.30].sum()),
        "cheap_le30_share": (float(pnl[s["L_bid"] <= 0.30].sum()) / total_pnl if abs(total_pnl) > 1e-12 else None),
        "high_ge90_pnl": float(pnl[s["L_bid"] >= 0.90].sum()),
        "high_ge90_share": (float(pnl[s["L_bid"] >= 0.90].sum()) / total_pnl if abs(total_pnl) > 1e-12 else None),
        "cheap_le30_fill_share": float((fill & (s["L_bid"] <= 0.30)).sum() / max(int(fill.sum()), 1)),
        "high_ge90_fill_share": float((fill & (s["L_bid"] >= 0.90)).sum() / max(int(fill.sum()), 1)),
        "note": "flat-$1 stake per filled resting bid; ROI=(hit-(L+fee))/(L+fee); fee=maker ceil 0.0175",
    }
    # two-sided both-sides-filled check per ticker
    ff = s[fill].groupby("ticker")["side"].nunique()
    both_tickers = set(ff[ff == 2].index)
    both_rows = s[s["ticker"].isin(both_tickers) & fill]
    out["two_sided_both_filled"] = {
        "n_tickers_both_filled": int(len(both_tickers)),
        "n_filled_orders": int(len(both_rows)),
        "pnl_flat1": float(pnl[s["ticker"].isin(both_tickers)].sum()),
        "roi": (float(((both_rows["hit"] - cost[s["ticker"].isin(both_tickers).to_numpy()]) /
                       cost[s["ticker"].isin(both_tickers).to_numpy()]).mean()) if len(both_rows) else None),
    }

    # regime conditioning: join day x sport volatility/volume regime from ingame
    reg = regime_day.copy()
    reg["sport_u"] = reg["league"].astype(str).str.upper()
    s2 = s.merge(reg[["sport_u", "et_date", "vol_metric", "volume_metric", "vol_hi", "volume_hi"]],
                 left_on=["sport_u", "slate_date"], right_on=["sport_u", "et_date"], how="left")
    matched = int(s2["vol_hi"].notna().sum())
    out["regime_coverage"] = {
        "matched_rows": matched, "unmatched_rows": int(len(s2) - matched),
        "matched_sports": sorted(s2.loc[s2["vol_hi"].notna(), "sport_u"].unique().tolist()),
        "note": "in-game Kalshi quote volatility/volume regime available for NBA/NHL overlap dates; NCAAB has no ingame regime on these dates",
    }
    regime_rows = []
    for regcol, regname in [("vol_hi", "volatility"), ("volume_hi", "volume")]:
        for lvl, lbl in [(1, "high"), (0, "low")]:
            d0 = s2[s2[regcol] == lvl]
            if len(d0) == 0:
                continue
            rows = tail_cells(d0, "bid", f"regime_{regname}_{lbl}")
            for r in rows:
                r["regime"] = regname; r["level"] = lbl
            regime_rows += rows
    out["ladder_tail_by_regime"] = regime_rows

    # forward OOS chronological split (first half dates IS, last half forward)
    dates = sorted(s["slate_date"].unique().tolist())
    half = len(dates) // 2
    is_dates = set(dates[:half]); fwd_dates = set(dates[half:])
    fwd = {"is_dates": sorted(is_dates), "forward_dates": sorted(fwd_dates)}
    for split, dset in [("IS", is_dates), ("FORWARD", fwd_dates)]:
        sub = s[s["slate_date"].isin(dset)]
        fwd[split] = {}
        for variant in ["bid", "bid1c", "bid1c_raw"]:
            Lc, Fc = VAR[variant]
            for nm, m in [("cheap_le30", sub[Lc] <= 0.30 + 1e-9),
                          ("high_ge90", sub[Lc] >= 0.90 - 1e-9)]:
                ss = sub[m]
                if len(ss) == 0:
                    continue
                # analytic cluster-robust t-stat on fill-conditional ROI
                Lv = ss[Lc].to_numpy(float)
                fv = ss[Fc].to_numpy(bool)
                hv = ss["hit"].to_numpy(float)
                fm = mfs.maker_fee_ceil(Lv)
                cst = Lv + fm
                ok = fv
                if ok.sum() == 0:
                    continue
                prof = (hv[ok] - cst[ok])
                cap = cst[ok]
                r = cluster_ratio_ci(prof, cap, ss["gid"].astype(str).to_numpy()[ok])
                if r is None:
                    continue
                fwd[split][f"{variant}_{nm}"] = {
                    "n": int(len(ss)), "n_fill": int(ok.sum()),
                    "fill_rate": float(ok.mean()),
                    "roi_fill": r["roi"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
                    "t": r["t"], "p_one": r["p_one"],
                }
                add_variant(variants, f"shadow_forward_{split}_{variant}_{nm}", "shadow_forward",
                            f"shadow {split} {variant} {nm}",
                            {"n": len(ss), "n_fill": int(ok.sum()), "roi": r["roi"],
                             "p_one": r["p_one"]})
    out["forward_oos"] = fwd
    return out


# ---------------------------------------------------------------------------
# Module: MLB pregame passive YES-bid fill simulation (real Kalshi quotes)
# ---------------------------------------------------------------------------
def analyse_mlb_passive(path, variants):
    log("loading MLB K-prop quote panel ...")
    cols = ["result", "tip_ts", "quote_ts", "yes_bid_pre", "yes_ask_pre",
            "min_yes_ask_pre", "min_yes_bid_pre", "n_pre_candles", "event_ticker", "ticker"]
    q = pd.read_parquet(path, columns=cols)
    q = q.dropna(subset=["yes_bid_pre", "yes_ask_pre", "min_yes_ask_pre", "tip_ts"]).copy()
    q["slate_date"] = (pd.to_datetime(q["tip_ts"], unit="s", utc=True)
                       .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    q = q[q["slate_date"] < HOLDOUT].copy()
    q["hit"] = (q["result"].astype(str).str.lower() == "yes").astype(int)
    q["ask"] = q["yes_ask_pre"].astype(float)
    q["bid"] = q["yes_bid_pre"].astype(float)
    q["gid"] = q["event_ticker"].astype(str)
    out = {"coverage": {"rows": int(len(q)), "dates": int(q["slate_date"].nunique()),
                        "events": int(q["gid"].nunique()),
                        "date_min": q["slate_date"].min(), "date_max": q["slate_date"].max(),
                        "sport": "MLB", "hit_rate": float(q["hit"].mean())}}

    # calibration/taker by ask band via panel helper
    mlb_cal = ask_panel_analysis(
        q, "ask", "hit", "gid", "slate_date", None, "mlb_ask", variants,
        "MLB K-prop YES ask", month_col=None)
    out["ask_calibration"] = mlb_cal

    # passive YES bid fill sim: L = yes_bid_pre (strict min ask <= L); L1c = min(bid+1c, ask-1c)
    res = {}
    for vname, Lcol in [("bid", "bid"), ("bid1c", "bid1c")]:
        if vname == "bid":
            L = q["bid"].to_numpy(float)
        else:
            L = np.minimum(q["bid"].to_numpy(float) + 0.01,
                           np.maximum(q["ask"].to_numpy(float) - 0.01, q["bid"].to_numpy(float)))
        fut = q["min_yes_ask_pre"].to_numpy(float)
        fill = fut <= L + 1e-9
        fee = mfs.maker_fee_ceil(L)
        cost = L + fee
        hit = q["hit"].to_numpy(float)
        rows = []
        for i, lab in enumerate(BAND_LABELS):
            if i < 19:
                m = (L >= i * 0.05 - 1e-9) & (L < (i + 1) * 0.05 - 1e-9)
            else:
                m = (L >= i * 0.05 - 1e-9) & (L <= 1.0 + 1e-9)
            if m.sum() == 0:
                continue
            fm = fill[m]
            n = int(m.sum()); nf = int(fm.sum())
            if nf == 0:
                continue
            prof = (hit[m][fm] - cost[m][fm]); cap = cost[m][fm]
            r = cluster_ratio_ci(prof, cap, q["gid"].to_numpy()[m][fm])
            if r is None:
                continue
            y_fill = float(hit[m][fm].mean()); y_all = float(hit[m].mean())
            row = {"variant": vname, "band": lab, "n": n, "n_fill": nf,
                   "fill_rate": float(fm.mean()), "y_fill": y_fill, "y_all": y_all,
                   "adverse_vs_all": y_fill - y_all,
                   "roi_fill": r["roi"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
                   "t": r["t"], "p_one": r["p_one"], "mean_L": float(L[m][fm].mean())}
            rows.append(row)
            add_variant(variants, f"mlb_passive_{vname}_{lab}", "mlb_passive_band",
                        f"MLB passive {vname} L band {lab}",
                        {"n": n, "n_fill": nf, "roi": r["roi"], "p_one": r["p_one"]})
        res[vname] = rows
    out["passive_ladder_band_5c"] = res
    return out


# ---------------------------------------------------------------------------
# Module: tape regime conditioning (event-level volatility & volume)
# ---------------------------------------------------------------------------
def analyse_tape_regime(df, variants):
    d = df.copy()
    d["price"] = d["p_maker"]
    # event-level volatility: range of maker price across trades; volume: sum contracts
    ev = d.groupby("gid").agg(prange=("p_maker", lambda s: float(s.max() - s.min())),
                              pstd=("p_maker", "std"),
                              contracts=("count", "sum"),
                              ntrades=("outcome", "size")).reset_index()
    ev["pstd"] = ev["pstd"].fillna(0.0)
    for col_def, name in [("prange", "vol_range"), ("contracts", "volume")]:
        med = ev[col_def].median()
        ev[f"{name}_hi"] = (ev[col_def] > med).astype(int)
    m = d.merge(ev[["gid", "vol_range_hi", "volume_hi", "prange", "contracts"]], on="gid", how="left")
    rows = []
    for col, nm in [("vol_range_hi", "volatility"), ("volume_hi", "volume")]:
        for lvl, lbl in [(1, "high"), (0, "low")]:
            d0 = m[m[col] == lvl]
            sub_c = d0[d0["p_maker"] <= 0.30 + 1e-9]
            sub_h = d0[d0["p_maker"] >= 0.90 - 1e-9]
            for gl, sub in [("cheap_le30", sub_c), ("high_ge90", sub_h)]:
                if len(sub) == 0:
                    continue
                r = cluster_ratio_ci(sub["maker_profit_1usd"].to_numpy(),
                                     sub["maker_cap_1usd"].to_numpy(),
                                     sub["gid"].to_numpy())
                if r is None:
                    continue
                row = {"regime": nm, "level": lbl, "group": gl, "n": int(len(sub)),
                       "roi": r["roi"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
                       "t": r["t"], "p_one": r["p_one"]}
                rows.append(row)
                add_variant(variants, f"tape_regime_{nm}_{lbl}_{gl}", "tape_regime",
                            f"tape event regime {nm} {lbl} {gl}",
                            {"n": len(sub), "roi": r["roi"], "p_one": r["p_one"]})
    return {"regime_conditioning": rows, "feature_defs": {
        "volatility": "event-level (gid) maker-price range across trade tape prints; median split",
        "volume": "event-level sum of trade contracts; median split",
        "note": "ex-post event descriptors (score-swing/volume proxy); no injury-news timestamp feed in exported data",
    }}


# ---------------------------------------------------------------------------
# Variant ledger collection
# ---------------------------------------------------------------------------
def add_variant(variants, variant_id, family, description, st, extra=None):
    row = {
        "variant_id": variant_id,
        "family": family,
        "description": description,
        "n": st.get("n"),
        "roi_post_fee": st.get("roi"),
        "p_value": st.get("p_one"),
    }
    if extra:
        row.update(extra)
    variants.append(clean(row))


def main():
    variants = []
    log("building in-game regime features ...")
    regime_day, dur_sport = build_regime_features(IN / "kalshi_ingame.parquet")
    log(f"  regime days={len(regime_day)} dur_sport={dur_sport}")

    results = {"study_id": STUDY, "generated_utc": pd.Timestamp.utcnow().isoformat()}

    tape_out, tape_df = analyse_tape(IN / "ess001_trades.parquet", dur_sport, variants)
    results["tape"] = tape_out

    log("analysing F3 real-Kalshi ask panel ...")
    f3 = pd.read_parquet(IN / "f3_audit.parquet",
                         columns=["ask", "bid", "hit", "gid", "slate_date", "sport", "side", "series"])
    f3["slate_date"] = f3["slate_date"].astype(str)
    f3 = f3[f3["slate_date"] < HOLDOUT]
    f3 = f3[~f3["slate_date"].str[5:].isin(list(NOV_BAD))]
    results["f3_ask"] = ask_panel_analysis(f3, "ask", "hit", "gid", "slate_date", "sport",
                                           "f3_ask", variants, "F3 real Kalshi ask")

    log("analysing forward legs real-Kalshi ask panel ...")
    fw = pd.read_parquet(IN / "fs_parlay_forward_legs.parquet",
                         columns=["sport", "season", "date", "gid", "side", "ask", "hit", "market"])
    fw["date"] = fw["date"].astype(str)
    fw = fw[fw["date"] < HOLDOUT]
    fw["month"] = fw["date"].str[:7]
    results["forward_legs_ask"] = ask_panel_analysis(
        fw, "ask", "hit", "gid", "date", "sport", "fwdlegs_ask", variants,
        "Forward legs real kalshi_ask", month_col="month")

    log("analysing consensus_main (real-vig NBA) panel ...")
    cm = pd.read_parquet(IN / "consensus_main_slim.parquet",
                         columns=["sport", "season", "date", "gid", "side", "ask", "fair", "hit", "market"])
    cm["date"] = cm["date"].astype(str)
    cm = cm[cm["date"] < HOLDOUT]
    # hit vs fair calibration by band (real-vig fair, reported separately from ask)
    cm_res = ask_panel_analysis(cm, "ask", "hit", "gid", "date", "sport",
                                "consensus_ask", variants, "consensus_main real-vig ask",
                                season_col="season")
    # hit vs fair by band
    cm["price"] = cm["fair"]
    cm["hitv"] = cm["hit"]
    fair_rows = []
    for i, lab in enumerate(BAND_LABELS):
        if i < 19:
            m = (cm["price"] >= i * 0.05 - 1e-9) & (cm["price"] < (i + 1) * 0.05 - 1e-9)
        else:
            m = (cm["price"] >= i * 0.05 - 1e-9) & (cm["price"] <= 1.0 + 1e-9)
        sub = cm[m]
        if len(sub) == 0:
            continue
        r = cluster_mean_ci((sub["hitv"] - sub["price"]).to_numpy(),
                            sub["gid"].astype(str).to_numpy())
        if r is None:
            continue
        fair_rows.append({"band": lab, "n": int(len(sub)), "mean_fair": float(sub["price"].mean()),
                          "hit_rate": float(sub["hitv"].mean()), "rma_fair": r["mean"],
                          "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"], "p_two": r["p_two"]})
        add_variant(variants, f"consensus_fair_band_{lab}", "consensus_fair_band",
                    f"consensus_main hit vs fair band {lab}",
                    {"n": len(sub), "roi": r["mean"], "p_one": r["p_two"]})
    cm_res["band_5c_hit_vs_fair"] = fair_rows
    results["consensus_main"] = cm_res

    log("analysing MLB passive ladder ...")
    results["mlb"] = analyse_mlb_passive(IN / "kalshi_k_quotes.parquet", variants)

    log("analysing shadow two-sided passive ladder ...")
    results["shadow_ladder"] = analyse_shadow_ladder(IN / "shadow_sim.parquet", regime_day, variants)

    log("analysing tape event-level regime ...")
    results["tape_regime"] = analyse_tape_regime(tape_df, variants)

    # ---------------- multiplicity across study formal variants ----------------
    pv = np.array([v.get("p_value") if v.get("p_value") is not None else np.nan for v in variants], float)
    # use ROI one-sided p as primary; fall back to rma p if present
    q = mfs.bh_adjust(pv)
    for i, v in enumerate(variants):
        v["bh_q"] = float(q[i]) if np.isfinite(q[i]) else None
    n_tested = len(variants)
    n_q05 = int(np.sum(np.isfinite(q) & (q <= 0.05)))
    results["multiplicity"] = {
        "study_id": STUDY,
        "variants_tested": n_tested,
        "bh_q_le_0_05": n_q05,
        "min_bh_q": float(np.nanmin(q)) if np.isfinite(q).any() else None,
        "method": "Benjamini-Hochberg across all formal cells in this study (p = one-sided ROI>0 for ROI cells; p_two for RMA cells)",
        "variants": variants,
    }

    # ---------------- EDGE gate on mandatory real-Kalshi maker ladder ----------------
    shadow = results["shadow_ladder"]
    edge_candidates = []
    for row in shadow.get("ladder_tail_pooled", []):
        if row.get("n_fill", 0) < 20:
            continue
        if (row.get("roi_fill") is not None and row.get("ci_gid_lo") is not None
                and row.get("ci_date_lo") is not None
                and row["roi_fill"] > 0 and row["ci_gid_lo"] > 0 and row["ci_date_lo"] > 0):
            edge_candidates.append({k: row.get(k) for k in
                                    ("tag", "variant", "group", "n", "n_fill", "roi_fill",
                                     "ci_gid_lo", "ci_date_lo", "p_roi_fill_pos")})
    results["edge_gate"] = {
        "edge": bool(len(edge_candidates) > 0),
        "n_edge_candidates": len(edge_candidates),
        "criteria": "fill-conditional maker ROI > 0 with gid AND date 95% CI > 0 (real Kalshi shadow_sim via maker_fill_simulator)",
        "candidates": edge_candidates,
    }

    # forward t-stat summary for pre-registered candidates
    fwd = shadow.get("forward_oos", {})
    tape_fwd = results["tape"].get("maker_forward_tape", {})
    results["forward_tstat"] = {
        "shadow_oos": fwd.get("FORWARD", {}),
        "shadow_is": fwd.get("IS", {}),
        "tape_oos": tape_fwd.get("FORWARD", {}),
        "tape_is": tape_fwd.get("IS", {}),
    }

    Path(OUT / "price_band_ladder_results.json").write_text(
        json.dumps(clean(results), separators=(",", ":"), allow_nan=False))
    log(f"DONE variants={n_tested} q05={n_q05} edge={results['edge_gate']['edge']}")


if __name__ == "__main__":
    main()
