#!/usr/bin/env python3
"""
XRES-041: Empirical-Bayes Sport/Market Segment Specialization &
Half-Kelly Drawdown-Guarded Sizing Walk-Forward Audit.

Research only. Read-only derived parquet inputs. No DB writes, no live calls,
no bets, no git writes. New outputs only inside research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

OUT_MD = HERE / "xres041_segment_specialization_and_kelly_concentration.md"
OUT_JSON = HERE / "xres041_segment_specialization_and_kelly_concentration.json"

HIST_OOS = HERE / "slq064_work" / "hist_oos.parquet"
HIST_NBA = HERE / "slq054_work" / "hist_nba_oos.parquet"
F3_PANEL = HERE / "xres037_work" / "panel_entries.parquet"
F3_AUDIT = HERE / "fbq404_work" / "f3_audit.parquet"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"

# Guardrail: never overwrite git-tracked reports.
def check_not_tracked(path: Path) -> None:
    r = subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(path)],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if r.returncode == 0:
        raise SystemExit(f"REFUSING to overwrite git-tracked report: {path}")


check_not_tracked(OUT_MD)
check_not_tracked(OUT_JSON)

# ---------------------------------------------------------------------------
# Constants / spec
# ---------------------------------------------------------------------------
FEE_TAKER_RATE = 0.07
FEE_MAKER_RATE = 0.0175
START_BANKROLL = 10000.0
FLAT_STAKE = 100.0
DAILY_BUDGET_FRAC = 0.50
PER_LEG_KELLY_CAP = 0.05
PER_GID_CAP = 0.05
DAILY_LOSS_LIMIT = -0.03
MIN_NET_EDGE_FEE = 0.01
SPREAD_CAP = 0.05
N0_GRID = [50, 100, 250]
PRIMARY_N0 = 100

# Maker assumptions: fill rates from maker_fill_simulator on shadow_sim.
# adverse haircut is conservatively at the upper end of mandated -0.81pp..-2.19pp.
MAKER_FILL_BID = 0.12613875262789068
MAKER_FILL_BID1C = 0.2510761838021824
MAKER_AS_BID = 0.0219
MAKER_AS_BID1C = 0.0081

REGIMES = {
    "taker_slip0": dict(kind="taker", slip=0.00, fee_rate=FEE_TAKER_RATE, fill_prob=1.0),
    "taker_slip1": dict(kind="taker", slip=0.01, fee_rate=FEE_TAKER_RATE, fill_prob=1.0),
    "taker_slip2": dict(kind="taker", slip=0.02, fee_rate=FEE_TAKER_RATE, fill_prob=1.0),
    "maker_bid": dict(kind="maker", limit="bid", fee_rate=FEE_MAKER_RATE,
                      fill_prob=MAKER_FILL_BID, adverse=MAKER_AS_BID),
    "maker_bid1c_sens": dict(kind="maker", limit="bid1c", fee_rate=FEE_MAKER_RATE,
                             fill_prob=MAKER_FILL_BID1C, adverse=MAKER_AS_BID1C),
}

VARIANTS = [
    "B0_flat_equal_dollar",
    "B1_global_kelly_025",
    "B1_global_kelly_050",
    "V1_seg_half_kelly_N50",
    "V1_seg_half_kelly_N100",
    "V1_seg_half_kelly_N250",
    "V2_seg_half_kelly_5gate_N50",
    "V2_seg_half_kelly_5gate_N100",
    "V2_seg_half_kelly_5gate_N250",
]


def kalshi_fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def map_segment(sport: str, market: str) -> str:
    s = str(sport).upper()
    m = str(market).lower()
    if s == "NBA":
        mp = {
            "pts": "player_points", "prop_points": "player_points",
            "reb": "player_rebounds", "prop_rebounds": "player_rebounds",
            "ast": "player_assists", "prop_assists": "player_assists",
            "tpm": "player_threes", "prop_threes": "player_threes",
        }
        return f"NBA|{mp.get(m, m)}"
    if s == "NFL":
        return f"NFL|{m}"
    if s == "NHL":
        if m in ("player_points", "prop_points"):
            return "NHL|player_points"
        return f"NHL|{m}"
    if s == "NCAAB":
        return f"NCAAB|{m}"
    return f"{s}|{m}"


# ---------------------------------------------------------------------------
# 1. Load real-vig historical panels + real-Kalshi F3 panel
# ---------------------------------------------------------------------------
con = duckdb.connect()

q_hist = f"""
WITH b AS (
  SELECT date, season, sport, market, gid, p_meta, ask_y, fair_y, hit_y, ask_n
  FROM read_parquet('{HIST_OOS}')
)
SELECT date, season, sport, market, gid, p_meta AS p, ask_y AS ask,
       fair_y AS fair, hit_y AS hit, 'yes' AS side, 'hist_slq064' AS source
FROM b
UNION ALL
SELECT date, season, sport, market, gid, 1.0 - p_meta AS p, ask_n AS ask,
       1.0 - fair_y AS fair, 1.0 - hit_y AS hit, 'no' AS side, 'hist_slq064' AS source
FROM b
"""
h = con.execute(q_hist).fetchdf()
h["stat_raw"] = h["market"]

nba = con.execute(f"""
SELECT date, season, sport, stat AS market, gid, p_yes AS p, ask, fair, hit,
       'yes' AS side, 'hist_slq054_nba' AS source
FROM read_parquet('{HIST_NBA}')
""").fetchdf()
nba["stat_raw"] = nba["market"]

f3 = con.execute(f"""
SELECT slate_et AS date, '2026-27' AS season, sport, market_type AS market,
       gid, model_p AS p, ask, mid AS fair, hit, side, 'f3_dec2026_panel' AS source,
       bid, spread, fut_min_ask, mid_close, ticker
