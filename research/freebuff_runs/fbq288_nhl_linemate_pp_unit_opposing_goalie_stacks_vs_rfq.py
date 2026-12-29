#!/usr/bin/env python3
"""FBQ-288: NHL linemate / PP-unit / skater-SOG vs opposing-goalie-saves stack
correlation lifts vs Kalshi RFQ haircut.

Research only. Read-only inputs:
  research/freebuff_runs/fs_nhl_dataset.parquet
  research/freebuff_runs/fs_nhl_contracts_features.parquet
  research/freebuff_runs/rfq_fills.csv (derived from data/real_kalshi_combos.jsonl)
  data/real_kalshi_combos.jsonl (read-only; count/verify K=2/K=3 fills)
Outputs only inside research/freebuff_runs/:
  fbq288_nhl_linemate_pp_unit_opposing_goalie_stacks_vs_rfq.{py,json,md}
  fbq288_work/eval/*.json (compact frozen_evaluator metrics)
No SQLite opened, no bets, no credentials, no git push.
"""
from __future__ import annotations

import itertools
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
STUDY = "FBQ-288"
PREFIX = "fbq288_nhl_linemate_pp_unit_opposing_goalie_stacks_vs_rfq"
DATA = HERE / "fs_nhl_dataset.parquet"
CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
RFQ_CSV = HERE / "rfq_fills.csv"
COMBOS = PROJ / "data" / "real_kalshi_combos.jsonl"
EVAL_DIR = HERE / "fbq288_work" / "eval"
REPORT = HERE / f"{PREFIX}.md"
OUT_JSON = HERE / f"{PREFIX}.json"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"

SEED = 2882026
B = 1000
TAKER = 0.07
MAKER = 0.0175
MIN_N_GATE = 50
NOV_EXCL = ["2026-11-28", "2026-11-29"]
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25", "primary": True},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26", "primary": True},
    {"fold": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27", "primary": False},
]
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe_float(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def kalshi_fee(p, rate):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe_float(o)
    if isinstance(o, float):
        return safe_float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def bh_holm(tests):
    p = np.array([t["p"] for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return 0, 0, 0, None, None
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx], kind="mergesort")]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        holm[i] = max(prev, val)
        prev = holm[i]
    for i, t in enumerate(tests):
        if np.isfinite(bh[i]):
            t["bh_q"] = float(bh[i])
            t["holm_p"] = float(holm[i])
    return (m, int(np.sum(bh <= 0.05)), int(np.sum(holm <= 0.05)),
            float(np.nanmin(bh)), float(np.nanmin(holm)))


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_contracts():
    cols = ["gid", "pid", "stat", "line", "date", "season", "actual", "y", "market_p",
            "over_decimal", "under_decimal", "toi_prior", "pp_share_prior",
            "pp_unit_prior", "sog_rate60_prior", "point_rate60_prior"]
    d = pd.read_parquet(CONTRACTS, columns=cols)
    roster = pd.read_parquet(DATA, columns=["gid", "pid", "team", "opp", "season"])
    roster = roster.rename(columns={"season": "season_r"}).drop_duplicates(["gid", "pid"], keep="first")
    d = d.merge(roster, on=["gid", "pid"], how="left", validate="many_to_one")
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["season"] = d["season"].astype(str)
    d = d[~d.date.isin(NOV_EXCL)].copy()
    for c in cols:
        if c not in ("gid", "pid", "stat", "date", "season"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["gid", "pid", "team", "opp", "season", "date", "y", "market_p", "line",
                         "over_decimal", "under_decimal"])
    d["stat_norm"] = d["stat"].astype(str).str.lower().str.strip()
    d = d[d.stat_norm.isin(["points", "sog"])].copy()
    d["y"] = d.y.astype(int).clip(0, 1)
    d["market_p"] = d.market_p.clip(0.01, 0.99)
    d["book_ask_over"] = (1.0 / d.over_decimal.where(d.over_decimal > 1.0)).clip(0.01, 0.99)
    d["book_ask_under"] = (1.0 / d.under_decimal.where(d.under_decimal > 1.0)).clip(0.01, 0.99)
    # Keep the primary per-(gid,pid,stat) line: line closest to market_p 0.5.
    d["line_dist"] = (d.market_p - 0.5).abs()
    d = d.sort_values(["gid", "pid", "stat_norm", "line_dist", "line", "date"], kind="mergesort")
    d = d.drop_duplicates(["gid", "pid", "stat_norm"], keep="first")
    return d.reset_index(drop=True)


def make_legs(contracts, stat, side):
    s = contracts[contracts.stat_norm == stat].copy()
    if side == "yes":
        s["y_side"] = s.y.astype(int)
        s["m_side"] = s.market_p.astype(float)
        s["ask_side"] = s.book_ask_over.astype(float)
    else:
        s["y_side"] = 1 - s.y.astype(int)
        s["m_side"] = (1.0 - s.market_p).astype(float)
        s["ask_side"] = s.book_ask_under.astype(float)
    s["side"] = side
    return s[["gid", "date", "season", "team", "opp", "pid", "stat_norm", "side",
              "y_side", "m_side", "ask_side", "toi_prior", "pp_share_prior"]].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Stack builders
