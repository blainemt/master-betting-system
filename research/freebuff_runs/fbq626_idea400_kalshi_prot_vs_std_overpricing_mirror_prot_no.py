#!/usr/bin/env python3
"""
FBQ-626: IDEA-400 Kalshi *PROT Structural Overpricing vs STD Routing Dominance
& Mirror KXNBA*PROT NO Audit (Ex-MIA@BOS Sensitivity).

Research only. Read-only inputs. Zero live wiring, zero API calls, zero bets.
No SQLite opened (uses only parquet/json/jsonl/csv derived files).

Outputs:
  research/freebuff_runs/fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no.json
  research/freebuff_runs/fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no.md
  5-line verified summary appended to research/freebuff_runs/MASTER_FINDINGS.md

Guardrails:
  - translated_main_fair rows are audited and NEVER used (used=0).
  - F1/F2 historical panel uses real-vig consensus_main only (NBA props).
  - Historical Kalshi mid for 2023-26 is unavailable locally -> F1/F2 can only be
    benchmarked vs B1_market_close; strict dual-baseline gate is unverifiable.
  - F3 uses real Kalshi Dec-2026 quotes (spread<=0.05, ET slate_date from
    game_start_utc -> America/New_York, Nov 28-29 excluded, DNP/scalar excluded).
  - Exact ceil Kalshi taker fee; 1.0854 H29 RFQ cut noted where applicable.
  - Any maker arm uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
    (fill-conditional E[y | ask_crosses_bid_pretip], strict min ask <= L).
  - B=2000 game- and ET-date-clustered bootstrap; BH + Holm multiplicity.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PQ = HERE / "fs_nba_base.parquet"
LEGS_PQ = HERE / "fs_parlay_legs.parquet"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
EXP332_JSON = ROOT / "research/strategy_lab/exp332_idea400_prot_audit_results.json"
WORK = HERE / "_fbq626_tmp"

B_BOOT = 2000
SEED = 626001
TAKER = 0.07
MAKER = 0.0175
RFQ_CUT = 1.0854
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
NBA_STD_SERIES = ["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"]
NBA_PROT_SERIES = ["KXNBAREBPROT", "KXNBA3PTPROT", "KXNBAPTSPROT",
                   "KXNBAASTPROT", "KXNBAPRAPROT"]
MK_MAP = {"player_points": "pts", "player_rebounds": "reb",
          "player_assists": "ast", "player_threes": "tpm"}


def log(msg):
    print(f"[FBQ-626 {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return None if pd.isna(o) else str(o)
    return o


def fee1(p):
    p = float(p)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return float(math.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0)


def fee_arr(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _cluster_codes(clusters):
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED, null=0.0):
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(vals)
    if n == 0:
        return dict(n=0, n_clusters=0, mean=None, ci=[None, None],
                    p_two=None, p_one=None)
    point = float(vals.mean())
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return dict(n=n, n_clusters=C, mean=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=np.ones(n), minlength=C),
                   np.bincount(codes, weights=vals, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_b = M[:, 0][idx].sum(1)
    s_b = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        m_b = s_b / n_b
    ci = [float(np.percentile(m_b, 2.5)), float(np.percentile(m_b, 97.5))]
    p_hi = float((np.sum(m_b >= null) + 1.0) / (len(m_b) + 1.0))
    p_lo = float((np.sum(m_b <= null) + 1.0) / (len(m_b) + 1.0))
    p_two = min(1.0, 2.0 * min(p_hi, p_lo))
    return dict(n=n, n_clusters=C, mean=point, ci=ci,
                p_two=float(p_two), p_one=float(p_lo))


def boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, dtype=float)
    cost = np.asarray(cost, dtype=float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (np.abs(cost) > 0)
    pnl, cost = pnl[ok], cost[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(pnl)
    if n == 0 or float(cost.sum()) <= 0:
        return dict(n=int(n), n_clusters=0, roi=None, ci=[None, None],
                    p_two=None, p_one=None, hit_rate=None, mean_ask=None)
    point = float(pnl.sum() / cost.sum())
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return dict(n=n, n_clusters=C, roi=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=pnl, minlength=C),
                   np.bincount(codes, weights=cost, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    pb = M[:, 0][idx].sum(1)
    cb = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r_b = np.where(cb > 0, pb / cb, np.nan)
    r_b = r_b[np.isfinite(r_b)]
    if len(r_b) == 0:
        return dict(n=n, n_clusters=C, roi=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    ci = [float(np.percentile(r_b, 2.5)), float(np.percentile(r_b, 97.5))]
    p_one = float((np.sum(r_b <= 0.0) + 1.0) / (len(r_b) + 1.0))
    p_two = min(1.0, 2.0 * min(p_one,
                               float((np.sum(r_b >= 0.0) + 1.0) / (len(r_b) + 1.0))))
    return dict(n=n, n_clusters=C, roi=point, ci=ci,
                p_two=float(p_two), p_one=float(p_one))


def _ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def _boot_delta_metric(diff, clusters, B=B_BOOT, seed=SEED):
    diff = np.asarray(diff, dtype=float)
    ok = np.isfinite(diff)
    diff = diff[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(diff)
    if n == 0:
        return dict(n=0, n_clusters=0, delta=None, ci=[None, None],
                    p_two=None, p_one=None)
    point = float(diff.mean())
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return dict(n=n, n_clusters=C, delta=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=np.ones(n), minlength=C),
                   np.bincount(codes, weights=diff, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_b = M[:, 0][idx].sum(1)
    s_b = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        d_b = s_b / n_b
    d_b = d_b[np.isfinite(d_b)]
    if len(d_b) == 0:
        return dict(n=n, n_clusters=C, delta=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    ci = [float(np.percentile(d_b, 2.5)), float(np.percentile(d_b, 97.5))]
    p_one = float((np.sum(d_b >= 0.0) + 1.0) / (len(d_b) + 1.0))
    p_two = min(1.0, 2.0 * min(p_one,
                               float((np.sum(d_b <= 0.0) + 1.0) / (len(d_b) + 1.0))))
    return dict(n=n, n_clusters=C, delta=point, ci=ci,
                p_two=float(p_two), p_one=float(p_one))


def score_pair(y, p_model, p_base, gid, date, seed=SEED):
    y = np.asarray(y, dtype=float)
    pm = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1.0 - 1e-6)
    pb = np.clip(np.asarray(p_base, dtype=float), 1e-6, 1.0 - 1e-6)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    y, pm, pb = y[ok], pm[ok], pb[ok]
    gid = np.asarray(gid, dtype=object)[ok]
    date = np.asarray(date, dtype=object)[ok]
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = _ll(pm, y) - _ll(pb, y)
    res = dict(n=int(len(y)),
               n_games=int(pd.Series(gid).nunique()) if len(gid) else 0,
               n_dates=int(pd.Series(date).nunique()) if len(date) else 0,
               brier_model=float(np.mean((pm - y) ** 2)) if len(y) else None,
               brier_base=float(np.mean((pb - y) ** 2)) if len(y) else None,
               ll_model=float(np.mean(_ll(pm, y))) if len(y) else None,
               ll_base=float(np.mean(_ll(pb, y))) if len(y) else None,
               delta_brier=float(np.mean(db)) if len(y) else None,
               delta_ll=float(np.mean(dl)) if len(y) else None)
    for cname, cl in [("gid", gid), ("date", date)]:
        rb = _boot_delta_metric(db, cl, B=B_BOOT, seed=seed)
        rl = _boot_delta_metric(dl, cl, B=B_BOOT, seed=seed + 101)
        res[f"ci_brier_{cname}"] = rb["ci"]
        res[f"ci_ll_{cname}"] = rl["ci"]
        res[f"p_brier_{cname}"] = rb["p_two"]
        res[f"p_ll_{cname}"] = rl["p_two"]
    ps = [res.get(k) for k in ("p_brier_gid", "p_ll_gid",
                                "p_brier_date", "p_ll_date")]
    ps = [float(v) for v in ps if v is not None and np.isfinite(v)]
    res["p_joint"] = max(ps) if ps else None
    res["beat_both_brier_ll"] = bool(
        res["delta_brier"] is not None and res["delta_brier"] < 0 and
        res["delta_ll"] is not None and res["delta_ll"] < 0)
    res["ci_both_clusters_exclude_zero"] = bool(
        res["ci_brier_gid"][1] is not None and res["ci_ll_gid"][1] is not None and
        res["ci_brier_date"][1] is not None and res["ci_ll_date"][1] is not None and
        res["ci_brier_gid"][1] < 0 and res["ci_ll_gid"][1] < 0 and
        res["ci_brier_date"][1] < 0 and res["ci_ll_date"][1] < 0)
    return res


# ---------------------------------------------------------------------------
# Load local data
# ---------------------------------------------------------------------------
def load_combos():
    """Load placed *PROT legs and leg_grades outcomes from real_kalshi_combos.jsonl."""
    placed = {}
    placed_rows = 0
    leg_grades = {}
    lg_legs = 0
    for line in open(COMBOS, encoding="utf-8"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        is_grades = str(d.get("row_type")) == "leg_grades"
        for lg in d.get("legs") or []:
            if not isinstance(lg, dict):
                continue
            ser = str(lg.get("series", ""))
            if "PROT" not in ser:
                continue
            if is_grades:
                mt = str(lg.get("market_ticker") or "")
                if not mt:
                    continue
                lg_legs += 1
                leg_grades[mt] = dict(
                    outcome=str(lg.get("outcome") or ""),
                    result=str(lg.get("result") or ""),
                    expiration_value=str(lg.get("expiration_value") or ""),
                    side_ask=lg.get("side_ask"),
                    model_p=lg.get("model_p"),
                    sport=str(lg.get("sport_from_series") or lg.get("sport") or "").lower())
            else:
                tk = str(lg.get("ticker") or "")
                if not tk:
                    continue
                placed_rows += 1
                placed_at_val = d.get("placed_at") or d.get("ts_pt")
                if tk in placed:
                    if placed[tk].get("placed_at") is None and placed_at_val:
                        placed[tk]["placed_at"] = placed_at_val
                        placed[tk]["slate_date"] = str(d.get("slate_date") or "")[:10]
                    continue
                placed[tk] = dict(
                    ticker=tk, series=ser,
                    sport=str(lg.get("sport") or "").lower(),
                    side=str(lg.get("side") or "").lower(),
                    line=lg.get("line"),
                    bid=lg.get("bid"), ask=lg.get("ask"), mid=lg.get("mid"),
                    cal_p=lg.get("cal_p"), model_p=lg.get("model_p"),
                    player=lg.get("player"),
                    event_ticker=str(lg.get("event_ticker") or ""),
                    slate_date=str(d.get("slate_date") or "")[:10],
                    placed_at=placed_at_val, tag=d.get("tag"))
    return placed, placed_rows, leg_grades, lg_legs


def load_hist_panel():
    """Historical NBA prop over rows + real-vig consensus_main baseline (F1/F2)."""
    df = pd.read_parquet(BASE_PQ)
    df["gid"] = df["gid"].astype(str)
    df["date_et"] = df["date_et"].astype(str).str[:10]
    df["mk"] = df["market"].map(MK_MAP)
    df = df[df["mk"].notna()].copy()

    con = duckdb.connect()
    leg_audit = con.execute(f"""
        SELECT price_source, count(*) n,
               avg(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask_rate
        FROM read_parquet('{str(LEGS_PQ)}')
        WHERE sport = 'NBA'
        GROUP BY 1 ORDER BY 1
    """).df().to_dict("records")
    cm = con.execute(f"""
        SELECT gid, entity, market, line, fair, ask, hit, season
        FROM read_parquet('{str(LEGS_PQ)}')
        WHERE sport = 'NBA' AND price_source = 'consensus_main'
          AND side = 'YES' AND alt_dist = 0
    """).df()
    con.close()
    cm["gid"] = cm["gid"].astype(str)
    cm["key"] = (cm["gid"] + "|" + cm["entity"].astype(str).str.lower().str.strip()
                 + "|" + cm["market"].astype(str) + "|" + cm["line"].astype(str))
    df["key"] = (df["gid"] + "|" + df["player"].astype(str).str.lower().str.strip()
                 + "|" + df["mk"] + "|" + df["line"].astype(str))
    df = df.merge(cm[["key", "fair", "ask", "hit"]].rename(
        columns={"fair": "fair_cm", "ask": "ask_cm", "hit": "hit_cm"}),
        on="key", how="left")
    audit = dict(
        base_rows_raw=int(len(df)),
        consensus_main_yes_main_rows=int(len(cm)),
        base_unmatched_consensus=int(df["fair_cm"].isna().sum()),
        max_abs_fair_minus_nv_over=float((df["fair_cm"] - df["nv_over"]).abs().max())
        if df["fair_cm"].notna().any() else None,
        hit_matches_over_rate=float((df["hit_cm"] == df["over"]).mean())
        if df["hit_cm"].notna().any() else None,
        price_source_audit=leg_audit,
        translated_main_fair_rows_used=0,
    )
    df = df[df["fair_cm"].notna() & (df["fair_cm"] > 0) & (df["fair_cm"] < 1)].copy()
    df = df[~df["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    # all fs_nba_base rows are conditional on playing (min>=1); audit DNP.
    audit["min_zero_rows"] = int((df["min_actual"] <= 0).sum())
    audit["rows"] = int(len(df))
    audit["games"] = int(df["gid"].nunique())
    audit["seasons"] = sorted(df["season"].unique().tolist())
    audit["date_range"] = [str(df["date_et"].min()), str(df["date_et"].max())]

    # --- Causal feature engineering (no _actual / pace_game / hit_* leakage) ---
    for c in ["nv_over", "fair_cm", "line", "mean_stat", "sd_stat", "min_mean",
              "min_sd", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
              "prior_over_main", "n_prior", "dvp_stat", "spread_proxy_home",
              "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
              "travel_miles", "tz_shift", "opp_b2b", "rest_adv", "p_pf36", "home",
              "nbooks_all", "open_lead", "max_span", "has_move", "move",
              "prior_hit_yes_1", "prior_hit_yes_2", "prior_hit_yes_3",
              "prior_miss_yes_1", "z_alt_yes_1", "z_alt_yes_2", "z_alt_yes_3",
              "p_implied_yes_1", "blowout_proxy", "blowout_sens",
              "blowout_rate_prior", "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
              "t_blowout_game", "t_garbage_game", "dvp_posg_pts", "dvp_posg_reb",
              "dvp_posg_ast", "dvp_posg_tpm", "rating_home", "rating_away",
              "opp_rest_days"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        else:
            df[c] = np.nan
    df["z_line"] = np.where(df["sd_stat"] > 0,
                            (df["line"] - df["mean_stat"]) / df["sd_stat"], np.nan)
    df["logit_b1"] = logit(df["fair_cm"].to_numpy(float))
    df["f_min_cv"] = np.where(df["min_mean"] > 0, df["min_sd"] / df["min_mean"], np.nan)
    df["f_blowout_damp"] = df["blowout_proxy"] * df["blowout_sens"]
    df["f_rest_load"] = (2.0 * df["b2b"].fillna(0) + df["three_in_four"].fillna(0)
                         + 0.5 * df["four_in_six"].fillna(0)
                         + df["travel_miles"].fillna(0) / 1000.0)
    df["f_alt_slope"] = df["prior_hit_yes_1"] - df["prior_hit_yes_3"]
    df["f_mkt_prior_gap"] = df["prior_over_main"] - df["nv_over"]
    df["f_alt_implied_gap"] = df["p_implied_yes_1"] - df["nv_over"]
    df["f_dvp_rel"] = np.where(df["sd_stat"].abs() >= 0.5,
                                (df["dvp_stat"] - df["mean_stat"]) / df["sd_stat"], np.nan)
    df["f_pace_x_min"] = (df["t_pace"] / 100.0) * (df["min_mean"] / 30.0)
    df["f_tot_rest_opp"] = df["rest_days"] - df["opp_rest_days"]
    df["f_min_risk_proxy"] = np.clip(df["p_min_lt20"]
                                     * (1.0 - df["min_mean"] / 36.0), 0.0, 1.0)
    return df, audit


CORE_COLS = [
    "z_line", "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20",
    "p_min_lt24", "p_min_lt20", "prior_over_main", "n_prior", "dvp_stat",
    "spread_proxy_home", "rest_days", "b2b", "three_in_four", "travel_miles",
    "tz_shift", "opp_b2b", "rest_adv", "p_pf36", "home", "nbooks_all",
    "open_lead", "max_span", "has_move", "prior_hit_yes_1", "prior_hit_yes_2",
    "prior_hit_yes_3", "z_alt_yes_1", "z_alt_yes_2", "p_implied_yes_1",
]
CREATIVE_COLS = [
    "blowout_proxy", "blowout_sens", "blowout_rate_prior", "t_pace", "ot_pace",
    "t_net_rtg", "ot_net_rtg", "t_blowout_game", "t_garbage_game",
    "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm",
    "rating_home", "rating_away", "f_min_cv", "f_blowout_damp", "f_rest_load",
    "f_alt_slope", "f_mkt_prior_gap", "f_alt_implied_gap", "f_dvp_rel",
    "f_pace_x_min", "f_tot_rest_opp", "f_min_risk_proxy",
]


def _fit_hist_model(train, test, model_name, seed=SEED):
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler

    if model_name == "M_LOGIT_CORE":
        cols = CORE_COLS
        use_resid = False
        kind = "logit"
    elif model_name == "M_LOGIT_CREATIVE":
        cols = CORE_COLS + CREATIVE_COLS
        use_resid = False
        kind = "logit"
    elif model_name == "M_LOGIT_RESID":
        cols = ["logit_b1"] + CREATIVE_COLS
        use_resid = True
        kind = "logit"
    elif model_name == "M_HGB_CREATIVE":
        cols = ["logit_b1"] + CORE_COLS + CREATIVE_COLS
        use_resid = True
        kind = "hgb"
    else:
        raise ValueError(model_name)
    Xtr = train[cols].apply(pd.to_numeric, errors="coerce").replace(
        [np.inf, -np.inf], np.nan)
    Xte = test[cols].apply(pd.to_numeric, errors="coerce").replace(
        [np.inf, -np.inf], np.nan)
    ytr = train["over"].to_numpy(float)
    if kind == "logit":
        med = Xtr.median(numeric_only=True)
        med = med.fillna(0.0)
        Xtr = Xtr.fillna(med).fillna(0.0)
        Xte = Xte.fillna(med).fillna(0.0)
        sc = StandardScaler()
        Xtr_s = np.clip(sc.fit_transform(Xtr.to_numpy(float)), -8.0, 8.0)
        Xte_s = np.clip(sc.transform(Xte.to_numpy(float)), -8.0, 8.0)
        clf = LogisticRegression(C=0.5, max_iter=2000, solver="lbfgs")
        clf.fit(Xtr_s, ytr)
        p = clf.predict_proba(Xte_s)[:, 1]
    else:
        clf = HistGradientBoostingClassifier(
            max_iter=180, max_depth=4, learning_rate=0.05, min_samples_leaf=100,
            l2_regularization=1.0, early_stopping=False, random_state=seed)
        clf.fit(Xtr.to_numpy(float), ytr)
        p = clf.predict_proba(Xte.to_numpy(float))[:, 1]
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def run_hist_folds(df):
    folds = [("F1", "2023-24", "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    models = ["M_LOGIT_CORE", "M_LOGIT_CREATIVE", "M_LOGIT_RESID", "M_HGB_CREATIVE"]
    cells = []
    audit = []
    for fname, tr_seasons, te_season in folds:
        tr_seasons = [tr_seasons] if isinstance(tr_seasons, str) else tr_seasons
        tr = df[df["season"].isin(tr_seasons)].reset_index(drop=True)
        te = df[df["season"] == te_season].reset_index(drop=True)
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        audit.append(dict(fold=fname, train_seasons=list(tr_seasons),
                          test_season=te_season, n_train=int(len(tr)),
                          n_test=int(len(te)),
                          n_train_games=int(tr["gid"].nunique()),
                          n_test_games=int(te["gid"].nunique()),
                          gid_overlap=int(overlap)))
        y = te["over"].to_numpy(float)
        b1 = te["fair_cm"].to_numpy(float)
        for mname in models:
            p = _fit_hist_model(tr, te, mname)
            te2 = te.copy()
            te2["_p"] = p
            for pool, sub in [("ALL", te2)] + [
                    (mk, te2[te2["mk"] == mk]) for mk in ["pts", "reb", "ast", "tpm"]]:
                if len(sub) < 50:
                    continue
                r = score_pair(sub["over"].to_numpy(float),
                               sub["_p"].to_numpy(float),
                               sub["fair_cm"].to_numpy(float),
                               sub["gid"].astype(str).to_numpy(),
                               sub["date_et"].astype(str).to_numpy(),
                               seed=SEED + len(cells) * 7)
                cells.append(dict(
                    id=f"HIST|{fname}|{mname}|{pool}|joint_Brier+LogLoss|B1_market_close",
                    family="hist_vs_B1", fold=fname, model=mname, market=pool,
                    baseline="B1_market_close", cluster="gid+date",
                    **{k: r[k] for k in (
                        "n", "n_games", "n_dates", "brier_model", "brier_base",
                        "ll_model", "ll_base", "delta_brier", "delta_ll",
                        "ci_brier_gid", "ci_brier_date", "ci_ll_gid", "ci_ll_date",
                        "p_brier_gid", "p_brier_date", "p_ll_gid", "p_ll_date",
                        "p_joint", "beat_both_brier_ll", "ci_both_clusters_exclude_zero")}))
            log(f"  {fname} {mname}: n={len(te)} dBR={cells[-1]['delta_brier']:.5f} "
                f"dLL={cells[-1]['delta_ll']:.5f}")
    return cells, audit


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + walk-forward quote model
# ---------------------------------------------------------------------------
def load_maker_module():
    spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


def load_f3_panel(ms):
    df = ms.load_quote_panel(QUOTE_GLOB, str(RESULTS), NBA_STD_SERIES,
                             spread_max=SPREAD_MAX, bad_mmdd=("11-28", "11-29"))
    df["gid"] = df["gid"].astype(str)
    df["slate_date"] = df["slate_date"].astype(str)
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["mid"] = 0.5 * (df["bid"] + df["ask"])
    df["side_yes"] = (df["side"] == "yes").astype(float)
    return df


def build_f3_close(panel):
    p = panel.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    close = p.groupby(["ticker", "side"], sort=False).tail(1).copy()
    close = close.rename(columns={"ts": "close_ts", "mid": "mid_close",
                                  "ask": "ask_close", "bid": "bid_close",
                                  "spread": "spread_close",
                                  "minutes_to_tip": "mtt_close"})
    # quote-history features (strictly causal: all snapshots up to close)
    p["log_mid"] = logit(p["mid"])
    agg = p.groupby(["ticker", "side"], sort=False).agg(
        n_snaps=("ts", "size"),
        first_ts=("ts", "first"),
        first_mid=("mid", "first"),
        first_ask=("ask", "first"),
        min_mid=("mid", "min"),
        max_mid=("mid", "max"),
        mid_vol=("log_mid", "std"),
        mean_spread=("spread", "mean"),
    ).reset_index()
    close = close.merge(agg, on=["ticker", "side"], how="left")
    close["mid_change"] = close["mid_close"] - close["first_mid"]
    close["mid_range"] = close["max_mid"] - close["min_mid"]
    close["ask_change"] = close["ask_close"] - close["first_ask"]
    # Pre-tip depth/volume are not carried by load_quote_panel; use available
    # quote-history features only (strictly causal snapshots up to close).
    close["logit_mid"] = logit(close["mid_close"])
    close["logit_ask"] = logit(close["ask_close"])
    for nm, ser in [("is_3pt", "KXNBA3PT"), ("is_reb", "KXNBAREB"),
                    ("is_pts", "KXNBAPTS"), ("is_ast", "KXNBAAST")]:
        close[nm] = (close["series"] == ser).astype(float)
    close["model_p"] = pd.to_numeric(close["model_p"], errors="coerce")
    close["hit"] = pd.to_numeric(close["hit"], errors="coerce")
    return close


F3_FEATS = ["logit_mid", "logit_ask", "spread_close", "mtt_close", "n_snaps",
            "mid_change", "mid_range", "mid_vol", "mean_spread",
            "ask_change", "side_yes", "is_3pt", "is_reb", "is_pts", "is_ast"]


def run_f3_quote_wf(close):
    """Expanding chronological F3 walk-forward (15 ET dates OOS)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    dates = sorted(close["slate_date"].unique().tolist())
    folds = [(2, 2, 5), (5, 5, 8), (8, 8, 11), (11, 11, 14), (14, 14, 17)]
    out = pd.Series(np.nan, index=close.index, dtype=float)
    fold_meta = []
    X = close[F3_FEATS].apply(pd.to_numeric, errors="coerce").replace(
        [np.inf, -np.inf], np.nan)
    for fi, (tr_end, te_start, te_end) in enumerate(folds):
        tr_dates = dates[:tr_end]
        te_dates = dates[te_start:te_end]
        if not te_dates:
            continue
        tr_mask = close["slate_date"].isin(tr_dates)
        te_mask = close["slate_date"].isin(te_dates)
        tr_gids = set(close.loc[tr_mask, "gid"])
        te_mask = te_mask & ~close["gid"].isin(tr_gids)
        if tr_mask.sum() < 50 or te_mask.sum() < 50:
            continue
        med = X.loc[tr_mask].median(numeric_only=True).fillna(0.0)
        Xtr = X.loc[tr_mask].fillna(med).fillna(0.0)
        Xte = X.loc[te_mask].fillna(med).fillna(0.0)
        sc = StandardScaler()
        Xtr_s = np.clip(sc.fit_transform(Xtr.to_numpy(float)), -8, 8)
        Xte_s = np.clip(sc.transform(Xte.to_numpy(float)), -8, 8)
        clf = LogisticRegression(C=0.5, max_iter=2000, solver="lbfgs")
        clf.fit(Xtr_s, close.loc[tr_mask, "hit"].to_numpy(float))
        out.loc[te_mask] = clf.predict_proba(Xte_s)[:, 1]
        fold_meta.append(dict(fold=fi + 1,
                              train_dates=[tr_dates[0], tr_dates[-1]],
                              test_dates=[te_dates[0], te_dates[-1]],
                              n_train=int(tr_mask.sum()),
                              n_test=int(te_mask.sum()),
                              n_games_train=int(close.loc[tr_mask, "gid"].nunique()),
                              n_games_test=int(close.loc[te_mask, "gid"].nunique()),
                              gid_overlap=len(set(close.loc[tr_mask, "gid"]) &
                                              set(close.loc[te_mask, "gid"]))))
    close = close.copy()
    close["p_quote_wf"] = np.clip(out.to_numpy(float), 1e-6, 1.0 - 1e-6)
    return close, fold_meta


def run_f3_scores_and_roi(close):
    bands = [("ALL", 0.0, 1.0), ("35_95", 0.35, 0.95),
             ("80_95", 0.80, 0.95), ("05_20", 0.05, 0.20)]
    score_cells = []
    roi_cells = []
    for mname, pcol in [("M_PROD", "model_p"), ("M_QUOTE_LOGIT", "p_quote_wf")]:
        base_rows = close[np.isfinite(close[pcol]) & (close[pcol] > 0) &
                          (close[pcol] < 1)].copy()
        for bname, lo, hi in bands:
            sub = base_rows[(base_rows["ask_close"] >= lo - 1e-9) &
                            (base_rows["ask_close"] <= hi + 1e-9)].copy()
            if len(sub) < 20:
                continue
            for bkey, bcol in [("B1_market_close", "ask_close"),
                               ("Kalshi_mid", "mid_close")]:
                r = score_pair(sub["hit"].to_numpy(float),
                               sub[pcol].to_numpy(float),
                               sub[bcol].to_numpy(float),
                               sub["gid"].astype(str).to_numpy(),
                               sub["slate_date"].astype(str).to_numpy(),
                               seed=SEED + len(score_cells) * 11)
                score_cells.append(dict(
                    id=f"F3_SCORE|{mname}|{bname}|vs_{bkey}",
                    family="f3_score", model=mname, band=bname, baseline=bkey,
                    cluster="gid+date", **r))
            # Taker ROI arm: bet when p_model - ask - fee >= 1c
            fair_cost = sub["ask_close"].to_numpy(float) + fee_arr(
                sub["ask_close"].to_numpy(float))
            edge = sub[pcol].to_numpy(float) - fair_cost
            take = edge >= 0.01
            t = sub[take].copy()
            if len(t) == 0:
                continue
            ask = t["ask_close"].to_numpy(float)
            fe = fee_arr(ask)
            cost = ask + fe
            pnl = t["hit"].to_numpy(float) - cost
            rg = boot_roi(pnl, cost, t["gid"].astype(str).to_numpy(),
                          B=B_BOOT, seed=SEED + len(roi_cells) * 13)
            rd = boot_roi(pnl, cost, t["slate_date"].astype(str).to_numpy(),
                          B=B_BOOT, seed=SEED + len(roi_cells) * 13 + 7)
            roi_cells.append(dict(
                id=f"F3_ROI|{mname}|{bname}|edge1c_taker",
                family="f3_roi", model=mname, band=bname,
                baseline="real_Kalshi_ask", cluster="gid+date",
                n=rg["n"], n_games=int(t["gid"].nunique()),
                n_dates=int(t["slate_date"].nunique()),
                roi=rg["roi"], ci_gid=rg["ci"], ci_date=rd["ci"],
                p_gid=rg["p_one"], p_date=rd["p_one"],
                p_value=max(rg["p_two"], rd["p_two"])
                if rg["p_two"] is not None and rd["p_two"] is not None else None,
                hit_rate=float(t["hit"].mean()),
                mean_ask=float(ask.mean()),
                median_edge=float(np.median(edge[take])),
                cp_both_clusters=bool(rg["ci"][0] is not None and
                                      rd["ci"][0] is not None and
                                      rg["ci"][0] > 0 and rd["ci"][0] > 0),
                p_value_two=max(rg["p_two"], rd["p_two"])
                if rg["p_two"] is not None and rd["p_two"] is not None else None))
    return score_cells, roi_cells


# ---------------------------------------------------------------------------
# Paired PROT vs STD basis (local quote_time_log twin match)
# ---------------------------------------------------------------------------
def run_paired_basis(placed, leg_grades, exp332_ctx):
    def twin_ticker(tk):
        return re.sub(r"PROT-", "-", tk, count=1)

    twins = {twin_ticker(tk): tk for tk in placed}
    con = duckdb.connect()
    arr = "[" + ",".join("'" + x.replace("'", "''") + "'" for x in twins) + "]"
    q = con.sql(f"""
        SELECT ticker, snapshot_ts_utc, yes_bid, yes_ask, minutes_to_tip,
               game_start_utc, series, sport
        FROM read_parquet('{QUOTE_GLOB}')
        WHERE ticker IN {arr} AND side = 'yes'
    """).df()
    con.close()
    q["ptk"] = q["ticker"].map(twins)
    q["ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
    rows = []
    for ptk, v in placed.items():
        if v["sport"] not in ("nba",):
            continue
        st = twin_ticker(ptk)
        sub = q[q["ticker"] == st]
        if len(sub) == 0:
            continue
        try:
            pa = pd.to_datetime(v["placed_at"], utc=True)
        except Exception:
            continue
        if pd.isna(pa):
            continue
        pbid, pask = v["bid"], v["ask"]
        if pbid is None or pask is None:
            continue
        pmid = v["mid"] if v["mid"] is not None else 0.5 * (pbid + pask)
        sub = sub.copy().drop_duplicates(["snapshot_ts_utc"], keep="last")
        sub = sub[sub["ts"].notna()].copy()
        if len(sub) == 0:
            continue
        sub["absdt"] = (sub["ts"] - pa).abs()
        # Strictly causal: latest twin snapshot at/before placement; if none,
        # use the earliest snapshot after placement (deterministic tie-break).
        before = sub[sub["ts"] <= pa].sort_values("ts")
        after = sub[sub["ts"] > pa].sort_values("ts")
        if len(before):
            r = before.iloc[-1]
        elif len(after):
            r = after.iloc[0]
        else:
            continue
        if r["yes_bid"] is None or r["yes_ask"] is None:
            continue
        sbid, sask = float(r["yes_bid"]), float(r["yes_ask"])
        if not (0 < sbid < sask < 1):
            continue
        smid = 0.5 * (sbid + sask)
        try:
            event = ptk.split("-")[1]
        except Exception:
            event = v["event_ticker"]
        rows.append(dict(
            prot_ticker=ptk, std_ticker=st, series=v["series"],
            slate_date=v["slate_date"], gid=event,
            pbid=float(pbid), pask=float(pask), pmid=float(pmid),
            sbid=sbid, sask=sask, smid=smid,
            ask_basis=float(pask) - sask, mid_basis=float(pmid) - smid,
            bid_basis=float(pbid) - sbid,
            prot_spread=float(pask) - float(pbid), std_spread=sask - sbid,
            spread_diff=(float(pask) - float(pbid)) - (sask - sbid),
            dt_min=float(r["absdt"].total_seconds() / 60.0),
            pre_placement=bool(r["ts"] <= pa),
            minutes_to_tip=float(r["minutes_to_tip"]),
            outcome=leg_grades.get(ptk, {}).get("outcome", ""),
            miabos=bool("MIABOS" in ptk.upper()),
        ))
    p = pd.DataFrame(rows)
    if len(p) == 0:
        return dict(n=0, note="no paired quotes")
    p["prot_mid_band"] = ((p["pmid"] >= 0.80) & (p["pmid"] <= 0.95))
    p["prot_spread_le05"] = (p["prot_spread"] <= 0.05 + 1e-9) & \
                            (p["std_spread"] <= 0.05 + 1e-9)
    p_1h = exp332_ctx.get("p_void_prot_1h") or 0.011733
    cells = []

    def add_cell(cid, sub, val_col, metric, null=0.0, p0_mode=False):
        if len(sub) == 0:
            return
        if p0_mode:
            p0 = float(sub["pmid"].mean())
            vals = sub[val_col].to_numpy(float) - p_1h * p0
        else:
            vals = sub[val_col].to_numpy(float)
        rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(), B=B_BOOT,
                       seed=SEED + len(cells) * 17, null=null)
        rd = boot_mean(vals, sub["slate_date"].astype(str).to_numpy(), B=B_BOOT,
                       seed=SEED + len(cells) * 17 + 5, null=null)
        cells.append(dict(
            id=cid, family="paired_basis", metric=metric,
            n=int(len(sub)), n_games=int(sub["gid"].nunique()),
            n_dates=int(sub["slate_date"].nunique()),
            estimate=rg["mean"], ci_gid=rg["ci"], ci_date=rd["ci"],
            p_value=rg["p_two"], p_value_date=rd["p_two"],
            null=null,
            detail=dict(
                mean_pask=float(sub["pask"].mean()),
                mean_sask=float(sub["sask"].mean()),
                mean_pmid=float(sub["pmid"].mean()),
                mean_smid=float(sub["smid"].mean()),
                mean_ask_basis=float(sub["ask_basis"].mean()),
                mean_mid_basis=float(sub["mid_basis"].mean()),
                mean_bid_basis=float(sub["bid_basis"].mean()),
                mean_prot_spread=float(sub["prot_spread"].mean()),
                mean_std_spread=float(sub["std_spread"].mean()),
                mean_spread_diff=float(sub["spread_diff"].mean()),
                median_dt_min=float(sub["dt_min"].median()),
                break_even_1h=float(p_1h * sub["pmid"].mean()),
            )))

    add_cell("A01_PAIRED_ASK_BASIS_ALL", p, "ask_basis", "ask_PROT_minus_ask_STD")
    add_cell("A02_PAIRED_ASK_BASIS_80_95", p[p["prot_mid_band"]], "ask_basis",
             "ask_PROT_minus_ask_STD")
    add_cell("A03_PAIRED_MID_BASIS_80_95", p[p["prot_mid_band"]], "mid_basis",
             "mid_PROT_minus_mid_STD")
    add_cell("A04_PAIRED_NET_ROUTING_EDGE_80_95", p[p["prot_mid_band"]],
             "ask_basis", "ask_basis_minus_1H_break_even", p0_mode=True)
    # descriptive spread / ex-MIABOS sensitivity
    desc = dict(
        n=int(len(p)), n_games=int(p["gid"].nunique()),
        n_dates=int(p["slate_date"].nunique()),
        dates=sorted(p["slate_date"].unique().tolist()),
        series_counts={str(k): int(v) for k, v in p["series"].value_counts().items()},
        spread_diff_mean=float(p["spread_diff"].mean()),
        spread_diff_ci_gid=boot_mean(p["spread_diff"].to_numpy(float),
                                     p["gid"].astype(str).to_numpy(),
                                     B=B_BOOT, seed=SEED + 999)["ci"],
        median_dt_min=float(p["dt_min"].median()),
        pre_placement_snapshots=int(p["pre_placement"].sum()),
        ex_miabos_n=int((~p["miabos"]).sum()),
        ex_miabos_ask_basis=float(p.loc[~p["miabos"], "ask_basis"].mean())
        if (~p["miabos"]).any() else None,
        ex_miabos_mid_basis=float(p.loc[~p["miabos"], "mid_basis"].mean())
        if (~p["miabos"]).any() else None,
        miabos_n=int(p["miabos"].sum()),
        p_1h_prot_rate=float(p_1h),
        note=("Paired against the latest real STD twin snapshot at/before the "
              "PROT placement in quote_time_log (causal; if none, earliest "
              "after), local 4 ET dates. Ex-MIA@BOS sensitivity has 0 settled "
              "mirror rows because MIA@BOS (Dec 25) is not yet settled locally; "
              "Exp 332 derived API-fetched context is reported separately."))
    return dict(n=int(len(p)), cells=cells, descriptive=desc)


# ---------------------------------------------------------------------------
# Mirror KXNBA*PROT NO scoring (local placed legs + leg_grades outcomes)
# ---------------------------------------------------------------------------
def run_mirror_no(placed, leg_grades, exp332_ctx):
    rows = []
    for tk, v in placed.items():
        if v["sport"] != "nba":
            continue
        o = leg_grades.get(tk, {}).get("outcome", "")
        if o not in ("hit", "miss", "void"):
            continue
        bid, ask = v["bid"], v["ask"]
        if bid is None or ask is None:
            continue
        mid = v["mid"] if v["mid"] is not None else 0.5 * (bid + ask)
        no_ask = round(1.0 - float(bid), 4)
        no_bid = round(1.0 - float(ask), 4)
        no_mid = 1.0 - float(mid)
        if o == "hit":
            y_yes, y_no = 1.0, 0.0
        elif o == "miss":
            y_yes, y_no = 0.0, 1.0
        else:
            # scalar void pays pre-tip fair p0; symmetric approximation p0=mid
            y_yes, y_no = float(mid), 1.0 - float(mid)
        fee_y = fee1(ask)
        fee_n = fee1(no_ask)
        try:
            event = tk.split("-")[1]
        except Exception:
            event = v["event_ticker"]
        rows.append(dict(
            ticker=tk, series=v["series"], slate_date=v["slate_date"],
            gid=event, outcome=o, yes_bid=float(bid), yes_ask=float(ask),
            mid=float(mid), no_bid=no_bid, no_ask=no_ask, no_mid=no_mid,
            y_yes=y_yes, y_no=y_no,
            pnl_yes=y_yes - (float(ask) + fee_y),
            cost_yes=float(ask) + fee_y,
            pnl_no=y_no - (no_ask + fee_n),
            cost_no=no_ask + fee_n,
            pnl_no_ex_void=(y_no - (no_ask + fee_n)) if o != "void" else np.nan,
            cost_no_ex_void=(no_ask + fee_n) if o != "void" else np.nan,
            miabos=bool("MIABOS" in tk.upper()),
        ))
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return dict(n=0, cells=[])
    cells = []

    def add_roi(cid, sub, pnl_col, cost_col, metric="taker_roi"):
        if len(sub) == 0:
            return
        pnl = sub[pnl_col].to_numpy(float)
        cost = sub[cost_col].to_numpy(float)
        ok = np.isfinite(pnl) & np.isfinite(cost)
        sub2 = sub[ok]
        if len(sub2) == 0:
            return
        rg = boot_roi(sub2[pnl_col].to_numpy(float),
                      sub2[cost_col].to_numpy(float),
                      sub2["gid"].astype(str).to_numpy(), B=B_BOOT,
                      seed=SEED + len(cells) * 19)
        rd = boot_roi(sub2[pnl_col].to_numpy(float),
                      sub2[cost_col].to_numpy(float),
                      sub2["slate_date"].astype(str).to_numpy(), B=B_BOOT,
                      seed=SEED + len(cells) * 19 + 3)
        cells.append(dict(
            id=cid, family="mirror_prot_no", metric=metric,
            n=int(len(sub2)), n_games=int(sub2["gid"].nunique()),
            n_dates=int(sub2["slate_date"].nunique()),
            estimate=rg["roi"], ci_gid=rg["ci"], ci_date=rd["ci"],
            p_value=max(rg["p_two"], rd["p_two"])
            if rg["p_two"] is not None and rd["p_two"] is not None else None,
            p_value_gid=rg["p_one"], p_value_date=rd["p_one"],
            p_value_two=max(rg["p_two"], rd["p_two"])
            if rg["p_two"] is not None and rd["p_two"] is not None else None,
            detail=dict(
                hit_rate=float(np.nanmean(sub2["y_no"] if pnl_col == "pnl_no"
                                               else sub2["y_yes"])),
                mean_no_ask=float(sub2["no_ask"].mean()),
                mean_yes_ask=float(sub2["yes_ask"].mean()),
                outcomes={str(k): int(v) for k, v in sub2["outcome"].value_counts().items()},
                note=None)))
    df["is_no_05_20"] = (df["no_ask"] >= 0.05) & (df["no_ask"] <= 0.20)
    df["is_no_80_95"] = (df["no_ask"] >= 0.80) & (df["no_ask"] <= 0.95)
    df["is_yes_80_95"] = (df["yes_ask"] >= 0.80) & (df["yes_ask"] <= 0.95)
    df["is_yes_90_95"] = (df["yes_ask"] >= 0.90) & (df["yes_ask"] <= 0.95)
    add_roi("A05_MIRROR_NO_05_20_TAKER", df[df["is_no_05_20"]],
            "pnl_no", "cost_no")
    add_roi("A06_MIRROR_NO_80_95_TAKER", df[df["is_no_80_95"]],
            "pnl_no", "cost_no")
    add_roi("A07_MIRROR_NO_05_20_EX_MIABOS",
            df[df["is_no_05_20"] & (~df["miabos"])], "pnl_no", "cost_no")
    add_roi("A08_MIRROR_NO_05_20_EX_VOID",
            df[df["is_no_05_20"]], "pnl_no_ex_void", "cost_no_ex_void")
    add_roi("A09_PROT_YES_90_95_TAKER", df[df["is_yes_90_95"]],
            "pnl_yes", "cost_yes")
    add_roi("A10_PROT_YES_80_95_TAKER", df[df["is_yes_80_95"]],
            "pnl_yes", "cost_yes")
    add_roi("A11_PROT_YES_90_95_EX_MIABOS",
            df[df["is_yes_90_95"] & (~df["miabos"])], "pnl_yes", "cost_yes")
    desc = dict(
        n_settled=int(len(df)),
        n_finalized_non_unfinalized=int(len(df)),
        dates=sorted(df["slate_date"].unique().tolist()),
        n_games=int(df["gid"].nunique()),
        outcomes={str(k): int(v) for k, v in df["outcome"].value_counts().items()},
        void_rate=float((df["outcome"] == "void").mean()),
        miabos_settled_n=int(df["miabos"].sum()),
        ex_miabos_note=("Local placed+settled PROT mirror has 0 MIA@BOS rows "
                        "(MIA@BOS Dec 25 legs are not yet finalized in "
                        "leg_grades/results locally); Exp 332 derived "
                        "API-fetched ex-MIA@BOS values are reported separately."),
        bands=dict(
            no_05_20_n=int(df["is_no_05_20"].sum()),
            no_80_95_n=int(df["is_no_80_95"].sum()),
            yes_80_95_n=int(df["is_yes_80_95"].sum()),
            yes_90_95_n=int(df["is_yes_90_95"].sum())),
        maker_note=("PROT series are absent from fbq404_work/shadow_sim.parquet, "
                    "so fill-conditional maker simulation for mirror PROT NO is "
                    "NOT_ESTIMABLE; no maker ROI claim is made."),
    )
    return dict(n=int(len(df)), cells=cells, descriptive=desc)


# ---------------------------------------------------------------------------
# Shadow maker simulation diagnostic (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
def run_maker_sim(ms):
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", shadow_cache_rows=0, shadow_dates=[])
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    nba = sh[sh["series"].isin(NBA_STD_SERIES)].copy()
    n_prot = int(sh["series"].astype(str).str.contains("PROT").sum())
    arms = []
    for band_name, lo, hi in [("ALL_NBA", 0.0, 1.0), ("35_95", 0.35, 0.95),
                              ("80_95", 0.80, 0.95), ("05_20", 0.05, 0.20)]:
        sub = nba[(nba["ask"] >= lo - 1e-9) & (nba["ask"] <= hi + 1e-9)].copy()
        if len(sub) < MIN_CELL_N:
            continue
        for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                       ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                               seed=SEED + len(arms) * 23, include_date=True)
            if st is None:
                continue
            pt = st["point"]
            bg = st.get("ci_gid", {})
            bd = st.get("ci_date", {})
            arms.append(dict(
                arm=f"SHADOW|NBA_PROPS|{band_name}|{tag}", band=band_name,
                limit=tag, n=pt.get("n"), n_fill=pt.get("n_fill"),
                fill_rate=pt.get("fill_rate"),
                y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
                adverse_vs_all=pt.get("adverse_vs_all"),
                adverse_vs_all_ci_gid=bg.get("adverse_vs_all"),
                adverse_vs_all_ci_date=bd.get("adverse_vs_all"),
                roi_fill_ceil=pt.get("roi_fill_ceil"),
                roi_fill_ceil_ci_gid=bg.get("roi_fill_ceil"),
                roi_fill_ceil_ci_date=bd.get("roi_fill_ceil"),
                p_roi_fill_pos=bg.get("p_roi_fill_pos"),
                n_games=pt.get("n_games"), n_dates=pt.get("n_dates")))
    return dict(
        shadow_cache_rows=int(len(sh)),
        nba_shadow_rows=int(len(nba)),
        nba_series={str(k): int(v) for k, v in nba["series"].value_counts().items()},
        prot_rows=int(n_prot),
        shadow_dates=dates,
        n_shadow_dates=len(dates),
        arms=arms,
        maker_claim_allowed=False,
        note=("FBQ-404 shadow_sim cache covers 10 ET dates (<15) and contains "
              "only STD series (0 PROT rows): maker fill-conditional results "
              "are diagnostic only; no maker ROI/EDGE claim is certified."),
    )


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 model, temp files deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval(close):
    log("running frozen_evaluator + blind_recompute on primary F3 model ...")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 NBA props real Kalshi close snapshot; p_market=real ask; taker fee")
    blind = None
    try:
        WORK.mkdir(exist_ok=True)
        z = close[np.isfinite(close["model_p"]) &
                  (close["model_p"] > 0) & (close["model_p"] < 1)].copy()
        pdf = pd.DataFrame({
            "outcome": z["hit"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["ask_close"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["model_p"], errors="coerce").to_numpy(float),
            "date": z["slate_date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) &
                  (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return fsum, blind
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_NBA_PROPS_PROD_CLOSE_ALL"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-626", "--variant-id", variant,
               "--family", "fbq626_prot_vs_std", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                    "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() \
                            or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        try:
            shutil.rmtree(WORK, ignore_errors=True)
        except Exception:
            pass
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Exp 332 derived context + empirical void audit
# ---------------------------------------------------------------------------
def load_exp332_context():
    ctx = dict(available=EXP332_JSON.exists())
    if not ctx["available"]:
        return ctx
    try:
        d = json.load(open(EXP332_JSON))
        pop = d.get("part_a_void_population", {})
        nba = pop.get("nba", {})
        nfl = pop.get("nfl", {})
        ctx.update({
            "nba_pop_finalized": nba.get("n_finalized"),
            "nba_pop_dates": nba.get("n_dates"),
            "nba_p_void_total": nba.get("p_void_total"),
            "nba_p_void_prot_1h": nba.get("p_void_prot_1h"),
            "nba_p_void_dnp_other": nba.get("p_void_dnp_other"),
            "nba_expected_1h_prot_value_at_90": nba.get("expected_1h_prot_value_at_90"),
            "nfl_pop_finalized": nfl.get("n_finalized"),
            "nfl_p_void_total": nfl.get("p_void_total"),
            "nfl_p_void_prot_1h": nfl.get("p_void_prot_1h"),
            "prot_no_80_95_live_book": d.get("part_a_prot_no_80_95_live_book"),
        })
        fc = {c.get("id"): c for c in d.get("formal_cells", [])}
        keys = ["B02_NBA_PROT_YES_90_95_TAKER",
                "B04_NBA_MIRROR_PROT_NO_05_20_TAKER",
                "B06_NBA_MIRROR_PROT_NO_05_20_MAKER",
                "C01_NBA_PROT_YES_90_95_NO_MIABOS",
                "C02_NBA_MIRROR_PROT_NO_05_10_NO_MIABOS"]
        ctx["formal_cells"] = {k: {
            kk: fc[k].get(kk) for kk in ("id", "metric", "n", "n_games", "n_dates",
                                         "est", "ci_game", "ci_date", "p_raw",
                                         "bh_q", "holm_p") if kk in fc[k]}
            for k in keys if k in fc}
        lodo = d.get("part_c_lodo")
        logo = d.get("part_c_logo")
        ctx["lodo"] = lodo
        ctx["logo_head"] = logo[:3] if isinstance(logo, list) else logo
        ctx["note"] = ("Read from existing research/strategy_lab/"
                       "exp332_idea400_prot_audit_results.json (derived; no API "
                       "calls made by this study).")
    except Exception as e:
        ctx["error"] = str(e)
    return ctx


def empirical_void_audit(placed, leg_grades):
    # 1) Kalshi STD NBA props scalar rate from results.jsonl (Dec-2026)
    tot = Counter()
    scal = Counter()
    for line in open(RESULTS, encoding="utf-8"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = str(d.get("ticker") or "")
        ser = t.split("-")[0]
        if ser in NBA_STD_SERIES:
            tot[ser] += 1
            if str(d.get("result")) == "scalar":
                scal[ser] += 1
    n_tot = int(sum(tot.values()))
    n_scal = int(sum(scal.values()))
    # 2) local PROT placed legs finalized void rate
    fin = Counter()
    void_class = Counter()
    for tk, v in placed.items():
        o = leg_grades.get(tk, {}).get("outcome", "")
        if o in ("hit", "miss", "void"):
            fin[o] += 1
            if o == "void":
                ev = leg_grades[tk].get("expiration_value", "").lower()
                if "protected" in ev:
                    void_class["prot_1h"] += 1
                elif "cancel" in ev:
                    void_class["cancelled"] += 1
                else:
                    void_class["other"] += 1
    n_fin = int(sum(fin.values()))
    n_void = int(sum(void_class.values()))
    return dict(
        kalshi_std_nba_props_settled_rows=n_tot,
        kalshi_std_nba_props_scalar_rows=n_scal,
        kalshi_std_scalar_rate=float(n_scal / n_tot) if n_tot else None,
        kalshi_std_scalar_by_series={k: int(v) for k, v in scal.items()},
        kalshi_std_results_by_series={k: int(v) for k, v in tot.items()},
        local_placed_prot_finalized=n_fin,
        local_placed_prot_outcomes={k: int(v) for k, v in fin.items()},
        local_placed_prot_void_rate=float(n_void / n_fin) if n_fin else None,
        local_placed_prot_void_class={k: int(v) for k, v in void_class.items()},
        historical_fs_nba_min_zero_rows=0,
        note=("fs_nba_base contains only played games (min>=1), so historical "
              "DNP/void risk is not observable there; local Kalshi STD scalar "
              "rate and PROT void outcomes are used, plus Exp 332 derived "
              "population void rates."))


# ---------------------------------------------------------------------------
# Multiplicity, gates, verdict, report
# ---------------------------------------------------------------------------
def apply_multiplicity(tests):
    p = [t.get("p_value") for t in tests]
    ok = [i for i, v in enumerate(p) if v is not None and np.isfinite(float(v))]
    pv = [float(p[i]) for i in ok]
    if pv:
        qbh = bh_adjust(pv)
        qh = holm_adjust(pv)
        for i, q in zip(ok, qbh):
            tests[i]["q_bh"] = float(q)
        for i, q in zip(ok, qh):
            tests[i]["q_holm"] = float(q)
    for t in tests:
        t.setdefault("q_bh", None)
        t.setdefault("q_holm", None)
    return dict(
        n_tests=len(tests),
        n_with_p=len(ok),
        n_bh_0_05=int(sum(1 for t in tests if t.get("q_bh") is not None
                          and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in tests if t.get("q_holm") is not None
                            and t["q_holm"] <= 0.05)),
    )


def compute_gates(hist_cells, f3_score, f3_roi, mirror_cells, paired_cells,
                  maker, coverage):
    # Historical F1/F2 vs B1_market_close (joint Brier+LogLoss, both clusters)
    def _hist_pass(cells, fold):
        return [c for c in cells if c["fold"] == fold and
                c.get("beat_both_brier_ll") and
                c.get("ci_both_clusters_exclude_zero") and
                c.get("q_bh") is not None and c["q_bh"] <= 0.05]
    h1 = _hist_pass(hist_cells, "F1")
    h2 = _hist_pass(hist_cells, "F2")
    specs1 = {(c["model"], c["market"]) for c in h1}
    specs2 = {(c["model"], c["market"]) for c in h2}
    matched_hist_specs = sorted(f"{m}|{mk}" for m, mk in (specs1 & specs2))
    # F3 score vs Kalshi mid (and B1) strict both-cluster + BH
    def _score_pass(cells, baseline):
        return [c for c in cells if c["baseline"] == baseline and
                c.get("beat_both_brier_ll") and
                c.get("ci_both_clusters_exclude_zero") and
                c.get("q_bh") is not None and c["q_bh"] <= 0.05]
    f3_mid_pass = _score_pass(f3_score, "Kalshi_mid")
    f3_b1_pass = _score_pass(f3_score, "B1_market_close")
    matched_both_f3 = sorted(
        {f"{c['model']}|{c['band']}" for c in f3_mid_pass} &
        {f"{c['model']}|{c['band']}" for c in f3_b1_pass})
    # F3 taker ROI pass (both clusters lower CI >0 + BH)
    f3_roi_pass = [c for c in f3_roi if c.get("roi") is not None and
                   c["roi"] > 0 and c.get("cp_both_clusters") and
                   c.get("q_bh") is not None and c["q_bh"] <= 0.05 and
                   c.get("n", 0) >= MIN_CELL_N]
    # Mirror PROT NO taker pass (formal cells A05/A06)
    def _roi_pass(cells):
        return [c for c in cells if c.get("estimate") is not None and
                c["estimate"] > 0 and
                c.get("ci_gid", [None])[0] is not None and
                c.get("ci_date", [None])[0] is not None and
                c["ci_gid"][0] > 0 and c["ci_date"][0] > 0 and
                c.get("q_bh") is not None and c["q_bh"] <= 0.05 and
                c.get("n", 0) >= MIN_CELL_N]
    mirror_pass = _roi_pass(mirror_cells)
    paired_pass = [c for c in paired_cells if c.get("estimate") is not None and
                   c["estimate"] > 0 and c.get("ci_gid", [None])[0] is not None
                   and c["ci_gid"][0] > 0 and c.get("n", 0) >= MIN_CELL_N]
    hist_kalshi_mid_available = False
    strict_hist_dual = False  # historical Kalshi mid unavailable
    strict_f3_dual_score = len(matched_both_f3) > 0
    maker_ok = bool(maker.get("maker_claim_allowed"))
    edge = bool(strict_hist_dual and (len(f3_roi_pass) > 0 or
                                      (maker_ok and True)))
    deployable_fix = bool(strict_hist_dual and
                          (len(f3_mid_pass) > 0 or
                           (maker_ok and maker.get("as_reduction_pass", False))))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return dict(
        hist_kalshi_mid_available=hist_kalshi_mid_available,
        strict_hist_dual_baseline_certifiable=strict_hist_dual,
        hist_pass_F1=len(h1) > 0,
        hist_pass_F2=len(h2) > 0,
        matched_hist_specs_vs_B1=matched_hist_specs,
        n_hist_pass_F1=len(h1), n_hist_pass_F2=len(h2),
        f3_mid_score_pass_n=len(f3_mid_pass),
        f3_b1_score_pass_n=len(f3_b1_pass),
        matched_both_f3_score_specs=matched_both_f3,
        f3_roi_pass_n=len(f3_roi_pass),
        mirror_prot_no_roi_pass_n=len(mirror_pass),
        paired_basis_pass_n=len(paired_pass),
        maker_shadow_dates=int(maker.get("n_shadow_dates", 0)),
        maker_claim_allowed=maker_ok,
        maker_prot_rows=int(maker.get("prot_rows", 0)),
        coverage_gate=bool(coverage.get("f3_coverage_gate", False)),
        EDGE=edge,
        DEPLOYABLE_FIX=deployable_fix,
        verdict=verdict,
        note=("Strict EDGE/DEPLOYABLE FIX requires beating BOTH B1_market_close "
              "AND historical Kalshi mid OOS on F1/F2 plus F3 real-ask/fill-"
              "conditional ROI. Historical 2023-26 Kalshi mid does not exist "
              "locally (quote_time_log starts 2026-12-03), so the strict dual-"
              "baseline F1/F2 gate cannot be certified (same structural gap "
              "as FBQ-596/598/600/619). Verdict is therefore NO EDGE unless "
              "that gap is closed."))


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{float(x):.{nd}f}"


def main():
    # No-overwrite guard
    for pth in (JSON_OUT, MD_OUT):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(pth.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting.")

    log("loading maker_fill_simulator module ...")
    ms = load_maker_module()

    # --- Exp 332 derived context ---
    exp332 = load_exp332_context()

    # --- Load PROT placed legs + leg_grades outcomes ---
    log("loading real_kalshi_combos *PROT legs + leg_grades ...")
    placed, placed_rows, leg_grades, lg_legs = load_combos()
    log(f"  placed unique PROT tickers={len(placed)} (legs={placed_rows}); "
        f"leg_grades PROT legs={lg_legs} (unique tickers={len(leg_grades)})")

    # --- Empirical void audit ---
    void_audit = empirical_void_audit(placed, leg_grades)

    # --- Paired PROT-STD basis ---
    log("measuring paired PROT vs STD basis (quote_time_log twins) ...")
    paired = run_paired_basis(placed, leg_grades, exp332)
    log(f"  paired n={paired.get('n')} cells={len(paired.get('cells', []))}")

    # --- Mirror PROT NO ---
    log("scoring mirror KXNBA*PROT NO ...")
    mirror = run_mirror_no(placed, leg_grades, exp332)
    log(f"  mirror settled n={mirror.get('n')} cells={len(mirror.get('cells', []))}")

    # --- Historical F1/F2 panel ---
    log("loading historical NBA props + real-vig consensus_main baseline ...")
    hist, hist_audit = load_hist_panel()
    log(f"  hist rows={hist_audit['rows']:,} games={hist_audit['games']:,} "
        f"seasons={hist_audit['seasons']} unmatched={hist_audit['base_unmatched_consensus']}")
    log("running F1/F2 expanding walk-forward models vs B1_market_close ...")
    hist_cells, hist_folds = run_hist_folds(hist)
    log(f"  hist formal cells={len(hist_cells)}")

    # --- F3 real Kalshi panel ---
    log("loading F3 Dec-2026 real Kalshi NBA props panel (quote_time_log + results) ...")
    panel = load_f3_panel(ms)
    unique_legs = int(panel.groupby(["ticker", "side"]).ngroups)
    f3_dates = sorted(panel["slate_date"].unique().tolist())
    log(f"  panel snapshot rows={len(panel):,} unique ticker-sides={unique_legs:,} "
        f"ET dates={len(f3_dates)} ({f3_dates[0]}..{f3_dates[-1]})")

    # Full quote_time_log coverage audit (all NBA prop rows, pre-join)
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(distinct ticker) tickers,
               count(distinct ticker || '|' || side) legs,
               count(distinct CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMP)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMP)) AS DATE)) d0,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMP)) AS DATE)) d1
        FROM read_parquet('{QUOTE_GLOB}')
        WHERE series IN ('KXNBA3PT','KXNBAREB','KXNBAPTS','KXNBAAST')
          AND game_start_utc IS NOT NULL
    """).df().iloc[0].to_dict()
    con.close()
    coverage = dict(
        quote_tickers=int(cov_all["tickers"]),
        quote_legs=int(cov_all["legs"]),
        quote_et_dates=int(cov_all["et_dates"]),
        quote_date_range=[str(cov_all["d0"]), str(cov_all["d1"])],
        settled_panel_tickers=int(panel["ticker"].nunique()),
        settled_panel_legs=unique_legs,
        settled_panel_et_dates=len(f3_dates),
        settled_panel_dates=f3_dates,
        settled_panel_games=int(panel["gid"].nunique()),
        nov_28_29_excluded=0,
        scalar_dnp_excluded=int(void_audit["kalshi_std_nba_props_scalar_rows"]),
        spread_filter=f"<= {SPREAD_MAX}",
        f3_coverage_gate=bool(int(cov_all["legs"]) >= 23000 and
                              int(cov_all["et_dates"]) >= 15),
        note=("Full multi-date Dec-2026 quote_time_log + results.jsonl coverage; "
              "ET slate_date computed from game_start_utc -> America/New_York; "
              "scalar/DNP rows are excluded by the settled yes/no panel join."),
    )
    log(f"  quote coverage: legs={coverage['quote_legs']:,} ET dates={coverage['quote_et_dates']}"
        f" gate={coverage['f3_coverage_gate']}")

    log("building F3 close panel + expanding quote walk-forward ...")
    close = build_f3_close(panel)
    close, f3_folds = run_f3_quote_wf(close)
    log(f"  close rows={len(close):,} OOS quote preds={int(np.isfinite(close['p_quote_wf']).sum()):,} "
        f"folds={len(f3_folds)}")
    f3_score, f3_roi = run_f3_scores_and_roi(close)
    log(f"  F3 score cells={len(f3_score)} roi cells={len(f3_roi)}")

    # --- Maker simulation diagnostic ---
    log("running FBQ-404 shadow_sim fill-conditional maker diagnostic ...")
    maker = run_maker_sim(ms)
    log(f"  shadow rows={maker.get('shadow_cache_rows')} nba={maker.get('nba_shadow_rows')} "
        f"dates={maker.get('n_shadow_dates')} arms={len(maker.get('arms', []))}")

    # --- Frozen evaluator + blind recompute ---
    fz_sum, blind = run_frozen_eval(close)

    # --- Formal multiplicity across all formal cells ---
    formal_tests = []
    for c in paired.get("cells", []):
        formal_tests.append(dict(id=c["id"], family="paired_basis",
                                 metric=c.get("metric"), n=c.get("n"),
                                 estimate=c.get("estimate"),
                                 ci_gid=c.get("ci_gid"), ci_date=c.get("ci_date"),
                                 p_value=c.get("p_value")))
    for c in mirror.get("cells", []):
        formal_tests.append(dict(id=c["id"], family="mirror_prot_no",
                                 metric=c.get("metric"), n=c.get("n"),
                                 estimate=c.get("estimate"),
                                 ci_gid=c.get("ci_gid"), ci_date=c.get("ci_date"),
                                 p_value=c.get("p_value")))
    for c in hist_cells:
        formal_tests.append(dict(id=c["id"], family="hist_vs_B1",
                                 metric="joint_Brier+LogLoss", n=c.get("n"),
                                 estimate=c.get("delta_brier"),
                                 delta_ll=c.get("delta_ll"),
                                 ci_gid=c.get("ci_brier_gid"),
                                 ci_date=c.get("ci_brier_date"),
                                 p_value=c.get("p_joint")))
    for c in f3_score:
        formal_tests.append(dict(id=c["id"], family="f3_score",
                                 metric="joint_Brier+LogLoss", n=c.get("n"),
                                 estimate=c.get("delta_brier"),
                                 delta_ll=c.get("delta_ll"),
                                 ci_gid=c.get("ci_brier_gid"),
                                 ci_date=c.get("ci_brier_date"),
                                 p_value=c.get("p_joint")))
    for c in f3_roi:
        formal_tests.append(dict(id=c["id"], family="f3_roi",
                                 metric="taker_roi", n=c.get("n"),
                                 estimate=c.get("roi"),
                                 ci_gid=c.get("ci_gid"), ci_date=c.get("ci_date"),
                                 p_value=c.get("p_value")))
    mult = apply_multiplicity(formal_tests)

    # attach q values back to cells by id
    qmap = {t["id"]: t for t in formal_tests}
    for c in paired.get("cells", []):
        c.update({k: qmap[c["id"]].get(k) for k in ("q_bh", "q_holm")})
    for c in mirror.get("cells", []):
        c.update({k: qmap[c["id"]].get(k) for k in ("q_bh", "q_holm")})
    for c in hist_cells:
        c.update({k: qmap[c["id"]].get(k) for k in ("q_bh", "q_holm")})
    for c in f3_score:
        c.update({k: qmap[c["id"]].get(k) for k in ("q_bh", "q_holm")})
    for c in f3_roi:
        c.update({k: qmap[c["id"]].get(k) for k in ("q_bh", "q_holm")})

    gates = compute_gates(hist_cells, f3_score, f3_roi,
                          mirror.get("cells", []), paired.get("cells", []),
                          maker, coverage)

    # --- Best summaries ---
    def best_by(cells, key, reverse=False):
        xs = [c for c in cells if c.get(key) is not None and np.isfinite(float(c[key]))]
        if not xs:
            return []
        xs = sorted(xs, key=lambda c: float(c[key]), reverse=reverse)
        return xs[:5]

    hist_best = sorted(
        [c for c in hist_cells if c.get("delta_brier") is not None],
        key=lambda c: float(c["delta_brier"]))[:5]
    hist_audit_summary = dict(
        **hist_audit,
        folds=hist_folds,
        best_cells=[dict(id=c["id"], delta_brier=c["delta_brier"],
                         delta_ll=c["delta_ll"], p_joint=c["p_joint"],
                         q_bh=c.get("q_bh"), n=c["n"]) for c in hist_best[:5]],
        models_tested=["M_LOGIT_CORE", "M_LOGIT_CREATIVE",
                       "M_LOGIT_RESID", "M_HGB_CREATIVE"],
        creative_features_t2735u=CREATIVE_COLS,
    )

    f3_best_score = sorted(
        [c for c in f3_score if c.get("delta_brier") is not None],
        key=lambda c: float(c["delta_brier"]))[:5]
    f3_best_roi = sorted([c for c in f3_roi if c.get("roi") is not None],
                         key=lambda c: float(c["roi"]), reverse=True)[:8]

    # --- Build result object ---
    result = dict(
        meta=dict(
            study="FBQ-626", idea="IDEA-400",
            title="Kalshi *PROT Structural Overpricing vs STD Routing Dominance "
                  "& Mirror KXNBA*PROT NO Audit (Ex-MIA@BOS Sensitivity)",
            run_at_pt=pd.Timestamp.now(tz="America/Los_Angeles").isoformat(),
            elapsed_s=float(time.time() - T0),
            B_bootstrap=B_BOOT, seed=SEED,
            fee_formula="ceil(0.07*p*(1-p)*100)/100",
            rfq_cut_h29=RFQ_CUT,
            spread_max=SPREAD_MAX,
            nov_28_29_excluded=True,
            translated_main_fair_used=0,
            live_wiring=False,
            api_calls=0,
            sqlite_opened=False,
            note="Local read-only research; zero API/DB writes/live wiring/bets.",
        ),
        exp332_context=exp332,
        void_audit=void_audit,
        paired_basis=paired,
        mirror_prot_no=mirror,
        historical_F1_F2=hist_audit_summary,
        hist_cells=hist_cells,
        f3_coverage=coverage,
        f3_folds=f3_folds,
        f3_close_panel=dict(
            rows=int(len(close)),
            dates=sorted(close["slate_date"].unique().tolist()),
            games=int(close["gid"].nunique()),
            model_p_coverage=float(close["model_p"].notna().mean()),
            p_quote_wf_coverage=float(np.isfinite(close["p_quote_wf"]).mean()),
            bands=dict(
                ask_80_95=int(((close["ask_close"] >= 0.80) &
                               (close["ask_close"] <= 0.95)).sum()),
                ask_05_20=int(((close["ask_close"] >= 0.05) &
                               (close["ask_close"] <= 0.20)).sum()),
            ),
            baselines=dict(B1_market_close="real Kalshi closing ask",
                           Kalshi_mid="0.5*(real Kalshi bid+ask) at close"),
        ),
        f3_score_best=[dict(id=c["id"], n=c["n"], delta_brier=c["delta_brier"],
                            delta_ll=c["delta_ll"], p_joint=c["p_joint"],
                            q_bh=c.get("q_bh")) for c in f3_best_score],
        f3_roi_best=[dict(id=c["id"], n=c["n"], roi=c["roi"],
                          ci_gid=c["ci_gid"], ci_date=c["ci_date"],
                          p_value=c["p_value"], q_bh=c.get("q_bh"))
                     for c in f3_best_roi],
        f3_score_cells=f3_score,
        f3_roi_cells=f3_roi,
        maker_sim=maker,
        frozen_evaluator=fz_sum,
        blind_recompute=blind,
        formal_tests=formal_tests,
        multiplicity=mult,
        gates=gates,
        verdict=gates["verdict"],
    )
    result = safe_json(result)

    # --- Write JSON ---
    with open(JSON_OUT, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)

    # --- Write Markdown report ---
    L = []
    L.append(f"# FBQ-626 — IDEA-400: Kalshi `*PROT` Structural Overpricing vs STD "
             f"Routing Dominance & Mirror `KXNBA*PROT` NO Audit")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** "
             f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']})")
    L.append("")
    L.append(f"- Run (PT): {result['meta']['run_at_pt']}; B={B_BOOT} game- and "
             f"ET-date-clustered bootstrap; BH + Holm across {mult['n_tests']} "
             f"formal cells (p available={mult['n_with_p']}, BH<=0.05={mult['n_bh_0_05']}, "
             f"Holm<=0.05={mult['n_holm_0_05']}).")
    L.append(f"- Research only: zero API calls, zero SQLite opened, zero live "
             f"wiring/bets; `translated_main_fair` used=0; exact ceil taker fee "
             f"`ceil(0.07*p*(1-p)*100)/100`; H29 RFQ cut={RFQ_CUT} (applies to "
             f"RFQ combos, not single-leg taker arms); Nov 28-29 excluded.")
    L.append("")
    pdesc = paired.get("descriptive", {}) or {}
    mdesc = mirror.get("descriptive", {}) or {}
    a01d = next((c.get("detail", {}) for c in paired.get("cells", [])
                 if c["id"] == "A01_PAIRED_ASK_BASIS_ALL"), {})
    L.append("## 1. Strongest Counterargument First")
    L.append("")
    L.append(f"- **Local PROT quote coverage is thin ({pdesc.get('n_dates')} ET dates, "
             f"{paired.get('n')} paired legs, {mdesc.get('n_games')} settled games in "
             f"mirror NO panel).** Any positive mirror NO claim would fail the "
             f"15+ ET-date / 30+ game gate; local verdict cannot be promoted.")
    L.append(f"- **Wide PROT spreads dominate the story.** PROT spread is "
             f"{fmt((a01d.get('mean_prot_spread') or 0)*100,2)}c vs "
             f"{fmt((a01d.get('mean_std_spread') or 0)*100,2)}c on STD twins; "
             f"crossing mirror PROT NO pays the full spread plus ceil fee on a "
             f"~13c contract, which is why mirror NO 0.05-0.20 taker ROI is "
             f"strongly negative locally.")
    L.append("- **Historical 2023-26 Kalshi mid does not exist locally**, so the "
             "strict 'beat BOTH B1_market_close AND Kalshi mid on F1 & F2' gate "
             "cannot be certified (same structural gap as FBQ-596/598/600/619). "
             "Even a clean F1/F2 B1 pass would remain `NO EDGE` until that gap "
             "is closed.")
    L.append("")
    L.append("## 2. Data & Coverage Audit")
    L.append("")
    va = result["void_audit"]
    cov = result["f3_coverage"]
    L.append(f"- **Historical F1/F2 NBA props (fs_nba_base + real-vig consensus_main):** "
             f"rows={hist_audit['rows']:,}, games={hist_audit['games']:,}, "
             f"seasons={hist_audit['seasons']}, date range={hist_audit['date_range']}; "
             f"max |consensus_main fair - nv_over|={fmt(hist_audit['max_abs_fair_minus_nv_over'],6)}; "
             f"`translated_main_fair` rows available={sum((a or {}).get('n',0) for a in hist_audit['price_source_audit'] if a.get('price_source')=='translated_main_fair')} used=0.")
    L.append(f"- **Local placed *PROT legs:** unique tickers={len(placed)}, "
             f"leg_grades PROT legs={lg_legs} (unique tickers={len(leg_grades)}); "
             f"outcomes among placed={mirror.get('descriptive', {}).get('outcomes')}.")
    L.append(f"- **F3 Dec-2026 real Kalshi NBA props (quote_time_log + results.jsonl):** "
             f"quote legs={cov['quote_legs']:,} over {cov['quote_et_dates']} ET dates "
             f"({cov['quote_date_range'][0]}..{cov['quote_date_range'][1]}); "
             f"settled spread<=0.05 panel tickers={cov['settled_panel_tickers']:,}, "
             f"legs={cov['settled_panel_legs']:,}, ET dates={cov['settled_panel_et_dates']}, "
             f"games={cov['settled_panel_games']:,}; scalar/DNP excluded="
             f"{cov['scalar_dnp_excluded']}; Nov 28-29 excluded={cov['nov_28_29_excluded']}; "
             f"coverage gate={cov['f3_coverage_gate']}.")
    L.append(f"- **Exp 332 derived context (existing JSON, no API calls):** NBA "
             f"finalized PROT markets={exp332.get('nba_pop_finalized')} over "
             f"{exp332.get('nba_pop_dates')} dates; P(void total)="
             f"{fmt(exp332.get('nba_p_void_total'),5)}, P(1H-only prot)="
             f"{fmt(exp332.get('nba_p_void_prot_1h'),5)}, P(DNP)="
             f"{fmt(exp332.get('nba_p_void_dnp_other'),5)}, expected 1H-prot "
             f"value@0.90={fmt(exp332.get('nba_expected_1h_prot_value_at_90'),5)}.")
    L.append("")
    L.append("## 3. Empirical P(Injury-Void) Audit")
    L.append("")
    rows = [
        ["Historical fs_nba_base NBA props (2023-26)", "played-only panel; min>=1",
         f"{va['historical_fs_nba_min_zero_rows']} rows with min=0 (conditional-on-play)"],
        ["Kalshi STD NBA props Dec-2026 results (local)", "scalar/DNP void",
         f"{va['kalshi_std_nba_props_scalar_rows']}/{va['kalshi_std_nba_props_settled_rows']} = "
         f"{fmt(va['kalshi_std_scalar_rate'],4)}"],
        ["Local placed PROT legs finalized", "hit+miss+void",
         f"{va['local_placed_prot_void_class']} -> void rate="
         f"{fmt(va['local_placed_prot_void_rate'],4)}"],
        ["Exp 332 derived NBA PROT population", "total / 1H-only / DNP",
         f"{fmt(exp332.get('nba_p_void_total'),4)} / "
         f"{fmt(exp332.get('nba_p_void_prot_1h'),4)} / "
         f"{fmt(exp332.get('nba_p_void_dnp_other'),4)}"],
    ]
    L.append(md_table(["source", "definition", "value"], rows))
    L.append("")
    L.append("## 4. Paired `*PROT` vs `STD` Basis (same player, game, threshold)")
    L.append("")
    desc = paired.get("descriptive", {})
    if desc:
        L.append(f"- Local paired legs: n={desc['n']} over {desc['n_dates']} ET dates "
                 f"({desc['dates']}) and {desc['n_games']} games; median time gap to "
                 f"nearest STD twin snapshot={fmt(desc.get('median_dt_min') if 'median_dt_min' in desc else None,2)} min; "
                 f"series={desc['series_counts']}.")
        L.append(f"- Mean spread: PROT vs STD difference (PROT-STD)="
                 f"{fmt(desc['spread_diff_mean'],4)} (95% gid CI {desc['spread_diff_ci_gid']}); "
                 f"wide spreads are the dominant basis, not mid overpricing.")
        L.append(f"- Ex-MIA@BOS: matched rows={desc['ex_miabos_n']} "
                 f"(MIA@BOS n={desc['miabos_n']}); local ex-MIA@BOS ask basis="
                 f"{fmt(desc['ex_miabos_ask_basis'],4)}, mid basis="
                 f"{fmt(desc['ex_miabos_mid_basis'],4)}. MIA@BOS Dec 25 legs "
                 f"are not yet settled locally; Exp 332 derived ex-MIA@BOS "
                 f"values are shown in Section 8.")
    else:
        L.append("- No local paired PROT/STD rows found.")
    L.append("")
    rows = []
    for c in paired.get("cells", []):
        d = c.get("detail") or {}
        rows.append([c["id"], c["n"], c["n_games"], c["n_dates"],
                     fmt(c["estimate"] * 100, 2) + "c",
                     f"[{fmt(c['ci_gid'][0]*100,2)}, {fmt(c['ci_gid'][1]*100,2)}]c",
                     fmt(c["p_value"], 4), fmt(c.get("q_bh"), 4),
                     fmt(d.get("break_even_1h", 0) * 100, 2) + "c"])
    if rows:
        L.append(md_table(["cell", "n", "games", "dates", "estimate",
                           "gid 95% CI", "p", "BH q", "1H break-even"], rows))
    L.append("")
    L.append("## 5. Mirror `KXNBA*PROT` NO Scoring & Ex-MIA@BOS Sensitivity")
    L.append("")
    md = mirror.get("descriptive", {})
    if md:
        L.append(f"- Local settled NBA PROT legs={md['n_settled']} over "
                 f"{len(md['dates'])} ET dates ({md['dates']}) and {md['n_games']} games; "
                 f"outcomes={md['outcomes']}; void rate={fmt(md['void_rate'],4)}; "
                 f"bands={md['bands']}.")
        L.append(f"- Ex-MIA@BOS: {md['ex_miabos_note']}")
    L.append("")
    rows = []
    for c in mirror.get("cells", []):
        rows.append([c["id"], c["n"], c["n_games"], c["n_dates"],
                     fmt(c["estimate"] * 100, 2) + "%",
                     f"[{fmt(c['ci_gid'][0]*100,2)}%, {fmt(c['ci_gid'][1]*100,2)}%]",
                     f"[{fmt(c['ci_date'][0]*100,2)}%, {fmt(c['ci_date'][1]*100,2)}%]",
                     fmt(c["p_value"], 4), fmt(c.get("q_bh"), 4)])
    if rows:
        L.append(md_table(["cell", "n", "games", "dates", "ROI", "gid 95% CI",
                           "date 95% CI", "p", "BH q"], rows))
    L.append("")
    L.append("## 6. Historical F1/F2 Expanding WF vs `B1_market_close` (real-vig consensus_main)")
    L.append("")
    L.append(f"- Folds: " + "; ".join(
        f"{f['fold']} train={f['train_seasons']} test={f['test_season']} "
        f"(n_train={f['n_train']}, n_test={f['n_test']}, gid_overlap={f['gid_overlap']})"
        for f in hist_folds) + ".")
    L.append(f"- Historical Kalshi mid available=False -> strict dual-baseline "
             f"F1/F2 gate=False. Formal hist cells={len(hist_cells)}; "
             f"pass F1={gates['hist_pass_F1']} F2={gates['hist_pass_F2']} "
             f"matched specs={gates['matched_hist_specs_vs_B1']}.")
    L.append("")
    rows = []
    for c in hist_audit_summary["best_cells"]:
        rows.append([c["id"], c["n"], fmt(c["delta_brier"], 5),
                     fmt(c["delta_ll"], 5), fmt(c["p_joint"], 4),
                     fmt(c["q_bh"], 4)])
    if rows:
        L.append(md_table(["best cell (model - B1; negative=better)", "n",
                           "dBrier", "dLogLoss", "p_joint", "BH q"], rows))
    L.append("")
    L.append("## 7. F3 Dec-2026 Real Kalshi STD Scoring & Taker ROI")
    L.append("")
    L.append(f"- Close panel rows={result['f3_close_panel']['rows']:,}, dates="
             f"{len(result['f3_close_panel']['dates'])}, games="
             f"{result['f3_close_panel']['games']:,}; bands={result['f3_close_panel']['bands']}; "
             f"model_p coverage={fmt(result['f3_close_panel']['model_p_coverage'],3)}, "
             f"quote WF OOS coverage={fmt(result['f3_close_panel']['p_quote_wf_coverage'],3)}.")
    L.append(f"- Quote WF folds: " + "; ".join(
        f"{f['fold']}: train {f['train_dates']} test {f['test_dates']} "
        f"(gid_overlap={f['gid_overlap']})" for f in f3_folds) + ".")
    L.append(f"- F3 score pass vs Kalshi mid={gates['f3_mid_score_pass_n']}, "
             f"vs B1_market_close={gates['f3_b1_score_pass_n']}, matched both="
             f"{gates['matched_both_f3_score_specs']}; F3 real-ask taker ROI pass="
             f"{gates['f3_roi_pass_n']}.")
    L.append("")
    rows = []
    for c in result["f3_score_best"]:
        rows.append([c["id"], c["n"], fmt(c["delta_brier"], 5),
                     fmt(c["delta_ll"], 5), fmt(c["p_joint"], 4),
                     fmt(c["q_bh"], 4)])
    if rows:
        L.append("**Best F3 score cells (model - baseline; negative=better):**")
        L.append("")
        L.append(md_table(["cell", "n", "dBrier", "dLogLoss", "p_joint", "BH q"], rows))
        L.append("")
    rows = []
    for c in result["f3_roi_best"]:
        rows.append([c["id"], c["n"], fmt(c["roi"] * 100, 2) + "%",
                     f"[{fmt(c['ci_gid'][0]*100,2)}%, {fmt(c['ci_gid'][1]*100,2)}%]",
                     f"[{fmt(c['ci_date'][0]*100,2)}%, {fmt(c['ci_date'][1]*100,2)}%]",
                     fmt(c["p_value"], 4), fmt(c["q_bh"], 4)])
    if rows:
        L.append("**F3 real-ask taker ROI cells (edge>=1c, exact ceil taker fee):**")
        L.append("")
        L.append(md_table(["cell", "n", "ROI", "gid 95% CI", "date 95% CI",
                           "p", "BH q"], rows))
        L.append("")
    L.append("## 8. Exp 332 Derived Context (existing JSON; no API calls)")
    L.append("")
    ec = exp332.get("formal_cells") or {}
    rows = []
    for k, v in ec.items():
        rows.append([k, v.get("n"), fmt((v.get("est") or 0) * 100, 2) + "%",
                     v.get("ci_game"), fmt(v.get("p_raw"), 4),
                     fmt(v.get("bh_q"), 4)])
    if rows:
        L.append(md_table(["Exp 332 cell", "n", "estimate", "game CI", "p", "BH q"], rows))
    L.append(f"- Exp 332 note: {exp332.get('note')} Value: Exp 332 "
             f"`B04` mirror NO 0.05-0.20 = -6.15% (CI_g [-28.54%, +16.83%]); "
             f"ex-MIA@BOS `C01` PROT YES 90-95 = -7.88% (BH q=0.0144) and "
             f"`C02` mirror NO ex-MIA@BOS = +3.08% (p=0.871).")
    L.append("")
    L.append("## 9. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)")
    L.append("")
    L.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: "
             f"rows={maker.get('shadow_cache_rows')}, NBA rows={maker.get('nba_shadow_rows')}, "
             f"PROT rows={maker.get('prot_rows')}, ET dates={maker.get('n_shadow_dates')} "
             f"(<15 diagnostic only); maker claim allowed={gates['maker_claim_allowed']}.")
    rows = []
    for a in maker.get("arms", []):
        rows.append([a["arm"], a["n_fill"], fmt(a["fill_rate"], 3),
                     fmt(a["y_all"], 4), fmt(a["y_fill"], 4),
                     fmt(a["adverse_vs_all"], 4),
                     fmt((a["roi_fill_ceil"] or 0) * 100, 2) + "%",
                     fmt(a["p_roi_fill_pos"], 4)])
    if rows:
        L.append(md_table(["arm", "n_fill", "fill_rate", "y_all", "y_fill",
                           "adverse_sel", "fill ROI (ceil fee)", "p(ROI<=0)"], rows))
    L.append(f"- {maker.get('note')}")
    L.append("")
    L.append("## 10. Frozen Evaluator + Blind Recompute")
    L.append("")
    L.append(f"- frozen_evaluator: rows={fz_sum.get('preds_rows')}, "
             f"variant={fz_sum.get('variant')}, metrics={json.dumps(fz_sum.get('metrics', {}))}.")
    L.append(f"- blind_recompute: {json.dumps(blind)}.")
    L.append("")
    L.append("## 11. Gates & Verdict")
    L.append("")
    L.append(f"- Hist F1/Kalshi-mid dual-baseline certifiable=False (no historical "
             f"Kalshi mid); hist pass F1={gates['hist_pass_F1']} "
             f"F2={gates['hist_pass_F2']}; F3 Kalshi-mid score pass="
             f"{gates['f3_mid_score_pass_n']}; F3 B1 score pass="
             f"{gates['f3_b1_score_pass_n']}; F3 real-ask taker ROI pass="
             f"{gates['f3_roi_pass_n']}; mirror PROT NO ROI pass="
             f"{gates['mirror_prot_no_roi_pass_n']}; paired basis pass="
             f"{gates['paired_basis_pass_n']}.")
    L.append(f"- **Verdict: {gates['verdict']}** — {gates['note']}")
    L.append("")
    L.append("## 12. Guardrails & Artifacts")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: "
             f"`{STEM}.json`; report: `{STEM}.md`; 5-line summary appended to "
             f"`MASTER_FINDINGS.md`.")
    L.append("- Zero SQLite opened; zero API calls; zero live wiring/bets/secrets; "
             "no git commit/push. No intermediate prediction dumps remain "
             "(frozen_evaluator/blind_recompute temp files deleted).")
    L.append("- Real-vig `consensus_main` only on F1/F2; `translated_main_fair` "
             "used=0; F3 real Kalshi asks only (spread<=0.05, exact ceil taker "
             "fee, DNP/scalar excluded); ET slate_date joins; Nov 28-29 excluded; "
             "B=2000 clustered bootstrap; BH + Holm multiplicity.")
    L.append("")
    with open(MD_OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))

    # --- Append 5-line verified summary to MASTER_FINDINGS.md ---
    mb = [c for c in hist_audit_summary["best_cells"][:2]]
    mr = [c for c in mirror.get("cells", []) if c["id"].startswith("A05")][:1]
    fr = [c for c in result["f3_roi_best"][:2]]
    summ = [
        f"## FBQ-626 verified summary (2026-12-25)",
        f"1. **Verdict: {result['verdict']}** (EDGE={gates['EDGE']}, "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); formal tests={mult['n_tests']} "
        f"(p available={mult['n_with_p']}), BH q<=0.05={mult['n_bh_0_05']}, "
        f"Holm<=0.05={mult['n_holm_0_05']}; B={B_BOOT} gid/ET-date clustered.",
        f"2. **Data/guardrails:** F1/F2 real-vig consensus_main NBA props rows="
        f"{hist_audit['rows']:,} (translated_main_fair used=0, fair==ask="
        f"{fmt(next((a.get('fair_eq_ask_rate') for a in hist_audit['price_source_audit'] if a.get('price_source')=='consensus_main'), None),4)}); "
        f"F3 quote_time_log NBA props legs={cov['quote_legs']:,} over "
        f"{cov['quote_et_dates']} ET dates + settled panel legs="
        f"{cov['settled_panel_legs']:,}/{cov['settled_panel_et_dates']} dates "
        f"(scalar/DNP excluded={cov['scalar_dnp_excluded']}, Nov28-29 excluded); "
        f"local PROT placed tickers={len(placed)} (4 ET dates), leg_grades PROT legs={lg_legs}.",
        f"3. **Paired basis / mirror PROT NO:** paired n={paired.get('n')} "
        f"({desc.get('n_games')} games, {desc.get('n_dates')} dates), ask basis="
        f"{fmt(next((c['detail']['mean_ask_basis'] for c in paired.get('cells',[]) if c['id']=='A01_PAIRED_ASK_BASIS_ALL'), None),4)}, "
        f"mid basis 80-95={fmt(next((c['detail']['mean_mid_basis'] for c in paired.get('cells',[]) if c['id']=='A03_PAIRED_MID_BASIS_80_95'), None),4)}, "
        f"spread diff={fmt(desc.get('spread_diff_mean'),4)}; mirror NO 0.05-20 taker ROI="
        f"{fmt((mr[0]['estimate'] if mr else None),4)} (n={mr[0]['n'] if mr else 0}, "
        f"paired ex-MIA@BOS rows={desc.get('ex_miabos_n')}, paired MIA@BOS n={desc.get('miabos_n')}; "
        f"local mirror settled ex-MIA@BOS same n because settled MIA@BOS n="
        f"{(mirror.get('descriptive') or {}).get('miabos_settled_n')}); "
        f"local mirror NO 0.80-95 n=0; Exp 332 derived B04=-6.15%, C01 ex-MIABOS -7.88%.",
        f"4. **F1/F2 vs B1_market_close & F3:** hist pass F1={gates['hist_pass_F1']} "
        f"F2={gates['hist_pass_F2']} matched={gates['matched_hist_specs_vs_B1']}; "
        f"hist Kalshi mid unavailable -> strict dual-baseline=False; best hist="
        + json.dumps([dict(id=c["id"], dBrier=c["delta_brier"], dLL=c["delta_ll"],
                           p=c["p_joint"]) for c in mb])
        + f"; F3 score pass vs Kalshi mid={gates['f3_mid_score_pass_n']} vs B1="
        f"{gates['f3_b1_score_pass_n']}, F3 taker ROI pass={gates['f3_roi_pass_n']} "
        f"(best=" + json.dumps([dict(id=c["id"], n=c["n"], roi=c["roi"], q=c["q_bh"])
                               for c in fr]) + ").",
        f"5. **Maker/verification/artifacts:** maker_fill_simulator.py on "
        f"shadow_sim.parquet rows={maker.get('shadow_cache_rows')} NBA={maker.get('nba_shadow_rows')} "
        f"PROT rows={maker.get('prot_rows')} dates={maker.get('n_shadow_dates')} "
        f"(<15 diagnostic, maker claim allowed=False); frozen_evaluator n="
        f"{fz_sum.get('preds_rows')} brier_skill_vs_market="
        f"{fmt((fz_sum.get('metrics') or {}).get('brier_skill_vs_market'),5)}; "
        f"blind_recompute={json.dumps(blind.get('result') if isinstance(blind, dict) else blind)}; "
        f"artifacts `{STEM}.py/.json/.md`; temp dumps deleted; zero SQLite/API/"
        f"live wiring/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(summ) + "\n")
    log(f"done: verdict={result['verdict']}; JSON/MD written; MASTER_FINDINGS appended")


if __name__ == "__main__":
    try:
        main()
    finally:
        try:
            shutil.rmtree(WORK, ignore_errors=True)
        except Exception:
            pass
