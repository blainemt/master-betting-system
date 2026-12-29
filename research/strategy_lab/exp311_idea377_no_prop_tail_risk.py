#!/usr/bin/env python3
"""
Exp 311 — IDEA-377 + V-377a: Single-Event (1+) vs Multi-Event (3+/4+) NO Player-Prop Tail Risk at Matched Ask (0.85-0.95).
Read-only on quote_time_log/log/snap_*.parquet, forward_tracker/results.jsonl,
bugs/settle_status_cache.jsonl, data/nba_factors/athletes/*.json, and data/nba_factors/player_features.pkl.
Explicitly excludes DNP scalar settlements. Zero live DB touches, zero live API calls.
"""
from __future__ import annotations

import glob
import json
import pickle
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/strategy_lab/exp311_idea377_no_prop_tail_risk.json"
OUT_MD = ROOT / "research/strategy_lab/exp311_idea377_no_prop_tail_risk.md"
SEED = 20261223
B_BOOT = 2000
PT = ZoneInfo("America/Los_Angeles")

PROP_SERIES = {
    "KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS",
    "KXNHLPTS", "KXNHLAST", "KXNHLGOAL", "KXNHLSAVE", "KXNHLSOG",
}


def norm_name(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def fee_taker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_taker_exact(p: np.ndarray) -> np.ndarray:
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker_exact(p: np.ndarray) -> np.ndarray:
    return 0.0175 * p * (1.0 - p)


def clustered_boot_roi(hit: np.ndarray, cost: np.ndarray, clusters: np.ndarray, rng: np.random.Generator) -> Tuple[List[float], float]:
    uniq = np.unique(clusters)
    K = len(uniq)
    if K < 2 or len(hit) == 0:
        r = float(np.sum(hit - cost) / np.sum(cost)) if np.sum(cost) > 0 else float("nan")
        return [round(r, 5), round(r, 5)], 1.0
    pnl = hit - cost
    c_pnl = np.array([np.sum(pnl[clusters == u]) for u in uniq], dtype=np.float64)
    c_cost = np.array([np.sum(cost[clusters == u]) for u in uniq], dtype=np.float64)
    idx = rng.integers(0, K, size=(B_BOOT, K))
    b_roi = np.sum(c_pnl[idx], axis=1) / np.sum(c_cost[idx], axis=1)
    lo, hi = np.percentile(b_roi, [2.5, 97.5])
    p_two = min(1.0, 2.0 * min(float(np.mean(b_roi <= 0.0)), float(np.mean(b_roi >= 0.0))))
    return [round(float(lo), 5), round(float(hi), 5)], round(float(p_two), 5)


def clustered_boot_diff_edge(
    df_a: pd.DataFrame, df_b: pd.DataFrame, cluster_col: str, rng: np.random.Generator, matched_cols: List[str] | None = None
) -> Tuple[float, List[float], float]:
    """Bootstrap difference (edge_a - edge_b) where edge = hit - ask, optionally Mantel-Haenszel matched on matched_cols."""
    if len(df_a) == 0 or len(df_b) == 0:
        return float("nan"), [float("nan"), float("nan")], 1.0

    def compute_stat(a: pd.DataFrame, b: pd.DataFrame) -> float:
        if not matched_cols:
            return float(np.mean(a["hit"] - a["ask"]) - np.mean(b["hit"] - b["ask"]))
        # Common strata weighted by harmonic weight (n_a * n_b) / (n_a + n_b)
        ga = a.groupby(matched_cols).agg(n=("hit", "size"), e=("edge", "mean"))
        gb = b.groupby(matched_cols).agg(n=("hit", "size"), e=("edge", "mean"))
        j = ga.join(gb, lsuffix="_a", rsuffix="_b", how="inner")
        if len(j) == 0:
            return float("nan")
        w = (j["n_a"] * j["n_b"]) / (j["n_a"] + j["n_b"])
        return float(np.sum(w * (j["e_a"] - j["e_b"])) / np.sum(w))

    a0 = df_a.copy()
    b0 = df_b.copy()
    a0["edge"] = a0["hit"] - a0["ask"]
    b0["edge"] = b0["hit"] - b0["ask"]
    point = compute_stat(a0, b0)

    all_c = np.unique(np.concatenate([a0[cluster_col].to_numpy(), b0[cluster_col].to_numpy()]))
    K = len(all_c)
    if K < 2 or np.isnan(point):
        return round(point, 5) if not np.isnan(point) else float("nan"), [float("nan"), float("nan")], 1.0

    # Pre-group by cluster for fast resampling
    if not matched_cols:
        a_sum = {c: float(g["edge"].sum()) for c, g in a0.groupby(cluster_col)}
        a_cnt = {c: int(len(g)) for c, g in a0.groupby(cluster_col)}
        b_sum = {c: float(g["edge"].sum()) for c, g in b0.groupby(cluster_col)}
        b_cnt = {c: int(len(g)) for c, g in b0.groupby(cluster_col)}
        as_arr = np.array([a_sum.get(c, 0.0) for c in all_c])
        ac_arr = np.array([a_cnt.get(c, 0) for c in all_c])
        bs_arr = np.array([b_sum.get(c, 0.0) for c in all_c])
        bc_arr = np.array([b_cnt.get(c, 0) for c in all_c])
        idx = rng.integers(0, K, size=(B_BOOT, K))
        num_a = np.sum(as_arr[idx], axis=1)
        den_a = np.sum(ac_arr[idx], axis=1)
        num_b = np.sum(bs_arr[idx], axis=1)
        den_b = np.sum(bc_arr[idx], axis=1)
        ok = (den_a > 0) & (den_b > 0)
        boots = (num_a[ok] / den_a[ok]) - (num_b[ok] / den_b[ok])
    else:
        # Stratified cluster bootstrap
        # Build cluster -> stratum -> (sum_e, cnt) arrays
        strata = sorted(set(zip(*(a0[c] for c in matched_cols))) & set(zip(*(b0[c] for c in matched_cols))))
        S = len(strata)
        if S == 0:
            return float("nan"), [float("nan"), float("nan")], 1.0
        s_map = {s: i for i, s in enumerate(strata)}
        a0["_s"] = [s_map.get(t, -1) for t in zip(*(a0[c] for c in matched_cols))]
        b0["_s"] = [s_map.get(t, -1) for t in zip(*(b0[c] for c in matched_cols))]
        a_f = a0[a0["_s"] >= 0]
        b_f = b0[b0["_s"] >= 0]
        c_map = {c: i for i, c in enumerate(all_c)}
        a_sum = np.zeros((K, S), dtype=np.float64)
        a_cnt = np.zeros((K, S), dtype=np.float64)
        b_sum = np.zeros((K, S), dtype=np.float64)
        b_cnt = np.zeros((K, S), dtype=np.float64)
        for (cl, st), g in a_f.groupby([cluster_col, "_s"]):
            a_sum[c_map[cl], st] = g["edge"].sum()
            a_cnt[c_map[cl], st] = len(g)
        for (cl, st), g in b_f.groupby([cluster_col, "_s"]):
            b_sum[c_map[cl], st] = g["edge"].sum()
            b_cnt[c_map[cl], st] = len(g)
        idx = rng.integers(0, K, size=(B_BOOT, K))
        # (B, S)
        As = np.sum(a_sum[idx], axis=1)
        Ac = np.sum(a_cnt[idx], axis=1)
        Bs = np.sum(b_sum[idx], axis=1)
        Bc = np.sum(b_cnt[idx], axis=1)
        ok_s = (Ac > 0) & (Bc > 0)
        w = np.where(ok_s, (Ac * Bc) / np.where(ok_s, Ac + Bc, 1.0), 0.0)
        ea = np.where(ok_s, As / np.where(ok_s, Ac, 1.0), 0.0)
        eb = np.where(ok_s, Bs / np.where(ok_s, Bc, 1.0), 0.0)
        wsum = np.sum(w, axis=1)
        valid = wsum > 0
        boots = np.sum(w[valid] * (ea[valid] - eb[valid]), axis=1) / wsum[valid]

    if len(boots) < 20:
        return round(point, 5), [float("nan"), float("nan")], 1.0
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_two = min(1.0, 2.0 * min(float(np.mean(boots <= 0.0)), float(np.mean(boots >= 0.0))))
    return round(point, 5), [round(float(lo), 5), round(float(hi), 5)], round(float(p_two), 5)


def apply_bh_holm(rows: List[Dict[str, Any]], p_key: str = "p_conservative") -> None:
    valid = [r for r in rows if r.get(p_key) is not None and not np.isnan(r[p_key])]
    m = len(valid)
    if m == 0:
        return
    order = np.argsort([r[p_key] for r in valid])
    pvals = np.array([valid[i][p_key] for i in order], dtype=np.float64)
    bh = np.empty(m, dtype=np.float64)
    run = 1.0
    for i in range(m - 1, -1, -1):
        run = min(run, pvals[i] * m / (i + 1))
        bh[i] = min(1.0, run)
    holm = np.empty(m, dtype=np.float64)
    run_h = 0.0
    for i in range(m):
        run_h = max(run_h, pvals[i] * (m - i))
        holm[i] = min(1.0, run_h)
    for rank, idx in enumerate(order):
        valid[idx]["bh_q"] = round(float(bh[rank]), 5)
        valid[idx]["holm_q"] = round(float(holm[rank]), 5)


def load_results_and_exclusions() -> Tuple[Dict[str, int], Dict[str, int]]:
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
    res_map: Dict[str, int] = {}
    n_scalar = 0
    n_void_cache = 0
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            t = d.get("ticker")
            r = str(d.get("result", "")).lower()
            if not t:
                continue
            if r == "scalar":
                n_scalar += 1
                continue
            if t in voids:
                n_void_cache += 1
                continue
            if r in ("yes", "no"):
                res_map[t] = 1 if r == "yes" else 0
    return res_map, {"n_results_scalar_excluded": n_scalar, "n_void_cache_excluded": n_void_cache}


def load_nba_player_roles() -> Dict[str, Dict[str, Any]]:
    """Build prior-only (date < 2026-12-03) NBA player role & 3PA table from athletes/*.json + player_features.pkl."""
    pid_to_info: Dict[str, Dict[str, Any]] = {}
    for fp in glob.glob(str(ROOT / "data/nba_factors/athletes/*.json")):
        try:
            d = json.loads(Path(fp).read_text())
            pid = str(d.get("id", ""))
            name = d.get("displayName", "")
            pos_obj = d.get("position") or {}
            pos_abbr = str(pos_obj.get("abbreviation") or "").upper()
            pos_name = str(pos_obj.get("name") or "")
            if pid and name:
                pid_to_info[pid] = {"name": name, "norm": norm_name(name), "pos_abbr": pos_abbr, "pos_name": pos_name}
        except Exception:
            continue

    with open(ROOT / "data/nba_factors/player_features.pkl", "rb") as f:
        pf = pickle.load(f)
    # Strictly prior to Dec 3, 2026 (no leakage)
    pf_prior = pf[(pf["date"] < "2026-12-03") & (pf["dnp"] == 0)].copy()
    # Weight recent season (2025/2026) if present, else all prior
    pf_prior = pf_prior.sort_values("date")
    agg = pf_prior.groupby("pid").agg(
        pos=("pos", "last"),
        posg=("posg", "last"),
        mean_tpa=("tpa", "mean"),
        mean_min=("min", "mean"),
        starter_rate=("starter", "mean"),
        n_games=("gid", "count"),
    )
    name_map: Dict[str, Dict[str, Any]] = {}
    for pid, info in pid_to_info.items():
        rec = dict(info)
        if pid in agg.index:
            row = agg.loc[pid]
            rec["pf_pos"] = str(row["pos"] or "").upper()
            rec["posg"] = str(row["posg"] or "").upper()
            rec["mean_tpa"] = float(row["mean_tpa"])
            rec["mean_min"] = float(row["mean_min"])
            rec["starter_rate"] = float(row["starter_rate"])
            rec["n_prior_games"] = int(row["n_games"])
        else:
            rec["pf_pos"] = rec["pos_abbr"]
            rec["posg"] = ""
            rec["mean_tpa"] = float("nan")
            rec["mean_min"] = float("nan")
            rec["starter_rate"] = float("nan")
            rec["n_prior_games"] = 0
        # Role classification:
        # C/PF non-shooters: pos_abbr in (C, PF) or posg == C, or (posg == F and mean_tpa < 1.5)
        # G/SF wings/guards: pos_abbr in (PG, SG, G, SF) or posg == G
        pa = rec["pos_abbr"] or rec["pf_pos"]
        if pa in ("C", "PF", "C-F", "F-C") or (rec["posg"] == "C"):
            rec["role"] = "C_PF_big"
        elif pa in ("PG", "SG", "G", "SF", "G-F", "F-G") or (rec["posg"] == "G"):
            rec["role"] = "G_SF_wing_guard"
        elif pa == "F":
            # Forward: split by prior 3PA (<1.5 -> big/non-shooter, >=1.5 -> wing)
            if not np.isnan(rec["mean_tpa"]) and rec["mean_tpa"] < 1.5:
                rec["role"] = "C_PF_big"
            else:
                rec["role"] = "G_SF_wing_guard"
        else:
            rec["role"] = "unknown"
        name_map[rec["norm"]] = rec
    return name_map


def summarize_group(df: pd.DataFrame, label: str, rng: np.random.Generator) -> Dict[str, Any]:
    n = len(df)
    if n == 0:
        return {"label": label, "n": 0, "n_days": 0, "too_short": True}
    hit = df["hit"].to_numpy(dtype=np.float64)
    ask = df["ask"].to_numpy(dtype=np.float64)
    dates = df["date"].to_numpy()
    games = df["gid"].to_numpy()
    c_tc = ask + fee_taker_ceil(ask)
    c_te = ask + fee_taker_exact(ask)
    c_mc = ask + fee_maker_ceil(ask)
    c_me = ask + fee_maker_exact(ask)
    roi_tc = float(np.sum(hit - c_tc) / np.sum(c_tc))
    roi_te = float(np.sum(hit - c_te) / np.sum(c_te))
    roi_mc = float(np.sum(hit - c_mc) / np.sum(c_mc))
    roi_me = float(np.sum(hit - c_me) / np.sum(c_me))
    d_ci, p_d = clustered_boot_roi(hit, c_tc, dates, rng)
    g_ci, p_g = clustered_boot_roi(hit, c_tc, games, rng)
    n_days = int(df["date"].nunique())
    return {
        "label": label,
        "n": int(n),
        "n_days": n_days,
        "n_games": int(df["gid"].nunique()),
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "too_short": bool(n_days < 14),
        "hit_rate": round(float(np.mean(hit)), 5),
        "mean_ask": round(float(np.mean(ask)), 5),
        "hit_minus_ask": round(float(np.mean(hit - ask)), 5),
        "roi_taker_ceil": round(roi_tc, 5),
        "roi_taker_exact": round(roi_te, 5),
        "roi_maker_ceil": round(roi_mc, 5),
        "roi_maker_exact": round(roi_me, 5),
        "taker_ceil_date_ci95": d_ci,
        "taker_ceil_game_ci95": g_ci,
        "p_taker_conservative": max(p_d, p_g),
    }


def main() -> None:
    rng = np.random.default_rng(SEED)
    print("[1/4] Loading results (excluding scalar/void) & QTL NBA/NHL NO player props...")
    res_map, excl_meta = load_results_and_exclusions()

    snaps = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "snapshot_ts_utc", "sport", "series", "event_ticker", "game_id",
        "game_date_pt", "ticker", "line", "player", "team",
        "side", "bid", "ask", "ask_valid", "pregame",
    ]
    dfs = []
    for f in snaps:
        try:
            df = pd.read_parquet(f, columns=cols)
            m = (
                df["sport"].isin(["NBA", "NHL"])
                & df["series"].isin(PROP_SERIES)
                & (df["side"].astype(str).str.lower() == "no")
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
    qtl["ts_utc"] = pd.to_datetime(qtl["snapshot_ts_utc"], format="ISO8601", utc=True, errors="coerce")
    qtl = qtl.sort_values(["ticker", "ts_utc"]).drop_duplicates(subset=["ticker"], keep="last").reset_index(drop=True)
    qtl["y_yes"] = qtl["ticker"].map(res_map).astype(np.int8)
    qtl["hit"] = (1 - qtl["y_yes"]).astype(np.int8)  # NO wins when result == no
    qtl["date"] = qtl["game_date_pt"].astype(str)
    qtl["gid"] = qtl["game_id"].fillna(qtl["event_ticker"]).astype(str)
    # Threshold integer: line 0.5 -> 1+, 1.5 -> 2+, 2.5 -> 3+, 3.5 -> 4+, etc.
    qtl["threshold"] = np.round(qtl["line"].astype(float) + 0.5).astype(int)
    # Ask decile / 1c bin in [0.85, 0.95]
    qtl["ask_bin"] = np.floor(qtl["ask"] * 100.0 + 1e-9).astype(int)  # 85..95
    qtl["ask_bin_2c"] = (qtl["ask_bin"] // 2) * 2

    df85 = qtl[qtl["ask"].between(0.85, 0.95)].copy()
    print(f"Total settled NBA/NHL NO props (all asks): {len(qtl)}, in [0.85, 0.95]: {len(df85)}")
    print("Threshold counts in [0.85, 0.95] by series:")
    ct = pd.crosstab(df85["series"], df85["threshold"].clip(upper=4))
    print(ct)

    print("[2/4] Scoring threshold groups (1+, 2+, 3+, 4+) in [0.85, 0.95]...")
    group_summaries = {}
    for lab, sub in [
        ("thr_eq_1_all", df85[df85["threshold"] == 1]),
        ("thr_eq_2_all", df85[df85["threshold"] == 2]),
        ("thr_ge_3_all", df85[df85["threshold"] >= 3]),
        ("thr_ge_4_all", df85[df85["threshold"] >= 4]),
        ("thr_eq_1_shared_series", df85[(df85["threshold"] == 1) & (df85["series"].isin(["KXNBA3PT", "KXNHLPTS", "KXNHLAST", "KXNHLGOAL"]))]),
        ("thr_ge_3_shared_series", df85[(df85["threshold"] >= 3) & (df85["series"].isin(["KXNBA3PT", "KXNHLPTS", "KXNHLAST", "KXNHLGOAL"]))]),
        ("thr_eq_1_KXNBA3PT", df85[(df85["threshold"] == 1) & (df85["series"] == "KXNBA3PT")]),
        ("thr_ge_3_KXNBA3PT", df85[(df85["threshold"] >= 3) & (df85["series"] == "KXNBA3PT")]),
        ("thr_eq_1_KXNHLPTS", df85[(df85["threshold"] == 1) & (df85["series"] == "KXNHLPTS")]),
        ("thr_ge_3_KXNHLPTS", df85[(df85["threshold"] >= 3) & (df85["series"] == "KXNHLPTS")]),
    ]:
        group_summaries[lab] = summarize_group(sub, lab, rng)

    print("[3/4] Running IDEA-377 matched & unmatched comparisons (thr>=3 vs thr==1, thr>=4 vs thr==1)...")
    comparisons: List[Dict[str, Any]] = []
    comp_specs = [
        ("IDEA377_matched_series_1c_ge3_vs_1", df85[df85["threshold"] >= 3], df85[df85["threshold"] == 1], ["series", "ask_bin"], "Matched by series + 1c ask bin (thr>=3 vs thr==1)"),
        ("IDEA377_matched_series_2c_ge3_vs_1", df85[df85["threshold"] >= 3], df85[df85["threshold"] == 1], ["series", "ask_bin_2c"], "Matched by series + 2c ask bin (thr>=3 vs thr==1)"),
        ("IDEA377_matched_series_1c_ge4_vs_1", df85[df85["threshold"] >= 4], df85[df85["threshold"] == 1], ["series", "ask_bin"], "Matched by series + 1c ask bin (thr>=4 vs thr==1)"),
        ("IDEA377_unmatched_all_ge3_vs_1", df85[df85["threshold"] >= 3], df85[df85["threshold"] == 1], None, "Unmatched all NBA/NHL NO props 0.85-0.95 (thr>=3 vs thr==1)"),
        ("IDEA377_unmatched_all_ge4_vs_1", df85[df85["threshold"] >= 4], df85[df85["threshold"] == 1], None, "Unmatched all NBA/NHL NO props 0.85-0.95 (thr>=4 vs thr==1)"),
        ("IDEA377_KXNBA3PT_matched_1c_ge3_vs_1", df85[(df85["series"] == "KXNBA3PT") & (df85["threshold"] >= 3)], df85[(df85["series"] == "KXNBA3PT") & (df85["threshold"] == 1)], ["ask_bin"], "KXNBA3PT only, matched by 1c ask bin (thr>=3 vs thr==1)"),
        ("IDEA377_KXNHLPTS_matched_1c_ge3_vs_1", df85[(df85["series"] == "KXNHLPTS") & (df85["threshold"] >= 3)], df85[(df85["series"] == "KXNHLPTS") & (df85["threshold"] == 1)], ["ask_bin"], "KXNHLPTS only, matched by 1c ask bin (thr>=3 vs thr==1)"),
        # Sensitivity: wider ask band 0.80-0.95 for higher power on 1+
        ("IDEA377_sens_80_95_matched_series_1c_ge3_vs_1", qtl[qtl["ask"].between(0.80, 0.95) & (qtl["threshold"] >= 3)], qtl[qtl["ask"].between(0.80, 0.95) & (qtl["threshold"] == 1)], ["series", "ask_bin"], "Sensitivity 0.80-0.95 matched by series + 1c ask bin (thr>=3 vs thr==1)"),
    ]

    for cid, da, db, mcols, desc in comp_specs:
        pt_d, d_ci, p_d = clustered_boot_diff_edge(da, db, "date", rng, matched_cols=mcols)
        pt_g, g_ci, p_g = clustered_boot_diff_edge(da, db, "gid", rng, matched_cols=mcols)
        p_cons = max(p_d, p_g)
        n_days = int(pd.concat([da["date"], db["date"]]).nunique()) if (len(da) and len(db)) else 0
        comparisons.append({
            "test_id": cid,
            "description": desc,
            "n_ge3_arm": int(len(da)),
            "n_thr1_arm": int(len(db)),
            "n_days": n_days,
            "too_short": bool(n_days < 14),
            "edge_diff_pp": round(pt_d * 100.0, 3) if not np.isnan(pt_d) else None,
            "date_ci95_pp": [round(x * 100.0, 3) if not np.isnan(x) else None for x in d_ci],
            "game_ci95_pp": [round(x * 100.0, 3) if not np.isnan(x) else None for x in g_ci],
            "p_date": p_d,
            "p_game": p_g,
            "p_conservative": p_cons,
            "passes_1p5pp_gate": bool((not np.isnan(pt_d)) and (pt_d >= 0.015) and (d_ci[0] > 0.0) and (g_ci[0] > 0.0)),
        })

    print("[4/4] Running V-377a: Within 1+ threes NO (KXNBA3PT), split by player role (C/PF bigs vs G/SF wings)...")
    role_map = load_nba_player_roles()
    t3_1 = qtl[(qtl["series"] == "KXNBA3PT") & (qtl["threshold"] == 1)].copy()
    t3_1["pnorm"] = t3_1["player"].map(norm_name)
    t3_1["role"] = t3_1["pnorm"].map(lambda k: role_map[k]["role"] if k in role_map else "unmatched")
    t3_1["mean_tpa"] = t3_1["pnorm"].map(lambda k: role_map[k]["mean_tpa"] if k in role_map else np.nan)
    t3_1["pos_abbr"] = t3_1["pnorm"].map(lambda k: role_map[k]["pos_abbr"] if k in role_map else "")

    v377a_out: Dict[str, Any] = {}
    for band_lab, lo, hi in [("85_95c", 0.85, 0.95), ("70_95c_sens", 0.70, 0.95), ("all_asks_sens", 0.01, 0.99)]:
        sub = t3_1[t3_1["ask"].between(lo, hi)]
        n_tot = len(sub)
        n_matched = int((sub["role"] != "unmatched").sum())
        bigs = sub[sub["role"] == "C_PF_big"]
        wings = sub[sub["role"] == "G_SF_wing_guard"]
        # Also split strictly by prior 3PA (<1.5/g vs >=1.5/g)
        low3 = sub[sub["mean_tpa"].notna() & (sub["mean_tpa"] < 1.5)]
        hi3 = sub[sub["mean_tpa"].notna() & (sub["mean_tpa"] >= 1.5)]

        pt_d, d_ci, p_d = clustered_boot_diff_edge(bigs, wings, "date", rng)
        pt_g, g_ci, p_g = clustered_boot_diff_edge(bigs, wings, "gid", rng)

        v377a_out[band_lab] = {
            "n_total": int(n_tot),
            "n_role_matched": n_matched,
            "match_rate": round(n_matched / max(1, n_tot), 4),
            "C_PF_big": summarize_group(bigs, f"V377a_{band_lab}_C_PF_big", rng),
            "G_SF_wing_guard": summarize_group(wings, f"V377a_{band_lab}_G_SF_wing_guard", rng),
            "low3pa_lt1p5": summarize_group(low3, f"V377a_{band_lab}_low3pa", rng),
            "hi3pa_ge1p5": summarize_group(hi3, f"V377a_{band_lab}_hi3pa", rng),
            "diff_big_minus_wing_pp": round(pt_d * 100.0, 3) if not np.isnan(pt_d) else None,
            "diff_date_ci95_pp": [round(x * 100.0, 3) if not np.isnan(x) else None for x in d_ci],
            "diff_game_ci95_pp": [round(x * 100.0, 3) if not np.isnan(x) else None for x in g_ci],
            "p_conservative": max(p_d, p_g),
        }
        if band_lab in ("85_95c", "70_95c_sens"):
            comparisons.append({
                "test_id": f"V377a_{band_lab}_big_vs_wing",
                "description": f"KXNBA3PT 1+ NO ({band_lab}): C/PF bigs minus G/SF wings",
                "n_ge3_arm": int(len(bigs)),
                "n_thr1_arm": int(len(wings)),
                "n_days": int(sub["date"].nunique()),
                "too_short": bool(sub["date"].nunique() < 14),
                "edge_diff_pp": round(pt_d * 100.0, 3) if not np.isnan(pt_d) else None,
                "date_ci95_pp": [round(x * 100.0, 3) if not np.isnan(x) else None for x in d_ci],
                "game_ci95_pp": [round(x * 100.0, 3) if not np.isnan(x) else None for x in g_ci],
                "p_date": p_d,
                "p_game": p_g,
                "p_conservative": max(p_d, p_g),
            })

    apply_bh_holm(comparisons, p_key="p_conservative")

    out = {
        "exp": 311,
        "idea": "IDEA-377 + V-377a",
        "generated_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "source": "quote_time_log/log/snap_*.parquet + forward_tracker/results.jsonl + settle_status_cache.jsonl + nba_factors (read-only)",
        "exclusions": excl_meta,
        "n_total_no_props_all_asks": int(len(qtl)),
        "n_no_props_85_95": int(len(df85)),
        "group_summaries_85_95": group_summaries,
        "comparisons": comparisons,
        "v377a_role_splits": v377a_out,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))

    print("\n=== EXP 311 GROUP SUMMARIES (0.85-0.95) ===")
    for k, v in group_summaries.items():
        if v["n"] > 0:
            print(
                f"  {k:26s} n={v['n']:5d} d={v['n_days']:2d} | hr={v['hit_rate']:.4f} ask={v['mean_ask']:.4f} "
                f"hr-ask={v['hit_minus_ask']:+.4f} | roi_tc={v['roi_taker_ceil']:+.4f} dCI={v['taker_ceil_date_ci95']} | roi_mc={v['roi_maker_ceil']:+.4f}"
            )
    print("\n=== EXP 311 COMPARISONS ===")
    for c in comparisons:
        print(
            f"  {c['test_id']:44s} nA={c['n_ge3_arm']:5d} nB={c['n_thr1_arm']:4d} d={c['n_days']:2d} | "
            f"diff={c['edge_diff_pp']}pp dCI={c['date_ci95_pp']} gCI={c['game_ci95_pp']} | p={c['p_conservative']} qBH={c.get('bh_q')} qH={c.get('holm_q')}"
        )
    print("\n=== V-377a ROLE SPLITS ===")
    for bl, rv in v377a_out.items():
        b = rv["C_PF_big"]
        w = rv["G_SF_wing_guard"]
        print(f"  {bl}: n={rv['n_total']} matched={rv['n_role_matched']} ({rv['match_rate']*100:.1f}%) | big(n={b['n']}, hr-ask={b.get('hit_minus_ask')}, roi_tc={b.get('roi_taker_ceil')}) vs wing(n={w['n']}, hr-ask={w.get('hit_minus_ask')}, roi_tc={w.get('roi_taker_ceil')}) | diff={rv['diff_big_minus_wing_pp']}pp dCI={rv['diff_date_ci95_pp']}")


if __name__ == "__main__":
    main()