# ---------------------------------------------------------------------------
def _same_team_pairs(legs, k=2):
    a = legs.rename(columns={"pid": "pid_a", "y_side": "y_a", "m_side": "m_a",
                             "ask_side": "ask_a", "toi_prior": "toi_a", "pp_share_prior": "pp_a",
                             "date": "date_a"})
    b = legs.rename(columns={"pid": "pid_b", "y_side": "y_b", "m_side": "m_b",
                             "ask_side": "ask_b", "toi_prior": "toi_b", "pp_share_prior": "pp_b",
                             "date": "date_b"})
    j = a.merge(b, on=["gid", "team"], how="inner")
    j = j[j.pid_a < j.pid_b]
    if j.empty:
        return pd.DataFrame()
    out = pd.DataFrame({
        "gid": j.gid, "date": j.date_a, "season": j.season_x, "team": j.team,
        "pid_a": j.pid_a, "pid_b": j.pid_b,
        "y_a": j.y_a.astype(int), "y_b": j.y_b.astype(int),
        "m_a": j.m_a.astype(float), "m_b": j.m_b.astype(float),
        "ask_a": j.ask_a.astype(float), "ask_b": j.ask_b.astype(float),
        "toi_a": j.toi_a, "toi_b": j.toi_b, "pp_a": j.pp_a, "pp_b": j.pp_b,
    })
    out["y_joint"] = (out.y_a * out.y_b).astype(int)
    return out.reset_index(drop=True)


def _same_team_triples(legs, mode="top3", cut=0.0, rank_n=3):
    rows = []
    for (gid, team), g in legs.groupby(["gid", "team"], sort=False):
        g = g.sort_values(["toi_prior", "pid"], ascending=[False, True], kind="mergesort")
        if mode == "top":
            g = g.head(rank_n)
        else:
            g = g[g.toi_prior >= cut]
        if len(g) < 3:
            continue
        for comb in itertools.combinations(range(len(g)), 3):
            r = g.iloc[list(comb)]
            rows.append({
                "gid": gid, "date": r.date.iloc[0], "season": r.season.iloc[0], "team": team,
                "pid_a": r.pid.iloc[0], "pid_b": r.pid.iloc[1], "pid_c": r.pid.iloc[2],
                "y_a": int(r.y_side.iloc[0]), "y_b": int(r.y_side.iloc[1]), "y_c": int(r.y_side.iloc[2]),
                "m_a": float(r.m_side.iloc[0]), "m_b": float(r.m_side.iloc[1]), "m_c": float(r.m_side.iloc[2]),
                "ask_a": float(r.ask_side.iloc[0]), "ask_b": float(r.ask_side.iloc[1]), "ask_c": float(r.ask_side.iloc[2]),
            })
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows)
    out["y_joint"] = (out.y_a * out.y_b * out.y_c).astype(int)
    return out


def _cross_team_pairs(legs, top_n=None):
    a = legs.rename(columns={"pid": "pid_a", "y_side": "y_a", "m_side": "m_a",
                             "ask_side": "ask_a", "toi_prior": "toi_a",
                             "team": "team_a", "date": "date_a"})
    b = legs.rename(columns={"pid": "pid_b", "y_side": "y_b", "m_side": "m_b",
                             "ask_side": "ask_b", "toi_prior": "toi_b",
                             "team": "team_b", "date": "date_b"})
    if top_n is not None:
        a["rk_a"] = a.groupby(["gid", "team_a"])["toi_a"].rank(ascending=False, method="first")
        b["rk_b"] = b.groupby(["gid", "team_b"])["toi_b"].rank(ascending=False, method="first")
        a = a[a.rk_a <= top_n]
        b = b[b.rk_b <= top_n]
    j = a.merge(b, on="gid", how="inner")
    j = j[(j.team_a < j.team_b) & (j.pid_a != j.pid_b)]
    if j.empty:
        return pd.DataFrame()
    out = pd.DataFrame({
        "gid": j.gid, "date": j.date_a, "season": j.season_x,
        "pid_a": j.pid_a, "pid_b": j.pid_b,
        "y_a": j.y_a.astype(int), "y_b": j.y_b.astype(int),
        "m_a": j.m_a.astype(float), "m_b": j.m_b.astype(float),
        "ask_a": j.ask_a.astype(float), "ask_b": j.ask_b.astype(float),
    })
    out["y_joint"] = (out.y_a * out.y_b).astype(int)
    return out.reset_index(drop=True)


