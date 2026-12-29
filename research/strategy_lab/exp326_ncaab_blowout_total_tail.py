#!/usr/bin/env python3
"""
Exp 326: NCAAB Close-Game Intentional-Foul/OT vs Blowout Garbage-Time Total Right-Tail Asymmetry
Multi-Season Expanding Walk-Forward OOS (2024-2027) & Real Settled Kalshi KXNCAAMBTOTAL Audit (Dec 2-23, 2026).

Paper-only research script. Zero live side effects.
"""

import gzip
import glob
import hashlib
import json
import math
import os
import re
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

SPEC = {
    "exp": 326,
    "title": "NCAAB Close-Game Intentional-Foul/OT vs Blowout Garbage-Time Total Right-Tail Asymmetry",
    "regimes": {
        "CLOSE": "|closing_spread| <= 4.5",
        "MID": "4.5 < |closing_spread| < 14.5",
        "BLOWOUT": "|closing_spread| >= 14.5",
    },
    "oos_seasons": [2025, 2026, 2027],
    "train_rule": "strictly seasons < S (expanding walk-forward)",
    "kalshi_series": "KXNCAAMBTOTAL",
    "kalshi_filters": {
        "hours_to_occ_gt": 0.0,
        "ask_min": 0.70,
        "ask_max": 0.95,
        "max_spread": 0.15,
        "high_alt_under_offset": 10.0,
        "low_alt_over_offset": -10.0,
        "dedup": "latest pre-tip snapshot per (ticker, side)",
    },
    "fee_formula": "ceil(0.07 * P * (1 - P) * 100) / 100",
    "bootstrap_reps": 2000,
    "bootstrap_cluster": "game_id (OOS) / event (Kalshi)",
    "seed": 32620261224,
    "n_cells": 16,
}
SPEC_JSON = json.dumps(SPEC, sort_keys=True)
SPEC_SHA256 = hashlib.sha256(SPEC_JSON.encode()).hexdigest()


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf_approx(p):
    # Acklam's rational approximation for inverse normal CDF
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


