#!/usr/bin/env python3
"""XRES-043: Maker-vs-Taker Fill Attribution on Kalshi sports legs.

Research only.  Read-only parquet / jsonl inputs.  Writes one compact JSON
result under research/freebuff_runs/ (or AGENT37_OUTPUT_DIR on the compute
fleet).  No database writes, no bets, no API calls, no live wiring, no git.

Inputs (read-only derived exports):
  panel_entries.parquet   XRES-037 entry panel (18 ET dates, real Kalshi quotes)
  panel_settled.parquet   XRES-037 settled quote rows (future fill replay)
  shadow_sim.parquet      FBQ-404 60s pre-tip derived fill cache (guardrail 3)
  maker_fill_simulator.py FBQ-400 reusable simulator

Run locally (smoke):
  XRES043_SMOKE=1 python3 xres043_maker_vs_taker_fill_attribution.py
Run on Agent37:
  agent37_runner.py run-batch --script <this> --input <inputs dir> ...
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
EPS = 1e-9
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
SMOKE = os.environ.get("XRES043_SMOKE", "0") == "1"
B_SHADOW = 300 if SMOKE else 1000
LOCAL_ROOT = Path("/workspace/master-betting")


def log(msg):
    print(f"[XRES-043 {time.time() - T0:7.1f}s] {msg}", flush=True)


def find_input(name):
    roots = []
    if os.environ.get("AGENT37_INPUT_DIR"):
        roots.append(Path(os.environ["AGENT37_INPUT_DIR"]))
    roots += [
        LOCAL_ROOT / "research/freebuff_runs/xres043_work/inputs",
        LOCAL_ROOT / "research/freebuff_runs/xres043_work",
        LOCAL_ROOT / "research/freebuff_runs",
        LOCAL_ROOT / "research/freebuff_runs/xres037_work",
        LOCAL_ROOT / "research/freebuff_runs/fbq404_work",
    ]
    for root in roots:
        p = root / name
        if p.exists():
            return p
        if root.exists():
            c = sorted(root.rglob(name))
            if c:
                return c[0]
    raise FileNotFoundError(name)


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
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 6)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def tfloor(x):
    return np.floor(np.asarray(x, dtype=float) * 100.0 + 1e-9) / 100.0


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_mtype(s):
    x = str(s).lower()
    if x.startswith("prop"):
        return "player_prop"
    if x in ("moneyline", "ml", "outcome"):
        return "moneyline"
    if x == "spread":
        return "spread"
    if x == "total":
        return "total"
    return "other"


def cluster_t(x, cluster):
    """Cluster-robust mean, SE, t-stat and 95% CI (normal approx)."""
    x = np.asarray(x, dtype=float)
    cl = np.asarray(cluster)[np.isfinite(x)]
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 2:
        return {"n": int(n), "mean": None, "se": None, "t": None,
                "ci95": [None, None], "n_clusters": 0}
    codes, uniq = pd.factorize(cl, sort=False)
    G = len(uniq)
    mean = float(x.mean())
    if G < 2:
        return {"n": int(n), "mean": mean, "se": None, "t": None,
                "ci95": [None, None], "n_clusters": int(G)}
    sums = np.bincount(codes, weights=x, minlength=G)
    cnts = np.bincount(codes, minlength=G).astype(float)
    var = (G / (G - 1.0)) * float(np.sum((sums - cnts * mean) ** 2)) / (n ** 2)
    se = math.sqrt(max(var, 0.0))
    t = mean / se if se > 0 else (math.inf if mean > 0 else -math.inf if mean < 0 else 0.0)
    return {"n": int(n), "mean": mean, "se": se, "t": float(t),
            "ci95": [mean - 1.96 * se, mean + 1.96 * se], "n_clusters": int(G)}


def median_nan(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    return float(np.median(x)) if len(x) else None


# ---------------------------------------------------------------------------
# Load inputs
# ---------------------------------------------------------------------------
def load_all():
    p_entry = find_input("panel_entries.parquet")
    p_sett = find_input("panel_settled.parquet")
    p_shadow = find_input("shadow_sim.parquet")
    p_mfs = find_input("maker_fill_simulator.py")
    sys.path.insert(0, str(p_mfs.parent))
    import maker_fill_simulator as mfs
    log(f"inputs: {p_entry}, {p_sett}, {p_shadow}, {p_mfs}")
    entries = pd.read_parquet(p_entry)
    settled = pd.read_parquet(p_sett)
    shadow = pd.read_parquet(p_shadow)
    if SMOKE:
        entries = entries.sort_values("slate_et").head(4000).copy()
    entries["ts_entry"] = pd.to_datetime(entries["ts_entry"], utc=True)
    settled["ts"] = pd.to_datetime(settled["ts"], utc=True)
    return entries, settled, shadow, mfs


VALIASES = {
    "bid": lambda bid, ask, micro, fair: bid,
    "bid+1c": lambda bid, ask, micro, fair: bid + 0.01,
    "bid+2c": lambda bid, ask, micro, fair: bid + 0.02,
    "bid+3c": lambda bid, ask, micro, fair: bid + 0.03,
    "bid+5c": lambda bid, ask, micro, fair: bid + 0.05,
    "micro-1c": lambda bid, ask, micro, fair: tfloor(micro - 0.01),
    "micro-2c": lambda bid, ask, micro, fair: tfloor(micro - 0.02),
    "micro-3c": lambda bid, ask, micro, fair: tfloor(micro - 0.03),
    "micro-5c": lambda bid, ask, micro, fair: tfloor(micro - 0.05),
    "fair-1c": lambda bid, ask, micro, fair: tfloor(fair - 0.01),
    "fair-2c": lambda bid, ask, micro, fair: tfloor(fair - 0.02),
    "fair-3c": lambda bid, ask, micro, fair: tfloor(fair - 0.03),
    "fair-5c": lambda bid, ask, micro, fair: tfloor(fair - 0.05),
}
VARIANT_NAMES = list(VALIASES.keys())
CANCEL_MODES = ["none", "cancel_T5m", "cancel_adv_micro1c"]
MAIN_VARIANTS = ["bid", "bid+1c", "bid+2c", "bid+3c", "bid+5c",
                 "micro-1c", "micro-2c", "fair-3c"]


def build_limits(bid, ask, micro, fair):
    out = {}
    for name, fn in VALIASES.items():
        raw = np.asarray(fn(bid, ask, micro, fair), dtype=float)
        L = tfloor(raw)
        L = np.minimum(L, ask - 0.01)
        L = np.where(L < 0.01 - EPS, np.nan, L)
        out[name] = L
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    entries, settled, shadow, mfs = load_all()
    log(f"entries={len(entries):,} settled={len(settled):,} shadow={len(shadow):,}")

    # Model-positive universe: served calibrated model_p > real Kalshi ask.
    entries["model_pos"] = entries["model_p"].notna() & (entries["model_p"] > entries["ask"] + 1e-12)
    entries["model_pos_postfee"] = (
        entries["model_p"].notna()
        & (entries["model_p"] > entries["ask"] + fee_ceil(entries["ask"], TAKER_RATE) + 1e-12)
    )
    coverage = {
        "quote_time_log_panel_dates": int(entries["slate_et"].nunique()),
        "quote_time_log_panel_date_min": str(entries["slate_et"].min()),
        "quote_time_log_panel_date_max": str(entries["slate_et"].max()),
        "quote_time_log_panel_entries_all": int(len(entries)),
        "quote_time_log_panel_settled_tickersides": int(
            settled.assign(k=settled["ticker"].astype(str) + "|" + settled["side"].astype(str))
            ["k"].nunique()),
        "quote_time_log_panel_tickers": int(settled["ticker"].nunique()),
        "settled_panel_rows": int(len(settled)),
        "sports_present": sorted(entries["sport"].dropna().unique().tolist()),
        "sports_settled": sorted(settled["sport"].dropna().unique().tolist()),
        "market_types": sorted(entries["market_type"].dropna().unique().tolist()),
        "model_p_coverage": float(entries["model_p"].notna().mean()),
        "model_positive_leg_entries": int(entries["model_pos"].sum()),
        "model_positive_unique_tickers": int(entries.loc[entries["model_pos"], "ticker"].nunique()),
        "model_positive_dates": int(entries.loc[entries["model_pos"], "slate_et"].nunique()),
        "model_positive_postfee_entries": int(entries["model_pos_postfee"].sum()),
        "f3_coverage_gate": bool(
            entries["slate_et"].nunique() >= 15
            and settled.assign(k=settled["ticker"].astype(str) + "|" + settled["side"].astype(str))
            ["k"].nunique() >= 23000
        ),
        "translated_main_fair_used": 0,
        "et_slate_date_join": "America/New_York from game_start_utc; no UTC[:10] slicing",
        "cadence_minutes_median": None,
    }
    # cadence on settled per ticker-side
    s = settled.sort_values(["ticker", "side", "ts"])
    g = s.groupby(["ticker", "side"], sort=False)["ts"]
    gaps = g.diff().dt.total_seconds().div(60.0).dropna()
    coverage["cadence_minutes_median"] = float(gaps.median())
    coverage["cadence_minutes_p10"] = float(gaps.quantile(0.10))
    coverage["cadence_minutes_p90"] = float(gaps.quantile(0.90))
    coverage["cadence_gap_le_5m_frac"] = float((gaps <= 5.0).mean())

    ent = entries[entries["model_pos"]].copy().reset_index(drop=True)
    log(f"model-positive entries={len(ent):,} dates={ent['slate_et'].nunique()}")

    # ------------------------------------------------------------------
    # Build settled arrays and join entry positions
    # ------------------------------------------------------------------
    settled = settled.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    key_s = (settled["ticker"].astype(str) + "|" + settled["side"].astype(str))
    codes, uniques = pd.factorize(key_s, sort=False)
    counts = np.bincount(codes, minlength=len(uniques)).astype(np.int64)
    ends = np.cumsum(counts)
    starts = ends - counts
    bid_s = settled["bid"].to_numpy(float)
    ask_s = settled["ask"].to_numpy(float)
    mid_s = settled["mid"].to_numpy(float)
    bs_s = pd.to_numeric(settled["bid_size"], errors="coerce").fillna(0).to_numpy(float)
    as_s = pd.to_numeric(settled["ask_size"], errors="coerce").fillna(0).to_numpy(float)
    ssum = bs_s + as_s
    micro_s = np.where(ssum > 0, (bid_s * as_s + ask_s * bs_s) / np.where(ssum > 0, ssum, 1.0),
                       (bid_s + ask_s) / 2.0)
    mtt_s = settled["minutes_to_tip"].to_numpy(float)
    ts_s = settled["ts"].astype("int64").to_numpy()
    # previous mid per ticker-side
    prev_mid_s = np.full(len(settled), np.nan, dtype=float)
    prev_mid_s[1:] = mid_s[:-1]
    prev_mid_s[starts] = np.nan

    # vectorized exact join entries -> settled row index
    pos_df = pd.DataFrame({
        "ticker": settled["ticker"].to_numpy(),
        "side": settled["side"].to_numpy(),
        "ts": settled["ts"].to_numpy(),
        "_pos": np.arange(len(settled), dtype=np.int64),
        "_prev_mid": prev_mid_s,
    })
    ent["_key"] = ent["ticker"].astype(str) + "|" + ent["side"].astype(str)
    ent = ent.merge(pos_df, left_on=["ticker", "side", "ts_entry"],
                    right_on=["ticker", "side", "ts"], how="left", suffixes=("", "_s"))
    matched = int(ent["_pos"].notna().sum())
    coverage["entry_position_exact_join"] = matched
    coverage["entry_position_exact_join_frac"] = float(matched / max(len(ent), 1))
    if matched != len(ent):
        log(f"WARNING exact join matched {matched}/{len(ent)}")
    ent = ent[ent["_pos"].notna()].reset_index(drop=True)
    ent["_pos"] = ent["_pos"].astype(np.int64)
    ent["_gcode"] = codes[ent["_pos"].to_numpy()]
    n = len(ent)
    log(f"joined entries n={n:,}")

    bid = ent["bid"].to_numpy(float)
    ask = ent["ask"].to_numpy(float)
    model_p = ent["model_p"].to_numpy(float)
    hit = ent["hit"].to_numpy(float)
    mid_entry = ent["mid"].to_numpy(float)
    bid_sz = pd.to_numeric(ent["bid_size"], errors="coerce").fillna(0).to_numpy(float)
    ask_sz = pd.to_numeric(ent["ask_size"], errors="coerce").fillna(0).to_numpy(float)
    szsum = bid_sz + ask_sz
    micro_entry = np.where(szsum > 0,
                           (bid * ask_sz + ask * bid_sz) / np.where(szsum > 0, szsum, 1.0),
                           (bid + ask) / 2.0)
    gid = ent["gid"].astype(str).to_numpy()
    slate = ent["slate_et"].astype(str).to_numpy()
    sport = ent["sport"].astype(str).to_numpy()
    mtype = np.array([norm_mtype(x) for x in ent["market_type"]])
    side = ent["side"].astype(str).to_numpy()
    horizon = ent["horizon_min"].to_numpy()
    mtt_entry = ent["minutes_to_tip"].to_numpy(float)
    pos_arr = ent["_pos"].to_numpy(np.int64)
    gcode_arr = ent["_gcode"].to_numpy(np.int64)
    prev_mid = ent["_prev_mid"].to_numpy(float)
    mid_close = ent["mid_close"].to_numpy(float)
    mid_5m = ent["mid_5m"].to_numpy(float)
    mid_30m = ent["mid_30m"].to_numpy(float)
    mid_60m = ent["mid_60m"].to_numpy(float)
    # lead-lag proxy: Kalshi own-tape prior snapshot move
    prior_move = mid_entry - prev_mid
    leadlag_proxy = np.where(
        ~np.isfinite(prev_mid), "unknown",
        np.where(prior_move >= 0.01 - 1e-9, "kalshi_prev_up_ge1c", "flat_or_down"),
    )

    # ------------------------------------------------------------------
    # Variant limits + fill replay (strict min ask <= L, three cancel rules)
    # ------------------------------------------------------------------
    limits = build_limits(bid, ask, micro_entry, model_p)
    V = len(VARIANT_NAMES)
    L_arr = np.column_stack([limits[name] for name in VARIANT_NAMES]).astype(float)
    fill_arr = {m: np.zeros((n, V), dtype=bool) for m in CANCEL_MODES}
    fillj_arr = {m: np.full((n, V), -1, dtype=np.int32) for m in CANCEL_MODES}
    ttf_arr = {m: np.full((n, V), np.nan, dtype=np.float32) for m in CANCEL_MODES}
    mark_next_arr = {m: np.full((n, V), np.nan, dtype=np.float32) for m in CANCEL_MODES}

    log("replaying passive fill paths over settled quotes ...")
    for r in range(n):
        i = int(pos_arr[r])
        e = int(ends[int(gcode_arr[r])])
        if i + 1 >= e:
            continue
        idx = np.arange(i + 1, e)
        a = ask_s[idx]
        mttf = mtt_s[idx]
        mic = micro_s[idx]
        me = micro_entry[r]
        for v in range(V):
            Lv = L_arr[r, v]
            if not np.isfinite(Lv):
                continue
            hitmask = a <= Lv + EPS
            if not hitmask.any():
                continue
            jfirst = int(np.argmax(hitmask))
            # none
            j_abs = i + 1 + jfirst
            fill_arr["none"][r, v] = True
            fillj_arr["none"][r, v] = j_abs
            ttf_arr["none"][r, v] = mtt_s[i] - mtt_s[j_abs]
            if jfirst + 1 < len(idx):
                mark_next_arr["none"][r, v] = (mid_s[j_abs + 1] - Lv) * 100.0
            # cancel at T-5m
            mT = hitmask & (mttf > 5.0)
            if mT.any():
                jt = int(np.argmax(mT))
                jt_abs = i + 1 + jt
                fill_arr["cancel_T5m"][r, v] = True
                fillj_arr["cancel_T5m"][r, v] = jt_abs
                ttf_arr["cancel_T5m"][r, v] = mtt_s[i] - mtt_s[jt_abs]
                if jt + 1 < len(idx):
                    mark_next_arr["cancel_T5m"][r, v] = (mid_s[jt_abs + 1] - Lv) * 100.0
            # cancel on adverse microprice move >= 1c
            adv = mic <= me - 0.01 - EPS
            ok_adv = True
            if adv.any():
                jadv = int(np.argmax(adv))
                ok_adv = jfirst <= jadv  # fill before (or at) adverse snapshot
            if ok_adv:
                fill_arr["cancel_adv_micro1c"][r, v] = True
                fillj_arr["cancel_adv_micro1c"][r, v] = j_abs
                ttf_arr["cancel_adv_micro1c"][r, v] = ttf_arr["none"][r, v]
                mark_next_arr["cancel_adv_micro1c"][r, v] = mark_next_arr["none"][r, v]
    log("fill replay done")

    # Taker baseline markout arrays
    next_idx = pos_arr + 1
    next_valid = next_idx < ends[gcode_arr]
    taker_next_mid = np.where(next_valid, mid_s[np.clip(next_idx, 0, len(mid_s) - 1)], np.nan)
    fee_taker_ask = fee_ceil(ask, TAKER_RATE)
    taker_pnl_c = (hit - ask - fee_taker_ask) * 100.0
    taker_mark_next = (taker_next_mid - ask) * 100.0
    taker_clv = (mid_close - ask) * 100.0
    taker_mark_5m = (mid_5m - ask) * 100.0
    taker_mark_30m = (mid_30m - ask) * 100.0
    taker_mark_60m = (mid_60m - ask) * 100.0
    model_ev_posted = (model_p - ask - fee_taker_ask) * 100.0

    # ------------------------------------------------------------------
    # Evaluation helpers
    # ------------------------------------------------------------------
    all_dates = sorted(pd.unique(slate))
    mid_date = len(all_dates) // 2  # 9 IS dates, 9 OOS dates
    is_dates = set(all_dates[:mid_date])
    oos_dates = set(all_dates[mid_date:])
    is_mask = np.array([d in is_dates for d in slate])
    oos_mask = ~is_mask
    # game overlap
    g_is = set(gid[is_mask])
    g_oos = set(gid[oos_mask])
    splits = {
        "is_dates": sorted(is_dates),
        "oos_dates": sorted(oos_dates),
        "n_is_dates": len(is_dates),
        "n_oos_dates": len(oos_dates),
        "game_overlap": len(g_is & g_oos),
        "is_entries": int(is_mask.sum()),
        "oos_entries": int(oos_mask.sum()),
    }

    def eval_taker(mask):
        m = mask & np.isfinite(ask) & np.isfinite(hit)
        nn = int(m.sum())
        if nn == 0:
            return None
        y = hit[m]
        pnl = taker_pnl_c[m]
        cost = (ask + fee_taker_ask)[m]
        roi = float(np.sum(y - cost) / np.sum(cost)) if np.sum(cost) > 0 else None
        tg = cluster_t(pnl, gid[m])
        td = cluster_t(pnl, slate[m])
        out = {
            "variant": "taker_ask",
            "cancel_mode": "none",
            "n_entries": nn,
            "n_posted": nn,
            "n_fill": nn,
            "fill_rate": 1.0,
            "y_all": float(y.mean()),
            "y_fill": float(y.mean()),
            "y_unfilled": None,
            "adverse_vs_all": 0.0,
            "adverse_vs_unfilled": None,
            "p_bad_all": float((y == 0).mean()),
            "p_bad_fill": float((y == 0).mean()),
            "bad_fills": int((y == 0).sum()),
            "mean_price_paid": float(ask[m].mean()),
            "mean_fee_taker": float(fee_taker_ask[m].mean()),
            "mean_fee_maker": None,
            "fee_savings_per_fill_cents": 0.0,
            "net_edge_fill_cents": float(pnl.mean()),
            "net_roi_fill": roi,
            "as_haircut_cents": 0.0,
            "net_edge_fill_as_haircut_cents": float(pnl.mean()),
            "net_roi_fill_as_haircut": roi,
            "net_edge_uncond_posted_cents": float(pnl.mean()),
            "t_fill_edge_gid": tg["t"],
            "t_fill_edge_date": td["t"],
            "ci95_fill_edge_gid": tg["ci95"],
            "t_uncond_gid": tg["t"],
            "t_uncond_date": td["t"],
            "ci95_uncond_gid": tg["ci95"],
            "model_net_edge_fill_cents": float(model_ev_posted[m].mean()),
            "model_net_edge_posted_cents": float(model_ev_posted[m].mean()),
            "markout_30s_cents": None,
            "markout_120s_cents": None,
            "clv_sharp_close_cents": None,
            "missed_edge_model_ev_cents_per_posted": 0.0,
            "missed_edge_realized_cents_per_posted": 0.0,
            "missed_edge_model_ev_cents_per_unfilled": None,
            "missed_edge_realized_cents_per_unfilled": None,
            "markout_next_snapshot_cents": float(np.nanmean(taker_mark_next[m])),
            "markout_5m_entry_cents": float(np.nanmean(taker_mark_5m[m])),
            "markout_30m_entry_cents": float(np.nanmean(taker_mark_30m[m])),
            "markout_60m_entry_cents": float(np.nanmean(taker_mark_60m[m])),
            "clv_close_cents": float(np.nanmean(taker_clv[m])),
            "time_to_fill_median_min": 0.0,
            "time_to_fill_mean_min": 0.0,
            "n_games": int(len(set(gid[m]))),
            "n_dates": int(len(set(slate[m]))),
            "n_time_to_fill": nn,
        }
        return out

    def eval_maker(mask, v, mode):
        valid = mask & np.isfinite(L_arr[:, v])
        npst = int(valid.sum())
        if npst == 0:
            return None
        filled = valid & fill_arr[mode][:, v]
        nf = int(filled.sum())
        Lv = L_arr[:, v]
        fee_m = fee_ceil(Lv, MAKER_RATE)
        fee_t_fill = fee_ceil(Lv, TAKER_RATE)
        cost_f = (Lv + fee_m)
        pnl_f = (hit - Lv - fee_m) * 100.0
        x_fill = pnl_f[filled]
        x_post = np.where(filled, pnl_f, 0.0)[valid]
        y_all = float(hit[valid].mean())
        y_fill = float(hit[filled].mean()) if nf > 0 else None
        unfilled = valid & ~filled
        y_unf = float(hit[unfilled].mean()) if unfilled.sum() > 0 else None
        tg = cluster_t(x_fill, gid[filled])
        td = cluster_t(x_fill, slate[filled])
        tg_u = cluster_t(x_post, gid[valid])
        td_u = cluster_t(x_post, slate[valid])
        roi_fill = None
        if nf > 0 and np.sum(cost_f[filled]) > 0:
            roi_fill = float(np.sum(hit[filled] - cost_f[filled]) / np.sum(cost_f[filled]))
        # missed-edge on unfilled posted orders
        mu = unfilled.sum()
        if mu > 0:
            missed_ev = model_ev_posted[unfilled]
            missed_real = taker_pnl_c[unfilled]
            missed_ev_mean = float(missed_ev.mean())
            missed_real_mean = float(missed_real.mean())
            missed_ev_per_posted = float(missed_ev.sum() / npst)
            missed_real_per_posted = float(missed_real.sum() / npst)
        else:
            missed_ev_mean = missed_real_mean = None
            missed_ev_per_posted = missed_real_per_posted = 0.0
        # markouts
        mn = mark_next_arr[mode][:, v]
        if nf > 0:
            mark_next = float(np.nanmean(mn[filled])) if np.isfinite(mn[filled]).any() else None
            clv = float(np.nanmean((mid_close[filled] - Lv[filled])) * 100.0)
            mk30 = float(np.nanmean((mid_30m[filled] - Lv[filled])) * 100.0) if np.isfinite(mid_30m[filled]).any() else None
            mk60 = float(np.nanmean((mid_60m[filled] - Lv[filled])) * 100.0) if np.isfinite(mid_60m[filled]).any() else None
            fee_sav = float(np.mean((fee_taker_ask[filled] - fee_m[filled])) * 100.0)
            ttf = ttf_arr[mode][:, v]
            ttf_med = median_nan(ttf[filled])
            ttf_mean = float(np.nanmean(ttf[filled])) if np.isfinite(ttf[filled]).any() else None
        else:
            mark_next = clv = mk30 = mk60 = fee_sav = ttf_med = ttf_mean = None
        # CoS-064 guardrail: price in fill-conditional adverse selection.
        # Shadow bid (low fill) uses the conservative 2.19pp haircut; bid+1c
        # uses 0.81pp; intermediate fill rates interpolate and clamp.
        fill_rate_v = float(nf / npst) if npst else 0.0
        if fill_rate_v <= 0.126139:
            as_hc = 2.19
        elif fill_rate_v >= 0.251076:
            as_hc = 0.81
        else:
            as_hc = 2.19 - (fill_rate_v - 0.126139) / (0.251076 - 0.126139) * (2.19 - 0.81)
        as_hc = float(min(2.19, max(0.81, as_hc)))
        if nf > 0 and np.sum(cost_f[filled]) > 0:
            roi_as = float((np.sum(hit[filled] - cost_f[filled]) - (as_hc / 100.0) * nf)
                           / np.sum(cost_f[filled]))
        else:
            roi_as = None
        out = {
            "variant": VARIANT_NAMES[v],
            "cancel_mode": mode,
            "n_entries": int(mask.sum()),
            "n_posted": npst,
            "n_fill": nf,
            "fill_rate": float(nf / npst) if npst else None,
            "y_all": y_all,
            "y_fill": y_fill,
            "y_unfilled": y_unf,
            "adverse_vs_all": (float(y_fill - y_all) if y_fill is not None else None),
            "adverse_vs_unfilled": (float(y_fill - y_unf) if y_fill is not None and y_unf is not None else None),
            "p_bad_all": float(1.0 - y_all),
            "p_bad_fill": (float(1.0 - y_fill) if y_fill is not None else None),
            "bad_fills": int((hit[filled] == 0).sum()) if nf else 0,
            "mean_price_paid": (float(Lv[filled].mean()) if nf else None),
            "mean_fee_taker": (float(fee_t_fill[filled].mean()) if nf else None),
            "mean_fee_maker": (float(fee_m[filled].mean()) if nf else None),
            "fee_savings_per_fill_cents": fee_sav,
            "model_net_edge_fill_cents": (float((model_p - Lv - fee_m)[filled].mean() * 100.0) if nf else None),
            "net_edge_fill_cents": (float(x_fill.mean()) if nf else None),
            "net_roi_fill": roi_fill,
            "as_haircut_cents": as_hc,
            "net_edge_fill_as_haircut_cents": (float(x_fill.mean() - as_hc) if nf else None),
            "net_roi_fill_as_haircut": roi_as,
            "net_edge_uncond_posted_cents": float(x_post.mean()) if npst else None,
            "t_fill_edge_gid": tg["t"] if nf else None,
            "t_fill_edge_date": td["t"] if nf else None,
            "ci95_fill_edge_gid": tg["ci95"] if nf else [None, None],
            "t_uncond_gid": tg_u["t"] if npst else None,
            "t_uncond_date": td_u["t"] if npst else None,
            "ci95_uncond_gid": tg_u["ci95"] if npst else [None, None],
            "model_net_edge_posted_cents": float((model_p - ask - fee_taker_ask)[valid].mean() * 100.0),
            "missed_edge_model_ev_cents_per_posted": missed_ev_per_posted,
            "missed_edge_realized_cents_per_posted": missed_real_per_posted,
            "missed_edge_model_ev_cents_per_unfilled": missed_ev_mean,
            "missed_edge_realized_cents_per_unfilled": missed_real_mean,
            "markout_30s_cents": None,
            "markout_120s_cents": None,
            "markout_next_snapshot_cents": mark_next,
            "markout_5m_entry_cents": None,
            "markout_30m_entry_cents": mk30,
            "markout_60m_entry_cents": mk60,
            "clv_close_cents": clv,
            "clv_sharp_close_cents": None,
            "time_to_fill_median_min": ttf_med,
            "time_to_fill_mean_min": ttf_mean,
            "n_games": int(len(set(gid[valid]))),
            "n_dates": int(len(set(slate[valid]))),
            "n_time_to_fill": nf,
        }
        return out

    # masks / segmentation
    all_mask = np.ones(n, dtype=bool)
    price_bucket = np.where(ask < 0.60, "<60c", np.where(ask < 0.85, "60-85c", ">85c"))
    segs = {}
    def add_seg(group, value, mask):
        segs[(group, str(value))] = mask
    add_seg("overall", "all", all_mask)
    for sname in sorted(pd.unique(sport)):
        add_seg("sport", sname, sport == sname)
    for mt in sorted(pd.unique(mtype)):
        add_seg("market_type", mt, mtype == mt)
    for pb in ["<60c", "60-85c", ">85c"]:
        add_seg("price_bucket", pb, price_bucket == pb)
    for ll in ["kalshi_prev_up_ge1c", "flat_or_down", "unknown"]:
        add_seg("leadlag_proxy", ll, leadlag_proxy == ll)
    for sd in ["yes", "no"]:
        add_seg("side", sd, side == sd)
    for h in sorted(pd.unique(horizon)):
        add_seg("horizon_min", h, horizon == h)

    # ------------------------------------------------------------------
    # 1) Headline variant grid (overall) + taker baseline
    # ------------------------------------------------------------------
    log("computing headline grid ...")
    taker_overall = eval_taker(all_mask)
    headline_grid = []
    for mode in CANCEL_MODES:
        for v, name in enumerate(VARIANT_NAMES):
            r = eval_maker(all_mask, v, mode)
            if r is not None:
                headline_grid.append(r)
    # Taker baseline by split
    taker_by_split = {"is": eval_taker(is_mask), "oos": eval_taker(oos_mask)}

    # Segment table for main variants (all cancel modes) and selected
    log("computing segment grid ...")
    segment_rows = []
    for (gname, gval), mask in segs.items():
        t = eval_taker(mask)
        if t is None or t["n_entries"] == 0:
            continue
        for mode in CANCEL_MODES:
            for name in MAIN_VARIANTS:
                v = VARIANT_NAMES.index(name)
                r = eval_maker(mask, v, mode)
                if r is None:
                    continue
                r2 = dict(r)
                r2["segment_group"] = gname
                r2["segment_value"] = gval
                r2["taker_net_edge_fill_cents"] = t["net_edge_fill_cents"]
                r2["taker_net_roi_fill"] = t["net_roi_fill"]
                r2["taker_y"] = t["y_all"]
                segment_rows.append(r2)

    # Full grid per split for optimal-offset selection
    log("computing split grid for optimal-offset walk-forward ...")
    split_cells = {}
    for split_name, smask in [("is", is_mask), ("oos", oos_mask)]:
        split_cells[split_name] = {}
        for (gname, gval), mask in segs.items():
            m = mask & smask
            taker = eval_taker(m)
            cells = []
            for mode in CANCEL_MODES:
                for v, name in enumerate(VARIANT_NAMES):
                    r = eval_maker(m, v, mode)
                    if r is None:
                        continue
                    r["ok_fill"] = bool(r["n_fill"] and r["n_fill"] >= 30 and (r["fill_rate"] or 0) >= 0.10)
                    cells.append(r)
            split_cells[split_name][(gname, gval)] = {"taker": taker, "cells": cells}

    optimal = []
    for (gname, gval) in sorted(segs.keys()):
        isc = split_cells["is"].get((gname, gval), {})
        oosc = split_cells["oos"].get((gname, gval), {})
        t_is = isc.get("taker")
        t_oos = oosc.get("taker")
        eligible = [c for c in isc.get("cells", []) if c.get("ok_fill")]
        chosen = None
        if eligible and t_is is not None:
            # select by IS unconditional net edge per posted order, then fill-cond ROI
            chosen = max(eligible, key=lambda c: (
                c["net_edge_uncond_posted_cents"] if c["net_edge_uncond_posted_cents"] is not None else -1e9,
                c["net_roi_fill"] if c["net_roi_fill"] is not None else -1e9,
            ))
        rec = {
            "segment_group": gname,
            "segment_value": gval,
            "is_n_entries": int((segs[(gname, gval)] & is_mask).sum()),
            "oos_n_entries": int((segs[(gname, gval)] & oos_mask).sum()),
            "taker_is": t_is,
            "taker_oos": t_oos,
        }
        if chosen is None:
            rec.update({
                "chosen_variant": None,
                "chosen_cancel_mode": None,
                "is_selected": None,
                "oos_selected": None,
                "passes_t3_gate": False,
                "recommendation": "taker_only_insufficient_maker_fills",
            })
        else:
            match = None
            for c in oosc.get("cells", []):
                if c["variant"] == chosen["variant"] and c["cancel_mode"] == chosen["cancel_mode"]:
                    match = c
                    break
            passes = bool(
                match is not None
                and match["n_fill"] is not None and match["n_fill"] >= 20
                and match["net_edge_fill_cents"] is not None and match["net_edge_fill_cents"] > 0
                and match["net_roi_fill"] is not None and match["net_roi_fill"] > 0
                and match["t_fill_edge_gid"] is not None and match["t_fill_edge_gid"] >= 3.0
                and match["net_edge_uncond_posted_cents"] is not None
                and match["net_edge_uncond_posted_cents"] > 0
            )
            improves = False
            if match is not None and t_oos is not None:
                if (match["net_edge_uncond_posted_cents"] is not None
                        and t_oos["net_edge_uncond_posted_cents"] is not None
                        and match["net_edge_uncond_posted_cents"] > t_oos["net_edge_uncond_posted_cents"]):
                    improves = True
            adverse_dom = bool(
                match is not None
                and ((match["adverse_vs_all"] is not None and match["adverse_vs_all"] < 0)
                     and (match["net_edge_fill_cents"] is not None and match["net_edge_fill_cents"] < 0))
            )
            if passes:
                recommendation = "rest_candidate_EDGE"
            elif match is None or match["n_fill"] is None or match["n_fill"] < 20:
                recommendation = "taker_only_insufficient_oos_fills"
            elif improves and not adverse_dom:
                recommendation = "rest_improves_vs_taker_no_EDGE_t3_not_met"
            else:
                recommendation = "taker_only_adverse_selection_or_no_improvement"
            rec.update({
                "chosen_variant": chosen["variant"],
                "chosen_cancel_mode": chosen["cancel_mode"],
                "is_selected": chosen,
                "oos_selected": match,
                "improves_vs_taker_oos": improves,
                "adverse_selection_dominates": adverse_dom,
                "passes_t3_gate": passes,
                "recommendation": recommendation,
            })
        optimal.append(rec)

    # regime availability: late pregame and live
    regimes = {
        "pregame_gt30m": {
            "source": "quote_time_log panel entries (minutes_to_tip > 30; all entries)",
            "n_entries": int(n),
            "n_dates": int(ent["slate_et"].nunique()),
            "estimable": True,
            "hours": "horizons 30/60/90/180 min strata; entries 32.8-266.8 min pre-tip",
        },
        "late_pregame_0_30m": {
            "source": "fbq404_work/shadow_sim.parquet (60s pre-tip cache, median entry T-21.4m)",
            "n_entries": int(len(shadow)),
            "n_dates": int(shadow["slate_date"].nunique()),
            "estimable": True,
            "note": "10 ET dates < 15-date formal gate; diagnostic only",
        },
        "live": {
            "source": "quote_time_log (all pregame=True; live rows=0)",
            "estimable": False,
            "note": "no live quote/model_p archive in Dec-2026 allowed inputs; not estimable",
        },
    }

    # ------------------------------------------------------------------
    # 2) Mandatory guardrail 3: maker_fill_simulator on shadow_sim
    # ------------------------------------------------------------------
    log("guardrail 3: maker_fill_simulator on shadow_sim.parquet ...")
    sh = mfs.standardize_shadow_cache(str(find_input("shadow_sim.parquet")))
    # recompute ET slate_date from tip_ts as in XRES-040? shadow has slate_date; keep existing but note.
    guardrail_shadow = {}
    for variant, col, fcol in [("bid", "L_bid", "fill_bid"),
                               ("bid1c_passive", "L_1c", "fill_1c"),
                               ("mid", "L_mid", "fill_mid")]:
        st = mfs.cell_stats(sh, col, fcol, B=B_SHADOW, seed=4300 + len(guardrail_shadow),
                            include_date=True)
        if st is not None:
            guardrail_shadow[variant] = st
    # Direct E[y | ask_crosses_bid_pretip]
    e_y_cross = {}
    for flag in [0, 1]:
        sub = sh[sh["ask_crosses_bid_pretip"] == flag]
        e_y_cross[str(flag)] = {
            "n": int(len(sub)),
            "E_y": float(sub["hit"].mean()) if len(sub) else None,
        }
    guardrail_shadow["E_y_given_ask_crosses_bid_pretip"] = e_y_cross
    guardrail_shadow["adverse_vs_all_bid_pp"] = (
        (e_y_cross["1"]["E_y"] - float(sh["hit"].mean())) if e_y_cross["1"]["E_y"] is not None else None
    )
    # model-positive shadow subset + offset grid
    sh_pos = sh[sh["model_p"].notna() & (sh["model_p"] > sh["ask"] + 1e-12)].copy()
    guardrail_shadow["model_positive_shadow"] = {
        "n": int(len(sh_pos)),
        "n_dates": int(sh_pos["slate_date"].nunique()),
        "bid": mfs.cell_stats(sh_pos, "L_bid", "fill_bid", B=B_SHADOW, seed=4330, include_date=True),
        "bid1c_passive": mfs.cell_stats(sh_pos, "L_1c", "fill_1c", B=B_SHADOW, seed=4331, include_date=True),
    }
    # shadow offset grid 1,2,3,5 cents above bid (passive cap)
    shadow_offsets = []
    sh_bid = pd.to_numeric(sh["bid"], errors="coerce").to_numpy(float)
    sh_ask = pd.to_numeric(sh["ask"], errors="coerce").to_numpy(float)
    sh_min = pd.to_numeric(sh["min_side_ask_pretip"], errors="coerce").to_numpy(float)
    for k in [0, 1, 2, 3, 5]:
        Lk = np.minimum(sh_bid + k * 0.01, sh_ask - 0.01)
        Lk = tfloor(Lk)
        col = f"_L_off{k}"
        fcol = f"_F_off{k}"
        sh[col] = Lk
        sh[fcol] = sh_min <= Lk + EPS
        st = mfs.cell_stats(sh, col, fcol, B=max(200, B_SHADOW // 2), seed=4400 + k, include_date=True)
        if st is not None:
            shadow_offsets.append({"offset_c": k, "stats": st})
    guardrail_shadow["offset_grid_bid_plus_k"] = shadow_offsets
    # Check model-positive shadow offsets
    shadow_offsets_pos = []
    if len(sh_pos) > 0:
        sh_pos = sh_pos.copy()
        sb = pd.to_numeric(sh_pos["bid"], errors="coerce").to_numpy(float)
        sa = pd.to_numeric(sh_pos["ask"], errors="coerce").to_numpy(float)
        sm = pd.to_numeric(sh_pos["min_side_ask_pretip"], errors="coerce").to_numpy(float)
        for k in [0, 1, 2, 3, 5]:
            Lk = tfloor(np.minimum(sb + k * 0.01, sa - 0.01))
            sh_pos[f"_L_off{k}"] = Lk
            sh_pos[f"_F_off{k}"] = sm <= Lk + EPS
            st = mfs.cell_stats(sh_pos, f"_L_off{k}", f"_F_off{k}",
                                B=max(200, B_SHADOW // 2), seed=4500 + k, include_date=True)
            if st is not None:
                shadow_offsets_pos.append({"offset_c": k, "stats": st})
    guardrail_shadow["model_positive_offset_grid_bid_plus_k"] = shadow_offsets_pos

    # quote-panel consistency check via maker_fill_simulator (bid / bid_1c)
    log("quote-panel maker_fill_simulator consistency check ...")
    chk = pd.DataFrame({
        "ticker": ent["ticker"], "side": ent["side"], "gid": gid,
        "slate_date": slate, "hit": hit, "model_p": model_p, "ask": ask,
        "L_bid": limits["bid"],
        "L_1c": np.minimum(bid + 0.01, ask - 0.01),
        "fill_bid": (np.asarray(ent["fut_min_ask"], dtype=float) <= bid + EPS),
        "fill_1c": (np.asarray(ent["fut_min_ask"], dtype=float)
                    <= np.minimum(bid + 0.01, ask - 0.01) + EPS),
    })
    quote_mfs_check = {
        "bid": mfs.cell_stats(chk, "L_bid", "fill_bid", B=300 if SMOKE else 600, seed=4600, include_date=True),
        "bid1c_passive": mfs.cell_stats(chk, "L_1c", "fill_1c", B=300 if SMOKE else 600, seed=4601, include_date=True),
    }

    # ------------------------------------------------------------------
    # 3) Fee economics and annualization
    # ------------------------------------------------------------------
    # Current recorded execution volume from real_kalshi_combos.jsonl
    # (stake sum / observed date span), kept transparent; per-$1M also shown.
    vol_base = {
        "source": "data/real_kalshi_combos.jsonl stake sum",
        "stake_usd": 3139.2691,
        "date_min": "2026-09-24",
        "date_max": "2026-12-27",
        "span_days": 94,
        "annualized_stake_usd": 3139.2691 * 365.0 / 94.0,
        "note": "small real executed ticket stake; scales linearly with actual live notional",
    }
    # Fee per $1 contract notional = fee/L; savings = (fee_taker(ask)-fee_maker(L))/L.
    fee_econ = []
    for name in ["bid", "bid+1c", "bid+2c", "bid+3c", "bid+5c", "micro-1c", "micro-2c", "fair-3c"]:
        v = VARIANT_NAMES.index(name)
        Lv = L_arr[:, v]
        valid = np.isfinite(Lv)
        filled = valid & fill_arr["none"][:, v]
        if filled.sum() == 0:
            continue
        fee_t = fee_ceil(ask[filled], TAKER_RATE)
        fee_m = fee_ceil(Lv[filled], MAKER_RATE)
        savings_contract = float(np.mean(fee_t - fee_m))
        savings_pct_notional = float(np.mean((fee_t - fee_m) / Lv[filled]))
        fee_exact = MAKER_RATE * Lv[filled] * (1.0 - Lv[filled])
        savings_zero_maker = float(np.mean(fee_t))
        savings_exact_maker = float(np.mean(fee_t - fee_exact))
        rec = {
            "variant": name,
            "n_fill": int(filled.sum()),
            "mean_L": float(Lv[filled].mean()),
            "mean_taker_fee_cents": float(fee_t.mean() * 100),
            "mean_maker_fee_cents": float(fee_m.mean() * 100),
            "fee_savings_per_contract_cents": savings_contract * 100,
            "fee_savings_pct_of_notional": savings_pct_notional,
            "annual_fee_savings_at_current_volume_usd": savings_pct_notional * vol_base["annualized_stake_usd"],
            "annual_fee_savings_per_1m_notional_usd": savings_pct_notional * 1_000_000.0,
            "maker_fee_zero_stress": {
                "fee_savings_per_contract_cents": savings_zero_maker * 100,
                "fee_savings_pct_of_notional": float(np.mean(fee_t / Lv[filled])),
                "annual_fee_savings_at_current_volume_usd": float(np.mean(fee_t / Lv[filled])) * vol_base["annualized_stake_usd"],
                "annual_fee_savings_per_1m_notional_usd": float(np.mean(fee_t / Lv[filled])) * 1_000_000.0,
            },
            "maker_fee_exact_no_ceil_stress": {
                "fee_savings_per_contract_cents": savings_exact_maker * 100,
                "fee_savings_pct_of_notional": float(np.mean((fee_t - fee_exact) / Lv[filled])),
                "annual_fee_savings_at_current_volume_usd": float(np.mean((fee_t - fee_exact) / Lv[filled])) * vol_base["annualized_stake_usd"],
                "annual_fee_savings_per_1m_notional_usd": float(np.mean((fee_t - fee_exact) / Lv[filled])) * 1_000_000.0,
            },
            "rebate_scenarios_hypothetical": {},
        }
        # hypothetical rebate capture: per-contract rebate on fills, annualized per 1M notional and current volume
        # contracts per $1 notional = 1/mean_L; annual contracts at current volume = annual_stake / mean_L
        ann_contracts_cur = vol_base["annualized_stake_usd"] / max(rec["mean_L"], 1e-9)
        ann_contracts_1m = 1_000_000.0 / max(rec["mean_L"], 1e-9)
        rec["rebate_scenarios_hypothetical"] = {
            "annual_contracts_at_current_volume": ann_contracts_cur,
            "annual_contracts_per_1m_notional": ann_contracts_1m,
            "rebate_0c_per_contract": {"current_volume_usd": 0.0, "per_1m_notional_usd": 0.0},
            "rebate_0.25c_per_contract": {
                "current_volume_usd": 0.0025 * ann_contracts_cur,
                "per_1m_notional_usd": 0.0025 * ann_contracts_1m,
            },
            "rebate_0.5c_per_contract": {
                "current_volume_usd": 0.005 * ann_contracts_cur,
                "per_1m_notional_usd": 0.005 * ann_contracts_1m,
            },
            "rebate_1.0c_per_contract": {
                "current_volume_usd": 0.01 * ann_contracts_cur,
                "per_1m_notional_usd": 0.01 * ann_contracts_1m,
            },
            "note": "Kalshi maker rebate is not in the fee schedule; hypothetical only for source-wallet LP-reward comparison",
        }
        fee_econ.append(rec)

    # ------------------------------------------------------------------
    # 4) Verdict and summary
    # ------------------------------------------------------------------
    # Edge gate: any OOS segment with positive net ROI, t_gid >= 3, CI>0.
    edge_candidates = [r for r in optimal if r.get("passes_t3_gate")]
    # Also check taker baseline absolute OOS ROI
    taker_oos = taker_by_split["oos"]
    verdict = {
        "edge": bool(len(edge_candidates) > 0),
        "deployable_edge": bool(len(edge_candidates) > 0),
        "n_edge_candidates": len(edge_candidates),
        "taker_oos_net_edge_cents": taker_oos["net_edge_fill_cents"] if taker_oos else None,
        "taker_oos_net_roi": taker_oos["net_roi_fill"] if taker_oos else None,
        "taker_oos_t_gid": taker_oos["t_fill_edge_gid"] if taker_oos else None,
        "taker_is_net_edge_cents": taker_by_split["is"]["net_edge_fill_cents"] if taker_by_split["is"] else None,
        "gate": "OOS fill-conditional net edge > 0, ROI > 0, game-clustered t >= 3, uncond posted net edge > 0",
        "no_edge_reason": None,
    }
    if not verdict["edge"]:
        verdict["no_edge_reason"] = (
            "No segment/variant/cancel rule clears positive OOS net edge with game-clustered t>=3; "
            "served model_p is worse than Kalshi ask on this panel, and passive fills are adversely selected."
        )

    # compact headline rows for report
    headline_summary = {
        "taker_overall": taker_overall,
        "taker_by_split": taker_by_split,
        "splits": splits,
        "main_variants_none": [r for r in headline_grid if r["cancel_mode"] == "none"
                               and r["variant"] in MAIN_VARIANTS],
        "main_variants_cancel_T5m": [r for r in headline_grid if r["cancel_mode"] == "cancel_T5m"
                                     and r["variant"] in MAIN_VARIANTS],
        "main_variants_cancel_adv": [r for r in headline_grid if r["cancel_mode"] == "cancel_adv_micro1c"
                                     and r["variant"] in MAIN_VARIANTS],
        "full_grid": headline_grid,
    }

    result = {
        "study_id": "XRES-043",
        "title": "Maker-vs-Taker Fill Attribution — Resting-Limit Entry, Rebate/Fee Net Edge & Conditional-on-Fill Adverse Selection on Kalshi Sports",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "research_only_read_only_inputs",
        "verdict": verdict,
        "coverage": coverage,
        "data_limitations": {
            "markouts_30s_120s": "NOT ESTIMABLE: quote_time_log cadence median ~30 min (p10 ~24.6, p90 ~36.7; gap<=5m fraction ~0.002) and shadow_sim has only pre-tip min ask, no post-entry quote series; +30m/+60m/next-snapshot/close proxies reported instead.",
            "sharp_close": "NOT ESTIMABLE per ticker: no ticker-keyed sharp-book closing probability in allowed Dec-2026 archive; CLV uses last pregame real Kalshi mid (market-close CLV).",
            "leadlag_flag": "TRUE cross-venue Kalshi-led-Polymarket flag NOT ESTIMABLE: no minute-level Polymarket quote tape in allowed Dec-2026 archive (FBQ-731 found zero timestamp overlap); a causal Kalshi own-tape prior-snapshot move proxy is reported.",
            "live_regime": "NOT ESTIMABLE: quote_time_log has zero live rows (pregame=True only); live game lines carry no model_p.",
            "pre_combo": "Pre-combo resting-limit entry NOT ESTIMABLE: combo RFQ fills have no resting order book quote series; single-leg tickers analyzed.",
            "late_pregame": "shadow_sim covers 10 ET dates (<15-date formal gate); late-pregame offsets are diagnostic only.",
            "sports": "quote_time_log Dec-2026 settled model_p panel covers NBA/NCAAB/NHL only; NFL settled rows = 0; MLB/WNBA off-season absent.",
            "fees_rebates": "Kalshi maker fee standard 0.0175*p*(1-p) ceil (FBQ-400/CoS-064); actual Kalshi maker fee may be 0 on some series. Kalshi does not pay a maker rebate in this model; rebate scenarios are hypothetical.",
        },
        "fee_economics": {"current_volume_basis": vol_base, "by_variant": fee_econ},
        "guardrail_maker_fill_simulator": {
            "source": "fbq404_work/shadow_sim.parquet",
            "n_rows": int(len(shadow)),
            "n_dates": int(shadow["slate_date"].nunique()),
            "row_dates": sorted(shadow["slate_date"].astype(str).unique().tolist()),
            "coverage_gate_15_dates": bool(shadow["slate_date"].nunique() >= 15),
            "shadow": guardrail_shadow,
            "quote_panel_consistency": quote_mfs_check,
            "fill_adverse_selection_priced": True,
            "observed_adverse_selection_range_pp": [
                guardrail_shadow.get("adverse_vs_all_bid_pp"),
            ],
        },
        "regimes": regimes,
        "headline": headline_summary,
        "segment_grid": segment_rows,
        "optimal_offset_walk_forward": optimal,
    }
    out = Path(os.environ.get("AGENT37_OUTPUT_DIR", LOCAL_ROOT / "research/freebuff_runs/xres043_work"))
    out.mkdir(parents=True, exist_ok=True)
    out_json = out / ("xres043_results.json" if os.environ.get("AGENT37_OUTPUT_DIR") else "xres043_results_local.json")
    out_json.write_text(json.dumps(clean(result), indent=1, allow_nan=False))
    log(f"wrote {out_json} ({out_json.stat().st_size / 1024:.1f} KB)")
    # print compact summary
    print(json.dumps(clean({
        "verdict": verdict,
        "coverage": coverage,
        "taker_overall": taker_overall,
        "splits": splits,
        "guardrail_shadow_bid_point": (
            guardrail_shadow.get("bid", {}).get("point") if isinstance(guardrail_shadow.get("bid"), dict) else None
        ),
        "guardrail_shadow_bid1c_point": (
            guardrail_shadow.get("bid1c_passive", {}).get("point") if isinstance(guardrail_shadow.get("bid1c_passive"), dict) else None
        ),
        "e_y_cross": e_y_cross,
        "headline_none": headline_summary["main_variants_none"],
        "optimal": [
            {k: r.get(k) for k in ["segment_group", "segment_value", "chosen_variant",
                                    "chosen_cancel_mode", "recommendation", "passes_t3_gate"]}
            for r in optimal
        ],
        "fee_econ": fee_econ,
    }), indent=1, allow_nan=False))


if __name__ == "__main__":
    main()