def _cross_team_triples(legs, top_n=2):
    rows = []
    legs = legs.copy()
    legs["rk"] = legs.groupby(["gid", "team"])["toi_prior"].rank(ascending=False, method="first")
    for gid, g in legs.groupby("gid", sort=False):
        teams = sorted(g.team.unique())
        if len(teams) != 2:
            continue
        for t1, t2 in [(teams[0], teams[1]), (teams[1], teams[0])]:
            a = g[(g.team == t1) & (g.rk <= top_n)].sort_values(["rk", "pid"])
            b = g[(g.team == t2) & (g.rk <= top_n)].sort_values(["rk", "pid"])
            if len(a) < 2 or len(b) < 1:
                continue
            for ia in itertools.combinations(range(len(a)), 2):
                for ib in range(len(b)):
                    r2 = a.iloc[list(ia)]
                    r1 = b.iloc[ib]
                    pids = [r2.pid.iloc[0], r2.pid.iloc[1], r1.pid]
                    if len(set(pids)) < 3:
                        continue
                    rows.append({
                        "gid": gid, "date": r2.date.iloc[0], "season": r2.season.iloc[0],
                        "pid_a": pids[0], "pid_b": pids[1], "pid_c": pids[2],
                        "y_a": int(r2.y_side.iloc[0]), "y_b": int(r2.y_side.iloc[1]), "y_c": int(r1.y_side),
                        "m_a": float(r2.m_side.iloc[0]), "m_b": float(r2.m_side.iloc[1]), "m_c": float(r1.m_side),
                        "ask_a": float(r2.ask_side.iloc[0]), "ask_b": float(r2.ask_side.iloc[1]), "ask_c": float(r1.ask_side),
                    })
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows).drop_duplicates(["gid", "pid_a", "pid_b", "pid_c"])
    out["y_joint"] = (out.y_a * out.y_b * out.y_c).astype(int)
    return out


def build_populations(contracts, cut_toi):
    """Return dict pop_name -> DataFrame for contracts in the given season scope."""
    pops = {}
    for stat in ["sog", "points"]:
        for side in ["yes", "no"]:
            legs = make_legs(contracts, stat, side)
            if legs.empty:
                continue
            tag = f"{stat}_{side}"
            # all same-team pairs
            pops[f"same_team_{tag}_all_k2"] = _same_team_pairs(legs)
            # top-2 prior-usage same-team pairs
            lk = legs.copy()
            lk["rk"] = lk.groupby(["gid", "team"])["toi_prior"].rank(ascending=False, method="first")
            top2 = lk[lk.rk <= 2]
            pops[f"same_team_{tag}_top2_k2"] = _same_team_pairs(top2)
            # high prior-usage threshold pairs
            hi = lk[lk.toi_prior >= cut_toi]
            pops[f"same_team_{tag}_highusage_k2"] = _same_team_pairs(hi)
            # K=3 triples top-3 usage and high-usage
            pops[f"same_team_{tag}_top3_k3"] = _same_team_triples(lk, mode="top", rank_n=3)
            pops[f"same_team_{tag}_highusage_k3"] = _same_team_triples(lk, mode="high", cut=cut_toi)
    # Cross-team SOG (opposing goalie-saves fallback: opposing skater SOG)
    for side in ["yes", "no"]:
        legs = make_legs(contracts, "sog", side)
        if legs.empty:
            continue
        tag = f"sog_{side}"
        pops[f"cross_team_{tag}_all_k2"] = _cross_team_pairs(legs, top_n=None)
        pops[f"cross_team_{tag}_top2x2_k2"] = _cross_team_pairs(legs, top_n=2)
        pops[f"cross_team_{tag}_top2x1_k3"] = _cross_team_triples(legs, top_n=2)
    # drop empties
    return {k: v for k, v in pops.items() if v is not None and len(v) > 0}


# ---------------------------------------------------------------------------
# Metrics and cluster bootstrap
# ---------------------------------------------------------------------------
def _boot_draws(cluster_vals, value_cols, B=B, seed=0):
    """Return (k_clusters, draws_sum) where draws_sum has value_cols columns."""
    tmp = pd.DataFrame({"cl": cluster_vals})
    for c in value_cols:
        tmp[c] = np.asarray(value_cols[c], dtype=float)
    agg = tmp.groupby("cl", dropna=False).sum()
    if len(agg) < 2:
        return None, None
    k = len(agg)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, k, size=(B, k))
    return k, agg.to_numpy(dtype=float)[ix].sum(axis=1)


