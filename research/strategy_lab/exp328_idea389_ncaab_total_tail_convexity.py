#!/usr/bin/env python3
"""
Exp 328 (IDEA-2026-12-24-389):
Harvesting Kalshi's Under-Dispersed KXNCAAMBTOTAL Tail Pricing
via Opposite-Side 0.05-0.35 Tail Buying (Taker, Passive Maker & KXNBATOTAL Control).

Paper-only offline research script. Zero live wiring, zero orders, zero API calls.
Flags p>=0.80 standing-order conflict: tests 0.05-0.35 longshot tails strictly offline.
"""

import glob
import hashlib
import json
import math
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")

SPEC = {
    "exp": 328,
    "idea_id": "IDEA-2026-12-24-389",
    "title": "Harvesting Kalshi Under-Dispersed KXNCAAMBTOTAL Tail Pricing via Opposite-Side 0.05-0.35 Tail Buying",
    "p80_conflict": "CONFLICTS with Dec 2 10:01 PM PT p>=0.80 standing order; paper/offline audit only, 0 live wiring.",
    "oos_seasons": [2025, 2026, 2027],
    "kalshi_series_primary": "KXNCAAMBTOTAL",
    "kalshi_series_control": "KXNBATOTAL",
    "bands": {
        "05_15": [0.05, 0.15],
        "15_25": [0.15, 0.25],
        "25_35": [0.25, 0.35],
        "05_35": [0.05, 0.35],
        "65_95": [0.65, 0.95],
    },
    "spread_tight": 0.05,
    "spread_wide": 0.15,
    "maker_spread_max": 0.10,
    "maker_post_min_mtt": 30.0,
    "maker_post_max_mtt": 240.0,
    "fee_taker": "ceil(0.07 * p * (1 - p) * 100) / 100",
    "fee_maker": "ceil(0.0175 * p * (1 - p) * 100) / 100",
    "bootstrap_reps": 2000,
    "seed": 32820261224,
    "n_cells": 24,
}
SPEC_JSON = json.dumps(SPEC, sort_keys=True)
SPEC_SHA256 = hashlib.sha256(SPEC_JSON.encode()).hexdigest()


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf_approx(p):
    if p <= 0.0 or p >= 1.0:
        return float("nan")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    if p <= phigh:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)


