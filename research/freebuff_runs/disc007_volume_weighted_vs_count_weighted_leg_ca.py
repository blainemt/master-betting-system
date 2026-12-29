#!/usr/bin/env python3
"""DISC-007: Volume-weighted vs count-weighted calibration of Kalshi leg prices.

Hypothesis (arXiv 2612.15568, Kampakis et al.): per-price-bucket calibration
gaps on our legs are driven by low-volume contracts; weighting bucket gaps by
traded contract volume changes their sign/size, and the OOS usefulness of the
frozen gaps depends on the weighting scheme.

Design (pre-declared):
  Train  : ess001 public trade tape (cached), sports series only, market-level
           legs with slate_date in [2024-09-01, 2026-06-30] (seasons 2024-25 +
           2025-26; tape physically starts 2025-04-16). Price = contracts-VWAP
           of YES-side trade price over trades with minutes_to_close >= 120
           (pre-resolution window; fallback 30-120). Volume = market traded
           notional volume_fp from market metadata (constant per ticker).
           Result = market metadata result (yes/no). Buckets (pre-declared):
           [0,0.5) [0.5,0.8) [0.8,0.9) [0.9,0.94) [0.94,0.98) [0.98,1.0].
           gap_count = mean(hit - price); gap_vol = sum(v*(hit-p))/sum(v);
           CIs by game-clustered and date-clustered bootstrap (B=2000).
  Test   : F3 quote_time_log + forward_tracker/results.jsonl (real Kalshi
           asks). ET slate_date = game_start_utc -> America/New_York (no UTC
           slicing). Scoring snapshot = minutes_to_tip in [5,240] closest to
           30 (ties later), mirroring score_quote_log.py. W1 = Dec 1-16 2026
           (plan window), W2 = Dec 1-23 2026 (n_days-gate window). Gates:
           pregame, ask_valid, bid>0, ask in (0,1), spread <= 0.05, mtt > 5.
  Eval   : freeze train gaps; per test leg predict hit = clip(ask + side_gap)
           where side_gap = +g (yes side) / -g (no side), g from the frozen
           (sport, bucket) cell of the leg's YES-scale price. Compare Brier of
           count-gap vs volume-gap predictions (primary = unweighted per-leg;
           sensitivity = volume-weighted). Date-clustered and game-clustered
           bootstrap CIs on Delta = Brier_count - Brier_vol (>0 => vol better).
           Per (sport, bucket) cell: two-sided bootstrap p, BH q + Holm p over
           the family (cells with train_n>=5, test_n>=100, test_dates>=5).
  Fees   : Kalshi taker fee = ceil(0.07*p*(1-p)*100)/100 per contract; bet only
           when frozen side_gap > fee. RFQ sensitivity = 5% payout haircut
           (H=0.95). Real asks only (guardrail 1: no translated_main_fair rows
           anywhere; guardrail 3 not triggered: no maker-priced ROI claim).

Usage: python3 disc007_volume_weighted_vs_count_weighted_leg_ca.py
Outputs: disc007_volume_weighted_vs_count_weighted_leg_ca.json (+ tiny CSV).
Read-only inputs only. No DB writes, no network, no bets.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
TAPE = HERE / "ess001_trades.parquet"
MKT_DIR = HERE / "ess001_cache" / "markets"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
OUT_JSON = HERE / "disc007_volume_weighted_vs_count_weighted_leg_ca.json"
OUT_CSV = HERE / "disc007_train_panel.csv"

B = 2000
SEED = 20261226
ET = "America/New_York"
TRAIN_LO, TRAIN_HI = "2024-09-01", "2026-06-30"
W1 = ("2026-12-01", "2026-12-16")
W2 = ("2026-12-01", "2026-12-23")
NOV_EXCL = {"11-28", "11-29"}
SPREAD_MAX = 0.05
MIN_MTT, MAX_MTT, TARGET_MTT = 5.0, 240.0, 30.0
BUCKET_EDGES = [0.0, 0.5, 0.8, 0.9, 0.94, 0.98, 1.0001]
BUCKET_LABELS = ["<0.50", "0.50-0.80", "0.80-0.90", "0.90-0.94", "0.94-0.98", "0.98-1.00"]
TAPE_SERIES = ["KXNBAGAME", "KXNHLGAME", "KXNFLGAME", "KXNCAAMBGAME", "KXNBAPTS", "KXNBAREB", "KXNBA1H"]
SERIES_SPORT = {
    "KXNBAGAME": "NBA", "KXNBAPTS": "NBA", "KXNBAREB": "NBA", "KXNBA1H": "NBA",
    "KXNHLGAME": "NHL", "KXNFLGAME": "NFL", "KXNCAAMBGAME": "NCAAB",
}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
MIN_TRAIN_N = 5
MIN_TEST_N = 100
MIN_TEST_DATES = 5
FEE_H = 0.95


def bucket_of(p: float) -> str:
    for i in range(len(BUCKET_EDGES) - 1):
        if BUCKET_EDGES[i] <= p < BUCKET_EDGES[i + 1]:
            return BUCKET_LABELS[i]
    return BUCKET_LABELS[-1]


def taker_fee(p: float) -> float:
    return math.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def ticker_slate_date(t: str) -> str | None:
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", t)
    if not m or m.group(2) not in MONTHS:
        return None
    return f"20{int(m.group(1)):02d}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}"


def pct_ci(x: np.ndarray) -> list[float]:
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def boot_mean_by_cluster(vals: np.ndarray, clusters: np.ndarray, rng: np.random.Generator,
                         b: int = B) -> np.ndarray:
    """Percentile bootstrap of the mean, resampling clusters with replacement."""
    df = pd.DataFrame({"v": vals, "c": clusters})
    g = df.groupby("c")["v"].agg(["sum", "count"]).to_numpy()
    sums, cnts = g[:, 0], g[:, 1]
    n = len(sums)
    out = np.empty(b)
    for i in range(b):
        idx = rng.integers(0, n, n)
        out[i] = sums[idx].sum() / cnts[idx].sum()
    return out


def boot_ratio_by_cluster(num: np.ndarray, den: np.ndarray, clusters: np.ndarray,
                          rng: np.random.Generator, b: int = B) -> np.ndarray:
    df = pd.DataFrame({"n": num, "d": den, "c": clusters})
    g = df.groupby("c")[["n", "d"]].sum().to_numpy()
    n = len(g)
    out = np.empty(b)
    for i in range(b):
        idx = rng.integers(0, n, n)
        out[i] = g[idx, 0].sum() / g[idx, 1].sum()
    return out


def two_sided_p(boot: np.ndarray, obs: float) -> float:
    le = float(np.mean(boot <= 0.0))
    ge = float(np.mean(boot >= 0.0))
    return float(min(1.0, 2.0 * min(le, ge)))


def bh(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, pvals[i] * m / rank)
        q[i] = prev
    return [float(x) for x in q]


def holm(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    out = np.empty(m)
    prev = 0.0
    for rank, i in enumerate(order):
        prev = max(prev, pvals[i] * (m - rank))
        out[i] = min(1.0, prev)
    return [float(x) for x in out]


# --------------------------------------------------------------------------
# 1. Train panel from ess001 trade tape + market metadata (read-only)
# --------------------------------------------------------------------------
def load_market_results() -> dict[str, dict]:
    meta: dict[str, dict] = {}
    for s in TAPE_SERIES:
        for kind in ("hist", "settled"):
            fn = MKT_DIR / f"{s}_{kind}.json"
            if not fn.exists():
                continue
            try:
                arr = json.loads(fn.read_text())
            except Exception:
                continue
            for m in arr:
                tk = m.get("ticker")
                if tk and tk not in meta:
                    meta[tk] = m
    return meta


def build_train() -> tuple[pd.DataFrame, dict]:
    tape = pd.read_parquet(TAPE)
    sp = tape[tape.series.isin(TAPE_SERIES)].copy()
    # ess001 semantics (ess001_build_trades.py): `side` = MAKER side,
    # p_taker = price paid by the taker (taker side = opposite of `side`).
    # The trade's YES price is therefore yp = p_taker if maker side == no
    # else 1 - p_taker. Verified: E[hit | yes_px in 0.90-0.94) = 0.906.
    sp["yes_px"] = np.where(sp.side == "no", sp.p_taker.to_numpy(),
                            1.0 - sp.p_taker.to_numpy())
    sp["w_cnt"] = sp["count"].clip(lower=1e-9)

    meta = load_market_results()
    info = sp.groupby("ticker").agg(
        series=("series", "first"), gid=("gid", "first"),
        volume=("volume", "first"), close_time=("close_time", "first"),
        rows=("ticker", "size")).reset_index()
    info["result"] = info.ticker.map(lambda t: (meta.get(t) or {}).get("result"))
    info["slate_date"] = info.ticker.map(ticker_slate_date)
    info["sport"] = info.series.map(SERIES_SPORT)

    # pre-resolution price: VWAP over trades with mtt >= 120, fallback 30-120
    early = sp[sp.minutes_to_close >= 120]
    mid = sp[(sp.minutes_to_close >= 30) & (sp.minutes_to_close < 120)]

    def vwap(g: pd.DataFrame) -> float:
        w = g["w_cnt"].to_numpy()
        return float(np.average(g["yes_px"].to_numpy(), weights=w))

    px_e = early.groupby("ticker").apply(vwap, include_groups=False).rename("px")
    n_e = early.groupby("ticker").size().rename("n_tr")
    px_m = mid.groupby("ticker").apply(vwap, include_groups=False).rename("px_m")
    n_m = mid.groupby("ticker").size().rename("n_tr_m")
    px_a = sp.groupby("ticker").apply(vwap, include_groups=False).rename("px_all")

    tr = info.join(px_e, on="ticker").join(n_e, on="ticker").join(
        px_m, on="ticker").join(n_m, on="ticker").join(px_a, on="ticker")
    tr["price_window"] = np.where(tr.px.notna(), "early_mtt>=120",
                                  np.where(tr.px_m.notna(), "mid_30_120", "none"))
    tr["price"] = tr.px.fillna(tr.px_m)
    tr = tr[tr.price.notna() & (tr.price > 0) & (tr.price < 1)].copy()

    tr = tr[(tr.result.isin(["yes", "no"])) & (tr.slate_date.notna())].copy()
    tr = tr[(tr.slate_date >= TRAIN_LO) & (tr.slate_date <= TRAIN_HI)].copy()
    tr["hit"] = (tr.result == "yes").astype(float)
    tr["volume"] = pd.to_numeric(tr.volume, errors="coerce").fillna(0.0)
    tr = tr[tr.volume > 0].copy()
    tr["bucket"] = tr.price.map(bucket_of)
    tr["gap_raw"] = tr.hit - tr.price
    tr = tr.sort_values("slate_date").reset_index(drop=True)

    audit = {
        "tape_rows_sports": int(len(sp)),
        "tape_tickers_sports": int(sp.ticker.nunique()),
        "train_rows": int(len(tr)),
        "train_series": {k: int(v) for k, v in tr.series.value_counts().items()},
        "train_sports": {k: int(v) for k, v in tr.sport.value_counts().items()},
        "train_date_min": str(tr.slate_date.min()),
        "train_date_max": str(tr.slate_date.max()),
        "train_n_dates": int(tr.slate_date.nunique()),
        "train_n_games": int(tr.gid.nunique()),
        "price_window_counts": {k: int(v) for k, v in tr.price_window.value_counts().items()},
        "mean_price": float(tr.price.mean()),
        "mean_hit": float(tr.hit.mean()),
        "mean_volume": float(tr.volume.median()),
        "seasons_present": sorted({("2024-25" if d < "2025-07-01" else "2025-26")
                                   for d in tr.slate_date}),
        "excluded_after_train_end": int((info.slate_date.fillna("") > TRAIN_HI).sum()),
        "note_tape_starts": "tape first close 2025-04-16 (2024-25 = playoffs only)",
    }
    return tr, audit


# --------------------------------------------------------------------------
# 2. Train bucket gaps: count vs volume weighting
# --------------------------------------------------------------------------
def train_gaps(tr: pd.DataFrame) -> dict:
    rng = np.random.default_rng(SEED)
    cells = []
    for (sport, bucket), g in tr.groupby(["sport", "bucket"]):
        n = len(g)
        w = g.volume.to_numpy(dtype=float)
        gap_c = float(g.gap_raw.mean())
        gap_v = float(np.average(g.gap_raw, weights=w)) if w.sum() > 0 else float("nan")
        rec = {
            "sport": sport, "bucket": bucket, "n": n,
            "n_games": int(g.gid.nunique()), "n_dates": int(g.slate_date.nunique()),
            "vol_sum": float(w.sum()),
            "gap_count": gap_c, "gap_vol": gap_v,
            "flip": bool(np.sign(gap_c) != np.sign(gap_v)) if n >= MIN_TRAIN_N else None,
        }
        if n >= MIN_TRAIN_N:
            bc = boot_mean_by_cluster(g.gap_raw.to_numpy(), g.gid.to_numpy(), rng)
            bc_d = boot_mean_by_cluster(g.gap_raw.to_numpy(), g.slate_date.to_numpy(), rng)
            bv = boot_ratio_by_cluster(g.gap_raw.to_numpy() * w, w, g.gid.to_numpy(), rng)
            bv_d = boot_ratio_by_cluster(g.gap_raw.to_numpy() * w, w, g.slate_date.to_numpy(), rng)
            rec.update({
                "gap_count_ci_game": pct_ci(bc), "gap_count_ci_date": pct_ci(bc_d),
                "gap_vol_ci_game": pct_ci(bv), "gap_vol_ci_date": pct_ci(bv_d),
            })
        cells.append(rec)

    pooled = []
    for bucket, g in tr.groupby("bucket"):
        w = g.volume.to_numpy(dtype=float)
        gap_c = float(g.gap_raw.mean())
        gap_v = float(np.average(g.gap_raw, weights=w))
        bc_d = boot_mean_by_cluster(g.gap_raw.to_numpy(), g.slate_date.to_numpy(), rng)
        bv_d = boot_ratio_by_cluster(g.gap_raw.to_numpy() * w, w, g.slate_date.to_numpy(), rng)
        pooled.append({
            "bucket": bucket, "n": int(len(g)),
            "gap_count": gap_c, "gap_vol": gap_v,
            "gap_count_ci_date": pct_ci(bc_d), "gap_vol_ci_date": pct_ci(bv_d),
            "flip": bool(np.sign(gap_c) != np.sign(gap_v)),
        })

    # season split (walk-forward integrity: both seasons predate test window)
    seas = []
    for season, lab in [("2024-25", "2024-25"), ("2025-26", "2025-26")]:
        g = tr[tr.slate_date.map(lambda d: ("2024-25" if d < "2025-07-01" else "2025-26")) == season]
        if len(g) == 0:
            continue
        w = g.volume.to_numpy(dtype=float)
        seas.append({"season": lab, "n": int(len(g)),
                     "gap_count_all": float(g.gap_raw.mean()),
                     "gap_vol_all": float(np.average(g.gap_raw, weights=w))})

    # trade-level sensitivity (early-window trades only, cluster = market)
    tape = pd.read_parquet(TAPE, columns=[
        "ticker", "series", "side", "p_taker", "count", "minutes_to_close"])
    sp = tape[tape.series.isin(TAPE_SERIES)].copy()
    sp["yes_px"] = np.where(sp.side == "no", sp.p_taker.to_numpy(),
                            1.0 - sp.p_taker.to_numpy())
    sp = sp[sp.minutes_to_close >= 120]
    keep = tr.set_index("ticker")[["hit", "slate_date", "sport", "bucket"]]
    sp = sp.join(keep, on="ticker")
    sp = sp[sp.hit.notna()]
    sp["gap_raw"] = sp.hit - sp.yes_px
    tl = []
    for (sport, bucket), g in sp.groupby(["sport", "bucket"]):
        if len(g) < 50:
            continue
        w = g["count"].clip(lower=1e-9).to_numpy(dtype=float)
        tl.append({"sport": sport, "bucket": bucket, "n_trades": int(len(g)),
                   "n_markets": int(g.ticker.nunique()),
                   "gap_count": float(g.gap_raw.mean()),
                   "gap_vol": float(np.average(g.gap_raw, weights=w))})

    flips = [c for c in cells if c.get("flip")]
    return {
        "cells": cells, "pooled_by_bucket": pooled, "season_split": seas,
        "trade_level_sensitivity": tl,
        "n_cells": len(cells),
        "n_cells_ge_min": sum(1 for c in cells if c["n"] >= MIN_TRAIN_N),
        "n_sign_flips": len(flips),
        "flip_cells": [{"sport": c["sport"], "bucket": c["bucket"], "n": c["n"],
                        "gap_count": round(c["gap_count"], 4),
                        "gap_vol": round(c["gap_vol"], 4)} for c in flips],
    }


# --------------------------------------------------------------------------
# 3. Test panel: F3 quote_time_log + results.jsonl (real Kalshi asks)
# --------------------------------------------------------------------------
def load_results() -> pd.DataFrame:
    res: dict[str, int] = {}
    for line in RESULTS.read_text().splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get("ticker") and str(r.get("result", "")).lower() in ("yes", "no"):
            res[str(r["ticker"])] = 1 if str(r["result"]).lower() == "yes" else 0
    return pd.DataFrame({"ticker": list(res), "y": list(res.values())})


def build_test() -> tuple[pd.DataFrame, dict]:
    res_df = load_results()
    con = duckdb.connect()
    con.register("res", res_df)
    df = con.sql(f"""
        SELECT q.ticker, q.side, q.sport, q.series, q.game_key, q.game_start_utc,
               q.minutes_to_tip, q.ask, q.bid, q.volume, q.snapshot_ts_utc, r.y
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res r USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
    """).fetchdf()
    con.close()

    # ET slate date: UTC timestamp -> America/New_York (no [:10] slicing)
    et = pd.to_datetime(df.game_start_utc, utc=True, errors="coerce").dt.tz_convert(ET)
    df["date"] = et.dt.strftime("%Y-%m-%d")
    df = df[df.date.notna()].copy()
    df["md"] = df.date.str.slice(5, 10)

    # scoring snapshot: mtt in [5,240] closest to 30, ties -> later snapshot
    sc = df[(df.minutes_to_tip >= MIN_MTT) & (df.minutes_to_tip <= MAX_MTT)].copy()
    sc["dist"] = (sc.minutes_to_tip - TARGET_MTT).abs()
    sc = sc.sort_values(["ticker", "side", "dist", "snapshot_ts_utc"],
                        ascending=[True, True, True, False])
    legs = sc.drop_duplicates(["ticker", "side"], keep="first").drop(columns="dist")

    legs["yes_price"] = np.where(legs.side == "yes", legs.ask.to_numpy(),
                                 1.0 - legs.ask.to_numpy())
    legs["hit_leg"] = np.where(legs.side == "yes", legs.y.to_numpy(),
                               1.0 - legs.y.to_numpy())
    legs["hit_yes"] = legs.y
    legs["volume"] = pd.to_numeric(legs.volume, errors="coerce").fillna(0.0)
    legs = legs[(legs.yes_price > 0) & (legs.yes_price < 1)].copy()
    legs["bucket"] = legs.yes_price.map(bucket_of)

    # full-Dec F3 coverage gate (fbq667 logic, evaluated on the same joins)
    meta = (df.groupby("ticker", as_index=False)
            .agg(gst=("game_start_utc", "first")))
    meta["date"] = pd.to_datetime(meta.gst, utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta.date >= "2026-12-01") & (meta.date <= "2026-12-31")]
    gate = {
        "dec_et_dates": int(dec_meta.date.nunique()),
        "dec_valid_unique_tickers": int(legs[legs.date >= "2026-12-01"].ticker.nunique()),
        "dec_valid_ticker_sides": int((legs.date >= "2026-12-01").sum()),
    }
    gate["gate_15dates_23k_legs_passed"] = bool(
        gate["dec_et_dates"] >= 15 and gate["dec_valid_unique_tickers"] >= 23000)

    def window(lo: str, hi: str) -> dict:
        w = legs[(legs.date >= lo) & (legs.date <= hi)].copy()
        return w, {
            "legs": int(len(w)), "tickers": int(w.ticker.nunique()),
            "dates": int(w.date.nunique()), "date_list": sorted(w.date.unique().tolist()),
            "games": int(w.game_key.nunique()),
            "sports": {k: int(v) for k, v in w.sport.value_counts().items()},
            "n_days_ge_14": bool(w.date.nunique() >= 14),
            "nov28_29_present": bool(set(w.md) & NOV_EXCL),
        }

    w1, a1 = window(*W1)
    w2, a2 = window(*W2)
    audit = {"full_dec_gate": gate, "W1_dec1_16": a1, "W2_dec1_23": a2,
             "results_settled_total": int(len(res_df)),
             "quote_valid_rows_pre_selection": int(len(df))}
    return w1, w2, audit


# --------------------------------------------------------------------------
# 4. OOS evaluation: frozen count vs volume gaps on test legs
# --------------------------------------------------------------------------
def attach_gaps(legs: pd.DataFrame, gaps: pd.DataFrame) -> pd.DataFrame:
    """gaps: DataFrame sport,bucket,gap_count,gap_vol (cells with n>=MIN_TRAIN_N)."""
    m = legs.merge(gaps[["sport", "bucket", "gap_count", "gap_vol"]],
                   on=["sport", "bucket"], how="left")
    m["gap_count"] = m["gap_count"].fillna(0.0)
    m["gap_vol"] = m["gap_vol"].fillna(0.0)
    defined = set(map(tuple, gaps[["sport", "bucket"]].to_numpy()))
    m["gap_defined"] = [(s, b) in defined for s, b in zip(m.sport, m.bucket)]
    m["side_gap_c"] = np.where(m.side == "yes", m.gap_count, -m.gap_count)
    m["side_gap_v"] = np.where(m.side == "yes", m.gap_vol, -m.gap_vol)
    m["p_count"] = np.clip(m.ask + m.side_gap_c, 0.01, 0.99)
    m["p_vol"] = np.clip(m.ask + m.side_gap_v, 0.01, 0.99)
    m["p_raw"] = np.clip(m.ask, 0.01, 0.99)
    m["b_c"] = (m.hit_leg - m.p_count) ** 2
    m["b_v"] = (m.hit_leg - m.p_vol) ** 2
    m["b_raw"] = (m.hit_leg - m.p_raw) ** 2
    m["d"] = m.b_c - m.b_v  # >0 => volume-gap predictions better
    m["cap94"] = np.minimum(m.p_raw, 0.94)
    m["cap95"] = np.minimum(m.p_raw, 0.95)
    m["b_c94"] = (m.hit_leg - m.cap94) ** 2
    m["b_c95"] = (m.hit_leg - m.cap95) ** 2
    m["fee"] = m.ask.map(taker_fee)
    m["cost"] = m.ask + m.fee
    return m


def eval_window(m: pd.DataFrame, label: str) -> dict:
    rng = np.random.default_rng(SEED + (1 if label == "W1" else 2))
    n = len(m)
    out: dict = {"label": label, "n_legs": int(n),
                 "n_dates": int(m.date.nunique()), "n_games": int(m.game_key.nunique()),
                 "n_gap_defined_legs": int(m.gap_defined.sum()),
                 "frac_gap_defined": float(m.gap_defined.mean())}
    if n == 0:
        return out

    out["brier_count"] = float(m.b_c.mean())
    out["brier_vol"] = float(m.b_v.mean())
    out["brier_raw_ask"] = float(m.b_raw.mean())
    out["brier_cap94"] = float(m.b_c94.mean())
    out["brier_cap95"] = float(m.b_c95.mean())
    out["delta_brier_count_minus_vol"] = float(m.d.mean())
    bc = boot_mean_by_cluster(m.d.to_numpy(), m.date.to_numpy(), rng)
    bg = boot_mean_by_cluster(m.d.to_numpy(), m.game_key.to_numpy(), rng)
    out["delta_ci_date"] = pct_ci(bc)
    out["delta_ci_game"] = pct_ci(bg)
    out["delta_p2_date"] = two_sided_p(bc, float(m.d.mean()))
    # vs production baseline (raw ask)
    d_raw_c = (m.b_raw - m.b_c).to_numpy()  # >0 => count-gap better than raw
    d_raw_v = (m.b_raw - m.b_v).to_numpy()
    out["delta_vs_raw_count"] = float(d_raw_c.mean())
    out["delta_vs_raw_count_ci_date"] = pct_ci(
        boot_mean_by_cluster(d_raw_c, m.date.to_numpy(), rng))
    out["delta_vs_raw_vol"] = float(d_raw_v.mean())
    out["delta_vs_raw_vol_ci_date"] = pct_ci(
        boot_mean_by_cluster(d_raw_v, m.date.to_numpy(), rng))

    # volume-weighted Brier sensitivity (legs with volume>0 only)
    mv = m[m.volume > 0]
    if len(mv) > 100:
        w = mv.volume.to_numpy(dtype=float)
        out["volw_brier_count"] = float(np.average(mv.b_c, weights=w))
        out["volw_brier_vol"] = float(np.average(mv.b_v, weights=w))
        out["volw_delta"] = out["volw_brier_count"] - out["volw_brier_vol"]
        out["volw_n_legs"] = int(len(mv))
        dv = (mv.b_c - mv.b_v).to_numpy()
        num, den = dv * w, w
        out["volw_delta_ci_date"] = pct_ci(
            boot_ratio_by_cluster(num, den, mv.date.to_numpy(), rng))

    # 90%+ subset vs production cap baseline
    hi = m[m.p_raw >= 0.90]
    if len(hi) > 100:
        out["hi90"] = {
            "n": int(len(hi)), "dates": int(hi.date.nunique()),
            "brier_raw": float(hi.b_raw.mean()),
            "brier_cap94": float(hi.b_c94.mean()),
            "brier_cap95": float(hi.b_c95.mean()),
            "brier_count": float(hi.b_c.mean()), "brier_vol": float(hi.b_v.mean()),
            "delta": float(hi.d.mean()),
            "delta_ci_date": pct_ci(boot_mean_by_cluster(
                hi.d.to_numpy(), hi.date.to_numpy(), rng)),
        }
    return out


def cell_tests(m: pd.DataFrame, gaps: pd.DataFrame) -> list[dict]:
    rng = np.random.default_rng(SEED + 7)
    gap_n = {(r.sport, r.bucket): r.n for r in gaps.itertuples()}
    rows = []
    for (sport, bucket), g in m.groupby(["sport", "bucket"]):
        tn = gap_n.get((sport, bucket), 0)
        n_dates = g.date.nunique()
        if tn < MIN_TRAIN_N or len(g) < MIN_TEST_N or n_dates < MIN_TEST_DATES:
            continue
        boot = boot_mean_by_cluster(g.d.to_numpy(), g.date.to_numpy(), rng)
        obs = float(g.d.mean())
        p2 = two_sided_p(boot, obs)
        fee_roi = fee_roi_block(g)
        rows.append({
            "sport": sport, "bucket": bucket, "train_n": int(tn),
            "test_n": int(len(g)), "test_dates": int(n_dates),
            "gap_count": float(gaps.set_index(["sport", "bucket"]).loc[(sport, bucket), "gap_count"]),
            "gap_vol": float(gaps.set_index(["sport", "bucket"]).loc[(sport, bucket), "gap_vol"]),
            "delta_brier": obs, "delta_ci_date": pct_ci(boot), "p2": p2,
            **fee_roi,
        })
    if rows:
        qs = bh([r["p2"] for r in rows])
        hs = holm([r["p2"] for r in rows])
        for r, q, h in zip(rows, qs, hs):
            r["bh_q"] = q
            r["holm_p"] = h
    return rows


def fee_roi_block(g: pd.DataFrame) -> dict:
    """Fee/RFQ ROI under both frozen schemes; bet iff side_gap > taker fee."""
    out: dict = {}
    rng = np.random.default_rng(SEED + 11)
    for scheme, col in (("count", "side_gap_c"), ("vol", "side_gap_v")):
        bet = g[g[col] > g.fee]
        key = f"roi_{scheme}"
        if len(bet) < 30:
            out[key] = {"n_bets": int(len(bet))}
            continue
        ret = (bet.hit_leg - bet.cost) / bet.cost
        ret_rfq = (bet.hit_leg * FEE_H - bet.cost) / bet.cost
        ret_gross = (bet.hit_leg - bet.ask) / bet.ask
        ci = boot_mean_by_cluster(ret.to_numpy(), bet.date.to_numpy(), rng)
        out[key] = {
            "n_bets": int(len(bet)), "dates": int(bet.date.nunique()),
            "hit_rate": float(bet.hit_leg.mean()),
            "roi_gross": float(ret_gross.mean()),
            "roi_fee": float(ret.mean()),
            "roi_fee_ci_date": pct_ci(ci),
            "roi_fee_p2": two_sided_p(ci, float(ret.mean())),
            "roi_fee_rfq": float(ret_rfq.mean()),
        }
    return out


def pooled_roi(m: pd.DataFrame) -> dict:
    rng = np.random.default_rng(SEED + 13)
    out: dict = {}
    for scheme, col in (("count", "side_gap_c"), ("vol", "side_gap_v")):
        bet = m[m[col] > m.fee]
        if len(bet) < 30:
            out[scheme] = {"n_bets": int(len(bet))}
            continue
        ret = (bet.hit_leg - bet.cost) / bet.cost
        ci = boot_mean_by_cluster(ret.to_numpy(), bet.date.to_numpy(), rng)
        out[scheme] = {
            "n_bets": int(len(bet)), "dates": int(bet.date.nunique()),
            "sports": {k: int(v) for k, v in bet.sport.value_counts().items()},
            "hit_rate": float(bet.hit_leg.mean()),
            "roi_gross": float(((bet.hit_leg - bet.ask) / bet.ask).mean()),
            "roi_fee": float(ret.mean()),
            "roi_fee_ci_date": pct_ci(ci),
            "roi_fee_p2": two_sided_p(ci, float(ret.mean())),
            "roi_fee_rfq": float(((bet.hit_leg * FEE_H - bet.cost) / bet.cost).mean()),
        }
    return out


# --------------------------------------------------------------------------
def main() -> None:
    tr, tr_audit = build_train()
    tr.to_csv(OUT_CSV, index=False)
    tg = train_gaps(tr)

    gaps = pd.DataFrame([c for c in tg["cells"] if c["n"] >= MIN_TRAIN_N])[
        ["sport", "bucket", "gap_count", "gap_vol", "n"]]

    w1, w2, te_audit = build_test()

    res: dict = {
        "study": "DISC-007 volume-weighted vs count-weighted Kalshi leg calibration",
        "seed": SEED, "B": B,
        "guardrails": {
            "g1_synthetic_ask_roi": "PASS - no translated_main_fair rows used anywhere; "
                                    "train prices are real trade prices, test prices are real Kalshi asks",
            "g2_et_slate_f3": "PASS - ET conversion via America/New_York on game_start_utc; "
                              "full quote_time_log + results.jsonl multi-date joins; no UTC[:10]; "
                              "single-date real_kalshi_combos.jsonl not used",
            "g3_maker_sim": "NOT TRIGGERED - no maker-priced ROI/EDGE claim (taker-side fee ROI only)",
            "nov28_29_fitting": "PASS - train window ends 2026-06-30; test windows are December",
            "no_live_apis": "PASS - read-only derived files only (parquet/jsonl/json)",
        },
        "train_audit": tr_audit,
        "train_gaps": tg,
        "test_audit": te_audit,
        "eval_W1_dec1_16": None, "eval_W2_dec1_23": None,
        "cells_W1": [], "cells_W2": [],
        "roi_pooled_W1": {}, "roi_pooled_W2": {},
    }

    for label, w in (("W1", w1), ("W2", w2)):
        if len(w) == 0:
            continue
        m = attach_gaps(w, gaps)
        ev = eval_window(m, label)
        cells = cell_tests(m, gaps)
        roi = pooled_roi(m)
        res[f"eval_{label}"] = ev
        res[f"cells_{label}"] = cells
        res[f"roi_pooled_{label}"] = roi

    # ---- verdict logic (pre-declared) ----
    verdict, reasons = decide(res)
    res["verdict"] = verdict
    res["verdict_reasons"] = reasons

    OUT_JSON.write_text(json.dumps(res, indent=1, default=str))

    # compact stdout summary
    slim = {
        "verdict": verdict,
        "train_n": tr_audit["train_rows"],
        "train_flips": tg["n_sign_flips"], "cells": tg["n_cells"],
        "W1": {k: res["eval_W1"][k] for k in (
            "n_legs", "n_dates", "delta_brier_count_minus_vol", "delta_ci_date",
            "delta_p2_date", "brier_count", "brier_vol", "brier_raw_ask")
            if res.get("eval_W1") and k in res["eval_W1"]},
        "W2": {k: res["eval_W2"][k] for k in (
            "n_legs", "n_dates", "delta_brier_count_minus_vol", "delta_ci_date",
            "delta_p2_date", "brier_count", "brier_vol", "brier_raw_ask")
            if res.get("eval_W2") and k in res["eval_W2"]},
        "cells_W1_min_q": min((c["bh_q"] for c in res["cells_W1"]), default=None),
        "cells_W2_min_q": min((c["bh_q"] for c in res["cells_W2"]), default=None),
        "n_cells_W1": len(res["cells_W1"]), "n_cells_W2": len(res["cells_W2"]),
        "f3_gate": te_audit["full_dec_gate"]["gate_15dates_23k_legs_passed"],
    }
    print(json.dumps(slim, indent=1))


def decide(res: dict) -> tuple[str, list[str]]:
    reasons: list[str] = []
    ev1, ev2 = res.get("eval_W1"), res.get("eval_W2")
    if not ev1 or not ev2:
        return "INCONCLUSIVE", ["missing test window evaluation"]

    gate_ok = res["test_audit"]["full_dec_gate"]["gate_15dates_23k_legs_passed"]
    reasons.append(f"F3 full-Dec coverage gate (15+ dates, 23k+ tickers): {gate_ok}")

    def sig(ev: dict) -> str | None:
        lo, hi = ev["delta_ci_date"]
        if hi < 0:
            return "count"   # delta = Brier_count - Brier_vol < 0 => count better
        if lo > 0:
            return "volume"
        return None

    s1, s2 = sig(ev1), sig(ev2)
    reasons.append(f"W1 Dec1-16 dates={ev1['n_dates']} n_days>=14: {ev1['n_dates'] >= 14}; "
                   f"delta={ev1['delta_brier_count_minus_vol']:.6g} ci={ev1['delta_ci_date']}")
    reasons.append(f"W2 Dec1-23 dates={ev2['n_dates']} n_days>=14: {ev2['n_dates'] >= 14}; "
                   f"delta={ev2['delta_brier_count_minus_vol']:.6g} ci={ev2['delta_ci_date']}")

    bh1 = [c for c in res["cells_W1"] if c.get("bh_q", 1) <= 0.05]
    bh2 = [c for c in res["cells_W2"] if c.get("bh_q", 1) <= 0.05]
    reasons.append(f"BH-surviving cells: W1={len(bh1)}, W2={len(bh2)}")

    # production-baseline check: does the OOS winner at least match raw ask?
    def beats_baseline(ev: dict, scheme: str) -> tuple[bool, str]:
        key = "delta_vs_raw_count" if scheme == "count" else "delta_vs_raw_vol"
        ci_key = key + "_ci_date"
        d, ci = ev.get(key), ev.get(ci_key)
        if d is None:
            return False, "missing baseline delta"
        # delta_vs_raw_X = Brier_raw - Brier_X; >0 => scheme beats raw ask
        ok = d > 0 and ci[0] > 0
        return ok, f"{scheme} vs raw ask: delta={d:.6g} ci={ci}"

    # pass gate: single scheme wins pooled OOS Brier with CI excluding zero on a
    # window satisfying n_days>=14, >=1 BH cell consistent with the winner,
    # winner does NOT degrade vs the production raw-ask baseline, and >=1
    # surviving bucket clears fees with a positive fee-adjusted ROI CI.
    if ev2["n_dates"] >= 14 and gate_ok and s2 is not None:
        consistent = [c for c in bh2
                      if (c["delta_brier"] > 0) == (s2 == "volume")]
        bb_ok, bb_msg = beats_baseline(ev2, s2)
        reasons.append(f"W2 winner vs production baseline: {bb_msg}")
        if consistent and bb_ok:
            surv = [c for c in consistent
                    if c.get(f"roi_{s2}", {}).get("n_bets", 0) >= 30
                    and c[f"roi_{s2}"].get("roi_fee", -1) > 0
                    and c[f"roi_{s2}"].get("roi_fee_ci_date", [0, 0])[0] > 0]
            if surv:
                return "EDGE", reasons + [f"pass gate met on W2; surviving buckets="
                                         f"{[(c['sport'], c['bucket']) for c in surv]}"]
            return "NO EDGE", reasons + [
                "pooled OOS Brier winner + BH cells, but no fee/RFQ-surviving bucket ROI"]
        if consistent and not bb_ok:
            return "NO EDGE", reasons + [
                f"OOS winner ({s2}) significantly degrades Brier vs production "
                "raw-ask baseline; no deployable improvement"]
        return "NO EDGE", reasons + ["pooled CI excludes zero but no BH-consistent cell"]
    if s1 is not None and ev1["n_dates"] >= 14 and s2 is not None and s1 != s2:
        return "INCONCLUSIVE", reasons + ["window-sensitive sign (W1 vs W2 disagree)"]
    if not gate_ok:
        return "INCONCLUSIVE", reasons + ["F3 coverage gate failed"]
    return "NO EDGE", reasons + [
        "count vs volume OOS Brier CI includes zero on both windows; no BH survivors"]


if __name__ == "__main__":
    main()
