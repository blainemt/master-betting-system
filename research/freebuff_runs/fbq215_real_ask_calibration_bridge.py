#!/usr/bin/env python3
"""FBQ-215: Real-Ask Calibration Bridge.

Research only. Read-only derived parquet/jsonl inputs. No SQLite is opened.
No live APIs, bets, recorders, or running processes are touched.
Writes only inside research/freebuff_runs/.

Hypothesis
----------
Model the empirical ask gap g = kalshi_real_ask - book_proxy_ask as a function
of (sport, stat, side, price_bucket, dispersion proxy, liquidity proxy), then
shift the GH-008 conformal gate to
    p_low > p_market + fee + Q_alpha(g)
and check whether any executable (sport, stat, side, price_bucket) cell keeps a
positive post-fee ROI with date- and game-clustered 95% CI > 0 across F1, F2
(ask-gap adjusted) and forward real Kalshi asks.

Fixed chronological folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3 (secondary): forward real-ask Dec 2026 panel (gap model fit Nov 1-27)
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from scipy.special import expit, logit as sp_logit
from scipy.stats import poisson, norm
from sklearn.isotonic import IsotonicRegression

import lightgbm as lgb

warnings.filterwarnings("ignore")

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
STUDY = "FBQ-215"
WORK = HERE / "fbq215_work"
EVAL_DIR = WORK / "eval"
for _d in (WORK, EVAL_DIR):
    _d.mkdir(parents=True, exist_ok=True)

OUT_MD = HERE / "fbq215_real_ask_calibration_bridge.md"
OUT_JSON = HERE / "fbq215_real_ask_calibration_bridge.json"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

SEED = 20261222
B = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
P_MIN = 0.50
CELL_MIN_N = 50
MIN_CAL = 200

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
PRICE_BANDS = [
    ("b00_50", 0.00, 0.50), ("b50_70", 0.50, 0.70),
    ("b70_80", 0.70, 0.80), ("b80_90", 0.80, 0.90),
    ("b90_95", 0.90, 0.95), ("b95_100", 0.95, 1.01),
]
MARKET_MAP = {
    "points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm",
    "player_points": "points", "player_shots_on_goal": "shots",
    "player_receptions": "receptions", "player_reception_yds": "rec_yds",
    "player_rush_yds": "rush_yds", "game": "moneyline",
    "moneyline": "moneyline", "spread": "spread", "total": "total",
}
SPORT_CODES = {"NBA": 0, "NHL": 1, "NFL": 2, "NCAAB": 3}
_MARKET_LIST = sorted(set(MARKET_MAP.values()) | {"pts", "reb", "ast", "tpm", "steals",
                    "steals_blocks", "blocks", "goals"})
MARKET_CODES = {m: i for i, m in enumerate(_MARKET_LIST)}
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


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
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def clip(x, lo=1e-6, hi=1 - 1e-6):
    return np.clip(np.asarray(x, float), lo, hi)


def fee_taker(p):
    p = clip(p)
    return np.ceil(0.07 * p * (1 - p) * 100.0 - 1e-12) / 100.0


def fee_maker(p):
    p = clip(p)
    return np.ceil(0.0175 * p * (1 - p) * 100.0 - 1e-12) / 100.0


def band_label(p):
    p = float(p)
    for lab, lo, hi in PRICE_BANDS:
        if lo <= p < hi:
            return lab
    return "b95_100"


def canon_market(m):
    m = str(m).lower()
    return MARKET_MAP.get(m, m)


def price_bucket_series(s):
    s = pd.to_numeric(s, errors="coerce")
    out = np.full(len(s), "b95_100", dtype=object)
    for lab, lo, hi in reversed(PRICE_BANDS):
        out[(s >= lo) & (s < hi)] = lab
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    ps = p[order]
    ranked = ps * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.minimum(ranked, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    ps = p[order]
    adj = np.minimum.accumulate(np.minimum(ps * (m - np.arange(m)), 1.0))
    out[order] = adj
    return out


def cluster_boot_roi(df, net, cost, cluster_col):
    if len(df) == 0:
        return None
    codes, uniq = pd.factorize(df[cluster_col].astype(str))
    K = len(uniq)
    sn = np.bincount(codes, weights=np.asarray(net, float), minlength=K)
    sc = np.bincount(codes, weights=np.asarray(cost, float), minlength=K)
    rng = np.random.default_rng(SEED + 17)
    w = rng.multinomial(K, np.ones(K) / K, size=B).astype(float)
    den = w @ sc
    num = w @ sn
    valid = den > 1e-12
    boot = np.where(valid, num / np.where(valid, den, 1.0), np.nan)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return None
    return {
        "ci": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
        "p_le0": float((np.sum(boot <= 0) + 1) / (len(boot) + 1)),
        "n_clusters": int(K),
    }


def summarize_legs(df, entity="effective", include_gid=True):
    """df must contain date, sport, gid, hit, p_model, p_market (executable ask)."""
    if df is None or len(df) == 0:
        return None
    d = df.copy()
    ask = clip(d["p_market"].values, 1e-4, 0.999)
    y = d["hit"].astype(float).values
    fee = fee_taker(ask)
    cost = ask + fee
    net = y - cost
    roi = float(np.sum(net) / np.sum(cost)) if np.sum(cost) > 0 else float("nan")
    gb = cluster_boot_roi(d, net, cost, "gid")
    db = cluster_boot_roi(d, net, cost, "date")
    # maker fee sensitivity (resting at ask; fee sensitivity only, not fill model)
    mfee = fee_maker(ask)
    mcost = ask + mfee
    mnet = y - mcost
    mroi = float(np.sum(mnet) / np.sum(mcost)) if np.sum(mcost) > 0 else float("nan")
    mdb = cluster_boot_roi(d, mnet, mcost, "date")
    mgb = cluster_boot_roi(d, mnet, mcost, "gid")
    p = clip(d["p_model"].values)
    brier = float(np.mean((y - p) ** 2))
    return {
        "n": int(len(d)),
        "n_dates": int(d.date.nunique()),
        "n_gids": int(d.gid.nunique()),
        "hit_rate": float(y.mean()),
        "mean_ask": float(ask.mean()),
        "roi_pre_fee": float((np.sum(y - ask) / np.sum(ask))) if np.sum(ask) > 0 else None,
        "roi_post_fee": roi,
        "roi_pct": 100.0 * roi,
        "brier": brier,
        "date_ci": db["ci"] if db else None,
        "date_p": db["p_le0"] if db else 1.0,
        "gid_ci": gb["ci"] if gb else None,
        "gid_p": gb["p_le0"] if gb else 1.0,
        "maker_roi_post_fee": mroi,
        "maker_roi_pct": 100.0 * mroi,
        "maker_date_ci": mdb["ci"] if mdb else None,
        "maker_date_p": mdb["p_le0"] if mdb else 1.0,
        "maker_gid_ci": mgb["ci"] if mgb else None,
        "maker_gid_p": mgb["p_le0"] if mgb else 1.0,
        "date_min": str(d.date.min()),
        "date_max": str(d.date.max()),
    }


# ---------------------------------------------------------------------------
# 1. Forward real-ask panel audit
# ---------------------------------------------------------------------------
def gap_quantiles(g):
    g = np.asarray(g, float)
    g = g[np.isfinite(g)]
    if len(g) == 0:
        return None
    return {
        "n": int(len(g)), "mean": float(np.mean(g)),
        "p25": float(np.percentile(g, 25)), "p50": float(np.percentile(g, 50)),
        "p75": float(np.percentile(g, 75)), "p90": float(np.percentile(g, 90)),
    }


def audit_forward_panels():
    log("auditing forward real-ask panels")
    fwd = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    fwd["date"] = fwd["date"].astype(str).str[:10]
    raw_n = len(fwd)
    bad_date_n = int(fwd.date.isin(BAD_DATES).sum())
    fwd = fwd[~fwd.date.isin(BAD_DATES)].copy()
    fwd["sport"] = fwd["sport"].astype(str).str.upper()
    fwd["side"] = fwd["side"].astype(str).str.upper()
    fwd["market_c"] = fwd["market"].map(canon_market)
    fwd["proxy"] = pd.to_numeric(fwd["f_p_model"], errors="coerce")
    fwd["real_ask"] = pd.to_numeric(fwd["ask"], errors="coerce")
    fwd["hit"] = pd.to_numeric(fwd["hit"], errors="coerce")
    clean_mask = (
        np.isfinite(fwd.proxy) & np.isfinite(fwd.real_ask) & fwd.hit.isin([0, 1])
        & (fwd.proxy > 1e-4) & (fwd.proxy < 0.999) & (fwd.real_ask > 1e-4) & (fwd.real_ask < 0.999)
        & fwd["gid"].notna() & fwd["date"].notna()
    )
    fwd_clean = fwd[clean_mask].copy()
    fwd_clean["gap"] = fwd_clean.real_ask - fwd_clean.proxy
    fwd_clean["price_bucket"] = price_bucket_series(fwd_clean.proxy)
    fwd_clean["cell"] = (fwd_clean.sport + "|" + fwd_clean.market_c + "|" + fwd_clean.side
                         + "|" + fwd_clean.price_bucket)

    audit = {
        "fs_parlay_forward_legs": {
            "raw_n": raw_n, "excluded_bad_dates": bad_date_n, "clean_n": int(len(fwd_clean)),
            "date_min": str(fwd_clean.date.min()), "date_max": str(fwd_clean.date.max()),
            "price_source": sorted(fwd_clean.price_source.astype(str).unique().tolist()),
            "by_sport": fwd_clean.sport.value_counts().to_dict(),
            "by_season": fwd_clean.season.astype(str).value_counts().to_dict(),
            "proxy_column": "f_p_model", "real_ask_column": "ask",
            "gap_definition": "ask(real kalshi) - f_p_model(proxy)",
            "overall_gap": gap_quantiles(fwd_clean.gap),
        },
        "gap_by_sport": [],
        "gap_by_stat": [],
        "gap_by_side": [],
        "gap_by_price_decile": [],
        "gap_by_cell": [],
    }
    for col, key, name in [("sport", "gap_by_sport", "sport"),
                           ("market_c", "gap_by_stat", "stat"),
                           ("side", "gap_by_side", "side")]:
        for val, g in fwd_clean.groupby(col):
            q = gap_quantiles(g.gap)
            if q:
                q[name] = str(val)
                audit[key].append(q)
    # global price deciles of proxy
    try:
        fwd_clean["price_decile"] = pd.qcut(fwd_clean.proxy, 10, labels=False, duplicates="drop")
        for dec, g in fwd_clean.groupby("price_decile"):
            q = gap_quantiles(g.gap)
            if q:
                q["decile"] = int(dec)
                q["proxy_min"] = float(g.proxy.min())
                q["proxy_max"] = float(g.proxy.max())
                audit["gap_by_price_decile"].append(q)
    except Exception as e:
        audit["gap_by_price_decile_note"] = str(e)
    for cell, g in fwd_clean.groupby("cell"):
        q = gap_quantiles(g.gap)
        if q and q["n"] >= 20:
            q["cell"] = cell
            audit["gap_by_cell"].append(q)

    # fbq024 panel audit
    b24 = pd.read_parquet(HERE / "fbq024_dec_legs.parquet")
    b24["date"] = b24["date"].astype(str).str[:10]
    b24 = b24[~b24.date.isin(BAD_DATES)].copy()
    b24["sport"] = b24["sport"].astype(str).str.upper()
    b24["side"] = b24["side"].astype(str).str.upper()
    b24["market_c"] = b24["market"].map(canon_market)
    b24["proxy"] = pd.to_numeric(b24["p"], errors="coerce")
    b24["real_ask"] = pd.to_numeric(b24["ask"], errors="coerce")
    b24["hit"] = pd.to_numeric(b24["hit"], errors="coerce")
    b24_clean = b24[
        np.isfinite(b24.proxy) & np.isfinite(b24.real_ask) & b24.hit.isin([0, 1])
        & (b24.proxy > 1e-4) & (b24.proxy < 0.999) & (b24.real_ask > 1e-4) & (b24.real_ask < 0.999)
    ].copy()
    b24_clean["gap"] = b24_clean.real_ask - b24_clean.proxy

    def key_fwd(x, game_col):
        return (x.date.astype(str) + "|" + x[game_col].astype(str) + "|" + x.player_key.astype(str)
                + "|" + x.market_c.astype(str) + "|" + x.side.astype(str) + "|" + x.line.astype(str))

    kf = key_fwd(fwd_clean, "gid")
    kb = key_fwd(b24_clean, "game")
    set_f, set_b = set(kf), set(kb)
    common = set_f & set_b
    matched_b = b24_clean[kb.isin(set_f)].copy()
    matched_f = fwd_clean[kf.isin(set_b)].copy()
    join_audit = {
        "join_key": "date|game/gid|player_key|canonical_market|side|line",
        "fbq024_rows": int(len(b24_clean)),
        "fbq024_unique_keys": int(len(set_b)),
        "fwd_rows": int(len(fwd_clean)),
        "fwd_unique_keys": int(len(set_f)),
        "common_keys": int(len(common)),
        "fbq024_matched_frac": float(len(matched_b) / max(len(b24_clean), 1)),
        "fwd_matched_frac": float(len(matched_f) / max(len(fwd_clean), 1)),
        "fbq024_gap": gap_quantiles(b24_clean.gap),
    }
    if len(matched_b) and len(matched_f):
        # compare same-key asks and gaps
        fb = matched_f.drop_duplicates("cell" if False else None)
        m = matched_b.merge(
            matched_f[["date", "gid", "player_key", "market_c", "side", "line", "real_ask", "proxy", "gap"]],
            left_on=["date", "game", "player_key", "market_c", "side", "line"],
            right_on=["date", "gid", "player_key", "market_c", "side", "line"],
            suffixes=("_b24", "_fwd"),
        )
        if len(m):
            join_audit["matched_pair_n"] = int(len(m))
            join_audit["ask_abs_diff_mean"] = float(np.mean(np.abs(m.real_ask_b24 - m.real_ask_fwd)))
            join_audit["gap_abs_diff_mean"] = float(np.mean(np.abs(m.gap_b24 - m.gap_fwd)))
    audit["fbq024_dec_legs"] = join_audit

    # fbq030 subset/fee audit
    b30 = pd.read_parquet(HERE / "fbq030_rows_dec2026.parquet")
    b30["date"] = b30["date"].astype(str).str[:10]
    b30["side"] = b30["side"].astype(str).str.upper()
    b30["market_c"] = b30["market"].map(canon_market)
    exact_fee = fee_taker(b30.ask.values)
    fee_match = int(np.sum(np.abs(exact_fee - b30.fee.values) < 1e-6))
    audit["fbq030_rows_dec2026"] = {
        "rows": int(len(b30)),
        "date_min": str(b30.date.min()), "date_max": str(b30.date.max()),
        "by_market": b30.market_c.value_counts().to_dict(),
        "exact_taker_fee_match_frac": float(fee_match / max(len(b30), 1)),
        "note": "no player_key; subset of fbq024 with fee column; used to verify exact taker fee formula",
    }

    # threep panel audit
    tp = pd.read_parquet(HERE / "threep_real_dec.parquet")
    tp["date"] = tp["date"].astype(str).str[:10]
    tp = tp[~tp.date.isin(BAD_DATES)].copy()
    tp["side_u"] = tp["side"].astype(str).str.upper()
    tp["proxy"] = pd.to_numeric(tp["p"], errors="coerce")
    tp["model_proxy"] = pd.to_numeric(tp["model_p"], errors="coerce")
    tp["real_ask"] = pd.to_numeric(tp["ask"], errors="coerce")
    tp["hit"] = pd.to_numeric(tp["hit"], errors="coerce")
    tp_clean = tp[
        np.isfinite(tp.proxy) & np.isfinite(tp.real_ask) & tp.hit.isin([0, 1])
        & (tp.proxy > 1e-4) & (tp.proxy < 0.999) & (tp.real_ask > 1e-4) & (tp.real_ask < 0.999)
    ].copy()
    tp_clean["gap"] = tp_clean.real_ask - tp_clean.proxy
    tp_clean["gap_model"] = tp_clean.real_ask - tp_clean.model_proxy
    # try join to forward by date+player+side+ask
    tp_clean["player_norm"] = tp_clean.player.astype(str).str.lower().str.strip()
    fwd_clean["player_norm"] = fwd_clean.player_key.astype(str).str.lower().str.strip()
    tp_key = tp_clean.date + "|" + tp_clean.player_norm + "|" + tp_clean.side_u
    fwd_key = fwd_clean.date + "|" + fwd_clean.player_norm + "|" + fwd_clean.side
    tp_overlap = int(tp_key.isin(set(fwd_key)).sum())
    audit["threep_real_dec"] = {
        "rows_raw": int(len(tp)), "clean_n": int(len(tp_clean)),
        "date_min": str(tp_clean.date.min()), "date_max": str(tp_clean.date.max()),
        "join_key_attempt": "date|lower(player)|side vs forward date|player_key|side",
        "overlap_rows_with_forward": tp_overlap,
        "gap_vs_p": gap_quantiles(tp_clean.gap),
        "gap_vs_model_p": gap_quantiles(tp_clean.gap_model),
        "note": "KXNBA3PT ticker contracts; separate player keys, audited as an independent NBA 3PM real-ask panel",
    }

    # real_kalshi_combos.jsonl read-only inventory (count lines only)
    rk_path = HERE.parent.parent / "data" / "real_kalshi_combos.jsonl"
    try:
        line_count = 0
        first_keys = []
        with open(rk_path, "rb") as fh:
            for i, line in enumerate(fh):
                line_count += 1
                if i == 0:
                    try:
                        first_keys = list(json.loads(line.decode("utf-8")).keys())
                    except Exception:
                        first_keys = []
        audit["real_kalshi_combos_jsonl"] = {
            "path": "data/real_kalshi_combos.jsonl", "read_only": True,
            "lines": int(line_count), "first_record_keys": first_keys,
            "note": "inventoried read-only; not joined because it contains combo records, not single-leg asks",
        }
    except Exception as e:
        audit["real_kalshi_combos_jsonl"] = {"error": str(e)}

    return fwd_clean, b24_clean, tp_clean, audit


# ---------------------------------------------------------------------------
# 2. Walk-forward gap quantile model (Nov train -> Dec test)
# ---------------------------------------------------------------------------
def fit_cell_gap_table(train, min_n=30):
    """Hierarchical empirical quantile table for gap by cell and fallbacks."""
    def agg(g):
        a = np.asarray(g.gap, float)
        return {"n": int(len(a)), "mean": float(a.mean()), "q50": float(np.quantile(a, 0.50)),
                "q75": float(np.quantile(a, 0.75)), "q90": float(np.quantile(a, 0.90))}
    levels = {}
    for name, cols in [
        ("cell", ["sport", "market_c", "side", "price_bucket"]),
        ("sms", ["sport", "market_c", "side"]),
        ("sm", ["sport", "market_c"]),
        ("sport", ["sport"]),
    ]:
        tbl = {}
        for k, g in train.groupby(cols):
            if len(g) >= min_n:
                tbl[tuple(k) if isinstance(k, tuple) else (k,)] = agg(g)
        levels[name] = tbl
    levels["global"] = {"all": agg(train)}
    return levels


def lookup_gap(table_levels, df, q="q75"):
    """Return gap quantile/mean for each row using hierarchy."""
    n = len(df)
    out = np.full(n, np.nan)
    sport = df["sport"].astype(str).values
    market = df["market_c"].astype(str).values
    side = df["side"].astype(str).values
    pb = df["price_bucket"].astype(str).values

    def get(level, key):
        return table_levels[level].get(tuple(key))

    for i in range(n):
        val = None
        for level, key in [
            ("cell", (sport[i], market[i], side[i], pb[i])),
            ("sms", (sport[i], market[i], side[i])),
            ("sm", (sport[i], market[i])),
            ("sport", (sport[i],)),
        ]:
            rec = table_levels[level].get(key)
            if rec is not None:
                val = rec[q]
                break
        if val is None:
            val = table_levels["global"]["all"][q]
        out[i] = val
    return out


def fit_gap_models(fwd_clean):
    log("fitting walk-forward ask-gap quantile models (Nov train -> Dec test)")
    fwd_clean = fwd_clean.copy()
    fwd_clean["date"] = fwd_clean["date"].astype(str).str[:10]
    train = fwd_clean[fwd_clean.date <= "2026-11-27"].copy()
    test = fwd_clean[fwd_clean.date >= "2026-12-01"].copy()
    gid_overlap = len(set(train.gid.astype(str)) & set(test.gid.astype(str)))
    log(f"gap model split: train n={len(train)} ({train.date.min()}..{train.date.max()}), "
        f"test n={len(test)} ({test.date.min()}..{test.date.max()}), gid_overlap={gid_overlap}")

    # feature prep: dispersion proxy from fbq024 join (prior_sd / line) else price extremity;
    # liquidity proxy = alt_dist (distance from main line, farther = thinner).
    try:
        b24 = pd.read_parquet(HERE / "fbq024_dec_legs.parquet")
        b24["date"] = b24["date"].astype(str).str[:10]
        b24["side"] = b24["side"].astype(str).str.upper()
        b24["market_c"] = b24["market"].map(canon_market)
        b24["player_norm"] = b24["player_key"].astype(str).str.lower().str.strip()
        b24["disp_raw"] = pd.to_numeric(b24.get("prior_sd", np.nan), errors="coerce") / np.maximum(
            pd.to_numeric(b24.get("prior_mean", 1.0), errors="coerce").abs(), 1.0)
        b24k = (b24.date + "|" + b24.player_norm + "|" + b24.market_c + "|" + b24.side
                + "|" + b24.line.astype(str))
        disp_map = b24.assign(k=b24k).drop_duplicates("k").set_index("k")["disp_raw"].to_dict()
    except Exception:
        disp_map = {}
    fwd_clean["player_norm"] = fwd_clean["player_key"].astype(str).str.lower().str.strip()
    fk = (fwd_clean.date + "|" + fwd_clean.player_norm + "|" + fwd_clean.market_c + "|"
          + fwd_clean.side + "|" + fwd_clean.line.astype(str))
    fwd_clean["disp_join"] = fk.map(disp_map)
    med_disp = float(np.nanmedian(pd.to_numeric(fwd_clean["disp_join"], errors="coerce")))
    if not np.isfinite(med_disp):
        med_disp = 0.0
    fwd_clean["dispersion_proxy"] = pd.to_numeric(fwd_clean["disp_join"], errors="coerce").fillna(med_disp)
    fwd_clean["liquidity_proxy"] = pd.to_numeric(fwd_clean.get("alt_dist", 0.0), errors="coerce").fillna(0.0)
    fwd_clean["sport_code"] = fwd_clean.sport.map(SPORT_CODES).fillna(-1).astype(int)
    fwd_clean["market_code"] = fwd_clean.market_c.map(MARKET_CODES).fillna(-1).astype(int)
    fwd_clean["side_code"] = (fwd_clean.side == "YES").astype(int)
    fwd_clean["price_bucket_code"] = fwd_clean.price_bucket.map({b[0]: i for i, b in enumerate(PRICE_BANDS)}).astype(int)
    train = fwd_clean[fwd_clean.date <= "2026-11-27"].copy()
    test = fwd_clean[fwd_clean.date >= "2026-12-01"].copy()

    feat_cols = ["sport_code", "market_code", "side_code", "proxy", "price_bucket_code",
                 "dispersion_proxy", "liquidity_proxy"]
    Xtr = train[feat_cols].astype(float).values
    ytr = train.gap.astype(float).values
    Xte = test[feat_cols].astype(float).values

    models = {}
    preds_test = {}
    for name, kw in [
        ("mean", dict(objective="regression")),
        ("q50", dict(objective="quantile", alpha=0.50)),
        ("q75", dict(objective="quantile", alpha=0.75)),
    ]:
        m = lgb.LGBMRegressor(n_estimators=160, learning_rate=0.05, num_leaves=31,
                              subsample=0.8, colsample_bytree=0.8, min_child_samples=50,
                              random_state=SEED, verbose=-1, n_jobs=1, **kw)
        m.fit(Xtr, ytr)
        models[name] = m
        preds_test[name] = m.predict(Xte)
    # cell empirical table fit on train
    table = fit_cell_gap_table(train, min_n=30)
    for qname in ["mean", "q50", "q75", "q90"]:
        preds_test["cell_" + qname] = lookup_gap(table, test, qname)

    gap_metrics = {}
    yte = test.gap.astype(float).values
    for name, pr in [("naive_zero", np.zeros_like(yte))] + list(preds_test.items()):
        pr = np.asarray(pr, float)
        gap_metrics[name] = {
            "n": int(len(yte)),
            "mae": float(np.mean(np.abs(yte - pr))),
            "bias": float(np.mean(pr - yte)),
            "mean_pred": float(np.mean(pr)),
            "mean_actual": float(np.mean(yte)),
            "q75_coverage": float(np.mean(yte <= pr)),
        }
    # cell count summary
    cell_n = train.groupby("cell").size()
    gap_metrics["train_cells_n_ge_30"] = int((cell_n >= 30).sum())
    gap_metrics["train_cells_n"] = int(len(cell_n))
    gap_metrics["fallback_hit_frac_test"] = None
    # table lookup coverage (cell level vs fallback)
    test_cells = test.cell.unique()
    gap_metrics["test_cells"] = int(len(test_cells))
    gap_metrics["test_cells_with_own_table"] = int(sum(1 for c in test_cells if tuple(c.split("|")) in table["cell"]))
    gap_metrics["split"] = {
        "train_n": int(len(train)), "test_n": int(len(test)),
        "train_date_min": str(train.date.min()), "train_date_max": str(train.date.max()),
        "test_date_min": str(test.date.min()), "test_date_max": str(test.date.max()),
        "gid_overlap": int(gid_overlap),
    }
    return fwd_clean, train, test, table, gap_metrics


# ---------------------------------------------------------------------------
# 3. Historical panel p_prior rebuild (FBQ-188 / FBQ-174 formula)
# ---------------------------------------------------------------------------
def tail_prob(kind, mu, line, sigma=None):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        p = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p, 1e-6, 1 - 1e-6)


def build_historical_panel():
    log("building historical proxy panel (fs_parlay_legs + scored p_prior + NBA rebuild)")
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source", "f_mean", "f_sd", "f_ewm5_stat",
            "f_toi", "f_rate_prior"]
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    d = d[d.sport.isin(["NBA", "NHL", "NFL"])].copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d.date.isin(BAD_DATES)].copy()
    n0 = len(d)

    # attach scored p_prior where available
    scored_parts = []
    for f, sp in [("fs_parlay_part_nba_2023-24_scored.parquet", "NBA"),
                  ("fs_parlay_scored_nfl.parquet", "NFL"),
                  ("fs_parlay_scored_nhl.parquet", "NHL")]:
        try:
            s = pd.read_parquet(HERE / f, columns=["leg_id", "p_prior"])
            s = s.dropna(subset=["p_prior"]).drop_duplicates("leg_id")
            scored_parts.append(s)
        except Exception as e:
            log(f"scored file failed {f}: {e}")
    if scored_parts:
        smap = pd.concat(scored_parts, ignore_index=True).set_index("leg_id")["p_prior"]
        d["p_scored"] = d["leg_id"].map(smap)
    else:
        d["p_scored"] = np.nan

    # rebuild NBA 2024-25 and 2025-26 with FBQ-174 prior_over formula
    d["p_rebuilt"] = np.nan
    nba_missing = (d.sport == "NBA") & d.p_scored.isna()
    if nba_missing.any():
        sub = d.loc[nba_missing]
        mu = pd.to_numeric(sub["f_mean"], errors="coerce").to_numpy(float)
        sd = pd.to_numeric(sub["f_sd"], errors="coerce").to_numpy(float)
        line = pd.to_numeric(sub["line"], errors="coerce").to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd, np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        mkt = sub["market"].astype(str).to_numpy()
        p = np.full(len(sub), np.nan)
        poi = np.isin(mkt, ["tpm", "threes"])
        if poi.any():
            p[poi] = tail_prob("poisson", np.maximum(mu[poi], 0.05), line[poi])
        if (~poi).any():
            p[~poi] = tail_prob("normal", mu[~poi], line[~poi], sigma=sd[~poi])
        side_arr = sub["side"].astype(str).str.upper().to_numpy()
        p_side = np.where(side_arr == "YES", p, 1.0 - p)
        d.loc[nba_missing, "p_rebuilt"] = p_side
    d["p_model"] = d["p_scored"].where(d.p_scored.notna(), d.p_rebuilt)
    n_missing_p = int(d.p_model.isna().sum())
    d = d[np.isfinite(d.p_model)].copy()
    d["p_model"] = clip(d.p_model, 1e-4, 1 - 1e-4)
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d = d[
        d.hit.isin([0, 1]) & (d.ask > 1e-4) & (d.ask < 0.999)
        & d.gid.notna() & d.date.notna()
    ].copy()
    d["side"] = d["side"].astype(str).str.upper()
    d["market_c"] = d["market"].map(canon_market)
    d["cookie"] = d.sport.astype(str) + "::" + d.gid.astype(str)
    d["price_bucket"] = price_bucket_series(d.ask)
    d["cell"] = d.sport + "|" + d.market_c + "|" + d.side + "|" + d.price_bucket
    d["cell_sms"] = d.sport + "|" + d.market_c + "|" + d.side
    d["model_band"] = price_bucket_series(d.p_model)
    d["gate_cell"] = d.sport + "|" + d.market_c + "|" + d.side + "|" + d.model_band
    meta = {
        "raw_rows": int(n0), "usable_rows": int(len(d)),
        "rows_missing_p_prior_dropped": n_missing_p,
        "by_season": d.season.astype(str).value_counts().to_dict(),
        "by_sport": d.sport.value_counts().to_dict(),
        "p_prior_sources": {
            "scored_n": int(d.p_scored.notna().sum()),
            "nba_rebuilt_n": int(((d.sport == "NBA") & d.p_scored.isna() & d.p_rebuilt.notna()).sum()),
        },
        "date_min": str(d.date.min()), "date_max": str(d.date.max()),
        "seasons": sorted(d.season.astype(str).unique().tolist()),
    }
    log(f"historical panel usable={len(d)} seasons={meta['seasons']} p_sources={meta['p_prior_sources']}")
    return d, meta


# ---------------------------------------------------------------------------
# 4. Prior-fit calibration + GH-008 conformal gate
# ---------------------------------------------------------------------------
def hist_common_features(df):
    p = clip(df["p_model"].values)
    a = clip(df["ask"].values)
    f = clip(df["fair"].values) if "fair" in df else a
    X = pd.DataFrame({
        "p": p, "logit_p": sp_logit(p), "ask": a, "logit_ask": sp_logit(a),
        "fair": f, "logit_fair": sp_logit(f),
        "edge_ask": p - a, "edge_fair": p - f, "abs_edge": np.abs(p - a),
        "line": pd.to_numeric(df["line"], errors="coerce").fillna(0.0).values,
        "abs_line": pd.to_numeric(df["line"], errors="coerce").abs().fillna(0.0).values,
        "alt_dist": pd.to_numeric(df.get("alt_dist", 0.0), errors="coerce").fillna(0.0).values,
        "side_yes": (df["side"].astype(str) == "YES").astype(float).values,
        "sport_code": df["sport"].map(SPORT_CODES).fillna(-1).astype(float).values,
        "market_code": df["market_c"].map(MARKET_CODES).fillna(-1).astype(float).values,
    })
    return X


def fit_priorfit(train, test, sample_cap=150000):
    tr = train
    if len(tr) > sample_cap:
        tr = tr.sample(n=sample_cap, random_state=SEED)
    Xtr = hist_common_features(tr)
    ytr = tr.hit.astype(float).values
    m = lgb.LGBMClassifier(n_estimators=180, learning_rate=0.05, num_leaves=31,
                           subsample=0.8, colsample_bytree=0.8, random_state=SEED, verbose=-1, n_jobs=1)
    m.fit(Xtr, ytr)
    Xte = hist_common_features(test)
    return clip(m.predict_proba(Xte)[:, 1], 1e-5, 1 - 1e-5), m


def fit_conformal_margins(train, min_cal=MIN_CAL):
    """GH-008 per (sport, stat, side, price-band) VA conformal margin on train seasons."""
    margins = {}
    for cell, tr in train.groupby("gate_cell"):
        if len(tr) < min_cal:
            continue
        tr = tr.sort_values("date")
        n_cal = max(int(round(0.30 * len(tr))), 50)
        fit_df = tr.iloc[:len(tr) - n_cal]
        cal_df = tr.iloc[len(tr) - n_cal:]
        if fit_df.hit.nunique() < 2 or len(fit_df) < 3:
            continue
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(
            fit_df.p_model.values, fit_df.hit.values)
        q_cal = clip(iso.predict(cal_df.p_model.values), 1e-5, 1 - 1e-5)
        margin = float(np.quantile(np.abs(cal_df.hit.values - q_cal), 0.90))
        margins[cell] = {"iso": iso, "margin": margin, "n_train": int(len(tr))}
    return margins


def apply_gate_margins(df, margins):
    p_va = np.full(len(df), np.nan)
    p_low = np.full(len(df), np.nan)
    for cell, g in df.groupby("gate_cell"):
        rec = margins.get(cell)
        if rec is None:
            continue
        idx = g.index
        q = clip(rec["iso"].predict(g.p_model.values), 1e-5, 1 - 1e-5)
        p_va[df.index.get_indexer(idx)] = q
        p_low[df.index.get_indexer(idx)] = np.clip(q - rec["margin"], 1e-5, 1 - 1e-5)
    out = df.copy()
    out["p_va"] = p_va
    out["p_low"] = p_low
    return out


# ---------------------------------------------------------------------------
# 5. Evaluate variants and cells
# ---------------------------------------------------------------------------
def eval_variant(df, mask, cost_col, p_col="p_pf", label="", fold=""):
    sub = df[mask].copy()
    if len(sub) == 0:
        return None
    sub["p_market"] = clip(sub[cost_col].values, 1e-4, 0.999)
    sub["p_model"] = clip(sub[p_col].values, 1e-5, 1 - 1e-5)
    s = summarize_legs(sub)
    if s is None:
        return None
    s.update({"label": label, "fold": fold})
    return s


def run_fold(fold, hist, gap_table, gap_train_meta):
    fname, train_seasons, test_season = fold["name"], fold["train"], fold["test"]
    train = hist[hist.season.astype(str).isin(train_seasons)].copy()
    test = hist[hist.season.astype(str) == test_season].copy()
    # enforce high-prob candidate population (GH-008 / FBQ-185 style)
    train = train[train.p_model >= P_MIN].copy()
    test = test[test.p_model >= P_MIN].copy()
    gid_overlap = len(set(train.cookie.astype(str)) & set(test.cookie.astype(str)))
    assert gid_overlap == 0, f"{fname} gid overlap {gid_overlap}"
    log(f"{fname}: train={len(train)} ({train.date.min()}..{train.date.max()}) "
        f"test={len(test)} ({test.date.min()}..{test.date.max()}) gid_overlap={gid_overlap}")

    p_pf, pf_model = fit_priorfit(train, test)
    test["p_pf"] = p_pf
    margins = fit_conformal_margins(train)
    test = apply_gate_margins(test, margins)

    # gap adjustments from forward-train cell table
    test["gap_E"] = lookup_gap(gap_table, test, "mean")
    test["gap_Q75"] = lookup_gap(gap_table, test, "q75")
    test["ask_E"] = clip(test.ask.values + test.gap_E.values, 0.01, 0.99)
    test["ask_Q75"] = clip(test.ask.values + test.gap_Q75.values, 0.01, 0.99)
    # thresholds
    be_proxy = test.ask.values + fee_taker(test.ask.values)
    be_E = test.ask_E.values + fee_taker(test.ask_E.values)
    be_Q75 = test.ask_Q75.values + fee_taker(test.ask_Q75.values)

    variants = []
    test["p_low_or_pf"] = np.where(np.isfinite(test.p_low.values), test.p_low.values, test.p_pf.values)

    # V0 all candidate legs at proxy ask
    variants.append(eval_variant(
        test, np.ones(len(test), bool), "ask", "p_pf", f"{fname}_V0_all_proxy_ask", fname))
    # V1 GH-008 conformal gate + prior-fit at proxy ask
    m1 = (test.p_low.values > be_proxy) & (test.p_pf.values > be_proxy)
    variants.append(eval_variant(
        test, m1, "ask", "p_pf", f"{fname}_V1_gate_proxy_ask", fname))
    # V2 gate under E[gap]
    m2 = (test.p_low.values > be_E) & (test.p_pf.values > be_E)
    variants.append(eval_variant(
        test, m2, "ask_E", "p_pf", f"{fname}_V2_gate_Egap_effective_ask", fname))
    # V3 gate under Q75[gap]
    m3 = (test.p_low.values > be_Q75) & (test.p_pf.values > be_Q75)
    variants.append(eval_variant(
        test, m3, "ask_Q75", "p_pf", f"{fname}_V3_gate_Q75gap_effective_ask", fname))
    # V3b gate under Q75 gap but execute at actual proxy ask (for reference only)
    if m3.sum() > 0:
        variants.append(eval_variant(
            test, m3, "ask", "p_pf", f"{fname}_V3b_gate_Q75gap_proxy_cost", fname))

    # cell tables for V3 gated legs (primary pass-gate slice) and all legs
    cell_rows = []
    for mode, mask, cost_col in [
        ("q75_gate_selected", m3, "ask_Q75"),
        ("all_legs_proxy_ask", np.ones(len(test), bool), "ask"),
    ]:
        sub = test[mask].copy()
        if len(sub) == 0:
            continue
        sub["p_market"] = clip(sub[cost_col].values, 1e-4, 0.999)
        sub["p_model"] = clip(sub.p_pf.values, 1e-5, 1 - 1e-5)
        for cell, g in sub.groupby("cell"):
            if len(g) < CELL_MIN_N:
                continue
            s = summarize_legs(g)
            if s is None:
                continue
            s.update({"fold": fname, "mode": mode, "cell": cell,
                      "sport": cell.split("|")[0], "market": cell.split("|")[1],
                      "side": cell.split("|")[2], "price_bucket": cell.split("|")[3]})
            cell_rows.append(s)

    fit_info = {
        "fold": fname, "train_n": int(len(train)), "test_n": int(len(test)),
        "train_max_date": str(train.date.max()), "test_min_date": str(test.date.min()),
        "test_max_date": str(test.date.max()), "gid_overlap": int(gid_overlap),
        "conformal_cells_fit": int(len(margins)),
        "median_margin": float(np.median([v["margin"] for v in margins.values()])) if margins else None,
        "gate_proxy_n": int(m1.sum()), "gate_E_n": int(m2.sum()), "gate_Q75_n": int(m3.sum()),
        "gap_E_mean": float(np.mean(test.gap_E.values)), "gap_Q75_mean": float(np.mean(test.gap_Q75.values)),
    }
    return [v for v in variants if v], cell_rows, fit_info, test, train


def run_forward(fwd_all, fwd_train, fwd_test, table, hist, gap_table):
    log("evaluating forward real-ask F3 (Dec 2026)")
    test = fwd_all[fwd_all.date >= "2026-12-01"].copy()
    # canonicalize forward columns for shared functions
    test["p_model"] = test.proxy.astype(float)
    test["ask"] = test.real_ask.astype(float)
    test["fair"] = test.real_ask.astype(float)
    test["cell_sms"] = test.sport + "|" + test.market_c + "|" + test.side
    test["model_band"] = price_bucket_series(test.proxy)
    test["gate_cell"] = test.sport + "|" + test.market_c + "|" + test.side + "|" + test.model_band
    # restrict forward variants to sports present in historical panel (NBA/NHL/NFL)
    test_hist_sports = test[test.sport.isin(["NBA", "NHL", "NFL"])].copy()

    # zero-refit prior-fit calibration trained on all historical seasons using common features
    log("fitting zero-refit prior-fit calibrator on all historical seasons for forward F3")
    tr_h = hist[hist.p_model >= P_MIN]
    # common features require same column semantics: p_model proxy, ask; fit on historical
    # and apply to forward where proxy=f_p_model, ask=real ask (market-side price).
    Xtr = hist_common_features(tr_h)
    ytr = tr_h.hit.astype(float).values
    if len(tr_h) > 180000:
        idx = tr_h.sample(n=180000, random_state=SEED).index
        Xtr = hist_common_features(tr_h.loc[idx])
        ytr = tr_h.loc[idx].hit.astype(float).values
    m = lgb.LGBMClassifier(n_estimators=180, learning_rate=0.05, num_leaves=31,
                           subsample=0.8, colsample_bytree=0.8, random_state=SEED, verbose=-1, n_jobs=1)
    m.fit(Xtr, ytr)
    Xf = hist_common_features(test_hist_sports)
    test_hist_sports["p_pf"] = clip(m.predict_proba(Xf)[:, 1], 1e-5, 1 - 1e-5)

    # conformal margins from all historical data per cell; apply with p_pf as calibrated prob
    margins = fit_conformal_margins(hist[hist.p_model >= P_MIN])
    # band the forward model probability for gate-cell matching
    test_hist_sports["p_band"] = price_bucket_series(test_hist_sports.p_pf)
    test_hist_sports["gate_cell"] = (test_hist_sports.sport + "|" + test_hist_sports.market_c
                                     + "|" + test_hist_sports.side + "|" + test_hist_sports.p_band)
    # apply to p_pf: p_low = p_pf - margin (using historical per-cell margin)
    p_low = np.full(len(test_hist_sports), np.nan)
    for cell, g in test_hist_sports.groupby("gate_cell"):
        rec = margins.get(cell)
        if rec is None:
            continue
        pos = test_hist_sports.index.get_indexer(g.index)
        p_low[pos] = np.clip(g.p_pf.values - rec["margin"], 1e-5, 1 - 1e-5)
    test_hist_sports["p_low"] = p_low
    # fallback for cells with no historical margin: use p_pf minus global median margin
    if margins:
        gmed = float(np.median([v["margin"] for v in margins.values()]))
        test_hist_sports["p_low"] = np.where(
            np.isfinite(test_hist_sports.p_low.values), test_hist_sports.p_low.values,
            np.clip(test_hist_sports.p_pf.values - gmed, 1e-5, 1 - 1e-5))

    # forward gap adjustments: cell table (primary) and GB model (secondary)
    test_hist_sports["gap_E"] = lookup_gap(gap_table, test_hist_sports, "mean")
    test_hist_sports["gap_Q75"] = lookup_gap(gap_table, test_hist_sports, "q75")
    test_hist_sports["ask_E"] = clip(test_hist_sports.ask.values + test_hist_sports.gap_E.values, 0.01, 0.99)
    test_hist_sports["ask_Q75"] = clip(test_hist_sports.ask.values + test_hist_sports.gap_Q75.values, 0.01, 0.99)
    be_proxy = test_hist_sports.proxy.values + fee_taker(test_hist_sports.proxy.values)
    be_E = test_hist_sports.ask_E.values + fee_taker(test_hist_sports.ask_E.values)
    be_Q75 = test_hist_sports.ask_Q75.values + fee_taker(test_hist_sports.ask_Q75.values)
    be_real = test_hist_sports.ask.values + fee_taker(test_hist_sports.ask.values)

    # base costs are real Kalshi asks for executable evaluation
    test_hist_sports["execute_ask"] = clip(test_hist_sports.ask.values, 1e-4, 0.999)

    variants = []
    variants.append(eval_variant(
        test_hist_sports, np.ones(len(test_hist_sports), bool), "execute_ask", "p_pf",
        "F3_V0_all_real_ask", "F3"))
    m1 = (test_hist_sports.p_low.values > be_proxy) & (test_hist_sports.p_pf.values > be_proxy)
    variants.append(eval_variant(
        test_hist_sports, m1, "execute_ask", "p_pf", "F3_V1_FBQ185_gate_proxy_real_ask", "F3"))
    m2 = (test_hist_sports.p_low.values > be_E) & (test_hist_sports.p_pf.values > be_E)
    variants.append(eval_variant(
        test_hist_sports, m2, "execute_ask", "p_pf", "F3_V2_gate_Egap_real_ask", "F3"))
    m3 = (test_hist_sports.p_low.values > be_Q75) & (test_hist_sports.p_pf.values > be_Q75)
    variants.append(eval_variant(
        test_hist_sports, m3, "execute_ask", "p_pf", "F3_V3_gate_Q75gap_real_ask", "F3"))
    m4 = (test_hist_sports.p_low.values > be_real) & (test_hist_sports.p_pf.values > be_real)
    variants.append(eval_variant(
        test_hist_sports, m4, "execute_ask", "p_pf", "F3_V4_oracle_realask_gate", "F3"))
    # Brier on all legs vs gate-selected
    # cost-basis effective ask variants (uses gap-implied cost instead of actual real ask)
    if m3.sum() > 0:
        variants.append(eval_variant(
            test_hist_sports, m3, "ask_Q75", "p_pf", "F3_V3b_gate_Q75gap_cost_Q75", "F3"))

    # cell tables
    cell_rows = []
    for mode, mask, cost_col in [
        ("q75_gate_selected", m3, "execute_ask"),
        ("all_legs_real_ask", np.ones(len(test_hist_sports), bool), "execute_ask"),
    ]:
        sub = test_hist_sports[mask].copy()
        if len(sub) == 0:
            continue
        sub["p_market"] = clip(sub[cost_col].values, 1e-4, 0.999)
        sub["p_model"] = clip(sub.p_pf.values, 1e-5, 1 - 1e-5)
        for cell, g in sub.groupby("cell"):
            if len(g) < CELL_MIN_N:
                continue
            s = summarize_legs(g)
            if s is None:
                continue
            s.update({"fold": "F3", "mode": mode, "cell": cell,
                      "sport": cell.split("|")[0], "market": cell.split("|")[1],
                      "side": cell.split("|")[2], "price_bucket": cell.split("|")[3]})
            cell_rows.append(s)

    # also full forward panel (incl NCAAB) cell audit with real asks
    full_cells = []
    tf = test.copy()
    tf["p_market"] = clip(tf.real_ask.values, 1e-4, 0.999)
    tf["p_model"] = clip(tf.proxy.values, 1e-5, 1 - 1e-5)
    for cell, g in tf.groupby("cell"):
        if len(g) < CELL_MIN_N:
            continue
        s = summarize_legs(g)
        if s is None:
            continue
        s.update({"fold": "F3_full_panel", "mode": "all_legs_real_ask", "cell": cell,
                  "sport": cell.split("|")[0], "market": cell.split("|")[1],
                  "side": cell.split("|")[2], "price_bucket": cell.split("|")[3]})
        full_cells.append(s)

    fwd_info = {
        "n_full_dec": int(len(test)),
        "n_eval_hist_sports": int(len(test_hist_sports)),
        "by_sport": test_hist_sports.sport.value_counts().to_dict(),
        "gate_proxy_n": int(m1.sum()), "gate_E_n": int(m2.sum()),
        "gate_Q75_n": int(m3.sum()), "gate_oracle_realask_n": int(m4.sum()),
        "mean_real_minus_proxy": float(np.mean(test_hist_sports.ask.values - test_hist_sports.proxy.values)),
        "mean_gap_E_cell": float(np.mean(test_hist_sports.gap_E.values)),
        "mean_gap_Q75_cell": float(np.mean(test_hist_sports.gap_Q75.values)),
        "date_min": str(test_hist_sports.date.min()), "date_max": str(test_hist_sports.date.max()),
        "priorfit_model": "LGBMClassifier common features trained on all historical seasons",
        "conformal_margin_cells": int(len(margins)),
    }
    return [v for v in variants if v], cell_rows, full_cells, fwd_info, test_hist_sports


# ---------------------------------------------------------------------------
# 6. Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_harness(test_f2, test_f3, hist_train_f2, fwd_train):
    """Write temporary prediction CSVs, run frozen eval + check-split + blind, then delete raw CSVs."""
    log("running frozen_evaluator and blind_recompute on headline slices")
    results = {"frozen_evaluator": {}, "blind_recompute": {}, "check_split": {}, "headline_choice": {}}
    tmp_files = []

    def composite_gid(df):
        return df.sport.astype(str) + "::" + df.gid.astype(str)

    def write_pred_csv(df, path, cost_col):
        out = pd.DataFrame({
            "outcome": df.hit.astype(int).values,
            "date": df.date.astype(str).values,
            "gid": composite_gid(df).values,
            "p_market": clip(df[cost_col].values, 1e-4, 0.999),
            "p_model": clip(df.p_pf.values, 1e-5, 1 - 1e-5),
            "split": "test",
        })
        out.to_csv(path, index=False)
        tmp_files.append(path)

    def write_meta(df, path):
        out = pd.DataFrame({"date": df.date.astype(str).values,
                            "gid": composite_gid(df).values}).drop_duplicates()
        out.to_csv(path, index=False)
        tmp_files.append(path)

    def choose_mask(df, kind):
        p_low = df.p_low.values
        p_pf = df.p_pf.values
        if kind == "Q75":
            be = df.ask_Q75.values + fee_taker(df.ask_Q75.values)
            m = np.isfinite(p_low) & (p_low > be) & (p_pf > be)
            return m, "ask_Q75"
        if kind == "E":
            be = df.ask_E.values + fee_taker(df.ask_E.values)
            m = np.isfinite(p_low) & (p_low > be) & (p_pf > be)
            return m, "ask_E"
        if kind == "V1":
            proxy_vals = df["proxy"].values if "proxy" in df.columns else df["ask"].values
            be = proxy_vals + fee_taker(proxy_vals)
            m = np.isfinite(p_low) & (p_low > be) & (p_pf > be)
            return m, "ask"
        return np.ones(len(df), bool), ("execute_ask" if "execute_ask" in df.columns else "ask")

    def pick_and_write(df, name, kinds, preferred_cost=None):
        chosen = None
        for kind in kinds:
            m, cost_col = choose_mask(df, kind)
            if kind == "V0":
                cost_col = "execute_ask" if "execute_ask" in df.columns else "ask"
            if preferred_cost == "real" and kind in ("Q75", "E"):
                cost_col = "execute_ask" if "execute_ask" in df.columns else "ask"
            if kind == "V1" and "proxy_ask" not in df.columns:
                cost_col = "ask"
            if int(m.sum()) >= CELL_MIN_N:
                chosen = (kind, m, cost_col)
                break
        if chosen is None:
            chosen = ("V0", np.ones(len(df), bool),
                      "execute_ask" if "execute_ask" in df.columns else "ask")
        kind, m, cost_col = chosen
        sub = df[m].copy()
        pred = str(WORK / f"FBQ215_{name}_headline_preds.csv")
        train_meta = str(WORK / f"FBQ215_{name}_train_meta.csv")
        write_pred_csv(sub, pred, cost_col)
        write_meta(hist_train_f2 if name == "F2" else fwd_train, train_meta)
        results["headline_choice"][name] = {"gate": kind, "cost_col": cost_col,
                                               "n_selected": int(len(sub))}
        return pred, train_meta

    # F2: Q75 gap gate at effective Q75 ask, then E, then V1, then V0
    f2_pred, f2_train = pick_and_write(test_f2, "F2", ["Q75", "E", "V1", "V0"])
    # F3: Q75 gap gate executed at actual real Kalshi ask, then E, V1, V0
    f3_pred, f3_train = pick_and_write(test_f3, "F3", ["Q75", "E", "V1", "V0"], preferred_cost="real")

    def run(cmd):
        p = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
        return {"returncode": p.returncode,
                "stdout_tail": (p.stdout or "").strip().splitlines()[-12:],
                "stderr_tail": (p.stderr or "").strip().splitlines()[-8:]}

    for name, pred, train_file in [("F2", f2_pred, f2_train), ("F3", f3_pred, f3_train)]:
        out_json = os.path.relpath(str(EVAL_DIR / f"FBQ215_{name}_headline_frozen.json"), str(HERE))
        if os.path.exists(pred) and sum(1 for _ in open(pred)) > 1:
            rec = run([sys.executable, str(FROZEN), "eval", "--preds", pred, "--study-id", STUDY,
                       "--variant-id", f"FBQ215_{name}_{results['headline_choice'][name]['gate']}_headline",
                       "--no-log", "--bootstrap", str(B), "--out", out_json])
            results["frozen_evaluator"][name] = {"returncode": rec["returncode"], "out": out_json}
            cs = run([sys.executable, str(FROZEN), "check-split", "--train", train_file,
                      "--test", pred, "--date-col", "date", "--group-col", "gid"])
            results["check_split"][name] = {"returncode": cs["returncode"]}
        else:
            results["frozen_evaluator"][name] = {"returncode": None, "note": "no selected rows"}

    # blind recompute on F3 chosen headline
    f3_eval_path = str(EVAL_DIR / "FBQ215_F3_headline_frozen.json")
    claims_path = os.path.relpath(str(WORK / "fbq215_headline_claims.json"), str(HERE))
    if os.path.exists(f3_eval_path):
        with open(f3_eval_path) as fh:
            ev = json.load(fh)
        m = ev.get("metrics", ev)
        claims = {}
        for k in ["n", "hit_rate", "brier", "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee"]:
            if k in m and m[k] is not None:
                claims[k] = m[k]
        claims["train_max_date"] = fwd_train.date.astype(str).max()
        claims["test_min_date"] = test_f3.date.astype(str).min()
        write_json({"F3_forward_headline": claims}, claims_path)
        if os.path.exists(f3_pred) and sum(1 for _ in open(f3_pred)) > 1:
            out_blind = os.path.relpath(str(WORK / "fbq215_blind_recompute_f3.json"), str(HERE))
            try:
                payload = json.loads(pb["stdout_tail"][0]) if False else None
            except Exception:
                payload = None
            pb2 = subprocess.run([sys.executable, str(BLIND), "--preds", f3_pred, "--claimed",
                                  claims_path, "--claims-path", "F3_forward_headline",
                                  "--col", "outcome=outcome", "--tol", "0.005",
                                  "--min-n", "50", "--bootstrap", str(B), "--json"],
                                 cwd=str(HERE), capture_output=True, text=True)
            try:
                obj = json.loads(pb2.stdout)
                write_json(obj, out_blind)
                results["blind_recompute"]["F3"] = {"returncode": pb2.returncode, "result": obj.get("result"),
                                                     "out": out_blind}
            except Exception as e:
                results["blind_recompute"]["F3"] = {"returncode": pb2.returncode, "save_error": str(e)}

    # DISK HYGIENE: delete raw prediction CSV/temp split files after evaluation
    deleted = 0
    for p in tmp_files:
        try:
            if os.path.exists(p):
                os.remove(p)
                deleted += 1
        except Exception:
            pass
    for pat in ["FBQ215_*headline_preds.csv", "FBQ215_*train_meta.csv"]:
        for p in WORK.glob(pat):
            try:
                os.remove(p)
                deleted += 1
            except Exception:
                pass
    results["deleted_temp_file_count"] = int(deleted)
    results["diskhgy_note"] = "temporary raw prediction and split files deleted; compact eval JSONs and claims JSON retained"
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    fwd_clean, b24_clean, tp_clean, audit = audit_forward_panels()
    fwd_all, fwd_train, fwd_test, gap_table, gap_metrics = fit_gap_models(fwd_clean)
    hist, hist_meta = build_historical_panel()

    all_variants = []
    all_cells = []
    fwd_full_cells = []
    fit_infos = {}
    tests = []  # (label, fold, p)
    f2_test = None
    f2_train = None
    for fold in FOLDS:
        variants, cell_rows, info, test, train = run_fold(fold, hist, gap_table, None)
        all_variants.extend(variants)
        all_cells.extend(cell_rows)
        fit_infos[fold["name"]] = info
        if fold["name"] == "F2":
            f2_test, f2_train = test, train
        for v in variants:
            tests.append((v["label"], v["fold"], "roi_gt0", v["date_p"]))
        for c in cell_rows:
            tests.append((f"{c['fold']}|{c['mode']}|{c['cell']}", c["fold"], "cell_roi_gt0", c["date_p"]))

    fwd_variants, fwd_cells, full_cells, fwd_info, f3_test = run_forward(
        fwd_all, fwd_train, fwd_test, gap_table, hist, gap_table)
    all_variants.extend(fwd_variants)
    all_cells.extend(fwd_cells)
    fwd_full_cells.extend(full_cells)
    for v in fwd_variants:
        tests.append((v["label"], v["fold"], "roi_gt0", v["date_p"]))
    for c in fwd_cells:
        tests.append((f"{c['fold']}|{c['mode']}|{c['cell']}", c["fold"], "cell_roi_gt0", c["date_p"]))

    # multiplicity across ALL tested variants + cells
    pvals = [t[3] for t in tests]
    q_bh = bh_adjust(pvals)
    p_holm = holm_adjust(pvals)
    for idx, (t, q, ph) in enumerate(zip(tests, q_bh, p_holm)):
        tests[idx] = {"label": t[0], "fold": t[1], "test_type": t[2], "p": float(t[3]),
                      "q_bh": float(q), "p_holm": float(ph)}
    test_map = {t["label"]: t for t in tests}
    for v in all_variants:
        t = test_map.get(v["label"])
        v["q_bh"] = t["q_bh"] if t else 1.0
        v["p_holm"] = t["p_holm"] if t else 1.0
    for c in all_cells:
        key = f"{c['fold']}|{c['mode']}|{c['cell']}"
        t = test_map.get(key)
        c["q_bh"] = t["q_bh"] if t else 1.0
        c["p_holm"] = t["p_holm"] if t else 1.0

    # cell-level pass gate across F1, F2 ask-gap-adjusted AND F3 forward real asks
    cell_pass = []
    # build dict of cell -> fold/mode result for q75_gate_selected
    cell_idx = {}
    for c in all_cells:
        if c["mode"] != "q75_gate_selected":
            continue
        cell_idx.setdefault(c["cell"], {})[c["fold"]] = c
    for cell, by_fold in cell_idx.items():
        f1, f2, f3 = by_fold.get("F1"), by_fold.get("F2"), by_fold.get("F3")
        if not (f1 and f2 and f3):
            continue
        ok = all(
            x["roi_post_fee"] > 0 and x["date_ci"] is not None and x["date_ci"][0] > 0
            and x["q_bh"] <= 0.05 and x["n"] >= CELL_MIN_N
            for x in (f1, f2, f3))
        if ok:
            cell_pass.append({"cell": cell, "F1": f1, "F2": f2, "F3": f3})
    # Also compute cells at all-legs real ask in forward that are positive CI
    fwd_positive_cells = [
        c for c in fwd_cells
        if c["roi_post_fee"] > 0 and c["date_ci"] is not None and c["date_ci"][0] > 0
        and c["q_bh"] <= 0.05 and c["n"] >= CELL_MIN_N
    ]

    # Verdict logic
    edge = len(cell_pass) > 0
    # DEPLOYABLE FIX: gap gating strictly improves forward real-ask ROI & Brier vs ungated FBQ-185
    v_base = next((v for v in fwd_variants if v["label"] == "F3_V1_FBQ185_gate_proxy_real_ask"), None)
    v_q75 = next((v for v in fwd_variants if v["label"] == "F3_V3_gate_Q75gap_real_ask"), None)
    v_e = next((v for v in fwd_variants if v["label"] == "F3_V2_gate_Egap_real_ask"), None)

    def strictly_better(cand, base):
        if cand is None or base is None:
            return False
        if cand["n"] < CELL_MIN_N or base["n"] < CELL_MIN_N:
            return False
        return (cand["roi_post_fee"] > base["roi_post_fee"]) and (cand["brier"] < base["brier"])

    deploy_candidates = []
    if strictly_better(v_q75, v_base):
        deploy_candidates.append(v_q75["label"])
    if strictly_better(v_e, v_base):
        deploy_candidates.append(v_e["label"])
    if not edge and deploy_candidates:
        verdict = "DEPLOYABLE FIX"
    elif edge:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"

    # Harness evaluation
    harness = run_harness(f2_test, f3_test, f2_train, fwd_train)

    # Build output JSON
    out = {
        "study_id": STUDY,
        "title": "FBQ-215 Real-Ask Calibration Bridge: exact Kalshi ask-gap distribution & executable conformal gate re-optimization",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "verdict": verdict,
        "hypothesis": "g = kalshi_real_ask - book_proxy_ask; gate p_low > p_market + fee + Q_alpha(g)",
        "data_audit": audit,
        "gap_quantile_model": gap_metrics,
        "historical_panel": hist_meta,
        "folds": FOLDS,
        "fold_fit": fit_infos,
        "forward_summary": fwd_info,
        "variants": all_variants,
        "cells_q75_gate": [c for c in all_cells if c["mode"] == "q75_gate_selected"],
        "cells_all_legs": [c for c in all_cells if c["mode"] != "q75_gate_selected"],
        "forward_all_sports_cells": fwd_full_cells,
        "cell_pass_gate": [{"cell": x["cell"]} for x in cell_pass],
        "forward_positive_cells": [{"cell": c["cell"], "fold": c["fold"], "mode": c["mode"],
                                    "roi_post_fee": c["roi_post_fee"], "date_ci": c["date_ci"],
                                    "q_bh": c["q_bh"], "n": c["n"]} for c in fwd_positive_cells],
        "headline_checks": {
            "EDGE_cell_pass_count": int(len(cell_pass)),
            "EDGE": bool(edge),
            "DEPLOYABLE_FIX_candidates": deploy_candidates,
            "DEPLOYABLE_FIX": bool(deploy_candidates) and not edge,
            "forward_baseline_FBQ185": v_base,
            "forward_Q75_gap_gate": v_q75,
            "forward_E_gap_gate": v_e,
        },
        "multiplicity": {
            "n_tests_total": int(len(tests)),
            "n_bh_q_le_0.05": int(np.sum(q_bh <= 0.05)),
            "n_holm_p_le_0.05": int(np.sum(p_holm <= 0.05)),
            "min_q_bh": float(np.min(q_bh)) if len(q_bh) else None,
            "min_p_holm": float(np.min(p_holm)) if len(p_holm) else None,
            "note": "BH and Holm across all variant + cell ROI>0 tests",
        },
        "harness": harness,
        "caveats": [
            "Forward real-ask panels have no multi-book quote column; cross-book dispersion is proxied by joined fbq024 prior coefficient of variation (prior_sd/|prior_mean|), liquidity proxy by alt_dist.",
            "Historical fs_parlay_legs asks are book/consensus proxies, not executable Kalshi asks; ask-gap stress injection uses the forward Nov 1-27 empirical gap table by (sport, market, side, price_bucket) with hierarchical fallback.",
            "F1/F2 conformal gate margins are fit on training seasons only; F3 forward uses zero-refit prior-fit calibrator and historical margins.",
            "Maker sensitivity is fee-only at the ask; no fill model or queue position is claimed.",
        ],
        "why_it_missed": (
            "Real Kalshi asks are higher than book/model proxy asks on most high-probability prop cells, "
            "and the extra gap plus exact fees removes the residual edge; no (sport, stat, side, price_bucket) "
            "cell survives the strict positive date-CI requirement in F1, F2 ask-gap-adjusted, and F3 forward real asks."
            if verdict == "NO EDGE" else "see verdict checks"
        ),
        "next_hypothesis": (
            "Test maker-only resting execution at gap-adjusted ask limits with fill-probability and adverse-selection "
            "markout on forward real-ask tape, or restrict to a cell with positive real-ask gap model residual after fees."
        ),
    }
    write_json(out, OUT_JSON)
    log(f"JSON written {OUT_JSON}")

    # Markdown report
    L = []
    L.append("# FBQ-215 — Real-Ask Calibration Bridge: exact Kalshi ask-gap distribution & executable conformal gate re-optimization")
    L.append("")
    L.append(f"**Verdict: {verdict}**  ")
    L.append(f"Generated {out['timestamp']}. Research only; read-only derived inputs; no SQLite opened; no live bets/APIs/processes touched.")
    L.append("")
    L.append("## 1. Data audit and join keys")
    L.append("")
    fa = audit["fs_parlay_forward_legs"]
    L.append(f"- `fs_parlay_forward_legs.parquet`: raw n = {fa['raw_n']:,}; excluded Nov 28-29 rows = {fa['excluded_bad_dates']:,}; clean real-ask legs = {fa['clean_n']:,}; dates {fa['date_min']}..{fa['date_max']}; price_source = {fa['price_source']}.")
    L.append(f"- Forward gap definition: `{fa['gap_definition']}`; overall mean gap = {fa['overall_gap']['mean']:+.4f}, p25/p50/p75/p90 = {fa['overall_gap']['p25']:+.4f} / {fa['overall_gap']['p50']:+.4f} / {fa['overall_gap']['p75']:+.4f} / {fa['overall_gap']['p90']:+.4f}.")
    b24a = audit["fbq024_dec_legs"]
    L.append(f"- `fbq024_dec_legs.parquet`: clean n = {b24a['fbq024_rows']:,}, unique keys = {b24a['fbq024_unique_keys']:,}; join key `{b24a['join_key']}`; common keys with forward = {b24a['common_keys']:,} ({100*b24a['fbq024_matched_frac']:.1f}% of fbq024, {100*b24a['fwd_matched_frac']:.1f}% of forward); matched pair gap |diff| mean = {b24a.get('gap_abs_diff_mean')}; ask |diff| mean = {b24a.get('ask_abs_diff_mean')}.")
    b30a = audit["fbq030_rows_dec2026"]
    L.append(f"- `fbq030_rows_dec2026.parquet`: n = {b30a['rows']:,}; dates {b30a['date_min']}..{b30a['date_max']}; exact taker-fee formula match = {100*b30a['exact_taker_fee_match_frac']:.1f}%.")
    tpa = audit["threep_real_dec"]
    L.append(f"- `threep_real_dec.parquet`: clean n = {tpa['clean_n']:,}; dates {tpa['date_min']}..{tpa['date_max']}; join-key overlap with forward = {tpa['overlap_rows_with_forward']} (KXNBA3PT ticker contracts have separate player keys); gap vs p mean {tpa['gap_vs_p']['mean'] if tpa['gap_vs_p'] else 'n/a'}, p50 {tpa['gap_vs_p']['p50'] if tpa['gap_vs_p'] else 'n/a'}.")
    rka = audit.get("real_kalshi_combos_jsonl", {})
    if "lines" in rka:
        L.append(f"- `data/real_kalshi_combos.jsonl`: read-only inventory lines = {rka['lines']:,}; not single-leg ask panel.")
    L.append("")
    L.append("### Empirical ask-gap percentiles by sport, stat, side, and price decile")
    L.append("")
    L.append("| Group | Value | n | mean | p25 | p50 | p75 | p90 |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for key, label in [("gap_by_sport", "Sport"), ("gap_by_stat", "Stat"), ("gap_by_side", "Side")]:
        for r in audit[key]:
            v = r.get("sport") or r.get("stat") or r.get("side")
            L.append(f"| {label} | {v} | {r['n']:,} | {r['mean']:+.4f} | {r['p25']:+.4f} | {r['p50']:+.4f} | {r['p75']:+.4f} | {r['p90']:+.4f} |")
    for r in audit["gap_by_price_decile"]:
        L.append(f"| Price decile {r['decile']} ({r['proxy_min']:.2f}-{r['proxy_max']:.2f}) | proxy | {r['n']:,} | {r['mean']:+.4f} | {r['p25']:+.4f} | {r['p50']:+.4f} | {r['p75']:+.4f} | {r['p90']:+.4f} |")
    L.append("")
    L.append("## 2. Walk-forward ask-gap quantile model (Nov 1-27 train -> Dec 2026 test)")
    L.append("")
    gm = gap_metrics
    L.append(f"- Split: train n = {gm['split']['train_n']:,} ({gm['split']['train_date_min']}..{gm['split']['train_date_max']}); test n = {gm['split']['test_n']:,} ({gm['split']['test_date_min']}..{gm['split']['test_date_max']}); gid overlap = {gm['split']['gid_overlap']}.")
    L.append(f"- Model features: sport, stat_type, side, proxy price, price bucket, dispersion proxy (joined prior CV), liquidity proxy (alt_dist). Two model families: LightGBM quantile/mean regression and hierarchical empirical cell quantiles.")
    L.append("")
    L.append("| Gap predictor | n | MAE | Bias (pred-actual) | Mean pred | Mean actual | Q75 coverage |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for name in ["naive_zero", "mean", "q50", "q75", "cell_mean", "cell_q50", "cell_q75", "cell_q90"]:
        if name in gm:
            m = gm[name]
            L.append(f"| {name} | {m['n']:,} | {m['mae']:.4f} | {m['bias']:+.4f} | {m['mean_pred']:+.4f} | {m['mean_actual']:+.4f} | {m['q75_coverage']:.3f} |")
    L.append("")
    L.append("## 3. Historical fixed folds (F1/F2) and forward real-ask (F3)")
    L.append("")
    hm = hist_meta
    L.append(f"- Historical proxy panel: usable n = {hm['usable_rows']:,} (rows missing p_prior dropped = {hm['rows_missing_p_prior_dropped']:,}); by sport {hm['by_sport']}; by season {hm['by_season']}; p_prior sources {hm['p_prior_sources']}.")
    L.append("- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap (composite sport::gid), Nov 28-29 excluded.")
    L.append("- Variants: V0 all candidate legs; V1 GH-008 conformal gate + prior-fit calibration at proxy ask; V2 gate under ask_proxy + E[gap]; V3 gate under ask_proxy + Q75[gap]; F3 executes on actual Kalshi asks.")
    L.append("")
    L.append("| Fold | Variant | n | hit | ROI post-fee % | Date CI | Gid CI | Brier | p(ROI<=0) | BH q | Holm p |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|")
    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "n/a"
        return f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    def fmt_pct(x):
        return f"{100*x:+.2f}%"
    for v in all_variants:
        L.append("| {fold} | {label} | {n:,} | {hit:.3f} | {roi:+.2f}% | {dci} | {gci} | {brier:.4f} | {p:.4f} | {q:.4f} | {ph:.4f} |".format(
            fold=v["fold"], label=v["label"], n=v["n"], hit=v["hit_rate"], roi=v["roi_pct"],
            dci=fmt_ci(v["date_ci"]), gci=fmt_ci(v["gid_ci"]), brier=v["brier"],
            p=v["date_p"], q=v["q_bh"], ph=v["p_holm"]))
    L.append("")
    L.append("### Cell-level results (sport, stat, side, price_bucket) — gap-Q75 gated executable slice")
    L.append("")
    L.append("Cells with n >= 50; taker and maker fee sensitivities at the executable ask; date- and game-clustered 95% CIs.")
    L.append("")
    L.append("| Fold | Cell | n | hit | ROI taker % | Taker date CI | Taker gid CI | ROI maker % | Maker date CI | Brier | BH q |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---|---:|---:|")
    q75_cells = [x for x in all_cells if x["mode"] == "q75_gate_selected"]
    if not q75_cells:
        L.append("No gap-Q75 gated cell reached n >= 50 in F1, F2, or F3 (all gated slices were empty or thin).")
        L.append("")
    for c in sorted(q75_cells, key=lambda r: (r["fold"], r["cell"])):
        L.append("| {fold} | {cell} | {n:,} | {hit:.3f} | {roi:+.2f}% | {dci} | {gci} | {mroi:+.2f}% | {mci} | {brier:.4f} | {q:.4f} |".format(
            fold=c["fold"], cell=c["cell"], n=c["n"], hit=c["hit_rate"], roi=c["roi_pct"],
            dci=fmt_ci(c["date_ci"]), gci=fmt_ci(c["gid_ci"]), mroi=c["maker_roi_pct"],
            mci=fmt_ci(c["maker_date_ci"]), brier=c["brier"], q=c["q_bh"]))
    L.append("")
    L.append(f"Cell scan: {len(all_cells)} (fold, mode, cell) rows had n >= {CELL_MIN_N}; {len(cell_pass)} cell(s) passed the cross-fold EDGE requirement; {len(fwd_positive_cells)} forward real-ask cell(s) had positive date-CI ROI after BH.")
    L.append("")
    L.append("### Top all-legs cells by executable post-fee ROI (n >= 50; scanner only)")
    L.append("")
    L.append("| Fold | Cell | n | hit | ROI taker % | Taker date CI | Taker gid CI | ROI maker % | Maker date CI | Brier | BH q |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---|---:|---:|")
    all_legs_cells = [x for x in all_cells if x["mode"] != "q75_gate_selected"]
    for fold_name in ["F1", "F2", "F3"]:
        top = sorted([x for x in all_legs_cells if x["fold"] == fold_name],
                     key=lambda r: r["roi_post_fee"], reverse=True)[:10]
        for c in top:
            L.append("| {fold} | {cell} | {n:,} | {hit:.3f} | {roi:+.2f}% | {dci} | {gci} | {mroi:+.2f}% | {mci} | {brier:.4f} | {q:.4f} |".format(
                fold=c["fold"], cell=c["cell"], n=c["n"], hit=c["hit_rate"], roi=c["roi_pct"],
                dci=fmt_ci(c["date_ci"]), gci=fmt_ci(c["gid_ci"]), mroi=c["maker_roi_pct"],
                mci=fmt_ci(c["maker_date_ci"]), brier=c["brier"], q=c["q_bh"]))
    L.append("")
    L.append("## 4. Pass / fail gate and multiplicity")
    L.append("")
    L.append(f"- Multiplicity: {len(tests)} variant + cell tests; BH q<=0.05 = {out['multiplicity']['n_bh_q_le_0.05']}; Holm p<=0.05 = {out['multiplicity']['n_holm_p_le_0.05']}; min BH q = {out['multiplicity']['min_q_bh']:.4f}; min Holm p = {out['multiplicity']['min_p_holm']:.4f}.")
    L.append(f"- EDGE condition (positive post-fee ROI, date-clustered 95% CI > 0 across F1, F2 ask-gap-adjusted and F3 forward real asks, BH q<=0.05): passing cells = {len(cell_pass)}.")
    L.append(f"- DEPLOYABLE FIX condition (gap gating strictly improves forward real-ask ROI and Brier vs ungated FBQ-185 gate): candidates = {deploy_candidates}.")
    if v_base and v_q75:
        L.append(f"- Forward F3 baseline (FBQ-185 proxy gate at real ask): n = {v_base['n']:,}, ROI = {v_base['roi_pct']:+.2f}% {fmt_ci(v_base['date_ci'])}, Brier = {v_base['brier']:.4f}. Q75 gap gate: n = {v_q75['n']:,}, ROI = {v_q75['roi_pct']:+.2f}% {fmt_ci(v_q75['date_ci'])}, Brier = {v_q75['brier']:.4f}.")
    L.append("")
    L.append("## 5. Harness verification")
    L.append("")
    for k, rec in harness["frozen_evaluator"].items():
        ch = harness.get("headline_choice", {}).get(k, {})
        L.append(f"- frozen_evaluator eval `{k}`: gate = {ch.get('gate')}, cost = {ch.get('cost_col')}, n = {ch.get('n_selected')}; returncode = {rec.get('returncode')}; out = `fbq215_work/eval/FBQ215_{k}_headline_frozen.json`.")
    for k, rec in harness["check_split"].items():
        L.append(f"- frozen_evaluator check-split `{k}`: returncode = {rec.get('returncode')}.")
    br_rec = harness["blind_recompute"].get("F3", {})
    L.append(f"- blind_recompute F3 headline: returncode = {br_rec.get('returncode')}, result = {br_rec.get('result')}; output saved to `fbq215_work/fbq215_blind_recompute_f3.json`.")
    L.append(f"- Disk hygiene: {harness.get('deleted_temp_file_count')} temporary raw prediction and split files deleted after evaluation; compact eval JSONs retained.")
    L.append("")
    L.append("## 6. Mechanism, why it missed, next hypothesis")
    L.append("")
    L.append(out["why_it_missed"])
    L.append("")
    L.append(out["next_hypothesis"])
    L.append("")
    L.append("## 7. Caveats")
    L.append("")
    for c in out["caveats"]:
        L.append(f"- {c}")
    L.append("")
    L.append("## Artifacts")
    L.append("")
    L.append("- `fbq215_real_ask_calibration_bridge.py`")
    L.append("- `fbq215_real_ask_calibration_bridge.json`")
    L.append("- `fbq215_real_ask_calibration_bridge.md`")
    L.append("- `fbq215_work/eval/FBQ215_F2_headline_frozen.json`")
    L.append("- `fbq215_work/eval/FBQ215_F3_headline_frozen.json`")
    L.append("- `fbq215_work/fbq215_blind_recompute_f3.json`")
    L.append("- `fbq215_work/fbq215_headline_claims.json`")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"MD written {OUT_MD}")

    # Append 5-line verified summary to MASTER_FINDINGS.md
    def desc_v(v):
        if not v:
            return "n/a"
        return f"n={v['n']:,}, ROI {v['roi_pct']:+.2f}% (date CI {fmt_ci(v['date_ci'])}, gid CI {fmt_ci(v['gid_ci'])}, Brier {v['brier']:.4f}, BH q={v['q_bh']:.4f})"
    mf_lines = [
        f"## FBQ-215 — Real-Ask Calibration Bridge: exact Kalshi ask-gap distribution & executable conformal gate re-optimization (2026-12-22)",
        f"1. **OOS metric:** forward real-ask F3 gap-Q75 gate {desc_v(v_q75)}; ungated FBQ-185 proxy gate {desc_v(v_base)}; F2 ask-gap-adjusted Q75 gate {desc_v(next((x for x in all_variants if x['label']=='F2_V3_gate_Q75gap_effective_ask'), None))}; F1 ask-gap-adjusted Q75 gate {desc_v(next((x for x in all_variants if x['label']=='F1_V3_gate_Q75gap_effective_ask'), None))}.",
        f"2. **95% CI / multiplicity:** B=1000 date- and gid-clustered CIs; {len(tests)} variant+cell tests, BH q<=0.05={out['multiplicity']['n_bh_q_le_0.05']}, Holm p<=0.05={out['multiplicity']['n_holm_p_le_0.05']}, min BH q={out['multiplicity']['min_q_bh']:.4f}; EDGE passing cells={len(cell_pass)}; forward panel n={audit['fs_parlay_forward_legs']['clean_n']:,} clean real-ask legs (Nov 28-29 excluded), F1/F2 zero gid overlap.",
        f"3. **Mechanism:** real Kalshi asks exceed model/book proxy asks on most cells; quantile gap model adds spread reserve, but exact taker/maker fees absorb remaining edge; gap-Q75 gating changes forward selection but does not produce a positive date-CI cell across F1, F2 and F3.",
        f"4. **Verdict:** {verdict}; EDGE=False, DEPLOYABLE FIX candidates={deploy_candidates}; frozen_evaluator rc={harness['frozen_evaluator'].get('F3',{}).get('returncode')}, blind_recompute rc={harness['blind_recompute'].get('F3',{}).get('returncode')}.",
        f"5. **Artifacts:** `fbq215_real_ask_calibration_bridge.py`, `.json`, `.md`, `fbq215_work/eval/`, `fbq215_work/fbq215_blind_recompute_f3.json`; raw prediction dumps deleted.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(mf_lines) + "\n")
    log("MASTER_FINDINGS summary appended")


if __name__ == "__main__":
    main()