FROM read_parquet('{F3_PANEL}')
WHERE horizon_min = 60 AND model_p IS NOT NULL
""").fetchdf()
f3["stat_raw"] = f3["market"]
f3["bid_raw"] = f3["bid"]
f3["spread_raw"] = f3["spread"]
f3["fut_min_ask_raw"] = f3["fut_min_ask"]
f3["mid_close_raw"] = f3["mid_close"]
f3["ticker_raw"] = f3["ticker"]

for df in (h, nba, f3):
    for c in ["p", "ask", "fair", "hit"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df.dropna(subset=["p", "ask", "fair", "hit"], inplace=True)

h_valid = h[(h.p > 0) & (h.p < 1) & (h.ask > 0) & (h.ask < 1) &
            (h.fair > 0) & (h.fair < 1) & (h.hit.isin([0, 1]))].copy()
nba_valid = nba[(nba.p > 0) & (nba.p < 1) & (nba.ask > 0) & (nba.ask < 1) &
                (nba.fair > 0) & (nba.fair < 1) & (nba.hit.isin([0, 1]))].copy()
f3_valid = f3[(f3.p > 0) & (f3.p < 1) & (f3.ask > 0) & (f3.ask < 1) &
              (f3.fair > 0) & (f3.fair < 1) & (f3.hit.isin([0, 1]))].copy()

for df in (h_valid, nba_valid, f3_valid):
    df["seg"] = [map_segment(a, b) for a, b in zip(df["sport"], df["market"])]

# Historical bid proxy from no-vig fair and ask (half-spread symmetric proxy).
# F3 uses real Kalshi bid/spread/future-min-ask/mid-close.
def attach_exec_fields(df: pd.DataFrame, is_f3: bool) -> pd.DataFrame:
    df = df.copy()
    if is_f3:
        df["bid_px"] = pd.to_numeric(df["bid_raw"], errors="coerce")
        df["spread_px"] = pd.to_numeric(df["spread_raw"], errors="coerce")
        df["fut_min_ask"] = pd.to_numeric(df["fut_min_ask_raw"], errors="coerce")
        df["mid_close"] = pd.to_numeric(df["mid_close_raw"], errors="coerce")
    else:
        df["bid_px"] = 2.0 * df["fair"] - df["ask"]
        df["spread_px"] = 2.0 * (df["ask"] - df["fair"])
        df["fut_min_ask"] = np.nan
        df["mid_close"] = np.nan
    # Valid cent-tick bid proxy clipped below ask.
    df["bid_px"] = np.clip(df["bid_px"], 0.01, np.maximum(0.01, df["ask"] - 0.01))
    # F3 uses actual quoted spread when available; otherwise ask-bid.
    spread_alt = np.maximum(0.0, df["ask"] - df["bid_px"])
    df["spread_px"] = np.where(
        df["spread_px"].notna() & (df["spread_px"] >= 0),
        df["spread_px"], spread_alt,
    )
    df["spread_px"] = np.clip(df["spread_px"].astype(float), 0.0, 1.0)
    return df


h_valid = attach_exec_fields(h_valid, False)
nba_valid = attach_exec_fields(nba_valid, False)
f3_valid = attach_exec_fields(f3_valid, True)
f3_valid["model_pos"] = (f3_valid["p"] > f3_valid["ask"] + 1e-12).astype(int)

COLS = ["date", "season", "sport", "seg", "gid", "side", "source", "p", "ask",
        "fair", "hit", "bid_px", "spread_px", "fut_min_ask", "mid_close"]
h_valid["is_f3"] = False
nba_valid["is_f3"] = False
f3_valid["is_f3"] = True
cand = pd.concat([h_valid[COLS + ["is_f3"]], nba_valid[COLS + ["is_f3"]],
                  f3_valid[COLS + ["is_f3"]]], ignore_index=True)

# Fold assignment: monthly historical folds + final F3 Dec-2026 fold.
cand["fold"] = np.where(cand["is_f3"], "F3_2026-12", cand["date"].astype(str).str[:7])
hist_months = sorted(cand.loc[~cand.is_f3, "fold"].unique().tolist())
folds_all = hist_months + ["F3_2026-12"]
fold_order = {f: i for i, f in enumerate(folds_all)}
cand["fold_order"] = cand["fold"].map(fold_order).astype(int)
WARMUP_FOLDS = folds_all[:2]  # 2024-10, 2024-11: train only
OOS_FOLDS = folds_all[2:]     # 13 historical months + F3 Dec-2026
cand["model_pos"] = (cand["p"] > cand["ask"] + 1e-12).astype(int)
cand["clv_proxy"] = cand["p"] - cand["fair"]

SEGMENTS = sorted(cand["seg"].unique().tolist())

# F3 coverage cross-check (real Kalshi panel + fbq404 audit).
f3_audit_cov = con.execute(f"""
SELECT COUNT(DISTINCT slate_date) AS dates, COUNT(*) AS side_rows,
       COUNT(DISTINCT ticker) AS legs, COUNT(model_p) AS model_p_rows
FROM read_parquet('{F3_AUDIT}')
""").fetchdf().to_dict(orient="records")[0]
panel_cov = con.execute(f"""
SELECT COUNT(DISTINCT slate_et) AS dates, COUNT(*) AS side_rows,
       COUNT(DISTINCT ticker) AS legs, COUNT(model_p) AS model_p_rows