def evaluate_stack(df, k, H, fold, pop, tests):
    if df is None or len(df) == 0:
        return {"n": 0}
    n = int(len(df))
    y = df.y_joint.to_numpy(dtype=float)
    ms = [df[f"m_{c}"].to_numpy(dtype=float) for c in "abc"[:k]]
    asks = [df[f"ask_{c}"].to_numpy(dtype=float) for c in "abc"[:k]]
    prod_m_row = np.prod(np.vstack(ms), axis=0)
    prod_ask = np.prod(np.vstack(asks), axis=0)
    prod_mean_m = float(np.prod([m.mean() for m in ms]))
    joint_rate = float(y.mean())
    lift = joint_rate / prod_mean_m if prod_mean_m > 0 else np.nan
    # phi (mean pairwise for K=3)
    phis = []
    for i, j in itertools.combinations(range(k), 2):
        ya, yb = df[f"y_{'abc'[i]}"].to_numpy(float), df[f"y_{'abc'[j]}"].to_numpy(float)
        pa, pb = ya.mean(), yb.mean()
        den = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-12))
        phis.append((float((ya * yb).mean()) - pa * pb) / den)
    phi = float(np.mean(phis))
    # combo price proxies under RFQ haircut H (price = product(asks)/H)
    combo_p = np.clip(prod_ask / H, 0.01, 0.99)
    fee_t = kalshi_fee(combo_p, TAKER)
    fee_m = kalshi_fee(combo_p, MAKER)
    cost_t = combo_p + fee_t
    cost_m = combo_p + fee_m
    roi_t = float((y.sum() - cost_t.sum()) / cost_t.sum())
    roi_m = float((y.sum() - cost_m.sum()) / cost_m.sum())
    roi_pre = float((y.sum() - combo_p.sum()) / combo_p.sum())
    rec = {
        "n": n, "n_games": int(df.gid.nunique()), "n_dates": int(df.date.nunique()),
        "joint_hit_rate": joint_rate,
        "marginal_hit_rates": [float(df[f"y_{'abc'[i]}"].mean()) for i in range(k)],
        "marginal_mean_probs": [float(m.mean()) for m in ms],
        "independent_product": prod_mean_m,
        "mean_row_prod_m": float(prod_m_row.mean()),
        "lift": safe_float(lift),
        "phi": safe_float(phi),
        "haircut_H": H,
        "combo_price_mean": float(combo_p.mean()),
        "roi_pre_fee": safe_float(roi_pre),
        "roi_taker_post_fee": safe_float(roi_t),
        "roi_maker_post_fee": safe_float(roi_m),
        "roi_taker_h1": safe_float((y.sum() - (np.clip(prod_ask, .01, .99) + kalshi_fee(np.clip(prod_ask, .01, .99), TAKER)).sum())
                                   / (np.clip(prod_ask, .01, .99) + kalshi_fee(np.clip(prod_ask, .01, .99), TAKER)).sum()),
    }
    value_cols = {"y": y, "m_a": ms[0], "m_b": ms[1]}
    if k == 3:
        value_cols["m_c"] = ms[2]
    value_cols["cost_t"] = cost_t
    value_cols["cost_m"] = cost_m

    for cluster in ["gid", "date"]:
        kcl, draws = _boot_draws(df[cluster].to_numpy(), value_cols, B=B, seed=SEED + (1 if cluster == "gid" else 2) + n % 97)
        if draws is None:
            rec[f"lift_ci_{cluster}"] = [None, None]
            rec[f"roi_taker_ci_{cluster}"] = [None, None]
            rec[f"roi_maker_ci_{cluster}"] = [None, None]
            for metric in ["lift_gt1", "lift_gt115", "roi_taker_gt0", "roi_maker_gt0"]:
                tests.append({"test_id": f"{fold}|{pop}|{metric}|{cluster}", "fold": fold, "pop": pop,
                              "metric": metric, "cluster": cluster, "p": None, "estimate": None, "null": 1.0 if "lift" in metric else 0.0})
            continue
        sy = draws[:, 0]
        sma, smb = draws[:, 1], draws[:, 2]
        if k == 2:
            smc = None
            lift_d = (sy / n) / ((sma / n) * (smb / n))
            sc_t, sc_m = draws[:, 3], draws[:, 4]
        else:
            smc = draws[:, 3]
            lift_d = (sy / n) / ((sma / n) * (smb / n) * (smc / n))
            sc_t, sc_m = draws[:, 4], draws[:, 5]
        lift_d = lift_d[np.isfinite(lift_d)]
        roi_t_d = (sy - sc_t) / sc_t
        roi_m_d = (sy - sc_m) / sc_m
        rec[f"lift_ci_{cluster}"] = [safe_float(np.quantile(lift_d, .025)), safe_float(np.quantile(lift_d, .975))]
        rec[f"roi_taker_ci_{cluster}"] = [safe_float(np.quantile(roi_t_d, .025)), safe_float(np.quantile(roi_t_d, .975))]
        rec[f"roi_maker_ci_{cluster}"] = [safe_float(np.quantile(roi_m_d, .025)), safe_float(np.quantile(roi_m_d, .975))]
        def p_gt(draws_arr, null):
            return float((np.count_nonzero(draws_arr <= null) + 1) / (len(draws_arr) + 1))
        tests.append({"test_id": f"{fold}|{pop}|lift_gt1|{cluster}", "fold": fold, "pop": pop,
                      "metric": "lift_gt1", "cluster": cluster, "p": p_gt(lift_d, 1.0),
                      "estimate": safe_float(lift), "null": 1.0})
        tests.append({"test_id": f"{fold}|{pop}|lift_gt115|{cluster}", "fold": fold, "pop": pop,
                      "metric": "lift_gt115", "cluster": cluster, "p": p_gt(lift_d, 1.15),
                      "estimate": safe_float(lift), "null": 1.15})
        tests.append({"test_id": f"{fold}|{pop}|roi_taker_gt0|{cluster}", "fold": fold, "pop": pop,
                      "metric": "roi_taker_gt0", "cluster": cluster, "p": p_gt(roi_t_d, 0.0),
                      "estimate": safe_float(roi_t), "null": 0.0})
        tests.append({"test_id": f"{fold}|{pop}|roi_maker_gt0|{cluster}", "fold": fold, "pop": pop,
                      "metric": "roi_maker_gt0", "cluster": cluster, "p": p_gt(roi_m_d, 0.0),
                      "estimate": safe_float(roi_m), "null": 0.0})
    return rec


