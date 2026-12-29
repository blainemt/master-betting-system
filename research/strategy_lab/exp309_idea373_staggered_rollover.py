#!/usr/bin/env python3
"""
Exp 309 — IDEA-373 + V-373a & V-373b: Same-Night Staggered Time-Zone Rollover (Zero RFQ Haircut).
Read-only on quote_time_log/log/snap_*.parquet, forward_tracker/results.jsonl,
bugs/settle_status_cache.jsonl, and data/real_kalshi_combos.jsonl.
Zero live DB touches, zero live API calls.
"""
from __future__ import annotations

import glob
import json
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/strategy_lab/exp309_idea373_staggered_rollover.json"
OUT_MD = ROOT / "research/strategy_lab/exp309_idea373_staggered_rollover.md"
SEED = 20261223
B_BOOT = 2000
PT = ZoneInfo("America/Los_Angeles")


def fee_taker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_taker_exact(p: np.ndarray) -> np.ndarray:
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker_exact(p: np.ndarray) -> np.ndarray:
    return 0.0175 * p * (1.0 - p)


def apply_bh_holm(rows: List[Dict[str, Any]], p_key: str = "p_val") -> None:
    valid = [r for r in rows if r.get(p_key) is not None and not np.isnan(r[p_key])]
    m = len(valid)
    if m == 0:
        return
    order = np.argsort([r[p_key] for r in valid])
    pvals = np.array([valid[i][p_key] for i in order], dtype=np.float64)
    # BH
    bh = np.empty(m, dtype=np.float64)
    running = 1.0
    for i in range(m - 1, -1, -1):
        val = min(running, pvals[i] * m / (i + 1))
        running = val
        bh[i] = min(1.0, val)
    # Holm
    holm = np.empty(m, dtype=np.float64)
    running_h = 0.0
    for i in range(m):
        val = max(running_h, pvals[i] * (m - i))
        running_h = val
        holm[i] = min(1.0, val)
    for rank, idx in enumerate(order):
        valid[idx]["bh_q"] = round(float(bh[rank]), 5)
        valid[idx]["holm_q"] = round(float(holm[rank]), 5)


def date_cluster_boot_mean(vals: np.ndarray, dates: np.ndarray, rng: np.random.Generator, B: int = B_BOOT) -> Tuple[List[float], float]:
    """Date-clustered bootstrap for mean of vals (per-date equal or pair-weighted? We cluster pairs by date)."""
    uniq = np.unique(dates)
    if len(uniq) < 2:
        m = float(np.mean(vals)) if len(vals) else float("nan")
        return [round(m, 5), round(m, 5)], 1.0
    # Pre-aggregate sum and count per date for fast exact cluster bootstrap
    sums = np.array([np.sum(vals[dates == d]) for d in uniq], dtype=np.float64)
    cnts = np.array([np.sum(dates == d) for d in uniq], dtype=np.float64)
    K = len(uniq)
    idx = rng.integers(0, K, size=(B, K))
    boot_means = np.sum(sums[idx], axis=1) / np.sum(cnts[idx], axis=1)
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    # Two-sided p-value against 0
    p_le0 = float(np.mean(boot_means <= 0.0))
    p_ge0 = float(np.mean(boot_means >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le0, p_ge0))
    return [round(float(lo), 5), round(float(hi), 5)], round(float(p_two), 5)


def load_void_scalar() -> set:
    voids = set()
    p = ROOT / "research/bugs/settle_status_cache.jsonl"
    if p.exists():
        with open(p) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("status") == "void_scalar":
                    voids.add(d.get("ticker"))
    return voids


def load_results() -> Dict[str, Tuple[int, pd.Timestamp]]:
    voids = load_void_scalar()
    res: Dict[str, Tuple[int, pd.Timestamp]] = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            t = d.get("ticker")
            r = str(d.get("result", "")).lower()
            st = d.get("settled")
            if not t or t in voids or r not in ("yes", "no") or not st:
                continue
            ts = pd.to_datetime(st, format="ISO8601", utc=True, errors="coerce")
            if pd.isna(ts):
                continue
            res[t] = (1 if r == "yes" else 0, ts)
    return res