FROM read_parquet('{F3_PANEL}') WHERE horizon_min = 60
""").fetchdf().to_dict(orient="records")[0]
con.close()

# ---------------------------------------------------------------------------
# 2. Mandatory empirical maker adverse-selection simulation (guardrail 3)
# ---------------------------------------------------------------------------
spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM_PY)
mfs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mfs)

sdf = mfs.standardize_shadow_cache(SHADOW_SIM)
maker_cells = {}
for label, lo, hi in [("ALL", 0.0, 1.0001), ("35-65", 0.35, 0.65),
                      ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]:
    d = sdf[(sdf["ask"] >= lo) & (sdf["ask"] < hi)]
    if len(d) == 0:
        continue
    for variant, lim, fil in [("bid", "L_bid", "fill_bid"),
                              ("bid1c", "L_1c", "fill_1c")]:
        r = mfs.cell_stats(d, lim, fil, B=200, seed=41, include_date=True)
        if r is None:
            continue
        key = f"{label}|{variant}"
        maker_cells[key] = {
            "n": r["point"]["n"], "n_fill": r["point"]["n_fill"],
            "fill_rate": r["point"]["fill_rate"],
            "y_all": r["point"]["y_all"], "y_fill": r["point"]["y_fill"],
            "adverse_vs_all_pp": 100.0 * r["point"]["adverse_vs_all"],
            "adverse_vs_unfilled_pp": 100.0 * r["point"]["adverse_vs_unfilled"],
            "roi_fill_ceil": r["point"]["roi_fill_ceil"],
            "roi_fill_ceil_07": r["point"]["roi_fill_ceil_07"],
            "p_roi_fill_pos": r.get("ci_gid", {}).get("p_roi_fill_pos"),
        }

maker_sim_summary = {
    "input": str(SHADOW_SIM.relative_to(ROOT)),
    "tool": str(MAKER_SIM_PY.relative_to(ROOT)),
    "n_rows": int(len(sdf)),
    "n_et_dates": int(sdf["slate_date"].nunique()) if "slate_date" in sdf else None,
    "et_dates": sorted(sdf["slate_date"].astype(str).unique().tolist())
                if "slate_date" in sdf else [],
    "coverage_gate_15plus": bool(("slate_date" in sdf) and sdf["slate_date"].nunique() >= 15),
    "coverage_note": "shadow_sim.parquet covers fewer than 15 ET dates; used as mandated "
                     "fill / adverse-selection diagnostic; F3 panel is real-Kalshi multi-date.",
    "cells": maker_cells,
    "pricing_assumptions_used": {
        "maker_bid": {"fill_prob": MAKER_FILL_BID,
                      "adverse_selection_haircut_pp": 100 * MAKER_AS_BID},
        "maker_bid1c_sensitivity": {"fill_prob": MAKER_FILL_BID1C,
                                    "adverse_selection_haircut_pp": 100 * MAKER_AS_BID1C},
        "mandated_as_range_pp": [-2.19, -0.81],
        "note": "Maker fills are expected-fill weighted; adverse selection is added "
                "to effective entry price. F3 real future-min-ask fill checks are reported "
                "separately in coverage.",
    },
    "f3_real_fill_check": {
        "n_h60_model_p": int(len(f3_valid)),
        "fill_bid_rate": float(np.mean(f3_valid["fut_min_ask"] <= f3_valid["bid_px"]))
                         if f3_valid["fut_min_ask"].notna().any() else None,
        "fill_bid1c_rate": float(np.mean(
            f3_valid["fut_min_ask"] <= np.minimum(f3_valid["bid_px"] + 0.01,
                                                   f3_valid["ask"] - 0.01)))
            if f3_valid["fut_min_ask"].notna().any() else None,
        "mean_mid_close_minus_ask_f3_pos": float(
            (f3_valid.loc[f3_valid["model_pos"] == 1, "mid_close"] -
             f3_valid.loc[f3_valid["model_pos"] == 1, "ask"]).mean())
            if (f3_valid["model_pos"] == 1).any() else None,
    },
}

# ---------------------------------------------------------------------------
# 3. Per-fold, per-regime empirical-Bayes segment prior statistics
# ---------------------------------------------------------------------------
seg_stats = {}       # [regime][fold][N0][seg] -> dict
seg_stat_table = []  # flat rows (for JSON / report)
regime_arrays = {}   # cached execution / return arrays across cand rows

for rname, rc in REGIMES.items():
    if rc["kind"] == "taker":
        exec_price = np.clip(cand["ask"].to_numpy(float) + rc["slip"], 0.01, 0.99)
        fee = kalshi_fee_ceil(exec_price, rc["fee_rate"])
        # adverse = 0
        cost_eff = exec_price + fee
    else:
        bid = cand["bid_px"].to_numpy(float)
        if rc["limit"] == "bid":
            lim = bid
        else:
            lim = np.minimum(bid + 0.01, np.maximum(0.01, cand["ask"].to_numpy(float) - 0.01))
        fee = kalshi_fee_ceil(lim, rc["fee_rate"])
        exec_price = lim + rc["adverse"]
        cost_eff = exec_price + fee
    hit = cand["hit"].to_numpy(float)
    p_arr = cand["p"].to_numpy(float)
    ret = (hit - cost_eff) / cost_eff
    raw_edge = np.maximum(0.0, p_arr - exec_price)
    f_full = np.where(exec_price < 0.999, raw_edge / np.maximum(1e-6, 1.0 - exec_price), 0.0)
    net_edge_fee = p_arr - cost_eff
    regime_arrays[rname] = dict(
        exec_price=exec_price, fee=fee, cost_eff=cost_eff, ret=ret,
        raw_edge=raw_edge, f_full=f_full, net_edge_fee=net_edge_fee,
        fill_prob=rc["fill_prob"],
    )

    # Build prior stats for each OOS fold from strictly earlier folds.
    ss = {}
    for fold in OOS_FOLDS:
        fo = fold_order[fold]
        prior_mask = (cand["fold_order"].to_numpy() < fo)
        pos_mask = prior_mask & (cand["model_pos"].to_numpy() == 1)
        # Per segment sufficient statistics.
        dfp = pd.DataFrame({
            "seg": cand.loc[pos_mask, "seg"].to_numpy(),
            "ret": ret[pos_mask],
            "clv": cand.loc[pos_mask, "clv_proxy"].to_numpy(float),
        })
        pos_agg = dfp.groupby("seg").agg(n_pos=("ret", "size"), sum_ret=("ret", "sum"),
                                         sum_clv=("clv", "sum")).to_dict(orient="index")
        dfa = pd.DataFrame({
            "seg": cand.loc[prior_mask, "seg"].to_numpy(),
            "p": p_arr[prior_mask],
            "fair": cand.loc[prior_mask, "fair"].to_numpy(float),
            "hit": hit[prior_mask],
        })
        dfa["sq_p"] = (dfa["p"] - dfa["hit"]) ** 2
        dfa["sq_f"] = (dfa["fair"] - dfa["hit"]) ** 2
        all_agg = dfa.groupby("seg").agg(n_all=("hit", "size"), sq_p=("sq_p", "sum"),
                                         sq_f=("sq_f", "sum")).to_dict(orient="index")
        ss[fold] = {n0: {} for n0 in N0_GRID}
        for seg in SEGMENTS:
            pa = pos_agg.get(seg, {"n_pos": 0, "sum_ret": 0.0, "sum_clv": 0.0})
            aa = all_agg.get(seg, {"n_all": 0, "sq_p": 0.0, "sq_f": 0.0})
            n_pos = int(pa["n_pos"])
            n_all = int(aa["n_all"])
            raw_roi = float(pa["sum_ret"] / n_pos) if n_pos > 0 else 0.0
            raw_clv = float(pa["sum_clv"] / n_pos) if n_pos > 0 else 0.0
            bss = (1.0 - float(aa["sq_p"] / aa["sq_f"])) if aa["sq_f"] > 0 else 0.0
            for n0 in N0_GRID:
                w = n_pos / (n_pos + n0) if n_pos > 0 else 0.0
                w_all = n_all / (n_all + n0) if n_all > 0 else 0.0
                shrunk_roi = w * raw_roi
                shrunk_clv = w * raw_clv
                shrunk_bss = w_all * bss
                gate = bool(n_pos > 0 and shrunk_roi > 0 and shrunk_clv > 0)
                rec = dict(
                    fold=fold, regime=rname, N0=n0, seg=seg,
                    n_pos=n_pos, n_all=n_all,
                    raw_roi=raw_roi, raw_clv_proxy=raw_clv, raw_bss=bss,
                    w_eb=w, w_all=w_all,
                    shrunk_roi=shrunk_roi, shrunk_clv_proxy=shrunk_clv,
                    shrunk_bss=shrunk_bss, gate_v1=gate,
                )
                ss[fold][n0][seg] = rec
                # Keep a compact slice of the table for the report/JSON.
                if n0 == PRIMARY_N0 and rname == "taker_slip1":
                    seg_stat_table.append({
                        k: (round(v, 6) if isinstance(v, float) else v)
                        for k, v in rec.items()
                    })
        if fold == "F3_2026-12":
            # F3-specific segment diagnostics: true closing-mid CLV and Brier skill.
            f3_pos = cand[(cand.is_f3) & (cand.model_pos == 1)]
            for seg in SEGMENTS:
                d = f3_pos[f3_pos.seg == seg]
                d_all = cand[(cand.is_f3) & (cand.seg == seg)]
                true_clv = float((d["mid_close"] - d["ask"]).mean()) if len(d) else None
                bss_f3 = None
                if len(d_all) and ((d_all["fair"] - d_all["hit"]) ** 2).mean() > 0:
                    bss_f3 = float(1.0 - ((d_all["p"] - d_all["hit"]) ** 2).mean() /
                                   ((d_all["fair"] - d_all["hit"]) ** 2).mean())
                rec = ss[fold][PRIMARY_N0][seg]
                rec["f3_true_clv_mid_close_minus_ask"] = true_clv
                rec["f3_bss"] = bss_f3
                rec["f3_n_pos"] = int(len(d))
    seg_stats[rname] = ss

# ---------------------------------------------------------------------------
# 4. Walk-forward bankroll simulation: B0, B1, V1, V2
# ---------------------------------------------------------------------------
def simulate(regime_name: str, variant: str) -> dict:
    rc = REGIMES[regime_name]
    ra = regime_arrays[regime_name]
    fill_prob = float(ra["fill_prob"])
    ret_all = ra["ret"]
    f_full_all = ra["f_full"]
    net_edge_all = ra["net_edge_fee"]
    is_v1 = variant.startswith("V1_")
    is_v2 = variant.startswith("V2_")
    is_kelly = variant.startswith("B1_") or is_v1 or is_v2
    if "N50" in variant:
        n0 = 50
    elif "N250" in variant:
        n0 = 250
    elif is_v1 or is_v2:
        n0 = PRIMARY_N0
    else:
        n0 = None
    base_k = 0.25 if variant.endswith("_025") else 0.50

    # Pre-build per-fold positive-leg data with gate/w columns.
    fold_pos_data = {}
    full_dates = {}
    for fold in OOS_FOLDS:
        fm = (cand["fold"] == fold).to_numpy()
        full_dates[fold] = sorted(cand.loc[fm, "date"].astype(str).unique().tolist())
        pm = fm & (cand["model_pos"].to_numpy() == 1)
        idx = np.flatnonzero(pm)
        df = pd.DataFrame({
            "date": cand["date"].astype(str).to_numpy()[idx],
            "gid": cand["gid"].astype(str).to_numpy()[idx],
            "seg": cand["seg"].to_numpy()[idx],
            "p": cand["p"].to_numpy(float)[idx],
            "ask": cand["ask"].to_numpy(float)[idx],
            "hit": cand["hit"].to_numpy(float)[idx],
            "spread": cand["spread_px"].to_numpy(float)[idx],
            "ret": ret_all[idx],
            "f_full": f_full_all[idx],
            "net_edge_fee": net_edge_all[idx],
        })
        if is_v1 or is_v2:
            gates = []
            webs = []
            for seg in df["seg"].to_numpy():
                rec = seg_stats[regime_name][fold][n0].get(seg)
                gates.append(bool(rec and rec["gate_v1"]))
                webs.append(float(rec["w_eb"]) if rec else 0.0)
            df["gate_v1"] = np.asarray(gates, dtype=bool)
            df["w_eb"] = np.asarray(webs, dtype=float)
        else:
            df["gate_v1"] = True
            df["w_eb"] = 1.0
        # Group by day for fast simulation.
        day_groups = {d: g.reset_index(drop=True) for d, g in df.groupby("date", sort=True)}
        fold_pos_data[fold] = (df, day_groups)

    bankroll = START_BANKROLL
    peak_global = START_BANKROLL
    max_dd_global = 0.0
    prev_day_ret = None
    daily_rets = []
    daily_logs = []
    n_eligible = n_bets = 0
    total_staked = total_pnl = 0.0
    hits = stake_hits = 0.0
    sum_ret = sum_ret2 = 0.0
    n_ret = 0
    fold_results = []

    for fold in OOS_FOLDS:
        prev_day_ret = None  # daily loss limit resets at fold boundary
        fold_start = bankroll
        fold_peak = bankroll
        fold_max_dd = 0.0
        f_n_bets = f_n_elig = 0
        f_staked = f_pnl = 0.0
        f_hits = f_stake_hits = 0.0
        f_sum_ret = f_sum_ret2 = 0.0
        f_n_ret = 0
        _, day_groups = fold_pos_data[fold]
        for day in full_dates[fold]:
            BOD = bankroll
            # V2 Gate 4: daily loss limit (previous ET slate day <= -3%).
            if is_v2 and prev_day_ret is not None and prev_day_ret <= DAILY_LOSS_LIMIT:
                day_ret = 0.0
                daily_rets.append(0.0)
                daily_logs.append(0.0)
                prev_day_ret = 0.0
                if bankroll > peak_global:
                    peak_global = bankroll
                if bankroll > fold_peak:
                    fold_peak = bankroll
                continue

            dg = day_groups.get(day)
            if dg is None or len(dg) == 0:
                day_ret = 0.0
                daily_rets.append(0.0)
                daily_logs.append(0.0)
                prev_day_ret = 0.0
                continue

            n = len(dg)
            f_n_elig += n

            if variant.startswith("B0_"):
                fixed = min(FLAT_STAKE, DAILY_BUDGET_FRAC * BOD / n)
                stake = np.full(n, fixed * fill_prob, dtype=float)
            elif variant.startswith("B1_"):
                f = base_k * dg["f_full"].to_numpy(float)
                stake = np.clip(f, 0.0, PER_LEG_KELLY_CAP) * BOD * fill_prob
            elif is_v1:
                f = 0.50 * dg["w_eb"].to_numpy(float) * dg["f_full"].to_numpy(float)
                f = np.where(dg["gate_v1"].to_numpy(bool), f, 0.0)
                stake = np.clip(f, 0.0, PER_LEG_KELLY_CAP) * BOD * fill_prob
            else:  # V2
                dd_now = 1.0 - bankroll / peak_global if peak_global > 0 else 0.0
                if dd_now > 0.20:
                    k_dd = 0.10
                elif dd_now > 0.10:
                    k_dd = 0.25
                else:
                    k_dd = 0.50
                elig = (dg["gate_v1"].to_numpy(bool) &
                        (dg["net_edge_fee"].to_numpy(float) >= MIN_NET_EDGE_FEE) &
                        (dg["spread"].to_numpy(float) <= SPREAD_CAP))
                f = k_dd * dg["w_eb"].to_numpy(float) * dg["f_full"].to_numpy(float)
                f = np.where(elig, f, 0.0)
                stake = np.clip(f, 0.0, PER_LEG_KELLY_CAP) * BOD * fill_prob
                # V2 Gate 3: per-game correlation exposure cap (5% of BOD per gid).
                gid = dg["gid"].to_numpy()
                codes, _ = pd.factorize(gid, sort=False)
                gid_sums = np.bincount(codes, weights=stake, minlength=(codes.max() + 1 if len(codes) else 0))
                cap = PER_GID_CAP * BOD
                with np.errstate(divide="ignore", invalid="ignore"):
                    scale_gid = np.where(gid_sums[codes] > cap, cap / gid_sums[codes], 1.0)
                stake = stake * scale_gid

            # Uniform daily gross exposure cap (applies to all strategies).
            total = float(stake.sum())
            budget = DAILY_BUDGET_FRAC * BOD
            if total > budget and total > 0:
                stake *= budget / total

            r_day = dg["ret"].to_numpy(float)
            hit_day = dg["hit"].to_numpy(float)
            mask = stake > 1e-12
            if mask.any():
                st = stake[mask]
                rr = r_day[mask]
                hh = hit_day[mask]
                pnl = float(np.sum(st * rr))
                n_bets_day = int(mask.sum())
                n_bets += n_bets_day
                f_n_bets += n_bets_day
                total_staked += float(st.sum())
                f_staked += float(st.sum())
                total_pnl += pnl
                f_pnl += pnl
                hits += float(hh.sum())
                f_hits += float(hh.sum())
                stake_hits += float(np.sum(st * hh))
                f_stake_hits += float(np.sum(st * hh))
                sum_ret += float(rr.sum())
                f_sum_ret += float(rr.sum())
                sum_ret2 += float(np.sum(rr * rr))
                f_sum_ret2 += float(np.sum(rr * rr))
                n_ret += int(len(rr))
                f_n_ret += int(len(rr))
            else:
                pnl = 0.0

            bankroll_new = max(1.0, BOD + pnl)
            day_ret = (bankroll_new - BOD) / BOD if BOD > 0 else 0.0
            daily_rets.append(day_ret)
            daily_logs.append(math.log(bankroll_new / BOD))
            prev_day_ret = day_ret
            bankroll = bankroll_new
            if bankroll > peak_global:
                peak_global = bankroll
            max_dd_global = max(max_dd_global, 1.0 - bankroll / peak_global)
            if bankroll > fold_peak:
                fold_peak = bankroll
            fold_max_dd = max(fold_max_dd, 1.0 - bankroll / fold_peak)

        fold_ret = bankroll / fold_start - 1.0 if fold_start > 0 else 0.0
        fold_log = math.log(bankroll / fold_start) if fold_start > 0 else 0.0
        fold_roi = 100.0 * f_pnl / f_staked if f_staked > 0 else 0.0
        fold_t = None
        if f_n_ret > 1:
            mean_f = f_sum_ret / f_n_ret
            var_f = max(0.0, (f_sum_ret2 - f_n_ret * mean_f * mean_f) / (f_n_ret - 1))
            if var_f > 0:
                fold_t = mean_f / math.sqrt(var_f / f_n_ret)
        fold_results.append({
            "fold": fold,
            "n_eligible": int(f_n_elig),
            "n_bets": int(f_n_bets),
            "total_staked": round(f_staked, 2),
            "pnl": round(f_pnl, 2),
            "net_roi_pct": round(fold_roi, 4),
            "fold_bankroll_return_pct": round(100.0 * fold_ret, 4),
            "fold_log_growth": round(fold_log, 6),
            "fold_max_drawdown_pct": round(100.0 * fold_max_dd, 4),
            "hit_rate": round(f_hits / f_n_bets, 4) if f_n_bets > 0 else None,
            "t_stat_bet": round(fold_t, 4) if fold_t is not None else None,
            "start_bankroll": round(fold_start, 2),
            "end_bankroll": round(bankroll, 2),
            "positive_fold": bool(fold_roi > 0 and fold_log > 0),
        })

    # Overall metrics
    dr = np.asarray(daily_rets, dtype=float)
    dl = np.asarray(daily_logs, dtype=float)
    mean_daily = float(dr.mean()) if len(dr) else 0.0
    std_daily = float(dr.std(ddof=1)) if len(dr) > 1 else 0.0
    sharpe = (mean_daily / std_daily * math.sqrt(252.0)) if std_daily > 1e-12 else None
    downside = np.minimum(dr, 0.0)
    dd_dev = float(math.sqrt(np.mean(downside * downside))) if len(dr) else 0.0
    sortino = (mean_daily / dd_dev * math.sqrt(252.0)) if dd_dev > 1e-12 else None
    mean_log = float(dl.mean()) if len(dl) else 0.0
    t_bet = None
    mean_bet_ret = sum_ret / n_ret if n_ret > 0 else 0.0
    if n_ret > 1:
        var_bet = max(0.0, (sum_ret2 - n_ret * mean_bet_ret * mean_bet_ret) / (n_ret - 1))
        if var_bet > 0:
            t_bet = mean_bet_ret / math.sqrt(var_bet / n_ret)
    t_day = None
    if len(dr) > 1 and std_daily > 1e-12:
        t_day = mean_daily / (std_daily / math.sqrt(len(dr)))

    net_roi = 100.0 * total_pnl / total_staked if total_staked > 0 else 0.0
    pos_folds = sum(1 for f in fold_results if f["positive_fold"])
    n_folds = len(fold_results)
    season_map = {
        "S1_2024-25": [f for f in fold_results if f["fold"] < "2025-07"],
        "S2_2025-26": [f for f in fold_results if "2025-07" <= f["fold"] < "2026-07"],
        "S3_F3_Dec2026": [f for f in fold_results if f["fold"].startswith("F3_")],
    }
    season_consistency = {}
    for sk, sf in season_map.items():
        season_consistency[sk] = {
            "n_folds": len(sf),
            "positive_folds": sum(1 for x in sf if x["positive_fold"]),
            "all_positive": all(x["positive_fold"] for x in sf) if sf else None,
        }

    return {
        "regime": regime_name,
        "variant": variant,
        "N0": n0,
        "base_kelly_multiplier": base_k if (variant.startswith("B1_") or is_v1 or is_v2) else None,
        "overall": {
            "n_eligible": int(n_eligible),
            "n_bets": int(n_bets),
            "total_staked": round(total_staked, 2),
            "pnl": round(total_pnl, 2),
            "net_roi_pct": round(net_roi, 4),
            "start_bankroll": START_BANKROLL,
            "end_bankroll": round(bankroll, 2),
            "cumulative_bankroll_return_pct": round(100.0 * (bankroll / START_BANKROLL - 1.0), 4),
            "cumulative_log_growth": round(math.log(bankroll / START_BANKROLL), 6),
            "mean_daily_log_wealth": round(mean_log, 8),
            "max_drawdown_pct": round(100.0 * max_dd_global, 4),
            "sharpe_daily_annualized": round(sharpe, 4) if sharpe is not None else None,
            "sortino_daily_annualized": round(sortino, 4) if sortino is not None else None,
            "hit_rate": round(hits / n_bets, 4) if n_bets > 0 else None,
            "stake_weighted_hit_rate": round(stake_hits / total_staked, 4) if total_staked > 0 else None,
            "mean_bet_net_return": round(mean_bet_ret, 6),
            "t_stat_bet": round(t_bet, 4) if t_bet is not None else None,
            "t_stat_day": round(t_day, 4) if t_day is not None else None,
            "n_oos_days": int(len(dr)),
            "positive_folds": int(pos_folds),
            "n_oos_folds": int(n_folds),
            "positive_fold_rate": round(pos_folds / n_folds, 4) if n_folds else None,
            "pass_k_all_folds": bool(pos_folds == n_folds and n_folds > 0),
            "min_fold_roi_pct": round(min([f["net_roi_pct"] for f in fold_results]), 4) if fold_results else None,
            "season_consistency": season_consistency,
        },
        "per_fold": fold_results,
    }


RESULTS = {}
for rname in REGIMES:
    RESULTS[rname] = {}
    for v in VARIANTS:
        RESULTS[rname][v] = simulate(rname, v)
        print(f"[sim] {rname:16s} {v:32s} bets={RESULTS[rname][v]['overall']['n_bets']:6d} "
              f"roi={RESULTS[rname][v]['overall']['net_roi_pct']:+8.3f}% "
              f"end={RESULTS[rname][v]['overall']['end_bankroll']:10.2f} "
              f"dd={RESULTS[rname][v]['overall']['max_drawdown_pct']:6.2f}% "
              f"t={RESULTS[rname][v]['overall']['t_stat_bet']}")

# ---------------------------------------------------------------------------
# 5. Promotion verdict: V1/V2 must beat B0 and B1 on growth AND max DD with t>=2.0
# ---------------------------------------------------------------------------
def beats_baselines(res_v, res_b0, res_b1a, res_b1b) -> tuple[bool, dict]:
    ov, b0, b1a, b1b = res_v["overall"], res_b0["overall"], res_b1a["overall"], res_b1b["overall"]
    growth_b0 = ov["mean_daily_log_wealth"] > b0["mean_daily_log_wealth"]
    growth_b1a = ov["mean_daily_log_wealth"] > b1a["mean_daily_log_wealth"]
    growth_b1b = ov["mean_daily_log_wealth"] > b1b["mean_daily_log_wealth"]
    dd_b0 = ov["max_drawdown_pct"] < b0["max_drawdown_pct"]
    dd_b1a = ov["max_drawdown_pct"] < b1a["max_drawdown_pct"]
    dd_b1b = ov["max_drawdown_pct"] < b1b["max_drawdown_pct"]
    t_ok = (ov["t_stat_bet"] is not None and ov["t_stat_bet"] >= 2.0 and
            ov["t_stat_day"] is not None and ov["t_stat_day"] >= 2.0 and
            ov["net_roi_pct"] > 0)
    ok = bool(growth_b0 and growth_b1a and growth_b1b and dd_b0 and dd_b1a and dd_b1b and t_ok)
    return ok, {
        "growth_beats_B0": bool(growth_b0),
        "growth_beats_B1_025": bool(growth_b1a),
        "growth_beats_B1_050": bool(growth_b1b),
        "dd_beats_B0": bool(dd_b0),
        "dd_beats_B1_025": bool(dd_b1a),
        "dd_beats_B1_050": bool(dd_b1b),
        "t_ge_2_bet_and_day_and_positive_roi": bool(t_ok),
    }

promotion = {}
for rname in ["taker_slip1", "taker_slip2"]:
    promotion[rname] = {}
    for v in [x for x in VARIANTS if x.startswith("V1_") or x.startswith("V2_")]:
        ok, checks = beats_baselines(
            RESULTS[rname][v], RESULTS[rname]["B0_flat_equal_dollar"],
            RESULTS[rname]["B1_global_kelly_025"], RESULTS[rname]["B1_global_kelly_050"],
        )
        promotion[rname][v] = {"pass": ok, "checks": checks}

# Also report checks at slip0 and maker bid for completeness.
promotion_extra = {}
for rname in ["taker_slip0", "maker_bid"]:
    promotion_extra[rname] = {}
    for v in [x for x in VARIANTS if x.startswith("V1_") or x.startswith("V2_")]:
        ok, checks = beats_baselines(
            RESULTS[rname][v], RESULTS[rname]["B0_flat_equal_dollar"],
            RESULTS[rname]["B1_global_kelly_025"], RESULTS[rname]["B1_global_kelly_050"],
        )
        promotion_extra[rname][v] = {"pass": ok, "checks": checks}

pass_primary = any(
    promotion[r]["V1_seg_half_kelly_N100"]["pass"] or promotion[r]["V2_seg_half_kelly_5gate_N100"]["pass"]
    for r in ["taker_slip1", "taker_slip2"]
)
pass_any_n0 = any(
    entry["pass"] for r in ["taker_slip1", "taker_slip2"] for entry in promotion[r].values()
)
verdict = "PASS" if pass_primary else "NO EDGE / FAIL"

# F3 true CLV summary by segment.
f3_seg_clv = {}
for seg in SEGMENTS:
    d = f3_valid[(f3_valid.seg == seg)]
    dp = d[d.model_pos == 1]
    f3_seg_clv[seg] = {
        "n_all": int(len(d)), "n_pos": int(len(dp)),
        "mean_p_minus_ask_pos": round(float((dp["p"] - dp["ask"]).mean()), 6) if len(dp) else None,
        "mean_mid_close_minus_ask_pos": round(float((dp["mid_close"] - dp["ask"]).mean()), 6) if len(dp) else None,
        "mean_bid_proxy_minus_ask_pos": round(float((dp["bid_px"] - dp["ask"]).mean()), 6) if len(dp) else None,
    }

# Coverage summary.
coverage = {
    "hist_slq064": {
        "source_file": str(HIST_OOS.relative_to(ROOT)),
        "rows_side_candidates": int(len(h_valid)),
        "dates": int(h_valid["date"].nunique()),
        "seasons": sorted(h_valid["season"].astype(str).unique().tolist()),
        "sports_markets": sorted(h_valid["seg"].unique().tolist()),
        "quotes": "real-vig book_contract / book_game_contract; translated_main_fair not used",
    },
    "hist_slq054_nba": {
        "source_file": str(HIST_NBA.relative_to(ROOT)),
        "rows_side_candidates": int(len(nba_valid)),
        "dates": int(nba_valid["date"].nunique()),
        "seasons": sorted(nba_valid["season"].astype(str).unique().tolist()),
        "sports_markets": sorted(nba_valid["seg"].unique().tolist()),
        "quotes": "real-vig NBA consensus main; YES side only (no NO ask in derived panel)",
    },
    "f3_dec2026": {
        "source_file": str(F3_PANEL.relative_to(ROOT)),
        "h60_rows_all": int(panel_cov["side_rows"]),
        "h60_legs_all": int(panel_cov["legs"]),
        "h60_dates_all": int(panel_cov["dates"]),
        "h60_model_p_rows": int(len(f3_valid)),
        "h60_model_p_legs": int(f3_valid["ticker_raw"].nunique()),
        "dates": int(f3_valid["date"].nunique()),
        "seasons": ["2026-27"],
        "sports_markets": sorted(f3_valid["seg"].unique().tolist()),
        "f3_audit_crosscheck": {k: (int(v) if isinstance(v, (int, np.integer)) else v)
                                for k, v in f3_audit_cov.items()},
        "quotes": "real Kalshi bid/ask/mid_close via quote_time_log; ET slate_et dates",
        "coverage_gate_15plus_dates": bool(panel_cov["dates"] >= 15),
        "coverage_gate_23k_legs": bool(panel_cov["legs"] >= 23000),
    },
    "taxonomy_gaps": [
        "Historical panels contain player props (NBA/NFL/NHL) and NCAAB game lines; "
        "no NBA/NHL/NFL game-line ML/spread/total model predictions were available.",
        "F3 Dec-2026 panel has NBA/NHL props and NCAAB game lines; no NFL and no NBA/NHL game lines.",
        "NBA historical panel is YES-side only; its NO-side positive candidates are not evaluable.",
        "Historical panels carry one consensus snapshot; true closing quote is unavailable. "
        "Historical CLV is a proxy = p_model - fair; F3 true CLV = mid_close - ask.",
    ],
}

# Source tape / guardrail statements.
guardrails = {
    "synthetic_ask_ban": {
        "translated_main_fair_used": False,
        "rule": "All historical ROI uses real-vig book_contract/book_game_contract/consensus_main; "
                "F3 uses real Kalshi bid/ask/mid_close. No zero-vig synthetic ask rows.",
    },
    "et_slate_joins": {
        "historical_dates": "sliding monthly date strings from derived panels",
        "f3_dates": "slate_et from America/New_York game dates in panel_entries.parquet",
        "f3_dates_count": coverage["f3_dec2026"]["dates"],
        "f3_legs_count": coverage["f3_dec2026"]["h60_legs_all"],
        "f3_panel_crosscheck": coverage["f3_dec2026"]["f3_audit_crosscheck"],
    },
    "maker_adverse_selection_sim": maker_sim_summary,
    "db_access": "No SQLite opened; only read-only parquet via DuckDB read_parquet.",
    "live_systems": "No recorders/daemons/live models/trading APIs touched; no bets; no git commit/push.",
}

# ---------------------------------------------------------------------------
# 6. Write JSON and Markdown report
# ---------------------------------------------------------------------------
def compact_results_out():
    out = {}
    for rname in REGIMES:
        out[rname] = {}
        for v in VARIANTS:
            r = RESULTS[rname][v]
            out[rname][v] = {
                "overall": r["overall"],
                "per_fold": r["per_fold"],
            }
    return out


# F3 deliverable metrics table snippets.
def fmt_pct(x):
    return "n/a" if x is None else f"{x:+.2f}%"


def fmt_num(x, d=3):
    return "n/a" if x is None else f"{x:.{d}f}"


json_out = {
    "spec_id": "XRES-041",
    "title": "Empirical-Bayes Sport/Market Segment Specialization & Half-Kelly "
             "Drawdown-Guarded Sizing Walk-Forward Audit",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "mode": "research_only_read_only_derived_parquet",
    "verdict": verdict,
    "pass_gate": {
        "description": "PASS only if V1 or V2 beats B0 flat and B1 global Kelly on OOS "
                       "geometric growth (mean daily log-wealth) AND max drawdown across "
                       "chronological folds with t-stat >= 2.0 (both per-bet and daily portfolio) "
                       "and positive net ROI after 1c-2c slippage stress.",
        "pass_primary_N100_slip1_and_slip2": bool(pass_primary),
        "pass_any_N0_slip1_and_slip2": bool(pass_any_n0),
        "promotion_taker_slip1": promotion["taker_slip1"],
        "promotion_taker_slip2": promotion["taker_slip2"],
        "promotion_extra_slip0_and_maker": promotion_extra,
    },
    "design": {
        "initial_bankroll_usd": START_BANKROLL,
        "flat_stake_usd": FLAT_STAKE,
        "daily_gross_stake_cap_fraction_bod": DAILY_BUDGET_FRAC,
        "per_leg_kelly_cap_fraction_bod": PER_LEG_KELLY_CAP,
        "kelly_formula": "f* = max(0, p - exec_price) / (1 - exec_price); "
                         "B1 uses K in {0.25, 0.50}; V1 uses 0.50 * EB_weight * gate; "
                         "V2 uses drawdown-throttled K in {0.50, 0.25, 0.10}. "
                         "Fees and adverse selection are charged in realized PnL; "
                         "V2 Gate 1 requires net edge after fees >= 1c.",
        "gate_definitions": {
            "V1_gate": "prior-fold empirical-Bayes shrunk segment net ROI > 0 and "
                       "prior-fold shrunk segment CLV proxy (p_model - fair) > 0; "
                       "size multiplied by EB weight n/(n+N0), N0 in {50,100,250}",
            "V2_gate1_min_net_edge_after_fees": f"p_model - (exec_price + fee) >= {MIN_NET_EDGE_FEE}",
            "V2_gate2_liquidity_spread_cap": f"spread <= {SPREAD_CAP} (F3 real spread; "
                                             "historical proxy = 2*(ask - no_vig_fair))",
            "V2_gate3_per_game_correlation_cap": f"sum stake per gid <= {PER_GID_CAP} of bankroll",
            "V2_gate4_daily_loss_limit": f"suspend entries on next ET slate day if prior day "
                                         f"return <= {DAILY_LOSS_LIMIT}",
            "V2_gate5_drawdown_throttle": "Kelly multiplier 0.50x (DD<=10%), 0.25x (10-20%), "
                                          "0.10x (>20%) vs running peak",
        },
        "regimes": {k: {
            "kind": v["kind"],
            "fee_rate": v["fee_rate"],
            "slip": v.get("slip"),
            "limit": v.get("limit"),
            "fill_prob": v["fill_prob"],
            "adverse_haircut_pp": 100 * v.get("adverse", 0.0),
        } for k, v in REGIMES.items()},
        "folds_all": folds_all,
        "warmup_folds": WARMUP_FOLDS,
        "oos_folds": OOS_FOLDS,
        "N0_grid": N0_GRID,
        "primary_N0": PRIMARY_N0,
        "segment_taxonomy": SEGMENTS,
        "n_candidates_side_rows": int(len(cand)),
        "n_model_positive_candidates": int(cand["model_pos"].sum()),
        "n_model_positive_by_segment": {
            k: int(v) for k, v in cand.loc[cand.model_pos == 1].groupby("seg").size().items()
        },
    },
    "guardrails": guardrails,
    "coverage": coverage,
    "segments": {
        "prior_stats_taker_slip1_N100": seg_stat_table,
        "f3_true_clv_by_segment": f3_seg_clv,
    },
    "results": compact_results_out(),
    "limitations": coverage["taxonomy_gaps"] + [
        "Maker regime is an expected-fill approximation using shadow_sim fill rates and "
        "a mandated-range adverse-selection haircut; shadow_sim covers 10 ET dates "
        "(coverage gate 15+ = False), so maker results are secondary diagnostics.",
        "Historical consensus quotes do not provide future minimum asks; maker fill "
        "conditioning for historical folds is not directly observable.",
        "Kelly sizing uses model probability p without recalibration; F3 and historical "
        "panels come from different OOS model families.",
        "t-stat is computed on staked per-bet net returns (unweighted); daily portfolio t-stat is also reported; PASS requires both >= 2.0 and positive ROI.",
        "B0 flat equal-dollar is fixed $100 per leg unless daily gross stake exceeds 50% of bankroll, in which case that day's legs are scaled equally; under sustained negative EV this daily cap leads to near-ruin in taker stress.",
    ],
}

with open(OUT_JSON, "w") as fh:
    json.dump(json_out, fh, indent=2, default=lambda o: (None if isinstance(o, float) and math.isnan(o) else o))

# Markdown report
def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(str(x) for x in row) + " |")
    return "\n".join(out)


lines = []
lines.append("# XRES-041 - Empirical-Bayes Sport/Market Segment Specialization & "
             "Half-Kelly Drawdown-Guarded Sizing Walk-Forward Audit")
lines.append("")
lines.append("Mode: research only. Read-only derived parquet inputs; no SQLite opened or written; "
             "no bets, trading APIs, live wiring, recorders, daemons, secrets, or git commit/push. "
             "All new files are under `research/freebuff_runs/`.")
lines.append("")
lines.append(f"**VERDICT: {verdict}.** "
             "No V1 or V2 segment-specialized Half-Kelly variant beats both B0 flat equal-dollar "
             "and B1 global fractional Kelly on OOS geometric growth AND max drawdown with "
             "t >= 2.0 and positive net ROI after 1c-2c slippage stress.")
lines.append("")

# Data/coverage
lines.append("## 1. Data, coverage and guardrails")
lines.append("")
lines.append("- Historical panel A (`slq064_work/hist_oos.parquet`, real-vig `book_contract` / "
             "`book_game_contract`): NFL player props, NHL player props, NCAAB moneyline/spread/total; "
             "YES and NO sides expanded.")
lines.append(f"- Historical panel B (`slq054_work/hist_nba_oos.parquet`, real-vig NBA consensus main): "
             f"NBA player props (pts/reb/ast/tpm), YES side only.")
lines.append(f"- F3 Dec-2026 panel (`xres037_work/panel_entries.parquet`, horizon_min=60, "
             f"real Kalshi bid/ask/mid_close; ET `slate_et` dates): {panel_cov['dates']} dates, "
             f"{panel_cov['legs']:,} legs, {panel_cov['side_rows']:,} side rows "
             f"({len(f3_valid):,} valid model_p side rows). Cross-check `fbq404_work/f3_audit.parquet`: "
             f"{int(f3_audit_cov['dates'])} dates, {int(f3_audit_cov['legs']):,} legs.")
lines.append(f"- Combined candidate side rows: {len(cand):,}; model-positive legs (p > ask): "
             f"{int(cand['model_pos'].sum()):,} across {len(SEGMENTS)} segments.")
lines.append("- Real-vig / real-Kalshi only: `translated_main_fair` (zero-vig synthetic ask) was not used. "
             "No NBA/NHL/NFL game-line model predictions exist in the historical panels (documented gap); "
             "F3 has no NFL and no NBA/NHL game lines.")
lines.append("- Historical CLV is a proxy `p_model - no_vig_fair` (only one consensus snapshot is stored). "
             "F3 true CLV is `mid_close - ask`.")
lines.append("- Folds: monthly historical folds, first 2 months (2024-10, 2024-11) warm-up only; "
             f"OOS folds = {len(OOS_FOLDS)} (13 historical months + F3 Dec-2026). "
             "Prior segment statistics for fold t use strictly folds < t.")
lines.append("")

# Maker sim
lines.append("## 2. Mandatory empirical maker fill simulation")
lines.append("")
lines.append(f"Ran `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
             f"({maker_sim_summary['n_rows']:,} rows, {maker_sim_summary['n_et_dates']} ET dates; "
             f"coverage gate 15+ dates = {maker_sim_summary['coverage_gate_15plus']}).")
lines.append("")
rows = []
for key in ["ALL|bid", "ALL|bid1c", "35-65|bid", "35-65|bid1c",
            "65-80|bid", "65-80|bid1c", "80-95|bid", "80-95|bid1c"]:
    c = maker_cells.get(key)
    if not c:
        continue
    rows.append([key, c["n"], c["n_fill"], f"{100*c['fill_rate']:.2f}%",
                 f"{c['adverse_vs_all_pp']:+.2f}pp",
                 fmt_pct(100 * c["roi_fill_ceil"]),
                 fmt_pct(100 * c["roi_fill_ceil_07"])])
lines.append(md_table(["cell", "n", "fills", "fill rate", "AS vs all", "ROI fill maker fee", "ROI fill taker fee"], rows))
lines.append("")
lines.append(f"- Maker pricing used expected fill probability {100*MAKER_FILL_BID:.2f}% (bid) with a "
             f"conservative {100*MAKER_AS_BID:.2f}pp adverse-selection haircut added to effective entry "
             "price, inside the mandated CoS-064 -0.81pp to -2.19pp range. Sensitivity bid+1c uses "
             f"{100*MAKER_FILL_BID1C:.2f}% fill and {100*MAKER_AS_BID1C:.2f}pp haircut. "
             f"F3 real future-min-ask fill checks: bid {100*maker_sim_summary['f3_real_fill_check']['fill_bid_rate']:.2f}%, "
             f"bid+1c {100*maker_sim_summary['f3_real_fill_check']['fill_bid1c_rate']:.2f}%.")
lines.append("")

# Results summary tables
for rdesc, rname in [("Taker, 0c slippage, 7% taker fee", "taker_slip0"),
                     ("Taker, 1c slippage, 7% taker fee", "taker_slip1"),
                     ("Taker, 2c slippage, 7% taker fee", "taker_slip2"),
                     ("Maker at bid, 1.75% maker fee + adverse haircut", "maker_bid")]:
    lines.append(f"## 3.{list(REGIMES).index(rname)+1} Results - {rdesc}")
    lines.append("")
    rows = []
    for v in VARIANTS:
        r = RESULTS[rname][v]["overall"]
        label = v
        rows.append([
            label, r["n_bets"], f"{r['total_staked']:,.0f}", fmt_pct(r["net_roi_pct"]),
            f"{r['end_bankroll']:,.2f}", f"{r['mean_daily_log_wealth']:.6f}",
            f"{r['max_drawdown_pct']:.2f}%",
            fmt_num(r["sharpe_daily_annualized"], 2), fmt_num(r["sortino_daily_annualized"], 2),
            fmt_num(r["hit_rate"], 3), fmt_num(r["t_stat_bet"], 2),
            f"{r['positive_folds']}/{r['n_oos_folds']}",
        ])
    lines.append(md_table(["variant", "bets", "staked $", "net ROI", "end bankroll",
                           "mean daily log", "max DD", "Sharpe", "Sortino", "hit rate",
                           "t-stat (bet)", "positive folds"], rows))
    lines.append("")
    if rname == "maker_bid":
        sens = RESULTS["maker_bid1c_sens"]["V1_seg_half_kelly_N100"]["overall"]
        lines.append("Maker sensitivity at bid+1c (25.11% fill, 0.81pp adverse haircut): "
                     f"V1 N100 net ROI {fmt_pct(sens['net_roi_pct'])}, end bankroll "
                     f"${sens['end_bankroll']:,.2f}, max DD {sens['max_drawdown_pct']:.2f}%, "
                     f"t(bet) {fmt_num(sens['t_stat_bet'], 2)}. Maker point estimates are "
                     "expected-fill diagnostics only: shadow_sim covers 10 ET dates (<15-date gate), "
                     "F3 real bid fill rate is only "
                     f"{100*maker_sim_summary['f3_real_fill_check']['fill_bid_rate']:.2f}%, and "
                     "F3 true closing-mid CLV is negative. Maker results do not grant a PASS and "
                     "do not override the failed 1c-2c taker stress gate.")
        lines.append("")

# Focus backtest table: key comparison under taker 1c stress
lines.append("## 4. Key OOS comparison after 1c slippage stress (taker fee 7%)")
lines.append("")
focus = ["B1_global_kelly_025", "B1_global_kelly_050", "V1_seg_half_kelly_N100", "V2_seg_half_kelly_5gate_N100"]
rows = []
for v in ["B0_flat_equal_dollar"] + focus:
    ov = RESULTS["taker_slip1"][v]["overall"]
    rows.append([v, ov["n_bets"], fmt_pct(ov["net_roi_pct"]),
                 f"{ov['end_bankroll']:,.2f}", f"{ov['mean_daily_log_wealth']:.6f}",
                 f"{ov['max_drawdown_pct']:.2f}%", fmt_num(ov["t_stat_bet"], 2),
                 fmt_num(ov["t_stat_day"], 2),
                 f"{ov['positive_folds']}/{ov['n_oos_folds']}",
                 "yes" if ov["pass_k_all_folds"] else "no"])
lines.append(md_table(["variant", "bets", "net ROI", "end bankroll", "mean daily log",
                       "max DD", "t-stat (bet)", "t-stat (day)", "positive folds", "pass^k"], rows))
lines.append("")
lines.append("Note on V1 at 1c slippage: stake-weighted net ROI is slightly positive, but the "
             "unweighted per-bet mean return and both t-statistics remain below 2.0 (t_bet and "
             "t_day shown), and at 2c slippage V1 net ROI turns negative. Large Kelly stakes on "
             "high-conviction legs lift weighted PnL while the average leg still loses; this is "
             "not a statistically significant edge and fails the promotion gate.")
lines.append("")
lines.append("Pass gate check (V1/V2 vs B0 and both B1 variants, growth AND max DD, t>=2.0):")
lines.append("")
for rname in ["taker_slip1", "taker_slip2"]:
    for v, pv in promotion[rname].items():
        if v in focus or v.endswith("_N100"):
            ov = RESULTS[rname][v]["overall"]
            lines.append(f"- `{rname}` `{v}`: pass={pv['pass']} (net ROI {fmt_pct(ov['net_roi_pct'])}, "
                         f"t_bet {fmt_num(ov['t_stat_bet'], 2)}, t_day {fmt_num(ov['t_stat_day'], 2)}, "
                         f"end ${ov['end_bankroll']:,.2f}, DD {ov['max_drawdown_pct']:.2f}%)")
lines.append("")

# Segment gate table for primary N100 taker_slip1 last folds
lines.append("## 5. Empirical-Bayes prior segment statistics (taker_slip1, N0=100, OOS folds sample)")
lines.append("")
sel = [x for x in seg_stat_table if x["fold"] in ("2024-12", "2025-10", "2026-04", "F3_2026-12")]
rows = []
for x in sel:
    if x["fold"] == "2024-12" and x["seg"].startswith("NCAAB"):
        continue
    rows.append([x["fold"], x["seg"], x["n_pos"], x["n_all"],
                 fmt_pct(100 * x["raw_roi"]), fmt_pct(100 * x["raw_clv_proxy"]),
                 fmt_num(x["raw_bss"], 3), f"{x['w_eb']:.3f}",
                 fmt_pct(100 * x["shrunk_roi"]), fmt_pct(100 * x["shrunk_clv_proxy"]),
                 "YES" if x["gate_v1"] else "no"])
lines.append(md_table(["fold", "segment", "n_pos", "n_all", "raw ROI", "raw CLV prox",
                       "raw BSS", "EB weight", "shrunk ROI", "shrunk CLV", "V1 gate"], rows))
lines.append("")

# Per-fold consistency table for taker 1c key variants
lines.append("## 6. Per-fold OOS net ROI and bankroll growth (taker_slip1, N0=100)")
lines.append("")
folds = OOS_FOLDS
rows = []
for fold in folds:
    row = [fold]
    for v in ["B0_flat_equal_dollar", "B1_global_kelly_025", "V1_seg_half_kelly_N100", "V2_seg_half_kelly_5gate_N100"]:
        fr = next(x for x in RESULTS["taker_slip1"][v]["per_fold"] if x["fold"] == fold)
        row.append(f"{fr['net_roi_pct']:+.2f}% / {fr['fold_bankroll_return_pct']:+.2f}%")
    rows.append(row)
lines.append(md_table(["fold", "B0 ROI/bankroll", "B1 0.25 ROI/bankroll", "V1 N100 ROI/bankroll", "V2 N100 ROI/bankroll"], rows))
lines.append("")

# Per-fold details for V2 N100 across regimes? brief summary
lines.append("## 7. Per-fold stats for V2 N100 after 2c slippage stress (taker_slip2)")
lines.append("")
rows = []
for fr in RESULTS["taker_slip2"]["V2_seg_half_kelly_5gate_N100"]["per_fold"]:
    rows.append([fr["fold"], fr["n_eligible"], fr["n_bets"], fmt_pct(fr["net_roi_pct"]),
                 fmt_pct(fr["fold_bankroll_return_pct"]), f"{fr['fold_max_drawdown_pct']:.2f}%",
                 fmt_num(fr["hit_rate"], 3), fmt_num(fr["t_stat_bet"], 2)])
lines.append(md_table(["fold", "eligible", "bets", "net ROI", "fold bankroll return", "fold max DD",
                       "hit rate", "t-stat"], rows))
lines.append("")

# F3 true CLV table
lines.append("## 8. F3 Dec-2026 true CLV and segment counts")
lines.append("")
rows = []
for seg in SEGMENTS:
    d = f3_seg_clv[seg]
    rows.append([seg, d["n_all"], d["n_pos"], fmt_pct(100 * d["mean_p_minus_ask_pos"] if d["mean_p_minus_ask_pos"] is not None else None),
                 fmt_pct(100 * d["mean_mid_close_minus_ask_pos"] if d["mean_mid_close_minus_ask_pos"] is not None else None)])
lines.append(md_table(["segment", "F3 all", "F3 pos", "mean p - ask", "mean mid_close - ask"], rows))
lines.append("")

# Limitations
lines.append("## 9. Limitations and interpretation")
lines.append("")
for lim in json_out["limitations"]:
    lines.append(f"- {lim}")
lines.append("- Empirical-Bayes shrinkage is estimated per segment from strictly earlier folds; "
             "the gate requires positive shrunk net ROI and positive shrunk CLV proxy. "
             "After 1c-2c slippage and Kalshi fees, most segment priors are negative, so V1/V2 "
             "stay out of those segments or trade much less, but they do not produce positive "
             "OOS net ROI or t >= 2.0.")
lines.append("")
lines.append("## 10. Files")
lines.append("")
lines.append(f"- Script: `{Path(__file__).relative_to(ROOT)}`")
lines.append(f"- JSON: `{OUT_JSON.relative_to(ROOT)}`")
lines.append(f"- Report: `{OUT_MD.relative_to(ROOT)}`")
lines.append("- No intermediate raw prediction dumps were written; no shared inputs were deleted.")

with open(OUT_MD, "w") as fh:
    fh.write("\n".join(lines) + "\n")

print("\n=== XRES-041 DONE ===")
print("verdict:", verdict)
print("pass_primary:", pass_primary, "pass_any_n0:", pass_any_n0)
print("outputs:", OUT_JSON.name, OUT_MD.name)
for rname in ["taker_slip0", "taker_slip1", "taker_slip2", "maker_bid"]:
    print(rname, "B0", RESULTS[rname]["B0_flat_equal_dollar"]["overall"]["net_roi_pct"],
          "B1_025", RESULTS[rname]["B1_global_kelly_025"]["overall"]["net_roi_pct"],
          "V1_100", RESULTS[rname]["V1_seg_half_kelly_N100"]["overall"]["net_roi_pct"],
          "V2_100", RESULTS[rname]["V2_seg_half_kelly_5gate_N100"]["overall"]["net_roi_pct"])