def taker_fee(p):
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(p):
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def cluster_boot_mean(values, clusters, n_boot=2000, rng=None):
    arr = np.asarray(values, dtype=float)
    cl = np.asarray(clusters)
    n = len(arr)
    if n == 0:
        return {"n": 0, "k": 0, "mean": None, "ci95": [None, None], "p_two": 1.0}
    uniq, inv = np.unique(cl, return_inverse=True)
    k = len(uniq)
    sums = np.bincount(inv, weights=arr, minlength=k)
    cnts = np.bincount(inv, minlength=k)
    pt = float(arr.mean())
    if k < 2:
        return {"n": int(n), "k": int(k), "mean": pt, "ci95": [pt, pt], "p_two": 1.0}
    idx = rng.integers(0, k, size=(n_boot, k))
    boots = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le = float(np.mean(boots <= 0.0))
    p_ge = float(np.mean(boots >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return {"n": int(n), "k": int(k), "mean": pt, "ci95": [float(lo), float(hi)], "p_two": float(p_two)}


def eval_cell(cid, label, sub, metric_col, rng, extra=None):
    n = len(sub)
    if n == 0:
        return {
            "id": cid, "label": label, "n": 0, "n_events": 0, "n_dates": 0,
            "mean": None, "ci_event": [None, None], "p_event": 1.0,
            "ci_date": [None, None], "p_date": 1.0, "p_two": 1.0,
            "lodo_range": [None, None], **(extra or {})
        }
    vals = sub[metric_col].to_numpy(dtype=float)
    ev_cl = sub["event_ticker"].astype(str).to_numpy()
    dt_cl = sub["game_date_pt"].astype(str).to_numpy()
    be = cluster_boot_mean(vals, ev_cl, SPEC["bootstrap_reps"], rng)
    bd = cluster_boot_mean(vals, dt_cl, SPEC["bootstrap_reps"], rng)
    # LODO across dates
    udates = np.unique(dt_cl)
    if len(udates) >= 3:
        lodos = [float(vals[dt_cl != d].mean()) for d in udates if np.any(dt_cl != d)]
        lodo_rng = [round(min(lodos), 4), round(max(lodos), 4)]
    else:
        lodo_rng = [None, None]
    out = {
        "id": cid,
        "label": label,
        "n": int(n),
        "n_events": int(be["k"]),
        "n_dates": int(bd["k"]),
        "mean": round(float(be["mean"]), 4),
        "ci_event": [round(be["ci95"][0], 4), round(be["ci95"][1], 4)],
        "p_event": round(float(be["p_two"]), 5),
        "ci_date": [round(bd["ci95"][0], 4), round(bd["ci95"][1], 4)],
        "p_date": round(float(bd["p_two"]), 5),
        "p_two": float(max(be["p_two"], bd["p_two"])),  # conservative max of event & date p
        "lodo_range": lodo_rng,
    }
    if "y" in sub.columns:
        out["hit_rate"] = round(float(sub["y"].mean()), 4)
    if "ask" in sub.columns:
        out["mean_ask"] = round(float(sub["ask"].mean()), 4)
    if "mid" in sub.columns:
        out["mean_mid"] = round(float(sub["mid"].mean()), 4)
    if "spread" in sub.columns:
        out["mean_spread"] = round(float(sub["spread"].mean()), 4)
    if extra:
        out.update(extra)
    return out


def apply_bh_holm(cells):
    m = len(cells)
    order = sorted(range(m), key=lambda i: cells[i]["p_two"])
    holm = [1.0] * m
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, max(prev, (m - rank) * cells[idx]["p_two"]))
        holm[idx] = val
        prev = val
    bh = [1.0] * m
    nxt = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(nxt, (m / (rank + 1.0)) * cells[idx]["p_two"])
        bh[idx] = min(1.0, val)
        nxt = bh[idx]
    for i in range(m):
        cells[i]["bh_q"] = round(float(bh[i]), 5)
        cells[i]["holm_p"] = round(float(holm[i]), 5)


def load_settlements():
    settled = {}
    # 1. forward_tracker/results.jsonl
    p1 = ROOT / "research" / "forward_tracker" / "results.jsonl"
    if p1.exists():
        with open(p1) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                t = d.get("ticker", "")
                res = str(d.get("result", "")).lower()
                if t and res in ("yes", "no"):
                    settled[t] = res
    # 2. chalk_capture/data/settled.jsonl
    p2 = ROOT / "research" / "strategy_lab" / "chalk_capture" / "data" / "settled.jsonl"
    if p2.exists():
        with open(p2) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                t = d.get("ticker", "")
                res = str(d.get("result", "")).lower()
                if t and res in ("yes", "no") and t not in settled:
                    settled[t] = res
    # 3. quote_time_log/results_cache.jsonl
    p3 = ROOT / "research" / "model_continuous" / "quote_time_log" / "results_cache.jsonl"
    if p3.exists():
        with open(p3) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                t = d.get("ticker", "")
                res = str(d.get("result", "")).lower()
                if t and res in ("yes", "no") and t not in settled:
                    settled[t] = res
    return settled


def run_part_a():
    g = pd.read_parquet(ROOT / "data" / "cbb" / "games.parquet")
    cl = pd.read_parquet(ROOT / "data" / "cbb" / "closing_lines.parquet")
    df = g.merge(cl[["game_id", "home_spread", "total"]], on="game_id", how="inner")
    df = df[(df["final"] == True) & df["home_score"].notna() & df["away_score"].notna() & df["home_spread"].notna() & df["total"].notna()].copy()
    df["final_total"] = df["home_score"] + df["away_score"]
    df["r_tot"] = df["final_total"] - df["total"]
    df["abs_spread"] = df["home_spread"].abs()
    df["regime"] = np.where(df["abs_spread"] <= 4.5, "CLOSE", np.where(df["abs_spread"] >= 14.5, "BLOWOUT", "MID"))

    oos = df[df["season"].isin(SPEC["oos_seasons"])].copy()
    sigma_imp = 13.14
    tail_table = []
    for k in [10, 15, 20, 25]:
        p_norm_13 = 1.0 - norm_cdf(k / sigma_imp)
        p_over = float((oos["r_tot"] > k).mean())
        p_under = float((oos["r_tot"] < -k).mean())
        tail_table.append({
            "offset_k": k,
            "n_oos_games": int(len(oos)),
            "p_gauss_13_14": round(p_norm_13, 4),
            "emp_over_gt_k": round(p_over, 4),
            "emp_under_lt_negk": round(p_under, 4),
            "over_excess_pp": round((p_over - p_norm_13) * 100.0, 2),
            "under_excess_pp": round((p_under - p_norm_13) * 100.0, 2),
            "theo_roi_at_13_14_zero_spread_pct": round(((0.5 * (p_over + p_under) - p_norm_13) / p_norm_13) * 100.0, 1),
        })
    by_season = {}
    for s in sorted(df["season"].unique()):
        sub = df[df["season"] == s]
        by_season[str(int(s))] = {
            "n": int(len(sub)),
            "mean_r": round(float(sub["r_tot"].mean()), 3),
            "sd_r": round(float(sub["r_tot"].std(ddof=1)), 3),
            "p_abs_gt_15": round(float((sub["r_tot"].abs() > 15).mean()), 4),
            "p_abs_gt_20": round(float((sub["r_tot"].abs() > 20).mean()), 4),
        }
    return df, {"oos_n": int(len(oos)), "oos_sd": round(float(oos["r_tot"].std(ddof=1)), 3), "by_season": by_season, "tail_vs_sigma_13_14": tail_table}


def build_cbb_lookup(df_games):
    d27 = df_games[df_games["season"] == 2027].copy()
    by_day = defaultdict(list)
    for _, r in d27.iterrows():
        day = str(r["game_day"])[:10]
        rec = {
            "game_id": str(r["game_id"]),
            "game_day": day,
            "away_abbr": re.sub(r"[^A-Z0-9]", "", str(r.get("away_abbr", "")).upper()),
            "home_abbr": re.sub(r"[^A-Z0-9]", "", str(r.get("home_abbr", "")).upper()),
            "away_name": re.sub(r"[^A-Z0-9]", "", str(r.get("away_name", "")).upper()),
            "home_name": re.sub(r"[^A-Z0-9]", "", str(r.get("home_name", "")).upper()),
            "total": float(r["total"]),
            "abs_spread": float(r["abs_spread"]),
            "regime": r["regime"],
        }
        by_day[day].append(rec)
    return by_day


def match_event_to_game(event_ticker, by_day):
    m = re.match(r"^[A-Z]+-(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$", str(event_ticker))
    if not m:
        return None
    yy, mon, dd, code = m.groups()
    months = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
              "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    if mon not in months:
        return None
    d_str = f"20{yy}-{months[mon]:02d}-{int(dd):02d}"
    dt = pd.Timestamp(d_str)
    cand_days = [d_str, (dt - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), (dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")]
    for cd in cand_days:
        for g in by_day.get(cd, []):
            if g["away_abbr"] + g["home_abbr"] == code or g["home_abbr"] + g["away_abbr"] == code:
                return g
    for cd in cand_days:
        for g in by_day.get(cd, []):
            a, h = g["away_abbr"], g["home_abbr"]
            if a and h and len(a) >= 2 and len(h) >= 2:
                if (code.startswith(a[:3]) and code.endswith(h[:3])) or (code.startswith(a) and code.endswith(h)):
                    return g
    for cd in cand_days:
        for g in by_day.get(cd, []):
            a, h = g["away_name"], g["home_name"]
            if len(a) >= 3 and len(h) >= 3:
                for la in range(2, min(7, len(code) - 1)):
                    p1, p2 = code[:la], code[la:]
                    if len(p2) >= 2 and ((a.startswith(p1) and h.startswith(p2)) or (g["away_abbr"] == p1 and h.startswith(p2)) or (a.startswith(p1) and g["home_abbr"] == p2)):
                        return g
    return None


def load_qtl_totals(settled):
    qfiles = sorted(glob.glob(str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")))
    cols = [
        "snapshot_ts_utc", "series", "event_ticker", "ticker", "line",
        "game_date_pt", "minutes_to_tip", "pregame",
        "yes_bid", "yes_ask", "no_bid", "no_ask",
        "side", "bid", "ask", "ask_valid", "mid"
    ]
    parts = []
    for qf in qfiles:
        try:
            d = pd.read_parquet(qf, columns=cols, filters=[("series", "in", ["KXNCAAMBTOTAL", "KXNBATOTAL"])])
            if len(d):
                parts.append(d)
        except Exception:
            continue
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    df = df[df["pregame"] == True].copy()
    df = df[df["minutes_to_tip"].notna() & (df["minutes_to_tip"] > 0.0)].copy()
    df["side"] = df["side"].astype(str).str.lower()
    df = df[df["side"].isin(["yes", "no"])].copy()
    df["result"] = df["ticker"].map(settled)
    df = df[df["result"].isin(["yes", "no"])].copy()
    df["y"] = (df["result"] == df["side"]).astype(float)
    df["spread"] = df["ask"] - df["bid"]
    df["overround"] = df["yes_ask"] + df["no_ask"] - 1.0
    df["mid_clean"] = 0.5 * (df["bid"] + df["ask"])
    df["mid"] = np.where(df["mid"].notna(), df["mid"], df["mid_clean"])
    df["fee_taker"] = taker_fee(df["ask"].to_numpy(dtype=float))
    df["roi_taker"] = (df["y"] - df["ask"] - df["fee_taker"]) / (df["ask"] + df["fee_taker"]) * 100.0
    df["hit_minus_ask_pp"] = (df["y"] - df["ask"]) * 100.0
    df["hit_minus_mid_pp"] = (df["y"] - df["mid"]) * 100.0
    return df


def compute_implied_sigma(latest_cbb, spread_max):
    sub = latest_cbb[(latest_cbb["spread"].notna()) & (latest_cbb["spread"] <= spread_max) & (latest_cbb["mid"] >= 0.05) & (latest_cbb["mid"] <= 0.95) & latest_cbb["closing_total"].notna()].copy()
    sigs = []
    for ev, grp in sub.groupby("event_ticker"):
        zs, offs = [], []
        for _, r in grp.iterrows():
            m = float(r["mid"])
            z = norm_ppf_approx(1.0 - m) if r["side"] == "yes" else norm_ppf_approx(m)
            off = float(r["line"]) - float(r["closing_total"])
            if math.isfinite(z) and abs(z) > 0.15:
                zs.append(z)
                offs.append(off)
        if len(zs) >= 3:
            z_arr = np.asarray(zs)
            o_arr = np.asarray(offs)
            # Fit offset = sigma * z + b (or through origin: o = sigma * z)
            s_origin = float(np.dot(z_arr, o_arr) / np.dot(z_arr, z_arr))
            if 5.0 < s_origin < 35.0:
                sigs.append(s_origin)
    if not sigs:
        return {"n_events": 0, "mean": None, "median": None, "p25": None, "p75": None}
    a = np.asarray(sigs)
    return {
        "n_events": int(len(a)),
        "mean": round(float(a.mean()), 3),
        "median": round(float(np.median(a)), 3),
        "p25": round(float(np.percentile(a, 25)), 3),
        "p75": round(float(np.percentile(a, 75)), 3),
    }


def build_maker_panel(cbb_all):
    """For each (ticker, side), pick earliest post snapshot in [30, 240] min before tip,
    and check strict crossing min(future_pregame_ask) <= L before tip."""
    df = cbb_all.sort_values(["ticker", "side", "minutes_to_tip"], ascending=[True, True, False]).copy()
    rows = []
    for (t, s), grp in df.groupby(["ticker", "side"], sort=False):
        # grp sorted descending by minutes_to_tip (earliest -> latest)
        post_cands = grp[(grp["minutes_to_tip"] >= SPEC["maker_post_min_mtt"]) & (grp["minutes_to_tip"] <= SPEC["maker_post_max_mtt"]) & (grp["ask_valid"] == True) & (grp["bid"].notna()) & (grp["ask"].notna()) & (grp["spread"] <= SPEC["maker_spread_max"])]
        if len(post_cands) == 0:
            continue
        post = post_cands.iloc[0]
        mtt0 = float(post["minutes_to_tip"])
        future = grp[(grp["minutes_to_tip"] < mtt0) & (grp["minutes_to_tip"] > 0.0) & (grp["ask"].notna())]
        if len(future) == 0:
            continue
        min_fut_ask = float(future["ask"].min())
        bid0 = float(post["bid"])
        ask0 = float(post["ask"])
        L_bid = bid0
        L_bid1c = min(bid0 + 0.01, ask0 - 0.01)
        y = float(post["y"])
        f_bid = float(maker_fee(np.array([L_bid]))[0])
        f_b1 = float(maker_fee(np.array([L_bid1c]))[0])
        fill_bid = min_fut_ask <= L_bid + 1e-9
        fill_b1 = min_fut_ask <= L_bid1c + 1e-9
        roi_bid = ((y - L_bid - f_bid) / (L_bid + f_bid) * 100.0) if (fill_bid and L_bid > 0) else np.nan
        roi_b1 = ((y - L_bid1c - f_b1) / (L_bid1c + f_b1) * 100.0) if (fill_b1 and L_bid1c > 0) else np.nan
        rows.append({
            "ticker": t,
            "event_ticker": post["event_ticker"],
            "game_date_pt": post["game_date_pt"],
            "side": s,
            "ask": ask0,
            "bid": bid0,
            "mid": float(post["mid"]),
            "spread": float(post["spread"]),
            "mtt_post": mtt0,
            "n_future_snaps": int(len(future)),
            "min_fut_ask": min_fut_ask,
            "y": y,
            "L_bid": L_bid,
            "L_bid1c": L_bid1c,
            "fill_bid": bool(fill_bid),
            "fill_bid1c": bool(fill_b1),
            "roi_bid": roi_bid,
            "roi_bid1c": roi_b1,
        })
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(SPEC["seed"])
    df_games, part_a = run_part_a()
    settled = load_settlements()
    qtl = load_qtl_totals(settled)
    print(f"Loaded settled={len(settled)}, qtl_pregame_settled_rows={len(qtl)}")

    cbb_all = qtl[qtl["series"] == "KXNCAAMBTOTAL"].copy()
    nba_all = qtl[qtl["series"] == "KXNBATOTAL"].copy()

    # Latest pregame snapshot per (ticker, side) with ask_valid
    def get_latest(df):
        v = df[(df["ask_valid"] == True) & df["ask"].notna() & df["bid"].notna()].copy()
        v = v.sort_values("minutes_to_tip", ascending=True).drop_duplicates(subset=["ticker", "side"], keep="first")
        return v

    cbb_latest = get_latest(cbb_all)
    nba_latest = get_latest(nba_all)

    # Join CBB events to closing lines / spread regimes
    by_day = build_cbb_lookup(df_games)
    ev_map = {}
    for ev in cbb_latest["event_ticker"].unique():
        ev_map[ev] = match_event_to_game(ev, by_day)
    cbb_latest["closing_total"] = cbb_latest["event_ticker"].map(lambda e: ev_map[e]["total"] if ev_map[e] else np.nan)
    cbb_latest["regime"] = cbb_latest["event_ticker"].map(lambda e: ev_map[e]["regime"] if ev_map[e] else "UNMATCHED")

    # Implied sigma on quote_time_log KXNCAAMBTOTAL
    sigma_diag = {
        "qtl_spread_le_005": compute_implied_sigma(cbb_latest, 0.05),
        "qtl_spread_le_015": compute_implied_sigma(cbb_latest, 0.15),
    }

    # Spread & overround diagnostics on KXNCAAMBTOTAL
    tight = cbb_latest[cbb_latest["spread"] <= 0.05].copy()
    wide = cbb_latest[cbb_latest["spread"] <= 0.15].copy()
    nba_tight = nba_latest[nba_latest["spread"] <= 0.05].copy()

    spread_diag = {
        "cbb_total_latest_legs": int(len(cbb_latest)),
        "cbb_events": int(cbb_latest["event_ticker"].nunique()),
        "cbb_dates": int(cbb_latest["game_date_pt"].nunique()),
        "cbb_date_range": [str(cbb_latest["game_date_pt"].min()), str(cbb_latest["game_date_pt"].max())],
        "cbb_matched_events": int(cbb_latest.loc[cbb_latest["regime"] != "UNMATCHED", "event_ticker"].nunique()),
        "cbb_tight_05_35_mean_spread": round(float(tight.loc[(tight["ask"] >= 0.05) & (tight["ask"] <= 0.35), "spread"].mean()), 4),
        "cbb_tight_05_35_mean_overround": round(float(tight.loc[(tight["ask"] >= 0.05) & (tight["ask"] <= 0.35), "overround"].mean()), 4),
        "cbb_wide_05_35_mean_spread": round(float(wide.loc[(wide["ask"] >= 0.05) & (wide["ask"] <= 0.35), "spread"].mean()), 4),
        "cbb_wide_05_35_mean_overround": round(float(wide.loc[(wide["ask"] >= 0.05) & (wide["ask"] <= 0.35), "overround"].mean()), 4),
    }

    # Build Maker panel
    maker_df = build_maker_panel(cbb_all)
    m_05_35 = maker_df[(maker_df["ask"] >= 0.05) & (maker_df["ask"] <= 0.35)]
    m_05_15 = maker_df[(maker_df["ask"] >= 0.05) & (maker_df["ask"] < 0.15)]

    def adv_sel(sub, fill_col):
        f1 = sub[sub[fill_col]]
        f0 = sub[~sub[fill_col]]
        return {
            "n_posted": int(len(sub)),
            "n_filled": int(len(f1)),
            "fill_rate": round(float(len(f1) / len(sub)), 4) if len(sub) else 0.0,
            "hit_filled": round(float(f1["y"].mean()), 4) if len(f1) else None,
            "hit_unfilled": round(float(f0["y"].mean()), 4) if len(f0) else None,
            "adverse_sel_pp": round(float((f1["y"].mean() - f0["y"].mean()) * 100.0), 2) if (len(f1) and len(f0)) else None,
        }

    # Evaluate 24 locked cells
    cells = []
    t_05_35 = tight[(tight["ask"] >= 0.05) & (tight["ask"] <= 0.35)]
    t_05_15 = tight[(tight["ask"] >= 0.05) & (tight["ask"] < 0.15)]
    t_15_25 = tight[(tight["ask"] >= 0.15) & (tight["ask"] < 0.25)]
    t_25_35 = tight[(tight["ask"] >= 0.25) & (tight["ask"] <= 0.35)]
    t_65_95 = tight[(tight["ask"] >= 0.65) & (tight["ask"] <= 0.95)]

    w_05_35 = wide[(wide["ask"] >= 0.05) & (wide["ask"] <= 0.35)]
    w_05_15 = wide[(wide["ask"] >= 0.05) & (wide["ask"] < 0.15)]
    w_65_95 = wide[(wide["ask"] >= 0.65) & (wide["ask"] <= 0.95)]

    cells.append(eval_cell("C1", "CBB_Taker_ROI_05_35_tight", t_05_35, "roi_taker", rng))
    cells.append(eval_cell("C2", "CBB_Taker_ROI_05_15_tight", t_05_15, "roi_taker", rng))
    cells.append(eval_cell("C3", "CBB_Taker_ROI_15_25_tight", t_15_25, "roi_taker", rng))
    cells.append(eval_cell("C4", "CBB_Taker_ROI_25_35_tight", t_25_35, "roi_taker", rng))
    cells.append(eval_cell("C5", "CBB_Taker_ROI_OVER_YES_05_35", t_05_35[t_05_35["side"] == "yes"], "roi_taker", rng))
    cells.append(eval_cell("C6", "CBB_Taker_ROI_UNDER_NO_05_35", t_05_35[t_05_35["side"] == "no"], "roi_taker", rng))
    cells.append(eval_cell("C7", "CBB_Taker_ROI_OVER_YES_05_15", t_05_15[t_05_15["side"] == "yes"], "roi_taker", rng))
    cells.append(eval_cell("C8", "CBB_Taker_ROI_UNDER_NO_05_15", t_05_15[t_05_15["side"] == "no"], "roi_taker", rng))
    cells.append(eval_cell("C9", "CBB_Taker_ROI_CLOSE_05_35", t_05_35[t_05_35["regime"] == "CLOSE"], "roi_taker", rng))
    cells.append(eval_cell("C10", "CBB_Taker_ROI_BLOWOUT_05_35", t_05_35[t_05_35["regime"] == "BLOWOUT"], "roi_taker", rng))
    cells.append(eval_cell("C11", "CBB_Taker_ROI_MIRROR_CHALK_65_95_tight", t_65_95, "roi_taker", rng))

    cells.append(eval_cell("C12", "CBB_Taker_ROI_05_35_wide15", w_05_35, "roi_taker", rng))
    cells.append(eval_cell("C13", "CBB_Taker_ROI_05_15_wide15", w_05_15, "roi_taker", rng))
    cells.append(eval_cell("C14", "CBB_Taker_ROI_MIRROR_CHALK_65_95_wide15", w_65_95, "roi_taker", rng))

    cells.append(eval_cell("C15", "CBB_HitMinusMid_pp_05_35_tight", t_05_35, "hit_minus_mid_pp", rng))
    cells.append(eval_cell("C16", "CBB_HitMinusMid_pp_05_15_tight", t_05_15, "hit_minus_mid_pp", rng))
    cells.append(eval_cell("C17", "CBB_HitMinusMid_pp_OVER_YES_05_35", t_05_35[t_05_35["side"] == "yes"], "hit_minus_mid_pp", rng))
    cells.append(eval_cell("C18", "CBB_HitMinusMid_pp_UNDER_NO_05_35", t_05_35[t_05_35["side"] == "no"], "hit_minus_mid_pp", rng))

    cells.append(eval_cell("C19", "CBB_Maker_BID_ROI_05_35", m_05_35[m_05_35["fill_bid"]], "roi_bid", rng, adv_sel(m_05_35, "fill_bid")))
    cells.append(eval_cell("C20", "CBB_Maker_BID1C_ROI_05_35", m_05_35[m_05_35["fill_bid1c"]], "roi_bid1c", rng, adv_sel(m_05_35, "fill_bid1c")))
    cells.append(eval_cell("C21", "CBB_Maker_BID_ROI_05_15", m_05_15[m_05_15["fill_bid"]], "roi_bid", rng, adv_sel(m_05_15, "fill_bid")))
    cells.append(eval_cell("C22", "CBB_Maker_BID1C_ROI_05_15", m_05_15[m_05_15["fill_bid1c"]], "roi_bid1c", rng, adv_sel(m_05_15, "fill_bid1c")))

    n_05_35 = nba_tight[(nba_tight["ask"] >= 0.05) & (nba_tight["ask"] <= 0.35)]
    cells.append(eval_cell("C23", "NBA_Control_Taker_ROI_05_35_tight", n_05_35, "roi_taker", rng))
    cells.append(eval_cell("C24", "NBA_Control_HitMinusMid_pp_05_35", n_05_35, "hit_minus_mid_pp", rng))

    apply_bh_holm(cells)

    out = {
        "spec": SPEC,
        "spec_sha256": SPEC_SHA256,
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "part_a_oos_dispersion": part_a,
        "sigma_imp_diag": sigma_diag,
        "spread_diag": spread_diag,
        "cells": cells,
    }
    out_path = ROOT / "research" / "strategy_lab" / "exp328_idea389_ncaab_total_tail_convexity_results.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)

    print(f"Wrote {out_path}")
    print("SPEC_SHA256:", SPEC_SHA256)
    print("SIGMA_IMP_DIAG:", json.dumps(sigma_diag))
    print("SPREAD_DIAG:", json.dumps(spread_diag))
    print("\n--- PART A TAIL VS SIGMA 13.14 ---")
    for row in part_a["tail_vs_sigma_13_14"]:
        print(row)
    print("\n--- 24 LOCKED CELLS ---")
    for c in cells:
        print(f"{c['id']:3s} | {c['label']:38s} | n={c['n']:4d} ev={c['n_events']:3d} d={c['n_dates']:2d} | mean={str(c['mean']):>8s} | CI_ev={c['ci_event']} | CI_dt={c['ci_date']} | p={c['p_two']:.4f} BH={c['bh_q']:.4f} Holm={c['holm_p']:.4f}")


if __name__ == "__main__":
    main()