def load_qtl_nba_nhl(res_map: Dict[str, Tuple[int, pd.Timestamp]]) -> pd.DataFrame:
    snaps = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "snapshot_ts_utc", "sport", "series", "market_type", "event_ticker",
        "game_id", "game_start_utc", "game_date_pt", "ticker", "side",
        "bid", "ask", "ask_valid", "pregame", "minutes_to_tip",
    ]
    dfs = []
    for f in snaps:
        try:
            df = pd.read_parquet(f, columns=cols)
            m = (
                df["sport"].isin(["NBA", "NHL"])
                & df["ticker"].isin(res_map)
                & df["ask_valid"].fillna(False)
                & df["pregame"].fillna(False)
                & df["game_date_pt"].between("2026-12-03", "2026-12-22")
            )
            if m.any():
                dfs.append(df.loc[m])
        except Exception:
            continue
    qtl = pd.concat(dfs, ignore_index=True)
    qtl["snap_utc"] = pd.to_datetime(qtl["snapshot_ts_utc"], format="ISO8601", utc=True, errors="coerce")
    qtl["start_utc"] = pd.to_datetime(qtl["game_start_utc"], format="ISO8601", utc=True, errors="coerce")
    qtl = qtl.dropna(subset=["snap_utc", "start_utc", "ask"])
    # Deduplicate to closing pregame quote per (ticker, side)
    qtl = qtl.sort_values(["ticker", "side", "snap_utc"]).drop_duplicates(subset=["ticker", "side"], keep="last").reset_index(drop=True)
    qtl["y_yes"] = qtl["ticker"].map(lambda t: res_map[t][0]).astype(np.int8)
    qtl["settled_utc"] = qtl["ticker"].map(lambda t: res_map[t][1])
    qtl["side"] = qtl["side"].astype(str).str.lower()
    qtl["hit"] = np.where(qtl["side"] == "yes", qtl["y_yes"], 1 - qtl["y_yes"]).astype(np.int8)
    qtl["gid"] = qtl["game_id"].fillna(qtl["event_ticker"]).astype(str)
    qtl["start_pt"] = qtl["start_utc"].dt.tz_convert(PT)
    qtl["settled_pt"] = qtl["settled_utc"].dt.tz_convert(PT)
    qtl["start_hour_pt"] = qtl["start_pt"].dt.hour + qtl["start_pt"].dt.minute / 60.0
    qtl["elapsed_min"] = (qtl["settled_utc"] - qtl["start_utc"]).dt.total_seconds() / 60.0
    qtl["is_game_mkt"] = qtl["series"].isin([
        "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
        "KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL",
    ])
    return qtl