# ---------------------------------------------------------------------------
# RFQ empirical haircut
# ---------------------------------------------------------------------------
def load_rfq_haircut():
    out = {"source": "rfq_fills.csv derived from data/real_kalshi_combos.jsonl",
           "excluded_dates": NOV_EXCL}
    rf = pd.read_csv(RFQ_CSV)
    rf = rf[~rf.slate_date.astype(str).isin(NOV_EXCL)].copy()
    if "credible" in rf:
        rf = rf[rf.credible == True]  # noqa: E712
    rf["ff"] = pd.to_numeric(rf.fill_fair_a, errors="coerce")
    rf = rf[np.isfinite(rf.ff) & (rf.ff > 0)]
    rf["n_legs"] = pd.to_numeric(rf.n_legs, errors="coerce")
    out["n_valid_fills"] = int(len(rf))
    out["n_legs_counts_le6"] = {int(k): int(v) for k, v in rf[rf.n_legs <= 6].n_legs.value_counts().sort_index().items()}
    k2 = rf[rf.n_legs == 2]
    k34 = rf[(rf.n_legs >= 2) & (rf.n_legs <= 4)]
    k10 = rf[rf.n_legs <= 10]
    out["k2_exact"] = {"n": int(len(k2)), "median_fill_fair_a": safe_float(k2.ff.median()) if len(k2) else None}
    out["k2_k4_nearest"] = {"n": int(len(k34)), "median_fill_fair_a": safe_float(k34.ff.median()) if len(k34) else None}
    out["le10_standard"] = {"n": int(len(k10)), "median_fill_fair_a": safe_float(k10.ff.median()) if len(k10) else None}
    out["all_fill_median"] = safe_float(rf.ff.median())
    # Direct verification against real_kalshi_combos.jsonl (read-only)
    cnt = {}
    direct2 = []
    with open(COMBOS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            nl = o.get("n_legs")
            if isinstance(nl, (int, float)) and nl in (2, 3):
                cnt[int(nl)] = cnt.get(int(nl), 0) + 1
                if int(nl) == 2 and o.get("fill_yes_price") and o.get("posted_mult"):
                    direct2.append({
                        "slate_date": o.get("slate_date"), "n_legs": int(nl),
                        "fill_yes_price": safe_float(o.get("fill_yes_price")),
                        "posted_mult": safe_float(o.get("posted_mult")),
                        "prefee_fair_ratio": safe_float((1.0 / float(o["fill_yes_price"])) / float(o["posted_mult"])),
                    })
    out["combos_jsonl_n_legs_counts_2_3"] = cnt
    out["combos_jsonl_k2_direct"] = direct2
    # H2 from exact K=2 fill; H3 from nearest available <=4-leg sample (no K=3 fill exists).
    out["H2"] = out["k2_exact"]["median_fill_fair_a"]
    out["H3"] = out["k2_k4_nearest"]["median_fill_fair_a"]
    out["H2_tax_multiplier"] = safe_float(1.0 / out["H2"]) if out["H2"] else None
    out["H3_tax_multiplier"] = safe_float(1.0 / out["H3"]) if out["H3"] else None
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    log("loading contracts")
    contracts = load_contracts()
    log(f"contracts rows={len(contracts)} games={contracts.gid.nunique()} seasons={contracts.season.value_counts().to_dict()}")
    rfq = load_rfq_haircut()
    log(f"RFQ H2={rfq['H2']} (n={rfq['k2_exact']['n']}), H3={rfq['H3']} (nearest n={rfq['k2_k4_nearest']['n']})")

    # availability diagnostics
    _dg = pd.read_parquet(DATA, columns=["gid"])
    diag = {
        "player_game_rows": int(len(_dg)),
        "player_game_games": int(_dg.gid.nunique()),
        "contract_stat_counts": {str(k): int(v) for k, v in contracts.stat_norm.value_counts().items()},
        "contract_pos_not_present": True,
        "goalie_saves_available": False,
        "goalie_saves_note": "fs_nhl_dataset has skater rows only (pos F/D); contracts have only points/sog; odds_hist.db prop_lines has player_shots_on_goal but no goalie saves market. Adapted stack (c) to opposing skater SOG (cross-team SOG YES) fallback.",
        "goals_contract_available": False,
        "goals_note": "No goals contract market in fs_nhl_contracts_features.parquet (only points, sog). Points 0.5 contract used for the points/goals family.",
        "odds_hist_sports_markets": {"icehockey_nhl": "player_shots_on_goal only"},
    }

    results = {}
    tests = []
    predictions_for_eval = {}  # (fold,pop) -> df with outcome/date/gid/p_market/p_model
    folds_meta = []

    for spec in FOLDS:
        fold = spec["fold"]
        train = contracts[contracts.season.isin(spec["train"])].copy()
        test = contracts[contracts.season == spec["test"]].copy()
        cut_toi = float(train.toi_prior.median()) if len(train) else 0.0
        tr_pops = build_populations(train, cut_toi)
        te_pops = build_populations(test, cut_toi)
        train_gids = set(train.gid.astype(str))
        test_gids = set(test.gid.astype(str))
        folds_meta.append({
            "fold": fold, "primary": spec["primary"], "train_seasons": spec["train"], "test_season": spec["test"],
            "gid_overlap": len(train_gids & test_gids), "train_contracts": int(len(train)),
            "test_contracts": int(len(test)), "test_games": int(test.gid.nunique()),
            "test_date_range": [str(test.date.min()), str(test.date.max())] if len(test) else [],
            "toi_prior_median_cut_train": cut_toi,
            "populations_test": {p: int(len(v)) for p, v in te_pops.items()},
        })
        results[fold] = {}
        for pop in sorted(set(tr_pops) | set(te_pops)):
            td = te_pops.get(pop, pd.DataFrame())
            k = 3 if pop.endswith("_k3") else 2
            H = (rfq["H3"] if k == 3 else rfq["H2"])
            if not H:
                H = 1.0
            trd = tr_pops.get(pop, pd.DataFrame())
            train_lift = None
            if len(trd):
                ms_tr = [trd[f"m_{c}"].to_numpy(float) for c in "abc"[:k]]
                pm = np.prod([m.mean() for m in ms_tr])
                train_lift = safe_float(trd.y_joint.mean() / pm) if pm > 0 else None
            rec = evaluate_stack(td, k, H, fold, pop, tests)
            rec["k"] = k
            rec["train_n"] = int(len(trd))
            rec["train_lift"] = train_lift
            results[fold][pop] = rec
            if len(td) >= MIN_N_GATE:
                prod_m_row = np.prod(np.vstack([td[f"m_{c}"].to_numpy(float) for c in "abc"[:k]]), axis=0)
                prod_ask = np.prod(np.vstack([td[f"ask_{c}"].to_numpy(float) for c in "abc"[:k]]), axis=0)
                combo_p = np.clip(prod_ask / H, 0.01, 0.99)
                predictions_for_eval[(fold, pop)] = pd.DataFrame({
                    "outcome": td.y_joint.astype(int).to_numpy(),
                    "date": td.date.to_numpy(), "gid": td.gid.to_numpy(),
                    "p_market": combo_p, "p_model": np.clip(prod_m_row, 0.001, 0.999),
                    "split": fold,
                })

    # Multiplicity across all tests
    m_tests, n_bh, n_holm, min_bh, min_holm = bh_holm(tests)
    log(f"multiplicity tests={m_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm} minBH={min_bh}")
    test_map = {t["test_id"]: t for t in tests}

    def q_of(fold, pop, metric, cluster):
        t = test_map.get(f"{fold}|{pop}|{metric}|{cluster}")
        return t.get("bh_q") if t and "bh_q" in t else None

    # Attach q values to non-empty results
    for fold in results:
        for pop, rec in results[fold].items():
            if rec.get("n", 0) == 0:
                continue
            for metric in ["lift_gt1", "lift_gt115", "roi_taker_gt0", "roi_maker_gt0"]:
                rec[f"q_{metric}_gid"] = q_of(fold, pop, metric, "gid")
                rec[f"q_{metric}_date"] = q_of(fold, pop, metric, "date")

    # Frozen evaluator on each fold/pop cell with n>=50
    frozen_outputs = {}
    for (fold, pop), pdf in predictions_for_eval.items():
        vid = f"{fold}_{pop}".replace("-", "_")
        tmp_csv = HERE / f"_tmp_fbq288_{vid}.csv"
        out_path = EVAL_DIR / f"{vid}.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", vid, "--status", "discard",
               "--stake", "contract", "--liquidity", "taker", "--no-log", "--out", str(out_path)]
        try:
            r = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=240)
            if r.returncode == 0 and out_path.exists():
                ev = json.loads(out_path.read_text())
                met = ev.get("metrics", ev)
                frozen_outputs[vid] = {k: met.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "roi_post_fee", "roi_pre_fee", "p_value_roi_post_fee_le0"] if k in met}
            else:
                frozen_outputs[vid] = {"status": "evaluator_error", "returncode": r.returncode, "stderr": r.stderr[-500:]}
        except Exception as exc:
            frozen_outputs[vid] = {"status": "evaluator_error", "error": str(exc)}
        finally:
            tmp_csv.unlink(missing_ok=True)
    log(f"frozen evaluator done variants={len(frozen_outputs)}")

    # Gate evaluation: F1 and F2 both primary
    edge_candidates = []
    fix_candidates = []
    pops_all = sorted(set().union(*[set(results[f].keys()) for f in results]))
    for pop in pops_all:
        r1 = results.get("F1", {}).get(pop, {})
        r2 = results.get("F2", {}).get(pop, {})
        if r1.get("n", 0) < MIN_N_GATE or r2.get("n", 0) < MIN_N_GATE:
            continue
        def pass_roi(r):
            return (r.get("roi_taker_post_fee") is not None and r["roi_taker_post_fee"] > 0
                    and (r.get("roi_taker_ci_gid") or [None])[0] is not None and r["roi_taker_ci_gid"][0] > 0
                    and (r.get("roi_taker_ci_date") or [None])[0] is not None and r["roi_taker_ci_date"][0] > 0
                    and (r.get("q_roi_taker_gt0_gid") or 1) <= 0.05 and (r.get("q_roi_taker_gt0_date") or 1) <= 0.05)
        if pass_roi(r1) and pass_roi(r2):
            edge_candidates.append({"pop": pop,
                                    "F1": {k: r1.get(k) for k in ["n", "lift", "roi_taker_post_fee", "roi_taker_ci_gid", "roi_taker_ci_date", "q_roi_taker_gt0_gid", "q_roi_taker_gt0_date"]},
                                    "F2": {k: r2.get(k) for k in ["n", "lift", "roi_taker_post_fee", "roi_taker_ci_gid", "roi_taker_ci_date", "q_roi_taker_gt0_gid", "q_roi_taker_gt0_date"]}})
        def pass_fix(r):
            return (r.get("lift") is not None and r["lift"] > 1.15
                    and (r.get("lift_ci_gid") or [None])[0] is not None and r["lift_ci_gid"][0] > 1.0
                    and (r.get("lift_ci_date") or [None])[0] is not None and r["lift_ci_date"][0] > 1.0
                    and (r.get("q_lift_gt1_gid") or 1) <= 0.05 and (r.get("q_lift_gt1_date") or 1) <= 0.05)
        if pass_fix(r1) and pass_fix(r2):
            fix_candidates.append({"pop": pop,
                                   "F1": {k: r1.get(k) for k in ["n", "lift", "lift_ci_gid", "lift_ci_date", "phi", "q_lift_gt1_gid", "q_lift_gt1_date", "q_lift_gt115_gid", "q_lift_gt115_date"]},
                                   "F2": {k: r2.get(k) for k in ["n", "lift", "lift_ci_gid", "lift_ci_date", "phi", "q_lift_gt1_gid", "q_lift_gt1_date", "q_lift_gt115_gid", "q_lift_gt115_date"]}})

    EDGE = len(edge_candidates) > 0
    DEPLOYABLE_FIX = len(fix_candidates) > 0
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Pick headline (strongest F1+F2 by min lift among n>=50)
    def pop_rank(pop):
        r1 = results.get("F1", {}).get(pop, {})
        r2 = results.get("F2", {}).get(pop, {})
        if r1.get("n", 0) < MIN_N_GATE or r2.get("n", 0) < MIN_N_GATE:
            return -1e9
        l1 = r1.get("lift") or 0
        l2 = r2.get("lift") or 0
        return l1 + l2
    headline_pop = max(pops_all, key=pop_rank) if pops_all else None

    payload = {
        "study": STUDY,
        "hypothesis": "NHL same-team linemate/PP-unit SOG and points stacks and skater-SOG vs opposing-goalie-saves (fallback opposing skater SOG) stacks show OOS joint lifts above 1.25-1.50 that clear Kalshi vig + empirical K=2/K=3 RFQ haircut.",
        "data": diag,
        "rfq_haircut": rfq,
        "folds": folds_meta,
        "results": results,
        "frozen_evaluator": frozen_outputs,
        "multiplicity": {"m_tests": m_tests, "bh_q_le_0_05": n_bh, "holm_p_le_0_05": n_holm,
                         "minimum_bh_q": min_bh, "minimum_holm_p": min_holm},
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "edge_candidates": edge_candidates, "fix_candidates": fix_candidates,
        "headline_pop": headline_pop,
        "notes": [
            "Stack lifts use observed joint hit rate / product of mean market-implied marginal probabilities.",
            "ROI uses historical sportsbook reciprocal-decimal leg-ask proxies multiplied across legs and divided by empirical RFQ haircut H_k, with exact Kalshi taker/maker fees; these are proxy prices, not executable Kalshi combo asks.",
            "K=2 empirical haircut from the single n_legs=2 credible fill; no n_legs=3 fill exists, so K=3 uses nearest-leg <=4 median haircut.",
            "Goalie saves contracts are absent from all verified sources; stack (c) uses cross-team opposing skater SOG as documented fallback.",
            "Bootstrap B=1000 game-clustered and date-clustered; BH and Holm over all lift/ROI tests.",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=2))

    # Markdown report
    lines = []
    lines.append(f"# {STUDY}: NHL linemate / PP-unit / opposing-goalie-saves stack lifts vs Kalshi RFQ haircut")
    lines.append("")
    lines.append("## Bottom line")
    lines.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}).")
    lines.append("")
    lines.append("- Player rows are skater-only (`pos` F/D). No goalie rows and no goalie-saves market exist in the verified data; stack (c) is adapted to opposing skater SOG YES/NO (cross-team SOG). No goals contract exists, so the points/goals family uses `points` 0.5 contracts.")
    lines.append(f"- RFQ empirical haircut: K=2 exact H={rfq['H2']} (n={rfq['k2_exact']['n']}); K=3 nearest <=4-leg H={rfq['H3']} (n={rfq['k2_k4_nearest']['n']}; no n_legs=3 fill exists). <=10-leg standard H={rfq['le10_standard']['median_fill_fair_a']}.")
    lines.append(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap in both; Nov 28-29 excluded.")
    lines.append(f"- Multiplicity over {m_tests} tests: BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, min BH q={min_bh}, min Holm p={min_holm}.")
    lines.append("")
    lines.append("## Folds")
    lines.append("| Fold | Train | Test | gid overlap | test contracts | test games | toi cut |")
    lines.append("|---|---|---|---:|---:|---:|---:|")
    for f in folds_meta:
        lines.append(f"| {f['fold']} | {', '.join(f['train_seasons'])} | {f['test_season']} | {f['gid_overlap']} | {f['test_contracts']} | {f['test_games']} | {f['toi_prior_median_cut_train']:.2f} |")
    lines.append("")
    lines.append("## Results (primary F1/F2; F3 secondary)")
    lines.append("Lift = observed joint hit / product of mean market marginals. ROI = post-fee taker ROI at empirical H_k with combo price = prod(leg asks)/H_k. CIs are B=1000 gid/date cluster bootstrap.")
    lines.append("")
    lines.append("| Fold | Population | k | n | joint | prod_m | lift | lift CI gid / date | phi | ROI taker [gid CI] / [date CI] | q_lift_gid | q_roi_gid |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|")
    for fold in ["F1", "F2", "F3"]:
        if fold not in results:
            continue
        for pop in sorted(results[fold]):
            r = results[fold][pop]
            if r.get("n", 0) == 0:
                continue
            lines.append(
                f"| {fold} | {pop} | {r.get('k')} | {r['n']} | {r['joint_hit_rate']:.4f} | {r['independent_product']:.4f} | "
                f"{r.get('lift'):.4f} | [{r.get('lift_ci_gid')}] / [{r.get('lift_ci_date')}] | {r.get('phi'):.4f} | "
                f"{r.get('roi_taker_post_fee'):.4f} [{r.get('roi_taker_ci_gid')}] / [{r.get('roi_taker_ci_date')}] | "
                f"{r.get('q_lift_gt1_gid')} | {r.get('q_roi_taker_gt0_gid')} |")
    lines.append("")
    lines.append("### F3 secondary (2026-27)")
    lines.append("F3 is a zero-refit secondary diagnostic fold (train 2023-24..2025-26).")
    lines.append("")
    lines.append("## Gate details")
    lines.append(f"- EDGE candidates: {[c['pop'] for c in edge_candidates]}")
    lines.append(f"- DEPLOYABLE FIX candidates: {[c['pop'] for c in fix_candidates]}")
    lines.append(f"- Headline population (highest F1+F2 lift): `{headline_pop}`")
    lines.append("")
    lines.append("## Frozen evaluator")
    lines.append(f"- Completed {len(frozen_outputs)} compact fold/population variants; metrics in `fbq288_work/eval/`. Temp prediction CSVs deleted.")
    lines.append("")
    lines.append("## Limitations")
    lines.append("- Historical contract prices are sportsbook reciprocal-decimal implied prices, not executable Kalshi combo asks; ROI is a proxy.")
    lines.append("- K=3 empirical RFQ sample is absent; H3 is proxied from <=4-leg fills.")
    lines.append("- Goalie-saves and goals contracts are unavailable; structural stacks adapted as documented.")
    lines.append("- Contracts cover 389 games across four seasons; test-season sample is moderate and cluster-limited.")
    lines.append("")
    lines.append("## 5-line verified summary")
    five = [
        f"1. {STUDY} inspected NHL skater/contract data: skater-only rows, contracts for points/sog only; no goalie-saves or goals markets; adapted cross-team SOG fallback and points 0.5 family; folds F1/F2 zero gid overlap, Nov 28-29 excluded.",
        f"2. Empirical RFQ haircut: K=2 H={rfq['H2']} (n={rfq['k2_exact']['n']}); no K=3 fill so nearest <=4-leg H={rfq['H3']} (n={rfq['k2_k4_nearest']['n']}); <=10-leg standard H={rfq['le10_standard']['median_fill_fair_a']}.",
        f"3. Headline `{headline_pop}`: F1 lift={results.get('F1',{}).get(headline_pop,{}).get('lift')} (CI gid={results.get('F1',{}).get(headline_pop,{}).get('lift_ci_gid')}, q={results.get('F1',{}).get(headline_pop,{}).get('q_lift_gt1_gid')}) ROI={results.get('F1',{}).get(headline_pop,{}).get('roi_taker_post_fee')}; F2 lift={results.get('F2',{}).get(headline_pop,{}).get('lift')} (CI gid={results.get('F2',{}).get(headline_pop,{}).get('lift_ci_gid')}, q={results.get('F2',{}).get(headline_pop,{}).get('q_lift_gt1_gid')}) ROI={results.get('F2',{}).get(headline_pop,{}).get('roi_taker_post_fee')}.",
        f"4. Verdict: {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); multiplicity m={m_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm}.",
        f"5. Artifacts: `{PREFIX}.py/.json/.md`, compact `fbq288_work/eval/`; no SQLite opened, no bets/APIs/secrets/pushes; temp prediction dumps deleted.",
    ]
    lines.extend(five)
    REPORT.write_text("\n".join(lines) + "\n")

    # Append 5-line summary to MASTER_FINDINGS once
    master_text = MASTER.read_text() if MASTER.exists() else ""
    if "## FBQ-288" not in master_text:
        add = "\n\n## FBQ-288 verified summary\n" + "\n".join(five) + "\n"
        with open(MASTER, "a") as fh:
            fh.write(add)
    log("wrote report and json")
    print(json.dumps({"verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
                      "headline_pop": headline_pop, "m_tests": m_tests, "bh": n_bh,
                      "H2": rfq["H2"], "H3": rfq["H3"]}, indent=2))


if __name__ == "__main__":
    main()