def kalshi_taker_fee(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def cluster_boot_mean(values, clusters, n_boot=2000, rng=None):
    """Game/event-clustered bootstrap for mean of values."""
    arr = np.asarray(values, dtype=float)
    cl = np.asarray(clusters)
    n = len(arr)
    if n == 0:
        return {"n": 0, "n_clusters": 0, "mean": None, "ci95": [None, None], "p_two": 1.0}
    uniq, inv = np.unique(cl, return_inverse=True)
    k = len(uniq)
    sums = np.bincount(inv, weights=arr, minlength=k)
    cnts = np.bincount(inv, minlength=k)
    pt = float(arr.mean())
    if k < 2:
        return {"n": int(n), "n_clusters": int(k), "mean": pt, "ci95": [pt, pt], "p_two": 1.0}
    idx = rng.integers(0, k, size=(n_boot, k))
    b_sums = sums[idx].sum(axis=1)
    b_cnts = cnts[idx].sum(axis=1)
    boots = b_sums / np.maximum(b_cnts, 1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le = float(np.mean(boots <= 0.0))
    p_ge = float(np.mean(boots >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return {
        "n": int(n),
        "n_clusters": int(k),
        "mean": pt,
        "ci95": [float(lo), float(hi)],
        "p_two": float(p_two),
    }


def cluster_boot_diff(val_a, cl_a, val_b, cl_b, n_boot=2000, rng=None):
    """Two-sample cluster bootstrap for mean(A) - mean(B)."""
    a = np.asarray(val_a, dtype=float)
    b = np.asarray(val_b, dtype=float)
    if len(a) == 0 or len(b) == 0:
        return {"n_a": len(a), "n_b": len(b), "diff": None, "ci95": [None, None], "p_two": 1.0}
    ua, ia = np.unique(np.asarray(cl_a), return_inverse=True)
    ub, ib = np.unique(np.asarray(cl_b), return_inverse=True)
    ka, kb = len(ua), len(ub)
    sa, ca = np.bincount(ia, weights=a, minlength=ka), np.bincount(ia, minlength=ka)
    sb, cb = np.bincount(ib, weights=b, minlength=kb), np.bincount(ib, minlength=kb)
    pt = float(a.mean() - b.mean())
    if ka < 2 or kb < 2:
        return {"n_a": len(a), "n_b": len(b), "k_a": ka, "k_b": kb, "diff": pt, "ci95": [pt, pt], "p_two": 1.0}
    idx_a = rng.integers(0, ka, size=(n_boot, ka))
    idx_b = rng.integers(0, kb, size=(n_boot, kb))
    ma = sa[idx_a].sum(axis=1) / np.maximum(ca[idx_a].sum(axis=1), 1)
    mb = sb[idx_b].sum(axis=1) / np.maximum(cb[idx_b].sum(axis=1), 1)
    diffs = ma - mb
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    p_le = float(np.mean(diffs <= 0.0))
    p_ge = float(np.mean(diffs >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return {
        "n_a": int(len(a)),
        "n_b": int(len(b)),
        "k_a": int(ka),
        "k_b": int(kb),
        "mean_a": float(a.mean()),
        "mean_b": float(b.mean()),
        "diff": pt,
        "ci95": [float(lo), float(hi)],
        "p_two": float(p_two),
    }


def apply_bh_holm(cells):
    """Apply Benjamini-Hochberg q and Holm-Bonferroni p across list of cell dicts with 'p_two'."""
    m = len(cells)
    order = sorted(range(m), key=lambda i: cells[i]["p_two"])
    # Holm
    holm = [1.0] * m
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, max(prev, (m - rank) * cells[idx]["p_two"]))
        holm[idx] = val
        prev = val
    # BH
    bh = [1.0] * m
    nxt = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(nxt, (m / (rank + 1.0)) * cells[idx]["p_two"])
        bh[idx] = min(1.0, val)
        nxt = bh[idx]
    for i in range(m):
        cells[i]["bh_q"] = float(bh[i])
        cells[i]["holm_p"] = float(holm[i])


def regime_of(abs_spread):
    if abs_spread <= 4.5:
        return "CLOSE"
    elif abs_spread >= 14.5:
        return "BLOWOUT"
    else:
        return "MID"


def run_part_a(rng):
    g = pd.read_parquet("data/cbb/games.parquet")
    cl = pd.read_parquet("data/cbb/closing_lines.parquet")
    df = g.merge(cl[["game_id", "home_spread", "total", "over_odds", "under_odds"]], on="game_id", how="inner")
    df = df[df["final"] == True].copy()
    df = df[df["home_score"].notna() & df["away_score"].notna() & df["home_spread"].notna() & df["total"].notna()].copy()
    df["final_total"] = df["home_score"] + df["away_score"]
    df["r_tot"] = df["final_total"] - df["total"]
    df["abs_spread"] = df["home_spread"].abs()
    df["regime"] = df["abs_spread"].apply(regime_of)
    df["is_ot"] = (df["periods"] > 2).astype(float)

    # Expanding walk-forward OOS for seasons 2025, 2026, 2027
    oos_rows = []
    season_diagnostics = {}
    for s in SPEC["oos_seasons"]:
        tr = df[df["season"] < s]
        te = df[df["season"] == s].copy()
        mu_0 = float(tr["r_tot"].mean())
        sd_0 = float(tr["r_tot"].std(ddof=1))

        # Homoscedastic Gaussian P(R_tot < k)
        for k in [10.0, 15.0, 20.0]:
            te[f"p_gauss_u{int(k)}"] = norm_cdf((k - mu_0) / sd_0)
            te[f"y_u{int(k)}"] = (te["r_tot"] < k).astype(float)
            # Spread-conditioned empirical P(R_tot < k | regime)
            emp_map = {reg: float((tr.loc[tr["regime"] == reg, "r_tot"] < k).mean()) for reg in ["CLOSE", "MID", "BLOWOUT"]}
            te[f"p_cond_u{int(k)}"] = te["regime"].map(emp_map)

        te["y_ge15"] = (te["r_tot"] >= 15.0).astype(float)
        te["y_ge20"] = (te["r_tot"] >= 20.0).astype(float)
        te["y_le_m15"] = (te["r_tot"] <= -15.0).astype(float)

        season_diagnostics[str(s)] = {
            "n_train": int(len(tr)),
            "n_test": int(len(te)),
            "train_mu": round(mu_0, 3),
            "train_sd": round(sd_0, 3),
            "ot_close": round(float(te.loc[te["regime"] == "CLOSE", "is_ot"].mean()), 4),
            "ot_blowout": round(float(te.loc[te["regime"] == "BLOWOUT", "is_ot"].mean()), 4),
            "ge15_close": round(float(te.loc[te["regime"] == "CLOSE", "y_ge15"].mean()), 4),
            "ge15_blowout": round(float(te.loc[te["regime"] == "BLOWOUT", "y_ge15"].mean()), 4),
            "sd_close": round(float(te.loc[te["regime"] == "CLOSE", "r_tot"].std(ddof=1)), 3),
            "sd_blowout": round(float(te.loc[te["regime"] == "BLOWOUT", "r_tot"].std(ddof=1)), 3),
            "skew_close": round(float(te.loc[te["regime"] == "CLOSE", "r_tot"].skew()), 3),
            "skew_blowout": round(float(te.loc[te["regime"] == "BLOWOUT", "r_tot"].skew()), 3),
        }
        oos_rows.append(te)

    oos = pd.concat(oos_rows, ignore_index=True)
    close = oos[oos["regime"] == "CLOSE"]
    blow = oos[oos["regime"] == "BLOWOUT"]
    mid = oos[oos["regime"] == "MID"]

    # Descriptive distribution table
    dist_summary = {}
    for name, sub in [("CLOSE", close), ("MID", mid), ("BLOWOUT", blow), ("ALL", oos)]:
        dist_summary[name] = {
            "n": int(len(sub)),
            "ot_rate": round(float(sub["is_ot"].mean()), 4),
            "mean_r": round(float(sub["r_tot"].mean()), 3),
            "sd_r": round(float(sub["r_tot"].std(ddof=1)), 3),
            "skew_r": round(float(sub["r_tot"].skew()), 3),
            "p_ge15": round(float(sub["y_ge15"].mean()), 4),
            "p_ge20": round(float(sub["y_ge20"].mean()), 4),
            "p_le_m15": round(float(sub["y_le_m15"].mean()), 4),
            "p_reg_ge15": round(float(sub.loc[sub["is_ot"] == 0, "y_ge15"].mean()), 4),
        }

    cells = []
    # C1: OT rate gap (CLOSE - BLOWOUT), in pp
    r1 = cluster_boot_diff(close["is_ot"] * 100.0, close["game_id"], blow["is_ot"] * 100.0, blow["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C1", "part": "OOS", "name": "OT_rate_CLOSE_minus_BLOWOUT_pp", **r1})

    # C2: Right-tail >=+15 gap (CLOSE - BLOWOUT), in pp
    r2 = cluster_boot_diff(close["y_ge15"] * 100.0, close["game_id"], blow["y_ge15"] * 100.0, blow["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C2", "part": "OOS", "name": "RightTail_ge15_CLOSE_minus_BLOWOUT_pp", **r2})

    # C3: Right-tail >=+20 gap (CLOSE - BLOWOUT), in pp
    r3 = cluster_boot_diff(close["y_ge20"] * 100.0, close["game_id"], blow["y_ge20"] * 100.0, blow["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C3", "part": "OOS", "name": "RightTail_ge20_CLOSE_minus_BLOWOUT_pp", **r3})

    # C4: Left-tail <=-15 control gap (CLOSE - BLOWOUT), in pp
    r4 = cluster_boot_diff(close["y_le_m15"] * 100.0, close["game_id"], blow["y_le_m15"] * 100.0, blow["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C4", "part": "OOS", "name": "LeftTail_le_m15_CLOSE_minus_BLOWOUT_pp_CTRL", **r4})

    # C5: BLOWOUT High-Alt UNDER (< +15) vs M_gauss (hit - p_gauss, pp)
    r5 = cluster_boot_mean((blow["y_u15"] - blow["p_gauss_u15"]) * 100.0, blow["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C5", "part": "OOS", "name": "BLOWOUT_Under_p15_vs_Gauss_pp", **r5})

    # C6: CLOSE High-Alt UNDER (< +15) vs M_gauss (hit - p_gauss, pp)
    r6 = cluster_boot_mean((close["y_u15"] - close["p_gauss_u15"]) * 100.0, close["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C6", "part": "OOS", "name": "CLOSE_Under_p15_vs_Gauss_pp", **r6})

    # C7: BLOWOUT High-Alt UNDER (< +20) vs M_gauss (hit - p_gauss, pp)
    r7 = cluster_boot_mean((blow["y_u20"] - blow["p_gauss_u20"]) * 100.0, blow["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C7", "part": "OOS", "name": "BLOWOUT_Under_p20_vs_Gauss_pp", **r7})

    # C8: OOS Brier improvement (Brier_gauss - Brier_cond) averaged across {+10, +15, +20} per game (x1000)
    b_diff = (
        ((oos["y_u10"] - oos["p_gauss_u10"])**2 - (oos["y_u10"] - oos["p_cond_u10"])**2)
        + ((oos["y_u15"] - oos["p_gauss_u15"])**2 - (oos["y_u15"] - oos["p_cond_u15"])**2)
        + ((oos["y_u20"] - oos["p_gauss_u20"])**2 - (oos["y_u20"] - oos["p_cond_u20"])**2)
    ) / 3.0 * 1000.0
    r8 = cluster_boot_mean(b_diff, oos["game_id"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C8", "part": "OOS", "name": "OOS_Brier_Gain_Mcond_vs_Mgauss_x1000", **r8})

    return df, oos, dist_summary, season_diagnostics, cells


def norm_tok(s):
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def build_cbb_lookup(df_games):
    """Index Dec 2026 CBB games by (date_str) for matching Kalshi KXNCAAMBTOTAL event codes."""
    dec = df_games[df_games["game_day"] >= "2026-11-30"].copy()
    by_day = defaultdict(list)
    for _, row in dec.iterrows():
        d = str(row["game_day"])[:10]
        by_day[d].append({
            "game_id": row["game_id"],
            "game_day": d,
            "away_abbr": norm_tok(row["away_abbr"]),
            "home_abbr": norm_tok(row["home_abbr"]),
            "away_name": norm_tok(row["away_name"]),
            "home_name": norm_tok(row["home_name"]),
            "home_spread": float(row["home_spread"]),
            "abs_spread": float(abs(row["home_spread"])),
            "total": float(row["total"]),
            "final_total": float(row["final_total"]),
            "is_ot": float(row["is_ot"]),
            "regime": row["regime"],
        })
    return by_day


MONTH_MAP = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}


def parse_event_date_teams(event_ticker):
    # e.g. KXNCAAMBTOTAL-26DEC02UNLVSF -> date=2026-12-02, code=UNLVSF
    parts = event_ticker.split("-")
    if len(parts) < 2:
        return None, None
    seg = parts[1]
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})(.+)$", seg)
    if not m:
        return None, None
    yy, mon, dd, code = m.groups()
    if mon not in MONTH_MAP:
        return None, None
    return f"20{yy}-{MONTH_MAP[mon]}-{dd}", code


def match_event_to_game(event_ticker, by_day):
    d_str, code = parse_event_date_teams(event_ticker)
    if not d_str or not code:
        return None
    # Check d_str, and +-1 day for UTC/PT boundary
    dt = pd.Timestamp(d_str)
    cand_days = [d_str, (dt - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), (dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")]
    # Pass 1: exact away_abbr + home_abbr == code
    for cd in cand_days:
        for g in by_day.get(cd, []):
            if g["away_abbr"] + g["home_abbr"] == code or g["home_abbr"] + g["away_abbr"] == code:
                return g
    # Pass 2: both abbrs appear in order as prefix/suffix or substrings covering code
    for cd in cand_days:
        for g in by_day.get(cd, []):
            a, h = g["away_abbr"], g["home_abbr"]
            if a and h and len(a) >= 2 and len(h) >= 2:
                if (code.startswith(a[:3]) and code.endswith(h[:3])) or (code.startswith(a) and code.endswith(h)):
                    return g
    # Pass 3: prefix of away_name + prefix of home_name
    for cd in cand_days:
        for g in by_day.get(cd, []):
            a, h = g["away_name"], g["home_name"]
            if len(a) >= 3 and len(h) >= 3:
                for la in range(2, min(7, len(code) - 1)):
                    p1, p2 = code[:la], code[la:]
                    if len(p2) >= 2 and ((a.startswith(p1) and h.startswith(p2)) or (g["away_abbr"] == p1 and h.startswith(p2)) or (a.startswith(p1) and g["home_abbr"] == p2)):
                        return g
    return None


def run_part_b(df_games, rng):
    # Load finalized settlements
    settled = {}
    with open("research/strategy_lab/chalk_capture/data/settled.jsonl") as f:
        for line in f:
            d = json.loads(line)
            t = d.get("ticker", "")
            if not t.startswith("KXNCAAMBTOTAL-"):
                continue
            res = str(d.get("result", "")).lower()
            if res in ("yes", "no"):
                settled[t] = res

    # Load all pre-tip snapshots, keeping latest pre-tip (min hours_to_occ > 0) per (ticker, side)
    latest = {}
    snap_files = sorted(glob.glob("research/strategy_lab/chalk_capture/data/snap_2026-12-*.jsonl.gz"))
    for sf in snap_files:
        with gzip.open(sf, "rt") as f:
            for line in f:
                d = json.loads(line)
                t = d.get("ticker", "")
                if not t.startswith("KXNCAAMBTOTAL-"):
                    continue
                if t not in settled:
                    continue
                hto = d.get("hours_to_occ")
                if hto is None or hto <= 0.0:
                    continue
                side = str(d.get("side", "")).lower()
                if side not in ("yes", "no"):
                    continue
                ask = d.get("ask")
                bid = d.get("bid")
                strike = d.get("strike")
                if ask is None or strike is None:
                    continue
                key = (t, side)
                prev = latest.get(key)
                if prev is None or hto < prev["hours_to_occ"]:
                    latest[key] = {
                        "ticker": t,
                        "event": d.get("event", "-".join(t.split("-")[:2])),
                        "pt_date": d.get("pt_date"),
                        "side": side,
                        "ask": float(ask),
                        "bid": float(bid) if bid is not None else None,
                        "spread": float(d.get("spread")) if d.get("spread") is not None else None,
                        "hours_to_occ": float(hto),
                        "strike": float(strike),
                        "result": settled[t],
                    }

    by_day = build_cbb_lookup(df_games)
    event_cache = {}
    rows = []
    unmatched_events = set()
    matched_events = set()

    for (t, side), rec in latest.items():
        ev = rec["event"]
        if ev not in event_cache:
            event_cache[ev] = match_event_to_game(ev, by_day)
        g = event_cache[ev]
        if g is None:
            unmatched_events.add(ev)
            continue
        matched_events.add(ev)
        y = 1.0 if rec["result"] == side else 0.0
        ask = rec["ask"]
        fee = kalshi_taker_fee(ask)
        roi = (y - ask - fee) / (ask + fee) * 100.0
        edge_pp = (y - ask) * 100.0
        mid = 0.5 * (rec["bid"] + ask) if rec["bid"] is not None else ask
        rows.append({
            **rec,
            "game_id": g["game_id"],
            "game_day": g["game_day"],
            "closing_total": g["total"],
            "abs_spread": g["abs_spread"],
            "regime": g["regime"],
            "offset": rec["strike"] - g["total"],
            "y": y,
            "fee": fee,
            "roi": roi,
            "edge_pp": edge_pp,
            "mid": mid,
        })

    kdf = pd.DataFrame(rows)
    # Apply preregistered ask & spread filter
    f = kdf[(kdf["ask"] >= 0.70) & (kdf["ask"] <= 0.95) & (kdf["spread"].notna()) & (kdf["spread"] <= 0.15)].copy()

    hi_no = f[(f["side"] == "no") & (f["offset"] >= 10.0)]
    lo_yes = f[(f["side"] == "yes") & (f["offset"] <= -10.0)]

    blow_hi_no = hi_no[hi_no["regime"] == "BLOWOUT"]
    close_hi_no = hi_no[hi_no["regime"] == "CLOSE"]
    mid_hi_no = hi_no[hi_no["regime"] == "MID"]
    blow_lo_yes = lo_yes[lo_yes["regime"] == "BLOWOUT"]
    close_lo_yes = lo_yes[lo_yes["regime"] == "CLOSE"]

    # Implied sigma per matched event from all pre-tip quotes (spread <= 0.15, mid in [0.05, 0.95])
    # For side == 'yes': P(Total > strike) = mid => z = Phi^{-1}(1 - mid) = (strike - closing_total) / sigma
    # For side == 'no': P(Total < strike) = mid => z = Phi^{-1}(mid) = (strike - closing_total) / sigma
    sig_rows = []
    q_ok = kdf[(kdf["spread"].notna()) & (kdf["spread"] <= 0.15) & (kdf["mid"] >= 0.05) & (kdf["mid"] <= 0.95)].copy()
    for ev, grp in q_ok.groupby("event"):
        zs = []
        offs = []
        for _, r in grp.iterrows():
            p_under = r["mid"] if r["side"] == "no" else (1.0 - r["mid"])
            if 0.05 <= p_under <= 0.95 and abs(r["offset"]) >= 3.0:
                z = norm_ppf_approx(p_under)
                if abs(z) >= 0.25 and (r["offset"] * z) > 0:
                    zs.append(z)
                    offs.append(r["offset"])
        if len(zs) >= 2:
            # OLS through origin: offset = sigma * z => sigma = sum(z*off)/sum(z^2)
            z_arr, o_arr = np.array(zs), np.array(offs)
            sig = float(np.dot(z_arr, o_arr) / np.dot(z_arr, z_arr))
            if 4.0 <= sig <= 30.0:
                sig_rows.append({
                    "event": ev,
                    "regime": grp["regime"].iloc[0],
                    "abs_spread": float(grp["abs_spread"].iloc[0]),
                    "sigma_imp": sig,
                    "n_rungs": len(zs),
                })
    sig_df = pd.DataFrame(sig_rows)

    cells = []
    # C9: BLOWOUT_HIGH_UNDER_NO Taker ROI
    r9 = cluster_boot_mean(blow_hi_no["roi"], blow_hi_no["event"], SPEC["bootstrap_reps"], rng)
    r9["hit"] = round(float(blow_hi_no["y"].mean()), 4) if len(blow_hi_no) else None
    r9["mean_ask"] = round(float(blow_hi_no["ask"].mean()), 4) if len(blow_hi_no) else None
    r9["n_dates"] = int(blow_hi_no["game_day"].nunique()) if len(blow_hi_no) else 0
    cells.append({"id": "C9", "part": "KALSHI", "name": "BLOWOUT_HighUnder_NO_TakerROI_pct", **r9})

    # C10: CLOSE_HIGH_UNDER_NO Taker ROI
    r10 = cluster_boot_mean(close_hi_no["roi"], close_hi_no["event"], SPEC["bootstrap_reps"], rng)
    r10["hit"] = round(float(close_hi_no["y"].mean()), 4) if len(close_hi_no) else None
    r10["mean_ask"] = round(float(close_hi_no["ask"].mean()), 4) if len(close_hi_no) else None
    r10["n_dates"] = int(close_hi_no["game_day"].nunique()) if len(close_hi_no) else 0
    cells.append({"id": "C10", "part": "KALSHI", "name": "CLOSE_HighUnder_NO_TakerROI_pct", **r10})

    # C11: MID_HIGH_UNDER_NO Taker ROI
    r11 = cluster_boot_mean(mid_hi_no["roi"], mid_hi_no["event"], SPEC["bootstrap_reps"], rng)
    r11["hit"] = round(float(mid_hi_no["y"].mean()), 4) if len(mid_hi_no) else None
    r11["mean_ask"] = round(float(mid_hi_no["ask"].mean()), 4) if len(mid_hi_no) else None
    r11["n_dates"] = int(mid_hi_no["game_day"].nunique()) if len(mid_hi_no) else 0
    cells.append({"id": "C11", "part": "KALSHI", "name": "MID_HighUnder_NO_TakerROI_pct", **r11})

    # C12: Contrast BLOWOUT - CLOSE High-Alt UNDER NO (hit - ask, pp)
    r12 = cluster_boot_diff(blow_hi_no["edge_pp"], blow_hi_no["event"], close_hi_no["edge_pp"], close_hi_no["event"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C12", "part": "KALSHI", "name": "BLOWOUT_minus_CLOSE_HighUnder_NO_hit_minus_ask_pp", **r12})

    # C13: Contrast BLOWOUT - CLOSE High-Alt UNDER NO (Taker ROI, pp)
    r13 = cluster_boot_diff(blow_hi_no["roi"], blow_hi_no["event"], close_hi_no["roi"], close_hi_no["event"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C13", "part": "KALSHI", "name": "BLOWOUT_minus_CLOSE_HighUnder_NO_TakerROI_pp", **r13})

    # C14: BLOWOUT_LOW_OVER_YES Taker ROI (left-tail control)
    r14 = cluster_boot_mean(blow_lo_yes["roi"], blow_lo_yes["event"], SPEC["bootstrap_reps"], rng)
    r14["hit"] = round(float(blow_lo_yes["y"].mean()), 4) if len(blow_lo_yes) else None
    r14["mean_ask"] = round(float(blow_lo_yes["ask"].mean()), 4) if len(blow_lo_yes) else None
    r14["n_dates"] = int(blow_lo_yes["game_day"].nunique()) if len(blow_lo_yes) else 0
    cells.append({"id": "C14", "part": "KALSHI", "name": "BLOWOUT_LowOver_YES_TakerROI_pct_CTRL", **r14})

    # C15: CLOSE_LOW_OVER_YES Taker ROI (left-tail control)
    r15 = cluster_boot_mean(close_lo_yes["roi"], close_lo_yes["event"], SPEC["bootstrap_reps"], rng)
    r15["hit"] = round(float(close_lo_yes["y"].mean()), 4) if len(close_lo_yes) else None
    r15["mean_ask"] = round(float(close_lo_yes["ask"].mean()), 4) if len(close_lo_yes) else None
    r15["n_dates"] = int(close_lo_yes["game_day"].nunique()) if len(close_lo_yes) else 0
    cells.append({"id": "C15", "part": "KALSHI", "name": "CLOSE_LowOver_YES_TakerROI_pct_CTRL", **r15})

    # C16: Kalshi implied sigma gap (CLOSE - BLOWOUT)
    sc = sig_df[sig_df["regime"] == "CLOSE"]
    sb = sig_df[sig_df["regime"] == "BLOWOUT"]
    r16 = cluster_boot_diff(sc["sigma_imp"], sc["event"], sb["sigma_imp"], sb["event"], SPEC["bootstrap_reps"], rng)
    cells.append({"id": "C16", "part": "KALSHI", "name": "Kalshi_ImpliedSigma_CLOSE_minus_BLOWOUT", **r16})

    kalshi_meta = {
        "snap_files": len(snap_files),
        "settled_tickers": len(settled),
        "pretip_unique_ticker_sides": len(latest),
        "matched_events": len(matched_events),
        "unmatched_events": len(unmatched_events),
        "match_rate": round(len(matched_events) / max(1, len(matched_events) + len(unmatched_events)), 4),
        "filtered_legs_total": int(len(f)),
        "filtered_dates": int(f["game_day"].nunique()),
        "date_min": str(f["game_day"].min()) if len(f) else None,
        "date_max": str(f["game_day"].max()) if len(f) else None,
        "sigma_imp_by_regime": {
            reg: {
                "n_events": int((sig_df["regime"] == reg).sum()),
                "mean_sigma": round(float(sig_df.loc[sig_df["regime"] == reg, "sigma_imp"].mean()), 3) if (sig_df["regime"] == reg).any() else None,
            }
            for reg in ["CLOSE", "MID", "BLOWOUT"]
        },
    }
    return kalshi_meta, cells


def main():
    print(f"EXP 326 SPEC_SHA256={SPEC_SHA256}")
    rng = np.random.default_rng(SPEC["seed"])
    df_games, oos, dist_summary, season_diag, cells_a = run_part_a(rng)
    kalshi_meta, cells_b = run_part_b(df_games, rng)

    all_cells = cells_a + cells_b
    apply_bh_holm(all_cells)

    out = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "spec": SPEC,
        "spec_sha256": SPEC_SHA256,
        "oos_dist_summary": dist_summary,
        "oos_by_season": season_diag,
        "kalshi_meta": kalshi_meta,
        "cells": all_cells,
    }
    out_path = "research/strategy_lab/exp326_ncaab_blowout_total_tail_results.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)

    print("=== OOS DISTRIBUTION SUMMARY (2025-2027) ===")
    for k, v in dist_summary.items():
        print(f"  {k:8s}: {v}")
    print("=== KALSHI META ===")
    print(" ", json.dumps(kalshi_meta))
    print("=== 16 PREREGISTERED CELLS (BH q & Holm p across all 16) ===")
    for c in all_cells:
        val = c.get("mean") if "mean" in c else c.get("diff")
        ci = c.get("ci95")
        n_str = f"n={c.get('n', c.get('n_a'))}" + (f"/{c.get('n_b')}" if "n_b" in c else "")
        extra = ""
        if "hit" in c and c["hit"] is not None:
            extra = f" hit={c['hit']:.4f} ask={c['mean_ask']:.4f} d={c['n_dates']}"
        print(f"  {c['id']:3s} [{c['part']:6s}] {c['name']:48s} | {n_str:11s} | est={val:+.3f} CI95=[{ci[0]:+.3f}, {ci[1]:+.3f}] p={c['p_two']:.4f} BHq={c['bh_q']:.4f} Holm={c['holm_p']:.4f}{extra}")
    print(f"WROTE {out_path}")


if __name__ == "__main__":
    main()