def load_combos_haircuts() -> Dict[str, Any]:
    rows = []
    with open(ROOT / "data/real_kalshi_combos.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            pm = d.get("posted_mult")
            pop = d.get("pct_of_posted")
            if pm and pop and int(d.get("in_game_legs") or 0) == 0:
                rows.append({"pm": float(pm), "pop": float(pop), "n_legs": d.get("n_legs")})
    cdf = pd.DataFrame(rows)
    bins = {}
    for lab, lo, hi in [("<6x", 1, 6), ("6-15x", 6, 15), ("15-30x", 15, 30), ("<25x", 1, 25), ("25-100x", 25, 100), ("100-500x", 100, 500), ("500x+", 500, 1e9)]:
        s = cdf[(cdf["pm"] >= lo) & (cdf["pm"] < hi)]
        bins[lab] = {
            "n": int(len(s)),
            "mean_pop": round(float(s["pop"].mean()), 4) if len(s) else None,
            "median_pop": round(float(s["pop"].median()), 4) if len(s) else None,
        }
    return {"n_pregame_combos": int(len(cdf)), "bins": bins}


def main() -> None:
    rng = np.random.default_rng(SEED)
    print("[1/4] Loading results.jsonl & quote_time_log (NBA/NHL Dec 3-22)...")
    res_map = load_results()
    qtl = load_qtl_nba_nhl(res_map)
    combo_meta = load_combos_haircuts()

    # Filter out obviously anomalous elapsed_min (e.g., negative or > 24h) for duration stats, but keep all for exact timestamp checks
    valid_dur = qtl[(qtl["elapsed_min"] > 60) & (qtl["elapsed_min"] < 600)]
    dur_stats = {}
    for label, sub in [
        ("all_nba_nhl", valid_dur),
        ("nba_game_mkts", valid_dur[(valid_dur["sport"] == "NBA") & valid_dur["is_game_mkt"]]),
        ("nba_props", valid_dur[(valid_dur["sport"] == "NBA") & (~valid_dur["is_game_mkt"])]),
        ("nhl_game_mkts", valid_dur[(valid_dur["sport"] == "NHL") & valid_dur["is_game_mkt"]]),
        ("nhl_props", valid_dur[(valid_dur["sport"] == "NHL") & (~valid_dur["is_game_mkt"])]),
    ]:
        if len(sub):
            q25, q50, q75, q90 = np.percentile(sub["elapsed_min"], [25, 50, 75, 90])
            dur_stats[label] = {
                "n": int(len(sub)),
                "p25_min": round(float(q25), 1),
                "median_min": round(float(q50), 1),
                "p75_min": round(float(q75), 1),
                "p90_min": round(float(q90), 1),
            }

    print("[2/4] Measuring 2-wave (IDEA-373) & 3-wave (V-373a) exact settlement-vs-tip feasibility...")
    all_dates = pd.date_range("2026-12-03", "2026-12-22", freq="D").strftime("%Y-%m-%d").tolist()
    slate_dates = sorted(qtl["game_date_pt"].unique().tolist())

    # Game-level summary per date
    games = qtl.groupby(["game_date_pt", "sport", "gid"], as_index=False).agg(
        start_utc=("start_utc", "first"),
        start_hour_pt=("start_hour_pt", "first"),
        settle_p10=("settled_utc", lambda s: s.quantile(0.10)),
        settle_p50=("settled_utc", "median"),
        settle_p90=("settled_utc", lambda s: s.quantile(0.90)),
        settle_min=("settled_utc", "min"),
        settle_max=("settled_utc", "max"),
        n_mkts=("ticker", "nunique"),
    )

    # Also compute game-market-only settle time per game
    gm_only = qtl[qtl["is_game_mkt"]].groupby(["game_date_pt", "gid"], as_index=False).agg(
        gm_settle_p50=("settled_utc", "median"),
        gm_settle_min=("settled_utc", "min"),
    )
    games = games.merge(gm_only, on=["game_date_pt", "gid"], how="left")

    # 2-wave feasibility across all 20 calendar dates and across slate dates
    feas_2w = []
    for d in all_dates:
        gd = games[games["game_date_pt"] == d]
        w1 = gd[gd["start_hour_pt"] <= 16.5]      # <= 4:30 PM PT (East)
        w1_strict = gd[gd["start_hour_pt"] <= 16.25]  # <= 4:15 PM PT
        w2 = gd[gd["start_hour_pt"] >= 18.75]     # >= 6:45 PM PT (West)
        w2_strict = gd[gd["start_hour_pt"] >= 19.0]   # >= 7:00 PM PT

        has_slate = len(gd) > 0
        has_w1_w2 = (len(w1) > 0) and (len(w2) > 0)
        has_w1_w2_strict = (len(w1_strict) > 0) and (len(w2_strict) > 0)

        # Check exact settlement before Wave-2 tip (using game median settle AND earliest market settle)
        ok_buf0_med = False
        ok_buf5_med = False
        ok_buf15_med = False
        ok_buf5_gm = False
        ok_strict_buf5_med = False
        n_valid_game_pairs_buf5 = 0
        n_total_w1_w2_pairs = len(w1) * len(w2)

        if has_w1_w2:
            max_w2_tip = w2["start_utc"].max()
            min_w1_settle_med = w1["settle_p50"].min()
            ok_buf0_med = bool(min_w1_settle_med <= max_w2_tip)
            ok_buf5_med = bool(min_w1_settle_med + pd.Timedelta(minutes=5) <= max_w2_tip)
            ok_buf15_med = bool(min_w1_settle_med + pd.Timedelta(minutes=15) <= max_w2_tip)
            if w1["gm_settle_p50"].notna().any():
                ok_buf5_gm = bool(w1["gm_settle_p50"].min() + pd.Timedelta(minutes=5) <= max_w2_tip)
            for _, r1 in w1.iterrows():
                for _, r2 in w2.iterrows():
                    if r1["settle_p50"] + pd.Timedelta(minutes=5) <= r2["start_utc"]:
                        n_valid_game_pairs_buf5 += 1

        if has_w1_w2_strict:
            ok_strict_buf5_med = bool(w1_strict["settle_p50"].min() + pd.Timedelta(minutes=5) <= w2_strict["start_utc"].max())

        # V-373a: 3-wave feasibility
        # Specified waves: W1 <= 16:30 PT (~4:00 PM), W2 in [17:00, 18:15] PT (~5:30 PM), W3 >= 19:15 PT (~7:30 PM)
        wmid = gd[(gd["start_hour_pt"] >= 17.0) & (gd["start_hour_pt"] <= 18.25)]
        w3 = gd[gd["start_hour_pt"] >= 19.25]
        has_3w_sched = (len(w1) > 0) and (len(wmid) > 0) and (len(w3) > 0)
        ok_3w_spec_buf0 = False
        ok_3w_spec_buf5 = False
        if has_3w_sched:
            # Check if there exists (g1 in w1, g2 in wmid, g3 in w3) with g1.settle_p50 <= g2.start_utc AND g2.settle_p50 <= g3.start_utc
            for _, g1 in w1.iterrows():
                for _, g2 in wmid.iterrows():
                    if g1["settle_p50"] <= g2["start_utc"]:
                        for _, g3 in w3.iterrows():
                            if g2["settle_p50"] <= g3["start_utc"]:
                                ok_3w_spec_buf0 = True
                                if (g1["settle_p50"] + pd.Timedelta(minutes=5) <= g2["start_utc"]) and (g2["settle_p50"] + pd.Timedelta(minutes=5) <= g3["start_utc"]):
                                    ok_3w_spec_buf5 = True

        # Also check ANY unconstrained 3-wave chain on date d (e.g., weekend matinee 10am -> 4pm -> 7:30pm PT)
        ok_3w_any_buf5 = False
        if len(gd) >= 3:
            gd_s = gd.sort_values("start_utc").reset_index(drop=True)
            for i in range(len(gd_s)):
                s1 = gd_s.loc[i, "settle_p50"] + pd.Timedelta(minutes=5)
                c2 = gd_s[gd_s["start_utc"] >= s1]
                if len(c2):
                    s2 = c2["settle_p50"].min() + pd.Timedelta(minutes=5)
                    c3 = gd_s[gd_s["start_utc"] >= s2]
                    if len(c3):
                        ok_3w_any_buf5 = True
                        break

        # V-373b: Hybrid 3-leg Wave-1 + 3-leg Wave-2 eligibility (>=3 W1 games settling before >=3 W2 games tip)
        ok_hybrid_3x3 = False
        if len(w1) >= 3 and len(w2) >= 3:
            # Find if there is a cutoff time t such that >=3 W1 games settle (+5m) <= t AND >=3 W2 games tip >= t
            w1_times = sorted((w1["settle_p50"] + pd.Timedelta(minutes=5)).tolist())
            w2_times = sorted(w2["start_utc"].tolist(), reverse=True)
            if w1_times[2] <= w2_times[2]:
                ok_hybrid_3x3 = True

        feas_2w.append({
            "date": d,
            "n_games": int(len(gd)),
            "n_w1": int(len(w1)),
            "n_wmid": int(len(wmid)),
            "n_w2": int(len(w2)),
            "has_slate": has_slate,
            "has_w1_w2": has_w1_w2,
            "ok_buf0_med": ok_buf0_med,
            "ok_buf5_med": ok_buf5_med,
            "ok_buf15_med": ok_buf15_med,
            "ok_buf5_gm": ok_buf5_gm,
            "ok_strict_buf5_med": ok_strict_buf5_med,
            "n_valid_game_pairs_buf5": int(n_valid_game_pairs_buf5),
            "n_total_w1_w2_pairs": int(n_total_w1_w2_pairs),
            "has_3w_sched": has_3w_sched,
            "ok_3w_spec_buf0": ok_3w_spec_buf0,
            "ok_3w_spec_buf5": ok_3w_spec_buf5,
            "ok_3w_any_buf5": ok_3w_any_buf5,
            "ok_hybrid_3x3": ok_hybrid_3x3,
        })

    fdf = pd.DataFrame(feas_2w)
    n_cal = len(fdf)
    n_slate = int(fdf["has_slate"].sum())
    feas_summary = {
        "date_min": all_dates[0],
        "date_max": all_dates[-1],
        "n_calendar_days": n_cal,
        "n_slate_days": n_slate,
        "too_short": bool(n_slate < 14),
        "n_nights_w1_w2_scheduled": int(fdf["has_w1_w2"].sum()),
        "n_nights_2w_buf0_med": int(fdf["ok_buf0_med"].sum()),
        "pct_cal_2w_buf0_med": round(float(fdf["ok_buf0_med"].mean()), 4),
        "pct_slate_2w_buf0_med": round(float(fdf["ok_buf0_med"].sum() / max(1, n_slate)), 4),
        "n_nights_2w_buf5_med": int(fdf["ok_buf5_med"].sum()),
        "pct_cal_2w_buf5_med": round(float(fdf["ok_buf5_med"].mean()), 4),
        "pct_slate_2w_buf5_med": round(float(fdf["ok_buf5_med"].sum() / max(1, n_slate)), 4),
        "n_nights_2w_buf15_med": int(fdf["ok_buf15_med"].sum()),
        "pct_cal_2w_buf15_med": round(float(fdf["ok_buf15_med"].mean()), 4),
        "n_nights_2w_buf5_gm_only": int(fdf["ok_buf5_gm"].sum()),
        "n_nights_2w_strict_4pm_7pm_buf5": int(fdf["ok_strict_buf5_med"].sum()),
        "pct_cal_2w_strict_buf5": round(float(fdf["ok_strict_buf5_med"].mean()), 4),
        "valid_game_pairs_buf5": int(fdf["n_valid_game_pairs_buf5"].sum()),
        "total_w1_w2_game_pairs": int(fdf["n_total_w1_w2_pairs"].sum()),
        "pct_game_pairs_valid_buf5": round(float(fdf["n_valid_game_pairs_buf5"].sum() / max(1, fdf["n_total_w1_w2_pairs"].sum())), 4),
        "v373a_heavy_slate_days": int(fdf["has_3w_sched"].sum()),
        "v373a_3w_spec_4_530_730_buf0_nights": int(fdf["ok_3w_spec_buf0"].sum()),
        "v373a_3w_spec_4_530_730_buf5_nights": int(fdf["ok_3w_spec_buf5"].sum()),
        "v373a_3w_any_matinee_chain_buf5_nights": int(fdf["ok_3w_any_buf5"].sum()),
        "v373a_3w_any_matinee_dates": fdf.loc[fdf["ok_3w_any_buf5"], "date"].tolist(),
        "v373b_hybrid_3x3_eligible_nights": int(fdf["ok_hybrid_3x3"].sum()),
        "v373b_hybrid_3x3_pct_cal": round(float(fdf["ok_hybrid_3x3"].mean()), 4),
    }

    print("[3/4] Running IDEA-373 2-wave rollover EV & E[log W] vs RFQ combo (real Dec 3-22 asks)...")
    # Build leg-level pairs on eligible 2-wave nights (with >=5 min exact settlement buffer)
    # To avoid combinatorial explosion while keeping exact date balance, sample up to 400 random valid cross-game pairs per night per band (fixed seed)
    BANDS = [
        ("50_65c", 0.50, 0.65),
        ("65_80c", 0.65, 0.80),
        ("80_92c", 0.80, 0.92),
        ("50_92c_all", 0.50, 0.92),
    ]
    # RFQ haircut retention scenarios:
    # 1) Empirical <25x pregame mean from real_kalshi_combos.jsonl (0.9281)
    # 2) Exp 306 lower haircut (13% haircut -> H=0.87)
    # 3) Exp 306 mid haircut (25-100x pregame mean -> H=0.7439)
    # 4) Exp 306 upper haircut (48% haircut -> H=0.52)
    RFQ_SCENARIOS = [
        ("H_emp_lt25x_0.928", 0.9281),
        ("H_exp306_13pct_0.870", 0.8700),
        ("H_exp306_26pct_0.744", 0.7439),
        ("H_exp306_48pct_0.520", 0.5200),
    ]

    ev_results: List[Dict[str, Any]] = []
    # Pre-filter legs with reasonable spread (<= 8c) or valid ask
    qtl["spread"] = qtl["ask"] - qtl["bid"].fillna(0.0)
    qtl_liq = qtl[qtl["spread"] <= 0.08].copy()

    for blab, lo, hi in BANDS:
        sub = qtl_liq[qtl_liq["ask"].between(lo, hi)]
        pair_rows = []
        for d, gd in sub.groupby("game_date_pt"):
            w1_legs = gd[gd["start_hour_pt"] <= 16.5]
            w2_legs = gd[gd["start_hour_pt"] >= 18.75]
            if len(w1_legs) == 0 or len(w2_legs) == 0:
                continue
            # Check valid pairs where w1.settled_utc + 5min <= w2.start_utc and different games
            w1_set = np.array([t.timestamp() for t in w1_legs["settled_utc"]], dtype=np.float64)
            w2_tip = np.array([t.timestamp() for t in w2_legs["start_utc"]], dtype=np.float64)
            w1_a = w1_legs["ask"].to_numpy(dtype=np.float64)
            w2_a = w2_legs["ask"].to_numpy(dtype=np.float64)
            w1_y = w1_legs["hit"].to_numpy(dtype=np.float64)
            w2_y = w2_legs["hit"].to_numpy(dtype=np.float64)
            w1_g = w1_legs["gid"].to_numpy()
            w2_g = w2_legs["gid"].to_numpy()

            # Sample candidate pairs
            buf_ns = 300.0
            valid_i = []
            valid_j = []
            # Vectorized broadcast if small, else sample
            if len(w1_legs) * len(w2_legs) <= 50000:
                mat = (w1_set[:, None] + buf_ns <= w2_tip[None, :]) & (w1_g[:, None] != w2_g[None, :])
                ii, jj = np.where(mat)
                if len(ii) > 500:
                    pick = rng.choice(len(ii), size=500, replace=False)
                    ii, jj = ii[pick], jj[pick]
                valid_i, valid_j = ii, jj
            else:
                # Random sample up to 5000 attempts to get 500 valid pairs
                ii = rng.integers(0, len(w1_legs), size=5000)
                jj = rng.integers(0, len(w2_legs), size=5000)
                ok = (w1_set[ii] + buf_ns <= w2_tip[jj]) & (w1_g[ii] != w2_g[jj])
                ii, jj = ii[ok][:500], jj[ok][:500]
                valid_i, valid_j = ii, jj

            for i, j in zip(valid_i, valid_j):
                pair_rows.append((d, w1_a[i], w2_a[j], w1_y[i], w2_y[j]))

        if not pair_rows:
            continue
        pdf = pd.DataFrame(pair_rows, columns=["date", "a1", "a2", "y1", "y2"])
        a1 = pdf["a1"].to_numpy()
        a2 = pdf["a2"].to_numpy()
        y1 = pdf["y1"].to_numpy()
        y2 = pdf["y2"].to_numpy()
        dates = pdf["date"].to_numpy()
        n_pairs = len(pdf)
        n_days_p = int(pdf["date"].nunique())
        d_min, d_max = str(pdf["date"].min()), str(pdf["date"].max())

        # Costs
        c1_me = a1 + fee_maker_exact(a1)
        c2_me = a2 + fee_maker_exact(a2)
        c1_mc = a1 + fee_maker_ceil(a1)
        c2_mc = a2 + fee_maker_ceil(a2)
        c1_te = a1 + fee_taker_exact(a1)
        c2_te = a2 + fee_taker_exact(a2)
        c1_tc = a1 + fee_taker_ceil(a1)
        c2_tc = a2 + fee_taker_ceil(a2)

        posted_mult = 1.0 / (a1 * a2)
        # 2-wave taker rollover
        w_taker_ex = (y1 * y2) / (c1_te * c2_te)
        w_taker_cl = (y1 * y2) / (c1_tc * c2_tc)
        roi_taker_ex = w_taker_ex - 1.0
        roi_taker_cl = w_taker_cl - 1.0

        # Evaluate maker fill rates 50%, 70%, 90% and taker 100%
        for exec_lab, fill_p, c1, c2, c1_cl, c2_cl in [
            ("maker_fill50", 0.50, c1_me, c2_me, c1_mc, c2_mc),
            ("maker_fill70", 0.70, c1_me, c2_me, c1_mc, c2_mc),
            ("maker_fill90", 0.90, c1_me, c2_me, c1_mc, c2_mc),
            ("taker_fill100", 1.00, c1_te, c2_te, c1_tc, c2_tc),
        ]:
            # Exact expectation of terminal wealth per $1 allocated
            ew_ex = (1.0 - fill_p) + fill_p * y1 * ((1.0 - fill_p) / c1 + fill_p * y2 / (c1 * c2))
            ew_cl = (1.0 - fill_p) + fill_p * y1 * ((1.0 - fill_p) / c1_cl + fill_p * y2 / (c1_cl * c2_cl))
            roi_ex = ew_ex - 1.0
            roi_cl = ew_cl - 1.0

            # Fractional bankroll E[log W] at f = 0.10
            b = 0.10
            # Exact expectation of log(1 - b + b*W) over fill outcomes
            elw = (
                (1.0 - fill_p) * 0.0
                + fill_p * (1.0 - y1) * np.log(1.0 - b)
                + fill_p * y1 * (1.0 - fill_p) * np.log(1.0 - b + b / c1_cl)
                + (fill_p ** 2) * y1 * y2 * np.log(1.0 - b + b / (c1_cl * c2_cl))
                + (fill_p ** 2) * y1 * (1.0 - y2) * np.log(1.0 - b)
            )

            abs_ci, abs_p = date_cluster_boot_mean(roi_cl, dates, rng)

            # Compare vs RFQ scenarios
            rfq_comps = {}
            for h_lab, H in RFQ_SCENARIOS:
                # RFQ combo realized payout = posted_mult * H
                roi_rfq = y1 * y2 * posted_mult * H - 1.0
                diff = roi_cl - roi_rfq
                diff_ex = roi_ex - roi_rfq
                diff_ci, diff_p = date_cluster_boot_mean(diff, dates, rng)
                # E[log W] of RFQ at b=0.10
                elw_rfq = np.where(y1 * y2 > 0.5, np.log(1.0 - b + b * posted_mult * H), np.log(1.0 - b))
                rfq_comps[h_lab] = {
                    "H": H,
                    "rfq_roi": round(float(np.mean(roi_rfq)), 5),
                    "ev_diff_ceil": round(float(np.mean(diff)), 5),
                    "ev_diff_exact": round(float(np.mean(diff_ex)), 5),
                    "diff_date_ci95": diff_ci,
                    "diff_p": diff_p,
                    "d_elogw_b10": round(float(np.mean(elw - elw_rfq)), 6),
                    "passes_10pp_gate": bool(np.mean(diff) >= 0.10 and diff_ci[0] > 0.0),
                }

            # Primary comparison for BH/Holm: against H_emp_lt25x_0.928 (real <25x empirical haircut) AND H_exp306_26pct_0.744
            ev_results.append({
                "test_id": f"IDEA373_{blab}_{exec_lab}",
                "band": blab,
                "exec": exec_lab,
                "n_pairs": n_pairs,
                "n_days": n_days_p,
                "date_min": d_min,
                "date_max": d_max,
                "too_short": bool(n_days_p < 14),
                "mean_posted_mult": round(float(np.mean(posted_mult)), 3),
                "emp_joint_hit": round(float(np.mean(y1 * y2)), 5),
                "implied_joint_p": round(float(np.mean(a1 * a2)), 5),
                "abs_roi_exact": round(float(np.mean(roi_ex)), 5),
                "abs_roi_ceil": round(float(np.mean(roi_cl)), 5),
                "abs_roi_ceil_ci95": abs_ci,
                "abs_roi_p": abs_p,
                "elogw_b10_2wave": round(float(np.mean(elw)), 6),
                "elogw_b10_1leg_per_day_equiv": round(float(0.5 * np.mean(elw)), 6),
                "rfq_comparisons": rfq_comps,
                "p_val": rfq_comps["H_emp_lt25x_0.928"]["diff_p"],
                "p_val_h74": rfq_comps["H_exp306_26pct_0.744"]["diff_p"],
            })

    print("[4/4] Running V-373b: Hybrid two 3-leg mini-RFQs (Wave-1 -> Wave-2) vs one 6-leg RFQ...")
    # Legs in 0.55-0.75 give 3-leg posted mult ~ 2.4x-6.0x (mean ~3.8x) and 6-leg ~ 12x-30x (mean ~16x)
    sub_h = qtl_liq[qtl_liq["ask"].between(0.55, 0.75)]
    hyb_rows = []
    for d, gd in sub_h.groupby("game_date_pt"):
        w1 = gd[gd["start_hour_pt"] <= 16.5]
        w2 = gd[gd["start_hour_pt"] >= 18.75]
        w1_games = w1["gid"].unique()
        w2_games = w2["gid"].unique()
        if len(w1_games) < 3 or len(w2_games) < 3:
            continue
        # Sample up to 300 valid 3+3 cross-game hybrids where max(w1_3.settled_utc)+5m <= min(w2_3.start_utc)
        w1_by_g = {g: grp for g, grp in w1.groupby("gid")}
        w2_by_g = {g: grp for g, grp in w2.groupby("gid")}
        buf = pd.Timedelta(minutes=5)
        found = 0
        for _ in range(1500):
            if found >= 300:
                break
            g1s = rng.choice(w1_games, size=3, replace=False)
            g2s = rng.choice(w2_games, size=3, replace=False)
            legs1 = [w1_by_g[g].iloc[rng.integers(0, len(w1_by_g[g]))] for g in g1s]
            legs2 = [w2_by_g[g].iloc[rng.integers(0, len(w2_by_g[g]))] for g in g2s]
            max_s1 = max(l["settled_utc"] for l in legs1)
            min_t2 = min(l["start_utc"] for l in legs2)
            if max_s1 + buf <= min_t2:
                m1 = float(1.0 / np.prod([l["ask"] for l in legs1]))
                m2 = float(1.0 / np.prod([l["ask"] for l in legs2]))
                h1 = int(all(l["hit"] == 1 for l in legs1))
                h2 = int(all(l["hit"] == 1 for l in legs2))
                hyb_rows.append((d, m1, m2, m1 * m2, h1, h2))
                found += 1

    v373b_res = None
    if hyb_rows:
        hdf = pd.DataFrame(hyb_rows, columns=["date", "m1", "m2", "m6", "h1", "h2"])
        dates_h = hdf["date"].to_numpy()
        m1 = hdf["m1"].to_numpy()
        m2 = hdf["m2"].to_numpy()
        m6 = hdf["m6"].to_numpy()
        h1 = hdf["h1"].to_numpy(dtype=np.float64)
        h2 = hdf["h2"].to_numpy(dtype=np.float64)
        # Empirical haircuts from real_kalshi_combos.jsonl:
        # 3-leg (~3-5x): conservative <25x mean H3 = 0.9281 (and <6x mean H3 = 0.9944, capped at 0.98)
        # 6-leg (~15-25x): empirical 15-30x mean H6 = 0.7886; also Exp 306 regression H(M) = clip(1.06346 - 0.05948*ln(M), 0.35, 0.98)
        h3_reg = np.clip(1.06346 - 0.05948 * np.log(m1), 0.35, 0.98)
        h3_reg2 = np.clip(1.06346 - 0.05948 * np.log(m2), 0.35, 0.98)
        h6_reg = np.clip(1.06346 - 0.05948 * np.log(m6), 0.35, 0.98)

        # Scenario A: Empirical bin medians/means (H3=0.9281 conservative <25x vs H6=0.7886 15-30x)
        roi_hyb_cons = h1 * h2 * (m1 * 0.9281) * (m2 * 0.9281) - 1.0
        roi_6leg_emp = h1 * h2 * (m6 * 0.7886) - 1.0
        diff_cons = roi_hyb_cons - roi_6leg_emp
        ci_cons, p_cons = date_cluster_boot_mean(diff_cons, dates_h, rng)
        ci_abs_hyb, p_abs_hyb = date_cluster_boot_mean(roi_hyb_cons, dates_h, rng)

        # Scenario B: Exp 306 log-linear regression H(M)
        roi_hyb_reg = h1 * h2 * (m1 * h3_reg) * (m2 * h3_reg2) - 1.0
        roi_6leg_reg = h1 * h2 * (m6 * h6_reg) - 1.0
        diff_reg = roi_hyb_reg - roi_6leg_reg
        ci_reg, p_reg = date_cluster_boot_mean(diff_reg, dates_h, rng)

        # Scenario C: Optimistic <6x bin (H3=0.98 vs H6=0.7886)
        roi_hyb_opt = h1 * h2 * (m1 * 0.98) * (m2 * 0.98) - 1.0
        diff_opt = roi_hyb_opt - roi_6leg_emp
        ci_opt, p_opt = date_cluster_boot_mean(diff_opt, dates_h, rng)

        v373b_res = {
            "test_id": "V373b_hybrid_3x3_vs_6leg",
            "n_hybrids": int(len(hdf)),
            "n_days": int(hdf["date"].nunique()),
            "date_min": str(hdf["date"].min()),
            "date_max": str(hdf["date"].max()),
            "too_short": bool(hdf["date"].nunique() < 14),
            "mean_m1": round(float(np.mean(m1)), 3),
            "mean_m2": round(float(np.mean(m2)), 3),
            "mean_m6": round(float(np.mean(m6)), 3),
            "emp_joint_hit": round(float(np.mean(h1 * h2)), 5),
            "implied_joint_p": round(float(np.mean(1.0 / m6)), 5),
            "cons_H3_0.928_vs_H6_0.789": {
                "roi_hybrid": round(float(np.mean(roi_hyb_cons)), 5),
                "roi_hybrid_ci95": ci_abs_hyb,
                "roi_6leg": round(float(np.mean(roi_6leg_emp)), 5),
                "ev_diff": round(float(np.mean(diff_cons)), 5),
                "diff_date_ci95": ci_cons,
                "p_val": p_cons,
            },
            "exp306_reg_H": {
                "mean_H3_sq": round(float(np.mean(h3_reg * h3_reg2)), 4),
                "mean_H6": round(float(np.mean(h6_reg)), 4),
                "roi_hybrid": round(float(np.mean(roi_hyb_reg)), 5),
                "roi_6leg": round(float(np.mean(roi_6leg_reg)), 5),
                "ev_diff": round(float(np.mean(diff_reg)), 5),
                "diff_date_ci95": ci_reg,
                "p_val": p_reg,
            },
            "opt_H3_0.98_vs_H6_0.789": {
                "roi_hybrid": round(float(np.mean(roi_hyb_opt)), 5),
                "roi_6leg": round(float(np.mean(roi_6leg_emp)), 5),
                "ev_diff": round(float(np.mean(diff_opt)), 5),
                "diff_date_ci95": ci_opt,
                "p_val": p_opt,
            },
            "p_val": p_cons,
        }

    # Apply BH/Holm across all primary tests (16 IDEA-373 arms + 1 V-373b = 17 tests)
    all_tests = list(ev_results) + ([v373b_res] if v373b_res else [])
    apply_bh_holm(all_tests, p_key="p_val")

    out = {
        "exp": 309,
        "idea": "IDEA-373 + V-373a + V-373b",
        "generated_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "source": "quote_time_log/log/snap_*.parquet + forward_tracker/results.jsonl + real_kalshi_combos.jsonl (read-only)",
        "n_qtl_closed_legs": int(len(qtl)),
        "combo_haircut_meta": combo_meta,
        "settlement_duration_min": dur_stats,
        "feasibility_summary": feas_summary,
        "daily_feasibility": feas_2w,
        "idea373_ev_results": ev_results,
        "v373b_hybrid": v373b_res,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))

    # Print compact summary
    print("\n=== EXP 309 SUMMARY ===")
    print("Settlement elapsed (min):", json.dumps(dur_stats))
    print("Feasibility:", json.dumps(feas_summary, indent=2))
    print("\nIDEA-373 EV Results (vs H=0.928 <25x empirical | vs H=0.744 25-100x):")
    for r in ev_results:
        c928 = r["rfq_comparisons"]["H_emp_lt25x_0.928"]
        c744 = r["rfq_comparisons"]["H_exp306_26pct_0.744"]
        print(
            f"  {r['test_id']:28s} n={r['n_pairs']:4d} d={r['n_days']:2d} | "
            f"absROI_cl={r['abs_roi_ceil']:+.4f} {r['abs_roi_ceil_ci95']} | "
            f"dEV(H.928)={c928['ev_diff_ceil']:+.4f} {c928['diff_date_ci95']} qBH={r.get('bh_q')} | "
            f"dEV(H.744)={c744['ev_diff_ceil']:+.4f} {c744['diff_date_ci95']}"
        )
    if v373b_res:
        print("\nV-373b Hybrid 3x3 vs 6-leg:", json.dumps(v373b_res, indent=2))


if __name__ == "__main__":
    main()
